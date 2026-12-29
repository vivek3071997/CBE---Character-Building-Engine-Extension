"use strict";
/* Detail features added in CBE 0.3: face, body shape, brows, facial hair, skin marks, make-up, outfits, accessories.
   Each lives in its own module with its vocabulary, validation and (where it shapes the body) MPFB targets.
   NEUTRAL holds each feature's default, so a character that does not use a feature keeps the look hash it had
   before the feature existed (see schema.look). */
const face = require("./face.cjs"), figure = require("./figure.cjs"), grooming = require("./grooming.cjs"), outfit = require("./outfit.cjs"), visual = require("./visual.cjs");

function normalise(src, h) {
  return {
    face: face.normalise(src.face, h.num, h.pick, h.part, h.only),
    shape: figure.normalise((h.isObj(src.body) && src.body.shape) || undefined, h.num, h.part, h.only),
    brows: grooming.brows(src.brows, h),
    facialHair: grooming.facialHair(src.facialHair, h),
    marks: grooming.marks(src.marks, h),
    makeup: grooming.makeup(src.makeup, h),
    outfit: outfit.normalise(src.outfit, h),
    accessories: outfit.accessories(src.accessories, h),
  };
}

// All MPFB targets for a normalised source: face and body sliders, then the hand-written body.targets on top.
function targets(src) {
  const t = { ...face.targets(src.face), ...{} };
  for (const [k, v] of Object.entries(figure.targets(src.body.shape))) t[k] = Math.min(1, (t[k] || 0) + v);
  for (const [k, v] of Object.entries(src.body.targets)) t[k] = Math.min(1, (t[k] || 0) + v);
  return t;
}

// The recipe Blender builds: resolved targets, garment materials and shoes.
function expand(src) {
  const out = outfit.expand(src);
  return { ...out, body: { ...out.body, targets: targets(src) } };
}

module.exports = { face, figure, grooming, outfit, visual, normalise, targets, expand };
