"""Build an editable, themed 16:9 PowerPoint deck with python-pptx.

Colours, fonts and text positions go into the slide master and layouts, so a person can restyle the deck in
PowerPoint. Titles and body text are real placeholders, charts and tables are native, and visuals carry alt text.

    from deck_kit import Deck
    deck = Deck("boardroom", footer="Quarterly review")
    deck.cover("Orders grew 18% while cost per order fell", "Operations review, Q3", "October 2026")
    deck.chart("Express delivery drives most of the growth", "column", ["Q1", "Q2", "Q3"],
               {"Express": [4, 7, 12], "Standard": [9, 9, 10]}, takeaway="...", source="Order system")
    deck.save("review.pptx")

Needs python-pptx 1.0.2 or later. Themes come from ccs-visual-design (assets/themes.json) or a path you pass.
"""

from __future__ import annotations

import datetime
import json
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION, XL_MARKER_STYLE, XL_TICK_LABEL_POSITION, XL_TICK_MARK
from pptx.enum.dml import MSO_THEME_COLOR as THEME
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

THEMES = Path(__file__).resolve().parents[2] / "ccs-visual-design" / "assets" / "themes.json"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"

# One grid for every slide, in inches: 12 columns of 0.8 with 0.2 gutters inside the margins.
WIDTH, HEIGHT, MARGIN = 13.333, 7.5, 0.767
INNER = WIDTH - 2 * MARGIN
TITLE_TOP, TITLE_HEIGHT, BODY_TOP, BODY_BOTTOM, FOOT_TOP = 0.6, 1.1, 1.95, 6.45, 6.88
SIZE = {"cover": 44, "section": 40, "title": 30, "lead": 24, "body": 20, "small": 16, "note": 12}

# Theme slots. Shapes refer to these, not to fixed colours, so a theme change in PowerPoint recolours the deck.
TEXT, BG, PRIMARY, SURFACE = THEME.TEXT_1, THEME.BACKGROUND_1, THEME.TEXT_2, THEME.BACKGROUND_2
ACCENT, MUTED = THEME.ACCENT_1, THEME.ACCENT_6
SERIES = [THEME.ACCENT_1, THEME.ACCENT_2, THEME.ACCENT_3, THEME.ACCENT_4, THEME.ACCENT_5]
CHARTS = {
    "column": XL_CHART_TYPE.COLUMN_CLUSTERED,
    "stacked": XL_CHART_TYPE.COLUMN_STACKED,
    "bar": XL_CHART_TYPE.BAR_CLUSTERED,
    "line": XL_CHART_TYPE.LINE,
}


def load_theme(name: str, path: Path | str | None = None) -> dict:
    source = Path(path) if path else THEMES
    if not source.is_file():
        raise FileNotFoundError(f"{source} not found: install ccs-visual-design or pass themes_path")
    themes = json.loads(source.read_text(encoding="utf-8"))
    if name not in themes:
        raise ValueError(f"unknown theme {name!r}, choose from {', '.join(themes)}")
    return themes[name]


class Deck:
    def __init__(self, theme: str = "boardroom", footer: str = "", themes_path: Path | str | None = None, lang: str = "en-US"):
        self.theme = load_theme(theme, themes_path)
        self.footer = footer
        self.lang = lang
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = Inches(WIDTH), Inches(HEIGHT)
        self._apply_theme(theme)
        self._shape_master()

    # ----- theme, master and layouts -----

    def _apply_theme(self, name: str) -> None:
        t = self.theme
        slots = {
            "dk1": t["text"], "lt1": t["bg"], "dk2": t["primary"], "lt2": t["surface"],
            **{f"accent{i}": c for i, c in enumerate(t["chart"], start=1)},
            "accent6": t["muted"], "hlink": t["accent_text"], "folHlink": t["muted"],
        }
        part = next(r.target_part for r in self.prs.slide_master.part.rels.values() if r.reltype.endswith("/theme"))
        root = etree.fromstring(part.blob)
        root.set("name", name)
        for slot, colour in slots.items():
            node = root.find(f".//{{{A}}}clrScheme/{{{A}}}{slot}")
            for child in list(node):
                node.remove(child)
            etree.SubElement(node, f"{{{A}}}srgbClr", val=colour.lstrip("#"))
        for kind, font in (("majorFont", t["heading_font"]), ("minorFont", t["body_font"])):
            root.find(f".//{{{A}}}{kind}/{{{A}}}latin").set("typeface", font)
        part._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)

    def _shape_master(self) -> None:
        master = self.prs.slide_master
        title_style = master._element.find(".//" + qn("p:titleStyle"))
        body_style = master._element.find(".//" + qn("p:bodyStyle"))
        level = title_style.find(qn("a:lvl1pPr"))
        level.set("algn", "l")
        level.find(qn("a:defRPr")).set("sz", str(SIZE["title"] * 100))
        for number, size in enumerate((SIZE["body"], SIZE["small"], SIZE["small"], SIZE["small"], SIZE["small"]), start=1):
            level = body_style.find(qn(f"a:lvl{number}pPr"))
            level.find(qn("a:defRPr")).set("sz", str(size * 100))
            level.set("marL", str(Inches(0.28 * number)))
            level.set("indent", str(-Inches(0.28)))
            before = level.find(qn("a:spcBef"))
            for child in list(before):
                before.remove(child)
            etree.SubElement(before, qn("a:spcPts"), val=str(1000 if number == 1 else 400))
        for shape in list(master.placeholders):
            kind = shape.placeholder_format.type
            if "TITLE" in str(kind):
                self._place(shape, MARGIN, TITLE_TOP, INNER, TITLE_HEIGHT, MSO_ANCHOR.TOP)
            elif "BODY" in str(kind):
                self._place(shape, MARGIN, BODY_TOP, INNER, BODY_BOTTOM - BODY_TOP, MSO_ANCHOR.TOP)
            elif "SLIDE_NUMBER" in str(kind):
                self._place(shape, WIDTH - MARGIN - 1, FOOT_TOP, 1, 0.3, MSO_ANCHOR.MIDDLE)
            elif "FOOTER" in str(kind):
                self._place(shape, MARGIN, FOOT_TOP, 8, 0.3, MSO_ANCHOR.MIDDLE)
            else:
                shape._element.getparent().remove(shape._element)
        keep = {"Title Slide": "cover", "Section Header": "section", "Title and Content": "content", "Two Content": "two", "Title Only": "title"}
        self.layouts = {}
        for layout in list(self.prs.slide_layouts):
            if layout.name not in keep:
                self.prs.slide_layouts.remove(layout)
                continue
            role = keep[layout.name]
            self.layouts[role] = layout
            for shape in list(layout.placeholders):
                self._shape_layout(role, shape)
            if role in ("cover", "section"):
                layout.background.fill.solid()
                layout.background.fill.fore_color.theme_color = PRIMARY
        self._draw_motif(self.layouts["cover"], ((9.333, 3.5, 4.0, ACCENT), (9.333, 1.5, 2.0, THEME.ACCENT_2)))
        self._draw_motif(self.layouts["section"], ((11.333, 5.5, 2.0, ACCENT),))

    def _shape_layout(self, role: str, shape) -> None:
        index, kind = shape.placeholder_format.idx, str(shape.placeholder_format.type)
        if "DATE" in kind:
            shape._element.getparent().remove(shape._element)
        elif "SLIDE_NUMBER" in kind:
            self._place(shape, WIDTH - MARGIN - 1, FOOT_TOP, 1, 0.3, MSO_ANCHOR.MIDDLE)
            self._default_text(shape, SIZE["note"], MUTED, PP_ALIGN.RIGHT)
        elif "FOOTER" in kind:
            self._place(shape, MARGIN, FOOT_TOP, 8, 0.3, MSO_ANCHOR.MIDDLE)
            self._default_text(shape, SIZE["note"], MUTED, PP_ALIGN.LEFT)
        elif role == "cover":
            if index == 0:
                self._place(shape, MARGIN, 1.5, 7.9, 2.9, MSO_ANCHOR.BOTTOM)
                self._default_text(shape, SIZE["cover"], self.theme["on_primary"], PP_ALIGN.LEFT)
            else:
                self._place(shape, MARGIN, 4.65, 7.9, 1.1, MSO_ANCHOR.TOP)
                self._default_text(shape, SIZE["body"], self.theme["on_primary_muted"], PP_ALIGN.LEFT)
        elif role == "section":
            if index == 0:
                self._place(shape, MARGIN, 2.4, 9.5, 1.9, MSO_ANCHOR.BOTTOM)
                self._default_text(shape, SIZE["section"], self.theme["on_primary"], PP_ALIGN.LEFT)
            else:
                self._place(shape, MARGIN, 4.5, 9.5, 1.2, MSO_ANCHOR.TOP)
                self._default_text(shape, SIZE["body"], self.theme["on_primary_muted"], PP_ALIGN.LEFT)
        elif index == 0:
            self._place(shape, MARGIN, TITLE_TOP, INNER, TITLE_HEIGHT, MSO_ANCHOR.TOP)
        elif role == "two":
            half = (INNER - 0.6) / 2
            self._place(shape, MARGIN + (half + 0.6) * (index - 1), BODY_TOP, half, BODY_BOTTOM - BODY_TOP, MSO_ANCHOR.TOP)
            for level in shape._element.iter(qn("a:defRPr")):
                level.attrib.pop("sz", None)
        else:
            self._place(shape, MARGIN, BODY_TOP, 9.4, BODY_BOTTOM - BODY_TOP, MSO_ANCHOR.TOP)

    @staticmethod
    def _place(shape, left, top, width, height, anchor) -> None:
        shape.left, shape.top, shape.width, shape.height = (Inches(v) for v in (left, top, width, height))
        frame = shape.text_frame
        frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
        frame.vertical_anchor = anchor
        body = frame._txBody.find(qn("a:bodyPr"))
        for child in list(body):  # no automatic shrinking: text that does not fit gets cut, not squeezed
            body.remove(child)

    def _default_text(self, shape, size: int, colour, align) -> None:
        """Sets the placeholder's own list style, so that slides inherit it."""
        body = shape.text_frame._txBody
        styles = body.find(qn("a:lstStyle"))
        for child in list(styles):
            styles.remove(child)
        level = etree.SubElement(styles, qn("a:lvl1pPr"), marL="0", indent="0", algn={PP_ALIGN.LEFT: "l", PP_ALIGN.RIGHT: "r"}[align])
        etree.SubElement(level, qn("a:buNone"))
        run = etree.SubElement(level, qn("a:defRPr"), sz=str(size * 100), b="0", cap="none")
        fill = etree.SubElement(run, qn("a:solidFill"))
        if isinstance(colour, str):
            etree.SubElement(fill, qn("a:srgbClr"), val=colour.lstrip("#"))
        else:
            etree.SubElement(fill, qn("a:schemeClr"), val={MUTED: "accent6"}[colour])

    def _draw_motif(self, layout, discs) -> None:
        """Quarter discs, as (left, top, size, colour), that end on the slide's right or bottom edge."""
        for left, top, size, colour in discs:
            layout.shapes._spTree.insert(2, self._pie_xml(layout.shapes, Inches(left), Inches(top), Inches(size), colour))

    @staticmethod
    def _pie_xml(shapes, left, top, size, colour):
        name = {ACCENT: "accent1", THEME.ACCENT_2: "accent2"}[colour]
        xml = (
            f'<p:sp xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:a="{A}">'
            f'<p:nvSpPr><p:cNvPr id="{900 + len(shapes._spTree)}" name="Motif" descr=""/><p:cNvSpPr/><p:nvPr userDrawn="1"/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{left}" y="{top}"/><a:ext cx="{size}" cy="{size}"/></a:xfrm>'
            f'<a:custGeom><a:avLst/><a:gdLst/><a:ahLst/><a:cxnLst/><a:rect l="0" t="0" r="r" b="b"/><a:pathLst>'
            f'<a:path w="100" h="100"><a:moveTo><a:pt x="0" y="100"/></a:moveTo>'
            f'<a:arcTo wR="100" hR="100" stAng="10800000" swAng="5400000"/><a:lnTo><a:pt x="100" y="100"/></a:lnTo><a:close/></a:path>'
            f'</a:pathLst></a:custGeom><a:solidFill><a:schemeClr val="{name}"/></a:solidFill><a:ln><a:noFill/></a:ln></p:spPr></p:sp>'
        )
        return etree.fromstring(xml)

    # ----- building blocks -----

    def _slide(self, role: str, title: str, notes: str = ""):
        slide = self.prs.slides.add_slide(self.layouts[role])
        slide.shapes.title.text = title
        if role not in ("cover", "section"):
            self._add_footer(slide)
        if notes:
            slide.notes_slide.notes_text_frame.text = notes
        return slide

    def _add_footer(self, slide) -> None:
        """python-pptx does not copy footer placeholders to new slides, so add them here."""
        for shape in slide.slide_layout.placeholders:
            kind = str(shape.placeholder_format.type)
            if "SLIDE_NUMBER" in kind or ("FOOTER" in kind and self.footer):
                clone = etree.fromstring(etree.tostring(shape._element))
                properties = clone.find(qn("p:spPr"))
                for child in list(properties):  # position and style come from the layout
                    properties.remove(child)
                clone.find(qn("p:nvSpPr")).find(qn("p:cNvPr")).set("id", str(max(s.shape_id for s in slide.shapes) + 1))
                body = clone.find(qn("p:txBody"))
                for old in list(body):
                    body.remove(old)
                etree.SubElement(body, qn("a:bodyPr"))
                etree.SubElement(body, qn("a:lstStyle"))
                paragraph = etree.SubElement(body, qn("a:p"))
                etree.SubElement(paragraph, qn("a:pPr"), algn="r" if "SLIDE_NUMBER" in kind else "l")
                if "SLIDE_NUMBER" in kind:
                    run = etree.SubElement(paragraph, qn("a:fld"), id="{B6F15528-21DE-4FAA-801E-634DDDAF4B2B}", type="slidenum")
                    self._foot_style(run)
                    etree.SubElement(run, qn("a:t")).text = str(len(self.prs.slides))
                else:
                    run = etree.SubElement(paragraph, qn("a:r"))
                    self._foot_style(run)
                    etree.SubElement(run, qn("a:t")).text = self.footer
                slide.shapes._spTree.append(clone)

    def _foot_style(self, run) -> None:
        properties = etree.SubElement(run, qn("a:rPr"), lang=self.lang, sz=str(SIZE["note"] * 100))
        etree.SubElement(etree.SubElement(properties, qn("a:solidFill")), qn("a:schemeClr"), val="accent6")
        etree.SubElement(properties, qn("a:latin"), typeface="+mn-lt")

    def _text(self, slide, text, left, top, width, height, size, colour=TEXT, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
        box = slide.shapes.add_textbox(*(Inches(v) for v in (left, top, width, height)))
        frame = box.text_frame
        frame.word_wrap = True
        frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
        frame.vertical_anchor = anchor
        for index, line in enumerate([text] if isinstance(text, str) else text):
            paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
            paragraph.alignment = align
            if index:
                paragraph.space_before = Pt(size * 0.45)
            run = paragraph.add_run()
            run.text = line
            run.font.size, run.font.bold = Pt(size), bold
            self._colour(run.font.color, colour)
        return box

    @staticmethod
    def _colour(target, colour) -> None:
        if isinstance(colour, str):
            target.rgb = RGBColor.from_string(colour.lstrip("#"))
        else:
            target.theme_color = colour

    def _rule(self, slide, left, top, width, colour=None, weight=0.75, height=0.0):
        line = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, *(Inches(v) for v in (left, top, left + width, top + height)))
        self._colour(line.line.color, colour if colour is not None else self.theme["line"])
        line.line.width = Pt(weight)
        self._flat(line)
        return line

    @staticmethod
    def _flat(shape) -> None:
        """Drops the theme's shape style, which adds a shadow."""
        style = shape._element.find(qn("p:style"))
        if style is not None:
            shape._element.remove(style)

    def _source(self, slide, source: str) -> None:
        if source:
            self._text(slide, f"Source: {source}", MARGIN, 6.5, INNER, 0.25, SIZE["note"], MUTED)

    @staticmethod
    def _describe(shape, text: str) -> None:
        shape._element.xpath(".//p:cNvPr")[0].set("descr", text)

    # ----- slides -----

    def cover(self, title: str, subtitle: str = "", meta: str = "", notes: str = ""):
        slide = self._slide("cover", title, notes)
        self._subtitle(slide, "\n".join(part for part in (subtitle, meta) if part))
        return slide

    @staticmethod
    def _subtitle(slide, text: str) -> None:
        if text:
            slide.placeholders[1].text = text
        else:
            slide.placeholders[1]._element.getparent().remove(slide.placeholders[1]._element)

    def section(self, title: str, summary: str = "", notes: str = ""):
        slide = self._slide("section", title, notes)
        self._subtitle(slide, summary)
        return slide

    def bullets(self, title: str, items: list[str], notes: str = ""):
        """Up to six short points. With four or fewer the text is larger and each point has more room."""
        if not 1 <= len(items) <= 6 or not all(item.strip() for item in items):
            raise ValueError("bullets takes 1 to 6 points, none empty: split the slide or cut")
        slide = self._slide("content", title, notes)
        self._fill(slide.placeholders[1], items)
        if len(items) <= 4:
            for paragraph in slide.placeholders[1].text_frame.paragraphs:
                paragraph.space_before = Pt(20)
                paragraph.runs[0].font.size = Pt(SIZE["lead"])
        return slide

    @staticmethod
    def _fill(placeholder, items: list[str]) -> None:
        frame = placeholder.text_frame
        for index, item in enumerate(items):
            paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
            paragraph.text = item

    def compare(self, title: str, left: tuple[str, list[str]], right: tuple[str, list[str]], recommend: str = "", notes: str = ""):
        """Two options side by side as (heading, points). `recommend` is "left" or "right" and gets the accent rule."""
        if recommend not in ("", "left", "right"):
            raise ValueError("recommend is 'left', 'right' or empty")
        slide = self._slide("two", title, notes)
        half, pad, top = (INNER - 0.4) / 2, 0.4, BODY_TOP + (0.35 if recommend else 0)
        lines = max((len(h) > 26) + sum(1 + len(item) // 42 for item in items) for h, items in (left, right))
        height = min(BODY_BOTTOM - top, 2 * pad + 0.6 + 0.48 * lines)
        for index, (heading, items) in enumerate((left, right)):
            x = MARGIN + index * (half + 0.4)
            chosen = recommend == ("left", "right")[index]
            panel = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, *(Inches(v) for v in (x, top, half, height)))
            panel.fill.solid()
            panel.fill.fore_color.theme_color = SURFACE
            panel.line.fill.background()
            self._flat(panel)
            slide.shapes._spTree.insert(2, panel._element)  # behind the text, and read first
            if chosen:
                self._rule(slide, x, top, half, ACCENT, 3)
                self._text(slide, "Recommended", x, top - 0.33, half, 0.28, 14, self.theme["accent_text"], bold=True)
            placeholder = slide.placeholders[index + 1]
            placeholder.left, placeholder.top, placeholder.width, placeholder.height = (
                Inches(v) for v in (x + pad, top + pad, half - 2 * pad, height - 2 * pad))
            self._fill(placeholder, [heading, *items])
            first = placeholder.text_frame.paragraphs[0]
            properties = first._p.get_or_add_pPr()
            properties.set("marL", "0")
            properties.set("indent", "0")
            etree.SubElement(properties, qn("a:buNone"))
            first.runs[0].font.size, first.runs[0].font.bold = Pt(SIZE["lead"]), True
        return slide

    def statement(self, text: str, support: str = "", notes: str = ""):
        """One idea on its own, for the sentence that people should remember."""
        slide = self._slide("title", text, notes)
        title = slide.shapes.title
        title.left, title.top, title.width, title.height = (Inches(v) for v in (MARGIN, 1.6, 10.4, 2.9))
        title.text_frame.vertical_anchor = MSO_ANCHOR.BOTTOM
        for run in title.text_frame.paragraphs[0].runs:
            run.font.size = Pt(SIZE["section"])
        if support:
            self._text(slide, support, MARGIN, 4.8, 8.6, 1.4, SIZE["body"], MUTED)
        return slide

    def kpis(self, title: str, metrics: list[tuple[str, str, str]], source: str = "", notes: str = ""):
        """Two to four (value, label, context) numbers. The first one is the headline and wears the accent."""
        if not 2 <= len(metrics) <= 4:
            raise ValueError("kpis takes 2 to 4 metrics")
        slide = self._slide("title", title, notes)
        gap = 0.5
        width = (INNER - gap * (len(metrics) - 1)) / len(metrics)
        for index, (value, label, context) in enumerate(metrics):
            x = MARGIN + index * (width + gap)
            self._rule(slide, x, 2.55, width, ACCENT if index == 0 else None, 2.25 if index == 0 else 0.75)
            self._text(slide, value, x, 2.8, width, 1.1, 60 if len(metrics) < 4 else 48, self.theme["accent_text"] if index == 0 else TEXT, bold=True)
            self._text(slide, label, x, 3.95, width, 0.4, SIZE["body"], bold=True)
            self._text(slide, context, x, 4.45, width, 1.6, SIZE["small"], MUTED)
        self._source(slide, source)
        return slide

    def chart(self, title: str, kind: str, categories: list[str], series: dict[str, list[float]], takeaway: str = "",
              source: str = "", highlight: str | None = None, number_format: str = "General", alt: str = "", notes: str = ""):
        """A native, editable chart. `highlight` names the one series or category to colour; the rest turn grey."""
        if kind not in CHARTS:
            raise ValueError(f"unknown chart {kind!r}, choose from {', '.join(CHARTS)}")
        if len(series) > len(SERIES):
            raise ValueError("more than 5 series: group the small ones, or use several charts")
        if not series or any(len(values) != len(categories) for values in series.values()):
            raise ValueError("each series needs one value for each category; use None for a gap")
        if any(all(v is None for v in values) for values in series.values()):
            raise ValueError("a series has no values")
        if highlight is not None and highlight not in series and (highlight not in categories or len(series) > 1 or kind == "line"):
            raise ValueError(f"highlight {highlight!r} is not a series, or a category of a bar or column chart with one series")
        slide = self._slide("title", title, notes)
        data = CategoryChartData(number_format=number_format)
        data.categories = categories
        for name, values in series.items():
            data.add_series(name, values)
        width = 8.0 if takeaway else INNER
        frame = slide.shapes.add_chart(CHARTS[kind], Inches(MARGIN - 0.08), Inches(BODY_TOP), Inches(width), Inches(4.4), data)
        self._describe(frame, alt or f"{kind.capitalize()} chart. {title}. Series: {', '.join(series)}. From {categories[0]} to {categories[-1]}.")
        self._style_chart(frame.chart, kind, categories, series, highlight, number_format)
        if takeaway:
            x = MARGIN + width + 0.5
            self._text(slide, takeaway, x, BODY_TOP + 0.1, WIDTH - MARGIN - x, 4.2, SIZE["body"])
        self._source(slide, source)
        return slide

    def _style_chart(self, chart, kind, categories, series, highlight, number_format) -> None:
        chart.font.size = Pt(14)
        chart.font.color.theme_color = MUTED
        chart.has_title = False
        many = len(series) > 1
        everything = [v for values in series.values() for v in values if v is not None]
        last = {name: max(i for i, v in enumerate(values) if v is not None) for name, values in series.items()}
        ends = sorted(values[last[name]] for name, values in series.items())
        spread = (max(everything) - min(everything)) or 1
        direct = kind == "line" and many and set(last.values()) == {len(categories) - 1} and all(b - a > 0.09 * spread for a, b in zip(ends, ends[1:]))
        chart.has_legend = many and not direct
        if direct:
            self._plot_width(chart, 0.76)
        if chart.has_legend:
            chart.legend.position, chart.legend.include_in_layout = XL_LEGEND_POSITION.TOP, False
        label_values = kind in ("column", "bar") and len(categories) * len(series) <= 12
        values, names = chart.value_axis, chart.category_axis
        values.visible = not label_values
        values.has_major_gridlines = not label_values
        if not label_values:
            self._colour(values.major_gridlines.format.line.color, self.theme["line"])
            values.major_gridlines.format.line.width = Pt(0.5)
            values.format.line.fill.background()
            values.tick_labels.number_format, values.tick_labels.number_format_is_linked = number_format, False
        if kind != "line":
            values.minimum_scale = 0 if min(everything) >= 0 else None
        names.major_tick_mark = values.major_tick_mark = XL_TICK_MARK.NONE
        names.tick_label_position = XL_TICK_LABEL_POSITION.LOW
        self._colour(names.format.line.color, self.theme["line"])
        plot = chart.plots[0]
        if kind == "bar":
            names.reverse_order = True
        if kind != "line":
            plot.gap_width = 60
            plot.overlap = 100 if kind == "stacked" else -5
        for index, item in enumerate(plot.series):
            muted = highlight in series and item.name != highlight
            colour = MUTED if muted else SERIES[0] if highlight in series else SERIES[index]
            if kind == "line":
                item.smooth = False
                item.format.line.width = Pt(1.75 if muted else 3)
                item.format.line.color.theme_color = colour
                item.marker.style = None
                item._element.get_or_add_marker().get_or_add_symbol().set("val", "none")
                if muted:
                    item.format.line.color.brightness = self._soften()
                points = [None, *series[item.name], None]
                for position in range(len(categories)):  # a value between two gaps has no line, so it needs a marker
                    if points[position + 1] is not None and points[position] is None and points[position + 2] is None:
                        marker = item.points[position].marker
                        marker.style, marker.size = XL_MARKER_STYLE.CIRCLE, 8
                        marker.format.fill.solid()
                        marker.format.fill.fore_color.theme_color = colour
                        marker.format.line.fill.background()
                if direct:
                    label = item.points[len(categories) - 1].data_label
                    label.position = XL_LABEL_POSITION.RIGHT
                    label.has_text_frame = True
                    label.text_frame.text = item.name
                    run = label.text_frame.paragraphs[0].runs[0]
                    run.font.size, run.font.bold = Pt(14), not muted
                    run.font.color.theme_color = MUTED if muted else TEXT
            else:
                item.format.fill.solid()
                item.format.fill.fore_color.theme_color = colour
                if muted:
                    item.format.fill.fore_color.brightness = self._soften()
                item.invert_if_negative = False
                if highlight in categories and not many:
                    for position, category in enumerate(categories):
                        point = item.points[position].format.fill
                        point.solid()
                        point.fore_color.theme_color = ACCENT if category == highlight else MUTED
                        if category != highlight:
                            point.fore_color.brightness = self._soften()
        if label_values:
            plot.has_data_labels = True
            labels = plot.data_labels
            labels.show_value, labels.position = True, XL_LABEL_POSITION.OUTSIDE_END
            labels.number_format, labels.number_format_is_linked = number_format, False
            labels.font.size, labels.font.color.theme_color = Pt(14), TEXT

    def _soften(self) -> float:
        """Moves the grey of context marks toward the background: lighter on light themes, darker on dark ones."""
        background = int(self.theme["bg"][1:3], 16)
        return 0.35 if background > 127 else -0.35

    @staticmethod
    def _plot_width(chart, share: float) -> None:
        """Keeps room at the right of the plot for series names."""
        area = chart._chartSpace.chart.plotArea
        layout = area.find(qn("c:layout"))
        if layout is None:
            layout = etree.Element(qn("c:layout"))
            area.insert(0, layout)
        for child in list(layout):
            layout.remove(child)
        manual = etree.SubElement(layout, qn("c:manualLayout"))
        for tag, value in (("layoutTarget", "inner"), ("xMode", "edge"), ("yMode", "edge"), ("x", "0.06"), ("y", "0.04"), ("w", str(share)), ("h", "0.84")):
            etree.SubElement(manual, qn(f"c:{tag}"), val=value)

    def table(self, title: str, header: list[str], rows: list[list[str]], numeric: set[int] | None = None,
              widths: list[float] | None = None, source: str = "", notes: str = ""):
        """A native table with hairlines. `numeric` lists the right-aligned columns; `widths` are relative."""
        if len(rows) > 8 or len(header) > 6:
            raise ValueError("a slide table holds at most 8 rows and 6 columns: move the rest to an appendix or a sheet")
        if any(len(row) != len(header) for row in rows):
            raise ValueError("each row needs one cell for each header")
        numeric = numeric or set()
        slide = self._slide("title", title, notes)
        height = min(0.6, 4.3 / (len(rows) + 1))
        frame = slide.shapes.add_table(len(rows) + 1, len(header), Inches(MARGIN), Inches(BODY_TOP), Inches(INNER), Inches(height * (len(rows) + 1)))
        self._describe(frame, f"Table. {title}. Columns: {', '.join(header)}.")
        table = frame.table
        properties = table._tbl.tblPr
        properties.find(qn("a:tableStyleId")).text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"  # No Style, No Grid
        table.horz_banding = False
        shares = widths or [1.0] * len(header)
        for column, share in zip(table.columns, shares):
            column.width = Emu(int(Inches(INNER) * share / sum(shares)))
        for r, cells in enumerate([header, *rows]):
            table.rows[r].height = Inches(height)
            for c, value in enumerate(cells):
                cell = table.cell(r, c)
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                cell.margin_left, cell.margin_right = (0 if c == 0 else Inches(0.12)), (0 if c == len(header) - 1 else Inches(0.12))
                cell.margin_top = cell.margin_bottom = Inches(0.04)
                paragraph = cell.text_frame.paragraphs[0]
                paragraph.alignment = PP_ALIGN.RIGHT if c in numeric else PP_ALIGN.LEFT
                run = paragraph.add_run()
                run.text = str(value)
                run.font.size, run.font.bold = Pt(14 if r == 0 else SIZE["small"]), r == 0 or c == 0
                run.font.color.theme_color = MUTED if r == 0 else TEXT
                self._bottom_line(cell, 1.25 if r == 0 else 0.5, "tx1" if r == 0 else None)
        self._source(slide, source)
        return slide

    def _bottom_line(self, cell, weight: float, slot: str | None) -> None:
        properties = cell._tc.get_or_add_tcPr()
        line = etree.SubElement(properties, qn("a:lnB"), w=str(Pt(weight)))
        fill = etree.SubElement(line, qn("a:solidFill"))
        if slot:
            etree.SubElement(fill, qn("a:schemeClr"), val=slot)
        else:
            etree.SubElement(fill, qn("a:srgbClr"), val=self.theme["line"].lstrip("#"))

    def steps(self, title: str, steps: list[tuple[str, str]], notes: str = ""):
        """Three to five (name, detail) steps or milestones on one line."""
        if not 3 <= len(steps) <= 5:
            raise ValueError("steps takes 3 to 5 steps")
        slide = self._slide("title", title, notes)
        gap = 0.4
        width = (INNER - gap * (len(steps) - 1)) / len(steps)
        dot = 0.52
        self._rule(slide, MARGIN + dot / 2, 2.7 + dot / 2, (width + gap) * (len(steps) - 1), None, 1.5)
        for index, (name, detail) in enumerate(steps):
            x = MARGIN + index * (width + gap)
            circle = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(2.7), Inches(dot), Inches(dot))
            circle.fill.solid()
            circle.fill.fore_color.theme_color = TEXT
            circle.line.fill.background()
            self._flat(circle)
            frame = circle.text_frame
            frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
            frame.vertical_anchor, frame.word_wrap = MSO_ANCHOR.MIDDLE, False
            paragraph = frame.paragraphs[0]
            paragraph.alignment = PP_ALIGN.CENTER
            run = paragraph.add_run()
            run.text = str(index + 1)
            run.font.size, run.font.bold = Pt(SIZE["small"]), True
            run.font.color.theme_color = BG
            self._text(slide, name, x, 3.5, width, 0.4, SIZE["body"], bold=True)
            self._text(slide, detail, x, 4.0, width, 2.2, SIZE["small"], MUTED)
        return slide

    def picture(self, title: str, path: str, alt: str, caption: str = "", notes: str = ""):
        """One picture, scaled to fit without distortion. Alt text is required."""
        if not alt.strip():
            raise ValueError("picture needs alt text")
        slide = self._slide("title", title, notes)
        box_height = 4.3 if caption else 4.6
        image = slide.shapes.add_picture(path, Inches(MARGIN), Inches(BODY_TOP))
        scale = min(Inches(INNER) / image.width, Inches(box_height) / image.height)
        image.width, image.height = int(image.width * scale), int(image.height * scale)
        self._describe(image, alt)
        if caption:
            self._text(slide, caption, MARGIN, 6.45, INNER, 0.3, SIZE["note"], MUTED)
        return slide

    def actions(self, title: str, items: list[tuple[str, str, str]], notes: str = ""):
        """The closing slide: (action, owner, date) rows, not a thank-you."""
        return self.table(title, ["Action", "Owner", "By"], [list(item) for item in items], widths=[6, 2, 1.6], notes=notes)

    def save(self, path: str, title: str = "") -> str:
        slides = self.prs.slides
        first = slides[0].shapes.title.text if len(slides) else ""
        self.prs.core_properties.title = title or first
        properties = self.prs.core_properties
        properties.language, properties.author, properties.last_modified_by, properties.comments = self.lang, "", "", ""
        properties.created = properties.modified = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
        self.prs.save(path)
        return path
