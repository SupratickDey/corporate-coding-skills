---
name: ccs-presentations
description: Presentation standard - PowerPoint pptx decks, pitch decks, slides, slide titles, layouts, speaker notes. Use when creating, restyling or reviewing a slide deck.
---

# Presentation Standard

How to make a deck that looks designed, reads in seconds and stays editable in PowerPoint. Colour, type and layout rules are in `ccs-visual-design`; chart choice is in `ccs-data-visualization`. `scripts/deck_kit.py` builds the slides, `scripts/check_deck.py` finds faults, and `references/slide-patterns.md` has the code for each layout.

## When to use

- A new deck, a pitch, a review, a training or a steering meeting.
- Restyling or shortening a deck, or adding slides to one.
- Reviewing a deck before it is sent.

If the organisation or the tool you run in has its own slide format or template skill, use that for the file and keep the story and review rules from here.

## Story first

1. Write one sentence: after this deck, the audience will decide or do what?
2. Write the titles only, as full sentences that state the finding. Read in order, they must tell the whole story.
   - Weak: "Q3 results". Strong: "Express overtook standard delivery in the third quarter".
3. Put the answer first for executives: conclusion, reasons, evidence, request. Save suspense for a keynote.
4. Give each slide one message and the one piece of evidence that proves it. If the title needs "and", split the slide.
5. End with decisions, owners and dates. Not with "Thank you" or "Questions?".
6. Move detail to an appendix or a document. A deck for reading may carry more text than a deck for presenting; ask which one it is, or say which you assumed.

| Length | Slides |
| --- | --- |
| 5 minutes | 3 to 5 |
| 15 minutes | 8 to 10 |
| 30 minutes | 12 to 18 |

## Pick the layout from the content

| Content | Method in `deck_kit.py` |
| --- | --- |
| Opening, chapter | `cover`, `section` |
| Two to four headline numbers | `kpis` |
| Trend, comparison, ranking | `chart` with `line`, `column`, `stacked` or `bar` |
| Exact values, up to 8 rows | `table` |
| Two options | `compare`, with `recommend` |
| Process or milestones | `steps` |
| The sentence to remember | `statement` |
| Screenshot, photo, diagram | `picture` |
| Points without another shape | `bullets`, at most 6 |
| Decisions and next steps | `actions` |

Bullets are the last choice, not the first. Never use the same layout more than three times in a row.

## Slide rules

- 16:9, 13.333 by 7.5 inches. One margin on all slides.
- Titles at 28 to 32 pt, at most two lines. Body at 18 to 24 pt. Nothing under 12 pt; that size is for sources and page numbers.
- At most 75 words on a slide that is presented, tables included.
- Put titles and body text in placeholders and fonts and colours in the slide master, so that outline view, screen readers and theme changes work. Do not draw titles as text boxes.
- Use native charts and tables. A picture of a chart cannot be corrected by the person who gets the deck.
- Every chart title says what to see. Colour the series it talks about and leave the rest grey.
- State source, period and unit on every slide with numbers.
- Put what you would say into the speaker notes, and keep it off the slide.
- No animation, except to reveal steps that would confuse if shown at once. No sound, no spinning transitions.

```python
from deck_kit import Deck

deck = Deck("boardroom", footer="Operations review")
deck.cover("Express delivery now pays for itself", "For the leadership team", "Q3 2026")
deck.chart(
    "The north region is the only one below target",
    "bar",
    ["South", "East", "West", "North"],
    {"On time": [0.978, 0.969, 0.964, 0.921]},
    highlight="North",
    number_format="0.0%",
    takeaway="One depot covers twice the area of the others.",
    source="Tracking events, July to September 2026",
)
deck.actions("Decisions and next steps", [("Approve the third depot", "Leadership team", "Today")])
deck.save("review.pptx")
```

## Working on an existing deck

- Keep its template, master, fonts and tone. Copy the closest existing slide and change its content; do not bring in a second style.
- Read all slides first, as text and as a render. Change only what was asked, and list what else you noticed.
- Work on a copy. Keep notes, comments, animations and hidden slides unless told otherwise.
- `python-pptx` keeps charts and SmartArt it does not change, but it cannot edit SmartArt or keep some newer effects. Compare the render before and after.

## Accessibility

- A unique title on every slide, and a reading order that follows the layout.
- Alt text on pictures, charts and tables that says what they show, not "chart". Leave out "image of".
- Meaning never by colour alone. Contrast as in `ccs-visual-design`.
- Link text names the target. Videos have captions.

## Check and look

```bash
python3 scripts/check_deck.py review.pptx
bash ../ccs-visual-design/scripts/render_preview.sh review.pptx
```

`check_deck.py` measures text against its box and reports overflow, overlap, small text, missing titles and missing alt text. It does not judge the design. Look at every slide. Fix the text by cutting words, not by shrinking the font, then run both again.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "I will put the details on the slide so nothing is lost." | The audience reads instead of listening. Use notes or an appendix. |
| "Bullets are quicker." | They hide how the points relate. A comparison, a sequence or a number has its own layout. |
| "I pasted the chart as a picture so it looks right." | Nobody can fix a number in it. Use a native chart. |
| "The checker passed, so the deck is done." | It cannot see an ugly slide. Look at the render. |
| "Topic titles are neutral." | They make every reader find the point alone. State it. |

## Review checklist

- [ ] The titles alone tell the story, and each states a finding.
- [ ] One message per slide, with evidence that proves it.
- [ ] The first slides give the answer; the last one gives decisions, owners and dates.
- [ ] Every number has a unit, a period and a source, and matches the source.
- [ ] `check_deck.py` reports no errors, and every warning is fixed or explained.
- [ ] Every slide was rendered and looked at at full size.
- [ ] Titles are placeholders, charts and tables are native, and alt text is present.
- [ ] The file opens in PowerPoint without a repair message, or the report says that this was not tested.
