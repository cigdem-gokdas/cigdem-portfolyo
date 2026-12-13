"""Şablon kafalı avatarı TalkingHead GLB'sine çevirir (Blender, başsız).

Girdi: out/mh_dress.blend (mh_dress.py + mh_eyetex.py sonrası).  Çıktı: out/raw_v2.glb (+ out/mh_export.blend)
 - Gövde/iskelet: MPFB insanı (Mixamo); yüz anahtarları (52 ARKit + viseme) Body üzerinde.
 - Üst giysi: build_avatar.py make_top (cigdem.json 'top'), örttüğü gövde yüzleri silinir.
 - Hunyuan kabuğundan yalnız saç + kulaklar kalır (çene altındaki ten/siyah üst atılır); ağırlıklar z'ye göre Head/Neck/Spine2.
 - Göz küreleri + korneaları: LeftEye/RightEye kemikleri ve eyeLook* şekil anahtarları.
Sonra: fix_skeleton.py + gltf-transform (mh_build.sh).
"""
import os
import sys
import traceback

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
AVD = os.path.dirname(HERE)
OUT = os.path.join(AVD, "out")
LOG = os.path.join(OUT, "mh_export.log")


def log(*a):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(" ".join(str(x) for x in a) + "\n")


open(LOG, "w").close()
# build_avatar.py fonksiyonları (main çağrılmadan)
_P = os.path.join(AVD, "build_avatar.py")
_src = open(_P, encoding="utf-8").read().rstrip()
assert _src.endswith("main()")
sys.argv = ["blender", "--", "--config", os.path.join(AVD, "cigdem.json")]
G = {"__file__": _P, "__name__": "build_avatar_mod"}
exec(compile(_src[:-6], _P, "exec"), G)
bpy = G["bpy"]
import bmesh  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

ARKIT = ['browDownLeft', 'browDownRight', 'browInnerUp', 'browOuterUpLeft', 'browOuterUpRight', 'cheekPuff', 'cheekSquintLeft',
         'cheekSquintRight', 'eyeBlinkLeft', 'eyeBlinkRight', 'eyeLookDownLeft', 'eyeLookDownRight', 'eyeLookInLeft', 'eyeLookInRight',
         'eyeLookOutLeft', 'eyeLookOutRight', 'eyeLookUpLeft', 'eyeLookUpRight', 'eyeSquintLeft', 'eyeSquintRight', 'eyeWideLeft',
         'eyeWideRight', 'jawForward', 'jawLeft', 'jawOpen', 'jawRight', 'mouthClose', 'mouthDimpleLeft', 'mouthDimpleRight',
         'mouthFrownLeft', 'mouthFrownRight', 'mouthFunnel', 'mouthLeft', 'mouthLowerDownLeft', 'mouthLowerDownRight', 'mouthPressLeft',
         'mouthPressRight', 'mouthPucker', 'mouthRight', 'mouthRollLower', 'mouthRollUpper', 'mouthShrugLower', 'mouthShrugUpper',
         'mouthSmileLeft', 'mouthSmileRight', 'mouthStretchLeft', 'mouthStretchRight', 'mouthUpperUpLeft', 'mouthUpperUpRight',
         'noseSneerLeft', 'noseSneerRight', 'tongueOut']
VISEMES = ['viseme_' + v for v in ('sil', 'PP', 'FF', 'TH', 'DD', 'kk', 'CH', 'SS', 'nn', 'RR', 'aa', 'E', 'I', 'O', 'U')]


def ss(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def wco(o):
    a = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", a)
    M = np.array(o.matrix_world)
    return a.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]


def bake_world(o):
    """Nesne dönüşümünü köşelere (ve şekil anahtarlarına) göm, dönüşümü birim yap."""
    M = o.matrix_world.copy()
    o.parent = None
    me = o.data
    if me.shape_keys:
        Mn = np.array(M)
        for kb in me.shape_keys.key_blocks:
            k = np.empty(len(me.vertices) * 3, np.float32); kb.data.foreach_get("co", k)
            kb.data.foreach_set("co", (k.reshape(-1, 3) @ Mn[:3, :3].T + Mn[:3, 3]).astype(np.float32).ravel())
    me.transform(M)
    o.matrix_world = Matrix.Identity(4)
    me.update()


def set_weights(o, W, bones):
    for vg in list(o.vertex_groups):
        o.vertex_groups.remove(vg)
    s = W.sum(1, keepdims=True); s[s < 1e-9] = 1; W = W / s
    gs = {b: o.vertex_groups.new(name=b) for b in bones}
    for j, b in enumerate(bones):
        idx = np.nonzero(W[:, j] > 1e-4)[0]
        for i in idx:
            gs[b].add([int(i)], float(W[i, j]), "REPLACE")


def attach(o, rig):
    o.parent = rig
    o.matrix_parent_inverse = Matrix.Identity(4)
    o.modifiers.clear()
    md = o.modifiers.new("Armature", "ARMATURE"); md.object = rig


def vertex_colors_from_texture(o):
    """Köşe başına doku rengi (loop UV'lerinden ortalama)."""
    me = o.data
    m = me.materials[0]
    img = next(n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image and "normal" not in n.image.name
               and "metal" not in n.image.name)
    w, h = img.size
    px = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(px); px = px.reshape(h, w, 4)
    uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers.active.data.foreach_get("uv", uv); uv = uv.reshape(-1, 2)
    vi = np.empty(len(me.loops), np.int64); me.loops.foreach_get("vertex_index", vi)
    x = np.clip((uv[:, 0] % 1) * w, 0, w - 1).astype(int); y = np.clip((uv[:, 1] % 1) * h, 0, h - 1).astype(int)
    c = px[y, x, :3]
    s = np.zeros((len(me.vertices), 3)); n = np.zeros(len(me.vertices))
    np.add.at(s, vi, c); np.add.at(n, vi, 1)
    return s / np.maximum(n, 1)[:, None]


def main():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "mh_dress.blend"))
    sc = bpy.context.scene
    body = bpy.data.objects["mh.body"]
    rig = body.parent
    assert rig and rig.type == "ARMATURE", "gövdenin iskeleti yok"
    log("rig", rig.name, "bones", len(rig.data.bones))
    for o in [o for o in bpy.data.objects if o.name in ("HY3",)]:
        bpy.data.objects.remove(o)

    # ---- Top + örtülen gövde
    top = G["make_top"](body)
    G["check_cover"](body, top, "dinlenme")
    G["mask_body"](body)

    # ---- kemik konumları
    def bone_w(n, tail=False):
        b = rig.data.bones[n]
        return np.array(rig.matrix_world @ (b.tail_local if tail else b.head_local))
    HEAD_PIV = bone_w("mixamorig:Head"); NECK_BASE = bone_w("mixamorig:Neck")
    log("head pivot", HEAD_PIV.round(3), "neck base", NECK_BASE.round(3))

    # ---- göz küreleri / korneaları: dönüşüm göm, kemik ekle
    eyes = {sd: bpy.data.objects["Eye" + sd] for sd in ("Left", "Right")}
    corn = {sd: bpy.data.objects["Cornea" + sd] for sd in ("Left", "Right")}
    for o in list(eyes.values()) + list(corn.values()):
        bake_world(o)
    # ---- çizgi film oranı: kafa, boyun tabanından baş pivotuna yumuşak geçişle HEAD_SCALE kat büyür
    HEAD_SCALE = float(os.environ.get("HEAD_SCALE", "1.3"))
    C = np.array([0.0, HEAD_PIV[1], HEAD_PIV[2]])

    def warp(P):
        k = 1 + (HEAD_SCALE - 1) * ss(NECK_BASE[2] - 0.01, HEAD_PIV[2], P[:, 2])
        return C + (P - C) * k[:, None]

    def warp_obj(o):
        M = np.array(o.matrix_world); Mi = np.linalg.inv(M)
        me = o.data; n = len(me.vertices)
        def tr(L):
            W_ = L @ M[:3, :3].T + M[:3, 3]
            return (warp(W_) @ Mi[:3, :3].T + Mi[:3, 3]).astype(np.float32)
        if me.shape_keys:
            for kb in me.shape_keys.key_blocks:
                k = np.empty(n * 3, np.float32); kb.data.foreach_get("co", k)
                kb.data.foreach_set("co", tr(k.reshape(-1, 3)).ravel())
        c = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", c)
        me.vertices.foreach_set("co", tr(c.reshape(-1, 3)).ravel()); me.update()
    bake_world(bpy.data.objects["HYShell"])
    for o in [body, bpy.data.objects["HYShell"]] + list(eyes.values()) + list(corn.values()) + \
            [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith(("mh.teeth", "mh.tongue"))]:
        warp_obj(o)
    log("head scaled", HEAD_SCALE)
    EC = {sd: wco(o).mean(0) for sd, o in eyes.items()}
    log("eye centres", {k: v.round(4).tolist() for k, v in EC.items()})
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb = rig.data.edit_bones; inv = rig.matrix_world.inverted()
    for sd, c in EC.items():
        b = eb.new("mixamorig:%sEye" % sd)
        b.head = inv @ Vector(c); b.tail = inv @ Vector(c + np.array([0, 0, 0.03])); b.roll = 0
        b.parent = eb["mixamorig:Head"]; b.use_deform = True
    bpy.ops.object.mode_set(mode="OBJECT")
    for sd in ("Left", "Right"):
        for o in (eyes[sd], corn[sd]):
            for vg in list(o.vertex_groups):
                o.vertex_groups.remove(vg)
            o.vertex_groups.new(name="mixamorig:%sEye" % sd).add(list(range(len(o.data.vertices))), 1.0, "REPLACE")
            attach(o, rig)
            # eyeLook* anahtarları (TalkingHead bakışı morph ile sürer)
            base = wco(o)
            if not o.data.shape_keys:
                o.shape_key_add(name="Basis")
            for k in [k for k in o.data.shape_keys.key_blocks if k.name.startswith("eyeLook")]:
                o.shape_key_remove(k)
            th = 0.40; sx = 1 if sd == "Left" else -1
            spec = {"eyeLookOut" + sd: ("Z", th * sx), "eyeLookIn" + sd: ("Z", -th * sx),
                    "eyeLookUp" + sd: ("X", -th), "eyeLookDown" + sd: ("X", th)}
            for nm, (ax, ang) in spec.items():
                R = np.array(Matrix.Rotation(ang, 3, ax))
                kb = o.shape_key_add(name=nm, from_mix=False)
                kb.data.foreach_set("co", ((base - EC[sd]) @ R.T + EC[sd]).astype(np.float32).ravel())

    # ---- Hunyuan kabuğu: saç + kulak
    sh = bpy.data.objects["HYShell"]
    bake_world(sh)
    col = vertex_colors_from_texture(sh)
    co = wco(sh)
    chin_z = HEAD_PIV[2] - 0.035
    lum = col.mean(1)
    import colorsys
    hsv = np.array([colorsys.rgb_to_hsv(*c_) for c_ in col])
    skin = ((hsv[:, 0] < 0.026) | (hsv[:, 0] > 0.97)) & (hsv[:, 1] > 0.3) & (hsv[:, 2] > 0.25)
    skin |= (col[:, 0] > 0.55) & ((col[:, 0] - col[:, 1]) > 0.13)
    dark = lum < 0.09
    z_top = NECK_BASE[2] - G["cfg"]["top"]["below_neck"]
    xmid = (EC["Left"][0] + EC["Right"][0]) / 2
    kill = (((co[:, 2] < chin_z) & (hsv[:, 2] > 0.42)) | (np.abs(co[:, 0] - xmid) > 0.15)) & skin
    kill |= (co[:, 2] < z_top + 0.01) & dark
    pink = ((hsv[:, 0] < 0.045) | (hsv[:, 0] > 0.95)) & (hsv[:, 1] > 0.2) & (hsv[:, 2] > 0.5)
    kill |= pink & (co[:, 2] < chin_z) & (np.abs(co[:, 0] - xmid) > 0.13)
    kill |= co[:, 2] < NECK_BASE[2] - 0.12
    # çene altında gövdeye/üste yapışık ya da içinde kalan HY parçaları (omuz hareketinde içinden geçer)
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    near_n = 0
    for ob_ in (body, top):
        tree = BVHTree.FromObject(ob_, dg)
        for i in np.nonzero((co[:, 2] < chin_z) & ~kill)[0]:
            loc, nrm, _, dist = tree.find_nearest(Vector(co[i]), 0.03)
            if loc is None:
                continue
            if dist < 0.006 or (Vector(co[i]) - loc).dot(nrm) < 0:
                kill[i] = True; near_n += 1
    log("HY near body removed", near_n)
    bm = bmesh.new(); bm.from_mesh(sh.data); bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.nonzero(kill)[0]], context="VERTS")
    # küçük parçaları at: önce UV dikişlerini kaynakla (köşe UV'leri korunur), gerçek bağlantı ortaya çıksın
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.verts.ensure_lookup_table(); seen = set(); comps = []
    for v in bm.verts:
        if v.index in seen:
            continue
        st = [v]; cp = []; seen.add(v.index)
        while st:
            x = st.pop(); cp.append(x)
            for e in x.link_edges:
                y = e.other_vert(x)
                if y.index not in seen:
                    seen.add(y.index); st.append(y)
        comps.append(cp)
    # glTF ağı UV dikişlerinde kopuk: saç yüzeyi küçük adacıklardan oluşur; yalnız çene altındaki kırıntıları at
    SMALL = int(os.environ.get("HAIR_SMALL", "1500"))
    small = [x for cp in comps if (len(cp) < SMALL and np.mean([q.co.z for q in cp]) < chin_z) or len(cp) < 30 for x in cp]
    sizes = sorted(len(cp) for cp in comps)
    log("components", len(comps), "removed verts", len(small), "largest", sizes[-5:])
    bmesh.ops.delete(bm, geom=small, context="VERTS")
    bm.to_mesh(sh.data); bm.free(); sh.data.update()
    log("HYShell kept", len(sh.data.vertices), "killed", int(kill.sum()), "components", len(comps))
    # dosya boyutu: saçı seyrelt (UV korunur)
    dm = sh.modifiers.new("Dec", "DECIMATE"); dm.ratio = 0.35
    bpy.context.view_layer.objects.active = sh
    bpy.ops.object.modifier_apply(modifier=dm.name)
    log("Hair decimated", len(sh.data.vertices))
    co = wco(sh)
    bones = ["mixamorig:Head", "mixamorig:Neck", "mixamorig:Spine2"]
    z = co[:, 2]
    a = ss(NECK_BASE[2] - 0.05, NECK_BASE[2] + 0.01, z)        # Spine2 -> Neck
    b = ss(HEAD_PIV[2] - 0.08, HEAD_PIV[2] - 0.02, z)          # Neck -> Head
    W = np.c_[b, (1 - b) * a, (1 - b) * (1 - a)]
    # boyun altı: en yakın gövde köşesinin omuz/gövde ağırlıkları (kol kalkınca omuz saçın içinden geçmesin)
    ALLOW = ["mixamorig:" + n for n in ("Spine", "Spine1", "Spine2", "Neck", "LeftShoulder", "RightShoulder", "LeftArm", "RightArm")]
    bones = bones + [n for n in ALLOW if n not in bones]
    W = np.c_[W, np.zeros((len(W), len(bones) - W.shape[1]))]
    bco = wco(body)
    gidx = {vg.index: vg.name for vg in body.vertex_groups}
    BW = np.zeros((len(bco), len(bones)))
    for v in body.data.vertices:
        for g in v.groups:
            nm = gidx.get(g.group)
            if nm in bones:
                BW[v.index, bones.index(nm)] += g.weight
    for j, nm in enumerate(bones):
        if nm.endswith("Arm"):
            BW[:, j] *= 0.5
    from mathutils.kdtree import KDTree
    kd = KDTree(len(bco))
    for i, p_ in enumerate(bco): kd.insert(p_, i)
    kd.balance()
    tw = (1 - b) * ss(NECK_BASE[2] + 0.02, NECK_BASE[2] - 0.04, z)      # boyun altına doğru aktarılan ağırlık
    for i in np.nonzero(tw > 0.01)[0]:
        _, j, _ = kd.find(co[i])
        bw = BW[j]
        if bw.sum() > 1e-6:
            W[i] = (1 - tw[i]) * W[i] + tw[i] * bw / bw.sum()
    set_weights(sh, W, bones); attach(sh, rig)
    sh.name = "Hair"; sh.data.name = "Hair"
    # glTF yalnız doku -> Base Color düzenini taşır: düğüm sonucunu (renk düzeltmeleri) yeni dokuya pişir, sonra düğümleri at
    hm = sh.data.materials[0]; nt = hm.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    src = next(n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and n.image.name.endswith("20250901"))
    bimg = bpy.data.images.new("HairColor", *src.image.size); bimg.colorspace_settings.name = "sRGB"
    base = nt.nodes.new("ShaderNodeTexImage"); base.image = bimg; nt.nodes.active = base
    base.location = src.location
    sc.render.engine = "CYCLES"; sc.cycles.samples = 1
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"; prefs.get_devices()
        for d in prefs.devices: d.use = d.type == "OPTIX"
        sc.cycles.device = "GPU"
    except Exception as e:
        log("gpu", e)
    for o in bpy.data.objects: o.select_set(False)
    sh.select_set(True); bpy.context.view_layer.objects.active = sh
    bk = sc.render.bake; bk.use_selected_to_active = False; bk.margin = 4
    bk.use_pass_direct = False; bk.use_pass_indirect = False; bk.use_pass_color = True
    bpy.ops.object.bake(type="DIFFUSE")
    bimg.pack()
    log("hair colour baked", bimg.size[:])
    for n in [n for n in nt.nodes if n.type in ("ATTRIBUTE", "HUE_SAT", "MIX", "MATH")]:
        nt.nodes.remove(n)
    for l in list(bsdf.inputs["Base Color"].links):
        nt.links.remove(l)
    nt.links.new(base.outputs["Color"], bsdf.inputs["Base Color"])
    # HY'nin köşe renk öznitelikleri glTF'de COLOR_0 olarak dokuyla çarpılır (saç kararır): at
    for ca in list(sh.data.color_attributes):
        sh.data.color_attributes.remove(ca)

    # ---- eksik ARKit/viseme adları için boş anahtar; yardımcı anahtarlar dursun
    kb = body.data.shape_keys.key_blocks
    for nm in ARKIT + VISEMES:
        if nm not in kb:
            body.shape_key_add(name=nm, from_mix=False)
            log("stub", nm)
    for k in body.data.shape_keys.key_blocks:
        k.value = 0.0; k.slider_min = 0.0; k.slider_max = 1.0

    # ---- adlar, malzemeler, dışa aktarım
    for o in [o for o in bpy.data.objects if o.type == "MESH"]:
        if o.name.startswith("mh.teeth"):
            o.name = "Teeth"
        elif o.name.startswith("mh.tongue"):
            o.name = "Tongue"
    for bn in rig.data.bones:
        bn.name = bn.name.replace("mixamorig:", "")
    rig.name = "Armature"; rig.data.name = "Armature"
    body.name = "Body"; body.data.name = "Body"
    for o in [o for o in bpy.data.objects if o.type == "MESH"]:
        o.data.update()
        sk = o.data.shape_keys
        log("MESH", o.name, len(o.data.vertices), "keys", len(sk.key_blocks) - 1 if sk else 0,
            "mats", [m.name for m in o.data.materials])
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "mh_export.blend"))
    G["export_glb"](os.path.join(OUT, "raw_v2.glb"))
    log("OK")


try:
    main()
except Exception:
    log(traceback.format_exc())
