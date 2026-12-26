"""İskelet, deri bağlama ve GLB çıktısı."""
import bpy
from mathutils import Vector


def skeleton(bones, parts):
    data = bpy.data.armatures.new("Avatar")
    arm = bpy.data.objects.new("Avatar", data)
    bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for n, (a, b, _, up) in bones.items():
        e = data.edit_bones.new(n)
        e.head, e.tail = Vector(a), Vector(b)
        if up:
            e.parent = data.edit_bones[up]
    bpy.ops.object.mode_set(mode="OBJECT")
    for p in parts:
        p.parent = arm
        m = p.modifiers.new("Armature", "ARMATURE")
        m.object = arm
    return arm


def export(path):
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_yup=True, export_animations=True,
                              export_animation_mode="NLA_TRACKS", export_force_sampling=True, export_frame_step=2,
                              export_optimize_animation_size=True, export_morph=True, export_morph_normal=False,
                              export_vertex_color="MATERIAL", export_skins=True, export_all_influences=False, export_apply=False)
