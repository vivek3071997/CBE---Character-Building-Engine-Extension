"""Geometry for people: long hair, ponytails and buns, and glasses.
Each builder returns finished objects parented to the rig (or an empty list), so cbe_build.py can ink and render
them like any other part. Sizes are in units of k = body height / 1.88 m, as in costume.py."""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, noise
from body import MIX, coords, put_attr
import costume as K
import shade


def _weights(ob, rig, per_vertex):
    """per_vertex: list of {bone: weight} dicts, one per vertex."""
    ob.vertex_groups.clear()
    groups = {}
    for i, w in enumerate(per_vertex):
        for b, v in w.items():
            if v <= 0: continue
            if b not in groups: groups[b] = ob.vertex_groups.new(name=MIX + b)
            groups[b].add([i], v, "REPLACE")
    ob.parent = rig
    m = ob.modifiers.new("arm", "ARMATURE"); m.object = rig
    ob.modifiers.move(len(ob.modifiers) - 1, 0)


def _curve(name, pts, radius, closed=False, radii=None):
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"
    cu.bevel_depth, cu.bevel_resolution, cu.resolution_u = radius, 3, 8
    sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1); sp.use_cyclic_u = closed
    for i, p in enumerate(pts):
        sp.points[i].co = (*p, 1)
        if radii: sp.points[i].radius = radii[i]
    ob = bpy.data.objects.new(name, cu); bpy.context.collection.objects.link(ob)
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(ob); bpy.data.curves.remove(cu)
    out = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(out)
    return out


def hair_material(src):
    g = shade.Graph("hair"); g.set("Base Color", shade.srgb(src["hair"]["color"])); g.set("Roughness", 0.4)
    return g.mat


def long_fall(src, rig, body, J, mat):
    """Hair that falls from the back of the head over the neck to between the shoulder blades."""
    from mathutils.bvhtree import BVHTree
    H, f, P = J["H"], J["face"], J["P"]; k = H / 1.88
    tree = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
    ez = f["eye"][2] * H
    z0, z1 = ez + 0.02 * k, P["Neck"][2] - 0.21 * k
    cy = (f["front"] + f["back"]) * 0.5 * H
    rows, cols = 26, 22
    vs, wts = [], []
    for i in range(rows + 1):
        t = i / rows
        z = z0 + (z1 - z0) * t
        spread = 1.35 - 0.35 * t                          # wraps the head, narrows over the back
        for j in range(cols + 1):
            a = (2 * j / cols - 1) * spread
            d = Vector((math.sin(a), math.cos(a), 0))
            o = Vector((0, cy, z)) + d * 0.5 * k
            hit = tree.ray_cast(o, -d)[0]
            p = (hit if hit else Vector((0, cy, z)) + d * 0.08 * k) + d * (0.011 + 0.010 * t) * k
            p += Vector((0, 0.025 * t * t, 0)) * k             # falls away from the back
            v = p / k
            p += d * (0.006 * noise.noise(Vector((a * 9, 3, v.z * 3)))) * k
            vs.append(tuple(p))
            wh = max(0.0, min(1.0, (z - P["Neck"][2]) / (0.06 * k) + 0.5))
            wts.append({"Head": wh, "Neck": (1 - wh) * (1 - t), "Spine2": (1 - wh) * t})
    w = cols + 1
    fs = [(i * w + j, i * w + j + 1, (i + 1) * w + j + 1, (i + 1) * w + j) for i in range(rows) for j in range(cols)]
    ob = K.mesh("hairfall", vs, fs)
    K.finish(ob, mat); K.rest_attr(ob, H)
    _weights(ob, rig, wts)
    m = ob.modifiers.new("solid", "SOLIDIFY"); m.thickness, m.offset = 0.007 * k, 1
    m = ob.modifiers.new("sub", "SUBSURF"); m.levels, m.render_levels = 0, 1
    return ob


def ponytail(src, rig, J, mat):
    H, f = J["H"], J["face"]; k = H / 1.88
    ez, by = f["eye"][2] * H, f["back"] * H
    base = Vector((0, by + 0.004 * k, ez + 0.035 * k))
    pts, radii = [], []
    for i in range(12):
        t = i / 11
        pts.append(tuple(base + Vector((0, 0.035 * math.sin(t * 1.4) * k + 0.01 * t * k, -0.26 * t * t ** 0.3 * k))))
        radii.append(1.0 - 0.75 * t ** 1.4)
    ob = _curve("hairtail", pts, 0.024 * k, radii=radii)
    K.finish(ob, mat); K.rest_attr(ob, H); K.rigid(ob, rig, {"Head": 1.0})
    tie = _curve("hairtie", [tuple(base + Vector((0.016 * math.cos(a) * k, 0.006 * k, 0.016 * math.sin(a) * k))) for a in np.linspace(0, 2 * math.pi, 16, endpoint=False)], 0.004 * k, closed=True)
    K.finish(tie, shade.plain("hairtie", {"color": "#20242c", "metallic": 0, "roughness": 0.5, "glow": 0})); K.rest_attr(tie, H); K.rigid(tie, rig, {"Head": 1.0})
    return [ob, tie]


def bun(src, rig, J, mat):
    H, f = J["H"], J["face"]; k = H / 1.88
    ez, by = f["eye"][2] * H, f["back"] * H
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=14, radius=0.036 * k)
    for v in bm.verts:
        d = v.co.normalized()
        v.co *= 1 + 0.12 * math.sin(math.atan2(d.x, d.z) * 3 + d.y * 6)
        v.co.y *= 0.8
        v.co += Vector((0, by + 0.018 * k, ez + 0.075 * k))
    me = bpy.data.meshes.new("hairbun"); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new("hairbun", me); bpy.context.collection.objects.link(ob)
    K.finish(ob, mat); K.rest_attr(ob, H); K.rigid(ob, rig, {"Head": 1.0})
    return [ob]


def glasses(src, rig, J):
    g = src["accessories"]["glasses"]
    if g["style"] == "none":
        return []
    H, f = J["H"], J["face"]; k = H / 1.88
    ex, ey, ez = f["eye"][0] * H, f["eye"][1] * H - 0.013 * k, f["eye"][2] * H
    frame = shade.plain("glasses", {"color": g["color"], "metallic": 0.6 if g["style"] == "aviator" else 0.1, "roughness": 0.3, "glow": 0})
    out = []
    w, h = {"round": (0.0175, 0.0175), "square": (0.021, 0.0145), "aviator": (0.021, 0.019), "sunglasses": (0.022, 0.016)}[g["style"]]
    def rim(sx):
        pts = []
        for a in np.linspace(0, 2 * math.pi, 28, endpoint=False):
            c, s = math.cos(a), math.sin(a)
            if g["style"] == "round":
                x, z = c * w, s * h
            else:                     # a superellipse: rounded rectangle (aviators drop at the outer bottom)
                x, z = math.copysign(abs(c) ** 0.45, c) * w, math.copysign(abs(s) ** 0.45, s) * h
                if g["style"] == "aviator" and s < 0: z *= 1.15 + 0.2 * (c * sx > 0)
            pts.append((sx * ex + x * k, ey - 0.002 * k * (1 - abs(c)), ez + z * k))
        return pts
    for sx in (1, -1):
        r = _curve("glasses-rim", rim(sx), 0.0011 * k, closed=True); out.append(r)
        if g["style"] == "sunglasses":
            bm = bmesh.new()
            for p in rim(sx): bm.verts.new(p)
            bm.faces.new(bm.verts[:])
            me = bpy.data.meshes.new("lens"); bm.to_mesh(me); bm.free()
            ln = bpy.data.objects.new("lens", me); bpy.context.collection.objects.link(ln)
            K.finish(ln, shade.plain("lens", {"color": "#121418", "metallic": 0.2, "roughness": 0.12, "glow": 0})); out.append(ln)
        # the arm runs back to the ear
        x0 = sx * (ex + w * k)
        out.append(_curve("glasses-arm", [(x0, ey, ez + 0.004 * k), (sx * (f["half"] * H + 0.003 * k), (f["front"] + f["back"]) * 0.52 * H, ez + 0.002 * k),
                                          (sx * (f["half"] * H + 0.002 * k), (f["front"] + f["back"]) * 0.56 * H, ez - 0.012 * k)], 0.0012 * k))
    out.append(_curve("glasses-bridge", [(-(ex - w * k), ey, ez + 0.004 * k), (0, ey - 0.003 * k, ez + 0.008 * k), (ex - w * k, ey, ez + 0.004 * k)], 0.0014 * k))
    for o in out:
        if not o.data.materials: K.finish(o, frame)
        K.rest_attr(o, H); K.rigid(o, rig, {"Head": 1.0})
    return out

