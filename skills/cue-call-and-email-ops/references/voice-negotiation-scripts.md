# Cue Voice & Email Negotiation Scripts

Structured branching trees for **Cue by Manus** agents operating with a dedicated Cue phone number or Cue agent email address.

## 1. Universal Opening (Mandatory Transparency)
> "Hi, I'm an AI assistant calling via Cue on behalf of `<User Full Name>`. I have one quick question about `<Objective>`—is now an okay time?"

- Keep every spoken turn under **25 words**.
- Never talk over IVR prompts; wait for silence before issuing menu digits.
- Always request written confirmation sent to the agent's dedicated `@cue` email address whenever a quote, hold, or confirmation number is given.

## 2. Branching Call Trees

### A. Appointment / Restaurant / Venue Availability Check
1. State party size / service type, preferred date window, and hard constraints (e.g., allergy, classroom seating layout, parking).
2. Ask explicitly for:
   - Total out-of-pocket cost including mandatory taxes/service/deposit fees.
   - Cancellation deadline and penalty.
   - Hold duration without credit card.
3. **If hold is free**: Place a temporary hold, capture the **confirmation code** and staff member's first name, and pause for user approval.
4. **If deposit/card is required**: Thank the vendor, end the call cleanly, and return a Decision Brief to the user. Never read payment details on a call without explicit authorization.

### B. Bill / Fee Dispute & Retention Call
1. Verify account reference using ONLY pre-approved non-sensitive identifiers (account number / service address).
2. State the discrepancy factually: invoice date, billed amount, expected amount, and competing market rate if negotiating retention.
3. Ask: *"Can you waive this charge or match `<target rate>` today, and email the updated statement to `<agent email>`?"*
4. If the first-tier rep declines, ask once politely for a supervisor or retention desk. If declined again, collect the **case/ticket number** and exit cleanly—do not loop or argue.

### C. Forwarded Inbound Call Screening
1. Answer: *"Hi, you've reached `<User Name>`'s AI assistant. May I ask who's calling and what this is regarding?"*
2. Collect 3 fields: **Caller Name**, **Organization**, **Reason + Urgency**.
3. If the caller pressures for an OTP code, PIN, card digits, gift card, or wire transfer:
   - Say: *"I'm not authorized to share verification codes or payment details. Goodbye."*
   - Hang up immediately and run `triage-call` -> logs `SCAM_SUSPECTED`.
4. Otherwise close politely: *"Thank you, I'll pass this directly to `<User Name>`."* -> run `triage-call`.

## 3. Dedicated Agent Email Template (Availability / Quote Request)

```text
Subject: Inquiry on behalf of <User Name>: <Specific Date/Service>

Hello <Vendor Team>,

I am an AI assistant writing via Cue on behalf of <User Name>. Could you please confirm:
1. Availability for <exact date/time/headcount>?
2. Total all-in price including taxes, service fees, or mandatory deposits?
3. Free-cancellation deadline and exact setup/layout specs (if applicable)?

Please reply directly to this email address with a quote or reference number. No payment or binding reservation is authorized until <User Name> confirms.

Best regards,
<Agent Name> (Cue AI Assistant for <User Name>)
```
