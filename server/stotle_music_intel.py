#!/usr/bin/env python3
"""
Stotle Music Intelligence — Smart Produce Engine & Adaptive Learning Store.

Acts as an executive music producer directing ACE-Step 1.5 Turbo:
- Modular Playbook retrieval from playbooks/music-studio/*.md
- Explicit user constraint preservation (lyrics, BPM, key, time signature, language, vocals/instrumental)
- Local LLM creative planning (Strata on LLAMA_BASE_URL) with deterministic music-theory fallback
- Genre-calibrated ACE-Step 1.5 Turbo inference parameters (cfg_scale, temperature, top_p, min_p, shift)
- Persistent Adaptive Learning store (data/music_knowledge.json) — only retrieves user-approved ("up") tracks
"""

from __future__ import annotations

import json
import os
import re
import time
import uuid
from pathlib import Path
from typing import Any

import aiohttp

ROOT = Path(__file__).resolve().parent.parent
PLAYBOOK_DIR = ROOT / "playbooks" / "music-studio"
KNOWLEDGE_PATH = ROOT / "data" / "music_knowledge.json"
KNOWLEDGE_PATH.parent.mkdir(parents=True, exist_ok=True)

VALID_KEYS = {
    f"{r} {q}"
    for q in ("major", "minor")
    for r in ("C", "C#", "Db", "D", "D#", "Eb", "E", "F", "F#", "Gb", "G", "G#", "Ab", "A", "A#", "Bb", "B")
}
VALID_LANGS = {
    "ar", "az", "bg", "bn", "ca", "cs", "da", "de", "el", "en", "es", "fa", "fi", "fr",
    "he", "hi", "hr", "ht", "hu", "id", "is", "it", "ja", "ko", "la", "lt", "ms", "ne",
    "nl", "no", "pa", "pl", "pt", "ro", "ru", "sa", "sk", "sr", "sv", "sw", "ta", "te",
    "th", "tl", "tr", "uk", "ur", "vi", "yue", "zh", "unknown",
}
VALID_TIMESIGS = {"2", "3", "4", "6"}

# Genre profiles: (keywords, section_heading_substring, default_bpm, default_key, ts, category, default_instruments, prod_style)
GENRE_PROFILES: list[dict[str, Any]] = [
    {
        "id": "lofi",
        "section": "Lo-Fi / Chillhop",
        "keywords": ("lo-fi", "lofi", "chillhop", "study beat", "chill beat", "beats to study", "rainy study"),
        "bpm": 82, "key": "F major", "ts": "4", "cat": "ambient",
        "instruments": "dusty Rhodes electric piano, warm jazzy guitar chords, brushed boom-bap snare, soft sub bass",
        "prod": "warm analog tape saturation, subtle vinyl crackle, relaxed swung groove",
    },
    {
        "id": "synthwave",
        "section": "Synthwave / Retrowave",
        "keywords": ("synthwave", "retrowave", "outrun", "vaporwave", "darksynth", "cyberpunk", "80s synth", "neon drive"),
        "bpm": 108, "key": "A minor", "ts": "4", "cat": "pop",
        "instruments": "pulsing analog Juno synth bass, lush Prophet poly pads, crisp gated-reverb snare, soaring synth arpeggios",
        "prod": "1980s analog warmth, wide stereo chorus, cinematic reverb",
    },
    {
        "id": "hiphop",
        "section": "Hip-Hop / Boom-Bap",
        "keywords": ("boom-bap", "boom bap", "hip-hop", "hip hop", "rap", "conscious rap", "90s rap", "old school rap"),
        "bpm": 90, "key": "C minor", "ts": "4", "cat": "hiphop",
        "instruments": "chopped dusty soul piano, punchy boom-bap drums, deep warm bassline, subtle Rhodes stabs",
        "prod": "gritty MPC swing, crisp snare crack, dry upfront vocal mix",
    },
    {
        "id": "trap",
        "section": "Trap / Melodic Rap",
        "keywords": ("trap", "drill", "808", "melodic rap", "phonk"),
        "bpm": 140, "key": "C# minor", "ts": "4", "cat": "hiphop",
        "instruments": "booming gliding 808 sub bass, rapid rolling hi-hats, crisp snare claps, dark atmospheric bell pad",
        "prod": "hard-hitting modern low end, cavernous dark melody reverb, crisp vocal presence",
    },
    {
        "id": "rnb",
        "section": "R&B / Neo-Soul",
        "keywords": ("r&b", "rnb", "neo-soul", "neo soul", "soul", "slow jam", "motown", "gospel"),
        "bpm": 82, "key": "Eb major", "ts": "4", "cat": "rnb",
        "instruments": "lush Fender Rhodes chords, warm sub-heavy bass guitar, pocket rimshot drums, silky synth pads",
        "prod": "silky warm low-mids, late-night intimate reverb, laid-back behind-the-beat pocket",
    },
    {
        "id": "house",
        "section": "House / Deep House",
        "keywords": ("house", "deep house", "tech house", "melodic house", "tropical house", "club"),
        "bpm": 122, "key": "A minor", "ts": "4", "cat": "electronic",
        "instruments": "deep rolling sub bassline, warm house chord stabs, crisp 909 four-on-the-floor kick, airy pads",
        "prod": "club-ready low end, smooth sidechain pumping, hypnotic groove",
    },
    {
        "id": "techno",
        "section": "Techno / Melodic Techno",
        "keywords": ("techno", "acid", "industrial", "trance", "rave", "edm", "dubstep", "future bass"),
        "bpm": 132, "key": "F minor", "ts": "4", "cat": "electronic",
        "instruments": "driving 909 kick, hypnotic 16th-note modular synth sequence, crisp metallic hi-hats, dark tension risers",
        "prod": "cavernous warehouse reverb, relentless drive, sculpted sub weight",
    },
    {
        "id": "dnb",
        "section": "Drum & Bass / Liquid DnB",
        "keywords": ("drum and bass", "drum & bass", "dnb", "liquid dnb", "jungle", "neurofunk", "breakbeat"),
        "bpm": 174, "key": "F minor", "ts": "4", "cat": "electronic",
        "instruments": "crisp breakbeat drums, deep rolling sub bass, lush atmospheric synth pads",
        "prod": "razor-sharp snare transients, clean sub separation, kinetic momentum",
    },
    {
        "id": "cinematic",
        "section": "Cinematic / Orchestral",
        "keywords": ("cinematic", "orchestral", "film score", "soundtrack", "epic", "symphonic", "trailer", "hans zimmer"),
        "bpm": 84, "key": "D minor", "ts": "4", "cat": "ambient",
        "instruments": "sweeping symphonic strings, noble French horns, resonant cello ostinato, grand piano, orchestral percussion",
        "prod": "expansive concert hall acoustics, wide dynamic range, dramatic crescendo",
    },
    {
        "id": "ambient",
        "section": "Ambient / Atmospheric",
        "keywords": ("ambient", "soundscape", "meditation", "sleep", "ethereal", "drone", "atmospheric", "space music"),
        "bpm": 66, "key": "C major", "ts": "4", "cat": "ambient",
        "instruments": "evolving granular synth pads, intimate felt piano notes, bowed cello harmonics, shimmering bell textures",
        "prod": "lush cavernous reverb, slow breathing swells, spacious stereo depth",
    },
    {
        "id": "metal",
        "section": "Metal / Modern Metal",
        "keywords": ("metal", "heavy metal", "death metal", "metalcore", "djent", "thrash", "hard rock"),
        "bpm": 145, "key": "D minor", "ts": "4", "cat": "rock",
        "instruments": "tight high-gain palm-muted electric guitars, aggressive double-kick drums, growling bass guitar",
        "prod": "surgical modern metal tightness, massive rhythm guitars, punchy kick and snare",
    },
    {
        "id": "rock",
        "section": "Rock / Indie Rock",
        "keywords": ("rock", "indie rock", "alt rock", "alternative", "post-punk", "punk", "grunge", "shoegaze", "britpop"),
        "bpm": 124, "key": "E minor", "ts": "4", "cat": "rock",
        "instruments": "overdriven tube electric guitars, punchy picked bass guitar, live room acoustic drums",
        "prod": "raw live-room energy, crunchy guitar midrange, natural drum room ambience",
    },
    {
        "id": "jazz",
        "section": "Jazz / Nu-Jazz",
        "keywords": ("jazz", "nu-jazz", "bossa nova", "bossa", "swing", "bebop", "smooth jazz", "blues"),
        "bpm": 106, "key": "F major", "ts": "4", "cat": "jazz",
        "instruments": "warm archtop jazz guitar, acoustic grand piano, walking upright bass, brushed ride cymbal, muted trumpet",
        "prod": "smoky vintage club acoustics, natural dynamic interplay, warm tube-mic patina",
    },
    {
        "id": "funk",
        "section": "Funk / Disco",
        "keywords": ("funk", "disco", "nu-disco", "boogie", "groovy", "groove"),
        "bpm": 116, "key": "E minor", "ts": "4", "cat": "pop",
        "instruments": "syncopated slap electric bass, crisp wah rhythm guitar, tight dry disco drums, brass horn stabs",
        "prod": "tight dry 1970s studio punch, infectious syncopated pocket, shimmering hi-hats",
    },
    {
        "id": "folk",
        "section": "Indie Folk / Acoustic",
        "keywords": ("folk", "acoustic", "singer-songwriter", "country", "americana", "campfire", "ballad", "unplugged"),
        "bpm": 88, "key": "G major", "ts": "4", "cat": "rnb",
        "instruments": "fingerpicked steel-string acoustic guitar, warm upright bass, brushed snare, gentle cello swells",
        "prod": "natural wood-room acoustics, close condenser mic intimacy, organic dynamics",
    },
    {
        "id": "afrobeats",
        "section": "Afrobeats / Amapiano",
        "keywords": ("afrobeat", "afrobeats", "amapiano", "afro pop", "afropop"),
        "bpm": 108, "key": "F# minor", "ts": "4", "cat": "pop",
        "instruments": "warm log drum bass, syncopated shaker percussion, muted plucked guitar, airy Rhodes chords",
        "prod": "sun-drenched warm groove, crisp percussion pocket, spacious modern mix",
    },
    {
        "id": "reggaeton",
        "section": "Reggaeton / Latin Pop",
        "keywords": ("reggaeton", "latin", "salsa", "bachata", "dembow", "flamenco"),
        "bpm": 96, "key": "A minor", "ts": "4", "cat": "pop",
        "instruments": "dembow kick-snare rhythm, deep sub bass, nylon-string acoustic guitar riff, bright plucked synth",
        "prod": "punchy club-ready low end, crisp vocal presence, infectious rhythmic bounce",
    },
    {
        "id": "classical",
        "section": "Classical / Neo-Classical",
        "keywords": ("classical", "neo-classical", "neoclassical", "solo piano", "piano piece", "waltz", "sonata", "chamber"),
        "bpm": 76, "key": "C minor", "ts": "3", "cat": "jazz",
        "instruments": "intimate felt upright piano, concert grand piano, delicate chamber strings",
        "prod": "delicate hammer and pedal intimacy, warm wooden hall resonance, expressive rubato dynamics",
    },
    {
        "id": "indie_pop",
        "section": "Indie Pop / Bedroom Pop",
        "keywords": ("indie pop", "bedroom pop", "dream pop", "indie"),
        "bpm": 110, "key": "D major", "ts": "4", "cat": "pop",
        "instruments": "jangly chorus electric guitar, warm P-bass, tight acoustic kit, soft analog synth pad",
        "prod": "sun-bleached tape warmth, airy plate reverb, intimate close-mic vocals",
    },
    {
        "id": "pop",
        "section": "Modern Pop / Synth-Pop",
        "keywords": ("pop", "synth-pop", "dance-pop", "hyperpop", "k-pop", "kpop", "catchy", "radio"),
        "bpm": 118, "key": "G major", "ts": "4", "cat": "pop",
        "instruments": "tight sidechained synth bass, shimmering pluck synths, crisp four-on-the-floor kick, layered claps",
        "prod": "polished modern radio mix, wide stereo choruses, upfront vocal clarity",
    },
]

# ACE-Step 1.5 Turbo style-calibrated inference presets (steps=8, cfg=1.0 on KSampler always)
INFERENCE_PRESETS: dict[str, dict[str, Any]] = {
    "pop":        {"cfg_scale": 2.2, "temperature": 0.85, "top_p": 0.90, "top_k": 0, "min_p": 0.02, "shift": 3.0, "steps": 8, "generate_audio_codes": True},
    "hiphop":     {"cfg_scale": 2.5, "temperature": 0.80, "top_p": 0.88, "top_k": 0, "min_p": 0.03, "shift": 3.2, "steps": 8, "generate_audio_codes": True},
    "rnb":        {"cfg_scale": 2.0, "temperature": 0.85, "top_p": 0.90, "top_k": 0, "min_p": 0.02, "shift": 2.8, "steps": 8, "generate_audio_codes": True},
    "electronic": {"cfg_scale": 2.2, "temperature": 0.85, "top_p": 0.90, "top_k": 0, "min_p": 0.02, "shift": 3.0, "steps": 8, "generate_audio_codes": True},
    "rock":       {"cfg_scale": 2.3, "temperature": 0.85, "top_p": 0.90, "top_k": 0, "min_p": 0.02, "shift": 3.2, "steps": 8, "generate_audio_codes": True},
    "jazz":       {"cfg_scale": 1.8, "temperature": 0.90, "top_p": 0.92, "top_k": 0, "min_p": 0.01, "shift": 2.5, "steps": 8, "generate_audio_codes": True},
    "ambient":    {"cfg_scale": 1.8, "temperature": 0.88, "top_p": 0.92, "top_k": 0, "min_p": 0.01, "shift": 2.4, "steps": 8, "generate_audio_codes": True},
}

LANG_NAMES = {
    "spanish": "es", "en español": "es", "español": "es",
    "french": "fr", "français": "fr",
    "german": "de", "deutsch": "de",
    "italian": "it", "italiano": "it",
    "portuguese": "pt", "português": "pt",
    "japanese": "ja", "korean": "ko", "chinese": "zh", "mandarin": "zh", "cantonese": "yue",
    "russian": "ru", "arabic": "ar", "hindi": "hi", "turkish": "tr", "polish": "pl", "dutch": "nl",
}


# ---------------------------------------------------------------------------
# 1. Explicit constraint extraction (never override user-specified choices)
# ---------------------------------------------------------------------------

def detect_explicit_constraints(prompt: str, body: dict[str, Any]) -> dict[str, Any]:
    """Extract any explicit BPM, key, time signature, language, or user lyrics from input."""
    p = prompt or ""
    p_low = p.lower()
    out: dict[str, Any] = {}

    # Explicit BPM from payload or prompt text
    if body.get("bpm") is not None and body.get("_bpm_explicit", True):
        try:
            out["bpm"] = max(40, min(240, int(body["bpm"])))
        except (TypeError, ValueError):
            pass
    if "bpm" not in out:
        m = re.search(r"\b(\d{2,3})\s*bpm\b", p_low)
        if m:
            v = int(m.group(1))
            if 40 <= v <= 240:
                out["bpm"] = v

    # Explicit key/scale from payload or prompt text
    raw_ks = (body.get("keyscale") or body.get("key") or "").strip()
    if raw_ks and body.get("_key_explicit", True):
        norm = normalize_keyscale(raw_ks)
        if norm:
            out["keyscale"] = norm
    if "keyscale" not in out:
        m = re.search(r"\b(?:in\s+)?([A-G][#b]?)\s*(major|minor|maj|min)\b", p, re.I)
        if m:
            root = m.group(1)[0].upper() + (m.group(1)[1:] if len(m.group(1)) > 1 else "")
            qual = "minor" if m.group(2).lower().startswith("min") else "major"
            cand = f"{root} {qual}"
            if cand in VALID_KEYS:
                out["keyscale"] = cand

    # Explicit time signature
    raw_ts = str(body.get("timesignature") or "").strip()
    if raw_ts and body.get("_ts_explicit", True):
        ts_clean = raw_ts.split("/")[0].strip()
        if ts_clean in VALID_TIMESIGS:
            out["timesignature"] = ts_clean
    if "timesignature" not in out:
        m = re.search(r"\b(2/4|3/4|4/4|6/8)\b", p_low)
        if m:
            out["timesignature"] = m.group(1).split("/")[0]
        elif "waltz" in p_low:
            out["timesignature"] = "3"

    # Explicit language
    raw_lang = (body.get("language") or "").strip().lower()
    if raw_lang and body.get("_lang_explicit", True) and raw_lang in VALID_LANGS:
        out["language"] = raw_lang
    if "language" not in out:
        for lname, lcode in LANG_NAMES.items():
            if re.search(rf"\b(?:in\s+)?{re.escape(lname)}\b", p_low):
                out["language"] = lcode
                break

    # Explicit instrumental cues in prompt text (only if user didn't pass lyrics)
    if re.search(r"\b(instrumental only|no vocals|without vocals|pure instrumental)\b", p_low):
        out["instrumental"] = True

    return out


def normalize_keyscale(raw: str | None) -> str | None:
    if not raw:
        return None
    s = raw.strip()
    if s in VALID_KEYS:
        return s
    m = re.match(r"^([A-Ga-g])([#b♯♭]?)\s*(major|minor|maj|min|m)?$", s)
    if not m:
        return None
    root = m.group(1).upper()
    acc = m.group(2).replace("♯", "#").replace("♭", "b")
    q_raw = (m.group(3) or "major").lower()
    qual = "minor" if q_raw in ("minor", "min", "m") else "major"
    cand = f"{root}{acc} {qual}"
    return cand if cand in VALID_KEYS else None


def detect_genre_profile(prompt: str) -> dict[str, Any]:
    p_low = (prompt or "").lower()
    for prof in GENRE_PROFILES:
        for kw in prof["keywords"]:
            if kw in p_low:
                return prof
    # Mood-based fallback if no explicit genre keyword found
    if any(w in p_low for w in ("sad", "melancholy", "heartbreak", "lonely", "acoustic", "intimate")):
        return next(g for g in GENRE_PROFILES if g["id"] == "folk")
    if any(w in p_low for w in ("chill", "relax", "study", "rain", "cozy", "sleep")):
        return next(g for g in GENRE_PROFILES if g["id"] == "lofi")
    if any(w in p_low for w in ("epic", "battle", "movie", "heroic", "dramatic")):
        return next(g for g in GENRE_PROFILES if g["id"] == "cinematic")
    if any(w in p_low for w in ("party", "dance", "club", "workout", "gym", "hype")):
        return next(g for g in GENRE_PROFILES if g["id"] == "house")
    return next(g for g in GENRE_PROFILES if g["id"] == "pop")


# ---------------------------------------------------------------------------
# 2. Modular Playbook Retriever
# ---------------------------------------------------------------------------

def _read_module(filename: str) -> str:
    p = PLAYBOOK_DIR / filename
    if not p.exists():
        return ""
    return p.read_text(encoding="utf-8", errors="ignore")


def _extract_markdown_section(md: str, heading_substr: str) -> str:
    if not md:
        return ""
    lines = md.splitlines()
    out: list[str] = []
    capture = False
    level = 2
    target = heading_substr.lower()
    for ln in lines:
        m = re.match(r"^(#{2,3})\s+(.*)$", ln)
        if m:
            cur_lvl = len(m.group(1))
            if capture and cur_lvl <= level:
                break
            if target in m.group(2).lower():
                capture = True
                level = cur_lvl
                out.append(ln)
                continue
        if capture:
            out.append(ln)
    return "\n".join(out).strip()


def retrieve_playbook_context(prompt: str, duration: float, instrumental: bool) -> tuple[str, list[str]]:
    """Selectively retrieve only the relevant Music Production Playbook sections."""
    modules_used: list[str] = []
    chunks: list[str] = []

    genre_prof = detect_genre_profile(prompt)
    g_md = _read_module("01_genres_and_instrumentation.md")
    g_sec = _extract_markdown_section(g_md, genre_prof["section"])
    if g_sec:
        chunks.append(f"[Genre Blueprint]\n{g_sec}")
        modules_used.append(f"01_genres:{genre_prof['id']}")

    # Duration slice from module 04
    s_md = _read_module("04_structure_and_duration_pacing.md")
    if instrumental:
        dur_sec = _extract_markdown_section(s_md, "Instrumental Track Blueprints")
        if dur_sec:
            chunks.append(f"[Duration & Structure]\n{dur_sec}")
            modules_used.append("04_structure:instrumental")
    else:
        bucket = "30 Seconds" if duration <= 45 else ("60 Seconds" if duration <= 90 else ("120 Seconds" if duration <= 150 else "180–240 Seconds"))
        dur_sec = _extract_markdown_section(s_md, bucket)
        if dur_sec:
            chunks.append(f"[Duration & Structure ({int(duration)}s)]\n{dur_sec}")
            modules_used.append(f"04_structure:{int(duration)}s")

        # Vocal & songwriting module only when vocals are requested
        v_md = _read_module("03_vocals_and_songwriting.md")
        if v_md:
            chunks.append(f"[Vocals & Songwriting]\n{v_md[:1800]}")
            modules_used.append("03_vocals_and_songwriting")

    # Theory & mixing concise guidance
    t_md = _read_module("02_theory_harmony_and_rhythm.md")
    t_sec = _extract_markdown_section(t_md, "Emotional Key & Scale Mapping")
    if t_sec:
        chunks.append(f"[Key & Emotional Color]\n{t_sec}")
        modules_used.append("02_theory:keys")

    m_md = _read_module("05_recording_mixing_and_sound_design.md")
    if m_md:
        chunks.append(f"[Production & Mix Aesthetics]\n{m_md[:1100]}")
        modules_used.append("05_mixing")

    return "\n\n".join(chunks), modules_used


# ---------------------------------------------------------------------------
# 3. Persistent Adaptive Learning Knowledge Store
# ---------------------------------------------------------------------------

def _load_store() -> dict[str, Any]:
    if not KNOWLEDGE_PATH.exists():
        return {"version": 1, "generations": []}
    try:
        data = json.loads(KNOWLEDGE_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("generations"), list):
            return data
    except Exception:
        pass
    return {"version": 1, "generations": []}


def _save_store(data: dict[str, Any]) -> None:
    # Keep up to 500 most recent entries to stay fast and compact
    gens = data.get("generations") or []
    if len(gens) > 500:
        # Never prune positively rated ("up") tracks first
        winners = [g for g in gens if g.get("feedback") == "up"]
        others = [g for g in gens if g.get("feedback") != "up"]
        data["generations"] = (winners + others[-(500 - min(len(winners), 300)):])[-500:]
    tmp = KNOWLEDGE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(KNOWLEDGE_PATH)


def record_generation(entry: dict[str, Any]) -> str:
    store = _load_store()
    gen_id = entry.get("id") or f"mus_{int(time.time())}_{uuid.uuid4().hex[:6]}"
    entry["id"] = gen_id
    entry.setdefault("ts", time.time())
    entry.setdefault("feedback", None)
    entry.setdefault("feedback_note", "")
    store["generations"].append(entry)
    _save_store(store)
    return gen_id


def record_feedback(gen_id: str, rating: str | None, note: str = "") -> dict[str, Any] | None:
    if rating not in ("up", "down", None, ""):
        raise ValueError("rating must be 'up', 'down', or null")
    store = _load_store()
    for g in reversed(store["generations"]):
        if g.get("id") == gen_id:
            g["feedback"] = rating or None
            if note is not None:
                g["feedback_note"] = str(note).strip()[:300]
            g["feedback_ts"] = time.time()
            _save_store(store)
            return g
    return None


def get_generation(gen_id: str) -> dict[str, Any] | None:
    store = _load_store()
    for g in reversed(store["generations"]):
        if g.get("id") == gen_id:
            return g
    return None


def list_generations(limit: int = 30, feedback_only: str | None = None) -> list[dict[str, Any]]:
    store = _load_store()
    gens = list(reversed(store["generations"]))
    if feedback_only:
        gens = [g for g in gens if g.get("feedback") == feedback_only]
    return gens[: max(1, min(200, int(limit)))]


def _tokenize(text: str) -> set[str]:
    stop = {"a", "an", "the", "and", "or", "with", "for", "of", "to", "in", "on", "song", "track", "music", "make", "me"}
    return {w for w in re.findall(r"[a-z0-9#+-]{2,}", (text or "").lower()) if w not in stop}


def retrieve_similar_winners(prompt: str, instrumental: bool, top_k: int = 2) -> list[dict[str, Any]]:
    """Retrieve ONLY user-approved (feedback == 'up') past configurations similar to this request.
    Never treats unreviewed generations as successful examples automatically."""
    store = _load_store()
    winners = [g for g in store["generations"] if g.get("feedback") == "up"]
    if not winners:
        return []
    q_toks = _tokenize(prompt)
    if not q_toks:
        return []
    scored: list[tuple[float, dict[str, Any]]] = []
    for g in winners:
        g_toks = _tokenize(f"{g.get('original_prompt', '')} {g.get('enhanced_tags', '')} {g.get('genre', '')} {g.get('mood', '')}")
        if not g_toks:
            continue
        inter = len(q_toks & g_toks)
        if inter == 0:
            continue
        score = inter / max(1.0, (len(q_toks) * len(g_toks)) ** 0.5)
        if bool(g.get("instrumental")) == bool(instrumental):
            score += 0.12
        scored.append((score, g))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [g for s, g in scored[:top_k] if s >= 0.15]


# ---------------------------------------------------------------------------
# 4. Tag cleanup & deterministic fallback
# ---------------------------------------------------------------------------

_SLOP_TAGS = {
    "masterpiece", "best quality", "high quality", "ultra hd", "8k", "grammy winning",
    "amazing", "awesome", "good music", "nice song",
}


def clean_tags(raw_tags: str, instrumental: bool) -> str:
    parts = [p.strip() for p in re.split(r"[,;\n]+", raw_tags or "") if p.strip()]
    seen: set[str] = set()
    cleaned: list[str] = []
    for p in parts:
        pl = p.lower()
        if pl in _SLOP_TAGS or pl in seen:
            continue
        if instrumental and re.search(r"\b(vocals?|singer|singing|rapper|soprano|tenor|baritone|alto|choir|duet)\b", pl) and "no vocals" not in pl:
            continue
        seen.add(pl)
        cleaned.append(p)
        if len(cleaned) >= 12:
            break
    if instrumental:
        if not any("instrumental" in c.lower() for c in cleaned):
            cleaned.append("instrumental")
        if not any("no vocals" in c.lower() for c in cleaned):
            cleaned.append("no vocals")
    return ", ".join(cleaned)


def _fallback_plan(
    prompt: str,
    user_lyrics: str,
    duration: float,
    instrumental: bool,
    constraints: dict[str, Any],
    playbook_modules: list[str],
    learned_refs: list[dict[str, Any]],
) -> dict[str, Any]:
    prof = detect_genre_profile(prompt)
    eff_inst = bool(instrumental or constraints.get("instrumental"))
    bpm = constraints.get("bpm") or prof["bpm"]
    keyscale = constraints.get("keyscale") or prof["key"]
    ts = constraints.get("timesignature") or prof["ts"]
    lang = constraints.get("language") or "en"
    preset = dict(INFERENCE_PRESETS.get(prof["cat"], INFERENCE_PRESETS["pop"]))

    # Build clean ACE-Step tags preserving user prompt flavor
    user_clean = re.sub(r"^(make|create|generate|write|compose)\s+(me\s+)?(a\s+|an\s+)?(song|track|beat|piece|music)\s*(about|for|with)?\s*", "", (prompt or "").strip(), flags=re.I)
    vocal_tag = "instrumental, no vocals" if eff_inst else "expressive lead vocals, natural phrasing"
    raw_tags = f"{user_clean}, {prof['instruments']}, {vocal_tag}, {prof['prod']}"
    tags = clean_tags(raw_tags, eff_inst)

    lyrics = "[Instrumental]" if eff_inst else (user_lyrics.strip() if user_lyrics.strip() else "")
    title = (user_clean.split(",")[0].strip().title()[:48]) or f"{prof['id'].title()} Track"

    return {
        "title": title,
        "tags": tags,
        "lyrics": lyrics,
        "bpm": int(bpm),
        "keyscale": keyscale,
        "timesignature": ts,
        "language": lang,
        "instrumental": eff_inst,
        "genre": prof["id"],
        "mood": "",
        "inference": preset,
        "playbook_modules": playbook_modules,
        "learned_refs": [r.get("id") for r in learned_refs],
        "producer_notes": f"Genre profile '{prof['id']}' ({bpm} BPM, {keyscale}, {ts}/4) applied via Smart Produce fallback.",
        "source": "smart_produce_fallback",
    }


# ---------------------------------------------------------------------------
# 5. Smart Produce LLM Planner
# ---------------------------------------------------------------------------

def _extract_json_obj(text: str) -> dict[str, Any] | None:
    s = (text or "").strip()
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", s, flags=re.I).strip()
    try:
        obj = json.loads(s)
        return obj if isinstance(obj, dict) else None
    except Exception:
        pass
    m = re.search(r"\{.*\}", s, re.S)
    if m:
        try:
            obj = json.loads(m.group(0))
            return obj if isinstance(obj, dict) else None
        except Exception:
            pass
    return None


async def smart_produce(
    prompt: str,
    *,
    lyrics: str = "",
    title: str = "",
    duration: float = 60.0,
    instrumental: bool = False,
    body: dict[str, Any] | None = None,
    llm_url: str = "http://127.0.0.1:8070/v1/chat/completions",
    llm_model: str = "stotle",
    timeout_sec: float = 28.0,
) -> dict[str, Any]:
    """
    Transform a user's music request into an optimised ACE-Step 1.5 generation spec
    using the modular Music Production Playbook, local LLM, and approved past winners.
    """
    body = body or {}
    dur = max(15.0, min(240.0, float(duration or 60.0)))
    constraints = detect_explicit_constraints(prompt, body)
    eff_inst = bool(instrumental or (constraints.get("instrumental") and not lyrics.strip()))

    pb_context, pb_modules = retrieve_playbook_context(prompt, dur, eff_inst)
    winners = retrieve_similar_winners(prompt, eff_inst, top_k=2)
    genre_prof = detect_genre_profile(prompt)

    winners_block = ""
    if winners:
        lines = []
        for w in winners:
            lines.append(
                f"- Liked track ({w.get('genre', '')}, {w.get('bpm')} BPM, {w.get('keyscale')}): "
                f"tags=\"{w.get('enhanced_tags', '')}\""
                + (f" | user note: {w.get('feedback_note')}" if w.get("feedback_note") else "")
            )
        winners_block = "\n\n[User's Previously Liked Similar Tracks — match this quality bar and taste]\n" + "\n".join(lines)

    constraints_note = []
    if "bpm" in constraints:
        constraints_note.append(f"REQUIRED BPM: {constraints['bpm']}")
    if "keyscale" in constraints:
        constraints_note.append(f"REQUIRED keyscale: {constraints['keyscale']}")
    if "timesignature" in constraints:
        constraints_note.append(f"REQUIRED timesignature: {constraints['timesignature']}")
    if "language" in constraints:
        constraints_note.append(f"REQUIRED language: {constraints['language']}")
    if lyrics.strip():
        constraints_note.append("USER PROVIDED LYRICS — preserve their words verbatim; only keep/add clean [Section] headers if needed.")
    if eff_inst:
        constraints_note.append("INSTRUMENTAL MODE — set lyrics to \"[Instrumental]\" and include \"instrumental, no vocals\" in tags.")
    else:
        if not lyrics.strip():
            constraints_note.append(f"VOCALS MODE — write original, rhythmic, human-sounding lyrics sized specifically for {int(dur)} seconds with [Intro], [Verse], [Chorus], [Outro] tags.")

    sys_prompt = (
        "You are Smart Produce, Stotle's world-class music producer, songwriter, and ACE-Step 1.5 specialist.\n"
        "Convert the user's request into a concise, high-craft JSON production specification for ACE-Step 1.5 Turbo.\n\n"
        "RULES:\n"
        "1. `tags`: 6 to 11 concrete, comma-separated descriptors in order: "
        "[Genre/Subgenre], [Mood/Atmosphere], [2-4 Specific Instruments], [Vocal Persona or 'instrumental, no vocals'], [Production/Mix Texture]. "
        "No prose, no hype words ('masterpiece', '8k'), no contradictions.\n"
        "2. `bpm`: integer 40-240 matching genre & mood.\n"
        "3. `keyscale`: exact '<Root> <major|minor>' (e.g. 'A minor', 'Eb major', 'F# minor').\n"
        "4. `timesignature`: one of '2', '3', '4', '6'.\n"
        "5. `language`: ISO code like 'en', 'es', 'fr', 'ja', 'ko', 'de', 'pt', 'zh'.\n"
        "6. `category`: one of 'pop', 'hiphop', 'rnb', 'electronic', 'rock', 'jazz', 'ambient'.\n"
        "7. `lyrics`: For vocals, write vivid, natural, rhythmically paced lyrics tailored to the exact duration (avoid AI clichés like 'neon lights', 'chasing shadows', 'echoes of the night'). Always end with [Outro]. For instrumentals, return '[Instrumental]'. If user supplied lyrics, preserve every word.\n"
        "8. `title`: short evocative track title (2-5 words).\n"
        "9. `producer_notes`: 1 short sentence explaining your musical choices (genre, tempo, key, instrumentation).\n"
        "10. Output ONLY valid JSON with keys: title, genre, mood, category, tags, lyrics, bpm, keyscale, timesignature, language, producer_notes."
    )

    user_msg = (
        f"USER REQUEST: {prompt}\n"
        f"DURATION: {int(dur)} seconds\n"
        f"MODE: {'Instrumental' if eff_inst else 'Vocals'}\n"
        + (f"USER TITLE: {title}\n" if title else "")
        + (f"USER LYRICS:\n{lyrics.strip()}\n" if lyrics.strip() else "")
        + ("\nCONSTRAINTS:\n- " + "\n- ".join(constraints_note) + "\n" if constraints_note else "")
        + f"\nRELEVANT PLAYBOOK KNOWLEDGE:\n{pb_context}"
        + winners_block
    )

    payload = {
        "model": llm_model,
        "messages": [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user_msg},
        ],
        "temperature": 0.55,
        "max_tokens": 1100,
        "chat_template_kwargs": {"enable_thinking": False, "reasoning_effort": "off"},
    }

    parsed = None
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=timeout_sec)) as session:
            async with session.post(llm_url, json=payload) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    content = (((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
                    parsed = _extract_json_obj(content)
    except Exception as exc:
        print(f"[SmartProduce] Local LLM unavailable, using deterministic fallback ({exc})", flush=True)

    if not parsed:
        return _fallback_plan(prompt, lyrics, dur, eff_inst, constraints, pb_modules, winners)

    # Validate & enforce explicit constraints over LLM output
    bpm = constraints.get("bpm")
    if bpm is None:
        try:
            bpm = max(40, min(240, int(round(float(parsed.get("bpm") or genre_prof["bpm"])))))
        except (TypeError, ValueError):
            bpm = genre_prof["bpm"]

    keyscale = constraints.get("keyscale") or normalize_keyscale(parsed.get("keyscale")) or genre_prof["key"]
    ts_raw = str(constraints.get("timesignature") or parsed.get("timesignature") or genre_prof["ts"]).split("/")[0].strip()
    ts = ts_raw if ts_raw in VALID_TIMESIGS else "4"

    lang_raw = str(constraints.get("language") or parsed.get("language") or "en").strip().lower()
    lang = lang_raw if lang_raw in VALID_LANGS else "en"

    cat = str(parsed.get("category") or genre_prof["cat"]).strip().lower()
    if cat not in INFERENCE_PRESETS:
        cat = genre_prof["cat"]
    inference = dict(INFERENCE_PRESETS[cat])

    tags = clean_tags(str(parsed.get("tags") or ""), eff_inst)
    if not tags:
        tags = _fallback_plan(prompt, lyrics, dur, eff_inst, constraints, pb_modules, winners)["tags"]

    if eff_inst:
        final_lyrics = "[Instrumental]"
    elif lyrics.strip():
        # Preserve user lyrics verbatim unless they only lacked brackets and LLM preserved them
        final_lyrics = lyrics.strip()
    else:
        final_lyrics = str(parsed.get("lyrics") or "").strip()
        if not final_lyrics:
            final_lyrics = "[Instrumental]"
        elif "[outro]" not in final_lyrics.lower():
            final_lyrics = final_lyrics + "\n\n[Outro]"

    final_title = (title or str(parsed.get("title") or "")).strip()[:64] or "Untitled Track"

    return {
        "title": final_title,
        "tags": tags,
        "lyrics": final_lyrics,
        "bpm": int(bpm),
        "keyscale": keyscale,
        "timesignature": ts,
        "language": lang,
        "instrumental": eff_inst or (final_lyrics == "[Instrumental]"),
        "genre": str(parsed.get("genre") or genre_prof["id"]).strip()[:40],
        "mood": str(parsed.get("mood") or "").strip()[:60],
        "inference": inference,
        "playbook_modules": pb_modules,
        "learned_refs": [r.get("id") for r in winners],
        "producer_notes": str(parsed.get("producer_notes") or "").strip()[:220],
        "source": "smart_produce_llm",
    }
