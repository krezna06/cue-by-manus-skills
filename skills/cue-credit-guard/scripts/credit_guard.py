#!/usr/bin/env python3
"""Cue by Manus Credit Guard: anti-loop circuit breaker and evidence verifier.

Zero-dependency Python 3 stdlib CLI engineered for Cue's Ubuntu cloud sandbox.
Writes structured reports to --output and keeps stdout compact to save context.

Exit codes:
  0 - Success / safe to continue (or SOFT_WARN_BUDGET)
  1 - Invalid arguments, missing input file, or malformed JSON
  2 - Circuit breaker tripped (HARD_STOP_*) or evidence verification failed
"""

import argparse
import contextlib
import hashlib
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

VALID_ACTION_TYPES = ("browser", "shell", "email", "phone", "wallet", "api", "llm")
VALID_STATUSES = ("ok", "error", "blocked")


def utc_now_iso() -> str:
  return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def parse_iso(ts: str) -> datetime:
  if not isinstance(ts, str) or not ts.strip():
    raise ValueError(f"Expected non-empty ISO timestamp string, got {ts!r}")
  cleaned = ts.strip()
  if cleaned.endswith(("Z", "z")):
    cleaned = cleaned[:-1] + "+00:00"
  dt = datetime.fromisoformat(cleaned)
  if dt.tzinfo is None:
    dt = dt.replace(tzinfo=timezone.utc)
  return dt


def parse_nonneg_int(raw, field_name: str, min_val: int = 0) -> int:
  if isinstance(raw, bool) or not isinstance(raw, int) or raw < min_val:
    raise ValueError(f"{field_name} must be an integer >= {min_val}, got {raw!r}")
  return raw


def parse_decimal(raw, field_name: str, allow_zero: bool = True) -> Decimal:
  if isinstance(raw, bool):
    raise TypeError(f"{field_name} must be a valid decimal number, got boolean {raw!r}")
  try:
    val = Decimal(str(raw))
  except (InvalidOperation, ValueError) as exc:
    raise ValueError(f"{field_name} must be a valid decimal number, got {raw!r}") from exc
  if not val.is_finite():
    raise ValueError(f"{field_name} must be finite, got {raw!r}")
  if allow_zero:
    if val < 0:
      raise ValueError(f"{field_name} must be >= 0, got {val}")
  else:
    if val <= 0:
      raise ValueError(f"{field_name} must be > 0, got {val}")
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
  write_text_atomic(path, json.dumps(payload, indent=2, sort_keys=False) + "\n")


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


def validate_state_schema(state) -> dict:
  if not isinstance(state, dict):
    raise TypeError("Guard state file must contain a JSON object")
  for key in ("task_id", "goal", "started_at", "budgets", "usage", "breaker"):
    if key not in state:
      raise ValueError(f"Guard state file missing required key {key!r}")
  for str_key in ("task_id", "goal", "started_at"):
    if not isinstance(state[str_key], str) or not state[str_key].strip():
      raise ValueError(f"Guard state {str_key!r} must be a non-empty string")
  if not isinstance(state["budgets"], dict) or not isinstance(state["usage"], dict) or not isinstance(state["breaker"], dict):
    raise TypeError("Guard state budgets/usage/breaker sections must be JSON objects")
  budgets = state["budgets"]
  for int_key, min_val in (("max_steps", 1), ("max_retries", 1), ("max_browser_loads", 0)):
    if int_key not in budgets:
      raise ValueError(f"Guard state budgets missing {int_key!r}")
    parse_nonneg_int(budgets[int_key], f"budgets.{int_key}", min_val=min_val)
  if "max_credits" not in budgets:
    raise ValueError("Guard state budgets missing 'max_credits'")
  parse_decimal(budgets["max_credits"], "budgets.max_credits", allow_zero=False)

  usage = state["usage"]
  for u_key in ("total_steps", "browser_loads"):
    if u_key not in usage:
      raise ValueError(f"Guard state usage missing {u_key!r}")
    parse_nonneg_int(usage[u_key], f"usage.{u_key}", min_val=0)
  if "consecutive_same_fingerprint" in usage:
    parse_nonneg_int(usage["consecutive_same_fingerprint"], "usage.consecutive_same_fingerprint", min_val=0)
  if "credits_used" not in usage:
    raise ValueError("Guard state usage missing 'credits_used'")
  parse_decimal(usage["credits_used"], "usage.credits_used", allow_zero=True)

  for list_key in ("actions", "evidence_checks"):
    if list_key in state and not isinstance(state[list_key], list):
      raise ValueError(f"Guard state {list_key!r} must be a JSON array")
  for map_key in ("fingerprint_total_counts", "fingerprint_failure_counts", "counts_by_type"):
    if map_key in usage:
      if not isinstance(usage[map_key], dict):
        raise ValueError(f"Guard state usage.{map_key} must be a JSON object")
      for mk, mv in usage[map_key].items():
        parse_nonneg_int(mv, f"usage.{map_key}[{mk!r}]", min_val=0)
  breaker = state["breaker"]
  if not isinstance(breaker.get("status"), str) or not breaker["status"].strip():
    raise ValueError("Guard state breaker.status must be a non-empty string")
  if "reasons" in breaker and not isinstance(breaker["reasons"], list):
    raise ValueError("Guard state breaker.reasons must be a JSON array")
  return state


def fingerprint_action(action_type: str, target: str, params_obj: dict) -> str:
  canonical = json.dumps(
      {
          "action_type": action_type.lower().strip(),
          "target": target.strip().lower(),
          "params": params_obj,
      },
      sort_keys=True,
      separators=(",", ":"),
  )
  return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def cmd_init(args: argparse.Namespace) -> int:
  if not args.task_id.strip():
    print("Error: --task-id must be non-empty", file=sys.stderr)
    return 1
  if not args.goal.strip():
    print("Error: --goal must be non-empty", file=sys.stderr)
    return 1
  if args.max_steps < 1:
    print("Error: --max-steps must be >= 1", file=sys.stderr)
    return 1
  if args.max_retries < 1:
    print("Error: --max-retries must be >= 1", file=sys.stderr)
    return 1
  if args.max_browser_loads < 0:
    print("Error: --max-browser-loads must be >= 0", file=sys.stderr)
    return 1
  try:
    max_credits = parse_decimal(args.max_credits, "--max-credits", allow_zero=False)
  except (ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  now = utc_now_iso()
  state = {
      "schema_version": "1.0",
      "platform": "cue-by-manus",
      "task_id": args.task_id.strip(),
      "goal": args.goal.strip(),
      "started_at": now,
      "updated_at": now,
      "budgets": {
          "max_steps": args.max_steps,
          "max_retries": args.max_retries,
          "max_browser_loads": args.max_browser_loads,
          "max_credits": str(max_credits),
      },
      "usage": {
          "total_steps": 0,
          "browser_loads": 0,
          "credits_used": "0",
          "consecutive_same_fingerprint": 0,
          "last_fingerprint": None,
          "fingerprint_total_counts": {},
          "fingerprint_failure_counts": {},
          "counts_by_type": {},
      },
      "breaker": {
          "status": "ACTIVE",
          "reasons": [],
          "tripped_at": None,
      },
      "actions": [],
      "evidence_checks": [],
  }

  out_path = Path(args.output)
  write_json(out_path, state)
  print(f"OK: Guard state initialized at {out_path}")
  return 0


def cmd_log_action(args: argparse.Namespace) -> int:
  state_path = Path(args.state)
  out_path = Path(args.output)
  if state_path.resolve() == out_path.resolve():
    print("Error: --output must be a separate path from --state to avoid overwriting state", file=sys.stderr)
    return 1
  if not args.output.strip() or (out_path.exists() and out_path.is_dir()):
    print(f"Error: invalid --output file path: {args.output!r}", file=sys.stderr)
    return 1

  if not args.target.strip():
    print("Error: --target must be non-empty", file=sys.stderr)
    return 1

  try:
    state = validate_state_schema(read_json(state_path, "state file"))
    credits_delta = parse_decimal(args.credits, "--credits", allow_zero=True)
    raw_params = args.params_json.strip()
    params_obj = json.loads(raw_params) if raw_params else {}
    if not isinstance(params_obj, dict):
      raise TypeError("--params-json must decode to a JSON object")
    budgets = state["budgets"]
    usage = state["usage"]
    max_steps = budgets["max_steps"]
    max_retries = budgets["max_retries"]
    max_browser = budgets["max_browser_loads"]
    max_credits = parse_decimal(budgets["max_credits"], "budgets.max_credits", allow_zero=False)
    curr_credits = parse_decimal(usage["credits_used"], "usage.credits_used", allow_zero=True)
    total_steps = usage["total_steps"]
    browser_loads = usage["browser_loads"]
    consec_same = usage.get("consecutive_same_fingerprint", 0)
  except (FileNotFoundError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  fp = fingerprint_action(args.action_type, args.target, params_obj)

  usage["total_steps"] = total_steps + 1
  if args.action_type == "browser":
    usage["browser_loads"] = browser_loads + 1
  else:
    usage["browser_loads"] = browser_loads

  new_credits = curr_credits + credits_delta
  usage["credits_used"] = str(new_credits)

  if usage.get("last_fingerprint") == fp:
    usage["consecutive_same_fingerprint"] = consec_same + 1
  else:
    usage["consecutive_same_fingerprint"] = 1
    usage["last_fingerprint"] = fp

  fp_totals = usage.setdefault("fingerprint_total_counts", {})
  fp_fails_map = usage.setdefault("fingerprint_failure_counts", {})
  counts_by_type = usage.setdefault("counts_by_type", {})

  fp_totals[fp] = fp_totals.get(fp, 0) + 1
  if args.status in ("error", "blocked"):
    fp_fails_map[fp] = fp_fails_map.get(fp, 0) + 1

  counts_by_type[args.action_type] = counts_by_type.get(args.action_type, 0) + 1

  now = utc_now_iso()
  action_entry = {
      "step": usage["total_steps"],
      "timestamp": now,
      "action_type": args.action_type,
      "target": args.target,
      "params": params_obj,
      "fingerprint": fp,
      "status": args.status,
      "credits": str(credits_delta),
      "note": args.note,
  }
  state.setdefault("actions", []).append(action_entry)
  state["updated_at"] = now

  hard_reasons = []
  warnings = []

  if new_credits >= max_credits:
    hard_reasons.append(
        f"HARD_STOP_CREDITS: credits_used ({new_credits}) reached/exceeded max_credits ({max_credits})"
    )
  elif new_credits * Decimal(10) >= max_credits * Decimal(8):
    warnings.append(
        f"SOFT_WARN_CREDITS: credits_used ({new_credits}) >= 80% of max_credits ({max_credits})"
    )

  if usage["total_steps"] >= max_steps:
    hard_reasons.append(
        f"HARD_STOP_STEPS: total_steps ({usage['total_steps']}) reached max_steps ({max_steps})"
    )
  elif usage["total_steps"] * 10 >= max_steps * 8:
    warnings.append(
        f"SOFT_WARN_STEPS: total_steps ({usage['total_steps']}) >= 80% of max_steps ({max_steps})"
    )

  if args.action_type == "browser" and usage["browser_loads"] > max_browser:
    hard_reasons.append(
        f"HARD_STOP_BROWSER_LOADS: browser_loads ({usage['browser_loads']}) exceeded max_browser_loads ({max_browser})"
    )

  fp_fails = usage["fingerprint_failure_counts"].get(fp, 0)
  if args.status in ("error", "blocked") and fp_fails >= max_retries:
    hard_reasons.append(
        f"HARD_STOP_RETRY_LOOP: action fingerprint {fp} failed/blocked {fp_fails} times (limit {max_retries})"
    )

  if args.status == "ok" and usage["consecutive_same_fingerprint"] >= max(max_retries, 3):
    hard_reasons.append(
        f"HARD_STOP_REPEAT_LOOP: identical action fingerprint {fp} repeated "
        f"{usage['consecutive_same_fingerprint']} times consecutively"
    )

  if hard_reasons:
    decision = "HARD_STOP"
    state["breaker"]["status"] = "TRIPPED"
    state["breaker"]["reasons"] = hard_reasons
    state["breaker"]["tripped_at"] = now
    recommended_next = (
        "STOP immediately. Do not retry this action. Consult references/loop-recovery-playbook.md "
        "and report partial progress + exact blocker to the Cue user."
    )
    exit_code = 2
  elif warnings:
    decision = "SOFT_WARN_BUDGET"
    recommended_next = (
        "Budget >=80% consumed. Stop exploring new branches, consolidate gathered artifacts, "
        "and run verify-evidence before replying."
    )
    exit_code = 0
  else:
    decision = "CONTINUE"
    recommended_next = "Proceed to next planned milestone."
    exit_code = 0

  write_json(state_path, state)

  report = {
      "task_id": state["task_id"],
      "step": usage["total_steps"],
      "decision": decision,
      "fingerprint": fp,
      "hard_stop_reasons": hard_reasons,
      "warnings": warnings,
      "remaining": {
          "steps": max(0, max_steps - usage["total_steps"]),
          "browser_loads": max(0, max_browser - usage["browser_loads"]),
          "credits": str(max(Decimal(0), max_credits - new_credits)),
      },
      "recommended_next": recommended_next,
  }
  write_json(out_path, report)
  print(f"{decision}: step {usage['total_steps']}/{max_steps}, credits {new_credits}/{max_credits} -> {out_path}")
  return exit_code


def cmd_verify_evidence(args: argparse.Namespace) -> int:
  state_path = Path(args.state)
  claims_path = Path(args.claims_file)
  out_path = Path(args.output)
  if state_path.resolve() == out_path.resolve():
    print("Error: --output must be a separate path from --state to avoid overwriting state", file=sys.stderr)
    return 1
  if claims_path.resolve() == out_path.resolve():
    print("Error: --output must be a separate path from --claims-file to avoid overwriting claims", file=sys.stderr)
    return 1
  if not args.output.strip() or (out_path.exists() and out_path.is_dir()):
    print(f"Error: invalid --output file path: {args.output!r}", file=sys.stderr)
    return 1

  try:
    state = validate_state_schema(read_json(state_path, "state file"))
    claims = read_json(claims_path, "claims file")
    if not isinstance(claims, list) or len(claims) == 0:
      raise ValueError("claims file must be a non-empty JSON array of claim objects")
    started_dt = parse_iso(str(state["started_at"]))
  except (FileNotFoundError, ValueError, KeyError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  results = []
  failed = 0

  for idx, item in enumerate(claims):
    if not isinstance(item, dict) or "claim" not in item or "artifact_path" not in item:
      results.append({
          "index": idx,
          "claim": str(item),
          "passed": False,
          "errors": ["Claim entry must be an object with 'claim' and 'artifact_path'"],
      })
      failed += 1
      continue

    claim_raw = item["claim"]
    art_raw = item["artifact_path"]
    claim_text = claim_raw.strip() if isinstance(claim_raw, str) else ""
    errors = []

    if not claim_text:
      errors.append("Claim text must be a non-empty string")

    if not isinstance(art_raw, str) or not art_raw.strip():
      errors.append("artifact_path must be a non-empty string")
      art_path = None
    else:
      art_path = Path(art_raw.strip())

    raw_min = item.get("min_bytes", 1)
    if isinstance(raw_min, bool) or not isinstance(raw_min, int) or raw_min < 0:
      errors.append(f"min_bytes must be an integer >= 0, got {raw_min!r}")
      min_bytes = 1
    else:
      min_bytes = raw_min

    try:
      allow_preexisting = parse_strict_bool(item.get("allow_preexisting", False), "allow_preexisting", default=False)
    except ValueError as exc:
      errors.append(str(exc))
      allow_preexisting = False

    raw_req_keys = item.get("required_keys", [])
    if raw_req_keys is None:
      required_keys = []
    elif not isinstance(raw_req_keys, list) or not all(isinstance(k, str) and k.strip() for k in raw_req_keys):
      errors.append(f"required_keys must be a list of non-empty strings, got {raw_req_keys!r}")
      required_keys = []
    else:
      required_keys = raw_req_keys

    if art_path is not None:
      try:
        if not art_path.exists():
          errors.append(f"Artifact does not exist: {art_path}")
        elif not art_path.is_file():
          errors.append(f"Artifact is not a regular file: {art_path}")
        else:
          stat = art_path.stat()
          if stat.st_size < min_bytes:
            errors.append(f"Artifact too small: {stat.st_size} bytes < required {min_bytes} bytes")

          mtime_dt = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc)
          if not allow_preexisting and (started_dt - mtime_dt).total_seconds() > 2.0:
            errors.append(
                f"Artifact appears stale (mtime {mtime_dt.isoformat()} older than task start {started_dt.isoformat()})"
            )

          if required_keys:
            try:
              data = read_json(art_path, f"artifact {art_path}")
              if not isinstance(data, dict):
                errors.append("Artifact JSON root must be an object to check required_keys")
              else:
                for key in required_keys:
                  if key not in data:
                    errors.append(f"Missing required JSON key: {key!r}")
                  elif data[key] in (None, "", [], {}) or (isinstance(data[key], str) and not data[key].strip()):
                    errors.append(f"Required JSON key is empty/null: {key!r}")
            except (FileNotFoundError, ValueError, OSError) as exc:
              errors.append(str(exc))
      except OSError as exc:
        errors.append(f"Filesystem error inspecting artifact {art_path}: {exc}")

    passed = len(errors) == 0
    if not passed:
      failed += 1
    results.append({
        "index": idx,
        "claim": claim_text or str(claim_raw),
        "artifact_path": str(art_path) if art_path is not None else str(art_raw),
        "passed": passed,
        "errors": errors,
    })

  all_passed = failed == 0
  verification = {
      "task_id": state["task_id"],
      "checked_at": utc_now_iso(),
      "passed": all_passed,
      "total_claims": len(results),
      "passed_claims": len(results) - failed,
      "failed_claims": failed,
      "results": results,
  }

  state.setdefault("evidence_checks", []).append({
      "checked_at": verification["checked_at"],
      "passed": all_passed,
      "passed_claims": verification["passed_claims"],
      "total_claims": verification["total_claims"],
  })
  state["updated_at"] = verification["checked_at"]
  write_json(state_path, state)
  write_json(out_path, verification)

  status_label = "VERIFIED" if all_passed else "FAILED_EVIDENCE_GATE"
  print(f"{status_label}: {verification['passed_claims']}/{verification['total_claims']} claims verified -> {out_path}")
  return 0 if all_passed else 2


def cmd_summary(args: argparse.Namespace) -> int:
  state_path = Path(args.state)
  out_path = Path(args.output)
  if state_path.resolve() == out_path.resolve():
    print("Error: --output must be a separate path from --state to avoid overwriting state", file=sys.stderr)
    return 1

  try:
    state = validate_state_schema(read_json(state_path, "state file"))
    usage = state["usage"]
    budgets = state["budgets"]
    breaker = state["breaker"]
    last_ev = state["evidence_checks"][-1] if state.get("evidence_checks") else None
    if last_ev is not None:
      if not isinstance(last_ev, dict):
        raise ValueError("Guard state latest evidence_check entry must be a JSON object")
      for ev_key in ("passed", "passed_claims", "total_claims"):
        if ev_key not in last_ev:
          raise ValueError(f"Guard state latest evidence_check missing {ev_key!r}")
    breaker_reasons = breaker.get("reasons", [])
    summary_obj = {
        "task_id": state["task_id"],
        "goal": state["goal"],
        "breaker_status": breaker["status"],
        "breaker_reasons": breaker_reasons,
        "steps_used": usage["total_steps"],
        "steps_budget": budgets["max_steps"],
        "browser_loads": usage["browser_loads"],
        "browser_budget": budgets["max_browser_loads"],
        "credits_used": usage["credits_used"],
        "credits_budget": budgets["max_credits"],
        "counts_by_type": usage.get("counts_by_type", {}),
        "latest_evidence_check": last_ev,
    }
  except (FileNotFoundError, ValueError, KeyError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  if args.format == "json":
    write_json(out_path, summary_obj)
  else:
    ev_line = (
        f"{'PASSED' if last_ev['passed'] else 'FAILED'} ({last_ev['passed_claims']}/{last_ev['total_claims']} claims)"
        if last_ev
        else "NOT RUN"
    )
    lines = [
        f"# Cue Run Audit: {state['task_id']}",
        f"- **Goal**: {state['goal']}",
        f"- **Breaker Status**: `{breaker['status']}`",
        f"- **Steps**: {usage['total_steps']} / {budgets['max_steps']}",
        f"- **Browser Loads**: {usage['browser_loads']} / {budgets['max_browser_loads']}",
        f"- **Estimated Credits**: {usage['credits_used']} / {budgets['max_credits']}",
        f"- **Evidence Gate**: {ev_line}",
    ]
    if breaker_reasons:
      lines.append("- **Stop Reasons**:")
      for reason in breaker_reasons:
        lines.append(f"  - {reason}")
    write_text_atomic(out_path, "\n".join(lines) + "\n")

  print(f"OK: Run audit written to {out_path}")
  return 0


def build_parser() -> argparse.ArgumentParser:
  parser = argparse.ArgumentParser(description="Cue by Manus Credit & Evidence Guard CLI")
  sub = parser.add_subparsers(dest="command", required=True)

  p_init = sub.add_parser("init", help="Initialize budget and circuit-breaker state")
  p_init.add_argument("--task-id", required=True, help="Unique Cue task identifier")
  p_init.add_argument("--goal", required=True, help="Concise verifiable task goal")
  p_init.add_argument("--max-steps", type=int, required=True, help="Hard step limit")
  p_init.add_argument("--max-retries", type=int, required=True, help="Max failures per identical action")
  p_init.add_argument("--max-browser-loads", type=int, required=True, help="Hard browser load cap")
  p_init.add_argument("--max-credits", required=True, help="Hard estimated credit budget (decimal)")
  p_init.add_argument("--output", required=True, help="Path to write guard state JSON")

  p_log = sub.add_parser("log-action", help="Record an action and evaluate circuit breakers")
  p_log.add_argument("--state", required=True, help="Guard state JSON path")
  p_log.add_argument("--action-type", required=True, choices=VALID_ACTION_TYPES)
  p_log.add_argument("--target", required=True, help="URL, endpoint, command, or recipient")
  p_log.add_argument("--params-json", default="{}", help="JSON object of key parameters")
  p_log.add_argument("--status", required=True, choices=VALID_STATUSES)
  p_log.add_argument("--credits", required=True, help="Estimated credits consumed by this step")
  p_log.add_argument("--note", default="", help="Brief diagnostic note")
  p_log.add_argument("--output", required=True, help="Path to write decision JSON")

  p_ver = sub.add_parser("verify-evidence", help="Verify on-disk evidence for all claimed outputs")
  p_ver.add_argument("--state", required=True, help="Guard state JSON path")
  p_ver.add_argument("--claims-file", required=True, help="JSON array of claims and artifact paths")
  p_ver.add_argument("--output", required=True, help="Path to write verification report JSON")

  p_sum = sub.add_parser("summary", help="Export compact run audit summary")
  p_sum.add_argument("--state", required=True, help="Guard state JSON path")
  p_sum.add_argument("--format", choices=("markdown", "json"), default="markdown")
  p_sum.add_argument("--output", required=True, help="Path to write audit summary")

  return parser


def main() -> int:
  parser = build_parser()
  args = parser.parse_args()
  dispatch = {
      "init": cmd_init,
      "log-action": cmd_log_action,
      "verify-evidence": cmd_verify_evidence,
      "summary": cmd_summary,
  }
  try:
    return dispatch[args.command](args)
  except (OSError, ValueError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1


if __name__ == "__main__":
  sys.exit(main())
