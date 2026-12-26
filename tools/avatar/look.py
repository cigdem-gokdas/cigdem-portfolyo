"""Hızlı önizleme görüntüleri."""
import bpy
import numpy as np
from mathutils import Euler, Quaternion, Vector

VIEW = {"front": ((0, -4, .66), (0, 0, .625), 1.36), "side": ((3.2, -2.4, .8), (0, 0, .625), 1.36), "back": ((-1.6, 3.7, .9), (0, 0, .625), 1.36),
        "face": ((0, -3, .95), (0, 0, .95), .58), "face3": ((1.7, -2.6, 1.0), (0, 0, .95), .58), "hand": ((1.6, -2, .55), (.24, -.01, .47), .26)}


def turn(arm, name, x=0, y=0, z=0):
    """Kemiği, iskeletin eksenlerinde derece ile döndürür (duruşta üst kemiğe göre)."""
    pb = arm.pose.bones[name]
    pb.rotation_mode = "QUATERNION"
    r = pb.bone.matrix_local.to_quaternion()
    q = Euler(np.radians([x, y, z]), "XYZ").to_quaternion()
    pb.rotation_quaternion = r.inverted() @ q @ r


def shots(arm, parts, out, names, size=620):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = 24
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x = sc.render.resolution_y = size
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.93, .80, .84, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = .75
    for loc, e, s in (((1.6, -2.6, 2.6), 62, 1.2), ((-2.6, -1.6, 1.2), 22, 2), ((-.8, 2.6, 2.4), 60, 1)):
        l = bpy.data.lights.new("l", "AREA")
        l.energy, l.size = e, s
        o = bpy.data.objects.new("l", l)
        o.location = loc
        o.rotation_euler = (Vector((0, 0, .75)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(o)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    cam.data.type = "ORTHO"
    sc.collection.objects.link(cam)
    sc.camera = cam
    for n in names:
        view, _, morph = n.partition(":")
        for p in parts:
            if p.data.shape_keys:
                for k in p.data.shape_keys.key_blocks[1:]:
                    k.value = 0
                for m in filter(None, morph.split("+")):
                    m, _, v = m.partition("=")
                    if m in p.data.shape_keys.key_blocks:
                        p.data.shape_keys.key_blocks[m].value = float(v or 1)
        loc, at, h = VIEW[view]
        cam.location = loc
        cam.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        cam.data.ortho_scale = h
        sc.render.filepath = str(out / f"look_{n.replace(':', '_').replace('+', '_').replace('=', '')}.png")
        bpy.ops.render.render(write_still=True)


def film(arm, parts, out, list_):
    """clip@saniye[@bakış] -> tek kareler"""
    import motions
    names = []
    for x in list_:
        c, t, v = (x.split("@") + ["front"])[:3]
        motions.put(arm, motions.CLIPS[c][0](float(t)))
        shots(arm, parts, out, [v], 400) if not names else again(out, v)
        p = out / f"look_{v}.png"
        q = out / f"look_{x}.png"
        p.replace(q)
        names.append(q)


def again(out, v):
    sc = bpy.context.scene
    loc, at, h = VIEW[v]
    sc.camera.location = loc
    sc.camera.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.camera.data.ortho_scale = h
    sc.render.filepath = str(out / f"look_{v}.png")
    bpy.ops.render.render(write_still=True)
