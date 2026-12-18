# Shopping & Comparison Playbook

Use this playbook when the user wants to **choose what to buy or sign up for**: compare products, find the best price, pick a phone or energy or broadband plan, check reviews, find a gift, or decide between options they list.

## 1. Pin down the need (ask at most one short question, only if a wrong guess wastes the work)
- Budget (hard limit or rough), country (prices and shops differ), must-haves, nice-to-haves, deal-breakers, when they need it.
- Use what you already know from the chat and the user's notes before asking.

## 2. Gather real data, never guess
- Search: `run_command` `python search.py "best <thing> <year> review" 8` in the toolkit folder. Read 2-4 good sources with `fetch_url` (independent reviewers, not just shop pages).
- Prices and stock: check 2-3 shops for the exact model with `fetch_url`, or `browser` if the price needs JavaScript. Write down shop, price, delivery cost, date checked.
- Specs from the maker's own page. Watch for near-identical model names (e.g. 128 GB vs 256 GB, 2025 vs 2026 version).
- Never invent a price, rating, spec or review quote. If a number could not be checked, say so.

## 3. Compare
- Shortlist 3 options (at most 5). A table: Option | Price (shop) | the 3-4 things that matter for THIS user | Main catch.
- Total cost, not sticker price: delivery, subscriptions, contract length, running costs, accessories they will need.
- Call out traps: introductory prices that jump, auto-renewals, refurbished sold as new, fake-looking review patterns, grey imports without local warranty.

## 4. Recommend
- One clear pick with the reason tied to their needs, plus a cheaper pick and a premium pick if useful.
- Say when waiting is smart (a new model due, regular sale seasons) only if a source supports it.
- Give the shop links. Stotle never buys: the user completes the purchase themselves (they can use the Browser panel beside the chat or their own browser).
- Prices change: add the date you checked.
