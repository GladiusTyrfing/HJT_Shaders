import json
import math
import re

import bpy
from mathutils import Matrix

from .. import core
from . import bodies
from . import parts
from . import util

CON = "HJT Rig"
HELPER = "HJT-"
UNTWIST = "HJT Rig Untwist"
UNTWIST_TOP = 0.8
UNTWIST_MIDDLE = 0.2
HELPERS_COLL = "HJT Helpers"
SKELETON_COLL = "Skeleton"
HIDDEN = {"ORG", "MCH", "DEF", HELPERS_COLL, SKELETON_COLL}
TORSO_FK = "Torso (FK)"
HEAD = "spine.006"
KEY_OF = "hjt_rig_of"
KEY_SRC = "hjt_rig_original"
KEY_SRC_COLLS = "hjt_rig_original_colls"
KEY_CHILD = "hjt_rig_child"
KEY_TAG = "hjt_rig_body"
KEY_PREFIX = "hjt_rig"
LIMB_PARTS = ("upper_arm", "forearm", "hand", "upper_arm2", "forearm2", "hand2", "thigh", "shin", "foot")
LIMB_STARTS = ("upper_arm", "upper_arm2", "thigh")
HANDS = ("hand", "hand2")
HAND_PARTS = ("thumb", "f_", "palm")
FINGER_START = re.compile(r"^MCH-(?:thumb|f_[a-z]+)2?\.01\.[LR]$")
BONE_PATH = re.compile(r'bones\["((?:[^"\\]|\\.)*)"\]')
BONE_ATTRS = ("use_deform", "use_inherit_rotation", "use_local_location", "inherit_scale", "head_radius", "tail_radius",
              "envelope_distance", "envelope_weight", "use_envelope_multiply")
SKIP_CON = {"rna_type", "type", "is_valid", "error_location", "error_rotation", "is_override_data", "active", "targets"}


def source(col):
    if col is None:
        return None
    arms = [o for o in col.all_objects if o.type == "ARMATURE"]
    for x in [col] + arms:
        o = x.get(KEY_SRC)
        if isinstance(o, bpy.types.Object) and o.type == "ARMATURE" and o.data is not None:
            return o
    rigs = [o for o in arms if o.get(KEY_OF)]
    have = {b.name for r in rigs for b in r.data.bones}
    return next((o for o in arms if o not in rigs and len(o.data.bones) and all(r.parent != o for r in rigs)
                 and all(b.name in have for b in o.data.bones)), None)


def _shared(arm, col, rigs):
    return (any(c != col and c.get(KEY_SRC) == arm for c in bpy.data.collections)
            or any(o.type == "ARMATURE" and o not in rigs and o.users_collection and o.get(KEY_SRC) == arm for o in bpy.data.objects))


def _own_copy(arm):
    new = arm.copy()
    new.data = arm.data.copy()
    return new


def own_faces(col):
    mine, made = set(col.all_objects), {}
    keyed = [o for o in mine if o.type == "MESH" and o.library is None and o.data.library is None and o.data.shape_keys]
    for o in keyed:
        if o.data.users > 1 and o.data not in made:
            if any(x.data == o.data and x not in mine and x.users_collection for x in bpy.data.objects):
                made[o.data] = o.data.copy()
    for o in keyed:
        if o.data in made:
            o.data = made[o.data]
    return bool(made)


def clashes(rig, names):
    return [n for n in names if n in rig.data.bones]


def _copy_bone(E, name, src):
    eb = E.new(name)
    eb.head = (0.0, 0.0, 0.0)
    eb.tail = (0.0, max(src.length, 1e-4), 0.0)
    eb.matrix = src.matrix_local
    return eb


def hold_toes(rig):
    for s in (".L", ".R"):
        pb = rig.pose.bones.get("ORG-toe" + s)
        if pb is None or pb.parent is None or pb.parent.name != "ORG-foot" + s:
            continue
        c = pb.constraints.new("COPY_LOCATION")
        c.name = "Toe On Foot"
        c.target = rig
        c.subtarget = pb.parent.name
        c.head_tail = 1.0


def keep_finger_twist(rig):
    P = rig.pose.bones
    for pb in P:
        ctrl = pb.name[4:]
        if not FINGER_START.match(pb.name) or ctrl not in P or any(c.type == "COPY_ROTATION" for c in pb.constraints):
            continue
        at = next((i for i, c in enumerate(pb.constraints) if c.type in {"STRETCH_TO", "DAMPED_TRACK"}), None)
        if at is None:
            continue
        c = pb.constraints.new("COPY_ROTATION")
        c.name = "Finger Twist"
        c.target, c.subtarget = rig, ctrl
        pb.constraints.move(len(pb.constraints) - 1, at)


def tweak_parts(rig):
    B = rig.data.bones
    return [(p, s) for p in LIMB_PARTS for s in (".L", ".R") if p + "_tweak" + s in B and "DEF-" + p + s in B]


def _of_hand(name):
    return name.split("-", 1)[-1].startswith(HAND_PARTS)


def tie_tweaks(context, rig):
    parts = tweak_parts(rig)
    for p, s in parts:
        mch, ctrl, d = (rig.pose.bones[n] for n in ("MCH-%s_tweak%s" % (p, s), "%s_tweak%s" % (p, s), "DEF-%s%s" % (p, s)))
        for c in list(mch.constraints):
            mch.constraints.remove(c)
        if "rubber_tweak" in ctrl.keys():
            del ctrl["rubber_tweak"]
        for c in list(d.constraints):
            if c.type == "STRETCH_TO" and p == "foot":
                d.constraints.remove(c)
            elif c.type == "STRETCH_TO":
                c.volume = "NO_VOLUME"
                c.rest_length = d.bone.length
    toes = [s for p, s in parts if p == "foot" and "DEF-toe" + s in rig.data.bones and "ORG-toe" + s in rig.data.bones]
    for s in toes:
        for c in rig.pose.bones["DEF-toe" + s].constraints:
            if c.type == "COPY_TRANSFORMS":
                c.owner_space = "LOCAL"
                c.target_space = "LOCAL"
    for ad in _driver_lists(rig):
        for fc in list(ad.drivers):
            if ".bbone_ease" in fc.data_path:
                ad.drivers.remove(fc)
    with util.editing(context, rig):
        E = rig.data.edit_bones
        for s in toes:
            E["DEF-toe" + s].use_connect = False
            E["DEF-toe" + s].parent = E["DEF-foot" + s]
        for p, s in parts:
            if p in LIMB_STARTS:
                E["MCH-%s_tweak%s" % (p, s)].parent = E["ORG-" + p + s]
            if p in HANDS:
                for eb in E:
                    if eb.parent == E["ORG-" + p + s] and _of_hand(eb.name):
                        eb.use_connect = False
                        eb.parent = E["DEF-" + p + s]
    for p, s in parts:
        if p not in HANDS:
            continue
        for pb in rig.pose.bones:
            if not _of_hand(pb.name):
                continue
            for c in pb.constraints:
                for t in (c.targets if c.type == "ARMATURE" else (c,)):
                    if getattr(t, "target", None) == rig and getattr(t, "subtarget", "") == "ORG-" + p + s:
                        t.subtarget = "DEF-" + p + s
    return {"DEF-" + p + s for p, s in parts} | {"DEF-toe" + s for s in toes}


def add_bones(context, rig, arm, names, mapped, drivers, tied=()):
    B = arm.data.bones
    held = []
    with util.editing(context, rig):
        E = rig.data.edit_bones
        for eb in E:
            eb.use_deform = False
        for n in names:
            eb = _copy_bone(E, n, B[n])
            for a in BONE_ATTRS:
                setattr(eb, a, getattr(B[n], a))
        for n in names:
            org = E.get(("DEF-" if "DEF-" + mapped[n] in tied else "ORG-") + mapped[n]) if n in mapped else None
            up = B[n].parent
            if org is not None and n not in drivers:
                E[n].parent = org
                continue
            E[n].parent = E[up.name] if up is not None and up.name in names else E["root"]
            if org is not None:
                eb = _copy_bone(E, HELPER + n, B[n])
                eb.use_deform = False
                eb.parent = org
                held.append(n)
    for n in held:
        c = rig.pose.bones[n].constraints.new("COPY_TRANSFORMS")
        c.name = CON
        c.target = rig
        c.subtarget = HELPER + n
        c.owner_space = "POSE"
        c.target_space = "POSE"
    return held


def hang_on_hips(context, rig, tag, mapped):
    if tag in mapped or tag not in rig.data.bones or "ORG-spine" not in rig.data.bones:
        return False
    with util.editing(context, rig):
        E = rig.data.edit_bones
        E[tag].use_connect = False
        E[tag].parent = E["ORG-spine"]
    return True


def untwist(context, rig, arm, mapped, rules):
    B, plan = rig.data.bones, []
    for role, pat in rules:
        for s in (".L", ".R"):
            game = next((g for g, m in mapped.items() if m == role + s and g in arm.data.bones), None)
            limb = next((B[n] for n in ("DEF-" + role + s, "ORG-" + role + s) if n in B), None)
            if game is None or limb is None:
                continue
            for c in arm.data.bones[game].children:
                if c.name in mapped or c.name not in B or not pat.match(c.name):
                    continue
                along = (c.head_local - limb.head_local).dot((limb.tail_local - limb.head_local).normalized()) / limb.length
                part = min(UNTWIST_TOP, UNTWIST_TOP + (UNTWIST_MIDDLE - UNTWIST_TOP) * along / 0.5)
                if part > 0.05:
                    plan.append((c.name, limb.name, part))
    if not plan:
        return []
    with util.editing(context, rig):
        E = rig.data.edit_bones
        for n, limb, _ in plan:
            eb = _copy_bone(E, HELPER + n, B[limb])
            eb.length = 0.25 * E[limb].length
            eb.use_deform = False
            eb.parent = E[limb]
            E[n].use_connect = False
            E[n].parent = eb
    for n, limb, part in plan:
        c = rig.pose.bones[HELPER + n].constraints.new("TRANSFORM")
        c.name = UNTWIST
        c.target, c.subtarget = rig, limb
        c.owner_space = c.target_space = "LOCAL"
        c.map_from = c.map_to = "ROTATION"
        c.from_rotation_mode = "SWING_TWIST_Y"
        c.from_min_y_rot, c.from_max_y_rot = -math.pi, math.pi
        c.map_to_y_from = "Y"
        c.to_min_y_rot, c.to_max_y_rot = part * math.pi, -part * math.pi
    return [n for n, _, _ in plan]


def _loose_layers(rig, names, fixed, mapped, tag, rd):
    B = rig.data.bones
    loose = [n for n in names if n not in fixed]
    up = {n: B[n].parent.name if B[n].parent else None for n in names}
    where = rd.layers.sort(loose, up, tag, {n for n in names if mapped.get(n) == HEAD})
    return [(layer, [n for n in loose if where[n] == layer]) for layer in parts.LAYERS]


def sort_bones(rig, names, fixed, held, mapped, tag, rd):
    D = rig.data
    for coll, wanted in [(TORSO_FK, [b.name for b in D.bones if b.name.startswith("spine_fk")]), (HELPERS_COLL, [HELPER + n for n in held]),
                         (SKELETON_COLL, [n for n in names if n in fixed])] + _loose_layers(rig, names, fixed, mapped, tag, rd):
        if not wanted:
            continue
        bc = D.collections.get(coll) or D.collections.new(coll)
        for n in wanted:
            for c in list(D.bones[n].collections):
                c.unassign(D.bones[n])
            bc.assign(D.bones[n])
        bc.is_visible = False


def _driver_lists(rig):
    return [ad for ad in (rig.animation_data, rig.data.animation_data) if ad is not None]


def _bone_in(path):
    m = BONE_PATH.search(path or "")
    return bpy.utils.unescape_identifier(m.group(1)) if m else None


def _needs(rig):
    out = {}
    for pb in rig.pose.bones:
        s = out.setdefault(pb.name, set())
        if pb.parent:
            s.add(pb.parent.name)
        if pb.custom_shape_transform:
            s.add(pb.custom_shape_transform.name)
        for c in pb.constraints:
            if getattr(c, "target", None) == rig:
                s.add(c.subtarget)
            if getattr(c, "pole_target", None) == rig:
                s.add(c.pole_subtarget)
            if c.type == "ARMATURE":
                s.update(t.subtarget for t in c.targets if t.target == rig)
    for ad in _driver_lists(rig):
        for fc in ad.drivers:
            own = _bone_in(fc.data_path)
            if own is None:
                continue
            s = out.setdefault(own, set())
            for v in fc.driver.variables:
                for t in v.targets:
                    s.add(t.bone_target or _bone_in(t.data_path) or "")
    return out


def _skip_stretch_bones(context, rig, tied):
    with util.editing(context, rig):
        E = rig.data.edit_bones
        for eb in E:
            up = eb.parent
            if up is not None and up.name not in tied and up.name.startswith("DEF-") and not eb.name.startswith("DEF-") and "ORG-" + up.name[4:] in E:
                eb.use_connect = False
                eb.parent = E["ORG-" + up.name[4:]]
    bones = rig.data.bones
    for pb in rig.pose.bones:
        if pb.name.startswith("DEF-"):
            continue
        for c in pb.constraints:
            for t in (c.targets if c.type == "ARMATURE" else (c,)):
                sub = getattr(t, "subtarget", "")
                if getattr(t, "target", None) == rig and sub not in tied and sub.startswith("DEF-") and "ORG-" + sub[4:] in bones:
                    t.subtarget = "ORG-" + sub[4:]


def prune(context, rig, names, tied=()):
    _skip_stretch_bones(context, rig, tied)
    needs = _needs(rig)
    bones = rig.data.bones
    keep, todo = set(), [n for n in names if n in bones] + [b.name for b in bones if b.name.startswith("VIS_")]
    while todo:
        n = todo.pop()
        if n in keep or n not in bones:
            continue
        keep.add(n)
        todo.extend(needs.get(n, ()))
    drop = [b.name for b in bones if b.name not in keep]
    for ad in _driver_lists(rig):
        for fc in list(ad.drivers):
            own = _bone_in(fc.data_path)
            if own is not None and own not in keep:
                ad.drivers.remove(fc)
    with util.editing(context, rig):
        E = rig.data.edit_bones
        for n in drop:
            E.remove(E[n])
    for c in reversed(list(rig.data.collections_all)):
        if not c.bones and not c.children:
            rig.data.collections.remove(c)
    return drop


def shapes_in_use(rigs=()):
    every = set(rigs) | {o for o in bpy.data.objects if o.type == "ARMATURE" and o.pose and o.users_collection}
    return {pb.custom_shape for r in every for pb in r.pose.bones if pb.custom_shape}


def drop_unused_widgets(wc, rigs):
    used = shapes_in_use(rigs)
    for o in list(wc.objects):
        if o in used or o.type != "MESH":
            continue
        me = o.data
        bpy.data.objects.remove(o)
        if me.users == 0:
            bpy.data.meshes.remove(me)


def carry_constraint(c, pb):
    n = pb.constraints.new(c.type)
    for p in c.bl_rna.properties:
        if p.identifier in SKIP_CON or p.is_readonly:
            continue
        try:
            setattr(n, p.identifier, getattr(c, p.identifier))
        except (AttributeError, TypeError, ValueError):
            continue
    if c.type == "ARMATURE":
        for t in c.targets:
            x = n.targets.new()
            x.target, x.subtarget, x.weight = t.target, t.subtarget, t.weight


def carry_motion(arm, rigs):
    for i, rig in enumerate(rigs):
        for pb in arm.pose.bones:
            if pb.name not in rig.pose.bones:
                continue
            for c in pb.constraints:
                if not c.name.startswith(CON):
                    carry_constraint(c, rig.pose.bones[pb.name])
        ad = arm.animation_data
        for fc in (ad.drivers if ad else ()):
            own = _bone_in(fc.data_path)
            if own in rig.pose.bones if own else i == 0:
                (rig.animation_data or rig.animation_data_create()).drivers.from_existing(src_driver=fc)


def new_rig_object(arm, name):
    rig = arm.copy()
    rig.name = name
    rig.data = bpy.data.armatures.new(name)
    rig.hide_viewport = False
    if re.match(r"^Armature(\.\d+)?$", core.src_name(arm)) and arm.data.bones:
        rig[core.SRC_KEY] = arm.data.bones[0].name
    return rig


def _swap_text(col, old, new):
    for k in list(col.keys()):
        if isinstance(col[k], str) and col[k] == old:
            col[k] = new


def _owner(rigs, bone):
    return next((r for r in rigs if bone in r.data.bones), rigs[0])


def take_over(col, arm, rigs, groups, hulls):
    first = rigs[0]
    carry_motion(arm, rigs)
    colls = list(arm.users_collection)
    for c in colls:
        c.objects.unlink(arm)
    arm.user_remap(first)
    _swap_text(col, arm.name, first.name)
    for x in [col] + rigs:
        x[KEY_SRC] = arm
    col[KEY_SRC_COLLS] = json.dumps([c.name for c in colls])
    if len(rigs) > 1:
        _split(col, rigs, groups, hulls)
    note_children(col, rigs)


def note_children(col, rigs):
    for o in col.all_objects:
        if o.parent in rigs:
            o[KEY_CHILD] = json.dumps([o.parent.get(KEY_TAG, ""), o.parent_type, o.parent_bone])


def _split(col, rigs, groups, hulls):
    first = rigs[0]
    own = {o.name: r for r, objs in zip(rigs, groups) for o in objs}
    for o in col.all_objects:
        if o in rigs:
            continue
        r = own.get(o.name) or next((own[s] for s in hulls.get(o.name, ()) if s in own), None)
        if o.parent == first:
            to = _owner(rigs, o.parent_bone) if o.parent_type == "BONE" else r
            if to is not None and to != first:
                inv = o.matrix_parent_inverse.copy()
                o.parent = to
                o.matrix_parent_inverse = inv
        for m in o.modifiers:
            if m.type == "ARMATURE" and m.object == first and r is not None:
                m.object = r
        for c in o.constraints:
            if getattr(c, "target", None) == first and getattr(c, "subtarget", ""):
                c.target = _owner(rigs, c.subtarget)


def plain(v):
    return v.to_dict() if hasattr(v, "to_dict") else v.to_list() if hasattr(v, "to_list") else v


def fill(dst, src):
    for k in [k for k in dst.keys() if k not in src.keys()]:
        del dst[k]
    for k in src.keys():
        v = src[k]
        if hasattr(v, "to_dict") and k in dst.keys():
            fill(dst[k], v)
        else:
            dst[k] = v.to_dict() if hasattr(v, "to_dict") else v


def _props_back(rig, arm):
    for k in list(rig.keys()):
        if not k.startswith(KEY_PREFIX) and k != core.SRC_KEY and (k not in arm.keys() or plain(arm[k]) != plain(rig[k])):
            arm[k] = rig[k]
    if not hasattr(rig, "bl_system_properties_get"):
        return
    a, b = rig.bl_system_properties_get(), arm.bl_system_properties_get(do_create=True)
    if a is not None:
        fill(b, a)


def _aims(c):
    for t, s in (("target", "subtarget"), ("pole_target", "pole_subtarget")):
        if hasattr(c, s):
            yield c, t, s
    if c.type == "ARMATURE":
        for x in c.targets:
            yield x, "target", "subtarget"


def aimed_at(rigs):
    out = []
    for o in bpy.data.objects:
        if o.library is not None or o in rigs:
            continue
        for c in list(o.constraints) + [c for pb in (o.pose.bones if o.pose else ()) for c in pb.constraints]:
            for x, t, s in _aims(c):
                rig, bone = getattr(x, t), getattr(x, s)
                if rig in rigs and bone in rig.pose.bones:
                    out.append((x, s, rig, bone, rig.matrix_world @ rig.pose.bones[bone].matrix if c.type == "CHILD_OF" else None))
    return out


def reaim(aims, new, find):
    held = []
    for x, s, rig, bone, at in aims:
        if bone not in new.data.bones:
            to = find(rig, bone)
            setattr(x, s, to)
            if at is not None:
                held.append((x, to, at))
    bpy.context.view_layer.update()
    for c, to, at in held:
        now = new.matrix_world @ (new.pose.bones[to].matrix if to else Matrix.Identity(4))
        c.inverse_matrix = now.inverted() @ at @ c.inverse_matrix


def nearest(bones, ctrl, last):
    if ctrl is None:
        return ""
    return min(bones, key=lambda b: ((b.head_local - ctrl.head_local).length, b.name.startswith(last), len(b.name))).name


def _drivers_of(o):
    owners = [o, o.data, getattr(o.data, "shape_keys", None)]
    for s in o.material_slots:
        if s.material is not None:
            owners += [s.material, s.material.node_tree]
    for x in owners:
        ad = getattr(x, "animation_data", None)
        yield from (ad.drivers if ad else ())


def _repair(col, rigs, arm):
    tags = {r.get(KEY_TAG, "") for r in rigs}
    lost = False
    for o in col.all_objects:
        if KEY_CHILD not in o.keys():
            continue
        tag, kind, bone = json.loads(o[KEY_CHILD])
        del o[KEY_CHILD]
        if o.parent is not None or tag in tags:
            continue
        lost = True
        inv, basis = o.matrix_parent_inverse.copy(), o.matrix_basis.copy()
        o.parent = arm
        o.parent_type = kind if kind != "BONE" or bone in arm.data.bones else "OBJECT"
        o.parent_bone = bone if o.parent_type == "BONE" else ""
        o.matrix_parent_inverse = inv
        o.matrix_basis = basis
    if not lost and rigs:
        return
    for o in col.all_objects:
        for fc in _drivers_of(o):
            for t in [t for v in fc.driver.variables for t in v.targets if t.id is None and t.id_type == "OBJECT"]:
                t.id = arm
                fc.driver.is_valid = True
        for c in o.constraints:
            if getattr(c, "subtarget", "") and c.target is None:
                c.target = arm


def give_back(col, rigs):
    arm = source(col)
    if arm is None:
        return None
    if _shared(arm, col, rigs):
        arm = _own_copy(arm)
    last = getattr(bodies.rig_data(col.get("gs_game") or ""), "LAST_CHOICE", ())
    names = json.loads(col.get(KEY_SRC_COLLS) or "[]")
    first = rigs[0] if rigs else None
    bones = arm.data.bones
    loose = [(o, o.matrix_world.copy(), nearest(bones, r.data.bones.get(o.parent_bone), last)) for r in rigs for o in r.children
             if o.parent_type == "BONE" and o.parent_bone not in bones]
    aims = aimed_at(rigs)
    if first is not None:
        _props_back(first, arm)
    for r in rigs:
        for c in list(r.users_collection):
            c.objects.unlink(r)
    if first is not None:
        if first.parent not in rigs:
            arm.parent = first.parent
            arm.parent_type = first.parent_type
            arm.parent_bone = first.parent_bone
            arm.matrix_parent_inverse = first.matrix_parent_inverse
        arm.matrix_basis = first.matrix_basis
        _swap_text(col, first.name, arm.name)
    for k in (KEY_SRC, KEY_SRC_COLLS):
        if k in col.keys():
            del col[k]
    for r in rigs:
        r.user_remap(arm)
    homes = [c for c in (bpy.data.collections.get(n) for n in names) if c is not None and (c == col or c in col.children_recursive)]
    for c in homes or [col]:
        if arm.name not in c.objects:
            c.objects.link(arm)
    _repair(col, rigs, arm)
    bpy.context.view_layer.update()
    for o in col.all_objects:
        for m in o.modifiers:
            if m.type == "ARMATURE" and m.object is None:
                m.object = arm
                if o.parent is None:
                    mw = o.matrix_world.copy()
                    o.parent = arm
                    o.matrix_parent_inverse = Matrix.Identity(4)
                    o.matrix_world = mw
    for o, mw, bone in loose:
        o.parent_type = "BONE" if bone else "OBJECT"
        o.parent_bone = bone
        o.matrix_world = mw
    reaim(aims, arm, lambda rig, bone: nearest(bones, rig.data.bones[bone], last))
    return arm
