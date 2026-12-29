# Changelog

## 0.4.0 (2026-12-29)
- **Visual styles.** There are nine: comic, cartoon, anime, pastel, sketch, crayon, watercolor, noir and realistic.
  - Choose one with words in a description ("anime style"), `brief --style`, or `style.visual`.
  - Each is a preset of the finish numbers, and a character's own numbers win.
  - New numbers `texture` and `saturation`.
  - `cbe.cjs styles` lists them.
- **GPU.**
  - `cbe.cjs gpu` detects the card and its memory.
  - GPU path tracing (Cycles) for the realistic style runs only after the user allows it (`gpu --allow`).
  - A VRAM guard keeps the whole card at or under 80% (configurable): it admits Blender jobs while there's room, and stops and requeues the newest if the card goes over.
- **Existing characters unchanged.** Comic characters keep their look hashes and approvals. Clips that use CBE need their model sheets approved again, because the minor version changed.

## 0.3.0 (2026-12-29)
- **Everyday people.**
  - Outfits (top, pattern, jacket with lapels, trousers or jeans, shoes, belt) replace the suit for civilians.
  - Glasses are geometry.
  - New hair styles: curly, bob, long, ponytail, bun and mohawk.
- **Faces in detail.**
  - About 50 face sliders on MakeHuman targets, plus face shapes.
  - Brows (thickness, arch, length, colour).
  - Skin marks (freckles, moles, wrinkles, blush, scar).
  - Facial hair (stubble to full beard) and make-up.
  - Body-shape measurements.
- **A character pipeline.**
  - `brief` → `fill` → `profile` → `generate`: a background (who the character is) becomes a profile (how they look, in words, with reasons), which becomes the character file.
  - Missing background is written by the coding agent, or by a seeded offline filler (`fill --auto`).
  - User-given fields are never overwritten.
- **Agent skills** in `.claude/skills/`: background, profile, build and add-feature. `AGENTS.md` is now a router.
- **Existing characters unchanged.** New features at their defaults add nothing, so Ace, Juno and Rook keep their look hashes and approvals. Motion Forge clips that use CBE need their model sheets approved again, because the minor version changed.

## 0.2.1 (2026-12-29)
- Leaps no longer freeze in the air or stop before landing: the airborne drawings fill the whole flight, the body moves on a gravity arc (steady across, faster near the ground) and touches down exactly on the landing's contact frame. A following `land` action decides the flight time; `dur` is used only without one.

## 0.2.0 (2026-12-29)
- Smoother motion: `render.fps` and `render.loopFps` (10, 15 or 30) render real in-between frames, so an action keeps its length but gains frames. Ace and Rook now act at 30 fps (one picture per video frame) with idle, guard and hover loops at 15 fps. Their looks are unchanged.
- Rates divide the 30 Hz cape simulation exactly, so capes keep their speed.
- `step` on `cbe.character` and `cbe.duel` (1, 2, 3 or `"auto"`, the default): shows every rendered frame, or every 2nd/3rd for longer, keeping the timing. `auto` picks the smoothest step that fits the 96 character pictures a project allows.

## 0.1.0 (2026-12-29)
- First release: `cbe.character`, `cbe.duel` and `cbe.portrait`.
- Local Blender + MPFB pipeline with drafts, an approval gate and parallel builds.
- Comic rubber-suit finish: stretch, strain-driven folds, gloss, ink and halftone.
- Characters: Ace, Juno and Rook.
