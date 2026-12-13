"""Saç-yalnız Hunyuan çıktısını (out/hair_only.png -> peruk + manken kafa) tam büstün (hair_seg.blend 'HY') uzayına taşır.

hair_only.png, hair_front render ızgarasındaki saç maskesinin kırpıntısıdır; Hunyuan girdiyi ön plan kutusuna göre
normalize ettiği için x/z: maskenin render'daki sınır kutusu <-> peruğun x/z sınır kutusu (tek ölçek, yükseklikten).
y: peruk köşelerinin HY saç köşelerine ortalama en yakın uzaklığını en aza indiren kayma (1B tarama).

Çalıştırma: blender -b -P tools/avatar/v2/hair_wig.py -- <hunyuan_peruk.glb>
Çıktı: out/hair_wig.blend (nesne 'WIG', HY uzayında)
"""
import bpy, json, os, sys
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.abspath(os.path.join(HERE, "..", "out"))
FACES = 240000
src = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
cam = json.load(open(os.path.join(OUT, "hair_front.json")))
# maske kutusu (render pikseli) -> HY dünya x/z
bpy.ops.wm.read_factory_settings(use_empty=True)
W = H = cam["res"]
px2x = lambda px: cam["cx"] + (px / W - 0.5) * cam["size"]
py2z = lambda py: cam["cz"] + (0.5 - py / H) * cam["size"]
bx = json.load(open(os.path.join(OUT, "hair_only_box.json")))   # Hunyuan'a giden görselin ön plan kutusu (render pikseli)
bx0, bx1, bz0, bz1 = px2x(bx["x0"]), px2x(bx["x1"]), py2z(bx["y1"]), py2z(bx["y0"])

bpy.ops.import_scene.gltf(filepath=src)
ob = next(o for o in bpy.context.scene.objects if o.type == "MESH")
for o in list(bpy.context.scene.objects):
    if o is not ob: bpy.data.objects.remove(o)
ob.name = "WIG"; mw = ob.matrix_world.copy(); ob.parent = None; ob.matrix_world = mw
bpy.context.view_layer.objects.active = ob; ob.select_set(True)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
r = FACES / len(ob.data.polygons)
if r < 1:
    md = ob.modifiers.new("dec", "DECIMATE"); md.ratio = r; bpy.ops.object.modifier_apply(modifier="dec")
n = len(ob.data.vertices); co = np.empty(n * 3); ob.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
s = (bz1 - bz0) / (co[:, 2].max() - co[:, 2].min())
P = co * s
P[:, 0] += (bx0 + bx1) / 2 - (P[:, 0].min() + P[:, 0].max()) / 2
P[:, 2] += (bz0 + bz1) / 2 - (P[:, 2].min() + P[:, 2].max()) / 2
# y kaydırma: HY saç köşelerine uydur
with bpy.data.libraries.load(os.path.join(OUT, "hair_seg.blend"), link=False) as (a, b): b.objects = ["HY"]
hy = b.objects[0]; hn = len(hy.data.vertices)
hc = np.empty(hn * 3); hy.data.vertices.foreach_get("co", hc); hc = hc.reshape(-1, 3)
lab = np.load(os.path.join(OUT, "hair_labels.npy")); hc = hc[lab == 0]
kd = KDTree(len(hc))
for i, p in enumerate(hc): kd.insert(p.tolist(), i)
kd.balance()
smp = P[np.random.default_rng(0).choice(n, 4000, replace=False)]
best = None
for dy in np.linspace(-0.4, 0.4, 81):
    d = np.median([kd.find((p[0], p[1] + dy, p[2]))[2] for p in smp])
    if best is None or d < best[1]: best = (dy, d)
for dy in np.linspace(best[0] - 0.01, best[0] + 0.01, 21):
    d = np.median([kd.find((p[0], p[1] + dy, p[2]))[2] for p in smp])
    if d < best[1]: best = (dy, d)
P[:, 1] += best[0]
ob.data.vertices.foreach_set("co", P.ravel()); ob.data.update()
bpy.ops.object.shade_smooth()
bpy.data.objects.remove(hy)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "hair_wig.blend"))
print("WIG OK scale", round(s, 4), "dy", round(best[0], 4), "median dist", round(best[1], 4), "faces", len(ob.data.polygons))
