"use strict";
// Face and head sliders. Each slider runs from -1 to 1 and drives a pair of MPFB targets
// (the "incr" side for positive values, the "decr" side for negative ones). Both sides of the face move together.
// Data only: names and numbers, so a character file never carries code.

const both = (t) => [`${t.split("/")[0]}/l-${t.split("/")[1]}`, `${t.split("/")[0]}/r-${t.split("/")[1]}`];
const pair = (up, down) => ({ up: [].concat(up), down: [].concat(down) });
const lr = (up, down) => pair(both(up), both(down));

// name: [what it means to a person, MPFB targets for +, MPFB targets for -]
const SLIDERS = {
  headWidth: ["narrow (-) or wide (+) head", pair("head/head-scale-horiz-incr", "head/head-scale-horiz-decr")],
  headLength: ["short (-) or long (+) head", pair("head/head-scale-vert-incr", "head/head-scale-vert-decr")],
  headFat: ["lean (-) or full (+) face", pair("head/head-fat-incr", "head/head-fat-decr")],
  forehead: ["low (-) or high (+) forehead", pair("forehead/forehead-scale-vert-incr", "forehead/forehead-scale-vert-decr")],
  temples: ["narrow (-) or wide (+) temples", pair("forehead/forehead-temple-incr", "forehead/forehead-temple-decr")],
  browHeight: ["low (-) or high (+) brows", pair("eyebrows/eyebrows-trans-up", "eyebrows/eyebrows-trans-down")],
  browAngle: ["sad, outer ends down (-) or stern, inner ends down (+)", pair("eyebrows/eyebrows-angle-up", "eyebrows/eyebrows-angle-down")],
  browRidge: ["flat (-) or heavy (+) brow ridge", pair("eyebrows/eyebrows-trans-forward", "eyebrows/eyebrows-trans-backward")],
  eyeSize: ["small (-) or large (+) eyes", lr("eyes/eye-scale-incr", "eyes/eye-scale-decr")],
  eyeSpacing: ["close-set (-) or wide-set (+) eyes", lr("eyes/eye-trans-out", "eyes/eye-trans-in")],
  eyeHeight: ["low (-) or high (+) eyes", lr("eyes/eye-trans-up", "eyes/eye-trans-down")],
  eyeTilt: ["downturned (-) or upturned (+) outer corners", lr("eyes/eye-corner2-up", "eyes/eye-corner2-down")],
  eyeOpen: ["narrow (-) or round, open (+) eyes", lr("eyes/eye-height2-incr", "eyes/eye-height2-decr")],
  eyelids: ["deep-set (-) or hooded (+) lids", lr("eyes/eye-eyefold-down", "eyes/eye-eyefold-up")],
  epicanthus: ["no (-) or pronounced (+) inner eye fold", lr("eyes/eye-epicanthus-in", "eyes/eye-epicanthus-out")],
  eyeBags: ["smooth (-) or puffy (+) under-eyes", lr("eyes/eye-bag-incr", "eyes/eye-bag-decr")],
  noseSize: ["small (-) or large (+) nose", pair("nose/nose-volume-incr", "nose/nose-volume-decr")],
  noseLength: ["short (-) or long (+) nose", pair("nose/nose-scale-vert-incr", "nose/nose-scale-vert-decr")],
  noseWidth: ["narrow (-) or broad (+) nose", pair("nose/nose-scale-horiz-incr", "nose/nose-scale-horiz-decr")],
  noseProjection: ["flat (-) or prominent (+) nose", pair("nose/nose-scale-depth-incr", "nose/nose-scale-depth-decr")],
  noseBridge: ["straight (-) or humped (+) bridge", pair("nose/nose-hump-incr", "nose/nose-hump-decr")],
  noseCurve: ["concave, scooped (-) or convex, hooked (+)", pair("nose/nose-curve-convex", "nose/nose-curve-concave")],
  noseTip: ["drooping (-) or upturned (+) tip", pair("nose/nose-point-up", "nose/nose-point-down")],
  noseTipWidth: ["pointed (-) or bulbous (+) tip", pair("nose/nose-point-width-incr", "nose/nose-point-width-decr")],
  nostrils: ["narrow (-) or flared (+) nostrils", pair("nose/nose-flaring-incr", "nose/nose-flaring-decr")],
  mouthWidth: ["small (-) or wide (+) mouth", pair("mouth/mouth-scale-horiz-incr", "mouth/mouth-scale-horiz-decr")],
  upperLip: ["thin (-) or full (+) upper lip", pair("mouth/mouth-upperlip-volume-incr", "mouth/mouth-upperlip-volume-decr")],
  lowerLip: ["thin (-) or full (+) lower lip", pair("mouth/mouth-lowerlip-volume-incr", "mouth/mouth-lowerlip-volume-decr")],
  cupidsBow: ["flat (-) or defined (+) cupid's bow", pair("mouth/mouth-cupidsbow-incr", "mouth/mouth-cupidsbow-decr")],
  mouthCorners: ["downturned (-) or upturned (+) mouth", pair("mouth/mouth-angles-up", "mouth/mouth-angles-down")],
  dimples: ["none (-) or deep (+) dimples", pair("mouth/mouth-dimples-in", "mouth/mouth-dimples-out")],
  laughLines: ["none (-) or deep (+) laugh lines", pair("mouth/mouth-laugh-lines-in", "mouth/mouth-laugh-lines-out")],
  cheekbones: ["soft (-) or high, sharp (+) cheekbones", lr("cheek/cheek-bones-incr", "cheek/cheek-bones-decr")],
  cheeks: ["hollow (-) or round (+) cheeks", lr("cheek/cheek-volume-incr", "cheek/cheek-volume-decr")],
  jaw: ["narrow (-) or broad, strong (+) jaw", pair("chin/chin-bones-incr", "chin/chin-bones-decr")],
  jawDrop: ["short (-) or long (+) lower jaw", pair("chin/chin-jaw-drop-incr", "chin/chin-jaw-drop-decr")],
  chinWidth: ["pointed (-) or wide (+) chin", pair("chin/chin-width-incr", "chin/chin-width-decr")],
  chinHeight: ["short (-) or tall (+) chin", pair("chin/chin-height-incr", "chin/chin-height-decr")],
  chinJut: ["receding (-) or jutting (+) chin", pair("chin/chin-prognathism-incr", "chin/chin-prognathism-decr")],
  chinCleft: ["smooth (-) or cleft (+) chin", pair("chin/chin-cleft-incr", "chin/chin-cleft-decr")],
  earSize: ["small (-) or large (+) ears", lr("ears/ear-scale-incr", "ears/ear-scale-decr")],
  earsOut: ["flat (-) or sticking-out (+) ears", lr("ears/ear-wing-incr", "ears/ear-wing-decr")],
  earLobes: ["small (-) or large (+) lobes", lr("ears/ear-lobe-incr", "ears/ear-lobe-decr")],
  neck: ["slim (-) or thick (+) neck", pair("neck/neck-scale-horiz-incr", "neck/neck-scale-horiz-decr")],
};
// Overall head shapes (MPFB blends); amount 0..1.
const SHAPES = { oval: "head/head-oval", round: "head/head-round", square: "head/head-square", heart: "head/head-invertedtriangular",
  long: "head/head-rectangular", diamond: "head/head-diamond", triangle: "head/head-triangular" };

function normalise(v, num, pick, part, only) {
  const f = part(v, "face"), out = { shape: pick(f.shape, "oval", Object.keys(SHAPES), "face.shape"), shapeAmount: num(f.shapeAmount, 0, 0, 1, "face.shapeAmount") };
  only(f, ["shape", "shapeAmount", ...Object.keys(SLIDERS)], "face");
  for (const k of Object.keys(SLIDERS)) out[k] = num(f[k], 0, -1, 1, `face.${k}`);
  return out;
}

// face -> { "nose/nose-hump-incr": 0.4, ... }
function targets(face) {
  const t = {};
  if (face.shapeAmount > 0) t[SHAPES[face.shape]] = face.shapeAmount;
  for (const [k, [, p]] of Object.entries(SLIDERS)) {
    const v = face[k];
    if (!v) continue;
    for (const name of v > 0 ? p.up : p.down) t[name] = Math.min(1, (t[name] || 0) + Math.abs(v));
  }
  return t;
}

module.exports = { SLIDERS, SHAPES, normalise, targets, describe: (k) => SLIDERS[k] && SLIDERS[k][0] };
