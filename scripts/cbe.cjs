#!/usr/bin/env node
"use strict";
// Character Builder Engine authoring CLI (local, offline, no AI model or API key needed).
//   node scripts/cbe.cjs doctor                      check Blender and MPFB
//   node scripts/cbe.cjs list                        characters, looks and build state
//   node scripts/cbe.cjs styles                      the visual styles (comic, cartoon, anime, pastel, sketch, ...)
//   node scripts/cbe.cjs gpu [--allow | --deny]      the graphics card, its 80% VRAM limit, and permission for GPU path tracing
//   Character pipeline (brief -> background -> profile -> character file):
//   node scripts/cbe.cjs brief <id> [--name N] [--role R] [--age A] [--gender G] [--heritage H] [--occupation O] [--notes "how they look"]
//   node scripts/cbe.cjs fill <id> [--answers file.json | --auto]   fill a background's gaps (agent answers, or the offline filler)
//   node scripts/cbe.cjs profile <id> [--force]          background -> characters/<id>.profile.json (+ a readable card)
//   node scripts/cbe.cjs generate <id> [--force]         profile -> characters/<id>.character.json, then draft it
//   node scripts/cbe.cjs new <id> [--from ace]       start a character from an existing one
//   node scripts/cbe.cjs draft <id>                  model sheet only (about a minute): turnaround and expressions
//   node scripts/cbe.cjs approve <id>                record the user's approval of the drafted look
//   node scripts/cbe.cjs build <id> [--jobs 3]       render every action (refuses looks that are not approved)
//   node scripts/cbe.cjs glb <id>                    rigged, animated, Draco-compressed .glb for other tools
//   node scripts/cbe.cjs bundle                      rebuild dist/cbe.js from src/ and packs/
const fs = require("node:fs"), path = require("node:path"), { spawn } = require("node:child_process");
const S = require("../src/schema.cjs");
const GPU = require("./gpu.cjs");
const ROOT = path.join(__dirname, "..");
const at = (...p) => path.join(ROOT, ...p);
const read = (f, d) => { try { return JSON.parse(fs.readFileSync(f, "utf8").replace(/^\uFEFF/, "")); } catch (e) { if (d !== undefined && e.code === "ENOENT") return d; throw new Error(`${f}: ${e.message}`); } };
const write = (f, o) => { fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, JSON.stringify(o, null, 2) + "\n"); };

function source(id) {
  if (!/^[a-z][a-z0-9-]{1,23}$/.test(id || "")) throw new Error("Give a character id, for example: node scripts/cbe.cjs draft ace");
  const src = S.normalise(read(at("characters", `${id}.character.json`)));
  if (src.id !== id) throw new Error(`characters/${id}.character.json has id "${src.id}"; they must match.`);
  return { src, look: S.look(src) };
}
function blender() {
  const tries = [process.env.CBE_BLENDER, read(at("cbe.config.local.json"), {}).blender].filter(Boolean);
  const pf = process.env.ProgramFiles && path.join(process.env.ProgramFiles, "Blender Foundation");
  if (pf && fs.existsSync(pf)) for (const d of fs.readdirSync(pf).sort().reverse()) tries.push(path.join(pf, d, "blender.exe"));
  tries.push("/Applications/Blender.app/Contents/MacOS/Blender", "/usr/bin/blender", "/snap/bin/blender");
  const hit = tries.find((f) => fs.existsSync(f));
  if (!hit) throw new Error('Blender not found. Install Blender 4.5 LTS and set {"blender": "<path>"} in cbe.config.local.json (see README, Setup).');
  return hit;
}
function run(args, label, hold = () => {}) {
  return new Promise((ok, no) => {
    const p = spawn(blender(), ["-b", "--python-exit-code", "3", ...args], { stdio: ["ignore", "pipe", "pipe"] });
    hold(p);
    let log = "";
    const eat = (d) => { log += d; for (const l of String(d).split(/\r?\n/)) if (l.startsWith("CBE")) console.log(`  [${label}] ${l.slice(4)}`); };
    p.stdout.on("data", eat); p.stderr.on("data", eat);
    p.on("error", no);
    p.on("close", (c) => { fs.mkdirSync(at("build"), { recursive: true }); fs.writeFileSync(at("build", `${label}.log`), log); c ? no(new Error(`Blender failed (${label}); see build/${label}.log\n${log.split(/\r?\n/).filter((l) => /Error|CBE:/.test(l)).slice(-5).join("\n")}`)) : ok(log); });
  });
}
async function render(src, mode, jobs, extra = {}) {
  // Each job is its own Blender process with its own output folder, so jobs never share state.
  // gpu.schedule keeps the graphics card under its VRAM limit, stopping and re-running jobs if it must.
  const eng = GPU.engineFor(src);
  if (eng.note) console.log(`  ${eng.note}`);
  if (eng.engine === "cycles") console.log(`  Realistic style: GPU path tracing on ${GPU.detect().name}.`);
  return GPU.schedule(jobs.map((j, i) => ({ j, i })), ({ j, i }) => {
    const label = `${src.id}-${mode}-${i}`, out = at("build", label), file = at("build", `${label}.json`);
    fs.rmSync(out, { recursive: true, force: true });
    // Blender gets the expanded recipe: resolved MPFB targets, garment materials, shoes.
    write(file, { source: S.features.expand(src), out, mode, size: src.render.size, samples: 32, quality: 82, facings: src.render.facings, moods: S.MOODS, clips: [], ...eng, ...extra, ...j });
    let proc = null;
    const done = run(["-P", at("blender", "cbe_build.py"), "--", file], label, (p) => { proc = p; }).then(() => out);
    return { done, kill: () => { if (proc) proc.kill(); } };
  });
}
function savePack(src, look, stage, outs) {
  const dir = at("packs", src.id), meta = { clips: {} };
  if (stage === "draft") fs.rmSync(dir, { recursive: true, force: true });
  fs.mkdirSync(dir, { recursive: true });
  for (const o of outs) {
    const m = read(path.join(o, "meta.json"));
    Object.assign(meta, m, { clips: { ...meta.clips, ...m.clips } });
    for (const f of fs.readdirSync(o)) if (f.endsWith(".webp")) fs.copyFileSync(path.join(o, f), path.join(dir, f));
  }
  write(path.join(dir, "pack.json"), { cbe: 1, id: src.id, name: src.name, look, stage, facings: src.render.facings, span: meta.span, foot: meta.foot,
    clips: Object.fromEntries(S.CLIPS.filter((c) => meta.clips[c]).map((c) => [c, meta.clips[c]])), persona: src.persona, license: src.license });
}
function bundle() {
  const packs = {}, sizes = [];
  for (const id of fs.existsSync(at("packs")) ? fs.readdirSync(at("packs")).sort() : []) {
    const dir = at("packs", id);
    if (!fs.existsSync(path.join(dir, "pack.json"))) continue;
    const p = read(path.join(dir, "pack.json")), images = {};
    let n = 0;
    for (const f of fs.readdirSync(dir).filter((x) => x.endsWith(".webp")).sort()) { const b = fs.readFileSync(path.join(dir, f)); n += b.length; images[f.slice(0, -5)] = `data:image/webp;base64,${b.toString("base64")}`; }
    packs[id] = { ...p, images };
    sizes.push(`${id} ${Object.keys(images).length} images, ${(n / 1048576).toFixed(1)} MB`);
  }
  const code = fs.readFileSync(at("src", "runtime.js"), "utf8");
  if (Buffer.byteLength(code) > 150 * 1024) throw new Error("src/runtime.js is over the 150 KB runtime budget.");
  fs.mkdirSync(at("dist"), { recursive: true });
  fs.writeFileSync(at("dist", "cbe.js"), `/* Generated by scripts/cbe.cjs bundle from src/runtime.js and packs/. Do not edit. MIT; character art licences are in each pack. */\n(function () {\nconst CBE_PACKS = ${JSON.stringify(packs)};\n${code}\n})();\n`);
  console.log(`dist/cbe.js: ${sizes.join("; ") || "no packs"}`);
}
const approvalFile = (id) => at("characters", `${id}.approval.json`);

async function main([cmd, id, ...rest] = process.argv.slice(2)) {
  const opt = (n, d) => { const i = rest.indexOf(`--${n}`); return i >= 0 ? rest[i + 1] : d; };
  if (cmd === "doctor") {
    console.log(`Blender: ${blender()}`);
    const log = await run(["--python-expr", "import bpy,sys;sys.path.insert(0,r'" + at("blender").replace(/'/g, "") + "');import body;body.mpfb('humanservice');print('CBE Blender '+bpy.app.version_string+' and MPFB are ready')"], "doctor");
    if (!/are ready/.test(log)) throw new Error("MPFB check failed; see build/doctor.log");
  } else if (cmd === "list") {
    for (const f of fs.readdirSync(at("characters")).filter((x) => x.endsWith(".character.json"))) {
      const c = f.replace(".character.json", ""), { src, look } = source(c), p = read(at("packs", c, "pack.json"), null), ok = read(approvalFile(c), {}).look === look;
      console.log(`${c}  "${src.name}"  look ${look}  ${ok ? "approved" : "not approved"}  ${!p ? "no pack" : p.look !== look ? `pack is out of date (${p.look})` : p.stage}`);
    }
  } else if (cmd === "new") {
    if (!/^[a-z][a-z0-9-]{1,23}$/.test(id || "")) throw new Error("Usage: node scripts/cbe.cjs new <id> [--from ace]");
    const f = at("characters", `${id}.character.json`);
    if (fs.existsSync(f)) throw new Error(`${f} already exists.`);
    const { src } = source(opt("from", "ace"));
    write(f, { ...src, id, name: id[0].toUpperCase() + id.slice(1) });
    console.log(`Created characters/${id}.character.json. Edit it, then run: node scripts/cbe.cjs draft ${id}`);
  } else if (cmd === "gpu") {
    rest.unshift(id);       // gpu takes no id: its first word is a flag
    if (rest.includes("--allow") || rest.includes("--deny")) {
      const lim = opt("limit") ? Number(opt("limit")) : undefined;
      if (lim !== undefined && !(lim > 0.1 && lim <= 0.95)) throw new Error("--limit is a fraction of the card's memory, from 0.1 to 0.95 (default 0.8).");
      GPU.decide(rest.includes("--allow"), lim);
      console.log(rest.includes("--allow") ? "Recorded: GPU path tracing allowed." : "Recorded: GPU path tracing not allowed.");
    }
    console.log(GPU.report());
  } else if (cmd === "styles") {
    const V = S.features.visual;
    for (const n of V.NAMES) console.log(`  ${n.padEnd(11)} ${V.VISUALS[n].about}`);
    console.log('Set one with "style": { "visual": "<name>" } in a character file, --style <name> on brief, or words like "anime style" in --notes.');
  } else if (["brief", "fill", "profile", "generate", "card"].includes(cmd)) {
    return require("./pipeline.cjs").run(cmd, id, opt, { at, read, write, has: (n) => rest.includes(`--${n}`) });
  } else if (cmd === "draft") {
    const { src, look } = source(id);
    savePack(src, look, "draft", await render(src, "draft", [{}]));
    bundle();
    console.log(`Draft of ${id} is ready (look "${look}"). Show build/${id}-draft-0/sheet.png to the user and ask for approval.\nIf they approve: node scripts/cbe.cjs approve ${id}   then   node scripts/cbe.cjs build ${id}`);
  } else if (cmd === "approve") {
    const { look } = source(id), p = read(at("packs", id, "pack.json"), null);
    if (!p || p.look !== look) throw new Error(`The current look of ${id} was never drafted. Run: node scripts/cbe.cjs draft ${id}   and show the sheet first.`);
    write(approvalFile(id), { look, approvedAt: new Date().toISOString() });
    console.log(`Approved ${id} (look "${look}").`);
  } else if (cmd === "build") {
    const { src, look } = source(id), n = Math.max(1, Math.min(4, Number(opt("jobs", 3)) || 3));
    if (read(approvalFile(id), {}).look !== look) throw new Error(`${id} (look "${look}") is not approved. Run draft, show the sheet to the user, and run approve only after they say yes.`);
    // Balance clips across processes by simulated time, longest first.
    const cost = { idle: 9, fly: 6, run: 6, hover: 8, guard: 6 }, groups = Array.from({ length: Math.min(n, src.render.clips.length) }, () => ({ clips: [], w: 0 }));
    for (const c of [...src.render.clips].sort((a, b) => (cost[b] || 4) - (cost[a] || 4))) { const g = groups.reduce((a, b) => (b.w < a.w ? b : a)); g.clips.push(c); g.w += cost[c] || 4; }
    const outs = await render(src, "pack", groups.map((g, i) => ({ clips: g.clips, views: i === 0 })));
    fs.rmSync(at("packs", id), { recursive: true, force: true });
    savePack(src, look, "full", outs);
    bundle();
    console.log(`Built ${id}. Use it in a spec with "character": "${id}", "look": "${look}".`);
  } else if (cmd === "glb") {
    const { src } = source(id), [o] = await render(src, "glb", [{ clips: src.render.clips }]);
    fs.mkdirSync(at("exports"), { recursive: true });
    fs.copyFileSync(path.join(o, `${id}.glb`), at("exports", `${id}.glb`));
    console.log(`exports/${id}.glb  ${(fs.statSync(at("exports", `${id}.glb`)).size / 1048576).toFixed(1)} MB`);
  } else if (cmd === "bundle") bundle();
  else console.log(fs.readFileSync(__filename, "utf8").split("\n").filter((l) => l.startsWith("//")).map((l) => l.slice(3)).join("\n"));
}
module.exports = { bundle, source, main, render };  // render is exported for tests and tools
if (require.main === module) main().catch((e) => { console.error(e.message); process.exitCode = 1; });
