import math

import bpy
from bpy_extras import anim_utils
from mathutils import Matrix, Quaternion

KEY_OF = "hjt_rig_of"
CONTROL_SKIP = "HJT-"
HEEL = "foot_heel_ik"
MOST_ROLL = math.radians(80.0)
STRETCH = "HJT Rig Stretch"
FOLLOW = "FK_follows_IK"
TORSO_OFFSETS = ("torso_offset_1", "torso_offset_2")
MOVED = "moved"
MOST_OFF = 0.001
VALUES = ("location", "rotation_quaternion", "rotation_euler", "rotation_axis_angle", "scale")

KINDS = (
    ("Arm", ("upper_arm", "forearm", "hand"), "hand", "upper_arm", ("hand_ik_offset", "hand_ik_wrist", "hand_ik_pivot"), ()),
    ("Arm 2", ("upper_arm2", "forearm2", "hand2"), "hand2", "upper_arm2", ("hand2_ik_offset", "hand2_ik_wrist", "hand2_ik_pivot"), ()),
    ("Leg", ("thigh", "shin", "foot", "toe"), "foot", "thigh", ("foot_heel_ik", "foot_spin_ik", "foot_ik_pivot"), ("toe",)),
)


def finger_bone(finger, i, hand, tail=""):
    return "%s%s.0%d%s.%s" % (finger, hand[:-1], i, tail, hand[-1])


class Limb:
    def __init__(self, label, props_bone, fk, ik, ik_base, ik_mid, pole, org, resets, extra_ik):
        self.label = label
        self.props_bone = props_bone
        self.fk = fk
        self.ik = ik
        self.ik_base = ik_base
        self.ik_mid = ik_mid
        self.pole = pole
        self.org = org
        self.resets = resets
        self.extra_ik = extra_ik


def limbs(rig):
    P = rig.pose.bones
    out = []
    for kind, chain, end, base, resets, extra in KINDS:
        for s in ("L", "R"):
            sx = "." + s
            lb = Limb(
                "%s %s" % (kind, s),
                base + "_parent" + sx,
                [c + "_fk" + sx for c in chain],
                end + "_ik" + sx,
                base + "_ik" + sx,
                "MCH-" + chain[1] + "_ik" + sx,
                base + "_ik_target" + sx,
                ["ORG-" + c + sx for c in chain],
                [r + sx for r in resets],
                [(e + "_ik" + sx, "ORG-" + e + sx) for e in extra],
            )
            need = lb.fk + lb.org + [lb.props_bone, lb.ik, lb.ik_base, lb.ik_mid]
            if all(n in P for n in need) and "IK_FK" in P[lb.props_bone].keys():
                out.append(lb)
    return out


def _clear(pb, place=True):
    if place:
        pb.location = (0.0, 0.0, 0.0)
    pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
    pb.rotation_euler = (0.0, 0.0, 0.0)
    pb.rotation_axis_angle = (0.0, 0.0, 1.0, 0.0)
    pb.scale = (1.0, 1.0, 1.0)


def _onto(rig, ctrl, org, org_pose):
    P, B = rig.pose.bones, rig.data.bones
    P[ctrl].matrix = org_pose @ B[org].matrix_local.inverted() @ B[ctrl].matrix_local


def values(pb):
    return [pb.location.copy(), pb.rotation_quaternion.copy(), pb.rotation_euler.copy(), tuple(pb.rotation_axis_angle), pb.scale.copy()]


def put(pb, v):
    pb.location, pb.rotation_quaternion, pb.rotation_euler, pb.rotation_axis_angle, pb.scale = v


def put_at(rig, pb, v, frame):
    put(pb, v)
    head = 'pose.bones["%s"].' % bpy.utils.escape_identifier(pb.name)
    for fc in curves(rig) or ():
        if fc.data_path.startswith(head):
            attr = fc.data_path[len(head):]
            if attr in VALUES:
                getattr(pb, attr)[fc.array_index] = fc.evaluate(frame)


def follows(rig, lb):
    return float(rig.pose.bones[lb.props_bone].get(FOLLOW, 0.0))


def can_follow(rig, lb):
    return FOLLOW in rig.pose.bones[lb.props_bone].keys()


def org_poses(rig, lb):
    P = rig.pose.bones
    out = {n: P[n].matrix.copy() for n in lb.org}
    out[MOVED] = P[lb.props_bone]["IK_FK"] > 0.0 and any(not P[n].bone.use_connect and P[n].location.length > 1e-4 for n in lb.fk[1:3])
    return out


def _from(rig, names, lb):
    P, B = rig.pose.bones, rig.data.bones
    return {org: P[n].matrix @ B[n].matrix_local.inverted() @ B[org].matrix_local for n, org in zip(names, lb.org)}


def fk_goal(rig, lb):
    if rig.pose.bones[lb.props_bone]["IK_FK"] < 1.0 and follows(rig, lb) < 0.999:
        return org_poses(rig, lb)
    return _from(rig, lb.fk, lb)


def bend_poses(rig, lb):
    if follows(rig, lb) <= 0.0:
        return org_poses(rig, lb)
    return {**org_poses(rig, lb), **_from(rig, (lb.ik_base, lb.ik_mid, "MCH-" + lb.pole), lb), MOVED: False}


def rest_fk(context, rig, lb):
    if not can_follow(rig, lb):
        return []
    for n in lb.fk:
        _clear(rig.pose.bones[n])
    rig.pose.bones[lb.props_bone][FOLLOW] = 1.0
    rig.update_tag()
    context.view_layer.update()
    return list(lb.fk)


def snap_fk_to_ik(context, rig, lb, poses=None):
    poses = poses or fk_goal(rig, lb)
    if can_follow(rig, lb):
        rig.pose.bones[lb.props_bone][FOLLOW] = 0.0
        rig.update_tag()
        context.view_layer.update()
    for ctrl, org in zip(lb.fk, lb.org):
        _onto(rig, ctrl, org, poses[org])
        context.view_layer.update()
    return list(lb.fk)


def moved_by_ik(rig, lb):
    P = rig.pose.bones
    out = [r for r in lb.resets if r in P] + [lb.ik] + [c for c, o in lb.extra_ik if c in P]
    if P[lb.props_bone].get("pole_vector") and lb.pole in P:
        out.append(lb.pole)
    else:
        out.append(lb.ik_base)
    return out


def curves(rig):
    ad = rig.animation_data
    if ad is None or ad.action is None or ad.action_slot is None:
        return None
    bag = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
    return bag.fcurves if bag else None


def keys_at(rig, bone, frame, tail=""):
    head = 'pose.bones["%s"]' % bpy.utils.escape_identifier(bone)
    for fc in curves(rig) or ():
        if fc.data_path.startswith(head + (tail or ".")):
            for k in fc.keyframe_points:
                if abs(k.co.x - frame) < 0.01:
                    yield fc, k


def key_bone(pb, frame):
    pb.keyframe_insert("location", frame=frame, group=pb.name)
    mode = pb.rotation_mode
    path = {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(mode, "rotation_euler")
    pb.keyframe_insert(path, frame=frame, group=pb.name)
    pb.keyframe_insert("scale", frame=frame, group=pb.name)


def _hold_bone(rig, pb, frame):
    key_bone(pb, frame)
    for fc, k in keys_at(rig, pb.name, frame):
        k.handle_left_type = k.handle_right_type = "FREE"


def key_switch(rig, pb, key, was, now, frame):
    path = 'pose.bones["%s"]["%s"]' % (bpy.utils.escape_identifier(pb.name), key)
    fc = next((c for c in curves(rig) or () if c.data_path == path), None)
    if fc is not None and any(k.co.x < frame - 0.01 for k in fc.keyframe_points):
        was = type(now)(fc.evaluate(frame - 1))
    for f, v in ((frame - 1, was), (frame, now)):
        pb[key] = v
        pb.keyframe_insert('["%s"]' % key, frame=f, group=pb.name)
        for _, k in keys_at(rig, pb.name, f, '["%s"]' % key):
            k.interpolation = "CONSTANT"


def _next_switch(rig, pb, frame):
    path = 'pose.bones["%s"]["IK_FK"]' % bpy.utils.escape_identifier(pb.name)
    fc = next((c for c in curves(rig) or () if c.data_path == path), None)
    return min((k.co.x for k in fc.keyframe_points if k.co.x > frame + 0.01), default=None) if fc is not None else None


def _hold(rig, name, frame):
    for _, k in keys_at(rig, name, frame):
        k.interpolation = "CONSTANT"


def key_follow(context, rig, lb, before, was):
    from . import frames
    frame = context.scene.frame_current
    P = rig.pose.bones
    pr = P[lb.props_bone]
    now = float(pr[FOLLOW])
    if now == was:
        return
    path = 'pose.bones["%s"]["%s"]' % (bpy.utils.escape_identifier(pr.name), FOLLOW)
    fc = next((c for c in curves(rig) or () if c.data_path == path), None)
    end = _next_switch(rig, pr, frame)
    after = fc.evaluate(end) if fc is not None and end is not None else was
    for n in lb.fk:
        pb = P[n]
        new = values(pb)
        for f in (frame - 1, end):
            if f is not None:
                put_at(rig, pb, before[n], f)
                frames.key_same(rig, pb, f)
        _hold(rig, n, frame - 1)
        put(pb, new)
        key_bone(pb, frame)
        if end is not None:
            _hold(rig, n, frame)
    key_switch(rig, pr, FOLLOW, was, now, frame)
    if end is not None:
        pr[FOLLOW] = after
        pr.keyframe_insert('["%s"]' % FOLLOW, frame=end, group=pr.name)
        for _, k in keys_at(rig, pr.name, end, '["%s"]' % FOLLOW):
            k.interpolation = "CONSTANT"
        pr[FOLLOW] = now


def insert_keys(context, rig, lb, moved, held, was, key="IK_FK"):
    frame = context.scene.frame_current
    P = rig.pose.bones
    for n in held:
        if n in P:
            _hold_bone(rig, P[n], frame)
    for n in moved:
        if n in P:
            key_bone(P[n], frame)
    pb = P[lb.props_bone]
    key_switch(rig, pb, key, was, pb[key], frame)


def _side(point, a, axis):
    v = point - a
    return v - axis * v.dot(axis)


def _bend_error(rig, lb, poses):
    B = rig.data.bones
    axis = (poses[lb.org[2]].translation - poses[lb.org[0]].translation).normalized()
    want = (poses[lb.org[0]] @ B[lb.org[0]].matrix_local.inverted() @ B[lb.ik_base].matrix_local).to_3x3().normalized()
    got = rig.pose.bones[lb.ik_base].matrix.to_3x3().normalized()
    q = (want @ got.inverted()).to_quaternion()
    turn = 2.0 * math.atan2(q.x * axis.x + q.y * axis.y + q.z * axis.z, q.w)
    return (turn + math.pi) % (2.0 * math.pi) - math.pi


def _place_bend(rig, lb, poses, angle):
    P = rig.pose.bones
    up = poses[lb.org[0]]
    a, b, c = (poses[n].translation for n in lb.org[:3])
    turn = Matrix.Translation(a) @ Matrix.Rotation(angle, 4, (c - a).normalized()) @ Matrix.Translation(-a)
    if not P[lb.props_bone].get("pole_vector") or lb.pole not in P:
        _onto(rig, lb.ik_base, lb.org[0], turn @ up)
        return
    bend = _side(b, a, (c - a).normalized())
    if bend.length < 1e-6:
        rest = rig.data.bones[lb.org[0]]
        bend = up.to_3x3() @ rest.matrix_local.to_3x3().inverted() @ rest.z_axis
    m = P[lb.pole].matrix.copy()
    m.translation = turn @ (b + bend.normalized() * (b - a).length)
    P[lb.pole].matrix = m


def _clear_resets(context, rig, lb):
    P = rig.pose.bones
    for r in lb.resets:
        if r in P:
            _clear(P[r], "_pivot" not in r)
    context.view_layer.update()


def _roll_foot(context, rig, lb, org, pose):
    P, B = rig.pose.bones, rig.data.bones
    side = lb.ik[-2:]
    if HEEL + side not in lb.resets:
        return False
    heel, end = P.get(HEEL + side), P.get("MCH-foot_roll" + side)
    if heel is None or end is None or heel.rotation_mode in {"QUATERNION", "AXIS_ANGLE"}:
        return False
    want = pose @ B[org].matrix_local.inverted() @ B[end.name].matrix_local
    goal = want.to_3x3().normalized().to_quaternion()
    turn = goal @ B[end.name].matrix_local.to_quaternion().inverted()
    if turn.w * turn.w + turn.z * turn.z < 1e-6:
        return False
    heading = Quaternion((turn.w, 0.0, 0.0, turn.z)).normalized()
    lean = (heading.inverted() @ turn).normalized()
    if min(lean.angle, 2.0 * math.pi - lean.angle) > MOST_ROLL:
        return False
    at = pose @ B[org].matrix_local.inverted() @ B[lb.ik].matrix_local
    flat = heading.to_matrix().to_4x4() @ B[lb.ik].matrix_local
    P[lb.ik].matrix = Matrix.LocRotScale(at.translation, flat.to_quaternion(), at.to_scale())
    rest = B[heel.name].matrix_local.to_quaternion()
    basis = rest.inverted() @ lean @ rest
    off = 1.0
    for _ in range(12):
        heel.rotation_euler = basis.to_euler(heel.rotation_mode)
        context.view_layer.update()
        left = (goal @ end.matrix.to_3x3().normalized().to_quaternion().inverted()).normalized()
        off = min(left.angle, 2.0 * math.pi - left.angle)
        if off < 2e-4:
            break
        frame = heading @ rest
        basis = (frame.inverted() @ left @ frame) @ basis
    if off > 1e-3:
        return False
    m = P[lb.ik].matrix.copy()
    m.translation += want.translation - end.matrix.translation
    P[lb.ik].matrix = m
    context.view_layer.update()
    return (want.translation - end.matrix.translation).length < 1e-4


def _in_plane(rig, lb, poses):
    a, b, c = (poses[n].translation for n in lb.org[:3])
    along = (c - a).normalized()
    if not poses.get(MOVED) or _side(b, a, along).length < 1e-4 * (c - a).length:
        return poses
    up = poses[lb.org[0]]
    y = (b - a).normalized()
    x = y.cross(along).normalized()
    if x.dot(up.to_3x3().col[0]) < 0.0:
        x = -x
    m = Matrix((x, y, x.cross(y))).transposed().to_4x4()
    m.translation = a
    return {**poses, lb.org[0]: m}


def off_by(rig, lb, poses):
    P = rig.pose.bones
    return max((P[n].matrix.translation - poses[n].translation).length for n in lb.org[1:3])


def snap_ik_to_fk(context, rig, lb, poses=None):
    P = rig.pose.bones
    poses = _in_plane(rig, lb, poses or org_poses(rig, lb))
    _clear_resets(context, rig, lb)
    end_org = lb.org[len(lb.org) - 1 - len(lb.extra_ik)]
    if not _roll_foot(context, rig, lb, end_org, poses[end_org]):
        _clear_resets(context, rig, lb)
        _onto(rig, lb.ik, end_org, poses[end_org])
        context.view_layer.update()
    for ctrl, org in lb.extra_ik:
        if ctrl in P:
            _onto(rig, ctrl, org, poses[org])
            context.view_layer.update()
    match_bend(context, rig, lb, poses)
    return moved_by_ik(rig, lb)


def match_bend(context, rig, lb, poses):
    angle = 0.0
    _place_bend(rig, lb, poses, angle)
    context.view_layer.update()
    tried = []
    for _ in range(8):
        off = _bend_error(rig, lb, poses)
        tried.append((abs(off), angle))
        if abs(off) < 1e-5:
            break
        angle += off
        _place_bend(rig, lb, poses, angle)
        context.view_layer.update()
    else:
        _place_bend(rig, lb, poses, min(tried)[1])
    context.view_layer.update()


def can_stretch(rig, lb):
    return STRETCH in rig.pose.bones[lb.ik_base].constraints or rig.pose.bones[lb.ik_mid].ik_stretch > 0.0


def _add_stretch(rig, lb, pb):
    B = rig.data.bones
    goal = next(c.subtarget for c in rig.pose.bones[lb.ik_mid].constraints if c.type == "IK" and c.subtarget)
    above = B[lb.ik_base].parent.name
    long = B[lb.ik_base].length + B[lb.ik_mid].length
    spare = next((c.distance / long - 1.0 for c in rig.pose.bones[goal].constraints if c.type == "LIMIT_DISTANCE"), 0.0)
    c = pb.constraints.new("TRANSFORM")
    c.name = STRETCH
    c.target, c.subtarget = rig, above
    c.owner_space = c.target_space = "LOCAL"
    c.map_from, c.map_to, c.mix_mode_scale = "LOCATION", "SCALE", "MULTIPLY"
    for a in "xyz":
        for m in ("min", "max"):
            d = c.driver_add("to_%s_%s_scale" % (m, a)).driver
            d.type = "SCRIPTED"
            far, size, much = (d.variables.new() for _ in range(3))
            far.name, far.type = "far", "LOC_DIFF"
            for t, n in zip(far.targets, (goal, lb.ik_base)):
                t.id, t.bone_target = rig, n
            size.name, size.type = "size", "TRANSFORMS"
            t = size.targets[0]
            t.id, t.bone_target, t.transform_type, t.transform_space = rig, above, "SCALE_AVG", "WORLD_SPACE"
            much.name = "much"
            t = much.targets[0]
            t.id, t.data_path = rig, 'pose.bones["%s"]["IK_Stretch"]' % lb.props_bone
            d.expression = "1 + max(0, far / max(size * %.6f, 1e-6) - 1 - %.6f * (1 - much))" % (long, spare)


def set_stretch(rig, lb, on):
    rig.pose.bones[lb.props_bone]["IK_Stretch"] = 1.0 if on else 0.0
    for n in (lb.ik_base, lb.ik_mid):
        rig.pose.bones[n].ik_stretch = 0.0
    pb = rig.pose.bones[lb.ik_base]
    c = pb.constraints.get(STRETCH)
    if c is not None and not on:
        for a in "xyz":
            for m in ("min", "max"):
                c.driver_remove("to_%s_%s_scale" % (m, a))
        pb.constraints.remove(c)
    if c is None and on:
        _add_stretch(rig, lb, pb)


def set_pole(context, rig, lb, on, key):
    pr = rig.pose.bones[lb.props_bone]
    was = bool(pr["pole_vector"])
    if was == on:
        return
    poses = bend_poses(rig, lb)
    pr["pole_vector"] = on
    rig.update_tag()
    context.view_layer.update()
    if (pr["IK_FK"] < 0.5 or follows(rig, lb) > 0.0) and abs(_bend_error(rig, lb, poses)) > 1e-4:
        match_bend(context, rig, lb, poses)
    if key:
        both = [n for n in (lb.pole, lb.ik_base) if n in rig.pose.bones]
        insert_keys(context, rig, lb, both[:1] if on else both[1:], both[1:] if on else both[:1], was, "pole_vector")
    rig.update_tag()
    context.view_layer.update()


def reset_pose(rig):
    for pb in rig.pose.bones:
        if not pb.name.startswith(CONTROL_SKIP):
            _clear(pb)


def rig_named(name):
    rig = bpy.data.objects.get(name)
    if rig is None or rig.type != "ARMATURE" or not rig.get(KEY_OF):
        return None
    return rig


class HJT_OT_rig_snap(bpy.types.Operator):
    bl_idname = "hjt_shaders.rig_snap"
    bl_label = "Snap"
    bl_description = ("Line up the other control set (IK or FK) with the current pose, then switch to it. "
                      "FK controls you moved ahead of the switch keep the pose you gave them. "
                      "With Auto Keying on, the switch is keyed on this frame and the frames before it stay as they are")
    bl_options = {"REGISTER", "UNDO"}
    rig: bpy.props.StringProperty()
    limb: bpy.props.StringProperty()
    to: bpy.props.EnumProperty(items=(("IK", "IK", ""), ("FK", "FK", "")))

    def execute(self, context):
        rig = rig_named(self.rig)
        lb = next((l for l in limbs(rig) if l.label == self.limb), None) if rig else None
        if lb is None:
            self.report({"ERROR"}, "No such limb on this rig")
            return {"CANCELLED"}
        from . import frames
        if frames.whole(context):
            n = frames.limb(context, rig, lb, self.to)
            if n:
                self.report({"INFO"}, "%s switched to %s on %d frames" % (lb.label, self.to, n))
                return {"FINISHED"}
            self.report({"INFO"}, "No keys on %s there; switched on this frame" % lb.label)
        props = rig.pose.bones[lb.props_bone]
        was, was_follow = props["IK_FK"], follows(rig, lb)
        live = can_follow(rig, lb)
        before = {n: values(rig.pose.bones[n]) for n in lb.fk}
        poses = None
        if self.to == "IK":
            poses = org_poses(rig, lb)
            held = [] if live else lb.fk
            moved = snap_ik_to_fk(context, rig, lb, poses)
            props["IK_FK"] = 0.0
            rest_fk(context, rig, lb)
        else:
            held = moved_by_ik(rig, lb)
            moved = snap_fk_to_ik(context, rig, lb)
            props["IK_FK"] = 1.0
        if context.scene.tool_settings.use_keyframe_insert_auto:
            if live and was_follow != follows(rig, lb):
                moved = [n for n in moved if n not in lb.fk]
                key_follow(context, rig, lb, before, was_follow)
            insert_keys(context, rig, lb, moved, held, was)
        rig.update_tag()
        context.view_layer.update()
        if poses and poses[MOVED]:
            off = off_by(rig, lb, poses)
            if off > MOST_OFF:
                self.report({"INFO"}, "%s: its FK parts were moved apart, so IK is as close as it can get (%.0f mm off)" % (lb.label, off * 1000))
        return {"FINISHED"}


class HJT_OT_rig_reset_pose(bpy.types.Operator):
    bl_idname = "hjt_shaders.rig_reset_pose"
    bl_label = "Reset pose"
    bl_description = "Put every rig control back to its rest position (IK/FK switches stay as they are)"
    bl_options = {"REGISTER", "UNDO"}
    rig: bpy.props.StringProperty()

    def execute(self, context):
        rig = rig_named(self.rig)
        if rig is None:
            return {"CANCELLED"}
        reset_pose(rig)
        rig.update_tag()
        return {"FINISHED"}


CLASSES = [HJT_OT_rig_snap, HJT_OT_rig_reset_pose]
