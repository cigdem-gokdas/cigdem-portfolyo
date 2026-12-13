"""mh_wrap.blend önizleme: aynı kameradan HY (dokulu) ve giydirilmiş MH. Argüman: etiket [anahtar=değer,...]
Çıktı: out/mhv_<etiket>.png (yan yana)"""
import bpy, os, sys, traceback
import numpy as np
OUT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out"))
a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
tag = a[0] if a else "v"; keys = dict(kv.split("=") for kv in a[1].split(",")) if len(a) > 1 and a[1] else {}
L = os.path.join(OUT, "mh_view.log")
try:
    bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, os.environ.get("MHV_BLEND", "mh_wrap.blend")))
    sc = bpy.context.scene
    for o in bpy.data.objects:
        if o.type == "MESH" and o.data.shape_keys:
            for k, v in keys.items():
                if k in o.data.shape_keys.key_blocks: o.data.shape_keys.key_blocks[k].value = float(v)
    if os.environ.get("MHV_CLAY"):
        clay = bpy.data.materials.new("Clay"); clay.use_nodes = True
        clay.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.7, 0.6, 0.55, 1)
        for o in bpy.data.objects:
            if o.type == "MESH" and o.name.endswith(".body"):
                o.data.materials.clear(); o.data.materials.append(clay)
    for nm in filter(None, os.environ.get("MHV_HIDE", "").split(",")):
        if nm in bpy.data.objects: bpy.data.objects[nm].hide_render = True; bpy.data.objects[nm].name = "_hid_" + nm
    if sc.camera is None:
        cd = bpy.data.cameras.new("Cam"); cd.type = "ORTHO"; cam = bpy.data.objects.new("Cam", cd)
        sc.collection.objects.link(cam); sc.camera = cam
        import math as _m; cam.rotation_euler = (_m.radians(90), 0, 0)
        for nm, en, rot in (("Key", 3.0, (60, 0, -30)), ("Fill", 1.2, (70, 0, 40)), ("Rim", 2.0, (110, 0, 180))):
            ld = bpy.data.lights.new(nm, "SUN"); ld.energy = en; lo = bpy.data.objects.new(nm, ld)
            lo.rotation_euler = tuple(_m.radians(x) for x in rot); sc.collection.objects.link(lo)
        sc.render.engine = "CYCLES"; sc.cycles.samples = 32
    cam = sc.camera; cam.data.ortho_scale = float(os.environ.get("MHV_SIZE", "0.20"))
    cam.location = (0, -1.0, float(os.environ.get("MHV_Z", "1.29")))
    sc.render.resolution_x = sc.render.resolution_y = 700
    hy = bpy.data.objects.get("HY3")
    imgs = []
    for show in (("MH",) if os.environ.get("MHV_ONLY") else ("HY", "MH")):
        for o in bpy.data.objects:
            if o.type == "MESH" and not o.name.startswith("_hid_"): o.hide_render = (o == hy) != (show == "HY")
        sc.render.filepath = os.path.join(OUT, "mhv_%s_%s.png" % (tag, show))
        bpy.ops.render.render(write_still=True)
        imgs.append(sc.render.filepath)
    if len(imgs) == 1:
        open(L, "w").write("OK\n"); raise SystemExit
    A = [bpy.data.images.load(p) for p in imgs]
    W, H = A[0].size
    px = np.zeros((H, 2 * W, 4), np.float32)
    for k, im in enumerate(A):
        q = np.empty(W * H * 4, np.float32); im.pixels.foreach_get(q); px[:, k * W:(k + 1) * W] = q.reshape(H, W, 4)
    out = bpy.data.images.new("cmp", 2 * W, H); out.pixels.foreach_set(px.ravel())
    out.filepath_raw = os.path.join(OUT, "mhv_%s.png" % tag); out.file_format = "PNG"; out.save()
    open(L, "w").write("OK\n")
except Exception:
    open(L, "w").write(traceback.format_exc())
