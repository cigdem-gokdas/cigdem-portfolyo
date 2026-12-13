"""hy3_stylized.blend -> hy3_face.blend: gözler (aşama 1).

- Boyalı göz yüzeyine küre uydurur, oraya göz küresi koyar, boyalı göz dokusunu küreye bake eder.
- Göz açıklığını keser, kapak kenarını küreye yatırır.
- Şekil anahtarları: eyeBlinkLeft/Right (yüz), eyeLook{Up,Down,In,Out}{Left,Right} (göz küreleri).
- Sabit, saydam kornea katmanı + yuvarlak göz parlamaları.

Yer işaretleri face_crop.py yakın plan görüntülerinden elle okundu (px). Adlandırma TalkingHead'e göre:
"Left" = karakterin solu = +X (görüntüde sağdaki göz).
Çalıştırma: blender -b -P tools/avatar/v2/face_rig_v2.py   Log: tools/avatar/out/face_rig_v2.log
"""
import bpy, bmesh, json, math, os, sys, traceback
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(ROOT, "tools", "avatar", "out")
SRC = os.path.join(OUT, "hy3_stylized.blend")
DST = os.path.join(OUT, "hy3_face.blend")
LOG = os.path.join(OUT, "face_rig_v2.log")

SE = 0.0586 / 768   # göz kırpmaları: m/px
EYES = {
    # karakterin sağı (görüntüde soldaki göz) — eyeR_crop: x0=-0.0985, z1=0.4468
    "Right": {"x0": -0.0985, "z1": 0.4468,
              "outer": (112, 330), "inner": (665, 425),
              "upper": [(130, 240), (170, 180), (230, 150), (300, 135), (380, 130), (460, 140), (530, 175), (585, 240), (625, 320)],
              "lower": [(600, 455), (520, 492), (430, 520), (330, 543), (240, 543), (170, 505), (125, 430)],
              "iris": (430, 330)},
    # karakterin solu (görüntüde sağdaki göz) — eyeL_crop: x0=-0.0062, z1=0.4712
    "Left": {"x0": -0.0062, "z1": 0.4712,
             "outer": (665, 400), "inner": (22, 580),
             "upper": [(650, 300), (610, 210), (530, 155), (430, 130), (330, 133), (230, 165), (150, 230), (85, 330), (45, 450)],
             "lower": [(70, 590), (200, 592), (330, 590), (450, 575), (560, 530), (640, 470)],
             "iris": (320, 390)},
}
# göz parlamaları: (dx, dz) metre, iris merkezinden; yarıçap metre (görüntüde +x sağ, +z yukarı)
CATCH = [((0.0055, 0.0059), 0.0058), ((-0.0074, -0.0074), 0.0023)]
BLINK_OVER = 0.02            # kapanınca kenar alt sınırın bu kadar altına iner (rad)
LASH_LUM = 0.22             # kirpik/eyeliner sayılacak doku parlaklığı (sRGB)
BAND_RAD = 0.006             # bant: taban küreden en çok bu kadar dışarıda (üstteki çıkıntılı deri hariç)
BAND_W = 0.0100              # hareket eden gerçek kapak bandı: açıklık üst sınırından genişlik (m)
SIDE_M = 0.0015             # köşelerin ötesinde kıvrım payı ve açının sönümü (m)
FOLD_SKIN = 0.55            # kıvrım rengi: göz farı -> ten karışım oranı
FOLD_CORNER = 0.25          # kıvrımda köşelere doğru gölge
FOLD_R = 1.008               # kıvrım tabakası yarıçapı (kornea 1.004, kenar 1.012)
FOLD_EXTRA = 0.15            # saklı kısım kırpma açısından bu kadar uzun (rad)
FOLD_DARK = 0.22             # kıvrımın derin ucunda kararma
NA, NH = 72, 40              # kıvrım ızgarası: sütun, satır
LOOK = {"Up": 0.38, "Down": 0.38, "In": 0.45, "Out": 0.45}   # rad
TEX = 1024
DEBUG = False


def log(*a):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(" ".join(str(x) for x in a) + "\n")


def sstep(e0, e1, x):
    t = np.clip((np.asarray(x, float) - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def px(E, p):
    return np.array([E["x0"] + p[0] * SE, E["z1"] - p[1] * SE])


def poly(E):
    """açıklık çokgeni (dış köşe -> üst -> iç köşe -> alt), dünya XZ"""
    up = list(E["upper"]); lo = list(E["lower"])
    # üst listeyi dış->iç, alt listeyi iç->dış sırala
    o, i = np.array(E["outer"]), np.array(E["inner"])
    key = lambda p: np.dot(np.array(p) - o, i - o)
    up.sort(key=key); lo.sort(key=lambda p: -key(p))
    pts = [E["outer"]] + up + [E["inner"]] + lo
    return np.array([px(E, p) for p in pts]), np.array([px(E, p) for p in [E["outer"]] + up + [E["inner"]]]), \
        np.array([px(E, p) for p in [E["inner"]] + lo + [E["outer"]]])


def inside(P, Q):
    """P (n,2) noktaları Q çokgeninin içinde mi (ışın sayma)"""
    x, z = P[:, 0], P[:, 1]
    res = np.zeros(len(P), bool)
    n = len(Q)
    for k in range(n):
        x1, z1 = Q[k]; x2, z2 = Q[(k + 1) % n]
        cond = ((z1 > z) != (z2 > z))
        xi = x1 + (z - z1) * (x2 - x1) / (z2 - z1 + 1e-12)
        res ^= cond & (x < xi)
    return res


def dist_polyline(P, L):
    d = np.full(len(P), 1e9)
    for k in range(len(L) - 1):
        a, b = L[k], L[k + 1]; ab = b - a
        t = np.clip(((P - a) @ ab) / (ab @ ab), 0, 1)
        d = np.minimum(d, np.linalg.norm(P - (a + t[:, None] * ab), axis=1))
    return d


def fit_sphere(P):
    A = np.c_[2 * P, np.ones(len(P))]
    b = (P ** 2).sum(1)
    s, *_ = np.linalg.lstsq(A, b, rcond=None)
    c = s[:3]; r = math.sqrt(s[3] + c @ c)
    return c, r


def link(ob):
    bpy.context.scene.collection.objects.link(ob)


def make_sphere(name, c, r, seg=64, ring=40):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=ring, radius=r, calc_uvs=True)
    # kutup -Y'ye bakar (dikiş arkada): +Z kutbunu -Y'ye çevir
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, "X"))
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    ob = bpy.data.objects.new(name, me); link(ob)
    ob.location = Vector(c)
    return ob


def eye_frame(c, outer3, inner3, fwd):
    """göz yerel çerçevesi: e1 dış->iç (yatay), e3 ileri (açıklığın ortalama yönü), e2 yukarı.
    Yanakta/yanda duran gözde -Y kullanmak dış köşeyi çerçevenin arkasına düşürüyordu."""
    f = np.asarray(fwd, float); f = f / np.linalg.norm(f)
    e1 = inner3 - outer3; e1 = e1 - f * (e1 @ f); e1 /= np.linalg.norm(e1)
    e2 = np.cross(f, e1)
    if e2[2] < 0: e2 = -e2
    e3 = np.cross(e1, e2)
    if e3 @ f < 0: e3 = -e3
    return np.stack([e1, e2, e3])   # satırlar


def main():
    open(LOG, "w").close()
    bpy.ops.wm.open_mainfile(filepath=SRC)
    sc = bpy.context.scene
    face = bpy.data.objects["HY3"]
    me = face.data
    n = len(me.vertices)
    co = np.empty(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    nr = np.empty(n * 3); me.vertices.foreach_get("normal", nr); nr = nr.reshape(-1, 3)
    xz = co[:, [0, 2]]
    front = nr[:, 1] < 0.0
    info = {}
    eyes = {}
    for side, E in EYES.items():
        Q, U, Lo = poly(E)
        ins = inside(xz, Q) & front
        # yalnız öndeki kabuk (saç arkası vs. değil)
        ymed = np.median(co[ins, 1])
        ins &= np.abs(co[:, 1] - ymed) < 0.015
        c, r = fit_sphere(co[ins])
        log(side, "inside", int(ins.sum()), "fit c", np.round(c, 4).tolist(), "r %.4f" % r)
        if not (0.012 < r < 0.045):
            raise RuntimeError("küre uydurma şüpheli r=%.4f" % r)
        # köşelerin 3B karşılıkları (açıklık içindeki en yakın köşe)
        def to3(p2):
            k = np.argmin(np.linalg.norm(xz[ins] - p2, axis=1)); return co[ins][k]
        fwd = (co[ins] - c); fwd = (fwd / np.linalg.norm(fwd, axis=1)[:, None]).mean(0)
        F = eye_frame(c, to3(px(E, E["outer"])), to3(px(E, E["inner"])), fwd)
        log(side, "forward", np.round(F[2], 3).tolist())
        eyes[side] = dict(Q=Q, U=U, Lo=Lo, ins=ins, c=c, r=r, F=F, iris=px(E, E["iris"]))

    # ---------------------------------------------------------------- göz küreleri + bake
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 16
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"; prefs.get_devices()
        for d in prefs.devices: d.use = d.type == "OPTIX"
        sc.cycles.device = "GPU"
    except Exception:
        pass
    fmat = me.materials[0]
    # bake sırasında yapay parlamaları kapat (küreye gömülmesin)
    catch_mix = None
    for nd in fmat.node_tree.nodes:
        if nd.type == "MIX" and nd.inputs["Factor"].links and nd.inputs["Factor"].links[0].from_socket.name == "Alpha":
            catch_mix = nd
    saved = None
    if catch_mix:
        saved = catch_mix.inputs["Factor"].links[0].from_socket
        fmat.node_tree.links.remove(catch_mix.inputs["Factor"].links[0])
        catch_mix.inputs["Factor"].default_value = 0.0

    for side, e in eyes.items():
        ball = make_sphere("Eye" + side, e["c"], e["r"] * 0.992)
        img = bpy.data.images.new("eye_%s" % side, TEX, TEX)
        m = bpy.data.materials.new("Eye" + side)
        m.use_nodes = True
        nt = m.node_tree
        bs = nt.nodes["Principled BSDF"]
        it = nt.nodes.new("ShaderNodeTexImage"); it.image = img
        nt.nodes.active = it
        ball.data.materials.append(m)
        for o in bpy.context.selected_objects: o.select_set(False)
        face.select_set(True); ball.select_set(True)
        bpy.context.view_layer.objects.active = ball
        bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}, use_selected_to_active=True,
                            cage_extrusion=0.012, max_ray_distance=0.03, margin=8)
        # açıklığın dışında kalan (kapak altı) bölgeyi beyaz sclera yap
        w = h = TEX
        pix = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(pix); pix = pix.reshape(h, w, 4)
        uu, vv = np.meshgrid((np.arange(w) + 0.5) / w, (np.arange(h) + 0.5) / h)
        # create_uvsphere UV: u boylam, v enlem (0 güney kutbu). Kutbu -Y'ye çevirdik: v=1 kutbu öne bakar mı? ölç
        lat = (vv - 0.5) * math.pi
        # kutuptan açı: v=1 -> 0, v=0 -> pi   (hangisi önde, kutup yönünden belirlenir)
        ang_from_pole = (1 - vv) * math.pi
        # açıklık sınır noktalarının küre ekseninden açısı
        rel = np.c_[e["Q"][:, 0] - e["c"][0], np.zeros(len(e["Q"])), e["Q"][:, 1] - e["c"][2]]
        ang_open = float(np.arcsin(np.clip(np.linalg.norm(rel, axis=1) / e["r"], 0, 1)).max())
        # hangi kutup önde? kürenin +Z kutbunu X ekseninde +90 çevirdik -> +Z kutbu -Y'ye gitti mi?
        pole_dir = Matrix.Rotation(math.radians(90), 3, "X") @ Vector((0, 0, 1))
        front_is_v1 = pole_dir.y < 0
        if not front_is_v1:
            ang_from_pole = vv * math.pi
        sclera_mask = ang_from_pole > (ang_open + math.radians(6))
        inner = (ang_from_pole < ang_open * 0.6)
        lum = pix[..., :3].mean(-1)
        bright = inner & (lum > np.percentile(lum[inner], 80))
        scl = np.median(pix[bright][:, :3], 0) if bright.any() else np.array([0.85, 0.82, 0.8])
        pix[sclera_mask, :3] = scl
        img.pixels.foreach_set(pix.ravel())
        img.pack()
        log(side, "bake ok; open angle %.1f deg; sclera" % math.degrees(ang_open), np.round(scl, 3).tolist(),
            "front_is_v1", front_is_v1)
        nt.links.new(it.outputs["Color"], bs.inputs["Base Color"])
        bs.inputs["Roughness"].default_value = 0.4
        bs.inputs["Coat Weight"].default_value = 1.0
        bs.inputs["Coat Roughness"].default_value = 0.04
        e["ball"] = ball


    # ---------------------------------------------------------------- açıklığı kes, kenarı küreye yatır
    co = np.empty(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    bm = bmesh.new(); bm.from_mesh(me)
    bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    kill = np.zeros(n, bool)
    for e in eyes.values():
        kill |= e["ins"]
    dead = [f for f in bm.faces if all(kill[v.index] for v in f.verts)]
    bmesh.ops.delete(bm, geom=dead, context="FACES_ONLY")
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(me); bm.free(); me.update()
    n = len(me.vertices)
    co = np.empty(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    # sınır köşeleri
    bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
    boundary = np.array([v.is_boundary for v in bm.verts]); bm.free()
    xz = co[:, [0, 2]]
    for side, e in eyes.items():
        d_open = dist_polyline(xz, np.vstack([e["Q"], e["Q"][:1]]))
        rim = boundary & (d_open < 0.004)
        e["rim"] = rim
        # kenar köşelerini küre yüzeyine (r*1.01) yatır; komşu bantta azalan çekim
        rel = co - e["c"]; dist = np.linalg.norm(rel, axis=1)
        target = e["c"] + rel / dist[:, None] * (e["r"] * 1.012)
        wpull = np.where(rim, 1.0, 0.0)
        near = (~rim) & (d_open < 0.003) & (np.abs(co[:, 1] - np.median(co[rim, 1])) < 0.015)
        wpull = np.maximum(wpull, near * 0.35 * (1 - d_open / 0.003))
        # yalnızca dışarı taşanları değil, küreden uzak olanları içeri çek
        co = co + (target - co) * wpull[:, None] * (dist > e["r"] * 1.012)[:, None] \
            + (target - co) * wpull[:, None] * (dist <= e["r"] * 1.012)[:, None]
        log(side, "rim verts", int(rim.sum()))
    me.vertices.foreach_set("co", co.ravel()); me.update()

    # ---------------------------------------------------------------- üst kapak: gerçek bant + saklı kıvrım
    # Açıklığın üst kenarındaki dar bant (boyalı eyeliner + kirpik geometrisi) yüzden ada olarak ayrılır;
    # dinlenmede yerinde durur (görünüm aynı). Bandın arkasında, göz küresine oturan ve derinin altında
    # saklı devam eden bir "kıvrım" tabakası var. Kırpma = ada + tabaka her sütunda göz merkezi
    # etrafında aynı açıyla döner; açılan boşluğu tabaka doldurur. Açı köşelerde sıfıra iner (yan duvar yok).
    # Şekil anahtarları doğrusal karıştığından yarı yolda yay korunsun diye eyeBlinkArc{side} düzeltici
    # anahtarı var: ağırlığı 4v(1-v) (v = eyeBlink{side}); sitede küçük bir kancayla sürülür.
    xz = co[:, [0, 2]]

    def binned(x, y, X, nb=24, q_=50):
        Ab = np.linspace(X.min(), X.max(), nb); w = (Ab[1] - Ab[0]) * 1.2
        g = np.array([np.percentile(y[np.abs(x - q) < w], q_) if (np.abs(x - q) < w).sum() else np.nan for q in Ab])
        ok_ = ~np.isnan(g); g = np.interp(Ab, Ab[ok_], g[ok_])
        g = np.convolve(np.pad(g, 2, mode="edge"), np.ones(5) / 5, "valid")
        return np.interp(X, Ab, g)

    # doku örnekleme (kıvrım rengi)
    timg = None
    for nd in fmat.node_tree.nodes:
        if nd.type == "TEX_IMAGE" and nd.image and "normal" not in nd.image.name.lower() \
                and "metal" not in nd.image.name.lower() and "rough" not in nd.image.name.lower():
            timg = nd.image
    tw, th_ = timg.size
    tpix = np.empty(tw * th_ * 4, np.float32); timg.pixels.foreach_get(tpix); tpix = tpix.reshape(th_, tw, 4)
    nl = len(me.loops)
    lv = np.empty(nl, np.int64); me.loops.foreach_get("vertex_index", lv)
    uvl = np.empty(nl * 2); me.uv_layers.active.data.foreach_get("uv", uvl); uvl = uvl.reshape(-1, 2)
    vuv = np.zeros((n, 2)); vuv[lv] = uvl

    def texcol(idx):
        u = vuv[idx]
        c_ = tpix[np.clip((u[:, 1] % 1) * th_, 0, th_ - 1).astype(int),
                  np.clip((u[:, 0] % 1) * tw, 0, tw - 1).astype(int), :3]
        l_ = c_.mean(1)
        return np.median(c_[l_ >= np.median(l_)], 0)

    plans = {}
    for side, e in eyes.items():
        F, c, r = e["F"], e["c"], e["r"]
        rim = e["rim"]
        du = dist_polyline(xz[rim], e["U"]); dl = dist_polyline(xz[rim], e["Lo"])
        Lr = (co[rim] - c) @ F.T; ar = np.arctan2(Lr[:, 1], Lr[:, 2])
        ok = (Lr[:, 2] > 0) & (np.abs(ar) < math.radians(80))
        up_r = (du < dl) & ok; lo_r = (du >= dl) & ok
        ua, la = Lr[up_r, 0], Lr[lo_r, 0]
        a_min = max(np.percentile(ua, 0.5), np.percentile(la, 0.5))
        a_max = min(np.percentile(ua, 99.5), np.percentile(la, 99.5))
        Ab = np.linspace(a_min, a_max, 64)
        # Üst/alt ayrımı: zarfların ortası (elle çizilen çizgiye uzaklık yan kenarlarda yanılıyordu).
        # Kırpma açısı ortanca eğrilerden: yanlarda daha az kapanır, kapanış badem biçimli olur.
        pu_env = binned(ua, ar[up_r], Ab, q_=95); pl_env = binned(la, ar[lo_r], Ab, q_=5)
        aok, pok = Lr[ok, 0], ar[ok]
        mid = 0.5 * (np.interp(np.clip(aok, a_min, a_max), Ab, pu_env) + np.interp(np.clip(aok, a_min, a_max), Ab, pl_env))
        up_k = pok > mid
        idx_ok = np.where(ok)[0]
        up_r = np.zeros(len(ar), bool); up_r[idx_ok[up_k]] = True
        lo_r = np.zeros(len(ar), bool); lo_r[idx_ok[~up_k]] = True
        ua, la = Lr[up_r, 0], Lr[lo_r, 0]
        pu_b = binned(ua, ar[up_r], Ab); pl_b = binned(la, ar[lo_r], Ab)
        gap = np.clip(pu_b - pl_b, 0, None)
        gap = np.minimum(gap, np.percentile(gap, 75))
        thb = gap + BLINK_OVER
        pu_hi = pu_env    # açıklığın üst zarfı: kıvrım dinlenmede bunun üstünde
        a_lo, a_hi = a_min, a_max

        def theta(a, Ab=Ab, thb=thb, a_lo=a_lo, a_hi=a_hi):
            out = np.maximum(a_lo - a, a - a_hi)
            return np.interp(np.clip(a, a_lo, a_hi), Ab, thb) * (1 - sstep(0, SIDE_M, out))

        def psi_u(a, Ab=Ab, pu_b=pu_b):
            return np.interp(np.clip(a, Ab[0], Ab[-1]), Ab, pu_b)
        L = (co - c) @ F.T; aall = L[:, 0]; ang = np.arctan2(L[:, 1], L[:, 2])
        phi_m = 0.5 * (psi_u(aall) + np.interp(np.clip(aall, a_min, a_max), Ab, pl_b))
        # gerçek üst kenar köşelerine 3B uzaklık (elle işaretlenen çizgi yerine)
        from mathutils.kdtree import KDTree
        rim_up_all = np.where(rim)[0][up_r]
        upts = co[rim_up_all[ar[up_r] >= psi_u(ua) - 0.12]]          # yalnız üst kenar, yanlar değil
        kd = KDTree(len(upts))
        for k_, p_ in enumerate(upts): kd.insert(Vector(p_), k_)
        kd.balance()
        near = np.where(np.linalg.norm(co - c, axis=1) < r * 2.2)[0]
        d_up = np.full(len(co), np.inf)
        for k_ in near:
            d_up[k_] = kd.find(Vector(co[k_]))[2]
        frontish = np.abs(co[:, 1] - np.median(co[rim, 1])) < 0.02
        s0b = r * 1.012
        # kirpik çıkıntıları koyu: doku parlaklığıyla tanınır, yarıçap sınırına takılmasın
        lum = np.ones(len(co))
        uu_ = vuv[near]
        lum[near] = tpix[np.clip((uu_[:, 1] % 1) * th_, 0, th_ - 1).astype(int),
                         np.clip((uu_[:, 0] % 1) * tw, 0, tw - 1).astype(int), :3].mean(1)
        dark = lum < LASH_LUM
        band = frontish & (L[:, 2] > 0) & (aall >= a_min) & (aall <= a_max) & (ang > phi_m) & (d_up < BAND_W)             & ((np.hypot(L[:, 1], L[:, 2]) - s0b < BAND_RAD) | dark)
        # sütun başına bant üstü rengi
        A = np.linspace(a_min - SIDE_M, a_max + SIDE_M, NA)
        # bandın hemen üstündeki deri (göz farı) rengi; bandın kendisi eyeliner olduğundan koyu
        topm = frontish & (L[:, 2] > 0) & (ang > phi_m) & (d_up > BAND_W + 0.0006) & (d_up < BAND_W + 0.0035)             & (aall >= a_min) & (aall <= a_max)
        cols = []
        for a_ in A:
            m_ = topm & (np.abs(aall - a_) < (A[1] - A[0]) * 2)
            cols.append(texcol(np.where(m_)[0]) if m_.sum() > 3 else np.full(3, np.nan))
        cols = np.array(cols); okc = ~np.isnan(cols[:, 0])
        cols = np.stack([np.interp(A, A[okc], cols[okc, k]) for k in range(3)], 1)
        # tek ton (sütun sütun şerit olmasın): göz farı ile biraz yukarıdaki açık ten karışımı
        skin_m = frontish & (L[:, 2] > 0) & (d_up > BAND_W + 0.006) & (d_up < BAND_W + 0.010)             & (aall >= a_min) & (aall <= a_max)
        shadow_c = np.median(cols[okc], 0)
        skin_c = texcol(np.where(skin_m)[0]) if skin_m.sum() > 10 else shadow_c
        cols = np.repeat((shadow_c * (1 - FOLD_SKIN) + skin_c * FOLD_SKIN)[None], NA, 0) ** 2.2
        log(side, "fold colors shadow", np.round(shadow_c, 3).tolist(), "skin", np.round(skin_c, 3).tolist())
        # bandın üst sınırı (psi), sütun başına
        ptop = np.array([np.percentile(ang[band & (np.abs(aall - a_) < (A[1] - A[0]) * 2)], 90)
                         if (band & (np.abs(aall - a_) < (A[1] - A[0]) * 2)).sum() > 3 else np.nan for a_ in A])
        okp = ~np.isnan(ptop); ptop = np.interp(A, A[okp], ptop[okp])
        e["theta"] = theta
        # bant derisinin taban yarıçapı: s0 + g(a)*(psi - psi_u(a)); kirpikler bunun üstünde çıkıntı.
        # Kapanırken bant göz küresine oturur (taban -> s0), kirpik çıkıntısı korunur.
        s0 = r * 1.012
        psu_b = psi_u(aall[band]); dpsi = ang[band] - psu_b
        rad_b = np.hypot(L[band, 1], L[band, 2])
        gb = []
        for a_ in Ab:
            m2 = (np.abs(aall[band] - a_) < (Ab[1] - Ab[0]) * 3) & (dpsi > 0.04)
            gb.append(np.percentile((rad_b[m2] - s0) / dpsi[m2], 25) if m2.sum() > 5 else np.nan)
        gb = np.array(gb); okg = ~np.isnan(gb)
        gb = np.clip(np.interp(Ab, Ab[okg], gb[okg]), 0, None)
        gb = np.convolve(np.pad(gb, 4, mode="edge"), np.ones(9) / 9, "valid")
        e["base"] = (Ab, gb, s0, psi_u)
        if DEBUG:
            nearv = np.linalg.norm(co - c, axis=1) < r * 2.2
            json.dump({"near": np.c_[aall[nearv], ang[nearv], np.hypot(L[nearv, 1], L[nearv, 2]),
                                     band[nearv], np.minimum(d_up[nearv], 1), lum[nearv], frontish[nearv],
                                     L[nearv, 2]].tolist(),
                       "rim_up": np.c_[ua, ar[up_r]].tolist(), "rim_lo": np.c_[la, ar[lo_r]].tolist(),
                       "Ab": Ab.tolist(), "gb": gb.tolist(), "pu": pu_b.tolist(), "pl": pl_b.tolist(),
                       "s0": s0}, open(os.path.join(OUT, "band_%s.json" % side), "w"))
        plans[side] = dict(band=band, A=A, cols=cols, ptop=ptop,
                           psi_u=np.interp(np.clip(A, a_min, a_max), Ab, pu_hi), a_rng=(a_min, a_max))
        log(side, "band verts", int(band.sum()), "theta max %.1f deg" % math.degrees(thb.max()))

    bm = bmesh.new(); bm.from_mesh(me)
    bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    grp_l = bm.verts.layers.int.new("lidgrp")
    col_l = bm.verts.layers.float_color.new("foldcol")
    fold_mat = bpy.data.materials.new("LidFold"); fold_mat.use_nodes = True
    me.materials.append(fold_mat); fold_idx = len(me.materials) - 1
    fnt = fold_mat.node_tree; fbs = fnt.nodes["Principled BSDF"]
    fat = fnt.nodes.new("ShaderNodeAttribute"); fat.attribute_name = "foldcol"
    fnt.links.new(fat.outputs["Color"], fbs.inputs["Base Color"])
    fbs.inputs["Roughness"].default_value = 0.42
    fbs.inputs["Specular IOR Level"].default_value = 0.4
    bfaces = {side: [f for f in bm.faces if all(pl_["band"][v.index] for v in f.verts)] for side, pl_ in plans.items()}
    for gi, side in enumerate(eyes, start=1):
        ret = bmesh.ops.split(bm, geom=bfaces[side], use_only_faces=True)
        iv = [x for x in ret["geom"] if isinstance(x, bmesh.types.BMVert)]
        for v in iv: v[grp_l] = gi          # ada (gerçek bant); kıvrım köşeleri gi + 10
        log(side, "island faces", len(bfaces[side]), "verts", len(iv))
    for gi, (side, e) in enumerate(eyes.items(), start=1):
        F, c, r = e["F"], e["c"], e["r"]
        P_ = plans[side]; A = P_["A"]
        rs = r * FOLD_R
        th = e["theta"](A)
        grid = []
        for i, a_ in enumerate(A):
            p0 = P_["psi_u"][i] + 0.02
            p1 = max(P_["ptop"][i], p0 + 0.05) + th[i] + FOLD_EXTRA
            row = []
            for j in range(NH):
                t = j / (NH - 1)
                ps = p0 + t * (p1 - p0)
                pw = c + np.array([a_, rs * math.sin(ps), rs * math.cos(ps)]) @ F
                v = bm.verts.new(Vector(pw)); v[grp_l] = gi + 10
                # bant üstünün rengi; derine (yukarı) doğru kararır
                # kapanınca görünen kısım: kirpiğe yakın açık, kıvrıma doğru koyu; köşelere doğru gölge
                a0_, a1_ = P_["a_rng"]
                edge = min(a_ - a0_, a1_ - a_)
                ao = 1 - FOLD_CORNER * (1 - sstep(-SIDE_M, 0.25 * (a1_ - a0_), edge))
                sh = (1.04 - FOLD_DARK * sstep(0.15, 0.85, t)) * ao
                v[col_l] = (*(P_["cols"][i] * sh), 1.0)
                row.append(v)
            grid.append(row)
        nf = []
        for i in range(len(A) - 1):
            for j in range(NH - 1):
                f = bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
                f.material_index = fold_idx; f.smooth = True; nf.append(f)
        f0 = nf[len(nf) // 2]; f0.normal_update()
        if f0.normal.dot(f0.calc_center_median() - Vector(c)) < 0:
            bmesh.ops.reverse_faces(bm, faces=nf)
    bm.to_mesh(me); bm.free(); me.update()

    n = len(me.vertices)
    co = np.empty(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    grp = np.empty(n, np.int32); me.attributes["lidgrp"].data.foreach_get("value", grp)
    me.attributes.remove(me.attributes["lidgrp"])
    face.shape_key_add(name="Basis", from_mix=False)
    for gi, (side, e) in enumerate(eyes.items(), start=1):
        F, c = e["F"], e["c"]
        m_ = (grp == gi) | (grp == gi + 10)
        isl = (grp == gi)[m_]
        L = (co[m_] - c) @ F.T
        tm = e["theta"](L[:, 0])
        Ab_, gb_, s0_, psi_u_ = e["base"]
        g_v = np.interp(L[:, 0], Ab_, gb_); pu_v = psi_u_(L[:, 0])
        psi0 = np.arctan2(L[:, 1], L[:, 2]); rad0 = np.hypot(L[:, 1], L[:, 2])

        def base(ps):
            return s0_ + g_v * np.clip(ps - pu_v, 0, None)

        def rot(k):
            ps = psi0 - tm * k
            rad = np.where(isl, rad0 - base(psi0) + base(ps), rad0)
            return c + np.c_[L[:, 0], rad * np.sin(ps), rad * np.cos(ps)] @ F
        full = rot(1.0); half = rot(0.5)
        k1 = co.copy(); k1[m_] = full
        k2 = co.copy(); k2[m_] = co[m_] + (half - (co[m_] + full) / 2)
        face.shape_key_add(name="eyeBlink" + side, from_mix=False).data.foreach_set("co", k1.ravel())
        face.shape_key_add(name="eyeBlinkArc" + side, from_mix=False).data.foreach_set("co", k2.ravel())
        log(side, "blink verts", int(m_.sum()))
        # göz bakışı: küre anahtarları
        ball = e["ball"]
        bme = ball.data
        if not bme.shape_keys: ball.shape_key_add(name="Basis", from_mix=False)
        bco = np.empty(len(bme.vertices) * 3); bme.vertices.foreach_get("co", bco); bco = bco.reshape(-1, 3)
        e1, e2 = F[0], F[1]
        for nm, axis, sgn in (("Up", e1, -1), ("Down", e1, 1), ("In", e2, 1), ("Out", e2, -1)):
            Rm = np.array(Matrix.Rotation(sgn * LOOK[nm], 3, Vector(axis)))
            k = ball.shape_key_add(name="eyeLook%s%s" % (nm, side), from_mix=False)
            k.data.foreach_set("co", (bco @ Rm.T).ravel())
        info[side] = {"c": e["c"].tolist(), "r": e["r"], "frame": F.tolist(),
                      "open_rim": int(e["rim"].sum()), "blink_axis": F[0].tolist()}
    if catch_mix and saved is not None:
        fmat.node_tree.links.new(saved, catch_mix.inputs["Factor"])

    # ---------------------------------------------------------------- kornea + parlamalar
    for side, e in eyes.items():
        corn = make_sphere("Cornea" + side, e["c"], e["r"] * 1.004, seg=48, ring=32)
        m = bpy.data.materials.new("Cornea" + side); m.use_nodes = True
        nt = m.node_tree; N = nt.nodes.new; L = nt.links.new
        for nd in list(nt.nodes):
            if nd.type != "OUTPUT_MATERIAL": nt.nodes.remove(nd)
        out = next(nd for nd in nt.nodes if nd.type == "OUTPUT_MATERIAL")
        tc = N("ShaderNodeTexCoord")
        mask = None
        for (dx, dz), rad in CATCH:
            # parlama noktası: iris merkezinden (dx, dz) ötede, küre ön yüzünde (nesne uzayı)
            px_, pz_ = e["iris"][0] + dx - e["c"][0], e["iris"][1] + dz - e["c"][2]
            rr = e["r"] * 1.004
            py_ = -math.sqrt(max(rr * rr - px_ * px_ - pz_ * pz_, 1e-8))
            dv = N("ShaderNodeVectorMath"); dv.operation = "DISTANCE"
            dv.inputs[1].default_value = (px_, py_, pz_)
            L(tc.outputs["Object"], dv.inputs[0])
            mr = N("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = rad
            mr.inputs["From Max"].default_value = rad * 0.75
            L(dv.outputs["Value"], mr.inputs["Value"])
            if mask is None:
                mask = mr.outputs["Result"]
            else:
                mx = N("ShaderNodeMath"); mx.operation = "MAXIMUM"
                L(mask, mx.inputs[0]); L(mr.outputs["Result"], mx.inputs[1]); mask = mx.outputs[0]
        tr = N("ShaderNodeBsdfTransparent")
        em = N("ShaderNodeEmission"); em.inputs["Strength"].default_value = 2.5
        mix = N("ShaderNodeMixShader")
        L(mask, mix.inputs["Fac"]); L(tr.outputs[0], mix.inputs[1]); L(em.outputs[0], mix.inputs[2])
        L(mix.outputs[0], out.inputs["Surface"])
        corn.data.materials.append(m)
        corn.visible_shadow = False
        # kornea yalnız ön yarı: arka yarıyı sil
        bm = bmesh.new(); bm.from_mesh(corn.data)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.y > 0.2 * e["r"]], context="VERTS")
        bm.to_mesh(corn.data); bm.free()

    # yüzdeki eski yapay parlama + kaplama maskeleri artık gerekmiyor (açıklık kesildi)
    for o in list(bpy.data.objects):
        if o.type == "CAMERA" or o.name.startswith("REF_"):
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=DST)
    json.dump(info, open(os.path.join(OUT, "face_rig_v2.json"), "w"), indent=1)
    log("OK", DST)


try:
    main()
except Exception:
    log(traceback.format_exc())
