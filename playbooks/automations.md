# Automations Playbook (scheduled tasks & folder watchers)

Use this playbook when the user wants something to **happen by itself**: every morning, every Monday, once at a set time, or whenever files change or a log shows an error. Examples: a daily news digest, a weekly price check, a reminder, watching a downloads or project folder, alerting on errors in a log.

## 1. Pick the right tool
- Time-based -> `schedule_task` `add` with `name`, `every` (day, weekday, week, hour, once), `time` (HH:MM, 24 h), `day` for weekly, and the `prompt`.
- Change-based -> `watch_folder` `add` with `path`, `pattern` (e.g. `*.log`, `*.pdf`), `subfolders`, and optionally `contains` (a regular expression such as `ERROR|Exception`) and a `prompt` to run when it triggers.
- Each add, remove, pause or resume asks the user to approve it. Results appear in their own chat ("⏰ name" or "📁 name"), and in Settings > Automations.

## 2. Write the prompt for a run with nobody watching
The scheduled run is Stotle on its own, later. Write the prompt so it works alone:
- Say exactly what to do, where, and what the result should look like: "Read the BBC and Reuters technology front pages with fetch_url. Give the 5 most important stories as one line each with the link. Under 150 words."
- Include every fact it needs (names, addresses, folder paths, thresholds). It cannot ask questions.
- Unattended runs can **read and make media**: read files, list and search files, fetch pages, use the browser to look, read Excel or Word, save notes, and make pictures, videos and music with generate_image, generate_video and generate_music. They cannot write or edit files, run commands, edit documents or pictures, send anything or control the desktop. Don't schedule tasks that need those; tell the user which part cannot run unattended and offer what can.

## 3. Good defaults
- Digests: morning at 07:30 or 08:00 on weekdays; short, links included.
- Price or availability checks: daily, and report only if something changed or crossed a threshold ("only reply if the price is under £300; otherwise reply 'no change'").
- Watchers: use `contains` for logs so normal lines don't create noise; watchers group changes and run at most every few minutes.
- Missed runs (PC asleep) are skipped if more than 12 hours late.

## 4. Manage
- `schedule_task` / `watch_folder` `list` shows what exists. Use `pause` instead of `remove` when the user may want it back.
- Reply after adding: name, when it runs, where results appear, and how to stop it (Settings > Automations, or ask Stotle).
