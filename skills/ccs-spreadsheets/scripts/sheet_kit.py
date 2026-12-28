"""Build a themed Excel workbook with live formulas, using openpyxl.

    from sheet_kit import Workbook
    book = Workbook("boardroom")
    inputs = book.inputs("Inputs", "Assumptions", [("Growth", "growth", 0.12, "0%", "Sales plan, Oct 2026")])
    sheet = book.sheet("Forecast", "Revenue forecast", "EUR thousands")
    sheet.table(["Year", "Revenue"], [["2026", 1200], ["2027", "=B{prev}*(1+growth)"]], formats={"Revenue": "#,##0"})
    book.save("forecast.xlsx")

In a formula, {row} is the current row, {prev} the row above and {first} the first data row. Inputs become named
cells. Needs openpyxl 3.1 or later. Excel calculates formulas on opening; other readers see no values until
LibreOffice or Excel has saved the file, so run check_workbook.py, which recalculates a copy.
Themes come from ccs-visual-design (assets/themes.json) or a path you pass.
"""

from __future__ import annotations

import datetime
import json
import re
from pathlib import Path

import openpyxl
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.chart.layout import Layout, ManualLayout
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.chart.text import RichText
from openpyxl.drawing.line import LineProperties
from openpyxl.drawing.text import CharacterProperties, Font as DrawingFont, Paragraph, ParagraphProperties
from openpyxl.formatting.rule import DataBarRule
from openpyxl.formula import Tokenizer
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import FORMULAE, get_column_letter, quote_sheetname
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation

THEMES = Path(__file__).resolve().parents[2] / "ccs-visual-design" / "assets" / "themes.json"
# Functions newer than the file format need a prefix in the file, or Excel shows #NAME?.
PREFIXED = {
    "CONCAT", "DAYS", "IFNA", "IFS", "ISOWEEKNUM", "MAXIFS", "MINIFS", "PERCENTILE.EXC", "PERCENTILE.INC", "QUARTILE.EXC", "QUARTILE.INC",
    "RANK.AVG", "RANK.EQ", "STDEV.P", "STDEV.S", "SWITCH", "TEXTJOIN", "VAR.P", "VAR.S", "XLOOKUP", "XMATCH", "XOR",
}
# Other newer functions are refused. Many of them (FILTER, UNIQUE, LET, LAMBDA) return ranges or bind names,
# which needs more than a prefix.
INPUT_BLUE = "0000FF"  # the common convention: blue text is a typed input, black is a formula


def load_theme(name: str, path: Path | str | None = None) -> dict:
    source = Path(path) if path else THEMES
    if not source.is_file():
        raise FileNotFoundError(f"{source} not found: install ccs-visual-design or pass themes_path")
    themes = json.loads(source.read_text(encoding="utf-8"))
    if name not in themes:
        raise ValueError(f"unknown theme {name!r}, choose from {', '.join(themes)}")
    return themes[name]


def file_formula(formula: str) -> str:
    """The formula as it has to stand in the file."""
    parts = []
    for token in Tokenizer(formula).items:
        name = token.value.rstrip("(").upper()
        if token.type == "FUNC" and token.subtype == "OPEN":
            if name not in PREFIXED and name not in FORMULAE:
                raise ValueError(f"{name} is misspelled or too new to be written safely: use an older function, or add it in Excel")
            if name in PREFIXED:
                parts.append(f"_xlfn.{name}(")
                continue
        parts.append(token.value)
    return "=" + "".join(parts)


class Workbook:
    def __init__(self, theme: str = "boardroom", themes_path: Path | str | None = None):
        theme_values = load_theme(theme, themes_path)
        if int(theme_values["bg"][1:3], 16) < 128:
            raise ValueError(f"theme {theme!r} is for screens: a workbook needs a light theme")
        self.t = {key: value.lstrip("#") if isinstance(value, str) else value for key, value in theme_values.items()}
        self.book = openpyxl.Workbook()
        self.book.remove(self.book.active)
        self.first_title = ""
        self.sheets: list[Sheet] = []

    def sheet(self, name: str, title: str, subtitle: str = "", landscape: bool = True) -> "Sheet":
        if name.lower() in (existing.lower() for existing in self.book.sheetnames):
            raise ValueError(f"a sheet named {name!r} exists")
        sheet = Sheet(self, self.book.create_sheet(name), title, subtitle, landscape)
        self.sheets.append(sheet)
        return sheet

    def inputs(self, name: str, title: str, rows: list[tuple[str, str, float, str, str]]) -> "Sheet":
        """Assumptions as (label, defined name, value, number format, source). Formulas use the defined name."""
        sheet = self.sheet(name, title, "Change only the blue cells. Every other sheet follows.")
        start = sheet.next_row + 1
        sheet.table(["Assumption", "Value", "Source"], [[label, value, source] for label, _, value, _, source in rows], filters=False)
        for offset, (_, defined, _, number_format, _) in enumerate(rows):
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{2,}", defined) or re.fullmatch(r"[A-Za-z]{1,3}[0-9]+", defined):
                raise ValueError(f"{defined!r} is not a usable name: use words such as growth_rate")
            if defined.lower() in (existing.lower() for existing in self.book.defined_names):
                raise ValueError(f"the name {defined!r} is used twice")
            cell = sheet.ws.cell(start + offset, 3)
            cell.number_format = number_format
            cell.font = Font(name=self.t["body_font"], size=11, color=INPUT_BLUE)
            cell.fill = PatternFill("solid", fgColor=self.t["surface"])
            self.book.defined_names[defined] = DefinedName(defined, attr_text=f"{quote_sheetname(name)}!$C${start + offset}")
        return sheet

    def save(self, path: str) -> str:
        if not self.book.sheetnames:
            raise ValueError("the workbook has no sheets")
        self.book.calculation.fullCalcOnLoad = True
        for sheet in self.sheets:
            if len(sheet.header_rows) == 1:  # with two tables, a repeated header would describe the wrong one
                sheet.ws.print_title_rows = f"{sheet.header_rows[0]}:{sheet.header_rows[0]}"
        properties = self.book.properties
        properties.creator, properties.title = "", properties.title or self.first_title
        properties.created = properties.modified = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
        self.book.save(path)
        return path


class Sheet:
    """Column A is a narrow margin, so content starts in column B."""

    def __init__(self, owner: Workbook, ws, title: str, subtitle: str, landscape: bool):
        self.t, self.ws = owner.t, ws
        owner.first_title = owner.first_title or title
        ws.sheet_view.showGridLines = False
        ws.sheet_properties.tabColor = self.t["accent"]
        ws.column_dimensions["A"].width = 2.5
        self._put(2, 2, title, Font(name=self.t["heading_font"], size=18, color=self.t["text"]))
        ws.row_dimensions[2].height = 27
        if subtitle:
            self._put(3, 2, subtitle, self._font(color="muted"))
        self.next_row = 5
        self._has_table = False
        self.header_rows: list[int] = []
        page = ws.page_setup
        page.orientation, page.paperSize = "landscape" if landscape else "portrait", ws.PAPERSIZE_A4
        page.fitToWidth, page.fitToHeight = 1, 0
        ws.sheet_properties.pageSetUpPr = openpyxl.worksheet.properties.PageSetupProperties(fitToPage=True)
        ws.page_margins.left = ws.page_margins.right = 0.5
        ws.page_margins.top, ws.page_margins.bottom = 0.6, 0.7
        ws.oddFooter.left.text, ws.oddFooter.right.text = title.replace("&", "&&"), "Page &P of &N"

    def _font(self, bold: bool = False, color: str = "text", size: float = 11) -> Font:
        return Font(name=self.t["body_font"], size=size, bold=bold, color=self.t[color])

    def _put(self, row: int, column: int, value, font: Font, formula: bool = False):
        cell = self.ws.cell(row, column, file_formula(value) if formula else value)
        if not formula and isinstance(value, str) and value[:1] in ("=", "+", "-", "@"):
            cell.data_type, cell.quotePrefix = "s", True  # stays text, also after a person edits the cell
        cell.font = font
        return cell

    def table(self, header: list[str], rows: list[list], formats: dict[str, str] | None = None, total: dict[str, str] | None = None,
              bars: str = "", choices: dict[str, list[str]] | None = None, filters: bool = True, text: set[str] | None = None) -> tuple[int, int]:
        """Writes a table and returns its first and last data row.

        formats: number format per column. total: {"Column": "SUM"} adds a formula row. bars: column with data bars.
        choices: allowed values per column, as a drop-down list. text: columns with data from users or other systems,
        where a value such as "=HYPERLINK(..)" must stay text. In every other column a leading = makes a formula.
        """
        if any(len(row) != len(header) for row in rows) or not rows:
            raise ValueError("a table needs rows, with one cell for each header")
        for name in [*(formats or {}), *(total or {}), *(choices or {}), *([bars] if bars else []), *(text or ())]:
            if name not in header:
                raise ValueError(f"no column named {name!r}")
        ws, formats, head = self.ws, formats or {}, self.next_row
        first, last = head + 1, head + len(rows)
        line = Side(style="thin", color=self.t["line"])
        strong = Side(style="medium", color=self.t["text"])
        live = [name not in (text or ()) for name in header]
        numeric = [any(isinstance(r[c], (int, float)) or (live[c] and str(r[c]).startswith("=")) for r in rows) for c in range(len(header))]
        for c, name in enumerate(header):
            cell = self._put(head, c + 2, name, self._font(bold=True, color="muted"))
            cell.border = Border(bottom=strong)
            cell.alignment = Alignment(horizontal="right" if numeric[c] else "left", vertical="center", wrap_text=True, indent=0 if numeric[c] or c == 0 else 1)
        ws.row_dimensions[head].height = 24
        for r, values in enumerate(rows, start=first):
            ws.row_dimensions[r].height = 19
            for c, value in enumerate(values):
                is_formula = live[c] and isinstance(value, str) and value.startswith("=")
                if is_formula:
                    value = value.replace("{row}", str(r)).replace("{prev}", str(r - 1)).replace("{first}", str(first))
                cell = self._put(r, c + 2, value, self._font(), is_formula)
                cell.border = Border(bottom=line)
                long = isinstance(value, str) and not is_formula and len(value) > 46
                cell.alignment = Alignment(horizontal="right" if numeric[c] else "left", vertical="center", indent=0 if numeric[c] or c == 0 else 1, wrap_text=long)
                if long:
                    ws.row_dimensions[r].height = max(ws.row_dimensions[r].height, 4 + 15 * (1 + len(value) // 40))
                if header[c] in formats:
                    cell.number_format = formats[header[c]]
        if total:
            row = last + 1
            ws.row_dimensions[row].height = 21
            for c, name in enumerate(header):
                letter = get_column_letter(c + 2)
                value = f"={total[name]}({letter}{first}:{letter}{last})" if name in total else ("Total" if c == 0 else None)
                cell = self._put(row, c + 2, value, self._font(bold=True), name in total)
                cell.border = Border(top=Side(style="thin", color=self.t["text"]))
                cell.alignment = Alignment(horizontal="right" if name in total else "left", vertical="center")
                if name in formats:
                    cell.number_format = formats[name]
        if bars:
            letter = get_column_letter(header.index(bars) + 2)
            # Shares are drawn against 100%, so that a bar for 60% fills 60% of the cell.
            share = "%" in formats.get(bars, "") and all(not isinstance(v[header.index(bars)], (int, float)) or v[header.index(bars)] <= 1 for v in rows)
            limit = {"end_type": "num", "end_value": 1} if share else {"end_type": "max"}
            ws.conditional_formatting.add(f"{letter}{first}:{letter}{last}", DataBarRule(start_type="num", start_value=0, color=self.t["accent"], minLength=0, maxLength=100, **limit))
        for name, allowed in (choices or {}).items():
            if len(",".join(allowed)) > 255 or any("," in value for value in allowed):
                raise ValueError("a drop-down list takes at most 255 characters and no commas: use a range")
            rule = DataValidation(type="list", formula1='"' + ",".join(allowed) + '"', allow_blank=True, showErrorMessage=True)
            letter = get_column_letter(header.index(name) + 2)
            rule.add(f"{letter}{first}:{letter}{last}")
            ws.add_data_validation(rule)
        self._fit(header, rows, formats)
        if not self._has_table:  # one frozen header and one filter per sheet
            ws.freeze_panes = ws.cell(first, 3)
            if filters:
                ws.auto_filter.ref = f"B{head}:{get_column_letter(len(header) + 1)}{last}"
            self._has_table = True
        self.header_rows.append(head)
        self.next_row = last + (4 if total else 3)
        return first, last

    def _fit(self, header, rows, formats) -> None:
        for c, name in enumerate(header):
            longest = len(name) + 3  # room for the filter arrow
            for row in rows:
                value = row[c]
                if isinstance(value, str) and value.startswith("="):
                    longest = max(longest, 12)
                elif isinstance(value, (int, float)):
                    pattern = formats.get(name, "").split(";")[0]
                    literal = len(re.sub(r'[#0.,?_*\\"]', "", pattern))
                    longest = max(longest, literal + (len(f"{value:,.2f}") if "." in pattern else len(f"{value:,.0f}")))
                else:
                    longest = max(longest, len(str(value)))
            dimension = self.ws.column_dimensions[get_column_letter(c + 2)]
            dimension.width = max(dimension.width if dimension.customWidth else 0, min(max(longest + 2, 11), 48))

    def note(self, text: str) -> None:
        self._put(self.next_row, 2, text, self._font(color="muted", size=10))
        self.next_row += 2

    def chart(self, kind: str, title: str, header_row: int, last_row: int, label_column: int, value_columns: list[int], anchor: str,
              number_format: str = "#,##0", negative: bool = False) -> None:
        """A native chart over cells of this sheet. Columns are numbers, with B as 2.

        Column charts start at zero. Set negative=True if values can fall below it, or they would be cut off.
        """
        if kind not in ("line", "column"):
            raise ValueError("kind is 'line' or 'column'")
        if len(value_columns) > len(self.t["chart"]):
            raise ValueError("more than 5 series: group the small ones")
        cells = [self.ws.cell(r, c).value for c in value_columns for r in range(header_row + 1, last_row + 1)]
        if kind == "column" and not negative and any(isinstance(v, (int, float)) and v < 0 for v in cells):
            raise ValueError("the data has negative values: pass negative=True")
        chart = LineChart() if kind == "line" else BarChart()
        for column in value_columns:
            chart.add_data(Reference(self.ws, min_col=column, min_row=header_row, max_row=last_row), titles_from_data=True)
        chart.set_categories(Reference(self.ws, min_col=label_column, min_row=header_row + 1, max_row=last_row))
        chart.title, chart.height, chart.width, chart.style = title, 8, 16, 2
        chart.title.tx.rich.p[0].pPr = ParagraphProperties(algn="l", defRPr=self._character(1300, "text", True))
        for run in chart.title.tx.rich.p[0].r:
            run.rPr = self._character(1300, "text", True)
        chart.title.overlay = False
        chart.title.layout = Layout(manualLayout=ManualLayout(xMode="edge", yMode="edge", x=0.02, y=0.03))
        if len(value_columns) > 1:
            chart.legend.position = "b"
        else:
            chart.legend = None
        for axis in (chart.x_axis, chart.y_axis):
            axis.delete = False
            axis.majorTickMark = "none"
            axis.txPr = RichText(p=[Paragraph(pPr=ParagraphProperties(defRPr=self._character(1000, "muted")), endParaRPr=CharacterProperties())])
        chart.x_axis.graphicalProperties = GraphicalProperties(ln=LineProperties(solidFill=self.t["line"]))
        chart.y_axis.graphicalProperties = GraphicalProperties(ln=LineProperties(noFill=True))
        chart.y_axis.majorGridlines.spPr = GraphicalProperties(ln=LineProperties(solidFill=self.t["line"], w=6350))
        chart.y_axis.number_format = number_format
        if kind == "column":
            chart.gapWidth = 60
            chart.y_axis.scaling.min = None if negative else 0
        chart.x_axis.tickLblPos = "low"
        for index, series in enumerate(chart.series):
            colour = self.t["chart"][index].lstrip("#")
            if kind == "line":
                series.smooth = False
                series.graphicalProperties.line.solidFill, series.graphicalProperties.line.width = colour, 28575
            else:
                series.graphicalProperties.solidFill = colour
                series.graphicalProperties.line.noFill = True
        chart.graphical_properties = GraphicalProperties(ln=LineProperties(noFill=True))
        self.ws.add_chart(chart, anchor)
        self.next_row = max(self.next_row, openpyxl.utils.cell.coordinate_from_string(anchor)[1] + 18)
        if self.next_row <= 60:  # keep the chart in one piece when printed
            self.ws.page_setup.fitToHeight = 1

    def _character(self, size: int, colour: str, bold: bool = False) -> CharacterProperties:
        return CharacterProperties(sz=size, b=bold, solidFill=self.t[colour], latin=DrawingFont(typeface=self.t["body_font"]))
