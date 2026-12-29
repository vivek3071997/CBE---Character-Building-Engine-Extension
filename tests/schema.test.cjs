const test = require("node:test");
const assert = require("node:assert/strict");
const S = require("../src/schema.cjs");
const { source } = require("../scripts/cbe.cjs");
const base = () => ({ cbe: 1, id: "tess", name: "Tess", materials: { primary: { color: "#2255aa" } }, license: { author: "t", license: "CC0-1.0", originality: "original design" } });

test("a minimal source gets complete defaults", () => {
  const s = S.normalise(base());
  assert.equal(s.style.render, "comic");
  assert.equal(s.weave, "rubber");
  assert.deepEqual(s.render.clips, S.CLIPS);
});
test("normalising twice changes nothing", () => {
  const once = S.normalise(base());
  assert.equal(S.stable(S.normalise(once)), S.stable(once));
});
test("errors name the field and are reported together", () => {
  const bad = { ...base(), mask: "bucket", skin: "red", style: { ink: 99 } };
  assert.throws(() => S.normalise(bad), (e) => /mask/.test(e.message) && /skin/.test(e.message) && /style\.ink/.test(e.message));
});
test("unknown fields, missing licence and child bodies are refused", () => {
  assert.throws(() => S.normalise({ ...base(), script: "x" }), /script/);
  assert.throws(() => S.normalise({ ...base(), license: {} }), /license/);
  assert.throws(() => S.normalise({ ...base(), body: { age: 0.1 } }), /age/);
});
test("look follows design, not timing, sounds, size or name", () => {
  const a = S.look(S.normalise(base()));
  assert.equal(S.look(S.normalise({ ...base(), name: "Other", persona: { tempo: 1.4 }, render: { size: 600 } })), a);
  assert.notEqual(S.look(S.normalise({ ...base(), skin: "#112233" })), a);
  assert.notEqual(S.look(S.normalise({ ...base(), style: { gloss: 0.5 } })), a);
});
test("shipped characters are valid, original and licensed", () => {
  for (const id of ["ace", "juno", "maya", "rook"]) {
    { const s = source(id); assert.equal(S.look(S.normalise(s.src)), s.look, "a copied file keeps its look"); }
    const { src } = source(id);
    assert.equal(src.id, id);
    assert.match(src.license.originality, /original/i);
  }
});
test("frame rates add in-between frames without changing the look", () => {
  const s = S.normalise(base());
  assert.deepEqual([s.render.fps, s.render.loopFps], [null, null], "classic rates by default");
  const smooth = S.normalise({ ...base(), render: { fps: 30, loopFps: 15 } });
  assert.deepEqual([smooth.render.fps, smooth.render.loopFps], [30, 15]);
  assert.equal(S.look(smooth), S.look(s), "smoothness is timing, not design");
  assert.throws(() => S.normalise({ ...base(), render: { fps: 24 } }), /render\.fps: use one of 10, 15, 30/);
  assert.throws(() => S.normalise({ ...base(), render: { loopFps: 60 } }), /render\.loopFps/);
});
