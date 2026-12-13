"""MH şablonundan önden ortografik kırpmalar (yer işareti okumak için). Argümanlar: ad cx cz boy[m] [px]
Piksel->dünya: x = cx - boy/2 + px*boy/N, z = cz + boy/2 - py*boy/N"""
import bpy, os, sys, math, traceback
OUT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out"))
a = sys.argv[sys.argv.index("--") + 1:]
L = os.path.join(OUT, "mh_crops.log")
try:
    bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "mh_template.blend"))
    sc = bpy.context.scene
    N = int(a[4]) if len(a) > 4 else 800
    cam = sc.camera
    for i in range(0, len(a) - 3, 5) if False else [0]:
        pass
    name, cx, cz, size = a[0], float(a[1]), float(a[2]), float(a[3])
    cam.data.ortho_scale = size; cam.location = (cx, -1.0, cz)
    sc.render.resolution_x = sc.render.resolution_y = N
    sc.render.filepath = os.path.join(OUT, "mh_%s.png" % name)
    bpy.ops.render.render(write_still=True)
    open(L, "w").write("OK\n")
except Exception:
    open(L, "w").write(traceback.format_exc())
