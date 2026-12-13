"""Göz/ağız kesiti: verilen x düzlemine yakın köşeleri (gövde, göz, HY) npz'ye dök. Argüman: blend x [genişlik]"""
import bpy, os, sys, traceback
import numpy as np
OUT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out"))
a = sys.argv[sys.argv.index("--") + 1:]
try:
    bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, a[0]))
    x0 = float(a[1]); w = float(a[2]) if len(a) > 2 else 0.0006
    res = {}
    for o in bpy.data.objects:
        if o.type != "MESH": continue
        n = len(o.data.vertices); M = np.array(o.matrix_world)
        co = np.empty(n * 3); o.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        m = np.abs(co[:, 0] - x0) < w * (3 if o.name == "HY3" else 1)
        res[o.name.replace(".", "_")] = co[m]
    np.savez(os.path.join(OUT, "section.npz"), **res)
    open(os.path.join(OUT, "mh_section.log"), "w").write("OK\n")
except Exception:
    open(os.path.join(OUT, "mh_section.log"), "w").write(traceback.format_exc())
