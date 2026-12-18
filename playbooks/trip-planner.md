# Trip Planner Playbook

Use this playbook for **holidays, weekends away, business trips, day trips, itineraries, and travel logistics**: where to go, what to do, how to get there, where to stay, what it costs, what to pack.

## 1. The brief (ask once, in one message, only what you can't infer)
Dates or season and length, starting city, who's going (kids, mobility, pets), budget level, pace (packed vs relaxed), interests, must-sees, and anything to avoid. Use what's in the chat and the user's notes first.

## 2. Research with real sources
- `run_command` `python search.py "<place> things to do <month>" 8` in the toolkit folder; `fetch_url` official tourism sites, attraction pages (opening hours, closing days, booking rules), and transport operators.
- Check what changes by date: seasonal closures, public holidays, festivals, weather norms, daylight hours.
- Prices: give ranges with the source and date. Never invent opening hours, prices, train times or addresses. Say "check before going" where things change often.
- Entry rules (visas, passports, health): point to the official government page; don't state requirements from memory.

## 3. Build the plan
- Group things by area to cut travel time. One anchor activity per half day, with a realistic buffer. No more than 3 big things a day (fewer with kids).
- Each day: morning / afternoon / evening, with travel time between places, a lunch area suggestion, and a rainy-day swap.
- Logistics block: how to get there (options with rough time and cost), getting around (pass or card worth buying?), where to stay (which area and why, 2-3 hotel examples at their budget).
- Budget table: transport, stay, food per day, activities, buffer 10%.
- Booking checklist: what sells out (timed entries, popular restaurants, trains) and how far ahead.

## 4. Deliver
- In chat: a short overview, then the day-by-day plan with headings, then logistics, budget and the booking checklist.
- If they want something to take along: a PDF itinerary (document-studio, `export_pdf.py`) or a one-page map-style poster (poster-design).
- Stotle doesn't book or pay. Give links so the user books themselves; offer to check availability pages with the browser.
