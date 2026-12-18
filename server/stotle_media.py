#!/usr/bin/env python3
"""
Stotle media bridge: a local OpenAI-compatible image, video and music server (127.0.0.1:8071)
Backed by ComfyUI on RTX 5090 Blackwell (127.0.0.1:8188)

Models:
- z-image-turbo      : Comfy-Org/Z-Image-Turbo NVFP4 (8 steps, ~2s, fast photorealism and text)
- krea-2-turbo       : Comfy-Org/Krea-2 Turbo NVFP4 (8 steps, ~3-4s, flagship studio quality & edits)
- qwen-image-2.1     : Comfy-Org/Qwen-Image 2.1 Turbo int8 (8 steps, ~5s, most lifelike photos; Qwen Research licence)

Endpoints:
- GET  /health
- GET  /v1/models
- POST /v1/images/generations
- POST /v1/images/edits
- GET  /v1/images/files/{filename}

A file named stotle_media_addons.py beside this one, if present, is loaded at the end: it can add
models, routes and steps of its own through the EXTRA_* tables and HOOKS below.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import io
import json
import os
import random
import re
import subprocess
import sys
import time
import urllib.parse
import uuid
from pathlib import Path

# Disable Windows TransmitFile() in aiohttp FileResponse (Windows Client limits
# concurrent TransmitFile calls to 2 system-wide and deadlocks on media streams).
os.environ.setdefault("AIOHTTP_NOSENDFILE", "1")

import aiohttp
from aiohttp import web
import stotle_music_intel as music_intel
import stotle_audio_qc as audio_qc

if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

HOST = os.environ.get("BC_IMAGE_HOST", "127.0.0.1")
PORT = int(os.environ.get("BC_IMAGE_PORT", "8071"))
COMFY_URL = os.environ.get("COMFY_URL", "http://127.0.0.1:8188")
LLAMA_BASE_URL = os.environ.get("LLAMA_BASE_URL", "http://127.0.0.1:8070")
LLAMA_VISION_URL = os.environ.get("LLAMA_VISION_URL", f"{LLAMA_BASE_URL}/v1/chat/completions")
LLAMA_MODEL_ID = os.environ.get("LLAMA_MODEL_ID", "stotle")
_LAST_YIELDED_MODEL_ID = LLAMA_MODEL_ID
LLM_SWITCHING = False
LTX25_UNET = os.environ.get("BC_LTX25_UNET", "ltx-2.5-22b-distilled-transformer-nvfp4-comfy-v2.safetensors")
LTX25_CLIP = os.environ.get("BC_LTX25_CLIP", "gemma4-12b-with-proj-ltx-2.5-nvfp4.safetensors")
LTX25_VIDEO_VAE = os.environ.get("BC_LTX25_VIDEO_VAE", "ltx-2.5-video-vae-bf16.safetensors")
LTX25_AUDIO_VAE = os.environ.get("BC_LTX25_AUDIO_VAE", "ltx-2.5-audio-vae-bf16.safetensors")
LTX25_UPSCALER = os.environ.get("BC_LTX25_UPSCALER", "ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors")
DEFAULT_VIDEO_MODEL = os.environ.get("BC_DEFAULT_VIDEO_MODEL", "ltx-2.5-nvfp4")
MUSIC_CHECKPOINT = os.environ.get("BC_MUSIC_CHECKPOINT", "ace_step_1.5_turbo_aio.safetensors")
COMFY_WS = COMFY_URL.replace("http://", "ws://").replace("https://", "wss://")
COMFY_DIR = Path(os.environ.get("COMFY_DIR", r"C:\ComfyUI"))
GEN_DIR = Path(os.environ.get("BC_GEN_DIR", str(Path(__file__).resolve().parent.parent / "data" / "media")))
OUTPUT_CACHE_DIR = COMFY_DIR / "output" / "api_bridge"
OUTPUT_CACHE_DIR.mkdir(parents=True, exist_ok=True)
GEN_DIR.mkdir(parents=True, exist_ok=True)
DEFAULT_MODEL = os.environ.get("BC_DEFAULT_IMAGE_MODEL", "z-image-turbo")

# Tables a local add-on file can fill in (see the note at the top). All are empty in the plain install.
EXTRA_T2I: dict = {}               # image model id -> workflow builder(prompt, negative, width, height, batch, steps, seed)
EXTRA_EDIT: dict = {}              # image model id -> (edit workflow builder, label)
EXTRA_MODEL_RESOLVERS: list = []   # functions(name) -> image model id or None
EXTRA_VIDEO: dict = {}             # video model id -> {"missing", "plan", "build", "motion"}
EXTRA_VIDEO_ALIASES: dict = {}     # name -> video model id
EXTRA_ROUTES: list = []            # (method, path, handler)
HOOKS: dict = {}                   # named steps inside the handlers
MOTION_DIRECTOR = "an elite film director"
GEN_LOCK = asyncio.Lock()

MODEL_CATALOG = {
    "z-image-turbo": {
        "id": "z-image-turbo",
        "description": "Z-Image-Turbo NVFP4 (8-step ultra-fast photorealism & text)",
        "default_steps": 8,
    },
    "krea-2-turbo": {
        "id": "krea-2-turbo",
        "description": "Krea-2 Turbo NVFP4 (8-step flagship 2026 studio quality, lighting & image editing)",
        "default_steps": 8,
    },
    "qwen-image-2.1": {
        "id": "qwen-image-2.1",
        "description": "Qwen-Image 2.1 Turbo int8 (8-step most lifelike photorealism: people, places, natural light)",
        "default_steps": 8,
    },
}

MODEL_ALIASES = {
    "": DEFAULT_MODEL,
    "auto": DEFAULT_MODEL,
    "default": DEFAULT_MODEL,
    "z-image": "z-image-turbo",
    "z_image_turbo": "z-image-turbo",
    "gpt-image-1": "z-image-turbo",
    "dall-e-2": "z-image-turbo",
    "flux": "krea-2-turbo",
    "krea": "krea-2-turbo",
    "krea2": "krea-2-turbo",
    "krea-2": "krea-2-turbo",
    "dall-e-3": "krea-2-turbo",
    "hd": "krea-2-turbo",
    "qwen": "qwen-image-2.1",
    "qwen-image": "qwen-image-2.1",
    "qwen-image-2.1-turbo": "qwen-image-2.1",
    "photo": "qwen-image-2.1",
}


def resolve_model(name: str | None) -> str:
    if not name:
        return DEFAULT_MODEL
    key = name.strip().lower()
    if key in MODEL_CATALOG:
        return key
    if key in MODEL_ALIASES:
        return MODEL_ALIASES[key]
    if "krea" in key:
        return "krea-2-turbo"
    if "qwen" in key:
        return "qwen-image-2.1"
    for fn in EXTRA_MODEL_RESOLVERS:
        hit = fn(key)
        if hit:
            return hit
    return DEFAULT_MODEL


def parse_size(size_str: str | None) -> tuple[int, int]:
    if not size_str or size_str.strip().lower() in ("auto", ""):
        return 1024, 1024
    s = size_str.strip().lower()
    if s == "landscape":
        return 1344, 768
    if s == "portrait":
        return 832, 1216
    if "x" in s:
        try:
            w_s, h_s = s.split("x", 1)
            w = max(256, min(2048, (int(w_s) // 16) * 16))
            h = max(256, min(2048, (int(h_s) // 16) * 16))
            return w, h
        except ValueError:
            pass
    return 1024, 1024


async def ensure_comfyui_running() -> None:
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{COMFY_URL}/system_stats", timeout=aiohttp.ClientTimeout(total=2)) as resp:
                if resp.status == 200:
                    return
    except Exception:
        pass

    # ComfyUI's logger needs real stdout/stderr streams; pythonw supplies None.
    py_exe = COMFY_DIR / ".venv" / "Scripts" / "python.exe"
    main_py = COMFY_DIR / "main.py"
    process = None
    log_path = Path(__file__).resolve().parent / "logs" / "comfyui-startup.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    if py_exe.exists() and main_py.exists():
        with log_path.open("ab") as log:
            process = subprocess.Popen(
                [
                    str(py_exe),
                    "-u",
                    "-s",
                    str(main_py),
                    "--listen",
                    "0.0.0.0",
                    "--port",
                    "8188",
                    "--disable-auto-launch",
                    "--reserve-vram",
                    "1.2",
                    # fp8 matmul + SageAttention: Wan 2.2 4.5s 131s -> 60s on the 5090 Laptop (Dec 2026 bench)
                    "--fast",
                    "--use-sage-attention",
                ],
                cwd=str(COMFY_DIR),
                env={**os.environ, "AIOHTTP_NOSENDFILE": "1"},
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                stdout=log,
                stderr=subprocess.STDOUT,
            )
    else:
        raise RuntimeError(f"ComfyUI installation missing: {py_exe} or {main_py}")

    for _ in range(90):
        await asyncio.sleep(1.0)
        if process.poll() is not None:
            raise RuntimeError(f"ComfyUI exited during startup (code {process.returncode}). See {log_path}")
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{COMFY_URL}/system_stats", timeout=aiohttp.ClientTimeout(total=2)) as resp:
                    if resp.status == 200:
                        return
        except Exception:
            continue
    raise RuntimeError("ComfyUI backend (:8188) did not become ready within 90 seconds.")


def build_t2i_workflow(
    model_id: str,
    prompt: str,
    negative_prompt: str,
    width: int,
    height: int,
    batch_size: int,
    steps: int | None,
    seed: int,
) -> dict:
    if model_id == "krea-2-turbo":
        run_steps = steps if (steps and 1 <= steps <= 20) else 8
        return {
            "1": {
                "class_type": "UNETLoader",
                "inputs": {"unet_name": "krea2_turbo_nvfp4.safetensors", "weight_dtype": "default"},
            },
            "2": {
                "class_type": "CLIPLoader",
                "inputs": {"clip_name": "qwen3vl_4b_int8_convrot.safetensors", "type": "krea2"},
            },
            "3": {
                "class_type": "VAELoader",
                "inputs": {"vae_name": "qwen_image_vae.safetensors"},
            },
            "4": {
                "class_type": "CLIPTextEncode",
                "inputs": {"text": prompt, "clip": ["2", 0]},
            },
            "5": {
                "class_type": "ConditioningZeroOut",
                "inputs": {"conditioning": ["4", 0]},
            },
            "6": {
                "class_type": "EmptySD3LatentImage",
                "inputs": {"width": width, "height": height, "batch_size": batch_size},
            },
            "7": {
                "class_type": "KSampler",
                "inputs": {
                    "seed": seed,
                    "steps": run_steps,
                    "cfg": 1.0,
                    "sampler_name": "euler",
                    "scheduler": "simple",
                    "denoise": 1.0,
                    "model": ["1", 0],
                    "positive": ["4", 0],
                    "negative": ["5", 0],
                    "latent_image": ["6", 0],
                },
            },
            "8": {
                "class_type": "VAEDecode",
                "inputs": {"samples": ["7", 0], "vae": ["3", 0]},
            },
            "9": {
                "class_type": "SaveImage",
                "inputs": {"filename_prefix": "bc_krea2", "images": ["8", 0]},
            },
        }

    if model_id == "qwen-image-2.1":
        run_steps = steps if (steps and 1 <= steps <= 20) else 8
        return {
            "1": {
                "class_type": "UNETLoader",
                "inputs": {"unet_name": "qwen_image_2.1_turbo_int8_convrot.safetensors", "weight_dtype": "default"},
            },
            "2": {
                "class_type": "CLIPLoader",
                "inputs": {"clip_name": "qwen3vl_8b_int8_convrot.safetensors", "type": "qwen_image"},
            },
            "3": {
                "class_type": "VAELoader",
                "inputs": {"vae_name": "qwen_image_2.1_vae_bf16.safetensors"},
            },
            "4": {   # outputs: positive, negative
                "class_type": "TextEncodeQwenImage21",
                "inputs": {"clip": ["2", 0], "prompt": prompt, "negative_prompt": "", "resolution": 1024},
            },
            "6": {   # this model works in steps of 32 pixels
                "class_type": "EmptySD3LatentImage",
                "inputs": {"width": max(256, width // 32 * 32), "height": max(256, height // 32 * 32), "batch_size": batch_size},
            },
            "7": {
                "class_type": "KSampler",
                "inputs": {
                    "seed": seed,
                    "steps": run_steps,
                    "cfg": 1.0,
                    "sampler_name": "euler",
                    "scheduler": "simple",
                    "denoise": 1.0,
                    "model": ["1", 0],
                    "positive": ["4", 0],
                    "negative": ["4", 1],
                    "latent_image": ["6", 0],
                },
            },
            "8": {
                "class_type": "VAEDecode",
                "inputs": {"samples": ["7", 0], "vae": ["3", 0]},
            },
            "9": {
                "class_type": "SaveImage",
                "inputs": {"filename_prefix": "bc_qwen21", "images": ["8", 0]},
            },
        }

    if model_id in EXTRA_T2I:
        return EXTRA_T2I[model_id](prompt, negative_prompt, width, height, batch_size, steps, seed)

    # Default: z-image-turbo (NVFP4)
    run_steps = steps if (steps and 1 <= steps <= 20) else 8
    return {
        "1": {
            "class_type": "UNETLoader",
            "inputs": {"unet_name": "z_image_turbo_nvfp4.safetensors", "weight_dtype": "default"},
        },
        "2": {
            "class_type": "CLIPLoader",
            "inputs": {"clip_name": "qwen_3_4b_fp4_mixed.safetensors", "type": "lumina2"},
        },
        "3": {
            "class_type": "VAELoader",
            "inputs": {"vae_name": "ae.safetensors"},
        },
        "4": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": prompt, "clip": ["2", 0]},
        },
        "5": {
            "class_type": "ConditioningZeroOut",
            "inputs": {"conditioning": ["4", 0]},
        },
        "6": {
            "class_type": "EmptySD3LatentImage",
            "inputs": {"width": width, "height": height, "batch_size": batch_size},
        },
        "7": {
            "class_type": "KSampler",
            "inputs": {
                "seed": seed,
                "steps": run_steps,
                "cfg": 1.0,
                "sampler_name": "euler",
                "scheduler": "simple",
                "denoise": 1.0,
                "model": ["1", 0],
                "positive": ["4", 0],
                "negative": ["5", 0],
                "latent_image": ["6", 0],
            },
        },
        "8": {
            "class_type": "VAEDecode",
            "inputs": {"samples": ["7", 0], "vae": ["3", 0]},
        },
        "9": {
            "class_type": "SaveImage",
            "inputs": {"filename_prefix": "bc_zimage", "images": ["8", 0]},
        },
    }


def build_edit_workflow(
    uploaded_image_name: str,
    prompt: str,
    width: int,
    height: int,
    batch_size: int,
    steps: int | None,
    seed: int,
    *,
    include_vae_ref: bool = True,
) -> dict:
    run_steps = steps if (steps and 1 <= steps <= 20) else 8
    te_inputs: dict = {"clip": ["2", 0], "prompt": prompt, "image": ["4", 0]}
    if include_vae_ref:
        te_inputs["vae"] = ["3", 0]
    return {
        "1": {
            "class_type": "UNETLoader",
            "inputs": {"unet_name": "krea2_turbo_nvfp4.safetensors", "weight_dtype": "default"},
        },
        "2": {
            "class_type": "CLIPLoader",
            "inputs": {"clip_name": "qwen3vl_4b_int8_convrot.safetensors", "type": "krea2"},
        },
        "3": {
            "class_type": "VAELoader",
            "inputs": {"vae_name": "qwen_image_vae.safetensors"},
        },
        "4": {
            "class_type": "LoadImage",
            "inputs": {"image": uploaded_image_name},
        },
        "5": {
            "class_type": "TextEncodeQwenImageEdit",
            "inputs": te_inputs,
        },
        "6": {
            "class_type": "ConditioningZeroOut",
            "inputs": {"conditioning": ["5", 0]},
        },
        "7": {
            "class_type": "EmptySD3LatentImage",
            "inputs": {"width": width, "height": height, "batch_size": batch_size},
        },
        "8": {
            "class_type": "KSampler",
            "inputs": {
                "seed": seed,
                "steps": run_steps,
                "cfg": 1.0,
                "sampler_name": "euler",
                "scheduler": "simple",
                "denoise": 1.0,
                "model": ["1", 0],
                "positive": ["5", 0],
                "negative": ["6", 0],
                "latent_image": ["7", 0],
            },
        },
        "9": {
            "class_type": "VAEDecode",
            "inputs": {"samples": ["8", 0], "vae": ["3", 0]},
        },
        "10": {
            "class_type": "SaveImage",
            "inputs": {"filename_prefix": "bc_edit", "images": ["9", 0]},
        },
    }


async def free_comfyui_vram() -> None:
    # unload_models only: moves weights off the GPU but keeps them cached in system RAM.
    # free_memory=True would also reset ComfyUI's node cache, forcing a full ~20 GB disk
    # reload of the LTX/Gemma weights on every video (and of image models after a video).
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8)) as session:
            async with session.post(
                f"{COMFY_URL}/free",
                json={"unload_models": True},
            ) as resp:
                await resp.read()
    except Exception as exc:
        print(f"[BC-Video] ComfyUI /free warning: {exc}", flush=True)


# Live progress of the media job being made (one at a time): a percentage and a short stage name,
# read by the job status endpoint so the chat can show "Painting 63%".
MEDIA_PROGRESS: dict = {"pct": 0, "stage": "", "pass": 0, "t": 0.0}
_RESTORE_TASK: asyncio.Task | None = None
_CURRENT_PROMPT_ID: str | None = None


def set_progress(stage: str | None = None, pct: float | None = None) -> None:
    if stage is not None:
        MEDIA_PROGRESS["stage"] = stage
    if pct is not None:
        MEDIA_PROGRESS["pct"] = max(0, min(99, int(pct)))
    MEDIA_PROGRESS["t"] = time.time()


_SAMPLER_HINTS = ("sampler", "ksampler")
_LOAD_HINTS = ("loader", "load", "cliptextencode", "textencode")
_DECODE_HINTS = ("vaedecode", "decode", "save", "videocombine", "createvideo")


def _node_weight(cls: str) -> int:
    c = (cls or "").lower()
    if "textencodeacestepaudio1.5" in c:
        return 30
    if any(h in c for h in _SAMPLER_HINTS):
        return 35
    if "upscale" in c or "decode" in c:
        return 6
    return 1


def _node_stage(cls: str) -> str:
    c = (cls or "").lower()
    if any(h in c for h in _SAMPLER_HINTS):
        return "Generating"
    if any(h in c for h in _DECODE_HINTS):
        return "Finishing"
    if "upscale" in c:
        return "Upscaling"
    if "textencodeacestepaudio1.5" in c:
        return "Composing melody"
    if any(h in c for h in _LOAD_HINTS):
        return "Loading the model"
    return "Working"


async def yield_qwen_vram_for_video() -> bool:
    """Temporarily unloads the active Qwen model from GPU via llama-server Router Mode (/models/unload) so video gets full 24 GB VRAM."""
    global _LAST_YIELDED_MODEL_ID
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=12)) as session:
            async with session.get(f"{LLAMA_BASE_URL}/models") as mresp:
                if mresp.status != 200:
                    return False
                mdata = await mresp.json()
            loaded_id = None
            for item in mdata.get("data") or []:
                st = item.get("status")
                st_val = st.get("value") if isinstance(st, dict) else st
                if st_val in ("loaded", "loading"):
                    loaded_id = item.get("id") or LLAMA_MODEL_ID
                    break
            if not loaded_id:
                return False
            _LAST_YIELDED_MODEL_ID = loaded_id

            print(f"[BC-Video] Auto-yielding VRAM: unloading {loaded_id} from GPU...", flush=True)
            set_progress("Making room on the graphics card", 0)
            async with session.post(
                f"{LLAMA_BASE_URL}/models/unload",
                json={"model": loaded_id},
            ) as uresp:
                if uresp.status == 200:
                    # Wait until Router confirms child process fully exited and released CUDA memory
                    for _ in range(40):
                        await asyncio.sleep(0.25)
                        async with session.get(f"{LLAMA_BASE_URL}/models") as chk:
                            if chk.status == 200:
                                cj = await chk.json()
                                still_busy = False
                                for it in cj.get("data") or []:
                                    sv = it.get("status", {}).get("value") if isinstance(it.get("status"), dict) else it.get("status")
                                    if sv in ("loaded", "loading", "unloading"):
                                        still_busy = True
                                if not still_busy:
                                    break
                    await asyncio.sleep(0.4)
                    return True
    except Exception as exc:
        print(f"[BC-Video] Qwen VRAM yield skipped ({exc})", flush=True)
    return False


async def wait_for_comfy_vram_release(max_wait: float = 30.0, max_reserved_gib: float = 1.0) -> bool:
    """ComfyUI's /free is only a flag its worker acts on later. Loading the LLM before ComfyUI has
    actually let go of its VRAM makes Windows push part of the LLM into shared memory, which makes
    it crawl (~100 tok/s prefill instead of ~3000). Poll until ComfyUI's torch pool is (nearly) empty;
    after 10 s fall back to free_memory=True, which also drops ComfyUI's node cache."""
    t0 = time.perf_counter()
    escalated = False
    reserved = None
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=5)) as session:
        while time.perf_counter() - t0 < max_wait:
            try:
                async with session.get(f"{COMFY_URL}/system_stats") as resp:
                    dev = ((await resp.json()).get("devices") or [{}])[0]
                reserved = dev.get("torch_vram_total", 0) / 2**30
                if reserved <= max_reserved_gib:
                    print(f"[BC-VRAM] ComfyUI released VRAM ({reserved:.2f} GiB reserved) after {time.perf_counter() - t0:.1f}s", flush=True)
                    return True
                if not escalated and time.perf_counter() - t0 > 10:
                    print(f"[BC-VRAM] ComfyUI still holds {reserved:.2f} GiB; forcing free_memory", flush=True)
                    async with session.post(f"{COMFY_URL}/free", json={"unload_models": True, "free_memory": True}) as fr:
                        await fr.read()
                    escalated = True
            except Exception as exc:
                print(f"[BC-VRAM] ComfyUI VRAM check failed ({exc})", flush=True)
                return False
            await asyncio.sleep(0.5)
    print(f"[BC-VRAM] ComfyUI still holds {reserved} GiB after {max_wait:.0f}s; continuing anyway", flush=True)
    return False


async def restore_qwen_vram() -> None:
    """Frees ComfyUI video weights back to 64GB RAM cache and reloads the previously active Qwen model onto GPU."""
    await free_comfyui_vram()
    await wait_for_comfy_vram_release()
    target_id = _LAST_YIELDED_MODEL_ID or LLAMA_MODEL_ID
    t0 = time.perf_counter()
    try:
        print(f"[BC-Video] Restoring {target_id} back into GPU VRAM...", flush=True)
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
            async with session.post(
                f"{LLAMA_BASE_URL}/models/load",
                json={"model": target_id},
            ) as lresp:
                await lresp.read()
            # After a video the GGUF pages have been evicted from the RAM cache, so a reload can
            # take a minute or more. Wait for the router to report it loaded (up to 5 minutes).
            for _ in range(600):
                async with session.get(f"{LLAMA_BASE_URL}/models") as chk:
                    if chk.status == 200:
                        for it in (await chk.json()).get("data") or []:
                            if it.get("id") == target_id:
                                st = it.get("status")
                                st = st.get("value") if isinstance(st, dict) else st
                                if st == "loaded":
                                    print(f"[BC-Video] {target_id} restored in {time.perf_counter() - t0:.1f}s.", flush=True)
                                    return
                                if st in ("failed", "unloaded") and time.perf_counter() - t0 > 5:
                                    print(f"[BC-Video] {target_id} reload ended as '{st}'", flush=True)
                                    return
                await asyncio.sleep(0.5)
            print(f"[BC-Video] {target_id} still not loaded after {time.perf_counter() - t0:.0f}s", flush=True)
    except Exception as exc:
        print(f"[BC-Video] Qwen reload warning ({exc})", flush=True)


# --- LLM spill auto-heal -------------------------------------------------------------------
# While ComfyUI generates an image next to the loaded LLM, Windows makes room by demoting a
# little of llama-server's GPU memory into shared (system) memory. It never moves it back, so
# the LLM stays ~35% slower (Dec 2026 test: 151 -> ~100 tok/s after a single image; a reload
# restored 170 tok/s in ~14 s). After each ComfyUI job we compare llama-server's shared usage
# with what it was before the job and, if it grew, reload the model once no chat is running.
LLM_SPILL_RELOAD_MB = 32        # growth in shared memory that triggers a reload
LLM_HEAL_SETTLE_SEC = 4.0       # wait for back-to-back jobs before deciding
LLM_HEAL_IDLE_WAIT_SEC = 600.0  # give up if the LLM stays busy this long
_llm_heal_task: asyncio.Task | None = None
_llm_heal_baseline_mb: int | None = None
_llm_heal_reloading = False

_LLAMA_GPU_MEM_PS = r"""
$c = (Get-Counter '\GPU Process Memory(*)\Dedicated Usage','\GPU Process Memory(*)\Shared Usage' -ErrorAction SilentlyContinue).CounterSamples
$best = $null
foreach ($id in @(Get-Process strata -ErrorAction SilentlyContinue | ForEach-Object Id)) {
  $mine = $c | Where-Object { $_.InstanceName -like "pid_$($id)_*" }
  $d = ($mine | Where-Object { $_.Path -like '*\dedicated usage' } | Measure-Object CookedValue -Sum).Sum
  $s = ($mine | Where-Object { $_.Path -like '*\shared usage' } | Measure-Object CookedValue -Sum).Sum
  if ($best -eq $null -or $d -gt $best[0]) { $best = @($d, $s) }
}
if ($best) { '{0} {1}' -f [int64]($best[0] / 1MB), [int64]($best[1] / 1MB) }
"""


async def llama_gpu_memory_mb() -> tuple[int, int] | None:
    """(dedicated MB, shared MB) of the llama-server process holding the model, or None if no
    model is on the GPU (or the counters can't be read)."""
    try:
        proc = await asyncio.create_subprocess_exec(
            "powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand",
            base64.b64encode(_LLAMA_GPU_MEM_PS.encode("utf-16-le")).decode("ascii"),
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        out, _ = await asyncio.wait_for(proc.communicate(), timeout=20)
        parts = out.decode(errors="ignore").split()
        dedicated, shared = int(parts[0]), int(parts[1])
        return (dedicated, shared) if dedicated >= 1024 else None
    except Exception:
        return None


async def _llm_loaded_id(session: aiohttp.ClientSession) -> str | None:
    async with session.get(f"{LLAMA_BASE_URL}/models") as resp:
        for item in (await resp.json()).get("data") or []:
            st = item.get("status")
            st = st.get("value") if isinstance(st, dict) else st
            if st == "loaded":
                return item.get("id")
    return None


async def _llm_is_idle(session: aiohttp.ClientSession, model_id: str) -> bool:
    try:
        async with session.get(f"{LLAMA_BASE_URL}/slots", params={"model": model_id}) as resp:
            if resp.status != 200:
                return False
            slots = await resp.json()
        return isinstance(slots, list) and not any(s.get("is_processing") for s in slots)
    except Exception:
        return False


async def llm_heal_before_comfy() -> None:
    """Called before a ComfyUI job: remember the LLM's shared usage so we can tell afterwards
    whether the job pushed it out of VRAM."""
    global _llm_heal_baseline_mb
    task = _llm_heal_task
    if task and not task.done():
        if _llm_heal_reloading:
            await asyncio.shield(task)          # let the reload finish before ComfyUI loads
        else:
            task.cancel()                       # back-to-back job: keep the earlier baseline
            try:
                await task
            except asyncio.CancelledError:
                pass
    if _llm_heal_baseline_mb is None:
        mem = await llama_gpu_memory_mb()
        _llm_heal_baseline_mb = mem[1] if mem else None


async def llm_heal_cancel() -> None:
    """Drop any pending heal (the caller is about to unload/reload the LLM itself)."""
    global _llm_heal_baseline_mb
    task = _llm_heal_task
    if task and not task.done():
        if _llm_heal_reloading:
            await asyncio.shield(task)
        else:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
    _llm_heal_baseline_mb = None


def llm_heal_after_comfy() -> None:
    global _llm_heal_task
    if _llm_heal_baseline_mb is not None:
        _llm_heal_task = asyncio.create_task(_llm_heal())


async def _llm_heal() -> None:
    global _llm_heal_baseline_mb, _llm_heal_reloading
    cancelled_while_waiting = False
    try:
        await asyncio.sleep(LLM_HEAL_SETTLE_SEC)
        await wait_for_comfy_vram_release()
        base, mem = _llm_heal_baseline_mb, await llama_gpu_memory_mb()
        if base is None or mem is None:
            return
        grown = mem[1] - base
        if grown < LLM_SPILL_RELOAD_MB:
            print(f"[BC-VRAM] LLM still fully in VRAM (shared {base} -> {mem[1]} MB); no reload needed", flush=True)
            return
        print(f"[BC-VRAM] Image job pushed {grown} MB of the LLM into shared memory "
              f"({base} -> {mem[1]} MB); reloading it once no chat is running", flush=True)
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
            model_id = await _llm_loaded_id(session)
            if not model_id:
                return
            t0 = time.perf_counter()
            while True:
                if await _llm_is_idle(session, model_id):
                    await asyncio.sleep(1.0)
                    if await _llm_is_idle(session, model_id):
                        break
                if time.perf_counter() - t0 > LLM_HEAL_IDLE_WAIT_SEC:
                    print("[BC-VRAM] LLM busy for 10 min; skipping reload", flush=True)
                    return
                await asyncio.sleep(2.0)
        _llm_heal_reloading = True
        t0 = time.perf_counter()
        if await yield_qwen_vram_for_video():
            await restore_qwen_vram()
            after = await llama_gpu_memory_mb()
            print(f"[BC-VRAM] LLM reloaded in {time.perf_counter() - t0:.1f}s; shared now "
                  f"{after[1] if after else '?'} MB", flush=True)
    except asyncio.CancelledError:
        cancelled_while_waiting = not _llm_heal_reloading
        raise
    except Exception as exc:
        print(f"[BC-VRAM] LLM auto-heal skipped ({exc})", flush=True)
    finally:
        if not cancelled_while_waiting:         # a back-to-back job keeps the baseline
            _llm_heal_baseline_mb = None
        _llm_heal_reloading = False


def resolve_video_model(raw_model: str | None) -> str:
    m = (raw_model or "").strip().lower()
    if m in EXTRA_VIDEO_ALIASES:
        return EXTRA_VIDEO_ALIASES[m]
    if m in ("ltx", "ltx2.5", "ltx-2.5", "ltx25", "ltx-2.5-nvfp4", "ltx-2.5-22b", "cinema", "audio"):
        return "ltx-2.5-nvfp4"
    return DEFAULT_VIDEO_MODEL if DEFAULT_VIDEO_MODEL in EXTRA_VIDEO else "ltx-2.5-nvfp4"


def parse_ltx25_size(size_str: str | None) -> tuple[int, int]:
    """LTX-2.5 2-stage (half-res -> 2x latent upscaler) requires width & height divisible by 64."""
    s = (size_str or "16:9").strip().lower()
    if s in ("16:9", "landscape", "wide", "1344x768", "1280x720", "1280x704"):
        return 1280, 704
    if s in ("9:16", "portrait", "vertical", "832x1216", "720x1280", "704x1280"):
        return 704, 1280
    if s in ("1:1", "square", "1024x1024", "960x960"):
        return 960, 960
    if "x" in s:
        try:
            ws, hs = s.split("x", 1)
            w = max(512, min(1920, (int(ws) // 64) * 64))
            h = max(512, min(1920, (int(hs) // 64) * 64))
            return w, h
        except ValueError:
            pass
    return 1280, 704


def build_ltx25_video_workflow(
    prompt: str,
    width: int,
    height: int,
    frames: int,
    fps: int,
    seed: int,
    *,
    start_image_name: str | None = None,
) -> dict:
    """Official 2-stage LTX-2.5 22B Distilled NVFP4 + 2x Latent Upscaler + Native Synchronized Audio workflow."""
    half_w = max(256, (width // 2 // 32) * 32)
    half_h = max(256, (height // 2 // 32) * 32)
    neg_prompt = "pc game, console game, video game, cartoon, childish, ugly, blurry, distorted audio"

    wf: dict = {
        "1": {
            "class_type": "UNETLoader",
            "inputs": {"unet_name": LTX25_UNET, "weight_dtype": "default"},
        },
        "2": {
            "class_type": "CLIPLoader",
            "inputs": {"clip_name": LTX25_CLIP, "type": "ltxv", "device": "default"},
        },
        "3": {
            "class_type": "VAELoader",
            "inputs": {"vae_name": LTX25_VIDEO_VAE},
        },
        "4": {
            "class_type": "VAELoader",
            "inputs": {"vae_name": LTX25_AUDIO_VAE},
        },
        "5": {
            "class_type": "LatentUpscaleModelLoader",
            "inputs": {"model_name": LTX25_UPSCALER},
        },
        "6": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": prompt, "clip": ["2", 0]},
        },
        "7": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": neg_prompt, "clip": ["2", 0]},
        },
        "8": {
            "class_type": "LTXVConditioning",
            "inputs": {"positive": ["6", 0], "negative": ["7", 0], "frame_rate": float(fps)},
        },
        "9": {
            "class_type": "EmptyLTXVLatentVideo",
            "inputs": {"width": half_w, "height": half_h, "length": frames, "batch_size": 1},
        },
        "10": {
            "class_type": "LTXVEmptyLatentAudio",
            "inputs": {"frames_number": frames, "frame_rate": float(fps), "batch_size": 1, "audio_vae": ["4", 0]},
        },
    }

    stage1_video_src = ["9", 0]
    if start_image_name:
        wf["30"] = {
            "class_type": "LoadImage",
            "inputs": {"image": start_image_name},
        }
        wf["31"] = {
            "class_type": "LTXVPreprocess",
            "inputs": {"image": ["30", 0], "img_compression": 35},
        }
        wf["32"] = {
            "class_type": "LTXVImgToVideoInplace",
            "inputs": {
                "vae": ["3", 0],
                "image": ["31", 0],
                "latent": ["9", 0],
                "strength": 1.0,
                "bypass": False,
            },
        }
        stage1_video_src = ["32", 0]

    # Stage 1: Half-res 8 distilled steps (joint Video + Audio)
    wf["11"] = {
        "class_type": "LTXVConcatAVLatent",
        "inputs": {"video_latent": stage1_video_src, "audio_latent": ["10", 0]},
    }
    wf["12"] = {
        "class_type": "LTXVDualCFGGuider",
        "inputs": {
            "model": ["1", 0],
            "positive": ["8", 0],
            "negative": ["8", 1],
            "video_cfg": 1.0,
            "audio_cfg": 1.0,
        },
    }
    wf["13"] = {
        "class_type": "ManualSigmas",
        "inputs": {"sigmas": "1.0, 0.99375, 0.9875, 0.98125, 0.975, 0.909375, 0.725, 0.421875, 0.0"},
    }
    wf["14"] = {
        "class_type": "KSamplerSelect",
        "inputs": {"sampler_name": "euler_ancestral"},
    }
    wf["15"] = {
        "class_type": "RandomNoise",
        "inputs": {"noise_seed": seed},
    }
    wf["16"] = {
        "class_type": "SamplerCustomAdvanced",
        "inputs": {
            "noise": ["15", 0],
            "guider": ["12", 0],
            "sampler": ["14", 0],
            "sigmas": ["13", 0],
            "latent_image": ["11", 0],
        },
    }

    # Stage 2: 2x Latent Spatial Upscale + 3 refinement steps at Full HD
    wf["17"] = {
        "class_type": "LTXVSeparateAVLatent",
        "inputs": {"av_latent": ["16", 0]},
    }
    wf["18"] = {
        "class_type": "LTXVLatentUpsampler",
        "inputs": {"samples": ["17", 0], "upscale_model": ["5", 0], "vae": ["3", 0]},
    }

    stage2_video_src = ["18", 0]
    if start_image_name:
        wf["33"] = {
            "class_type": "LTXVImgToVideoInplace",
            "inputs": {
                "vae": ["3", 0],
                "image": ["31", 0],
                "latent": ["18", 0],
                "strength": 1.0,
                "bypass": False,
            },
        }
        stage2_video_src = ["33", 0]

    wf["19"] = {
        "class_type": "LTXVConcatAVLatent",
        "inputs": {"video_latent": stage2_video_src, "audio_latent": ["17", 1]},
    }
    wf["20"] = {
        "class_type": "ManualSigmas",
        "inputs": {"sigmas": "0.85, 0.7250, 0.4219, 0.0"},
    }
    wf["21"] = {
        "class_type": "RandomNoise",
        "inputs": {"noise_seed": 42},
    }
    wf["22"] = {
        "class_type": "SamplerCustomAdvanced",
        "inputs": {
            "noise": ["21", 0],
            "guider": ["12", 0],
            "sampler": ["14", 0],
            "sigmas": ["20", 0],
            "latent_image": ["19", 0],
        },
    }

    # Decode Video + Synchronized Audio -> Mux MP4
    wf["23"] = {
        "class_type": "LTXVSeparateAVLatent",
        "inputs": {"av_latent": ["22", 0]},
    }
    wf["24"] = {
        "class_type": "VAEDecodeTiled",
        "inputs": {
            "samples": ["23", 0],
            "vae": ["3", 0],
            "tile_size": 768,
            "overlap": 64,
            # long clips decode in 64-frame pieces: one pass runs out of GPU memory from about 10 s
            # (Dec 2026: 12 s 1280x704 decodes fine this way, 102 s total on the 5090 Laptop)
            "temporal_size": 64 if frames > 145 else 4096,
            "temporal_overlap": 8 if frames > 145 else 32,
        },
    }
    wf["25"] = {
        "class_type": "LTXVAudioVAEDecode",
        "inputs": {"samples": ["23", 1], "audio_vae": ["4", 0]},
    }
    wf["26"] = {
        "class_type": "CreateVideo",
        "inputs": {"images": ["24", 0], "fps": float(fps), "audio": ["25", 0]},
    }
    wf["27"] = {
        "class_type": "SaveVideo",
        "inputs": {"video": ["26", 0], "filename_prefix": "bc_ltx25", "format": "mp4"},
    }
    return wf


_ACESTEP_VALID_LANGS = {
    "ar", "az", "bg", "bn", "ca", "cs", "da", "de", "el", "en", "es", "fa", "fi", "fr",
    "he", "hi", "hr", "ht", "hu", "id", "is", "it", "ja", "ko", "la", "lt", "ms", "ne",
    "nl", "no", "pa", "pl", "pt", "ro", "ru", "sa", "sk", "sr", "sv", "sw", "ta", "te",
    "th", "tl", "tr", "uk", "ur", "vi", "yue", "zh", "unknown",
}
_ACESTEP_VALID_KEYS = {
    f"{root} {quality}"
    for quality in ("major", "minor")
    for root in ("C", "C#", "Db", "D", "D#", "Eb", "E", "F", "F#", "Gb", "G", "G#", "Ab", "A", "A#", "Bb", "B")
}


def _decode_b64_audio(val: str | None) -> tuple[bytes | None, str]:
    """Decode base64 audio (data URL or raw b64) or resolve a /gen/ or /uploads/ path. Returns (bytes, ext)."""
    if not val or not isinstance(val, str):
        return None, ".mp3"
    s = val.strip()
    root_dir = Path(__file__).resolve().parent.parent
    if s.startswith("/gen/"):
        p = GEN_DIR / s[5:].lstrip("/\\")
        if p.exists() and p.is_file():
            return p.read_bytes(), (p.suffix.lower() or ".mp3")
    if s.startswith("/uploads/"):
        p = root_dir / "data" / "uploads" / s[9:].lstrip("/\\")
        if p.exists() and p.is_file():
            return p.read_bytes(), (p.suffix.lower() or ".mp3")
    ext = ".mp3"
    if s.startswith("data:"):
        head, _, b64_part = s.partition(",")
        if "wav" in head.lower():
            ext = ".wav"
        elif "ogg" in head.lower():
            ext = ".ogg"
        elif "flac" in head.lower():
            ext = ".flac"
        s = b64_part.strip()
    try:
        raw = base64.b64decode(s)
        if raw[:4] == b"RIFF":
            ext = ".wav"
        elif raw[:4] == b"fLaC":
            ext = ".flac"
        elif raw[:4] == b"OggS":
            ext = ".ogg"
        return (raw if len(raw) > 256 else None), ext
    except Exception:
        return None, ".mp3"


async def upload_input_audio_to_comfy(audio_bytes: bytes, ext: str = ".mp3") -> str:
    await ensure_comfyui_running()
    in_dir = COMFY_DIR / "input"
    in_dir.mkdir(parents=True, exist_ok=True)
    safe_ext = ext if ext in (".mp3", ".wav", ".flac", ".ogg", ".m4a") else ".mp3"
    fname = f"ref_audio_{uuid.uuid4().hex[:10]}{safe_ext}"
    await asyncio.to_thread((in_dir / fname).write_bytes, audio_bytes)
    return fname


def build_acestep15_music_workflow(
    tags: str,
    lyrics: str = "",
    *,
    duration: float = 60.0,
    bpm: int = 120,
    keyscale: str = "C major",
    timesignature: str = "4",
    language: str = "en",
    seed: int = 42,
    instrumental: bool = False,
    cfg_scale: float = 2.0,
    temperature: float = 0.85,
    top_p: float = 0.9,
    top_k: int = 0,
    min_p: float = 0.0,
    shift: float = 3.0,
    steps: int = 8,
    generate_audio_codes: bool = True,
    reference_audio_name: str | None = None,
) -> dict:
    """Native ComfyUI ACE-Step 1.5 Turbo All-In-One (8-step AuraFlow) music generation workflow."""
    dur = max(15.0, min(240.0, float(duration)))
    bpm_val = max(40, min(240, int(bpm)))
    ts = str(timesignature).strip()
    if ts not in ("2", "3", "4", "6"):
        ts = "4"
    lang = (language or "en").strip().lower()
    if lang not in _ACESTEP_VALID_LANGS:
        lang = "en"
    ks = (keyscale or "C major").strip()
    if ks not in _ACESTEP_VALID_KEYS:
        ks = "C major"
    lyr = "[Instrumental]" if (instrumental or not (lyrics or "").strip()) else lyrics.strip()
    style = (tags or "").strip() or "modern pop, studio quality, rich instrumentation"
    if instrumental and "instrumental" not in style.lower():
        style = f"{style}, instrumental, no vocals"
    cfg_val = max(1.0, min(4.0, float(cfg_scale)))
    temp_val = max(0.3, min(1.5, float(temperature)))
    top_p_val = max(0.5, min(1.0, float(top_p)))
    top_k_val = max(0, min(100, int(top_k)))
    min_p_val = max(0.0, min(0.25, float(min_p)))
    shift_val = max(1.0, min(6.0, float(shift)))
    steps_val = max(4, min(24, int(steps)))
    # ComfyUI's TextEncodeAceStepAudio1.5 requires generate_audio_codes=False when using ReferenceTimbreAudio
    use_codes = False if reference_audio_name else bool(generate_audio_codes)
    pos_node = ["11", 0] if reference_audio_name else ["3", 0]

    wf = {
        "1": {
            "class_type": "CheckpointLoaderSimple",
            "inputs": {"ckpt_name": MUSIC_CHECKPOINT},
        },
        "2": {
            "class_type": "ModelSamplingAuraFlow",
            "inputs": {"model": ["1", 0], "shift": shift_val},
        },
        "3": {
            "class_type": "TextEncodeAceStepAudio1.5",
            "inputs": {
                "clip": ["1", 1],
                "tags": style,
                "lyrics": lyr,
                "seed": seed,
                "bpm": bpm_val,
                "duration": dur,
                "timesignature": ts,
                "language": lang,
                "keyscale": ks,
                "generate_audio_codes": use_codes,
                "cfg_scale": cfg_val,
                "temperature": temp_val,
                "top_p": top_p_val,
                "top_k": top_k_val,
                "min_p": min_p_val,
            },
        },
        "4": {
            "class_type": "ConditioningZeroOut",
            "inputs": {"conditioning": ["3", 0]},
        },
        "5": {
            "class_type": "EmptyAceStep1.5LatentAudio",
            "inputs": {"seconds": dur, "batch_size": 1},
        },
        "6": {
            "class_type": "KSampler",
            "inputs": {
                "model": ["2", 0],
                "positive": pos_node,
                "negative": ["4", 0],
                "latent_image": ["5", 0],
                "seed": seed,
                "steps": steps_val,
                "cfg": 1.0,
                "sampler_name": "euler",
                "scheduler": "simple",
                "denoise": 1.0,
            },
        },
        "7": {
            "class_type": "VAEDecodeAudio",
            "inputs": {"samples": ["6", 0], "vae": ["1", 2]},
        },
        "8": {
            "class_type": "SaveAudioMP3",
            "inputs": {
                "audio": ["7", 0],
                "filename_prefix": "audio/stotle_music",
                "quality": "320k",
            },
        },
    }
    if reference_audio_name:
        wf["9"] = {"class_type": "LoadAudio", "inputs": {"audio": reference_audio_name}}
        wf["10"] = {"class_type": "VAEEncodeAudio", "inputs": {"audio": ["9", 0], "vae": ["1", 2]}}
        wf["11"] = {"class_type": "ReferenceTimbreAudio", "inputs": {"conditioning": ["3", 0], "latent": ["10", 0]}}
    return wf


async def _interrupt_comfyui(prompt_id: str | None = None) -> None:
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=5)) as session:
            if prompt_id:
                try:
                    await session.post(f"{COMFY_URL}/queue", json={"delete": [prompt_id]})
                except Exception:
                    pass
            try:
                await session.post(f"{COMFY_URL}/interrupt")
            except Exception:
                pass
    except Exception:
        pass


async def execute_comfy_workflow(workflow: dict, *, timeout_sec: int = 180) -> list[bytes]:
    await llm_heal_before_comfy()
    # ClientTimeout does not bound a long-lived WebSocket receive loop.
    try:
        async with asyncio.timeout(timeout_sec):
            return await _execute_comfy_workflow(workflow, timeout_sec=timeout_sec)
    except TimeoutError as exc:
        raise RuntimeError(f"ComfyUI did not finish within {timeout_sec} seconds. Check its queue before retrying.") from exc
    finally:
        # Move image/video weights back to ComfyUI's RAM cache so they don't sit in VRAM next to
        # the LLM (which otherwise gets squeezed into slow shared memory). Reloading them from
        # RAM on the next generation only takes a few seconds.
        await free_comfyui_vram()
        llm_heal_after_comfy()


async def _execute_comfy_workflow(workflow: dict, *, timeout_sec: int) -> list[bytes]:
    global _CURRENT_PROMPT_ID
    await ensure_comfyui_running()
    client_id = str(uuid.uuid4())
    prompt_id: str | None = None
    timeout = aiohttp.ClientTimeout(total=timeout_sec)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        try:
            async with session.ws_connect(f"{COMFY_WS}/ws?clientId={client_id}") as ws:
                async with session.post(
                    f"{COMFY_URL}/prompt",
                    json={"prompt": workflow, "client_id": client_id},
                ) as resp:
                    if resp.status != 200:
                        err_txt = await resp.text()
                        raise RuntimeError(f"ComfyUI /prompt rejected ({resp.status}): {err_txt}")
                    prompt_id = (await resp.json())["prompt_id"]
                    _CURRENT_PROMPT_ID = prompt_id

                weights = {nid: _node_weight((n or {}).get("class_type", "")) for nid, n in workflow.items()}
                total_w = max(1, sum(weights.values()))
                done_nodes: set = set()
                cur = {"node": None, "frac": 0.0}
                MEDIA_PROGRESS["pass"] = MEDIA_PROGRESS.get("pass", 0) + 1
                set_progress("Queued" if MEDIA_PROGRESS["pass"] == 1 else "Refining", 0)

                def _pct() -> float:
                    w = sum(weights.get(n, 1) for n in done_nodes)
                    if cur["node"] and cur["node"] not in done_nodes:
                        w += weights.get(cur["node"], 1) * cur["frac"]
                    return 100.0 * w / total_w

                async for msg in ws:
                    if msg.type == aiohttp.WSMsgType.TEXT:
                        payload = json.loads(msg.data)
                        mtype = payload.get("type")
                        data = payload.get("data") or {}
                        if data.get("prompt_id") in (None, prompt_id):
                            if mtype == "execution_cached":
                                done_nodes.update(str(n) for n in data.get("nodes") or [])
                                set_progress(pct=_pct())
                            elif mtype == "executing" and data.get("node") is not None:
                                if cur["node"]:
                                    done_nodes.add(cur["node"])
                                cur.update(node=str(data["node"]), frac=0.0)
                                stage = _node_stage((workflow.get(cur["node"]) or {}).get("class_type", ""))
                                if MEDIA_PROGRESS["pass"] > 1 and stage == "Generating":
                                    stage = "Refining"
                                set_progress(stage, _pct())
                            elif mtype == "progress" and data.get("max"):
                                if data.get("node") is not None:
                                    cur["node"] = str(data["node"])
                                cur["frac"] = float(data.get("value") or 0) / float(data["max"])
                                set_progress(pct=_pct())
                        if mtype == "executing" and data.get("prompt_id") == prompt_id and data.get("node") is None:
                            break
                        if mtype == "execution_success" and data.get("prompt_id") == prompt_id:
                            break
                        if mtype == "execution_interrupted" and data.get("prompt_id") in (None, prompt_id):
                            raise asyncio.CancelledError("Interrupted by user")
                        if mtype == "execution_error" and data.get("prompt_id") == prompt_id:
                            raise RuntimeError(f"ComfyUI execution error: {data.get('exception_message')}")
                    elif msg.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                        break

            # ComfyUI sends execution_success before its prompt worker writes /history,
            # so poll briefly instead of reading once (a single read raced and returned no media).
            history = {}
            for _ in range(50):
                async with session.get(f"{COMFY_URL}/history/{prompt_id}") as hresp:
                    hresp.raise_for_status()
                    history = (await hresp.json()).get(prompt_id) or {}
                if history.get("outputs") or (history.get("status") or {}).get("completed") is not None:
                    break
                await asyncio.sleep(0.1)

            status = history.get("status") or {}
            if status.get("status_str") == "error":
                raise RuntimeError(f"ComfyUI workflow error: {status}")

            results: list[bytes] = []
            outputs = history.get("outputs") or {}
            local_type_dirs = {"output": "output", "temp": "temp", "input": "input"}
            for node_out in outputs.values():
                media_items = (
                    (node_out.get("images") or [])
                    + (node_out.get("videos") or [])
                    + (node_out.get("gifs") or [])
                    + (node_out.get("audio") or [])
                )
                for item in media_items:
                    item_type = local_type_dirs.get(str(item.get("type", "output")).lower())
                    if item_type:
                        base_dir = (COMFY_DIR / item_type).resolve()
                        local_path = (base_dir / str(item.get("subfolder", "")) / str(item["filename"])).resolve()
                        if local_path.is_relative_to(base_dir) and local_path.is_file():
                            results.append(await asyncio.to_thread(local_path.read_bytes))
                            continue
                    q = urllib.parse.urlencode(
                        {
                            "filename": item["filename"],
                            "subfolder": item.get("subfolder", ""),
                            "type": item.get("type", "output"),
                        }
                    )
                    async with session.get(f"{COMFY_URL}/view?{q}", timeout=aiohttp.ClientTimeout(total=30)) as vresp:
                        vresp.raise_for_status()
                        results.append(await vresp.read())

            if not results:
                raise RuntimeError("ComfyUI finished without producing output media.")
            return results
        except asyncio.CancelledError:
            await _interrupt_comfyui(prompt_id)
            raise
        finally:
            if prompt_id and _CURRENT_PROMPT_ID == prompt_id:
                _CURRENT_PROMPT_ID = None


async def upload_input_image_to_comfy(img_bytes: bytes, filename: str = "edit_input.png") -> str:
    await ensure_comfyui_running()
    form = aiohttp.FormData()
    form.add_field("image", io.BytesIO(img_bytes), filename=filename, content_type="image/png")
    form.add_field("type", "input")
    form.add_field("overwrite", "true")
    async with aiohttp.ClientSession() as session:
        async with session.post(f"{COMFY_URL}/api/upload/image", data=form) as resp:
            resp.raise_for_status()
            res = await resp.json()
            return res["name"]




def format_openai_response(
    images: list[bytes],
    response_format: str,
    base_url: str,
    prompt: str,
    *,
    save_to_gen: bool = False,
    elapsed_sec: float = 0.0,
    model_id: str = "",
) -> dict:
    created = int(time.time())
    items = []
    for idx, raw in enumerate(images):
        gen_url = None
        if save_to_gen:
            gen_fname = f"img_{created}_{idx + 1}_{uuid.uuid4().hex[:6]}.png"
            (GEN_DIR / gen_fname).write_bytes(raw)
            gen_url = f"/gen/{gen_fname}"

        if response_format == "url":
            fname = f"{uuid.uuid4().hex}.png"
            (OUTPUT_CACHE_DIR / fname).write_bytes(raw)
            entry = {"url": f"{base_url}/v1/images/files/{fname}", "revised_prompt": prompt}
        else:
            entry = {"b64_json": base64.b64encode(raw).decode("ascii"), "revised_prompt": prompt}

        if gen_url:
            entry["gen_url"] = gen_url
        items.append(entry)

    return {
        "created": created,
        "model": model_id,
        "elapsed_sec": round(elapsed_sec, 2),
        "data": items,
    }


@web.middleware
async def cors_middleware(request: web.Request, handler):
    if request.method == "OPTIONS":
        resp = web.Response(status=204)
    else:
        try:
            resp = await handler(request)
        except web.HTTPException as ex:
            resp = ex
        except Exception as exc:
            err_msg = str(exc).strip() or f"{exc.__class__.__name__} (no details)"
            resp = web.json_response(
                {"error": {"message": err_msg, "type": "server_error"}},
                status=500,
            )
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    resp.headers["Access-Control-Allow-Headers"] = "*"
    return resp


async def handle_health(request: web.Request) -> web.Response:
    comfy_ok = False
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{COMFY_URL}/system_stats", timeout=aiohttp.ClientTimeout(total=1.5)) as r:
                comfy_ok = r.status == 200
    except Exception:
        pass
    return web.json_response(
        {
            "status": "ok",
            "comfyui_ready": comfy_ok,
            "default_model": DEFAULT_MODEL,
            "default_video_model": DEFAULT_VIDEO_MODEL,
            "models": list(MODEL_CATALOG.keys()),
            "video_models": ["ltx-2.5-nvfp4", *EXTRA_VIDEO],
        }
    )


async def handle_models(request: web.Request) -> web.Response:
    now = int(time.time())
    data = [
        {"id": m["id"], "object": "model", "created": now, "owned_by": "local-rtx5090", "description": m["description"]}
        for m in MODEL_CATALOG.values()
    ]
    return web.json_response({"object": "list", "data": data})


def _decode_b64_image(raw_val: str | None) -> bytes | None:
    if not raw_val or not isinstance(raw_val, str):
        return None
    s = raw_val.strip()
    if "," in s and s.startswith("data:"):
        s = s.split(",", 1)[1]
    return base64.b64decode(s)


async def handle_generations(request: web.Request) -> web.Response:
    body = await request.json()
    prompt = (body.get("prompt") or "").strip()
    if not prompt:
        return web.json_response({"error": {"message": "prompt is required"}}, status=400)

    model_id = resolve_model(body.get("model"))
    negative_prompt = (body.get("negative_prompt") or "").strip()
    width, height = parse_size(body.get("size"))
    n = max(1, min(4, int(body.get("n") or 1)))
    steps = int(body["steps"]) if body.get("steps") else None
    seed = int(body["seed"]) if body.get("seed") is not None else random.randint(1, 2**48 - 1)
    response_format = (body.get("response_format") or "b64_json").lower()
    save_to_gen = bool(body.get("save_to_gen"))

    t0 = time.perf_counter()
    async with GEN_LOCK:
        made = None
        if "generate" in HOOKS:
            made = await HOOKS["generate"](body, model_id, prompt, negative_prompt, width, height, n, steps, seed)
        if made:
            images, model_id = made
        else:
            workflow = build_t2i_workflow(model_id, prompt, negative_prompt, width, height, n, steps, seed)
            images = await execute_comfy_workflow(workflow)

    elapsed = time.perf_counter() - t0
    print(f"[BC-Image] Generated {len(images)}x {width}x{height} via {model_id} in {elapsed:.2f}s", flush=True)

    scheme = request.headers.get("X-Forwarded-Proto", request.scheme)
    base_url = f"{scheme}://{request.host}"
    return web.json_response(
        format_openai_response(
            images,
            response_format,
            base_url,
            prompt,
            save_to_gen=save_to_gen,
            elapsed_sec=elapsed,
            model_id=model_id,
        )
    )


async def handle_edits(request: web.Request) -> web.Response:
    img_list: list[bytes] = []
    extra: dict = {}      # fields this bridge does not use itself, kept for a local add-on
    prompt = ""
    size_str = None
    req_model_raw = None
    negative_prompt = ""
    denoise = 0.68
    n = 1
    steps = None
    response_format = "b64_json"
    save_to_gen = False

    if request.content_type.startswith("multipart/"):
        reader = await request.multipart()
        async for field in reader:
            if field.name in ("image", "image[]"):
                raw_part = await field.read()
                if raw_part:
                    img_list.append(raw_part)
            elif field.name == "prompt":
                prompt = (await field.text()).strip()
            elif field.name == "model":
                req_model_raw = (await field.text()).strip()
            elif field.name == "negative_prompt":
                negative_prompt = (await field.text()).strip()
            elif field.name == "denoise":
                try:
                    denoise = float((await field.text()).strip())
                except ValueError:
                    pass
            elif field.name == "size":
                size_str = (await field.text()).strip()
            elif field.name == "n":
                n = max(1, min(4, int((await field.text()).strip() or "1")))
            elif field.name == "response_format":
                response_format = (await field.text()).strip().lower()
            elif field.name == "save_to_gen":
                save_to_gen = (await field.text()).strip().lower() in ("1", "true", "yes")
            elif field.name not in extra:
                extra[field.name] = await field.read()
    else:
        body = await request.json()
        extra = {"_json": body}
        prompt = (body.get("prompt") or "").strip()
        req_model_raw = body.get("model")
        negative_prompt = (body.get("negative_prompt") or "").strip()
        if body.get("denoise") is not None:
            denoise = float(body.get("denoise"))
        size_str = body.get("size")
        n = max(1, min(4, int(body.get("n") or 1)))
        steps = int(body["steps"]) if body.get("steps") else None
        response_format = (body.get("response_format") or "b64_json").lower()
        save_to_gen = bool(body.get("save_to_gen"))
        raw_img = body.get("image")
        if isinstance(raw_img, list):
            for item in raw_img:
                dec = _decode_b64_image(item)
                if dec:
                    img_list.append(dec)
        else:
            dec = _decode_b64_image(raw_img)
            if dec:
                img_list.append(dec)

    if not img_list:
        return web.json_response({"error": {"message": "image is required"}}, status=400)

    p_low = prompt.lower()
    img_bytes = img_list[0]
    ctx = None
    if "edit_start" in HOOKS:
        ctx = await HOOKS["edit_start"](request, img_list, prompt, extra, response_format, save_to_gen)
        if isinstance(ctx, web.StreamResponse):
            return ctx
        img_bytes = ctx["image"]

    if not prompt:
        return web.json_response({"error": {"message": "prompt is required for image editing"}}, status=400)

    width, height = parse_size(size_str)
    seed = random.randint(1, 2**48 - 1)
    resolved_edit_model = resolve_model(req_model_raw) if req_model_raw else "krea-2-turbo"
    extra_edit = EXTRA_EDIT.get(resolved_edit_model)
    model_label = extra_edit[1] if extra_edit else "krea-2-turbo"

    t0 = time.perf_counter()
    async with GEN_LOCK:
        uploaded_name = await upload_input_image_to_comfy(img_bytes, f"edit_{uuid.uuid4().hex[:8]}.png")
        if extra_edit:
            workflow = extra_edit[0](uploaded_name, prompt, negative_prompt, width, height, n, steps, seed, denoise=denoise)
        else:
            workflow = build_edit_workflow(uploaded_name, prompt, width, height, n, steps, seed)
        images = await execute_comfy_workflow(workflow)
        if "edit_finish" in HOOKS:
            images, suffix = await HOOKS["edit_finish"](ctx, images)
            if suffix:
                model_label = (resolved_edit_model if extra_edit else "krea-2-turbo") + suffix
    elapsed = time.perf_counter() - t0
    print(f"[BC-Image] Edited {len(images)}x {width}x{height} via {model_label} in {elapsed:.2f}s", flush=True)

    scheme = request.headers.get("X-Forwarded-Proto", request.scheme)
    base_url = f"{scheme}://{request.host}"
    return web.json_response(
        format_openai_response(
            images,
            response_format,
            base_url,
            prompt,
            save_to_gen=save_to_gen,
            elapsed_sec=elapsed,
            model_id=model_label,
        )
    )


async def handle_videos(request: web.Request) -> web.Response:
    global _RESTORE_TASK
    body = await request.json()
    prompt = (body.get("prompt") or "").strip()
    start_img_bytes = _decode_b64_image(body.get("image") or body.get("start_image"))
    vid_model = resolve_video_model(body.get("model"))
    extra_vid = EXTRA_VIDEO.get(vid_model)

    if not prompt and not start_img_bytes:
        return web.json_response({"error": {"message": "prompt or start image is required"}}, status=400)
    if not prompt:
        prompt = "Natural fluid lifelike motion, subtle breathing and expressive gaze, realistic cinematic camera movement, sharp details, natural ambient sound"

    if not extra_vid:
        required_files = [
            COMFY_DIR / "models" / "diffusion_models" / LTX25_UNET,
            COMFY_DIR / "models" / "text_encoders" / LTX25_CLIP,
            COMFY_DIR / "models" / "vae" / LTX25_VIDEO_VAE,
            COMFY_DIR / "models" / "vae" / LTX25_AUDIO_VAE,
            COMFY_DIR / "models" / "latent_upscale_models" / LTX25_UPSCALER,
        ]
        missing = [p.name for p in required_files if not p.exists()]
        if missing:
            return web.json_response(
                {"error": {"message": f"LTX-2.5 model files still downloading or missing: {', '.join(missing)}"}},
                status=503,
            )
        width, height = parse_ltx25_size(body.get("size"))
        fps = int(body.get("fps") or 24)
        seconds = max(2.0, min(12.0, float(body.get("seconds") or 4.5)))
        raw_frames = max(49, int(round(seconds * fps)))
        frames = ((raw_frames - 1) // 8) * 8 + 1  # LTX-2.5 temporal stride 8n + 1 (e.g. 73, 97, 121, 145)
    else:
        problem = extra_vid["missing"]()
        if problem:
            return web.json_response({"error": {"message": problem}}, status=503)
        width, height, fps, frames = extra_vid["plan"](body)

    seed = int(body["seed"]) if body.get("seed") is not None else random.randint(1, 2**48 - 1)
    response_format = (body.get("response_format") or "b64_json").lower()
    save_to_gen = bool(body.get("save_to_gen"))

    t0 = time.perf_counter()
    model_label = vid_model
    async with GEN_LOCK:
        made = None
        if "video_start_frame" in HOOKS:
            made = await HOOKS["video_start_frame"](body, vid_model, prompt, width, height, seed, start_img_bytes)
        if made:
            start_img_bytes, suffix = made
            model_label = f"{vid_model}{suffix}"
        elif start_img_bytes:
            model_label = f"{vid_model}-i2v"

        # Hand the graphics card over: unload the chat model and ComfyUI's image models so the video model has all of it
        await llm_heal_cancel()  # the video path unloads and reloads the LLM itself
        if _RESTORE_TASK and not _RESTORE_TASK.done():
            set_progress("Waiting for the last video to finish", 0)
            await _RESTORE_TASK      # never unload while the previous video's reload is still running
        qwen_yielded = await yield_qwen_vram_for_video()
        await free_comfyui_vram()
        try:
            start_img_name = None
            if start_img_bytes:
                start_img_name = await upload_input_image_to_comfy(start_img_bytes, f"vid_start_{uuid.uuid4().hex[:8]}.png")
            if not extra_vid:
                vid_wf = build_ltx25_video_workflow(prompt, width, height, frames, fps, seed, start_image_name=start_img_name)
            else:
                vid_wf = extra_vid["build"](prompt, width, height, frames, fps, seed, start_image_name=start_img_name)
            videos = await execute_comfy_workflow(vid_wf, timeout_sec=480)
        finally:
            if qwen_yielded:
                # hand the video over now; the chat model reloads in the background (about 45 s) and the
                # next chat reply simply waits for it, instead of the video waiting for the reload
                _RESTORE_TASK = asyncio.create_task(restore_qwen_vram())
            else:
                await free_comfyui_vram()

    elapsed = time.perf_counter() - t0
    vid_raw = videos[0]
    print(f"[BC-Video] Generated {width}x{height} ({frames}f @ {fps}fps) via {model_label} in {elapsed:.1f}s", flush=True)

    scheme = request.headers.get("X-Forwarded-Proto", request.scheme)
    base_url = f"{scheme}://{request.host}"
    created = int(time.time())
    gen_url = None
    if save_to_gen:
        gen_fname = f"vid_{created}_{uuid.uuid4().hex[:6]}.mp4"
        (GEN_DIR / gen_fname).write_bytes(vid_raw)
        gen_url = f"/gen/{gen_fname}"

    if response_format == "url":
        fname = f"{uuid.uuid4().hex}.mp4"
        (OUTPUT_CACHE_DIR / fname).write_bytes(vid_raw)
        entry: dict = {"url": f"{base_url}/v1/images/files/{fname}", "revised_prompt": prompt}
    else:
        entry = {"b64_json": base64.b64encode(vid_raw).decode("ascii"), "revised_prompt": prompt}

    if gen_url:
        entry["gen_url"] = gen_url

    return web.json_response(
        {
            "created": created,
            "model": model_label,
            "elapsed_sec": round(elapsed, 2),
            "width": width,
            "height": height,
            "frames": frames,
            "fps": fps,
            "data": [entry],
        }
    )


async def handle_music(request: web.Request) -> web.Response:
    global _RESTORE_TASK
    body = await request.json()
    raw_prompt = (body.get("prompt") or body.get("tags") or "").strip()
    prompt = raw_prompt
    lyrics = (body.get("lyrics") or "").strip()
    title = (body.get("title") or "").strip()
    instrumental = bool(body.get("instrumental"))
    use_smart = bool(body.get("smart_produce", True)) and not bool(body.get("skip_smart_produce", False))
    auto_polish = bool(body.get("auto_polish", True))

    # If the user pasted a combined style + lyrics block in Music mode (e.g. contains [Verse]/[Chorus]),
    # split any leading non-bracket lines as style tags and the rest as lyrics.
    if prompt and not lyrics and not instrumental and re.search(r"(?m)^\s*\[(verse|chorus|intro|bridge|outro|pre-chorus|hook|instrumental)", prompt, re.I):
        m_sec = re.search(r"(?m)^\s*\[(verse|chorus|intro|bridge|outro|pre-chorus|hook|instrumental)", prompt, re.I)
        if m_sec and m_sec.start() > 0:
            lyrics = prompt[m_sec.start():].strip()
            prompt = prompt[:m_sec.start()].strip()
        elif m_sec:
            lyrics = prompt
            prompt = "modern studio song, expressive vocals, balanced mix"

    if not prompt and not lyrics:
        return web.json_response({"error": {"message": "prompt (music style) or lyrics is required"}}, status=400)
    if not prompt:
        prompt = "modern studio song, clear vocals, rich instrumentation"

    ckpt_path = COMFY_DIR / "models" / "checkpoints" / MUSIC_CHECKPOINT
    if not ckpt_path.exists():
        return web.json_response(
            {"error": {"message": f"ACE-Step 1.5 checkpoint {MUSIC_CHECKPOINT} is still downloading or missing in C:\\ComfyUI\\models\\checkpoints."}},
            status=503,
        )

    duration = max(15.0, min(240.0, float(body.get("duration") or body.get("seconds") or 60.0)))
    seed = int(body["seed"]) if body.get("seed") is not None else random.randint(1, 2**48 - 1)
    response_format = (body.get("response_format") or "b64_json").lower()
    save_to_gen = bool(body.get("save_to_gen"))
    ref_audio_bytes, ref_audio_ext = _decode_b64_audio(body.get("reference_audio"))

    t0 = time.perf_counter()
    smart_plan: dict | None = None
    inf = {
        "cfg_scale": float(body.get("cfg_scale", 2.0)),
        "temperature": float(body.get("temperature", 0.85)),
        "top_p": float(body.get("top_p", 0.9)),
        "top_k": int(body.get("top_k", 0)),
        "min_p": float(body.get("min_p", 0.0)),
        "shift": float(body.get("shift", 3.0)),
        "steps": int(body.get("steps", 8)),
        "generate_audio_codes": bool(body.get("generate_audio_codes", True)),
    }

    # Run Smart Produce BEFORE ComfyUI starts (while local LLM is warm in VRAM)
    if use_smart:
        set_progress("Producing arrangement", 4)
        llm_model = await current_llm_model()
        smart_plan = await music_intel.smart_produce(
            prompt,
            lyrics=lyrics,
            title=title,
            duration=duration,
            instrumental=instrumental,
            body=body,
            llm_url=LLAMA_VISION_URL,
            llm_model=llm_model,
        )
        prompt = smart_plan["tags"]
        lyrics = smart_plan["lyrics"]
        title = smart_plan["title"]
        bpm = int(smart_plan["bpm"])
        keyscale = smart_plan["keyscale"]
        timesignature = smart_plan["timesignature"]
        language = smart_plan["language"]
        instrumental = bool(smart_plan["instrumental"])
        inf = dict(smart_plan["inference"])
        # Allow explicit inference overrides if caller passed them
        for k in ("cfg_scale", "temperature", "top_p", "top_k", "min_p", "shift", "steps", "generate_audio_codes"):
            if body.get(k) is not None:
                inf[k] = body[k]
    else:
        bpm = max(40, min(240, int(body.get("bpm") or 120)))
        keyscale = (body.get("keyscale") or body.get("key") or "C major").strip()
        timesignature = str(body.get("timesignature") or "4").strip()
        language = (body.get("language") or "en").strip().lower()

    if GEN_LOCK.locked():
        set_progress("Queued (waiting for current job)", 1)
    async with GEN_LOCK:
        if _RESTORE_TASK and not _RESTORE_TASK.done():
            set_progress("Waiting for the previous job", 0)
            await _RESTORE_TASK
        ref_audio_name = None
        if ref_audio_bytes:
            ref_audio_name = await upload_input_audio_to_comfy(ref_audio_bytes, ref_audio_ext)
        try:
            mus_wf = build_acestep15_music_workflow(
                prompt,
                lyrics,
                duration=duration,
                bpm=bpm,
                keyscale=keyscale,
                timesignature=timesignature,
                language=language,
                seed=seed,
                instrumental=instrumental,
                cfg_scale=float(inf["cfg_scale"]),
                temperature=float(inf["temperature"]),
                top_p=float(inf["top_p"]),
                top_k=int(inf["top_k"]),
                min_p=float(inf["min_p"]),
                shift=float(inf["shift"]),
                steps=int(inf["steps"]),
                generate_audio_codes=bool(inf["generate_audio_codes"]),
                reference_audio_name=ref_audio_name,
            )
            tracks = await execute_comfy_workflow(mus_wf, timeout_sec=360)
        finally:
            if ref_audio_name:
                try:
                    (COMFY_DIR / "input" / ref_audio_name).unlink(missing_ok=True)
                except Exception:
                    pass

    audio_raw = tracks[0]

    # Lightweight local Audio Quality Intelligence + optional conservative polish
    qc = await asyncio.to_thread(audio_qc.analyze_audio, audio_raw, instrumental=instrumental)
    polish_actions: list[str] = []
    if auto_polish and qc.get("ok") and qc.get("flags"):
        audio_raw, polish_actions = await asyncio.to_thread(audio_qc.polish_audio_if_needed, audio_raw, qc)
        if polish_actions:
            qc = await asyncio.to_thread(audio_qc.analyze_audio, audio_raw, instrumental=instrumental)
    qc["polish_actions"] = polish_actions

    elapsed = time.perf_counter() - t0
    mode_tag = smart_plan["source"] if smart_plan else "raw"
    print(f"[BC-Music] Generated {duration:.0f}s ({bpm} BPM, {keyscale}, {mode_tag}, QC={qc.get('quality_score')}) via ace-step-1.5-turbo in {elapsed:.1f}s", flush=True)

    scheme = request.headers.get("X-Forwarded-Proto", request.scheme)
    base_url = f"{scheme}://{request.host}"
    created = int(time.time())
    gen_url = None
    if save_to_gen:
        gen_fname = f"mus_{created}_{uuid.uuid4().hex[:6]}.mp3"
        (GEN_DIR / gen_fname).write_bytes(audio_raw)
        gen_url = f"/gen/{gen_fname}"

    if response_format == "url":
        fname = f"{uuid.uuid4().hex}.mp3"
        (OUTPUT_CACHE_DIR / fname).write_bytes(audio_raw)
        entry: dict = {"url": f"{base_url}/v1/images/files/{fname}", "revised_prompt": prompt}
    else:
        entry = {"b64_json": base64.b64encode(audio_raw).decode("ascii"), "revised_prompt": prompt}

    # Persist to Adaptive Learning knowledge store (unreviewed by default; never auto-promoted)
    gen_id = music_intel.record_generation({
        "original_prompt": raw_prompt,
        "enhanced_tags": prompt,
        "lyrics": lyrics,
        "title": title,
        "genre": (smart_plan or {}).get("genre", ""),
        "mood": (smart_plan or {}).get("mood", ""),
        "bpm": bpm,
        "keyscale": keyscale,
        "timesignature": timesignature,
        "language": language,
        "duration": duration,
        "instrumental": instrumental or not bool(lyrics) or lyrics.strip().lower() == "[instrumental]",
        "inference_params": inf,
        "model_version": "ace-step-1.5-turbo",
        "seed": seed,
        "elapsed_sec": round(elapsed, 2),
        "playbook_modules": (smart_plan or {}).get("playbook_modules", []),
        "learned_refs": (smart_plan or {}).get("learned_refs", []),
        "source": mode_tag,
        "audio_qc": {"quality_score": qc.get("quality_score"), "flags": qc.get("flags", []), "polish_actions": polish_actions},
        "gen_url": gen_url,
    })

    smart_meta = {
        "enabled": bool(smart_plan),
        "source": mode_tag,
        "original_prompt": raw_prompt,
        "enhanced_tags": prompt,
        "producer_notes": (smart_plan or {}).get("producer_notes", ""),
        "playbook_modules": (smart_plan or {}).get("playbook_modules", []),
        "learned_refs": (smart_plan or {}).get("learned_refs", []),
        "genre": (smart_plan or {}).get("genre", ""),
        "timesignature": timesignature,
        "language": language,
        "inference": inf,
        "reference_audio": bool(ref_audio_bytes),
    }

    if gen_url:
        entry["gen_url"] = gen_url
    if title:
        entry["title"] = title
    if lyrics:
        entry["lyrics"] = lyrics
    entry["gen_id"] = gen_id
    entry["smart_produce"] = smart_meta
    entry["audio_qc"] = qc

    return web.json_response(
        {
            "created": created,
            "gen_id": gen_id,
            "model": "ace-step-1.5-turbo",
            "seed": seed,
            "elapsed_sec": round(elapsed, 2),
            "duration": duration,
            "bpm": bpm,
            "keyscale": keyscale,
            "timesignature": timesignature,
            "language": language,
            "instrumental": instrumental or not bool(lyrics) or lyrics.strip().lower() == "[instrumental]",
            "smart_produce": smart_meta,
            "audio_qc": qc,
            "data": [entry],
        }
    )


async def handle_music_plan(request: web.Request) -> web.Response:
    """Preview/inspect a Smart Produce plan without running ComfyUI audio generation."""
    body = await request.json()
    prompt = (body.get("prompt") or body.get("tags") or "").strip()
    lyrics = (body.get("lyrics") or "").strip()
    title = (body.get("title") or "").strip()
    instrumental = bool(body.get("instrumental"))
    duration = max(15.0, min(240.0, float(body.get("duration") or body.get("seconds") or 60.0)))
    if not prompt and not lyrics:
        return web.json_response({"error": {"message": "prompt or lyrics is required"}}, status=400)
    llm_model = await current_llm_model()
    plan = await music_intel.smart_produce(
        prompt or "modern studio song",
        lyrics=lyrics,
        title=title,
        duration=duration,
        instrumental=instrumental,
        body=body,
        llm_url=LLAMA_VISION_URL,
        llm_model=llm_model,
    )
    return web.json_response(plan)


async def handle_music_feedback(request: web.Request) -> web.Response:
    """Record user thumbs-up / thumbs-down feedback into the persistent music knowledge store."""
    body = await request.json()
    gen_id = (body.get("gen_id") or "").strip()
    rating = body.get("rating")
    note = body.get("note") or ""
    if not gen_id:
        return web.json_response({"error": {"message": "gen_id is required"}}, status=400)
    try:
        rec = music_intel.record_feedback(gen_id, rating, note)
    except ValueError as exc:
        return web.json_response({"error": {"message": str(exc)}}, status=400)
    if not rec:
        return web.json_response({"error": {"message": "generation not found"}}, status=404)
    return web.json_response({"ok": True, "gen_id": gen_id, "feedback": rec.get("feedback")})


async def handle_music_history(request: web.Request) -> web.Response:
    limit = int(request.query.get("limit", "30"))
    fb = request.query.get("feedback") or None
    return web.json_response({"generations": music_intel.list_generations(limit=limit, feedback_only=fb)})


async def handle_suggest_motion(request: web.Request) -> web.Response:
    body = await request.json()
    raw_img = body.get("image") or body.get("start_image")
    vid_model = resolve_video_model(body.get("model"))
    if not raw_img or not isinstance(raw_img, str):
        return web.json_response({"error": {"message": "image is required"}}, status=400)

    data_url = raw_img.strip()
    if not data_url.startswith("data:"):
        data_url = f"data:image/jpeg;base64,{data_url}"

    t0 = time.perf_counter()
    extra_vid = EXTRA_VIDEO.get(vid_model)
    wants_audio = not extra_vid
    if wants_audio:
        fallback = "Smooth cinematic camera push-in, natural lifelike subject movement, expressive gaze, subtle atmospheric motion and rich ambient foley sound"
        sys_msg = (
            f"You are {MOTION_DIRECTOR} writing an Image-to-Video + Synchronized Audio prompt for LTX-2.5. "
            "Look closely at the exact subjects, artistic style (e.g. claymation, photorealistic, anime, war film, sci-fi), "
            "objects, and lighting in the image. Output ONLY a single vivid 28-45 word prompt describing specific "
            "subject actions, camera choreography (e.g. slow dolly-in, sweeping crane shot, handheld tracking), environmental "
            "physics (smoke, hair, water, sparks, fabric), AND synchronized sound effects / ambient foley (e.g. distant rumble, tram bell, footsteps, rain, dialogue or music). "
            "Never add quotes, prefixes, explanations, or refusals."
        )
        user_msg = "Write one unique, vivid LTX-2.5 motion, camera choreography, and synchronized soundscape prompt for this exact image."
    else:
        fallback, sys_msg, user_msg = extra_vid["motion"]
    payload = {
        "model": await current_llm_model(),
        "messages": [
            {"role": "system", "content": sys_msg},
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": data_url}},
                    {"type": "text", "text": user_msg},
                ],
            },
        ],
        "max_tokens": 110,
        "temperature": 0.6,
        "chat_template_kwargs": {"enable_thinking": False, "reasoning_effort": "off"},
    }

    prompt_out = fallback
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as session:
            async with session.post(LLAMA_VISION_URL, json=payload) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    txt = (((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
                    txt = " ".join(txt.splitlines()).strip(" \"'`")
                    if len(txt) >= 15:
                        prompt_out = txt
    except Exception as exc:
        print(f"[BC-Video] Motion director fallback ({exc})", flush=True)

    elapsed = time.perf_counter() - t0
    print(f"[BC-Video] Auto-directed motion prompt in {elapsed:.2f}s: {prompt_out[:90]}", flush=True)
    return web.json_response({"prompt": prompt_out, "elapsed_sec": round(elapsed, 2)})


CHAT_SYNC_PATH = GEN_DIR / "badcherry_chat_sync.json"
CHAT_SYNC_LOCK = asyncio.Lock()


def _load_chat_sync_store() -> dict:
    if CHAT_SYNC_PATH.exists():
        try:
            raw = json.loads(CHAT_SYNC_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                return {
                    "conversations": raw.get("conversations") if isinstance(raw.get("conversations"), dict) else {},
                    "messages": raw.get("messages") if isinstance(raw.get("messages"), dict) else {},
                    "deleted": raw.get("deleted") if isinstance(raw.get("deleted"), dict) else {},
                }
        except Exception as exc:
            print(f"[BC-Sync] Failed reading sync store ({exc})", flush=True)
    return {"conversations": {}, "messages": {}, "deleted": {}}


def _save_chat_sync_store(store: dict) -> None:
    tmp = CHAT_SYNC_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(store, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, CHAT_SYNC_PATH)


async def handle_chat_sync_manifest(request: web.Request) -> web.Response:
    """Ultra-lightweight (~3 KB) manifest of conversation IDs -> lastModified + delete tombstones."""
    async with CHAT_SYNC_LOCK:
        store = _load_chat_sync_store()
        conv_manifest = {
            cid: int(c.get("lastModified") or 0)
            for cid, c in store["conversations"].items()
            if isinstance(c, dict)
        }
        deleted = store["deleted"]
    return web.json_response(
        {
            "convs": conv_manifest,
            "deleted": deleted,
            "updated_at": int(time.time() * 1000),
        }
    )


async def handle_chat_sync_pull(request: web.Request) -> web.Response:
    """Pull ONLY the requested conversation IDs and their messages (true delta sync)."""
    body = await request.json()
    want_ids = set(str(x) for x in (body.get("convIds") or []) if x)
    async with CHAT_SYNC_LOCK:
        store = _load_chat_sync_store()
        out_convs = [
            store["conversations"][cid]
            for cid in want_ids
            if cid in store["conversations"]
        ]
        out_msgs = [
            m
            for m in store["messages"].values()
            if isinstance(m, dict) and str(m.get("convId") or "") in want_ids
        ]
        deleted = store["deleted"]
    return web.json_response(
        {
            "conversations": out_convs,
            "messages": out_msgs,
            "deleted": deleted,
            "updated_at": int(time.time() * 1000),
        }
    )


async def handle_chat_sync_get(request: web.Request) -> web.Response:
    async with CHAT_SYNC_LOCK:
        store = _load_chat_sync_store()
    return web.json_response(
        {
            "conversations": list(store["conversations"].values()),
            "messages": list(store["messages"].values()),
            "deleted": store["deleted"],
            "updated_at": int(time.time() * 1000),
        }
    )


async def handle_chat_sync_post(request: web.Request) -> web.Response:
    body = await request.json()
    inc_convs = body.get("conversations") if isinstance(body.get("conversations"), list) else []
    inc_msgs = body.get("messages") if isinstance(body.get("messages"), list) else []
    inc_deleted = body.get("deleted") if isinstance(body.get("deleted"), dict) else {}

    async with CHAT_SYNC_LOCK:
        store = _load_chat_sync_store()
        convs: dict = store["conversations"]
        msgs: dict = store["messages"]
        deleted: dict = store["deleted"]
        changed = False

        # 1. Merge tombstones (explicit deletions)
        for cid, del_ts in inc_deleted.items():
            if not cid:
                continue
            ts = int(del_ts or 0)
            if ts > int(deleted.get(cid, 0)):
                deleted[cid] = ts
                changed = True

        # 2. Merge conversations by id (newest lastModified wins, unless tombstoned newer)
        for c in inc_convs:
            if not isinstance(c, dict) or not c.get("id"):
                continue
            cid = str(c["id"])
            c_mod = int(c.get("lastModified") or 0)
            if int(deleted.get(cid, 0)) > c_mod:
                continue
            cur = convs.get(cid)
            if cur is None or c_mod >= int(cur.get("lastModified") or 0):
                if cur != c:
                    convs[cid] = c
                    changed = True

        # Purge any stored conversations that are now tombstoned newer than their lastModified
        for cid in list(convs.keys()):
            if int(deleted.get(cid, 0)) > int(convs[cid].get("lastModified") or 0):
                del convs[cid]
                changed = True

        # 3. Merge messages by id (keep only messages belonging to non-deleted conversations)
        for m in inc_msgs:
            if not isinstance(m, dict) or not m.get("id"):
                continue
            mid = str(m["id"])
            mcid = str(m.get("convId") or "")
            if mcid and int(deleted.get(mcid, 0)) > int((convs.get(mcid) or {}).get("lastModified") or 0):
                continue
            cur = msgs.get(mid)
            if cur is None:
                msgs[mid] = m
                changed = True
            else:
                # Prefer copy with more children, longer content, or newer timestamp
                inc_ch = len(m.get("children") or []) if isinstance(m.get("children"), list) else 0
                cur_ch = len(cur.get("children") or []) if isinstance(cur.get("children"), list) else 0
                inc_len = len(str(m.get("content") or ""))
                cur_len = len(str(cur.get("content") or ""))
                inc_ts = int(m.get("timestamp") or 0)
                cur_ts = int(cur.get("timestamp") or 0)
                if (inc_ch, inc_len, inc_ts) > (cur_ch, cur_len, cur_ts):
                    msgs[mid] = m
                    changed = True

        # Purge messages for tombstoned conversations
        for mid in list(msgs.keys()):
            mcid = str(msgs[mid].get("convId") or "")
            if mcid and mcid not in convs and int(deleted.get(mcid, 0)) > 0:
                del msgs[mid]
                changed = True

        if changed:
            _save_chat_sync_store(store)
            print(f"[BC-Sync] Saved merged chat store: {len(convs)} convs, {len(msgs)} msgs", flush=True)

    if body.get("summary_only"):
        return web.json_response(
            {
                "ok": True,
                "saved_convs": len(convs),
                "saved_msgs": len(msgs),
                "deleted": deleted,
                "updated_at": int(time.time() * 1000),
            }
        )
    return web.json_response(
        {
            "conversations": list(convs.values()),
            "messages": list(msgs.values()),
            "deleted": deleted,
            "updated_at": int(time.time() * 1000),
        }
    )


# =============================================================================
# RESUMABLE SERVER-SIDE JOB RELAY (Survives Mobile App-Switching / Sleep!)
# =============================================================================
CHAT_JOBS: dict[str, dict] = {}
MEDIA_JOBS: dict[str, dict] = {}
JOB_TTL_SEC = 900  # 15 minutes


def _prune_old_jobs(store: dict[str, dict]) -> None:
    now = time.time()
    dead = [jid for jid, j in store.items() if j.get("done") and now - j.get("updated_at", now) > JOB_TTL_SEC]
    for jid in dead:
        store.pop(jid, None)
    if len(store) > 28:
        done_sorted = sorted(
            [(j.get("updated_at", 0), jid) for jid, j in store.items() if j.get("done")]
        )
        for _, jid in done_sorted[: max(0, len(store) - 24)]:
            store.pop(jid, None)


async def _run_chat_job(job_id: str, payload: dict) -> None:
    job = CHAT_JOBS.get(job_id)
    if not job:
        return
    try:
        timeout = aiohttp.ClientTimeout(total=None, sock_connect=15, sock_read=300)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(LLAMA_VISION_URL, json=payload) as resp:
                if resp.status != 200:
                    err_txt = (await resp.text())[:500]
                    job["error"] = f"HTTP {resp.status}: {err_txt}"
                else:
                    buf = b""
                    async for raw in resp.content.iter_any():
                        if not raw:
                            continue
                        buf += raw
                        # Split on complete SSE frames (\n\n or \r\n\r\n)
                        while True:
                            idx_lf = buf.find(b"\n\n")
                            idx_crlf = buf.find(b"\r\n\r\n")
                            if idx_lf == -1 and idx_crlf == -1:
                                break
                            if idx_crlf != -1 and (idx_lf == -1 or idx_crlf < idx_lf):
                                frame = buf[: idx_crlf + 4]
                                buf = buf[idx_crlf + 4 :]
                            else:
                                frame = buf[: idx_lf + 2]
                                buf = buf[idx_lf + 2 :]
                            if frame.strip():
                                job["chunks"].append(frame)
                                job["updated_at"] = time.time()
                                job["event"].set()
                                job["event"] = asyncio.Event()
                    if buf.strip():
                        job["chunks"].append(buf if buf.endswith(b"\n\n") else buf + b"\n\n")
                        job["updated_at"] = time.time()
                        job["event"].set()
                        job["event"] = asyncio.Event()
    except asyncio.CancelledError:
        job["cancelled"] = True
        raise
    except Exception as exc:
        job["error"] = str(exc)
    finally:
        job["done"] = True
        job["updated_at"] = time.time()
        job["event"].set()


async def handle_chat_job_create(request: web.Request) -> web.Response:
    if LLM_SWITCHING:
        return web.json_response({"error": {"message": "Model switch in progress. Please wait until ready."}}, status=409)
    _prune_old_jobs(CHAT_JOBS)
    payload = await request.json()
    job_id = uuid.uuid4().hex[:16]
    job = {
        "id": job_id,
        "chunks": [],
        "done": False,
        "cancelled": False,
        "error": None,
        "event": asyncio.Event(),
        "created_at": time.time(),
        "updated_at": time.time(),
        "task": None,
    }
    CHAT_JOBS[job_id] = job
    job["task"] = asyncio.create_task(_run_chat_job(job_id, payload))
    return web.json_response({"job_id": job_id})


async def handle_chat_job_stream(request: web.Request) -> web.StreamResponse:
    job_id = request.match_info["job_id"]
    job = CHAT_JOBS.get(job_id)
    if not job:
        return web.json_response({"error": {"message": "Chat job not found or expired"}}, status=404)

    try:
        cursor = max(0, int(request.query.get("after", "0")))
    except ValueError:
        cursor = 0

    resp = web.StreamResponse(
        status=200,
        headers={
            "Content-Type": "text/event-stream; charset=utf-8",
            "Cache-Control": "no-cache, no-store",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "Access-Control-Allow-Origin": "*",
        },
    )
    await resp.prepare(request)

    try:
        while True:
            chunks = job["chunks"]
            while cursor < len(chunks):
                await resp.write(chunks[cursor])
                cursor += 1
            if job["done"]:
                if job["error"] and cursor == 0:
                    err_frame = f"data: {json.dumps({'error': {'message': job['error']}})}\n\n".encode("utf-8")
                    await resp.write(err_frame)
                break
            ev = job["event"]
            try:
                await asyncio.wait_for(ev.wait(), timeout=15.0)
            except asyncio.TimeoutError:
                # Keepalive SSE comment so mobile/Tailscale proxies never idle-close
                await resp.write(b": keepalive\n\n")
    except (ConnectionResetError, asyncio.CancelledError, aiohttp.ClientError, Exception):
        # Client disconnected (e.g. phone switched apps) — background job keeps running untouched!
        pass
    try:
        await resp.write_eof()
    except Exception:
        pass
    return resp


async def handle_chat_job_cancel(request: web.Request) -> web.Response:
    job_id = request.match_info["job_id"]
    job = CHAT_JOBS.get(job_id)
    if job and job.get("task") and not job["task"].done():
        job["task"].cancel()
    return web.json_response({"ok": True})


async def _run_media_job(job_id: str, kind: str, body: dict) -> None:
    job = MEDIA_JOBS.get(job_id)
    if not job:
        return
    try:
        endpoint = (
            "/v1/videos/generations" if kind == "video"
            else "/v1/audio/generations" if kind == "music"
            else "/v1/images/edits" if kind == "edit"
            else "/v1/images/generations"
        )
        timeout = aiohttp.ClientTimeout(total=600)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(f"http://127.0.0.1:{PORT}{endpoint}", json=body) as resp:
                data = await resp.json()
                if resp.status != 200 or data.get("error"):
                    job["error"] = (data.get("error") or {}).get("message") or f"HTTP {resp.status}"
                else:
                    job["result"] = data
    except asyncio.CancelledError:
        job["cancelled"] = True
        raise
    except Exception as exc:
        job["error"] = str(exc).strip() or f"{type(exc).__name__}: media request did not finish"
    finally:
        job["done"] = True
        job["updated_at"] = time.time()


async def handle_media_job_create(request: web.Request) -> web.Response:
    _prune_old_jobs(MEDIA_JOBS)
    body = await request.json()
    kind = str(body.pop("_kind", "image")).lower()
    job_id = uuid.uuid4().hex[:16]
    job = {
        "id": job_id,
        "kind": kind,
        "done": False,
        "cancelled": False,
        "result": None,
        "error": None,
        "created_at": time.time(),
        "updated_at": time.time(),
        "task": None,
    }
    MEDIA_JOBS[job_id] = job
    if not GEN_LOCK.locked():
        MEDIA_PROGRESS.update(pct=0, stage="Starting", t=time.time())
        MEDIA_PROGRESS["pass"] = 0
    job["task"] = asyncio.create_task(_run_media_job(job_id, kind, body))
    return web.json_response({"job_id": job_id})


async def handle_media_job_cancel(request: web.Request) -> web.Response:
    job_id = request.match_info["job_id"]
    job = MEDIA_JOBS.get(job_id)
    if not job:
        return web.json_response({"ok": True, "already_gone": True})
    job["cancelled"] = True
    job["error"] = "Cancelled by user"
    job["done"] = True
    job["updated_at"] = time.time()
    task = job.get("task")
    if task and not task.done():
        task.cancel()
    # Only interrupt ComfyUI if no older active job owns the GPU
    has_older_active = any(
        jid != job_id and not j.get("done") and not j.get("cancelled") and j.get("created_at", 0) < job.get("created_at", 0)
        for jid, j in MEDIA_JOBS.items()
    )
    if not has_older_active:
        await _interrupt_comfyui(_CURRENT_PROMPT_ID)
    return web.json_response({"ok": True, "cancelled": job_id})


async def handle_media_job_status(request: web.Request) -> web.Response:
    job_id = request.match_info["job_id"]
    job = MEDIA_JOBS.get(job_id)
    if not job:
        return web.json_response({"error": {"message": "Media job not found or expired"}}, status=404)
    return web.json_response(
        {
            "job_id": job_id,
            "done": job["done"],
            "error": job["error"],
            "result": job["result"],
            "progress": None if job["done"] else {"pct": MEDIA_PROGRESS["pct"], "stage": MEDIA_PROGRESS["stage"],
                                                  "elapsed": round(time.time() - job["created_at"], 1)},
        }
    )


ALLOWED_LLM_MODELS = (
    "Qwen4-35B-A3B-Heretic-v2-GSQ-RCO-IQ3_XXS",
    "Qwen4-35B-A3B-AtomicChat-IQ4_XS",
    "Qwen4-35B-A3B-Heretic-IQ4_XS",
    "Huihui-Qwen3.8-27B-abliterated-Q4_K",
)


async def current_llm_model() -> str:
    """Keep helpers aligned with the router after bridge restarts or external switches."""
    global LLAMA_MODEL_ID
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=6)) as session:
        async with session.get(f"{LLAMA_BASE_URL}/models") as response:
            response.raise_for_status()
            data = await response.json()
    for item in data.get("data") or []:
        status = item.get("status")
        status = status.get("value") if isinstance(status, dict) else status
        if status == "loaded" and item.get("id") in ALLOWED_LLM_MODELS:
            LLAMA_MODEL_ID = item["id"]
            break
    return LLAMA_MODEL_ID


async def handle_llm_active(request: web.Request) -> web.Response:
    global LLAMA_MODEL_ID
    models_out = []
    active_id = None
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=6)) as session:
            async with session.get(f"{LLAMA_BASE_URL}/models") as r:
                r.raise_for_status()
                if r.status == 200:
                    mj = await r.json()
                    for item in mj.get("data") or []:
                        mid = item.get("id")
                        st = item.get("status", {}).get("value") if isinstance(item.get("status"), dict) else item.get("status")
                        n_ctx = (item.get("meta") or {}).get("n_ctx")
                        models_out.append({"id": mid, "status": st, "n_ctx": n_ctx})
                        if st == "loaded" and mid:
                            active_id = mid
                            LLAMA_MODEL_ID = mid
    except Exception as exc:
        return web.json_response({"active": active_id, "models": models_out, "error": str(exc)}, status=500)
    return web.json_response({"active": active_id, "selected": LLAMA_MODEL_ID, "switching": LLM_SWITCHING, "models": models_out})


async def handle_llm_switch(request: web.Request) -> web.Response:
    global LLM_SWITCHING
    if LLM_SWITCHING or GEN_LOCK.locked() or any(not j.get("done") for j in CHAT_JOBS.values()):
        return web.json_response({"error": {"message": "Finish the current generation or model switch first."}}, status=409)
    LLM_SWITCHING = True
    try:
        return await _switch_llm(request)
    except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
        return web.json_response({"error": {"message": f"Model switch failed: {exc or 'request timed out'}. Please retry."}}, status=502)
    finally:
        LLM_SWITCHING = False


async def _switch_llm(request: web.Request) -> web.Response:
    global LLAMA_MODEL_ID, _LAST_YIELDED_MODEL_ID
    try:
        body = await request.json()
    except (ValueError, TypeError):
        return web.json_response({"error": {"message": "Expected a JSON object with a model name."}}, status=400)
    target = body.get("model") if isinstance(body, dict) else None
    target = target.strip() if isinstance(target, str) else ""
    if target not in ALLOWED_LLM_MODELS:
        return web.json_response(
            {"error": {"message": f"Unsupported LLM model '{target}'. Allowed: {', '.join(ALLOWED_LLM_MODELS)}"}},
            status=400,
        )

    t0 = time.perf_counter()
    async with GEN_LOCK:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=180)) as session:
            # Check currently loaded models
            async with session.get(f"{LLAMA_BASE_URL}/models") as mr:
                mr.raise_for_status()
                mj = await mr.json()

            already_loaded = False
            to_unload = []
            for item in mj.get("data") or []:
                mid = item.get("id")
                st = item.get("status", {}).get("value") if isinstance(item.get("status"), dict) else item.get("status")
                if mid == target and st == "loaded":
                    already_loaded = True
                elif st in ("loaded", "loading", "unloading") and mid:
                    to_unload.append(mid)

            if already_loaded and not to_unload:
                LLAMA_MODEL_ID = target
                _LAST_YIELDED_MODEL_ID = target
                return web.json_response(
                    {"ok": True, "model": target, "elapsed_sec": 0.0, "already_loaded": True}
                )

            # Refuse to interrupt direct chat clients or jobs submitted directly to ComfyUI.
            for old_id in to_unload:
                async with session.get(f"{LLAMA_BASE_URL}/slots", params={"model": old_id}) as slots:
                    slots.raise_for_status()
                    if any(slot.get("is_processing") for slot in await slots.json()):
                        return web.json_response({"error": {"message": "A chat is still generating. Try again when it finishes."}}, status=409)
            async with session.get(f"{COMFY_URL}/queue") as queue_response:
                queue_response.raise_for_status()
                queue = await queue_response.json()
                if queue.get("queue_running") or queue.get("queue_pending"):
                    return web.json_response({"error": {"message": "An image or video is still generating. Try again when it finishes."}}, status=409)
            await free_comfyui_vram()
            await wait_for_comfy_vram_release()
            for old_id in to_unload:
                print(f"[BC-LLM] Unloading {old_id} before switching to {target}...", flush=True)
                async with session.post(f"{LLAMA_BASE_URL}/models/unload", json={"model": old_id}) as ur:
                    ur.raise_for_status()
                    await ur.read()

            if to_unload:
                for _ in range(40):
                    await asyncio.sleep(0.25)
                    async with session.get(f"{LLAMA_BASE_URL}/models") as chk:
                        if chk.status == 200:
                            cj = await chk.json()
                            busy = any(
                                (it.get("status", {}).get("value") if isinstance(it.get("status"), dict) else it.get("status"))
                                in ("loaded", "loading", "unloading")
                                for it in (cj.get("data") or [])
                            )
                            if not busy:
                                break
                else:
                    return web.json_response({"error": {"message": "Previous model did not finish unloading. Please retry."}}, status=504)
                await asyncio.sleep(0.3)

            print(f"[BC-LLM] Loading {target} into GPU VRAM...", flush=True)
            async with session.post(f"{LLAMA_BASE_URL}/models/load", json={"model": target}) as lr:
                if lr.status != 200:
                    err_txt = (await lr.text())[:400]
                    return web.json_response({"error": {"message": f"Failed to trigger load for {target}: {err_txt}"}}, status=500)

            n_ctx = None
            loaded_ok = False
            for _ in range(600):  # up to 5 minutes: cold reloads after a video can exceed 60 s
                await asyncio.sleep(0.5)
                async with session.get(f"{LLAMA_BASE_URL}/models") as chk:
                    if chk.status == 200:
                        cj = await chk.json()
                        for it in cj.get("data") or []:
                            if it.get("id") == target:
                                st = it.get("status", {}).get("value") if isinstance(it.get("status"), dict) else it.get("status")
                                if st == "loaded":
                                    n_ctx = (it.get("meta") or {}).get("n_ctx")
                                    loaded_ok = True
                                    break
                                if st == "failed":
                                    return web.json_response(
                                        {"error": {"message": f"llama-server failed loading {target}: {it.get('status')}"}},
                                        status=500,
                                    )
                if loaded_ok:
                    break

            if not loaded_ok:
                return web.json_response({"error": {"message": f"Timed out waiting for {target} to finish loading"}}, status=504)

            LLAMA_MODEL_ID = target
            _LAST_YIELDED_MODEL_ID = target
            elapsed = round(time.perf_counter() - t0, 2)
            print(f"[BC-LLM] Switched active model to {target} (n_ctx={n_ctx}) in {elapsed:.2f}s", flush=True)
            return web.json_response({"ok": True, "model": target, "elapsed_sec": elapsed, "n_ctx": n_ctx})


async def handle_serve_file(request: web.Request) -> web.StreamResponse:
    fname = os.path.basename(request.match_info["filename"])
    fpath = OUTPUT_CACHE_DIR / fname
    if not fpath.exists():
        raise web.HTTPNotFound()
    low = fname.lower()
    ctype = (
        "video/mp4" if low.endswith(".mp4")
        else "audio/mpeg" if low.endswith(".mp3")
        else "audio/wav" if low.endswith(".wav")
        else "image/png"
    )
    return web.FileResponse(fpath, headers={"Content-Type": ctype})


def create_app() -> web.Application:
    app = web.Application(middlewares=[cors_middleware], client_max_size=128 * 1024 * 1024)
    for prefix in ("", "/bc-image"):
        app.router.add_get(f"{prefix}/health", handle_health)
        app.router.add_get(f"{prefix}/v1/models", handle_models)
        app.router.add_post(f"{prefix}/v1/images/generations", handle_generations)
        app.router.add_post(f"{prefix}/v1/images/edits", handle_edits)
        app.router.add_post(f"{prefix}/v1/videos/generations", handle_videos)
        app.router.add_post(f"{prefix}/v1/audio/generations", handle_music)
        app.router.add_post(f"{prefix}/v1/audio/plan", handle_music_plan)
        app.router.add_post(f"{prefix}/v1/audio/feedback", handle_music_feedback)
        app.router.add_get(f"{prefix}/v1/audio/history", handle_music_history)
        app.router.add_post(f"{prefix}/v1/videos/suggest-motion", handle_suggest_motion)
        app.router.add_get(f"{prefix}/v1/chats/sync", handle_chat_sync_get)
        app.router.add_post(f"{prefix}/v1/chats/sync", handle_chat_sync_post)
        app.router.add_get(f"{prefix}/v1/chats/sync/manifest", handle_chat_sync_manifest)
        app.router.add_post(f"{prefix}/v1/chats/sync/pull", handle_chat_sync_pull)
        app.router.add_post(f"{prefix}/v1/chat/jobs", handle_chat_job_create)
        app.router.add_get(f"{prefix}/v1/chat/jobs/{{job_id}}/stream", handle_chat_job_stream)
        app.router.add_post(f"{prefix}/v1/chat/jobs/{{job_id}}/cancel", handle_chat_job_cancel)
        app.router.add_post(f"{prefix}/v1/media/jobs", handle_media_job_create)
        app.router.add_get(f"{prefix}/v1/media/jobs/{{job_id}}", handle_media_job_status)
        app.router.add_post(f"{prefix}/v1/media/jobs/{{job_id}}/cancel", handle_media_job_cancel)
        app.router.add_get(f"{prefix}/v1/llm/active", handle_llm_active)
        app.router.add_post(f"{prefix}/v1/llm/switch", handle_llm_switch)
        app.router.add_get(f"{prefix}/v1/images/files/{{filename}}", handle_serve_file)
        app.router.add_get(f"{prefix}/models", handle_models)
        app.router.add_post(f"{prefix}/images/generations", handle_generations)
        app.router.add_post(f"{prefix}/images/edits", handle_edits)
        for method, path, handler in EXTRA_ROUTES:
            app.router.add_route(method, f"{prefix}{path}", handler)
        app.router.add_post(f"{prefix}/videos/generations", handle_videos)
        app.router.add_post(f"{prefix}/audio/generations", handle_music)
        app.router.add_post(f"{prefix}/videos/suggest-motion", handle_suggest_motion)
        app.router.add_get(f"{prefix}/chats/sync", handle_chat_sync_get)
        app.router.add_post(f"{prefix}/chats/sync", handle_chat_sync_post)
        app.router.add_get(f"{prefix}/chats/sync/manifest", handle_chat_sync_manifest)
        app.router.add_post(f"{prefix}/chats/sync/pull", handle_chat_sync_pull)
    return app


# A local add-on file, if there is one, fills in the EXTRA_* tables and HOOKS above.
_ADDONS = Path(__file__).with_name("stotle_media_addons.py")
if _ADDONS.exists():
    exec(compile(_ADDONS.read_text(encoding="utf-8"), str(_ADDONS), "exec"), globals())


if __name__ == "__main__":
    print(f"[Stotle Media] OpenAI Image Bridge listening on http://{HOST}:{PORT}/v1", flush=True)
    web.run_app(create_app(), host=HOST, port=PORT, print=None)
