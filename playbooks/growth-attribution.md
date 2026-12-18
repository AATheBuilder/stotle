# High-Level Attribution, Churn/Attrition & Recurring Growth Playbook

Use this playbook for **marketing attribution modeling, customer/employee attrition & churn diagnosis, cohort retention analysis, SaaS unit economics (`LTV`, `CAC`, `NRR`, `GRR`, `Payback`), recurring growth loops, pricing/packaging, and compounding institutional knowledge**.

---

## 1. Core Quantitative Metrics & Formulas (Compute in Python / Excel — Never Guess!)
Always compute real numbers with `pandas` / `openpyxl` (live Excel formulas!) when data is provided, or build a parameterized scenario model when planning:
- **Logo Churn Rate:** `Churned_Customers / Starting_Customers`
- **Gross Revenue Retention (GRR):** `(Starting_MRR - Contraction - Churn) / Starting_MRR` *(capped at 100%; measures leaky bucket!)*
- **Net Revenue Retention (NRR):** `(Starting_MRR + Expansion - Contraction - Churn) / Starting_MRR` *(>110% = strong compounding growth; >120% = elite!)*
- **LTV (Gross-Margin Adjusted):** `(ARPU * Gross_Margin_%) / Monthly_Churn_Rate`
- **CAC Payback (Months):** `CAC / (ARPU * Gross_Margin_%)` *(target `< 12` months for SMB, `< 18` months for Enterprise)*
- **Magic Number / Burn Multiple:** Net New ARR ÷ Prior-Quarter S&M Spend (`>= 0.75` efficient, `>= 1.0` scale aggressively).

---

## 2. Diagnosing Attrition & Churn (The 4-Layer Root-Cause Framework)
Never treat churn as one number—segment it to find the exact leak:
1. **Cohort Curve Shape (`Month 0 → Month 12`):**
   - *Steep Drop in Days 1–30:* **Activation / Onboarding failure** (wrong ICP promise or time-to-first-value too slow).
   - *Steady Linear Bleed:* **Habit / Ongoing value gap** (missing recurring trigger, weak workflow integration, or champion turnover).
   - *Cliff at Month 12:* **Renewal shock / ROI proof failure** (no executive value summary before contract renewal).
2. **Segment Breakdown:** Split churn by **Acquisition Channel**, **Plan Tier**, **Company Size / ICP**, **Usage Decile**, and **Involuntary (failed cards/dunning) vs Voluntary**.
3. **Leading Health Signals (Early Warning Score):** Track drops in core weekly actions, seat utilization `< 40%`, support ticket spikes, or sponsor departure 60–90 days *before* renewal.
4. **High-Leverage Retention Fixes:** Fix involuntary churn first (smart dunning/retries recovers 20–40% of failed payments), compress Time-to-First-Value (`TTFV`), trigger usage-based playbooks, and build expansion paths (usage tiers, seats, add-ons).

---

## 3. Marketing & Revenue Attribution Playbook
Match the attribution model to the decision being made (never blindly trust Last-Click!):
- **Multi-Touch Models (implementable in Python on touchpoint CSVs):**
  - *First-Touch:* Measures demand creation & top-of-funnel awareness.
  - *Last-Touch:* Measures bottom-of-funnel capture (over-credits branded search & retargeting!).
  - *Position-Based (U-Shaped 40/20/40):* Strong default for B2B/SaaS (40% first touch, 40% lead/opportunity creation, 20% middle touches).
  - *Time-Decay:* Exponential half-life (e.g., 7-day half-life) for shorter e-commerce/PLG cycles.
  - *Data-Driven (Markov Chain Removal Effect):* Compute transition probabilities between channels and measure conversion drop when each channel is removed!
- **Incrementality & Blended Reality Check:** Always pair MTA with **MER (Marketing Efficiency Ratio = Total Revenue ÷ Total Ad Spend)** and **geo/holdout lift tests** to catch dark social, podcast/word-of-mouth, and cookie loss.

---

## 4. Recurring Growth Loops (Compounding > Linear Funnels)
Linear ad spend stops the day you stop paying. Design **self-reinforcing loops**:
1. **Product-Led / Viral Loop:** User creates output → shares artifact/link/report → recipient sees value & brand watermark → signs up → creates output.
2. **Content / SEO / Programmatic Loop:** Data/templates/tools attract high-intent searchers → converts a % to users → user behavior generates richer benchmarks/cases → fuels more content.
3. **Expansion & Advocacy Loop:** High-NRR customers expand seats/usage → fund higher CAC ceiling → win bigger market share.

---

## 5. Deliverables & Compounding Knowledge System
- **Executive Growth Workbook:** Build a multi-tab `.xlsx` via the document-studio playbook (`Assumptions`, `Cohort Retention`, `Attribution Matrix`, `12-Month Recurring Growth Forecast` with live Excel formulas + charts).
- **Boardroom Report / Dashboard:** Build an HTML executive brief with Chart.js cohort/NRR visuals (the data-viz playbook) and export to PDF (`python export_pdf.py`).
- **Compounding Knowledge Capture:** After every research sprint, campaign post-mortem, or churn audit, persist key learnings with:
  - the `remember` tool for lasting facts about the user's business (benchmarks, cohort insights, winning experiments)
  - the `learn` tool when an approach clearly worked or the user corrected you, so this playbook improves
