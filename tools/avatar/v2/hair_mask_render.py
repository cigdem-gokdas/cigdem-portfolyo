"""hair_seg.blend etiketlerini hair_front kamerasıyla düz renkle renderlar -> out/hair_mask.png (kırmızı=saç).
Saç-yalnız Hunyuan girdisi (hair_only_input) için maske. Çalıştırma: blender -b -P tools/avatar/v2/hair_mask_render.py"""
import bpy, json, math, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.abspath(os.path.join(HERE, "..", "out"))
bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "hair_seg.blend"))
sc = bpy.context.scene; ob = bpy.data.objects["HY"]; me = ob.data
lab = np.load(os.path.join(OUT, "hair_labels.npy"))
cols = np.array([[1, 0, 0, 1], [0, 1, 0, 1], [0, 0, 1, 1]], np.float32)
me.color_attributes["Lab"].data.foreach_set("color", cols[lab].ravel())
m = bpy.data.materials.new("flat"); m.use_nodes = True; nt = m.node_tree
for nd in list(nt.nodes):
    if nd.type != "OUTPUT_MATERIAL": nt.nodes.remove(nd)
em = nt.nodes.new("ShaderNodeEmission"); vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Lab"
nt.links.new(vc.outputs["Color"], em.inputs["Color"]); nt.links.new(em.outputs["Emission"], nt.nodes["Material Output"].inputs["Surface"])
me.materials.clear(); me.materials.append(m)
c = json.load(open(os.path.join(OUT, "hair_front.json")))
cam = sc.camera; cam.data.ortho_scale = c["size"]; cam.location = (c["cx"], c["min"][1] - 3, c["cz"]); cam.rotation_euler = (math.radians(90), 0, 0)
sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)
sc.view_settings.view_transform = "Standard"; sc.render.resolution_x = sc.render.resolution_y = c["res"]
sc.render.filter_size = 0.01
sc.render.filepath = os.path.join(OUT, "hair_mask.png"); bpy.ops.render.render(write_still=True)
print("MASK OK")
