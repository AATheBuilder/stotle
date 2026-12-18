# Meeting Notes & Recordings Playbook

Use this playbook when the user has **a recording, a transcript, rough notes or a voice memo** and wants notes, minutes, a summary, action items, a follow-up email, or quotes from it. Also for lectures, podcasts, interviews and videos.

## 1. Get the text
- Audio or video file (`.mp3 .wav .m4a .ogg .webm .mp4 .mov .mkv`): `run_command` in the toolkit folder: `python transcribe.py "<file>" <name>.txt small` (use `base` for long files if speed matters). Then `read_file` the text.
- A document (PDF, Word): `python read_doc.py "<file>"`.
- An online video: `python fetch_video.py "<url>"` then transcribe the downloaded file.
- Pasted text: use it as is.
- Transcripts have errors with names and jargon. Fix obvious ones from context; mark doubtful ones with [?].

## 2. Build the notes
Default structure (adapt to what was asked):
1. **Summary**: 3-5 lines. What was decided and what matters most.
2. **Decisions**: one line each.
3. **Action items**: a table with Task | Owner | Due. Only owners and dates that were actually said; otherwise "unassigned" or "no date".
4. **Key discussion points**: grouped by topic, short bullets, with numbers and names as said.
5. **Open questions / risks**.
- Lectures and podcasts: key ideas, definitions, examples, and a few good quotes with the timestamp if there is one.
- Never invent decisions, owners, deadlines or quotes. If speakers aren't labelled, don't guess who said what; say "someone asked...".

## 3. Follow-ups
- Follow-up email: use writing-studio rules. Subject with the meeting name and date; thanks in one line; decisions; actions with owners and dates; next meeting.
- A file to share: Word or PDF via document-studio.
- Recurring meetings: offer to keep a running list of open actions with `remember` in a project chat.

## 4. Privacy
- Recordings can contain personal information. Don't put it anywhere else (no web searches with names or private details) unless the user asks.
