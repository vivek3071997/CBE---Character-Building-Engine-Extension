# Rules for coding agents

This repository builds one subject only: **characters** for Motion Forge, from superheroes to everyday people. Find your job, read its skill, and skip the rest.

| Job | Read |
| --- | --- |
| A user describes a new character, even loosely | [cbe-character-background](.claude/skills/cbe-character-background/SKILL.md), then [cbe-character-profile](.claude/skills/cbe-character-profile/SKILL.md), then [cbe-character-build](.claude/skills/cbe-character-build/SKILL.md) |
| Change how an existing character looks | [cbe-character-profile](.claude/skills/cbe-character-profile/SKILL.md) if it has a profile, otherwise edit `characters/<id>.character.json`; then [cbe-character-build](.claude/skills/cbe-character-build/SKILL.md) |
| The user approves a sheet | [cbe-character-build](.claude/skills/cbe-character-build/SKILL.md), step 4 |
| Add a new kind of detail (feature, garment, hair style, face slider) | [cbe-add-feature](.claude/skills/cbe-add-feature/SKILL.md) |
| Any other engine change | "Changing the engine" below, and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |

The pipeline: `brief` → `fill` → `profile` → `generate` → `draft` → **user approves the sheet** → `approve` → `build`. `node scripts/cbe.cjs` with no arguments lists every command.

## Always
- **Stop for approval.** Show the model sheet and stop. Never run `approve` on your own judgement or edit `*.approval.json`.
- **GPU only with permission.** Never run `gpu --allow` or change `gpu.limit` without the user's explicit yes. `node scripts/cbe.cjs gpu` shows the card and the current decision.
- Original designs only. If a request names or closely describes an existing character or a real person, offer an original one with the same feeling. Reference images guide style, never the design.
- Adults only, fully dressed, no sexualised poses or camera angles.
- Characters, backgrounds and profiles are data. Never add code, paths or URLs to them or to a spec.
- No downloads, AI model services or API keys without the user's explicit approval. The agent itself writes missing backgrounds.

## Changing the engine
- `src/runtime.js` runs in the browser: no DOM, network, `Date` or `Math.random`; under 150 KB.
- `src/schema.cjs` owns the top-level fields; `src/features/*.cjs` own face, figure, grooming and outfit. `src/authoring/*.cjs` is the background → profile → character pipeline; `scripts/pipeline.cjs` is its CLI. `src/features/visual.cjs` holds the style presets; `scripts/gpu.cjs` handles GPU detection, permission and the VRAM guard.
- New field: default, range, error text, README line and test. If the pipeline changes how existing characters look, raise `LOOK_VERSION`; every character then needs a new draft and approval.
- `blender/`:
  - `cbe_build.py`: the entry point
  - `body.py`: the human and its rig
  - `costume.py`: suit geometry and hair
  - `wear.py`: long hair, ponytails, buns and glasses
  - `shade.py`: suit colours
  - `people.py`: painted clothes, brows, marks, facial hair and make-up
  - `comic.py`: ink, gloss and strain folds (the comic and noir finishes)
  - `finishes.py`: the other drawn styles (cartoon, anime, pastel, sketch, crayon and watercolour)
  - `poses.py`: actions
- Keep `docs/ARCHITECTURE.md` true: when a flow, limit, file or rule it shows changes, update its diagram in the same change.
- Do not edit `dist/`; run `node scripts/cbe.cjs bundle`. Then run `npm test` and, in the Motion Forge checkout, `node scripts/extensions.cjs check cbe`.
- Never commit `cbe.config.local.json`, `build/`, reference media or machine paths.
