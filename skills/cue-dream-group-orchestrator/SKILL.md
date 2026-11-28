---
name: cue-dream-group-orchestrator
description: >-
  Cue by Manus Multi-Agent Group Chat handoff protocol and Dream Memory
  consolidation curator. Use exclusively in Cue by Manus when coordinating
  multiple specialized Cue agents in a Group Chat (Researcher -> Auditor ->
  Executor) to prevent agent-to-agent ping-pong loops and hearsay handoffs, or
  when running post-session Dream memory updates without preference
  contradictions or context bloat.
license: MIT
compatibility: >-
  Cue by Manus (cue.im / Manus 2.0 Multi-Agent Group Chats + persistent Memory
  & Dream engine; Python 3 stdlib only).
metadata:
  target_platform: "Cue by Manus"
  version: "1.0.0"
  cue_primitives: "multi-agent-group-chat, memory-and-dream, agent-personas"
---

# Cue Dream & Group Orchestrator

## Overview

Makes **Cue by Manus's** two most advanced capabilities — **Multi-Agent Group Chats** and **Memory & Dream** — actually disciplined and predictable:
1. **Zero-Ping-Pong Group Chat Handoffs**: Replaces chatty back-and-forth between Cue agents with integrity-hashed JSON handoff packets (`create-handoff` / `validate-handoff`) enforcing hop limits, remaining credit budgets, TTL expiry, and mandatory evidence links on every fact.
2. **Deterministic Dream Memory Hygiene**: Consolidates post-session user insights into `memory/user_profile.json` (`dream-consolidate`) by filtering low-confidence noise, deduplicating confirmed habits, deprecating superseded rules when the user changes their mind, and pruning stale episodic logs.
3. **Lightweight Session Startup Context**: Exports a compact `<300`-token semantic profile snapshot (`export-context`) so every Cue agent starts personalized without drowning its context window.

## Dependencies

- Pair with `/cue-credit-guard` so each agent in a Cue Group Chat operates inside the shared `credits_remaining` envelope.
- Composes with `/cue-call-and-email-ops` and `/cue-wallet-deal-sniper` as specialist Group Chat worker roles.

## Quick Start

```bash
# 1. Agent A (Researcher) creates a signed, evidence-backed handoff for Agent B (Auditor)
python3 scripts/dream_swarm.py create-handoff \
  --from-agent "Scout-Researcher" \
  --to-agent "Audit-Concierge" \
  --task-id "kyoto-offsite-q3" \
  --objective "Audit 3 venue quotes and verify classroom seating >= 24" \
  --facts-file /sandbox/workspace/verified_facts.json \
  --open-risks "Venue B has not confirmed AV fee in writing" \
  --hop 1 \
  --max-hops 3 \
  --credits-remaining 22.5 \
  --ttl-minutes 120 \
  --output /sandbox/workspace/handoff_01.json

# 2. Agent B validates the handoff BEFORE spending a single credit (exit 2 = reject)
python3 scripts/dream_swarm.py validate-handoff \
  --packet /sandbox/workspace/handoff_01.json \
  --output /sandbox/workspace/handoff_check.json

# 3. Post-session Dream consolidation into persistent semantic user profile
python3 scripts/dream_swarm.py dream-consolidate \
  --profile /sandbox/workspace/memory/user_profile.json \
  --insights-file /sandbox/workspace/session_insights.json \
  --min-confidence 0.75 \
  --max-episodic-days 30 \
  --output /sandbox/workspace/dream_diff.json

# 4. Export compact startup context card for the next Cue session
python3 scripts/dream_swarm.py export-context \
  --profile /sandbox/workspace/memory/user_profile.json \
  --max-facts 12 \
  --output /sandbox/workspace/memory/startup_context.md
```

## Workflow & Guardrails

### 1. Cue Multi-Agent Group Chat Protocol
Use strict 3-role squads (blueprints in `references/group-chat-roles-and-dream-rules.md`):
- **Hop 1 — Researcher**: Gathers raw options, screenshots, and URLs. Runs `create-handoff` with every claim backed by `evidence`.
- **Hop 2 — Auditor / Verifier**: Runs `validate-handoff` first. If exit code is `2`, rejects the handoff back once with exact missing fields — never burns credits guessing. Audits math/fees/constraints and passes verified shortlist to Hop 3.
- **Hop 3 — Executor / Concierge**: Stages Cue Wallet checkout or outbound call/email brief and pauses for human approval. Never bounces back to Hop 1 beyond `--max-hops`.

### 2. Post-Session "Dream" Consolidation
At the end of any meaningful task (or overnight Routine):
1. Extract atomic candidate insights (`category`, `key`, `value`, `confidence`, `source_event`) into `session_insights.json`.
2. Run `dream-consolidate` with `--min-confidence 0.75`.
3. Never delete superseded rules silently: `dream-consolidate` moves overwritten preferences into `deprecated_facts` with timestamps so the user can inspect or revert them.
4. Run `export-context` so the next Cue session injects only high-confidence semantic rules, never raw session transcripts.

## Utility Scripts

| Subcommand | Purpose | Exit Codes |
|---|---|---|
| `create-handoff` | Build SHA-256-stamped inter-agent handoff packet enforcing hops, credits, and evidence. | `0` ok, `2` guardrail block, `1` bad input |
| `validate-handoff` | Verify digest, TTL, hop limit, budget, and fact evidence before receiving agent runs. | `0` valid, `2` rejected, `1` error |
| `dream-consolidate` | Merge session insights with dedupe, conflict deprecation, and episodic pruning. | `0` ok, `1` error |
| `export-context` | Render compact startup profile card sorted by confidence & confirmations. | `0` ok, `1` error |

## Progressive Disclosure

- Read `references/group-chat-roles-and-dream-rules.md` for ready-to-use 3-agent Cue Group Chat blueprints and Dream confidence scoring guidelines.

## Common Mistakes

1. **Letting Cue Group Chat agents reply conversationally without a handoff file**: Freeform group chatter causes infinite "Thanks, passing back to you!" loops that drain credits fast.
2. **Storing conflicting user preferences side by side**: Always use normalized `(category, key)` pairs so `dream-consolidate` cleanly deprecates outdated rules when user habits change.
3. **Injecting raw episodic transcripts at session start**: Load only `export-context` output (<300 tokens); query `episodic_index` only when the user explicitly asks about a past task.
