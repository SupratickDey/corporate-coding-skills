#!/usr/bin/env python3
"""Compute statistics about the skill library and render README visuals.

Outputs:
  docs/stats.json               machine-readable statistics
  docs/dashboard.html           self-contained dashboard (stat tiles, charts, catalog)
  docs/assets/overview.png      screenshot of the dashboard section   (requires playwright)
  docs/assets/catalog.png       screenshot of the skill catalog       (requires playwright)

Usage:
  python3 scripts/build_stats.py            # stats + html + screenshots if playwright is available
  python3 scripts/build_stats.py --no-png   # stats + html only
"""

from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"
DOCS = ROOT / "docs"
ASSETS = DOCS / "assets"

CATEGORIES: dict[str, list[str]] = {
    "Engineering workflow": [
        "ccs-engineering-standards", "ccs-plan-and-implement", "ccs-test-driven-development",
        "ccs-systematic-debugging", "ccs-code-review", "ccs-pr-review", "ccs-review-feedback", "ccs-refactoring", "ccs-documentation",
        "ccs-git-workflow", "ccs-code-comments-and-style", "ccs-ai-assisted-development",
        "ccs-context-memory-management", "ccs-critical-analysis", "ccs-subagent-driven-development", "ccs-token-efficiency",
    ],
    "Security, quality and compliance": [
        "ccs-secure-coding", "ccs-security-testing", "ccs-it-standards-compliance", "ccs-quality-assurance",
        "ccs-edge-cases",
    ],
    "Architecture and design": [
        "ccs-system-design", "ccs-microservices-design", "ccs-api-design", "ccs-database-design",
        "ccs-messaging-queues", "ccs-naming-conventions", "ccs-project-structure",
        "ccs-metadata-management", "ccs-cloud-architecture",
    ],
    "Delivery and operations": [
        "ccs-observability", "ccs-logging", "ccs-monitoring-alerting", "ccs-performance", "ccs-profiling",
        "ccs-ci-cd", "ccs-containers-kubernetes", "ccs-concurrency-parallelism",
    ],
    "Data and AI": [
        "ccs-data-engineering", "ccs-data-modeling", "ccs-genai-engineering", "ccs-sql", "ccs-bigquery-dataform",
        "ccs-snowflake", "ccs-clickhouse", "ccs-dbt",
    ],
    "Documents and visual communication": [
        "ccs-visual-design", "ccs-presentations", "ccs-office-documents", "ccs-spreadsheets", "ccs-data-visualization",
    ],
    "Languages and frameworks": [
        "ccs-python", "ccs-javascript-typescript", "ccs-react", "ccs-html-css", "ccs-java", "ccs-kotlin",
        "ccs-csharp", "ccs-go", "ccs-rust", "ccs-c", "ccs-cpp", "ccs-php", "ccs-ruby", "ccs-swift",
        "ccs-dart-flutter", "ccs-scala", "ccs-elixir", "ccs-r", "ccs-rattle", "ccs-antt", "ccs-blood",
    ],
    "Scripting and infrastructure as code": ["ccs-bash", "ccs-powershell", "ccs-terraform"],
}

LANGUAGE_STACK = set(CATEGORIES["Languages and frameworks"]) | set(CATEGORIES["Scripting and infrastructure as code"]) | {
    "ccs-sql", "ccs-bigquery-dataform", "ccs-snowflake", "ccs-clickhouse", "ccs-dbt",
}

FENCE = re.compile(r"^```", re.MULTILINE)
CHECKBOX = re.compile(r"^\s*- \[ \]", re.MULTILINE)


def frontmatter(text: str) -> dict:
    end = text.find("\n---", 4)
    return yaml.safe_load(text[4:end]) or {}


def rationalization_rows(text: str) -> int:
    match = re.search(r"## Common rationalizations\n(.*?)(\n## |\Z)", text, re.DOTALL)
    if not match:
        return 0
    rows = [ln for ln in match.group(1).splitlines() if ln.startswith("|")]
    return max(0, len(rows) - 2)  # minus header and separator


def collect() -> dict:
    skills = []
    for skill_dir in sorted(p for p in SKILLS.iterdir() if p.is_dir()):
        skill_md = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
        refs = sorted((skill_dir / "references").glob("*.md")) if (skill_dir / "references").is_dir() else []
        all_text = skill_md + "".join(r.read_text(encoding="utf-8") for r in refs)
        meta = frontmatter(skill_md)
        category = next((c for c, names in CATEGORIES.items() if skill_dir.name in names), "Uncategorized")
        skills.append({
            "name": skill_dir.name,
            "category": category,
            "description": meta.get("description", ""),
            "words": len(all_text.split()),
            "skill_md_lines": skill_md.count("\n") + 1,
            "body_tokens_est": len(skill_md.split("\n---", 1)[-1]) // 4,
            "reference_files": len(refs),
            "code_examples": len(FENCE.findall(all_text)) // 2,
            "checklist_items": len(CHECKBOX.findall(all_text)),
            "rationalizations": rationalization_rows(skill_md),
            "has_checklist": bool(CHECKBOX.search(skill_md)),
        })
    totals = {
        "skills": len(skills),
        "language_and_stack_skills": sum(1 for s in skills if s["name"] in LANGUAGE_STACK),
        "engineering_standard_skills": sum(1 for s in skills if s["name"] not in LANGUAGE_STACK),
        "words": sum(s["words"] for s in skills),
        "code_examples": sum(s["code_examples"] for s in skills),
        "checklist_items": sum(s["checklist_items"] for s in skills),
        "rationalizations": sum(s["rationalizations"] for s in skills),
        "reference_files": sum(s["reference_files"] for s in skills),
        "skills_with_checklist_pct": round(100 * sum(s["has_checklist"] for s in skills) / len(skills)),
        "agents_supported": 3,
        # Estimated at 4 characters per token. The listing and the baseline load on every turn.
        "listing_tokens_est": sum(len(s["description"]) for s in skills) // 4,
        "baseline_tokens_est": len((ROOT / "context" / "STANDARDS.md").read_text(encoding="utf-8")) // 4,
        "avg_body_tokens_est": sum(s["body_tokens_est"] for s in skills) // len(skills),
        "max_body_tokens_est": max(s["body_tokens_est"] for s in skills),
    }
    by_category = [
        {"category": c, "skills": sum(1 for s in skills if s["category"] == c),
         "words": sum(s["words"] for s in skills if s["category"] == c)}
        for c in CATEGORIES
    ]
    return {"totals": totals, "by_category": by_category, "skills": skills}


def plural(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def update_readme(stats: dict) -> None:
    """Rewrite the block between the stats markers in README.md so numbers never drift."""
    readme = ROOT / "README.md"
    if not readme.is_file():
        return
    t = stats["totals"]
    block = (
        "<!-- stats:start -->\n"
        "| Skills | Language and stack skills | Engineering standard skills | Words of guidance | Code examples | Checklist items | Excuses with rebuttals |\n"
        "| ---: | ---: | ---: | ---: | ---: | ---: | ---: |\n"
        f"| {t['skills']} | {t['language_and_stack_skills']} | {t['engineering_standard_skills']} | {t['words']:,} | "
        f"{t['code_examples']} | {t['checklist_items']} | {t['rationalizations']} |\n"
        "\n"
        "| Context cost (estimated tokens) | Every turn: skill listing | Every turn: AGENTS.md baseline | Per invoked skill: average | Per invoked skill: largest |\n"
        "| --- | ---: | ---: | ---: | ---: |\n"
        f"| Measured by `scripts/build_stats.py` | {t['listing_tokens_est']:,} | {t['baseline_tokens_est']:,} | "
        f"{t['avg_body_tokens_est']:,} | {t['max_body_tokens_est']:,} |\n"
        "<!-- stats:end -->"
    )
    text = readme.read_text(encoding="utf-8")
    start, end = text.find("<!-- stats:start -->"), text.find("<!-- stats:end -->")
    if start == -1 or end == -1:
        return
    readme.write_text(text[:start] + block + text[end + len("<!-- stats:end -->"):], encoding="utf-8")


def hbar_svg(rows: list[tuple[str, float]], width: int = 560, unit: str = "", bar_h: int = 22, gap: int = 10) -> str:
    """Horizontal bar chart, single hue, direct value labels, thin marks with 4px rounded ends."""
    label_w, value_w = 250, 70
    plot_w = width - label_w - value_w
    max_v = max(v for _, v in rows) or 1
    height = len(rows) * (bar_h + gap) + gap
    parts = [f'<svg viewBox="0 0 {width} {height}" width="100%" role="img" xmlns="http://www.w3.org/2000/svg">']
    for i, (label, value) in enumerate(rows):
        y = gap + i * (bar_h + gap)
        w = max(4, plot_w * value / max_v)
        parts.append(f'<text x="{label_w - 10}" y="{y + bar_h * 0.7:.1f}" text-anchor="end" class="axis-label">{html.escape(label)}</text>')
        parts.append(f'<rect x="{label_w}" y="{y}" width="{w:.1f}" height="{bar_h}" rx="4" class="bar"><title>{html.escape(label)}: {value:,.0f}{unit}</title></rect>')
        parts.append(f'<text x="{label_w + w + 8:.1f}" y="{y + bar_h * 0.7:.1f}" class="value-label">{value:,.0f}{unit}</text>')
    parts.append("</svg>")
    return "".join(parts)


def render_html(stats: dict) -> str:
    t = stats["totals"]
    tiles = [
        (str(t["skills"]), "skills"),
        (str(t["language_and_stack_skills"]), "language and stack skills"),
        (str(t["engineering_standard_skills"]), "engineering standard skills"),
        (f'{t["words"] / 1000:.0f}k', "words of guidance"),
        (str(t["code_examples"]), "code examples"),
        (str(t["checklist_items"]), "review checklist items"),
        (str(t["rationalizations"]), "excuses with rebuttals"),
        (str(t["agents_supported"]), "agents supported (Claude Code, Codex, Gemini CLI)"),
        (f'{t["listing_tokens_est"]:,}', "tokens per turn: skill listing (est.)"),
        (f'{t["baseline_tokens_est"]:,}', "tokens per turn: AGENTS.md baseline (est.)"),
        (f'{t["avg_body_tokens_est"]:,}', "tokens per invoked skill, average (est.)"),
        (f'{t["max_body_tokens_est"]:,}', "tokens per invoked skill, largest (est.)"),
    ]
    tiles_html = "".join(f'<div class="tile"><div class="num">{n}</div><div class="cap">{html.escape(c)}</div></div>' for n, c in tiles)
    cat_chart = hbar_svg([(c["category"], c["skills"]) for c in stats["by_category"]])
    top = sorted(stats["skills"], key=lambda s: s["words"], reverse=True)[:12]
    depth_chart = hbar_svg([(s["name"], s["words"]) for s in top])

    catalog = []
    for category in CATEGORIES:
        items = [s for s in stats["skills"] if s["category"] == category]
        cards = "".join(
            f'<div class="card"><div class="card-name">{html.escape(s["name"])}</div>'
            f'<div class="card-meta">{s["words"]:,} words, {plural(s["code_examples"], "example")}, {plural(s["checklist_items"], "check")}</div></div>'
            for s in items
        )
        catalog.append(f'<h3>{html.escape(category)} <span class="count">{len(items)}</span></h3><div class="cards">{cards}</div>')

    rows = "".join(
        f'<tr><td>{html.escape(s["name"])}</td><td>{html.escape(s["category"])}</td><td>{s["words"]:,}</td>'
        f'<td>{s["code_examples"]}</td><td>{s["checklist_items"]}</td><td>{s["rationalizations"]}</td></tr>'
        for s in stats["skills"]
    )

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Corporate Coding Skills - Library statistics</title>
<style>
.viz-root {{ color-scheme: light; --surface-0:#f5f5f4; --surface-1:#ffffff; --border:#e2e2e0; --text-primary:#191919; --text-secondary:#666666; --series-1:#257de0; }}
body {{ margin:0; background:var(--surface-0); font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color:var(--text-primary); }}
.wrap {{ max-width: 1200px; margin: 0 auto; padding: 32px; }}
section {{ background:var(--surface-1); border:1px solid var(--border); border-radius:12px; padding:28px; margin-bottom:24px; }}
h1 {{ font-size:26px; margin:0 0 4px; }} h2 {{ font-size:18px; margin:0 0 12px; }}
h3 {{ font-size:15px; margin:22px 0 10px; }} .count {{ color:var(--text-secondary); font-weight:500; }}
.sub {{ color:var(--text-secondary); margin:0 0 22px; font-size:14px; }}
.tiles {{ display:grid; grid-template-columns: repeat(4, 1fr); gap:14px; margin-bottom:26px; }}
.tile {{ border:1px solid var(--border); border-radius:10px; padding:16px 18px; }}
.num {{ font-size:34px; font-weight:700; letter-spacing:-0.5px; }} .cap {{ color:var(--text-secondary); font-size:13px; margin-top:2px; }}
.charts {{ display:grid; grid-template-columns: 1fr 1fr; gap:26px; }}
.bar {{ fill:var(--series-1); }} .axis-label {{ font-size:13px; fill:var(--text-primary); }} .value-label {{ font-size:12px; fill:var(--text-secondary); }}
.note {{ color:var(--text-secondary); font-size:12px; margin-top:6px; }}
.cards {{ display:grid; grid-template-columns: repeat(4, 1fr); gap:10px; }}
.card {{ border:1px solid var(--border); border-left:4px solid var(--series-1); border-radius:8px; padding:10px 12px; }}
.card-name {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size:13px; font-weight:600; }}
.card-meta {{ color:var(--text-secondary); font-size:11.5px; margin-top:3px; }}
table {{ border-collapse: collapse; width:100%; font-size:13px; }} th, td {{ text-align:left; padding:6px 8px; border-bottom:1px solid var(--border); }}
th {{ color:var(--text-secondary); font-weight:600; }}
</style></head>
<body class="viz-root"><div class="wrap">
<section id="overview">
  <h1>Corporate Coding Skills</h1>
  <p class="sub">Library statistics, computed from the skill files by scripts/build_stats.py</p>
  <div class="tiles">{tiles_html}</div>
  <div class="charts">
    <div><h2>Skills by category</h2>{cat_chart}</div>
    <div><h2>Most detailed skills</h2>{depth_chart}<div class="note">Word count per skill, SKILL.md plus reference files.</div></div>
  </div>
</section>
<section id="catalog">
  <h2>Skill catalog</h2>
  <p class="sub">{t["skills"]} skills in {len(CATEGORIES)} categories. {t["skills_with_checklist_pct"]}% include a verification checklist.</p>
  {''.join(catalog)}
</section>
<section id="table">
  <h2>Data table</h2>
  <table><thead><tr><th>Skill</th><th>Category</th><th>Words</th><th>Code examples</th><th>Checklist items</th><th>Rationalizations</th></tr></thead><tbody>{rows}</tbody></table>
</section>
</div></body></html>
"""


def screenshot(html_path: Path) -> None:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("playwright not installed; skipping PNG screenshots")
        return
    ASSETS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1264, "height": 900}, device_scale_factor=2)
        page.goto(html_path.as_uri())
        page.locator("#overview").screenshot(path=str(ASSETS / "overview.png"))
        page.locator("#catalog").screenshot(path=str(ASSETS / "catalog.png"))
        browser.close()
    print(f"wrote {ASSETS / 'overview.png'} and {ASSETS / 'catalog.png'}")


def main() -> int:
    stats = collect()
    uncategorized = [s["name"] for s in stats["skills"] if s["category"] == "Uncategorized"]
    if uncategorized:
        print(f"error: uncategorized skills: {uncategorized}")
        return 1
    DOCS.mkdir(exist_ok=True)
    (DOCS / "stats.json").write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    html_path = DOCS / "dashboard.html"
    html_path.write_text(render_html(stats), encoding="utf-8")
    update_readme(stats)
    print(json.dumps(stats["totals"], indent=2))
    if "--no-png" not in sys.argv:
        screenshot(html_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
