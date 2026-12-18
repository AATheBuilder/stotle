# Deep Research, OSINT & Knowledge Gathering Playbook

Use this playbook for **multi-source web research, OSINT investigations, competitive intelligence, company/person/domain attribution, due diligence, literature reviews, and building persistent institutional knowledge**.

---

## 1. Pre-Installed Research & Intelligence Tools
- **Local Web Search (SearXNG):** `python search.py "<focused query>" [limit=8]`
- **Full Webpage / Document Reader:** `python fetch.py "https://..." [max_chars=12000]`
- **Persistent Knowledge Base:**
  - What you already know about the user and their world is in the "What you remember" part of your instructions: check it before searching.
  - Save durable verified findings with the `remember` tool ("<topic>: <verified fact> (source, date)").
- **Network / Entity OSINT (Python scripts via `write_file`):** `dns.resolver`, `whois`, `ssl`, `httpx`, `bs4` for domain ownership, MX/SPF/TXT tech-stack fingerprinting, SSL cert SANs, public GitHub/social/corporate filings, and structured scraping.

---

## 2. The 4-Step High-Precision Research Protocol (Beats Shallow 1-Search Summaries!)
Never answer a deep research or OSINT question from a single search snippet:

### Step 1 — Decompose & Plan Queries
1. Check what you already remember about the entity or topic first.
2. Break the user's question into **3–5 distinct sub-questions** (e.g., for a company: *Ownership/Leadership*, *Revenue/Funding/Filings*, *Product/Tech Stack*, *Customer Sentiment/Complaints*, *Recent News/Legal*).
3. Craft **targeted search operators** in `search.py`:
   - Exact phrases: `"Entity Name" "founder" OR "CEO"`
   - Site-scoped primary sources: `site:sec.gov`, `site:github.com`, `site:linkedin.com`, `site:reddit.com`, `site:crunchbase.com`, `site:gov.uk`, `site:arxiv.org`
   - Filetypes/reports: `"Company" annual report OR whitepaper pdf`

### Step 2 — Primary-Source Triangulation (`fetch.py`)
1. Snippets lie or omit dates—**always run `python fetch.py` on the top 2–4 authoritative URLs** (official docs, filings, registries, original research, direct posts) instead of relying solely on search previews.
2. **Source Hierarchy (highest → lowest):**
   - **Tier 1 (Primary):** Official filings, company/government registries, peer-reviewed papers, official changelogs/docs, raw DNS/WHOIS/SSL records, first-hand code/data.
   - **Tier 2 (Corroborated Secondary):** Reputable industry press, analyst benchmarks, named expert commentary.
   - **Tier 3 (Unverified Signal):** Forums, anonymous social posts, aggregator scrapers — always label as *unverified/community signal*.

### Step 3 — Entity Attribution & Contradiction Check
When investigating a person, company, domain, or claim:
- Cross-check **dates, numbers, and entity identities** across at least 2 independent sources before stating as fact.
- Explicitly flag **gaps, stale data, or conflicting reports** (e.g., *"Source A reports $12M ARR (2025) vs Source B estimate of $8M; unconfirmed"*). Never invent or interpolate missing facts.
- Assign a clear **Confidence Rating** (`HIGH` = 2+ Tier-1 sources agree; `MEDIUM` = 1 strong source or consistent Tier-2; `LOW` = single unverified mention).

### Step 4 — Synthesize for Scannability & Compounding Memory
1. **Formatting Rules (Mobile & Desktop Clean):**
   - Lead with a **3-bullet Executive Verdict / Bottom Line**.
   - Use **compact Markdown tables (`<= 4` columns)** with tight scannable cells (e.g., `Dimension | Verified Fact | Confidence | Source`).
   - **NEVER paste raw long URLs as visible link text** — always use short readable labels like `[sec.gov](https://...)` or `[GitHub](https://...)`.
   - Separate **Confirmed Facts** from **Open Questions / Next Leads**.
2. **Deliverables (when rich or requested):** Export a shareable executive brief via document-studio (HTML → PDF, Word `.docx`, or Excel evidence matrix `.xlsx`).
3. **Save Durable Knowledge:** Store the core verified findings with the `remember` tool (one concise line + source + date) so future chats start smarter.
