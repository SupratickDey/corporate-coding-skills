# AGENTS.md - working on the Corporate Coding Skills repository

This repository is a library of Agent Skills. You are editing documentation that other agents will follow, so precision matters more than volume.

## Layout

- `skills/ccs-<name>/SKILL.md`: one skill per directory; optional `references/*.md` for deep material.
- `context/STANDARDS.md`: the always-on baseline shipped to projects as `AGENTS.md` and used as the Gemini extension context.
- `.claude-plugin/`, `gemini-extension.json`: distribution manifests. Keep their versions identical.
- `scripts/validate_skills.py`, `scripts/build_stats.py`: quality gate and statistics.

## Rules for skill content

- Frontmatter has exactly `name` (equal to the directory name, kebab-case, `ccs-` prefix) and `description`: one short sentence of trigger keywords plus `Use when ...`, at most 250 characters, no angle brackets, and no `: ` (use ` - `).
- Token budgets (enforced by the validator): all descriptions together at most 14,000 characters, because the skill listing loads on every turn and agents drop descriptions when it overflows; each SKILL.md body at most 12,000 characters (aim for 11,000); `context/STANDARDS.md` at most 5,000 characters. Put the most important rules first in a SKILL.md, because only its start may survive context compaction.
- Required sections: title and one-paragraph purpose, When to use (or a toolchain baseline table for language skills), workflow or rules, examples, Common rationalizations (table with the exact heading `## Common rationalizations`), and a Verification or Review checklist made of `- [ ]` items.
- `SKILL.md` stays under 500 lines. Move long examples and templates to `references/` and mention the file by its relative path.
- Generic only: no company names, internal hostnames or proprietary tools. Ticket keys use `PROJ-123`.
- Writing style: concise and authoritative; no em dashes, no arrow characters, no emojis (the validator enforces this).
- Every rule should be specific enough to verify. Prefer "set `AUTO_SUSPEND = 60`" over "configure suspension appropriately".
- Cross-reference other skills by name in backticks (`ccs-secure-coding`); the validator checks they exist.

## Before every commit (including checkpoint commits)

Run `python3 scripts/validate_skills.py` and `scripts/check_stats_fresh.sh`. CI fails the push if `docs/stats.json` or the README statistics block is stale, so a checkpoint that skips this breaks the `validate` workflow. Install the hooks once with `pre-commit install --hook-type pre-commit --hook-type commit-msg`.

## Before you finish

1. `python3 scripts/validate_skills.py` passes.
2. `python3 scripts/build_stats.py` regenerates `docs/stats.json`, `docs/dashboard.html`, the README statistics block and the screenshots (screenshots need Playwright with Chromium).
3. If you added a skill, add it to the routing tables in `context/STANDARDS.md` and `skills/ccs-engineering-standards/SKILL.md`, to the category map in `scripts/build_stats.py`, and to the catalog in `README.md`.
4. Update `CHANGELOG.md` and bump the version in all three manifests for releases.
