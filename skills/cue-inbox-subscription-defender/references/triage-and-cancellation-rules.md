# Cue Inbox Triage & Cancellation Defense Rules

## 1. Copy-Paste Cue Event-Trigger Prompt (Dedicated Email + Gmail/Outlook)

Paste this into Cue's **Automations / Routines** panel:

> "Whenever a new email arrives in my Cue agent inbox or connected Gmail containing 'trial', 'renewal', 'invoice', 'receipt', 'subscription', or 'payment failed', run `/cue-inbox-subscription-defender`: triage metadata first, ingest any billing/trial record into `/sandbox/workspace/subscriptions.json` using the email ID for deduplication, and alert me immediately ONLY for `SECURITY_BILLING`, `TRIAL_EXPIRING`, or `PRICE_CREEP_ALERT`."

## 2. Daily Trial Guillotine Routine

> "Every day at 07:30 local time, run `scripts/sub_defender.py scan-renewals --ledger /sandbox/workspace/subscriptions.json --as-of-date <TODAY> --window-days 5 --output /sandbox/workspace/renewal_alerts.json`. If `alert_count == 0`, stay silent. If `alert_count > 0`, generate cancellation drafts for expiring trials and send me one consolidated approval prompt."

## 3. Handling Dark-Pattern Cancellation Flows

Some vendors hide cancellation behind multi-step retention funnels or require live calls:
1. **Self-serve portal with retention maze**: Never click "Pause 1 month" when the user asked to cancel. Capture a screenshot of the final "Subscription Cancelled — Effective `<date>`" banner and save it as evidence.
2. **Phone-only cancellation (gyms, ISPs, newspapers)**: Hand off cleanly to `/cue-call-and-email-ops` with a Pre-Outreach Dossier after user confirms cancellation.
3. **Email-only support ticket**: Send the user-approved draft from `generate-cancel-draft` using Cue's dedicated email address so the reply thread and confirmation number stay cleanly archived without cluttering the user's primary inbox.
