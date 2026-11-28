---
name: cue-wallet-deal-sniper
description: >-
  Cue by Manus total-landed-cost auditor, quiet price/slot watcher, and Cue
  Personal Wallet checkout stager. Use exclusively in Cue by Manus when
  comparing flights, hotels, venues, or purchases, polling for price drops or
  earlier appointment slots via Cue Routines, or staging any Cue Wallet
  transaction under hard Tier 0-4 spending guardrails.
license: MIT
compatibility: >-
  Cue by Manus (cue.im / Manus 2.0 cloud sandbox + Cue Personal Wallet +
  scheduled Routines; Python 3 stdlib only).
metadata:
  target_platform: "Cue by Manus"
  version: "1.0.0"
  cue_primitives: "personal-wallet, routines, browser-sandbox, whatsapp-alerts"
---

# Cue Wallet Deal Sniper

## Overview

Eliminates three recurring **Cue by Manus** pain points in shopping, travel, venues, and slot booking:
1. **Hidden-Fee & Layout Traps**: Computes exact total landed cost (`base + taxes + resort/baggage/service fees - verified discount`) using exact decimal math and enforces layout capacity checks (e.g., `classroom:30` vs. theater capacity) so outputs are truly audit-ready.
2. **Noisy Routine Alert Spam**: Tracks price/slot history on disk and returns `SILENT_SLEEP` unless a real price drop, target price, or strictly earlier slot is newly reached.
3. **Unsafe Cue Wallet Spend**: Enforces hard Tier 0–4 Cue financial guardrails, blocks prohibited categories and cap breaches (exit code `2`), requires checkout screenshot proof, and outputs a ready-to-approve Decision Brief.

## Dependencies

- Run `/cue-credit-guard` first to bound browser page loads during multi-site comparison.
- Pair with `/cue-call-and-email-ops` when hidden fees or venue seating specs must be verified directly with a vendor.

## Quick Start

```bash
# 1. Audit candidate offers with total-landed-cost math and hard constraints
python3 scripts/deal_auditor.py compare \
  --candidates-file /sandbox/workspace/hotels.json \
  --max-total 650 \
  --currency USD \
  --require-free-cancel \
  --required-tags "wifi,gym" \
  --output /sandbox/workspace/hotels_audited.json

# 2. Poll a price or appointment slot quietly inside a Cue Routine
python3 scripts/deal_auditor.py track-price \
  --watch-file /sandbox/workspace/watches.json \
  --item-id "tyo-flight-dec" \
  --price 780.00 \
  --currency USD \
  --availability available \
  --min-drop-amount 50 \
  --min-drop-pct 8 \
  --target-price 790 \
  --output /sandbox/workspace/watch_decision.json

# 3. Validate a Cue Wallet checkout and generate a mandatory Decision Brief
python3 scripts/deal_auditor.py stage-checkout \
  --merchant "Shinjuku Boutique Hotel" \
  --item "3 nights Deluxe King (free cancel until Nov 29)" \
  --total 618.40 \
  --currency USD \
  --category travel_lodging \
  --auto-approve-max 0 \
  --hard-single-tx-cap 750 \
  --hard-daily-cap 1000 \
  --spent-today 45.00 \
  --evidence-path /sandbox/workspace/artifacts/checkout_preview.png \
  --output /sandbox/workspace/checkout_brief.json
```

## Workflow & Guardrails

### 1. Always Audit Total Landed Cost Before Shortlisting
1. Check `references/hidden-fee-checklists.md` for the domain (flight, hotel, event venue, retail) so you capture every hidden fee on the checkout screen—never stop at headline search prices.
2. Save structured candidate records (each MUST include `verified_at` and `source_url`) to JSON and run `compare`.
3. Disqualified candidates stay visible in the audit JSON with exact disqualification reasons so the user never wonders why a cheap headline listing was dropped.

### 2. Quiet-by-Default Cue Routines (`track-price`)
When running on a scheduled Cue Routine (e.g., every 3 hours for flights or every 30 minutes for DMV/clinic cancellations):
- Run `track-price` with explicit `--min-drop-amount` and `--min-drop-pct` (and pass `--slot-date YYYY-MM-DD` whenever `--availability earlier_slot`).
- If `decision == "SILENT_SLEEP"`: **do not send a push notification or WhatsApp message.** Exit cleanly.
- If `decision == "NOTIFY_USER"`: send one crisp alert containing current price/slot, baseline delta, and direct booking link. Subsequent polls stay silent unless price drops meaningfully further below the last alerted price or a strictly earlier slot opens.

### 3. Hard Cue Wallet Gate (`stage-checkout`)
Before clicking **Pay / Confirm** in Cue's browser or Personal Wallet:
1. Capture a full screenshot of the final checkout screen showing all taxes and fees.
2. Run `stage-checkout` passing that screenshot as `--evidence-path`.
3. **Exit code `2`** (`BLOCKED_PROHIBITED`, `BLOCKED_CAP_EXCEEDED`, `BLOCKED_MISSING_EVIDENCE`): **STOP.** Never attempt to bypass caps or execute Tier 4 transactions (crypto, wire transfers, gambling, P2P cash, bulk gift cards).
4. **Tier 3 (`TIER_3_REQUIRES_EXPLICIT_APPROVAL`)**: Pause execution, paste `decision_brief_markdown` + screenshot in Cue chat, and wait for explicit user approval.

## Utility Scripts

| Subcommand | Purpose | Exit Codes |
|---|---|---|
| `compare` | Exact decimal total-cost ranking, currency check, layout/tag/cancel disqualification. | `0` ok, `1` error |
| `track-price` | Persistent snapshot watch with deduplicated `NOTIFY_USER` vs `SILENT_SLEEP` gating. | `0` ok, `1` error |
| `stage-checkout` | Tier 0–4 wallet classifier, cap check, screenshot proof gate, Decision Brief builder. | `0` staged/preauth, `2` blocked, `1` error |

## Progressive Disclosure

- Read `references/hidden-fee-checklists.md` before scraping hotels, flights, event venues, or e-commerce checkouts.

## Common Mistakes

1. **Comparing headline nightly rates instead of checkout totals**: Resort fees, cleaning fees, and carry-on fees routinely swing the cheapest option by 25–45%.
2. **Mixing currencies across comparison rows**: `compare` and `track-price` reject mismatched currencies—convert explicitly with a dated FX rate or keep per-currency tables separate.
3. **Alerting on every Routine poll**: Always respect `SILENT_SLEEP`; re-alerting the same price drop trains users to mute Cue notifications.
