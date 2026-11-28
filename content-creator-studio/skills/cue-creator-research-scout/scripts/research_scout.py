#!/usr/bin/env python3
"""Cue by Manus Content Creator Research Scout CLI (Agent 1: Radar).

Scores scraped trend signals against freshness, saturation, deduplication, and
creator archive cannibalization; enforces primary-source verification gates on
factual claims; and builds Hop 1 -> Hop 2 Research Briefs + verified_facts.json
for Cue Multi-Agent Group Chats. Pure Python 3 stdlib only.

Exit codes:
  0 - Success / research verified
  1 - Invalid arguments, missing file, malformed JSON, or schema error
  2 - Guardrail gate blocked (unverified/stale claims or disqualified topic)
"""

import argparse
import contextlib
import json
import math
import os
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

ALLOWED_TIERS = frozenset({"primary", "reputable", "community", "unverified"})
ALLOWED_FORMATS = frozenset({
    "short_video",
    "long_video",
    "podcast",
    "newsletter",
    "carousel",
    "thread",
})
TRACKING_QUERY_PREFIXES = ("utm_",)
TRACKING_QUERY_KEYS = frozenset({"fbclid", "gclid", "mc_cid", "mc_eid", "ref", "si", "igsh"})
STOP_WORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "how",
    "in", "into", "is", "it", "my", "of", "on", "or", "our", "that", "the",
    "this", "to", "vs", "what", "why", "with", "you", "your",
})
TOKEN_RE = re.compile(r"[a-z0-9]{2,}")
STAT_PATTERNS = (
    re.compile(r"\b\d+(?:\.\d+)?%"),
    re.compile(r"[$€£¥]\s?\d+(?:,\d{3})*(?:\.\d+)?"),
    re.compile(r"\b\d+(?:\.\d+)?\s*(?:million|billion|thousand|trillion)\b", re.IGNORECASE),
    re.compile(r"\b\d+(?:\.\d+)?x\b", re.IGNORECASE),
    re.compile(r"\b\d{1,3}(?:,\d{3})+\b"),
)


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


def parse_score(raw, field_name: str, low: float = 0.0, high: float = 100.0) -> float:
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


def canonicalize_url(raw: str) -> str:
  parts = urlsplit(raw.strip())
  scheme = parts.scheme.lower()
  netloc = parts.netloc.lower()
  path = parts.path.rstrip("/") or "/"
  filtered_q = [
      (k, v)
      for k, v in parse_qsl(parts.query, keep_blank_values=False)
      if k.lower() not in TRACKING_QUERY_KEYS
      and not any(k.lower().startswith(p) for p in TRACKING_QUERY_PREFIXES)
  ]
  filtered_q.sort()
  return urlunsplit((scheme, netloc, path, urlencode(filtered_q), ""))


def tokenize(text: str) -> set[str]:
  return {t for t in TOKEN_RE.findall(text.lower()) if t not in STOP_WORDS}


def jaccard(a: set[str], b: set[str]) -> float:
  if not a or not b:
    return 0.0
  union = a | b
  return len(a & b) / len(union) if union else 0.0


def contains_stat(text: str) -> bool:
  return any(pat.search(text) is not None for pat in STAT_PATTERNS)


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


def cmd_score_signals(args: argparse.Namespace) -> int:
  sig_path = Path(args.signals_file)
  out_path = Path(args.output)
  path_checks = [("--signals-file", sig_path), ("--output", out_path)]
  hist_path = Path(args.history_file) if args.history_file else None
  if hist_path is not None:
    path_checks.append(("--history-file", hist_path))

  try:
    ensure_distinct_paths(path_checks)
    if args.top_n < 1:
      raise ValueError("--top-n must be >= 1")
    if args.max_age_days < 1:
      raise ValueError("--max-age-days must be >= 1")
    min_score = parse_score(args.min_score, "--min-score", 0.0, 100.0)
    overlap_thresh = parse_score(args.history_overlap_threshold, "--history-overlap-threshold", 0.05, 1.0)
    now_dt = parse_now_iso(args.now_iso)

    signals = read_json(sig_path, "signals file")
    if not isinstance(signals, list):
      raise TypeError("signals file must be a JSON array")

    history_entries: list[tuple[str, set[str]]] = []
    if hist_path is not None:
      hist_raw = read_json(hist_path, "history file")
      if not isinstance(hist_raw, list):
        raise TypeError("history file must be a JSON array")
      for idx, item in enumerate(hist_raw):
        if not isinstance(item, dict):
          raise TypeError(f"history[{idx}] must be a JSON object")
        htitle = item.get("title")
        if not isinstance(htitle, str) or not htitle.strip():
          raise ValueError(f"history[{idx}] missing non-empty string 'title'")
        htags = item.get("tags", [])
        if not isinstance(htags, list) or not all(isinstance(t, str) for t in htags):
          raise ValueError(f"history[{idx}].tags must be a JSON array of strings")
        history_entries.append((htitle.strip(), tokenize(htitle + " " + " ".join(htags))))
  except (FileNotFoundError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  candidates: list[dict] = []
  disqualified: list[dict] = []

  for idx, raw in enumerate(signals):
    if not isinstance(raw, dict):
      print(f"Error: signals[{idx}] must be a JSON object", file=sys.stderr)
      return 1

    sig_id = raw.get("id")
    title = raw.get("title")
    platform = raw.get("platform")
    source_url = raw.get("source_url")
    tags = raw.get("tags", [])
    if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
      print(f"Error: signals[{idx}].tags must be a JSON array of strings", file=sys.stderr)
      return 1

    try:
      velocity = parse_score(raw.get("velocity_score"), f"signals[{idx}].velocity_score")
      aud_fit = parse_score(raw.get("audience_fit"), f"signals[{idx}].audience_fit")
      novelty = parse_score(raw.get("novelty_score"), f"signals[{idx}].novelty_score")
      saturation = parse_score(raw.get("saturation_score"), f"signals[{idx}].saturation_score")
    except ValueError as exc:
      print(f"Error: {exc}", file=sys.stderr)
      return 1

    reasons: list[str] = []
    if not isinstance(sig_id, str) or not sig_id.strip():
      reasons.append("MISSING_SIGNAL_ID")
      sig_id_clean = f"invalid_{idx}"
    else:
      sig_id_clean = sig_id.strip()

    if not isinstance(title, str) or not title.strip():
      reasons.append("MISSING_TITLE")
      title_clean = ""
    else:
      title_clean = title.strip()

    if not isinstance(platform, str) or not platform.strip():
      reasons.append("MISSING_PLATFORM")
      platform_clean = ""
    else:
      platform_clean = platform.strip().lower()

    if not is_valid_http_url(source_url):
      reasons.append("INVALID_OR_MISSING_SOURCE_URL")
      canon_url = ""
    else:
      canon_url = canonicalize_url(source_url)

    age_days: float | None = None
    pub_iso = ""
    try:
      pub_dt = parse_iso(raw.get("published_at"), f"signals[{idx}].published_at")
      pub_iso = pub_dt.isoformat()
      delta_days = (now_dt - pub_dt).total_seconds() / 86400.0
      if delta_days < -1.0:
        reasons.append(f"FUTURE_TIMESTAMP_INVALID: published_at {pub_iso} is >24h ahead of now")
      elif delta_days > args.max_age_days:
        reasons.append(f"STALE_SIGNAL: age {delta_days:.1f}d > max_age_days {args.max_age_days}")
      age_days = max(0.0, delta_days)
    except (ValueError, TypeError) as exc:
      reasons.append(f"INVALID_PUBLISHED_AT: {exc}")

    # Check creator archive overlap
    sig_tokens = tokenize(title_clean + " " + " ".join(tags))
    max_hist_sim = 0.0
    matched_hist_title = ""
    for h_title, h_toks in history_entries:
      sim = jaccard(sig_tokens, h_toks)
      if sim > max_hist_sim:
        max_hist_sim = sim
        matched_hist_title = h_title
    if history_entries and max_hist_sim >= overlap_thresh:
      reasons.append(
          f"CREATOR_ARCHIVE_OVERLAP: jaccard={max_hist_sim:.2f} >= {overlap_thresh:.2f} with {matched_hist_title!r}"
      )

    if reasons:
      disqualified.append({
          "id": sig_id_clean,
          "title": title_clean,
          "platform": platform_clean,
          "source_url": source_url if isinstance(source_url, str) else "",
          "reasons": reasons,
      })
      continue

    assert age_days is not None
    freshness = max(20.0, 100.0 - (80.0 * (age_days / float(args.max_age_days))))
    gap_score = 100.0 - saturation
    opp_score = round(
        0.30 * velocity
        + 0.30 * aud_fit
        + 0.20 * novelty
        + 0.15 * gap_score
        + 0.05 * freshness,
        2,
    )

    candidates.append({
        "id": sig_id_clean,
        "title": title_clean,
        "platform": platform_clean,
        "source_url": source_url.strip(),
        "canonical_url": canon_url,
        "published_at": pub_iso,
        "age_days": round(age_days, 2),
        "format_hint": raw.get("format_hint") if isinstance(raw.get("format_hint"), str) else "",
        "tags": [t.strip() for t in tags if t.strip()],
        "scores": {
            "velocity": velocity,
            "audience_fit": aud_fit,
            "novelty": novelty,
            "saturation": saturation,
            "gap": round(gap_score, 2),
            "freshness": round(freshness, 2),
        },
        "opportunity_score": opp_score,
        "_tokens": sig_tokens,
    })

  # Sort highest opportunity first so dedupe keeps the strongest signal deterministically
  candidates.sort(key=lambda c: (-c["opportunity_score"], -c["scores"]["audience_fit"], c["id"]))

  seen_ids: set[str] = set()
  seen_urls: set[str] = set()
  kept: list[dict] = []
  kept_tokens: list[tuple[str, set[str]]] = []

  for cand in candidates:
    dup_reason = None
    if cand["id"] in seen_ids:
      dup_reason = f"DUPLICATE_SIGNAL_ID: {cand['id']}"
    elif cand["canonical_url"] in seen_urls:
      dup_reason = f"DUPLICATE_SIGNAL_URL: {cand['canonical_url']}"
    else:
      for prev_id, prev_toks in kept_tokens:
        sim = jaccard(cand["_tokens"], prev_toks)
        if sim >= 0.75:
          dup_reason = f"DUPLICATE_SIGNAL_TOPIC: jaccard={sim:.2f} with {prev_id}"
          break

    if dup_reason:
      disqualified.append({
          "id": cand["id"],
          "title": cand["title"],
          "platform": cand["platform"],
          "source_url": cand["source_url"],
          "opportunity_score": cand["opportunity_score"],
          "reasons": [dup_reason],
      })
      continue

    if cand["opportunity_score"] < min_score:
      disqualified.append({
          "id": cand["id"],
          "title": cand["title"],
          "platform": cand["platform"],
          "source_url": cand["source_url"],
          "opportunity_score": cand["opportunity_score"],
          "reasons": [f"BELOW_MIN_SCORE: {cand['opportunity_score']} < {min_score}"],
      })
      continue

    seen_ids.add(cand["id"])
    seen_urls.add(cand["canonical_url"])
    kept_tokens.append((cand["id"], cand["_tokens"]))
    clean_cand = {k: v for k, v in cand.items() if k != "_tokens"}
    kept.append(clean_cand)

  top_qualified = kept[: args.top_n]
  report = {
      "schema_version": "1.0",
      "platform": "cue-by-manus",
      "scored_at": now_dt.isoformat(),
      "parameters": {
          "max_age_days": args.max_age_days,
          "min_score": min_score,
          "top_n": args.top_n,
          "history_overlap_threshold": overlap_thresh,
      },
      "status": "TOPICS_RANKED" if top_qualified else "NO_QUALIFIED_TOPICS",
      "total_signals": len(signals),
      "qualified_total_before_cap": len(kept),
      "qualified_count": len(top_qualified),
      "disqualified_count": len(disqualified),
      "qualified": top_qualified,
      "disqualified": disqualified,
  }
  write_json(out_path, report)
  print(
      f"OK: {report['status']} ({len(top_qualified)} qualified / {len(disqualified)} disqualified) -> {out_path}"
  )
  return 0


def cmd_verify_claims(args: argparse.Namespace) -> int:
  claims_path = Path(args.claims_file)
  out_path = Path(args.output)
  try:
    ensure_distinct_paths([("--claims-file", claims_path), ("--output", out_path)])
    if args.max_source_age_days < 1:
      raise ValueError("--max-source-age-days must be >= 1")
    now_dt = parse_now_iso(args.now_iso)
    claims = read_json(claims_path, "claims file")
    if not isinstance(claims, list) or len(claims) == 0:
      raise ValueError("claims file must be a non-empty JSON array of claim objects")
  except (FileNotFoundError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  verified: list[dict] = []
  blocked: list[dict] = []
  seen_ids: set[str] = set()

  for idx, item in enumerate(claims):
    if not isinstance(item, dict):
      print(f"Error: claims[{idx}] must be a JSON object", file=sys.stderr)
      return 1

    reasons: list[str] = []
    cid = item.get("claim_id")
    if not isinstance(cid, str) or not cid.strip():
      reasons.append("MISSING_CLAIM_ID")
      cid_clean = f"claim_{idx}"
    else:
      cid_clean = cid.strip()
      if cid_clean in seen_ids:
        reasons.append(f"DUPLICATE_CLAIM_ID: {cid_clean}")
      seen_ids.add(cid_clean)

    claim_text = item.get("claim")
    if not isinstance(claim_text, str) or not claim_text.strip():
      reasons.append("MISSING_CLAIM_TEXT")
      claim_clean = ""
    else:
      claim_clean = claim_text.strip()

    quote = item.get("quote_or_stat")
    if not isinstance(quote, str) or not quote.strip():
      reasons.append("MISSING_QUOTE_OR_STAT")
      quote_clean = ""
    else:
      quote_clean = quote.strip()

    source_url = item.get("source_url")
    if not is_valid_http_url(source_url):
      reasons.append("INVALID_OR_MISSING_SOURCE_URL")
      url_clean = ""
    else:
      url_clean = source_url.strip()

    tier_raw = item.get("source_tier")
    tier = tier_raw.strip().lower() if isinstance(tier_raw, str) else ""
    if tier not in ALLOWED_TIERS:
      reasons.append(f"INVALID_SOURCE_TIER: expected one of {sorted(ALLOWED_TIERS)}, got {tier_raw!r}")
    elif tier == "unverified":
      reasons.append("UNVERIFIED_SOURCE_TIER")

    ret_iso = ""
    try:
      ret_dt = parse_iso(item.get("retrieved_at"), f"claims[{idx}].retrieved_at")
      ret_iso = ret_dt.isoformat()
      ret_age = (now_dt - ret_dt).total_seconds() / 86400.0
      if ret_age < -1.0:
        reasons.append(f"FUTURE_RETRIEVED_AT: {ret_iso}")
      elif ret_age > args.max_source_age_days:
        reasons.append(f"STALE_RETRIEVAL: {ret_age:.1f}d > {args.max_source_age_days}d")
    except (ValueError, TypeError) as exc:
      reasons.append(f"INVALID_RETRIEVED_AT: {exc}")

    pub_iso = None
    raw_pub = item.get("published_at")
    if raw_pub is not None and raw_pub != "":
      try:
        pub_dt = parse_iso(raw_pub, f"claims[{idx}].published_at")
        pub_iso = pub_dt.isoformat()
        pub_age = (now_dt - pub_dt).total_seconds() / 86400.0
        if pub_age < -1.0:
          reasons.append(f"FUTURE_PUBLISHED_AT: {pub_iso}")
        elif pub_age > args.max_source_age_days:
          reasons.append(f"STALE_SOURCE_PUBLICATION: {pub_age:.1f}d > {args.max_source_age_days}d")
      except (ValueError, TypeError) as exc:
        reasons.append(f"INVALID_PUBLISHED_AT: {exc}")

    is_stat = contains_stat(claim_clean) or contains_stat(quote_clean)
    if args.require_primary_for_stats and is_stat and tier not in ("primary", "reputable"):
      reasons.append(
          f"STAT_REQUIRES_PRIMARY_OR_REPUTABLE_SOURCE: quantitative claim backed only by tier={tier!r}"
      )

    record = {
        "claim_id": cid_clean,
        "claim": claim_clean,
        "quote_or_stat": quote_clean,
        "source_url": url_clean,
        "source_tier": tier,
        "contains_stat": is_stat,
        "published_at": pub_iso,
        "retrieved_at": ret_iso,
    }
    if reasons:
      record["reasons"] = reasons
      blocked.append(record)
    else:
      verified.append(record)

  passed = len(blocked) == 0 and len(verified) > 0
  report = {
      "schema_version": "1.0",
      "platform": "cue-by-manus",
      "verified_at": now_dt.isoformat(),
      "passed": passed,
      "status": "RESEARCH_VERIFIED" if passed else "RESEARCH_GATE_BLOCKED",
      "require_primary_for_stats": bool(args.require_primary_for_stats),
      "max_source_age_days": args.max_source_age_days,
      "verified_count": len(verified),
      "blocked_count": len(blocked),
      "verified_claims": verified,
      "blocked_claims": blocked,
  }
  write_json(out_path, report)
  print(f"{report['status']}: verified={len(verified)}, blocked={len(blocked)} -> {out_path}")
  return 0 if passed else 2


def cmd_build_brief(args: argparse.Namespace) -> int:
  shortlist_path = Path(args.shortlist_file)
  claims_path = Path(args.verified_claims_file)
  out_path = Path(args.output)
  facts_out = Path(args.handoff_facts_output)
  md_out = Path(args.markdown_output) if args.markdown_output else None

  checks = [
      ("--shortlist-file", shortlist_path),
      ("--verified-claims-file", claims_path),
      ("--output", out_path),
      ("--handoff-facts-output", facts_out),
  ]
  if md_out is not None:
    checks.append(("--markdown-output", md_out))

  try:
    ensure_distinct_paths(checks)
    for field_name, val in (
        ("--topic-id", args.topic_id),
        ("--target-audience", args.target_audience),
        ("--angle", args.angle),
    ):
      if not val.strip():
        raise ValueError(f"{field_name} must be non-empty")
    now_dt = parse_now_iso(args.now_iso)
    shortlist = read_json(shortlist_path, "shortlist file")
    claims_rep = read_json(claims_path, "verified claims report")
    if not isinstance(shortlist, dict) or not isinstance(shortlist.get("qualified"), list):
      raise TypeError("shortlist file must be a score-signals JSON object with a 'qualified' array")
    if not isinstance(claims_rep, dict) or not isinstance(claims_rep.get("verified_claims"), list):
      raise TypeError("verified claims report must be a verify-claims JSON object")
  except (FileNotFoundError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  block_errors: list[str] = []
  if claims_rep.get("passed") is not True:
    block_errors.append("CLAIMS_NOT_VERIFIED: verify-claims report did not pass")
  verified_claims = claims_rep.get("verified_claims", [])
  if not verified_claims:
    block_errors.append("NO_VERIFIED_CLAIMS: at least 1 verified claim is required for Hop 1 brief")

  topic_id = args.topic_id.strip()
  selected = None
  for item in shortlist.get("qualified", []):
    if isinstance(item, dict) and item.get("id") == topic_id:
      selected = item
      break

  if selected is None:
    disq_list = shortlist.get("disqualified", [])
    if isinstance(disq_list, list) and any(isinstance(d, dict) and d.get("id") == topic_id for d in disq_list):
      block_errors.append(f"TOPIC_DISQUALIFIED: {topic_id!r} was disqualified in score-signals")
    else:
      print(f"Error: --topic-id {topic_id!r} not found in shortlist file", file=sys.stderr)
      return 1

  if block_errors:
    blocked_doc = {
        "schema_version": "1.0",
        "platform": "cue-by-manus",
        "status": "BRIEF_BLOCKED",
        "created_at": now_dt.isoformat(),
        "errors": block_errors,
    }
    write_json(out_path, blocked_doc)
    print(f"BRIEF_BLOCKED: {len(block_errors)} error(s) -> {out_path}")
    return 2

  assert selected is not None
  clean_claims: list[dict] = []
  seen_brief_cids: set[str] = set()
  for idx, c in enumerate(verified_claims):
    if not isinstance(c, dict):
      print(f"Error: verified_claims[{idx}] must be a JSON object", file=sys.stderr)
      return 1
    for req in ("claim_id", "claim", "quote_or_stat", "source_url"):
      val = c.get(req)
      if not isinstance(val, str) or not val.strip():
        print(f"Error: verified_claims[{idx}] missing non-empty string {req!r}", file=sys.stderr)
        return 1
    cid_c = c["claim_id"].strip()
    if cid_c in seen_brief_cids:
      print(f"Error: duplicate claim_id {cid_c!r} in verified_claims", file=sys.stderr)
      return 1
    seen_brief_cids.add(cid_c)
    if not is_valid_http_url(c["source_url"]):
      print(f"Error: verified_claims[{idx}] has invalid source_url {c['source_url']!r}", file=sys.stderr)
      return 1
    tier_c = str(c.get("source_tier", "")).strip().lower()
    if tier_c not in ("primary", "reputable", "community"):
      print(f"Error: verified_claims[{idx}] has disallowed source_tier {tier_c!r}", file=sys.stderr)
      return 1
    clean_claims.append({
        "claim_id": cid_c,
        "claim": c["claim"].strip(),
        "quote_or_stat": c["quote_or_stat"].strip(),
        "source_url": c["source_url"].strip(),
        "source_tier": tier_c,
    })

  topic_url = str(selected.get("source_url", "")).strip()
  if not is_valid_http_url(topic_url):
    print("Error: selected topic missing valid source_url", file=sys.stderr)
    return 1

  brief_id = f"brief_{topic_id}_{now_dt.strftime('%Y%m%d')}"
  brief = {
      "schema_version": "1.0",
      "platform": "cue-by-manus",
      "agent_role": "radar-research-scout",
      "status": "READY_FOR_SCRIPTING",
      "brief_id": brief_id,
      "created_at": now_dt.isoformat(),
      "topic": {
          "id": selected["id"],
          "title": selected.get("title", ""),
          "platform": selected.get("platform", ""),
          "source_url": topic_url,
          "opportunity_score": selected.get("opportunity_score"),
          "tags": selected.get("tags", []),
      },
      "editorial_direction": {
          "target_audience": args.target_audience.strip(),
          "primary_format": args.primary_format,
          "unique_angle": args.angle.strip(),
      },
      "verified_claim_ids": [c["claim_id"] for c in clean_claims],
      "verified_claims": clean_claims,
  }
  write_json(out_path, brief)

  # Build /cue-dream-group-orchestrator compatible verified_facts.json for Hop 1 -> Hop 2
  handoff_facts = [
      {
          "statement": (
              f"Selected topic '{brief['topic']['title']}' (id={topic_id}, "
              f"opportunity_score={brief['topic']['opportunity_score']}) for {args.primary_format}: "
              f"angle='{args.angle.strip()}'"
          ),
          "evidence": topic_url,
      },
      {
          "statement": (
              f"Compiled Research Brief {brief_id} with {len(clean_claims)} verified claim(s) "
              f"for audience '{args.target_audience.strip()}'"
          ),
          "evidence": str(out_path),
      },
  ]
  for c in clean_claims:
    handoff_facts.append({
        "statement": f"[{c['claim_id']}] {c['claim']} | Proof: {c['quote_or_stat']}",
        "evidence": c["source_url"],
    })
  write_json(facts_out, handoff_facts)

  if md_out is not None:
    lines = [
        f"# Research Brief: {brief['topic']['title']}",
        f"_Brief ID: `{brief_id}` | Format: `{args.primary_format}` | Opportunity Score: `{brief['topic']['opportunity_score']}`_",
        "",
        "## Editorial Direction",
        f"- **Target Audience**: {args.target_audience.strip()}",
        f"- **Unique Angle**: {args.angle.strip()}",
        f"- **Primary Signal**: {topic_url}",
        "",
        "## Verified Claims (Use Exact Claim IDs in Script)",
    ]
    for c in clean_claims:
      lines.append(
          f"- **`{c['claim_id']}`** ({c['source_tier']}): {c['claim']} — _{c['quote_or_stat']}_ ([source]({c['source_url']}))"
      )
    lines.append("")
    write_text_atomic(md_out, "\n".join(lines))

  print(
      f"OK: Built Research Brief {brief_id} ({len(clean_claims)} verified claims) -> {out_path} & {facts_out}"
  )
  return 0


def build_parser() -> argparse.ArgumentParser:
  parser = argparse.ArgumentParser(description="Cue by Manus Content Creator Research Scout CLI (Radar)")
  sub = parser.add_subparsers(dest="command", required=True)

  p_ss = sub.add_parser("score-signals", help="Score, dedupe, and anti-cannibalize trend signals")
  p_ss.add_argument("--signals-file", required=True)
  p_ss.add_argument("--history-file", default=None)
  p_ss.add_argument("--history-overlap-threshold", type=float, default=0.55)
  p_ss.add_argument("--max-age-days", type=int, required=True)
  p_ss.add_argument("--min-score", type=float, required=True)
  p_ss.add_argument("--top-n", type=int, required=True)
  p_ss.add_argument("--now-iso", default=None)
  p_ss.add_argument("--output", required=True)

  p_vc = sub.add_parser("verify-claims", help="Enforce source-tier and freshness gate on research claims")
  p_vc.add_argument("--claims-file", required=True)
  p_vc.add_argument("--max-source-age-days", type=int, required=True)
  p_vc.add_argument("--require-primary-for-stats", action="store_true")
  p_vc.add_argument("--now-iso", default=None)
  p_vc.add_argument("--output", required=True)

  p_bb = sub.add_parser("build-brief", help="Compile Hop 1 Research Brief and handoff verified_facts.json")
  p_bb.add_argument("--topic-id", required=True)
  p_bb.add_argument("--shortlist-file", required=True)
  p_bb.add_argument("--verified-claims-file", required=True)
  p_bb.add_argument("--target-audience", required=True)
  p_bb.add_argument("--primary-format", required=True, choices=sorted(ALLOWED_FORMATS))
  p_bb.add_argument("--angle", required=True)
  p_bb.add_argument("--now-iso", default=None)
  p_bb.add_argument("--output", required=True)
  p_bb.add_argument("--markdown-output", default=None)
  p_bb.add_argument("--handoff-facts-output", required=True)

  return parser


def main() -> int:
  parser = build_parser()
  args = parser.parse_args()
  dispatch = {
      "score-signals": cmd_score_signals,
      "verify-claims": cmd_verify_claims,
      "build-brief": cmd_build_brief,
  }
  try:
    return dispatch[args.command](args)
  except (OSError, ValueError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1


if __name__ == "__main__":
  sys.exit(main())
