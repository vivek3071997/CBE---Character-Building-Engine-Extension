"""Comic finish and rubber-suit behaviour: ink outlines, spotted blacks, halftone, gloss, and folds driven by real strain."""
import bpy
import numpy as np
from body import MIX, coords, put_attr
from shade import S, Graph, srgb


def edges(ob):
    e = np.empty(len(ob.data.edges) * 2, np.int64)
    ob.data.edges.foreach_get("vertices", e)
    return e.reshape(-1, 2)


def spread(vals, e, n, steps):
    """Smooth a per-vertex value over the surface."""
    for _ in range(steps):
        acc, cnt = vals.copy(), np.ones(n)
        np.add.at(acc, e[:, 0], vals[e[:, 1]]); np.add.at(acc, e[:, 1], vals[e[:, 0]])
        np.add.at(cnt, e[:, 0], 1); np.add.at(cnt, e[:, 1], 1)
        vals = acc / cnt
    return vals


def crease(ob):
    """How deep each point sits in a valley between muscles at rest: where an inker would draw a line."""
    co, e, n = coords(ob), edges(ob), len(ob.data.vertices)
    no = np.empty(n * 3, np.float32); ob.data.vertices.foreach_get("normal", no); no = no.reshape(-1, 3)
    d = co[e[:, 1]] - co[e[:, 0]]
    L = np.linalg.norm(d, axis=1) + 1e-9
    acc, cnt = np.zeros(n), np.zeros(n)
    np.add.at(acc, e[:, 0], (d * no[e[:, 0]]).sum(1) / L); np.add.at(acc, e[:, 1], -(d * no[e[:, 1]]).sum(1) / L)
    np.add.at(cnt, e[:, 0], 1); np.add.at(cnt, e[:, 1], 1)
    c = acc / np.maximum(cnt, 1)
    return np.clip(spread(c, e, n, 1) * 5, 0, 1)


class Gauge:
    """Measures how much the suit is squeezed or stretched in the current pose, and hands it to the materials."""
    def __init__(self, body, rig, wearers):
        self.ob = body.copy(); self.ob.data = body.data.copy(); self.ob.name = "gauge"
        bpy.context.collection.objects.link(self.ob)
        self.ob.hide_render, self.ob.hide_viewport = True, False
        if self.ob.data.shape_keys: self.ob.shape_key_clear()
        for m in list(self.ob.modifiers):
            if m.type != "ARMATURE": self.ob.modifiers.remove(m)
        self.e, self.n = edges(self.ob), len(self.ob.data.vertices)
        co = coords(self.ob)
        self.rest = np.linalg.norm(co[self.e[:, 0]] - co[self.e[:, 1]], axis=1) + 1e-9
        self.cr = crease(self.ob)
        from mathutils.kdtree import KDTree
        kd = KDTree(self.n)
        for i, c in enumerate(co): kd.insert(c, i)
        kd.balance()
        self.map = [(o, None if o is body else np.array([kd.find(v.co)[1] for v in o.data.vertices])) for o in wearers]
        self.update()

    def update(self):
        dg = bpy.context.evaluated_depsgraph_get()
        ev = self.ob.evaluated_get(dg)
        c = np.empty(self.n * 3, np.float32); ev.data.vertices.foreach_get("co", c); c = c.reshape(-1, 3)
        r = np.linalg.norm(c[self.e[:, 0]] - c[self.e[:, 1]], axis=1) / self.rest
        sq, st = np.zeros(self.n), np.zeros(self.n)
        for k in (0, 1):
            np.maximum.at(sq, self.e[:, k], np.clip(1 - r, 0, .6)); np.maximum.at(st, self.e[:, k], np.clip(r - 1, 0, 1))
        sq, st = spread(sq, self.e, self.n, 5), spread(st, self.e, self.n, 5)
        v = np.stack([np.clip((sq - .06) * 5, 0, 1), np.clip(st * 3, 0, 1), self.cr], 1)
        for o, m in self.map:
            put_attr(o, "strain", v if m is None else v[m])


def finish(mat, style, rubber=True, seams=True):
    """Rebuild a material's lighting as printed comic art. Colours and masks made by shade.py are kept.
    Other drawn styles (cartoon, anime, pastel, sketch, crayon, watercolour) are in finishes.py; noir is comic in black and white."""
    if style.get("visual", "comic") not in ("comic", "noir"):
        import finishes
        return finishes.finish(mat, style, rubber)
    t = mat.node_tree
    g = Graph.__new__(Graph); g.mat, g.nodes, g.links = mat, t.nodes, t.links
    b = g.bsdf = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    def src(name):
        s = b.inputs[name]
        return s.links[0].from_socket if s.links else None
    base = src("Base Color") or tuple(b.inputs["Base Color"].default_value)
    normal = src("Normal")
    (rx, ry, rz), rest = g.attr("rest")
    (arm, leg, head), _ = g.attr("limb")
    (sq, st, cr), _ = g.attr("strain")
    folds = S(g, 0.0)
    if rubber:
        # rings around limbs and soft diagonals on the torso, only where the suit is compressed
        n = g.noise(rest, 26, 2)
        ring = ((arm * 46 + leg * 40 + rz * 150 * (1 - (arm + leg)._m("MINIMUM", 1.0)) + rx * 40 + n * 7)._m("SINE") + 1) * 0.5
        folds = ring._m("POWER", 2.0) * sq * style["folds"]
        bump = g.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.9, 0.010
        g.links.new(folds.v, bump.inputs["Height"])
        normal = bump.outputs[0]
    def lit(kind, rough=None):
        n = g.nodes.new(kind)
        n.inputs[0].default_value = (1, 1, 1, 1)
        if rough is not None: n.inputs["Roughness"].default_value = rough
        if normal: g.links.new(normal, n.inputs["Normal"])
        c = g.nodes.new("ShaderNodeShaderToRGB"); g.links.new(n.outputs[0], c.inputs[0])
        x = g.nodes.new("ShaderNodeSeparateColor"); g.links.new(c.outputs[0], x.inputs[0])
        return S(g, x.outputs[0])
    L = lit("ShaderNodeBsdfDiffuse", 0.0)
    # brush feathering: streaks that break the edge of every shadow
    mp = g.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (150, 150, 16)
    g.links.new(rest, mp.inputs[0])
    feather = g.noise(mp.outputs[0], 1.0, 2) - 0.5
    L = L + feather * style["feather"] - cr * style["muscle"] * 0.62
    ink = L.below(style["black"], 0.02)
    ink = ink.max((folds - 0.62).above(0, 0.10) * sq.above(0.30, 0.1)) if rubber else ink
    edge = style["shadow"]
    if isinstance(base, tuple):
        c = g.nodes.new("ShaderNodeRGB"); c.outputs[0].default_value = base; base = c.outputs[0]
    if style.get("saturation", 1) != 1:      # noir: the same print, drained of colour
        ds = g.nodes.new("ShaderNodeHueSaturation"); ds.inputs["Saturation"].default_value = style["saturation"]
        g.links.new(base, ds.inputs["Color"]); base = ds.outputs[0]
    hsv = g.nodes.new("ShaderNodeHueSaturation")
    hsv.inputs["Hue"].default_value, hsv.inputs["Saturation"].default_value, hsv.inputs["Value"].default_value = .49, 1.1, .60
    g.links.new(base, hsv.inputs["Color"])
    shade = L.below(edge, 0.015)
    if style["halftone"] > 0:      # printed dots between the shadow and the light
        tc = g.nodes.new("ShaderNodeTexCoord"); sp = g.nodes.new("ShaderNodeSeparateXYZ"); g.links.new(tc.outputs["Window"], sp.inputs[0])
        u, v = S(g, sp.outputs[0]), S(g, sp.outputs[1])
        f = 3.14159 * style["dots"]
        dots = ((u + v) * f)._m("SINE") * ((u - v) * f)._m("SINE")
        band = 1 - (L - edge) / (0.26 * style["halftone"])
        shade = shade.max((band * 1.1 - 0.62 + dots * 0.62).above(0.0, 0.12) * band.above(0, 0.02))
    col = g.mix(shade, base, hsv.outputs[0])
    if style["gloss"] > 0:
        G = lit("ShaderNodeBsdfGlossy", 0.30 if rubber else 0.22)
        hi = (G + feather * 1.2).above(2.6 / style["gloss"], 0.25) * (1 - shade)
        if rubber and not mat.name.startswith("cowl"): hi = hi * (1 - head.above(.5, .2))      # skin is not rubber
        lum = g.nodes.new("ShaderNodeMix"); lum.data_type = "RGBA"; lum.inputs[0].default_value = .62
        g.links.new(base, lum.inputs[6]); lum.inputs[7].default_value = (1, 1, 1, 1)
        col = g.mix(hi, col, lum.outputs[2])
    # dark suits need a drawn edge of light, or they become a black blob
    col = g.mix(ink, col, (0.006, 0.006, 0.010, 1))
    em = src("Emission Strength")
    if em or b.inputs["Emission Strength"].default_value > 0:
        k = S(g, em) if em else S(g, 1.0)
        ec = src("Emission Color") or tuple(b.inputs["Emission Color"].default_value)
        col = g.mix(k.above(0.05, 0.05), col, ec)
    e = g.nodes.new("ShaderNodeEmission"); g.links.new(col, e.inputs[0])
    out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
    g.links.new(e.outputs[0], out.inputs["Surface"])
    mat.use_backface_culling = False


_ink = None
INK_COLOR = (0.006, 0.006, 0.010, 1)     # cbe_build sets the style's line colour before the first outline


def outline(ob, width):
    """Ink contour: an inflated, inside-out copy of the surface. Heavier below and behind, with a hand-drawn wobble."""
    global _ink
    if width <= 0: return
    if _ink is None:
        _ink = bpy.data.materials.new("ink"); _ink.use_nodes = True
        nt = _ink.node_tree
        e = nt.nodes.new("ShaderNodeEmission"); e.inputs[0].default_value = INK_COLOR
        nt.links.new(e.outputs[0], nt.nodes["Material Output"].inputs[0])
        _ink.use_backface_culling = True
    n = len(ob.data.vertices)
    co = coords(ob)
    no = np.empty(n * 3, np.float32); ob.data.vertices.foreach_get("normal", no); no = no.reshape(-1, 3)
    wob = np.sin(co[:, 0] * 41 + co[:, 2] * 23) * np.sin(co[:, 2] * 37 - co[:, 1] * 29)
    w = np.clip(.62 + .22 * wob - .30 * no[:, 2] + .10 * no[:, 0], .22, 1)
    vg = ob.vertex_groups.get("inkw") or ob.vertex_groups.new(name="inkw")
    for i, x in enumerate(w): vg.add([i], float(x), "REPLACE")
    k = len(ob.data.materials)
    ob.data.materials.append(_ink)
    m = ob.modifiers.new("ink", "SOLIDIFY")
    m.thickness, m.offset, m.use_flip_normals, m.use_rim = width, 1, True, False
    m.material_offset, m.vertex_group, m.thickness_vertex_group = k, "inkw", .2
