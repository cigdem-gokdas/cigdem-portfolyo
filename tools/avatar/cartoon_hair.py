"""Çizgi film (Pixar/Disney tarzı) uzun, hacimli, dalgalı saç: Blender içinde prosedürel üretim.

Kullanım (build_avatar.py içinden ya da test betiğinden):
    from cartoon_hair import build_cartoon_hair
    hair = build_cartoon_hair(body, rig, cfg)

Yapı:
  1. Kafa derisi kabuğu: Body'nin saç çizgisi üstündeki yüzleri, ~5 mm dışa itilmiş, koyu kök renginde (kel nokta kalmasın).
  2. Tutamlar (clump): kafa derisinden başlayıp kafa/boyun/omuz/gövde yüzeyine (BVH) çarparak yerçekimiyle akan
     "kılavuz eğriler"; sonra S-dalga/helis kıvrım eklenir, uçlara doğru güçlenir. Her kılavuz süpürülmüş yassı,
     uca doğru incelen bir altıgen tüp olur (iri, "clumpy" çizgi film saçı).
  3. Köşe rengi 'Col' (FLOAT_COLOR, aktif): kök -> orta -> uç degradesi + tutam başına küçük değişim + iç katman koyuluğu.
  4. Ağırlıklar: tepe=Head; çene altı Head->Neck->Spine2 (arkada), önde Spine2/Spine1 + omuz.
"""
import math
import random

import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

DEBUG = False
DEFAULTS = {
    'seed': 7,
    'clumps': 265,            # toplam tutam sayısı (üçgen bütçesine göre kısılır)
    'front_locks': 9,         # her omuz için öne düşen büyük tutam
    'length': 1.0,            # 1.0 = sırtın ortası; ölçek
    'curl_amp': 0.030,        # uçtaki dalga genliği (m)
    'curl_freq': 5.5,         # dalga/metre
    'part_offset': -0.018,    # ayrık çizgisi x (karakterin sağı = -X)
    'width': 0.021,           # tutam eni (m)
    'shell_offset': 0.005,    # kabuk kalınlığı
    'volume': 0.8,            # tepe/yan hacim çarpanı
    'colors': {'root': '#24130e', 'mid': '#3d2218', 'end': '#5a3424'},
    'max_tris': 60000,
    'segments': 22,
    'margin': 0.0085,          # gövdeden asgari mesafe (iç katman)
    'thick': 1.0,             # kalınlık/en oranı çarpanı (küçük = yassı şerit)
    'cup': 0.30,              # şerit kenarlarının kafaya doğru kıvrılması (kafa derisine yatma)
    'twist': 1.0,             # şerit burulma çarpanı
}


# ---------------------------------------------------------------- yardımcılar
def _hex2lin(h):
    h = h.lstrip('#')
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return np.array(out, np.float32)


def _smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def _eval_mesh(obj):
    """Nesnenin değerlendirilmiş (şekil anahtarı + modifier) köşe ve çokgenleri, dünya uzayında."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    mw = np.array(obj.matrix_world)
    co = co @ mw[:3, :3].T + mw[:3, 3]
    polys = [tuple(p.vertices) for p in me.polygons]
    ev.to_mesh_clear()
    return co, polys


def _vertex_normals(co, polys):
    nrm = np.zeros_like(co)
    for p in polys:
        a, b, c = co[p[0]], co[p[1]], co[p[2]]
        fn = np.cross(b - a, c - a)
        for i in p:
            nrm[i] += fn
    ln = np.linalg.norm(nrm, axis=1, keepdims=True)
    return nrm / np.maximum(ln, 1e-9)


def _eye_z(body):
    eyes = [o for o in bpy.data.objects if o.type == 'MESH' and ('eye' in o.name.lower()) and 'brow' not in o.name.lower()
            and 'lash' not in o.name.lower()]
    cos = []
    for o in eyes:
        cos += [o.matrix_world @ v.co for v in o.data.vertices]
    if not cos:
        return 1.314, -0.111
    return sum(c.z for c in cos) / len(cos), sum(c.y for c in cos) / len(cos)


class _Ctx:
    pass


# ---------------------------------------------------------------- bölge ve saç çizgisi
def _hairline(c, x, t):
    ax = np.abs(x)
    front = 0.046 - 0.034 * _smooth((ax - 0.015) / 0.065)
    side = -0.062
    w = _smooth((t - 0.30) / 0.22)
    return front * (1 - w) + side * w


def _scalp_mask(c, x, y, z):
    """Saç çizgisinin üstünde mi? (kafa derisi kabuğu). t: 0 yüz önü, 1 kafa arkası."""
    t = (y - c.ymin) / (c.ymax - c.ymin)
    dz = z - c.ez
    ax = np.abs(x)
    # alında saç çizgisi (merkezde yüksek, şakaklara doğru iner)
    hl = _hairline(c, x, t)
    # yüzün yanı (yanak) açık: |x| büyükken ve önde ise saç yok
    inside = (dz > hl) & (z > c.ez - 0.07)
    inside &= ~((t < 0.30) & (dz < 0.030) & (ax > 0.045))
    inside &= (dz > -0.07)
    return inside


# ---------------------------------------------------------------- tutam yürütme (simülasyon benzeri)
def _march(c, root, d0, flow, side_sgn, margin, front_lock, z_end, rng, volume, layer, persist=0.13):
    ds = 0.010
    p = Vector(root)
    d = Vector(d0).normalized()
    pts = [p.copy()]
    gravity = Vector((0, 0, -1))
    travelled = 0.0
    spread = (0.10 + 0.25 * layer) * volume
    for step in range(190):
        loc, nor, idx, dist = c.bvh.find_nearest(p, 0.5)
        if loc is None:
            sd, nor = 1.0, Vector((0, 0, 1))
        else:
            sd = dist if (p - loc).dot(nor) >= 0 else -dist
        s = travelled
        dz = p.z - c.ez
        # tepe/yan hacmi: kafa üstünde ve yanda daha dışarıda dur
        crown = float(_smooth((dz - 0.03) / 0.07)) * float(_smooth((0.19 - dz) / 0.05)) if dz < 0.19 else 0.0
        m = margin
        # kafa hizasında yanlarda hacim (yüzü çerçeveleyen kütle)
        head_band = float(_smooth((dz + 0.10) / 0.06)) * float(_smooth((0.10 - dz) / 0.06))
        m += 0.022 * volume * layer * float(_smooth((-dz - 0.07) / 0.16))
        # yönlendirme
        wflow = max(0.0, 1.0 - s / persist)
        gw = 0.30 + 0.9 * min(1.0, s / (persist * 0.95))
        nd = d * 0.78 + flow * wflow * 0.55 + gravity * gw * 0.35
        if front_lock and dz < -0.02:
            # öne ve göğse çek
            hit = c.bvh.ray_cast(Vector((p.x, -1.0, p.z)), Vector((0, 1, 0)))
            yf = hit[0].y if hit[0] is not None else -0.10
            pull = max(0.0, min(1.0, (p.y - (yf - 0.01)) / 0.04))
            nd += Vector((-0.10 * side_sgn, -0.55, 0.0)) * pull * float(_smooth((c.ez - 0.10 - p.z) / 0.06))
        if not front_lock and dz < -0.02:
            # arkadaki saç: kütle yanlara hafif yayılır, omuz hizasında sırta oturur
            nd += Vector((side_sgn * spread * 0.12, 0.05, 0.0)) * _smooth((-0.10 - dz) / 0.12)
        if dz < -0.02 and front_lock:
            nd += Vector((side_sgn * spread * 0.10, 0, 0))
        nd.normalize()
        # yüzeye yakınken teğet düzleme kay
        if sd < m * 1.8 and nd.dot(nor) < 0:
            nd -= nor * nd.dot(nor)
            if nd.length < 1e-4:
                nd = gravity.copy()
            nd.normalize()
        d = nd
        q = p + d * ds
        loc2, nor2, idx2, dist2 = c.bvh.find_nearest(q, 0.5)
        if loc2 is not None:
            sd2 = dist2 if (q - loc2).dot(nor2) >= 0 else -dist2
            if sd2 < m:
                q = loc2 + nor2 * m
        if p.z > 1.17:
            q.x = max(-c.hw - 0.025, min(c.hw + 0.025, q.x))
            q.y = min(q.y, c.ymax + 0.040)
        xl = 0.125 + 0.05 * float(_smooth((q.z - 1.12) / 0.06)) + 0.03 * layer * float(_smooth((q.z - 1.12) / 0.06))
        if abs(q.x) > xl:
            q.x = math.copysign(xl, q.x)
        d = (q - p)
        if d.length < 1e-6:
            d = gravity.copy()
        d.normalize()
        travelled += (q - p).length
        p = q
        pts.append(p.copy())
        if p.z < z_end:
            break
    return np.array([[v.x, v.y, v.z] for v in pts], np.float32)


def _resample(pts, n):
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    total = s[-1]
    u = np.linspace(0, total, n)
    out = np.stack([np.interp(u, s, pts[:, k]) for k in range(3)], axis=1)
    return out, total


def _relax(pts, it=3):
    p = pts.copy()
    for _ in range(it):
        p[1:-1] = 0.25 * p[:-2] + 0.5 * p[1:-1] + 0.25 * p[2:]
    return p


def _resolve(c, pts, margin, skip=2):
    out = pts.copy()
    for i in range(skip, len(out)):
        q = Vector(out[i].tolist())
        loc, nor, idx, dist = c.bvh.find_nearest(q, 0.3)
        if loc is None:
            continue
        sd = dist if (q - loc).dot(nor) >= 0 else -dist
        if sd < margin:
            q = loc + nor * margin
            out[i] = (q.x, q.y, q.z)
    return out


def _frames(pts, n0):
    """Dönmesiz (paralel taşımalı) çerçeve: T teğet, N ince eksen (yüzeye dik), B geniş eksen."""
    T = np.gradient(pts, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
    N = np.zeros_like(pts)
    n = n0 - T[0] * np.dot(n0, T[0])
    if np.linalg.norm(n) < 1e-6:
        n = np.cross(T[0], [1, 0, 0])
    N[0] = n / np.linalg.norm(n)
    for i in range(1, len(pts)):
        v = N[i - 1] - T[i] * np.dot(N[i - 1], T[i])
        ln = np.linalg.norm(v)
        N[i] = v / ln if ln > 1e-6 else N[i - 1]
    B = np.cross(T, N)
    return T, N, B


# ---------------------------------------------------------------- ana işlev
def build_cartoon_hair(body, rig, cfg):
    o = dict(DEFAULTS)
    o.update(cfg.get('cartoon_hair', {}) or {})
    col = dict(DEFAULTS['colors']); col.update(o.get('colors') or {})
    rng = random.Random(o['seed'])
    nrng = np.random.RandomState(o['seed'])

    # --- eski MPFB saç vekili sil
    hair_name = cfg.get('hair')
    for ob in list(bpy.data.objects):
        if ob.type == 'MESH' and hair_name and ob.name.endswith(hair_name) and ob is not body:
            me = ob.data
            bpy.data.objects.remove(ob, do_unlink=True)
            if me.users == 0:
                bpy.data.meshes.remove(me)
    old = bpy.data.objects.get('Hair')
    if old is not None and old is not body:
        me = old.data
        bpy.data.objects.remove(old, do_unlink=True)
        if me.users == 0:
            bpy.data.meshes.remove(me)

    # --- gövde geometri
    co, polys = _eval_mesh(body)
    c = _Ctx()
    c.bvh = BVHTree.FromPolygons([tuple(v) for v in co.tolist()], polys)
    c.ez, c.ey = _eye_z(body)
    head = co[co[:, 2] > c.ez - 0.02]
    head = head[(np.abs(head[:, 0]) < 0.14) & (head[:, 1] < 0.12)]
    sl = head[(head[:, 2] > c.ez - 0.01) & (head[:, 2] < c.ez + 0.04)]
    c.ymin, c.ymax = float(sl[:, 1].min()), float(sl[:, 1].max())
    c.ytop = float(co[:, 2].max())
    c.cy = 0.5 * (c.ymin + c.ymax)
    c.hw = float(np.abs(sl[:, 0]).max())

    # --- kabuk: saç çizgisinin üstündeki yüzler
    msk = _scalp_mask(c, co[:, 0], co[:, 1], co[:, 2])
    faces = [p for p in polys if all(msk[i] for i in p)]
    used = sorted({i for p in faces for i in p})
    remap = {v: k for k, v in enumerate(used)}
    vn = _vertex_normals(co, polys)
    crown_up = _smooth((co[:, 2] - (c.ez + 0.05)) / 0.07)
    dzs = co[:, 2] - c.ez
    tt = (co[:, 1] - c.ymin) / (c.ymax - c.ymin)
    hl_s = _hairline(c, co[:, 0], tt)
    ramp = _smooth((dzs - hl_s) / 0.018)
    off = 0.0012 + (o['shell_offset'] - 0.0012) * ramp
    sverts = co[used] + vn[used] * off[used][:, None]
    # sınır köşelerini saç çizgisi eğrisine oturt (basamak yok), sonra yüzeye geri izdüşür
    ecount = {}
    for p in faces:
        for k in range(len(p)):
            e = (min(p[k], p[(k + 1) % len(p)]), max(p[k], p[(k + 1) % len(p)]))
            ecount[e] = ecount.get(e, 0) + 1
    bverts = {v for e, n in ecount.items() if n == 1 for v in e}
    for v in bverts:
        i = remap[v]
        sc = (co[v, 2] - c.ez) - float(hl_s[v])
        if 0 < sc < 0.012 and tt[v] < 0.5 and abs(co[v, 0]) < 0.075:
            q = Vector((co[v, 0], co[v, 1], co[v, 2] - sc))
            loc, nor, idx, dist = c.bvh.find_nearest(q, 0.02)
            if loc is not None:
                sverts[i] = np.array(loc) + np.array(nor) * 0.0012
    sfaces = [tuple(remap[i] for i in p) for p in faces]
    shell_tri = sum(len(p) - 2 for p in sfaces)
    sx, sy, sz = sverts[:, 0], sverts[:, 1], sverts[:, 2]

    # --- kök örnekleme (kabuk yüzlerinden alan ağırlıklı)
    fc = np.array([sverts[list(p)].mean(axis=0) for p in sfaces])
    fa = np.array([np.linalg.norm(np.cross(sverts[p[1]] - sverts[p[0]], sverts[p[2]] - sverts[p[0]])) for p in sfaces])
    ft = (fc[:, 1] - c.ymin) / (c.ymax - c.ymin)
    fdz = fc[:, 2] - c.ez
    px0 = o['part_offset']
    part_x = lambda t: px0 + 0.006 * math.sin(t * 5.0)
    fpart = np.array([part_x(t) for t in ft])
    # ayrık çizgisine yakın (öndeki) yüzler ayrık olarak boş kalsın
    ok = ~((ft < 0.62) & (np.abs(fc[:, 0] - fpart) < 0.004) & (fdz > 0.0))
    wts = fa * (1.0 + 1.2 * _smooth((fdz - 0.05) / 0.06)) * ok

    total = o['clumps']
    n_front = 2 * o['front_locks']
    # saç çizgisi ve şakak bandında (yüzü çerçeveleyen) kökler için ayrı havuz
    band = ok & (ft < 0.50) & (fdz > -0.06) & (fdz < 0.05) & (np.abs(fc[:, 0]) > 0.055)
    chosen_front = []
    for sgn in (+1, -1):
        cand = np.where(band & (np.sign(fc[:, 0] - fpart) == sgn) & (np.abs(fc[:, 0]) > 0.055))[0]
        if len(cand) == 0:
            continue
        pr = fa[cand] / fa[cand].sum()
        chosen_front += [(int(i), sgn) for i in nrng.choice(cand, size=o['front_locks'], p=pr)]
    pr = wts / wts.sum()
    chosen_back = [int(i) for i in nrng.choice(len(sfaces), size=max(0, total - n_front), p=pr)]

    # --- tutam listesi
    clumps = []
    ring_n = 5
    segs = o['segments']

    def make(fi, front_lock, side):
        a, b, cc = (sverts[list(sfaces[fi])[k]] for k in range(3))
        r1, r2 = nrng.rand(), nrng.rand()
        if r1 + r2 > 1:
            r1, r2 = 1 - r1, 1 - r2
        root = a + r1 * (b - a) + r2 * (cc - a)
        t = (root[1] - c.ymin) / (c.ymax - c.ymin)
        sgn = side if side else (1 if root[0] > part_x(t) else -1)
        layer = rng.random()                               # 0 iç, 1 dış katman
        if front_lock:
            layer = 0.55 + 0.45 * layer
        # kök biraz kabuğun içine gömülü kalsın
        loc, nor, idx, dist = c.bvh.find_nearest(Vector(root.tolist()), 0.3)
        nrm_root = np.array(nor if nor is not None else (0, 0, 1))
        root = root - nrm_root * 0.003
        dz = root[2] - c.ez
        # akış alanı
        wf = 1 - _smooth((t - 0.30) / 0.25)
        f_front = Vector((sgn * 0.85, 0.65, -0.10))
        wx, wy = part_x(0.7), c.cy + 0.02
        rad = Vector((root[0] - wx, root[1] - wy, 0)); rad = rad.normalized() if rad.length > 1e-5 else Vector((0, 1, 0))
        f_crown = Vector((rad.x, max(rad.y, 0.0) * 0.6 + 0.30, -0.5))
        f_back = Vector((sgn * 0.12, 0.25, -1.0))
        wc = _smooth((t - 0.2) / 0.3) * (1 - _smooth((t - 0.85) / 0.2))
        flow = f_front * wf + f_crown * wc * (1 - wf) + f_back * _smooth((t - 0.75) / 0.25)
        if front_lock:
            flow = Vector((sgn * 0.55, -0.15, -0.8))
        if flow.length < 1e-4:
            flow = Vector((0, 0, -1))
        flow.normalize()
        z_end = (o['ez_back'] if not front_lock else o['ez_front'])
        z_end = z_end + rng.uniform(-0.05, 0.05) - (0.07 if layer < 0.35 and not front_lock else 0.0)
        z_end = c.ez - (c.ez - z_end) * o['length']
        margin = o['margin'] + 0.003 * layer
        pts = _march(c, root, flow * 0.6 + Vector(nrm_root.tolist()) * 0.0 + Vector((0, 0, -0.3)), flow, sgn, margin,
                     front_lock, z_end, rng, o['volume'], layer, 0.13 + 0.17 * wf)
        if len(pts) < 6:
            return None
        if DEBUG:
            bad = (pts[:, 1] < c.ymin + 0.005) & (np.abs(pts[:, 0]) < 0.07) & (pts[:, 2] > 1.22) & (pts[:, 2] < 1.40)
            if bad.any():
                print('FACESTRAND front=%s root=%s t=%.2f layer=%.2f flow=%s first_bad=%d' % (front_lock, np.round(root, 3), t, layer, np.round(flow[:], 2), int(np.argmax(bad))))
        pts, total_len = _resample(pts, segs)
        pts = _relax(pts, 3)
        # yerel çerçeve (kökte yüzey normali dışa)
        n0 = nrm_root
        T, N, B = _frames(pts, n0)
        # kıvrım
        s = np.linspace(0, 1, segs)
        amp = o['curl_amp'] * (0.9 + 0.2 * rng.random()) * (0.55 + 0.45 * layer)
        freq = o['curl_freq'] * (0.94 + 0.12 * rng.random())
        phase = 2 * math.pi * (3.0 * root[0] + 1.6 * root[1]) + rng.uniform(-0.5, 0.5)
        env = 0.12 * _smooth((s - 0.03) / 0.12) + 0.88 * _smooth((s - 0.14) / 0.5)
        ph = 2 * math.pi * freq * s * total_len + phase
        offs = (amp * env * np.sin(ph))[:, None] * B * 1.0 + (0.45 * amp * env * np.cos(ph))[:, None] * N
        # kıvrım uçta genişlesin
        offs *= (0.7 + 0.6 * s)[:, None]
        cp = pts + offs
        cp = _resolve(c, cp, o['margin'] * 0.75 + 0.004 * layer)
        cp = _relax(cp, 1)
        cp[0] = pts[0]
        if DEBUG:
            bad = (cp[:, 1] < c.ymin + 0.005) & (np.abs(cp[:, 0]) < 0.07) & (cp[:, 2] > 1.22) & (cp[:, 2] < 1.40)
            if bad.any():
                print('FACESTRAND2 front=%s root=%s t=%.2f layer=%.2f first_bad=%d' % (front_lock, np.round(root, 3), t, layer, int(np.argmax(bad))))
        T, N, B = _frames(cp, n0)
        # ribbon dönmesi: kıvrımla birlikte hafif burulma
        tw = 0.9 * o.get('twist', 1.0) * np.sin(ph + 1.2) * env
        width = o['width'] * (0.75 + 0.7 * rng.random()) * (1.25 if front_lock else 1.0) * (0.9 + 0.3 * layer)
        wv = width * (1.25 - 0.35 * _smooth(s / 0.35))
        tv = wv * o.get('thick', 1.0) * (0.50 + 0.30 * _smooth(s / 0.35))
        prof = np.minimum(1.0, 0.35 + s * 7.0) * (1 - 0.12 * s)
        prof *= 1 - 0.995 * _smooth((s - 0.60) / 0.40) ** 1.2
        prof = np.maximum(prof, 0.02)
        shade = 0.72 + 0.22 * rng.random()
        shade *= 0.80 + 0.20 * layer
        return dict(P=cp, T=T, N=N, B=B, tw=tw, wv=wv, tv=tv, prof=prof, s=s, shade=shade,
                    front=front_lock, side=sgn)

    o['ez_back'] = 1.01
    o['ez_front'] = 0.94
    for fi, sgn in chosen_front:
        cl = make(fi, True, sgn)
        if cl:
            clumps.append(cl)
    for fi in chosen_back:
        cl = make(fi, False, 0)
        if cl:
            clumps.append(cl)

    # --- üçgen bütçesi
    per = (segs - 1) * ring_n * 2 + ring_n
    while shell_tri + len(clumps) * per > o['max_tris'] and clumps:
        clumps.pop(rng.randrange(len(clumps)))

    # --- ağ oluştur
    verts, quads, colors, clump_ids = [list(map(tuple, sverts.tolist()))], [], [], []
    cols = [_hex2lin(col['root'])] * len(sverts)
    allv = [np.array(v, np.float32) for v in verts]
    allc = [np.array(cols, np.float32)]
    base = len(sverts)
    faces_out = [tuple(f) for f in sfaces]
    thetas = np.linspace(0, 2 * np.pi, ring_n, endpoint=False)
    lro = _hex2lin(col['root']); lmi = _hex2lin(col['mid']); len_ = _hex2lin(col['end'])
    for cl in clumps:
        ring = []
        s_i = cl['s']
        for i in range(segs):
            r = cl['prof'][i]
            tw = cl['tw'][i]
            cs, sn = math.cos(tw), math.sin(tw)
            Bv = cl['B'][i] * cs + cl['N'][i] * sn
            Nv = cl['N'][i] * cs - cl['B'][i] * sn
            cup = -(np.cos(thetas) ** 2)[:, None] * Nv[None, :] * cl['wv'][i] * 0.5 * r * o.get('cup', 0.30) * (1 - 0.5 * s_i[i])
            pts = (cup + cl['P'][i][None, :] + (np.cos(thetas)[:, None] * Bv[None, :] * cl['wv'][i] * 0.5 * r
                                           + np.sin(thetas)[:, None] * Nv[None, :] * cl['tv'][i] * 0.5 * r))
            ring.append(pts)
        ring = np.concatenate(ring, axis=0)
        s = cl['s']
        g = np.where((s < 0.45)[:, None], lro[None, :] * (1 - s[:, None] / 0.45) + lmi[None, :] * (s[:, None] / 0.45),
                     lmi[None, :] * (1 - (s[:, None] - 0.45) / 0.55) + len_[None, :] * ((s[:, None] - 0.45) / 0.55))
        g = g * cl['shade']
        g = np.repeat(g, ring_n, axis=0)
        allv.append(ring.astype(np.float32))
        allc.append(g.astype(np.float32))
        for i in range(segs - 1):
            for k in range(ring_n):
                k2 = (k + 1) % ring_n
                a = base + i * ring_n + k; b = base + i * ring_n + k2
                cc2 = base + (i + 1) * ring_n + k2; d = base + (i + 1) * ring_n + k
                faces_out.append((a, b, cc2, d))
        # uç kapağı
        tipc = [base + (segs - 1) * ring_n + k for k in range(ring_n)]
        faces_out.append(tuple(tipc))
        # kök kapağı (ters)
        faces_out.append(tuple(base + k for k in reversed(range(ring_n))))
        base += segs * ring_n
    V = np.concatenate(allv, axis=0)
    C = np.concatenate(allc, axis=0)

    me = bpy.data.meshes.new('Hair')
    me.from_pydata(V.tolist(), [], faces_out)
    me.update()
    try:
        me.shade_smooth()
    except Exception:
        for p in me.polygons:
            p.use_smooth = True
    hobj = bpy.data.objects.new('Hair', me)
    bpy.context.scene.collection.objects.link(hobj)

    # --- köşe rengi
    attr = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
    flat = np.concatenate([C, np.ones((len(C), 1), np.float32)], axis=1)
    attr.data.foreach_set('color', flat.ravel())
    me.color_attributes.active_color = attr
    try:
        me.color_attributes.render_color_index = me.color_attributes.find('Col')
    except Exception:
        pass

    # --- ağırlıklar
    names = {k: 'mixamorig:' + k for k in ('Head', 'Neck', 'Spine2', 'Spine1', 'LeftShoulder', 'RightShoulder')}
    vg = {k: hobj.vertex_groups.new(name=v) for k, v in names.items()}
    z = V[:, 2]; x = V[:, 0]; y = V[:, 1]
    head_z0 = c.ez - 0.085          # çene hizası
    w_head = 1 - _smooth((head_z0 - z) / 0.07)
    w_neck_zone = (1 - w_head)
    w_sp = _smooth(((head_z0 - 0.07) - z) / 0.07)
    w_neck = w_neck_zone * (1 - w_sp)
    w_low = w_neck_zone * w_sp                       # gövde grubu
    shoulder = _smooth((np.abs(x) - 0.035) / 0.06) * _smooth((1.17 - z) / 0.06) * (y < c.cy - 0.015) * 0.6
    sp1 = _smooth((1.04 - z) / 0.12) * 0.7
    w_sh = w_low * shoulder
    rem = w_low - w_sh
    w_s1 = rem * sp1
    w_s2 = rem - w_s1
    W = {'Head': w_head, 'Neck': w_neck, 'Spine2': w_s2, 'Spine1': w_s1,
         'LeftShoulder': np.where(x > 0, w_sh, 0.0), 'RightShoulder': np.where(x <= 0, w_sh, 0.0)}
    bm = bmesh.new(); bm.from_mesh(me)
    dl = bm.verts.layers.deform.verify()
    bm.verts.ensure_lookup_table()
    for k, arr in W.items():
        gi = vg[k].index
        for i in np.nonzero(arr > 1e-3)[0]:
            bm.verts[int(i)][dl][gi] = float(arr[i])
    bm.to_mesh(me); bm.free()

    # --- malzeme
    mat = bpy.data.materials.new('Hair')
    try:
        mat.use_nodes = True
    except Exception:
        pass
    nt = mat.node_tree
    pb = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    pb.inputs['Base Color'].default_value = (1, 1, 1, 1)
    pb.inputs['Roughness'].default_value = 0.55
    try:
        pb.inputs['Specular IOR Level'].default_value = 0.45
    except Exception:
        pass
    vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Col'
    nt.links.new(vc.outputs['Color'], pb.inputs['Base Color'])
    me.materials.append(mat)

    # --- iskelete bağla
    hobj.parent = rig
    hobj.matrix_parent_inverse = rig.matrix_world.inverted()
    md = hobj.modifiers.new('Armature', 'ARMATURE')
    md.object = rig
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    print('CARTOONHAIR clumps=%d tris=%d verts=%d' % (len(clumps), tris, len(me.vertices)))
    return hobj
