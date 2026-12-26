"""Saç: ortadan ayrılmış uzun, dalgalı, koyu kahve. Tepeden omuza inen iri tutamlar."""
import numpy as np
from geo import A, grid_faces, lin, mesh, mix, paint, sstep

HC, HR = A([0, .016, .982]), A([.186, .192, .188])
ROOT, TIP, SHINE = lin("#2c1a15"), lin("#54301f"), lin("#7a4a30")
rng = np.random.default_rng(5)


def env(phi, z):
    """Kulak hizasının altında saçın yatay uzaklığı (phi 0 = ön, 180 = arka)."""
    c, s = np.cos(phi), np.sin(phi)
    a = np.interp(z, [.50, .60, .70, .78, .87, .96], [.128, .134, .150, .172, .184, .180])
    bf = np.interp(z, [.50, .60, .66, .72, .80, .90, .96], [.140, .136, .128, .118, .124, .160, .180])
    bb = np.interp(z, [.50, .60, .70, .78, .87, .96], [.142, .142, .140, .152, .184, .200])
    b = np.where(c > 0, bf, bb)
    return np.stack([a * s, -b * c + .004, z], -1)


def lock(ys, side, phi, zend, lift, wmax, thick, amp, seed, n=34, m=12):
    r = np.random.default_rng(seed)
    x0 = .004 * side
    top = HC + A([x0, ys, np.sqrt(max(0, 1 - (ys / HR[1]) ** 2)) * HR[2]])
    d0 = (top - HC) / HR
    d0 /= np.linalg.norm(d0)
    d1 = A([side * np.sin(phi), -np.cos(phi), -.10])
    d1 /= np.linalg.norm(d1)
    ang = np.arccos(np.clip(d0 @ d1, -1, 1))
    k = np.linspace(0, 1, 60)[:, None]
    cap = HC + (np.sin((1 - k) * ang) * d0 + np.sin(k * ang) * d1) / np.sin(ang) * HR
    ph = side * phi
    zs = np.linspace(cap[-1, 2], zend, 70)[1:]
    inn = np.radians(13) * sstep(.92, .74, zs) * (phi < np.radians(88))
    low = env(side * (phi - inn), zs)
    off = cap[-1] - env(np.array([ph]), np.array([cap[-1, 2]]))[0]
    low += off * np.exp(-np.linspace(0, 5, 69))[:, None]
    path = np.vstack([cap, low])
    for _ in range(14):
        path[1:-1] = path[1:-1] * .5 + (path[:-2] + path[2:]) * .25
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    u = np.linspace(0, 1, n)
    path = np.stack([np.interp(u * L[-1], L, path[:, i]) for i in range(3)], -1)
    axis = A([0, .010, 0]) + path * A([0, 0, 1])
    nr = path - np.where(path[:, 2:] > HC[2], HC, axis)
    nr /= np.linalg.norm(nr, axis=1, keepdims=True)
    t = np.gradient(path, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    b = np.cross(t, nr)
    b /= np.linalg.norm(b, axis=1, keepdims=True)
    nr = np.cross(b, t)
    s = u * L[-1]
    p0 = side * 1.1 + phi * 1.6 + r.uniform(-.35, .35)
    wv = amp * sstep(.17, .42, s)
    path = path + b * (wv * np.sin(s * 40 + p0))[:, None] + nr * (wv * .55 * np.cos(s * 40 + p0) + (lift + .004) * sstep(0, .35, u) - (.022 * (1 - sstep(0, .32, u)) if wmax < .02 else .015 * (1 - sstep(0, .13, u))))[:, None]
    wd = wmax * (.62 + .38 * sstep(0, .30, u)) * (1 - sstep(.62, 1.0, u) * .93)
    th = thick * (.20 + .80 * sstep(0, .42, u)) * (1 - sstep(.70, 1.0, u) * .90)
    a = np.linspace(0, 2 * np.pi, m, endpoint=False)
    rg = 1 + .11 * np.cos(a * 4 + r.uniform(0, 6))                       # tel tel görünsün
    rg = 1 + (rg - 1)[None] * sstep(.05, .35, u)[:, None]
    v = path[:, None] + b[:, None] * (np.cos(a) * rg)[..., None] * wd[:, None, None] + nr[:, None] * (np.sin(a) * rg)[..., None] * th[:, None, None]
    tone = r.uniform(-.10, .16)
    c = mix(np.tile(ROOT, (n, 1)), TIP, np.clip(sstep(.35, 1, u) * .85 + tone, 0, 1))
    c = np.repeat(c[:, None], m, 1)
    ridge = np.clip(np.cos(a * 4 + r.uniform(0, 6)), 0, 1)[None, :] * np.exp(-((path[:, 2] - 1.08) / .035) ** 2)[:, None] * .30
    c = mix(c, SHINE, ridge)
    return v.reshape(-1, 3), c.reshape(-1, 3)


def cap():
    """Saç derisini örten kubbe; yüz ve ense açık."""
    n, m = 40, 72
    a, e = np.linspace(0, 2 * np.pi, m, endpoint=False), np.linspace(0, 1, n)
    f = np.degrees(np.abs((a + np.pi) % (2 * np.pi) - np.pi))            # 0 = ön
    low = np.interp(f, [0, 25, 45, 62, 80, 110, 180], [52, 50, 38, 8, -25, -38, -42])
    el = np.radians(90 + (low - 90) * e[:, None])
    d = np.stack([np.cos(el) * np.sin(a), -np.cos(el) * np.cos(a), np.sin(el)], -1)
    edge = 1 - .11 * sstep(.86, 1, e)[:, None]
    v = HC + d * (HR * .965) * edge[..., None]
    v[..., 2] -= .004 * np.exp(-(v[..., 0] / .006) ** 2) * (d[..., 2] > .3)      # ayrım çizgisi
    return v.reshape(-1, 3)


def build():
    V, F, Cc = [cap()], [grid_faces(40, 72)], []
    Cc.append(np.tile(ROOT * .8, (len(V[0]), 1)))
    base = len(V[0])
    specs = []
    for side in (1, -1):
        # alt kat: geniş, arkayı kapatır
        for i, ph in enumerate(np.linspace(78, 176, 9)):
            specs.append((np.interp(ph, [78, 176], [-.02, .13]), side, ph, .575 + .02 * (i % 2), -.004, .040, .014, .008))
        # üst kat
        for i, ph in enumerate(np.linspace(60, 178, 12)):
            specs.append((np.interp(ph, [60, 178], [-.075, .145]), side, ph + rng.uniform(-3, 3), .555 + rng.uniform(-.03, .035), .006, .034, .013, .017))
        # öne, omuzdan göğse inenler
        for i, (ph, ze) in enumerate(((57, .640), (65, .590), (72, .560), (79, .550), (87, .555))):
            ze = ze - (.030 if side < 0 else 0)
            specs.append((-.128 + .017 * i, side, ph, ze, .012 - .001 * i, .0285, .0130, .019))
    for i in range(26):                                                    # ince tutamlar
        ph = rng.uniform(66, 176)
        specs.append((np.interp(ph, [60, 178], [-.09, .145]), rng.choice([1, -1]), ph, .56 + rng.uniform(-.04, .06), rng.uniform(.012, .017), .011, .008, .021))
    for i, (ys, side, ph, ze, lift, w, th, amp) in enumerate(specs):
        v, c = lock(ys, side, np.radians(ph), ze, lift, w, th, amp, 100 + i)
        V.append(v)
        Cc.append(c)
        f = grid_faces(34, 12)
        if side > 0:
            f = f[:, ::-1]
        F.append(f + base)
        base += len(v)
    v, f, c = np.vstack(V), np.vstack(F), np.vstack(Cc)
    lowr = sstep(.86, .66, v[:, 2])
    back = sstep(-.02, .06, v[:, 1])
    left = sstep(-.04, .04, v[:, 0])
    w = {"Head": 1 - lowr, "HairBack": lowr * back, "HairLeft": lowr * (1 - back) * left, "HairRight": lowr * (1 - back) * (1 - left)}
    return [mesh("Hair", v, f, c, paint("Hair", .42, spec=.45), w)]


BONES = {"HairBack": (A([0, .12, .84]), A([0, .14, .60]), .1, "Spine2"), "HairLeft": (A([.13, -.03, .84]), A([.12, -.08, .60]), .1, "Spine2"),
         "HairRight": (A([-.13, -.03, .84]), A([-.12, -.08, .60]), .1, "Spine2")}
