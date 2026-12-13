"""hy3_prep.blend -> hy3_stylized.blend: Pixar referansına yaklaştıran düzeltmeler.

1. Baş/saç bölgesini yatayda daraltır (referansta yüz daha dar).
2. Dokudan iris noktalarını otomatik bulur (göz yakınında doygun turuncu/kahve) ve
   köşe başına maskeler üretir -> renk özniteliği "fx": R=göz açıklığı, G=iris, B=allık.
3. Malzeme: iris rengini koyu kahveye çeker, göz bölgesine parlak kaplama (catchlight),
   yanaklara pembe allık ekler.

Çalıştırma: blender -b -P tools/avatar/v2/stylize.py
Log: tools/avatar/out/stylize.log
"""
import bpy, colorsys, json, os, sys, traceback
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(ROOT, "tools", "avatar", "out")
SRC = os.path.join(OUT, "hy3_prep.blend")
DST = os.path.join(OUT, "hy3_stylized.blend")
LOG = os.path.join(OUT, "stylize.log")

# ortho_front (1024 px, ölçek 0.651 m, merkez x=0 z=0.31) üzerinde elle okunan yaklaşık göz merkezleri
PX = 0.651 / 1024
EYE_PX = [(397, 338), (543, 300)]
IRIS_R = 0.0195
# daraltma
X_SCALE = 0.90
X0 = -0.014
Z_FULL, Z_NONE = 0.30, 0.18   # z>Z_FULL tam daralt, z<Z_NONE dokunma
# göz / allık maskeleri (iris yarıçapı r cinsinden)
EYE_A, EYE_B = 1.75, 1.2      # göz açıklığı elipsi (yatay, dikey)
BLUSH_OFF = (0.35, -1.9)      # (dışa, aşağı)
BLUSH_A, BLUSH_B = 1.7, 1.15
BLUSH_AMT = 0.45
BLUSH_COL = (0.93, 0.36, 0.40)
IRIS_HUE_SHIFT = -0.025       # turuncudan kırmızı-kahveye
IRIS_SAT = 0.8
IRIS_VAL = 0.5
# göz parlamaları: ((dx, dz) iris merkezinden r cinsinden, yarıçap r cinsinden); +x görüntüde sağ, +z yukarı
CATCH = [((0.28, 0.30), 0.30), ((-0.38, -0.38), 0.12)]
CATCH_HDR = 3.0
# dudak (ortho'da ağız ~ (490, 440) px) ve saçtaki mor yansıma
LIP_C = (-0.014, 0.356)
LIP_AB = (0.05, 0.025)
LIP_HUE, LIP_SAT, LIP_VAL = -0.012, 0.88, 1.0
PURPLE_SAT = 0.25
COAT = 0.35


def log(*a):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(" ".join(str(x) for x in a) + "\n")


def px2w(p):
    return np.array([(p[0] - 512) * PX, 0.31 + (512 - p[1]) * PX])


def sstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def main():
    open(LOG, "w").close()
    bpy.ops.wm.open_mainfile(filepath=SRC)
    ob = bpy.data.objects["HY3"]
    me = ob.data
    n = len(me.vertices)
    co = np.empty(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    nr = np.empty(n * 3); me.vertices.foreach_get("normal", nr); nr = nr.reshape(-1, 3)

    # köşe başına UV (ilk loop)
    nl = len(me.loops)
    lv = np.empty(nl, np.int64); me.loops.foreach_get("vertex_index", lv)
    uvl = np.empty(nl * 2); me.uv_layers.active.data.foreach_get("uv", uvl); uvl = uvl.reshape(-1, 2)
    vuv = np.zeros((n, 2)); vuv[lv] = uvl

    # doku örnekleme
    mat = me.materials[0]
    bsdf = next(nd for nd in mat.node_tree.nodes if nd.type == "BSDF_PRINCIPLED")
    img = bsdf.inputs["Base Color"].links[0].from_node.image
    w, h = img.size
    pix = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(pix); pix = pix.reshape(h, w, 4)
    xi = np.clip((vuv[:, 0] % 1) * w, 0, w - 1).astype(int)
    yi = np.clip((vuv[:, 1] % 1) * h, 0, h - 1).astype(int)
    rgb = pix[yi, xi, :3]
    mx_, mn_ = rgb.max(1), rgb.min(1)
    sat = np.where(mx_ > 1e-4, (mx_ - mn_) / np.maximum(mx_, 1e-4), 0)
    val = mx_
    # ton (0..1)
    r, g, b = rgb[:, 0], rgb[:, 1], rgb[:, 2]
    d = np.maximum(mx_ - mn_, 1e-6)
    hue = np.where(mx_ == r, ((g - b) / d) % 6, np.where(mx_ == g, (b - r) / d + 2, (r - g) / d + 4)) / 6

    front = nr[:, 1] < -0.25
    xz = co[:, [0, 2]]
    eyes = []
    # Not: renkten otomatik iris tespiti göz farına/kaşa kayıyordu; merkezler ortho'dan
    # elle okundu ve r6 render'ında doğrulandı. Yarıçap da render'dan ölçüldü.
    for p in EYE_PX:
        c = px2w(p)
        near_c = front & (np.linalg.norm(xz - c, axis=1) < 0.5 * IRIS_R)
        yf = float(np.percentile(co[near_c, 1], 50))
        eyes.append({"c": c.tolist(), "r": IRIS_R, "y": yf, "n": int(near_c.sum())})
    log("EYES", json.dumps(eyes))

    eye_m = np.zeros(n); iris_m = np.zeros(n); blush_m = np.zeros(n)
    xmid = (eyes[0]["c"][0] + eyes[1]["c"][0]) / 2
    for e in eyes:
        c = np.array(e["c"]); r = e["r"]
        near = front & (np.abs(co[:, 1] - e["y"]) < 0.03)
        dx, dz = (xz[:, 0] - c[0]) / (EYE_A * r), (xz[:, 1] - c[1]) / (EYE_B * r)
        q = np.sqrt(dx * dx + dz * dz)
        eye_m = np.maximum(eye_m, near * (1 - sstep(0.85, 1.0, q)))
        qi = np.linalg.norm(xz - c, axis=1) / r
        iris_m = np.maximum(iris_m, near * (1 - sstep(0.95, 1.12, qi)))
        out_dir = np.sign(c[0] - xmid)
        bc = c + np.array([out_dir * BLUSH_OFF[0] * r, BLUSH_OFF[1] * r])
        bx, bz = (xz[:, 0] - bc[0]) / (BLUSH_A * r), (xz[:, 1] - bc[1]) / (BLUSH_B * r)
        qb = bx * bx + bz * bz
        blush_m = np.maximum(blush_m, (nr[:, 1] < -0.1) * np.exp(-2.2 * qb))
    # allık saçın üstüne binmesin: yalnız ten tonlu köşeler (açık, az koyu)
    skinish = (val > 0.45) & (sat < 0.55)
    blush_m *= skinish
    # yapay göz parlamaları (Pixar: net yuvarlak beyaz noktalar)
    catch_m = np.zeros(n)
    for e in eyes:
        c = np.array(e["c"]); r = e["r"]
        near = front & (np.abs(co[:, 1] - e["y"]) < 0.03)
        for (ox, oz), rad in CATCH:
            cc = c + np.array([ox * r, oz * r])
            q = np.linalg.norm(xz - cc, axis=1) / (rad * r)
            catch_m = np.maximum(catch_m, near * (1 - sstep(0.75, 1.0, q)))
    # dudak: ağız elipsi içinde kırmızı tonlu köşeler -> pembeye
    lx, lz = (xz[:, 0] - LIP_C[0]) / LIP_AB[0], (xz[:, 1] - LIP_C[1]) / LIP_AB[1]
    redish = ((hue < 0.035) | (hue > 0.95)) & (sat > 0.5)
    lip_m = front * redish * (1 - sstep(0.8, 1.0, np.sqrt(lx * lx + lz * lz)))
    # saçtaki gömülü mor/mavi yansıma: ten olmayan, koyu, mor-mavi tonlu köşeler
    purple_m = ((hue > 0.6) & (hue < 0.97) & (sat > 0.12) & (val < 0.65)).astype(float)
    log("MASKS eye %d iris %d blush %d lip %d purple %d" % ((eye_m > 0.5).sum(), (iris_m > 0.5).sum(),
        (blush_m > 0.3).sum(), (lip_m > 0.5).sum(), (purple_m > 0.5).sum()))

    # daraltma
    z = co[:, 2]
    k = sstep(Z_NONE, Z_FULL, z)
    sx = 1 + (X_SCALE - 1) * k
    co[:, 0] = X0 + (co[:, 0] - X0) * sx
    me.vertices.foreach_set("co", co.ravel()); me.update()

    # renk özniteliği
    attr = me.color_attributes.get("fx") or me.color_attributes.new("fx", "FLOAT_COLOR", "POINT")
    cols = np.stack([eye_m, iris_m, blush_m, catch_m], 1).astype(np.float32)
    attr.data.foreach_set("color", cols.ravel())
    attr2 = me.color_attributes.get("fx2") or me.color_attributes.new("fx2", "FLOAT_COLOR", "POINT")
    cols2 = np.stack([lip_m, purple_m, np.zeros(n), np.ones(n)], 1).astype(np.float32)
    attr2.data.foreach_set("color", cols2.ravel())

    # malzeme
    nt = mat.node_tree
    N = nt.nodes.new; L = nt.links.new
    tex_sock = bsdf.inputs["Base Color"].links[0].from_socket
    at = N("ShaderNodeAttribute"); at.attribute_name = "fx"; at.attribute_type = "GEOMETRY"
    sep = N("ShaderNodeSeparateColor"); L(at.outputs["Color"], sep.inputs["Color"])
    hsv = N("ShaderNodeHueSaturation")
    hsv.inputs["Hue"].default_value = 0.5 + IRIS_HUE_SHIFT
    hsv.inputs["Saturation"].default_value = IRIS_SAT
    hsv.inputs["Value"].default_value = IRIS_VAL
    L(tex_sock, hsv.inputs["Color"]); L(sep.outputs["Green"], hsv.inputs["Fac"])
    mixb = N("ShaderNodeMix"); mixb.data_type = "RGBA"; mixb.blend_type = "MULTIPLY"
    mul = N("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = BLUSH_AMT
    L(sep.outputs["Blue"], mul.inputs[0]); L(mul.outputs[0], mixb.inputs["Factor"])
    L(hsv.outputs["Color"], mixb.inputs["A"])
    mixb.inputs["B"].default_value = (*BLUSH_COL, 1)
    at2 = N("ShaderNodeAttribute"); at2.attribute_name = "fx2"; at2.attribute_type = "GEOMETRY"
    sep2 = N("ShaderNodeSeparateColor"); L(at2.outputs["Color"], sep2.inputs["Color"])
    lip = N("ShaderNodeHueSaturation")
    lip.inputs["Hue"].default_value = 0.5 + LIP_HUE
    lip.inputs["Saturation"].default_value = LIP_SAT
    lip.inputs["Value"].default_value = LIP_VAL
    L(mixb.outputs["Result"], lip.inputs["Color"]); L(sep2.outputs["Red"], lip.inputs["Fac"])
    pur = N("ShaderNodeHueSaturation")
    pur.inputs["Hue"].default_value = 0.5
    pur.inputs["Saturation"].default_value = PURPLE_SAT
    pur.inputs["Value"].default_value = 1.0
    L(lip.outputs["Color"], pur.inputs["Color"]); L(sep2.outputs["Green"], pur.inputs["Fac"])
    mixc = N("ShaderNodeMix"); mixc.data_type = "RGBA"; mixc.blend_type = "MIX"
    L(at.outputs["Alpha"], mixc.inputs["Factor"])
    L(pur.outputs["Color"], mixc.inputs["A"])
    mixc.inputs["B"].default_value = (CATCH_HDR, CATCH_HDR, CATCH_HDR, 1)
    L(mixc.outputs["Result"], bsdf.inputs["Base Color"])
    # göz kaplaması (yansımalar hafif; asıl parlama yukarıdaki noktalar)
    cw = N("ShaderNodeMath"); cw.operation = "MULTIPLY"; cw.inputs[1].default_value = COAT
    L(sep.outputs["Red"], cw.inputs[0])
    L(cw.outputs[0], bsdf.inputs["Coat Weight"])
    bsdf.inputs["Coat Roughness"].default_value = 0.02
    bsdf.inputs["Coat IOR"].default_value = 1.45
    for o in list(bpy.data.objects):
        if o.name.startswith("REF_") or o.type == "CAMERA":
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.ops.wm.save_as_mainfile(filepath=DST)
    json.dump({"eyes": eyes, "x_scale": X_SCALE}, open(os.path.join(OUT, "stylize.json"), "w"), indent=1)
    log("OK", DST)


try:
    main()
except Exception:
    log(traceback.format_exc())
