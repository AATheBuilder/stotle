"""Visual self-critique tool for Stotle using the already-loaded local vision model (Slot 2).

Usage:
    python inspect_img.py <image.png> ["optional specific focus question"]

Zero extra VRAM — sends a compact downscaled copy to http://127.0.0.1:18080/v1/chat/completions.
"""
import base64
import io
import json
import os
import pathlib
import sys
import urllib.request
from PIL import Image

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

DEFAULT_PROMPT = (
    "You are an experienced, fair art director checking a rendered graphic before it goes to the client. "
    "Judge only the ACTUAL pixels you see. Be accurate, not harsh: do not invent faults, and say so when it is good.\n"
    "If the picture is a row of small frames, it is a storyboard of a video: every frame has the same progress bar and "
    "brand name at the top on purpose, and small type is small only because the frames are thumbnails. Do not flag those.\n\n"
    "Your FIRST line must be exactly one of:\n"
    "VERDICT: SHIP\n"
    "VERDICT: FIX\n"
    "Say FIX only for a real defect a client would notice: text cut off by an edge or by another element, text that cannot be "
    "read against its background, a missing or broken picture, elements overlapping by accident, a layout that is plainly broken. "
    "Taste (a different colour, font, more texture, a bolder idea) is never a reason for FIX.\n\n"
    "Then:\n"
    "DEFECTS: on FIX, each defect in one line saying which frame or area and what is wrong; on SHIP write none.\n"
    "NOTES: at most 2 optional taste suggestions, one line each. These are optional and must not contradict the verdict."
)


def main() -> None:
    if len(sys.argv) < 2:
        print('Usage: python inspect_img.py <image.png> ["optional focus"]', file=sys.stderr)
        sys.exit(2)

    base = pathlib.Path(__file__).resolve().parent
    img_path = (base / sys.argv[1]).resolve()
    if not str(img_path).startswith(str(base)) or not img_path.exists():
        print(f"Error: image not found inside Generations: {sys.argv[1]}", file=sys.stderr)
        sys.exit(1)

    focus = " ".join(sys.argv[2:]).strip()
    prompt = f"{DEFAULT_PROMPT}\nFocus especially on: {focus}" if focus else DEFAULT_PROMPT

    # Downscale to max 896px on longest edge for fast vision prefill
    im = Image.open(img_path).convert("RGB")
    orig_size = im.size
    im.thumbnail((896, 896), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=88)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")

    # Optional API key support if api-key.txt is configured later
    headers = {"Content-Type": "application/json"}
    key_file = base.parent / "api-key.txt"
    if key_file.exists():
        for ln in key_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            ln = ln.strip()
            if ln and not ln.startswith("#") and ln != "REPLACE_WITH_YOUR_PASSWORD":
                headers["Authorization"] = f"Bearer {ln}"
                break

    # The router only accepts real model ids: use whichever model is loaded (it has the vision adapter).
    model_id = os.environ.get("LLAMA_MODEL_ID", "")
    if not model_id:
        try:
            with urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:18080/v1/models", headers=headers), timeout=10) as r:
                models = json.load(r).get("data", [])
            loaded = [m["id"] for m in models if (m.get("status") or {}).get("value") == "loaded"]
            model_id = loaded[0] if loaded else (models[0]["id"] if models else "")
        except Exception as e:
            print(f"Inspect error: cannot reach model server: {e}", file=sys.stderr)
            sys.exit(1)

    payload = {
        "model": model_id,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
                ],
            }
        ],
        "max_tokens": 1400,
        "temperature": 0.2,
        "reasoning_effort": "low",
        "chat_template_kwargs": {"reasoning_effort": "off"},
    }

    req = urllib.request.Request(
        "http://127.0.0.1:18080/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        msg = data["choices"][0]["message"]
        text = (msg.get("content") or msg.get("reasoning_content") or "").strip()
        print(f"=== Visual Critique: {img_path.name} ({orig_size[0]}x{orig_size[1]}) ===")
        print(text if text else "(No critique returned)")
    except Exception as e:
        print(f"Inspect error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
