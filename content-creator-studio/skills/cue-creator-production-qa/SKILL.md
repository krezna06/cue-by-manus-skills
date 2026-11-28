---
name: cue-creator-production-qa
description: >-
  Cue by Manus Content Creator Asset Production, Multi-Platform Repurposing &
  QA Gate skill (Agent 3: Frame). Use exclusively in Cue by Manus when
  validating SRT subtitle timing and reading speed, auditing multi-platform
  repurposing packs (YouTube, Shorts/TikTok/Reels, X, LinkedIn, Newsletter)
  for character/hashtag/UTM/FTC-disclosure/copy-paste compliance, and building
  SHA-256 Delivery Readiness Manifests for Hop 4 delivery in a Cue Multi-Agent
  Content Studio Group Chat.
license: MIT
compatibility: >-
  Cue by Manus (cue.im / Manus 2.0 Cloud Ubuntu Sandbox + Multi-Agent Group
  Chats; Python 3 stdlib only, streaming SHA-256 for large media files).
metadata:
  target_platform: "Cue by Manus"
  version: "1.0.0"
  agent_role: "Hop 3 — Frame (Production, Repurposing & QA Director)"
  pipeline_stage: "3-production-and-qa"
  cue_primitives: "cloud-sandbox, multi-agent-group-chat, artifacts"
---

# Cue Creator Production & QA Gate (Agent 3: Frame)

## Overview

Turns a **Cue by Manus** agent into **Frame**, a Hop 3 **Asset Production, Multi-Platform Repurposing & QA Director** that catches broken captions, copy-paste platform slop, missing `#ad` disclosures, broken UTM links, and missing files BEFORE anything reaches publishing or a client:
1. **Strict SRT Caption QA (`validate-srt`)**: Parses real `.srt` subtitle files and catches non-sequential indices, inverted/overlapping timecodes, mobile line-wrap overflows (`--max-line-chars`), multi-line stacks (`--max-lines`), and unreadable reading speeds (`--max-cps`, exit code `2`).
2. **Multi-Platform Repurposing & Compliance Gate (`audit-repurpose`)**: Enforces hard platform specs across 9 channel types (`youtube_long`, `youtube_shorts`, `tiktok`, `instagram_reels`, `instagram_carousel`, `x_post`, `x_thread`, `linkedin_post`, `newsletter`), requires FTC sponsorship disclosures when `sponsored: true`, validates CTA URLs & UTM tags (`--require-utm`), flags lazy cross-platform copy-paste (`--max-copy-overlap`), checks music/stock license clearance, and verifies on-disk media files (`--verify-files`).
3. **Tamper-Evident Delivery Manifest & Hop 3 → Hop 4 Handoff (`build-manifest`)**: Computes streaming SHA-256 checksums for every media asset on disk, signs the manifest with a canonical `manifest_digest`, and emits `/cue-dream-group-orchestrator`-compatible `verified_facts.json` for Agent 4 (**Beacon** — `/cue-creator-delivery-ops`).

## Dependencies

- Validate Agent 2's (**Quill**) Hop 2 handoff FIRST via `/cue-dream-group-orchestrator validate-handoff`.
- Pair with `/cue-credit-guard` when generating thumbnails, captions, or derivative drafts inside Cue's sandbox.
- Hands off `delivery_manifest.json` and `hop3_verified_facts.json` to Agent 4 (`/cue-creator-delivery-ops`) via `/cue-dream-group-orchestrator create-handoff --hop 3 --max-hops 3`.

## Quick Start

```bash
# 1. Validate exported .srt captions for timecode overlaps, line length, and reading speed (exit 2 = blocked)
python3 scripts/production_qa.py validate-srt \
  --srt-file /sandbox/workspace/artifacts/main_cut.srt \
  --max-line-chars 42 \
  --max-lines 2 \
  --max-cps 20 \
  --output /sandbox/workspace/srt_qa.json

# 2. Audit full multi-platform repurposing pack, FTC disclosures, UTMs, and media files on disk
python3 scripts/production_qa.py audit-repurpose \
  --pack-file /sandbox/workspace/repurpose_pack.json \
  --max-copy-overlap 0.85 \
  --require-utm \
  --verify-files \
  --output /sandbox/workspace/repurpose_qa.json

# 3. Build SHA-256 Delivery Readiness Manifest + Hop 3 -> Hop 4 handoff facts for Beacon
python3 scripts/production_qa.py build-manifest \
  --pack-file /sandbox/workspace/repurpose_pack.json \
  --qa-report /sandbox/workspace/repurpose_qa.json \
  --srt-reports /sandbox/workspace/srt_qa.json \
  --output /sandbox/workspace/delivery_manifest.json \
  --handoff-facts-output /sandbox/workspace/hop3_verified_facts.json
```

## Workflow & Guardrails

### 1. Gate Entry on Hop 2 Storyboard Handoff
1. Run `/cue-dream-group-orchestrator validate-handoff` on Quill's Hop 2 packet before building platform derivatives or QA checks.
2. Confirm every asset created in `/sandbox/workspace/artifacts/` maps cleanly to a shot or derivative in the approved storyboard.

### 2. Repurpose Native-First, Never Copy-Paste (`audit-repurpose`)
1. Atomize the pillar piece into channel-native derivatives (spec limits in `references/platform-specs-and-qa-checklist.md`).
2. Always run `audit-repurpose --require-utm --verify-files`.
3. **Exit code `2` (`REPURPOSE_QA_BLOCKED`)**: Fix every blocking issue—missing `#ad` / `Paid partnership` disclosure on sponsored packs, X thread tweet >280 chars, duplicate hashtags, verbatim cross-platform copy-paste, uncleared media license (`license_cleared: false`), or 0-byte/missing media files.

### 3. Caption QA (`validate-srt`)
1. Run `validate-srt` on every subtitle export (`--max-line-chars 42 --max-lines 2 --max-cps 20` for YouTube landscape; `--max-line-chars 28 --max-lines 2 --max-cps 22` for vertical Shorts/TikTok/Reels safe zones).
2. Fix any overlapping cues or fast reading bursts before packaging.

### 4. Sign Delivery Manifest & Hand Off to Agent 4 (`Beacon`)
1. Run `build-manifest` passing `--qa-report` and any `--srt-reports`. It streams SHA-256 hashes of every referenced media file and refuses to pass if any QA gate failed or any file is missing/empty.
2. Hand off in Cue Group Chat via `/cue-dream-group-orchestrator create-handoff --from-agent "Frame-ProdQA" --to-agent "Beacon-Delivery" --hop 3 --max-hops 3 --facts-file /sandbox/workspace/hop3_verified_facts.json`.

## Utility Scripts

All commands write full structured output to `--output` and keep stdout to one status line.

| Subcommand | Purpose | Exit Codes |
|---|---|---|
| `validate-srt` | Validate `.srt` syntax, sequential indices, zero overlaps, line/wrap caps, and CPS speed. | `0` clean, `2` QA blocked, `1` error |
| `audit-repurpose` | Enforce 9-platform limits, FTC disclosures, UTMs, anti-copypaste, licenses, and file checks. | `0` passed, `2` QA blocked, `1` error |
| `build-manifest` | Stream SHA-256 file hashes, sign canonical `manifest_digest`, and emit Hop 3→4 facts. | `0` ready, `2` blocked, `1` error |

## Progressive Disclosure

- Read `references/platform-specs-and-qa-checklist.md` for exact channel character/hashtag/file-size limits, vertical safe-zone rules, FTC compliance checklist, sample `repurpose_pack.json`, and Frame's `cue-agent.config.yaml` persona definition.

## Common Mistakes

1. **Shipping sponsored posts without explicit disclosure**: Omitting `#ad` or `Paid partnership` on even one derivative (like an X teaser or newsletter blurb) violates FTC rules; `audit-repurpose` checks every derivative when `sponsored: true`.
2. **Skipping `--verify-files` before handoff**: Checking copy alone lets missing thumbnails or 0-byte failed renders slip to Hop 4 delivery.
3. **Editing a media file AFTER running `build-manifest`**: Agent 4 (`delivery_ops.py stage-release --verify-checksums`) re-hashes every file and blocks tampered or re-rendered assets until `build-manifest` is re-run.
