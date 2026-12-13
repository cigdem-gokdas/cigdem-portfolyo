"""MH şablon kafasını Hunyuan (HY3) yüzüne giydir.

A) Yer işaretleri: göz konturları, ağız çizgisi + dudak üst/alt, burun ucu, çene (önden ışınla 3B).
B) Benzerlik dönüşümü (Umeyama): HY -> MH uzayı (baş dik olur, MH ölçeği).
C) RBF (biharmonik, r) ile MH baş köşeleri yer işaretlerine taşınır; boyun altı sabit.
D) İzdüşüm: yüz köşeleri HY yüzeyine (saç olmayan) normal boyunca oturtulur, fark alanı Laplace ile yumuşatılır.
E) Şekil anahtarları: her köşede bükülmenin yerel Jacobian'ı ile farklar dönüştürülür (deformation transfer yaklaşığı).
Çıktı: tools/avatar/out/mh_wrap.blend, mh_wrap.json; log mh_wrap.log
"""
import bpy, bmesh, json, math, os, traceback
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, "..", "out"))
LOG = os.path.join(OUT, "mh_wrap.log")
HY_BLEND = os.path.join(OUT, "hy3_stylized.blend")

# ---- HY yer işaretleri (piksel, kırpma görüntüleri)
SE = 0.0586 / 768
HY_EYES = {
    "Right": {"x0": -0.0985, "z1": 0.4468, "outer": (112, 330), "inner": (665, 425),
              "upper": [(130, 240), (170, 180), (230, 150), (300, 135), (380, 130), (460, 140), (530, 175), (585, 240), (625, 320)],
              "lower": [(600, 455), (520, 492), (430, 520), (330, 543), (240, 543), (170, 505), (125, 430)]},
    "Left": {"x0": -0.0062, "z1": 0.4712, "outer": (665, 400), "inner": (22, 580),
             "upper": [(650, 300), (610, 210), (530, 155), (430, 130), (330, 133), (230, 165), (150, 230), (85, 330), (45, 450)],
             "lower": [(70, 590), (200, 592), (330, 590), (450, 575), (560, 530), (640, 470)]},
}
HM = (-0.0545, 0.3762, 0.0781 / 768)       # mouth_crop: x0, z1, m/px
HY_SLIT = [(25, 235), (100, 255), (200, 250), (300, 235), (400, 210), (500, 180), (600, 140), (680, 95), (745, 30)]
HY_LIP_TOP, HY_LIP_BOT, HY_CHIN = (390, 97), (380, 368), (330, 675)
# ---- MH yer işaretleri
ME = (-0.057, 1.342, 0.05 / 800)          # mh_eyeR: x0, z1, m/px (karakterin sağ gözü; sol ayna)
MH_EYE = {"outer": (297, 445), "inner": (690, 468),
          "upper": [(330, 405), (400, 385), (480, 378), (560, 385), (620, 405), (660, 435)],
          "lower": [(640, 490), (560, 510), (480, 517), (400, 512), (330, 490)]}
MM = (-0.03, 1.288, 0.06 / 800)           # mh_mouth
MH_SLIT = [(145, 412), (250, 395), (400, 398), (550, 393), (660, 412)]
MH_LIP_TOP, MH_LIP_BOT = (400, 305), (400, 548)
MH_CHIN_Z = 1.2265

# face_crop.png (x0, z1, m/px) üzerinde yüz derisi çokgeni (kulak ve boyun hariç)
FC = (-0.14, 0.52, 0.25 / 1024)
FACE_POLY = [(195, -60), (640, -60), (700, 60), (800, 170), (845, 300), (840, 520), (820, 650), (760, 760), (680, 840),
             (560, 880), (470, 870), (380, 820), (290, 740), (230, 640), (190, 520), (165, 420), (160, 300), (175, 150)]
N_UP, N_LO, N_SLIT = 12, 9, 9
PROJ_MAX = 0.010          # izdüşüm: en çok bu kadar (m, MH uzayı)
SMOOTH_IT = 200
NECK_FADE = (0.10, 0.04)  # çene altından bu kadar aşağısı sabit ... bu kadar aşağıdan itibaren tam bükülme


def log(*a):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(" ".join(str(x) for x in a) + "\n")


def sstep(e0, e1, x):
    t = np.clip((np.asarray(x, float) - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def resample(P, n):
    P = np.asarray(P, float)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    t = np.linspace(0, s[-1], n)
    return np.c_[[np.interp(t, s, P[:, k]) for k in range(P.shape[1])]].T


def eye_curves(E, conv):
    o, i = np.array(E["outer"], float), np.array(E["inner"], float)
    key = lambda p: np.dot(np.array(p, float) - o, i - o)
    up = sorted(E["upper"], key=key); lo = sorted(E["lower"], key=key)
    U = np.array([conv(p) for p in [E["outer"]] + up + [E["inner"]]])
    Lo = np.array([conv(p) for p in [E["outer"]] + lo + [E["inner"]]])
    return resample(U, N_UP), resample(Lo, N_LO + 2)[1:-1]


def inside2d(P, Q):
    x, z = P[:, 0], P[:, 1]; res = np.zeros(len(P), bool)
    for k in range(len(Q)):
        x1, z1 = Q[k]; x2, z2 = Q[(k + 1) % len(Q)]
        cond = (z1 > z) != (z2 > z)
        res ^= cond & (x < x1 + (z - z1) * (x2 - x1) / (z2 - z1 + 1e-12))
    return res


def world_arrays(ob):
    me = ob.data; n = len(me.vertices); M = np.array(ob.matrix_world)
    co = np.empty(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    nr = np.empty(n * 3); me.vertices.foreach_get("normal", nr); nr = nr.reshape(-1, 3) @ M[:3, :3].T
    nr /= np.linalg.norm(nr, axis=1)[:, None] + 1e-12
    return co, nr


def ray_front(bvh, xz, y0=-2.0):
    out = []
    for x, z in xz:
        h = bvh.ray_cast(Vector((x, y0, z)), Vector((0, 1, 0)), 10.0)
        if h[0] is None: raise RuntimeError("ışın ıskaladı %.4f %.4f" % (x, z))
        out.append(np.array(h[0]))
    return np.array(out)


def umeyama(src, dst):
    ms, md = src.mean(0), dst.mean(0)
    A, B = src - ms, dst - md
    U, S, Vt = np.linalg.svd(B.T @ A / len(src))
    D = np.eye(3); D[2, 2] = np.sign(np.linalg.det(U @ Vt))
    R = U @ D @ Vt
    s = np.trace(np.diag(S) @ D) / ((A ** 2).sum() / len(src))
    t = md - s * R @ ms
    return s, R, t


def rbf_fit(P, D, lam=1e-6):
    n = len(P)
    Phi = np.linalg.norm(P[:, None] - P[None], axis=2)
    Q = np.c_[np.ones(n), P]
    A = np.zeros((n + 4, n + 4)); A[:n, :n] = Phi + lam * np.eye(n); A[:n, n:] = Q; A[n:, :n] = Q.T
    rhs = np.zeros((n + 4, 3)); rhs[:n] = D
    sol = np.linalg.solve(A, rhs)
    W, aff = sol[:n], sol[n:]

    def f(X):
        out = np.empty((len(X), 3))
        for k in range(0, len(X), 20000):
            x = X[k:k + 20000]
            out[k:k + 20000] = np.linalg.norm(x[:, None] - P[None], axis=2) @ W + np.c_[np.ones(len(x)), x] @ aff
        return out
    return f


def load_scene():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "mh_template.blend"))
    with bpy.data.libraries.load(HY_BLEND, link=False) as (src, dst):
        dst.objects = ["HY3"]
    hy = dst.objects[0]; bpy.context.scene.collection.objects.link(hy)
    body = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith(".body"))
    return hy, body


def tri_arrays(ob):
    me = ob.data; me.calc_loop_triangles()
    tv = np.empty(len(me.loop_triangles) * 3, np.int64); me.loop_triangles.foreach_get("vertices", tv)
    return tv.reshape(-1, 3)


def bary(P, A, B, C):
    v0, v1, v2 = B - A, C - A, P - A
    d00, d01, d11, d20, d21 = v0 @ v0, v0 @ v1, v1 @ v1, v2 @ v0, v2 @ v1
    den = d00 * d11 - d01 * d01
    v = (d11 * d20 - d01 * d21) / den; w = (d00 * d21 - d01 * d20) / den
    return np.array([1 - v - w, v, w])


def stage_export():
    """yer işaretleri + benzerlik; çözücü için npz yaz"""
    open(LOG, "w").close()
    hy, body = load_scene()
    dg = bpy.context.evaluated_depsgraph_get()
    hco, hnr = world_arrays(hy)
    bvh_hy = BVHTree.FromObject(hy, dg)
    hyL, mhL, tag = [], [], []
    for side in ("Right", "Left"):
        E = HY_EYES[side]
        U, Lo = eye_curves(E, lambda p, E=E: (E["x0"] + p[0] * SE, E["z1"] - p[1] * SE))
        hyL += [ray_front(bvh_hy, U), ray_front(bvh_hy, Lo)]
        sg = 1 if side == "Right" else -1
        Um, Lm = eye_curves(MH_EYE, lambda p: (sg * (ME[0] + p[0] * ME[2]), ME[1] - p[1] * ME[2]))
        mhL += [Um, Lm]; tag += ["eye" + side + "U"] * len(U) + ["eye" + side + "L"] * len(Lo)
    hx = lambda p: (HM[0] + p[0] * HM[2], HM[1] - p[1] * HM[2])
    mx = lambda p: (MM[0] + p[0] * MM[2], MM[1] - p[1] * MM[2])
    hyL.append(ray_front(bvh_hy, resample([hx(p) for p in HY_SLIT], N_SLIT)))
    mhL.append(resample([mx(p) for p in MH_SLIT], N_SLIT)); tag += ["slit"] * N_SLIT
    hyL.append(ray_front(bvh_hy, [hx(HY_LIP_TOP), hx(HY_LIP_BOT), hx(HY_CHIN)]))
    mhL.append(np.array([mx(MH_LIP_TOP), mx(MH_LIP_BOT), (0.0, MH_CHIN_Z)])); tag += ["lipTop", "lipBot", "chin"]
    mco, mnr = world_arrays(body)
    tris = tri_arrays(body)
    bvh_mt = BVHTree.FromPolygons([tuple(p) for p in mco], [tuple(t) for t in tris])
    mh2 = np.vstack(mhL) + np.array([[0.0, 0.0006 if t == "slit" else 0.0] for t in tag])
    lm_tri, lm_w, mh3 = [], [], []
    for x, z in mh2:
        h = bvh_mt.ray_cast(Vector((x, -2.0, z)), Vector((0, 1, 0)), 10.0)
        p = np.array(h[0]); t_ = tris[h[2]]
        lm_tri.append(t_); lm_w.append(bary(p, *mco[t_])); mh3.append(p)
    mh3 = np.array(mh3); hy3 = np.vstack(hyL)
    zc_e = hy3[[i for i, t in enumerate(tag) if t.startswith("eye")]][:, 2].mean()
    zc_m = hy3[[i for i, t in enumerate(tag) if t == "slit"]][:, 2].mean()
    xc = hy3[:, 0].mean()
    band = (hco[:, 2] < zc_e - 0.015) & (hco[:, 2] > zc_m + 0.01) & (np.abs(hco[:, 0] - xc) < 0.03) & (hnr[:, 1] < -0.3)
    nose_hy = hco[band][np.argmin(hco[band][:, 1])]
    mb = (np.abs(mco[:, 0]) < 0.004) & (mco[:, 2] > 1.27) & (mco[:, 2] < 1.30)
    ni = np.where(mb)[0][np.argmin(mco[mb][:, 1])]
    hy3 = np.vstack([hy3, nose_hy]); mh3 = np.vstack([mh3, mco[ni]]); tag.append("nose")
    lm_tri.append(np.array([ni, ni, ni])); lm_w.append(np.array([1.0, 0, 0]))
    s, R, t = umeyama(hy3, mh3)
    hyT = hy3 @ (s * R).T + t
    res = np.linalg.norm(hyT - mh3, axis=1)
    ang = math.degrees(math.acos(max(-1, min(1, (np.trace(R) - 1) / 2))))
    log("similarity s %.4f rot %.1f deg  residual mean %.4f max %.4f (%s)" % (s, ang, res.mean(), res.max(), tag[int(res.argmax())]))
    # HY: deri köşeleri (saç değil), dönüştürülmüş
    me = hy.data
    nl = len(me.loops); uv = np.empty(nl * 2); me.uv_layers.active.data.foreach_get("uv", uv); uv = uv.reshape(-1, 2)
    lv = np.empty(nl, np.int64); me.loops.foreach_get("vertex_index", lv)
    vuv = np.zeros((len(hco), 2)); vuv[lv] = uv
    img = bpy.data.images["texture_pbr_20250901"]; W_, H_ = img.size
    px = np.empty(W_ * H_ * 4, np.float32); img.pixels.foreach_get(px); px = px.reshape(H_, W_, 4)
    xi = np.clip((vuv[:, 0] % 1) * W_, 0, W_ - 1).astype(int); yi = np.clip((vuv[:, 1] % 1) * H_, 0, H_ - 1).astype(int)
    val = px[yi, xi, :3].max(1)
    hT = hco @ (s * R).T + t; nT = hnr @ R.T
    # deri: face_crop.png'de elle çizilen yüz çokgeninin içinde ve önden görünen yüzeyde (saç uçları açık renkli; renk yetmez)
    Q = np.array([(FC[0] + u * FC[2], FC[1] - v * FC[2]) for u, v in FACE_POLY])
    inn = inside2d(hco[:, [0, 2]], Q) & (hnr[:, 1] < -0.15)
    cell = np.floor(hco[:, [0, 2]] / 0.001).astype(np.int64); key = cell[:, 0] * 100003 + cell[:, 1]
    order = np.argsort(key); ks = key[order]; ys = hco[order, 1]
    first = np.r_[True, ks[1:] != ks[:-1]]; grp = np.cumsum(first) - 1
    ymin = np.minimum.reduceat(ys, np.where(first)[0])
    front = np.empty(len(hco), bool); front[order] = ys < ymin[grp] + 0.004
    hair = ~(inn & front)
    log("HY verts", len(hT), "hair", int(hair.sum()))
    ev = np.empty(len(body.data.edges) * 2, np.int64); body.data.edges.foreach_get("vertices", ev)
    # gövde şekil anahtarları (dünya uzayı farkları) -> deformation transfer
    kb = body.data.shape_keys.key_blocks; M3 = np.array(body.matrix_world)[:3, :3]
    bl = np.empty(len(mco) * 3); kb["Basis"].data.foreach_get("co", bl); bl = bl.reshape(-1, 3)
    knames, kd_ = [], []
    for k in kb:
        if k.name == "Basis": continue
        c = np.empty(len(mco) * 3); k.data.foreach_get("co", c)
        knames.append(k.name); kd_.append(((c.reshape(-1, 3) - bl) @ M3.T).astype(np.float32))
    np.savez_compressed(os.path.join(OUT, "mh_keys_src.npz"), names=np.array(knames), D=np.array(kd_), X=mco, tris=tris)
    # ---- simetri: HY'nin sağ gözü (baş dönük olduğundan) bozuk üretilmiş; üst yüzün sağ yarısı sol yarının aynası olur
    x_mid = float(np.mean([hyT[tag.index("nose"), 0], hyT[tag.index("lipTop"), 0]]))
    z_cut = float(hyT[tag.index("nose"), 2])
    mir = lambda P: np.c_[2 * x_mid - P[:, 0], P[:, 1:]]
    iL = [i for i, t_ in enumerate(tag) if t_.startswith("eyeLeft")]
    iR = [i for i, t_ in enumerate(tag) if t_.startswith("eyeRight")]
    hyT[iR] = mir(hyT[iL])                       # aynı sıra (dış->iç) korunur
    skin = ~hair
    keepR = ~((hT[:, 0] < x_mid) & (hT[:, 2] > z_cut))
    srcL = skin & (hT[:, 0] > x_mid) & (hT[:, 2] > z_cut)
    hy_pts = np.vstack([hT[skin & keepR], mir(hT[srcL])])
    hy_nrm = np.vstack([nT[skin & keepR], nT[srcL] * np.array([-1.0, 1, 1])])
    EJ = json.load(open(os.path.join(OUT, "face_rig_v2.json")))
    cL = s * R @ np.array(EJ["Left"]["c"]) + t; FL = np.array(EJ["Left"]["frame"]) @ R.T
    eyes = {"x_mid": x_mid, "z_cut": z_cut,
            "Left": {"c": cL.tolist(), "r": EJ["Left"]["r"] * s, "frame": FL.tolist()},
            "Right": {"c": mir(cL[None])[0].tolist(), "r": EJ["Left"]["r"] * s, "frame": (FL * np.array([-1.0, 1, 1])).tolist()},
            "Right_src": {"c": (s * R @ np.array(EJ["Right"]["c"]) + t).tolist(), "r": EJ["Right"]["r"] * s,
                          "frame": (np.array(EJ["Right"]["frame"]) @ R.T).tolist()}}
    json.dump(eyes, open(os.path.join(OUT, "eyes_mh.json"), "w"), indent=1)
    log("symmetry x_mid %.4f z_cut %.4f" % (x_mid, z_cut))
    np.savez_compressed(os.path.join(OUT, "mh_fit_in.npz"), mco=mco, mnr=mnr, edges=ev.reshape(-1, 2), tris=tris,
                        lm_tri=np.array(lm_tri), lm_w=np.array(lm_w), lm_tgt=hyT, tag=np.array(tag),
                        hy=hy_pts, hyn=hy_nrm, hy_hair=hT[hair], S=np.r_[s, R.ravel(), t])
    log("OK export")


def stage_apply():
    """çözücünün konumlarını uygula, anahtarları Jacobian ile aktar, proxy'leri taşı"""
    open(LOG, "a").close()
    hy, body = load_scene()
    fin = np.load(os.path.join(OUT, "mh_fit_out.npz"))
    final = fin["X"]; Sv = fin["S"]; s = Sv[0]; R = Sv[1:10].reshape(3, 3); t = Sv[10:13]
    T = np.eye(4); T[:3, :3] = s * R; T[:3, 3] = t
    hy.matrix_world = Matrix(T.tolist()) @ hy.matrix_world
    mco, _ = world_arrays(body)
    me = body.data
    ev = np.empty(len(me.edges) * 2, np.int64); me.edges.foreach_get("vertices", ev); ev = ev.reshape(-1, 2)
    nb = [[] for _ in range(len(mco))]
    for a, b in ev: nb[a].append(b); nb[b].append(a)
    J = np.tile(np.eye(3), (len(mco), 1, 1))
    tri = tri_arrays(body)

    def vnorm(X):
        fn = np.cross(X[tri[:, 1]] - X[tri[:, 0]], X[tri[:, 2]] - X[tri[:, 0]])
        vn = np.zeros_like(X)
        for k in range(3): np.add.at(vn, tri[:, k], fn)
        return vn / (np.linalg.norm(vn, axis=1)[:, None] + 1e-15)
    n0, n1 = vnorm(mco), vnorm(final)
    for i in np.where(np.linalg.norm(final - mco, axis=1) > 1e-6)[0]:
        ring = list(nb[i])          # 1-halka (2-halka kıvrımlarda yanlış eşleşiyordu)
        A = mco[ring] - mco[i]; Bm = final[ring] - final[i]
        la = np.linalg.norm(A, axis=1).mean(); lb = np.linalg.norm(Bm, axis=1).mean()
        sc_ = lb / max(la, 1e-9)
        # normal satırı: yüzey dışı yön (düzlemsel komşulukta belirsiz) -> normal normale, yerel ölçekle
        A = np.vstack([A, la * n0[i]]); Bm = np.vstack([Bm, lb * n1[i]])
        lam = 0.05 * la * la
        X = np.linalg.solve(A.T @ A + lam * np.eye(3), A.T @ Bm + lam * sc_ * np.eye(3))
        J[i] = X.T
    Mw = np.array(body.matrix_world); M3 = Mw[:3, :3]; Minv = np.linalg.inv(M3)
    kb = me.shape_keys.key_blocks
    base_l = np.empty(len(mco) * 3); kb["Basis"].data.foreach_get("co", base_l); base_l = base_l.reshape(-1, 3)
    fin_l = (final - Mw[:3, 3]) @ Minv.T
    dt = np.load(os.path.join(OUT, "mh_keys_dt.npz"))
    dtk = {str(nm): dt["D"][i] for i, nm in enumerate(dt["names"])}
    for k in kb:
        if k.name == "Basis": continue
        if k.name in dtk:
            dn = dtk[k.name] @ Minv.T
        else:
            c = np.empty(len(mco) * 3); k.data.foreach_get("co", c); c = c.reshape(-1, 3)
            dn = np.einsum("nij,nj->ni", J, (c - base_l) @ M3.T) @ Minv.T
        k.data.foreach_set("co", (fin_l + dn).ravel())
    for nm, d in dtk.items():
        if nm not in kb:
            sk = body.shape_key_add(name=nm, from_mix=False)
            sk.data.foreach_set("co", (fin_l + d @ Minv.T).ravel())
    kb["Basis"].data.foreach_set("co", fin_l.ravel())
    me.vertices.foreach_set("co", fin_l.ravel()); me.update()
    from mathutils.kdtree import KDTree
    kd = KDTree(len(mco))
    for i, p in enumerate(mco): kd.insert(p, i)
    kd.balance()
    disp = final - mco
    for o in bpy.data.objects:
        if o.type != "MESH" or o in (body, hy): continue
        oc, _ = world_arrays(o)
        idx = np.array([kd.find(p)[1] for p in oc])
        if any(w in o.name.lower() for w in ("teeth", "tongue")):
            # dişler/dil katı cisim: ağız bölgesinden benzerlik dönüşümü (bükülme yok)
            cen = oc.mean(0); near = np.linalg.norm(mco - cen, axis=1) < 0.035
            s2, R2, t2 = umeyama(mco[near], final[near])
            dd = (s2 * oc @ R2.T + t2) - oc
            Jo = np.tile(s2 * R2, (len(oc), 1, 1))
            log("rigid", o.name, "s %.3f" % s2, "near", int(near.sum()))
        else:
            # en yakın gövde köşesinin Jacobian'ı ile yerel bükülme
            dd = disp[idx] + np.einsum("nij,nj->ni", J[idx] - np.eye(3), oc - mco[idx]); Jo = J[idx]
        Mo = np.array(o.matrix_world); Moi = np.linalg.inv(Mo[:3, :3])
        if o.data.shape_keys:
            kbo = o.data.shape_keys.key_blocks
            bl = np.empty(len(oc) * 3); kbo["Basis"].data.foreach_get("co", bl); bl = bl.reshape(-1, 3)
            for k in kbo:
                if k.name == "Basis": continue
                c = np.empty(len(oc) * 3); k.data.foreach_get("co", c); c = c.reshape(-1, 3)
                k.data.foreach_set("co", (bl + dd @ Moi.T + np.einsum("nij,nj->ni", Jo, (c - bl) @ Mo[:3, :3].T) @ Moi.T).ravel())
            kbo["Basis"].data.foreach_set("co", (bl + dd @ Moi.T).ravel())
        lc = np.empty(len(oc) * 3); o.data.vertices.foreach_get("co", lc)
        o.data.vertices.foreach_set("co", (lc.reshape(-1, 3) + dd @ Moi.T).ravel()); o.data.update()
        log("proxy", o.name, "moved mean %.4f" % np.linalg.norm(dd, axis=1).mean())
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "mh_wrap.blend"))
    log("OK apply")


def main():
    import sys
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["export"]
    stage_export() if a[0] == "export" else stage_apply()


def bvh_hy_world_ray(hy, p, d):
    """HY nesnesinde dünya ışını; (konum, mesafe, yüz, normal) dünya uzayında"""
    global _HYBVH
    if "_HYBVH" not in globals():
        dg = bpy.context.evaluated_depsgraph_get()
        _HYBVH = BVHTree.FromObject(hy, dg, deform=True)   # nesne uzayı
        globals()["_HYM"] = np.array(hy.matrix_world); globals()["_HYMI"] = np.linalg.inv(_HYM)
    Mi = _HYMI; M = _HYM
    pl = Mi[:3, :3] @ p + Mi[:3, 3]; dl = Mi[:3, :3] @ d
    dn = np.linalg.norm(dl)
    h = _HYBVH.ray_cast(Vector(pl), Vector(dl / dn), PROJ_MAX * dn * 1.5)
    if h[0] is None: return None
    loc = M[:3, :3] @ np.array(h[0]) + M[:3, 3]
    nw = np.linalg.inv(M[:3, :3]).T @ np.array(h[1]); nw /= np.linalg.norm(nw)
    return loc, float(np.linalg.norm(loc - p)), h[2], nw


try:
    main()
except Exception:
    log(traceback.format_exc())
