---
name: cue-call-and-email-ops
description: >-
  Cue by Manus operational playbook and tracker for dedicated agent phone calls,
  forwarded call screening, and dedicated agent email outreach. Use exclusively
  in Cue by Manus whenever an agent must call a vendor/venue/clinic, screen
  forwarded calls on its Cue phone number, or negotiate via its dedicated
  Cue email address without unauthorized commitments or rambling.
license: MIT
compatibility: >-
  Cue by Manus (cue.im / Manus 2.0 agent with dedicated Cue phone number and/or
  dedicated Cue email address; Python 3 stdlib in cloud sandbox).
metadata:
  target_platform: "Cue by Manus"
  version: "1.0.0"
  cue_primitives: "agent-phone-number, agent-email, human-approval-gate, dream-memory"
---

# Cue Call & Email Ops

## Overview

Turns **Cue by Manus's** two most distinctive real-world identity channels — its **dedicated phone number** and **dedicated agent email address** — into disciplined, auditable operational tools:
1. **Zero-Ramble Outbound Outreach**: Pre-call / pre-email dossiers define the exact ask, hard price ceiling, fallback questions, and strict red lines before dialing or sending.
2. **Forwarded Call Shield**: Deterministically classifies forwarded calls into `SCAM_SUSPECTED`, `URGENT_INTERRUPT`, `SPAM_BLOCK`, `ACTION_REQUIRED`, or `FYI_DIGEST` so your phone stays silent for junk and buzzes instantly for flight/delivery/VIP emergencies.
3. **Verifiable Commitment Ledger**: Tracks every quote, confirmation code, counterparty name, and follow-up date on disk so verbal promises never vanish into chat history.

## Dependencies

- Pair with `/cue-credit-guard` for step/retry caps on multi-vendor outreach.
- Pair with `/cue-wallet-deal-sniper` whenever a call or email results in a quote that requires Cue Wallet payment staging.

## Quick Start

```bash
# 1. Build a locked Pre-Outreach Dossier before calling or emailing
python3 scripts/comms_tracker.py create-brief \
  --channel phone \
  --counterparty "Harbor Dental Clinic" \
  --contact "+1-415-555-0142" \
  --objective "Check earliest routine cleaning slot next week after 10:00 AM" \
  --max-quote 180 \
  --currency USD \
  --deadline 2026-12-04 \
  --red-lines "Do not agree to out-of-network surcharges,Do not give SSN" \
  --output /sandbox/workspace/brief_dental.json

# 2. Screen a forwarded inbound call transcript on Cue's phone line
python3 scripts/comms_tracker.py triage-call \
  --transcript-file /sandbox/workspace/inbound_call.txt \
  --caller-number "+1-800-555-0199" \
  --caller-name "Airline Desk" \
  --output /sandbox/workspace/triage_result.json

# 3. Log the completed interaction and audit confirmation codes / price ceiling
python3 scripts/comms_tracker.py log-interaction \
  --ledger /sandbox/workspace/comms_ledger.json \
  --brief /sandbox/workspace/brief_dental.json \
  --channel phone \
  --direction outbound \
  --counterparty "Harbor Dental Clinic" \
  --summary "Offered Tue Dec 1 at 10:30 AM, $165 standard cleaning, held 24h" \
  --confirmation-code "HD-99412" \
  --quoted-amount 165 \
  --currency USD \
  --followup-date 2026-12-01 \
  --booking-claimed \
  --needs-approval \
  --output /sandbox/workspace/last_interaction.json
```

## Workflow & Guardrails

### 1. Pre-Outreach Dossier (Mandatory Before Any Call or Email)
1. Run `create-brief` before dialing from Cue's phone number or drafting from Cue's dedicated email.
2. Consult `references/voice-negotiation-scripts.md` for the exact branching script (booking inquiry, fee dispute, disruption recovery, or forwarded-call screening).
3. **Mandatory Identity Transparency**: Always state clearly at the start of a call or email that you are an AI assistant acting on behalf of `<User Name>`.

### 2. Hard Human-in-the-Loop Approval Rules
- **Outbound Emails**: Always present the exact recipient, subject, and body draft to the user for approval before sending unless the user pre-authorized read-only availability inquiries.
- **Outbound Phone Calls**: Allowed for availability checks, quotes, hold requests, and status lookups once scoped. **STRICTLY BLOCKED** from authorizing charges, cancelling paid services, or signing contracts without explicit user approval.
- **Scam / Social Engineering Hard Stop**: If a caller asks for bank PINs, card CVV, passwords, gift cards, wire transfers, or asks you to **read back an OTP / 2FA code**, terminate the call immediately and log `SCAM_SUSPECTED`.

### 3. Post-Interaction Verification & Logging
After every call or email exchange:
1. Run `log-interaction` to append the exact timestamp, quoted price, confirmation code, and counterparty name to `comms_ledger.json`.
2. If a reservation/booking is claimed without a confirmation code, `log-interaction` flags `MISSING_CONFIRMATION_CODE` — ask the vendor for written/verbal reference before reporting success.
3. Run `export-digest` to produce a clean Markdown summary for the user or Cue Group Chat.

## Utility Scripts

| Subcommand | Purpose | Output Written To `--output` |
|---|---|---|
| `create-brief` | Generate pre-call/email brief with ceiling, deadline, and mandatory red lines. | Dossier JSON |
| `triage-call` | Classify forwarded call transcript (`SCAM_SUSPECTED`, `URGENT_INTERRUPT`, `SPAM_BLOCK`, `ACTION_REQUIRED`, `FYI_DIGEST`). | Triage JSON + <60-word mobile push |
| `log-interaction` | Record call/email outcome, audit quote vs. brief cap, check confirmation codes. | Interaction audit JSON |
| `export-digest` | Render Markdown summary of approvals, codes, and open follow-ups. | Markdown digest |

## Progressive Disclosure

- Load `references/voice-negotiation-scripts.md` before placing any live Cue phone call or drafting a formal dispute/cancellation email.

## Common Mistakes

1. **Calling without a written ceiling or fallback**: Leads to awkward dead-air pauses and wasted call minutes. Always run `create-brief` first.
2. **Trusting verbal "you're all set" without a reference code**: Always collect a confirmation number or request confirmation sent to the Cue agent's dedicated email address.
3. **Interrupting the user for spam calls**: Always run `triage-call` on forwarded calls; interrupt via Cue/WhatsApp push ONLY for `URGENT_INTERRUPT`.
