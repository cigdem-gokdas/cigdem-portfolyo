"""Hareketler. Bilek ve ayakların yeri verilir, kol ve bacak açıları iki kemikli çözümle bulunur; ayak yerde kaymaz."""
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

import body as B
from geo import sstep

FPS = 30
V = lambda *p: Vector(p)
X, Y, Z = V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)
rot = lambda x=0, y=0, z=0: Quaternion(Z, np.radians(z)) @ Quaternion(Y, np.radians(y)) @ Quaternion(X, np.radians(x))
REST = Vector(B.D), Vector(B.PN)


def frame(d, n):
    d = d.normalized()
    n = (n - d * n.dot(d)).normalized()
    return Matrix((d, n, d.cross(n))).transposed()


def two(a, b, c, goal, hint):
    """Eklem a-b-c, ucu goal'e gitsin; -> iki kemiğin dönüşü (üst kemiğin dinlenme eksenlerinde)."""
    l1, l2 = (b - a).length, (c - b).length
    v = goal - a
    L = min(max(v.length, abs(l1 - l2) + .01), (l1 + l2) * .998)
    u = v.normalized()
    h = (hint - u * hint.dot(u)).normalized()
    x = (l1 * l1 - l2 * l2 + L * L) / (2 * L)
    k = a + u * x + h * max(0, l1 * l1 - x * x) ** .5
    q1 = (b - a).rotation_difference(k - a)
    q2 = (c - b).rotation_difference(q1.inverted() @ (a + u * L - k))
    return q1, q2


CURL = dict(open=(4, 2, 2, 2, 4), soft=(10, 16, 20, 24, 28), point=(48, -2, 74, 78, 80), fist=(45, 75, 78, 78, 78), spread=(-8, -4, -4, -4, -4))


def arm(w, d, n, curl="soft", hint=(.55, .6, -.55)):
    """w: bilek, d: elin yönü, n: avucun baktığı yön; hepsi +x dışarı olacak biçimde."""
    c = CURL[curl] if isinstance(curl, str) else curl
    return np.concatenate([w, d, n, c, hint]).astype(float)


HANG = arm((.196, -.026, .487), (.30, -.22, -.95), (-1, -.25, -.2))
BASE = dict(L=HANG, R=HANG, hip=np.zeros(3), hr=np.zeros(3), sp=np.zeros(3), ch=np.zeros(3), nk=np.zeros(3), hd=np.zeros(3), sh=np.zeros(2),
            fl=np.zeros(4), fr=np.zeros(4))                      # ayak: x, y, z kayması ve derece


def P(**k):
    return {a: np.array(b, float) for a, b in (BASE | k).items()}


def solve(p):
    q, off = {}, Vector(p["hip"])
    q["Hips"] = rot(*p["hr"])
    for b, k in (("Spine", .5), ("Spine1", .5)):
        q[b] = rot(*(p["sp"] * k))
    q["Spine2"] = rot(*p["ch"])
    q["Neck"] = rot(*(p["nk"] + p["hd"] * .3))
    q["Head"] = rot(*(p["hd"] * .7))
    for s, m, key, sh in (("Left", 1, "L", 0), ("Right", -1, "R", 1)):
        mir = lambda v: Vector((v[0] * m, v[1], v[2]))
        a = p[key]
        sq = rot(0, -m * p["sh"][sh], 0)
        q[s + "Shoulder"] = sq
        j = [mir(x) for x in (B.SH, B.EL, B.WR)]
        base = mir(B.BONES["LeftShoulder"][0])
        goal = base + sq.inverted() @ (mir(a[0:3]) - base)
        q1, q2 = two(*j, goal, sq.inverted() @ mir(a[14:17]))
        q[s + "Arm"], q[s + "ForeArm"] = q1, q2
        if m > 0:
            want = frame(Vector(a[3:6]), Vector(a[6:9])) @ frame(*REST).inverted()
        else:
            M = Matrix.Diagonal((-1, 1, 1))
            want = M @ (frame(Vector(a[3:6]), Vector(a[6:9])) @ frame(*REST).inverted()) @ M
        full = (sq @ q1 @ q2).inverted() @ want.to_quaternion()
        # bileğin burulmasının yarısını önkol taşır
        ax = (j[2] - j[1]).normalized()
        tw = Quaternion((full.w, *(ax * Vector((full.x, full.y, full.z)).dot(ax)))).normalized()
        if tw.w < 0:
            tw.negate()
        half = Quaternion().slerp(tw, .5)
        q[s + "ForeArm"] = q2 @ half
        q[s + "Hand"] = half.inverted() @ full
        axis = Vector(np.cross(B.D, B.PN))
        axis = Vector((axis.x, axis.y * m, axis.z * m))
        for f, c in zip(B.FING, a[9:14]):
            k = .55 if f == "Thumb" else 1
            for i in (1, 2):
                q[f"{s}Hand{f}{i}"] = Quaternion(axis, np.radians(c * k))
        f = p["fl" if m > 0 else "fr"]
        hip, kn, an = (mir(x) for x in (B.HIP, B.KN, B.AN))
        O = Vector(B.BONES["Hips"][0])
        g = an + Vector(f[:3])
        g = O + q["Hips"].inverted() @ (g - off - O)
        u, l = two(hip, kn, an, g, q["Hips"].inverted() @ V(m * .10, -1, 0))
        q[s + "UpLeg"], q[s + "Leg"] = u, l
        q[s + "Foot"] = (q["Hips"] @ u @ l).inverted() @ rot(min(f[3], 18) if f[3] > 0 else f[3])
        q[s + "ToeBase"] = rot(-max(0, f[3] - 18))
    return q, off


def keyed(keys):
    """[(saniye, poz)] arasında yumuşak geçiş."""
    ts = [k[0] for k in keys]
    def at(t):
        i = max(0, min(len(ts) - 2, int(np.searchsorted(ts, t, "right")) - 1))
        k = sstep(ts[i], ts[i + 1], t)
        return {n: keys[i][1][n] * (1 - k) + keys[i + 1][1][n] * k for n in BASE}
    return at


def add(p, **k):
    p = dict(p)
    for n, v in k.items():
        p[n] = p[n] + np.array(v, float)
    return p


S = lambda t, T, n=1, ph=0.: np.sin(2 * np.pi * (n * t / T + ph))


def breathe(p, t, T):
    lift = np.array([0, 0, .0016, *[0] * 14]) * S(t, T, 1)
    return add(p, ch=(.8 * S(t, T, 1, .1), 0, 0), L=lift, R=lift)


def idle(t, T=5.):
    sway = S(t, T, 1)
    return breathe(P(hip=(.006 * sway, 0, -.003), hr=(0, 1.1 * sway, 0), sp=(0, -1.6 * sway, 0), hd=(1.0 * S(t, T, 2, .2), 1.5 * S(t, T, 1, .3), 2.0 * S(t, T, 1, .1))), t, T)


STEP = .095


def walk(t, T=.8):
    p = t / T
    def foot(u):
        u %= 1
        if u < .5:
            k = u / .5
            return (0, -STEP + 2 * STEP * k, .012 * sstep(.72, 1, k), -14 * (1 - sstep(0, .22, k)) + 26 * sstep(.70, 1, k))
        k = (u - .5) / .5
        return (0, STEP - 2 * STEP * (k - np.sin(2 * np.pi * k) / 9), .012 * (1 - k) ** 2 + .040 * np.sin(np.pi * k) ** 1.3, 26 * (1 - sstep(0, .45, k)) - 14 * sstep(.6, 1, k))
    s, c2 = np.sin(2 * np.pi * p), np.cos(4 * np.pi * p)
    c = np.cos(2 * np.pi * p)                                      # p = 0: sol ayak önde
    L, R = HANG.copy(), HANG.copy()
    for a, k in ((L, c), (R, -c)):
        a[1] += .062 * k - .012
        a[2] += .016 * abs(k) + (.012 if k < 0 else 0) * abs(k)
        a[4] += .45 * k
    return P(L=L, R=R, fl=foot(p), fr=foot(p + .5), hip=(.007 * s, 0, -.013 - .006 * c2), hr=(2, -2.0 * s, 5 * c),
             sp=(2.0, 2.2 * s, -5 * c), ch=(0, .8 * s, -5 * c), hd=(-2 + 1.2 * c2, -.8 * s, 5 * c))


UPV = arm((.272, -.085, .768), (.22, -.12, 1), (.05, -1, -.1), "spread", (.8, .5, -.7))


def wave(t):
    p = keyed([(0, P()), (.45, P(R=UPV, sh=(0, 9), sp=(0, -3, 0), hd=(0, -6, 0))), (1.9, P(R=UPV, sh=(0, 9), sp=(0, -3, 0), hd=(0, -6, 0))), (2.4, P())])(t)
    k = sstep(.35, .55, t) * sstep(1.95, 1.7, t) * np.sin((t - .45) * 2 * np.pi * 2.1)
    r = np.zeros(17)
    r[0], r[3] = .020 * k, .62 * k
    return add(p, R=r, hd=(0, 2.0 * k * .5, 0))


def nod(t):
    k = np.sin(np.pi * np.clip(t / 1.3, 0, 1)) ** .8 * np.sin(2 * np.pi * t * 1.75)
    return P(hd=(13 * abs(k) * (1 if k > 0 else -.35), 0, 0), sp=(1.5 * k, 0, 0))


def shake(t):
    k = np.sin(np.pi * np.clip(t / 1.5, 0, 1)) ** .8 * np.sin(2 * np.pi * t * 1.6)
    return P(hd=(0, 0, 19 * k), ch=(0, 0, -2 * k))


READY = arm((.060, -.150, .700), (-.05, -1, .28), (-.75, .1, -.65), "point", (.8, .3, -.6))
PUSH = arm((.045, -.222, .725), (-.03, -1, .10), (-.75, .1, -.65), "point", (.8, .3, -.6))


def tap(t):
    a = P(R=READY, sh=(0, 3), sp=(1, 0, -4), hd=(3, 0, 0))
    b = P(R=PUSH, sh=(0, 6), sp=(5, 0, 8), ch=(0, 0, 5), hd=(3, 0, -8), hip=(0, -.012, -.004))
    return keyed([(0, P()), (.38, a), (.60, b), (.74, b), (.95, a), (1.35, P())])(t)


OPEN = arm((.165, -.135, .585), (.35, -.95, .30), (-.25, .25, 1), "open", (.6, .7, -.4))
SIDE = arm((.245, -.110, .625), (.80, -.60, .35), (-.2, .1, 1), "open", (.4, .7, -.5))
CHEST = arm((.040, -.128, .640), (-.75, -.35, .15), (0, 1, 0), "open", (.8, .1, -.5))
IDEA = arm((.150, -.140, .700), (.05, -.45, 1), (-.4, -.9, 0), "point", (.8, .5, -.6))


def loop(keys):
    k = keyed(keys)
    T = keys[-1][0]
    return lambda t: breathe(k(t), t, T / 2)


talk1 = loop([(0, P(L=OPEN, R=OPEN)), (.7, P(L=SIDE, R=OPEN, sp=(0, 2, 5), hd=(0, 3, 4))), (1.5, P(L=SIDE, R=OPEN, sp=(0, 2, 5), hd=(2, 3, 4))),
              (2.2, P(L=OPEN, R=SIDE, sp=(0, -2, -5), hd=(0, -4, -4))), (3.1, P(L=OPEN, R=SIDE, sp=(1, -2, -5), hd=(3, -4, -4))), (4.0, P(L=OPEN, R=OPEN))])
talk2 = loop([(0, P(R=IDEA, hd=(-2, 3, 0))), (.8, P(R=IDEA, hd=(3, 3, 2), sp=(2, 0, 3))), (1.5, P(R=OPEN, L=OPEN, hd=(0, -3, 0))), (2.5, P(R=SIDE, L=OPEN, hd=(1, -4, -5), sp=(0, -2, -5))),
              (3.3, P(R=CHEST, hd=(2, 4, 0))), (4.0, P(R=CHEST, hd=(0, 4, 2))), (4.8, P(R=IDEA, hd=(-2, 3, 0)))])


def cheer(t):
    U = arm((.258, -.050, .790), (.25, -.1, 1), (-.4, -1, 0), "fist", (.9, .4, -.3))
    a = P(L=OPEN, R=OPEN, hip=(0, 0, -.045), sp=(8, 0, 0), hd=(4, 0, 0))
    j = lambda h, tip: P(L=U, R=U, sh=(10, 10), hip=(0, 0, h), sp=(-4, 0, 0), hd=(-6, 0, 0), fl=(0, .0, h, tip), fr=(0, .0, h, tip))
    return keyed([(0, P()), (.30, a), (.52, j(.085, 30)), (.76, add(j(0, 0), hip=(0, 0, -.03))), (.98, j(.06, 25)), (1.22, add(j(0, 0), hip=(0, 0, -.02))), (1.8, P())])(t)


present = keyed([(0, P()), (.5, P(L=SIDE, sp=(0, 2, 6), hd=(0, 5, 10))), (1.5, P(L=SIDE, sp=(0, 2, 6), hd=(2, 5, 0))), (2.0, P())])

CLIPS = {"Idle": (idle, 5.), "Walk": (walk, .8), "Wave": (wave, 2.4), "Nod": (nod, 1.3), "Shake": (shake, 1.5), "Tap": (tap, 1.35),
         "Talk1": (talk1, 4.), "Talk2": (talk2, 4.8), "Cheer": (cheer, 1.8), "Present": (present, 2.)}


def put(arm_, p):
    q, off = solve(p)
    for b, v in q.items():
        pb = arm_.pose.bones[b]
        pb.rotation_mode = "QUATERNION"
        r = pb.bone.matrix_local.to_quaternion()
        n = r.inverted() @ v @ r
        if n.dot(pb.rotation_quaternion) < 0:
            n.negate()
        pb.rotation_quaternion = n
    h = arm_.pose.bones["Hips"]
    h.location = h.bone.matrix_local.to_quaternion().inverted() @ off
    return q


def build(arm_):
    ad = arm_.animation_data_create()
    bpy.context.scene.render.fps = FPS
    for name, (fn, T) in CLIPS.items():
        act = bpy.data.actions.new(name)
        ad.action = act
        n = round(T * FPS)
        for f in range(0, n + 1, 2 if n % 2 == 0 else 1):
            q = put(arm_, fn(f / FPS))
            for b in q:
                arm_.pose.bones[b].keyframe_insert("rotation_quaternion", frame=f)
            arm_.pose.bones["Hips"].keyframe_insert("location", frame=f)
        tr = ad.nla_tracks.new()
        tr.name = name
        tr.strips.new(name, 0, act).name = name
        tr.mute = True
        ad.action = None
    put(arm_, P())
