"use strict";
/* Step 3: profile words -> characters/<id>.character.json (the numbers Blender builds from).
   Pure and deterministic: the same profile always gives the same character, and schema.normalise validates it. */
const V = require("./vocab.cjs");
const S = require("../schema.cjs");

const LEVEL = { none: 0, light: 0.35, medium: 0.65, heavy: 1 };
const clamp = (v, lo = -1, hi = 1) => Math.max(lo, Math.min(hi, v));
const r3 = (v) => Math.round(v * 1000) / 1000;
const colour = (word, table, what) => {
  if (/^#[\da-f]{6}$/i.test(word || "")) return word;
  if (!table[word]) throw new Error(`profile: unknown ${what} "${word}". Use ${Object.keys(table).join(", ")} or a hex colour.`);
  return table[word];
};
// MPFB's age macro: 0.1875 = 11 years, 0.5 = 25, 1 = 90. CBE starts at 0.45 (adults only).
const ageMacro = (y) => clamp(y >= 25 ? 0.5 + ((y - 25) / 65) * 0.5 : 0.1875 + ((y - 11) / 14) * 0.3125, 0.45, 1);

function sum(phrases, table, what) {
  const out = {};
  for (const p of phrases) {
    if (!table[p]) throw new Error(`profile: unknown ${what} "${p}". Known: ${Object.keys(table).join(", ")}.`);
    for (const [k, v] of Object.entries(table[p])) out[k] = (out[k] || 0) + v;
  }
  return out;
}

function generate(p, { author = "Motion Forge contributors" } = {}) {
  const build = V.BUILDS[p.body.build];
  if (!build) throw new Error(`profile: unknown build "${p.body.build}". Use ${Object.keys(V.BUILDS).join(", ")}.`);
  if (V.HEIGHTS[p.body.height] === undefined) throw new Error(`profile: unknown height "${p.body.height}". Use ${Object.keys(V.HEIGHTS).join(", ")}.`);
  const hero = p.role === "hero" || p.role === "villain", fine = p.fine || {};
  const face = { shape: p.face.shape, shapeAmount: 0.5 }, sl = sum(p.face.features, V.FACE, "face feature");
  for (const [k, v] of Object.entries({ ...sl, ...(fine.face || {}) })) face[k] = r3(clamp(v));
  const shape = {};
  for (const [k, v] of Object.entries({ ...build.shape, ...(fine.shape || {}) })) shape[k] = r3(clamp(v));
  const brows = { thickness: 0.5, arch: 0, length: 0.5, ...sum(p.face.brows, V.BROWS, "brow") };

  const src = {
    cbe: 1, id: p.id, name: p.name,
    body: { gender: { female: 0, male: 1, androgynous: 0.5 }[p.body.gender], age: r3(ageMacro(p.body.age)), muscle: build.muscle, weight: build.weight,
      height: V.HEIGHTS[p.body.height], proportions: hero ? 0.9 : 0.55, ancestry: p.ancestry, shape },
    skin: V.SKIN[p.skin.tone] ? V.SKIN[p.skin.tone][p.skin.undertone] : colour(p.skin.tone, {}, "skin tone"),
    eyes: { iris: colour(p.eyes.color, V.EYES, "eye colour") },
    hair: { style: p.hair.style, color: colour(p.hair.color, V.HAIR, "hair colour") },
    face, brows,
    facialHair: { style: p.facialHair.style, ...(p.facialHair.color ? { color: colour(p.facialHair.color, V.HAIR, "facial hair colour") } : {}) },
    marks: Object.fromEntries(Object.entries(p.skin.marks).map(([k, v]) => [k, LEVEL[v] ?? v])),
    makeup: { ...(p.makeup.lips ? { lips: p.makeup.lips } : {}), liner: { none: 0, light: 0.4, bold: 0.8 }[p.makeup.liner] ?? 0 },
    accessories: { glasses: { style: p.accessories.glasses } },
    persona: { role: p.role, tempo: p.movement.tempo },
    render: { facings: [p.role === "villain" ? "left" : "right"], size: 900, fps: 30, loopFps: 15 },
    license: { author, license: "CC0-1.0", originality: "original design" },
  };
  if (p.suit) {
    const s = p.suit;
    Object.assign(src, {
      materials: { primary: { color: s.primary, roughness: 0.4 }, secondary: { color: s.secondary, roughness: 0.4 }, accent: { color: s.accent, roughness: 0.4 }, cloth: { color: s.secondary, roughness: 0.6 } },
      zones: { front: "secondary", ...(s.mask !== "none" ? { mask: "primary" } : {}) }, mask: s.mask, weave: "rubber",
      armour: [...(s.gloves ? [{ part: "gloves", material: "secondary", from: 0.42 }] : []), ...(s.boots ? [{ part: "boots", material: "secondary", from: 0.34 }] : []), { part: "belt", material: "accent", detail: "accent", thickness: 0.004 }],
      cape: { enabled: !!s.cape, material: "cloth", length: 0.58, flare: 1.7, width: 0.62, collar: true },
    });
  } else {
    const o = p.outfit, c = o.colors;
    Object.assign(src, {
      materials: {}, weave: "fine",
      outfit: { top: { style: o.top, color: c.top, pattern: o.pattern, accent: c.accent }, jacket: { style: o.jacket, color: c.jacket }, bottom: { style: o.bottom, color: c.bottom },
        shoes: { style: o.shoes, color: c.shoes }, ...(o.belt ? { belt: "#3a2a1e" } : {}) },
      // everyday cloth in the comic finish: matte, softer folds and muscle lines than a rubber suit
      style: (p.visual || "comic") === "comic" ? { gloss: 0.25, folds: 0.7, muscle: 0.6, halftone: 0.35 } : {},
    });
  }
  if (p.visual && p.visual !== "comic") src.style = { ...(src.style || {}), visual: p.visual };   // the preset sets the finish's numbers
  S.normalise(src);          // throws with every problem listed
  return src;
}

module.exports = { generate, ageMacro };
