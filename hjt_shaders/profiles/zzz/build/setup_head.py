import math
import re

import bpy
from mathutils import Matrix, Vector

AGENT = globals().get("AGENT", "Ellen")
agent_col = bpy.data.collections[AGENT]
arms = [o for o in agent_col.all_objects if o.type == "ARMATURE"]
faces = [o for o in parts_of(agent_col) if "face_sdf" in o.get("zzz_roles", "") or "seethrough" in o.get("zzz_roles", "")]


def source(o):
    return bpy.data.objects.get(o["zzz_outline_of"]) if o.get("zzz_outline_of") else o


def arm_of(o):
    src = source(o)
    if not src:
        return None
    a = next((m.object for m in src.modifiers if m.type == "ARMATURE" and m.object), None)
    p = src.parent
    while not a and p:
        a = p if p.type == "ARMATURE" else None
        p = p.parent
    return a if a in arms else None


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
    return None


found = {}
for a in arms:
    b = head_bone(a, [f for f in faces if arm_of(f) == a] if len(arms) > 1 else faces)
    if b:
        found[a.name] = b
REST = {"zzz_head_fwd": (0.0, -1.0, 0.0), "zzz_head_side": (1.0, 0.0, 0.0), "zzz_head_up": (0.0, 0.0, 1.0)}


def no_head(o):
    for k, v in REST.items():
        o.driver_remove('["%s"]' % k)
        o[k] = v
    o.driver_remove('["zzz_head_pos"]')
    o["zzz_head_pos"] = tuple(o.matrix_world @ (sum((Vector(c) for c in o.bound_box), Vector()) / 8.0))
    if "zzz_head_obj" in o.keys():
        del o["zzz_head_obj"]


if not found:
    for f in faces:
        no_head(f)
    result = {"skipped": "no head bone", "faces": [f.name for f in faces]}
else:
    arm = next((a for a in arms if a.name in found and found[a.name].name == "Bip001 Head"), None) or next(a for a in arms if a.name in found)
    bone = found[arm.name]
    names = {f.name for f in faces if "seethrough" in f.get("zzz_roles", "").split(",")}
    faces += [o for o in bpy.data.objects if o.library is None and o.get("zzz_outline_of") in names and not o.get("zzz_backfaces")]
    if AGENT == "Ellen" and "ZZZ_Head" in bpy.data.objects:
        bpy.data.objects["ZZZ_Head"].name = "ZZZ_Head_Ellen"
    HEADS = {a.name: {b.name for b in a.data.bones if re.fullmatch(r"Bip\d+ Head", b.name)} for a in arms}


    def own_head(o):
        src = source(o)
        a = arm_of(o)
        if not a or a.name not in found:
            a = arm
        base = found[a.name]
        if len(HEADS[a.name]) < 2 or not src or src.type != "MESH":
            return a, base
        names = {g.index: g.name for g in src.vertex_groups if g.name in HEADS[a.name]}
        if not names:
            return a, base
        w = {}
        for v in src.data.vertices:
            for ge in v.groups:
                nm = names.get(ge.group)
                if nm:
                    w[nm] = w.get(nm, 0.0) + ge.weight
        return a, a.data.bones[max(w, key=w.get)] if w else base


    def rest_axes(arm, b):
        turn = arm.matrix_world.to_quaternion()
        if abs(turn.w) > 0.99999:
            return Matrix.Identity(4)
        y_up = b.head_local.y > 0.25 * abs(b.head_local.z)
        return turn.to_matrix().to_4x4() @ Matrix.Rotation(math.radians(-90.0 if y_up else 0.0), 4, "X")


    def head_empty(arm, b, name):
        e = bpy.data.objects.get(name)
        if not e:
            e = bpy.data.objects.new(name, None)
            e.empty_display_type = "ARROWS"
            e.empty_display_size = 0.12
        if not e.users_collection:
            agent_col.objects.link(e)
        e["zzz_agent"] = AGENT
        e["zzz_head_bone"] = b.name
        e.parent = arm
        e.parent_type = "BONE"
        e.parent_bone = b.name
        e.matrix_parent_inverse = Matrix.Identity(4)
        e.rotation_mode = "XYZ"
        rest = arm.matrix_world @ b.matrix_local @ Matrix.Translation((0.0, b.length, 0.0))
        e.matrix_basis = rest.inverted() @ Matrix.Translation((arm.matrix_world @ b.matrix_local).translation) @ rest_axes(arm, b)
        return e


    emp = head_empty(arm, bone, "ZZZ_Head_" + AGENT)
    empties = {(arm.name, bone.name): emp}


    def empty_for(o):
        a, b = own_head(o)
        k = (a.name, b.name)
        if k not in empties:
            label = b.name if b.name not in {n for _, n in empties} else "%s %s" % (a.name, b.name)
            empties[k] = head_empty(a, b, "ZZZ_Head_%s %s" % (AGENT, label))
        return empties[k]


    own = {f.name: empty_for(f) for f in faces}
    for f in faces:
        f["zzz_head_obj"] = own[f.name].name
    for p in [o for o in parts_of(agent_col) if "hair_proxy" in o.get("zzz_roles", "")]:
        p["zzz_head_obj"] = empty_for(p).name
    for o in [o for o in bpy.data.objects if o.type == "EMPTY" and o.get("zzz_agent") == AGENT and o.get("zzz_head_bone")]:
        if o not in empties.values():
            bpy.data.objects.remove(o)

    axes = {
        "zzz_head_fwd": ["-(sx*sy*cz-cx*sz)", "-(sx*sy*sz+cx*cz)", "-(sx*cy)"],
        "zzz_head_side": ["cy*cz", "cy*sz", "-sy"],
        "zzz_head_up": ["cx*sy*cz+sx*sz", "cx*sy*sz-sx*cz", "cx*cy"],
    }
    for face, (prop, exprs) in [(f, a) for f in faces for a in axes.items()]:
        face[prop] = REST[prop]
        face.driver_remove('["%s"]' % prop)
        for i, e in enumerate(exprs):
            d = face.driver_add('["%s"]' % prop, i).driver
            d.type = "SCRIPTED"
            for vn, ax in (("x", "ROT_X"), ("y", "ROT_Y"), ("z", "ROT_Z")):
                var = d.variables.new()
                var.name = vn
                var.type = "TRANSFORMS"
                var.targets[0].id = own[face.name]
                var.targets[0].transform_type = ax
                var.targets[0].transform_space = "WORLD_SPACE"
            d.expression = e.replace("sx", "sin(x)").replace("cx", "cos(x)").replace("sy", "sin(y)").replace("cy", "cos(y)").replace("sz", "sin(z)").replace("cz", "cos(z)")
    for face in faces:
        face["zzz_head_pos"] = tuple(own[face.name].matrix_world.translation)
        face.driver_remove('["zzz_head_pos"]')
        for i, ax in enumerate(("LOC_X", "LOC_Y", "LOC_Z")):
            d = face.driver_add('["zzz_head_pos"]', i).driver
            d.type = "AVERAGE"
            var = d.variables.new()
            var.type = "TRANSFORMS"
            var.targets[0].id = own[face.name]
            var.targets[0].transform_type = ax
            var.targets[0].transform_space = "WORLD_SPACE"
    bpy.context.view_layer.update()
    result = {"faces": {f.name: own[f.name].name for f in faces}, "empty": emp.name}
