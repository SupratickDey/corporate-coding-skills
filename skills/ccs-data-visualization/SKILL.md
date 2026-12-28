---
name: ccs-data-visualization
description: Chart standard - choosing a chart, axes, labels, highlight colour, dashboards layout, matplotlib style. Use when making or reviewing a chart, graph or dashboard for a deck, document, sheet or web page.
---

# Data Visualization Standard

How to choose, draw and check charts that show one finding honestly. Colours come from `ccs-visual-design`. For monitoring dashboards and alerts use `ccs-monitoring-alerting`. `scripts/chart_style.py` draws themed charts with matplotlib; `references/chart-recipes.md` has code and harder cases.

## When to use

- Any chart in a deck, report, workbook or web page.
- A dashboard that people read to decide something.
- Reviewing a chart for accuracy, clarity or accessibility.

## Before drawing

1. Write the finding as a sentence. It becomes the title. If there is no finding, a table or no chart may be better.
2. Check the data: units, missing periods, duplicates, totals against the source, and whether groups are comparable.
3. Decide whether it is a chart at all. One or two numbers are text or a large figure. Exact lookup is a table.

## Choose by the question

| Question | Chart | Avoid |
| --- | --- | --- |
| How did it change over time? | Line; columns for few periods | Pie per period |
| Which is larger? | Bars, sorted, horizontal for long names | Radar, 3D |
| How far from a target? | Bars with a target line, or a dot and a line | Gauges |
| What are the parts of a whole? | Stacked bar, or a sorted bar of shares | Pie with more than 4 slices |
| How do parts change over time? | Lines, or a stacked area for few parts | Many stacked columns |
| Are two measures related? | Scatter | Two y-axes |
| How are values spread? | Histogram, box or strip plot | A bar of averages alone |
| Same pattern in many groups? | Small multiples with the same axes | Ten lines in one chart |
| Where? | Map only if place explains the pattern | A map of population in disguise |

## Honest axes

- Bars start at zero, always. Their length is the message.
- Lines and dots may start elsewhere when the change matters. Label the axis, and say so if the start could mislead.
- One y-axis. Two scales can be made to show any relation. Use two charts, or index both to 100.
- Equal steps in time get equal distances. Show gaps in the data as gaps.
- Use a log scale only for growth rates or very wide ranges, and name it in the subtitle.
- Show uncertainty when the decision depends on it: a range, an interval or the number of cases. Say what the interval is.
- Mark estimates, forecasts and simulated data in the chart itself, for example with a dashed line and a label.
- Do not choose the period, the baseline or the bins to improve the story. Say if another choice changes the finding.

## Drawing

- Title states the finding, subtitle gives measure, unit and period, and the source is below.
- Label lines at their ends and bars at their tips. Use a legend only when labels do not fit, in the order of the data.
- If the values are on the bars, remove the value axis and the gridlines. If not, keep a few light gridlines.
- Highlight one series or category with the accent and leave the rest grey. At most 5 colours in a chart; group the rest as "Other".
- Keep the order of categories meaningful: by value, by time or by a natural order. Not by alphabet.
- Keep text horizontal. If labels do not fit, turn the chart, shorten them or show every second one.
- No 3D, shadows, gradients, background pictures or patterns.
- Use a native chart in PowerPoint and Excel, so that people can correct it. Use a picture for documents and for forms that Office lacks.

```python
from chart_style import Style

style = Style("boardroom")
fig, ax = style.figure(6.5, 2.6)
style.bars(ax, ["South", "East", "West", "North"], [97.8, 96.9, 96.4, 92.1], highlight="North", fmt="{:.1f}%")
style.finish(fig, ax, "The north region is the only one below target", "Parcels delivered on time, Q3 2026", source="Tracking events")
style.save(fig, "on-time.png")
```

## Dashboards

- Name the user and the decision first. Remove every chart that does not serve it.
- Put the state and the change of the main measure at the top left, then what explains it, then detail.
- Each number has a comparison: target, last period or the same period last year.
- Use the same time range and filters for the whole page, and show them. Show when the data was last updated.
- Five to nine elements on a page. Keep positions fixed, so that people learn where to look.

## Accessibility

- Do not depend on colour: labels, position, line style or a second cue carry it too. Check in greyscale.
- Marks that carry meaning have 3:1 contrast with the background, and text 4.5:1. Marks in light grey are context only, with their values or names readable.
- Alt text gives the type, the finding and the key values. Offer the data as a table when the reader may need it.
- On the web, tooltips add detail but never hold the only copy of a value, and they work with a keyboard.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "The differences are invisible if the bars start at zero." | Then they are small. Show the differences as their own chart, or use dots. |
| "A second axis saves space." | It suggests a relation that the scales create. Use two charts. |
| "All ten series are important." | Nobody can follow ten. Use small multiples or highlight one. |
| "The tool chose the colours." | Defaults colour everything equally. Decide what matters. |
| "A pie is friendlier." | People compare lengths better than angles. Use a bar. |

## Review checklist

- [ ] The title states a finding that the data supports, and the chart type fits the question.
- [ ] Plotted values were compared with the source, including the total and the largest and smallest value.
- [ ] Bars start at zero; there is one y-axis; time steps are even.
- [ ] Measure, unit, period and source are on the chart; estimates are marked.
- [ ] Series are labelled directly or have a legend; one thing is highlighted.
- [ ] It works in greyscale and at its final size, with alt text.
- [ ] The finished picture or slide was looked at, not only the code.
