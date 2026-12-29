"use strict";
// The character pipeline commands of scripts/cbe.cjs: brief, fill, profile, generate, card.
// Each step writes one file in characters/ that a person can read and edit before the next step.
const fs = require("node:fs");
const B = require("../src/authoring/background.cjs"), P = require("../src/authoring/profile.cjs"), G = require("../src/authoring/generate.cjs");
const S = require("../src/schema.cjs");

const files = (at, id) => ({ bg: at("characters", `${id}.background.json`), profile: at("characters", `${id}.profile.json`), src: at("characters", `${id}.character.json`), card: at("characters", `${id}.card.md`) });
const gapsText = (id, gaps) => `Missing: ${gaps.join(", ")}.\n` +
  `  Agent: write them in the character's voice (skill cbe-character-background), then: node scripts/cbe.cjs fill ${id} --answers answers.json\n` +
  `  Offline: node scripts/cbe.cjs fill ${id} --auto   (seeded tables, plain but repeatable)`;

function run(cmd, id, opt, { at, read, write, has }) {
  if (!/^[a-z][a-z0-9-]{1,23}$/.test(id || "")) throw new Error(`Usage: node scripts/cbe.cjs ${cmd} <id>   (2–24 lowercase letters, digits or -)`);
  const f = files(at, id);
  if (cmd === "brief") {
    if (fs.existsSync(f.bg) && !has("force")) throw new Error(`${f.bg} exists. Edit it, or add --force to start again.`);
    const given = { name: opt("name"), role: opt("role"), age: opt("age") ? Number(opt("age")) : undefined, gender: opt("gender"), heritage: opt("heritage"), occupation: opt("occupation"), lookNotes: opt("notes"), visual: opt("style") };
    if (given.visual === undefined && given.lookNotes) given.visual = require("../src/features/visual.cjs").fromWords(given.lookNotes) || undefined;
    const bg = B.start(id, given), gaps = B.missing(bg);
    write(f.bg, bg);
    console.log(`Wrote characters/${id}.background.json.`);
    console.log(gaps.length ? gapsText(id, gaps) : `Complete. Next: node scripts/cbe.cjs profile ${id}`);
  } else if (cmd === "fill") {
    let bg = B.validate(read(f.bg));
    if (opt("answers")) bg = B.merge(bg, read(opt("answers")), "agent");
    else if (has("auto")) bg = B.autofill(bg);
    else { const gaps = B.missing(bg); console.log(gaps.length ? gapsText(id, gaps) : "Nothing is missing."); return; }
    write(f.bg, bg);
    const gaps = B.missing(bg);
    console.log(gaps.length ? gapsText(id, gaps) : `Background complete (${Object.entries(bg.sources).map(([k, v]) => `${k}: ${v}`).join(", ")}).\nNext: node scripts/cbe.cjs profile ${id}`);
  } else if (cmd === "profile") {
    if (fs.existsSync(f.profile) && !has("force")) throw new Error(`${f.profile} exists (it may hold edits). Add --force to derive it again from the background.`);
    const bg = read(f.bg), p = P.make(bg);
    write(f.profile, p);
    fs.writeFileSync(f.card, P.card(bg, p) + "\n");
    console.log(`Wrote characters/${id}.profile.json and ${id}.card.md:\n\n${P.card(bg, p)}\n\nEdit the profile's words if anything is off (vocabulary: src/authoring/vocab.cjs), then: node scripts/cbe.cjs generate ${id}`);
  } else if (cmd === "generate") {
    if (fs.existsSync(f.src) && !has("force")) throw new Error(`${f.src} exists. Add --force to replace it with one generated from the profile.`);
    const src = G.generate(read(f.profile));
    write(f.src, src);
    console.log(`Wrote characters/${id}.character.json (look "${S.look(S.normalise(src))}").\nNext: node scripts/cbe.cjs draft ${id}   and show the sheet to the user.`);
  } else if (cmd === "card") {
    console.log(P.card(read(f.bg), read(f.profile)));
  }
}
module.exports = { run };
