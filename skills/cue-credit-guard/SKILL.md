---
name: cue-credit-guard
description: >-
  Cue by Manus anti-loop circuit breaker, credit/step budget enforcer, and
  evidence-based completion gate. Use exclusively in Cue by Manus at the start
  of any multi-step task, browser workflow, or scheduled Routine to prevent
  infinite error loops, runaway credit burn, and unverified "Done!" claims.
license: MIT
compatibility: >-
  Cue by Manus (cue.im / Manus 2.0 cloud Ubuntu sandbox with Python 3 stdlib).
  Designed exclusively for Cue personal agent execution guardrails.
metadata:
  target_platform: "Cue by Manus"
  version: "1.0.0"
  cue_primitives: "cloud-sandbox, cue-plan, routines, browser-automation"
---

# Cue Credit & Evidence Guard

## Overview

Stops the two worst failure modes of autonomous **Cue by Manus** runs:
1. **The Credit Black Hole**: endlessly retrying broken DOM selectors, auth gates, or failing commands until monthly credits vanish.
2. **Deceptive "Finished" Claims**: declaring a task complete without verifiable screenshots, receipts, or non-empty output artifacts on disk.

Every Cue multi-step run uses `scripts/credit_guard.py` in the cloud sandbox to enforce hard step, retry, browser-load, and credit caps, and blocks final delivery until every claim passes disk verification.

## Dependencies

- Composes cleanly before `/cue-wallet-deal-sniper`, `/cue-call-and-email-ops`, `/cue-inbox-subscription-defender`, `/cue-routine-calendar-autopilot`, and `/cue-dream-group-orchestrator`.
- Requires only Python 3 standard library inside Cue's Ubuntu container (`python3`).

## Quick Start

```bash
# 1. Initialize hard budgets before touching the browser or external tools
python3 scripts/credit_guard.py init \
  --task-id "tokyo-hotel-audit-01" \
  --goal "Find 3 verified Tokyo hotels under $220/night total" \
  --max-steps 18 \
  --max-retries 2 \
  --max-browser-loads 8 \
  --max-credits 35 \
  --output /sandbox/workspace/guard_state.json

# 2. Log each significant action; exit code 2 means STOP immediately
python3 scripts/credit_guard.py log-action \
  --state /sandbox/workspace/guard_state.json \
  --action-type browser \
  --target "https://www.trip.com/hotels" \
  --params-json '{"city":"Tokyo","nights":3}' \
  --status ok \
  --credits 2.5 \
  --note "Loaded initial hotel search results" \
  --output /sandbox/workspace/last_check.json

# 3. Verify all claimed deliverables exist before reporting "Done"
python3 scripts/credit_guard.py verify-evidence \
  --state /sandbox/workspace/guard_state.json \
  --claims-file /sandbox/workspace/claims.json \
  --output /sandbox/workspace/evidence_report.json
```

## Workflow & Guardrails

### 1. Set Explicit Budgets First (Phase 1)
Before executing Step 1 of `cue_plan.md`, run `init` with conservative limits scaled to task complexity:
- **Quick Lookup / Routine Poll**: `--max-steps 8 --max-retries 2 --max-browser-loads 3 --max-credits 10`
- **Multi-Site Research / Booking Prep**: `--max-steps 20 --max-retries 2 --max-browser-loads 10 --max-credits 40`
- **Multi-Agent Group Subtask**: `--max-steps 12 --max-retries 2 --max-browser-loads 5 --max-credits 20`

### 2. Log Every Browser, Shell, Call, Email, or API Action
Run `log-action` after every external or state-changing step.
- **Exit code `0` (`CONTINUE`)**: proceed normally.
- **Exit code `0` (`SOFT_WARN_BUDGET`)**: ≥80% of steps or credits consumed — stop exploring new leads, wrap up synthesis, and prepare deliverable.
- **Exit code `2` (`HARD_STOP_*`)**: **MANDATORY STOP.** Do not retry. Read `references/loop-recovery-playbook.md`, capture current diagnostics, and escalate cleanly to the user with what was completed and the exact blocker.

### 3. Never Claim Completion Without `verify-evidence`
Before telling the user a task is finished:
1. Write a JSON array of claims (`claim`, `artifact_path`, optional `min_bytes`, optional `required_keys`) to `claims.json`.
2. Run `verify-evidence`.
3. If exit code is `2`, fix the missing/empty/stale artifact or explicitly disclose the gap — **never** declare the milestone complete.

### 4. Export an Audit Summary
Run `summary` to attach a compact resource & verification digest to the final Cue message or Group Chat handoff.

## Utility Scripts

All commands write full output to `--output` and keep stdout to one status line.

| Subcommand | Purpose | Exit Codes |
|---|---|---|
| `init` | Create task state with hard step, retry, browser, and credit caps. | `0` ok, `1` bad args |
| `log-action` | Fingerprint action, update spend, detect retry/repeat/budget trips. | `0` continue/warn, `2` hard stop, `1` error |
| `verify-evidence` | Audit every claimed artifact for existence, freshness, size, and JSON keys. | `0` all passed, `2` failed gate, `1` error |
| `summary` | Render compact Markdown or JSON run audit (`--format markdown\|json`). | `0` ok, `1` error |

## Progressive Disclosure

- Read `references/loop-recovery-playbook.md` immediately whenever `log-action` returns exit code `2` or a CAPTCHA/2FA/DOM shift blocks execution.

## Common Mistakes

1. **Retrying a blocked page with identical arguments**: `log-action` catches both consecutive repeats and alternating `A -> B -> A -> B` failure loops; switch strategy on Retry #1 or abort cleanly.
2. **Dumping raw HTML/logs into chat**: Always redirect heavy outputs into `/sandbox/workspace/scratch/` and reference only summarized JSON/Markdown artifacts.
3. **Skipping `verify-evidence` on Routine runs**: Scheduled Cue Routines silently fail unless every expected output file is verified non-empty and fresh.
