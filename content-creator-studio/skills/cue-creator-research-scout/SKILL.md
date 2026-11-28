---
name: cue-creator-research-scout
description: >-
  Cue by Manus Content Creator Research & Trend Scout skill (Agent 1: Radar).
  Use exclusively in Cue by Manus when scanning niches via scheduled Routines
  or browser automation, scoring trend opportunity vs. saturation, preventing
  duplicate topic cannibalization against a creator's archive, verifying stats
  with primary sources, and emitting SHA-256-ready handoff facts for Hop 2
  scriptwriters in a Cue Multi-Agent Content Studio Group Chat.
license: MIT
compatibility: >-
  Cue by Manus (cue.im / Manus 2.0 Cloud Sandbox, Scheduled Browser Routines,
  Multi-Agent Group Chats, and Dream Memory; Python 3 stdlib only).
metadata:
  target_platform: "Cue by Manus"
  version: "1.0.0"
  agent_role: "Hop 1 — Radar (Research & Trend Scout)"
  pipeline_stage: "1-research"
  cue_primitives: "routines, browser-sandbox, multi-agent-group-chat, memory-and-dream"
---

# Cue Creator Research Scout (Agent 1: Radar)

## Overview

Turns a **Cue by Manus** agent into **Radar**, a disciplined Hop 1 **Content Research & Trend Scout** that feeds verified, high-opportunity ideas to your scriptwriting agent without wasting Cue credits on stale hype or hallucinated stats:
1. **Opportunity-vs-Saturation Scoring (`score-signals`)**: Ranks scraped trend and competitor signals using transparent weighted math (`velocity`, `audience_fit`, `novelty`, inverse `saturation`, and `freshness`), removes duplicate URLs/titles, and blocks topics overlapping the creator's already-published archive.
2. **Primary-Source Fact Gate (`verify-claims`)**: Blocks any research dossier containing unverified claims, missing URLs, stale citations, or statistics backed only by random forum chatter (exit code `2`).
3. **Hop 1 → Hop 2 Handoff Emitter (`build-brief`)**: Compiles a structured Research Brief (JSON + optional Markdown) and automatically generates a `/cue-dream-group-orchestrator`-compatible `verified_facts.json` for Agent 2 (**Quill** — `/cue-creator-script-architect`).

## Dependencies

- Run `/cue-credit-guard` before browser trend polling to cap page loads and credits.
- Hand off the generated `verified_facts.json` to Agent 2 (`/cue-creator-script-architect`) via `/cue-dream-group-orchestrator create-handoff --hop 1 --max-hops 3`.
- Load creator niche pillars and past winners from Dream Memory (`/cue-dream-group-orchestrator export-context`) before scoring signals.

## Quick Start

```bash
# 1. Score scraped trend signals against freshness, saturation, and creator archive
python3 scripts/research_scout.py score-signals \
  --signals-file /sandbox/workspace/raw_signals.json \
  --history-file /sandbox/workspace/published_archive.json \
  --max-age-days 14 \
  --min-score 65 \
  --top-n 5 \
  --output /sandbox/workspace/shortlist.json

# 2. Enforce primary/reputable source verification on every research claim (exit 2 = blocked)
python3 scripts/research_scout.py verify-claims \
  --claims-file /sandbox/workspace/draft_claims.json \
  --max-source-age-days 180 \
  --require-primary-for-stats \
  --output /sandbox/workspace/verified_claims.json

# 3. Compile Research Brief + emit Hop 1 -> Hop 2 handoff facts for Quill
python3 scripts/research_scout.py build-brief \
  --topic-id "sig_ai_workflows" \
  --shortlist-file /sandbox/workspace/shortlist.json \
  --verified-claims-file /sandbox/workspace/verified_claims.json \
  --target-audience "Solo YouTube & TikTok creators scaling output without burnout" \
  --primary-format long_video \
  --angle "Show exact 4-agent pipeline numbers instead of vague AI hype" \
  --output /sandbox/workspace/research_brief.json \
  --markdown-output /sandbox/workspace/research_brief.md \
  --handoff-facts-output /sandbox/workspace/hop1_verified_facts.json
```

## Workflow & Guardrails

### 1. Cue Routine Polling & Browser Budget Discipline
- Configure Radar on a recurring Cue Routine (e.g., Monday/Thursday 07:00 local time) to collect signals across 3–5 niche sources (YouTube breakout channels, TikTok/Reels search suggestions, Reddit/Hacker News pain points, official product release notes).
- Never exceed `8` browser loads per scan (enforce via `/cue-credit-guard`).
- Respect site rate limits (minimum 1–2 seconds between requests, exponential backoff on HTTP 429; pause immediately on CAPTCHA/login gates per Cue Inviolable Law 4).

### 2. Deterministic Scoring & Anti-Cannibalization (`score-signals`)
1. Normalize every candidate signal into JSON with mandatory `source_url`, `published_at`, and `0–100` rubric scores (rubric in `references/research-sources-and-scoring-rubric.md`).
2. Always pass `--history-file` containing the creator's last 90–180 days of published titles/tags so Radar never pitches a topic the creator already covered.
3. Require explicit `--top-n`, `--max-age-days`, and `--min-score` so caps are never hidden.

### 3. Zero-Hallucination Fact Gate (`verify-claims`)
1. Every number, study, benchmark, pricing figure, or quote must enter `draft_claims.json` with a live `http(s)://` URL, `source_tier` (`primary|reputable|community|unverified`), `quote_or_stat`, and `retrieved_at`.
2. Always pass `--require-primary-for-stats`. If `verify-claims` returns exit code `2` (`RESEARCH_GATE_BLOCKED`), replace or drop every blocked claim before running `build-brief`.

### 4. Structured Group Chat Handoff to Agent 2 (`Quill`)
1. Run `build-brief` to create `research_brief.json` and `hop1_verified_facts.json`.
2. In your Cue Multi-Agent Group Chat, invoke `/cue-dream-group-orchestrator create-handoff` with `--from-agent "Radar-Scout" --to-agent "Quill-Script" --hop 1 --max-hops 3 --facts-file /sandbox/workspace/hop1_verified_facts.json`.
3. Never paste raw scraped articles or full browser dumps into Group Chat—pass only the signed handoff packet and brief path.

## Utility Scripts

All commands write full structured output to `--output` and keep stdout to one status line.

| Subcommand | Purpose | Exit Codes |
|---|---|---|
| `score-signals` | Dedupe, anti-cannibalize, and rank trend signals by weighted Opportunity Score. | `0` ok, `1` bad input |
| `verify-claims` | Gate factual claims on URL validity, source tier, freshness, and primary-source stats. | `0` verified, `2` blocked, `1` error |
| `build-brief` | Assemble Research Brief (JSON + optional MD) and Hop 1→2 `verified_facts.json`. | `0` ok, `2` blocked/unverified, `1` error |

## Progressive Disclosure

- Read `references/research-sources-and-scoring-rubric.md` for the `0–100` signal scoring rubric, source credibility tiers (Tier A–D), sample JSON schemas, and Radar's ready-to-use `cue-agent.config.yaml` persona definition.

## Common Mistakes

1. **Passing unverified forum rumors as "stats"**: Always run `verify-claims --require-primary-for-stats`; `community` sources work for audience pain quotes, never for factual statistics.
2. **Pitching topics already published last month**: Omitting `--history-file` causes Radar to recycle the creator's own top-performing keywords instead of finding fresh angles.
3. **Dumping 20 raw links into Group Chat for the scriptwriter**: Always collapse research into `build-brief` + a Hop 1 handoff packet so Quill starts with grounded `claim_id` references and zero context bloat.
