"use strict";
/* Visual styles: how a character is drawn, independent of who they are. Each preset sets the finish's numbers;
   any number the character file gives itself wins. "comic" is the classic CBE finish and stays the default.
   Blender draws each one in blender/finishes.py (comic and noir in comic.py; realistic is lit physically). */

// ink: outline weight · black: where light turns to solid black · shadow: where the shadow tone starts
// halftone/dots: printed dots · gloss: drawn highlights · feather: brushy shadow edges · muscle: lines in muscle valleys
// folds: strain folds on suits · texture: the medium's grain (pencil, wax, paper) · saturation: colour strength
const VISUALS = {
  comic:      { about: "inked comic book: hard shadows, halftone dots, gloss", ink: 1, black: 0.12, shadow: 0.34, halftone: 0.4, dots: 90, gloss: 1, feather: 0.16, muscle: 1.5, folds: 1, texture: 0, saturation: 1 },
  cartoon:    { about: "clean animated cartoon: bold even lines, two flat tones, bright colour", ink: 1.25, black: 0.04, shadow: 0.30, halftone: 0, dots: 90, gloss: 0.6, feather: 0, muscle: 0.4, folds: 0.6, texture: 0, saturation: 1.25 },
  anime:      { about: "anime cel shading: thin lines, crisp cool shadows, rim light, hair shine", ink: 0.55, black: 0, shadow: 0.42, halftone: 0, dots: 90, gloss: 0.5, feather: 0, muscle: 0.25, folds: 0.4, texture: 0, saturation: 1.1 },
  pastel:     { about: "soft pastel: chalky light colours, gentle gradients, coloured lines", ink: 0.5, black: 0, shadow: 0.30, halftone: 0, dots: 90, gloss: 0.2, feather: 0.05, muscle: 0.3, folds: 0.4, texture: 0.35, saturation: 0.85 },
  sketch:     { about: "pencil sketch: graphite lines and hatching on paper, a light colour wash", ink: 0.7, black: 0.06, shadow: 0.45, halftone: 0, dots: 90, gloss: 0, feather: 0.2, muscle: 1, folds: 0.6, texture: 0.9, saturation: 0.35 },
  crayon:     { about: "wax crayon: waxy strokes, paper showing through, wobbly lines", ink: 0.9, black: 0.03, shadow: 0.36, halftone: 0, dots: 90, gloss: 0, feather: 0.25, muscle: 0.6, folds: 0.5, texture: 0.9, saturation: 1.15 },
  watercolor: { about: "watercolour: soft washes, pigment pooling at shadow edges, paper grain", ink: 0.35, black: 0, shadow: 0.40, halftone: 0, dots: 90, gloss: 0, feather: 0.3, muscle: 0.4, folds: 0.4, texture: 0.7, saturation: 0.85 },
  noir:       { about: "noir ink: black and white, deep blacks, hard light", ink: 1.3, black: 0.3, shadow: 0.45, halftone: 0.2, dots: 90, gloss: 0.8, feather: 0.2, muscle: 1.4, folds: 1, texture: 0.2, saturation: 0 },
  realistic:  { about: "realistic: physically lit skin and cloth, no outlines (GPU path tracing when allowed)", ink: 0, black: 0, shadow: 0.34, halftone: 0, dots: 90, gloss: 1, feather: 0, muscle: 0, folds: 1, texture: 0, saturation: 1 },
};
const NAMES = Object.keys(VISUALS);
const KEYS = ["ink", "black", "shadow", "halftone", "dots", "gloss", "feather", "muscle", "folds", "texture", "saturation"];
const RANGES = { ink: [0, 2.5], black: [0, 0.5], shadow: [0, 0.8], halftone: [0, 1], dots: [40, 240], gloss: [0, 2], feather: [0, 0.6], muscle: [0, 2], folds: [0, 2], texture: [0, 1], saturation: [0, 2] };

// words a user might write -> preset (longest phrases are tried first)
const WORDS = {
  "comic book": "comic", comic: "comic", "pop art": "comic", "graphic novel": "comic",
  cartoon: "cartoon", cartoony: "cartoon", "animated": "cartoon", "toon": "cartoon", "saturday morning": "cartoon",
  anime: "anime", manga: "anime", "cel shaded": "anime", "cel-shaded": "anime", "japanese animation": "anime",
  pastel: "pastel", chalk: "pastel", "soft colours": "pastel", "soft colors": "pastel",
  sketch: "sketch", pencil: "sketch", graphite: "sketch", "line drawing": "sketch", hatching: "sketch", drawn: "sketch",
  crayon: "crayon", crayons: "crayon", "wax": "crayon", "kids drawing": "crayon", "child's drawing": "crayon",
  watercolor: "watercolor", watercolour: "watercolor", "water colour": "watercolor", "painted": "watercolor", gouache: "watercolor",
  noir: "noir", "black and white": "noir", "black & white": "noir", monochrome: "noir", "ink wash": "noir",
  realistic: "realistic", "photo-real": "realistic", photoreal: "realistic", "photo real": "realistic", "lifelike": "realistic", "real life": "realistic", "3d render": "realistic",
};

/** The preset a description asks for, or null. */
function fromWords(text) {
  const t = ` ${String(text || "").toLowerCase().replace(/[^a-z0-9&'\- ]+/g, " ")} `;
  const hit = Object.keys(WORDS).sort((a, b) => b.length - a.length).find((w) => t.includes(` ${w} `) || t.includes(` ${w}-style `) || t.includes(` ${w} style`));
  return hit ? WORDS[hit] : null;
}

/** style block: preset name in `visual` (or legacy render:"real"), numbers default from the preset. */
function normalise(stl, { num, pick }, legacyRender) {
  const visual = pick(stl.visual, legacyRender === "real" ? "realistic" : "comic", NAMES, "style.visual");
  const p = VISUALS[visual], out = { visual, render: visual === "realistic" ? "real" : "comic" };
  for (const k of KEYS) out[k] = num(stl[k], p[k], RANGES[k][0], RANGES[k][1], `style.${k}`);
  return out;
}

/** For the look hash: a comic style with comic numbers hashes exactly as before visual styles existed. */
function legacy(style) {
  if (style.visual !== "comic" || style.texture !== 0 || style.saturation !== 1) return style;
  const { visual, texture, saturation, ...rest } = style;
  return rest;
}

module.exports = { VISUALS, NAMES, KEYS, RANGES, WORDS, fromWords, normalise, legacy };
