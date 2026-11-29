"""Çiğdem avatarını MPFB2 (MakeHuman, CC0) ile sıfırdan üretir.

Kullanım (proje kökünden):
  blender -b -P tools/avatar/build_avatar.py -- --config tools/avatar/cigdem.json --preview out_dir
  blender -b -P tools/avatar/build_avatar.py -- --config tools/avatar/cigdem.json --export out.glb [--blend out.blend]

Gereken: Blender 5.x + MPFB eklentisi + MakeHuman varlık paketleri (makehuman_system_assets, faceunits01,
visemes02, eyebrows01, eyelashes01, skins01, hair03). Ayrıntı: tools/avatar/README.md
"""
import argparse
import glob
import json
import math
import os
import sys

import bpy
from mathutils import Vector

from bl_ext.blender_org.mpfb.services import (  # noqa: E402
    HumanService, FaceService, TargetService, ObjectService, ExportService, LocationService,
)

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--config', required=True)
ap.add_argument('--preview')
ap.add_argument('--export')
ap.add_argument('--blend')
ap.add_argument('--set', action='append', default=[], help='anahtar=json (yapılandırmayı geçersiz kılar)')
ap.add_argument('--pose', action='store_true', help='önizlemede Spine2 20 derece döndür + nefes ölçeği (ten sızması testi)')
ap.add_argument('--views', default='yuz,yuz34,bust,profil')
args = ap.parse_args(argv)
cfg = json.load(open(args.config))
for kv in args.set:
    k, v = kv.split('=', 1)
    cfg[k] = json.loads(v)
DATA = LocationService.get_user_data()


def find(subdir, name, ext):
    hits = glob.glob(os.path.join(DATA, subdir, name, '*' + ext)) or glob.glob(os.path.join(DATA, subdir, '**', name + ext), recursive=True)
    if not hits:
        raise FileNotFoundError(f'{subdir}/{name}/*{ext}')
    return hits[0]


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def build():
    clear_scene()
    info = HumanService._create_default_human_info_dict()
    info['name'] = cfg['name']
    info['phenotype'] = cfg['phenotype']
    info['targets'] = [{'target': k, 'value': v} for k, v in cfg['targets'].items()]
    info['rig'] = cfg['rig']
    for part in ['eyes', 'eyebrows', 'eyelashes', 'teeth', 'tongue', 'hair']:
        if cfg.get(part) and not (part == 'hair' and cfg[part] == 'procedural'):
            info[part] = os.path.basename(find(part, cfg[part], '.mhclo'))
    info['clothes'] = [os.path.basename(find('clothes', c, '.mhclo')) for c in cfg.get('clothes', [])]
    info['skin_mhmat'] = os.path.basename(find('skins', cfg['skin'], '.mhmat'))
    info['skin_material_type'] = 'MAKESKIN'
    info['eyes_material_type'] = 'MAKESKIN'
    settings = HumanService.get_default_deserialization_settings()
    settings['subdiv_levels'] = 0
    settings['material_instances'] = 'NEVER'
    basemesh = HumanService.deserialize_from_dict(info, settings)
    return basemesh


def relatives(basemesh):
    rig = basemesh.parent if basemesh.parent and basemesh.parent.type == 'ARMATURE' else None
    kids = [o for o in bpy.data.objects if o.type == 'MESH' and o is not basemesh]
    return rig, kids


def image_nodes(obj):
    for slot in obj.material_slots:
        if slot.material and slot.material.use_nodes:
            for n in slot.material.node_tree.nodes:
                if n.type == 'TEX_IMAGE' and n.image:
                    yield slot.material, n


def principled(mat):
    return next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)


ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def recolor_image(img, col, gain, thick=0):
    """Dokuyu gri tona çevirip col ile çarpar (piksel uzayında; glTF'e düz doku olarak çıkar). Alfa korunur."""
    import numpy as np
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    lum = px[:, 0] * 0.2126 + px[:, 1] * 0.7152 + px[:, 2] * 0.0722
    lum = lum / max(1e-4, float(np.percentile(lum[px[:, 3] > 0.5] if (px[:, 3] > 0.5).any() else lum, 70)))
    for c in range(3):
        px[:, c] = np.clip(lum * col[c] * gain, 0, 1)
    if thick:   # ince tüyleri kalın, dolgun çizgiye çevir: alfayı bulanıklaştırıp güçlendir
        a = px[:, 3].reshape(h, w)
        for _ in range(thick):
            k = np.pad(a, 1, mode='edge')
            a = sum(k[dy:dy + h, dx:dx + w] for dy in range(3) for dx in range(3)) / 9.0
        px[:, 3] = np.clip(a.reshape(-1) * 2.6, 0, 1)
    new = bpy.data.images.new(img.name + '_renk', w, h, alpha=True)
    new.pixels.foreach_set(px.ravel())
    new.pack()
    return new


def tint_lips(img, col):
    import numpy as np
    import colorsys
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    r, g, b = px[:, 0], px[:, 1], px[:, 2]
    mx = np.maximum(np.maximum(r, g), b); mn = np.minimum(np.minimum(r, g), b)
    sat = (mx - mn) / np.maximum(mx, 1e-4)
    # dudak: ten ortalamasından belirgin daha kırmızı ve doygun
    redness = r - (g + b) / 2
    base_red = np.percentile(redness, 60); base_sat = np.percentile(sat, 60)
    m = np.clip((redness - base_red - 0.06) / 0.08, 0, 1) * np.clip((sat - base_sat - 0.05) / 0.08, 0, 1)
    lum = (0.2126 * r + 0.7152 * g + 0.0722 * b)
    ref = np.median(lum[m > 0.5]) if (m > 0.5).any() else 0.4
    for c in range(3):
        target = np.clip(col[c] * lum / max(ref, 1e-3), 0, 1)
        px[:, c] = px[:, c] * (1 - m * 0.85) + target * m * 0.85
    tint = cfg.get('skin_tint')
    if tint:   # tenin geri kalanını sıcak tona çek (dudak hariç)
        for c in range(3):
            px[:, c] = np.clip(px[:, c] * ((1 - m) * tint[c] + m), 0, 1)
    print('LIPS', int((m > 0.5).sum()), 'piksel')
    new = bpy.data.images.new(img.name + '_dudak', w, h, alpha=True)
    new.pixels.foreach_set(px.ravel())
    new.pack()
    return new


def srgb2lin(c):
    c = [float(x) for x in c]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]


def hex2srgb(h):
    h = h.lstrip('#')
    return [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]


def hex2lin(h):
    h = h.lstrip('#')
    return srgb2lin([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])


def cartoon_skin_image(img, sk):
    """Gerçekçi ten dokusunu düz şeftali tabana çevirir (gözenek/leke yok). Dudak pikselleri (kaynak dokudaki doygun
    kırmızı bölge) gül rengine boyanır; kaynağın parlaklığı dudak çizgisi/ışık için hafifçe korunur."""
    import numpy as np
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    r, g, b = px[:, 0], px[:, 1], px[:, 2]
    mx = np.maximum(np.maximum(r, g), b); mn = np.minimum(np.minimum(r, g), b)
    sat = (mx - mn) / np.maximum(mx, 1e-4)
    redness = r - (g + b) / 2
    base_red = np.percentile(redness, 60); base_sat = np.percentile(sat, 60)
    m = np.clip((redness - base_red - 0.05) / 0.07, 0, 1) * np.clip((sat - base_sat - 0.04) / 0.07, 0, 1)
    # küçük gürültüyü at: maskeyi hafifçe bulanıklaştır
    m2 = m.reshape(h, w)
    for _ in range(2):   # ucuz bulanıklaştırma: 3x3 kutu x2
        k = np.pad(m2, 1, mode='edge')
        m2 = sum(k[dy:dy + h, dx:dx + w] for dy in range(3) for dx in range(3)) / 9.0
    m2 = m2.reshape(-1)
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    ref = np.median(lum[m > 0.5]) if (m > 0.5).any() else 0.4
    shade = np.clip(lum / max(ref, 1e-3), 0.6, 1.25)
    base = np.array(hex2srgb(sk['base']), np.float32)   # byte görüntü: pikseller zaten sRGB kodlu
    lip = np.array(hex2srgb(sk['lip']), np.float32)
    for c in range(3):
        px[:, c] = np.clip(base[c] * (1 - m2) + lip[c] * np.power(shade, 1.4) * m2, 0, 1)
    px[:, 3] = 1.0
    print('LIPS', int((m > 0.5).sum()), 'piksel')
    new = bpy.data.images.new(img.name + '_cizgi', w, h, alpha=True)
    new.colorspace_settings.name = 'sRGB'
    new.pixels.foreach_set(px.ravel())
    new.pack()
    return new


def tune_materials(basemesh):
    _, kids = relatives(basemesh)
    for o in [basemesh] + kids:
        nm = o.name.lower()
        # Göz: kendi ürettiğimiz koyu kahve, büyük irisli doku (make_eye_texture.py)
        if cfg.get('eyes') and o.name.endswith(cfg['eyes']) and cfg.get('eye_texture'):
            png = os.path.join(ROOT, cfg['eye_texture'])
            for mat, n in image_nodes(o):
                if 'eye' in os.path.basename(n.image.filepath).lower() and 'normal' not in n.image.name.lower():
                    n.image = bpy.data.images.load(png, check_existing=True)
        # Saç: gri ton x koyu kahve
        if cfg.get('hair') and o.name.endswith(cfg['hair']) and cfg.get('hair_color'):
            for mat, n in image_nodes(o):
                if n.name == 'diffuseTexture':
                    n.image = recolor_image(n.image, cfg['hair_color'], cfg.get('hair_gain', 1.0))
        # Kaş: koyu kahve
        if cfg.get('eyebrows') and o.name.endswith(cfg['eyebrows']) and cfg.get('brow_color'):
            for mat, n in image_nodes(o):
                if n.name == 'diffuseTexture':
                    n.image = recolor_image(n.image, cfg['brow_color'], 1.0, cfg.get('brow_thick', 0))
        # Kirpik: koyu, kalın üst çizgi için neredeyse siyah
        if cfg.get('eyelashes') and o.name.endswith(cfg['eyelashes']) and cfg.get('lash_color'):
            for mat, n in image_nodes(o):
                if n.name == 'diffuseTexture':
                    n.image = recolor_image(n.image, cfg['lash_color'], 1.0, cfg.get('lash_thick', 0))
        # Ten: dudak bölgesini (doygun kırmızı-turuncu pikseller) gül rengine çek
        if o is basemesh and cfg.get('cartoon_skin'):
            for mat, n in image_nodes(o):
                if n.name == 'diffuseTexture':
                    n.image = cartoon_skin_image(n.image, cfg['cartoon_skin'])
        elif o is basemesh and cfg.get('lip_color'):
            for mat, n in image_nodes(o):
                if n.name == 'diffuseTexture':
                    n.image = tint_lips(n.image, cfg['lip_color'])
        # Kıyafet: desen/logo yerine düz renk (normal haritası kalır)
        for c in cfg.get('clothes', []):
            if o.name.endswith(c) and cfg.get('clothes_color'):
                for slot in o.material_slots:
                    m = slot.material
                    p = principled(m) if m and m.use_nodes else None
                    if not p:
                        continue
                    for l in list(p.inputs['Base Color'].links):
                        m.node_tree.links.remove(l)
                    p.inputs['Base Color'].default_value = (*cfg['clothes_color'], 1.0)
                    p.inputs['Roughness'].default_value = 0.85


def procedural_hair(basemesh):
    """cfg 'hair': 'procedural' -> tools/avatar/cartoon_hair.py (başka dosya) 'Hair' nesnesi üretir (iskelete bağlı, 'Col' köşe rengi)."""
    if cfg.get('hair') != 'procedural':
        return None
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from cartoon_hair import build_cartoon_hair
    except Exception as e:   # dosya henüz yoksa yapı yine çalışsın
        print('PROCHAIR yok:', e)
        return None
    rig, _ = relatives(basemesh)
    hair = build_cartoon_hair(basemesh, rig, cfg)
    print('PROCHAIR', hair.name if hair else None)
    return hair


def paint_scalp(basemesh):
    """Saç meshinin altında görünebilecek kafa derisini saç rengine boyar (COLOR_0; dokuyla çarpılır)."""
    sc = cfg.get('scalp')
    if not sc:
        return
    eyes = next(o for o in bpy.data.objects if o.type == 'MESH' and (o.name == 'Eyes' or cfg['eyes'] in o.name))
    ec = sum((eyes.matrix_world @ v.co for v in eyes.data.vertices), Vector()) / len(eyes.data.vertices)
    me = basemesh.data
    # Gerçek konum: şekil anahtarlarının karışımı (referans + Σ değer·fark)
    import numpy as np
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    if me.shape_keys:
        kbs = me.shape_keys.key_blocks
        ref = np.empty(n * 3, np.float32); me.shape_keys.reference_key.data.foreach_get('co', ref)
        co = ref.reshape(-1, 3).copy()
        for kb in kbs:
            if kb == me.shape_keys.reference_key or kb.value == 0 or kb.mute:
                continue
            a = np.empty(n * 3, np.float32); kb.data.foreach_get('co', a)
            r = np.empty(n * 3, np.float32); kb.relative_key.data.foreach_get('co', r)
            co += kb.value * (a - r).reshape(-1, 3)
    hc = [c * 1.0 for c in cfg['hair_color']]
    attr = me.color_attributes.get('Col') or me.color_attributes.new('Col', 'BYTE_COLOR', 'POINT')
    mw = basemesh.matrix_world
    for i, v in enumerate(me.vertices):
        p = mw @ Vector(co[i].tolist())
        dz = p.z - ec.z
        back = min(1.0, max(0.0, (p.y - ec.y - 0.02) / 0.07))   # MPFB'de karakter -Y'ye bakar; +Y arka
        thr = sc['front'] * (1 - back) + sc['back'] * back
        w = min(1.0, max(0.0, (dz - thr) / sc['feather']))
        if p.z < ec.z - 0.02 or abs(p.x - ec.x) > 0.11:
            w = 0.0
        attr.data[i].color = (1 - w + w * hc[0], 1 - w + w * hc[1], 1 - w + w * hc[2], 1.0)
    me.color_attributes.active_color = attr
    # Malzemede köşe rengini dokuyla çarp (glTF: COLOR_0 x baseColor)
    m = basemesh.active_material
    nt = m.node_tree
    p = principled(m)
    tex = nt.nodes.get('diffuseTexture')
    vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Col'
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'; mix.inputs['Factor'].default_value = 1.0
    nt.links.new(tex.outputs['Color'], mix.inputs['A'])
    nt.links.new(vc.outputs['Color'], mix.inputs['B'])
    nt.links.new(mix.outputs['Result'], p.inputs['Base Color'])


def fade_hairline(basemesh):
    """Saç kepinin alındaki sert kenarını yumuşatır: alnın önündeki saç köşelerinin alfasını aşağı doğru sıfıra indirir
    (COLOR_0 alfa; glTF'de doku alfasıyla çarpılır). Yan tutamlara dokunmaz."""
    hf = cfg.get('hair_fade')
    hair = bpy.data.objects.get('Hair')
    if not hf or not hair or cfg.get('hair') == 'procedural':
        return
    eyes = bpy.data.objects.get('Eyes')
    ec = sum((eyes.matrix_world @ v.co for v in eyes.data.vertices), Vector()) / len(eyes.data.vertices)
    me = hair.data
    attr = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
    n = 0
    for i, v in enumerate(me.vertices):
        p = hair.matrix_world @ v.co - ec
        a = 1.0
        if p.y < hf['front_y'] and abs(p.x) < hf['half_w'] + hf['x_feather']:
            za = min(1.0, max(0.0, (p.z - hf['z0']) / hf['z_feather']))
            xa = min(1.0, max(0.0, (abs(p.x) - hf['half_w']) / hf['x_feather']))
            a = max(za, xa)
            n += a < 1
        attr.data[i].color = (1.0, 1.0, 1.0, a)
    me.color_attributes.active_color = attr
    print('HAIRFADE', n, 'köşe')


# ---------------- Çizgi film görünümü: boyama, üst, kolye, saç ----------------
def eval_mesh_co(obj):
    """Nesnenin (şekil anahtarı/modifier sonrası) gerçek köşe konumları, dünya uzayında (np dizisi, Nx3)."""
    import numpy as np
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    mw = np.array(obj.matrix_world)
    out = co @ mw[:3, :3].T + mw[:3, 3]
    ev.to_mesh_clear()
    return out


def group_class(name):
    """Köşe grubu adı -> 'alt' (gövde+bacak: üst/pantolon boyası) ya da 'ust' (boyun, baş, omuz, kol)."""
    n = name.split(':')[-1]
    n = n.replace('Left', '').replace('Right', '')
    if n in ('Hips', 'Spine', 'Spine1', 'Spine2', 'UpLeg', 'Leg', 'Foot', 'ToeBase'):
        return 'alt'
    return 'ust'


def lower_weight(body, n):
    """Her köşe için 'alt' sınıfı gruplarının toplam ağırlığı (0-1)."""
    import numpy as np
    low = np.zeros(n, np.float32)
    tot = np.zeros(n, np.float32)
    bones = {b.name for b in body.parent.data.bones}
    classes = {vg.index: group_class(vg.name) for vg in body.vertex_groups if vg.name in bones}
    for v in body.data.vertices:
        for g in v.groups:
            if g.group not in classes:
                continue
            tot[v.index] += g.weight
            if classes.get(g.group) == 'alt':
                low[v.index] += g.weight
    return low / np.maximum(tot, 1e-4)


def eye_centers():
    eyes = bpy.data.objects.get('Eyes') or next(o for o in bpy.data.objects if o.type == 'MESH' and cfg['eyes'] in o.name)
    cos = [eyes.matrix_world @ v.co for v in eyes.data.vertices]
    L = [c for c in cos if c.x > 0]; R = [c for c in cos if c.x <= 0]
    return sum(L, Vector()) / len(L), sum(R, Vector()) / len(R)


def smooth(x):
    import numpy as np
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def top_geometry(body):
    """Üst çizgisi: omuz/koltuk hizası. Z eşiği ve ağırlıklı maske (np) döndürür."""
    import numpy as np
    co = eval_mesh_co(body)
    n = len(co)
    low = lower_weight(body, n)
    tp = cfg['top']
    rig = body.parent
    neck = rig.pose.bones['mixamorig:Neck'] if 'mixamorig:Neck' in rig.pose.bones else rig.pose.bones['Neck']
    z_neck = (rig.matrix_world @ neck.head).z
    z_top = z_neck - tp['below_neck']
    f = smooth((z_top - co[:, 2]) / tp.get('feather', 0.012) + 0.5)
    blk = low * f
    return co, blk, z_top


def liner_weight(P, eL, eR):
    """Göz çizgisi ağırlığı (0-1), 3B konumlar için: üst kapak çizgisi + dış köşede yukarı kıvrık kanat. Göz merkezine göre
    yerel (u dışa, v yukarı; göz yarıçapı birimi) koordinatlarda analitik."""
    import numpy as np
    el = cfg['eyeliner']
    w = np.zeros(len(P), np.float32)
    for e, sx in ((eL, 1), (eR, -1)):
        r = el['eye_r']
        u = (P[:, 0] - e.x) * sx / r
        v = (P[:, 2] - e.z) / r
        front = ((P[:, 1] < e.y + 0.012) & (P[:, 1] > e.y - 0.06)).astype(np.float32)
        a = math.radians(el.get('wing_angle', 20))
        uu = u - el['wing_u']; vv = v - el['wing_v']
        ru = uu * math.cos(a) + vv * math.sin(a); rv = -uu * math.sin(a) + vv * math.cos(a)
        d = np.sqrt((ru / el['wing_len']) ** 2 + (rv / el['wing_w']) ** 2)
        wing = np.clip((1.0 - d) / 0.35, 0, 1)
        uc = np.clip(u, -0.98, 0.98)
        lid = el['lid_v'] * np.sqrt(1 - uc ** 2) + el.get('lid_off', 0.0) + el.get('lid_slope', 0.0) * u
        band = np.clip(1.0 - np.abs(v - lid) / el['lid_w'], 0, 1) * ((u > -1.1) & (u < 1.1))
        w = np.maximum(w, np.maximum(wing, band * el.get('lid_strength', 1.0)) * front)
    return w


def paint_liner_texture(body, eL, eR):
    """Göz çizgisini Body ten dokusuna UV rasterlayarak boyar (köşe rengi seyrek olduğu için bulanık çıkardı)."""
    import numpy as np
    el = cfg.get('eyeliner')
    if not el:
        return
    me = body.data
    nodes = [n for m, n in image_nodes(body) if n.name == 'diffuseTexture']
    if not nodes or not me.uv_layers:
        return
    img = nodes[0].image
    W, H = img.size
    px = np.empty(W * H * 4, np.float32); img.pixels.foreach_get(px); px = px.reshape(H, W, 4)
    uv = me.uv_layers.active.data
    co = eval_mesh_co(body)
    me.calc_loop_triangles()
    col = np.array(hex2srgb(el['color']), np.float32)
    near = np.zeros(len(co), bool)
    for e in (eL, eR):
        near |= (np.abs(co[:, 0] - e.x) < 0.045) & (np.abs(co[:, 2] - e.z) < 0.04) & (co[:, 1] < e.y + 0.02)
    cnt = 0
    for t in me.loop_triangles:
        vi = t.vertices
        if not near[list(vi)].all():
            continue
        uvs = np.array([[uv[l].uv[0] * W, uv[l].uv[1] * H] for l in t.loops], np.float32)
        x0, y0 = np.floor(uvs.min(0)).astype(int) - 1; x1, y1 = np.ceil(uvs.max(0)).astype(int) + 1
        x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, W - 1), min(y1, H - 1)
        if x1 <= x0 or y1 <= y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        d = (uvs[1][1] - uvs[2][1]) * (uvs[0][0] - uvs[2][0]) + (uvs[2][0] - uvs[1][0]) * (uvs[0][1] - uvs[2][1])
        if abs(d) < 1e-9:
            continue
        l0 = ((uvs[1][1] - uvs[2][1]) * (gx - uvs[2][0]) + (uvs[2][0] - uvs[1][0]) * (gy - uvs[2][1])) / d
        l1 = ((uvs[2][1] - uvs[0][1]) * (gx - uvs[2][0]) + (uvs[0][0] - uvs[2][0]) * (gy - uvs[2][1])) / d
        l2 = 1 - l0 - l1
        m = (l0 >= -0.02) & (l1 >= -0.02) & (l2 >= -0.02)
        if not m.any():
            continue
        P = (l0[m, None] * co[vi[0]] + l1[m, None] * co[vi[1]] + l2[m, None] * co[vi[2]])
        w = liner_weight(P, eL, eR) * el['strength']
        sel = w > 0
        if not sel.any():
            continue
        ys = (gy[m].astype(int) - 0)[sel] - 0; xs = gx[m].astype(int)[sel]
        ww = w[sel][:, None]
        px[ys, xs, :3] = px[ys, xs, :3] * (1 - ww) + col * ww
        cnt += int(sel.sum())
    new = bpy.data.images.new(img.name + '_goz', W, H, alpha=True)
    new.colorspace_settings.name = 'sRGB'
    new.pixels.foreach_set(px.ravel()); new.pack()
    nodes[0].image = new
    print('LINERTEX', cnt, 'piksel', W, H)


def paint_body(basemesh):
    """Body COLOR_0 (dokuyla çarpılır): yanak allığı + siyah üst/alt. Doku düz şeftali olduğundan renk buradan gelir."""
    import numpy as np
    body = basemesh
    me = body.data
    co, blk, z_top = top_geometry(body)
    n = len(co)
    eL, eR = eye_centers()
    bl = cfg['blush']
    blush = np.zeros(n, np.float32)
    for e, sx in ((eL, 1), (eR, -1)):
        cx = e.x * bl['x_scale']; cz = e.z - bl['down']
        d2 = ((co[:, 0] - cx) ** 2 + (co[:, 2] - cz) ** 2) / bl['radius'] ** 2
        front = smooth((e.y - 0.0 - co[:, 1]) / 0.03 + 0.5) if False else (co[:, 1] < e.y + 0.01).astype(np.float32)
        blush = np.maximum(blush, np.exp(-d2 * 1.6) * front * (np.abs(co[:, 0]) < 0.12))
    pink = np.array(hex2lin(bl['color']), np.float32)
    # burun ucu allığı: yüzün en önündeki (en küçük y) orta çizgi köşesi
    nt_cfg = cfg.get('nose_blush')
    if nt_cfg:
        ecm0 = (eL + eR) / 2
        sel = (np.abs(co[:, 0] - ecm0.x) < 0.02) & (co[:, 2] < ecm0.z - 0.01) & (co[:, 2] > ecm0.z - 0.12)
        idx = np.where(sel)[0]
        tip = co[idx[np.argmin(co[idx, 1])]]
        print('NOSETIP', [round(float(x), 3) for x in tip])
        d2 = ((co[:, 0] - tip[0]) ** 2 + (co[:, 2] - tip[2]) ** 2) / nt_cfg['radius'] ** 2
        nose_w = np.exp(-d2 * 1.6) * (co[:, 1] < tip[1] + 0.03) * nt_cfg['strength']
        blush = np.maximum(blush, nose_w / max(bl['strength'], 1e-3))
    # saç çizgisi üstü: saç rengine boyalı kafa derisi (saç altından görünürse)
    sc = cfg.get('scalp_paint')
    scalp = np.zeros(n, np.float32)
    if sc:
        ecm = (eL + eR) / 2
        hl = ecm.z + sc['hairline'] - sc.get('side_drop', 0.0) * (np.abs(co[:, 0] - ecm.x) / 0.1) ** 2
        scalp = smooth((co[:, 2] - hl) / sc['feather'] + 0.5) * (co[:, 2] > ecm.z - 0.02) * (np.abs(co[:, 0] - ecm.x) < 0.13)
    scalp_c = np.array(hex2lin(sc['color']), np.float32) if sc else None
    attr = me.color_attributes.get('Col') or me.color_attributes.new('Col', 'BYTE_COLOR', 'POINT')
    for i in range(n):
        w = blush[i] * bl['strength']
        c = (1 - w) * np.ones(3, np.float32) + w * pink
        if sc:
            c = c * (1 - scalp[i]) + scalp_c * scalp[i]
        c = c * (1 - blk[i]) + np.array(hex2lin(cfg['top']['color']), np.float32) * blk[i]
        attr.data[i].color = (float(c[0]), float(c[1]), float(c[2]), 1.0)
    me.color_attributes.active_color = attr
    m = body.active_material
    nt = m.node_tree
    p = principled(m)
    tex = nt.nodes.get('diffuseTexture')
    vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Col'
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'; mix.inputs['Factor'].default_value = 1.0
    nt.links.new(tex.outputs['Color'], mix.inputs['A'])
    nt.links.new(vc.outputs['Color'], mix.inputs['B'])
    nt.links.new(mix.outputs['Result'], p.inputs['Base Color'])
    paint_liner_texture(body, eL, eR)
    print('BLUSH', int((blush > 0.3).sum()), 'TOP z', round(float(z_top), 3))


def new_material(name, color, rough=0.8, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = principled(m)
    p.inputs['Base Color'].default_value = (*hex2lin(color), 1.0) if isinstance(color, str) else (*color, 1.0)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    return m


STATE = {}


def _adjacency(bm):
    """Köşe komşulukları (np indeks dizileri) ve sınır köşeleri."""
    import numpy as np
    nb = [[] for _ in bm.verts]
    bound = np.zeros(len(bm.verts), bool)
    for e in bm.edges:
        a, b = e.verts[0].index, e.verts[1].index
        nb[a].append(b); nb[b].append(a)
        if len(e.link_faces) < 2:
            bound[a] = bound[b] = True
    return [np.array(x, np.int64) for x in nb], bound


def make_top(basemesh):
    """Siyah straplez üst (+ pantolon/etek rengi): Body köşelerinin 'alt' ağırlığı yüksek yüzleri çoğaltılır.
    Anatomi (meme ucu vb.) görünmesin diye yüzey önce Laplace ile düzleştirilir, sonra gövdeden çıkıntı yapan kısımlar
    (dilate+yumuşat zarfı) kadar dışarı itilir, böylece ten dışarı çıkmaz. Üst çizgisi düz; belde ince dikiş (renk + hafif kabarıklık).
    Köşe grupları kopyalanır (iskelete bağlı)."""
    import bmesh
    import numpy as np
    body = basemesh
    tp = cfg['top']
    co, blk, z_top = top_geometry(body)
    STATE['blk'] = blk
    dg = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(dg)
    me_e = ev.to_mesh()
    bm = bmesh.new()
    bm.from_mesh(me_e)
    ev.to_mesh_clear()
    bm.verts.ensure_lookup_table()
    dead = [f for f in bm.faces if not all(blk[v.index] > 0.5 for v in f.verts)]
    bmesh.ops.delete(bm, geom=dead, context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    bm.normal_update()
    n = len(bm.verts)
    P0 = np.array([v.co[:] for v in bm.verts], np.float32)
    N0 = np.array([v.normal[:] for v in bm.verts], np.float32)
    # beldeki en dar yer: gövde (bacak hariç) yatay genişliği; üst çizgisinden aşağıda taranır
    ws = tp.get('waist_scan', (0.10, 0.34))
    zs = np.arange(z_top - ws[1], z_top - ws[0], 0.01)
    wid = []
    for z in zs:
        m = (np.abs(P0[:, 2] - z) < 0.006) & (np.abs(P0[:, 0]) < 0.25)
        wid.append(P0[m, 0].max() - P0[m, 0].min() if m.sum() > 3 else 9)
    z_waist = float(zs[int(np.argmin(wid))]) if 'waist_z' not in tp else float(tp['waist_z'])
    STATE['z_waist'] = z_waist
    print('WAIST z', round(z_waist, 3), 'genişlik', round(float(min(wid)), 3))
    nbr, bound = _adjacency(bm)
    # 1) Laplace düzleştirme (sınır köşeleri sabit)
    S = P0.copy()
    lam = tp.get('smooth_lambda', 0.6)
    for _ in range(tp.get('smooth_iter', 25)):
        T = np.array([S[i].mean(0) if len(i) else S[k] for k, i in enumerate(nbr)], np.float32)
        S = np.where(bound[:, None], S, S + lam * (T - S))
    # 2) gövdeden çıkıntı: orijinalin düzleşmişin dışında kalan kısmı (dilate + yumuşat)
    mtor = smooth((P0[:, 2] - z_waist + 0.03) / 0.12)[:, None]   # kalça/bacak düzleşmesin: yalnızca belden yukarısı (göğüs)
    S = P0 + (S - P0) * mtor
    D = np.maximum(0, ((P0 - S) * N0).sum(1))
    for _ in range(tp.get('dilate_iter', 4)):
        D = np.array([max(D[k], D[i].max()) if len(i) else D[k] for k, i in enumerate(nbr)], np.float32)
    D = D * mtor[:, 0]
    for _ in range(tp.get('env_smooth', 6)):
        D = np.array([(D[k] + D[i].sum()) / (1 + len(i)) for k, i in enumerate(nbr)], np.float32)
    for i, v in enumerate(bm.verts):
        v.co = S[i].tolist()
    bm.normal_update()
    Ns = np.array([v.normal[:] for v in bm.verts], np.float32)
    infl = tp.get('inflate', 0.003)
    seam = tp.get('seam', 0.0035)
    leg_extra = tp.get('legs_inflate', 0.004)
    for i, v in enumerate(bm.verts):
        z = P0[i, 2]
        k = D[i] * tp.get('bulge_gain', 1.15) + infl
        k += seam * float(smooth(1 - abs(z - z_waist) / 0.016))      # bel dikişi: ince kabarık bant
        k += leg_extra * float(smooth((z_waist - 0.03 - z) / 0.06))  # bel altı: pantolon biraz daha kalın
        v.co = (S[i] + Ns[i] * k).tolist()
    # düz üst çizgisi: sınırdaki üst köşeleri aynı z düzlemine al
    for i, v in enumerate(bm.verts):
        if bound[i] and abs(P0[i, 2] - z_top) < 0.03:
            v.co.z = z_top
    bm.normal_update()
    for f in bm.faces:
        f.smooth = True
        zc = sum(P0[v.index, 2] for v in f.verts) / len(f.verts)
        f.material_index = 0 if zc > z_waist else 1
    me = bpy.data.meshes.new('Top')
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new('Top', me)
    bpy.context.scene.collection.objects.link(obj)
    for vg in body.vertex_groups:
        obj.vertex_groups.new(name=vg.name)
    # köşe grupları: orijinal indeksler bm'de sırayla kaldı mı? Hayır; en yakın Body köşesinden kopyala
    from mathutils.kdtree import KDTree
    kd = KDTree(len(co)); [kd.insert(Vector(c.tolist()), i) for i, c in enumerate(co)]; kd.balance()
    # bm indeksleri silme sonrası yeniden numaralandı; konumdan eşle (P0 orijinal konum)
    for i in range(len(me.vertices)):
        _, j, _ = kd.find(Vector(P0[i].tolist()))
        for g in body.data.vertices[j].groups:
            obj.vertex_groups[g.group].add([i], g.weight, 'REPLACE')
    obj.parent = body.parent
    obj.matrix_parent_inverse = body.matrix_parent_inverse.copy()
    obj.matrix_basis = body.matrix_basis.copy()
    md = obj.modifiers.new('Armature', 'ARMATURE'); md.object = body.parent
    me.materials.append(new_material('TopMat', tp['color'], 0.85))
    me.materials.append(new_material('SkirtMat', tp.get('lower_color', tp['color']), 0.85))
    print('TOP', len(me.vertices), 'köşe')
    return obj


def check_cover(body, top, label):
    """Gövde köşeleri (üstün kapsadığı bölgede) üst meshin dışında kalıyor mu? (ten dışarı çıkması)"""
    import numpy as np
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    et = top.evaluated_get(dg); mt = et.to_mesh()
    tm = np.array(top.matrix_world)
    tree = BVHTree.FromPolygons([Vector(v.co) for v in mt.vertices], [tuple(p.vertices) for p in mt.polygons])
    et.to_mesh_clear()
    co = eval_mesh_co(body)
    blk = STATE['blk']
    bad = 0; worst = 0.0
    zw = STATE.get('z_waist', 0.0)
    for i in np.where((blk > 0.95) & (co[:, 2] > zw - 0.05) & (np.abs(co[:, 0]) < 0.17))[0]:
        loc, nrm, idx, dist = tree.find_nearest(Vector(co[i].tolist()))
        if loc is None:
            continue
        if (Vector(co[i].tolist()) - loc).dot(nrm) > 0.0005:
            bad += 1; worst = max(worst, dist)
    print('COVER', label, 'dışarı çıkan köşe:', bad, 'en kötü', round(worst, 4))
    return bad


def mask_body(body):
    """Üstün tamamen kapattığı gövde yüzlerini siler (nefes/dönüşte ten sızmasın, dosya küçülsün). Şekil anahtarları korunur."""
    import bmesh
    blk = STATE.get('blk')
    if blk is None or not cfg.get('top', {}).get('mask_body', True):
        return
    bm = bmesh.new(); bm.from_mesh(body.data)
    bm.verts.ensure_lookup_table()
    dead = [f for f in bm.faces if all(blk[v.index] > 0.5 for v in f.verts)]
    bmesh.ops.delete(bm, geom=dead, context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(body.data); bm.free()
    body.data.update()
    print('MASK Body', len(dead), 'yüz silindi,', len(body.data.vertices), 'köşe kaldı')


def make_necklace(basemesh):
    """İnce altın zincir (boyun tabanında V) + 5 köşeli yıldız kolye ucu. Zincir gövde yüzeyine ışın atılarak oturtulur."""
    import bmesh
    import numpy as np
    from mathutils.bvhtree import BVHTree
    nk = cfg['necklace']
    body = basemesh
    dg = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(dg)
    me_e = ev.to_mesh()
    bm0 = bmesh.new(); bm0.from_mesh(me_e); ev.to_mesh_clear()
    bm0.transform(body.matrix_world)
    tree = BVHTree.FromBMesh(bm0)
    rig = body.parent
    nb = rig.pose.bones['mixamorig:Neck']
    z0 = (rig.matrix_world @ nb.head).z - nk['z_below_neck']
    verts_xy = np.array([[v.co.x, v.co.y, v.co.z] for v in bm0.verts])
    pts = []
    N = 96
    drop = nk['drop']
    for i in range(N):
        th = 2 * math.pi * i / N      # 0 = tam ön (-Y)
        dx, dy = math.sin(th), -math.cos(th)
        front = max(0.0, math.cos(th))
        z = z0 - drop * (front ** nk.get('v_pow', 2.2))
        band = verts_xy[(np.abs(verts_xy[:, 2] - z) < 0.03) & (np.abs(verts_xy[:, 0]) < 0.12)]
        cy = float(band[:, 1].mean()) if len(band) else 0.0
        o = Vector((0.0, cy, z))
        hit = tree.ray_cast(o, Vector((dx, dy, 0.0)), 0.5)
        if hit[0] is None:
            pts.append(o + Vector((dx, dy, 0)) * 0.07)
        else:
            q = hit[0] + Vector((dx, dy, 0)) * nk.get('lift', 0.0025)
            rmax = nk.get('neck_r', 0.06) + 0.10 * front
            rad = math.hypot(q.x, q.y - cy)
            if rad > rmax:   # omuza kaçmasın: yanlarda boyun yarıçapına sıkıştır
                q = Vector((q.x * rmax / rad, cy + (q.y - cy) * rmax / rad, q.z))
            pts.append(q)
    for _ in range(nk.get('smooth', 3)):   # halka boyunca yumuşat (köşeli kırıkları al)
        pts = [(pts[i - 1] + pts[i] * 2 + pts[(i + 1) % N]) / 4 for i in range(N)]
    # tüp
    bm = bmesh.new()
    r = nk['radius']; seg = 6
    rings = []
    for i in range(N):
        a = pts[i]; b = pts[(i + 1) % N]; pr = pts[i - 1]
        t = (b - pr).normalized()
        up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        u = t.cross(up).normalized(); w = t.cross(u).normalized()
        ring = []
        for k in range(seg):
            ang = 2 * math.pi * k / seg
            ring.append(bm.verts.new(a + u * (r * math.cos(ang)) + w * (r * math.sin(ang))))
        rings.append(ring)
    for i in range(N):
        A = rings[i]; B = rings[(i + 1) % N]
        for k in range(seg):
            bm.faces.new((A[k], A[(k + 1) % seg], B[(k + 1) % seg], B[k]))
    # yıldız
    low = min(pts, key=lambda p: p.z)
    sz = nk['star_size']; th_ = 0.0035
    outer = sz; inner = sz * 0.42
    cx = low + Vector((0, -0.004, -sz * 0.9))
    f0 = []; f1 = []
    for k in range(10):
        ang = math.pi / 2 + k * math.pi / 5
        rr = outer if k % 2 == 0 else inner
        px = cx.x + rr * math.cos(ang); pz = cx.z + rr * math.sin(ang)
        f0.append(bm.verts.new((px, cx.y, pz)))
        f1.append(bm.verts.new((px, cx.y - th_, pz)))
    c0 = bm.verts.new((cx.x, cx.y, cx.z)); c1 = bm.verts.new((cx.x, cx.y - th_ * 1.6, cx.z))
    for k in range(10):
        k2 = (k + 1) % 10
        bm.faces.new((c0, f0[k], f0[k2]))
        bm.faces.new((c1, f1[k2], f1[k]))
        bm.faces.new((f0[k], f1[k], f1[k2], f0[k2]))
    bm.normal_update()
    me = bpy.data.meshes.new('Necklace')
    bm.to_mesh(me); bm.free(); bm0.free()
    for p in me.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new('Necklace', me)
    bpy.context.scene.collection.objects.link(obj)
    vg = obj.vertex_groups.new(name='mixamorig:Spine2')
    vg.add(list(range(len(me.vertices))), 1.0, 'REPLACE')
    obj.parent = rig
    obj.matrix_parent_inverse = rig.matrix_world.inverted()
    md = obj.modifiers.new('Armature', 'ARMATURE'); md.object = rig
    me.materials.append(new_material('GoldMat', nk['color'], 0.3, 1.0))
    print('NECKLACE', len(me.vertices), 'köşe')
    return obj


def edit_hair():
    """Saç meshini düzenler: (1) hair_mirror: bir yarıyı aynalar (simetrik, ortadan ayrık); (2) hair_forehead: alın
    önündeki sivri saç kenarını siler (altında kalan kafa derisi paint_body'de saç rengine boyanır)."""
    import bmesh
    hair = next((o for o in bpy.data.objects if o.type == 'MESH' and cfg.get('hair') and o.name.endswith(cfg['hair'])), None)
    if not hair:
        return
    eL, eR = eye_centers()
    ec = (eL + eR) / 2
    bm = bmesh.new(); bm.from_mesh(hair.data)
    mw = hair.matrix_world
    mi = mw.inverted()
    hm = cfg.get('hair_mirror')
    if hm:
        keep = 1 if hm['keep'] > 0 else -1
        cx = ec.x + hm.get('center', 0.0)
        dead = [f for f in bm.faces if keep * ((mw @ f.calc_center_median()).x - cx) < -hm.get('overlap', 0.0)]
        bmesh.ops.delete(bm, geom=dead, context='FACES')
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        d = bmesh.ops.duplicate(bm, geom=geom)
        nv = [g for g in d['geom'] if isinstance(g, bmesh.types.BMVert)]
        nf = [g for g in d['geom'] if isinstance(g, bmesh.types.BMFace)]
        for v in nv:
            w = mw @ v.co
            w.x = 2 * cx - w.x
            v.co = mi @ w
        bmesh.ops.reverse_faces(bm, faces=nf)
        print('HAIRMIRROR', len(bm.verts))
    hf = cfg.get('hair_forehead')
    if hf:
        dead = []
        for f in bm.faces:
            c = mw @ f.calc_center_median()
            if c.y < ec.y + hf['front_y'] and abs(c.x - ec.x) < hf['half_w'] and c.z < ec.z + hf['z_max'] and c.z > ec.z - 0.05:
                dead.append(f)
        bmesh.ops.delete(bm, geom=dead, context='FACES')
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
        print('HAIRFOREHEAD', len(dead), 'yüz silindi')
    hs = cfg.get('hair_stretch')
    if hs:   # uzun saç: göz hizasından aşağısını uzat
        z0 = ec.z - hs['below_eye']
        for v in bm.verts:
            w = mw @ v.co
            if w.z < z0:
                w.z = z0 - (z0 - w.z) * hs['factor']
                v.co = mi @ w
    bm.normal_update()
    bm.to_mesh(hair.data); bm.free()
    hair.data.update()


def gradient_hair():
    """Saç: köklerde koyu, uçlarda karamel (COLOR_0 çarpanı; dokunun rengi hair_color)."""
    hg = cfg.get('hair_gradient')
    hair = next((o for o in bpy.data.objects if o.type == 'MESH' and cfg.get('hair') and o.name.endswith(cfg['hair'])), None)
    if not hg or not hair:
        return
    import numpy as np
    co = eval_mesh_co(hair)
    eL, eR = eye_centers()
    z_eye = (eL.z + eR.z) / 2
    z_root = z_eye + hg['root_above_eye']
    z_end = z_eye - hg['end_below_eye']
    t = np.clip((z_root - co[:, 2]) / (z_root - z_end), 0, 1) ** hg.get('pow', 1.2)
    A = np.array(hex2lin(hg['root']), np.float32); B = np.array(hex2lin(hg['end']), np.float32)
    me = hair.data
    attr = me.color_attributes.get('Col') or me.color_attributes.new('Col', 'BYTE_COLOR', 'POINT')
    for i in range(len(me.vertices)):
        c = A * (1 - t[i]) + B * t[i]
        attr.data[i].color = (float(c[0]), float(c[1]), float(c[2]), 1.0)
    me.color_attributes.active_color = attr
    m = hair.active_material
    nt = m.node_tree; p = principled(m)
    tex = nt.nodes.get('diffuseTexture')
    vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Col'
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'; mix.inputs['Factor'].default_value = 1.0
    src = tex.outputs['Color'] if tex else None
    if src:
        nt.links.new(src, mix.inputs['A'])
    nt.links.new(vc.outputs['Color'], mix.inputs['B'])
    nt.links.new(mix.outputs['Result'], p.inputs['Base Color'])
    print('HAIRGRAD ok')


def setup_preview_scene(basemesh):
    rig, _ = relatives(basemesh)
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_x, sc.render.resolution_y = 900, 1100
    sc.render.film_transparent = False
    sc.view_settings.view_transform = 'Standard'
    world = bpy.data.worlds.new('w'); sc.world = world
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs[0].default_value = (0.22, 0.21, 0.21, 1)
    world.node_tree.nodes['Background'].inputs[1].default_value = 0.6
    # Baş konumu
    head = rig.pose.bones.get('mixamorig:Head') if rig else None
    hp = (rig.matrix_world @ head.head) if head else Vector((0, 0, 1.55))
    def light(name, loc, energy, size=1.0):
        d = bpy.data.lights.new(name, 'AREA'); d.energy = energy; d.size = size
        o = bpy.data.objects.new(name, d); sc.collection.objects.link(o)
        o.location = hp + Vector(loc)
        o.rotation_euler = (Vector(hp) - o.location).to_track_quat('-Z', 'Y').to_euler()
    light('key', (-0.9, -1.2, 0.5), 32, 1.5)
    light('fill', (1.0, -1.0, 0.1), 18, 1.5)
    light('rim', (0.3, 1.2, 0.6), 40, 0.8)
    cam_d = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cam_d); sc.collection.objects.link(cam)
    sc.camera = cam
    return hp, cam


def render_views(basemesh, out):
    os.makedirs(out, exist_ok=True)
    hp, cam = setup_preview_scene(basemesh)
    views = {
        'yuz': (Vector((0, -0.55, 0.06)), 50),
        'yuz34': (Vector((-0.35, -0.45, 0.06)), 50),
        'bust': (Vector((0, -1.15, -0.1)), 50),
        'goz': (Vector((0, -0.38, 0.05)), 70),
        'govde': (Vector((0, -1.7, -0.3)), 50),
        'govdeyan': (Vector((-1.7, 0, -0.3)), 50),
        'govdearka': (Vector((0.5, 1.7, -0.3)), 50),
        'tam': (Vector((0, -3.2, -0.5)), 50),
        'profil': (Vector((-0.6, 0, 0.05)), 50),
    }
    for name, (off, lens) in views.items():
        if name not in args.views.split(','):
            continue
        cam.location = hp + off
        target = hp + Vector((0, 0, {'bust': -0.22, 'tam': -0.5, 'goz': 0.02, 'govde': -0.3, 'govdeyan': -0.3, 'govdearka': -0.3}.get(name, 0.02)))
        cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
        cam.data.lens = lens
        bpy.context.scene.render.filepath = os.path.join(out, name + '.png')
        bpy.ops.render.render(write_still=True)


# ---------------- Dışa aktarma (TalkingHead uyumlu GLB) ----------------
# Mesh adları: TalkingHead ve Presenter bunları adla tanır
MESH_NAMES = {'body': 'Body', 'eyes': 'Eyes', 'eyebrows': 'Eyebrows', 'eyelashes': 'Eyelashes',
              'teeth': 'Teeth', 'tongue': 'Tongue', 'hair': 'Hair'}


def add_face_shape_keys(basemesh):
    TargetService.bake_targets(basemesh)   # fenotip/yüz ayarlarını tabana göm
    FaceService.load_targets(basemesh, load_microsoft_visemes=False, load_meta_visemes=True, load_arkit_faceunits=True)
    FaceService.interpolate_targets(basemesh)   # kaş, kirpik, diş, dil, göz vb. alt meshlere aktar
    ExportService.bake_modifiers_remove_helpers(basemesh, bake_masks=True, bake_subdiv=False, remove_helpers=True, also_proxy=False)
    for md in list(basemesh.modifiers):
        if md.type == 'MASK':
            basemesh.modifiers.remove(md)


def clean_shape_keys():
    """Adlar ARKit/Oculus adlarıyla birebir olmalı; MPFB'nin kodladığı adları çöz, boş ve yardımcı anahtarları at."""
    for o in [o for o in bpy.data.objects if o.type == 'MESH']:
        sk = o.data.shape_keys
        if not sk:
            continue
        if cfg.get('hair') and o.name.endswith(cfg['hair']) or (cfg.get('clothes') and any(o.name.endswith(c) for c in cfg['clothes'])):
            o.shape_key_clear()   # saç/kıyafet yüz şekillerine gerek duymaz (dosya boyutu)
            continue
        for kb in list(sk.key_blocks):
            if kb.name == 'Basis' or kb == sk.reference_key:
                continue
            nm = TargetService.decode_shapekey_name(kb.name) if kb.name.startswith('$') else kb.name
            nm = os.path.basename(nm).replace('.target', '')
            kb.name = nm
            kb.value = 0.0
        # Hiç köşe oynatmayan anahtarları sil
        import numpy as np
        base = np.empty(len(o.data.vertices) * 3, np.float32)
        sk.reference_key.data.foreach_get('co', base)
        for kb in list(sk.key_blocks):
            if kb == sk.reference_key:
                continue
            co = np.empty_like(base)
            kb.data.foreach_get('co', co)
            if np.abs(co - base).max() < 1e-6:
                o.shape_key_remove(kb)
        if len(sk.key_blocks) <= 1 if o.data.shape_keys else False:
            o.shape_key_clear()


def add_eye_bones(rig):
    eyes = next(o for o in bpy.data.objects if o.type == 'MESH' and cfg['eyes'] in o.name)
    mw = eyes.matrix_world
    cos = [mw @ v.co for v in eyes.data.vertices]
    sides = {'Left': [c for c in cos if c.x > 0], 'Right': [c for c in cos if c.x <= 0]}
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    eb = rig.data.edit_bones
    head = eb['mixamorig:Head']
    inv = rig.matrix_world.inverted()
    for sd, pts in sides.items():
        c = sum(pts, Vector()) / len(pts)
        b = eb.new('mixamorig:%sEye' % sd)
        b.head = inv @ c
        b.tail = inv @ (c + Vector((0, 0, 0.03)))   # yukarı: referans göz çerçevesi (Y yukarı)
        b.roll = 0
        b.parent = head
        b.use_deform = True
    bpy.ops.object.mode_set(mode='OBJECT')
    # Göz köşelerini yeni kemiklere bağla
    for vg in list(eyes.vertex_groups):
        eyes.vertex_groups.remove(vg)
    for sd in ('Left', 'Right'):
        vg = eyes.vertex_groups.new(name='mixamorig:%sEye' % sd)
        idx = [v.index for v in eyes.data.vertices if ((mw @ v.co).x > 0) == (sd == 'Left')]
        vg.add(idx, 1.0, 'REPLACE')


def rename_all(basemesh, rig):
    for b in rig.data.bones:
        b.name = b.name.replace('mixamorig:', '')   # köşe grupları da otomatik yeniden adlanır
    rig.name = 'Armature'
    rig.data.name = 'Armature'
    basemesh.name = MESH_NAMES['body']
    for key, nm in MESH_NAMES.items():
        if key == 'body' or not cfg.get(key):
            continue
        o = next((o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith(cfg[key])), None)
        if o:
            o.name = nm
    for c in cfg.get('clothes', []):
        o = next((o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith(c)), None)
        if o:
            o.name = 'Outfit'


def simplify_materials():
    """glTF dışa aktarıcısı yalnızca dokunun doğrudan Base Color'a bağlı olduğu düzeni tanır."""
    for o in [o for o in bpy.data.objects if o.type == 'MESH']:
        for slot in o.material_slots:
            m = slot.material
            if not (m and m.use_nodes):
                continue
            nt = m.node_tree
            p = principled(m)
            tex = nt.nodes.get('diffuseTexture')
            if o.name == 'Hair' and cfg.get('hair') == 'procedural' and p:
                # MPFB proxy'si değil: köşe rengi (Col) etkin olmalı ve Base Color'a bağlı kalmalı (glTF COLOR_0)
                ca = o.data.color_attributes.get('Col')
                if ca:
                    o.data.color_attributes.active_color = ca
                    if not any(n.type in ('VERTEX_COLOR', 'ATTRIBUTE') for n in nt.nodes) or not p.inputs['Base Color'].links:
                        vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Col'
                        nt.links.new(vc.outputs['Color'], p.inputs['Base Color'])
            solid = (o.name == 'Outfit' and cfg.get('clothes_color')) or (o.name == 'Body' and (cfg.get('scalp') or cfg.get('cartoon_skin'))) \
                or (o.name == 'Hair' and (cfg.get('hair_gradient') or cfg.get('hair') == 'procedural')) or o.name in ('Top', 'Necklace')
            if tex and tex.image and p and not solid:
                for l in list(p.inputs['Base Color'].links):
                    nt.links.remove(l)
                nt.links.new(tex.outputs['Color'], p.inputs['Base Color'])
                p.inputs['Base Color'].default_value = (1, 1, 1, 1)
            # Alfa yalnızca gerçekten saydam parçalarda (göz korneası, kaş/kirpik kartları)
            keep_alpha = o.name in ('Eyes', 'Eyebrows', 'Eyelashes') or (o.name == 'Hair' and cfg.get('hair') != 'procedural')
            if p and not keep_alpha:
                for l in list(p.inputs['Alpha'].links):
                    nt.links.remove(l)
                p.inputs['Alpha'].default_value = 1.0
            if p and o.name != 'Necklace':
                p.inputs['Metallic'].default_value = 0.0
            if p:
                if o.name in ('Eyebrows', 'Eyelashes') and not p.inputs['Base Color'].links:
                    p.inputs['Base Color'].default_value = (*cfg.get('brow_color', [0.03, 0.018, 0.012]), 1)
                if o.name == 'Body':
                    p.inputs['Roughness'].default_value = 0.6
                if o.name == 'Hair':
                    p.inputs['Roughness'].default_value = 0.5
            m.surface_render_method = 'BLENDED' if keep_alpha else 'DITHERED'


def export_glb(path):
    for o in [o for o in bpy.data.objects if o.type not in ('MESH', 'ARMATURE')]:
        bpy.data.objects.remove(o)
    bpy.ops.export_scene.gltf(
        filepath=os.path.abspath(path), export_format='GLB', use_selection=False,
        export_apply=False, export_animations=False, export_skins=True, export_morph=True,
        export_morph_normal=False, export_morph_tangent=False, export_yup=True,
        export_texcoords=True, export_normals=True, export_tangents=False,
        export_image_format='JPEG', export_jpeg_quality=90, export_extras=False,
        export_def_bones=True, export_vertex_color='ACTIVE', export_all_vertex_colors=False)


def report():
    for o in bpy.data.objects:
        if o.type == 'MESH':
            sk = o.data.shape_keys
            print('MESH', o.name, len(o.data.vertices), 'sk', len(sk.key_blocks) - 1 if sk else 0)
        elif o.type == 'ARMATURE':
            print('RIG', o.name, len(o.data.bones), sorted(b.name for b in o.data.bones))
    body = bpy.data.objects.get('Body')
    if body and body.data.shape_keys:
        print('KEYS', [k.name for k in body.data.shape_keys.key_blocks])


# ---------------- Stilizasyon bükmesi (Pixar oranları) ----------------
def _sstep(t):
    import numpy as np
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def stylize_warp(basemesh):
    """Baş bölgesine yumuşak bir uzay bükmesi uygular: gözler (göz küreleriyle) büyür, burun küçülür, ağız/çene küçülür,
    kafatası büyür. Her şekil anahtarına (Basis dahil) aynı bükme uygulanır; böylece göz kırpma/viseme farkları da
    yeni orana göre ölçeklenir. cfg['stylize'] yoksa hiçbir şey yapmaz."""
    import numpy as np
    st = cfg.get('stylize')
    if not st:
        return
    eyes = next(o for o in bpy.data.objects if o.type == 'MESH' and (o.name == 'Eyes' or cfg['eyes'] in o.name))
    ev = np.array([tuple(eyes.matrix_world @ v.co) for v in eyes.data.vertices])
    eL, eR = ev[ev[:, 0] > 0].mean(0), ev[ev[:, 0] < 0].mean(0)
    E = (eL + eR) / 2
    bco = eval_mesh_co(basemesh)
    sel = (np.abs(bco[:, 0] - E[0]) < 0.012) & (bco[:, 2] < E[2] - 0.01) & (bco[:, 2] > E[2] - 0.065)
    nose = bco[sel][np.argmin(bco[sel][:, 1])]
    teeth = [o for o in bpy.data.objects if o.type == 'MESH' and ('teeth' in o.name.lower() or o.name == 'Teeth')]
    M = np.array([tuple(teeth[0].matrix_world @ v.co) for v in teeth[0].data.vertices]).mean(0) if teeth else nose + np.array([0, 0.02, -0.03])
    print('STYLIZE eyes', eL.round(3), eR.round(3), 'nose', nose.round(3), 'mouth', M.round(3))

    def warp(P):
        P = P.copy()
        # 1) gözler: göz merkezinden ölçekle (derinlikte daha az), yumuşak düşüş
        a, r0, r1, dz = st.get('eye_scale', 0.3), st.get('eye_r0', 0.016), st.get('eye_r1', 0.04), st.get('eye_depth', 0.45)
        for c in (eL, eR):
            D = P - c
            w = 1 - _sstep((np.linalg.norm(D, axis=1) - r0) / (r1 - r0))
            k = (a * w)[:, None] * np.array([1.0, dz, 1.0])
            P += D * k
        # 2) burun: ucun biraz arkasındaki noktaya doğru küçült
        ns, nr0, nr1 = st.get('nose_scale', 0.75), st.get('nose_r0', 0.012), st.get('nose_r1', 0.032)
        cn = nose + np.array([0, 0.016, 0.004])
        D = P - cn
        w = 1 - _sstep((np.linalg.norm(D, axis=1) - nr0) / (nr1 - nr0))
        P += D * ((ns - 1) * w)[:, None]
        # 3) ağız + çene: ağız merkezine doğru küçült (yalnız göz hattının altında)
        ms, mr0, mr1 = st.get('mouth_scale', 0.88), st.get('mouth_r0', 0.03), st.get('mouth_r1', 0.07)
        cm = M + np.array([0, -0.005, -0.005])
        D = P - cm
        w = (1 - _sstep((np.linalg.norm(D, axis=1) - mr0) / (mr1 - mr0))) * (1 - _sstep((P[:, 2] - (E[2] - 0.03)) / 0.02))
        P += D * ((ms - 1) * w)[:, None]
        # 5) çene hattı: ağız hizasının altında yüzü yatayda daralt (yumuşak V çene)
        j = st.get('jaw_narrow', 0.0)
        if j:
            wz = _sstep(((M[2] + 0.015) - P[:, 2]) / 0.05) * (1 - _sstep((M[2] - 0.09 - P[:, 2]) / 0.03))
            wy = 1 - _sstep((P[:, 1] - (E[1] + 0.11)) / 0.03)
            P[:, 0] = E[0] + (P[:, 0] - E[0]) * (1 - j * wz * wy)
        # 4) kafatası: göz hattının üstünü baş merkezinden büyüt
        cs = st.get('cranium_scale', 1.06)
        ch = np.array([E[0], E[1] + 0.07, E[2]])
        D = P - ch
        w = _sstep((P[:, 2] - (E[2] + 0.005)) / 0.045) * (1 - _sstep((np.linalg.norm(D, axis=1) - 0.16) / 0.06))
        P += D * ((cs - 1) * w)[:, None]
        return P

    for o in [o for o in bpy.data.objects if o.type == 'MESH']:
        mw = np.array(o.matrix_world); R = mw[:3, :3]; t = mw[:3, 3]; Ri = np.linalg.inv(R)
        n = len(o.data.vertices)
        blocks = list(o.data.shape_keys.key_blocks) if o.data.shape_keys else [None]
        for kb in blocks:
            a_ = np.empty(n * 3, np.float32)
            (kb.data if kb else o.data.vertices).foreach_get('co', a_)
            W = a_.reshape(-1, 3) @ R.T + t
            W2 = warp(W)
            (kb.data if kb else o.data.vertices).foreach_set('co', ((W2 - t) @ Ri.T).astype(np.float32).ravel())
        if o.data.shape_keys:
            ref = np.empty(n * 3, np.float32); o.data.shape_keys.reference_key.data.foreach_get('co', ref)
            o.data.vertices.foreach_set('co', ref)
        o.data.update()


def cartoon_extras(basemesh):
    """Çizgi film modu: boyama, üst, kolye, saç degradesi (köşe indeksleri baked Body'ye göre; helper'lar atılmış olmalı)."""
    if cfg.get('cartoon_skin'):
        edit_hair()
        paint_body(basemesh)
        top = make_top(basemesh) if cfg.get('top') else None
        if top:
            check_cover(basemesh, top, 'dinlenme')
        if cfg.get('necklace'):
            make_necklace(basemesh)
        if top:
            mask_body(basemesh)
        gradient_hair()


def bake_only(basemesh):
    TargetService.bake_targets(basemesh)
    ExportService.bake_modifiers_remove_helpers(basemesh, bake_masks=True, bake_subdiv=False, remove_helpers=True, also_proxy=False)
    for md in list(basemesh.modifiers):
        if md.type == 'MASK':
            basemesh.modifiers.remove(md)


def main():
    if args.pose and cfg.get('top'):
        cfg['top']['mask_body'] = False   # poz testinde ten görünsün
    basemesh = build()
    tune_materials(basemesh)
    if args.preview:
        if cfg.get('cartoon_skin'):
            bake_only(basemesh)
            stylize_warp(basemesh)
            procedural_hair(basemesh)
            cartoon_extras(basemesh)
        else:
            paint_scalp(basemesh)
        if args.pose and cfg.get('top'):
            rig, _ = relatives(basemesh)
            pb = rig.pose.bones['mixamorig:Spine2']
            pb.rotation_mode = 'XYZ'; pb.rotation_euler = (math.radians(20), 0, math.radians(12)); pb.scale = (1.05, 1.05, 1.05)
            for nm in ('mixamorig:Spine1',):
                q = rig.pose.bones[nm]; q.rotation_mode = 'XYZ'; q.rotation_euler = (math.radians(-8), 0, 0)
            bpy.context.view_layer.update()
            check_cover(bpy.data.objects.get('Body') or basemesh, bpy.data.objects['Top'], 'poz')
        render_views(basemesh, args.preview)
    if args.export:
        rig, _ = relatives(basemesh)
        add_face_shape_keys(basemesh)
        clean_shape_keys()
        stylize_warp(basemesh)
        procedural_hair(basemesh)
        add_eye_bones(rig)
        if cfg.get('cartoon_skin'):
            cartoon_extras(basemesh)
        rename_all(basemesh, rig)
        paint_scalp(basemesh)
        fade_hairline(basemesh)
        simplify_materials()
        report()
        export_glb(args.export)
    if args.blend:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.blend))
    print('OBJECTS', [(o.name, o.type) for o in bpy.data.objects])


main()
