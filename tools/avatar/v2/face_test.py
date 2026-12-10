"""hy3_face.blend yüz düzeneği sınaması: birkaç şekil anahtarı durumunu yakın planda render edip ızgara yapar.

Çalıştırma: blender -b -P tools/avatar/v2/face_test.py -- <etiket> [durum1;durum2;...]
Durum biçimi: "ad=değer,ad=değer" (boş = nötr). Varsayılan: nötr; göz kırpma 0.5; 1.0; bakış sol-yukarı.
Çıktı: tools/avatar/out/face_<etiket>.png   Log: face_test.log
"""
import bpy, math, os, sys, traceback
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scene_ref  # noqa
import render_v2  # noqa

OUT = scene_ref.OUT_DIR
LOG = os.path.join(OUT, "face_test.log")
DEFAULT = ["", "eyeBlinkLeft=0.35,eyeBlinkRight=0.35", "eyeBlinkLeft=0.7,eyeBlinkRight=0.7",
           "eyeBlinkLeft=1,eyeBlinkRight=1"]
W, H = 760, 560


def log(*a):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(" ".join(str(x) for x in a) + "\n")


def set_state(s):
    vals = {}
    for kv in filter(None, s.split(",")):
        k, v = kv.split("="); vals[k.strip()] = float(v)
    for side in ("Left", "Right"):
        v = vals.get("eyeBlink" + side, 0.0)
        vals["eyeBlinkArc" + side] = 4 * v * (1 - v)
    for ob in bpy.data.objects:
        if ob.type == "MESH" and ob.data.shape_keys:
            for kb in ob.data.shape_keys.key_blocks[1:]:
                kb.value = vals.get(kb.name, 0.0)


def main(tag, states, span=0.20, center=(-0.022, 0.41)):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, os.environ.get("FACE_BLEND", "hy3_face.blend")))
    face = bpy.data.objects["HY3"]
    names = [o.name for o in bpy.data.objects if o.type == "MESH"]
    scene_ref.setup(names, render_v2.HEAD_CENTER, render_v2.HEAD_H)
    render_v2.tune_material(face)
    render_v2.tune_scene()
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = W, H
    sc.cycles.samples = 96
    cam = sc.camera; cd = cam.data
    cd.lens = 85; cd.sensor_fit = "HORIZONTAL"; cd.sensor_width = 36
    # yüz: x -0.12..0.07, z 0.30..0.50 -> yatay 0.20 m
    dist = (span / 2) / math.tan(math.atan(18 / 85))
    cam.location = (center[0], -dist - 0.1, center[1]); cam.rotation_euler = (math.pi / 2, 0, 0)
    cd.dof.use_dof = False
    tiles = []
    for i, s in enumerate(states):
        set_state(s)
        p = os.path.join(OUT, "face_%s_%d.png" % (tag, i))
        scene_ref.render(p)
        tiles.append(scene_ref._load_np(p))
    while len(tiles) % 2: tiles.append(np.zeros_like(tiles[0]))
    rows = [np.concatenate(tiles[k:k + 2], 1) for k in range(0, len(tiles), 2)]
    grid = np.concatenate(rows[::-1], 0)   # Blender piksel sırası alttan üste
    grid[..., 3] = 1
    img = bpy.data.images.new("grid", grid.shape[1], grid.shape[0], alpha=False)
    img.pixels.foreach_set(grid.ravel())
    img.filepath_raw = os.path.join(OUT, "face_%s.png" % tag); img.file_format = "PNG"; img.save()
    log("OK", tag)


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    tag = a[0] if a else "t1"
    states = a[1].split(";") if len(a) > 1 and a[1] else DEFAULT
    span = float(a[2]) if len(a) > 2 else 0.20
    center = (float(a[3]), float(a[4])) if len(a) > 4 else (-0.022, 0.41)
    try:
        main(tag, states, span, center)
    except Exception:
        log(traceback.format_exc())
