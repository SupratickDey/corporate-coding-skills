# Slide patterns

Code for each layout of `scripts/deck_kit.py`. Install with `pip install "python-pptx>=1.0.2" Pillow`. All data here is invented sample data.

## Contents

1. Set up
2. Openers
3. Evidence
4. Decisions
5. Limits that the kit enforces
6. Outlines that work

## 1. Set up

```python
import sys

sys.path.insert(0, "path/to/ccs-presentations/scripts")
from deck_kit import Deck

deck = Deck("graphite", footer="Platform review", lang="en-GB")
```

The kit writes fonts, colours and positions into the master. To restyle a finished deck, change the theme colours in PowerPoint (Design, Variants, Colors): shapes, charts and text follow, except hairlines and the text on cover and section slides, which have fixed colours.

## 2. Openers

```python
deck.cover("Checkout is fast again", "Platform review", "October 2026", notes="Thank the on-call team.")
deck.section("What comes next", "Two decisions for today")
deck.statement("A typical checkout now loads in under a second", "The median was 2.8 seconds in June.")
```

## 3. Evidence

```python
deck.kpis(
    "Checkout is faster and fails less often",
    [
        ("0.9 s", "Median load time", "2.8 s in June"),
        ("0.2%", "Failed payments", "Target 0.5%"),
        ("+4%", "Completed orders", "Same traffic, four weeks before and after"),
    ],
    source="Web analytics, 1 to 28 September 2026",
)

deck.chart(
    "Checkout got faster with each release",
    "line",
    ["Jun", "Jul", "Aug", "Sep"],
    {"Checkout": [2.8, 2.1, 1.3, 0.9], "Search": [1.2, 1.2, 1.1, 1.2]},
    highlight="Checkout",
    number_format="0.0",
    source="Web analytics, median seconds",
)

deck.table(
    "Three services still miss their target",
    ["Service", "Target", "Actual"],
    [["Search", "1.0 s", "1.2 s"], ["Profile", "0.8 s", "1.1 s"], ["Reports", "3.0 s", "4.6 s"]],
    numeric={1, 2},
    widths=[3, 1, 1],
    source="Web analytics",
)

deck.picture("The new page asks for four fields", "screenshot.png", alt="Checkout page with name, address, card and a pay button")
```

Lines get their names at the right end when the ends are far enough apart, and a legend when they are not.

## 4. Decisions

```python
deck.compare(
    "Buying costs more but frees the team",
    ("Build", ["Four engineers for a quarter", "Full control"]),
    ("Buy", ["EUR 40,000 a year", "Live in three weeks"]),
    recommend="right",
)
deck.steps("Live in three weeks", [("Sign", "Legal review"), ("Connect", "Test with one shop"), ("Switch", "All shops, one a day")])
deck.actions("Decisions and next steps", [("Approve the purchase", "Product lead", "Today")])
deck.save("review.pptx")
```

## 5. Limits that the kit enforces

| Method | Limit | If you exceed it |
| --- | --- | --- |
| `bullets` | 6 points | Split the slide or cut |
| `kpis` | 2 to 4 numbers | Use a table |
| `chart` | 5 series | Group the small ones, or use small multiples |
| `table` | 8 rows, 6 columns | Appendix or workbook |
| `steps` | 3 to 5 steps | Group them into phases |
| `picture` | Alt text required | Write what the picture shows |

The kit does not shorten text. `check_deck.py` reports text that does not fit.

## 6. Outlines that work

| Deck | Slides |
| --- | --- |
| Decision | Recommendation, why now, options compared, cost and benefit, risks, decision needed |
| Status review | Headline numbers, what changed, what is off track and why, plan to recover, help needed |
| Pitch | Problem, who has it, solution, proof, market, business model, team, request |
| Technical proposal | Problem and limits, proposal in one picture, alternatives rejected and why, rollout, risks, decision |
| Training | What you will be able to do, one concept per slide with an example, exercise, summary |
