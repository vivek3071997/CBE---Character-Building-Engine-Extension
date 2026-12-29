"use strict";
// Everyday clothes for people who are not in a hero suit. With an outfit, the body is painted as garments
// (top, bottom) instead of a suit, shoes become real geometry (reusing the boot builder), and a jacket is a shell.

const TOPS = ["tee", "shirt", "polo", "tank", "sweater", "hoodie", "blouse"];
const JACKETS = ["none", "jacket", "blazer", "coat", "vest"];
const BOTTOMS = ["jeans", "trousers", "shorts", "skirt"];
const SHOES = ["sneakers", "shoes", "boots"];
const PATTERNS = ["plain", "stripes", "check", "dots"];
const GLASSES = ["none", "round", "square", "aviator", "sunglasses"];
// how far up the shin each shoe reaches (fraction from the ankle to the knee, as for armour boots)
// where the shoe ends, as a fraction of the shin from knee (0) to ankle (1)
const SHOE_TOP = { sneakers: 0.80, shoes: 0.88, boots: 0.40 };

function normalise(v, { num, hex, pick, part, only }) {
  if (v === undefined || v === null) return null;
  const o = part(v, "outfit");
  only(o, ["top", "jacket", "bottom", "shoes", "belt"], "outfit");
  const t = part(o.top, "outfit.top"), j = part(o.jacket, "outfit.jacket"), b = part(o.bottom, "outfit.bottom"), s = part(o.shoes, "outfit.shoes");
  only(t, ["style", "color", "pattern", "accent", "sleeves"], "outfit.top"); only(j, ["style", "color", "open"], "outfit.jacket");
  only(b, ["style", "color"], "outfit.bottom"); only(s, ["style", "color", "sole"], "outfit.shoes");
  const top = pick(t.style, "tee", TOPS, "outfit.top.style");
  return {
    top: { style: top, color: hex(t.color, "#e8e4dc", "outfit.top.color"), pattern: pick(t.pattern, "plain", PATTERNS, "outfit.top.pattern"), accent: hex(t.accent, "#2a3550", "outfit.top.accent"),
      // sleeve length: 0 none, 0.5 short, 1 long (to the wrist)
      sleeves: num(t.sleeves, { tee: 0.5, polo: 0.5, tank: 0, shirt: 1, sweater: 1, hoodie: 1, blouse: 1 }[top], 0, 1, "outfit.top.sleeves") },
    jacket: { style: pick(j.style, "none", JACKETS, "outfit.jacket.style"), color: hex(j.color, "#3b3f4a", "outfit.jacket.color"), open: j.open !== false },
    bottom: { style: pick(b.style, "jeans", BOTTOMS, "outfit.bottom.style"), color: hex(b.color, b.style === "jeans" || b.style === undefined ? "#3d5a80" : "#3a3a40", "outfit.bottom.color") },
    shoes: { style: pick(s.style, "sneakers", SHOES, "outfit.shoes.style"), color: hex(s.color, "#f2f2f2", "outfit.shoes.color"), sole: hex(s.sole, "#d9d4c8", "outfit.shoes.sole") },
    belt: o.belt == null ? null : hex(o.belt, null, "outfit.belt"),
  };
}

function accessories(v, { hex, pick, part, only }) {
  const a = part(v, "accessories"), g = part(a.glasses, "accessories.glasses");
  only(a, ["glasses"], "accessories"); only(g, ["style", "color", "lens"], "accessories.glasses");
  return { glasses: { style: pick(g.style, "none", GLASSES, "accessories.glasses.style"), color: hex(g.color, "#1b1b1f", "accessories.glasses.color"), lens: hex(g.lens, "#9fb8c8", "accessories.glasses.lens") } };
}

/* What the Blender build needs, derived from an outfit: materials named after garments and shoes as boots.
   The source keeps the outfit as written; this is applied to the job only. */
function expand(src) {
  const o = src.outfit;
  if (!o) return src;
  const m = (color, roughness) => ({ color, metallic: 0, roughness, glow: 0 });
  const materials = { ...src.materials, top: m(o.top.color, 0.8), topAccent: m(o.top.accent, 0.8), bottom: m(o.bottom.color, o.bottom.style === "jeans" ? 0.75 : 0.7),
    shoe: m(o.shoes.color, o.shoes.style === "shoes" ? 0.35 : 0.6), sole: m(o.shoes.sole, 0.7), jacket: m(o.jacket.color, 0.7), ...(o.belt ? { belt: m(o.belt, 0.45) } : {}) };
  if (!src.materials.primary) materials.primary = materials.top;
  const armour = src.armour.filter((a) => a.part !== "boots").concat([{ part: "boots", material: "shoe", sole: "sole", thickness: 0.005, from: SHOE_TOP[o.shoes.style] }]);
  return { ...src, materials, armour };
}

module.exports = { TOPS, JACKETS, BOTTOMS, SHOES, PATTERNS, GLASSES, normalise, accessories, expand };
