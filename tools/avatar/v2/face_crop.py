"""hy3_stylized.blend'den yüzün yüksek çözünürlüklü, ışıksız (düz doku) ortografik önden görüntüsü.
Yer işaretlerini (göz kenarı, dudak çizgisi) piksel olarak okumak için.

Çalıştırma: blender -b -P tools/avatar/v2/face_crop.py
Çıktı: tools/avatar/out/face_crop.png (1024 px) — px -> dünya: x = X0 + px*S, z = Z1 - py*S
"""
import bpy, json, os, sys, traceback

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(ROOT, "tools", "avatar", "out")
X0, Z1, SIZE, RES = -0.14, 0.52, 0.25, 1024
NAME = "face_crop"
if "--" in sys.argv:   # -- ad x0 z1 boyut çözünürlük
    a = sys.argv[sys.argv.index("--") + 1:]
    NAME, X0, Z1, SIZE, RES = a[0], float(a[1]), float(a[2]), float(a[3]), int(a[4])


def main():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "hy3_stylized.blend"))
    sc = bpy.context.scene
    cd = bpy.data.cameras.new("crop"); cd.type = "ORTHO"; cd.ortho_scale = SIZE
    cam = bpy.data.objects.new("cropCam", cd); sc.collection.objects.link(cam)
    cam.location = (X0 + SIZE / 2, -3, Z1 - SIZE / 2); cam.rotation_euler = (1.5707963, 0, 0)
    sc.camera = cam
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading; sh.light = "FLAT"; sh.color_type = "TEXTURE"
    sc.render.resolution_x = sc.render.resolution_y = RES
    sc.render.filepath = os.path.join(OUT, NAME + ".png")
    bpy.ops.render.render(write_still=True)
    json.dump({"X0": X0, "Z1": Z1, "S": SIZE / RES}, open(os.path.join(OUT, NAME + ".json"), "w"))
    open(os.path.join(OUT, NAME + ".log"), "w").write("OK\n")


try:
    main()
except Exception:
    open(os.path.join(OUT, NAME + ".log"), "w").write(traceback.format_exc())
