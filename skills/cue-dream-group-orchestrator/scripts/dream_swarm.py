#!/usr/bin/env python3
"""Cue by Manus Dream & Group Orchestrator CLI.

Enforces evidence-backed, hop-bounded, SHA-256-verified handoff packets for
Cue Multi-Agent Group Chats, and runs deterministic Dream Memory consolidation
with deduplication, contradiction deprecation, and episodic pruning.
Pure Python 3 stdlib only.

Exit codes:
  0 - Success / valid handoff
  1 - Invalid arguments, missing file, or malformed JSON
  2 - Handoff rejected (hop limit, zero budget, tampered digest, expired, or missing evidence)
"""

import argparse
import contextlib
import hashlib
import json
import math
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path


def parse_iso(raw, field_name: str = "timestamp") -> datetime:
  """Strictly parse a required non-empty ISO timestamp into UTC."""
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


def parse_decimal(raw, field_name: str) -> Decimal:
  if isinstance(raw, bool):
    raise TypeError(f"{field_name} must be a valid decimal, got boolean {raw!r}")
  try:
    val = Decimal(str(raw))
  except (InvalidOperation, ValueError) as exc:
    raise ValueError(f"{field_name} must be a valid decimal, got {raw!r}") from exc
  if not val.is_finite():
    raise ValueError(f"{field_name} must be finite, got {raw!r}")
  return val


def parse_strict_bool(raw, field_name: str, default: bool = False) -> bool:
  if raw is None:
    return default
  if isinstance(raw, bool):
    return raw
  if isinstance(raw, str):
    low = raw.strip().lower()
    if low in ("true", "yes", "1"):
      return True
    if low in ("false", "no", "0", ""):
      return False
  raise ValueError(f"{field_name} must be a boolean, got {raw!r}")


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


def write_json(path: Path, payload: dict) -> None:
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


def compute_handoff_digest(packet_core: dict) -> str:
  canonical = json.dumps(packet_core, sort_keys=True, separators=(",", ":"))
  return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def validate_facts_list(facts) -> list[str]:
  errors = []
  if not isinstance(facts, list) or len(facts) == 0:
    return ["verified_facts must be a non-empty JSON array of {statement, evidence} objects"]
  for idx, item in enumerate(facts):
    if not isinstance(item, dict):
      errors.append(f"fact[{idx}] must be an object")
      continue
    stmt = item.get("statement")
    evid = item.get("evidence")
    if not isinstance(stmt, str) or not stmt.strip():
      errors.append(f"fact[{idx}] missing non-empty string 'statement'")
    if not isinstance(evid, str) or not evid.strip():
      errors.append(f"fact[{idx}] missing non-empty string 'evidence' (URL, file path, or confirmation code)")
  return errors


def parse_confidence(raw, field_name: str) -> float:
  if isinstance(raw, bool) or raw is None:
    raise ValueError(f"{field_name} must be a number in [0.0, 1.0], got {raw!r}")
  try:
    val = float(raw)
  except (TypeError, ValueError) as exc:
    raise ValueError(f"{field_name} must be a number in [0.0, 1.0], got {raw!r}") from exc
  if not math.isfinite(val) or not (0.0 <= val <= 1.0):
    raise ValueError(f"{field_name} must be finite and in [0.0, 1.0], got {raw!r}")
  return val


def parse_confirmations(raw, field_name: str) -> int:
  if isinstance(raw, bool) or not isinstance(raw, int) or raw < 1:
    raise ValueError(f"{field_name} must be an integer >= 1, got {raw!r}")
  return raw


def validate_profile_schema(profile) -> dict:
  if not isinstance(profile, dict):
    raise TypeError("user profile must be a JSON object")
  for key in ("semantic_facts", "deprecated_facts", "episodic_index", "processed_sessions"):
    if key in profile and not isinstance(profile[key], list):
      raise ValueError(f"user profile {key!r} must be a JSON array")
  for idx, dep in enumerate(profile.get("deprecated_facts", [])):
    if not isinstance(dep, dict):
      raise TypeError(f"user profile deprecated_facts[{idx}] must be a JSON object")
  for idx, ep in enumerate(profile.get("episodic_index", [])):
    if not isinstance(ep, dict):
      raise TypeError(f"user profile episodic_index[{idx}] must be a JSON object")
  for idx, sid in enumerate(profile.get("processed_sessions", [])):
    if not isinstance(sid, str):
      raise TypeError(f"user profile processed_sessions[{idx}] must be a string")
  if "updated_at" in profile and profile["updated_at"] is not None and not isinstance(profile["updated_at"], str):
    raise TypeError("user profile 'updated_at' must be a string")
  return profile


def validate_semantic_facts(facts: list) -> list[dict]:
  validated: list[dict] = []
  for idx, fact in enumerate(facts):
    if not isinstance(fact, dict):
      raise TypeError(f"user profile semantic_facts[{idx}] must be a JSON object")
    for req_key in ("key", "value"):
      val = fact.get(req_key)
      if not isinstance(val, str) or not val.strip():
        raise ValueError(f"user profile semantic_facts[{idx}] missing non-empty string {req_key!r}")
    if "category" in fact and (not isinstance(fact["category"], str) or not fact["category"].strip()):
      raise ValueError(f"user profile semantic_facts[{idx}].category must be a non-empty string")
    if "confidence" not in fact:
      raise ValueError(f"user profile semantic_facts[{idx}] missing 'confidence'")
    parse_confidence(fact["confidence"], f"semantic_facts[{idx}].confidence")
    if "confirmations" in fact:
      parse_confirmations(fact["confirmations"], f"semantic_facts[{idx}].confirmations")
    if "sources" in fact and not isinstance(fact["sources"], list):
      raise ValueError(f"user profile semantic_facts[{idx}].sources must be a JSON array")
    validated.append(fact)
  return validated


def cmd_create_handoff(args: argparse.Namespace) -> int:
  facts_path = Path(args.facts_file)
  out_path = Path(args.output)
  if facts_path.resolve() == out_path.resolve():
    print("Error: --output must be a separate path from --facts-file", file=sys.stderr)
    return 1

  if not args.from_agent.strip() or not args.to_agent.strip() or not args.task_id.strip() or not args.objective.strip():
    print("Error: --from-agent, --to-agent, --task-id, and --objective must be non-empty", file=sys.stderr)
    return 1

  try:
    facts = read_json(facts_path, "facts file")
    credits_rem = parse_decimal(args.credits_remaining, "--credits-remaining")
    now_dt = parse_now_iso(args.now_iso)
    if args.hop < 1 or args.max_hops < 1:
      raise ValueError("--hop and --max-hops must be >= 1")
    if args.ttl_minutes < 1:
      raise ValueError("--ttl-minutes must be >= 1")
  except (FileNotFoundError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  guard_errors = []
  if args.from_agent.strip().lower() == args.to_agent.strip().lower():
    guard_errors.append("SELF_HANDOFF_BLOCKED: --from-agent and --to-agent must differ")
  if args.hop > args.max_hops:
    guard_errors.append(f"MAX_HOPS_EXCEEDED: hop {args.hop} > max_hops {args.max_hops}")
  if credits_rem <= 0:
    guard_errors.append(f"ZERO_BUDGET_BLOCKED: credits_remaining ({credits_rem}) must be > 0")
  guard_errors.extend(validate_facts_list(facts))

  if guard_errors:
    rejection = {
        "status": "HANDOFF_BLOCKED",
        "created_at": now_dt.isoformat(),
        "errors": guard_errors,
    }
    write_json(out_path, rejection)
    print(f"HANDOFF_BLOCKED: {len(guard_errors)} guardrail violation(s) -> {out_path}")
    return 2

  open_risks = [r.strip() for r in (args.open_risks or "").split(",") if r.strip()]
  expires_dt = now_dt + timedelta(minutes=args.ttl_minutes)
  clean_facts = [
      {"statement": f["statement"].strip(), "evidence": f["evidence"].strip()}
      for f in facts
  ]

  packet_core = {
      "schema_version": "1.0",
      "platform": "cue-by-manus",
      "task_id": args.task_id.strip(),
      "from_agent": args.from_agent.strip(),
      "to_agent": args.to_agent.strip(),
      "objective": args.objective.strip(),
      "hop": args.hop,
      "max_hops": args.max_hops,
      "credits_remaining": str(credits_rem),
      "created_at": now_dt.isoformat(),
      "expires_at": expires_dt.isoformat(),
      "verified_facts": clean_facts,
      "open_risks": open_risks,
  }
  packet = dict(packet_core)
  packet["payload_digest"] = compute_handoff_digest(packet_core)

  write_json(out_path, packet)
  print(
      f"OK: Handoff hop {args.hop}/{args.max_hops} ({args.from_agent} -> {args.to_agent}) -> {out_path}"
  )
  return 0


def cmd_validate_handoff(args: argparse.Namespace) -> int:
  pkt_path = Path(args.packet)
  out_path = Path(args.output)
  if pkt_path.resolve() == out_path.resolve():
    print("Error: --output must be a separate path from --packet", file=sys.stderr)
    return 1

  try:
    packet = read_json(pkt_path, "handoff packet")
    if not isinstance(packet, dict):
      raise TypeError("Handoff packet must be a JSON object")
    now_dt = parse_now_iso(args.now_iso)
  except (FileNotFoundError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  required_keys = (
      "schema_version",
      "platform",
      "task_id",
      "from_agent",
      "to_agent",
      "objective",
      "hop",
      "max_hops",
      "credits_remaining",
      "created_at",
      "expires_at",
      "verified_facts",
      "open_risks",
      "payload_digest",
  )
  errors = []
  missing = [k for k in required_keys if k not in packet]
  if missing:
    errors.append(f"MISSING_FIELDS: {', '.join(missing)}")
  else:
    # Hash ALL non-digest keys so injected/tampered extra fields cannot bypass integrity verification
    packet_core = {k: v for k, v in packet.items() if k != "payload_digest"}
    expected_digest = compute_handoff_digest(packet_core)
    if packet.get("payload_digest") != expected_digest:
      errors.append("DIGEST_MISMATCH: handoff packet was altered, truncated, or contains injected fields")

    if packet.get("platform") != "cue-by-manus":
      errors.append(f"INVALID_PLATFORM: expected 'cue-by-manus', got {packet.get('platform')!r}")

    for field in ("task_id", "from_agent", "to_agent", "objective"):
      val = packet.get(field)
      if not isinstance(val, str) or not val.strip():
        errors.append(f"INVALID_FIELD: {field!r} must be a non-empty string")

    if (
        isinstance(packet.get("from_agent"), str)
        and isinstance(packet.get("to_agent"), str)
        and packet["from_agent"].strip().lower() == packet["to_agent"].strip().lower()
    ):
      errors.append("SELF_HANDOFF_INVALID")

    if not isinstance(packet.get("open_risks"), list):
      errors.append("INVALID_OPEN_RISKS: open_risks must be a JSON array")

    raw_hop = packet["hop"]
    raw_max = packet["max_hops"]
    if isinstance(raw_hop, bool) or isinstance(raw_max, bool) or not isinstance(raw_hop, int) or not isinstance(raw_max, int):
      errors.append("INVALID_HOP_COUNTS: hop and max_hops must be integers")
    elif raw_hop < 1 or raw_max < 1 or raw_hop > raw_max:
      errors.append(f"HOP_LIMIT_EXCEEDED: hop {raw_hop} outside 1..{raw_max}")

    try:
      credits_rem = parse_decimal(packet["credits_remaining"], "credits_remaining")
      if credits_rem <= 0:
        errors.append(f"NO_CREDITS_REMAINING: {credits_rem}")
    except (ValueError, TypeError) as exc:
      errors.append(str(exc))

    created_dt = None
    try:
      created_dt = parse_iso(packet["created_at"], "created_at")
    except (ValueError, TypeError) as exc:
      errors.append(f"INVALID_CREATED_AT: {exc}")

    try:
      exp_dt = parse_iso(packet["expires_at"], "expires_at")
      if created_dt is not None and exp_dt <= created_dt:
        errors.append("INVALID_TTL: expires_at must be after created_at")
      if now_dt > exp_dt:
        errors.append(f"HANDOFF_EXPIRED: now {now_dt.isoformat()} > expires_at {exp_dt.isoformat()}")
    except (ValueError, TypeError) as exc:
      errors.append(f"INVALID_EXPIRES_AT: {exc}")

    errors.extend(validate_facts_list(packet.get("verified_facts")))

  valid = len(errors) == 0
  verdict = {
      "checked_at": now_dt.isoformat(),
      "valid": valid,
      "status": "VALID_HANDOFF" if valid else "REJECTED_HANDOFF",
      "task_id": packet.get("task_id"),
      "from_agent": packet.get("from_agent"),
      "to_agent": packet.get("to_agent"),
      "errors": errors,
  }
  write_json(out_path, verdict)
  print(f"{verdict['status']}: errors={len(errors)} -> {out_path}")
  return 0 if valid else 2


def cmd_dream_consolidate(args: argparse.Namespace) -> int:
  profile_path = Path(args.profile)
  insights_path = Path(args.insights_file)
  out_path = Path(args.output)
  if profile_path.resolve() == out_path.resolve():
    print("Error: --output must be a separate path from --profile to avoid overwriting profile", file=sys.stderr)
    return 1
  if insights_path.resolve() == out_path.resolve():
    print("Error: --output must be a separate path from --insights-file", file=sys.stderr)
    return 1
  if not args.output.strip() or (out_path.exists() and out_path.is_dir()):
    print(f"Error: invalid --output file path: {args.output!r}", file=sys.stderr)
    return 1

  try:
    if not (0.0 <= args.min_confidence <= 1.0):
      raise ValueError("--min-confidence must be between 0.0 and 1.0")
    if args.max_episodic_days < 1:
      raise ValueError("--max-episodic-days must be >= 1")
    insights_doc = read_json(insights_path, "insights file")
    if not isinstance(insights_doc, dict) or not isinstance(insights_doc.get("extracted_insights"), list):
      raise TypeError("insights file must be a JSON object with an 'extracted_insights' array")
    now_dt = parse_now_iso(args.now_iso)
  except (FileNotFoundError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  if profile_path.exists():
    try:
      profile = validate_profile_schema(read_json(profile_path, "user profile"))
      validate_semantic_facts(profile.get("semantic_facts", []))
    except (ValueError, TypeError) as exc:
      print(f"Error: {exc}", file=sys.stderr)
      return 1
  else:
    profile = {
        "profile_version": "2.1",
        "platform": "cue-by-manus",
        "updated_at": now_dt.isoformat(),
        "semantic_facts": [],
        "deprecated_facts": [],
        "episodic_index": [],
        "processed_sessions": [],
    }

  active_facts: list[dict] = profile.setdefault("semantic_facts", [])
  deprecated_facts: list[dict] = profile.setdefault("deprecated_facts", [])
  episodic_index: list[dict] = profile.setdefault("episodic_index", [])
  processed_sessions: list[str] = profile.setdefault("processed_sessions", [])
  for ep in episodic_index:
    if isinstance(ep, dict) and isinstance(ep.get("session_id"), str) and ep["session_id"] not in processed_sessions:
      processed_sessions.append(ep["session_id"])

  raw_sid = insights_doc.get("session_id")
  session_id = raw_sid.strip() if isinstance(raw_sid, str) else ""
  raw_tsum = insights_doc.get("task_summary")
  task_summary = raw_tsum.strip() if isinstance(raw_tsum, str) else ""

  if session_id and session_id in processed_sessions:
    diff = {
        "action": "SKIPPED_DUPLICATE_SESSION",
        "consolidated_at": now_dt.isoformat(),
        "session_id": session_id,
        "added_count": 0,
        "confirmed_count": 0,
        "superseded_count": 0,
        "skipped_low_confidence_count": 0,
        "rejected_conflict_count": 0,
        "pruned_episodic_count": 0,
        "active_semantic_facts_total": len(active_facts),
        "added": [],
        "confirmed": [],
        "superseded": [],
        "skipped_low_confidence": [],
        "rejected_conflicts": [],
    }
    write_json(out_path, diff)
    print(f"OK: Skipped already-consolidated session {session_id} -> {out_path}")
    return 0

  index_map: dict[tuple[str, str], int] = {}
  for i, fact in enumerate(active_facts):
    k = (str(fact.get("category", "general")).strip().lower(), str(fact.get("key", "")).strip().lower())
    index_map[k] = i

  added = []
  confirmed = []
  superseded = []
  skipped_low_conf = []
  rejected_conflicts = []

  for raw in insights_doc["extracted_insights"]:
    if not isinstance(raw, dict):
      skipped_low_conf.append({"raw": raw, "reason": "INVALID_INSIGHT_FIELDS"})
      continue
    raw_cat = raw.get("category")
    raw_key = raw.get("key")
    raw_val = raw.get("value")
    raw_src = raw.get("source_event")

    cat = raw_cat.strip().lower() if isinstance(raw_cat, str) else ""
    key = raw_key.strip().lower() if isinstance(raw_key, str) else ""
    val = raw_val.strip() if isinstance(raw_val, str) else ""
    source = raw_src.strip() if isinstance(raw_src, str) else ""

    try:
      override = parse_strict_bool(raw.get("override", False), "override", default=False)
    except ValueError:
      skipped_low_conf.append({"raw": raw, "reason": "INVALID_OVERRIDE_FLAG"})
      continue

    raw_conf = raw.get("confidence", -1)
    if isinstance(raw_conf, bool):
      conf = -1.0
    else:
      try:
        conf = float(raw_conf)
      except (TypeError, ValueError):
        conf = -1.0

    if not cat or not key or not val or not source or not math.isfinite(conf) or not (0.0 <= conf <= 1.0):
      skipped_low_conf.append({"raw": raw, "reason": "INVALID_INSIGHT_FIELDS"})
      continue

    if conf < args.min_confidence:
      skipped_low_conf.append({"category": cat, "key": key, "value": val, "confidence": conf, "reason": "BELOW_MIN_CONFIDENCE"})
      continue

    lookup = (cat, key)
    if lookup not in index_map:
      new_fact = {
          "category": cat,
          "key": key,
          "value": val,
          "confidence": round(conf, 4),
          "confirmations": 1,
          "created_at": now_dt.isoformat(),
          "last_confirmed_at": now_dt.isoformat(),
          "sources": [source],
      }
      index_map[lookup] = len(active_facts)
      active_facts.append(new_fact)
      added.append(new_fact)
    else:
      existing = active_facts[index_map[lookup]]
      if existing["value"].strip().lower() == val.lower():
        existing["confirmations"] = int(existing.get("confirmations", 1)) + 1
        existing["confidence"] = round(max(float(existing.get("confidence", 0.0)), conf), 4)
        existing["last_confirmed_at"] = now_dt.isoformat()
        sources = existing.setdefault("sources", [])
        if source not in sources:
          sources.append(source)
          if len(sources) > 5:
            del sources[:-5]
        confirmed.append({"category": cat, "key": key, "value": existing["value"], "confirmations": existing["confirmations"]})
      else:
        old_conf = float(existing.get("confidence", 0.0))
        if override or conf >= old_conf:
          archived = dict(existing)
          archived["superseded_at"] = now_dt.isoformat()
          archived["superseded_by_value"] = val
          archived["deprecation_reason"] = f"User override/update from: {source}"
          deprecated_facts.append(archived)

          replacement = {
              "category": cat,
              "key": key,
              "value": val,
              "confidence": round(conf, 4),
              "confirmations": 1,
              "created_at": now_dt.isoformat(),
              "last_confirmed_at": now_dt.isoformat(),
              "sources": [source],
          }
          active_facts[index_map[lookup]] = replacement
          superseded.append({"category": cat, "key": key, "old_value": existing["value"], "new_value": val})
        else:
          rejected_conflicts.append({
              "category": cat,
              "key": key,
              "kept_value": existing["value"],
              "kept_confidence": old_conf,
              "rejected_value": val,
              "rejected_confidence": conf,
          })

  # Update episodic index & prune expired entries
  if session_id:
    processed_sessions.append(session_id)
    if len(processed_sessions) > 500:
      del processed_sessions[:-500]
  if session_id and task_summary and not any(ep.get("session_id") == session_id for ep in episodic_index):
    episodic_index.append({
        "session_id": session_id,
        "timestamp": now_dt.isoformat(),
        "summary": task_summary,
    })

  cutoff_dt = now_dt - timedelta(days=args.max_episodic_days)
  pruned_count = 0
  retained_episodic = []
  for ep in episodic_index:
    raw_ep_ts = ep.get("timestamp") if ep.get("timestamp") is not None else ep.get("date")
    if isinstance(raw_ep_ts, str) and raw_ep_ts.strip():
      try:
        ep_dt = parse_iso(raw_ep_ts, "episodic timestamp")
        if ep_dt >= cutoff_dt:
          retained_episodic.append(ep)
        else:
          pruned_count += 1
        continue
      except ValueError:
        pass
    retained_episodic.append(ep)

  profile["episodic_index"] = retained_episodic
  profile["updated_at"] = now_dt.isoformat()
  write_json(profile_path, profile)

  diff = {
      "action": "CONSOLIDATED",
      "consolidated_at": now_dt.isoformat(),
      "session_id": session_id or None,
      "added_count": len(added),
      "confirmed_count": len(confirmed),
      "superseded_count": len(superseded),
      "skipped_low_confidence_count": len(skipped_low_conf),
      "rejected_conflict_count": len(rejected_conflicts),
      "pruned_episodic_count": pruned_count,
      "active_semantic_facts_total": len(active_facts),
      "added": added,
      "confirmed": confirmed,
      "superseded": superseded,
      "skipped_low_confidence": skipped_low_conf,
      "rejected_conflicts": rejected_conflicts,
  }
  write_json(out_path, diff)
  print(
      f"OK: Dream synced (+{len(added)} added, {len(confirmed)} confirmed, {len(superseded)} superseded, "
      f"{pruned_count} pruned) -> {out_path}"
  )
  return 0


def _fact_recency_epoch(fact: dict) -> float:
  raw = fact.get("last_confirmed_at") or fact.get("created_at")
  if not isinstance(raw, str) or not raw.strip():
    return 0.0
  try:
    return parse_iso(raw).timestamp()
  except ValueError:
    return 0.0


def cmd_export_context(args: argparse.Namespace) -> int:
  profile_path = Path(args.profile)
  out_path = Path(args.output)
  if profile_path.resolve() == out_path.resolve():
    print("Error: --output must be a separate path from --profile to avoid overwriting profile", file=sys.stderr)
    return 1
  if args.max_facts < 1:
    print("Error: --max-facts must be >= 1", file=sys.stderr)
    return 1

  try:
    profile = validate_profile_schema(read_json(profile_path, "user profile"))
    facts = validate_semantic_facts(profile.get("semantic_facts", []))
  except (FileNotFoundError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  # Highest confidence -> most confirmations -> MOST RECENTLY confirmed first
  facts.sort(
      key=lambda f: (
          -float(f["confidence"]),
          -int(f.get("confirmations", 1)),
          -_fact_recency_epoch(f),
          str(f.get("category", "general")),
          str(f["key"]),
      )
  )
  selected = facts[: args.max_facts]

  grouped: dict[str, list[dict]] = {}
  for f in selected:
    grouped.setdefault(str(f.get("category", "general")), []).append(f)

  updated_label = (profile.get("updated_at") or "").strip() or "unknown"
  lines = [
      "# Cue Dream Startup Profile (Level 3 Semantic Memory)",
      f"_Updated: {updated_label} | Facts: {len(selected)}/{len(facts)}_",
      "",
  ]
  if not selected:
    lines.append("- No consolidated user preferences yet.")
  else:
    for cat in sorted(grouped.keys()):
      lines.append(f"## {cat.replace('_', ' ').title()}")
      for f in grouped[cat]:
        lines.append(
            f"- **{f['key']}**: {f['value']} _(conf {f['confidence']}, x{f.get('confirmations', 1)})_"
        )
      lines.append("")

  body = "\n".join(lines).rstrip() + "\n"
  est_tokens = max(1, int(len(body.split()) * 1.35))

  write_text_atomic(out_path, body)
  print(f"OK: Exported {len(selected)} facts (~{est_tokens} tokens) -> {out_path}")
  return 0


def build_parser() -> argparse.ArgumentParser:
  parser = argparse.ArgumentParser(description="Cue by Manus Dream & Group Orchestrator CLI")
  sub = parser.add_subparsers(dest="command", required=True)

  p_ch = sub.add_parser("create-handoff", help="Create SHA-256-verified Cue Group Chat handoff packet")
  p_ch.add_argument("--from-agent", required=True)
  p_ch.add_argument("--to-agent", required=True)
  p_ch.add_argument("--task-id", required=True)
  p_ch.add_argument("--objective", required=True)
  p_ch.add_argument("--facts-file", required=True)
  p_ch.add_argument("--open-risks", default="")
  p_ch.add_argument("--hop", type=int, required=True)
  p_ch.add_argument("--max-hops", type=int, required=True)
  p_ch.add_argument("--credits-remaining", required=True)
  p_ch.add_argument("--ttl-minutes", type=int, required=True)
  p_ch.add_argument("--now-iso", default=None)
  p_ch.add_argument("--output", required=True)

  p_vh = sub.add_parser("validate-handoff", help="Validate handoff digest, hops, TTL, credits, and evidence")
  p_vh.add_argument("--packet", required=True)
  p_vh.add_argument("--now-iso", default=None)
  p_vh.add_argument("--output", required=True)

  p_dc = sub.add_parser("dream-consolidate", help="Consolidate session insights into Cue Dream profile")
  p_dc.add_argument("--profile", required=True)
  p_dc.add_argument("--insights-file", required=True)
  p_dc.add_argument("--min-confidence", type=float, required=True)
  p_dc.add_argument("--max-episodic-days", type=int, required=True)
  p_dc.add_argument("--now-iso", default=None)
  p_dc.add_argument("--output", required=True)

  p_ec = sub.add_parser("export-context", help="Export compact <300-token startup profile card")
  p_ec.add_argument("--profile", required=True)
  p_ec.add_argument("--max-facts", type=int, required=True)
  p_ec.add_argument("--output", required=True)

  return parser


def main() -> int:
  parser = build_parser()
  args = parser.parse_args()
  dispatch = {
      "create-handoff": cmd_create_handoff,
      "validate-handoff": cmd_validate_handoff,
      "dream-consolidate": cmd_dream_consolidate,
      "export-context": cmd_export_context,
  }
  try:
    return dispatch[args.command](args)
  except (OSError, ValueError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1


if __name__ == "__main__":
  sys.exit(main())
