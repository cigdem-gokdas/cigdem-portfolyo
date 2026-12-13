"""Hunyuan3D V3.1 dokulu büstünü (hy3_raw.glb) içe aktarır, dönüşümleri uygular,
yönü/ölçeği normalize eder ve önden + yandan ortografik kontrol render'ı alır.

Çalıştırma: blender -b -P tools/avatar/v2/prep_hy3.py
Çıktılar (tools/avatar/out/): hy3_prep.blend, hy3_ortho_front.png, hy3_ortho_side.png, hy3_prep.json
Eksen kuralı (eski hunyuan/ betikleriyle aynı): yüz -Y, yukarı +Z, karakterin solu +X.
Ölçek: büstün yüksekliği BUST_H metreye getirilir; taban z=0.
"""
import bpy, json, os, sys, traceback
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(ROOT, "tools", "avatar", "out")
SRC = os.path.join(OUT, "hy3_raw.glb")
LOG = os.path.join(OUT, "prep_hy3.log")
BUST_H = 0.62  # saç tepesinden büst tabanına (gerçek boyda ~62 cm)


def log(*a):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(" ".join(str(x) for x in a) + "\n")


def world_co(ob):
    me = ob.data
    co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", co)
    return co.reshape(-1, 3)


def ortho_render(ob, path, side=False):
    sc = bpy.context.scene
    co = world_co(ob); mn, mx = co.min(0), co.max(0)
    cd = bpy.data.cameras.new("ortho"); cd.type = "ORTHO"
    cam = bpy.data.objects.new("orthoCam", cd); sc.collection.objects.link(cam)
    cx, cy, cz = (mn + mx) / 2
    cd.ortho_scale = float(max(mx[0] - mn[0], mx[1] - mn[1], mx[2] - mn[2]) * 1.05)
    if side:   # karakterin sağından (-X) bakış
        cam.location = (mn[0] - 3, cy, cz); cam.rotation_euler = (1.5707963, 0, -1.5707963)
    else:
        cam.location = (cx, mn[1] - 3, cz); cam.rotation_euler = (1.5707963, 0, 0)
    sc.camera = cam
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light = "FLAT"; sh.color_type = "TEXTURE"
    sc.render.resolution_x = sc.render.resolution_y = 1024
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam, do_unlink=True)
    return {"cx": float(cx), "cz": float(cz), "scale": cd.ortho_scale}


def main():
    open(LOG, "w").close()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=SRC)
    ob = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    ob.name = "HY3"; ob.data.name = "HY3"
    # ebeveyn varsa ayır
    if ob.parent:
        mw = ob.matrix_world.copy(); ob.parent = None; ob.matrix_world = mw
    for o in list(bpy.context.scene.objects):
        if o is not ob: bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    co = world_co(ob); mn, mx = co.min(0), co.max(0)
    log("RAW bbox", mn.round(4).tolist(), mx.round(4).tolist())
    # ölçek + taban z=0, x/y merkez
    s = BUST_H / float(mx[2] - mn[2])
    c = (mn + mx) / 2
    me = ob.data
    co = (co - np.array([c[0], c[1], mn[2]])) * s
    me.vertices.foreach_set("co", co.ravel()); me.update()
    # yüz yönü kontrolü: büstün üst %30'unda, burun en öndeki nokta olmalı (-Y)
    top = co[co[:, 2] > 0.55 * BUST_H]
    front_is_negY = abs(top[:, 1].min()) > abs(top[:, 1].max())
    log("front_is_negY", front_is_negY)
    if not front_is_negY:
        co[:, 0] *= -1; co[:, 1] *= -1
        me.vertices.foreach_set("co", co.ravel()); me.update()
    mn, mx = co.min(0), co.max(0)
    info = {"faces": len(me.polygons), "verts": len(me.vertices), "scale": s,
            "min": mn.round(4).tolist(), "max": mx.round(4).tolist(),
            "materials": [m.name for m in me.materials],
            "images": [(i.name, list(i.size)) for i in bpy.data.images]}
    info["front"] = ortho_render(ob, os.path.join(OUT, "hy3_ortho_front.png"))
    info["side"] = ortho_render(ob, os.path.join(OUT, "hy3_ortho_side.png"), side=True)
    # dokuları paketle ki .blend tek başına açılsın
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "hy3_prep.blend"))
    json.dump(info, open(os.path.join(OUT, "hy3_prep.json"), "w"), indent=1)
    log("OK", json.dumps(info))


try:
    main()
except Exception:
    log(traceback.format_exc())
    sys.exit(1)
