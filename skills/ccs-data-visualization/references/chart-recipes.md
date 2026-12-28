# Chart recipes

Code for `scripts/chart_style.py` and matplotlib. Install with `pip install "matplotlib>=3.8"`. All data here is invented sample data.

## Contents

1. Line with direct labels
2. Bars with a target line
3. Scatter with named points
4. Forecast as a dashed line
5. Small multiples
6. Many categories
7. Sizes

## 1. Line with direct labels

```python
import sys

sys.path.insert(0, "path/to/ccs-data-visualization/scripts")
from chart_style import Style

style = Style("evergreen")
months = ["Apr", "May", "Jun", "Jul", "Aug", "Sep"]
fig, ax = style.figure()
style.line(ax, months, {"Solar": [12, 15, 19, 24, 26, 25], "Wind": [21, 18, 16, 15, 17, 20]}, highlight="Solar")
style.finish(fig, ax, "Solar passed wind in June", "Output in GWh, 2026", source="Grid operator")
style.save(fig, "output.png")
```

## 2. Bars with a target line

```python
fig, ax = style.figure(6.5, 2.8)
style.bars(ax, ["Lyon", "Porto", "Graz"], [88, 97, 93], highlight="Lyon", fmt="{:.0f}%")
ax.axvline(95, color=style.t["text"], linewidth=1, linestyle=(0, (4, 3)), zorder=1.5)  # value labels stay on top
ax.annotate("Target 95%", (95, 1.0), xycoords=("data", "axes fraction"), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=9.5, fontfamily=style.body, color=style.t["text"])
style.finish(fig, ax, "Lyon is furthest from the target", "Orders shipped the same day, September 2026", source="Warehouse system")
style.save(fig, "target.png")
```

## 3. Scatter with named points

```python
size = [4, 6, 9, 12, 15, 21, 26, 33]
cost = [5.4, 5.1, 5.2, 4.7, 4.6, 4.4, 4.9, 4.0]
fig, ax = style.figure()
ax.set_xlabel("Parcels a day, thousands")
style.scatter(ax, size, cost, labels={6: "Harbour"})
style.finish(fig, ax, "Harbour costs more than its size explains", "Cost per parcel, EUR", source="Finance, 2026")
style.save(fig, "scatter.png")
```

## 4. Forecast as a dashed line

```python
fig, ax = style.figure()
style.line(ax, ["2023", "2024", "2025", "2026", "2027"], {"Revenue": [10, 12, 13, None, None], "Forecast": [None, None, 13, 15, 17]}, highlight="Forecast")
ax.lines[1].set_linestyle((0, (4, 3)))
style.finish(fig, ax, "Revenue should reach 17 million by 2027", "EUR millions", source="Finance; 2026 and 2027 are forecasts")
style.save(fig, "forecast.png")
```

`None` leaves a gap. Repeat the last actual value as the first forecast value, so that the lines meet.

## 5. Small multiples

```python
data = {"North": [3, 4, 6], "South": [5, 5, 5], "East": [6, 4, 3]}
fig, axes = style.panels(3)
for ax, (name, values) in zip(axes, data.items()):
    ax.plot(values, color=style.t["accent"], linewidth=2.2)
    ax.set_title(name, loc="left", fontsize=10, fontfamily=style.body, color=style.t["text"])
    ax.set_xticks([0, 2], ["Q1", "Q3"])
style.finish(fig, axes[0], source="Order system, thousands")
style.save(fig, "multiples.png")
```

The shared y-axis makes the panels comparable. Order them by the finding, not by the alphabet.

## 6. Many categories

Show the largest 7 to 10 and add the rest as "Other (n items)", with the total in the subtitle. If the reader must find one item among many, use a table with a filter.

## 7. Sizes

| Place | Figure size in inches | Smallest text |
| --- | --- | --- |
| Full text width, A4 | 6.3 by 3.4 | 8.5 pt |
| Half a slide | 6 by 4.2 | 12 pt: scale the fonts up by 1.4 |
| Full slide | Use a native chart | 12 pt |
| Web | 8 by 4.5, SVG | 12 px at the displayed size |

Draw at the size at which the chart is placed. A chart that is shrunk to fit has text that is too small.
