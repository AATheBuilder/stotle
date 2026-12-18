# Music Production Playbook (ACE-Step 1.5 Studio Guide)

Use this playbook whenever composing, arranging, producing, or refining original songs and instrumentals with Stotle's local **ACE-Step 1.5 Turbo** engine (`generate_music` or Music mode).

Think of ACE-Step 1.5 as the recording studio and Stotle as the executive producer directing genre, arrangement, harmony, vocals, pacing, and mix aesthetics.

---

## 0. Modular Knowledge Base

This playbook is backed by six focused modules under `playbooks/music-studio/` that Smart Produce retrieves selectively per request:
- `01_genres_and_instrumentation.md` — Genre/subgenre blueprints, authentic instrumentation, BPM/key ranges, era & mix signatures.
- `02_theory_harmony_and_rhythm.md` — Keys, modes, emotional color, groove feel, and time signatures (`2`, `3`, `4`, `6`).
- `03_vocals_and_songwriting.md` — Vocal ranges, timbres, delivery, syllable density by BPM, phrasing, and hook craft.
- `04_structure_and_duration_pacing.md` — Duration-tailored song maps (30 s, 60 s, 120 s, 180 s, 240 s) for vocal and instrumental tracks.
- `05_recording_mixing_and_sound_design.md` — Acoustics, mic/room tone, analog vs modern mix descriptors, and sonic clarity.
- `06_acestep15_mastery_and_parameters.md` — ACE-Step 1.5 Turbo architecture, tag ordering, bracket tags, per-style inference parameters, and failure mitigations.

---

## 1. Golden Rules for ACE-Step 1.5

1. **Decouple Style (`tags`) from Structure/Words (`lyrics`):**
   - `tags` is your mixing console: **6 to 12 concrete, comma-separated descriptors** ordered as:
     `[Primary Genre / Subgenre], [Mood & Energy], [2-4 Specific Instruments], [Vocal Persona or "instrumental, no vocals"], [Production / Mix / Era Texture]`
   - Avoid poetic prose or >15 tags (dilutes attention). Avoid contradicting tags (`lo-fi dusty` + `crystal-clear hi-fi`).
2. **Always Set Real Musical Metadata:**
   - Never leave `bpm=120` and `keyscale="C major"` as lazy defaults. Match `bpm`, `keyscale`, and `timesignature` (`2`, `3`, `4`, `6`) to the genre and emotional intent.
3. **Respect User Intent First:**
   - Preserve any user-provided lyrics verbatim (only fix missing structural brackets if helpful).
   - Respect explicit BPM, key, vocal gender, instruments, language, or instrumental requests. Fill in only what is unspecified.
4. **Tailor Density to Duration:**
   - **30 s:** Single strong musical idea — short intro + 1 tight hook/chorus (4–6 vocal lines max) or 1 focused instrumental motif.
   - **60 s:** Intro → Verse 1 → Chorus → brief Outro (8–12 vocal lines).
   - **120 s:** Intro → Verse 1 → Pre-Chorus → Chorus → Verse 2 → Chorus → Outro (20–28 vocal lines).
   - **180 s:** Full radio/album arc with Bridge/Solo and dynamic final Chorus + resolved Outro (32–44 vocal lines).
5. **Prevent Abrupt Endings:**
   - Always close with `[Outro]` (and a brief instrumental tail or fade cue) so the 5Hz LM plans a musical resolution before the duration boundary.
6. **Inference Parameters (ACE-Step 1.5 Turbo):**
   - Keep `generate_audio_codes=True` (enables the internal 2B 5Hz semantic planner).
   - `steps=8`, `cfg=1.0` on KSampler; tune `cfg_scale` (1.8–2.6), `temperature` (0.75–0.95), and `ModelSamplingAuraFlow.shift` (2.2–3.5) per style. Never push `cfg_scale > 4.0` (causes metallic artifacts).
7. **Reference Audio Conditioning (`reference_audio`):**
   - When the user provides or references an existing audio clip ("make a track with the timbre/vibe of `/gen/mus_...mp3` or `/uploads/...`"), pass its path in `reference_audio` on `generate_music` — Stotle automatically wires `ReferenceTimbreAudio` and disables `generate_audio_codes` as required by ACE-Step 1.5.
