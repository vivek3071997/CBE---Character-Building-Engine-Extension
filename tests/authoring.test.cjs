// The character pipeline: background -> profile -> character file, and the feature modules behind it.
const test = require("node:test");
const assert = require("node:assert/strict");
const S = require("../src/schema.cjs");
const B = require("../src/authoring/background.cjs");
const P = require("../src/authoring/profile.cjs");
const G = require("../src/authoring/generate.cjs");
const F = require("../src/features/index.cjs");

const full = (id, given = {}) => B.autofill(B.start(id, given));

test("a brief marks the user's fields and lists what is missing", () => {
  const bg = B.start("mira", { name: "Mira", role: "civilian", lookNotes: "tall, red hair" });
  assert.equal(bg.sources.name, "user");
  assert.deepEqual(B.missing(bg).sort(), ["age", "backstory", "gender", "heritage", "occupation", "personality", "temperament"]);
});
test("agent answers never overwrite the user's own fields", () => {
  const bg = B.merge(B.start("mira", { name: "Mira", age: 40 }), { name: "Other", age: 22, gender: "female" }, "agent");
  assert.equal(bg.name, "Mira");
  assert.equal(bg.age, 40);
  assert.equal(bg.sources.gender, "agent");
});
test("the offline filler is complete, valid and repeatable", () => {
  const a = full("kit"), b = full("kit");
  assert.deepEqual(B.missing(a), []);
  assert.deepEqual(a, b);
  assert.equal(a.sources.backstory, "auto");
});
test("the filler reads gender and age from the user's own words", () => {
  const bg = full("olda", { lookNotes: "an old woman with a cane" });
  assert.equal(bg.gender, "female");
  assert.ok(bg.age >= 66);
});
test("invalid backgrounds name the field", () => {
  assert.throws(() => B.validate({ cbe: 1, id: "ab", age: 12 }), /age/);
  assert.throws(() => B.validate({ cbe: 1, id: "ab", gender: "robot" }), /gender/);
});
test("a profile needs a complete background", () => {
  assert.throws(() => P.make(B.start("mira", { name: "Mira" })), /missing/);
});
test("the user's look notes win over seeded choices", () => {
  const p = P.make(full("nell", { role: "civilian", lookNotes: "a woman with curly auburn hair, freckles, round glasses and a full beard" }));
  assert.equal(p.hair.style, "curly");
  assert.equal(p.hair.color, "auburn");
  assert.equal(p.accessories.glasses, "round");
  assert.notEqual(p.skin.marks.freckles, "none");
  assert.equal(p.facialHair.style, "full");
});
test("age shows in hair and wrinkles", () => {
  const p = P.make(full("gran", { role: "civilian", age: 78, lookNotes: "a short woman" }));
  assert.ok(["white", "gray"].includes(p.hair.color));
  assert.equal(p.skin.marks.wrinkles, "heavy");
});
test("people wear clothes; heroes and villains wear suits", () => {
  const c = P.make(full("ciro", { role: "civilian", occupation: "chef" }));
  assert.ok(c.outfit && !c.suit);
  const h = P.make(full("vex", { role: "villain" }));
  assert.ok(h.suit && !h.outfit);
});
test("every role and seed generates a valid character", () => {
  for (const role of S.ROLES) for (let i = 0; i < 12; i++) {
    const src = G.generate(P.make(full(`r${role.slice(0, 3)}${i}`, { role })));
    assert.doesNotThrow(() => S.normalise(src), `${role} ${i}`);
  }
});
test("generation is deterministic", () => {
  const p = P.make(full("dana", { role: "civilian" }));
  assert.equal(S.stable(G.generate(p)), S.stable(G.generate(p)));
});
test("unknown profile words are refused with the allowed list", () => {
  const p = P.make(full("dana", { role: "civilian" }));
  assert.throws(() => G.generate({ ...p, face: { ...p.face, features: ["laser nose"] } }), /laser nose/);
  assert.throws(() => G.generate({ ...p, body: { ...p.body, build: "blob" } }), /build/);
});
test("age maps to MakeHuman's macro and never goes below adult", () => {
  assert.equal(G.ageMacro(25), 0.5);
  assert.equal(G.ageMacro(90), 1);
  assert.equal(G.ageMacro(18), 0.45);
});
test("face phrases become real MakeHuman targets", () => {
  const p = P.make(full("tara", { role: "civilian", lookNotes: "hooked nose, full lips, high cheekbones" }));
  const t = F.targets(S.normalise(G.generate(p)));
  assert.ok(Object.keys(t).some((k) => k.startsWith("nose/")));
  assert.ok(Object.keys(t).some((k) => k.startsWith("cheek/")));
  for (const v of Object.values(t)) assert.ok(v > 0 && v <= 1);
});
test("an outfit expands into cloth materials and low shoes", () => {
  const src = S.normalise(G.generate(P.make(full("tom", { role: "civilian", occupation: "nurse" }))));
  const x = F.expand(src);
  for (const m of ["top", "bottom", "shoe", "sole"]) assert.ok(x.materials[m], m);
  const shoes = x.armour.find((a) => a.part === "boots");
  assert.ok(shoes.from >= 0.4);
});
test("features at their defaults leave the look hash alone", () => {
  const base = { cbe: 1, id: "tess", name: "Tess", materials: { primary: { color: "#2255aa" } }, license: { author: "t", license: "CC0-1.0", originality: "original design" } };
  const plain = S.look(S.normalise(base));
  const explicit = S.look(S.normalise({ ...base, brows: { thickness: 0.5, arch: 0, length: 0.5 }, marks: { freckles: 0 }, facialHair: { style: "none" } }));
  assert.equal(plain, explicit);
  assert.notEqual(plain, S.look(S.normalise({ ...base, marks: { freckles: 0.5 } })));
});

// visual styles
const VIS = require("../src/features/visual.cjs");
test("words in a description pick the visual style", () => {
  assert.equal(VIS.fromWords("an anime style girl"), "anime");
  assert.equal(VIS.fromWords("a pencil sketch"), "sketch");
  assert.equal(VIS.fromWords("drawn in crayon"), "crayon");
  assert.equal(VIS.fromWords("soft pastel colours"), "pastel");
  assert.equal(VIS.fromWords("photo-real"), "realistic");
  assert.equal(VIS.fromWords("black and white noir"), "noir");
  assert.equal(VIS.fromWords("a tall man"), null);
});
test("a style preset sets the finish numbers, and the character's own numbers win", () => {
  const base = { cbe: 1, id: "tess", name: "Tess", materials: { primary: { color: "#2255aa" } }, license: { author: "t", license: "CC0-1.0", originality: "original design" } };
  const s = S.normalise({ ...base, style: { visual: "sketch", ink: 1.1 } }).style;
  assert.equal(s.visual, "sketch");
  assert.equal(s.texture, VIS.VISUALS.sketch.texture);
  assert.equal(s.ink, 1.1);
  assert.throws(() => S.normalise({ ...base, style: { visual: "oil" } }), /style\.visual/);
});
test("each style is its own look; comic keeps the hash it had before styles", () => {
  const base = { cbe: 1, id: "tess", name: "Tess", materials: { primary: { color: "#2255aa" } }, license: { author: "t", license: "CC0-1.0", originality: "original design" } };
  const looks = VIS.NAMES.map((v) => S.look(S.normalise({ ...base, style: { visual: v } })));
  assert.equal(new Set(looks).size, VIS.NAMES.length);
  assert.equal(S.look(S.normalise(base)), S.look(S.normalise({ ...base, style: { visual: "comic" } })));
  assert.equal(S.normalise({ ...base, style: { render: "real" } }).style.visual, "realistic");
});
test("the style flows from the user's words to the character file", () => {
  const p = P.make(full("ani", { role: "civilian", lookNotes: "anime style, long hair" }));
  assert.equal(p.visual, "anime");
  assert.equal(S.normalise(G.generate(p)).style.visual, "anime");
  assert.equal(P.make(full("ani", { role: "civilian", visual: "watercolor" })).visual, "watercolor");
});
