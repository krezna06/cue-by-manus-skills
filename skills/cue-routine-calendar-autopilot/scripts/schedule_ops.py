#!/usr/bin/env python3
"""Cue by Manus Routine & Calendar Autopilot CLI.

Timezone-aware daily schedule auditor (all-pairs overlap check, cross-location
travel buffer detection, quiet hours, deep-work free blocks), deterministic
rescheduler, and strictly word-capped mobile briefing compiler.
Pure Python 3 stdlib only.

Exit codes:
  0 - Success
  1 - Invalid arguments, malformed JSON, or invalid timestamps
"""

import argparse
import contextlib
import json
import math
import os
import re
import sys
import tempfile
from datetime import date, datetime, time, timedelta, timezone, tzinfo
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

VIRTUAL_LOCATIONS = frozenset({
    "",
    "online",
    "remote",
    "zoom",
    "google meet",
    "meet",
    "teams",
    "microsoft teams",
    "phone",
    "call",
    "virtual",
    "webex",
})

DATE_ONLY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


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


def parse_tz_offset(raw: str) -> tzinfo:
  cleaned = raw.strip()
  upper = cleaned.upper()
  if upper in ("Z", "UTC"):
    return timezone.utc
  m = re.match(r"^([+-])(\d{2}):(\d{2})$", upper)
  if m:
    sign = 1 if m.group(1) == "+" else -1
    hours = int(m.group(2))
    mins = int(m.group(3))
    if hours > 14 or mins >= 60 or (hours == 14 and mins > 0):
      raise ValueError(f"--tz-offset out of valid UTC offset range: {raw!r}")
    return timezone(timedelta(hours=sign * hours, minutes=sign * mins))
  if "/" in cleaned:
    try:
      return ZoneInfo(cleaned)
    except ZoneInfoNotFoundError as exc:
      raise ValueError(
          f"IANA timezone {raw!r} not available in this OS tzdata; pass a numeric offset like +07:00 or -05:00"
      ) from exc
  raise ValueError(f"--tz-offset must be ±HH:MM (e.g. +07:00, -05:00), Z, or IANA zone (e.g. Asia/Jakarta), got {raw!r}")


def parse_hhmm(raw: str, field_name: str) -> time:
  m = re.match(r"^(\d{2}):(\d{2})$", raw.strip())
  if not m:
    raise ValueError(f"{field_name} must be HH:MM (24-hour), got {raw!r}")
  hh, mm = int(m.group(1)), int(m.group(2))
  if not (0 <= hh <= 23 and 0 <= mm <= 59):
    raise ValueError(f"{field_name} out of range: {raw!r}")
  return time(hh, mm)


def parse_iso_dt(raw: str, default_tz: tzinfo) -> datetime:
  """Parse an ISO timestamp into a monotonic UTC datetime for DST-safe math."""
  if not isinstance(raw, str) or not raw.strip():
    raise ValueError(f"Expected ISO timestamp string, got {raw!r}")
  cleaned = raw.strip()
  if cleaned.endswith(("Z", "z")):
    cleaned = cleaned[:-1] + "+00:00"
  dt = datetime.fromisoformat(cleaned)
  if dt.tzinfo is None:
    dt = dt.replace(tzinfo=default_tz)
  return dt.astimezone(timezone.utc)


def is_physical_location(loc: str) -> bool:
  norm = (loc or "").strip().lower()
  if norm in VIRTUAL_LOCATIONS:
    return False
  return not norm.startswith(("http://", "https://", "zoom.us", "meet.google"))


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


def format_time_range(
    start_dt: datetime,
    end_dt: datetime,
    target_day: date,
    tz: tzinfo,
    all_day: bool = False,
) -> str:
  if all_day:
    return "All day"
  start_local = start_dt.astimezone(tz)
  end_local = end_dt.astimezone(tz)
  start_day_delta = (start_local.date() - target_day).days
  end_day_delta = (end_local.date() - target_day).days
  prefix = f"({start_day_delta:+d}d) " if start_day_delta != 0 else ""
  suffix = f" ({end_day_delta:+d}d)" if end_day_delta != 0 else ""
  return f"{prefix}{fmt_hhmm(start_local)}-{fmt_hhmm(end_local)}{suffix}"


def load_day_events(
    events_path: Path,
    target_day: date,
    tz: tzinfo,
    exclude_id: str | None = None,
) -> tuple[list[dict], list[dict]]:
  raw = read_json(events_path, "events file")
  if not isinstance(raw, list):
    raise TypeError("events file must be a JSON array")

  day_start_dt = datetime.combine(target_day, time(0, 0), tzinfo=tz).astimezone(timezone.utc)
  day_end_dt = datetime.combine(target_day + timedelta(days=1), time(0, 0), tzinfo=tz).astimezone(timezone.utc)

  busy_events = []
  informational_events = []
  for idx, item in enumerate(raw):
    if not isinstance(item, dict):
      raise TypeError(f"Event at index {idx} must be a JSON object")
    eid = str(item.get("id") or f"evt_{idx}")
    if exclude_id and eid == exclude_id:
      continue
    status = str(item.get("status") or "confirmed").strip().lower()
    if status == "cancelled":
      continue

    title = str(item.get("title") or f"Untitled Event {idx}").strip()
    if "start" not in item or "end" not in item:
      raise ValueError(f"Event {eid!r} missing 'start' or 'end'")
    raw_start = item["start"]
    raw_end = item["end"]
    date_only = (
        isinstance(raw_start, str)
        and isinstance(raw_end, str)
        and bool(DATE_ONLY_RE.match(raw_start.strip()))
        and bool(DATE_ONLY_RE.match(raw_end.strip()))
    )
    all_day = parse_strict_bool(item.get("all_day"), f"event {eid!r}.all_day", default=date_only)
    transparent = parse_strict_bool(item.get("transparent"), f"event {eid!r}.transparent", default=False)
    show_as = str(item.get("show_as") or "busy").strip().lower()

    try:
      start_dt = parse_iso_dt(raw_start, tz)
      end_dt = parse_iso_dt(raw_end, tz)
    except ValueError as exc:
      raise ValueError(f"Event {eid!r} has invalid ISO timestamp: {exc}") from exc
    if end_dt <= start_dt:
      raise ValueError(
          f"Event {eid!r} end ({end_dt.astimezone(tz).isoformat()}) must be after start ({start_dt.astimezone(tz).isoformat()})"
      )

    # Keep only events intersecting target local day
    if end_dt <= day_start_dt or start_dt >= day_end_dt:
      continue

    entry = {
        "id": eid,
        "title": title,
        "start_dt": start_dt,
        "end_dt": end_dt,
        "location": str(item.get("location") or "").strip(),
        "flexibility": str(item.get("flexibility") or "low").strip().lower(),
        "all_day": all_day,
        "show_as": "free" if (transparent or show_as == "free") else show_as,
    }
    if transparent or show_as == "free":
      informational_events.append(entry)
    else:
      busy_events.append(entry)

  busy_events.sort(key=lambda e: (e["start_dt"], e["end_dt"], e["id"]))
  informational_events.sort(key=lambda e: (e["start_dt"], e["end_dt"], e["id"]))
  return busy_events, informational_events


def merge_intervals(intervals: list[tuple[datetime, datetime]]) -> list[tuple[datetime, datetime]]:
  if not intervals:
    return []
  ordered = sorted(intervals, key=lambda x: (x[0], x[1]))
  merged = [ordered[0]]
  for start, end in ordered[1:]:
    prev_start, prev_end = merged[-1]
    if start <= prev_end:
      merged[-1] = (prev_start, max(prev_end, end))
    else:
      merged.append((start, end))
  return merged


def fmt_hhmm(dt: datetime) -> str:
  return dt.strftime("%H:%M")


def cmd_audit_day(args: argparse.Namespace) -> int:
  events_path = Path(args.events_file)
  out_path = Path(args.output)
  if events_path.resolve() == out_path.resolve():
    print("Error: --output must be a separate path from --events-file", file=sys.stderr)
    return 1

  try:
    target_day = date.fromisoformat(args.date.strip())
    tz = parse_tz_offset(args.tz_offset)
    work_start_t = parse_hhmm(args.day_start, "--day-start")
    work_end_t = parse_hhmm(args.day_end, "--day-end")
    if args.min_buffer_mins < 0 or args.location_change_buffer_mins < 0:
      raise ValueError("Buffer minutes must be >= 0")
    work_start = datetime.combine(target_day, work_start_t, tzinfo=tz).astimezone(timezone.utc)
    work_end = datetime.combine(target_day, work_end_t, tzinfo=tz).astimezone(timezone.utc)
    if work_end <= work_start:
      raise ValueError("--day-end must be after --day-start")
    events, informational_events = load_day_events(events_path, target_day, tz)
  except (FileNotFoundError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  conflicts = []
  buffer_squeezes = []
  quiet_violations = []

  # All-pairs overlap check (handles nested/long overlapping events accurately)
  for i in range(len(events)):
    e1 = events[i]
    if not e1.get("all_day") and (e1["start_dt"] < work_start or e1["end_dt"] > work_end):
      quiet_violations.append({
          "event_id": e1["id"],
          "title": e1["title"],
          "start": e1["start_dt"].astimezone(tz).isoformat(),
          "end": e1["end_dt"].astimezone(tz).isoformat(),
          "time_range": format_time_range(e1["start_dt"], e1["end_dt"], target_day, tz, e1.get("all_day", False)),
          "window": f"{args.day_start}-{args.day_end}",
      })
    for j in range(i + 1, len(events)):
      e2 = events[j]
      if e2["start_dt"] < e1["end_dt"]:
        overlap_mins = int((min(e1["end_dt"], e2["end_dt"]) - e2["start_dt"]).total_seconds() // 60)
        conflicts.append({
            "type": "HARD_CONFLICT",
            "event_a": {
                "id": e1["id"],
                "title": e1["title"],
                "start": e1["start_dt"].astimezone(tz).isoformat(),
                "end": e1["end_dt"].astimezone(tz).isoformat(),
            },
            "event_b": {
                "id": e2["id"],
                "title": e2["title"],
                "start": e2["start_dt"].astimezone(tz).isoformat(),
                "end": e2["end_dt"].astimezone(tz).isoformat(),
            },
            "overlap_mins": overlap_mins,
        })
      else:
        break

  # Non-overlapping buffer check:
  # 1) Against most recently ended prior event (handles nested events)
  # 2) If next event is physical, ALSO against most recently ended prior physical event at a different location
  #    (prevents virtual-between-physical teleportation blind spot and same-end-time ties!)
  seen_squeeze_pairs: set[tuple[str, str]] = set()
  for i in range(1, len(events)):
    nxt = events[i]
    prior_ended = [e for e in events[:i] if e["end_dt"] <= nxt["start_dt"]]
    if not prior_ended:
      continue

    curr = max(prior_ended, key=lambda e: e["end_dt"])
    gap_mins = int((nxt["start_dt"] - curr["end_dt"]).total_seconds() // 60)
    loc_change = (
        is_physical_location(curr["location"])
        and is_physical_location(nxt["location"])
        and curr["location"].lower() != nxt["location"].lower()
    )
    req_buf = args.location_change_buffer_mins if loc_change else args.min_buffer_mins
    if gap_mins < req_buf:
      seen_squeeze_pairs.add((curr["id"], nxt["id"]))
      buffer_squeezes.append({
          "type": "LOCATION_BUFFER_SQUEEZE" if loc_change else "BUFFER_SQUEEZE",
          "from_event": curr["title"],
          "to_event": nxt["title"],
          "from_location": curr["location"] or "unspecified",
          "to_location": nxt["location"] or "unspecified",
          "gap_mins": gap_mins,
          "required_buffer_mins": req_buf,
      })

    if is_physical_location(nxt["location"]):
      prior_diff_phys = [
          e for e in prior_ended
          if is_physical_location(e["location"])
          and e["location"].lower() != nxt["location"].lower()
      ]
      if prior_diff_phys:
        last_phys = max(prior_diff_phys, key=lambda e: e["end_dt"])
        if (last_phys["id"], nxt["id"]) not in seen_squeeze_pairs:
          phys_gap = int((nxt["start_dt"] - last_phys["end_dt"]).total_seconds() // 60)
          if phys_gap < args.location_change_buffer_mins:
            seen_squeeze_pairs.add((last_phys["id"], nxt["id"]))
            buffer_squeezes.append({
                "type": "LOCATION_BUFFER_SQUEEZE",
                "from_event": last_phys["title"],
                "to_event": nxt["title"],
                "from_location": last_phys["location"],
                "to_location": nxt["location"],
                "gap_mins": phys_gap,
                "required_buffer_mins": args.location_change_buffer_mins,
            })

  # Free blocks inside [work_start, work_end]
  clamped_busy = []
  for e in events:
    s = max(e["start_dt"], work_start)
    en = min(e["end_dt"], work_end)
    if en > s:
      clamped_busy.append((s, en))
  merged_busy = merge_intervals(clamped_busy)

  free_blocks = []
  cursor = work_start
  for b_start, b_end in merged_busy:
    if b_start > cursor:
      dur = int((b_start - cursor).total_seconds() // 60)
      if dur > 0:
        c_local = cursor.astimezone(tz)
        b_local = b_start.astimezone(tz)
        free_blocks.append({
            "start": c_local.isoformat(),
            "end": b_local.isoformat(),
            "label": f"{fmt_hhmm(c_local)}-{fmt_hhmm(b_local)}",
            "duration_mins": dur,
        })
    cursor = max(cursor, b_end)
  if work_end > cursor:
    dur = int((work_end - cursor).total_seconds() // 60)
    if dur > 0:
      c_local = cursor.astimezone(tz)
      w_local = work_end.astimezone(tz)
      free_blocks.append({
          "start": c_local.isoformat(),
          "end": w_local.isoformat(),
          "label": f"{fmt_hhmm(c_local)}-{fmt_hhmm(w_local)}",
          "duration_mins": dur,
      })

  serialized_events = [
      {
          "id": e["id"],
          "title": e["title"],
          "start": e["start_dt"].astimezone(tz).isoformat(),
          "end": e["end_dt"].astimezone(tz).isoformat(),
          "time_range": format_time_range(e["start_dt"], e["end_dt"], target_day, tz, e.get("all_day", False)),
          "location": e["location"],
          "flexibility": e["flexibility"],
          "all_day": e.get("all_day", False),
      }
      for e in events
  ]
  serialized_info = [
      {
          "id": e["id"],
          "title": e["title"],
          "start": e["start_dt"].astimezone(tz).isoformat(),
          "end": e["end_dt"].astimezone(tz).isoformat(),
          "time_range": format_time_range(e["start_dt"], e["end_dt"], target_day, tz, e.get("all_day", False)),
          "show_as": e["show_as"],
      }
      for e in informational_events
  ]

  report = {
      "date": target_day.isoformat(),
      "tz_offset": args.tz_offset,
      "work_window": f"{args.day_start}-{args.day_end}",
      "event_count": len(events),
      "informational_event_count": len(informational_events),
      "conflict_count": len(conflicts),
      "buffer_squeeze_count": len(buffer_squeezes),
      "quiet_violation_count": len(quiet_violations),
      "conflicts": conflicts,
      "buffer_squeezes": buffer_squeezes,
      "quiet_violations": quiet_violations,
      "free_blocks": free_blocks,
      "events": serialized_events,
      "informational_events": serialized_info,
  }
  write_json(out_path, report)
  print(
      f"OK: Audited {len(events)} events ({len(conflicts)} conflicts, {len(buffer_squeezes)} squeezes, "
      f"{len(free_blocks)} free blocks) -> {out_path}"
  )
  return 0


def cmd_propose_reschedule(args: argparse.Namespace) -> int:
  events_path = Path(args.events_file)
  out_path = Path(args.output)
  if events_path.resolve() == out_path.resolve():
    print("Error: --output must be a separate path from --events-file", file=sys.stderr)
    return 1

  try:
    target_day = date.fromisoformat(args.date.strip())
    tz = parse_tz_offset(args.tz_offset)
    earliest_t = parse_hhmm(args.earliest, "--earliest")
    latest_t = parse_hhmm(args.latest, "--latest")
    if args.duration_mins < 1:
      raise ValueError("--duration-mins must be >= 1")
    if args.buffer_mins < 0:
      raise ValueError("--buffer-mins must be >= 0")
    if args.max_options < 1:
      raise ValueError("--max-options must be >= 1")
    win_start = datetime.combine(target_day, earliest_t, tzinfo=tz).astimezone(timezone.utc)
    win_end = datetime.combine(target_day, latest_t, tzinfo=tz).astimezone(timezone.utc)
    if win_end <= win_start:
      raise ValueError("--latest must be after --earliest")
    events, _ = load_day_events(events_path, target_day, tz, exclude_id=args.exclude_event_id or None)
  except (FileNotFoundError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  buf_delta = timedelta(minutes=args.buffer_mins)
  dur_delta = timedelta(minutes=args.duration_mins)

  blocked = []
  for e in events:
    b_start = max(win_start, e["start_dt"] - buf_delta)
    b_end = min(win_end, e["end_dt"] + buf_delta)
    if b_end > b_start:
      blocked.append((b_start, b_end))
  merged_blocked = merge_intervals(blocked)

  gaps = []
  cursor = win_start
  for b_start, b_end in merged_blocked:
    if b_start > cursor:
      gaps.append((cursor, b_start))
    cursor = max(cursor, b_end)
  if win_end > cursor:
    gaps.append((cursor, win_end))

  primary_candidates = []
  secondary_candidates = []
  for g_start, g_end in gaps:
    gap_mins = int((g_end - g_start).total_seconds() // 60)
    if gap_mins < args.duration_mins:
      continue
    # Primary slot at start of gap (preserves contiguous remaining focus time)
    slot_end = g_start + dur_delta
    leftover_mins = gap_mins - args.duration_mins
    gs_local = g_start.astimezone(tz)
    se_local = slot_end.astimezone(tz)
    primary_candidates.append({
        "_start_utc": g_start,
        "start": gs_local.isoformat(),
        "end": se_local.isoformat(),
        "label": f"{fmt_hhmm(gs_local)}-{fmt_hhmm(se_local)}",
        "gap_total_mins": gap_mins,
        "remaining_focus_block_mins": leftover_mins,
        "fit_score": 100 if leftover_mins <= 30 else 80,
    })
    # Secondary non-overlapping alternatives inside large gaps (end-aligned + mid steps)
    step = dur_delta + buf_delta if args.buffer_mins > 0 else dur_delta
    next_start = g_start + step
    while next_start + dur_delta <= g_end and len(secondary_candidates) < args.max_options * 2:
      next_end = next_start + dur_delta
      ns_local = next_start.astimezone(tz)
      ne_local = next_end.astimezone(tz)
      secondary_candidates.append({
          "_start_utc": next_start,
          "start": ns_local.isoformat(),
          "end": ne_local.isoformat(),
          "label": f"{fmt_hhmm(ns_local)}-{fmt_hhmm(ne_local)}",
          "gap_total_mins": gap_mins,
          "remaining_focus_block_mins": max(0, gap_mins - args.duration_mins),
          "fit_score": 70,
      })
      next_start = next_start + step

  # Prefer snug distinct gaps first (don't shatter big focus blocks), then earliest UTC instant
  primary_candidates.sort(key=lambda c: (-c["fit_score"], c["gap_total_mins"], c["_start_utc"]))
  secondary_candidates.sort(key=lambda c: (c["_start_utc"],))
  chosen = primary_candidates[: args.max_options]
  if len(chosen) < args.max_options:
    seen_starts = {c["_start_utc"] for c in chosen}
    for cand in secondary_candidates:
      if cand["_start_utc"] not in seen_starts:
        chosen.append(cand)
        seen_starts.add(cand["_start_utc"])
      if len(chosen) >= args.max_options:
        break
  top_options = [{k: v for k, v in c.items() if k != "_start_utc"} for c in chosen]

  movable = []
  if not top_options:
    for e in events:
      if e["flexibility"] in ("high", "medium") and e["end_dt"] > win_start and e["start_dt"] < win_end:
        movable.append({
            "id": e["id"],
            "title": e["title"],
            "time_range": format_time_range(e["start_dt"], e["end_dt"], target_day, tz, e.get("all_day", False)),
            "flexibility": e["flexibility"],
        })
    movable.sort(key=lambda m: (0 if m["flexibility"] == "high" else 1, m["time_range"]))

  result = {
      "date": target_day.isoformat(),
      "tz_offset": args.tz_offset,
      "requested_duration_mins": args.duration_mins,
      "buffer_mins": args.buffer_mins,
      "window": f"{args.earliest}-{args.latest}",
      "excluded_event_id": args.exclude_event_id or None,
      "status": "SLOTS_FOUND" if top_options else "NO_SLOT_FOUND",
      "options": top_options,
      "movable_candidates_if_full": movable,
  }
  write_json(out_path, result)
  print(f"{result['status']}: {len(top_options)} candidate slots -> {out_path}")
  return 0


def clamp_words(text: str, max_words: int) -> str:
  words = text.split()
  if len(words) <= max_words:
    return text
  return " ".join(words[: max_words - 1]) + "..."


def is_valid_nonneg_number(val) -> bool:
  return not isinstance(val, bool) and isinstance(val, (int, float)) and math.isfinite(val) and val >= 0


def validate_audit_report(audit: dict) -> tuple[list[dict], list[dict], list[dict], list[dict]]:
  if "date" in audit and audit["date"] is not None and not isinstance(audit["date"], str):
    raise ValueError("audit file 'date' must be a string")

  for list_key in ("conflicts", "buffer_squeezes", "events", "free_blocks"):
    if list_key in audit and not isinstance(audit[list_key], list):
      raise ValueError(f"audit file {list_key!r} must be a JSON array")

  conflicts = audit.get("conflicts", [])
  for idx, c in enumerate(conflicts):
    if not isinstance(c, dict):
      raise TypeError(f"audit conflicts[{idx}] must be a JSON object")
    if not is_valid_nonneg_number(c.get("overlap_mins")):
      raise ValueError(f"audit conflicts[{idx}] missing valid numeric 'overlap_mins'")
    for side in ("event_a", "event_b"):
      ev = c.get(side)
      if not isinstance(ev, dict) or not isinstance(ev.get("title"), str) or not ev["title"].strip():
        raise ValueError(f"audit conflicts[{idx}].{side} must be an object with non-empty 'title'")

  squeezes = audit.get("buffer_squeezes", [])
  for idx, s in enumerate(squeezes):
    if not isinstance(s, dict):
      raise TypeError(f"audit buffer_squeezes[{idx}] must be a JSON object")
    if not is_valid_nonneg_number(s.get("gap_mins")):
      raise ValueError(f"audit buffer_squeezes[{idx}] missing valid numeric 'gap_mins'")
    for field in ("from_event", "to_event"):
      if not isinstance(s.get(field), str) or not s[field].strip():
        raise ValueError(f"audit buffer_squeezes[{idx}] missing non-empty string {field!r}")

  events = audit.get("events", [])
  for idx, e in enumerate(events):
    if not isinstance(e, dict):
      raise TypeError(f"audit events[{idx}] must be a JSON object")
    for field in ("time_range", "title"):
      if not isinstance(e.get(field), str) or not e[field].strip():
        raise ValueError(f"audit events[{idx}] missing non-empty string {field!r}")
    if "location" in e and e["location"] is not None and not isinstance(e["location"], str):
      raise ValueError(f"audit events[{idx}].location must be a string")

  free_blocks = audit.get("free_blocks", [])
  for idx, b in enumerate(free_blocks):
    if not isinstance(b, dict):
      raise TypeError(f"audit free_blocks[{idx}] must be a JSON object")
    if not is_valid_nonneg_number(b.get("duration_mins")):
      raise ValueError(f"audit free_blocks[{idx}] missing valid numeric 'duration_mins'")
    if not isinstance(b.get("label"), str) or not b["label"].strip():
      raise ValueError(f"audit free_blocks[{idx}] missing non-empty string 'label'")

  return conflicts, squeezes, events, free_blocks


def cmd_build_briefing(args: argparse.Namespace) -> int:
  audit_path = Path(args.audit_file)
  out_path = Path(args.output)
  if audit_path.resolve() == out_path.resolve():
    print("Error: --output must be a separate path from --audit-file", file=sys.stderr)
    return 1
  if args.alerts_file and Path(args.alerts_file).resolve() == out_path.resolve():
    print("Error: --output must be a separate path from --alerts-file", file=sys.stderr)
    return 1

  if args.max_words < 20:
    print("Error: --max-words must be >= 20", file=sys.stderr)
    return 1

  try:
    audit = read_json(audit_path, "audit file")
    if not isinstance(audit, dict):
      raise TypeError("audit file must be a JSON object")
    conflicts, squeezes, events, free_blocks = validate_audit_report(audit)
  except (FileNotFoundError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  urgent_items = []
  if args.alerts_file:
    try:
      alerts_raw = read_json(Path(args.alerts_file), "alerts file")
      if isinstance(alerts_raw, list):
        urgent_items = [
            str(x) if not isinstance(x, dict) else str(x.get("summary") or x.get("merchant") or x)
            for x in alerts_raw
        ]
      elif isinstance(alerts_raw, dict):
        if "alerts" in alerts_raw:
          if not isinstance(alerts_raw["alerts"], list):
            raise TypeError("alerts file 'alerts' must be a JSON array")
          for a in alerts_raw["alerts"]:
            if isinstance(a, dict):
              amt_parts = [str(a[k]).strip() for k in ("amount", "currency") if a.get(k) not in (None, "") and str(a[k]).strip()]
              amt_suffix = f" ({' '.join(amt_parts)})" if amt_parts else ""
              urgent_items.append(
                  f"{a.get('alert_type', 'ALERT')}: {a.get('merchant', a.get('title', 'Item'))}{amt_suffix}".strip()
              )
            else:
              urgent_items.append(str(a))
        elif "interactions" in alerts_raw:
          if not isinstance(alerts_raw["interactions"], list):
            raise TypeError("alerts file 'interactions' must be a JSON array")
          for idx, ix in enumerate(alerts_raw["interactions"]):
            if not isinstance(ix, dict):
              raise TypeError(f"alerts file interactions[{idx}] must be a JSON object")
            if parse_strict_bool(ix.get("needs_approval", False), f"interactions[{idx}].needs_approval", default=False):
              urgent_items.append(
                  f"APPROVAL: {ix.get('counterparty', 'Vendor')} [{ix.get('channel', 'comms')}] — {ix.get('summary', '')}".strip()
              )
        elif "logged" in alerts_raw:
          if not isinstance(alerts_raw["logged"], dict):
            raise TypeError("alerts file 'logged' must be a JSON object")
          if parse_strict_bool(alerts_raw["logged"].get("needs_approval", False), "logged.needs_approval", default=False):
            ix = alerts_raw["logged"]
            urgent_items.append(
                f"APPROVAL: {ix.get('counterparty', 'Vendor')} [{ix.get('channel', 'comms')}] — {ix.get('summary', '')}".strip()
            )
        elif alerts_raw.get("mobile_push_summary"):
          urgent_items.append(str(alerts_raw["mobile_push_summary"]))
        elif alerts_raw.get("decision") == "NOTIFY_USER":
          urgent_items.append(
              f"DEAL_ALERT: {alerts_raw.get('item_id')} @ {alerts_raw.get('current_price')} {alerts_raw.get('currency', '')}".strip()
          )
      else:
        raise TypeError("alerts file must be a JSON object or array")
    except (FileNotFoundError, ValueError, TypeError) as exc:
      print(f"Error: {exc}", file=sys.stderr)
      return 1

  audit_date = (audit.get("date") or "").strip() or "Today"
  lines = [f"**Cue Daily Brief — {audit_date}**"]

  # 1. Conflicts & squeezes
  if conflicts or squeezes:
    lines.append("**Schedule Risks:**")
    for c in conflicts[:3]:
      lines.append(
          f"- Conflict ({c['overlap_mins']}m): {c['event_a']['title']} overlaps {c['event_b']['title']}"
      )
    for s in squeezes[:2]:
      lines.append(
          f"- Tight buffer ({s['gap_mins']}m): {s['from_event']} -> {s['to_event']}"
      )
  else:
    lines.append("**Schedule Risks:** None — calendar is clean.")

  # 2. Urgent alerts / approvals
  if urgent_items:
    lines.append("**Needs Attention:**")
    for item in urgent_items[:4]:
      lines.append(f"- {item}")

  # 3. Timeline & best focus block
  lines.append(f"**Today ({len(events)} events):**")
  for e in events[:6]:
    loc = f" @ {e['location']}" if e.get("location") else ""
    lines.append(f"- {e['time_range']} {e['title']}{loc}")
  if len(events) > 6:
    lines.append(f"- (+{len(events) - 6} more)")

  if free_blocks:
    best_block = max(free_blocks, key=lambda b: b["duration_mins"])
    lines.append(f"**Best Focus Block:** {best_block['label']} ({best_block['duration_mins']}m)")

  full_text = "\n".join(lines)
  # Enforce strict word ceiling while preserving line breaks cleanly
  words = full_text.split()
  if len(words) > args.max_words:
    kept_lines = []
    used = 0
    for line in lines:
      lw = line.split()
      if used + len(lw) <= args.max_words - 2:
        kept_lines.append(line)
        used += len(lw)
      else:
        rem = max(0, args.max_words - used - 1)
        if rem >= 3 and not (line.startswith("**") and line.endswith(":**")):
          kept_lines.append(" ".join(lw[:rem]) + "...")
        break
    # Strip any trailing dangling section header (e.g., "**Needs Attention:**" with no bullet underneath)
    while len(kept_lines) > 1 and kept_lines[-1].startswith("**") and kept_lines[-1].endswith(":**"):
      kept_lines.pop()
    final_text = "\n".join(kept_lines)
  else:
    final_text = full_text

  if len(final_text.split()) > args.max_words:
    final_text = clamp_words(final_text, args.max_words)

  write_text_atomic(out_path, final_text + "\n")
  word_count = len(final_text.split())
  print(f"OK: Briefing ({word_count}/{args.max_words} words) written to {out_path}")
  return 0


def build_parser() -> argparse.ArgumentParser:
  parser = argparse.ArgumentParser(description="Cue by Manus Routine & Calendar Autopilot CLI")
  sub = parser.add_subparsers(dest="command", required=True)

  p_aud = sub.add_parser("audit-day", help="Audit calendar day for conflicts, buffer squeezes, and free blocks")
  p_aud.add_argument("--events-file", required=True)
  p_aud.add_argument("--date", required=True, help="YYYY-MM-DD")
  p_aud.add_argument("--tz-offset", required=True, help="Local UTC offset (e.g. +07:00, -05:00, Z) or IANA zone (e.g. Asia/Jakarta)")
  p_aud.add_argument("--min-buffer-mins", type=int, required=True)
  p_aud.add_argument("--location-change-buffer-mins", type=int, default=30)
  p_aud.add_argument("--day-start", required=True, help="HH:MM quiet-hour end")
  p_aud.add_argument("--day-end", required=True, help="HH:MM quiet-hour start")
  p_aud.add_argument("--output", required=True)

  p_res = sub.add_parser("propose-reschedule", help="Find conflict-free replacement slots deterministically")
  p_res.add_argument("--events-file", required=True)
  p_res.add_argument("--date", required=True, help="YYYY-MM-DD")
  p_res.add_argument("--tz-offset", required=True, help="Local UTC offset (e.g. +07:00, -05:00, Z) or IANA zone")
  p_res.add_argument("--duration-mins", type=int, required=True)
  p_res.add_argument("--buffer-mins", type=int, required=True)
  p_res.add_argument("--earliest", required=True, help="HH:MM")
  p_res.add_argument("--latest", required=True, help="HH:MM")
  p_res.add_argument("--max-options", type=int, required=True)
  p_res.add_argument("--exclude-event-id", default="")
  p_res.add_argument("--output", required=True)

  p_brf = sub.add_parser("build-briefing", help="Build strictly word-capped mobile briefing")
  p_brf.add_argument("--audit-file", required=True)
  p_brf.add_argument("--alerts-file", default=None)
  p_brf.add_argument("--max-words", type=int, required=True)
  p_brf.add_argument("--output", required=True)

  return parser


def main() -> int:
  parser = build_parser()
  args = parser.parse_args()
  dispatch = {
      "audit-day": cmd_audit_day,
      "propose-reschedule": cmd_propose_reschedule,
      "build-briefing": cmd_build_briefing,
  }
  try:
    return dispatch[args.command](args)
  except (OSError, ValueError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1


if __name__ == "__main__":
  sys.exit(main())
