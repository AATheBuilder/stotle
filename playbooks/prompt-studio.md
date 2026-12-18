# Prompt Studio Playbook (writing prompts for AI)

Use this playbook when the user wants **a prompt written or improved for an AI**: a system prompt for a chatbot or assistant, instructions for an agent, a prompt for another tool (Midjourney, ChatGPT, Stable Diffusion, Suno, video tools), a reusable template, or to fix a prompt that gives bad results. (Making pictures or videos with Stotle's own tools: media-studio.)

## 1. Understand the job
- Which model or tool runs it (local LLM, image model, video model)? What goes in, what must come out, who reads the output? What's going wrong now (if improving one)? Ask once if it's unclear.
- Get 1-3 real examples of input and the ideal output when possible; they matter more than any wording trick.

## 2. Text-AI prompts (system prompts, agents, templates)
Build it in this order:
1. **Role and situation**: who the AI is working for and what for, in plain words. Context beats "You are a world-class expert".
2. **The task**: what to do, step by step if order matters.
3. **Inputs**: what each input is, clearly marked (e.g. `<document>...</document>`, `{customer_message}` placeholders for templates).
4. **Output format**: exact shape (headings, JSON schema, length, language, tone). Show a short example of the output.
5. **Rules and edge cases**: what to do when information is missing, ambiguous, or off-topic. Say what TO do, not only what not to do. Explain the reason behind important rules; models follow reasons better than shouting.
6. **Examples**: 1-3 varied examples if the format or judgement is subtle.
- Plain, specific, calm language. No ALL CAPS threats, no stacked "IMPORTANT".
- Keep it as short as the job allows; every line should change behaviour.

## 3. Image and video prompts for other tools
- Image: subject and details -> setting -> light (direction and quality) -> camera and lens -> style and colour grade -> what to leave out. Follow the target tool's syntax (e.g. Midjourney parameters like `--ar 9:16`, Stable Diffusion tag-style with a negative prompt).
- Video: action and motion -> camera movement -> environment physics -> pacing -> sound (if supported).
- Music: genre, mood, tempo (BPM), instruments, vocal style, structure (verse/chorus), lyrics theme.

## 4. Test and improve
- When the prompt is for Stotle's own local model, test it: run it on 2-3 sample inputs (in this chat), show the outputs, and adjust what failed.
- When fixing a prompt: say what was causing the bad result in one line, then give the improved version.

## 5. Deliver
- The full prompt in one code block, ready to copy, with `{placeholders}` explained underneath.
- Offer to save it as a reusable template file if they'll use it often.
