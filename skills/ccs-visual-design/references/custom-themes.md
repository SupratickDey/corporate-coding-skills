# Custom themes

## Contents

1. Tokens
2. From a brand guide to a theme
3. Adjusting a colour that fails
4. Posters and one-page designs

## 1. Tokens

A theme is one object in a JSON file. All colours are `#RRGGBB`.

| Token | Role |
| --- | --- |
| `use` | One line on where the theme fits |
| `heading_font`, `body_font` | Font families; figures use the body font |
| `bg`, `surface` | Page, and quiet panels on the page |
| `text`, `muted` | Main text; secondary text, sources, context marks |
| `line` | Hairlines and gridlines; decoration, so no contrast minimum |
| `primary`, `on_primary`, `on_primary_muted` | Cover and section colour, and the text on it |
| `accent` | The one emphasis colour for marks. Keep it equal to `chart[0]` |
| `accent_text` | The accent for text; darker than `accent` if the accent misses 4.5:1 |
| `chart` | Five series colours in fixed order |

In a deck these become the PowerPoint theme colours: `text`, `bg`, `primary` and `surface` fill the text and background slots, `chart` fills accents 1 to 5, and `muted` is accent 6.

## 2. From a brand guide to a theme

1. Copy a theme from `assets/themes.json` into the project, for example `brand-theme.json`, and rename its key.
2. Take the brand's darkest colour as `primary` and its strongest colour as `accent` and `chart[0]`.
3. Set `text` to a near black with a hint of the brand hue, and `muted` to a mid grey with the same hint.
4. Choose the other chart colours at clearly different lightness, not only different hue.
5. Use the brand font only if every reader has it. If not, take the closest font that ships with Office.
6. Check, then pass the file to the kits:

```bash
python3 scripts/check_theme.py brand-theme.json
```

```python
deck = Deck("brand", themes_path="brand-theme.json")
```

A dark `bg` works for decks only. The document and spreadsheet kits refuse it.

## 3. Adjusting a colour that fails

| Message | Fix |
| --- | --- |
| `accent_text on bg` under 4.5:1 | Darken `accent_text` only; keep `accent` for marks |
| `chart N on bg` under 3:1 | Darken it on a light page, lighten it on a dark one |
| `chart A and B, deutan` too close | Move one of them in lightness; a new hue rarely helps |
| `chart A and B, normal` too close | Pick another hue for the one that is used less |

The limits for pairs (0.12 in OKLab for normal vision, 0.06 for simulated colour blindness) are this library's working values, not a published standard. Simulation is an approximation: label series directly as well.

## 4. Posters and one-page designs

- Build it as a single HTML page with a fixed size (`@page { size: A3; margin: 0 }`) and print it to PDF from a browser, or as one slide with a custom size. Keep the text as text.
- Three levels are enough: one headline readable from three metres (about 1/12 of the height), one supporting line, and the details.
- Put the date, place and action in one block at the bottom left or right, with the largest text in it at least twice the size of the smallest.
- One large shape, picture or number does more than ten small ones.
- For professional printing add 3 mm bleed, keep text 5 mm inside the edge, use pictures at 300 dpi and ask the printer about CMYK.
