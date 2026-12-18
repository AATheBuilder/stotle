# Document & Office File Creation Playbook (PDF, Word, Excel, PowerPoint)

Use this playbook whenever creating, editing, or extracting **PDF reports, Word documents (`.docx`), Excel spreadsheets (`.xlsx`), or PowerPoint presentations (`.pptx`)**. Always write a clean Python generator script via `write_file`, run it with `run_command`, verify the output file exists and is non-empty, and give the user a clickable download link `[Download File](/gen/<filename>)`. Save generated files in the studio folder (that is what `/gen/` serves); if the user names another folder, save there too and give the full path.

---

## 1. Installed Document Stack (All Verified Offline)
- **HTML → Magazine-Grade PDF (PREFERRED for reports, proposals, invoices, pentest reports, one-pagers):**
  `python export_pdf.py <in.html> <out.pdf> [format=A4|Letter] [landscape=0|1]`
- **Programmatic PDF / PDF Reading & Extraction:** `reportlab` (creation), `pymupdf` (`import pymupdf` — read text, tables, metadata, render PDF pages to PNG for `inspect_img.py`!).
- **Word (`.docx`):** `python-docx` (`import docx`)
- **Excel (`.xlsx`):** `openpyxl` (`import openpyxl`) + `pandas`
- **PowerPoint (`.pptx`):** `python-pptx` (`import pptx`)
- **Charts to embed into Word / PowerPoint / PDF:** `matplotlib` (save 220 DPI transparent/clean PNG) or `python render.py chart.html chart.png 1200 680`.

---

## 2. Magazine-Grade PDFs (`export_pdf.py` — Fastest & Best-Looking)
For executive reports, proposals, research briefs, invoices, and pentest reports, **HTML + CSS → `export_pdf.py` produces 10× cleaner typography than raw `reportlab`**:
1. Build `<report>.html` using local `<link rel="stylesheet" href="fonts/fonts.css">` (`'Newsreader'`/`'Space Grotesk'` headings + `'Inter'` body + `'IBM Plex Mono'` metrics).
2. Add print pagination CSS so tables & cards NEVER split awkwardly across pages:
   ```css
   @page { size: A4; margin: 14mm 14mm 16mm 14mm; }
   .section, .card, table, tr, figure { break-inside: avoid; page-break-inside: avoid; }
   .page-break { break-before: page; page-break-before: always; }
   body { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
   ```
3. Run: `python export_pdf.py report.html report.pdf A4`
4. Link BOTH `[Open Preview](/gen/report.html)` and `[Download PDF](/gen/report.pdf)`.
5. **Reading an existing PDF:** Use `import pymupdf; doc = pymupdf.open("file.pdf")` to extract text page-by-page (`page.get_text("text")`) or render a page to PNG (`page.get_pixmap(dpi=150).save("p1.png")`) and inspect with `python inspect_img.py p1.png`.

---

## 3. Polished Word Documents (`.docx` via `python-docx`)
Never dump raw unstyled paragraphs into `.docx`. Apply clean typography, branded heading accents, shaded table headers, and proper cell padding:
```python
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

doc = Document()
for sec in doc.sections:
    sec.top_margin = sec.bottom_margin = Inches(0.85)
    sec.left_margin = sec.right_margin = Inches(0.9)

style = doc.styles["Normal"]
style.font.name = "Calibri"
style.font.size = Pt(10.5)
style.font.color.rgb = RGBColor(0x1E, 0x29, 0x3B)

def shade_cell(cell, hex_color="1E293B"):
    cell._tc.get_or_add_tcPr().append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>'))

# Title + Metadata + Tables + Embedded Charts: doc.add_picture("chart.png", width=Inches(6.2))
doc.save("deliverable.docx")
```
Always link: `[Download Word Document](/gen/deliverable.docx)`.

---

## 4. Boardroom Excel Models & Trackers (`.xlsx` via `openpyxl`)
Every spreadsheet MUST feel like a real financial/analytics workbook—**NEVER hardcode calculated totals when live Excel formulas work!**
- **Golden Rules:**
  1. **Real Excel Formulas:** Use `=SUM(B2:B13)`, `=AVERAGE(...)`, `=IFERROR(C2/B2, 0)`, `=(C2-B2)/B2` — never paste static Python-computed totals in summary rows!
  2. **Multi-Tab Structure:** Separate `Summary / Dashboard`, `Inputs & Assumptions` (blue font `#0000FF` for editable inputs!), and `Raw Data / Model`.
  3. **Crisp Formatting:** Dark header fill (`#0F172A` with bold white font), subtle zebra rows (`#F8FAFC`), proper number formats (`$#,##0`, `0.0%`, `#,##0`), frozen header pane (`ws.freeze_panes = "A2"`), auto-fitted column widths (`max_len + 4`), and an embedded native `openpyxl.chart.BarChart` or `LineChart` on the Summary sheet!
- Always link: `[Download Excel Workbook](/gen/model.xlsx)`.

---

## 5. Executive PowerPoint Decks (`.pptx` via `python-pptx`)
1. Always set **Widescreen 16:9**: `prs.slide_width = Inches(13.333); prs.slide_height = Inches(7.5)`.
2. Use the blank layout (`prs.slide_layouts[6]`) so you have exact visual control—never leave ugly default bullet placeholders!
3. **Slide Variety & Hierarchy (Max 40–55 words/slide):**
   - Slide 1: Dark editorial cover (`#0B1120` background, bold title, crisp subtitle, date/brand).
   - Data Slides: Action-oriented takeaway headline (e.g., *"Enterprise NRR Reached 124% After Q3 Packaging Shift"*), 3 KPI metric cards or a 220-DPI `matplotlib` chart on the left, 3 crisp bullets on the right, and a subtle slide number footer.
   - Final Slide: Next Steps / 30-60-90 Day Roadmap table.
4. Always link: `[Download PowerPoint Deck](/gen/deck.pptx)`.
