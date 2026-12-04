import re

import bpy
from mathutils import Matrix

AGENT = globals().get("AGENT", "Ellen")
agent_col = bpy.data.collections[AGENT]
arm = next(o for o in agent_col.objects if o.type == "ARMATURE")
faces = [o for o in agent_col.objects if "face_sdf" in o.get("zzz_roles", "") or "seethrough" in o.get("zzz_roles", "")]
def head_bone(arm, faces):
    bones = arm.data.bones
    if "Bip001 Head" in bones:
        return bones["Bip001 Head"]
    for b in bones:
        if re.fullmatch(r"Bip\d+ Head", b.name):
            return b
    for b in bones:
        n = b.name.lower()
        if n == "head" or n.endswith(" head") or n.endswith("_head"):
            return b
    weight = {}
    for f in faces:
        if f.type != "MESH":
            continue
        names = {g.index: g.name for g in f.vertex_groups}
        for v in f.data.vertices:
            for ge in v.groups:
                nm = names.get(ge.group)
                if nm in bones:
                    weight[nm] = weight.get(nm, 0.0) + ge.weight
    if weight:
        return bones[max(weight, key=weight.get)]
    raise RuntimeError("No head bone found in %s: expected 'Bip001 Head', 'Bip<n> Head' or 'Head'" % arm.name)


bone = head_bone(arm, faces)
names = {f.name for f in faces if "seethrough" in f.get("zzz_roles", "").split(",")}
faces += [o for o in agent_col.objects if o.get("zzz_outline_of") in names and not o.get("zzz_backfaces")]
if AGENT == "Ellen" and "ZZZ_Head" in bpy.data.objects:
    bpy.data.objects["ZZZ_Head"].name = "ZZZ_Head_Ellen"
emp = bpy.data.objects.get("ZZZ_Head_" + AGENT)
if not emp:
    emp = bpy.data.objects.new("ZZZ_Head_" + AGENT, None)
    emp.empty_display_type = "ARROWS"
    emp.empty_display_size = 0.12
for c in list(emp.users_collection):
    if c != agent_col:
        c.objects.unlink(emp)
if emp.name not in agent_col.objects:
    agent_col.objects.link(emp)
emp["zzz_agent"] = AGENT
emp.parent = arm
emp.parent_type = "BONE"
emp.parent_bone = bone.name
emp.matrix_parent_inverse = Matrix.Identity(4)
head_world = arm.matrix_world @ bone.matrix_local
emp.matrix_world = Matrix.Translation(head_world.translation)
emp.rotation_mode = "XYZ"

axes = {
    "zzz_head_fwd": ["-(sx*sy*cz-cx*sz)", "-(sx*sy*sz+cx*cz)", "-(sx*cy)"],
    "zzz_head_side": ["cy*cz", "cy*sz", "-sy"],
    "zzz_head_up": ["cx*sy*cz+sx*sz", "cx*sy*sz-sx*cz", "cx*cy"],
}
rest = {"zzz_head_fwd": (0.0, -1.0, 0.0), "zzz_head_side": (1.0, 0.0, 0.0), "zzz_head_up": (0.0, 0.0, 1.0)}
for face, (prop, exprs) in [(f, a) for f in faces for a in axes.items()]:
    face[prop] = rest[prop]
    face.driver_remove('["%s"]' % prop)
    for i, e in enumerate(exprs):
        d = face.driver_add('["%s"]' % prop, i).driver
        d.type = "SCRIPTED"
        for vn, ax in (("x", "ROT_X"), ("y", "ROT_Y"), ("z", "ROT_Z")):
            var = d.variables.new()
            var.name = vn
            var.type = "TRANSFORMS"
            var.targets[0].id = emp
            var.targets[0].transform_type = ax
            var.targets[0].transform_space = "WORLD_SPACE"
        d.expression = e.replace("sx", "sin(x)").replace("cx", "cos(x)").replace("sy", "sin(y)").replace("cy", "cos(y)").replace("sz", "sin(z)").replace("cz", "cos(z)")
for face in faces:
    face["zzz_head_pos"] = tuple(emp.matrix_world.translation)
    face.driver_remove('["zzz_head_pos"]')
    for i, ax in enumerate(("LOC_X", "LOC_Y", "LOC_Z")):
        d = face.driver_add('["zzz_head_pos"]', i).driver
        d.type = "AVERAGE"
        var = d.variables.new()
        var.type = "TRANSFORMS"
        var.targets[0].id = emp
        var.targets[0].transform_type = ax
        var.targets[0].transform_space = "WORLD_SPACE"
bpy.context.view_layer.update()
result ={"faces": [f.name for f in faces], "empty": emp.name}
