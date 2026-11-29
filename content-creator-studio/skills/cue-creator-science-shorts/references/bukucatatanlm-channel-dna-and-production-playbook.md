# @BukuCatatanLM Channel DNA, Visual Modes & Cue Squad Production Playbook

## 1. Audited `@BukuCatatanLM` Channel DNA (Gen 1 -> Gen 2 Converged Spec)

Derived from full audit of `@BukuCatatanLM` Indonesian everyday-science YouTube Shorts:

| Dimension | Channel Standard | Enforced By `science_shorts_studio.py` |
|---|---|---|
| **Canvas & Encoding** | `1080x1920`, `9:16`, `25 fps` (Gen 2 converged), H.264 `yuv420p`, AAC 48kHz stereo | `render-slides`, `render-video` |
| **Format Tier — Compact** | `32-39s` runtime, `68-80` Indonesian words (fast single-mechanism kitchen/household question) | `plan-episode --format-tier compact` |
| **Format Tier — Deep** | `50-60s` runtime, `86-112` Indonesian words (multi-step physics/chemistry breakdown + nuance) | `plan-episode --format-tier deep` |
| **Narration Cadence** | Calm Indonesian explanatory voice: `105-151 WPM` hard range, ideal `115-145 WPM` (default `130 WPM`) | `plan-episode --wpm 130` |
| **Audio Loudness** | `-16.0 LUFS` target (`-15.5` to `-19.1 LUFS` channel history), `-1.5 dBTP`, `LRA 11` | `render-video --target-lufs -16.0` |
| **Title Formula** | Curiosity question on everyday Indonesian objects/foods: `"Kenapa [objek sehari-hari] ...?"` (e.g., *Kerupuk*, *Tempe*, *Sedotan*, *Santan*, *Es Batu*, *Bawang*) | `plan-episode` (blocks clickbait, advises question framing) |
| **Epistemic Grounding** | Peer-reviewed studies (DOIs, PubMed/PMC, Nature, PNAS, ScienceDirect), anti-clickbait tone, explicit scope boundary/caveat | `plan-episode` hard-blocks missing sources or missing `scope_boundary` |
| **Epistemic Branding** | `//BukuCatatanLM` watermark (top-right) + explicit honesty label on every slide + optional Cover Card & 2.5s Subscribe Outro | `render-slides` |
| **Caption Safe Zone** | Strictly `y=74%-85%` (`1421-1632 px`), left `72px`, right `140px` (clears Shorts right icons & fixes `utkTQL-PbiE`'s `y=87.6-94.7%` bottom overlap), `<=2` lines, `<=28` chars/line, `<=22` CPS | `build-captions` -> `ProQ validate-srt` |
| **YouTube Publishing** | Category `Education`, Language `id`, recommended slot `20:00 WIB` (`13:00 UTC`), 2-3 hashtags, 8-11 Indonesian SEO keywords | `plan-episode`, `build-studio-pack` |

---

## 2. The 3 Reproducible Channel Visual Modes

### Mode 1: `dark_blueprint` (Precision Scientific Diagram Mode)
- **Visual Identity**: Deep slate-to-teal blueprint background (`#081623` -> `#0c2329`), faint 48px technical grid, cyan (`#38bdf8`) & amber (`#f59e0b`) scientific accents, `ILUSTRASI SKEMA` or `SKEMATIS • TIDAK BERSKALA` top-left badge, `//BukuCatatanLM` top-right pill, crisp white safe-zone captions.
- **Best For**: Thermodynamics, pressure/phase change, fluid dynamics, micro-mechanics (e.g., kerupuk puffing, drinking straw capillary/pressure physics, ice cloudiness).

### Mode 2: `cream_cards` (Editorial Notebook Card Mode)
- **Visual Identity**: Warm archival paper cream canvas (`#f8f4e8` -> `#efecdd`), deep teal (`#18716d`, `accent_theme: "teal"`) or botanical olive (`#4a7240`, `accent_theme: "olive"`) header bar, elevated ivory diagram cards (`#fffdf7`), dark charcoal caption pill in the `y=74%-85%` safe zone.
- **Best For**: Food science, nutrition/microbiology, fermentation, everyday chemistry (e.g., tempe fermentation, santan emulsion stability, onion lachrymatory factor).

### Mode 3: `hybrid_overlay` (Macro Footage + Vector Cutaway Mode)
- **Visual Identity**: Alternates `footage_overlay` slides (transparent-background SVG epistemic header banner `Skema: ...` / `Ilustrasi: ...` + `//BukuCatatanLM` pill + bottom caption readability vignette composited via FFmpeg `overlay=0:0` over vertical macro clips/photos) with deterministic `vector_cutaway` blueprint diagram slides, topped with bold white outlined safe-zone captions.
- **Best For**: Visual food/household demonstrations where 2-3 real or AI-generated vertical macro shots pair with microscopic/molecular cutaway diagrams.

### Supported Vector Diagram Types (`diagram_type`)
1. `process_flow`: 2-4 sequential numbered mechanism cards connected by downward arrows with metric badges (`steps: [{label, detail, badge}]`).
2. `comparison_split`: Stacked before-vs-after or A-vs-B comparison panels with a central `VS` badge (`left_title`, `left_metric`, `left_points`, `right_title`, `right_metric`, `right_points`).
3. `molecular_grid`: Particle/droplet/vapor-pocket matrix schematic with connecting bonds and legend (`chamber_title`, `caption_note`, `legend`).
4. `metric_callout`: High-impact quantitative callout card with visual scale bar and Hop 1 `claim_id` source chip (`value`, `unit`, `context`, `bar_pct`, `source_label`).
5. `layers_cutaway`: Concentric cross-section layers with leader pointer lines (`layers: [{label, detail}]`).
6. `caveat_summary`: Epistemic boundary & takeaway card (`BATAS CAKUPAN & CATATAN`, `points: [...]`).

### Approved Epistemic Honesty Labels
Every slide MUST carry an explicit honesty label starting with one of:
- `Skema: <nama mekanisme>` (recommended for `hybrid_overlay` cutaways & schematics)
- `Ilustrasi: <konteks visual>` (recommended for `hybrid_overlay` macro overlays)
- `ILUSTRASI SKEMA`
- `ILUSTRASI KONSEPTUAL`
- `SKEMATIS • TIDAK BERSKALA`
- `ILUSTRASI • BUKAN HASIL UJI`

Labels claiming unverified laboratory/microscope captures (e.g., `"HASIL UJI LAB ASLI"`) are hard-blocked by `plan-episode` (exit code `2`).

---

## 3. Converged Gen 2 YouTube Description Template

`plan-episode` and `build-studio-pack` automatically format the 3-block Indonesian description:

```text
[Block 1: 1-2 sentence mechanism summary explaining the core physical/chemical cause]

Catatan & batas cakupan: [Explicit scope boundary & conditions where the effect varies.] Visual skematis pada video ini bersifat ilustratif untuk membantu memahami mekanisme, bukan rekaman mikroskop atau hasil uji laboratorium langsung.

Referensi:
- [Author/Journal/Year/Finding] (https://doi.org/...)
- [Second Peer-Reviewed Source] (https://pmc.ncbi.nlm.nih.gov/...)

#SainsSehariHari #SainsPangan #BukuCatatanLM
```

Recommended SEO metadata: `8-11` Indonesian keywords (total `<= 500` chars), `2-3` hashtags (always including `#BukuCatatanLM` + `#SainsSehariHari` or `#SainsPangan`, never exceeding `5` so `ProQ` passes cleanly).

---

## 4. Audio & Cue Ubuntu Sandbox Rendering Setup

Because the channel's narrator timbre is a creator choice, `render-video` supports three clean audio paths:
1. **User/External Indonesian Voiceover (`--audio-file`)**: Pass your own recorded `.wav`/`.mp3`/`.m4a` voice track. Pass `--audio-duration-secs <secs>` (or a Whisper `.srt`/`.vtt` via `--subtitle-sync-file`) to `build-captions` and `--sync-slides-to-audio` to `render-video` for 1:1 slide and subtitle sync.
2. **Cue Sandbox Neural TTS (`--tts-engine edge-tts`)**: Uses Microsoft Edge neural Indonesian voices via subprocess (`--tts-voice id-ID-ArdiNeural` or `id-ID-GadisNeural`, `--tts-rate=-6%` — always include an explicit `+` or `-` sign, e.g., `+0%` or `-6%`). If `render_report.json` flags `AUDIO_SLIDE_DURATION_DRIFT`, feed `tts_subtitles_path` back into `build-captions --subtitle-sync-file <path>` and re-run `render-video --sync-slides-to-audio` for exact speech-aligned subtitles and cuts.
3. **Silent Visual Review (`--silent-preview`)**: Renders a 48kHz stereo silent preview track to verify slide pacing before recording narration.

Optional subtle background bed: pass `--ambient-file /sandbox/workspace/audio/soft_bed.mp3 --ambient-gain-db -24.0`. FFmpeg mixes narration + bed and masters with `loudnorm=I=-16.0:TP=-1.5:LRA=11` to AAC 48kHz stereo.

### One-Time Cue Ubuntu Sandbox Dependency Install
Run `python3 scripts/science_shorts_studio.py doctor --require-render-tools --output /sandbox/workspace/doctor.json`. If tools are missing inside Cue's Ubuntu container:

```bash
sudo apt-get update && sudo apt-get install -y ffmpeg librsvg2-bin fonts-noto-core fonts-dejavu-core
pip install --user edge-tts
```

---

## 5. Content Creator Studio Squad Wiring & Flag Overrides

### Option A (Recommended — 4-Agent Squad, keeps `--max-hops 3`)
Attach `/cue-creator-science-shorts` directly onto your existing **`ProQ`** agent (`Frame` / `/cue-creator-production-qa`):
- **Hop 1 — `Snipy`** (`/cue-creator-research-scout`): Research & peer-reviewed claim verification -> `research_brief.json`.
- **Hop 2 — `scripter`** (`/cue-creator-script-architect`): Calm Indonesian script audit & storyboard -> `script_draft.json`, `script_audit.json`, `storyboard.md`.
- **Hop 3A — `ProQ`** (`/cue-creator-science-shorts`): `plan-episode` -> `build-captions` -> `render-slides --rasterize` -> `render-video` -> `build-studio-pack`.
- **Hop 3B — `ProQ`** (`/cue-creator-production-qa`): `validate-srt --max-line-chars 28 --max-lines 2 --max-cps 22` -> `audit-repurpose --verify-files` -> `build-manifest`.
- **Hop 4 — `beacon`** (`/cue-creator-delivery-ops`): `stage-release --verify-checksums` (pauses at Human Approval Decision Brief) -> `log-delivery` -> `postmortem-to-dream` -> Dream Memory.

### Option B (5-Agent Squad, `--max-hops 4`)
Add a dedicated 5th Cue agent (**Visualist**) between `scripter` and `ProQ` using `build-studio-pack --handoff-facts-output /sandbox/workspace/hop3a_verified_facts.json` and `--hop 3 --max-hops 4` in `/cue-dream-group-orchestrator`:

```yaml
agent:
  id: "cue-creator-science-shorts-visualist"
  name: "Visualist"
  role: "Everyday-Science Shorts Visual Producer (@BukuCatatanLM Style)"
  communication_style:
    tone: "calm, scientifically accurate, anti-clickbait, visually structured"
  channels:
    email: "visualist.studio@cue.ai"
    allow_sms_notifications: false
  permissions:
    wallet:
      auto_approve_threshold_usd: 0.00
    browser:
      headless: true
    memory:
      auto_dream_consolidation: true
```

### Mandatory Upstream Flag Overrides for `@BukuCatatanLM`

1. **`Snipy` (`cue-creator-research-scout`)**:
   - Foundational food-physics / chemistry papers are often 5-30 years old (e.g., 1995-2020 DOIs on ScienceDirect, Nature, PNAS, PubMed). Always run:
     - `score-signals --max-age-days 365 --min-score 65 --top-n 5` (evergreen everyday science topics).
     - `verify-claims --max-source-age-days 25000 --require-primary-for-stats` (or omit `published_at` on classic foundational papers while keeping a fresh `retrieved_at` timestamp).
2. **`scripter` (`cue-creator-script-architect`)**:
   - Always pass calm Indonesian pacing flags:
     - `audit-script --wpm 130 --tolerance-pct 15 --max-hook-secs 5 --max-monologue-secs 12`
   - Pass the Indonesian anti-clickbait Voice DNA file (`bukucatatanlm_voice_rules.json` below).
   - Map the closing epistemic scope caveat + soft viewer question to `role: "cta"` so `audit-script`'s `MISSING_CTA` gate passes without forcing loud clickbait calls-to-action.

---

## 6. Ready-to-Use JSON Templates

### `bukucatatanlm_voice_rules.json` (for `scripter` + Dream Memory)

```json
{
  "banned_phrases": [
    "bikin kaget",
    "wajib tau",
    "dijamin ampuh",
    "ternyata ini rahasianya",
    "jangan skip",
    "auto viral",
    "semua orang salah",
    "jangan lupa like komen subscribe"
  ],
  "max_avg_sentence_words": 18,
  "required_cta_keywords": ["komentar", "deskripsi", "referensi"]
}
```

### `episode_spec.json` (Overlay on `script_draft.json` or Standalone)

```json
{
  "episode_id": "kerupuk_mekar_01",
  "title": "Kenapa Kerupuk Bisa Mekar Saat Digoreng?",
  "visual_mode": "dark_blueprint",
  "accent_theme": "teal",
  "format_tier": "compact",
  "cover_title": "KERUPUK KOK MEKAR?",
  "cover_kicker": "SAINS PANGAN",
  "include_cover_card": true,
  "cover_intro_secs": 0.0,
  "include_outro_card": true,
  "outro_duration_secs": 2.5,
  "mechanism_summary": "Kerupuk mekar karena air terperangkap dalam matriks pati tergelatinisasi menguap cepat di minyak panas 170-190 C, membentuk pori-pori uap yang langsung mengeras.",
  "scope_boundary": "Tingkat pengembangan sangat bergantung pada kadar air awal adonan (sekitar 10-12%), jenis pati, dan suhu minyak goreng.",
  "hashtags": ["#SainsPangan", "#SainsSehariHari", "#BukuCatatanLM"],
  "keywords": [
    "kenapa kerupuk mekar",
    "sains pangan",
    "sains sehari hari",
    "gelatinisasi pati",
    "kadar air kerupuk",
    "buku catatan lm",
    "fisika memasak",
    "kimia dapur",
    "penjelasan ilmiah"
  ],
  "slide_overrides": {
    "S1": {
      "diagram_type": "metric_callout",
      "epistemic_label": "ILUSTRASI SKEMA",
      "headline": "KERUPUK MEKAR 3X LIPAT?",
      "diagram_data": {
        "value": "170-190°C",
        "unit": "Suhu Minyak Kritis",
        "context": "Panas tinggi mengubah sisa air terperangkap menjadi uap dalam hitungan detik.",
        "bar_pct": 85,
        "source_label": "CLM-01 • Food Physics"
      }
    },
    "S2": {
      "diagram_type": "process_flow",
      "epistemic_label": "SKEMATIS • TIDAK BERSKALA",
      "headline": "Tiga Tahap Ekspansi Pati",
      "diagram_data": {
        "steps": [
          {"label": "Pati Tergelatinisasi", "detail": "Adonan kukus-jemur menyimpan 10-12% air terperangkap", "badge": "10-12% AIR"},
          {"label": "Uap Cepat Mengembang", "detail": "Air mendidih instan membentuk gelembung tekanan tinggi", "badge": "FASE UAP"},
          {"label": "Pori Renyah Mengeras", "detail": "Matriks pati mengering dan mengunci rongga udara", "badge": "RENYAH"}
        ]
      }
    },
    "S3": {
      "diagram_type": "caveat_summary",
      "epistemic_label": "ILUSTRASI KONSEPTUAL",
      "headline": "Kapan Kerupuk Gagal Mekar?",
      "diagram_data": {
        "points": [
          "Kerupuk terlalu lembap atau terlalu kering gagal membentuk tekanan uap seimbang.",
          "Minyak kurang panas membuat pati menyerap minyak sebelum uap mengembang.",
          "Referensi studi pati & puffing lengkap ada di kolom deskripsi."
        ]
      }
    }
  }
}
```
