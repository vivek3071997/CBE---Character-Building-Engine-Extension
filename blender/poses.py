"""Original procedural animation: stick-figure key poses solved onto the skeleton.

Directions are (forward, outward, up). Arm directions are relative to the chest; ankles are offsets from the
neutral stance in leg lengths (relative to the hips when legs="hips"). Angles are degrees, pitch + = lean forward,
yaw + = turn to the character's left."""
import math
import numpy as np
from mathutils import Matrix, Vector, Quaternion
from body import MIX

BASE = dict(hf=0, hu=0, hl=0, hp=0, hy=0, hr=0, sp=0, sy=0, sr=0, np=0, ny=0,
            lu=(.04, .30, -1), lf=(.30, .10, -1), ru=(.04, .30, -1), rf=(.30, .10, -1), lc=.35, rc=.35, lw=0, rw=0, lx=0, rx=0, bx=0,
            la=(0, .03, 0), ra=(0, .03, 0), lp=0, rp=0, lk=.12, rk=.12)


def P(base=None, **k):
    d = dict(base or BASE)
    d.update(k)
    return d


STANCE = P(la=(.02, .10, 0), ra=(-.05, .10, 0), hu=-.022, sp=-4, np=3, lu=(-.06, .46, -1), lf=(.42, -.04, -1), ru=(-.06, .46, -1), rf=(.42, -.04, -1), lc=.75, rc=.75, lk=.25, rk=.25)
HEROIC = P(STANCE, la=(.04, .15, 0), ra=(-.06, .15, 0), hu=-.035, lu=(-.12, .95, -.75), lf=(.42, -.85, -.62), ru=(-.12, .95, -.75), rf=(.42, -.85, -.62), lc=.95, rc=.95, sp=-7)
GUARD = P(la=(.20, .06, 0), ra=(-.24, .12, .012), rp=12, hu=-.075, hy=-32, sy=-8, ny=36, sp=8, np=-2, lk=.2, rk=.45,
          lu=(.72, .22, -.72), lf=(.62, -.22, .85), ru=(.30, .32, -.95), rf=(.62, -.40, .85), lc=1, rc=1)


def run(t):
    a = 2 * math.pi * t
    def leg(ph):
        s, c = math.sin(ph), math.cos(ph)
        # stance sweeps back on the ground, recovery folds the heel up and drives the knee forward
        return (.04 + .56 * c, .0, max(0, s) ** 1.15 * .50 + max(0, -c) * .10), 34 * max(0, -c) * 1.25 + 22 * max(0, s) - 14 * max(0, c)
    (lf, lp), (rf, rp) = leg(a), leg(a + math.pi)
    s = math.cos(a)
    def arm(k):   # k = +1 when this arm is forward
        return (.95 * k + .05, .26, -.85), (.75 + .55 * k, -.18 - .1 * k, .42 + .55 * k)
    lu, lfo = arm(-s)
    ru, rfo = arm(s)
    return P(la=lf, ra=rf, lp=lp, rp=rp, hu=-.055 + .035 * math.cos(2 * a + .6), hf=0, hp=13, sp=9, np=-14, hy=-9 * s, sy=21 * s, ny=-12 * s, hr=4 * math.sin(a),
             lu=lu, lf=lfo, ru=ru, rf=rfo, lc=.85, rc=.85, lk=.06, rk=.06)


def idle(t):
    b = math.sin(2 * math.pi * t)
    return P(STANCE, hu=-.022 + .004 * b, sp=-4 - 1.4 * b, np=3 + 1.0 * b, lu=(-.06 - .02 * b, .46 + .025 * b, -1), ru=(-.06 - .02 * b, .46 + .025 * b, -1))


def guard(t):
    b, c = math.sin(2 * math.pi * t), math.cos(4 * math.pi * t)
    return P(GUARD, hu=-.075 + .012 * c, hf=.012 * b, sp=8 + 1.5 * b, lu=(.72 + .04 * b, .22, -.72 + .05 * c), ru=(.30 - .03 * b, .32, -.95 + .04 * c))


def hover(t):
    b = math.sin(2 * math.pi * t)
    return P(hu=.10 + .015 * b, hp=2, sp=-6 - b, np=8, legs="hips", la=(-.03, .0, .02), ra=(.05, .02, .22 + .01 * b), lp=48, rp=52, lk=.1, rk=.3,
             lu=(-.10, .62 + .03 * b, -1), lf=(.30, .20, -1), ru=(-.10, .62 + .03 * b, -1), rf=(.30, .20, -1), lc=.45, rc=.45)


def fly(t):
    b = math.sin(2 * math.pi * t)
    return P(hu=.10 + .014 * b, hp=66, hy=-14, sp=-12 + b, sy=-16, np=-36, ny=30, hr=7, legs="hips", la=(-.03, .0, .0), ra=(.24, .06, .40 + .02 * b), lp=58, rp=60, lk=.05, rk=.25,
             lu=(.50, .50, 1.0), lf=(.42, .44, 1.0), lx=.14, ru=(-.60, .60, -.70), rf=(.25, .25, -1), lc=1, rc=1, bx=.05)


# one-shot actions: [(time 0..1, pose)], eased between keys
PUNCH = [(0, GUARD),
         (.24, P(GUARD, hu=-.105, hf=-.035, hy=-56, sy=-34, ny=78, bx=-.05, ru=(-.55, .42, -.70), rf=(.62, -.10, .55), lu=(.88, .16, -.42), sp=5)),
         (.44, P(GUARD, hu=-.10, hf=.17, hy=22, sy=36, ny=-46, sp=16, rx=.17, bx=.05, ru=(1, -.10, -.02), rf=(1, -.06, .04), rw=0, lu=(-.18, .40, -.85), lf=(.72, -.32, .58), rp=44, ra=(-.24, .10, .035), la=(.28, .08, 0))),
         (.60, P(GUARD, hu=-.10, hf=.18, hy=26, sy=38, ny=-50, sp=17, rx=.06, bx=.03, ru=(1, -.14, -.03), rf=(1, -.10, .02), lu=(-.18, .40, -.85), lf=(.72, -.32, .58), rp=46, ra=(-.24, .10, .04), la=(.28, .08, 0))),
         (1, GUARD)]
KICK = [(0, GUARD),
        (.22, P(GUARD, hu=-.09, hy=-6, sy=-16, ny=20, sp=10, ra=(-.05, .06, .30), rp=36, rk=.3, lu=(.6, .30, -.75))),
        (.40, P(GUARD, hu=-.02, hf=.05, hy=74, hr=30, sy=-34, ny=-40, sp=-10, legs="mix", ra=(.02, .92, .62), rp=34, rk=1.0, la=(.08, .02, .02), lp=14, lu=(.55, .55, -.6), lf=(.7, -.3, .7), ru=(-.55, .62, -.6), rf=(.1, .1, -1), np=4)),
        (.56, P(GUARD, hu=-.02, hf=.06, hy=82, hr=33, sy=-38, ny=-42, sp=-11, legs="mix", ra=(.02, .98, .66), rp=36, rk=1.0, la=(.08, .02, .02), lp=14, lu=(.55, .55, -.6), lf=(.7, -.3, .7), ru=(-.6, .66, -.5), rf=(.1, .1, -1), np=4)),
        (.78, P(GUARD, hu=-.08, hy=8, sy=-10, ny=4, sp=8, ra=(.0, .10, .30), rp=34)),
        (1, GUARD)]
BLOCK = [(0, GUARD),
         (.35, P(GUARD, hu=-.13, hf=-.05, sp=17, np=10, lu=(.86, -.02, -.30), lf=(.30, -.42, 1), ru=(.80, .02, -.42), rf=(.36, -.46, 1))),
         (.65, P(GUARD, hu=-.14, hf=-.08, sp=18, np=11, lu=(.84, -.02, -.32), lf=(.24, -.42, 1), ru=(.78, .02, -.44), rf=(.30, -.46, 1))),
         (1, GUARD)]
HIT = [(0, GUARD),
       (.20, P(GUARD, hu=-.07, hf=-.13, hp=-12, sp=-32, np=-26, bx=.06, hy=-8, sy=-18, ny=-20, lu=(.62, .85, -.1), lf=(.8, .2, .35), ru=(.35, .95, -.15), rf=(.8, .3, .25), lc=.3, rc=.3, la=(.22, .06, .07), lp=-14)),
       (.45, P(GUARD, hu=-.12, hf=-.20, hp=-4, sp=-10, np=-6, hy=-14, sy=-14, ny=4, lu=(.55, .65, -.4), lf=(.8, .1, .3), ru=(.1, .8, -.5), rf=(.7, .2, .1), la=(.10, .08, 0), ra=(-.42, .14, .02), rp=20)),
       (1, GUARD)]
LEAP = [(0, STANCE),
        (.20, P(hu=-.32, hf=-.03, hp=34, sp=24, np=-28, bx=-.06, lu=(-.95, .32, -.55), lf=(-.45, .1, -.9), ru=(-.95, .32, -.55), rf=(-.45, .1, -.9), la=(.06, .08, 0), ra=(-.06, .08, 0), lk=.3, rk=.3, lc=.8, rc=.8)),
        (.38, P(hu=.06, hp=10, sp=-11, np=-6, bx=.09, rx=.12, la=(-.10, .02, .05), ra=(-.16, .02, .05), lp=58, rp=60, ru=(.42, .20, 1), rf=(.25, 0, 1), lu=(-.22, .55, -.8), lf=(.3, .2, -.9), rc=1, lc=.8)),
        (.62, P(hu=.08, hp=20, sp=-4, np=-12, la=(.24, .05, .42), ra=(-.34, .05, .22), lp=26, rp=62, ru=(.42, .24, 1), rf=(.28, 0, 1), lu=(-.35, .75, -.55), lf=(.2, .3, -.8), rc=1, lc=.8, lk=.15)),
        (1, P(hu=.02, hp=12, sp=4, np=-6, la=(.16, .08, .30), ra=(-.10, .08, .20), lp=22, rp=34, ru=(-.1, .95, .30), rf=(.3, .4, .7), lu=(-.1, .95, .22), lf=(.3, .4, .6), rc=.5, lc=.5, lk=.3, rk=.3))]
LANDED = P(hu=-.56, hf=.02, hp=36, sp=30, np=-40, hy=6, sy=-14, bx=-.05, la=(.26, .24, 0), ra=(-.34, .20, .055), rp=62, lk=.65, rk=.35,
           ru=(.91, .10, -.44), rf=(.97, -.02, -.30), lu=(-.78, .80, -.22), lf=(-.55, .75, .05), rc=1, lc=.5)
LAND = [(0, LEAP[-1][1]),
        (.22, LANDED),
        (.62, P(LANDED, hu=-.49, sp=20, np=-38)),
        (1, STANCE)]

# name: (frames, frames per second, loop, wind (forward headwind, up), pose function or keys, contact time 0..1)
CLIPS = {
    "idle": (10, 6, True, (0.6, 0), idle, None), "stance": (1, 1, False, (1.2, 0), [(0, HEROIC), (1, HEROIC)], None),
    "guard": (8, 8, True, (0.8, 0), guard, None), "run": (12, 16, True, (9, .5), run, None),
    "hover": (10, 8, True, (1.6, 3.0), hover, None), "fly": (10, 12, True, (24, 6), fly, None),
    "punch": (10, 14, False, (1.5, 0), PUNCH, .44), "kick": (11, 14, False, (1.5, 0), KICK, .42),
    "block": (7, 14, False, (1, 0), BLOCK, .35), "hit": (8, 14, False, (-2, 0), HIT, None),
    "leap": (10, 14, False, (1.5, -2), LEAP, .30), "land": (10, 12, False, (1, 5), LAND, .2),
}


SLOW_LOOPS = ("idle", "guard", "hover")


def timing(clip, fps=None, loop_fps=None):
    """Frames and frame rate for a clip. With a rate set, the clip keeps its length and gains in-between frames."""
    n, f, loop = CLIPS[clip][:3]
    rate = loop_fps if clip in SLOW_LOOPS and loop_fps else fps
    if n <= 1 or not rate:
        return n, f
    return max(2, round(n / f * rate)), rate


def lerp_pose(a, b, t):
    out = {}
    for k in {**a, **b}:
        x, y = a.get(k, b.get(k)), b.get(k, a.get(k))
        if isinstance(x, str) or isinstance(y, str):
            out[k] = a.get(k) if t < .5 else b.get(k)
        elif isinstance(x, tuple):
            out[k] = tuple(p + (q - p) * t for p, q in zip(x, y))
        else:
            out[k] = x + (y - x) * t
    return out


FLIP = False        # perform for a camera on the other side: characters facing left mirror every action


def mirror(p):
    out = dict(p)
    for k in ("u", "f", "c", "w", "x", "a", "p", "k"):
        out["l" + k], out["r" + k] = p["r" + k], p["l" + k]
    for k in ("hl", "hy", "hr", "sy", "sr", "ny"):
        out[k] = -p[k]
    if p.get("legs") == "mix": out["legs"] = "mixl"
    return out


def pose_at(clip, t):
    p = _pose_at(clip, t)
    return mirror(p) if FLIP else p


def _pose_at(clip, t):
    src = CLIPS[clip][4]
    if callable(src):
        return src(t % 1.0)
    for (t0, a), (t1, b) in zip(src, src[1:]):
        if t <= t1:
            u = (t - t0) / (t1 - t0)
            return lerp_pose(a, b, u * u * (3 - 2 * u))
    return src[-1][1]


def unit(v):
    v = np.asarray(v, float)
    return v / (np.linalg.norm(v) + 1e-12)


def basis(a, h):
    """Right-handed frame from a main direction and an approximate hinge."""
    a = unit(a)
    h = unit(np.asarray(h) - a * np.dot(h, a))
    return np.stack([a, h, np.cross(a, h)], 1)


def rx(d): c, s = math.cos(math.radians(d)), math.sin(math.radians(d)); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
def ry(d): c, s = math.cos(math.radians(d)), math.sin(math.radians(d)); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
def rz(d): c, s = math.cos(math.radians(d)), math.sin(math.radians(d)); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def axis_rot(ax, deg):
    return np.array(Matrix.Rotation(math.radians(deg), 3, Vector(ax)))


class Poser:
    def __init__(self, rig):
        self.rig = rig
        self.rest = {b.name[len(MIX):]: np.array(b.matrix_local) for b in rig.data.bones}
        self.parent = {b.name[len(MIX):]: b.parent.name[len(MIX):] if b.parent else None for b in rig.data.bones}
        self.order = [b.name[len(MIX):] for b in rig.data.bones]
        self.head = {k: m[:3, 3] for k, m in self.rest.items()}
        self.tail = {b.name[len(MIX):]: np.array(b.tail_local) for b in rig.data.bones}
        h = self.head
        self.leg = np.linalg.norm(h["LeftUpLeg"] - h["LeftLeg"]) + np.linalg.norm(h["LeftLeg"] - h["LeftFoot"])
        self.curl = {}
        for s in ("Left", "Right"):
            for f in ("Index", "Middle", "Ring", "Pinky", "Thumb"):
                p = [h[f"{s}Hand{f}{i}"] for i in (1, 2, 3)] + [self.tail[f"{s}Hand{f}3"]]
                across = unit(h[f"{s}HandPinky1"] - h[f"{s}HandIndex1"])
                d = unit(p[3] - p[0])
                palm = unit(np.cross(d, across)) * (1 if s == "Left" else -1)
                # fingers already bend slightly toward the palm at rest: use that to fix the sign
                q = [h[f"{s}HandMiddle{i}"] for i in (1, 2, 3)] + [self.tail[f"{s}HandMiddle3"]]
                bend = unit(q[3] - q[2]) - unit(q[1] - q[0])
                if np.dot(bend, palm) < 0:
                    palm = -palm
                self.curl[s + f] = unit(np.cross(d, palm))
                if f == "Thumb":
                    self.curl[s + "ThumbIn"] = unit(np.cross(d, unit(across - unit(q[1] - q[0]) * .25)))

    def solve(self, p):
        h, D = self.head, {}
        stretch = self.stretch = {}
        L = self.leg
        dirv = lambda v, sg: np.array([sg * v[1], -v[0], v[2]])
        hips = rz(p["hy"]) @ rx(p["hp"]) @ ry(p["hr"])
        spine = lambda k: rz(p["hy"] + p["sy"] * k) @ rx(p["hp"] + p["sp"] * k) @ ry(p["hr"] * (1 - .6 * k) + p["sr"] * k)
        D["Hips"] = hips
        for b, k in (("Spine", .25), ("Spine1", .6), ("Spine2", 1.0)):
            D[b] = spine(k)
        for b in ("Spine", "Spine1", "Spine2"):
            stretch[b] = p["bx"]
        chest = D["Spine2"]
        D["Neck"] = rz(p["hy"] + p["sy"] + p["ny"] * .4) @ rx(p["hp"] + p["sp"] + p["np"] * .4) @ ry(p["hr"] * .3)
        D["Head"] = rz(p["hy"] + p["sy"] + p["ny"]) @ rx(p["hp"] + p["sp"] + p["np"])
        root = h["Hips"] + np.array([p["hl"], -p["hf"], p["hu"]]) * L
        for s, sg, c in (("Left", 1, "l"), ("Right", -1, "r")):
            u, f = unit(dirv(p[c + "u"], sg)), unit(dirv(p[c + "f"], sg))
            ru, rf = unit(h[s + "ForeArm"] - h[s + "Arm"]), unit(h[s + "Hand"] - h[s + "ForeArm"])
            hr = np.cross(ru, rf)            # the elbow's own hinge at rest
            hp = np.cross(u, f)
            if np.linalg.norm(hp) < .12:     # nearly straight: keep the natural hinge
                hp = hp + basis(u, np.cross(u, np.array([0, -1, 0.3])))[:, 1] * .12
            Ru = chest @ basis(u, hp) @ basis(ru, hr).T
            Rf = chest @ basis(f, hp) @ basis(rf, hr).T
            lift = max(0.0, u[2]) * 26 + max(0.0, u[1] * -1) * 6
            D[s + "Shoulder"] = chest @ ry(-sg * lift) @ rz(-sg * max(0.0, -u[1]) * 12)
            D[s + "Arm"], D[s + "ForeArm"] = Ru, Rf
            stretch[s + "Arm"] = stretch[s + "ForeArm"] = p[c + "x"]
            # straighten the wrist's rest bend when making a fist
            hd = Rf @ axis_rot(self.curl[s + "Middle"], p[c + "w"])
            D[s + "Hand"] = hd
            for fn in ("Index", "Middle", "Ring", "Pinky", "Thumb"):
                acc = hd
                full = (62, 88, 62) if fn != "Thumb" else (34, 46, 50)
                for i in (1, 2, 3):
                    acc = acc @ axis_rot(self.curl[s + (fn if fn != "Thumb" else "ThumbIn")], full[i - 1] * p[c + "c"])
                    D[f"{s}Hand{fn}{i}"] = acc
            # leg: two-bone IK toward the ankle target
            up, lo, ft = h[s + "UpLeg"], h[s + "Leg"], h[s + "Foot"]
            off = np.array([sg * p[c + "a"][1], -p[c + "a"][0], p[c + "a"][2]]) * L
            hipj = root + hips @ (up - h["Hips"])
            mode = p.get("legs")
            local = mode == "hips" or (mode == "mix" and c == "r") or (mode == "mixl" and c == "l")
            tgt = hipj + (hips @ (ft + off - up)) if local else ft + off
            frame = hips if local else rz(p["hy"] * .55)
            a, b = np.linalg.norm(lo - up), np.linalg.norm(ft - lo)
            d = tgt - hipj
            n = np.linalg.norm(d)
            ext = min(max(n / ((a + b) * .985), 1), 1.16)      # rubber legs lengthen a little before they lock
            a, b = a * ext, b * ext
            stretch[s + "UpLeg"] = stretch[s + "Leg"] = ext - 1
            n = min(n, (a + b) * .9995)
            d = unit(d)
            pole = frame @ np.array([sg * p[c + "k"], -1, .15])
            pole = unit(pole - d * np.dot(pole, d))
            cosA = np.clip((a * a + n * n - b * b) / (2 * a * n), -1, 1)
            knee = hipj + a * (d * cosA + pole * math.sqrt(1 - cosA ** 2))
            ank = hipj + d * n
            du, dl = unit(knee - hipj), unit(ank - knee)
            hinge = unit(np.cross(d, pole))
            rest_h = unit(np.cross(unit(ft - up), np.array([0, -1, 0])))
            D[s + "UpLeg"] = basis(du, hinge) @ basis(unit(lo - up), rest_h).T
            D[s + "Leg"] = basis(dl, hinge) @ basis(unit(ft - lo), rest_h).T
            D[s + "Foot"] = frame @ rz(sg * 10) @ rx(p[c + "p"])
            D[s + "ToeBase"] = frame @ rz(sg * 10) @ rx(p[c + "p"] - (min(28, p[c + "p"]) if not local and off[2] < .10 * L else 0))
        P4 = {}
        for b in self.order:
            par = self.parent[b]
            m = np.eye(4)
            if par is None:
                m[:3, 3] = root
            else:
                Dp = P4[par][:3, :3] @ self.rest[par][:3, :3].T
                m[:3, 3] = P4[par][:3, 3] + Dp @ (h[b] - h[par])
            m[:3, :3] = D.get(b, P4[par][:3, :3] @ self.rest[par][:3, :3].T if par else np.eye(3)) @ self.rest[b][:3, :3]
            P4[b] = m
        return P4

    def apply(self, p):
        P4 = self.solve(p)
        for b, m in P4.items():
            par = self.parent[b]
            base = self.rest[b] if par is None else P4[par] @ np.linalg.inv(self.rest[par]) @ self.rest[b]
            pb = self.rig.pose.bones[MIX + b]
            pb.rotation_mode = "QUATERNION"
            pb.bone.inherit_scale = "NONE"
            pb.matrix_basis = Matrix((np.linalg.inv(base) @ m).tolist())
            e = self.stretch.get(b, 0)
            pb.scale = (1 / math.sqrt(1 + e), 1 + e, 1 / math.sqrt(1 + e))     # longer means thinner, like rubber
        return P4
