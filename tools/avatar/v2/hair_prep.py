"""Hunyuan3D-2.1 şekli (çizimden, yalnız geometri) -> sadeleştirilmiş mesh + önden ortografik render.

Çalıştırma: [PREFIX=wig] blender -b -P tools/avatar/v2/hair_prep.py -- <hunyuan.glb>
Çıktılar: tools/avatar/out/<PREFIX>_hy.blend (nesne 'HY'), <PREFIX>_front.png, <PREFIX>_front.json (kamera); PREFIX varsayılan 'hair'
"""
import bpy, json, math, os, sys
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, "..", "out"))
FACES = 240000
RES = 1024
PFX = os.environ.get("PREFIX", "hair")

src = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
ob = next(o for o in bpy.context.scene.objects if o.type == "MESH")
for o in list(bpy.context.scene.objects):
    if o is not ob: bpy.data.objects.remove(o)
ob.name = "HY"
bpy.context.view_layer.objects.active = ob; ob.select_set(True)
mw = ob.matrix_world.copy(); ob.parent = None; ob.matrix_world = mw
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
r = FACES / max(1, len(ob.data.polygons))
if r < 1:
    md = ob.modifiers.new("dec", "DECIMATE"); md.ratio = r
    bpy.ops.object.modifier_apply(modifier="dec")
bpy.ops.object.shade_smooth()
co = [v.co for v in ob.data.vertices]
mn = Vector((min(c.x for c in co), min(c.y for c in co), min(c.z for c in co)))
mx = Vector((max(c.x for c in co), max(c.y for c in co), max(c.z for c in co)))
cam_d = {"cx": (mn.x + mx.x) / 2, "cz": (mn.z + mx.z) / 2, "size": max(mx.x - mn.x, mx.z - mn.z) * 1.04, "res": RES,
         "min": list(mn), "max": list(mx), "faces": len(ob.data.polygons)}
sc = bpy.context.scene
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = "ORTHO"; cam.data.ortho_scale = cam_d["size"]
cam.location = (cam_d["cx"], mn.y - 3, cam_d["cz"]); cam.rotation_euler = (math.radians(90), 0, 0)
cam.data.clip_end = 20
for nm, rot, e in (("k", (55, 0, 25), 3.0), ("f", (70, 0, -40), 1.5)):
    l = bpy.data.objects.new(nm, bpy.data.lights.new(nm, "SUN")); l.data.energy = e; sc.collection.objects.link(l)
    l.rotation_euler = [math.radians(a) for a in rot]
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.05, 0.05, 0.05, 1)
m = bpy.data.materials.new("gray"); m.use_nodes = True
m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.75, 0.62, 0.55, 1)
ob.data.materials.clear(); ob.data.materials.append(m)
sc.render.engine = "BLENDER_EEVEE"; sc.render.resolution_x = sc.render.resolution_y = RES
sc.render.filepath = os.path.join(OUT, PFX + "_front.png"); bpy.ops.render.render(write_still=True)
json.dump(cam_d, open(os.path.join(OUT, PFX + "_front.json"), "w"))
for o in list(sc.objects):
    if o is not ob: bpy.data.objects.remove(o)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, PFX + "_hy.blend"))
print("HAIRPREP OK", cam_d)
