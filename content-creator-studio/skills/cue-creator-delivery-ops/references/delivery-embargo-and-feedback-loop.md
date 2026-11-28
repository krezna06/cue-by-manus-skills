# Beacon Delivery Protocol, Embargoes & 4-Agent Content Studio Blueprint

## 1. Cue Agent Persona Manifest (`cue-agent.config.yaml`)

Use this identity profile when adding **Beacon** as Agent 4 inside a Cue by Manus Content Studio Group Chat:

```yaml
agent:
  id: "cue-creator-beacon"
  name: "Beacon"
  role: "Delivery, Publishing Approval, Sponsor Ops & Post-Publish Analyst (Hop 4)"
  communication_style:
    tone: "calm, executive, deadline-strict, compliance-minded"
  channels:
    email: "beacon.studio@cue.ai"
    allow_sms_notifications: true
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

## 2. Full 4-Agent Cue Content Creator Group Chat Blueprint (`--max-hops 3`)

Create ONE Cue Multi-Agent Group Chat containing 4 specialized agents sharing `/cue-credit-guard` and `/cue-dream-group-orchestrator`:

```text
[Shared Budget: /cue-credit-guard init]
       |
       v
Agent 1: Radar (/cue-creator-research-scout)
  - Scores niche signals, prevents archive cannibalization, verifies primary-source stats.
  - Emits research_brief.json + hop1_verified_facts.json.
  - Hands off via dream_swarm.py create-handoff --hop 1 --max-hops 3.
       |
       v
Agent 2: Quill (/cue-creator-script-architect)
  - Validates Hop 1 packet FIRST (dream_swarm.py validate-handoff).
  - Ranks hooks/titles, audits exact WPM pacing + Voice DNA + Hop 1 claim IDs.
  - Exports storyboard.md + hop2_verified_facts.json.
  - Hands off via dream_swarm.py create-handoff --hop 2 --max-hops 3.
       |
       v
Agent 3: Frame (/cue-creator-production-qa)
  - Validates Hop 2 packet FIRST.
  - Audits .srt captions + 9-platform repurposing pack (FTC, UTMs, file sizes, anti-copypaste).
  - Signs SHA-256 delivery_manifest.json + hop3_verified_facts.json.
  - Hands off via dream_swarm.py create-handoff --hop 3 --max-hops 3.
       |
       v
Agent 4: Beacon (/cue-creator-delivery-ops)
  - Validates Hop 3 packet FIRST + re-verifies SHA-256 asset checksums.
  - Enforces sponsor approvals, embargoes, and same-channel cooldown spacing.
  - PAUSES at Hard Human-in-the-Loop Publish / Client Email Decision Brief.
  - Logs live URLs -> runs T+7d Routine -> postmortem-to-dream -> dream-consolidate!
       |
       +---------> [Dream Memory updates Radar & Quill for next cycle!]
```

---

## 3. Pre-Publish & Sponsor Embargo Checklist

Before presenting `publish_brief.md` to the creator:
- Every `publish_at` and `embargo_until` timestamp includes an explicit timezone offset (`Z` or `+HH:MM`/`-HH:MM`).
- If `sponsored == true`, written sponsor sign-off is verified (`sponsor_approval_confirmed: true`) and FTC disclosure already passed Hop 3 QA.
- No two posts on the same `(platform, channel_account)` violate `--min-platform-gap-hours` (recommended: `24h` for YouTube long-form, `12h` for Shorts/TikTok/Reels/LinkedIn, `4h` for X).
- Client/sponsor delivery drafts never exceed contracted `--max-revisions` without flagging a scope-change note.

---

## 4. Input JSON Schemas

### `release_schedule.json`
```json
[
  {
    "asset_id": "yt_main_01",
    "platform": "youtube_long",
    "channel_account": "@creator_main",
    "publish_at": "2026-12-04T15:00:00Z",
    "embargo_until": "2026-12-04T14:00:00Z",
    "sponsor_approval_confirmed": true
  },
  {
    "asset_id": "x_thr_01",
    "platform": "x_thread",
    "channel_account": "@creator_x",
    "publish_at": "2026-12-04T15:30:00Z",
    "embargo_until": "2026-12-04T14:00:00Z",
    "sponsor_approval_confirmed": true
  }
]
```

### `t7d_metrics.json`
```json
{
  "session_id": "postmortem_20261211_q4",
  "window_label": "T+7d",
  "benchmarks": {
    "target_ctr_pct": 5.5,
    "target_retention_pct": 48.0,
    "target_engagement_pct": 4.0
  },
  "items": [
    {
      "delivery_id": "del_yt_main_01",
      "platform": "youtube_long",
      "format": "long_video",
      "topic_pillar": "ai_creator_workflows",
      "hook_style": "contrarian_data_proof",
      "impressions": 42000,
      "clicks_or_views": 3360,
      "avg_retention_pct": 58.4,
      "engagements": 235,
      "conversions": 48
    }
  ]
}
```
