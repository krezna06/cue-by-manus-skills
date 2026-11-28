# Cue by Manus Loop Recovery & Escalation Playbook

Use this playbook whenever `scripts/credit_guard.py log-action` exits with code `2` (`HARD_STOP`) or warns at 80% budget (`SOFT_WARN_BUDGET`).

## 1. Circuit-Breaker Response Matrix

| Trip Reason | Immediate Action | Escalation Message Template |
|---|---|---|
| `HARD_STOP_RETRY_LOOP` | Stop calling the failing target immediately. Capture one screenshot or error stderr excerpt into `/sandbox/workspace/artifacts/`. | "Paused after 2 failed attempts on `<target>`. Root cause: `<exact error>`. Completed milestones: `<list>`. Reply with alternate source or manual step." |
| `HARD_STOP_REPEAT_LOOP` | Abort spinning poll/read cycle. Summarize the unchanged state already captured. | "Detected repeated identical checks on `<target>` with no state change. Halted to save credits." |
| `HARD_STOP_BROWSER_LOADS` | Close headless browser. Synthesize strictly from pages already extracted into JSON/CSV files. | "Hit the `<N>`-page browser cap. Here are the verified options gathered so far; reply 'expand' if you want another credit budget." |
| `HARD_STOP_CREDITS` / `HARD_STOP_STEPS` | Do NOT take any further tool actions. Run `summary` and deliver verified partial results only. | "Reached configured task cap (`<used>/<max>`). Verified artifacts attached; remaining steps await your go-ahead." |

## 2. Browser & Sandbox Fast-Fail Rules (Zero Credit Waste)

1. **CAPTCHA / Turnstile / Bot Gate**: Never retry. Screenshot immediately, mark action `blocked`, and hand control to the user.
2. **Expired Login / SMS / Hardware 2FA**: Never guess credentials or re-submit login forms in a loop. Pause on attempt #1 and send the exact login URL to the user.
3. **Dynamic DOM Selector Failure**:
   - Attempt 1: wait for semantic ARIA role / visible text selector instead of CSS hashes.
   - Attempt 2 (final): switch to official API/RSS/alternate site OR export readable text dump to inspect once.
   - If Attempt 2 fails: **abort and escalate** — never attempt #3 on the same page layout.
4. **Silent Partial Failure in Scheduled Routines**:
   - Never fabricate "No updates found" if the scrape actually returned HTTP 403/429/5xx.
   - Log status `error`, record the exact HTTP status + body excerpt, and send a single concise alert: `"Routine <name> failed on <source>: HTTP <code>."`

## 3. Evidence Claims JSON Format (`claims.json`)

```json
[
  {
    "claim": "Compared 3 verified Tokyo hotels with total landed cost under $220/night",
    "artifact_path": "/sandbox/workspace/artifacts/tokyo_hotels_ranked.json",
    "min_bytes": 100,
    "required_keys": ["currency", "qualified", "ranked_at"]
  },
  {
    "claim": "Captured checkout preview screenshot showing final taxes included",
    "artifact_path": "/sandbox/workspace/artifacts/checkout_preview.png",
    "min_bytes": 1000
  }
]
```
