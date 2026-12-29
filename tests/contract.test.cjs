// Compiles the examples with a real Motion Forge checkout: WMGE_ROOT, or a sibling folder that contains one.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const root = path.join(__dirname, "..");
const found = [process.env.WMGE_ROOT, ...fs.readdirSync(path.join(root, "..")).map((d) => path.join(root, "..", d))]
  .find((d) => d && fs.existsSync(path.join(d, "src", "composer.js")) && fs.existsSync(path.join(d, "src", "extensions.js")));
const skip = found ? false : "no Motion Forge checkout found; set WMGE_ROOT";
const load = () => {
  const Ext = require(path.join(found, "src", "extensions.js")), C = require(path.join(found, "src", "composer.js"));
  if (!Ext.component("cbe.character")) Ext.register(require("../dist/cbe.js"));
  return C;
};
const specs = fs.readdirSync(path.join(root, "examples")).filter((f) => f.endsWith(".spec.json"));
const read = (f) => JSON.parse(fs.readFileSync(path.join(root, "examples", f), "utf8"));

for (const f of specs) test(`${f} compiles deterministically and inside the engine budgets`, { skip }, () => {
  const C = load(), a = C.compose(read(f)), b = C.compose(read(f));
  assert.ok(JSON.stringify(a.project) === JSON.stringify(b.project), "two runs differ");
  assert.ok(Object.keys(a.project.assets || {}).length <= 96);
  for (const s of a.project.scenes) assert.ok(s.layers.length <= 400, `${s.id}: ${s.layers.length} layers`);
});
test("model keys ignore timing and follow the look", { skip }, () => {
  const C = load(), key = (edit) => { const s = read("rooftop.spec.json"); edit(s.scenes[0].components[0]); return C.compose(s).report.models.find((m) => m.id === "hero").key; };
  const a = key(() => {});
  assert.equal(key((c) => { c.x = 200; c.actions[0].dur = 2; }), a);
  assert.throws(() => key((c) => { c.look = "00000000"; }), /look.*must be/);
});
