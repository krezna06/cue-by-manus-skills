"""Automated unit, adversarial, tamper-detection, ReDoS, and full 4-Agent
end-to-end pipeline integration tests for the Cue by Manus Content Creator
Studio Squad skills:
  1. cue-creator-research-scout   (Agent 1: Radar)
  2. cue-creator-script-architect (Agent 2: Quill)
  3. cue-creator-production-qa    (Agent 3: Frame)
  4. cue-creator-delivery-ops     (Agent 4: Beacon)
"""

import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = ROOT / "skills"
CREATOR_SKILLS_DIR = ROOT / "content-creator-studio" / "skills"

RESEARCH_CLI = CREATOR_SKILLS_DIR / "cue-creator-research-scout" / "scripts" / "research_scout.py"
SCRIPT_CLI = CREATOR_SKILLS_DIR / "cue-creator-script-architect" / "scripts" / "script_architect.py"
PROD_CLI = CREATOR_SKILLS_DIR / "cue-creator-production-qa" / "scripts" / "production_qa.py"
DELIVERY_CLI = CREATOR_SKILLS_DIR / "cue-creator-delivery-ops" / "scripts" / "delivery_ops.py"
DREAM_CLI = SKILLS_DIR / "cue-dream-group-orchestrator" / "scripts" / "dream_swarm.py"
CREDIT_CLI = SKILLS_DIR / "cue-credit-guard" / "scripts" / "credit_guard.py"


def run_cli(script_path: Path, args: list[str]) -> subprocess.CompletedProcess:
  return subprocess.run(
      [sys.executable, str(script_path), *args],
      capture_output=True,
      text=True,
      check=False,
  )


class TestCueCreatorResearchScout(unittest.TestCase):
  def test_score_signals_ranking_dedup_archive_cannibalization_and_edges(self):
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      sigs = td / "signals.json"
      hist = td / "history.json"
      out = td / "shortlist.json"

      hist.write_text(json.dumps([
          {
              "title": "Minimalist Notion Content Calendar Setup 2026",
              "published_at": "2026-10-15T10:00:00Z",
              "tags": ["notion", "calendar", "workflow"],
          }
      ]), encoding="utf-8")

      sigs.write_text(json.dumps([
          {
              "id": "winner",
              "title": "4-Agent Cue Content Studio Replacing Solo Burnout",
              "source_url": "https://www.youtube.com/watch?v=win123&utm_source=x&si=999",
              "platform": "youtube",
              "published_at": "2026-11-28T00:00:00Z",
              "velocity_score": 90,
              "audience_fit": 95,
              "novelty_score": 85,
              "saturation_score": 20,
              "tags": ["cue", "agents", "studio"],
          },
          {
              "id": "dup_url_lower",
              "title": "4-Agent Cue Content Studio Replacing Solo Burnout Copy",
              "source_url": "https://www.youtube.com/watch?v=win123",
              "platform": "youtube",
              "published_at": "2026-11-28T00:00:00Z",
              "velocity_score": 60,
              "audience_fit": 60,
              "novelty_score": 60,
              "saturation_score": 50,
              "tags": ["cue"],
          },
          {
              "id": "cannibalized",
              "title": "Minimalist Notion Content Calendar Setup Guide",
              "source_url": "https://example.com/notion-cal",
              "platform": "youtube",
              "published_at": "2026-11-27T00:00:00Z",
              "velocity_score": 95,
              "audience_fit": 95,
              "novelty_score": 90,
              "saturation_score": 10,
              "tags": ["notion", "calendar", "workflow"],
          },
          {
              "id": "stale_one",
              "title": "Old 2025 Editing Tricks",
              "source_url": "https://example.com/old",
              "platform": "tiktok",
              "published_at": "2026-10-01T00:00:00Z",
              "velocity_score": 90,
              "audience_fit": 90,
              "novelty_score": 80,
              "saturation_score": 10,
          },
          {
              "id": "bad_url",
              "title": "Broken URL Signal",
              "source_url": "https://..",
              "platform": "x",
              "published_at": "2026-11-28T00:00:00Z",
              "velocity_score": 80,
              "audience_fit": 80,
              "novelty_score": 80,
              "saturation_score": 20,
          },
          {
              "id": "future_skew",
              "title": "Time Traveler Video",
              "source_url": "https://example.com/future",
              "platform": "youtube",
              "published_at": "2026-12-05T00:00:00Z",
              "velocity_score": 80,
              "audience_fit": 80,
              "novelty_score": 80,
              "saturation_score": 20,
          },
          {
              "id": "low_score",
              "title": "Oversaturated Generic Camera Review",
              "source_url": "https://example.com/cam",
              "platform": "youtube",
              "published_at": "2026-11-20T00:00:00Z",
              "velocity_score": 30,
              "audience_fit": 40,
              "novelty_score": 20,
              "saturation_score": 95,
          },
      ]), encoding="utf-8")

      res = run_cli(RESEARCH_CLI, [
          "score-signals", "--signals-file", str(sigs), "--history-file", str(hist),
          "--max-age-days", "14", "--min-score", "65", "--top-n", "3",
          "--now-iso", "2026-11-28T12:00:00Z", "--output", str(out),
      ])
      self.assertEqual(res.returncode, 0, res.stderr)
      data = json.loads(out.read_text(encoding="utf-8"))
      self.assertEqual(data["qualified_count"], 1)
      self.assertEqual(data["qualified"][0]["id"], "winner")
      # 0.30*90 + 0.30*95 + 0.20*85 + 0.15*80 + 0.05*freshness(~97.14) ~= 89.36
      self.assertGreater(data["qualified"][0]["opportunity_score"], 88.0)

      disq_by_id = {d["id"]: " ".join(d["reasons"]) for d in data["disqualified"]}
      self.assertIn("DUPLICATE_SIGNAL_URL", disq_by_id["dup_url_lower"])
      self.assertIn("CREATOR_ARCHIVE_OVERLAP", disq_by_id["cannibalized"])
      self.assertIn("STALE_SIGNAL", disq_by_id["stale_one"])
      self.assertIn("INVALID_OR_MISSING_SOURCE_URL", disq_by_id["bad_url"])
      self.assertIn("FUTURE_TIMESTAMP_INVALID", disq_by_id["future_skew"])
      self.assertIn("BELOW_MIN_SCORE", disq_by_id["low_score"])

      # Empty array returns 0 cleanly
      empty_sigs = td / "empty.json"
      empty_sigs.write_text("[]", encoding="utf-8")
      r_empty = run_cli(RESEARCH_CLI, [
          "score-signals", "--signals-file", str(empty_sigs),
          "--max-age-days", "7", "--min-score", "50", "--top-n", "5", "--output", str(out),
      ])
      self.assertEqual(r_empty.returncode, 0, r_empty.stderr)
      self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["status"], "NO_QUALIFIED_TOPICS")

      # Boolean score rejected cleanly (exit 1, no traceback)
      bool_sigs = td / "bool.json"
      bool_sigs.write_text(json.dumps([{
          "id": "b1", "title": "x", "platform": "yt", "source_url": "https://example.com/a",
          "published_at": "2026-11-28T00:00:00Z", "velocity_score": True,
          "audience_fit": 50, "novelty_score": 50, "saturation_score": 50,
      }]), encoding="utf-8")
      r_bool = run_cli(RESEARCH_CLI, [
          "score-signals", "--signals-file", str(bool_sigs),
          "--max-age-days", "7", "--min-score", "50", "--top-n", "5", "--output", str(out),
      ])
      self.assertEqual(r_bool.returncode, 1)
      self.assertNotIn("Traceback", r_bool.stderr)

      # Same-path overwrite rejected
      r_same = run_cli(RESEARCH_CLI, [
          "score-signals", "--signals-file", str(sigs),
          "--max-age-days", "7", "--min-score", "50", "--top-n", "5", "--output", str(sigs),
      ])
      self.assertEqual(r_same.returncode, 1)

  def test_verify_claims_and_build_brief_gates(self):
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      claims_bad = td / "claims_bad.json"
      vc_out = td / "vc.json"

      claims_bad.write_text(json.dumps([
          {
              "claim_id": "C1",
              "claim": "68% of viewers drop in 3 seconds",
              "quote_or_stat": "68% drop-off before 0:03",
              "source_url": "https://reddit.com/r/creators/comments/abc",
              "source_tier": "community",
              "retrieved_at": "2026-11-28T09:00:00Z",
          },
          {
              "claim_id": "C2",
              "claim": "Unverified rumor",
              "quote_or_stat": "Some guy said so",
              "source_url": "https://example.com/rumor",
              "source_tier": "unverified",
              "retrieved_at": "2026-11-28T09:00:00Z",
          },
      ]), encoding="utf-8")

      r_blk = run_cli(RESEARCH_CLI, [
          "verify-claims", "--claims-file", str(claims_bad),
          "--max-source-age-days", "90", "--require-primary-for-stats",
          "--now-iso", "2026-11-28T12:00:00Z", "--output", str(vc_out),
      ])
      self.assertEqual(r_blk.returncode, 2)
      rep = json.loads(vc_out.read_text(encoding="utf-8"))
      self.assertFalse(rep["passed"])
      self.assertEqual(rep["blocked_count"], 2)
      self.assertIn("STAT_REQUIRES_PRIMARY_OR_REPUTABLE_SOURCE", " ".join(rep["blocked_claims"][0]["reasons"]))
      self.assertIn("UNVERIFIED_SOURCE_TIER", " ".join(rep["blocked_claims"][1]["reasons"]))

      # Empty claims array rejected with exit 1
      empty_c = td / "empty_c.json"
      empty_c.write_text("[]", encoding="utf-8")
      r_ec = run_cli(RESEARCH_CLI, [
          "verify-claims", "--claims-file", str(empty_c),
          "--max-source-age-days", "90", "--output", str(vc_out),
      ])
      self.assertEqual(r_ec.returncode, 1)

      # build-brief blocks when verify-claims did not pass
      shortlist = td / "shortlist.json"
      shortlist.write_text(json.dumps({
          "qualified": [{"id": "t1", "title": "Topic 1", "platform": "youtube", "source_url": "https://example.com/t1", "opportunity_score": 88}],
          "disqualified": [{"id": "t_bad", "title": "Bad", "reasons": ["STALE"]}],
      }), encoding="utf-8")
      brief_out = td / "brief.json"
      facts_out = td / "facts.json"
      r_bb_blk = run_cli(RESEARCH_CLI, [
          "build-brief", "--topic-id", "t1", "--shortlist-file", str(shortlist),
          "--verified-claims-file", str(vc_out), "--target-audience", "Creators",
          "--primary-format", "short_video", "--angle", "Data-first",
          "--output", str(brief_out), "--handoff-facts-output", str(facts_out),
      ])
      self.assertEqual(r_bb_blk.returncode, 2)
      self.assertFalse(facts_out.exists())


class TestCueCreatorScriptArchitect(unittest.TestCase):
  def test_score_hooks_platform_limits_and_anti_slop(self):
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      hooks = td / "hooks.json"
      voice = td / "voice.json"
      out = td / "ranked_hooks.json"

      voice.write_text(json.dumps({"banned_phrases": ["secret hack"]}), encoding="utf-8")
      hooks.write_text(json.dumps([
          {
              "id": "slop",
              "title_text": "Welcome back to my channel for this super long game-changer secret hack title that truncates badly on mobile",
              "hook_text": "In today's fast-paced world, let's dive into this game-changer secret hack.",
              "thumbnail_text": "THE ULTIMATE SECRET HACK FOR ALL CREATORS",
          },
          {
              "id": "sharp",
              "title_text": "Why 4 Cue Agents Beat 1 Prompt (68% Retention Proof)",
              "hook_text": "68% of viewers swipe away in 3 seconds—here is the 4-agent fix.",
              "thumbnail_text": "4 AGENTS > 1",
          },
      ]), encoding="utf-8")

      res = run_cli(SCRIPT_CLI, [
          "score-hooks", "--hooks-file", str(hooks), "--platform", "youtube_long",
          "--voice-rules-file", str(voice), "--top-n", "2", "--output", str(out),
      ])
      self.assertEqual(res.returncode, 0, res.stderr)
      ranked = json.loads(out.read_text(encoding="utf-8"))["ranked_hooks"]
      self.assertEqual(ranked[0]["id"], "sharp")
      self.assertGreater(ranked[0]["score"], ranked[1]["score"] + 40)
      slop_flags = " ".join(ranked[1]["flags"])
      self.assertIn("CLICHE_OR_BANNED_PHRASE", slop_flags)
      self.assertIn("THUMBNAIL_TOO_WORDY", slop_flags)
      self.assertIn("TITLE_EXCEEDS_PLATFORM_CAP", slop_flags)

  def test_audit_script_grounding_pacing_and_tamper_guarded_storyboard(self):
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      brief = td / "brief.json"
      script = td / "script.json"
      audit = td / "audit.json"
      sb = td / "storyboard.md"
      facts = td / "hop2_facts.json"

      brief.write_text(json.dumps({
          "status": "READY_FOR_SCRIPTING",
          "verified_claim_ids": ["CLM-01"],
      }), encoding="utf-8")

      # Failing script: uncited stat, unknown claim, banned phrase, missing visual, over-budget
      script.write_text(json.dumps({
          "script_id": "scr_bad",
          "title": "Test Video",
          "format": "short_video",
          "target_duration_secs": 30,
          "sections": [
              {
                  "id": "S1",
                  "role": "hook",
                  "narration": "Let's dive in because 82% of creators fail without this $499 workflow.",
                  "visual_cue": "",
                  "cited_claim_ids": [],
              },
              {
                  "id": "S2",
                  "role": "body",
                  "narration": "Check this claim.",
                  "visual_cue": "",
                  "cited_claim_ids": ["CLM-999"],
              },
          ],
      }), encoding="utf-8")

      r_fail = run_cli(SCRIPT_CLI, [
          "audit-script", "--script-file", str(script), "--research-brief", str(brief),
          "--wpm", "150", "--tolerance-pct", "15", "--max-hook-secs", "4",
          "--max-monologue-secs", "4", "--output", str(audit),
      ])
      self.assertEqual(r_fail.returncode, 2)
      af = json.loads(audit.read_text(encoding="utf-8"))
      joined = " ".join(af["blocking_errors"])
      self.assertIn("BANNED_PHRASE_VIOLATION", joined)
      self.assertIn("UNCITED_STATISTIC", joined)
      self.assertIn("UNKNOWN_CLAIM_CITATION", joined)
      self.assertIn("MISSING_CTA", joined)
      self.assertIn("DURATION_OUT_OF_RANGE", joined)

      # Passing script: 75 words @ 150 WPM == 30.0s exact, grounded stat + harmless "Step 1 in 2026"
      good_script = {
          "script_id": "scr_good",
          "title": "4-Agent Cue Studio Breakdown",
          "format": "short_video",
          "target_duration_secs": 30,
          "sections": [
              {
                  "id": "S1",
                  "role": "hook",
                  "narration": "68% of viewers leave in 3 seconds | fix it with four agents.",
                  "on_screen_text": "68% DROP IN 3S",
                  "visual_cue": "Retention graph cliff zoom",
                  "sfx_note": "Sub hit",
                  "cited_claim_ids": ["CLM-01"],
              },
              {
                  "id": "S2",
                  "role": "body",
                  "narration": (
                      "Step 1 in 2026 is splitting Radar for research, Quill for timed scripting, "
                      "Frame for subtitle and caption quality checks, and Beacon for safe delivery approvals "
                      "so no single prompt drifts off target or invents fake numbers."
                  ),
                  "on_screen_text": "RADAR -> QUILL -> FRAME -> BEACON",
                  "visual_cue": "4-hop workflow animation",
                  "sfx_note": "4 UI ticks",
                  "cited_claim_ids": [],
              },
              {
                  "id": "S3",
                  "role": "cta",
                  "narration": "Grab the free four-agent Cue workflow checklist linked below and run it on your next upload today.",
                  "on_screen_text": "FREE CHECKLIST",
                  "visual_cue": "Show checklist preview card",
                  "sfx_note": "Clean chime",
                  "cited_claim_ids": [],
              },
          ],
      }
      script.write_text(json.dumps(good_script), encoding="utf-8")
      r_ok = run_cli(SCRIPT_CLI, [
          "audit-script", "--script-file", str(script), "--research-brief", str(brief),
          "--wpm", "150", "--tolerance-pct", "15", "--max-hook-secs", "6",
          "--max-monologue-secs", "25", "--output", str(audit),
      ])
      self.assertEqual(r_ok.returncode, 0, f"stderr={r_ok.stderr} report={audit.read_text(encoding='utf-8')}")
      a_ok = json.loads(audit.read_text(encoding="utf-8"))
      self.assertTrue(a_ok["passed"])
      self.assertEqual(a_ok["grounded_claim_ids"], ["CLM-01"])

      # Export storyboard succeeds & escapes '|' in narration cleanly
      r_sb = run_cli(SCRIPT_CLI, [
          "export-storyboard", "--script-file", str(script), "--audit-file", str(audit),
          "--output", str(sb), "--handoff-facts-output", str(facts),
      ])
      self.assertEqual(r_sb.returncode, 0, r_sb.stderr)
      sb_txt = sb.read_text(encoding="utf-8")
      self.assertIn(r"3 seconds \| fix it", sb_txt)
      self.assertIn("Clean Teleprompter Copy", sb_txt)

      # Tampering with script AFTER audit blocks export-storyboard (exit 2)
      good_script["sections"][0]["narration"] = "Sneaky edit with banned game-changer word."
      script.write_text(json.dumps(good_script), encoding="utf-8")
      r_tamp = run_cli(SCRIPT_CLI, [
          "export-storyboard", "--script-file", str(script), "--audit-file", str(audit),
          "--output", str(sb), "--handoff-facts-output", str(facts),
      ])
      self.assertEqual(r_tamp.returncode, 2)
      self.assertIn("modified after audit-script", r_tamp.stderr)


class TestCueCreatorProductionQA(unittest.TestCase):
  def test_validate_srt_bom_crlf_whitespace_separators_overlaps_and_cps(self):
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      good_srt = td / "good.srt"
      bad_srt = td / "bad.srt"
      out = td / "srt_qa.json"

      # Valid SRT with UTF-8 BOM, CRLF, whitespace separator line, and italic HTML tags
      good_srt.write_bytes(
          b"\xef\xbb\xbf1\r\n00:00:00,000 --> 00:00:02,500\r\n<i>Hello Cue creators!</i>\r\n   \r\n"
          b"2\r\n00:00:02,500 --> 00:00:05,500\r\nClean timed captions.\r\nZero overlaps here.\r\n"
      )
      r_ok = run_cli(PROD_CLI, [
          "validate-srt", "--srt-file", str(good_srt),
          "--max-line-chars", "42", "--max-lines", "2", "--max-cps", "20", "--output", str(out),
      ])
      self.assertEqual(r_ok.returncode, 0, r_ok.stderr)
      self.assertTrue(json.loads(out.read_text(encoding="utf-8"))["passed"])

      # Bad SRT: nested overlap (Cue 3 overlaps Cue 1 even though Cue 2 ended earlier), too long, fast CPS
      bad_srt.write_text(
          "1\n00:00:00,000 --> 00:00:05,000\nLong opening cue.\n\n"
          "2\n00:00:03,000 --> 00:00:03,500\nThis line is way too fast and exceeds forty two visible characters easily!\n\n"
          "5\n00:00:04,500 --> 00:00:04,000\nLine 1\nLine 2\nLine 3\n",
          encoding="utf-8",
      )
      r_bad = run_cli(PROD_CLI, [
          "validate-srt", "--srt-file", str(bad_srt),
          "--max-line-chars", "42", "--max-lines", "2", "--max-cps", "20", "--output", str(out),
      ])
      self.assertEqual(r_bad.returncode, 2)
      codes = {it["code"] for it in json.loads(out.read_text(encoding="utf-8"))["issues"]}
      self.assertIn("TIMECODE_OVERLAP", codes)
      self.assertIn("LINE_TOO_LONG", codes)
      self.assertIn("READING_SPEED_TOO_FAST", codes)
      self.assertIn("NON_SEQUENTIAL_INDEX", codes)
      self.assertIn("ZERO_OR_NEGATIVE_DURATION", codes)
      self.assertIn("TOO_MANY_LINES", codes)

      # Directory as --output exits 1 with no traceback and no leaked .tmp files
      r_dir = run_cli(PROD_CLI, [
          "validate-srt", "--srt-file", str(good_srt),
          "--max-line-chars", "42", "--max-lines", "2", "--max-cps", "20", "--output", str(td),
      ])
      self.assertEqual(r_dir.returncode, 1)
      self.assertNotIn("Traceback", r_dir.stderr)
      self.assertEqual(list(td.glob("*.tmp")), [])

  def test_audit_repurpose_ftc_utm_copypaste_tamper_and_redos(self):
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      media_ok = td / "cut.mp4"
      media_ok.write_bytes(b"FAKE_MP4_STREAM_DATA_1234567890")
      media_zero = td / "zero.png"
      media_zero.write_bytes(b"")

      pack_path = td / "pack.json"
      qa_path = td / "qa.json"
      man_path = td / "manifest.json"
      facts_path = td / "hop3_facts.json"

      # Failing pack: #adobe must NOT count as #ad, X post >280, newsletter hashtag, missing UTM, 0-byte file, lazy copy-paste
      same_copy = (
          "This exact twenty word paragraph is blindly pasted across multiple platforms without adapting "
          "formatting hooks pacing or native audience norms at all #adobe"
      )
      bad_pack = {
          "pillar_id": "pil_bad",
          "pillar_title": "Bad Pack",
          "sponsored": True,
          "utm_campaign": "q4_launch",
          "derivatives": [
              {
                  "asset_id": "li_1",
                  "platform": "linkedin_post",
                  "body": same_copy,
                  "hashtags": ["#AI", "#ai"],
                  "cta_url": "https://example.com/landing",
                  "media_files": [str(media_zero)],
                  "license_cleared": False,
              },
              {
                  "asset_id": "tk_1",
                  "platform": "tiktok",
                  "body": same_copy,
                  "hashtags": ["#Creator"],
                  "cta_url": "https://example.com/go?utm_source=tt&utm_medium=vid&utm_campaign=wrong",
                  "media_files": [],
              },
              {
                  "asset_id": "nl_1",
                  "platform": "newsletter",
                  "title": "Weekly Issue",
                  "body": "Paid partnership newsletter body.",
                  "hashtags": ["#Spam"],
              },
              {
                  "asset_id": "xt_1",
                  "platform": "x_thread",
                  "posts": ["1/ " + ("x" * 290), "2/ Second tweet #ad"],
              },
          ],
      }
      pack_path.write_text(json.dumps(bad_pack), encoding="utf-8")
      r_bad = run_cli(PROD_CLI, [
          "audit-repurpose", "--pack-file", str(pack_path),
          "--max-copy-overlap", "0.85", "--require-utm", "--verify-files", "--output", str(qa_path),
      ])
      self.assertEqual(r_bad.returncode, 2)
      errs = " ".join(json.loads(qa_path.read_text(encoding="utf-8"))["blocking_errors"])
      self.assertIn("MISSING_FTC_DISCLOSURE[li_1]", errs)
      self.assertIn("DUPLICATE_HASHTAG[li_1]", errs)
      self.assertIn("MISSING_UTM_PARAMS[li_1]", errs)
      self.assertIn("MEDIA_LICENSE_NOT_CLEARED[li_1]", errs)
      self.assertIn("EMPTY_MEDIA_FILE[li_1]", errs)
      self.assertIn("UTM_CAMPAIGN_MISMATCH[tk_1]", errs)
      self.assertIn("LAZY_CROSS_PLATFORM_COPYPASTE", errs)
      self.assertIn("TOO_MANY_HASHTAGS[nl_1]", errs)
      self.assertIn("THREAD_POST_EXCEEDS_280[xt_1]", errs)

      # Passing pack + manifest + post-QA tamper block
      good_pack = {
          "pillar_id": "pil_good",
          "pillar_title": "Good Pack",
          "sponsored": True,
          "sponsor_name": "Acme Audio",
          "utm_campaign": "q4_launch",
          "derivatives": [
              {
                  "asset_id": "yt_1",
                  "platform": "youtube_long",
                  "title": "4 Cue Agents Running My Creator Studio",
                  "body": "Sponsored by Acme Audio. Full walkthrough of Radar, Quill, Frame, and Beacon.",
                  "hashtags": ["#CueByManus", "#CreatorOps"],
                  "cta_url": "https://example.com/go?utm_source=youtube&utm_medium=video&utm_campaign=q4_launch",
                  "media_files": [str(media_ok)],
                  "license_cleared": True,
              },
              {
                  "asset_id": "xt_1",
                  "platform": "x_thread",
                  "posts": [
                      "1/ Solo content burnout stops when 4 specialized Cue agents divide the work (#ad):",
                      "2/ Radar vets primary stats, Quill locks WPM timing, Frame validates SRTs, Beacon gates publishing.",
                  ],
                  "hashtags": ["#ContentOps"],
                  "cta_url": "https://example.com/go?utm_source=x&utm_medium=thread&utm_campaign=q4_launch",
                  "media_files": [],
                  "license_cleared": True,
              },
          ],
      }
      pack_path.write_text(json.dumps(good_pack), encoding="utf-8")
      r_ok = run_cli(PROD_CLI, [
          "audit-repurpose", "--pack-file", str(pack_path),
          "--max-copy-overlap", "0.85", "--require-utm", "--verify-files", "--output", str(qa_path),
      ])
      self.assertEqual(r_ok.returncode, 0, r_ok.stderr)

      r_man = run_cli(PROD_CLI, [
          "build-manifest", "--pack-file", str(pack_path), "--qa-report", str(qa_path),
          "--now-iso", "2026-11-28T12:00:00Z", "--output", str(man_path),
          "--handoff-facts-output", str(facts_path),
      ])
      self.assertEqual(r_man.returncode, 0, r_man.stderr)
      man = json.loads(man_path.read_text(encoding="utf-8"))
      self.assertEqual(man["status"], "READY_FOR_DELIVERY")
      self.assertEqual(len(man["assets"]), 1)

      # Sneaky edit to pack AFTER QA (removing #ad) MUST block build-manifest!
      good_pack["derivatives"][0]["body"] = "Removed sponsor disclosure secretly."
      pack_path.write_text(json.dumps(good_pack), encoding="utf-8")
      r_sneak = run_cli(PROD_CLI, [
          "build-manifest", "--pack-file", str(pack_path), "--qa-report", str(qa_path),
          "--output", str(man_path), "--handoff-facts-output", str(facts_path),
      ])
      self.assertEqual(r_sneak.returncode, 2)
      self.assertIn("PACK_MODIFIED_SINCE_QA", " ".join(json.loads(man_path.read_text(encoding="utf-8"))["errors"]))

      # ReDoS regression guard on production_qa regexes
      prev_dwb = sys.dont_write_bytecode
      sys.dont_write_bytecode = True
      try:
        spec = importlib.util.spec_from_file_location("prod_qa_mod", PROD_CLI)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
      finally:
        sys.dont_write_bytecode = prev_dwb

      huge = "<a" + ("x" * 200000) + " paid " * 50000
      t0 = time.perf_counter()
      mod.strip_caption_tags(huge)
      mod.FTC_DISCLOSURE_RE.search(huge)
      self.assertLess(time.perf_counter() - t0, 1.5)


class TestCueCreatorDeliveryOps(unittest.TestCase):
  def test_stage_release_embargo_tz_cooldown_checksums_and_client_pack(self):
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      media = td / "final.mp4"
      media.write_bytes(b"FINAL_RENDER_BYTES_V1")

      # Build genuine manifest through Frame CLI
      pack = td / "pack.json"
      qa = td / "qa.json"
      man = td / "manifest.json"
      facts = td / "f3.json"
      pack.write_text(json.dumps({
          "pillar_id": "pil_launch_01",
          "pillar_title": "Launch Special",
          "sponsored": True,
          "sponsor_name": "Acme",
          "utm_campaign": "launch1",
          "derivatives": [
              {
                  "asset_id": "yt_1",
                  "platform": "youtube_long",
                  "title": "Launch Special Walkthrough",
                  "body": "Sponsored by Acme. Watch the complete studio walkthrough.",
                  "hashtags": ["#CueByManus"],
                  "cta_url": "https://example.com/a?utm_source=yt&utm_medium=vid&utm_campaign=launch1",
                  "media_files": [str(media)],
                  "license_cleared": True,
              },
              {
                  "asset_id": "yt_2",
                  "platform": "youtube_long",
                  "title": "Launch Special Bonus Q&A",
                  "body": "Paid partnership with Acme. Answering every subscriber comment from launch day.",
                  "hashtags": ["#Creator"],
                  "cta_url": "https://example.com/b?utm_source=yt&utm_medium=vid&utm_campaign=launch1",
                  "media_files": [],
                  "license_cleared": True,
              },
          ],
      }), encoding="utf-8")
      self.assertEqual(run_cli(PROD_CLI, ["audit-repurpose", "--pack-file", str(pack), "--max-copy-overlap", "0.85", "--require-utm", "--verify-files", "--output", str(qa)]).returncode, 0)
      self.assertEqual(run_cli(PROD_CLI, ["build-manifest", "--pack-file", str(pack), "--qa-report", str(qa), "--output", str(man), "--handoff-facts-output", str(facts)]).returncode, 0)

      sched = td / "sched.json"
      out = td / "out.json"
      md = td / "brief.md"

      # Naive timestamp without timezone rejected (exit 1)
      sched.write_text(json.dumps([{
          "asset_id": "yt_1", "platform": "youtube_long", "channel_account": "@main",
          "publish_at": "2026-12-04T15:00:00", "sponsor_approval_confirmed": True,
      }]), encoding="utf-8")
      r_naive = run_cli(DELIVERY_CLI, [
          "stage-release", "--manifest", str(man), "--schedule-file", str(sched),
          "--min-platform-gap-hours", "12", "--now-iso", "2026-12-01T00:00:00Z", "--output", str(out),
      ])
      self.assertEqual(r_naive.returncode, 1)

      # Cross-TZ embargo breach (15:00+07:00 == 08:00Z < 09:00Z) + missing sponsor approval + cooldown collision!
      sched.write_text(json.dumps([
          {
              "asset_id": "yt_1", "platform": "youtube_long", "channel_account": "@main",
              "publish_at": "2026-12-04T15:00:00+07:00", "embargo_until": "2026-12-04T09:00:00Z",
              "sponsor_approval_confirmed": False,
          },
          {
              "asset_id": "yt_2", "platform": "youtube_long", "channel_account": "@main",
              "publish_at": "2026-12-04T12:00:00Z", "sponsor_approval_confirmed": True,
          },
      ]), encoding="utf-8")
      r_blk = run_cli(DELIVERY_CLI, [
          "stage-release", "--manifest", str(man), "--schedule-file", str(sched),
          "--min-platform-gap-hours", "12", "--verify-checksums",
          "--now-iso", "2026-12-01T00:00:00Z", "--output", str(out),
      ])
      self.assertEqual(r_blk.returncode, 2)
      errs = " ".join(json.loads(out.read_text(encoding="utf-8"))["errors"])
      self.assertIn("EMBARGO_VIOLATION[yt_1]", errs)
      self.assertIn("MISSING_SPONSOR_APPROVAL[yt_1]", errs)
      self.assertIn("PLATFORM_COOLDOWN_COLLISION", errs)

      # Valid schedule + existing calendar collision check
      sched.write_text(json.dumps([
          {
              "asset_id": "yt_1", "platform": "youtube_long", "channel_account": "@main",
              "publish_at": "2026-12-04T15:00:00Z", "embargo_until": "2026-12-04T14:00:00Z",
              "sponsor_approval_confirmed": True,
          },
      ]), encoding="utf-8")
      existing = td / "existing.json"
      existing.write_text(json.dumps([{
          "asset_id": "old_vid", "platform": "youtube_long", "channel_account": "@main",
          "publish_at": "2026-12-04T10:00:00Z",
      }]), encoding="utf-8")
      r_ex = run_cli(DELIVERY_CLI, [
          "stage-release", "--manifest", str(man), "--schedule-file", str(sched),
          "--existing-schedule", str(existing), "--min-platform-gap-hours", "12",
          "--verify-checksums", "--now-iso", "2026-12-01T00:00:00Z", "--output", str(out),
      ])
      self.assertEqual(r_ex.returncode, 2)
      self.assertIn("PLATFORM_COOLDOWN_COLLISION", " ".join(json.loads(out.read_text(encoding="utf-8"))["errors"]))

      # Clean stage-release succeeds with AWAITING_USER_PUBLISH_APPROVAL
      r_ok = run_cli(DELIVERY_CLI, [
          "stage-release", "--manifest", str(man), "--schedule-file", str(sched),
          "--min-platform-gap-hours", "12", "--verify-checksums",
          "--now-iso", "2026-12-01T00:00:00Z", "--output", str(out), "--markdown-output", str(md),
      ])
      self.assertEqual(r_ok.returncode, 0, r_ok.stderr)
      self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["status"], "AWAITING_USER_PUBLISH_APPROVAL")
      self.assertIn("AWAITING_USER_PUBLISH_APPROVAL", md.read_text(encoding="utf-8"))

      # Client pack: header injection blocked (exit 1), over-revision sets scope_warning
      draft_out = td / "client_draft.json"
      r_inj = run_cli(DELIVERY_CLI, [
          "build-client-pack", "--manifest", str(man),
          "--client-name", "Acme\r\nBcc: evil@attacker.example",
          "--client-email", "partners@acme.example", "--agent-email", "beacon@cue.ai",
          "--campaign-name", "Q4", "--revision-round", "1", "--max-revisions", "2",
          "--approval-deadline", "2026-12-03T18:00:00Z", "--output", str(draft_out),
      ])
      self.assertEqual(r_inj.returncode, 1)

      r_rev = run_cli(DELIVERY_CLI, [
          "build-client-pack", "--manifest", str(man), "--client-name", "Acme Partnerships",
          "--client-email", "partners@acme.example", "--agent-email", "beacon@cue.ai",
          "--campaign-name", "Q4 Launch", "--revision-round", "3", "--max-revisions", "2",
          "--approval-deadline", "2026-12-03T18:00:00Z", "--verify-checksums", "--output", str(draft_out),
      ])
      self.assertEqual(r_rev.returncode, 0, r_rev.stderr)
      d_doc = json.loads(draft_out.read_text(encoding="utf-8"))
      self.assertEqual(d_doc["status"], "DRAFT_REQUIRES_USER_APPROVAL")
      self.assertTrue(d_doc["scope_warning"])
      self.assertIn("Scope Notice", d_doc["body"])

      # Modify 1 byte of media asset on disk -> stage-release --verify-checksums blocks (exit 2)!
      media.write_bytes(b"FINAL_RENDER_BYTES_V2_TAMPERED")
      r_tamp = run_cli(DELIVERY_CLI, [
          "stage-release", "--manifest", str(man), "--schedule-file", str(sched),
          "--min-platform-gap-hours", "12", "--verify-checksums",
          "--now-iso", "2026-12-01T00:00:00Z", "--output", str(out),
      ])
      self.assertEqual(r_tamp.returncode, 2)
      self.assertIn("ASSET_TAMPERED_OR_MODIFIED", " ".join(json.loads(out.read_text(encoding="utf-8"))["errors"]))

  def test_log_delivery_dedup_and_postmortem_zero_division_safety(self):
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      ledger = td / "ledger.json"
      rcpt = td / "rcpt.json"

      r1 = run_cli(DELIVERY_CLI, [
          "log-delivery", "--ledger", str(ledger), "--delivery-id", "del_1",
          "--pillar-id", "pil_1", "--asset-id", "yt_1", "--platform", "youtube_long",
          "--published-url", "https://youtube.com/watch?v=abc",
          "--published-at", "2026-12-04T15:00:00+07:00", "--output", str(rcpt),
      ])
      self.assertEqual(r1.returncode, 0, r1.stderr)
      rec = json.loads(rcpt.read_text(encoding="utf-8"))["record"]
      self.assertEqual(rec["published_at_utc"], "2026-12-04T08:00:00+00:00")
      self.assertEqual(rec["check_24h_at"], "2026-12-05T08:00:00+00:00")
      self.assertEqual(rec["check_7d_at"], "2026-12-11T08:00:00+00:00")

      # Duplicate delivery_id skipped cleanly
      r2 = run_cli(DELIVERY_CLI, [
          "log-delivery", "--ledger", str(ledger), "--delivery-id", "del_1",
          "--pillar-id", "pil_1", "--asset-id", "yt_1", "--platform", "youtube_long",
          "--published-url", "https://youtube.com/watch?v=abc",
          "--published-at", "2026-12-04T15:00:00+07:00", "--output", str(rcpt),
      ])
      self.assertEqual(r2.returncode, 0)
      self.assertEqual(json.loads(rcpt.read_text(encoding="utf-8"))["action"], "SKIPPED_DUPLICATE")

      # Zero impressions / zero views / zero benchmarks handled without ZeroDivisionError
      metrics = td / "metrics_zero.json"
      pm_out = td / "pm.json"
      dr_out = td / "dream.json"
      metrics.write_text(json.dumps({
          "session_id": "pm_zero",
          "window_label": "T+24h",
          "benchmarks": {"target_ctr_pct": 0, "target_retention_pct": 0, "target_engagement_pct": 0},
          "items": [{
              "delivery_id": "del_1", "platform": "youtube_long", "format": "long_video",
              "topic_pillar": "ai_ops", "hook_style": "data_proof",
              "impressions": 0, "clicks_or_views": 0, "avg_retention_pct": None, "engagements": 0,
          }],
      }), encoding="utf-8")
      r_pm = run_cli(DELIVERY_CLI, [
          "postmortem-to-dream", "--metrics-file", str(metrics),
          "--now-iso", "2026-12-05T09:00:00Z", "--output", str(pm_out),
          "--dream-insights-output", str(dr_out),
      ])
      self.assertEqual(r_pm.returncode, 0, r_pm.stderr)
      self.assertEqual(json.loads(pm_out.read_text(encoding="utf-8"))["items"][0]["verdict"], "INSUFFICIENT_DATA")

      # Single underperforming hook style still emits underperforming_hook_style_to_avoid to Dream Memory
      metrics_flop = td / "metrics_flop.json"
      metrics_flop.write_text(json.dumps({
          "session_id": "pm_single_flop",
          "window_label": "T+7d",
          "benchmarks": {"target_ctr_pct": 5.0, "target_retention_pct": 50.0, "target_engagement_pct": 4.0},
          "items": [{
              "delivery_id": "del_flop", "platform": "youtube_long", "format": "long_video",
              "topic_pillar": "ai_ops", "hook_style": "slow_throat_clear",
              "impressions": 10000, "clicks_or_views": 200, "avg_retention_pct": 25.0, "engagements": 2,
          }],
      }), encoding="utf-8")
      pm_flop = td / "pm_flop.json"
      dr_flop = td / "dream_flop.json"
      r_flop = run_cli(DELIVERY_CLI, [
          "postmortem-to-dream", "--metrics-file", str(metrics_flop),
          "--now-iso", "2026-12-05T09:00:00Z", "--output", str(pm_flop),
          "--dream-insights-output", str(dr_flop),
      ])
      self.assertEqual(r_flop.returncode, 0, r_flop.stderr)
      flop_keys = [i["key"] for i in json.loads(dr_flop.read_text(encoding="utf-8"))["extracted_insights"]]
      self.assertIn("underperforming_hook_style_to_avoid", flop_keys)

      # Malformed manifest asset metadata is blocked cleanly (exit 2) even when --verify-checksums is omitted
      bad_core = {
          "schema_version": "1.0",
          "platform": "cue-by-manus",
          "status": "READY_FOR_DELIVERY",
          "pillar_id": "pil_bad",
          "sponsored": False,
          "derivatives": [{"asset_id": "a1", "platform": "youtube_long"}],
          "assets": [{"asset_id": "a1"}],  # missing path, sha256, size_bytes
      }
      bad_manifest = dict(bad_core)
      bad_manifest["manifest_digest"] = hashlib.sha256(
          json.dumps(bad_core, sort_keys=True, separators=(",", ":")).encode("utf-8")
      ).hexdigest()
      bad_mpath = td / "bad_manifest.json"
      bad_mpath.write_text(json.dumps(bad_manifest), encoding="utf-8")
      bad_pack_out = td / "bad_pack.json"
      r_bad = run_cli(DELIVERY_CLI, [
          "build-client-pack", "--manifest", str(bad_mpath),
          "--client-name", "Client", "--client-email", "c@example.com",
          "--agent-email", "beacon@cue.im", "--campaign-name", "Test",
          "--revision-round", "1", "--max-revisions", "2",
          "--approval-deadline", "2026-12-10T17:00:00Z",
          "--now-iso", "2026-12-01T12:00:00Z", "--output", str(bad_pack_out),
      ])
      self.assertEqual(r_bad.returncode, 2, r_bad.stderr)
      self.assertIn("INVALID_ASSET_METADATA", " ".join(json.loads(bad_pack_out.read_text(encoding="utf-8"))["errors"]))


class TestFull4AgentContentStudioEndToEndPipeline(unittest.TestCase):
  def test_full_4_agent_research_to_delivery_and_dream_memory_loop(self):
    """End-to-end integration test across ALL 4 creator skills + Credit Guard + Dream Group Orchestrator."""
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)

      # 0. Initialize shared /cue-credit-guard squad budget
      cg_state = td / "guard_state.json"
      self.assertEqual(run_cli(CREDIT_CLI, [
          "init", "--task-id", "studio_ep42", "--goal", "Ship 4-agent creator episode",
          "--max-steps", "20", "--max-retries", "2", "--max-browser-loads", "6",
          "--max-credits", "40", "--output", str(cg_state),
      ]).returncode, 0)

      # --- HOP 1: AGENT 1 (RADAR — cue-creator-research-scout) ---
      raw_signals = td / "raw_signals.json"
      raw_signals.write_text(json.dumps([{
          "id": "sig_ep42",
          "title": "How 4 Cue Agents Run a Solo Creator Studio",
          "source_url": "https://creators.example.com/4-agent-studio",
          "platform": "youtube",
          "published_at": "2026-11-27T12:00:00Z",
          "velocity_score": 92,
          "audience_fit": 96,
          "novelty_score": 88,
          "saturation_score": 18,
          "tags": ["cue", "content-creator", "multi-agent"],
      }]), encoding="utf-8")
      shortlist = td / "shortlist.json"
      self.assertEqual(run_cli(RESEARCH_CLI, [
          "score-signals", "--signals-file", str(raw_signals), "--max-age-days", "14",
          "--min-score", "70", "--top-n", "3", "--now-iso", "2026-11-28T12:00:00Z",
          "--output", str(shortlist),
      ]).returncode, 0)

      draft_claims = td / "draft_claims.json"
      draft_claims.write_text(json.dumps([{
          "claim_id": "CLM-42",
          "claim": "68% of viewer drop-off happens in the first 3 seconds without a visual hook.",
          "quote_or_stat": "68% drop before 0:03 in 2026 retention benchmark",
          "source_url": "https://creators.example.com/retention-2026",
          "source_tier": "primary",
          "published_at": "2026-10-01T00:00:00Z",
          "retrieved_at": "2026-11-28T10:00:00Z",
      }]), encoding="utf-8")
      verified_claims = td / "verified_claims.json"
      self.assertEqual(run_cli(RESEARCH_CLI, [
          "verify-claims", "--claims-file", str(draft_claims), "--max-source-age-days", "180",
          "--require-primary-for-stats", "--now-iso", "2026-11-28T12:00:00Z",
          "--output", str(verified_claims),
      ]).returncode, 0)

      research_brief = td / "research_brief.json"
      hop1_facts = td / "hop1_facts.json"
      self.assertEqual(run_cli(RESEARCH_CLI, [
          "build-brief", "--topic-id", "sig_ep42", "--shortlist-file", str(shortlist),
          "--verified-claims-file", str(verified_claims), "--target-audience", "Solo video creators",
          "--primary-format", "short_video", "--angle", "Exact 4-hop verification numbers",
          "--now-iso", "2026-11-28T12:00:00Z", "--output", str(research_brief),
          "--handoff-facts-output", str(hop1_facts),
      ]).returncode, 0)

      # Hop 1 -> Hop 2 signed handoff via /cue-dream-group-orchestrator
      pkt1 = td / "handoff_1_to_2.json"
      chk1 = td / "check_1_to_2.json"
      self.assertEqual(run_cli(DREAM_CLI, [
          "create-handoff", "--from-agent", "Radar-Scout", "--to-agent", "Quill-Script",
          "--task-id", "studio_ep42", "--objective", "Write & audit 30s short script",
          "--facts-file", str(hop1_facts), "--hop", "1", "--max-hops", "3",
          "--credits-remaining", "32", "--ttl-minutes", "120",
          "--now-iso", "2026-11-28T12:05:00Z", "--output", str(pkt1),
      ]).returncode, 0)
      self.assertEqual(run_cli(DREAM_CLI, [
          "validate-handoff", "--packet", str(pkt1),
          "--now-iso", "2026-11-28T12:10:00Z", "--output", str(chk1),
      ]).returncode, 0)

      # --- HOP 2: AGENT 2 (QUILL — cue-creator-script-architect) ---
      script_draft = td / "script_draft.json"
      script_draft.write_text(json.dumps({
          "script_id": "scr_ep42",
          "title": "Why 4 Cue Agents Beat Solo Burnout",
          "format": "short_video",
          "target_duration_secs": 30,
          "sections": [
              {
                  "id": "S1", "role": "hook",
                  "narration": "68% of viewers swipe away in 3 seconds if your opening drags.",
                  "on_screen_text": "68% GONE IN 3S",
                  "visual_cue": "Retention graph cliff drop",
                  "cited_claim_ids": ["CLM-42"],
              },
              {
                  "id": "S2", "role": "body",
                  "narration": (
                      "Instead of one messy prompt, split research to Radar, timed scripting to Quill, "
                      "subtitle and multi-platform quality checks to Frame, and delivery approvals to Beacon "
                      "inside one Cue Group Chat with verified handoffs."
                  ),
                  "on_screen_text": "4 CUE AGENTS",
                  "visual_cue": "Animated 4-agent group chat flow",
                  "cited_claim_ids": [],
              },
              {
                  "id": "S3", "role": "cta",
                  "narration": (
                      "Grab the free four-agent Cue studio checklist linked below, wire up Radar, Quill, Frame, "
                      "and Beacon in your Group Chat, and launch cleaner videos this week."
                  ),
                  "on_screen_text": "GET CHECKLIST",
                  "visual_cue": "Show checklist download link",
                  "cited_claim_ids": [],
              },
          ],
      }), encoding="utf-8")
      script_audit = td / "script_audit.json"
      r_sa = run_cli(SCRIPT_CLI, [
          "audit-script", "--script-file", str(script_draft), "--research-brief", str(research_brief),
          "--wpm", "150", "--tolerance-pct", "20", "--max-hook-secs", "6",
          "--max-monologue-secs", "25", "--output", str(script_audit),
      ])
      self.assertEqual(r_sa.returncode, 0, f"stderr={r_sa.stderr} audit={script_audit.read_text(encoding='utf-8')}")

      storyboard_md = td / "storyboard.md"
      hop2_facts = td / "hop2_facts.json"
      self.assertEqual(run_cli(SCRIPT_CLI, [
          "export-storyboard", "--script-file", str(script_draft), "--audit-file", str(script_audit),
          "--output", str(storyboard_md), "--handoff-facts-output", str(hop2_facts),
      ]).returncode, 0)

      # Hop 2 -> Hop 3 signed handoff
      pkt2 = td / "handoff_2_to_3.json"
      chk2 = td / "check_2_to_3.json"
      self.assertEqual(run_cli(DREAM_CLI, [
          "create-handoff", "--from-agent", "Quill-Script", "--to-agent", "Frame-ProdQA",
          "--task-id", "studio_ep42", "--objective", "Validate SRT, audit repurposing, sign manifest",
          "--facts-file", str(hop2_facts), "--hop", "2", "--max-hops", "3",
          "--credits-remaining", "24", "--ttl-minutes", "120",
          "--now-iso", "2026-11-28T12:20:00Z", "--output", str(pkt2),
      ]).returncode, 0)
      self.assertEqual(run_cli(DREAM_CLI, [
          "validate-handoff", "--packet", str(pkt2),
          "--now-iso", "2026-11-28T12:25:00Z", "--output", str(chk2),
      ]).returncode, 0)

      # --- HOP 3: AGENT 3 (FRAME — cue-creator-production-qa) ---
      srt_file = td / "ep42.srt"
      srt_file.write_text(
          "1\n00:00:00,000 --> 00:00:03,000\n68% of viewers swipe away\nin 3 seconds.\n\n"
          "2\n00:00:03,100 --> 00:00:06,500\nSplit your studio across\nfour Cue agents instead.\n",
          encoding="utf-8",
      )
      srt_qa = td / "srt_qa.json"
      self.assertEqual(run_cli(PROD_CLI, [
          "validate-srt", "--srt-file", str(srt_file),
          "--max-line-chars", "28", "--max-lines", "2", "--max-cps", "22", "--output", str(srt_qa),
      ]).returncode, 0)

      video_art = td / "ep42_short.mp4"
      video_art.write_bytes(b"MP4_VERIFIED_CONTENT_EP42")
      repurpose_pack = td / "repurpose_pack.json"
      repurpose_pack.write_text(json.dumps({
          "pillar_id": "pil_ep42",
          "pillar_title": "4 Cue Agents Studio",
          "sponsored": True,
          "sponsor_name": "Acme Mic",
          "utm_campaign": "ep42_studio",
          "derivatives": [
              {
                  "asset_id": "sh_ep42",
                  "platform": "youtube_shorts",
                  "title": "Why 4 Cue Agents Beat 1 Prompt",
                  "body": "Sponsored by Acme Mic. Full 4-agent Cue studio checklist in bio.",
                  "hashtags": ["#CueByManus", "#Shorts"],
                  "cta_url": "https://example.com/ep42?utm_source=yt&utm_medium=shorts&utm_campaign=ep42_studio",
                  "media_files": [str(video_art)],
                  "license_cleared": True,
              },
              {
                  "asset_id": "li_ep42",
                  "platform": "linkedin_post",
                  "body": "Paid partnership with Acme Mic. Here is how our 4-agent Cue Group Chat separates research, timed scripting, SRT QA, and release approvals.",
                  "hashtags": ["#ContentStrategy", "#AIWorkflow"],
                  "cta_url": "https://example.com/ep42?utm_source=linkedin&utm_medium=post&utm_campaign=ep42_studio",
                  "media_files": [],
                  "license_cleared": True,
              },
          ],
      }), encoding="utf-8")
      rep_qa = td / "rep_qa.json"
      self.assertEqual(run_cli(PROD_CLI, [
          "audit-repurpose", "--pack-file", str(repurpose_pack),
          "--max-copy-overlap", "0.85", "--require-utm", "--verify-files", "--output", str(rep_qa),
      ]).returncode, 0)

      manifest = td / "delivery_manifest.json"
      hop3_facts = td / "hop3_facts.json"
      self.assertEqual(run_cli(PROD_CLI, [
          "build-manifest", "--pack-file", str(repurpose_pack), "--qa-report", str(rep_qa),
          "--srt-reports", str(srt_qa), "--now-iso", "2026-11-28T12:30:00Z",
          "--output", str(manifest), "--handoff-facts-output", str(hop3_facts),
      ]).returncode, 0)

      # Hop 3 -> Hop 4 signed handoff (hop 3/3)
      pkt3 = td / "handoff_3_to_4.json"
      chk3 = td / "check_3_to_4.json"
      self.assertEqual(run_cli(DREAM_CLI, [
          "create-handoff", "--from-agent", "Frame-ProdQA", "--to-agent", "Beacon-Delivery",
          "--task-id", "studio_ep42", "--objective", "Stage publish approval & sponsor pack",
          "--facts-file", str(hop3_facts), "--hop", "3", "--max-hops", "3",
          "--credits-remaining", "15", "--ttl-minutes", "120",
          "--now-iso", "2026-11-28T12:35:00Z", "--output", str(pkt3),
      ]).returncode, 0)
      self.assertEqual(run_cli(DREAM_CLI, [
          "validate-handoff", "--packet", str(pkt3),
          "--now-iso", "2026-11-28T12:40:00Z", "--output", str(chk3),
      ]).returncode, 0)

      # --- HOP 4: AGENT 4 (BEACON — cue-creator-delivery-ops) ---
      rel_sched = td / "release_schedule.json"
      rel_sched.write_text(json.dumps([
          {
              "asset_id": "sh_ep42", "platform": "youtube_shorts", "channel_account": "@studio_yt",
              "publish_at": "2026-12-01T16:00:00Z", "embargo_until": "2026-12-01T14:00:00Z",
              "sponsor_approval_confirmed": True,
          },
          {
              "asset_id": "li_ep42", "platform": "linkedin_post", "channel_account": "@studio_li",
              "publish_at": "2026-12-01T16:30:00Z", "embargo_until": "2026-12-01T14:00:00Z",
              "sponsor_approval_confirmed": True,
          },
      ]), encoding="utf-8")
      pub_brief = td / "publish_brief.json"
      self.assertEqual(run_cli(DELIVERY_CLI, [
          "stage-release", "--manifest", str(manifest), "--schedule-file", str(rel_sched),
          "--min-platform-gap-hours", "12", "--verify-checksums",
          "--now-iso", "2026-11-28T12:45:00Z", "--output", str(pub_brief),
      ]).returncode, 0)
      self.assertEqual(json.loads(pub_brief.read_text(encoding="utf-8"))["status"], "AWAITING_USER_PUBLISH_APPROVAL")

      # After human approval, log live delivery + run T+7d postmortem -> Dream Memory consolidation!
      ledger = td / "delivery_ledger.json"
      rcpt = td / "receipt.json"
      self.assertEqual(run_cli(DELIVERY_CLI, [
          "log-delivery", "--ledger", str(ledger), "--delivery-id", "del_sh_ep42",
          "--pillar-id", "pil_ep42", "--asset-id", "sh_ep42", "--platform", "youtube_shorts",
          "--published-url", "https://youtube.com/shorts/ep42live",
          "--published-at", "2026-12-01T16:00:00Z", "--output", str(rcpt),
      ]).returncode, 0)

      t7d_metrics = td / "t7d_metrics.json"
      t7d_metrics.write_text(json.dumps({
          "session_id": "sess_ep42_t7d",
          "window_label": "T+7d",
          "benchmarks": {"target_ctr_pct": 5.0, "target_retention_pct": 50.0, "target_engagement_pct": 4.0},
          "items": [
              {
                  "delivery_id": "del_sh_ep42", "platform": "youtube_shorts", "format": "short_video",
                  "topic_pillar": "multi_agent_creator_ops", "hook_style": "contrarian_stat_hook",
                  "impressions": 50000, "clicks_or_views": 4500, "avg_retention_pct": 66.0,
                  "engagements": 315, "conversions": 60,
              },
              {
                  "delivery_id": "del_li_ep42", "platform": "linkedin_post", "format": "newsletter",
                  "topic_pillar": "generic_gear_talk", "hook_style": "soft_story_opener",
                  "impressions": 10000, "clicks_or_views": 250, "avg_retention_pct": None,
                  "engagements": 4, "conversions": 0,
              },
          ],
      }), encoding="utf-8")
      pm_report = td / "postmortem.json"
      dream_insights = td / "dream_insights.json"
      self.assertEqual(run_cli(DELIVERY_CLI, [
          "postmortem-to-dream", "--metrics-file", str(t7d_metrics),
          "--now-iso", "2026-12-08T16:00:00Z", "--output", str(pm_report),
          "--dream-insights-output", str(dream_insights),
      ]).returncode, 0)

      # Feed Beacon's Dream output DIRECTLY into /cue-dream-group-orchestrator dream-consolidate + export-context!
      profile = td / "user_profile.json"
      dream_diff = td / "dream_diff.json"
      startup_ctx = td / "startup_context.md"
      r_dc = run_cli(DREAM_CLI, [
          "dream-consolidate", "--profile", str(profile), "--insights-file", str(dream_insights),
          "--min-confidence", "0.75", "--max-episodic-days", "60",
          "--now-iso", "2026-12-08T16:05:00Z", "--output", str(dream_diff),
      ])
      self.assertEqual(r_dc.returncode, 0, r_dc.stderr)
      self.assertGreaterEqual(json.loads(dream_diff.read_text(encoding="utf-8"))["added_count"], 3)

      self.assertEqual(run_cli(DREAM_CLI, [
          "export-context", "--profile", str(profile), "--max-facts", "10", "--output", str(startup_ctx),
      ]).returncode, 0)
      ctx_md = startup_ctx.read_text(encoding="utf-8")
      self.assertIn("contrarian_stat_hook", ctx_md)
      self.assertIn("multi_agent_creator_ops", ctx_md)

      # Final /cue-credit-guard evidence gate passes across all 4 agents' deliverables!
      ev_claims = td / "final_evidence_claims.json"
      ev_claims.write_text(json.dumps([
          {"claim": "Hop 1 Research Brief", "artifact_path": str(research_brief), "required_keys": ["brief_id", "verified_claim_ids"]},
          {"claim": "Hop 2 Storyboard", "artifact_path": str(storyboard_md), "min_bytes": 100},
          {"claim": "Hop 3 Signed Manifest", "artifact_path": str(manifest), "required_keys": ["manifest_digest", "assets"]},
          {"claim": "Hop 4 Publish Brief", "artifact_path": str(pub_brief), "required_keys": ["status", "releases"]},
          {"claim": "Dream Startup Context", "artifact_path": str(startup_ctx), "min_bytes": 50},
      ]), encoding="utf-8")
      ev_rep = td / "ev_rep.json"
      r_ev = run_cli(CREDIT_CLI, [
          "verify-evidence", "--state", str(cg_state), "--claims-file", str(ev_claims), "--output", str(ev_rep),
      ])
      self.assertEqual(r_ev.returncode, 0, r_ev.stderr)
      self.assertTrue(json.loads(ev_rep.read_text(encoding="utf-8"))["passed"])


if __name__ == "__main__":
  unittest.main()
