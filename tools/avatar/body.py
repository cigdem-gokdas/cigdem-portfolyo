"""Gövde: yün panço kazak, siyah pantolon, çizme, boyun, kolye, eller. Hepsi uzaklık alanından."""
import numpy as np
from geo import A, along, ball, box, egg, grid_faces, lin, mesh, mix, paint, pill, skin_of, smax, smin, sstep, weights
from head import SKIN

SH, EL, WR = A([.078, .004, .690]), A([.150, .010, .588]), A([.212, -.004, .492])     # sol omuz, dirsek, bilek (A duruşu)
HIP, KN, AN = A([.050, .0, .425]), A([.055, -.004, .235]), A([.057, .006, .052])
flipx = lambda p: A([-p[0], p[1], p[2]])
D = (WR - EL) / np.linalg.norm(WR - EL)                                              # elin yönü
FW = A([0, -1., 0]) - D * (A([0, -1., 0]) @ D)
FW /= np.linalg.norm(FW)                                                             # başparmak yönü
PN = np.cross(D, FW)
PN = PN if PN[0] < 0 else -PN                                                        # avuç gövdeye bakar


HS = 1.17                                                                            # çizgi film eli


def hp(d, f, p=0.):
    return WR + (D * d + FW * f + PN * p) * HS


FING = {  # ad: kök, orta, uç, yarıçap
    "Thumb": (hp(.016, .019, .003), hp(.032, .034, .007), hp(.045, .041, .009), .0092 * HS),
    "Index": (hp(.050, .0185), hp(.068, .0215, .001), hp(.086, .023, .005), .0082 * HS),
    "Middle": (hp(.053, .0055), hp(.073, .0065, .001), hp(.092, .0065, .005), .0084 * HS),
    "Ring": (hp(.051, -.0075), hp(.069, -.0085, .001), hp(.086, -.0095, .005), .0080 * HS),
    "Pinky": (hp(.046, -.0195), hp(.060, -.0225, .001), hp(.074, -.0245, .005), .0073 * HS),
}

BONES = {"Hips": (A([0, .0, .43]), A([0, 0, .50]), .11, None), "Spine": (A([0, 0, .50]), A([0, 0, .57]), .11, "Hips"),
         "Spine1": (A([0, 0, .57]), A([0, 0, .64]), .10, "Spine"), "Spine2": (A([0, 0, .64]), A([0, .002, .725]), .09, "Spine1"),
         "Neck": (A([0, .004, .725]), A([0, .004, .790]), .04, "Spine2"), "Head": (A([0, .004, .790]), A([0, .004, 1.15]), .15, "Neck")}
for s, m in (("Left", lambda p: p), ("Right", flipx)):
    BONES[s + "Shoulder"] = (m(A([.020, .002, .705])), m(SH), .05, "Spine2")
    BONES[s + "Arm"] = (m(SH), m(EL), .046, s + "Shoulder")
    BONES[s + "ForeArm"] = (m(EL), m(WR), .046, s + "Arm")
    BONES[s + "Hand"] = (m(WR), m(hp(.05, 0)), .024, s + "ForeArm")
    for f, (a, b, c, r) in FING.items():
        BONES[f"{s}Hand{f}1"] = (m(a), m(b), r, s + "Hand")
        BONES[f"{s}Hand{f}2"] = (m(b), m(c), r, f"{s}Hand{f}1")
    BONES[s + "UpLeg"] = (m(HIP), m(KN), .05, "Hips")
    BONES[s + "Leg"] = (m(KN), m(AN), .045, s + "UpLeg")
    BONES[s + "Foot"] = (m(AN), m(A([.060, -.062, .022])), .035, s + "Leg")
    BONES[s + "ToeBase"] = (m(A([.060, -.062, .022])), m(A([.061, -.105, .020])), .03, s + "Foot")

WOOL, LINE, INK, BLACK = lin("#5d5f6b"), lin("#bcd0ea"), lin("#26252c"), lin("#1f1e25")
INNER = lin("#2a2930")


def sym(p):
    q = p.copy()
    q[..., 0] = np.abs(q[..., 0])
    return q


def cone(p, prof, fold=0.):
    """Yükseklikle değişen elips kesit. prof: (z, a, b)"""
    z = p[..., 2]
    zs, a_, b_ = zip(*prof)
    a, b = np.interp(z, zs, a_), np.interp(z, zs, b_)
    if fold:
        ph = np.arctan2(p[..., 1], p[..., 0])
        w = 1 + fold * sstep(.68, .46, z) * (np.sin(5 * ph + 1.0) * .6 + np.sin(9 * ph + 2.1 + 6 * z) * .4)
        a, b = a * w, b * w
    k = np.sqrt((p[..., 0] / a) ** 2 + (p[..., 1] / b) ** 2)
    return (k - 1) * np.minimum(a, b) * .92


BODY = [(.40, .148, .118), (.47, .138, .112), (.56, .120, .101), (.63, .104, .090), (.68, .086, .074), (.705, .062, .058), (.735, .040, .044)]
SL_A, SL_B = SH + A([-.012, 0, -.004]), WR + D * -.012


def sleeve(q, grow=0.):
    t, d = along(q, SL_A, SL_B)
    ph = np.arctan2((q - SL_A) @ PN, (q - SL_A) @ FW)
    r = .044 + .020 * t ** 1.5 + .0022 * t * np.sin(4 * ph + 1) + .0016 * np.sin(t * 24 + ph) * sstep(.25, .5, t) * sstep(.95, .7, t)
    return d - r - grow, t


def poncho(p):
    q = sym(p)
    torso = smax(cone(p, BODY, .05), .432 - .010 * np.cos(2 * np.arctan2(p[..., 1], p[..., 0])) - p[..., 2], .010)
    s, _ = sleeve(q)
    cut = (q - WR) @ D + .004                                                    # kol ağzı
    s = smax(s, cut, .008)
    d = smin(torso, s, .035)
    si, _ = sleeve(q, -.009)
    d = smax(d, -smax(si, -((q - WR) @ D + .046), .006), .005)
    d = smax(d, -smax(cone(p, BODY, .05) + .010, p[..., 2] - .475, .006), .006)
    # yaka: dik duran, önde açılan
    z = p[..., 2]
    rr = np.interp(z, [.69, .715, .765], [.058, .062, .081])
    k = np.sqrt((p[..., 0] / rr) ** 2 + ((p[..., 1] - .006) / (rr * .92)) ** 2)
    col = np.abs((k - 1) * rr) - .0058
    top = .758 - .030 * sstep(.02, -.07, p[..., 1])
    col = smax(smax(col, z - top, .006), .688 - z, .004)
    d = smin(d, col, .014)
    d = smax(d, -smax(smax(k - 1, .60 - k * 0 - z, .001) * .05, -1 * (z - .660), .004), .006)
    v = np.abs(p[..., 0]) - np.interp(z, [.628, .70, .765], [-.001, .021, .050])       # V açıklık
    d = smax(d, -smax(v, p[..., 1] + .010, .004), .007)
    return d


def under(p):
    d = smax(cone(p, [(.40, .10, .08), (.60, .092, .080), (.68, .074, .064), (.710, .052, .049), (.735, .036, .038)]), p[..., 2] - .722, .006)
    return smax(d, .50 - p[..., 2], .01)


def neck(p):
    return smax(pill(p, (0, .006, .69), (0, .010, .83), .031, .031), p[..., 2] - .795, .004)


def legs(p):
    q = sym(p)
    d = smin(pill(q, HIP + A([0, 0, .03]), KN, .052, .039), pill(q, KN, AN + A([0, 0, .06]), .039, .031), .02)
    d = smin(d, egg(p, (0, .002, .455), (.098, .078, .050)), .03)
    z = p[..., 2]
    return d + .0010 * np.sin(z * 170 + 4 * p[..., 0] / .05) * sstep(.10, .03, np.abs(z - .235))


def boot(p):
    q = sym(p)
    z = q[..., 2]
    c = A([.056, .004])
    r = np.interp(z, [.05, .10, .16, .245], [.040, .041, .046, .050]) + .0011 * np.sin(z * 210) * sstep(.13, .075, z)
    k = np.hypot(q[..., 0] - c[0], q[..., 1] - c[1]) - r
    shaft = smax(smax(k, z - .243 - .10 * (q[..., 1] - .004), .004), .03 - z, .004)
    shaft = smax(shaft, -smax(k + .0075, .222 - z, .003), .003)
    foot = pill(q, (.057, .006, .058), (.059, -.066, .044), .041, .037)
    d = smin(shaft, foot, .034)
    return smax(d, .026 - z, .004)


def sole(p):
    q = sym(p)
    o = smin(egg(q, (.059, -.050, .02), (.045, .063, .06)), egg(q, (.057, .010, .02), (.044, .049, .06)), .02)
    z = q[..., 2]
    d = smax(o, np.abs(z - .016) - .0145, .005)
    d = smax(d, -box(q, (.058, -.018, .0), (.08, .013, .0085), .003), .003)       # topuk boşluğu
    cl = np.abs(np.mod(q[..., 1] + .008, .0165) - .00825) - .0022
    return smax(d, -smax(cl, z - .007, .002), .002)


def hand(q):
    c = hp(.030, -.001)
    r = q - c
    u = np.stack([r @ D, r @ FW, r @ PN], -1)
    d = egg(u, (0, 0, 0), (.031 * HS, .0275 * HS, .0135 * HS))
    d = smin(d, pill(q, WR - D * .035, hp(.012, 0), .0185, .0200), .018)
    for a, b, c_, rr in FING.values():
        f = smin(pill(q, a, b, rr * 1.02, rr), pill(q, b, c_, rr, rr * .92), .003)
        d = smin(d, f, .0055 if rr < .0104 else .010)
    return d


def free(v, w):
    """Kolun ucu yalnız kola bağlı: kol kalkınca gövdeye yapışmaz."""
    d, t = sleeve(sym(v))
    on = sstep(.22, .55, t) * sstep(.014, .004, d)
    for b in ("Hips", "Spine", "Spine1", "Spine2", "LeftShoulder", "RightShoulder"):
        w[b] = w[b] * (1 - on)
    return w


def build():
    out = []
    wool, skin = paint("Wool", .92, spec=.2), paint("Skin2", .52, spec=.35)
    leather, cloth, gold = paint("Leather", .36, spec=.5), paint("Cloth", .85, spec=.25), paint("Gold", .3)
    P = lambda names: names
    v, f = skin_of(poncho, (-.31, -.16, .41), (.31, .16, .78), .0042, 4)
    q = sym(v)
    s, t = sleeve(q, -.0045)
    ink = np.tile(WOOL, (len(v), 1)) * 1.
    inside_sl = (s < 0) & ((q - WR) @ D > -.05)
    inside_h = (cone(v, BODY, .05) < -.0055) & (v[:, 2] < .478) & (q[:, 0] < .15)
    rr = np.interp(v[:, 2], [.69, .715, .765], [.058, .062, .081])
    k = (np.sqrt((v[:, 0] / rr) ** 2 + ((v[:, 1] - .006) / (rr * .92)) ** 2) - 1) * rr
    lin_c = (k < -.0010) & (v[:, 2] > .640) & (q[:, 0] < .09)
    lin_t = sstep(.0012, -.0010, k) * (v[:, 2] > .64) * (q[:, 0] < .09)
    ink = mix(ink, LINE, np.maximum(lin_t, np.maximum(inside_sl, inside_h) * .9))
    N = ["Hips", "Spine", "Spine1", "Spine2"] + [s_ + b for s_ in ("Left", "Right") for b in ("Shoulder", "Arm", "ForeArm")]
    w = weights(v, BONES, N, 6)
    for s_, sg in (("Left", 1), ("Right", -1)):                                   # etek ucu kola yapışmasın
        far = sstep(.09, .13, sg * v[:, 0])
        near = sstep(.012, -.004, sleeve(q)[0] - .004)
        for b in ("Arm", "ForeArm"):
            w[s_ + b] = w[s_ + b] * np.maximum(near, .02) * (sg * v[:, 0] > .02)
    free(v, w)
    out.append(mesh("Poncho", v, f, ink, wool, w))
    # battaniye dikişi
    sv, sf, sw = [], [], []
    def stitch(a, b):
        a, b = A(a), A(b)
        ax = (b - a) / np.linalg.norm(b - a)
        u = np.cross(ax, A([.3, .2, .9])); u /= np.linalg.norm(u)
        w_ = np.cross(ax, u)
        th = np.linspace(0, 2 * np.pi, 6, endpoint=False)
        r = lambda c, rad: c + rad * (np.cos(th)[:, None] * u + np.sin(th)[:, None] * w_)
        L = len(sv) * 24
        sv.append(np.vstack([r(a, .0004), r(a + ax * .002, .0013), r(b - ax * .002, .0013), r(b, .0004)]))
        sf.append(grid_faces(4, 6) + L)
    def drop(c, dr, r0=.0):
        lo, hi = r0, .2
        for _ in range(30):
            m = (lo + hi) / 2
            if poncho((c + dr * m)[None])[0] > 0: hi = m
            else: lo = m
        return c + dr * (lo + .0004)
    for a in np.arange(0, 2 * np.pi, 2 * np.pi / 40):
        dr = A([np.cos(a), np.sin(a), 0])
        zz = .434 - .010 * np.cos(2 * a)
        pts = []
        for h in (.004, .015):
            c = A([0, 0, zz + h])
            r = .07
            far = [m for m in np.linspace(.07, .19, 60) if poncho((c + dr * m)[None])[0] < 0 and abs(np.linalg.norm(m * dr / A([.15, .12, 1])[:3])) < 1.12]
            if not far: break
            pts.append(c + dr * (max(far) + .0008))
        if len(pts) == 2: stitch(*pts)
    for sg in (1, -1):
        for a in np.arange(0, 2 * np.pi, 2 * np.pi / 14):
            dr = np.cos(a) * FW + np.sin(a) * PN
            pp = [drop(WR + D * -h, dr, .052) for h in (.008, .019)]
            stitch(*[p_ * A([sg, 1, 1]) for p_ in pp])
    v2, f2 = np.vstack(sv), np.vstack(sf)
    out.append(mesh("Stitch", v2, f2, LINE, wool, free(v2, weights(v2, BONES, N, 6))))

    v, f = skin_of(under, (-.11, -.09, .49), (.11, .09, .74), .005)
    out.append(mesh("Shirt", v, f, INNER, cloth, weights(v, BONES, ["Spine", "Spine1", "Spine2"])))
    v, f = skin_of(neck, (-.05, -.05, .65), (.05, .06, .87), .005)
    c = mix(np.tile(SKIN, (len(v), 1)), lin("#dc9f82"), .75 * sstep(.735, .80, v[:, 2]))
    hw = sstep(.745, .80, v[:, 2])
    out.append(mesh("Neck", v, f, c, skin, {"Spine2": 1 - sstep(.70, .745, v[:, 2]), "Neck": sstep(.70, .745, v[:, 2]) * (1 - hw), "Head": hw}))
    # kolye
    a = np.linspace(0, 2 * np.pi, 60, endpoint=False)
    pth = np.stack([.046 * np.sin(a), .004 - .047 * np.cos(a), .728 - .012 * np.cos(a) - .010 * np.maximum(np.cos(a), 0) ** 6], -1)
    th = np.linspace(0, 2 * np.pi, 6, endpoint=False)
    nr = np.stack([np.sin(a), -np.cos(a), 0 * a], -1)
    v = (pth[:, None] + .0011 * (np.cos(th)[None, :, None] * nr[:, None] + np.sin(th)[None, :, None] * A([0, 0, 1.]))).reshape(-1, 3)
    f = np.array([[i * 6 + j, i * 6 + (j + 1) % 6, ((i + 1) % 60) * 6 + (j + 1) % 6, ((i + 1) % 60) * 6 + j] for i in range(60) for j in range(6)])
    g, gf = skin_of(lambda p: ball(p, pth[0] + A([0, -.001, -.004]), .0046), pth[0] - .011, pth[0] + .011, .0018)
    out.append(mesh("Necklace", np.vstack([v, g]), np.vstack([f, gf + len(v)]), lin("#eec46a"), gold, {"Spine2": np.ones(len(v) + len(g))}))

    side = lambda v, names, sharp=7: {k: w for sd, sg in (("Left", 1), ("Right", -1)) for k, w in
                                      ((n, a * (sg * v[:, 0] > 0)) for n, a in weights(v, BONES, [sd + x for x in names], sharp).items())}
    v, f = skin_of(legs, (-.12, -.09, .09), (.12, .09, .52), .0052)
    w = side(v, ["UpLeg", "Leg"], 8)
    hipw = sstep(.375, .445, v[:, 2])
    w = {k: x * (1 - hipw) for k, x in w.items()} | {"Hips": hipw}
    out.append(mesh("Trousers", v, f, INK, cloth, w))
    v, f = skin_of(boot, (-.115, -.12, .015), (.115, .07, .262), .0042)
    fw = sstep(.085, .050, v[:, 2])
    toe = fw * sstep(-.045, -.075, v[:, 1])
    w = {}
    for sd, sg in (("Left", 1), ("Right", -1)):
        on = sg * v[:, 0] > 0
        w |= {sd + "Leg": on * (1 - fw), sd + "Foot": on * (fw - toe), sd + "ToeBase": on * toe}
    out.append(mesh("Boots", v, f, BLACK, leather, w))
    v, f = skin_of(sole, (-.115, -.125, -.006), (.115, .07, .04), .0036, 1)
    toe = sstep(-.045, -.075, v[:, 1])
    w = {}
    for sd, sg in (("Left", 1), ("Right", -1)):
        on = sg * v[:, 0] > 0
        w |= {sd + "Foot": on * (1 - toe), sd + "ToeBase": on * toe}
    out.append(mesh("Soles", v, f, lin("#17161b"), cloth, w))

    lo = np.minimum.reduce([WR - .06, *[x[2] - .015 for x in FING.values()]])
    hi = np.maximum.reduce([WR + .04, *[x[k] + .015 for x in FING.values() for k in (0, 2)]])
    v, f = skin_of(hand, lo, hi, .0024, 2)
    tips = np.min([np.linalg.norm(v - x[2], axis=1) for x in FING.values()], 0)
    c = mix(np.tile(SKIN, (len(v), 1)), lin("#ee9a86"), .45 * np.exp(-(tips / .011) ** 2))
    fb = [f"Hand{n}{i}" for n in FING for i in (1, 2)]
    w = weights(v, BONES, ["LeftForeArm", "LeftHand"] + ["Left" + b for b in fb], 5)
    for n in FING:                                                                    # komşu parmaklar birbirini çekmesin
        others = np.min([along(v, FING[o][0], FING[o][2])[1] / FING[o][3] for o in FING if o != n], 0)
        mine = along(v, FING[n][0], FING[n][2])[1] / FING[n][3]
        for i in (1, 2):
            w[f"LeftHand{n}{i}"] = w[f"LeftHand{n}{i}"] * sstep(.35, -.15, mine - others)
    w["LeftHand"] = w["LeftHand"] + 1e-3
    out.append(mesh("HandL", v, f, c, skin, w))
    vr = v * A([-1, 1, 1])
    out.append(mesh("HandR", vr, f[:, ::-1], c, skin, {k.replace("Left", "Right"): x for k, x in w.items()}))
    return out
