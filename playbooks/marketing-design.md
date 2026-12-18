# Marketing Strategy, Conversion Copywriting & Brand Design Playbook

Use this playbook for **go-to-market (GTM) launches, positioning & messaging, landing page copy, paid ad creative matrices, email/lifecycle sequences, brand identity systems, and campaign design**.

---

## 1. Strategic Positioning First (Before Writing a Single Headline!)
Never write generic marketing fluff (*"Unlock the power of next-gen synergy..."*). Anchor every deliverable in 4 crisp pillars:
1. **ICP & Pain Trigger:** Exact buyer role, what broke today, and what it costs them in time, money, or risk.
2. **Unique Mechanism:** *Why* this product solves it differently than the status quo / top 2 alternatives.
3. **Proof & Specificity:** Concrete numbers, timeframes, benchmarks, case studies, or mechanisms (specific beats superlative every time: *"Cuts QA from 4 hours to 12 minutes"* beats *"Blazingly fast"*).
4. **Objection Killer:** Pre-empt the #1 reason a skeptical buyer hesitates (migration effort, price, lock-in, compliance).

---

## 2. High-Converting Copy Frameworks
Pick the right structure for the asset:
- **Landing Page Hero & Sections:**
  1. *Eyebrow:* Category or proof metric (`USED BY 1,400+ OPS TEAMS`).
  2. *Headline (6–10 words):* Outcome + Mechanism (zero jargon).
  3. *Subheadline (1–2 lines):* Who it's for + how it works + friction reducer.
  4. *Primary CTA + Micro-reassurance:* Action verb (`Start Free Audit` / `See Live Demo`) + (`No credit card · 2-min setup`).
  5. *Page Flow:* Hero → Social Proof Bar → Problem Agitation (Before/After) → 3 Core Capabilities (Outcome-led) → Interactive Demo/Visual → Objection FAQ → Final CTA.
- **Paid Ads (Meta / LinkedIn / TikTok / YouTube) — 3×3 Creative Test Matrix:**
  Always propose a **3 Angles × 3 Hooks** matrix in a compact table (`Angle | Hook (First 2s / Line 1) | Visual Concept | CTA`):
  - *Angle 1: Pain/Cost of Inaction*
  - *Angle 2: Contrarian / Category Shift*
  - *Angle 3: Proof / Live Demo / Side-by-Side*
- **Lifecycle & Outbound Emails:** Subject line (`<= 45 chars`, curiosity or specific outcome, lowercase feels human), 1-sentence personal/pain hook, 2–3 short value bullets, 1 low-friction CTA (`"Worth a 5-min look?"`).

---

## 3. Brand Identity & Design System Standards
When creating brand guidelines, campaigns, or visual assets:
1. **Color Discipline:** 1 dominant ground (`#090A0F` or `#F6F2EA`), 1 primary ink, 1 muted ink, and **1 sharp signature accent** (never rainbow SaaS gradients!). Verify WCAG AA contrast (`>= 4.5:1`).
2. **Typography Pairing:** Pair 1 expressive display face (`'Newsreader'`, `'Fraunces'`, `'Space Grotesk'`, `'Syne'`) with 1 crisp UI body (`'Inter'`, `'Manrope'`) and 1 tabular mono (`'JetBrains Mono'`, `'IBM Plex Mono'`) for prices, KPIs, and badges.
3. **Turn Strategy Into Real Assets Immediately:**
   - **Landing Page / Interactive Prototype:** Pair with the web-app playbook (code block in chat, reviewed automatically).
   - **Ad Creatives / Social Carousels / Posters:** Pair with the poster-design playbook (`render.py` / `render_carousel.py`) or media-studio (`generate_image` with krea-2-turbo).
   - **Launch Reels / Video Ads:** Pair with the animation-studio playbook (`render_video.py`) or media-studio (`generate_video`, ideally from a generated keyframe).
   - **Client Proposal / Campaign Deck / Brand Book:** Export via the document-studio playbook (`export_pdf.py` or `.pptx`).

---

## 4. Anti-Slop Quality Bar
- Cut every cliché (*"revolutionize"*, *"game-changer"*, *"seamless"*, *"elevate"*, *"unleash"*, *"in today's fast-paced world"*).
- End every marketing plan with a **Measurable 30-Day Experiment Table** (`Hypothesis | Channel | Target Metric | Kill/Scale Threshold`).

## Learned Rules (From Past Work)
- OPTICAL DESIGN INTELLIGENCE LAYER v1 — apply on every render: (1) Optical alignment: align by eye not bounding box; round shapes (O,C) and points (A,V) overhang the grid; optical kerning on hero digits and headlines. (2) Negative space: breathing room around the hero is deliberate; fix accidental gaps and cramped clusters. (3) Visual balance: weight = size × darkness × density; a small dark block outweighs a large light one; asymmetry + counterweight beats centered-everything. (4) Typography: one modular scale, no orphaned near-identical sizes; headline ≈ 4–6× subhead, eyebrow ≈ ⅓ body. (5) Safe margins: 64–84px padding honored optically (sidebearings); in motion, margins hold through the whole animation. (6) Proportion: photo-to-text and type ratios read as intentional, not default. (7) Depth realism: one consistent light source everywhere; shadow blur scales with object size; parallax layers don't fight each other. (8) Effect discipline: every gradient, glow, shadow, grain must earn its place by adding hierarchy; cut decorative noise. CORE RULE: Technical QA ≠ design quality — 0 warnings + AA contrast is only the floor. After QA runs a Senior Creative Director critique: one memorable idea? hierarchy obvious at arm's length? would a world-class agency sign this? Challenge own decisions, don't validate them; weak answer → re-render, don't ship "good enough". PIPELINE: render → tech QA → optical pass → CD critique → at most ONE refinement render, then ship and tell the user honestly what is still weak.
