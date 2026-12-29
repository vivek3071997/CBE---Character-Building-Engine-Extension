"use strict";
/* Step 2: the model profile. A background becomes a description of how the character looks, in plain words
   (vocab.cjs), with a reason for each choice. Users and agents edit this file; generate.cjs builds the model from it.
   Rules: what the user wrote in lookNotes wins; then what follows from age, heritage, job and role; then seeded picks. */
const V = require("./vocab.cjs");
const { rng } = require("./rng.cjs");
const B = require("./background.cjs");
const VIS = require("../features/visual.cjs");

const HERITAGE = [
  [/afric|nigeri|ghana|kenya|ethiop|somal|congo|jamaic|haiti|caribbean|black/, { african: 1 }],
  [/chin|japan|korea|vietnam|thai|filip|indones|malay|mongol|east asian|southeast asian/, { asian: 1 }],
  [/india|pakist|bangla|sri lank|nepal|south asian|tamil|punjab/, { caucasian: 0.55, asian: 0.2, african: 0.25 }],
  [/arab|persian|iran|turk|lebanes|egypt|moroc|middle east|north african/, { caucasian: 0.85, african: 0.15 }],
  [/latin|mexic|brazil|hispanic|peru|colomb|chile|argentin/, { caucasian: 0.55, asian: 0.2, african: 0.25 }],
  [/europ|irish|scot|english|british|german|french|ital|spani|portug|nordic|swed|norw|russia|polish|greek|white|dutch/, { caucasian: 1 }],
  [/pacific|maori|samoa|hawai|polynes/, { asian: 0.5, caucasian: 0.2, african: 0.3 }],
  [/indigenous|native american|first nations|inuit/, { asian: 0.7, caucasian: 0.3 }],
];
const words = (s) => ` ${String(s || "").toLowerCase().replace(/[^a-z0-9'\- ]+/g, " ")} `;
const has = (text, w) => text.includes(` ${w} `) || text.includes(` ${w}s `);
const top = (a) => Object.entries(a).sort((x, y) => y[1] - x[1])[0][0];

function ancestryOf(bg, why) {
  if (bg.ancestry) return bg.ancestry;
  const h = String(bg.heritage || "").toLowerCase(), hits = HERITAGE.filter(([re]) => re.test(h)).map(([, a]) => a);
  if (!hits.length) { why.push(`base mesh blend: even mix (heritage "${bg.heritage || "unknown"}" not recognised; set background.ancestry to choose)`); return { african: 1 / 3, asian: 1 / 3, caucasian: 1 / 3 }; }
  const out = { african: 0, asian: 0, caucasian: 0 };
  for (const a of hits) for (const k of Object.keys(out)) out[k] += (a[k] || 0) / hits.length;
  why.push(`base mesh blend from heritage "${bg.heritage}"`);
  return out;
}

function make(bg) {
  B.validate(bg);
  const gaps = B.missing(bg);
  if (gaps.length) throw new Error(`The background is missing ${gaps.join(", ")}. Fill it first (agent: skill cbe-character-background; offline: node scripts/cbe.cjs fill ${bg.id} --auto).`);
  const r = rng(`cbe-profile:${bg.id}`), why = [], notes = words(bg.lookNotes), job = String(bg.occupation).toLowerCase();
  const said = (w) => has(notes, w);
  const anc = ancestryOf(bg, why), main = top(anc), mixed = Math.max(...Object.values(anc)) < 0.6;

  // body
  let build = Object.keys(V.BUILDS).find((b) => has(words(bg.build), b) || said(b));
  if (!build) {
    build = /athlet|firefight|soldier|coach|trainer|dancer/.test(job) ? "athletic" : bg.role === "hero" ? r.pick(["athletic", "muscular"]) : bg.role === "villain" ? r.pick(["lanky", "stocky", "average", "muscular"])
      : r.pick(["average", "average", "slim", bg.gender === "female" ? "curvy" : "stocky", "heavy", "athletic"]);
    why.push(`build "${build}": ${bg.build ? `from "${bg.build}"` : `picked for a ${bg.role} ${bg.occupation}`}`);
  } else why.push(`build "${build}": as described`);
  let height = Object.keys(V.HEIGHTS).sort((a, b) => b.length - a.length).find((h) => has(words(bg.height), h) || said(h));
  if (!height) height = r.pick(["average", "average", "short", "tall"]);
  const gender = bg.gender === "nonbinary" ? "androgynous" : bg.gender;

  // skin, eyes, hair colour
  const tones = { african: ["brown", "dark brown", "deep", "dark brown"], asian: ["fair", "light", "medium", "light"], caucasian: ["porcelain", "fair", "light", "medium", "olive"] }[main];
  const tone = Object.keys(V.SKIN).sort((a, b) => b.length - a.length).find((t) => said(`${t} skin`)) || (mixed ? r.pick(["medium", "olive", "tan", "brown"]) : r.pick(tones));
  const undertone = ["cool", "neutral", "warm"].find((u) => said(u)) || r.pick(["neutral", "warm", "cool"]);
  const eyeWord = Object.keys(V.EYES).sort((a, b) => b.length - a.length).find((e) => said(`${e} eyes`) || said(`${e}-eyed`));
  const eyes = eyeWord || (main === "caucasian" && !mixed ? r.pick(["blue", "brown", "green", "hazel", "gray", "brown"]) : r.pick(["dark brown", "brown", "dark brown", "hazel"]));
  const hairColorWord = Object.keys(V.HAIR).sort((a, b) => b.length - a.length).find((c) => said(`${c} hair`) || said(`${c}-haired`) || (c.includes(" ") && said(c)));
  let hairColor = hairColorWord || (bg.age >= 68 ? r.pick(["white", "gray"]) : bg.age >= 52 ? r.pick(["gray", "salt and pepper"]) : main === "caucasian" && !mixed ? r.pick(["dark brown", "brown", "light brown", "blond", "auburn", "black", "red"]) : r.pick(["black", "dark brown", "black"]));
  if (!hairColorWord && bg.age >= 52) why.push(`${hairColor} hair: ${bg.age} years old`);

  // hair style and facial hair
  let style = Object.entries(V.HAIR_WORDS).sort((a, b) => b[0].length - a[0].length).find(([w]) => said(w) || said(`${w} hair`));
  style = style ? style[1] : null;
  if (!style) {
    const pool = gender === "female" ? ["long", "bob", "ponytail", "bun", "curly", "short"] : gender === "male" ? ["short", "swept", "buzz", "curly", "short"] : ["short", "bob", "swept", "curly", "buzz"];
    style = r.pick(main === "african" && !mixed ? [...pool.filter((s) => s !== "swept" && s !== "bob"), "afro", "buzz"] : pool);
    if (gender === "male" && bg.age > 55 && r.next() < 0.3) style = "none";
  }
  const facialWord = ["full beard", "beard", "goatee", "moustache", "mustache", "stubble"].find((w) => said(w));
  const facial = facialWord ? { "full beard": "full", beard: "beard", goatee: "goatee", moustache: "moustache", mustache: "moustache", stubble: "stubble" }[facialWord]
    : said("clean-shaven") || gender === "female" ? "none" : gender === "male" ? r.pick(["none", "none", "stubble", "beard", "moustache", "goatee"]) : "none";

  // face
  const features = Object.keys(V.FACE).filter((p) => notes.includes(` ${p} `) || notes.includes(` ${p}`));
  const extra = Object.keys(V.FACE).filter((p) => !features.some((f) => f.split(" ").pop() === p.split(" ").pop()));
  if (features.length < 3) features.push(...r.some(extra, 3 - features.length));
  const brows = Object.keys(V.BROWS).filter((p) => notes.includes(` ${p}`));
  if (!brows.length) brows.push(r.pick(["thick brows", "thin brows", "arched brows", "straight brows"]));
  const shape = V.FACE_SHAPES.find((s) => said(`${s} face`)) || r.pick(V.FACE_SHAPES);

  // skin marks
  const lvl = (w) => (said(`heavy ${w}`) || said(`lots of ${w}`) ? "heavy" : said(w) ? "medium" : "none");
  const wrinkles = bg.age >= 66 ? "heavy" : bg.age >= 52 ? "medium" : bg.age >= 38 ? "light" : "none";
  const marks = { freckles: lvl("freckle") !== "none" ? lvl("freckle") : ["porcelain", "fair", "light"].includes(tone) && r.next() < 0.25 ? "light" : "none",
    moles: said("mole") ? "medium" : r.next() < 0.3 ? "light" : "none", wrinkles, blush: said("blush") || said("rosy") ? "medium" : "none", scar: said("scar") ? "medium" : "none" };
  if (wrinkles !== "none") why.push(`${wrinkles} wrinkles: ${bg.age} years old`);

  // clothes or suit
  const palette = bg.palette && bg.palette.length >= 2 ? bg.palette : r.pick(["cheerful", "energetic"].includes(bg.temperament) ? V.PALETTES.bright : V.PALETTES.muted);
  let outfit = null, suit = null;
  if (bg.role === "hero" || bg.role === "villain") {
    suit = { primary: palette[0], secondary: palette[1], accent: palette[2] || "#ffc52e", mask: said("no mask") ? "none" : said("helmet") ? "helmet" : said("cowl") ? "cowl" : bg.role === "villain" ? r.pick(["none", "helmet", "cowl"]) : r.pick(["domino", "cowl", "none"]),
      cape: said("cape") || (bg.role === "hero" && !said("no cape") && r.next() < 0.5), gloves: true, boots: true };
    why.push(`${bg.role}: a suit in ${palette.slice(0, 3).join(", ")}`);
  } else {
    const hit = V.OUTFITS.find(([re]) => re.test(job)), o = { ...V.DEFAULT_OUTFIT, ...(hit ? hit[1] : {}) };
    outfit = { top: o.top, pattern: o.pattern || (r.next() < 0.2 ? r.pick(["stripes", "check"]) : "plain"), jacket: o.jacket || "none", bottom: o.bottom, shoes: o.shoes, belt: !!o.belt,
      colors: { top: palette[0], accent: palette[2] || palette[1], jacket: o.jacketColor || palette[1], bottom: o.bottom === "jeans" ? r.pick(["#3d5a80", "#2f4566", "#4b6a8f", "#2b2f36"]) : r.pick(["#2b2b30", "#5a4a3a", "#3a4236", "#6b5f4b", "#24303f"]), shoes: o.shoes === "sneakers" ? "#f2f2f2" : "#2a221c" } };
    why.push(`outfit for a ${bg.occupation}: ${outfit.top}${outfit.jacket !== "none" ? ` with a ${outfit.jacket}` : ""}, ${outfit.bottom}, ${outfit.shoes}`);
  }
  const glassesWord = ["sunglasses", "aviators", "round glasses", "square glasses", "glasses", "spectacles"].find((w) => said(w));
  const glasses = glassesWord ? { sunglasses: "sunglasses", aviators: "aviator", "round glasses": "round", "square glasses": "square", glasses: "square", spectacles: "round" }[glassesWord]
    : /librar|professor|programmer|scientist|writer|accountant/.test(job) && r.next() < 0.45 ? r.pick(["round", "square"]) : "none";
  const unsupported = (bg.signature || []).filter((s) => !/glasses|sunglasses|cape|mask|helmet|beard|moustache|freckle|scar|jacket|coat|hoodie|boots/.test(s.toLowerCase()));
  if (unsupported.length) why.push(`not modelled yet (kept as notes): ${unsupported.join(", ")}`);

  const beardWord = Object.keys(V.HAIR).sort((a, b) => b.length - a.length).find((c) => ["beard", "moustache", "mustache", "goatee", "stubble"].some((w) => notes.includes(` ${c} ${w}`)));
  const facialColor = beardWord || (facial !== "none" && bg.age >= 50 && !hairColorWord ? r.pick(["gray", "salt and pepper", "white"]) : null);
  return {
    cbe: 1, id: bg.id, name: bg.name, role: bg.role,
    body: { gender, age: bg.age, build, height },
    ancestry: anc,
    skin: { tone, undertone, marks },
    face: { shape, features, brows },
    eyes: { color: eyes },
    hair: { style, color: hairColor },
    facialHair: { style: facial, ...(facialColor ? { color: facialColor } : {}) },
    makeup: { lips: said("red lipstick") ? "#b3262e" : said("lipstick") ? "#a8505a" : null, liner: said("eyeliner") ? "bold" : "none" },
    ...(outfit ? { outfit } : { suit }),
    accessories: { glasses },
    movement: { temperament: bg.temperament, tempo: V.TEMPERAMENTS[bg.temperament] },
    visual: bg.visual || VIS.fromWords(bg.lookNotes) || "comic",
    fine: { face: {}, shape: {} },
    reasons: why,
  };
}

// a short readable card for review
function card(bg, p) {
  const o = p.outfit, s = p.suit;
  return [
    `# ${p.name} (${p.role})`,
    `${bg.backstory}`,
    "",
    `- **Who:** ${bg.age}, ${bg.gender}, ${bg.heritage}; ${bg.occupation}${bg.setting ? `, ${bg.setting}` : ""}. ${bg.personality.join(", ")}; ${bg.temperament}.`,
    `- **Body:** ${p.body.height}, ${p.body.build}.`,
    `- **Face:** ${p.face.shape} face; ${p.face.features.join(", ")}; ${p.face.brows.join(", ")}; ${p.eyes.color} eyes.`,
    `- **Skin:** ${p.skin.tone}, ${p.skin.undertone} undertone${Object.entries(p.skin.marks).filter(([, v]) => v !== "none").map(([k, v]) => `; ${v} ${k}`).join("")}.`,
    `- **Hair:** ${p.hair.style === "none" ? "bald" : `${p.hair.color} ${p.hair.style}`}${p.facialHair.style !== "none" ? `; ${p.facialHair.color ? `${p.facialHair.color} ` : ""}${{ full: "full beard" }[p.facialHair.style] || p.facialHair.style}` : ""}.`,
    o ? `- **Clothes:** ${o.pattern !== "plain" ? `${o.pattern} ` : ""}${o.top}${o.jacket !== "none" ? `, ${o.jacket}` : ""}, ${o.bottom}, ${o.shoes}${o.belt ? ", belt" : ""}.` : `- **Suit:** ${s.primary} / ${s.secondary} / ${s.accent}; mask ${s.mask}${s.cape ? "; cape" : ""}.`,
    p.accessories.glasses !== "none" ? `- **Glasses:** ${p.accessories.glasses}.` : null,
    `- **Moves:** ${p.movement.temperament} (tempo ${p.movement.tempo}).`,
    `- **Drawn as:** ${p.visual || "comic"} (${VIS.VISUALS[p.visual || "comic"].about}).`,
    "",
    "Why: " + p.reasons.join("; ") + ".",
  ].filter((l) => l !== null).join("\n");
}

module.exports = { make, card, ancestryOf };
