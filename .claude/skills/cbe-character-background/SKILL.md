---
name: cbe-character-background
description: Write the missing background of a CBE character (who they are, age, heritage, job, personality, backstory) before their look is designed. Use when `node scripts/cbe.cjs brief` or `fill` reports missing fields, or when a user describes a character only loosely.
---

# Fill in a character's background

The background is step 1 of 3: **background** (who) → **profile** (how they look, in words) → **character file** (numbers Blender builds from). Every later choice follows from it, so make it specific.

## Steps
1. If there is no `characters/<id>.background.json` yet, put everything the user said into the brief:
   `node scripts/cbe.cjs brief <id> --name "…" --role civilian|hero|villain|sidekick|mentor|other --notes "<their own words about the look>"`
   Add `--age`, `--gender`, `--heritage` and `--occupation` when the user gave them. These are marked `user` and nothing overwrites them.
2. Read the printed list of missing fields. Write **only those** into an answers file in the scratchpad, as JSON:
   - `age` 18–95, `gender` female|male|nonbinary, `heritage` (a place or culture, in words), `occupation`
   - `personality`: 3–5 traits; `temperament`: calm|gentle|cheerful|energetic|stern|nervous|sly|tired (sets how fast they move)
   - `backstory`: 2–3 sentences with one concrete detail that could show in the look (a habit, a job, a scar, a favourite coat)
   - `visual`: only when the user named a drawing style (comic, cartoon, anime, pastel, sketch, crayon, watercolor, noir, realistic); `brief --style` or words in `--notes` set it too
   - optional: `era` modern|retro|future, `setting`, `build`, `height`, `signature` (up to 6 short items), `palette` (2–5 hex colours), `powers` for heroes and villains
3. Run `node scripts/cbe.cjs fill <id> --answers <file>`. Your fields are marked `agent`.
4. Show the user a short summary (name, age, job, two traits, the backstory) and go on to the profile (skill cbe-character-profile). There is no approval stop here; the sheet is the approval.

## Rules
- Keep everything the user said, word for word in meaning. Never change a `user` field. Ask only when the user's words contradict each other.
- Original people only: no celebrities, real private people or existing fictional characters. Adults only.
- Heritage is respectful and specific ("Nigerian-British", "Punjabi"), never a stereotype. Looks are not derived from heritage beyond the base-mesh blend and plausible colouring, and the user's notes always win.
- No AI model services or downloads. You are the AI filler. `fill <id> --auto` is the offline fallback: seeded, plain and repeatable. Use it only when the user asks for random characters or for tests.
