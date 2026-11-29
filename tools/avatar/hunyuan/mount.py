"""Hunyuan büstünü (kafa, saç, omuz, göğüs) MakeHuman gövdesi/kolları/iskeletine monte eder -> TalkingHead uyumlu ham GLB.

Kullanım (proje kökünden; build_hy.sh bunu çağırır):
  blender -b -P tools/avatar/hunyuan/mount.py -- --bust tools/avatar/hunyuan/bust_colored.glb --out tools/avatar/out/raw_hy.glb
      [--face-json tools/avatar/hunyuan/face_rig.json] [--blend x.blend] [--scale 0.23 --tx 0 --ty -0.017 --tz 1.163 --rotz 0]

Girdi büst tek mesh ('HyShape'/'Bust', köşe rengi COLOR_0) olabilir ya da face_rig çıktısı (bust_face.glb): 'Bust' + 'Eyes',
'Teeth', 'Tongue', 'MouthInside' (şekil anahtarları korunur). Adımlar:
 1. build_avatar.py fonksiyonlarıyla MH gövdesi (cartoon_extras: Top...) kurulur; kafa meshleri (göz, kaş, kirpik, diş, dil, saç)
    ve kolye atılır. Body'den yalnızca kollar (üst kolun ~%40'ından aşağısı) kalır.
 2. Büst tek biçimli ölçek + öteleme ile omuz genişliği/omuz yüksekliğine oturtulur; kol kütükleri MH üst kol eksenine dik bir
    düzlemde kesilir, kesit halkası MH kol yarıçapına (x1.04) daralıp büst yarıçapına açılır (dikişsiz, MH kolu halkanın içinden geçer).
 3. Büstün alt kenarı Top yüzeyine oturur, rengi Top siyahına solar; Top'un üst kısmı atılır.
 4. Boyun/kafa kemikleri büste göre yeniden konumlanır, LeftEye/RightEye eklenir.
 5. Ağırlıklar: kafatası -> Head, boyun -> Neck/Head harmanı, gövde/omuz -> MH gövdesinden aktarım (en yakın yüz, yaklaşık barisentrik).
 6. Adlar Mixamo (önek yok), ham GLB yazılır (fix_skeleton.py + gltf-transform build_hy.sh'de).
"""
import argparse
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
AVD = os.path.dirname(HERE)                       # tools/avatar
ROOT = os.path.dirname(os.path.dirname(AVD))
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--bust', default=os.path.join(HERE, 'bust_colored.glb'))
ap.add_argument('--face-json')
ap.add_argument('--config', default=os.path.join(AVD, 'cigdem.json'))
ap.add_argument('--out')
ap.add_argument('--blend')
ap.add_argument('--scale', type=float, default=0.23)
ap.add_argument('--tx', type=float, default=0.0)
ap.add_argument('--ty', type=float, default=-0.017)
ap.add_argument('--tz', type=float, default=1.163)
ap.add_argument('--rotz', type=float, default=0.0, help='derece, dikey eksen etrafında')
ap.add_argument('--cut', type=float, default=0.30, help='üst kolda kesit düzlemi (omuz->dirsek oranı)')
ap.add_argument('--taper', type=float, default=0.05, help='kesit üstünde daralma/açılma uzunluğu (m)')
ap.add_argument('--hold', action='store_true', help='girişte dur (hata ayıklama)')
args = ap.parse_args(argv)

# ---------- build_avatar.py'yi main() çağırmadan yükle ----------
_P = os.path.join(AVD, 'build_avatar.py')
_src = open(_P).read().rstrip()
assert _src.endswith('main()')
sys.argv = ['blender', '--', '--config', args.config]
G = {'__file__': _P, '__name__': 'build_avatar_mod'}
exec(compile(_src[:-6], _P, 'exec'), G)
bpy = G['bpy']
from mathutils import Vector, Matrix  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402
import bmesh  # noqa: E402


def smoothstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


# ---------- yardımcılar ----------
def vcos(o):
    n = len(o.data.vertices)
    a = np.empty(n * 3, np.float32)
    o.data.vertices.foreach_get('co', a)
    return a.reshape(-1, 3).astype(np.float64)


def set_vcos(o, co, delta_only_basis=False):
    """Köşeleri günceller; tüm şekil anahtarlarına aynı farkı ekler (anahtarlar mutlak konum tutar)."""
    me = o.data
    old = vcos(o)
    d = co - old
    me.vertices.foreach_set('co', co.astype(np.float32).ravel())
    if me.shape_keys:
        for kb in me.shape_keys.key_blocks:
            if kb == me.shape_keys.reference_key:
                kb.data.foreach_set('co', co.astype(np.float32).ravel())
                continue
            k = np.empty(len(me.vertices) * 3, np.float32)
            kb.data.foreach_get('co', k)
            kb.data.foreach_set('co', (k.reshape(-1, 3) + d).astype(np.float32).ravel())
    me.update()


def transform_obj(o, M):
    """Nesne dönüşümünü (dünya) köşelere + tüm şekil anahtarlarına gömer."""
    me = o.data
    Mw = np.array((M @ o.matrix_world).to_3x3())
    tw = np.array((M @ o.matrix_world).to_translation())
    for kb in (me.shape_keys.key_blocks if me.shape_keys else []):
        k = np.empty(len(me.vertices) * 3, np.float32)
        kb.data.foreach_get('co', k)
        kb.data.foreach_set('co', (k.reshape(-1, 3) @ Mw.T + tw).astype(np.float32).ravel())
    co = vcos(o)
    me.vertices.foreach_set('co', (co @ Mw.T + tw).astype(np.float32).ravel())
    o.parent = None
    o.matrix_world = Matrix.Identity(4)
    me.update()


def delete_faces(o, pred):
    """pred(face_centers (n,3), verts_co) -> bool dizisi (silinecek yüz). Şekil anahtarları bmesh ile korunur."""
    me = o.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    cen = np.array([f.calc_center_median()[:] for f in bm.faces]).reshape(-1, 3)
    dead = pred(cen)
    kill = [f for f, d in zip(bm.faces, dead) if d]
    bmesh.ops.delete(bm, geom=kill, context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(me)
    bm.free()
    me.update()
    return len(kill)


def loop_colors(o, name=None):
    """Köşe başına ortalama renk (n,4) + özniteliğin kendisi."""
    me = o.data
    ca = me.color_attributes.get(name) if name else (me.color_attributes.active_color or me.color_attributes[0])
    n = len(me.vertices)
    if ca.domain == 'POINT':
        a = np.empty(n * 4, np.float32)
        ca.data.foreach_get('color', a)
        return a.reshape(-1, 4), ca
    nl = len(me.loops)
    a = np.empty(nl * 4, np.float32)
    ca.data.foreach_get('color', a)
    a = a.reshape(-1, 4)
    vi = np.empty(nl, np.int32)
    me.loops.foreach_get('vertex_index', vi)
    s = np.zeros((n, 4)); c = np.zeros(n)
    np.add.at(s, vi, a); np.add.at(c, vi, 1)
    return s / np.maximum(c, 1)[:, None], ca


def write_colors(o, ca, vcol):
    """Köşe renklerini (n,4) özniteliğe geri yaz (köşe/loop alanında köşe değerini tüm loop'lara)."""
    me = o.data
    if ca.domain == 'POINT':
        ca.data.foreach_set('color', vcol.astype(np.float32).ravel())
    else:
        vi = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get('vertex_index', vi)
        ca.data.foreach_set('color', vcol[vi].astype(np.float32).ravel())
    me.update()


def edges_of(o):
    e = np.empty(len(o.data.edges) * 2, np.int32)
    o.data.edges.foreach_get('vertices', e)
    return e.reshape(-1, 2)


def boundary_verts(o):
    bm = bmesh.new(); bm.from_mesh(o.data)
    b = np.zeros(len(bm.verts), bool)
    for ed in bm.edges:
        if len(ed.link_faces) == 1:
            b[ed.verts[0].index] = True; b[ed.verts[1].index] = True
    bm.free()
    return b


def hop_dist(o, src, maxd=4):
    e = edges_of(o)
    d = np.where(src, 0, 99)
    for _ in range(maxd):
        np.minimum.at(d, e[:, 0], d[e[:, 1]] + 1)
        np.minimum.at(d, e[:, 1], d[e[:, 0]] + 1)
    return d


def laplacian(o, co, wt, iters=15):
    e = edges_of(o)
    for _ in range(iters):
        acc = np.zeros_like(co); cnt = np.zeros(len(co))
        np.add.at(acc, e[:, 0], co[e[:, 1]]); np.add.at(acc, e[:, 1], co[e[:, 0]])
        np.add.at(cnt, e[:, 0], 1); np.add.at(cnt, e[:, 1], 1)
        avg = acc / np.maximum(cnt, 1)[:, None]
        co = co + wt[:, None] * (avg - co) * 0.5
    return co


def drop_small_components(o, min_faces=300):
    bm = bmesh.new(); bm.from_mesh(o.data)
    seen = set(); kill = []
    for f in bm.faces:
        if f.index in seen:
            continue
        comp = [f]; seen.add(f.index); i = 0
        while i < len(comp):
            for ed in comp[i].edges:
                for g in ed.link_faces:
                    if g.index not in seen:
                        seen.add(g.index); comp.append(g)
            i += 1
        if len(comp) < min_faces:
            kill += comp
    bmesh.ops.delete(bm, geom=kill, context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(o.data); bm.free(); o.data.update()
    return len(kill)


def trim_flaps(o, near_fn, rounds=3):
    """Kesit sınırına yakın (near: köşe bool) ince/kanat gibi yüzleri sil: >=2 sınır kenarı olan, yönü komşularına ters,
    ya da sınır kenarlı ve çok sivri (kompaktlık < 0.25) üçgenler."""
    tot = 0
    for _ in range(rounds):
        near = near_fn(o)
        bm = bmesh.new(); bm.from_mesh(o.data)
        bm.faces.ensure_lookup_table(); bm.normal_update()
        kill = []
        for f in bm.faces:
            if not all(near[v.index] for v in f.verts):
                continue
            nb = sum(1 for e in f.edges if len(e.link_faces) == 1)
            nbrs = [g for e in f.edges for g in e.link_faces if g is not f]
            flip = bool(nbrs) and sum((g.normal for g in nbrs), Vector()).dot(f.normal) < 0
            area = f.calc_area()
            per2 = sum(e.calc_length() ** 2 for e in f.edges)
            comp = 4 * 1.7320508 * area / max(per2, 1e-12)
            if nb >= 2 or flip or (nb >= 1 and comp < 0.25):
                kill.append(f)
        if not kill:
            bm.free(); break
        bmesh.ops.delete(bm, geom=kill, context='FACES')
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
        bm.to_mesh(o.data); bm.free(); o.data.update()
        tot += len(kill)
    return tot


# ---------- 1) MakeHuman gövdesi ----------
def build_body():
    build, tune, bake_only, extras = G['build'], G['tune_materials'], G['bake_only'], G['cartoon_extras']
    bm_ = build()
    tune(bm_)
    bake_only(bm_)
    G['procedural_hair'](bm_)     # cartoon_extras (saç degrade/edit) bunu bekler; sonra atılacak
    extras(bm_)
    return bm_


basemesh = build_body()
rig = basemesh.parent
KEEP = {basemesh.name, 'Top'}
for o in [o for o in bpy.data.objects if o.type == 'MESH' and o.name not in KEEP]:
    bpy.data.objects.remove(o)
body = basemesh
top = bpy.data.objects['Top']
BONES = [b.name for b in rig.data.bones if b.use_deform]
BIDX = {n: i for i, n in enumerate(BONES)}


def weight_matrix(o):
    n = len(o.data.vertices)
    W = np.zeros((n, len(BONES)))
    names = {vg.index: vg.name for vg in o.vertex_groups}
    for v in o.data.vertices:
        for g in v.groups:
            nm = names.get(g.group)
            if nm in BIDX:
                W[v.index, BIDX[nm]] = g.weight
    return W


# Ağırlık kaynağı: kafa/boyun/omuz dahil tam Body (kesimden önce) + Top (gövde)
SRC_CO, SRC_TRI, SRC_W = [], [], []
_off = 0
for _o in (body, top):
    bmx = bmesh.new()
    bmx.from_mesh(_o.data)
    bmesh.ops.triangulate(bmx, faces=bmx.faces)
    bmx.verts.ensure_lookup_table()
    co_ = np.array([v.co[:] for v in bmx.verts])
    SRC_CO.append(co_)
    SRC_TRI.append(np.array([[v.index + _off for v in f.verts] for f in bmx.faces]))
    SRC_W.append(weight_matrix(_o)[[v.index for v in bmx.verts]])
    _off += len(co_)
    bmx.free()
SRC_CO = np.vstack(SRC_CO); SRC_TRI = np.vstack(SRC_TRI); SRC_W = np.vstack(SRC_W)
SRC_BVH = BVHTree.FromPolygons([tuple(map(float, c)) for c in SRC_CO], [tuple(map(int, t)) for t in SRC_TRI])


def transfer_weights(P):
    """P (n,3) -> (n,nb): en yakın yüzde barisentrik harman."""
    out = np.zeros((len(P), len(BONES)))
    dist = np.zeros(len(P))
    for i, p in enumerate(P):
        loc, nrm, fi, d = SRC_BVH.find_nearest(Vector(p))
        tri = SRC_TRI[fi]
        a, b, c = SRC_CO[tri]
        v0, v1, v2 = b - a, c - a, np.array(loc) - a
        d00, d01, d11 = v0 @ v0, v0 @ v1, v1 @ v1
        d20, d21 = v2 @ v0, v2 @ v1
        den = d00 * d11 - d01 * d01
        if abs(den) < 1e-14:
            w = np.array([1, 0, 0.0])
        else:
            vv = (d11 * d20 - d01 * d21) / den
            ww = (d00 * d21 - d01 * d20) / den
            w = np.array([1 - vv - ww, vv, ww])
        w = np.clip(w, 0, None); w /= max(w.sum(), 1e-9)
        out[i] = w @ SRC_W[tri]
        dist[i] = d
    return out, dist


# ---------- kol geometrisi (dünya, dinlenme) ----------
def bone_pts(nm):
    b = rig.data.bones['mixamorig:' + nm]
    return np.array(rig.matrix_world @ b.head_local), np.array(rig.matrix_world @ b.tail_local)


ARM = {}
for sd, sg in (('Left', 1), ('Right', -1)):
    A, E = bone_pts(sd + 'Arm')
    d = (E - A) / np.linalg.norm(E - A)
    ARM[sd] = dict(sign=sg, A=A, E=E, d=d, P=A + args.cut * (E - A))

# ---------- 2) büstü yükle, oturt ----------
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=os.path.abspath(args.bust))
new = [o for o in bpy.data.objects if o not in before and o.type == 'MESH']
bust = max(new, key=lambda o: len(o.data.vertices))
extra = [o for o in new if o is not bust]
for o in [o for o in bpy.data.objects if o not in before and o.type != 'MESH']:
    if o.type == 'ARMATURE':
        continue
    bpy.data.objects.remove(o)
for o in new:
    o.parent = None
bust.name = 'Bust'
bust.data.name = 'Bust'
T = Matrix.Translation((args.tx, args.ty, args.tz)) @ Matrix.Rotation(math.radians(args.rotz), 4, 'Z') @ Matrix.Scale(args.scale, 4)
for o in new:
    transform_obj(o, T)
print('BUST bbox', vcos(bust).min(0).round(3), vcos(bust).max(0).round(3))

# beden/oturma ölçüleri
bco = vcos(bust)
z_bottom = float(bco[:, 2].min())

# MH kol yarıçapı kesit düzleminde (Body köşeleri)
mhco = vcos(body)
for sd, a in ARM.items():
    rel = mhco - a['P']
    u = rel @ a['d']
    r = np.linalg.norm(rel - np.outer(u, a['d']), axis=1)
    m = (np.abs(u) < 0.01) & (a['sign'] * mhco[:, 0] > 0.1) & (r < 0.09)
    a['r_mh'] = float(np.median(r[m])) if m.sum() else 0.04
    print('ARM', sd, 'P', a['P'].round(3), 'r_mh', round(a['r_mh'], 4), 'n', int(m.sum()))

# mavimsi/mor köşe renkleri (çizimin arka planından sızıntı) -> en yakın mavimsi olmayan renk
vcol, ca = loop_colors(bust)
from mathutils.kdtree import KDTree  # noqa: E402
import colorsys  # noqa: E402


def bluish_mask(c):
    mx, mn = c[:, :3].max(1), c[:, :3].min(1)
    # sRGB'ye yakın ton için gama
    g = np.clip(c[:, :3], 0, 1) ** (1 / 2.2)
    hue = np.array([colorsys.rgb_to_hsv(*x)[0] * 360 for x in g])
    chroma = mx - mn
    m = (chroma > 0.035) & ((c[:, 2] > c[:, 0] * 0.8) | ((hue > 200) & (hue < 340)))
    loc = np.array([(T.inverted() @ Vector(p))[:] for p in vcos(bust)])     # yüz kutusu (göz akı vb.) dokunulmaz
    face = (loc[:, 1] < -0.45) & (loc[:, 0] > -0.4) & (loc[:, 0] < 0.35) & (loc[:, 2] > 0.2) & (loc[:, 2] < 0.6)
    return m & ~face


bl = bluish_mask(vcol)
if bl.any():
    bco0 = vcos(bust)
    kd = KDTree(int((~bl).sum()))
    good = np.where(~bl)[0]
    for k, i in enumerate(good):
        kd.insert(Vector(bco0[i]), k)
    kd.balance()
    for i in np.where(bl)[0]:
        k = kd.find(Vector(bco0[i]))[1]
        vcol[i, :3] = vcol[good[k], :3]
    write_colors(bust, ca, vcol)
print('BLUISH recolored', int(bl.sum()))
# ten rengi: kesit çevresindeki büst köşeleri (taper'dan önce)
vcol, ca = loop_colors(bust)
band = np.zeros(len(bco), bool)
for sd, a in ARM.items():
    rel = bco - a['P']
    u = rel @ a['d']
    r = np.linalg.norm(rel - np.outer(u, a['d']), axis=1)
    band |= (np.abs(u) < 0.03) & (a['sign'] * bco[:, 0] > 0.1) & (r < 0.07)
SKIN = np.median(vcol[band][:, :3], axis=0) if band.sum() else np.array([0.5, 0.3, 0.25])
print('SKIN band n', int(band.sum()), 'linear', SKIN.round(3))

# ---------- kol kütüklerini kes + daralt ----------
def cut_arms():
    def pred(cen):
        dead = np.zeros(len(cen), bool)
        for a in ARM.values():
            dead |= ((cen - a['P']) @ a['d'] > 0) & (a['sign'] * cen[:, 0] > 0.12)
        return dead
    return delete_faces(bust, pred)


print('CUT faces', cut_arms())
def _near(o):
    c = vcos(o)
    m = np.zeros(len(c), bool)
    for a in ARM.values():
        rel = c - a['P']
        s_ = rel @ a['d']
        r_ = np.linalg.norm(rel - np.outer(s_, a['d']), axis=1)
        m |= (a['sign'] * c[:, 0] > 0.08) & (np.abs(s_) < 0.06) & (r_ < 0.11)
    return m


print('FLAPS removed', trim_flaps(bust, _near))
print('SMALL comps dropped', drop_small_components(bust))
co = vcos(bust)
bnd = boundary_verts(bust)
src = np.zeros(len(co), bool)
for sd, a in ARM.items():
    rel = co - a['P']
    src |= bnd & (a['sign'] * co[:, 0] > 0.1) & (np.abs(rel @ a['d']) < 0.02)
hd = hop_dist(bust, src, 4)
wt = np.select([hd == 0, hd == 1, hd == 2, hd == 3], [1.0, 0.8, 0.6, 0.35], 0.0)
co = laplacian(bust, co, wt, 20)
set_vcos(bust, co)
co = vcos(bust)
bnd = boundary_verts(bust)
for sd, a in ARM.items():
    rel = co - a['P']
    s_ = rel @ a['d']
    u = -s_
    radial = rel - np.outer(s_, a['d'])
    r = np.linalg.norm(radial, axis=1)
    side = a['sign'] * co[:, 0] > 0.08
    rim = bnd & side & (np.abs(u) < 0.02) & (r < 0.075) & (r > 0.4 * a['r_mh'])
    sel = side & (u > -0.002) & (u < args.taper) & (r < 0.075) & (r > 0.4 * a['r_mh'])
    rimR = 1.04 * a['r_mh']
    f = smoothstep(u / args.taper)
    f[rim] = 0.0
    tgt = rimR * (1 - f) + r * f
    ratio = tgt / np.maximum(r, 1e-6)
    axial = np.outer(s_, a['d'])
    axial[rim] = 0.0                       # halka düzleme oturur
    newrel = axial + radial * ratio[:, None]
    co[sel] = a['P'] + newrel[sel]
    print('TAPER', sd, 'rim', int(rim.sum()), 'sel', int(sel.sum()), 'rimR', round(float(rimR), 4))
set_vcos(bust, co)

# ---------- 3) alt kenarı Top'a oturt, Top'un üstünü at ----------
co = vcos(bust)
vcol, ca = loop_colors(bust)
TOP_BLACK = np.array(G['hex2lin'](G['cfg']['top']['color']))
Z_RIM = float(co[:, 2].min())
RAMP = 0.045
w_b = smoothstep(1 - (co[:, 2] - Z_RIM) / RAMP)      # 1 kenarda, 0 rampanın üstünde
top_tree = BVHTree.FromObject(top, bpy.context.evaluated_depsgraph_get())
newco = co.copy()
for i in np.where(w_b > 0.001)[0]:
    loc, nrm, fi, d = top_tree.find_nearest(Vector(co[i]))
    if loc is None or d > 0.12:
        continue
    tgt = np.array(loc) + np.array(nrm) * 0.0015
    newco[i] = co[i] * (1 - w_b[i]) + tgt * w_b[i]
set_vcos(bust, newco)
cw = (w_b ** 0.8)[:, None]
vcol[:, :3] = vcol[:, :3] * (1 - cw) + TOP_BLACK[None, :] * cw
write_colors(bust, ca, vcol)
n_top = delete_faces(top, lambda cen: cen[:, 2] > Z_RIM + 0.03)
print('TOP üst faces silindi', n_top, 'Z_RIM', round(Z_RIM, 3))
print('SMALL comps dropped 2', drop_small_components(bust))

# ---------- Body: yalnızca kollar (kesit düzleminden aşağısı, +0.02 bindirme) ----------
BAND = 0.09   # kesit düzleminden omuz başı/koltuk altına doğru MH derisi (m) büstün altında kalır


def prune_body():
    def pred(cen):
        keep = np.zeros(len(cen), bool)
        for a in ARM.values():
            keep |= ((cen - a['P']) @ a['d'] > -BAND) & (a['sign'] * cen[:, 0] > 0.07)
        return ~keep
    n = delete_faces(body, pred)
    # Büst yüzeyinin dışına taşan MH köşelerini 4 mm içeri çek (bant boyunca, düzlemden uzaklaştıkça tam etki)
    bt = BVHTree.FromObject(bust, bpy.context.evaluated_depsgraph_get())
    co = vcos(body)
    out = co.copy()
    pushed = 0
    for a in ARM.values():
        dd = (co - a['P']) @ a['d']
        w = smoothstep((-dd - 0.01) / 0.03)            # düzlemin hemen altında 0 (kol), üstünde 1
        for i in np.where((w > 0) & (a['sign'] * co[:, 0] > 0.07))[0]:
            loc, nrm, fi, d = bt.find_nearest(Vector(co[i]))
            if loc is None:
                continue
            if (Vector(co[i]) - loc).dot(nrm) > -0.004:   # dışarıda ya da 4 mm'den sığ
                tgt = np.array(loc) - np.array(nrm) * 0.004
                out[i] = co[i] * (1 - w[i]) + tgt * w[i]
                pushed += 1
    set_vcos(body, out)
    print('BODY içeri çekilen köşe', pushed)
    return n


print('BODY silinen yüz', prune_body())
if 'Necklace' in bpy.data.objects:
    bpy.data.objects.remove(bpy.data.objects['Necklace'])

# Body ten rengi: büst ten rengiyle düz renk (doku/Col yok)
me = body.data
for ca_ in list(me.color_attributes):
    me.color_attributes.remove(ca_)
mat = bpy.data.materials.new('BodySkin'); mat.use_nodes = True
nt = mat.node_tree
for n_ in list(nt.nodes):
    if n_.type != 'OUTPUT_MATERIAL':
        nt.nodes.remove(n_)
pb = nt.nodes.new('ShaderNodeBsdfPrincipled')
pb.inputs['Base Color'].default_value = (*SKIN, 1)
pb.inputs['Roughness'].default_value = 0.6
nt.links.new(pb.outputs['BSDF'], nt.nodes['Material Output'].inputs['Surface'])
me.materials.clear(); me.materials.append(mat)

# Şekil anahtarı yoksa (bust_colored.glb) TalkingHead yüklenebilsin diye boş yer tutucular (bust_face.glb gelince gerekmez)
ARKIT = ['browDownLeft', 'browDownRight', 'browInnerUp', 'browOuterUpLeft', 'browOuterUpRight', 'cheekPuff', 'cheekSquintLeft',
         'cheekSquintRight', 'eyeBlinkLeft', 'eyeBlinkRight', 'eyeLookDownLeft', 'eyeLookDownRight', 'eyeLookInLeft', 'eyeLookInRight',
         'eyeLookOutLeft', 'eyeLookOutRight', 'eyeLookUpLeft', 'eyeLookUpRight', 'eyeSquintLeft', 'eyeSquintRight', 'eyeWideLeft',
         'eyeWideRight', 'jawForward', 'jawLeft', 'jawOpen', 'jawRight', 'mouthClose', 'mouthDimpleLeft', 'mouthDimpleRight',
         'mouthFrownLeft', 'mouthFrownRight', 'mouthFunnel', 'mouthLeft', 'mouthLowerDownLeft', 'mouthLowerDownRight', 'mouthPressLeft',
         'mouthPressRight', 'mouthPucker', 'mouthRight', 'mouthRollLower', 'mouthRollUpper', 'mouthShrugLower', 'mouthShrugUpper',
         'mouthSmileLeft', 'mouthSmileRight', 'mouthStretchLeft', 'mouthStretchRight', 'mouthUpperUpLeft', 'mouthUpperUpRight',
         'noseSneerLeft', 'noseSneerRight', 'tongueOut']
VISEMES = ['viseme_' + v for v in ('sil', 'PP', 'FF', 'TH', 'DD', 'kk', 'CH', 'SS', 'nn', 'RR', 'aa', 'E', 'I', 'O', 'U')]
# ---------- 4) kemikler ----------
def world_of_bust_local(p):
    return np.array(T @ Vector(p))


# büst yerel koordinatlarında (kafa eğik/öne eğik dikkate alınmadı): çene altı/kulak hizası
HEAD_PIV = world_of_bust_local((-0.02, -0.22, 0.10))
NECK_BASE = world_of_bust_local((-0.02, 0.0, -0.16))
HEAD_TOP = world_of_bust_local((-0.03, -0.10, 0.93))
EYES = {'Left': world_of_bust_local((0.101, -0.60, 0.446)), 'Right': world_of_bust_local((-0.161, -0.60, 0.363))}
if args.face_json and os.path.exists(args.face_json):
    fj = json.load(open(args.face_json))
    print('FACE_JSON keys', list(fj.keys()))

    def pick(*keys):
        for k in keys:
            if k in fj:
                return fj[k]
        return None
    el = pick('eyeL', 'eye_L', 'left_eye', 'leftEye', 'LeftEye', 'eyeball_L', 'eyeLeft')
    er = pick('eyeR', 'eye_R', 'right_eye', 'rightEye', 'RightEye', 'eyeball_R', 'eyeRight')
    def cen(x):
        if isinstance(x, dict):
            return x.get('center_blender') or x.get('center') or x.get('c')
        return x
    el, er = cen(el), cen(er)
    if el is None and 'eyes' in fj:
        e = fj['eyes']
        el = e.get('L') or e.get('left') or e.get('Left'); er = e.get('R') or e.get('right') or e.get('Right')
        if isinstance(el, dict): el = el.get('center')
        if isinstance(er, dict): er = er.get('center')
    if el is not None and er is not None:
        pl, pr = np.array(el, float), np.array(er, float)
        if pl[0] < pr[0]:      # Left = +x
            pl, pr = pr, pl
        EYES = {'Left': world_of_bust_local(pl), 'Right': world_of_bust_local(pr)}
        print('EYES from face json')
print('BONES head pivot', HEAD_PIV.round(3), 'neck base', NECK_BASE.round(3), 'head top', HEAD_TOP.round(3))

bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='EDIT')
eb = rig.data.edit_bones
inv = rig.matrix_world.inverted()
neck, head = eb['mixamorig:Neck'], eb['mixamorig:Head']
neck.use_connect = False; head.use_connect = False
neck.head = inv @ Vector(NECK_BASE); neck.tail = inv @ Vector(HEAD_PIV)
head.head = inv @ Vector(HEAD_PIV); head.tail = inv @ Vector(HEAD_TOP)
sp2 = eb['mixamorig:Spine2']
sp2.tail = neck.head
neck.use_connect = True; head.use_connect = True
for sd, c in EYES.items():
    b = eb.new('mixamorig:%sEye' % sd)
    b.head = inv @ Vector(c)
    b.tail = inv @ Vector(c + np.array([0, 0, 0.03]))
    b.roll = 0
    b.parent = head
    b.use_deform = True
bpy.ops.object.mode_set(mode='OBJECT')
BONES0 = BONES
BONES = [b.name for b in rig.data.bones if b.use_deform]
BIDX = {n: i for i, n in enumerate(BONES)}
_w = np.zeros((len(SRC_W), len(BONES)))
for _j, _n in enumerate(BONES0):
    _w[:, BIDX[_n]] = SRC_W[:, _j]
SRC_W = _w


# ---------- 5) ağırlıklar ----------
def assign(o, W, keep=4):
    for vg in list(o.vertex_groups):
        o.vertex_groups.remove(vg)
    W = W.copy()
    if W.shape[1] > keep:
        thr = np.sort(W, axis=1)[:, -keep][:, None]
        W[W < thr] = 0
    s = W.sum(1, keepdims=True)
    s[s < 1e-9] = 1
    W = W / s
    groups = [o.vertex_groups.new(name=n) for n in BONES]
    for i in range(len(W)):
        for j in np.nonzero(W[i] > 1e-4)[0]:
            groups[j].add([i], float(W[i, j]), 'REPLACE')


def bust_weights(o):
    co = vcos(o)
    Wt, dist = transfer_weights(co)
    nb = len(BONES)
    z = co[:, 2]
    zN, zH = NECK_BASE[2], HEAD_PIV[2]
    a = smoothstep((z - (zN - 0.01)) / 0.04)            # boyun
    b = smoothstep((z - (zH - 0.075)) / 0.05)            # kafa: çene altında biter (yüz/çene yırtılmasın)
    Wn = np.zeros_like(Wt); Wn[:, BIDX['mixamorig:Neck']] = 1
    Wh = np.zeros_like(Wt); Wh[:, BIDX['mixamorig:Head']] = 1
    # Kol ağırlıkları yalnızca dikiş bandında (<=3 cm, kesit düzleminin üstü); başka yerde yalnızca gövde/boyun/omuz kemikleri
    ALLOWED = ['Spine', 'Spine1', 'Spine2', 'Neck', 'Head', 'LeftShoulder', 'RightShoulder']
    allow = np.zeros(len(BONES), bool)
    for n_ in ALLOWED:
        allow[BIDX['mixamorig:' + n_]] = True
    armw = np.zeros(len(co))
    for a_ in ARM.values():
        rel = co - a_['P']
        s_ = rel @ a_['d']
        r_ = np.linalg.norm(rel - np.outer(s_, a_['d']), axis=1)
        inb = (a_['sign'] * co[:, 0] > 0.08) & (r_ < 0.075)
        armw = np.maximum(armw, inb * (1 - smoothstep((-s_) / 0.03)) * (s_ > -0.03 - 1e-9))
    Wf = (1 - b)[:, None] * ((1 - a)[:, None] * Wt + a[:, None] * Wn) + b[:, None] * Wh
    Wc = Wf * allow[None, :]
    for nm in ('LeftShoulder', 'RightShoulder'):
        j = BIDX['mixamorig:' + nm]
        Wc[:, j] = np.minimum(Wc[:, j], 0.3)
    left = 1 - Wc.sum(1)
    Wc[:, BIDX['mixamorig:Spine2']] += np.clip(left, 0, None) * (1 - b)   # kalan: Spine2
    Wc[:, BIDX['mixamorig:Head']] += np.clip(left, 0, None) * b
    Warm = Wf * (~allow)[None, :]
    Wc = Wc * (1 - 0.5 * armw)[:, None] + Warm * armw[:, None]
    return Wc


for o in [bust]:
    assign(o, bust_weights(o))
for o in extra:
    co = vcos(o)
    W = np.zeros((len(co), len(BONES)))
    if o.name.lower().startswith('eye'):
        for i, c in enumerate(co):
            W[i, BIDX['mixamorig:LeftEye' if c[0] >= (EYES['Left'][0] + EYES['Right'][0]) / 2 else 'mixamorig:RightEye']] = 1
    else:
        W[:, BIDX['mixamorig:Head']] = 1
    assign(o, W)
# Body, Top: eski ağırlıklar kalır (Head/Neck yeniden konumlansa da adlar aynı)
for o in [bust] + extra:
    o.parent = rig
    o.matrix_parent_inverse = Matrix.Identity(4)
    o.modifiers.clear()
    md = o.modifiers.new('Armature', 'ARMATURE'); md.object = rig

# ---------- 6) adlar + dışa aktarım ----------
for b in rig.data.bones:
    b.name = b.name.replace('mixamorig:', '')
rig.name = 'Armature'; rig.data.name = 'Armature'
body.name = 'Body'; body.data.name = 'Body'
top.name = 'Top'
G['simplify_materials']()
# Bust: köşe rengi (COLOR_0) Base Color'a bağlı kalsın, alfa kapalı
for o in [bust] + extra:
    for slot in o.material_slots:
        m = slot.material
        if not (m and m.use_nodes):
            continue
        p = G['principled'](m)
        if o is bust and p:
            ca_ = o.data.color_attributes.get('Col') or o.data.color_attributes[0]
            o.data.color_attributes.active_color = ca_
            if not p.inputs['Base Color'].links:
                vc = m.node_tree.nodes.new('ShaderNodeVertexColor'); vc.layer_name = ca_.name
                m.node_tree.links.new(vc.outputs['Color'], p.inputs['Base Color'])
            p.inputs['Roughness'].default_value = 0.7
# Göz küreleri: eyeLook* şekil anahtarları (TalkingHead bakışı morph ile sürer; küreyi merkezi etrafında döndürür)
def add_eye_look_keys(o):
    me = o.data
    base = vcos(o)
    mid = (EYES['Left'][0] + EYES['Right'][0]) / 2
    if not me.shape_keys:
        o.shape_key_add(name='Basis')
    th = 0.45
    spec = {}
    for side, sx in (('Left', 1), ('Right', -1)):
        spec['eyeLookOut' + side] = (side, 'Z', th * sx)
        spec['eyeLookIn' + side] = (side, 'Z', -th * sx)
        spec['eyeLookUp' + side] = (side, 'X', -th)
        spec['eyeLookDown' + side] = (side, 'X', th)
    for nm, (side, ax, ang) in spec.items():
        if nm in me.shape_keys.key_blocks:
            continue
        kb = o.shape_key_add(name=nm, from_mix=False)
        R = np.array(Matrix.Rotation(ang, 3, ax))
        c = EYES[side]
        sel = (base[:, 0] >= mid) if side == 'Left' else (base[:, 0] < mid)
        new = base.copy()
        new[sel] = (base[sel] - c) @ R.T + c
        kb.data.foreach_set('co', new.astype(np.float32).ravel())


for o in [bust] + extra:
    if o.name.lower().startswith('eye') and not o.name.lower().startswith('eyeb'):
        add_eye_look_keys(o)

# TalkingHead'in beklediği ARKit/viseme adlarından hiçbir mesh'te olmayanlar için boş yer tutucu (çakışma yok)
ARKIT = ['browDownLeft', 'browDownRight', 'browInnerUp', 'browOuterUpLeft', 'browOuterUpRight', 'cheekPuff', 'cheekSquintLeft',
         'cheekSquintRight', 'eyeBlinkLeft', 'eyeBlinkRight', 'eyeLookDownLeft', 'eyeLookDownRight', 'eyeLookInLeft', 'eyeLookInRight',
         'eyeLookOutLeft', 'eyeLookOutRight', 'eyeLookUpLeft', 'eyeLookUpRight', 'eyeSquintLeft', 'eyeSquintRight', 'eyeWideLeft',
         'eyeWideRight', 'jawForward', 'jawLeft', 'jawOpen', 'jawRight', 'mouthClose', 'mouthDimpleLeft', 'mouthDimpleRight',
         'mouthFrownLeft', 'mouthFrownRight', 'mouthFunnel', 'mouthLeft', 'mouthLowerDownLeft', 'mouthLowerDownRight', 'mouthPressLeft',
         'mouthPressRight', 'mouthPucker', 'mouthRight', 'mouthRollLower', 'mouthRollUpper', 'mouthShrugLower', 'mouthShrugUpper',
         'mouthSmileLeft', 'mouthSmileRight', 'mouthStretchLeft', 'mouthStretchRight', 'mouthUpperUpLeft', 'mouthUpperUpRight',
         'noseSneerLeft', 'noseSneerRight', 'tongueOut']
VISEMES = ['viseme_' + v for v in ('sil', 'PP', 'FF', 'TH', 'DD', 'kk', 'CH', 'SS', 'nn', 'RR', 'aa', 'E', 'I', 'O', 'U')]
have = set()
for o in bpy.data.objects:
    if o.type == 'MESH' and o.data.shape_keys:
        have |= {k.name for k in o.data.shape_keys.key_blocks}
missing = [n for n in ARKIT + VISEMES if n not in have]
if missing:
    print('STUB yer tutucu', missing)
    if not bust.data.shape_keys:
        bust.shape_key_add(name='Basis')
    for nm in missing:
        kb = bust.shape_key_add(name=nm, from_mix=False)
    if 'jawOpen' in missing:
        bust.data.shape_keys.key_blocks['jawOpen'].data[0].co.z -= 1e-4

# 1e-4'ten küçük morph farklarını sıfırla (seyrek depolama için)
for o in [o for o in bpy.data.objects if o.type == 'MESH' and o.data.shape_keys]:
    skb = o.data.shape_keys
    base = np.empty(len(o.data.vertices) * 3, np.float32)
    skb.reference_key.data.foreach_get('co', base)
    base = base.reshape(-1, 3)
    kept = 0
    for kb in skb.key_blocks:
        kb.value = 0.0; kb.slider_min = 0.0; kb.slider_max = 1.0
        if kb == skb.reference_key:
            continue
        k = np.empty(len(base) * 3, np.float32)
        kb.data.foreach_get('co', k)
        k = k.reshape(-1, 3)
        d = k - base
        mv = np.abs(d).max(1) < 1e-4
        k[mv] = base[mv]
        kept += int((~mv).sum())
        kb.data.foreach_set('co', k.astype(np.float32).ravel())
    print('MORPH', o.name, len(skb.key_blocks) - 1, 'anahtar, hareketli köşe-anahtar çifti', kept)
bpy.context.view_layer.update()
for o in bpy.data.objects:
    if o.type == 'MESH':
        o.data.update()
if args.blend:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.blend))
if args.out:
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    G['export_glb'](args.out)
    print('YAZILDI', args.out)
print('OBJECTS', [(o.name, o.type, len(o.data.vertices) if o.type == 'MESH' else 0) for o in bpy.data.objects])
