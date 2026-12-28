# Document patterns

Code and outlines for `scripts/doc_kit.py`. Install with `pip install "python-docx>=1.2"`. `contents()` and `pdf=True` also need LibreOffice, and `contents()` needs `pdfinfo` from poppler-utils. All data here is invented sample data.

## Contents

1. Report with cover and contents
2. One-pager or letter
3. Lists, figures and callouts
4. What the kit does for you
5. Outlines
6. Resumes

## 1. Report with cover and contents

```python
import sys

sys.path.insert(0, "path/to/ccs-office-documents/scripts")
from doc_kit import Document

doc = Document("clinic", title="Hand hygiene review", subtitle="Findings and actions", meta="Ward 4\nMarch 2026", page="A4", lang="en-GB")
doc.contents()
doc.heading("Hand washing rose to 91%")
doc.text("Observed washing rose from 78% to 91% after dispensers moved to the doors.")
doc.heading("Method", 2)
doc.text("Two observers recorded 400 contacts on eight days.")
doc.save("review.docx", pdf=True)
```

## 2. One-pager or letter

```python
page = Document("graphite", title="Move the build to one runner", subtitle="Decision note", meta="Platform team, 3 March 2026", cover=False)
page.heading("Recommendation")
page.text("Move all builds to the shared runner. It saves **EUR 900 a month** and one maintenance day.")
page.save("note.docx")
```

## 3. Lists, figures and callouts

```python
page.bullets(["Export the settings.", "Switch one repository.", "Switch the rest."], numbered=True)
page.figure("cost.png", "Monthly cost by runner.", alt="Bar chart. Own runner 1,400 euro, shared runner 500 euro.", source="Invoices.", width=0.8)
page.callout("**Deadline:** the old runner is switched off on 30 April.")
```

Only `**bold**` is recognised in text. Make the figure with `ccs-data-visualization` and the same theme name, as `Style("graphite", white=True)`, because Word pages are white.

## 4. What the kit does for you

- Sets page size, margins, language and all styles from the theme.
- Repeats table headers, keeps rows whole and keeps titles with their tables.
- Numbers tables and figures in order. The numbers are plain text, so renumber if you insert one later in Word.
- Restarts each numbered list at 1.
- Writes a real contents field for levels 1 and 2 and fills in entries and page numbers from a LibreOffice render. Word may break pages elsewhere: select the contents and press F9 there.
- Refuses skipped heading levels, tables without a title and figures without alt text.

## 5. Outlines

| Document | Sections |
| --- | --- |
| Business case | Recommendation, situation, options with costs and benefits, risks, plan, decision needed |
| Proposal | What you need, what we propose, how we will work, timeline, price and terms, why us |
| Report | Main findings, what they mean, evidence by theme, method and limits, appendix |
| Policy | Purpose, who it applies to, rules, exceptions and who approves them, owner and review date |
| Decision note | Decision needed, recommendation, reasons, alternatives, next step |

## 6. Resumes

- One page for up to about ten years of experience, two at most. One column: many applicant systems read two columns in the wrong order.
- Name and contact in the body, not in the page header, which some systems skip.
- Newest first. Each point starts with a verb and has a result: what changed, by how much, for whom.
- Never invent or round up employers, dates, titles, degrees or numbers. Ask for a missing one.
- No photo, date of birth or skill bars, unless the country or the employer expects them.
