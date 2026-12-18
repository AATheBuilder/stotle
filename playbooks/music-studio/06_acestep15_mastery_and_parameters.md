# Module 06: ACE-Step 1.5 Turbo Mastery & Inference Parameters

## Architecture of Installed Model (`ace_step_1.5_turbo_aio.safetensors`)
1. **Dual-Stage Conditioning (`TextEncodeAceStepAudio1.5`):**
   - **Qwen3-0.6B Text Encoder:** Encodes `# Caption` (`tags`) and `# Metas` (`bpm`, `timesignature`, `keyscale`, `duration`) + `# Lyric` (`language`, `lyrics`).
   - **Qwen3-2B 5Hz Semantic Audio-Code LM (`generate_audio_codes=True`):** Reads the caption, lyrics, and `<think>` YAML metadata (`bpm`, `duration`, `keyscale`, `timesignature`) and autoregressively plans `duration * 5` semantic audio codes (structure, melody, phrasing, rhythm) before diffusion.
2. **Diffusion Backbone (`KSampler` + `ModelSamplingAuraFlow`):**
   - 2B DiT distilled for **8 steps** (`steps=8`, `cfg=1.0`, `sampler_name="euler"`, `scheduler="simple"`).
   - `ModelSamplingAuraFlow.shift` controls structural vs textural emphasis (default `3.0`, effective range `2.0–3.5`).
3. **Optional Audio Reference (`ReferenceTimbreAudio`):**
   - Supported when an audio latent is supplied; set `generate_audio_codes=False` when doing timbre-reference conditioning.

## Prompt & Tag Formatting Rules
- **Optimal `tags` length:** 6–12 comma-separated descriptors (~15–35 words). Never write paragraphs.
- **Tag ordering:** Primary genre/subgenre first → mood/atmosphere → 2–4 specific instruments → vocal persona (or `instrumental, no vocals`) → mix/production texture.
- **Structural tags in `lyrics`:** `[Intro]`, `[Verse 1]`, `[Pre-Chorus]`, `[Chorus]`, `[Verse 2]`, `[Bridge]`, `[Instrumental Break]`, `[Guitar Solo]`, `[Drop]`, `[Outro]`, `[Instrumental]`.
- **Valid `language` codes:** `en`, `es`, `fr`, `de`, `it`, `pt`, `ja`, `ko`, `zh`, `yue`, `ru`, `ar`, `hi`, `tr`, `nl`, `pl`, `sv`, `vi`, `th`, `id`, `unknown`. Use `en` (or user's requested language) for vocals; `unknown` or `en` for instrumentals.

## Style-Optimized Inference Parameters (ACE-Step 1.5 Turbo)
All styles keep `steps=8`, `cfg=1.0`, `sampler_name="euler"`, `scheduler="simple"`, `generate_audio_codes=True`. Tune the 5Hz LM and AuraFlow shift per musical category:

| Musical Category | `cfg_scale` (LM) | `temperature` | `top_p` | `min_p` | `shift` | Rationale |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| Pop / Dance-Pop / Synthwave / Funk | 2.2 | 0.85 | 0.90 | 0.02 | 3.0 | Strong hook & structure adherence with lively melodic variation |
| Hip-Hop / Rap / Trap | 2.5 | 0.80 | 0.88 | 0.03 | 3.2 | Crisp rhythmic lyric alignment and tight drum pocket |
| R&B / Soul / Acoustic / Indie Folk | 2.0 | 0.85 | 0.90 | 0.02 | 2.8 | Natural vocal warmth, human phrasing, organic dynamics |
| Electronic / House / Techno / DnB | 2.2 | 0.85 | 0.90 | 0.02 | 3.0 | Solid rhythmic drive and clean drop structure |
| Rock / Indie Rock / Metal | 2.3 | 0.85 | 0.90 | 0.02 | 3.2 | Tight riff/drum structure and energetic vocal grit |
| Jazz / Blues / Neo-Classical | 1.8 | 0.90 | 0.92 | 0.01 | 2.5 | Organic harmonic freedom, expressive timing, natural timbre |
| Ambient / Cinematic / Lo-Fi Instrumental | 1.8 | 0.88 | 0.92 | 0.01 | 2.4 | Rich atmospheric texture and smooth tonal flow |

## Known Limitations & Mitigations
- **Metallic / harsh high-frequency artifacts:** Caused by `cfg_scale > 4.0` or KSampler `cfg > 1.0` on Turbo. Always keep KSampler `cfg=1.0` and LM `cfg_scale <= 2.8`.
- **Vocal bleed in instrumentals:** Always set `lyrics="[Instrumental]"` AND include `instrumental, no vocals` in `tags`.
- **Rushed or garbled lyrics:** Keep lyric line count strictly matched to `duration` and `bpm` (see Module 04).
- **Abrupt cutoff at end of track:** Always include `[Outro]` at the end of lyrics and `clean resolved ending` / `smooth outro` for instrumentals.
- **Wrong tempo/key feel:** Always pass accurate `bpm`, `keyscale`, and `timesignature` into `TextEncodeAceStepAudio1.5` rather than defaults.
