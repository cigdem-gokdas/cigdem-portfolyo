"""Önizlemeleri tek resimde toplar: python3 sheet.py ad1 ad2 ..."""
import sys
from pathlib import Path
from PIL import Image
O = Path(__file__).parent / "out"
ims = [Image.open(O / f"look_{n.replace(':', '_').replace('+', '_').replace('=', '')}.png").convert("RGB") for n in sys.argv[1:]]
c = 2 if len(ims) <= 4 else 4
s = 620 if c == 2 else 400
w = Image.new("RGB", (c * s, -(-len(ims) // c) * s))
for k, i in enumerate(ims):
    w.paste(i.resize((s, s)), (k % c * s, k // c * s))
w.save(O / "sheet.png")
