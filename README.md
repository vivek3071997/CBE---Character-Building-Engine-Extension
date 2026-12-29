# Character Builder Engine (CBE)

A [Motion Forge / WMGE](https://github.com/vivek3071997/WMGE---Web-Motion-Graphics-Engine) extension with one subject: **characters**. It builds original characters, from comic-book heroes and villains in flexible rubber suits to everyday people with detailed faces, hair and clothes, and gives them an action library you direct from a short JSON spec.

![Ace, Juno and Rook in action](docs/actions.png)

How it works: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) has the flow and architecture diagrams. [docs/PLAN.md](docs/PLAN.md) has the reviewed plan and its status.

Everything runs on your own computer. There are no API keys, no AI model downloads and no running costs.

## Use the included characters

You need only Node 20+ and a Motion Forge checkout next to this folder. Blender is **not** needed.

```sh
git clone https://github.com/vivek3071997/CBE---Character-Building-Engine-Extension.git motion-forge-cbe
cd WMGE---Web-Motion-Graphics-Engine
node scripts/extensions.cjs install ../motion-forge-cbe --link
node scripts/extensions.cjs preview ../motion-forge-cbe/examples/rooftop.spec.json   # model sheets to approve
node scripts/extensions.cjs approve ../motion-forge-cbe/examples/rooftop.spec.json   # after you like them
node scripts/compose.cjs ../motion-forge-cbe/examples/rooftop.spec.json --video
```

```jsonc
{ "use": "cbe.character", "id": "hero", "character": "ace", "look": "c0a8c2c2", "x": 330, "y": 960, "height": 640,
  "actions": [{ "at": 0, "do": "run", "to": [800, 960] }, { "at": 0.6, "do": "leap", "to": [1150, 960] }, { "at": 2.7, "do": "kick" }] }
```

| Component | What it does |
| --- | --- |
| `cbe.character` | One character. Loops: `idle guard run hover fly`. One-shots: `punch kick block hit leap land`. `x, y` is the feet position. A `leap` with `to` flies one arc (`arc` px above the higher end; `0` for a drop that falls faster near the ground). With a `land` action next, the airborne drawings fill the whole flight and the feet touch down on the landing's contact frame. |
| `cbe.duel` | Two characters trade blows. Reactions, knockback, impact flash and sound land on the contact frame. |
| `cbe.portrait` | A bust with `neutral grit shout smirk` expressions, for panels and dialogue. |

`node scripts/cbe.cjs list` prints each character's `look`. The look is a fingerprint of the design you approved, so a changed design can never slip into a clip.

## Make your own character

### From a description (the usual way)

Describe a person in a few words. CBE writes their background, designs their look from it, and builds the character file:

```sh
node scripts/cbe.cjs brief maya --name "Maya Okafor" --role civilian --notes "curly hair, freckles, round glasses"
node scripts/cbe.cjs fill maya --auto        # or let your coding agent write the missing background (--answers)
node scripts/cbe.cjs profile maya            # the look in plain words, with a reason for each choice
node scripts/cbe.cjs generate maya           # words → characters/maya.character.json
node scripts/cbe.cjs draft maya              # then approve and build, as below
```

1. **Background** (`characters/<id>.background.json`): who they are. That's name, role (hero, villain, civilian, sidekick, mentor), age, gender, heritage, job, personality, temperament and backstory. Whatever you leave out is filled in by your coding agent, or offline from seeded tables with `--auto`. Your own words are never overwritten.
2. **Profile** (`<id>.profile.json` and a readable `<id>.card.md`): how they look, in words you can edit. Words cover:
   - build and height
   - face shape and features ("hooked nose", "full lips", "strong jaw")
   - brows, skin tone and undertone
   - freckles, moles, wrinkles, blush and scars
   - eye and hair colour, hair style, facial hair
   - clothes (or a suit for heroes and villains), glasses and make-up
   The vocabulary is in [src/authoring/vocab.cjs](src/authoring/vocab.cjs).
3. **Character file**: the numbers Blender builds from. These are about 50 face sliders on MakeHuman targets, body-shape measurements, and painted clothes and details. They're generated deterministically, so the same profile always gives the same character.

### By hand

This needs two free tools, once:

1. [Blender 4.5 LTS](https://www.blender.org/download/lts/4-5/) (the portable zip is fine).
2. The [MPFB](https://extensions.blender.org/add-ons/mpfb/) extension, installed in that Blender.

If Blender is not in its usual place, create `cbe.config.local.json` with `{ "blender": "<path to blender>" }`. Check the setup with `node scripts/cbe.cjs doctor`.

```sh
node scripts/cbe.cjs new vega --from juno    # then edit characters/vega.character.json
node scripts/cbe.cjs draft vega              # under a minute: build/vega-draft-0/sheet.png
node scripts/cbe.cjs approve vega            # only when you like the sheet
node scripts/cbe.cjs build vega              # renders every action and rebuilds dist/cbe.js
```

In Claude Code, Cursor or a similar tool, just describe the character: [AGENTS.md](AGENTS.md) tells the agent to do these steps and to stop for your approval.

What you can set (every field is validated, and errors name the field):

- **Body:** build, muscle, weight, height, proportions, age (adults only) and MakeHuman shape targets.
- **Suit:** colour zones, sleeves, `weave`, gloves, boots, belt, bracers, fins, optional armour plates, emblem, cape with scarf collar.
- **Head:** cowl, domino mask or helmet, hair (buzz, short, swept, afro, curly, bob, long, ponytail, bun, mohawk), headband, eye colours.
- **Face:** `face` shape and about 50 sliders from -1 to 1:
  - eyes: size, spacing, tilt, lids, epicanthus, bags
  - nose: size, length, width, bridge, curve, tip, nostrils
  - mouth: width, lips, cupid's bow, corners, dimples, laugh lines
  - cheekbones, jaw and chin
  - ears and neck
  - `brows` (thickness, arch, length, colour)
- **Skin detail:** `marks` (freckles, moles, wrinkles, blush, scar), `facialHair` (stubble, moustache, goatee, beard, full), `makeup` (lips, liner, shadow).
- **Clothes:** `outfit`, which replaces the suit for everyday people:
  - top: tee, shirt, polo, tank, sweater, hoodie or blouse, with sleeves and a stripes, check or dots pattern
  - jacket, blazer, coat or vest, open or closed
  - jeans, trousers, shorts or skirt
  - sneakers, shoes or boots, and a belt
  - `accessories.glasses`: round, square, aviator or sunglasses
- **Figure:** `body.shape` (shoulders, chest, waist, hips, belly, V-shape, torso and neck length).
- **Visual style and print numbers:** `style.visual` (see Visual styles), and `ink`, `black`, `shadow`, `halftone`, `dots`, `gloss`, `feather`, `muscle`, `folds`, `texture`, `saturation`. The old `"render": "real"` still means realistic.
- **Persona:** tempo and sounds.
- **Smoothness:** `render.fps` and `render.loopFps` (10, 15 or 30). Without them each action uses its classic 6–16 fps. Ace and Rook use 30 for actions and 15 for the idle, guard and hover loops: real in-between frames rendered in Blender, not blends.

`node scripts/cbe.cjs glb <id>` also exports a rigged, animated, Draco-compressed `.glb` for other 3D tools. Its materials are plain; the comic finish exists only in the rendered frames.

## Visual styles

The same character can be drawn as **comic** (the default), **cartoon**, **anime**, **pastel**, **sketch**, **crayon**, **watercolor**, **noir** or **realistic**. Choose one in any of these ways:
- write it in the description, for example `--notes "anime style, long hair"`
- pass `brief --style sketch`
- set `"style": { "visual": "crayon" }` in a character file

Each style is a preset of the print numbers (`ink`, `shadow`, `texture`, `saturation` and the rest), and any number you set yourself wins. `node scripts/cbe.cjs styles` lists them. A style is part of the look, so changing it means a new draft and approval.

## GPU

`node scripts/cbe.cjs gpu` shows your graphics card, how much memory it has, and what CBE may use.

- **Drawing:** Blender always draws (EEVEE) on the graphics card. CBE keeps the whole card at or under **80% of its memory**, counting other programs too. It starts its jobs one by one while there's room, and stops and requeues a job if the card goes over. You can change the limit, for example with `gpu --allow --limit 0.7`.
- **Realistic style:** it uses GPU path tracing (Cycles) only after you allow it with `node scripts/cbe.cjs gpu --allow`. Use `--deny` to keep it off. Until you allow it, realistic renders with EEVEE.

The decision is stored in `cbe.config.local.json`, on your machine only.

## What it adds beyond the core

| Area | How |
| --- | --- |
| Form | A full human body with real muscles, hands and faces, in every view |
| Behaviour | Rubber: limbs and spine stretch and thin on fast moves, joints keep their volume, the suit relaxes into smooth bends |
| Surface | Folds appear only where the suit is measurably compressed; glossy highlights; halftone |
| Line | Ink contours of varying weight, spotted blacks, lines in muscle valleys |
| Motion | Simulated capes; a seamless streaming cape in flight |
| Identity | One character file gives the same person in every clip |
| Persona | A background and profile explain every choice of the look, and the agent fills gaps from the character's story |

## Budgets

A character is drawn as pictures, one image layer per *different* frame. Repeats are free.

| Limit | Value |
| --- | --- |
| Frames per action | 7–12 at the classic rates; 15–25 with `render.fps: 30` |
| Different frames in one project | 96 (the engine allows 100 images) |
| Layers per scene | 400 (engine limit); a full duel uses under 100 |
| Runtime code | under 150 KB, plus the picture packs |

Detail levels: `hero` (body up to 900 px tall frame, sharp at 1080p full figure), `mid` and `far` use the same pictures at a smaller `height`, at the same layer cost. For larger close-ups use `cbe.portrait`, or raise `render.size` and rebuild. Characters face the way they were built (`render.facings`); add `"left"` or `"right"` to get both.

**Model sheet views:** front, three-quarter, side, back, neutral portrait, shouting portrait.

## Tests

`npm test` checks sources, packs, timing, determinism and budgets. If a Motion Forge checkout sits next to this folder (or `WMGE_ROOT` points to one), it also compiles every example with it.

## Licence

Code: [MIT](LICENSE). The three included characters are original designs released under CC0-1.0. Blender and MPFB are separate GPL programs that you install yourself; none of their code is included. See [THIRD_PARTY.md](THIRD_PARTY.md) and the [reviewed plan](docs/PLAN.md).
