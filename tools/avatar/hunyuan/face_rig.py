"""bust_colored.glb -> yüz animasyonuna hazır büst (gözler, göz kapakları, ağız, şekil anahtarları).

Çalıştırma (arayüzsüz):
    blender -b -P tools/avatar/hunyuan/face_rig.py
Çıktılar: bust_face.blend, bust_face.glb, face_rig.json, eye_tex.png

Not: MediaPipe işaretleri bu çizgi film yüzünde gürültülü çıktığı için göz/ağız/kaş
konumları, orto-render görüntüsünde (900 px kırpma, bkz. PX2W) elle uydurulmuş
noktalardır. Yüz yönü -Y, yukarı +Z; karakterin sol tarafı +X.
"""
import bpy, bmesh, json, math, os, heapq
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "bust_colored.glb")
OUT_BLEND = os.path.join(HERE, "bust_face.blend")
OUT_GLB = os.path.join(HERE, "bust_face.glb")
OUT_JSON = os.path.join(HERE, "face_rig.json")
EYE_TEX = os.path.join(HERE, "eye_tex.png")

# ------------------------------------------------------------------ yardımcılar
X1, Z1 = -0.0484294, 0.2398189        # 900 px'lik yüz kırpmasının merkezi (burun ucu işareti), 1 px = 0.001


def px2w(p):
    p = np.asarray(p, float)
    return np.stack([X1 - 0.45 + p[..., 0] * 0.001, Z1 + 0.45 - p[..., 1] * 0.001], -1)


def sstep(e0, e1, x):
    t = np.clip((np.asarray(x, float) - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def catmull(pts, n=12, closed=False):
    P = np.asarray(pts, float); m = len(P); out = []
    for i in (range(m) if closed else range(m - 1)):
        p0 = P[(i - 1) % m] if (closed or i > 0) else P[0]
        p1, p2 = P[i], P[(i + 1) % m]
        p3 = P[(i + 2) % m] if (closed or i + 2 < m) else P[-1]
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    if not closed:
        out.append(P[-1])
    return np.array(out)


# ------------------------------------------------------------------ elle uydurulmuş yer işaretleri (px)
EYE_PX = {   # outer/inner = dış/iç köşe; upper dıştan içe, lower içten dışa
    "R": dict(outer=(238, 333), inner=(380, 342),      # ekranın solu = karakterin sağ gözü (-X)
              upper=[(250, 314), (272, 300), (305, 292), (338, 297), (362, 315)],
              lower=[(372, 362), (348, 378), (315, 385), (282, 384), (258, 372), (243, 352)]),
    "L": dict(outer=(696, 258), inner=(528, 282),      # ekranın sağı = karakterin sol gözü (+X)
              upper=[(685, 240), (660, 226), (625, 220), (590, 224), (560, 236), (540, 252)],
              lower=[(536, 294), (556, 308), (588, 320), (625, 320), (662, 306), (688, 282)]),
}
MOUTH_PX = [(402, 559), (420, 558), (450, 553), (480, 549), (500, 544), (520, 538), (545, 527), (570, 516), (592, 505)]
INSET = 0.92
EYE_R = 0.115          # göz küresi yarıçapı
LID_T = 0.012          # kapak kalınlığı payı
IRIS_R, PUPIL_R = 0.042, 0.017
JAW_THETA = 0.34       # jawOpen = 1 için eğim (rad)

# ------------------------------------------------------------------ sahne
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
ob = bpy.data.objects["HyShape"]
ob.name = "Bust"; me = ob.data; me.name = "Bust"
n0 = len(me.vertices)
bvh0 = BVHTree.FromObject(ob, bpy.context.evaluated_depsgraph_get())


def y_front(x, z):
    h = bvh0.ray_cast(Vector((x, -3.0, z)), Vector((0, 1, 0)))
    return h[0].y if h[0] is not None else 0.0


# saç maskesi (daha önce renk kümelemesiyle çıkarıldı; köşe sırası aynı)
hair0 = np.load(os.path.join(HERE, "hair_mask.npy")).astype(float)
assert len(hair0) == n0

bm = bmesh.new(); bm.from_mesh(me)
bm.verts.ensure_lookup_table()
L_hair = bm.verts.layers.float.new("hair")
L_side = bm.verts.layers.float.new("sside")
for v in bm.verts:
    v[L_hair] = hair0[v.index]
cl = bm.loops.layers.color.get("Color") or bm.loops.layers.float_color.get("Color")


def vcol(v):
    cs = [np.array(l[cl][:4]) for l in v.link_loops if l[cl][3] > 0.5]
    return np.mean(cs, 0) if cs else np.array([0.8, 0.6, 0.55, 1.0])


def poly_eye(key):
    e = EYE_PX[key]
    up = px2w(catmull([e["outer"], *e["upper"], e["inner"]], 14))
    lo = px2w(catmull([e["inner"], *e["lower"], e["outer"]], 14))
    c = np.concatenate([up, lo]).mean(0)
    up = c + INSET * (up - c); lo = c + INSET * (lo - c)
    cors = sorted([up[0], up[-1]], key=lambda p: p[0])
    eu = cors[1] - cors[0]; eu /= np.linalg.norm(eu); ev = np.array([-eu[1], eu[0]])
    d = dict(c=c, up=up, lo=lo, eu=eu, ev=ev)
    poly = np.concatenate([up, lo[1:-1]])
    ang = np.arctan2(*(poly - c)[:, ::-1].T)      # arctan2(dz, dx)
    o = np.argsort(ang); d["ang"] = ang[o]; d["rad"] = np.linalg.norm(poly - c, axis=1)[o]
    st_up = np.stack([(up - c) @ eu, (up - c) @ ev], 1); st_lo = np.stack([(lo - c) @ eu, (lo - c) @ ev], 1)
    ou, ol = np.argsort(st_up[:, 0]), np.argsort(st_lo[:, 0])
    d["su"], d["tu"] = st_up[ou, 0], st_up[ou, 1]; d["sl"], d["tl"] = st_lo[ol, 0], st_lo[ol, 1]
    d["hl"] = float(max(abs(st_up[:, 0]).max(), abs(st_lo[:, 0]).max()))
    return d


EYE = {k: poly_eye(k) for k in "LR"}


def poly_r(E, ang):
    return np.interp(ang, E["ang"], E["rad"], period=2 * np.pi)


# ------------------------------------------------------------------ 1) göz açıklıkları
eye_outer = {}
for k, E in EYE.items():
    c = E["c"]
    sel = []
    for f in bm.faces:
        g = f.calc_center_median()
        if f.normal.y > -0.05 and False:
            continue
        dx, dz = g.x - c[0], g.z - c[1]
        if abs(dx) > 0.2 or abs(dz) > 0.2:
            continue
        if math.hypot(dx, dz) < poly_r(E, math.atan2(dz, dx)):
            sel.append(f)
    yf = min(f.calc_center_median().y for f in sel)
    sel = [f for f in sel if f.calc_center_median().y < yf + 0.08]
    # kenar boşlukları temizle: yalnızca tek bir halka kalsın
    for it in range(12):
        if it == 0:
            bmesh.ops.delete(bm, geom=sel, context="FACES")
        fins = [f for f in bm.faces if sum(e.is_boundary for e in f.edges) >= 2
                and math.hypot(f.calc_center_median().x - c[0], f.calc_center_median().z - c[1]) < 0.15]
        if fins:
            bmesh.ops.delete(bm, geom=fins, context="FACES")
            continue
        bm.verts.ensure_lookup_table(); bm.edges.ensure_lookup_table()
        bnd = [e for e in bm.edges if e.is_boundary and all(math.hypot(v.co.x - c[0], v.co.z - c[1]) < 0.15 for v in e.verts)]
        cnt = {}
        for e in bnd:
            for v in e.verts:
                cnt[v] = cnt.get(v, 0) + 1
        bad = [v for v, q in cnt.items() if q != 2]
        print('eye', k, 'it', it, 'sel', len(sel), 'bnd', len(bnd), 'bad', len(bad), [(cnt[v], round(v.co.x-c[0],3), round(v.co.z-c[1],3)) for v in bad])
        if not bad:
            break
        bmesh.ops.delete(bm, geom=list({f for v in bad for f in v.link_faces}), context="FACES")
    # halkayı sırala
    adj = {}
    for e in bnd:
        a_, b_ = e.verts; adj.setdefault(a_, []).append(b_); adj.setdefault(b_, []).append(a_)
    start = next(iter(adj)); loop = [start]; prev = None; cur = start
    while True:
        nxt = [w for w in adj[cur] if w is not prev]
        nx = nxt[0] if prev is not None else adj[cur][0]
        if nx is start:
            break
        loop.append(nx); prev, cur = cur, nx
    assert len(loop) == len(adj), "göz halkası tek parça değil"
    # konturun üzerine oturt (açıya göre), y'yi yumuşat
    ys = np.array([v.co.y for v in loop])
    for _ in range(2):
        ys = (np.roll(ys, 1) + ys * 2 + np.roll(ys, -1)) / 4
    for v, y in zip(loop, ys):
        ang = math.atan2(v.co.z - c[1], v.co.x - c[0]); r = poly_r(E, ang)
        v.co.x = c[0] + r * math.cos(ang); v.co.z = c[1] + r * math.sin(ang); v.co.y = y
    eye_outer[k] = loop

# göz küresi merkezleri ve iç halka
EYE_C = {}
eye_inner = {}
for k, E in EYE.items():
    c = E["c"]; loop = eye_outer[k]
    yc = -9
    for v in loop:
        d = math.hypot(v.co.x - c[0], v.co.z - c[1])
        yc = max(yc, v.co.y + LID_T + math.sqrt(EYE_R ** 2 - d ** 2))
    EYE_C[k] = (float(c[0]), float(yc), float(c[1]))
    inner = []
    for v in loop:
        x = c[0] + 0.96 * (v.co.x - c[0]); z = c[1] + 0.96 * (v.co.z - c[1])
        y = yc - math.sqrt(EYE_R ** 2 - (x - c[0]) ** 2 - (z - c[1]) ** 2) - 0.0008
        inner.append(bm.verts.new((x, y, z)))
    for i in range(len(loop)):
        a_, b_ = loop[i], loop[(i + 1) % len(loop)]
        e = bm.edges.get((a_, b_))
        f0 = e.link_faces[0]
        fw = any(l.vert is a_ and l.link_loop_next.vert is b_ for l in f0.loops)
        w_a, w_b = inner[i], inner[(i + 1) % len(loop)]
        f = bm.faces.new((b_, a_, w_a, w_b) if fw else (a_, b_, w_b, w_a))
        f.smooth = True
        for l in f.loops:
            src = l.vert if l.vert in loop else loop[inner.index(l.vert)]
            col = vcol(src)
            if l.vert not in loop:
                col = col * np.array([0.82, 0.66, 0.66, 1.0])
            l[cl] = tuple(col)
    for w, v in zip(inner, loop):
        w[L_hair] = 0.0
    eye_inner[k] = inner

# ------------------------------------------------------------------ 2) ağız yarığı
mp = px2w(catmull(MOUTH_PX, 14))
seg = np.linalg.norm(np.diff(mp, axis=0), axis=1); cum = np.concatenate([[0], np.cumsum(seg)])
mouth_len = cum[-1]
bm.verts.ensure_lookup_table(); bm.edges.ensure_lookup_table()


def dist_poly(x, z):
    d = np.hypot(mp[:, 0] - x, mp[:, 1] - z)
    return d.min()


cand = {}
eyeverts = {v for k in EYE for v in eye_outer[k] + eye_inner[k]}
for v in bm.verts:
    if v in eyeverts or not v.link_faces:
        continue
    if abs(v.co.x - mp[:, 0].mean()) > 0.14 or abs(v.co.z - mp[:, 1].mean()) > 0.1:
        continue
    d = dist_poly(v.co.x, v.co.z)
    if d < 0.02 and v.co.y < y_front(v.co.x, v.co.z) + 0.03:
        cand[v] = d
vA = min(cand, key=lambda v: math.hypot(v.co.x - mp[0, 0], v.co.z - mp[0, 1]))
vB = min(cand, key=lambda v: math.hypot(v.co.x - mp[-1, 0], v.co.z - mp[-1, 1]))
dist = {vA: 0.0}; prevv = {}; pq = [(0.0, id(vA), vA)]
while pq:
    d0, _, v = heapq.heappop(pq)
    if v is vB:
        break
    if d0 > dist.get(v, 1e9):
        continue
    for e in v.link_edges:
        w = e.other_vert(v)
        if w not in cand:
            continue
        ln = math.hypot(w.co.x - v.co.x, w.co.z - v.co.z)
        cost = ln * (1 + 90 * (cand[w] + cand[v]) * 0.5)
        if d0 + cost < dist.get(w, 1e9):
            dist[w] = d0 + cost; prevv[w] = v; heapq.heappush(pq, (d0 + cost, id(w), w))
path = [vB]
while path[-1] is not vA:
    path.append(prevv[path[-1]])
path = path[::-1]
# yay uzunluğuna göre yeniden konumla
pl = np.array([math.hypot(path[i].co.x - path[i - 1].co.x, path[i].co.z - path[i - 1].co.z) for i in range(1, len(path))])
pc = np.concatenate([[0], np.cumsum(pl)]) / pl.sum() * mouth_len
ys = np.array([v.co.y for v in path])
for _ in range(2):
    ys[1:-1] = (ys[:-2] + 2 * ys[1:-1] + ys[2:]) / 4
for v, s_, y in zip(path, pc, ys):
    v.co.x = float(np.interp(s_, cum, mp[:, 0])); v.co.z = float(np.interp(s_, cum, mp[:, 1])); v.co.y = float(y)
orig_pos = [v.co.copy() for v in path]
pedges = [bm.edges.get((path[i], path[i + 1])) for i in range(len(path) - 1)]
assert all(pedges)
bmesh.ops.split_edges(bm, edges=pedges)
bm.verts.ensure_lookup_table()
kd = KDTree(len(bm.verts))
for v in bm.verts:
    kd.insert(v.co, v.index)
kd.balance()
slit_up, slit_lo, slit_corner = [], [], []
for i, p in enumerate(orig_pos):
    vs = [bm.verts[j] for (_, j, _) in kd.find_range(p, 1e-6)]
    if len(vs) == 1:
        vs[0][L_side] = 0.0; slit_corner.append(vs[0]); continue
    assert len(vs) == 2, len(vs)
    sc = []
    for v in vs:
        zs = [f.calc_center_median().z for f in v.link_faces]
        sc.append(np.mean(zs) - v.co.z)
    up, lo = (vs[0], vs[1]) if sc[0] > sc[1] else (vs[1], vs[0])
    up[L_side] = 1.0; lo[L_side] = -1.0
    slit_up.append(up); slit_lo.append(lo)
print("slit", len(slit_up), "corner", len(slit_corner))

# ------------------------------------------------------------------ mesh'e geri yaz
bm.verts.index_update()
for f in bm.faces:
    f.smooth = True
idx = lambda lst: [v.index for v in lst]
RING_O = {k: idx(eye_outer[k]) for k in EYE}
RING_I = {k: idx(eye_inner[k]) for k in EYE}
SLIT_UP, SLIT_LO, SLIT_C = idx(slit_up), idx(slit_lo), idx(slit_corner)
bm.to_mesh(me); bm.free()
nv = len(me.vertices)
P0 = np.empty(nv * 3); me.vertices.foreach_get("co", P0); P0 = P0.reshape(-1, 3)
hair = np.zeros(nv); sside = np.zeros(nv)
me.attributes["hair"].data.foreach_get("value", hair); me.attributes["sside"].data.foreach_get("value", sside)
me.attributes.remove(me.attributes["hair"]); me.attributes.remove(me.attributes["sside"])
ed = np.empty(len(me.edges) * 2, np.int32); me.edges.foreach_get("vertices", ed); ed = ed.reshape(-1, 2)

# ------------------------------------------------------------------ 3) yerel koordinatlar
cR, cL = EYE["R"]["c"], EYE["L"]["c"]
U2 = (cL - cR) / np.linalg.norm(cL - cR); V2 = np.array([-U2[1], U2[0]])
U3 = np.array([U2[0], 0, U2[1]]); V3 = np.array([V2[0], 0, V2[1]]); EY = np.array([0, 1.0, 0])
Mxz = (mp[0] + mp[-1]) / 2
sl_a = (mp - Mxz) @ U2; sl_b = (mp - Mxz) @ V2
o = np.argsort(sl_a); sl_a, sl_b = sl_a[o], sl_b[o]
HW = float(max(abs(sl_a[0]), abs(sl_a[-1])))
sv = np.array(SLIT_UP + SLIT_C)
sa = (P0[sv][:, [0, 2]] - Mxz) @ U2; o = np.argsort(sa)
sl_y_a, sl_y = sa[o], P0[sv][o, 1]
yM = float(np.interp(0, sl_y_a, sl_y))
M3 = np.array([Mxz[0], yM, Mxz[1]])
PIV = M3 + 0.05 * V3 + np.array([0, 0.33, 0])


def b_slit(a): return np.interp(a, sl_a, sl_b)
def y_slit(a): return np.interp(a, sl_y_a, sl_y)


def local(P):
    d = P - M3
    return d @ U3, d @ V3


# anchor'lar (yerel a,b)
def anc(px):
    d = px2w(px) - Mxz
    return float(d @ U2), float(d @ V2)


BROW = {"R": (anc((350, 225)), anc((225, 230))), "L": (anc((470, 180)), anc((650, 125)))}   # (iç, dış)
NOSTRIL = {"R": anc((440, 466)), "L": anc((488, 456))}
B_CHIN = anc((520, 690))[1]
print("HW", HW, "yM", yM, "B_CHIN", B_CHIN, "brow", BROW)

# yüz kapısı G: saç değil + göz/kaş/ağız bölgeleri, çizge üzerinde yumuşatılır
a_all, b_all = local(P0)
zone = np.zeros(nv, bool)
for k in EYE:
    zone |= np.hypot(P0[:, 0] - EYE[k]["c"][0], P0[:, 2] - EYE[k]["c"][1]) < 0.14
for k in BROW:
    (ai, bi), (ao, bo) = BROW[k]
    t = np.clip(((a_all - ai) * (ao - ai) + (b_all - bi) * (bo - bi)) / ((ao - ai) ** 2 + (bo - bi) ** 2), 0, 1)
    dd = np.hypot(a_all - (ai + t * (ao - ai)), b_all - (bi + t * (bo - bi)))
    zone |= dd < 0.06
zone |= np.hypot(a_all, b_all) < 0.17
dfront = np.array([P0[i, 1] - y_front(P0[i, 0], P0[i, 2]) for i in range(nv)])
zone &= dfront < 0.12
G = np.where(zone, 1.0, 1.0 - hair)
for _ in range(8):
    s_ = np.zeros(nv); c_ = np.zeros(nv)
    np.add.at(s_, ed[:, 0], G[ed[:, 1]]); np.add.at(s_, ed[:, 1], G[ed[:, 0]])
    np.add.at(c_, ed[:, 0], 1); np.add.at(c_, ed[:, 1], 1)
    G = s_ / np.maximum(c_, 1)
    G[zone] = np.maximum(G[zone], 0.0); G[zone] = 1.0
DEPTH = 1 - sstep(0.10, 0.25, dfront)           # yüzün önünden uzak (ense, saç arkası) köşeler
DEPTH *= 1 - sstep(0.35, 0.5, P0[:, 1] - yM)


# göz çevresinde kalan boyalı "beyaz" lekeleri ten rengine çevir
ca_ = me.color_attributes["Color"]
lv = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", lv)
lc = np.empty(len(me.loops) * 4); ca_.data.foreach_get("color", lc); lc = lc.reshape(-1, 4)
mx_, mn_ = lc[:, :3].max(1), lc[:, :3].min(1); sat_ = (mx_ - mn_) / np.maximum(mx_, 1e-6)
ringv = np.zeros(nv, bool)
for k in EYE:
    ringv[RING_O[k]] = True; ringv[RING_I[k]] = True
ez = np.zeros(nv, bool)
for k in EYE:
    ez |= np.hypot(P0[:, 0] - EYE[k]["c"][0], P0[:, 2] - EYE[k]["c"][1]) < 0.16
skin_sel = (np.abs(a_all) < 0.2) & (b_all > 0.04) & (b_all < 0.2) & (hair < 0.5) & (dfront < 0.05)
skin_l = skin_sel[lv] & (sat_ > 0.1) & (mn_ > 0.3)
SKIN = lc[skin_l, :3].mean(0)
whiteish = (mn_ > 0.62) & (sat_ < 0.16) & ez[lv] & ~ringv[lv]
lc[whiteish, :3] = SKIN
ca_.data.foreach_set("color", lc.ravel())
print("SKIN", SKIN, "white loops fixed", int(whiteish.sum()))


class Ctx:
    pass


def make_ctx(P, side, G=None, D=None):
    c = Ctx(); c.P = P; c.a, c.b = local(P); c.y = P[:, 1]
    c.bs = c.b - b_slit(c.a)
    sd = np.sign(c.bs) * (np.abs(c.bs) > 1e-4)
    c.side = np.where(side != 0, side, sd)
    c.flag = side
    n = len(P)
    c.G = np.ones(n) if G is None else G
    c.D = np.ones(n) if D is None else D
    return c


def tow(da=0, db=0, dy=0):
    da, db, dy = np.broadcast_arrays(np.asarray(da, float), np.asarray(db, float), np.asarray(dy, float))
    return da[:, None] * U3 + db[:, None] * V3 + dy[:, None] * EY


def rot(P, ang):
    r = P - PIV; ax = U3 / np.linalg.norm(U3)
    c = np.cos(ang)[:, None]; s = np.sin(ang)[:, None]
    return PIV + r * c + np.cross(ax, r) * s + ax[None] * (r @ ax)[:, None] * (1 - c)


def jaw_w(c):
    a, bs = c.a, c.bs
    r = 0.004 + 0.9 * np.maximum(0, np.abs(a) - HW)
    s = sstep(-r, r, -bs)
    s = np.where(c.flag > 0, 0.0, np.where(c.flag < 0, 1.0, s))
    lat = 1 - sstep(0.12, 0.25, np.abs(a))
    vert = sstep(B_CHIN - 0.14, B_CHIN, c.b)
    lipc = 1 - 0.5 * sstep(0.5 * HW, 1.1 * HW, np.abs(a)) * (1 - sstep(0.03, 0.12, -bs))
    return s * lat * vert * lipc * c.D * c.G


def lipw(c, ra=1.9, rbu=0.10, rbl=0.15):
    rb = np.where(c.bs > 0, rbu, rbl)
    rho = np.sqrt((c.a / (HW * ra)) ** 2 + (c.bs / rb) ** 2)
    return (1 - sstep(0.3, 1.0, rho)) * c.D * c.G


def gcorner(c, sgn, rc=0.085):
    ac = sgn * HW; bc = float(b_slit(ac))
    return np.exp(-((c.a - ac) ** 2 + (c.bs + b_slit(c.a) - bc) ** 2) / rc ** 2) * c.D * c.G


def gpt(c, a0, b0, rc):
    return np.exp(-((c.a - a0) ** 2 + (c.b - b0) ** 2) / rc ** 2) * c.D * c.G


def base_keys(c, which):
    """Taban deformasyonlar: ad -> (n,3) yer değiştirme. which: 'bust'|'bag'|'lower'."""
    K = {}
    n = len(c.P)
    z = np.zeros(n)
    up = (c.side > 0).astype(float); lo = (c.side < 0).astype(float)
    wj = jaw_w(c)
    K["jawOpen"] = rot(c.P, JAW_THETA * wj) - c.P
    lb = 1 - sstep(0.03, 0.09, -c.bs)
    K["mouthClose"] = rot(c.P, -JAW_THETA * 0.95 * wj * lb) - c.P
    if which == "lower":
        K["mouthFunnel"] = tow(-c.a * 0.22, 0, 0); K["mouthPucker"] = tow(-c.a * 0.38, 0, 0)
        return K
    lw = lipw(c)
    sgn = {"L": 1, "R": -1}
    # kıvrımlar
    K["mouthFunnel"] = tow(-c.a * 0.25 * lw, c.bs * 0.25 * lw + c.side * 0.022 * lw, -0.055 * lw)
    K["mouthPucker"] = tow(-c.a * 0.42 * lw, c.bs * 0.15 * lw, -0.040 * lw)
    for k, s_ in sgn.items():
        g = gcorner(c, s_); ck = gpt(c, s_ * 0.15, 0.11, 0.09)
        K["mouthSmile" + k] = tow(s_ * 0.035 * g, 0.045 * g + 0.012 * ck, 0.012 * g - 0.010 * ck)
        K["mouthFrown" + k] = tow(-s_ * 0.008 * g, -0.040 * g, 0.004 * g)
        K["mouthStretch" + k] = tow(s_ * 0.055 * g, -0.010 * g, 0.004 * g)
        K["mouthDimple" + k] = tow(s_ * 0.010 * g, 0.005 * g, 0.014 * g)
        half = sstep(-0.03, 0.04, s_ * c.a)
        K["mouthPress" + k] = tow(s_ * 0.008 * lw * half, -c.side * 0.011 * lw * half, 0.004 * lw * half)
        # yanak
        gc = gpt(c, s_ * 0.17, 0.04, 0.13)
        K["cheekPuff" + k] = tow(s_ * 0.02 * gc, 0.004 * gc, -0.04 * gc)
        gs = gpt(c, s_ * 0.16, 0.17, 0.085)
        K["cheekSquint" + k] = tow(0, 0.016 * gs, -0.010 * gs)
        gn = gpt(c, NOSTRIL[k][0], NOSTRIL[k][1], 0.05)
        K["noseSneer" + k] = tow(s_ * 0.004 * gn, 0.018 * gn, -0.006 * gn)
        # kaşlar
        (ai, bi), (ao, bo) = BROW[k]
        t = np.clip(((c.a - ai) * (ao - ai) + (c.b - bi) * (bo - bi)) / ((ao - ai) ** 2 + (bo - bi) ** 2), 0, 1)
        dd = np.hypot(c.a - (ai + t * (ao - ai)), c.b - (bi + t * (bo - bi)))
        gb = np.exp(-(dd / 0.075) ** 2) * c.D * c.G
        K["browDown" + k] = tow(0, -0.036 * gb * (1 - 0.3 * t), -0.004 * gb)
        K["browOuterUp" + k] = tow(0, 0.048 * gb * t ** 1.2, 0.003 * gb * t)
        K["_browInner" + k] = tow(0, 0.05 * gb * (1 - t) ** 1.2, 0.003 * gb * (1 - t))
    K["mouthSmile"] = K["mouthSmileL"] + K["mouthSmileR"]
    K["cheekPuff"] = K["cheekPuffL"] + K["cheekPuffR"]
    K["browInnerUp"] = K.pop("_browInnerL") + K.pop("_browInnerR")
    K.pop("cheekPuffL"); K.pop("cheekPuffR")
    # dudak oynamaları
    rim_u = lw * (1 - sstep(0.0, 0.05, c.bs)) * up
    rim_l = lw * (1 - sstep(0.0, 0.05, -c.bs)) * lo
    K["mouthRollLower"] = tow(0, 0.012 * rim_l, 0.014 * rim_l)
    K["mouthRollUpper"] = tow(0, -0.012 * rim_u, 0.014 * rim_u)
    K["mouthShrugLower"] = tow(0, 0.022 * lw * lo, -0.010 * lw * lo)
    K["mouthShrugUpper"] = tow(0, 0.022 * lw * up, -0.006 * lw * up)
    K["mouthLeft"] = tow(0.04 * lw, 0, 0); K["mouthRight"] = tow(-0.04 * lw, 0, 0)
    if which == "bag":
        att = np.exp(-np.maximum(c.y - y_slit(c.a), 0) / 0.05)
        for k in K:
            if k not in ("jawOpen", "mouthClose"):
                m_ = att[:, None] * np.array([1.0, 1.0, 1.0])
                m_[:, 1] = 1.0                      # y (derinlik) tam izlesin: cilt geri giderse torba dışarı çıkmasın
                K[k] = K[k] * m_
    return K


VISEMES = {
    "viseme_sil": {},
    "viseme_PP": {"mouthPressL": 0.9, "mouthPressR": 0.9, "mouthRollLower": 0.4, "mouthRollUpper": 0.4},
    "viseme_FF": {"jawOpen": 0.12, "mouthRollLower": 0.9, "mouthShrugUpper": 0.7, "mouthStretchL": 0.2, "mouthStretchR": 0.2},
    "viseme_TH": {"jawOpen": 0.22, "mouthStretchL": 0.12, "mouthStretchR": 0.12, "mouthShrugUpper": 0.3},
    "viseme_DD": {"jawOpen": 0.26, "mouthStretchL": 0.2, "mouthStretchR": 0.2, "mouthShrugUpper": 0.3},
    "viseme_kk": {"jawOpen": 0.30, "mouthStretchL": 0.25, "mouthStretchR": 0.25, "mouthDimpleL": 0.3, "mouthDimpleR": 0.3},
    "viseme_CH": {"jawOpen": 0.20, "mouthFunnel": 0.55, "mouthPucker": 0.25},
    "viseme_SS": {"jawOpen": 0.12, "mouthStretchL": 0.45, "mouthStretchR": 0.45, "mouthSmileL": 0.25, "mouthSmileR": 0.25, "mouthShrugUpper": 0.3},
    "viseme_nn": {"jawOpen": 0.20, "mouthStretchL": 0.18, "mouthStretchR": 0.18, "mouthShrugUpper": 0.25},
    "viseme_RR": {"jawOpen": 0.22, "mouthFunnel": 0.40, "mouthPucker": 0.35},
    "viseme_aa": {"jawOpen": 0.95, "mouthStretchL": 0.2, "mouthStretchR": 0.2, "mouthSmileL": 0.1, "mouthSmileR": 0.1},
    "viseme_E": {"jawOpen": 0.38, "mouthStretchL": 0.65, "mouthStretchR": 0.65, "mouthSmileL": 0.3, "mouthSmileR": 0.3},
    "viseme_I": {"jawOpen": 0.28, "mouthStretchL": 0.45, "mouthStretchR": 0.45, "mouthSmileL": 0.6, "mouthSmileR": 0.6},
    "viseme_O": {"jawOpen": 0.62, "mouthFunnel": 0.85, "mouthPucker": 0.40},
    "viseme_U": {"jawOpen": 0.22, "mouthPucker": 1.0, "mouthFunnel": 0.35},
}

# ------------------------------------------------------------------ 4) göz kapağı anahtarları
cb = make_ctx(P0, sside, G, DEPTH)
KB = base_keys(cb, "bust")
SPH = {}   # küre bilgisi


def ysph(k, x, z):
    cx, yc, cz = EYE_C[k]
    return yc - np.sqrt(np.maximum(EYE_R ** 2 - (x - cx) ** 2 - (z - cz) ** 2, 1e-6))


for k, E in EYE.items():
    c = E["c"]; eu, ev = E["eu"], E["ev"]
    s = (P0[:, [0, 2]] - c) @ eu; t = (P0[:, [0, 2]] - c) @ ev
    tu = np.interp(s, E["su"], E["tu"]); tl = np.interp(s, E["sl"], E["tl"])
    op = tu - tl
    tm = tl + 0.30 * op
    mid = (tu + tl) / 2
    isup = t >= mid
    over = np.maximum(np.abs(s) - E["hl"], 0)
    lat = 1 - sstep(0, 0.04, over)
    elig = (np.abs(s) < E["hl"] + 0.05) & (np.abs(t) < 0.16) & (DEPTH > 0.5)
    wU = (1 - sstep(0, 0.07, np.maximum(t - tu, 0))) * lat * elig * G
    wL = (1 - sstep(0, 0.045, np.maximum(tl - t, 0))) * lat * elig * G
    # kapak kenarı y'leri (dış halka)
    ro = P0[RING_O[k]]; so = (ro[:, [0, 2]] - c) @ eu; to_ = (ro[:, [0, 2]] - c) @ ev
    midr = (np.interp(so, E["su"], E["tu"]) + np.interp(so, E["sl"], E["tl"])) / 2
    up_m = to_ >= midr
    oU = np.argsort(so[up_m]); yU = (so[up_m][oU], ro[up_m, 1][oU])
    oL = np.argsort(so[~up_m]); yL = (so[~up_m][oL], ro[~up_m, 1][oL])
    sg = np.linspace(-E["hl"], E["hl"], 80)
    tmg = np.interp(sg, E["sl"], E["tl"]) + 0.30 * (np.interp(sg, E["su"], E["tu"]) - np.interp(sg, E["sl"], E["tl"]))
    xg = c[0] + sg * eu[0] + tmg * ev[0]; zg = c[1] + sg * eu[1] + tmg * ev[1]
    yclosed = ysph(k, xg, zg) - 0.010
    dyU = np.interp(s, sg, yclosed) - np.interp(s, *yU)
    dyL = np.interp(s, sg, yclosed) - np.interp(s, *yL)
    dtU = -(tu - tm); dtL = (tm - tl)
    d_t = np.where(isup, dtU * wU, dtL * wL)
    d_y = np.where(isup, dyU * wU, dyL * wL)
    blink = np.zeros((nv, 3)); blink[:, 0] = d_t * ev[0]; blink[:, 2] = d_t * ev[1]; blink[:, 1] = d_y
    nm = {"L": "Left", "R": "Right"}[k]
    KB["eyeBlink" + nm] = blink
    sq = np.zeros((nv, 3)); dtq = np.where(isup, -0.08 * op * wU, 0.30 * op * wL)
    sq[:, 0] = dtq * ev[0]; sq[:, 2] = dtq * ev[1]; sq[:, 1] = np.where(isup, 0, -0.004 * wL)
    KB["eyeSquint" + nm] = sq
    wd = np.zeros((nv, 3)); dtw = np.where(isup, 0.16 * op * wU, -0.05 * op * wL)
    wd[:, 0] = dtw * ev[0]; wd[:, 2] = dtw * ev[1]
    KB["eyeWide" + nm] = wd

su_, sl_ = np.array(SLIT_UP), np.array(SLIT_LO)
gap = {k: float(np.abs(KB[k][su_] - KB[k][sl_]).max()) for k in KB if k not in ('jawOpen',) and not k.startswith('eye')}
print("SEAM", {k: round(v, 4) for k, v in gap.items() if v > 1e-4})

hm_ = (hair0[:nv] if len(hair0) >= nv else np.zeros(nv)) > 0.5
hm_ = hair > 0.5
hmx = {k: float(np.linalg.norm(KB[k][hm_ & ~zone], axis=1).max()) for k in KB if not k.startswith('_')}
print("HAIRMAX", {k: round(v, 4) for k, v in hmx.items() if v > 0.004})
_i = np.where(hm_ & ~zone)[0]; _o = _i[np.argsort(-np.linalg.norm(KB["jawOpen"][_i], axis=1))[:6]]
print("TOPHAIR", [(round(a_all[i], 3), round(b_all[i], 3), round(dfront[i], 3), round(G[i], 2), round(float(np.linalg.norm(KB["jawOpen"][i])), 3)) for i in _o])
print("KEYMAX", {k: round(float(np.linalg.norm(KB[k], axis=1).max()), 3) for k in KB})

# ------------------------------------------------------------------ 5) ağız içi, dişler, dil
def mesh_from(name, V, F, color, rough=0.6):
    m = bpy.data.meshes.new(name); m.from_pydata(V.tolist(), [], F); m.update()
    o = bpy.data.objects.new(name, m); bpy.context.scene.collection.objects.link(o)
    for p in m.polygons:
        p.use_smooth = True
    mat = bpy.data.materials.new(name + "Mat"); mat.use_nodes = True
    pb = mat.node_tree.nodes["Principled BSDF"]
    pb.inputs["Base Color"].default_value = (*color, 1); pb.inputs["Roughness"].default_value = rough
    mat.diffuse_color = (*color, 1)
    m.materials.append(mat)
    return o


def at3(a, b, dy):
    """yerel (a,b,y) -> dünya"""
    return M3[None] + np.asarray(a)[:, None] * U3 + np.asarray(b)[:, None] * V3 + np.array([0, 1, 0])[None] * (np.asarray(dy)[:, None] - yM)


def arch_y(a): return y_slit(a) + 0.06 * (a / HW) ** 2


# torba (dudak yarığından geriye)
NA = 17
tt = -np.cos(np.linspace(0, np.pi, NA))                 # -1..1
depth = [0.0, 0.012, 0.035, 0.075, 0.125, 0.17]
Hu = [0.0, 0.050, 0.085, 0.095, 0.080, 0.0]
Hl = [0.0, 0.055, 0.100, 0.115, 0.095, 0.0]
Wk = [1.0, 0.92, 0.85, 0.78, 0.6, 0.25]
rings = []
for k in range(len(depth)):
    row = []
    for ti in tt:
        a = ti * HW * Wk[k]; pr = math.sqrt(max(0, 1 - ti * ti))
        row.append((a, float(b_slit(ti * HW)) + Hu[k] * pr, arch_y(ti * HW) + depth[k] + 0.05 * (ti ** 2) * (k > 0)))
    for ti in tt[-2:0:-1]:
        a = ti * HW * Wk[k]; pr = math.sqrt(max(0, 1 - ti * ti))
        row.append((a, float(b_slit(ti * HW)) - Hl[k] * pr, arch_y(ti * HW) + depth[k] + 0.05 * (ti ** 2) * (k > 0)))
    rings.append(row)
Nr = len(rings[0])
bagV = np.array([at3([p[0]], [p[1]], [p[2]])[0] for r in rings for p in r])
bagF = []
for k in range(len(rings) - 1):
    for i in range(Nr):
        j = (i + 1) % Nr
        bagF.append((k * Nr + i, k * Nr + j, (k + 1) * Nr + j, (k + 1) * Nr + i))
bag_side = np.array([(1.0 if i < NA else -1.0) if k > 0 else (1.0 if i < NA else -1.0) for k in range(len(rings)) for i in range(Nr)])
for k in range(len(rings)):                      # köşe noktaları yansız
    for i in (0, NA - 1):
        bag_side[k * Nr + i] = 0.0
yf_bag = np.array([y_front(p[0], p[2]) for p in bagV])
kk_ = np.repeat(np.arange(len(rings)), Nr)
bagV[:, 1] = np.where(kk_ > 0, np.maximum(bagV[:, 1], yf_bag + 0.030), bagV[:, 1])
bag = mesh_from("MouthInside", bagV, bagF, (0.20, 0.045, 0.05), 0.85)
# normaller içe baksın
cen = np.array([bagV.mean(0)])
bm2 = bmesh.new(); bm2.from_mesh(bag.data); bm2.faces.ensure_lookup_table()
nin = sum(1 for f in bm2.faces if f.normal.dot(Vector(cen[0]) - f.calc_center_median()) > 0)
if nin < len(bm2.faces) / 2:
    bmesh.ops.reverse_faces(bm2, faces=bm2.faces[:])
bm2.to_mesh(bag.data); bm2.free()
bag.data.materials[0].use_backface_culling = False


def tube(name, a_rng, bc_fn, yc_fn, hb_fn, hy, color, n_a=36, n_r=12, rough=0.35):
    A = np.linspace(a_rng[0], a_rng[1], n_a); V = []; F = []
    for i, a in enumerate(A):
        for j in range(n_r):
            th = 2 * math.pi * j / n_r
            V.append((a, bc_fn(a) + hb_fn(a) * math.cos(th), yc_fn(a) + hy * math.sin(th)))
    V = np.array(V)
    for i in range(n_a - 1):
        for j in range(n_r):
            jj = (j + 1) % n_r
            F.append((i * n_r + j, i * n_r + jj, (i + 1) * n_r + jj, (i + 1) * n_r + j))
    # uç kapakları
    c0 = len(V); c1 = c0 + 1
    V = np.vstack([V, V[:n_r].mean(0), V[-n_r:].mean(0)])
    for j in range(n_r):
        jj = (j + 1) % n_r
        F.append((c0, jj, j)); F.append((c1, (n_a - 1) * n_r + j, (n_a - 1) * n_r + jj))
    W = at3(V[:, 0], V[:, 1], V[:, 2])
    return W, F


AT = 0.74 * HW
wU_, fU = tube("tu", (-AT, AT), lambda a: float(b_slit(a)) + 0.0, lambda a: float(arch_y(a)) + 0.042,
               lambda a: 0.021 * (1 - 0.45 * (a / AT) ** 2), 0.012, None)
wL_, fL = tube("tl", (-AT * 0.95, AT * 0.95), lambda a: float(b_slit(a)) + 0.0, lambda a: float(arch_y(a)) + 0.046,
               lambda a: 0.018 * (1 - 0.40 * (a / AT) ** 2), 0.012, None)
nU = len(wU_)
teethV = np.vstack([wU_, wL_]); teethV[:, 1] = np.maximum(teethV[:, 1], np.array([y_front(p[0], p[2]) for p in teethV]) + 0.018); teethF = [tuple(f) for f in fU] + [tuple(i + nU for i in f) for f in fL]
teeth = mesh_from("Teeth", teethV, teethF, (0.94, 0.91, 0.86), 0.3)
teeth_side = np.concatenate([np.ones(nU), -np.ones(len(wL_))])
# yön kontrolü (dışa)
bm2 = bmesh.new(); bm2.from_mesh(teeth.data); bm2.faces.ensure_lookup_table()
bmesh.ops.recalc_face_normals(bm2, faces=bm2.faces[:]); bm2.to_mesh(teeth.data); bm2.free()

# dil
tb = bmesh.new()
bmesh.ops.create_uvsphere(tb, u_segments=14, v_segments=9, radius=1.0)
tV = np.array([v.co[:] for v in tb.verts]); tF = [tuple(v.index for v in f.verts) for f in tb.faces]; tb.free()
tV = tV * np.array([0.062, 0.075, 0.026])
tW = at3(tV[:, 0], tV[:, 2] - 0.030 + b_slit(0), tV[:, 1] + yM + 0.085)
tW[:, 1] = np.maximum(tW[:, 1], np.array([y_front(p[0], p[2]) for p in tW]) + 0.006)
tongue = mesh_from("Tongue", tW, tF, (0.72, 0.27, 0.30), 0.5)

# iç nesneler için anahtarlar
def add_keys(o, P, side, which, allow):
    c = make_ctx(P, side)
    K = base_keys(c, which)
    sk0 = o.shape_key_add(name="Basis", from_mix=False)
    return c, K


def write_keys(o, P, K, names=None, vis=True):
    names = names or [k for k in K if not k.startswith("_") and np.abs(K[k]).max() > 1e-5]
    o.shape_key_add(name="Basis", from_mix=False)
    made = []
    for k in names:
        sk = o.shape_key_add(name=k, from_mix=False)
        sk.data.foreach_set("co", (P + K[k]).ravel()); made.append(k)
    if vis:
        for vn, co in VISEMES.items():
            D = np.zeros_like(P)
            for kk, w in co.items():
                if kk in K:
                    D = D + w * K[kk]
            sk = o.shape_key_add(name=vn, from_mix=False)
            sk.data.foreach_set("co", (P + D).ravel()); made.append(vn)
    return made


# ------------------------------------------------------------------ 6) göz küreleri
yy, xx = np.mgrid[0:512, 0:512]
u = (xx + 0.5) / 512 * 2 - 1; v = (yy + 0.5) / 512 * 2 - 1       # v yukarı (Blender alt-sol)
rr = np.hypot(u, v) * EYE_R                                        # dünya birimi
ang = np.arctan2(v, u)
tex = np.zeros((512, 512, 4)); tex[..., 3] = 1
sclera = np.array([0.96, 0.94, 0.92])
lim = np.clip(np.hypot(u, v), 0, 1)[..., None]
tex[..., :3] = sclera * (1 - 0.25 * sstep(0.55, 0.95, lim[..., 0]))[..., None] + np.array([0.9, 0.7, 0.68]) * (0.25 * sstep(0.55, 0.95, lim[..., 0]))[..., None]
rn = rr / IRIS_R
streak = 0.5 + 0.5 * np.sin(ang * 23) * np.sin(ang * 7 + 1)
c_in = np.array([0xA8, 0x6F, 0x3D]) / 255; c_out = np.array([0x6B, 0x3E, 0x1F]) / 255
irisc = c_in[None, None] * (1 - sstep(0.25, 0.95, rn))[..., None] + c_out[None, None] * sstep(0.25, 0.95, rn)[..., None]
irisc = irisc * (0.9 + 0.2 * streak[..., None])
limb = sstep(0.80, 1.0, rn)[..., None]
irisc = irisc * (1 - 0.8 * limb) + np.array([0.07, 0.04, 0.03]) * 0.8 * limb
m_iris = (1 - sstep(0.96, 1.02, rn))[..., None]
tex[..., :3] = tex[..., :3] * (1 - m_iris) + irisc * m_iris
pup = (1 - sstep(0.92, 1.05, rr / PUPIL_R))[..., None]
tex[..., :3] = tex[..., :3] * (1 - pup) + np.array([0.01, 0.01, 0.012]) * pup
for (cu, cv, rad) in [(-0.014, 0.018, 0.0085), (0.012, -0.013, 0.0035)]:
    h = (1 - sstep(0.7, 1.0, np.hypot(u * EYE_R - cu, v * EYE_R - cv) / rad))[..., None]
    tex[..., :3] = tex[..., :3] * (1 - h) + np.array([1, 1, 1.0]) * h
img = bpy.data.images.new("eye_tex", 512, 512, alpha=False)
img.pixels.foreach_set(tex.astype(np.float32).ravel())
img.filepath_raw = EYE_TEX; img.file_format = "PNG"; img.save(); img.pack()

eb = bmesh.new(); uvl = eb.loops.layers.uv.new("UVMap")
for k in "RL":
    cx, yc, cz = EYE_C[k]
    before = set(eb.verts)
    bmesh.ops.create_uvsphere(eb, u_segments=32, v_segments=20, radius=EYE_R)
    new = [v for v in eb.verts if v not in before]
    E_ = EYE[k]
    for v_ in new:
        v_.co += Vector((cx, yc, cz))
        dx_, dz_ = v_.co.x - E_["c"][0], v_.co.z - E_["c"][1]
        if math.hypot(dx_, dz_) > poly_r(E_, math.atan2(dz_, dx_)) * 0.98:      # açıklığın dışında küre cilde batmasın
            v_.co.y = max(v_.co.y, y_front(v_.co.x, v_.co.z) + 0.006)
    for f in eb.faces:
        if all(v_ in new for v_ in f.verts):
            for l in f.loops:
                p = l.vert.co
                l[uvl].uv = ((p.x - cx) / (2 * EYE_R) + 0.5, (p.z - cz) / (2 * EYE_R) + 0.5)
em = bpy.data.meshes.new("Eyes"); eb.to_mesh(em); eb.free()
eyes = bpy.data.objects.new("Eyes", em); bpy.context.scene.collection.objects.link(eyes)
for p in em.polygons:
    p.use_smooth = True
emat = bpy.data.materials.new("EyeMat"); emat.use_nodes = True
nt = emat.node_tree; pb = nt.nodes["Principled BSDF"]
tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = img
nt.links.new(tn.outputs["Color"], pb.inputs["Base Color"]); pb.inputs["Roughness"].default_value = 0.12
emat.diffuse_color = (0.9, 0.85, 0.8, 1)
em.materials.append(emat)

# ------------------------------------------------------------------ 7) şekil anahtarları
bust_names = write_keys(ob, P0, KB)
# bust malzemesi (köşe rengi)
bmat = bpy.data.materials.new("BustMat"); bmat.use_nodes = True
nt = bmat.node_tree; pb = nt.nodes["Principled BSDF"]
ca = nt.nodes.new("ShaderNodeVertexColor"); ca.layer_name = "Color"
nt.links.new(ca.outputs["Color"], pb.inputs["Base Color"]); pb.inputs["Roughness"].default_value = 0.55
me.materials.clear(); me.materials.append(bmat)
me.color_attributes.active_color = me.color_attributes["Color"]

cbag = make_ctx(bagV, bag_side)
write_keys(bag, bagV, base_keys(cbag, "bag"))
cte = make_ctx(teethV, teeth_side)
KT = base_keys(cte, "bag")
KT0 = {k: np.zeros_like(teethV) for k in KT}
KTU = {k: (np.where((teeth_side > 0)[:, None], 0.0, KT[k]) if k in ('jawOpen', 'mouthClose') else KT[k]) for k in KT}      # üst dişler sabit
write_keys(teeth, teethV, KTU)
ctn = make_ctx(tW, -np.ones(len(tW)))
write_keys(tongue, tW, base_keys(ctn, "bag"))

# ------------------------------------------------------------------ 8) kaydet
for o in (ob, eyes, bag, teeth, tongue):
    o.select_set(False)
json.dump({
    "units": "blender (x sağ, y -> arkaya, z yukarı; yüz -Y'ye bakar)",
    "LeftEye": {"center_blender": EYE_C["L"], "center_gltf": [EYE_C["L"][0], EYE_C["L"][2], -EYE_C["L"][1]]},
    "RightEye": {"center_blender": EYE_C["R"], "center_gltf": [EYE_C["R"][0], EYE_C["R"][2], -EYE_C["R"][1]]},
    "eye_radius": EYE_R,
    "jaw_pivot_blender": PIV.tolist(), "jaw_pivot_gltf": [float(PIV[0]), float(PIV[2]), -float(PIV[1])],
    "jaw_axis": U3.tolist(), "jaw_theta_rad": JAW_THETA,
    "mouth_center_blender": M3.tolist(), "mouth_halfwidth": HW,
    "objects": ["Bust", "Eyes", "MouthInside", "Teeth", "Tongue"],
    "bust_shape_keys": bust_names,
}, open(OUT_JSON, "w"), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
bpy.ops.object.select_all(action="DESELECT")
bpy.ops.export_scene.gltf(filepath=OUT_GLB, export_format="GLB", export_morph=True, export_vertex_color="ACTIVE",
                          export_apply=False, export_yup=True)
tris = sum(len(p.vertices) - 2 for o in (ob, eyes, bag, teeth, tongue) for p in o.data.polygons)
print("TRIS", tris, "keys", len(bust_names))
