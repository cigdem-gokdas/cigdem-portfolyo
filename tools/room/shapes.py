"""Oda için şekil araçları. Birim metre; x sağ, y yukarı, z bize doğru (sitedeki eksenler). Her şekil: noktalar, yüzler, noktaların rengi."""
import math

import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

A, PI = np.array, math.pi


def lin(h):
    c = A([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def ara(a, b, t):
    """İki renk arası (sRGB kodu ya da doğrusal renk)."""
    a, b = (lin(q) if isinstance(q, str) else A(q) for q in (a, b))
    return a + (b - a) * np.asarray(t, float)[..., None]


class S:
    def __init__(s, v, f, c):
        s.v = A(v, float).reshape(-1, 3)
        s.f = [tuple(int(i) for i in q) for q in f]
        c = lin(c) if isinstance(c, str) else A(c, float)
        s.c = np.array(np.broadcast_to(c, s.v.shape))

    def yer(s, x=0, y=0, z=0): s.v = s.v + A([x, y, z]); return s

    def boy(s, x, y=None, z=None): s.v = s.v * A([x, x if y is None else y, x if z is None else z]); return s

    def don(s, x=0, y=0, z=0):
        """Önce z, sonra x, sonra y ekseninde (radyan)."""
        for a, (i, j) in ((z, (0, 1)), (x, (1, 2)), (y, (2, 0))):
            if a:
                p, q = s.v[:, i].copy(), s.v[:, j].copy()
                s.v[:, i], s.v[:, j] = p * math.cos(a) - q * math.sin(a), p * math.sin(a) + q * math.cos(a)
        return s

    def kopya(s): return S(s.v.copy(), s.f, s.c.copy())


def birles(*p):
    l = []
    def topla(q):
        for x in q:
            if isinstance(x, S): l.append(x)
            elif x is not None: topla(x)
    topla(p)
    n, f = 0, []
    for q in l:
        f += [tuple(i + n for i in t) for t in q.f]
        n += len(q.v)
    return S(np.vstack([q.v for q in l]), f, np.vstack([q.c for q in l]))


def izgara(v, c, kapali=False, ters=False):
    """v: (satır, sütun, 3)"""
    r, k = v.shape[:2]
    f = []
    for i in range(r - 1):
        for j in range(k if kapali else k - 1):
            q = (i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j)
            f.append(q[::-1] if ters else q)
    c = lin(c) if isinstance(c, str) else A(c, float)
    return S(v.reshape(-1, 3), f, c.reshape(-1, 3) if c.ndim > 1 else c)


def kutu(w, h, d, c, r=.015, adim=.14):
    """Yuvarlak kenarlı kutu; adim: ışık için yüz üstündeki bölme aralığı."""
    yari = A([w, h, d]) / 2
    r = min(r, yari.min() * .98)
    out = []
    ek = [np.r_[-m, -m + r * .45, np.linspace(-m + r, m - r, max(2, int(round((2 * m - 2 * r) / adim)) + 1)), m - r * .45, m] if r > .004 else np.linspace(-m, m, max(2, int(round(2 * m / adim)) + 1)) for m in yari]
    for k in range(3):
        a, b = (k + 1) % 3, (k + 2) % 3
        for s in (-1, 1):
            U, W = np.meshgrid(ek[a], ek[b], indexing="ij")
            p = np.empty((*U.shape, 3))
            p[..., a], p[..., b], p[..., k] = U, W, s * yari[k]
            if r > .004:
                o = np.clip(p, -(yari - r), yari - r)
                y = p - o
                p = o + r * y / np.linalg.norm(y, axis=-1, keepdims=True)
            out.append(izgara(p, c))
    return dis(birles(out))


def dis(s):
    """Dışbükey şekillerde yüzleri dışa çevirir."""
    m = s.v.mean(0)
    f = []
    for q in s.f:
        p = s.v[list(q)]
        n = np.cross(p[1] - p[0], p[2] - p[0]) + (np.cross(p[2] - p[0], p[3] - p[0]) if len(q) > 3 else 0)
        f.append(q if n @ (p.mean(0) - m) >= 0 else q[::-1])
    s.f = f
    return s


def torna(prof, c, n=32):
    """prof: [(yarıçap, y)] alttan üste, dışı dışarı bakar. c: tek renk ya da satır başına renk."""
    prof = A(prof, float)
    a = np.arange(n) * 2 * PI / n
    v = np.stack([prof[:, :1] * np.cos(a), np.repeat(prof[:, 1:], n, 1), -prof[:, :1] * np.sin(a)], -1)
    if not isinstance(c, str) and np.ndim(c) == 2: c = np.repeat(A(c)[:, None], n, 1)
    return izgara(v, c, True)


def silindir(a, b, h, c, n=20, r=.004, adim=.2):
    """a üst, b alt yarıçap; ortası 0."""
    r = min(r, h * .3, max(a, b) * .5)
    ara_ = [(b + (a - b) * t, -h / 2 + r + (h - 2 * r) * t) for t in np.linspace(0, 1, max(2, int(h / adim) + 1))]
    return torna([(0, -h / 2), (max(b - r, 1e-4), -h / 2), *ara_, (max(a - r, 1e-4), h / 2), (0, h / 2)], c, n)


def kure(r, c, n=20, m=12):
    t = np.linspace(-PI / 2, PI / 2, m)
    return torna(np.stack([r * np.cos(t), r * np.sin(t)], -1), c, n)


def yol(p, n):
    """Noktalardan geçen yumuşak eğri (Catmull-Rom), n nokta."""
    p = A(p, float)
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    u = np.linspace(0, len(p) - 1 - 1e-9, n)
    i = u.astype(int)
    t = (u - i)[:, None]
    a, b, c, d = q[i], q[i + 1], q[i + 2], q[i + 3]
    return .5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3)


def cerceveler(p):
    t = np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-12
    n = np.cross(t[0], [0, 0, 1] if abs(t[0][2]) < .9 else [1, 0, 0])
    out = []
    for k in t:
        n = n - (n @ k) * k
        n /= np.linalg.norm(n)
        out.append((n.copy(), np.cross(k, n)))
    return t, out


def boru(p, r, c, n=8, uc=True, doku=None):
    """Yol boyunca boru; r tek sayı ya da nokta başına. doku(i oranı, açı) -> yarıçap çarpanı."""
    p = A(p, float)
    r = np.broadcast_to(np.interp(np.linspace(0, 1, len(p)), np.linspace(0, 1, np.size(r)), np.ravel(r)), len(p))
    _, k = cerceveler(p)
    a = np.arange(n) * 2 * PI / n
    v = np.stack([p[i] + (r[i] * (doku(i / (len(p) - 1), a) if doku else 1) * np.stack([np.cos(a), np.sin(a)])).T @ A(k[i]) for i in range(len(p))])
    s = izgara(v, c if isinstance(c, str) or np.ndim(c) == 1 else np.repeat(A(c)[:, None], n, 1), True)
    if uc:
        for i, ters in ((0, True), (len(p) - 1, False)):
            m = len(s.v)
            s.v = np.vstack([s.v, p[i]]); s.c = np.vstack([s.c, s.c[i * n]])
            s.f += [((i * n + (j + 1) % n, i * n + j, m) if ters else (i * n + j, i * n + (j + 1) % n, m)) for j in range(n)]
    return s


def halka(r, t, c, yay=2 * PI, bas=0., n=40, m=8):
    a = bas + np.linspace(0, yay, n)
    return boru(np.stack([r * np.cos(a), r * np.sin(a), a * 0], -1), t, c, m, yay < 6.2)


def ice(l, b):
    """Kapalı 2B çizgiyi b kadar içeri alır (saat yönünün tersi çizgi)."""
    e = np.roll(l, -1, 0) - l
    n = np.stack([-e[:, 1], e[:, 0]], -1) / (np.linalg.norm(e, axis=1, keepdims=True) + 1e-12)
    m = n + np.roll(n, 1, 0)
    return l + b * m / np.maximum((m * n).sum(1, keepdims=True), .35)


def yon(l, art=True):
    l = A(l, float)
    s = (l[:, 0] * np.roll(l[:, 1], -1) - np.roll(l[:, 0], -1) * l[:, 1]).sum()
    return l if (s > 0) == art else l[::-1]


def icinde(l, p):
    a, b = l, np.roll(l, 1, 0)
    m = (a[:, 1] > p[1]) != (b[:, 1] > p[1])
    a, b = a[m], b[m]
    return bool((p[0] < (b[:, 0] - a[:, 0]) * (p[1] - a[:, 1]) / (b[:, 1] - a[:, 1]) + a[:, 0]).sum() % 2)


def levha(dis_, d, c, delik=(), pah=.006, arkasi=False):
    """2B çizgiden kalın levha: önü z = d/2. delik: içindeki boşlukların çizgileri."""
    ls = [yon(dis_)] + [yon(x, False) for x in delik]
    v, f, n = [], [], 0
    on, off = [], []
    for l in ls:
        k = len(l)
        halk = [(l, -d / 2), (l, d / 2 - pah), (ice(l, pah * .3), d / 2 - pah * .3), (ice(l, pah), d / 2)]
        for q, z in halk: v.append(np.c_[q, np.full(k, z)])
        for i in range(3):
            for j in range(k): f.append((n + i * k + j, n + i * k + (j + 1) % k, n + (i + 1) * k + (j + 1) % k, n + (i + 1) * k + j))
        on.append(halk[3][0]); off += range(n + 3 * k, n + 4 * k)
        n += 4 * k
    v = np.vstack(v)
    P2 = np.vstack(on)
    ke, m = [], 0
    for l in on: ke += [(m + j, m + (j + 1) % len(l)) for j in range(len(l))]; m += len(l)
    nk, _, uc, asil, *_ = delaunay_2d_cdt([Vector(p) for p in P2], ke, [], 1, 1e-6)
    ek = {}
    for t in uc:
        o = sum((A(nk[i][:]) for i in t), np.zeros(2)) / 3
        if not icinde(on[0], o) or any(icinde(h, o) for h in on[1:]): continue
        q = []
        for i in t:
            if not asil[i] and i not in ek: ek[i] = len(v); v = np.vstack([v, [*nk[i], d / 2]])          # çizgilerin kesiştiği yeni nokta
            q.append(off[asil[i][0]] if asil[i] else ek[i])
        a, b, e = v[q[0]], v[q[1]], v[q[2]]
        f.append(tuple(q) if np.cross(b - a, e - a)[2] > 0 else tuple(q[::-1]))
    s = S(v, f, c)
    if arkasi:
        t = S(v * A([1, 1, -1]), [q[::-1] for q in f], c)
        s = birles(s, t)
    return s


def sivri(w, h, omuz, n=14, x=0, y=0):
    """Sivri kemerli açıklık: w en, h tepe, omuz düz kısmın yüksekliği. Sol alttan başlar."""
    sag = [(w / 2, 0), (w / 2, omuz)]
    t = np.linspace(0, 1, n)[1:]
    a, b, c, d = A([w / 2, omuz]), A([w / 2, omuz + (h - omuz) * .5]), A([w * .2, h - (h - omuz) * .2]), A([0, h])
    for u in t: sag.append((1 - u) ** 3 * a + 3 * (1 - u) ** 2 * u * b + 3 * (1 - u) * u * u * c + u ** 3 * d)
    sag = A(sag)
    sol = (sag[:-1] * A([-1, 1]))[::-1]
    return np.vstack([sag, sol]) + A([x, y])


def yaprak(L, W, c, c2=None, bukum=.5, oyuk=.25, n=9, m=5, uc=1.):
    """Yaprak: dipten +y'ye uzar, ucu +z'ye bükülür."""
    t = np.linspace(0, 1, n)
    u = np.linspace(-1, 1, m)
    a = bukum * t
    ey, ez = np.cumsum(np.r_[0, np.cos(a[1:])]) * L / (n - 1), np.cumsum(np.r_[0, np.sin(a[1:])]) * L / (n - 1)
    g = W / 2 * np.sin(PI * t ** (.62 * uc)) ** .85 + .001
    T, U = np.meshgrid(t, u, indexing="ij")
    v = np.stack([U * g[:, None], ey[:, None] - oyuk * 0 * U, ez[:, None] + oyuk * g[:, None] * U ** 2], -1)
    c2 = c2 or c
    return izgara(v, ara(c, c2, np.clip(1 - np.abs(U) * 2.2, 0, 1) * .8 + T * .15))


def spiral(r, tur, n=40, bas=0., sik=.12):
    """İçe kıvrılan 2B sarmal, dıştan içe."""
    t = np.linspace(0, 1, n)
    a = bas + tur * 2 * PI * t
    q = r * (1 - (1 - sik) * t)
    return np.stack([q * np.cos(a), q * np.sin(a), 0 * a], -1)


def tac(L, W, acik, renk, damar, n=12, m=9):
    """Çiğdemin bir taç yaprağı: dibi 0'da, +y'ye çıkar, açıldıkça +z'ye yatar. Beyaz boğaz, koyu damarlar."""
    t, u = np.linspace(0, 1, n), np.linspace(-1, 1, m)
    a = .62 * np.exp(-t * 3.) + acik - .55 * t ** 1.6 * (1 - acik)                       # dikeyden sapma: kadeh biçimi
    ds = L / (n - 1)
    y, z = np.cumsum(np.r_[0, np.cos(a[1:])]) * ds, np.cumsum(np.r_[0, np.sin(a[1:])]) * ds
    g = W / 2 * (np.sin(PI * np.clip(t, 0, 1) ** 1.25 * .93 + .06) ** .7)
    T, U = np.meshgrid(t, u, indexing="ij")
    oyuk = .55 * g[:, None] * U ** 2 * (1 - .5 * T)
    N = np.stack([-np.sin(a), np.cos(a)], -1)                                            # içe bakan yön (y, z) -> kenarlar içe kıvrılır
    v = np.stack([U * g[:, None], y[:, None] + oyuk * np.sin(a)[:, None], z[:, None] - oyuk * np.cos(a)[:, None]], -1)
    v[..., 2] += .006 * L / .1 * (1 - T)
    c = ara("#fffaf6", renk, np.clip((T - .05) / .42, 0, 1) ** 1.1)
    k = (.5 + .5 * np.cos(U * PI * 4)) ** 3 * np.clip(1.15 - T, 0, 1) * np.clip(T * 5, 0, 1)
    c = c + (lin(damar) - c) * (.75 * k)[..., None]
    c = c + (lin("#efe6ff") - c) * (np.clip((np.abs(U) - .8) / .2, 0, 1) * .35 * T)[..., None]
    return izgara(v, c)


def kalin_tac(L, W, acik, renk, damar, kal=.03, n=16, m=13):
    """Koltuk için dolgun taç yaprağı: iki yüzü olan, kenarı yuvarlak."""
    s = tac(L, W, acik, renk, damar, n, m)
    v = s.v.reshape(n, m, 3)
    N = np.cross(np.gradient(v, axis=0), np.gradient(v, axis=1))
    N /= np.linalg.norm(N, axis=-1, keepdims=True) + 1e-9
    T, U = np.meshgrid(np.linspace(0, 1, n), np.linspace(-1, 1, m), indexing="ij")
    k = (kal / 2 * np.sqrt(np.clip(1 - np.abs(U) ** 3, 0, 1)) * np.sqrt(np.clip(1 - T ** 8, 0, 1)))[..., None]
    c = s.c.reshape(n, m, 3)
    return birles(izgara(v + N * k, c, ters=True), izgara(v - N * k, c * .94))


def koltuk():
    """Çiğdem koltuk: arkada yükselen, önde yatan taç yapraklar, sarı minder, yeşil sap ayaklar. Önü +z."""
    p, H = [], .3
    for i in range(6):
        a = i * PI / 3
        arka = math.cos(a) < -.2 or i == 3
        L, W, ac = (.52, .34, .34) if i == 3 else (.45, .32, .5) if arka else (.27, .27, 1.02)
        p.append(kalin_tac(L, W, ac, *LILA[0 if i % 2 else 2]).don(y=a).yer(.1 * math.sin(a), H - .02, .1 * math.cos(a)))
    r = np.r_[0, .07, .13, .165, .18, .165, .1, 0]; y = np.r_[.075, .073, .06, .04, .01, -.03, -.06, -.065]
    s = torna(np.c_[r, y][::-1], "#f9c851", 36)
    s.c = s.c + (lin("#f08a2c") - s.c) * (np.clip(1 - np.hypot(s.v[:, 0], s.v[:, 2]) / .1, 0, 1) * .55)[:, None]
    p.append(s.yer(y=H + .01))
    for i in range(4):
        a = i * PI / 2 + PI / 4; c, q = math.cos(a), math.sin(a)
        p.append(boru(yol([(0, H - .03, 0), (.1 * c, H - .12, .1 * q), (.13 * c, .1, .13 * q), (.21 * c, .012, .21 * q)], 14), [.045, .03, .022, .026], ara("#86bb63", "#5f9f58", np.linspace(0, 1, 14)), 10))
        if i % 2: p.append(yaprak(.15, .06, YESILLER[0], YESILLER[1], .9, .2, 7, 5).don(y=a).yer(.1 * c, H - .14, .1 * q))
    return birles(p)


YESILLER = ("#7dbb62", "#b5de8c")
LILA = (("#b79af2", "#6d45c9"), ("#a583ea", "#5b36b5"), ("#cdb8fa", "#7f5bd6"), ("#8f6be0", "#4b2a9d"))


def tepecik(L):
    """Ortadaki üç kollu turuncu tepecik ve sarı erkek organlar."""
    p = [boru([(0, 0, 0), (0, L * .5, 0)], [L * .02, L * .025], "#fbd98a", 6)]
    for i in range(3):
        k = boru(yol([(0, L * .48, 0), (0, L * .6, L * .05), (0, L * .7, L * .13)], 6), [L * .025, L * .04, L * .07], "#f58220", 7)
        e = boru([(0, L * .1, L * .07), (0, L * .5, L * .1)], [L * .02, L * .035], "#fbc02d", 6)
        p += [k.don(y=i * 2 * PI / 3), e.don(y=(i + .5) * 2 * PI / 3)]
    return birles(p)


def cigdem(L=.1, acik=.25, tur=0, sap=.12, n=9, m=7, taclar=True, yapraklar=5, tohum=0):
    """Bütün çiçek: sap (beyazdan mora), altı taç yaprak iki sırada, tepecik, ince çizgili yapraklar."""
    r = np.random.default_rng(tohum)
    a, b = LILA[tur % 4]
    t = np.linspace(0, 1, 6)
    p = [boru([(0, y, 0) for y in np.linspace(0, sap, 6)], [L * .07, L * .055, L * .06, L * .1], ara("#fbf7ee", b, np.clip(t * 1.5 - .75, 0, .6)), 7)]
    p.append(tepecik(L).yer(y=sap))
    if taclar:
        for i in range(6): p.append(tac(L * (1 if i % 2 else .96), L * (.52 if i % 2 else .46), acik * (1.1 if i % 2 else .9), a, b, n, m).don(y=i * PI / 3).yer(y=sap - L * .02))
    for i in range(yapraklar):
        h = (sap + L * .6) * r.uniform(.75, 1.15)
        p.append(yaprak(h, L * .1, "#5f9f58", "#e6f3dc", r.uniform(.4, 1.1), .1, 7, 5, 1.1).don(y=i * 2.4 + r.uniform(0, 1)))
    return birles(p)
