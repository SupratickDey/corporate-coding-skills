# Contributing

Thank you for improving Corporate Coding Skills.

## Workflow

1. Create a branch: `feat/<short-description>` or `fix/<short-description>`.
2. Make your change following the rules in [AGENTS.md](AGENTS.md).
3. Run the gates:
   ```bash
   pip install pyyaml playwright && python3 -m playwright install chromium   # first time only
   python3 scripts/validate_skills.py
   python3 scripts/build_stats.py
   ```
4. Commit with Conventional Commits, for example `feat(skills): add ccs-haskell` or `fix(ccs-go): correct errgroup example`.
5. Open a pull request using the template. Describe what changed and why, and how you verified it.

## Adding a skill

- Copy an existing skill of the same kind (workflow or language) as a template.
- Directory and frontmatter `name` must match, with the `ccs-` prefix.
- Write the `description` as: what the skill covers, then "Use when ..." with concrete triggers.
- Include When to use, rules or workflow, examples, a Common rationalizations table and a Verification checklist.
- Register the skill in `context/STANDARDS.md`, `skills/ccs-engineering-standards/SKILL.md`, `scripts/build_stats.py` and `README.md`.

## Review criteria

- Rules are correct for current versions of the tools they mention, and specific enough to check.
- Examples compile or run as written (or are clearly marked as fragments).
- No company-specific content, secrets or personal data.
- Style rules: no em dashes, arrow characters or emojis.
