"""MakeHuman brown_eye.png (CC0) dokusundan koyu kahve, biraz büyütülmüş irisli göz dokusu üretir.
Kullanım: python3 tools/avatar/make_eye_texture.py <brown_eye.png> <çıktı.png>
"""
import sys
import cv2
import numpy as np

raw = cv2.imread(sys.argv[1], cv2.IMREAD_UNCHANGED)
alpha = raw[..., 3:4] if raw.shape[2] == 4 else None
src = raw[..., :3].astype(np.float32) / 255.0
H, W = src.shape[:2]
out = src.copy()

# Sclera: kırmızı damarları azalt, hafif sıcak beyaz
gray = cv2.cvtColor(src, cv2.COLOR_BGR2GRAY)[..., None]
sclera = 0.55 * src + 0.45 * np.concatenate([gray * 0.97, gray * 0.98, gray * 1.0], axis=2)
out = np.clip(0.3 * sclera * 1.04 + 0.7 * np.array([0.93, 0.95, 0.97], np.float32), 0, 1)   # BGR: sıcak beyaz sklera

# Göz bebeklerini bul (en koyu iki bölge)
dark = (gray[..., 0] < 0.12).astype(np.uint8)
n, lab, stats, cents = cv2.connectedComponentsWithStats(dark)
order = np.argsort(-stats[1:, cv2.CC_STAT_AREA])[:2] + 1
SCALE = 1.85          # iris büyütme
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
for i in order:
    cx, cy = cents[i]
    # iris yarıçapı: bebekten dışa doğru sclera parlaklığına çıkana kadar
    r = 10
    while r < 300 and gray[int(cy), min(W - 1, int(cx + r)), 0] < 0.55:
        r += 1
    R = r
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    R2 = R * SCALE
    m = d < R2 + 6
    # yeni irisi eskisinden ölçekleyerek örnekle
    mapx = (cx + (xx - cx) / SCALE).astype(np.float32)
    mapy = (cy + (yy - cy) / SCALE).astype(np.float32)
    scaled = cv2.remap(src, mapx, mapy, cv2.INTER_LINEAR)
    lum = cv2.cvtColor(scaled, cv2.COLOR_BGR2GRAY)
    # renk paleti: koyu çikolata kahve, bebeğe yakın amber halka (BGR)
    t = np.clip(d / R2, 0, 1)[..., None]
    # çizgi film iris: dış #7A4A25 -> iç #B07A45 degrade (BGR, 0-1), koyu limbal halka, siyah bebek, beyaz ışık noktası
    outer = np.array([0x25, 0x4A, 0x7A], np.float32) / 255
    inner = np.array([0x45, 0x7A, 0xB0], np.float32) / 255
    # radyal çizgiler için hafif doku (kaynağın parlaklığı)
    streak = (0.9 + 0.2 * lum[..., None])
    col = (inner * (1 - np.clip(t / 0.95, 0, 1)) + outer * np.clip(t / 0.95, 0, 1)) * streak
    limbal = np.clip((t - 0.80) / 0.20, 0, 1)
    col = col * (1 - 0.8 * limbal)
    pupil = np.clip(1 - (d[..., None] - R2 * 0.31) / 3, 0, 1)
    col = col * (1 - pupil) + np.array([0.01, 0.01, 0.012]) * pupil
    # catchlight: üst-sağda büyük, alt-solda küçük
    for (ox, oy, rr, k) in ((0.38, -0.38, 0.17, 1.0), (-0.30, 0.34, 0.07, 0.7)):
        dd = np.sqrt((xx - (cx + ox * R2)) ** 2 + (yy - (cy + oy * R2)) ** 2)
        hl = np.clip(1 - (dd - rr * R2) / 2.5, 0, 1)[..., None] * k
        col = col * (1 - hl) + hl
    a = np.clip((R2 + 3 - d) / 6, 0, 1)[..., None] * m[..., None]
    out = out * (1 - a) + col * a

res = np.clip(out * 255, 0, 255).astype(np.uint8)
if alpha is not None:
    res = np.concatenate([res, alpha], axis=2)
cv2.imwrite(sys.argv[2], res)
print('ok', sys.argv[2])
