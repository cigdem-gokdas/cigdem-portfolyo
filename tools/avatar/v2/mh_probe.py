"""MH şablonundaki yüz yer işaretlerini otomatik bul ve rapor et (göz açıklığı sınır döngüleri, ağız çizgisi, burun ucu, çene).
Çıktı: tools/avatar/out/mh_landmarks.json, log mh_probe.log"""
import bpy, bmesh, json, os, traceback
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, "..", "out"))
LOG = os.path.join(OUT, "mh_probe.log")


def log(*a):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(" ".join(str(x) for x in a) + "\n")


def loops_of(edges):
    adj = {}
    for a, b in edges:
        adj.setdefault(a, []).append(b); adj.setdefault(b, []).append(a)
    seen = set(); loops = []
    for s in adj:
        if s in seen: continue
        lp = [s]; seen.add(s); prev = None; cur = s
        while True:
            nx = [v for v in adj[cur] if v != prev and v not in seen]
            if not nx: break
            prev, cur = cur, nx[0]; lp.append(cur); seen.add(cur)
        loops.append(lp)
    return loops


def main():
    open(LOG, "w").close()
    bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "mh_template.blend"))
    body = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith(".body"))
    me = body.data; n = len(me.vertices)
    M = np.array(body.matrix_world)
    co = np.empty(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    nr = np.empty(n * 3); me.vertices.foreach_get("normal", nr); nr = nr.reshape(-1, 3) @ M[:3, :3].T
    bm = bmesh.new(); bm.from_mesh(me)
    bnd = [(e.verts[0].index, e.verts[1].index) for e in bm.edges if e.is_boundary]
    bm.free()
    top = co[:, 2].max()
    res = {}
    lps = loops_of(bnd)
    for lp in lps:
        P = co[lp]
        if P[:, 2].mean() > top - 0.25:
            log("boundary loop", len(lp), "center", P.mean(0).round(4).tolist(), "ext", (P.max(0) - P.min(0)).round(4).tolist())
    eyes = [lp for lp in lps if len(lp) > 8 and abs(co[lp][:, 2].mean() - (top - 0.11)) < 0.05 and 0.015 < abs(co[lp][:, 0].mean()) < 0.06]
    for lp in eyes:
        side = "Left" if co[lp][:, 0].mean() > 0 else "Right"
        res["eye" + side] = lp
    # ağız: jawOpen farkı
    kb = me.shape_keys.key_blocks
    def delta(name):
        d = np.empty(n * 3); kb[name].data.foreach_get("co", d); b = np.empty(n * 3); kb["Basis"].data.foreach_get("co", b)
        return (d - b).reshape(-1, 3) @ M[:3, :3].T
    dj = np.linalg.norm(delta("jawOpen"), axis=1)
    face = (nr[:, 1] < -0.3) & (co[:, 2] > top - 0.25) & (np.abs(co[:, 0]) < 0.04)
    nose_i = np.where(face & (np.abs(co[:, 0]) < 0.004))[0]
    nose = nose_i[np.argmin(co[nose_i, 1])]
    res["nose_tip"] = int(nose)
    # dudak: ön yüzdeki, jawOpen ile hareket eden (alt) ve etmeyen (üst) köşelerin komşuluğu
    lowmove = dj > 0.5 * dj.max()
    lip_zone = face & (co[:, 2] < co[nose, 2] - 0.01) & (co[:, 2] > co[nose, 2] - 0.05)
    up_lip = np.where(lip_zone & (dj < 0.15 * dj.max()))[0]
    lo_lip = np.where(lip_zone & lowmove)[0]
    from mathutils.kdtree import KDTree
    kt = KDTree(len(lo_lip))
    for k, i in enumerate(lo_lip): kt.insert(co[i], k)
    kt.balance()
    contact = [i for i in up_lip if kt.find(co[i])[2] < 0.0015]
    C = co[contact]
    res["lip_contact"] = [int(i) for i in contact]
    log("lip contact verts", len(contact), "x range", C[:, 0].min().round(4), C[:, 0].max().round(4), "z", C[:, 2].mean().round(4))
    # çene: orta hat, ağız altı, en ön-alt nokta (normal aşağı dönmeden önce)
    mid = np.where((np.abs(co[:, 0]) < 0.004) & (nr[:, 1] < 0) & (co[:, 2] < C[:, 2].mean() - 0.02) & (co[:, 2] > top - 0.32))[0]
    mid = mid[np.argsort(-co[mid, 2])]
    chin = mid[np.argmin(co[mid, 1])]
    res["chin_front"] = int(chin)
    bot = mid[(nr[mid, 2] < -0.6)]
    res["chin_bottom"] = int(bot[np.argmax(co[bot, 2])]) if len(bot) else int(chin)
    for k in ("nose_tip", "chin_front", "chin_bottom"):
        log(k, co[res[k]].round(4).tolist())
    for k in ("eyeLeft", "eyeRight"):
        if k in res: log(k, len(res[k]), co[res[k]].mean(0).round(4).tolist())
    log("top", round(top, 4))
    json.dump(res, open(os.path.join(OUT, "mh_landmarks.json"), "w"))
    log("OK")


try:
    main()
except Exception:
    log(traceback.format_exc())
