"""Referans cizime benzer aksam restorani bust sahnesi (Blender / bpy).

Kullanim (baska betikten):
    sys.path.insert(0, "<...>/tools/avatar/v2"); import scene_ref
    scene_ref.setup(["Head", "Body"], (0, 0, 1.6), 0.24)
    scene_ref.render("out.png")
Dunya ekseni: yukari +Z, karakter -Y'ye bakar; kamera -Y'de, +Y'ye bakar.
"""
import math
import os
import sys
import time
import traceback

import bpy
import mathutils

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT_DIR = os.path.join(ROOT, "tools", "avatar", "out")
REF_PATH = os.path.join(ROOT, "tools", "avatar", "ref", "cigdem_ref.jpg")
if HERE not in sys.path:
    sys.path.insert(0, HERE)

RES_X, RES_Y = 1020, 1114
FACE_FRAC = 0.48     # bas (tepe-cene) kadraj yuksekliginin orani
TOP_MARGIN = 0.03    # sac tepesi ustunde bosluk


def _collection(name):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def _setup_render():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    cy.samples = 256
    cy.use_denoising = True
    try:
        cy.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    sc.render.resolution_x, sc.render.resolution_y = RES_X, RES_Y
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"
    for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            sc.view_settings.look = look
            break
        except Exception:
            continue
    sc.view_settings.exposure = 0.0
    # GPU: OPTIX > CUDA > CPU
    dev = "CPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for t in ("OPTIX", "CUDA", "HIP", "ONEAPI"):
            try:
                prefs.compute_device_type = t
                prefs.get_devices()
            except Exception:
                continue
            gpus = [d for d in prefs.devices if d.type == t]
            if gpus:
                for d in prefs.devices:
                    d.use = d.type == t
                dev = t
                break
    except Exception:
        pass
    cy.device = "GPU" if dev != "CPU" else "CPU"
    return dev


def _aim(obj, target):
    d = mathutils.Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def _area(name, loc, target, size, energy, color, col):
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = "RECTANGLE"
    ld.size, ld.size_y = size
    ld.energy = energy
    ld.color = color
    ob = bpy.data.objects.new(name, ld)
    col.objects.link(ob)
    ob.location = loc
    _aim(ob, target)
    return ob


BG_EMI = 0.45  # render_v2 ayni degeri kullanir; renkler "son gorunen" degerden bu orana bolunur


def _bg_material():
    """Prosedurel gece restorani/pencere arka plani (tek Emission dugumu).
    Duzlem UV 0..1; gorunen bolge ~ u,v 0.29..0.71. Gorunur-gorsel koordinati:
    uimg = 2.402u-0.702 (soldan saga 0..1), vimg = 2.2v-0.6 (alttan uste 0..1)."""
    m = bpy.data.materials.new("REF_BG_MAT")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N = nt.nodes.new
    L = nt.links.new

    def put(sock, x):
        if hasattr(x, "node"):
            L(x, sock)
        else:
            sock.default_value = x

    def F(c):  # son gorunen renk -> emisyon rengi
        return (c[0] / BG_EMI, c[1] / BG_EMI, c[2] / BG_EMI, 1)

    def math(op, a, b=None, c=None, clamp=False):
        n = N("ShaderNodeMath")
        n.operation = op
        n.use_clamp = clamp
        for i, x in enumerate((a, b, c)):
            if x is not None:
                put(n.inputs[i], x)
        return n.outputs[0]

    def mix(op, a, b, fac=1.0):
        n = N("ShaderNodeMix")
        n.data_type = "RGBA"
        n.blend_type = op
        put(n.inputs[0], fac)
        put(n.inputs[6], a)
        put(n.inputs[7], b)
        return n.outputs[2]

    def ramp(fac, stops, interp="LINEAR"):
        n = N("ShaderNodeValToRGB")
        n.color_ramp.interpolation = interp
        el = n.color_ramp.elements
        for i, (pos, col) in enumerate(stops):
            if len(col) == 1:
                col = (col[0], col[0], col[0], 1)
            if i < 2:
                el[i].position, el[i].color = pos, col
            else:
                e = el.new(pos)
                e.color = col
        L(fac, n.inputs["Fac"])
        return n.outputs["Color"]

    def smooth(val, a, b):  # a -> 0, b -> 1
        n = N("ShaderNodeMapRange")
        n.interpolation_type = "SMOOTHSTEP"
        n.inputs["To Min"].default_value = 0.0
        n.inputs["To Max"].default_value = 1.0
        L(val, n.inputs["Value"])
        n.inputs["From Min"].default_value = a
        n.inputs["From Max"].default_value = b
        return n.outputs[0]

    out = N("ShaderNodeOutputMaterial")
    emi = N("ShaderNodeEmission")
    tc = N("ShaderNodeTexCoord")
    sv = N("ShaderNodeSeparateXYZ")
    L(tc.outputs["UV"], sv.inputs["Vector"])
    u, v = sv.outputs["X"], sv.outputs["Y"]
    uimg = math("MULTIPLY_ADD", u, 2.402, -0.702)
    vimg = math("MULTIPLY_ADD", v, 2.2, -0.6)

    # ---- zemin: koyu gece mavisi, ustte gri-mavi cam, altta daha koyu
    base = ramp(vimg, [
        (0.0, F((0.003, 0.005, 0.016))),
        (0.4, F((0.006, 0.011, 0.045))),
        (0.7, F((0.012, 0.022, 0.075))),
        (1.0, F((0.030, 0.040, 0.070))),
    ])
    nz0 = N("ShaderNodeTexNoise")
    nz0.inputs["Scale"].default_value = 5.0
    L(tc.outputs["UV"], nz0.inputs["Vector"])
    glass = ramp(nz0.outputs["Fac"], [(0.35, (0.8,)), (0.65, (1.25,))])
    base = mix("MULTIPLY", base, glass)

    # ---- bokeh: seyrek buyuk yumusak daireler (hucrelerin ~%21'i dolu)
    mp = N("ShaderNodeMapping")  # setup() olcegi buradan ayarlar (tek Mapping)
    mp.inputs["Scale"].default_value = (14, 14, 14)
    L(tc.outputs["UV"], mp.inputs["Vector"])
    vo = N("ShaderNodeTexVoronoi")
    vo.voronoi_dimensions = "2D"
    vo.feature = "F1"
    vo.inputs["Randomness"].default_value = 1.0
    L(mp.outputs["Vector"], vo.inputs["Vector"])
    sep = N("ShaderNodeSeparateColor")
    L(vo.outputs["Color"], sep.inputs["Color"])
    rad = math("MULTIPLY_ADD", sep.outputs["Green"], 0.24, 0.18)
    disk = N("ShaderNodeMapRange")
    disk.interpolation_type = "SMOOTHSTEP"
    disk.inputs["To Min"].default_value = 0.0
    disk.inputs["To Max"].default_value = 1.0
    L(vo.outputs["Distance"], disk.inputs["Value"])
    L(rad, disk.inputs["From Min"])
    L(math("MULTIPLY", rad, 0.5), disk.inputs["From Max"])
    bcol = ramp(sep.outputs["Red"], [
        (0.00, (0, 0, 0, 1)),
        (0.88, F((1.0, 0.22, 0.46))),   # pembe
        (0.91, F((0.12, 0.65, 0.72))),   # turkuaz
        (0.94, F((0.22, 0.72, 0.38))),   # yesil
        (0.96, F((0.95, 0.80, 0.50))),   # sicak beyaz
        (0.98, F((0.95, 0.28, 0.48))),   # pembe
        (0.995, (0, 0, 0, 1)),
    ], "CONSTANT")
    vfade = ramp(vimg, [(0.1, (0.1,)), (0.3, (0.55,)), (0.5, (1.0,)), (1.0, (1.0,))])
    bok = mix("MULTIPLY", bcol, disk.outputs[0])
    bok = mix("MULTIPLY", bok, vfade)
    bok = mix("MULTIPLY", bok, (2.6, 2.6, 2.6, 1))

    # ---- kucuk beyaz parlak noktalar
    vs = N("ShaderNodeVectorMath")
    vs.operation = "MULTIPLY"
    L(mp.outputs["Vector"], vs.inputs[0])
    vs.inputs[1].default_value = (2.4, 2.4, 2.4)
    vs2 = N("ShaderNodeVectorMath")
    vs2.operation = "ADD"
    L(vs.outputs[0], vs2.inputs[0])
    vs2.inputs[1].default_value = (7.3, 3.1, 0.0)
    vo2 = N("ShaderNodeTexVoronoi")
    vo2.voronoi_dimensions = "2D"
    vo2.inputs["Randomness"].default_value = 1.0
    L(vs2.outputs[0], vo2.inputs["Vector"])
    sep2 = N("ShaderNodeSeparateColor")
    L(vo2.outputs["Color"], sep2.inputs["Color"])
    spk = math("MULTIPLY",
               math("GREATER_THAN", sep2.outputs["Red"], 0.93),
               smooth(vo2.outputs["Distance"], 0.16, 0.05))
    spk = mix("MULTIPLY", F((1.3, 1.3, 1.2)), spk)
    spk = mix("MULTIPLY", spk, vfade)

    # ---- sicak lamba parltilari (sag ust)
    def glow(cx, cy, r, col):
        d = N("ShaderNodeVectorMath")
        d.operation = "DISTANCE"
        L(tc.outputs["UV"], d.inputs[0])
        d.inputs[1].default_value = (cx, cy, 0)
        return mix("MULTIPLY", F(col), smooth(d.outputs["Value"], r, 0.0))

    lamp = glow(0.695, 0.695, 0.085, (0.40, 0.19, 0.04))
    lamp = mix("ADD", lamp, glow(0.695, 0.695, 0.06, (0.9, 0.7, 0.3)))
    lamp = mix("ADD", lamp, glow(0.625, 0.68, 0.055, (0.55, 0.40, 0.15)))

    # ---- dikey pencere kayitlari (bulanik koyu sutunlar; sagdakiler altin tonlu)
    bars = ramp(uimg, [
        (0.00, (0.0,)), (0.055, (0.0,)), (0.07, (0.9,)), (0.09, (0.9,)), (0.11, (0.0,)),
        (0.35, (0.0,)), (0.37, (0.6,)), (0.39, (0.0,)),
        (0.56, (0.0,)), (0.58, (0.6,)), (0.60, (0.0,)),
        (0.715, (0.0,)), (0.735, (0.9,)), (0.765, (0.9,)), (0.78, (0.35,)),
        (0.80, (0.9,)), (0.825, (0.0,)), (1.0, (0.0,)),
    ])
    dark = math("SUBTRACT", 1.0, math("MULTIPLY", bars, 0.85))
    gold_r = math("MULTIPLY", bars, smooth(uimg, 0.69, 0.73))
    gold = mix("MULTIPLY", F((0.10, 0.06, 0.02)), gold_r)

    # ---- sag alt sicak ahsap bolme bandi
    bandv = ramp(vimg, [(0.40, (0.0,)), (0.44, (1.0,)), (0.50, (1.0,)), (0.53, (0.0,))])
    bandu = smooth(uimg, 0.80, 0.86)
    nz1 = N("ShaderNodeTexNoise")
    nz1.inputs["Scale"].default_value = 14.0
    L(tc.outputs["UV"], nz1.inputs["Vector"])
    nzr = ramp(nz1.outputs["Fac"], [(0.3, (0.55,)), (0.7, (1.1,))])
    band = math("MULTIPLY", math("MULTIPLY", bandv, bandu), nzr)
    band = mix("MULTIPLY", F((0.34, 0.17, 0.04)), band)

    # ---- bulanik insan siluetleri (sag ve sol orta)
    nz2 = N("ShaderNodeTexNoise")
    nz2.inputs["Scale"].default_value = 26.0
    nz2.inputs["Detail"].default_value = 2.0
    L(tc.outputs["UV"], nz2.inputs["Vector"])
    blobs = ramp(nz2.outputs["Fac"], [(0.45, (0.0,)), (0.62, (1.0,))])
    reg_v = ramp(vimg, [(0.44, (0.0,)), (0.50, (1.0,)), (0.68, (1.0,)), (0.73, (0.0,))])
    reg_u = math("ADD", smooth(uimg, 0.78, 0.84), smooth(uimg, 0.24, 0.12), clamp=True)
    ppl = math("MULTIPLY", math("MULTIPLY", blobs, reg_v), reg_u)
    ppl = mix("MULTIPLY", F((0.20, 0.09, 0.08)), ppl)

    # ---- birlestir
    sc_ = mix("ADD", base, bok)
    sc_ = mix("ADD", sc_, spk)
    sc_ = mix("ADD", sc_, lamp)
    sc_ = mix("ADD", sc_, ppl)
    sc_ = mix("MULTIPLY", sc_, dark)
    sc_ = mix("ADD", sc_, gold)
    sc_ = mix("ADD", sc_, band)
    L(sc_, emi.inputs["Color"])
    emi.inputs["Strength"].default_value = BG_EMI
    L(emi.outputs["Emission"], out.inputs["Surface"])
    return m


def setup(target_obj_names, head_center, head_height):
    """Sahneyi kurar; (cihaz, kamera, mesafe) dondurur."""
    sc = bpy.context.scene
    dev = _setup_render()
    hx, hy, hz = head_center
    for n in target_obj_names:
        ob = bpy.data.objects.get(n)
        if ob is not None:
            ob.hide_render = False

    # temizle (tekrar cagri icin)
    for cn in ("REF_LIGHTS", "REF_BG"):
        c = bpy.data.collections.get(cn)
        if c:
            for o in list(c.objects):
                bpy.data.objects.remove(o, do_unlink=True)
    for o in [o for o in bpy.data.objects if o.name == "REF_CAM"]:
        bpy.data.objects.remove(o, do_unlink=True)

    # kadraj
    H = head_height / FACE_FRAC
    crown = hz + head_height / 2
    top = crown + TOP_MARGIN * H
    cz = top - H / 2
    cam_data = bpy.data.cameras.new("REF_CAM")
    cam_data.lens = 85
    cam_data.sensor_fit = "VERTICAL"
    cam_data.sensor_height = 24.0
    vfov = 2 * math.atan(12.0 / 85.0)
    dist = (H / 2) / math.tan(vfov / 2)
    cam = bpy.data.objects.new("REF_CAM", cam_data)
    sc.collection.objects.link(cam)
    cam.location = (hx, hy - dist, cz - 0.04 * H)  # gozun altindan, hafif yukari bakar
    _aim(cam, (hx, hy, cz))
    sc.camera = cam
    eye = mathutils.Vector((hx, hy, hz + 0.06 * head_height))
    cam_data.dof.use_dof = True
    cam_data.dof.focus_distance = (eye - cam.location).length
    cam_data.dof.aperture_fstop = 2.0
    cam_data.clip_start, cam_data.clip_end = 0.05, 50

    # isiklar
    lc = _collection("REF_LIGHTS")
    tgt = (hx, hy, hz - 0.05 * head_height)
    s = head_height / 0.24  # olcek
    _area("REF_Key", (hx + 0.9 * s, hy - 1.1 * s, hz + 0.55 * s), tgt, (1.1 * s, 1.1 * s),
          100 * s * s, (1.0, 0.70, 0.40), lc)
    _area("REF_Fill", (hx - 1.2 * s, hy - 0.9 * s, hz + 0.05 * s), tgt, (1.2 * s, 1.2 * s),
          35 * s * s, (1.0, 0.62, 0.35), lc)
    _area("REF_RimBlue", (hx - 0.9 * s, hy + 0.9 * s, hz + 0.3 * s), tgt, (0.6 * s, 1.2 * s),
          130 * s * s, (0.35, 0.40, 1.0), lc)
    _area("REF_RimPink", (hx + 0.9 * s, hy + 0.9 * s, hz + 0.25 * s), tgt, (0.6 * s, 1.2 * s),
          130 * s * s, (1.0, 0.30, 0.60), lc)

    # arka plan: karakterin ~3.5 m arkasinda dikey duzlem
    bc = _collection("REF_BG")
    bg_dist = dist + 3.5
    visible_h = 2 * bg_dist * math.tan(vfov / 2)
    size = visible_h * 2.2
    me = bpy.data.meshes.new("REF_BG_MESH")
    h = size / 2
    me.from_pydata([(-h, 0, -h), (h, 0, -h), (h, 0, h), (-h, 0, h)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name="UVMap")
    for i, c in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]):
        uv.data[i].uv = c
    plane = bpy.data.objects.new("REF_BG_PLANE", me)
    bc.objects.link(plane)
    # +Z normalli duzlemi -Y'ye (kameraya) dondur: X ekseninde 90 derece
    plane.rotation_euler = (0, 0, 0)  # vertices already in XZ plane
    plane.location = (hx, hy + 3.5, cz)
    mat = _bg_material()
    # voronoi olcegini hucre ~ gorunur yuksekligin 1/7'si olacak sekilde ayarla
    scale = 7.0 * size / visible_h
    for n in mat.node_tree.nodes:
        if n.type == "MAPPING":
            n.inputs["Scale"].default_value = (scale, scale, scale)
    plane.data.materials.append(mat)
    plane.visible_shadow = False

    # world
    w = bpy.data.worlds.get("REF_WORLD") or bpy.data.worlds.new("REF_WORLD")
    w.use_nodes = True
    bgn = w.node_tree.nodes.get("Background")
    bgn.inputs["Color"].default_value = (0.01, 0.02, 0.07, 1)
    bgn.inputs["Strength"].default_value = 0.15
    sc.world = w
    return dev, cam, dist


def render(path):
    sc = bpy.context.scene
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    sc.render.filepath = path
    sc.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)
    return path


def _load_np(path):
    import numpy as np
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    a = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    bpy.data.images.remove(img)
    return a


def compare(render_path, ref_path, out_path):
    """Iki goruntuyu ayni yukseklige getirip yan yana PNG yazar (sol: render, sag: referans)."""
    import numpy as np
    a, b = _load_np(render_path), _load_np(ref_path)
    h = max(a.shape[0], b.shape[0])

    def fit(x):
        hh, ww = x.shape[:2]
        nw = max(1, round(ww * h / hh))
        yi = np.minimum((np.arange(h) * hh / h).astype(int), hh - 1)
        xi = np.minimum((np.arange(nw) * ww / nw).astype(int), ww - 1)
        return x[yi][:, xi]

    a, b = fit(a), fit(b)
    out = np.concatenate([a, b], axis=1)
    out[..., 3] = 1.0
    img = bpy.data.images.new("REF_COMPARE", out.shape[1], out.shape[0], alpha=False)
    img.colorspace_settings.name = "sRGB"
    img.pixels.foreach_set(out.ravel())
    img.filepath_raw = out_path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    return out_path


def _test():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    skin = bpy.data.materials.new("skin")
    skin.use_nodes = True
    skin.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.8, 0.5, 0.38, 1)
    hair = bpy.data.materials.new("hair")
    hair.use_nodes = True
    hair.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.05, 0.025, 0.012, 1)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.11, location=(0, 0, 1.6), segments=64, ring_count=32)
    head = bpy.context.object
    head.name = "TestHead"
    bpy.ops.object.shade_smooth()
    head.data.materials.append(skin)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.19, depth=0.9, location=(0, 0, 1.02), vertices=48)
    body = bpy.context.object
    body.name = "TestBody"
    bpy.ops.object.shade_smooth()
    body.data.materials.append(hair)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.045, depth=0.16, location=(0, 0, 1.45), vertices=32)
    neck = bpy.context.object
    neck.name = "TestNeck"
    neck.data.materials.append(skin)
    t0 = time.time()
    dev, cam, dist = setup(["TestHead", "TestBody", "TestNeck"], (0, 0, 1.6), 0.24)
    out = os.path.join(OUT_DIR, "scene_test.png")
    render(out)
    dt = time.time() - t0
    compare(out, REF_PATH, os.path.join(OUT_DIR, "scene_test_compare.png"))
    return "cihaz=%s mesafe=%.2f sure=%.1fs" % (dev, dist, dt)


if __name__ == "__main__":
    os.makedirs(OUT_DIR, exist_ok=True)
    log = os.path.join(OUT_DIR, "scene_ref.log")
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not args:
        try:
            msg = _test()
            with open(log, "w", encoding="utf-8") as f:
                f.write("OK " + msg + "\n")
        except Exception:
            with open(log, "w", encoding="utf-8") as f:
                f.write(traceback.format_exc())
