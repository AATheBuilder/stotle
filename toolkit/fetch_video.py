#!/usr/bin/env python3
"""
Extract full timestamped transcript + title/author metadata from any YouTube URL for deep research.

Usage:
  python fetch_video.py "<youtube_url_or_id>" [max_chars=12000] [--out transcript.txt]
"""

import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path


def extract_video_id(raw: str) -> str:
    raw = raw.strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", raw):
        return raw
    for pat in (
        r"(?:v=|\/shorts\/|\/embed\/|youtu\.be\/)([A-Za-z0-9_-]{11})",
    ):
        m = re.search(pat, raw)
        if m:
            return m.group(1)
    raise ValueError(f"Could not extract 11-char YouTube video ID from: {raw}")


def fmt_ts(sec: float) -> str:
    m = int(sec // 60)
    s = int(sec % 60)
    return f"{m:02d}:{s:02d}"


def main() -> None:
    raw = sys.argv[1:]
    if not raw:
        print('Usage: python fetch_video.py "<youtube_url_or_id>" [max_chars=12000] [--out transcript.txt]')
        sys.exit(1)

    out_file = None
    pos = []
    i = 0
    while i < len(raw):
        if raw[i] == "--out" and i + 1 < len(raw):
            out_file = raw[i + 1]
            i += 2
        else:
            pos.append(raw[i])
            i += 1

    vid_id = extract_video_id(pos[0])
    max_chars = int(pos[1]) if len(pos) > 1 and pos[1].isdigit() else 12000

    title, author = "Unknown", "Unknown"
    try:
        oe_url = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={vid_id}&format=json"
        req = urllib.request.Request(oe_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as r:
            meta = json.loads(r.read().decode("utf-8"))
            title = meta.get("title", title)
            author = meta.get("author_name", author)
    except Exception:
        pass

    from youtube_transcript_api import YouTubeTranscriptApi

    api = YouTubeTranscriptApi()
    if hasattr(api, "fetch"):
        fetched = api.fetch(vid_id, languages=["en", "en-US", "en-GB"])
        snippets = [{"start": s.start, "text": s.text} for s in fetched]
    else:
        snippets = YouTubeTranscriptApi.get_transcript(vid_id, languages=["en", "en-US", "en-GB"])

    lines = [
        f"TITLE: {title}",
        f"CHANNEL: {author}",
        f"URL: https://www.youtube.com/watch?v={vid_id}",
        f"SEGMENTS: {len(snippets)}",
        "",
    ]
    for s in snippets:
        txt = (s.get("text") or "").replace("\n", " ").strip()
        if txt:
            lines.append(f"[{fmt_ts(float(s.get('start', 0)))}] {txt}")

    full_txt = "\n".join(lines)
    if out_file:
        Path(out_file).write_text(full_txt, encoding="utf-8")
        print(f"SAVED: {out_file}")
    print(full_txt[:max_chars])


if __name__ == "__main__":
    main()
