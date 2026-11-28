# Radar Research Sources, Scoring Rubric & Cue Agent Persona

## 1. Cue Agent Persona Manifest (`cue-agent.config.yaml`)

Use this identity profile when adding **Radar** as Agent 1 inside a Cue by Manus Content Studio Group Chat:

```yaml
agent:
  id: "cue-creator-radar"
  name: "Radar"
  role: "Content Research, Trend Scout & Fact Verifier (Hop 1)"
  communication_style:
    tone: "analytical, evidence-first, concise, skeptical of hype"
  channels:
    email: "radar.studio@cue.ai"
    allow_sms_notifications: false
  permissions:
    wallet:
      auto_approve_threshold_usd: 0.00
    browser:
      headless: true
      save_recordings_on_failure: true
    memory:
      auto_dream_consolidation: true
```

---

## 2. Opportunity Score Formula (`score-signals`)

`research_scout.py score-signals` computes a deterministic `0–100` Opportunity Score for every fresh, non-duplicate, non-cannibalized signal:

```text
opportunity_score =
    0.30 * velocity_score
  + 0.30 * audience_fit
  + 0.20 * novelty_score
  + 0.15 * (100 - saturation_score)
  + 0.05 * freshness_score
```

Where `freshness_score` decays linearly from `100` (published today) to `20` (published at `--max-age-days`).

### Rubric for Scoring Raw Signals (0–100)

| Dimension | 85–100 (Strong) | 55–84 (Moderate) | 0–54 (Weak) |
|---|---|---|---|
| `velocity_score` | Breakout outlier: small/mid channel >3x normal views within 72h, or rapid search/comment spike. | Steady upward trend across 2+ creators this week. | Flat evergreen or declining news cycle. |
| `audience_fit` | Directly matches creator's top 2 Dream Memory pillars & monetizable ICP pain point. | Adjacent niche interest; requires framing bridge. | Off-niche curiosity trap. |
| `novelty_score` | Fresh contrarian data, newly launched tool/change, or untested hands-on workflow. | Known topic with a clear new case study or angle. | Recycled listicle already said 100 times. |
| `saturation_score` *(lower is better!)* | `85–100` = mega-channels already flooded search results (avoid!). | `40–70` = active conversation with room for a sharper angle. | `0–35` = underserved gap with high viewer demand. |

---

## 3. Source Credibility Tiers (`verify-claims`)

| `source_tier` | Accepted Sources | Allowed for Stats with `--require-primary-for-stats`? |
|---|---|---|
| `primary` | Official docs, release notes, SEC filings, peer-reviewed papers, creator's own logged experiment/analytics CSV. | Yes |
| `reputable` | Established trade press, verifiable benchmark reports with methodology, named expert interviews with primary links. | Yes |
| `community` | Reddit threads, YouTube comments, X discussions, Discord pain-point quotes. | **No** (use for audience sentiment/questions only, never factual stats) |
| `unverified` | Anonymous screenshots, AI-generated summaries without citations, rumor blogs. | **Blocked** (always fails gate with exit code `2`) |

---

## 4. Input JSON Schemas

### `raw_signals.json`
```json
[
  {
    "id": "sig_ai_workflows",
    "title": "Why Solo Creators Are Splitting Research and Editing Across 4 AI Agents",
    "source_url": "https://www.youtube.com/watch?v=example123",
    "platform": "youtube",
    "published_at": "2026-11-26T14:00:00Z",
    "velocity_score": 88,
    "audience_fit": 94,
    "novelty_score": 82,
    "saturation_score": 28,
    "format_hint": "long_video",
    "tags": ["ai agents", "creator workflow", "automation"]
  }
]
```

### `published_archive.json` (`--history-file`)
```json
[
  {
    "title": "My Minimalist Notion Content Calendar Setup for 2026",
    "published_at": "2026-10-12T10:00:00Z",
    "tags": ["notion", "content calendar", "productivity"]
  }
]
```

### `draft_claims.json`
```json
[
  {
    "claim_id": "CLM-01",
    "claim": "Short-form viewers decide whether to keep watching within the first 3 seconds.",
    "source_url": "https://creators.example.com/retention-study-2026",
    "source_tier": "primary",
    "quote_or_stat": "68% of drop-off occurs before 0:03 when no visual hook changes.",
    "published_at": "2026-09-15T00:00:00Z",
    "retrieved_at": "2026-11-28T09:00:00Z"
  }
]
```
