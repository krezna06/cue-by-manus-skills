---
name: cue-inbox-subscription-defender
description: >-
  Cue by Manus dedicated-email triage engine, free-trial cancellation shield,
  subscription price-creep detector, and receipt ledger. Use exclusively in Cue
  by Manus with Cue's dedicated agent email address or Gmail/Outlook event
  triggers to prevent unwanted auto-renewals, audit recurring spend, and filter
  inbox noise before spending agent credits.
license: MIT
compatibility: >-
  Cue by Manus (cue.im / Manus 2.0 dedicated agent email + Gmail/Outlook event
  triggers + Calendar routines; Python 3 stdlib only).
metadata:
  target_platform: "Cue by Manus"
  version: "1.0.0"
  cue_primitives: "agent-email, gmail-outlook-triggers, calendar, routines"
---

# Cue Inbox & Subscription Defender

## Overview

Turns **Cue by Manus's dedicated agent email address** and **Gmail/Outlook event triggers** into an active financial and administrative defense layer:
1. **Free-Trial Guillotine**: Use your Cue agent's dedicated email for SaaS trials and vendor signups, log every renewal date via `ingest-record`, and run a daily Cue Routine with `scan-renewals` so you are alerted **before** the cancellation deadline passes.
2. **Silent Price-Creep Detection**: Automatically compares incoming invoices against prior billed amounts for the same merchant & plan and flags unexpected increases.
3. **Credit-Saving Inbox Triage**: Deterministically classifies raw inbox metadata into `SECURITY_BILLING`, `TRAVEL_LOGISTICS`, `ACTION_REQUIRED`, `RECEIPT_ARCHIVE`, `NOISE_PROMO`, and `GENERAL_REVIEW` so Cue spends tokens only on messages that matter.
4. **Safe Cancellation Drafts**: Generates crisp cancellation email briefs tagged `DRAFT_REQUIRES_USER_APPROVAL`—never cancels an active service without explicit user approval.

## Dependencies

- Pair with `/cue-routine-calendar-autopilot` to fold urgent renewal deadlines into your morning Cue briefing and block calendar reminders.
- Pair with `/cue-call-and-email-ops` when a dark-pattern vendor requires a live phone call to cancel.

## Quick Start

```bash
# 1. Log a new subscription or free trial captured from Cue's inbox
python3 scripts/sub_defender.py ingest-record \
  --ledger /sandbox/workspace/subscriptions.json \
  --merchant "CloudDesign Pro" \
  --plan "Team Monthly" \
  --amount 29.00 \
  --currency USD \
  --cycle trial \
  --renewal-date 2026-12-05 \
  --cancel-before-days 3 \
  --status trial \
  --category software \
  --source-email-id "msg_8831a" \
  --output /sandbox/workspace/ingest_result.json

# 2. Run daily in a Cue Routine to catch upcoming deadlines and price creep
python3 scripts/sub_defender.py scan-renewals \
  --ledger /sandbox/workspace/subscriptions.json \
  --as-of-date 2026-12-01 \
  --window-days 5 \
  --output /sandbox/workspace/renewal_alerts.json

# 3. Triage exported inbox metadata deterministically before deep reading
python3 scripts/sub_defender.py triage-inbox \
  --messages-file /sandbox/workspace/inbox_batch.json \
  --output /sandbox/workspace/inbox_triage.json
```

## Workflow & Guardrails

### 1. Capture Receipts & Trials Automatically (Event Trigger)
Configure a Cue Automation on inbound emails to your Cue address (or connected Gmail/Outlook) matching receipts, invoices, or trial signups (see `references/triage-and-cancellation-rules.md`):
1. Run `triage-inbox` on new message headers/snippets first.
2. For every `SECURITY_BILLING` or `RECEIPT_ARCHIVE` subscription/trial notice, extract merchant, plan, amount, currency, billing cycle, and exact renewal date, then run `ingest-record`.
3. Passing `--source-email-id` guarantees idempotency so re-scans never double-count spend.

### 2. Daily Renewal & Burn-Rate Audit (Scheduled Routine)
Schedule a daily Cue Routine (e.g., 07:30 local time):
1. Run `scan-renewals` with today's `--as-of-date` and `--window-days 5`.
2. If zero urgent alerts exist, stay silent (`SILENT_SLEEP`) or pass the clean status into `/cue-routine-calendar-autopilot`.
3. If any `TRIAL_EXPIRING`, `TRIAL_OVERDUE`, `URGENT_CANCEL_WINDOW`, or `PRICE_CREEP_ALERT` triggers, run `generate-cancel-draft` for each flagged record and present a single tap-to-approve Decision Brief.

### 3. Hard Anti-Destructive Guardrail
- **NEVER** send a cancellation email or click "Cancel Subscription" in a billing portal without explicit human confirmation—cancelling an active work tool or cloud account can cause permanent data loss.
- Always request a **written cancellation confirmation code** sent back to the Cue agent email.

## Utility Scripts

| Subcommand | Purpose | Output Written To `--output` |
|---|---|---|
| `ingest-record` | Store trial/subscription/receipt idempotently and detect price creep. | Record & anomaly JSON |
| `scan-renewals` | Find expiring trials, urgent cancel windows, and per-currency annual burn. | Alerts & burn summary JSON |
| `triage-inbox` | Deterministically classify email metadata into 6 actionable buckets. | Bucketed triage JSON |
| `generate-cancel-draft` | Create approval-gated cancellation email draft with tracking reference. | Draft JSON + email body |

## Progressive Disclosure

- Read `references/triage-and-cancellation-rules.md` for Cue Automation trigger templates and dark-pattern cancellation handling.

## Common Mistakes

1. **Letting Cue read every full promo newsletter body**: Always run `triage-inbox` on metadata/snippets first to avoid burning credits on marketing mail.
2. **Summing multi-currency subscriptions into one number**: `scan-renewals` reports monthly and annual totals strictly per currency; never add EUR + USD + IDR directly.
3. **Setting alert date ON the renewal date**: Timezone billing often charges 12–24 hours early. Always set `--cancel-before-days` to at least `2` or `3`.
