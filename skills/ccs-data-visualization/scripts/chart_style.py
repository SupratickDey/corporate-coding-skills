"""Matplotlib charts that match the document and deck themes.

    from chart_style import Style
    style = Style("boardroom")
    fig, ax = style.figure()
    style.line(ax, months, {"Express": [...], "Standard": [...]}, highlight="Express")
    style.finish(fig, ax, "Express overtook standard in the third quarter", "Thousands of parcels", source="Order system")
    style.save(fig, "volume.png")

Use a native chart in a deck or workbook, so people can edit it. Use this for documents, web pages and chart
types that Office does not have. Needs matplotlib 3.8 or later.
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

THEMES = Path(__file__).resolve().parents[2] / "ccs-visual-design" / "assets" / "themes.json"
CJK_RE = re.compile("([\u3000-\u30ff\u3400-\u9fff\uf900-\ufaff\uff00-\uffef])")
SUBSTITUTES = {"Calibri": "Carlito", "Georgia": "Gelasio", "Cambria": "Caladea", "Arial": "Liberation Sans"}
logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)


class Style:
    def __init__(self, theme: str = "boardroom", themes_path: Path | str | None = None, white: bool = False):
        source = Path(themes_path) if themes_path else THEMES
        if not source.is_file():
            raise FileNotFoundError(f"{source} not found: install ccs-visual-design or pass themes_path")
        themes = json.loads(source.read_text(encoding="utf-8"))
        if theme not in themes:
            raise ValueError(f"unknown theme {theme!r}, choose from {', '.join(themes)}")
        self.t = dict(themes[theme])
        if white:  # Word pages are white, also in a theme with a tinted background
            if int(self.t["bg"][1:3], 16) < 128:
                raise ValueError(f"theme {theme!r} has light text: choose a light theme for a white page")
            self.t["bg"] = "#FFFFFF"
        self.body = [self.t["body_font"], SUBSTITUTES.get(self.t["body_font"], "DejaVu Sans"), "DejaVu Sans"]
        self.head = [self.t["heading_font"], SUBSTITUTES.get(self.t["heading_font"], "DejaVu Sans"), "DejaVu Sans"]

    def figure(self, width: float = 6.5, height: float = 3.6):
        """Size in inches as it will be placed, so that the text sizes stay true."""
        with plt.rc_context({"font.family": self.body}):
            fig, ax = plt.subplots(figsize=(width, height), facecolor=self.t["bg"])
        self._prepare(ax)
        return fig, ax

    def panels(self, count: int, width: float = 6.5, height: float = 2.2):
        """Small multiples: panels side by side with the same y-axis."""
        with plt.rc_context({"font.family": self.body}):
            fig, axes = plt.subplots(1, count, figsize=(width, height), sharey=True, squeeze=False, facecolor=self.t["bg"])
        for ax in axes[0]:
            self._prepare(ax)
            ax.grid(axis="y", color=self.t["line"], linewidth=0.6)
        return fig, list(axes[0])

    def _prepare(self, ax) -> None:
        ax.set_facecolor(self.t["bg"])
        for side in ("top", "right", "left", "bottom"):
            ax.spines[side].set_visible(side == "bottom")
            ax.spines[side].set_color(self.t["line"])
        ax.tick_params(length=0, labelsize=9.5, labelcolor=self.t["muted"], pad=6)
        ax.set_axisbelow(True)

    def _colours(self, names, highlight):
        if len(names) > len(self.t["chart"]):
            raise ValueError("more than 5 series: group the small ones, or use small multiples")
        if highlight is not None and highlight not in names:
            raise ValueError(f"highlight {highlight!r} is not in the data")
        if highlight is None:
            return dict(zip(names, self.t["chart"]))
        return {name: self.t["accent"] if name == highlight else self.t["muted"] for name in names}

    def line(self, ax, x, series: dict[str, list[float]], highlight: str | None = None) -> None:
        """Lines with their names at the right end instead of a legend."""
        colours = self._colours(list(series), highlight)
        ax.grid(axis="y", color=self.t["line"], linewidth=0.6)
        ends = []
        for name, values in series.items():
            context = highlight is not None and name != highlight
            if len(values) != len(x) or all(v is None for v in values):
                raise ValueError(f"series {name!r} needs one value for each x; use None for a gap")
            padded = [None, *values, None]
            alone = [i for i, v in enumerate(values) if v is not None and padded[i] is None and padded[i + 2] is None]
            ax.plot(range(len(x)), values, marker="o", markevery=alone, markersize=5, color=colours[name], linewidth=1.3 if context else 2.4, alpha=0.65 if context else 1, solid_capstyle="round", zorder=2 if context else 3)
            last = max(i for i, v in enumerate(values) if v is not None)  # a series may stop early
            ends.append([values[last], values[last], name, context, last])
        ax.set_xticks(range(len(x)), x)
        ax.set_xlim(-0.2, max(len(x) - 1, 0.5))
        low, high = ax.get_ylim()
        gap = (high - low) * 0.075
        ends.sort()
        for before, after in zip(ends, ends[1:]):  # push labels apart until they no longer touch
            after[1] = max(after[1], before[1] + gap)
        for value, place, name, context, last in ends:
            early = last < len(x) - 1
            ax.annotate(name, (last, value), xytext=(last, value + gap) if early else (1.015, place), textcoords="data" if early else ("axes fraction", "data"),
                        va="center", ha="center" if early else "left", fontsize=10,
                        fontfamily=self.body, fontweight="normal" if context else "bold", color=self.t["muted"] if context else self.t["text"], annotation_clip=False)

    def bars(self, ax, labels, values, highlight: str | None = None, fmt: str = "{:,.0f}", sort: bool = True) -> None:
        """Horizontal bars from zero with the value at each end. Sorted unless the order has a meaning."""
        pairs = sorted(zip(labels, values), key=lambda p: p[1]) if sort else list(zip(labels, values))[::-1]
        if highlight is not None and highlight not in labels:
            raise ValueError(f"highlight {highlight!r} is not in the data")
        for index, (label, value) in enumerate(pairs):
            context = highlight is not None and label != highlight
            ax.barh(index, value, height=0.64, color=self.t["muted"] if context else self.t["accent"], alpha=0.55 if context else 1)
            ax.annotate(fmt.format(value), (value, index), xytext=(5 if value >= 0 else -5, 0), textcoords="offset points", va="center",
                        ha="left" if value >= 0 else "right", fontsize=10, fontfamily=self.body, fontweight="normal" if context else "bold", color=self.t["text"],
                        bbox={"facecolor": self.t["bg"], "edgecolor": "none", "pad": 1.5}, zorder=5)
        ax.set_yticks(range(len(pairs)), [label for label, _ in pairs])
        ax.tick_params(axis="y", labelcolor=self.t["text"], labelsize=10)
        ax.set_xticks([])
        ax.spines["bottom"].set_visible(False)
        ax.spines["left"].set_visible(True)
        if min(values) >= 0:
            ax.set_xlim(0, max(values) * 1.12 or 1)

    def scatter(self, ax, x, y, labels: dict[int, str] | None = None) -> None:
        """Points, with names only for the few that matter: {index: name}."""
        labels = labels or {}
        rest = [i for i in range(len(x)) if i not in labels]
        ax.grid(color=self.t["line"], linewidth=0.6)
        ax.scatter([x[i] for i in rest], [y[i] for i in rest], s=34, color=self.t["muted"], alpha=0.45, linewidths=0)
        for index, name in labels.items():
            ax.scatter([x[index]], [y[index]], s=52, color=self.t["accent"], linewidths=0, zorder=3)
            ax.annotate(name, (x[index], y[index]), xytext=(7, 5), textcoords="offset points", fontsize=10, fontfamily=self.body, fontweight="bold", color=self.t["text"])

    def finish(self, fig, ax, title: str = "", subtitle: str = "", source: str = "") -> None:
        """Title that states the finding, subtitle with measure and unit, source below. Leave the title out in a document that has captions."""
        for panel in fig.axes:
            for tick in panel.get_xticklabels() + panel.get_yticklabels():
                tick.set_fontfamily(self.body)
            for label in (panel.xaxis.label, panel.yaxis.label):
                label.set(fontfamily=self.body, fontsize=10, color=self.t["muted"])
        height = fig.get_figheight()
        title, title_lines = self._wrap(fig, title, 14, self.head)
        subtitle, subtitle_lines = self._wrap(fig, subtitle, 10, self.body)
        source, source_lines = self._wrap(fig, f"Source: {source}" if source else "", 8.5, self.body)
        if title_lines > 2:
            raise ValueError("the title needs more than two lines: shorten it or make the figure wider")
        title_height, subtitle_height = 0.08 + 0.26 * title_lines if title else 0, 0.08 + 0.18 * subtitle_lines if subtitle else 0
        above = title_height + subtitle_height
        fig.tight_layout(rect=(0, (0.1 + 0.15 * source_lines) / height if source else 0, 1, 1 - (above + 0.08) / height))
        if title:
            fig.text(0.012, 1 - 0.06 / height, title, va="top", fontsize=14, fontfamily=self.head, color=self.t["text"])
        if subtitle:
            fig.text(0.012, 1 - ((title_height + 0.03) / height), subtitle, va="top", fontsize=10, fontfamily=self.body, color=self.t["muted"])
        if source:
            fig.text(0.012, 0.05 / height, source, va="bottom", fontsize=8.5, fontfamily=self.body, color=self.t["muted"])

    @staticmethod
    def _wrap(fig, text: str, size: float, family) -> tuple[str, int]:
        """Breaks text at the figure width and returns it with its number of lines."""
        room, lines = fig.get_figwidth() * fig.dpi * 0.975, [""]
        probe = fig.text(0, 0, "", fontsize=size, fontfamily=family)
        units = [(part, number == 0) for word in text.split() for number, part in enumerate(p for p in CJK_RE.split(word) if p)]
        for unit, spaced in units:  # words, and single characters in Chinese and Japanese
            probe.set_text(unit)
            if probe.get_window_extent().width > room:
                raise ValueError(f"{unit[:30]!r} is wider than the figure: shorten it or make the figure wider")
            candidate = f"{lines[-1]} {unit}".strip() if spaced else lines[-1] + unit
            probe.set_text(candidate)
            if lines[-1] and probe.get_window_extent().width > room:
                lines.append(unit)
            else:
                lines[-1] = candidate
        probe.remove()
        return "\n".join(lines), len(lines)

    def save(self, fig, path: str) -> str:
        """PNG at 200 dpi, or SVG or PDF by suffix."""
        fig.savefig(path, dpi=200, facecolor=self.t["bg"])
        plt.close(fig)
        return path
