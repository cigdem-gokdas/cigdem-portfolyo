"""assets/avatar.glb gövdesine gerçek MakeHuman giysileri giydirir (CC0): tişört + kot (female_casualsuit01), ayakkabı (shoes04).

Eski 'Top' (gövdenin şişirilmiş kopyası) vücut boyası gibi duruyordu. Bu betik:
1. MPFB ile aynı fenotipte bir insan kurar, giysileri MPFB'nin kendi .mhclo uydurmasıyla giydirir.
2. GLB.deki Body köşelerini MPFB taban köşeleriyle UV üzerinden eşler; aradaki fark (kafa uydurma vb.)
   bir yer değiştirme alanı olarak giysilere aktarılır (kNN ters uzaklık ağırlığı).
3. Giysiler Body+Top'tan kemik ağırlıklarını alır, iskelete bağlanır ve out/clothes.glb olarak yazılır.
4. Giysilerin örttüğü (mhclo delete_verts) Body köşeleri out/clothes_delete.json'a yazılır (glTF uzayında).
Birleştirme: tools/avatar/v2/redress_merge.mjs.

Çalıştırma: blender -b -P tools/avatar/v2/redress.py -- <girdi.glb>
"""
import bpy, json, os, sys, traceback
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, "..", "out"))
os.makedirs(OUT, exist_ok=True)
LOG = os.path.join(OUT, "redress.log")
PHENO = {"gender": 0.0, "age": 0.45, "muscle": 0.12, "weight": 0.33, "proportions": 0.6, "height": 0.3,
         "cupsize": 0.4, "firmness": 0.55, "race": {"caucasian": 0.8, "asian": 0.1, "african": 0.1}}
CLOTHES = ["female_casualsuit01", "shoes04"]
KNN = 10
PAD = {"female_casualsuit01": 0.0015, "shoes04": 0.001}   # gövdeden ek pay (m), animasyonda ten sızmasın


def log(*a):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(" ".join(str(x) for x in a) + "\n")


def world_co(o):
    dg = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(dg); me = e.to_mesh()
    n = len(me.vertices); co = np.empty(n * 3); me.vertices.foreach_get("co", co)
    M = np.array(o.matrix_world); co = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    nr = np.empty(n * 3); me.vertices.foreach_get("normal", nr); nr = nr.reshape(-1, 3) @ M[:3, :3].T
    nr /= np.linalg.norm(nr, axis=1, keepdims=True) + 1e-12
    # köşe başına UV listesi
    uvl = me.uv_layers.active.data if me.uv_layers else None
    vuv = [[] for _ in range(n)]
    if uvl is not None:
        for lp in me.loops:
            vuv[lp.vertex_index].append(tuple(uvl[lp.index].uv))
    e.to_mesh_clear()
    return co, nr, vuv


MAT = {"female_casualsuit01": ("Clothes", "tex_suit_diffuse.png", 0.92),   # pamuk + kot: mat kumaş
       "shoes04": ("Shoes", "tex_shoes_diffuse.png", 0.5)}                  # deri


def cloth_material(n, data):
    name, tex, rough = MAT[n]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; bs = nt.nodes["Principled BSDF"]
    tx = nt.nodes.new("ShaderNodeTexImage"); tx.image = bpy.data.images.load(os.path.join(OUT, tex))
    nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Specular IOR Level"].default_value = 0.3 if rough > 0.8 else 0.5
    npath = os.path.join(data, "clothes", n, n + "_normal.png")
    if os.path.exists(npath):
        ni = bpy.data.images.load(npath); ni.colorspace_settings.name = "Non-Color"
        tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = ni
        nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 1.0
        nt.links.new(tn.outputs["Color"], nm.inputs["Color"]); nt.links.new(nm.outputs["Normal"], bs.inputs["Normal"])
    return m


def main():
    open(LOG, "w").close()
    glb = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
    from bl_ext.blender_org.mpfb.services import HumanService, TargetService, LocationService
    DATA = LocationService.get_user_data()
    bpy.ops.wm.read_factory_settings(use_empty=True)

    # ---- 1) MPFB insanı + giysiler
    info = HumanService._create_default_human_info_dict()
    info["name"] = "mh"; info["phenotype"] = PHENO; info["targets"] = []; info["rig"] = ""
    st = HumanService.get_default_deserialization_settings()
    st["subdiv_levels"] = 0; st["material_instances"] = "NEVER"
    bm = HumanService.deserialize_from_dict(info, st)
    cl = {}
    for n in CLOTHES:
        p = os.path.join(DATA, "clothes", n, n + ".mhclo")
        cl[n] = HumanService.add_mhclo_asset(p, bm, asset_type="Clothes", subdiv_levels=0, material_type="MAKESKIN")
        log("added", n, len(cl[n].data.vertices))
    for md in bm.modifiers:
        if md.type == "MASK": md.show_viewport = False   # köşe sırası taban meshle aynı kalsın
    bpy.context.view_layer.update()
    Pm, _, UVm = world_co(bm)
    # örtülen köşeler (MPFB delete grupları)
    dele = np.zeros(len(Pm), bool)
    for n in CLOTHES:
        vg = bm.vertex_groups.get("Delete." + n)
        if vg is None: log("no delete group", n); continue
        for v in bm.data.vertices:
            for g in v.groups:
                if g.group == vg.index and g.weight > 0.5: dele[v.index] = True
    log("mpfb verts", len(Pm), "delete", int(dele.sum()))
    mh_objs = [o for o in bpy.data.objects]

    # ---- 2) GLB
    bpy.ops.import_scene.gltf(filepath=glb)
    new = [o for o in bpy.data.objects if o not in mh_objs]
    arm = next(o for o in new if o.type == "ARMATURE")
    body = next(o for o in new if o.type == "MESH" and o.name == "Body")
    top = next(o for o in new if o.type == "MESH" and o.name == "Top")
    # GLB'yi dinlenme pozunda değerlendir
    arm.data.pose_position = "REST"
    for o in new:
        if o.type == "MESH" and o.data.shape_keys:
            for kb in o.data.shape_keys.key_blocks: kb.value = 0
    bpy.context.view_layer.update()

    # UV -> MPFB köşe
    uvp, uvi = [], []
    for i, L in enumerate(UVm):
        for u in L: uvp.append(u); uvi.append(i)
    uvp = np.array(uvp); uvi = np.array(uvi)
    kd = KDTree(len(uvp))
    for k, u in enumerate(uvp): kd.insert((u[0], u[1], 0), k)
    kd.balance()

    def match(o, tag):
        P, N, UV = world_co(o)
        src, dst, gidx = [], [], []
        for i, L in enumerate(UV):
            if not L: continue
            best = None
            for u in L:
                _, k, d = kd.find((u[0], u[1], 0))
                if d < 2e-4 and (best is None or d < best[1]): best = (k, d)
            if best is None: continue
            j = uvi[best[0]]
            # aynı UV'de birden fazla MPFB köşesi (dikiş): konumca en yakını
            if np.linalg.norm(Pm[j] - P[i]) > 0.15: continue
            src.append(j); dst.append(P[i]); gidx.append(i)
        log(tag, "verts", len(P), "matched", len(src))
        return np.array(src, int), np.array(dst), np.array(gidx, int), P

    sb, db, gb, Pbody = match(body, "Body")
    Db = db - Pm[sb]
    log("body disp median", np.round(np.median(np.linalg.norm(Db, axis=1)), 4), "max", np.round(np.linalg.norm(Db, axis=1).max(), 4))
    # Not: Top (eski üst) yer değiştirme kaynağı değildir; Top yalnız şişirilmiş gövdeydi, gövdenin kendisi MPFB ile aynı.
    # Örtülen gövde silindiği için Top altında Body yok; giysiler o bölgede MPFB gövdesine oturur.
    src = sb; D = Db
    log("disp median", np.round(np.median(np.linalg.norm(D, axis=1)), 4), "p95", np.round(np.percentile(np.linalg.norm(D, axis=1), 95), 4))
    kd2 = KDTree(len(src))
    for k, j in enumerate(src): kd2.insert(Pm[j].tolist(), k)
    kd2.balance()

    # ---- 3) giysileri taşı
    # ağırlık kaynağı: Body + Top kopyası
    srcw = body.copy(); srcw.data = body.data.copy(); bpy.context.scene.collection.objects.link(srcw)
    topc = top.copy(); topc.data = top.data.copy(); bpy.context.scene.collection.objects.link(topc)
    for o in (srcw, topc):
        if o.data.shape_keys:
            o.active_shape_key_index = 0; o.shape_key_clear()
        for md in list(o.modifiers): o.modifiers.remove(md)
    bpy.ops.object.select_all(action="DESELECT")
    srcw.select_set(True); topc.select_set(True); bpy.context.view_layer.objects.active = srcw
    bpy.ops.object.join()
    srcw.name = "WeightSrc"
    srcw.parent = None; srcw.matrix_world = body.matrix_world.copy()
    bones = [b.name for b in arm.data.bones]

    outs = []
    for n, o in cl.items():
        P, N, _ = world_co(o)
        newP = np.empty_like(P)
        for i, x in enumerate(P):
            hits = kd2.find_n(x.tolist(), KNN)
            w = np.array([1.0 / (h[2] + 1e-3) ** 2 for h in hits]); w /= w.sum()
            newP[i] = x + (w[:, None] * D[[h[1] for h in hits]]).sum(0)
        newP += N * PAD.get(n, 0.0)
        # bağımsız mesh: değiştiricileri uygula, dünya koordinatına yaz
        me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        Minv = np.array(body.matrix_world.inverted())
        loc = newP @ Minv[:3, :3].T + Minv[:3, 3]
        me.vertices.foreach_set("co", loc.ravel())
        me.update()
        ob = bpy.data.objects.new("Cloth_" + n, me); bpy.context.scene.collection.objects.link(ob)
        ob.matrix_world = body.matrix_world.copy()
        for b in bones: ob.vertex_groups.new(name=b)
        dt = ob.modifiers.new("dt", "DATA_TRANSFER"); dt.object = srcw
        dt.use_vert_data = True; dt.data_types_verts = {"VGROUP_WEIGHTS"}
        dt.vert_mapping = "POLYINTERP_NEAREST"; dt.layers_vgroup_select_src = "ALL"; dt.layers_vgroup_select_dst = "NAME"
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier="dt")
        # en fazla 4 etki, normalize
        bpy.ops.object.select_all(action="DESELECT"); ob.select_set(True)
        bpy.ops.object.vertex_group_limit_total(limit=4)
        bpy.ops.object.vertex_group_normalize_all(lock_active=False)
        ob.parent = arm; ob.matrix_parent_inverse = arm.matrix_world.inverted()
        am = ob.modifiers.new("Armature", "ARMATURE"); am.object = arm
        ob.data.materials.clear(); ob.data.materials.append(cloth_material(n, DATA))
        outs.append(ob)
        log(n, "verts", len(me.vertices), "moved median", np.round(np.median(np.linalg.norm(newP - P, axis=1)), 4))

    # ---- 3b) kotun içinde kalan çorap/ayakkabı yüzleri silinir (en yakın kot yüzeyinin içinde ya da 3 mm yakınında)
    import bmesh
    from mathutils.bvhtree import BVHTree
    suit = next(o for o in outs if "casualsuit" in o.name); shoe = next(o for o in outs if "shoes" in o.name)
    bm_s = bmesh.new(); bm_s.from_mesh(suit.data); bm_s.transform(suit.matrix_world)
    bvh = BVHTree.FromBMesh(bm_s)
    bm2 = bmesh.new(); bm2.from_mesh(shoe.data); bm2.verts.ensure_lookup_table()
    M = shoe.matrix_world
    zf = min((M @ v.co).z for v in bm2.verts)
    hid = set()
    for v in bm2.verts:
        p = M @ v.co
        if p.z < zf + 0.10: continue                     # ayakkabının kendisi (yaka altı) korunur
        q, nq, _, d = bvh.find_nearest(p, 0.06)
        if q is not None and (p - q).dot(nq) < 0.003: hid.add(v.index)
    dead = [f for f in bm2.faces if any(v.index in hid for v in f.verts)]
    bmesh.ops.delete(bm2, geom=dead, context="FACES")
    bmesh.ops.delete(bm2, geom=[v for v in bm2.verts if not v.link_faces], context="VERTS")
    bm2.to_mesh(shoe.data); shoe.data.update(); bm2.free(); bm_s.free()
    log("shoe faces hidden under jeans removed", len(dead))

    # ---- 4) örtülen Body köşeleri (glTF uzayı: x, z, -y)
    kill = [Pbody[gi] for s, gi in zip(sb, gb) if dele[s]]
    kill = [[float(p[0]), float(p[2]), float(-p[1])] for p in kill]
    json.dump({"positions": kill}, open(os.path.join(OUT, "clothes_delete.json"), "w"))
    log("body verts to delete", len(kill), "of", len(Pbody))

    # önizleme için .blend
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "redress.blend"))
    # ---- dışa aktar: yalnız iskelet + giysiler
    arm.data.pose_position = "POSE"
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    for ob in outs: ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "clothes.glb"), use_selection=True, export_format="GLB",
                              export_skins=True, export_morph=False, export_animations=False,
                              export_image_format="AUTO", export_apply=False)
    log("OK")


try:
    main()
except Exception:
    log(traceback.format_exc())
