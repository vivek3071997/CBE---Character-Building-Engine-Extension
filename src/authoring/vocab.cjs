"use strict";
/* Words people use for how someone looks, and what each word means in CBE numbers.
   Profiles are written in these words, so a user can read and change them; generate.cjs turns them into sliders.
   Add a word here (with its numbers) and every part of the pipeline understands it. */

// face sliders (src/features/face.cjs) and brow / figure settings for each phrase
const FACE = {
  "large eyes": { eyeSize: 0.6, eyeOpen: 0.3 }, "small eyes": { eyeSize: -0.5 }, "narrow eyes": { eyeOpen: -0.6 },
  "round eyes": { eyeOpen: 0.7 }, "wide-set eyes": { eyeSpacing: 0.6 }, "close-set eyes": { eyeSpacing: -0.6 },
  "upturned eyes": { eyeTilt: 0.6 }, "downturned eyes": { eyeTilt: -0.6 }, "hooded eyes": { eyelids: 0.7 }, "deep-set eyes": { eyelids: -0.6, browRidge: 0.3 },
  "monolid eyes": { epicanthus: 0.8, eyelids: 0.4 }, "tired eyes": { eyeBags: 0.7, eyelids: 0.3 },
  "small nose": { noseSize: -0.6 }, "large nose": { noseSize: 0.6, noseLength: 0.3 }, "long nose": { noseLength: 0.7 }, "short nose": { noseLength: -0.6 },
  "narrow nose": { noseWidth: -0.6, nostrils: -0.3 }, "broad nose": { noseWidth: 0.6, nostrils: 0.5 }, "flat nose": { noseProjection: -0.6, noseBridge: -0.3 },
  "hooked nose": { noseCurve: 0.7, noseBridge: 0.5, noseTip: -0.3 }, "roman nose": { noseBridge: 0.7, noseProjection: 0.3 },
  "upturned nose": { noseTip: 0.7 }, "button nose": { noseSize: -0.5, noseTip: 0.5, noseTipWidth: 0.4 }, "pointed nose": { noseTipWidth: -0.6, noseProjection: 0.3 },
  "bulbous nose": { noseTipWidth: 0.8 }, "straight nose": { noseBridge: -0.4, noseCurve: 0 },
  "full lips": { upperLip: 0.6, lowerLip: 0.7 }, "thin lips": { upperLip: -0.6, lowerLip: -0.5 }, "wide mouth": { mouthWidth: 0.6 }, "small mouth": { mouthWidth: -0.6 },
  "defined cupid's bow": { cupidsBow: 0.7 }, "smiling mouth": { mouthCorners: 0.5 }, "stern mouth": { mouthCorners: -0.5 },
  "strong jaw": { jaw: 0.7, chinWidth: 0.4 }, "soft jaw": { jaw: -0.5 }, "square jaw": { jaw: 0.6, chinWidth: 0.6 }, "long jaw": { jawDrop: 0.6 },
  "pointed chin": { chinWidth: -0.7 }, "cleft chin": { chinCleft: 0.8 }, "jutting chin": { chinJut: 0.6 }, "receding chin": { chinJut: -0.6 }, "small chin": { chinHeight: -0.5, chinWidth: -0.3 },
  "high cheekbones": { cheekbones: 0.8 }, "round cheeks": { cheeks: 0.7 }, "hollow cheeks": { cheeks: -0.7, cheekbones: 0.4 }, "chubby face": { headFat: 0.7, cheeks: 0.5 }, "lean face": { headFat: -0.6 },
  "high forehead": { forehead: 0.7 }, "low forehead": { forehead: -0.6 }, "heavy brow": { browRidge: 0.7 }, "high brows": { browHeight: 0.6 }, "low brows": { browHeight: -0.5 },
  "big ears": { earSize: 0.7 }, "small ears": { earSize: -0.6 }, "protruding ears": { earsOut: 0.8 }, "long earlobes": { earLobes: 0.7 },
  "dimples": { dimples: 0.8 }, "laugh lines": { laughLines: 0.7 }, "thick neck": { neck: 0.7 }, "slender neck": { neck: -0.6 },
  "wide face": { headWidth: 0.5 }, "narrow face": { headWidth: -0.5 }, "long face": { headLength: 0.5 },
};
const BROWS = { "thick brows": { thickness: 0.85 }, "thin brows": { thickness: 0.2 }, "arched brows": { arch: 0.75 }, "straight brows": { arch: 0 },
  "short brows": { length: 0.25 }, "long brows": { length: 0.8 }, "bushy brows": { thickness: 1, length: 0.7 } };
const FACE_SHAPES = ["oval", "round", "square", "heart", "long", "diamond", "triangle"];

// build: macro body + figure sliders
const BUILDS = {
  slim: { muscle: 0.35, weight: 0.25, shape: { waist: -0.3, hips: -0.2 } },
  average: { muscle: 0.5, weight: 0.5, shape: {} },
  athletic: { muscle: 0.75, weight: 0.45, shape: { shoulders: 0.3, waist: -0.3, vshape: 0.3, belly: -0.4 } },
  muscular: { muscle: 0.95, weight: 0.55, shape: { shoulders: 0.5, chest: 0.4, vshape: 0.6, belly: -0.5 } },
  curvy: { muscle: 0.45, weight: 0.6, shape: { hips: 0.6, chest: 0.4, waist: -0.2, buttocks: 0.5 } },
  heavy: { muscle: 0.4, weight: 0.9, shape: { belly: 0.6, waist: 0.6 } },
  stocky: { muscle: 0.7, weight: 0.75, shape: { shoulders: 0.4, waist: 0.4, neckLength: -0.4 } },
  lanky: { muscle: 0.3, weight: 0.2, shape: { torsoLength: 0.4, shoulders: -0.2, neckLength: 0.4 } },
};
const HEIGHTS = { short: 0.25, average: 0.5, tall: 0.75, "very tall": 0.92 };

// skin tone x undertone -> colour (sRGB)
const SKIN = {
  porcelain: { cool: "#f6dcd4", neutral: "#f4dccb", warm: "#f5dcc4" }, fair: { cool: "#ecc8b8", neutral: "#eac8b0", warm: "#ebc6a4" },
  light: { cool: "#deb29e", neutral: "#ddb092", warm: "#dcae88" }, medium: { cool: "#c99580", neutral: "#c8946f", warm: "#c99263" },
  olive: { cool: "#b38a6c", neutral: "#b38862", warm: "#b48659" }, tan: { cool: "#a77660", neutral: "#a67455", warm: "#a8734a" },
  brown: { cool: "#86584a", neutral: "#875a40", warm: "#8a5a38" }, "dark brown": { cool: "#5e3c33", neutral: "#603e2c", warm: "#623f28" },
  deep: { cool: "#3f2824", neutral: "#42291f", warm: "#45291c" },
};
const EYES = { "dark brown": "#3b2414", brown: "#5b3a21", hazel: "#7a6035", amber: "#a0702a", green: "#4f7a4a", blue: "#3d6fa8", gray: "#7d8b96", "light blue": "#7fa7d0" };
const HAIR = { black: "#141010", "dark brown": "#2b1a10", brown: "#4a2e1a", "light brown": "#7a5434", auburn: "#7c2f18", red: "#a83a1a", ginger: "#c0561e",
  "strawberry blond": "#c98a5a", blond: "#c9a05a", platinum: "#e6dcc4", gray: "#8f8c88", "salt and pepper": "#5e5a56", white: "#e8e6e2", blue: "#2c5ab8", pink: "#d45a9a", green: "#3f9a5a", purple: "#6a3aa8" };
const HAIR_STYLES = ["none", "buzz", "short", "swept", "afro", "curly", "bob", "long", "ponytail", "bun", "mohawk"];
const FACIAL = ["none", "stubble", "moustache", "goatee", "beard", "full"];
// what people call hair styles -> CBE hair styles
const HAIR_WORDS = { bald: "none", shaved: "buzz", "buzz cut": "buzz", crew: "short", short: "short", quiff: "swept", "swept back": "swept", pompadour: "swept",
  afro: "afro", curly: "curly", curls: "curly", bob: "bob", "shoulder-length": "bob", long: "long", ponytail: "ponytail", bun: "bun", mohawk: "mohawk" };

// everyday outfits by occupation keyword (first match wins); colours come from the palette
const OUTFITS = [
  [/doctor|nurse|scientist|chemist|lab/, { top: "shirt", jacket: "coat", jacketColor: "#f2f2ee", bottom: "trousers", shoes: "shoes" }],
  [/lawyer|banker|accountant|manager|executive|politician|agent|consultant|office/, { top: "shirt", jacket: "blazer", bottom: "trousers", shoes: "shoes", belt: true }],
  [/detective|journalist|reporter|writer|professor|teacher/, { top: "shirt", jacket: "coat", bottom: "trousers", shoes: "shoes" }],
  [/mechanic|builder|plumber|electrician|engineer|welder/, { top: "tee", bottom: "jeans", shoes: "boots", belt: true }],
  [/farmer|ranger|gardener|hiker/, { top: "shirt", pattern: "check", bottom: "jeans", shoes: "boots", belt: true }],
  [/athlete|coach|runner|trainer|dancer|player/, { top: "tank", bottom: "shorts", shoes: "sneakers" }],
  [/student|gamer|programmer|developer|designer|artist|skater/, { top: "hoodie", bottom: "jeans", shoes: "sneakers" }],
  [/musician|singer|guitarist|drummer|biker/, { top: "tee", jacket: "jacket", jacketColor: "#1e1b1a", bottom: "jeans", shoes: "boots" }],
  [/chef|cook|baker|barista|waiter/, { top: "shirt", bottom: "trousers", shoes: "shoes" }],
  [/retired|grandparent|librarian/, { top: "sweater", bottom: "trousers", shoes: "shoes" }],
];
const DEFAULT_OUTFIT = { top: "tee", bottom: "jeans", shoes: "sneakers" };

// temperament -> movement tempo and sound set
const TEMPERAMENTS = { calm: 0.92, gentle: 0.9, cheerful: 1.08, energetic: 1.2, stern: 1.0, nervous: 1.12, sly: 1.02, tired: 0.82 };

// muted everyday palettes (seeded pick); bright ones for cheerful/energetic people
const PALETTES = {
  muted: [["#e9e4da", "#3d5a80", "#5a4a3a"], ["#c9d4d8", "#2f3a45", "#7a5c3e"], ["#efe7d2", "#6b4f3a", "#24324a"], ["#b9c2a4", "#3a3f36", "#6a4a32"], ["#d8c6b0", "#2e2f33", "#8a3a2a"]],
  bright: [["#ffd23f", "#1f6feb", "#f2f2f2"], ["#ff6b6b", "#2a2f4a", "#ffffff"], ["#2ec4b6", "#3a3a40", "#ffbf69"], ["#f78fb3", "#3d5a80", "#ffffff"]],
};

module.exports = { FACE, BROWS, FACE_SHAPES, BUILDS, HEIGHTS, SKIN, EYES, HAIR, HAIR_STYLES, FACIAL, HAIR_WORDS, OUTFITS, DEFAULT_OUTFIT, TEMPERAMENTS, PALETTES };
