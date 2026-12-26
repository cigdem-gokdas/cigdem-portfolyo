"""Odayı modeller, ışığını Cycles ile pişirir, assets/oda.glb ve assets/oda-isik.webp yazar.
blender -b --factory-startup -P tools/room/build.py -- [--bak görünüm,...] [--ornek 64]   (--bak: yalnız önizleme çizer)"""
import math
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bpy
import numpy as np
from mathutils import Matrix, Vector
from shapes import *                                                         # noqa: F403

T0, KOK, OUT = time.time(), HERE.parents[1], HERE / "out"
OUT.mkdir(exist_ok=True)
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
sec = lambda ad, yok: argv[argv.index(ad) + 1] if ad in argv else yok
R = np.random.default_rng(7)

GUL, PEMBE, NANE, TEREYAG, GOK, MAVI, SEFTALI, KREM, KOYU = "#d9708f", "#f3a6bb", "#a9dcc6", "#f9da8f", "#a9d2f1", "#7fb2de", "#f9c3a0", "#fff3e6", "#6b4a55"
AHSAP, AHSAP2, AHSAP3, DUVAR, TAS = "#c99a6e", "#b07f55", "#e2b88c", "#f6b9cb", "#c9b3ad"
YESIL = ("#7dbb62", "#98cf74", "#5fa352", "#b5de8c")
EN, ARKA, ON, YAN, TEPE = 6.0, -1.5, 1.5, 2.3, 3.15                          # oda: en, arka, ön, duvar boyu, çatı tepesi

dugumler = []                                                                # (ad, tür, şekil, matris, ek bilgi)


def dugum(ad, tur, sekil, x=0, y=0, z=0, ry=0, rz=0, **ek):
    """tur: kabuk (ışığı dokuda), pismis (ışığı noktalarda), canli (sitede ışıklanır), parlak (kendi ışığı), dis (pencerenin dışı)"""
    c, s = math.cos(ry), math.sin(ry)
    M = np.eye(4); M[:3, :3] = A([[c, 0, s], [0, 1, 0], [-s, 0, c]]) @ A([[math.cos(rz), -math.sin(rz), 0], [math.sin(rz), math.cos(rz), 0], [0, 0, 1]]); M[:3, 3] = x, y, z
    dugumler.append((ad, tur, sekil, M, ek))


# --- kabuk: zemin, duvarlar, çatı, kirişler ----------------------------------------------------------------
kabuk = []
sira, dz = 9, (ON - ARKA + .5) / 9
for i in range(sira):
    x = -EN / 2 - (i * .83) % 1.6
    while x < EN / 2:
        a, b = max(x, -EN / 2), min(x + 1.6, EN / 2)
        if b - a > .03: kabuk.append(kutu(b - a - .008, .03, dz - .008, ("#e5bd92", "#dcb084", "#ebc79e", "#e0b78c")[int(R.integers(4))], .006, 9).yer((a + b) / 2, -.015, ARKA + dz * (i + .5)))
        x += 1.6
alt = kutu(EN + .1, .1, ON - ARKA + .6, "#6b4632", .01, .4).yer(0, -.083, .25)
PX, PW, PY, PH, KX, KW, KH = -.62, 1.34, .74, 1.5, 1.5, .92, 2.02            # pencere ve kapı
pencere, kapi = sivri(PW, PH, .72, x=PX, y=PY), sivri(KW, KH, 1.3, x=KX, y=.0)
duvar = A([(-EN / 2, 0), (EN / 2, 0), (EN / 2, YAN), (0, TEPE), (-EN / 2, YAN)])
kabuk.append(levha(duvar, .12, DUVAR, [pencere, kapi + A([0, .004])], .002).yer(z=ARKA - .06))
for s in (-1, 1):
    d = ON - ARKA + .3
    kabuk.append(kutu(.08, YAN + .05, d, DUVAR, 0, 9).yer(s * (EN / 2 + .04), YAN / 2, ARKA + d / 2))
    u, e = math.hypot(EN / 2, TEPE - YAN), math.atan2(TEPE - YAN, EN / 2)
    kabuk.append(kutu(u + .05, .06, d, "#f7dccd", 0, 9).don(z=-s * e).yer(s * EN / 4, (TEPE + YAN) / 2 + .03, ARKA + d / 2))
    kabuk.append(kutu(.06, .13, d, AHSAP3, .012, 9).yer(s * (EN / 2 - .02), .065, ARKA + d / 2))
    kabuk.append(kutu(.12, .12, d, AHSAP, .02, 9).yer(s * (EN / 2 - .05), YAN - .02, ARKA + d / 2))
    for z in (ARKA + .09, -.25, 1.0): kabuk.append(kutu(u, .11, .1, AHSAP if z < -.5 else AHSAP2, .02, 9).don(z=-s * e).yer(s * EN / 4, (TEPE + YAN) / 2 - .05, z))
    kabuk.append(kutu(.13, YAN, .13, AHSAP, .025, 9).yer(s * (EN / 2 - .06), YAN / 2, ARKA + .06))
kabuk.append(kutu(.12, .12, 3.2, AHSAP2, .02, 9).yer(0, TEPE - .07, .1))
kabuk.append(kutu(EN, .12, .11, AHSAP, .02, 9).yer(0, YAN - .02, ARKA + .05))
for a, b in ((-EN / 2, KX - KW / 2 - .07), (KX + KW / 2 + .07, EN / 2)): kabuk.append(kutu(b - a, .13, .05, AHSAP3, .012, 9).yer((a + b) / 2, .065, ARKA + .02))


def pervaz(l, t, d, c, alt=False):
    """Kemerli açıklığın çevresine ahşap pervaz; l sivri() çizgisi."""
    dis2 = ice(yon(l), -t)
    if not alt: dis2[np.argsort(dis2[:, 1])[:2], 1] = l[:, 1].min()
    return levha(dis2, d, c, [l], .012)


kabuk.append(pervaz(kapi, .085, .16, AHSAP2).yer(z=ARKA + .02))
kabuk.append(pervaz(pencere, .08, .15, AHSAP2, True).yer(z=ARKA + .02))
kabuk.append(kutu(PW + .34, .05, .24, AHSAP, .015, 9).yer(PX, PY - .06, ARKA + .09))
# halı: pembe, altın yapraklı
hx, hz, HX, HZ = -.08, .42, 1.34, .74
t = np.arange(96) * 2 * PI / 96
for k, c, y in ((1, "#e98fa5", .003), (.93, "#f5b3c0", .005), (.72, "#f0a0b3", .007), (.69, "#f8c3cd", .009)):
    ic = {1: .92, .93: .71, .72: .68}.get(k)                                    # üst katın altında kalan yer boş
    q = levha(np.stack([HX * k * np.cos(t), HZ * k * np.sin(t)], -1), .012, c, [np.stack([HX * ic * np.cos(t), HZ * ic * np.sin(t)], -1)] if ic else (), pah=.003).don(x=-PI / 2).yer(hx, y - .006, hz); kabuk.append(q)

# --- büyük mobilya: kabukla birlikte pişer -----------------------------------------------------------------
YER = {"books": (-2.02, -1.31, 0), "desk": (-.62, -1.17, 0), "trophy": (.46, -1.25, 0), "globe": (-1.3, -.92, 0), "blocks": (2.3, -1.02, 0),
       "briefcase": (-2.52, .12, 90), "mailbox": (2.42, .62, -90)}


def koy(esya, s):
    x, z, a = YER[esya]
    return s.kopya().don(y=a * PI / 180).yer(x, 0, z)


def esya(es, ad, tur, s, x=0, y=0, z=0, rz=0, **ek):
    X, Z, a = YER[es]; a *= PI / 180
    dugum(ad, tur, s, X + x * math.cos(a) + z * math.sin(a), y, Z - x * math.sin(a) + z * math.cos(a), a, rz, esya=es, **ek)


W, H, D = .82, 1.46, .28
kabuk.append(koy("books", birles(kutu(W, H, .02, "#fbe3dc", 0, 9).yer(0, H / 2, -D / 2 + .01), [kutu(.035, H, D, KREM, .01, 9).yer(s * W / 2, H / 2) for s in (-1, 1)], [kutu(W + (.06 if y == H else 0), .032, D + (.03 if y == H else 0), KREM, .01, 9).yer(0, y - .015) for y in (.05, .33, .62, 1.0, H)])))
kabuk.append(koy("desk", birles(kutu(1.1, .045, .48, KREM, .016, 9).yer(0, .57), kutu(.3, .13, .36, GOK, .014, 9).yer(.35, .48))))
kabuk.append(koy("trophy", birles(kutu(.72, .5, .3, NANE, .016, 9).yer(0, .25), kutu(.77, .04, .35, KREM, .014, 9).yer(0, .515), [kutu(.315, .4, .014, "#c4e9d9", .006, 9).yer(s * .17, .25, .152) for s in (-1, 1)])))

# --- küçük parçalar: ışığı noktalarda ----------------------------------------------------------------------
sus, yesil = [], []
RENKLER = (GUL, NANE, TEREYAG, GOK, SEFTALI, KREM, PEMBE, MAVI)
n = 3
def kitap(w, h, d, c): return birles(kutu(w, h, d, c, .004, .16), kutu(w * .7, h * .96, .004, "#fffaf2", 0, .3).yer(0, 0, -d / 2 - .001))
for y, x0, x1, en in ((.05, -.38, .38, .235), (.33, -.38, .14, .235), (1.0, -.38, -.02, .31)):
    x = x0
    while x < x1 - .03:
        w, h = .025 + (n * 7 % 5) * .006, en * (.72 + (n * 11 % 7) * .04)
        eg = .1 if n % 9 == 0 else 0
        sus.append(koy("books", kitap(w - .002, h, .17, RENKLER[n % 8]).don(z=eg).yer(x + w / 2, y + h / 2)))
        x += w + (.03 if eg else 0); n += 1


def saksi(r, c, k=8, boy=1.5):
    p = [torna([(0, 0), (r * .72, 0), (r * .95, r * 1.3), (r * 1.06, r * 1.32), (r * 1.06, r * 1.55), (r * .92, r * 1.55), (r * .9, r * 1.35), (0, r * 1.35)], c, 20)]
    for i in range(k): p.append(yaprak(r * boy * R.uniform(1.5, 2.3), r * .62, YESIL[i % 4], YESIL[3], R.uniform(.5, 1.5)).don(y=i * 2.4).yer(y=r * 1.3))
    return birles(p)


def ayaklar(l, h, c=AHSAP2, r=.024): return [silindir(r, r * .66, h, c, 12).don(x=z * .4, z=-x * .12).yer(x, h / 2, z) for x, z in l]


sus.append(koy("books", birles(kutu(.13, .13, .13, GOK, .02).yer(.28, .395, .02), saksi(.055, PEMBE, 7).yer(.22, 1.0), kutu(.12, .17, .012, TEREYAG, .004).don(x=-.12, y=.2).yer(-.28, .71, -.06), kutu(.1, .03, .15, GUL, .005).don(y=.2).yer(.29, .636), kutu(.1, .026, .14, NANE, .005).don(y=-.1).yer(.29, .664))))
sus.append(koy("desk", birles(ayaklar([(x, z) for x in (-.48, .48) for z in (-.17, .17)], .56), kure(.014, TEREYAG, 10, 7).yer(.35, .48, .19),
    silindir(.06, .07, .02, TEREYAG).yer(.42, .6, -.08), boru([(.42, .6, -.08), (.47, .82, -.08), (.38, .94, -.08)], .008, KOYU, 8), torna([(.03, .055), (.07, 0), (.075, 0), (.036, .066), (.0, .07)], TEREYAG, 20).don(z=-.5).yer(.345, .925, -.08),
    torna([(0, 0), (.036, .002), (.04, .02), (.04, .085), (.034, .085), (.034, .012), (0, .01)], NANE, 20).yer(-.4, .593, .08), halka(.022, .006, NANE, n=18, m=6).don(y=.6).yer(-.36, .638, .055),
    kutu(.17, .02, .12, TEREYAG, .004).don(y=.3).yer(-.38, .603, -.1), kutu(.16, .02, .115, GOK, .004).don(y=.1).yer(-.375, .623, -.1))))
sus.append(koy("globe", birles([boru([(0, .4, 0), (.2 * math.sin(i * 2 * PI / 3), 0, .2 * math.cos(i * 2 * PI / 3))], [.018, .012], AHSAP2, 10) for i in range(3)], silindir(.045, .045, .03, AHSAP2, 16).yer(0, .4), silindir(.018, .018, .12, TEREYAG, 12).yer(0, .465))))
sus.append(koy("blocks", birles(silindir(.29, .29, .035, KREM, 40).yer(0, .45), silindir(.26, .1, .012, KREM, 40).yer(0, .427), silindir(.03, .035, .42, AHSAP2, 14).yer(0, .23), torna([(0, 0), (.17, 0), (.165, .025), (.05, .05), (.03, .1)], AHSAP2, 28))))
sus.append(koy("briefcase", birles(ayaklar([(x, z) for x in (-.31, .31) for z in (-.1, .1)], .4, r=.02), kutu(.78, .05, .34, AHSAP3, .016).yer(0, .41), kutu(.74, .07, .31, PEMBE, .03).yer(0, .465))))
sus.append(koy("mailbox", birles(kutu(.07, .6, .07, AHSAP3, .012).yer(0, .3), silindir(.15, .17, .03, NANE, 28).yer(0, .015))))
for s, c in ((-.17, "#f7c95c"), (.17, "#d9dde6")): sus.append(koy("trophy", birles(kutu(.022, .13, .004, GUL, .001).don(z=.12).yer(s - .012, .37, .163), kutu(.022, .13, .004, GOK, .001).don(z=-.12).yer(s + .012, .37, .165), silindir(.034, .034, .01, c, 24).don(x=PI / 2).yer(s, .295, .168))))

# halının yaprakları
for i in range(14):
    a = i * 2 * PI / 14
    y = yaprak(.23, .12, "#e8c27c", "#d9a55a", 0, .03, 7, 5).don(x=-PI / 2).don(y=-a + (.5 if i % 2 else -.5))
    sus.append(y.yer(hx + HX * .82 * math.cos(a), .009, hz + HZ * .82 * math.sin(a)))
# kep
kep = birles(silindir(.095, .085, .08, MAVI, 24).yer(0, .055), kutu(.25, .016, .25, MAVI, .006).don(y=PI / 4).yer(0, .105), kure(.012, TEREYAG, 10, 7).yer(0, .118), boru([(0, .118, 0), (.13, .116, .055), (.14, .05, .062)], .0045, TEREYAG, 6), silindir(.008, .015, .045, TEREYAG, 10).yer(.14, .032, .062)).don(x=.16)
esya("books", "kep", "pismis", kep, 0, .625, .03)

# --- ağaç, dallar, sarmaşıklar, ışıklar ---------------------------------------------------------------------
def kabuklu(i, a): return 1 + .07 * np.sin(5 * a + 9 * i) + .04 * np.sin(11 * a - 14 * i)
KAB = ("#a97b58", "#8f6345")
def dal(p, r, k=40, m=14): t = np.linspace(0, 1, k); return boru(yol(p, k), r, ara(*KAB, .5 + .5 * np.sin(t * 23)), m, doku=kabuklu)
agac = [dal([(-2.72, -.05, -1.12), (-2.66, .35, -1.2), (-2.76, .95, -1.28), (-2.6, 1.55, -1.24), (-2.25, 1.98, -1.1), (-1.6, 2.2, -.98), (-.95, 2.3, -.95), (-.6, 2.22, -.9), (-.62, 2.08, -.88), (-.74, 2.13, -.88)], [.23, .16, .145, .13, .11, .085, .062, .045, .03, .018], 70, 16)]
for a, u in ((.3, .42), (1.3, .5), (2.4, .34), (-.6, .36)): agac.append(dal([(-2.7, .16, -1.12), (-2.7 + u * .6 * math.cos(a), .06, -1.12 + u * .6 * math.sin(a)), (-2.7 + u * 1.2 * math.cos(a + .2), -.02, -1.12 + u * 1.2 * math.sin(a + .2))], [.1, .06, .02], 12, 9))
agac.append(dal([(-2.73, .75, -1.2), (-2.6, .98, -1.0), (-2.72, 1.22, -.86), (-2.86, 1.08, -.8), (-2.78, .95, -.78), (-2.7, 1.04, -.77)], [.06, .055, .045, .035, .026, .012], 34, 10))
agac.append(dal([(-2.68, 1.4, -1.24), (-2.86, 1.8, -1.1), (-2.75, 2.12, -.9)], [.07, .045, .02], 18, 9))
agac.append(dal([(-1.75, 2.17, -1.0), (-1.62, 2.42, -.86), (-1.35, 2.5, -.75), (-1.28, 2.4, -.72)], [.05, .035, .022, .01], 18, 8))
agac.append(dal([(2.86, -.05, -1.3), (2.8, .8, -1.33), (2.84, 1.6, -1.3), (2.6, 2.1, -1.2), (2.1, 2.34, -1.1), (1.75, 2.3, -1.05), (1.8, 2.2, -1.03)], [.12, .085, .075, .065, .045, .025, .012], 46, 11))
yapraklar = []
def serp(p, k, boy, yay=.06):
    """Yol boyunca yaprak kümeleri."""
    q = yol(p, 60)
    for i in range(k):
        c = q[int(R.integers(60))] + R.normal(0, yay, 3)
        b = boy * R.uniform(.7, 1.25)
        yapraklar.append(yaprak(b, b * .55, YESIL[int(R.integers(4))], YESIL[3], R.uniform(.3, 1.1), .3, 6, 5).don(x=R.uniform(.6, 2.2), y=R.uniform(-1.3, 1.3), z=R.uniform(-1.2, 1.2)).yer(*c))
serp([(-2.6, 1.6, -1.12), (-2.2, 2.05, -.98), (-1.6, 2.25, -.86)], 26, .3)
serp([(-1.6, 2.42, -.84), (-1.0, 2.36, -.84)], 11, .24)
serp([(-2.86, 1.8, -1.0), (-2.75, 2.12, -.85)], 9, .3)
serp([(-2.75, .3, -.95), (-2.72, .9, -.98)], 5, .15)
serp([(2.75, 1.9, -1.15), (2.2, 2.32, -1.05)], 14, .24)
ampul, asma = [], []
def sarmasik(p, r=.013, her=.13, yap=.085, isik=.2, k=70):
    q = yol(p, k)
    u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    e = np.arange(k) * .9
    q2 = q + np.stack([.012 * np.cos(e), .012 * np.sin(e), .012 * np.sin(e * .7)], -1)
    asma.append(boru(q2, r, "#6fa457", 6))
    for i, s in enumerate(np.arange(.05, u[-1], her)):
        c = A([np.interp(s, u, q2[:, j]) for j in range(3)])
        b = yap * R.uniform(.7, 1.3)
        yapraklar.append(yaprak(b, b * .62, YESIL[int(R.integers(4))], YESIL[3], .5, .25, 5, 3).don(x=R.uniform(.9, 2.2), y=R.uniform(-1, 1), z=R.uniform(-1.5, 1.5)).yer(*c))
    if isik:
        for s in np.arange(isik / 2, u[-1], isik):
            c = A([np.interp(s, u, q[:, j]) for j in range(3)])
            ampul.append((c + A([0, -.045, .012])).tolist())
zb = ARKA + .14
sarmasik([(-2.9, 2.2, -.6), (-2.2, 2.05, -.4), (-1.3, 2.42, -.35), (-.5, 2.35, -.3), (0, 2.95, -.25)])
sarmasik([(0, 2.95, -.25), (.6, 2.36, -.3), (1.4, 2.44, -.35), (2.2, 2.08, -.4), (2.9, 2.2, -.6)])
sarmasik([(-2.9, 2.25, .7), (-1.7, 2.32, .75), (0, 2.98, .8), (1.7, 2.32, .75), (2.9, 2.25, .7)], isik=.24)
sarmasik([(-.2, YAN - .04, zb), (.25, YAN - .22, zb), (.7, YAN - .04, zb), (1.1, YAN - .15, zb), (1.5, YAN - .02, zb), (2.0, YAN - .2, zb), (2.6, YAN - .02, zb)], .011, .11, .075, .17)
sarmasik([(KX + KW / 2 + .12, .02, ARKA + .1), (KX + KW / 2 + .06, .6, ARKA + .11), (KX + KW / 2 + .13, 1.2, ARKA + .1), (KX + KW / 2 - .02, 1.75, ARKA + .11), (KX + .1, 2.12, ARKA + .12)], .011, .1, .08, 0)
sarmasik([(PX - PW / 2 - .1, PY - .1, ARKA + .1), (PX - PW / 2 - .06, 1.4, ARKA + .11), (PX - PW / 2 + .1, 1.95, ARKA + .11), (PX, 2.3, ARKA + .12)], .011, .1, .08, 0)
sarmasik([(2.93, 2.2, -.5), (2.91, 1.5, -.42), (2.93, .8, -.5)], .011, .1, .085, .22)
sarmasik([(-2.93, 2.2, .5), (-2.91, 1.6, .42), (-2.93, 1.0, .5)], .011, .1, .085, .22)
sarmasik([(W / 2 - .1 + YER["books"][0], H + .02, YER["books"][1] + .1), (YER["books"][0] + W / 2 + .02, H - .05, YER["books"][1] + .16), (YER["books"][0] + W / 2 + .03, H - .5, YER["books"][1] + .17)], .008, .07, .06, 0, 30)

# nilüfer lambalar: her biri tavandan sallanır
def nilufer(r):
    a = np.linspace(.28, 2 * PI - .28, 40)
    rr = np.linspace(0, 1, 7)
    T, U = np.meshgrid(rr, a, indexing="ij")
    yk = r * (.10 * T ** 2 - .16 * T ** 6 * (.5 + .2 * np.sin(U * 6)))
    ust = np.stack([r * T * np.cos(U), yk, r * T * np.sin(U)], -1)
    dam = np.clip(np.cos(U * 9) * 6 - 5, 0, 1) * np.clip(T * 3, 0, 1)
    s = izgara(ust, ara("#8ecb62", "#d3f0a4", np.clip(dam + .25 * T, 0, 1)))
    alt = izgara(ust - A([0, .012, 0]), "#c8ea94", ters=True)
    return birles(s, alt, silindir(.018, .03, .04, "#6fa457", 12).yer(0, .02))
LAMBA = [(-1.28, 1.98, .1, .2), (-.12, 2.12, -.45, .27), (.62, 2.3, .35, .2), (1.02, 1.98, -.7, .19), (2.25, 1.86, -.3, .21), (-2.05, 1.72, .2, .17)]
for i, (x, y, z, r) in enumerate(LAMBA):
    u = TEPE - abs(x) * (TEPE - YAN) / 3 - .02 - y
    ip = boru(yol([(0, 0, 0), (.02, -u * .3, 0), (-.015, -u * .7, .01), (0, -u + .03, 0)], 14), .008, "#6fa457", 6)
    dugum(f"lamba{i}", "pismis", birles(ip, nilufer(r).yer(y=-u)), x, y + u, z)
    dugum(f"ampul{i}", "parlak", birles(kure(.042, "#fff3c4", 14, 10).boy(1, 1.15, 1).yer(y=-u - .055)), x, y + u, z)

# yerdeki çiğdem kümeleri
kume = []
for j, (x, z, k, s) in enumerate(((-2.42, -.82, 5, 1.0), (-2.75, -.55, 3, .85), (.02, -1.36, 4, .8), (.95, -1.38, 3, .75), (2.02, -1.32, 3, .8), (2.82, -.62, 4, .95), (-2.8, .95, 5, 1.1), (2.78, 1.12, 6, 1.1), (-1.48, -1.38, 3, .8))):
    for i in range(k):
        a, u = i * 2.4 + j, .05 + .035 * i
        kume.append(cigdem(.085 * s * R.uniform(.85, 1.15), R.uniform(.12, .5), int(R.integers(4)), .1 * s * R.uniform(.8, 1.3), 7, 5, True, 3, j * 10 + i).don(x=R.uniform(-.15, .2), z=R.uniform(-.2, .2)).yer(x + u * math.cos(a), 0, z + u * math.sin(a) * .7))
# pencere içindeki saksılar, minder, yerdeki kitaplar
sus += [saksi(.075, "#e08f7f", 9).yer(PX - .47, PY - .035, ARKA + .1), saksi(.06, NANE, 8).yer(PX + .5, PY - .035, ARKA + .1), saksi(.13, GOK, 13).yer(2.72, 0, -1.3)]
minder = torna([(0, .0), (.17, .002), (.25, .05), (.262, .1), (.235, .155), (.12, .195), (0, .19)], SEFTALI, 40)
sus += [minder.yer(-1.95, .0, 1.0), kure(.02, GUL, 12, 8).yer(-1.95, .195, 1.0), birles(kutu(.2, .03, .15, GUL, .006).yer(0, .015), kutu(.19, .028, .14, TEREYAG, .006).don(y=.3).yer(.01, .045)).don(y=.4).yer(-1.52, 0, 1.12)]
# kara tahta ve saat
TX, TY = .5, 1.5
sus += [kutu(.94, .64, .035, AHSAP2, .012).yer(TX, TY, ARKA + .02), kutu(.88, .58, .006, "#86bf9f", 0, .1).yer(TX, TY, ARKA + .038), kutu(.5, .02, .05, AHSAP, .006).yer(TX, TY - .33, ARKA + .05), silindir(.007, .007, .06, KREM, 8).don(z=PI / 2).yer(TX - .1, TY - .312, ARKA + .055), silindir(.007, .007, .05, PEMBE, 8).don(z=PI / 2, y=.3).yer(TX + .05, TY - .312, ARKA + .055)]
SX, SY = 2.36, 1.55
sus += [silindir(.17, .17, .035, GOK, 40).don(x=PI / 2).yer(SX, SY, ARKA + .02), silindir(.145, .145, .04, KREM, 40).don(x=PI / 2).yer(SX, SY, ARKA + .022), [kure(.005 if i % 3 else .009, KOYU, 8, 6).yer(SX + .118 * math.sin(i * PI / 6), SY + .118 * math.cos(i * PI / 6), ARKA + .042) for i in range(12)]]
for ad, u, k in (("akrep", .075, .012), ("yelkovan", .11, .008)): dugum(ad, "canli", kutu(k, u, .006, KOYU, .002).yer(0, u / 2 - .01), SX, SY, ARKA + .047)
# pencere ahşabı: dal gibi kıvrımlı
g = [boru([(PX, PY, 0), (PX, PY + PH - .03, 0)], .018, AHSAP2, 8)]
for s in (-1, 1):
    g += [boru(yol([(PX, PY + .75, 0), (PX + s * .3, PY + .98, 0), (PX + s * .5, PY + 1.12, 0)], 14), .013, AHSAP2, 8), boru(yol([(PX, PY + .2, 0), (PX + s * .28, PY + .5, 0), (PX + s * .66, PY + .62, 0)], 14), .013, AHSAP2, 8), boru(spiral(.12, 1.4, 30, 0 if s < 0 else PI).copy() * A([1, s, 1]) + A([PX + s * .25, PY + .78, 0]), .009, AHSAP2, 6)]
sus.append(birles(g).yer(z=ARKA - .03))

# --- kapı kanatları -----------------------------------------------------------------------------------------
kp = sivri(KW - .02, KH - .015, 1.3, 14)
for s, ad in ((-1, "kapi_sol"), (1, "kapi_sag")):
    y = kp[kp[:, 0] * s >= -1e-6]
    y = np.vstack([y, [(0, 0)]]) if s < 0 else np.vstack([y, [(0, 0)]])
    y[np.abs(y[:, 0]) < 1e-6, 0] = s * .004
    y = yon(y)
    ic = ice(y, .062)
    k = [levha(y, .045, AHSAP, [ic], .008, True)]
    m = s * KW * .245
    k += [boru(spiral(.12, 1.5, 34, PI / 2) * A([s, 1, 1]) + A([m, 1.18, 0]), .009, AHSAP3, 6), boru(spiral(.12, 1.5, 34, -PI / 2) * A([s, 1, 1]) + A([m, .34, 0]), .009, AHSAP3, 6),
          boru(yol([(m - s * .1, .12, 0), (m + s * .09, .5, 0), (m - s * .09, .85, 0), (m + s * .06, 1.3, 0), (m - s * .1, 1.58, 0)], 34), .011, AHSAP3, 6), boru([(m - .16, .76, 0), (m + .16, .76, 0)], .012, AHSAP3, 6)]
    k += [yaprak(.12, .06, YESIL[0], YESIL[3], .3).don(z=a).yer(m + dx, yy, .012) for a, dx, yy in ((.8, .02, .5), (-.8, -.02, .85), (.9, 0, 1.3), (-.7, 0, 1.05))]
    k += [kure(.02, TEREYAG, 12, 8).yer(s * .035, .95, .035)]
    dugum(ad, "pismis", birles(k).yer(-s * (KW / 2 - .01)), KX + s * (KW / 2 - .01), 0, ARKA - .03)
    dugum(ad.replace("kapi", "cam"), "cam", levha(ic, .006, "#dff5ee", pah=.001).yer(-s * (KW / 2 - .01)), KX + s * (KW / 2 - .01), 0, ARKA - .03)

# --- bölüm eşyalarının oynayan parçaları ----------------------------------------------------------------------
esya("desk", "laptop", "pismis", birles(kutu(.42, .018, .25, PEMBE, .008), kutu(.36, .006, .11, KREM, .002).yer(0, .01, -.03), kutu(.12, .005, .06, KREM, .002).yer(0, .01, .075)), 0, .602, .09, oynar=1)
esya("desk", "ekran", "pismis", birles(kutu(.42, .28, .016, GUL, .008)).yer(0, .14).don(x=-.2), 0, .612, -.03, oynar=1)
def kupa(c, s):
    p = birles(kutu(.13, .045, .13, KOYU, .01).yer(0, .0225), silindir(.036, .05, .016, c, 24).yer(0, .052), silindir(.014, .022, .06, c, 16).yer(0, .085),
        torna([(0, .105), (.022, .108), (.055, .13), (.072, .17), (.078, .245), (.084, .25), (.074, .25), (.066, .175), (.04, .135), (0, .128)], c, 28), [halka(.034, .008, c, n=22, m=7).yer(x, .2) for x in (-.086, .086)])
    return p.boy(s)
a = np.arange(10) * PI / 5 + PI / 2; rr = np.where(np.arange(10) % 2, .011, .025)
yildiz = levha(np.stack([rr * np.cos(a), rr * np.sin(a)], -1), .008, KREM, pah=.002)
esya("trophy", "kupa", "canli", birles(kupa("#f7c95c", 1.1), yildiz.yer(0, .218, .084)), 0, .535, .05, oynar=1)
sus += [koy("trophy", kupa("#dfe3ec", .72).don(y=.2).yer(-.25, .535, -.02)), koy("trophy", kupa("#eab38c", .66).don(y=-.2).yer(.26, .535, -.02))]
# küre: iki yarım, içinde ışık. Kıtalar (boylam, enlem) çokgenleri, sadeleştirilmiş
KARA = (((-165, 65), (-125, 70), (-80, 72), (-60, 55), (-80, 28), (-97, 18), (-85, 12), (-105, 20), (-124, 40), (-135, 58)), ((-80, 8), (-50, 2), (-35, -8), (-48, -28), (-66, -54), (-75, -45), (-71, -18), (-81, -4)), ((-10, 36), (-9, 44), (-2, 49), (8, 56), (12, 68), (28, 71), (60, 70), (100, 77), (140, 73), (178, 67), (160, 58), (140, 52), (127, 38), (120, 24), (107, 10), (100, 14), (90, 22), (78, 8), (72, 20), (58, 25), (52, 14), (43, 13), (34, 30), (27, 37), (12, 44), (3, 42)),
        ((-16, 14), (-10, 33), (10, 37), (32, 31), (43, 11), (51, 11), (40, -10), (33, -28), (19, -35), (12, -18), (8, 4), (-8, 5)), ((114, -22), (130, -12), (143, -12), (153, -28), (145, -39), (130, -32), (116, -34)), ((-50, 60), (-25, 70), (-25, 82), (-60, 81)), ((-180, -72), (180, -72), (180, -90), (-180, -90)))
def karada(lo, la):
    i = np.zeros(lo.shape, bool)
    for k in KARA:
        k = A(k, float); j = np.roll(k, 1, 0); ic = np.zeros(lo.shape, bool)
        for (x1, y1), (x2, y2) in zip(k, j): ic ^= ((y1 > la) != (y2 > la)) & (lo < (x2 - x1) * (la - y1) / (y2 - y1 + 1e-9) + x1)
        i |= ic
    return i
def yarim(ust):
    la, lo = np.linspace(0, 90, 40) * (1 if ust else -1), np.linspace(-180, 180, 151)[:-1]
    if not ust: la = la[::-1]
    LA, LO = np.meshgrid(la, lo, indexing="ij")
    f = lambda q: np.stack([q * np.cos(np.radians(LA)) * np.cos(np.radians(LO)), q * np.sin(np.radians(LA)), -q * np.cos(np.radians(LA)) * np.sin(np.radians(LO))], -1)
    k = karada(LO, LA)
    c = np.where(k[..., None], np.where(((LA + LO * .3) % 60 < 30)[..., None], lin(NANE), lin("#bfe3a6")), lin(GOK))
    c = np.where((np.abs(LA) > 74)[..., None], lin("#fffaf2"), c)
    return birles(izgara(f(.2) * np.where(k, 1.012, 1)[..., None], c, True), izgara(f(.19)[::6, ::5], "#fff0b8", True, True))
for ad, u in (("kure_ust", True), ("kure_alt", False)): esya("globe", ad, "canli", yarim(u), 0, .745, 0, rz=-.32, oynar=1)
esya("globe", "kure_ic", "parlak", kure(.09, "#fff6cf", 20, 12), 0, .745, 0, oynar=1)
esya("globe", "kure_halka", "pismis", halka(.232, .011, TEREYAG, PI, -PI / 2, 30, 8), 0, .745, 0, rz=-.32, oynar=1)
for i, (c, x, y, a, z, s) in enumerate(((GOK, -.11, 0, .12, 0, .15), (MAVI, .07, 0, -.1, 0, .15), (NANE, -.03, .15, .3, 0, .15), (TEREYAG, 0, .3, -.18, 0, .125), (PEMBE, .19, 0, .5, .14, .095))):
    X, Z, _ = YER["blocks"]
    dugum(f"kup{i}", "pismis", birles(kutu(s, s, s, c, .014), [kutu(s * .8, s * .8, .003, "#fffaf6", 0, .04).yer(0, 0, s / 2).don(y=q) for q in (0, PI / 2, PI, -PI / 2)]), X + x, .468 + y + s / 2, Z + .02 + z, a, esya="blocks", oynar=1, boy=s)
def canta(alt):
    h = .15 if alt else .12
    y = h / 2 if alt else h / 2
    p = [kutu(.4, h, .13, GOK, .03).yer(0, y), [kutu(.03, h, .137, MAVI, .008).yer(s * .13, y) for s in (-1, 1)], kutu(.408, .016, .141, KREM, .006).yer(0, h - .005 if alt else .005)]                     # kenar 3 mm taşar; aynı düzlemdeki yüzler titrer
    p += [kutu(.055, .035, .02, TEREYAG, .006).yer(0, h - .01 if alt else .012, .068)] if alt else [halka(.058, .012, KOYU, PI, n=20).yer(0, h)]
    return birles(p)
esya("briefcase", "canta", "pismis", canta(True), 0, .5, 0, oynar=1)
esya("briefcase", "canta_kapak", "pismis", canta(False).yer(0, 0, .065), 0, .651, -.065, oynar=1)
# posta kutusu
k = [(-.1, 0), (.1, 0)] + [(.1 * math.cos(a), .11 + .1 * math.sin(a)) for a in np.linspace(0, PI, 22)]
esya("mailbox", "kutu", "pismis", birles(levha(k, .33, GUL, [np.stack([A(k)[:, 0] * .9, (A(k)[:, 1] - .1) * .9 + .1], -1)], .01), levha([((x) * .965, (y - .105) * .965 + .105) for x, y in k], .012, "#c25d7c").yer(0, 0, -.15), kutu(.01, .15, .02, TEREYAG, .004).yer(.118, .16), kutu(.01, .05, .07, TEREYAG, .004).yer(.118, .215, .025)), 0, .6, 0, oynar=1)
esya("mailbox", "kutu_kapak", "pismis", birles(levha(A(k) * 1.06, .016, PEMBE, pah=.006), kure(.012, TEREYAG, 10, 7).yer(0, .155, .014)), 0, .598, .172, oynar=1)
# çiğdem koltuklar: biri masanın önünde, biri küplerin masasının yanında
sus += [koltuk().don(y=.5).yer(-.1, 0, -.62), koltuk().boy(.94).don(y=-1.0).yer(2.52, 0, -.3)]

# --- uçan parçalar: kitap, zarf, kâğıt, taç yaprağı (sitede başta gizli) ------------------------------------------
dugum("ucan_kitap_sol", "canli", birles(kutu(.13, .19, .008, GUL, .003).yer(-.065), kutu(.12, .178, .012, "#fffaf0", .003).yer(-.06, 0, .009)), 0, -5, 0)
dugum("ucan_kitap_sag", "canli", birles(kutu(.13, .19, .008, GUL, .003).yer(.065), kutu(.12, .178, .012, "#fffaf0", .003).yer(.06, 0, .009)), 0, -5, 0)
dugum("ucan_zarf", "canli", birles(kutu(.16, .1, .006, KREM, .002), boru([(-.077, .047, .004), (0, -.006, .005), (.077, .047, .004)], .0016, "#e3bfae", 5), silindir(.015, .015, .004, GUL, 18).don(x=PI / 2).yer(0, -.002, .006)), 0, -5, 0)
dugum("ucan_kagit", "canli", birles(kutu(.12, .16, .003, "#fffdf8", .001), [kutu(.08 if i else .05, .008, .002, PEMBE if i == 0 else GOK, 0).yer(-.0 if i else -.015, .05 - i * .024, .002) for i in range(5)]), 0, -5, 0)
dugum("ucan_tac", "canli", tac(.07, .036, .3, *LILA[2], 8, 7), 0, -5, 0)

# --- taş kemer: ekranın çerçevesi --------------------------------------------------------------------------------
kemer = []
KG, KY, OM = 2.0, 1.36, 1.0                                                     # yarı en, yay yüksekliği, omuz
def kemer_nokta(t, dd=0.):                                                    # t: 0 sol alt, 1 sağ alt
    L1 = OM + .8; Lt = 2 * L1 + 4.4; s = t * Lt
    if s < L1: return A([-KG - dd, s - .8]), A([-1., 0])
    if s > Lt - L1: return A([KG + dd, Lt - s - .8]), A([1., 0])
    a = PI - (s - L1) / 4.4 * PI
    return A([(KG + dd) * math.cos(a), OM + (KY + dd) * math.sin(a)]), A([math.cos(a), math.sin(a)])
N = 27
for i in range(N):
    a, b = (i + .03) / N, (i + .97) / N
    l = [kemer_nokta(t)[0] for t in np.linspace(a, b, 5)] + [kemer_nokta(t, .27)[0] for t in np.linspace(b, a, 5)]
    kemer.append(levha(yon(l), .26 + .03 * (i % 3 == 0), ("#d8c2ba", "#cdb5ae", "#dfccc3", "#c8b0ab")[i * 7 % 4], pah=.03))
kemer_yap = []
for s in (-1, 1):
    q = yol([(s * (KG + .12), -.5, .16), (s * (KG + .02), .2, .17), (s * (KG + .14), .9, .17), (s * (KG - .02), 1.5, .17), (s * (KG - .4), 2.05, .17), (s * 1.1, 2.33, .17)], 60)
    kemer.append(boru(q, .016, "#6fa457", 7))
    for i in range(2, 60, 2):
        b = R.uniform(.09, .16); kemer.append(yaprak(b, b * .62, YESIL[int(R.integers(4))], YESIL[3], .5, .25, 6, 5).don(x=R.uniform(.2, .9), z=R.uniform(-2, 2)).yer(*q[i]))
dugum("kemer", "pismis", birles(kemer), 0, 0, 1.75)

# --- dışarısı: puslu orman ----------------------------------------------------------------------------------------
dis_ = []
def pus(c, z): return ara(c, "#d8f0dd", min(.74, max(0, (-z - 1.9) / 6.4)))
g = np.linspace(0, 1, 12)
v = np.stack([np.stack([np.linspace(-7, 7, 15), np.full(15, -.6 + 6 * q), np.full(15, -7.2)], -1) for q in g])
dis_.append(izgara(v, np.repeat(ara("#cdebd2", "#eafbf4", g)[:, None], 15, 1)))
v = np.stack([np.stack([np.linspace(-6, 6, 25), np.full(25, -.02) + .03 * np.sin(np.arange(25) * 1.7 + q * 9), np.full(25, z)], -1) for q, z in zip(g, np.linspace(-1.55, -7.1, 12))])
dis_.append(izgara(v, np.stack([np.broadcast_to(pus("#9ccf83", z), (25, 3)) for z in np.linspace(-1.55, -7.1, 12)]), ters=True))
v = np.stack([np.stack([1.5 + np.linspace(-.34, .34, 5) * (1 + q * .3) + .35 * math.sin(q * 3), np.full(5, .02 + .012 * q), np.full(5, z)], -1) for q, z in zip(g, np.linspace(-1.52, -6, 12))])
dis_.append(izgara(v, np.stack([np.broadcast_to(pus("#ecd3a8", z), (5, 3)) for z in np.linspace(-1.52, -6, 12)]), ters=True))
for i in range(17):
    z = -2.7 - 4 * R.random(); x = -4 + 7.6 * (i + R.random() * .7) / 17
    if abs(x - 1.5 - .35 * math.sin((-z - 1.5) / 1.5)) < .5: x += .9
    r = R.uniform(.09, .2)
    dis_.append(boru(yol([(x, -.1, z), (x + R.normal(0, .08), 1.2, z), (x + R.normal(0, .25), 3.4, z)], 10), [r * 1.5, r, r * .8], pus("#9a6f4c", z), 9))
    for _ in range(5):
        q = kure(R.uniform(.35, .75), pus(YESIL[int(R.integers(4))], z), 14, 9); q.v *= 1 + .1 * np.sin(q.v[:, :1] * 11 + q.v[:, 1:2] * 13); q.c = q.c * (1 + .22 * np.clip(q.v[:, 1:2], -.7, .7)); dis_.append(q.boy(1, .72, .7).yer(x + R.normal(0, .5), R.uniform(1.75, 3.1), z + R.normal(0, .2)))
for i in range(64):
    z = -1.95 - 4.4 * R.random(); x = -4.2 + 8 * R.random()
    if abs(x - 1.5) < .62 + .1 * (-z): continue
    q = kure(R.uniform(.16, .36), pus(YESIL[i % 4], z), 12, 8); q.v *= 1 + .12 * np.sin(q.v[:, :1] * 17 + q.v[:, 1:2] * 19); q.c = q.c * (1 + .7 * np.clip(q.v[:, 1:2], -.3, .3)); dis_.append(q.yer(x, .08 if i < 24 else R.uniform(.35, .8) + .06 * (-z), z))
for i in range(16):
    s = 1 if i % 2 else -1; z = -1.75 - .16 * i
    q = cigdem(.12, .3, i, .1, 6, 5, True, 3, i); q.c = q.c + (lin("#d8f0dd") - q.c) * min(.6, max(0, (-z - 1.7) / 5)); dis_.append(q.yer(1.5 + s * (.42 + .05 * (i % 3)), 0, z))
dugum("orman", "dis", birles(dis_))

dugum("kabuk", "kabuk", birles(kabuk))
dugum("sus", "pismis", birles(sus, alt))
dugum("agac", "pismis", birles(agac, asma))
dugum("yapraklar", "pismis", birles(yapraklar))
dugum("kume", "pismis", birles(kume))
dugum("isiklar", "parlak", birles([birles(kure(.013, "#fff0b0", 8, 6), silindir(.006, .008, .02, "#6fa457", 6).yer(0, .018)).yer(*p) for p in ampul]))
print("MODEL", {d[0]: len(d[2].v) for d in dugumler if len(d[2].v) > 1500}, sum(len(d[2].v) for d in dugumler), round(time.time() - T0, 1))

# --- Blender sahnesi -------------------------------------------------------------------------------------------
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
def malzeme(ad, guc=0, kara=False):
    m = bpy.data.materials.new(ad); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = .75; b.inputs["Specular IOR Level"].default_value = .2
    c = nt.nodes.new("ShaderNodeVertexColor"); c.layer_name = "Col"
    if kara: b.inputs["Base Color"].default_value = (0, 0, 0, 1)
    else: nt.links.new(c.outputs["Color"], b.inputs["Base Color"])
    if guc: nt.links.new(c.outputs["Color"], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = guc
    return m
MAT = {"kabuk": malzeme("Kabuk"), "pismis": malzeme("Pismis"), "canli": malzeme("Canli"), "parlak": malzeme("Parlak", 5), "dis": malzeme("Dis", 1, True), "cam": malzeme("Cam", .3)}
CEV = A([[1, 0, 0], [0, 0, -1], [0, 1, 0]])                                    # site -> Blender eksenleri
nesne = {}
for ad, tur, s, M, ek in dugumler:
    w = s.v @ M[:3, :3].T + M[:3, 3]
    me = bpy.data.meshes.new(ad); me.from_pydata((w @ CEV.T).tolist(), [], s.f); me.update()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    for n_, veri in (("Col", s.c), ("Isik", np.ones_like(s.c))): me.color_attributes.new(n_, "FLOAT_COLOR", "POINT").data.foreach_set("color", np.c_[veri, np.ones(len(veri))].astype(np.float32).ravel())
    me.color_attributes.active_color = me.color_attributes["Isik"]
    me.materials.append(MAT[tur])
    o = nesne[ad] = bpy.data.objects.new(ad, me); bpy.context.collection.objects.link(o)
    if tur == "cam" or ad.startswith(("ucan", "kapi")) and "--bak" not in argv and ad.startswith("ucan"): o.hide_render = True
    if tur in ("dis",): o.visible_shadow = o.visible_diffuse = False
sc = bpy.context.scene
sc.render.engine = "CYCLES"; sc.cycles.samples = int(sec("--ornek", 160)); sc.cycles.max_bounces = 6
try:
    pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "METAL"; pr.get_devices()
    for d_ in pr.devices: d_.use = d_.type == "METAL"
    sc.cycles.device = "GPU"
except Exception as e: print("GPU yok", e)
sc.view_settings.view_transform = "Standard"
sc.world = bpy.data.worlds.new("W"); sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs[0].default_value = (.96, .94, 1, 1); sc.world.node_tree.nodes["Background"].inputs[1].default_value = .75
def isik(tur, p, guc, renk, boy=1., hedef=None):
    l = bpy.data.lights.new(tur, tur); l.energy = guc; l.color = lin(renk)
    if tur == "AREA": l.size = boy
    elif tur == "SUN": l.angle = boy
    else: l.shadow_soft_size = boy
    o = bpy.data.objects.new("L", l); bpy.context.collection.objects.link(o); o.location = CEV @ A(p, float)
    if hedef is not None: o.rotation_euler = Vector(CEV @ (A(hedef, float) - A(p, float))).to_track_quat("-Z", "Y").to_euler()
isik("SUN", (-1.9, 4.6, -6), 3.2, "#fff0cf", .03, (-.2, 0, .5))
isik("AREA", (0, 2.5, 5.2), 120, "#fff4ec", 4., (0, .9, -.6))
for x, y, z, r in LAMBA: isik("POINT", (x, y - .16, z), 3.2, "#ffe3a0", .07)
isik("AREA", (PX, 1.5, ARKA - .3), 14, "#e2ffe9", 1.2, (PX, .9, 1))


def cek(ad, p, h, w=1440, hh=810, fov=27):
    c = bpy.data.objects.get("K") or bpy.data.objects.new("K", bpy.data.cameras.new("K"))
    if c.name not in bpy.context.collection.objects: bpy.context.collection.objects.link(c)
    c.location = CEV @ A(p, float); c.rotation_euler = Vector(CEV @ (A(h, float) - A(p, float))).to_track_quat("-Z", "Y").to_euler()
    c.data.sensor_fit = "VERTICAL"; c.data.angle = math.radians(fov); sc.camera = c
    sc.render.resolution_x, sc.render.resolution_y = w, hh; sc.cycles.use_denoising = True; sc.render.filepath = str(OUT / f"{ad}.png"); bpy.ops.render.render(write_still=True)


BAK = {"oda": ((0, 1.95, 7.1), (0, 1.17, 0)), "sol": ((-1.6, 1.2, 2.6), (-2.0, 1.1, -1)), "cicek": ((1.6, 1.15, .1), (2.5, .78, -.2)), "kapi": ((1.2, 1.3, 2.4), (1.5, 1.05, -1.5)), "koltuk": ((.3, .95, 1.1), (-.1, .42, -.7)), "sag": ((1.4, 1.3, 2.6), (2.2, .8, -.4))}
if "--bak" in argv:
    for g_ in sec("--bak", "oda").split(","): cek(g_, *BAK[g_], *((720, 540, 32) if g_ != "oda" else ()))
    print("BAK", round(time.time() - T0, 1)); sys.exit()
import bake                                                                    # noqa: E402
bake.yap(dugumler, nesne, {"ampul": np.round(ampul, 3).tolist(), "yer": YER, "kapi": KX, "tahta": [TX, TY, ARKA + .0425], "kemer": KG}, KOK, OUT)
print("BITTI", round(time.time() - T0, 1))
