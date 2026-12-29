"use strict";
// Character source: validation, defaults and the look hash. Data only: no code, paths or URLs.
const crypto = require("node:crypto");
const F = require("./features/index.cjs");

const CLIPS = ["idle", "guard", "run", "hover", "fly", "punch", "kick", "block", "hit", "leap", "land"];
const MOODS = ["neutral", "grit", "shout", "smirk"];
const FACINGS = ["right", "left"];
// Frame rates for rendered actions. They divide the 30 Hz cape simulation exactly, so capes keep their speed.
const RATES = [10, 15, 30];
const MASKS = ["none", "domino", "cowl", "helmet"];
const HAIR = F.grooming.HAIR_STYLES, SLEEVES = ["long", "short", "none"], RENDERS = ["comic", "real"];
const VISORS = ["visor", "tee", "slit"];
const WEAVES = ["rubber", "hex", "scale", "fine"];
const EMBLEMS = ["none", "chevron", "diamond", "bolt", "star", "ring", "wing"];
const ZONES = ["front", "yoke", "sides", "centre", "hips", "thighs", "mask"];
const PARTS = ["chest", "abs", "belt", "pauldrons", "bracers", "gloves", "fins", "thighs", "knees", "shins", "boots"];
const SOUNDS = ["whoosh", "whooshUp", "powerOn", "pop", "jump", "land", "bonk", "fall", "glitch", "explosion", "tick", "logoHit", "hum", "kick", "snare", "click", "none"];
// Bump when the pipeline changes how an unchanged source looks: every character then needs a fresh approval.
const LOOK_VERSION = 1;
const ROLES = ["hero", "villain", "civilian", "sidekick", "mentor", "other"];

const isObj = (v) => v && typeof v === "object" && !Array.isArray(v);

function normalise(input) {
  const errors = [], err = (at, m) => errors.push(`${at}: ${m}`);
  const src = isObj(input) ? input : {};
  if (!isObj(input)) err("source", "expected an object");
  const only = (o, keys, at) => { for (const k of Object.keys(o)) if (!keys.includes(k)) err(`${at}.${k}`, `unknown field (use ${keys.join(", ")})`); };
  const num = (v, d, lo, hi, at) => { if (v === undefined) return d; if (!Number.isFinite(v) || v < lo || v > hi) { err(at, `expected a number from ${lo} to ${hi}`); return d; } return v; };
  const pick = (v, d, list, at) => { if (v === undefined) return d; if (!list.includes(v)) { err(at, `use one of ${list.join(", ")}`); return d; } return v; };
  const hex = (v, d, at) => { if (v === undefined) return d; if (!/^#[\da-f]{6}$/i.test(v)) { err(at, "use a six-digit hex colour"); return d; } return v; };
  const part = (v, at) => { if (v === undefined) return {}; if (!isObj(v)) { err(at, "expected an object"); return {}; } return v; };
  only(src, ["cbe", "id", "name", "body", "skin", "eyes", "hair", "mask", "ears", "helmet", "headband", "sleeves", "style", "materials", "zones", "weave", "glowlines", "armour", "emblem", "cape", "persona", "render", "license", "face", "brows", "facialHair", "marks", "makeup", "outfit", "accessories"], "source");
  if (src.cbe !== 1) err("cbe", "expected 1");
  if (!/^[a-z][a-z0-9-]{1,23}$/.test(src.id || "")) err("id", "use 2–24 lowercase letters, digits or -");
  if (typeof src.name !== "string" || !src.name.trim() || src.name.length > 60) err("name", "expected 1–60 characters");

  const b = part(src.body, "body"), body = {};
  only(b, ["gender", "age", "muscle", "weight", "height", "proportions", "cupsize", "firmness", "ancestry", "targets", "shape"], "body");
  for (const [k, d] of [["gender", 1], ["age", 0.5], ["muscle", 0.8], ["weight", 0.5], ["height", 0.55], ["proportions", 0.8], ["cupsize", 0.5], ["firmness", 0.6]]) body[k] = num(b[k], d, 0, 1, `body.${k}`);
  if (body.age < 0.45) err("body.age", "CBE builds adult characters: use 0.45 (young adult) to 1 (old)");
  const anc = part(b.ancestry, "body.ancestry");
  only(anc, ["asian", "caucasian", "african"], "body.ancestry");
  const w = ["asian", "caucasian", "african"].map((k) => num(anc[k], 0, 0, 1, `body.ancestry.${k}`)), total = w[0] + w[1] + w[2];
  body.ancestry = total ? { asian: w[0] / total, caucasian: w[1] / total, african: w[2] / total } : { asian: 1 / 3, caucasian: 1 / 3, african: 1 / 3 };
  body.targets = {};
  for (const [k, v] of Object.entries(part(b.targets, "body.targets"))) {
    if (!/^[a-z]+\/[a-z0-9-]+$/.test(k) || /^genitals\//.test(k)) err(`body.targets.${k}`, 'use an MPFB target name such as "chin/chin-width-incr"');
    else body.targets[k] = num(v, 0, 0, 1, `body.targets.${k}`);
  }

  const materials = {};
  for (const [k, m] of Object.entries(part(src.materials, "materials"))) {
    if (!/^[a-z][a-zA-Z0-9]{0,23}$/.test(k)) { err(`materials.${k}`, "use a short lowercase name"); continue; }
    const at = `materials.${k}`, q = part(m, at);
    only(q, ["color", "metallic", "roughness", "glow"], at);
    materials[k] = { color: hex(q.color, "#808080", `${at}.color`), metallic: num(q.metallic, 0, 0, 1, `${at}.metallic`), roughness: num(q.roughness, 0.5, 0.05, 1, `${at}.roughness`), glow: num(q.glow, 0, 0, 20, `${at}.glow`) };
  }
  const feat = F.normalise(src, { num, pick, hex, part, only, isObj });
  if (!materials.primary) {
    if (feat.outfit) materials.primary = { color: feat.outfit.top.color, metallic: 0, roughness: 0.8, glow: 0 };   // everyday clothes need no suit colour
    else { err("materials.primary", "is required (the suit colour; or give an outfit)"); materials.primary = { color: "#808080", metallic: 0, roughness: 0.5, glow: 0 }; }
  }
  const names = Object.keys(materials), mat = (v, d, at) => pick(v, d, names, at);
  const zones = {}, z = part(src.zones, "zones");
  only(z, ZONES, "zones");
  for (const k of ZONES) if (z[k]) zones[k] = mat(z[k], "primary", `zones.${k}`);

  const mask = pick(src.mask, "none", MASKS, "mask"), e = part(src.eyes, "eyes"), h = part(src.hair, "hair"), hl = part(src.helmet, "helmet"), gl = part(src.glowlines, "glowlines");
  only(e, ["iris", "lens", "glow"], "eyes"); only(h, ["style", "color"], "hair"); only(hl, ["style", "crest", "face"], "helmet"); only(gl, ["color", "strength"], "glowlines");
  if (mask !== "none" && !zones.mask) zones.mask = "primary";
  const seen = new Set();
  const armour = (Array.isArray(src.armour) ? src.armour : (src.armour !== undefined && err("armour", "expected a list"), [])).map((a, i) => {
    const at = `armour[${i}]`, q = part(a, at);
    only(q, ["part", "material", "detail", "sole", "thickness", "plates", "size", "from"], at);
    const p = pick(q.part, null, PARTS, `${at}.part`);
    if (!q.part) err(`${at}.part`, `is required (${PARTS.join(", ")})`);
    if (seen.has(p)) err(`${at}.part`, `${p} is listed twice`);
    seen.add(p);
    const o = { part: p, material: mat(q.material, "primary", `${at}.material`), thickness: num(q.thickness, 0.005, 0.001, 0.03, `${at}.thickness`) };
    if (q.detail !== undefined) o.detail = mat(q.detail, "primary", `${at}.detail`);
    if (p === "boots" && q.sole !== undefined) o.sole = mat(q.sole, "primary", `${at}.sole`);
    if (p === "pauldrons") { o.plates = Math.round(num(q.plates, 2, 1, 4, `${at}.plates`)); o.size = num(q.size, 1, 0.6, 1.6, `${at}.size`); }
    if (p === "gloves" || p === "boots") o.from = num(q.from, p === "gloves" ? 0.62 : 0.3, 0.1, 0.9, `${at}.from`);
    return o;
  });
  const em = part(src.emblem, "emblem"), c = part(src.cape, "cape"), per = part(src.persona, "persona"), snd = part(per.sounds, "persona.sounds"), rn = part(src.render, "render"), li = part(src.license, "license");
  only(em, ["shape", "material", "size", "raise"], "emblem"); only(c, ["enabled", "material", "lining", "trim", "length", "flare", "stiffness", "width", "collar"], "cape");
  only(per, ["tempo", "sounds", "role"], "persona"); only(snd, ["hit", "step", "land", "swing"], "persona.sounds"); only(rn, ["facings", "size", "clips", "fps", "loopFps"], "render"); only(li, ["author", "license", "originality"], "license");
  const stl = part(src.style, "style");
  only(stl, ["render", "ink", "black", "shadow", "halftone", "dots", "gloss", "feather", "muscle", "folds"], "style");
  const list = (v, d, all, at) => { if (v === undefined) return d; if (!Array.isArray(v) || !v.length || v.some((x) => !all.includes(x))) { err(at, `expected a list of ${all.join(", ")}`); return d; } return all.filter((x) => v.includes(x)); };
  if (src.license !== undefined || errors.length === 0) for (const k of ["author", "license", "originality"]) if (typeof li[k] !== "string" || !li[k].trim()) err(`license.${k}`, "is required (state who made it, its licence, and that the design is original)");
  const out = {
    cbe: 1, id: src.id, name: src.name, body, skin: hex(src.skin, "#c98f6b", "skin"),
    eyes: { iris: hex(e.iris, "#5b3a21", "eyes.iris"), lens: hex(e.lens, "#eef6ff", "eyes.lens"), glow: num(e.glow, 0, 0, 20, "eyes.glow") },
    hair: { style: pick(h.style, "none", HAIR, "hair.style"), color: hex(h.color, "#1c120c", "hair.color") },
    mask, ears: num(src.ears, 0, 0, 1.5, "ears"),
    helmet: { style: pick(hl.style, "visor", VISORS, "helmet.style"), crest: num(hl.crest, 0, 0, 1.5, "helmet.crest"), face: hl.face == null ? null : mat(hl.face, null, "helmet.face") },
    materials, zones, weave: pick(src.weave, "rubber", WEAVES, "weave"), glowlines: { color: hex(gl.color, "#66e0ff", "glowlines.color"), strength: num(gl.strength, 0, 0, 20, "glowlines.strength") },
    armour, emblem: { shape: pick(em.shape, "none", EMBLEMS, "emblem.shape"), material: mat(em.material, "primary", "emblem.material"), size: num(em.size, 0.045, 0.015, 0.08, "emblem.size"), raise: num(em.raise, 0, -0.05, 0.05, "emblem.raise") },
    cape: { enabled: c.enabled === true, material: mat(c.material, "primary", "cape.material"), lining: hex(c.lining, "#201018", "cape.lining"), trim: c.trim ? mat(c.trim, null, "cape.trim") : null, length: num(c.length, 0.6, 0.3, 0.75, "cape.length"), flare: num(c.flare, 2, 1, 2.6, "cape.flare"), stiffness: num(c.stiffness, 0.35, 0, 1, "cape.stiffness"), width: num(c.width, 1, 0.4, 1, "cape.width"), collar: c.collar === true },
    headband: src.headband ? mat(src.headband, null, "headband") : null, sleeves: pick(src.sleeves, "long", SLEEVES, "sleeves"),
    // comic = inked print look; the numbers are light levels (0 dark, 1 lit) and strengths
    style: { render: pick(stl.render, "comic", RENDERS, "style.render"), ink: num(stl.ink, 1, 0.2, 2.5, "style.ink"), black: num(stl.black, 0.12, 0, 0.5, "style.black"), shadow: num(stl.shadow, 0.34, 0, 0.8, "style.shadow"),
      halftone: num(stl.halftone, 0.4, 0, 1, "style.halftone"), dots: num(stl.dots, 90, 40, 240, "style.dots"), gloss: num(stl.gloss, 1, 0, 2, "style.gloss"), feather: num(stl.feather, 0.16, 0, 0.6, "style.feather"),
      muscle: num(stl.muscle, 1.5, 0, 2, "style.muscle"), folds: num(stl.folds, 1, 0, 2, "style.folds") },
    face: feat.face, brows: feat.brows, facialHair: feat.facialHair, marks: feat.marks, makeup: feat.makeup, outfit: feat.outfit, accessories: feat.accessories,
    persona: { role: pick(per.role, "hero", ROLES, "persona.role"), tempo: num(per.tempo, 1, 0.5, 1.6, "persona.tempo"), sounds: Object.fromEntries([["hit", "bonk"], ["step", "tick"], ["land", "land"], ["swing", "whoosh"]].map(([k, d]) => [k, pick(snd[k], d, SOUNDS, `persona.sounds.${k}`)])) },
    render: { facings: list(rn.facings, ["right"], FACINGS, "render.facings"), clips: list(rn.clips, CLIPS, CLIPS, "render.clips"), size: Math.round(num(rn.size, 900, 400, 1600, "render.size")),
      // fps: frames per second for actions (null keeps each action's classic 6–16 fps); loopFps: for idle, guard and hover.
      fps: rn.fps === undefined || rn.fps === null ? null : pick(rn.fps, null, RATES, "render.fps"),
      loopFps: rn.loopFps === undefined || rn.loopFps === null ? null : pick(rn.loopFps, null, RATES, "render.loopFps") },
    license: li,
  };
  out.body.shape = feat.shape;
  if (errors.length) throw new Error(`Character source is not valid:\n  ${errors.join("\n  ")}`);
  return out;
}

const stable = (v) => Array.isArray(v) ? `[${v.map(stable).join(",")}]` : isObj(v) ? `{${Object.keys(v).sort().map((k) => `${JSON.stringify(k)}:${stable(v[k])}`).join(",")}}` : JSON.stringify(v ?? null);
// Identity of how a character looks. Timing, sounds, render size and names do not change it.
let NEUTRAL = null;
function look(src) {
  const { cbe, id, name, persona, render, license, ...all } = src;
  // features at their defaults are left out, so characters made before a feature existed keep their look
  NEUTRAL = NEUTRAL || F.normalise({}, { num: (v, d) => d, pick: (v, d) => d, hex: (v, d) => d, part: () => ({}), only: () => {}, isObj });
  const rest = { ...all, body: { ...all.body } };
  for (const k of ["face", "brows", "facialHair", "marks", "makeup", "outfit", "accessories"]) if (k in rest && stable(rest[k]) === stable(NEUTRAL[k])) delete rest[k];
  if (rest.body.shape && stable(rest.body.shape) === stable(NEUTRAL.shape)) delete rest.body.shape;
  return crypto.createHash("sha256").update(stable({ v: LOOK_VERSION, rest })).digest("hex").slice(0, 8);
}

module.exports = { normalise, look, CLIPS, MOODS, FACINGS, RATES, ROLES, LOOK_VERSION, stable, features: F };
