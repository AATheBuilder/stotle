#!/usr/bin/env python3
"""
Stotle voice sidecar (127.0.0.1:8072)
- TTS Primary: Local Kokoro-82M ONNX int8 on CPU (~250ms, 100% offline, 0 VPN lag, 0 GPU VRAM)
- TTS, only if switched on: Microsoft's online voices (edge-tts). Off by default, because the spoken text leaves
  the PC; set "online_voice": true in data/settings.json or STOTLE_ONLINE_VOICE=1 to allow it.
- STT: Local OpenAI Whisper (tiny.en on CPU — ~300ms, 0 GPU VRAM)
- Exposed locally on 127.0.0.1:8091 and over Tailscale HTTPS :8443 at /bc-voice/*
"""

import asyncio
import io
import os
import re
import socket
import subprocess
import sys
import time
import wave
import aiohttp
import numpy as np
from aiohttp import web

if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

# Force IPv4 on outgoing aiohttp TCPConnector so an IPv4-only VPN never incurs a 5s IPv6 timeout
_orig_tcp_init = aiohttp.TCPConnector.__init__
def _ipv4_tcp_init(self, *args, **kwargs):
    kwargs.setdefault("family", socket.AF_INET)
    _orig_tcp_init(self, *args, **kwargs)
aiohttp.TCPConnector.__init__ = _ipv4_tcp_init

def _setting(key: str):
    try:
        import json
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        return json.load(open(os.path.join(root, "data", "settings.json"), encoding="utf-8")).get(key)
    except Exception:
        return None


# The online voice sends the text to be spoken to Microsoft, so it is used only when the user switched it on.
ONLINE_VOICE = os.environ.get("STOTLE_ONLINE_VOICE", "").lower() in ("1", "true", "yes") or _setting("online_voice") is True
NO_VOICE = ("No local voice is installed, so Stotle stays silent. Put kokoro-v1.0.int8.onnx and voices-v1.0.bin in "
            "data/models_voice (see the README), or allow the online voice with \"online_voice\": true in data/settings.json.")


def _voice_dir() -> str:
    """Folder that holds models_voice/ (optional Kokoro files): BC_VOICE_DIR, else "voice_dir" in data/settings.json, else data/."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if os.environ.get("BC_VOICE_DIR"):
        return os.environ["BC_VOICE_DIR"]
    try:
        import json
        v = json.load(open(os.path.join(root, "data", "settings.json"), encoding="utf-8")).get("voice_dir")
        if v:
            return v
    except Exception:
        pass
    return os.path.join(root, "data")


ROOT_DIR = _voice_dir()
HOST = "127.0.0.1"
PORT = int(os.environ.get("BC_VOICE_PORT", "8072"))
WHISPER_MODEL_NAME = os.environ.get("BC_WHISPER_MODEL", "base.en")
FASTER_WHISPER_MODEL_NAME = os.environ.get("BC_FASTER_WHISPER_MODEL", "distil-small.en")

VOICES = {
    "ava": {"kokoro": "af_heart", "lang": "en-us", "edge": "en-US-AvaMultilingualNeural", "label": "Ava (Warm Studio)"},
    "sonia": {"kokoro": "bf_emma", "lang": "en-gb", "edge": "en-GB-SoniaNeural", "label": "Sonia (British Concierge)"},
    "andrew": {"kokoro": "am_michael", "lang": "en-us", "edge": "en-US-AndrewMultilingualNeural", "label": "Andrew (Natural Studio)"},
    "ryan": {"kokoro": "bm_george", "lang": "en-gb", "edge": "en-GB-RyanNeural", "label": "Ryan (British Refined)"},
    "aria": {"kokoro": "af_bella", "lang": "en-us", "edge": "en-US-AriaNeural", "label": "Aria (Crisp Expressive)"},
}

HALLUCINATION_PHRASES = {
    "thank you",
    "thank you.",
    "thanks for watching",
    "thanks for watching.",
    "thank you for watching",
    "thank you for watching.",
    "you",
    "bye.",
    "subtitles by the amara.org community",
}

# 1. Load & JIT-warm Local Kokoro-82M ONNX Neural TTS (0 GPU VRAM)
KOKORO_ENGINE = None
TTS_LOCK = asyncio.Lock()
try:
    from kokoro_onnx import Kokoro
    onnx_path = os.path.join(ROOT_DIR, "models_voice", "kokoro-v1.0.int8.onnx")
    voices_path = os.path.join(ROOT_DIR, "models_voice", "voices-v1.0.bin")
    if os.path.exists(onnx_path) and os.path.exists(voices_path):
        t_k = time.time()
        import onnxruntime as _ort
        _so = _ort.SessionOptions()
        _so.intra_op_num_threads = 10
        KOKORO_ENGINE = Kokoro.from_session(_ort.InferenceSession(onnx_path, _so, providers=["CPUExecutionProvider"]), voices_path)
        try:
            from phonemizer.backend import EspeakBackend
            _ESPEAK = {}

            def _fast_phonemize(self, text, lang="en-us", norm=True):
                if norm:
                    text = self.normalize_text(text)
                be = _ESPEAK.get(lang)
                if be is None:
                    be = _ESPEAK[lang] = EspeakBackend(lang, preserve_punctuation=True, with_stress=True)
                ph = be.phonemize([text], strip=True)[0]
                return "".join(c for c in ph if c in self.vocab).strip()

            KOKORO_ENGINE.tokenizer.phonemize = _fast_phonemize.__get__(KOKORO_ENGINE.tokenizer)
        except Exception as _exc:
            print(f"[Stotle Voice] fast phonemizer unavailable ({_exc})", flush=True)
        # Warm ONNX Runtime graph so the very first spoken clause has 0 cold-JIT lag
        KOKORO_ENGINE.create("Ready.", voice="af_heart", speed=1.08, lang="en-us")
        print(f"[Stotle Voice] Kokoro-82M local neural TTS ready in {time.time() - t_k:.2f}s.", flush=True)
except Exception as exc:
    print(f"[Stotle Voice] Kokoro unavailable ({exc}).", flush=True)
if KOKORO_ENGINE is None:
    print("[Stotle Voice] " + ("Using the online voice (switched on in settings)." if ONLINE_VOICE else NO_VOICE), flush=True)

# 2. Load Local Faster-Whisper CTranslate2 int8 CPU STT (0 GPU VRAM), with OpenAI Whisper fallback
t_load = time.time()
FASTER_WHISPER = None
WHISPER_MODEL = None
_FAST_OPTS = None
STT_ENGINE_LABEL = f"whisper-{WHISPER_MODEL_NAME}"
try:
    from faster_whisper import WhisperModel as _FasterWhisperModel
    for _cand_model in (FASTER_WHISPER_MODEL_NAME, "small.en"):
        try:
            FASTER_WHISPER = _FasterWhisperModel(_cand_model, device="cpu", compute_type="int8", cpu_threads=10)
            # Warm CTranslate2 int8 graph so first spoken turn has 0 cold lag
            list(FASTER_WHISPER.transcribe(np.zeros(16000, np.float32), language="en", beam_size=1, without_timestamps=True)[0])
            STT_ENGINE_LABEL = f"faster-whisper-{_cand_model}-int8"
            print(f"[Stotle Voice] Faster-Whisper '{_cand_model}' (int8 CPU) ready in {time.time() - t_load:.2f}s.", flush=True)
            break
        except Exception as _fw_exc:
            print(f"[Stotle Voice] Faster-Whisper '{_cand_model}' load skipped ({_fw_exc})", flush=True)
            FASTER_WHISPER = None
except Exception as _exc:
    print(f"[Stotle Voice] faster-whisper unavailable ({_exc}), falling back to openai-whisper.", flush=True)

if FASTER_WHISPER is None:
    try:
        import torch as _torch
        _torch.set_num_threads(12)
    except Exception:
        pass
    import whisper          # only needed when faster-whisper is not installed
    WHISPER_MODEL = whisper.load_model(WHISPER_MODEL_NAME, device="cpu")
    _FAST_OPTS = whisper.DecodingOptions(language="en", fp16=False, without_timestamps=True, prompt="Hi Stotle.")
    try:
        whisper.decode(WHISPER_MODEL, whisper.log_mel_spectrogram(whisper.pad_or_trim(np.zeros(16000, np.float32)), WHISPER_MODEL.dims.n_mels), _FAST_OPTS)
    except Exception:
        pass
    print(f"[Stotle Voice] Whisper '{WHISPER_MODEL_NAME}' fallback ready in {time.time() - t_load:.2f}s.", flush=True)

STT_LOCK = asyncio.Lock()


def sanitize_for_speech(text: str) -> str:
    """Clean markdown, code blocks, and URLs so TTS sounds like a natural human call."""
    if not text:
        return ""
    s = text
    s = re.sub(r"```[\s\S]*?```", " I've added that code to the chat. ", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    s = re.sub(r"https?://\S+", " link in chat ", s)
    s = re.sub(r"`([^`]+)`", r"\1", s)
    s = re.sub(r"[*_~#|>]+", " ", s)
    s = re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\u2728\u2726\u25C7]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def samples_to_wav_bytes(samples: np.ndarray, sample_rate: int) -> bytes:
    pcm16 = np.clip(samples * 32767.0, -32768.0, 32767.0).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm16.tobytes())
    return buf.getvalue()


def synthesize_kokoro_sync(clean_text: str, voice_cfg: dict, speed: float) -> bytes:
    samples, sr = KOKORO_ENGINE.create(
        clean_text,
        voice=voice_cfg["kokoro"],
        speed=speed,
        lang=voice_cfg["lang"],
    )
    return samples_to_wav_bytes(samples, sr)


def decode_audio_to_f32_16k(raw_bytes: bytes) -> np.ndarray:
    proc = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-loglevel",
            "error",
            "-i",
            "pipe:0",
            "-f",
            "s16le",
            "-ac",
            "1",
            "-ar",
            "16000",
            "pipe:1",
        ],
        input=raw_bytes,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=15,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if proc.returncode != 0 or not proc.stdout:
        return np.zeros(0, dtype=np.float32)
    pcm16 = np.frombuffer(proc.stdout, dtype=np.int16)
    return pcm16.astype(np.float32) / 32768.0


def run_whisper_sync(raw_bytes: bytes) -> str:
    audio = decode_audio_to_f32_16k(raw_bytes)
    if audio.size < 3200:
        return ""
    rms = float(np.sqrt(np.mean(np.square(audio))))
    peak = float(np.max(np.abs(audio)))
    if rms < 0.0035 or peak < 0.02:
        return ""

    if FASTER_WHISPER is not None:
        segs, _info = FASTER_WHISPER.transcribe(
            audio,
            language="en",
            beam_size=2,
            best_of=1,
            temperature=0.0,
            condition_on_previous_text=False,
            without_timestamps=True,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 350},
            no_speech_threshold=0.55,
        )
        txt = " ".join(s.text.strip() for s in segs if s.text).strip()
    else:
        result = WHISPER_MODEL.transcribe(
            audio,
            language="en",
            fp16=False,
            condition_on_previous_text=False,
            temperature=0.0,
            no_speech_threshold=0.55,
        )
        txt = (result.get("text") or "").strip()

    if txt.lower().strip(" .!?") in HALLUCINATION_PHRASES and rms < 0.012:
        return ""
    return txt


@web.middleware
async def cors_middleware(request: web.Request, handler):
    origin = request.headers.get("Origin", "*")
    headers = {
        "Access-Control-Allow-Origin": origin if origin != "null" else "*",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type, Authorization",
        "Access-Control-Max-Age": "86400",
    }
    if request.method == "OPTIONS":
        return web.Response(status=204, headers=headers)
    try:
        resp = await handler(request)
    except web.HTTPException as ex:
        if not getattr(ex, "prepared", False):
            ex.headers.update(headers)
        raise
    except Exception as exc:
        return web.json_response({"error": str(exc)}, status=500, headers=headers)
    if not getattr(resp, "prepared", False):
        resp.headers.update(headers)
    return resp


async def handle_health(request: web.Request):
    return web.json_response(
        {
            "status": "ok",
            "stt": STT_ENGINE_LABEL,
            "tts": "kokoro-82m-local" if KOKORO_ENGINE else ("edge-neural" if ONLINE_VOICE else "off"),
            "tts_note": "" if (KOKORO_ENGINE or ONLINE_VOICE) else NO_VOICE,
            "voices": [{"key": k, "label": v["label"]} for k, v in VOICES.items()],
        }
    )


async def handle_stt(request: web.Request):
    t0 = time.time()
    content_type = request.headers.get("Content-Type", "")
    if "multipart/" in content_type:
        reader = await request.multipart()
        part = await reader.next()
        raw_bytes = await part.read(decode=False) if part else b""
    else:
        raw_bytes = await request.read()

    if not raw_bytes or len(raw_bytes) < 200:
        return web.json_response({"text": "", "ms": 0})

    async with STT_LOCK:
        text = await asyncio.to_thread(run_whisper_sync, raw_bytes)

    elapsed_ms = int((time.time() - t0) * 1000)
    return web.json_response({"text": text, "ms": elapsed_ms})


def fast_stt_sync(audio: np.ndarray) -> dict:
    """Raw 16 kHz mono audio (a few seconds) -> text, in ~0.12-0.2 s via CTranslate2 int8 (or Whisper fallback)."""
    if audio.size < 4000:
        return {"text": ""}
    rms = float(np.sqrt(np.mean(np.square(audio))))
    if rms < 0.003:
        return {"text": ""}
    audio = audio[: 16000 * 30]
    if FASTER_WHISPER is not None:
        segs, _info = FASTER_WHISPER.transcribe(
            audio,
            language="en",
            beam_size=1,
            temperature=0.0,
            condition_on_previous_text=False,
            without_timestamps=True,
            vad_filter=False,
            initial_prompt="Hi Stotle.",
            no_speech_threshold=0.6,
        )
        seg_list = list(segs)
        txt = " ".join(s.text.strip() for s in seg_list if s.text).strip()
        no_sp = max((float(getattr(s, "no_speech_prob", 0.0)) for s in seg_list), default=0.0)
        avg_lp = min((float(getattr(s, "avg_logprob", 0.0)) for s in seg_list), default=0.0)
        if no_sp > 0.6 and avg_lp < -0.8:
            txt = ""
    else:
        mel = whisper.log_mel_spectrogram(whisper.pad_or_trim(audio), WHISPER_MODEL.dims.n_mels)
        r = whisper.decode(WHISPER_MODEL, mel, _FAST_OPTS)
        txt = (r.text or "").strip()
        no_sp = float(r.no_speech_prob)
        if no_sp > 0.6 and r.avg_logprob < -0.8:
            txt = ""
    if txt.lower().strip(" .!?") in {h.strip(".") for h in HALLUCINATION_PHRASES} and rms < 0.02:
        txt = ""
    return {"text": txt, "no_speech": round(no_sp, 3)}


async def handle_stt_pcm(request: web.Request):
    raw = await request.read()
    audio = np.frombuffer(raw[: len(raw) // 2 * 2], dtype=np.int16).astype(np.float32) / 32768.0
    t0 = time.time()
    async with STT_LOCK:
        out = await asyncio.to_thread(fast_stt_sync, audio)
    out["ms"] = int((time.time() - t0) * 1000)
    return web.json_response(out)


async def handle_tts(request: web.Request):
    if request.method == "POST":
        data = await request.json()
    else:
        data = dict(request.query)

    raw_text = (data.get("text") or "").strip()
    voice_key = (data.get("voice") or "ava").lower()
    clean_text = sanitize_for_speech(raw_text)
    if not clean_text:
        return web.Response(status=204)

    voice_cfg = VOICES.get(voice_key, VOICES["ava"])

    # Fast Path: 100% Local Kokoro-82M ONNX (~200-350ms, 0 VPN lag!)
    if KOKORO_ENGINE is not None:
        async with TTS_LOCK:
            wav_bytes = await asyncio.to_thread(synthesize_kokoro_sync, clean_text, voice_cfg, 1.08)
        return web.Response(
            body=wav_bytes,
            content_type="audio/wav",
            headers={"Cache-Control": "no-store"},
        )

    # Online voice: only when the user switched it on (the text goes to Microsoft)
    if not ONLINE_VOICE:
        return web.json_response({"error": {"message": NO_VOICE}}, status=503)
    try:
        import edge_tts
    except ImportError:
        return web.json_response({"error": {"message": "The online voice needs the edge-tts package: pip install edge-tts"}}, status=503)
    rate = data.get("rate") or "+10%"
    communicate = edge_tts.Communicate(clean_text, voice_cfg["edge"], rate=rate)
    mp3_chunks = bytearray()
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio" and chunk.get("data"):
            mp3_chunks.extend(chunk["data"])
    if not mp3_chunks:
        return web.Response(status=204)
    return web.Response(
        body=bytes(mp3_chunks),
        content_type="audio/mpeg",
        headers={"Cache-Control": "no-store"},
    )


def create_app() -> web.Application:
    app = web.Application(middlewares=[cors_middleware], client_max_size=25 * 1024 * 1024)
    for prefix in ("", "/bc-voice"):
        app.router.add_get(f"{prefix}/health", handle_health)
        app.router.add_post(f"{prefix}/stt", handle_stt)
        app.router.add_post(f"{prefix}/stt_pcm", handle_stt_pcm)
        app.router.add_post(f"{prefix}/tts", handle_tts)
        app.router.add_get(f"{prefix}/tts", handle_tts)
    return app


if __name__ == "__main__":
    print(f"[Stotle Voice] Listening on http://{HOST}:{PORT}", flush=True)
    web.run_app(create_app(), host=HOST, port=PORT, print=None)
