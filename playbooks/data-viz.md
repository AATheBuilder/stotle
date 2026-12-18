# Data Analysis, Charts, Dashboards & Diagrams Playbook

Use this playbook when analyzing datasets, building charts or KPI dashboards, drawing architecture/flow diagrams, or turning data into a report. (Office files: document-studio. SaaS metrics formulas: growth-attribution.)

## 1. Analyse Before You Draw (numbers must be real)
1. **Profile the data first:** `python analyze_data.py <file.csv|xlsx>` (in the studio folder: shape, columns, types, nulls, totals), or a short pandas script with run_command. Never estimate numbers you can compute.
2. **Clean deliberately:** parse dates, fix types, handle nulls and duplicates; say what you dropped or changed and how many rows it affected.
3. **Answer the question, not the dataset:** find the 2-4 findings that matter (trend, biggest driver, outlier, comparison). Compute exact figures (sums, growth %, shares, medians) in Python and quote them.
4. **Sanity-check:** totals add up, percentages within 0-100, no unit mix-ups, time periods comparable.

## 2. Choose the Right Chart
- Change over time → line (area only for one cumulative series). Ranking/comparison → horizontal bar, sorted. Part of a whole → stacked bar (doughnut only for 2-4 parts). Distribution → histogram or box. Relationship → scatter (+ trend line). One headline number → KPI card with delta and sparkline. Flows and architecture → Mermaid.
- One message per chart. Never pie charts with many slices, 3D charts, or dual axes unless unavoidable.

## 3. Publication-Grade Craft
- **Insight headline** as the title ("Online sales doubled after the March redesign"), a subtitle with metric, units and period, and a source/footnote line.
- Direct labels on lines and bars instead of legends where possible; gridlines faint (opacity ~0.14); axis starts at zero for bars; tabular numbers (`font-variant-numeric: tabular-nums`) and thousand separators; at most one highlight colour, the rest muted greys.
- Accessible: AA contrast, colour plus label (never colour alone), readable at phone width.

## 4. Tools
- **Interactive charts / dashboards in chat:** ONE ```html code block with `<link rel="stylesheet" href="fonts/fonts.css">` and `<script src="libs/chart.min.js"></script>` (Chart.js v4). Embed the computed data as JSON in the page. Dashboards: KPI strip on top, 2-4 charts in a responsive grid, a working filter or period toggle (7D / 30D / 1Y) that updates every chart.
- **Diagrams:** `<script src="libs/mermaid.min.js"></script>` with `mermaid.initialize({startOnLoad:true, theme:'neutral'})` (flowchart, sequence, ER, state, gantt), in an ```html block.
- **Static images for documents/slides:** matplotlib at 220 DPI (clean style, no chart junk), or render an HTML chart: `python render.py chart.html chart.png 1200 750` in the studio folder, then show `![Chart](/gen/chart.png)`.
- **PDF report:** build HTML and export with `python export_pdf.py report.html report.pdf A4` (see document-studio).

## 5. Deliverable
Lead with the 2-4 findings in plain words (with the exact numbers), then the chart or dashboard, then caveats (data gaps, assumptions) and one suggested next analysis.

## Learned Rules (From Past Work)
- OPTICAL DESIGN INTELLIGENCE LAYER v1 — apply on every render: (1) Optical alignment: align by eye not bounding box; round shapes (O,C) and points (A,V) overhang the grid; optical kerning on hero digits and headlines. (2) Negative space: breathing room around the hero is deliberate; fix accidental gaps and cramped clusters. (3) Visual balance: weight = size × darkness × density; a small dark block outweighs a large light one; asymmetry + counterweight beats centered-everything. (4) Typography: one modular scale, no orphaned near-identical sizes; headline ≈ 4–6× subhead, eyebrow ≈ ⅓ body. (5) Safe margins: 64–84px padding honored optically (sidebearings); in motion, margins hold through the whole animation. (6) Proportion: photo-to-text and type ratios read as intentional, not default. (7) Depth realism: one consistent light source everywhere; shadow blur scales with object size; parallax layers don't fight each other. (8) Effect discipline: every gradient, glow, shadow, grain must earn its place by adding hierarchy; cut decorative noise. CORE RULE: Technical QA ≠ design quality — 0 warnings + AA contrast is only the floor. After QA runs a Senior Creative Director critique: one memorable idea? hierarchy obvious at arm's length? would a world-class agency sign this? Challenge own decisions, don't validate them; weak answer → re-render, don't ship "good enough". PIPELINE: render → tech QA → optical pass → CD critique → at most ONE refinement render, then ship and tell the user honestly what is still weak.
