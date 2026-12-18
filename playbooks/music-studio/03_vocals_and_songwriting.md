# Module 03: Vocals, Delivery & Songwriting Craft

## Specifying Vocal Persona in Tags
When `instrumental` is false, always specify clear vocal attributes in `tags` (2–3 concrete descriptors):
- **Voice Type:** `male vocals`, `female vocals`, `warm baritone male vocals`, `airy soprano female vocals`, `raspy tenor male vocals`, `smoky alto female vocals`, `male and female duet`
- **Delivery & Texture:** `intimate breathy delivery`, `soaring belted chorus`, `laid-back rhythmic rap flow`, `soulful melismatic runs`, `raw emotional grit`, `whispered close-mic vocals`, `layered choral harmonies`
- **Vocal Production:** `dry upfront vocals`, `lush vocal reverb`, `subtle double-tracked chorus`, `vintage slapback vocal delay`

If the user specifies a voice (e.g. "deep female voice", "aggressive male rap"), obey it strictly. Never add conflicting vocal tags.

## Lyric Writing & Rhythm Discipline
ACE-Step 1.5's 5Hz LM maps lyrics onto musical bars. Natural, rhythmic lyrics dramatically improve vocal clarity and phrasing:
1. **Syllable Pacing:**
   - Slow (65–85 BPM): **6–9 syllables per line** — leave room for sustained vowels and breath.
   - Mid-tempo (90–120 BPM): **7–11 syllables per line** — crisp conversational cadence.
   - Fast / Rap (125+ BPM or hip-hop): **10–14 syllables per line** — tight internal rhymes and percussive consonants.
2. **Stanza Shape:**
   - Verses: 4 lines per verse (vivid imagery, grounded story, conversational rhythm).
   - Pre-Chorus: 2 lines (rising tension, shorter punchy lines leading into the hook).
   - Chorus: 4 lines (memorable, singable, emotionally direct, anchored by a repeating title/hook line).
   - Bridge: 2–4 lines (fresh perspective, melodic/harmonic lift before the final chorus).
3. **Avoid AI-Lyric Clichés:**
   - Ban overused generic filler like *"neon lights in the dark", "chasing shadows", "echoes of the night", "dancing in the rain", "whispers in the wind"* unless the user explicitly asked for those themes.
   - Write concrete, sensory, human lines with specific images, natural contractions (`I'm`, `don't`, `we're`), and clear open vowels on stressed beats.
4. **Preserve User Lyrics:**
   - If the user already wrote lyrics, keep every word intact! Only add clean `[Verse]` / `[Chorus]` section headers if missing, and never rewrite their lines.
5. **Instrumental Mode:**
   - When `instrumental=True`, NEVER invent sung words. Use `[Instrumental]` (or pure instrumental structure markers like `[Intro]`, `[Main Theme]`, `[Build]`, `[Drop]`, `[Bridge]`, `[Outro]` with `[Instrumental]` — keep it minimal so no phantom vocals bleed in).
   - In `tags`, include `instrumental, no vocals`.
