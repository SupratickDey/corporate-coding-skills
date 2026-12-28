#!/usr/bin/env python3
"""Find the layout and accessibility faults in a .pptx file that a reader would notice.

Errors (exit 1):   text that does not fit its box, shapes outside the slide, overlapping text, text under 12 pt,
                   missing, empty or repeated titles, empty placeholders, pictures, charts and tables without alt text
Warnings:          more than 75 words of visible text on a slide, more than two font families

Text height is estimated from real font metrics, so keep looking at a render too. The check needs the deck's
fonts, or metric-compatible ones, and says so when one is missing. Contrast is not measured here: check the
theme with check_theme.py from ccs-visual-design. Grouped shapes and SmartArt are not checked. Text on a picture is allowed.

Usage: check_deck.py FILE.pptx
Exit codes: 0 no errors, 1 errors, 2 unreadable input. Needs python-pptx and Pillow, and fc-match for fonts.
"""

from __future__ import annotations

import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

from PIL import ImageFont
from pptx import Presentation
from pptx.oxml.ns import qn

MIN_SIZE, MAX_WORDS, LINE = 12, 75, 1.2
EMU = 12700  # per point
COMPATIBLE = {"georgia": "gelasio", "calibri": "carlito", "cambria": "caladea", "arial": "liberation sans", "times new roman": "liberation serif"}
FILE_NAME = re.compile(r"\S+\.(png|jpe?g|gif|svg|bmp|tiff?|emf|wmf|webp)", re.IGNORECASE)
CJK_RE = re.compile("([\u3000-\u30ff\u3400-\u9fff\uf900-\ufaff\uff00-\uffef])")
missing_fonts: set[str] = set()


@lru_cache(maxsize=None)
def font_file(family: str, bold: bool) -> str:
    pattern = f"{family}:bold" if bold else family
    try:
        found = subprocess.run(["fc-match", "-f", "%{family}|%{file}", pattern], capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        raise SystemExit("error: fc-match is needed to measure text") from None
    name, path = found.split("|", 1)
    if not {family.lower(), COMPATIBLE.get(family.lower(), "")} & {part.strip().lower() for part in name.split(",")}:
        missing_fonts.add(family)
    return path


@lru_cache(maxsize=None)
def font(family: str, bold: bool, size: float):
    return ImageFont.truetype(font_file(family, bold), round(size * 10))


def theme_fonts(prs) -> dict[str, str]:
    from lxml import etree

    part = next(r.target_part for r in prs.slide_master.part.rels.values() if r.reltype.endswith("/theme"))
    root = etree.fromstring(part.blob)
    return {key: root.find(f".//{qn('a:' + tag)}/{qn('a:latin')}").get("typeface") for key, tag in (("+mj-lt", "majorFont"), ("+mn-lt", "minorFont"))}


def level_styles(shape, level: int):
    """The list styles that this shape inherits, nearest first."""
    tag = qn(f"a:lvl{level + 1}pPr")
    chain = [shape]
    if shape.is_placeholder:
        index, kind = shape.placeholder_format.idx, shape.placeholder_format.type
        layout = shape.part.slide_layout
        chain += [s for s in layout.placeholders if s.placeholder_format.idx == index]
        chain += [s for s in layout.slide_master.placeholders if s.placeholder_format.type == kind]
    for item in chain:
        styles = item._element.find(".//" + qn("a:lstStyle"))
        if styles is not None and styles.find(tag) is not None:
            yield styles.find(tag)
    if shape.is_placeholder:
        is_title = "TITLE" in str(shape.placeholder_format.type) and "SUB" not in str(shape.placeholder_format.type)
        style = shape.part.slide_layout.slide_master._element.find(".//" + qn("p:titleStyle" if is_title else "p:bodyStyle"))
        if style is not None and style.find(tag) is not None:
            yield style.find(tag)


def paragraph_style(shape, paragraph) -> tuple[float, int, float]:
    """Default size in points, left margin in EMU and inherited space before in points for a paragraph."""
    size, margin, before = None, None, None
    own = paragraph._p.pPr
    if own is not None and own.get("marL"):
        margin = int(own.get("marL"))
    for style in level_styles(shape, paragraph.level):
        defaults = style.find(qn("a:defRPr"))
        if size is None and defaults is not None and defaults.get("sz"):
            size = int(defaults.get("sz")) / 100
        if margin is None and style.get("marL") is not None:
            margin = int(style.get("marL"))
        points = style.find(qn("a:spcBef") + "/" + qn("a:spcPts"))
        if before is None and points is not None:
            before = int(points.get("val")) / 100
    return size or 18, margin or 0, before or 0.0


def pieces(text: str):
    """Units that stay on one line: words, and single characters in Chinese and Japanese. Yields (unit, space before)."""
    for index, word in enumerate(text.split(" ")):
        for number, part in enumerate(p for p in CJK_RE.split(word) if p):
            yield part, bool(index) and number == 0


def measure(frame, width: float, fonts, family: str, style) -> tuple[float, float, float]:
    """Estimated text height and widest line in points, and the smallest font size, for text that is `width` points wide.

    `style` gives a paragraph's default size in points, left margin in EMU and space before in points.
    """
    fit = frame._txBody.find(qn("a:bodyPr") + "/" + qn("a:normAutofit"))
    scale = int(fit.get("fontScale", 100000)) / 100000 if fit is not None else 1.0
    tighter = int(fit.get("lnSpcReduction", 0)) / 100000 if fit is not None else 0.0
    height, widest, smallest = 0.0, 0.0, 999.0
    for number, paragraph in enumerate(frame.paragraphs):
        default, margin, inherited = style(paragraph)
        room, indent = width - margin / EMU, margin / EMU
        x, lines, largest = 0.0, 1, 0.0
        for run in paragraph.runs:
            size = (run.font.size.pt if run.font.size else default) * scale
            name = run.font.name or family
            face = font(fonts.get(name, name), bool(run.font.bold), size)
            largest = max(largest, size)
            if run.text.strip():
                smallest = min(smallest, size)
            space = face.getlength(" ") / 10
            for part, spaced in pieces(run.text.replace("\v", " \n ")):
                if part == "\n":
                    x, lines = 0.0, lines + 1
                    continue
                length = face.getlength(part) / 10
                before = space if spaced and x else 0
                if x and x + before + length > room and frame.word_wrap is not False:
                    x, lines, before = 0.0, lines + 1, 0
                x += before + length
                widest = max(widest, x + indent)
        spacing = paragraph.line_spacing
        if spacing is None or isinstance(spacing, float):
            line = (largest or default * scale) * LINE * max(0.1, (spacing or 1.0) - tighter)
        else:
            line = spacing.pt
        height += lines * line
        gap = paragraph.space_before
        if number:
            height += gap.pt if gap is not None and hasattr(gap, "pt") else inherited
    return height, widest, smallest


def table_height(table, fonts) -> tuple[float, float, int]:
    """Estimated height of a table in points, its smallest font size and its number of words."""
    total, smallest, words = 0.0, 999.0, 0
    for row in table.rows:
        tallest = row.height / EMU
        for column, cell in zip(table.columns, row.cells):
            if cell.is_spanned or not cell.text_frame.text.strip():
                continue
            width = (column.width - cell.margin_left - cell.margin_right) / EMU
            height, _, size = measure(cell.text_frame, width, fonts, fonts["+mn-lt"], lambda _: (18, 0, 0.0))
            if not cell.is_merge_origin:
                tallest = max(tallest, height + (cell.margin_top + cell.margin_bottom) / EMU)
            smallest, words = min(smallest, size), words + len(cell.text_frame.text.split())
        total += tallest
    return total, smallest, words


def check(path: str) -> tuple[list[str], list[str]]:
    prs = Presentation(path)
    fonts = theme_fonts(prs)
    errors, warnings, titles, families = [], [], {}, set()
    for number, slide in enumerate(prs.slides, start=1):
        where = f"slide {number}"
        title = slide.shapes.title
        text = title.text_frame.text.strip() if title is not None else ""
        if not text:
            errors.append(f"{where}: no title")
        elif text.lower() in titles:
            errors.append(f"{where}: same title as slide {titles[text.lower()]}")
        titles.setdefault(text.lower(), number)
        areas, words = [], 0
        for shape in slide.shapes:
            label = f"{where}, {shape.name!r}"
            if shape.left < -EMU or shape.top < -EMU or shape.left + shape.width > prs.slide_width + EMU or shape.top + shape.height > prs.slide_height + EMU:
                errors.append(f"{label}: outside the slide")
            is_graphic = shape.shape_type is not None and shape._element.tag in (qn("p:pic"), qn("p:graphicFrame"))
            if is_graphic:
                alt = (shape._element.xpath(".//p:cNvPr")[0].get("descr") or "").strip()
                if not alt or FILE_NAME.fullmatch(alt):  # python-pptx fills in the file name
                    errors.append(f"{label}: no alt text" + (f", only the file name {alt!r}" if alt else ""))
            if getattr(shape, "has_table", False) and shape.has_table:
                height, smallest, count = table_height(shape.table, fonts)
                words += count
                if smallest < MIN_SIZE:
                    errors.append(f"{label}: text at {smallest:g} pt, minimum {MIN_SIZE}")
                bottom = shape.top / EMU + height
                if bottom > prs.slide_height / EMU:
                    errors.append(f"{label}: the table needs about {height:.0f} pt of height and runs off the slide")
                areas.append((label, shape.left / EMU, shape.top / EMU, (shape.left + shape.width) / EMU, bottom))
            elif getattr(shape, "has_chart", False) and shape.has_chart:
                areas.append((label, shape.left / EMU, shape.top / EMU, (shape.left + shape.width) / EMU, (shape.top + shape.height) / EMU))
            if not shape.has_text_frame:
                continue
            content = shape.text_frame.text.strip()
            if not content:
                if shape.is_placeholder:
                    errors.append(f"{label}: empty placeholder")
                continue
            words += len(content.split())
            families |= {fonts.get(r.font.name, r.font.name) for p in shape.text_frame.paragraphs for r in p.runs if r.font.name}
            frame = shape.text_frame
            is_title = shape.is_placeholder and "TITLE" in str(shape.placeholder_format.type) and "SUB" not in str(shape.placeholder_format.type)
            inner = (shape.width - frame.margin_left - frame.margin_right) / EMU
            height, widest, smallest = measure(frame, inner, fonts, fonts["+mj-lt" if is_title else "+mn-lt"], lambda p, s=shape: paragraph_style(s, p))
            room = (shape.height - frame.margin_top - frame.margin_bottom) / EMU
            if height > room * 1.02 + 1:
                errors.append(f"{label}: text needs about {height:.0f} pt of height, the box has {room:.0f}")
            if widest > inner + 1 and shape.width > 0:
                errors.append(f"{label}: a word or line is wider than its box")
            if smallest < MIN_SIZE:
                errors.append(f"{label}: text at {smallest:.3g} pt, minimum {MIN_SIZE}")
            anchor = str(frame.vertical_anchor)
            slack = max(0, shape.height / EMU - height)
            top = shape.top / EMU + (slack if "BOTTOM" in anchor else slack / 2 if "MIDDLE" in anchor else 0)
            areas.append((label, shape.left / EMU, top, shape.left / EMU + min(widest, shape.width / EMU), top + height))
        for i, (first, l1, t1, r1, b1) in enumerate(areas):
            for second, l2, t2, r2, b2 in areas[i + 1 :]:
                if min(r1, r2) - max(l1, l2) > 2 and min(b1, b2) - max(t1, t2) > 3:
                    errors.append(f"{first}: overlaps {second.split(', ', 1)[1]}")
        if words > MAX_WORDS:
            warnings.append(f"{where}: {words} words, aim for at most {MAX_WORDS}")
    families |= set(fonts.values())
    if len(families) > 2:
        warnings.append(f"{len(families)} font families: {', '.join(sorted(families))}")
    warnings += [f"font {name!r} is not installed, so its text was measured with a substitute" for name in sorted(missing_fonts)]
    return errors, warnings


def main() -> int:
    if len(sys.argv) != 2 or not Path(sys.argv[1]).is_file():
        print("usage: check_deck.py FILE.pptx", file=sys.stderr)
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
