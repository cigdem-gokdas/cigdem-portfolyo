"""Deformation transfer (Sumner & Popović 2004, aynı bağlantı): MH kaynak anahtarlarını giydirilmiş yüze aktarır.
Her üçgenin kaynak deformasyon gradyanı Q = Ṽ V^-1 (normal sütunlu) hedef dinlenme kenarlarına uygulanır,
hedef köşeler kenar denklemlerinin en küçük karelerinden çözülür; hiç oynamayan köşeler çapa.
Girdi: mh_keys_src.npz, mh_fit_out.npz  Çıktı: mh_keys_dt.npz"""
import os
import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import factorized

OUT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out"))
S = np.load(os.path.join(OUT, "mh_keys_src.npz")); names, D, S0, T = S["names"], S["D"].astype(float), S["X"], S["tris"]
F0 = np.load(os.path.join(OUT, "mh_fit_out.npz"))["X"]
n, m = len(S0), len(T)


def frames(X):
    e1 = X[T[:, 1]] - X[T[:, 0]]; e2 = X[T[:, 2]] - X[T[:, 0]]
    nn = np.cross(e1, e2); nn = nn / np.sqrt(np.linalg.norm(nn, axis=1) + 1e-20)[:, None]
    return np.stack([e1, e2, nn], axis=2)          # (m,3,3) sütunlar


V = frames(S0)
ok = np.abs(np.linalg.det(V)) > 1e-14
Vinv = np.zeros_like(V); Vinv[ok] = np.linalg.inv(V[ok])
f1 = F0[T[:, 1]] - F0[T[:, 0]]; f2 = F0[T[:, 2]] - F0[T[:, 0]]
# kenar operatörü G: satır 2t -> x_b - x_a, satır 2t+1 -> x_c - x_a
r = np.r_[np.arange(m) * 2, np.arange(m) * 2, np.arange(m) * 2 + 1, np.arange(m) * 2 + 1]
c = np.r_[T[:, 1], T[:, 0], T[:, 2], T[:, 0]]
v = np.r_[np.ones(m), -np.ones(m), np.ones(m), -np.ones(m)]
G = sp.csr_matrix((v, (r, c)), shape=(2 * m, n))
moving = np.abs(D).max(axis=(0, 2)) > 1e-6
anchor = ~moving
W = sp.diags(anchor.astype(float) * 10.0)
solve = factorized((G.T @ G + W.T @ W).tocsc())
out = np.zeros_like(D)
for k in range(len(names)):
    Vt = frames(S0 + D[k])
    Q = np.einsum("tij,tjk->tik", Vt, Vinv); Q[~ok] = np.eye(3)
    e = np.empty((2 * m, 3)); e[0::2] = np.einsum("tij,tj->ti", Q, f1); e[1::2] = np.einsum("tij,tj->ti", Q, f2)
    X = np.empty((n, 3))
    for d in range(3):
        X[:, d] = solve(G.T @ e[:, d] + W.T @ W @ F0[:, d])
    out[k] = X - F0
    out[k][anchor] = 0
# ---- ağız anahtarları: dudak dışındaki bölgede yer değiştirmeyi yumuşat (yanakta sert kıvrım/yırtılma olmasın)
FI_ = np.load(os.path.join(OUT, "mh_fit_in.npz"))
SL = FI_["lm_tgt"][[i for i, t in enumerate(FI_["tag"]) if str(t) in ("slit", "lipTop", "lipBot")]]
from scipy.spatial import cKDTree as _KD
dl = _KD(SL).query(F0)[0]
tt = np.clip((dl - 0.008) / 0.012, 0, 1); wsm = tt * tt * (3 - 2 * tt)
E2 = np.r_[T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]; E2 = np.unique(np.sort(E2, 1), axis=0)
A_ = sp.csr_matrix((np.ones(2 * len(E2)), (np.r_[E2[:, 0], E2[:, 1]], np.r_[E2[:, 1], E2[:, 0]])), shape=(n, n))
deg = np.asarray(A_.sum(1)).ravel(); Avg = sp.diags(1 / np.maximum(deg, 1)) @ A_
for k, nm in enumerate(names):
    nm = str(nm)
    if not (nm.startswith(("mouth", "viseme", "jaw", "cheek")) ): continue
    d = out[k].copy()
    for _ in range(25):
        d = d + (0.6 * wsm)[:, None] * (Avg @ d - d)
    d[anchor] = 0; out[k] = d
print("mouth keys smoothed")
# HY yüzü dinlenmede zaten gülümsüyor: gülümseme ailesini kıs
for k, nm in enumerate(names):
    if str(nm).startswith(("mouthSmile", "mouthDimple", "cheekSquint")): out[k] *= 0.55
# ---- göz kırpma: kapak köşeleri göz küresi merkezi etrafında döner (yay boyunca, küreye girmez)
import json
FI = np.load(os.path.join(OUT, "mh_fit_in.npz")); FO = np.load(os.path.join(OUT, "mh_fit_out.npz"))
Sv = FI["S"]; s_, R_, t_ = Sv[0], Sv[1:10].reshape(3, 3), Sv[10:13]
tg = [str(x) for x in FI["tag"]]; LT = FI["lm_tgt"]
EJ = json.load(open(os.path.join(OUT, "eyes_mh.json")))
LOWER_SHARE, OVER = 0.15, 0.12
names = list(names); extra_n, extra_d = [], []
for side in ("Left", "Right"):
    e = EJ[side]; Fm = np.array(e["frame"])          # satırlar: e1 dış->iç, e2 yukarı, e3 ileri (MH uzayı)
    c = np.array(e["c"]) + FO["eye_off_" + side]
    def loc(P): Q = (P - c) @ Fm.T; return Q[:, 0], np.arctan2(Q[:, 1], Q[:, 2])
    au, pu = loc(LT[[i for i, t in enumerate(tg) if t == "eye" + side + "U"]])
    al, pl = loc(LT[[i for i, t in enumerate(tg) if t == "eye" + side + "L"]])
    o = np.argsort(au); au, pu = au[o], pu[o]; o = np.argsort(al); al, pl = al[o], pl[o]
    al = np.r_[au[0], al, au[-1]]; pl = np.r_[pu[0], pl, pu[-1]]
    def theta(a): return np.clip(np.interp(a, au, pu, left=np.nan, right=np.nan) - np.interp(a, al, pl), 0, None)
    k = names.index("eyeBlink" + side); Dk = D[k]
    mag = np.linalg.norm(Dk, axis=1)
    near = np.linalg.norm(S0 - (S0[mag > 1e-6].mean(0) if (mag > 1e-6).any() else 0), axis=1) < 0.04
    up = near & (Dk[:, 2] < -1e-6); lo = near & (Dk[:, 2] > 1e-6)
    ref_u = np.percentile(mag[up], 95); ref_l = np.percentile(mag[lo], 95) if lo.any() else 1.0
    w = np.zeros(n); w[up] = np.clip(mag[up] / ref_u, 0, 1); w[lo] = -np.clip(mag[lo] / ref_l, 0, 1)
    a_, psi = loc(F0)
    # iniş eşlemesi: kaynakta kapalı konumuna en yakın ön yüz (astar değil) dinlenme köşesi -> hedefteki aynı köşenin açısı
    from scipy.spatial import cKDTree
    fn_ = np.cross(S0[T[:, 1]] - S0[T[:, 0]], S0[T[:, 2]] - S0[T[:, 0]]); vn_ = np.zeros_like(S0)
    for q in range(3): np.add.at(vn_, T[:, q], fn_)
    vn_ /= np.linalg.norm(vn_, axis=1)[:, None] + 1e-15
    mov = mag > 1e-6
    cen = S0[mov].mean(0)
    candm = (vn_[:, 1] < -0.3) & (np.linalg.norm(S0 - cen, axis=1) < 0.035)
    ci_ = np.where(candm)[0]; kt = cKDTree(S0[ci_])
    mi = np.where(mov)[0]
    _, kk = kt.query(S0[mi] + Dk[mi]); land = ci_[kk]
    th_i = np.zeros(n); th_i[mi] = np.angle(np.exp(1j * (psi[mi] - psi[land])))
    th_i[mi] = np.clip(th_i[mi], -0.6, 2.2)
    th_i[mi] += OVER * np.clip(w[mi], 0, 1)            # üst kapak biraz aşar
    # yumuşat (komşu ortalaması, yalnız hareketli köşeler)
    E_ = np.r_[T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]
    for _ in range(4):
        acc = np.zeros(n); cnt = np.zeros(n)
        np.add.at(acc, E_[:, 0], th_i[E_[:, 1]]); np.add.at(cnt, E_[:, 0], 1)
        np.add.at(acc, E_[:, 1], th_i[E_[:, 0]]); np.add.at(cnt, E_[:, 1], 1)
        th_i = np.where(mov, 0.5 * th_i + 0.5 * acc / np.maximum(cnt, 1), 0)
    ang = -th_i
    th = th_i
    Q0 = (F0 - c) @ Fm.T
    def rot(kf):
        an = ang * kf
        y = Q0[:, 1] * np.cos(an) + Q0[:, 2] * np.sin(an) * -1 * -1
        # e1 etrafında dönüş: (b, f) -> açısı psi + an
        rad = np.hypot(Q0[:, 1], Q0[:, 2]); ps = np.arctan2(Q0[:, 1], Q0[:, 2]) + an
        Q = np.c_[Q0[:, 0], rad * np.sin(ps), rad * np.cos(ps)]
        return c + Q @ Fm
    full = rot(1.0) - F0; half = rot(0.5) - F0
    full[~mov] = 0; half[~mov] = 0
    out[k] = full
    extra_n.append("eyeBlinkArc" + side); extra_d.append(half - full / 2)
    print(side, "blink verts", int(mov.sum()), "theta range %.2f..%.2f rad" % (th.min(), th.max()), "arc max %.4f" % np.abs(half - full / 2).max())
names = np.array(names + extra_n); out = np.concatenate([out, np.array(extra_d)[:, :, :]], axis=0)
print("keys", len(names), "moving verts", int(moving.sum()), "max disp %.4f" % np.abs(out).max())
np.savez_compressed(os.path.join(OUT, "mh_keys_dt.npz"), names=names, D=out.astype(np.float32))
print("OK")
