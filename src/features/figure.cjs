"use strict";
// Body-shape sliders (-1..1), on top of the macro body (gender, age, muscle, weight, height, proportions).
const pair = (up, down) => ({ up: [up], down: [down] });

const SLIDERS = {
  shoulders: ["narrow (-) or broad (+) shoulders", pair("torso/measure-shoulder-dist-incr", "torso/measure-shoulder-dist-decr")],
  chest: ["small (-) or large (+) chest", pair("torso/measure-bust-circ-incr", "torso/measure-bust-circ-decr")],
  waist: ["narrow (-) or thick (+) waist", pair("torso/measure-waist-circ-incr", "torso/measure-waist-circ-decr")],
  hips: ["narrow (-) or wide (+) hips", pair("torso/measure-hips-circ-incr", "torso/measure-hips-circ-decr")],
  belly: ["flat (-) or round (+) belly", pair("stomach/stomach-pregnant-incr", "stomach/stomach-pregnant-decr")],
  vshape: ["straight (-) or V-shaped (+) torso", pair("torso/torso-vshape-incr", "torso/torso-vshape-decr")],
  torsoLength: ["short (-) or long (+) torso", pair("torso/measure-napetowaist-dist-incr", "torso/measure-napetowaist-dist-decr")],
  neckLength: ["short (-) or long (+) neck", pair("neck/measure-neck-height-incr", "neck/measure-neck-height-decr")],
  buttocks: ["flat (-) or full (+) buttocks", pair("buttocks/buttocks-volume-incr", "buttocks/buttocks-volume-decr")],
};

function normalise(v, num, part, only) {
  const s = part(v, "body.shape"), out = {};
  only(s, Object.keys(SLIDERS), "body.shape");
  for (const k of Object.keys(SLIDERS)) out[k] = num(s[k], 0, -1, 1, `body.shape.${k}`);
  return out;
}

function targets(shape) {
  const t = {};
  for (const [k, [, p]] of Object.entries(SLIDERS)) {
    const v = shape[k];
    if (v) for (const name of v > 0 ? p.up : p.down) t[name] = Math.min(1, (t[name] || 0) + Math.abs(v));
  }
  return t;
}

module.exports = { SLIDERS, normalise, targets };
