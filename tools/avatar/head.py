"""Baş: ağzın çevresinde halkalanan yüz ağı, göz kapakları, gözler, kaşlar, dişler, dil ve yüz ifadeleri."""
import bpy
import numpy as np
from geo import A, along, ball, egg, grid_faces, lin, mesh, mix, paint, pill, smax, smin, sstep

C = A([0, 0, .945])                                   # ışınların çıktığı nokta
EX, EZ, ER = .0690, .934, .0560                        # göz: yana, yükseklik, yarıçap
MZ, MW = .846, .0335                                   # ağız: yükseklik, yarı genişlik
SKIN, LIP, BLUSH, BROW = lin("#f6c7b0"), lin("#d0686c"), lin("#ee8f83"), lin("#38231c")


def field(p):
    q = p.copy()
    q[..., 0] = np.abs(q[..., 0])
    d = egg(q, (0, .014, .985), (.158, .164, .158))
    d = smin(d, egg(q, (0, -.028, .897), (.126, .126, .110)), .05)
    d = smin(d, ball(q, (.064, -.088, .878), .057), .04)
    d = smin(d, pill(q, (0, -.106, .812), (.020, -.102, .815), .031), .075)
    d = smax(d, -egg(q, (EX, -.213, EZ + .012), (.046, .050, .036)), .03)
    d = smin(d, pill(q, (0, -.142, .935), (0, -.168, .897), .006, .010), .03)
    d = smin(d, egg(q, (0, -.1735, .8935), (.0165, .0165, .0135)), .012)
    d = smin(d, ball(q, (.0125, -.164, .8895), .0085), .008)
    return d


def ray(d):
    lo, hi = np.zeros(len(d)), np.full(len(d), .32)
    for _ in range(24):
        m = (lo + hi) / 2
        out = field(C + m[:, None] * d) > 0
        hi, lo = np.where(out, m, hi), np.where(out, lo, m)
    return C + lo[:, None] * d


def front(x, z):
    """Yüzün önündeki y."""
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    lo, hi = np.full(x.shape, -.25), np.full(x.shape, -.02)
    for _ in range(24):
        m = (lo + hi) / 2
        out = field(np.stack([x, m, z], -1)) > 0
        lo, hi = np.where(out, m, lo), np.where(out, hi, m)
    return hi


# --- ağız hareketleri: her nokta (x, z, açı, uzaklık, üst/alt) bilir ---------------------------------------
def moves(P, x, z, sn, dist, jaw=0, wide=0, rnd=0, smile=0, press=0, ff=0, frown=0):
    d = np.zeros_like(P)
    up, s = sn >= 0, np.abs(sn) ** 1.45
    nx = np.clip(x / MW, -1.6, 1.6)
    near, mid = np.exp(-(dist / .022) ** 2), np.exp(-(dist / .045) ** 2)
    low = np.where(dist < .03, 1 - .25 * (dist / .03) ** 2, .75 * (1 - sstep(.03, .115, dist))) * (P[:, 1] < .02)
    span = mix(s, np.ones_like(s), sstep(.0, .05, dist))
    d[:, 2] += np.where(up, jaw * .24 * s * mid, -jaw * span * low)
    d[:, 1] += np.where(up, 0, jaw * .22 * low)
    d[:, 0] += wide * nx * mid * .9 - jaw * .10 * nx * near
    d[:, 0] += -x * .55 * rnd * mid
    d[:, 1] += -rnd * .011 * near + np.abs(nx) * rnd * .002 * near
    d[:, 2] += rnd * np.where(up, .0035, -.0035) * s * near
    c = np.clip(np.abs(nx), 0, 1) ** 2
    d[:, 0] += smile * .0125 * np.sign(x) * c * mid
    d[:, 2] += smile * (.0120 * c * mid - .0040 * (1 - c) * near)
    d[:, 1] += smile * .003 * c * near
    ck = np.exp(-((np.abs(P[:, 0]) - .074) / .032) ** 2 - ((P[:, 2] - .888) / .026) ** 2) * (P[:, 1] < 0)
    d[:, 1] -= smile * .006 * ck
    d[:, 2] += smile * .005 * ck
    d[:, 2] -= frown * (.011 * c * mid - .002 * (1 - c) * near)
    d[:, 1] += press * .0045 * near
    d[:, 2] -= press * .30 * z * near
    lowlip = np.where(up, 0, 1) * near
    d[:, 1] += ff * .006 * lowlip
    d[:, 2] += ff * (.004 * lowlip * s + np.where(up, .0045, 0) * s * near)
    return d


R = lambda **k: k
SHAPES = {
    "viseme_sil": R(), "viseme_PP": R(press=1), "viseme_FF": R(ff=1, jaw=.004), "viseme_TH": R(jaw=.012, wide=.002),
    "viseme_DD": R(jaw=.012, wide=.002), "viseme_kk": R(jaw=.015), "viseme_CH": R(jaw=.012, rnd=.55), "viseme_SS": R(jaw=.007, wide=.006),
    "viseme_nn": R(jaw=.010, wide=.002), "viseme_RR": R(jaw=.012, rnd=.35), "viseme_aa": R(jaw=.036, wide=.002),
    "viseme_E": R(jaw=.022, wide=.006), "viseme_I": R(jaw=.013, wide=.010), "viseme_O": R(jaw=.029, rnd=.6), "viseme_U": R(jaw=.014, rnd=1),
    "jawOpen": R(jaw=.038), "mouthPucker": R(rnd=1), "mouthPress": R(press=1), "mouthFrown": R(frown=1), "mouthSmile": R(smile=1),
}
TONGUE = {"viseme_TH": (-.012, .006), "viseme_DD": (0, .009), "viseme_nn": (0, .008)}   # dil: öne, yukarı


def lid(side, blink=0., squint=0., wide=0., rings=11, n=56):
    """Göz kapağı yaması: içi göz küresini, dışı yüzü izler. -> (halka, nokta, 3)"""
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    c, s = np.cos(th), np.sin(th)
    up = np.where(s > 0, .0318 + .0040 * wide, 0) * np.abs(s) ** .82
    lo = np.where(s < 0, .0245, 0) * np.abs(s) ** .9
    line = -.0180 * (1 - c * c)                                       # kapalı gözün çizgisi
    top, bot = up, -lo
    z = np.where(s >= 0, top + (line - top) * np.clip(blink + .18 * squint, 0, 1), bot + (line - .0012 - bot) * np.clip(blink + .38 * squint, 0, 1))
    x = .0405 * c
    z = z + .0035 * c                                                 # dış köşe biraz yukarıda
    ox, oz = .064 * c, np.where(s > 0, .0540, .0480) * s + .002
    t = np.concatenate([[0, 0], np.linspace(0, 1, rings - 1)[1:]])
    out = np.empty((rings, n, 3))
    ey = eye_y()
    for i, k in enumerate(t):
        px, pz = x + (ox - x) * k, z + (oz - z) * k
        r = ER + .0022
        ys = ey - np.sqrt(np.maximum(r * r - px * px - pz * pz, (.35 * r) ** 2))
        yh = front(EX + px, EZ + pz) - .0007
        soft = -smin(-smin(ys, yh, .012), np.full(n, .1), 1e-6)
        y = ys + (soft - ys) * sstep(0, .35, k)
        y = y + (yh - y) * np.where(s < 0, sstep(.02, .75, k), sstep(.35, 1, k))
        y = np.where(px * px + pz * pz < (.98 * r) ** 2, np.minimum(y, -(-ys)), y) if k < .75 else y
        if i == 0:
            y = y + .0042
        out[i] = np.stack([side * (EX + px), y, EZ + pz], -1)
    return out


_ey = None


def eye_y():
    global _ey
    if _ey is None:
        _ey = float(front(EX, EZ)) + ER - .0075
    return _ey


def face_colour(P):
    x, z = np.abs(P[:, 0]), P[:, 2]
    f = P[:, 1] < 0
    c = np.tile(SKIN, (len(P), 1))
    c = mix(c, BLUSH, .50 * f * np.exp(-((x - .082) / .034) ** 2 - ((z - .876) / .026) ** 2))
    c = mix(c, BLUSH, .32 * f * np.exp(-(x / .018) ** 2 - ((z - .893) / .014) ** 2))
    c = mix(c, lin("#e2a184"), .35 * f * np.exp(-((x - EX) / .036) ** 2 - ((z - EZ - .026) / .014) ** 2))
    return mix(c, lin("#e0a68a"), .5 * sstep(.80, .775, z))


def slope(p):
    """Yüz alanının eğimi: pürüzsüz normal."""
    h = 1.5e-3
    g = np.stack([field(p + A(e_) * h) - field(p - A(e_) * h) for e_ in np.eye(3)], -1)
    return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)


def normals(ob, w, n):
    me = ob.data
    own = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("normal", own)
    own = own.reshape(-1, 3)
    if (own * n)[w > .9].sum() < 0:                                   # ağ içe bakıyor
        me.flip_normals()
        own = -own
    m = own * (1 - w[:, None]) + n * w[:, None]
    m /= np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)
    me.normals_split_custom_set_from_vertices(m.tolist())


def iris(size=512):
    y, x = np.mgrid[0:size, 0:size] / (size - 1) * 2 - 1
    r, a = np.hypot(x, y), np.arctan2(y, x)
    I = .55
    c = np.tile(lin("#fbf8f6"), (size, size, 1))
    c = mix(c, lin("#e9d6d2"), sstep(.62, 1, r))
    k = r / I
    fib = .5 + .5 * np.sin(a * 46 + 3 * np.sin(a * 7)) * np.sin(a * 23 + 1.3)
    ir = mix(np.tile(lin("#4a2413"), (size, size, 1)), np.tile(lin("#a5663a"), (size, size, 1)), np.clip(sstep(.35, .85, k) * (.55 + .35 * fib) * (.55 - .55 * y / I * -1 + 0), 0, 1))
    ir = mix(ir, lin("#c98a55"), .55 * np.exp(-((x / .26) ** 2 + ((y + .24) / .13) ** 2)))
    ir = mix(ir, lin("#1d0d08"), sstep(.80, 1.0, k))
    ir = mix(ir, lin("#0c0605"), 1 - sstep(.44, .52, k))
    c = mix(c, ir, 1 - sstep(I - .012, I + .012, r))
    for hx, hy, hr, st in ((-.15, .19, .095, 1), (.17, -.17, .042, .75)):
        c = mix(c, A([1., 1, 1]), st * (1 - sstep(hr - .014, hr + .010, np.hypot(x - hx, y - hy))))
    srgb = np.where(c <= .0031308, c * 12.92, 1.055 * np.clip(c, 0, 1) ** (1 / 2.4) - .055)
    img = bpy.data.images.new("goz", size, size)
    img.pixels.foreach_set(np.dstack([srgb, np.ones((size, size))]).astype(np.float32).ravel())
    img.pack()
    return img


def tube(path, wid, thk, up, n=8):
    """Yassı, uçları incelen boru: kaş ve kirpik."""
    t = np.gradient(path, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    b = np.cross(t, up)
    b /= np.linalg.norm(b, axis=1, keepdims=True)
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    v = path[:, None] + b[:, None] * (np.cos(a)[None, :, None] * wid[:, None, None]) + up[:, None] * (np.sin(a)[None, :, None] * thk[:, None, None])
    return v.reshape(-1, 3), grid_faces(len(path), n)


def build():
    skin = paint("Skin", .52, spec=.35)
    out = []
    # yüz
    n, rings, c = 128, 70, .213
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    rho = np.linspace(0, np.arccosh(np.pi / c), rings)
    co, sn = np.cos(th), np.sin(th)
    ax, ay = c * np.cosh(rho)[:, None] * co, c * np.sinh(rho)[:, None] * sn
    ay = ay + .85 * ax ** 2 * np.exp(-(np.hypot(ax, ay) / .34) ** 2)     # dinlenirken de hafif gülümser
    al = np.minimum(np.hypot(ax, ay), np.pi)
    un = np.stack([ax, ay], -1) / np.maximum(np.hypot(ax, ay), 1e-9)[..., None]
    m = A([0, front(0., MZ) - C[1], MZ - C[2]], float)
    m /= np.linalg.norm(m)
    ex = A([1., 0, 0])
    ez = np.cross(ex, m) * -1
    ez = ez if ez[2] > 0 else -ez
    D = np.cos(al)[..., None] * m + np.sin(al)[..., None] * (un[..., :1] * ex + un[..., 1:] * ez)
    P = ray(D.reshape(-1, 3))
    x, z = P[:, 0], P[:, 2] - np.tile(P[:n, 2], rings)
    SN = np.tile(sn, rings)
    dist = np.linalg.norm(P - (P[:n].mean(0)), axis=1)
    gap = np.linalg.norm(P - np.tile(P[:n], (rings, 1)), axis=1)
    # dudaklar
    lx = np.clip(1 - (x / (MW * 1.04)) ** 2, 0, 1)
    h = np.where(SN >= 0, .0082 * (1 - .24 * np.exp(-(x / .006) ** 2)), .0112) * lx ** .6 + 1e-5
    q = gap / h
    lip = np.where(q < 1.15, np.sin(np.clip(q / 1.15, 0, 1) * np.pi) ** .8, 0) * lx ** .5
    P[:, 1] -= lip * np.where(SN >= 0, .0040, .0056)
    P[:, 1] += .0016 * np.exp(-(gap / .0016) ** 2) * lx
    P[:, 1] += .0020 * np.exp(-((np.abs(x) - MW * 1.03) / .006) ** 2 - ((P[:, 2] - P[0, 2]) / .006) ** 2)
    col = mix(face_colour(P), LIP, (1 - sstep(.8, 1.12, q)) * (lx > 0))
    col = mix(col, lin("#8c3a40"), .8 * np.exp(-(gap / .0011) ** 2) * (np.abs(x) < MW * 1.05))
    # göz kapağının altında kalan yüz içeri çekilir
    e = np.hypot((np.abs(P[:, 0]) - EX) / .064, (P[:, 2] - EZ - .002) / np.where(P[:, 2] > EZ + .002, .0540, .0480))
    P0 = P.copy()
    P[:, 1] += np.where(P[:, 1] < 0, .024 * (1 - sstep(.68, 1.0, e)), 0)
    F = grid_faces(rings, n, flip=False)
    # ağzın içi
    bag = [P[:n]]
    for k, (sx, dy, dz) in enumerate(((.97, .004, .0012), (.95, .011, .012), (.8, .026, .017), (.4, .045, .010), (.0, .050, .0))):
        b = P[:n].copy()
        b[:, 0] *= sx
        b[:, 1] += dy
        b[:, 2] += dz * np.sign(sn) * np.abs(sn) ** .6
        bag.append(b)
    V = [P] + bag[1:]
    cols = [col] + [np.tile(lin(h_), (n, 1)) for h_ in ("#a04a4e", "#6a2429", "#4a171c", "#34100f", "#2a0c0c")]
    N0 = len(P)
    for k in range(5):
        a = np.arange(n) if k == 0 else N0 + (k - 1) * n + np.arange(n)
        b = N0 + k * n + np.arange(n)
        F = np.vstack([F, np.stack([a, b, np.roll(b, -1), np.roll(a, -1)], -1)])
    V, colr = np.vstack(V), np.vstack(cols)
    # yön denetimi: yüzler dışa baksın
    fc = V[F[:n * 20]].mean(1)
    nr = np.cross(V[F[:n * 20, 1]] - V[F[:n * 20, 0]], V[F[:n * 20, 3]] - V[F[:n * 20, 0]])
    if (nr * (fc - C)).sum() < 0:
        F = F[:, ::-1]
    sh = {}
    for name, a in SHAPES.items():
        d = moves(P, x, z, SN, dist, **a)
        inner = [d[:n] * k for k in (1, .95, .8, .4, .3)]
        sh[name] = np.vstack([d] + inner)
    brow = lambda lo, hi: np.exp(-((np.abs(V[:, 0]) - (lo + hi) / 2) / .03) ** 2 - ((V[:, 2] - 1.002) / .02) ** 2) * (V[:, 1] < 0)
    for name, dz, r_ in (("browInnerUp", .007, (.0, .05)), ("browOuterUp", .006, (.05, .11)), ("browDown", -.005, (.02, .08))):
        d = np.zeros_like(V)
        d[:, 2] = dz * brow(*r_)
        sh[name] = d
    ob = mesh("Face", V, F, colr, skin, {"Head": np.ones(len(V))}, sh)
    rim = (1 - sstep(1.12, 1.30, e)) * (P0[:, 1] < 0)
    normals(ob, np.concatenate([rim, np.zeros(len(V) - len(P))]), np.vstack([slope(P0), np.zeros((len(V) - len(P), 3))]))
    out.append(ob)

    # göz kapakları, kirpikler, gözler, kaşlar
    lash, dark = paint("Lash", .6), None
    tex = iris()
    eye = paint("Eye", .08, tex=tex)
    for side, S in ((1, "Left"), (-1, "Right")):
        base = lid(side)
        rg, nn = base.shape[:2]
        fl = grid_faces(rg, nn, flip=side < 0)
        v = base.reshape(-1, 3)
        cl = face_colour(v)
        t = np.repeat(np.concatenate([[0, 0], np.linspace(0, 1, rg - 1)[1:]]), nn)
        cl = mix(cl, lin("#c47c69"), .55 * np.exp(-(t / .10) ** 2))
        keys = {f"eyeBlink{S}": dict(blink=1), "eyeSquint": dict(squint=1), "eyeWide": dict(wide=1)}
        ob = mesh(f"Lid{S}", v, fl, cl, skin, {"Head": np.ones(len(v))}, {k: lid(side, **a).reshape(-1, 3) - v for k, a in keys.items()})
        normals(ob, sstep(.45, .92, t), slope(v))
        out.append(ob)

        def lashes(**a):
            L = lid(side, **a)
            half = nn // 2
            idx = np.arange(0, half + 1)
            edge = L[1, idx] + A([0, -.0012, .0004])
            u = idx / half                                           # 0 dış köşe
            wd = .0006 + .0021 * np.sin(np.pi * np.clip(u * .86 + .10, 0, 1)) ** .7
            vv, ff = tube(edge, wd, wd * .7, np.tile(A([0, -1., 0]), (len(edge), 1)))
            parts, faces = [vv], [ff]
            for uu, ln in ((.02, .0120), (.09, .0130), (.17, .0120), (.26, .0100), (.36, .0080)):
                i = int(uu * half)
                p0 = edge[i]
                dr = A([side * (.95 - 1.7 * uu), -.55, .60 + 1.0 * uu])
                dr /= np.linalg.norm(dr)
                tt = np.linspace(0, 1, 6)[:, None]
                pth = p0 + dr * ln * tt + A([0, 0, .0045]) * tt ** 2
                w_ = .0014 * (1 - tt[:, 0]) + .0001
                vv, ff = tube(pth, w_, w_ * .6, np.tile(A([0, -1., 0]), (6, 1)), 6)
                faces.append(ff + sum(map(len, parts)))
                parts.append(vv)
            return np.vstack(parts), np.vstack(faces)

        v, fl = lashes()
        out.append(mesh(f"Lash{S}", v, fl if side < 0 else fl[:, ::-1], lin("#1c100d"), lash, {"Head": np.ones(len(v))}, {k: lashes(**a)[0] - v for k, a in keys.items()}))

        rows, cs = 28, 40
        ph, tt = np.meshgrid(np.linspace(0, np.pi * .62, rows), np.linspace(0, 2 * np.pi, cs, endpoint=False), indexing="ij")
        u = np.stack([np.sin(ph) * np.cos(tt), -np.cos(ph), np.sin(ph) * np.sin(tt)], -1).reshape(-1, 3)
        yaw = side * np.radians(-3)
        v = u * ER
        v = np.stack([v[:, 0] * np.cos(yaw) - v[:, 1] * np.sin(yaw), v[:, 0] * np.sin(yaw) + v[:, 1] * np.cos(yaw), v[:, 2]], -1)
        uv = np.stack([u[:, 0], u[:, 2]], -1) * .5 + .5
        back = np.zeros_like(v)
        back[:, 1] = .011
        f_ = grid_faces(rows, cs)
        o = v + A([side * EX, eye_y(), EZ])
        out.append(mesh(f"Eye{S}", o, f_, A([1., 1, 1]), eye, {f"{S}Eye": np.ones(len(v))}, {f"eyeBlink{S}": back, "eyeSquint": back * .3}, uv))

        def browmesh(i=0., o_=0., d_=0.):
            u = np.linspace(0, 1, 18)
            bx = .024 + .076 * u
            bz = 1.0045 + .0125 * np.sin(np.pi * (u * .80 + .10)) - .008 * u ** 2
            bz = bz + i * .010 * (1 - u) ** 1.3 + o_ * .009 * u - d_ * (.010 * (1 - u) + .003)
            bx = bx - d_ * .004 * (1 - u)
            pth = np.stack([side * bx, front(bx, bz) - .0012, bz], -1)
            wd = .0060 * np.sin(np.pi * np.clip(.05 + .90 * u ** .75, 0, 1)) ** .6 * (sstep(-.02, .14, u) * sstep(1.02, .78, u)) ** .6 + .0001
            nrm = np.stack([side * bx * 4, np.full(18, -1.), np.zeros(18)], -1)
            nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
            return tube(pth, wd, wd * .42, nrm, 10)

        v, fl = browmesh()
        out.append(mesh(f"Brow{S}", v, fl if side > 0 else fl[:, ::-1], BROW, lash, {"Head": np.ones(len(v))},
                        {"browInnerUp": browmesh(1)[0] - v, "browOuterUp": browmesh(0, 1)[0] - v, "browDown": browmesh(0, 0, 1)[0] - v}))

    # dişler ve dil: çeneyle iner
    y0 = float(front(0., MZ))
    a = np.linspace(-1, 1, 25)
    tv, tf, tc, low = [], [], [], []

    def add(v, f, c, k):
        tf.append(f + sum(map(len, tv)))
        tv.append(v)
        tc.append(np.tile(lin(c), (len(v), 1)))
        low.append(np.full(len(v), k))

    for zc, hh, k in ((MZ + .0065, .0062, 0), (MZ - .0085, .0050, 1)):
        pth = np.stack([.0325 * a, y0 + .0125 + .021 * a ** 2, np.full(25, zc) + .003 * a ** 2], -1)
        v, f = tube(pth, np.full(25, hh), np.full(25, .0026), np.tile(A([0, -1., 0]), (25, 1)), 12)
        add(v, f, "#fffaf4", k)
    ph, t2 = np.meshgrid(np.linspace(0, np.pi, 12), np.linspace(0, 2 * np.pi, 20, endpoint=False), indexing="ij")
    tg = np.stack([.018 * np.sin(ph) * np.cos(t2), -.019 * np.cos(ph), .0060 * np.sin(ph) * np.sin(t2)], -1).reshape(-1, 3) + A([0, y0 + .036, MZ - .0115])
    add(tg, grid_faces(12, 20), "#e0757c", 2)
    v, f, cl, low = np.vstack(tv), np.vstack(tf), np.vstack(tc), np.concatenate(low)
    sh = {}
    for name, k in SHAPES.items():
        d = np.zeros_like(v)
        d[low > 0, 2] = -k.get("jaw", 0) * .82
        d[low > 0, 1] = k.get("jaw", 0) * .2 + k.get("ff", 0) * .006
        fy, fz = TONGUE.get(name, (0, 0))
        d[low == 2, 1] += fy
        d[low == 2, 2] += fz
        d[:, 0] -= v[:, 0] * .25 * k.get("rnd", 0)
        d[:, 1] += .003 * k.get("press", 0)
        sh[name] = d
    out.append(mesh("Teeth", v, f, cl, paint("Teeth", .25), {"Head": np.ones(len(v))}, sh))
    return out
