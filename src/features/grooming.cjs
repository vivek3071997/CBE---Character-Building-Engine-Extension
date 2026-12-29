"use strict";
// Hair on the head is `hair` (schema.cjs keeps its v1 shape). This module adds brows, facial hair, skin marks and make-up.

const HAIR_STYLES = ["none", "buzz", "short", "swept", "afro", "curly", "bob", "long", "ponytail", "bun", "mohawk"];
const FACIAL = ["none", "stubble", "moustache", "goatee", "beard", "full"];

function brows(v, { num, hex, part, only }) {
  const b = part(v, "brows");
  only(b, ["thickness", "arch", "length", "color"], "brows");
  return { thickness: num(b.thickness, 0.5, 0, 1, "brows.thickness"), arch: num(b.arch, 0, 0, 1, "brows.arch"),
    length: num(b.length, 0.5, 0, 1, "brows.length"), color: b.color == null ? null : hex(b.color, null, "brows.color") };
}
function facialHair(v, { num, hex, pick, part, only }) {
  const f = part(v, "facialHair");
  only(f, ["style", "color", "density"], "facialHair");
  return { style: pick(f.style, "none", FACIAL, "facialHair.style"), color: f.color == null ? null : hex(f.color, null, "facialHair.color"),
    density: num(f.density, 0.8, 0.1, 1, "facialHair.density") };
}
function marks(v, { num, part, only }) {
  const m = part(v, "marks"), keys = ["freckles", "blush", "moles", "wrinkles", "scar"];
  only(m, keys, "marks");
  return Object.fromEntries(keys.map((k) => [k, num(m[k], 0, 0, 1, `marks.${k}`)]));
}
function makeup(v, { num, hex, part, only }) {
  const m = part(v, "makeup");
  only(m, ["lips", "liner", "shadow"], "makeup");
  return { lips: m.lips == null ? null : hex(m.lips, null, "makeup.lips"), liner: num(m.liner, 0, 0, 1, "makeup.liner"), shadow: m.shadow == null ? null : hex(m.shadow, null, "makeup.shadow") };
}

module.exports = { HAIR_STYLES, FACIAL, brows, facialHair, marks, makeup };
