---
name: cbe-character-build
description: Generate a CBE character file from its profile, draft the model sheet in Blender, review it, get the user's approval, and build the full action pack. Use when a profile is ready, when a character.json was edited, or when the user approves a sheet.
---

# Build the character

1. `node scripts/cbe.cjs generate <id>` writes `characters/<id>.character.json` from the profile. Add `--force` to replace one; hand edits to that file are lost, so make lasting changes in the profile.
2. `node scripts/cbe.cjs draft <id>`, about 30 s. Open `build/<id>-draft-0/sheet.png` **yourself** before showing it, and fix these in the profile, then generate and draft again:
   - clothes that read as a jumpsuit (same colour top to toe)
   - hair or glasses cutting through the face
   - shoes that look like boots
   - unreadable colours against the skin
   - a face that doesn't match the card
3. Show the sheet and the card, and **stop**. Ask for approval in its own last line.
4. Only after the user's explicit yes: `node scripts/cbe.cjs approve <id>`, then `node scripts/cbe.cjs build <id>` (minutes; run it in the background). Never approve on your own judgement or edit `*.approval.json`.
5. Check a few frames in `packs/<id>/`, then use the character in Motion Forge (its `models` approval there is separate).

## What is painted and what is geometry
Clothes, jackets, patterns, brows, freckles, wrinkles, make-up and stubble/beards are **painted** on the body, so they follow every pose exactly. Trousers and coats are therefore fitted to the body, not loose. Hair (all styles, including long, ponytail and bun), glasses, gloves, boots, shoes, capes and armour are **geometry**. Skirts are painted for now. Tell the user when a request needs loose cloth.
