#!/usr/bin/env python3
"""Recalculate a copy of an .xlsx file and find the faults that a reader would hit.

Errors (exit 1):   formulas that give an Excel error such as #REF! or #DIV/0!, numbers and dates too wide
                   for their column (Excel shows ####), column or bar charts whose axis cuts off negative values
Warnings:          numbers typed into formulas (other than 0, 1, 2, 12, 100 and 1000), a column where a number sits
                   between formulas, no frozen header on a sheet with more than 20 rows, numbers stored as text,
                   functions that this LibreOffice does not know, and cells that depend on them, which need a look in Excel

The original file is never changed, and values that it has stored are thrown away and calculated again.
LibreOffice does the calculation. Widths are estimated. Text that is cut off by the next cell is not reported.

Usage: check_workbook.py FILE.xlsx
Exit codes: 0 no errors, 1 errors, 2 unreadable input or missing LibreOffice. Needs openpyxl.
"""

from __future__ import annotations

import datetime
import re
import subprocess
import sys
import tempfile
import warnings as python_warnings
from pathlib import Path

import openpyxl
from openpyxl.formula import Tokenizer
from openpyxl.utils import FORMULAE, get_column_letter

ALLOWED = {"0", "1", "2", "12", "100", "1000"}


def recalculate(book, folder: Path) -> Path:
    copy = folder / "in" / "book.xlsx"
    copy.parent.mkdir()
    book.save(copy)  # openpyxl writes no stored results, so LibreOffice has to calculate every formula
    subprocess.run(["soffice", f"-env:UserInstallation=file://{folder}/profile", "--headless", "--convert-to", "xlsx:Calc MS Excel 2007 XML",
                    "--outdir", str(folder / "out"), str(copy)], check=True, capture_output=True, timeout=180)
    result = folder / "out" / "book.xlsx"
    if not result.is_file():
        raise RuntimeError("LibreOffice did not recalculate the file")
    return result


def typed_numbers(formula: str) -> list[str]:
    """Numbers written directly into a formula, outside function arguments that are only settings."""
    found, functions = [], []
    for token in Tokenizer(formula).items:
        if token.type == "FUNC":
            functions.append(token.value.upper().removeprefix("_XLFN.")) if token.subtype == "OPEN" else functions.pop()
        elif token.type == "OPERAND" and token.subtype == "NUMBER" and token.value not in ALLOWED:
            if not functions or not functions[-1].startswith(("ROUND", "VLOOKUP", "XLOOKUP", "INDEX", "MATCH", "DATE", "TEXT", "LEFT", "RIGHT", "MID")):
                found.append(token.value)
    return found


def shown_width(value, number_format: str) -> int:
    number_format = number_format.split(";")[0]
    decimals = len(match.group(1)) if (match := re.search(r"\.(0+)", number_format)) else 0
    scaled = value * 100 if "%" in number_format else value
    thousands = re.search(r"[0#](,+)(?![0#,])", number_format)  # each trailing comma divides by 1,000
    if thousands:
        scaled = value / 1000 ** len(thousands.group(1))
    separator = "," if re.search(r"[0#],[0#]", number_format) else ""
    literal = len(re.sub(r'[#0.,?_*;\\"]|\[[^\]]*\]', "", number_format))
    return len(f"{scaled:{separator}.{decimals}f}") + literal


def is_known(formula: str, names) -> bool:
    """True if every function and name in the formula exists, so that #NAME? must come from a cell it reads."""
    for token in Tokenizer(formula).items:
        if token.type == "FUNC" and token.subtype == "OPEN" and token.value.rstrip("(").upper() not in FORMULAE:
            return False
        if token.type == "OPERAND" and token.subtype == "RANGE" and "!" not in token.value:
            if not re.fullmatch(r"\$?[A-Za-z]{0,3}\$?\d*(:\$?[A-Za-z]{0,3}\$?\d*)?", token.value) and token.value.lower() not in names:
                return False
    return True


def hidden_negatives(sheet, values) -> list[str]:
    """Bar and column charts with a fixed minimum above a value that they plot."""
    found = []
    for chart in getattr(sheet, "_charts", []):
        minimum = chart.y_axis.scaling.min if type(chart).__name__.startswith("BarChart") and chart.y_axis is not None else None
        if minimum is None:
            continue
        for series in chart.series:
            reference = series.val.numRef.f if series.val is not None and series.val.numRef is not None else ""
            name, _, area = reference.rpartition("!")
            name = name.strip("'").replace("''", "'")
            if name not in values.sheetnames or not area:
                continue
            try:
                cells = values[name][area.replace("$", "")]
            except (ValueError, KeyError):  # a named range, for example
                continue
            rows = cells if isinstance(cells, tuple) else (cells,)
            flat = [c for row in rows for c in (row if isinstance(row, tuple) else (row,))]
            if any(isinstance(c.value, (int, float)) and c.value < minimum for c in flat):
                found.append(f"{sheet.title}: a chart axis starts at {minimum:g} and cuts off lower values in {reference}")
    return found


def check(path: Path) -> tuple[list[str], list[str]]:
    errors, warnings = [], []
    with tempfile.TemporaryDirectory() as folder:
        formulas = openpyxl.load_workbook(path)
        values = openpyxl.load_workbook(recalculate(formulas, Path(folder)), data_only=True)
        names = {name.lower() for name in formulas.defined_names}
        too_new = any(c.data_type == "f" and "_xlfn." in str(c.value) and values[s.title][c.coordinate].value == "#NAME?"
                      for s in formulas.worksheets for row in s.iter_rows() for c in row)
        for sheet in formulas.worksheets:
            results = values[sheet.title]
            errors += hidden_negatives(sheet, values)
            kinds: dict[int, list[tuple[int, str]]] = {}
            for row in sheet.iter_rows():
                for cell in row:
                    if cell.value is None:
                        continue
                    where = f"{sheet.title}!{cell.coordinate}"
                    result = results[cell.coordinate].value
                    is_formula = cell.data_type == "f"
                    if is_formula:
                        text = cell.value if isinstance(cell.value, str) else getattr(cell.value, "text", "")
                        if result == "#NAME?" and "_xlfn." in text:
                            warnings.append(f"{where}: this LibreOffice cannot calculate {text}: check it in Excel")
                        elif result == "#NAME?" and too_new and is_known(text, names):
                            warnings.append(f"{where}: {text} depends on a formula that this LibreOffice cannot calculate: check it in Excel")
                        elif isinstance(result, str) and re.fullmatch(r"#[A-Z0-9/]+[!?]?", result):
                            errors.append(f"{where}: {text} gives {result}")
                        numbers = typed_numbers(text) if text else []
                        if numbers:
                            warnings.append(f"{where}: {', '.join(numbers)} typed into {text}")
                    dimension = sheet.column_dimensions.get(get_column_letter(cell.column))
                    width = dimension.width if dimension is not None and dimension.customWidth else 8.43
                    if isinstance(result, (datetime.date, datetime.datetime)):
                        pattern = re.sub(r'\[[^\]]*\]|[\\"]', "", cell.number_format.split(";")[0])
                        if len(pattern) > width + 1:
                            errors.append(f"{where}: a date as {pattern} does not fit a column {width:g} wide")
                    elif isinstance(result, (int, float)) and not isinstance(result, bool):
                        kinds.setdefault(cell.column, []).append((cell.row, "formula" if is_formula else "number"))
                        if cell.number_format != "General" and not cell.is_date and shown_width(result, cell.number_format) > width:
                            errors.append(f"{where}: {result:g} does not fit a column {width:g} wide")
                    elif isinstance(cell.value, str) and not is_formula and re.fullmatch(r"\s*-?[\d,]+\.?\d*%?\s*", cell.value) and not re.fullmatch(r"(19|20)\d\d|0\d+", cell.value.strip()):
                        warnings.append(f"{where}: number stored as text")
            for cells in kinds.values():
                for (r1, a), (r2, b), (r3, c) in zip(cells, cells[1:], cells[2:]):
                    if (a, b, c) == ("formula", "number", "formula") and r3 - r1 == 2:
                        warnings.append(f"{sheet.title}!row {r2}: a typed number between formulas")
            if sheet.max_row > 20 and not sheet.freeze_panes:
                warnings.append(f"{sheet.title}: {sheet.max_row} rows and no frozen header")
    return errors, warnings


def main() -> int:
    if len(sys.argv) != 2 or not Path(sys.argv[1]).is_file():
        print("usage: check_workbook.py FILE.xlsx", file=sys.stderr)
        return 2
    python_warnings.filterwarnings("ignore", module="openpyxl")  # features it drops from the temporary copy only
    try:
        errors, warnings = check(Path(sys.argv[1]))
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # any malformed file: report it, never pass it
        print(f"error: cannot check {sys.argv[1]}: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    for line in errors:
        print(f"error: {line}")
    for line in warnings:
        print(f"warning: {line}")
    print(f"{len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
