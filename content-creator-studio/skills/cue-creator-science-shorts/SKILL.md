---
name: cue-creator-science-shorts
description: >-
  Cue by Manus Indonesian Everyday-Science YouTube Shorts Production Studio
  skill modeled on @BukuCatatanLM. Use exclusively in Cue by Manus when
  producing peer-reviewed, anti-clickbait 9:16 (1080x1920, 25fps, -16 LUFS)
  science Shorts across dark_blueprint, cream_cards, and hybrid_overlay visual
  modes with epistemic honesty labels, y=74%-85% safe-zone captions, calm
  Indonesian TTS or user voiceover, and 1:1 ProQ/Beacon squad packaging.
license: MIT
compatibility: >-
  Cue by Manus (cue.im / Manus 2.0 Cloud Ubuntu Sandbox, Multi-Agent Group
  Chats, and Dream Memory; Python 3 stdlib CLI invoking optional ffmpeg,
  rsvg-convert/chromium, and edge-tts via subprocess).
metadata:
  target_platform: "Cue by Manus"
  version: "1.0.0"
  agent_role: "Step 3A on ProQ (or 5th Agent: Visualist) — Science Shorts Studio"
  pipeline_stage: "3a-science-shorts-production"
  cue_primitives: "cloud-sandbox, multi-agent-group-chat, artifacts, memory-and-dream"
---

# Cue Creator Science Shorts Studio (`@BukuCatatanLM` Style)

## Overview

Turns a **Cue by Manus** agent into a deterministic **Indonesian Everyday-Science YouTube Shorts Studio** faithful to `@BukuCatatanLM`'s audited Gen 2 craft—attaching cleanly onto **`ProQ`** (Step 3A -> `production_qa.py` Step 3B, keeping `--max-hops 3` across your 4 live agents `Snipy`, `scripter`, `ProQ`, `beacon`), running as a dedicated 5th agent (`--max-hops 4`), or running standalone:
1. **Channel DNA & Epistemic Gate (`plan-episode`)**: Validates calm Indonesian cadence (`105-151 WPM`, ideal `115-145 WPM`), `compact` (`32-39s` / `68-80` words) vs. `deep` (`50-60s` / `86-112` words) Shorts caps (`<= 60s`), blocks clickbait, requires peer-reviewed primary/reputable URLs + explicit `scope_boundary`, assigns standard epistemic honesty labels (`Skema:`, `Ilustrasi:`, `ILUSTRASI SKEMA`, `ILUSTRASI KONSEPTUAL`, `SKEMATIS`), formats the Gen 2 3-block YouTube description + 8-11 Indonesian SEO keywords, and signs tamper-evident `episode_blueprint.json`.
2. **Safe-Zone Caption Engine (`build-captions`)**: Emits `ProQ`-ready `.srt` (`<=28` chars/line, `<=2` lines, `<=22` CPS, zero overlaps) plus styled `1080x1920` `.ass` locked strictly inside `y=74%-85%` (`1421-1632 px`, right margin `140px`)—with optional `--subtitle-sync-file` (`.srt`/`.vtt` from `edge-tts`/Whisper) or `--audio-duration-secs` resync.
3. **3-Mode Vector Slide Renderer (`render-slides`)**: Builds well-formed `1080x1920` SVG diagrams (`process_flow`, `comparison_split`, `molecular_grid`, `metric_callout`, `layers_cutaway`, `caveat_summary`), optional Cover & Subscribe Outro cards, `//BukuCatatanLM` watermark, and optional PNG rasterization (`rsvg-convert` or headless `chromium`) across `dark_blueprint`, `cream_cards`, and `hybrid_overlay`.
4. **FFmpeg & Audio Composer (`render-video`)**: Composes `1080x1920`, `25 fps`, H.264 `yuv420p`, AAC 48kHz stereo, `-16 LUFS` loudnorm `.mp4` from user/external Indonesian audio (`--audio-file`), Cue sandbox neural TTS (`edge-tts` `id-ID-ArdiNeural` / `id-ID-GadisNeural`), or `--silent-preview`, with optional `--sync-slides-to-audio`, subtle ambient bed, and `--dry-run` planning.
5. **Zero-Glue Squad Packager (`build-studio-pack`)**: Outputs `repurpose_pack.json` ready for **`ProQ`** (`production_qa.py`), `release_schedule.json` for **`beacon`** (`delivery_ops.py`), YouTube Studio metadata (`Category: Education`, `20:00 WIB / 13:00 UTC`), and optional Hop `verified_facts.json`.

## Dependencies

- Run `/cue-credit-guard` before batch slide/video renders to cap sandbox steps and retries.
- **Upstream `Snipy` (`/cue-creator-research-scout`) overrides**: For foundational peer-reviewed papers (DOIs, PubMed/PMC, Nature, PNAS, ScienceDirect), run `verify-claims --max-source-age-days 25000 --require-primary-for-stats` (or omit `published_at` while keeping recent `retrieved_at`) and `score-signals --max-age-days 365`.
- **Upstream `scripter` (`/cue-creator-script-architect`) overrides**: Run `audit-script --wpm 130 --tolerance-pct 15 --max-hook-secs 5 --max-monologue-secs 12` with Indonesian Voice DNA rules (in `references/bukucatatanlm-channel-dna-and-production-playbook.md`), mapping the closing scope caveat / soft viewer prompt to `role="cta"`.
- **Downstream `ProQ` (`/cue-creator-production-qa`) & `beacon` (`/cue-creator-delivery-ops`)**: Feed outputs directly into `production_qa.py validate-srt` -> `audit-repurpose --verify-files` -> `build-manifest` -> `delivery_ops.py stage-release --verify-checksums`.

## Quick Start

```bash
# 0. Inspect Cue Ubuntu sandbox binaries (ffmpeg, rsvg-convert/chromium, edge-tts)
python3 scripts/science_shorts_studio.py doctor \
  --output /sandbox/workspace/sandbox_doctor.json

# 1. Compile and audit tamper-evident @BukuCatatanLM episode blueprint (exit 2 = blocked)
python3 scripts/science_shorts_studio.py plan-episode \
  --script-file /sandbox/workspace/script_draft.json \
  --audit-file /sandbox/workspace/script_audit.json \
  --research-brief /sandbox/workspace/research_brief.json \
  --episode-spec /sandbox/workspace/episode_spec.json \
  --visual-mode dark_blueprint \
  --wpm 130 \
  --output /sandbox/workspace/episode_blueprint.json \
  --markdown-output /sandbox/workspace/episode_storyboard.md

# 2. Build ProQ-compliant .srt + y=74%-85% safe-zone .ass captions
python3 scripts/science_shorts_studio.py build-captions \
  --blueprint /sandbox/workspace/episode_blueprint.json \
  --max-line-chars 28 \
  --max-lines 2 \
  --max-cps 22 \
  --output /sandbox/workspace/out/ep.srt \
  --ass-output /sandbox/workspace/out/ep.ass \
  --report-output /sandbox/workspace/caption_report.json

# 3. Render 1080x1920 vector SVG slides (+ PNG rasterization in Cue Ubuntu sandbox)
python3 scripts/science_shorts_studio.py render-slides \
  --blueprint /sandbox/workspace/episode_blueprint.json \
  --output-dir /sandbox/workspace/slides \
  --rasterize \
  --output /sandbox/workspace/slides_manifest.json

# 4. Compose 1080x1920 25fps -16 LUFS Short MP4 (use --audio-file OR edge-tts; add --dry-run to preview plan)
python3 scripts/science_shorts_studio.py render-video \
  --blueprint /sandbox/workspace/episode_blueprint.json \
  --slides-manifest /sandbox/workspace/slides_manifest.json \
  --captions-file /sandbox/workspace/out/ep.ass \
  --tts-engine edge-tts \
  --tts-voice id-ID-ArdiNeural \
  --tts-rate=-6% \
  --target-lufs -16.0 \
  --fps 25 \
  --video-output /sandbox/workspace/out/ep_short.mp4 \
  --output /sandbox/workspace/render_report.json

# 5. Package for ProQ (Step 3B) and beacon (Hop 4) with zero manual JSON editing
python3 scripts/science_shorts_studio.py build-studio-pack \
  --blueprint /sandbox/workspace/episode_blueprint.json \
  --video-file /sandbox/workspace/out/ep_short.mp4 \
  --srt-file /sandbox/workspace/out/ep.srt \
  --cover-file /sandbox/workspace/slides/cover.png \
  --license-cleared \
  --publish-at "2026-12-05T20:00:00+07:00" \
  --output /sandbox/workspace/repurpose_pack.json \
  --schedule-output /sandbox/workspace/release_schedule.json \
  --youtube-meta-output /sandbox/workspace/youtube_upload_metadata.json
```

## Workflow & Guardrails

### 1. Choose Visual Mode Intentionally Before Rendering
- **`dark_blueprint`**: Slate/teal (`#081623`/`#0c2329`), cyan/amber vectors, `ILUSTRASI SKEMA` badge—best for physics, heat, pressure, and molecular mechanisms.
- **`cream_cards`**: Warm cream (`#f8f4e8`) with teal (`#18716d`) or olive (`#4a7240`) header strip and dark caption pill—best for food chemistry, fermentation, and everyday household biology.
- **`hybrid_overlay`**: Vertical macro clips/images (`slide_kind: "footage_overlay"` + `background_media`) topped with a transparent slate epistemic banner (`Skema:` / `Ilustrasi:`) and interleaved with `vector_cutaway` blueprint slides.

### 2. Preserve Epistemic Honesty & Tamper Integrity
- Every slide must declare an honest label (`Skema:`, `Ilustrasi:`, `ILUSTRASI SKEMA`, `ILUSTRASI KONSEPTUAL`, `SKEMATIS`); never claim schematic graphics are real lab/microscope recordings.
- Do not hand-edit `episode_blueprint.json` after `plan-episode`—downstream commands verify `blueprint_digest` and exit `2` on drift.

### 3. Step 3A -> Step 3B Handoff on `ProQ` (or 5-Agent Mode)
- **4-Agent Squad (default, `--max-hops 3`)**: Run steps 1-5 on **`ProQ`**, then immediately run `production_qa.py validate-srt --max-line-chars 28 --max-lines 2 --max-cps 22` -> `audit-repurpose --verify-files` -> `build-manifest` -> hand off to **`beacon`**.
- **5-Agent Squad (`--max-hops 4`)**: Add `--handoff-facts-output /sandbox/workspace/hop3a_verified_facts.json` in `build-studio-pack` and hand off via `/cue-dream-group-orchestrator create-handoff --hop 3 --max-hops 4`.

## Utility Scripts

All commands write structured JSON/artifacts to explicit output flags and keep stdout to one status line.

| Subcommand | Purpose | Exit Codes |
|---|---|---|
| `doctor` | Probe `ffmpeg`, `ffprobe`, `rsvg-convert`/`chromium`, `edge-tts`, and fonts in Cue sandbox. | `0` ready, `2` missing required binaries, `1` error |
| `plan-episode` | Audit channel DNA, pacing, sources, scope boundary, and sign `episode_blueprint.json`. | `0` ready, `2` blocked, `1` error |
| `build-captions` | Build `ProQ`-passing `.srt` and `y=74%-85%` safe-zone `.ass` captions. | `0` ready, `2` CPS/blueprint blocked, `1` error |
| `render-slides` | Render validated `1080x1920` vector SVGs (+ cover/outro & optional PNG rasterization). | `0` ready, `2` raster/blueprint blocked, `1` error |
| `render-video` | Compose `1080x1920`, `25fps`, `-16 LUFS` MP4 via FFmpeg + audio/TTS (or `--dry-run`). | `0` ok, `2` missing binary/render blocked, `1` error |
| `build-studio-pack` | Emit `ProQ` `repurpose_pack.json`, `beacon` `release_schedule.json`, and YouTube metadata. | `0` ready, `2` missing/invalid asset, `1` error |

## Progressive Disclosure

- Read `references/bukucatatanlm-channel-dna-and-production-playbook.md` for full `@BukuCatatanLM` channel audit tables, exact color/safe-zone specs, 6 diagram JSON schemas, `Snipy`/`scripter` flag overrides, Indonesian `voice_rules.json`, Ubuntu sandbox setup, and 4-agent vs. 5-agent squad personas.

## Common Mistakes

1. **Blocking classic peer-reviewed papers in `Snipy`**: Leaving `--max-source-age-days 180` rejects foundational food/physics papers from 2005-2023; pass `--max-source-age-days 25000` (or omit `published_at` with a current `retrieved_at`).
2. **Writing English fast-paced Shorts WPM (`160+`) or omitting `role="cta"` in `scripter`**: Calm Indonesian `@BukuCatatanLM` narration runs at `115-145 WPM` (`--wpm 130`), and the closing scope caveat / comment prompt must use `role="cta"` so `audit-script` passes cleanly.
3. **Burning captions without `--ass-output` or using `--embed-captions` AND burning `.ass` together**: Never double-burn captions—keep `--embed-captions` off when burning `ep.ass` in `render-video`, and always use `ep.ass` so text locks cleanly inside `y=74%-85%`.
4. **Passing `--tts-rate -6%` with a space or omitting the sign (`0%`)**: Always pass an explicit sign with `=` (e.g., `--tts-rate=-6%` or `--tts-rate=+0%`) because `edge-tts` rejects unsigned percentages and `argparse` parses spaced `-6%` as a flag.
