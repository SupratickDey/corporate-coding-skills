#!/usr/bin/env python3
"""Fail when files contain characters banned from a professional codebase.

Banned: em dash, en dash, emojis and pictographs, arrow characters, smart quotes,
the ellipsis character, check marks and crosses, decorative bullets, non-breaking,
soft-hyphen and zero-width characters, and bidirectional control characters.

Exception: Rattle contracts and AnTT proofs have no ASCII spelling for four arrow operators
(U+2190, U+2192, U+2194, U+21A6). They pass anywhere in .antt and .rt files (comments too) and inside
closed Markdown fences tagged antt or rattle that are indented by at most three spaces.
Fences are tracked line by line, without list or HTML comment structure, so an antt fence that is
left open there exempts these four characters up to the next closing fence.

Usage:
    check_text_style.py [--allow GLOB ...] [--fix] FILE [FILE ...]
    check_text_style.py .git/COMMIT_EDITMSG        # as a commit-msg hook

Options:
    --allow GLOB   Skip files matching the glob (repeatable), for locale files or Unicode fixtures.
    --fix          Replace characters that have a safe ASCII equivalent in place (em and en
                   dashes, ellipsis, non-breaking, soft-hyphen and zero-width characters).
                   Smart quotes, emojis and arrows are reported but must be fixed by hand.

Exit codes: 0 clean, 1 violations found, 2 usage error.
"""

from __future__ import annotations

import argparse
import re
import fnmatch
import sys
from pathlib import Path

RANGES: list[tuple[int, int, str]] = [
    (0x2013, 0x2013, "en dash"),
    (0x2014, 0x2014, "em dash"),
    (0x2018, 0x2019, "smart single quote"),
    (0x201C, 0x201D, "smart double quote"),
    (0x2026, 0x2026, "ellipsis character"),
    (0x00A0, 0x00A0, "non-breaking space"),
    (0x00AD, 0x00AD, "soft hyphen"),
    (0x2022, 0x2022, "decorative bullet"),
    (0x2060, 0x2060, "word joiner"),
    (0x200B, 0x200D, "zero-width character"),
    (0xFEFF, 0xFEFF, "byte order mark inside text"),
    (0x202A, 0x202E, "bidirectional control character"),
    (0x2066, 0x2069, "bidirectional isolate character"),
    (0x2190, 0x21FF, "arrow"),
    (0x2794, 0x27BF, "arrow or dingbat"),
    (0x27F0, 0x27FF, "arrow"),
    (0x2900, 0x297F, "arrow"),
    (0x2B00, 0x2BFF, "arrow or symbol"),
    (0x2600, 0x2793, "symbol or dingbat"),
    (0x1F000, 0x1FAFF, "emoji or pictograph"),
    (0xFE0F, 0xFE0F, "emoji variation selector"),
]

# Characters --fix may replace safely. Quotes are excluded on purpose: replacing a smart
# quote inside a string literal can change the program's syntax, so quotes, emojis and
# arrows must be fixed by hand.
ASCII_FIXES = {
    "\u2013": "-",
    "\u2026": "...",
    "\u00a0": " ",
    "\u200b": "",
    "\u200c": "",
    "\u200d": "",
    "\u00ad": "",
    "\u2060": "",
}
EM_DASH_RE = re.compile("[ \t]*\u2014[ \t]*")

BINARY_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".zip", ".gz", ".tar", ".jar",
    ".woff", ".woff2", ".ttf", ".otf", ".eot", ".mp4", ".mov", ".mp3", ".wav", ".so", ".dll",
    ".exe", ".bin", ".class", ".pyc", ".parquet", ".avro", ".db", ".sqlite",
}


PROOF_OPERATORS = {"\u2190", "\u2192", "\u2194", "\u21a6"}
PROOF_SUFFIXES = {".antt", ".rt"}
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")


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


def classify(ch: str) -> str | None:
    code = ord(ch)
    for low, high, label in RANGES:
        if low <= code <= high:
            return label
    return None


def check_file(path: Path, fix: bool) -> list[str]:
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return []  # binary or non-UTF-8 file; out of scope
    problems = []
    lines = text.splitlines()
    proof_lines = proof_code_lines(lines) if path.suffix.lower() == ".md" else set()
    for lineno, line in enumerate(lines, start=1):
        is_proof_code = lineno - 1 in proof_lines or path.suffix.lower() in PROOF_SUFFIXES
        for col, ch in enumerate(line, start=1):
            if is_proof_code and ch in PROOF_OPERATORS:
                continue
            if lineno == 1 and col == 1 and ch == "\ufeff":
                continue  # a byte order mark at the very start of a file is allowed
            label = classify(ch)
            if label:
                problems.append(f"{path}:{lineno}:{col}: {label} U+{ord(ch):04X}")
    if fix and problems:
        fixed = EM_DASH_RE.sub(" - ", text)
        fixed = "".join(ASCII_FIXES.get(ch, ch) for ch in fixed)
        if fixed != text:
            path.write_text(fixed, encoding="utf-8")
            problems = [p for p in check_file(path, fix=False)]
    return problems


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="*")
    parser.add_argument("--allow", action="append", default=[], help="glob of files to skip")
    parser.add_argument("--fix", action="store_true", help="replace characters with ASCII equivalents where safe")
    args = parser.parse_args(argv)
    if not args.files:
        parser.print_usage(sys.stderr)
        return 2

    problems: list[str] = []
    for name in args.files:
        path = Path(name)
        if not path.is_file() or path.suffix.lower() in BINARY_SUFFIXES:
            continue
        if any(fnmatch.fnmatch(name, pattern) for pattern in args.allow):
            continue
        problems.extend(check_file(path, args.fix))

    for problem in problems:
        print(problem)
    if problems:
        print(f"{len(problems)} banned character(s) found. Use plain ASCII punctuation and words.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
