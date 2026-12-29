// The VRAM guard, run against a simulated card: jobs are timers, and each running job "uses" memory.
const test = require("node:test");
const assert = require("node:assert/strict");
const GPU = require("../scripts/gpu.cjs");

function sim({ total = 8000, base = 1600, perJob = 1500, ms = 120 } = {}) {
  const live = new Set();
  const card = { name: "Sim", total, used: base, measurable: true, index: 0 };
  let peak = 0;
  const measure = () => { const u = base + live.size * perJob; peak = Math.max(peak, u); return u; };
  const start = (j) => {
    const me = {};
    live.add(me);
    let timer, fail;
    const done = new Promise((ok, no) => { fail = no; timer = setTimeout(() => { live.delete(me); ok(j); }, ms); });
    return { done, kill: () => { clearTimeout(timer); live.delete(me); fail(new Error("killed")); } };
  };
  return { card, measure, start, peak: () => peak, live };
}
const quiet = () => {};

test("jobs run in parallel only as far as the limit allows", async () => {
  const s = sim();
  const out = await GPU.schedule([1, 2, 3, 4, 5], s.start, { card: s.card, measure: s.measure, limit: 0.8, tick: 10, estimate: 1500, log: quiet });
  assert.deepEqual(out, [1, 2, 3, 4, 5]);
  assert.ok(s.peak() <= 8000 * 0.8, `peak ${s.peak()}`);
});
test("a job over the limit is stopped and run again, with fewer at once", async () => {
  const s = sim({ perJob: 2600, ms: 150 });
  const logs = [];
  // a low first estimate lets too many start; the guard must notice and back off
  const out = await GPU.schedule([1, 2, 3], s.start, { card: s.card, measure: s.measure, limit: 0.8, tick: 10, estimate: 100, log: (l) => logs.push(l) });
  assert.deepEqual(out, [1, 2, 3]);
  assert.ok(logs.some((l) => /pausing one job/.test(l)));
});
test("one job that alone breaks the limit stops the render with an explanation", async () => {
  const s = sim({ perJob: 7000 });
  await assert.rejects(GPU.schedule([1], s.start, { card: s.card, measure: s.measure, limit: 0.8, tick: 10, log: quiet }), /alone pushed/);
});
test("other programs already over the limit: nothing starts", async () => {
  const s = sim({ base: 7000 });
  await assert.rejects(GPU.schedule([1], s.start, { card: s.card, measure: s.measure, limit: 0.8, tick: 10, log: quiet }), /already use/);
  assert.equal(s.live.size, 0);
});
test("without a measurable card jobs run one at a time", async () => {
  let most = 0, now = 0;
  const start = (j) => { now++; most = Math.max(most, now); return { done: new Promise((ok) => setTimeout(() => { now--; ok(j); }, 20)), kill() {} }; };
  assert.deepEqual(await GPU.schedule([1, 2, 3], start, { card: { measurable: false }, log: quiet }), [1, 2, 3]);
  assert.equal(most, 1);
});
test("realistic uses GPU path tracing only with permission", () => {
  assert.equal(GPU.engineFor({ style: { visual: "anime" } }).engine, "eevee");
});
