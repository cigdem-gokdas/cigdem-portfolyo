"""MPFB (MakeHuman, CC0) şablon insanı: genç kadın, Mixamo iskeleti, göz/diş/dil, 52 ARKit faceunit + 15 Meta visemi.
Çıktı: tools/avatar/out/mh_template.blend  (+ mh_front.png önizleme)  Log: tools/avatar/out/mh_template.log
Gereken: MPFB eklentisi + makehuman_system_assets_cc0, faceunits01, visemes02 paketleri (MPFB kullanıcı veri klasöründe).
Çalıştırma: blender -b -P tools/avatar/v2/mh_template.py
"""
import bpy, glob, os, traceback
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, "..", "out"))
LOG = os.path.join(OUT, "mh_template.log")
EYE_TARGETS = {"l-eye-height1-incr": 1.0, "r-eye-height1-incr": 1.0, "l-eye-height2-incr": 1.0, "r-eye-height2-incr": 1.0,
               "l-eye-height3-incr": 1.0, "r-eye-height3-incr": 1.0, "l-eye-scale-incr": 1.0, "r-eye-scale-incr": 1.0}
PHENO = {"gender": 0.0, "age": 0.45, "muscle": 0.12, "weight": 0.33, "proportions": 0.6, "height": 0.3,
         "cupsize": 0.4, "firmness": 0.55, "race": {"caucasian": 0.8, "asian": 0.1, "african": 0.1}}


def log(*a):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(" ".join(str(x) for x in a) + "\n")


def main():
    open(LOG, "a" if os.environ.get("MH_PRE") else "w").close()
    from bl_ext.blender_org.mpfb.services import (HumanService, FaceService, TargetService, ExportService,
                                                  LocationService)
    DATA = LocationService.get_user_data()

    def find(sub, name, ext):
        h = glob.glob(os.path.join(DATA, sub, name, "*" + ext)) or glob.glob(os.path.join(DATA, sub, "**", name + ext), recursive=True)
        if not h: raise FileNotFoundError(sub + "/" + name)
        return os.path.basename(h[0])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    info = HumanService._create_default_human_info_dict()
    info["name"] = "mh"; info["phenotype"] = PHENO; info["targets"] = []; info["rig"] = "mixamo"
    info["eyes"] = find("eyes", "low-poly", ".mhclo")
    info["teeth"] = find("teeth", "teeth_base", ".mhclo")
    info["tongue"] = find("tongue", "tongue01", ".mhclo")
    info["skin_mhmat"] = find("skins", "young_caucasian_female", ".mhmat")
    info["skin_material_type"] = "MAKESKIN"; info["eyes_material_type"] = "MAKESKIN"
    st = HumanService.get_default_deserialization_settings()
    st["subdiv_levels"] = 0; st["material_instances"] = "NEVER"
    if os.environ.get("MH_PRE"):
        # ön büyütme: göz hedefleri pişirilmiş insan, aynı yardımcı temizliği (köşe sırası aynı kalır)
        info["targets"] = [{"target": k, "value": v} for k, v in EYE_TARGETS.items()]
        bm = HumanService.deserialize_from_dict(info, st)
        TargetService.bake_targets(bm)
        ExportService.bake_modifiers_remove_helpers(bm, bake_masks=True, bake_subdiv=False, remove_helpers=True, also_proxy=False)
        M = np.array(bm.matrix_world); n = len(bm.data.vertices)
        co = np.empty(n * 3); bm.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        np.save(os.path.join(OUT, "mh_pre.npy"), co)
        log("pre verts", n, "OK")
        return
    bm = HumanService.deserialize_from_dict(info, st)
    TargetService.bake_targets(bm)
    FaceService.load_targets(bm, load_microsoft_visemes=False, load_meta_visemes=True, load_arkit_faceunits=True)
    FaceService.interpolate_targets(bm)
    ExportService.bake_modifiers_remove_helpers(bm, bake_masks=True, bake_subdiv=False, remove_helpers=True, also_proxy=False)
    for md in list(bm.modifiers):
        if md.type == "MASK": bm.modifiers.remove(md)
    for o in [o for o in bpy.data.objects if o.type == "MESH"]:
        sk = o.data.shape_keys
        if not sk: continue
        base = np.empty(len(o.data.vertices) * 3, np.float32); sk.reference_key.data.foreach_get("co", base)
        for kb in list(sk.key_blocks):
            if kb == sk.reference_key: continue
            nm = TargetService.decode_shapekey_name(kb.name) if kb.name.startswith("$") else kb.name
            kb.name = os.path.basename(nm).replace(".target", ""); kb.value = 0.0
            co = np.empty_like(base); kb.data.foreach_get("co", co)
            if np.abs(co - base).max() < 1e-6: o.shape_key_remove(kb)
        log(o.name, "verts", len(o.data.vertices), "keys", len(sk.key_blocks) - 1 if o.data.shape_keys else 0)
    names = [k.name for k in bm.data.shape_keys.key_blocks]
    log("basemesh keys:", ", ".join(names))
    rig = bm.parent
    log("rig", rig.name if rig else None, "bones", len(rig.data.bones) if rig else 0)
    # yüz önizlemesi
    co = np.array([v.co for v in bm.data.vertices]) @ np.array(bm.matrix_world)[:3, :3].T + np.array(bm.matrix_world.translation)
    top = co[:, 2].max()
    head = co[co[:, 2] > top - 0.25]
    log("head bbox", head.min(0).round(4).tolist(), head.max(0).round(4).tolist())
    sc = bpy.context.scene
    cam = bpy.data.cameras.new("cam"); cam.type = "ORTHO"; cam.ortho_scale = 0.28
    co_ = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co_)
    co_.location = (0, -1.0, top - 0.12); co_.rotation_euler = (np.pi / 2, 0, 0); sc.camera = co_
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(sun)
    sun.rotation_euler = (1.1, 0, 0.3)
    sc.render.engine = "BLENDER_EEVEE"; sc.render.resolution_x = sc.render.resolution_y = 700
    sc.render.filepath = os.path.join(OUT, "mh_front.png"); bpy.ops.render.render(write_still=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "mh_template.blend"))
    log("OK")


try:
    main()
except Exception:
    log(traceback.format_exc())
