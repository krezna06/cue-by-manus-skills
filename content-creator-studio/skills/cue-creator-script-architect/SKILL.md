---
name: cue-creator-script-architect
description: >-
  Cue by Manus Content Creator Script, Hook & Storyboard Architect skill
  (Agent 2: Quill). Use exclusively in Cue by Manus when turning a Hop 1
  Research Brief into platform-tuned hooks, timed video/audio/written scripts,
  Voice DNA anti-slop audits, citation-grounded fact checks, and shot-by-shot
  storyboards with Hop 2 -> Hop 3 handoff facts for a Cue Multi-Agent Content
  Studio Group Chat.
license: MIT
compatibility: >-
  Cue by Manus (cue.im / Manus 2.0 Cloud Sandbox, Multi-Agent Group Chats, and
  Dream Memory Voice DNA; Python 3 stdlib only).
metadata:
  target_platform: "Cue by Manus"
  version: "1.0.0"
  agent_role: "Hop 2 — Quill (Script & Storyboard Architect)"
  pipeline_stage: "2-script-and-storyboard"
  cue_primitives: "multi-agent-group-chat, memory-and-dream, cloud-sandbox"
---

# Cue Creator Script Architect (Agent 2: Quill)

## Overview

Turns a **Cue by Manus** agent into **Quill**, a Hop 2 **Script, Hook & Storyboard Architect** that converts verified research into tight, shoot-ready scripts while preventing LLM pacing drift, AI-slop clichés, and ungrounded statistics:
1. **Platform Hook & Title Ranker (`score-hooks`)**: Scores 3+ hook/title/thumbnail variants against mobile truncation caps, word-count windows, specificity/curiosity triggers, and anti-slop cliché filters.
2. **Deterministic Pacing, Voice DNA & Fact-Grounding Gate (`audit-script`)**: Computes exact spoken runtime at `--wpm`, enforces opening-hook speed (`--max-hook-secs`), flags visual pacing stalls (`--max-monologue-secs`), enforces Creator Voice DNA banned phrases from Dream Memory, and blocks any statistic not grounded in a verified `claim_id` from Hop 1 (`--research-brief`, exit code `2`).
3. **Production Storyboard & Hop 2 → Hop 3 Handoff (`export-storyboard`)**: Refuses to export unless `audit-script` passed, then generates a timecoded shot-by-shot Markdown Storyboard + Teleprompter plus `/cue-dream-group-orchestrator`-compatible `verified_facts.json` for Agent 3 (**Frame** — `/cue-creator-production-qa`).

## Dependencies

- Validate Agent 1's (**Radar**) Hop 1 handoff FIRST via `/cue-dream-group-orchestrator validate-handoff` before spending credits drafting.
- Consumes `research_brief.json` produced by `/cue-creator-research-scout build-brief`.
- Loads Creator Voice DNA rules from Dream Memory (`/cue-dream-group-orchestrator export-context` + `voice_rules.json`).
- Hands off `hop2_verified_facts.json` to Agent 3 (`/cue-creator-production-qa`) via `/cue-dream-group-orchestrator create-handoff --hop 2 --max-hops 3`.

## Quick Start

```bash
# 1. Rank candidate hooks, titles, and thumbnail overlays before drafting
python3 scripts/script_architect.py score-hooks \
  --hooks-file /sandbox/workspace/hook_candidates.json \
  --platform youtube_long \
  --voice-rules-file /sandbox/workspace/memory/voice_rules.json \
  --top-n 3 \
  --output /sandbox/workspace/ranked_hooks.json

# 2. Audit script pacing, hook speed, visual cadence, Voice DNA, and Hop 1 citations (exit 2 = blocked)
python3 scripts/script_architect.py audit-script \
  --script-file /sandbox/workspace/script_draft.json \
  --research-brief /sandbox/workspace/research_brief.json \
  --voice-rules-file /sandbox/workspace/memory/voice_rules.json \
  --wpm 150 \
  --tolerance-pct 15 \
  --max-hook-secs 15 \
  --max-monologue-secs 25 \
  --output /sandbox/workspace/script_audit.json

# 3. Export shot-by-shot Storyboard + Teleprompter and Hop 2 -> Hop 3 handoff facts
python3 scripts/script_architect.py export-storyboard \
  --script-file /sandbox/workspace/script_draft.json \
  --audit-file /sandbox/workspace/script_audit.json \
  --output /sandbox/workspace/storyboard.md \
  --handoff-facts-output /sandbox/workspace/hop2_verified_facts.json
```

## Workflow & Guardrails

### 1. Gate Entry on Hop 1 Handoff Validation
Before writing a single line of script in a Cue Group Chat:
1. Run `/cue-dream-group-orchestrator validate-handoff` on Radar's Hop 1 packet.
2. If exit code is `2`, reject once with missing evidence fields—never invent claims to fill gaps.

### 2. Hook-First Selection (`score-hooks`)
1. Draft at least 3–5 distinct hook angles (contrarian data, failure story, direct demonstration) with paired titles and 2–4 word thumbnail texts.
2. Run `score-hooks` for the target platform so titles never truncate awkwardly on mobile and AI-slop openers ("In today's fast-paced...") are eliminated immediately.

### 3. Strict Script Audit Loop (`audit-script`)
1. Structure the script as JSON sections (`hook`, `setup`, `body`, `proof`, `pattern_interrupt`, `cta`) with `visual_cue`, `on_screen_text`, and `cited_claim_ids` referencing Hop 1 `claim_id` values.
2. Run `audit-script` with `--research-brief` and `--voice-rules-file`.
3. **Exit code `2` (`SCRIPT_AUDIT_FAILED`)**: Fix every blocking issue (tighten runtime, speed up hook, add B-roll visual cues, replace banned clichés, or cite/remove ungrounded numbers) and re-run—never exceed 2 rewrite iterations without checking `/cue-credit-guard`.

### 4. Export Storyboard & Hand Off to Agent 3 (`Frame`)
1. Run `export-storyboard` to generate `storyboard.md` and `hop2_verified_facts.json`.
2. Hand off in Cue Group Chat via `/cue-dream-group-orchestrator create-handoff --from-agent "Quill-Script" --to-agent "Frame-ProdQA" --hop 2 --max-hops 3 --facts-file /sandbox/workspace/hop2_verified_facts.json`.

## Utility Scripts

All commands write full structured output to `--output` and keep stdout to one status line.

| Subcommand | Purpose | Exit Codes |
|---|---|---|
| `score-hooks` | Rank hook/title/thumbnail variants on platform caps, specificity, tension, and anti-slop rules. | `0` ok, `1` bad input |
| `audit-script` | Audit exact WPM runtime, hook speed, visual pacing, Voice DNA, and Hop 1 claim grounding. | `0` passed, `2` failed gate, `1` error |
| `export-storyboard` | Render timecoded Markdown Storyboard + Teleprompter and Hop 2→3 `verified_facts.json`. | `0` ok, `2` unaudited/mismatch, `1` error |

## Progressive Disclosure

- Read `references/scripting-frameworks-and-voice-dna.md` for platform WPM/timing benchmarks, retention frameworks, Voice DNA JSON templates, and Quill's `cue-agent.config.yaml` persona definition.

## Common Mistakes

1. **Estimating video duration by vibes**: LLMs routinely write 250-word "45-second" Shorts (~100s spoken); always enforce exact `audit-script --wpm` checks.
2. **Smuggling unsourced stats into the hook**: Any percentage, dollar figure, or multiplier added during scripting MUST link to a verified `claim_id` from Hop 1 or be removed.
3. **Exporting prose without visual beat cues**: Leaving `visual_cue` blank forces the editor or Hop 3 production agent to guess B-roll and ruins retention during long monologues.
