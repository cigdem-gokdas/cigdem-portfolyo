"""Hiç değişmeyen hareket kanallarını atar (ölçek ve kalça dışındaki konumlar): python3 slim.py giriş.glb çıkış.glb"""
import json
import struct
import sys

b = open(sys.argv[1], "rb").read()
n = struct.unpack("<I", b[12:16])[0]
g, geri = json.loads(b[20:20 + n]), b[20 + n:]


def sabit(i):
    e = g["accessors"][i]
    v = g["bufferViews"][e["bufferView"]]
    k = {"VEC3": 3, "VEC4": 4}[e["type"]]
    o = 8 + v.get("byteOffset", 0) + e.get("byteOffset", 0)
    d = struct.unpack_from(f"<{e['count'] * k}f", geri, o)
    return all(abs(d[j] - d[j % k]) < 1e-5 for j in range(len(d)))


once = son = 0
for a in g["animations"]:
    kal = [c for c in a["channels"] if c["target"]["path"] == "rotation" or not sabit(a["samplers"][c["sampler"]]["output"]) or g["nodes"][c["target"]["node"]]["name"] == "Hips"]
    once += len(a["channels"]); son += len(kal)
    a["samplers"] = [a["samplers"][c["sampler"]] for c in kal]
    for i, c in enumerate(kal): c["sampler"] = i
    a["channels"] = kal
print("kanal", once, "->", son)
j = json.dumps(g, separators=(",", ":")).encode()
j += b" " * (-len(j) % 4)
open(sys.argv[2], "wb").write(struct.pack("<4sIII4s", b"glTF", 2, 20 + len(j) + len(geri), len(j), b"JSON") + j + geri)
