# CBE architecture and flows

How the Character Builder Engine is put together, and how a character goes from a JSON file to frames in a Motion Forge video. Every diagram is Mermaid, so GitHub and most Markdown viewers draw it directly.

Contents:
1. [System context](#1-system-context)
2. [Repository architecture](#2-repository-architecture)
3. [Character lifecycle](#3-character-lifecycle-from-idea-to-pack)
   - 3a. [From a person to a character file](#3a-from-a-person-to-a-character-file)
4. [Blender build pipeline](#4-blender-build-pipeline)
5. [Using a character in a clip](#5-using-a-character-in-a-clip)
6. [Runtime compile flow](#6-runtime-compile-flow)
7. [Action planner](#7-action-planner)
8. [Leap and landing timing](#8-leap-and-landing-timing)
9. [Duel choreography](#9-duel-choreography)
10. [Frame budget and smoothness](#10-frame-budget-and-smoothness)
11. [Data model](#11-data-model)
12. [The two approval gates](#12-the-two-approval-gates)
13. [Rules that hold everywhere](#13-rules-that-hold-everywhere)
14. [Visual styles](#14-visual-styles)
15. [GPU use and the VRAM guard](#15-gpu-use-and-the-vram-guard)

---

## 1. System context

CBE is a single-subject extension: it builds **characters** and nothing else. It has two halves that never run at the same time:
- the **authoring** half, which needs Blender;
- the **runtime** half, which needs only Motion Forge.

```mermaid
flowchart LR
  user(["User"])
  agent(["Coding agent"])

  subgraph CBE["CBE repository (this repo)"]
    direction TB
    authoring["Authoring<br/>scripts/cbe.cjs + blender/"]
    packs[("packs/#lt;id#gt;/<br/>pack.json + WebP frames")]
    dist["dist/cbe.js<br/>runtime + packs, one file"]
    authoring --> packs --> dist
  end

  subgraph Local["Local tools (authoring only)"]
    blender["Blender 4.5 LTS<br/>headless"]
    mpfb["MPFB<br/>CC0 human + rig"]
    blender --- mpfb
  end

  subgraph WMGE["Motion Forge / WMGE"]
    direction TB
    ext["extensions.cjs<br/>install · check · preview · approve"]
    composer["src/composer.js<br/>spec → project"]
    render["render.cjs<br/>Chrome + FFmpeg → MP4"]
    studio["Studio (index.html)"]
    ext --> composer --> render
    composer --> studio
  end

  user -- "describes a character,<br/>approves sheets" --> agent
  agent -- "character JSON,<br/>specs, commands" --> CBE
  authoring -- "job.json" --> blender
  blender -- "frames + meta.json" --> authoring
  dist -- "install --link" --> ext
  agent -- "motion spec<br/>cbe.character / cbe.duel / cbe.portrait" --> composer
```

What crosses each boundary is data only:

| Boundary | Goes in | Comes out |
| --- | --- | --- |
| `cbe.cjs` → Blender | `build/<id>-<mode>-<n>.json` job (source, mode, clips, facings, size) | WebP frames, `meta.json`, `sheet.png` |
| CBE → Motion Forge | `dist/cbe.js` (code + base64 frames), `motion-extension.json` | — |
| Spec → CBE runtime | Component parameters (names, numbers, look hash) | Ordinary layers, image assets and sound cues |

A finished Motion Forge project contains only ordinary image layers. It plays and renders without CBE installed.

---

## 2. Repository architecture

```mermaid
flowchart TB
  subgraph data["Data (no code)"]
    chars["characters/<br/>#lt;id#gt;.background.json · .profile.json · .card.md<br/>#lt;id#gt;.character.json · .approval.json"]
    examples["examples/<br/>*.spec.json, *.models.json"]
  end

  subgraph node["Node (authoring CLI)"]
    cli["scripts/cbe.cjs<br/>doctor · list · new · draft<br/>approve · build · glb · bundle"]
    pipe["scripts/pipeline.cjs<br/>brief · fill · profile · generate · card"]
    gpu["scripts/gpu.cjs<br/>detect · permission · VRAM guard"]
    cli --> gpu
    authoring["src/authoring/<br/>background · profile · generate<br/>vocab (words) · rng (seeds)"]
    schema["src/schema.cjs<br/>validation, defaults,<br/>look hash"]
    feats["src/features/<br/>face · figure · grooming · outfit · visual"]
    cli --> pipe --> authoring --> schema
    cli --> schema --> feats
  end

  subgraph py["Blender (Python)"]
    entry["blender/cbe_build.py<br/>entry: stage, cape, render loop"]
    bodypy["body.py<br/>MPFB human, rig, moods"]
    costume["costume.py<br/>armour, helmet, hair,<br/>emblem, boots"]
    wearpy["wear.py<br/>long hair, ponytail, bun,<br/>glasses"]
    shadepy["shade.py<br/>suit materials, zones"]
    peoplepy["people.py<br/>painted clothes, brows, marks,<br/>facial hair, make-up"]
    comicpy["comic.py<br/>ink, gloss, folds, halftone<br/>(comic, noir)"]
    finpy["finishes.py<br/>cartoon, anime, pastel, sketch,<br/>crayon, watercolour"]
    poses["poses.py<br/>11 actions as pose curves,<br/>CLIPS table, timing()"]
    entry --> bodypy & costume & shadepy & comicpy & poses
    costume --> wearpy
    comicpy --> finpy
    shadepy --> peoplepy
  end

  subgraph out["Built output (committed)"]
    packsdir["packs/#lt;id#gt;/<br/>pack.json + *.webp"]
    distf["dist/cbe.js"]
  end

  subgraph rt["Runtime (browser + Node, no DOM)"]
    runtime["src/runtime.js<br/>pack() · plan() · stepped()<br/>perform() · rootAt()<br/>character · duel · portrait"]
  end

  tests["tests/<br/>schema · runtime · contract · authoring · gpu"]

  chars --> cli
  cli -- "job.json" --> entry
  entry -- "frames" --> cli
  cli --> packsdir
  packsdir --> distf
  runtime --> distf
  tests -.-> schema & runtime & distf
  examples -.-> tests
```

| Part | Role | Limits it keeps |
| --- | --- | --- |
| `src/authoring/` | The pipeline from a person to a character file: background (who) → profile (looks, in words) → character (numbers). Pure and seeded. | No network or AI service: the agent writes missing backgrounds; `--auto` uses seeded tables. |
| `src/schema.cjs` | Owns the top-level character fields: default, range, error text. Computes the **look hash** from the design fields only (not timing, sounds, size or frame rates). | Data only: no code, paths or URLs. |
| `src/features/` | One module per area of detail: face sliders, figure, grooming (brows, facial hair, marks, make-up), outfit. Maps them to MakeHuman targets and cloth materials. | A feature at its default adds nothing and leaves the look hash alone. |
| `scripts/cbe.cjs` | Runs Blender in parallel jobs, gathers frames into packs, bundles `dist/cbe.js`. | Refuses to `build` a look that is not approved. |
| `blender/*.py` | Builds the body, costume and cape, poses every action and renders transparent frames. `people.py` paints clothes and face detail; `wear.py` adds hair and glasses geometry. | Runs only on the author's machine. |
| `src/runtime.js` | Turns component parameters into Motion Forge layers. | No DOM, network, `Date` or `Math.random`; under 150 KB. |
| `dist/cbe.js` | Generated: runtime + every pack's frames as data URLs. | Never edited by hand. |

---

## 3. Character lifecycle (from idea to pack)

A character starts either from a person (section 3a, the usual way) or from an existing character file.

```mermaid
flowchart TD
  A(["User describes a character"]) --> P["Section 3a:<br/>brief → fill → profile → generate"]
  A --> B["or: node scripts/cbe.cjs new #lt;id#gt; --from ace|juno|rook"]
  P --> C
  B --> C["characters/#lt;id#gt;.character.json<br/>body, face, outfit or suit, materials, cape, persona, render"]
  C --> D{"schema.cjs valid?"}
  D -- "no: field errors" --> C
  D -- yes --> E["node scripts/cbe.cjs draft #lt;id#gt;<br/>about a minute"]
  E --> F["build/#lt;id#gt;-draft-0/sheet.png<br/>turnaround + expressions"]
  F --> G["Agent checks clipping, colours, proportions"]
  G -- "problem" --> C
  G -- "looks right" --> H{{"Show the sheet.<br/>User approves?"}}
  H -- "changes" --> C
  H -- "explicit yes" --> I["node scripts/cbe.cjs approve #lt;id#gt;<br/>writes #lt;id#gt;.approval.json with the look hash"]
  I --> J["node scripts/cbe.cjs build #lt;id#gt; --jobs 3<br/>every action, every facing"]
  J --> K["packs/#lt;id#gt;/ pack.json + WebP frames"]
  K --> L["bundle → dist/cbe.js"]
  L --> M["npm test<br/>extensions.cjs check cbe"]
  M --> N(["Use in a spec with<br/>character + look"])

  C -. "design field changed" .-> X["new look hash:<br/>old approval no longer matches"]
  X -.-> E
  C -. "only render.fps, sounds, tempo changed" .-> Y["same look hash:<br/>rebuild without a new approval"]
  Y -.-> J
```

What changes the look hash, and so needs a new approval:

| Changes the look (new draft + approval) | Does not (rebuild is enough) |
| --- | --- |
| body, skin, eyes, hair, mask, helmet, headband, sleeves | `render.fps`, `render.loopFps`, `render.size`, `render.clips` |
| style, materials, zones, weave, glowlines, armour, emblem, cape | `render.facings` |
| `LOOK_VERSION` raised in `schema.cjs` | `persona` (tempo, sounds), `name`, `license` |

---

## 3a. From a person to a character file

```mermaid
flowchart TD
  U(["User: a few words<br/>'a bookshop owner with curly hair and round glasses'"]) --> BR["cbe.cjs brief #lt;id#gt; --name --role --notes …<br/>user fields marked 'user'"]
  BR --> MISS{"background.cjs<br/>missing()"}
  MISS -- "gaps" --> WHO{"Who fills them?"}
  WHO -- "the coding agent<br/>(skill cbe-character-background)" --> AG["answers.json → fill --answers<br/>marked 'agent'"]
  WHO -- "offline / tests" --> AU["fill --auto<br/>seeded tables, marked 'auto'"]
  AG & AU --> BG["#lt;id#gt;.background.json<br/>age, gender, heritage, job, traits,<br/>temperament, backstory, notes"]
  MISS -- "complete" --> BG
  BG --> PR["cbe.cjs profile #lt;id#gt;<br/>profile.cjs make()"]
  PR --> PF["#lt;id#gt;.profile.json + .card.md<br/>appearance in words + reasons"]
  PF -- "agent or user edits words<br/>(skill cbe-character-profile)" --> PF
  PF --> GEN["cbe.cjs generate #lt;id#gt;<br/>generate.cjs: words → numbers via vocab.cjs"]
  GEN --> CF["#lt;id#gt;.character.json<br/>validated by schema.cjs"]
  CF --> DR(["draft → sheet → user approves<br/>(section 3)"])
```

How the profile decides, in order:

| Priority | Source | Example |
| --- | --- | --- |
| 1 | The user's own words (`lookNotes`, `build`, `height`) | "curly auburn hair" sets hair style and colour |
| 2 | What follows from the background | age 70 → grey hair and heavy wrinkles; a nurse → shirt and trousers; a villain → a suit |
| 3 | Heritage | blends the base mesh (`ancestry`) and gives plausible skin and colouring; never overrides 1 |
| 4 | A seeded pick from the character's id | the same id always gives the same choice |

What each layer of detail becomes:

| Detail | Profile words | Character fields | Built as |
| --- | --- | --- | --- |
| Face shape and features | `face.shape`, `face.features`, `fine.face` | `face` (about 50 sliders) | MakeHuman targets on the mesh |
| Body shape | `body.build`, `fine.shape` | `body.muscle`, `weight`, `body.shape` | MakeHuman macros + measure targets |
| Brows | `face.brows` | `brows` | painted (`people.py`) |
| Skin marks | `skin.marks` | `marks` | painted: freckles, moles, wrinkles, blush, scar |
| Facial hair | `facialHair` | `facialHair` | painted: stubble, moustache, goatee, beard |
| Make-up | `makeup` | `makeup` | painted |
| Hair | `hair` | `hair` | geometry: skull shell; long fall, ponytail and bun in `wear.py` |
| Clothes | `outfit` | `outfit` → materials | painted top, pattern, jacket and lapels, trousers; geometry shoes |
| Glasses | `accessories.glasses` | `accessories` | geometry, rigid to the head |
| Movement | `movement.temperament` | `persona.tempo` | runtime timing |

---

## 4. Blender build pipeline

`cbe.cjs build` splits the actions across up to four Blender processes, balanced by simulated time (long loops first). Each process builds the same character, then renders its share.

```mermaid
flowchart TD
  job["job.json<br/>source · mode · clips · facings · size"] --> start["blender -b -P cbe_build.py"]

  subgraph build["Build the character (every job)"]
    direction TB
    b1["body.py: MPFB human<br/>targets, proportions, rig (Mixamo bone names)"]
    b2["eyes, lashes, teeth"]
    b3["costume.py: armour shells grown from the body surface<br/>gloves and boots replace skin beneath them"]
    b4["head shell (cowl / helmet / mask), emblem, hair, collar"]
    b5["shade.py: suit materials and colour zones"]
    b6["rubber: volume-keeping joints, smooth bends"]
    b7["cape: cloth on a light collision double"]
    b1 --> b2 --> b3 --> b4 --> b5 --> b6 --> b7
  end

  start --> build
  build --> stage["Stage: lights, camera framed on the feet square<br/>(every body frame shows the same square)"]
  stage --> mode{"mode"}

  mode -- draft --> d1["stance: front · 3/4 · side · back"]
  d1 --> d2["portraits: neutral · grit · shout · smirk"]
  d2 --> d3["sheet.png for approval"]

  mode -- pack --> p0["for each clip in this job"]
  p0 --> p1["timing(clip): frames, fps<br/>from CLIPS or render.fps / loopFps"]
  p1 --> p2["set the mood for the action<br/>(shout for punch, grit for guard...)"]
  p2 --> p3["for each facing: warm the cape up,<br/>step pose_at(clip, t) at 30 Hz"]
  p3 --> p4["freeze cape + comic outline,<br/>render #lt;clip#gt;-#lt;facing#gt;-NN.webp"]
  p4 --> p5["meta.json: frames, fps, loop, contact"]

  mode -- glb --> g1["keyframe every action on the rig<br/>Draco-compressed .glb"]

  d3 & p5 & g1 --> done(["outputs in build/#lt;label#gt;/"])
```

### Poses and in-between frames

Each action is a continuous pose curve in `poses.py`. A function, or keyed poses blended with smoothstep, gives the pose at any time `t` from 0 to 1. The frame count only decides where the curve is sampled, so raising the frame rate adds real in-between drawings, not blends of two pictures.

```mermaid
flowchart LR
  curve["pose_at(clip, t)<br/>t = 0 … 1"] --> sample{"timing(clip)"}
  sample -- "classic: CLIPS table" --> c1["punch: 10 frames @ 14 fps"]
  sample -- "render.fps: 30" --> c2["punch: 21 frames @ 30 fps<br/>same 0.71 s, same contact point"]
  c1 & c2 --> sim["30 Hz cape simulation<br/>(10, 15 and 30 fps divide it exactly)"]
  sim --> frames["WebP frames"]
```

| Clip | Classic | With `fps: 30`, `loopFps: 15` (Ace, Rook) | Contact |
| --- | --- | --- | --- |
| idle / guard / hover (loops) | 10@6 · 8@8 · 10@8 | 25@15 · 15@15 · 19@15 | — |
| run / fly (loops) | 12@16 · 10@12 | 22@30 · 25@30 | — |
| punch / kick / block | 10@14 · 11@14 · 7@14 | 21@30 · 24@30 · 15@30 | 0.44 · 0.42 · 0.35 |
| hit | 8@14 | 17@30 | — |
| leap / land | 10@14 · 10@12 | 21@30 · 25@30 | 0.30 · 0.20 |

---

## 5. Using a character in a clip

The end-to-end path inside Motion Forge, including its own model-sheet approval:

```mermaid
sequenceDiagram
  autonumber
  actor U as User
  participant A as Agent
  participant X as extensions.cjs
  participant C as composer.js
  participant R as CBE runtime
  participant V as render.cjs

  A->>X: install ../motion-forge-cbe --link
  X-->>A: OK cbe@0.2.x (check compiles the example)
  A->>C: spec with "extensions": ["cbe@^0"] and cbe.* components
  C->>R: build(ctx, params) per component
  R-->>C: layers, image assets, sound cues, report.models
  A->>X: preview spec
  X->>C: one model sheet per model (component sheet() views)
  X-->>A: #lt;stem#gt;.#lt;id#gt;.model.png
  A->>U: show model sheets
  U-->>A: "Approve models"
  A->>X: approve spec
  X-->>A: #lt;stem#gt;.models.json (model keys)
  A->>C: compose --stills
  C-->>A: stills for approval
  A->>U: show stills
  U-->>A: "Approve and render"
  A->>V: compose --video (or one render per shot)
  V-->>A: MP4 with the soundtrack muxed in
  A->>U: deliver video
```

A model key is a hash of the extension id, its **major.minor** version, the component and its model parameters (`character` + `look`, or `a`, `lookA`, `b`, `lookB`). Moving or re-timing a character keeps the approval. A different character or look, or a new minor version of CBE, asks for new sheets. A patch release (0.2.0 → 0.2.1) keeps the approval.

---

## 6. Runtime compile flow

What `src/runtime.js` does for one `cbe.character` component:

```mermaid
flowchart TD
  P["params: character, look, x, y, height,<br/>at, until, actions, view, shadow, step"] --> pk["pack(name, look)"]
  pk -- "unknown character" --> E1["error: lists installed characters"]
  pk -- "look ≠ pack look" --> E2["error: a new look needs<br/>a model sheet and approval"]
  pk --> pl["place(): feet position and height"]
  pl --> v{"view set?"}
  v -- "front / side / … or a mood" --> still["one still image layer"]
  v -- no --> st["stepped(ctx, step, plans)"]
  st --> plan["plan(): frames · moves · cues"]
  plan --> perf["perform()"]
  perf --> sh["shadow: ellipse following x,<br/>fading with height above ground"]
  perf --> grp["group layer: x/y tracks sampled<br/>from rootAt() (≤100 keys)"]
  perf --> img["one image layer per distinct frame,<br/>switched on/off with step keys<br/>(≤45 appearances per layer)"]
  perf --> snd["sound cues from persona.sounds<br/>step · swing · hit · land"]
  img --> asset["ctx.asset(id, data URL)<br/>shared by every appearance"]
  asset -- "over 96 distinct frames" --> E3["error: split the clip<br/>or use fewer actions"]
  sh & grp & img & snd --> out(["ordinary Motion Forge layers"])
```

`cbe.duel` runs the same planner twice (one plan per fighter) after its choreography step (section 9). `cbe.portrait` places mood stills: no planner, one image per mood.

---

## 7. Action planner

`plan()` turns the action list into back-to-back frame intervals with no gaps or overlaps (a test checks this).

```mermaid
stateDiagram-v2
  [*] --> Idle: no action at start
  Idle --> Loop: idle / guard / run / hover / fly
  Loop --> Loop: next loop action
  Loop --> Rest: run or fly reaches its "to"
  Rest --> Loop: next action
  Loop --> Strike: punch / kick / block / hit
  Rest --> Strike
  Strike --> Guard: clip ends early
  Guard --> Strike
  Guard --> Loop
  Loop --> Leap: leap
  Rest --> Leap
  Guard --> Leap
  Leap --> Land: touchdown (given or added)
  Land --> Idle: clip ends early
  Idle --> Strike
  Idle --> Leap

  note right of Loop
    loops repeat until the next action,
    run and fly move the body toward "to"
  end note
  note right of Strike
    plays once, a hit sounds
    on the contact frame
  end note
  note right of Leap
    one arc, the drawings
    fill the whole flight
  end note
```

| Kind | Actions | Body movement | Sounds | After it |
| --- | --- | --- | --- | --- |
| Loop | `idle guard run hover fly` | `run`, `fly`: toward `to` at a speed set by height and tempo | `run`: footsteps · `fly`: a swing | continues until the next action |
| One-shot | `punch kick block hit` | optional `to` (eased) | `punch`, `kick`: a swing before contact, a hit on contact when `hit: true` | `guard` |
| Jump | `leap` (+ `land`) | ballistic arc to `to` | swing at take-off; land on touchdown | `idle` |

---

## 8. Leap and landing timing

Since 0.2.1, a jump is one continuous action. The crouch and push-off play at the clip's own speed. The airborne drawings are spread over the rest of the flight, so no pose freezes. The feet reach `to` exactly on the landing's contact frame.

```mermaid
gantt
  title Leap at 0 s with land at 0.65 s (Ace, tempo 1.1), times in ms
  dateFormat x
  axisFormat %S.%L s
  section Drawings
  Leap crouch and push-off (real speed)  :a1, 0, 204
  Leap airborne drawings (stretched)     :a2, 204, 650
  Land frames up to the crouch           :a3, 650, 802
  Land crouch, recover, stand            :a4, 802, 1408
  section Body
  On the ground                          :b0, 0, 204
  Ballistic arc to the target            :b1, 204, 802
  On the target                          :b2, 802, 1408
  section Sounds
  Swing at take-off                      :s1, 204, 224
  Land at touchdown                      :s2, 802, 822
```

```mermaid
flowchart LR
  L{"next action is land?"} -- yes --> T1["flight ends when land starts<br/>touchdown = land.at + lead"]
  L -- no --> T2["touchdown = at + (dur ?? clip length)<br/>a land action is added"]
  T1 & T2 --> arc["rootAt(): x steady, y on a parabola<br/>top = arc px above the higher end<br/>arc 0 = a drop that speeds up"]
  arc --> lead["lead = land length × land contact<br/>(about 0.15 s for Ace)"]
```

To put touchdown on a beat at time `T`, start the `land` action at `T − lead`, where lead = land frames ÷ (land fps × tempo) × land contact.

---

## 9. Duel choreography

`cbe.duel` writes both fighters' action lists from a list of beats, then plans and draws each fighter.

```mermaid
sequenceDiagram
  participant D as duel.build
  participant A as fighter a (faces right)
  participant B as fighter b (faces left)
  Note over D: t = at
  loop each beat (by, do, result)
    D->>D: contact = t + length(do) × contact
    alt result = block
      D->>B: block, starting so the guard is up at contact
      D->>D: "click" cue at contact
    else result = hit
      D->>B: hit at contact, knocked back 14% of height
    end
    D->>A: strike at t (hit: true for a hit), step in after
    D->>D: impact flash at contact
    D->>D: t = end of both actions + pause
  end
  D->>D: fail if the beats need longer than the scene
  D->>A: plan() + perform()
  D->>B: plan() + perform()
```

Draw order: the fighter who strikes first is drawn in front for the whole scene. The contact times are exact, so a clip can line up its camera shakes and comic bursts with them. The clips in the Motion Forge examples do this by reading the duel's hit cues.

---

## 10. Frame budget and smoothness

Every distinct frame is one image asset. Motion Forge allows 100 per project, and CBE keeps 4 spare, so a project holds up to **96** different character frames. Repeated frames are free.

```mermaid
flowchart TD
  s{"step"} -- "1" --> one["every rendered frame"]
  s -- "2 / 3" --> two["every 2nd / 3rd frame,<br/>shown 2 / 3 times as long<br/>(same timing and sounds)"]
  s -- "auto (default)" --> auto["try 1, then 2, then 3:<br/>the first whose new frames<br/>fit in the 96 left"]
  one & two & auto --> fit{"fits 96?"}
  fit -- yes --> ok(["compiled"])
  fit -- no --> split["split the clip:<br/>each busy shot is its own project,<br/>then join the shots and add one soundtrack"]
```

Typical counts at 30 fps:

| Shot | Distinct frames |
| --- | --- |
| Hero flying | 25 |
| Duel: one punch that lands | about 54 |
| Duel: block, then a kick that lands | over 96, so split into two shots |
| Leap and land | about 50 |

---

## 11. Data model

```mermaid
classDiagram
  class Background {
    id, name, role
    age, gender, heritage, ancestry
    occupation, personality[], temperament
    backstory, lookNotes, signature[], palette[]
    sources: field → user | agent | auto
  }
  class Profile {
    body: gender, age, build, height
    face: shape, features[], brows[]
    skin: tone, undertone, marks
    eyes, hair, facialHair, makeup
    outfit or suit, accessories
    movement, fine, reasons[]
  }
  Background --> Profile : profile.cjs
  Profile --> CharacterSource : generate.cjs
  class CharacterSource {
    cbe: 1
    id, name
    body: gender, age, muscle, proportions, targets, shape
    skin, eyes, hair, mask, helmet, sleeves
    face, brows, facialHair, marks, makeup
    outfit, accessories
    style: ink, black, gloss, halftone, folds, render
    materials: primary, secondary, accent, cloth
    zones, weave, armour[], emblem, cape
    persona: role, tempo, sounds
    render: facings, clips, size, fps, loopFps
    license: author, license, originality
  }
  class Approval {
    look
    approvedAt
  }
  class Pack {
    cbe: 1
    id, name, look
    stage: draft or full
    facings[]
    span, foot
    clips: per clip frames, fps, loop, contact
    persona, license
  }
  class Frame {
    key: clip-facing-NN
    WebP data URL
  }
  class Runtime {
    id: cbe
    subject: character
    version
    components: character, duel, portrait
  }
  class SpecComponent {
    use: cbe.character, cbe.duel or cbe.portrait
    id
    character + look
    actions[] / beats[] / moods[]
    step
  }
  class ModelApproval {
    use, id, subject
    key
    png
    approvedAt
  }

  CharacterSource "1" --> "0..1" Approval : look hash
  CharacterSource "1" --> "1" Pack : build
  Pack "1" *-- "many" Frame
  Runtime "1" o-- "many" Pack : bundled in dist/cbe.js
  SpecComponent ..> Pack : names character + look
  SpecComponent ..> ModelApproval : model key
```

---

## 12. The two approval gates

Nothing heavy is built from a design the user has not seen.

```mermaid
flowchart LR
  subgraph G1["Gate 1: in CBE (a new character)"]
    direction TB
    a1["draft → sheet.png"] --> a2{{"user approves"}}
    a2 --> a3["cbe.cjs approve<br/>#lt;id#gt;.approval.json = look hash"]
    a3 --> a4["cbe.cjs build<br/>(refuses unapproved looks)"]
  end
  subgraph G2["Gate 2: in Motion Forge (using it in a clip)"]
    direction TB
    b1["extensions.cjs preview → model PNGs"] --> b2{{"user approves"}}
    b2 --> b3["extensions.cjs approve<br/>#lt;stem#gt;.models.json = model keys"]
    b3 --> b4["compose.cjs --stills / --video<br/>(refuses unapproved models)"]
  end
  G1 -- "pack in dist/cbe.js" --> G2
```

| | Gate 1 (CBE) | Gate 2 (Motion Forge) |
| --- | --- | --- |
| Protects | Blender build time | A clip's characters |
| Key | look hash (design fields + `LOOK_VERSION`) | extension id, major.minor, component, model params |
| Re-asked when | a design field changes or `LOOK_VERSION` rises | a different character or look, or a new CBE minor version |
| Never | edit `*.approval.json`, or approve without the user's explicit yes | approve on the user's behalf |

---

## 13. Rules that hold everywhere

- **One subject.** CBE builds characters only. Props, vehicles and scenery belong in other extensions or the core.
- **Data, not code.** Character files and specs name things. They never carry code, paths or URLs.
- **Deterministic.** The same spec always compiles to the same project: no clock, no randomness except Motion Forge's seeded `ctx.rand`.
- **Offline.** No downloads, AI services or API keys. Blender and MPFB run locally, and only for authoring.
- **Original and adult.** Original designs only, adults only, fully dressed.
- **Portable output.** A rendered project is ordinary layers and images, so it opens and renders without CBE.

---

## 14. Visual styles

A style changes how the character is drawn, never who they are: the same mesh, rig, face and clothes go through a different finish. It is part of the look, so each style is its own approval.

```mermaid
flowchart LR
  W(["'an anime style girl'<br/>or brief --style anime"]) --> V["visual.cjs fromWords()"]
  V --> BG["background.visual"] --> PR["profile.visual"] --> CF["character.style.visual<br/>+ the preset's numbers<br/>(own numbers win)"]
  CF --> Q{"visual"}
  Q -- "comic, noir" --> C["comic.py finish<br/>halftone, gloss, black ink<br/>(noir: saturation 0)"]
  Q -- "cartoon, anime, pastel,<br/>sketch, crayon, watercolor" --> F["finishes.py<br/>its own tone rule, grain and line colour"]
  Q -- "realistic" --> R["no finish, no outline<br/>physical materials, AgX"]
  C & F --> E["EEVEE"]
  R --> G{"GPU path tracing allowed?"}
  G -- yes --> CY["Cycles on the GPU<br/>96 samples, denoised"]
  G -- "no / undecided" --> E
```

| Style | Tone | Line | Grain |
| --- | --- | --- | --- |
| comic | hard light and shadow, halftone dots, gloss | black ink | none |
| cartoon | two flat tones, bright | bold black | none |
| anime | crisp cel shadow tinted violet, rim light, hair shine | thin dark brown | none |
| pastel | three soft steps toward lavender | thin lilac | chalk |
| sketch | pencil hatching in three densities over a light wash | graphite | paper tooth |
| crayon | two tones with directional strokes | dark wax | paper showing between strokes |
| watercolor | soft washes, pigment pooling at shadow edges | thin sepia | granulation and blooms |
| noir | comic in black and white, deep blacks | heavy black | halftone |
| realistic | physically lit | none | none |

Grain that belongs to the medium is fixed to the body's rest shape, so it moves with the character; hatching and halftone sit in screen space, like marks on paper.

---

## 15. GPU use and the VRAM guard

```mermaid
flowchart TD
  S(["render() in cbe.cjs"]) --> D["gpu.cjs detect()<br/>nvidia-smi: name, total, used"]
  D -- "no measurable card" --> ONE["run jobs one at a time"]
  D --> B{"others already over<br/>the limit (80%)?"}
  B -- yes --> STOP1["refuse, say how much is in use"]
  B -- no --> A["admit a job while<br/>max(used, base + estimate × running) + estimate ≤ limit"]
  A --> W["watch every second:<br/>learn the per-job estimate"]
  W --> O{"over the limit?"}
  O -- "no" --> W
  O -- "yes, several running" --> K["stop the newest job,<br/>run one fewer at a time,<br/>queue it again"]
  K --> A
  O -- "yes, one job alone" --> STOP2["stop and explain:<br/>close GPU programs, lower render.size,<br/>or raise gpu.limit"]
```

- **Permission.** `node scripts/cbe.cjs gpu` shows the card, its memory and the decision. GPU path tracing (Cycles, used by the realistic style) is used only after the user's yes, recorded with `gpu --allow`; `gpu --deny` records a no. The decision and the limit live in the machine-local `cbe.config.local.json`.
- **Drawing on the card.** Every Blender job draws with EEVEE, which always runs on the graphics card, as it did before. The guard covers these jobs too.
- **The limit** counts everything on the card, including other programs: by default CBE keeps the total at or under 80%. `gpu --allow --limit 0.7` changes it (0.1 to 0.95).

