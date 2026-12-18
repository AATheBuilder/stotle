# AI Image, Edit & Video Generation Playbook

Use this playbook whenever generating **photorealistic images, product shots, brand visuals, character portraits, photo edits, or AI videos** with the local image and video engines. (Coded kinetic-type reels are animation-studio; posters around a photo are poster-design; original songs, instrumentals and reference-audio tracks are `music-studio`.)

---

## 1. Engine Selection (pick the right tool immediately)

| Goal | Tool call | Speed | Prompt style |
| :--- | :--- | :--- | :--- |
| Fast photorealism, candid, concepts | `generate_image` model `z-image-turbo` | ~5 s | Natural photography language: subject, lens, light, mood |
| Most lifelike photos: real-looking people, places, natural light | `generate_image` model `qwen-image-2.1` | ~8 s | Plain photographic description. Not for posters or graphic design, and it can miscount objects |
| Flagship art direction, products, posters, exact text | `generate_image` model `krea-2-turbo` | ~11 s | Rich art direction, studio lighting, literal words in quotes (`a sign reading "OPEN"`) |
| Change an existing photo (restyle, background, add/remove, combine up to 3) | `edit_image` `images` + `prompt` | ~10–15 s | A precise instruction: what changes and what must stay |
| Cinematic HD video with native audio (default) | `generate_video` model `ltx-2.5-nvfp4` | ~45–70 s | Camera choreography + action + ambient sound/dialogue |

- **Sizes:** square `1024x1024`, wide `1344x768` (16:9), portrait/reel `832x1216` (9:16), landscape `1216x832`. Video `aspect`: `16:9`, `9:16`, `1:1`.
- **Addresses:** pictures the user attaches are listed in their message as `/uploads/...`; every picture you make returns a `/gen/...` address. Pass these addresses to `edit_image` and `start_image`.
- Images are shown to the user automatically; don't paste their links. Describe briefly what you made and offer one useful variation.

---

## 2. Image Prompt Architecture (zero generic "AI look")
Never write lazy 5-word prompts. Build every prompt from 5 concrete layers:
1. **Subject & micro-details:** age, expression, posture, materials and fabric weave, hair and skin texture, natural imperfections.
2. **Environment & depth:** foreground element, midground subject, background context, natural depth of field.
3. **Light direction:** say where light comes from (`soft north window side light`, `warm tungsten rim light`, `overcast diffused daylight`, `golden-hour backlight`, `neon rain reflections`), never "good lighting".
4. **Camera & optics:** framing (`waist-up medium shot`, `35mm environmental portrait`, `85mm f/1.8 shallow depth of field`, `overhead flat lay`) and grade (`Kodak Portra 400`, `crisp commercial editorial`, `muted desaturated shadows`).
5. **Anti-slop guard:** describe skin pores, candid motion and lens grain instead of buzzwords (`8k masterpiece ultra hyperrealistic`).

For brand work, keep a consistent look across a set: same light, palette and lens words in every prompt; add "no text, no logos, no watermark" unless text is wanted.

---

## 3. Video Prompting Formula
Video models respond to **motion verbs, camera choreography and physical causality**, not static adjectives:
- **Formula:** `[subject action & micro-motion] + [camera movement] + [environment physics] + [light/pacing] + [sound]`.
  - Good: `"She slowly turns toward the camera with a confident smile, hair swaying in the evening breeze, slow dolly-in, golden sunset reflections shimmering on the water behind her, waves and distant gulls, smooth cinematic 24fps"`
  - Bad: `"beautiful woman beach sunset 4k"` (gives a frozen slideshow).
- **Master workflow (highest quality and control):**
  1. Make a razor-sharp keyframe with `generate_image` (`krea-2-turbo`) at the video's shape (1344x768 for 16:9, 832x1216 for 9:16).
  2. Animate exactly that frame: `generate_video` with `start_image: "/gen/<keyframe>.png"`, the same `aspect`, and a motion-only prompt (the picture already defines the look).
- Tell the user a video takes about a minute. One video at a time.

---

## 4. Edit Recipes
- **"Change the background / outfit / style":** `edit_image` with the photo and a precise instruction ("replace the background with a sunlit Lisbon street; keep the person, pose and lighting direction").
- **"Combine these":** pass up to 3 pictures in `images` and say what comes from each.
- Only work with photos the user provides or asks for. Never make sexual content of real, identifiable people, and never anything involving minors.
