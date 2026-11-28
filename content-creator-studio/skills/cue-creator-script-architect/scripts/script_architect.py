#!/usr/bin/env python3
"""Cue by Manus Content Creator Script & Storyboard Architect CLI (Agent 2: Quill).

Scores candidate hooks/titles/thumbnails against platform truncation caps and
anti-slop rules; audits script timing (exact WPM math), hook speed, visual
pacing, Dream Voice DNA rules, and Hop 1 Research Brief claim grounding; and
exports shot-by-shot Markdown Storyboards + Hop 2 -> Hop 3 verified_facts.json.
Pure Python 3 stdlib only.

Exit codes:
  0 - Success / script audit passed
  1 - Invalid arguments, missing file, malformed JSON, or schema error
  2 - Script audit failed or export blocked on unaudited/mismatched script
"""

import argparse
import contextlib
import hashlib
import json
import math
import os
import re
import sys
import tempfile
from pathlib import Path

ALLOWED_FORMATS = frozenset({
    "short_video",
    "long_video",
    "podcast",
    "newsletter",
    "carousel",
    "thread",
})
VIDEO_FORMATS = frozenset({"short_video", "long_video"})
AUDIO_VIDEO_FORMATS = frozenset({"short_video", "long_video", "podcast"})
ALLOWED_ROLES = frozenset({"hook", "setup", "body", "proof", "pattern_interrupt", "cta"})

HOOK_PLATFORM_SPECS = {
    "youtube_long": {"max_title_chars": 60, "hard_title_chars": 100, "max_thumb_words": 4, "max_hook_words": 45, "video": True},
    "youtube_shorts": {"max_title_chars": 80, "hard_title_chars": 100, "max_thumb_words": 4, "max_hook_words": 15, "video": True},
    "tiktok": {"max_title_chars": 80, "hard_title_chars": 150, "max_thumb_words": 4, "max_hook_words": 15, "video": True},
    "instagram_reels": {"max_title_chars": 80, "hard_title_chars": 150, "max_thumb_words": 4, "max_hook_words": 15, "video": True},
    "x_thread": {"max_title_chars": 240, "hard_title_chars": 280, "max_thumb_words": 0, "max_hook_words": 40, "video": False},
    "linkedin_post": {"max_title_chars": 140, "hard_title_chars": 200, "max_thumb_words": 0, "max_hook_words": 28, "video": False},
    "newsletter": {"max_title_chars": 55, "hard_title_chars": 90, "max_thumb_words": 0, "max_hook_words": 35, "video": False},
}

BUILTIN_BANNED_PHRASES = (
    "in today's fast-paced",
    "let's dive in",
    "let's dive into",
    "welcome back to my channel",
    "hey guys welcome back",
    "without further ado",
    "delve into",
    "game-changer",
    "unlock the power",
    "in this video i will",
    "revolutionize your",
    "navigate the complexities",
    "in conclusion",
)

WORD_RE = re.compile(r"[A-Za-z0-9]+(?:['\u2019\-][A-Za-z0-9]+)*")
SENTENCE_SPLIT_RE = re.compile(r"[.!?]+")
SPECIFICITY_RE = re.compile(
    r"(?:\b\d+(?:\.\d+)?%|\$?\d+(?:,\d{3})*(?:\.\d+)?\s*(?:days?|hours?|mins?|minutes?|secs?|seconds?|weeks?|months?|agents?|steps?|x)\b|[$€£¥]\d)",
    re.IGNORECASE,
)
TENSION_RE = re.compile(
    r"(?:\?|\b(?:why|stop|mistake|instead|never|actually|cost|without|before|most|wrong|secret|quietly|killing)\b)",
    re.IGNORECASE,
)
STAT_PATTERNS = (
    re.compile(r"\b\d+(?:\.\d+)?%"),
    re.compile(r"[$€£¥]\s?\d+(?:,\d{3})*(?:\.\d+)?"),
    re.compile(r"\b\d+(?:\.\d+)?\s*(?:million|billion|thousand|trillion)\b", re.IGNORECASE),
    re.compile(r"\b\d+(?:\.\d+)?x\b", re.IGNORECASE),
    re.compile(r"\b\d{1,3}(?:,\d{3})+\b"),
)


def normalize_spaces(text: str) -> str:
  return " ".join(text.lower().split())


def count_words(text: str) -> int:
  return len(WORD_RE.findall(text))


def count_sentences(text: str) -> int:
  parts = [p.strip() for p in SENTENCE_SPLIT_RE.split(text) if WORD_RE.search(p)]
  return max(1, len(parts)) if count_words(text) > 0 else 0


def parse_pos_float(raw, field_name: str, low: float = 0.0, high: float = 1e9, allow_zero: bool = False) -> float:
  if isinstance(raw, bool) or raw is None:
    raise ValueError(f"{field_name} must be a valid number, got {raw!r}")
  try:
    val = float(raw)
  except (TypeError, ValueError) as exc:
    raise ValueError(f"{field_name} must be a valid number, got {raw!r}") from exc
  if not math.isfinite(val):
    raise ValueError(f"{field_name} must be finite, got {raw!r}")
  if allow_zero:
    if not (low <= val <= high):
      raise ValueError(f"{field_name} must be in [{low}, {high}], got {val}")
  else:
    if not (low < val <= high):
      raise ValueError(f"{field_name} must be in ({low}, {high}], got {val}")
  return val


def write_text_atomic(path: Path, text: str) -> None:
  if not str(path).strip():
    raise ValueError("output path must be non-empty")
  if path.exists() and path.is_dir():
    raise IsADirectoryError(f"output path is a directory, not a file: {path}")
  path.parent.mkdir(parents=True, exist_ok=True)
  tmp_path: Path | None = None
  try:
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        newline="\n",
        dir=path.parent,
        prefix=f".{path.name}.",
        suffix=".tmp",
        delete=False,
    ) as f:
      tmp_path = Path(f.name)
      f.write(text)
    os.replace(tmp_path, path)
  except BaseException:
    if tmp_path is not None and tmp_path.exists():
      with contextlib.suppress(OSError):
        tmp_path.unlink()
    raise


def write_json(path: Path, payload) -> None:
  write_text_atomic(path, json.dumps(payload, indent=2) + "\n")


def read_json(path: Path, label: str):
  if not path.exists():
    raise FileNotFoundError(f"{label} not found: {path}")
  if not path.is_file():
    raise ValueError(f"{label} is not a regular file: {path}")
  try:
    with open(path, encoding="utf-8") as f:
      return json.load(f)
  except UnicodeDecodeError as exc:
    raise ValueError(f"{label} ({path}) is not valid UTF-8 text: {exc}") from exc
  except OSError as exc:
    raise ValueError(f"Could not read {label} ({path}): {exc}") from exc
  except json.JSONDecodeError as exc:
    raise ValueError(f"Malformed JSON in {label} ({path}): {exc}") from exc


def ensure_distinct_paths(named_paths: list[tuple[str, Path]]) -> None:
  seen: dict[Path, str] = {}
  for label, p in named_paths:
    resolved = p.resolve()
    if resolved in seen:
      raise ValueError(f"{label} must be a separate path from {seen[resolved]}")
    seen[resolved] = label


def load_voice_rules(path: Path | None) -> dict:
  rules = {
      "banned_phrases": list(BUILTIN_BANNED_PHRASES),
      "max_avg_sentence_words": None,
      "required_cta_keywords": [],
      "required_keywords": [],
  }
  if path is None:
    return rules
  raw = read_json(path, "voice rules file")
  if not isinstance(raw, dict):
    raise TypeError("voice rules file must be a JSON object")
  for list_key in ("banned_phrases", "required_cta_keywords", "required_keywords"):
    if list_key in raw:
      vals = raw[list_key]
      if not isinstance(vals, list) or not all(isinstance(v, str) for v in vals):
        raise ValueError(f"voice rules {list_key!r} must be a JSON array of strings")
      cleaned = [normalize_spaces(v) for v in vals if v.strip()]
      if list_key == "banned_phrases":
        rules["banned_phrases"] = sorted(set(rules["banned_phrases"] + cleaned))
      else:
        rules[list_key] = cleaned
  if "max_avg_sentence_words" in raw and raw["max_avg_sentence_words"] is not None:
    rules["max_avg_sentence_words"] = parse_pos_float(
        raw["max_avg_sentence_words"], "voice_rules.max_avg_sentence_words", 3.0, 100.0
    )
  return rules


def find_banned_matches(text: str, banned_phrases: list[str]) -> list[str]:
  norm = normalize_spaces(text)
  return [p for p in banned_phrases if p in norm]


def contains_stat(text: str) -> bool:
  return any(pat.search(text) is not None for pat in STAT_PATTERNS)


def compute_canonical_digest(obj: dict) -> str:
  canonical = json.dumps(obj, sort_keys=True, separators=(",", ":"))
  return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def format_mmss(seconds: float) -> str:
  total = max(0, round(seconds))
  mins, secs = divmod(total, 60)
  return f"{mins:02d}:{secs:02d}"


def escape_md_cell(text: str) -> str:
  return " ".join(text.replace("|", "\\|").splitlines()).strip()


def cmd_score_hooks(args: argparse.Namespace) -> int:
  hooks_path = Path(args.hooks_file)
  out_path = Path(args.output)
  voice_path = Path(args.voice_rules_file) if args.voice_rules_file else None
  checks = [("--hooks-file", hooks_path), ("--output", out_path)]
  if voice_path is not None:
    checks.append(("--voice-rules-file", voice_path))

  try:
    ensure_distinct_paths(checks)
    if args.top_n < 1:
      raise ValueError("--top-n must be >= 1")
    hooks = read_json(hooks_path, "hooks file")
    if not isinstance(hooks, list) or len(hooks) == 0:
      raise ValueError("hooks file must be a non-empty JSON array of hook candidates")
    voice_rules = load_voice_rules(voice_path)
  except (FileNotFoundError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  spec = HOOK_PLATFORM_SPECS[args.platform]
  seen_ids: set[str] = set()
  scored: list[dict] = []

  for idx, item in enumerate(hooks):
    if not isinstance(item, dict):
      print(f"Error: hooks[{idx}] must be a JSON object", file=sys.stderr)
      return 1
    hid = item.get("id")
    hook_text = item.get("hook_text")
    title_text = item.get("title_text", "")
    thumb_text = item.get("thumbnail_text", "")
    if not isinstance(hid, str) or not hid.strip():
      print(f"Error: hooks[{idx}] missing non-empty string 'id'", file=sys.stderr)
      return 1
    hid = hid.strip()
    if hid in seen_ids:
      print(f"Error: duplicate hook id {hid!r}", file=sys.stderr)
      return 1
    seen_ids.add(hid)
    if not isinstance(hook_text, str) or not hook_text.strip():
      print(f"Error: hooks[{idx}] missing non-empty string 'hook_text'", file=sys.stderr)
      return 1
    if not isinstance(title_text, str) or not isinstance(thumb_text, str):
      print(f"Error: hooks[{idx}] title_text and thumbnail_text must be strings", file=sys.stderr)
      return 1

    hook_clean = hook_text.strip()
    title_clean = title_text.strip()
    thumb_clean = thumb_text.strip()
    hook_words = count_words(hook_clean)
    title_chars = len(title_clean)
    thumb_words = count_words(thumb_clean)

    score = 50
    flags: list[str] = []

    if hook_words <= spec["max_hook_words"]:
      score += 20
    else:
      score -= 15
      flags.append(f"HOOK_TOO_LONG: {hook_words} words > {spec['max_hook_words']}")

    if title_clean:
      if title_chars <= spec["max_title_chars"]:
        score += 10
      elif title_chars <= spec["hard_title_chars"]:
        score -= 5
        flags.append(f"TITLE_MOBILE_TRUNCATION_RISK: {title_chars} chars > ideal {spec['max_title_chars']}")
      else:
        score -= 15
        flags.append(f"TITLE_EXCEEDS_PLATFORM_CAP: {title_chars} chars > hard cap {spec['hard_title_chars']}")
    elif args.platform in ("youtube_long", "newsletter"):
      flags.append("MISSING_TITLE_TEXT")

    if spec["video"] and thumb_clean:
      if thumb_words <= spec["max_thumb_words"]:
        score += 10
      else:
        score -= 10
        flags.append(f"THUMBNAIL_TOO_WORDY: {thumb_words} words > {spec['max_thumb_words']}")

    combined = f"{title_clean} {hook_clean} {thumb_clean}".strip()
    has_spec = SPECIFICITY_RE.search(combined) is not None
    has_tension = TENSION_RE.search(combined) is not None
    if has_spec:
      score += 10
    if has_tension:
      score += 10

    cliches = find_banned_matches(combined, voice_rules["banned_phrases"])
    if cliches:
      score -= 25 * len(cliches)
      flags.append(f"CLICHE_OR_BANNED_PHRASE: {', '.join(cliches)}")

    req_kw = voice_rules["required_keywords"]
    if req_kw:
      norm_c = normalize_spaces(combined)
      if not any(kw in norm_c for kw in req_kw):
        score -= 5
        flags.append("MISSING_VOICE_REQUIRED_KEYWORD")

    final_score = max(0, min(100, score))
    scored.append({
        "id": hid,
        "score": final_score,
        "hook_text": hook_clean,
        "title_text": title_clean,
        "thumbnail_text": thumb_clean,
        "metrics": {
            "hook_words": hook_words,
            "title_chars": title_chars,
            "thumbnail_words": thumb_words,
            "has_specificity": has_spec,
            "has_tension": has_tension,
            "banned_phrase_hits": len(cliches),
        },
        "flags": flags,
    })

  scored.sort(key=lambda h: (-h["score"], h["metrics"]["banned_phrase_hits"], h["id"]))
  top_hooks = scored[: args.top_n]
  report = {
      "schema_version": "1.0",
      "platform": "cue-by-manus",
      "target_channel": args.platform,
      "total_candidates": len(scored),
      "top_n": args.top_n,
      "ranked_hooks": top_hooks,
  }
  write_json(out_path, report)
  winner = top_hooks[0]
  print(f"OK: Ranked {len(top_hooks)}/{len(scored)} hooks (top={winner['id']} score={winner['score']}) -> {out_path}")
  return 0


def cmd_audit_script(args: argparse.Namespace) -> int:
  script_path = Path(args.script_file)
  out_path = Path(args.output)
  brief_path = Path(args.research_brief) if args.research_brief else None
  voice_path = Path(args.voice_rules_file) if args.voice_rules_file else None

  checks = [("--script-file", script_path), ("--output", out_path)]
  if brief_path is not None:
    checks.append(("--research-brief", brief_path))
  if voice_path is not None:
    checks.append(("--voice-rules-file", voice_path))

  try:
    ensure_distinct_paths(checks)
    wpm = int(parse_pos_float(args.wpm, "--wpm", 80.0, 260.0))
    tolerance_pct = parse_pos_float(args.tolerance_pct, "--tolerance-pct", 1.0, 50.0)
    max_hook_secs = parse_pos_float(args.max_hook_secs, "--max-hook-secs", 0.5, 300.0)
    max_monologue_secs = parse_pos_float(args.max_monologue_secs, "--max-monologue-secs", 1.0, 600.0)

    script = read_json(script_path, "script file")
    if not isinstance(script, dict):
      raise TypeError("script file must be a JSON object")
    voice_rules = load_voice_rules(voice_path)

    allowed_claim_ids: set[str] | None = None
    if brief_path is not None:
      brief = read_json(brief_path, "research brief")
      if not isinstance(brief, dict):
        raise TypeError("research brief must be a JSON object")
      if brief.get("status") != "READY_FOR_SCRIPTING":
        raise ValueError(f"research brief status must be 'READY_FOR_SCRIPTING', got {brief.get('status')!r}")
      cids = brief.get("verified_claim_ids")
      if not isinstance(cids, list) or not all(isinstance(c, str) and c.strip() for c in cids):
        raise ValueError("research brief missing valid 'verified_claim_ids' array")
      allowed_claim_ids = {c.strip() for c in cids}
  except (FileNotFoundError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  # Validate core script schema
  script_id = script.get("script_id")
  title = script.get("title")
  fmt = script.get("format")
  sections = script.get("sections")
  if not isinstance(script_id, str) or not script_id.strip():
    print("Error: script missing non-empty string 'script_id'", file=sys.stderr)
    return 1
  if not isinstance(title, str) or not title.strip():
    print("Error: script missing non-empty string 'title'", file=sys.stderr)
    return 1
  if not isinstance(fmt, str) or fmt.strip() not in ALLOWED_FORMATS:
    print(f"Error: script 'format' must be one of {sorted(ALLOWED_FORMATS)}", file=sys.stderr)
    return 1
  fmt = fmt.strip()
  if not isinstance(sections, list) or len(sections) == 0:
    print("Error: script 'sections' must be a non-empty JSON array", file=sys.stderr)
    return 1

  raw_target_dur = script.get("target_duration_secs")
  raw_target_words = script.get("target_words")
  try:
    target_dur = parse_pos_float(raw_target_dur, "target_duration_secs", 5.0, 14400.0) if raw_target_dur is not None else None
    target_words = int(parse_pos_float(raw_target_words, "target_words", 10.0, 50000.0)) if raw_target_words is not None else None
  except ValueError as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  if fmt in AUDIO_VIDEO_FORMATS and target_dur is None:
    print(f"Error: audio/video format {fmt!r} requires positive 'target_duration_secs'", file=sys.stderr)
    return 1
  if target_dur is None and target_words is None:
    print("Error: script must specify 'target_duration_secs' or 'target_words'", file=sys.stderr)
    return 1

  blocking_errors: list[str] = []
  warnings: list[str] = []
  timeline: list[dict] = []
  seen_sec_ids: set[str] = set()
  grounded_claims: set[str] = set()

  total_words = 0
  total_sentences = 0
  missing_visual_count = 0
  cta_texts: list[str] = []

  for idx, sec in enumerate(sections):
    if not isinstance(sec, dict):
      print(f"Error: sections[{idx}] must be a JSON object", file=sys.stderr)
      return 1
    sid = sec.get("id")
    role = sec.get("role")
    narration = sec.get("narration")
    on_screen = sec.get("on_screen_text", "")
    visual_cue = sec.get("visual_cue", "")
    sfx_note = sec.get("sfx_note", "")
    cited = sec.get("cited_claim_ids", [])

    if not isinstance(sid, str) or not sid.strip():
      print(f"Error: sections[{idx}] missing non-empty string 'id'", file=sys.stderr)
      return 1
    sid = sid.strip()
    if sid in seen_sec_ids:
      print(f"Error: duplicate section id {sid!r}", file=sys.stderr)
      return 1
    seen_sec_ids.add(sid)

    if not isinstance(role, str) or role.strip() not in ALLOWED_ROLES:
      print(f"Error: sections[{idx}] 'role' must be one of {sorted(ALLOWED_ROLES)}", file=sys.stderr)
      return 1
    role = role.strip()

    if not isinstance(narration, str) or not narration.strip():
      print(f"Error: sections[{idx}] missing non-empty string 'narration'", file=sys.stderr)
      return 1
    if not all(isinstance(x, str) for x in (on_screen, visual_cue, sfx_note)):
      print(f"Error: sections[{idx}] on_screen_text/visual_cue/sfx_note must be strings", file=sys.stderr)
      return 1
    if not isinstance(cited, list) or not all(isinstance(c, str) and c.strip() for c in cited):
      print(f"Error: sections[{idx}].cited_claim_ids must be a JSON array of non-empty strings", file=sys.stderr)
      return 1

    words = count_words(narration)
    if words == 0:
      print(f"Error: sections[{idx}].narration must contain at least one word", file=sys.stderr)
      return 1
    sents = count_sentences(narration)
    start_sec = round((total_words / float(wpm)) * 60.0, 2)
    total_words += words
    total_sentences += sents
    end_sec = round((total_words / float(wpm)) * 60.0, 2)
    dur_sec = round((words / float(wpm)) * 60.0, 2)

    if role == "cta":
      cta_texts.append(narration)

    visual_clean = visual_cue.strip()
    if not visual_clean:
      missing_visual_count += 1
      if fmt in VIDEO_FORMATS and dur_sec > max_monologue_secs:
        blocking_errors.append(
            f"VISUAL_PACING_STALL[{sid}]: {dur_sec}s > max_monologue_secs ({max_monologue_secs}s) with empty visual_cue"
        )

    if fmt in VIDEO_FORMATS and role == "hook" and not on_screen.strip():
      warnings.append(f"MISSING_ON_SCREEN_TEXT_ON_HOOK[{sid}]")

    banned_hits = find_banned_matches(narration, voice_rules["banned_phrases"])
    if banned_hits:
      blocking_errors.append(f"BANNED_PHRASE_VIOLATION[{sid}]: {', '.join(banned_hits)}")

    cited_clean = [c.strip() for c in cited]
    if allowed_claim_ids is not None:
      unknown = [c for c in cited_clean if c not in allowed_claim_ids]
      if unknown:
        blocking_errors.append(f"UNKNOWN_CLAIM_CITATION[{sid}]: {', '.join(unknown)} not in verified research brief")
      for c in cited_clean:
        if c in allowed_claim_ids:
          grounded_claims.add(c)
      if contains_stat(narration) and not cited_clean:
        blocking_errors.append(
            f"UNCITED_STATISTIC[{sid}]: quantitative stat in narration has no cited_claim_ids from Hop 1 brief"
        )

    timeline.append({
        "id": sid,
        "role": role,
        "words": words,
        "start_sec": start_sec,
        "end_sec": end_sec,
        "duration_secs": dur_sec,
        "timecode": f"{format_mmss(start_sec)}-{format_mmss(end_sec)}",
        "has_visual_cue": bool(visual_clean),
        "cited_claim_ids": cited_clean,
    })

  # Structural checks
  if timeline[0]["role"] != "hook":
    blocking_errors.append(f"MISSING_OPENING_HOOK: first section role is {timeline[0]['role']!r}, expected 'hook'")
  else:
    hook_words = 0
    for item in timeline:
      if item["role"] == "hook":
        hook_words += item["words"]
      else:
        break
    hook_dur = round((hook_words / float(wpm)) * 60.0, 2)
    if hook_dur > max_hook_secs:
      blocking_errors.append(f"HOOK_TOO_SLOW: opening hook is {hook_dur}s > max_hook_secs ({max_hook_secs}s)")

  if not cta_texts:
    blocking_errors.append("MISSING_CTA: script must include at least one section with role='cta'")

  if fmt in VIDEO_FORMATS and (missing_visual_count / len(timeline)) > 0.30:
    blocking_errors.append(
        f"VISUAL_COVERAGE_TOO_LOW: {missing_visual_count}/{len(timeline)} sections missing visual_cue (>30%)"
    )

  total_dur_secs = round((total_words / float(wpm)) * 60.0, 2)
  if target_dur is not None:
    lo = target_dur * (1.0 - tolerance_pct / 100.0)
    hi = target_dur * (1.0 + tolerance_pct / 100.0)
    if not (lo <= total_dur_secs <= hi):
      blocking_errors.append(
          f"DURATION_OUT_OF_RANGE: estimated {total_dur_secs}s outside [{lo:.1f}s, {hi:.1f}s] "
          f"(target {target_dur}s +/-{tolerance_pct}%)"
      )
  if target_words is not None:
    lo_w = target_words * (1.0 - tolerance_pct / 100.0)
    hi_w = target_words * (1.0 + tolerance_pct / 100.0)
    if not (lo_w <= total_words <= hi_w):
      blocking_errors.append(
          f"WORD_COUNT_OUT_OF_RANGE: {total_words} words outside [{lo_w:.0f}, {hi_w:.0f}] "
          f"(target {target_words} +/-{tolerance_pct}%)"
      )

  avg_sent_words = round(total_words / float(total_sentences), 2) if total_sentences > 0 else 0.0
  max_sent_thresh = voice_rules["max_avg_sentence_words"]
  if max_sent_thresh is None and fmt in VIDEO_FORMATS:
    max_sent_thresh = 24.0
  if max_sent_thresh is not None and avg_sent_words > max_sent_thresh:
    warnings.append(f"AVG_SENTENCE_LONG: {avg_sent_words} words/sentence > {max_sent_thresh}")

  req_cta = voice_rules["required_cta_keywords"]
  if req_cta and cta_texts:
    cta_norm = normalize_spaces(" ".join(cta_texts))
    if not any(kw in cta_norm for kw in req_cta):
      warnings.append(f"MISSING_REQUIRED_CTA_KEYWORD: expected one of {req_cta}")

  title_banned = find_banned_matches(title, voice_rules["banned_phrases"])
  if title_banned:
    blocking_errors.append(f"BANNED_PHRASE_IN_TITLE: {', '.join(title_banned)}")

  passed = len(blocking_errors) == 0
  report = {
      "schema_version": "1.0",
      "platform": "cue-by-manus",
      "agent_role": "quill-script-architect",
      "script_id": script_id.strip(),
      "script_digest": compute_canonical_digest(script),
      "title": title.strip(),
      "format": fmt,
      "passed": passed,
      "status": "SCRIPT_AUDIT_PASSED" if passed else "SCRIPT_AUDIT_FAILED",
      "metrics": {
          "wpm": wpm,
          "total_words": total_words,
          "total_sentences": total_sentences,
          "avg_sentence_words": avg_sent_words,
          "estimated_duration_secs": total_dur_secs,
          "estimated_runtime_mmss": format_mmss(total_dur_secs),
          "target_duration_secs": target_dur,
          "target_words": target_words,
          "section_count": len(timeline),
          "sections_missing_visual_cue": missing_visual_count,
      },
      "grounded_claim_ids": sorted(grounded_claims),
      "blocking_errors": blocking_errors,
      "warnings": warnings,
      "timeline": timeline,
  }
  write_json(out_path, report)
  print(
      f"{report['status']}: {total_words} words (~{format_mmss(total_dur_secs)}), "
      f"errors={len(blocking_errors)}, warnings={len(warnings)} -> {out_path}"
  )
  return 0 if passed else 2


def cmd_export_storyboard(args: argparse.Namespace) -> int:
  script_path = Path(args.script_file)
  audit_path = Path(args.audit_file)
  out_path = Path(args.output)
  facts_out = Path(args.handoff_facts_output)

  try:
    ensure_distinct_paths([
        ("--script-file", script_path),
        ("--audit-file", audit_path),
        ("--output", out_path),
        ("--handoff-facts-output", facts_out),
    ])
    script = read_json(script_path, "script file")
    audit = read_json(audit_path, "audit report")
    if not isinstance(script, dict) or not isinstance(script.get("sections"), list):
      raise TypeError("script file must be a JSON object with a 'sections' array")
    if not isinstance(audit, dict) or not isinstance(audit.get("timeline"), list):
      raise TypeError("audit report must be an audit-script JSON object")
  except (FileNotFoundError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  if audit.get("passed") is not True:
    print("EXPORT_BLOCKED: script audit did not pass (audit.passed != true)", file=sys.stderr)
    return 2

  s_id = str(script.get("script_id", "")).strip()
  a_id = str(audit.get("script_id", "")).strip()
  if not s_id or s_id != a_id:
    print(f"EXPORT_BLOCKED: script_id {s_id!r} does not match audit script_id {a_id!r}", file=sys.stderr)
    return 2

  expected_digest = audit.get("script_digest")
  if not isinstance(expected_digest, str) or expected_digest != compute_canonical_digest(script):
    print("EXPORT_BLOCKED: script content was modified after audit-script; re-run audit-script", file=sys.stderr)
    return 2

  sec_by_id: dict[str, dict] = {}
  for sec in script["sections"]:
    if isinstance(sec, dict) and isinstance(sec.get("id"), str) and sec["id"].strip():
      sec_by_id[sec["id"].strip()] = sec

  timeline = audit["timeline"]
  if len(timeline) != len(script["sections"]) or any(
      not isinstance(t, dict) or t.get("id") not in sec_by_id for t in timeline
  ):
    print("EXPORT_BLOCKED: script sections changed since audit-script was run; re-run audit-script", file=sys.stderr)
    return 2

  raw_metrics = audit.get("metrics")
  metrics = raw_metrics if isinstance(raw_metrics, dict) else {}
  script_title = str(script.get("title", "")).strip()
  lines = [
      f"# Production Storyboard & Teleprompter: {script_title}",
      (
          f"_Script ID: `{s_id}` | Format: `{audit.get('format', '')}` | "
          f"Words: `{metrics.get('total_words', 0)}` | Runtime: `{metrics.get('estimated_runtime_mmss', '00:00')}` "
          f"(@ {metrics.get('wpm', 150)} WPM)_"
      ),
      "",
      "## Shot-by-Shot Storyboard",
      "| Shot | Timecode | Role | Spoken Narration | Visual / B-Roll Cue | On-Screen Text | SFX & Citations |",
      "|---|---|---|---|---|---|---|",
  ]
  teleprompter_lines = ["", "## Clean Teleprompter Copy", ""]

  for idx, t_item in enumerate(timeline, start=1):
    sec = sec_by_id[t_item["id"]]
    nar = escape_md_cell(str(sec.get("narration", "")))
    vis = escape_md_cell(str(sec.get("visual_cue", ""))) or "—"
    ost = escape_md_cell(str(sec.get("on_screen_text", ""))) or "—"
    sfx = escape_md_cell(str(sec.get("sfx_note", "")))
    raw_cids = t_item.get("cited_claim_ids")
    cids = ", ".join(str(c) for c in raw_cids) if isinstance(raw_cids, list) else ""
    sfx_col = "; ".join(x for x in (sfx, f"Claims: {cids}" if cids else "") if x) or "—"
    role_lbl = str(t_item.get("role", ""))
    lines.append(
        f"| {idx} (`{t_item['id']}`) | `{t_item.get('timecode', '')}` | `{role_lbl}` | "
        f"{nar} | {vis} | {ost} | {sfx_col} |"
    )
    teleprompter_lines.append(f"**[{t_item.get('timecode', '')} — {role_lbl.upper()}]**")
    teleprompter_lines.append(str(sec.get("narration", "")).strip())
    teleprompter_lines.append("")

  md_text = "\n".join(lines + teleprompter_lines).rstrip() + "\n"
  write_text_atomic(out_path, md_text)

  raw_grounded = audit.get("grounded_claim_ids")
  grounded = [str(c) for c in raw_grounded] if isinstance(raw_grounded, list) else []
  handoff_facts = [
      {
          "statement": (
              f"Script '{s_id}' passed audit-script ({metrics.get('total_words', 0)} words, "
              f"runtime {metrics.get('estimated_runtime_mmss', '00:00')}, 0 blocking errors)"
          ),
          "evidence": str(audit_path),
      },
      {
          "statement": (
              f"Exported {len(timeline)}-shot Storyboard & Teleprompter for '{script_title}' "
              f"with grounded claim IDs: {', '.join(grounded) if grounded else 'none-required'}"
          ),
          "evidence": str(out_path),
      },
  ]
  write_json(facts_out, handoff_facts)
  print(f"OK: Exported {len(timeline)}-shot storyboard -> {out_path} & {facts_out}")
  return 0


def build_parser() -> argparse.ArgumentParser:
  parser = argparse.ArgumentParser(description="Cue by Manus Content Creator Script & Storyboard CLI (Quill)")
  sub = parser.add_subparsers(dest="command", required=True)

  p_sh = sub.add_parser("score-hooks", help="Score and rank candidate hooks, titles, and thumbnail overlays")
  p_sh.add_argument("--hooks-file", required=True)
  p_sh.add_argument("--platform", required=True, choices=sorted(HOOK_PLATFORM_SPECS.keys()))
  p_sh.add_argument("--voice-rules-file", default=None)
  p_sh.add_argument("--top-n", type=int, required=True)
  p_sh.add_argument("--output", required=True)

  p_as = sub.add_parser("audit-script", help="Audit runtime math, hook speed, visual cadence, Voice DNA, and citations")
  p_as.add_argument("--script-file", required=True)
  p_as.add_argument("--research-brief", default=None)
  p_as.add_argument("--voice-rules-file", default=None)
  p_as.add_argument("--wpm", type=int, required=True)
  p_as.add_argument("--tolerance-pct", type=float, required=True)
  p_as.add_argument("--max-hook-secs", type=float, required=True)
  p_as.add_argument("--max-monologue-secs", type=float, required=True)
  p_as.add_argument("--output", required=True)

  p_es = sub.add_parser("export-storyboard", help="Export shot-by-shot Markdown Storyboard and Hop 2->3 facts")
  p_es.add_argument("--script-file", required=True)
  p_es.add_argument("--audit-file", required=True)
  p_es.add_argument("--output", required=True)
  p_es.add_argument("--handoff-facts-output", required=True)

  return parser


def main() -> int:
  parser = build_parser()
  args = parser.parse_args()
  dispatch = {
      "score-hooks": cmd_score_hooks,
      "audit-script": cmd_audit_script,
      "export-storyboard": cmd_export_storyboard,
  }
  try:
    return dispatch[args.command](args)
  except (OSError, ValueError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1


if __name__ == "__main__":
  sys.exit(main())
