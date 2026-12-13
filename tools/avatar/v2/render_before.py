"""Headless 'before' renders of assets/avatar.glb.
Run: blender -b -P tools/avatar/v2/render_before.py
"""
import bpy, os, math, sys
from mathutils import Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
OUT = os.path.join(ROOT, "tools", "avatar", "out")
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, "render_before.log"), "w")
def log(*a):
    print(*a); LOG.write(" ".join(map(str, a)) + "\n"); LOG.flush()

bpy.ops.wm.read_factory_settings(use_empty=True)
src = os.path.join(ROOT, "assets", "avatar.glb")
try:
    bpy.ops.import_scene.gltf(filepath=src)
    log("imported", src)
except Exception as e:
    log("import failed:", e)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    src = os.path.join(OUT, "avatar_plain.glb")
    bpy.ops.import_scene.gltf(filepath=src)
    log("imported fallback", src)

scn = bpy.context.scene
meshes = [o for o in scn.objects if o.type == 'MESH']
log("meshes:", [o.name for o in meshes])

# head position
head = None
for o in scn.objects:
    if o.type == 'ARMATURE':
        for b in o.pose.bones:
            if b.name.lower().endswith("head") and "top" not in b.name.lower():
                head = o.matrix_world @ b.head
                log("bone", b.name, tuple(head)); break
    if head: break
# bbox of all meshes (world) for fallback / scale
pts = []
for o in meshes:
    pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
log("bbox", tuple(mn), tuple(mx))
top = mx.z
if head is None:
    head = Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, top - 0.12 * (mx.z - mn.z)))
# Blender glTF import: character faces -Y, up is Z
size = 1.7  # nominal character height (bbox contains a stray Icosphere)
head_h = 0.14 * size if size > 0.5 else 0.2
target = Vector((head.x, head.y, head.z + 0.03))
log("target", tuple(target), "size", size)

# world
w = bpy.data.worlds.new("W"); scn.world = w; w.use_nodes = True
bg = w.node_tree.nodes["Background"]
bg.inputs[0].default_value = (0.8, 0.8, 0.82, 1); bg.inputs[1].default_value = 1.0

# render settings
scn.render.engine = 'CYCLES'
scn.cycles.samples = 128
scn.cycles.use_denoising = True
scn.render.resolution_x, scn.render.resolution_y = 900, 1000
scn.render.resolution_percentage = 100
scn.render.image_settings.file_format = 'PNG'
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for dt in ('OPTIX', 'CUDA', 'HIP', 'ONEAPI'):
        try:
            prefs.compute_device_type = dt
            prefs.get_devices()
            devs = [d for d in prefs.devices if d.type == dt]
            if devs:
                for d in prefs.devices: d.use = (d.type == dt)
                scn.cycles.device = 'GPU'; log("GPU", dt, [d.name for d in devs]); break
        except Exception:
            continue
    else:
        scn.cycles.device = 'CPU'; log("CPU")
except Exception as e:
    scn.cycles.device = 'CPU'; log("CPU (", e, ")")

# camera: 50mm, bust framing (head + shoulders ~0.5 m tall window scaled)
cam_d = bpy.data.cameras.new("Cam"); cam_d.lens = 50
cam = bpy.data.objects.new("Cam", cam_d); scn.collection.objects.link(cam); scn.camera = cam
frame_h = 0.5
# vertical fov for 50mm on 36mm sensor, fit by width (900x1000 -> sensor fit auto uses larger dim=height)
dist = frame_h / (36.0 / 50.0) * (900 / 1000) if False else frame_h * 50.0 / 36.0 * (1000 / 1000)
dist = frame_h * 50.0 / 36.0 * 1.0
cam_d.sensor_fit = 'VERTICAL'; cam_d.sensor_height = 36.0

def place(angle_deg):
    a = math.radians(angle_deg)
    # camera in front (-Y) rotated about Z; positive angle -> toward -X (viewer's... left of subject = +X? use sign check by name)
    pos = target + Vector((math.sin(a) * dist, -math.cos(a) * dist, 0.02 * size))
    cam.location = pos
    d = target - pos
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()

def lights(angle_deg):
    for o in [o for o in scn.objects if o.type == 'LIGHT']:
        bpy.data.objects.remove(o)
    a = math.radians(angle_deg)
    def L(name, energy, off, col=(1, 1, 1)):
        ld = bpy.data.lights.new(name, 'AREA'); ld.energy = energy; ld.size = size * 0.4; ld.color = col
        o = bpy.data.objects.new(name, ld); scn.collection.objects.link(o)
        base = Vector((math.sin(a), -math.cos(a), 0))
        right = Vector((math.cos(a), math.sin(a), 0))
        o.location = target + base * dist * 0.9 + right * off[0] * dist + Vector((0, 0, off[1] * dist))
        o.rotation_euler = (target - o.location).to_track_quat('-Z', 'Y').to_euler()
    L("Key", 45 * (size / 1.7) ** 2, (-0.7, 0.5))
    L("Fill", 20 * (size / 1.7) ** 2, (0.8, 0.1), (0.9, 0.95, 1))
    L("Rim", 30 * (size / 1.7) ** 2, (0.2, 0.7), (1, 0.95, 0.9))

for name, ang in (("before_front", 0), ("before_34", 35)):
    place(ang); lights(ang)
    scn.render.filepath = os.path.join(OUT, name + ".png")
    bpy.ops.render.render(write_still=True)
    log("rendered", scn.render.filepath)
LOG.close()
