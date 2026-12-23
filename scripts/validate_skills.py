#!/usr/bin/env python3
"""Validate every skill in skills/ against the Agent Skills format and repository rules.

Checks:
  * each skill directory contains SKILL.md with YAML frontmatter
  * frontmatter has `name` (kebab-case, <= 64 chars, equals directory name) and `description` (<= 250 chars)
  * token budgets: the skill listing (all descriptions), each SKILL.md body and the always-on baseline stay
    under fixed character caps, because the listing and the baseline are loaded on every turn
  * SKILL.md stays under 500 lines (progressive disclosure: move detail to references/)
  * every `references/...` path mentioned in SKILL.md exists
  * every `ccs-*` skill referenced in any markdown file exists
  * no em dashes, en dashes, arrows, emojis, smart quotes or invisible characters in any text file
    (four proof operators are allowed inside Rattle and AnTT code only)
  * JSON manifests parse and agree on versions

Exit code 0 when everything passes, 1 otherwise.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = ROOT / "skills"
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SKILL_REF_RE = re.compile(r"`(ccs-[a-z0-9-]+)`")
REFERENCE_PATH_RE = re.compile(r"`?(references/[A-Za-z0-9_./-]+\.md)`?")
BANNED_CHARS = re.compile(
    "["
    "\u2013\u2014"            # en dash, em dash
    "\u2018\u2019\u201c\u201d"  # smart quotes
    "\u2026\u00a0"            # ellipsis character, non-breaking space
    "\u200b-\u200d\ufeff"     # zero-width characters and BOM inside text
    "\u202a-\u202e\u2066-\u2069"  # bidirectional controls
    "\u2190-\u21ff"           # arrows block
    "\u27f0-\u27ff"           # supplemental arrows A
    "\u2900-\u297f"           # supplemental arrows B
    "\u2b00-\u2bff"           # misc symbols and arrows
    "\U0001f300-\U0001faff"   # emoji and pictographs
    "\u2600-\u27bf"           # misc symbols and dingbats
    "]"
)
# Rattle contracts and AnTT proofs have no ASCII spelling for these operators, so they are allowed as code
# only: in .antt and .rt files and inside ```antt or ```rattle fences. Prose stays under the full ban.
PROOF_OPERATORS = str.maketrans("", "", "\u2190\u2192\u2194\u21a6")
PROOF_SUFFIXES = {".antt", ".rt"}
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
BINARY_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".zip", ".pdf", ".woff", ".woff2"}
MAX_LINES = 500
# Token budgets (characters; roughly 4 characters per token). Claude Code keeps the skill listing
# within about 1% of the context window and drops descriptions of rarely used skills when it
# overflows, so every description must be short and the listing as a whole must stay small.
MAX_DESCRIPTION = 250
MAX_LISTING_CHARS = 14_000          # sum of all skill descriptions
MAX_BODY_CHARS = 12_000             # SKILL.md after the frontmatter, loaded whole when invoked
MAX_BASELINE_CHARS = 5_000          # context/STANDARDS.md, shipped as AGENTS.md and loaded every turn
MAX_AGENT_DESCRIPTION = 300


def proof_code_lines(lines: list[str]) -> set[int]:
    """Indexes of lines inside closed Markdown fences whose info string is exactly antt or rattle."""
    inside, start, marker, is_proof = set(), None, "", False
    for index, line in enumerate(lines):
        fence = FENCE_RE.match(line)
        if start is None:
            if fence and not (fence[1][0] == "`" and "`" in fence[2]):
                start, marker, is_proof = index, fence[1], fence[2].strip() in ("antt", "rattle")
        elif fence and fence[1][0] == marker[0] and len(fence[1]) >= len(marker) and not fence[2].strip():
            if is_proof:
                inside.update(range(start + 1, index))
            start = None
    return inside


def parse_frontmatter(text: str) -> dict | None:
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---", 4)
    if end == -1:
        return None
    return yaml.safe_load(text[4:end])


def main() -> int:
    errors: list[str] = []
    listing_chars = 0
    skill_names = sorted(p.name for p in SKILLS_DIR.iterdir() if p.is_dir())

    for name in skill_names:
        skill_md = SKILLS_DIR / name / "SKILL.md"
        if not skill_md.is_file():
            errors.append(f"{name}: missing SKILL.md")
            continue
        text = skill_md.read_text(encoding="utf-8")
        meta = parse_frontmatter(text)
        if not isinstance(meta, dict):
            errors.append(f"{name}: missing or invalid YAML frontmatter")
            continue
        fm_name = meta.get("name")
        desc = meta.get("description")
        if fm_name != name:
            errors.append(f"{name}: frontmatter name {fm_name!r} does not match directory")
        if not isinstance(fm_name, str) or not NAME_RE.match(fm_name) or len(fm_name) > 64:
            errors.append(f"{name}: name must be kebab-case and at most 64 characters")
        if not isinstance(desc, str) or not desc.strip():
            errors.append(f"{name}: description is required")
        elif len(desc) > MAX_DESCRIPTION:
            errors.append(f"{name}: description is {len(desc)} chars (max {MAX_DESCRIPTION})")
        elif "<" in desc or ">" in desc:
            errors.append(f"{name}: description must not contain angle brackets")
        if isinstance(desc, str):
            listing_chars += len(desc)
        body = text.split("\n---", 1)[1] if "\n---" in text else text
        if len(body) > MAX_BODY_CHARS:
            errors.append(f"{name}: SKILL.md body is {len(body)} chars (max {MAX_BODY_CHARS}); move detail to references/")
        line_count = text.count("\n") + 1
        if line_count > MAX_LINES:
            errors.append(f"{name}: SKILL.md has {line_count} lines (max {MAX_LINES})")
        for ref in set(REFERENCE_PATH_RE.findall(text)):
            if not (SKILLS_DIR / name / ref).is_file():
                errors.append(f"{name}: referenced file {ref} does not exist")

    if listing_chars > MAX_LISTING_CHARS:
        errors.append(f"skill listing is {listing_chars} chars of descriptions (max {MAX_LISTING_CHARS})")
    baseline = ROOT / "context" / "STANDARDS.md"
    if baseline.is_file() and len(baseline.read_text(encoding="utf-8")) > MAX_BASELINE_CHARS:
        errors.append(f"context/STANDARDS.md is {len(baseline.read_text(encoding='utf-8'))} chars (max {MAX_BASELINE_CHARS})")
    for agent in sorted((ROOT / "agents").glob("ccs-*.md")):
        meta = parse_frontmatter(agent.read_text(encoding="utf-8"))
        adesc = meta.get("description", "") if isinstance(meta, dict) else ""
        if not adesc or len(adesc) > MAX_AGENT_DESCRIPTION:
            errors.append(f"agents/{agent.name}: description must be 1 to {MAX_AGENT_DESCRIPTION} chars (is {len(adesc)})")

    known = set(skill_names) | {p.stem for p in (ROOT / "agents").glob("ccs-*.md")}
    for md in ROOT.rglob("*.md"):
        if ".git" in md.parts or ".agent-scratch" in md.parts:
            continue
        text = md.read_text(encoding="utf-8")
        rel = md.relative_to(ROOT)
        for ref in set(SKILL_REF_RE.findall(text)):
            if ref not in known and not ref.endswith("-"):
                errors.append(f"{rel}: references unknown skill `{ref}`")

    # Professional text style applies to every text file in the repository, not only Markdown.
    for path in ROOT.rglob("*"):
        if not path.is_file() or ".git" in path.parts or ".agent-scratch" in path.parts or path.suffix.lower() in BINARY_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        rel = path.relative_to(ROOT)
        text = text[1:] if text.startswith("\ufeff") else text  # a BOM at the very start is allowed
        lines = text.splitlines()
        proof_lines = proof_code_lines(lines) if path.suffix == ".md" else set()
        for lineno, line in enumerate(lines, start=1):
            if lineno - 1 in proof_lines or path.suffix in PROOF_SUFFIXES:
                line = line.translate(PROOF_OPERATORS)
            match = BANNED_CHARS.search(line)
            if match:
                errors.append(f"{rel}:{lineno}: banned character U+{ord(match.group()):04X}")

    versions = {}
    for manifest in [".claude-plugin/plugin.json", ".claude-plugin/marketplace.json", "gemini-extension.json"]:
        path = ROOT / manifest
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{manifest}: {exc}")
            continue
        if BANNED_CHARS.search(path.read_text(encoding="utf-8")):
            errors.append(f"{manifest}: banned character")
        if "version" in data:
            versions[manifest] = data["version"]
    if len(set(versions.values())) > 1:
        errors.append(f"manifest versions disagree: {versions}")

    if errors:
        print(f"FAIL: {len(errors)} problem(s) in {len(skill_names)} skills")
        for e in errors:
            print(f"  - {e}")
        return 1
    print(f"OK: {len(skill_names)} skills validated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
