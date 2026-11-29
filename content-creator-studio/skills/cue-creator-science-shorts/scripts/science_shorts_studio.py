#!/usr/bin/env python3
"""Cue by Manus Science Shorts Video Studio CLI (@BukuCatatanLM Style).

Deterministic production toolkit for Indonesian everyday-science YouTube Shorts
(1080x1920, 9:16, 25 fps, calm 115-145 WPM cadence, -16 LUFS loudnorm,
y=74%-85% safe-zone captions, explicit epistemic honesty labels, peer-reviewed
citations, and 3 reproducible visual modes: dark_blueprint, cream_cards,
hybrid_overlay).

Pure Python 3 stdlib only. Invokes optional Cue Ubuntu sandbox binaries
(ffmpeg, ffprobe, rsvg-convert, chromium/google-chrome, edge-tts) strictly via
subprocess with --dry-run planning and actionable dependency diagnostics.

Exit codes:
  0 - Success / dry-run plan generated / studio pack ready
  1 - Invalid arguments, missing/unreadable input, malformed JSON, or schema error
  2 - Guardrail blocked (missing sources/scope, clickbait, pacing/CPS overflow,
      blueprint tamper, or missing required external render binaries)
"""

import argparse
import contextlib
import hashlib
import html
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

CANVAS_WIDTH = 1080
CANVAS_HEIGHT = 1920
DEFAULT_FPS = 25
DEFAULT_WPM = 130
DEFAULT_TARGET_LUFS = -16.0
DEFAULT_CHANNEL_HANDLE = "@BukuCatatanLM"
DEFAULT_WATERMARK = "//BukuCatatanLM"
DEFAULT_TTS_VOICE = "id-ID-ArdiNeural"
DEFAULT_TTS_RATE = "-6%"

# Safe-zone caption geometry (y=74%..85% of 1920px = 1421..1632px), fixing
# YouTube Shorts bottom title/channel overlap (y > 85%) and right-side buttons (x > 940px).
SAFE_CAPTION_TOP_PCT = 74.0
SAFE_CAPTION_BOTTOM_PCT = 85.0
SAFE_CAPTION_TOP_PX = 1421
SAFE_CAPTION_BOTTOM_PX = 1632
SAFE_MARGIN_LEFT_PX = 72
SAFE_MARGIN_RIGHT_PX = 140
SAFE_ASS_MARGIN_V_PX = 316  # 1920 - 316 = 1604px; even with 14px cream pill pad -> 1618px (84.27% <= 85%)
DEFAULT_SUBTITLE_FONT = "Noto Sans"
TTS_VOICE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,80}$")
TTS_RATE_RE = re.compile(r"^[+-]\d{1,2}%$")
SUBTITLE_TC_RE = re.compile(
    r"^(?:(\d{1,2}):)?(\d{2}):(\d{2})[.,](\d{3})[ \t]*-->[ \t]*(?:(\d{1,2}):)?(\d{2}):(\d{2})[.,](\d{3})(?:[ \t]+[^\n]*)?$"
)
SUBTITLE_TAG_RE = re.compile(r"</?[a-zA-Z][^>]{0,60}>")
FFMPEG_DURATION_RE = re.compile(r"Duration:[ \t]+(\d{2}):(\d{2}):(\d{2})\.(\d{1,3})")

VISUAL_MODES = frozenset({"dark_blueprint", "cream_cards", "hybrid_overlay"})
FORMAT_TIERS = frozenset({"auto", "compact", "deep"})
ACCENT_THEMES = frozenset({"teal", "olive"})
DIAGRAM_TYPES = frozenset({
    "process_flow",
    "comparison_split",
    "molecular_grid",
    "metric_callout",
    "layers_cutaway",
    "caveat_summary",
})
HYBRID_SLIDE_KINDS = frozenset({"footage_overlay", "vector_cutaway"})
VIDEO_EXTS = frozenset({".mp4", ".mov", ".mkv", ".webm", ".m4v"})
IMAGE_EXTS = frozenset({".png", ".jpg", ".jpeg", ".webp"})

ALLOWED_EPISTEMIC_PREFIXES = (
    "skema:",
    "ilustrasi:",
    "ilustrasi skema",
    "ilustrasi konseptual",
    "skematis",
    "ilustrasi \u2022",
    "ilustrasi -",
)
FORBIDDEN_EPISTEMIC_PATTERNS = (
    re.compile(r"\bhasil\s+uji\s+(?:lab|laboratorium)\s+asli\b", re.IGNORECASE),
    re.compile(r"\bfoto\s+mikroskop\s+asli\b", re.IGNORECASE),
    re.compile(r"\brekaman\s+asli\s+lab\b", re.IGNORECASE),
    re.compile(r"\bbukti\s+klinis\s+langsung\b", re.IGNORECASE),
)

CLICKBAIT_PATTERNS = (
    re.compile(r"\bbikin\s+kaget\b", re.IGNORECASE),
    re.compile(r"\bwajib\s+tau\b", re.IGNORECASE),
    re.compile(r"\bdijamin\s+ampuh\b", re.IGNORECASE),
    re.compile(r"\bternyata\s+ini\s+rahasianya\b", re.IGNORECASE),
    re.compile(r"\bnomor\s+\d+\s+bikin\b", re.IGNORECASE),
    re.compile(r"\bjangan\s+skip\b", re.IGNORECASE),
    re.compile(r"\bauto\s+viral\b", re.IGNORECASE),
    re.compile(r"\bsemua\s+orang\s+salah\b", re.IGNORECASE),
    re.compile(r"\bdokter\s+tidak\s+ingin\s+kamu\s+tahu\b", re.IGNORECASE),
    re.compile(r"\bsecret\s+hack\b", re.IGNORECASE),
    re.compile(r"\bgame-changer\b", re.IGNORECASE),
    re.compile(r"\bsmash\s+that\s+subscribe\b", re.IGNORECASE),
    re.compile(r"\bshocking\s+truth\b", re.IGNORECASE),
)

QUESTION_TITLE_RE = re.compile(
    r"(?:\?|\b(?:kenapa|mengapa|bagaimana|kok|apa\s+sebabnya|benarkah)\b)",
    re.IGNORECASE,
)
WORD_RE = re.compile(r"[A-Za-z0-9]+(?:['\u2019\-][A-Za-z0-9]+)*")
HASHTAG_RE = re.compile(r"^#[A-Za-z0-9_]{1,80}$")
CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
HEADER_INJECTION_RE = re.compile(r"[\r\n\x00]")
FTC_DISCLOSURE_RE = re.compile(
    r"(?:(?:^|[\s(\[])#(?:ad|sponsored|paidpartnership|partner)\b"
    r"|\b(?:paid\s+partnership|sponsored\s+by|in\s+partnership\s+with|affiliate\s+links?|advertisement)\b)",
    re.IGNORECASE,
)

# Palette definitions matching audited @BukuCatatanLM Gen 1 & Gen 2 videos
PALETTES = {
    "dark_blueprint": {
        "bg_start": "#081623",
        "bg_end": "#0c2329",
        "grid": "#38bdf8",
        "panel_bg": "#0f2433",
        "panel_alt": "#132e3f",
        "panel_stroke": "#1e4b63",
        "text_primary": "#f8fafc",
        "text_secondary": "#cbd5e1",
        "text_muted": "#94a3b8",
        "accent_primary": "#38bdf8",
        "accent_secondary": "#f59e0b",
        "badge_bg": "#0f2a38",
        "badge_stroke": "#38bdf8",
        "badge_text": "#7dd3fc",
        "watermark_bg": "#0d2230",
        "watermark_text": "#cbd5e1",
        "caption_bg": "#081623",
        "caption_text": "#f8fafc",
    },
    "cream_cards_teal": {
        "bg_start": "#f8f4e8",
        "bg_end": "#efecdd",
        "header_bg": "#18716d",
        "header_text": "#f8f4e8",
        "panel_bg": "#fffdf7",
        "panel_alt": "#f5f1e6",
        "panel_stroke": "#d4ccb6",
        "text_primary": "#16262e",
        "text_secondary": "#334752",
        "text_muted": "#5c6e78",
        "accent_primary": "#18716d",
        "accent_secondary": "#c97a16",
        "badge_bg": "#115451",
        "badge_stroke": "#7ad3ce",
        "badge_text": "#f8f4e8",
        "watermark_bg": "#115451",
        "watermark_text": "#e2f5f3",
        "caption_bg": "#14242b",
        "caption_text": "#f8f4e8",
    },
    "cream_cards_olive": {
        "bg_start": "#f8f4e8",
        "bg_end": "#efecdd",
        "header_bg": "#4a7240",
        "header_text": "#f8f4e8",
        "panel_bg": "#fffdf7",
        "panel_alt": "#f4f1e4",
        "panel_stroke": "#cfd2be",
        "text_primary": "#1a261a",
        "text_secondary": "#364736",
        "text_muted": "#5d6e5d",
        "accent_primary": "#4a7240",
        "accent_secondary": "#c97a16",
        "badge_bg": "#36552f",
        "badge_stroke": "#b7dbad",
        "badge_text": "#f8f4e8",
        "watermark_bg": "#36552f",
        "watermark_text": "#e8f5e4",
        "caption_bg": "#182419",
        "caption_text": "#f8f4e8",
    },
}

FONT_STACK = "'Inter', 'Noto Sans', 'Liberation Sans', 'DejaVu Sans', Arial, sans-serif"
MONO_STACK = "'JetBrains Mono', 'DejaVu Sans Mono', 'Liberation Mono', monospace"


def clean_text(raw: str) -> str:
  return CONTROL_CHARS_RE.sub("", raw).strip()


def opt_str(mapping: dict, key: str, default: str = "", label: str = "") -> str:
  if key not in mapping or mapping[key] is None:
    return default
  val = mapping[key]
  if not isinstance(val, str):
    name = label or key
    raise TypeError(f"{name} must be a string, got {type(val).__name__}")
  return clean_text(val)


def xml_esc(raw: str) -> str:
  return html.escape(clean_text(raw), quote=True)


def count_words(text: str) -> int:
  return len(WORD_RE.findall(text))


def compute_canonical_digest(obj: dict) -> str:
  canonical = json.dumps(obj, sort_keys=True, separators=(",", ":"))
  return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def sha256_file_streaming(path: Path) -> tuple[str, int]:
  h = hashlib.sha256()
  total = 0
  with open(path, "rb") as f:
    while True:
      chunk = f.read(65536)
      if not chunk:
        break
      h.update(chunk)
      total += len(chunk)
  return h.hexdigest(), total


def parse_iso_aware(raw, field_name: str) -> datetime:
  if not isinstance(raw, str):
    raise TypeError(f"{field_name} must be an ISO-8601 timestamp string, got {raw!r}")
  cleaned = raw.strip()
  if not cleaned:
    raise ValueError(f"{field_name} must be a non-empty ISO-8601 timestamp string")
  if cleaned.endswith(("Z", "z")):
    cleaned = cleaned[:-1] + "+00:00"
  dt = datetime.fromisoformat(cleaned)
  if dt.tzinfo is None:
    raise ValueError(f"{field_name} must include a timezone offset (e.g. 'Z' or '+07:00'): {raw!r}")
  return dt.astimezone(timezone.utc)


def parse_now_iso(raw: str | None) -> datetime:
  if raw is None:
    return datetime.now(timezone.utc).replace(microsecond=0)
  return parse_iso_aware(raw, "--now-iso")


def parse_finite_float(raw, field_name: str, low: float, high: float) -> float:
  if isinstance(raw, bool) or raw is None:
    raise ValueError(f"{field_name} must be a finite number in [{low}, {high}], got {raw!r}")
  try:
    val = float(raw)
  except (TypeError, ValueError) as exc:
    raise ValueError(f"{field_name} must be a finite number in [{low}, {high}], got {raw!r}") from exc
  if not math.isfinite(val) or not (low <= val <= high):
    raise ValueError(f"{field_name} must be finite and in [{low}, {high}], got {raw!r}")
  return val


def is_valid_http_url(raw) -> bool:
  if not isinstance(raw, str):
    return False
  s = raw.strip()
  if not s or any(ch.isspace() for ch in s):
    return False
  try:
    parts = urlsplit(s)
  except ValueError:
    return False
  host = parts.hostname or ""
  labels = host.split(".")
  return (
      parts.scheme.lower() in ("http", "https")
      and len(labels) >= 2
      and all(bool(lbl) for lbl in labels)
  )


def ensure_distinct_paths(named_paths: list[tuple[str, Path]]) -> None:
  seen: dict[Path, str] = {}
  for label, p in named_paths:
    resolved = p.resolve()
    if resolved in seen:
      raise ValueError(f"{label} must be a separate path from {seen[resolved]}")
    seen[resolved] = label


def ensure_writable_file_paths(named_paths: list[tuple[str, Path]]) -> None:
  """Pre-validate all output file targets before writing any multi-file artifact set."""
  for label, p in named_paths:
    if not str(p).strip():
      raise ValueError(f"{label} path must be non-empty")
    if p.exists() and p.is_dir():
      raise IsADirectoryError(f"{label} path is a directory, not a file: {p}")


def write_text_atomic(path: Path, text: str) -> None:
  if not str(path).strip():
    raise ValueError("output path must be non-empty")
  if path.exists() and path.is_dir():
    raise IsADirectoryError(f"output path is a directory, not a file: {path}")
  path.parent.mkdir(parents=True, exist_ok=True)
  tmp_path: Path | None = None
  try:
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        newline="\n",
        dir=path.parent,
        prefix=f".{path.name}.",
        suffix=".tmp",
        delete=False,
    ) as f:
      tmp_path = Path(f.name)
      f.write(text)
    os.replace(tmp_path, path)
  except BaseException:
    if tmp_path is not None and tmp_path.exists():
      with contextlib.suppress(OSError):
        tmp_path.unlink()
    raise


def write_json(path: Path, payload) -> None:
  write_text_atomic(path, json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def read_json(path: Path, label: str):
  if not path.exists():
    raise FileNotFoundError(f"{label} not found: {path}")
  if not path.is_file():
    raise ValueError(f"{label} is not a regular file: {path}")
  try:
    with open(path, encoding="utf-8") as f:
      return json.load(f)
  except UnicodeDecodeError as exc:
    raise ValueError(f"{label} ({path}) is not valid UTF-8 text: {exc}") from exc
  except OSError as exc:
    raise ValueError(f"Could not read {label} ({path}): {exc}") from exc
  except json.JSONDecodeError as exc:
    raise ValueError(f"Malformed JSON in {label} ({path}): {exc}") from exc


def sanitize_slug(raw: str) -> str:
  slug = re.sub(r"[^a-z0-9]+", "_", raw.lower()).strip("_")
  return slug[:48] or "episode"


def format_srt_tc(ms: int) -> str:
  clamped = max(0, int(ms))
  hours, rem = divmod(clamped, 3600000)
  mins, rem = divmod(rem, 60000)
  secs, millis = divmod(rem, 1000)
  return f"{hours:02d}:{mins:02d}:{secs:02d},{millis:03d}"


def format_ass_tc(ms: int) -> str:
  clamped = max(0, int(ms))
  cs_total = round(clamped / 10.0)
  hours, rem = divmod(cs_total, 360000)
  mins, rem = divmod(rem, 6000)
  secs, cs = divmod(rem, 100)
  return f"{hours}:{mins:02d}:{secs:02d}.{cs:02d}"


def escape_ass_text(text: str) -> str:
  """Escape ASS override braces and neutralize literal \\N/\\n/\\h control sequences."""
  cleaned = clean_text(text)
  cleaned = cleaned.replace("\\", "\\\u200b").replace("{", "\\{").replace("}", "\\}")
  return cleaned


def escape_ffmpeg_filter_path(path: Path) -> str:
  """Apply FFmpeg's 2-level escaping (filter option -> filtergraph) for paths."""
  raw = path.resolve().as_posix()
  # Level 1 (inside filter option value, e.g. ass=filename=...): escape \, :, '
  raw = raw.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
  # Level 2 (filtergraph avfilter_graph_parse2): escape \, ', [, ], ,, ;, space
  raw = raw.replace("\\", "\\\\").replace("'", "\\'")
  raw = raw.replace("[", "\\[").replace("]", "\\]")
  raw = raw.replace(",", "\\,").replace(";", "\\;")
  raw = raw.replace(" ", "\\ ")
  return raw


def truncate_words(text: str, max_chars: int) -> str:
  """Truncate text cleanly at a word boundary without chopping Indonesian words mid-syllable."""
  cleaned = " ".join(clean_text(text).split())
  if len(cleaned) <= max_chars:
    return cleaned
  if max_chars <= 3:
    return cleaned[:max_chars]
  cut = cleaned[:max_chars].rstrip()
  if " " in cut and len(cleaned) > max_chars and cleaned[max_chars] != " ":
    cand = cut.rsplit(" ", 1)[0].rstrip(".,;:- ")
    if cand:
      return cand
  return cut.rstrip(".,;:- ")


def parse_subtitle_sync_file(path: Path, offset_ms: int = 0) -> list[tuple[str, int, int, str]]:
  """Parse .srt or .vtt (e.g. edge-tts / Whisper output) into timed narration segments.

  Clamps minor TTS boundary overlaps (<=250ms, common in edge-tts 7.x) while rejecting
  corrupt or severely overlapping cue timelines (>250ms).
  """
  if not path.exists():
    raise FileNotFoundError(f"subtitle sync file not found: {path}")
  if not path.is_file():
    raise ValueError(f"subtitle sync file is not a regular file: {path}")
  try:
    raw_text = path.read_text(encoding="utf-8-sig")
  except UnicodeDecodeError as exc:
    raise ValueError(f"subtitle sync file ({path}) is not valid UTF-8: {exc}") from exc

  normalized = raw_text.replace("\r\n", "\n").replace("\r", "\n").strip()
  if not normalized:
    raise ValueError(f"subtitle sync file is empty: {path}")

  blocks = [b for b in re.split(r"\n[ \t]*\n+", normalized) if b.strip()]
  segments: list[tuple[str, int, int, str]] = []
  prev_end_ms = offset_ms
  seq = 0

  for block in blocks:
    lines = [ln.strip() for ln in block.split("\n") if ln.strip()]
    if not lines:
      continue
    first_up = lines[0].upper()
    if first_up.startswith("WEBVTT") or first_up.startswith(("NOTE", "STYLE", "REGION")):
      continue

    tc_idx = -1
    tc_match = None
    for idx_l, ln in enumerate(lines[:2]):
      m = SUBTITLE_TC_RE.match(ln)
      if m:
        tc_idx = idx_l
        tc_match = m
        break
    if tc_match is None:
      raise ValueError(f"Invalid SRT/VTT cue block in {path}: {lines[0]!r}")

    sh = int(tc_match.group(1) or 0)
    sm, ss, sms = int(tc_match.group(2)), int(tc_match.group(3)), int(tc_match.group(4))
    eh = int(tc_match.group(5) or 0)
    em, es, ems = int(tc_match.group(6)), int(tc_match.group(7)), int(tc_match.group(8))
    if sm >= 60 or ss >= 60 or em >= 60 or es >= 60:
      raise ValueError(f"Invalid timecode range in {path}: {lines[tc_idx]!r}")

    raw_s_ms = offset_ms + ((sh * 3600) + (sm * 60) + ss) * 1000 + sms
    raw_e_ms = offset_ms + ((eh * 3600) + (em * 60) + es) * 1000 + ems
    if raw_e_ms <= raw_s_ms:
      raise ValueError(f"Subtitle cue has non-positive duration in {path}: {lines[tc_idx]!r}")

    if raw_s_ms < prev_end_ms - 250:
      raise ValueError(
          f"Subtitle sync file overlaps previous cue by {prev_end_ms - raw_s_ms}ms (>250ms tolerance)"
      )
    s_ms = max(prev_end_ms, raw_s_ms)
    e_ms = raw_e_ms
    if e_ms <= s_ms:
      e_ms = s_ms + 250

    cue_text = " ".join(SUBTITLE_TAG_RE.sub("", ln) for ln in lines[tc_idx + 1 :])
    cue_text = " ".join(clean_text(cue_text).split())
    if not cue_text:
      continue
    seq += 1
    segments.append((f"SYNC{seq}", s_ms, e_ms, cue_text))
    prev_end_ms = e_ms

  if not segments:
    raise ValueError(f"No readable subtitle cues found in {path}")
  return segments


def verify_blueprint_doc(bp: object) -> tuple[bool, list[str]]:
  if not isinstance(bp, dict):
    return False, ["INVALID_BLUEPRINT: blueprint must be a JSON object"]
  errors: list[str] = []
  if bp.get("passed") is not True:
    errors.append(f"BLUEPRINT_NOT_PASSED: status is {bp.get('status')!r}")
  stored_digest = bp.get("blueprint_digest")
  core = {k: v for k, v in bp.items() if k != "blueprint_digest"}
  if not isinstance(stored_digest, str) or stored_digest != compute_canonical_digest(core):
    errors.append("BLUEPRINT_DIGEST_MISMATCH: blueprint was modified after plan-episode; re-run plan-episode")
  slides = bp.get("slides")
  if not isinstance(slides, list) or len(slides) == 0:
    errors.append("BLUEPRINT_MISSING_SLIDES: blueprint must contain a non-empty slides array")
  return len(errors) == 0, errors


def find_clickbait_hits(text: str) -> list[str]:
  hits: list[str] = []
  for pat in CLICKBAIT_PATTERNS:
    m = pat.search(text)
    if m:
      hits.append(m.group(0))
  return hits


def validate_epistemic_label(label: str) -> list[str]:
  cleaned = clean_text(label)
  errs: list[str] = []
  if not cleaned:
    return ["EMPTY_EPISTEMIC_LABEL"]
  low = cleaned.lower()
  if not any(low.startswith(pref) for pref in ALLOWED_EPISTEMIC_PREFIXES):
    errs.append(
        f"NON_STANDARD_EPISTEMIC_LABEL ({cleaned!r}): must start with 'Skema:', 'Ilustrasi:', "
        f"'ILUSTRASI SKEMA', 'ILUSTRASI KONSEPTUAL', or 'SKEMATIS'"
    )
  for pat in FORBIDDEN_EPISTEMIC_PATTERNS:
    if pat.search(cleaned):
      errs.append(f"MISLEADING_EPISTEMIC_LABEL ({cleaned!r}): schematic slides cannot claim real lab/microscope capture")
  return errs


def default_epistemic_label(visual_mode: str, role: str, diagram_type: str, slide_kind: str) -> str:
  if visual_mode == "hybrid_overlay":
    if slide_kind == "footage_overlay":
      return "Ilustrasi: Visual Konteks"
    return "Skema: Mekanisme Fisika & Kimia"
  if diagram_type == "caveat_summary" or role == "cta":
    return "ILUSTRASI KONSEPTUAL"
  if diagram_type in ("molecular_grid", "layers_cutaway"):
    return "SKEMATIS \u2022 TIDAK BERSKALA"
  if visual_mode == "cream_cards":
    return "ILUSTRASI KONSEPTUAL"
  return "ILUSTRASI SKEMA"


def default_diagram_type(role: str, idx: int) -> str:
  if role == "cta":
    return "caveat_summary"
  if role == "hook":
    return "metric_callout"
  if role == "proof":
    return "molecular_grid"
  if role == "pattern_interrupt":
    return "comparison_split"
  cycle = ("process_flow", "layers_cutaway", "molecular_grid", "comparison_split")
  return cycle[idx % len(cycle)]


def wrap_text_lines(text: str, max_chars: int, max_lines: int | None = None) -> list[str]:
  """Wrap text cleanly within max_chars per line, breaking long tokens safely."""
  cleaned = " ".join(clean_text(text).split())
  if not cleaned:
    return []
  raw_words = cleaned.split(" ")
  words: list[str] = []
  for w in raw_words:
    if len(w) <= max_chars:
      words.append(w)
    else:
      chunk_sz = max(1, max_chars - 1)
      pos = 0
      while pos < len(w):
        rem = len(w) - pos
        if rem <= max_chars:
          words.append(w[pos:])
          break
        words.append(w[pos : pos + chunk_sz] + "-")
        pos += chunk_sz

  lines: list[str] = []
  cur = ""
  for w in words:
    cand = w if not cur else f"{cur} {w}"
    if len(cand) <= max_chars:
      cur = cand
    else:
      if cur:
        lines.append(cur)
      cur = w
  if cur:
    lines.append(cur)

  if max_lines is not None and len(lines) > max_lines:
    trimmed = lines[:max_lines]
    if max_chars >= 4:
      last = trimmed[-1]
      if len(last) > max_chars - 3:
        cut = last[: max_chars - 3].rstrip()
        if " " in cut:
          cut = cut.rsplit(" ", 1)[0]
        last = cut
      trimmed[-1] = last.rstrip(".,;:- ") + "..."
    return trimmed
  return lines


def balance_two_lines(words: list[str], max_chars: int) -> list[str]:
  """Find a visually balanced 2-line split where both lines <= max_chars."""
  full = " ".join(words)
  if len(full) <= max_chars:
    return [full]
  best_split: list[str] | None = None
  best_diff = 10**9
  for i in range(1, len(words)):
    l1 = " ".join(words[:i])
    l2 = " ".join(words[i:])
    if len(l1) <= max_chars and len(l2) <= max_chars:
      diff = abs(len(l1) - len(l2))
      # Slightly prefer breaking after comma/clause punctuation
      if words[i - 1].endswith((",", ";", ":", "\u2014", "-")):
        diff = max(0, diff - 4)
      if diff < best_diff:
        best_diff = diff
        best_split = [l1, l2]
  if best_split is not None:
    return best_split
  return wrap_text_lines(full, max_chars)


def split_text_to_caption_cues(text: str, max_line_chars: int, max_lines: int) -> list[list[str]]:
  """Split narration text into multi-line caption cues obeying max_line_chars & max_lines."""
  cleaned = " ".join(clean_text(text).split())
  if not cleaned:
    return []

  # Break at sentence boundaries first so cues follow natural Indonesian cadence
  sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", cleaned) if s.strip()]
  cues: list[list[str]] = []

  for sent in sentences:
    wrapped_all = wrap_text_lines(sent, max_line_chars)
    if len(wrapped_all) <= max_lines:
      if max_lines == 2 and len(wrapped_all) == 2:
        tokens = " ".join(wrapped_all).split(" ")
        cues.append(balance_two_lines(tokens, max_line_chars))
      else:
        cues.append(wrapped_all)
      continue

    # Pack words greedily into cues of at most max_lines lines
    safe_words = " ".join(wrapped_all).split(" ")
    idx = 0
    while idx < len(safe_words):
      # Take as many words as fit cleanly into max_lines lines
      best_end = idx + 1
      for end in range(idx + 1, len(safe_words) + 1):
        cand_lines = wrap_text_lines(" ".join(safe_words[idx:end]), max_line_chars)
        if len(cand_lines) <= max_lines:
          best_end = end
          # Prefer breaking at clause boundary once cue already has >= 65% of 1-line capacity
          if (
              safe_words[end - 1].endswith((",", ";", ":"))
              and len(" ".join(safe_words[idx:end])) >= max(14, int(max_line_chars * 0.9))
              and end < len(safe_words)
          ):
            break
        else:
          break
      chunk_words = safe_words[idx:best_end]
      if max_lines == 2:
        chunk_lines = balance_two_lines(chunk_words, max_line_chars)
        if len(chunk_lines) > max_lines:
          chunk_lines = wrap_text_lines(" ".join(chunk_words), max_line_chars)
      else:
        chunk_lines = wrap_text_lines(" ".join(chunk_words), max_line_chars)
      cues.append(chunk_lines)
      idx = best_end

  return cues


def detect_sandbox_tools() -> dict:
  """Probe external Cue Ubuntu sandbox binaries without executing untrusted commands."""
  ffmpeg_bin = shutil.which("ffmpeg")
  ffprobe_bin = shutil.which("ffprobe")
  rsvg_bin = shutil.which("rsvg-convert")
  edge_tts_bin = shutil.which("edge-tts")

  browser_bin = None
  for cand in ("chromium", "chromium-browser", "google-chrome", "chrome", "msedge"):
    found = shutil.which(cand)
    if found:
      browser_bin = found
      break

  fonts_available: list[str] = []
  fc_list = shutil.which("fc-list")
  if fc_list:
    try:
      proc = subprocess.run(
          [fc_list, ":", "family"],
          capture_output=True,
          text=True,
          timeout=5,
          check=False,
      )
      if proc.returncode == 0:
        families = {ln.strip() for ln in proc.stdout.splitlines() if ln.strip()}
        for target in ("Inter", "Noto Sans", "Liberation Sans", "DejaVu Sans", "Arial"):
          if any(target.lower() in fam.lower() for fam in families):
            fonts_available.append(target)
    except (OSError, subprocess.SubprocessError):
      pass

  rasterizer = "rsvg-convert" if rsvg_bin else ("chromium" if browser_bin else None)
  return {
      "ffmpeg": ffmpeg_bin,
      "ffprobe": ffprobe_bin,
      "rsvg_convert": rsvg_bin,
      "browser_headless": browser_bin,
      "edge_tts": edge_tts_bin,
      "preferred_rasterizer": rasterizer,
      "fonts_detected": fonts_available,
      "can_rasterize_svg": rasterizer is not None,
      "can_render_mp4": bool(ffmpeg_bin and rasterizer),
      "can_synthesize_tts": bool(edge_tts_bin),
      "ubuntu_install_hints": {
          "ffmpeg_and_rsvg": "sudo apt-get update && sudo apt-get install -y ffmpeg librsvg2-bin fonts-noto-core fonts-dejavu-core",
          "edge_tts": "pip install --user edge-tts",
      },
  }


def cmd_doctor(args: argparse.Namespace) -> int:
  out_path = Path(args.output)
  try:
    tools = detect_sandbox_tools()
    missing_req: list[str] = []
    if args.require_render_tools:
      if not tools["ffmpeg"]:
        missing_req.append("ffmpeg")
      if not tools["can_rasterize_svg"]:
        missing_req.append("rsvg-convert_or_chromium")
    passed = len(missing_req) == 0
    report = {
        "schema_version": "1.0",
        "platform": "cue-by-manus",
        "skill": "cue-creator-science-shorts",
        "checked_at": parse_now_iso(args.now_iso).isoformat(),
        "passed": passed,
        "status": "SANDBOX_READY" if passed else "SANDBOX_MISSING_RENDER_TOOLS",
        "require_render_tools": bool(args.require_render_tools),
        "missing_required_tools": missing_req,
        "tools": tools,
    }
    write_json(out_path, report)
  except (OSError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  print(
      f"{report['status']}: ffmpeg={bool(tools['ffmpeg'])}, "
      f"rasterizer={tools['preferred_rasterizer']}, edge_tts={bool(tools['edge_tts'])} -> {out_path}"
  )
  return 0 if passed else 2


def build_gen2_description(
    mechanism_summary: str,
    scope_boundary: str,
    sources: list[dict],
    hashtags: list[str],
    sponsored: bool = False,
    sponsor_name: str = "",
) -> str:
  """Assemble the converged @BukuCatatanLM Gen 2 3-block YouTube Shorts description."""
  blocks: list[str] = []
  if sponsored:
    sponsor_lbl = sponsor_name.strip() or "mitra resmi"
    blocks.append(f"Paid partnership with {sponsor_lbl} (#ad).")

  blocks.append(clean_text(mechanism_summary))

  disclaimer = (
      f"Catatan & batas cakupan: {clean_text(scope_boundary)} "
      "Visual skematis pada video ini bersifat ilustratif untuk membantu memahami mekanisme, "
      "bukan rekaman mikroskop atau hasil uji laboratorium langsung."
  )
  blocks.append(disclaimer)

  ref_lines = ["Referensi:"]
  for src in sources:
    citation = clean_text(str(src.get("citation") or src.get("title") or src.get("claim_id") or "Studi rujukan"))
    url = clean_text(str(src.get("url") or src.get("source_url") or ""))
    if url:
      ref_lines.append(f"- {citation} ({url})")
    else:
      ref_lines.append(f"- {citation}")
  if hashtags:
    ref_lines.append("")
    ref_lines.append(" ".join(hashtags))
  blocks.append("\n".join(ref_lines))
  return "\n\n".join(blocks)


def cmd_plan_episode(args: argparse.Namespace) -> int:
  out_path = Path(args.output)
  md_out = Path(args.markdown_output) if args.markdown_output else None
  script_path = Path(args.script_file) if args.script_file else None
  audit_path = Path(args.audit_file) if args.audit_file else None
  brief_path = Path(args.research_brief) if args.research_brief else None
  spec_path = Path(args.episode_spec) if args.episode_spec else None

  checks: list[tuple[str, Path]] = [("--output", out_path)]
  output_checks: list[tuple[str, Path]] = [("--output", out_path)]
  if md_out is not None:
    checks.append(("--markdown-output", md_out))
    output_checks.append(("--markdown-output", md_out))
  if script_path is not None:
    checks.append(("--script-file", script_path))
  if audit_path is not None:
    checks.append(("--audit-file", audit_path))
  if brief_path is not None:
    checks.append(("--research-brief", brief_path))
  if spec_path is not None:
    checks.append(("--episode-spec", spec_path))

  try:
    ensure_distinct_paths(checks)
    ensure_writable_file_paths(output_checks)
    if script_path is None and spec_path is None:
      raise ValueError("must provide --script-file, --episode-spec, or both")
    now_dt = parse_now_iso(args.now_iso)
    wpm = int(parse_finite_float(args.wpm, "--wpm", 80.0, 220.0))

    script_doc = read_json(script_path, "script file") if script_path else None
    audit_doc = read_json(audit_path, "script audit report") if audit_path else None
    brief_doc = read_json(brief_path, "research brief") if brief_path else None
    spec_doc = read_json(spec_path, "episode spec") if spec_path else {}

    if script_doc is not None and not isinstance(script_doc, dict):
      raise TypeError("script file must be a JSON object")
    if audit_doc is not None and not isinstance(audit_doc, dict):
      raise TypeError("script audit report must be a JSON object")
    if brief_doc is not None and not isinstance(brief_doc, dict):
      raise TypeError("research brief must be a JSON object")
    if not isinstance(spec_doc, dict):
      raise TypeError("episode spec must be a JSON object")
  except (OSError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  blocking_errors: list[str] = []
  warnings: list[str] = []

  # 1. Verify Hop 2 script audit tamper digest when both --script-file and --audit-file are supplied
  if audit_doc is not None:
    if script_doc is None:
      print("Error: --audit-file requires --script-file", file=sys.stderr)
      return 1
    if audit_doc.get("passed") is not True:
      blocking_errors.append("SCRIPT_AUDIT_NOT_PASSED: Hop 2 script audit report did not pass")
    s_id = str(script_doc.get("script_id", "")).strip()
    a_id = str(audit_doc.get("script_id", "")).strip()
    if not s_id or s_id != a_id:
      blocking_errors.append(f"SCRIPT_ID_MISMATCH: script {s_id!r} != audit {a_id!r}")
    if audit_doc.get("script_digest") != compute_canonical_digest(script_doc):
      blocking_errors.append("SCRIPT_MODIFIED_SINCE_AUDIT: script_draft.json changed after audit-script")

  # 2. Resolve visual mode, accent theme, format tier, branding
  try:
    visual_mode = clean_text(args.visual_mode) if args.visual_mode is not None else opt_str(spec_doc, "visual_mode", "dark_blueprint", "episode_spec.visual_mode")
    accent_theme = opt_str(spec_doc, "accent_theme", "teal", "episode_spec.accent_theme").lower()
    format_tier = (clean_text(args.format_tier) if args.format_tier is not None else opt_str(spec_doc, "format_tier", "auto", "episode_spec.format_tier")).lower()
    channel_handle = clean_text(args.channel_handle) if args.channel_handle is not None else opt_str(spec_doc, "channel_handle", DEFAULT_CHANNEL_HANDLE, "episode_spec.channel_handle")
    watermark = clean_text(args.watermark) if args.watermark is not None else opt_str(spec_doc, "watermark", DEFAULT_WATERMARK, "episode_spec.watermark")
    base_src = script_doc if script_doc is not None else spec_doc
    episode_id = opt_str(spec_doc, "episode_id", "", "episode_spec.episode_id") or opt_str(base_src, "script_id", "", "script_id")
    title = opt_str(spec_doc, "title", "", "episode_spec.title") or opt_str(base_src, "title", "", "title")
    scope_boundary = opt_str(spec_doc, "scope_boundary", "", "episode_spec.scope_boundary")
  except TypeError as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  if visual_mode not in VISUAL_MODES:
    print(f"Error: visual_mode must be one of {sorted(VISUAL_MODES)}, got {visual_mode!r}", file=sys.stderr)
    return 1
  if accent_theme not in ACCENT_THEMES:
    print(f"Error: accent_theme must be one of {sorted(ACCENT_THEMES)}, got {accent_theme!r}", file=sys.stderr)
    return 1
  if format_tier not in FORMAT_TIERS:
    print(f"Error: format_tier must be one of {sorted(FORMAT_TIERS)}, got {format_tier!r}", file=sys.stderr)
    return 1
  if not channel_handle:
    print("Error: channel_handle must be non-empty", file=sys.stderr)
    return 1
  if not watermark:
    blocking_errors.append("MISSING_WATERMARK: channel watermark (e.g. //BukuCatatanLM) must be non-empty")

  # 3. Validate title & episode_id
  if not episode_id:
    episode_id = f"ep_{sanitize_slug(title or 'science_short')}"
  if not title:
    print("Error: missing non-empty 'title' in script file or episode spec", file=sys.stderr)
    return 1

  if len(title) > 100:
    blocking_errors.append(f"TITLE_EXCEEDS_YOUTUBE_CAP: {len(title)} chars > 100")
  elif len(title) > 60:
    warnings.append(f"TITLE_MOBILE_TRUNCATION_RISK: {len(title)} chars > ideal 60")

  title_clickbait = find_clickbait_hits(title)
  if title_clickbait:
    blocking_errors.append(f"CLICKBAIT_TITLE_BLOCKED: {', '.join(title_clickbait)}")
  if QUESTION_TITLE_RE.search(title) is None:
    warnings.append(
        "TITLE_PATTERN_ADVISORY: top @BukuCatatanLM Shorts use curiosity-question framing ('Kenapa ...?')"
    )

  # Cadence check for calm Indonesian narration
  if not (105 <= wpm <= 151):
    blocking_errors.append(
        f"CADENCE_WPM_OUT_OF_CHANNEL_RANGE: wpm={wpm} outside @BukuCatatanLM calm Indonesian range [105, 151]"
    )
  elif not (115 <= wpm <= 145):
    warnings.append(f"CADENCE_WPM_ADVISORY: wpm={wpm} slightly outside ideal calm window [115, 145]")

  # Sections: merge script_doc.sections with optional spec_doc.slide_overrides or standalone spec_doc.sections
  raw_sections = script_doc.get("sections") if script_doc is not None else spec_doc.get("sections")
  if not isinstance(raw_sections, list) or len(raw_sections) == 0:
    print("Error: missing non-empty 'sections' array in script file or episode spec", file=sys.stderr)
    return 1

  slide_overrides_raw = spec_doc.get("slide_overrides", {})
  if not isinstance(slide_overrides_raw, dict):
    print("Error: episode_spec.slide_overrides must be a JSON object keyed by section id", file=sys.stderr)
    return 1

  # 4. Collect and validate peer-reviewed / scientific sources
  sources: list[dict] = []
  seen_urls: set[str] = set()
  if brief_doc is not None:
    if brief_doc.get("status") != "READY_FOR_SCRIPTING":
      blocking_errors.append(
          f"RESEARCH_BRIEF_NOT_READY: brief status is {brief_doc.get('status')!r}, expected 'READY_FOR_SCRIPTING'"
      )
    raw_vc = brief_doc.get("verified_claims", [])
    if not isinstance(raw_vc, list):
      print("Error: research brief 'verified_claims' must be a JSON array", file=sys.stderr)
      return 1
    for idx_c, c in enumerate(raw_vc):
      if not isinstance(c, dict):
        continue
      try:
        u = opt_str(c, "source_url", "", f"verified_claims[{idx_c}].source_url")
        tier = opt_str(c, "source_tier", "", f"verified_claims[{idx_c}].source_tier").lower()
        cid_s = opt_str(c, "claim_id", "", f"verified_claims[{idx_c}].claim_id")
        cit_s = opt_str(c, "quote_or_stat", "", f"verified_claims[{idx_c}].quote_or_stat") or opt_str(c, "claim", "", f"verified_claims[{idx_c}].claim")
      except TypeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
      if tier not in ("primary", "reputable"):
        blocking_errors.append(
            f"NON_SCIENTIFIC_SOURCE_TIER[{cid_s or '?'}]: source_tier={tier!r} (expected primary/reputable)"
        )
      if not is_valid_http_url(u):
        blocking_errors.append(f"INVALID_SOURCE_URL[{cid_s or '?'}]: {u!r}")
        continue
      if u not in seen_urls:
        seen_urls.add(u)
        sources.append({
            "claim_id": cid_s,
            "citation": cit_s,
            "url": u,
            "source_tier": tier,
        })

  spec_sources = spec_doc.get("sources", [])
  if not isinstance(spec_sources, list):
    print("Error: episode_spec.sources must be a JSON array", file=sys.stderr)
    return 1
  for idx_s, s_item in enumerate(spec_sources):
    if not isinstance(s_item, dict):
      print(f"Error: episode_spec.sources[{idx_s}] must be a JSON object", file=sys.stderr)
      return 1
    try:
      u = opt_str(s_item, "url", "", f"sources[{idx_s}].url") or opt_str(s_item, "source_url", "", f"sources[{idx_s}].source_url")
      cit = opt_str(s_item, "citation", "", f"sources[{idx_s}].citation") or opt_str(s_item, "title", "", f"sources[{idx_s}].title")
      tier = opt_str(s_item, "source_tier", "primary", f"sources[{idx_s}].source_tier").lower()
      cid_s = opt_str(s_item, "claim_id", f"REF-{idx_s + 1:02d}", f"sources[{idx_s}].claim_id")
    except TypeError as exc:
      print(f"Error: {exc}", file=sys.stderr)
      return 1
    if tier not in ("primary", "reputable"):
      blocking_errors.append(f"NON_SCIENTIFIC_SOURCE_TIER[spec_{idx_s}]: tier={tier!r}")
    if not is_valid_http_url(u):
      blocking_errors.append(f"INVALID_SOURCE_URL[spec_{idx_s}]: {u!r}")
      continue
    if not cit:
      blocking_errors.append(f"MISSING_SOURCE_CITATION[spec_{idx_s}]: citation/title is empty")
      continue
    if u not in seen_urls:
      seen_urls.add(u)
      sources.append({
          "claim_id": cid_s,
          "citation": cit,
          "url": u,
          "source_tier": tier,
      })

  if not sources:
    blocking_errors.append(
        "MISSING_SCIENTIFIC_SOURCES: @BukuCatatanLM episodes require at least 1 peer-reviewed/primary source URL"
    )

  # 5. Epistemic scope boundary check
  if not scope_boundary:
    blocking_errors.append(
        "MISSING_SCOPE_BOUNDARY: episode_spec.scope_boundary is required for @BukuCatatanLM anti-clickbait honesty"
    )

  # 6. Cover & outro card timing
  raw_inc_cover = spec_doc.get("include_cover_card", True)
  raw_inc_outro = spec_doc.get("include_outro_card", True)
  if not isinstance(raw_inc_cover, bool):
    print("Error: episode_spec.include_cover_card must be a JSON boolean", file=sys.stderr)
    return 1
  if not isinstance(raw_inc_outro, bool):
    print("Error: episode_spec.include_outro_card must be a JSON boolean", file=sys.stderr)
    return 1
  include_cover_card = raw_inc_cover
  raw_cover_dur = spec_doc.get("cover_intro_secs", 0.0)
  include_outro_card = raw_inc_outro
  raw_outro_dur = spec_doc.get("outro_duration_secs", 2.5 if include_outro_card else 0.0)
  try:
    cover_intro_secs = parse_finite_float(raw_cover_dur, "cover_intro_secs", 0.0, 2.5) if include_cover_card else 0.0
    outro_duration_secs = parse_finite_float(raw_outro_dur, "outro_duration_secs", 0.0, 5.0) if include_outro_card else 0.0
  except ValueError as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  # 7. Build timed visual slides from sections
  slides: list[dict] = []
  seen_sids: set[str] = set()
  cursor_sec = round(cover_intro_secs, 3)
  total_words = 0
  footage_slide_count = 0

  for idx, sec in enumerate(raw_sections):
    if not isinstance(sec, dict):
      print(f"Error: sections[{idx}] must be a JSON object", file=sys.stderr)
      return 1
    try:
      sid = opt_str(sec, "id", f"S{idx + 1}", f"sections[{idx}].id")
      role = opt_str(sec, "role", "body", f"sections[{idx}].role").lower()
      narration = opt_str(sec, "narration", "", f"sections[{idx}].narration")
    except TypeError as exc:
      print(f"Error: {exc}", file=sys.stderr)
      return 1
    if not sid or sid in seen_sids:
      print(f"Error: invalid or duplicate section id {sid!r}", file=sys.stderr)
      return 1
    seen_sids.add(sid)

    if not narration or count_words(narration) == 0:
      print(f"Error: sections[{idx}] ({sid}) missing spoken narration text", file=sys.stderr)
      return 1

    cb_hits = find_clickbait_hits(narration)
    if cb_hits:
      blocking_errors.append(f"CLICKBAIT_NARRATION_BLOCKED[{sid}]: {', '.join(cb_hits)}")

    override = slide_overrides_raw.get(sid, {})
    if not isinstance(override, dict):
      print(f"Error: slide_overrides[{sid!r}] must be a JSON object", file=sys.stderr)
      return 1

    words = count_words(narration)
    total_words += words
    custom_dur = override.get("duration_secs", sec.get("duration_secs"))
    if custom_dur is not None:
      try:
        dur_secs = round(parse_finite_float(custom_dur, f"sections[{sid}].duration_secs", 1.0, 30.0), 3)
      except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    else:
      dur_secs = round((words / float(wpm)) * 60.0, 3)
      dur_secs = max(1.8, dur_secs)

    start_sec = round(cursor_sec, 3)
    end_sec = round(start_sec + dur_secs, 3)
    cursor_sec = end_sec

    try:
      slide_kind = (
          opt_str(override, "slide_kind", "", f"slide_overrides[{sid}].slide_kind")
          or opt_str(sec, "slide_kind", "", f"sections[{idx}].slide_kind")
      ).lower()
      bg_media = (
          opt_str(override, "background_media", "", f"slide_overrides[{sid}].background_media")
          or opt_str(sec, "background_media", "", f"sections[{idx}].background_media")
      )
      diagram_type = (
          opt_str(override, "diagram_type", "", f"slide_overrides[{sid}].diagram_type")
          or opt_str(sec, "diagram_type", "", f"sections[{idx}].diagram_type")
          or default_diagram_type(role, idx)
      ).lower()
      ov_ep = opt_str(override, "epistemic_label", "", f"slide_overrides[{sid}].epistemic_label")
      sec_ep = opt_str(sec, "epistemic_label", "", f"sections[{idx}].epistemic_label")
      headline = (
          opt_str(override, "headline", "", f"slide_overrides[{sid}].headline")
          or opt_str(sec, "on_screen_text", "", f"sections[{idx}].on_screen_text")
          or opt_str(sec, "headline", "", f"sections[{idx}].headline")
          or title
      )
      visual_cue = (
          opt_str(override, "visual_cue", "", f"slide_overrides[{sid}].visual_cue")
          or opt_str(sec, "visual_cue", "", f"sections[{idx}].visual_cue")
      )
    except TypeError as exc:
      print(f"Error: {exc}", file=sys.stderr)
      return 1

    if visual_mode == "hybrid_overlay":
      if not slide_kind:
        slide_kind = "footage_overlay" if bg_media else "vector_cutaway"
      if slide_kind not in HYBRID_SLIDE_KINDS:
        print(f"Error: slide_kind for {sid} must be one of {sorted(HYBRID_SLIDE_KINDS)}", file=sys.stderr)
        return 1
      if slide_kind == "footage_overlay":
        footage_slide_count += 1
    else:
      slide_kind = "vector_slide"

    if slide_kind == "footage_overlay" and not bg_media:
      blocking_errors.append(
          f"MISSING_HYBRID_BACKGROUND_MEDIA[{sid}]: footage_overlay slide requires 'background_media' path"
      )
    if bg_media and HEADER_INJECTION_RE.search(bg_media):
      print(f"Error: background_media for {sid} contains illegal newline/NUL characters", file=sys.stderr)
      return 1

    if diagram_type not in DIAGRAM_TYPES:
      print(
          f"Error: diagram_type for {sid} must be one of {sorted(DIAGRAM_TYPES)}, got {diagram_type!r}",
          file=sys.stderr,
      )
      return 1

    epistemic_label = ov_ep or sec_ep or default_epistemic_label(visual_mode, role, diagram_type, slide_kind)
    for ep_err in validate_epistemic_label(epistemic_label):
      blocking_errors.append(f"{ep_err}[{sid}]")

    diagram_data = override.get("diagram_data", sec.get("diagram_data", {}))
    if not isinstance(diagram_data, dict):
      print(f"Error: diagram_data for {sid} must be a JSON object", file=sys.stderr)
      return 1

    cited_ids = sec.get("cited_claim_ids", [])
    if not isinstance(cited_ids, list) or not all(isinstance(c, str) for c in cited_ids):
      print(f"Error: sections[{idx}].cited_claim_ids must be a JSON array of strings", file=sys.stderr)
      return 1

    slides.append({
        "slide_index": idx + 1,
        "section_id": sid,
        "role": role,
        "slide_kind": slide_kind,
        "start_sec": start_sec,
        "end_sec": end_sec,
        "duration_secs": dur_secs,
        "words": words,
        "narration": narration,
        "headline": headline,
        "visual_cue": visual_cue,
        "epistemic_label": epistemic_label,
        "diagram_type": diagram_type,
        "diagram_data": diagram_data,
        "background_media": bg_media,
        "cited_claim_ids": [c.strip() for c in cited_ids if c.strip()],
    })

  if visual_mode == "hybrid_overlay" and footage_slide_count == 0:
    warnings.append(
        "HYBRID_NO_FOOTAGE_SLIDES: visual_mode is hybrid_overlay but all slides are vector_cutaway"
    )

  spoken_duration_secs = round(cursor_sec - cover_intro_secs, 3)
  total_duration_secs = round(cursor_sec + outro_duration_secs, 3)

  # 8. Format tier detection & Shorts duration guardrails
  resolved_tier = format_tier
  if resolved_tier == "auto":
    resolved_tier = "compact" if total_words <= 83 and total_duration_secs <= 44.0 else "deep"

  if total_words < 25:
    blocking_errors.append(f"SCRIPT_TOO_SHORT: {total_words} words < 25 minimum for a science explainer")
  if total_duration_secs > 60.0:
    blocking_errors.append(
        f"SHORTS_DURATION_EXCEEDS_60S: total planned runtime {total_duration_secs:.1f}s > 60.0s YouTube Shorts limit"
    )
  elif total_duration_secs < 15.0:
    blocking_errors.append(
        f"SHORTS_DURATION_TOO_SHORT: total planned runtime {total_duration_secs:.1f}s < 15.0s minimum"
    )

  if resolved_tier == "compact":
    if not (68 <= total_words <= 80):
      warnings.append(f"COMPACT_WORD_WINDOW_ADVISORY: {total_words} words (channel compact sweet spot is 68-80 words)")
    if not (32.0 <= total_duration_secs <= 39.0):
      warnings.append(
          f"COMPACT_DURATION_ADVISORY: {total_duration_secs:.1f}s (channel compact sweet spot is 32-39s)"
      )
  else:
    if not (86 <= total_words <= 112):
      warnings.append(f"DEEP_WORD_WINDOW_ADVISORY: {total_words} words (channel deep sweet spot is 86-112 words)")
    if not (50.0 <= total_duration_secs <= 60.0):
      warnings.append(f"DEEP_DURATION_ADVISORY: {total_duration_secs:.1f}s (channel deep sweet spot is 50-60s)")

  # 9. Hashtags, SEO keywords & Gen 2 YouTube description
  raw_hashtags = spec_doc.get("hashtags", ["#SainsSehariHari", "#BukuCatatanLM"])
  if not isinstance(raw_hashtags, list) or not all(isinstance(h, str) for h in raw_hashtags):
    print("Error: episode_spec.hashtags must be a JSON array of strings", file=sys.stderr)
    return 1
  hashtags: list[str] = []
  seen_tags: set[str] = set()
  for h in raw_hashtags:
    hc = clean_text(h)
    if not hc:
      continue
    if not hc.startswith("#"):
      hc = "#" + hc
    if not HASHTAG_RE.match(hc):
      blocking_errors.append(f"INVALID_HASHTAG: {hc!r}")
      continue
    if hc.lower() not in seen_tags:
      seen_tags.add(hc.lower())
      hashtags.append(hc)
  if "#bukucatatanlm" not in seen_tags and len(hashtags) < 5:
    hashtags.append("#BukuCatatanLM")
  if len(hashtags) > 5:
    blocking_errors.append(f"TOO_MANY_HASHTAGS: {len(hashtags)} > 5 YouTube Shorts ProQ limit")
  elif len(hashtags) > 3:
    warnings.append(f"HASHTAG_COUNT_ADVISORY: {len(hashtags)} hashtags (channel Gen 2 standard is 2-3)")

  raw_keywords = spec_doc.get("keywords", [])
  if not isinstance(raw_keywords, list) or not all(isinstance(k, str) for k in raw_keywords):
    print("Error: episode_spec.keywords must be a JSON array of strings", file=sys.stderr)
    return 1
  keywords = [clean_text(k) for k in raw_keywords if clean_text(k)]
  if not keywords:
    # Derive sensible deduplicated Indonesian starter keywords from title tokens if omitted
    title_toks = list(dict.fromkeys(t for t in WORD_RE.findall(title.lower()) if len(t) >= 4))[:4]
    keywords = list(dict.fromkeys([
        "sains sehari hari",
        "penjelasan ilmiah",
        "buku catatan lm",
        "edukasi sains indonesia",
        "fakta sains",
        "sains dapur",
        "mekanisme sains",
        *title_toks,
    ]))[:9]
  if not (8 <= len(keywords) <= 11):
    warnings.append(f"SEO_KEYWORDS_ADVISORY: {len(keywords)} keywords (channel Gen 2 standard is 8-11)")
  if len(",".join(keywords)) > 500:
    blocking_errors.append("SEO_KEYWORDS_EXCEED_500_CHARS: YouTube tag list exceeds 500 characters")

  try:
    mechanism_summary = opt_str(spec_doc, "mechanism_summary", "", "episode_spec.mechanism_summary") or slides[0]["narration"]
    cover_title = (opt_str(spec_doc, "cover_title", "", "episode_spec.cover_title") or title).upper()
    cover_kicker = (opt_str(spec_doc, "cover_kicker", "", "episode_spec.cover_kicker") or "SAINS SEHARI-HARI").upper()
    outro_prompt = (
        opt_str(spec_doc, "outro_prompt", "", "episode_spec.outro_prompt")
        or "Tulis fenomena sehari-hari lain yang ingin dibedah di kolom komentar."
    )
    tts_voice = opt_str(spec_doc, "tts_voice", "", "episode_spec.tts_voice") or DEFAULT_TTS_VOICE
    tts_rate = opt_str(spec_doc, "tts_rate", "", "episode_spec.tts_rate") or DEFAULT_TTS_RATE
  except TypeError as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  if not TTS_VOICE_RE.match(tts_voice):
    print(f"Error: episode_spec.tts_voice must be a valid voice name (e.g. 'id-ID-ArdiNeural'), got {tts_voice!r}", file=sys.stderr)
    return 1
  if not TTS_RATE_RE.match(tts_rate):
    print(f"Error: episode_spec.tts_rate must include '+' or '-' sign (e.g. '-6%' or '+0%'), got {tts_rate!r}", file=sys.stderr)
    return 1

  gen2_description = build_gen2_description(
      mechanism_summary=mechanism_summary,
      scope_boundary=scope_boundary,
      sources=sources,
      hashtags=hashtags,
  )
  if len(gen2_description) > 5000:
    blocking_errors.append(
        f"DESCRIPTION_EXCEEDS_YOUTUBE_CAP: {len(gen2_description)} chars > 5000 YouTube Shorts ProQ limit"
    )

  passed = len(blocking_errors) == 0
  blueprint_core = {
      "schema_version": "1.0",
      "platform": "cue-by-manus",
      "skill": "cue-creator-science-shorts",
      "created_at": now_dt.isoformat(),
      "passed": passed,
      "status": "EPISODE_PLAN_READY" if passed else "EPISODE_PLAN_BLOCKED",
      "episode_id": episode_id,
      "title": title,
      "channel": {
          "handle": channel_handle,
          "watermark": watermark,
          "category": "Education",
          "language": "id",
          "recommended_publish_slot_wib": "20:00 WIB (13:00 UTC)",
      },
      "production_spec": {
          "width": CANVAS_WIDTH,
          "height": CANVAS_HEIGHT,
          "aspect_ratio": "9:16",
          "fps": DEFAULT_FPS,
          "visual_mode": visual_mode,
          "accent_theme": accent_theme,
          "format_tier": resolved_tier,
          "wpm": wpm,
          "target_lufs": DEFAULT_TARGET_LUFS,
          "tts_voice": tts_voice,
          "tts_rate": tts_rate,
          "safe_zone": {
              "caption_top_pct": SAFE_CAPTION_TOP_PCT,
              "caption_bottom_pct": SAFE_CAPTION_BOTTOM_PCT,
              "caption_top_px": SAFE_CAPTION_TOP_PX,
              "caption_bottom_px": SAFE_CAPTION_BOTTOM_PX,
              "margin_left_px": SAFE_MARGIN_LEFT_PX,
              "margin_right_px": SAFE_MARGIN_RIGHT_PX,
              "ass_margin_v_px": SAFE_ASS_MARGIN_V_PX,
              "max_line_chars": 28,
              "max_lines": 2,
              "max_cps": 22.0,
          },
      },
      "timing": {
          "total_words": total_words,
          "cover_intro_secs": cover_intro_secs,
          "spoken_duration_secs": spoken_duration_secs,
          "outro_duration_secs": outro_duration_secs,
          "total_duration_secs": total_duration_secs,
      },
      "cover_card": {
          "enabled": include_cover_card,
          "intro_secs": cover_intro_secs,
          "kicker": cover_kicker,
          "title": cover_title,
      },
      "outro_card": {
          "enabled": include_outro_card,
          "duration_secs": outro_duration_secs,
          "prompt": outro_prompt,
      },
      "epistemic": {
          "scope_boundary": scope_boundary,
          "source_count": len(sources),
          "sources": sources,
      },
      "youtube_metadata": {
          "title": title,
          "category": "Education",
          "language": "id",
          "mechanism_summary": mechanism_summary,
          "description": gen2_description,
          "hashtags": hashtags,
          "keywords": keywords,
      },
      "slides": slides,
      "blocking_error_count": len(blocking_errors),
      "warning_count": len(warnings),
      "blocking_errors": blocking_errors,
      "warnings": warnings,
  }
  blueprint = dict(blueprint_core)
  blueprint["blueprint_digest"] = compute_canonical_digest(blueprint_core)
  write_json(out_path, blueprint)

  if md_out is not None:
    md_lines = [
        f"# @BukuCatatanLM Production Blueprint: {title}",
        (
            f"_Episode: `{episode_id}` | Mode: `{visual_mode}` | Tier: `{resolved_tier}` | "
            f"Words: `{total_words}` @ `{wpm} WPM` | Total Runtime: `{total_duration_secs:.1f}s`_"
        ),
        "",
        "## Visual & Epistemic Storyboard",
        "| Slide | Time (s) | Kind | Diagram | Epistemic Label | Headline | Narration |",
        "|---|---|---|---|---|---|---|",
    ]
    for sl in slides:
      nar_cell = " ".join(sl["narration"].replace("|", "\\|").splitlines())
      hl_cell = " ".join(sl["headline"].replace("|", "\\|").splitlines())
      md_lines.append(
          f"| {sl['slide_index']} (`{sl['section_id']}`) | `{sl['start_sec']:.1f}-{sl['end_sec']:.1f}s` | "
          f"`{sl['slide_kind']}` | `{sl['diagram_type']}` | `{sl['epistemic_label']}` | {hl_cell} | {nar_cell} |"
      )
    md_lines.extend([
        "",
        "## Converged Gen 2 YouTube Description",
        "```text",
        gen2_description,
        "```",
        "",
        f"**SEO Keywords ({len(keywords)}):** {', '.join(keywords)}",
        "",
    ])
    write_text_atomic(md_out, "\n".join(md_lines))

  print(
      f"{blueprint['status']}: mode={visual_mode}, tier={resolved_tier}, "
      f"words={total_words}, runtime={total_duration_secs:.1f}s, "
      f"errors={len(blocking_errors)}, warnings={len(warnings)} -> {out_path}"
  )
  return 0 if passed else 2


def allocate_cue_durations(
    cue_char_counts: list[int],
    start_ms: int,
    end_ms: int,
    max_cps: float,
) -> tuple[list[tuple[int, int]], list[str]]:
  """Allocate non-overlapping ms intervals for cues inside [start_ms, end_ms] respecting max_cps."""
  errors: list[str] = []
  total_ms = end_ms - start_ms
  if total_ms <= 0 or not cue_char_counts:
    return [], ["INVALID_SECTION_DURATION"]

  # Leave tiny headroom (0.15 CPS) so round(chars / dur_secs, 2) stays strictly <= max_cps
  safe_cps = max(1.0, max_cps - 0.15)
  mins = [max(450, math.ceil((c / safe_cps) * 1000.0)) for c in cue_char_counts]
  sum_mins = sum(mins)

  if sum_mins > total_ms:
    # Even if compressed to minimum durations, total exceeds section window -> check hard CPS
    weights = [max(1, c) for c in cue_char_counts]
    w_sum = sum(weights)
    durs = [max(1, round(total_ms * (w / w_sum))) for w in weights]
    diff = total_ms - sum(durs)
    durs[-1] = max(1, durs[-1] + diff)
    intervals: list[tuple[int, int]] = []
    cur = start_ms
    for idx, (c_len, dur) in enumerate(zip(cue_char_counts, durs, strict=True)):
      c_end = end_ms if idx == len(durs) - 1 else min(end_ms, cur + dur)
      intervals.append((cur, c_end))
      if c_end <= cur:
        errors.append(f"ZERO_DURATION_CUE: cue #{idx + 1} collapsed to {c_end - cur}ms")
      else:
        actual_cps = round(c_len / ((c_end - cur) / 1000.0), 2)
        if actual_cps > max_cps:
          errors.append(f"CPS_EXCEEDED: {actual_cps} > {max_cps} ({c_len} chars in {(c_end - cur) / 1000.0:.2f}s)")
      cur = c_end
    return intervals, errors

  slack = total_ms - sum_mins
  weights = [max(1, c) for c in cue_char_counts]
  w_sum = sum(weights)
  extras_raw = [slack * (w / w_sum) for w in weights]
  extras = [math.floor(x) for x in extras_raw]
  rem = slack - sum(extras)
  order = sorted(range(len(extras)), key=lambda i: (-(extras_raw[i] - extras[i]), i))
  for i in range(rem):
    extras[order[i]] += 1

  durs = [m + e for m, e in zip(mins, extras, strict=True)]
  intervals = []
  cur = start_ms
  for idx, dur in enumerate(durs):
    c_end = end_ms if idx == len(durs) - 1 else cur + dur
    intervals.append((cur, c_end))
    cur = c_end
  return intervals, errors


def build_ass_document(
    cues: list[dict],
    visual_mode: str,
    accent_theme: str,
    font_name: str = DEFAULT_SUBTITLE_FONT,
) -> str:
  """Generate 1080x1920 .ass subtitle script locked strictly inside y=74%-85% Shorts safe zone."""
  safe_font = clean_text(font_name).replace(",", "") or DEFAULT_SUBTITLE_FONT
  if visual_mode == "cream_cards":
    # Dark pill box with warm cream text matching @BukuCatatanLM cream-card Shorts
    primary = "&H00E8F4F8"  # #f8f4e8 in ASS &HAABBGGRR
    outline_col = "&H182B2414" if accent_theme == "teal" else "&H18192418"
    back_col = outline_col
    border_style = 3
    outline_w = 14
    shadow = 0
    font_size = 48
  elif visual_mode == "hybrid_overlay":
    primary = "&H00FFFFFF"
    outline_col = "&H001C1309"
    back_col = "&H80000000"
    border_style = 1
    outline_w = 4
    shadow = 2
    font_size = 50
  else:
    primary = "&H00FCFAF8"  # #f8fafc
    outline_col = "&H00231608"  # #081623
    back_col = "&H70231608"
    border_style = 1
    outline_w = 3
    shadow = 1
    font_size = 50

  header = [
      "[Script Info]",
      "ScriptType: v4.00+",
      f"PlayResX: {CANVAS_WIDTH}",
      f"PlayResY: {CANVAS_HEIGHT}",
      "WrapStyle: 2",
      "ScaledBorderAndShadow: yes",
      "",
      "[V4+ Styles]",
      "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
      "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
      "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
      (
          f"Style: BukuSafe,{safe_font},{font_size},{primary},&H000000FF,{outline_col},{back_col},"
          f"-1,0,0,0,100,100,0,0,{border_style},{outline_w},{shadow},2,"
          f"{SAFE_MARGIN_LEFT_PX},{SAFE_MARGIN_RIGHT_PX},{SAFE_ASS_MARGIN_V_PX},1"
      ),
      "",
      "[Events]",
      "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
  ]
  for cue in cues:
    st = format_ass_tc(cue["start_ms"])
    en = format_ass_tc(cue["end_ms"])
    txt = "\\N".join(escape_ass_text(ln) for ln in cue["lines"])
    header.append(f"Dialogue: 0,{st},{en},BukuSafe,,0,0,0,,{txt}")
  return "\n".join(header) + "\n"


def cmd_build_captions(args: argparse.Namespace) -> int:
  bp_path = Path(args.blueprint)
  srt_out = Path(args.output)
  ass_out = Path(args.ass_output) if args.ass_output else None
  rep_out = Path(args.report_output) if args.report_output else None
  timings_path = Path(args.timings_file) if args.timings_file else None
  sync_sub_path = Path(args.subtitle_sync_file) if args.subtitle_sync_file else None

  checks: list[tuple[str, Path]] = [("--blueprint", bp_path), ("--output", srt_out)]
  output_checks: list[tuple[str, Path]] = [("--output", srt_out)]
  if ass_out is not None:
    checks.append(("--ass-output", ass_out))
    output_checks.append(("--ass-output", ass_out))
  if rep_out is not None:
    checks.append(("--report-output", rep_out))
    output_checks.append(("--report-output", rep_out))
  if timings_path is not None:
    checks.append(("--timings-file", timings_path))
  if sync_sub_path is not None:
    checks.append(("--subtitle-sync-file", sync_sub_path))

  try:
    ensure_distinct_paths(checks)
    ensure_writable_file_paths(output_checks)
    if timings_path is not None and sync_sub_path is not None:
      raise ValueError("cannot combine --timings-file with --subtitle-sync-file")
    if args.max_line_chars < 12 or args.max_line_chars > 60:
      raise ValueError("--max-line-chars must be in [12, 60]")
    if args.max_lines < 1 or args.max_lines > 3:
      raise ValueError("--max-lines must be in [1, 3]")
    max_cps = parse_finite_float(args.max_cps, "--max-cps", 5.0, 40.0)
    audio_dur = (
        parse_finite_float(args.audio_duration_secs, "--audio-duration-secs", 3.0, 120.0)
        if args.audio_duration_secs is not None
        else None
    )
    subtitle_font = clean_text(args.subtitle_font or DEFAULT_SUBTITLE_FONT)
    if not subtitle_font or "," in subtitle_font or HEADER_INJECTION_RE.search(subtitle_font):
      raise ValueError(f"--subtitle-font must be a clean font family name, got {args.subtitle_font!r}")
    bp = read_json(bp_path, "episode blueprint")
    timings_doc = read_json(timings_path, "timings file") if timings_path else None
  except (OSError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  bp_ok, bp_errs = verify_blueprint_doc(bp)
  if not bp_ok:
    print(f"CAPTIONS_BLOCKED: {'; '.join(bp_errs)}", file=sys.stderr)
    return 2

  slides = bp["slides"]
  cover_offset_ms = round(float(bp.get("timing", {}).get("cover_intro_secs", 0.0)) * 1000.0)
  planned_spoken = float(bp.get("timing", {}).get("spoken_duration_secs", 0.0))
  scale_factor = (audio_dur / planned_spoken) if (audio_dur is not None and planned_spoken > 0) else 1.0

  segments: list[tuple[str, int, int, str]] = []
  if sync_sub_path is not None:
    try:
      segments = parse_subtitle_sync_file(sync_sub_path, offset_ms=cover_offset_ms)
    except (FileNotFoundError, ValueError, OSError) as exc:
      print(f"Error: {exc}", file=sys.stderr)
      return 1
  elif timings_doc is not None:
    if not isinstance(timings_doc, list) or len(timings_doc) == 0:
      print("Error: timings file must be a non-empty JSON array of {start_sec, end_sec, text}", file=sys.stderr)
      return 1
    prev_end_ms = 0
    for idx, t_item in enumerate(timings_doc):
      if not isinstance(t_item, dict):
        print(f"Error: timings[{idx}] must be a JSON object", file=sys.stderr)
        return 1
      try:
        st = parse_finite_float(t_item.get("start_sec"), f"timings[{idx}].start_sec", 0.0, 600.0)
        en = parse_finite_float(t_item.get("end_sec"), f"timings[{idx}].end_sec", 0.0, 600.0)
        txt = opt_str(t_item, "text", "", f"timings[{idx}].text")
      except (ValueError, TypeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
      if not txt or en <= st:
        print(f"Error: timings[{idx}] requires non-empty text and end_sec > start_sec", file=sys.stderr)
        return 1
      raw_s_ms = round(st * 1000.0)
      if raw_s_ms < prev_end_ms - 5:
        print(
            f"Error: timings[{idx}] overlaps previous segment ({raw_s_ms}ms < {prev_end_ms}ms)",
            file=sys.stderr,
        )
        return 1
      s_ms = max(prev_end_ms, raw_s_ms)
      e_ms = round(en * 1000.0)
      if e_ms <= s_ms:
        print(f"Error: timings[{idx}] has zero or negative duration after previous segment", file=sys.stderr)
        return 1
      segments.append((f"T{idx + 1}", s_ms, e_ms, txt))
      prev_end_ms = e_ms
  else:
    prev_end_ms = cover_offset_ms
    for sl in slides:
      raw_start = float(sl["start_sec"]) - float(bp.get("timing", {}).get("cover_intro_secs", 0.0))
      raw_end = float(sl["end_sec"]) - float(bp.get("timing", {}).get("cover_intro_secs", 0.0))
      s_ms = max(prev_end_ms, cover_offset_ms + round(raw_start * scale_factor * 1000.0))
      e_ms = cover_offset_ms + round(raw_end * scale_factor * 1000.0)
      if e_ms <= s_ms:
        e_ms = s_ms + 500
      segments.append((str(sl["section_id"]), s_ms, e_ms, str(sl["narration"])))
      prev_end_ms = e_ms

  all_cues: list[dict] = []
  blocking_errors: list[str] = []
  max_obs_line = 0
  max_obs_cps = 0.0
  cue_seq = 1

  for seg_id, seg_start_ms, seg_end_ms, seg_text in segments:
    cue_line_groups = split_text_to_caption_cues(seg_text, args.max_line_chars, args.max_lines)
    if not cue_line_groups:
      continue
    char_counts = [sum(len(ln) for ln in grp) for grp in cue_line_groups]
    intervals, alloc_errs = allocate_cue_durations(char_counts, seg_start_ms, seg_end_ms, max_cps)
    for err in alloc_errs:
      blocking_errors.append(f"{err}[{seg_id}]")
    for grp, (c_st, c_en) in zip(cue_line_groups, intervals, strict=True):
      vis_chars = sum(len(ln) for ln in grp)
      dur_secs = max(0.001, (c_en - c_st) / 1000.0)
      cps = round(vis_chars / dur_secs, 2)
      max_obs_cps = max(max_obs_cps, cps)
      for ln in grp:
        max_obs_line = max(max_obs_line, len(ln))
      all_cues.append({
          "index": cue_seq,
          "section_id": seg_id,
          "start_ms": c_st,
          "end_ms": c_en,
          "lines": grp,
          "visible_chars": vis_chars,
          "cps": cps,
      })
      cue_seq += 1

  srt_blocks = []
  for c in all_cues:
    srt_blocks.append(
        f"{c['index']}\n{format_srt_tc(c['start_ms'])} --> {format_srt_tc(c['end_ms'])}\n" + "\n".join(c["lines"])
    )
  srt_text = "\n\n".join(srt_blocks) + "\n"

  passed = len(blocking_errors) == 0 and len(all_cues) > 0
  if passed:
    write_text_atomic(srt_out, srt_text)
    if ass_out is not None:
      prod = bp.get("production_spec", {})
      ass_text = build_ass_document(
          all_cues,
          visual_mode=str(prod.get("visual_mode", "dark_blueprint")),
          accent_theme=str(prod.get("accent_theme", "teal")),
          font_name=subtitle_font,
      )
      write_text_atomic(ass_out, ass_text)

  report = {
      "schema_version": "1.0",
      "platform": "cue-by-manus",
      "skill": "cue-creator-science-shorts",
      "episode_id": bp.get("episode_id"),
      "passed": passed,
      "status": "CAPTIONS_READY" if passed else "CAPTIONS_BLOCKED",
      "srt_file": str(srt_out) if passed else None,
      "ass_file": str(ass_out) if (passed and ass_out is not None) else None,
      "cue_count": len(all_cues),
      "total_duration_secs": round(all_cues[-1]["end_ms"] / 1000.0, 3) if all_cues else 0.0,
      "safe_zone": {
          "y_top_pct": SAFE_CAPTION_TOP_PCT,
          "y_bottom_pct": SAFE_CAPTION_BOTTOM_PCT,
          "ass_margin_v_px": SAFE_ASS_MARGIN_V_PX,
          "margin_left_px": SAFE_MARGIN_LEFT_PX,
          "margin_right_px": SAFE_MARGIN_RIGHT_PX,
      },
      "limits": {
          "max_line_chars": args.max_line_chars,
          "max_lines": args.max_lines,
          "max_cps": max_cps,
      },
      "observed": {
          "max_line_chars": max_obs_line,
          "max_cps": max_obs_cps,
      },
      "blocking_errors": blocking_errors,
  }
  if rep_out is not None:
    write_json(rep_out, report)

  print(
      f"{report['status']}: cues={len(all_cues)}, max_line={max_obs_line}, "
      f"max_cps={max_obs_cps} -> {srt_out}"
  )
  return 0 if passed else 2


def get_palette(visual_mode: str, accent_theme: str) -> dict:
  if visual_mode == "cream_cards":
    return PALETTES["cream_cards_olive"] if accent_theme == "olive" else PALETTES["cream_cards_teal"]
  return PALETTES["dark_blueprint"]


def svg_multiline_text(
    lines: list[str],
    x: int,
    y: int,
    font_size: int,
    line_height: int,
    fill: str,
    weight: str = "700",
    anchor: str = "start",
    font_family: str = FONT_STACK,
) -> str:
  parts: list[str] = []
  for idx, ln in enumerate(lines):
    ly = y + idx * line_height
    parts.append(
        f'<text x="{x}" y="{ly}" fill="{fill}" font-family="{font_family}" '
        f'font-size="{font_size}" font-weight="{weight}" text-anchor="{anchor}">{xml_esc(ln)}</text>'
    )
  return "\n".join(parts)


def render_diagram_svg(slide: dict, pal: dict, visual_mode: str) -> str:
  """Render pure vector SVG scientific diagram inside safe stage x=64..936, y=380..1350."""
  dtype = slide["diagram_type"]
  data = slide.get("diagram_data") or {}
  stage_x = 64
  stage_w = 872  # 64 + 872 = 936 (< 940px Shorts right button margin)
  stage_y = 380

  p_bg = pal["panel_bg"]
  p_alt = pal["panel_alt"]
  p_stroke = pal["panel_stroke"]
  t_pri = pal["text_primary"]
  t_sec = pal["text_secondary"]
  t_mut = pal["text_muted"]
  acc1 = pal["accent_primary"]
  acc2 = pal["accent_secondary"]
  is_cream = visual_mode == "cream_cards"

  els: list[str] = []

  if dtype == "process_flow":
    raw_steps = data.get("steps")
    steps: list[dict] = []
    if isinstance(raw_steps, list):
      for s in raw_steps:
        if isinstance(s, dict):
          steps.append(s)
        elif s is not None and clean_text(str(s)):
          steps.append({"label": clean_text(str(s))})
        if len(steps) >= 4:
          break
    if not steps:
      # Auto-derive clean 3-step mechanism flow from headline/cue/narration
      steps = [
          {"label": "Kondisi Awal", "detail": slide["headline"], "badge": "TAHAP 1"},
          {"label": "Mekanisme Inti", "detail": slide["visual_cue"] or slide["narration"][:90], "badge": "TAHAP 2"},
          {"label": "Hasil Teramati", "detail": "Perubahan struktur fisik/kimia terukur", "badge": "TAHAP 3"},
      ]
    n = len(steps)
    gap = 48 if n >= 4 else 56
    card_h = min(210, max(168, (900 - gap * (n - 1)) // n))
    y_cur = stage_y + 20
    for idx, st in enumerate(steps):
      lbl = clean_text(str(st.get("label") or f"Langkah {idx + 1}"))
      det = clean_text(str(st.get("detail") or ""))
      badge_txt = truncate_words(str(st.get("badge") or f"0{idx + 1}"), 16)
      ring_col = acc2 if idx == n - 1 else acc1
      if is_cream:
        els.append(
            f'<rect x="{stage_x + 6}" y="{y_cur + 8}" width="{stage_w}" height="{card_h}" rx="24" fill="#d8d1be" opacity="0.45"/>'
        )
      els.append(
          f'<rect x="{stage_x}" y="{y_cur}" width="{stage_w}" height="{card_h}" rx="24" '
          f'fill="{p_bg}" stroke="{p_stroke}" stroke-width="2.5"/>'
      )
      els.append(f'<circle cx="{stage_x + 56}" cy="{y_cur + card_h // 2}" r="30" fill="{ring_col}"/>')
      els.append(
          f'<text x="{stage_x + 56}" y="{y_cur + card_h // 2 + 11}" fill="#ffffff" '
          f'font-family="{FONT_STACK}" font-size="30" font-weight="800" text-anchor="middle">{idx + 1}</text>'
      )
      # Badge pill at top right of card
      b_w = max(120, min(230, len(badge_txt) * 13 + 38))
      els.append(
          f'<rect x="{stage_x + stage_w - b_w - 24}" y="{y_cur + 20}" width="{b_w}" height="38" rx="19" '
          f'fill="{p_alt}" stroke="{ring_col}" stroke-width="1.5"/>'
      )
      els.append(
          f'<text x="{stage_x + stage_w - b_w // 2 - 24}" y="{y_cur + 45}" fill="{ring_col}" '
          f'font-family="{MONO_STACK}" font-size="19" font-weight="700" text-anchor="middle">{xml_esc(badge_txt)}</text>'
      )
      lbl_lines = wrap_text_lines(lbl, 21, max_lines=2)
      lbl_fs = 28 if len(lbl_lines) > 1 else 30
      lbl_lh = 34 if len(lbl_lines) > 1 else 36
      els.append(svg_multiline_text(lbl_lines, stage_x + 108, y_cur + 52, lbl_fs, lbl_lh, t_pri, "800"))
      if det:
        det_y = y_cur + 52 + len(lbl_lines) * lbl_lh + 6
        det_fs = 23 if len(lbl_lines) > 1 else 25
        det_lh = 29 if len(lbl_lines) > 1 else 32
        det_lines = wrap_text_lines(det, 38, max_lines=2)
        els.append(svg_multiline_text(det_lines, stage_x + 108, det_y, det_fs, det_lh, t_sec, "500"))

      if idx < n - 1:
        ax = stage_x + stage_w // 2
        ay1 = y_cur + card_h + 6
        ay2 = y_cur + card_h + gap - 10
        els.append(f'<line x1="{ax}" y1="{ay1}" x2="{ax}" y2="{ay2}" stroke="{acc1}" stroke-width="4"/>')
        els.append(f'<polygon points="{ax - 12},{ay2 - 8} {ax + 12},{ay2 - 8} {ax},{ay2 + 8}" fill="{acc1}"/>')
      y_cur += card_h + gap

  elif dtype == "comparison_split":
    left_title = clean_text(str(data.get("left_title") or "Kondisi A (Awal)"))
    right_title = clean_text(str(data.get("right_title") or "Kondisi B (Setelah Proses)"))
    left_metric = clean_text(str(data.get("left_metric") or "SEBELUM"))
    right_metric = clean_text(str(data.get("right_metric") or "SESUDAH"))
    raw_lp = data.get("left_points")
    raw_rp = data.get("right_points")
    left_pts = [clean_text(str(x)) for x in raw_lp if x is not None and clean_text(str(x))] if isinstance(raw_lp, list) else []
    right_pts = [clean_text(str(x)) for x in raw_rp if x is not None and clean_text(str(x))] if isinstance(raw_rp, list) else []
    if not left_pts:
      left_pts = [slide["headline"]]
    if not right_pts:
      right_pts = [slide["visual_cue"] or "Struktur berubah"]

    panel_h = 410
    top_y = stage_y + 20
    bot_y = top_y + panel_h + 68
    for py, p_title, p_met, pts, accent in (
        (top_y, left_title, left_metric, left_pts, acc1),
        (bot_y, right_title, right_metric, right_pts, acc2),
    ):
      p_title_txt = truncate_words(p_title, 26)
      p_met_txt = truncate_words(p_met, 15)
      els.append(
          f'<rect x="{stage_x}" y="{py}" width="{stage_w}" height="{panel_h}" rx="28" '
          f'fill="{p_bg}" stroke="{accent}" stroke-width="3"/>'
      )
      els.append(f'<rect x="{stage_x}" y="{py}" width="{stage_w}" height="82" rx="28" fill="{p_alt}"/>')
      els.append(f'<rect x="{stage_x}" y="{py + 56}" width="{stage_w}" height="26" fill="{p_alt}"/>')
      els.append(
          f'<text x="{stage_x + 32}" y="{py + 52}" fill="{t_pri}" font-family="{FONT_STACK}" '
          f'font-size="28" font-weight="800">{xml_esc(p_title_txt)}</text>'
      )
      mw = max(130, min(240, len(p_met_txt) * 14 + 38))
      els.append(
          f'<rect x="{stage_x + stage_w - mw - 24}" y="{py + 20}" width="{mw}" height="42" rx="21" fill="{accent}"/>'
      )
      els.append(
          f'<text x="{stage_x + stage_w - mw // 2 - 24}" y="{py + 48}" fill="#ffffff" '
          f'font-family="{MONO_STACK}" font-size="20" font-weight="800" text-anchor="middle">{xml_esc(p_met_txt)}</text>'
      )
      by = py + 132
      for raw_pt in pts[:3]:
        pt_lines = wrap_text_lines(str(raw_pt), 36, max_lines=2)
        els.append(f'<circle cx="{stage_x + 42}" cy="{by - 8}" r="7" fill="{accent}"/>')
        els.append(svg_multiline_text(pt_lines, stage_x + 66, by, 27, 34, t_sec, "500"))
        by += 84

    # Center VS badge
    vx = stage_x + stage_w // 2
    vy = top_y + panel_h + 34
    els.append(f'<circle cx="{vx}" cy="{vy}" r="34" fill="{acc2}" stroke="{p_bg}" stroke-width="6"/>')
    els.append(
        f'<text x="{vx}" y="{vy + 10}" fill="#ffffff" font-family="{FONT_STACK}" '
        f'font-size="26" font-weight="900" text-anchor="middle">VS</text>'
    )

  elif dtype == "molecular_grid":
    chamber_title = truncate_words(str(data.get("chamber_title") or "SKEMA INTERAKSI PARTIKEL"), 40)
    caption_note = clean_text(str(data.get("caption_note") or slide["visual_cue"] or "Perubahan tekanan & fase partikel"))
    raw_legend = data.get("legend")
    legend: list[dict] = []
    if isinstance(raw_legend, list):
      for item in raw_legend:
        if isinstance(item, dict):
          lbl_val = clean_text(str(item.get("label") or ""))
          if lbl_val:
            legend.append({"label": lbl_val, "color_role": str(item.get("color_role") or "primary")})
        elif item is not None and clean_text(str(item)):
          legend.append({"label": clean_text(str(item)), "color_role": "primary"})
    if not legend:
      legend = [
          {"label": "Matriks / Medium", "color_role": "primary"},
          {"label": "Energi / Uap / Gas", "color_role": "secondary"},
      ]
    els.append(
        f'<rect x="{stage_x}" y="{stage_y + 20}" width="{stage_w}" height="650" rx="32" '
        f'fill="{p_bg}" stroke="{p_stroke}" stroke-width="3"/>'
    )
    els.append(
        f'<text x="{stage_x + 32}" y="{stage_y + 74}" fill="{acc1}" font-family="{MONO_STACK}" '
        f'font-size="23" font-weight="700">{xml_esc(chamber_title)}</text>'
    )
    # Draw deterministic lattice/droplet/vapor particles with expansion arrows
    cx0 = stage_x + 150
    cy0 = stage_y + 200
    coords = [
        (cx0, cy0, 36, acc1),
        (cx0 + 190, cy0 - 20, 44, acc2),
        (cx0 + 390, cy0 + 10, 34, acc1),
        (cx0 + 570, cy0 - 15, 42, acc2),
        (cx0 + 80, cy0 + 185, 48, acc2),
        (cx0 + 290, cy0 + 170, 58, acc1),
        (cx0 + 500, cy0 + 185, 46, acc2),
        (cx0 + 165, cy0 + 355, 38, acc1),
        (cx0 + 410, cy0 + 350, 42, acc1),
    ]
    # Connecting molecular bonds / matrix lines
    bond_pairs = [(0, 1), (1, 2), (2, 3), (0, 4), (4, 5), (5, 6), (2, 5), (4, 7), (5, 8), (6, 8)]
    for i_a, i_b in bond_pairs:
      xa, ya, _, _ = coords[i_a]
      xb, yb, _, _ = coords[i_b]
      els.append(
          f'<line x1="{xa}" y1="{ya}" x2="{xb}" y2="{yb}" stroke="{p_stroke}" stroke-width="4" stroke-dasharray="10 8"/>'
      )
    for px, py, pr, col in coords:
      els.append(f'<circle cx="{px}" cy="{py}" r="{pr + 10}" fill="{col}" opacity="0.18"/>')
      els.append(f'<circle cx="{px}" cy="{py}" r="{pr}" fill="{col}" opacity="0.88"/>')
      els.append(f'<circle cx="{px - pr // 3}" cy="{py - pr // 3}" r="{max(6, pr // 4)}" fill="#ffffff" opacity="0.45"/>')

    # Legend & process note box below chamber
    ly = stage_y + 700
    els.append(
        f'<rect x="{stage_x}" y="{ly}" width="{stage_w}" height="210" rx="24" '
        f'fill="{p_alt}" stroke="{p_stroke}" stroke-width="2"/>'
    )
    shown_legend = legend[:3]
    lx = stage_x + 32
    stride = 276 if len(shown_legend) == 3 else 405
    leg_fs = 19 if len(shown_legend) == 3 else 23
    leg_max_chars = 17 if len(shown_legend) == 3 else 24
    for idx_l, item in enumerate(shown_legend):
      l_lbl = truncate_words(str(item.get("label") if isinstance(item, dict) else item), leg_max_chars)
      role_c = str(item.get("color_role", "primary")) if isinstance(item, dict) else "primary"
      dot_col = acc2 if role_c == "secondary" else acc1
      cur_x = lx + idx_l * stride
      els.append(f'<circle cx="{cur_x + 10}" cy="{ly + 52}" r="10" fill="{dot_col}"/>')
      els.append(
          f'<text x="{cur_x + 30}" y="{ly + 59}" fill="{t_pri}" font-family="{FONT_STACK}" '
          f'font-size="{leg_fs}" font-weight="700">{xml_esc(l_lbl)}</text>'
      )
    note_lines = wrap_text_lines(caption_note, 42, max_lines=2)
    els.append(svg_multiline_text(note_lines, stage_x + 32, ly + 124, 26, 34, t_sec, "500"))

  elif dtype == "metric_callout":
    hero_val = truncate_words(str(data.get("value") or data.get("hero_value") or "MEKANISME"), 22)
    unit_lbl = clean_text(str(data.get("unit") or data.get("subtitle") or slide["headline"]))
    context_txt = clean_text(str(data.get("context") or slide["visual_cue"] or slide["narration"][:110]))
    bar_pct_raw = data.get("bar_pct", 72)
    bar_pct = (
        max(5.0, min(100.0, float(bar_pct_raw)))
        if isinstance(bar_pct_raw, (int, float)) and not isinstance(bar_pct_raw, bool) and math.isfinite(bar_pct_raw)
        else 72.0
    )
    src_tag = truncate_words(
        str(data.get("source_label") or (", ".join(slide.get("cited_claim_ids", [])) or "Rujukan Jurnal")),
        34,
    )

    els.append(
        f'<rect x="{stage_x}" y="{stage_y + 40}" width="{stage_w}" height="820" rx="34" '
        f'fill="{p_bg}" stroke="{acc1}" stroke-width="3"/>'
    )
    hero_fs = 108 if len(hero_val) <= 8 else (76 if len(hero_val) <= 14 else 54)
    els.append(
        f'<text x="{stage_x + stage_w // 2}" y="{stage_y + 250}" fill="{acc2}" '
        f'font-family="{FONT_STACK}" font-size="{hero_fs}" font-weight="900" text-anchor="middle">{xml_esc(hero_val)}</text>'
    )
    unit_lines = wrap_text_lines(unit_lbl, 28, max_lines=2)
    els.append(svg_multiline_text(unit_lines, stage_x + stage_w // 2, stage_y + 340, 34, 44, t_pri, "800", "middle"))

    # Reference progress/range bar
    bx = stage_x + 64
    bw = stage_w - 128
    by = stage_y + 470
    fill_w = int(bw * (bar_pct / 100.0))
    els.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="28" rx="14" fill="{p_alt}" stroke="{p_stroke}" stroke-width="2"/>')
    els.append(f'<rect x="{bx}" y="{by}" width="{fill_w}" height="28" rx="14" fill="{acc1}"/>')

    ctx_lines = wrap_text_lines(context_txt, 38, max_lines=3)
    els.append(svg_multiline_text(ctx_lines, stage_x + stage_w // 2, stage_y + 575, 28, 38, t_sec, "500", "middle"))

    # Citation chip
    tw = max(240, min(560, len(src_tag) * 14 + 56))
    els.append(
        f'<rect x="{stage_x + (stage_w - tw) // 2}" y="{stage_y + 760}" width="{tw}" height="52" rx="26" '
        f'fill="{p_alt}" stroke="{acc1}" stroke-width="2"/>'
    )
    els.append(
        f'<text x="{stage_x + stage_w // 2}" y="{stage_y + 794}" fill="{acc1}" '
        f'font-family="{MONO_STACK}" font-size="22" font-weight="700" text-anchor="middle">{xml_esc(src_tag)}</text>'
    )

  elif dtype == "layers_cutaway":
    raw_layers = data.get("layers")
    layers: list[dict] = []
    if isinstance(raw_layers, list):
      for x in raw_layers:
        if isinstance(x, dict):
          layers.append(x)
        elif x is not None and clean_text(str(x)):
          layers.append({"label": clean_text(str(x))})
        if len(layers) >= 4:
          break
    if not layers:
      layers = [
          {"label": "Lapisan Luar", "detail": "Kontak langsung panas / udara"},
          {"label": "Matriks Inti", "detail": slide["headline"]},
          {"label": "Kantong Uap / Air", "detail": slide["visual_cue"] or "Tekanan meningkat cepat"},
      ]
    els.append(
        f'<rect x="{stage_x}" y="{stage_y + 20}" width="{stage_w}" height="880" rx="32" '
        f'fill="{p_bg}" stroke="{p_stroke}" stroke-width="3"/>'
    )
    # Left concentric cutaway diagram + right callout list
    cx = stage_x + 215
    cy = stage_y + 460
    n_layers = len(layers)
    radii = [175, 130, 86, 46]
    fills = [p_alt, acc1, acc2, t_pri]
    for idx_r in range(n_layers):
      r = radii[idx_r]
      fcol = fills[idx_r % len(fills)]
      op = "0.88" if idx_r > 0 else "1.0"
      els.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fcol}" opacity="{op}" stroke="{p_stroke}" stroke-width="3"/>')
    # Right callout labels with geometrically accurate ring leader lines
    ly = stage_y + 92
    step_y = min(215, 760 // max(1, n_layers))
    angle_sets = {
        1: [0.0],
        2: [-32.0, 28.0],
        3: [-44.0, 0.0, 38.0],
        4: [-48.0, -18.0, 18.0, 42.0],
    }
    angles = angle_sets.get(n_layers, [-48.0, -18.0, 18.0, 42.0])
    for idx_l, lyr in enumerate(layers):
      lbl = clean_text(str(lyr.get("label") or f"Lapisan {idx_l + 1}"))
      det = clean_text(str(lyr.get("detail") or ""))
      dot_col = acc2 if idx_l % 2 == 1 else acc1
      r_outer = radii[idx_l]
      r_inner = radii[idx_l + 1] if idx_l + 1 < n_layers else 0
      r_mid = 14.0 if r_inner == 0 else (r_outer + r_inner) / 2.0
      ang_rad = math.radians(angles[idx_l])
      px1 = round(cx + r_mid * math.cos(ang_rad))
      py1 = round(cy + r_mid * math.sin(ang_rad))
      end_x = stage_x + 425
      end_y = ly + 22
      els.append(
          f'<line x1="{px1}" y1="{py1}" x2="{end_x}" y2="{end_y}" stroke="{dot_col}" stroke-width="3"/>'
      )
      els.append(f'<circle cx="{px1}" cy="{py1}" r="6" fill="{dot_col}" stroke="{p_bg}" stroke-width="2"/>')
      els.append(f'<circle cx="{end_x}" cy="{end_y}" r="8" fill="{dot_col}"/>')
      lbl_lines = wrap_text_lines(lbl, 20, 2)
      els.append(svg_multiline_text(lbl_lines, stage_x + 448, ly + 28, 26, 32, t_pri, "800"))
      if det:
        det_y = ly + 28 + len(lbl_lines) * 32 + 8
        els.append(svg_multiline_text(wrap_text_lines(det, 25, 2), stage_x + 448, det_y, 22, 28, t_sec, "500"))
      ly += step_y

  else:  # caveat_summary
    raw_points = data.get("points")
    points = (
        [clean_text(str(x)) for x in raw_points if x is not None and clean_text(str(x))]
        if isinstance(raw_points, list)
        else []
    )
    if not points:
      points = [
          slide["headline"],
          slide["visual_cue"] or "Efek bergantung pada suhu, kadar air, dan bahan",
          "Referensi studi lengkap tersedia di deskripsi video",
      ]
    els.append(
        f'<rect x="{stage_x}" y="{stage_y + 30}" width="{stage_w}" height="840" rx="32" '
        f'fill="{p_bg}" stroke="{acc2}" stroke-width="3"/>'
    )
    els.append(
        f'<rect x="{stage_x + 36}" y="{stage_y + 72}" width="370" height="48" rx="24" '
        f'fill="{p_alt}" stroke="{acc2}" stroke-width="2"/>'
    )
    els.append(
        f'<text x="{stage_x + 221}" y="{stage_y + 104}" fill="{acc2}" font-family="{MONO_STACK}" '
        f'font-size="22" font-weight="800" text-anchor="middle">BATAS CAKUPAN &amp; CATATAN</text>'
    )
    py = stage_y + 195
    for idx_p, pt in enumerate(points[:4]):
      pt_lines = wrap_text_lines(str(pt), 36, max_lines=3)
      bar_h = max(48, len(pt_lines) * 38 - 8)
      els.append(f'<rect x="{stage_x + 36}" y="{py - 28}" width="10" height="{bar_h}" rx="5" fill="{acc1 if idx_p % 2 == 0 else acc2}"/>')
      els.append(svg_multiline_text(pt_lines, stage_x + 68, py, 29, 38, t_pri if idx_p == 0 else t_sec, "700" if idx_p == 0 else "500"))
      py += 155
    els.append(
        f'<text x="{stage_x + 36}" y="{stage_y + 825}" fill="{t_mut}" font-family="{MONO_STACK}" '
        f'font-size="21" font-weight="600">Anti-clickbait \u2022 Berbasis literatur ilmiah</text>'
    )

  return "\n".join(els)


def build_slide_svg(
    slide: dict,
    bp: dict,
    embed_captions: bool = False,
) -> str:
  prod = bp["production_spec"]
  visual_mode = prod["visual_mode"]
  accent_theme = prod["accent_theme"]
  watermark = bp["channel"]["watermark"]
  total_slides = len(bp["slides"])
  slide_idx = slide["slide_index"]
  slide_kind = slide["slide_kind"]
  pal = get_palette(visual_mode, accent_theme)

  parts = [
      f'<svg xmlns="http://www.w3.org/2000/svg" width="{CANVAS_WIDTH}" height="{CANVAS_HEIGHT}" '
      f'viewBox="0 0 {CANVAS_WIDTH} {CANVAS_HEIGHT}">',
  ]

  # 1. Background layer
  if visual_mode == "hybrid_overlay" and slide_kind == "footage_overlay":
    # Transparent background for FFmpeg overlay compositing over vertical macro clips/stills
    parts.append(
        "<defs>"
        '<linearGradient id="capVignette" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0%" stop-color="#081623" stop-opacity="0"/>'
        '<stop offset="45%" stop-color="#081623" stop-opacity="0.62"/>'
        '<stop offset="100%" stop-color="#081623" stop-opacity="0.82"/>'
        "</linearGradient>"
        "</defs>"
    )
    # Top translucent slate epistemic bar + bottom caption readability vignette
    parts.append('<rect x="0" y="0" width="1080" height="176" fill="#081623" opacity="0.88"/>')
    parts.append('<line x1="0" y1="176" x2="1080" y2="176" stroke="#38bdf8" stroke-width="3" opacity="0.7"/>')
    parts.append('<rect x="0" y="1350" width="1080" height="570" fill="url(#capVignette)"/>')
  elif visual_mode == "cream_cards":
    parts.append(
        "<defs>"
        '<linearGradient id="bgGrad" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0%" stop-color="{pal["bg_start"]}"/>'
        f'<stop offset="100%" stop-color="{pal["bg_end"]}"/>'
        "</linearGradient>"
        "</defs>"
    )
    parts.append('<rect width="1080" height="1920" fill="url(#bgGrad)"/>')
    parts.append(f'<rect x="0" y="0" width="1080" height="168" fill="{pal["header_bg"]}"/>')
  else:
    # dark_blueprint or hybrid vector_cutaway
    parts.append(
        "<defs>"
        '<linearGradient id="bgGrad" x1="0" y1="0" x2="0.4" y2="1">'
        f'<stop offset="0%" stop-color="{pal["bg_start"]}"/>'
        f'<stop offset="100%" stop-color="{pal["bg_end"]}"/>'
        "</linearGradient>"
        '<pattern id="bpGrid" width="48" height="48" patternUnits="userSpaceOnUse">'
        f'<path d="M 48 0 L 0 0 0 48" fill="none" stroke="{pal["grid"]}" stroke-width="1" opacity="0.08"/>'
        "</pattern>"
        "</defs>"
    )
    parts.append('<rect width="1080" height="1920" fill="url(#bgGrad)"/>')
    parts.append('<rect width="1080" height="1920" fill="url(#bpGrid)"/>')

  # 2. Top progress indicator (subtle 5px bar at y=22)
  prog_w = int((CANVAS_WIDTH - 128) * (slide_idx / max(1, total_slides)))
  prog_fill = "#f8f4e8" if visual_mode == "cream_cards" else pal["accent_primary"]
  parts.append('<rect x="64" y="22" width="952" height="5" rx="2.5" fill="#ffffff" opacity="0.22"/>')
  parts.append(f'<rect x="64" y="22" width="{prog_w}" height="5" rx="2.5" fill="{prog_fill}"/>')

  # 3. Epistemic Honesty Badge (top-left) + //BukuCatatanLM Watermark (top-right)
  ep_txt = truncate_words(slide["epistemic_label"], 36)
  ep_w = max(210, min(580, len(ep_txt) * 14 + 48))
  parts.append(
      f'<rect x="64" y="72" width="{ep_w}" height="58" rx="29" '
      f'fill="{pal["badge_bg"]}" stroke="{pal["badge_stroke"]}" stroke-width="2"/>'
  )
  parts.append(
      f'<text x="{64 + ep_w // 2}" y="109" fill="{pal["badge_text"]}" '
      f'font-family="{MONO_STACK}" font-size="22" font-weight="800" text-anchor="middle">{xml_esc(ep_txt)}</text>'
  )

  wm_w = max(230, min(360, len(watermark) * 15 + 42))
  wm_x = CANVAS_WIDTH - 64 - wm_w
  parts.append(
      f'<rect x="{wm_x}" y="72" width="{wm_w}" height="58" rx="29" '
      f'fill="{pal["watermark_bg"]}" stroke="{pal["badge_stroke"]}" stroke-width="1.5" opacity="0.92"/>'
  )
  parts.append(
      f'<text x="{wm_x + wm_w // 2}" y="109" fill="{pal["watermark_text"]}" '
      f'font-family="{MONO_STACK}" font-size="23" font-weight="700" text-anchor="middle">{xml_esc(watermark)}</text>'
  )

  # 4. Content Layer
  if visual_mode == "hybrid_overlay" and slide_kind == "footage_overlay":
    # Keep center clear for macro footage; optionally show compact top callout tag
    callout = clean_text(str((slide.get("diagram_data") or {}).get("callout_text") or slide["headline"]))
    if callout:
      c_lines = wrap_text_lines(callout, 32, max_lines=2)
      box_h = 40 + len(c_lines) * 44
      text_y = 206 + (54 if len(c_lines) == 1 else 50)
      parts.append(
          f'<rect x="64" y="206" width="872" height="{box_h}" rx="20" '
          'fill="#081623" opacity="0.78" stroke="#38bdf8" stroke-width="2"/>'
      )
      parts.append(svg_multiline_text(c_lines, 96, text_y, 34, 44, "#f8fafc", "800"))
  else:
    hl_lines = wrap_text_lines(slide["headline"], 24, max_lines=2)
    parts.append(svg_multiline_text(hl_lines, 64, 244, 48, 58, pal["text_primary"], "900"))
    parts.append(f'<rect x="64" y="346" width="140" height="6" rx="3" fill="{pal["accent_secondary"]}"/>')
    parts.append(render_diagram_svg(slide, pal, visual_mode))

  # 5. Optional preview caption inside strict y=74%-85% safe zone (1421..1632px)
  if embed_captions:
    cap_lines = wrap_text_lines(slide["narration"], 28, max_lines=2)
    if cap_lines:
      cap_box_y = SAFE_CAPTION_TOP_PX + 28
      cap_box_h = 152
      parts.append(
          f'<rect x="{SAFE_MARGIN_LEFT_PX}" y="{cap_box_y}" width="{CANVAS_WIDTH - SAFE_MARGIN_LEFT_PX - SAFE_MARGIN_RIGHT_PX}" '
          f'height="{cap_box_h}" rx="24" fill="{pal["caption_bg"]}" opacity="0.92" stroke="{pal["accent_primary"]}" stroke-width="2"/>'
      )
      cap_cx = SAFE_MARGIN_LEFT_PX + (CANVAS_WIDTH - SAFE_MARGIN_LEFT_PX - SAFE_MARGIN_RIGHT_PX) // 2
      parts.append(
          svg_multiline_text(cap_lines, cap_cx, cap_box_y + 66, 38, 48, pal["caption_text"], "800", "middle")
      )

  parts.append("</svg>\n")
  return "\n".join(parts)


def build_cover_svg(bp: dict) -> str:
  prod = bp["production_spec"]
  pal = get_palette(prod["visual_mode"], prod["accent_theme"])
  cover = bp["cover_card"]
  watermark = bp["channel"]["watermark"]
  title_lines = wrap_text_lines(cover["title"], 14, max_lines=4)
  kicker_txt = truncate_words(cover["kicker"], 28)
  k_w = max(240, min(580, len(kicker_txt) * 16 + 56))
  title_y = 685 if len(title_lines) <= 2 else 600

  bg_rect = (
      f'<rect width="1080" height="1920" fill="{pal["header_bg"]}"/>'
      if prod["visual_mode"] == "cream_cards"
      else f'<rect width="1080" height="1920" fill="{pal["bg_start"]}"/>'
  )
  fg = "#f8f4e8" if prod["visual_mode"] == "cream_cards" else pal["text_primary"]
  acc = pal["accent_secondary"]

  parts = [
      f'<svg xmlns="http://www.w3.org/2000/svg" width="{CANVAS_WIDTH}" height="{CANVAS_HEIGHT}" '
      f'viewBox="0 0 {CANVAS_WIDTH} {CANVAS_HEIGHT}">',
      bg_rect,
      f'<rect x="64" y="110" width="{k_w}" height="60" rx="30" fill="{acc}"/>',
      f'<text x="{64 + k_w // 2}" y="149" fill="#ffffff" font-family="{MONO_STACK}" font-size="24" font-weight="800" text-anchor="middle">{xml_esc(kicker_txt)}</text>',
      f'<text x="1016" y="149" fill="{fg}" font-family="{MONO_STACK}" font-size="26" font-weight="700" text-anchor="end" opacity="0.9">{xml_esc(watermark)}</text>',
      f'<rect x="64" y="420" width="952" height="820" rx="40" fill="#000000" opacity="0.22" stroke="{acc}" stroke-width="4"/>',
      svg_multiline_text(title_lines, 540, title_y, 86, 108, fg, "900", "middle"),
      f'<rect x="340" y="1090" width="400" height="10" rx="5" fill="{acc}"/>',
      f'<text x="540" y="1165" fill="{fg}" font-family="{FONT_STACK}" font-size="32" font-weight="600" text-anchor="middle" opacity="0.9">Penjelasan Singkat Berbasis Studi Ilmiah</text>',
      "</svg>\n",
  ]
  return "\n".join(parts)


def build_outro_svg(bp: dict) -> str:
  prod = bp["production_spec"]
  pal = get_palette(prod["visual_mode"], prod["accent_theme"])
  watermark = bp["channel"]["watermark"]
  prompt_lines = wrap_text_lines(bp["outro_card"]["prompt"], 28, max_lines=3)
  src_count = bp["epistemic"]["source_count"]
  wm_fs = 54 if len(watermark) <= 18 else 40

  parts = [
      f'<svg xmlns="http://www.w3.org/2000/svg" width="{CANVAS_WIDTH}" height="{CANVAS_HEIGHT}" '
      f'viewBox="0 0 {CANVAS_WIDTH} {CANVAS_HEIGHT}">',
      f'<rect width="1080" height="1920" fill="{pal["bg_start"]}"/>',
      f'<rect x="72" y="460" width="936" height="780" rx="40" fill="{pal["panel_bg"]}" stroke="{pal["accent_primary"]}" stroke-width="3"/>',
      f'<text x="540" y="610" fill="{pal["accent_primary"]}" font-family="{MONO_STACK}" font-size="{wm_fs}" font-weight="900" text-anchor="middle">{xml_esc(watermark)}</text>',
      f'<rect x="260" y="655" width="560" height="58" rx="29" fill="{pal["accent_secondary"]}"/>',
      f'<text x="540" y="693" fill="#ffffff" font-family="{FONT_STACK}" font-size="27" font-weight="800" text-anchor="middle">SUBSCRIBE UNTUK SAINS HARIAN</text>',
      svg_multiline_text(prompt_lines, 540, 815, 36, 48, pal["text_primary"], "700", "middle"),
      f'<text x="540" y="1060" fill="{pal["text_secondary"]}" font-family="{MONO_STACK}" font-size="24" font-weight="600" text-anchor="middle">{src_count} referensi jurnal tersedia di deskripsi</text>',
      f'<text x="540" y="1140" fill="{pal["text_muted"]}" font-family="{FONT_STACK}" font-size="23" font-weight="500" text-anchor="middle">Ilustrasi skematis \u2022 Edukasi berbasis literatur</text>',
      "</svg>\n",
  ]
  return "\n".join(parts)


def rasterize_svg_file(
    svg_path: Path,
    png_path: Path,
    tools: dict,
    rasterizer_choice: str,
    dry_run: bool,
) -> tuple[bool, list[str], str]:
  """Convert 1080x1920 SVG -> PNG via rsvg-convert or headless Chromium/Chrome/Edge."""
  chosen = rasterizer_choice
  if chosen == "auto":
    chosen = tools["preferred_rasterizer"] or "rsvg-convert"

  if chosen == "rsvg-convert":
    exe = tools["rsvg_convert"] or "rsvg-convert"
    cmd = [exe, "-w", str(CANVAS_WIDTH), "-h", str(CANVAS_HEIGHT), "-o", str(png_path), str(svg_path)]
    available = bool(tools["rsvg_convert"])
  else:
    exe = tools["browser_headless"] or "chromium"
    cmd = [
        exe,
        "--headless",
        "--no-sandbox",
        "--disable-gpu",
        "--hide-scrollbars",
        "--force-device-scale-factor=1",
        f"--window-size={CANVAS_WIDTH},{CANVAS_HEIGHT}",
        "--default-background-color=00000000",
        f"--screenshot={png_path}",
        svg_path.resolve().as_uri(),
    ]
    available = bool(tools["browser_headless"])

  if dry_run:
    return True, cmd, ""
  if not available:
    return False, cmd, f"Rasterizer {chosen!r} not found in PATH"

  try:
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=False)
  except (OSError, subprocess.SubprocessError) as exc:
    return False, cmd, str(exc)

  if proc.returncode != 0 or not png_path.exists() or png_path.stat().st_size == 0:
    return False, cmd, f"Rasterizer failed (rc={proc.returncode}): {proc.stderr.strip()[:240]}"
  return True, cmd, ""


def cmd_render_slides(args: argparse.Namespace) -> int:
  bp_path = Path(args.blueprint)
  out_dir = Path(args.output_dir)
  manifest_out = Path(args.output)

  try:
    ensure_distinct_paths([("--blueprint", bp_path), ("--output", manifest_out)])
    ensure_writable_file_paths([("--output", manifest_out)])
    bp = read_json(bp_path, "episode blueprint")
  except (OSError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  bp_ok, bp_errs = verify_blueprint_doc(bp)
  if not bp_ok:
    print(f"SLIDES_BLOCKED: {'; '.join(bp_errs)}", file=sys.stderr)
    return 2

  if out_dir.exists() and not out_dir.is_dir():
    print(f"Error: --output-dir is not a directory: {out_dir}", file=sys.stderr)
    return 1
  out_dir.mkdir(parents=True, exist_ok=True)

  tools = detect_sandbox_tools()
  raster_errors: list[str] = []
  raster_commands: list[list[str]] = []
  rendered_slides: list[dict] = []

  for sl in bp["slides"]:
    idx = sl["slide_index"]
    prefix = "overlay" if sl["slide_kind"] == "footage_overlay" else "slide"
    svg_path = out_dir / f"{prefix}_{idx:02d}_{sanitize_slug(sl['section_id'])}.svg"
    svg_text = build_slide_svg(sl, bp, embed_captions=bool(args.embed_captions))
    ET.fromstring(svg_text)
    write_text_atomic(svg_path, svg_text)
    svg_sha, svg_sz = sha256_file_streaming(svg_path)

    png_path_str: str | None = None
    png_sha: str | None = None
    if args.rasterize:
      png_path = svg_path.with_suffix(".png")
      ok, cmd, err = rasterize_svg_file(svg_path, png_path, tools, args.rasterizer, bool(args.dry_run))
      raster_commands.append(cmd)
      if not ok:
        raster_errors.append(f"RASTERIZE_FAILED[{sl['section_id']}]: {err}")
      else:
        png_path_str = str(png_path)
        if not args.dry_run and png_path.exists():
          png_sha, _ = sha256_file_streaming(png_path)

    rendered_slides.append({
        "slide_index": idx,
        "section_id": sl["section_id"],
        "slide_kind": sl["slide_kind"],
        "diagram_type": sl["diagram_type"],
        "epistemic_label": sl["epistemic_label"],
        "duration_secs": sl["duration_secs"],
        "background_media": sl.get("background_media", ""),
        "svg_path": str(svg_path),
        "svg_sha256": svg_sha,
        "svg_bytes": svg_sz,
        "png_path": png_path_str,
        "png_sha256": png_sha,
    })

  cover_entry = None
  if bp.get("cover_card", {}).get("enabled"):
    c_svg = out_dir / "cover.svg"
    cover_svg_text = build_cover_svg(bp)
    ET.fromstring(cover_svg_text)
    write_text_atomic(c_svg, cover_svg_text)
    c_sha, c_sz = sha256_file_streaming(c_svg)
    c_png_str = None
    if args.rasterize:
      c_png = out_dir / "cover.png"
      ok, cmd, err = rasterize_svg_file(c_svg, c_png, tools, args.rasterizer, bool(args.dry_run))
      raster_commands.append(cmd)
      if not ok:
        raster_errors.append(f"RASTERIZE_FAILED[cover]: {err}")
      else:
        c_png_str = str(c_png)
    cover_entry = {
        "svg_path": str(c_svg),
        "svg_sha256": c_sha,
        "svg_bytes": c_sz,
        "png_path": c_png_str,
        "intro_secs": bp["cover_card"]["intro_secs"],
    }

  outro_entry = None
  if bp.get("outro_card", {}).get("enabled"):
    o_svg = out_dir / "outro.svg"
    outro_svg_text = build_outro_svg(bp)
    ET.fromstring(outro_svg_text)
    write_text_atomic(o_svg, outro_svg_text)
    o_sha, o_sz = sha256_file_streaming(o_svg)
    o_png_str = None
    if args.rasterize:
      o_png = out_dir / "outro.png"
      ok, cmd, err = rasterize_svg_file(o_svg, o_png, tools, args.rasterizer, bool(args.dry_run))
      raster_commands.append(cmd)
      if not ok:
        raster_errors.append(f"RASTERIZE_FAILED[outro]: {err}")
      else:
        o_png_str = str(o_png)
    outro_entry = {
        "svg_path": str(o_svg),
        "svg_sha256": o_sha,
        "svg_bytes": o_sz,
        "png_path": o_png_str,
        "duration_secs": bp["outro_card"]["duration_secs"],
    }

  passed = len(raster_errors) == 0
  manifest = {
      "schema_version": "1.0",
      "platform": "cue-by-manus",
      "skill": "cue-creator-science-shorts",
      "episode_id": bp["episode_id"],
      "blueprint_digest": bp["blueprint_digest"],
      "visual_mode": bp["production_spec"]["visual_mode"],
      "canvas": {"width": CANVAS_WIDTH, "height": CANVAS_HEIGHT},
      "safe_zone": bp["production_spec"]["safe_zone"],
      "embed_captions": bool(args.embed_captions),
      "rasterized": bool(args.rasterize),
      "dry_run": bool(args.dry_run),
      "passed": passed,
      "status": "SLIDES_READY" if passed else "SLIDES_RASTERIZE_BLOCKED",
      "slide_count": len(rendered_slides),
      "slides": rendered_slides,
      "cover": cover_entry,
      "outro": outro_entry,
      "raster_commands": raster_commands,
      "errors": raster_errors,
  }
  write_json(manifest_out, manifest)
  print(
      f"{manifest['status']}: slides={len(rendered_slides)}, "
      f"rasterized={bool(args.rasterize)}, errors={len(raster_errors)} -> {manifest_out}"
  )
  return 0 if passed else 2


def probe_media_info(media_path: Path, ffprobe_bin: str | None) -> dict | None:
  if not ffprobe_bin or not media_path.exists():
    return None
  try:
    proc = subprocess.run(
        [
            ffprobe_bin,
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(media_path),
        ],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    if proc.returncode == 0:
      return json.loads(proc.stdout)
  except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
    return None
  return None


def probe_media_duration_secs(
    media_path: Path,
    ffprobe_bin: str | None,
    ffmpeg_bin: str | None,
) -> float | None:
  """Measure media duration in seconds via ffprobe, falling back to ffmpeg -i stderr."""
  if not media_path.exists():
    return None
  info = probe_media_info(media_path, ffprobe_bin)
  if isinstance(info, dict):
    raw_dur = (info.get("format") or {}).get("duration")
    if raw_dur is not None:
      try:
        val = float(raw_dur)
        if math.isfinite(val) and val > 0:
          return round(val, 3)
      except (TypeError, ValueError):
        pass
  if ffmpeg_bin:
    try:
      proc = subprocess.run(
          [ffmpeg_bin, "-hide_banner", "-i", str(media_path)],
          capture_output=True,
          text=True,
          timeout=15,
          check=False,
      )
      m = FFMPEG_DURATION_RE.search(proc.stderr or "")
      if m:
        hh, mm, ss, frac = m.groups()
        frac_val = int(frac) / (10 ** len(frac))
        val = int(hh) * 3600 + int(mm) * 60 + int(ss) + frac_val
        if val > 0:
          return round(val, 3)
    except (OSError, subprocess.SubprocessError):
      return None
  return None


def cmd_render_video(args: argparse.Namespace) -> int:
  bp_path = Path(args.blueprint)
  sm_path = Path(args.slides_manifest)
  vid_out = Path(args.video_output)
  rep_out = Path(args.output)
  cap_path = Path(args.captions_file) if args.captions_file else None
  aud_path = Path(args.audio_file) if args.audio_file else None
  amb_path = Path(args.ambient_file) if args.ambient_file else None

  checks: list[tuple[str, Path]] = [
      ("--blueprint", bp_path),
      ("--slides-manifest", sm_path),
      ("--video-output", vid_out),
      ("--output", rep_out),
  ]
  if cap_path is not None:
    checks.append(("--captions-file", cap_path))
  if aud_path is not None:
    checks.append(("--audio-file", aud_path))
  if amb_path is not None:
    checks.append(("--ambient-file", amb_path))

  try:
    ensure_distinct_paths(checks)
    ensure_writable_file_paths([("--video-output", vid_out), ("--output", rep_out)])
    fps = int(parse_finite_float(args.fps, "--fps", 24.0, 60.0))
    target_lufs = parse_finite_float(args.target_lufs, "--target-lufs", -20.0, -14.0)
    ambient_gain_db = parse_finite_float(args.ambient_gain_db, "--ambient-gain-db", -45.0, -10.0)
    bp = read_json(bp_path, "episode blueprint")
    sm = read_json(sm_path, "slides manifest")
    if not isinstance(sm, dict) or not isinstance(sm.get("slides"), list):
      raise TypeError("slides manifest must be a JSON object with a 'slides' array")
  except (OSError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  bp_ok, bp_errs = verify_blueprint_doc(bp)
  if not bp_ok:
    print(f"RENDER_BLOCKED: {'; '.join(bp_errs)}", file=sys.stderr)
    return 2

  block_errors: list[str] = []
  if sm.get("blueprint_digest") != bp.get("blueprint_digest"):
    block_errors.append("SLIDES_BLUEPRINT_MISMATCH: slides manifest does not match current blueprint digest")
  if sm.get("passed") is not True:
    block_errors.append("SLIDES_MANIFEST_NOT_PASSED: slides manifest did not pass")

  # Validate caption, audio, ambient files
  if cap_path is not None and (not cap_path.exists() or not cap_path.is_file() or cap_path.stat().st_size == 0):
    block_errors.append(f"MISSING_OR_EMPTY_CAPTIONS_FILE: {cap_path}")
  if aud_path is not None and (not aud_path.exists() or not aud_path.is_file() or aud_path.stat().st_size == 0):
    block_errors.append(f"MISSING_OR_EMPTY_AUDIO_FILE: {aud_path}")
  if amb_path is not None and (not amb_path.exists() or not amb_path.is_file() or amb_path.stat().st_size == 0):
    block_errors.append(f"MISSING_OR_EMPTY_AMBIENT_FILE: {amb_path}")

  if aud_path is not None and args.silent_preview:
    print("Error: cannot combine --audio-file with --silent-preview", file=sys.stderr)
    return 1

  audio_mode = "external_audio" if aud_path is not None else ("silent_preview" if args.silent_preview else args.tts_engine)
  if audio_mode == "none":
    block_errors.append("NO_AUDIO_SOURCE: provide --audio-file, --tts-engine edge-tts, or --silent-preview")

  tts_voice = (
      clean_text(args.tts_voice)
      if args.tts_voice is not None
      else clean_text(str(bp["production_spec"].get("tts_voice") or DEFAULT_TTS_VOICE))
  )
  tts_rate = (
      clean_text(args.tts_rate)
      if args.tts_rate is not None
      else clean_text(str(bp["production_spec"].get("tts_rate") or DEFAULT_TTS_RATE))
  )
  if not TTS_VOICE_RE.match(tts_voice):
    print(f"Error: --tts-voice must be a valid voice name (e.g. 'id-ID-ArdiNeural'), got {tts_voice!r}", file=sys.stderr)
    return 1
  if not TTS_RATE_RE.match(tts_rate):
    print(f"Error: --tts-rate must include '+' or '-' sign (e.g. '-6%' or '+0%'), got {tts_rate!r}", file=sys.stderr)
    return 1

  tools = detect_sandbox_tools()
  if not args.dry_run:
    if not tools["ffmpeg"]:
      block_errors.append(
          f"MISSING_FFMPEG: install in Cue sandbox via '{tools['ubuntu_install_hints']['ffmpeg_and_rsvg']}'"
      )
    if audio_mode == "edge-tts" and not tools["edge_tts"]:
      block_errors.append(
          f"MISSING_EDGE_TTS: install via '{tools['ubuntu_install_hints']['edge_tts']}' or pass --audio-file"
      )

  # Build visual segment list (cover intro if > 0s + slides + outro if enabled)
  segments: list[dict] = []
  try:
    cover_info = sm.get("cover")
    if cover_info is not None:
      if not isinstance(cover_info, dict):
        raise TypeError("slides manifest 'cover' must be a JSON object or null")
      cover_intro_secs = parse_finite_float(cover_info.get("intro_secs", 0.0), "cover.intro_secs", 0.0, 10.0)
      if cover_intro_secs > 0:
        c_svg = opt_str(cover_info, "svg_path", "", "cover.svg_path")
        c_png = opt_str(cover_info, "png_path", "", "cover.png_path")
        if not c_svg and not c_png:
          raise ValueError("slides manifest 'cover' requires svg_path or png_path when intro_secs > 0")
        segments.append({
            "kind": "still_slide",
            "label": "cover",
            "image_path": c_png or str(Path(c_svg).with_suffix(".png")),
            "svg_path": c_svg,
            "duration_secs": cover_intro_secs,
        })

    for idx_sl, sl in enumerate(sm["slides"]):
      if not isinstance(sl, dict):
        raise TypeError(f"slides_manifest.slides[{idx_sl}] must be a JSON object")
      sec_id = opt_str(sl, "section_id", "", f"slides[{idx_sl}].section_id")
      svg_ref = opt_str(sl, "svg_path", "", f"slides[{idx_sl}].svg_path")
      png_opt = opt_str(sl, "png_path", "", f"slides[{idx_sl}].png_path")
      if not sec_id:
        raise ValueError(f"slides_manifest.slides[{idx_sl}] missing non-empty 'section_id'")
      if not svg_ref and not png_opt:
        raise ValueError(f"slides_manifest.slides[{idx_sl}] ({sec_id}) missing 'svg_path' and 'png_path'")
      sl_dur = parse_finite_float(sl.get("duration_secs"), f"slides[{idx_sl}].duration_secs", 0.1, 60.0)
      png_ref = png_opt or str(Path(svg_ref).with_suffix(".png"))
      if sl.get("slide_kind") == "footage_overlay":
        bg_str = opt_str(sl, "background_media", "", f"slides[{idx_sl}].background_media")
        if not bg_str:
          block_errors.append(f"MISSING_HYBRID_BACKGROUND[{sec_id}]")
        elif not args.dry_run and (not Path(bg_str).exists() or not Path(bg_str).is_file() or Path(bg_str).stat().st_size == 0):
          block_errors.append(f"MISSING_OR_EMPTY_HYBRID_MEDIA[{sec_id}]: {bg_str}")
        segments.append({
            "kind": "hybrid_overlay",
            "label": sec_id,
            "background_path": bg_str,
            "overlay_png_path": png_ref,
            "svg_path": svg_ref,
            "duration_secs": sl_dur,
        })
      else:
        segments.append({
            "kind": "still_slide",
            "label": sec_id,
            "image_path": png_ref,
            "svg_path": svg_ref,
            "duration_secs": sl_dur,
        })

    outro_info = sm.get("outro")
    if outro_info is not None:
      if not isinstance(outro_info, dict):
        raise TypeError("slides manifest 'outro' must be a JSON object or null")
      outro_dur = parse_finite_float(outro_info.get("duration_secs", 0.0), "outro.duration_secs", 0.0, 10.0)
      if outro_dur > 0:
        o_svg = opt_str(outro_info, "svg_path", "", "outro.svg_path")
        o_png = opt_str(outro_info, "png_path", "", "outro.png_path")
        if not o_svg and not o_png:
          raise ValueError("slides manifest 'outro' requires svg_path or png_path when duration_secs > 0")
        segments.append({
            "kind": "still_slide",
            "label": "outro",
            "image_path": o_png or str(Path(o_svg).with_suffix(".png")),
            "svg_path": o_svg,
            "duration_secs": outro_dur,
        })

    if not segments:
      raise ValueError("slides manifest contains no renderable visual segments")
  except (ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  if not args.dry_run:
    for seg in segments:
      p_key = "overlay_png_path" if seg["kind"] == "hybrid_overlay" else "image_path"
      seg_p = Path(seg[p_key])
      if not seg_p.exists() or not seg_p.is_file() or seg_p.stat().st_size == 0:
        block_errors.append(
            f"MISSING_RASTERIZED_PNG[{seg['label']}]: {seg[p_key]} (run render-slides --rasterize first)"
        )

  if block_errors:
    blocked_report = {
        "schema_version": "1.0",
        "platform": "cue-by-manus",
        "skill": "cue-creator-science-shorts",
        "episode_id": bp["episode_id"],
        "passed": False,
        "status": "RENDER_BLOCKED",
        "dry_run": bool(args.dry_run),
        "errors": block_errors,
        "install_hints": tools["ubuntu_install_hints"],
    }
    write_json(rep_out, blocked_report)
    print(f"RENDER_BLOCKED: {len(block_errors)} error(s) -> {rep_out}")
    return 2

  # Build reproducible TTS + FFmpeg command plan
  if not args.dry_run:
    vid_out.parent.mkdir(parents=True, exist_ok=True)
  work_dir = vid_out.parent / f".{sanitize_slug(bp['episode_id'])}_render_work"
  commands_plan: list[dict] = []

  voice_audio_path: Path | None = aud_path
  tts_sub_path: Path | None = None
  exec_errors: list[str] = []
  render_warnings: list[str] = []
  measured_audio_secs: float | None = None

  if audio_mode == "edge-tts":
    narration_txt_path = work_dir / "narration_tts.txt"
    voice_audio_path = work_dir / "voiceover_edge_tts.mp3"
    tts_sub_path = work_dir / "voiceover_edge_tts.srt"
    full_narration = "\n\n".join(sl["narration"] for sl in bp["slides"]) + "\n"
    tts_cmd = [
        tools["edge_tts"] or "edge-tts",
        "--voice",
        tts_voice,
        f"--rate={tts_rate}",
        "--file",
        str(narration_txt_path),
        "--write-media",
        str(voice_audio_path),
        "--write-subtitles",
        str(tts_sub_path),
    ]
    commands_plan.append({"stage": "tts_synthesis", "cmd": tts_cmd})
    if not args.dry_run:
      write_text_atomic(narration_txt_path, full_narration)
      try:
        proc = subprocess.run(tts_cmd, capture_output=True, text=True, timeout=180, check=False)
        if proc.returncode != 0 or not voice_audio_path.exists() or voice_audio_path.stat().st_size == 0:
          exec_errors.append(f"tts_synthesis_FAILED (rc={proc.returncode}): {proc.stderr.strip()[-400:]}")
      except (OSError, subprocess.SubprocessError) as exc:
        exec_errors.append(f"tts_synthesis_EXCEPTION: {exc}")

  if not args.dry_run and not exec_errors and audio_mode in ("edge-tts", "external_audio") and voice_audio_path is not None:
    measured_audio_secs = probe_media_duration_secs(voice_audio_path, tools["ffprobe"], tools["ffmpeg"])
    if measured_audio_secs is not None and measured_audio_secs > 0:
      spoken_indices = [i for i, s in enumerate(segments) if s["label"] not in ("cover", "outro")]
      spoken_sum = sum(segments[i]["duration_secs"] for i in spoken_indices)
      non_spoken_sum = sum(s["duration_secs"] for s in segments if s["label"] in ("cover", "outro"))
      max_spoken_allowed = max(1.0, 60.0 - non_spoken_sum)
      if spoken_indices:
        if measured_audio_secs > max_spoken_allowed + 0.15:
          render_warnings.append(
              f"AUDIO_EXCEEDS_60S_SHORTS_CAP: measured voiceover ({measured_audio_secs:.2f}s) + cover/outro "
              f"({non_spoken_sum:.2f}s) exceeds 60.0s YouTube Shorts cap; audio tail will be trimmed at 60.0s"
          )
        if args.sync_slides_to_audio and spoken_sum > 0:
          target_spoken = min(measured_audio_secs, max_spoken_allowed)
          scale = target_spoken / spoken_sum
          for idx_s in spoken_indices:
            segments[idx_s]["duration_secs"] = max(1.0, round(segments[idx_s]["duration_secs"] * scale, 3))
          new_sum = sum(segments[i]["duration_secs"] for i in spoken_indices)
          delta = round(target_spoken - new_sum, 3)
          if segments[spoken_indices[-1]]["duration_secs"] + delta >= 1.0:
            segments[spoken_indices[-1]]["duration_secs"] = round(
                segments[spoken_indices[-1]]["duration_secs"] + delta, 3
            )
        else:
          if measured_audio_secs > spoken_sum + 0.15:
            extra_needed = measured_audio_secs - spoken_sum
            max_extra = max(0.0, 60.0 - (spoken_sum + non_spoken_sum))
            add_sec = round(min(extra_needed, max_extra), 3)
            if add_sec > 0:
              segments[spoken_indices[-1]]["duration_secs"] = round(
                  segments[spoken_indices[-1]]["duration_secs"] + add_sec, 3
              )
          if abs(measured_audio_secs - spoken_sum) > 1.0:
            sync_hint = (
                f"build-captions --subtitle-sync-file {tts_sub_path}"
                if tts_sub_path and tts_sub_path.exists()
                else f"build-captions --audio-duration-secs {measured_audio_secs:.2f}"
            )
            render_warnings.append(
                f"AUDIO_SLIDE_DURATION_DRIFT: measured voiceover is {measured_audio_secs:.2f}s vs planned "
                f"{spoken_sum:.2f}s; re-sync captions via '{sync_hint}' and pass --sync-slides-to-audio"
            )

  # Assemble single-pass FFmpeg filter_complex command for all visual modes + loudnorm
  total_dur = round(sum(s["duration_secs"] for s in segments), 3)
  ffmpeg_exe = tools["ffmpeg"] or "ffmpeg"
  ff_cmd: list[str] = [ffmpeg_exe, "-y"]
  filter_parts: list[str] = []
  concat_v_labels: list[str] = []
  input_idx = 0

  for seg_i, seg in enumerate(segments):
    dur_str = f"{seg['duration_secs']:.3f}"
    if seg["kind"] == "hybrid_overlay":
      bg_p = Path(seg["background_path"])
      is_video = bg_p.suffix.lower() in VIDEO_EXTS
      if is_video:
        ff_cmd.extend(["-stream_loop", "-1", "-t", dur_str, "-i", str(bg_p)])
      else:
        ff_cmd.extend(["-loop", "1", "-t", dur_str, "-i", str(bg_p)])
      bg_in = input_idx
      input_idx += 1

      ff_cmd.extend(["-loop", "1", "-t", dur_str, "-i", str(seg["overlay_png_path"])])
      ov_in = input_idx
      input_idx += 1

      filter_parts.append(
          f"[{bg_in}:v]scale={CANVAS_WIDTH}:{CANVAS_HEIGHT}:force_original_aspect_ratio=increase,"
          f"crop={CANVAS_WIDTH}:{CANVAS_HEIGHT},fps={fps},setsar=1,setpts=PTS-STARTPTS,format=rgba[bg{seg_i}]"
      )
      filter_parts.append(
          f"[{ov_in}:v]scale={CANVAS_WIDTH}:{CANVAS_HEIGHT},fps={fps},setsar=1,setpts=PTS-STARTPTS,format=rgba[ov{seg_i}]"
      )
      filter_parts.append(
          f"[bg{seg_i}][ov{seg_i}]overlay=0:0:shortest=1:format=auto,"
          f"scale=w=iw:h=ih:out_range=tv,format=yuv420p[v{seg_i}]"
      )
    else:
      ff_cmd.extend(["-loop", "1", "-t", dur_str, "-i", str(seg["image_path"])])
      st_in = input_idx
      input_idx += 1
      filter_parts.append(
          f"[{st_in}:v]scale={CANVAS_WIDTH}:{CANVAS_HEIGHT}:force_original_aspect_ratio=decrease,"
          f"pad={CANVAS_WIDTH}:{CANVAS_HEIGHT}:(ow-iw)/2:(oh-ih)/2,fps={fps},setsar=1,setpts=PTS-STARTPTS,"
          f"scale=w=iw:h=ih:out_range=tv,format=yuv420p[v{seg_i}]"
      )
    concat_v_labels.append(f"[v{seg_i}]")

  filter_parts.append(f"{''.join(concat_v_labels)}concat=n={len(segments)}:v=1:a=0[vcat]")
  v_final_label = "[vcat]"

  if cap_path is not None:
    esc_cap = escape_ffmpeg_filter_path(cap_path)
    sub_filter = f"ass=filename={esc_cap}" if cap_path.suffix.lower() == ".ass" else f"subtitles=filename={esc_cap}"
    filter_parts.append(f"[vcat]{sub_filter},format=yuv420p[vout]")
    v_final_label = "[vout]"

  # Audio inputs & mastering chain (-16 LUFS loudnorm, 48kHz stereo AAC)
  cover_delay_ms = round(float(bp.get("timing", {}).get("cover_intro_secs", 0.0)) * 1000.0)
  if audio_mode == "silent_preview":
    ff_cmd.extend([
        "-f",
        "lavfi",
        "-t",
        f"{total_dur:.3f}",
        "-i",
        "anullsrc=channel_layout=stereo:sample_rate=48000",
    ])
    a_in = input_idx
    input_idx += 1
    filter_parts.append(f"[{a_in}:a]aresample=48000[aout]")
  else:
    assert voice_audio_path is not None
    ff_cmd.extend(["-i", str(voice_audio_path)])
    v_aud_in = input_idx
    input_idx += 1
    voice_chain = f"[{v_aud_in}:a]aresample=48000,aformat=channel_layouts=stereo"
    if cover_delay_ms > 0:
      voice_chain += f",adelay={cover_delay_ms}:all=1"
    voice_chain += f",apad=whole_dur={total_dur:.3f},atrim=0:{total_dur:.3f}[voice]"
    filter_parts.append(voice_chain)

    if amb_path is not None:
      ff_cmd.extend(["-stream_loop", "-1", "-t", f"{total_dur:.3f}", "-i", str(amb_path)])
      amb_in = input_idx
      input_idx += 1
      filter_parts.append(
          f"[{amb_in}:a]aresample=48000,aformat=channel_layouts=stereo,volume={ambient_gain_db:.1f}dB,atrim=0:{total_dur:.3f}[amb]"
      )
      filter_parts.append(
          f"[voice][amb]amix=inputs=2:duration=first:dropout_transition=2:normalize=0,"
          f"loudnorm=I={target_lufs:.1f}:TP=-1.5:LRA=11,aresample=48000[aout]"
      )
    else:
      filter_parts.append(
          f"[voice]loudnorm=I={target_lufs:.1f}:TP=-1.5:LRA=11,aresample=48000[aout]"
      )

  ff_cmd.extend([
      "-filter_complex",
      ";".join(filter_parts),
      "-map",
      v_final_label,
      "-map",
      "[aout]",
      "-c:v",
      "libx264",
      "-pix_fmt",
      "yuv420p",
      "-color_range",
      "tv",
      "-r",
      str(fps),
      "-preset",
      "medium",
      "-crf",
      "20",
      "-c:a",
      "aac",
      "-b:a",
      "192k",
      "-ar",
      "48000",
      "-ac",
      "2",
      "-t",
      f"{total_dur:.3f}",
      "-movflags",
      "+faststart",
      str(vid_out),
  ])
  commands_plan.append({"stage": "ffmpeg_compose_and_loudnorm", "cmd": ff_cmd})

  probed_stats = None
  vid_sha = None
  vid_bytes = 0

  if not args.dry_run and not exec_errors:
    try:
      proc = subprocess.run(ff_cmd, capture_output=True, text=True, timeout=300, check=False)
      if proc.returncode != 0:
        exec_errors.append(f"ffmpeg_compose_and_loudnorm_FAILED (rc={proc.returncode}): {proc.stderr.strip()[-400:]}")
    except (OSError, subprocess.SubprocessError) as exc:
      exec_errors.append(f"ffmpeg_compose_and_loudnorm_EXCEPTION: {exc}")

    if not exec_errors:
      if not vid_out.exists() or vid_out.stat().st_size == 0:
        exec_errors.append(f"EMPTY_RENDER_OUTPUT: {vid_out}")
      else:
        vid_sha, vid_bytes = sha256_file_streaming(vid_out)
        probed_stats = probe_media_info(vid_out, tools["ffprobe"])

  passed = len(exec_errors) == 0
  status = "RENDER_DRY_RUN_READY" if args.dry_run else ("RENDER_COMPLETE" if passed else "RENDER_FAILED")
  report = {
      "schema_version": "1.0",
      "platform": "cue-by-manus",
      "skill": "cue-creator-science-shorts",
      "episode_id": bp["episode_id"],
      "blueprint_digest": bp["blueprint_digest"],
      "passed": passed,
      "status": status,
      "dry_run": bool(args.dry_run),
      "audio_mode": audio_mode,
      "measured_audio_duration_secs": measured_audio_secs,
      "tts_voice": tts_voice if audio_mode == "edge-tts" else None,
      "tts_rate": tts_rate if audio_mode == "edge-tts" else None,
      "tts_subtitles_path": str(tts_sub_path) if tts_sub_path else None,
      "tts_vtt_path": str(tts_sub_path) if tts_sub_path else None,
      "video_spec": {
          "width": CANVAS_WIDTH,
          "height": CANVAS_HEIGHT,
          "fps": fps,
          "video_codec": "libx264",
          "pixel_format": "yuv420p",
          "audio_codec": "aac",
          "audio_sample_rate": 48000,
          "audio_channels": 2,
          "target_lufs": target_lufs,
          "planned_duration_secs": total_dur,
      },
      "video_output": str(vid_out),
      "video_sha256": vid_sha,
      "video_bytes": vid_bytes,
      "probed_media": probed_stats,
      "commands_plan": commands_plan,
      "warnings": render_warnings,
      "errors": exec_errors,
  }
  write_json(rep_out, report)
  print(
      f"{status}: mode={audio_mode}, segments={len(segments)}, "
      f"duration={total_dur:.1f}s, lufs={target_lufs:.1f} -> {rep_out}"
  )
  return 0 if passed else 2


def cmd_build_studio_pack(args: argparse.Namespace) -> int:
  bp_path = Path(args.blueprint)
  vid_path = Path(args.video_file)
  srt_path = Path(args.srt_file)
  cover_path = Path(args.cover_file) if args.cover_file else None
  pack_out = Path(args.output)
  sched_out = Path(args.schedule_output) if args.schedule_output else None
  meta_out = Path(args.youtube_meta_output) if args.youtube_meta_output else None
  facts_out = Path(args.handoff_facts_output) if args.handoff_facts_output else None

  checks: list[tuple[str, Path]] = [
      ("--blueprint", bp_path),
      ("--video-file", vid_path),
      ("--srt-file", srt_path),
      ("--output", pack_out),
  ]
  output_checks: list[tuple[str, Path]] = [("--output", pack_out)]
  if cover_path is not None:
    checks.append(("--cover-file", cover_path))
  if sched_out is not None:
    checks.append(("--schedule-output", sched_out))
    output_checks.append(("--schedule-output", sched_out))
  if meta_out is not None:
    checks.append(("--youtube-meta-output", meta_out))
    output_checks.append(("--youtube-meta-output", meta_out))
  if facts_out is not None:
    checks.append(("--handoff-facts-output", facts_out))
    output_checks.append(("--handoff-facts-output", facts_out))

  try:
    ensure_distinct_paths(checks)
    ensure_writable_file_paths(output_checks)
    if sched_out is not None and not args.publish_at:
      raise ValueError(
          "--schedule-output requires --publish-at (ISO-8601 with timezone, e.g. 2026-12-05T20:00:00+07:00)"
      )
    if args.asset_id is not None and not clean_text(args.asset_id):
      raise ValueError("--asset-id must be non-empty when provided")
    if args.utm_campaign is not None and not clean_text(args.utm_campaign):
      raise ValueError("--utm-campaign must be non-empty when provided")
    if args.channel_account is not None and not clean_text(args.channel_account):
      raise ValueError("--channel-account must be non-empty when provided")
    bp = read_json(bp_path, "episode blueprint")
    if args.publish_at:
      parse_iso_aware(args.publish_at, "--publish-at")
    if args.cta_url and not is_valid_http_url(args.cta_url):
      raise ValueError(f"--cta-url must be a valid http(s) URL, got {args.cta_url!r}")
  except (OSError, ValueError, TypeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1

  bp_ok, bp_errs = verify_blueprint_doc(bp)
  if not bp_ok:
    print(f"PACK_BLOCKED: {'; '.join(bp_errs)}", file=sys.stderr)
    return 2

  block_errors: list[str] = []
  for label, fp in (("VIDEO", vid_path), ("SRT", srt_path)):
    if not fp.exists() or not fp.is_file():
      block_errors.append(f"MISSING_{label}_FILE: {fp}")
    elif fp.stat().st_size == 0:
      block_errors.append(f"EMPTY_{label}_FILE: {fp}")
  if cover_path is not None and (not cover_path.exists() or not cover_path.is_file() or cover_path.stat().st_size == 0):
    block_errors.append(f"MISSING_OR_EMPTY_COVER_FILE: {cover_path}")

  if args.sponsored and not clean_text(args.sponsor_name or ""):
    block_errors.append("MISSING_SPONSOR_NAME: --sponsored requires --sponsor-name")

  ep_id = bp["episode_id"]
  asset_id = clean_text(args.asset_id) if args.asset_id is not None else f"yt_short_{sanitize_slug(ep_id)}"
  utm_campaign = (
      clean_text(args.utm_campaign) if args.utm_campaign is not None else f"bukucatatanlm_{sanitize_slug(ep_id)}"
  )
  channel_account = (
      clean_text(args.channel_account) if args.channel_account is not None else clean_text(str(bp["channel"]["handle"]))
  )
  yt_meta = bp["youtube_metadata"]
  title = yt_meta["title"]
  hashtags = yt_meta["hashtags"]
  sources = bp["epistemic"]["sources"]
  scope_boundary = bp["epistemic"]["scope_boundary"]
  mechanism_summary = yt_meta["mechanism_summary"]

  description = build_gen2_description(
      mechanism_summary=mechanism_summary,
      scope_boundary=scope_boundary,
      sources=sources,
      hashtags=hashtags,
      sponsored=bool(args.sponsored),
      sponsor_name=args.sponsor_name or "",
  )
  if args.sponsored and FTC_DISCLOSURE_RE.search(description) is None:
    description = f"Paid partnership with {clean_text(args.sponsor_name or '')} (#ad).\n\n{description}"
  if len(description) > 5000:
    block_errors.append(
        f"DESCRIPTION_EXCEEDS_YOUTUBE_CAP: {len(description)} chars > 5000 YouTube Shorts ProQ limit"
    )

  if block_errors:
    print(f"PACK_BLOCKED: {'; '.join(block_errors)}", file=sys.stderr)
    return 2

  media_files = [str(vid_path), str(srt_path)]
  if cover_path is not None:
    media_files.append(str(cover_path))

  # Compatible 1:1 with ProQ (cue-creator-production-qa audit-repurpose & build-manifest)
  repurpose_pack = {
      "pillar_id": f"pil_{sanitize_slug(ep_id)}",
      "pillar_title": title,
      "sponsored": bool(args.sponsored),
      "sponsor_name": clean_text(args.sponsor_name or "") if args.sponsored else "",
      "utm_campaign": utm_campaign,
      "derivatives": [
          {
              "asset_id": asset_id,
              "platform": "youtube_shorts",
              "title": title,
              "body": description,
              "hashtags": hashtags,
              "cta_url": clean_text(args.cta_url or ""),
              "media_files": media_files,
              "license_cleared": True if args.license_cleared else None,
          }
      ],
  }
  write_json(pack_out, repurpose_pack)

  # Optional release_schedule.json compatible 1:1 with beacon (cue-creator-delivery-ops stage-release)
  if sched_out is not None:
    schedule_item = {
        "asset_id": asset_id,
        "platform": "youtube_shorts",
        "channel_account": channel_account,
        "publish_at": args.publish_at.strip(),
        "sponsor_approval_confirmed": bool(args.sponsor_approval_confirmed) if args.sponsored else True,
    }
    write_json(sched_out, [schedule_item])

  # Optional YouTube Studio upload metadata JSON
  if meta_out is not None:
    upload_meta = {
        "schema_version": "1.0",
        "platform": "cue-by-manus",
        "channel_handle": channel_account,
        "episode_id": ep_id,
        "asset_id": asset_id,
        "title": title,
        "description": description,
        "category": "Education",
        "language": "id",
        "keywords": yt_meta["keywords"],
        "hashtags": hashtags,
        "recommended_publish_slot": bp["channel"]["recommended_publish_slot_wib"],
        "video_file": str(vid_path),
        "srt_file": str(srt_path),
        "cover_file": str(cover_path) if cover_path else None,
        "visual_mode": bp["production_spec"]["visual_mode"],
        "format_tier": bp["production_spec"]["format_tier"],
        "sources": sources,
    }
    write_json(meta_out, upload_meta)

  # Optional /cue-dream-group-orchestrator compatible verified_facts.json (for 5-agent squad Option B)
  if facts_out is not None:
    vid_sha, vid_sz = sha256_file_streaming(vid_path)
    srt_sha, _ = sha256_file_streaming(srt_path)
    handoff_facts = [
        {
            "statement": (
                f"Built @BukuCatatanLM Science Short '{ep_id}' ({bp['production_spec']['visual_mode']}, "
                f"{bp['timing']['total_duration_secs']:.1f}s, {bp['epistemic']['source_count']} scientific source(s))"
            ),
            "evidence": str(bp_path),
        },
        {
            "statement": f"Rendered video asset '{asset_id}' ({vid_sz} bytes, sha256={vid_sha[:16]}...) and safe-zone SRT (sha256={srt_sha[:16]}...)",
            "evidence": str(vid_path),
        },
        {
            "statement": f"Generated ProQ-compatible repurpose pack for '{asset_id}' ready for production_qa.py audit-repurpose & build-manifest",
            "evidence": str(pack_out),
        },
    ]
    write_json(facts_out, handoff_facts)

  print(f"OK: Built ProQ/Beacon studio pack for '{asset_id}' ({len(media_files)} media files) -> {pack_out}")
  return 0


def build_parser() -> argparse.ArgumentParser:
  parser = argparse.ArgumentParser(
      description="Cue by Manus @BukuCatatanLM Science Shorts Studio CLI"
  )
  sub = parser.add_subparsers(dest="command", required=True)

  p_doc = sub.add_parser("doctor", help="Inspect Cue Ubuntu sandbox rendering binaries and fonts")
  p_doc.add_argument("--require-render-tools", action="store_true")
  p_doc.add_argument("--now-iso", default=None)
  p_doc.add_argument("--output", required=True)

  p_plan = sub.add_parser("plan-episode", help="Validate channel DNA and compile episode_blueprint.json")
  p_plan.add_argument("--script-file", default=None)
  p_plan.add_argument("--audit-file", default=None)
  p_plan.add_argument("--research-brief", default=None)
  p_plan.add_argument("--episode-spec", default=None)
  p_plan.add_argument("--visual-mode", default=None, choices=sorted(VISUAL_MODES))
  p_plan.add_argument("--format-tier", default=None, choices=sorted(FORMAT_TIERS))
  p_plan.add_argument("--wpm", type=int, default=DEFAULT_WPM)
  p_plan.add_argument("--channel-handle", default=None)
  p_plan.add_argument("--watermark", default=None)
  p_plan.add_argument("--now-iso", default=None)
  p_plan.add_argument("--output", required=True)
  p_plan.add_argument("--markdown-output", default=None)

  p_cap = sub.add_parser("build-captions", help="Generate ProQ-compliant .srt and safe-zone y=74%%-85%% .ass captions")
  p_cap.add_argument("--blueprint", required=True)
  p_cap.add_argument("--timings-file", default=None)
  p_cap.add_argument("--subtitle-sync-file", default=None)
  p_cap.add_argument("--audio-duration-secs", type=float, default=None)
  p_cap.add_argument("--subtitle-font", default=DEFAULT_SUBTITLE_FONT)
  p_cap.add_argument("--max-line-chars", type=int, default=28)
  p_cap.add_argument("--max-lines", type=int, default=2)
  p_cap.add_argument("--max-cps", type=float, default=22.0)
  p_cap.add_argument("--output", required=True)
  p_cap.add_argument("--ass-output", default=None)
  p_cap.add_argument("--report-output", default=None)

  p_sl = sub.add_parser("render-slides", help="Render 1080x1920 vector SVG slides (and optional rasterized PNGs)")
  p_sl.add_argument("--blueprint", required=True)
  p_sl.add_argument("--output-dir", required=True)
  p_sl.add_argument("--embed-captions", action="store_true")
  p_sl.add_argument("--rasterize", action="store_true")
  p_sl.add_argument("--rasterizer", default="auto", choices=["auto", "rsvg-convert", "chromium"])
  p_sl.add_argument("--dry-run", action="store_true")
  p_sl.add_argument("--output", required=True)

  p_vid = sub.add_parser("render-video", help="Compose 1080x1920 25fps -16 LUFS Short MP4 (or dry-run plan)")
  p_vid.add_argument("--blueprint", required=True)
  p_vid.add_argument("--slides-manifest", required=True)
  p_vid.add_argument("--captions-file", default=None)
  p_vid.add_argument("--audio-file", default=None)
  p_vid.add_argument("--tts-engine", default="edge-tts", choices=["edge-tts", "none"])
  p_vid.add_argument("--tts-voice", default=None)
  p_vid.add_argument("--tts-rate", default=None)
  p_vid.add_argument("--silent-preview", action="store_true")
  p_vid.add_argument("--sync-slides-to-audio", action="store_true")
  p_vid.add_argument("--ambient-file", default=None)
  p_vid.add_argument("--ambient-gain-db", type=float, default=-24.0)
  p_vid.add_argument("--target-lufs", type=float, default=DEFAULT_TARGET_LUFS)
  p_vid.add_argument("--fps", type=int, default=DEFAULT_FPS)
  p_vid.add_argument("--dry-run", action="store_true")
  p_vid.add_argument("--video-output", required=True)
  p_vid.add_argument("--output", required=True)

  p_pk = sub.add_parser("build-studio-pack", help="Emit ProQ repurpose_pack.json, Beacon schedule, and YouTube metadata")
  p_pk.add_argument("--blueprint", required=True)
  p_pk.add_argument("--video-file", required=True)
  p_pk.add_argument("--srt-file", required=True)
  p_pk.add_argument("--cover-file", default=None)
  p_pk.add_argument("--asset-id", default=None)
  p_pk.add_argument("--sponsored", action="store_true")
  p_pk.add_argument("--sponsor-name", default="")
  p_pk.add_argument("--sponsor-approval-confirmed", action="store_true")
  p_pk.add_argument("--license-cleared", action="store_true")
  p_pk.add_argument("--publish-at", default=None)
  p_pk.add_argument("--channel-account", default=None)
  p_pk.add_argument("--utm-campaign", default=None)
  p_pk.add_argument("--cta-url", default=None)
  p_pk.add_argument("--output", required=True)
  p_pk.add_argument("--schedule-output", default=None)
  p_pk.add_argument("--youtube-meta-output", default=None)
  p_pk.add_argument("--handoff-facts-output", default=None)

  return parser


def main() -> int:
  parser = build_parser()
  args = parser.parse_args()
  dispatch = {
      "doctor": cmd_doctor,
      "plan-episode": cmd_plan_episode,
      "build-captions": cmd_build_captions,
      "render-slides": cmd_render_slides,
      "render-video": cmd_render_video,
      "build-studio-pack": cmd_build_studio_pack,
  }
  try:
    return dispatch[args.command](args)
  except (OSError, ValueError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 1


if __name__ == "__main__":
  sys.exit(main())
