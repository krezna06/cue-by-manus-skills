---
name: cue-routine-calendar-autopilot
description: >-
  Cue by Manus proactive daily briefing compiler, timezone-aware calendar
  conflict & travel-buffer auditor, and deterministic disruption rescheduler.
  Use exclusively in Cue by Manus for scheduled morning/evening Routines,
  Calendar + Email conflict triggers, and concise WhatsApp/Apple Messages
  executive digests.
license: MIT
compatibility: >-
  Cue by Manus (cue.im / Manus 2.0 scheduled Routines + Calendar/Email
  connectors + WhatsApp/Apple Messages channel; Python 3 stdlib only).
metadata:
  target_platform: "Cue by Manus"
  version: "1.0.0"
  cue_primitives: "routines, calendar-connector, email-trigger, whatsapp-imessage"
---

# Cue Routine & Calendar Autopilot

## Overview

Turns **Cue by Manus's** scheduled Routines, Calendar/Email connectors, and WhatsApp/Apple Messages channel into a reliable chief-of-staff instead of a noisy alarm clock:
1. **Exact Timezone & Overlap Math**: Eliminates LLM calendar hallucinations by auditing overlaps across all active intervals (not just adjacent pairs), flagging cross-location travel-buffer squeezes, and checking quiet hours.
2. **Deterministic Reschedule Engine**: Computes conflict-free replacement slots (excluding the disrupted event itself) with buffer protection; when a day is completely packed, surfaces only `high`/`medium`-flexibility events that can be moved.
3. **Strict Mobile Briefing Compression**: Compiles calendar conflicts, urgent call/email/renewal alerts, and pending Cue approvals into a hard-capped `<250`-word mobile briefing readable in 30 seconds on WhatsApp or Apple Messages.

## Dependencies

- Consumes alert outputs cleanly from `/cue-inbox-subscription-defender`, `/cue-call-and-email-ops`, and `/cue-wallet-deal-sniper`.
- Pair with `/cue-credit-guard` to cap Routine execution steps.

## Quick Start

```bash
# 1. Audit today's calendar for conflicts, travel-buffer squeezes, and free blocks
python3 scripts/schedule_ops.py audit-day \
  --events-file /sandbox/workspace/today_events.json \
  --date 2026-12-01 \
  --tz-offset +07:00 \
  --min-buffer-mins 15 \
  --location-change-buffer-mins 35 \
  --day-start 08:30 \
  --day-end 18:30 \
  --output /sandbox/workspace/day_audit.json

# 2. Find conflict-free slots when a flight/meeting shifts
python3 scripts/schedule_ops.py propose-reschedule \
  --events-file /sandbox/workspace/today_events.json \
  --date 2026-12-01 \
  --tz-offset +07:00 \
  --duration-mins 45 \
  --buffer-mins 15 \
  --earliest 09:00 \
  --latest 18:00 \
  --max-options 3 \
  --exclude-event-id "evt_client_sync" \
  --output /sandbox/workspace/reschedule_options.json

# 3. Compile a crisp mobile-friendly morning briefing (<200 words)
python3 scripts/schedule_ops.py build-briefing \
  --audit-file /sandbox/workspace/day_audit.json \
  --alerts-file /sandbox/workspace/urgent_alerts.json \
  --max-words 200 \
  --output /sandbox/workspace/morning_briefing.md
```

## Workflow & Guardrails

### 1. Morning Executive Routine (Scheduled Cron)
1. Pull today's Calendar events via Cue's Calendar connector and serialize to `today_events.json` (`id`, `title`, `start`, `end`, `location`, `flexibility`).
2. Run `audit-day` using the user's local `--tz-offset` and Dream memory quiet-hour preferences (`--day-start`, `--day-end`).
3. Collect any high-priority alerts from `/cue-inbox-subscription-defender` or `/cue-call-and-email-ops` into `urgent_alerts.json`.
4. Run `build-briefing` with `--max-words 200` and deliver via Cue notification, WhatsApp, or Apple Messages.

### 2. Disruption Auto-Proposal (Event Trigger)
When an inbound email or forwarded Cue call announces a delayed flight, cancelled clinic visit, or moved meeting:
1. Run `propose-reschedule` with `--exclude-event-id` set to the disrupted meeting.
2. Present the top 2–3 verified conflict-free slots (or movable-meeting swap candidates if the day is full) in a single Decision Brief.
3. **Never** overwrite external attendee calendar invites or send reschedule emails without explicit user confirmation.

### 3. Quiet-Hours Respect
- Respect the user's Dream memory quiet window for non-emergency Routine notifications. Interrupt outside quiet hours ONLY for `URGENT_INTERRUPT` travel/safety/same-day cancellations.

## Utility Scripts

| Subcommand | Purpose | Output Written To `--output` |
|---|---|---|
| `audit-day` | Timezone-aware overlap check, location-change buffer audit, quiet hours, free blocks. | Day audit JSON |
| `propose-reschedule` | Deterministic conflict-free slot finder (or movable-event fallback when full). | Ranked slots JSON |
| `build-briefing` | Strictly word-capped mobile briefing merging calendar + urgent Cue alerts. | Mobile Markdown briefing |

## Progressive Disclosure

- Load `references/routine-triggers-cookbook.md` for ready-to-paste Cue Routine schedules and event-trigger prompts.

## Common Mistakes

1. **Passing the wrong `--tz-offset`**: `--tz-offset` is required (accepts `±HH:MM`, `Z`, or an IANA zone like `Asia/Jakarta` on Linux). Using UTC when the user is in `+07:00` or `-08:00` triggers false quiet-hour warnings and broken reschedule windows.
2. **Sending 600-word briefings to WhatsApp**: Always enforce `--max-words 200` (or `250` max) so the user actually reads every morning brief.
3. **Rescheduling without excluding the moved event**: Pass `--exclude-event-id` so the old meeting slot doesn't falsely block overlapping new times.
