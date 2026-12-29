"""Painted detail for people: brows, facial hair, skin marks, make-up and everyday clothes.
Everything is drawn from rest-space coordinates (units of body height), like the suit zones in shade.py, so edges
stay sharp and stick to the body as it moves. A feature at its default adds no nodes: older characters render
exactly as before."""
from shade import S, srgb


def _hair_rgb(src):
    return srgb(src["hair"]["color"])


def brows(g, src, J, col, x, y, z, ax, head):
    """The painted brow. At thickness .5, arch 0, length .5 this is the classic CBE brow, unchanged."""
    if src["mask"] not in ("none", "domino"):
        return col
    b, f = src["brows"], J["face"]
    ez, ex = f["eye"][2], f["eye"][0]
    L, T = 0.0145 * (0.6 + 0.8 * b["length"]), 0.0029 * (0.5 + b["thickness"])
    u = (ax - ex - 0.002) / L
    bz = z - (ez + 0.0125) - (ax - ex) * 0.12
    if b["arch"] > 0:            # lift the middle of the brow
        bz = bz - (1 - u * u).max(0.0) * (0.0042 * b["arch"])
    brow = u._m("POWER", 2) + (bz / T)._m("POWER", 2)
    c = srgb(b["color"]) if b["color"] else tuple(v * 0.6 for v in _hair_rgb(src)[:3]) + (1,)
    return g.mix(brow.below(1.0, 0.4) * y.below(f["eye"][1] + 0.014), col, c)


def face_details(g, src, J, col, x, y, z, ax, head, rest, sk):
    """Skin marks, facial hair and make-up on the face. Returns the new colour."""
    f, m = J["face"], src["marks"]
    ez, ex, mz, fy = f["eye"][2], f["eye"][0], f["mouth"][2], f["front"]
    face = head.above(0.6, 0.2) * y.below(f["eye"][1] + 0.03, 0.006)       # the front of the head
    if m["freckles"] > 0:
        dots = g.noise(rest, 520, 0).above(0.70 - 0.07 * m["freckles"], 0.012)
        zone = face * z.above(mz + 0.006, 0.004) * z.below(ez - 0.002, 0.004) * ax.below(0.046, 0.006)
        col = g.mix(dots * zone * (0.35 + 0.35 * m["freckles"]), col, (sk[0] * 0.62, sk[1] * 0.42, sk[2] * 0.30, 1))
    if m["blush"] > 0:
        d = ((ax - ex) / 0.017)._m("POWER", 2) + ((z - (ez - 0.021)) / 0.011)._m("POWER", 2)
        col = g.mix(d.below(1.0, 0.6) * face * (0.22 * m["blush"]), col, (0.85, 0.32, 0.32, 1))
    if m["wrinkles"] > 0:
        w = m["wrinkles"]
        dark = (sk[0] * 0.55, sk[1] * 0.38, sk[2] * 0.34, 1)
        brow_lines = ((z + ax * ax * 3) * 760)._m("SINE").above(0.93 - 0.05 * w, 0.02) * z.above(ez + 0.024) * z.below(ez + 0.024 + 0.010 + 0.010 * w) * ax.below(0.024, 0.008) * face \
            * g.noise(rest, 90, 1).above(0.45, 0.08)      # broken, slightly curved lines
        crow = ((z - ez) * 1500 + ax * 500)._m("SINE").above(0.9, 0.03) * ax.above(ex + 0.011) * ax.below(ex + 0.011 + 0.006 + 0.006 * w) * (z - ez).abs().below(0.007) * face
        fold = (z - (mz + 0.013) + (ax - 0.011) * 1.15).abs().below(0.0007 + 0.0004 * w, 0.0004) * ax.above(0.011) * ax.below(0.027) * face
        col = g.mix((brow_lines + crow).min(1.0) * (0.25 + 0.3 * w) + fold * (0.3 + 0.35 * w), col, dark)
    if m["moles"] > 0:
        spot = g.noise(rest, 70, 0).above(0.80 - 0.03 * m["moles"], 0.004) * g.noise(rest, 900, 0).above(0.6, 0.01)
        col = g.mix(spot * 0.8, col, (sk[0] * 0.35, sk[1] * 0.22, sk[2] * 0.16, 1))
    if m["scar"] > 0:
        line = ((x - (ex + 0.004)) + (z - (ez - 0.012)) * 0.7).abs().below(0.0009, 0.0004) * (z - (ez - 0.012)).abs().below(0.012) * face
        col = g.mix(line * (0.5 + 0.4 * m["scar"]), col, (min(1, sk[0] * 1.15), sk[1] * 0.75, sk[2] * 0.75, 1))

    fh = src["facialHair"]
    if fh["style"] != "none":
        c = srgb(fh["color"]) if fh["color"] else _hair_rgb(src)
        tex = g.noise(rest, 420, 2)
        under = z.above(f["chin"] - 0.032, 0.004) * y.below((f["front"] + f["back"]) * 0.5)
        lips = ((x / 0.0165)._m("POWER", 2) + ((z - mz) / 0.0068)._m("POWER", 2)).above(1.0, 0.5)
        stache = ax.below(0.021, 0.003) * z.above(mz + 0.0035, 0.002) * z.below(mz + 0.0125, 0.003) * face
        chin = ax.below(0.0135, 0.003) * z.below(mz - 0.0045, 0.002) * z.above(f["chin"] - 0.012, 0.003) * face
        jaw = z.below(mz + 0.004 + ax * 0.55, 0.004) * under * head.above(0.6, 0.2) * lips
        mask = {"stubble": (jaw + stache).min(1.0), "moustache": stache, "goatee": (stache + chin).min(1.0) * lips,
                "beard": (jaw + stache).min(1.0), "full": (jaw + stache).min(1.0)}[fh["style"]]
        if fh["style"] == "stubble":
            dots = g.noise(rest, 900, 0).above(0.5, 0.05)
            col = g.mix(mask * dots * 0.45 * fh["density"], col, c)
        else:   # hair strands: streaks that run down the face, darker between them
            col = g.mix(mask * (0.78 + 0.22 * tex) * fh["density"], col, c)
            streak = (x * 900 + g.noise(rest, 60, 2) * 6)._m("SINE").above(0.55, 0.2)
            dark = tuple(v * 0.45 for v in c[:3]) + (1,)
            col = g.mix(mask * streak * 0.55 * fh["density"], col, dark)
            # an inked outer edge so a pale beard still reads as hair, not paint
            col = g.mix((mask.above(0.35, 0.05) - mask.above(0.6, 0.05)).max(0.0) * 0.7, col, (0.04, 0.03, 0.03, 1))

    mk = src["makeup"]
    if mk["lips"]:
        lips = ((x / 0.0145)._m("POWER", 2) + ((z - mz) / 0.0050)._m("POWER", 2)).below(1.0, 0.5) * head.above(0.6, 0.2) * y.below(f["mouth"][1] + 0.02)
        col = g.mix(lips * 0.85, col, srgb(mk["lips"]))
    if mk["liner"] > 0:
        d = ((ax - ex) / 0.0135)._m("POWER", 2) + ((z - ez) / 0.0072)._m("POWER", 2)
        ring = d.above(0.95, 0.08) * d.below(1.35, 0.08) * z.above(ez - 0.001) * face
        col = g.mix(ring * mk["liner"], col, (0.02, 0.015, 0.015, 1))
    if mk["shadow"]:
        d = ((ax - ex) / 0.016)._m("POWER", 2) + ((z - ez - 0.004) / 0.009)._m("POWER", 2)
        col = g.mix(d.below(1.0, 0.5) * z.above(ez) * face * 0.5, col, srgb(mk["shadow"]))
    return col


def clothes(g, src, J, paint, lines, x, y, z, ax, arm, leg):
    """Everyday clothes painted on the body: trousers or shorts, a belt, then the top over them.
    paint(mask, material) is shade.suit's painter; lines collects seam distances for the ink seams."""
    o = src["outfit"]
    neck, waist, hip = J["neck_z"], J["waist_z"], J["hip_z"]
    zn = z - (y - J["neck_y"]) * 0.30
    noarm = arm.below(0.02, 0.004)

    # bottom
    b = o["bottom"]["style"]
    reach = {"jeans": 1.96, "trousers": 1.96, "shorts": 0.55, "skirt": 0.78}[b]
    rise = waist + 0.010
    bottom = z.below(rise, 0.002) * noarm * leg.below(reach, 0.01)
    paint(bottom, "bottom")
    lines += [(z - rise).abs() + arm * 9, (leg - reach).abs() * 0.12 + (1 - leg.above(0.3)) * 9]
    if b == "jeans":   # outer seams and a fly line
        lines += [(ax - (J["knee_x"] + 0.027)).abs() + (1 - bottom) * 9 + leg.below(0.25) * 9,
                  ax + (z - (rise - 0.035)).abs().above(0.035) * 9 + y.above(0.0) * 9 + (1 - bottom) * 9]
    if o["belt"]:
        band = (z - (waist + 0.004)).abs().below(0.0065, 0.0008) * noarm * leg.below(0.05)
        paint(band, "belt")
        lines += [(z - (waist + 0.0105)).abs() + (1 - band.above(0.01)) * 9]

    # top
    t = o["top"]
    style = t["style"]
    tucked = style in ("shirt", "blouse") and (o["belt"] or b == "skirt")
    hem = (waist - 0.004) if tucked else (hip - 0.014)
    vneck = style in ("shirt", "blouse", "polo")
    line = neck - (0.020 if not vneck else 0.012)
    if vneck:
        line = line - (0.030 - ax).max(0.0) * 1.25 * y.below(J["neck_y"] - 0.008, 0.008)
    if style == "hoodie":
        line = neck - 0.004
    torso = (zn - line).below(0, 0.0015) * z.above(hem, 0.002) * noarm * leg.below(0.05, 0.02)
    if style == "tank":
        torso = torso * (ax.below(J["shoulder_x"] * 0.58, 0.004).max(z.below(J["chest_top"] - 0.03, 0.004)))
    reach_a = t["sleeves"] * 1.93
    sleeve = arm.above(0.02, 0.004) * arm.below(reach_a, 0.01) if t["sleeves"] > 0 else None
    top = (torso + sleeve).min(1.0) if sleeve is not None else torso
    paint(top, "top")
    lines += [(zn - line).abs() + (1 - torso.above(0.01)) * 9 + arm * 9, (z - hem).abs() + arm * 9 + leg.above(0.3) * 9]
    if sleeve is not None and t["sleeves"] < 1:
        lines.append((arm - reach_a).abs() * 0.12 + arm.below(0.1) * 9)
    if sleeve is not None and t["sleeves"] >= 1:
        lines.append((arm - reach_a).abs() * 0.12 + arm.below(0.1) * 9)
    if t["pattern"] != "plain":
        p = t["pattern"]
        if p == "stripes":
            pat = (z * 150)._m("SINE").above(0.35, 0.06)
        elif p == "check":
            pat = ((x * 120)._m("SINE").above(0.55, 0.06) + (z * 120)._m("SINE").above(0.55, 0.06)) * 0.5
        else:
            pat = ((x * 260)._m("SINE") * (z * 260)._m("SINE")).above(0.55, 0.05)
        paint(top * pat, "topAccent")
    if style in ("shirt", "blouse", "polo"):     # placket down the front
        lines.append(ax + (1 - torso.above(0.01)) * 9 + y.above(J["neck_y"]) * 9 + (z - line).above(-0.002) * 9 + (z - hem).below(0.04 if style == "polo" else 0.0) * 0)
    if style == "hoodie":                        # front pocket and drawstrings
        pz0, pz1 = hip + 0.006, hip + 0.065
        pocket = ax.below(0.055, 0.001) * z.above(pz0, 0.001) * z.below(pz1, 0.001) * y.below(0.0)
        lines += [(ax - 0.055).abs() + z.below(pz0) * 9 + z.above(pz1) * 9 + y.above(0) * 9, (z - pz1).abs() + ax.above(0.055) * 9 + y.above(0) * 9]
        lines.append((ax - 0.010).abs() + z.above(line - 0.002) * 9 + z.below(line - 0.06) * 9 + y.above(J["neck_y"]) * 9)

    # jacket, blazer, coat or vest over the top
    j = o["jacket"]
    if j["style"] != "none":
        st = j["style"]
        jhem = min(hem, hip) - {"jacket": 0.006, "blazer": 0.020, "coat": 0.040, "vest": 0.0}[st]     # always covers the shirt's hem
        jline = neck - 0.006
        front = y.below(J["neck_y"], 0.01)
        body_j = (zn - jline).below(0, 0.0015) * z.above(jhem, 0.002) * noarm * leg.below(0.05, 0.02)
        if st == "vest":
            body_j = body_j * ax.below(J["shoulder_x"] * 0.62, 0.004).max(z.below(J["chest_top"] - 0.045, 0.004))
        button = J["waist_z"] + (0.02 if st != "vest" else -0.01)    # the lapels meet here
        vw = ((z - button).max(0.0) * (0.24 if st != "vest" else 0.34) + 0.002).min(0.042)
        if j["open"]:
            body_j = body_j * (1 - ax.below(vw, 0.001) * front * z.above(button - 0.002, 0.001))
        sleeves = arm.above(0.02, 0.004) * arm.below(1.90, 0.01) if st != "vest" else None
        jk = body_j
        if sleeves is not None: jk = (jk + sleeves).min(1.0)
        paint(jk, "jacket")
        edge = (ax - vw).abs() + (1 - front) * 9 + z.below(button) * 9 + (zn - jline).above(0) * 9 + arm * 9
        lines += [edge, (z - jhem).abs() + arm * 9 + leg.above(0.3) * 9, (zn - jline).abs() + (1 - body_j.above(0.01)) * 9 + arm * 9]
        if st in ("blazer", "coat"):     # notched lapels fold back from the opening
            lap = (ax - vw * 1.6 - 0.006).abs() + (1 - front) * 9 + z.below(J["pec_z"]) * 9 + (zn - jline).above(0) * 9 + arm * 9
            lines.append(lap)
        if sleeves is not None:
            lines.append((arm - 1.90).abs() * 0.12 + arm.below(0.1) * 9)
    return top, bottom
