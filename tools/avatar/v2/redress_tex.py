"""Giysi dokuları: female_casualsuit01 tişörtü logosuz siyah örgüye çevrilir (kot olduğu gibi kalır),
shoes04 çorap parçası siyaha çekilir. Kaynak: MPFB kullanıcı veri klasörü (MakeHuman CC0).

Saç: Hunyuan dokusundaki gri ve ten rengi (pembe) lekeler sıcak kahveye çekilir (parlaklık korunur, açık yerler karamel
röfle olur). Kaynak: verilen avatar GLB'sindeki 'HairColor' görüntüsü.

Çalıştırma: python3 tools/avatar/v2/redress_tex.py <mpfb_data_dir> <avatar.glb>
Çıktılar: tools/avatar/out/tex_suit_diffuse.png, tex_shoes_diffuse.png, tex_hair_diffuse.png
"""
import os, sys
import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, "..", "out"))
DATA = sys.argv[1]
TEE = np.array([0.055, 0.052, 0.050])     # siyah pamuk (sRGB)
SOCK = np.array([0.06, 0.06, 0.065])


def load(p):
    return np.asarray(Image.open(p).convert("RGB")).astype(np.float32) / 255


def hf(lum, r):
    """yüksek frekans (örgü/kırışık ayrıntısı), logo/şerit gibi büyük lekeler gider"""
    im = Image.fromarray(np.clip(lum * 255, 0, 255).astype(np.uint8))
    lo = np.asarray(im.filter(ImageFilter.GaussianBlur(r))).astype(np.float32) / 255
    return lum - lo


def suit():
    a = load(os.path.join(DATA, "clothes/female_casualsuit01/female_casualsuit01_diffuse.png"))
    H, W, _ = a.shape
    bg = np.abs(a - a[5, 5]).sum(2) < 0.06
    yy, xx = np.mgrid[0:H, 0:W] / np.array([H, W])[:, None, None]
    # adalar: tişört panelleri üstte, kollar sağ altta; kot adaları sol altta (merkezi x<0.7)
    from scipy import ndimage
    lab, n = ndimage.label(~bg)
    shirt = np.zeros_like(bg)
    for i, sl in enumerate(ndimage.find_objects(lab), 1):
        cy = (sl[0].start + sl[0].stop) / 2 / H; cx = (sl[1].start + sl[1].stop) / 2 / W
        if (sl[0].stop - sl[0].start) * (sl[1].stop - sl[1].start) < 2000: continue
        if cy < 0.43 or (cx > 0.72 and cy > 0.55): shirt |= lab == i
    lum = a @ np.array([0.299, 0.587, 0.114], np.float32)
    # temiz bir örgü parçası (sol panel ortası) döşenir: logo/turuncu şerit ayrıntısı taşınmaz
    py, px = int(0.22 * H), int(0.12 * W); s = 192
    patch = hf(lum, 6)[py:py + s, px:px + s]
    patch = np.concatenate([patch, patch[:, ::-1]], 1); patch = np.concatenate([patch, patch[::-1]], 0)
    tile = np.tile(patch, (H // patch.shape[0] + 1, W // patch.shape[1] + 1))[:H, :W]
    # kumaşın büyük kırışık/gölge bilgisi (logo dışı) hafifçe korunur
    shade = np.asarray(Image.fromarray((lum * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(24))).astype(np.float32) / 255
    shade = np.clip(shade / (np.median(shade[shirt]) + 1e-6), 0.8, 1.15)
    col = TEE[None, None, :] * (1 + 2.2 * tile[..., None]) * shade[..., None]
    m = np.asarray(Image.fromarray((shirt * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))).astype(bool)
    out = np.where(m[..., None], col, a)
    Image.fromarray(np.clip(out * 255, 0, 255).astype(np.uint8)).save(os.path.join(OUT, "tex_suit_diffuse.png"))


def shoes():
    a = load(os.path.join(DATA, "clothes/shoes04/shoes04_diffuse.png"))
    H, W, _ = a.shape
    yy, xx = np.mgrid[0:H, 0:W] / np.array([H, W])[:, None, None]
    sock = (xx > 0.82) & (yy < 0.28) & (a.mean(2) > 0.4)
    lum = a.mean(2)
    col = SOCK[None, None, :] * (1 + 1.5 * hf(lum, 4))[..., None]
    m = np.asarray(Image.fromarray((sock * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))).astype(bool)
    out = np.where(m[..., None], col, a)
    Image.fromarray(np.clip(out * 255, 0, 255).astype(np.uint8)).save(os.path.join(OUT, "tex_shoes_diffuse.png"))


def hair(glb):
    import io, json, struct, colorsys
    b = open(glb, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20 + n])
    bin0 = 20 + n + 8
    im = next(i for i in j["images"] if i.get("name") == "HairColor")
    bv = j["bufferViews"][im["bufferView"]]
    a = np.asarray(Image.open(io.BytesIO(b[bin0 + bv.get("byteOffset", 0): bin0 + bv.get("byteOffset", 0) + bv["byteLength"]])).convert("RGB")).astype(np.float32) / 255
    mx = a.max(2); mn = a.min(2); v = mx
    s_ = np.where(mx > 1e-4, (mx - mn) / (mx + 1e-6), 0)
    # hedef: koyu kökler #3a2418 civarı, açık yerler karamel #a8774a; ton 24-30°, doygunluk parlaklıkla azalır
    hue = (24 + 8 * np.clip(v, 0, 1)) / 360
    sat = np.clip(0.68 - 0.18 * v, 0.45, 0.7)
    sat = np.maximum(sat, np.minimum(s_, 0.75)) * (v > 0.02)
    val = np.clip(v * 0.92, 0, 0.72)            # beyazımsı lekeler karamel olur, parlamaz
    hsv = np.stack([hue, sat, val], -1)
    import matplotlib.colors as mc
    out = mc.hsv_to_rgb(hsv)
    Image.fromarray(np.clip(out * 255, 0, 255).astype(np.uint8)).save(os.path.join(OUT, "tex_hair_diffuse.png"))


suit(); shoes()
if len(sys.argv) > 2: hair(sys.argv[2])
print("OK")
