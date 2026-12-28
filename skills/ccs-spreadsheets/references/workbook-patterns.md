# Workbook patterns

Code for `scripts/sheet_kit.py`. Install with `pip install "openpyxl>=3.1"`. The checker also needs LibreOffice. All data here is invented sample data.

## Contents

1. Model with inputs
2. Tracker with drop-down lists
3. Row placeholders in formulas
4. Number formats
5. Independent check

## 1. Model with inputs

```python
import sys

sys.path.insert(0, "path/to/ccs-spreadsheets/scripts")
from sheet_kit import Workbook

book = Workbook("evergreen")
book.inputs(
    "Inputs",
    "Assumptions",
    [
        ("Volume in year 1", "volume_start", 5200000, "#,##0", "Order system, 2026"),
        ("Growth a year", "volume_growth", 0.12, "0%", "Sales plan, October 2026"),
        ("Saving per parcel, EUR", "unit_saving", 0.18, "0.00", "Network simulation"),
        ("Investment, EUR", "investment", 1900000, "#,##0", "Supplier quotes"),
    ],
)
model = book.sheet("Case", "Depot business case", "EUR")
rows = [["Year 1", "=volume_start", "=C{row}*unit_saving", "=D{row}-investment"]]
rows += [[f"Year {n}", "=C{prev}*(1+volume_growth)", "=C{row}*unit_saving", "=E{prev}+D{row}"] for n in range(2, 6)]
first, last = model.table(
    ["Year", "Parcels", "Saving", "Cumulative"],
    rows,
    formats={"Parcels": "#,##0", "Saving": "#,##0", "Cumulative": "#,##0;[Red]-#,##0"},
    total={"Saving": "SUM"},
)
model.note("Cumulative is the saving to date minus the investment.")
model.chart("column", "Saving a year, EUR", first - 1, last, 2, [4], f"B{model.next_row}")
book.save("case.xlsx")
```

Content starts in column B, so the second column of a table is C. A column chart starts at zero: pass `negative=True` for a column such as Cumulative that can fall below it.

## 2. Tracker with drop-down lists

```python
tracker = Workbook("graphite")
actions = tracker.sheet("Actions", "Open actions", "Owners update the status every Friday")
actions.table(
    ["Action", "Owner", "Status", "Done"],
    [["Confirm the permit", "Site manager", "In progress", 0.6], ["Sign the lease", "Legal", "Not started", 0]],
    formats={"Done": "0%"},
    bars="Done",
    choices={"Status": ["Not started", "In progress", "Done"]},
)
tracker.save("actions.xlsx")
```

## 3. Row placeholders in formulas

| Placeholder | Becomes |
| --- | --- |
| `{row}` | The current row |
| `{prev}` | The row above |
| `{first}` | The first data row, for running totals such as `=SUM(D{first}:D{row})` |

## 4. Number formats

| Shows | Format |
| --- | --- |
| 1,234,567 | `#,##0` |
| 1,235 (thousands) | `#,##0,` with "thousands" in the header |
| (1,234) for negatives | `#,##0;(#,##0);"-"` |
| 12.5% | `0.0%` |
| 2026-10-03 | `yyyy-mm-dd` |
| 3.2x | `0.0"x"` |

## 5. Independent check

Recompute the main result outside the workbook from the same inputs, and compare it with the recalculated file:

```python
volume, total = 5200000, 0.0
for _ in range(5):
    total += volume * 0.18
    volume *= 1.12
print(round(total))  # 5946265, the same as the total of the Saving column
```
