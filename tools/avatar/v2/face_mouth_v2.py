"""hy3_face.blend -> hy3_mouth.blend: ağız düzeneği (aşama 2).

- Dudaklar birleşme çizgisi boyunca ayrılır (kenarlar bölünür; dinlenmede aralık yok).
- Arkaya koyu ağız içi, üst/alt diş şeritleri ve dil eklenir, yüz ağına katılır.
- Şekil anahtarları: jawOpen (alt çene menteşe etrafında döner), mouthClose, mouthFunnel, mouthPucker,
  mouthSmile/Frown/Stretch/Dimple/Press{Left,Right}, mouthRoll/Shrug{Upper,Lower}, mouthLeft/Right,
  jawForward/Left/Right ve 15 Oculus visemi (viseme_*), bunların karışımı olarak.
Adlandırma: "Left" = karakterin solu = +X.
Yer işaretleri face_crop.py mouth_crop görüntüsünden (x0=-0.0545, z1=0.3762, boy 0.0781 m / 768 px).
Çalıştırma: blender -b -P tools/avatar/v2/face_mouth_v2.py   Log: tools/avatar/out/face_mouth_v2.log
"""
import bpy, bmesh, json, math, os, traceback
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(ROOT, "tools", "avatar", "out")
SRC = os.path.join(OUT, "hy3_face.blend")
DST = os.path.join(OUT, "hy3_mouth.blend")
LOG = os.path.join(OUT, "face_mouth_v2.log")

MX0, MZ1, MS = -0.0545, 0.3762, 0.0781 / 768
# dudak birleşme çizgisi (px, mouth_crop): sol köşeden (görüntüde sol = karakterin sağı) sağ köşeye
SLIT_PX = [(30, 235), (100, 255), (200, 250), (300, 235), (400, 210), (500, 180), (600, 140), (680, 95), (745, 30)]
CHIN_PX = (330, 690)               # çene altı
JAW_THETA = math.radians(11)       # jawOpen = 1 iken çene açısı
PIV_BACK, PIV_UP = 0.085, 0.025    # menteşe: dudak çizgisinin bu kadar arkası/üstü (m)
TEETH_BACK = 0.006 
BAG_BACK, BAG_RY, BAG_RZ = 0.030, 0.021, 0.019   # torba: dudak önünden geride merkez, yarıçaplar (m)
INNER_GAP = 0.0025                 # ağız içi parçaları deriden en az bu kadar geride (m)
                # dişler dudak önünden bu kadar geride (m)

VISEMES = {
    "viseme_sil": {},
    "viseme_PP": {"mouthPressLeft": 0.9, "mouthPressRight": 0.9, "mouthRollLower": 0.4, "mouthRollUpper": 0.4},
    "viseme_FF": {"jawOpen": 0.12, "mouthRollLower": 0.9, "mouthShrugUpper": 0.7, "mouthStretchLeft": 0.2, "mouthStretchRight": 0.2, "mouthUpperUpLeft": 0.3, "mouthUpperUpRight": 0.3},
    "viseme_TH": {"jawOpen": 0.22, "mouthStretchLeft": 0.12, "mouthStretchRight": 0.12, "mouthShrugUpper": 0.3, "mouthUpperUpLeft": 0.3, "mouthUpperUpRight": 0.3, "mouthLowerDownLeft": 0.3, "mouthLowerDownRight": 0.3},
    "viseme_DD": {"jawOpen": 0.26, "mouthStretchLeft": 0.2, "mouthStretchRight": 0.2, "mouthShrugUpper": 0.3, "mouthUpperUpLeft": 0.4, "mouthUpperUpRight": 0.4, "mouthLowerDownLeft": 0.3, "mouthLowerDownRight": 0.3},
    "viseme_kk": {"jawOpen": 0.30, "mouthStretchLeft": 0.25, "mouthStretchRight": 0.25, "mouthDimpleLeft": 0.3, "mouthDimpleRight": 0.3, "mouthUpperUpLeft": 0.35, "mouthUpperUpRight": 0.35, "mouthLowerDownLeft": 0.35, "mouthLowerDownRight": 0.35},
    "viseme_CH": {"jawOpen": 0.20, "mouthFunnel": 0.55, "mouthPucker": 0.25, "mouthUpperUpLeft": 0.45, "mouthUpperUpRight": 0.45, "mouthLowerDownLeft": 0.45, "mouthLowerDownRight": 0.45},
    "viseme_SS": {"jawOpen": 0.12, "mouthStretchLeft": 0.45, "mouthStretchRight": 0.45, "mouthSmileLeft": 0.25, "mouthSmileRight": 0.25, "mouthShrugUpper": 0.3, "mouthUpperUpLeft": 0.35, "mouthUpperUpRight": 0.35, "mouthLowerDownLeft": 0.35, "mouthLowerDownRight": 0.35},
    "viseme_nn": {"jawOpen": 0.20, "mouthStretchLeft": 0.18, "mouthStretchRight": 0.18, "mouthShrugUpper": 0.25, "mouthUpperUpLeft": 0.3, "mouthUpperUpRight": 0.3, "mouthLowerDownLeft": 0.25, "mouthLowerDownRight": 0.25},
    "viseme_RR": {"jawOpen": 0.22, "mouthFunnel": 0.40, "mouthPucker": 0.35, "mouthUpperUpLeft": 0.35, "mouthUpperUpRight": 0.35, "mouthLowerDownLeft": 0.3, "mouthLowerDownRight": 0.3},
    "viseme_aa": {"jawOpen": 0.95, "mouthStretchLeft": 0.2, "mouthStretchRight": 0.2, "mouthSmileLeft": 0.1, "mouthSmileRight": 0.1, "mouthUpperUpLeft": 0.6, "mouthUpperUpRight": 0.6, "mouthLowerDownLeft": 0.5, "mouthLowerDownRight": 0.5},
    "viseme_E": {"jawOpen": 0.38, "mouthStretchLeft": 0.65, "mouthStretchRight": 0.65, "mouthSmileLeft": 0.3, "mouthSmileRight": 0.3, "mouthUpperUpLeft": 0.55, "mouthUpperUpRight": 0.55, "mouthLowerDownLeft": 0.55, "mouthLowerDownRight": 0.55},
    "viseme_I": {"jawOpen": 0.28, "mouthStretchLeft": 0.45, "mouthStretchRight": 0.45, "mouthSmileLeft": 0.6, "mouthSmileRight": 0.6, "mouthUpperUpLeft": 0.4, "mouthUpperUpRight": 0.4, "mouthLowerDownLeft": 0.4, "mouthLowerDownRight": 0.4},
    "viseme_O": {"jawOpen": 0.62, "mouthFunnel": 0.85, "mouthPucker": 0.40, "mouthUpperUpLeft": 0.45, "mouthUpperUpRight": 0.45, "mouthLowerDownLeft": 0.35, "mouthLowerDownRight": 0.35},
    "viseme_U": {"jawOpen": 0.22, "mouthPucker": 1.0, "mouthFunnel": 0.35, "mouthUpperUpLeft": 0.25, "mouthUpperUpRight": 0.25, "mouthLowerDownLeft": 0.2, "mouthLowerDownRight": 0.2},
}


def log(*a):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(" ".join(str(x) for x in a) + "\n")


def sstep(e0, e1, x):
    t = np.clip((np.asarray(x, float) - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def pxw(p):
    return MX0 + p[0] * MS, MZ1 - p[1] * MS


SL = np.array([pxw(p) for p in SLIT_PX])           # (x, z)
XC = 0.5 * (SL[0, 0] + SL[-1, 0]); HW = 0.5 * (SL[-1, 0] - SL[0, 0])
ZC = float(np.interp(XC, SL[:, 0], SL[:, 1]))
Z_CHIN = pxw(CHIN_PX)[1]


def z_slit(x):
    return np.interp(x, SL[:, 0], SL[:, 1])


def mat(name, col, rough=0.5, spec=0.3):
    m = bpy.data.materials.new(name); m.use_nodes = True
    bs = m.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (*col, 1)
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Specular IOR Level"].default_value = spec
    return m


def grid_obj(name, P, material, flip_to=None):
    """P: (nu, nv, 3) ızgara -> nesne"""
    nu, nv, _ = P.shape
    verts = [tuple(p) for p in P.reshape(-1, 3)]
    faces = [(i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1)
             for i in range(nu - 1) for j in range(nv - 1)]
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces)
    for p in me.polygons: p.use_smooth = True
    me.update()
    if flip_to is not None:
        p0 = me.polygons[len(faces) // 2]
        if np.dot(np.array(p0.normal), np.array(flip_to)) < 0:
            me.flip_normals()
    me.materials.append(material)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    return ob


def ellipsoid(name, c, rad, material, seg=32, ring=16):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=ring, radius=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * rad[0] + c[0], v.co.y * rad[1] + c[1], v.co.z * rad[2] + c[2]))
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    me.materials.append(material)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    return ob


def main():
    open(LOG, "w").close()
    bpy.ops.wm.open_mainfile(filepath=SRC)
    face = bpy.data.objects["HY3"]; me = face.data
    n = len(me.vertices)
    co = np.empty(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    x, y, z = co.T
    a = x - XC; b = z - z_slit(x)
    # dudak yüzeyinin derinliği (çizgi boyunca)
    near = (np.abs(b) < 0.0008) & (np.abs(a) < HW) & (np.abs(z - ZC) < 0.03)
    ynear = y[near]
    y_front = np.percentile(ynear, 5)
    near &= y < y_front + 0.02
    Ab = np.linspace(-HW, HW, 25)
    yb = np.array([np.percentile(y[near & (np.abs(a - q) < HW / 12)], 10) if (near & (np.abs(a - q) < HW / 12)).sum() > 3
                   else np.nan for q in Ab])
    ok = ~np.isnan(yb); yb = np.interp(Ab, Ab[ok], yb[ok])

    def y_lip(aa):
        return np.interp(aa, Ab, yb)
    log("mouth XC %.4f ZC %.4f HW %.4f chin z %.4f lip front y %.4f..%.4f" % (XC, ZC, HW, Z_CHIN, yb.min(), yb.max()))

    # ------------------------------------------------------------ dudakları ayır
    zone_v = (np.abs(a) < HW * 0.985) & (y < y_lip(np.clip(a, -HW, HW)) + 0.010) & (np.abs(b) < 0.012)
    bm = bmesh.new(); bm.from_mesh(me)
    bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table(); bm.edges.ensure_lookup_table()
    fcls = {}
    for f in bm.faces:
        idx = [v.index for v in f.verts]
        if all(zone_v[i] for i in idx):
            fcls[f.index] = 1 if b[idx].mean() > 0 else -1
    cut = []
    for e in bm.edges:
        lf = e.link_faces
        if len(lf) == 2 and lf[0].index in fcls and lf[1].index in fcls and fcls[lf[0].index] != fcls[lf[1].index]:
            cut.append(e)
    bmesh.ops.split_edges(bm, edges=cut)
    bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    # dudakların iç yüzleri (ağız açılınca görünür): koyu dudak içi rengi
    m_lipin = mat("LipInner", (0.12, 0.02, 0.025), rough=0.6, spec=0.15)
    me.materials.append(m_lipin); li_idx = len(me.materials) - 1
    nin = 0
    for fi, cl in fcls.items():
        f = bm.faces[fi]
        cc = f.calc_center_median(); bc = cc.z - float(z_slit(cc.x))
        if abs(bc) < 0.0030 and f.normal.y > 0.05:     # yalnız arkaya bakan iç yüzler (dinlenmede görünmez)
            f.material_index = li_idx; nin += 1
    log("lip inner faces", nin)
    side_l = bm.verts.layers.int.new("lipside")
    for v in bm.verts:
        cl = [fcls.get(f.index, 0) for f in v.link_faces]
        if cl and all(c_ == -1 for c_ in cl): v[side_l] = -1
        elif cl and all(c_ == 1 for c_ in cl): v[side_l] = 1
    bm.to_mesh(me); bm.free(); me.update()
    log("lip split edges", len(cut), "zone faces", len(fcls))

    # ------------------------------------------------------------ ağız içi parçaları
    cy = float(y_lip(0.0))
    PIV = np.array([XC, cy + PIV_BACK, ZC + PIV_UP])
    m_bag = mat("MouthInside", (0.10, 0.018, 0.022), rough=0.7, spec=0.1)
    m_teeth = mat("Teeth", (0.90, 0.87, 0.80), rough=0.3, spec=0.5)
    tnt = m_teeth.node_tree; tat = tnt.nodes.new("ShaderNodeAttribute"); tat.attribute_name = "tcol"
    tmul = tnt.nodes.new("ShaderNodeMix"); tmul.data_type = "RGBA"; tmul.blend_type = "MULTIPLY"
    tmul.inputs["Factor"].default_value = 1.0
    tmul.inputs["A"].default_value = (0.90, 0.87, 0.80, 1)
    tnt.links.new(tat.outputs["Color"], tmul.inputs["B"])
    tnt.links.new(tmul.outputs["Result"], tnt.nodes["Principled BSDF"].inputs["Base Color"])
    m_tongue = mat("Tongue", (0.55, 0.15, 0.17), rough=0.45, spec=0.3)
    parts = []
    # ağız içi: dudak çizgisini izleyen (eğik) kapalı bir torba; köşelerde daralıp kapanır
    ua_ = np.linspace(-1, 1, 48); NV = 24
    P = np.zeros((len(ua_), NV, 3))
    for i, u in enumerate(ua_):
        aa = u * HW * 1.03; tp = math.sqrt(max(1 - u * u, 0.0)) ** 0.6
        yc_ = float(y_lip(np.clip(aa, -HW, HW))) + BAG_BACK; zc_ = float(z_slit(XC + aa)) - 0.004
        for j in range(NV):
            t = 2 * math.pi * j / (NV - 1)
            P[i, j] = (XC + aa, yc_ - BAG_RY * tp * math.cos(t), zc_ + BAG_RZ * tp * math.sin(t))
    bag = grid_obj("MouthBag", P, m_bag)
    parts.append(bag)
    ta = np.linspace(-HW * 0.62, HW * 0.62, 40)
    tyf = y_lip(ta) + TEETH_BACK + 0.004 * (ta / (HW * 0.62)) ** 2

    def teeth(name, z0, z1):
        P = np.zeros((len(ta), 6, 3))
        un = ta / (HW * 0.62)
        hgt = np.sqrt(np.clip(1 - un ** 4, 0, 1))          # uçlarda yuvarlanır
        for j, t in enumerate(np.linspace(0, 1, 6)):
            P[:, j, 0] = XC + ta
            P[:, j, 1] = tyf + 0.0015 * (2 * t - 1) ** 2      # kenarlar hafif içeri
            P[:, j, 2] = z_slit(XC + ta) + z0 + (z1 - z0) * t * hgt + (z0 - z0 * hgt) * 0
        ob = grid_obj(name, P, m_teeth, flip_to=(0, -1, 0))
        # gölge: köşelere ve dişeti tarafına doğru koyulaşır
        ao = (0.45 + 0.55 * (1 - np.abs(un) ** 3))[:, None] * (1 - 0.25 * np.linspace(0, 1, 6) ** 2)[None]
        ca = ob.data.color_attributes.new("tcol", "FLOAT_COLOR", "POINT")
        ca.data.foreach_set("color", np.c_[np.repeat(ao.ravel()[:, None], 3, 1), np.ones(ao.size)].astype(np.float32).ravel())
        return ob
    parts.append(teeth("TeethUpper", -0.0025, 0.008))
    parts.append(teeth("TeethLower", -0.0004, -0.008))
    parts.append(ellipsoid("Tongue", (XC, cy + 0.021, ZC - 0.012), (HW * 0.52, 0.013, 0.0045), m_tongue))
    # dinlenmede hiçbiri derinin önüne taşmasın: önden (-Y) ışınla deri yüzeyini bul, arkasında tut
    from mathutils.bvhtree import BVHTree
    bvh = BVHTree.FromObject(face, bpy.context.evaluated_depsgraph_get())
    pushed = 0
    for ob in parts:
        for v in ob.data.vertices:
            hit = bvh.ray_cast(Vector((v.co.x, v.co.y - 0.25, v.co.z)), Vector((0, 1, 0)), 0.5)
            if hit[0] is not None and v.co.y < hit[0].y + INNER_GAP:
                v.co.y = hit[0].y + INNER_GAP; pushed += 1
    log("inner verts pushed behind skin", pushed)
    for o in bpy.context.selected_objects: o.select_set(False)
    for i, ob in enumerate(parts):
        gname = ob.name
        vg = ob.vertex_groups.new(name="mp_" + gname)
        vg.add(list(range(len(ob.data.vertices))), 1.0, "REPLACE")
        ob.select_set(True)
    face.select_set(True); bpy.context.view_layer.objects.active = face
    bpy.ops.object.join()
    me = face.data
    n = len(me.vertices)
    co = np.empty(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    x, y, z = co.T
    a = x - XC; b = z - z_slit(x)
    side = np.zeros(n, np.int32); me.attributes["lipside"].data.foreach_get("value", side)
    me.attributes.remove(me.attributes["lipside"])
    part = {}
    for nm in ("MouthBag", "TeethUpper", "TeethLower", "Tongue"):
        gi = face.vertex_groups["mp_" + nm].index
        m_ = np.zeros(n, bool)
        for v in me.vertices:
            for g in v.groups:
                if g.group == gi: m_[v.index] = True
        part[nm] = m_
    inner = part["MouthBag"] | part["TeethUpper"] | part["TeethLower"] | part["Tongue"]
    skin = ~inner

    # ------------------------------------------------------------ ağırlıklar
    ylc = y_lip(np.clip(a, -HW, HW))
    dep = (1 - sstep(0.06, 0.10, y - ylc))
    r_ = 0.002 + 0.6 * np.maximum(0, np.abs(a) - HW)
    s_jaw = sstep(-r_, r_, -b)
    s_jaw = np.where(side < 0, 1.0, np.where(side > 0, 0.0, s_jaw))
    lat = 1 - sstep(HW * 1.3, HW * 2.6, np.abs(a))
    vert = sstep(Z_CHIN - 0.035, Z_CHIN - 0.005, z)
    wj = s_jaw * lat * vert * dep * skin
    wj = np.where(part["TeethLower"] | part["Tongue"], 1.0, wj)
    zb = z_slit(x) - 0.004
    wj = np.where(part["MouthBag"], sstep(zb + 0.005, zb - 0.005, z), wj)
    rb = np.where(b > 0, 0.012, 0.016)
    rho = np.sqrt((a / (HW * 1.35)) ** 2 + (b / rb) ** 2)
    lw = (1 - sstep(0.35, 1.0, rho)) * dep * skin
    up = (np.where(side != 0, side, np.sign(b)) > 0).astype(float)
    lo = 1 - up
    fwd = np.array([0, -1.0, 0]); ex = np.array([1.0, 0, 0]); ez = np.array([0, 0, 1.0])

    def tow(dx=0, dz=0, df=0):
        dx, dz, df = np.broadcast_arrays(np.asarray(dx, float), np.asarray(dz, float), np.asarray(df, float))
        return dx[:, None] * ex + dz[:, None] * ez + df[:, None] * fwd

    def rot_x(P, ang):
        r = P - PIV
        c_, s_ = np.cos(ang), np.sin(ang)
        return PIV + np.c_[r[:, 0], r[:, 1] * c_ - r[:, 2] * s_, r[:, 1] * s_ + r[:, 2] * c_]

    K = {}
    K["jawOpen"] = rot_x(co, JAW_THETA * wj) - co
    lb = (1 - sstep(0.003, 0.012, -b)) * skin
    K["mouthClose"] = rot_x(co, -JAW_THETA * 0.95 * wj * lb) - co
    K["jawForward"] = tow(df=0.004 * wj)
    K["jawLeft"] = tow(dx=0.004 * wj); K["jawRight"] = tow(dx=-0.004 * wj)
    K["mouthFunnel"] = tow(-a * 0.22 * lw, b * 0.25 * lw + np.where(up > 0, 1, -1) * 0.0040 * lw, 0.007 * lw)
    K["mouthPucker"] = tow(-a * 0.32 * lw, b * 0.10 * lw, 0.008 * lw)
    # üst dudak kalkar / alt dudak iner (sağ-sol ayrı); dudak çizgisinden uzaklaştıkça söner
    latw = 1 - sstep(HW * 0.65, HW * 1.15, np.abs(a))
    wu = up * latw * (1 - sstep(0.007, 0.020, b)) * dep * skin
    wl = lo * latw * (1 - sstep(0.008, 0.022, -b)) * dep * skin
    sL = sstep(-0.012, 0.012, a)
    for k, sw in (("Left", sL), ("Right", 1 - sL)):
        K["mouthUpperUp" + k] = tow(0, 0.0050 * wu * sw, 0.0012 * wu * sw)
        K["mouthLowerDown" + k] = tow(0, -0.0045 * wl * sw, 0.0010 * wl * sw)
    for k, s_ in (("Left", 1), ("Right", -1)):
        ac = s_ * HW; zc_ = float(z_slit(XC + ac))
        g = np.exp(-((a - ac) ** 2 + (z - zc_) ** 2) / 0.012 ** 2) * dep * skin
        K["mouthSmile" + k] = tow(s_ * 0.004 * g, 0.005 * g, -0.0015 * g)
        K["mouthFrown" + k] = tow(-s_ * 0.001 * g, -0.0045 * g, 0.0004 * g)
        K["mouthStretch" + k] = tow(s_ * 0.006 * g, -0.001 * g, 0.0004 * g)
        K["mouthDimple" + k] = tow(s_ * 0.001 * g, 0.0005 * g, -0.0018 * g)
        half = sstep(-0.004, 0.006, s_ * a)
        K["mouthPress" + k] = tow(s_ * 0.0008 * lw * half, -np.where(up > 0, 1, -1) * 0.0012 * lw * half, 0.0004 * lw * half)
    rim_u = lw * (1 - sstep(0.0, 0.006, b)) * up
    rim_l = lw * (1 - sstep(0.0, 0.006, -b)) * lo
    K["mouthRollLower"] = tow(0, 0.0015 * rim_l, -0.002 * rim_l)
    K["mouthRollUpper"] = tow(0, -0.0015 * rim_u, -0.002 * rim_u)
    K["mouthShrugLower"] = tow(0, 0.003 * lw * lo, 0.001 * lw * lo)
    K["mouthShrugUpper"] = tow(0, 0.0025 * lw * up, 0.0006 * lw * up)
    K["mouthLeft"] = tow(0.004 * lw, 0, 0); K["mouthRight"] = tow(-0.004 * lw, 0, 0)
    # ağız içi parçaları yalnız çeneyle gider
    for k_ in list(K):
        if k_ not in ("jawOpen", "mouthClose", "jawForward", "jawLeft", "jawRight"):
            K[k_][inner] = 0
    for vn, mix in VISEMES.items():
        d = np.zeros_like(co)
        for k_, w_ in mix.items():
            d += K[k_] * w_
        K[vn] = d
    for k_, d in K.items():
        sk = face.shape_key_add(name=k_, from_mix=False)
        sk.data.foreach_set("co", (co + d).ravel())
    log("keys", len(K), "jaw verts", int((wj > 1e-3).sum()), "lip verts", int((lw > 1e-3).sum()))
    for nm in ("MouthBag", "TeethUpper", "TeethLower", "Tongue"):
        face.vertex_groups.remove(face.vertex_groups["mp_" + nm])
    bpy.ops.wm.save_as_mainfile(filepath=DST)
    json.dump({"XC": XC, "ZC": ZC, "HW": HW, "pivot": PIV.tolist(), "y_lip_c": cy},
              open(os.path.join(OUT, "face_mouth_v2.json"), "w"), indent=1)
    log("OK", DST)


try:
    main()
except Exception:
    log(traceback.format_exc())
