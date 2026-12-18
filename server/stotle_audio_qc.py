#!/usr/bin/env python3
"""
Stotle Audio Quality Intelligence (100% Local, Lightweight).

Uses ffmpeg + numpy to analyze generated audio for:
- Clipping & peak distortion
- Integrated loudness (RMS dBFS) & dynamic range (crest factor)
- Leading / trailing silence & mid-track silence gaps
- Abrupt ending detection
- Excessive repetition score (4-second frame self-similarity)
- Frequency balance (low / mid / high ratios) & vocal-band harshness indicator

Provides optional, conservative post-processing that ONLY intervenes when a real
defect is detected (e.g. abrupt ending fade-out, excessive leading dead air, or
peak clipping safety) — never applies aggressive generic mastering.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import numpy as np

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"


def _decode_mono_f32(audio_bytes: bytes, sr: int = 22050) -> tuple[np.ndarray, int]:
    """Decode MP3/WAV bytes to mono float32 numpy array via ffmpeg pipe."""
    proc = subprocess.run(
        [
            FFMPEG, "-hide_banner", "-loglevel", "error",
            "-i", "pipe:0",
            "-ac", "1", "-ar", str(sr),
            "-f", "f32le", "pipe:1",
        ],
        input=audio_bytes,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=30,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout:
        raise RuntimeError(f"ffmpeg decode failed: {proc.stderr.decode('utf-8', 'ignore')[:200]}")
    samples = np.frombuffer(proc.stdout, dtype=np.float32)
    return samples, sr


def analyze_audio(audio_bytes: bytes, *, instrumental: bool = False) -> dict[str, Any]:
    """Run lightweight local audio QC on MP3/WAV bytes."""
    try:
        x, sr = _decode_mono_f32(audio_bytes, sr=22050)
    except Exception as exc:
        return {"ok": False, "error": str(exc), "quality_score": None, "flags": []}

    n = len(x)
    if n < sr:
        return {"ok": False, "error": "audio too short", "quality_score": 0, "flags": ["too_short"]}

    dur = n / float(sr)
    abs_x = np.abs(x)
    peak = float(np.max(abs_x))
    peak_db = float(20.0 * np.log10(max(peak, 1e-7)))
    rms = float(np.sqrt(np.mean(x * x)))
    rms_db = float(20.0 * np.log10(max(rms, 1e-7)))
    crest_db = peak_db - rms_db
    clip_ratio = float(np.mean(abs_x >= 0.992))

    # 100ms RMS envelope
    hop = int(sr * 0.1)
    n_frames = n // hop
    env = np.sqrt(np.mean(x[: n_frames * hop].reshape(n_frames, hop) ** 2, axis=1))
    silence_thresh = max(1e-4, rms * 0.06)
    active = env > silence_thresh

    if np.any(active):
        first_active = int(np.argmax(active))
        last_active = int(n_frames - 1 - np.argmax(active[::-1]))
        leading_silence_s = round(first_active * 0.1, 2)
        trailing_silence_s = round((n_frames - 1 - last_active) * 0.1, 2)
    else:
        leading_silence_s = round(dur, 2)
        trailing_silence_s = round(dur, 2)

    # Longest internal silence gap
    max_gap_s = 0.0
    if np.any(active):
        mid_active = active[first_active : last_active + 1]
        cur = 0
        for a in mid_active:
            if not a:
                cur += 1
                if cur * 0.1 > max_gap_s:
                    max_gap_s = round(cur * 0.1, 2)
            else:
                cur = 0

    # Abrupt ending check: energy in final 0.4s compared to median active RMS
    active_rms = float(np.median(env[active])) if np.any(active) else rms
    tail_frames = max(1, min(4, n_frames))
    tail_rms = float(np.mean(env[-tail_frames:]))
    tail_ratio = round(tail_rms / max(active_rms, 1e-6), 3)
    abrupt_ending = (trailing_silence_s < 0.15) and (tail_ratio > 0.42)

    # Loudness consistency (std of active 1-second RMS windows in dB)
    sec_frames = n // sr
    loudness_std_db = 0.0
    if sec_frames >= 4:
        sec_rms = np.sqrt(np.mean(x[: sec_frames * sr].reshape(sec_frames, sr) ** 2, axis=1))
        sec_db = 20.0 * np.log10(np.maximum(sec_rms, 1e-6))
        valid_db = sec_db[sec_rms > silence_thresh]
        if len(valid_db) >= 3:
            loudness_std_db = round(float(np.std(valid_db)), 2)

    # Frequency balance via averaged STFT magnitude (2048-pt FFT, 0.5s stride)
    win = 2048
    stride = sr // 2
    low_e = mid_e = high_e = harsh_e = 0.0
    n_spec = 0
    freqs = np.fft.rfftfreq(win, 1.0 / sr)
    low_mask = (freqs >= 25) & (freqs < 250)
    mid_mask = (freqs >= 250) & (freqs < 4000)
    high_mask = (freqs >= 4000) & (freqs <= 10500)
    harsh_mask = (freqs >= 2500) & (freqs <= 6500)
    hann = np.hanning(win).astype(np.float32)

    for start in range(0, n - win, stride):
        spec = np.abs(np.fft.rfft(x[start : start + win] * hann)) ** 2
        low_e += float(np.sum(spec[low_mask]))
        mid_e += float(np.sum(spec[mid_mask]))
        high_e += float(np.sum(spec[high_mask]))
        harsh_e += float(np.sum(spec[harsh_mask]))
        n_spec += 1

    tot_e = max(low_e + mid_e + high_e, 1e-9)
    low_pct = round(100.0 * low_e / tot_e, 1)
    mid_pct = round(100.0 * mid_e / tot_e, 1)
    high_pct = round(100.0 * high_e / tot_e, 1)
    harsh_ratio = round(harsh_e / max(mid_e + high_e, 1e-9), 3)

    # Repetition score: cosine similarity of 4-second coarse spectral/energy vectors
    repetition_score = 0.0
    chunk_s = 4
    n_chunks = int(dur // chunk_s)
    if n_chunks >= 4:
        vecs = []
        for i in range(n_chunks):
            seg = x[i * chunk_s * sr : (i + 1) * chunk_s * sr]
            sp = np.abs(np.fft.rfft(seg[: min(len(seg), 16384)]))
            # 16 coarse log-spaced bands
            bands = np.array_split(sp[:4096], 16)
            v = np.array([float(np.mean(b)) for b in bands], dtype=np.float32)
            norm = float(np.linalg.norm(v))
            vecs.append(v / norm if norm > 1e-7 else v)
        sims = []
        for i in range(len(vecs)):
            for j in range(i + 2, len(vecs)):
                sims.append(float(np.dot(vecs[i], vecs[j])))
        if sims:
            repetition_score = round(float(np.percentile(sims, 85)), 3)

    # Flag genuine issues & compute score
    flags: list[str] = []
    score = 100

    if clip_ratio > 0.004 or peak_db > -0.05:
        flags.append("clipping")
        score -= 14
    if leading_silence_s > 2.0:
        flags.append("long_leading_silence")
        score -= 6
    if trailing_silence_s > 4.0:
        flags.append("long_trailing_silence")
        score -= 5
    if max_gap_s > 3.5:
        flags.append("mid_track_silence_gap")
        score -= 12
    if abrupt_ending:
        flags.append("abrupt_ending")
        score -= 10
    if rms_db < -24.0:
        flags.append("very_quiet")
        score -= 8
    elif rms_db > -6.5 and crest_db < 6.0:
        flags.append("over_compressed")
        score -= 8
    if loudness_std_db > 6.5:
        flags.append("inconsistent_loudness")
        score -= 7
    if high_pct > 26.0 or (not instrumental and harsh_ratio > 0.62 and high_pct > 18.0):
        flags.append("bright_or_vocal_harshness")
        score -= 8
    elif low_pct > 82.0:
        flags.append("muddy_low_end")
        score -= 7
    if repetition_score > 0.985 and dur >= 45.0:
        flags.append("high_repetition")
        score -= 8

    score = max(10, min(100, score))

    return {
        "ok": True,
        "quality_score": score,
        "flags": flags,
        "metrics": {
            "duration_s": round(dur, 2),
            "peak_db": round(peak_db, 2),
            "rms_db": round(rms_db, 2),
            "crest_db": round(crest_db, 2),
            "clip_ratio": round(clip_ratio, 5),
            "leading_silence_s": leading_silence_s,
            "trailing_silence_s": trailing_silence_s,
            "max_silence_gap_s": max_gap_s,
            "tail_energy_ratio": tail_ratio,
            "loudness_std_db": loudness_std_db,
            "low_pct": low_pct,
            "mid_pct": mid_pct,
            "high_pct": high_pct,
            "repetition_score": repetition_score,
        },
    }


def polish_audio_if_needed(audio_bytes: bytes, qc: dict[str, Any]) -> tuple[bytes, list[str]]:
    """
    Conservative, defect-driven post-processing.
    NEVER alters a clean track. Only fixes:
    - abrupt_ending -> gentle 0.45s fade-out
    - long_leading_silence (>2.0s) -> trim excess dead air leaving 0.15s lead-in
    - clipping (peak > -0.1 dBFS) -> gentle -1.0 dB headroom trim
    - very_quiet (rms < -24 dBFS) -> gentle +4 dB gain with -1.0 dBTP limiter
    """
    if not qc or not qc.get("ok"):
        return audio_bytes, []

    flags = set(qc.get("flags") or [])
    m = qc.get("metrics") or {}
    dur = float(m.get("duration_s") or 0.0)
    filters: list[str] = []
    actions: list[str] = []

    if "long_leading_silence" in flags and float(m.get("leading_silence_s") or 0) > 2.0:
        trim_s = round(max(0.0, float(m["leading_silence_s"]) - 0.15), 2)
        if trim_s > 0.5 and dur - trim_s > 10.0:
            filters.append(f"atrim=start={trim_s},asetpts=PTS-STARTPTS")
            dur = max(1.0, dur - trim_s)
            actions.append(f"trimmed {trim_s}s leading silence")

    if "clipping" in flags:
        filters.append("volume=-1.2dB")
        actions.append("reduced peak headroom (-1.2 dB)")
    elif "very_quiet" in flags:
        filters.append("volume=4.0dB,alimiter=limit=0.89:attack=5:release=50")
        actions.append("gentle level lift (+4 dB, -1 dBTP ceiling)")

    if "abrupt_ending" in flags and dur > 3.0:
        fade_len = 0.45
        fade_start = round(max(0.0, dur - fade_len), 3)
        filters.append(f"afade=t=out:st={fade_start}:d={fade_len}:curve=qsin")
        actions.append("gentle 0.45s ending fade-out")

    if not filters:
        return audio_bytes, []

    af = ",".join(filters)
    try:
        with tempfile.TemporaryDirectory(prefix="stotle_qc_") as td:
            in_p = Path(td) / "in.mp3"
            out_p = Path(td) / "out.mp3"
            in_p.write_bytes(audio_bytes)
            proc = subprocess.run(
                [
                    FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                    "-i", str(in_p),
                    "-af", af,
                    "-c:a", "libmp3lame", "-b:a", "320k",
                    str(out_p),
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=30,
                check=False,
            )
            if proc.returncode == 0 and out_p.exists() and out_p.stat().st_size > 4096:
                return out_p.read_bytes(), actions
    except Exception as exc:
        print(f"[AudioQC] Conservative polish skipped ({exc})", flush=True)

    return audio_bytes, []
