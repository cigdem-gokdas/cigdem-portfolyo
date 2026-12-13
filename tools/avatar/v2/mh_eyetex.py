"""Göz çevresi doku temizliği (sistem Python): Hunyuan'dan pişen kirpik/sklera izlerini tenle doldurur,
üst kapağa temiz eyeliner (dış köşede kanatlı) ve alta hafif çizgi çizer.
Girdi: out/mh_skin.png, out/mh_texpos.npy, out/mh_fit_in.npz   Çıktı: out/mh_skin_final.png"""
import os
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

OUT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out"))
LINER = np.array([0.0, 1.0, 0.0]) if os.environ.get("DBG") else np.array([0.16, 0.09, 0.07])
img = np.asarray(Image.open(os.path.join(OUT, "mh_skin.png")).convert("RGB"), np.float32) / 255
P = np.load(os.path.join(OUT, "mh_texpos.npy"))[::-1]          # Blender pikselleri alttan yukarı
FI = np.load(os.path.join(OUT, "mh_fit_in.npz")); tag = [str(t) for t in FI["tag"]]; LT = FI["lm_tgt"]
valid = np.isfinite(P[..., 0])
fill_m = np.zeros(img.shape[:2], np.float32); liner = np.zeros_like(fill_m); scl = np.zeros_like(fill_m); side_col = np.zeros_like(img)


def dense(Q, k=40):
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]
    s = np.linspace(0, t[-1], len(Q) * k)
    return np.c_[[np.interp(s, t, Q[:, d]) for d in range(3)]].T, s / t[-1]


def ss(e0, e1, x):
    u = np.clip((x - e0) / (e1 - e0), 0, 1); return u * u * (3 - 2 * u)


ys, xs = np.where(valid); V = P[ys, xs]
# kapak maskesi: göz kırpmada hareket eden köşeler (en yakın köşe üzerinden)
X = np.load(os.path.join(OUT, "mh_fit_out.npz"))["X"]
K = np.load(os.path.join(OUT, "mh_keys_dt.npz")); kn = [str(x) for x in K["names"]]
mag = np.maximum(np.linalg.norm(K["D"][kn.index("eyeBlinkLeft")], axis=1), np.linalg.norm(K["D"][kn.index("eyeBlinkRight")], axis=1))
vw = ss(0.0003, 0.0015, mag)
kdx = cKDTree(X); dd_, iv = kdx.query(V)
lid_w = vw[iv] * (dd_ < 0.004)
for side in ("Left", "Right"):
    U = LT[[i for i, t in enumerate(tag) if t == "eye" + side + "U"]]
    L = LT[[i for i, t in enumerate(tag) if t == "eye" + side + "L"]]
    # dış köşe: burun ortasından uzak olan uç
    mid = LT[tag.index("nose"), 0]
    if abs(U[0, 0] - mid) < abs(U[-1, 0] - mid): U = U[::-1]
    if abs(L[0, 0] - mid) < abs(L[-1, 0] - mid): L = L[::-1]
    Ud, ua = dense(U); Ld, la = dense(L)
    du, iu = cKDTree(Ud).query(V); dl, il = cKDTree(Ld).query(V)
    near = np.minimum(du, dl)
    # eyeliner için önden (x,z) mesafe: kapak kıvrımı yer işaretinin birkaç mm önünde duruyor
    du2, iu2 = cKDTree(Ud[:, [0, 2]]).query(V[:, [0, 2]]); dl2, il2 = cKDTree(Ld[:, [0, 2]]).query(V[:, [0, 2]])
    dyu = V[:, 1] - Ud[iu2, 1]; dyl = V[:, 1] - Ld[il2, 1]
    du2 = np.where((dyu > -0.009) & (dyu < 0.004), du2, 1.0); dl2 = np.where((dyl > -0.006) & (dyl < 0.004), dl2, 1.0)
    # temizlenecek bölge: kapak çizgilerine 3.5 mm (dışa doğru 5.5 mm'de söner)
    f = np.maximum(1 - ss(0.0025, 0.004, near), lid_w * (near < 0.02))
    fill_m[ys, xs] = np.maximum(fill_m[ys, xs], f)
    # bu gözün ten/far rengi: üst kapak çizgisinin 5-9 mm üstü, maskesiz bant (3B)
    band = (dl > 0.007) & (dl < 0.011) & (V[:, 2] < Ld[:, 2].min() - 0.004) & (f < 0.05)
    col = np.median(img[ys[band], xs[band]], axis=0) * np.array([1.0, 0.96, 0.95])
    sel = f > 0.01
    side_col[ys[sel], xs[sel]] = col
    print(side, "lid colour", col.round(3), "band", int(band.sum()))
    # üst eyeliner: içte 0.35 mm, dışta 1.1 mm kalınlık; kanat dış köşeden 3 mm
    a = ua[iu2]                                   # 0 dış -> 1 iç
    above = (V[:, 2] - Ud[iu, 2]) > -0.0003
    w = 0.0007 + 0.0008 * (1 - a) ** 1.5
    o_ = np.argsort(Ld[:, 0]); zlow = np.interp(V[:, 0], Ld[o_, 0], Ld[o_, 2])
    xin = (V[:, 0] > Ud[:, 0].min() + 0.0005) & (V[:, 0] < Ud[:, 0].max() - 0.0005)
    inside_u = (V[:, 2] < Ud[iu2, 2]) & (V[:, 2] > zlow) & xin & (dyu < -0.0008) & (du2 < 0.005)      # sarkan kapak kenarı (önde)
    lu = np.maximum((1 - ss(w * 0.75, w, du2)) * (V[:, 2] > Ud[iu2, 2] - 0.0004), inside_u)
    oc = Ud[0]; dir_ = Ud[0] - Ud[12]; dir_ /= np.linalg.norm(dir_)
    wing_t = (V - oc) @ dir_
    wing_c = oc + np.clip(wing_t, 0, 0.003)[:, None] * (dir_ + np.array([0, 0, 0.45]))
    wd = np.linalg.norm(V - wing_c, axis=1); ww = 0.0013 * (1 - np.clip(wing_t / 0.003, 0, 1))
    lw = (wing_t > 0) * (1 - ss(ww * 0.6, ww + 1e-5, wd))
    inside_l = (V[:, 2] > Ld[il2, 2]) & xin & (dyl < -0.0005) & (dl2 < 0.003)
    ll = 0.7 * np.maximum((1 - ss(0.0004, 0.0007, dl2)) * (V[:, 2] < Ld[il2, 2] + 0.0003), inside_l) * ss(0.0, 0.3, 1 - la[il2])
    o2 = np.argsort(Ud[:, 0]); zup = np.interp(V[:, 0], Ud[o2, 0], Ud[o2, 2])
    xr = (V[:, 0] > Ud[:, 0].min() - 0.001) & (V[:, 0] < Ud[:, 0].max() + 0.001)
    inner = xr & (V[:, 2] < zup + 0.0005) & (V[:, 2] > zlow - 0.0005) & (dyu > 0.0003) & (np.minimum(du, dl) < 0.008)
    scl[ys, xs] = np.maximum(scl[ys, xs], inner.astype(np.float32))
    liner[ys, xs] = np.maximum(liner[ys, xs], np.maximum(np.maximum(lu, lw), ll))

# tenle doldur: maskesiz piksellerden çok ölçekli normalize bulanıklık
known = (valid & (fill_m < 0.05)).astype(np.float32)
y0, y1 = np.where(fill_m.any(1))[0][[0, -1]]; x0, x1 = np.where(fill_m.any(0))[0][[0, -1]]
pad = 160; sl = np.s_[max(y0 - pad, 0):y1 + pad, max(x0 - pad, 0):x1 + pad]
C = img[sl]; filled = side_col[sl]
fm = np.clip(gaussian_filter(fill_m[sl], 5) * 1.3, 0, 1)[..., None]
filled = np.stack([gaussian_filter(filled[..., c] * (fill_m[sl] > 0.01), 5) for c in range(3)], -1) /     np.maximum(gaussian_filter((fill_m[sl] > 0.01).astype(np.float32), 5), 1e-4)[..., None]
C = C * (1 - fm) + filled * fm
sm = gaussian_filter(scl[sl], 1.5)[..., None]
C = C * (1 - sm) + np.array([0.80, 0.70, 0.68]) * sm
lm = liner[sl][..., None]
C = C * (1 - lm) + LINER * lm
img[sl] = C
# gövde (Hunyuan'ın görmediği kol/bacak) düz dolgu rengi -> yanak tonu
fillc = np.array([0.769, 0.502, 0.439])
flat = valid & (np.abs(img - fillc).max(-1) < 3 / 255)
img[flat] = np.array([0.93, 0.62, 0.53])
print("body fill texels", int(flat.sum()))
# çene altı: deriye pişmiş saç rengi -> ten (altın kolye korunur)
import colorsys
low = valid & ((P[..., 2] < 1.205) | ((P[..., 1] > -0.02) & (P[..., 2] < 1.32)))
yy, xx = np.where(low); cc = img[yy, xx]
mx = cc.max(1); mn = cc.min(1); v_ = mx; s_ = (mx - mn) / np.maximum(mx, 1e-6)
r_, g_, b_ = cc.T
h_ = np.where(mx == r_, ((g_ - b_) / np.maximum(mx - mn, 1e-6)) / 6 % 1, 0.3)
skinlike = (h_ < 0.07) & (s_ > 0.15) & (s_ < 0.65) & (v_ > 0.55)
gold = (h_ > 0.07) & (h_ < 0.17) & (v_ > 0.6) & (s_ > 0.25)
bad = ~(skinlike | gold)
badm = np.zeros(valid.shape, np.float32); badm[yy[bad], xx[bad]] = 1
badm = np.clip(gaussian_filter(badm, 2) * 1.5, 0, 1) * low
img = img * (1 - badm[..., None]) + np.array([0.93, 0.62, 0.53]) * badm[..., None]
print("below-chin non-skin texels", int(bad.sum()))
# gövde teni yüzle eşitlensin: yüz ışığa dönük olduğu için daha açık/az doygun görünür;
# çene altını aynı algılanan tona çek (çeneden 3 cm'de yumuşak geçiş)
GAIN = np.array([1.03, 1.12, 1.14])
gw = np.where(valid, ss(1.235, 1.205, np.nan_to_num(P[..., 2], nan=9.0)), 0.0)[..., None]
img = np.clip(img * (1 + (GAIN - 1) * gw), 0, 1)
print("body gain applied", GAIN)
Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(OUT, "mh_skin_final.png"))
print("fill texels", int((fill_m > 0.5).sum()), "liner texels", int((liner > 0.5).sum()))
print("OK")
