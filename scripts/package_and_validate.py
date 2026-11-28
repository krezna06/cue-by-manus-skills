#!/usr/bin/env python3
"""Validate all Cue by Manus skills against the Agent Skills / Manus spec
and package each skill into upload-ready .skill and .zip archives plus a
combined multi-skill pack zip.

Pure Python 3 stdlib only.
"""

import ast
import json
import re
import shutil
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = ROOT / "skills"
CREATOR_SKILLS_DIR = ROOT / "content-creator-studio" / "skills"
SKILL_ROOTS = (SKILLS_DIR, CREATOR_SKILLS_DIR)
DIST_DIR = ROOT / "dist"

NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ALLOWED_FRONTMATTER_KEYS = frozenset({
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
})
REQUIRED_HEADINGS = (
    "## Overview",
    "## Dependencies",
    "## Quick Start",
    "## Utility Scripts",
    "## Common Mistakes",
)


def parse_frontmatter(text: str) -> tuple[dict, str]:
  """Parse minimal YAML frontmatter (scalars, >- folded blocks, 1-level maps)."""
  lines = text.splitlines()
  if not lines or lines[0].strip() != "---":
    raise ValueError("Missing opening '---' YAML frontmatter delimiter")

  end_idx = None
  for i in range(1, len(lines)):
    if lines[i].strip() == "---":
      end_idx = i
      break
  if end_idx is None:
    raise ValueError("Missing closing '---' YAML frontmatter delimiter")

  fm_lines = lines[1:end_idx]
  body = "\n".join(lines[end_idx + 1 :])

  data: dict = {}
  i = 0
  while i < len(fm_lines):
    line = fm_lines[i]
    if not line.strip() or line.lstrip().startswith("#"):
      i += 1
      continue
    if line.startswith(" "):
      raise ValueError(f"Unexpected indented line in frontmatter: {line!r}")
    if ":" not in line:
      raise ValueError(f"Invalid frontmatter line (missing ':'): {line!r}")

    key, rest = line.split(":", 1)
    key = key.strip()
    rest = rest.strip()

    if rest in (">-", ">", "|-", "|"):
      block_parts = []
      i += 1
      while i < len(fm_lines) and (fm_lines[i].startswith("  ") or not fm_lines[i].strip()):
        block_parts.append(fm_lines[i].strip())
        i += 1
      joiner = " " if rest.startswith(">") else "\n"
      data[key] = joiner.join(p for p in block_parts if p).strip()
      continue

    if rest == "":
      nested = {}
      i += 1
      while i < len(fm_lines) and (fm_lines[i].startswith("  ") or not fm_lines[i].strip()):
        subline = fm_lines[i].strip()
        if subline and not subline.startswith("#"):
          if ":" not in subline:
            raise ValueError(f"Invalid nested YAML line: {subline!r}")
          sk, sv = subline.split(":", 1)
          nested[sk.strip()] = sv.strip().strip('"').strip("'")
        i += 1
      data[key] = nested
      continue

    data[key] = rest.strip('"').strip("'")
    i += 1

  return data, body


def audit_python_stdlib_only(py_file: Path) -> list[str]:
  """Ensure bundled Cue sandbox scripts compile cleanly in memory (no __pycache__ pollution) and use stdlib only."""
  errors = []
  raw_bytes = py_file.read_bytes()
  if b"\r\n" in raw_bytes:
    errors.append(f"{py_file.name}: contains CRLF line endings (must be LF for Ubuntu Cue sandbox)")

  source = raw_bytes.decode("utf-8")
  try:
    compile(source, str(py_file), "exec")
    tree = ast.parse(source, filename=str(py_file))
  except SyntaxError as exc:
    return [f"Syntax/compile error in {py_file.name}: {exc}"]

  stdlib = set(sys.stdlib_module_names)

  for node in ast.walk(tree):
    if isinstance(node, ast.Import):
      for alias in node.names:
        top = alias.name.split(".")[0]
        if top not in stdlib:
          errors.append(f"{py_file.name}: non-stdlib import {alias.name!r}")
    elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
      top = node.module.split(".")[0]
      if top not in stdlib:
        errors.append(f"{py_file.name}: non-stdlib from-import {node.module!r}")
  return errors


def validate_skill_dir(skill_dir: Path) -> list[str]:
  errors = []
  skill_md = skill_dir / "SKILL.md"
  if not skill_md.exists():
    return [f"{skill_dir.name}: missing SKILL.md"]

  raw_md = skill_md.read_bytes()
  if b"\r\n" in raw_md:
    errors.append(f"{skill_dir.name}/SKILL.md: contains CRLF line endings (must be LF)")

  text = raw_md.decode("utf-8")
  line_count = len(text.splitlines())
  if line_count >= 500:
    errors.append(f"{skill_dir.name}: SKILL.md has {line_count} lines (must be < 500 for progressive disclosure)")

  est_tokens = int(len(text.split()) * 1.35)
  if est_tokens >= 5000:
    errors.append(f"{skill_dir.name}: SKILL.md estimated tokens ({est_tokens}) exceeds 5000-token limit")

  for fpath in iter_clean_skill_files(skill_dir):
    raw_f = fpath.read_bytes()
    if b"\r\n" in raw_f:
      errors.append(f"{skill_dir.name}/{fpath.relative_to(skill_dir).as_posix()}: contains CRLF line endings")
    content = raw_f.decode("utf-8")
    if re.search(r"[A-Za-z]:\\", content):
      errors.append(f"{skill_dir.name}/{fpath.relative_to(skill_dir).as_posix()}: contains hardcoded Windows drive path")

  if "\t" in text.split("---", 2)[1] if text.count("---") >= 2 else False:
    errors.append(f"{skill_dir.name}: YAML frontmatter contains tab characters")

  try:
    fm, body = parse_frontmatter(text)
  except ValueError as exc:
    return [f"{skill_dir.name}: {exc}"]

  unknown_keys = sorted(set(fm.keys()) - ALLOWED_FRONTMATTER_KEYS)
  if unknown_keys:
    errors.append(f"{skill_dir.name}: unexpected frontmatter key(s): {', '.join(unknown_keys)}")

  name = fm.get("name", "")
  if not isinstance(name, str) or not name:
    errors.append(f"{skill_dir.name}: missing 'name' in frontmatter")
  else:
    if len(name) > 64:
      errors.append(f"{skill_dir.name}: name exceeds 64 chars ({len(name)})")
    if not NAME_RE.match(name):
      errors.append(f"{skill_dir.name}: name {name!r} fails lowercase+hyphen regex")
    if name != skill_dir.name:
      errors.append(f"{skill_dir.name}: frontmatter name {name!r} != directory name {skill_dir.name!r}")

  desc = fm.get("description", "")
  if not isinstance(desc, str) or not desc.strip():
    errors.append(f"{skill_dir.name}: missing 'description'")
  else:
    if len(desc) > 1024:
      errors.append(f"{skill_dir.name}: description exceeds 1024 chars ({len(desc)})")
    if "cue by manus" not in desc.lower():
      errors.append(f"{skill_dir.name}: description must explicitly mention 'Cue by Manus'")

  compat = fm.get("compatibility", "")
  if not isinstance(compat, str) or "cue by manus" not in compat.lower():
    errors.append(f"{skill_dir.name}: compatibility must explicitly target 'Cue by Manus'")
  elif len(compat) > 500:
    errors.append(f"{skill_dir.name}: compatibility exceeds 500 chars ({len(compat)})")

  meta = fm.get("metadata", {})
  if not isinstance(meta, dict) or meta.get("target_platform") != "Cue by Manus":
    errors.append(f"{skill_dir.name}: metadata.target_platform must be 'Cue by Manus'")

  for heading in REQUIRED_HEADINGS:
    if heading not in body:
      errors.append(f"{skill_dir.name}: missing required heading {heading!r}")

  # Check referenced scripts/ and references/ paths exist on disk
  for rel_ref in sorted(set(re.findall(r"(?:scripts|references|assets|templates)/[A-Za-z0-9_.\-/]+", body))):
    cleaned = rel_ref.rstrip(".,;:`'\")")
    if not (skill_dir / cleaned).exists():
      errors.append(f"{skill_dir.name}: broken relative reference {cleaned!r} in SKILL.md")

  # Audit every Python script in scripts/
  scripts_dir = skill_dir / "scripts"
  py_files = list(scripts_dir.glob("*.py")) if scripts_dir.exists() else []
  if not py_files:
    errors.append(f"{skill_dir.name}: expected at least one Python CLI script in scripts/")
  for pyf in py_files:
    errors.extend(audit_python_stdlib_only(pyf))

  return errors


def iter_clean_skill_files(skill_dir: Path):
  for path in sorted(skill_dir.rglob("*")):
    if path.is_dir():
      continue
    if "__pycache__" in path.parts or path.suffix in (".pyc", ".pyo", ".tmp"):
      continue
    yield path


def write_posix_zip_entry(zf: zipfile.ZipFile, file_path: Path, arcname: str) -> None:
  """Write file into zip with Linux/POSIX metadata, LF line endings, and proper permissions."""
  raw = file_path.read_bytes()
  if file_path.suffix in (".py", ".md", ".txt", ".json", ".yaml", ".yml", ".sh"):
    raw = raw.replace(b"\r\n", b"\n")

  st = file_path.stat()
  mtime = time.localtime(st.st_mtime)
  zi = zipfile.ZipInfo(
      filename=arcname,
      date_time=(max(1980, mtime.tm_year), mtime.tm_mon, mtime.tm_mday, mtime.tm_hour, mtime.tm_min, mtime.tm_sec),
  )
  zi.compress_type = zipfile.ZIP_DEFLATED
  zi.create_system = 3  # Unix / Linux (Cue Ubuntu sandbox)
  is_exec = file_path.suffix in (".py", ".sh") and "scripts" in file_path.parts
  posix_mode = 0o100755 if is_exec else 0o100644
  zi.external_attr = posix_mode << 16
  zf.writestr(zi, raw)


def cleanup_pycache(skills_dir: Path) -> None:
  for cache_dir in skills_dir.rglob("__pycache__"):
    if cache_dir.is_dir():
      shutil.rmtree(cache_dir, ignore_errors=True)


def package_skills(skill_dirs: list[Path]) -> list[Path]:
  for root_dir in SKILL_ROOTS:
    if root_dir.exists():
      cleanup_pycache(root_dir)
  DIST_DIR.mkdir(parents=True, exist_ok=True)
  created: list[Path] = []

  for sdir in skill_dirs:
    for ext in (".skill", ".zip"):
      arc_path = DIST_DIR / f"{sdir.name}{ext}"
      with zipfile.ZipFile(arc_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in iter_clean_skill_files(sdir):
          arcname = (Path(sdir.name) / file_path.relative_to(sdir)).as_posix()
          write_posix_zip_entry(zf, file_path, arcname)
      created.append(arc_path)

  pack_path = DIST_DIR / "cue-by-manus-useful-skills-pack.zip"
  with zipfile.ZipFile(pack_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for sdir in skill_dirs:
      for file_path in iter_clean_skill_files(sdir):
        arcname = (Path(sdir.name) / file_path.relative_to(sdir)).as_posix()
        write_posix_zip_entry(zf, file_path, arcname)
  created.append(pack_path)

  creator_dirs = [s for s in skill_dirs if s.name.startswith("cue-creator-")]
  if creator_dirs:
    creator_pack_path = DIST_DIR / "cue-creator-studio-squad-pack.zip"
    with zipfile.ZipFile(creator_pack_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
      for sdir in creator_dirs:
        for file_path in iter_clean_skill_files(sdir):
          arcname = (Path(sdir.name) / file_path.relative_to(sdir)).as_posix()
          write_posix_zip_entry(zf, file_path, arcname)
    created.append(creator_pack_path)

  # Verify archive integrity, POSIX metadata, executable bits, and LF line endings
  for arc in created:
    with zipfile.ZipFile(arc, "r") as zf:
      bad = zf.testzip()
      if bad is not None:
        raise RuntimeError(f"Corrupt entry {bad!r} in {arc}")
      names = set(zf.namelist())
      if arc.name == "cue-by-manus-useful-skills-pack.zip":
        for sdir in skill_dirs:
          expected = f"{sdir.name}/SKILL.md"
          if expected not in names:
            raise RuntimeError(f"Missing {expected} in {arc}")
      elif arc.name == "cue-creator-studio-squad-pack.zip":
        for sdir in creator_dirs:
          expected = f"{sdir.name}/SKILL.md"
          if expected not in names:
            raise RuntimeError(f"Missing {expected} in {arc}")
      else:
        skill_name = arc.stem
        expected = f"{skill_name}/SKILL.md"
        if expected not in names:
          raise RuntimeError(f"Missing {expected} in {arc}")

      for zi in zf.infolist():
        if zi.create_system != 3:
          raise RuntimeError(f"Non-Unix create_system={zi.create_system} for {zi.filename} in {arc}")
        mode = (zi.external_attr >> 16) & 0o777
        if "/scripts/" in zi.filename and zi.filename.endswith(".py") and mode != 0o755:
          raise RuntimeError(f"Expected 0o755 on {zi.filename} in {arc}, got {oct(mode)}")
        data = zf.read(zi.filename)
        if b"\r\n" in data:
          raise RuntimeError(f"CRLF line ending found in {zi.filename} inside {arc}")

  return created


def main() -> int:
  existing_roots = [r for r in SKILL_ROOTS if r.exists()]
  if not existing_roots:
    print(f"Error: no skill root directories found under {ROOT}", file=sys.stderr)
    return 1

  skill_dirs: list[Path] = []
  seen_names: dict[str, Path] = {}
  for root_dir in existing_roots:
    for p in sorted(root_dir.iterdir()):
      if not p.is_dir():
        continue
      if p.name in seen_names:
        print(
            f"Error: duplicate skill directory {p.name!r} in {seen_names[p.name]} and {p}",
            file=sys.stderr,
        )
        return 1
      seen_names[p.name] = p
      skill_dirs.append(p)

  skill_dirs.sort(key=lambda p: p.name)
  if not skill_dirs:
    print("Error: no skill directories found", file=sys.stderr)
    return 1

  all_errors = []
  summary = []
  for sdir in skill_dirs:
    errs = validate_skill_dir(sdir)
    all_errors.extend(errs)
    summary.append({"skill": sdir.name, "valid": len(errs) == 0, "errors": errs})

  if all_errors:
    for err in all_errors:
      print(f"FAIL: {err}", file=sys.stderr)
    return 1

  archives = package_skills(skill_dirs)
  manifest = {
      "target_platform": "Cue by Manus",
      "skill_count": len(skill_dirs),
      "skills": [s["skill"] for s in summary],
      "skill_paths": {sdir.name: sdir.relative_to(ROOT).as_posix() for sdir in skill_dirs},
      "archives": [a.name for a in archives],
  }
  manifest_path = DIST_DIR / "manifest.json"
  with open(manifest_path, "w", encoding="utf-8", newline="\n") as f:
    f.write(json.dumps(manifest, indent=2) + "\n")
  print(f"OK: Validated {len(skill_dirs)} Cue by Manus skills and built {len(archives)} archives in {DIST_DIR}")
  return 0


if __name__ == "__main__":
  sys.exit(main())
