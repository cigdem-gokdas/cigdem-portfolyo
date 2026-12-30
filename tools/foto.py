"""Projelerin ekran görüntülerini pencereye hazırlar -> assets/proje/<ad>.webp

    python3 tools/foto.py goruntu.png projeler-yeni-proje          # yatay: 1120x700, üstten kırpar
    python3 tools/foto.py telefon.png projeler-yeni-proje        # dik: telefon ekranı, 520 genişlik
    python3 tools/foto.py cizim.png acik-kaynak-x --sigdir         # kırpmaz, zeminle tamamlar
Sonra content/site.json'da o projeye "foto": "projeler-yeni-proje" yaz. Pillow gerekir.
"""
import argparse
from pathlib import Path

from PIL import Image, ImageOps

p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
p.add_argument("kaynak")
p.add_argument("ad")
p.add_argument("--sigdir", action="store_true")
p.add_argument("--zemin", default="#fff6f3")
p.add_argument("--orta", type=float, default=0.0, help="dikey kırpma yeri: 0 üst, 0.5 orta")
a = p.parse_args()
r = ImageOps.exif_transpose(Image.open(a.kaynak)).convert("RGBA")
duz = Image.new("RGBA", r.size, a.zemin)
duz.alpha_composite(r)
r = duz.convert("RGB")
if r.height > r.width * 1.5:                                 # telefon ekranı
    r = ImageOps.fit(r, (520, 1126), Image.LANCZOS, centering=(0.5, 0))
elif a.sigdir:
    r = ImageOps.pad(r, (1120, 700), Image.LANCZOS, color=a.zemin)
else:
    r = ImageOps.fit(r, (1120, 700), Image.LANCZOS, centering=(0.5, a.orta))
hedef = Path(__file__).resolve().parents[1] / "assets/proje" / f"{a.ad}.webp"
hedef.parent.mkdir(parents=True, exist_ok=True)
r.save(hedef, quality=82, method=6)
print(hedef.name, r.size, f"{hedef.stat().st_size // 1024} KB")
