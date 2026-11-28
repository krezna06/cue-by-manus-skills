# Cue by Manus — Useful Skills Pack

Six production-grade, **Cue-by-Manus-only** Agent Skills engineered to turn a Cue personal agent from a credit-burning chatbot into a disciplined, verifiable, real-world executive operator.

Every skill follows the official Manus / Agent Skills `SKILL.md` standard (progressive disclosure, strict YAML frontmatter, on-demand `references/`) and bundles a **zero-dependency Python 3 stdlib CLI tool** in `scripts/` that runs cleanly inside Cue's cloud Ubuntu sandbox.

---

## Included Skills (6 Built & Packaged)

| Skill | Slash Command | What It Fixes in Cue by Manus | Upload Package |
|---|---|---|---|
| **Credit & Evidence Guard** | `/cue-credit-guard` | Stops infinite retry loops, caps steps/credits/browser loads, and verifies on-disk proof before claiming "Done". | `dist/cue-credit-guard.skill` |
| **Call & Email Ops** | `/cue-call-and-email-ops` | Runs disciplined outbound phone/email inquiries, screens forwarded calls (urgent vs. spam/scam), and logs confirmation codes. | `dist/cue-call-and-email-ops.skill` |
| **Wallet Deal Sniper** | `/cue-wallet-deal-sniper` | Calculates exact total landed cost (exposing hidden fees/layout traps), suppresses noisy price alerts, and enforces Tier 0–4 Cue Wallet caps. | `dist/cue-wallet-deal-sniper.skill` |
| **Inbox & Subscription Defender** | `/cue-inbox-subscription-defender` | Catches expiring free trials before renewal, flags silent price creep, triages critical mail, and drafts cancellation notices. | `dist/cue-inbox-subscription-defender.skill` |
| **Routine & Calendar Autopilot** | `/cue-routine-calendar-autopilot` | Audits timezone-aware calendar overlaps & buffer squeezes, computes conflict-free reschedule slots, and builds <250-word WhatsApp/Cue briefings. | `dist/cue-routine-calendar-autopilot.skill` |
| **Dream & Group Orchestrator** | `/cue-dream-group-orchestrator` | Enforces evidence-backed handoff packets across Cue Multi-Agent Group Chats (zero ping-pong loops) and deduplicates/resolves Dream Memory conflicts. | `dist/cue-dream-group-orchestrator.skill` |

See [RESEARCH_CATALOG.md](RESEARCH_CATALOG.md) for the full internet research synthesis and 6 additional Tier 2 Cue-only skill ideas.

---

## How to Install in Cue by Manus

### Method 1: Upload Individual `.skill` or `.zip` Files (Fastest)
1. Open **Cue by Manus** / Manus workspace and open the **Skills** tab in the sidebar.
2. Click **`+ Add`** → **Upload a skill**.
3. Drag and drop any `.skill` (or `.zip`) file from `dist/` — or drag an entire unzipped folder from `skills/<skill-name>/`.
4. Trigger in any Cue chat or Routine with `/<skill-name>` (e.g., `/cue-credit-guard` or `/cue-wallet-deal-sniper`).

### Method 2: Upload the Multi-Skill Pack
- Upload `dist/cue-by-manus-useful-skills-pack.zip` (or push this folder to a GitHub repository and use **Skills → + Add → Import from GitHub**).

### Recommended Skill Chains Inside Cue
- **Safe Deep Research + Purchase**: `/cue-credit-guard` → `/cue-wallet-deal-sniper`
- **Multi-Agent Trip / Event Squad (Group Chat)**: `/cue-dream-group-orchestrator` + `/cue-credit-guard` + `/cue-call-and-email-ops`
- **Daily Morning Chief-of-Staff Routine**: `/cue-inbox-subscription-defender` → `/cue-routine-calendar-autopilot`

---

## Local Validation & Packaging

To re-validate all skills, rebuild all `.skill` / `.zip` archives, and run the automated test suite:

```bash
uv run python scripts/package_and_validate.py
uv run python -m unittest discover -s tests -v
```
