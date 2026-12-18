#!/usr/bin/env python3
"""
Local CPU Whisper Audio & Video Transcriber (0 GPU VRAM — never disturbs Qwen 3.8 or ComfyUI!).
Supports .mp3, .wav, .m4a, .ogg, .webm, .mp4, .mov, .mkv.

Usage:
  python transcribe.py <audio_or_video_file> [out.txt] [model=tiny.en|base|small]
"""

import sys
import time
from pathlib import Path
import whisper


def fmt_ts(sec: float) -> str:
    m = int(sec // 60)
    s = int(sec % 60)
    return f"{m:02d}:{s:02d}"


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python transcribe.py <audio_or_video_file> [out.txt] [model=tiny.en|base|small]")
        sys.exit(1)

    media_path = Path(sys.argv[1])
    if not media_path.exists():
        print(f"ERROR: Media file not found: {media_path}")
        sys.exit(1)

    out_path = Path(sys.argv[2]) if len(sys.argv) > 2 and not sys.argv[2] in ("tiny.en", "base", "small") else None
    model_name = sys.argv[3] if len(sys.argv) > 3 else (sys.argv[2] if len(sys.argv) > 2 and out_path is None else "tiny.en")

    t0 = time.perf_counter()
    model = whisper.load_model(model_name, device="cpu")
    res = model.transcribe(str(media_path), fp16=False)
    elapsed = time.perf_counter() - t0

    lines = [f"# Transcript: {media_path.name} (model={model_name}, elapsed={elapsed:.1f}s)", ""]
    for seg in res.get("segments") or []:
        txt = (seg.get("text") or "").strip()
        if txt:
            lines.append(f"[{fmt_ts(seg['start'])} - {fmt_ts(seg['end'])}] {txt}")

    full_out = "\n".join(lines)
    if out_path:
        out_path.write_text(full_out, encoding="utf-8")
        print(f"OK: Saved transcript to {out_path} ({len(lines)-2} segments) in {elapsed:.1f}s")
    print(full_out[:12000])


if __name__ == "__main__":
    main()
