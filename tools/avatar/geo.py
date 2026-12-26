"""Şekil araçları: uzaklık alanları (SDF), onlardan ağ üretme, renk ve ağırlık. Birim metre, Z yukarı, yüz -Y'ye bakar."""
import bpy
import numpy as np
import openvdb as vdb

A = np.array


def lin(h):
    c = A([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    t = np.asarray(t)
    return a + (b - a) * (t[..., None] if np.ndim(b) and t.ndim and np.shape(a) != t.shape else t)


def smin(a, b, k):
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def ball(p, c, r):
    return np.linalg.norm(p - A(c), axis=-1) - r


def egg(p, c, r):
    q = p - A(c)
    k0 = np.linalg.norm(q / A(r), axis=-1)
    k1 = np.linalg.norm(q / A(r) ** 2, axis=-1)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-9)


def along(p, a, b):
    a, b = A(a, float), A(b, float)
    t = np.clip(((p - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1)
    return t, np.linalg.norm(p - a - t[..., None] * (b - a), axis=-1)


def pill(p, a, b, ra, rb=None):
    t, d = along(p, a, b)
    return d - (ra + ((ra if rb is None else rb) - ra) * t)


def box(p, c, h, r):
    q = np.abs(p - A(c)) - (A(h) - r)
    return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - r


def relax(v, f, n):
    """Laplace yumuşatma, hacmi koruyan çiftlerle."""
    e = np.vstack([f[:, [i, (i + 1) % f.shape[1]]] for i in range(f.shape[1])])
    deg = np.bincount(e.ravel(), minlength=len(v))[:, None]
    for i in range(2 * n):
        s = np.zeros_like(v)
        for k in range(3):
            s[:, k] = np.bincount(e[:, 0], v[e[:, 1], k], len(v)) + np.bincount(e[:, 1], v[e[:, 0], k], len(v))
        v = v + (.5 if i % 2 == 0 else -.52) * (s / np.maximum(deg, 1) - v)
    return v


def skin_of(fn, lo, hi, h, smooth=3):
    """Uzaklık alanının yüzeyi -> noktalar, dörtgenler (dışa bakan)."""
    lo, hi = A(lo, float), A(hi, float)
    n = np.ceil((hi - lo) / h).astype(int) + 1
    axes = [lo[i] + h * np.arange(n[i]) for i in range(3)]
    p = np.stack(np.meshgrid(*axes, indexing="ij"), -1)
    d = np.concatenate([fn(s) for s in np.array_split(p, 6)]).astype(np.float32)
    g = vdb.FloatGrid(4 * h)
    g.copyFromArray(np.clip(d, -4 * h, 4 * h))
    v, _, q = g.convertToPolygons(0.0, 0.0)
    v = v.astype(float) * h + lo
    q = q.astype(int)
    a, b, c = v[q[:, 0]], v[q[:, 1]], v[q[:, 2]]
    if np.einsum("ij,ij->i", a, np.cross(b, c)).sum() < 0:
        q = q[:, ::-1]
    return relax(v, q, smooth), q


def grid_faces(rows, cols, closed=True, flip=False, base=0):
    i, j = np.meshgrid(np.arange(rows - 1), np.arange(cols if closed else cols - 1), indexing="ij")
    k = (j + 1) % cols
    f = np.stack([i * cols + j, i * cols + k, (i + 1) * cols + k, (i + 1) * cols + j], -1).reshape(-1, 4) + base
    return f[:, ::-1] if flip else f


def weights(p, bones, names, sharp=7):
    """Her noktaya en yakın kemikler; uzaklık kemiğin kalınlığıyla ölçülür. bones: ad -> (baş, uç, yarıçap)."""
    d = np.stack([along(p, bones[n][0], bones[n][1])[1] / bones[n][2] for n in names], -1)
    w = np.exp(-sharp * (d - d.min(-1, keepdims=True)))
    return {n: w[:, i] for i, n in enumerate(names)}


def mesh(name, v, f, col, mat, w, shapes=None, uv=None):
    """Blender nesnesi: renk noktalarda, ağırlık en çok 4 kemik."""
    me = bpy.data.meshes.new(name)
    me.from_pydata(v.tolist(), [], [[int(i) for i in dict.fromkeys(q)] for q in f])
    me.validate()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    c = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    c.data.foreach_set("color", np.hstack([np.broadcast_to(col, (len(v), 3)), np.ones((len(v), 1))]).astype(np.float32).ravel())
    if uv is not None:
        lay = me.uv_layers.new(name="UV")
        idx = np.empty(len(me.loops), int)
        me.loops.foreach_get("vertex_index", idx)
        lay.data.foreach_set("uv", uv[idx].astype(np.float32).ravel())
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    names = list(w)
    W = np.stack([np.broadcast_to(w[n], len(v)) for n in names], -1).astype(float)
    if W.shape[1] > 4:
        W[W < np.sort(W, -1)[:, [-4]]] = 0
    W[W < .01] = 0
    W /= W.sum(-1, keepdims=True)
    for i, n in enumerate(names):
        vg = ob.vertex_groups.new(name=n)
        q = np.round(W[:, i] * 100).astype(int)
        for k in np.unique(q[q > 0]):
            vg.add(np.nonzero(q == k)[0].tolist(), k / 100, "REPLACE")
    if shapes:
        ob.shape_key_add(name="Basis")
        for n, dv in shapes.items():
            sk = ob.shape_key_add(name=n)
            sk.data.foreach_set("co", (v + dv).astype(np.float32).ravel())
    return ob


def paint(name, rough, sheen=0, tex=None, spec=.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    b.inputs["Specular IOR Level"].default_value = spec
    if tex:
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = tex
        nt.links.new(n.outputs["Color"], b.inputs["Base Color"])
    else:
        n = nt.nodes.new("ShaderNodeVertexColor")
        n.layer_name = "Col"
        nt.links.new(n.outputs["Color"], b.inputs["Base Color"])
    return m
