"""Fast, deterministic HTML/WebGL/Reel/GSAP/Canvas -> MP4 video renderer for Stotle.

Streams hardware-accelerated D3D11 Chromium frames directly into FFmpeg (zero temp files),
runs automatic 3-act DOM overlap/clipping QA (15%, 50%, 85%), saves a 3-panel storyboard
contact sheet (`<stem>_storyboard.png`) + mid-frame `<stem>_thumb.png`, and supports
optional procedural studio sound design (`warm`, `synth`, `clicks`).

Usage:
    python render_video.py <input.html> <output.mp4> [duration_sec=5] [fps=30] [width=720] [height=1280] [audio=none|warm|synth|clicks]

Examples:
    python render_video.py launch_reel.html launch_reel.mp4 5.5 30 720 1280 warm
    python render_video.py lego_office.html lego_office.mp4 5 24 720 1280
"""
from io import BytesIO
import json
import math
import os
import pathlib
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import wave
from PIL import Image
from playwright.sync_api import sync_playwright
from qa_design import audit_loaded_page

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


VIRTUAL_CLOCK_INIT = """
(() => {
  window.__BC_VIDEO_CAPTURE = true;
  let virtualMs = 0;
  const rafQueue = [];
  let rafId = 1;
  performance.now = () => virtualMs;

  window.__origRAF = window.requestAnimationFrame.bind(window);
  window.requestAnimationFrame = (cb) => {
    const id = rafId++;
    rafQueue.push({ id, cb });
    return id;
  };
  window.cancelAnimationFrame = (id) => {
    const idx = rafQueue.findIndex((x) => x.id === id);
    if (idx >= 0) rafQueue.splice(idx, 1);
  };

  window.__bcStepFrame = (tSec, frameIdx, fps, durationSec) => {
    virtualMs = tSec * 1000;
    if (window.Carbon && typeof window.Carbon.setTime === 'function') {
      try { window.Carbon.setTime(tSec); } catch (_) {}
    }
    if (typeof window.__renderFrame === 'function') {
      window.__renderFrame(tSec, frameIdx, fps, durationSec);
      return;
    }
    if (window.__tl && typeof window.__tl.time === 'function') {
      window.__tl.pause();
      window.__tl.time(tSec, false);
    } else if (window.gsap && window.gsap.globalTimeline) {
      window.gsap.globalTimeline.pause();
      window.gsap.globalTimeline.time(tSec, false);
    }
    const batch = rafQueue.splice(0, rafQueue.length);
    for (const item of batch) {
      try { item.cb(virtualMs); } catch (err) { console.error(err); }
    }
  };
})();
"""


def find_ffmpeg() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    winget_glob = pathlib.Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/WinGet/Packages"
    if winget_glob.exists():
        for p in winget_glob.rglob("ffmpeg.exe"):
            return str(p)
    raise RuntimeError("ffmpeg.exe not found in PATH or WinGet packages.")


def clean_arg(s: str) -> str:
    return s.strip().strip("'\"")


def build_procedural_audio_wav(wav_path: str, duration: float, style: str) -> None:
    """Clean, click-free studio pad fallback (44.1kHz stereo WAV) used only if ACE-Step 1.5 is offline."""
    sr = 44100
    n_samples = int(sr * duration)
    buf = bytearray()

    # Chord frequencies (warm Dmaj9 / synth F#m11)
    freqs = [73.42, 146.83, 220.0, 277.18, 329.63] if style != "synth" else [55.0, 110.0, 164.81, 246.94, 329.63]
    beat_sec = 0.5 if style == "synth" else 0.75

    for i in range(n_samples):
        t = i / sr
        fade_in = min(1.0, t / 0.35)
        fade_out = min(1.0, max(0.0, (duration - t) / 0.55))
        master_env = fade_in * fade_out

        L = 0.0
        R = 0.0
        for idx, f in enumerate(freqs):
            detune = 1.0 + (idx - 2) * 0.0018
            shimmer = 0.75 + 0.25 * math.sin(2.0 * math.pi * (0.22 + idx * 0.07) * t)
            amp = (0.12 / (1.0 + idx * 0.55)) * shimmer
            L += amp * math.sin(2.0 * math.pi * f * detune * t)
            R += amp * math.sin(2.0 * math.pi * f * (2.0 - detune) * t + 0.35)

        # Soft sub pulse (no high-pitched click/tap transient)
        pulse_t = t % beat_sec
        kick = math.exp(-pulse_t * 14.0) * math.sin(2.0 * math.pi * (86.0 - 34.0 * min(1.0, pulse_t * 8.0)) * pulse_t)
        L += kick * 0.14
        R += kick * 0.14

        sL = int(max(-32767, min(32767, L * master_env * 32767)))
        sR = int(max(-32767, min(32767, R * master_env * 32767)))
        buf += struct.pack("<hh", sL, sR)

    with wave.open(wav_path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(buf))


_THEME_MUSIC_PROMPTS = {
    "midnight": "sleek modern electronic tech instrumental, warm pulsing synth bass, crisp minimal drums, uplifting atmospheric pads",
    "arctic":   "clean modern fintech electronic instrumental, bright plucked synths, tight groove, crisp airy production",
    "paper":    "warm indie acoustic editorial instrumental, fingerpicked guitar, soft Rhodes piano, brushed drums, intimate studio mix",
    "swiss":    "minimalist modern design-studio electronic instrumental, tight crisp rhythm, clean analog bass, refined groove",
    "noir":     "luxury cinematic downtempo instrumental, deep warm cello, velvet Rhodes chords, subtle crisp percussion",
    "pop":      "bright upbeat modern pop instrumental, bouncy synth bass, shimmering chords, crisp energetic drums",
    "velvet":   "stylish late-night neo-soul electronic instrumental, lush Fender Rhodes, deep warm bass, smooth pocket drums",
    "forest":   "organic warm ambient folk instrumental, acoustic guitar, soft cello swells, gentle brushed rhythm",
    "bold":     "high-energy modern hip-hop sports promo instrumental, punchy drums, deep 808 bass, driving momentum",
    "sunset":   "warm euphoric chill-house instrumental, golden Rhodes chords, bouncy bassline, crisp sunlit groove",
}


def build_reel_audio(out_path: str, duration: float, audio_spec: str, *, theme: str = "", media_url: str = "http://127.0.0.1:8071") -> str | None:
    """
    Generate a real ACE-Step 1.5 (Smart Produce) instrumental soundtrack for a reel.
    Accepts:
      - 'none' / '' -> returns None
      - existing file path (or '/gen/<file>.mp3') -> returns resolved path
      - preset ('auto', 'music', 'warm', 'synth') or custom music prompt string -> calls local ACE-Step 1.5
    Falls back to click-free procedural pad only if ACE-Step 1.5 server is unreachable.
    """
    raw = (audio_spec or "").strip()
    low = raw.lower()
    if not raw or low in ("none", "off", "false", "silent"):
        return None

    # Existing local file or /gen/ track
    root_dir = Path(__file__).resolve().parent.parent
    if low.startswith("/gen/"):
        cand = root_dir / "data" / "media" / raw[5:].lstrip("/\\")
        if cand.exists():
            return str(cand)
    cand_local = Path(raw)
    if cand_local.exists() and cand_local.is_file():
        return str(cand_local)

    if low in ("auto", "music", "clicks"):
        prompt = _THEME_MUSIC_PROMPTS.get((theme or "").strip().lower(), _THEME_MUSIC_PROMPTS["midnight"])
    elif low == "warm":
        prompt = "warm modern indie acoustic electronic instrumental, soft Rhodes piano, gentle bass, crisp studio groove"
    elif low == "synth":
        prompt = "sleek modern synthwave electronic instrumental, pulsing analog bass, lush pads, punchy crisp drums"
    else:
        prompt = raw

    import base64
    import urllib.request

    ace_dur = max(15.0, min(60.0, float(duration) + 2.0))
    payload = json.dumps({
        "prompt": prompt,
        "duration": ace_dur,
        "instrumental": True,
        "smart_produce": True,
        "auto_polish": True,
        "response_format": "b64_json",
        "save_to_gen": False,
    }).encode("utf-8")

    try:
        req = urllib.request.Request(
            f"{media_url}/v1/audio/generations",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        b64 = ((data.get("data") or [{}])[0]).get("b64_json")
        if b64:
            mp3_path = str(Path(out_path).with_suffix(".mp3"))
            Path(mp3_path).write_bytes(base64.b64decode(b64))
            return mp3_path
    except Exception as exc:
        print(f"[reel-audio] ACE-Step 1.5 unavailable ({exc}); using clean studio pad fallback", file=sys.stderr)

    wav_path = str(Path(out_path).with_suffix(".wav"))
    build_procedural_audio_wav(wav_path, duration, "synth" if low == "synth" else "warm")
    return wav_path


def main() -> None:
    if len(sys.argv) < 3:
        print(
            "Usage: python render_video.py <input.html> <output.mp4> [duration_sec=5] [fps=30] [width=720] [height=1280] [audio=none|warm|synth|clicks]",
            file=sys.stderr,
        )
        sys.exit(2)

    base = pathlib.Path(__file__).resolve().parent
    html_path = (base / clean_arg(sys.argv[1])).resolve()
    mp4_path = (base / clean_arg(sys.argv[2])).resolve()
    duration = float(clean_arg(sys.argv[3])) if len(sys.argv) > 3 else 5.0
    fps = int(float(clean_arg(sys.argv[4]))) if len(sys.argv) > 4 else 30
    width = int(clean_arg(sys.argv[5])) if len(sys.argv) > 5 else 720
    height = int(clean_arg(sys.argv[6])) if len(sys.argv) > 6 else 1280
    audio_mode = clean_arg(sys.argv[7]) if len(sys.argv) > 7 and not clean_arg(sys.argv[7]).startswith("--") else "none"
    for a in sys.argv[3:]:
        ca = clean_arg(a)
        if ca.lower().startswith("--audio="):
            audio_mode = ca.split("=", 1)[1]

    duration = max(0.5, min(duration, 20.0))
    fps = max(8, min(fps, 60))
    width = width - (width % 2)
    height = height - (height % 2)
    total_frames = max(3, int(round(duration * fps)))

    if not str(html_path).startswith(str(base)) or not str(mp4_path).startswith(str(base)):
        print("Error: paths must stay inside Generations.", file=sys.stderr)
        sys.exit(1)
    if not html_path.exists():
        print(f"Error: input file not found: {html_path.name}", file=sys.stderr)
        sys.exit(1)

    ffmpeg_bin = find_ffmpeg()
    mp4_path.parent.mkdir(parents=True, exist_ok=True)
    thumb_path = mp4_path.with_name(mp4_path.stem + "_thumb.png")
    story_path = mp4_path.with_name(mp4_path.stem + "_storyboard.png")

    wav_tmp = None
    wav_tmp_owned = False
    if audio_mode and audio_mode.lower() not in ("none", "off", "false"):
        fd, tmp_base = tempfile.mkstemp(suffix=".mp3")
        os.close(fd)
        Path(tmp_base).unlink(missing_ok=True)
        wav_tmp = build_reel_audio(tmp_base, duration, audio_mode)
        wav_tmp_owned = bool(wav_tmp and Path(wav_tmp).parent == Path(tmp_base).parent)

    js_errors: list[str] = []
    console_errors: list[str] = []
    act_warnings: list[str] = []

    ffmpeg_cmd = [
        ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "image2pipe",
        "-vcodec",
        "mjpeg",
        "-framerate",
        str(fps),
        "-i",
        "-",
    ]
    if wav_tmp:
        fade_st = max(0.0, duration - 0.55)
        ffmpeg_cmd += ["-i", wav_tmp, "-af", f"afade=t=out:st={fade_st:.3f}:d=0.55:curve=qsin", "-c:a", "aac", "-b:a", "192k", "-shortest"]
    ffmpeg_cmd += [
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(mp4_path),
    ]

    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    act_indices = {
        max(0, int(total_frames * 0.15)): "Act1 (15%)",
        total_frames // 2: "Act2 (50%)",
        min(total_frames - 1, int(total_frames * 0.85)): "Act3 (85%)",
    }
    story_pil_frames: list[Image.Image] = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                args=[
                    "--use-gl=angle",
                    "--use-angle=d3d11",
                    "--enable-webgl",
                    "--ignore-gpu-blocklist",
                ]
            )
            page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
            page.on("pageerror", lambda exc: js_errors.append(str(exc).splitlines()[0][:200]))
            page.on(
                "console",
                lambda msg: console_errors.append(msg.text[:200]) if msg.type == "error" else None,
            )
            page.add_init_script(VIRTUAL_CLOCK_INIT)
            page.goto(html_path.as_uri(), wait_until="load")
            page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
            page.wait_for_timeout(120)

            for i in range(total_frames):
                t_sec = i / float(fps)
                page.evaluate(
                    "([t, idx, f, dur]) => window.__bcStepFrame(t, idx, f, dur)",
                    [t_sec, i, fps, duration],
                )
                if js_errors:
                    break
                jpg_bytes = page.screenshot(
                    type="jpeg",
                    quality=94,
                    clip={"x": 0, "y": 0, "width": width, "height": height},
                )
                assert proc.stdin is not None
                proc.stdin.write(jpg_bytes)

                if i == total_frames // 2:
                    page.screenshot(path=str(thumb_path), clip={"x": 0, "y": 0, "width": width, "height": height})

                if i in act_indices:
                    story_pil_frames.append(Image.open(BytesIO(jpg_bytes)).convert("RGB"))
                    qa = audit_loaded_page(page, width, height, mode="poster", js_errors=[])
                    for iss in qa.get("issues", []):
                        if "SPARSE SVG" in iss or "CLIP-ART SVG" in iss or "LOW CONTRAST" in iss:
                            continue
                        tagged = f"[{act_indices[i]} @ {t_sec:.2f}s] {iss}"
                        if len(act_warnings) < 6:
                            act_warnings.append(tagged)

            browser.close()
    finally:
        if proc.stdin:
            proc.stdin.close()
        stderr_bytes = proc.stderr.read() if proc.stderr else b""
        ret = proc.wait(timeout=30)
        if wav_tmp and wav_tmp_owned and os.path.exists(wav_tmp):
            try:
                os.remove(wav_tmp)
            except Exception:
                pass

    if js_errors:
        print(f"JS RUNTIME ERROR during animation: {js_errors[0]}", file=sys.stderr)
        sys.exit(1)
    if ret != 0:
        err_txt = stderr_bytes.decode("utf-8", errors="replace").strip()
        print(f"FFmpeg encode failed (code {ret}): {err_txt}", file=sys.stderr)
        sys.exit(1)

    if story_pil_frames:
        scale_h = 540
        scale_w = max(1, int(round(width * (scale_h / height))))
        pad = 12
        sheet = Image.new("RGB", (scale_w * len(story_pil_frames) + pad * (len(story_pil_frames) - 1), scale_h), (12, 13, 18))
        for idx, im in enumerate(story_pil_frames):
            resized = im.resize((scale_w, scale_h), Image.Resampling.LANCZOS)
            sheet.paste(resized, (idx * (scale_w + pad), 0))
        sheet.save(str(story_path), "PNG")

    size_kb = mp4_path.stat().st_size / 1024.0
    rel_mp4 = mp4_path.relative_to(base).as_posix()
    rel_story = story_path.relative_to(base).as_posix()
    audio_note = f", audio={audio_mode}" if wav_tmp else ""
    print(
        f"OK: rendered {rel_mp4} ({total_frames} frames @ {fps}fps, {duration:g}s, {width}x{height}{audio_note}, {size_kb:.1f} KB) -> /gen/{rel_mp4}"
    )
    if act_warnings:
        print(f"REEL 3-ACT DOM QA WARNINGS ({len(act_warnings)} found — fix clipping/overlaps before delivery):")
        for w in act_warnings:
            print(f"  - {w}")
    else:
        print("REEL 3-ACT DOM QA PASS: 0 overlaps, 0 off-canvas clipping across Act 1 (15%), Act 2 (50%), Act 3 (85%)")
    print(f"3-Act Storyboard saved -> /gen/{rel_story} (run `python inspect_img.py {rel_story}` to visually verify all 3 acts!)")
    if console_errors:
        print(f"Console warnings: {console_errors[0]}")


if __name__ == "__main__":
    main()
