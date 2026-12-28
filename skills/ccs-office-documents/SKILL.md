---
name: ccs-office-documents
description: Word and PDF document standard - docx reports, proposals, business cases, letters, one-pagers, resumes, covers, tables, contents. Use when creating, formatting or reviewing a business document.
---

# Office Document Standard

How to make Word and PDF documents that look typeset, are easy to scan and can still be edited. Colour and type rules are in `ccs-visual-design`. Technical docs in a repository (READMEs, ADRs, runbooks) stay in Markdown and follow `ccs-documentation`. `scripts/doc_kit.py` builds, `scripts/check_document.py` checks, and `references/document-patterns.md` has code and outlines.

## When to use

- Reports, proposals, business cases, policies, letters, one-pagers, resumes and handbooks.
- Formatting a plain document, or restyling one.
- Editing or reviewing a `.docx`, including tracked changes.

If the tool you run in has its own document type or template skill, use that for the file and keep the structure and review rules from here.

## Structure

1. Open with the answer: the recommendation or main finding in the first paragraph, before background.
2. Use headings that say what the section says. A reader who sees only the headings should know the argument.
3. Use heading levels 1 to 3 in order. If you need level 4, the document needs splitting.
4. Give each paragraph one idea, with its first sentence carrying it, and at most about six lines.
5. Use a list for items, a table for comparisons and a figure for a pattern. Everything else is prose.
6. Add a contents page from about eight pages, a cover from about five. A letter or one-pager has neither.
7. Refer to each table and figure in the text by number, before it appears.

## Format

- Put every look into a named style: Normal, Title, Heading 1 to 3, List Bullet, List Number, Caption. No bold text as a heading, no empty paragraphs as spacing, no spaces or tabs for alignment.
- Body at 10.5 to 12 pt with line spacing of 1.2 to 1.4 and space after paragraphs. Margins of 2.5 cm or 1 inch, wide enough to keep lines at 45 to 80 characters.
- A4 or Letter by the reader's country. State which.
- Tables: horizontal hairlines only, numbers right-aligned, header row repeated on each page, rows that do not split. Title above, source below.
- Figures: caption below, alt text always, width equal to the text or a clear fraction of it.
- Keep a heading with the text after it. No heading alone at the bottom of a page.
- Page number on every page after the cover, with the short title. Add version and date on anything that will change.
- At most one shaded callout on a page.

```python
from doc_kit import Document

doc = Document("boardroom", title="A third depot: business case", subtitle="For decision", meta="October 2026")
doc.contents()
doc.heading("Recommendation")
doc.callout("**Approve EUR 1.9 million for a third depot.** It pays back in 23 months.")
doc.text("The north region is the only one that misses its target. Table 1 compares the options.")
doc.table(
    "Parcels delivered on time under each option",
    ["Region", "Today", "Third depot"],
    [["North", "92.1%", "96.8%"], ["All regions", "96.2%", "97.3%"]],
    numeric={1, 2},
    total=True,
    source="Network simulation, September 2026",
)
doc.save("case.docx", pdf=True)
```

## Editing somebody else's document

- Work on a copy and keep its styles, numbering and template. Read it completely before you change anything.
- If the document is under review, or is a contract or policy, make the changes as tracked changes with a named author, one change per edit, with only the words that change marked. `python-docx` cannot write tracked changes by itself; say so if your tools cannot do it, and deliver a list of changes instead of an unmarked file.
- Never accept, reject or delete another person's changes or comments unless asked.
- Keep defined terms, numbers, dates, limits and warnings exactly. Point out an error; do not correct it silently in a legal text.

## PDF

- Make the PDF from the finished source, not by printing pictures of pages, so that text can be selected and searched. LibreOffice and Word both export it.
- Check that fonts are embedded (`pdffonts FILE.pdf`, column `emb`) and that the links and page count are right.
- An accessible PDF needs tags, a title and a language. Export with tagging on and check with a PDF/UA checker when the rules require it. `doc_kit.py` does not promise PDF/UA.
- Send a PDF for reading and signing, and the `.docx` when the reader has to edit it.
- To redact, remove the content and save again. A black box on top still leaves the text in the file.

## Privacy

Before a file leaves the organisation, remove comments, tracked changes, hidden text and author names (File, Info, Inspect Document in Word). Put no personal data in file names or properties.

## Check and look

```bash
python3 scripts/check_document.py case.docx
bash ../ccs-visual-design/scripts/render_preview.sh case.docx
```

Then read it once from the top as the reader: does page one answer the question? Word and LibreOffice break pages differently, so open the file in Word if the page layout matters, and update the contents field (F9) after any edit.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "I made it bold and larger, so it is a heading." | Navigation, contents and screen readers do not see it. Use the style. |
| "The background has to come first." | The reader wants the answer. Background follows for those who need it. |
| "I squeezed the margins to fit two pages." | It looks like more, not less. Cut words. |
| "Borders on all cells make the table clear." | They make a cage. Hairlines and space separate better. |
| "I fixed a small mistake in their contract." | An unmarked change in a legal text breaks trust. Track it or list it. |

## Review checklist

- [ ] The first page gives the answer, and the headings tell the argument.
- [ ] Every look comes from a style; heading levels are in order.
- [ ] Tables have a title, units, a repeated header and a source; figures have captions and alt text.
- [ ] Numbers, names and dates match their sources and each other across the document.
- [ ] `check_document.py` reports no errors, and every page was rendered and looked at.
- [ ] Contents, page numbers and references are up to date.
- [ ] Comments, tracked changes, author names and hidden text are gone, or are meant to be there.
- [ ] The PDF has selectable text and embedded fonts.
