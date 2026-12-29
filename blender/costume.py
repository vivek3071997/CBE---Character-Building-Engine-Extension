"""Costume geometry: armour grown from the body surface (so it always fits), helmet, emblem, hair and cape."""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix
from body import MIX, coords, weights, put_attr
import shade


def attr(ob, name):
    a = np.empty(len(ob.data.vertices) * 3, np.float32)
    ob.data.attributes[name].data.foreach_get("vector", a)
    return a.reshape(-1, 3)


def drop_keys(ob):
    if ob.data.shape_keys:
        ob.shape_key_clear()


def copy(ob, name):
    n = ob.copy()
    n.data = ob.data.copy()
    n.name = name
    bpy.context.collection.objects.link(n)
    drop_keys(n)
    for m in list(n.modifiers):
        if m.type != "ARMATURE":
            n.modifiers.remove(m)
    return n


def smooth(ob, mask=None, steps=6, fac=0.5):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    for _ in range(steps):
        vs = [v for v in bm.verts if (mask is None or mask[v.index]) and not v.is_boundary]
        bmesh.ops.smooth_vert(bm, verts=vs, factor=fac, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.to_mesh(ob.data)
    bm.free()


def shell(body, name, keep, cuts, mat, offset, thick, smoothing=6, bevel=0.0025, sub=2, planes_side=None):
    """Extract a region of the body, trim it with exact planes, push it off the skin and give it thickness.
    keep(rest, limb) -> bool mask; cuts: [(point, normal)] removes everything on the normal side."""
    ob = copy(body, name)
    mask = keep(attr(ob, "rest"), attr(ob, "limb"))
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not mask[v.index]], context="VERTS")
    for pt, no in cuts:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=Vector(pt), plane_no=Vector(no), clear_outer=True, dist=0.0004)
    # keep only the largest pieces (trimming can leave crumbs)
    left, islands = set(bm.verts), []
    while left:
        st = [left.pop()]
        isl = set(st)
        while st:
            for e in st.pop().link_edges:
                for v in e.verts:
                    if v in left:
                        left.remove(v); isl.add(v); st.append(v)
        islands.append(isl)
    big = max(map(len, islands), default=0)
    bmesh.ops.delete(bm, geom=[v for i in islands if len(i) < big * 0.3 for v in i], context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()
    if not len(ob.data.vertices):
        raise SystemExit(f"CBE: armour part {name} came out empty for this body.")
    smooth(ob, steps=smoothing)
    ob.data.update()
    n = np.empty(len(ob.data.vertices) * 3, np.float32)
    ob.data.vertices.foreach_get("normal", n)
    co = coords(ob) + n.reshape(-1, 3) * offset
    if smoothing:       # smoothing sinks convex areas: lift every point back clear of the skin
        t = skin(body)
        for _ in range(2):
            for i, p in enumerate(co):
                q, qn, _, _ = t.find_nearest(Vector(p))
                d = (Vector(p) - q).dot(qn)
                if d < offset:
                    co[i] = p + np.array(qn) * (offset - d)
    ob.data.vertices.foreach_set("co", co.astype(np.float32).ravel())
    arm = ob.modifiers[0]
    if sub:
        m = ob.modifiers.new("sub", "SUBSURF"); m.levels = 1; m.render_levels = sub; m.boundary_smooth = "PRESERVE_CORNERS"
    m = ob.modifiers.new("solid", "SOLIDIFY"); m.thickness = thick; m.offset = 1.0; m.use_even_offset = False; m.use_rim = True
    if bevel:
        m = ob.modifiers.new("bevel", "BEVEL"); m.width = bevel; m.segments = 2; m.limit_method = "ANGLE"; m.angle_limit = math.radians(55)
    finish(ob, mat)
    return ob


_skin = {}


def skin(body):
    from mathutils.bvhtree import BVHTree
    if body.name not in _skin:
        bm = bmesh.new(); bm.from_mesh(body.data); _skin[body.name] = BVHTree.FromBMesh(bm); bm.free()
    return _skin[body.name]


def torso_only(ob, bone):
    """Torso plates ignore the arms, so raising an arm never warps the plate."""
    for g in list(ob.vertex_groups):
        if any(x in g.name for x in ("Arm", "Shoulder", "Hand", "Head", "Neck")):
            ob.vertex_groups.remove(g)
    g = ob.vertex_groups.get(MIX + bone) or ob.vertex_groups.new(name=MIX + bone)
    g.add(list(range(len(ob.data.vertices))), 0.4, "ADD")


def finish(ob, mat):
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    for p in ob.data.polygons:
        p.use_smooth, p.material_index = True, 0


def rigid(ob, rig, bones):
    """Weight a whole part to a few bones, so hard plates do not bend."""
    ob.vertex_groups.clear()
    idx = list(range(len(ob.data.vertices)))
    for b, w in bones.items():
        ob.vertex_groups.new(name=MIX + b).add(idx, w, "REPLACE")
    ob.parent = rig
    if not any(m.type == "ARMATURE" for m in ob.modifiers):
        m = ob.modifiers.new("arm", "ARMATURE"); m.object = rig
        while ob.modifiers[0] != m:
            bpy.ops.object.modifier_move_up({"object": ob}, modifier=m.name) if False else ob.modifiers.move(len(ob.modifiers) - 1, 0)


def transfer(ob, body, rig):
    """Copy skin weights from the nearest body vertex."""
    from mathutils.kdtree import KDTree
    bv = body.data.vertices
    kd = KDTree(len(bv))
    for v in bv:
        kd.insert(v.co, v.index)
    kd.balance()
    names = {g.index: g.name for g in body.vertex_groups}
    for v in ob.data.vertices:
        for g in bv[kd.find(v.co)[1]].groups:
            n = names[g.group]
            if n.startswith(MIX) and g.weight > 0.01:
                (ob.vertex_groups.get(n) or ob.vertex_groups.new(name=n)).add([v.index], g.weight, "REPLACE")
    ob.parent = rig
    m = ob.modifiers.new("arm", "ARMATURE"); m.object = rig
    ob.modifiers.move(len(ob.modifiers) - 1, 0)


def mesh(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def dome(name, center, axis, up, radii, arc, mat, thick, rows=8, cols=16):
    """A plate cut from an ellipsoid: axis points out of the plate, up is its long direction."""
    a, u = Vector(axis).normalized(), Vector(up).normalized()
    u = (u - a * u.dot(a)).normalized()
    s = a.cross(u)
    vs, fs = [], []
    for i in range(rows + 1):
        th = arc[0] + (arc[1] - arc[0]) * i / rows
        for j in range(cols + 1):
            ph = -arc[2] + 2 * arc[2] * j / cols
            d = a * (math.cos(th) * math.cos(ph)) * radii[0] + s * (math.cos(th) * math.sin(ph)) * radii[1] + u * math.sin(th) * radii[2]
            vs.append(Vector(center) + d)
    w = cols + 1
    for i in range(rows):
        for j in range(cols):
            fs.append((i * w + j, i * w + j + 1, (i + 1) * w + j + 1, (i + 1) * w + j))
    ob = mesh(name, vs, fs)
    m = ob.modifiers.new("solid", "SOLIDIFY"); m.thickness = thick; m.offset = 0
    m = ob.modifiers.new("bevel", "BEVEL"); m.width = 0.003; m.segments = 2
    m = ob.modifiers.new("sub", "SUBSURF"); m.levels = 1; m.render_levels = 2
    finish(ob, mat)
    return ob


def boot(body, rig, J, s, sg, mat, k, start):
    """One stretchy boot: the calf and a closed toe fused into a single skin."""
    H, kn, ank = J["H"], J["P"][s + "Leg"], J["P"][s + "Foot"]
    top = kn + (ank - kn) * start
    co, l = coords(body), attr(body, "limb")
    # sample along the edges too: a long calf has too few vertices for an unbroken stack of slices
    e = np.empty(len(body.data.edges) * 2, np.int64); body.data.edges.foreach_get("vertices", e); e = e.reshape(-1, 2)
    e = e[(co[e, 2] < kn[2] + 0.1 * k).all(1)]
    skin, tag = co, l
    co = np.concatenate([co] + [co[e[:, 0]] * (1 - t) + co[e[:, 1]] * t for t in (.2, .4, .6, .8)])
    l = np.concatenate([l] + [np.maximum(l[e[:, 0]], l[e[:, 1]])] * 4)
    side = (co[:, 0] * sg > 0) & (l[:, 0] < 0.02)
    def hull(pts, bm):
        t = bmesh.new()
        for p in pts: t.verts.new(p)
        r = bmesh.ops.convex_hull(t, input=t.verts[:])
        bmesh.ops.delete(t, geom=[g for g in r["geom_interior"] if isinstance(g, bmesh.types.BMVert)], context="VERTS")
        me = bpy.data.meshes.new("t"); t.to_mesh(me); t.free(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    bm = bmesh.new()
    hull(co[side & (co[:, 2] < ank[2] + 0.012 * k)], bm)
    z = ank[2] - 0.01 * k                       # the shaft: a stack of overlapping convex slices follows the calf
    step = 0.022 * k
    while z < top[2] + 0.05 * k:
        sl = co[side & (co[:, 2] > z - step * 1.1) & (co[:, 2] < z + step * 1.9)]
        if len(sl) > 8: hull(sl, bm)
        z += step
    me = bpy.data.meshes.new(s + "boot"); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(s + "boot", me); bpy.context.collection.objects.link(ob)
    m = ob.modifiers.new("re", "REMESH"); m.mode = "VOXEL"; m.voxel_size = 0.007 * k
    m = ob.modifiers.new("sm", "SMOOTH"); m.iterations = 9
    m = ob.modifiers.new("dp", "DISPLACE"); m.strength, m.mid_level = 0.009 * k, 0
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    ob.modifiers.clear(); ob.data = me
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=Vector(top), plane_no=Vector((0, 0.40, 1)), clear_outer=True)
    for v in bm.verts:                           # flat sole, slightly flared cuff
        v.co.z = max(v.co.z, 0.0)
        f = max(0.0, 1 - (top[2] - v.co.z) / (0.05 * k))
        c = Vector(kn + (ank - kn) * ((kn[2] - v.co.z) / (kn[2] - ank[2])))
        if v.co.z > ank[2] + 0.1 * k: v.co += (v.co - c).normalized() * 0.006 * k * f
    bm.to_mesh(me); bm.free()
    finish(ob, mat); rest_attr(ob, H)
    transfer(ob, body, rig)
    from mathutils.kdtree import KDTree
    kd = KDTree(len(skin))
    for i, c in enumerate(skin): kd.insert(c, i)
    kd.balance()
    put_attr(ob, "limb", [tag[kd.find(v.co)[1]] for v in me.vertices])
    m = ob.modifiers.new("solid", "SOLIDIFY"); m.thickness, m.offset = 0.004 * k, -1
    return ob


def rest_attr(ob, H):
    put_attr(ob, "rest", coords(ob) / H)


def armour(src, rig, body, J, mats):
    H, P, T = J["H"], J["P"], J["T"]
    k = H / 1.88
    out = []
    for a in src["armour"]:
        part, mat, t = a["part"], mats[a["material"]], a["thickness"] * k
        if part == "chest":
            sx = J["shoulder_x"] * H * 0.80
            z0, z1 = (J["pec_z"] - 0.055) * H, (J["chest_top"] + 0.012) * H
            ob = shell(body, "chest", lambda r, l: (l[:, 0] < 0.6) & (l[:, 2] < 0.5) & (r[:, 2] > J["waist_z"]) & (np.abs(r[:, 0]) < J["shoulder_x"] * 1.1),
                       [((0, 0, z1), (0.0, 0.35, 1)), ((0, 0, z0), (0.45, 0, -1)), ((0, 0, z0), (-0.45, 0, -1)),
                        ((sx, 0, z1), (1, 0, 0.25)), ((-sx, 0, z1), (-1, 0, 0.25))], mat, 0.009 * k, t, 22)
            torso_only(ob, "Spine2")
            out.append(ob)
        elif part == "abs":
            zt, zb = (J["pec_z"] - 0.062) * H, (J["waist_z"] + 0.012) * H
            n = 3
            for i in range(n):
                hi, lo = zt + (zb - zt) * i / n, zt + (zb - zt) * (i + 0.88) / n
                out.append(shell(body, f"abs{i}", lambda r, l: (l[:, 0] < 0.02) & (r[:, 2] > 0.5) & (r[:, 2] < 0.85),
                                 [((0, 0, hi), (0, 0, 1)), ((0, 0, lo), (0, 0, -1))], mat, (0.004 + 0.001 * i) * k, t, 10))
                torso_only(out[-1], "Spine")
        elif part == "belt":
            z = J["waist_z"] * H
            tilt = 0.12
            ob = shell(body, "belt", lambda r, l: (l[:, 0] < 0.02) & (np.abs(r[:, 2] - J["waist_z"]) < 0.08),
                       [((0, 0, z + 0.022 * k), (0, tilt, 1)), ((0, 0, z - 0.022 * k), (0, -tilt, -1))], mat, 0.007 * k, t, 12)
            torso_only(ob, "Hips")
            out.append(ob)
            bc = coords(ob)
            y = bc[np.abs(bc[:, 0]) < 0.03 * k][:, 1].min()
            bk = dome("buckle", (0, y + 0.012 * k, z - 0.002), (0, -1, 0), (0, 0, 1), (0.026 * k, 0.045 * k, 0.034 * k), (-1.0, 1.0, 1.0), mats[a.get("detail") or a["material"]], t)
            rest_attr(bk, H); rigid(bk, rig, {"Hips": 0.5, "Spine": 0.5}); out.append(bk)
        for s, sg in (("Left", 1), ("Right", -1)):
            sh, el, wr = P[s + "Arm"], P[s + "ForeArm"], P[s + "Hand"]
            hp, kn, an = P[s + "UpLeg"], P[s + "Leg"], P[s + "Foot"]
            side = lambda r: r[:, 0] * sg > 0
            if part == "bracers":
                d = wr - el
                out.append(shell(body, s + "bracer", lambda r, l: side(r) & (l[:, 0] > 1.05) & (l[:, 0] < 2.2),
                                 [(el + d * 0.24, tuple(-d)), (el + d * 0.93, tuple(d))], mat, 0.007 * k, t, 8))
            elif part == "gloves":
                d = wr - el
                ob = shell(body, s + "glove", lambda r, l: side(r) & (l[:, 0] > 1.3), [(el + d * a.get("from", 0.62), tuple(-d))], mat, 0.0018 * k, 0.002 * k, 0, 0.0006, 2)
                out.append(ob)
            elif part == "boots":
                out.append(boot(body, rig, J, s, sg, mat, k, a.get("from", 0.30)))
            elif part == "shins":
                d = an - kn
                f = lambda r, l: side(r) & (l[:, 1] > 0.85) & (l[:, 1] < 1.95)
                cx = (kn + an) / 2
                out.append(shell(body, s + "shin", f, [(kn + d * 0.10, (0, -0.35, 1)), (kn + d * 0.84, (0, 0, -1)), (cx + np.array([0, 0.012 * k, 0]), (0, 1, 0))], mat, 0.010 * k, t, 10))
            elif part == "thighs":
                d = kn - hp
                f = lambda r, l: side(r) & (l[:, 1] > 0.2) & (l[:, 1] < 0.95)
                out.append(shell(body, s + "thigh", f, [(hp + d * 0.36, (sg * -0.35, 0, 1)), (hp + d * 0.84, (0, -0.25, -1)), ((hp + kn) / 2 + np.array([0, 0.01, 0]), (-sg * 0.7, 1, 0))], mat, 0.008 * k, t, 10))
            elif part == "knees":
                ob = dome(s + "knee", kn + np.array([0, -0.022 * k, 0.0]), (0, -1, 0.05), (0, 0, 1), (0.062 * k, 0.062 * k, 0.078 * k), (-0.95, 0.95, 1.0), mat, t)
                rest_attr(ob, H); rigid(ob, rig, {s + "UpLeg": 0.5, s + "Leg": 0.5}); out.append(ob)
            elif part == "pauldrons":
                size = a["size"]
                ax = Vector((sg * 0.80, -0.06, 0.60)).normalized()
                dn = Vector((sg * 0.60, 0, -0.80))
                for i in range(a["plates"]):   # overlapping plates, largest on top
                    c = Vector(sh) + Vector((sg * 0.004, 0.008, 0.002)) * k + dn * (0.040 * i * k * size)
                    r = (1 - 0.10 * i) * size * k
                    ob = dome(f"{s}pauldron{i}", c, ax, -dn, (0.098 * r, 0.112 * r, 0.110 * r), (-0.75, 0.95, 1.15), mats[(a.get("detail") if i % 2 else None) or a["material"]], t * 1.2)
                    rest_attr(ob, H); rigid(ob, rig, {s + "Shoulder": 0.45 - 0.2 * min(i, 2), s + "Arm": 0.55 + 0.2 * min(i, 2)}); out.append(ob)
            elif part == "fins":
                d = Vector(wr - el)
                base = Vector(el) + d * 0.62
                back = (Vector(el - wr).normalized() + Vector((sg * 0.9, 0.7, 0.3))).normalized()
                for i in range(3):
                    b0, b1 = base - d * (0.16 * i), base - d * (0.16 * i + 0.13)
                    outw = Vector((sg * 0.75, 0.62, 0.2)).normalized()
                    tip = b1 + outw * 0.095 * k - d.normalized() * 0.055 * k
                    ob = mesh(f"{s}fin{i}", [b0 + outw * 0.02 * k, b1 + outw * 0.02 * k, tip], [(0, 1, 2)])
                    m = ob.modifiers.new("solid", "SOLIDIFY"); m.thickness = 0.006 * k; m.offset = 0
                    m = ob.modifiers.new("bevel", "BEVEL"); m.width = 0.0018
                    finish(ob, mat); rest_attr(ob, H); rigid(ob, rig, {s + "ForeArm": 1.0}); out.append(ob)
    return out


def head_shell(src, rig, body, J, mats):
    """A cowl keeps the skull shape without ears; a helmet is a smooth hard shell with a visor."""
    kind = src["mask"]
    if kind not in ("cowl", "helmet"):
        return []
    H, f = J["H"], J["face"]
    k = H / 1.88
    ob = copy(body, "helmet" if kind == "helmet" else "cowl")
    r = attr(ob, "rest")
    l = attr(ob, "limb")
    mask = (l[:, 2] > 0.35) & (r[:, 2] > f["chin"] - 0.004)
    pts = coords(ob)[mask]
    pts = pts[(np.abs(pts[:, 0]) < 0.0405 * H)]      # leave the ears out of the hull
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p)
    res = bmesh.ops.convex_hull(bm, input=bm.verts[:])
    bmesh.ops.delete(bm, geom=[g for g in res["geom_interior"] if isinstance(g, bmesh.types.BMVert)], context="VERTS")
    bpy.data.objects.remove(ob)
    me = bpy.data.meshes.new(kind)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(kind, me)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    m = ob.modifiers.new("re", "REMESH"); m.mode = "VOXEL"; m.voxel_size = 0.0045 * k
    m = ob.modifiers.new("sm", "SMOOTH"); m.factor = 0.5; m.iterations = 18 if kind == "helmet" else 8
    dg = bpy.context.evaluated_depsgraph_get()
    me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.clear()
    ob.data = me2
    n = np.empty(len(me2.vertices) * 3, np.float32)
    me2.vertices.foreach_get("normal", n)
    co = coords(ob) + n.reshape(-1, 3) * (0.016 if kind == "helmet" else 0.0065) * k
    me2.vertices.foreach_set("co", co.ravel())
    ez, fy, cz = f["eye"][2] * H, f["front"] * H, f["chin"] * H
    x, y, z = co.T
    if kind == "cowl":
        from mathutils.bvhtree import BVHTree
        t = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
        nn = n.reshape(-1, 3)
        for i, p in enumerate(co):
            w = min(1.0, max(0.0, (ez - 0.004 * k - p[2]) / (0.040 * k)))
            if w > 0:
                q, qn, _, _ = t.find_nearest(Vector(p))
                w = w * w * (3 - 2 * w)
                co[i] = p * (1 - w) + np.array(q + qn * 0.0055 * k) * w
        me2.vertices.foreach_set("co", co.astype(np.float32).ravel())
    if kind == "helmet":
        style = src["helmet"]["style"]
        # visor and crest are sculpted into the shell so highlights follow them
        if src["helmet"]["crest"] > 0:
            c = np.exp(-(x / (0.0085 * k)) ** 2) * np.clip((z - ez - 0.02 * k) / (0.05 * k), 0, 1)
            co += n.reshape(-1, 3) * (c * 0.030 * src["helmet"]["crest"] * k)[:, None]
        jaw = np.clip((ez - 0.045 * k - z) / (0.05 * k), 0, 1) * (y < fy + 0.075 * k)
        co[:, 1] -= jaw * 0.010 * k
        me2.vertices.foreach_set("co", co.ravel())
    ob.data.update()
    if kind == "helmet":
        smooth(ob, steps=5)
        co = coords(ob)
    put_attr(ob, "rest", co / H)
    m = ob.modifiers.new("sub", "SUBSURF"); m.levels = 0; m.render_levels = 1
    mat = shade.headgear(src, J, kind)
    finish(ob, mat)
    rigid(ob, rig, {"Head": 1.0})
    out = [ob]
    if kind == "cowl":        # open the lower face with exact cuts
        bm = bmesh.new(); bm.from_mesh(ob.data)
        top = ez - 0.021 * k
        geom = lambda: bm.verts[:] + bm.edges[:] + bm.faces[:]
        cx, cy = 0.047 * k, fy + 0.052 * k       # cheek line: sweeps back from the nose to the jaw corner
        planes = [((0, fy, top), (0.55, -0.18, 1)), ((0, fy, top), (-0.55, -0.18, 1)), ((cx, cy, ez - 0.055 * k), (1, 0.75, 0.55)), ((-cx, cy, ez - 0.055 * k), (-1, 0.75, 0.55))]
        for p, no in planes:
            bmesh.ops.bisect_plane(bm, geom=geom(), plane_co=Vector(p), plane_no=Vector(no), dist=0.0003)
        def inside(c):
            return all((c - Vector(p)).dot(Vector(no)) < 0 for p, no in planes) and c.y < fy + 0.115 * k
        bmesh.ops.delete(bm, geom=[fc for fc in bm.faces if inside(fc.calc_center_median())], context="FACES")
        bm.to_mesh(ob.data); bm.free()
        m = ob.modifiers.new("solid", "SOLIDIFY"); m.thickness = 0.004 * k; m.offset = 0
        for p in ob.data.polygons:
            p.use_smooth = True
        if src["ears"] > 0:
            for sg in (1, -1):
                b = Vector((sg * 0.058 * k, fy + 0.095 * k, ez + 0.055 * k))
                h = 0.075 * src["ears"] * k
                vs = [b + Vector((0, -0.020, -.02)) * k, b + Vector((sg * 0.010, 0.018, -.02)) * k, b + Vector((-sg * 0.026, 0.006, 0.0)) * k, b + Vector((sg * 0.006, 0.012, 0)) * k + Vector((0, 0, h))]
                e = mesh("ear", vs, [(0, 1, 3), (1, 2, 3), (2, 0, 3), (0, 2, 1)])
                m = e.modifiers.new("b", "BEVEL"); m.width = 0.003 * k; m.segments = 3
                finish(e, mat); rest_attr(e, H); rigid(e, rig, {"Head": 1.0}); out.append(e)
    return out


SHAPES = {
    "chevron": [(-1, .55), (0, -.25), (1, .55), (1, .05), (0, -.85), (-1, .05)],
    "diamond": [(0, 1), (.62, 0), (0, -1), (-.62, 0)],
    "bolt": [(.15, 1), (-.62, -.12), (-.08, -.12), (-.30, -1), (.62, .22), (.06, .22), (.45, 1)],
    "star": [(math.sin(i * math.pi / 5) * (1 if i % 2 == 0 else .42), math.cos(i * math.pi / 5) * (1 if i % 2 == 0 else .42)) for i in range(10)],
    "ring": [(math.sin(i * math.pi / 16), math.cos(i * math.pi / 16)) for i in range(32)],
    "wing": [(0, -.75), (.22, -.1), (1.35, .55), (.55, .42), (.2, .28), (0, .6), (-.2, .28), (-.55, .42), (-1.35, .55), (-.22, -.1)],
}


def emblem(src, rig, body, J, mats, over):
    e = src["emblem"]
    if e["shape"] == "none":
        return []
    from mathutils.bvhtree import BVHTree
    H = J["H"]
    r = e["size"] * H
    cz = (J["pec_z"] + 0.012 + e["raise"]) * H
    pts = SHAPES[e["shape"]]
    bm = bmesh.new()
    f = bm.faces.new([bm.verts.new((x * r, 0, z * r)) for x, z in pts])
    if e["shape"] == "ring":
        bmesh.ops.inset_region(bm, faces=[f], thickness=0.30 * r)
        bmesh.ops.delete(bm, geom=[f], context="FACES_ONLY")
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    for _ in range(4):
        long = [ed for ed in bm.edges if ed.calc_length() > 0.007]
        if not long:
            break
        bmesh.ops.subdivide_edges(bm, edges=long, cuts=1, use_grid_fill=False)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
    # lay it on whatever is outermost on the chest: the suit or the chest plate
    dg = bpy.context.evaluated_depsgraph_get()
    trees = [BVHTree.FromObject(o, dg) for o in over]
    for v in bm.verts:
        hits = [t.ray_cast(Vector((v.co.x, -2, v.co.z + cz)), Vector((0, 1, 0)))[0] for t in trees]
        ys = [h.y for h in hits if h]
        v.co = Vector((v.co.x, (min(ys) if ys else 0) - 0.0015, v.co.z + cz))
    for _ in range(25):
        bmesh.ops.smooth_vert(bm, verts=bm.verts[:], factor=0.5, use_axis_y=True)
    lift = 0.0
    for v in bm.verts:      # smoothing may sink the plate: raise it clear of the chest again
        ys = [h.y for h in (t.ray_cast(Vector((v.co.x, -2, v.co.z)), Vector((0, 1, 0)))[0] for t in trees) if h]
        lift = max(lift, v.co.y - min(ys)) if ys else lift
    for v in bm.verts:
        v.co.y -= lift * 0.7
    if bm.faces and sum((fc.normal.y for fc in bm.faces)) > 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    if sum(fc.normal.y for fc in bm.faces) > 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    ext = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])["geom"]
    for v in ext:
        if isinstance(v, bmesh.types.BMVert):
            v.co.y -= 0.007 * H / 1.88
    for ed in bm.edges:
        ed.smooth = len(ed.link_faces) == 2 and ed.calc_face_angle(0) < 0.8
    me = bpy.data.meshes.new("emblem"); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new("emblem", me)
    bpy.context.collection.objects.link(ob)
    finish(ob, mats[e["material"]])
    rest_attr(ob, H)
    rigid(ob, rig, {"Spine2": 1.0})
    return [ob]


def skull(body, J, name, grow, voxel=0.006, it=8):
    """A smooth closed shell around the head, without ears."""
    H, f = J["H"], J["face"]; k = H / 1.88
    r, l = attr(body, "rest"), attr(body, "limb")
    p = coords(body)[(l[:, 2] > 0.6) & (r[:, 2] > f["chin"] + 0.02) & (np.abs(r[:, 0]) < 0.0405)]
    bm = bmesh.new()
    for q in p: bm.verts.new(q)
    res = bmesh.ops.convex_hull(bm, input=bm.verts[:])
    bmesh.ops.delete(bm, geom=[g for g in res["geom_interior"] if isinstance(g, bmesh.types.BMVert)], context="VERTS")
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    m = ob.modifiers.new("re", "REMESH"); m.mode = "VOXEL"; m.voxel_size = voxel * k
    m = ob.modifiers.new("sm", "SMOOTH"); m.iterations = it
    m = ob.modifiers.new("dp", "DISPLACE"); m.strength, m.mid_level = grow * k, 0
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    ob.modifiers.clear(); ob.data = me
    return ob


def hair(src, rig, body, J):
    """Comic hair is one inked shape with sculpted locks, not strands."""
    h, out = src["hair"], []
    if src["mask"] in ("cowl", "helmet"):
        return out
    from mathutils import noise
    H, f = J["H"], J["face"]; k = H / 1.88
    ez, fy = f["eye"][2] * H, f["front"] * H
    if h["style"] != "none":
        st = h["style"]
        ob = skull(body, J, "hair", {"buzz": 0.003, "short": 0.010, "swept": 0.012, "afro": 0.030, "curly": 0.019, "bob": 0.013, "long": 0.011,
                                      "ponytail": 0.006, "bun": 0.006, "mohawk": 0.003}[st])
        co = coords(ob).copy()
        n = np.empty(len(co) * 3, np.float32); ob.data.vertices.foreach_get("normal", n); n = n.reshape(-1, 3)
        dep = (co[:, 1] - fy) / ((f["back"] - f["front"]) * H)
        line = np.where(dep < 0.40, ez + (0.066 - np.clip(dep - 0.18, 0, 1) * 0.13) * k, ez + (0.022 - (dep - 0.40) * 0.13) * k)
        if st in ("bob", "long", "curly"):     # the sides and back come down over the ears to the jaw
            low = ez - {"bob": 0.062, "long": 0.050, "curly": 0.040}[st] * k
            line = np.where(dep < 0.30, line, np.minimum(line, low + np.clip(0.42 - dep, 0, 1) * 0.5 * k))
        up = np.clip((co[:, 2] - line) / (0.05 * k), 0, 1)
        for i, p in enumerate(co):
            v = Vector(p) / k
            if st == "afro":
                d = 0.022 * noise.noise(v * 16) + 0.012 * noise.noise(v * 38) + 0.018 * up[i]
            elif st == "curly":     # tight curls: two scales of noise, a little volume on top
                d = 0.010 * noise.noise(v * 30) + 0.006 * noise.noise(v * 70) + 0.010 * up[i]
            elif st in ("bob", "long"):     # smooth locks falling down
                d = 0.006 * noise.noise(Vector((v.x * 44, v.y * 12, v.z * 4))) + 0.006 * up[i]
            elif st in ("ponytail", "bun"):     # pulled back flat
                d = 0.0025 * noise.noise(Vector((v.x * 50, v.y * 6, v.z * 40)))
            elif st == "mohawk":    # a raised crest along the middle of a shaved head
                d = 0.055 * up[i] * max(0.0, 1 - abs(v.x) / 0.016) ** 0.6 * (dep[i] < 1.05)
            elif st == "swept":     # locks run front to back, with a raised quiff
                d = 0.013 * noise.noise(Vector((v.x * 46, v.y * 7, v.z * 7))) + 0.040 * up[i] * max(0, 1 - max(dep[i], 0) * 1.9) + 0.006 * up[i]
            else:
                d = 0.005 * noise.noise(Vector((v.x * 40, v.y * 10, v.z * 12))) * (st == "short") + (0.010 * up[i] if st == "short" else 0)
            co[i] = p + n[i] * d * k
        ob.data.vertices.foreach_set("co", co.astype(np.float32).ravel())
        bm = bmesh.new(); bm.from_mesh(ob.data); bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.nonzero(up <= 0)[0]], context="VERTS")
        bm.to_mesh(ob.data); bm.free()
        g = shade.Graph("hair"); g.set("Base Color", shade.srgb(h["color"])); g.set("Roughness", 0.4)
        finish(ob, g.mat); rest_attr(ob, H); rigid(ob, rig, {"Head": 1.0})
        m = ob.modifiers.new("solid", "SOLIDIFY"); m.thickness, m.offset = 0.006 * k, -1
        out.append(ob)
        import wear
        if st == "long": out.append(wear.long_fall(src, rig, body, J, g.mat))
        if st == "ponytail": out += wear.ponytail(src, rig, J, g.mat)
        if st == "bun": out += wear.bun(src, rig, J, g.mat)
    if src["headband"]:
        ob = skull(body, J, "headband", 0.0065 if h["style"] in ("none", "buzz") else 0.0075, 0.005)
        bm = bmesh.new(); bm.from_mesh(ob.data)
        for z, s in ((0.056, 1), (0.031, -1)):
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=Vector((0, fy, ez + z * k)), plane_no=Vector((0, s * 0.16, s)), clear_outer=True)
        bm.to_mesh(ob.data); bm.free()
        finish(ob, shade.plain("headband", src["materials"][src["headband"]])); rest_attr(ob, H); rigid(ob, rig, {"Head": 1.0})
        m = ob.modifiers.new("solid", "SOLIDIFY"); m.thickness, m.offset = 0.004 * k, 1
        out.append(ob)
    return out


def collar(src, rig, body, J, mat):
    """The rolled scarf a cape hangs from."""
    H, P = J["H"], J["P"]; k = H / 1.88
    from mathutils import noise
    vs, fs, n, m = [], [], 44, 12
    for i in range(n):
        a = 2 * math.pi * i / n
        fr = (1 - math.cos(a)) / 2                      # 0 at the nape, 1 at the throat
        c = Vector((math.sin(a) * 0.088, P["Neck"][1] / k + 0.022 + math.cos(a) * 0.074, P["Neck"][2] / k - 0.004 - 0.060 * fr ** 1.6))
        out = Vector((math.sin(a), math.cos(a), 0.25)).normalized()
        for j in range(m):
            b = 2 * math.pi * j / m
            r = (0.021 + 0.008 * fr) * (1 + 0.45 * noise.noise(Vector((a * 2.2, b * 1.3, 3)))) * (1 + 0.16 * math.sin(3 * b + a * 2))
            vs.append((c + out * math.cos(b) * r * 1.15 + Vector((0, 0, 1)) * math.sin(b) * r) * k)
    for i in range(n):
        for j in range(m):
            fs.append((i * m + j, ((i + 1) % n) * m + j, ((i + 1) % n) * m + (j + 1) % m, i * m + (j + 1) % m))
    ob = mesh("collar", vs, fs)
    finish(ob, mat); rest_attr(ob, H); rigid(ob, rig, {"Spine2": 0.8, "Neck": 0.2})
    md = ob.modifiers.new("sub", "SUBSURF"); md.levels, md.render_levels = 0, 1
    ob.data.update()
    return ob


def cape(src, rig, body, J):
    c = src["cape"]
    if not c["enabled"]:
        return None
    H, P = J["H"], J["P"]
    k = H / 1.88
    cols, rows = 26, 34
    sx = J["shoulder_x"] * H * 0.98 * c["width"]
    L = c["length"] * H
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    tree = BVHTree.FromObject(body, dg)
    ztop = (J["chest_top"] + 0.030) * H
    vs, prev_y = [], [-1.0] * (cols + 1)
    for i in range(rows + 1):
        t = i / rows
        for j in range(cols + 1):
            u = 2 * j / cols - 1
            wid = sx * (1 + (c["flare"] - 1) * t)
            z = ztop - 0.030 * abs(u) ** 2 * k * (1 - t) - L * t
            x = u * wid
            top = tree.ray_cast(Vector((max(abs(x), 0.072 * k), P["LeftArm"][1] + 0.022 * k, 3)), Vector((0, 0, -1)))[0]
            zt = (top.z if top else ztop) + 0.010 * k      # the ridge of the shoulders at this width
            if i == 0:
                hit = tree.ray_cast(Vector((x, 2, zt)), Vector((0, -1, 0)))[0]
                near = max(0.0, 1 - abs(x) / (0.072 * k))
                vs.append((x, (P["LeftArm"][1] + 0.022 * k) * (1 - near) + ((hit.y if hit else 0) + 0.012 * k) * near if hit else P["LeftArm"][1] + 0.022 * k, zt))
                continue
            z = zt - 0.012 * k - L * t * (1 - 0.07 * abs(u) ** 6)      # rounded lower corners
            hit = tree.ray_cast(Vector((min(max(x, -sx * .9), sx * .9), 2, max(z, 0.62 * H))), Vector((0, -1, 0)))[0]
            back = max((hit.y if hit else 0.05) + 0.024 * k, prev_y[j] - 0.004)
            prev_y[j] = back
            y = back + 0.05 * t + math.sin(u * math.pi * 3.5) * 0.020 * t * k   # starting folds
            vs.append((x, y, z))
    w = cols + 1
    fs = [(i * w + j, (i + 1) * w + j, (i + 1) * w + j + 1, i * w + j + 1) for i in range(rows) for j in range(cols)]
    ob = mesh("cape", vs, fs)
    transfer(ob, body, rig)
    # the collar follows the torso, not the arms
    for g in list(ob.vertex_groups):
        if "Arm" in g.name or "Head" in g.name:
            ob.vertex_groups.remove(g)
    sp = ob.vertex_groups.get(MIX + "Spine2") or ob.vertex_groups.new(name=MIX + "Spine2")
    sp.add(list(range(len(ob.data.vertices))), 0.6, "ADD")
    pin = ob.vertex_groups.new(name="pin")
    pin.add(list(range(w)), 1.0, "REPLACE")
    pin.add(list(range(w, 2 * w)), 0.6, "REPLACE")
    put_attr(ob, "rest", [((j % w) / cols, (j // w) / rows, 0) for j in range(len(vs))])
    m = src["materials"][c["material"]]
    g = shade.Graph("cape")
    g.mat["cape"] = 1
    col = shade.srgb(m["color"])
    lin = shade.srgb(c["lining"])
    geo = g.nodes.new("ShaderNodeNewGeometry")
    (cu, cv, _), vec = g.attr("rest")
    n = g.noise(vec, 60, 5)
    outer = g.mix(n * 0.5, col, tuple(v * 0.6 for v in col[:3]) + (1,))
    if c["trim"]:
        edge = ((cu - 0.5).abs().above(0.468, 0.002)).max(cv.above(0.972, 0.002))
        outer = g.mix(edge, outer, shade.srgb(src["materials"][c["trim"]]["color"]))
    g.set("Base Color", g.mix(shade.S(g, geo.outputs["Backfacing"]), outer, lin))
    g.set("Roughness", 0.62); g.set("Sheen Weight", 0.06); g.set("Sheen Roughness", 0.3); g.set("Specular IOR Level", 0.25)
    finish(ob, g.mat)
    return ob
