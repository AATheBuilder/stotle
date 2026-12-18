# Slides & Presentations Playbook

Use this playbook when the user wants **a presentation, pitch deck, slides for a talk or meeting, or a visual one-pager**. Two ways to deliver; pick from what they need:
- **Designed deck (default)** -> Studio, beautiful 16:9 slides as PDF + PNGs. Best for pitching, sharing, presenting from a PDF.
- **Editable PowerPoint** -> when they say PowerPoint / .pptx / "I need to edit it" or a company template -> document-studio (python-pptx).

## 1. Story before slides
- Find: audience, goal (what should they decide or believe afterwards), time slot, and the 3 key messages.
- One idea per slide. The slide title IS the message ("Churn fell 40% after onboarding fix"), not a topic label ("Churn").
- Shapes that work:
  - Pitch: problem -> why now -> solution -> how it works -> traction -> market -> business model -> team -> ask.
  - Update: headline result -> what went well -> what didn't -> numbers -> next steps -> asks.
  - Talk: hook -> 3 points with a story or example each -> takeaway.
- 8-14 slides for a 10-20 minute slot. Words on slides: a headline and up to ~25 words. Details go in speaker notes.
- Only real facts and numbers from the user or checked sources. Never invent traction, market sizes or quotes.

## 2. Designed deck with Studio
Write a carousel spec with `"size":"wide"` (1920x1080) and `"pdf":true`, then `python make.py deck.json` in the toolkit folder. See section 0 of poster-design for the full spec. Slide layouts that suit decks:
- `type` for title, section and closing slides (`cta` + `url` on the last one).
- `stat` for one big number with what it means and the source.
- `list` for 3-5 steps, features or reasons.
- `split` with a photo (make photos with `generate_image`, wide 1344x768, no text in them).
- `quote` for a customer or expert quote.
```json
{"kind":"carousel","size":"wide","pdf":true,"theme":"arctic","brand":{"name":"Acme","mark":"stack"},
 "slides":[{"layout":"type","eyebrow":"Q3 review","title":"We *doubled* active teams"},
           {"layout":"stat","value":"2.1x","title":"active teams vs Q2","source":"Product analytics, 30 Sep"},
           {"layout":"list","title":"What drove it","items":["New onboarding","Slack integration","Annual plans"]}]}
```
It prints `/gen/deck.pdf`, one PNG per slide and a contact sheet. Show the sheet `![Deck](/gen/deck_sheet.png)` and link the PDF.

## 3. Speaker notes
- Under the deck in the chat (or a Word file if long): per slide, 3-5 short lines of what to say, with the transition to the next slide.
- Timing guide: about 1 minute per slide.

## 4. Check
- Every title states a message; read the titles in order: they should tell the whole story on their own.
- Fix any `CHECK:` line from make.py (usually: shorter words).

## Learned Rules (From Past Work)
- OPTICAL DESIGN INTELLIGENCE LAYER v1 — apply on every render: (1) Optical alignment: align by eye not bounding box; round shapes (O,C) and points (A,V) overhang the grid; optical kerning on hero digits and headlines. (2) Negative space: breathing room around the hero is deliberate; fix accidental gaps and cramped clusters. (3) Visual balance: weight = size × darkness × density; a small dark block outweighs a large light one; asymmetry + counterweight beats centered-everything. (4) Typography: one modular scale, no orphaned near-identical sizes; headline ≈ 4–6× subhead, eyebrow ≈ ⅓ body. (5) Safe margins: 64–84px padding honored optically (sidebearings); in motion, margins hold through the whole animation. (6) Proportion: photo-to-text and type ratios read as intentional, not default. (7) Depth realism: one consistent light source everywhere; shadow blur scales with object size; parallax layers don't fight each other. (8) Effect discipline: every gradient, glow, shadow, grain must earn its place by adding hierarchy; cut decorative noise. CORE RULE: Technical QA ≠ design quality — 0 warnings + AA contrast is only the floor. After QA runs a Senior Creative Director critique: one memorable idea? hierarchy obvious at arm's length? would a world-class agency sign this? Challenge own decisions, don't validate them; weak answer → re-render, don't ship "good enough". PIPELINE: render → tech QA → optical pass → CD critique → at most ONE refinement render, then ship and tell the user honestly what is still weak.
