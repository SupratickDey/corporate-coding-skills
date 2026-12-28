#!/usr/bin/env python3
"""Find the structure and accessibility faults in a .docx file.

Errors (exit 1):   no headings, skipped heading levels, empty headings, pictures without alt text,
                   tables without a repeated header row, a contents field without entries or page numbers
Warnings:          whole bold lines that act as headings, runs of empty paragraphs used as spacing,
                   more than two font families, text under 9 pt, no document title in the properties

Reads the body, including tables and content controls, not headers, footers or text boxes. Page breaks and clipping need a look at a render.

Usage: check_document.py FILE.docx
Exit codes: 0 no errors, 1 errors, 2 unreadable input. Needs python-docx.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import docx
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

FILE_NAME = re.compile(r"\S+\.(png|jpe?g|gif|svg|bmp|tiff?|emf|wmf|webp)", re.IGNORECASE)


def check(path: str) -> tuple[list[str], list[str]]:
    document = docx.Document(path)
    errors, warnings, families, previous, headings, empty_run = [], [], set(), 0, 0, 0
    if not (document.core_properties.title or "").strip():
        warnings.append("no title in the document properties")
    paragraphs = [Paragraph(p, document._body) for p in document.element.body.iter(qn("w:p"))
                  if not any(True for _ in p.iterancestors(qn("w:txbxContent")))]
    for number, paragraph in enumerate(paragraphs, start=1):
        in_table = any(True for _ in paragraph._p.iterancestors(qn("w:tc")))
        text, style = paragraph.text.strip(), paragraph.style.name
        short = text[:50]
        if match := re.fullmatch(r"Heading (\d)", style):
            level, headings = int(match.group(1)), headings + 1
            if not text:
                errors.append(f"paragraph {number}: empty heading")
            if level > previous + 1:
                errors.append(f"paragraph {number}: heading level {level} after {previous}: {short!r}")
            previous = level
        elif text and not in_table and style == "Normal" and len(text) < 80 and not text.endswith((".", ":", ";", ",")) and all(r.bold for r in paragraph.runs if r.text.strip()):
            warnings.append(f"paragraph {number}: bold line used as a heading: {short!r}")
        has_content = text or paragraph._p.findall(".//" + qn("w:drawing")) or paragraph._p.findall(".//" + qn("w:br")) or paragraph._p.findall(".//" + qn("w:fldChar")) or in_table
        empty_run = 0 if has_content else empty_run + 1
        if empty_run == 2:
            warnings.append(f"paragraph {number}: empty paragraphs used as spacing: set space before or after in the style")
        size = paragraph.style.font.size
        for run in paragraph.runs:
            if run.font.name:
                families.add(run.font.name)
            actual = run.font.size or size
            if run.text.strip() and actual is not None and actual.pt < 9:
                warnings.append(f"paragraph {number}: text at {actual.pt:g} pt")
                break
        if text and paragraph.style.font.name:
            families.add(paragraph.style.font.name)
    if not headings:
        errors.append("no headings: use the Heading styles, not bold text")
    body = document.element.body
    for number, picture in enumerate(body.iter(qn("wp:docPr")), start=1):
        alt = (picture.get("descr") or "").strip()
        if not alt or FILE_NAME.fullmatch(alt):
            errors.append(f"picture {number}: no alt text")
    for number, table in enumerate(document.tables, start=1):
        mark = table.rows[0]._tr.find(".//" + qn("w:tblHeader")) if len(table.rows) else None
        if len(table.rows) > 1 and (mark is None or mark.get(qn("w:val")) in ("0", "false", "off")):
            errors.append(f"table {number}: the first row is not marked as a repeated header")
    if any("TOC" in (node.text or "") for node in body.iter(qn("w:instrText"))):
        entries = [p.text.strip() for p in paragraphs if p.style.name.lower().startswith("toc ") and p.text.strip()]
        if not entries:
            errors.append("the contents field has no entries: update it before you send the file")
        elif any(not re.search(r"(\d|[\t ][ivxlc]+)$", entry, re.IGNORECASE) for entry in entries):
            errors.append("a contents entry has no page number: update the field before you send the file")
    if len(families) > 2:
        warnings.append(f"{len(families)} font families: {', '.join(sorted(families))}")
    return errors, warnings


def main() -> int:
    if len(sys.argv) != 2 or not Path(sys.argv[1]).is_file():
        print("usage: check_document.py FILE.docx", file=sys.stderr)
        return 2
    try:
        errors, warnings = check(sys.argv[1])
    except Exception as exc:  # any malformed file: report it, never pass it
        print(f"error: cannot read {sys.argv[1]}: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    for line in errors:
        print(f"error: {line}")
    for line in warnings:
        print(f"warning: {line}")
    print(f"{len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
