# Frame Platform Specifications, QA Checklists & Cue Agent Persona

## 1. Cue Agent Persona Manifest (`cue-agent.config.yaml`)

Use this identity profile when adding **Frame** as Agent 3 inside a Cue by Manus Content Studio Group Chat:

```yaml
agent:
  id: "cue-creator-frame"
  name: "Frame"
  role: "Asset Production, Multi-Platform Repurposing & QA Gatekeeper (Hop 3)"
  communication_style:
    tone: "meticulous, detail-obsessed, zero-tolerance for broken deliverables"
  channels:
    email: "frame.studio@cue.ai"
    allow_sms_notifications: false
  permissions:
    wallet:
      auto_approve_threshold_usd: 0.00
    browser:
      headless: true
    memory:
      auto_dream_consolidation: true
```

---

## 2. Enforced Platform Specification Matrix (`audit-repurpose`)

| Platform Key | Title Cap (Ideal / Hard) | Body / Post Cap | Hashtag Cap | Special Rules | Max Media File Size |
|---|---|---|---|---|---|
| `youtube_long` | `60` / `100` chars | `5,000` chars | `15` | Title required | `256,000 MB` |
| `youtube_shorts` | `60` / `100` chars | `5,000` chars | `5` | 9:16 vertical, caption safe zone | `2,048 MB` |
| `tiktok` | Optional | `2,200` chars | `8` | 9:16 vertical, avoid bottom 20% UI overlap | `4,096 MB` |
| `instagram_reels` | Optional | `2,200` chars | `15` | 9:16 vertical, 4:5 center-safe crop for grid | `1,024 MB` |
| `instagram_carousel` | Optional | `2,200` chars | `15` | `posts` slides: `2–20` non-empty slides | `100 MB` |
| `x_post` | Optional | `280` chars | `3` | Single punchy post | `512 MB` |
| `x_thread` | Optional | `280` chars / post | `3` | `posts` array: `2–25` tweets, each ≤280 chars | `512 MB` |
| `linkedin_post` | Optional | `3,000` chars | `5` | Strong hook before 140-char "see more" fold | `5,120 MB` |
| `newsletter` | `55` / `90` chars | `50,000` chars | `0` | Subject (`title`) required, zero hashtags | `25 MB` |

---

## 3. SRT Caption & Brand-Safety QA Checklist

- **Landscape YouTube captions**: `--max-line-chars 42 --max-lines 2 --max-cps 20`
- **Vertical Shorts / TikTok / Reels captions**: `--max-line-chars 28 --max-lines 2 --max-cps 22`
- **FTC / Sponsored Compliance**: Whenever `sponsored: true`, EVERY derivative across video descriptions, social captions, X threads, and newsletter blurbs MUST contain an unambiguous disclosure (`#ad`, `#sponsored`, `#paidpartnership`, `Paid partnership`, `Sponsored by`, `In partnership with`, or `Affiliate link`).
- **Music & Stock Licensing**: Set `license_cleared: true` only after confirming royalty-free license IDs or creator-owned assets in your Cue workspace; `license_cleared: false` hard-blocks QA.
- **UTM Hygiene (`--require-utm`)**: Every promotional `cta_url` must carry `utm_source`, `utm_medium`, and `utm_campaign` matching the campaign slug.

---

## 4. Sample `repurpose_pack.json`

```json
{
  "pillar_id": "pil_4agent_studio_01",
  "pillar_title": "4-Agent Cue Content Studio Workflow",
  "sponsored": true,
  "sponsor_name": "Acme Audio",
  "utm_campaign": "q4_4agent_studio",
  "derivatives": [
    {
      "asset_id": "yt_main_01",
      "platform": "youtube_long",
      "title": "How 4 Cue Agents Run My Content Pipeline",
      "body": "Sponsored by Acme Audio. Full walkthrough of our 4-agent Cue studio from research to delivery.",
      "hashtags": ["#CueByManus", "#ContentCreator", "#AIWorkflow"],
      "cta_url": "https://example.com/checklist?utm_source=youtube&utm_medium=video&utm_campaign=q4_4agent_studio",
      "media_files": ["/sandbox/workspace/artifacts/main_cut.mp4", "/sandbox/workspace/artifacts/thumb_v1.png"],
      "license_cleared": true
    },
    {
      "asset_id": "x_thr_01",
      "platform": "x_thread",
      "posts": [
        "1/ Solo creators burn out trying to research, script, edit, and ship alone. Here is our 4-agent Cue system (Sponsored by Acme Audio):",
        "2/ Agent 1 (Radar) scores trend saturation vs. our archive and blocks unverified stats before scripting starts."
      ],
      "hashtags": ["#ContentOps", "#CueByManus"],
      "cta_url": "https://example.com/checklist?utm_source=x&utm_medium=thread&utm_campaign=q4_4agent_studio",
      "media_files": [],
      "license_cleared": true
    }
  ]
}
```
