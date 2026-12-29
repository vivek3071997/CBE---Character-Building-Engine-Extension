/* Character Builder Engine runtime - MIT. Turns prepared character packs into ordinary Motion Forge layers.
   No DOM, network, Date or Math.random: the same spec always compiles to the same project. */
(function (root, factory) {
  const ext = factory(typeof CBE_PACKS === "undefined" ? {} : CBE_PACKS);
  if (typeof module === "object" && module.exports) module.exports = ext;
  else if (root.MotionForgeExtensions) root.MotionForgeExtensions.register(ext);
})(typeof globalThis !== "undefined" ? globalThis : this, function (PACKS) {
  "use strict";
  const VERSION = "0.4.0";
  const LOOPS = ["idle", "guard", "run", "hover", "fly"], SHOTS = ["punch", "kick", "block", "hit", "leap", "land"], ACTIONS = [...LOOPS, ...SHOTS];
  const VIEWS = ["front", "three-quarter", "side", "back"], MOODS = ["neutral", "grit", "shout", "smirk"];
  const MAX_ASSETS = 96; // the engine allows 100 per project; leave room for a logo or two
  const r3 = (v) => Math.round(v * 1000) / 1000;
  const fail = (m) => { throw new Error(m); };
  const num = (v, lo, hi, name) => (Number.isFinite(v) && v >= lo && v <= hi ? v : fail(`${name} must be a number from ${lo} to ${hi}.`));
  const pt = (v, name) => (Array.isArray(v) && v.length === 2 && v.every(Number.isFinite) ? v : fail(`${name} must be [x, y].`));
  const oneOf = (v, list, name) => (list.includes(v) ? v : fail(`${name} "${v}" is not available. Use ${list.join(", ")}.`));

  function pack(name, look, param = "look") {
    const p = Object.prototype.hasOwnProperty.call(PACKS, name) ? PACKS[name] : null;
    if (!p) fail(`unknown character "${name}". Installed: ${Object.keys(PACKS).join(", ") || "none"}.`);
    // The look hash ties the user's approval to the exact model they saw.
    if (look !== p.look) fail(`"${param}" must be "${p.look}" for character "${name}" (the spec has "${look}"). A new look needs a new model sheet and the user's approval.`);
    return p;
  }
  function image(ctx, p, key) {
    const src = p.images[key];
    if (!src) fail(`character "${p.id}" has no "${key}" image${p.stage === "draft" ? ": it is a draft. After approval run: node scripts/cbe.cjs build " + p.id : `; rebuild it with that facing or clip`}.`);
    const id = `cbe_${p.id}_${key}`.replace(/[^\w-]/g, "_").slice(0, 64), assets = ctx.g.assets || {};
    if (!assets[id] && Object.keys(assets).length >= MAX_ASSETS)
      fail(`this project needs more than ${MAX_ASSETS} character frames. Use fewer different actions per clip, or split it into two clips (each shot its own render).`);
    return ctx.asset(id, { src, name: `${p.name} ${key}`, credit: `${p.license.author} (${p.license.license})` });
  }
  /* Frame stepping. step 1 shows every rendered frame (smoothest); 2 or 3 show every 2nd/3rd frame for 2/3 times as
     long (same timing, fewer pictures). "auto" picks the smoothest step whose new pictures still fit MAX_ASSETS. */
  function stepped(ctx, step, plans) {
    if (step !== "auto") { oneOf(step, [1, 2, 3], "step"); return plans(step); }
    const have = ctx.g.assets || {}, used = Object.keys(have).length;
    for (const st of [1, 2, 3]) {
      const ps = plans(st), fresh = new Set();
      for (const { p, plan: pl } of ps) for (const f of pl.frames) { const id = `cbe_${p.id}_${f.clip}-${pl.facing}-${String(f.i).padStart(2, "0")}`.replace(/[^\w-]/g, "_").slice(0, 64); if (!have[id]) fresh.add(id); }
      if (used + fresh.size <= MAX_ASSETS || st === 3) return ps;
    }
  }
  // Square frame placement: the feet sit at (0,0) and the body is `height` px tall.
  const box = (p, height) => { const s = p.span * height; return { s, x: -s / 2, y: -s * (1 - p.foot) }; };

  /* Turn an action list into frame intervals, root motion and sound cues. Pure, so it can be tested alone. */
  function plan(p, actions, opts) {
    const { end, height, start = 0, origin = [0, 0], tempo = 1, facing, step = 1 } = opts;
    const speed = { run: 2.5, fly: 4.2, hover: 1.0, idle: 0.8, guard: 0.7 };
    let list = actions.map((a, i) => {
      if (!a || typeof a !== "object") fail(`actions[${i}] must be an object like {"at": 1, "do": "punch"}.`);
      for (const k of Object.keys(a)) if (!["at", "do", "to", "dur", "arc", "hit"].includes(k)) fail(`actions[${i}].${k} is unknown. Use at, do, to, dur, arc, hit.`);
      oneOf(a.do, ACTIONS, `actions[${i}].do`);
      return { arc: null, hit: false, ...a, at: num(a.at, 0, 600, `actions[${i}].at`) };
    });
    list.forEach((a, i) => { if (i && a.at <= list[i - 1].at) fail(`actions[${i}].at must be later than the action before it.`); });
    if (!list.length || list[0].at > start) list.unshift({ at: start, do: "idle", arc: null, hit: false });
    const clip = (n) => p.clips[n] || fail(`character "${p.id}" was built without "${n}"${p.stage === "draft" ? " (it is a draft; run cbe.cjs build after approval)" : ""}.`);
    const len = (n) => clip(n).frames / (clip(n).fps * tempo);
    const frames = [], moves = [], cues = [];
    let pos = origin.slice(), rest = "idle";
    for (let i = 0; i < list.length; i++) {
      const a = list[i], c = clip(a.do), stop = Math.min(end, i + 1 < list.length ? list[i + 1].at : end), fd = 1 / (c.fps * tempo);
      if (a.at >= end) break;
      const to = a.to ? pt(a.to, `actions[${i}].to`) : null;
      let dur = a.dur;
      if (dur !== undefined) num(dur, 0.05, 120, `actions[${i}].dur`);
      if (to && a.do !== "leap") {
        const d = Math.hypot(to[0] - pos[0], to[1] - pos[1]);
        if (dur === undefined) dur = LOOPS.includes(a.do) ? Math.max(0.2, d / (speed[a.do] * height * tempo)) : len(a.do) * (a.do === "leap" ? 1 : 0.6);
        const t0 = a.do === "leap" ? a.at + len("leap") * 0.32 : a.at, t1 = Math.min(a.at + dur, stop);
        if (t1 <= t0) fail(`actions[${i}] has no time to reach its "to" before the next action; move that action later.`);
        moves.push({ t0, t1, from: pos, to, arc: a.do === "leap" ? a.arc ?? height * 0.35 : a.arc || 0, loop: LOOPS.includes(a.do) });
        pos = to;
      }
      // step > 1 shows every step-th rendered frame for step times as long: same timing, fewer pictures.
      const show = (name, t0, t1, loop, hold) => {
        const k = clip(name), st = Math.min(step, Math.max(1, k.frames - 1)), f = st / (k.fps * tempo);
        for (let n = 0; ; n++) {
          const s = t0 + n * f, idx = n * st;
          if (s >= t1 - 1e-6) break;
          if (!loop && idx >= k.frames - 1) { const e = hold ? t1 : Math.min(t1, s + f); frames.push({ clip: name, i: k.frames - 1, t0: s, t1: e }); return e; }
          frames.push({ clip: name, i: idx % k.frames, t0: s, t1: Math.min(t1, s + f) });
        }
        return t1;
      };
      if (a.do === "leap") {
        /* A jump is one continuous arc: crouch and push off at the clip's own speed, then the airborne drawings are
           spread over the whole flight so the pose never freezes, and the landing's contact frame falls exactly
           on touchdown. With a "land" action next, its time decides the flight; otherwise dur (default: the
           clip's length) does, and a landing is added. */
        const lc = clip("land"), lead = len("land") * (lc.contact ?? 0.2), take = a.at + len("leap") * 0.32;
        const next = list[i + 1] && list[i + 1].do === "land" ? list[i + 1] : null;
        let air = next ? next.at : Math.max(take + 0.05, a.at + (dur ?? len("leap")) - lead);
        if (air <= take + 1e-3) fail(`actions[${i}]: the landing comes before the take-off (${r3(take)} s); move the "land" later.`);
        air = Math.min(air, end);
        if (to) { moves.push({ t0: take, t1: air + lead, from: pos, to, arc: a.arc ?? height * 0.35, ballistic: true }); pos = to; }
        // drawings: real speed up to take-off, then stretched (never squeezed) to fill the flight
        const st = Math.min(step, Math.max(1, c.frames - 1)), k = Math.round((c.frames - 1) * 0.32), idx = [];
        for (let n = 0; n < c.frames - 1; n += st) idx.push(n);
        idx.push(c.frames - 1);
        const pre = idx.filter((n) => n < k), post = idx.filter((n) => n >= k), fd = 1 / (c.fps * tempo);
        let t = a.at;
        for (const n of pre) { const e = Math.min(air, t + st * fd); if (t < air - 1e-6) frames.push({ clip: "leap", i: n, t0: t, t1: e }); t = e; }
        const span = Math.max(air - t, 0), each = Math.max(span / post.length, st * fd);
        post.forEach((n, j) => { const t0 = t + j * each, t1 = j === post.length - 1 ? air : Math.min(air, t0 + each); if (t0 < air - 1e-6) frames.push({ clip: "leap", i: n, t0, t1 }); });
        cues.push({ t: take, kind: "swing" });
        if (!next && air < stop - 1e-6) list.splice(i + 1, 0, { at: air, do: "land", arc: null, hit: false });
        continue;
      }
      if (LOOPS.includes(a.do)) {
        rest = a.do === "run" || a.do === "fly" ? "idle" : a.do;
        // a move that arrives early settles into the resting loop
        const arrive = to && ["run", "fly"].includes(a.do) ? Math.min(stop, a.at + dur) : stop;
        show(a.do, a.at, arrive, true);
        if (arrive < stop - 1e-6) show(rest, arrive, stop, true);
        if (a.do === "run") for (let s = 0; a.at + s < arrive; s += (c.frames * fd) / 2) cues.push({ t: a.at + s + 0.02, kind: "step" });
        if (a.do === "fly") cues.push({ t: a.at, kind: "swing" });
      } else {
        if (["punch", "kick", "block", "hit"].includes(a.do)) rest = "guard";
        if (a.do === "land") rest = "idle";
        const done = show(a.do, a.at, stop, false, false);
        if (a.do === "punch" || a.do === "kick") { cues.push({ t: a.at + len(a.do) * c.contact * 0.6, kind: "swing" }); if (a.hit) cues.push({ t: a.at + len(a.do) * c.contact, kind: "hit" }); }
        if (a.do === "land") cues.push({ t: a.at + len("land") * c.contact, kind: "land" });
        if (done < stop - 1e-6) show(rest, done, stop, true);
      }
    }
    return { frames, moves, cues: cues.filter((q) => q.t < end), facing };
  }

  function rootAt(moves, origin, t) {
    let q = origin, lift = 0;
    for (const m of moves) {
      if (t < m.t0) break;
      const u = Math.min(1, (t - m.t0) / (m.t1 - m.t0));
      if (m.ballistic) {
        // a thrown body: steady across, a parabola up and down (gravity) with its top `arc` px above the higher end
        const y0 = m.from[1], y1 = m.to[1], top = Math.min(y0, y1) - Math.max(0, m.arc), r0 = Math.sqrt(y0 - top), r1 = Math.sqrt(y1 - top);
        const yl = y0 + (y1 - y0) * u, yb = r0 + r1 > 0 ? top + (r0 + r1) ** 2 * (u - r0 / (r0 + r1)) ** 2 : yl;
        q = [m.from[0] + (m.to[0] - m.from[0]) * u, yl];
        lift = yl - yb;
        continue;
      }
      const e = m.loop ? u : u * u * (3 - 2 * u);
      q = [m.from[0] + (m.to[0] - m.from[0]) * e, m.from[1] + (m.to[1] - m.from[1]) * e];
      lift = m.arc * 4 * u * (1 - u);
    }
    return [q[0], q[1], lift];
  }

  // Draws a planned performance. Each distinct frame is one image layer switched on and off with step keys.
  function perform(ctx, p, o) {
    const { id, parent, plan: pl, origin, height, start, end, shadow } = o, b = box(p, height), dur = ctx.dur;
    const moving = pl.moves.length > 0, at = (t) => rootAt(pl.moves, origin, t);
    if (shadow) {
      const air = (t) => { const f = pl.frames.find((x) => t >= x.t0 && t < x.t1); return f && ["fly", "hover"].includes(f.clip) ? 0.45 : 1; };
      const w = height * 0.46, h = height * 0.055;
      ctx.add({ id: `${id}-shadow`, type: "circle", parentId: parent, name: `${p.name} shadow`, x: origin[0] - w / 2, y: origin[1] - h / 2, width: w, height: h, fill: "#000000", opacity: 0.32, start, end,
        tracks: moving ? [ctx.sampled("x", (t) => at(t)[0] - w / 2, 0, dur, 90), ctx.sampled("y", (t) => at(t)[1] - h / 2, 0, dur, 90),
          ctx.sampled("opacity", (t) => 0.32 * air(t) / (1 + at(t)[2] / (height * 0.4)), 0, dur, 90)] : [] });
    }
    ctx.add({ id, type: "group", parentId: parent, name: p.name, x: origin[0], y: origin[1], width: 1, height: 1, start, end,
      tracks: moving ? [ctx.sampled("x", (t) => at(t)[0], 0, dur, 100), ctx.sampled("y", (t) => at(t)[1] - at(t)[2], 0, dur, 100)] : [] });
    const by = new Map();
    for (const f of pl.frames) { const k = `${f.clip}-${pl.facing}-${String(f.i).padStart(2, "0")}`; (by.get(k) || by.set(k, []).get(k)).push(f); }
    for (const [k, shows] of by) {
      for (let part = 0; part * 45 < shows.length; part++) { // 100 keys per track allow 45 appearances per layer
        const some = shows.slice(part * 45, part * 45 + 45), keys = [];
        if (some[0].t0 > 0) keys.push([0, 0]);
        for (const s of some) {
          const last = keys[keys.length - 1];
          if (last && Math.abs(last[0] - s.t0) < 1e-4) last[1] = 1; else keys.push([s.t0, 1, "step"]);
          keys.push([s.t1, 0, "step"]);
        }
        // a frame that is still showing when the scene ends must not switch off on its last instant
        if (some[some.length - 1].t1 >= dur - 1e-6) keys.pop();
        ctx.add({ id: `${id}-${k}${part ? `-${part}` : ""}`, type: "image", parentId: id, name: `${p.name} ${k}`, asset: image(ctx, p, k), fit: "stretch",
          x: r3(b.x), y: r3(b.y), width: r3(b.s), height: r3(b.s), opacity: 1, start: some[0].t0, end: Math.min(dur, some[some.length - 1].t1), tracks: [ctx.trk("opacity", keys)] });
      }
    }
    for (const q of pl.cues) { const s = p.persona.sounds[q.kind]; if (s && s !== "none") ctx.cue(q.t, s, { gain: { step: 0.25, swing: 0.4, hit: 0.9, land: 0.8 }[q.kind] }); }
  }

  const place = (ctx, x, y, height) => {
    const { DW, DH } = ctx.g, h = height ?? Math.min(DH * 0.72, DW * 0.95);
    return { h: num(h, 40, 4000, "height"), at: [x ?? DW / 2, y ?? DH * 0.5 + h * 0.5] };
  };
  const still = (ctx, p, key, id, parent, rect, start = 0, end = ctx.dur, tracks = []) =>
    ctx.add({ id, type: "image", parentId: parent, name: `${p.name} ${key}`, asset: image(ctx, p, key), fit: "stretch", ...rect, start, end, tracks });
  const facingOf = (p, f) => { const v = f || p.facings[0] || "right"; if (p.stage !== "draft") oneOf(v, p.facings, "facing"); return v; };

  const character = {
    doc: "One animated comic-book character in a flexible rubber suit. actions: [{at, do, to?:[x,y], dur?, arc?, hit?}] with do idle|guard|run|hover|fly (loops until the next action) or punch|kick|block|hit|leap|land (once, then back to guard/idle). x,y = feet position, height = body height px. Footsteps, swings, hits (hit:true) and landings fire sounds. step 1|2|3|auto: 1 shows every rendered in-between (smoothest), auto (default) the smoothest that fits the project's 96 character pictures.",
    params: { id: "hero", character: "ace", look: "", x: null, y: null, height: null, facing: null, at: 0, until: null, actions: [], view: null, shadow: true, step: "auto" },
    required: ["character", "look"], model: ["character", "look"],
    sheet: () => [...VIEWS.map((v) => ({ label: v, params: { view: v }, duration: 1 })), { label: "portrait", params: { view: "neutral" }, duration: 1 }, { label: "shout", params: { view: "shout" }, duration: 1 }],
    build(ctx, q, children, parent) {
      const p = pack(q.character, q.look), pos = place(ctx, q.x, q.y, q.height), start = num(q.at, 0, 600, "at"), end = q.until === null ? ctx.dur : Math.min(ctx.dur, num(q.until, 0.05, 600, "until"));
      if (end <= start) fail("until must be later than at (and at before the scene ends).");
      if (q.view !== null) {
        oneOf(q.view, [...VIEWS, ...MOODS], "view");
        if (MOODS.includes(q.view)) return void still(ctx, p, `mood-${q.view}`, q.id, parent, { x: pos.at[0] - pos.h / 2, y: pos.at[1] - pos.h, width: pos.h, height: pos.h }, start, end);
        const b = box(p, pos.h);
        return void still(ctx, p, `view-${q.view}`, q.id, parent, { x: pos.at[0] + b.x, y: pos.at[1] + b.y, width: b.s, height: b.s }, start, end);
      }
      if (!Array.isArray(q.actions)) fail("actions must be a list.");
      const facing = facingOf(p, q.facing);
      const [{ plan: pl }] = stepped(ctx, q.step, (step) => [{ p, plan: plan(p, q.actions, { end, height: pos.h, start, origin: pos.at, tempo: p.persona.tempo, facing, step }) }]);
      perform(ctx, p, { id: q.id, parent, plan: pl, origin: pos.at, height: pos.h, start, end, shadow: q.shadow });
      ctx.anchors[q.id] = { x: pos.at[0], y: pos.at[1] - pos.h * 0.6 };
    },
  };

  const portrait = {
    doc: "Close-up bust of a character for comic panels, dialogue and title cards. mood neutral|grit|shout|smirk; moods: [{at, mood}] changes expression over time (helmets hide it). x,y = centre, size = px; enter none|slide|pop.",
    params: { id: "face", character: "ace", look: "", mood: "neutral", moods: [], x: null, y: null, size: null, at: 0, until: null, enter: "pop" },
    required: ["character", "look"], model: ["character", "look"],
    sheet: () => MOODS.map((m) => ({ label: m, params: { mood: m, enter: "none" }, duration: 1 })),
    build(ctx, q, children, parent) {
      const p = pack(q.character, q.look), { DW, DH } = ctx.g, s = num(q.size ?? Math.min(DW, DH) * 0.8, 40, 4000, "size"), x = q.x ?? DW / 2, y = q.y ?? DH / 2;
      const start = num(q.at, 0, 600, "at"), end = q.until === null ? ctx.dur : Math.min(ctx.dur, num(q.until, 0.05, 600, "until"));
      if (end <= start) fail("until must be later than at (and at before the scene ends).");
      oneOf(q.enter, ["none", "slide", "pop"], "enter"); oneOf(q.mood, MOODS, "mood");
      if (!Array.isArray(q.moods)) fail("moods must be a list of {at, mood}.");
      const seq = [{ at: start, mood: q.mood }, ...q.moods.map((m, i) => ({ at: num(m && m.at, start, end, `moods[${i}].at`), mood: oneOf(m.mood, MOODS, `moods[${i}].mood`) }))];
      seq.forEach((m, i) => { if (i > 1 && m.at <= seq[i - 1].at) fail(`moods[${i - 1}].at must be later than the one before it.`); });
      const key = q.enter;
      ctx.add({ id: q.id, type: "group", parentId: parent, name: `${p.name} portrait`, x: x - s / 2, y: y - s / 2, width: s, height: s, start, end,
        tracks: key === "none" ? [] : [ctx.trk("opacity", [[0, 0], [start, 0], [start + 0.18, 1, "easeOut"]]),
          key === "pop" ? ctx.trk("scale", [[0, 0.82], [start, 0.82], [start + 0.35, 1, "backOut"]]) : ctx.trk("x", [[0, x - s / 2 - s * 0.35], [start, x - s / 2 - s * 0.35], [start + 0.45, x - s / 2, "easeOut"]])].filter(Boolean) });
      seq.forEach((m, i) => { const t1 = i + 1 < seq.length ? seq[i + 1].at : end; if (t1 > m.at) still(ctx, p, `mood-${m.mood}`, `${q.id}-m${i}`, q.id, { x: 0, y: 0, width: s, height: s }, m.at, t1, i + 1 < seq.length ? [ctx.trk("opacity", [[m.at, 1], [t1, 0, "step"]])] : []); });
      if (q.enter !== "none") ctx.cue(start, "whoosh", { gain: 0.4 });
    },
  };

  const duel = {
    doc: "Two characters fight: a on the left facing right, b on the right facing left. beats: [{by:'a'|'b', do:'punch'|'kick', result:'hit'|'block'}] run in order from `at`; reactions, knockback, impact flash and sounds are timed to the contact frame. Put a small camera shake at the reported beat times for weight. step 1|2|3|auto as for cbe.character.",
    params: { id: "duel", a: "ace", lookA: "", b: "rook", lookB: "", x: null, y: null, height: null, gap: null, at: 0.4, pause: 0.15, beats: [{ by: "a", do: "punch", result: "block" }, { by: "b", do: "kick", result: "hit" }], shadow: true, flash: "#ffffff", step: "auto" },
    required: ["a", "lookA", "b", "lookB"], model: ["a", "lookA", "b", "lookB"],
    sheet: () => [{ label: "face-off", params: { beats: [] }, duration: 1 }],
    build(ctx, q, children, parent) {
      const A = pack(q.a, q.lookA, "lookA"), B = pack(q.b, q.lookB, "lookB"), pos = place(ctx, q.x, q.y, q.height ?? Math.min(ctx.g.DH * 0.62, ctx.g.DW * 0.62)), h = pos.h;
      if (!Array.isArray(q.beats) || q.beats.length > 12) fail("beats must be a list of up to 12.");
      const gap = num(q.gap ?? h * 0.60, h * 0.3, h * 3, "gap"), side = { a: { p: A, x: pos.at[0] - gap / 2, dir: 1, acts: [], f: "right" }, b: { p: B, x: pos.at[0] + gap / 2, dir: -1, acts: [], f: "left" } };
      if (!q.beats.length && (A.stage === "draft" || B.stage === "draft")) {
        for (const s of [side.a, side.b]) { const b = box(s.p, h); still(ctx, s.p, "view-three-quarter", `${q.id}-${s.f}`, parent, { x: s.x + b.x, y: pos.at[1] + b.y, width: b.s, height: b.s }); }
        return;
      }
      let t = num(q.at, 0, 600, "at");
      const flashes = [], len = (p, n) => p.clips[n] ? p.clips[n].frames / (p.clips[n].fps * p.persona.tempo) : fail(`character "${p.id}" has no "${n}" clip.`);
      side.a.acts.push({ at: 0, do: "guard" }); side.b.acts.push({ at: 0, do: "guard" });
      const push = (s, act) => { const l = s.acts[s.acts.length - 1]; if (l.at >= act.at - 1e-6) s.acts.pop(); s.acts.push(act); };
      q.beats.forEach((b, i) => {
        if (!b || typeof b !== "object") fail(`beats[${i}] must be an object.`);
        oneOf(b.by, ["a", "b"], `beats[${i}].by`); oneOf(b.do, ["punch", "kick"], `beats[${i}].do`); oneOf(b.result, ["hit", "block"], `beats[${i}].result`);
        const me = side[b.by], you = side[b.by === "a" ? "b" : "a"], L = len(me.p, b.do), contact = t + L * me.p.clips[b.do].contact;
        // the block must already be up at contact; a hit starts exactly on it
        const react = b.result === "block" ? Math.max(0.01, contact - len(you.p, "block") * you.p.clips.block.contact) : contact;
        push(me, { at: Math.max(0.01, t), do: b.do, hit: b.result === "hit" });
        const back = b.result === "hit" ? h * 0.14 : h * 0.03;
        push(you, { at: react, do: b.result, to: [you.x - you.dir * back, pos.at[1]] });
        you.x -= you.dir * back;
        const t1 = Math.max(t + L, react + len(you.p, b.result));
        me.x += me.dir * back;                       // the attacker steps in to keep the distance
        push(me, { at: Math.max(t + L, contact + 0.2), do: "guard", to: [me.x, pos.at[1]], dur: 0.25 });
        flashes.push({ t: contact, x: you.x + you.dir * (back + h * 0.10), y: pos.at[1] - h * (b.do === "kick" ? 0.66 : 0.71), big: b.result === "hit" });
        if (b.result === "block") ctx.cue(contact, "click", { gain: 0.7 });
        t = Math.max(t1, me.acts[me.acts.length - 1].at + 0.25) + num(q.pause, 0, 5, "pause");
      });
      if (q.beats.length && t - q.pause > ctx.dur + 0.01) fail(`the beats need ${t.toFixed(2)} s but the scene lasts ${ctx.dur} s. Use a longer scene or fewer beats.`);
      // the attacker is drawn in front; with one draw order for the scene, the character who strikes first wins
      const order = q.beats[0] && q.beats[0].by === "b" ? ["a", "b"] : ["b", "a"];
      const origins = { a: [pos.at[0] - gap / 2, pos.at[1]], b: [pos.at[0] + gap / 2, pos.at[1]] };
      const plans = stepped(ctx, q.step, (step) => order.map((k) => ({ k, p: side[k].p, plan: plan(side[k].p, side[k].acts, { end: ctx.dur, height: h, origin: origins[k], tempo: side[k].p.persona.tempo, facing: facingOf(side[k].p, side[k].f), step }) })));
      for (const { k, p, plan: pl } of plans)
        perform(ctx, p, { id: `${q.id}-${k}`, parent, origin: origins[k], height: h, start: 0, end: ctx.dur, shadow: q.shadow, plan: pl });
      flashes.forEach((f, i) => {
        if (f.t >= ctx.dur - 0.3) return;
        const n = f.big ? 9 : 6, R = h * (f.big ? 0.17 : 0.09), rand = ctx.rand(`${q.id}-flash-${i}`), rnd = typeof rand === "function" ? rand : () => rand.range(0, 1);
        let d = "";
        for (let j = 0; j < n * 2; j++) { const a = (j / (n * 2)) * Math.PI * 2, r = R * (j % 2 ? 0.34 : 0.75 + 0.25 * rnd()); d += `${j ? "L" : "M"} ${r3(R + Math.cos(a) * r)} ${r3(R + Math.sin(a) * r)} `; }
        ctx.add({ id: `${q.id}-flash${i}`, type: "path", parentId: parent, name: "Impact", d: d + "Z", x: f.x - R, y: f.y - R, width: R * 2, height: R * 2, fill: q.flash, opacity: 0, start: f.t, end: f.t + 0.24,
          tracks: [ctx.trk("scale", [[f.t, 0.3], [f.t + 0.07, 1.15, "easeOut"], [f.t + 0.22, 0.7]]), ctx.trk("opacity", [[f.t, 1], [f.t + 0.09, 1], [f.t + 0.22, 0, "easeIn"]])] });
      });
    },
  };

  const names = Object.values(PACKS).map((p) => `${p.id} (look "${p.look}", faces ${p.facings.join("/")}${p.stage === "draft" ? ", DRAFT" : ""})`).join("; ");
  return {
    id: "cbe", name: "Character Builder Engine", subject: "character", version: VERSION, api: 1, license: "MIT",
    description: "Original characters, from comic-book heroes and villains in rubber suits to everyday people with detailed faces, hair and clothes: inked 3D bodies with expressions and an action library.",
    guide: `Use for people, heroes and villains that act. Characters: ${names || "none installed"}. Always pass the look hash. A project holds at most ${MAX_ASSETS} different frames (an action uses 7–25 per character, depending on its build; repeats are free). step "auto" thins frames to fit; for full smoothness give each busy shot its own project. New characters are built with scripts/cbe.cjs in the motion-forge-cbe repository.`,
    components: { character, portrait, duel },
    _internal: { plan, rootAt, PACKS },
  };
});
