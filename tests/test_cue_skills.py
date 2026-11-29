"""Comprehensive automated test suite for the Cue by Manus Useful Skills Pack.

Tests:
  1. Spec validation, stdlib-only compliance, and .skill/.zip packaging integrity.
  2. Real CLI subprocess tests + edge cases across all 6 bundled Python scripts.
"""

import ast
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from datetime import datetime, timedelta, tzinfo
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = ROOT / "skills"
CREATOR_SKILLS_DIR = ROOT / "content-creator-studio" / "skills"
DIST_DIR = ROOT / "dist"


def run_cli(script_path: Path, args: list[str]) -> subprocess.CompletedProcess:
  return subprocess.run(
      [sys.executable, str(script_path), *args],
      capture_output=True,
      text=True,
      check=False,
  )


class TestPackagingAndSpec(unittest.TestCase):
  def test_validate_and_package_all_eleven_skills(self):
    res = run_cli(ROOT / "scripts" / "package_and_validate.py", [])
    self.assertEqual(res.returncode, 0, msg=f"stderr={res.stderr}\nstdout={res.stdout}")
    self.assertIn("Validated 11 Cue by Manus skills", res.stdout)

    core_skills = [
        "cue-credit-guard",
        "cue-call-and-email-ops",
        "cue-wallet-deal-sniper",
        "cue-inbox-subscription-defender",
        "cue-routine-calendar-autopilot",
        "cue-dream-group-orchestrator",
    ]
    creator_skills = [
        "cue-creator-research-scout",
        "cue-creator-script-architect",
        "cue-creator-science-shorts",
        "cue-creator-production-qa",
        "cue-creator-delivery-ops",
    ]
    expected_skills = [*core_skills, *creator_skills]
    for name in core_skills:
      self.assertTrue((SKILLS_DIR / name / "SKILL.md").exists(), f"Missing core skill in skills/{name}")
      self.assertFalse(any((SKILLS_DIR / name).rglob("__pycache__")), f"__pycache__ left in skills/{name}")
    for name in creator_skills:
      self.assertTrue(
          (CREATOR_SKILLS_DIR / name / "SKILL.md").exists(),
          f"Missing creator skill in content-creator-studio/skills/{name}",
      )
      self.assertFalse((SKILLS_DIR / name).exists(), f"Creator skill {name} should live in content-creator-studio/skills/")
      self.assertFalse(
          any((CREATOR_SKILLS_DIR / name).rglob("__pycache__")),
          f"__pycache__ left in content-creator-studio/skills/{name}",
      )
    for name in expected_skills:
      for ext in (".skill", ".zip"):
        arc = DIST_DIR / f"{name}{ext}"
        self.assertTrue(arc.exists(), f"Missing archive {arc}")
        with zipfile.ZipFile(arc, "r") as zf:
          self.assertIsNone(zf.testzip())
          names = set(zf.namelist())
          self.assertIn(f"{name}/SKILL.md", names)
          self.assertFalse(any("__pycache__" in n or n.endswith(".pyc") for n in names))
          for zi in zf.infolist():
            self.assertEqual(zi.create_system, 3, f"Expected Unix create_system in {arc}:{zi.filename}")
            mode = (zi.external_attr >> 16) & 0o777
            if "/scripts/" in zi.filename and zi.filename.endswith(".py"):
              self.assertEqual(mode, 0o755, f"Expected 0o755 on {zi.filename}")
            else:
              self.assertEqual(mode, 0o644, f"Expected 0o644 on {zi.filename}")
            self.assertNotIn(b"\r\n", zf.read(zi.filename), f"CRLF found in {arc}:{zi.filename}")

    pack = DIST_DIR / "cue-by-manus-useful-skills-pack.zip"
    self.assertTrue(pack.exists())
    with zipfile.ZipFile(pack, "r") as zf:
      names = set(zf.namelist())
      for name in expected_skills:
        self.assertIn(f"{name}/SKILL.md", names)

    creator_pack = DIST_DIR / "cue-creator-studio-squad-pack.zip"
    self.assertTrue(creator_pack.exists())
    with zipfile.ZipFile(creator_pack, "r") as zf:
      names = set(zf.namelist())
      for name in creator_skills:
        self.assertIn(f"{name}/SKILL.md", names)
      self.assertNotIn("cue-credit-guard/SKILL.md", names)

  def test_all_skill_clis_help_exits_zero_for_root_and_all_subcommands(self):
    scripts = sorted([
        *SKILLS_DIR.rglob("scripts/*.py"),
        *CREATOR_SKILLS_DIR.rglob("scripts/*.py"),
    ])
    self.assertEqual(len(scripts), 11)
    for script_path in scripts:
      tree = ast.parse(script_path.read_text(encoding="utf-8"), filename=str(script_path))
      subcommands: list[str] = []
      for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "add_parser"
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
          subcommands.append(node.args[0].value)

      root_res = run_cli(script_path, ["--help"])
      self.assertEqual(root_res.returncode, 0, f"{script_path} --help failed: {root_res.stderr}")
      self.assertIn("usage:", root_res.stdout)
      self.assertNotIn("Traceback", root_res.stderr)
      self.assertNotIn("%%", root_res.stdout)

      for subcmd in subcommands:
        sub_res = run_cli(script_path, [subcmd, "--help"])
        self.assertEqual(sub_res.returncode, 0, f"{script_path} {subcmd} --help failed: {sub_res.stderr}")
        self.assertIn("usage:", sub_res.stdout)
        self.assertNotIn("Traceback", sub_res.stderr)
        self.assertNotIn("%%", sub_res.stdout)


class TestCueCreditGuard(unittest.TestCase):
  SCRIPT = SKILLS_DIR / "cue-credit-guard" / "scripts" / "credit_guard.py"

  def test_budget_soft_warn_hard_stop_and_retry_loop(self):
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      state = td / "state.json"
      out = td / "step.json"

      # Reject invalid budget
      bad = run_cli(self.SCRIPT, [
          "init", "--task-id", "t0", "--goal", "bad",
          "--max-steps", "0", "--max-retries", "2",
          "--max-browser-loads", "2", "--max-credits", "10", "--output", str(state),
      ])
      self.assertEqual(bad.returncode, 1)

      # Valid init
      ok = run_cli(self.SCRIPT, [
          "init", "--task-id", "t1", "--goal", "Compare flights",
          "--max-steps", "5", "--max-retries", "2",
          "--max-browser-loads", "1", "--max-credits", "10.0", "--output", str(state),
      ])
      self.assertEqual(ok.returncode, 0, ok.stderr)

      # Step 1: ok browser load
      r1 = run_cli(self.SCRIPT, [
          "log-action", "--state", str(state), "--action-type", "browser",
          "--target", "https://trip.com/flights", "--params-json", '{"b":2,"a":1}',
          "--status", "ok", "--credits", "2.5", "--output", str(out),
      ])
      self.assertEqual(r1.returncode, 0, r1.stderr)
      d1 = json.loads(out.read_text(encoding="utf-8"))
      self.assertEqual(d1["decision"], "CONTINUE")

      # Step 2: browser load cap exceeded (max_browser_loads=1 -> load #2 trips!)
      r2 = run_cli(self.SCRIPT, [
          "log-action", "--state", str(state), "--action-type", "browser",
          "--target", "https://trip.com/hotels", "--params-json", "{}",
          "--status", "ok", "--credits", "1.0", "--output", str(out),
      ])
      self.assertEqual(r2.returncode, 2)
      d2 = json.loads(out.read_text(encoding="utf-8"))
      self.assertEqual(d2["decision"], "HARD_STOP")
      self.assertTrue(any("HARD_STOP_BROWSER_LOADS" in x for x in d2["hard_stop_reasons"]))

      # Alternating A -> B -> A failure loop caught by canonical fingerprint!
      r3 = run_cli(self.SCRIPT, [
          "log-action", "--state", str(state), "--action-type", "api",
          "--target", "https://api.example/x", "--params-json", '{"k":"v","n":1}',
          "--status", "error", "--credits", "1.0", "--output", str(out),
      ])
      self.assertEqual(r3.returncode, 0)
      r4 = run_cli(self.SCRIPT, [
          "log-action", "--state", str(state), "--action-type", "api",
          "--target", "https://api.example/y", "--params-json", "{}",
          "--status", "ok", "--credits", "4.0", "--output", str(out),
      ])
      # 4/5 steps = 80% AND 8.5/10 credits = 85% -> SOFT_WARN_BUDGET
      self.assertEqual(r4.returncode, 0)
      d4 = json.loads(out.read_text(encoding="utf-8"))
      self.assertEqual(d4["decision"], "SOFT_WARN_BUDGET")

      # Repeat failing action A with keys in reversed order (still same canonical fingerprint!)
      r5 = run_cli(self.SCRIPT, [
          "log-action", "--state", str(state), "--action-type", "api",
          "--target", "HTTPS://API.EXAMPLE/X", "--params-json", '{"n":1,"k":"v"}',
          "--status", "error", "--credits", "2.0", "--output", str(out),
      ])
      self.assertEqual(r5.returncode, 2)
      d5 = json.loads(out.read_text(encoding="utf-8"))
      reasons_joined = " ".join(d5["hard_stop_reasons"])
      self.assertIn("HARD_STOP_RETRY_LOOP", reasons_joined)
      self.assertIn("HARD_STOP_CREDITS", reasons_joined)
      self.assertIn("HARD_STOP_STEPS", reasons_joined)

  def test_evidence_gate_pass_and_fail_edge_cases(self):
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      state = td / "state.json"
      run_cli(self.SCRIPT, [
          "init", "--task-id", "ev1", "--goal", "Verify artifacts",
          "--max-steps", "5", "--max-retries", "2",
          "--max-browser-loads", "2", "--max-credits", "10", "--output", str(state),
      ])

      good_art = td / "result.json"
      good_art.write_text(json.dumps({"ranked_at": "2026-12-01", "qualified": ["A"]}), encoding="utf-8")
      empty_art = td / "empty.txt"
      empty_art.write_text("", encoding="utf-8")
      stale_art = td / "stale.txt"
      stale_art.write_text("old data", encoding="utf-8")
      os.utime(stale_art, (1000000000, 1000000000))

      # Fail gate with empty file + stale file + missing key + missing file
      claims_bad = td / "claims_bad.json"
      claims_bad.write_text(json.dumps([
          {"claim": "good json missing key", "artifact_path": str(good_art), "required_keys": ["missing_k"]},
          {"claim": "empty file", "artifact_path": str(empty_art), "min_bytes": 10},
          {"claim": "stale file", "artifact_path": str(stale_art)},
          {"claim": "missing file", "artifact_path": str(td / "nope.png")},
      ]), encoding="utf-8")
      ev_out = td / "ev_report.json"
      res_fail = run_cli(self.SCRIPT, [
          "verify-evidence", "--state", str(state), "--claims-file", str(claims_bad), "--output", str(ev_out),
      ])
      self.assertEqual(res_fail.returncode, 2)
      rep = json.loads(ev_out.read_text(encoding="utf-8"))
      self.assertFalse(rep["passed"])
      self.assertEqual(rep["failed_claims"], 4)

      # Empty claims array rejected with code 1
      empty_claims = td / "claims_empty.json"
      empty_claims.write_text("[]", encoding="utf-8")
      res_empty = run_cli(self.SCRIPT, [
          "verify-evidence", "--state", str(state), "--claims-file", str(empty_claims), "--output", str(ev_out),
      ])
      self.assertEqual(res_empty.returncode, 1)

      # Pass gate + summary export
      claims_ok = td / "claims_ok.json"
      claims_ok.write_text(json.dumps([
          {"claim": "ranked offers", "artifact_path": str(good_art), "min_bytes": 10, "required_keys": ["ranked_at", "qualified"]},
          {"claim": "preexisting ok", "artifact_path": str(stale_art), "allow_preexisting": True},
      ]), encoding="utf-8")
      res_ok = run_cli(self.SCRIPT, [
          "verify-evidence", "--state", str(state), "--claims-file", str(claims_ok), "--output", str(ev_out),
      ])
      self.assertEqual(res_ok.returncode, 0, res_ok.stderr)
      self.assertTrue(json.loads(ev_out.read_text(encoding="utf-8"))["passed"])

      sum_md = td / "summary.md"
      r_sum = run_cli(self.SCRIPT, ["summary", "--state", str(state), "--format", "markdown", "--output", str(sum_md)])
      self.assertEqual(r_sum.returncode, 0)
      self.assertIn("PASSED (2/2 claims)", sum_md.read_text(encoding="utf-8"))


class TestCueCallAndEmailOps(unittest.TestCase):
  SCRIPT = SKILLS_DIR / "cue-call-and-email-ops" / "scripts" / "comms_tracker.py"

  def test_brief_triage_scam_vip_and_ledger_flags(self):
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      brief = td / "brief.json"
      ledger = td / "ledger.json"
      out = td / "out.json"

      # Create brief
      r_b = run_cli(self.SCRIPT, [
          "create-brief", "--channel", "phone", "--counterparty", "Dental Studio",
          "--contact", "+1-415-555-0100", "--objective", "Book cleaning",
          "--max-quote", "150", "--currency", "USD", "--deadline", "2026-12-10",
          "--red-lines", "No whitening upsells", "--output", str(brief),
      ])
      self.assertEqual(r_b.returncode, 0, r_b.stderr)
      b_data = json.loads(brief.read_text(encoding="utf-8"))
      self.assertGreaterEqual(len(b_data["red_lines"]), 4)

      # Scam overrides urgency (asks to read back OTP while claiming fraud alert!)
      scam_txt = td / "scam.txt"
      scam_txt.write_text("Urgent fraud alert! Please read me the OTP verification code right now.", encoding="utf-8")
      r_scam = run_cli(self.SCRIPT, [
          "triage-call", "--transcript-file", str(scam_txt), "--caller-number", "+1-800-000-0000", "--output", str(out),
      ])
      self.assertEqual(r_scam.returncode, 0)
      scam_res = json.loads(out.read_text(encoding="utf-8"))
      self.assertEqual(scam_res["category"], "SCAM_SUSPECTED")
      self.assertTrue(scam_res["do_not_disclose_warning"])
      self.assertFalse(scam_res["interrupt_user"])

      # VIP normalized phone match triggers URGENT_INTERRUPT
      vip_file = td / "vip.json"
      vip_file.write_text(json.dumps(["+1 (415) 555-0199"]), encoding="utf-8")
      vip_txt = td / "vip.txt"
      vip_txt.write_text("Hey checking in on dinner tonight.", encoding="utf-8")
      r_vip = run_cli(self.SCRIPT, [
          "triage-call", "--transcript-file", str(vip_txt),
          "--caller-number", "14155550199", "--vip-file", str(vip_file), "--output", str(out),
      ])
      self.assertEqual(r_vip.returncode, 0)
      vip_res = json.loads(out.read_text(encoding="utf-8"))
      self.assertEqual(vip_res["category"], "URGENT_INTERRUPT")
      self.assertTrue(vip_res["vip_matched"])
      self.assertTrue(vip_res["interrupt_user"])

      # Spam blocked cleanly
      spam_txt = td / "spam.txt"
      spam_txt.write_text("Limited-time offer! Press 1 to speak about pre-approved loan.", encoding="utf-8")
      r_spam = run_cli(self.SCRIPT, [
          "triage-call", "--transcript-file", str(spam_txt), "--caller-number", "+1-999-111-2222", "--output", str(out),
      ])
      self.assertEqual(r_spam.returncode, 0)
      self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["category"], "SPAM_BLOCK")

      # Log interaction: over budget + booking claimed without confirmation code
      r_log = run_cli(self.SCRIPT, [
          "log-interaction", "--ledger", str(ledger), "--brief", str(brief),
          "--channel", "phone", "--direction", "outbound", "--counterparty", "Dental Studio",
          "--summary", "Quoted $195 and said spot is reserved",
          "--quoted-amount", "195", "--currency", "USD", "--booking-claimed",
          "--followup-date", "2026-12-03", "--output", str(out),
      ])
      self.assertEqual(r_log.returncode, 0)
      logged = json.loads(out.read_text(encoding="utf-8"))["logged"]
      self.assertTrue(logged["needs_approval"])
      joined_flags = " ".join(logged["audit_flags"])
      self.assertIn("OVER_BUDGET_QUOTE", joined_flags)
      self.assertIn("MISSING_CONFIRMATION_CODE", joined_flags)

      # Export Markdown digest
      dig = td / "digest.md"
      r_dig = run_cli(self.SCRIPT, ["export-digest", "--ledger", str(ledger), "--output", str(dig)])
      self.assertEqual(r_dig.returncode, 0)
      self.assertIn("Dental Studio", dig.read_text(encoding="utf-8"))


class TestCueWalletDealSniper(unittest.TestCase):
  SCRIPT = SKILLS_DIR / "cue-wallet-deal-sniper" / "scripts" / "deal_auditor.py"

  def test_compare_decimal_math_layout_and_hidden_fees(self):
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      cands = td / "cands.json"
      out = td / "ranked.json"
      cands.write_text(json.dumps([
          {
              "id": "cheap-trap",
              "name": "Resort Fee Trap",
              "vendor": "OTA-A",
              "currency": "USD",
              "base_price": "180.10",
              "fees": {"resort_fee": "90.20", "tax": "35.00"},
              "free_cancellation": True,
              "tags": ["wifi", "gym"],
              "capacity_by_layout": {"classroom": 20, "theater": 80},
              "source_url": "https://example.com/trap",
              "verified_at": "2026-11-28T10:00:00Z",
          },
          {
              "id": "real-winner",
              "name": "Honest Hotel",
              "vendor": "Trip.com",
              "currency": "USD",
              "base_price": "210.10",
              "fees": {"tax": "25.20"},
              "discount": "10.00",
              "free_cancellation": True,
              "tags": ["wifi", "gym"],
              "capacity_by_layout": {"classroom": 36, "theater": 70},
              "source_url": "https://example.com/win",
              "verified_at": "2026-11-28T10:00:00Z",
          },
          {
              "id": "wrong-currency",
              "name": "Yen Hotel",
              "vendor": "Local",
              "currency": "JPY",
              "base_price": "100",
              "fees": {},
              "free_cancellation": True,
              "tags": ["wifi", "gym"],
              "capacity_by_layout": {"classroom": 40},
              "source_url": "https://example.com/jp",
              "verified_at": "2026-11-28T10:00:00Z",
          },
      ]), encoding="utf-8")

      res = run_cli(self.SCRIPT, [
          "compare", "--candidates-file", str(cands), "--max-total", "250",
          "--currency", "USD", "--require-free-cancel", "--required-tags", "wifi,gym",
          "--min-layout-capacity", "classroom:30", "--output", str(out),
      ])
      self.assertEqual(res.returncode, 0, res.stderr)
      data = json.loads(out.read_text(encoding="utf-8"))
      self.assertEqual(data["qualified_count"], 1)
      self.assertEqual(data["qualified"][0]["id"], "real-winner")
      # Exact Decimal math: 210.10 + 25.20 - 10.00 == 225.30
      self.assertEqual(data["qualified"][0]["total_landed_cost"], "225.30")
      trap_disq = next(d for d in data["disqualified"] if d["id"] == "cheap-trap")
      self.assertTrue(any("OVER_BUDGET" in r for r in trap_disq["reasons"]))
      self.assertTrue(any("LAYOUT_CAPACITY_INSUFFICIENT" in r for r in trap_disq["reasons"]))

  def test_track_price_dedup_and_stage_checkout_guardrails(self):
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      watch = td / "watch.json"
      out = td / "dec.json"

      # Baseline snapshot at 1000 -> SILENT_SLEEP
      r1 = run_cli(self.SCRIPT, [
          "track-price", "--watch-file", str(watch), "--item-id", "flt1",
          "--price", "1000", "--currency", "USD", "--availability", "available",
          "--min-drop-amount", "80", "--min-drop-pct", "10", "--target-price", "900", "--output", str(out),
      ])
      self.assertEqual(r1.returncode, 0)
      self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["decision"], "SILENT_SLEEP")

      # Drop to 890 -> NOTIFY_USER
      r2 = run_cli(self.SCRIPT, [
          "track-price", "--watch-file", str(watch), "--item-id", "flt1",
          "--price", "890", "--currency", "USD", "--availability", "available",
          "--min-drop-amount", "80", "--min-drop-pct", "10", "--target-price", "900", "--output", str(out),
      ])
      self.assertEqual(r2.returncode, 0)
      self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["decision"], "NOTIFY_USER")

      # Repeat same 890 -> SILENT_SLEEP (no spam!)
      r3 = run_cli(self.SCRIPT, [
          "track-price", "--watch-file", str(watch), "--item-id", "flt1",
          "--price", "890", "--currency", "USD", "--availability", "available",
          "--min-drop-amount", "80", "--min-drop-pct", "10", "--target-price", "900", "--output", str(out),
      ])
      self.assertEqual(r3.returncode, 0)
      self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["decision"], "SILENT_SLEEP")

      # Stage checkout: Tier 4 crypto blocked (exit 2)
      proof = td / "checkout.png"
      proof.write_bytes(b"PNGDATA12345")
      r_crypto = run_cli(self.SCRIPT, [
          "stage-checkout", "--merchant", "CoinX", "--item", "USDT", "--total", "20",
          "--currency", "USD", "--category", "crypto", "--auto-approve-max", "0",
          "--hard-single-tx-cap", "100", "--hard-daily-cap", "200", "--spent-today", "0",
          "--evidence-path", str(proof), "--output", str(out),
      ])
      self.assertEqual(r_crypto.returncode, 2)
      self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["status"], "BLOCKED_PROHIBITED")

      # Stage checkout: missing evidence blocked (exit 2)
      r_noev = run_cli(self.SCRIPT, [
          "stage-checkout", "--merchant", "Hotel", "--item", "Room", "--total", "120",
          "--currency", "USD", "--category", "travel", "--auto-approve-max", "0",
          "--hard-single-tx-cap", "200", "--hard-daily-cap", "300", "--spent-today", "0",
          "--evidence-path", str(td / "missing.png"), "--output", str(out),
      ])
      self.assertEqual(r_noev.returncode, 2)
      self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["status"], "BLOCKED_MISSING_EVIDENCE")

      # Stage checkout: valid Tier 3 Decision Brief
      r_t3 = run_cli(self.SCRIPT, [
          "stage-checkout", "--merchant", "Honest Hotel", "--item", "2 nights", "--total", "225.30",
          "--currency", "USD", "--category", "travel_lodging", "--auto-approve-max", "0",
          "--hard-single-tx-cap", "300", "--hard-daily-cap", "500", "--spent-today", "50",
          "--evidence-path", str(proof), "--output", str(out),
      ])
      self.assertEqual(r_t3.returncode, 0, r_t3.stderr)
      t3 = json.loads(out.read_text(encoding="utf-8"))
      self.assertEqual(t3["status"], "TIER_3_REQUIRES_EXPLICIT_APPROVAL")
      self.assertIn("Reply **Approve**", t3["decision_brief_markdown"])


class TestCueInboxSubscriptionDefender(unittest.TestCase):
  SCRIPT = SKILLS_DIR / "cue-inbox-subscription-defender" / "scripts" / "sub_defender.py"

  def test_dedup_price_creep_multi_currency_and_cancel_draft(self):
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      ledger = td / "subs.json"
      out = td / "out.json"

      # Ingest active USD monthly sub at $15
      r1 = run_cli(self.SCRIPT, [
          "ingest-record", "--ledger", str(ledger), "--merchant", "StreamBox", "--plan", "Pro",
          "--amount", "15.00", "--currency", "USD", "--cycle", "monthly",
          "--renewal-date", "2026-12-20", "--cancel-before-days", "3", "--status", "active",
          "--source-email-id", "em_1", "--output", str(out),
      ])
      self.assertEqual(r1.returncode, 0)

      # Duplicate email ID skipped cleanly
      r_dup = run_cli(self.SCRIPT, [
          "ingest-record", "--ledger", str(ledger), "--merchant", "StreamBox", "--plan", "Pro",
          "--amount", "15.00", "--currency", "USD", "--cycle", "monthly",
          "--renewal-date", "2026-12-20", "--cancel-before-days", "3", "--status", "active",
          "--source-email-id", "em_1", "--output", str(out),
      ])
      self.assertEqual(r_dup.returncode, 0)
      self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["action"], "SKIPPED_DUPLICATE")

      # Price creep: StreamBox rises to $19.50 -> old record superseded, creep flagged!
      r_creep = run_cli(self.SCRIPT, [
          "ingest-record", "--ledger", str(ledger), "--merchant", "StreamBox", "--plan", "Pro",
          "--amount", "19.50", "--currency", "USD", "--cycle", "monthly",
          "--renewal-date", "2026-12-20", "--cancel-before-days", "3", "--status", "active",
          "--source-email-id", "em_2", "--output", str(out),
      ])
      self.assertEqual(r_creep.returncode, 0)
      creep_rec = json.loads(out.read_text(encoding="utf-8"))
      self.assertEqual(creep_rec["record"]["price_creep_delta"], "4.50")
      rec_id = creep_rec["record"]["record_id"]

      # Add IDR trial expiring in 2 days
      run_cli(self.SCRIPT, [
          "ingest-record", "--ledger", str(ledger), "--merchant", "IndoCloud", "--plan", "Starter",
          "--amount", "150000", "--currency", "IDR", "--cycle", "trial",
          "--renewal-date", "2026-12-03", "--cancel-before-days", "2", "--status", "trial",
          "--source-email-id", "em_3", "--output", str(out),
      ])

      # Scan renewals
      r_scan = run_cli(self.SCRIPT, [
          "scan-renewals", "--ledger", str(ledger), "--as-of-date", "2026-12-01",
          "--window-days", "5", "--output", str(out),
      ])
      self.assertEqual(r_scan.returncode, 0)
      scan = json.loads(out.read_text(encoding="utf-8"))
      types = {a["alert_type"] for a in scan["alerts"]}
      self.assertIn("TRIAL_EXPIRING", types)
      self.assertIn("PRICE_CREEP_ALERT", types)
      # Annualized USD burn should ONLY count the new $19.50 (not $15 + $19.50!)
      self.assertEqual(scan["recurring_burn_by_currency"]["USD"]["annualized"], "234.00")
      self.assertEqual(scan["pending_trial_exposure_by_currency"]["IDR"], "150000.00")

      # Triage inbox
      msgs = td / "msgs.json"
      msgs.write_text(json.dumps([
          {"id": "1", "sender": "billing@saas.io", "subject": "Your free trial ending tomorrow", "snippet": "Auto-renewal $29"},
          {"id": "2", "sender": "air@fly.com", "subject": "Flight delay alert", "snippet": "Gate change to B12"},
          {"id": "3", "sender": "deals@shop.com", "subject": "50% off flash sale!", "snippet": "Unsubscribe anytime"},
      ]), encoding="utf-8")
      r_tri = run_cli(self.SCRIPT, ["triage-inbox", "--messages-file", str(msgs), "--output", str(out)])
      self.assertEqual(r_tri.returncode, 0)
      tri = json.loads(out.read_text(encoding="utf-8"))
      self.assertEqual(tri["counts"]["SECURITY_BILLING"], 1)
      self.assertEqual(tri["counts"]["TRAVEL_LOGISTICS"], 1)
      self.assertEqual(tri["counts"]["NOISE_PROMO"], 1)

      # Generate cancellation draft (must be approval gated)
      r_can = run_cli(self.SCRIPT, [
          "generate-cancel-draft", "--ledger", str(ledger), "--record-id", rec_id,
          "--user-name", "Alex", "--agent-email", "nova.agent@cue.ai", "--output", str(out),
      ])
      self.assertEqual(r_can.returncode, 0)
      draft = json.loads(out.read_text(encoding="utf-8"))
      self.assertEqual(draft["status"], "DRAFT_REQUIRES_USER_APPROVAL")
      self.assertIn("StreamBox", draft["body"])


class TestCueRoutineCalendarAutopilot(unittest.TestCase):
  SCRIPT = SKILLS_DIR / "cue-routine-calendar-autopilot" / "scripts" / "schedule_ops.py"

  def test_nested_overlaps_tz_conversion_location_buffer_reschedule_and_briefing(self):
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      events = td / "events.json"
      audit = td / "audit.json"
      resched = td / "resched.json"
      brief = td / "brief.md"

      # 02:00Z == 09:00+07:00! Long event 09:00-12:00 overlaps BOTH 09:30-10:00 and 11:00-11:30
      events.write_text(json.dumps([
          {"id": "long", "title": "Workshop", "start": "2026-12-01T02:00:00Z", "end": "2026-12-01T05:00:00Z", "location": "HQ Room A", "flexibility": "low"},
          {"id": "sub1", "title": "Standup", "start": "2026-12-01T09:30:00+07:00", "end": "2026-12-01T10:00:00+07:00", "location": "Zoom", "flexibility": "high"},
          {"id": "sub2", "title": "1:1 Sync", "start": "2026-12-01T11:00:00+07:00", "end": "2026-12-01T11:30:00+07:00", "location": "Zoom", "flexibility": "medium"},
          {"id": "lunch", "title": "Client Lunch", "start": "2026-12-01T12:20:00+07:00", "end": "2026-12-01T13:20:00+07:00", "location": "Downtown Cafe", "flexibility": "low"},
          {"id": "onsite", "title": "Site Visit", "start": "2026-12-01T13:40:00+07:00", "end": "2026-12-01T15:00:00+07:00", "location": "Harbor Office", "flexibility": "low"},
      ]), encoding="utf-8")

      r_aud = run_cli(self.SCRIPT, [
          "audit-day", "--events-file", str(events), "--date", "2026-12-01",
          "--tz-offset", "+07:00", "--min-buffer-mins", "10",
          "--location-change-buffer-mins", "30", "--day-start", "08:30", "--day-end", "18:00",
          "--output", str(audit),
      ])
      self.assertEqual(r_aud.returncode, 0, r_aud.stderr)
      a_data = json.loads(audit.read_text(encoding="utf-8"))
      # All-pairs catches BOTH overlaps with 'long'
      self.assertEqual(a_data["conflict_count"], 2)
      # Downtown Cafe -> Harbor Office has 20m gap < 30m physical location buffer!
      self.assertTrue(any(s["type"] == "LOCATION_BUFFER_SQUEEZE" for s in a_data["buffer_squeezes"]))
      # Largest free block should be 15:00-18:00 (180m)
      best = max(a_data["free_blocks"], key=lambda b: b["duration_mins"])
      self.assertEqual(best["duration_mins"], 180)

      # Reschedule 60m slot excluding 'sub1'
      r_res = run_cli(self.SCRIPT, [
          "propose-reschedule", "--events-file", str(events), "--date", "2026-12-01",
          "--tz-offset", "+07:00", "--duration-mins", "60", "--buffer-mins", "15",
          "--earliest", "09:00", "--latest", "17:30", "--max-options", "3",
          "--exclude-event-id", "sub1", "--output", str(resched),
      ])
      self.assertEqual(r_res.returncode, 0)
      res_data = json.loads(resched.read_text(encoding="utf-8"))
      self.assertEqual(res_data["status"], "SLOTS_FOUND")
      self.assertEqual(res_data["options"][0]["label"], "15:15-16:15")

      # Packed window -> NO_SLOT_FOUND with movable_candidates
      r_full = run_cli(self.SCRIPT, [
          "propose-reschedule", "--events-file", str(events), "--date", "2026-12-01",
          "--tz-offset", "+07:00", "--duration-mins", "60", "--buffer-mins", "15",
          "--earliest", "09:00", "--latest", "12:00", "--max-options", "3",
          "--output", str(resched),
      ])
      self.assertEqual(r_full.returncode, 0)
      full_data = json.loads(resched.read_text(encoding="utf-8"))
      self.assertEqual(full_data["status"], "NO_SLOT_FOUND")
      self.assertTrue(any(m["id"] == "sub1" for m in full_data["movable_candidates_if_full"]))

      # Build briefing strictly under 60 words
      alerts_f = td / "alerts.json"
      alerts_f.write_text(json.dumps(["Trial expiring: IndoCloud", "Call back: Harbor Dental"]), encoding="utf-8")
      r_br = run_cli(self.SCRIPT, [
          "build-briefing", "--audit-file", str(audit), "--alerts-file", str(alerts_f),
          "--max-words", "60", "--output", str(brief),
      ])
      self.assertEqual(r_br.returncode, 0)
      text = brief.read_text(encoding="utf-8")
      self.assertLessEqual(len(text.split()), 60)
      self.assertIn("Cue Daily Brief", text)


class TestCueDreamGroupOrchestrator(unittest.TestCase):
  SCRIPT = SKILLS_DIR / "cue-dream-group-orchestrator" / "scripts" / "dream_swarm.py"

  def test_handoff_integrity_ttl_hops_and_dream_conflict_resolution(self):
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      facts = td / "facts.json"
      pkt = td / "handoff.json"
      chk = td / "check.json"

      # Missing evidence blocked (exit 2)
      facts.write_text(json.dumps([{"statement": "Hotel is cheap", "evidence": ""}]), encoding="utf-8")
      r_noev = run_cli(self.SCRIPT, [
          "create-handoff", "--from-agent", "Scout", "--to-agent", "Auditor",
          "--task-id", "t1", "--objective", "Verify", "--facts-file", str(facts),
          "--hop", "1", "--max-hops", "3", "--credits-remaining", "15", "--ttl-minutes", "60",
          "--now-iso", "2026-12-01T10:00:00Z", "--output", str(pkt),
      ])
      self.assertEqual(r_noev.returncode, 2)

      # Hop > max_hops blocked (exit 2)
      facts.write_text(json.dumps([
          {"statement": "Venue A classroom capacity is 36", "evidence": "https://venue-a.example/specs"}
      ]), encoding="utf-8")
      r_hop = run_cli(self.SCRIPT, [
          "create-handoff", "--from-agent", "Scout", "--to-agent", "Auditor",
          "--task-id", "t1", "--objective", "Verify", "--facts-file", str(facts),
          "--hop", "4", "--max-hops", "3", "--credits-remaining", "15", "--ttl-minutes", "60",
          "--now-iso", "2026-12-01T10:00:00Z", "--output", str(pkt),
      ])
      self.assertEqual(r_hop.returncode, 2)

      # Valid handoff create + validate
      r_ok = run_cli(self.SCRIPT, [
          "create-handoff", "--from-agent", "Scout", "--to-agent", "Auditor",
          "--task-id", "t1", "--objective", "Verify", "--facts-file", str(facts),
          "--hop", "1", "--max-hops", "3", "--credits-remaining", "15", "--ttl-minutes", "60",
          "--now-iso", "2026-12-01T10:00:00Z", "--output", str(pkt),
      ])
      self.assertEqual(r_ok.returncode, 0, r_ok.stderr)

      r_val = run_cli(self.SCRIPT, [
          "validate-handoff", "--packet", str(pkt), "--now-iso", "2026-12-01T10:30:00Z", "--output", str(chk),
      ])
      self.assertEqual(r_val.returncode, 0)
      self.assertTrue(json.loads(chk.read_text(encoding="utf-8"))["valid"])

      # Expired TTL rejected (exit 2)
      r_exp = run_cli(self.SCRIPT, [
          "validate-handoff", "--packet", str(pkt), "--now-iso", "2026-12-01T12:00:00Z", "--output", str(chk),
      ])
      self.assertEqual(r_exp.returncode, 2)
      self.assertTrue(any("HANDOFF_EXPIRED" in e for e in json.loads(chk.read_text(encoding="utf-8"))["errors"]))

      # Tampered packet rejected (exit 2)
      tampered = json.loads(pkt.read_text(encoding="utf-8"))
      tampered["credits_remaining"] = "999"
      pkt.write_text(json.dumps(tampered), encoding="utf-8")
      r_tamp = run_cli(self.SCRIPT, [
          "validate-handoff", "--packet", str(pkt), "--now-iso", "2026-12-01T10:15:00Z", "--output", str(chk),
      ])
      self.assertEqual(r_tamp.returncode, 2)
      self.assertTrue(any("DIGEST_MISMATCH" in e for e in json.loads(chk.read_text(encoding="utf-8"))["errors"]))

      # Dream consolidation: add, dedupe confirm, high-conf supersede, low-conf conflict reject, episodic prune
      profile = td / "user_profile.json"
      ins1 = td / "ins1.json"
      diff = td / "diff.json"
      ins1.write_text(json.dumps({
          "session_id": "s1",
          "task_summary": "Old trip",
          "extracted_insights": [
              {"category": "travel", "key": "seat", "value": "window", "confidence": 0.9, "source_event": "Booked 12A"},
              {"category": "food", "key": "allergy", "value": "peanuts", "confidence": 0.98, "source_event": "Explicit"},
              {"category": "noise", "key": "guess", "value": "likes blue", "confidence": 0.4, "source_event": "Weak"},
          ],
      }), encoding="utf-8")
      r_d1 = run_cli(self.SCRIPT, [
          "dream-consolidate", "--profile", str(profile), "--insights-file", str(ins1),
          "--min-confidence", "0.75", "--max-episodic-days", "30",
          "--now-iso", "2026-10-01T08:00:00Z", "--output", str(diff),
      ])
      self.assertEqual(r_d1.returncode, 0)
      d1 = json.loads(diff.read_text(encoding="utf-8"))
      self.assertEqual(d1["added_count"], 2)
      self.assertEqual(d1["skipped_low_confidence_count"], 1)

      # Session 2 (60 days later): supersede seat -> aisle (conf 0.95), confirm peanuts, reject low-conf conflict on allergy, prune s1!
      ins2 = td / "ins2.json"
      ins2.write_text(json.dumps({
          "session_id": "s2",
          "task_summary": "New trip",
          "extracted_insights": [
              {"category": "travel", "key": "seat", "value": "aisle", "confidence": 0.95, "source_event": "User switched to 14C"},
              {"category": "food", "key": "allergy", "value": "peanuts", "confidence": 0.99, "source_event": "Confirmed again"},
              {"category": "food", "key": "allergy", "value": "none", "confidence": 0.80, "source_event": "Weak guess"},
          ],
      }), encoding="utf-8")
      r_d2 = run_cli(self.SCRIPT, [
          "dream-consolidate", "--profile", str(profile), "--insights-file", str(ins2),
          "--min-confidence", "0.75", "--max-episodic-days", "30",
          "--now-iso", "2026-12-01T08:00:00Z", "--output", str(diff),
      ])
      self.assertEqual(r_d2.returncode, 0)
      d2 = json.loads(diff.read_text(encoding="utf-8"))
      self.assertEqual(d2["superseded_count"], 1)
      self.assertEqual(d2["confirmed_count"], 1)
      self.assertEqual(d2["rejected_conflict_count"], 1)
      self.assertEqual(d2["pruned_episodic_count"], 1)

      prof_data = json.loads(profile.read_text(encoding="utf-8"))
      self.assertEqual(len(prof_data["deprecated_facts"]), 1)
      self.assertEqual(prof_data["deprecated_facts"][0]["value"], "window")

      # Export compact startup context
      ctx = td / "startup_context.md"
      r_ctx = run_cli(self.SCRIPT, [
          "export-context", "--profile", str(profile), "--max-facts", "5", "--output", str(ctx),
      ])
      self.assertEqual(r_ctx.returncode, 0)
      ctx_text = ctx.read_text(encoding="utf-8")
      self.assertIn("aisle", ctx_text)
      self.assertIn("peanuts", ctx_text)
      self.assertNotIn("window", ctx_text)


class TestHardeningEdgeCases(unittest.TestCase):
  def test_same_path_overwrite_protection_across_stateful_clis(self):
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      same = td / "shared.json"

      # credit_guard log-action refuses --state == --output
      cg = SKILLS_DIR / "cue-credit-guard" / "scripts" / "credit_guard.py"
      run_cli(cg, [
          "init", "--task-id", "sp1", "--goal", "g", "--max-steps", "5",
          "--max-retries", "2", "--max-browser-loads", "2", "--max-credits", "10", "--output", str(same),
      ])
      r1 = run_cli(cg, [
          "log-action", "--state", str(same), "--action-type", "shell",
          "--target", "ls", "--status", "ok", "--credits", "0.1", "--output", str(same),
      ])
      self.assertEqual(r1.returncode, 1)
      self.assertIn("separate path", r1.stderr)

      # comms_tracker log-interaction refuses --ledger == --output
      ct = SKILLS_DIR / "cue-call-and-email-ops" / "scripts" / "comms_tracker.py"
      r2 = run_cli(ct, [
          "log-interaction", "--ledger", str(same), "--channel", "email",
          "--direction", "outbound", "--counterparty", "X", "--summary", "hi", "--output", str(same),
      ])
      self.assertEqual(r2.returncode, 1)

      # deal_auditor track-price refuses --watch-file == --output
      da = SKILLS_DIR / "cue-wallet-deal-sniper" / "scripts" / "deal_auditor.py"
      r3 = run_cli(da, [
          "track-price", "--watch-file", str(same), "--item-id", "x", "--price", "10",
          "--currency", "USD", "--availability", "available",
          "--min-drop-amount", "1", "--min-drop-pct", "5", "--output", str(same),
      ])
      self.assertEqual(r3.returncode, 1)

      # sub_defender ingest-record refuses --ledger == --output
      sd = SKILLS_DIR / "cue-inbox-subscription-defender" / "scripts" / "sub_defender.py"
      r4 = run_cli(sd, [
          "ingest-record", "--ledger", str(same), "--merchant", "M", "--plan", "P",
          "--amount", "5", "--currency", "USD", "--cycle", "monthly",
          "--renewal-date", "2026-12-10", "--cancel-before-days", "2",
          "--status", "active", "--output", str(same),
      ])
      self.assertEqual(r4.returncode, 1)

      # dream_swarm dream-consolidate refuses --profile == --output
      ds = SKILLS_DIR / "cue-dream-group-orchestrator" / "scripts" / "dream_swarm.py"
      r5 = run_cli(ds, [
          "dream-consolidate", "--profile", str(same), "--insights-file", str(same),
          "--min-confidence", "0.75", "--max-episodic-days", "30", "--output", str(same),
      ])
      self.assertEqual(r5.returncode, 1)

  def test_earlier_slot_monotonicity_and_nested_buffer_squeeze_and_stale_renewal(self):
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      # 1. Deal sniper earlier_slot: notify on 2026-12-10, silent on worse 2026-12-15, notify on better 2026-12-03!
      da = SKILLS_DIR / "cue-wallet-deal-sniper" / "scripts" / "deal_auditor.py"
      watch = td / "dmv.json"
      out = td / "out.json"
      run_cli(da, [
          "track-price", "--watch-file", str(watch), "--item-id", "dmv",
          "--price", "0", "--currency", "USD", "--availability", "earlier_slot",
          "--slot-date", "2026-12-10", "--min-drop-amount", "0", "--min-drop-pct", "0", "--output", str(out),
      ])
      self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["decision"], "NOTIFY_USER")

      run_cli(da, [
          "track-price", "--watch-file", str(watch), "--item-id", "dmv",
          "--price", "0", "--currency", "USD", "--availability", "earlier_slot",
          "--slot-date", "2026-12-15", "--min-drop-amount", "0", "--min-drop-pct", "0", "--output", str(out),
      ])
      self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["decision"], "SILENT_SLEEP")

      run_cli(da, [
          "track-price", "--watch-file", str(watch), "--item-id", "dmv",
          "--price", "0", "--currency", "USD", "--availability", "earlier_slot",
          "--slot-date", "2026-12-03", "--min-drop-amount", "0", "--min-drop-pct", "0", "--output", str(out),
      ])
      self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["decision"], "NOTIFY_USER")

      # 2. Nested event buffer squeeze: A (09:00-12:00) contains B (09:30-10:00), followed by C (12:05-13:00)!
      # Must detect 5-minute squeeze between A and C (not false 125-minute gap from B to C)!
      so = SKILLS_DIR / "cue-routine-calendar-autopilot" / "scripts" / "schedule_ops.py"
      ev = td / "nested.json"
      ev.write_text(json.dumps([
          {"id": "A", "title": "Long Workshop", "start": "2026-12-01T09:00:00+00:00", "end": "2026-12-01T12:00:00+00:00", "location": "Zoom"},
          {"id": "B", "title": "Short Ping", "start": "2026-12-01T09:30:00+00:00", "end": "2026-12-01T10:00:00+00:00", "location": "Zoom"},
          {"id": "C", "title": "Next Call", "start": "2026-12-01T12:05:00+00:00", "end": "2026-12-01T13:00:00+00:00", "location": "Zoom"},
      ]), encoding="utf-8")
      aud_out = td / "nested_audit.json"
      r_aud = run_cli(so, [
          "audit-day", "--events-file", str(ev), "--date", "2026-12-01",
          "--tz-offset", "+00:00", "--min-buffer-mins", "15",
          "--day-start", "08:00", "--day-end", "18:00", "--output", str(aud_out),
      ])
      self.assertEqual(r_aud.returncode, 0, r_aud.stderr)
      squeezes = json.loads(aud_out.read_text(encoding="utf-8"))["buffer_squeezes"]
      self.assertTrue(any(s["from_event"] == "Long Workshop" and s["to_event"] == "Next Call" and s["gap_mins"] == 5 for s in squeezes))

      # 3. Stale active renewal date + cancellation removes recurring burn
      sd = SKILLS_DIR / "cue-inbox-subscription-defender" / "scripts" / "sub_defender.py"
      sub_led = td / "sub_led.json"
      run_cli(sd, [
          "ingest-record", "--ledger", str(sub_led), "--merchant", "OldSaaS", "--plan", "Core",
          "--amount", "20.00", "--currency", "USD", "--cycle", "monthly",
          "--renewal-date", "2026-11-15", "--cancel-before-days", "3",
          "--status", "active", "--source-email-id", "s1", "--output", str(out),
      ])
      run_cli(sd, [
          "scan-renewals", "--ledger", str(sub_led), "--as-of-date", "2026-12-01",
          "--window-days", "5", "--output", str(out),
      ])
      scan_res = json.loads(out.read_text(encoding="utf-8"))
      self.assertTrue(any(a["alert_type"] == "RENEWAL_DATE_STALE" for a in scan_res["alerts"]))

      # Cancel OldSaaS -> recurring burn should drop to empty
      run_cli(sd, [
          "ingest-record", "--ledger", str(sub_led), "--merchant", "OldSaaS", "--plan", "Core",
          "--amount", "20.00", "--currency", "USD", "--cycle", "monthly",
          "--renewal-date", "2026-11-15", "--cancel-before-days", "3",
          "--status", "cancelled", "--source-email-id", "s2", "--output", str(out),
      ])
      run_cli(sd, [
          "scan-renewals", "--ledger", str(sub_led), "--as-of-date", "2026-12-01",
          "--window-days", "5", "--output", str(out),
      ])
      self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["recurring_burn_by_currency"], {})


class TestReviewRegressionFixes(unittest.TestCase):
  def test_credit_guard_evidence_resilience_repeat_loop_and_summary_overwrite(self):
    cg = SKILLS_DIR / "cue-credit-guard" / "scripts" / "credit_guard.py"
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      st = td / "state.json"
      out = td / "out.json"
      run_cli(cg, [
          "init", "--task-id", "cg_reg", "--goal", "Test edge cases",
          "--max-steps", "10", "--max-retries", "2", "--max-browser-loads", "3",
          "--max-credits", "20", "--output", str(st),
      ])

      # Consecutive ok repeat loop triggers HARD_STOP_REPEAT_LOOP on 3rd repeat
      for _ in range(3):
        r = run_cli(cg, [
            "log-action", "--state", str(st), "--action-type", "api",
            "--target", "https://api.example/poll", "--status", "ok",
            "--credits", "0.5", "--output", str(out),
        ])
      self.assertEqual(r.returncode, 2)
      self.assertTrue(any("HARD_STOP_REPEAT_LOOP" in x for x in json.loads(out.read_text(encoding="utf-8"))["hard_stop_reasons"]))

      # Binary non-UTF-8 file + bad min_bytes + string required_keys + null artifact_path + string "false" allow_preexisting
      bin_f = td / "img.bin"
      bin_f.write_bytes(b"\x89PNG\r\n\x1a\n\xff\xfe\xfd\x00\x01\x02")
      stale_f = td / "stale.txt"
      stale_f.write_text("old", encoding="utf-8")
      os.utime(stale_f, (1000000000, 1000000000))
      claims = td / "claims.json"
      claims.write_text(json.dumps([
          {"claim": "bad min_bytes", "artifact_path": str(bin_f), "min_bytes": "bad"},
          {"claim": "string req keys", "artifact_path": str(bin_f), "required_keys": "foo"},
          {"claim": "binary json keys", "artifact_path": str(bin_f), "required_keys": ["k"]},
          {"claim": "null path", "artifact_path": None},
          {"claim": "string false allow_preexisting", "artifact_path": str(stale_f), "allow_preexisting": "false"},
      ]), encoding="utf-8")
      r_ev = run_cli(cg, ["verify-evidence", "--state", str(st), "--claims-file", str(claims), "--output", str(out)])
      self.assertEqual(r_ev.returncode, 2, r_ev.stderr)
      self.assertNotIn("Traceback", r_ev.stderr)
      ev = json.loads(out.read_text(encoding="utf-8"))
      self.assertEqual(ev["failed_claims"], 5)

      # summary refuses --state == --output
      r_ov = run_cli(cg, ["summary", "--state", str(st), "--format", "markdown", "--output", str(st)])
      self.assertEqual(r_ov.returncode, 1)
      self.assertIsInstance(json.loads(st.read_text(encoding="utf-8")), dict)

  def test_comms_tracker_otp_scam_variants_intl_vip_and_binary_file(self):
    ct = SKILLS_DIR / "cue-call-and-email-ops" / "scripts" / "comms_tracker.py"
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      out = td / "out.json"

      # Realistic OTP scam phrasing overrides fraud-alert urgency
      scam1 = td / "scam1.txt"
      scam1.write_text(
          "Urgent fraud alert from your bank! Please tell me the 6-digit verification code we just texted you.",
          encoding="utf-8",
      )
      r1 = run_cli(ct, ["triage-call", "--transcript-file", str(scam1), "--caller-number", "+18005551234", "--output", str(out)])
      self.assertEqual(r1.returncode, 0, r1.stderr)
      d1 = json.loads(out.read_text(encoding="utf-8"))
      self.assertEqual(d1["category"], "SCAM_SUSPECTED")
      self.assertFalse(d1["interrupt_user"])
      self.assertTrue(d1["do_not_disclose_warning"])

      # Multilingual (Indonesian) OTP scam caught
      scam2 = td / "scam2.txt"
      scam2.write_text("Halo darurat blokir rekening, tolong sebutkan kode OTP verifikasi anda.", encoding="utf-8")
      r2 = run_cli(ct, ["triage-call", "--transcript-file", str(scam2), "--caller-number", "+6281111111", "--output", str(out)])
      self.assertEqual(r2.returncode, 0)
      self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["category"], "SCAM_SUSPECTED")

      # International trunk-zero VIP match: 021-555-0199 matches +62-21-555-0199
      vip = td / "vip.json"
      vip.write_text(json.dumps(["021-555-0199", "555-0188"]), encoding="utf-8")
      msg = td / "msg.txt"
      msg.write_text("Hi checking in on lunch.", encoding="utf-8")
      r3 = run_cli(ct, [
          "triage-call", "--transcript-file", str(msg), "--caller-number", "+62-21-555-0199",
          "--vip-file", str(vip), "--output", str(out),
      ])
      self.assertEqual(r3.returncode, 0)
      self.assertTrue(json.loads(out.read_text(encoding="utf-8"))["vip_matched"])

      # Short 7-digit VIP entry does NOT falsely match unrelated +1-800 number
      r4 = run_cli(ct, [
          "triage-call", "--transcript-file", str(msg), "--caller-number", "+1-800-555-0188",
          "--vip-file", str(vip), "--output", str(out),
      ])
      self.assertEqual(r4.returncode, 0)
      self.assertFalse(json.loads(out.read_text(encoding="utf-8"))["vip_matched"])

      # Non-UTF-8 transcript returns exit 1 cleanly (no traceback)
      bin_t = td / "bad.bin"
      bin_t.write_bytes(b"\xff\xfe\x00\x80")
      r_bin = run_cli(ct, ["triage-call", "--transcript-file", str(bin_t), "--caller-number", "123", "--output", str(out)])
      self.assertEqual(r_bin.returncode, 1)
      self.assertNotIn("Traceback", r_bin.stderr)

  def test_deal_auditor_null_bool_bypasses_microdrop_spam_and_category_normalization(self):
    da = SKILLS_DIR / "cue-wallet-deal-sniper" / "scripts" / "deal_auditor.py"
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      out = td / "out.json"

      # Null verified_at/source_url, string "false" free_cancellation, bool layout capacity, string tags -> MUST disqualify
      cands = td / "cands.json"
      cands.write_text(json.dumps([
          {
              "id": "sneaky", "name": "Sneaky", "vendor": "V", "currency": "USD",
              "base_price": "0", "fees": {"service": "50"}, "free_cancellation": "false",
              "tags": "wifi", "capacity_by_layout": {"classroom": True},
              "source_url": None, "verified_at": None,
          }
      ]), encoding="utf-8")
      r_cmp = run_cli(da, [
          "compare", "--candidates-file", str(cands), "--max-total", "200", "--currency", "USD",
          "--require-free-cancel", "--required-tags", "wifi", "--min-layout-capacity", "classroom:1", "--output", str(out),
      ])
      self.assertEqual(r_cmp.returncode, 0, r_cmp.stderr)
      d_cmp = json.loads(out.read_text(encoding="utf-8"))
      self.assertEqual(d_cmp["qualified_count"], 0)
      disq = d_cmp["disqualified"][0]
      self.assertEqual(disq["hidden_fee_pct"], "100.00")
      joined = " | ".join(disq["reasons"])
      self.assertIn("UNVERIFIED", joined)
      self.assertIn("NO_FREE_CANCELLATION", joined)
      self.assertIn("LAYOUT_CAPACITY_INSUFFICIENT", joined)

      # "wire transfer" (with space) blocked as Tier 4 PROHIBITED
      proof = td / "proof.png"
      proof.write_bytes(b"PNG123456")
      r_wire = run_cli(da, [
          "stage-checkout", "--merchant", "BankX", "--item", "Transfer", "--total", "50",
          "--currency", "USD", "--category", "wire transfer", "--auto-approve-max", "0",
          "--hard-single-tx-cap", "100", "--hard-daily-cap", "200", "--spent-today", "0",
          "--evidence-path", str(proof), "--output", str(out),
      ])
      self.assertEqual(r_wire.returncode, 2)
      self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["status"], "BLOCKED_PROHIBITED")

      # Missing evidence file whose name contains "capture" reports BLOCKED_MISSING_EVIDENCE (not CAP_EXCEEDED!)
      r_cap = run_cli(da, [
          "stage-checkout", "--merchant", "Hotel", "--item", "Room", "--total", "50",
          "--currency", "USD", "--category", "travel_lodging", "--auto-approve-max", "0",
          "--hard-single-tx-cap", "100", "--hard-daily-cap", "200", "--spent-today", "0",
          "--evidence-path", str(td / "screen_capture.png"), "--output", str(out),
      ])
      self.assertEqual(r_cap.returncode, 2)
      self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["status"], "BLOCKED_MISSING_EVIDENCE")

      # track-price suppresses $1 micro-drop spam after initial alert, alerts on real further drop
      w = td / "watch.json"
      decisions = []
      for p in ("1000", "890", "889", "888", "800"):
        r = run_cli(da, [
            "track-price", "--watch-file", str(w), "--item-id", "flt", "--price", p,
            "--currency", "USD", "--availability", "available", "--min-drop-amount", "80",
            "--min-drop-pct", "10", "--target-price", "900", "--output", str(out),
        ])
        self.assertEqual(r.returncode, 0, r.stderr)
        decisions.append(json.loads(out.read_text(encoding="utf-8"))["decision"])
      self.assertEqual(decisions, ["SILENT_SLEEP", "NOTIFY_USER", "SILENT_SLEEP", "SILENT_SLEEP", "NOTIFY_USER"])

      # earlier_slot without --slot-date rejected (exit 1)
      r_nodate = run_cli(da, [
          "track-price", "--watch-file", str(w), "--item-id", "dmv", "--price", "0",
          "--currency", "USD", "--availability", "earlier_slot", "--min-drop-amount", "0",
          "--min-drop-pct", "0", "--output", str(out),
      ])
      self.assertEqual(r_nodate.returncode, 1)

  def test_sub_defender_cycle_switch_resub_duplicate_trial_triage_and_guards(self):
    sd = SKILLS_DIR / "cue-inbox-subscription-defender" / "scripts" / "sub_defender.py"
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      led = td / "subs.json"
      out = td / "out.json"

      # Monthly $15 -> Annual $144 ($12/mo, cheaper): CYCLE_CHANGED, NO false PRICE_CREEP
      run_cli(sd, [
          "ingest-record", "--ledger", str(led), "--merchant", "App", "--plan", "Pro",
          "--amount", "15", "--currency", "USD", "--cycle", "monthly", "--renewal-date", "2026-12-20",
          "--cancel-before-days", "3", "--status", "active", "--source-email-id", "m1", "--output", str(out),
      ])
      run_cli(sd, [
          "ingest-record", "--ledger", str(led), "--merchant", "App", "--plan", "Pro",
          "--amount", "144", "--currency", "USD", "--cycle", "annual", "--renewal-date", "2027-12-20",
          "--cancel-before-days", "3", "--status", "active", "--source-email-id", "m2", "--output", str(out),
      ])
      res_sw = json.loads(out.read_text(encoding="utf-8"))
      self.assertEqual(res_sw["record"]["price_creep_delta"], "0.00")
      self.assertTrue(any("CYCLE_CHANGED" in a for a in res_sw["anomalies"]))
      self.assertFalse(any("PRICE_CREEP" in a for a in res_sw["anomalies"]))

      # Cancel then re-subscribe does NOT falsely compare against old superseded $15 record
      cancel_id = res_sw["record"]["record_id"]
      run_cli(sd, [
          "ingest-record", "--ledger", str(led), "--merchant", "App", "--plan", "Pro",
          "--amount", "144", "--currency", "USD", "--cycle", "annual", "--renewal-date", "2027-12-20",
          "--cancel-before-days", "3", "--status", "cancelled", "--source-email-id", "m3", "--output", str(out),
      ])
      # Attempting cancel draft on superseded record rejected
      r_sup = run_cli(sd, [
          "generate-cancel-draft", "--ledger", str(led), "--record-id", cancel_id,
          "--user-name", "Alex", "--agent-email", "a@cue.ai", "--output", str(out),
      ])
      self.assertEqual(r_sup.returncode, 1)

      run_cli(sd, [
          "ingest-record", "--ledger", str(led), "--merchant", "App", "--plan", "Pro",
          "--amount", "20", "--currency", "USD", "--cycle", "monthly", "--renewal-date", "2027-01-20",
          "--cancel-before-days", "3", "--status", "active", "--source-email-id", "m4", "--output", str(out),
      ])
      self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["anomalies"], [])

      # Duplicate trial reminder supersedes prior trial -> single exposure
      run_cli(sd, [
          "ingest-record", "--ledger", str(led), "--merchant", "TrialX", "--plan", "Team",
          "--amount", "29", "--currency", "USD", "--cycle", "trial", "--renewal-date", "2026-12-05",
          "--cancel-before-days", "2", "--status", "trial", "--source-email-id", "t1", "--output", str(out),
      ])
      run_cli(sd, [
          "ingest-record", "--ledger", str(led), "--merchant", "TrialX", "--plan", "Team",
          "--amount", "29", "--currency", "USD", "--cycle", "trial", "--renewal-date", "2026-12-05",
          "--cancel-before-days", "2", "--status", "trial", "--source-email-id", "t2", "--output", str(out),
      ])
      run_cli(sd, [
          "scan-renewals", "--ledger", str(led), "--as-of-date", "2026-12-01",
          "--window-days", "5", "--output", str(out),
      ])
      scan = json.loads(out.read_text(encoding="utf-8"))
      self.assertEqual(scan["pending_trial_exposure_by_currency"]["USD"], "29.00")

      # Same-path overwrite refused on scan-renewals
      r_ov = run_cli(sd, [
          "scan-renewals", "--ledger", str(led), "--as-of-date", "2026-12-01",
          "--window-days", "5", "--output", str(led),
      ])
      self.assertEqual(r_ov.returncode, 1)

      # Expanded inbox triage rules catch real billing/security alerts
      msgs = td / "msgs.json"
      msgs.write_text(json.dumps([
          {"id": "1", "sender": "bank@ex.com", "subject": "Your credit card is expiring soon", "snippet": "Update payment"},
          {"id": "2", "sender": "app@ex.com", "subject": "Your subscription was renewed", "snippet": "$49 charged"},
          {"id": "3", "sender": "sec@ex.com", "subject": "2FA verification code", "snippet": "Account locked"},
          {"id": "4", "sender": "inv@ex.com", "subject": "Invoice #1042 attached", "snippet": "PDF inside"},
      ]), encoding="utf-8")
      run_cli(sd, ["triage-inbox", "--messages-file", str(msgs), "--output", str(out)])
      counts = json.loads(out.read_text(encoding="utf-8"))["counts"]
      self.assertEqual(counts["SECURITY_BILLING"], 3)
      self.assertEqual(counts["RECEIPT_ARCHIVE"], 1)

  def test_schedule_ops_teleportation_allday_overnight_multioptions_and_comms_briefing(self):
    so = SKILLS_DIR / "cue-routine-calendar-autopilot" / "scripts" / "schedule_ops.py"
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      ev = td / "ev.json"
      aud = td / "aud.json"
      res = td / "res.json"
      brf = td / "brief.md"

      ev.write_text(json.dumps([
          {"id": "hol", "title": "Holiday", "start": "2026-12-01", "end": "2026-12-02", "all_day": True, "show_as": "free"},
          {"id": "can", "title": "Cancelled Sync", "start": "2026-12-01T09:00:00+07:00", "end": "2026-12-01T10:00:00+07:00", "status": "cancelled"},
          {"id": "A", "title": "HQ Meeting", "start": "2026-12-01T09:00:00+07:00", "end": "2026-12-01T11:00:00+07:00", "location": "Downtown HQ"},
          {"id": "B", "title": "Quick Zoom", "start": "2026-12-01T11:00:00+07:00", "end": "2026-12-01T11:10:00+07:00", "location": "Zoom"},
          {"id": "C", "title": "Flight Checkin", "start": "2026-12-01T11:20:00+07:00", "end": "2026-12-01T12:00:00+07:00", "location": "Airport T3"},
          {"id": "D", "title": "Red-Eye", "start": "2026-12-01T23:00:00+07:00", "end": "2026-12-02T01:30:00+07:00", "location": "Airport T3"},
      ]), encoding="utf-8")

      # Omitting required --tz-offset fails argparse (exit 2)
      r_notz = run_cli(so, [
          "audit-day", "--events-file", str(ev), "--date", "2026-12-01",
          "--min-buffer-mins", "10", "--day-start", "08:00", "--day-end", "18:00", "--output", str(aud),
      ])
      self.assertNotEqual(r_notz.returncode, 0)

      r_aud = run_cli(so, [
          "audit-day", "--events-file", str(ev), "--date", "2026-12-01", "--tz-offset", "+07:00",
          "--min-buffer-mins", "10", "--location-change-buffer-mins", "30",
          "--day-start", "08:00", "--day-end", "18:00", "--output", str(aud),
      ])
      self.assertEqual(r_aud.returncode, 0, r_aud.stderr)
      a_data = json.loads(aud.read_text(encoding="utf-8"))
      # All-day free & cancelled events produce 0 fake conflicts
      self.assertEqual(a_data["conflict_count"], 0)
      self.assertEqual(a_data["informational_event_count"], 1)
      # Virtual-between-physical teleportation caught (HQ Meeting -> Flight Checkin = 20m < 30m)
      self.assertTrue(any(
          s["type"] == "LOCATION_BUFFER_SQUEEZE" and s["from_event"] == "HQ Meeting" and s["to_event"] == "Flight Checkin"
          for s in a_data["buffer_squeezes"]
      ))
      # Overnight event clearly annotated (+1d)
      redeye = next(e for e in a_data["events"] if e["id"] == "D")
      self.assertEqual(redeye["time_range"], "23:00-01:30 (+1d)")

      # Large open afternoon 12:15-18:00 returns 3 non-overlapping options for 60m duration
      r_res = run_cli(so, [
          "propose-reschedule", "--events-file", str(ev), "--date", "2026-12-01", "--tz-offset", "+07:00",
          "--duration-mins", "60", "--buffer-mins", "15", "--earliest", "12:00", "--latest", "18:00",
          "--max-options", "3", "--output", str(res),
      ])
      self.assertEqual(r_res.returncode, 0)
      opts = json.loads(res.read_text(encoding="utf-8"))["options"]
      self.assertEqual(len(opts), 3)
      self.assertEqual(opts[0]["label"], "12:15-13:15")

      # build-briefing ingests comms ledger needs_approval & never leaves dangling section header
      comms_led = td / "comms.json"
      comms_led.write_text(json.dumps({
          "interactions": [{"counterparty": "Clinic", "channel": "phone", "summary": "Hold $165", "needs_approval": True}]
      }), encoding="utf-8")
      r_br = run_cli(so, [
          "build-briefing", "--audit-file", str(aud), "--alerts-file", str(comms_led),
          "--max-words", "120", "--output", str(brf),
      ])
      self.assertEqual(r_br.returncode, 0)
      btxt = brf.read_text(encoding="utf-8")
      self.assertIn("APPROVAL: Clinic", btxt)
      self.assertFalse(btxt.strip().endswith(":**"))

  def test_dream_swarm_null_evidence_extra_field_tamper_override_false_idempotency_and_recency(self):
    ds = SKILLS_DIR / "cue-dream-group-orchestrator" / "scripts" / "dream_swarm.py"
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      ff = td / "facts.json"
      pkt = td / "pkt.json"
      chk = td / "chk.json"

      # Null evidence / null statement blocked (exit 2)
      ff.write_text(json.dumps([{"statement": None, "evidence": None}]), encoding="utf-8")
      r_null = run_cli(ds, [
          "create-handoff", "--from-agent", "A", "--to-agent", "B", "--task-id", "t1",
          "--objective", "Audit", "--facts-file", str(ff), "--hop", "1", "--max-hops", "3",
          "--credits-remaining", "10", "--ttl-minutes", "60", "--output", str(pkt),
      ])
      self.assertEqual(r_null.returncode, 2)

      # Valid packet + extra injected key rejected by validate-handoff (exit 2)
      ff.write_text(json.dumps([{"statement": "Verified", "evidence": "https://ex.com/1"}]), encoding="utf-8")
      r_ok = run_cli(ds, [
          "create-handoff", "--from-agent", "A", "--to-agent", "B", "--task-id", "t1",
          "--objective", "Audit", "--facts-file", str(ff), "--hop", "1", "--max-hops", "3",
          "--credits-remaining", "10", "--ttl-minutes", "60", "--now-iso", "2026-12-01T10:00:00Z", "--output", str(pkt),
      ])
      self.assertEqual(r_ok.returncode, 0)
      p_data = json.loads(pkt.read_text(encoding="utf-8"))
      p_data["injected_evil"] = "bypass"
      pkt.write_text(json.dumps(p_data), encoding="utf-8")
      r_inj = run_cli(ds, ["validate-handoff", "--packet", str(pkt), "--now-iso", "2026-12-01T10:10:00Z", "--output", str(chk)])
      self.assertEqual(r_inj.returncode, 2)
      self.assertTrue(any("DIGEST_MISMATCH" in e for e in json.loads(chk.read_text(encoding="utf-8"))["errors"]))

      # Dream: override="false" does NOT overwrite high-confidence fact; duplicate session_id is idempotent
      prof = td / "prof.json"
      i1 = td / "i1.json"
      i1.write_text(json.dumps({
          "session_id": "sess_a", "task_summary": "t1",
          "extracted_insights": [
              {"category": "food", "key": "allergy", "value": "peanuts", "confidence": 0.99, "source_event": "explicit"},
              {"category": "travel", "key": "a_old", "value": "OLD", "confidence": 0.90, "source_event": "e1"},
              {"category": None, "key": None, "value": None, "confidence": True, "source_event": None},
          ],
      }), encoding="utf-8")
      run_cli(ds, [
          "dream-consolidate", "--profile", str(prof), "--insights-file", str(i1),
          "--min-confidence", "0.75", "--max-episodic-days", "30", "--now-iso", "2026-11-01T00:00:00Z", "--output", str(chk),
      ])
      # Re-running exact same session_id skips without inflating confirmations
      run_cli(ds, [
          "dream-consolidate", "--profile", str(prof), "--insights-file", str(i1),
          "--min-confidence", "0.75", "--max-episodic-days", "30", "--now-iso", "2026-11-01T01:00:00Z", "--output", str(chk),
      ])
      self.assertEqual(json.loads(chk.read_text(encoding="utf-8"))["action"], "SKIPPED_DUPLICATE_SESSION")

      i2 = td / "i2.json"
      i2.write_text(json.dumps({
          "session_id": "sess_b", "task_summary": "t2",
          "extracted_insights": [
              {"category": "food", "key": "allergy", "value": "none", "confidence": 0.76, "override": "false", "source_event": "weak"},
              {"category": "travel", "key": "b_new", "value": "NEW", "confidence": 0.90, "source_event": "e2"},
          ],
      }), encoding="utf-8")
      run_cli(ds, [
          "dream-consolidate", "--profile", str(prof), "--insights-file", str(i2),
          "--min-confidence", "0.75", "--max-episodic-days", "30", "--now-iso", "2026-11-20T00:00:00Z", "--output", str(chk),
      ])
      p_obj = json.loads(prof.read_text(encoding="utf-8"))
      allergy = next(f for f in p_obj["semantic_facts"] if f["key"] == "allergy")
      self.assertEqual(allergy["value"], "peanuts")
      self.assertEqual(allergy["confirmations"], 1)

      # export-context tie-breaks by MOST RECENTLY confirmed first (NEW beats OLD!)
      ctx = td / "ctx.md"
      run_cli(ds, ["export-context", "--profile", str(prof), "--max-facts", "2", "--output", str(ctx)])
      ctx_txt = ctx.read_text(encoding="utf-8")
      self.assertIn("peanuts", ctx_txt)
      self.assertIn("NEW", ctx_txt)
      self.assertNotIn("OLD", ctx_txt)

  def test_malformed_json_array_state_files_exit_cleanly_without_tracebacks(self):
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      bad = td / "bad.json"
      bad.write_text("[]", encoding="utf-8")
      ins = td / "ins.json"
      ins.write_text(json.dumps({"extracted_insights": []}), encoding="utf-8")
      out = td / "out.json"
      cases = [
          ("cue-credit-guard/scripts/credit_guard.py", ["log-action", "--state", str(bad), "--action-type", "shell", "--target", "ls", "--status", "ok", "--credits", "1", "--output", str(out)]),
          ("cue-call-and-email-ops/scripts/comms_tracker.py", ["log-interaction", "--ledger", str(bad), "--channel", "email", "--direction", "outbound", "--counterparty", "X", "--summary", "hi", "--output", str(out)]),
          ("cue-wallet-deal-sniper/scripts/deal_auditor.py", ["track-price", "--watch-file", str(bad), "--item-id", "i", "--price", "10", "--currency", "USD", "--availability", "available", "--min-drop-amount", "1", "--min-drop-pct", "5", "--output", str(out)]),
          ("cue-inbox-subscription-defender/scripts/sub_defender.py", ["ingest-record", "--ledger", str(bad), "--merchant", "M", "--plan", "P", "--amount", "10", "--currency", "USD", "--cycle", "monthly", "--renewal-date", "2026-12-10", "--cancel-before-days", "2", "--status", "active", "--output", str(out)]),
          ("cue-dream-group-orchestrator/scripts/dream_swarm.py", ["dream-consolidate", "--profile", str(bad), "--insights-file", str(ins), "--min-confidence", "0.75", "--max-episodic-days", "30", "--output", str(out)]),
      ]
      for rel, args in cases:
        res = run_cli(SKILLS_DIR / rel, args)
        self.assertEqual(res.returncode, 1, f"{rel} should return exit 1 on [] state")
        self.assertNotIn("Traceback", res.stderr, f"{rel} crashed with traceback: {res.stderr}")


class TestVerificationHardeningRegressions(unittest.TestCase):
  def test_deal_auditor_prohibited_categories_whitespace_and_corrupted_watch(self):
    da = SKILLS_DIR / "cue-wallet-deal-sniper" / "scripts" / "deal_auditor.py"
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      proof = td / "proof.png"
      proof.write_bytes(b"PNGDATA12345")
      out = td / "out.json"

      # Multi-word prohibited categories MUST be blocked as Tier 4 PROHIBITED
      prohibited_cases = [
          "bank wire",
          "international wire transfer",
          "amazon gift card",
          "online casino",
          "buy bitcoin",
          "usdt deposit",
          "p2p transfer",
      ]
      for cat in prohibited_cases:
        res = run_cli(da, [
            "stage-checkout", "--merchant", "MerchantX", "--item", "ItemX", "--total", "25",
            "--currency", "USD", "--category", cat, "--auto-approve-max", "0",
            "--hard-single-tx-cap", "100", "--hard-daily-cap", "200", "--spent-today", "0",
            "--evidence-path", str(proof), "--output", str(out),
        ])
        self.assertEqual(res.returncode, 2, f"Category {cat!r} should be blocked (exit 2), stderr={res.stderr}")
        self.assertEqual(
            json.loads(out.read_text(encoding="utf-8"))["status"],
            "BLOCKED_PROHIBITED",
            f"Category {cat!r} was not BLOCKED_PROHIBITED",
        )

      # Benign categories containing substrings like "wire" (wireless) or "gift" or "eth" (leather) MUST NOT false-block
      for safe_cat in ("wireless headphones", "birthday gift", "leather goods", "travel lodging"):
        res = run_cli(da, [
            "stage-checkout", "--merchant", "HonestShop", "--item", "Goods", "--total", "25",
            "--currency", "USD", "--category", safe_cat, "--auto-approve-max", "50",
            "--hard-single-tx-cap", "100", "--hard-daily-cap", "200", "--spent-today", "0",
            "--evidence-path", str(proof), "--output", str(out),
        ])
        self.assertEqual(res.returncode, 0, f"Benign category {safe_cat!r} falsely blocked: {res.stdout} {res.stderr}")
        self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["status"], "TIER_2_PREAUTHORIZED")

      # Whitespace-only / empty --merchant, --item, --currency, --category MUST exit 1 cleanly
      whitespace_cases = [
          ("merchant", "   "),
          ("merchant", ""),
          ("item", "   "),
          ("currency", "   "),
          ("category", "   "),
          ("category", "///"),
      ]
      for field, bad_val in whitespace_cases:
        params = {
            "merchant": "Shop",
            "item": "Item",
            "currency": "USD",
            "category": "travel",
        }
        params[field] = bad_val
        res = run_cli(da, [
            "stage-checkout", "--merchant", params["merchant"], "--item", params["item"],
            "--total", "25", "--currency", params["currency"], "--category", params["category"],
            "--auto-approve-max", "0", "--hard-single-tx-cap", "100", "--hard-daily-cap", "200",
            "--spent-today", "0", "--evidence-path", str(proof), "--output", str(out),
        ])
        self.assertEqual(res.returncode, 1, f"Empty/whitespace {field}={bad_val!r} should exit 1")
        self.assertNotIn("Traceback", res.stderr)

      # Corrupted / incomplete watch records in track-price MUST exit 1 without tracebacks
      corrupt_watches = [
          {"items": {"flt1": {"currency": "USD", "historical_low": "100"}}},
          {"items": {"flt1": {"currency": "USD", "baseline_price": "100"}}},
          {"items": {"flt1": {"currency": "USD", "baseline_price": "bad", "historical_low": "100"}}},
          {"items": {"flt1": {"currency": "USD", "baseline_price": "100", "historical_low": "100", "snapshots": "bad"}}},
          {"items": {"flt1": {"currency": "USD", "baseline_price": "100", "historical_low": "100", "snapshots": ["bad"]}}},
          {"items": {"flt1": {"currency": "USD", "baseline_price": "100", "historical_low": "100", "snapshots": [{"availability": "available"}]}}},
          {"items": {"flt1": {"currency": "USD", "baseline_price": "100", "historical_low": "100", "last_alerted_slot_date": "not-a-date"}}},
      ]
      for idx, payload in enumerate(corrupt_watches):
        w = td / f"corrupt_watch_{idx}.json"
        w.write_text(json.dumps(payload), encoding="utf-8")
        res = run_cli(da, [
            "track-price", "--watch-file", str(w), "--item-id", "flt1", "--price", "90",
            "--currency", "USD", "--availability", "available", "--min-drop-amount", "5",
            "--min-drop-pct", "5", "--output", str(out),
        ])
        self.assertEqual(res.returncode, 1, f"Corrupt watch #{idx} should exit 1, got {res.returncode}")
        self.assertNotIn("Traceback", res.stderr)

  def test_comms_tracker_multiline_scam_transcripts_and_digest_resilience(self):
    ct = SKILLS_DIR / "cue-call-and-email-ops" / "scripts" / "comms_tracker.py"
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      out = td / "out.json"

      multiline_scams = [
          "Urgent bank alert!\nPlease tell me the\n6-digit verification code we texted you.",
          "Halo!\nTolong sebutkan\nkode OTP verifikasi bank anda.",
          "Transfer your bitcoin\nto this\nwallet right now.",
      ]
      for idx, text in enumerate(multiline_scams):
        tf = td / f"scam_ml_{idx}.txt"
        tf.write_text(text, encoding="utf-8")
        res = run_cli(ct, [
            "triage-call", "--transcript-file", str(tf),
            "--caller-number", "+18005559999", "--output", str(out),
        ])
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(data["category"], "SCAM_SUSPECTED", f"Multiline scam #{idx} missed: {data}")
        self.assertFalse(data["interrupt_user"])
        self.assertTrue(data["do_not_disclose_warning"])
        self.assertTrue(data["matched_signals"])

      # export-digest handles partial approval entry without KeyError
      led = td / "partial_ledger.json"
      led.write_text(json.dumps({
          "interactions": [
              {"counterparty": "Vendor", "channel": "phone", "summary": "Quote", "quoted_amount": "50", "needs_approval": True},
          ]
      }), encoding="utf-8")
      dig = td / "digest.md"
      r_dig = run_cli(ct, ["export-digest", "--ledger", str(led), "--output", str(dig)])
      self.assertEqual(r_dig.returncode, 0, r_dig.stderr)
      self.assertIn("Vendor", dig.read_text(encoding="utf-8"))

  def test_sub_defender_triage_coverage_malformed_records_and_cancel_draft_validation(self):
    sd = SKILLS_DIR / "cue-inbox-subscription-defender" / "scripts" / "sub_defender.py"
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      out = td / "out.json"

      # Real-world renewal & receipt emails must not fall through to GENERAL_REVIEW
      msgs = td / "msgs.json"
      msgs.write_text(json.dumps([
          {"id": "1", "sender": "billing@saas.io", "subject": "Your subscription will renew on Dec 10", "snippet": "Manage plan"},
          {"id": "2", "sender": "billing@cloud.io", "subject": "Notice", "snippet": "Your plan is set to renew automatically"},
          {"id": "3", "sender": "orders@shop.com", "subject": "Receipt for your order #1234", "snippet": "Items shipped"},
          {"id": "4", "sender": "friend@ex.com", "subject": "Coffee next Tuesday?", "snippet": "Let me know if you are free"},
      ]), encoding="utf-8")
      r_tri = run_cli(sd, ["triage-inbox", "--messages-file", str(msgs), "--output", str(out)])
      self.assertEqual(r_tri.returncode, 0, r_tri.stderr)
      tri = json.loads(out.read_text(encoding="utf-8"))
      self.assertEqual(tri["counts"]["SECURITY_BILLING"], 2)
      self.assertEqual(tri["counts"]["RECEIPT_ARCHIVE"], 1)
      self.assertEqual(tri["counts"]["GENERAL_REVIEW"], 1)

      # Malformed record entries in scan-renewals MUST return exit 1 cleanly (no traceback)
      malformed_ledgers = [
          {"records": ["not-a-dict"]},
          {"records": [{"status": "active", "record_id": "r1"}]},
          {"records": [{
              "record_id": "r1", "merchant": "M", "plan": "P", "currency": "USD",
              "amount": "10", "cycle": "monthly", "status": "active",
              "renewal_date": "not-a-date", "cancel_deadline": "2026-12-01",
          }]},
          {"records": [{
              "record_id": "r1", "merchant": "M", "plan": "P", "currency": "USD",
              "amount": True, "cycle": "monthly", "status": "active",
              "renewal_date": "2026-12-10", "cancel_deadline": "2026-12-07",
          }]},
          {"records": [{
              "record_id": "r1", "merchant": "M", "plan": "P", "currency": "USD",
              "amount": "10", "cycle": "monthly", "status": "mystery",
              "renewal_date": "2026-12-10", "cancel_deadline": "2026-12-07",
          }]},
      ]
      for idx, payload in enumerate(malformed_ledgers):
        led = td / f"bad_led_{idx}.json"
        led.write_text(json.dumps(payload), encoding="utf-8")
        res = run_cli(sd, [
            "scan-renewals", "--ledger", str(led), "--as-of-date", "2026-12-01",
            "--window-days", "5", "--output", str(out),
        ])
        self.assertEqual(res.returncode, 1, f"Malformed ledger #{idx} should exit 1")
        self.assertNotIn("Traceback", res.stderr)

      # generate-cancel-draft rejects empty/whitespace-only --user-name and --agent-email
      good_led = td / "good_led.json"
      r_ing = run_cli(sd, [
          "ingest-record", "--ledger", str(good_led), "--merchant", "Acme", "--plan", "Pro",
          "--amount", "15", "--currency", "USD", "--cycle", "monthly",
          "--renewal-date", "2026-12-20", "--cancel-before-days", "3",
          "--status", "active", "--output", str(out),
      ])
      self.assertEqual(r_ing.returncode, 0, r_ing.stderr)
      rec_id = json.loads(out.read_text(encoding="utf-8"))["record"]["record_id"]

      for uname, aemail in (("   ", "agent@cue.ai"), ("Alex", "   "), ("", "")):
        r_bad = run_cli(sd, [
            "generate-cancel-draft", "--ledger", str(good_led), "--record-id", rec_id,
            "--user-name", uname, "--agent-email", aemail, "--output", str(out),
        ])
        self.assertEqual(r_bad.returncode, 1, f"Should reject user_name={uname!r}, agent_email={aemail!r}")
        self.assertNotIn("Traceback", r_bad.stderr)

  def test_schedule_ops_and_dream_swarm_malformed_nested_entries_exit_cleanly(self):
    so = SKILLS_DIR / "cue-routine-calendar-autopilot" / "scripts" / "schedule_ops.py"
    ds = SKILLS_DIR / "cue-dream-group-orchestrator" / "scripts" / "dream_swarm.py"
    cg = SKILLS_DIR / "cue-credit-guard" / "scripts" / "credit_guard.py"

    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      brief_out = td / "brief.md"
      ctx_out = td / "ctx.md"
      out = td / "out.json"

      # Malformed audit_file nested entries in schedule_ops build-briefing
      bad_audits = [
          {"date": "2026-12-01", "conflicts": "not-a-list"},
          {"date": "2026-12-01", "conflicts": [{"overlap_mins": 15, "event_a": {}, "event_b": {"title": "B"}}]},
          {"date": "2026-12-01", "buffer_squeezes": [{"gap_mins": "bad", "from_event": "A", "to_event": "B"}]},
          {"date": "2026-12-01", "events": [{"title": "Missing time_range"}]},
          {"date": "2026-12-01", "free_blocks": [{"label": "09:00-10:00", "duration_mins": "bad"}]},
          {"date": "2026-12-01", "free_blocks": [{"label": "09:00-10:00", "duration_mins": True}]},
      ]
      for idx, payload in enumerate(bad_audits):
        aud_f = td / f"bad_audit_{idx}.json"
        aud_f.write_text(json.dumps(payload), encoding="utf-8")
        res = run_cli(so, [
            "build-briefing", "--audit-file", str(aud_f), "--max-words", "80", "--output", str(brief_out),
        ])
        self.assertEqual(res.returncode, 1, f"Malformed audit #{idx} should exit 1")
        self.assertNotIn("Traceback", res.stderr)

      # Malformed alerts_file in schedule_ops build-briefing
      ok_audit = td / "ok_audit.json"
      ok_audit.write_text(json.dumps({"date": "2026-12-01", "events": []}), encoding="utf-8")
      bad_alerts = td / "bad_alerts.json"
      bad_alerts.write_text(json.dumps({"alerts": "not-a-list"}), encoding="utf-8")
      res_al = run_cli(so, [
          "build-briefing", "--audit-file", str(ok_audit), "--alerts-file", str(bad_alerts),
          "--max-words", "80", "--output", str(brief_out),
      ])
      self.assertEqual(res_al.returncode, 1)
      self.assertNotIn("Traceback", res_al.stderr)

      # Malformed user_profile.json nested entries in dream_swarm export-context & dream-consolidate
      bad_profiles = [
          {"semantic_facts": ["not-a-dict"]},
          {"semantic_facts": [{"category": "travel", "key": "seat"}]},
          {"semantic_facts": [{"category": "travel", "key": "seat", "value": "window", "confidence": "bad"}]},
          {"semantic_facts": [{"category": "travel", "key": "seat", "value": "window", "confidence": None}]},
          {"semantic_facts": [{"category": "travel", "key": "seat", "value": "window", "confidence": True}]},
          {"semantic_facts": [{"category": "travel", "key": "seat", "value": "window", "confidence": 0.9, "confirmations": "bad"}]},
      ]
      ins = td / "ins.json"
      ins.write_text(json.dumps({"extracted_insights": []}), encoding="utf-8")
      for idx, payload in enumerate(bad_profiles):
        pf = td / f"bad_prof_{idx}.json"
        pf.write_text(json.dumps(payload), encoding="utf-8")
        r_ec = run_cli(ds, ["export-context", "--profile", str(pf), "--max-facts", "5", "--output", str(ctx_out)])
        self.assertEqual(r_ec.returncode, 1, f"Malformed profile #{idx} should exit 1 in export-context")
        self.assertNotIn("Traceback", r_ec.stderr)

        r_dc = run_cli(ds, [
            "dream-consolidate", "--profile", str(pf), "--insights-file", str(ins),
            "--min-confidence", "0.75", "--max-episodic-days", "30", "--output", str(out),
        ])
        self.assertEqual(r_dc.returncode, 1, f"Malformed profile #{idx} should exit 1 in dream-consolidate")
        self.assertNotIn("Traceback", r_dc.stderr)

      # Malformed state.json in credit_guard log-action & summary exits 1 without tracebacks
      bad_state = td / "bad_cg_state.json"
      bad_state.write_text(json.dumps({
          "task_id": "t1",
          "goal": "g",
          "started_at": "2026-12-01T00:00:00Z",
          "budgets": {"max_steps": True, "max_retries": 2, "max_browser_loads": 2, "max_credits": "10"},
          "usage": {"total_steps": 0, "browser_loads": 0, "credits_used": "0"},
          "breaker": {"status": "ACTIVE", "reasons": []},
          "evidence_checks": ["bad"],
      }), encoding="utf-8")
      r_cg_log = run_cli(cg, [
          "log-action", "--state", str(bad_state), "--action-type", "shell",
          "--target", "ls", "--status", "ok", "--credits", "1", "--output", str(out),
      ])
      self.assertEqual(r_cg_log.returncode, 1)
      self.assertNotIn("Traceback", r_cg_log.stderr)

      r_cg_sum = run_cli(cg, [
          "summary", "--state", str(bad_state), "--format", "markdown", "--output", str(brief_out),
      ])
      self.assertEqual(r_cg_sum.returncode, 1)
      self.assertNotIn("Traceback", r_cg_sum.stderr)


class TestAdversarialHardeningRegressions(unittest.TestCase):
  def test_deal_auditor_decimal_overflow_false_positives_and_dir_output(self):
    da = SKILLS_DIR / "cue-wallet-deal-sniper" / "scripts" / "deal_auditor.py"
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      proof = td / "proof.png"
      proof.write_bytes(b"PNGDATA12345")
      out = td / "out.json"

      # Huge decimals must exit cleanly without decimal.InvalidOperation traceback
      r_big_chk = run_cli(da, [
          "stage-checkout", "--merchant", "M", "--item", "I", "--total", "1e30",
          "--currency", "USD", "--category", "travel", "--auto-approve-max", "0",
          "--hard-single-tx-cap", "100", "--hard-daily-cap", "200", "--spent-today", "0",
          "--evidence-path", str(proof), "--output", str(out),
      ])
      self.assertEqual(r_big_chk.returncode, 1)
      self.assertNotIn("Traceback", r_big_chk.stderr)

      r_big_trk = run_cli(da, [
          "track-price", "--watch-file", str(td / "w.json"), "--item-id", "x", "--price", "1e30",
          "--currency", "USD", "--availability", "available", "--min-drop-amount", "1",
          "--min-drop-pct", "5", "--output", str(out),
      ])
      self.assertEqual(r_big_trk.returncode, 1)
      self.assertNotIn("Traceback", r_big_trk.stderr)

      cands = td / "cands.json"
      cands.write_text(json.dumps([{
          "id": "big", "name": "Big", "vendor": "V", "currency": "USD",
          "base_price": "1e30", "fees": {}, "source_url": "https://ex.com", "verified_at": "2026-11-28T10:00:00z",
      }]), encoding="utf-8")
      r_big_cmp = run_cli(da, [
          "compare", "--candidates-file", str(cands), "--max-total", "100", "--currency", "USD", "--output", str(out),
      ])
      self.assertEqual(r_big_cmp.returncode, 0, r_big_cmp.stderr)
      self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["disqualified_count"], 1)

      # Hardware/book categories containing "wire" or "crypto" substrings must NOT false-block
      for safe_cat in ("copper wire", "wire shelving", "cryptography textbook"):
        r_safe = run_cli(da, [
            "stage-checkout", "--merchant", "Shop", "--item", "Goods", "--total", "25",
            "--currency", "USD", "--category", safe_cat, "--auto-approve-max", "50",
            "--hard-single-tx-cap", "100", "--hard-daily-cap", "200", "--spent-today", "0",
            "--evidence-path", str(proof), "--output", str(out),
        ])
        self.assertEqual(r_safe.returncode, 0, f"{safe_cat!r} falsely blocked: {r_safe.stdout} {r_safe.stderr}")
        self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["status"], "TIER_2_PREAUTHORIZED")

      # Additional Tier 4 prohibited variants MUST still be blocked
      for bad_cat in ("wire", "swift wire", "egiftcard", "crypto wallet"):
        r_bad = run_cli(da, [
            "stage-checkout", "--merchant", "M", "--item", "I", "--total", "25",
            "--currency", "USD", "--category", bad_cat, "--auto-approve-max", "50",
            "--hard-single-tx-cap", "100", "--hard-daily-cap", "200", "--spent-today", "0",
            "--evidence-path", str(proof), "--output", str(out),
        ])
        self.assertEqual(r_bad.returncode, 2, f"{bad_cat!r} should be blocked")
        self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["status"], "BLOCKED_PROHIBITED")

      # Passing an existing directory as --output exits 1 cleanly with no leaked .tmp files
      r_dir = run_cli(da, [
          "stage-checkout", "--merchant", "Shop", "--item", "Goods", "--total", "25",
          "--currency", "USD", "--category", "travel", "--auto-approve-max", "50",
          "--hard-single-tx-cap", "100", "--hard-daily-cap", "200", "--spent-today", "0",
          "--evidence-path", str(proof), "--output", str(td),
      ])
      self.assertEqual(r_dir.returncode, 1)
      self.assertNotIn("Traceback", r_dir.stderr)
      self.assertEqual(list(td.glob("*.tmp")), [])

  def test_comms_tracker_scam_gerunds_passwords_ssn_urgent_and_validation(self):
    ct = SKILLS_DIR / "cue-call-and-email-ops" / "scripts" / "comms_tracker.py"
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      out = td / "out.json"

      for idx, text in enumerate([
          "Urgent bank alert!\nPlease verify by reading me the 6-digit verification code.",
          "Please tell me your one-time password immediately.",
          "Please share your online banking password so I can unlock your account.",
          "Please confirm your social security number right now.",
      ]):
        tf = td / f"scam_adv_{idx}.txt"
        tf.write_text(text, encoding="utf-8")
        res = run_cli(ct, [
            "triage-call", "--transcript-file", str(tf),
            "--caller-number", "+18005551234", "--output", str(out),
        ])
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["category"], "SCAM_SUSPECTED")

      # Natural courier phrasing triggers URGENT_INTERRUPT
      tf_urg = td / "courier.txt"
      tf_urg.write_text("Hi, the courier is at the door with your signed package.", encoding="utf-8")
      r_urg = run_cli(ct, [
          "triage-call", "--transcript-file", str(tf_urg),
          "--caller-number", "+18005551234", "--output", str(out),
      ])
      self.assertEqual(r_urg.returncode, 0, r_urg.stderr)
      self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["category"], "URGENT_INTERRUPT")

      # Whitespace-only --caller-number rejected cleanly
      r_ws = run_cli(ct, [
          "triage-call", "--transcript-file", str(tf_urg),
          "--caller-number", "   ", "--output", str(out),
      ])
      self.assertEqual(r_ws.returncode, 1)
      self.assertNotIn("Traceback", r_ws.stderr)

      # Non-dict interaction entry rejected cleanly in log-interaction & export-digest
      bad_led = td / "bad_led.json"
      bad_led.write_text(json.dumps({"interactions": ["not-a-dict"]}), encoding="utf-8")
      r_log = run_cli(ct, [
          "log-interaction", "--ledger", str(bad_led), "--channel", "email",
          "--direction", "outbound", "--counterparty", "X", "--summary", "hi", "--output", str(out),
      ])
      self.assertEqual(r_log.returncode, 1)
      r_dig = run_cli(ct, ["export-digest", "--ledger", str(bad_led), "--output", str(td / "dig.md")])
      self.assertEqual(r_dig.returncode, 1)

  def test_sub_defender_redos_triage_overflow_and_corrupt_cancel_draft(self):
    sd = SKILLS_DIR / "cue-inbox-subscription-defender" / "scripts" / "sub_defender.py"
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      out = td / "out.json"

      # Real-world billing/renewal/receipt variants must classify accurately
      expected = {
          "trial_ends_on": "SECURITY_BILLING",
          "will_auto_renew": "SECURITY_BILLING",
          "sub_renewal_on": "SECURITY_BILLING",
          "card_charged": "SECURITY_BILLING",
          "couldnt_process": "SECURITY_BILLING",
          "payment_unsucc": "SECURITY_BILLING",
          "invoice_for_dec": "RECEIPT_ARCHIVE",
          "payment_conf": "RECEIPT_ARCHIVE",
          "monthly_inv_ready": "RECEIPT_ARCHIVE",
      }
      msgs = td / "msgs.json"
      msgs.write_text(json.dumps([
          {"id": "trial_ends_on", "sender": "b@s.io", "subject": "Your free trial ends on Dec 5", "snippet": "Cancel anytime"},
          {"id": "will_auto_renew", "sender": "b@s.io", "subject": "Notice", "snippet": "Your membership will automatically renew next month"},
          {"id": "sub_renewal_on", "sender": "b@s.io", "subject": "Subscription renewal on Dec 10", "snippet": "$19.99"},
          {"id": "card_charged", "sender": "b@s.io", "subject": "Heads up", "snippet": "Your card will be charged $29 next week"},
          {"id": "couldnt_process", "sender": "b@s.io", "subject": "Action needed", "snippet": "We couldn't process your payment"},
          {"id": "payment_unsucc", "sender": "b@s.io", "subject": "Payment unsuccessful", "snippet": "Try again"},
          {"id": "invoice_for_dec", "sender": "b@s.io", "subject": "Invoice for December 2026", "snippet": "See attached PDF"},
          {"id": "payment_conf", "sender": "b@s.io", "subject": "Payment confirmation", "snippet": "Paid $19.99"},
          {"id": "monthly_inv_ready", "sender": "b@s.io", "subject": "Your monthly invoice is ready", "snippet": "Download"},
      ]), encoding="utf-8")
      r_tri = run_cli(sd, ["triage-inbox", "--messages-file", str(msgs), "--output", str(out)])
      self.assertEqual(r_tri.returncode, 0, r_tri.stderr)
      tri = json.loads(out.read_text(encoding="utf-8"))
      actual = {it["id"]: bname for bname, items in tri["buckets"].items() for it in items}
      self.assertEqual(actual, expected)

      # ReDoS regression guard: 400KB repeated "action required " must finish linearly (<2s)
      prev_dwb = sys.dont_write_bytecode
      sys.dont_write_bytecode = True
      try:
        spec = importlib.util.spec_from_file_location("sub_defender_mod", sd)
        sd_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sd_mod)
      finally:
        sys.dont_write_bytecode = prev_dwb
      huge = "action required " * 25000 + "xyz"
      t0 = time.perf_counter()
      for _, pats in sd_mod.TRIAGE_RULES:
        for pat in pats:
          re.search(pat, huge, flags=re.IGNORECASE | re.DOTALL)
      self.assertLess(time.perf_counter() - t0, 2.0)

      # Decimal overflow and date underflow exit 1 cleanly
      r_ovf = run_cli(sd, [
          "ingest-record", "--ledger", str(td / "l1.json"), "--merchant", "M", "--plan", "P",
          "--amount", "1e30", "--currency", "USD", "--cycle", "monthly", "--renewal-date", "2026-12-10",
          "--cancel-before-days", "3", "--status", "active", "--output", str(out),
      ])
      self.assertEqual(r_ovf.returncode, 1)
      self.assertNotIn("Traceback", r_ovf.stderr)

      r_date = run_cli(sd, [
          "ingest-record", "--ledger", str(td / "l2.json"), "--merchant", "M", "--plan", "P",
          "--amount", "10", "--currency", "USD", "--cycle", "monthly", "--renewal-date", "0001-01-01",
          "--cancel-before-days", "10", "--status", "active", "--output", str(out),
      ])
      self.assertEqual(r_date.returncode, 1)
      self.assertNotIn("Traceback", r_date.stderr)

      # Corrupted record & newline header injection rejected in generate-cancel-draft
      bad_cd = td / "bad_cd.json"
      bad_cd.write_text(json.dumps({"records": [{
          "record_id": "sub_1", "merchant": "   ", "plan": "Pro", "amount": True,
          "currency": "USD", "renewal_date": "not-a-date", "status": "mystery",
      }]}), encoding="utf-8")
      r_cd = run_cli(sd, [
          "generate-cancel-draft", "--ledger", str(bad_cd), "--record-id", "sub_1",
          "--user-name", "Alex", "--agent-email", "a@cue.ai", "--output", str(out),
      ])
      self.assertEqual(r_cd.returncode, 1)
      self.assertNotIn("Traceback", r_cd.stderr)

  def test_schedule_ops_dst_transitions_and_briefing_edge_cases(self):
    so_path = SKILLS_DIR / "cue-routine-calendar-autopilot" / "scripts" / "schedule_ops.py"

    class MockUSTZ(tzinfo):
      """Pure-stdlib PEP-495 US Eastern 2026 DST tzinfo (Mar 8 spring-forward, Nov 1 fall-back)."""

      def utcoffset(self, dt):
        if dt is None:
          return timedelta(hours=-5)
        d = dt.replace(tzinfo=None)
        if d < datetime(2026, 3, 8, 2, 0):
          return timedelta(hours=-5)
        if d < datetime(2026, 11, 1, 1, 0):
          return timedelta(hours=-4)
        if d < datetime(2026, 11, 1, 2, 0):
          return timedelta(hours=-5) if dt.fold else timedelta(hours=-4)
        return timedelta(hours=-5)

      def dst(self, dt):
        return timedelta(hours=1) if self.utcoffset(dt) == timedelta(hours=-4) else timedelta(0)

      def tzname(self, dt):
        return "EDT" if self.dst(dt) else "EST"

      def fromutc(self, dt):
        dtoff = dt.replace(tzinfo=None)
        if dtoff < datetime(2026, 3, 8, 7, 0):
          return (dtoff - timedelta(hours=5)).replace(tzinfo=self, fold=0)
        if dtoff < datetime(2026, 11, 1, 6, 0):
          return (dtoff - timedelta(hours=4)).replace(tzinfo=self, fold=0)
        local = dtoff - timedelta(hours=5)
        fold = 1 if datetime(2026, 11, 1, 1, 0) <= local < datetime(2026, 11, 1, 2, 0) else 0
        return local.replace(tzinfo=self, fold=fold)

    prev_dwb = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
      spec = importlib.util.spec_from_file_location("schedule_ops_dst_mod", so_path)
      so = importlib.util.module_from_spec(spec)
      spec.loader.exec_module(so)
    finally:
      sys.dont_write_bytecode = prev_dwb

    so.parse_tz_offset = lambda raw: MockUSTZ()
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      aud_out = td / "aud.json"

      # Fall-back day: A (04:30Z..05:30Z) and B (06:00Z..07:00Z) are 30m apart -> 0 conflicts
      ev_fb = td / "fb.json"
      ev_fb.write_text(json.dumps([
          {"id": "A", "title": "Early", "start": "2026-11-01T00:30:00-04:00", "end": "2026-11-01T01:30:00-04:00"},
          {"id": "B", "title": "Late", "start": "2026-11-01T01:00:00-05:00", "end": "2026-11-01T02:00:00-05:00"},
      ]), encoding="utf-8")
      ns_fb = so.build_parser().parse_args([
          "audit-day", "--events-file", str(ev_fb), "--date", "2026-11-01",
          "--tz-offset", "America/New_York", "--min-buffer-mins", "15",
          "--day-start", "00:00", "--day-end", "23:59", "--output", str(aud_out),
      ])
      self.assertEqual(so.cmd_audit_day(ns_fb), 0)
      self.assertEqual(json.loads(aud_out.read_text(encoding="utf-8"))["conflict_count"], 0)

      # Spanning fall-back event (01:30 EDT -> 01:15 EST = 45m) must be accepted
      ev_span = td / "span.json"
      ev_span.write_text(json.dumps([
          {"id": "C", "title": "Overnight", "start": "2026-11-01T01:30:00-04:00", "end": "2026-11-01T01:15:00-05:00"},
      ]), encoding="utf-8")
      ns_span = so.build_parser().parse_args([
          "audit-day", "--events-file", str(ev_span), "--date", "2026-11-01",
          "--tz-offset", "America/New_York", "--min-buffer-mins", "15",
          "--day-start", "00:00", "--day-end", "23:59", "--output", str(aud_out),
      ])
      self.assertEqual(so.cmd_audit_day(ns_span), 0)

      # Spring-forward day: 01:30 EST -> 03:30 EDT is 60 real minutes, and reschedule skips nonexistent 02:xx
      ev_sf = td / "sf.json"
      ev_sf.write_text(json.dumps([
          {"id": "S1", "title": "Before", "start": "2026-03-08T01:00:00-05:00", "end": "2026-03-08T01:30:00-05:00"},
          {"id": "S2", "title": "After", "start": "2026-03-08T03:30:00-04:00", "end": "2026-03-08T04:00:00-04:00"},
      ]), encoding="utf-8")
      ns_sf = so.build_parser().parse_args([
          "audit-day", "--events-file", str(ev_sf), "--date", "2026-03-08",
          "--tz-offset", "America/New_York", "--min-buffer-mins", "15",
          "--day-start", "00:00", "--day-end", "06:00", "--output", str(aud_out),
      ])
      self.assertEqual(so.cmd_audit_day(ns_sf), 0)
      sf_block = next(b for b in json.loads(aud_out.read_text(encoding="utf-8"))["free_blocks"] if "01:30" in b["label"])
      self.assertEqual(sf_block["duration_mins"], 60)

      res_out = td / "res_sf.json"
      ns_res = so.build_parser().parse_args([
          "propose-reschedule", "--events-file", str(ev_sf), "--date", "2026-03-08",
          "--tz-offset", "America/New_York", "--duration-mins", "60", "--buffer-mins", "0",
          "--earliest", "01:00", "--latest", "04:00", "--max-options", "3", "--output", str(res_out),
      ])
      self.assertEqual(so.cmd_propose_reschedule(ns_res), 0)
      self.assertEqual(json.loads(res_out.read_text(encoding="utf-8"))["options"][0]["label"], "01:30-03:30")

      # build-briefing: string "false" needs_approval, alert without amount/currency, blank date
      ok_aud = td / "ok_aud.json"
      ok_aud.write_text(json.dumps({"date": "   ", "events": []}), encoding="utf-8")
      al1 = td / "al1.json"
      al1.write_text(json.dumps({"logged": {"counterparty": "X", "channel": "email", "summary": "Skip", "needs_approval": "false"}}), encoding="utf-8")
      brf = td / "brf.md"
      r1 = run_cli(so_path, ["build-briefing", "--audit-file", str(ok_aud), "--alerts-file", str(al1), "--max-words", "100", "--output", str(brf)])
      self.assertEqual(r1.returncode, 0, r1.stderr)
      b1 = brf.read_text(encoding="utf-8")
      self.assertNotIn("APPROVAL:", b1)
      self.assertIn("Today", b1)

      al2 = td / "al2.json"
      al2.write_text(json.dumps({"alerts": [{"alert_type": "REMINDER", "merchant": "Gym"}]}), encoding="utf-8")
      r2 = run_cli(so_path, ["build-briefing", "--audit-file", str(ok_aud), "--alerts-file", str(al2), "--max-words", "100", "--output", str(brf)])
      self.assertEqual(r2.returncode, 0, r2.stderr)
      b2 = brf.read_text(encoding="utf-8")
      self.assertIn("REMINDER: Gym", b2)
      self.assertNotIn("( )", b2)

  def test_dream_swarm_empty_timestamps_deprecated_validation_and_credit_guard_schema(self):
    ds = SKILLS_DIR / "cue-dream-group-orchestrator" / "scripts" / "dream_swarm.py"
    cg = SKILLS_DIR / "cue-credit-guard" / "scripts" / "credit_guard.py"

    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      out = td / "out.json"

      # Signed handoff packet with empty or null created_at / expires_at MUST be rejected (exit 2)
      for override in ({"created_at": ""}, {"created_at": None}, {"expires_at": ""}, {"expires_at": None}):
        core = {
            "schema_version": "1.0", "platform": "cue-by-manus", "task_id": "t1",
            "from_agent": "A", "to_agent": "B", "objective": "Obj",
            "hop": 1, "max_hops": 3, "credits_remaining": "10",
            "created_at": "2026-11-01T00:00:00Z", "expires_at": "2099-01-01T00:00:00Z",
            "verified_facts": [{"statement": "s", "evidence": "e"}], "open_risks": [],
        }
        core.update(override)
        pkt = dict(core)
        pkt["payload_digest"] = hashlib.sha256(
            json.dumps(core, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        pf = td / "pkt.json"
        pf.write_text(json.dumps(pkt), encoding="utf-8")
        r = run_cli(ds, ["validate-handoff", "--packet", str(pf), "--now-iso", "2026-11-02T00:00:00Z", "--output", str(out)])
        self.assertEqual(r.returncode, 2, f"Empty/null timestamp {override!r} bypassed validation!")
        self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["status"], "REJECTED_HANDOFF")

      # Corrupted deprecated_facts rejected cleanly
      bad_prof = td / "bad_dep.json"
      bad_prof.write_text(json.dumps({"semantic_facts": [], "deprecated_facts": ["not-a-dict"]}), encoding="utf-8")
      r_ec = run_cli(ds, ["export-context", "--profile", str(bad_prof), "--max-facts", "5", "--output", str(td / "ctx.md")])
      self.assertEqual(r_ec.returncode, 1)
      self.assertNotIn("Traceback", r_ec.stderr)

      # credit_guard rejects corrupted counts_by_type in log-action & corrupt budgets/credits in summary
      cg_corrupt1 = td / "cg1.json"
      cg_corrupt1.write_text(json.dumps({
          "task_id": "t1", "goal": "g", "started_at": "2026-12-01T00:00:00Z",
          "budgets": {"max_steps": 5, "max_retries": 2, "max_browser_loads": 2, "max_credits": "10"},
          "usage": {"total_steps": 0, "browser_loads": 0, "credits_used": "0", "counts_by_type": {"shell": "bad"}},
          "breaker": {"status": "ACTIVE", "reasons": []},
          "actions": [], "evidence_checks": [],
      }), encoding="utf-8")
      r_cg1 = run_cli(cg, [
          "log-action", "--state", str(cg_corrupt1), "--action-type", "shell",
          "--target", "ls", "--status", "ok", "--credits", "1", "--output", str(out),
      ])
      self.assertEqual(r_cg1.returncode, 1)
      self.assertNotIn("Traceback", r_cg1.stderr)

      cg_corrupt2 = td / "cg2.json"
      cg_corrupt2.write_text(json.dumps({
          "task_id": "t1", "goal": "g", "started_at": "2026-12-01T00:00:00Z",
          "budgets": {"max_steps": True, "max_retries": 2, "max_browser_loads": 2, "max_credits": "10"},
          "usage": {"total_steps": 0, "browser_loads": 0, "credits_used": "corrupt"},
          "breaker": {"status": "ACTIVE", "reasons": []},
          "actions": [], "evidence_checks": [],
      }), encoding="utf-8")
      r_cg2 = run_cli(cg, ["summary", "--state", str(cg_corrupt2), "--format", "markdown", "--output", str(td / "sum.md")])
      self.assertEqual(r_cg2.returncode, 1)
      self.assertNotIn("Traceback", r_cg2.stderr)

      # verify-evidence rejects whitespace-only required JSON key values
      cg_ok = td / "cg_ok.json"
      run_cli(cg, [
          "init", "--task-id", "ws1", "--goal", "g", "--max-steps", "5",
          "--max-retries", "2", "--max-browser-loads", "2", "--max-credits", "10", "--output", str(cg_ok),
      ])
      ws_art = td / "ws.json"
      ws_art.write_text(json.dumps({"ranked_at": "   "}), encoding="utf-8")
      ws_claims = td / "ws_claims.json"
      ws_claims.write_text(json.dumps([{"claim": "non-empty", "artifact_path": str(ws_art), "required_keys": ["ranked_at"]}]), encoding="utf-8")
      r_ws = run_cli(cg, ["verify-evidence", "--state", str(cg_ok), "--claims-file", str(ws_claims), "--output", str(out)])
      self.assertEqual(r_ws.returncode, 2)
      self.assertFalse(json.loads(out.read_text(encoding="utf-8"))["passed"])


if __name__ == "__main__":
  unittest.main()
