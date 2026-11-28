# Cue by Manus — Content Creator Multi-Agent Studio Squad

Four specialized **Cue-by-Manus-only** Agent Skills organized in their own studio folder so Cue can run **4 dedicated agents** inside a single **Cue Multi-Agent Group Chat** across the complete creator production pipeline:

`Radar (Research)` → `Quill (Script & Storyboard)` → `Frame (Production & QA)` → `Beacon (Delivery & Dream Growth Ops)` → `Dream Memory`

Each skill follows the Manus / Agent Skills `SKILL.md` standard (progressive disclosure, strict YAML frontmatter, on-demand `references/`) and ships with a **zero-dependency Python 3 stdlib CLI** built for Cue's cloud Ubuntu sandbox.

---

## Squad Roster & Handoff Pipeline

| Hop & Agent Persona | Skill Folder & Slash Command | Core Responsibility in Cue by Manus | Bundled Sandbox CLI |
|---|---|---|---|
| **Hop 1 — `Radar`** *(Research & Trend Scout)* | [`skills/cue-creator-research-scout/`](skills/cue-creator-research-scout/SKILL.md) (`/cue-creator-research-scout`) | Scores topic velocity vs. saturation, blocks stale or archive-cannibalized angles, gates statistics on primary/reputable URLs, and emits `research_brief.json` + `hop1_verified_facts.json`. | `scripts/research_scout.py` (`score-signals`, `verify-claims`, `build-brief`) |
| **Hop 2 — `Quill`** *(Script & Storyboard Architect)* | [`skills/cue-creator-script-architect/`](skills/cue-creator-script-architect/SKILL.md) (`/cue-creator-script-architect`) | Ranks platform hooks/titles/thumbnails, audits exact WPM runtime math, hook speed, visual cadence, Dream Voice DNA anti-slop rules & Hop 1 `CLM-*` citations, and exports tamper-guarded Markdown storyboards + teleprompters. | `scripts/script_architect.py` (`score-hooks`, `audit-script`, `export-storyboard`) |
| **Hop 3 — `Frame`** *(Production, Subtitles & QA)* | [`skills/cue-creator-production-qa/`](skills/cue-creator-production-qa/SKILL.md) (`/cue-creator-production-qa`) | Validates `.srt` captions (BOM/CRLF, overlaps, line length/count, CPS), audits 9-platform derivative packs (FTC `#ad`, UTMs, anti-copypaste Jaccard overlap, licenses, non-empty media files), and signs SHA-256 `delivery_manifest.json`. | `scripts/production_qa.py` (`validate-srt`, `audit-repurpose`, `build-manifest`) |
| **Hop 4 — `Beacon`** *(Delivery, Sponsor Ops & Analyst)* | [`skills/cue-creator-delivery-ops/`](skills/cue-creator-delivery-ops/SKILL.md) (`/cue-creator-delivery-ops`) | Re-verifies manifest SHA-256 checksums, blocks embargo breaches & same-channel cooldown collisions, pauses at Human-in-the-Loop Publish Decision Briefs & approval-gated client/sponsor emails (tracking revision scope), logs live URLs (`T+24h`/`T+7d`), and feeds postmortems into Dream Memory. | `scripts/delivery_ops.py` (`stage-release`, `build-client-pack`, `log-delivery`, `postmortem-to-dream`) |

---

## Multi-Agent Group Chat Wiring

1. Create 4 named agents in **Cue by Manus**: **`Radar`**, **`Quill`**, **`Frame`**, and **`Beacon`**, and add all 4 to one **Cue Multi-Agent Group Chat**.
2. Upload each agent's skill folder from `content-creator-studio/skills/<skill-name>/` (or its packaged `dist/<skill-name>.skill` / `dist/cue-creator-studio-squad-pack.zip`).
3. Also enable the two shared guardrails from the root [`../skills/`](../skills/) folder on all 4 agents:
   - [`cue-dream-group-orchestrator`](../skills/cue-dream-group-orchestrator/SKILL.md) (`--max-hops 3` signed handoff packets + Dream Memory consolidation)
   - [`cue-credit-guard`](../skills/cue-credit-guard/SKILL.md) (shared step/retry/credit caps + on-disk artifact evidence gate)
4. Mention `@Radar` with your niche, target audience, or sponsor brief to start the 4-hop chain. Beacon enforces a **hard human approval pause** before any external publish or client/sponsor email is sent.

---

## Build Packages & Run Automated Verification

From the repository root:

```bash
uv run python -B scripts/package_and_validate.py
uv run python -B -m unittest discover -s tests -v
```

This validates all 10 skills (6 core skills in `skills/` + 4 creator studio skills in `content-creator-studio/skills/`), generates individual `.skill`/`.zip` files plus `dist/cue-creator-studio-squad-pack.zip`, and executes the full 4-agent end-to-end integration test in [`../tests/test_creator_squad.py`](../tests/test_creator_squad.py).
