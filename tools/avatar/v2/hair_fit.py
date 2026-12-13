"""Hunyuan saçını (hair_seg.py etiketleri) avatara oturtur -> out/hair.glb (iskelet + 'Hair').

1. 3B yüz noktaları (MediaPipe, iki önden render) ile benzerlik hizalaması (ölçek+dönme+öteleme, kırpılmış Umeyama).
2. Boyun altı: avatarın omuz genişliği/gövde derinliği Hunyuan'dakinden dar (kafa 1.3 büyütüldü); saç bu orana daraltılır.
3. Uzunluk: saç ucu Spine1 hizasının (göğüs altı) altına inene kadar omuz altı bölge dikey uzatılır.
4. Çarpışma: Body + giysilerin içinde ya da CLEAR'dan yakın köşeler yüzeyin dışına itilir (tişörtün içine girmez).
5. Renk: önden görünen köşelere çizimden renk (sıcak kahveye kıstırılır), gizli köşelere kökten uca kahve geçişi (COLOR_0).
6. Ağırlık: Body+giysilerden aktarılır, yalnız baş/boyun/omurga/omuz kemikleri kalır; çene üstü tamamen Head.

Çalıştırma: blender -b -P tools/avatar/v2/hair_fit.py -- <avatar.glb>
"""
import bpy, bmesh, json, math, os, sys, traceback
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, "..", "out"))
LOG = os.path.join(OUT, "hair_fit.log")
CLEAR = 0.005          # saç ile gövde/giysi arası en az boşluk (m)
MIN_ISLAND = 150       # bundan az köşeli kopuk saç parçaları silinir
TARGET_FACES = 90000
ALLOWED = ("Head", "Neck", "Spine2", "Spine1", "Spine", "LeftShoulder", "RightShoulder")
HAIR_ROOT = np.array([0.045, 0.022, 0.011]); HAIR_TIP = np.array([0.15, 0.08, 0.035])   # doğrusal renk (koyu kahve -> karamel uç)


def log(*a):
    with open(LOG, "a", encoding="utf-8") as f: f.write(" ".join(str(x) for x in a) + "\n")


def ss(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t)


def lm3d(L, cam, bvh, res):
    P = np.full((len(L), 3), np.nan)
    for i, (px, py) in enumerate(L):
        x = cam["cx"] + (px / res - 0.5) * cam["size"]; z = cam["cz"] + (0.5 - py / res) * cam["size"]
        hit = bvh.ray_cast(Vector((x, -50, z)), Vector((0, 1, 0)))
        if hit[0] is not None: P[i] = hit[0]
    return P


def umeyama(A, B):
    ma, mb = A.mean(0), B.mean(0); a, b = A - ma, B - mb
    U, S, Vt = np.linalg.svd(b.T @ a / len(A))
    d = np.sign(np.linalg.det(U @ Vt)); D = np.diag([1, 1, d])
    R = U @ D @ Vt; s = np.trace(np.diag(S) @ D) / (a ** 2).sum(1).mean()
    return s, R, mb - s * R @ ma


def main():
    open(LOG, "w").close()
    glb = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
    SRC = os.environ.get("HAIR_SRC", "wig")      # wig: saç-yalnız Hunyuan çıktısı (önerilen); hair: büstten ayrılan saç
    bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "hair_seg.blend" if SRC == "hair" else SRC + "_hy.blend"))
    sc = bpy.context.scene
    for o in list(sc.objects):
        if o.name != "HY": bpy.data.objects.remove(o)
    hy = bpy.data.objects["HY"]; me = hy.data
    n = len(me.vertices)
    lab = np.load(os.path.join(OUT, "hair_labels.npy")) if SRC == "hair" else np.zeros(n, np.int8)
    co = np.empty(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    nor = np.empty(n * 3); me.vertices.foreach_get("normal", nor); nor = nor.reshape(-1, 3)
    bvh_h = BVHTree.FromObject(hy, bpy.context.evaluated_depsgraph_get())
    camH = json.load(open(os.path.join(OUT, SRC + "_front.json")))
    LH = lm3d(np.load(os.path.join(OUT, SRC + "_lm_render.npy")), camH, bvh_h, camH["res"])
    # çizimden renk (önden görünen köşeler)
    img = bpy.data.images.load(os.path.join(OUT, "hair_ref_aligned.png"))
    W, H = img.size; px = np.array(img.pixels[:], np.float32).reshape(H, W, 4)[::-1, :, :3]
    u = ((co[:, 0] - camH["cx"]) / camH["size"] + 0.5) * W; v = (0.5 - (co[:, 2] - camH["cz"]) / camH["size"]) * H
    ymin = co[:, 1].min() - 1
    refc = np.full((n, 3), np.nan)
    for i in (np.nonzero((lab == 0) & (nor[:, 1] < 0.2))[0] if SRC == "hair" else []):   # peruk: çizimle tutamlar örtüşmez
        x, y = int(u[i]), int(v[i])
        if not (0 <= x < W and 0 <= y < H): continue
        hit = bvh_h.ray_cast(Vector((co[i, 0], ymin, co[i, 2])), Vector((0, 1, 0)))
        if hit[0] is not None and (hit[0] - Vector(co[i])).length < 0.006: refc[i] = px[y, x]
    hy_objs = set(bpy.data.objects)

    # ---- avatar
    bpy.ops.import_scene.gltf(filepath=glb)
    arm = next(o for o in sc.objects if o.type == "ARMATURE"); arm.data.pose_position = "REST"
    for o in sc.objects:
        if o.type == "MESH" and o.data.shape_keys:
            for kb in o.data.shape_keys.key_blocks: kb.value = 0
    bpy.context.view_layer.update()
    old_hair = sc.objects.get("Hair")
    if old_hair: bpy.data.objects.remove(old_hair)
    dg = bpy.context.evaluated_depsgraph_get()
    body = sc.objects["Body"]
    bvh_b = BVHTree.FromObject(body, dg)
    camA = json.load(open(os.path.join(OUT, "hair_av_front.json")))
    LA = lm3d(np.load(os.path.join(OUT, "hair_lm_avatar.npy")), camA, bvh_b, camA["res"])
    ok = ~np.isnan(LH).any(1) & ~np.isnan(LA).any(1)
    idx = np.nonzero(ok)[0]
    for it in range(4):
        s, R, t = umeyama(LH[idx], LA[idx])
        r = np.linalg.norm((LH[ok] @ R.T) * s + t - LA[ok], axis=1)
        idx = np.nonzero(ok)[0][r < max(np.median(r) * 2.0, 0.002)]
    log("align scale", round(s, 5), "points", len(idx), "/", int(ok.sum()), "residual median mm", round(float(np.median(r)) * 1000, 2))
    # Hunyuan'da baş çizimdeki gibi eğik, gövde dik: çene üstü baş dönüşümü, çene altında dönmesiz gövde dönüşümüne
    # yumuşak geçiş (saç yerçekimiyle dik düşer). İki dönüşüm çenede çakışır.
    eul = __import__("mathutils").Matrix(R.tolist()).to_euler()
    log("head rot deg", [round(math.degrees(a_), 1) for a_ in eul])
    chinH = LH[152]; faceH = float(np.linalg.norm(LH[10] - LH[152]))
    Xh = (co @ R.T) * s + t
    tb = (chinH @ R.T) * s + t - s * chinH
    Xb = co * s + tb
    wb = ss(chinH[2] - 0.02 * faceH, chinH[2] - 0.6 * faceH, co[:, 2])[:, None]    # 0 çene, 1 omuz altı
    X = Xh * (1 - wb) + Xb * wb

    # ---- avatar ölçüleri
    bp = lambda b: arm.matrix_world @ arm.data.bones[b].head_local
    z_chin = float(LA[152, 2]); sh_z = float((bp("LeftArm").z + bp("RightArm").z) / 2)
    av_half = float(abs(bp("LeftArm").x - bp("RightArm").x) / 2)
    sp2 = bp("Spine2"); sp1 = bp("Spine1")
    xc, yc = float(sp2.x), float(sp2.y)
    nonhair = X[lab != 0]
    if SRC == "hair":
        band = nonhair[np.abs(nonhair[:, 2] - sh_z) < 0.015]
        hy_half = float((band[:, 0].max() - band[:, 0].min()) / 2) if len(band) > 20 else av_half
        kx = min(1.0, av_half / hy_half)
    else:   # peruk: omuz hizasında saçın dış kenarı omuzun 3.5 cm dışına
        band = X[np.abs(X[:, 2] - sh_z) < 0.015]
        hy_half = float(np.percentile(np.abs(band[:, 0] - xc), 98))
        kx = min(1.0, (av_half + 0.035) / hy_half)
    # derinlik: göğüs hizasında Hunyuan gövdesi vs avatar (Body+tişört)
    clothes = [o for o in sc.objects if o.type == "MESH" and o.name.startswith("Cloth_")]
    av_pts = []
    for o in [body] + clothes:
        e = o.evaluated_get(dg); m_ = e.to_mesh()
        a = np.empty(len(m_.vertices) * 3); m_.vertices.foreach_get("co", a); a = a.reshape(-1, 3)
        M = np.array(o.matrix_world); av_pts.append(a @ M[:3, :3].T + M[:3, 3]); e.to_mesh_clear()
    av_pts = np.concatenate(av_pts)
    zc_ = sh_z - 0.08
    ab = av_pts[(np.abs(av_pts[:, 2] - zc_) < 0.01) & (np.abs(av_pts[:, 0] - xc) < av_half * 0.6)]
    hb = nonhair[(np.abs(nonhair[:, 2] - zc_) < 0.01) & (np.abs(nonhair[:, 0] - xc) < hy_half * 0.6)]
    if SRC == "hair":
        ky = min(1.0, float(np.ptp(ab[:, 1]) / np.ptp(hb[:, 1]))) if len(ab) > 10 and len(hb) > 10 else kx
    else:
        hb = X[np.abs(X[:, 2] - zc_) < 0.01]
        ky = min(1.0, float((np.ptp(ab[:, 1]) + 0.07) / np.ptp(hb[:, 1]))) if len(hb) > 10 else kx
    log("z_chin", round(z_chin, 3), "shoulder z", round(sh_z, 3), "half av/hy", round(av_half, 3), round(hy_half, 3), "kx", round(kx, 3), "ky", round(ky, 3))

    # ---- boyun altı daraltma
    tw = ss(z_chin, sh_z, X[:, 2])                    # çene 0 -> omuz 1
    X[:, 0] = xc + (X[:, 0] - xc) * (1 + (kx - 1) * tw)
    X[:, 1] = yc + (X[:, 1] - yc) * (1 + (ky - 1) * tw)
    # ---- uzunluk: uçlar Spine1'in 4 cm altına
    target = float(sp1.z) - 0.04; zmin = float(X[:, 2].min())
    if zmin > target:
        k = (sh_z - target) / (sh_z - zmin)
        low = X[:, 2] < sh_z
        X[low, 2] = sh_z - (sh_z - X[low, 2]) * k
        log("lengthen x", round(k, 3), "tip z", round(zmin, 3), "->", round(float(X[:, 2].min()), 3))
    # ---- çarpışma yapısı: Body + giysiler
    bmc = bmesh.new()
    for o in [body] + clothes:
        e = o.evaluated_get(dg); m_ = e.to_mesh(); t_ = bmesh.new(); t_.from_mesh(m_); t_.transform(o.matrix_world)
        tmp = bpy.data.meshes.new("tmp"); t_.to_mesh(tmp); bmc.from_mesh(tmp); bpy.data.meshes.remove(tmp); t_.free(); e.to_mesh_clear()
    bvh_c = BVHTree.FromBMesh(bmc)
    # ---- peruk: manken yüzü/boynu ve tepe çıkıntıları silinir
    dele = np.zeros(n, bool)
    if SRC != "hair":
        dist = np.full(n, 9.0)
        for i in range(n):
            q, nq, _, d = bvh_c.find_nearest(Vector(X[i]), 0.03)
            if q is None: continue
            dist[i] = d
            if (Vector(X[i]) - q).dot(nq) < 0.006: dele[i] = True
        inner = dele.copy(); dele[:] = False             # kafa derisindeki saç silinmez, sonra dışarı itilir
        y_ear = float((LA[234, 1] + LA[454, 1]) / 2)
        fx0, fx1 = np.nanmin(LA[:, 0]), np.nanmax(LA[:, 0]); fz0, fz1 = np.nanmin(LA[:, 2]), np.nanmax(LA[:, 2])
        dele |= (X[:, 0] > fx0) & (X[:, 0] < fx1) & (X[:, 2] > fz0) & (X[:, 2] < float(min(LA[105, 2], LA[334, 2]))) & (X[:, 1] < y_ear) & (dist < 0.025)   # kaş altı: alın saçı kalır
        dele |= inner & (X[:, 2] < float(min(LA[105, 2], LA[334, 2]))) & (X[:, 1] < y_ear)   # manken yüzü (avatar yüzünün içinde)
        dele |= inner & (X[:, 2] < z_chin)                                                     # manken boynu
        # alın ve şakak: saç çizgisinin (yüz noktası 10) altında, kulak önünde, avatar yüzüne 1.5 cm'den yakın manken yüzeyi
        z_hl = float(LA[10, 2]) - 0.004
        dele |= (X[:, 2] < z_hl) & (X[:, 1] < y_ear) & (dist < 0.015) & (np.abs(X[:, 0] - float(LA[1, 0])) < 0.5 * (fx1 - fx0) + 0.01)
        dele |= (X[:, 2] < z_hl + 0.016) & (X[:, 1] < y_ear) & (dist < 0.022) & (np.abs(X[:, 0] - float(LA[1, 0])) < 0.3 * (fx1 - fx0))
        nk = arm.matrix_world @ arm.data.bones["Neck"].head_local
        dele |= (X[:, 2] < z_chin) & (X[:, 2] > sh_z - 0.03) & (np.abs(X[:, 0] - nk.x) < 0.065) & (X[:, 1] < nk.y + 0.01)
        head_top = float(av_pts[:, 2].max())
        log("wig removed (face/neck/top)", int(dele.sum()), "of", n, "head top", round(head_top, 3))

    # tepe hacmi: alın üstü orantılı bastırılır, en üstte yumuşak tavan (Hunyuan tepe kabarığı/çıkıntıları)
    if SRC != "hair":
        zr = float(LA[10, 2]) - 0.03                      # alın ortası: altı değişmez
        ztop_t = float(av_pts[:, 2].max()) + 0.02         # saç tepesi hedefi (kafa + 2 cm)
        mid = (X[:, 2] > zr) & (np.abs(X[:, 0] - float(LA[1, 0])) < 0.02)   # orta şerit (yan çıkıntılar sayılmaz)
        zq = float(np.percentile(X[mid, 2], 99.5))
        if zq > ztop_t:
            hi = X[:, 2] > zr
            X[hi, 2] = zr + (X[hi, 2] - zr) * (ztop_t - zr) / (zq - zr)
        # kalan çıkıntılar: tepe merkezli küre kubbe (R 11 cm) üstü yumuşakça kubbeye
        mxy = X[mid & (X[:, 2] > ztop_t - 0.01)][:, :2].mean(0) if (mid & (X[:, 2] > ztop_t - 0.01)).any() else np.array([LA[1, 0], LA[1, 1] + 0.08])
        r2 = ((X[:, :2] - mxy) ** 2).sum(1)
        dome = ztop_t - r2 / (2 * 0.11)
        hi = X[:, 2] > dome
        X[hi, 2] = dome[hi] + 0.004 * np.tanh((X[hi, 2] - dome[hi]) / 0.004)
        log("crown squash", round((ztop_t - zr) / (zq - zr), 3))
    # ---- saç meshi
    bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
    for i, vv in enumerate(bm.verts): vv.co = Vector(X[i])
    bm.verts.layers.int.new("src"); src_l = bm.verts.layers.int["src"]
    for i, vv in enumerate(bm.verts): vv[src_l] = i
    bmesh.ops.delete(bm, geom=[vv for vv in bm.verts if lab[vv.index] != 0 or dele[vv.index]], context="VERTS")
    # tepe çıkıntıları: kafa tepesinin 2 cm üstündeki, yatayda 3 cm'den dar bağlı parçalar (Hunyuan girdisindeki kalıntılardan)
    if SRC != "hair":
        bm.verts.ensure_lookup_table()
        stub = []
        for dz in (0.01, 0.013, 0.016, 0.019, 0.022):
          ztop = float(av_pts[:, 2].max()) + dz
          up = {v.index for v in bm.verts if v.co.z > ztop}; seen = set()
          for i0 in up:
            if i0 in seen: continue
            comp = [bm.verts[i0]]; seen.add(i0); k = 0
            while k < len(comp):
                for e in comp[k].link_edges:
                    w = e.other_vert(comp[k])
                    if w.index in up and w.index not in seen: seen.add(w.index); comp.append(w)
                k += 1
            xs_ = [v.co.x for v in comp]; ys_ = [v.co.y for v in comp]
            if max(max(xs_) - min(xs_), max(ys_) - min(ys_)) < 0.035: stub += comp
        stub = list({v.index: v for v in stub}.values())
        bmesh.ops.delete(bm, geom=stub, context="VERTS")
        log("top stubs removed verts", len(stub))
    # kopuk küçük parçalar
    bm.verts.ensure_lookup_table(); seen = set(); small = []
    for v0 in bm.verts:
        if v0.index in seen: continue
        comp = [v0]; seen.add(v0.index); k = 0
        while k < len(comp):
            for e in comp[k].link_edges:
                w = e.other_vert(comp[k])
                if w.index not in seen: seen.add(w.index); comp.append(w)
            k += 1
        if len(comp) < MIN_ISLAND: small += comp
    bmesh.ops.delete(bm, geom=small, context="VERTS")
    hm = bpy.data.meshes.new("Hair"); bm.to_mesh(hm); bm.free()
    hair = bpy.data.objects.new("Hair", hm); sc.collection.objects.link(hair)
    log("hair verts", len(hm.vertices), "small removed", len(small))
    P = np.empty(len(hm.vertices) * 3); hm.vertices.foreach_get("co", P); P = P.reshape(-1, 3)
    sidx = np.empty(len(hm.vertices), np.int32); hm.attributes["src"].data.foreach_get("value", sidx)

    # itme alanı: içeri giren köşelerin itmesi mesh boyunca yayılır, tutam yassılaşmadan bütün olarak öne kayar
    nvh = len(P)
    ed0 = np.empty(len(hm.edges) * 2, np.int32); hm.edges.foreach_get("vertices", ed0); ed0 = ed0.reshape(-1, 2)
    moved = 0
    for rep_ in range(4):
        push = np.zeros((nvh, 3)); pen = np.zeros(nvh, bool)
        for i in range(nvh):
            q, nq, _, d = bvh_c.find_nearest(Vector(P[i]), 0.08)
            if q is None: continue
            dd = (Vector(P[i]) - q).dot(nq)
            if dd < CLEAR: push[i] = np.array(nq) * (CLEAR - dd); pen[i] = True
        if not pen.any(): break
        moved += int(pen.sum())
        D = push.copy()
        for _ in range(40):
            acc = D.copy(); c_ = np.ones(nvh)
            np.add.at(acc, ed0[:, 0], D[ed0[:, 1]]); np.add.at(c_, ed0[:, 0], 1)
            np.add.at(acc, ed0[:, 1], D[ed0[:, 0]]); np.add.at(c_, ed0[:, 1], 1)
            D = acc / c_[:, None]
            m_ = np.linalg.norm(D[pen], axis=1) < np.linalg.norm(push[pen], axis=1)
            D[np.nonzero(pen)[0][m_]] = push[pen][m_]
        P = P + D
    log("collision pushes", moved)
    # tişörte yapışık ince saç tabakaları (kalınlıksız, gövdeye < 8 mm) omuz altında silinir
    near = np.zeros(len(P), bool)
    for i in np.nonzero(P[:, 2] < sh_z - 0.02)[0]:
        q, nq, _, d = bvh_c.find_nearest(Vector(P[i]), 0.02)
        if q is not None and d < CLEAR + 0.007: near[i] = True
    bm2 = bmesh.new(); bm2.from_mesh(hm); bm2.verts.ensure_lookup_table()
    for i, vv in enumerate(bm2.verts): vv.co = Vector(P[i])
    sheet = [f for f in bm2.faces if all(near[v.index] for v in f.verts)]
    bmesh.ops.delete(bm2, geom=sheet, context="FACES")
    bmesh.ops.delete(bm2, geom=[v for v in bm2.verts if not v.link_faces], context="VERTS")
    bm2.verts.ensure_lookup_table(); seen = set(); small = []
    for v0 in bm2.verts:
        if v0.index in seen: continue
        comp = [v0]; seen.add(v0.index); k = 0
        while k < len(comp):
            for e in comp[k].link_edges:
                w = e.other_vert(comp[k])
                if w.index not in seen: seen.add(w.index); comp.append(w)
            k += 1
        if len(comp) < MIN_ISLAND: small += comp
    bmesh.ops.delete(bm2, geom=small, context="VERTS")
    bm2.to_mesh(hm); bm2.free(); hm.update()
    P = np.empty(len(hm.vertices) * 3); hm.vertices.foreach_get("co", P); P = P.reshape(-1, 3)
    sidx = np.empty(len(hm.vertices), np.int32); hm.attributes["src"].data.foreach_get("value", sidx)
    log("chest sheet faces removed", len(sheet), "small", len(small))
    hm.vertices.foreach_set("co", P.ravel()); hm.update()
    # ---- renk
    nv = len(hm.vertices)
    rc = refc[sidx]
    lin = np.where(rc <= 0.04045, rc / 12.92, ((rc + 0.055) / 1.055) ** 2.4)        # sRGB -> doğrusal
    tz = ss(float(P[:, 2].max()) - 0.02, float(P[:, 2].min()), P[:, 2])[:, None]
    grad = HAIR_ROOT * (1 - tz) + HAIR_TIP * tz
    col = np.where(np.isnan(lin).any(1)[:, None], grad, lin)
    # tutam tanımı: girintiler koyu, sırtlar açık (komşu ortalamasının normal yönündeki farkı)
    ed = np.empty(len(hm.edges) * 2, np.int32); hm.edges.foreach_get("vertices", ed); ed = ed.reshape(-1, 2)
    nb = np.zeros((nv, 3)); cnt = np.zeros(nv)
    np.add.at(nb, ed[:, 0], P[ed[:, 1]]); np.add.at(cnt, ed[:, 0], 1); np.add.at(nb, ed[:, 1], P[ed[:, 0]]); np.add.at(cnt, ed[:, 1], 1)
    nrm = np.empty(nv * 3); hm.vertices.foreach_get("normal", nrm); nrm = nrm.reshape(-1, 3)
    el = float(np.median(np.linalg.norm(P[ed[:, 0]] - P[ed[:, 1]], axis=1)))
    cav = ((nb / np.maximum(cnt, 1)[:, None] - P) * nrm).sum(1) / el
    for _ in range(2):
        t_ = cav.copy(); c2 = np.ones(nv)
        np.add.at(t_, ed[:, 0], cav[ed[:, 1]]); np.add.at(c2, ed[:, 0], 1); np.add.at(t_, ed[:, 1], cav[ed[:, 0]]); np.add.at(c2, ed[:, 1], 1)
        cav = t_ / c2
    col = col * np.clip(1 - 1.6 * cav, 0.45, 1.35)[:, None]
    # sıcak kahveye kıstır: ton ~25-32°, doygunluk >= 0.5, parlaklık tavanı
    mx_ = col.max(1, keepdims=True); mn_ = col.min(1, keepdims=True)
    lum = col @ np.array([0.2126, 0.7152, 0.0722])
    lum = np.clip(lum, 0.008, 0.22)
    warm = np.array([1.0, 0.52, 0.26])                       # doğrusal sıcak kahve oranı
    col = warm[None] * (lum / (warm @ np.array([0.2126, 0.7152, 0.0722])))[:, None]
    # komşu ortalaması ile yumuşat (piksel gürültüsü)
    ed = np.empty(len(hm.edges) * 2, np.int32); hm.edges.foreach_get("vertices", ed); ed = ed.reshape(-1, 2)
    for _ in range(3):
        s_ = col.copy(); c_ = np.ones(nv)
        np.add.at(s_, ed[:, 0], col[ed[:, 1]]); np.add.at(c_, ed[:, 0], 1)
        np.add.at(s_, ed[:, 1], col[ed[:, 0]]); np.add.at(c_, ed[:, 1], 1)
        col = s_ / c_[:, None]
    ca = hm.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    ca.data.foreach_set("color", np.c_[col, np.ones(nv)].astype(np.float32).ravel())
    hm.attributes.remove(hm.attributes["src"])
    # ---- sadeleştir (renk özniteliği enterpolasyonla korunur)
    if len(hm.polygons) > TARGET_FACES:
        bpy.context.view_layer.objects.active = hair; hair.select_set(True)
        md = hair.modifiers.new("dec", "DECIMATE"); md.ratio = TARGET_FACES / len(hm.polygons)
        bpy.ops.object.modifier_apply(modifier="dec")
    bpy.ops.object.shade_smooth()
    nv = len(hm.vertices)
    P = np.empty(nv * 3); hm.vertices.foreach_get("co", P); P = P.reshape(-1, 3)

    nv = len(hm.vertices)
    P = np.empty(nv * 3); hm.vertices.foreach_get("co", P); P = P.reshape(-1, 3)
    mat = bpy.data.materials.new("HairMat"); mat.use_nodes = True
    nt = mat.node_tree; bs = nt.nodes["Principled BSDF"]
    vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Col"
    nt.links.new(vc.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.62; bs.inputs["Specular IOR Level"].default_value = 0.35
    hm.materials.clear(); hm.materials.append(mat)

    # ---- ağırlıklar
    src_o = body.copy(); src_o.data = body.data.copy(); sc.collection.objects.link(src_o)
    if src_o.data.shape_keys: src_o.shape_key_clear()
    for md in list(src_o.modifiers): src_o.modifiers.remove(md)
    for o in clothes:
        c = o.copy(); c.data = o.data.copy(); sc.collection.objects.link(c)
        for md in list(c.modifiers): c.modifiers.remove(md)
        bpy.ops.object.select_all(action="DESELECT"); c.select_set(True); src_o.select_set(True)
        bpy.context.view_layer.objects.active = src_o; bpy.ops.object.join()
    src_o.parent = None; src_o.matrix_world = body.matrix_world.copy()
    bones = [b.name for b in arm.data.bones]
    for b in bones: hair.vertex_groups.new(name=b)
    dt = hair.modifiers.new("dt", "DATA_TRANSFER"); dt.object = src_o
    dt.use_vert_data = True; dt.data_types_verts = {"VGROUP_WEIGHTS"}; dt.vert_mapping = "POLYINTERP_NEAREST"
    dt.layers_vgroup_select_src = "ALL"; dt.layers_vgroup_select_dst = "NAME"
    bpy.ops.object.select_all(action="DESELECT"); hair.select_set(True); bpy.context.view_layer.objects.active = hair
    bpy.ops.object.modifier_apply(modifier="dt")
    Wt = np.zeros((nv, len(bones)))
    gi = {g.index: bones.index(g.name) for g in hair.vertex_groups}
    for vv in hm.vertices:
        for g in vv.groups: Wt[vv.index, gi[g.group]] = g.weight
    keep = np.array([b in ALLOWED for b in bones])
    Wt[:, ~keep] = 0
    s_ = Wt.sum(1, keepdims=True); Wt = np.where(s_ > 1e-6, Wt / np.maximum(s_, 1e-6), 0)
    Wt[s_[:, 0] <= 1e-6, bones.index("Spine2")] = 1
    wh = ss(z_chin - 0.03, z_chin + 0.03, P[:, 2])[:, None]
    head = np.zeros(len(bones)); head[bones.index("Head")] = 1
    Wt = wh * head[None] + (1 - wh) * Wt
    for g in list(hair.vertex_groups): hair.vertex_groups.remove(g)
    for j, b in enumerate(bones):
        if not Wt[:, j].any(): continue
        g = hair.vertex_groups.new(name=b)
        for i in np.nonzero(Wt[:, j] > 1e-3)[0]: g.add([int(i)], float(Wt[i, j]), "REPLACE")
    bpy.ops.object.vertex_group_limit_total(limit=4); bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    hair.parent = arm; hair.matrix_parent_inverse = arm.matrix_world.inverted()
    am = hair.modifiers.new("Armature", "ARMATURE"); am.object = arm
    bpy.data.objects.remove(src_o)
    log("hair final verts", nv, "faces", len(hm.polygons), "z range", round(float(P[:, 2].min()), 3), round(float(P[:, 2].max()), 3))

    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "hair_fit.blend"))
    arm.data.pose_position = "POSE"
    bpy.ops.object.select_all(action="DESELECT"); arm.select_set(True); hair.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "hair.glb"), use_selection=True, export_format="GLB",
                              export_skins=True, export_morph=False, export_animations=False, export_apply=False)
    log("OK")


try:
    main()
except Exception:
    log(traceback.format_exc())
