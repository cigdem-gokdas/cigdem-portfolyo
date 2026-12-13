"""Referans çizimi Hunyuan önden render'ına hizalar (MediaPipe yüz noktaları, benzerlik dönüşümü).

Çalıştırma (mediapipe + opencv olan bir Python ile):
  python tools/avatar/v2/hair_align.py --model face_landmarker.task --ref tools/avatar/ref/cigdem_ref.jpg
Girdi: tools/avatar/out/hair_front.png. Çıktılar: tools/avatar/out/hair_ref_aligned.png (render ile aynı piksel ızgarası),
hair_align_check.jpg (üst üste bindirme).
"""
import argparse, os
import cv2
import numpy as np
import mediapipe as mp

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, "..", "out"))
ap = argparse.ArgumentParser(); ap.add_argument("--model", required=True); ap.add_argument("--ref"); ap.add_argument("--prefix", default="hair")
ap.add_argument("--landmarks", nargs=2, metavar=("GORSEL", "CIKTI_NPY"), help="yalnız yüz noktalarını yaz (avatar render'ı için)")
a = ap.parse_args()

opts = mp.tasks.vision.FaceLandmarkerOptions(base_options=mp.tasks.BaseOptions(model_asset_path=a.model), num_faces=1)
det = mp.tasks.vision.FaceLandmarker.create_from_options(opts)


def lms(img):
    r = det.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(img, cv2.COLOR_BGR2RGB)))
    if not r.face_landmarks: raise SystemExit("yüz bulunamadı")
    h, w = img.shape[:2]
    return np.array([[p.x * w, p.y * h] for p in r.face_landmarks[0]])


if a.landmarks:
    np.save(a.landmarks[1], lms(cv2.imread(a.landmarks[0]))); print("landmarks ->", a.landmarks[1]); raise SystemExit
ref = cv2.imread(a.ref); ren = cv2.imread(os.path.join(OUT, a.prefix + "_front.png"))
L1, L2 = lms(ref), lms(ren)
# sağlam noktalar: yüz ovali, gözler, burun, ağız köşeleri (çizimde göz/ağız oranları abartılı olabilir; RANSAC)
M, inl = cv2.estimateAffinePartial2D(L1, L2, method=cv2.RANSAC, ransacReprojThreshold=6)
err = np.linalg.norm((L1 @ M[:, :2].T + M[:, 2]) - L2, axis=1)
print("ölçek", round(float(np.hypot(*M[0, :2])), 4), "inlier", int(inl.sum()), "/", len(L1), "hata medyan px", round(float(np.median(err)), 2))
H, W = ren.shape[:2]
al = cv2.warpAffine(ref, M, (W, H), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0))
cv2.imwrite(os.path.join(OUT, a.prefix + "_ref_aligned.png"), al)
np.save(os.path.join(OUT, a.prefix + "_ref2render.npy"), M)
np.save(os.path.join(OUT, a.prefix + "_lm_render.npy"), L2)   # render pikselinde 478 yüz noktası
# piksel etiketleri: 0 saç, 1 ten, 2 siyah üst, -1 belirsiz
px = al.astype(np.float32)[..., ::-1] / 255
mx_, mn_ = px.max(2), px.min(2); V = mx_; S = np.where(mx_ > 1e-4, (mx_ - mn_) / (mx_ + 1e-6), 0)
r, g, b = px[..., 0], px[..., 1], px[..., 2]
hue = np.degrees(np.arctan2(np.sqrt(3) * (g - b), 2 * r - g - b)) % 360
hair = ((V < 0.62) & (V > 0.1) & (S > 0.25)) | ((S > 0.5) & (hue > 18) & (hue < 42) & (V < 0.85))
skin = ((V >= 0.6) & ~hair).astype(np.uint8)
skin = cv2.morphologyEx(skin, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
ff = skin.copy(); msk = np.zeros((H + 2, W + 2), np.uint8); cv2.floodFill(ff, msk, (0, 0), 1)
skin = (skin | (1 - ff)).astype(bool)                  # ten içindeki delikler (göz, kaş, ağız)
dark = V <= 0.1
rows = np.where(dark.mean(1) > 0.25)[0]; rows = rows[rows > H * 0.6]
top_line = int(rows.min()) if len(rows) else H
lab = np.full((H, W), -1, np.int8)
lab[hair & ~skin] = 0; lab[skin] = 1
yy = np.arange(H)[:, None]
lab[dark & ~skin & (yy < top_line - 8)] = 0; lab[dark & ~skin & (yy >= top_line - 8)] = 2
np.save(os.path.join(OUT, a.prefix + "_labimg.npy"), lab)
print("top_line", top_line)
cv2.imwrite(os.path.join(OUT, a.prefix + "_align_check.jpg"), cv2.addWeighted(al, 0.55, ren, 0.45, 0))
