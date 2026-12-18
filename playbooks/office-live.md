# Live Excel & Word Playbook

Use this playbook when the user wants Stotle to **work inside the Excel workbook or Word document they have open** (or a file they name): fill in or fix a sheet, add formulas, tidy a table, summarise a document, replace wording, add a section. (Creating a brand-new file from scratch: document-studio.)

## 1. Look first
- `office_read` `list` shows what is open in Excel and Word.
- Excel: `office_read` the sheet (whole used range, or a range like `A1:H40`). Ask for formulas when you need to see how numbers are calculated.
- Word: `office_read` the document text before changing it. Long documents: read, then work section by section.
- Say back in one line what you found ("Sheet 'Q3' has 214 rows of orders, columns A to H, totals in row 216").

## 2. Change carefully
- `office_edit` changes the live file, and the user sees it happen. Each edit asks the user first unless they chose "Always allow".
- Excel:
  - Write formulas, not typed results, so the sheet stays live: `=SUM(D2:D215)`, `=IFERROR(VLOOKUP(...),"")`, `=XLOOKUP(...)`.
  - Write a block in one go (a range plus rows of values), not cell by cell.
  - New analysis goes on a new sheet (`add_sheet`), so the user's data is never overwritten.
  - Never delete rows or columns of the user's data without asking.
- Word:
  - `replace` for wording changes (exact text). Check that it reports the text was found.
  - `append` for new sections at the end.
  - Keep the user's voice and formatting; fix, don't rewrite, unless asked.
- Save only when the user asks, or at the end if they asked you to finish the job (`save`).

## 3. Check and report
- Read back the changed range or paragraph to confirm it worked (formulas show results, no #REF!, #N/A or #VALUE!).
- Reply: what changed, where (sheet and range, or section), and anything you noticed but did not change (e.g. "row 88 has a negative quantity").
- If Excel or Word is not installed or the file is locked, say so and offer to make a new file instead (document-studio).
