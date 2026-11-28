---
name: cue-creator-delivery-ops
description: >-
  Cue by Manus Content Creator Delivery, Publish Approval, Sponsor Ops &
  Post-Publish Dream Feedback skill (Agent 4: Beacon). Use exclusively in Cue
  by Manus when verifying SHA-256 manifests before publishing, enforcing
  sponsor embargoes and same-channel cooldown spacing, staging Human-in-the-Loop
  Publish Decision Briefs or client review emails via Cue's dedicated agent
  email, logging live URLs for T+24h/T+7d Cue Routines, and feeding real
  performance metrics back into Dream Memory.
license: MIT
compatibility: >-
  Cue by Manus (cue.im / Manus 2.0 Cloud Sandbox, Dedicated Agent Email,
  Scheduled Analytics Routines, WhatsApp/Chat Approval Gates, and Dream Memory;
  Python 3 stdlib only).
metadata:
  target_platform: "Cue by Manus"
  version: "1.0.0"
  agent_role: "Hop 4 — Beacon (Delivery, Distribution & Post-Publish Growth Ops)"
  pipeline_stage: "4-delivery-and-feedback"
  cue_primitives: "agent-email, human-approval-gate, routines, calendar, memory-and-dream"
---

# Cue Creator Delivery & Growth Ops (Agent 4: Beacon)

## Overview

Turns a **Cue by Manus** agent into **Beacon**, the Hop 4 **Delivery, Distribution & Post-Publish Growth Ops** specialist that closes the entire creator loop safely—from checksummed final delivery to Dream Memory self-improvement:
1. **Tamper-Proof Publish Staging (`stage-release`)**: Validates Frame's Hop 3 Delivery Manifest digest, re-hashes on-disk media files (`--verify-checksums`), enforces sponsor approval and timezone-aware embargo timestamps, detects same-channel cooldown collisions (`--min-platform-gap-hours`), and pauses with a mandatory **Tier 3 Human Approval Decision Brief** (`AWAITING_USER_PUBLISH_APPROVAL`).
2. **Client & Sponsor Delivery Email Drafting (`build-client-pack`)**: Stages an approval-gated delivery email via Cue's dedicated agent email (`DRAFT_REQUIRES_USER_APPROVAL`, CRLF header-injection safe) with SHA-256 verification summary, revision-round scope tracking (`--revision-round` vs. `--max-revisions`), and approval deadline.
3. **Delivery Ledger & Analytics Routine Scheduling (`log-delivery`)**: Logs confirmed published URLs into an append-only ledger and computes exact UTC `T+24h` and `T+7d` Cue Routine check-in timestamps.
4. **Closed-Loop Dream Memory Feedback (`postmortem-to-dream`)**: Scores T+24h/T+7d CTR, retention, and engagement against benchmarks and outputs a `/cue-dream-group-orchestrator`-compatible `session_insights.json` so **Radar** (Hop 1) and **Quill** (Hop 2) automatically prioritize winning hooks and topic pillars next cycle.

## Dependencies

- Validate Agent 3's (**Frame**) Hop 3 handoff FIRST via `/cue-dream-group-orchestrator validate-handoff`.
- Consumes `delivery_manifest.json` produced by `/cue-creator-production-qa build-manifest`.
- Feeds `session_insights.json` from `postmortem-to-dream` directly into `/cue-dream-group-orchestrator dream-consolidate`.
- Pair with `/cue-routine-calendar-autopilot` to schedule T+24h/T+7d analytics check-ins and `/cue-call-and-email-ops` when negotiating client/sponsor revisions.

## Quick Start

```bash
# 1. Stage release schedule with SHA-256 check, embargo gate, and Decision Brief (exit 2 = blocked)
python3 scripts/delivery_ops.py stage-release \
  --manifest /sandbox/workspace/delivery_manifest.json \
  --schedule-file /sandbox/workspace/release_schedule.json \
  --min-platform-gap-hours 12 \
  --verify-checksums \
  --output /sandbox/workspace/publish_brief.json \
  --markdown-output /sandbox/workspace/publish_brief.md

# 2. Stage approval-gated client/sponsor delivery email draft (never auto-sent)
python3 scripts/delivery_ops.py build-client-pack \
  --manifest /sandbox/workspace/delivery_manifest.json \
  --client-name "Acme Audio Partnerships" \
  --client-email "partners@acmeaudio.example" \
  --agent-email "beacon.studio@cue.ai" \
  --campaign-name "Q4 4-Agent Studio Integration" \
  --revision-round 1 \
  --max-revisions 2 \
  --approval-deadline "2026-12-03T18:00:00Z" \
  --output /sandbox/workspace/client_email_draft.json

# 3. After user approves and assets go live, log published URL + compute T+24h/T+7d check-ins
python3 scripts/delivery_ops.py log-delivery \
  --ledger /sandbox/workspace/delivery_ledger.json \
  --delivery-id "del_yt_main_01" \
  --pillar-id "pil_4agent_studio_01" \
  --asset-id "yt_main_01" \
  --platform youtube_long \
  --published-url "https://www.youtube.com/watch?v=live123" \
  --published-at "2026-12-04T15:00:00Z" \
  --output /sandbox/workspace/delivery_receipt.json

# 4. At T+7d Routine wakeup, score analytics and emit Dream Memory insights for Hop 1 & Hop 2
python3 scripts/delivery_ops.py postmortem-to-dream \
  --metrics-file /sandbox/workspace/t7d_metrics.json \
  --output /sandbox/workspace/postmortem_report.json \
  --dream-insights-output /sandbox/workspace/dream_session_insights.json
```

## Workflow & Guardrails

### 1. Hard Human-in-the-Loop Gate (Cue Inviolable Law 2)
- **NEVER** click Publish, Schedule Live, or send an external client/sponsor email without explicit user confirmation.
- Always run `stage-release --verify-checksums` first:
  - **Exit code `2` (`DELIVERY_BLOCKED`)**: Stop immediately (tampered file, missing sponsor sign-off, embargo breach, past timestamp, or same-channel collision).
  - **Exit code `0` (`AWAITING_USER_PUBLISH_APPROVAL`)**: Present `publish_brief.md` in Cue chat/WhatsApp and pause for `Approve`, `Modify`, or `Cancel`.

### 2. Client & Sponsor Delivery Discipline (`build-client-pack`)
- Always route external sponsor/client handoffs through Cue's dedicated agent email (`--agent-email`) and display the generated `client_email_draft.json` to the creator for approval before sending.
- Track `--revision-round` against `--max-revisions`; if exceeded, the draft automatically surfaces a scope-change notice so creators never absorb unpaid infinite revisions.

### 3. Close the Multi-Agent Learning Loop (`log-delivery` → `postmortem-to-dream`)
1. Immediately after live confirmation, run `log-delivery` to capture live URLs and schedule T+24h (`check_24h_at`) and T+7d (`check_7d_at`) Cue Routines.
2. When the T+7d Routine fires, gather platform metrics into `t7d_metrics.json`, run `postmortem-to-dream`, and pass `--dream-insights-output` directly into `/cue-dream-group-orchestrator` (`dream-consolidate --profile /sandbox/workspace/memory/user_profile.json --insights-file /sandbox/workspace/dream_session_insights.json --min-confidence 0.75 --max-episodic-days 60 --output /sandbox/workspace/dream_diff.json`).
3. Next cycle, **Radar** and **Quill** automatically inherit the creator's highest-performing hook styles and topic pillars.

## Utility Scripts

All commands write full structured output to `--output` and keep stdout to one status line.

| Subcommand | Purpose | Exit Codes |
|---|---|---|
| `stage-release` | Re-verify manifest + SHA-256 files, check embargoes/cooldowns, build Publish Decision Brief. | `0` awaiting approval, `2` blocked, `1` error |
| `build-client-pack` | Stage approval-gated client/sponsor delivery email with checksums and revision tracking. | `0` draft ready, `2` manifest blocked, `1` error |
| `log-delivery` | Append live URLs to Delivery Ledger (deduped) and compute T+24h / T+7d Routine timestamps. | `0` logged/deduped, `1` error |
| `postmortem-to-dream` | Score CTR/retention/engagement vs. benchmarks and emit Dream `session_insights.json`. | `0` ok, `1` error |

## Progressive Disclosure

- Read `references/delivery-embargo-and-feedback-loop.md` for the full **4-Agent Cue Content Creator Group Chat Architecture** (`Radar → Quill → Frame → Beacon`), Beacon's `cue-agent.config.yaml` persona, sample `release_schedule.json` & `t7d_metrics.json`, and sponsor embargo checklists.

## Common Mistakes

1. **Passing naive local timestamps without a timezone offset**: `stage-release` rejects timezone-naive dates (`2026-12-04T09:00:00`) because UTC vs. local mistakes break global embargoes; always include `Z` or `±HH:MM`.
2. **Skipping `postmortem-to-dream` after publishing**: Publishing without feeding T+7d numbers back into Dream Memory traps the squad in guesswork instead of compounding real audience retention wins.
3. **Auto-sending client emails or pressing Publish before explicit user reply**: `AWAITING_USER_PUBLISH_APPROVAL` and `DRAFT_REQUIRES_USER_APPROVAL` are hard stops—always wait for affirmative approval.
