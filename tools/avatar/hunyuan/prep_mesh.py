import bpy, json, numpy as np
ob = bpy.data.objects["HyShape"]
bpy.context.view_layer.objects.active = ob
for o in bpy.context.selected_objects: o.select_set(False)
ob.select_set(True)
# dönüşümleri uygula
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
if len(ob.data.polygons) > 200000:
    m = ob.modifiers.new("dec", "DECIMATE"); m.ratio = 90000 / len(ob.data.polygons)
    bpy.ops.object.modifier_apply(modifier="dec")
bpy.ops.object.shade_smooth()
co = np.array([v.co[:] for v in ob.data.vertices])
mn, mx = co.min(0), co.max(0)
sc = bpy.context.scene
cam_d = bpy.data.cameras.get("ortho") or bpy.data.cameras.new("ortho"); cam_d.type = "ORTHO"
cam = bpy.data.objects.get("orthoCam") or bpy.data.objects.new("orthoCam", cam_d)
if cam.name not in sc.collection.objects: sc.collection.objects.link(cam)
cx, cz = float((mn[0]+mx[0])/2), float((mn[2]+mx[2])/2)
size = float(max(mx[0]-mn[0], mx[2]-mn[2]) * 1.05)
cam_d.ortho_scale = size
cam.location = (cx, mn[1]-3, cz); cam.rotation_euler = (1.5707963, 0, 0)
sc.camera = cam
sc.render.engine = "BLENDER_WORKBENCH"; sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "SINGLE"
sc.render.resolution_x = sc.render.resolution_y = 1024
sc.render.filepath = "/private/tmp/claude-501/-Users-cigdemgokdas-Projects-cigdem-portfolyo/50556bca-b6e7-4df7-9cec-6114e4338603/scratchpad/hy/ortho_front.png"
bpy.ops.render.render(write_still=True)
json.dump({"cx": cx, "cz": cz, "size": size, "res": 1024, "min": mn.tolist(), "max": mx.tolist()}, open("/private/tmp/claude-501/-Users-cigdemgokdas-Projects-cigdem-portfolyo/50556bca-b6e7-4df7-9cec-6114e4338603/scratchpad/hy/ortho.json", "w"))
print("faces", len(ob.data.polygons), "bbox", mn.round(3).tolist(), mx.round(3).tolist())
