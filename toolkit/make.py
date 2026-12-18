"""Make a finished design from a short spec with Stotle Studio (libs/studio.js).

    python make.py <spec.json> [name]

The spec's "kind" picks what you get (all files land in this folder, shown at /gen/<file>):
  post      -> <name>.png                        (plus <name>.html)
  carousel  -> <name>_1.png ... <name>_N.png + <name>_sheet.png (+ <name>.pdf with "pdf": true)
  reel      -> <name>.mp4 + <name>_storyboard.png + <name>_thumb.png
  logo      -> <name>.svg, <name>_dark.svg, <name>_mark.svg + <name>.png (presentation board)

It prints the /gen/ addresses and any CHECK lines: fix those in the spec and run it again.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import pathlib
import re
import subprocess
import sys
import time

from PIL import Image
from playwright.sync_api import sync_playwright

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = pathlib.Path(__file__).resolve().parent

PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>{title}</title>
<link rel="stylesheet" href="fonts/fonts.css"></head>
<body style="margin:0"><div id="studio"></div>
<script src="libs/studio.js"></script>
<script>Studio.render({spec});</script></body></html>"""


def find_ffmpeg() -> str:
    from render_video import find_ffmpeg as f
    return f()


def load_spec(arg: str) -> dict:
    p = (BASE / arg) if not pathlib.Path(arg).is_absolute() else pathlib.Path(arg)
    text = p.read_text(encoding="utf-8")
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        print(f"CHECK: {p.name} is not valid JSON ({e}). Fix it and run again.")
        sys.exit(1)


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")[:40] or "design"


def fix_paths(spec):
    """Pictures given as /gen/x.png or /uploads/x.jpg -> paths the page can load."""
    up = (BASE.parent / "data" / "uploads").as_uri()
    if isinstance(spec, dict):
        return {k: fix_paths(v) for k, v in spec.items()}
    if isinstance(spec, list):
        return [fix_paths(v) for v in spec]
    if isinstance(spec, str):
        if spec.startswith("/gen/"):
            return spec[1:]
        if spec.startswith("/uploads/"):
            return up + "/" + spec.split("/uploads/", 1)[1]
    return spec


def open_page(p, html: pathlib.Path, w: int, h: int, scale: float, capture: bool):
    browser = p.chromium.launch(args=["--use-gl=angle", "--use-angle=d3d11", "--enable-webgl", "--ignore-gpu-blocklist",
                                      "--allow-file-access-from-files"])
    page = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=scale)
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e).splitlines()[0][:200]))
    if capture:
        page.add_init_script("window.__STUDIO_CAPTURE = true;")
    page.goto(html.as_uri(), wait_until="load")
    page.wait_for_function("window.__studioReady === true", timeout=30000)
    return browser, page, errors


def checks(page, errors) -> list[str]:
    out = [f"CHECK: {m}" for m in page.evaluate("window.__studioIssues || []")]
    out += [f"CHECK: script error: {e}" for e in errors]
    return out


def make(spec: dict, name: str) -> None:
    kind = spec.get("kind") or ("reel" if spec.get("scenes") else "carousel" if spec.get("slides") else "post")
    spec = fix_paths(spec)
    html = BASE / f"{name}.html"
    html.write_text(PAGE.format(title=name, spec=json.dumps(spec, ensure_ascii=False)), encoding="utf-8")
    made: list[str] = []
    notes: list[str] = []
    t0 = time.time()
    with sync_playwright() as p:
        if kind == "post":
            browser, page, err = open_page(p, html, 1200, 1200, 1, False)
            w, h = page.evaluate("window.__studioSize")
            page.set_viewport_size({"width": w, "height": h})
            out = BASE / f"{name}.png"
            page.locator(".stage").first.screenshot(path=str(out))
            made.append(out.name); notes = checks(page, err); browser.close()
        elif kind == "carousel":
            browser, page, err = open_page(p, html, 1200, 1400, 1, False)
            stages = page.locator(".stage")
            n = stages.count()
            files = []
            for i in range(n):
                out = BASE / f"{name}_{i + 1}.png"
                stages.nth(i).screenshot(path=str(out)); files.append(out); made.append(out.name)
            notes = checks(page, err); browser.close()
            ims = [Image.open(f) for f in files]
            if ims:
                tw = 360; th = round(ims[0].height * tw / ims[0].width)
                sheet = Image.new("RGB", (tw * len(ims) + 20 * (len(ims) + 1), th + 40), "#ececec")
                for i, im in enumerate(ims):
                    sheet.paste(im.convert("RGB").resize((tw, th)), (20 + i * (tw + 20), 20))
                sheet.save(BASE / f"{name}_sheet.png"); made.append(f"{name}_sheet.png")
                if spec.get("pdf"):
                    rgb = [im.convert("RGB") for im in ims]
                    rgb[0].save(BASE / f"{name}.pdf", save_all=True, append_images=rgb[1:], resolution=144)
                    made.insert(0, f"{name}.pdf")
        elif kind == "reel":
            fmt = spec.get("size") or spec.get("format") or "9:16"
            w, h = {"9:16": (720, 1280), "16:9": (1280, 720), "1:1": (720, 720)}.get(fmt, (720, 1280))
            scale = 1.5
            fps = int(spec.get("fps") or 30)
            browser, page, err = open_page(p, html, w, h, scale, True)
            dur = float(page.evaluate("window.__studioDuration"))
            frames = int(math.ceil(dur * fps))
            out = BASE / f"{name}.mp4"
            cmd = [find_ffmpeg(), "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(fps), "-c:v", "mjpeg", "-i", "-"]
            audio_raw = spec.get("audio")
            audio = "none" if audio_raw is False else (str(audio_raw).strip() if audio_raw else "auto")
            wav = None
            wav_owned = False
            if audio and audio.lower() not in ("none", "off", "false", "silent"):
                from render_video import build_reel_audio
                tmp_aud = BASE / f"{name}_audio.mp3"
                res_aud = build_reel_audio(str(tmp_aud), dur, audio, theme=str(spec.get("theme") or ""))
                if res_aud:
                    wav = Path(res_aud)
                    wav_owned = wav.parent == BASE and wav.name.startswith(f"{name}_audio.")
                    fade_st = max(0.0, dur - 0.55)
                    cmd += ["-i", str(wav), "-af", f"afade=t=out:st={fade_st:.3f}:d=0.55:curve=qsin", "-c:a", "aac", "-b:a", "192k", "-shortest"]
            cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "medium", "-movflags", "+faststart", str(out)]
            ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
            scenes = page.evaluate("window.__studioScenes || []")
            picks = {}
            for j, (a, b, _ty) in enumerate(scenes):
                picks[min(frames - 1, int((a + max(0.0, min(b - a - 0.4, (b - a) * 0.8))) * fps))] = j
            keep = {}
            for f in range(frames):
                t = f / fps
                page.evaluate(f"window.__studioFrame({t})")
                jpg = page.screenshot(type="jpeg", quality=92)
                ff.stdin.write(jpg)
                if f in picks:
                    keep[picks[f]] = jpg
            ff.stdin.close(); ff.wait()
            notes = checks(page, err); browser.close()
            if wav and wav_owned and wav.exists():
                wav.unlink()
            from io import BytesIO
            ims = [Image.open(BytesIO(keep[k])) for k in sorted(keep)]
            if ims:
                tw = 312; th = round(ims[0].height * tw / ims[0].width)
                sheet = Image.new("RGB", (tw * len(ims) + 12 * (len(ims) - 1), th), "#111")
                for i, im in enumerate(ims):
                    sheet.paste(im.convert("RGB").resize((tw, th)), (i * (tw + 12), 0))
                sheet.save(BASE / f"{name}_storyboard.png")
                ims[0].save(BASE / f"{name}_thumb.png")
                made += [out.name, f"{name}_storyboard.png", f"{name}_thumb.png"]
            else:
                made.append(out.name)
            notes.insert(0, f"INFO: {dur:.1f} s at {fps} fps, {w * scale:.0f}x{h * scale:.0f}")
        elif kind == "logo":
            browser, page, err = open_page(p, html, 1600, 1000, 1, False)
            svgs = page.evaluate("window.__studioLogoSVG")
            for k, suffix in (("light", ""), ("dark", "_dark"), ("mark", "_mark")):
                (BASE / f"{name}{suffix}.svg").write_text(svgs[k], encoding="utf-8"); made.append(f"{name}{suffix}.svg")
            page.wait_for_timeout(400)
            out = BASE / f"{name}.png"
            page.locator(".stage").first.screenshot(path=str(out)); made.insert(0, out.name)
            notes = checks(page, err); browser.close()
        else:
            print(f'CHECK: unknown kind "{kind}": use post, carousel, reel or logo'); sys.exit(1)
    made.append(html.name)
    print(f"OK: made {kind} in {time.time() - t0:.0f} s")
    for m in made:
        print(f"  /gen/{m}")
    for n in notes:
        print(n)
    if not any(n.startswith("CHECK") for n in notes):
        print("CHECK: none. Show it to the user.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(2)
    sp = load_spec(sys.argv[1])
    nm = slug(sys.argv[2] if len(sys.argv) > 2 else pathlib.Path(sys.argv[1]).stem)
    make(sp, nm)
