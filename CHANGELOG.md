# Changelog

## v2.1 · 18 December 2026

### New
- **Three tabs in the sidebar**: Chat, Browser Use and Screen Use, each with its own list of chats.
- **Screen Use**: Stotle works the Windows apps on your PC, clicking controls by name and checking each step.
- **Projects**: group chats that share instructions and memory. Drag a chat onto a project to file it.
- **Search my files**: index a folder and Stotle finds passages in your documents, notes and code. The index stays on your PC.
- **Helper**: wide searches and long reading go to a helper with a fresh memory, so the main chat stays short.
- **Work check**: after a reply that changed files or ran code, a second pass compares the answer with what the tools returned.
- **Qwen-Image 2.1** as a third image model, for lifelike photos.
- **Longer video**: LTX 2.5 clips up to 12 seconds.
- **Push notifications** when a task finishes or needs your OK, and bulk delete for chats.
- **Schedules**: an "in N minutes" option, and media tools are allowed in scheduled runs.
- **Asks first**: commands that send email, create accounts, upload, post to a website or install software always need your OK, even when commands are always allowed.
- **Its own mailbox (optional)**: give Stotle an email address; it shows you every message before sending and treats incoming mail as information only.
- **Open by design**: bring your own engine (llama.cpp, LM Studio, Ollama) and your own model. The README says plainly what has been tested.
- **One-click install**: double-click Install Stotle for its packages, the local voice and Desktop and Start menu shortcuts. Stotle opens in its own window.
- **Any model server**: Stotle talks to whatever OpenAI-compatible server you run (llama.cpp, LM Studio, Ollama). It finds a running one by itself. Paths and names live in your own `data/settings.json`.
- **Voice stays local**: speech uses the local Kokoro voice. Microsoft's online voices are off unless you switch them on.
- **Evals**: 44 small real jobs with pass/fail checks, to measure a change before and after.
- **The HeyStotle website**, in `website/`.

### Better
- New chats start faster: the instructions are warmed up after the model loads, and a chat is no longer re-read in full each minute.
- Page files are sent compressed, so the app loads quicker on a phone.
- Tool arguments are checked against each tool's schema, and small slips are repaired before a tool runs.
- Browser Use reads pages more accurately and reports what changed after every click.
- Clearer tabs, composer and empty state in the chat.

### Fixed
- Schedules now refuse a repeat they cannot do instead of quietly choosing a different timing.
- Adding a schedule with an existing name replaces it rather than making a duplicate.
- Runaway fix loops are stopped: the reviewer is fairer, the work check is bounded, and a run that hits its step limit still gives a closing reply.
- Stotle no longer passes a failing test by rigging it; it leaves the check failing and says why.
- Cut-off tasks and ended push subscriptions recover on their own.

## v2.0 · 14 December 2026

Faster speech recognition, parallel read tools, modular playbooks, music with reference audio, instant streaming of replies and tool output, and the new brand icons.
