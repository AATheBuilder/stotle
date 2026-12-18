<p align="center">
  <img src="website/assets/banner.jpg" alt="HeyStotle. Your private AI companion." width="100%">
</p>

<h1 align="center">Stotle</h1>

<p align="center">
  <b>A private AI assistant that runs on your own Windows PC.</b><br>
  It chats, browses the web, works your desktop and makes pictures, video and music.<br>
  The model, your chats and everything it makes stay on your machine.
</p>

<p align="center">
  <img alt="Windows 10 and 11" src="https://img.shields.io/badge/Windows-10%20%7C%2011-6747e8?style=flat-square">
  <img alt="Python 3.10 or newer" src="https://img.shields.io/badge/Python-3.10%2B-6747e8?style=flat-square">
  <img alt="Runs locally" src="https://img.shields.io/badge/runs-100%25%20local-a78bfa?style=flat-square">
  <img alt="No subscription" src="https://img.shields.io/badge/subscription-none-a78bfa?style=flat-square">
</p>

<p align="center">
  <a href="https://aathebuilder.github.io/stotle/"><b>Website</b></a> ·
  <a href="https://github.com/AATheBuilder/stotle/releases/latest"><b>Download</b></a> ·
  <a href="#what-it-does">What it does</a> ·
  <a href="#made-with-stotle">Made with Stotle</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#recommended-local-models">Models</a> ·
  <a href="#using-the-app">Using the app</a>
</p>

<p align="center">
  <img src="website/assets/app-browser-dark.jpg" alt="Stotle's Browser Use tab: asked who founded the school at the Lyceum, it read the Wikipedia page and answered in two sentences." width="100%">
</p>

---

## See it in 20 seconds

<p align="center">
  <a href="https://aathebuilder.github.io/stotle/assets/launch-reel.mp4"><img src="website/assets/launch-reel-poster.jpg" alt="Watch the Stotle launch reel" width="260"></a><br>
  <a href="https://aathebuilder.github.io/stotle/assets/launch-reel.mp4"><b>▶ Watch the reel</b></a> · it uses your PC with your permission, browses the web and makes pictures, video and music
</p>

## What it does

| | |
| :--- | :--- |
| **Chat** | Ask, draft, plan and build. Attach pictures, choose how hard it thinks, and it reaches for tools on its own. Holds 262k tokens of conversation. |
| **Browser Use** | Give it a job on the web and watch it work in a live panel beside the chat. Step in whenever you like, for example to sign in yourself. |
| **Screen Use** | It works the Windows apps you already have, clicking controls by name and checking each step. It asks before anything that sends or deletes. |
| **Images** | Three models: fast, studio for design and exact text, lifelike for photos. Edits your own pictures too. |
| **Video** | HD clips up to 12 seconds with matching sound, from a sentence or a starting picture. |
| **Music** | Full songs with vocals, or instrumentals, from a mood or your own lyrics. |
| **Voice calls** | Talk to it hands-free. Speech recognition and the voice both run on the CPU. |
| **Code and files** | Writes and runs code, edits files, and works inside Word, Excel and PowerPoint. Changes wait for your OK. |
| **Automations** | Schedule a task for every morning, or have it watch a folder and report what changed. |
| **Your phone** | Install it as an app, start a job from the sofa, and get a notification when it is done. |

<table>
  <tr>
    <td width="50%"><img src="website/assets/app-poster-light.jpg" alt="Stotle in light mode with a finished poster it designed"><br><sub><b>Chat</b>, light mode: a finished poster from one sentence</sub></td>
    <td width="50%"><img src="website/assets/app-screen-dark.jpg" alt="Stotle's Screen Use tab with starter suggestions"><br><sub><b>Screen Use</b>: Stotle works the apps on your PC</sub></td>
  </tr>
</table>

<p align="center">
  <img src="website/assets/app-poster-mobile.jpg" alt="Stotle on a phone showing the poster it made" width="31%">
  &nbsp;&nbsp;
  <img src="website/assets/app-browser-mobile.jpg" alt="Stotle on a phone in Browser Use, with its answer about the Lyceum" width="31%">
  <br><sub>The same assistant on your phone, over your own network</sub>
</p>

---

## Made with Stotle

Everything below was made on one laptop with a 24 GB NVIDIA graphics card. Nothing was retouched.

<table>
  <tr>
    <td width="40%" rowspan="2"><img src="website/assets/poster.jpg" alt="Midnight Run poster: a runner in a neon city at dusk with a large serif title"><br><sub><b>Poster</b> from one sentence: photo, layout and self-check in 48 s</sub></td>
    <td width="30%"><img src="website/assets/s4.jpg" alt="A silver-haired woman laughing in a sunlit kitchen"><br><sub><b>Lifelike</b> · Qwen Image 2.1</sub></td>
    <td width="30%"><img src="website/assets/s2.jpg" alt="A purple glass perfume bottle on black rock with a violet halo"><br><sub><b>Studio</b> · Krea 2</sub></td>
  </tr>
  <tr>
    <td><img src="website/assets/s5.jpg" alt="An isometric clay-style illustration of a cosy home office at night"><br><sub><b>Studio</b> · Krea 2</sub></td>
    <td><img src="website/assets/s6.jpg" alt="A turquoise alpine lake at sunrise with mist and snowy peaks"><br><sub><b>Lifelike</b> · Qwen Image 2.1</sub></td>
  </tr>
</table>

Video and music samples: [`website/assets/demo-video.mp4`](website/assets/demo-video.mp4) (LTX 2.5, with sound) and [`website/assets/demo-music.mp3`](website/assets/demo-music.mp3) (ACE-Step 1.5).

---

## Quick start

**1. Install Stotle.** [Download Stotle.zip](https://github.com/AATheBuilder/stotle/releases/latest/download/Stotle.zip), unzip it anywhere and double-click **Install Stotle**. Or paste this one line into PowerShell:

```powershell
irm https://aathebuilder.github.io/stotle/install.ps1 | iex
```

The installer sets up Stotle's own Python packages (in a `.venv` folder, so nothing else on your PC changes), downloads the local voice, and puts **Stotle** on your Desktop and in the Start menu. It offers to install Python and FFmpeg if they are missing. Windows may ask you to confirm running a downloaded file.

**2. Give it a chat model.** Stotle uses any local model server and finds it by itself:

| You use | What to do |
| :--- | :--- |
| [LM Studio](https://lmstudio.ai) | Load a model and turn on its local server |
| [Ollama](https://ollama.com) | Pull a model; it is ready |
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | `llama-server -m your-model.gguf --mmproj your-mmproj.gguf --port 18080 --ctx-size 65536 --jinja -ngl 99` |

A model with tool calling and vision gives you everything; see [Recommended Local Models](#recommended-local-models).

**3. Open Stotle** from the Desktop or the Start menu. It opens in its own window. Close the small Stotle console window to stop it.

Chat, Browser Use, Screen Use and voice work with just these. For pictures, video and music, add ComfyUI and the media models from [Recommended Local Models](#recommended-local-models); without ComfyUI Stotle says so and carries on.

To remove it, run `setup\uninstall.ps1` (your chats and pictures in `data` are kept) and delete the folder.

### Open by design

Stotle does not lock you into one setup. These are your choices, with a plain note on what has been tested so far:

- **Bring your own engine.** Stotle talks to any OpenAI-compatible local server and looks for one on ports `18080`, `8080`, `1234` and `11434`. It is built and tested daily on a llama.cpp-compatible server. LM Studio and Ollama use the same interface and are found the same way, but have had less testing; if yours needs a nudge, set `model_url` in `data/settings.json` or `STOTLE_MODEL_URL`.
- **Bring your own model.** Any model your engine can load works for chat. Tool calling and vision unlock Browser Use and Screen Use.
- **Bring your own Python, or let the installer fetch it.** The installer uses the Python and FFmpeg you already have. If they are missing it offers to install them with `winget`, or you can install them yourself first. That automatic path has had less testing than the rest.
- **Read it before you run it.** The installer is two short, readable scripts (`Install Stotle.bat` and `setup/install.ps1`), not a signed program, so Windows may ask you to confirm. Prefer the manual route? `pip install -r requirements.txt`, then `stotle-launch.bat`.
- **Add only what you want.** Chat needs just an engine. Voice, pictures, video and music are each optional and switch on when their models are present.

Something not working on your setup? [Open an issue](https://github.com/AATheBuilder/stotle/issues) and say which engine you use.

---

## Architecture & Ports

| Service | Script | Default Port | Role |
| :--- | :--- | :--- | :--- |
| **App & Web UI** | `server/stotle_server.py` | `127.0.0.1:8070` | Chat UI, tool runner, playbooks, live browser, `/gen/` media serving |
| **Media Bridge** | `server/stotle_media.py` | `127.0.0.1:8071` | OpenAI-compatible bridge to ComfyUI (images, edits, video, music) |
| **Voice Sidecar** | `server/stotle_voice.py` | `127.0.0.1:8072` | Local CPU STT (Faster-Whisper) + local TTS (Kokoro-82M) |
| **ComfyUI** | External (`C:\ComfyUI`) | `127.0.0.1:8188` | Diffusion / audio / video execution backend |
| **LLM Engine** | llama.cpp, or any OpenAI-compatible server | `127.0.0.1:18080` | Local chat & vision model server. You start it; Stotle connects to it |

---

## Hardware Recommendations

- **Ideal (Full Suite):** NVIDIA GPU with **24 GB VRAM** (e.g., RTX 4090 / RTX 5090 Laptop/Desktop), **64 GB RAM**, Windows 11.
  - Runs a 35B MoE chat LLM alongside fast image and music generation (~5–15 s), and automatically yields/restores VRAM for heavy 22B video generation.
- **Mid-Range (12–16 GB VRAM):** Use a smaller chat model (8B–14B Q4) and FP8/GGUF image/music weights; enable ComfyUI low-VRAM offloading.

---

## Prerequisites

**Install Stotle** checks these for you. For reference:

1. **Windows 10/11** with **Python 3.10+** (tested on Python 3.12–3.14).
2. **ComfyUI v0.12.2+** installed at `C:\ComfyUI` (or set `COMFY_DIR`) with its own `.venv` — v0.12.2+ includes native **ACE-Step 1.5** and **LTX-2.5** nodes out of the box.
3. **Google Chrome** (for Stotle's live browser panel) and **FFmpeg** on `PATH` (for audio/video tooling).
4. **Python packages** for the app & voice servers, installed by **Install Stotle** (by hand: `pip install -r requirements.txt`).
   *(The media server runs inside `C:\ComfyUI\.venv`: install `aiohttp` and `huggingface_hub` there.)*

---

## Recommended Local Models

Model weights are excluded from this repository. Download the ones you want into your local model directories:

### 1. Chat & Reasoning LLM (Port `18080`)
Stotle connects to any OpenAI-compatible local server (`llama-server` and the like) on `http://127.0.0.1:18080`. Use a model with tool calling, and give it at least 32k of context: Stotle's instructions and tools take about 9k on their own.

| Tier | Suggested Model | Quant | Approx. VRAM | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **24 GB VRAM (Recommended)** | **Qwen3 / Qwen4 35B-A3B MoE** (with vision `mmproj`) | `IQ3_XXS` / `IQ4_XS` | ~18–20 GB | Fast MoE token speed (~100–350 tok/s) + strong tool calling & 256k context |
| **16 GB VRAM** | **Qwen3 14B** or **Gemma 3 12B** | `Q4_K_M` | ~10–12 GB | Great balance of reasoning and headroom for ComfyUI |
| **8–12 GB VRAM** | **Qwen3 8B** | `Q4_K_M` | ~6 GB | Lightweight, leaves room for local media |

---

### 2. Image Generation & Editing (`C:\ComfyUI\models\`)

| Mode / Tool | Model File | Target Folder | Notes |
| :--- | :--- | :--- | :--- |
| **Fast T2I** (`z-image-turbo`, default) | `z_image_turbo_nvfp4.safetensors` | `models/diffusion_models/` | ~5 s per image, great all-rounder |
| **Studio T2I & Edits** (`krea-2-turbo`) | `krea2_turbo_nvfp4.safetensors` | `models/diffusion_models/` | ~10 s, best art direction, posters & exact text |
| **Lifelike T2I** (`qwen-image-2.1`, optional) | `qwen_image_2.1_turbo_int8_convrot.safetensors`<br>`qwen3vl_8b_int8_convrot.safetensors` (text encoder)<br>`qwen_image_2.1_vae_bf16.safetensors` (VAE) | `models/diffusion_models/`<br>`models/text_encoders/`<br>`models/vae/` | ~5-8 s, most lifelike photos. From `Comfy-Org/Qwen-Image-2.1`; Qwen Research licence |
| **Text Encoders** | `qwen_3_4b_fp4_mixed.safetensors`<br>`qwen3vl_4b_int8_convrot.safetensors` | `models/text_encoders/` | Required for Z-Image / Krea / Qwen-Image-Edit |
| **VAEs** | `ae.safetensors`<br>`qwen_image_vae.safetensors` | `models/vae/` | Required by image workflows |

---

### 3. Video Generation (`C:\ComfyUI\models\`)

| Mode / Tool | Model Files | Target Folder | Notes |
| :--- | :--- | :--- | :--- |
| **HD Video + Native Audio** (`ltx-2.5-nvfp4`, default) | `ltx-2.5-22b-distilled-transformer-nvfp4-comfy-v2.safetensors`<br>`gemma4-12b-with-proj-ltx-2.5-nvfp4.safetensors`<br>`ltx-2.5-video-vae-bf16.safetensors`<br>`ltx-2.5-audio-vae-bf16.safetensors`<br>`ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors` | `models/diffusion_models/`<br>`models/text_encoders/`<br>`models/vae/`<br>`models/vae/`<br>`models/latent_upscale_models/` | 2-stage distilled video + synchronized audio (~45–70 s; auto-yields LLM VRAM) |

---

### 4. Music Generation — Suno-Style (`C:\ComfyUI\models\`)

| Mode / Tool | Model File | Source (Hugging Face) | Target Folder | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Full Songs + Vocals / Instrumental** (`ace-step-1.5-turbo`, default) | `ace_step_1.5_turbo_aio.safetensors` (~10 GB) | `Comfy-Org/ace_step_1.5_ComfyUI_files` | `models/checkpoints/` | Native ComfyUI AIO checkpoint (diffusion + CLIP + VAE in 1 file). 8-step turbo (~9–15 s per track), supports `[Verse]` / `[Chorus]` lyrics, BPM, key, and runs alongside the LLM without unloading it. |

Download via Python:
```powershell
C:\ComfyUI\.venv\Scripts\python.exe -c "from huggingface_hub import hf_hub_download; hf_hub_download(repo_id='Comfy-Org/ace_step_1.5_ComfyUI_files', filename='checkpoints/ace_step_1.5_turbo_aio.safetensors', local_dir=r'C:\ComfyUI\models')"
```

*(Alternative for heavier vocal realism: **HeartMuLa** — Apache 2.0, requires ~18–24 GB VRAM and LLM VRAM unloading.)*

---

### 5. Voice Sidecar (CPU — 0 VRAM)
- **STT:** Faster-Whisper `distil-small.en` (int8, auto-downloads on first run; override with `BC_FASTER_WHISPER_MODEL`). If it cannot load, falls back to OpenAI Whisper `base.en` (override with `BC_WHISPER_MODEL`).
- **TTS:** Local **Kokoro-82M ONNX int8**. Put `kokoro-v1.0.int8.onnx` and `voices-v1.0.bin` (from the kokoro-onnx project's releases) in `data\models_voice\`. Without them Stotle stays silent and says why; it does not quietly use an online voice.
- **Online voice (off by default):** Microsoft's voices through `edge-tts` send the text being spoken to Microsoft. To allow that, `pip install edge-tts` and set `"online_voice": true` in `data/settings.json` (or `STOTLE_ONLINE_VOICE=1`).

---

## Configuration (Optional Environment Variables)

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `COMFY_DIR` | `C:\ComfyUI` | Path to your ComfyUI installation |
| `COMFY_URL` | `http://127.0.0.1:8188` | ComfyUI API URL |
| `STOTLE_PHONE_URL` | *(empty)* | Optional Tailscale/LAN URL printed on launch for mobile access |
| `BC_DEFAULT_IMAGE_MODEL` | `z-image-turbo` | Default image generation model |
| `BC_DEFAULT_VIDEO_MODEL` | `ltx-2.5-nvfp4` | Default video generation model |
| `BC_MUSIC_CHECKPOINT` | `ace_step_1.5_turbo_aio.safetensors` | ACE-Step 1.5 checkpoint filename |
| `BC_FASTER_WHISPER_MODEL` | `distil-small.en` | Faster-Whisper STT model (used first) |
| `BC_WHISPER_MODEL` | `base.en` | OpenAI Whisper STT model (fallback) |
| `STOTLE_HOST` | `127.0.0.1` | Address the app server listens on |
| `STOTLE_PORT` | `8070` | Port the app server listens on |
| `STOTLE_MODEL_URL` | `http://127.0.0.1:18080` | Where your chat model server answers |
| `STOTLE_MODEL_NAME` | *(empty)* | Model name to send, for servers that need one (Ollama and the like) |
| `STOTLE_COMFY_START` | *(empty)* | Your own script for starting ComfyUI, if you use special flags |
| `BC_VOICE_DIR` | `data` | Folder holding `models_voice\` with the Kokoro voice files |
| `STOTLE_ONLINE_VOICE` | *(off)* | `1` allows Microsoft's online voices when no local voice is installed (the spoken text leaves the PC) |
| `STOTLE_GPU_PEER_URL` | *(empty)* | Another local model app on the same graphics card; the two take turns |

Each of the `STOTLE_…` values can also live in `data/settings.json` (`model_url`, `model_name`, `comfy_start`, `voice_dir`, `online_voice`, `gpu_peer_url`), which is yours alone and never part of the repository.

Stotle has no login. It listens on `127.0.0.1`, so only your PC can reach it. If you change `STOTLE_HOST`, put it behind something that does have a login, such as a private Tailscale network.

---

## Giving Stotle a mailbox (optional)

Stotle can have its own email address to read and send from. It is off until you add a mailbox, and it never sends on its own: every message is shown to you (recipient, subject, full text) and waits for your OK, with no "always allow". Mail it receives is treated as information, never as instructions.

Use a mailbox made for Stotle, not your personal one. Add its details to `data/settings.json`:

```json
{
  "mail_kind": "imap",
  "mail_address": "stotle@example.com",
  "mail_password": "an app password",
  "mail_imap_host": "imap.example.com",
  "mail_smtp_host": "smtp.example.com"
}
```

Optional: `mail_user` if the sign-in name differs from the address, `mail_imap_port` (993), `mail_smtp_port` (465, or 587), `mail_from_name`. Some providers need an app password. An [Atomic Mail](https://atomicmail.ai) agent inbox also works with `"mail_kind": "atomicmail"` (needs Node.js). With a mailbox set, your mail passes through that provider: this is the one feature that is not fully local.

### Stotle asks first

Whatever is on the always-allow list, Stotle stops and asks before a command that sends or reads email, creates an account or signs in, publishes or uploads, sends data to a website, or downloads and installs software.

## Running Stotle

### First Launch
Open **Stotle** from the Desktop or Start menu, double-click `stotle-launch.bat`, or run:
```powershell
python server\stotle_launcher.py
```
This starts ComfyUI (if it is installed), the media bridge (`8071`), the voice sidecar (`8072`), and the main Stotle app (`8070`), then opens `http://127.0.0.1:8070` in your browser. Closing the launcher window stops the helper services cleanly; a model server you started yourself is left running.

### Restarting Services While Running
```powershell
# Restart main app server only
powershell -ExecutionPolicy Bypass -File server\restart_server.ps1

# Restart app + media server (e.g. after editing stotle_media.py)
powershell -ExecutionPolicy Bypass -File server\restart_server.ps1 -Media

# Restart app + voice server
powershell -ExecutionPolicy Bypass -File server\restart_server.ps1 -Voice
```

---

## Using the App

The sidebar has three tabs, each with its own list of chats:

- **Chat** — ask, write and code, and switch the composer to Image, Video or Music.
- **Browser** — Stotle carries out tasks on websites in its own browser, shown live in a panel beside the chat. You can step in at any time, for example to log in.
- **Screen** — Stotle works the apps on your PC: it looks at a window, then clicks, types and presses keys.

Also in the sidebar: **Projects** group chats that share instructions and memory, and **Preferences** holds the Design review, Check finished work and Smooth typing switches.

**How Stotle checks itself and stays focused:**

- **Check finished work** — when a reply changed files or ran code, a second pass with a fresh memory compares the answer with what the tools actually returned (a test that failed, a file that was never written, a claim with nothing behind it). If it finds something concrete, Stotle gets the list and one round to fix it. A small "Work checked" line under the reply means it passed.
- **Helper** (`delegate`) — for wide searches and a lot of reading, Stotle hands the job to a helper that starts with a fresh memory, can only read and look things up, and returns just its findings, so the main chat stays short. Several helpers run side by side.
- **Search my files** (`search_my_files`) — ask Stotle to index a folder ("add my Notes folder to what you can search") and it can then find passages in your documents, notes and code (text, code, PDF, Word, Excel, PowerPoint). The index is a single local file, `data/index.db`; nothing leaves the PC and no graphics memory is used. Stotle asks before adding or removing a folder.
- **Tool arguments are checked** against each tool's schema before it runs: small slips (a number sent as text, a trailing comma) are repaired, anything else goes back to the model as a precise message.

**Notifications:** in Settings → Notifications, turn on "Pop up when a task finishes" to get a notification when Stotle finishes or needs your OK while you are not looking at it. It is set per device, and a phone needs an `https` address.

---

## Measuring Changes (Evals)

`evals/tasks.py` holds small real jobs with a mechanical pass/fail check: exact sums, data files, code that must pass tests Stotle cannot see, finding things across many files, and traps where the honest answer is "this cannot be done". Run them against the running app before and after any change to the prompt, tools or model:

```powershell
python evals\run.py --repeat 3
```

```powershell
python evals\run.py --tag hard --label "what changed"
```

Each run is saved under `bench/evals/` and compared with the previous one. A local model does not answer the same way twice, so use `--repeat` and read a difference of one task as noise.

---

## Project Structure

```text
Stotle/
├── Install Stotle.bat         # One-click setup: packages, local voice, shortcuts
├── setup/                     # install.ps1 and uninstall.ps1
├── stotle-launch.bat          # Main Windows launcher
├── server/
│   ├── stotle_launcher.py     # Orchestrates ComfyUI, media, voice, app & LLM monitor
│   ├── stotle_server.py       # Main HTTP/SSE server, LLM agent loop & tools
│   ├── stotle_media.py        # ComfyUI media bridge (images, edits, video, ACE-Step music)
│   ├── stotle_voice.py        # CPU Whisper STT + Kokoro voice sidecar
│   ├── stotle_ext.py          # Live Chrome browser panel, Office & automation tools
│   ├── stotle_desktop.py      # Desktop control: numbered controls in any Windows app, click/type with safety rules
│   ├── stotle_push.py         # Push notifications when a task finishes or needs your OK
│   ├── stotle_music_intel.py  # Smart Produce: turns a music request into an ACE-Step brief
│   ├── stotle_audio_qc.py     # Quality checks on generated audio (ffmpeg + numpy)
│   ├── stotle_index.py        # search_my_files: local full-text index of the folders you add
│   ├── stotle_args.py         # Checks and repairs tool-call arguments against each tool's schema
│   ├── selftest.py            # Quick check of chat, thinking and a tool call against a running app
│   └── *.ps1                  # Restart and machine set-up scripts
├── evals/                     # Eval tasks with pass/fail checks (python evals/run.py); results go to bench/evals/
├── web/                       # Zero-build vanilla JS/CSS frontend (desktop & mobile)
├── playbooks/                 # Task-specific expert playbooks loaded on demand
├── toolkit/                   # Reusable Python helpers, fonts & frontend libs
├── brand/                     # App icons & avatars
├── site/                      # Earlier heystotle.com landing page and launch videos
├── website/                   # HeyStotle marketing website
├── CHANGELOG.md               # What changed in each version
├── LICENSE                    # MIT
└── requirements.txt           # Python packages for the app & voice servers
```

---

## Licence

Stotle's own code is released under the [MIT Licence](LICENSE). The fonts in `toolkit/fonts/` and the JavaScript libraries in `toolkit/libs/` belong to their authors and keep their own licences. Model weights are not part of this repository; each model you download comes with its own terms.
