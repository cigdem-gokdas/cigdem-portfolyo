"""Hunyuan'a gidecek saç-yalnız görsel: hizalanmış çizim + etiket maskesi (hair_mask_render.py) -> out/hair_only.png,
out/hair_only_box.json (ön plan kutusu, render pikseli). Mavi arka plan, kulak/ten, alttaki siyah üst ve tepedeki
gri kalıntılar temizlenir. Çalıştırma: python tools/avatar/v2/hair_only_input.py (opencv + numpy)"""
import json, os
import cv2
import numpy as np
OUT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out"))
al = cv2.imread(os.path.join(OUT, "hair_ref_aligned.png")); mk = cv2.imread(os.path.join(OUT, "hair_mask.png"))
hair = (mk[..., 2] > 128) & (mk[..., 1] < 100) & (mk[..., 0] < 100)
im = al.astype(np.float32) / 255
b, g, r = im[..., 0], im[..., 1], im[..., 2]
mx, mn = im.max(2), im.min(2); V = mx; S = (mx - mn) / (mx + 1e-6)
H = im.shape[0]; yy = np.arange(H)[:, None] / H
bad = (b > r * 0.95) | ((V < 0.09) & (yy > 0.86)) | ((V > 0.62) & (S < 0.55) & (r > g * 1.15)) | ((S < 0.3) & (yy < 0.15))
keep = (hair & ~bad).astype(np.uint8)
keep = cv2.morphologyEx(keep, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
nl, cc, st, _ = cv2.connectedComponentsWithStats(keep)
big = np.zeros_like(keep)
for i in range(1, nl):
    if st[i, cv2.CC_STAT_AREA] > 3000: big[cc == i] = 1
big = cv2.morphologyEx(big, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)).astype(bool)
ys, xs = np.nonzero(big); oy, ox = max(0, ys.min() - 20), max(0, xs.min() - 20)
out = np.full_like(al, 255); out[big] = al[big]
out = out[oy:ys.max() + 20, ox:xs.max() + 20]
W = out.shape[1]; out[:, :70] = 255; out[:, W - 70:] = 255
cv2.imwrite(os.path.join(OUT, "hair_only.png"), out)
fy, fx = np.nonzero(out.min(2) < 245)
json.dump({"x0": int(fx.min() + ox), "x1": int(fx.max() + 1 + ox), "y0": int(fy.min() + oy), "y1": int(fy.max() + 1 + oy)},
          open(os.path.join(OUT, "hair_only_box.json"), "w"))
print("hair_only", out.shape)
