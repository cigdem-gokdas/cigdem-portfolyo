"""Avatarı kurar: blender -b --factory-startup -P tools/avatar/build.py -- [--look] [--shots a,b]"""
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bpy
import numpy as np
from mathutils import Vector

T0 = time.time()
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
import body, hair, head, rig, look                                          # noqa: E402

bones = dict(body.BONES) | hair.BONES
ey = head.eye_y()
for s, k in (("Left", 1), ("Right", -1)):
    bones[s + "Eye"] = (np.array([k * head.EX, ey, head.EZ]), np.array([k * head.EX, ey - .05, head.EZ]), .04, "Head")
parts = head.build() + body.build() + hair.build()
# çizgi film oranı: baş ve saç büyür
PIV, BIG = np.array([0, .004, .785]), 1.17
for p in parts:
    if p.name.startswith(("Face", "Lid", "Lash", "Eye", "Brow", "Teeth", "Hair")):
        for co in ([k.data for k in p.data.shape_keys.key_blocks] if p.data.shape_keys else []) + [p.data.vertices]:
            a = np.empty(len(co) * 3)
            co.foreach_get("co", a)
            co.foreach_set("co", ((a.reshape(-1, 3) - PIV) * BIG + PIV).ravel())
for n, (a, b, r, up) in bones.items():
    if n.endswith("Eye") or n.startswith("Hair"):
        bones[n] = ((a - PIV) * BIG + PIV, (b - PIV) * BIG + PIV, r, up)
for n, k in {"Hair": .5, "HandL": .42, "HandR": .42, "Poncho": .28, "Trousers": .3, "Boots": .4, "Soles": .3, "Shirt": .25, "Neck": .5, "Stitch": .6}.items():
    if k < 1:
        o = bpy.data.objects[n]
        o.modifiers.new("d", "DECIMATE").ratio = k
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier="d")
arm = rig.skeleton(bones, parts)
print("PARTS", {p.name: len(p.data.vertices) for p in parts}, round(time.time() - T0, 1))
OUT = HERE / "out"
OUT.mkdir(exist_ok=True)
if "--film" in argv:
    look.film(arm, parts, OUT, argv[argv.index("--film") + 1].split(","))
elif "--look" in argv:
    look.shots(arm, parts, OUT, argv[argv.index("--shots") + 1].split(",") if "--shots" in argv else ["front", "side", "back", "face"])
else:
    import motions
    motions.build(arm)
    rig.export(OUT / "avatar.glb")
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "avatar.blend"))
print("DONE", round(time.time() - T0, 1))
