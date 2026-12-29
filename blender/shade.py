"""Tiny expression layer over shader nodes, plus the CBE materials."""
import bpy


def srgb(hexv):
    v = [int(hexv[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in v) + (1.0,)


class S:
    """A node socket (or number) that supports arithmetic by adding Math nodes."""
    def __init__(self, g, v):
        self.g, self.v = g, v

    def _m(self, op, *o, clamp=False):
        n = self.g.nodes.new("ShaderNodeMath")
        n.operation, n.use_clamp = op, clamp
        for i, x in enumerate((self,) + o):
            x = x.v if isinstance(x, S) else x
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            else:
                self.g.links.new(x, n.inputs[i])
        return S(self.g, n.outputs[0])

    def __add__(s, o): return s._m("ADD", o)
    def __sub__(s, o): return s._m("SUBTRACT", o)
    def __rsub__(s, o): return S(s.g, o)._m("SUBTRACT", s)
    def __mul__(s, o): return s._m("MULTIPLY", o)
    __radd__, __rmul__ = __add__, __mul__
    def __truediv__(s, o): return s._m("DIVIDE", o)
    def abs(s): return s._m("ABSOLUTE")
    def sqrt(s): return s._m("SQRT")
    def max(s, o): return s._m("MAXIMUM", o)
    def min(s, o): return s._m("MINIMUM", o)
    def above(s, edge, soft=0.0012):
        """1 where s > edge, with a thin antialiased edge."""
        return ((s - edge) / soft + 0.5)._m("ADD", 0.0, clamp=True)
    def below(s, edge, soft=0.0012): return 1 - s.above(edge, soft)
    def line(s, edge, w, soft=0.0008): return (s - edge).abs().below(w, soft)


class Graph:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        t = self.mat.node_tree
        self.nodes, self.links = t.nodes, t.links
        self.bsdf = next(n for n in self.nodes if n.type == "BSDF_PRINCIPLED")

    def attr(self, name):
        a = self.nodes.new("ShaderNodeAttribute")
        a.attribute_name = name
        x = self.nodes.new("ShaderNodeSeparateXYZ")
        self.links.new(a.outputs["Vector"], x.inputs[0])
        return [S(self, o) for o in x.outputs], a.outputs["Vector"]

    def mix(self, fac, a, b):
        n = self.nodes.new("ShaderNodeMix")
        n.data_type = "RGBA"
        self.links.new(fac.v, n.inputs[0])
        for sock, v in ((n.inputs[6], a), (n.inputs[7], b)):
            if isinstance(v, tuple):
                sock.default_value = v
            else:
                self.links.new(v, sock)
        return n.outputs[2]

    def fmix(self, fac, a, b):
        a = a if isinstance(a, S) else S(self, a)
        return a * (1 - fac) + fac * b

    def noise(self, vec, scale, detail=3.0):
        n = self.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = scale, detail
        self.links.new(vec, n.inputs["Vector"])
        return S(self, n.outputs[0])

    def cells(self, scale, feature="DISTANCE_TO_EDGE"):
        """Fabric cells in the body's own UV layout, so the weave follows the form."""
        n = self.nodes.new("ShaderNodeTexVoronoi")
        n.voronoi_dimensions = "2D"
        u = self.nodes.new("ShaderNodeUVMap")
        vec = u.outputs[0]
        n.feature = feature
        n.inputs["Scale"].default_value, n.inputs["Randomness"].default_value = scale, 0.0
        self.links.new(vec, n.inputs["Vector"])
        return S(self, n.outputs[0])

    def bump(self, h, strength, dist=0.002):
        n = self.nodes.new("ShaderNodeBump")
        n.inputs["Strength"].default_value, n.inputs["Distance"].default_value = strength, dist
        self.links.new(h.v, n.inputs["Height"])
        self.links.new(n.outputs[0], self.bsdf.inputs["Normal"])

    def set(self, key, v):
        s = self.bsdf.inputs[key]
        v = v.v if isinstance(v, S) else v
        if isinstance(v, (int, float, tuple)):
            s.default_value = v
        else:
            self.links.new(v, s)


def plain(name, m):
    """A hard-surface material (armour, belt, emblem) with soft wear."""
    g = Graph(name)
    _, vec = g.attr("rest")
    n = g.noise(vec, 28, 5)
    g.set("Base Color", g.mix((n - 0.5) * 0.5 + 0.2, srgb(m["color"]), tuple(c * 0.55 for c in srgb(m["color"])[:3]) + (1.0,)))
    g.set("Metallic", m["metallic"])
    g.set("Roughness", (n - 0.5) * 0.25 + m["roughness"])
    if m["glow"] > 0:
        g.set("Emission Color", srgb(m["color"]))
        g.set("Emission Strength", m["glow"])
    elif m["metallic"] < 0.5:
        g.set("Coat Weight", 0.35)
        g.set("Coat Roughness", 0.15)
    return g.mat


def suit(src, J):
    """The body material: skin, mask and every costume zone, drawn from rest-space coordinates so
    edges stay razor sharp and stick to the body when it bends."""
    g = Graph("suit")
    (x, y, z), rest = g.attr("rest")
    (arm, leg, head), _ = g.attr("limb")
    ax, M, zones = x.abs(), src["materials"], src["zones"]
    face, H = J["face"], J["H"]

    # start from skin
    n = g.noise(rest, 240, 4)
    sk = srgb(src["skin"])
    big = g.noise(rest, 30, 2)
    col = g.mix((big - 0.35) * 0.5, sk, (sk[0] * 0.80, sk[1] * 0.62, sk[2] * 0.56, 1))
    lips = ((x / 0.0145)._m("POWER", 2) + ((z - face["mouth"][2]) / 0.0050)._m("POWER", 2)).below(1.0, 0.5) * head.above(0.6, 0.2) * y.below(face["mouth"][1] + 0.02)
    col = g.mix(lips * 0.6, col, (sk[0] * 0.62, sk[1] * 0.36, sk[2] * 0.36, 1))
    ez = face["eye"][2]
    import people
    col = people.brows(g, src, J, col, x, y, z, ax, head)
    inner = y.above(face["mouth"][1] + 0.004, 0.003) * y.below(face["front"] + 0.075) * ax.below(0.015) * (z - face["mouth"][2]).abs().below(0.014) * head.above(0.6, 0.2)
    col = g.mix(inner, col, (0.05, 0.008, 0.008, 1))
    col = people.face_details(g, src, J, col, x, y, z, ax, head, rest, sk)
    metal, rough, glow = S(g, 0.0), n * 0.25 + 0.38, S(g, 0.0)
    fabric = S(g, 0.0)
    seams = S(g, 0.0)
    gcol = srgb("#ffffff")

    def paint(mask, key, seam=True):
        nonlocal col, metal, rough, fabric
        m = M[key]
        c = srgb(m["color"])
        shade = g.mix((big - 0.3) * 0.7, c, tuple(v * 0.7 for v in c[:3]) + (1.0,))
        col = g.mix(mask, col, shade)
        metal = g.fmix(mask, metal, m["metallic"])
        rough = g.fmix(mask, rough, m["roughness"])
        fabric = g.fmix(mask, fabric, 1.0)

    # suit covers everything below the neck line
    neck = J["neck_z"] + (0.0 if src["mask"] != "none" else -0.012)
    zn = z - (y - J["neck_y"]) * 0.30     # the collar dips under the chin
    if src.get("outfit"):            # everyday clothes instead of a suit
        lines = []
        covered, _ = people.clothes(g, src, J, paint, lines, x, y, z, ax, arm, leg)
    else:
        covered = zn.below(neck).max(arm.above(0.02))
        if src["sleeves"] != "long":     # bare arms: a cap sleeve or none
            covered = covered * arm.below({"none": 0.10, "short": 0.52}[src["sleeves"]], 0.004)
        paint(covered, "primary")
        lines = [(zn - neck).abs() + arm * 10]
    torso = arm.below(0.25, 0.05)
    top, waist, hip = J["chest_top"], J["waist_z"], J["hip_z"]
    sx = J["shoulder_x"]
    if zones.get("yoke"):       # V-shaped chest and shoulder panel
        d = z - (J["pec_z"] + ax * 0.55)
        paint(d.above(0) * covered * arm.below(1.0, 0.01), zones["yoke"])
        lines.append(d.abs() + arm.above(0.95, 0.02) * 9 + leg.above(0.05) * 9)
    if zones.get("sides"):      # flank panels, narrowing at the waist
        d = ax - (0.052 + (z - waist).abs() * 0.20)
        lim = z.below(J["pec_z"] - 0.002) * z.above(waist - 0.008) * arm.below(0.02)
        paint(d.above(0) * lim, zones["sides"])
        lines.append(d.abs() + (1 - lim) * 9)
    if zones.get("front"):      # a wide chest panel tapering into the belt
        d = ax - (0.026 + (z - waist).max(0.0) * 0.26)
        lim = z.above(waist - 0.02) * y.below(0.012) * zn.below(neck) * arm.below(0.02)
        paint(d.below(0) * lim, zones["front"])
        lines.append(d.abs() + (1 - lim) * 9)
    if zones.get("centre"):     # one stripe down the sternum
        d = ax - 0.016
        lim = z.above(waist) * y.below(0.0) * zn.below(neck)
        paint(d.below(0) * lim, zones["centre"])
        lines.append(d.abs() + (1 - lim) * 9)
    if zones.get("hips"):
        d = z - (hip - 0.035 + ax * 0.55)
        lim = z.below(waist) * arm.below(0.02)
        paint(d.above(0) * lim, zones["hips"])
        lines.append(d.abs() + (1 - lim) * 9)
    if zones.get("thighs"):     # outer-leg stripe
        d = ax - (J["knee_x"] + 0.030)
        lim = leg.above(0.15) * leg.below(1.98)
        paint(d.above(0) * lim, zones["thighs"])
        lines.append(d.abs() + (1 - lim) * 9)
    if zones.get("mask"):
        front = y.below(face["mouth"][1] + 0.040, 0.004)
        if src["mask"] == "cowl":     # the cowl runs down the sides and back of the neck into the collar
            fy = face["front"]
            cheek = (ax - 0.025) + (y - fy - 0.0277) * 0.75 + (z - ez + 0.0293) * 0.55
            paint(cheek.above(-0.0015) * zn.above(neck) * ax.above(0.026).max(y.above(fy + 0.075)), zones["mask"])
        elif src["mask"] == "domino":
            d = (z - (ez + 0.001 + ax * 0.10)).abs() - (0.0125 + ax * 0.09)
            paint(d.below(0) * y.below(face["eye"][1] + 0.045) * head.above(0.5, 0.1), zones["mask"])
    # seams: thin dark stitched grooves at every panel edge
    for d in lines:
        seams = seams.max(d.below(0.0011, 0.0010))
    col = g.mix(seams, col, (0.004, 0.004, 0.006, 1))
    if src["glowlines"]["strength"] > 0:
        gl = S(g, 0.0)
        for d in lines[1:]:
            gl = gl.max((d - 0.0026).abs().below(0.0009, 0.0007))
        glow = gl * src["glowlines"]["strength"]
        gcol = srgb(src["glowlines"]["color"])
        g.set("Emission Color", gcol)
        g.set("Emission Strength", glow)
    weave = {"rubber": 1, "hex": 260, "scale": 140, "fine": 420}[src["weave"]]
    cell = g.cells(weave)
    pattern = cell.min(0.12) * 6 if src["weave"] != "rubber" else S(g, 0.72)
    g.set("Base Color", g.mix(fabric * (0.72 - pattern).max(0.0) * 0.5, col, (0.01, 0.01, 0.014, 1)))
    g.set("Metallic", metal)
    g.set("Roughness", rough)
    g.set("Subsurface Weight", (1 - fabric) * 0.12)
    g.set("Subsurface Radius", (0.012, 0.005, 0.003))
    g.set("Coat Weight", fabric * 0.05)
    g.set("Specular IOR Level", g.fmix(fabric, 0.5, 0.28))
    g.set("Coat Roughness", 0.3)
    g.bump(fabric * pattern - seams * 1.5 + (1 - fabric) * n * 0.25, 0.45, 0.0012)
    return g.mat


def headgear(src, J, kind):
    """Cowl or helmet shell: base colour, visor or eye lenses, and panel grooves."""
    g = Graph(kind)
    (x, y, z), rest = g.attr("rest")
    ax, f, M = x.abs(), J["face"], src["materials"]
    ez, ex = f["eye"][2], f["eye"][0]
    front = y.below(f["front"] + 0.052, 0.002)
    base = M[src["zones"].get("mask") or "primary"]
    n = g.noise(rest, 28, 4)
    c = srgb(base["color"])
    col = g.mix((n - 0.4) * 0.8, c, tuple(v * 0.6 for v in c[:3]) + (1.0,))
    metal, rough = S(g, base["metallic"]), (n - 0.5) * 0.2 + base["roughness"]
    if kind == "cowl":
        # almond lenses with an angry slant and a dark rim
        lx, lz = ax - ex - 0.0015, z - ez - 0.0005 - (ax - ex) * 0.30
        d = (lx / 0.0125)._m("POWER", 2) + (lz / 0.0058)._m("POWER", 2)
        lid = z - ez - 0.0012 - (ax - ex) * 0.34       # a flat angry upper lid
        lens, rim = d.below(1.0, 0.12) * lid.below(0, 0.0006) * front, d.below(1.6, 0.12) * lid.below(0.0016, 0.0006) * front
        grooves = S(g, 0.0)
    else:
        style = src["helmet"]["style"]
        if style == "visor":       # one wide wrap-around band
            d = (z - ez - ax * 0.10).abs() - (0.0125 + ax * 0.03)
            lens, rim = d.below(0, 0.001) * y.below(f["front"] + 0.066, 0.002), d.below(0.004, 0.001) * y.below(f["front"] + 0.071, 0.002)
        elif style == "tee":       # vertical face slot under narrow eyes
            a = (z - ez - ax * 0.12).abs() - 0.0068
            b = (ax - 0.0055).max(z - ez).max((ez - 0.052) - z)
            d = a.max(ax - 0.044).min(b)
            lens, rim = d.below(0, 0.001) * front, d.below(0.0035, 0.001) * front
        else:                      # two hard slanted eyes
            d = ((z - ez - 0.001 - (ax - ex) * 0.42).abs() - 0.0052 - ax * 0.05).max((ax - 0.0225).abs() - 0.0165)
            lens, rim = d.below(0, 0.001) * front, d.below(0.0035, 0.001) * front
        grooves = (ax - (0.030 + (ez - z) * 0.35)).abs().below(0.0007, 0.0006) * z.below(ez - 0.018) * front
        grooves = grooves.max((ax - 0.021 - (z - ez) * 0.12).abs().below(0.0007, 0.0006) * z.above(ez + 0.022))
        plate = z.below(ez - 0.018) * front * (ax - (0.030 + (ez - z) * 0.35)).below(0)
        if src["helmet"].get("face"):
            m = M[src["helmet"]["face"]]
            col = g.mix(plate, col, srgb(m["color"]))
            metal, rough = g.fmix(plate, metal, m["metallic"]), g.fmix(plate, rough, m["roughness"])
    lc = srgb(src["eyes"]["lens"])
    col = g.mix(rim.max(grooves), col, (0.004, 0.004, 0.006, 1))
    col = g.mix(lens, col, lc)
    g.set("Base Color", col)
    g.set("Metallic", metal * (1 - rim))
    g.set("Roughness", g.fmix(rim, rough, 0.18))
    g.set("Emission Color", lc)
    g.set("Emission Strength", lens * src["eyes"]["glow"])
    g.set("Coat Weight", 0.4 if kind == "helmet" else 0.1)
    g.set("Coat Roughness", 0.12)
    g.bump((1 - rim.max(grooves)) + n * 0.05, 0.6, 0.0016)
    return g.mat
