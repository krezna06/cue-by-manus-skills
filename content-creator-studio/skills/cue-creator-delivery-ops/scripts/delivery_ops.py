#!/usr/bin/env python3
"""Cue by Manus Content Creator Delivery, Publish Approval & Dream Feedback CLI (Agent 4: Beacon).

Verifies Hop 3 Delivery Readiness Manifests and on-disk SHA-256 checksums,
enforces sponsor approvals, timezone-aware embargoes, and same-channel cooldown
windows; stages Tier 3 Human-in-the-Loop Publish Decision Briefs and approval-
gated client/sponsor delivery emails; maintains an append-only Delivery Ledger
with T+24h/T+7d Cue Routine check-in schedules; and converts real post-publish
analytics into Dream Memory session_insights.json for /cue-dream-group-orchestrator.
Pure Python 3 stdlib only.

Exit codes:
  0 - Success / staged awaiting user approval / logged
  1 - Invalid arguments, missing file, malformed JSON, header injection, or schema error
  2 - Delivery gate blocked (tampered manifest/asset, embargo breach, missing sponsor approval, cooldown collision)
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
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

EMAIL_RE = re.compile(r"^[^@\s\r\n]+@[^@\s\r\n]+\.[^@\s\r\n]+$")


def parse_iso_tz_required(raw, field_name: str) -> tuple[datetime, datetime]:
  """Strictly parse a timezone-aware ISO timestamp; returns (original_dt, utc_dt)."""
  if not isinstance(raw, str):
    raise TypeError(f"{field_name} must be an ISO timestamp string, got {raw!r}")
  cleaned = raw.strip()
  if not cleaned:
    raise ValueError(f"{field_name} must be a non-empty ISO timestamp string")
  if cleaned.endswith(("Z", "z")):
    cleaned = cleaned[:-1] + "+00:00"
  dt = datetime.fromisoformat(cleaned)
  if dt.tzinfo is None:
    raise ValueError(
        f"{field_name} ({raw!r}) must include an explicit timezone offset (e.g. 'Z' or '+07:00')"
    )
  return dt, dt.astimezone(timezone.utc)


def parse_now_iso(raw: str | None) -> datetime:
  if raw is None:
    return datetime.now(timezone.utc).replace(microsecond=0)
  _, utc_dt = parse_iso_tz_required(raw, "--now-iso")
  return utc_dt


def parse_nonneg_float(raw, field_name: str, high: float = 1e9) -> float:
  if isinstance(raw, bool) or raw is None:
    raise ValueError(f"{field_name} must be a finite number >= 0, got {raw!r}")
  try:
    val = float(raw)
  except (TypeError, ValueError) as exc:
    raise ValueError(f"{field_name} must be a finite number >= 0, got {raw!r}") from exc
  if not math.isfinite(val) or not (0.0 <= val <= high):
    raise ValueError(f"{field_name} must be finite and in [0, {high}], got {raw!r}")
  return val


def parse_nonneg_int(raw, field_name: str) -> int:
  if isinstance(raw, bool) or not isinstance(raw, int) or raw < 0:
    raise ValueError(f"{field_name} must be an integer >= 0, got {raw!r}")
  return raw


def check_no_header_newlines(val: str, field_name: str) -> str:
  if not isinstance(val, str) or not val.strip():
    raise ValueError(f"{field_name} must be non-empty")
  if "\r" in val or "\n" in val:
    raise ValueError(f"{field_name} must not contain CR/LF newline characters")
  return val.strip()


def validate_email(raw: str, field_name: str) -> str:
  cleaned = check_no_header_newlines(raw, field_name)
  if not EMAIL_RE.match(cleaned):
    raise ValueError(f"{field_name} is not a valid email address: {raw!r}")
  return cleaned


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


def verify_manifest_integrity(manifest: dict, verify_checksums: bool) -> list[str]:
  errors: list[str] = []
  if manifest.get("status") != "READY_FOR_DELIVERY":
    errors.append(f"MANIFEST_NOT_READY: status is {manifest.get('status')!r}, expected 'READY_FOR_DELIVERY'")
  if manifest.get("platform") != "cue-by-manus":
    errors.append(f"INVALID_MANIFEST_PLATFORM: got {manifest.get('platform')!r}")
  if not isinstance(manifest.get("sponsored"), bool):
    errors.append("INVALID_MANIFEST_SPONSORED_FLAG")
  if not isinstance(manifest.get("derivatives"), list) or len(manifest["derivatives"]) == 0:
    errors.append("INVALID_MANIFEST_DERIVATIVES")
  else:
    for idx, deriv in enumerate(manifest["derivatives"]):
      if not isinstance(deriv, dict):
        errors.append(f"INVALID_DERIVATIVE_ENTRY[{idx}]")
        continue
      aid = deriv.get("asset_id")
      plat = deriv.get("platform")
      if not isinstance(aid, str) or not aid.strip() or not isinstance(plat, str) or not plat.strip():
        errors.append(f"INVALID_DERIVATIVE_METADATA[{idx}]")
  if not isinstance(manifest.get("assets"), list):
    errors.append("INVALID_MANIFEST_ASSETS")

  provided_digest = manifest.get("manifest_digest")
  if not isinstance(provided_digest, str) or not provided_digest.strip():
    errors.append("MISSING_MANIFEST_DIGEST")
  else:
    core = {k: v for k, v in manifest.items() if k != "manifest_digest"}
    expected = compute_canonical_digest(core)
    if provided_digest != expected:
      errors.append("MANIFEST_DIGEST_MISMATCH: manifest was altered after Hop 3 build-manifest")

  if isinstance(manifest.get("assets"), list):
    for idx, asset in enumerate(manifest["assets"]):
      if not isinstance(asset, dict):
        errors.append(f"INVALID_ASSET_ENTRY[{idx}]")
        continue
      apath = asset.get("path")
      exp_sha = asset.get("sha256")
      exp_sz = asset.get("size_bytes")
      if (
          not isinstance(apath, str)
          or not apath.strip()
          or not isinstance(exp_sha, str)
          or not exp_sha.strip()
          or isinstance(exp_sz, bool)
          or not isinstance(exp_sz, int)
          or exp_sz < 0
      ):
        errors.append(f"INVALID_ASSET_METADATA[{idx}]")
        continue
      if not verify_checksums:
        continue
      p = Path(apath)
      if not p.exists() or not p.is_file():
        errors.append(f"ASSET_MISSING[{asset.get('asset_id', idx)}]: {apath}")
        continue
      try:
        actual_sha, actual_sz = sha256_file_streaming(p)
      except OSError as exc:
        errors.append(f"ASSET_UNREADABLE[{asset.get('asset_id', idx)}]: {apath} ({exc})")
        continue
      if actual_sz != exp_sz or actual_sha != exp_sha:
        errors.append(
            f"ASSET_TAMPERED_OR_MODIFIED[{asset.get('asset_id', idx)}]: {apath} checksum/size changed since QA"
        )
  return errors


def cmd_stage_release(args: argparse.Namespace) -> int:
  manifest_path = Path(args.manifest)
  sched_path = Path(args.schedule_file)
  out_path = Path(args.output)
  existing_path = Path(args.existing_schedule) if args.existing_schedule else None
  md_path = Path(args.markdown_output) if args.markdown_output else None

  checks = [("--manifest", manifest_path), ("--schedule-file", sched_path), ("--output", out_path)]
  if existing_path is not None:
    checks.append(("--existing-schedule", existing_path))
  if md_path is not None:
    checks.append(("--markdown-output", md_path))

  try:
    ensure_distinct_paths(checks)
    min_gap_hours = parse_nonneg_float(args.min_platform_gap_hours, "--min-platform-gap-hours", 8760.0)
    now_dt = parse_now_iso(args.now_iso)
    manifest = read_json(manifest_path, "delivery manifest")
    if not isinstance(manifest, dict):
      raise TypeError("delivery manifest must be a JSON object")
    schedule = read_json(sched_path, "release schedule")
    if not isinstance(schedule, list) or len(schedule) == 0:
      raise ValueError("release schedule must be a non-empty JSON array")
    existing = []
    if existing_path is not None:
      existing = read_json(existing_path, "existing schedule")
      if not isinstance(existing, list):
        raise TypeError("existing schedule must be a JSON array")
  except (FileNotFoundError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  block_errors = verify_manifest_integrity(manifest, verify_checksums=bool(args.verify_checksums))
  deriv_map: dict[str, dict] = {}
  for d in manifest.get("derivatives", []):
    if isinstance(d, dict) and isinstance(d.get("asset_id"), str):
      deriv_map[d["asset_id"].strip()] = d

  sponsored = manifest.get("sponsored") is True
  staged_items: list[dict] = []
  seen_sched_ids: set[str] = set()
  channel_events: dict[tuple[str, str], list[tuple[datetime, str, bool]]] = {}

  for idx, item in enumerate(schedule):
    if not isinstance(item, dict):
      print(f"Error: schedule[{idx}] must be a JSON object", file=sys.stderr)
      return 1
    aid = item.get("asset_id")
    plat = item.get("platform")
    acct = item.get("channel_account")
    if not isinstance(aid, str) or not aid.strip():
      print(f"Error: schedule[{idx}] missing non-empty string 'asset_id'", file=sys.stderr)
      return 1
    if not isinstance(plat, str) or not plat.strip():
      print(f"Error: schedule[{idx}] missing non-empty string 'platform'", file=sys.stderr)
      return 1
    if not isinstance(acct, str) or not acct.strip():
      print(f"Error: schedule[{idx}] missing non-empty string 'channel_account'", file=sys.stderr)
      return 1
    aid = aid.strip()
    plat = plat.strip()
    acct = acct.strip()
    if aid in seen_sched_ids:
      print(f"Error: duplicate asset_id {aid!r} in release schedule", file=sys.stderr)
      return 1
    seen_sched_ids.add(aid)

    try:
      orig_pub, utc_pub = parse_iso_tz_required(item.get("publish_at"), f"schedule[{idx}].publish_at")
    except (ValueError, TypeError) as exc:
      print(f"Error: {exc}", file=sys.stderr)
      return 1

    embargo_utc = None
    raw_emb = item.get("embargo_until")
    if raw_emb is not None and raw_emb != "":
      try:
        _, embargo_utc = parse_iso_tz_required(raw_emb, f"schedule[{idx}].embargo_until")
      except (ValueError, TypeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    sp_conf = item.get("sponsor_approval_confirmed")
    if sp_conf is not None and not isinstance(sp_conf, bool):
      print(f"Error: schedule[{idx}].sponsor_approval_confirmed must be a boolean", file=sys.stderr)
      return 1

    if aid not in deriv_map:
      block_errors.append(f"UNKNOWN_MANIFEST_ASSET[{aid}]: not listed in Hop 3 manifest derivatives")
    elif str(deriv_map[aid].get("platform", "")).strip() != plat:
      block_errors.append(
          f"PLATFORM_MISMATCH[{aid}]: schedule platform {plat!r} != manifest platform {deriv_map[aid].get('platform')!r}"
      )

    if utc_pub < now_dt:
      block_errors.append(f"PUBLISH_TIME_IN_PAST[{aid}]: {utc_pub.isoformat()} < now {now_dt.isoformat()}")

    if embargo_utc is not None and utc_pub < embargo_utc:
      block_errors.append(
          f"EMBARGO_VIOLATION[{aid}]: publish_at {utc_pub.isoformat()} precedes embargo_until {embargo_utc.isoformat()}"
      )

    if sponsored and sp_conf is not True:
      block_errors.append(
          f"MISSING_SPONSOR_APPROVAL[{aid}]: sponsored release requires sponsor_approval_confirmed=true"
      )

    key = (plat.lower(), acct.lower())
    channel_events.setdefault(key, []).append((utc_pub, aid, True))
    staged_items.append({
        "asset_id": aid,
        "platform": plat,
        "channel_account": acct,
        "publish_at_local": orig_pub.isoformat(),
        "publish_at_utc": utc_pub.isoformat(),
        "embargo_until_utc": embargo_utc.isoformat() if embargo_utc else None,
        "sponsor_approval_confirmed": sp_conf is True,
    })

  # Incorporate existing calendar schedule for cross-campaign cooldown collision checks
  for idx, ex in enumerate(existing):
    if not isinstance(ex, dict):
      print(f"Error: existing_schedule[{idx}] must be a JSON object", file=sys.stderr)
      return 1
    e_plat = ex.get("platform")
    e_acct = ex.get("channel_account")
    if not isinstance(e_plat, str) or not e_plat.strip() or not isinstance(e_acct, str) or not e_acct.strip():
      print(f"Error: existing_schedule[{idx}] missing non-empty platform/channel_account", file=sys.stderr)
      return 1
    try:
      _, e_utc = parse_iso_tz_required(ex.get("publish_at"), f"existing_schedule[{idx}].publish_at")
    except (ValueError, TypeError) as exc:
      print(f"Error: {exc}", file=sys.stderr)
      return 1
    e_label = str(ex.get("asset_id") or ex.get("title") or f"existing_{idx}").strip()
    channel_events.setdefault((e_plat.strip().lower(), e_acct.strip().lower()), []).append((e_utc, e_label, False))

  if min_gap_hours > 0.0:
    for (plat_l, acct_l), evs in sorted(channel_events.items()):
      evs.sort(key=lambda x: (x[0], x[1]))
      for i in range(len(evs) - 1):
        t1, id1, is_new1 = evs[i]
        t2, id2, is_new2 = evs[i + 1]
        if not (is_new1 or is_new2):
          continue
        gap_h = (t2 - t1).total_seconds() / 3600.0
        if gap_h < min_gap_hours:
          block_errors.append(
              f"PLATFORM_COOLDOWN_COLLISION[{plat_l}/{acct_l}]: {id1} and {id2} are {gap_h:.2f}h apart "
              f"< min_platform_gap_hours ({min_gap_hours}h)"
          )

  if block_errors:
    blocked = {
        "schema_version": "1.0",
        "platform": "cue-by-manus",
        "staged_at": now_dt.isoformat(),
        "status": "DELIVERY_BLOCKED",
        "pillar_id": manifest.get("pillar_id"),
        "error_count": len(block_errors),
        "errors": block_errors,
    }
    write_json(out_path, blocked)
    print(f"DELIVERY_BLOCKED: {len(block_errors)} blocking issue(s) -> {out_path}")
    return 2

  staged_items.sort(key=lambda x: (x["publish_at_utc"], x["asset_id"]))
  md_lines = [
      f"# Cue Publish Decision Brief — {manifest.get('pillar_title', manifest.get('pillar_id'))}",
      (
          f"_Status: **AWAITING_USER_PUBLISH_APPROVAL** | Pillar: `{manifest.get('pillar_id')}` | "
          f"Sponsored: `{sponsored}` | Checksums Verified: `{bool(args.verify_checksums)}`_"
      ),
      "",
      "## Proposed Release Schedule",
      "| Asset ID | Platform | Account | Scheduled Time (Local) | Scheduled Time (UTC) | Embargo Clear |",
      "|---|---|---|---|---|---|",
  ]
  for it in staged_items:
    emb_lbl = it["embargo_until_utc"] or "N/A"
    md_lines.append(
        f"| `{it['asset_id']}` | `{it['platform']}` | `{it['channel_account']}` | "
        f"`{it['publish_at_local']}` | `{it['publish_at_utc']}` | `{emb_lbl}` |"
    )
  md_lines.extend([
      "",
      "## Human-in-the-Loop Action Required",
      f"- **Manifest Digest**: `{manifest.get('manifest_digest', '')[:16]}...` ({len(manifest.get('assets', []))} verified file(s))",
      "- **Hard Stop**: Beacon will NOT publish or schedule externally until you reply **Approve**, **Modify**, or **Cancel**.",
      "",
  ])
  brief_md = "\n".join(md_lines)

  payload = {
      "schema_version": "1.0",
      "platform": "cue-by-manus",
      "agent_role": "beacon-delivery-ops",
      "staged_at": now_dt.isoformat(),
      "status": "AWAITING_USER_PUBLISH_APPROVAL",
      "pillar_id": manifest.get("pillar_id"),
      "pillar_title": manifest.get("pillar_title"),
      "sponsored": sponsored,
      "checksums_verified": bool(args.verify_checksums),
      "manifest_digest": manifest.get("manifest_digest"),
      "min_platform_gap_hours": min_gap_hours,
      "release_count": len(staged_items),
      "releases": staged_items,
      "decision_brief_markdown": brief_md,
  }
  write_json(out_path, payload)
  if md_path is not None:
    write_text_atomic(md_path, brief_md)
  print(f"AWAITING_USER_PUBLISH_APPROVAL: {len(staged_items)} release(s) staged -> {out_path}")
  return 0


def cmd_build_client_pack(args: argparse.Namespace) -> int:
  manifest_path = Path(args.manifest)
  out_path = Path(args.output)
  links_path = Path(args.review_links_file) if args.review_links_file else None
  checks = [("--manifest", manifest_path), ("--output", out_path)]
  if links_path is not None:
    checks.append(("--review-links-file", links_path))

  try:
    ensure_distinct_paths(checks)
    client_name = check_no_header_newlines(args.client_name, "--client-name")
    client_email = validate_email(args.client_email, "--client-email")
    agent_email = validate_email(args.agent_email, "--agent-email")
    campaign_name = check_no_header_newlines(args.campaign_name, "--campaign-name")
    invoice_ref = check_no_header_newlines(args.invoice_ref, "--invoice-ref") if args.invoice_ref else ""
    if args.revision_round < 1 or args.max_revisions < 1:
      raise ValueError("--revision-round and --max-revisions must be >= 1")
    deadline_local, deadline_utc = parse_iso_tz_required(args.approval_deadline, "--approval-deadline")
    now_dt = parse_now_iso(args.now_iso)
    manifest = read_json(manifest_path, "delivery manifest")
    if not isinstance(manifest, dict):
      raise TypeError("delivery manifest must be a JSON object")
    review_links: dict[str, str] = {}
    if links_path is not None:
      raw_links = read_json(links_path, "review links file")
      if not isinstance(raw_links, dict):
        raise TypeError("review links file must be a JSON object mapping asset_id -> https URL")
      for k, v in raw_links.items():
        if not isinstance(k, str) or not k.strip() or not is_valid_http_url(v):
          raise ValueError(f"invalid review link entry for {k!r}: {v!r}")
        review_links[k.strip()] = v.strip()
  except (FileNotFoundError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  integrity_errors = verify_manifest_integrity(manifest, verify_checksums=bool(args.verify_checksums))
  if integrity_errors:
    blocked = {
        "schema_version": "1.0",
        "platform": "cue-by-manus",
        "status": "CLIENT_PACK_BLOCKED",
        "errors": integrity_errors,
    }
    write_json(out_path, blocked)
    print(f"CLIENT_PACK_BLOCKED: {len(integrity_errors)} manifest error(s) -> {out_path}")
    return 2

  try:
    pillar_id_clean = check_no_header_newlines(str(manifest.get("pillar_id", "")), "manifest.pillar_id")
  except ValueError as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  over_revisions = args.revision_round > args.max_revisions
  subject = (
      f"[Review Required — Round {args.revision_round}/{args.max_revisions}] "
      f"{campaign_name} Deliverables ({pillar_id_clean})"
  )
  body_lines = [
      f"Hi {client_name},",
      "",
      f"Please find Revision Round {args.revision_round} of {args.max_revisions} for **{campaign_name}** ready for review.",
      "",
      "### Verified Deliverables",
  ]
  for d in manifest.get("derivatives", []):
    aid = d.get("asset_id", "")
    plat = d.get("platform", "")
    title = d.get("title", "")
    link_part = f" | Preview: {review_links[aid]}" if aid in review_links else ""
    title_part = f" — {title}" if title else ""
    body_lines.append(f"- `{aid}` ({plat}){title_part}{link_part}")

  assets = manifest.get("assets", [])
  if assets:
    body_lines.extend(["", "### File Integrity Checksums (SHA-256)"])
    for a in assets:
      fname = Path(a["path"]).name
      body_lines.append(f"- `{fname}` ({a['size_bytes']} bytes): `{a['sha256'][:16]}...`")

  if over_revisions:
    body_lines.extend([
        "",
        (
            f"**Scope Notice**: This is Revision Round {args.revision_round}, which exceeds the "
            f"{args.max_revisions} included round(s) in our agreement. Additional rounds may require a change order."
        ),
    ])

  if invoice_ref:
    body_lines.extend(["", f"- **Milestone / Invoice Reference**: `{invoice_ref}`"])

  body_lines.extend([
      "",
      (
          f"Please reply **APPROVE** (or send consolidated **REVISE** notes) by **{deadline_local.isoformat()}** "
          f"(UTC: `{deadline_utc.isoformat()}`) so we stay on track for launch."
      ),
      "",
      "Best regards,",
      f"Beacon Studio Delivery Ops ({agent_email})",
  ])

  draft = {
      "schema_version": "1.0",
      "platform": "cue-by-manus",
      "created_at": now_dt.isoformat(),
      "status": "DRAFT_REQUIRES_USER_APPROVAL",
      "scope_warning": over_revisions,
      "revision_round": args.revision_round,
      "max_revisions": args.max_revisions,
      "approval_deadline_utc": deadline_utc.isoformat(),
      "manifest_digest": manifest.get("manifest_digest"),
      "headers": {
          "from": agent_email,
          "to": client_email,
          "subject": subject,
      },
      "body": "\n".join(body_lines) + "\n",
  }
  write_json(out_path, draft)
  print(
      f"DRAFT_REQUIRES_USER_APPROVAL: client email draft (round {args.revision_round}/{args.max_revisions}) -> {out_path}"
  )
  return 0


def cmd_log_delivery(args: argparse.Namespace) -> int:
  ledger_path = Path(args.ledger)
  out_path = Path(args.output)
  try:
    ensure_distinct_paths([("--ledger", ledger_path), ("--output", out_path)])
    for name, val in (
        ("--delivery-id", args.delivery_id),
        ("--pillar-id", args.pillar_id),
        ("--asset-id", args.asset_id),
        ("--platform", args.platform),
    ):
      if not val.strip():
        raise ValueError(f"{name} must be non-empty")
    if not is_valid_http_url(args.published_url):
      raise ValueError(f"--published-url must be a valid http(s) URL, got {args.published_url!r}")
    pub_local, pub_utc = parse_iso_tz_required(args.published_at, "--published-at")
  except (ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  if ledger_path.exists():
    try:
      ledger = read_json(ledger_path, "delivery ledger")
      if not isinstance(ledger, dict) or not isinstance(ledger.get("deliveries"), list):
        raise TypeError("delivery ledger must be a JSON object with a 'deliveries' array")
      for idx, entry in enumerate(ledger["deliveries"]):
        if not isinstance(entry, dict):
          raise TypeError(f"delivery ledger deliveries[{idx}] must be a JSON object")
    except (FileNotFoundError, ValueError, TypeError) as exc:
      print(f"Error: {exc}", file=sys.stderr)
      return 1
  else:
    ledger = {
        "schema_version": "1.0",
        "platform": "cue-by-manus",
        "deliveries": [],
    }

  del_id = args.delivery_id.strip()
  for existing in ledger["deliveries"]:
    if existing.get("delivery_id") == del_id:
      receipt = {"action": "SKIPPED_DUPLICATE", "delivery_id": del_id, "record": existing}
      write_json(out_path, receipt)
      print(f"OK: Skipped duplicate delivery_id {del_id} -> {out_path}")
      return 0

  check_24h = (pub_utc + timedelta(hours=24)).isoformat()
  check_7d = (pub_utc + timedelta(days=7)).isoformat()
  record = {
      "delivery_id": del_id,
      "pillar_id": args.pillar_id.strip(),
      "asset_id": args.asset_id.strip(),
      "platform": args.platform.strip(),
      "published_url": args.published_url.strip(),
      "published_at_local": pub_local.isoformat(),
      "published_at_utc": pub_utc.isoformat(),
      "check_24h_at": check_24h,
      "check_7d_at": check_7d,
      "client_or_sponsor": (args.client_or_sponsor or "").strip(),
      "confirmation_ref": (args.confirmation_ref or "").strip(),
      "notes": (args.notes or "").strip(),
  }
  ledger["deliveries"].append(record)
  write_json(ledger_path, ledger)

  receipt = {
      "action": "LOGGED",
      "ledger_total": len(ledger["deliveries"]),
      "record": record,
  }
  write_json(out_path, receipt)
  print(f"OK: Logged delivery {del_id} (T+24h={check_24h}, T+7d={check_7d}) -> {out_path}")
  return 0


def cmd_postmortem_to_dream(args: argparse.Namespace) -> int:
  metrics_path = Path(args.metrics_file)
  out_path = Path(args.output)
  dream_out = Path(args.dream_insights_output)
  try:
    ensure_distinct_paths([
        ("--metrics-file", metrics_path),
        ("--output", out_path),
        ("--dream-insights-output", dream_out),
    ])
    now_dt = parse_now_iso(args.now_iso)
    doc = read_json(metrics_path, "metrics file")
    if not isinstance(doc, dict):
      raise TypeError("metrics file must be a JSON object")
    session_id = doc.get("session_id")
    window_label = doc.get("window_label")
    benchmarks = doc.get("benchmarks")
    items = doc.get("items")
    if not isinstance(session_id, str) or not session_id.strip():
      raise ValueError("metrics file missing non-empty string 'session_id'")
    if not isinstance(window_label, str) or not window_label.strip():
      raise ValueError("metrics file missing non-empty string 'window_label'")
    if not isinstance(benchmarks, dict):
      raise TypeError("metrics file missing 'benchmarks' JSON object")
    t_ctr = parse_nonneg_float(benchmarks.get("target_ctr_pct"), "benchmarks.target_ctr_pct", 100.0)
    t_ret = parse_nonneg_float(benchmarks.get("target_retention_pct"), "benchmarks.target_retention_pct", 100.0)
    t_eng = parse_nonneg_float(benchmarks.get("target_engagement_pct"), "benchmarks.target_engagement_pct", 100.0)
    if not isinstance(items, list) or len(items) == 0:
      raise ValueError("metrics file 'items' must be a non-empty JSON array")
  except (FileNotFoundError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  scored_items: list[dict] = []
  hook_stats: dict[str, list[float]] = {}
  pillar_stats: dict[str, list[float]] = {}
  platform_stats: dict[str, list[float]] = {}
  seen_del_ids: set[str] = set()

  for idx, raw in enumerate(items):
    if not isinstance(raw, dict):
      print(f"Error: items[{idx}] must be a JSON object", file=sys.stderr)
      return 1
    try:
      for req_s in ("delivery_id", "platform", "format", "topic_pillar", "hook_style"):
        sv = raw.get(req_s)
        if not isinstance(sv, str) or not sv.strip():
          raise ValueError(f"items[{idx}] missing non-empty string {req_s!r}")
      did = raw["delivery_id"].strip()
      if did in seen_del_ids:
        raise ValueError(f"duplicate delivery_id {did!r} in metrics items")
      seen_del_ids.add(did)

      impressions = parse_nonneg_int(raw.get("impressions"), f"items[{idx}].impressions")
      views = parse_nonneg_int(raw.get("clicks_or_views"), f"items[{idx}].clicks_or_views")
      engagements = parse_nonneg_int(raw.get("engagements"), f"items[{idx}].engagements")
      conversions = parse_nonneg_int(raw.get("conversions", 0), f"items[{idx}].conversions")
      raw_ret = raw.get("avg_retention_pct")
      retention = parse_nonneg_float(raw_ret, f"items[{idx}].avg_retention_pct", 100.0) if raw_ret is not None else None
    except (ValueError, TypeError) as exc:
      print(f"Error: {exc}", file=sys.stderr)
      return 1

    ctr_pct = round((views / float(impressions)) * 100.0, 2) if impressions > 0 else None
    eng_pct = round((engagements / float(views)) * 100.0, 2) if views > 0 else None
    conv_pct = round((conversions / float(views)) * 100.0, 2) if views > 0 else None

    ratios: list[float] = []
    if ctr_pct is not None and t_ctr > 0:
      ratios.append(ctr_pct / t_ctr)
    if retention is not None and t_ret > 0:
      ratios.append(retention / t_ret)
    if eng_pct is not None and t_eng > 0:
      ratios.append(eng_pct / t_eng)

    if not ratios:
      perf_index = 1.0
      verdict = "INSUFFICIENT_DATA"
    else:
      perf_index = round(sum(ratios) / len(ratios), 3)
      min_ratio = min(ratios)
      if perf_index >= 1.15 and min_ratio >= 0.75:
        verdict = "OUTPERFORMER"
      elif perf_index < 0.85 or min_ratio < 0.65:
        verdict = "UNDERPERFORMER"
      else:
        verdict = "ON_TARGET"

    hook_style = raw["hook_style"].strip().lower()
    topic_pillar = raw["topic_pillar"].strip().lower()
    plat = raw["platform"].strip().lower()
    if verdict != "INSUFFICIENT_DATA":
      hook_stats.setdefault(hook_style, []).append(perf_index)
      pillar_stats.setdefault(topic_pillar, []).append(perf_index)
      platform_stats.setdefault(plat, []).append(perf_index)

    scored_items.append({
        "delivery_id": did,
        "platform": plat,
        "format": raw["format"].strip().lower(),
        "topic_pillar": topic_pillar,
        "hook_style": hook_style,
        "impressions": impressions,
        "clicks_or_views": views,
        "engagements": engagements,
        "conversions": conversions,
        "ctr_pct": ctr_pct,
        "avg_retention_pct": retention,
        "engagement_rate_pct": eng_pct,
        "conversion_rate_pct": conv_pct,
        "performance_index": perf_index,
        "verdict": verdict,
    })

  def summarize_group(stats: dict[str, list[float]]) -> list[dict]:
    rows = []
    for k, vals in stats.items():
      rows.append({
          "name": k,
          "sample_count": len(vals),
          "avg_performance_index": round(sum(vals) / len(vals), 3),
      })
    rows.sort(key=lambda r: (-r["avg_performance_index"], -r["sample_count"], r["name"]))
    return rows

  hook_agg = summarize_group(hook_stats)
  pillar_agg = summarize_group(pillar_stats)
  platform_agg = summarize_group(platform_stats)

  # Generate Dream Memory insights strictly compatible with dream_swarm.py dream-consolidate
  extracted_insights: list[dict] = []
  win_lbl = window_label.strip()
  sid_clean = session_id.strip()

  if hook_agg:
    best_hook = hook_agg[0]
    if best_hook["avg_performance_index"] >= 1.10:
      conf = 0.88 if best_hook["sample_count"] >= 2 else 0.80
      extracted_insights.append({
          "category": "content_scripting",
          "key": "top_performing_hook_style",
          "value": best_hook["name"],
          "confidence": conf,
          "source_event": (
              f"{win_lbl} postmortem ({sid_clean}): '{best_hook['name']}' averaged "
              f"{best_hook['avg_performance_index']}x benchmark across {best_hook['sample_count']} release(s)"
          ),
      })
    worst_hook = hook_agg[-1]
    if worst_hook["avg_performance_index"] < 0.85:
      conf = 0.86 if worst_hook["sample_count"] >= 2 else 0.78
      extracted_insights.append({
          "category": "content_scripting",
          "key": "underperforming_hook_style_to_avoid",
          "value": worst_hook["name"],
          "confidence": conf,
          "source_event": (
              f"{win_lbl} postmortem ({sid_clean}): '{worst_hook['name']}' scored "
              f"{worst_hook['avg_performance_index']}x benchmark across {worst_hook['sample_count']} release(s)"
          ),
      })

  if pillar_agg:
    best_pillar = pillar_agg[0]
    if best_pillar["avg_performance_index"] >= 1.10:
      conf = 0.88 if best_pillar["sample_count"] >= 2 else 0.80
      extracted_insights.append({
          "category": "content_research",
          "key": "top_audience_topic_pillar",
          "value": best_pillar["name"],
          "confidence": conf,
          "source_event": (
              f"{win_lbl} postmortem ({sid_clean}): pillar '{best_pillar['name']}' averaged "
              f"{best_pillar['avg_performance_index']}x benchmark across {best_pillar['sample_count']} release(s)"
          ),
      })

  if platform_agg:
    best_plat = platform_agg[0]
    if best_plat["avg_performance_index"] >= 1.10:
      conf = 0.86 if best_plat["sample_count"] >= 2 else 0.78
      extracted_insights.append({
          "category": "content_distribution",
          "key": "highest_leverage_platform",
          "value": best_plat["name"],
          "confidence": conf,
          "source_event": (
              f"{win_lbl} postmortem ({sid_clean}): platform '{best_plat['name']}' averaged "
              f"{best_plat['avg_performance_index']}x benchmark"
          ),
      })

  outperformers = sum(1 for it in scored_items if it["verdict"] == "OUTPERFORMER")
  underperformers = sum(1 for it in scored_items if it["verdict"] == "UNDERPERFORMER")

  report = {
      "schema_version": "1.0",
      "platform": "cue-by-manus",
      "agent_role": "beacon-delivery-ops",
      "analyzed_at": now_dt.isoformat(),
      "session_id": sid_clean,
      "window_label": win_lbl,
      "benchmarks": {
          "target_ctr_pct": t_ctr,
          "target_retention_pct": t_ret,
          "target_engagement_pct": t_eng,
      },
      "summary": {
          "total_items": len(scored_items),
          "outperformers": outperformers,
          "underperformers": underperformers,
          "dream_insights_generated": len(extracted_insights),
      },
      "aggregates": {
          "by_hook_style": hook_agg,
          "by_topic_pillar": pillar_agg,
          "by_platform": platform_agg,
      },
      "items": scored_items,
  }
  write_json(out_path, report)

  dream_doc = {
      "session_id": sid_clean,
      "task_summary": (
          f"Content {win_lbl} postmortem across {len(scored_items)} release(s): "
          f"{outperformers} outperformer(s), {underperformers} underperformer(s)"
      ),
      "extracted_insights": extracted_insights,
  }
  write_json(dream_out, dream_doc)
  print(
      f"OK: Postmortem complete ({outperformers} outperformers, {len(extracted_insights)} Dream insights) "
      f"-> {out_path} & {dream_out}"
  )
  return 0


def build_parser() -> argparse.ArgumentParser:
  parser = argparse.ArgumentParser(description="Cue by Manus Content Creator Delivery & Growth Ops CLI (Beacon)")
  sub = parser.add_subparsers(dest="command", required=True)

  p_sr = sub.add_parser("stage-release", help="Verify manifest/checksums, embargoes, cooldowns & stage Decision Brief")
  p_sr.add_argument("--manifest", required=True)
  p_sr.add_argument("--schedule-file", required=True)
  p_sr.add_argument("--existing-schedule", default=None)
  p_sr.add_argument("--min-platform-gap-hours", type=float, required=True)
  p_sr.add_argument("--verify-checksums", action="store_true")
  p_sr.add_argument("--now-iso", default=None)
  p_sr.add_argument("--output", required=True)
  p_sr.add_argument("--markdown-output", default=None)

  p_cp = sub.add_parser("build-client-pack", help="Stage approval-gated client/sponsor delivery email draft")
  p_cp.add_argument("--manifest", required=True)
  p_cp.add_argument("--client-name", required=True)
  p_cp.add_argument("--client-email", required=True)
  p_cp.add_argument("--agent-email", required=True)
  p_cp.add_argument("--campaign-name", required=True)
  p_cp.add_argument("--revision-round", type=int, required=True)
  p_cp.add_argument("--max-revisions", type=int, required=True)
  p_cp.add_argument("--approval-deadline", required=True)
  p_cp.add_argument("--invoice-ref", default="")
  p_cp.add_argument("--review-links-file", default=None)
  p_cp.add_argument("--verify-checksums", action="store_true")
  p_cp.add_argument("--now-iso", default=None)
  p_cp.add_argument("--output", required=True)

  p_ld = sub.add_parser("log-delivery", help="Append live published URL to Delivery Ledger + T+24h/T+7d schedules")
  p_ld.add_argument("--ledger", required=True)
  p_ld.add_argument("--delivery-id", required=True)
  p_ld.add_argument("--pillar-id", required=True)
  p_ld.add_argument("--asset-id", required=True)
  p_ld.add_argument("--platform", required=True)
  p_ld.add_argument("--published-url", required=True)
  p_ld.add_argument("--published-at", required=True)
  p_ld.add_argument("--client-or-sponsor", default="")
  p_ld.add_argument("--confirmation-ref", default="")
  p_ld.add_argument("--notes", default="")
  p_ld.add_argument("--output", required=True)

  p_pd = sub.add_parser("postmortem-to-dream", help="Score post-publish analytics and emit Dream session_insights.json")
  p_pd.add_argument("--metrics-file", required=True)
  p_pd.add_argument("--now-iso", default=None)
  p_pd.add_argument("--output", required=True)
  p_pd.add_argument("--dream-insights-output", required=True)

  return parser


def main() -> int:
  parser = build_parser()
  args = parser.parse_args()
  dispatch = {
      "stage-release": cmd_stage_release,
      "build-client-pack": cmd_build_client_pack,
      "log-delivery": cmd_log_delivery,
      "postmortem-to-dream": cmd_postmortem_to_dream,
  }
  try:
    return dispatch[args.command](args)
  except (OSError, ValueError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1


if __name__ == "__main__":
  sys.exit(main())
