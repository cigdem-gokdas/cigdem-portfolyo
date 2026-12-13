"""Avatar GLB'sinin kafasını önden ortografik renderlar (yüz noktası tespiti için).
Çalıştırma: blender -b -P tools/avatar/v2/hair_avatar_front.py -- <avatar.glb>
Çıktılar: out/hair_av_front.png, out/hair_av_front.json (kamera)"""
import bpy, json, math, os, sys
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.abspath(os.path.join(HERE, "..", "out"))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.abspath(sys.argv[sys.argv.index("--") + 1]))
sc = bpy.context.scene
for o in list(sc.objects):
    if o.type == "MESH" and o.name in ("Hair", "Icosphere"): bpy.data.objects.remove(o)
arm = next(o for o in sc.objects if o.type == "ARMATURE"); arm.data.pose_position = "REST"
bpy.context.view_layer.update()
hb = arm.data.bones["Head"]; hp = arm.matrix_world @ hb.head_local
body = sc.objects["Body"]
co = [body.matrix_world @ v.co for v in body.data.vertices if (body.matrix_world @ v.co).z > hp.z - 0.05]
mn = Vector((min(c.x for c in co), min(c.y for c in co), min(c.z for c in co))); mx = Vector((max(c.x for c in co), max(c.y for c in co), max(c.z for c in co)))
d = {"cx": (mn.x + mx.x) / 2, "cz": (mn.z + mx.z) / 2, "size": max(mx.x - mn.x, mx.z - mn.z) * 1.15, "res": 1024}
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = "ORTHO"; cam.data.ortho_scale = d["size"]; cam.data.clip_end = 20
cam.location = (d["cx"], mn.y - 3, d["cz"]); cam.rotation_euler = (math.radians(90), 0, 0)
for nm, rot, e in (("k", (55, 0, 25), 3.0), ("f", (70, 0, -40), 1.5)):
    l = bpy.data.objects.new(nm, bpy.data.lights.new(nm, "SUN")); l.data.energy = e; sc.collection.objects.link(l)
    l.rotation_euler = [math.radians(a) for a in rot]
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.05, 0.05, 0.05, 1)
sc.render.engine = "BLENDER_EEVEE"; sc.render.resolution_x = sc.render.resolution_y = d["res"]
sc.render.filepath = os.path.join(OUT, "hair_av_front.png"); bpy.ops.render.render(write_still=True)
json.dump(d, open(os.path.join(OUT, "hair_av_front.json"), "w")); print("AVFRONT OK", d)
