"""Automated unit, adversarial, tamper-detection, SVG/XML safe-zone, and full
end-to-end @BukuCatatanLM multi-agent integration tests for:
  content-creator-studio/skills/cue-creator-science-shorts/scripts/science_shorts_studio.py

Verifies interoperability across:
  Snipy (research_scout.py) -> scripter (script_architect.py) ->
  ProQ Step 3A (science_shorts_studio.py) -> ProQ Step 3B (production_qa.py) ->
  beacon (delivery_ops.py) + dream_swarm.py + credit_guard.py.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = ROOT / "skills"
CREATOR_SKILLS_DIR = ROOT / "content-creator-studio" / "skills"

RESEARCH_CLI = CREATOR_SKILLS_DIR / "cue-creator-research-scout" / "scripts" / "research_scout.py"
SCRIPT_CLI = CREATOR_SKILLS_DIR / "cue-creator-script-architect" / "scripts" / "script_architect.py"
SHORTS_CLI = CREATOR_SKILLS_DIR / "cue-creator-science-shorts" / "scripts" / "science_shorts_studio.py"
PROD_CLI = CREATOR_SKILLS_DIR / "cue-creator-production-qa" / "scripts" / "production_qa.py"
DELIVERY_CLI = CREATOR_SKILLS_DIR / "cue-creator-delivery-ops" / "scripts" / "delivery_ops.py"
DREAM_CLI = SKILLS_DIR / "cue-dream-group-orchestrator" / "scripts" / "dream_swarm.py"
CREDIT_CLI = SKILLS_DIR / "cue-credit-guard" / "scripts" / "credit_guard.py"


def run_cli(script_path: Path, args: list[str], env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
  return subprocess.run(
      [sys.executable, str(script_path), *args],
      capture_output=True,
      text=True,
      check=False,
      env=env,
  )


def make_kerupuk_standalone_spec(visual_mode: str = "dark_blueprint", accent_theme: str = "teal") -> dict:
  return {
      "episode_id": "kerupuk_mekar_01",
      "title": "Kenapa Kerupuk Bisa Mekar Saat Digoreng?",
      "visual_mode": visual_mode,
      "accent_theme": accent_theme,
      "format_tier": "compact",
      "cover_title": "KERUPUK KOK MEKAR?",
      "cover_kicker": "SAINS PANGAN",
      "include_cover_card": True,
      "cover_intro_secs": 0.0,
      "include_outro_card": True,
      "outro_duration_secs": 2.5,
      "mechanism_summary": (
          "Kerupuk mekar karena 10-12% air terperangkap dalam matriks pati tergelatinisasi "
          "menguap cepat di minyak 180 C dan mengunci rongga pori renyah."
      ),
      "scope_boundary": (
          "Tingkat pengembangan bergantung pada kadar air awal adonan, komposisi pati, dan suhu minyak."
      ),
      "sources": [
          {
              "claim_id": "CLM-K01",
              "citation": "Taewee et al., Food Research International (2011) - Starch gelatinization & cracker puffing",
              "url": "https://doi.org/10.1016/j.foodres.2011.01.001",
              "source_tier": "primary",
          },
          {
              "claim_id": "CLM-K02",
              "citation": "Kyaw et al., Journal of Food Engineering (2001) - Moisture & oil temperature window 170-190 C",
              "url": "https://www.sciencedirect.com/science/article/pii/S0260877400001234",
              "source_tier": "primary",
          },
      ],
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
          "penjelasan ilmiah",
      ],
      "sections": [
          {
              "id": "S1",
              "role": "hook",
              "narration": "Kenapa kerupuk mentah yang tipis dan keras bisa mekar tiga kali lipat begitu masuk minyak panas?",
              "on_screen_text": "KERUPUK MEKAR 3X LIPAT?",
              "visual_cue": "Skema angka suhu minyak 180 C dan pengembangan kerupuk",
              "diagram_type": "metric_callout",
              "epistemic_label": "ILUSTRASI SKEMA",
              "cited_claim_ids": ["CLM-K01"],
              "diagram_data": {
                  "value": "170-190 C",
                  "unit": "Suhu Minyak Kritis",
                  "context": "Panas tinggi mengubah air terperangkap menjadi uap dalam hitungan detik.",
                  "bar_pct": 85,
                  "source_label": "CLM-K01 & CLM-K02",
              },
          },
          {
              "id": "S2",
              "role": "body",
              "narration": (
                  "Saat adonan dikukus lalu dijemur, pati membentuk gel padat yang masih menjebak sekitar "
                  "sepuluh persen air. Begitu terkena minyak bersuhu seratus delapan puluh derajat, "
                  "air itu menguap serentak dan mendorong dinding pati melunak hingga terbentuk rongga renyah."
              ),
              "on_screen_text": "Tiga Tahap Ekspansi Pati",
              "visual_cue": "Alur 3 tahap pati + air -> uap -> pori renyah",
              "diagram_type": "process_flow",
              "epistemic_label": "SKEMATIS \u2022 TIDAK BERSKALA",
              "cited_claim_ids": ["CLM-K01", "CLM-K02"],
              "diagram_data": {
                  "steps": [
                      {"label": "Pati Tergelatinisasi", "detail": "Menyimpan 10-12% air terperangkap", "badge": "10-12% AIR"},
                      {"label": "Uap Cepat Mengembang", "detail": "Air mendidih cepat membentuk tekanan gas", "badge": "180 C"},
                      {"label": "Pori Renyah Mengeras", "detail": "Matriks pati mengering mengunci rongga", "badge": "RENYAH"},
                  ]
              },
          },
          {
              "id": "S3",
              "role": "cta",
              "narration": (
                  "Namun hasil mekar tetap bergantung pada kadar air dan suhu minyak. "
                  "Referensi jurnal ada di deskripsi, dan tulis fenomena dapur lain di kolom komentar."
              ),
              "on_screen_text": "Batas Cakupan & Catatan",
              "visual_cue": "Kartu batas cakupan kadar air terlalu kering vs lembap",
              "diagram_type": "caveat_summary",
              "epistemic_label": "ILUSTRASI KONSEPTUAL",
              "cited_claim_ids": [],
              "diagram_data": {
                  "points": [
                      "Kerupuk terlalu lembap atau terlalu kering sulit mekar merata.",
                      "Minyak kurang panas membuat kerupuk bantat dan menyerap minyak.",
                      "Rujukan jurnal ilmiah lengkap tersedia di kolom deskripsi.",
                  ]
              },
          },
      ],
  }


class TestScienceShortsDoctorAndPlanEpisode(unittest.TestCase):
  def test_cli_help_exits_zero_for_root_and_all_subcommands(self):
    subcommands = (
        "doctor",
        "plan-episode",
        "build-captions",
        "render-slides",
        "render-video",
        "build-studio-pack",
    )
    root_res = run_cli(SHORTS_CLI, ["--help"])
    self.assertEqual(root_res.returncode, 0, root_res.stderr)
    self.assertIn("usage:", root_res.stdout)
    self.assertIn("y=74%-85%", root_res.stdout)
    self.assertNotIn("74%%-85%%", root_res.stdout)
    self.assertNotIn("Traceback", root_res.stderr)
    for subcmd in subcommands:
      self.assertIn(subcmd, root_res.stdout)
      sub_res = run_cli(SHORTS_CLI, [subcmd, "--help"])
      self.assertEqual(sub_res.returncode, 0, f"{subcmd} --help failed: {sub_res.stderr}")
      self.assertIn("usage:", sub_res.stdout)
      self.assertNotIn("Traceback", sub_res.stderr)

  def test_doctor_reports_sandbox_status_and_handles_dir_output(self):
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      doc_out = td / "doctor.json"
      res = run_cli(SHORTS_CLI, ["doctor", "--now-iso", "2026-11-29T03:00:00Z", "--output", str(doc_out)])
      self.assertEqual(res.returncode, 0, res.stderr)
      doc = json.loads(doc_out.read_text(encoding="utf-8"))
      self.assertEqual(doc["skill"], "cue-creator-science-shorts")
      self.assertIn("ffmpeg", doc["tools"])
      self.assertIn("ubuntu_install_hints", doc["tools"])

      # Directory as --output exits 1 cleanly without traceback or leftover .tmp
      r_dir = run_cli(SHORTS_CLI, ["doctor", "--output", str(td)])
      self.assertEqual(r_dir.returncode, 1)
      self.assertNotIn("Traceback", r_dir.stderr)
      self.assertEqual(list(td.glob("*.tmp")), [])

  def test_plan_episode_valid_compact_and_adversarial_blocks(self):
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      spec_path = td / "spec.json"
      bp_path = td / "blueprint.json"
      md_path = td / "storyboard.md"

      # 1. Valid compact Kerupuk episode passes cleanly
      spec_path.write_text(json.dumps(make_kerupuk_standalone_spec()), encoding="utf-8")
      res = run_cli(SHORTS_CLI, [
          "plan-episode",
          "--episode-spec", str(spec_path),
          "--wpm", "130",
          "--now-iso", "2026-11-29T03:00:00Z",
          "--output", str(bp_path),
          "--markdown-output", str(md_path),
      ])
      self.assertEqual(res.returncode, 0, f"stderr={res.stderr} stdout={res.stdout}")
      bp = json.loads(bp_path.read_text(encoding="utf-8"))
      self.assertTrue(bp["passed"])
      self.assertEqual(bp["status"], "EPISODE_PLAN_READY")
      self.assertEqual(bp["production_spec"]["format_tier"], "compact")
      self.assertEqual(bp["production_spec"]["fps"], 25)
      self.assertEqual(bp["production_spec"]["safe_zone"]["caption_top_pct"], 74.0)
      self.assertEqual(bp["production_spec"]["safe_zone"]["caption_bottom_pct"], 85.0)
      self.assertIn("Catatan & batas cakupan:", bp["youtube_metadata"]["description"])
      self.assertIn("Referensi:", bp["youtube_metadata"]["description"])
      self.assertIn("#BukuCatatanLM", bp["youtube_metadata"]["description"])
      self.assertIn("@BukuCatatanLM Production Blueprint", md_path.read_text(encoding="utf-8"))

      # 2. Adversarial block: clickbait title, missing sources, null scope_boundary bypass attempt,
      #    misleading epistemic label, out-of-range WPM, explicit empty watermark
      bad_spec = make_kerupuk_standalone_spec()
      bad_spec["title"] = "Ternyata Ini Rahasianya! Nomor 3 Bikin Kaget Wajib Tau"
      bad_spec["sources"] = []
      bad_spec["scope_boundary"] = None
      bad_spec["watermark"] = ""
      bad_spec["sections"][0]["epistemic_label"] = "HASIL UJI LAB ASLI"
      bad_spec["sections"][1]["narration"] = "Jangan skip video auto viral ini karena semua orang salah."
      bad_path = td / "bad_spec.json"
      bad_path.write_text(json.dumps(bad_spec), encoding="utf-8")
      r_bad = run_cli(SHORTS_CLI, [
          "plan-episode", "--episode-spec", str(bad_path), "--wpm", "185", "--output", str(bp_path),
      ])
      self.assertEqual(r_bad.returncode, 2, r_bad.stderr)
      bad_bp = json.loads(bp_path.read_text(encoding="utf-8"))
      self.assertFalse(bad_bp["passed"])
      errs = " ".join(bad_bp["blocking_errors"])
      self.assertIn("CLICKBAIT_TITLE_BLOCKED", errs)
      self.assertIn("CLICKBAIT_NARRATION_BLOCKED", errs)
      self.assertIn("MISSING_SCIENTIFIC_SOURCES", errs)
      self.assertIn("MISSING_SCOPE_BOUNDARY", errs)
      self.assertIn("MISSING_WATERMARK", errs)
      self.assertIn("MISLEADING_EPISTEMIC_LABEL", errs)
      self.assertIn("CADENCE_WPM_OUT_OF_CHANNEL_RANGE", errs)

      # 3. Over-60s duration hard block
      long_spec = make_kerupuk_standalone_spec()
      long_spec["sections"][1]["duration_secs"] = 30.0
      long_spec["sections"][2]["duration_secs"] = 30.0
      long_path = td / "long_spec.json"
      long_path.write_text(json.dumps(long_spec), encoding="utf-8")
      r_long = run_cli(SHORTS_CLI, [
          "plan-episode", "--episode-spec", str(long_path), "--wpm", "130", "--output", str(bp_path),
      ])
      self.assertEqual(r_long.returncode, 2)
      self.assertIn("SHORTS_DURATION_EXCEEDS_60S", " ".join(json.loads(bp_path.read_text(encoding="utf-8"))["blocking_errors"]))

      # 4. Schema type errors exit 1 cleanly without tracebacks
      for bad_patch in (
          {"visual_mode": 123},
          {"include_cover_card": "false"},
          {"sections": [{"id": "S1", "role": "hook", "narration": None}]},
      ):
        mal = make_kerupuk_standalone_spec()
        mal.update(bad_patch)
        mp = td / "mal.json"
        mp.write_text(json.dumps(mal), encoding="utf-8")
        r_m = run_cli(SHORTS_CLI, ["plan-episode", "--episode-spec", str(mp), "--output", str(bp_path)])
        self.assertEqual(r_m.returncode, 1, f"Expected exit 1 for {bad_patch}, got {r_m.returncode}")
        self.assertNotIn("Traceback", r_m.stderr)

      # 5. Same-path overwrite rejected
      r_same = run_cli(SHORTS_CLI, ["plan-episode", "--episode-spec", str(spec_path), "--output", str(spec_path)])
      self.assertEqual(r_same.returncode, 1)


class TestScienceShortsCaptionsSlidesAndVideo(unittest.TestCase):
  def test_build_captions_passes_proq_validate_srt_and_safe_zone_ass(self):
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      spec = make_kerupuk_standalone_spec(visual_mode="cream_cards", accent_theme="olive")
      # Inject ultra-long scientific compound word + ASS special braces to test wrapping & escaping
      spec["sections"][1]["narration"] = (
          "Reaksi termodinamika-mikrostruktural {khusus} memicu gelatinisasi pati saat minyak panas "
          "menyentuh air terperangkap sehingga terbentuk rongga renyah dalam sekejap."
      )
      spec_path = td / "spec.json"
      spec_path.write_text(json.dumps(spec), encoding="utf-8")
      bp_path = td / "bp.json"
      self.assertEqual(run_cli(SHORTS_CLI, ["plan-episode", "--episode-spec", str(spec_path), "--output", str(bp_path)]).returncode, 0)

      srt_path = td / "ep.srt"
      ass_path = td / "ep.ass"
      cap_rep = td / "cap_rep.json"
      r_cap = run_cli(SHORTS_CLI, [
          "build-captions",
          "--blueprint", str(bp_path),
          "--max-line-chars", "28",
          "--max-lines", "2",
          "--max-cps", "22",
          "--output", str(srt_path),
          "--ass-output", str(ass_path),
          "--report-output", str(cap_rep),
      ])
      self.assertEqual(r_cap.returncode, 0, r_cap.stderr)
      crep = json.loads(cap_rep.read_text(encoding="utf-8"))
      self.assertTrue(crep["passed"])
      self.assertLessEqual(crep["observed"]["max_line_chars"], 28)
      self.assertLessEqual(crep["observed"]["max_cps"], 22.0)

      # Feed generated .srt DIRECTLY into ProQ (production_qa.py validate-srt) with strict vertical caps!
      srt_qa = td / "srt_qa.json"
      r_proq = run_cli(PROD_CLI, [
          "validate-srt",
          "--srt-file", str(srt_path),
          "--max-line-chars", "28",
          "--max-lines", "2",
          "--max-cps", "22",
          "--output", str(srt_qa),
      ])
      self.assertEqual(r_proq.returncode, 0, f"ProQ validate-srt failed: {srt_qa.read_text(encoding='utf-8')}")
      self.assertTrue(json.loads(srt_qa.read_text(encoding="utf-8"))["passed"])

      # Verify .ass safe-zone lock (y=74%-85% -> PlayResY=1920, MarginV=316, MarginR=140, escaped braces)
      ass_txt = ass_path.read_text(encoding="utf-8")
      self.assertIn("PlayResX: 1080", ass_txt)
      self.assertIn("PlayResY: 1920", ass_txt)
      self.assertIn(",72,140,316,1", ass_txt)
      self.assertIn(r"\{khusus\}", ass_txt)

      # Impossible CPS (4s audio for 60+ words) blocks cleanly (exit 2) without writing broken SRT
      impossible_srt = td / "impossible.srt"
      r_imp = run_cli(SHORTS_CLI, [
          "build-captions", "--blueprint", str(bp_path),
          "--audio-duration-secs", "4.0",
          "--max-line-chars", "28", "--max-lines", "2", "--max-cps", "22",
          "--output", str(impossible_srt), "--report-output", str(cap_rep),
      ])
      self.assertEqual(r_imp.returncode, 2)
      self.assertFalse(impossible_srt.exists())
      self.assertIn("CPS_EXCEEDED", " ".join(json.loads(cap_rep.read_text(encoding="utf-8"))["blocking_errors"]))

      # Overlapping --timings-file rejected cleanly (exit 1)
      bad_timings = td / "bad_timings.json"
      bad_timings.write_text(json.dumps([
          {"start_sec": 0.0, "end_sec": 4.0, "text": "Segmen pertama."},
          {"start_sec": 2.5, "end_sec": 6.0, "text": "Segmen tumpang tindih."},
      ]), encoding="utf-8")
      r_ov = run_cli(SHORTS_CLI, [
          "build-captions", "--blueprint", str(bp_path),
          "--timings-file", str(bad_timings), "--output", str(impossible_srt),
      ])
      self.assertEqual(r_ov.returncode, 1)
      self.assertNotIn("Traceback", r_ov.stderr)

      # Tampering blueprint after plan-episode blocks build-captions (exit 2)
      bp_doc = json.loads(bp_path.read_text(encoding="utf-8"))
      bp_doc["title"] = "Tampered Title"
      bp_path.write_text(json.dumps(bp_doc), encoding="utf-8")
      r_tamp = run_cli(SHORTS_CLI, ["build-captions", "--blueprint", str(bp_path), "--output", str(impossible_srt)])
      self.assertEqual(r_tamp.returncode, 2)
      self.assertIn("BLUEPRINT_DIGEST_MISMATCH", r_tamp.stderr)

  def test_render_slides_all_3_visual_modes_6_diagrams_xml_safety_and_hybrid_transparency(self):
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      clip_file = td / "macro_santan.mp4"
      clip_file.write_bytes(b"FAKE_VERTICAL_MACRO_CLIP")

      # Build a 6-section episode exercising ALL 6 diagram types + XML special chars (<>&"')
      spec = make_kerupuk_standalone_spec(visual_mode="hybrid_overlay")
      spec["episode_id"] = "santan_emulsi_01"
      spec["title"] = "Kenapa Santan Pecah & Menggumpal Saat Dipanaskan <100 C?"
      spec["sections"] = [
          {
              "id": "S1", "role": "hook", "slide_kind": "footage_overlay",
              "background_media": str(clip_file),
              "epistemic_label": "Ilustrasi: Santan Mendidih",
              "headline": "Santan Pecah di Suhu >80 C & Aduk Lambat",
              "narration": "Kenapa santan yang awalnya kental dan putih mulus bisa pecah saat dimasak terlalu panas?",
              "diagram_type": "metric_callout",
              "diagram_data": {"callout_text": "Santan Pecah >80 C & Tanpa Aduk"},
          },
          {
              "id": "S2", "role": "setup", "slide_kind": "vector_cutaway",
              "epistemic_label": "Skema: Emulsi Lemak-Air",
              "headline": "Struktur Lapisan Emulsi",
              "narration": "Santan adalah emulsi tetesan minyak yang dibungkus protein alami kelapa di dalam air.",
              "diagram_type": "layers_cutaway",
              "diagram_data": {"layers": [
                  {"label": "Air Medium", "detail": "Fase cair utama"},
                  {"label": "Selaput Protein", "detail": "Penstabil & pengemulsi"},
                  {"label": "Inti Lemak", "detail": "Trigliserida kelapa"},
              ]},
          },
          {
              "id": "S3", "role": "body", "slide_kind": "vector_cutaway",
              "epistemic_label": "SKEMATIS \u2022 TIDAK BERSKALA",
              "headline": "Denaturasi Protein & Koalesensi",
              "narration": "Ketika suhu melewati batas stabilitas, protein menggumpal sehingga tetesan lemak menyatu.",
              "diagram_type": "molecular_grid",
              "diagram_data": {"chamber_title": "DENATURASI & KOALESENSI"},
          },
          {
              "id": "S4", "role": "pattern_interrupt", "slide_kind": "vector_cutaway",
              "epistemic_label": "ILUSTRASI SKEMA",
              "headline": "Api Kecil vs Api Besar",
              "narration": "Mengaduk perlahan di api kecil menjaga distribusi panas tetap rata dan mencegah pemisahan cepat.",
              "diagram_type": "comparison_split",
              "diagram_data": {
                  "left_title": "Api Besar & Diam", "left_metric": "PECAH",
                  "left_points": ["Panas lokal >90 C", "Protein cepat koagulasi"],
                  "right_title": "Api Kecil & Aduk", "right_metric": "STABIL",
                  "right_points": ["Panas merata", "Emulsi lebih terjaga"],
              },
          },
          {
              "id": "S5", "role": "proof", "slide_kind": "vector_cutaway",
              "epistemic_label": "ILUSTRASI SKEMA",
              "headline": "Urutan Pemisahan Fase",
              "narration": "Akibatnya minyak terpisah ke permukaan sementara gumpalan protein turun ke bawah.",
              "diagram_type": "process_flow",
              "diagram_data": {"steps": [
                  {"label": "Pemanasan Berlebih", "detail": "Ikatan protein terbuka", "badge": ">80 C"},
                  {"label": "Koalesensi Lemak", "detail": "Minyak & air terpisah", "badge": "PECAH"},
              ]},
          },
          {
              "id": "S6", "role": "cta", "slide_kind": "vector_cutaway",
              "epistemic_label": "ILUSTRASI KONSEPTUAL",
              "headline": "Batas Cakupan & Referensi",
              "narration": "Kestabilan santan kemasan dengan penstabil berbeda dari santan peras segar. Cek referensi di deskripsi dan tulis pertanyaanmu di komentar.",
              "diagram_type": "caveat_summary",
              "diagram_data": {"points": ["Santan UHT mengandung stabilizer tambahan.", "Cek jurnal di deskripsi."]},
          },
      ]

      for mode, theme in (("hybrid_overlay", "teal"), ("dark_blueprint", "teal"), ("cream_cards", "olive")):
        mode_spec = dict(spec)
        mode_spec["visual_mode"] = mode
        mode_spec["accent_theme"] = theme
        sp = td / f"spec_{mode}.json"
        bp = td / f"bp_{mode}.json"
        sp.write_text(json.dumps(mode_spec), encoding="utf-8")
        r_p = run_cli(SHORTS_CLI, ["plan-episode", "--episode-spec", str(sp), "--wpm", "130", "--output", str(bp)])
        self.assertEqual(r_p.returncode, 0, f"plan-episode failed for {mode}: {bp.read_text(encoding='utf-8')}")

        sdir = td / f"slides_{mode}"
        s_man = td / f"slides_manifest_{mode}.json"
        r_s = run_cli(SHORTS_CLI, [
            "render-slides", "--blueprint", str(bp), "--output-dir", str(sdir),
            "--embed-captions", "--rasterize", "--dry-run", "--output", str(s_man),
        ])
        self.assertEqual(r_s.returncode, 0, r_s.stderr)
        man = json.loads(s_man.read_text(encoding="utf-8"))
        self.assertTrue(man["passed"])
        self.assertEqual(man["slide_count"], 6)
        self.assertTrue(len(man["raster_commands"]) == 8)  # 6 slides + cover + outro

        # Every SVG must parse strictly as valid XML, have 1080x1920 viewBox, and carry //BukuCatatanLM
        for sl in man["slides"]:
          svg_txt = Path(sl["svg_path"]).read_text(encoding="utf-8")
          root = ET.fromstring(svg_txt)
          self.assertEqual(root.attrib.get("width"), "1080")
          self.assertEqual(root.attrib.get("height"), "1920")
          self.assertIn("//BukuCatatanLM", svg_txt)
          if mode == "hybrid_overlay" and sl["slide_kind"] == "footage_overlay":
            # Transparent canvas: MUST NOT have an opaque full-bleed background rect!
            self.assertNotIn('<rect width="1080" height="1920"', svg_txt)
            self.assertIn("Ilustrasi: Santan Mendidih", svg_txt)
        for card_key in ("cover", "outro"):
          c_txt = Path(man[card_key]["svg_path"]).read_text(encoding="utf-8")
          ET.fromstring(c_txt)
          self.assertIn("//BukuCatatanLM", c_txt)

  def test_render_video_dry_run_modes_and_tamper_guards(self):
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      clip_file = td / "macro.mp4"
      clip_file.write_bytes(b"MACRO_CLIP")
      aud_file = td / "narrator_id.wav"
      aud_file.write_bytes(b"RIFF_FAKE_WAV")
      amb_file = td / "ambient.mp3"
      amb_file.write_bytes(b"ID3_FAKE_MP3")

      spec = make_kerupuk_standalone_spec(visual_mode="hybrid_overlay")
      spec["sections"][0]["slide_kind"] = "footage_overlay"
      spec["sections"][0]["background_media"] = str(clip_file)
      spec_path = td / "spec.json"
      spec_path.write_text(json.dumps(spec), encoding="utf-8")
      bp_path = td / "bp.json"
      self.assertEqual(run_cli(SHORTS_CLI, ["plan-episode", "--episode-spec", str(spec_path), "--output", str(bp_path)]).returncode, 0)

      srt_path = td / "ep.srt"
      ass_path = td / "ep.ass"
      self.assertEqual(run_cli(SHORTS_CLI, ["build-captions", "--blueprint", str(bp_path), "--output", str(srt_path), "--ass-output", str(ass_path)]).returncode, 0)

      sdir = td / "slides"
      s_man = td / "slides_manifest.json"
      self.assertEqual(run_cli(SHORTS_CLI, ["render-slides", "--blueprint", str(bp_path), "--output-dir", str(sdir), "--rasterize", "--dry-run", "--output", str(s_man)]).returncode, 0)

      vid_out = td / "kerupuk_short.mp4"
      rep_out = td / "render_report.json"

      # 1. Dry-run with edge-tts + ambient bed + hybrid_overlay
      r_tts = run_cli(SHORTS_CLI, [
          "render-video",
          "--blueprint", str(bp_path),
          "--slides-manifest", str(s_man),
          "--captions-file", str(ass_path),
          "--tts-engine", "edge-tts",
          "--tts-voice", "id-ID-ArdiNeural",
          "--tts-rate=-6%",
          "--ambient-file", str(amb_file),
          "--target-lufs", "-16.0",
          "--fps", "25",
          "--dry-run",
          "--video-output", str(vid_out),
          "--output", str(rep_out),
      ])
      self.assertEqual(r_tts.returncode, 0, r_tts.stderr)
      rep = json.loads(rep_out.read_text(encoding="utf-8"))
      self.assertEqual(rep["status"], "RENDER_DRY_RUN_READY")
      self.assertEqual(rep["audio_mode"], "edge-tts")
      self.assertEqual(len(rep["commands_plan"]), 2)
      tts_cmd = rep["commands_plan"][0]["cmd"]
      self.assertIn("--rate=-6%", tts_cmd)
      self.assertIn("id-ID-ArdiNeural", tts_cmd)
      ff_cmd_str = " ".join(rep["commands_plan"][1]["cmd"])
      self.assertIn("overlay=0:0", ff_cmd_str)
      self.assertIn("loudnorm=I=-16.0:TP=-1.5:LRA=11", ff_cmd_str)
      self.assertIn("yuv420p", ff_cmd_str)
      self.assertIn("-r 25", ff_cmd_str)
      self.assertIn("amix=inputs=2", ff_cmd_str)
      self.assertIn("ass=", ff_cmd_str)

      # 2. Dry-run with user --audio-file
      r_aud = run_cli(SHORTS_CLI, [
          "render-video", "--blueprint", str(bp_path), "--slides-manifest", str(s_man),
          "--audio-file", str(aud_file), "--dry-run", "--video-output", str(vid_out), "--output", str(rep_out),
      ])
      self.assertEqual(r_aud.returncode, 0, r_aud.stderr)
      self.assertEqual(json.loads(rep_out.read_text(encoding="utf-8"))["audio_mode"], "external_audio")

      # 3. Dry-run with --silent-preview
      r_sil = run_cli(SHORTS_CLI, [
          "render-video", "--blueprint", str(bp_path), "--slides-manifest", str(s_man),
          "--silent-preview", "--dry-run", "--video-output", str(vid_out), "--output", str(rep_out),
      ])
      self.assertEqual(r_sil.returncode, 0, r_sil.stderr)
      self.assertEqual(json.loads(rep_out.read_text(encoding="utf-8"))["audio_mode"], "silent_preview")

      # 4. Slides manifest digest mismatch blocks render-video (exit 2)
      sm_doc = json.loads(s_man.read_text(encoding="utf-8"))
      sm_doc["blueprint_digest"] = "0" * 64
      s_man.write_text(json.dumps(sm_doc), encoding="utf-8")
      r_mis = run_cli(SHORTS_CLI, [
          "render-video", "--blueprint", str(bp_path), "--slides-manifest", str(s_man),
          "--silent-preview", "--dry-run", "--video-output", str(vid_out), "--output", str(rep_out),
      ])
      self.assertEqual(r_mis.returncode, 2)
      self.assertIn("SLIDES_BLUEPRINT_MISMATCH", " ".join(json.loads(rep_out.read_text(encoding="utf-8"))["errors"]))

  def test_missing_binaries_hop2_tamper_nan_resilience_and_timings_happy_path(self):
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      empty_path_env = dict(os.environ)
      empty_path_env["PATH"] = ""

      # 1. doctor --require-render-tools exits 2 cleanly when ffmpeg/rasterizer absent from PATH
      doc_out = td / "doc_missing.json"
      r_doc = run_cli(SHORTS_CLI, ["doctor", "--require-render-tools", "--output", str(doc_out)], env=empty_path_env)
      self.assertEqual(r_doc.returncode, 2)
      doc = json.loads(doc_out.read_text(encoding="utf-8"))
      self.assertEqual(doc["status"], "SANDBOX_MISSING_RENDER_TOOLS")
      self.assertIn("ffmpeg", doc["missing_required_tools"])

      # 2. NaN bar_pct & cover_intro_secs=0.8 work cleanly without crashing SVG or caption offsets
      spec = make_kerupuk_standalone_spec()
      spec["cover_intro_secs"] = 0.8
      spec["sections"][0]["diagram_data"]["bar_pct"] = float("nan")
      spec_path = td / "nan_spec.json"
      spec_path.write_text(json.dumps(spec), encoding="utf-8")
      bp_path = td / "bp_nan.json"
      self.assertEqual(run_cli(SHORTS_CLI, ["plan-episode", "--episode-spec", str(spec_path), "--output", str(bp_path)]).returncode, 0)

      # Verify captions start after 0.8s cover intro
      srt_p = td / "offset.srt"
      self.assertEqual(run_cli(SHORTS_CLI, ["build-captions", "--blueprint", str(bp_path), "--output", str(srt_p)]).returncode, 0)
      self.assertIn("00:00:00,800 -->", srt_p.read_text(encoding="utf-8"))

      # Verify explicit valid --timings-file happy path passes ProQ validate-srt
      timings = td / "timings.json"
      timings.write_text(json.dumps([
          {"start_sec": 0.0, "end_sec": 3.5, "text": "Kenapa kerupuk bisa mekar di minyak panas?"},
          {"start_sec": 3.5, "end_sec": 8.0, "text": "Air terperangkap berubah menjadi uap dalam matriks pati."},
      ]), encoding="utf-8")
      t_srt = td / "timed.srt"
      t_qa = td / "timed_qa.json"
      self.assertEqual(run_cli(SHORTS_CLI, ["build-captions", "--blueprint", str(bp_path), "--timings-file", str(timings), "--output", str(t_srt)]).returncode, 0)
      self.assertEqual(run_cli(PROD_CLI, ["validate-srt", "--srt-file", str(t_srt), "--max-line-chars", "28", "--max-lines", "2", "--max-cps", "22", "--output", str(t_qa)]).returncode, 0)

      # Render slides without rasterizer in PATH blocks cleanly (exit 2) on --rasterize (non-dry-run)
      sdir = td / "slides_nan"
      sman = td / "sman_nan.json"
      r_rast = run_cli(SHORTS_CLI, ["render-slides", "--blueprint", str(bp_path), "--output-dir", str(sdir), "--rasterize", "--output", str(sman)], env=empty_path_env)
      self.assertEqual(r_rast.returncode, 2)
      self.assertEqual(json.loads(sman.read_text(encoding="utf-8"))["status"], "SLIDES_RASTERIZE_BLOCKED")
      # And generated SVGs still parsed valid XML despite NaN bar_pct!
      ET.fromstring((sdir / "slide_01_s1.svg").read_text(encoding="utf-8"))

      # Verify render-video dry-run includes cover adelay=:all=1 & stereo normalization, and non-dry-run blocks cleanly without ffmpeg
      sman_dry = td / "sman_dry.json"
      self.assertEqual(run_cli(SHORTS_CLI, ["render-slides", "--blueprint", str(bp_path), "--output-dir", str(sdir), "--rasterize", "--dry-run", "--output", str(sman_dry)]).returncode, 0)
      aud_f = td / "v.wav"
      aud_f.write_bytes(b"WAVDATA")
      vid_p = td / "v.mp4"
      rep_p = td / "rep.json"
      r_vdry = run_cli(SHORTS_CLI, [
          "render-video", "--blueprint", str(bp_path), "--slides-manifest", str(sman_dry),
          "--audio-file", str(aud_f), "--dry-run", "--video-output", str(vid_p), "--output", str(rep_p),
      ])
      self.assertEqual(r_vdry.returncode, 0, r_vdry.stderr)
      ff_joined = " ".join(json.loads(rep_p.read_text(encoding="utf-8"))["commands_plan"][0]["cmd"])
      self.assertIn("aformat=channel_layouts=stereo,adelay=800:all=1", ff_joined)

      r_vreal = run_cli(SHORTS_CLI, [
          "render-video", "--blueprint", str(bp_path), "--slides-manifest", str(sman_dry),
          "--audio-file", str(aud_f), "--video-output", str(vid_p), "--output", str(rep_p),
      ], env=empty_path_env)
      self.assertEqual(r_vreal.returncode, 2)
      self.assertIn("MISSING_FFMPEG", " ".join(json.loads(rep_p.read_text(encoding="utf-8"))["errors"]))

      # 3. Hop 2 tampered script_audit + community-tier research brief both hard-block plan-episode (exit 2)
      scr = td / "scr.json"
      scr.write_text(json.dumps({"script_id": "s1", "title": "Kenapa Es Batu Keruh?", "sections": make_kerupuk_standalone_spec()["sections"]}), encoding="utf-8")
      aud_tampered = td / "aud_tamp.json"
      aud_tampered.write_text(json.dumps({"passed": True, "script_id": "s1", "script_digest": "f" * 64}), encoding="utf-8")
      bad_brief = td / "bad_brief.json"
      bad_brief.write_text(json.dumps({
          "status": "READY_FOR_SCRIPTING",
          "verified_claims": [{"claim_id": "C1", "claim": "Forum rumor", "quote_or_stat": "katanya", "source_url": "https://reddit.com/r/x", "source_tier": "community"}],
      }), encoding="utf-8")
      bp_tamp = td / "bp_tamp.json"
      r_t = run_cli(SHORTS_CLI, [
          "plan-episode", "--script-file", str(scr), "--audit-file", str(aud_tampered),
          "--research-brief", str(bad_brief), "--episode-spec", str(spec_path), "--output", str(bp_tamp),
      ])
      self.assertEqual(r_t.returncode, 2)
      t_errs = " ".join(json.loads(bp_tamp.read_text(encoding="utf-8"))["blocking_errors"])
      self.assertIn("SCRIPT_MODIFIED_SINCE_AUDIT", t_errs)
      self.assertIn("NON_SCIENTIFIC_SOURCE_TIER", t_errs)

  def test_review_hardening_ffmpeg_escaping_ass_newlines_sync_and_atomicity(self):
    """Regression suite covering FFmpeg 2-level escaping, cover desync guard, ASS \\N escaping,
    strict schema typing, 5000-char description cap, signed tts-rate, subtitle-sync-file, and atomicity.
    """
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)

      # 1. include_cover_card=False must clamp cover_intro_secs to 0.0 (no A/V desync)
      spec = make_kerupuk_standalone_spec()
      spec["include_cover_card"] = False
      spec["cover_intro_secs"] = 1.5
      spec["sections"][0]["narration"] = (
          r"Kenapa kerupuk mentah bisa mekar 3x \N saat masuk minyak panas di dapur?"
      )
      sp1 = td / "spec_nocover.json"
      bp1 = td / "bp_nocover.json"
      sp1.write_text(json.dumps(spec), encoding="utf-8")
      self.assertEqual(run_cli(SHORTS_CLI, ["plan-episode", "--episode-spec", str(sp1), "--output", str(bp1)]).returncode, 0)
      bp1_doc = json.loads(bp1.read_text(encoding="utf-8"))
      self.assertEqual(bp1_doc["timing"]["cover_intro_secs"], 0.0)
      self.assertEqual(bp1_doc["slides"][0]["start_sec"], 0.0)

      # 2. Literal \N in narration must be neutralized with ZWSP so libass never breaks lines
      tricky_dir = td / "dir, with; space's [test]"
      tricky_dir.mkdir()
      srt_tricky = tricky_dir / "ep,1.srt"
      ass_tricky = tricky_dir / "ep,1;test.ass"
      self.assertEqual(
          run_cli(
              SHORTS_CLI,
              [
                  "build-captions", "--blueprint", str(bp1),
                  "--subtitle-font", "DejaVu Sans",
                  "--output", str(srt_tricky), "--ass-output", str(ass_tricky),
              ],
          ).returncode,
          0,
      )
      ass_content = ass_tricky.read_text(encoding="utf-8")
      self.assertIn("Style: BukuSafe,DejaVu Sans,", ass_content)
      self.assertIn("\\\u200bN", ass_content)
      self.assertNotIn("\\\\N", ass_content)

      # 3. FFmpeg 2-level path escaping handles colons, commas, semicolons, quotes, brackets & TV range
      sdir = td / "slides"
      sman = td / "sman.json"
      self.assertEqual(
          run_cli(SHORTS_CLI, ["render-slides", "--blueprint", str(bp1), "--output-dir", str(sdir), "--rasterize", "--dry-run", "--output", str(sman)]).returncode,
          0,
      )
      rep_ff = td / "rep_ff.json"
      r_ff = run_cli(
          SHORTS_CLI,
          [
              "render-video", "--blueprint", str(bp1), "--slides-manifest", str(sman),
              "--captions-file", str(ass_tricky), "--silent-preview", "--dry-run",
              "--video-output", str(td / "out.mp4"), "--output", str(rep_ff),
          ],
      )
      self.assertEqual(r_ff.returncode, 0, r_ff.stderr)
      ff_cmd = json.loads(rep_ff.read_text(encoding="utf-8"))["commands_plan"][0]["cmd"]
      fc_str = ff_cmd[ff_cmd.index("-filter_complex") + 1]
      self.assertIn("ass=filename=", fc_str)
      self.assertIn(r"\,", fc_str)
      self.assertIn(r"\;", fc_str)
      self.assertIn(r"\[test\]", fc_str)
      self.assertIn("setpts=PTS-STARTPTS", fc_str)
      self.assertIn("out_range=tv", fc_str)
      self.assertIn("-color_range", ff_cmd)

      # 4. Unsigned --tts-rate=0% and --video-output pointing to a directory exit 1 cleanly
      r_rate = run_cli(
          SHORTS_CLI,
          [
              "render-video", "--blueprint", str(bp1), "--slides-manifest", str(sman),
              "--tts-engine", "edge-tts", "--tts-rate=0%", "--dry-run",
              "--video-output", str(td / "out.mp4"), "--output", str(rep_ff),
          ],
      )
      self.assertEqual(r_rate.returncode, 1)
      self.assertNotIn("Traceback", r_rate.stderr)

      r_vdir = run_cli(
          SHORTS_CLI,
          [
              "render-video", "--blueprint", str(bp1), "--slides-manifest", str(sman),
              "--silent-preview", "--dry-run", "--video-output", str(td), "--output", str(rep_ff),
          ],
      )
      self.assertEqual(r_vdir.returncode, 1)
      self.assertNotIn("Traceback", r_vdir.stderr)

      # 5. Non-string slide/spec fields & unsigned spec tts_rate exit 1; >5000 char description blocks (exit 2)
      for bad_patch in (
          {"mechanism_summary": ["bad"]},
          {"tts_rate": "0%"},
          {"cover_title": 42},
      ):
        ms = make_kerupuk_standalone_spec()
        ms.update(bad_patch)
        mp = td / "bad_type.json"
        mp.write_text(json.dumps(ms), encoding="utf-8")
        r_bt = run_cli(SHORTS_CLI, ["plan-episode", "--episode-spec", str(mp), "--output", str(td / "bp_bt.json")])
        self.assertEqual(r_bt.returncode, 1, f"Expected exit 1 for {bad_patch}, got {r_bt.returncode}")
        self.assertNotIn("Traceback", r_bt.stderr)

      s_long_desc = make_kerupuk_standalone_spec()
      s_long_desc["mechanism_summary"] = "Mekanisme fisika pangan. " * 220
      p_ld = td / "long_desc.json"
      bp_ld = td / "bp_ld.json"
      p_ld.write_text(json.dumps(s_long_desc), encoding="utf-8")
      r_ld = run_cli(SHORTS_CLI, ["plan-episode", "--episode-spec", str(p_ld), "--output", str(bp_ld)])
      self.assertEqual(r_ld.returncode, 2)
      self.assertIn("DESCRIPTION_EXCEEDS_YOUTUBE_CAP", " ".join(json.loads(bp_ld.read_text(encoding="utf-8"))["blocking_errors"]))

      # 6. build-captions --subtitle-sync-file ingests edge-tts SRT (with 50ms overlap) & WebVTT, passing ProQ
      edge_srt = td / "edge_out.srt"
      edge_srt.write_text(
          "1\n00:00:00,100 --> 00:00:05,540\nKenapa kerupuk mentah bisa mekar tiga kali lipat di minyak panas?\n\n"
          "2\n00:00:05,490 --> 00:00:10,200\nAir terperangkap berubah menjadi uap bertekanan tinggi di dalam pati.\n",
          encoding="utf-8",
      )
      synced_srt = td / "synced_edge.srt"
      synced_qa = td / "synced_qa.json"
      r_sy = run_cli(
          SHORTS_CLI,
          [
              "build-captions", "--blueprint", str(bp1), "--subtitle-sync-file", str(edge_srt),
              "--max-line-chars", "28", "--max-lines", "2", "--max-cps", "22", "--output", str(synced_srt),
          ],
      )
      self.assertEqual(r_sy.returncode, 0, r_sy.stderr)
      self.assertEqual(
          run_cli(
              PROD_CLI,
              [
                  "validate-srt", "--srt-file", str(synced_srt),
                  "--max-line-chars", "28", "--max-lines", "2", "--max-cps", "22", "--output", str(synced_qa),
              ],
          ).returncode,
          0,
      )

      vtt_file = td / "whisper.vtt"
      vtt_file.write_text(
          "WEBVTT\n\n00:00.200 --> 00:04.500\n<c>Panas tinggi</c> memicu uap air mengembang cepat.\n",
          encoding="utf-8",
      )
      vtt_srt = td / "synced_vtt.srt"
      self.assertEqual(
          run_cli(SHORTS_CLI, ["build-captions", "--blueprint", str(bp1), "--subtitle-sync-file", str(vtt_file), "--output", str(vtt_srt)]).returncode,
          0,
      )

      # Severe overlap (>250ms) in --subtitle-sync-file rejected cleanly (exit 1)
      bad_sync = td / "bad_sync.srt"
      bad_sync.write_text(
          "1\n00:00:00,000 --> 00:00:05,000\nBaris satu.\n\n2\n00:00:03,000 --> 00:00:07,000\nBaris dua tumpang tindih.\n",
          encoding="utf-8",
      )
      r_bs = run_cli(SHORTS_CLI, ["build-captions", "--blueprint", str(bp1), "--subtitle-sync-file", str(bad_sync), "--output", str(td / "no.srt")])
      self.assertEqual(r_bs.returncode, 1)

      # 7. build-studio-pack atomicity: --schedule-output without --publish-at exits 1 WITHOUT writing pack_out
      mp4_f = td / "ok.mp4"
      mp4_f.write_bytes(b"MP4BYTES")
      partial_pack = td / "must_not_exist.json"
      r_pk_err = run_cli(
          SHORTS_CLI,
          [
              "build-studio-pack", "--blueprint", str(bp1), "--video-file", str(mp4_f),
              "--srt-file", str(synced_srt), "--output", str(partial_pack),
              "--schedule-output", str(td / "sched_missing.json"),
          ],
      )
      self.assertEqual(r_pk_err.returncode, 1)
      self.assertFalse(partial_pack.exists())

  def test_review_round2_hardening_manifest_schema_atomicity_sponsored_cap_and_svg_sanitization(self):
    """Regression suite covering malformed slides_manifest validation, multi-file output atomicity,
    sponsored 5000-char YouTube cap, tts_voice/rate validation, whitespace overrides, ASS BGR color,
    Chromium --no-sandbox, and null diagram_data sanitization.
    """
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      spec = make_kerupuk_standalone_spec("dark_blueprint", "teal")
      sp = td / "spec.json"
      sp.write_text(json.dumps(spec), encoding="utf-8")
      bp = td / "bp.json"
      self.assertEqual(run_cli(SHORTS_CLI, ["plan-episode", "--episode-spec", str(sp), "--output", str(bp)]).returncode, 0)

      srt = td / "ok.srt"
      ass = td / "ok.ass"
      self.assertEqual(
          run_cli(SHORTS_CLI, ["build-captions", "--blueprint", str(bp), "--output", str(srt), "--ass-output", str(ass)]).returncode,
          0,
      )
      # ASS dark_blueprint BackColour uses BGR byte order (&H70231608 for #081623, not &H70081623)
      ass_txt = ass.read_text(encoding="utf-8")
      self.assertIn("&H70231608", ass_txt)
      self.assertNotIn("&H70081623", ass_txt)

      sdir = td / "slides"
      sman = td / "sman.json"
      self.assertEqual(
          run_cli(
              SHORTS_CLI,
              ["render-slides", "--blueprint", str(bp), "--output-dir", str(sdir), "--rasterize", "--rasterizer", "chromium", "--dry-run", "--output", str(sman)],
          ).returncode,
          0,
      )
      sman_doc = json.loads(sman.read_text(encoding="utf-8"))
      self.assertIn("--no-sandbox", sman_doc["raster_commands"][0])

      # 1. Malformed slides_manifest entries exit 1 cleanly without tracebacks or corrupt FFmpeg commands
      for name, patch in (
          ("empty_slides", {"slides": [], "cover": None, "outro": None}),
          ("non_dict_slide", {"slides": [123]}),
          ("missing_dur", {"slides": [{"section_id": "S1", "svg_path": "x.svg"}]}),
          ("nan_dur", {"slides": [{"section_id": "S1", "svg_path": "x.svg", "duration_secs": float("nan")}]}),
          ("neg_dur", {"slides": [{"section_id": "S1", "svg_path": "x.svg", "duration_secs": -5.0}]}),
          ("null_cover_dur", {"cover": {"intro_secs": None, "svg_path": "c.svg"}}),
          ("null_outro_dur", {"outro": {"duration_secs": None, "svg_path": "o.svg"}}),
      ):
        bad_sm = dict(sman_doc)
        bad_sm.update(patch)
        bad_sm_path = td / f"sm_{name}.json"
        bad_sm_path.write_text(json.dumps(bad_sm), encoding="utf-8")
        r_bad = run_cli(
            SHORTS_CLI,
            [
                "render-video", "--blueprint", str(bp), "--slides-manifest", str(bad_sm_path),
                "--silent-preview", "--dry-run", "--video-output", str(td / "v.mp4"),
                "--output", str(td / f"rep_{name}.json"),
            ],
        )
        self.assertEqual(r_bad.returncode, 1, f"{name} should exit 1, got {r_bad.returncode}")
        self.assertNotIn("Traceback", r_bad.stderr, f"{name} raised traceback: {r_bad.stderr}")

      # 2. Multi-file output atomicity: directory as secondary output leaves NO primary file behind
      existing_dir = td / "outdir"
      existing_dir.mkdir()
      mp4 = td / "ok.mp4"
      mp4.write_bytes(b"MP4")

      bp_atom = td / "bp_atom.json"
      r_p_dir = run_cli(SHORTS_CLI, ["plan-episode", "--episode-spec", str(sp), "--output", str(bp_atom), "--markdown-output", str(existing_dir)])
      self.assertEqual(r_p_dir.returncode, 1)
      self.assertFalse(bp_atom.exists())

      srt_atom = td / "srt_atom.srt"
      r_c_dir = run_cli(SHORTS_CLI, ["build-captions", "--blueprint", str(bp), "--output", str(srt_atom), "--ass-output", str(existing_dir)])
      self.assertEqual(r_c_dir.returncode, 1)
      self.assertFalse(srt_atom.exists())

      pack_atom = td / "pack_atom.json"
      r_k_dir = run_cli(
          SHORTS_CLI,
          ["build-studio-pack", "--blueprint", str(bp), "--video-file", str(mp4), "--srt-file", str(srt), "--output", str(pack_atom), "--youtube-meta-output", str(existing_dir)],
      )
      self.assertEqual(r_k_dir.returncode, 1)
      self.assertFalse(pack_atom.exists())

      # 3. Sponsored description > 5000 chars blocks in build-studio-pack (exit 2) without writing pack
      sp_near = make_kerupuk_standalone_spec()
      sp_near["mechanism_summary"] = "M" * 4200
      sp_near_p = td / "sp_near.json"
      sp_near_p.write_text(json.dumps(sp_near), encoding="utf-8")
      bp_near = td / "bp_near.json"
      self.assertEqual(run_cli(SHORTS_CLI, ["plan-episode", "--episode-spec", str(sp_near_p), "--output", str(bp_near)]).returncode, 0)
      cur_len = len(json.loads(bp_near.read_text(encoding="utf-8"))["youtube_metadata"]["description"])
      sp_near["mechanism_summary"] = "M" * (4200 + (4990 - cur_len))
      sp_near_p.write_text(json.dumps(sp_near), encoding="utf-8")
      self.assertEqual(run_cli(SHORTS_CLI, ["plan-episode", "--episode-spec", str(sp_near_p), "--output", str(bp_near)]).returncode, 0)

      pack_over = td / "pack_over.json"
      r_over = run_cli(
          SHORTS_CLI,
          [
              "build-studio-pack", "--blueprint", str(bp_near), "--video-file", str(mp4),
              "--srt-file", str(srt), "--sponsored", "--sponsor-name", "Sponsor Panjang Indonesia",
              "--output", str(pack_over),
          ],
      )
      self.assertEqual(r_over.returncode, 2)
      self.assertIn("DESCRIPTION_EXCEEDS_YOUTUBE_CAP", r_over.stderr)
      self.assertFalse(pack_over.exists())

      # 4. tts_voice injection, empty --tts-rate, and whitespace CLI overrides rejected cleanly (exit 1)
      sp_bad_voice = make_kerupuk_standalone_spec()
      sp_bad_voice["tts_voice"] = "--help"
      sp_bv_p = td / "sp_bv.json"
      sp_bv_p.write_text(json.dumps(sp_bad_voice), encoding="utf-8")
      self.assertEqual(run_cli(SHORTS_CLI, ["plan-episode", "--episode-spec", str(sp_bv_p), "--output", str(td / "bp_bv.json")]).returncode, 1)

      self.assertEqual(
          run_cli(
              SHORTS_CLI,
              [
                  "render-video", "--blueprint", str(bp), "--slides-manifest", str(sman),
                  "--tts-engine", "edge-tts", "--tts-voice=--help", "--dry-run",
                  "--video-output", str(td / "v_bv.mp4"), "--output", str(td / "r_bv.json"),
              ],
          ).returncode,
          1,
      )
      self.assertEqual(
          run_cli(
              SHORTS_CLI,
              [
                  "render-video", "--blueprint", str(bp), "--slides-manifest", str(sman),
                  "--tts-engine", "edge-tts", "--tts-rate", "", "--dry-run",
                  "--video-output", str(td / "v_er.mp4"), "--output", str(td / "r_er.json"),
              ],
          ).returncode,
          1,
      )
      self.assertEqual(
          run_cli(SHORTS_CLI, ["plan-episode", "--episode-spec", str(sp), "--channel-handle", "   ", "--output", str(td / "bp_ch.json")]).returncode,
          1,
      )
      for flag in ("--asset-id", "--utm-campaign", "--channel-account"):
        r_ws = run_cli(
            SHORTS_CLI,
            ["build-studio-pack", "--blueprint", str(bp), "--video-file", str(mp4), "--srt-file", str(srt), flag, "   ", "--output", str(td / "pk_ws.json")],
        )
        self.assertEqual(r_ws.returncode, 1, f"{flag} whitespace should exit 1")

      # 5. Null diagram_data entries do not render literal "None", and auto keywords deduplicate repeated title words
      sp_null = make_kerupuk_standalone_spec()
      sp_null["title"] = "Kerupuk Kerupuk Mekar Saat Digoreng?"
      sp_null.pop("keywords", None)
      sp_null["sections"][0]["diagram_type"] = "molecular_grid"
      sp_null["sections"][0]["diagram_data"] = {"legend": [None, {"label": None}]}
      sp_null["sections"][1]["diagram_type"] = "process_flow"
      sp_null["sections"][1]["diagram_data"] = {"steps": [None, ""]}
      sp_null["sections"][2]["diagram_type"] = "caveat_summary"
      sp_null["sections"][2]["diagram_data"] = {"points": [None, ""]}
      sp_n_p = td / "sp_n.json"
      sp_n_p.write_text(json.dumps(sp_null), encoding="utf-8")
      bp_n = td / "bp_n.json"
      self.assertEqual(run_cli(SHORTS_CLI, ["plan-episode", "--episode-spec", str(sp_n_p), "--output", str(bp_n)]).returncode, 0)
      kws = json.loads(bp_n.read_text(encoding="utf-8"))["youtube_metadata"]["keywords"]
      self.assertEqual(len(kws), len(set(kws)))

      sdir_n = td / "slides_n"
      sman_n = td / "sman_n.json"
      self.assertEqual(run_cli(SHORTS_CLI, ["render-slides", "--blueprint", str(bp_n), "--output-dir", str(sdir_n), "--output", str(sman_n)]).returncode, 0)
      for svg_f in sdir_n.glob("*.svg"):
        txt = svg_f.read_text(encoding="utf-8")
        ET.fromstring(txt)
        self.assertNotIn(">None<", txt, f"Literal None rendered in {svg_f.name}")

      # 6. still_slide FFmpeg filtergraph places scale=w=iw:h=ih:out_range=tv immediately before format=yuv420p
      rep_tv = td / "rep_tv.json"
      self.assertEqual(
          run_cli(
              SHORTS_CLI,
              [
                  "render-video", "--blueprint", str(bp), "--slides-manifest", str(sman),
                  "--silent-preview", "--dry-run", "--video-output", str(td / "tv.mp4"), "--output", str(rep_tv),
              ],
          ).returncode,
          0,
      )
      ff_cmd = json.loads(rep_tv.read_text(encoding="utf-8"))["commands_plan"][0]["cmd"]
      fc_str = ff_cmd[ff_cmd.index("-filter_complex") + 1]
      self.assertIn("scale=w=iw:h=ih:out_range=tv,format=yuv420p[v0]", fc_str)


class TestEndToEndBukuCatatanLMSquadIntegration(unittest.TestCase):
  def test_full_4_agent_squad_snipy_scripter_proq_science_shorts_beacon_loop(self):
    """Full end-to-end @BukuCatatanLM test across ALL 4 live Cue agents (--max-hops 3):
    Snipy -> scripter -> ProQ (Step 3A science_shorts_studio + Step 3B production_qa) -> beacon -> Dream Memory.
    """
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)

      # 0. Initialize shared /cue-credit-guard budget
      cg_state = td / "guard_state.json"
      self.assertEqual(run_cli(CREDIT_CLI, [
          "init", "--task-id", "bukucatatanlm_ep11", "--goal", "Produce Kerupuk Science Short",
          "--max-steps", "25", "--max-retries", "2", "--max-browser-loads", "6",
          "--max-credits", "45", "--output", str(cg_state),
      ]).returncode, 0)

      # --- HOP 1: Snipy (cue-creator-research-scout) with @BukuCatatanLM classic-paper override ---
      raw_signals = td / "signals.json"
      raw_signals.write_text(json.dumps([{
          "id": "sig_kerupuk_puffing",
          "title": "Kenapa Kerupuk Bisa Mekar Saat Digoreng?",
          "source_url": "https://www.youtube.com/@BukuCatatanLM",
          "platform": "youtube",
          "published_at": "2026-11-20T12:00:00Z",
          "velocity_score": 88,
          "audience_fit": 98,
          "novelty_score": 85,
          "saturation_score": 25,
          "tags": ["sains-pangan", "kerupuk", "dapur"],
      }]), encoding="utf-8")
      shortlist = td / "shortlist.json"
      self.assertEqual(run_cli(RESEARCH_CLI, [
          "score-signals", "--signals-file", str(raw_signals), "--max-age-days", "365",
          "--min-score", "65", "--top-n", "5", "--now-iso", "2026-11-29T03:00:00Z",
          "--output", str(shortlist),
      ]).returncode, 0)

      # Classic peer-reviewed 2001 & 2011 papers pass cleanly via --max-source-age-days 25000!
      draft_claims = td / "claims.json"
      draft_claims.write_text(json.dumps([
          {
              "claim_id": "CLM-K01",
              "claim": "Kadar air sekitar 10-12% pada matriks pati tergelatinisasi memicu ekspansi uap saat digoreng.",
              "quote_or_stat": "10-12% optimal moisture content in gelatinized starch matrix (Taewee 2011)",
              "source_url": "https://doi.org/10.1016/j.foodres.2011.01.001",
              "source_tier": "primary",
              "published_at": "2011-04-01T00:00:00Z",
              "retrieved_at": "2026-11-29T02:00:00Z",
          },
          {
              "claim_id": "CLM-K02",
              "claim": "Suhu minyak 170-190 C menghasilkan ekspansi volume kerupuk hingga 3x lipat.",
              "quote_or_stat": "3x volume expansion at 170-190 C frying oil temperature (Kyaw et al. 2001)",
              "source_url": "https://www.sciencedirect.com/science/article/pii/S0260877400001234",
              "source_tier": "primary",
              "published_at": "2001-06-01T00:00:00Z",
              "retrieved_at": "2026-11-29T02:00:00Z",
          },
      ]), encoding="utf-8")
      verified_claims = td / "verified_claims.json"
      self.assertEqual(run_cli(RESEARCH_CLI, [
          "verify-claims", "--claims-file", str(draft_claims), "--max-source-age-days", "25000",
          "--require-primary-for-stats", "--now-iso", "2026-11-29T03:00:00Z",
          "--output", str(verified_claims),
      ]).returncode, 0)

      research_brief = td / "research_brief.json"
      hop1_facts = td / "hop1_facts.json"
      self.assertEqual(run_cli(RESEARCH_CLI, [
          "build-brief", "--topic-id", "sig_kerupuk_puffing", "--shortlist-file", str(shortlist),
          "--verified-claims-file", str(verified_claims),
          "--target-audience", "Penonton Indonesia penggemar sains sehari-hari (@BukuCatatanLM)",
          "--primary-format", "short_video",
          "--angle", "Bedah mekanisme fisika uap air dan gelatinisasi pati tanpa clickbait",
          "--now-iso", "2026-11-29T03:00:00Z",
          "--output", str(research_brief), "--handoff-facts-output", str(hop1_facts),
      ]).returncode, 0)

      # Hop 1 -> Hop 2 handoff
      pkt1 = td / "handoff_1_2.json"
      chk1 = td / "chk_1_2.json"
      self.assertEqual(run_cli(DREAM_CLI, [
          "create-handoff", "--from-agent", "Snipy", "--to-agent", "scripter",
          "--task-id", "bukucatatanlm_ep11", "--objective", "Tulis skrip 35s sains kerupuk @BukuCatatanLM",
          "--facts-file", str(hop1_facts), "--hop", "1", "--max-hops", "3",
          "--credits-remaining", "38", "--ttl-minutes", "120",
          "--now-iso", "2026-11-29T03:05:00Z", "--output", str(pkt1),
      ]).returncode, 0)
      self.assertEqual(run_cli(DREAM_CLI, [
          "validate-handoff", "--packet", str(pkt1),
          "--now-iso", "2026-11-29T03:06:00Z", "--output", str(chk1),
      ]).returncode, 0)

      # --- HOP 2: scripter (cue-creator-script-architect) with calm 130 WPM & Indonesian Voice DNA ---
      voice_rules = td / "bukucatatanlm_voice_rules.json"
      voice_rules.write_text(json.dumps({
          "banned_phrases": ["bikin kaget", "wajib tau", "jangan skip", "ternyata ini rahasianya"],
          "max_avg_sentence_words": 20,
          "required_cta_keywords": ["komentar", "deskripsi"],
      }), encoding="utf-8")

      script_draft = td / "script_draft.json"
      script_draft.write_text(json.dumps({
          "script_id": "scr_kerupuk_01",
          "title": "Kenapa Kerupuk Bisa Mekar Saat Digoreng?",
          "format": "short_video",
          "target_duration_secs": 35,
          "sections": [
              {
                  "id": "S1", "role": "hook",
                  "narration": "Kenapa kerupuk mentah bisa mekar 3x lipat saat masuk minyak panas?",
                  "on_screen_text": "KERUPUK MEKAR 3X?",
                  "visual_cue": "Skema angka suhu minyak 170-190 C",
                  "cited_claim_ids": ["CLM-K02"],
              },
              {
                  "id": "S2", "role": "body",
                  "narration": (
                      "Rahasianya ada pada proses pengukusan dan penjemuran. Pati membentuk gel padat "
                      "yang masih menjebak 10-12% air di dalamnya. Begitu menyentuh minyak bersuhu tinggi, "
                      "air langsung berubah menjadi uap bertekanan tinggi dan mendorong dinding pati "
                      "membentuk pori-pori renyah yang cepat mengeras."
                  ),
                  "on_screen_text": "Ekspansi Uap dalam Pati",
                  "visual_cue": "Diagram alur 3 tahap pati, uap air, dan pori renyah",
                  "cited_claim_ids": ["CLM-K01", "CLM-K02"],
              },
              {
                  "id": "S3", "role": "cta",
                  "narration": (
                      "Tentu, hasil mekar tetap bergantung pada kadar air dan suhu minyak. "
                      "Referensi jurnal lengkap ada di deskripsi, dan tulis fenomena dapur lain di kolom komentar."
                  ),
                  "on_screen_text": "Batas Cakupan & Referensi",
                  "visual_cue": "Kartu batas cakupan dan catatan referensi ilmiah",
                  "cited_claim_ids": [],
              },
          ],
      }), encoding="utf-8")
      script_audit = td / "script_audit.json"
      r_sa = run_cli(SCRIPT_CLI, [
          "audit-script", "--script-file", str(script_draft), "--research-brief", str(research_brief),
          "--voice-rules-file", str(voice_rules),
          "--wpm", "130", "--tolerance-pct", "15", "--max-hook-secs", "6", "--max-monologue-secs", "25",
          "--output", str(script_audit),
      ])
      self.assertEqual(r_sa.returncode, 0, f"stderr={r_sa.stderr} audit={script_audit.read_text(encoding='utf-8')}")

      storyboard_md = td / "storyboard.md"
      hop2_facts = td / "hop2_facts.json"
      self.assertEqual(run_cli(SCRIPT_CLI, [
          "export-storyboard", "--script-file", str(script_draft), "--audit-file", str(script_audit),
          "--output", str(storyboard_md), "--handoff-facts-output", str(hop2_facts),
      ]).returncode, 0)

      # Hop 2 -> Hop 3 handoff
      pkt2 = td / "handoff_2_3.json"
      chk2 = td / "chk_2_3.json"
      self.assertEqual(run_cli(DREAM_CLI, [
          "create-handoff", "--from-agent", "scripter", "--to-agent", "ProQ",
          "--task-id", "bukucatatanlm_ep11", "--objective", "Render @BukuCatatanLM Short & run QA manifest",
          "--facts-file", str(hop2_facts), "--hop", "2", "--max-hops", "3",
          "--credits-remaining", "28", "--ttl-minutes", "120",
          "--now-iso", "2026-11-29T03:15:00Z", "--output", str(pkt2),
      ]).returncode, 0)
      self.assertEqual(run_cli(DREAM_CLI, [
          "validate-handoff", "--packet", str(pkt2),
          "--now-iso", "2026-11-29T03:16:00Z", "--output", str(chk2),
      ]).returncode, 0)

      # --- HOP 3A on ProQ: cue-creator-science-shorts ---
      ep_spec = td / "episode_spec.json"
      ep_spec.write_text(json.dumps({
          "episode_id": "kerupuk_mekar_ep11",
          "visual_mode": "dark_blueprint",
          "format_tier": "compact",
          "cover_title": "KERUPUK KOK MEKAR?",
          "mechanism_summary": "Air 10-12% dalam gel pati menguap cepat di minyak 170-190 C membentuk pori renyah.",
          "scope_boundary": "Hasil mekar bergantung pada kadar air awal adonan, jenis pati, dan suhu minyak.",
          "hashtags": ["#SainsPangan", "#SainsSehariHari", "#BukuCatatanLM"],
      }), encoding="utf-8")

      blueprint = td / "episode_blueprint.json"
      r_bp = run_cli(SHORTS_CLI, [
          "plan-episode",
          "--script-file", str(script_draft),
          "--audit-file", str(script_audit),
          "--research-brief", str(research_brief),
          "--episode-spec", str(ep_spec),
          "--wpm", "130",
          "--now-iso", "2026-11-29T03:20:00Z",
          "--output", str(blueprint),
      ])
      self.assertEqual(r_bp.returncode, 0, f"stderr={r_bp.stderr} bp={blueprint.read_text(encoding='utf-8')}")

      srt_file = td / "ep11.srt"
      ass_file = td / "ep11.ass"
      self.assertEqual(run_cli(SHORTS_CLI, [
          "build-captions", "--blueprint", str(blueprint),
          "--max-line-chars", "28", "--max-lines", "2", "--max-cps", "22",
          "--output", str(srt_file), "--ass-output", str(ass_file),
      ]).returncode, 0)

      slides_dir = td / "slides"
      slides_manifest = td / "slides_manifest.json"
      self.assertEqual(run_cli(SHORTS_CLI, [
          "render-slides", "--blueprint", str(blueprint),
          "--output-dir", str(slides_dir), "--rasterize", "--dry-run", "--output", str(slides_manifest),
      ]).returncode, 0)

      video_mp4 = td / "ep11_kerupuk_short.mp4"
      render_rep = td / "render_report.json"
      self.assertEqual(run_cli(SHORTS_CLI, [
          "render-video", "--blueprint", str(blueprint), "--slides-manifest", str(slides_manifest),
          "--captions-file", str(ass_file), "--tts-engine", "edge-tts", "--tts-rate=-6%",
          "--dry-run", "--video-output", str(video_mp4), "--output", str(render_rep),
      ]).returncode, 0)
      # Simulate rendered MP4 bytes produced by FFmpeg in Cue Ubuntu sandbox
      video_mp4.write_bytes(b"MP4_H264_1080x1920_25FPS_16LUFS_KERUPUK_EP11")

      repurpose_pack = td / "repurpose_pack.json"
      release_schedule = td / "release_schedule.json"
      yt_meta = td / "youtube_upload_metadata.json"
      self.assertEqual(run_cli(SHORTS_CLI, [
          "build-studio-pack",
          "--blueprint", str(blueprint),
          "--video-file", str(video_mp4),
          "--srt-file", str(srt_file),
          "--cover-file", str(slides_dir / "cover.svg"),
          "--license-cleared",
          "--publish-at", "2026-12-05T20:00:00+07:00",
          "--output", str(repurpose_pack),
          "--schedule-output", str(release_schedule),
          "--youtube-meta-output", str(yt_meta),
      ]).returncode, 0)

      # --- HOP 3B on ProQ: cue-creator-production-qa ---
      srt_qa = td / "srt_qa.json"
      r_v_srt = run_cli(PROD_CLI, [
          "validate-srt", "--srt-file", str(srt_file),
          "--max-line-chars", "28", "--max-lines", "2", "--max-cps", "22", "--output", str(srt_qa),
      ])
      self.assertEqual(r_v_srt.returncode, 0, srt_qa.read_text(encoding="utf-8"))

      rep_qa = td / "repurpose_qa.json"
      r_a_rep = run_cli(PROD_CLI, [
          "audit-repurpose", "--pack-file", str(repurpose_pack),
          "--max-copy-overlap", "0.85", "--verify-files", "--output", str(rep_qa),
      ])
      self.assertEqual(r_a_rep.returncode, 0, rep_qa.read_text(encoding="utf-8"))

      manifest = td / "delivery_manifest.json"
      hop3_facts = td / "hop3_facts.json"
      self.assertEqual(run_cli(PROD_CLI, [
          "build-manifest", "--pack-file", str(repurpose_pack), "--qa-report", str(rep_qa),
          "--srt-reports", str(srt_qa), "--now-iso", "2026-11-29T03:30:00Z",
          "--output", str(manifest), "--handoff-facts-output", str(hop3_facts),
      ]).returncode, 0)

      # Hop 3 -> Hop 4 handoff (hop 3/3 — 4-agent budget preserved!)
      pkt3 = td / "handoff_3_4.json"
      chk3 = td / "chk_3_4.json"
      self.assertEqual(run_cli(DREAM_CLI, [
          "create-handoff", "--from-agent", "ProQ", "--to-agent", "beacon",
          "--task-id", "bukucatatanlm_ep11", "--objective", "Stage 20:00 WIB YouTube Shorts publish approval",
          "--facts-file", str(hop3_facts), "--hop", "3", "--max-hops", "3",
          "--credits-remaining", "18", "--ttl-minutes", "120",
          "--now-iso", "2026-11-29T03:35:00Z", "--output", str(pkt3),
      ]).returncode, 0)
      self.assertEqual(run_cli(DREAM_CLI, [
          "validate-handoff", "--packet", str(pkt3),
          "--now-iso", "2026-11-29T03:36:00Z", "--output", str(chk3),
      ]).returncode, 0)

      # --- HOP 4: beacon (cue-creator-delivery-ops) ---
      pub_brief = td / "publish_brief.json"
      pub_md = td / "publish_brief.md"
      r_st = run_cli(DELIVERY_CLI, [
          "stage-release", "--manifest", str(manifest), "--schedule-file", str(release_schedule),
          "--min-platform-gap-hours", "12", "--verify-checksums",
          "--now-iso", "2026-11-29T03:40:00Z",
          "--output", str(pub_brief), "--markdown-output", str(pub_md),
      ])
      self.assertEqual(r_st.returncode, 0, pub_brief.read_text(encoding="utf-8"))
      self.assertEqual(json.loads(pub_brief.read_text(encoding="utf-8"))["status"], "AWAITING_USER_PUBLISH_APPROVAL")

      # Final /cue-credit-guard evidence verification across all deliverables
      ev_claims = td / "ev_claims.json"
      ev_claims.write_text(json.dumps([
          {"claim": "Science Short Blueprint", "artifact_path": str(blueprint), "required_keys": ["blueprint_digest", "slides"]},
          {"claim": "Safe-Zone SRT", "artifact_path": str(srt_file), "min_bytes": 50},
          {"claim": "ProQ Signed Manifest", "artifact_path": str(manifest), "required_keys": ["manifest_digest", "assets"]},
          {"claim": "Beacon Publish Brief", "artifact_path": str(pub_brief), "required_keys": ["status", "releases"]},
          {"claim": "YouTube Upload Metadata", "artifact_path": str(yt_meta), "required_keys": ["category", "keywords"]},
      ]), encoding="utf-8")
      ev_rep = td / "ev_rep.json"
      self.assertEqual(run_cli(CREDIT_CLI, [
          "verify-evidence", "--state", str(cg_state), "--claims-file", str(ev_claims), "--output", str(ev_rep),
      ]).returncode, 0)

  def test_5_agent_option_b_and_sponsored_ftc_compliance_chain(self):
    """Verify Option B (--max-hops 4 handoff facts) + sponsored FTC disclosure passing ProQ & Beacon."""
    with tempfile.TemporaryDirectory() as tmp:
      td = Path(tmp)
      spec_path = td / "spec.json"
      spec_path.write_text(json.dumps(make_kerupuk_standalone_spec()), encoding="utf-8")
      bp = td / "bp.json"
      self.assertEqual(run_cli(SHORTS_CLI, ["plan-episode", "--episode-spec", str(spec_path), "--output", str(bp)]).returncode, 0)
      srt = td / "ep.srt"
      self.assertEqual(run_cli(SHORTS_CLI, ["build-captions", "--blueprint", str(bp), "--output", str(srt)]).returncode, 0)
      mp4 = td / "ep.mp4"
      mp4.write_bytes(b"SPONSORED_SHORT_MP4_DATA")

      pack = td / "pack.json"
      sched = td / "sched.json"
      hop3a_facts = td / "hop3a_facts.json"
      r_pk = run_cli(SHORTS_CLI, [
          "build-studio-pack",
          "--blueprint", str(bp),
          "--video-file", str(mp4),
          "--srt-file", str(srt),
          "--sponsored",
          "--sponsor-name", "LabPangan ID",
          "--sponsor-approval-confirmed",
          "--license-cleared",
          "--publish-at", "2026-12-06T20:00:00+07:00",
          "--output", str(pack),
          "--schedule-output", str(sched),
          "--handoff-facts-output", str(hop3a_facts),
      ])
      self.assertEqual(r_pk.returncode, 0, r_pk.stderr)

      # Option B 5-agent handoff packet (--hop 3 --max-hops 4) validates cleanly!
      pkt3a = td / "handoff_3a.json"
      chk3a = td / "chk_3a.json"
      self.assertEqual(run_cli(DREAM_CLI, [
          "create-handoff", "--from-agent", "Visualist", "--to-agent", "ProQ",
          "--task-id", "ep_spons_01", "--objective", "QA & sign sponsored science short",
          "--facts-file", str(hop3a_facts), "--hop", "3", "--max-hops", "4",
          "--credits-remaining", "20", "--ttl-minutes", "120",
          "--now-iso", "2026-11-29T04:00:00Z", "--output", str(pkt3a),
      ]).returncode, 0)
      self.assertEqual(run_cli(DREAM_CLI, [
          "validate-handoff", "--packet", str(pkt3a),
          "--now-iso", "2026-11-29T04:05:00Z", "--output", str(chk3a),
      ]).returncode, 0)

      # ProQ FTC check + manifest + Beacon release staging ALL pass!
      qa = td / "qa.json"
      man = td / "man.json"
      f3 = td / "f3.json"
      pub = td / "pub.json"
      self.assertEqual(run_cli(PROD_CLI, [
          "audit-repurpose", "--pack-file", str(pack), "--max-copy-overlap", "0.85", "--verify-files", "--output", str(qa),
      ]).returncode, 0)
      self.assertEqual(run_cli(PROD_CLI, [
          "build-manifest", "--pack-file", str(pack), "--qa-report", str(qa),
          "--now-iso", "2026-11-29T04:10:00Z", "--output", str(man), "--handoff-facts-output", str(f3),
      ]).returncode, 0)
      self.assertEqual(run_cli(DELIVERY_CLI, [
          "stage-release", "--manifest", str(man), "--schedule-file", str(sched),
          "--min-platform-gap-hours", "12", "--verify-checksums",
          "--now-iso", "2026-11-29T04:15:00Z", "--output", str(pub),
      ]).returncode, 0)


if __name__ == "__main__":
  unittest.main()
