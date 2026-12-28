#!/usr/bin/env python3
"""Measure whether a theme's colours are readable and its chart colours can be told apart.

Checks each theme in a themes.json file:
  every token is present, colours are #RRGGBB, there are five chart colours, and accent equals the first of them
  text, muted and accent_text reach 4.5:1 on bg and on surface (WCAG 2.2 SC 1.4.3)
  on_primary reaches 4.5:1 on primary, and on_primary_muted reaches 4.5:1 on primary
  each chart colour reaches 3:1 on bg (WCAG 2.2 SC 1.4.11)
  each pair of chart colours keeps a minimum distance in OKLab for normal vision and for simulated
  protanopia and deuteranopia (Machado et al. 2009, severity 1.0)

Usage: check_theme.py [THEMES_JSON] [--theme NAME]
Exit codes: 0 all pass, 1 a colour fails, 2 unreadable input.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from itertools import combinations
from pathlib import Path

DEFAULT = Path(__file__).resolve().parent.parent / "assets" / "themes.json"
MIN_TEXT, MIN_GRAPHIC = 4.5, 3.0
MIN_DISTANCE = {"normal": 0.12, "protan": 0.06, "deutan": 0.06}
SIMULATION = {
    "protan": ((0.152286, 1.052583, -0.204868), (0.114503, 0.786281, 0.099216), (-0.003882, -0.048116, 1.051998)),
    "deutan": ((0.367322, 0.860646, -0.227968), (0.280085, 0.672501, 0.047413), (-0.011820, 0.042940, 0.968881)),
}
COLOURS = ("bg", "surface", "text", "muted", "line", "primary", "on_primary", "on_primary_muted", "accent", "accent_text")
TEXT_PAIRS = [
    ("text", "bg"), ("text", "surface"), ("muted", "bg"), ("muted", "surface"),
    ("accent_text", "bg"), ("accent_text", "surface"), ("on_primary", "primary"), ("on_primary_muted", "primary"),
]


def linear(colour: str) -> tuple[float, ...]:
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", colour):
        raise ValueError(f"{colour!r} is not a #RRGGBB colour")
    channels = (int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5))
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)


def contrast(first: str, second: str) -> float:
    light, dark = sorted((0.2126 * r + 0.7152 * g + 0.0722 * b for r, g, b in map(linear, (first, second))), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def oklab(rgb: tuple[float, ...]) -> tuple[float, ...]:
    r, g, b = (min(1.0, max(0.0, c)) for c in rgb)
    long = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    medium = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    short = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (
        0.2104542553 * long + 0.7936177850 * medium - 0.0040720468 * short,
        1.9779984951 * long - 2.4285922050 * medium + 0.4505937099 * short,
        0.0259040371 * long + 0.7827717662 * medium - 0.8086757660 * short,
    )


def distance(first: str, second: str, vision: str) -> float:
    points = []
    for colour in (first, second):
        rgb = linear(colour)
        if vision != "normal":
            rgb = tuple(sum(m * c for m, c in zip(row, rgb)) for row in SIMULATION[vision])
        points.append(oklab(rgb))
    return sum((a - b) ** 2 for a, b in zip(*points)) ** 0.5


def check(theme: dict) -> list[str]:
    failures = [f"missing token {name!r}" for name in (*COLOURS, "chart", "heading_font", "body_font") if not theme.get(name)]
    if failures:
        return failures
    for colour in [*(theme[name] for name in COLOURS), *theme["chart"]]:
        linear(colour)  # raises on a malformed colour
    if len(theme["chart"]) != 5:
        failures.append(f"{len(theme['chart'])} chart colours, needs 5")
    elif theme["accent"].lower() != theme["chart"][0].lower():
        failures.append("accent differs from the first chart colour")
    for front, back in TEXT_PAIRS:
        ratio = contrast(theme[front], theme[back])
        if ratio < MIN_TEXT:
            failures.append(f"{front} on {back}: {ratio:.2f}:1, needs {MIN_TEXT}:1")
    for index, colour in enumerate(theme["chart"], start=1):
        ratio = contrast(colour, theme["bg"])
        if ratio < MIN_GRAPHIC:
            failures.append(f"chart {index} {colour} on bg: {ratio:.2f}:1, needs {MIN_GRAPHIC}:1")
    for (i, first), (j, second) in combinations(enumerate(theme["chart"], start=1), 2):
        for vision, minimum in MIN_DISTANCE.items():
            gap = distance(first, second, vision)
            if gap < minimum:
                failures.append(f"chart {i} and {j} ({first}, {second}), {vision}: distance {gap:.3f}, needs {minimum}")
    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("themes", nargs="?", default=DEFAULT, type=Path)
    parser.add_argument("--theme", help="check only this theme")
    args = parser.parse_args()
    try:
        themes = json.loads(args.themes.read_text(encoding="utf-8"))
        chosen = {args.theme: themes[args.theme]} if args.theme else themes
        results = {name: check(theme) for name, theme in chosen.items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    if not results:
        print("error: no themes found", file=sys.stderr)
        return 2
    for name, failures in results.items():
        print(f"{name}: {'pass' if not failures else 'FAIL'}")
        for failure in failures:
            print(f"  {failure}")
    return 1 if any(results.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
