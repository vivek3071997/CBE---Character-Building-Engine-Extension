"""Drawn finishes other than comic: cartoon, anime, pastel, sketch, crayon and watercolour.
Each rebuilds a material's lighting as an emissive drawing, like comic.finish: colours and masks from shade.py
and people.py are kept, only the way light turns into tone changes. Grain that belongs to the medium (wax, paper,
pigment) is fixed to the body's rest shape so it moves with the character; hatching is laid in screen space,
like a pencil on paper."""
from shade import S, Graph

PAPER = (0.965, 0.945, 0.905, 1)
# mixes happen in linear light, where a little paper goes a long way: 0.1 of it already lifts black hair to mid grey
# outline colour per style (comic and noir use black ink, see comic.outline)
INK = {"cartoon": (0.02, 0.02, 0.03, 1), "anime": (0.10, 0.055, 0.06, 1), "pastel": (0.34, 0.27, 0.40, 1),
       "sketch": (0.16, 0.16, 0.18, 1), "crayon": (0.10, 0.08, 0.14, 1), "watercolor": (0.30, 0.20, 0.16, 1)}


def _rgb(g, c):
    n = g.nodes.new("ShaderNodeRGB"); n.outputs[0].default_value = c
    return n.outputs[0]


def _hsv(g, col, h=0.5, s=1.0, v=1.0):
    n = g.nodes.new("ShaderNodeHueSaturation")
    n.inputs["Hue"].default_value, n.inputs["Saturation"].default_value, n.inputs["Value"].default_value = h, s, v
    g.links.new(col, n.inputs["Color"])
    return n.outputs[0]


def _blend(g, fac, a, b, mode="MIX"):
    n = g.nodes.new("ShaderNodeMix"); n.data_type, n.blend_type = "RGBA", mode
    for sock, v in ((n.inputs[0], fac), (n.inputs[6], a), (n.inputs[7], b)):
        if isinstance(v, (int, float)): sock.default_value = v
        elif isinstance(v, tuple): sock.default_value = v
        elif isinstance(v, S): g.links.new(v.v, sock)
        else: g.links.new(v, sock)
    return n.outputs[2]


def _window(g):
    tc = g.nodes.new("ShaderNodeTexCoord"); sp = g.nodes.new("ShaderNodeSeparateXYZ")
    g.links.new(tc.outputs["Window"], sp.inputs[0])
    return S(g, sp.outputs[0]), S(g, sp.outputs[1])


def _facing(g, normal):
    lw = g.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.35
    if normal: g.links.new(normal, lw.inputs["Normal"])
    return S(g, lw.outputs["Facing"])


def finish(mat, style, rubber=True):
    t = mat.node_tree
    g = Graph.__new__(Graph); g.mat, g.nodes, g.links = mat, t.nodes, t.links
    b = g.bsdf = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    def src(name):
        s = b.inputs[name]
        return s.links[0].from_socket if s.links else None
    base = src("Base Color") or _rgb(g, tuple(b.inputs["Base Color"].default_value))
    normal = src("Normal")
    _, rest = g.attr("rest")
    (arm, leg, head), _ = g.attr("limb")
    (sq, st, cr), _ = g.attr("strain")
    vis, tex = style["visual"], style["texture"]
    if rubber and style["folds"] > 0:        # the suit still folds where it is squeezed, drawn softly
        n = g.noise(rest, 26, 2)
        ring = ((arm * 46 + leg * 40 + n * 7)._m("SINE") + 1) * 0.5
        folds = ring._m("POWER", 2.0) * sq * style["folds"]
        bump = g.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.7, 0.010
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
    if style["feather"] > 0:
        L = L + (g.noise(rest, 90, 3) - 0.5) * style["feather"]
    L = L - cr * style["muscle"] * 0.4
    if style["saturation"] != 1:
        base = _hsv(g, base, 0.5, style["saturation"], 1.0)
    sh, blk = style["shadow"], style["black"]
    skin = head.above(0.5, 0.2)

    if vis == "cartoon":
        shade = L.below(sh, 0.03)
        dark = _hsv(g, base, 0.49, 1.2, 0.64)
        col = g.mix(shade, base, dark)
        if style["gloss"] > 0:
            G = lit("ShaderNodeBsdfGlossy", 0.25)
            col = g.mix(G.above(2.4 / style["gloss"], 0.08) * (1 - shade) * 0.55, col, (1, 1, 1, 1))
        col = g.mix(L.below(blk, 0.02), col, INK["cartoon"])

    elif vis == "anime":
        shade = L.below(sh, 0.006)
        cool = _blend(g, 1.0, base, (0.80, 0.74, 0.95, 1), "MULTIPLY")      # shadows lean violet, not black
        col = g.mix(shade, base, _hsv(g, cool, 0.5, 1.15, 0.86))
        rim = _facing(g, normal).above(0.62, 0.03) * L.above(sh * 0.5, 0.05)     # a thin light edge on the silhouette
        col = g.mix(rim * 0.35, col, _blend(g, 0.55, base, (1, 0.98, 0.96, 1)))
        if mat.name.startswith("hair"):     # the shine band on anime hair
            G = lit("ShaderNodeBsdfGlossy", 0.18)
            col = g.mix(G.above(1.4, 0.05) * 0.7, col, (1, 1, 1, 1))
        elif style["gloss"] > 0:
            G = lit("ShaderNodeBsdfGlossy", 0.2)
            col = g.mix(G.above(2.6 / style["gloss"], 0.04) * (1 - shade) * (1 - skin) * 0.6, col, (1, 1, 1, 1))

    elif vis == "pastel":
        light = _blend(g, 0.07, _hsv(g, base, 0.5, 0.85, 1.25), PAPER)      # lifted, chalky
        lav = _blend(g, 0.18, _hsv(g, base, 0.5, 1.0, 0.85), (0.70, 0.64, 0.86, 1))
        tone = ((L - (sh - 0.16)) / 0.32)._m("ADD", 0.0, clamp=True)
        tone = (tone * 3)._m("FLOOR") / 3 * 0.65 + tone * 0.35       # three soft steps, blended
        col = g.mix(tone, lav, light)
        chalk = g.noise(rest, 420, 2)
        col = g.mix((chalk - 0.55).max(0.0) * tex * 0.5, col, PAPER)

    elif vis == "sketch":
        u, v = _window(g)
        wob = g.noise(rest, 30, 2) * 0.012
        def hatch(angle, freq, width):
            import math
            c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
            return (((u * c + v * s + wob) * freq)._m("SINE")).above(1 - width, 0.12)
        wash = _blend(g, 0.9, PAPER, _hsv(g, base, 0.5, 1.0, 1.15))      # a light wash that keeps the value of skin and hair
        col = wash
        h1 = hatch(52, 560, 0.30) * L.below(sh + 0.18, 0.05)
        h2 = hatch(-38, 520, 0.28) * L.below(sh - 0.04, 0.05)
        h3 = hatch(8, 640, 0.34) * L.below(blk + 0.12, 0.05)
        grain = g.noise(rest, 600, 1).above(0.35, 0.2)
        lines = (h1 + h2 + h3).min(1.0) * grain * tex
        col = g.mix(lines * 0.85, col, INK["sketch"])
        col = g.mix(L.below(blk, 0.03) * 0.8, col, INK["sketch"])

    elif vis == "crayon":
        u, v = _window(g)
        dark = _hsv(g, _blend(g, 0.25, base, (0.35, 0.30, 0.62, 1)), 0.5, 1.1, 0.62)
        light = _hsv(g, base, 0.5, 1.05, 1.08)
        tone = L.below(sh, 0.05)
        col = g.mix(tone, light, dark)
        strokes = ((u * 0.9 - v * 0.44) * 900 + g.noise(rest, 14, 2) * 9)._m("SINE")
        col = g.mix(strokes.above(0.55, 0.25) * tone * 0.25, col, (0.08, 0.06, 0.12, 1))
        wax = g.noise(rest, 140, 3) * 0.7 + g.noise(rest, 520, 1) * 0.3
        gaps = wax.above(0.66 - 0.04 * tex + tone * 0.06, 0.05) * strokes.above(-0.2, 0.3)   # paper shows between strokes, less in the shadows
        col = g.mix(gaps * tex * 0.75, col, PAPER)
        col = g.mix(L.below(blk, 0.03) * 0.7, col, (0.08, 0.06, 0.12, 1))

    elif vis == "watercolor":
        light = _blend(g, 0.04, _hsv(g, base, 0.5, 1.0, 1.15), PAPER)
        dark = _hsv(g, _blend(g, 0.30, base, (0.42, 0.40, 0.62, 1), "MULTIPLY"), 0.5, 1.1, 0.95)
        wash = ((L - (sh - 0.22)) / 0.44)._m("ADD", 0.0, clamp=True)
        col = g.mix(wash, dark, light)
        pool = (L - sh).abs().below(0.035, 0.02)                # pigment gathers where the wash dried
        col = g.mix(pool * 0.45, col, _hsv(g, dark, 0.5, 1.2, 0.72))
        gran = g.noise(rest, 260, 4) - 0.5
        bloom = g.noise(rest, 9, 2) - 0.5
        col = g.mix((gran * 0.9 + bloom * 0.6).abs() * tex * 0.3, col, _hsv(g, col, 0.5, 1.15, 0.82))
        col = g.mix(L.above(0.93, 0.03) * g.noise(rest, 40, 2).above(0.6, 0.05) * tex * 0.6, col, PAPER)

    em = src("Emission Strength")
    if em or b.inputs["Emission Strength"].default_value > 0:
        k = S(g, em) if em else S(g, 1.0)
        ec = src("Emission Color") or tuple(b.inputs["Emission Color"].default_value)
        col = g.mix(k.above(0.05, 0.05), col, ec)
    e = g.nodes.new("ShaderNodeEmission"); g.links.new(col, e.inputs[0])
    out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
    g.links.new(e.outputs[0], out.inputs["Surface"])
    mat.use_backface_culling = False
