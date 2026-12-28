---
name: ccs-spreadsheets
description: Excel workbook standard - xlsx models, budgets, trackers, formulas, inputs, number formats, print setup. Use when creating, formatting or reviewing a spreadsheet.
---

# Spreadsheet Standard

How to make workbooks that are correct, easy to follow and pleasant to look at. Colour rules are in `ccs-visual-design`, chart choice in `ccs-data-visualization`. `scripts/sheet_kit.py` builds, `scripts/check_workbook.py` recalculates and checks, and `references/workbook-patterns.md` has code.

## When to use

- Budgets, forecasts, business cases, trackers, reports and data extracts for people who work in Excel.
- Repairing, formatting or reviewing a workbook.

Use a database or a pipeline instead when several systems write to the data, when it grows past about 100,000 rows, or when it holds sensitive personal data.

## Structure

1. Separate inputs, calculations and results. Small models may use one sheet with three clear blocks.
2. Put every assumption in one place, once, with its unit, source and date. Name the cells (`volume_growth`) and use the names in formulas.
3. One table per block, with one header row, one kind of value per column, no merged cells and no blank rows inside.
4. Give the first sheet the answer: the result and the inputs that move it. Order the others from left to right as the calculation flows.
5. Start each sheet with a title and a line that says what it shows and in which unit.

## Formulas

- Calculate in the workbook. A value that was worked out elsewhere and pasted in goes stale without a sign.
- Never type a number into a formula. `=B4*(1+volume_growth)`, not `=B4*1.12`. Only constants of nature or time are fine, such as 12 months.
- Use the same formula across the whole row or column. An exception gets its own row and a note.
- Prefer `SUMIFS`, `XLOOKUP` or `INDEX` with `MATCH` over nested `IF`. Split a formula longer than about 80 characters into steps.
- `XLOOKUP`, `FILTER` and `LET` need Excel 2021 or later, and `LAMBDA` needs Excel 2024 or Microsoft 365. Ask what the reader has. In a file written by code, prefer `INDEX` with `MATCH`: newer functions need a hidden prefix, which `sheet_kit.py` adds for common functions with one result. It refuses the rest.
- Do not hide errors with a blanket `IFERROR(..., 0)`. Handle the case you expect (`IF(C5=0, "", B5/C5)`) and let others show.
- Avoid volatile functions (`OFFSET`, `INDIRECT`, `TODAY`) in models that must be reproducible.
- Add checks that must be zero, such as assets minus liabilities, and show them on the first sheet.

## Format

| Item | Rule |
| --- | --- |
| Inputs | Blue text (`0000FF`) on a light fill. Formulas are black |
| Numbers | Right-aligned, thousands separator, as few decimals as the decision needs, unit in the header |
| Negatives | Minus sign or brackets, the same everywhere. Red only as an addition |
| Percentages | Real values with a `%` format: 0.12, not 12 |
| Dates | Real dates with an unambiguous format, `yyyy-mm-dd` or `d mmm yyyy` |
| Identifiers | Text, so that leading zeros and long numbers survive |
| Header | Frozen, with a filter on data tables |
| Lines | Hairlines between rows, a stronger one under the header. Gridlines off on sheets for reading |
| Columns | Wide enough for the longest value; `####` is a fault |
| Print | Landscape, fit to one page wide, header row repeated, page number |

Use conditional formatting for one message per table. Two or more colour scales side by side cancel each other.

```python
from sheet_kit import Workbook

book = Workbook("boardroom")
book.inputs("Inputs", "Assumptions", [("Growth a year", "volume_growth", 0.12, "0%", "Sales plan, October 2026")])
sheet = book.sheet("Forecast", "Parcel forecast", "Thousands of parcels")
first, last = sheet.table(
    ["Year", "Parcels"],
    [["2026", 5200], ["2027", "=C{prev}*(1+volume_growth)"], ["2028", "=C{prev}*(1+volume_growth)"]],
    formats={"Parcels": "#,##0"},
)
sheet.chart("column", "Parcels, thousands", first - 1, last, 2, [3], f"B{sheet.next_row}")
book.save("forecast.xlsx")
```

## Working on an existing workbook

- Keep its layout, styles and conventions. Work on a copy.
- `openpyxl` drops what it does not know, including some charts, images, slicers and newer conditional formats. Check for them first; if they are there, edit in Excel or LibreOffice, or say what would be lost.
- Do not load with `data_only=True` and save: that replaces every formula with its last value.
- After inserting rows, check every formula, name, chart range and validation. `openpyxl` does not move references.

## Safety

- Text from users or systems that starts with `=`, `+`, `-` or `@` can run as a formula. Name such columns in `text={"Comment"}` of `sheet.table`, which keeps them as text. In CSV files, prefix the value with an apostrophe.
- Do not send macros unless asked. Never enable macros or external links in a file you did not make.
- Hidden sheets, hidden columns and pivot caches still hold their data. Remove what the reader should not have.

## Check and look

```bash
python3 scripts/check_workbook.py forecast.xlsx
bash ../ccs-visual-design/scripts/render_preview.sh forecast.xlsx
```

`check_workbook.py` recalculates a copy with LibreOffice and reports formula errors, clipped numbers, charts that hide negative values, typed constants and broken patterns. Then test the model: recompute one total by hand, set an input to zero and to an extreme value, and see whether the result moves as expected.

Files from `sheet_kit.py` hold no calculated values until Excel or LibreOffice saves them, so previews and mail viewers can show empty cells. If the reader will only preview the file, open and save it once, or send a PDF too.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "I calculated it in Python and pasted the results." | The reader changes an input and nothing happens. Write the formula. |
| "Everyone knows that 1.18 is the tax rate." | It changes, and it is in forty cells. Make it a named input. |
| "Merged cells look better." | They break sorting, filters and copying. Use alignment across a selection. |
| "There are no errors, so it is right." | A wrong range gives a plausible number. Recompute one total independently. |

## Review checklist

- [ ] Inputs are separate, named, blue, and have a unit, a source and a date.
- [ ] No typed constants in formulas; one formula pattern for each row or column.
- [ ] `check_workbook.py` reports no errors, and every warning is fixed or explained.
- [ ] One total was recomputed independently, and extreme inputs give sensible results.
- [ ] Number formats, units, alignment and column widths are right; headers are frozen.
- [ ] Each sheet has a title and prints on one page width.
- [ ] No hidden data, external links or macros that the reader does not expect.
