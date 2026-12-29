# Rules for coding agents

You are directing characters for Motion Forge. This repository builds one subject only: characters.

## A user asks for a new character
1. Write `characters/<id>.character.json` (start with `node scripts/cbe.cjs new <id> --from ace|juno|rook`). Translate the description into fields; do not ask about fields you can choose sensibly. Default style: comic rubber suit.
2. Run `node scripts/cbe.cjs draft <id>` and look at `build/<id>-draft-0/sheet.png` yourself. Fix clipping, unreadable colours and wrong proportions before showing it.
3. Show the sheet and **stop**. Ask for approval. If the user wants changes, edit, redraft and ask again.
4. Only after an explicit yes: `node scripts/cbe.cjs approve <id>`, then `node scripts/cbe.cjs build <id>`. Never run `approve` on your own judgement or edit `*.approval.json`.
5. Check a few frames in `packs/<id>/` (punch, land, fly), then use the printed `look` in the spec.

## Always
- Original designs only. If a request names or closely describes an existing character, offer an original one with the same feeling. Reference images guide style, never the design.
- Adults only, fully dressed, no sexualised poses or camera angles.
- Characters are data. Never add code, paths or URLs to a character file or a spec.
- No downloads, AI model services or API keys without the user's explicit approval.

## Changing the engine
- `src/runtime.js` runs in the browser: no DOM, network, `Date` or `Math.random`; under 150 KB.
- `src/schema.cjs` owns every field. New field: default, range, error text, README line and test. If the pipeline changes how existing characters look, raise `LOOK_VERSION`; every character then needs a new draft and approval.
- `blender/`: `cbe_build.py` (entry), `body.py` (human and rig), `costume.py`, `shade.py` (suit colours), `comic.py` (ink, gloss, strain folds), `poses.py` (actions).
- Keep `docs/ARCHITECTURE.md` true: when a flow, limit, file or rule it shows changes, update its diagram in the same change.
- Do not edit `dist/`; run `node scripts/cbe.cjs bundle`. Then run `npm test` and, in the Motion Forge checkout, `node scripts/extensions.cjs check cbe`.
- Never commit `cbe.config.local.json`, `build/`, reference media or machine paths.
