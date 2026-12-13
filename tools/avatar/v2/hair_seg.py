"""Hunyuan meshinde saç / ten / üst ayrımı: önden görünen köşeler hizalanmış çizimden etiketlenir, gizli köşelere etiket
kenar boyunca yayılır (arka yüz: başın arkası ve sırttaki saç).

Çalıştırma: blender -b -P tools/avatar/v2/hair_seg.py
Girdi: out/hair_hy.blend, hair_front.json, hair_labimg.npy. Çıktılar: out/hair_labels.npy (0 saç, 1 ten, 2 üst),
hair_seg.blend (etiket renkli), hair_seg_{front,back,side}.png
"""
import bpy, json, math, os
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, "..", "out"))
bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "hair_hy.blend"))
ob = bpy.data.objects["HY"]; me = ob.data
cam = json.load(open(os.path.join(OUT, "hair_front.json")))

# ---- çizim etiketleri (piksel; hair_align.py üretir: -1 yok, 0 saç, 1 ten, 2 üst)
lab_img = np.load(os.path.join(OUT, "hair_labimg.npy"))
H, W = lab_img.shape

# ---- köşeler: önden görünürlük
n = len(me.vertices)
co = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
nor = np.empty(n * 3, np.float32); me.vertices.foreach_get("normal", nor); nor = nor.reshape(-1, 3)
res, size = cam["res"], cam["size"]
u = ((co[:, 0] - cam["cx"]) / size + 0.5) * W; v = (0.5 - (co[:, 2] - cam["cz"]) / size) * H
bvh = BVHTree.FromObject(ob, bpy.context.evaluated_depsgraph_get())
ymin = float(co[:, 1].min()) - 1
lab = np.full(n, -1, np.int8)
for i in range(n):
    if nor[i, 1] > 0.2: continue
    x, y = int(u[i]), int(v[i])
    if not (0 <= x < W and 0 <= y < H) or lab_img[y, x] < 0: continue
    hit = bvh.ray_cast(Vector((co[i, 0], ymin, co[i, 2])), Vector((0, 1, 0)))
    if hit[0] is None or (hit[0] - Vector(co[i])).length > 0.006: continue
    lab[i] = lab_img[y, x]
known = lab >= 0
print("front known", int(known.sum()), "/", n, "hair", int((lab == 0).sum()), "skin", int((lab == 1).sum()), "top", int((lab == 2).sum()))

# ---- gizli köşeler: çene üstü saç (başın arkası/üstü, kulaklar); çene altı arka yarıda omurga çevresi saç,
# geri kalanı kenar boyunca önden yayılan etiket (omuz/kol teni, üst)
L = np.load(os.path.join(OUT, "hair_lm_render.npy"))
lz = cam["cz"] + (0.5 - L[:, 1] / H) * size; lx = cam["cx"] + (L[:, 0] / W - 0.5) * size
z_chin = float(lz[152]); face_w = float(lx.max() - lx.min())
fv = known & (lab == 1) & (co[:, 2] < z_chin)
y_mid = float(np.median(co[(co[:, 2] < z_chin - 0.1), 1]))      # gövdenin ön-arka ortası
hid = ~known
# yüz noktalarının dışbükey zarfı içinde önden görünen köşeler ten (göz, kaş, kirpik saç sayılmasın)
import numpy as _np
def hull(P):
    P = sorted(map(tuple, P)); lo, up = [], []
    cr = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    for p in P:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    for p in reversed(P):
        while len(up) >= 2 and cr(up[-2], up[-1], p) <= 0: up.pop()
        up.append(p)
    return _np.array(lo[:-1] + up[:-1])
Hl = hull(L); inside = _np.ones(n, bool)
for k in range(len(Hl)):
    p0, p1 = Hl[k], Hl[(k + 1) % len(Hl)]
    inside &= ((p1[0] - p0[0]) * (v - p0[1]) - (p1[1] - p0[1]) * (u - p0[0])) >= 0
lab[known & inside & (lab == 0)] = 1
# kirpik/kaş gibi gizli kalan yüz içi parçalar: zarf içinde ve yüzün ön yarısındaki tüm köşeler ten
y_front = float(np.percentile(co[known & inside & (lab == 1), 1], 90))
lab[inside & (co[:, 1] < y_front) & (lab != 1)] = 1
print("face hull -> skin", int((known & inside).sum()))
ed = np.empty(len(me.edges) * 2, np.int32); me.edges.foreach_get("vertices", ed); ed = ed.reshape(-1, 2)
a_, b_ = ed[:, 0], ed[:, 1]
for it in range(3000):                       # önce yalnız önden bilinen etiketler yayılır
    un = lab < 0
    if not un.any(): break
    m = un[a_] & ~un[b_]; lab[a_[m]] = lab[b_[m]]
    m = un[b_] & ~un[a_]; lab[b_[m]] = lab[a_[m]]
lab[hid & (co[:, 2] > z_chin)] = 0
back = hid & (co[:, 2] <= z_chin) & (co[:, 1] > y_mid) & (np.abs(co[:, 0] - float(lx[1])) < 0.7 * face_w)
lab[back] = 0
# kesik taban (Hunyuan büst alt düzlemi) saç sayılmaz
lab[(co[:, 2] < float(co[:, 2].min()) + 0.01) & (nor[:, 2] < -0.7)] = 2
np.save(os.path.join(OUT, "hair_labels.npy"), lab)
print("final hair", int((lab == 0).sum()), "skin", int((lab == 1).sum()), "top", int((lab == 2).sum()))

# ---- önizleme
cols = np.array([[0.35, 0.18, 0.07, 1], [0.95, 0.75, 0.65, 1], [0.05, 0.05, 0.25, 1]], np.float32)
at = me.color_attributes.new("Lab", "FLOAT_COLOR", "POINT")
at.data.foreach_set("color", cols[lab].ravel())
m = ob.data.materials[0]; nt = m.node_tree
vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Lab"
nt.links.new(vc.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
sc = bpy.context.scene
camo = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(camo); sc.camera = camo
camo.data.type = "ORTHO"; camo.data.ortho_scale = size; camo.data.clip_end = 20
for nm_, rot, e in (("k", (55, 0, 25), 3.0), ("f", (70, 0, -140), 2.0)):
    l = bpy.data.objects.new(nm_, bpy.data.lights.new(nm_, "SUN")); l.data.energy = e; sc.collection.objects.link(l)
    l.rotation_euler = [math.radians(x) for x in rot]
sc.render.engine = "BLENDER_EEVEE"; sc.render.resolution_x = sc.render.resolution_y = 600
for name, ang in (("front", 0), ("side", 90), ("back", 180)):
    t = math.radians(ang)
    camo.location = (cam["cx"] + 4 * math.sin(t), -4 * math.cos(t), cam["cz"]); camo.rotation_euler = (math.radians(90), 0, t)
    sc.render.filepath = os.path.join(OUT, "hair_seg_%s.png" % name); bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "hair_seg.blend"))
print("HAIRSEG OK")
