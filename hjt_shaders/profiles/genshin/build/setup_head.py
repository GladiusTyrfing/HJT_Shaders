import bpy
from mathutils import Matrix

AGENT = globals()["AGENT"]
agent_col = bpy.data.collections[AGENT]
arm = next((o for o in agent_col.objects if o.type == "ARMATURE"), None)
targets = [o for o in agent_col.objects if o.type == "MESH" and "face" in o.get("gi_roles", "").split(",")]
new_gen = any(o.type == "MESH" and o.name.split(".")[0] == "Pupil" for o in agent_col.objects)
hair_objs = [o for o in agent_col.objects if new_gen and o.type == "MESH" and o not in targets and any(
    m and m.name.split(".")[0].endswith("_Mat_Hair") for m in o.data.materials)]
for o in agent_col.objects:
    if o.type == "MESH" and "gi_see_through" in o:
        del o["gi_see_through"]
for o in hair_objs:
    o["gi_see_through"] = 1
pupils = [o for o in agent_col.objects if o.type == "MESH" and o.name.split(".")[0] == "Pupil" and o not in targets]
targets += hair_objs + pupils
result = {"faces": [], "empty": None}
defaults = 0
for o in agent_col.objects:
    if o.type == "MESH" and o.data.shape_keys:
        for kb in o.data.shape_keys.key_blocks:
            if kb.name.endswith("_Default"):
                kb.value = 1.0
                defaults += 1
if arm and targets:
    bone = arm.data.bones.get("Bip001 Head") or next(
        (b for b in arm.data.bones if b.name.lower().endswith(" head") or b.name.lower() == "head"), None)
    col = bpy.data.collections.get("GI Lighting")
    emp = bpy.data.objects.get("GI_Head_" + AGENT)
    if not emp:
        emp = bpy.data.objects.new("GI_Head_" + AGENT, None)
        emp.empty_display_type = "ARROWS"
        emp.empty_display_size = 0.12
        col.objects.link(emp)
    emp.parent = arm
    emp.parent_type = "BONE"
    emp.parent_bone = bone.name
    emp.matrix_parent_inverse = Matrix.Identity(4)
    bpy.context.view_layer.update()
    emp.matrix_world = Matrix.Translation((arm.matrix_world @ bone.matrix_local).translation)
    emp.rotation_mode = "XYZ"
    axes = {
        "gi_head_fwd": ["-(sx*sy*cz-cx*sz)", "-(sx*sy*sz+cx*cz)", "-(sx*cy)"],
        "gi_head_right": ["cy*cz", "cy*sz", "-sy"],
        "gi_head_up": ["cx*sy*cz+sx*sz", "cx*sy*sz-sx*cz", "cx*cy"],
    }
    rest = {"gi_head_fwd": (0.0, -1.0, 0.0), "gi_head_right": (1.0, 0.0, 0.0), "gi_head_up": (0.0, 0.0, 1.0)}
    for ob in targets:
        for prop, exprs in axes.items():
            ob[prop] = rest[prop]
            ob.driver_remove('["%s"]' % prop)
            for i, e in enumerate(exprs):
                d = ob.driver_add('["%s"]' % prop, i).driver
                d.type = "SCRIPTED"
                for vn, ax in (("x", "ROT_X"), ("y", "ROT_Y"), ("z", "ROT_Z")):
                    var = d.variables.new()
                    var.name = vn
                    var.type = "TRANSFORMS"
                    var.targets[0].id = emp
                    var.targets[0].transform_type = ax
                    var.targets[0].transform_space = "WORLD_SPACE"
                d.expression = e.replace("sx", "sin(x)").replace("cx", "cos(x)").replace("sy", "sin(y)").replace(
                    "cy", "cos(y)").replace("sz", "sin(z)").replace("cz", "cos(z)")
        ob["gi_head_pos"] = tuple(emp.matrix_world.translation)
        ob.driver_remove('["gi_head_pos"]')
        for i, ax in enumerate(("LOC_X", "LOC_Y", "LOC_Z")):
            d = ob.driver_add('["gi_head_pos"]', i).driver
            d.type = "AVERAGE"
            var = d.variables.new()
            var.type = "TRANSFORMS"
            var.targets[0].id = emp
            var.targets[0].transform_type = ax
            var.targets[0].transform_space = "WORLD_SPACE"
    bpy.context.view_layer.update()
    result = {"faces": [o.name for o in targets], "empty": emp.name, "bone": bone.name}
for o in list(agent_col.objects):
    if o.get("gi_eye_backing"):
        bpy.data.objects.remove(o)
    elif o.type == "MESH" and o.modifiers.get("GI Pupil Front"):
        o.modifiers.remove(o.modifiers["GI Pupil Front"])
for m in list(bpy.data.materials):
    if m.get("gi_backing_of") and m.users == 0:
        bpy.data.materials.remove(m)
