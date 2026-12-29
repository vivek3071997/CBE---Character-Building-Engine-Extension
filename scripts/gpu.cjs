"use strict";
/* GPU use for CBE renders: detection, the user's permission, and a VRAM guard.
   - Every Blender job uses the graphics card to draw (EEVEE). The guard below keeps all of CBE's jobs together
     under the limit (80% of the card's memory by default, counting what other programs already use).
   - GPU path tracing (Cycles on CUDA/OptiX, used by the realistic style) needs the user's explicit permission,
     recorded with `node scripts/cbe.cjs gpu --allow`. Without it, realistic renders with EEVEE.
   Settings live in cbe.config.local.json (machine-local, never committed): { "gpu": { "allowed", "limit", ... } }. */
const fs = require("node:fs"), path = require("node:path"), { execFileSync } = require("node:child_process");

const CONFIG = path.join(__dirname, "..", "cbe.config.local.json");
const DEFAULT_LIMIT = 0.8;
const readConfig = () => { try { return JSON.parse(fs.readFileSync(CONFIG, "utf8").replace(/^\uFEFF/, "")); } catch { return {}; } };

/** The card and its memory in MiB, or null when no measurable GPU is found. */
function detect() {
  try {
    const out = execFileSync("nvidia-smi", ["--query-gpu=index,name,memory.total,memory.used", "--format=csv,noheader,nounits"], { encoding: "utf8", timeout: 8000, windowsHide: true });
    const cards = out.trim().split(/\r?\n/).filter(Boolean).map((l) => { const [index, name, total, used] = l.split(",").map((x) => x.trim()); return { index: +index, name, total: +total, used: +used, vendor: "NVIDIA", measurable: true }; });
    if (cards.length) return cards.sort((a, b) => b.total - a.total)[0];
  } catch { /* no NVIDIA driver tools */ }
  if (process.platform === "win32") {
    try {
      const out = execFileSync("powershell", ["-NoProfile", "-Command", "(Get-CimInstance Win32_VideoController | Select-Object -First 1 -ExpandProperty Name)"], { encoding: "utf8", timeout: 8000, windowsHide: true }).trim();
      if (out) return { index: 0, name: out, total: null, used: null, vendor: /amd|radeon/i.test(out) ? "AMD" : /intel/i.test(out) ? "Intel" : "other", measurable: false };
    } catch { /* ignore */ }
  }
  return null;
}

/** Memory in use right now (MiB), or null when it cannot be measured. */
function usedNow(card) {
  if (!card || !card.measurable) return null;
  try {
    const out = execFileSync("nvidia-smi", [`--id=${card.index}`, "--query-gpu=memory.used", "--format=csv,noheader,nounits"], { encoding: "utf8", timeout: 5000, windowsHide: true });
    return +out.trim();
  } catch { return null; }
}

function settings() {
  const g = readConfig().gpu || {};
  return { allowed: g.allowed === true, decided: typeof g.allowed === "boolean", limit: typeof g.limit === "number" && g.limit > 0.1 && g.limit <= 0.95 ? g.limit : DEFAULT_LIMIT, device: g.device || null, decidedAt: g.decidedAt || null };
}

/** Record the user's decision. Only ever called after the user said yes or no. */
function decide(allowed, limit) {
  const cfg = readConfig(), card = detect();
  cfg.gpu = { allowed, limit: limit || (cfg.gpu && cfg.gpu.limit) || DEFAULT_LIMIT, device: card ? card.name : null, decidedAt: new Date().toISOString() };
  fs.writeFileSync(CONFIG, JSON.stringify(cfg, null, 2) + "\n");
  return cfg.gpu;
}

function report() {
  const card = detect(), s = settings(), lines = [];
  if (!card) lines.push("GPU: none found. Renders use the CPU-driven defaults; realistic uses EEVEE.");
  else {
    lines.push(`GPU: ${card.name}${card.total ? `, ${(card.total / 1024).toFixed(1)} GB` : ""}${card.used != null ? `, ${(card.used / 1024).toFixed(1)} GB in use now` : ""}.`);
    lines.push(card.measurable ? `VRAM limit: ${Math.round(s.limit * 100)}% = ${(card.total * s.limit / 1024).toFixed(1)} GB for everything on the card; CBE starts and stops its Blender jobs to stay under it.`
      : "VRAM can't be measured on this card (no nvidia-smi), so CBE runs one Blender job at a time.");
  }
  lines.push(s.decided ? `GPU path tracing: ${s.allowed ? "allowed" : "not allowed"} (decided ${s.decidedAt ? s.decidedAt.slice(0, 10) : "earlier"}).`
    : "GPU path tracing: not decided. Ask the user, then run  node scripts/cbe.cjs gpu --allow  (or --deny).");
  return lines.join("\n");
}

/** Engine for a job: Cycles on the GPU only for the realistic style, with permission, on a card Blender can compute on. */
function engineFor(src) {
  const realistic = src.style.visual === "realistic";
  if (!realistic) return { engine: "eevee" };
  const s = settings(), card = detect();
  if (s.allowed && card && ["NVIDIA", "AMD", "Intel"].includes(card.vendor)) return { engine: "cycles", device: "GPU", samples: 96 };
  return { engine: "eevee", note: s.decided ? "GPU path tracing is not allowed, so realistic renders with EEVEE." : "GPU path tracing is not decided yet (node scripts/cbe.cjs gpu), so realistic renders with EEVEE for now." };
}

/**
 * Run jobs in parallel while keeping the card's total memory under the limit.
 * start(job) must return { done: Promise, kill: () => void }. A job stopped by the guard is run again later.
 */
async function schedule(jobs, start, { log = console.log, estimate = 1400, card = detect(), measure = usedNow, limit = settings().limit, tick = 1000 } = {}) {
  const s = { limit };
  if (!card || !card.measurable) {           // cannot measure: one job at a time is always safe
    const out = [];
    for (const j of jobs) out.push(await start(j).done);
    return out;
  }
  const cap = card.total * s.limit, queue = jobs.map((j, i) => ({ j, i, tries: 0 })), running = new Map(), results = new Array(jobs.length);
  let est = estimate, maxPar = jobs.length, peak = 0, failed = null;
  const base = measure(card) ?? card.used;
  if (base > cap) throw new Error(`Other programs already use ${(base / 1024).toFixed(1)} GB of ${(card.total / 1024).toFixed(1)} GB on ${card.name}, above the ${Math.round(s.limit * 100)}% limit. Close some, or raise "gpu.limit" in cbe.config.local.json.`);
  return new Promise((resolve, reject) => {
    const admit = () => {
      if (failed) return;
      while (queue.length && running.size < maxPar) {
        // a job that just started has not claimed its memory yet: reserve the estimate for every running job
        const used = Math.max(measure(card) ?? base, base + est * running.size);
        if (running.size && used + est > cap) break;
        const q = queue.shift(), h = start(q.j);
        running.set(q.i, { ...q, h, at: Date.now(), killed: false });
        h.done.then((r) => { running.delete(q.i); results[q.i] = r; next(); },
          (e) => { const r = running.get(q.i); running.delete(q.i); if (r && r.killed) { queue.unshift({ j: q.j, i: q.i, tries: q.tries + 1 }); next(); } else { failed = e; clearInterval(watch); reject(e); } });
      }
    };
    const next = () => { if (failed) return; if (!queue.length && !running.size) { clearInterval(watch); if (peak) log(`  [gpu] peak ${(peak / 1024).toFixed(1)} of ${(cap / 1024).toFixed(1)} GB allowed`); resolve(results); } else admit(); };
    const watch = setInterval(() => {
      const used = measure(card); if (used == null) return;
      peak = Math.max(peak, used);
      if (running.size) est = Math.max(est, Math.min(card.total, (used - base) / running.size));
      if (used > cap) {
        if (running.size > 1) {               // stop the newest job, run fewer at once, and run it again later
          const newest = [...running.values()].sort((a, b) => b.at - a.at)[0];
          newest.killed = true; maxPar = Math.max(1, running.size - 1);
          log(`  [gpu] ${(used / 1024).toFixed(1)} GB in use is over the ${Math.round(s.limit * 100)}% limit: pausing one job and running ${maxPar} at a time`);
          newest.h.kill();
        } else if (running.size === 1) {
          const only = [...running.values()][0];
          only.killed = false; failed = new Error(`One render alone pushed ${card.name} to ${(used / 1024).toFixed(1)} GB, over the ${Math.round(s.limit * 100)}% limit (${(cap / 1024).toFixed(1)} GB). Close other programs that use the GPU, lower render.size, or raise "gpu.limit".`);
          only.h.kill(); clearInterval(watch); reject(failed);
        }
      }
    }, tick);
    admit();
  });
}

module.exports = { detect, usedNow, settings, decide, report, engineFor, schedule, DEFAULT_LIMIT };
