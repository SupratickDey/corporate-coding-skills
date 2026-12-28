"""Build an editable, themed Word document with python-docx, and a PDF from it.

Every look comes from a named style, so a person can restyle the document in Word. Headings are real headings, table
headers repeat, pictures need alt text, and the contents page is a real field with its page numbers filled in.

    from doc_kit import Document
    doc = Document("boardroom", title="Third depot: business case", subtitle="For decision", meta="October 2026")
    doc.contents()
    doc.heading("Recommendation")
    doc.text("Approve the third depot. It brings **every region** above target.")
    doc.save("case.docx", pdf=True)

Needs python-docx 1.2 or later. `contents` and `pdf` need LibreOffice, and `contents` needs pdfinfo from poppler-utils.
Themes come from ccs-visual-design (assets/themes.json) or a path you pass.
"""

from __future__ import annotations

import datetime
import json
import re
import subprocess
import tempfile
from pathlib import Path

import docx
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Emu, Inches, Mm, Pt, RGBColor

THEMES = Path(__file__).resolve().parents[2] / "ccs-visual-design" / "assets" / "themes.json"
# Bookmarks become named destinations, which tell the page of each heading.
PDF_FILTER = 'pdf:writer_pdf_Export:{"ExportBookmarksToPDFDestination":{"type":"boolean","value":"true"}}'
PAGES = {"A4": (Mm(210), Mm(297)), "Letter": (Inches(8.5), Inches(11))}


def load_theme(name: str, path: Path | str | None = None) -> dict:
    source = Path(path) if path else THEMES
    if not source.is_file():
        raise FileNotFoundError(f"{source} not found: install ccs-visual-design or pass themes_path")
    themes = json.loads(source.read_text(encoding="utf-8"))
    if name not in themes:
        raise ValueError(f"unknown theme {name!r}, choose from {', '.join(themes)}")
    return themes[name]


def element(tag: str, **attributes: str):
    node = OxmlElement(tag)
    for key, value in attributes.items():
        node.set(qn("w:" + key), str(value))
    return node


class Document:
    def __init__(self, theme: str = "boardroom", title: str = "", subtitle: str = "", meta: str = "", page: str = "A4",
                 cover: bool = True, lang: str = "en-US", themes_path: Path | str | None = None):
        self.theme = load_theme(theme, themes_path)
        if int(self.theme["bg"][1:3], 16) < 128:
            raise ValueError(f"theme {theme!r} is for screens: a document needs a light theme")
        if not title.strip() or len(title) > 255:
            raise ValueError("a document needs a title of at most 255 characters")
        self.title, self.lang = title, lang
        self.doc = docx.Document()
        self.headings: list[tuple[int, str, str]] = []
        self._contents = None
        self._counts = {"Table": 0, "Figure": 0}
        self._set_page(page)
        self._set_styles()
        properties = self.doc.core_properties
        properties.title, properties.language, properties.author, properties.comments = title, lang, "", ""
        properties.last_modified_by = ""
        properties.created = properties.modified = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
        if cover:
            self._cover(title, subtitle, meta)
        else:
            self._masthead(title, subtitle, meta)
        self._running_text(cover)

    # ----- page and styles -----

    def _set_page(self, page: str) -> None:
        section = self.doc.sections[0]
        section.page_width, section.page_height = PAGES[page]
        section.left_margin = section.right_margin = Inches(1.1)  # about 75 characters a line at 11 pt
        section.top_margin, section.bottom_margin = Inches(1.0), Inches(0.95)
        section.header_distance = section.footer_distance = Inches(0.45)
        self.width = section.page_width - section.left_margin - section.right_margin

    def _style(self, name: str, size: float, colour: str, font: str = "body", bold: bool = False, before: float = 0, after: float = 0,
               line: float = 1.0, keep: bool = False, base: str | None = None):
        styles = self.doc.styles
        style = styles[name] if name in [s.name for s in styles] else styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        if base:
            style.base_style = styles[base]
        family = self.theme[f"{font}_font"]
        style.font.name, style.font.size, style.font.bold, style.font.italic = family, Pt(size), bold, False
        style.font.color.rgb = RGBColor.from_string(self.theme[colour].lstrip("#"))
        fonts = style.element.get_or_add_rPr().find(qn("w:rFonts"))
        for key in list(fonts.attrib):  # theme fonts would win over the named font
            if "Theme" in key:
                del fonts.attrib[key]
        for key in ("ascii", "hAnsi", "cs", "eastAsia"):
            fonts.set(qn("w:" + key), family)
        layout = style.paragraph_format
        layout.space_before, layout.space_after, layout.line_spacing = Pt(before), Pt(after), line
        layout.keep_with_next, layout.widow_control = keep, True
        for border in style.element.findall(".//" + qn("w:pBdr")):
            border.getparent().remove(border)
        for spacing in style.element.findall(".//" + qn("w:rPr") + "/" + qn("w:spacing")):
            spacing.getparent().remove(spacing)
        return style

    def _set_styles(self) -> None:
        self._style("Normal", 11, "text", after=8, line=1.3)
        self._style("Title", 34, "text", "heading", after=10, line=1.05)
        self._style("Subtitle", 16, "muted", after=6, line=1.2)
        self._style("Heading 1", 20, "text", "heading", before=26, after=8, line=1.1, keep=True)
        self._style("Heading 2", 14, "accent_text", bold=True, before=16, after=4, line=1.15, keep=True)
        self._style("Heading 3", 11, "text", bold=True, before=10, after=2, line=1.2, keep=True)
        for name in ("List Bullet", "List Number"):
            self._style(name, 11, "text", after=4, line=1.3)
        self._style("Caption", 9.5, "muted", before=4, after=14, line=1.2)
        self._style("Table Title", 10.5, "text", bold=True, before=12, after=5, line=1.2, keep=True, base="Normal")
        self._style("Table Text", 10, "text", before=3, after=3, line=1.1, base="Normal")
        self._style("Header", 9, "muted")
        self._style("Footer", 9, "muted")
        callout = self._style("Callout", 11.5, "text", before=12, after=14, line=1.3, base="Normal")
        properties = callout.element.get_or_add_pPr()
        borders = element("w:pBdr")
        for side in ("top", "left", "bottom", "right"):  # a border in the fill colour is the padding
            borders.append(element(f"w:{side}", val="single", sz="4", space="8", color=self.theme["surface"].lstrip("#")))
        self._insert(properties, borders)
        self._insert(properties, element("w:shd", val="clear", color="auto", fill=self.theme["surface"].lstrip("#")))
        callout.paragraph_format.left_indent = callout.paragraph_format.right_indent = Pt(9)
        for level, indent in ((1, 0), (2, 14)):
            style = self._style(f"TOC {level}", 11, "text" if level == 1 else "muted", after=5, line=1.2, base="Normal")
            style.paragraph_format.left_indent = Pt(indent)
            style.paragraph_format.tab_stops.add_tab_stop(self.width, WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.SPACES)
        defaults = self.doc.styles.element.find(".//" + qn("w:rPrDefault") + "/" + qn("w:rPr"))
        language = defaults.find(qn("w:lang"))
        if language is None:
            language = element("w:lang")
            defaults.append(language)
        language.set(qn("w:val"), self.lang)

    @staticmethod
    def _insert(properties, node) -> None:
        """Adds a paragraph property at the place that the schema requires."""
        later = ("w:shd", "w:tabs", "w:suppressAutoHyphens", "w:spacing", "w:ind", "w:contextualSpacing", "w:jc", "w:outlineLvl")
        names = {qn(name) for name in later if qn(name) != node.tag}
        position = next((i for i, child in enumerate(properties) if child.tag in names), len(properties))
        properties.insert(position, node)

    # ----- front matter -----

    def _cover(self, title: str, subtitle: str, meta: str) -> None:
        """A full-width colour panel with the title, then the document details below it."""
        table = self.doc.add_table(rows=1, cols=1)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False
        cell = table.cell(0, 0)
        cell.width = self.width
        table.rows[0].height = Inches(5.6)
        properties = cell._tc.get_or_add_tcPr()
        properties.append(element("w:shd", val="clear", color="auto", fill=self.theme["primary"].lstrip("#")))
        margins = element("w:tcMar")
        for side in ("top", "left", "bottom", "right"):
            margins.append(element(f"w:{side}", w="560", type="dxa"))
        properties.append(margins)
        properties.append(element("w:vAlign", val="bottom"))
        self._coloured(cell.paragraphs[0], title, "Title", "on_primary")
        if subtitle:
            self._coloured(cell.add_paragraph(), subtitle, "Subtitle", "on_primary_muted")
        table._tbl.tblPr.append(element("w:tblCaption", val="Title panel"))
        spacer = self.doc.add_paragraph()
        spacer.paragraph_format.space_after = Pt(10)
        for line in filter(None, meta.split("\n")):
            self.doc.add_paragraph(line, style="Subtitle").paragraph_format.space_after = Pt(2)
        self.page_break()

    def _coloured(self, paragraph, text: str, style: str, colour: str) -> None:
        paragraph.style = self.doc.styles[style]
        paragraph.add_run(text).font.color.rgb = RGBColor.from_string(self.theme[colour].lstrip("#"))

    def _masthead(self, title: str, subtitle: str, meta: str) -> None:
        self.doc.add_paragraph(title, style="Title").runs[0].font.size = Pt(26)
        line = "  |  ".join(filter(None, (subtitle, meta.replace("\n", "  |  "))))
        if line:
            self.doc.add_paragraph(line, style="Subtitle").runs[0].font.size = Pt(11.5)

    def _running_text(self, cover: bool) -> None:
        section = self.doc.sections[0]
        section.different_first_page_header_footer = cover
        paragraph = section.footer.paragraphs[0]
        paragraph.paragraph_format.tab_stops.clear_all()
        paragraph.style.paragraph_format.tab_stops.clear_all()
        paragraph.paragraph_format.tab_stops.add_tab_stop(self.width, WD_TAB_ALIGNMENT.RIGHT)
        paragraph.add_run(f"{self.title}\t")
        self._field(paragraph, "PAGE", "1")

    @staticmethod
    def _field(paragraph, code: str, result: str = "") -> None:
        for kind in ("begin", "code", "separate", "result", "end"):
            run = paragraph.add_run()
            if kind == "code":
                node = element("w:instrText")
                node.set(qn("xml:space"), "preserve")
                node.text = f" {code} "
                run._r.append(node)
            elif kind == "result":
                run.text = result
            else:
                run._r.append(element("w:fldChar", fldCharType=kind))

    def contents(self) -> None:
        """A contents page for heading levels 1 and 2. `save` fills in the page numbers."""
        self.doc.add_paragraph("Contents", style="Table Title").runs[0].font.size = Pt(20)
        self._contents = self.doc.add_paragraph()
        self.page_break()

    def _fill_contents(self, pages: dict[int, int]) -> None:
        entries = [(i, *h) for i, h in enumerate(self.headings) if h[0] <= 2]
        anchor = self._contents
        for old in getattr(self, "_entries", []):
            old._p.getparent().remove(old._p)
        self._entries = []
        for position, (index, level, text, mark) in enumerate(entries):
            paragraph = anchor.insert_paragraph_before(style=f"TOC {level}")
            self._entries.append(paragraph)
            if position == 0:
                for kind, code in (("begin", ""), ("code", ' TOC \\o "1-2" \\h \\z \\u '), ("separate", "")):
                    run = paragraph.add_run()
                    if code:
                        node = element("w:instrText")
                        node.set(qn("xml:space"), "preserve")
                        node.text = code
                        run._r.append(node)
                    else:
                        run._r.append(element("w:fldChar", fldCharType=kind))
            link = element("w:hyperlink", anchor=mark, history="1")
            for part in (text, "\t", str(pages.get(index, ""))):
                run = paragraph.add_run(part)
                link.append(run._r)
            paragraph._p.append(link)
            if position == len(entries) - 1:
                paragraph.add_run()._r.append(element("w:fldChar", fldCharType="end"))

    # ----- content -----

    def heading(self, text: str, level: int = 1) -> None:
        if not 1 <= level <= 3:
            raise ValueError("use heading levels 1 to 3")
        previous = self.headings[-1][0] if self.headings else 0
        if level > previous + 1:
            raise ValueError(f"heading level {level} after {previous}: do not skip a level")
        paragraph = self.doc.add_paragraph(style=f"Heading {level}")
        mark = f"_Toc{len(self.headings) + 1:08d}"
        number = str(len(self.headings) + 1)
        paragraph._p.append(element("w:bookmarkStart", id=number, name=mark))
        paragraph.add_run(text)
        paragraph._p.append(element("w:bookmarkEnd", id=number))
        self.headings.append((level, text, mark))

    def _rich(self, paragraph, text: str):
        """Turns **bold** into bold runs; everything else is plain text."""
        for index, part in enumerate(re.split(r"\*\*(.+?)\*\*", text)):
            if part:
                paragraph.add_run(part).bold = True if index % 2 else None
        return paragraph

    def text(self, text: str) -> None:
        self._rich(self.doc.add_paragraph(), text)

    def bullets(self, items: list[str], numbered: bool = False) -> None:
        for item in items:
            self._rich(self.doc.add_paragraph(style="List Number" if numbered else "List Bullet"), item)
        if numbered:
            self._restart_numbering(len(items))

    def _restart_numbering(self, count: int) -> None:
        """Gives this list its own numbering instance, so it starts at 1."""
        numbering = self.doc.part.numbering_part.element
        source = self.doc.styles["List Number"].element.find(".//" + qn("w:numId")).get(qn("w:val"))
        abstract = numbering.num_having_numId(int(source)).abstractNumId.val
        instance = numbering.add_num(abstract)
        instance.add_lvlOverride(ilvl=0).add_startOverride(1)
        for paragraph in self.doc.paragraphs[-count:]:
            properties = paragraph._p.get_or_add_pPr().get_or_add_numPr()
            properties.get_or_add_ilvl().val = 0
            properties.get_or_add_numId().val = instance.numId

    def callout(self, text: str) -> None:
        """A shaded paragraph for the one thing on the page that a skimming reader must see."""
        self._rich(self.doc.add_paragraph(style="Callout"), text)

    def table(self, title: str, header: list[str], rows: list[list[str]], numeric: set[int] | None = None,
              widths: list[float] | None = None, total: bool = False, source: str = "") -> None:
        """A table with hairlines, a repeated header row and rows that do not split across pages."""
        if not title.strip():
            raise ValueError("a table needs a title that says what it shows")
        if any(len(row) != len(header) for row in rows):
            raise ValueError("each row needs one cell for each header")
        numeric = numeric or set()
        self._counts["Table"] += 1
        self.doc.add_paragraph(f"Table {self._counts['Table']}. {title}", style="Table Title")
        table = self.doc.add_table(rows=len(rows) + 1, cols=len(header))
        table.autofit = False
        properties = table._tbl.tblPr
        margins = element("w:tblCellMar")
        for side in ("left", "right"):
            margins.append(element(f"w:{side}", w="80", type="dxa"))
        look = properties.find(qn("w:tblLook"))  # Word rejects table properties that are out of schema order
        if look is None:
            properties.append(margins)
        else:
            look.addprevious(margins)
        properties.append(element("w:tblCaption", val=title))
        shares = widths or [1.0] * len(header)
        for column, share in zip(table.columns, shares):
            column.width = Emu(int(self.width * share / sum(shares)))
        for r, cells in enumerate([header, *rows]):
            row = table.rows[r]
            row_properties = row._tr.get_or_add_trPr()
            row_properties.append(element("w:cantSplit"))
            if r == 0:
                row_properties.append(element("w:tblHeader"))
            strong = r == 0 or (total and r == len(rows))
            for c, value in enumerate(cells):
                cell = row.cells[c]
                cell.width = table.columns[c].width
                paragraph = cell.paragraphs[0]
                paragraph.style = self.doc.styles["Table Text"]
                paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT if c in numeric else WD_ALIGN_PARAGRAPH.LEFT
                paragraph.paragraph_format.keep_with_next = r < min(2, len(rows))
                run = paragraph.add_run(str(value))
                run.bold = strong
                if r == 0:
                    run.font.color.rgb = RGBColor.from_string(self.theme["muted"].lstrip("#"))
                borders = element("w:tcBorders")
                if total and r == len(rows):
                    borders.append(element("w:top", val="single", sz="8", color=self.theme["text"].lstrip("#")))
                heavy = r == 0
                borders.append(element("w:bottom", val="single", sz="8" if heavy else "4", color=self.theme["text" if heavy else "line"].lstrip("#")))
                cell._tc.get_or_add_tcPr().append(borders)
        self.doc.add_paragraph(f"Source: {source}" if source else "", style="Caption")

    def figure(self, path: str, title: str, alt: str, source: str = "", width: float = 1.0) -> None:
        """A picture with a numbered caption. `width` is a share of the text width."""
        if not alt.strip():
            raise ValueError("figure needs alt text")
        self._counts["Figure"] += 1
        paragraph = self.doc.add_paragraph()
        paragraph.paragraph_format.keep_with_next = True
        paragraph.paragraph_format.space_before, paragraph.paragraph_format.space_after = Pt(10), Pt(0)
        picture = paragraph.add_run().add_picture(path, width=Emu(int(self.width * width)))
        limit = Inches(6.5)  # leaves room for the caption on the same page
        if picture.height > limit:
            picture.width, picture.height = int(picture.width * limit / picture.height), limit
        picture._inline.docPr.set("descr", alt)
        caption = f"Figure {self._counts['Figure']}. {title}" + (f" Source: {source}" if source else "")
        self.doc.add_paragraph(caption, style="Caption")

    def page_break(self) -> None:
        self.doc.add_page_break()

    # ----- output -----

    def _pages_of_headings(self, pdf: Path) -> dict[int, int]:
        """Reads the page of each heading's bookmark from the PDF."""
        out = subprocess.run(["pdfinfo", "-dests", str(pdf)], capture_output=True, text=True, check=True).stdout
        found = {int(m.group(2)) - 1: int(m.group(1)) for m in re.finditer(r"^\s*(\d+) \[.*Toc(\d{8})", out, re.MULTILINE)}
        missing = [text for index, (level, text, _) in enumerate(self.headings) if level <= 2 and index not in found]
        if missing:
            raise RuntimeError(f"no page number found for {missing[0]!r}: update the contents in Word instead")
        return found

    @staticmethod
    def _to_pdf(path: Path, folder: Path) -> Path:
        with tempfile.TemporaryDirectory() as profile:
            subprocess.run(["soffice", f"-env:UserInstallation=file://{profile}", "--headless", "--convert-to", PDF_FILTER, "--outdir", str(folder), str(path)],
                           check=True, capture_output=True, timeout=180)
        result = folder / f"{path.stem}.pdf"
        if not result.is_file():
            raise RuntimeError(f"LibreOffice did not convert {path}")
        return result

    def save(self, path: str, pdf: bool = False) -> str:
        target = Path(path)
        if self._contents is not None:
            if not self.headings:
                raise ValueError("contents needs at least one heading")
            self._fill_contents({})
            with tempfile.TemporaryDirectory() as folder:
                draft = Path(folder) / "draft.docx"
                self.doc.save(str(draft))
                self._fill_contents(self._pages_of_headings(self._to_pdf(draft, Path(folder))))
        self.doc.save(str(target))
        if pdf:
            self._to_pdf(target, target.resolve().parent)
        return str(target)
