# Cue by Manus — Useful Skills Pack

Eleven production-grade, **Cue-by-Manus-only** Agent Skills engineered to turn Cue personal agents from credit-burning chatbots into disciplined, verifiable, multi-agent real-world operators—including a dedicated **Content Creator Studio Squad** covering the complete pipeline from **Research → Script → Video Production (`@BukuCatatanLM` Science Shorts) → QA → Delivery & Dream Feedback**.

Every skill follows the official Manus / Agent Skills `SKILL.md` standard (progressive disclosure, strict YAML frontmatter, on-demand `references/`) and bundles a **zero-dependency Python 3 stdlib CLI tool** in `scripts/` that runs cleanly inside Cue's cloud Ubuntu sandbox.

---

## Repository Layout

- **`skills/`** — Core 6 Cue Operator skills (credit guard, calls/emails, deal sniper, subscription defender, calendar autopilot, Dream & group orchestrator).
- **`content-creator-studio/skills/`** — Dedicated **Content Creator Studio Squad** (`Radar/Snipy → Quill/scripter → Frame/ProQ (+ Science Shorts Studio) → Beacon`), with its own standalone guide in [`content-creator-studio/README.md`](content-creator-studio/README.md).

---

## Core Cue Operator Skills (`skills/` — 6 Built & Packaged)

| Skill | Slash Command | What It Fixes in Cue by Manus | Upload Package |
|---|---|---|---|
| **Credit & Evidence Guard** | `/cue-credit-guard` | Stops infinite retry loops, caps steps/credits/browser loads, and verifies on-disk proof before claiming "Done". | `dist/cue-credit-guard.skill` |
| **Call & Email Ops** | `/cue-call-and-email-ops` | Runs disciplined outbound phone/email inquiries, screens forwarded calls (urgent vs. spam/scam), and logs confirmation codes. | `dist/cue-call-and-email-ops.skill` |
| **Wallet Deal Sniper** | `/cue-wallet-deal-sniper` | Calculates exact total landed cost (exposing hidden fees/layout traps), suppresses noisy price alerts, and enforces Tier 0–4 Cue Wallet caps. | `dist/cue-wallet-deal-sniper.skill` |
| **Inbox & Subscription Defender** | `/cue-inbox-subscription-defender` | Catches expiring free trials before renewal, flags silent price creep, triages critical mail, and drafts cancellation notices. | `dist/cue-inbox-subscription-defender.skill` |
| **Routine & Calendar Autopilot** | `/cue-routine-calendar-autopilot` | Audits timezone-aware calendar overlaps & buffer squeezes, computes conflict-free reschedule slots, and builds <250-word WhatsApp/Cue briefings. | `dist/cue-routine-calendar-autopilot.skill` |
| **Dream & Group Orchestrator** | `/cue-dream-group-orchestrator` | Enforces evidence-backed handoff packets across Cue Multi-Agent Group Chats (zero ping-pong loops) and deduplicates/resolves Dream Memory conflicts. | `dist/cue-dream-group-orchestrator.skill` |

---

## Content Creator Multi-Agent Studio Squad (`content-creator-studio/skills/` — 5 Built & Packaged)

Organized in its own [`content-creator-studio/`](content-creator-studio/README.md) folder so **Cue by Manus** can run **4 specialized agents** inside one Multi-Agent Group Chat (attaching `/cue-creator-science-shorts` onto `Frame`/`ProQ` as Step 3A -> Step 3B to keep `--max-hops 3`)—or **5 specialized agents** (`--max-hops 4`)—from initial research through rendered `@BukuCatatanLM`-style Shorts, QA, verified delivery, and Dream Memory learning:

| Hop & Agent Persona | Skill & Slash Command | What It Does in Cue by Manus | Source Folder / Upload Package |
|---|---|---|---|
| **Hop 1 — Radar (`Snipy`)** *(Research & Trend Scout)* | `/cue-creator-research-scout` | Scores trend velocity vs. saturation, prevents archive topic cannibalization, gates stats on primary/reputable URLs, and emits Hop 1→2 Research Brief + `verified_facts.json`. | [`content-creator-studio/skills/cue-creator-research-scout/`](content-creator-studio/skills/cue-creator-research-scout/SKILL.md) / `dist/cue-creator-research-scout.skill` |
| **Hop 2 — Quill (`scripter`)** *(Script & Storyboard Architect)* | `/cue-creator-script-architect` | Ranks platform hooks/titles/thumbnails, audits exact WPM runtime, hook speed, visual cadence, Dream Voice DNA anti-slop rules & Hop 1 claim citations, and exports timecoded Markdown Storyboards. | [`content-creator-studio/skills/cue-creator-script-architect/`](content-creator-studio/skills/cue-creator-script-architect/SKILL.md) / `dist/cue-creator-script-architect.skill` |
| **Step 3A — Science Shorts Studio** *(Attached to `ProQ` or 5th Agent)* | `/cue-creator-science-shorts` | Produces `@BukuCatatanLM`-style Indonesian everyday-science YouTube Shorts (`1080×1920`, `25fps`, `-16 LUFS`, `y=74%–85%` safe-zone captions, epistemic honesty labels, peer-reviewed Gen 2 descriptions, 3 visual modes: `dark_blueprint`, `cream_cards`, `hybrid_overlay`) and packages 1:1 for `ProQ` & `Beacon`. | [`content-creator-studio/skills/cue-creator-science-shorts/`](content-creator-studio/skills/cue-creator-science-shorts/SKILL.md) / `dist/cue-creator-science-shorts.skill` |
| **Hop 3B — Frame (`ProQ`)** *(Production, Repurposing & QA)* | `/cue-creator-production-qa` | Validates `.srt` captions (overlaps, line wrapping, CPS), audits 9-platform repurposing packs (FTC `#ad`, UTMs, anti-copypaste, licenses, file sizes), and signs SHA-256 Delivery Readiness Manifests. | [`content-creator-studio/skills/cue-creator-production-qa/`](content-creator-studio/skills/cue-creator-production-qa/SKILL.md) / `dist/cue-creator-production-qa.skill` |
| **Hop 4 — Beacon (`beacon`)** *(Delivery, Sponsor Ops & Analyst)* | `/cue-creator-delivery-ops` | Re-verifies SHA-256 checksums, enforces sponsor approvals, timezone-aware embargoes & cooldown gaps, pauses at Human Approval Decision Briefs / client email drafts, logs live URLs (`T+24h`/`T+7d`), and feeds postmortems back into Dream Memory. | [`content-creator-studio/skills/cue-creator-delivery-ops/`](content-creator-studio/skills/cue-creator-delivery-ops/SKILL.md) / `dist/cue-creator-delivery-ops.skill` |

See [RESEARCH_CATALOG.md](RESEARCH_CATALOG.md) for the full architecture synthesis and Cue-only skill roadmap.

---

## How to Install in Cue by Manus

### Method 1: Upload Individual `.skill` or `.zip` Files (Fastest)
1. Open **Cue by Manus** / Manus workspace and open the **Skills** tab in the sidebar.
2. Click **`+ Add`** → **Upload a skill**.
3. Drag and drop any `.skill` (or `.zip`) file from `dist/` — or drag an entire unzipped folder from `skills/<skill-name>/` or `content-creator-studio/skills/<skill-name>/`.
4. Trigger in any Cue chat or Routine with `/<skill-name>` (e.g., `/cue-creator-science-shorts` or `/cue-credit-guard`).

### Method 2: Upload a Multi-Skill Pack
- **All 11 Skills**: Upload `dist/cue-by-manus-useful-skills-pack.zip` (or import this GitHub repository via **Skills → + Add → Import from GitHub**).
- **Content Creator Studio Squad Pack (5 Skills)**: Upload `dist/cue-creator-studio-squad-pack.zip`.

### Recommended Skill Chains Inside Cue
- **4-Agent Content Creator Studio + `@BukuCatatanLM` Science Shorts (Group Chat, `--max-hops 3`)**: `/cue-credit-guard` + `/cue-dream-group-orchestrator` orchestrating `Radar`/`Snipy` (`/cue-creator-research-scout`) → `Quill`/`scripter` (`/cue-creator-script-architect`) → `Frame`/`ProQ` (`/cue-creator-science-shorts` Step 3A → `/cue-creator-production-qa` Step 3B) → `Beacon` (`/cue-creator-delivery-ops`) → Dream Memory loop.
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
