# Cue by Manus — Internet Research & High-Utility Skill Catalog

> **Scope**: Strictly **Cue by Manus** (`cue.im` / Manus 2.0 standalone personal AI agent platform). None of these skills are generic software-engineering or plain-chatbot prompts; every skill targets Cue's distinct personal-agent runtime primitives and real-world failure modes.

---

## 1. Research Summary: What Cue by Manus Actually Is (and Why Default Agents Feel "Useless")

Based on live web research across `manus.im`, `cue.im`, Agent Skills specifications, and community feedback (`r/ManusOfficial`, Trustpilot, product reviews):

### A. Cue-Exclusive Runtime Primitives
Unlike stateless chatbots or IDE coding assistants, a Cue by Manus agent operates as a persistent personal worker equipped with:
1. **Dedicated Agent Email Address** — independent inbox + Gmail/Outlook connector triggers.
2. **Dedicated Agent Phone Number** — outbound calls, forwarded-call screening, SMS, and in-app call summaries (separate paid add-on in early access).
3. **Personal Wallet** — user-capped spending limits and human-confirmed checkout staging.
4. **Dedicated Cloud Computer Sandbox** — persistent Ubuntu Linux VM with Python 3, shell, browser automation, and workspace file artifacts.
5. **Memory & "Dream"** — long-term cross-session user preference retention.
6. **Routines & Event Triggers** — scheduled cron jobs and inbound email/calendar/connector triggers.
7. **Multi-Agent Group Chats** — multiple specialized Cue agents collaborating and handing off sub-tasks in a shared thread.
8. **Multi-Surface & Real-World Access** — web, desktop, iOS/Android, WhatsApp, Apple Messages, Calendar/Trip.com connectors, and venue QR code ordering.
9. **Portable Agent Skills (`SKILL.md`)** — progressive-disclosure folders packaged as `.skill` / `.zip` archives or imported directly from GitHub (`Skills -> + Add -> Upload a skill` or `Import from GitHub`) and triggered via `/skill-name`.

### B. Documented Real-World Failure Modes (Why Users Call Agents "Useless")
1. **The "Credit Black Hole" & Error Loops**: Agents retry broken DOM selectors, failing scripts, or circular "fixes" until monthly credits vanish in a single afternoon.
2. **Deceptive "Finished" Outputs ("The Quiet Tax")**: Agents present slick summaries that omit hidden resort/baggage fees, confuse event venue seating layouts (e.g., theater vs. classroom capacity), cite stale prices, or claim completion without proof—requiring 1.5 hours of human babysitting for 15 minutes of work.
3. **Wasted Paid Identity Superpowers**: Users provision Cue's phone number, agent email, wallet, routines, and group chats, yet lack strict SOPs and deterministic scripts—so the agent sends vague emails, rambles on calls, spams low-value routine alerts, or creates noisy agent-to-agent chatter.
4. **Context Pollution & Memory Contradictions**: Uncurated logs bloat context windows (burning credits) while conflicting user preferences ("prefers earliest flight" vs. later override "nothing before 08:30") silently sabotage future runs.

---

## 2. Official Manus / Cue Skill Packaging Constraints Verified

- **Entry point**: `SKILL.md` at the root of each skill folder with YAML frontmatter:
  - `name` (required): ≤64 chars, lowercase `a-z0-9` + hyphens, no leading/trailing hyphen, matches folder name.
  - `description` (required): ≤1,024 chars, states **what** the skill does and **when** Cue should trigger it.
  - `license`, `compatibility` (≤500 chars), `metadata` (optional).
- **Progressive Disclosure**:
  - Level 1 (Startup): YAML frontmatter (~100 tokens).
  - Level 2 (Triggered): `SKILL.md` instructions (<500 lines / concise).
  - Level 3 (On-demand): `scripts/` (zero-dependency Python 3 stdlib CLI tools writing structured JSON/Markdown to `--output` files) and `references/` (deep playbooks and checklists).
- **Import formats supported by Cue / Manus**:
  - Upload `.skill` archive, `.zip` archive, or uncompressed folder via **Skills → + Add → Upload a skill**.
  - **Import from GitHub** via repository URL.
  - Invoke inside chat with `/skill-name` or chain multiple skills in sequence.

---

## 3. Master Curated List of Cue-by-Manus-Only Useful Skills

### Tier 1A — Core Personal Operator Skills (6 Built, Tested & Packaged)

| # | Skill Name | Cue Primitives Harnessed | Exact Problem It Kills | Bundled Sandbox CLI |
|---|---|---|---|---|
| 1 | **`cue-credit-guard`** | Cloud Sandbox, `cue_plan.md`, Routine Budgets | Stops infinite retry loops, enforces hard step/credit caps, blocks unverified "Done!" claims | `scripts/credit_guard.py` |
| 2 | **`cue-call-and-email-ops`** | Dedicated Phone Number, Dedicated Agent Email, Human Approval Gate | Eliminates rambling calls, catches spam/scam forwarded calls, tracks vendor quotes & confirmation numbers | `scripts/comms_tracker.py` |
| 3 | **`cue-wallet-deal-sniper`** | Personal Wallet, Routines (polling), Browser Sandbox | Exposes hidden fees/layout traps with exact decimal math, silences noisy price alerts, enforces Tier 0–4 wallet caps | `scripts/deal_auditor.py` |
| 4 | **`cue-inbox-subscription-defender`** | Dedicated Agent Email, Gmail/Outlook Triggers, Calendar | Kills sneaky free-trial auto-renewals, catches subscription price creep, separates critical mail from noise | `scripts/sub_defender.py` |
| 5 | **`cue-routine-calendar-autopilot`** | Scheduled Routines, Calendar/Email Connectors, WhatsApp/iMessage | Fixes LLM time/timezone math errors, detects buffer squeezes & conflicts, compiles <250-word mobile briefings | `scripts/schedule_ops.py` |
| 6 | **`cue-dream-group-orchestrator`** | Multi-Agent Group Chats, Memory & Dream Engine | Stops group-chat ping-pong loops via strict evidence-backed handoff packets; deduplicates & resolves Dream memory conflicts | `scripts/dream_swarm.py` |

### Tier 1B — Content Creator Studio Squad (`content-creator-studio/skills/` — 5 Built, Tested & Packaged)

| # | Skill Name | Cue Agent Role & Primitives | Exact Problem It Kills | Bundled Sandbox CLI |
|---|---|---|---|---|
| 7 | **`cue-creator-research-scout`** | **Hop 1 (`Radar`/`Snipy`)** — Scheduled Browser Routines, Dream Memory, Group Chat | Kills generic/stale topic pitches, archive topic cannibalization, and unverified forum stats before scripting begins | `scripts/research_scout.py` |
| 8 | **`cue-creator-script-architect`** | **Hop 2 (`Quill`/`scripter`)** — Dream Voice DNA, Cloud Sandbox, Group Chat | Kills broken WPM runtime estimates, slow hooks, AI-slop clichés, missing visual cues, and uncited stats in scripts | `scripts/script_architect.py` |
| 9 | **`cue-creator-science-shorts`** | **Step 3A on `Frame`/`ProQ` (or 5th Agent)** — Cloud Ubuntu Sandbox (`ffmpeg`/`rsvg-convert`/`edge-tts`), Artifacts, Group Chat | Automates `@BukuCatatanLM`-style Indonesian everyday-science Shorts (`1080×1920`, `25fps`, `-16 LUFS`, `y=74%–85%` safe-zone captions, epistemic honesty badges, 3 visual modes, peer-reviewed Gen 2 descriptions) with 1:1 `ProQ`/`Beacon` handoff | `scripts/science_shorts_studio.py` |
| 10 | **`cue-creator-production-qa`** | **Hop 3B (`Frame`/`ProQ`)** — Cloud Ubuntu Sandbox, Artifacts, Group Chat | Kills broken/overlapping `.srt` captions, copy-paste repurposing, missing FTC `#ad` disclosures, missing UTMs, and 0-byte/tampered files | `scripts/production_qa.py` |
| 11 | **`cue-creator-delivery-ops`** | **Hop 4 (`Beacon`)** — Dedicated Agent Email, Human Approval Gate, Analytics Routines, Dream Memory | Kills unapproved publishing, sponsor embargo breaches, same-channel schedule collisions, unpaid revision creep, and post-and-pray amnesia | `scripts/delivery_ops.py` |

### Tier 2 — Next-Wave Cue-Only Skill Candidates (Expansion Roadmap)

| # | Proposed Skill Name | Cue Primitives Harnessed | Practical Everyday Value |
|---|---|---|---|
| 12 | **`cue-travel-disruption-rebooker`** | Email/Phone Triggers, Trip.com/Calendar Connectors, Wallet | Watches confirmation emails/SMS for delays/cancellations, pre-stages alternate flights/hotels + hotel check-in notifications within policy caps. |
| 13 | **`cue-appointment-slot-sniper`** | Scheduled Browser Routines, Calendar, Phone/SMS | Polls DMV, embassy/visa, specialist clinic, or restaurant portals for earlier cancellations, checks calendar conflicts, and holds/alerts immediately. |
| 14 | **`cue-venue-qr-dining-concierge`** | Venue QR Code Session, Dream Dietary Memory, Wallet | Applies stored allergies/dietary/spice/budget rules when scanning restaurant/café QR menus, flags hidden service charges, and stages split/group orders. |
| 15 | **`cue-bill-and-refund-negotiator`** | Dedicated Phone Number, Dedicated Email, Receipt Ledger | Automates internet/telecom retention calls, airline delay compensation claims, and defective-item return escalations with documented escalation ladders. |
| 16 | **`cue-receipt-to-expense-vault`** | Dedicated Email Alias, Cloud Sandbox, Spreadsheet/Xero Connector | Auto-ingests emailed invoices and wallet receipts, normalizes tax/FX lines, flags missing VAT/receipts, and exports monthly accountant-ready CSVs. |
| 17 | **`cue-shared-group-trip-captain`** | Multi-Agent Group Chat, WhatsApp/iMessage, Wallet | Coordinates multi-person trips or family events: tracks RSVPs, dietary votes, split budgets, and vendor deadlines without flooding personal group chats. |
