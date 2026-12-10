"""mh_wrap.blend -> mh_dress.blend: HY göz küreleri/korneaları, HY boyasının MH derisine pişirilmesi.
Log: tools/avatar/out/mh_dress.log"""
import bpy, json, math, os, traceback
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, "..", "out"))
LOG = os.path.join(OUT, "mh_dress.log")
TEX = 4096


def log(*a):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(" ".join(str(x) for x in a) + "\n")


def eye_texture(w, h, iris_deg=35.0, pupil_deg=13.0):
    """UV küre dokusu: u boylam, v enlem; v=1 kutbu öne bakar."""
    u, v = np.meshgrid((np.arange(w) + 0.5) / w, (np.arange(h) + 0.5) / h)
    a = np.degrees((1 - v) * np.pi); t = a / iris_deg; phi = u * 2 * np.pi
    rng = np.random.default_rng(3)
    stri = np.zeros_like(u)
    for k, amp in ((23, .5), (41, .3), (67, .2)):
        stri += amp * np.sin(k * phi + rng.uniform(0, 6.3) + 3 * np.sin(5 * phi)) * np.sin(np.pi * np.clip(t, 0, 1))
    def ss(e0, e1, x):
        q = np.clip((x - e0) / (e1 - e0), 0, 1); return q * q * (3 - 2 * q)
    inner = np.array([0.48, 0.28, 0.14]); outer = np.array([0.24, 0.12, 0.06])
    iris = inner + (outer - inner) * ss(0.35, 0.95, t)[..., None]
    iris *= (1 + 0.12 * stri)[..., None]
    iris = iris * (1 - 0.75 * ss(0.82, 1.0, t))[..., None]                     # koyu limbus
    scl = np.array([0.93, 0.91, 0.89]) * (1 - 0.18 * ss(45, 85, a))[..., None]  # kenara doğru gölge
    col = np.where((t < 1.0)[..., None], iris, scl)
    col = col * (1 - ss(1.0, 1.06, t))[..., None] + col * 0  # (yumuşak geçiş aşağıda)
    edge = ss(0.97, 1.05, t)[..., None]
    col = iris * (1 - edge) + scl * edge
    pup = ss(pupil_deg / iris_deg + 0.03, pupil_deg / iris_deg - 0.03, t)[..., None]
    col = col * (1 - pup) + np.array([0.02, 0.015, 0.012]) * pup
    return np.dstack([np.clip(col, 0, 1), np.ones((h, w))]).astype(np.float32)


def main():
    open(LOG, "w").close()
    bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "mh_wrap.blend"))
    sc = bpy.context.scene
    Sv = np.load(os.path.join(OUT, "mh_fit_out.npz"))["S"]
    s, R, t = Sv[0], Sv[1:10].reshape(3, 3), Sv[10:13]
    T = np.eye(4); T[:3, :3] = s * R; T[:3, 3] = t; T = Matrix(T.tolist())
    names = ["EyeLeft", "EyeRight", "CorneaLeft", "CorneaRight"]
    with bpy.data.libraries.load(os.path.join(OUT, "hy3_face.blend"), link=False) as (src, dst):
        dst.objects = names
    fo = np.load(os.path.join(OUT, "mh_fit_out.npz"))
    EY = json.load(open(os.path.join(OUT, "eyes_mh.json")))

    def basis(F):
        f = np.array(F[2], float); f /= np.linalg.norm(f)
        u = np.array(F[1], float); u -= f * (u @ f); u /= np.linalg.norm(u)
        return np.c_[np.cross(u, f), u, f]
    # sağ göz: kendi irisi korunur, sol gözün aynası konuma/boya taşınır
    cs, cn = np.array(EY["Right_src"]["c"]), np.array(EY["Right"]["c"])
    Rot = basis(EY["Right"]["frame"]) @ basis(EY["Right_src"]["frame"]).T
    k = EY["Right"]["r"] / EY["Right_src"]["r"]
    A = np.eye(4); A[:3, :3] = k * Rot; A[:3, 3] = cn - k * Rot @ cs
    for ob in dst.objects:
        sc.collection.objects.link(ob); ob.matrix_basis = T @ ob.matrix_basis
        side = "Left" if ob.name.endswith("Left") else "Right"
        if side == "Right":
            ob.matrix_basis = Matrix(A.tolist()) @ ob.matrix_basis
        ob.matrix_basis = Matrix.Translation(tuple(fo["eye_off_" + side])) @ ob.matrix_basis
    # gözleri ileri baktır: kutup (-Y yerel) dünya -Y'ye, burna doğru 2° yakınsama
    for side in ("Left", "Right"):
        eo = bpy.data.objects["Eye" + side]; co_ = bpy.data.objects["Cornea" + side]
        bpy.context.view_layer.update()
        mw = eo.matrix_world
        cen = sum((mw @ v.co for v in eo.data.vertices), Vector()) / len(eo.data.vertices)
        pole = (mw.to_3x3() @ Vector((0, -1, 0))).normalized()
        sg = -1 if side == "Left" else 1                      # sol göz +X'te: burun -X yönünde
        tgt = Vector((sg * math.sin(math.radians(2)), -1, 0)).normalized()
        Rq = pole.rotation_difference(tgt).to_matrix().to_4x4()
        M = Matrix.Translation(cen) @ Rq @ Matrix.Translation(-cen)
        for ob in (eo, co_): ob.matrix_basis = M @ ob.matrix_basis
        log(side, "eye pole was", [round(x, 3) for x in pole], "turned %.1f deg" % math.degrees(pole.angle(tgt)))
    # temiz prosedürel göz dokusu (HY'den pişen kapak boyası yerine); iris ön kutupta (v=1) ortalı
    for side in ("Left", "Right"):
        eo = bpy.data.objects["Eye" + side]
        eim = next(nd.image for nd in eo.data.materials[0].node_tree.nodes if nd.type == "TEX_IMAGE")
        eim.pixels.foreach_set(eye_texture(*eim.size).ravel()); eim.pack()
    for o in list(bpy.data.objects):
        if o.type == "MESH" and o.name.endswith(".low-poly"):
            bpy.data.objects.remove(o)
    body = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith(".body"))
    hy = bpy.data.objects["HY3"]
    # deri malzemesi + pişirme görüntüsü
    img = bpy.data.images.new("MHSkin", TEX, TEX); img.colorspace_settings.name = "sRGB"
    m = bpy.data.materials.new("MHSkin"); m.use_nodes = True
    nt = m.node_tree; bs = nt.nodes["Principled BSDF"]
    tx = nt.nodes.new("ShaderNodeTexImage"); tx.image = img
    nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.45
    bs.inputs["Subsurface Weight"].default_value = 0.15
    bs.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.2)
    bs.inputs["Subsurface Scale"].default_value = 0.01
    body.data.materials.clear(); body.data.materials.append(m)
    nt.nodes.active = tx
    log("body uv", [u.name for u in body.data.uv_layers])
    sc.render.engine = "CYCLES"; sc.cycles.samples = 4
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"; prefs.get_devices()
        for d in prefs.devices: d.use = d.type == "OPTIX"
        sc.cycles.device = "GPU"
    except Exception as e:
        log("gpu", e)
    for o in bpy.data.objects: o.select_set(False)
    hy.select_set(True); body.select_set(True); bpy.context.view_layer.objects.active = body
    bk = sc.render.bake
    bk.use_selected_to_active = True; bk.cage_extrusion = 0.006; bk.max_ray_distance = 0.014; bk.margin = 8
    bk.use_pass_direct = False; bk.use_pass_indirect = False; bk.use_pass_color = True
    bpy.ops.object.bake(type="DIFFUSE")
    W_ = TEX * TEX * 4
    base = np.empty(W_, np.float32); img.pixels.foreach_get(base)
    # aynalı HY ile ikinci pişirme (üst yüz sağ yarısı)
    xm, zc = EY["x_mid"], EY["z_cut"]
    Mx = Matrix(((-1, 0, 0, 2 * xm), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))
    hym = hy.copy(); sc.collection.objects.link(hym); hym.matrix_world = Mx @ hy.matrix_world
    hy.select_set(False); hym.select_set(True); body.select_set(True); bpy.context.view_layer.objects.active = body
    bpy.ops.object.bake(type="DIFFUSE")
    mirp = np.empty(W_, np.float32); img.pixels.foreach_get(mirp)
    # maske: gövde köşe rengi (x < x_mid ve z > z_cut, yumuşak kenar) -> EMIT pişirme
    me = body.data; n = len(me.vertices); Mw = np.array(body.matrix_world)
    co = np.empty(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3) @ Mw[:3, :3].T + Mw[:3, 3]
    def ss(e0, e1, x):
        t_ = np.clip((x - e0) / (e1 - e0), 0, 1); return t_ * t_ * (3 - 2 * t_)
    mk = ss(xm + 0.004, xm - 0.004, co[:, 0]) * ss(zc - 0.004, zc + 0.006, co[:, 2])
    ca = me.color_attributes.new("mirmask", "FLOAT_COLOR", "POINT")
    ca.data.foreach_set("color", np.c_[mk, mk, mk, np.ones(n)].astype(np.float32).ravel())
    mm = bpy.data.materials.new("MaskTmp"); mm.use_nodes = True; mt = mm.node_tree
    for nd in list(mt.nodes):
        if nd.type != "OUTPUT_MATERIAL": mt.nodes.remove(nd)
    at = mt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "mirmask"
    em = mt.nodes.new("ShaderNodeEmission"); mt.links.new(at.outputs["Color"], em.inputs["Color"])
    mt.links.new(em.outputs[0], mt.nodes["Material Output"].inputs["Surface"])
    mtx = mt.nodes.new("ShaderNodeTexImage"); mimg = bpy.data.images.new("Mask", TEX, TEX, float_buffer=True); mtx.image = mimg
    mimg.colorspace_settings.name = "Non-Color"; mt.nodes.active = mtx
    me.materials.clear(); me.materials.append(mm)
    for o in bpy.data.objects: o.select_set(False)
    body.select_set(True); bk.use_selected_to_active = False
    bpy.ops.object.bake(type="EMIT")
    msk = np.empty(W_, np.float32); mimg.pixels.foreach_get(msk)
    a_ = msk.reshape(-1, 4)[:, :1]
    out = base.reshape(-1, 4) * (1 - a_) + mirp.reshape(-1, 4) * a_
    img.pixels.foreach_set(out.ravel())
    me.materials.clear(); me.materials.append(m); me.color_attributes.remove(me.color_attributes["mirmask"])
    bpy.data.objects.remove(hym)
    log("mirror composite, mask mean %.3f" % float(a_.mean()))
    # pişmemiş (siyah) texel'ler -> ten rengi
    px = np.empty(W_, np.float32); img.pixels.foreach_get(px); px = px.reshape(-1, 4)
    blk = px[:, :3].max(1) < 0.03
    skin = np.median(px[(~blk) & (px[:, 0] > px[:, 2]) & (px[:, 0] > 0.4)][:, :3], axis=0)
    px[blk, :3] = skin; img.pixels.foreach_set(px.ravel())
    log("filled %d black texels with" % int(blk.sum()), skin.round(3).tolist())
    img.filepath_raw = os.path.join(OUT, "mh_skin.png"); img.file_format = "PNG"; img.save()
    # texel başına dünya konumu (mh_eyetex.py göz çevresini temizlemek için kullanır)
    pm = bpy.data.materials.new("PosTmp"); pm.use_nodes = True; pt = pm.node_tree
    for nd in list(pt.nodes):
        if nd.type != "OUTPUT_MATERIAL": pt.nodes.remove(nd)
    ge = pt.nodes.new("ShaderNodeNewGeometry"); va = pt.nodes.new("ShaderNodeVectorMath"); va.operation = "ADD"
    va.inputs[1].default_value = (2.0, 2.0, 2.0)
    em2 = pt.nodes.new("ShaderNodeEmission")
    pt.links.new(ge.outputs["Position"], va.inputs[0]); pt.links.new(va.outputs[0], em2.inputs["Color"])
    pt.links.new(em2.outputs[0], pt.nodes["Material Output"].inputs["Surface"])
    ptx = pt.nodes.new("ShaderNodeTexImage"); pimg = bpy.data.images.new("Pos", TEX, TEX, float_buffer=True)
    pimg.colorspace_settings.name = "Non-Color"; ptx.image = pimg; pt.nodes.active = ptx
    me.materials.clear(); me.materials.append(pm)
    for o in bpy.data.objects: o.select_set(False)
    body.select_set(True); bpy.context.view_layer.objects.active = body; bk.use_selected_to_active = False
    bk.margin = 2
    bpy.ops.object.bake(type="EMIT")
    pp = np.empty(W_, np.float32); pimg.pixels.foreach_get(pp); pp = pp.reshape(TEX, TEX, 4)[:, :, :3]
    np.save(os.path.join(OUT, "mh_texpos.npy"), np.where(pp.sum(-1, keepdims=True) > 0.5, pp - 2.0, np.nan).astype(np.float32))
    me.materials.clear(); me.materials.append(m); bpy.data.images.remove(pimg)
    # son doku dosyadan okunur (mh_eyetex.py üzerine yazar)
    fin = os.path.join(OUT, "mh_skin_final.png")
    import shutil
    if not os.path.exists(fin): shutil.copy(os.path.join(OUT, "mh_skin.png"), fin)
    img.source = "FILE"; img.filepath = fin; img.reload()
    log("baked")
    # ---- HY kabuğu: MH yüzünün örttüğü HY köşelerini sil -> saç/kulak/boyun/giysi HY'den kalır
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    bmw = body.matrix_world
    bvh = BVHTree.FromObject(body, dg)
    sh = hy.copy(); sh.data = hy.data.copy(); sh.name = "HYShell"; sc.collection.objects.link(sh)
    hm = sh.data; hw = np.array(sh.matrix_world); bwi = np.array(bmw.inverted())
    nv = len(hm.vertices); hc = np.empty(nv * 3); hm.vertices.foreach_get("co", hc); hc = hc.reshape(-1, 3)
    hwc = hc @ hw[:3, :3].T + hw[:3, 3]; loc = hwc @ bwi[:3, :3].T + bwi[:3, 3]
    kill = np.zeros(nv, bool); sbw = float(np.cbrt(abs(np.linalg.det(np.array(bmw)[:3, :3]))))
    # MH yüz maskesi: uydurmada kullanılan HY ten noktalarına (simetrik) 3 mm yakın gövde köşeleri
    from mathutils.kdtree import KDTree
    FI = np.load(os.path.join(OUT, "mh_fit_in.npz")); skp = FI["hy"]
    kds = KDTree(len(skp))
    for i, p in enumerate(skp): kds.insert(p, i)
    kds.balance()
    bco = np.empty(len(body.data.vertices) * 3); body.data.vertices.foreach_get("co", bco)
    Bw = np.array(bmw); bco = bco.reshape(-1, 3) @ Bw[:3, :3].T + Bw[:3, 3]
    face = np.array([kds.find(p)[2] < 0.003 for p in bco])
    polys = body.data.polygons
    pv = np.empty(len(body.data.loops), np.int64); body.data.polygons.foreach_get("vertices", pv) if False else None
    tri_face = {}
    for i in range(nv):
        r = bvh.find_nearest(loc[i], 0.008 / sbw)
        if r[0] is None: continue
        d = r[3] * sbw
        if d < 0.0025: kill[i] = True; continue
        vs = polys[r[2]].vertices
        if any(face[v] for v in vs): kill[i] = True
    # göz bölgesindeki HY parçaları (boyalı kapak/göz) da gider
    for sd in ("Left", "Right"):
        ce = np.array(EY[sd]["c"]); rr = EY[sd]["r"]
        kill |= (np.linalg.norm(hwc - ce, axis=1) < 1.9 * rr) & (hwc[:, 1] < ce[1] + 0.3 * rr)
    import bmesh as _bm
    bm = _bm.new(); bm.from_mesh(hm); bm.verts.ensure_lookup_table()
    _bm.ops.delete(bm, geom=[bm.verts[i] for i in np.where(kill)[0]], context="VERTS")
    bm.to_mesh(hm); bm.free()
    log("HYShell removed %d of %d verts" % (int(kill.sum()), nv))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "mh_dress.blend"))
    log("OK")


try:
    main()
except Exception:
    log(traceback.format_exc())
