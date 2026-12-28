---
name: ccs-visual-design
description: Visual design standard - themes, colour, typography, layout grid, contrast, posters, brand look for decks, docs, sheets and charts. Use when something has to look professional or an output needs a theme.
---

# Visual Design Standard

The shared look behind every deck, document, workbook and chart. Good business design makes the point easy to find: one clear reading order, few colours, real alignment and enough empty space. The format skills build on this one: `ccs-presentations`, `ccs-office-documents`, `ccs-spreadsheets`, `ccs-data-visualization`. Web interfaces follow `ccs-html-css`.

## When to use

- Choosing a theme, or turning a brand guide into one.
- Making or reviewing any output that people judge by looking at it, including a one-page flyer or poster.
- Checking a finished file by looking at a render.

## Order of work

1. Write down the audience, the place where it is read (projected, on a laptop, printed) and the one thing that the reader should do or remember.
2. Write the content first. Design cannot repair a weak message, and layout depends on real text length.
3. If the person has a template, a brand guide or an earlier file, use it. Their look beats any theme here.
4. Otherwise pick one theme from `assets/themes.json` by its `use` line, tell the person which one, and go on. Do not stop to ask unless the choice is costly to change.
5. Build with the kit of the format skill, which reads the theme.
6. Render with `scripts/render_preview.sh FILE`, look at every page, fix, and render again.

## Themes

| Theme | Character | Fits |
| --- | --- | --- |
| `boardroom` | Navy and blue on white, serif titles | Board papers, strategy, finance |
| `editorial` | Warm paper, aubergine, brick red, serif titles | Proposals, thought leadership |
| `evergreen` | Deep green on white, sans | Operations, sustainability, healthcare |
| `graphite` | Near black, one orange accent, sans | Engineering and product reviews |
| `clinic` | Teal on white, serif titles | Research, training, public sector |
| `midnight` | Dark background, amber accent | Keynotes on a dark stage; never for print |

`scripts/check_theme.py` measures contrast and colour separation and passes for all six. The tokens, and how to turn a brand into a theme, are in `references/custom-themes.md`. Run the check after every change to a colour.

## Colour

- Use one accent, for the thing that matters most on the page. If three things wear the accent, nothing stands out.
- Give colour one meaning and keep it through the whole file. A region that is blue on page 2 is blue on page 9.
- Context is grey. Colour the one bar, line or row that the title talks about.
- Contrast: 4.5:1 for text, 3:1 for large text (24 px, or 18.66 px bold) and for lines and marks that carry meaning (WCAG 2.2, 1.4.3 and 1.4.11).
- Never let colour alone carry meaning: add a label, a sign or a position. Avoid red against green.
- Put text on flat colour. On a photo, place it over a solid or strongly darkened area and measure the contrast there.

## Typography

- At most two font families: one for titles, one for everything else.
- Use fonts that the reader has. Georgia, Calibri, Cambria and Arial ship with desktop Office. Aptos and other cloud fonts need a recent Office that is online, or a download; a brand font needs embedding or a PDF.
- Build hierarchy with size, weight and space. Neighbouring levels differ by a factor of at least 1.2.
- Keep lines of running text at 45 to 80 characters and line spacing at about 1.2 to 1.4.
- Left-align text. Centre only a short title on its own page. Never justify without hyphenation.
- Right-align numbers in columns, with the same number of decimals. Georgia has old-style digits that jump up and down, so set figures in the body font.
- Sentence case for titles and labels. No all-capital sentences, no underlines except links.

## Layout

- Use one grid and one margin for the whole file. Every edge lines up with another edge.
- Space inside a group is clearly smaller than space between groups: about half.
- Leave a quarter or more of the page empty. If content does not fit, cut it or add a page. Do not shrink the type.
- Give each page one focal point, larger or stronger than the rest.
- Repeat structures exactly. Three columns have the same width, the same gaps and the same text sizes.

## Signs of a machine-made design

Remove these; readers recognise them and trust the content less.

- An accent bar under or beside every title, and coloured stripes on the edge of every box.
- Rows of rounded cards with an icon in a circle, used for content that is not a set of equal items.
- Purple-to-blue gradients, glows, drop shadows, glass effects and decorative blobs without a role.
- Emojis as icons, and stock icons that repeat the word beside them.
- Three points on every slide because three looks tidy, and filler words such as "seamless" or "unlock".
- The same layout on every page, or a new layout on every page.

## Looking at the result

`render_preview.sh` writes one PNG per page and `contact-sheet.png`. Open the contact sheet for rhythm and consistency, then each page at full size. Check for clipped or wrapped titles, text that touches an edge, uneven gaps, orphan words, wrong fonts and empty areas that look like a mistake. LibreOffice replaces fonts that are not installed, so compare the fonts too, and say so if you could not check in the real application.

## Images, icons and brands

- Use only pictures that the person supplied, that you made, or that have a licence you can name. Record the source.
- Never stretch a picture. Crop or scale it with fixed proportions.
- Do not imitate another organisation's look, logo or documents, and do not invent quotes, logos or figures to fill a layout. Mark sample data as sample data.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "It needs more colour to look designed." | It needs hierarchy. Remove colour until only the main point has it. |
| "The text fits at 9 pt." | Nobody reads it. Cut words or split the page. |
| "I cannot see the file, but the code is right." | Overflow and font changes show only in a render. Render it and look. |
| "The brand colour fails contrast, but it is the brand." | Use it for large areas and marks, and a darker step of it for text. |
| "I will add icons to fill the space." | Empty space is not a fault. Unrelated pictures are. |

## Verification checklist

- [ ] The person's own template or brand was used if there is one; otherwise one theme, applied everywhere.
- [ ] `check_theme.py` passes for the theme, including any custom one.
- [ ] Each page has one focal point, and the accent marks only that.
- [ ] At most two font families, all available to the reader.
- [ ] Every page was rendered and looked at at full size; nothing is clipped, overlapping or misaligned.
- [ ] The result still works in greyscale and at the size and place where it will be read.
- [ ] Pictures have a source or licence, proportions and alt text; sample data is marked.
