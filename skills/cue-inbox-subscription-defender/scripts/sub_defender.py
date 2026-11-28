#!/usr/bin/env python3
"""Cue by Manus Inbox & Subscription Defender CLI.

Idempotent subscription/trial ledger, renewal & price-creep scanner,
deterministic email triage classifier, and approval-gated cancellation drafter.
Pure Python 3 stdlib only.

Exit codes:
  0 - Success
  1 - Validation, argument, or file error
"""

import argparse
import contextlib
import hashlib
import json
import os
import re
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

VALID_CYCLES = ("trial", "monthly", "quarterly", "annual", "one_time")
VALID_STATUSES = ("active", "trial", "cancelled")

TRIAGE_RULES = [
    (
        "SECURITY_BILLING",
        [
            r"\b(?:password\s+reset|suspicious\s+login|unusual\s+sign[- ]in|security\s+alert)\b",
            r"\b(?:2fa|two[- ]factor|verification\s+code|account\s+(?:is\s+)?(?:locked|suspended|compromised)|unauthorized\s+(?:access|login|charge))\b",
            r"\b(?:payment\s+(?:failed|unsuccessful|declined)|charge\s+failed|(?:couldn't|could\s+not|unable\s+to)\s+process\s+(?:your\s+)?payment|billing\s+(?:failed|error|issue)|card\s+declined|past\s+due|action\s+required[\s\S]{0,60}billing)\b",
            r"\b(?:(?:credit\s+)?card\s+(?:is\s+)?expir(?:ing|ed)|update\s+(?:your\s+)?payment\s+method|(?:card|account|payment\s+method)\s+will\s+be\s+charged)\b",
            r"\b(?:trial\s+(?:ending|expires?|expiring|will\s+end|ends\s+(?:on\s+\w+|soon|tomorrow|today|in\s+\d+))|auto[- ]?renew(?:al|ing|s|ed)?|upcoming\s+(?:charge|renewal|billing|payment)|(?:subscription|plan|membership)\s+renewal|renewal\s+(?:reminder|notice|alert))\b",
            r"\b(?:(?:subscription|plan|membership|account)\s+(?:will|is\s+set\s+to|is\s+scheduled\s+to|about\s+to)\s+(?:automatically\s+|auto[- ]?)?renew|(?:subscription|plan|membership)\s+(?:renews|was\s+renewed|has\s+been\s+renewed)|renew(?:s|ing)?\s+(?:automatically|on\s+\w+|soon|tomorrow|in\s+\d+\s+days?))\b",
            r"\b(?:price\s+increase|new\s+pricing|rate\s+change|invoice\s+(?:#?\w+\s+)?(?:is\s+)?due)\b",
            r"\b(?:pembayaran\s+gagal|perpanjangan\s+otomatis|masa\s+percobaan\s+berakhir|tagihan\s+jatuh\s+tempo)\b",
        ],
    ),
    (
        "TRAVEL_LOGISTICS",
        [
            r"\b(?:flight\s+(?:change|delay|cancel|confirmation)|boarding\s+pass|gate\s+change)\b",
            r"\b(?:check[- ]in\s+(?:open|reminder)|itinerary|reservation\s+confirmed)\b",
            r"\b(?:out\s+for\s+delivery|delivery\s+attempt|shipment\s+delayed|tracking\s+number)\b",
        ],
    ),
    (
        "ACTION_REQUIRED",
        [
            r"\b(?:please\s+(?:reply|confirm|review|sign)|signature\s+requested|docusign)\b",
            r"\b(?:rsvp|deadline|reschedule|calendar\s+invitation|updated\s+invitation)\b",
            r"\b(?:waiting\s+for\s+your|follow[- ]?up|interview\s+invite|offer\s+letter)\b",
        ],
    ),
    (
        "RECEIPT_ARCHIVE",
        [
            r"\b(?:your\s+receipt|receipt\s+(?:for|from|attached|#\w+)|(?:order|payment|purchase)\s+receipt|payment\s+(?:received|confirm(?:ed|ation)|succeeded|successful)|order\s+(?:#?\w+\s+)?confirm(?:ed|ation)|invoice\s+paid)\b",
            r"\b(?:invoice\s+(?:#?\w+\s+)?(?:attached|enclosed|ready|for)|(?:monthly\s+|annual\s+)?invoice\s+is\s+(?:ready|available)|tax\s+invoice|thank\s+you\s+for\s+your\s+(?:order|purchase|payment)|billing\s+statement)\b",
        ],
    ),
    (
        "NOISE_PROMO",
        [
            r"\b(?:%\s*off|flash\s+sale|limited[- ]time\s+deal|black\s+friday|cyber\s+monday)\b",
            r"\b(?:weekly\s+digest|daily\s+newsletter|unsubscribe|view\s+in\s+browser|promo\s+code)\b",
        ],
    ),
]


def monthly_equivalent(amount: Decimal, cycle: str) -> Decimal | None:
  if cycle == "monthly":
    return amount
  if cycle == "quarterly":
    return amount / Decimal(3)
  if cycle == "annual":
    return amount / Decimal(12)
  return None


def utc_now_iso() -> str:
  return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def q2(val: Decimal) -> Decimal:
  try:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
  except InvalidOperation as exc:
    raise ValueError(f"decimal value out of representable currency range: {val!r}") from exc


def parse_decimal(raw, field_name: str) -> Decimal:
  if isinstance(raw, bool):
    raise TypeError(f"{field_name} must be a valid decimal, got boolean {raw!r}")
  try:
    val = Decimal(str(raw))
  except (InvalidOperation, ValueError) as exc:
    raise ValueError(f"{field_name} must be a valid decimal, got {raw!r}") from exc
  if not val.is_finite() or val < 0:
    raise ValueError(f"{field_name} must be a finite number >= 0, got {raw!r}")
  return val


def parse_iso_date(raw, field_name: str) -> date:
  if not isinstance(raw, str):
    raise TypeError(f"{field_name} must be YYYY-MM-DD, got {raw!r}")
  try:
    return date.fromisoformat(raw.strip())
  except ValueError as exc:
    raise ValueError(f"{field_name} must be YYYY-MM-DD, got {raw!r}") from exc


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


def validate_ledger(ledger) -> dict:
  if not isinstance(ledger, dict) or not isinstance(ledger.get("records", []), list):
    raise TypeError("subscriptions ledger must be a JSON object with a 'records' array")
  for idx, rec in enumerate(ledger.get("records", [])):
    if not isinstance(rec, dict):
      raise TypeError(f"record[{idx}] in subscriptions ledger must be a JSON object")
  return ledger


def cmd_ingest_record(args: argparse.Namespace) -> int:
  ledger_path = Path(args.ledger)
  out_path = Path(args.output)
  if ledger_path.resolve() == out_path.resolve():
    print("Error: --output must be a separate path from --ledger to avoid overwriting ledger", file=sys.stderr)
    return 1
  if not args.output.strip() or (out_path.exists() and out_path.is_dir()):
    print(f"Error: invalid --output file path: {args.output!r}", file=sys.stderr)
    return 1

  if not args.merchant.strip() or not args.plan.strip() or not args.currency.strip():
    print("Error: --merchant, --plan, and --currency must be non-empty", file=sys.stderr)
    return 1
  if args.status == "active" and args.cycle == "trial":
    print("Error: --status active cannot use --cycle trial; use monthly/quarterly/annual/one_time or --status trial", file=sys.stderr)
    return 1

  try:
    amount = q2(parse_decimal(args.amount, "--amount"))
    renewal_dt = parse_iso_date(args.renewal_date, "--renewal-date")
    if args.cancel_before_days < 0:
      raise ValueError("--cancel-before-days must be >= 0")
    cancel_deadline = (renewal_dt - timedelta(days=args.cancel_before_days)).isoformat()
  except (ValueError, TypeError, OverflowError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  if ledger_path.exists():
    try:
      ledger = validate_ledger(read_json(ledger_path, "subscriptions ledger"))
    except (ValueError, TypeError) as exc:
      print(f"Error: {exc}", file=sys.stderr)
      return 1
  else:
    ledger = {"schema_version": "1.0", "platform": "cue-by-manus", "records": []}

  records = ledger.setdefault("records", [])
  source_email_id = (args.source_email_id or "").strip()

  if source_email_id:
    for existing in records:
      if isinstance(existing, dict) and existing.get("source_email_id") == source_email_id:
        res = {
            "action": "SKIPPED_DUPLICATE",
            "reason": f"source_email_id {source_email_id!r} already ingested",
            "existing_record": existing,
        }
        write_json(out_path, res)
        print(f"OK: Skipped duplicate source_email_id {source_email_id} -> {out_path}")
        return 0

  merchant_norm = args.merchant.strip().lower()
  plan_norm = args.plan.strip().lower()
  currency = args.currency.upper().strip()

  prior_matches = [
      r for r in records
      if isinstance(r, dict)
      and str(r.get("merchant", "")).strip().lower() == merchant_norm
      and str(r.get("plan", "")).strip().lower() == plan_norm
      and str(r.get("currency", "")).upper() == currency
      and r.get("status") not in ("cancelled", "superseded")
  ]

  anomalies = []
  price_creep_delta = Decimal("0.00")
  price_creep_pct = Decimal("0.00")
  if prior_matches:
    latest_prior = prior_matches[-1]
    if "amount" not in latest_prior or latest_prior["amount"] is None:
      print("Error: prior matching record in subscriptions ledger is missing 'amount'", file=sys.stderr)
      return 1
    try:
      prev_amt = q2(parse_decimal(latest_prior["amount"], "prior record amount"))
      prev_cycle = str(latest_prior.get("cycle", ""))
      if latest_prior.get("status") == "trial" and args.status == "active" and amount > prev_amt:
        anomalies.append(f"TRIAL_CONVERSION_CHARGE: {prev_amt} -> {amount} {currency}")
      elif args.status != "cancelled":
        if prev_cycle == args.cycle:
          if prev_amt > 0 and amount > prev_amt:
            price_creep_delta = q2(amount - prev_amt)
            price_creep_pct = q2((price_creep_delta / prev_amt) * Decimal(100))
            anomalies.append(
                f"PRICE_CREEP: {args.merchant} {args.plan} rose from {prev_amt} to {amount} {currency} "
                f"(+{price_creep_delta}, +{price_creep_pct}%)"
            )
        else:
          prev_mo = monthly_equivalent(prev_amt, prev_cycle)
          curr_mo = monthly_equivalent(amount, args.cycle)
          anomalies.append(
              f"CYCLE_CHANGED: {args.merchant} {args.plan} changed from {prev_cycle} ({prev_amt} {currency}) "
              f"to {args.cycle} ({amount} {currency})"
          )
          if prev_mo is not None and curr_mo is not None and prev_mo > 0 and curr_mo > prev_mo:
            price_creep_delta = q2(curr_mo - prev_mo)
            price_creep_pct = q2(((curr_mo - prev_mo) / prev_mo) * Decimal(100))
            anomalies.append(
                f"PRICE_CREEP: normalized monthly rate rose from {q2(prev_mo)} to {q2(curr_mo)} {currency}/mo "
                f"(+{price_creep_delta}/mo, +{price_creep_pct}%)"
            )
    except (ValueError, TypeError, InvalidOperation) as exc:
      print(f"Error: {exc}", file=sys.stderr)
      return 1

    # Supersede all prior active/trial records for same merchant+plan+currency so exposure/burn is never double counted
    if args.status in ("active", "cancelled", "trial"):
      for prior in prior_matches:
        if prior.get("status") in ("active", "trial"):
          prior["status"] = "superseded"

  now = utc_now_iso()
  rec_seed = f"{merchant_norm}|{plan_norm}|{renewal_dt.isoformat()}|{now}|{len(records)}"
  record_id = "sub_" + hashlib.sha256(rec_seed.encode("utf-8")).hexdigest()[:10]

  record = {
      "record_id": record_id,
      "created_at": now,
      "merchant": args.merchant.strip(),
      "plan": args.plan.strip(),
      "category": args.category.strip().lower() or "general",
      "amount": str(amount),
      "currency": currency,
      "cycle": args.cycle,
      "renewal_date": renewal_dt.isoformat(),
      "cancel_before_days": args.cancel_before_days,
      "cancel_deadline": cancel_deadline,
      "status": args.status,
      "source_email_id": source_email_id or None,
      "price_creep_delta": str(price_creep_delta),
      "price_creep_pct": str(price_creep_pct),
      "anomalies": anomalies,
  }

  records.append(record)
  write_json(ledger_path, ledger)
  write_json(out_path, {"action": "INGESTED", "record": record, "anomalies": anomalies})
  print(f"OK: Ingested {record_id} ({args.merchant} {amount} {currency}, anomalies={len(anomalies)}) -> {out_path}")
  return 0


def cmd_scan_renewals(args: argparse.Namespace) -> int:
  ledger_path = Path(args.ledger)
  out_path = Path(args.output)
  if ledger_path.resolve() == out_path.resolve():
    print("Error: --output must be a separate path from --ledger to avoid overwriting ledger", file=sys.stderr)
    return 1

  try:
    ledger = validate_ledger(read_json(ledger_path, "subscriptions ledger"))
    as_of = parse_iso_date(args.as_of_date, "--as-of-date")
    if args.window_days < 0:
      raise ValueError("--window-days must be >= 0")
  except (FileNotFoundError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  alerts = []
  recurring_burn: dict[str, dict[str, Decimal]] = {}
  trial_exposure: dict[str, Decimal] = {}

  for idx, rec in enumerate(ledger.get("records", [])):
    if not isinstance(rec, dict):
      print(f"Error: record[{idx}] in subscriptions ledger must be a JSON object", file=sys.stderr)
      return 1
    status = rec.get("status")
    if status in ("cancelled", "superseded"):
      continue
    if status not in ("active", "trial"):
      print(f"Error: record[{idx}] has invalid or missing status {status!r}", file=sys.stderr)
      return 1

    try:
      for req_key in ("record_id", "merchant", "plan", "currency", "renewal_date", "cancel_deadline"):
        val = rec.get(req_key)
        if not isinstance(val, str) or not val.strip():
          raise ValueError(f"record[{idx}] missing or empty string {req_key!r}")
      if "amount" not in rec or rec["amount"] is None:
        raise ValueError(f"record[{idx}] missing 'amount'")
      amt = q2(parse_decimal(rec["amount"], f"record[{idx}].amount"))
      curr = rec["currency"].upper().strip()
      cycle = rec.get("cycle", "monthly")
      if not isinstance(cycle, str) or cycle not in VALID_CYCLES:
        raise ValueError(f"record[{idx}] has invalid cycle {cycle!r}")
      renewal_dt = parse_iso_date(rec["renewal_date"], f"record[{idx}].renewal_date")
      cancel_dt = parse_iso_date(rec["cancel_deadline"], f"record[{idx}].cancel_deadline")
      raw_creep = rec.get("price_creep_delta", "0")
      creep = q2(parse_decimal("0" if raw_creep is None else raw_creep, f"record[{idx}].price_creep_delta"))
      raw_creep_pct = rec.get("price_creep_pct", "0.00")
      creep_pct = q2(parse_decimal("0.00" if raw_creep_pct is None else raw_creep_pct, f"record[{idx}].price_creep_pct"))
    except (ValueError, TypeError, InvalidOperation) as exc:
      print(f"Error: {exc}", file=sys.stderr)
      return 1

    days_to_renewal = (renewal_dt - as_of).days
    days_to_cancel = (cancel_dt - as_of).days

    if status == "trial":
      trial_exposure[curr] = trial_exposure.get(curr, Decimal(0)) + amt
      if days_to_renewal < 0:
        alerts.append({
            "severity": "CRITICAL",
            "alert_type": "TRIAL_OVERDUE",
            "record_id": rec["record_id"],
            "merchant": rec["merchant"],
            "plan": rec["plan"],
            "amount": str(q2(amt)),
            "currency": curr,
            "renewal_date": renewal_dt.isoformat(),
            "cancel_deadline": cancel_dt.isoformat(),
            "days_to_cancel_deadline": days_to_cancel,
            "days_to_renewal": days_to_renewal,
        })
      elif days_to_cancel <= args.window_days or days_to_renewal <= args.window_days:
        alerts.append({
            "severity": "HIGH",
            "alert_type": "TRIAL_EXPIRING",
            "record_id": rec["record_id"],
            "merchant": rec["merchant"],
            "plan": rec["plan"],
            "amount": str(q2(amt)),
            "currency": curr,
            "renewal_date": renewal_dt.isoformat(),
            "cancel_deadline": cancel_dt.isoformat(),
            "days_to_cancel_deadline": days_to_cancel,
            "days_to_renewal": days_to_renewal,
        })
    elif status == "active":
      if cycle in ("monthly", "quarterly", "annual"):
        annual = {
            "monthly": amt * Decimal(12),
            "quarterly": amt * Decimal(4),
            "annual": amt,
        }[cycle]
        monthly = annual / Decimal(12)
        bucket = recurring_burn.setdefault(curr, {"monthly": Decimal(0), "annual": Decimal(0)})
        bucket["monthly"] += monthly
        bucket["annual"] += annual

      if days_to_renewal < 0:
        alerts.append({
            "severity": "MEDIUM",
            "alert_type": "RENEWAL_DATE_STALE",
            "record_id": rec["record_id"],
            "merchant": rec["merchant"],
            "plan": rec["plan"],
            "amount": str(q2(amt)),
            "currency": curr,
            "renewal_date": renewal_dt.isoformat(),
            "cancel_deadline": cancel_dt.isoformat(),
            "days_to_cancel_deadline": days_to_cancel,
            "days_to_renewal": days_to_renewal,
        })
      elif days_to_cancel <= args.window_days:
        alerts.append({
            "severity": "MEDIUM",
            "alert_type": "URGENT_CANCEL_WINDOW",
            "record_id": rec["record_id"],
            "merchant": rec["merchant"],
            "plan": rec["plan"],
            "amount": str(q2(amt)),
            "currency": curr,
            "renewal_date": renewal_dt.isoformat(),
            "cancel_deadline": cancel_dt.isoformat(),
            "days_to_cancel_deadline": days_to_cancel,
            "days_to_renewal": days_to_renewal,
        })

    if creep > 0:
      alerts.append({
          "severity": "HIGH",
          "alert_type": "PRICE_CREEP_ALERT",
          "record_id": rec["record_id"],
          "merchant": rec["merchant"],
          "plan": rec["plan"],
          "amount": str(amt),
          "currency": curr,
          "price_creep_delta": str(creep),
          "price_creep_pct": str(creep_pct),
          "days_to_cancel_deadline": days_to_cancel,
          "days_to_renewal": days_to_renewal,
      })

  sev_rank = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2}
  alerts.sort(key=lambda a: (sev_rank.get(a["severity"], 9), a["days_to_cancel_deadline"]))

  try:
    burn_out = {
        curr: {"monthly_normalized": str(q2(v["monthly"])), "annualized": str(q2(v["annual"]))}
        for curr, v in sorted(recurring_burn.items())
    }
    trial_out = {curr: str(q2(v)) for curr, v in sorted(trial_exposure.items())}
  except (ValueError, InvalidOperation) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  report = {
      "scanned_at": utc_now_iso(),
      "as_of_date": as_of.isoformat(),
      "window_days": args.window_days,
      "alert_count": len(alerts),
      "alerts": alerts,
      "recurring_burn_by_currency": burn_out,
      "pending_trial_exposure_by_currency": trial_out,
  }
  write_json(out_path, report)
  print(f"OK: Renewal scan found {len(alerts)} alerts -> {out_path}")
  return 0


def cmd_triage_inbox(args: argparse.Namespace) -> int:
  msg_path = Path(args.messages_file)
  out_path = Path(args.output)
  if msg_path.resolve() == out_path.resolve():
    print("Error: --output must be a separate path from --messages-file", file=sys.stderr)
    return 1

  try:
    messages = read_json(msg_path, "messages file")
    if not isinstance(messages, list):
      raise TypeError("messages file must be a JSON array")
  except (FileNotFoundError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  buckets: dict[str, list[dict]] = {
      "SECURITY_BILLING": [],
      "TRAVEL_LOGISTICS": [],
      "ACTION_REQUIRED": [],
      "RECEIPT_ARCHIVE": [],
      "NOISE_PROMO": [],
      "GENERAL_REVIEW": [],
  }

  skipped_invalid = 0
  for idx, msg in enumerate(messages):
    if not isinstance(msg, dict):
      skipped_invalid += 1
      continue
    subject = str(msg.get("subject") or "")
    snippet = str(msg.get("snippet") or "")
    sender = str(msg.get("sender") or "")
    combined = re.sub(r"\s+", " ", f"{sender} {subject} {snippet}")

    assigned = "GENERAL_REVIEW"
    matched_rule = None
    for bucket_name, patterns in TRIAGE_RULES:
      for pat in patterns:
        m = re.search(pat, combined, flags=re.IGNORECASE | re.DOTALL)
        if m:
          assigned = bucket_name
          matched_rule = m.group(0)
          break
      if matched_rule:
        break

    buckets[assigned].append({
        "id": str(msg.get("id") or f"msg_{idx}"),
        "sender": sender,
        "subject": subject,
        "received_at": msg.get("received_at"),
        "matched_signal": matched_rule,
    })

  valid_total = sum(len(v) for v in buckets.values())
  report = {
      "triaged_at": utc_now_iso(),
      "total_messages": valid_total,
      "skipped_invalid_entries": skipped_invalid,
      "counts": {k: len(v) for k, v in buckets.items()},
      "buckets": buckets,
  }
  write_json(out_path, report)
  print(f"OK: Triaged {valid_total} inbox messages -> {out_path}")
  return 0


def cmd_generate_cancel_draft(args: argparse.Namespace) -> int:
  ledger_path = Path(args.ledger)
  out_path = Path(args.output)
  if ledger_path.resolve() == out_path.resolve():
    print("Error: --output must be a separate path from --ledger to avoid overwriting ledger", file=sys.stderr)
    return 1

  record_id = args.record_id.strip()
  user_name = args.user_name.strip()
  agent_email = args.agent_email.strip()
  reason = args.reason.strip() or "No longer needed"
  if not record_id or not user_name or not agent_email:
    print("Error: --record-id, --user-name, and --agent-email must be non-empty", file=sys.stderr)
    return 1
  if any(ch in user_name or ch in agent_email for ch in ("\r", "\n")):
    print("Error: --user-name and --agent-email must not contain newline characters", file=sys.stderr)
    return 1

  try:
    ledger = validate_ledger(read_json(ledger_path, "subscriptions ledger"))
  except (FileNotFoundError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  match = None
  for rec in ledger.get("records", []):
    if isinstance(rec, dict) and rec.get("record_id") == record_id:
      match = rec
      break

  if not match:
    print(f"Error: record_id {record_id!r} not found in {ledger_path}", file=sys.stderr)
    return 1

  match_status = match.get("status")
  if match_status in ("cancelled", "superseded"):
    print(
        f"Error: record_id {record_id!r} has status {match_status!r}; "
        "select the active/trial record instead of sending a duplicate cancellation",
        file=sys.stderr,
    )
    return 1
  if match_status not in ("active", "trial"):
    print(f"Error: matched record {record_id!r} has invalid status {match_status!r}", file=sys.stderr)
    return 1

  try:
    for req_key in ("record_id", "merchant", "plan", "currency"):
      val = match.get(req_key)
      if not isinstance(val, str) or not val.strip():
        raise ValueError(f"matched record {record_id!r} missing or empty string field {req_key!r}")
    if "amount" not in match or match["amount"] is None:
      raise ValueError(f"matched record {record_id!r} missing required field 'amount'")
    match_amount = str(q2(parse_decimal(match["amount"], f"record {record_id!r}.amount")))
    match_renewal = parse_iso_date(match.get("renewal_date"), f"record {record_id!r}.renewal_date").isoformat()
    match_merchant = match["merchant"].strip()
    match_plan = match["plan"].strip()
    match_currency = match["currency"].strip().upper()
  except (ValueError, TypeError, InvalidOperation) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  subject = f"Cancellation & Non-Renewal Request: {match_plan} ({user_name})"
  body = "\n".join([
      f"Hello {match_merchant} Billing Support,",
      "",
      (
          f"I am writing via Cue as the authorized assistant for {user_name} to request "
          f"cancellation and immediate non-renewal of the '{match_plan}' subscription/trial "
          f"({match_amount} {match_currency} scheduled for {match_renewal})."
      ),
      "",
      f"Reason: {reason}",
      "",
      (
          "Please ensure no renewal charge is billed and reply directly to "
          f"{agent_email} with written confirmation and a cancellation reference number."
      ),
      "",
      "Thank you,",
      f"Cue AI Assistant for {user_name}",
  ])

  draft = {
      "generated_at": utc_now_iso(),
      "status": "DRAFT_REQUIRES_USER_APPROVAL",
      "record_id": match["record_id"].strip(),
      "merchant": match_merchant,
      "from_agent_email": agent_email,
      "subject": subject,
      "body": body,
      "approval_prompt": (
          f"Do you approve sending this cancellation email to {match_merchant} for "
          f"'{match_plan}' ({match_amount} {match_currency} on {match_renewal})?"
      ),
  }
  write_json(out_path, draft)
  print(f"OK: Approval-gated cancellation draft written to {out_path}")
  return 0


def build_parser() -> argparse.ArgumentParser:
  parser = argparse.ArgumentParser(description="Cue by Manus Inbox & Subscription Defender CLI")
  sub = parser.add_subparsers(dest="command", required=True)

  p_ing = sub.add_parser("ingest-record", help="Register subscription, trial, or invoice idempotently")
  p_ing.add_argument("--ledger", required=True)
  p_ing.add_argument("--merchant", required=True)
  p_ing.add_argument("--plan", required=True)
  p_ing.add_argument("--amount", required=True)
  p_ing.add_argument("--currency", required=True)
  p_ing.add_argument("--cycle", required=True, choices=VALID_CYCLES)
  p_ing.add_argument("--renewal-date", required=True, help="YYYY-MM-DD")
  p_ing.add_argument("--cancel-before-days", type=int, required=True)
  p_ing.add_argument("--status", required=True, choices=VALID_STATUSES)
  p_ing.add_argument("--category", default="general")
  p_ing.add_argument("--source-email-id", default="")
  p_ing.add_argument("--output", required=True)

  p_scan = sub.add_parser("scan-renewals", help="Detect expiring trials, cancel windows, and burn rate")
  p_scan.add_argument("--ledger", required=True)
  p_scan.add_argument("--as-of-date", required=True, help="YYYY-MM-DD")
  p_scan.add_argument("--window-days", type=int, required=True)
  p_scan.add_argument("--output", required=True)

  p_tri = sub.add_parser("triage-inbox", help="Deterministically classify inbox metadata JSON")
  p_tri.add_argument("--messages-file", required=True)
  p_tri.add_argument("--output", required=True)

  p_can = sub.add_parser("generate-cancel-draft", help="Draft approval-gated cancellation email")
  p_can.add_argument("--ledger", required=True)
  p_can.add_argument("--record-id", required=True)
  p_can.add_argument("--user-name", required=True)
  p_can.add_argument("--agent-email", required=True)
  p_can.add_argument("--reason", default="No longer needed")
  p_can.add_argument("--output", required=True)

  return parser


def main() -> int:
  parser = build_parser()
  args = parser.parse_args()
  dispatch = {
      "ingest-record": cmd_ingest_record,
      "scan-renewals": cmd_scan_renewals,
      "triage-inbox": cmd_triage_inbox,
      "generate-cancel-draft": cmd_generate_cancel_draft,
  }
  try:
    return dispatch[args.command](args)
  except (OSError, ValueError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1


if __name__ == "__main__":
  sys.exit(main())
