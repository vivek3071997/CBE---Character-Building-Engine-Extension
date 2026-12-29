# Changelog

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
