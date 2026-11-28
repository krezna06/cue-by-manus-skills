# Cue Group Chat Squad Blueprints & Dream Hygiene Rules

## 1. Three Proven Cue Multi-Agent Group Chat Squads

Never drop 4 generic agents into one Cue Group Chat without rigid hop roles. Assign explicit roles and max hops (`--max-hops 3`):

### A. Travel & Offsite Squad
1. **`Scout` (Hop 1 — Researcher)**: Searches flights/hotels/venues, captures checkout screenshots and raw JSON candidates with URLs. Hands off via `create-handoff`.
2. **`Auditor` (Hop 2 — Cost & Constraint Verifier)**: Validates `Scout`'s packet via `validate-handoff`, runs `/cue-wallet-deal-sniper compare` (total landed cost + layout capacity), eliminates traps, and hands off top 3 verified options.
3. **`Concierge` (Hop 3 — Execution & Outreach)**: Runs `/cue-call-and-email-ops` for venue holds or `/cue-wallet-deal-sniper stage-checkout`, then presents ONE unified Decision Brief to the user.

### B. Personal Admin & Defense Squad
1. **`Sentinel` (Hop 1 — Inbox & Call Screener)**: Runs `/cue-inbox-subscription-defender` + `/cue-call-and-email-ops triage-call`.
2. **`ChiefOfStaff` (Hop 2 — Calendar & Briefing)**: Runs `/cue-routine-calendar-autopilot` to reconcile deadlines with calendar free blocks and produce the <200-word morning push.

### C. Vendor Dispute & Refund Squad
1. **`EvidenceClerk` (Hop 1)**: Pulls invoice receipts, price-creep diffs, and policy links into `verified_facts.json`.
2. **`Negotiator` (Hop 2)**: Uses Cue's dedicated phone/email (`/cue-call-and-email-ops`) with the verified evidence packet and records case/ticket numbers.

---

## 2. Dream Memory Confidence Scoring Standard

| Confidence | Meaning | Action in `dream-consolidate` (`--min-confidence 0.75`) |
|---|---|---|
| `0.95 – 1.00` | Explicit user rule or direct correction ("Never book before 08:30", "I am allergic to shellfish"). | Always store; supersedes older conflicting value. |
| `0.80 – 0.94` | Repeated observed choice across ≥2 sessions (consistently selects aisle seats). | Store and boost `confirmations` on repeat sightings. |
| `0.50 – 0.74` | Single weak inference (clicked one cheap listing). | Filtered out to prevent hallucinated rules. |
| `< 0.50` | Pure speculation. | Never record. |

## 3. Sample `session_insights.json`

```json
{
  "session_id": "sess_20261201_tokyo",
  "task_summary": "Audited Tokyo hotels and staged Shinjuku Quiet Stay booking",
  "extracted_insights": [
    {
      "category": "travel_preference",
      "key": "earliest_flight_departure",
      "value": "08:30 local time",
      "confidence": 0.96,
      "override": true,
      "source_event": "User rejected 06:15 departure and stated 'never before 08:30'"
    },
    {
      "category": "hospitality",
      "key": "mandatory_amenities",
      "value": "gym, quiet non-smoking room, free cancellation",
      "confidence": 0.90,
      "source_event": "User filtered out 2 cheaper hotels lacking gym"
    }
  ]
}
```
