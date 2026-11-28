#!/usr/bin/env python3
"""Cue by Manus Content Creator Production, Repurposing & QA Gate CLI (Agent 3: Frame).

Validates .srt subtitle timing/wrapping/reading speed; audits multi-platform
repurposing packs against hard channel caps, FTC sponsorship disclosures,
UTM tracking, anti-copypaste diversity, license clearance, and on-disk media
files; and generates tamper-evident SHA-256 Delivery Readiness Manifests plus
Hop 3 -> Hop 4 verified_facts.json. Pure Python 3 stdlib only.

Exit codes:
  0 - Success / QA passed / manifest ready
  1 - Invalid arguments, missing/unreadable input, malformed JSON, or schema error
  2 - QA gate blocked (SRT errors, platform/FTC/UTM violations, or missing/0-byte assets)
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
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

PLATFORM_SPECS = {
    "youtube_long": {
        "require_title": True,
        "ideal_title_chars": 60,
        "max_title_chars": 100,
        "max_body_chars": 5000,
        "max_hashtags": 15,
        "max_file_mb": 256000,
    },
    "youtube_shorts": {
        "require_title": False,
        "ideal_title_chars": 60,
        "max_title_chars": 100,
        "max_body_chars": 5000,
        "max_hashtags": 5,
        "max_file_mb": 2048,
    },
    "tiktok": {
        "require_title": False,
        "ideal_title_chars": 100,
        "max_title_chars": 150,
        "max_body_chars": 2200,
        "max_hashtags": 8,
        "max_file_mb": 4096,
    },
    "instagram_reels": {
        "require_title": False,
        "ideal_title_chars": 100,
        "max_title_chars": 150,
        "max_body_chars": 2200,
        "max_hashtags": 15,
        "max_file_mb": 1024,
    },
    "instagram_carousel": {
        "require_title": False,
        "ideal_title_chars": 100,
        "max_title_chars": 150,
        "max_body_chars": 2200,
        "min_posts": 2,
        "max_posts": 20,
        "max_post_chars": 2200,
        "max_hashtags": 15,
        "max_file_mb": 100,
    },
    "x_post": {
        "require_title": False,
        "ideal_title_chars": 280,
        "max_title_chars": 280,
        "max_body_chars": 280,
        "max_hashtags": 3,
        "max_file_mb": 512,
    },
    "x_thread": {
        "require_title": False,
        "ideal_title_chars": 280,
        "max_title_chars": 280,
        "max_body_chars": 280,
        "min_posts": 2,
        "max_posts": 25,
        "max_post_chars": 280,
        "max_hashtags": 3,
        "max_file_mb": 512,
    },
    "linkedin_post": {
        "require_title": False,
        "ideal_title_chars": 140,
        "max_title_chars": 200,
        "max_body_chars": 3000,
        "max_hashtags": 5,
        "max_file_mb": 5120,
    },
    "newsletter": {
        "require_title": True,
        "ideal_title_chars": 55,
        "max_title_chars": 90,
        "max_body_chars": 50000,
        "max_hashtags": 0,
        "max_file_mb": 25,
    },
}

SRT_TIMECODE_RE = re.compile(
    r"^(\d{2,}):(\d{2}):(\d{2}),(\d{3})[ \t]*-->[ \t]*(\d{2,}):(\d{2}):(\d{2}),(\d{3})(?:[ \t]+[^\n]*)?$"
)
HTML_TAG_RE = re.compile(r"</?[a-zA-Z][^>]{0,40}>")
ASS_TAG_RE = re.compile(r"\{\\[^}]{0,60}\}")
HASHTAG_RE = re.compile(r"^#[A-Za-z0-9_]{1,80}$")
FTC_DISCLOSURE_RE = re.compile(
    r"(?:(?:^|[\s(\[])#(?:ad|sponsored|paidpartnership|partner)\b"
    r"|\b(?:paid\s+partnership|sponsored\s+by|in\s+partnership\s+with|affiliate\s+links?|advertisement)\b)",
    re.IGNORECASE,
)
TOKEN_RE = re.compile(r"[a-z0-9]{2,}")


def parse_iso(raw, field_name: str) -> datetime:
  if not isinstance(raw, str):
    raise TypeError(f"{field_name} must be an ISO timestamp string, got {raw!r}")
  cleaned = raw.strip()
  if not cleaned:
    raise ValueError(f"{field_name} must be a non-empty ISO timestamp string")
  if cleaned.endswith(("Z", "z")):
    cleaned = cleaned[:-1] + "+00:00"
  dt = datetime.fromisoformat(cleaned)
  if dt.tzinfo is None:
    dt = dt.replace(tzinfo=timezone.utc)
  return dt.astimezone(timezone.utc)


def parse_now_iso(raw: str | None) -> datetime:
  if raw is None:
    return datetime.now(timezone.utc).replace(microsecond=0)
  return parse_iso(raw, "--now-iso")


def parse_pos_float(raw, field_name: str, low: float, high: float) -> float:
  if isinstance(raw, bool) or raw is None:
    raise ValueError(f"{field_name} must be a finite number in [{low}, {high}], got {raw!r}")
  try:
    val = float(raw)
  except (TypeError, ValueError) as exc:
    raise ValueError(f"{field_name} must be a finite number in [{low}, {high}], got {raw!r}") from exc
  if not math.isfinite(val) or not (low <= val <= high):
    raise ValueError(f"{field_name} must be finite and in [{low}, {high}], got {raw!r}")
  return val


def is_valid_http_url(raw) -> bool:
  if not isinstance(raw, str):
    return False
  s = raw.strip()
  if not s or any(ch.isspace() for ch in s):
    return False
  try:
    parts = urlsplit(s)
  except ValueError:
    return False
  host = parts.hostname or ""
  labels = host.split(".")
  return (
      parts.scheme.lower() in ("http", "https")
      and len(labels) >= 2
      and all(bool(lbl) for lbl in labels)
  )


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


def sha256_file_streaming(path: Path) -> tuple[str, int]:
  h = hashlib.sha256()
  total = 0
  with open(path, "rb") as f:
    while True:
      chunk = f.read(65536)
      if not chunk:
        break
      h.update(chunk)
      total += len(chunk)
  return h.hexdigest(), total


def compute_canonical_digest(obj: dict) -> str:
  canonical = json.dumps(obj, sort_keys=True, separators=(",", ":"))
  return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def strip_caption_tags(line: str) -> str:
  cleaned = HTML_TAG_RE.sub("", line)
  cleaned = ASS_TAG_RE.sub("", cleaned)
  return cleaned.strip()


def tokenize(text: str) -> set[str]:
  return set(TOKEN_RE.findall(text.lower()))


def jaccard(a: set[str], b: set[str]) -> float:
  if not a or not b:
    return 0.0
  u = a | b
  return len(a & b) / len(u) if u else 0.0


def cmd_validate_srt(args: argparse.Namespace) -> int:
  srt_path = Path(args.srt_file)
  out_path = Path(args.output)
  try:
    ensure_distinct_paths([("--srt-file", srt_path), ("--output", out_path)])
    if args.max_line_chars < 10:
      raise ValueError("--max-line-chars must be >= 10")
    if args.max_lines < 1:
      raise ValueError("--max-lines must be >= 1")
    max_cps = parse_pos_float(args.max_cps, "--max-cps", 1.0, 100.0)
    if not srt_path.exists():
      raise FileNotFoundError(f"SRT file not found: {srt_path}")
    if not srt_path.is_file():
      raise ValueError(f"SRT path is not a regular file: {srt_path}")
    raw_text = srt_path.read_text(encoding="utf-8-sig")
  except (FileNotFoundError, ValueError, TypeError, UnicodeDecodeError, OSError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  normalized = raw_text.replace("\r\n", "\n").replace("\r", "\n").strip()
  if not normalized:
    print("Error: SRT file is empty", file=sys.stderr)
    return 1

  blocks = [b for b in re.split(r"\n[ \t]*\n+", normalized) if b.strip()]
  issues: list[dict] = []
  prev_end_ms: int | None = None
  max_end_ms = 0
  max_obs_cps = 0.0
  max_obs_line = 0
  parsed_cues = 0

  for expected_seq, block in enumerate(blocks, start=1):
    lines = block.split("\n")
    if len(lines) < 2:
      issues.append({"cue": expected_seq, "code": "MALFORMED_CUE_BLOCK", "detail": "Block has fewer than 2 lines"})
      continue

    idx_str = lines[0].strip()
    if not idx_str.isdigit():
      issues.append({"cue": expected_seq, "code": "INVALID_CUE_INDEX", "detail": f"Expected integer index, got {idx_str!r}"})
    elif int(idx_str) != expected_seq:
      issues.append({
          "cue": expected_seq,
          "code": "NON_SEQUENTIAL_INDEX",
          "detail": f"Expected cue index {expected_seq}, got {idx_str}",
      })

    tc_match = SRT_TIMECODE_RE.match(lines[1].strip())
    if not tc_match:
      issues.append({"cue": expected_seq, "code": "INVALID_TIMECODE_SYNTAX", "detail": f"Bad timecode line: {lines[1]!r}"})
      continue

    sh, sm, ss, sms, eh, em, es, ems = (int(x) for x in tc_match.groups())
    if sm >= 60 or ss >= 60 or em >= 60 or es >= 60:
      issues.append({"cue": expected_seq, "code": "INVALID_TIMECODE_RANGE", "detail": f"Minutes/seconds >= 60 in {lines[1]!r}"})
      continue

    start_ms = ((sh * 3600) + (sm * 60) + ss) * 1000 + sms
    end_ms = ((eh * 3600) + (em * 60) + es) * 1000 + ems
    parsed_cues += 1

    if end_ms <= start_ms:
      issues.append({
          "cue": expected_seq,
          "code": "ZERO_OR_NEGATIVE_DURATION",
          "detail": f"end_ms ({end_ms}) <= start_ms ({start_ms})",
      })
    else:
      max_end_ms = max(max_end_ms, end_ms)

    if prev_end_ms is not None and start_ms < prev_end_ms:
      issues.append({
          "cue": expected_seq,
          "code": "TIMECODE_OVERLAP",
          "detail": f"Cue starts at {start_ms}ms before previous cue ended at {prev_end_ms}ms",
      })
    if end_ms > start_ms:
      prev_end_ms = end_ms if prev_end_ms is None else max(prev_end_ms, end_ms)

    caption_lines = [ln for ln in lines[2:] if ln.strip() != ""]
    if not caption_lines:
      issues.append({"cue": expected_seq, "code": "EMPTY_CUE_TEXT", "detail": "Cue contains no caption text"})
      continue

    if len(caption_lines) > args.max_lines:
      issues.append({
          "cue": expected_seq,
          "code": "TOO_MANY_LINES",
          "detail": f"{len(caption_lines)} lines > max_lines ({args.max_lines})",
      })

    visible_total = 0
    for ln_idx, raw_ln in enumerate(caption_lines, start=1):
      vis = strip_caption_tags(raw_ln)
      ln_len = len(vis)
      visible_total += ln_len
      max_obs_line = max(max_obs_line, ln_len)
      if ln_len > args.max_line_chars:
        issues.append({
            "cue": expected_seq,
            "code": "LINE_TOO_LONG",
            "detail": f"Line {ln_idx} has {ln_len} visible chars > max_line_chars ({args.max_line_chars})",
        })

    if end_ms > start_ms:
      dur_secs = (end_ms - start_ms) / 1000.0
      cps = round(visible_total / dur_secs, 2)
      max_obs_cps = max(max_obs_cps, cps)
      if cps > max_cps:
        issues.append({
            "cue": expected_seq,
            "code": "READING_SPEED_TOO_FAST",
            "detail": f"{cps} chars/sec > max_cps ({max_cps}) over {dur_secs:.2f}s",
        })

  passed = len(issues) == 0 and parsed_cues > 0
  report = {
      "schema_version": "1.0",
      "platform": "cue-by-manus",
      "srt_file": str(srt_path),
      "passed": passed,
      "status": "SRT_QA_PASSED" if passed else "SRT_QA_BLOCKED",
      "cue_count": len(blocks),
      "parsed_cues": parsed_cues,
      "total_duration_secs": round(max_end_ms / 1000.0, 3),
      "limits": {
          "max_line_chars": args.max_line_chars,
          "max_lines": args.max_lines,
          "max_cps": max_cps,
      },
      "observed": {
          "max_line_chars": max_obs_line,
          "max_cps": max_obs_cps,
      },
      "issue_count": len(issues),
      "issues": issues,
  }
  write_json(out_path, report)
  print(f"{report['status']}: cues={len(blocks)}, issues={len(issues)} -> {out_path}")
  return 0 if passed else 2


def cmd_audit_repurpose(args: argparse.Namespace) -> int:
  pack_path = Path(args.pack_file)
  out_path = Path(args.output)
  try:
    ensure_distinct_paths([("--pack-file", pack_path), ("--output", out_path)])
    max_overlap = parse_pos_float(args.max_copy_overlap, "--max-copy-overlap", 0.1, 1.0)
    pack = read_json(pack_path, "repurpose pack file")
    if not isinstance(pack, dict):
      raise TypeError("repurpose pack must be a JSON object")
  except (FileNotFoundError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  pillar_id = pack.get("pillar_id")
  pillar_title = pack.get("pillar_title")
  sponsored = pack.get("sponsored")
  utm_campaign_expected = pack.get("utm_campaign", "")
  derivatives = pack.get("derivatives")

  if not isinstance(pillar_id, str) or not pillar_id.strip():
    print("Error: pack missing non-empty string 'pillar_id'", file=sys.stderr)
    return 1
  if not isinstance(pillar_title, str) or not pillar_title.strip():
    print("Error: pack missing non-empty string 'pillar_title'", file=sys.stderr)
    return 1
  if not isinstance(sponsored, bool):
    print("Error: pack 'sponsored' must be a strict JSON boolean (true/false)", file=sys.stderr)
    return 1
  if not isinstance(utm_campaign_expected, str):
    print("Error: pack 'utm_campaign' must be a string", file=sys.stderr)
    return 1
  if not isinstance(derivatives, list) or len(derivatives) == 0:
    print("Error: pack 'derivatives' must be a non-empty JSON array", file=sys.stderr)
    return 1

  blocking_errors: list[str] = []
  warnings: list[str] = []
  asset_results: list[dict] = []
  verified_files: list[dict] = []
  seen_asset_ids: set[str] = set()
  copy_fingerprints: list[tuple[str, str, set[str]]] = []

  for idx, item in enumerate(derivatives):
    if not isinstance(item, dict):
      print(f"Error: derivatives[{idx}] must be a JSON object", file=sys.stderr)
      return 1

    aid = item.get("asset_id")
    plat = item.get("platform")
    title = item.get("title", "")
    body = item.get("body", "")
    posts = item.get("posts")
    hashtags = item.get("hashtags", [])
    cta_url = item.get("cta_url", "")
    media_files = item.get("media_files", [])
    license_cleared = item.get("license_cleared")

    if not isinstance(aid, str) or not aid.strip():
      print(f"Error: derivatives[{idx}] missing non-empty string 'asset_id'", file=sys.stderr)
      return 1
    aid = aid.strip()
    if aid in seen_asset_ids:
      print(f"Error: duplicate asset_id {aid!r}", file=sys.stderr)
      return 1
    seen_asset_ids.add(aid)

    if not isinstance(plat, str) or plat.strip() not in PLATFORM_SPECS:
      print(f"Error: derivatives[{idx}] 'platform' must be one of {sorted(PLATFORM_SPECS.keys())}", file=sys.stderr)
      return 1
    plat = plat.strip()
    spec = PLATFORM_SPECS[plat]

    if not isinstance(title, str) or not isinstance(body, str) or not isinstance(cta_url, str):
      print(f"Error: derivatives[{idx}] title, body, and cta_url must be strings", file=sys.stderr)
      return 1
    if posts is not None and (not isinstance(posts, list) or not all(isinstance(p, str) for p in posts)):
      print(f"Error: derivatives[{idx}].posts must be a JSON array of strings", file=sys.stderr)
      return 1
    if not isinstance(hashtags, list) or not all(isinstance(h, str) for h in hashtags):
      print(f"Error: derivatives[{idx}].hashtags must be a JSON array of strings", file=sys.stderr)
      return 1
    if not isinstance(media_files, list) or not all(isinstance(m, str) for m in media_files):
      print(f"Error: derivatives[{idx}].media_files must be a JSON array of strings", file=sys.stderr)
      return 1
    if license_cleared is not None and not isinstance(license_cleared, bool):
      print(f"Error: derivatives[{idx}].license_cleared must be a boolean when provided", file=sys.stderr)
      return 1

    item_errors: list[str] = []
    item_warnings: list[str] = []
    title_c = title.strip()
    body_c = body.strip()
    cta_c = cta_url.strip()

    # Title checks
    if spec["require_title"] and not title_c:
      item_errors.append(f"MISSING_REQUIRED_TITLE[{aid}]: {plat} requires non-empty title/subject")
    if title_c:
      if len(title_c) > spec["max_title_chars"]:
        item_errors.append(
            f"TITLE_EXCEEDS_LIMIT[{aid}]: {len(title_c)} chars > {spec['max_title_chars']} for {plat}"
        )
      elif len(title_c) > spec["ideal_title_chars"]:
        item_warnings.append(
            f"TITLE_MOBILE_TRUNCATION[{aid}]: {len(title_c)} chars > ideal {spec['ideal_title_chars']} for {plat}"
        )

    # Posts vs body checks
    if plat == "x_thread":
      if not posts or len(posts) < spec["min_posts"] or len(posts) > spec["max_posts"]:
        item_errors.append(
            f"INVALID_THREAD_LENGTH[{aid}]: x_thread requires {spec['min_posts']}..{spec['max_posts']} posts"
        )
      else:
        for p_idx, post_txt in enumerate(posts, start=1):
          pt = post_txt.strip()
          if not pt:
            item_errors.append(f"EMPTY_THREAD_POST[{aid}]: post #{p_idx} is empty")
          elif len(pt) > spec["max_post_chars"]:
            item_errors.append(
                f"THREAD_POST_EXCEEDS_280[{aid}]: post #{p_idx} has {len(pt)} chars > {spec['max_post_chars']}"
            )
    elif plat == "instagram_carousel":
      if posts is not None:
        if len(posts) < spec["min_posts"] or len(posts) > spec["max_posts"]:
          item_errors.append(
              f"INVALID_CAROUSEL_SLIDES[{aid}]: instagram_carousel requires {spec['min_posts']}..{spec['max_posts']} slides"
          )
        for s_idx, slide_txt in enumerate(posts, start=1):
          if not slide_txt.strip():
            item_errors.append(f"EMPTY_CAROUSEL_SLIDE[{aid}]: slide #{s_idx} is empty")
      if not body_c and not posts:
        item_errors.append(f"EMPTY_CONTENT[{aid}]: carousel needs caption body or posts slides")
      elif len(body_c) > spec["max_body_chars"]:
        item_errors.append(f"BODY_EXCEEDS_LIMIT[{aid}]: {len(body_c)} chars > {spec['max_body_chars']}")
    else:
      if not body_c:
        item_errors.append(f"EMPTY_BODY[{aid}]: {plat} requires non-empty body/caption")
      elif len(body_c) > spec["max_body_chars"]:
        item_errors.append(
            f"BODY_EXCEEDS_LIMIT[{aid}]: {len(body_c)} chars > {spec['max_body_chars']} for {plat}"
        )

    # Hashtags checks
    clean_tags = [h.strip() for h in hashtags if h.strip()]
    if len(clean_tags) > spec["max_hashtags"]:
      item_errors.append(
          f"TOO_MANY_HASHTAGS[{aid}]: {len(clean_tags)} > max {spec['max_hashtags']} for {plat}"
      )
    lower_tags: set[str] = set()
    for tag in clean_tags:
      if not HASHTAG_RE.match(tag):
        item_errors.append(f"INVALID_HASHTAG_FORMAT[{aid}]: {tag!r}")
      t_low = tag.lower()
      if t_low in lower_tags:
        item_errors.append(f"DUPLICATE_HASHTAG[{aid}]: {tag!r}")
      lower_tags.add(t_low)

    # Combine text for FTC & copy-paste checks
    posts_joined = "\n".join(p.strip() for p in (posts or []) if p.strip())
    full_text = " ".join(x for x in (title_c, body_c, posts_joined, " ".join(clean_tags)) if x)
    if sponsored and FTC_DISCLOSURE_RE.search(full_text) is None:
      item_errors.append(
          f"MISSING_FTC_DISCLOSURE[{aid}]: sponsored pack requires #ad / Paid partnership / Sponsored by on {plat}"
      )

    # CTA URL & UTM checks
    if cta_c:
      if not is_valid_http_url(cta_c):
        item_errors.append(f"INVALID_CTA_URL[{aid}]: {cta_c!r}")
      elif args.require_utm:
        q = parse_qs(urlsplit(cta_c).query, keep_blank_values=False)
        missing_utm = [k for k in ("utm_source", "utm_medium", "utm_campaign") if not q.get(k)]
        if missing_utm:
          item_errors.append(f"MISSING_UTM_PARAMS[{aid}]: missing {', '.join(missing_utm)}")
        elif utm_campaign_expected.strip() and q["utm_campaign"][0] != utm_campaign_expected.strip():
          item_errors.append(
              f"UTM_CAMPAIGN_MISMATCH[{aid}]: got {q['utm_campaign'][0]!r}, expected {utm_campaign_expected.strip()!r}"
          )

    # License clearance checks
    if media_files:
      if license_cleared is False:
        item_errors.append(f"MEDIA_LICENSE_NOT_CLEARED[{aid}]: license_cleared is explicitly false")
      elif license_cleared is None:
        item_warnings.append(f"MEDIA_LICENSE_UNATTESTED[{aid}]: set license_cleared=true once verified")

    # Optional on-disk media file checks
    max_bytes = spec["max_file_mb"] * 1024 * 1024
    if args.verify_files:
      for raw_mf in media_files:
        mf_clean = raw_mf.strip()
        if not mf_clean:
          item_errors.append(f"EMPTY_MEDIA_PATH[{aid}]")
          continue
        mp = Path(mf_clean)
        if not mp.exists() or not mp.is_file():
          item_errors.append(f"MISSING_MEDIA_FILE[{aid}]: {mf_clean}")
          continue
        try:
          digest, sz = sha256_file_streaming(mp)
        except OSError as exc:
          item_errors.append(f"UNREADABLE_MEDIA_FILE[{aid}]: {mf_clean} ({exc})")
          continue
        if sz == 0:
          item_errors.append(f"EMPTY_MEDIA_FILE[{aid}]: {mf_clean} is 0 bytes")
        elif sz > max_bytes:
          item_errors.append(
              f"MEDIA_FILE_TOO_LARGE[{aid}]: {mf_clean} is {sz} bytes > {spec['max_file_mb']}MB limit for {plat}"
          )
        else:
          verified_files.append({"asset_id": aid, "platform": plat, "path": mf_clean, "size_bytes": sz, "sha256": digest})

    toks = tokenize(f"{body_c} {posts_joined}".strip())
    if len(toks) >= 15:
      copy_fingerprints.append((aid, plat, toks))

    blocking_errors.extend(item_errors)
    warnings.extend(item_warnings)
    asset_results.append({
        "asset_id": aid,
        "platform": plat,
        "passed": len(item_errors) == 0,
        "errors": item_errors,
        "warnings": item_warnings,
    })

  # Cross-platform copy-paste check (only between distinct platforms)
  for i in range(len(copy_fingerprints)):
    aid_a, plat_a, toks_a = copy_fingerprints[i]
    for j in range(i + 1, len(copy_fingerprints)):
      aid_b, plat_b, toks_b = copy_fingerprints[j]
      if plat_a == plat_b:
        continue
      sim = jaccard(toks_a, toks_b)
      if sim > max_overlap:
        blocking_errors.append(
            f"LAZY_CROSS_PLATFORM_COPYPASTE: {aid_a} ({plat_a}) and {aid_b} ({plat_b}) "
            f"share jaccard={sim:.2f} > max_copy_overlap ({max_overlap:.2f})"
        )

  passed = len(blocking_errors) == 0
  report = {
      "schema_version": "1.0",
      "platform": "cue-by-manus",
      "agent_role": "frame-production-qa",
      "pillar_id": pillar_id.strip(),
      "pack_digest": compute_canonical_digest(pack),
      "pillar_title": pillar_title.strip(),
      "sponsored": sponsored,
      "passed": passed,
      "status": "REPURPOSE_QA_PASSED" if passed else "REPURPOSE_QA_BLOCKED",
      "derivative_count": len(derivatives),
      "verified_file_count": len(verified_files),
      "blocking_error_count": len(blocking_errors),
      "warning_count": len(warnings),
      "blocking_errors": blocking_errors,
      "warnings": warnings,
      "asset_results": asset_results,
      "verified_files": verified_files,
  }
  write_json(out_path, report)
  print(
      f"{report['status']}: derivatives={len(derivatives)}, errors={len(blocking_errors)}, "
      f"warnings={len(warnings)} -> {out_path}"
  )
  return 0 if passed else 2


def cmd_build_manifest(args: argparse.Namespace) -> int:
  pack_path = Path(args.pack_file)
  qa_path = Path(args.qa_report)
  out_path = Path(args.output)
  facts_out = Path(args.handoff_facts_output)
  srt_paths = [Path(p.strip()) for p in (args.srt_reports or "").split(",") if p.strip()]

  checks = [
      ("--pack-file", pack_path),
      ("--qa-report", qa_path),
      ("--output", out_path),
      ("--handoff-facts-output", facts_out),
  ]
  for idx, sp in enumerate(srt_paths):
    checks.append((f"--srt-reports[{idx}]", sp))

  try:
    ensure_distinct_paths(checks)
    now_dt = parse_now_iso(args.now_iso)
    pack = read_json(pack_path, "repurpose pack")
    qa = read_json(qa_path, "repurpose QA report")
    if not isinstance(pack, dict) or not isinstance(pack.get("derivatives"), list):
      raise TypeError("repurpose pack must be a JSON object with a 'derivatives' array")
    if not isinstance(qa, dict):
      raise TypeError("repurpose QA report must be a JSON object")
    srt_docs = [(sp, read_json(sp, f"SRT QA report {sp}")) for sp in srt_paths]
  except (FileNotFoundError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  block_errors: list[str] = []
  pillar_id = str(pack.get("pillar_id", "")).strip()
  pillar_title = str(pack.get("pillar_title", "")).strip()
  sponsored = pack.get("sponsored")
  if not pillar_id or not pillar_title or not isinstance(sponsored, bool):
    print("Error: pack missing valid pillar_id, pillar_title, or boolean sponsored", file=sys.stderr)
    return 1

  if qa.get("passed") is not True:
    block_errors.append("REPURPOSE_QA_NOT_PASSED: audit-repurpose report did not pass")
  if str(qa.get("pillar_id", "")).strip() != pillar_id:
    block_errors.append(
        f"PILLAR_ID_MISMATCH: pack pillar_id {pillar_id!r} != QA report {qa.get('pillar_id')!r}"
    )
  if qa.get("sponsored") is not sponsored:
    block_errors.append(
        f"SPONSORED_FLAG_MISMATCH: pack sponsored={sponsored} != QA report sponsored={qa.get('sponsored')!r}"
    )
  expected_pack_digest = qa.get("pack_digest")
  if not isinstance(expected_pack_digest, str) or expected_pack_digest != compute_canonical_digest(pack):
    block_errors.append(
        "PACK_MODIFIED_SINCE_QA: repurpose pack changed after audit-repurpose; re-run audit-repurpose"
    )

  qa_passed_assets: dict[str, str] = {}
  raw_ar = qa.get("asset_results", [])
  if isinstance(raw_ar, list):
    for ar in raw_ar:
      if isinstance(ar, dict) and ar.get("passed") is True and isinstance(ar.get("asset_id"), str):
        qa_passed_assets[ar["asset_id"].strip()] = str(ar.get("platform", "")).strip()

  verified_srts: list[dict] = []
  for sp, sdoc in srt_docs:
    if not isinstance(sdoc, dict) or sdoc.get("passed") is not True:
      block_errors.append(f"SRT_QA_NOT_PASSED: {sp}")
    else:
      verified_srts.append({
          "report_path": str(sp),
          "srt_file": str(sdoc.get("srt_file", "")),
          "cue_count": sdoc.get("cue_count", 0),
      })

  deriv_summaries: list[dict] = []
  hashed_assets: list[dict] = []
  seen_ids: set[str] = set()

  for idx, item in enumerate(pack["derivatives"]):
    if not isinstance(item, dict):
      print(f"Error: derivatives[{idx}] must be a JSON object", file=sys.stderr)
      return 1
    aid = str(item.get("asset_id", "")).strip()
    plat = str(item.get("platform", "")).strip()
    if not aid or plat not in PLATFORM_SPECS or aid in seen_ids:
      print(f"Error: invalid or duplicate derivative at index {idx}", file=sys.stderr)
      return 1
    seen_ids.add(aid)
    if qa.get("passed") is True and (aid not in qa_passed_assets or qa_passed_assets[aid] != plat):
      block_errors.append(
          f"UNAUDITED_DERIVATIVE[{aid}]: derivative ({plat}) was not present/passed in audit-repurpose report"
      )

    mfiles = item.get("media_files", [])
    if not isinstance(mfiles, list) or not all(isinstance(m, str) for m in mfiles):
      print(f"Error: derivatives[{idx}].media_files must be an array of strings", file=sys.stderr)
      return 1

    asset_files_for_deriv: list[str] = []
    for raw_mf in mfiles:
      mf = raw_mf.strip()
      if not mf:
        block_errors.append(f"EMPTY_MEDIA_PATH[{aid}]")
        continue
      mp = Path(mf)
      if not mp.exists() or not mp.is_file():
        block_errors.append(f"MISSING_ASSET_FILE[{aid}]: {mf}")
        continue
      try:
        digest, sz = sha256_file_streaming(mp)
      except OSError as exc:
        block_errors.append(f"UNREADABLE_ASSET_FILE[{aid}]: {mf} ({exc})")
        continue
      if sz == 0:
        block_errors.append(f"ZERO_BYTE_ASSET_FILE[{aid}]: {mf}")
        continue
      asset_files_for_deriv.append(mf)
      hashed_assets.append({
          "asset_id": aid,
          "platform": plat,
          "path": mf,
          "size_bytes": sz,
          "sha256": digest,
      })

    deriv_summaries.append({
        "asset_id": aid,
        "platform": plat,
        "title": str(item.get("title", "")).strip(),
        "cta_url": str(item.get("cta_url", "")).strip(),
        "media_file_count": len(asset_files_for_deriv),
    })

  if block_errors:
    blocked = {
        "schema_version": "1.0",
        "platform": "cue-by-manus",
        "status": "MANIFEST_BLOCKED",
        "created_at": now_dt.isoformat(),
        "pillar_id": pillar_id,
        "errors": block_errors,
    }
    write_json(out_path, blocked)
    print(f"MANIFEST_BLOCKED: {len(block_errors)} error(s) -> {out_path}")
    return 2

  manifest_core = {
      "schema_version": "1.0",
      "platform": "cue-by-manus",
      "agent_role": "frame-production-qa",
      "status": "READY_FOR_DELIVERY",
      "created_at": now_dt.isoformat(),
      "pillar_id": pillar_id,
      "pillar_title": pillar_title,
      "sponsored": sponsored,
      "sponsor_name": str(pack.get("sponsor_name", "")).strip(),
      "utm_campaign": str(pack.get("utm_campaign", "")).strip(),
      "qa_report_path": str(qa_path),
      "derivatives": deriv_summaries,
      "assets": hashed_assets,
      "srt_reports_verified": verified_srts,
  }
  manifest = dict(manifest_core)
  manifest["manifest_digest"] = compute_canonical_digest(manifest_core)
  write_json(out_path, manifest)

  handoff_facts = [
      {
          "statement": (
              f"Multi-platform repurpose QA passed for pillar '{pillar_id}' "
              f"({len(deriv_summaries)} derivatives, sponsored={sponsored})"
          ),
          "evidence": str(qa_path),
      },
      {
          "statement": (
              f"Signed Delivery Readiness Manifest READY_FOR_DELIVERY with {len(hashed_assets)} SHA-256-hashed "
              f"media asset(s) and digest {manifest['manifest_digest'][:16]}..."
          ),
          "evidence": str(out_path),
      },
  ]
  for srt_info in verified_srts:
    handoff_facts.append({
        "statement": f"SRT caption QA passed for {srt_info['srt_file']} ({srt_info['cue_count']} cues)",
        "evidence": srt_info["report_path"],
    })
  write_json(facts_out, handoff_facts)
  print(
      f"OK: Built READY_FOR_DELIVERY manifest ({len(deriv_summaries)} derivatives, "
      f"{len(hashed_assets)} hashed files) -> {out_path} & {facts_out}"
  )
  return 0


def build_parser() -> argparse.ArgumentParser:
  parser = argparse.ArgumentParser(description="Cue by Manus Content Creator Production & QA Gate CLI (Frame)")
  sub = parser.add_subparsers(dest="command", required=True)

  p_srt = sub.add_parser("validate-srt", help="Validate .srt captions for timing, overlaps, wrapping, and CPS")
  p_srt.add_argument("--srt-file", required=True)
  p_srt.add_argument("--max-line-chars", type=int, required=True)
  p_srt.add_argument("--max-lines", type=int, required=True)
  p_srt.add_argument("--max-cps", type=float, required=True)
  p_srt.add_argument("--output", required=True)

  p_ar = sub.add_parser("audit-repurpose", help="Audit multi-platform repurposing pack, FTC, UTMs, and assets")
  p_ar.add_argument("--pack-file", required=True)
  p_ar.add_argument("--max-copy-overlap", type=float, required=True)
  p_ar.add_argument("--require-utm", action="store_true")
  p_ar.add_argument("--verify-files", action="store_true")
  p_ar.add_argument("--output", required=True)

  p_bm = sub.add_parser("build-manifest", help="Build SHA-256 Delivery Readiness Manifest and Hop 3->4 facts")
  p_bm.add_argument("--pack-file", required=True)
  p_bm.add_argument("--qa-report", required=True)
  p_bm.add_argument("--srt-reports", default="")
  p_bm.add_argument("--now-iso", default=None)
  p_bm.add_argument("--output", required=True)
  p_bm.add_argument("--handoff-facts-output", required=True)

  return parser


def main() -> int:
  parser = build_parser()
  args = parser.parse_args()
  dispatch = {
      "validate-srt": cmd_validate_srt,
      "audit-repurpose": cmd_audit_repurpose,
      "build-manifest": cmd_build_manifest,
  }
  try:
    return dispatch[args.command](args)
  except (OSError, ValueError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1


if __name__ == "__main__":
  sys.exit(main())
