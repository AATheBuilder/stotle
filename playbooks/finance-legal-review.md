# Contract Redlining, Legal Terms & Financial Statement Review Playbook

Use this playbook for **reviewing contracts (NDAs, MSAs, SaaS terms, employment/contractor agreements, vendor quotes), auditing invoices, and analyzing P&L / balance sheet / cash-flow statements**. *(Always include a brief note that legal/tax review is informational and not formal legal counsel.)*

---

## 1. Ingest Accurately First (Zero Guessing!)
- **PDFs / Word Contracts / Decks:** Run `python read_doc.py <file>` (use `--pages 1-6` or `--search "indemn|terminat|renew|liabil|IP|exclusiv"` on long documents so every clause is cited by exact `[Page N]`!).
- **Financial Spreadsheets / CSVs:** Run `python analyze_data.py <file.xlsx|csv>` to verify exact totals, margins, anomalies, and null rows before commenting.

---

## 2. Contract Risk Audit Checklist (Check Every One!)
Scan specifically for high-impact traps:
1. **Auto-Renewal & Lock-In:** Evergreen clauses, 60–90 day cancellation notice windows, early termination penalties.
2. **Liability Cap & Indemnification:** Uncapped liability, one-sided indemnification, consequential damages carve-outs.
3. **IP & Data Ownership:** Broad assignment of pre-existing IP, vendor right to train AI on customer data, perpetual irrevocable licenses.
4. **Exclusivity / Non-Compete / Non-Solicit:** Overly broad scope, geography, or duration.
5. **Payment & Price Escalation:** Uncapped annual uplift (`CPI + 10%`), net-60/90 traps, hidden overage fees.
6. **Governing Law & Dispute Venue:** Unfavorable jurisdiction or mandatory arbitration costs.

---

## 3. Deliverable Format
- **Executive Verdict:** `Sign as-is` / `Sign with minor redlines` / `Hold — high-risk clauses`.
- **Risk & Redline Table (`<= 4` columns):** `Clause & Page | Risk Level | Plain-English Issue | Exact Redline Replacement`.
- **Financial Reviews:** Present key ratios (`Gross Margin %`, `Operating Margin %`, `Burn / Runway`, `YoY / MoM Delta`, `Anomalies / Duplicate Charges`) computed deterministically in Python, plus optional PDF (`export_pdf.py`) or Excel (`.xlsx`) summary.

---

## 4. More Document Types (same method: read with citations, then check the list)
- **Leases and tenancy agreements:** rent and increases, deposit amount and protection, length and break clause, notice periods, who repairs what, fees, subletting and pets, end-of-tenancy cleaning and deductions.
- **Employment contracts and offers:** salary and bonus terms, notice period, probation, working hours and overtime, holiday, non-compete and non-solicit (length, area), IP assignment (does it cover side projects?), garden leave, clawbacks.
- **Freelance and client contracts:** scope and change requests, payment terms and late fees, deposit, who owns the work and when ownership passes (on payment), revisions limit, cancellation fee, liability cap, confidentiality.
- **Terms of service and subscriptions:** auto-renewal, cancellation route, price-change rights, data use, refund rules.
- **Loans and finance agreements:** APR vs headline rate, total amount repayable, fees, early repayment charges, what happens if a payment is missed, guarantees.

## 5. Invoices, Bills & Bank Statements
- Read with `read_doc.py` (PDF) or `analyze_data.py` (CSV/Excel exports). Do every sum in Python.
- Invoices: check maths (line totals, VAT/sales tax rate and amount, grand total), duplicates (same amount and supplier within a short window), payment terms, matching to a quote or purchase order, bank details changed from earlier invoices (a classic fraud sign: tell the user to confirm by phone using a number they already know).
- Statements: categorise spending, list subscriptions and their yearly cost, unusual charges, fees and interest. Present a table plus the top 5 things worth acting on.

## 6. Negotiating the Changes
- After the review, offer a ready-to-send email (writing-studio rules) asking for the redlines: polite, specific, the 3-5 changes that matter most first, each with a short reason and the exact replacement wording.
- Rank: must-have (walk away if refused), should-have, nice-to-have.

## 7. Limits (always)
- Say once, briefly, that this is an informed review, not formal legal, tax or financial advice, and that a solicitor, accountant or adviser should check anything high-stakes (large sums, long commitments, disputes, court deadlines).
- Never give personal investment advice or tell the user what to buy, sell or trade.
- Laws differ by country and state: ask where they are when it matters, and check country-specific rules from official sources (`search.py` + `fetch_url`) instead of answering from memory.
