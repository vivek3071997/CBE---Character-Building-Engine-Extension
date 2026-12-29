"use strict";
/* Step 1 of the character pipeline: who the character is.
   characters/<id>.background.json holds the story; the profile and the model are derived from it.

   Missing information is filled in two ways, and every filled field records who filled it (`sources`):
   - "agent": the coding agent writes it (skill: cbe-character-background). This is the AI filler. It runs in the
     agent's own session, so CBE itself needs no AI service, download or API key.
   - "auto": the offline filler below picks from seeded tables. Plain but deterministic; good for crowds and tests.
   Anything the user said is "user" and is never overwritten. */
const { rng } = require("./rng.cjs");
const { TEMPERAMENTS } = require("./vocab.cjs");

const ROLES = ["hero", "villain", "civilian", "sidekick", "mentor", "other"];
const GENDERS = ["female", "male", "nonbinary"];
const ERAS = ["modern", "retro", "future"];
const TEMPS = Object.keys(TEMPERAMENTS);
// fields a complete background has (the profile needs them)
const REQUIRED = ["name", "role", "age", "gender", "heritage", "occupation", "personality", "temperament", "backstory"];
const OPTIONAL = ["ancestry", "era", "setting", "build", "height", "lookNotes", "signature", "palette", "powers", "visual"];
const VISUALS = require("../features/visual.cjs").NAMES;
const isObj = (v) => v && typeof v === "object" && !Array.isArray(v);

function validate(bg) {
  const e = [], err = (k, m) => e.push(`${k}: ${m}`), has = (k) => bg[k] !== undefined && bg[k] !== null && bg[k] !== "";
  if (!isObj(bg)) throw new Error("background must be an object");
  for (const k of Object.keys(bg)) if (![...REQUIRED, ...OPTIONAL, "cbe", "id", "sources"].includes(k)) err(k, "unknown field");
  if (bg.cbe !== 1) err("cbe", "expected 1");
  if (!/^[a-z][a-z0-9-]{1,23}$/.test(bg.id || "")) err("id", "use 2–24 lowercase letters, digits or -");
  if (has("name") && (typeof bg.name !== "string" || bg.name.length > 60)) err("name", "1–60 characters");
  if (has("role") && !ROLES.includes(bg.role)) err("role", `use ${ROLES.join(", ")}`);
  if (has("age") && !(Number.isInteger(bg.age) && bg.age >= 18 && bg.age <= 95)) err("age", "CBE builds adults: a whole number from 18 to 95");
  if (has("gender") && !GENDERS.includes(bg.gender)) err("gender", `use ${GENDERS.join(", ")}`);
  if (has("era") && !ERAS.includes(bg.era)) err("era", `use ${ERAS.join(", ")}`);
  if (has("temperament") && !TEMPS.includes(bg.temperament)) err("temperament", `use ${TEMPS.join(", ")}`);
  if (has("personality") && !(Array.isArray(bg.personality) && bg.personality.length >= 1 && bg.personality.length <= 8 && bg.personality.every((t) => typeof t === "string" && t.length <= 40))) err("personality", "1–8 short traits");
  for (const k of ["heritage", "occupation", "setting", "build", "height"]) if (has(k) && (typeof bg[k] !== "string" || bg[k].length > 80)) err(k, "a short text (up to 80 characters)");
  for (const k of ["backstory", "lookNotes", "powers"]) if (has(k) && (typeof bg[k] !== "string" || bg[k].length > 1500)) err(k, "text up to 1500 characters");
  if (has("signature") && !(Array.isArray(bg.signature) && bg.signature.every((t) => typeof t === "string" && t.length <= 60))) err("signature", "a list of short items");
  if (has("visual") && !VISUALS.includes(bg.visual)) err("visual", `one of ${VISUALS.join(", ")}`);
  if (has("palette") && !(Array.isArray(bg.palette) && bg.palette.length <= 5 && bg.palette.every((c) => /^#[\da-f]{6}$/i.test(c)))) err("palette", "up to 5 six-digit hex colours");
  if (has("ancestry")) {
    const a = bg.ancestry;
    if (!isObj(a) || Object.keys(a).some((k) => !["african", "asian", "caucasian"].includes(k) || !(a[k] >= 0 && a[k] <= 1))) err("ancestry", "weights 0–1 for african, asian, caucasian (the base meshes MPFB blends)");
  }
  if (bg.sources !== undefined && !(isObj(bg.sources) && Object.values(bg.sources).every((s) => ["user", "agent", "auto"].includes(s)))) err("sources", 'each value is "user", "agent" or "auto"');
  if (e.length) throw new Error(`Background is not valid:\n  ${e.join("\n  ")}`);
  return bg;
}

const missing = (bg) => REQUIRED.filter((k) => bg[k] === undefined || bg[k] === null || bg[k] === "" || (Array.isArray(bg[k]) && !bg[k].length));

// A new background from what the user said. Everything given is marked "user".
function start(id, given = {}) {
  const bg = { cbe: 1, id, ...Object.fromEntries(Object.entries(given).filter(([, v]) => v !== undefined && v !== "")) };
  bg.sources = Object.fromEntries(Object.keys(bg).filter((k) => !["cbe", "id"].includes(k)).map((k) => [k, "user"]));
  return validate(bg);
}

// Fills what is missing with an agent's answers; never replaces what the user said.
function merge(bg, answers, by = "agent") {
  const out = { ...bg, sources: { ...(bg.sources || {}) } };
  for (const [k, v] of Object.entries(answers)) {
    if (["cbe", "id", "sources"].includes(k)) continue;
    if (out.sources[k] === "user" && out[k] !== undefined) continue;
    out[k] = v; out.sources[k] = by;
  }
  return validate(out);
}

// ------------------------------------------------------------------ offline filler (deterministic)
const T = {
  first: { female: ["Maya", "Lena", "Priya", "Amara", "Sofia", "Hana", "Ines", "Zara", "Nadia", "Ruth"], male: ["Theo", "Ravi", "Malik", "Jonas", "Kenji", "Omar", "Lucas", "Felix", "Arjun", "Hugo"],
    nonbinary: ["Robin", "Sasha", "Kai", "Rowan", "Ari", "Noor", "Jules", "Remy"] },
  last: ["Okafor", "Lindqvist", "Sharma", "Moreau", "Tanaka", "Haddad", "Novak", "Reyes", "Mensah", "Costa", "Byrne", "Kowalski", "Ito", "Adeyemi", "Fischer"],
  heritage: [["West African", { african: 1 }], ["East Asian", { asian: 1 }], ["Northern European", { caucasian: 1 }], ["South Asian", { caucasian: 0.55, asian: 0.2, african: 0.25 }],
    ["Mediterranean", { caucasian: 0.9, african: 0.1 }], ["Latin American", { caucasian: 0.55, asian: 0.2, african: 0.25 }], ["Middle Eastern", { caucasian: 0.85, african: 0.15 }], ["mixed", { african: 0.4, asian: 0.2, caucasian: 0.4 }]],
  occupation: { civilian: ["teacher", "mechanic", "nurse", "student", "chef", "journalist", "librarian", "programmer", "farmer", "musician", "detective", "shop owner"],
    hero: ["firefighter", "paramedic", "courier", "engineer"], villain: ["executive", "chemist", "collector", "consultant"], sidekick: ["student", "courier", "mechanic"], mentor: ["professor", "retired detective", "librarian"], other: ["traveller"] },
  traits: ["kind", "curious", "stubborn", "funny", "patient", "proud", "loyal", "shy", "bold", "careful", "restless", "warm", "sharp-tongued", "dreamy", "practical", "generous"],
  city: ["a coastal city", "a busy capital", "a mountain town", "a river port", "a quiet suburb", "a market town"],
  hook: { civilian: ["keeps a promise made to a parent", "is saving to open a place of their own", "never misses the night market", "is teaching a younger sibling the trade", "secretly writes songs"],
    hero: ["once failed to save someone and trains so it never happens again", "found their courage the night the power went out", "protects the street they grew up on"],
    villain: ["believes the city owes them everything", "collects what others treasure", "was betrayed by the people they built up"],
    sidekick: ["admires the hero and quietly does the hard work", "fixes whatever breaks"], mentor: ["has seen every trick twice", "retired once and came back"], other: ["is passing through"] },
};
function autofill(bg) {
  const r = rng(`cbe-bg:${bg.id}`), out = {}, role = bg.role || "civilian", told = ` ${String(bg.lookNotes || "").toLowerCase()} `;
  // the user's own words decide before any seeded pick
  const said = /\b(woman|girl|lady|female|she|her)\b/.test(told) ? "female" : /\b(man|guy|male|he|his|him)\b/.test(told) ? "male" : /\b(nonbinary|non-binary|enby|they)\b/.test(told) ? "nonbinary" : null;
  const gender = bg.gender || said || r.pick(["female", "male", "female", "male", "nonbinary"]);
  const want = (k) => bg[k] === undefined || bg[k] === null || bg[k] === "" || (Array.isArray(bg[k]) && !bg[k].length);
  if (want("role")) out.role = role;
  if (want("gender")) out.gender = gender;
  if (want("age")) out.age = /\b(elderly|old|aged|grandmother|grandfather|grandma|grandpa)\b/.test(told) ? r.int(66, 82) : /\bmiddle-aged\b/.test(told) ? r.int(42, 56)
    : /\b(young|youthful|teen|college)\b/.test(told) ? r.int(19, 27) : role === "mentor" ? r.int(55, 78) : r.int(21, 58);
  if (want("name")) out.name = `${r.pick(T.first[gender])} ${r.pick(T.last)}`;
  const her = r.pick(T.heritage);
  if (want("heritage")) { out.heritage = her[0]; if (want("ancestry")) out.ancestry = her[1]; }
  if (want("occupation")) out.occupation = r.pick(T.occupation[role] || T.occupation.civilian);
  if (want("personality")) out.personality = r.some(T.traits, 3);
  if (want("temperament")) out.temperament = r.pick(TEMPS.filter((t) => t !== "tired"));
  if (want("era")) out.era = "modern";
  if (want("setting")) out.setting = r.pick(T.city);
  if (want("backstory")) {
    const name = (bg.name || out.name).split(" ")[0], job = bg.occupation || out.occupation, traits = bg.personality || out.personality;
    const g = out.gender || bg.gender, their = g === "female" ? "her" : g === "male" ? "his" : "their";
    out.backstory = `${name} is a ${traits[0]}, ${traits[1] || traits[0]} ${job} from ${bg.setting || out.setting} who ${r.pick(T.hook[role] || T.hook.civilian).replace(/\btheir\b/g, their)}.`;
  }
  return merge(bg, out, "auto");
}

module.exports = { ROLES, GENDERS, ERAS, TEMPS, REQUIRED, OPTIONAL, validate, missing, start, merge, autofill };
