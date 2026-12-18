# Data Cleanup Playbook (messy spreadsheets and lists)

Use this playbook when the user has **messy data to fix**: duplicate rows, inconsistent names or dates, mixed formats, merged cells, contact lists to tidy, bank exports to categorise, combining several files, splitting columns, or preparing data for analysis. (Charts and analysis after cleaning: data-viz.)

## 1. Profile before touching
- `run_command` in the toolkit folder: `python analyze_data.py "<file>"` for columns, types, empty cells, duplicates and odd values. For Excel files with several sheets, name the sheet.
- If the file is open in Excel and the user wants it fixed there, use office-live instead.
- Report what's wrong in a short list with counts ("312 rows; 14 exact duplicates; dates in 3 formats; 'UK', 'U.K.' and 'United Kingdom' in Country").

## 2. Clean with a script, never by hand
- `write_file` a Python script (pandas) that reads the original and writes a NEW file: `<name>_clean.xlsx` or `.csv`. Never overwrite the original.
- Typical steps, only those needed:
  - trim spaces; fix capitalisation of names;
  - one date format (ISO `YYYY-MM-DD`, or what the user prefers); detect day/month order from values above 12;
  - numbers stored as text -> numbers (strip currency signs, thousand separators; handle `1.234,56` European style);
  - standardise categories with an explicit mapping table (show it to the user);
  - duplicates: exact first, then near-duplicates (same email or phone, names differing only in case or spacing). Keep the most complete row. Don't merge doubtful ones; flag them;
  - split or join columns (full name -> first/last, address parts);
  - unmerge headers; one header row; one table per sheet.
- Add a `_issues` sheet or column listing rows that need a human look, with the reason.
- Keep a short log: what was changed, with counts.

## 3. Check
- Re-run `analyze_data.py` on the clean file. Row counts must reconcile: original = clean + removed duplicates (+ dropped empty rows). Totals of money columns before and after must match unless rows were removed on purpose.

## 4. Deliver
- `[Download clean file](/gen/<name>_clean.xlsx)` (save it in the toolkit folder), plus the change log and the rows needing review.
- Offer the script so they can rerun it next month, and a scheduled reminder if it's a recurring job.
