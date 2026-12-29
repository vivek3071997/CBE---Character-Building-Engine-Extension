---
name: cbe-character-profile
description: Turn a CBE character's background into a model profile (face, body, skin, hair, clothes in plain words), check it, and adjust it to the user's description. Use after the background is complete, or when the user wants to change how a character looks before it is built.
---

# Design the look: the model profile

1. `node scripts/cbe.cjs profile <id>` writes `characters/<id>.profile.json` and a readable `<id>.card.md`, and prints the card. Every choice has a reason in `reasons`.
2. Compare the card with the user's words and the backstory. Edit the profile's **words** when something is off. Every allowed word is in `src/authoring/vocab.cjs`:
   - `body`: gender, age (years), build (slim … heavy), height (short … very tall)
   - `face.shape`, `face.features` (e.g. "hooked nose", "full lips", "strong jaw", "deep-set eyes"), `face.brows`
   - `skin.tone` + `undertone`, `skin.marks` (freckles, moles, wrinkles, blush, scar: none|light|medium|heavy)
   - `eyes.color`, `hair.style` + `color`, `facialHair.style` + `color`
   - `outfit` for people: top, pattern, jacket, bottom, shoes, belt, colours. `suit` for heroes and villains: primary, secondary, accent, mask, cape.
   - `accessories.glasses`, `makeup`, `movement.temperament`
   - `visual`: the drawing style. Run `node scripts/cbe.cjs styles` for the list; the default is comic
   - `fine.face` / `fine.shape`: raw sliders from -1 to 1 (see `src/features/face.cjs` and `figure.cjs`), for anything the words can't say
3. `profile <id> --force` derives the profile again from the background and drops your edits. Only use it after changing the background.
4. Next: skill cbe-character-build.

Ancestry in the profile only blends the base mesh. Say so if a user asks why a face looks the way it does, and offer `fine` sliders.
