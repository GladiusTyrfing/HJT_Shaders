import bpy
from mathutils import Matrix

AGENT = globals()["AGENT"]
agent_col = bpy.data.collections[AGENT]
arms = [o for o in model_objs(agent_col) if o.type == "ARMATURE"]
arm = next((a for a in arms if "Bip001 Head" in a.data.bones), arms[0] if arms else None)
targets = [o for o in model_objs(agent_col) if o.type == "MESH" and "face" in o.get("gi_roles", "").split(",")]
new_gen = any(m and m.get("gi_eye_writer") for o in model_objs(agent_col) if o.type == "MESH" for m in o.data.materials)
hair_objs = [o for o in model_objs(agent_col) if new_gen and o.type == "MESH" and o not in targets and any(
    m and m.get("gi_hair_see") for m in o.data.materials)]
veil_objs = [o for o in model_objs(agent_col) if o.type == "MESH" and o not in targets and o not in hair_objs and any(
    m and m.get("gi_veil") for m in o.data.materials)]
for o in model_objs(agent_col):
    if o.type == "MESH" and "gi_see_through" in o:
        del o["gi_see_through"]
for o in hair_objs:
    o["gi_see_through"] = 1
pupils = [o for o in model_objs(agent_col) if o.type == "MESH" and head_part(o) == "Pupil" and o not in targets]
targets += hair_objs + veil_objs + pupils
if veil_objs:
    targets += [o for o in model_objs(agent_col) if o.type == "MESH" and o not in targets and head_part(o) in ("Face", "Face_Eye", "Brow")]
result = {"faces": [], "empty": None}
defaults = 0
first_build = bpy.data.objects.get("GI_Head_" + AGENT) is None
for o in model_objs(agent_col):
    if first_build and o.type == "MESH" and o.data.shape_keys:
        for kb in o.data.shape_keys.key_blocks:
            if kb.name.endswith("_Default"):
                kb.value = 1.0
                defaults += 1
bone = (arm.data.bones.get("Bip001 Head") or next(
    (b for b in arm.data.bones if b.name.lower().endswith(" head") or b.name.lower() == "head"), None)) if arm else None
REST = {"gi_head_fwd": (0.0, -1.0, 0.0), "gi_head_right": (1.0, 0.0, 0.0), "gi_head_up": (0.0, 0.0, 1.0)}
if targets and not bone:
    for ob in targets:
        for prop, val in REST.items():
            ob.driver_remove('["%s"]' % prop)
            ob[prop] = val
    result["skipped"] = "no head bone"
if targets and bone:
    emp = bpy.data.objects.get("GI_Head_" + AGENT)
    if not emp:
        emp = bpy.data.objects.new("GI_Head_" + AGENT, None)
        emp.empty_display_type = "ARROWS"
        emp.empty_display_size = 0.12
    if not emp.users_collection:
        agent_col.objects.link(emp)
    emp["gi_agent"] = AGENT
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
    for ob in targets:
        for prop, exprs in axes.items():
            ob[prop] = REST[prop]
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
for o in list(model_objs(agent_col)):
    if o.get("gi_eye_backing"):
        bpy.data.objects.remove(o)
    elif o.type == "MESH" and o.modifiers.get("GI Pupil Front"):
        o.modifiers.remove(o.modifiers["GI Pupil Front"])
for m in list(bpy.data.materials):
    if m.get("gi_backing_of") and m.users == 0:
        bpy.data.materials.remove(m)
