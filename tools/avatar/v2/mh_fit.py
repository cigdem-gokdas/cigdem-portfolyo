"""Doğrusal olmayan ICP (Laplace düzenlemeli): MH baş köşelerini HY deri yüzeyine ve yer işaretlerine oturtur.
Blender dışında, sistem Python'u (numpy + scipy) ile çalışır.
Girdi: tools/avatar/out/mh_fit_in.npz  Çıktı: mh_fit_out.npz
"""
import os, sys
import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import factorized
from scipy.spatial import cKDTree

OUT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out"))
D = np.load(os.path.join(OUT, "mh_fit_in.npz"))
X0 = D["mco"]; E = D["edges"]
PRE = os.path.join(OUT, "mh_pre.npy")
if os.path.exists(PRE):      # MPFB göz hedefleriyle önceden büyütülmüş gözler (aynı köşe sırası)
    X0 = np.load(PRE); T = D["tris"]; n = len(X0)
tag = D["tag"]; lm_tri = D["lm_tri"]; lm_w = D["lm_w"]; lm_tgt = D["lm_tgt"]
HY, HYN, HAIR = D["hy"], D["hyn"], D["hy_hair"]

ALPHA = [40, 20, 10, 6, 4, 3, 2]          # Laplace ağırlığı (azalan sertlik)
DMAX = [0.020, 0.014, 0.010, 0.008, 0.006, 0.005, 0.005]
W_LM, W_DATA, W_FIX, W_PRIOR = 30.0, 1.0, 1000.0, 0.15

chin_z = X0[lm_tri[list(tag).index("chin")]].mean(0)[2]
eye_z = np.mean([X0[lm_tri[i]].mean(0)[2] for i, t in enumerate(tag) if str(t).startswith("eye")])
fixed = X0[:, 2] < chin_z - 0.10
hc = np.array([0.0, -0.04, eye_z - 0.01])
dvec = X0 - hc
# yüz bölgesi (veri terimi adayları): önde, çene ile alın arası
face = (X0[:, 2] > chin_z - 0.03) & (X0[:, 2] < eye_z + 0.075) & (X0[:, 1] < -0.04)

# yüz dış hattı (önden siluet): göz ile çene arası seviyelerde en dış deri noktaları, kulaklar hariç (y sınırı)
lmP0 = np.einsum("lk,lkd->ld", lm_w, X0[lm_tri])
def lv(P, name): return P[[i for i, t in enumerate(tag) if str(t).startswith(name)]][:, 2].mean()
ce_m, ch_m = lv(lmP0, "eye"), lv(lmP0, "chin"); ce_h, ch_h = lv(lm_tgt, "eye"), lv(lm_tgt, "chin")
Y_EAR = -0.045
sil_i, sil_t = [], []
headv = (X0[:, 2] > ch_m - 0.02) & (X0[:, 1] < Y_EAR)
for tt in np.linspace(0.08, 0.9, 16):
    zm = ch_m + tt * (ce_m - ch_m); zh = ch_h + tt * (ce_h - ch_h)
    mm = np.where(headv & (np.abs(X0[:, 2] - zm) < 0.0015))[0]
    hh = np.where((np.abs(HY[:, 2] - zh) < 0.0008) & (HY[:, 1] < Y_EAR))[0]
    if len(mm) < 4 or len(hh) < 4: continue
    yhf, ymf = HY[hh, 1].min(), X0[mm, 1].min()
    for f_ in (np.argmin, np.argmax):
        j = hh[f_(HY[hh, 0])]
        dep = HY[j, 1] - yhf                       # HY siluet noktasının ön yüzden derinliği
        mm2 = mm[X0[mm, 1] < ymf + dep + 0.002]     # MH'de aynı derinliğe kadar olan köşeler
        if len(mm2) < 2: continue
        i = mm2[f_(X0[mm2, 0])]
        sil_i.append(i); sil_t.append(HY[j])
sil_i = np.array(sil_i); sil_t = np.array(sil_t)
print("silhouette pairs", len(sil_i), "mean dx %.4f" % np.abs(X0[sil_i, 0] - sil_t[:, 0]).mean())
lm_tri = np.vstack([lm_tri, np.c_[sil_i, sil_i, sil_i]]); lm_w = np.vstack([lm_w, np.tile([1.0, 0, 0], (len(sil_i), 1))])
lm_tgt = np.vstack([lm_tgt, sil_t]); tag = np.r_[tag, ["sil"] * len(sil_i)]

# göz yuvası ve ağız içi (MH özgün): yüzey eşlemesine girmez; göz yuvası HY göz küresinin arkasına yaslanır
import json
def inside2d(P, Q):
    x, z = P[:, 0], P[:, 1]; res = np.zeros(len(P), bool)
    for k in range(len(Q)):
        x1, z1 = Q[k]; x2, z2 = Q[(k + 1) % len(Q)]
        res ^= ((z1 > z) != (z2 > z)) & (x < x1 + (z - z1) * (x2 - x1) / (z2 - z1 + 1e-12))
    return res
tg = [str(t) for t in tag]
Sv = D["S"]; s_, R_, t_ = Sv[0], Sv[1:10].reshape(3, 3), Sv[10:13]
EJ = json.load(open(os.path.join(OUT, "eyes_mh.json")))
EYE_BACK = 0.0012; EYE_OFF = {}
near_margin = np.zeros(n, bool)
socket = np.zeros(n, bool); sock_c = np.zeros((n, 3)); sock_r = np.zeros(n)
for side in ("Right", "Left"):
    iu = [i for i, t in enumerate(tg) if t == "eye" + side + "U"]; il = [i for i, t in enumerate(tg) if t == "eye" + side + "L"]
    Qe = np.vstack([lmP0[iu][:, [0, 2]], lmP0[il][::-1][:, [0, 2]]])
    ym = lmP0[iu + il][:, 1].mean()
    m_ = inside2d(X0[:, [0, 2]], Qe) & (X0[:, 1] > ym + 0.001)
    socket |= m_
    fwd_ = np.array(EJ[side]["frame"][2]); fwd_ /= np.linalg.norm(fwd_)
    EYE_OFF[side] = -EYE_BACK * fwd_
    sock_c[m_] = np.array(EJ[side]["c"]) + EYE_OFF[side]; sock_r[m_] = EJ[side]["r"] * 1.01
    # kapak kenarına çok yakın ön yüz köşeleri yüzeye zorlanmaz (kapak içe kıvrılabilsin)
    lmE = lmP0[iu + il]
    near_margin |= np.min(np.linalg.norm(X0[:, None] - lmE[None], axis=2), axis=1) < 0.0015
isl = [i for i, t in enumerate(tg) if t == "slit"]
sl = lmP0[isl]; top_ = lmP0[tg.index("lipTop")]; bot_ = lmP0[tg.index("lipBot")]
xc_, zc_ = sl[:, 0].mean(), sl[:, 2].mean(); hw_ = (sl[:, 0].max() - sl[:, 0].min()) / 2 + 0.002
mouth_in = (((X0[:, 0] - xc_) / hw_) ** 2 + ((X0[:, 2] - zc_) / (0.5 * (top_[2] - bot_[2]))) ** 2 < 1) & (X0[:, 1] > sl[:, 1].mean() + 0.002)
print("socket verts", int(socket.sum()), "mouth interior", int(mouth_in.sum()))

# ön bükülme: yer işaretleri + boyun çapaları üzerinde RBF (phi=r) -> düzgün başlangıç ve Laplace referansı
lmP = np.einsum("lk,lkd->ld", lm_w, X0[lm_tri])
rng = np.random.default_rng(0)
anc = rng.choice(np.where(fixed)[0][X0[fixed, 2] > chin_z - 0.25], 60, replace=False)
P = np.vstack([lmP, X0[anc]]); Dd = np.vstack([lm_tgt - lmP, np.zeros((len(anc), 3))])
m = len(P); Phi = np.linalg.norm(P[:, None] - P[None], axis=2); Qm = np.c_[np.ones(m), P]
Am = np.zeros((m + 4, m + 4)); Am[:m, :m] = Phi + 1e-7 * np.eye(m); Am[:m, m:] = Qm; Am[m:, :m] = Qm.T
sol = np.linalg.solve(Am, np.r_[Dd, np.zeros((4, 3))])
wz = np.clip((X0[:, 2] - (chin_z - 0.10)) / 0.06, 0, 1); wz = wz * wz * (3 - 2 * wz)
PRIOR = X0 + (np.linalg.norm(X0[:, None] - P[None], axis=2) @ sol[:m] + np.c_[np.ones(n), X0] @ sol[m:]) * wz[:, None]
print("prior disp mean %.4f max %.4f" % (np.linalg.norm(PRIOR - X0, axis=1).mean(), np.linalg.norm(PRIOR - X0, axis=1).max()))

# Laplace (tekdüze)
deg = np.bincount(E.ravel(), minlength=n).astype(float)
r = np.r_[E[:, 0], E[:, 1]]; c = np.r_[E[:, 1], E[:, 0]]
Adj = sp.csr_matrix((np.ones(len(r)), (r, c)), shape=(n, n))
L = sp.eye(n) - sp.diags(1 / np.maximum(deg, 1)) @ Adj
delta0 = L @ PRIOR
# yer işareti satırları
rows = np.repeat(np.arange(len(lm_tri)), 3)
B = sp.csr_matrix((lm_w.ravel(), (rows, lm_tri.ravel())), shape=(len(lm_tri), n))
Fx = sp.csr_matrix((np.ones(fixed.sum()), (np.arange(fixed.sum()), np.where(fixed)[0])), shape=(fixed.sum(), n))

kd = KDTree = cKDTree(HY)
kd_hair = cKDTree(HAIR)


def normals(X):
    fn = np.cross(X[T[:, 1]] - X[T[:, 0]], X[T[:, 2]] - X[T[:, 0]])
    vn = np.zeros_like(X)
    for k in range(3): np.add.at(vn, T[:, k], fn)
    return vn / (np.linalg.norm(vn, axis=1)[:, None] + 1e-12)


X = PRIOR.copy()
I3 = sp.identity(3, format="csr")
W_SIL = 6.0
lmw = np.where(np.array([str(t) for t in tag]) == "sil", W_SIL, W_LM)
for it, (al, dm) in enumerate(zip(ALPHA, DMAX)):
    N = normals(X)
    outw = (N * (X - hc)).sum(1) > 0.3 * np.linalg.norm(X - hc, axis=1)
    cand = np.where(face & outw & ~socket & ~mouth_in & ~near_margin)[0]
    d, j = kd.query(X[cand])
    ok = (d < dm) & ((N[cand] * HYN[j]).sum(1) > 0.5)
    ci, cj = cand[ok], j[ok]
    nc = HYN[cj]
    # düzleme uzaklık satırları (3n bilinmeyen: x blok, y blok, z blok)
    m_ = len(ci)
    Pp = sp.csr_matrix((nc.T.ravel(), (np.tile(np.arange(m_), 3), np.r_[ci, n + ci, 2 * n + ci])), shape=(m_, 3 * n))
    bp = (nc * HY[cj]).sum(1)
    # zayıf noktadan noktaya (kaymayı sınırlar)
    Sp = sp.kron(I3, sp.csr_matrix((np.ones(m_), (np.arange(m_), ci)), shape=(m_, n)))
    si = np.where(socket)[0]
    v_ = X[si] - sock_c[si]; sock_t = sock_c[si] + v_ / (np.linalg.norm(v_, axis=1)[:, None] + 1e-12) * sock_r[si, None]
    Ss = sp.kron(I3, sp.csr_matrix((np.ones(len(si)), (np.arange(len(si)), si)), shape=(len(si), n)))
    pr = np.where(~fixed)[0]
    pw = np.where(face[pr], 0.0, W_PRIOR)
    Pm = sp.csr_matrix((pw, (np.arange(len(pr)), pr)), shape=(len(pr), n))
    Bw = sp.diags(lmw) @ B
    blocks = [al * sp.kron(I3, L), sp.kron(I3, Bw), W_DATA * Pp, 0.15 * Sp, W_DATA * Ss, W_FIX * sp.kron(I3, Fx), sp.kron(I3, Pm)]
    rhs = [al * delta0.T.ravel(), (lmw[:, None] * lm_tgt).T.ravel(), W_DATA * bp, 0.15 * HY[cj].T.ravel(),
           W_DATA * sock_t.T.ravel(), W_FIX * X0[fixed].T.ravel(), (pw[:, None] * PRIOR[pr]).T.ravel()]
    A = sp.vstack(blocks).tocsc(); b = np.concatenate(rhs)
    sol = factorized((A.T @ A).tocsc())(A.T @ b)
    X = sol.reshape(3, n).T
    lr = np.linalg.norm(B @ X - lm_tgt, axis=1)
    dr = np.abs(((X[ci] - HY[cj]) * nc).sum(1))
    print("it %d alpha %g data %d plane_res %.4f lm_res mean %.4f max %.4f" % (it, al, m_, dr.mean(), lr[lmw == W_LM].mean(), lr.max()))

# saç kabuğunun dışına taşan baş köşeleri (yüz dışı): en yakın saç noktasının içine çek
dh, jh = cKDTree(HAIR).query(X)
print("disp mean %.4f max %.4f" % (np.linalg.norm(X - X0, axis=1).mean(), np.linalg.norm(X - X0, axis=1).max()))
np.savez_compressed(os.path.join(OUT, "mh_fit_out.npz"), X=X, S=D["S"], eye_off_Right=EYE_OFF["Right"], eye_off_Left=EYE_OFF["Left"])
print("OK")

def tri_n(X):
    f = np.cross(X[T[:, 1]] - X[T[:, 0]], X[T[:, 2]] - X[T[:, 0]])
    return f / (np.linalg.norm(f, axis=1)[:, None] + 1e-15)
flip = (tri_n(X) * tri_n(X0)).sum(1) < 0
fc = X[T[flip]].mean(1)
print("flipped tris", int(flip.sum()))
for p in fc[np.argsort(fc[:, 2])][::max(1, len(fc) // 25)]:
    print("  flip at", p.round(4))
