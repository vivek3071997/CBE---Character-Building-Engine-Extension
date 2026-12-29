"""Human base, rig, landmarks and rest-space attributes (MPFB assets are CC0)."""
import bpy, importlib, os
import numpy as np
from mathutils import Vector

MIX = "mixamorig:"
MOODS = {
    "neutral": {},
    "grit": {"eyebrows-left-down": .9, "eyebrows-right-down": .9, "eye-left-slit": .4, "eye-right-slit": .4, "mouth-compression": .7, "mouth-depression-retraction": .55, "nose-left-elevation": .4, "nose-right-elevation": .4},
    "shout": {"eyebrows-left-down": .8, "eyebrows-right-down": .8, "mouth-open": 0.75, "mouth-retraction": .35, "nose-left-dilatation": .8, "nose-right-dilatation": .8},
    "smirk": {"mouth-corner-puller": .75, "eyebrows-left-up": .45, "eye-right-slit": .3, "eye-left-slit": .2},
}


def mpfb(mod):
    for name in ("bl_ext.user_default.mpfb", "mpfb"):
        try:
            return importlib.import_module(f"{name}.services.{mod}")
        except ModuleNotFoundError:
            pass
    raise SystemExit("CBE: the MPFB extension is not installed in this Blender (see README, Setup).")


def group_mask(ob, names, thresh=0.5):
    idx = {ob.vertex_groups[n].index for n in names if n in ob.vertex_groups}
    out = np.zeros(len(ob.data.vertices), bool)
    for v in ob.data.vertices:
        out[v.index] = any(g.group in idx and g.weight >= thresh for g in v.groups)
    return out


def split(ob, mask, name):
    """Copy the masked vertices (and faces fully inside) of ob into a new object."""
    import bmesh
    new = ob.copy()
    new.data = ob.data.copy()
    new.name = name
    bpy.context.collection.objects.link(new)
    bm = bmesh.new()
    bm.from_mesh(new.data)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not mask[v.index]], context="VERTS")
    bm.to_mesh(new.data)
    bm.free()
    return new


def coords(ob):
    a = np.empty(len(ob.data.vertices) * 3, np.float32)
    ob.data.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


def weights(ob, names):
    """Share of the named bones in each vertex's total bone weight (the rig's weights do not always sum to 1)."""
    bones = {g.index for g in ob.vertex_groups if g.name.startswith(MIX)}
    idx = {ob.vertex_groups[n].index for n in names if n in ob.vertex_groups}
    out = []
    for v in ob.data.vertices:
        tot = sum(g.weight for g in v.groups if g.group in bones)
        out.append(sum(g.weight for g in v.groups if g.group in idx) / tot if tot > 1e-6 else 0.0)
    return np.array(out, np.float32)


def put_attr(ob, name, arr):
    a = ob.data.attributes.get(name) or ob.data.attributes.new(name, "FLOAT_VECTOR", "POINT")
    a.data.foreach_set("vector", np.asarray(arr, np.float32).ravel())


def along(co, pts):
    """Position along a polyline of joints: 0..1 on the first bone, 1..2 on the second, ..."""
    best, out = np.full(len(co), 1e9), np.zeros(len(co))
    for i in range(len(pts) - 1):
        a, b = np.array(pts[i]), np.array(pts[i + 1])
        t = np.clip((co - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
        d = np.linalg.norm(co - (a + t[:, None] * (b - a)), axis=1)
        m = d < best - 1e-6
        best[m], out[m] = d[m], i + t[m]
    return out


def flatten_ears(ob, head, P, H):
    me = ob.data
    co = coords(ob).copy()
    ear = head & (np.abs(co[:, 0]) > 0.0385 * H) & (co[:, 1] > P["Head"][1] - 0.012 * H) & (co[:, 2] > P["Head"][2] + 0.006 * H) & (co[:, 2] < P["Head"][2] + 0.075 * H)
    e = np.empty(len(me.edges) * 2, np.int64)
    me.edges.foreach_get("vertices", e)
    e = e.reshape(-1, 2)
    new = co.copy()
    for _ in range(220):
        acc, cnt = np.zeros_like(new), np.zeros(len(new))
        np.add.at(acc, e[:, 0], new[e[:, 1]]); np.add.at(acc, e[:, 1], new[e[:, 0]])
        np.add.at(cnt, e[:, 0], 1); np.add.at(cnt, e[:, 1], 1)
        new[ear] = (acc / np.maximum(cnt, 1)[:, None])[ear]
    d = (new - co).astype(np.float32)
    for kb in me.shape_keys.key_blocks if me.shape_keys else []:
        a = np.empty(len(co) * 3, np.float32)
        kb.data.foreach_get("co", a)
        kb.data.foreach_set("co", (a.reshape(-1, 3) + d).ravel())
    me.vertices.foreach_set("co", new.astype(np.float32).ravel())


def build(src):
    HS, TS = mpfb("humanservice").HumanService, mpfb("targetservice").TargetService
    loc = mpfb("locationservice").LocationService
    macro = TS.get_default_macro_info_dict()
    b = src["body"]
    for k in ("gender", "age", "muscle", "weight", "height", "proportions", "cupsize", "firmness"):
        if k in b:
            macro[k] = b[k]
    race = b["ancestry"]
    macro["race"] = {k: race.get(k, 0.0) for k in ("asian", "caucasian", "african")}
    ob = HS.create_human(macro_detail_dict=macro, feet_on_ground=True)
    root = loc.get_mpfb_data("targets")
    for t, w in b["targets"].items():
        TS.load_target(ob, os.path.join(root, *t.split("/")) + ".target.gz", weight=w, name=t.split("/")[-1])
    TS.bake_targets(ob)
    # sit the baked body on the floor again
    body0 = group_mask(ob, ["body"])
    dz = coords(ob)[body0][:, 2].min()
    for v in ob.data.vertices:
        v.co.z -= dz
    rig = HS.add_builtin_rig(ob, "mixamo")
    rig.name = "rig"

    # expressions become shape keys on the final mesh
    dom = max(macro["race"], key=macro["race"].get)
    units = os.path.join(root, "expression", "units", dom)
    if not ob.data.shape_keys:
        ob.shape_key_add(name="Basis")
    for mood, mix in MOODS.items():
        for unit in mix:
            if unit not in ob.data.shape_keys.key_blocks:
                TS.load_target(ob, os.path.join(units, unit + ".target.gz"), weight=0.0, name=unit)

    for m in list(ob.modifiers):
        if m.type == "MASK":
            ob.modifiers.remove(m)
    co = coords(ob)
    H = float(co[body0][:, 2].max())
    P = {bn.name.replace(MIX, ""): np.array(bn.head_local) for bn in rig.data.bones}
    T = {bn.name.replace(MIX, ""): np.array(bn.tail_local) for bn in rig.data.bones}

    # per-vertex coordinates used by the materials: position in units of body height, and distance along limbs
    limb = np.zeros((len(co), 3))
    for s in ("Left", "Right"):
        w = weights(ob, [g.name for g in ob.vertex_groups if g.name.startswith((MIX + s + "Arm", MIX + s + "ForeArm", MIX + s + "Hand"))])
        t = along(co, [P[s + "Arm"], P[s + "ForeArm"], P[s + "Hand"], T[s + "HandMiddle3"]])
        limb[:, 0] = np.where(w > 0.35, np.maximum(t, 0.001), limb[:, 0])
        w = weights(ob, [g.name for g in ob.vertex_groups if g.name.startswith(MIX + s) and any(x in g.name for x in ("UpLeg", "Leg", "Foot", "Toe"))])
        w = np.where((co[:, 2] < P["Hips"][2] * 0.75) & (np.sign(co[:, 0]) == (1 if s == "Left" else -1)) & (limb[:, 0] == 0), 1, w)
        t = along(co, [P[s + "UpLeg"], P[s + "Leg"], P[s + "Foot"], T[s + "ToeBase"]])
        limb[:, 1] = np.where(w > 0.5, t, limb[:, 1])
    limb[:, 2] = weights(ob, [MIX + "Head", MIX + "Neck"])
    put_attr(ob, "rest", co / H)
    put_attr(ob, "limb", limb)

    # under a cowl or helmet the ears are pressed flat, in every expression alike
    if src["mask"] in ("cowl", "helmet"):
        flatten_ears(ob, body0 & (limb[:, 2] > 0.8), P, H)
        co = coords(ob)
        put_attr(ob, "rest", co / H)
    eyes = group_mask(ob, ["helper-l-eye", "helper-r-eye"])
    lashes = group_mask(ob, [f"helper-{s}-eyelashes-{i}" for s in "lr" for i in (1, 2)])
    teeth = group_mask(ob, ["helper-upper-teeth", "helper-lower-teeth", "helper-tongue"])
    parts = {n: split(ob, m, n) for n, m in (("body", body0), ("eyes", eyes), ("lashes", lashes), ("teeth", teeth))}
    eye = co[group_mask(ob, ["helper-l-eye"])]
    J = {
        "H": H, "P": P, "T": T,
        "neck_z": P["Neck"][2] / H + 0.012, "neck_y": float(P["Neck"][1]) / H, "waist_z": P["Hips"][2] / H + 0.030, "hip_z": P["LeftUpLeg"][2] / H,
        "shoulder_x": abs(P["LeftArm"][0]) / H, "chest_top": P["LeftArm"][2] / H, "knee_x": abs(P["LeftLeg"][0]) / H,
        "pec_z": P["Spine2"][2] / H + 0.012,
    }
    up, low = co[group_mask(ob, ["helper-upper-teeth"])], co[group_mask(ob, ["helper-lower-teeth"])]
    mz = (float(up[:, 2].min()) + float(low[:, 2].max())) / 2
    headv = co[body0 & (limb[:, 2] > 0.9)]
    c = np.abs(headv[:, 0]) < 0.012 * H / 1.8
    J["face"] = {"eye": [abs(float(eye[:, 0].mean())) / H, float(eye[:, 1].min()) / H, float(eye[:, 2].mean()) / H],
                 "eye_r": float(eye[:, 0].max() - eye[:, 0].min()) / 2, "mouth": [0.0, float(up[:, 1].min()) / H, mz / H],
                 "chin": mz / H - 0.024,
                 "front": float(headv[:, 1].min()) / H, "back": float(headv[:, 1].max()) / H, "top": 1.0,
                 "half": float(np.abs(headv[:, 0]).max()) / H}
    bpy.data.objects.remove(ob)
    for p in parts.values():
        p.parent = rig
    return rig, parts, J


def set_mood(objs, mood):
    mix = MOODS[mood]
    for o in objs:
        if o.data.shape_keys:
            for k in o.data.shape_keys.key_blocks[1:]:
                k.value = mix.get(k.name, 0.0)
