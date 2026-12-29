# Reviewed plan

This extension merges two plans: the *Character Builder Engine* design in the Motion Forge repository (CBE) and an outside proposal for a local AI pipeline, *Character Studio* (CS). This page records what was kept, what changed and why.

## Kept
- From both: a local pipeline with no running cost, a picture the user approves before any heavy work, one data file per character, and a coding agent as the operator.
- From CS: headless Blender, the MPFB human with a standard skeleton, a cape simulation, and optional Draco GLB export.
- From CBE: a separate single-subject repository, components `character`, `duel` and `portrait`, personas, an action library, sounds on contact, determinism, and output made only of ordinary Motion Forge layers.

## Changed

| Proposal | Decision | Reason |
| --- | --- | --- |
| CS: load GLB files through a new `CharacterLoader` in the core | Render each action to transparent pictures and place them as image layers | The engine has no GLB loader and projects must work without extensions. Pictures need no core change and look identical everywhere. |
| CS: concept picture from FLUX or SDXL | The approval sheet is a render of the real model | A diffusion picture cannot match what the 3D step then builds, so the user would approve something they do not get. FLUX.1-schnell also needs far more graphics memory than common 8 GB cards in full precision. |
| CS: armour from Hunyuan3D-2 or TRELLIS | Costume parts are grown from the character's own body surface | They fit by construction, bend with the body and need no repair loop. [Hunyuan3D-2's licence](https://github.com/Tencent-Hunyuan/Hunyuan3D-2) excludes the EU, UK and South Korea, so it is not open source; [TRELLIS](https://github.com/microsoft/TRELLIS) asks for 16 GB of graphics memory. |
| CS: agent inspects `qa_check.png` and moves armour | Agent inspects the draft sheet; there are no offsets to tune | The cause of misaligned armour is gone. |
| CS: files in `extensions/character-studio` and `public/assets` | A separate repository, installed with `extensions.cjs` | Motion Forge's extension rules. |
| CBE: 2D vector anatomy first, pictures (P5) and 3D (P6) last | 3D-rendered pictures first | One body gives every view, correct muscles and foreshortening at once. Vector limbs would spend most of the 400-layer budget on one figure. |
| CBE: MakeHuman ruled out as AGPL | Allowed as a separate tool | MPFB's assets are CC0 and no GPL code is shipped. |
| CBE: drawn comic look; CS: realistic armoured heroes | Comic rubber suits: inked, glossy, stretchy | The project owner's reference and approval. A realistic finish remains as `"render": "real"`. |

## Status

| Phase | State |
| --- | --- |
| Body, suit, rubber behaviour, comic finish | done |
| 11 actions, 4 expressions, duel, portrait, sounds | done |
| Approval gate from draft to clip | done |
| More actions (grapple, throw, get up, talk with mouth shapes) | next |
| Hand shapes other than a fist or relaxed hand | next |
| More hair styles and body types | next |

## Proposals for the Motion Forge core
None is required. Each would help:
1. Accept a short transparent video as an asset, so an action costs one asset instead of about ten.
2. Leave hidden image layers out of each drawn frame, to speed up rendering.
3. Allow horizontal mirroring of an image layer, so one build serves both facings.
