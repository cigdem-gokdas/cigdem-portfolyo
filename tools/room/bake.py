"""Işığı pişirir ve küçük bir GLB yazar: büyük yüzeylerde ışık dokusu, kalan her şeyde ışık doğrudan nokta renginde."""
import json
import struct
import time

import bpy
import numpy as np

KAM = np.array([(x, y, z) for x in (-3, 0, 3) for y in (.6, 1.3, 2.1) for z in (.6, 3, 7)], float)


def gorunen(s):
    """Hiçbir bakış noktasından görünmeyen yüzleri atar (duvar arkası, masa altı)."""
    f = []
    for q in s.f:
        p = s.v[list(q)]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        if len(q) > 3: n = n + np.cross(p[2] - p[0], p[3] - p[0])
        if ((KAM - p.mean(0)) @ n).max() > 1e-9: f.append(q)
    return f


def acikta(s, f, engel):
    """Önündeki parçalar yüzünden hiçbir bakıştan görünmeyen yüzleri de atar (halının altı, dolabın arkası)."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    b = BVHTree.FromPolygons(engel[0].tolist(), engel[1])
    kal = []
    for q in f:
        p = s.v[list(q)]
        if len(q) == 3: p = np.vstack([p, p[2]])
        n = np.cross(p[1] - p[0], p[2] - p[0]) + np.cross(p[2] - p[0], p[3] - p[0])
        n = n / (np.linalg.norm(n) + 1e-12)
        k = 5 if np.linalg.norm(p[2] - p[0]) > .25 else 2
        g = (np.arange(k) + .5) / k if k > 2 else np.array([.08, .92])
        for u, w in ((u, w) for u in g for w in g):
            o = (p[0] * (1 - u) + p[1] * u) * (1 - w) + (p[3] * (1 - u) + p[2] * u) * w + n * .0015
            if any((c - o) @ n > 0 and b.ray_cast(Vector(o), Vector(c - o).normalized(), float(np.linalg.norm(c - o)))[0] is None for c in KAM):
                kal.append(q); break
    return kal


def ton(L, ort):
    """Işık şiddeti -> renk çarpanı; parlak yerler yumuşakça doyar."""
    y = np.maximum(L @ [.25, .65, .1], 1e-5)
    x = y / ort
    return L / y[..., None] * (1.12 * (1 - np.exp(-1.9 * x)))[..., None]


def sec(l):
    bpy.ops.object.select_all(action="DESELECT")
    for o in l: o.select_set(True)
    bpy.context.view_layer.objects.active = l[0]


def yap(dugumler, nesne, bilgi, KOK, OUT, boy=2048):
    sc, t0 = bpy.context.scene, time.time()
    k = nesne["kabuk"]
    s = next(d[2] for d in dugumler if d[0] == "kabuk")
    yuz = gorunen(s)
    once = len(yuz)
    yuz = acikta(s, yuz, (s.v, s.f))
    print("GORUNEN", once, "->", len(yuz), round(time.time() - t0, 1))
    me = bpy.data.meshes.new("kabuk2"); me.from_pydata([v.co[:] for v in k.data.vertices], [], yuz); me.update()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    c = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT"); c.data.foreach_set("color", np.c_[s.c, np.ones(len(s.c))].astype(np.float32).ravel())
    me.materials.append(k.data.materials[0]); k.data = me
    sec([k])
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=.0015, area_weight=0, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    im = bpy.data.images.new("isik", boy, boy, float_buffer=True); im.colorspace_settings.name = "Non-Color"
    nt = me.materials[0].node_tree; n = nt.nodes.new("ShaderNodeTexImage"); n.image = im; nt.nodes.active = n
    b = sc.render.bake; b.use_pass_direct = b.use_pass_indirect = True; b.use_pass_color = False; b.margin = 6
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, target="IMAGE_TEXTURES")
    px = np.empty(boy * boy * 4, np.float32); im.pixels.foreach_get(px); px = px.reshape(boy, boy, 4)[..., :3].astype(float)
    print("DOKU", round(time.time() - t0, 1))
    dolu = px.sum(-1) > .02
    ort = float(np.median(px[dolu] @ [.25, .65, .1]))
    # gürültü: komşularla, benzer parlaklıktakilere ağırlık vererek
    for _ in range(3):
        top, w = px.copy(), np.ones((boy, boy, 1))
        for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0), (1, 1), (-1, -1), (1, -1), (-1, 1)):
            q = np.roll(px, (dy, dx), (0, 1)); g = np.exp(-((np.abs(q - px).sum(-1, keepdims=True) / (.22 * ort)) ** 2)) * (q.sum(-1, keepdims=True) > .02)
            top += q * g; w += g
        px = top / w
    r = np.clip(ton(px, ort) / 1.15, 0, 1); r = np.where(r <= .0031308, r * 12.92, 1.055 * r ** (1 / 2.4) - .055)
    o = bpy.data.images.new("cikti", boy, boy); o.pixels.foreach_set(np.dstack([r, np.ones((boy, boy))]).astype(np.float32).ravel())
    o.filepath_raw = str(KOK / "assets/oda-isik.webp"); o.file_format = "WEBP"; sc.render.image_settings.file_format = "WEBP"; sc.render.image_settings.quality = 68
    o.save(filepath=o.filepath_raw, quality=68)
    # noktalarda pişenler tek ağda toplanır: her parça için ayrı hazırlık yapılmaz
    pis, vs, fs, cs, yer, n0 = [d for d in dugumler if d[1] == "pismis"], [], [], [], {}, 0
    for ad, _, s, M, _ in pis:
        w = s.v @ M[:3, :3].T + M[:3, 3]
        yer[ad] = (n0, n0 + len(w)); vs.append(np.c_[w[:, 0], -w[:, 2], w[:, 1]]); cs.append(s.c)
        fs += [tuple(i + n0 for i in q) for q in s.f]; n0 += len(w)
        nesne[ad].hide_render = True
    me = bpy.data.meshes.new("pismis"); me.from_pydata(np.vstack(vs).tolist(), [], fs); me.update()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    for ad, veri in (("Col", np.vstack(cs)), ("Isik", np.ones((n0, 3)))): me.color_attributes.new(ad, "FLOAT_COLOR", "POINT").data.foreach_set("color", np.c_[veri, np.ones(n0)].astype(np.float32).ravel())
    me.color_attributes.active_color = me.color_attributes["Isik"]
    me.materials.append(nesne[pis[0][0]].data.materials[0])
    hep = bpy.data.objects.new("pismis", me); bpy.context.collection.objects.link(hep)
    sec([hep])
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, target="VERTEX_COLORS")
    a = np.empty(n0 * 4, np.float32); me.color_attributes["Isik"].data.foreach_get("color", a)
    PL = a.reshape(-1, 4)[:, :3].astype(float)
    # torna uçları gibi alanı sıfır yüzlerin noktaları ışık almaz: komşularının ortalamasını alır
    V = np.vstack(vs); top, say, uc = np.zeros((n0, 3)), np.zeros(n0), np.zeros(n0, bool)
    for q in fs:
        for i in range(len(q)):
            if np.abs(V[q[i]] - V[q[i - 1]]).max() < 1e-6: uc[q[i]] = uc[q[i - 1]] = True
    for q in fs:
        ic = [i for i in q if not uc[i]]
        for i in q:
            if uc[i] and ic: top[i] += PL[ic].mean(0); say[i] += 1
    PL[say > 0] = (top / np.maximum(say, 1)[:, None])[say > 0]
    print("NOKTA", round(time.time() - t0, 1), "ort", round(ort, 3))

    ikili, gor, erisim, aglar, dugum = bytearray(), [], [], [], []
    def yaz(a, hedef, tip, ct, norm=False, sinir=False):
        while len(ikili) % 4: ikili.append(0)
        gor.append({"buffer": 0, "byteOffset": len(ikili), "byteLength": a.nbytes, "target": hedef}); ikili.extend(a.tobytes())
        e = {"bufferView": len(gor) - 1, "componentType": ct, "count": len(a), "type": tip}
        if norm: e["normalized"] = True
        if sinir: e |= {"min": a.min(0).tolist(), "max": a.max(0).tolist()}
        erisim.append(e); return len(erisim) - 1
    turler = ["kabuk", "pismis", "canli", "parlak", "dis", "cam"]
    for ad, tur, s, M, ek in dugumler:
        v, c, f, uv = s.v, s.c, s.f, None
        if tur == "pismis":
            L = PL[slice(*yer[ad])]
            L = np.where((L.sum(1) < .03 * ort)[:, None], .12 * ort, L)          # başka parçanın içinde kalan noktalar
            c = c * ton(L, ort)
        if tur == "kabuk":
            m = nesne[ad].data; vi, u = np.empty(len(m.loops), int), np.empty(len(m.loops) * 2, np.float32)
            m.loops.foreach_get("vertex_index", vi); m.uv_layers[0].data.foreach_get("uv", u); u = u.reshape(-1, 2)
            _, ilk, ters = np.unique(np.c_[vi, np.round(u * 1e5)], axis=0, return_index=True, return_inverse=True); ters = ters.ravel()
            f = [tuple(ters[p.loop_start:p.loop_start + p.loop_total]) for p in m.polygons]
            v, c, uv = v[vi[ilk]], c[vi[ilk]], u[ilk] * [1, -1] + [0, 1]
        uc = np.array([t for q in f for t in ((q[:3], (q[0], q[2], q[3])) if len(q) == 4 else (q,))], np.uint32)
        kul = np.unique(uc); yeni = np.zeros(len(v), np.uint32); yeni[kul] = np.arange(len(kul)); v, c, uc = v[kul], c[kul], yeni[uc]
        at = {"POSITION": yaz(v.astype(np.float32), 34962, "VEC3", 5126, sinir=True), "COLOR_0": yaz(np.c_[np.clip(c, 0, 1) * 65535, np.full(len(c), 65535)].astype(np.uint16), 34962, "VEC4", 5123, True)}
        if uv is not None: at["TEXCOORD_0"] = yaz(uv[kul].astype(np.float32), 34962, "VEC2", 5126)
        aglar.append({"name": ad, "primitives": [{"attributes": at, "indices": yaz(uc.ravel(), 34963, "SCALAR", 5125), "material": turler.index(tur)}]})
        # iki düğüm: dıştaki menteşe noktası, içteki ağ (sıkıştırma ağın düğümünü ölçekler, menteşe bozulmasın)
        dugum.append({"name": ad, "children": [len(dugum) + 1], "matrix": M.T.ravel().tolist(), "extras": {"tur": tur, **ek}})
        dugum.append({"name": ad + "_ag", "mesh": len(aglar) - 1})
    g = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": list(range(0, len(dugum), 2)), "extras": bilgi}], "nodes": dugum, "meshes": aglar,
         "materials": [{"name": t, "doubleSided": True} for t in turler], "accessors": erisim, "bufferViews": gor, "buffers": [{"byteLength": len(ikili)}]}
    j = json.dumps(g, separators=(",", ":")).encode(); j += b" " * (-len(j) % 4); ikili += b"\0" * (-len(ikili) % 4)
    (OUT / "oda.glb").write_bytes(struct.pack("<4sIII4s", b"glTF", 2, 28 + len(j) + len(ikili), len(j), b"JSON") + j + struct.pack("<I4s", len(ikili), b"BIN\0") + bytes(ikili))
