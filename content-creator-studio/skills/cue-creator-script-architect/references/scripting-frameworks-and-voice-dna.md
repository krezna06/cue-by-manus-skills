# Quill Scripting Frameworks, Platform Pacing & Voice DNA Guide

## 1. Cue Agent Persona Manifest (`cue-agent.config.yaml`)

Use this identity profile when adding **Quill** as Agent 2 inside a Cue by Manus Content Studio Group Chat:

```yaml
agent:
  id: "cue-creator-quill"
  name: "Quill"
  role: "Script, Hook & Storyboard Architect (Hop 2)"
  communication_style:
    tone: "sharp, rhythmic, human-sounding, allergic to fluff"
  channels:
    email: "quill.studio@cue.ai"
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

## 2. Platform Pacing & Hook Standards

| Format | Recommended `--wpm` | `--max-hook-secs` | `--max-monologue-secs` | Title / Fold Limit |
|---|---|---|---|---|
| `short_video` (TikTok / Reels / Shorts) | `155–175` | `3.5–5.0` | `8.0–12.0` | Hook ≤15 words |
| `long_video` (YouTube 6–15 min) | `145–160` | `15.0–25.0` | `20.0–30.0` | Title ≤60 chars (mobile), Thumbnail ≤4 words |
| `podcast` (Solo / Essay) | `135–150` | `25.0–40.0` | `45.0–60.0` | Episode title ≤60 chars |
| `newsletter` | `200` (read WPM) | `15.0` | `60.0` | Subject line ≤55 chars |
| `linkedin_post` / `thread` / `carousel` | `200` (read WPM) | `10.0` | `45.0` | Fold ≤140 chars (LinkedIn) / ≤240 chars (X hook) |

---

## 3. Proven Structural Blueprints

### Short-Form Video (30–60s)
1. **`hook` (0:00–0:04)**: Visual disruption + concrete stakes or contrarian claim. Zero greeting.
2. **`setup` (0:04–0:12)**: Clarify why the viewer's default approach fails.
3. **`proof` / `body` (0:12–0:45)**: 2–3 tight visual beats (new `visual_cue` every ≤10s), citing Hop 1 `claim_id`s.
4. **`cta` (0:45–0:55)**: Single clear action (comment keyword, link in bio, or loop transition).

### Long-Form YouTube (8–12 min)
1. **`hook` (0:00–0:20)**: Confirm title/thumbnail promise immediately + preview payoff.
2. **`setup` (0:20–1:15)**: Stakes + quick roadmap of 3–4 chapters.
3. **`body` + `proof` + `pattern_interrupt`**: Alternate teaching beats with screen demos, real numbers (`cited_claim_ids`), and visual resets every ≤25s.
4. **`cta`**: Native bridge to next video or lead magnet without announcing "thanks for watching" early (which triggers viewer drop-off).

---

## 4. Input JSON Schemas

### `voice_rules.json` (Exported from Creator Dream Memory)
```json
{
  "banned_phrases": [
    "smash that subscribe button",
    "secret hack",
    "in today's world"
  ],
  "max_avg_sentence_words": 18,
  "required_cta_keywords": ["template", "checklist"]
}
```

### `script_draft.json`
```json
{
  "script_id": "scr_4agent_studio_01",
  "title": "I Replaced My Solo Content Chaos With 4 Cue Agents",
  "format": "short_video",
  "target_duration_secs": 45,
  "sections": [
    {
      "id": "S1",
      "role": "hook",
      "narration": "68% of viewers swipe away in 3 seconds when your hook looks generic.",
      "on_screen_text": "68% DROP IN 3 SEC",
      "visual_cue": "Fast zoom into retention graph cliff at 0:03",
      "sfx_note": "Sub-bass riser + crisp cut",
      "cited_claim_ids": ["CLM-01"]
    },
    {
      "id": "S2",
      "role": "body",
      "narration": "So instead of one messy prompt, split research, scripting, QA, and delivery across four Cue agents.",
      "on_screen_text": "4-AGENT STUDIO",
      "visual_cue": "Animated 4-hop pipeline diagram (Radar -> Quill -> Frame -> Beacon)",
      "sfx_note": "4 quick UI clicks",
      "cited_claim_ids": []
    },
    {
      "id": "S3",
      "role": "cta",
      "narration": "Grab the free 4-agent checklist in the link below and test it on your next upload.",
      "on_screen_text": "FREE CHECKLIST BELOW",
      "visual_cue": "Hold up printed checklist over screen preview",
      "sfx_note": "Clean outro chime",
      "cited_claim_ids": []
    }
  ]
}
```
