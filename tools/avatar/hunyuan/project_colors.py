import bpy, json, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
ob = bpy.data.objects["HyShape"]; me = ob.data
cam = json.load(open("/private/tmp/claude-501/-Users-cigdemgokdas-Projects-cigdem-portfolyo/50556bca-b6e7-4df7-9cec-6114e4338603/scratchpad/hy/ortho.json"))
img = bpy.data.images.load("/private/tmp/claude-501/-Users-cigdemgokdas-Projects-cigdem-portfolyo/50556bca-b6e7-4df7-9cec-6114e4338603/scratchpad/hy/ref_aligned.png", check_existing=False)
W, H = img.size; px = np.array(img.pixels[:], np.float32).reshape(H, W, 4)[::-1]  # üstten satır
n = len(me.vertices)
co = np.empty(n*3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
me.calc_normals_split() if hasattr(me, "calc_normals_split") else None
nor = np.empty(n*3, np.float32); me.vertices.foreach_get("normal", nor); nor = nor.reshape(-1, 3)
res, size = cam["res"], cam["size"]
u = ((co[:,0]-cam["cx"])/size + 0.5)*res; v = (0.5-(co[:,2]-cam["cz"])/size)*res
bvh = BVHTree.FromObject(ob, bpy.context.evaluated_depsgraph_get())
known = np.zeros(n, bool); col = np.zeros((n,3), np.float32)
ymin = co[:,1].min()-1
for i in range(n):
    if nor[i,1] > -0.45: continue
    x, y = int(u[i]), int(v[i])
    if not (0 <= x < W and 0 <= y < H): continue
    c = px[y, x]
    if c[:3].sum() < 0.03 or c[2] > c[0] * 1.05: continue   # görsel dışı ya da mavi arka plan
    o = Vector((co[i,0], ymin, co[i,2]))
    hit = bvh.ray_cast(o, Vector((0,1,0)))
    if hit[0] is None or (hit[0]-Vector(co[i])).length > 0.01: continue
    col[i] = c[:3]; known[i] = True
print("known", known.sum(), "/", n)
# bölge etiketleri: bilinen renkleri kümelere ata, etiketi yüzey boyunca yay, gizli köşeye bölge rengini ver
np.save("/private/tmp/claude-501/-Users-cigdemgokdas-Projects-cigdem-portfolyo/50556bca-b6e7-4df7-9cec-6114e4338603/scratchpad/hy/known0.npy", known)
edges = np.empty(len(me.edges)*2, np.int32); me.edges.foreach_get("vertices", edges); edges = edges.reshape(-1,2)
C = np.load("/private/tmp/claude-501/-Users-cigdemgokdas-Projects-cigdem-portfolyo/50556bca-b6e7-4df7-9cec-6114e4338603/scratchpad/hy/km_centers.npy")
lab = np.full(n, -1); lab[known] = ((col[known][:,None,:]-C[None])**2).sum(2).argmin(1)
for it in range(600):
    if (lab >= 0).all(): break
    a, b = edges[:,0], edges[:,1]
    m = (lab[a] < 0) & (lab[b] >= 0); lab[a[m]] = lab[b[m]]
    m = (lab[b] < 0) & (lab[a] >= 0); lab[b[m]] = lab[a[m]]
mean = np.array([col[known & (lab==j)].mean(0) for j in range(len(C))])
unk = ~known
skin_j = int(np.argmax(C.sum(1))); dark_j = int(np.argmin(C.sum(1)))
# yüz/boyun hattı: ten etiketli bilinen köşelerin z dağılımından
zc = co[:,2]; face_front = co[known & (lab==skin_j)]
neck_z = float(np.percentile(face_front[:,2], 35))
hair_root, hair_end = np.array([0.16,0.085,0.055]), np.array([0.32,0.18,0.11])
t = np.clip((co[:,2].max() - zc) / (co[:,2].max() - co[:,2].min()), 0, 1)[:,None]
hair_col = hair_root*(1-t) + hair_end*t
back = (co[:,1] > co[:,1].min() + 0.55) & (zc > neck_z - 0.25)
is_hair = (lab != skin_j) & ~((lab == dark_j) & (zc < neck_z - 0.35))
is_hair |= back & (lab != skin_j) | (back & (zc > neck_z))
col[unk & is_hair] = hair_col[unk & is_hair]
col[unk & ~is_hair & (lab == skin_j)] = mean[skin_j]
col[unk & ~is_hair & (lab != skin_j)] = np.array([0.02,0.02,0.022])
np.save("/private/tmp/claude-501/-Users-cigdemgokdas-Projects-cigdem-portfolyo/50556bca-b6e7-4df7-9cec-6114e4338603/scratchpad/hy/is_hair.npy", is_hair); print("neck_z", neck_z)
# sınırları yumuşat (yalnızca gizli köşeler)
for it in range(25):
    s_ = np.zeros((n,3),np.float32); c_ = np.zeros(n,np.float32)
    np.add.at(s_, edges[:,0], col[edges[:,1]]); np.add.at(c_, edges[:,0], 1)
    np.add.at(s_, edges[:,1], col[edges[:,0]]); np.add.at(c_, edges[:,1], 1)
    avg = s_/np.maximum(c_,1)[:,None]; col[unk] = avg[unk]
known[:] = True
np.save("/private/tmp/claude-501/-Users-cigdemgokdas-Projects-cigdem-portfolyo/50556bca-b6e7-4df7-9cec-6114e4338603/scratchpad/hy/labels.npy", lab)
print("filled", known.sum())
attr = me.color_attributes.get("Col") or me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
attr.data.foreach_set("color", np.concatenate([col, np.ones((n,1),np.float32)],1).ravel())
me.color_attributes.active_color = attr

mat = bpy.data.materials.get("HyMat") or bpy.data.materials.new("HyMat"); mat.use_nodes = True
nt = mat.node_tree; p = nt.nodes.get("Principled BSDF")
vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Col"
nt.links.new(vc.outputs["Color"], p.inputs["Base Color"]); p.inputs["Roughness"].default_value = 0.6
me.materials.clear(); me.materials.append(mat)
for a in bpy.context.screen.areas:
    if a.type == "VIEW_3D":
        a.spaces[0].shading.type = "SOLID"; a.spaces[0].shading.color_type = "VERTEX"
