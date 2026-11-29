"""bust_face.blend için doğrulama kareleri. blender -b -P face_rig_render.py -- <çıktı_klasörü> [engine]"""
import bpy, sys, os, math, json
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else HERE
ENGINE = argv[1] if len(argv) > 1 else "BLENDER_EEVEE"
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "bust_face.blend"))
info = json.load(open(os.path.join(HERE, "face_rig.json")))
sc = bpy.context.scene
sc.render.engine = ENGINE
sc.render.resolution_x = sc.render.resolution_y = 512
sc.render.image_settings.file_format = "PNG"
w = bpy.data.worlds.new("w"); w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.57, 0.6, 1); sc.world = w
mc = Vector(info["mouth_center_blender"])
FO = [float(v) for v in os.environ.get("FOCUS", "0,0,0.14").split(",")]
focus = Vector((mc.x + FO[0], mc.y, mc.z + FO[2]))
cd = bpy.data.cameras.new("c"); cd.lens = 85; cd.clip_end = 100
cam = bpy.data.objects.new("c", cd); sc.collection.objects.link(cam); sc.camera = cam
def light(name, kind, e, loc):
    l = bpy.data.lights.new(name, kind); l.energy = e
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    d = (focus - Vector(loc)); o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
light("key", "SUN", 2.5, (-1.5, -4, 2.5)); light("fill", "SUN", 1.0, (2.5, -3, 0.5))
objs = {n: bpy.data.objects[n] for n in info["objects"]}
def setkeys(vals):
    for o in objs.values():
        sk = o.data.shape_keys
        if not sk: continue
        for k in sk.key_blocks:
            if k.name != "Basis": k.value = 0.0
        for n, v in vals.items():
            if n in sk.key_blocks: sk.key_blocks[n].value = v
LENS = float(os.environ.get("LENS", 85))
def shot(path, yaw, dist=2.6, lens=LENS):
    a = math.radians(yaw); cd.lens = lens
    cam.location = focus + Vector((math.sin(a), -math.cos(a), 0.0)) * dist
    cam.rotation_euler = (focus - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = path; bpy.ops.render.render(write_still=True)
STATES = {"rest": {}, "blink": {"eyeBlinkLeft": 1, "eyeBlinkRight": 1}, "jawOpen": {"jawOpen": 1},
          "aa": {"viseme_aa": 1}, "O": {"viseme_O": 1}, "PP": {"viseme_PP": 1}, "E": {"viseme_E": 1}, "smile": {"mouthSmile": 1}}
extra = {"I": {"viseme_I": 1}, "U": {"viseme_U": 1}, "FF": {"viseme_FF": 1}, "wide": {"eyeWideLeft": 1, "eyeWideRight": 1, "browInnerUp": 1},
         "squint": {"eyeSquintLeft": 1, "eyeSquintRight": 1, "cheekSquintLeft": 1, "cheekSquintRight": 1}, "puff": {"cheekPuff": 1, "mouthFunnel": 1},
         "frown": {"mouthFrownLeft": 1, "mouthFrownRight": 1, "browDownLeft": 1, "browDownRight": 1}, "stretch": {"mouthStretchLeft": 1, "mouthLeft": 1}}
if os.environ.get("EXTRA"): STATES = extra
os.makedirs(OUT, exist_ok=True)
if os.environ.get("STATE"): STATES = {k: v for k, v in {**STATES, **extra}.items() if k in os.environ["STATE"].split(",")}
sc.render.resolution_x = sc.render.resolution_y = int(os.environ.get("RES", 512))
for name, vals in STATES.items():
    setkeys(vals)
    shot(os.path.join(OUT, f"{name}_front.png"), 0)
    shot(os.path.join(OUT, f"{name}_q.png"), 35)
