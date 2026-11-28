#!/usr/bin/env python3
"""Cue by Manus Wallet Deal Sniper CLI.

Exact-decimal total landed cost auditor, quiet Routine price/slot watcher,
and Tier 0-4 Cue Personal Wallet checkout gate. Pure Python 3 stdlib.

Exit codes:
  0 - Success / staged / pre-authorized
  1 - Invalid arguments, malformed JSON, or currency mismatch
  2 - Checkout blocked (prohibited Tier 4, cap exceeded, or missing evidence)
"""

import argparse
import contextlib
import json
import os
import re
import sys
import tempfile
from datetime import date, datetime, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

PROHIBITED_CATEGORIES = frozenset({
    "crypto",
    "cryptocurrency",
    "bitcoin",
    "btc",
    "eth",
    "ethereum",
    "usdt",
    "usdc",
    "stablecoin",
    "wire",
    "wire_transfer",
    "bank_wire",
    "bank_transfer",
    "gambling",
    "casino",
    "sports_betting",
    "sportsbook",
    "poker",
    "lottery",
    "p2p_cash",
    "gift_card",
    "gift_cards",
    "gift_card_bulk",
    "cash_advance",
})

PROHIBITED_CATEGORY_PATTERNS = (
    r"\bcrypto(?:currency|currencies|assets?|tokens?|coins?|wallets?|exchanges?|trading|deposits?|purchases?|payments?|transfers?)?\b",
    r"\bbitcoin\b",
    r"\bbtc\b",
    r"\beth(?:ereum)?\b",
    r"\busdt\b",
    r"\busdc\b",
    r"\bstablecoins?\b",
    r"^wire$",
    r"\b(?:bank|international|domestic|swift|money|funds?|electronic)\s+wire\b",
    r"\bwire\s+(?:transfers?|payments?|remittances?|funds?|money)\b",
    r"\b(?:western\s+union|moneygram)\b",
    r"\bbank\s+transfers?\b",
    r"\bgambl(?:e|er|ing)\b",
    r"\bcasinos?\b",
    r"\bbetting\b",
    r"\b(?:sportsbook|poker|lottery)\b",
    r"\bp2p(?:\s+(?:cash|transfers?|payments?))?\b",
    r"\be?gift\s*cards?\b",
    r"\bcash\s+advance\b",
)


def normalize_category(raw: str) -> str:
  return re.sub(r"[^a-z0-9]+", "_", (raw or "").strip().lower()).strip("_")


def is_prohibited_category(norm_cat: str) -> bool:
  normalized = normalize_category(norm_cat)
  if not normalized:
    return False
  if normalized in PROHIBITED_CATEGORIES:
    return True
  spaced = normalized.replace("_", " ")
  return any(re.search(pat, spaced) for pat in PROHIBITED_CATEGORY_PATTERNS)


def utc_now_iso() -> str:
  return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def q2(val: Decimal) -> Decimal:
  try:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
  except InvalidOperation as exc:
    raise ValueError(f"decimal value out of representable currency range: {val!r}") from exc


def parse_decimal(raw, field_name: str, allow_zero: bool = True) -> Decimal:
  if isinstance(raw, bool):
    raise TypeError(f"{field_name} must be a valid decimal, got boolean {raw!r}")
  try:
    val = Decimal(str(raw))
  except (InvalidOperation, ValueError) as exc:
    raise ValueError(f"{field_name} must be a valid decimal, got {raw!r}") from exc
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


def is_valid_iso_timestamp(raw) -> bool:
  if not isinstance(raw, str) or not raw.strip():
    return False
  cleaned = raw.strip()
  if cleaned.endswith(("Z", "z")):
    cleaned = cleaned[:-1] + "+00:00"
  try:
    datetime.fromisoformat(cleaned)
    return True
  except ValueError:
    return False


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


def cmd_compare(args: argparse.Namespace) -> int:
  cand_path = Path(args.candidates_file)
  out_path = Path(args.output)
  if cand_path.resolve() == out_path.resolve():
    print("Error: --output must be a separate path from --candidates-file", file=sys.stderr)
    return 1

  try:
    candidates = read_json(cand_path, "candidates file")
    if not isinstance(candidates, list):
      raise TypeError("candidates file must be a JSON array")
    max_total = q2(parse_decimal(args.max_total, "--max-total", allow_zero=False))
  except (FileNotFoundError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  target_currency = args.currency.upper().strip()
  if not target_currency:
    print("Error: --currency must be non-empty", file=sys.stderr)
    return 1
  required_tags = {t.strip().lower() for t in (args.required_tags or "").split(",") if t.strip()}

  layout_req = None
  if args.min_layout_capacity:
    parts = args.min_layout_capacity.split(":", 1)
    if len(parts) != 2 or not parts[0].strip():
      print("Error: --min-layout-capacity must use format layout:count (e.g. classroom:30)", file=sys.stderr)
      return 1
    try:
      min_seats = int(parts[1])
      if min_seats < 1:
        raise ValueError()
    except ValueError:
      print("Error: --min-layout-capacity count must be an integer >= 1", file=sys.stderr)
      return 1
    layout_req = (parts[0].strip().lower(), min_seats)

  qualified = []
  disqualified = []

  for idx, cand in enumerate(candidates):
    if not isinstance(cand, dict):
      disqualified.append({"index": idx, "id": f"row_{idx}", "reasons": ["Candidate entry must be a JSON object"]})
      continue

    cid = str(cand.get("id") or f"cand_{idx}")
    name = str(cand.get("name") or cid)
    vendor = str(cand.get("vendor") or "unknown")
    reasons = []

    raw_curr = cand.get("currency")
    curr = raw_curr.upper().strip() if isinstance(raw_curr, str) else ""
    if curr != target_currency:
      reasons.append(f"CURRENCY_MISMATCH: expected {target_currency}, got {curr or 'MISSING'}")

    raw_verified_at = cand.get("verified_at")
    if not is_valid_iso_timestamp(raw_verified_at):
      reasons.append("UNVERIFIED: missing or invalid ISO verified_at timestamp")

    raw_url = cand.get("source_url")
    source_url = raw_url.strip() if isinstance(raw_url, str) else ""
    if not source_url or not source_url.lower().startswith(("http://", "https://")):
      reasons.append("UNVERIFIED: missing or non-HTTP(S) source_url")

    try:
      base_price = parse_decimal(cand.get("base_price"), "base_price", allow_zero=True)
      base_price_q2 = q2(base_price)
      fees_raw = cand.get("fees", {})
      if fees_raw is None:
        fees_raw = {}
      if not isinstance(fees_raw, dict):
        raise TypeError("fees must be an object of fee_name -> amount")
      fees_parsed = {}
      fees_total = Decimal(0)
      for k, v in fees_raw.items():
        fv = parse_decimal(v, f"fees.{k}", allow_zero=True)
        fees_parsed[str(k)] = str(q2(fv))
        fees_total += fv
      fees_total_q2 = q2(fees_total)
      discount_raw = cand.get("discount", 0)
      discount = parse_decimal(0 if discount_raw is None else discount_raw, "discount", allow_zero=True)
      discount_q2 = q2(discount)
      total_landed = q2(max(Decimal(0), base_price + fees_total - discount))
      if base_price > 0:
        hidden_pct = q2((fees_total / base_price) * Decimal(100))
      elif fees_total > 0:
        hidden_pct = Decimal("100.00")
      else:
        hidden_pct = Decimal("0.00")
    except (ValueError, TypeError, InvalidOperation) as exc:
      reasons.append(f"INVALID_PRICING: {exc}")
      disqualified.append({"id": cid, "name": name, "vendor": vendor, "reasons": reasons})
      continue

    if total_landed > max_total:
      reasons.append(f"OVER_BUDGET: total {total_landed} {target_currency} > max {max_total}")

    try:
      free_cancel = parse_strict_bool(cand.get("free_cancellation", False), "free_cancellation", default=False)
    except ValueError as exc:
      free_cancel = False
      reasons.append(f"INVALID_CANCELLATION_FLAG: {exc}")
    if args.require_free_cancel and not free_cancel:
      reasons.append("NO_FREE_CANCELLATION")

    raw_tags = cand.get("tags", [])
    if raw_tags is None:
      cand_tags: set[str] = set()
    elif isinstance(raw_tags, list):
      cand_tags = {t.strip().lower() for t in raw_tags if isinstance(t, str) and t.strip()}
    else:
      cand_tags = set()
      reasons.append("INVALID_TAGS: tags must be an array of strings")
    missing_tags = sorted(required_tags - cand_tags)
    if missing_tags:
      reasons.append(f"MISSING_TAGS: {', '.join(missing_tags)}")

    if layout_req:
      layout_name, min_seats = layout_req
      cap_map = cand.get("capacity_by_layout", {})
      if not isinstance(cap_map, dict):
        reasons.append(f"MISSING_LAYOUT_CAPACITY: no capacity_by_layout for {layout_name}")
      else:
        norm_caps = {str(k).strip().lower(): v for k, v in cap_map.items()}
        actual = norm_caps.get(layout_name)
        if isinstance(actual, bool) or not isinstance(actual, int) or actual < min_seats:
          reasons.append(
              f"LAYOUT_CAPACITY_INSUFFICIENT: {layout_name} capacity is {actual!r}, need >= {min_seats}"
          )

    record = {
        "id": cid,
        "name": name,
        "vendor": vendor,
        "currency": curr,
        "base_price": str(base_price_q2),
        "fees": fees_parsed,
        "fees_total": str(fees_total_q2),
        "discount": str(discount_q2),
        "total_landed_cost": str(total_landed),
        "hidden_fee_pct": str(hidden_pct),
        "free_cancellation": free_cancel,
        "source_url": source_url,
        "verified_at": raw_verified_at.strip() if isinstance(raw_verified_at, str) else "",
    }

    if reasons:
      record["reasons"] = reasons
      disqualified.append(record)
    else:
      qualified.append(record)

  qualified.sort(key=lambda r: (Decimal(r["total_landed_cost"]), Decimal(r["hidden_fee_pct"]), r["id"]))

  md_lines = [
      f"| Rank | Option | Vendor | Base | Fees (%) | Total ({target_currency}) | Free Cancel |",
      "|---|---|---|---:|---:|---:|---|",
  ]
  for rank, item in enumerate(qualified, start=1):
    md_lines.append(
        f"| {rank} | {item['name']} | {item['vendor']} | {item['base_price']} | "
        f"{item['fees_total']} ({item['hidden_fee_pct']}%) | **{item['total_landed_cost']}** | "
        f"{'Yes' if item['free_cancellation'] else 'No'} |"
    )
  if not qualified:
    md_lines.append("| - | No candidates met all constraints | - | - | - | - | - |")

  output = {
      "ranked_at": utc_now_iso(),
      "currency": target_currency,
      "max_total": str(q2(max_total)),
      "total_evaluated": len(candidates),
      "qualified_count": len(qualified),
      "disqualified_count": len(disqualified),
      "qualified": qualified,
      "disqualified": disqualified,
      "markdown_table": "\n".join(md_lines),
  }
  write_json(out_path, output)
  print(f"OK: Audited {len(candidates)} offers ({len(qualified)} qualified, {len(disqualified)} disqualified) -> {out_path}")
  return 0


def validate_watch_item(
    item,
    item_id: str,
    expected_currency: str,
) -> tuple[Decimal, Decimal, Decimal | None, str | None, list[dict], Decimal]:
  if not isinstance(item, dict):
    raise TypeError(f"corrupted watch entry for {item_id!r}: expected JSON object")

  stored_curr = item.get("currency")
  if not isinstance(stored_curr, str) or not stored_curr.strip():
    raise ValueError(f"corrupted watch entry for {item_id!r}: missing or invalid 'currency'")
  if stored_curr.upper().strip() != expected_currency:
    raise ValueError(
        f"Currency mismatch for {item_id}: stored {stored_curr}, got {expected_currency}"
    )

  if "baseline_price" not in item or item["baseline_price"] is None:
    raise ValueError(f"corrupted watch entry for {item_id!r}: missing 'baseline_price'")
  baseline = q2(parse_decimal(item["baseline_price"], f"watch.{item_id}.baseline_price", allow_zero=True))

  if "historical_low" not in item or item["historical_low"] is None:
    raise ValueError(f"corrupted watch entry for {item_id!r}: missing 'historical_low'")
  hist_low_stored = q2(parse_decimal(item["historical_low"], f"watch.{item_id}.historical_low", allow_zero=True))

  raw_last_price = item.get("last_alerted_price")
  last_alert_price = (
      q2(parse_decimal(raw_last_price, f"watch.{item_id}.last_alerted_price", allow_zero=True))
      if raw_last_price is not None
      else None
  )

  raw_last_slot = item.get("last_alerted_slot_date")
  if raw_last_slot is None:
    last_alert_slot = None
  elif isinstance(raw_last_slot, str) and raw_last_slot.strip():
    try:
      last_alert_slot = date.fromisoformat(raw_last_slot.strip()).isoformat()
    except ValueError as exc:
      raise ValueError(
          f"corrupted watch entry for {item_id!r}: invalid last_alerted_slot_date {raw_last_slot!r}"
      ) from exc
  else:
    raise ValueError(
        f"corrupted watch entry for {item_id!r}: invalid last_alerted_slot_date {raw_last_slot!r}"
    )

  if "snapshots" not in item:
    snaps: list[dict] = []
    item["snapshots"] = snaps
  else:
    raw_snaps = item["snapshots"]
    if not isinstance(raw_snaps, list):
      raise TypeError(f"corrupted watch entry for {item_id!r}: 'snapshots' must be a JSON array")
    snaps = raw_snaps
    for idx, snap in enumerate(snaps):
      if not isinstance(snap, dict):
        raise TypeError(f"corrupted watch entry for {item_id!r}: snapshots[{idx}] must be a JSON object")
      if "price" not in snap or snap["price"] is None:
        raise ValueError(f"corrupted watch entry for {item_id!r}: snapshots[{idx}] missing 'price'")
      parse_decimal(snap["price"], f"watch.{item_id}.snapshots[{idx}].price", allow_zero=True)

  prev_price = (
      q2(parse_decimal(snaps[-1]["price"], f"watch.{item_id}.snapshots[-1].price", allow_zero=True))
      if snaps
      else baseline
  )
  return baseline, hist_low_stored, last_alert_price, last_alert_slot, snaps, prev_price


def cmd_track_price(args: argparse.Namespace) -> int:
  watch_path = Path(args.watch_file)
  out_path = Path(args.output)
  if watch_path.resolve() == out_path.resolve():
    print("Error: --output must be a separate path from --watch-file to avoid overwriting watch history", file=sys.stderr)
    return 1
  if not args.output.strip() or (out_path.exists() and out_path.is_dir()):
    print(f"Error: invalid --output file path: {args.output!r}", file=sys.stderr)
    return 1

  try:
    price = q2(parse_decimal(args.price, "--price", allow_zero=True))
    min_drop_amt = q2(parse_decimal(args.min_drop_amount, "--min-drop-amount", allow_zero=True))
    min_drop_pct = q2(parse_decimal(args.min_drop_pct, "--min-drop-pct", allow_zero=True))
    target_price = (
        q2(parse_decimal(args.target_price, "--target-price", allow_zero=True))
        if args.target_price is not None
        else None
    )
    slot_date = date.fromisoformat(args.slot_date.strip()).isoformat() if args.slot_date else None
    if args.availability == "earlier_slot" and not slot_date:
      raise ValueError("--slot-date (YYYY-MM-DD) is required when --availability is 'earlier_slot'")
  except (ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  currency = args.currency.upper().strip()
  item_id = args.item_id.strip()
  if not item_id or not currency:
    print("Error: --item-id and --currency must be non-empty", file=sys.stderr)
    return 1

  if watch_path.exists():
    try:
      store = read_json(watch_path, "watch file")
      if not isinstance(store, dict) or not isinstance(store.get("items", {}), dict):
        raise TypeError("watch file must be a JSON object with an 'items' object")
    except (ValueError, TypeError) as exc:
      print(f"Error: {exc}", file=sys.stderr)
      return 1
  else:
    store = {"schema_version": "1.0", "platform": "cue-by-manus", "items": {}}

  items = store.setdefault("items", {})
  now = utc_now_iso()

  if item_id not in items:
    item = {
        "item_id": item_id,
        "currency": currency,
        "baseline_price": str(price),
        "historical_low": str(price),
        "last_alerted_price": None,
        "last_alerted_slot_date": None,
        "snapshots": [],
    }
    items[item_id] = item
    baseline = price
    hist_low_stored = price
    last_alert_price = None
    last_alert_slot = None
    prev_snaps: list[dict] = item["snapshots"]
    prev_price = baseline
  else:
    item = items[item_id]
    try:
      (
          baseline,
          hist_low_stored,
          last_alert_price,
          last_alert_slot,
          prev_snaps,
          prev_price,
      ) = validate_watch_item(item, item_id, currency)
    except (ValueError, TypeError) as exc:
      print(f"Error: {exc}", file=sys.stderr)
      return 1

  # If first seen while sold_out at price 0, seed baseline cleanly on first priced available sighting
  if (
      args.availability == "available"
      and price > 0
      and baseline == 0
      and prev_snaps
      and all(s.get("availability") == "sold_out" for s in prev_snaps)
  ):
    baseline = price
    hist_low_stored = price
    item["baseline_price"] = str(price)
    item["historical_low"] = str(price)

  if args.availability != "sold_out" or price > 0:
    hist_low = min(hist_low_stored, price) if hist_low_stored > 0 else price
    item["historical_low"] = str(q2(hist_low))
  else:
    item["historical_low"] = str(q2(hist_low_stored))

  drop_from_baseline = q2(baseline - price)
  drop_pct = q2((drop_from_baseline / baseline) * Decimal(100)) if baseline > 0 else Decimal("0.00")

  trigger_reasons = []
  if args.availability == "earlier_slot":
    if last_alert_slot is None:
      trigger_reasons.append(f"EARLIER_SLOT_AVAILABLE ({slot_date})")
    elif slot_date < last_alert_slot:
      trigger_reasons.append(f"EARLIER_SLOT_IMPROVED ({slot_date} < previous {last_alert_slot})")
  elif args.availability == "available":
    if last_alert_price is None:
      if target_price is not None and price <= target_price:
        trigger_reasons.append(f"TARGET_PRICE_HIT ({price} <= {target_price} {currency})")
      if min_drop_amt > 0 and drop_from_baseline >= min_drop_amt:
        trigger_reasons.append(f"DROP_AMOUNT_MET (-{drop_from_baseline} {currency} >= {min_drop_amt})")
      if min_drop_pct > 0 and drop_pct >= min_drop_pct:
        trigger_reasons.append(f"DROP_PCT_MET (-{drop_pct}% >= {min_drop_pct}%)")
    elif price < last_alert_price:
      # Require crossing target_price for the first time OR a meaningful further drop below last_alert_price
      further_drop = q2(last_alert_price - price)
      further_pct = q2((further_drop / last_alert_price) * Decimal(100)) if last_alert_price > 0 else Decimal("0.00")
      if target_price is not None and last_alert_price > target_price and price <= target_price:
        trigger_reasons.append(f"TARGET_PRICE_HIT ({price} <= {target_price} {currency})")
      if min_drop_amt > 0 and further_drop >= min_drop_amt:
        trigger_reasons.append(f"FURTHER_DROP_AMOUNT_MET (-{further_drop} {currency} below last alert {last_alert_price})")
      if min_drop_pct > 0 and further_pct >= min_drop_pct:
        trigger_reasons.append(f"FURTHER_DROP_PCT_MET (-{further_pct}% below last alert {last_alert_price})")
      if min_drop_amt == 0 and min_drop_pct == 0 and target_price is None:
        trigger_reasons.append(f"NEW_LOW_PRICE ({price} < previous alert {last_alert_price})")

  decision = "NOTIFY_USER" if trigger_reasons else "SILENT_SLEEP"
  if decision == "NOTIFY_USER":
    if args.availability == "earlier_slot":
      item["last_alerted_slot_date"] = slot_date
    else:
      item["last_alerted_price"] = str(price)

  prev_snaps.append({
      "timestamp": now,
      "price": str(price),
      "availability": args.availability,
      "slot_date": slot_date,
      "decision": decision,
  })

  write_json(watch_path, store)

  report = {
      "checked_at": now,
      "item_id": item_id,
      "currency": currency,
      "current_price": str(price),
      "previous_price": str(q2(prev_price)),
      "baseline_price": str(q2(baseline)),
      "historical_low": item["historical_low"],
      "drop_from_baseline": str(drop_from_baseline),
      "drop_pct": str(drop_pct),
      "availability": args.availability,
      "slot_date": slot_date,
      "decision": decision,
      "trigger_reasons": trigger_reasons,
  }
  write_json(out_path, report)
  print(f"{decision}: {item_id} @ {price} {currency} (delta -{drop_from_baseline}) -> {out_path}")
  return 0


def cmd_stage_checkout(args: argparse.Namespace) -> int:
  merchant = args.merchant.strip()
  item = args.item.strip()
  currency = args.currency.upper().strip()
  raw_category = args.category.strip()
  category = normalize_category(raw_category)
  raw_evidence = args.evidence_path.strip()
  if not merchant or not item or not currency or not category or not raw_evidence:
    print(
        "Error: --merchant, --item, --currency, --category, and --evidence-path must be non-empty",
        file=sys.stderr,
    )
    return 1

  out_path = Path(args.output)
  evidence_path = Path(raw_evidence)
  if evidence_path.resolve() == out_path.resolve():
    print("Error: --output must be a separate path from --evidence-path", file=sys.stderr)
    return 1

  try:
    total = q2(parse_decimal(args.total, "--total", allow_zero=False))
    auto_max = q2(parse_decimal(args.auto_approve_max, "--auto-approve-max", allow_zero=True))
    single_cap = q2(parse_decimal(args.hard_single_tx_cap, "--hard-single-tx-cap", allow_zero=True))
    daily_cap = q2(parse_decimal(args.hard_daily_cap, "--hard-daily-cap", allow_zero=True))
    spent_today = q2(parse_decimal(args.spent_today, "--spent-today", allow_zero=True))
    projected_daily = q2(spent_today + total)
    remaining_after = q2(max(Decimal(0), daily_cap - projected_daily))
  except (ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  block_reasons = []
  cap_exceeded = False
  missing_evidence = False
  if is_prohibited_category(category):
    status = "BLOCKED_PROHIBITED"
    tier = "Tier 4"
    block_reasons.append(f"Category {raw_category!r} (normalized: {category!r}) is permanently prohibited for Cue autonomous agents.")
  else:
    if total > single_cap:
      cap_exceeded = True
      block_reasons.append(f"Total {total} {currency} exceeds hard single-tx cap {single_cap} {currency}.")
    if projected_daily > daily_cap:
      cap_exceeded = True
      block_reasons.append(
          f"Daily spend {projected_daily} {currency} exceeds hard daily cap {daily_cap} {currency}."
      )
    if not evidence_path.exists() or not evidence_path.is_file() or evidence_path.stat().st_size == 0:
      missing_evidence = True
      block_reasons.append(f"Missing or empty checkout proof artifact: {evidence_path}")

    if cap_exceeded:
      status = "BLOCKED_CAP_EXCEEDED"
      tier = "Blocked"
    elif missing_evidence:
      status = "BLOCKED_MISSING_EVIDENCE"
      tier = "Blocked"
    elif total <= auto_max:
      status = "TIER_2_PREAUTHORIZED"
      tier = "Tier 2"
    else:
      status = "TIER_3_REQUIRES_EXPLICIT_APPROVAL"
      tier = "Tier 3"

  brief_md = "\n".join([
      "### Cue Wallet Decision Brief",
      f"- **Status**: `{status}` ({tier})",
      f"- **Merchant**: {merchant}",
      f"- **Item / Terms**: {item}",
      f"- **All-In Total**: **{total} {currency}**",
      f"- **Daily Budget After Purchase**: {remaining_after} {currency} remaining of {daily_cap} {currency}",
      f"- **Checkout Evidence**: `{evidence_path}`",
      "- **Action Needed**: "
      + (
          "BLOCKED — do not proceed."
          if block_reasons
          else (
              "Within pre-authorized micro-expense cap; notify user with receipt."
              if status == "TIER_2_PREAUTHORIZED"
              else "Reply **Approve** to authorize Cue Wallet payment, or **Cancel**."
          )
      ),
  ])

  payload = {
      "staged_at": utc_now_iso(),
      "status": status,
      "risk_tier": tier,
      "merchant": merchant,
      "item": item,
      "category": category,
      "total": str(total),
      "currency": currency,
      "spent_today": str(spent_today),
      "hard_single_tx_cap": str(single_cap),
      "hard_daily_cap": str(daily_cap),
      "auto_approve_max": str(auto_max),
      "evidence_path": str(evidence_path),
      "block_reasons": block_reasons,
      "decision_brief_markdown": brief_md,
  }
  write_json(out_path, payload)
  print(f"{status}: {merchant} {total} {currency} -> {out_path}")
  return 2 if block_reasons else 0


def build_parser() -> argparse.ArgumentParser:
  parser = argparse.ArgumentParser(description="Cue by Manus Wallet Deal Sniper CLI")
  sub = parser.add_subparsers(dest="command", required=True)

  p_cmp = sub.add_parser("compare", help="Compare offers by exact total landed cost and constraints")
  p_cmp.add_argument("--candidates-file", required=True)
  p_cmp.add_argument("--max-total", required=True)
  p_cmp.add_argument("--currency", required=True)
  p_cmp.add_argument("--require-free-cancel", action="store_true")
  p_cmp.add_argument("--required-tags", default="")
  p_cmp.add_argument("--min-layout-capacity", default="", help="Optional layout:count e.g. classroom:30")
  p_cmp.add_argument("--output", required=True)

  p_trk = sub.add_parser("track-price", help="Log price/slot snapshot and decide NOTIFY_USER vs SILENT_SLEEP")
  p_trk.add_argument("--watch-file", required=True)
  p_trk.add_argument("--item-id", required=True)
  p_trk.add_argument("--price", required=True)
  p_trk.add_argument("--currency", required=True)
  p_trk.add_argument("--availability", required=True, choices=("available", "sold_out", "earlier_slot"))
  p_trk.add_argument("--min-drop-amount", required=True)
  p_trk.add_argument("--min-drop-pct", required=True)
  p_trk.add_argument("--target-price", default=None)
  p_trk.add_argument("--slot-date", default=None, help="Optional YYYY-MM-DD for earlier appointment slots")
  p_trk.add_argument("--output", required=True)

  p_chk = sub.add_parser("stage-checkout", help="Audit Cue Wallet checkout against Tier 0-4 caps")
  p_chk.add_argument("--merchant", required=True)
  p_chk.add_argument("--item", required=True)
  p_chk.add_argument("--total", required=True)
  p_chk.add_argument("--currency", required=True)
  p_chk.add_argument("--category", required=True)
  p_chk.add_argument("--auto-approve-max", required=True)
  p_chk.add_argument("--hard-single-tx-cap", required=True)
  p_chk.add_argument("--hard-daily-cap", required=True)
  p_chk.add_argument("--spent-today", required=True)
  p_chk.add_argument("--evidence-path", required=True)
  p_chk.add_argument("--output", required=True)

  return parser


def main() -> int:
  parser = build_parser()
  args = parser.parse_args()
  dispatch = {
      "compare": cmd_compare,
      "track-price": cmd_track_price,
      "stage-checkout": cmd_stage_checkout,
  }
  try:
    return dispatch[args.command](args)
  except (OSError, ValueError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1


if __name__ == "__main__":
  sys.exit(main())
