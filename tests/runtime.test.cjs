const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { source } = require("../scripts/cbe.cjs");
const ext = require("../dist/cbe.js");
const { plan, rootAt, PACKS } = ext._internal;
const ace = PACKS.ace, opt = { end: 6, height: 600, origin: [100, 900], tempo: 1, facing: "right" };

test("packs are finished, approved and match their sources", () => {
  assert.deepEqual(Object.keys(PACKS), ["ace", "juno", "maya", "rook"]);
  for (const [id, p] of Object.entries(PACKS)) {
    const { look, src } = source(id);
    assert.equal(p.stage, "full", id);
    assert.equal(p.look, look, `${id} pack is out of date`);
    assert.equal(JSON.parse(fs.readFileSync(path.join(__dirname, "..", "characters", `${id}.approval.json`), "utf8")).look, look, `${id} is not approved`);
    for (const c of src.render.clips) for (const f of p.facings) for (let i = 0; i < p.clips[c].frames; i++)
      assert.ok(p.images[`${c}-${f}-${String(i).padStart(2, "0")}`], `${id} ${c} ${f} ${i}`);
  }
});
test("frames cover the scene without gaps or overlaps", () => {
  const actions = [{ at: 0, do: "run", to: [700, 900] }, { at: 0.6, do: "leap", to: [1100, 900] }, { at: 1.5, do: "land" }, { at: 2.6, do: "punch", hit: true }];
  const { frames } = plan(ace, actions, opt);
  let t = 0;
  for (const f of frames) { assert.ok(Math.abs(f.t0 - t) < 1e-6, `gap at ${t}: ${f.clip}`); assert.ok(f.t1 > f.t0); t = f.t1; }
  assert.ok(Math.abs(t - 6) < 1e-6);
});
test("a leap with no landing in the spec lands by itself", () => {
  const { frames } = plan(ace, [{ at: 0, do: "leap" }, { at: 4, do: "punch" }], opt);
  assert.ok(frames.some((f) => f.clip === "land"));
  frames.reduce((t, f) => { assert.ok(Math.abs(f.t0 - t) < 1e-6); return f.t1; }, 0);
});
test("moves end where the spec says and are sampled continuously", () => {
  const { moves } = plan(ace, [{ at: 0, do: "run", to: [700, 900] }], opt);
  assert.deepEqual(rootAt(moves, opt.origin, 6).slice(0, 2), [700, 900]);
  let x = 100;
  for (let t = 0; t < 6; t += 0.01) { const n = rootAt(moves, opt.origin, t)[0]; assert.ok(Math.abs(n - x) < 40); x = n; }
});
test("a hit sounds on the contact frame", () => {
  const { cues } = plan(ace, [{ at: 1, do: "punch", hit: true }], opt), c = ace.clips.punch;
  assert.ok(Math.abs(cues.find((q) => q.kind === "hit").t - (1 + (c.frames / c.fps) * c.contact)) < 1e-9);
});
test("bad actions are explained", () => {
  assert.throws(() => plan(ace, [{ at: 0, do: "dance" }], opt), /actions\[0\]\.do.*punch/);
  assert.throws(() => plan(ace, [{ at: 1, do: "punch" }, { at: 1, do: "kick" }], opt), /later than/);
  assert.throws(() => plan(ace, [{ at: 0, do: "run", url: "x" }], opt), /url is unknown/);
});
test("runtime source is small and has no clock, chance, network or DOM", () => {
  const code = fs.readFileSync(path.join(__dirname, "..", "src", "runtime.js"), "utf8").replace(/\/\*[\s\S]*?\*\/|\/\/.*$/gm, "");
  assert.ok(Buffer.byteLength(code) < 150 * 1024);
  assert.doesNotMatch(code, /Math\.random|\bDate\b|fetch\(|XMLHttpRequest|document\.|process\.env/);
});
test("stepping keeps the timing and uses fewer pictures", () => {
  const acts = [{ at: 0, do: "guard" }, { at: 1, do: "punch", hit: true }];
  const one = plan(ace, acts, opt), two = plan(ace, acts, { ...opt, step: 2 }), pics = (pl) => new Set(pl.frames.map((f) => f.clip + f.i)).size;
  assert.ok(pics(two) < pics(one), "step 2 uses fewer pictures");
  assert.deepEqual(two.cues, one.cues, "sounds land at the same times");
  for (const pl of [one, two]) pl.frames.reduce((t, f) => { assert.ok(Math.abs(f.t0 - t) < 1e-6); return f.t1; }, 0);
  const lastPunch = (pl) => pl.frames.filter((f) => f.clip === "punch").pop();
  assert.equal(lastPunch(two).i, ace.clips.punch.frames - 1, "a one-shot still ends on its last pose");
  assert.ok(Math.abs(lastPunch(two).t0 - lastPunch(one).t0) < 2 / ace.clips.punch.fps + 1e-6);
});
test("a leap is one arc: no frozen pose in the air and touchdown on the landing's contact frame", () => {
  const land = ace.clips.land, lead = (land.frames / (land.fps * opt.tempo)) * land.contact;
  for (const L of [0.7, 1.4]) {   // short and long flights
    const pl = plan(ace, [{ at: 0, do: "leap", to: [900, 800], arc: 200 }, { at: L, do: "land" }], opt);
    const air = pl.frames.filter((f) => f.clip === "leap");
    assert.ok(Math.abs(air[air.length - 1].t1 - L) < 1e-6, "airborne drawings last until the landing");
    assert.ok(Math.max(...air.map((f) => f.t1 - f.t0)) < 3.01 / 30, `no pose held longer than 3 video frames (flight ${L} s)`);
    const touch = pl.cues.find((q) => q.kind === "land").t;
    assert.ok(Math.abs(touch - (L + lead)) < 1e-9);
    const [x, y, lift] = rootAt(pl.moves, opt.origin, touch);
    assert.deepEqual([Math.round(x), Math.round(y - lift)], [900, 800], "the feet reach the target exactly at touchdown");
    const [, yb, lb] = rootAt(pl.moves, opt.origin, (pl.moves[0].t0 + touch) / 2);
    assert.ok(yb - lb < 800 - 150, "the body rises above both ends of the jump");
  }
  // a drop (no arc) accelerates like a fall
  const pl = plan(ace, [{ at: 0, do: "leap", to: [100, 900], arc: 0 }, { at: 1, do: "land" }], { ...opt, origin: [100, -300] });
  const m = pl.moves[0], yAt = (u) => { const [, y, l] = rootAt(pl.moves, [100, -300], m.t0 + (m.t1 - m.t0) * u); return y - l; };
  assert.ok(yAt(1) - yAt(0.5) > 2 * (yAt(0.5) - yAt(0)), "falls faster near the ground");
});
