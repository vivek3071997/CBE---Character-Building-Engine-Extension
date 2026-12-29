"""Entry point, run by scripts/cbe.cjs:  blender -b -P cbe_build.py -- job.json
job: {source, out, mode: "draft"|"pack"|"glb"|"probe", size, samples, clips, facings}"""
import sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils import Vector, Matrix, Euler
import body as B, costume as K, poses as A, shade, comic

job = json.load(open(sys.argv[sys.argv.index("--") + 1], encoding="utf8"))
src, OUT = job["source"], job["out"]
os.makedirs(OUT, exist_ok=True)
T0 = time.time()
log = lambda *a: print("CBE", f"{time.time() - T0:6.1f}s", *a, flush=True)

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
scene = bpy.context.scene
rig, parts, J = B.build(src)
H, k = J["H"], J["H"] / 1.88
body = parts["body"]
mats = {n: shade.plain(n, m) for n, m in src["materials"].items()}
arm = K.armour(src, rig, body, J, mats)
heads = K.head_shell(src, rig, body, J, mats)
badge = K.emblem(src, rig, body, J, mats, [body] + [o for o in arm if o.name.startswith("chest")])
K.finish(body, shade.suit(src, J))
style = src["style"]
tops = K.hair(src, rig, body, J) + ([K.collar(src, rig, body, J, mats[src["cape"]["material"]])] if src["cape"]["enabled"] and src["cape"]["collar"] else [])
import wear
# everyday wear: glasses (clothes, jackets included, are painted on the body by people.py)
tops += wear.glasses(src, rig, J)
sub = body.modifiers.new("sub", "SUBSURF")
sub.levels, sub.render_levels = 0, 2

# eyes, lashes, teeth
g = shade.Graph("eye")
(ex, ey, ez), _ = g.attr("rest")
f = J["face"]
d2 = ((ex.abs() - f["eye"][0])._m("POWER", 2) + (ez - f["eye"][2])._m("POWER", 2)).sqrt()
if src["mask"] in ("domino",) and src["eyes"]["glow"] > 0:
    g.set("Base Color", shade.srgb(src["eyes"]["lens"])); g.set("Emission Color", shade.srgb(src["eyes"]["lens"])); g.set("Emission Strength", src["eyes"]["glow"])
else:
    iris = g.mix(d2.above(0.0014, 0.0003), (0.002, 0.002, 0.002, 1), shade.srgb(src["eyes"]["iris"]))
    g.set("Base Color", g.mix(d2.above(0.0032, 0.0004), iris, (0.78, 0.76, 0.73, 1)))
g.set("Roughness", 0.08)
K.finish(parts["eyes"], g.mat)
for n, c in (("lashes", (0.01, 0.008, 0.007, 1)), ("teeth", (0.75, 0.70, 0.62, 1))):
    m = shade.Graph(n); m.set("Base Color", c); m.set("Roughness", 0.35); K.finish(parts[n], m.mat)
for n in ("eyes", "teeth"):
    m = parts[n].modifiers.new("sub", "SUBSURF"); m.levels = 0; m.render_levels = 1
if src["mask"] in ("cowl", "helmet"):
    parts["lashes"].hide_render = True
    parts["eyes"].hide_render = True
if src["mask"] == "helmet":   # the shell replaces the head
    r = K.attr(body, "rest"); l = K.attr(body, "limb")
    vg = body.vertex_groups.new(name="under"); vg.add([int(i) for i in np.nonzero((l[:, 2] > .5) & (r[:, 2] > f["chin"] + .012))[0]], 1.0, "REPLACE")
    m = body.modifiers.new("hidehead", "MASK"); m.vertex_group = "under"; m.invert_vertex_group = True
    body.modifiers.move(len(body.modifiers) - 1, 1)
    parts["teeth"].hide_render = True
# gloves and boots replace the skin beneath them, so fingers never poke through
hide = np.zeros(len(body.data.vertices), bool)
l = K.attr(body, "limb")
for a in src["armour"]:
    if a["part"] == "gloves": hide |= l[:, 0] > 1.12 + a.get("from", .62)
    if a["part"] == "boots": hide |= l[:, 1] > 1.10 + a.get("from", .30)
if hide.any():
    vg = body.vertex_groups.new(name="covered"); vg.add([int(i) for i in np.nonzero(hide)[0]], 1.0, "REPLACE")
    m = body.modifiers.new("hidelimb", "MASK"); m.vertex_group = "covered"; m.invert_vertex_group = True
    body.modifiers.move(len(body.modifiers) - 1, 1)
cape = K.cape(src, rig, body, J)
# a light collision double keeps the cloth solver fast
coll = K.copy(body, "collider"); coll.hide_render = True
for mod in list(coll.modifiers): coll.modifiers.remove(mod)
bpy.context.view_layer.objects.active = coll
dm = coll.modifiers.new("dec", "DECIMATE"); dm.ratio = .22
_me = bpy.data.meshes.new_from_object(coll.evaluated_get(bpy.context.evaluated_depsgraph_get()))
coll.modifiers.clear(); coll.data = _me
am = coll.modifiers.new("arm", "ARMATURE"); am.object = rig
cm = coll.modifiers.new("col", "COLLISION")
coll.collision.thickness_outer, coll.collision.cloth_friction = 0.018 * k, 4
poser = A.Poser(rig)
# rubber: joints keep their volume and bends relax into smooth curves
for o in [body] + [o for o in arm if o.name.endswith("glove") or o.name.endswith("boot")]:
    o.modifiers[0].use_deform_preserve_volume = True
    m = o.modifiers.new("relax", "CORRECTIVE_SMOOTH"); m.factor, m.iterations, m.smooth_type = .6, 10, "LENGTH_WEIGHTED"
    o.modifiers.move(len(o.modifiers) - 1, 1)
wear = [body] + [o for o in arm if o.name.endswith(("glove", "boot"))]
gauge = comic.Gauge(body, rig, wear)
COMIC = style.get("visual", "comic") != "realistic"      # every drawn style shares the comic lighting rig and outlines
if COMIC:
    import finishes
    comic.INK_COLOR = finishes.INK.get(style.get("visual"), comic.INK_COLOR)
    soft = {m.name for o in wear for m in o.data.materials}
    for m in {m for o in [body, *arm, *heads, *badge, *tops, parts["eyes"], parts["teeth"], *([cape] if cape else [])] for m in o.data.materials}:
        skinlike = (m.name in soft or m.name.startswith("cowl")) and not src.get("outfit")    # everyday cloth is not rubber
        matte = m.name.startswith(("eye", "cape", "hair")) or (src.get("outfit") and m.name in soft)
        comic.finish(m, {**style, "gloss": 0} if matte else style, rubber=skinlike)
    for o in [body, *arm, *heads, *badge, *tops]:
        fine = o.name.startswith(("glasses", "lens", "hairtie"))     # thin parts get a hairline, or the ink swallows them
        comic.outline(o, .0068 * k * style["ink"] * (.18 if fine else .7 if o.name in ("emblem", "buckle") else 1))
# only the skeleton, collider and cape are evaluated while simulating; everything else waits for the render
for o in scene.objects:
    if o.type == "MESH" and o not in (coll, cape, gauge.ob): o.hide_viewport = True
log("built", H)
if job["mode"] == "check":
    l = K.attr(body, "limb")
    for o in arm: print("CBE part", o.name, len(o.data.vertices), o.data.materials[0].name, [m.type for m in o.modifiers])
    print("CBE hidden", int(hide.sum()), "hand", int((l[:, 0] > 2).sum()), [m.type for m in body.modifiers])
    sys.exit(0)

# ---------------------------------------------------------------- stage
stage = bpy.data.objects.new("stage", None)
scene.collection.objects.link(stage)
stage.location = (0, 0, 0)


def light(name, loc, target, power, size, color):
    d = bpy.data.lights.new(name, "AREA")
    d.energy, d.size, d.color = power, size, color
    o = bpy.data.objects.new(name, d)
    scene.collection.objects.link(o)
    o.parent = stage
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


light("key", (-2.2, -3.4, 3.6), (0, 0, 1.15), 330, 1.6, (1, .95, .88))
light("fill", (3.2, -3.0, 1.2), (0, 0, 1.0), 75, 3.0, (.72, .82, 1))
light("rimR", (.7, 3.7, 3.0), (0, 0, 1.2), 230, 1.6, (.75, .86, 1))
light("rimL", (-2.8, 2.6, 2.2), (0, 0, 1.2), 260, 1.2, (1, .86, .72))
if COMIC:       # one hard light, like an inker imagines it
    for o in [o for o in stage.children if o.type == "LIGHT"]: bpy.data.objects.remove(o)
    # key casts shadows; soft key keeps cast shadows as a darker colour instead of solid ink; front lifts the shaded side
    suns = {}
    for n, power, cast in (("key", .52, True), ("soft", .48, False), ("front", .17, False)):
        d = bpy.data.lights.new(n, "SUN"); d.energy, d.angle, d.use_shadow = math.pi * power, .03, cast
        suns[n] = o = bpy.data.objects.new(n, d); scene.collection.objects.link(o); o.parent = stage
w = bpy.data.worlds.new("w"); scene.world = w; w.use_nodes = True
nt = w.node_tree
gr, co, mp = nt.nodes.new("ShaderNodeValToRGB"), nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeSeparateXYZ")
nt.links.new(co.outputs["Generated"], mp.inputs[0])
ma = nt.nodes.new("ShaderNodeMath"); ma.operation = "MULTIPLY_ADD"; ma.inputs[1].default_value = .5; ma.inputs[2].default_value = .5
nt.links.new(mp.outputs[2], ma.inputs[0]); nt.links.new(ma.outputs[0], gr.inputs[0]); nt.links.new(gr.outputs[0], nt.nodes["Background"].inputs[0])
gr.color_ramp.elements[0].color, gr.color_ramp.elements[1].color = (.02, .022, .03, 1), (.62, .70, .85, 1)
e = gr.color_ramp.elements.new(.52); e.color = (.10, .11, .14, 1)
nt.nodes["Background"].inputs[1].default_value = .0 if COMIC else .55
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
scene.collection.objects.link(cam); cam.parent = stage; scene.camera = cam

r = scene.render
r.engine = "CYCLES" if job.get("engine") == "cycles" else "BLENDER_EEVEE_NEXT"
if r.engine == "CYCLES":
    pr = bpy.context.preferences.addons["cycles"].preferences
    for dev in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            pr.compute_device_type = dev; pr.get_devices()
            for d in pr.devices: d.use = d.type != "CPU"
            scene.cycles.device = "GPU"; break
        except TypeError:
            pass
    scene.cycles.samples, scene.cycles.use_denoising = job["samples"], True
    scene.cycles.max_bounces = 5; r.use_persistent_data = True; scene.cycles.seed = 7
else:
    scene.eevee.taa_render_samples = job["samples"]
    scene.eevee.use_raytracing = not COMIC
r.film_transparent = True
r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.quality = "WEBP", "RGBA", job.get("quality", 84)
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.view_settings.exposure = .35
if COMIC:
    scene.view_settings.view_transform, scene.view_settings.look, scene.view_settings.exposure = "Standard", "None", 0
# every body frame shows the same square around the feet, so the runtime can place characters by their feet
SPAN, FOOT = 1.42 * H, 0.12          # view height in metres, and the ground line as a fraction from the bottom


def frame_cam(kind="body"):
    c = cam.data
    c.lens, c.sensor_width = 85, 36
    if kind == "body":
        dist, mid, span = 9.0, SPAN * (.5 - FOOT), SPAN
        r.resolution_x = r.resolution_y = job["size"]
        loc, tgt = Vector((0, -dist, mid + .25)), Vector((0, 0, mid))
    else:
        dist, span = 4.0, .335 * H
        z = f["eye"][2] * H - .040 * H
        r.resolution_x = r.resolution_y = job["size"]
        loc, tgt = Vector((0, -dist, z + .06)), Vector((0, 0, z))
    c.lens = c.sensor_width / 2 / ((span / 2) / (tgt - loc).length)
    cam.location = loc
    cam.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler()


def view(yaw):
    """yaw: which way the character faces on screen; 0 front, 60 to the right, -60 to the left, 180 back."""
    stage.rotation_euler = (0, 0, math.radians(-yaw))
    if COMIC:        # the light comes from where the character looks, so faces and chests are never in shadow
        x = -.55 if yaw > 0 else .55
        for n, d in (("key", (x, .72, -.72)), ("soft", (x, .72, -.72)), ("front", (-x * .5, 1, -.1))):
            suns[n].rotation_euler = Vector(d).to_track_quat("-Z", "Y").to_euler()


# ---------------------------------------------------------------- cape simulation
wind = bpy.data.objects.new("wind", None); scene.collection.objects.link(wind)
frozen = None


def new_cloth(windv, stream=False):
    if not cape:
        return
    if stream:
        for m in [m for m in cape.modifiers if m.type == "CLOTH"]: cape.modifiers.remove(m)
        return
    global wind
    bpy.data.objects.remove(wind)
    bpy.ops.object.effector_add(type="WIND", location=(0, 0, 0))
    wind = bpy.context.object
    v = Vector((0, windv[0], windv[1]))
    wind.rotation_euler = v.to_track_quat("Z", "Y").to_euler()
    wind.field.strength, wind.field.noise, wind.field.flow, wind.field.seed = v.length * 28, .6, 0, 3
    for m in [m for m in cape.modifiers if m.type == "CLOTH"]:
        cape.modifiers.remove(m)
    m = cape.modifiers.new("cloth", "CLOTH")
    s, c = m.settings, m.collision_settings
    s.quality, s.mass, s.air_damping = 7, .30, 2.0
    s.tension_stiffness = s.compression_stiffness = 30
    s.shear_stiffness, s.bending_stiffness = 30, 1.2 + 6 * src["cape"]["stiffness"]
    s.vertex_group_mass, s.pin_stiffness = "pin", 1
    c.collision_quality, c.distance_min, c.use_self_collision = 3, .008, False
    m.point_cache.frame_start, m.point_cache.frame_end = 1, 2000


def streamed(me, phase):
    """Flight: the cape trails straight back from the shoulders with a travelling wave, so the loop has no seam."""
    w, n = 27, len(me.vertices)
    co = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    top, rows = co[:w].copy(), n // w
    t = np.repeat(np.linspace(0, 1, rows), w); j = np.tile(np.arange(w), rows); u = 2 * j / (w - 1) - 1
    back, up = np.array([0, .97, .24]), np.array([0, -.24, .97])
    L, tau = src["cape"]["length"] * H, 2 * math.pi
    mid = top.mean(0)
    wave = .17 * t ** 1.1 * np.sin(tau * (phase - 1.05 * t + .10 * u)) + .022 * np.sqrt(t) * np.sin(u * 7.5 + tau * (phase - t))
    side = .06 * t * np.sin(tau * (phase - .8 * t) + 1.1)
    p = top[j] + (top[j] - mid) * ((src["cape"]["flare"] - 1) * .55 * t)[:, None]
    p += back * (L * 1.12 * t * (1 - .07 * np.abs(u) ** 6))[:, None] + up * (L * wave)[:, None]
    p[:, 0] += L * side
    me.vertices.foreach_set("co", p.astype(np.float32).ravel()); me.update()


def freeze(phase=None):
    """Copy the simulated cape to a plain mesh for rendering, so the render never re-evaluates the solver."""
    global frozen
    if not cape:
        return
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(cape.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    if phase is not None: streamed(me, phase)
    if frozen is None:
        frozen = bpy.data.objects.new("cape_render", me); scene.collection.objects.link(frozen)
        m = frozen.modifiers.new("sm", "SMOOTH"); m.iterations = 4
        m = frozen.modifiers.new("sub", "SUBSURF"); m.levels = 0; m.render_levels = 2
        if COMIC: comic.outline(frozen, .0062 * k * style["ink"])
        else: m = frozen.modifiers.new("solid", "SOLIDIFY"); m.thickness = .003; m.offset = 0
    else:
        for m in list(frozen.data.materials)[len(me.materials):]: me.materials.append(m)
        old = frozen.data; frozen.data = me; bpy.data.meshes.remove(old)
    cape.hide_render = True


SIM = 30


RATE = (src.get("render") or {}).get("fps"), (src.get("render") or {}).get("loopFps")


def timing(clip):
    return A.timing(clip, *RATE)


def play(clip, on_frame, frames=None):
    """Step a clip with its cape. Loops warm up for whole cycles, so the cape settles into the cycle."""
    _, _, loop, wv, _, _ = A.CLIPS[clip]
    n, fps = timing(clip)
    stream = clip == "fly"
    new_cloth(wv, stream)
    step = max(1, round(SIM / fps)) if n > 1 else 1
    first = A.pose_at(clip, 0)
    warm = 24 + (0 if not loop else math.ceil(24 / (n * step)) * n * step)
    rest = A.P(lu=(0, .7, -1), ru=(0, .7, -1))
    fr = 1
    scene.frame_set(1)
    def go(p):
        nonlocal fr
        poser.apply(p); scene.frame_set(fr); fr += 1
    if cape or n == 1:
        for i in range(16):
            go(A.lerp_pose(rest, first, min(1, i / 12)))
        for i in range(warm if cape and not stream else 0):
            go(A.pose_at(clip, (i - warm) / (n * step) if loop else 0))
    for i in range(n):
        t = i / n if loop else (i / (n - 1) if n > 1 else 0)
        prev = (i - 1) / n if loop else ((i - 1) / (n - 1) if n > 1 else 0)
        for q in range(1, step + 1):
            go(A.pose_at(clip, max(prev + (t - prev) * q / step, 0) if not loop else prev + (t - prev) * q / step))
        if frames is None or i in frames:
            freeze(t if stream else None); gauge.update(); on_frame(i)


def shot(name):
    r.filepath = os.path.join(OUT, name)
    bpy.ops.render.render(write_still=True)


FACE = {"right": 58, "left": -58}
meta = {"span": SPAN / H, "foot": FOOT, "height": H, "clips": {}, "images": {}}
mode = job["mode"]
if mode == "draft" or (mode == "pack" and job.get("views")):
    B.set_mood(parts.values(), "neutral")
    frame_cam()
    def turn(i):
        for n, y in (("front", 0), ("three-quarter", 40), ("side", 90), ("back", 180)):
            view(y); shot(f"view-{n}.webp")
    play("stance", turn)
    log("turnaround")
    frame_cam("portrait")
    # portraits use the upright idle pose
    def moods(i):
        for m in B.MOODS:
            if m not in job["moods"]: continue
            B.set_mood(parts.values(), m); view(28); shot(f"mood-{m}.webp")
    play("idle", moods, {0})
    B.set_mood(parts.values(), "neutral")
    log("portraits")
if mode == "probe":
    frame_cam()
    if job.get("zoom"):       # developer close-up: [x, z, span] in metres
        zx, zz, zs = job["zoom"]
        cam.data.lens = cam.data.sensor_width / 2 / ((zs / 2) / 9.0); cam.location = (zx, -9, zz); cam.rotation_euler = (math.pi / 2, 0, 0)
    for spec in job["probes"]:
        clip, frs, yaw = spec
        def go1(i):
            view(yaw); shot(f"{clip}-{i}-{yaw}.webp")
        A.FLIP = yaw < 0
        play(clip, go1, set(frs))
        log(clip)
if mode in ("draft", "pack"):
    frame_cam()
    for clip in job["clips"]:
        _, _, loop, _, _, hit = A.CLIPS[clip]
        n, fps = timing(clip)
        B.set_mood(parts.values(), {"punch": "shout", "kick": "shout", "hit": "shout", "run": "grit", "guard": "grit", "block": "grit"}.get(clip, "neutral"))
        def body_shot(i):
            shot(f"{clip}-{fc}-{i:02d}.webp")
        for fc in job["facings"]:        # each facing is performed for the camera, with its own cape simulation
            A.FLIP = fc == "left"
            view(FACE[fc]); play(clip, body_shot)
        meta["clips"][clip] = {"frames": n, "fps": fps, "loop": loop, **({"contact": hit} if hit else {})}
        log(clip)
def sheet(names, cols, size=480):
    """Stitch renders into one PNG on a neutral backdrop, for the user to approve."""
    rows = -(-len(names) // cols)
    big = np.ones((rows * size, cols * size, 4), np.float32) * np.array([.30, .33, .38, 1], np.float32)
    for i, n in enumerate(names):
        im = bpy.data.images.load(os.path.join(OUT, n + ".webp"))
        im.scale(size, size)
        a = np.empty(size * size * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(size, size, 4)
        y, x = (rows - 1 - i // cols) * size, i % cols * size
        big[y:y + size, x:x + size, :3] = a[:, :, :3] * a[:, :, 3:] + big[y:y + size, x:x + size, :3] * (1 - a[:, :, 3:])
        bpy.data.images.remove(im)
    out = bpy.data.images.new("sheet", cols * size, rows * size)
    out.pixels.foreach_set(big.ravel()); out.filepath_raw = os.path.join(OUT, "sheet.png"); out.file_format = "PNG"; out.save()


if mode == "draft":
    sheet([f"view-{n}" for n in ("front", "three-quarter", "side", "back")] + [f"mood-{m}" for m in B.MOODS if m in job["moods"]], 4)
if mode == "glb":
    # animation tracks for other tools (WMGE itself uses the rendered frames)
    for clip in job["clips"]:
        _, _, loop, *_ = A.CLIPS[clip]
        n, fps = timing(clip)
        act = bpy.data.actions.new(clip)
        rig.animation_data_create(); rig.animation_data.action = act
        m = n * max(1, round(SIM / fps))
        for i in range(m + 1):
            poser.apply(A.pose_at(clip, i / m if not loop or i < m else 0))
            for pb in rig.pose.bones:
                pb.keyframe_insert("rotation_quaternion", frame=i + 1)
            rig.pose.bones[B.MIX + "Hips"].keyframe_insert("location", frame=i + 1)
        tr = rig.animation_data.nla_tracks.new(); tr.name = clip; tr.strips.new(clip, 1, act); tr.mute = True
        rig.animation_data.action = None
    scene.render.fps = SIM
    bpy.ops.object.select_all(action="DESELECT")
    for o in [rig, *parts.values(), *arm, *heads, *badge, *tops] + ([cape] if cape else []):
        if not o.hide_render or o is cape:
            o.hide_viewport = False; o.hide_set(False); o.select_set(True)
        for m in list(o.modifiers):
            if m.type in ("CLOTH", "PARTICLE_SYSTEM"): o.modifiers.remove(m)
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, src["id"] + ".glb"), use_selection=True, export_animation_mode="NLA_TRACKS",
                              export_draco_mesh_compression_enable=True, export_apply=False, export_morph=True)
json.dump(meta, open(os.path.join(OUT, "meta.json"), "w"), indent=1)
log("done")
