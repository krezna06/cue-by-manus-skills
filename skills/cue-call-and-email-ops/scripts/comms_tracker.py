#!/usr/bin/env python3
"""Cue by Manus Call & Email Ops CLI.

Manages pre-outreach briefs, forwarded inbound call triage (with scam/OTP
defense), persistent interaction ledgers, and Markdown handoff digests.
Zero third-party dependencies — Python 3 stdlib only.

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
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

UNIVERSAL_RED_LINES = [
    "Never disclose bank PINs, card CVV, passwords, SSN/national ID, or 2FA/OTP codes.",
    "Never authorize binding payments, non-refundable charges, or contract cancellations without explicit human approval.",
    "Always disclose clearly that you are a Cue AI assistant acting on behalf of the user.",
]

SCAM_PATTERNS = [
    r"\b(?:read(?:ing)?|tell(?:ing)?|give|giving|share|sharing|provid(?:e|ing)|confirm(?:ing)?|repeat(?:ing)?|send(?:ing)?|dictat(?:e|ing))\b[\s\S]{0,60}\b(?:otp|one[-\s]?time\s+(?:pass(?:code|word)|code)|verification\s+code|security\s+code|login\s+code|sms\s+code|auth(?:entication)?\s+code|2fa\s+code|6[-\s]?digit\s+(?:verification\s+)?code|passcode|password|pin|cvv|social\s+security\s+number|ssn)\b",
    r"\b(?:what\s+is|enter(?:ing)?|say(?:ing)?)\b[\s\S]{0,40}\b(?:otp|verification\s+code|one[-\s]?time\s+(?:pass(?:code|word)|code)|6[-\s]?digit\s+(?:verification\s+)?code|cvv|atm\s+pin|password|social\s+security\s+number|ssn)\b",
    r"\b(?:sebutkan|berikan|kirim(?:kan)?|bacakan)\b[\s\S]{0,40}\b(?:kode\s+(?:otp|verifikasi|keamanan|rahasia)|pin\s+(?:atm|bank|kartu)|cvv|password)\b",
    r"\bgift\s*cards?\b",
    r"\bwire\s+transfer\b",
    r"\barrest\s+warrant\b",
    r"\bsocial\s+security\s+(?:suspended|frozen)\b",
    r"\b(?:anydesk|teamviewer|rustdesk|ultraviewer|remote\s+access)\b",
    r"\b(?:bitcoin|btc|usdt|ethereum|crypto(?:currency)?)\b[\s\S]{0,35}\b(?:wallet|transfer|send|deposit|pay|investment)\b",
    r"\bextended\s+(?:car|auto|vehicle)\s+warranty\b",
    r"\birs\s+(?:lawsuit|arrest|final\s+notice)\b",
    r"\b(?:kartu\s+hadiah|transfer\s+sekarang\s+juga|blokir\s+rekening)\b",
]

URGENT_PATTERNS = [
    r"\bflight\s+(?:cancel(?:led|ed)?|delay(?:ed)?|rebook|gate\s+change)\b",
    r"\bhotel\s+(?:overbook(?:ed)?|cancel(?:led|ed)?|no\s+room)\b",
    r"\b(?:courier|driver|delivery|package|parcel|kurir)\s+(?:(?:is|has|was|just)\s+){0,2}(?:at\s+(?:the\s+)?door|outside|arrived|at\s+(?:the\s+)?gate|gate|di\s+depan)\b",
    r"\b(?:hospital|emergency|urgent\s+care|clinic|doctor|rumah\s+sakit|darurat)\b",
    r"\b(?:fraud\s+alert|unauthorized\s+charge|card\s+declined)\b",
    r"\b(?:lockout|alarm\s+triggered|water\s+leak|power\s+outage)\b",
    r"\b(?:reschedul(?:ed|ing)\s+today|cancelled\s+today|running\s+late\s+for\s+today)\b",
    r"\bpenerbangan\s+(?:dibatalkan|ditunda|dialihkan)\b",
]

SPAM_PATTERNS = [
    r"\b(?:press\s+1|press\s+2)\s+to\s+(?:speak|claim|opt)\b",
    r"\bpre-?approved\s+(?:loan|credit|mortgage)\b",
    r"\bsolar\s+panel\s+(?:rebate|program)\b",
    r"\bunsolicited\b",
    r"\blimited[- ]time\s+(?:offer|promotion|discount)\b",
    r"\bseo\s+services\b",
    r"\btimeshare\b",
    r"\bsurvey\s+for\s+a\s+chance\s+to\s+win\b",
    r"\b(?:pinjaman\s+online|pinjol|promo\s+terbatas|kredit\s+tanpa\s+agunan)\b",
]

ACTION_PATTERNS = [
    r"\b(?:call\s+(?:me|us)\s+back|callback|return\s+(?:my|our)\s+call|hubungi\s+kembali)\b",
    r"\b(?:reschedule|appointment|confirm(?:ation)?|reservation|jadwal\s+ulang|konfirmasi)\b",
    r"\b(?:invoice|billing|quote|estimate|proposal|contract|tagihan)\b",
    r"\b(?:follow\s*up|waiting\s+for\s+your\s+reply|deadline)\b",
]


def utc_now_iso() -> str:
  return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def normalize_phone(raw: str) -> str:
  return re.sub(r"\D+", "", raw or "")


def phone_matches(caller_digits: str, vip_digits: str) -> bool:
  """Match E.164 and local trunk-zero numbers safely without short-suffix false positives."""
  if not caller_digits or not vip_digits:
    return False
  if caller_digits == vip_digits:
    return True
  c_core = caller_digits.lstrip("0")
  v_core = vip_digits.lstrip("0")
  if not c_core or not v_core:
    return False
  if c_core == v_core:
    return True
  # Require at least 8 core digits for suffix matching (prevents 7-digit local numbers matching random area codes)
  min_len = min(len(c_core), len(v_core))
  if min_len < 8:
    return False
  # If one number is E.164 (longer with country code) and the other is national core (e.g. +62 21 555 0199 vs 021 555 0199)
  shorter, longer = (c_core, v_core) if len(c_core) <= len(v_core) else (v_core, c_core)
  if longer.endswith(shorter):
    return True
  # Compare last 10 digits when both have >= 10 core digits (e.g. +14155550199 vs 4155550199)
  return len(c_core) >= 10 and len(v_core) >= 10 and c_core[-10:] == v_core[-10:]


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


def validate_iso_date(raw: str, field_name: str) -> str:
  try:
    return date.fromisoformat(raw.strip()).isoformat()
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


def match_patterns(text: str, patterns: list[str]) -> list[str]:
  normalized = re.sub(r"\s+", " ", text)
  hits = []
  for pat in patterns:
    m = re.search(pat, normalized, flags=re.IGNORECASE | re.DOTALL)
    if m:
      hits.append(m.group(0))
  return hits


def truncate_words(text: str, max_words: int) -> str:
  words = text.split()
  if len(words) <= max_words:
    return " ".join(words)
  return " ".join(words[:max_words - 1]) + "..."


def cmd_create_brief(args: argparse.Namespace) -> int:
  if (
      not args.counterparty.strip()
      or not args.contact.strip()
      or not args.objective.strip()
      or not args.currency.strip()
  ):
    print("Error: --counterparty, --contact, --objective, and --currency must be non-empty", file=sys.stderr)
    return 1
  try:
    max_quote = parse_decimal(args.max_quote, "--max-quote") if args.max_quote is not None else None
    deadline = validate_iso_date(args.deadline, "--deadline") if args.deadline else None
  except (ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  custom_red_lines = []
  if args.red_lines:
    custom_red_lines = [item.strip() for item in args.red_lines.split(",") if item.strip()]

  all_red_lines = list(UNIVERSAL_RED_LINES)
  for line in custom_red_lines:
    if line not in all_red_lines:
      all_red_lines.append(line)

  now = utc_now_iso()
  brief_seed = f"{args.channel}|{args.counterparty}|{args.contact}|{now}"
  brief_id = "brief_" + hashlib.sha256(brief_seed.encode("utf-8")).hexdigest()[:10]

  brief = {
      "schema_version": "1.0",
      "platform": "cue-by-manus",
      "brief_id": brief_id,
      "created_at": now,
      "channel": args.channel,
      "counterparty": args.counterparty.strip(),
      "contact": args.contact.strip(),
      "objective": args.objective.strip(),
      "max_quote": str(max_quote) if max_quote is not None else None,
      "currency": args.currency.upper().strip(),
      "deadline": deadline,
      "ai_disclosure_line": (
          "Hello, I am an AI assistant calling/writing via Cue on behalf of my user "
          "to handle a quick inquiry and capture confirmed details."
      ),
      "red_lines": all_red_lines,
      "requires_user_approval_before_commitment": True,
  }

  out_path = Path(args.output)
  write_json(out_path, brief)
  print(f"OK: Pre-outreach brief {brief_id} written to {out_path}")
  return 0


def cmd_triage_call(args: argparse.Namespace) -> int:
  if not args.caller_number.strip():
    print("Error: --caller-number must be non-empty", file=sys.stderr)
    return 1
  t_path = Path(args.transcript_file)
  out_path = Path(args.output)
  if t_path.resolve() == out_path.resolve():
    print("Error: --output must be a separate path from --transcript-file", file=sys.stderr)
    return 1
  if args.vip_file and Path(args.vip_file).resolve() == out_path.resolve():
    print("Error: --output must be a separate path from --vip-file", file=sys.stderr)
    return 1

  if not t_path.exists():
    print(f"Error: transcript file not found: {t_path}", file=sys.stderr)
    return 1
  if not t_path.is_file():
    print(f"Error: transcript path is not a regular file: {t_path}", file=sys.stderr)
    return 1

  try:
    raw_text = t_path.read_text(encoding="utf-8").strip()
  except (UnicodeDecodeError, OSError) as exc:
    print(f"Error: could not read transcript file ({t_path}): {exc}", file=sys.stderr)
    return 1
  if not raw_text:
    print("Error: transcript file is empty", file=sys.stderr)
    return 1

  if raw_text.startswith("{"):
    try:
      parsed = json.loads(raw_text)
      if isinstance(parsed, dict) and "transcript" in parsed:
        transcript = parsed["transcript"].strip() if isinstance(parsed["transcript"], str) else ""
      else:
        transcript = raw_text
    except json.JSONDecodeError:
      transcript = raw_text
  else:
    transcript = raw_text

  if not transcript:
    print("Error: transcript text is empty", file=sys.stderr)
    return 1

  vip_matched = False
  if args.vip_file:
    try:
      vip_list = read_json(Path(args.vip_file), "VIP list")
      if not isinstance(vip_list, list):
        raise TypeError("VIP file must be a JSON array of phone numbers or names")
    except (FileNotFoundError, ValueError, TypeError) as exc:
      print(f"Error: {exc}", file=sys.stderr)
      return 1

    norm_caller = normalize_phone(args.caller_number)
    caller_name_low = args.caller_name.strip().lower()
    for entry in vip_list:
      if not isinstance(entry, str):
        continue
      s = entry.strip()
      if not s:
        continue
      entry_digits = normalize_phone(s)
      if phone_matches(norm_caller, entry_digits):
        vip_matched = True
        break
      if caller_name_low and caller_name_low != "unknown" and s.lower() == caller_name_low:
        vip_matched = True
        break

  scam_hits = match_patterns(transcript, SCAM_PATTERNS)
  urgent_hits = match_patterns(transcript, URGENT_PATTERNS)
  spam_hits = match_patterns(transcript, SPAM_PATTERNS)
  action_hits = match_patterns(transcript, ACTION_PATTERNS)

  if scam_hits:
    category = "SCAM_SUSPECTED"
    priority = 100
    interrupt_user = False
    recommended_action = (
        "Terminate call immediately. Do NOT disclose OTP/PIN/financial info. "
        "Block number and log security warning silently."
    )
    matched = scam_hits
  elif vip_matched or urgent_hits:
    category = "URGENT_INTERRUPT"
    priority = 95 if vip_matched else 90
    interrupt_user = True
    recommended_action = "Send immediate Cue/WhatsApp push alert to user with callback details."
    matched = (["VIP_MATCH"] if vip_matched else []) + urgent_hits
  elif spam_hits and not action_hits:
    category = "SPAM_BLOCK"
    priority = 10
    interrupt_user = False
    recommended_action = "Do not interrupt user. Archive call and block/silence future calls."
    matched = spam_hits
  elif action_hits:
    category = "ACTION_REQUIRED"
    priority = 60
    interrupt_user = False
    recommended_action = "Include in next Cue briefing with proposed follow-up action."
    matched = action_hits
  else:
    category = "FYI_DIGEST"
    priority = 25
    interrupt_user = False
    recommended_action = "Include one-line note in daily digest."
    matched = []

  caller_name = args.caller_name.strip() or "Unknown"
  caller_number = args.caller_number.strip()
  snippet = truncate_words(re.sub(r"\s+", " ", transcript), 28)
  push_text = truncate_words(
      f"[{category}] Call from {caller_name} ({caller_number}): {snippet}",
      55,
  )

  result = {
      "triaged_at": utc_now_iso(),
      "caller_name": caller_name,
      "caller_number": caller_number,
      "vip_matched": vip_matched,
      "category": category,
      "priority": priority,
      "interrupt_user": interrupt_user,
      "do_not_disclose_warning": bool(scam_hits),
      "matched_signals": matched,
      "recommended_action": recommended_action,
      "mobile_push_summary": push_text,
  }

  write_json(out_path, result)
  print(f"OK: Triaged as {category} (interrupt={interrupt_user}) -> {out_path}")
  return 0


def cmd_log_interaction(args: argparse.Namespace) -> int:
  ledger_path = Path(args.ledger)
  out_path = Path(args.output)
  if ledger_path.resolve() == out_path.resolve():
    print("Error: --output must be a separate path from --ledger to avoid overwriting ledger", file=sys.stderr)
    return 1
  if args.brief and Path(args.brief).resolve() == out_path.resolve():
    print("Error: --output must be a separate path from --brief to avoid overwriting brief", file=sys.stderr)
    return 1
  if not args.counterparty.strip() or not args.summary.strip() or not args.currency.strip():
    print("Error: --counterparty, --summary, and --currency must be non-empty", file=sys.stderr)
    return 1

  try:
    quoted = parse_decimal(args.quoted_amount, "--quoted-amount") if args.quoted_amount is not None else None
    followup = validate_iso_date(args.followup_date, "--followup-date") if args.followup_date else None
  except (ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  if not args.output.strip() or (out_path.exists() and out_path.is_dir()):
    print(f"Error: invalid --output file path: {args.output!r}", file=sys.stderr)
    return 1

  if ledger_path.exists():
    try:
      ledger = read_json(ledger_path, "comms ledger")
      if not isinstance(ledger, dict) or not isinstance(ledger.get("interactions", []), list):
        raise TypeError("comms ledger must be a JSON object with an 'interactions' array")
      for idx, item in enumerate(ledger.get("interactions", [])):
        if not isinstance(item, dict):
          raise TypeError(f"comms ledger interactions[{idx}] must be a JSON object")
    except (ValueError, TypeError) as exc:
      print(f"Error: {exc}", file=sys.stderr)
      return 1
  else:
    ledger = {"schema_version": "1.0", "platform": "cue-by-manus", "interactions": []}

  flags = []
  brief_id = None
  if args.brief:
    try:
      brief = read_json(Path(args.brief), "pre-outreach brief")
      if not isinstance(brief, dict):
        raise TypeError("pre-outreach brief must be a JSON object")
    except (FileNotFoundError, ValueError, TypeError) as exc:
      print(f"Error: {exc}", file=sys.stderr)
      return 1
    brief_id = brief.get("brief_id")
    if quoted is not None and brief.get("max_quote") is not None:
      raw_brief_curr = brief.get("currency", "USD")
      if raw_brief_curr is None:
        brief_curr = "USD"
      elif isinstance(raw_brief_curr, str) and raw_brief_curr.strip():
        brief_curr = raw_brief_curr.strip().upper()
      else:
        print(f"Error: brief.currency must be a non-empty string, got {raw_brief_curr!r}", file=sys.stderr)
        return 1
      cur = args.currency.upper().strip()
      if brief_curr != cur:
        flags.append(f"CURRENCY_MISMATCH: brief expected {brief_curr}, interaction quoted {cur}")
      else:
        try:
          brief_cap = parse_decimal(brief["max_quote"], "brief.max_quote")
        except (ValueError, TypeError) as exc:
          print(f"Error: {exc}", file=sys.stderr)
          return 1
        if quoted > brief_cap:
          flags.append(f"OVER_BUDGET_QUOTE: quoted {quoted} {cur} exceeds max_quote {brief['max_quote']} {brief_curr}")

  conf_code = (args.confirmation_code or "").strip()
  if args.booking_claimed and not conf_code:
    flags.append("MISSING_CONFIRMATION_CODE: booking claimed without a vendor confirmation code")

  interactions = ledger.setdefault("interactions", [])
  now = utc_now_iso()
  entry_id = "ix_" + hashlib.sha256(
      f"{now}|{len(interactions)}|{args.counterparty}|{args.summary}".encode()
  ).hexdigest()[:10]
  entry = {
      "interaction_id": entry_id,
      "timestamp": now,
      "brief_id": brief_id,
      "channel": args.channel,
      "direction": args.direction,
      "counterparty": args.counterparty.strip(),
      "summary": args.summary.strip(),
      "confirmation_code": conf_code or None,
      "quoted_amount": str(quoted) if quoted is not None else None,
      "currency": args.currency.upper().strip(),
      "followup_date": followup,
      "booking_claimed": bool(args.booking_claimed),
      "needs_approval": bool(args.needs_approval or any(f.startswith("OVER_BUDGET") for f in flags)),
      "audit_flags": flags,
  }

  interactions.append(entry)
  write_json(ledger_path, ledger)
  write_json(out_path, {"logged": entry, "total_interactions": len(interactions)})
  print(f"OK: Logged {entry_id} (flags={len(flags)}) -> {out_path}")
  return 0


def cmd_export_digest(args: argparse.Namespace) -> int:
  ledger_path = Path(args.ledger)
  out_path = Path(args.output)
  if ledger_path.resolve() == out_path.resolve():
    print("Error: --output must be a separate path from --ledger to avoid overwriting ledger", file=sys.stderr)
    return 1

  try:
    ledger = read_json(ledger_path, "comms ledger")
    if not isinstance(ledger, dict) or not isinstance(ledger.get("interactions", []), list):
      raise TypeError("comms ledger must be a JSON object with an 'interactions' array")
    interactions = ledger.get("interactions", [])
    for idx, item in enumerate(interactions):
      if not isinstance(item, dict):
        raise TypeError(f"comms ledger interactions[{idx}] must be a JSON object")
  except (FileNotFoundError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  approvals = [x for x in interactions if x.get("needs_approval")]
  confirmations = [x for x in interactions if x.get("confirmation_code")]
  followups = [x for x in interactions if isinstance(x.get("followup_date"), str) and x.get("followup_date")]

  lines = [
      "# Cue Call & Email Ops Digest",
      f"- **Generated**: {utc_now_iso()}",
      f"- **Total Logged Interactions**: {len(interactions)}",
      "",
      "## Pending Human Approvals",
  ]
  if approvals:
    for item in approvals:
      q_amt = item.get("quoted_amount")
      q_curr = item.get("currency", "")
      q = f" ({q_amt} {q_curr})".replace(" )", ")") if q_amt else ""
      raw_flags = item.get("audit_flags")
      if isinstance(raw_flags, list) and raw_flags:
        flag_txt = f" | FLAGS: {'; '.join(str(x) for x in raw_flags)}"
      elif isinstance(raw_flags, str) and raw_flags.strip():
        flag_txt = f" | FLAGS: {raw_flags.strip()}"
      else:
        flag_txt = ""
      lines.append(
          f"- **{item.get('counterparty', 'Unknown')}** [{item.get('channel', '?')}]{q}: "
          f"{item.get('summary', '')}{flag_txt}"
      )
  else:
    lines.append("- None")

  lines.extend(["", "## Confirmation Codes"])
  if confirmations:
    for item in confirmations:
      lines.append(f"- **{item.get('counterparty', 'Unknown')}**: `{item['confirmation_code']}` — {item.get('summary', '')}")
  else:
    lines.append("- None")

  lines.extend(["", "## Scheduled Follow-Ups"])
  if followups:
    for item in sorted(followups, key=lambda r: r["followup_date"]):
      lines.append(f"- `{item['followup_date']}` — **{item.get('counterparty', 'Unknown')}** [{item.get('channel', '?')}]: {item.get('summary', '')}")
  else:
    lines.append("- None")

  write_text_atomic(out_path, "\n".join(lines) + "\n")
  print(f"OK: Comms digest written to {out_path}")
  return 0


def build_parser() -> argparse.ArgumentParser:
  parser = argparse.ArgumentParser(description="Cue by Manus Call & Email Ops CLI")
  sub = parser.add_subparsers(dest="command", required=True)

  p_brief = sub.add_parser("create-brief", help="Create locked pre-outreach dossier")
  p_brief.add_argument("--channel", required=True, choices=("phone", "email"))
  p_brief.add_argument("--counterparty", required=True)
  p_brief.add_argument("--contact", required=True, help="Phone number or email address")
  p_brief.add_argument("--objective", required=True)
  p_brief.add_argument("--max-quote", default=None, help="Optional hard quote ceiling")
  p_brief.add_argument("--currency", default="USD")
  p_brief.add_argument("--deadline", default=None, help="Optional YYYY-MM-DD deadline")
  p_brief.add_argument("--red-lines", default="", help="Comma-separated forbidden disclosures/terms")
  p_brief.add_argument("--output", required=True)

  p_tri = sub.add_parser("triage-call", help="Classify forwarded inbound Cue phone call")
  p_tri.add_argument("--transcript-file", required=True)
  p_tri.add_argument("--caller-number", required=True)
  p_tri.add_argument("--caller-name", default="Unknown")
  p_tri.add_argument("--vip-file", default=None, help="Optional JSON array of VIP numbers/names")
  p_tri.add_argument("--output", required=True)

  p_log = sub.add_parser("log-interaction", help="Log outbound/inbound call or email outcome")
  p_log.add_argument("--ledger", required=True)
  p_log.add_argument("--brief", default=None)
  p_log.add_argument("--channel", required=True, choices=("phone", "email"))
  p_log.add_argument("--direction", required=True, choices=("outbound", "inbound"))
  p_log.add_argument("--counterparty", required=True)
  p_log.add_argument("--summary", required=True)
  p_log.add_argument("--confirmation-code", default="")
  p_log.add_argument("--quoted-amount", default=None)
  p_log.add_argument("--currency", default="USD")
  p_log.add_argument("--followup-date", default=None)
  p_log.add_argument("--booking-claimed", action="store_true")
  p_log.add_argument("--needs-approval", action="store_true")
  p_log.add_argument("--output", required=True)

  p_dig = sub.add_parser("export-digest", help="Export Markdown digest of comms ledger")
  p_dig.add_argument("--ledger", required=True)
  p_dig.add_argument("--output", required=True)

  return parser


def main() -> int:
  parser = build_parser()
  args = parser.parse_args()
  dispatch = {
      "create-brief": cmd_create_brief,
      "triage-call": cmd_triage_call,
      "log-interaction": cmd_log_interaction,
      "export-digest": cmd_export_digest,
  }
  try:
    return dispatch[args.command](args)
  except (OSError, ValueError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1


if __name__ == "__main__":
  sys.exit(main())
