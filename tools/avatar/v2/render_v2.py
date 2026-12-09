"""hy3_prep.blend + referans sahnesi -> Cycles render + referansla yan yana karşılaştırma.

Çalıştırma: blender -b -P tools/avatar/v2/render_v2.py -- [etiket]
Çıktılar: tools/avatar/out/v2_<etiket>.png, v2_<etiket>_compare.png, render_v2.log
Kadraj ve malzeme ayarları bu dosyanın başındaki sabitlerdedir (tur tur ayarlanır).
"""
import bpy, math, os, sys, time, traceback
import mathutils

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scene_ref  # noqa: E402

ROOT = scene_ref.ROOT
OUT = scene_ref.OUT_DIR
LOG = os.path.join(OUT, "render_v2.log")
SRC = os.path.join(OUT, "hy3_stylized.blend")
if not os.path.exists(SRC):
    SRC = os.path.join(OUT, "hy3_prep.blend")

# --- kadraj (hy3_prep.json ortolarından ölçüldü; büst 0.62 m, taban z=0) ---
HEAD_CENTER = (-0.014, 0.0, 0.46)
HEAD_H = 0.315          # saç tepesi - çene
FRAME_TOP = 0.642       # kadrajın üst kenarı (z)
FRAME_BOT = 0.035       # kadrajın alt kenarı (siyah üstün biraz altı)
FRAME_X = -0.008
EYE = (-0.014, -0.165, 0.425)
FSTOP = 2.2
# --- malzeme ---
SPEC_LEVEL = 0.25       # KHR specular 2.0 fazla parlak; düşür
EMIT = 0.18             # dokudaki boyalı ışığı korumak için hafif öz-ışık
SAMPLES = 256
BASE_GAMMA = 1.3        # dokuyu hafif koyulaştır (saç koyu kahve)
# --- ışık / sahne ---
EXPOSURE = -0.3
LIGHT_MULT = {"REF_Key": 0.8, "REF_Fill": 0.75, "REF_RimBlue": 0.25, "REF_RimPink": 0.2}
ROUND_LIGHTS = ("REF_Key", "REF_Fill")   # yuvarlak göz parlaması için disk
BG_STRENGTH = 0.45


def log(*a):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(" ".join(str(x) for x in a) + "\n")


def tune_material(ob):
    for slot in ob.material_slots:
        m = slot.material
        nt = m.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        base = bsdf.inputs["Base Color"]
        src = base.links[0].from_socket if base.links else None
        bsdf.inputs["Specular IOR Level"].default_value = SPEC_LEVEL
        for l in list(bsdf.inputs["Specular Tint"].links):
            nt.links.remove(l)
        bsdf.inputs["Specular Tint"].default_value = (1, 1, 1, 1)
        if src is not None:
            g = nt.nodes.new("ShaderNodeGamma"); g.inputs["Gamma"].default_value = BASE_GAMMA
            nt.links.new(src, g.inputs["Color"])
            nt.links.new(g.outputs["Color"], base)
            nt.links.new(g.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = EMIT


def tune_scene():
    sc = bpy.context.scene
    sc.view_settings.exposure = EXPOSURE
    for n, k in LIGHT_MULT.items():
        o = bpy.data.objects.get(n)
        if o: o.data.energy *= k
        if o and n in ROUND_LIGHTS:
            o.data.shape = "DISK"; o.data.size = max(o.data.size, getattr(o.data, "size_y", 0))
    bg = bpy.data.objects.get("REF_BG_PLANE")
    if bg:
        for n in bg.active_material.node_tree.nodes:
            if n.type == "EMISSION":
                n.inputs["Strength"].default_value = BG_STRENGTH


def frame_camera():
    sc = bpy.context.scene
    cam = sc.camera
    cd = cam.data
    cd.lens = 85; cd.sensor_fit = "VERTICAL"; cd.sensor_height = 24.0
    vfov = 2 * math.atan(12.0 / 85.0)
    H = FRAME_TOP - FRAME_BOT
    dist = (H / 2) / math.tan(vfov / 2)
    cz = (FRAME_TOP + FRAME_BOT) / 2
    cam.location = (FRAME_X, -dist, cz)
    cam.rotation_euler = (math.pi / 2, 0, 0)
    cd.dof.use_dof = True
    cd.dof.focus_distance = (mathutils.Vector(EYE) - cam.location).length
    cd.dof.aperture_fstop = FSTOP
    return dist


def main(tag):
    bpy.ops.wm.open_mainfile(filepath=SRC)
    ob = bpy.data.objects["HY3"]
    names = [o.name for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("REF_")]
    scene_ref.setup(names, HEAD_CENTER, HEAD_H)
    dist = frame_camera()
    tune_material(ob)
    tune_scene()
    bpy.context.scene.cycles.samples = SAMPLES
    out = os.path.join(OUT, "v2_%s.png" % tag)
    t = time.time()
    scene_ref.render(out)
    scene_ref.compare(out, scene_ref.REF_PATH, os.path.join(OUT, "v2_%s_compare.png" % tag))
    log("OK", tag, "src", os.path.basename(SRC), "dist %.3f" % dist, "secs %.1f" % (time.time() - t))


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    tag = args[0] if args else "r1"
    try:
        main(tag)
    except Exception:
        log(traceback.format_exc())
