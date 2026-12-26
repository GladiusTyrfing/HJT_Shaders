import re

import bpy

from . import frames
from . import snap

PARENT_TEXT = "Switch parent of "
SIDES = (("L", "Hand L"), ("R", "Hand R"), ("2L", "Hand 2 L"), ("2R", "Hand 2 R"))
FINGERS = (("thumb", "Thumb"), ("f_index", "Index"), ("f_middle", "Middle"), ("f_ring", "Ring"), ("f_pinky", "Pinky"))
NAMES = {"None": "World"}
TEXT = {
    "neck_follow": "1: the neck turns with the chest. 0: it stays straight on the body when the chest turns",
    "head_follow": "1: the head turns with the chest and neck. 0: it stays level with the body when they turn",
    "FK_limb_follow": "FK only. 0: the limb turns with the body. 1: it keeps its angle when the body turns",
    "IK_Stretch": "IK only. How much the limb may get longer when its control is pulled too far",
    "Toe_Roll": "0: rolling the foot forward turns on the ball of the foot. 1: it turns on the tip of the toe",
    "eye_follow": "1: the eyes look at the eye target. 0: only the eye bones' own animation moves them",
    "FK_IK": "1: the finger reaches for the control at its tip. 0: only the finger's own controls move it",
}


def describe(rig):
    for pb in rig.pose.bones:
        for k in pb.keys():
            if k in TEXT:
                pb.id_properties_ui(k).update(description=TEXT[k])


def _ui(pb, key):
    try:
        return pb.id_properties_ui(key).as_dict()
    except (TypeError, KeyError):
        return {}


def raw_choices(pb, key):
    return [i[1] if isinstance(i, (list, tuple)) else str(i) for i in (_ui(pb, key).get("items") or [])]


def nice(name):
    if name in NAMES:
        return NAMES[name]
    return re.sub(r"([a-z])(\d)", r"\1 \2", re.sub(r"\.[LR]$", "", name)).replace("_", " ").title().replace("Ik", "IK")


def parent_name(pb, key):
    names = raw_choices(pb, key)
    i = int(pb.get(key, 0))
    return nice(names[i]) if 0 <= i < len(names) else "?"


def control_of(rig, pb, key):
    text = _ui(pb, key).get("description") or ""
    name = text[len(PARENT_TEXT):] if text.startswith(PARENT_TEXT) else ""
    return rig.pose.bones.get(name)


def fingers(rig, side):
    out = []
    for f, label in FINGERS:
        pb = rig.pose.bones.get(snap.finger_bone(f, 1, side, "_ik"))
        if pb is not None and "FK_IK" in pb.keys():
            out.append((label, f, pb))
    return out


def _values(pb):
    return [pb.location.copy(), pb.rotation_quaternion.copy(), pb.rotation_euler.copy(), tuple(pb.rotation_axis_angle), pb.scale.copy()]


def _put(pb, v):
    pb.location, pb.rotation_quaternion, pb.rotation_euler, pb.rotation_axis_angle, pb.scale = v


def _put_at(rig, pb, v, frame):
    _put(pb, v)
    head = 'pose.bones["%s"].' % bpy.utils.escape_identifier(pb.name)
    for fc in snap.curves(rig) or ():
        if fc.data_path.startswith(head):
            attr = fc.data_path[len(head):]
            if attr in {"location", "rotation_quaternion", "rotation_euler", "rotation_axis_angle", "scale"}:
                getattr(pb, attr)[fc.array_index] = fc.evaluate(frame)


def auto_key(context):
    return context.scene.tool_settings.use_keyframe_insert_auto


def switch_parent(context, rig, pb, key, to):
    was = int(pb[key])
    ctrl = control_of(rig, pb, key)
    if frames.whole(context) and ctrl is not None:
        n = frames.parent(context, rig, pb, key, to, ctrl)
        if n:
            return n
    if was == to:
        return
    if ctrl is None:
        pb[key] = to
        return
    before, keep = _values(ctrl), ctrl.matrix.copy()
    pb[key] = to
    rig.update_tag()
    context.view_layer.update()
    ctrl.matrix = keep
    if all(ctrl.lock_rotation):
        _put(ctrl, [ctrl.location.copy()] + before[1:])
    if auto_key(context):
        frame = context.scene.frame_current
        after = _values(ctrl)
        _put_at(rig, ctrl, before, frame - 1)
        snap.key_bone(ctrl, frame - 1)
        for _, k in snap.keys_at(rig, ctrl.name, frame - 1):
            k.interpolation = "CONSTANT"
        _put(ctrl, after)
        snap.key_bone(ctrl, frame)
        snap.key_switch(rig, pb, key, was, to, frame)
    rig.update_tag()
    context.view_layer.update()


def _finger_bones(rig, f, side):
    P = rig.pose.bones
    names = [snap.finger_bone(f, i, side) for i in (1, 2, 3)]
    return [n for n in names if n in P and "ORG-" + n in P]


def finger_state(rig, f, side):
    P = rig.pose.bones
    names = _finger_bones(rig, f, side)
    return {n: P["ORG-" + n].matrix.copy() for n in names}, P["ORG-" + names[-1]].tail.copy() if names else None


def put_finger(context, rig, f, side, pb, on, state):
    P, B = rig.pose.bones, rig.data.bones
    poses, tip = state
    if on:
        if tip is not None:
            v = _values(pb)
            m = pb.matrix.copy()
            m.translation = tip
            pb.matrix = m
            _put(pb, [pb.location.copy()] + v[1:])
        return [pb.name]
    for n, pose in poses.items():
        P[n].matrix = pose @ B["ORG-" + n].matrix_local.inverted() @ B[n].matrix_local
        context.view_layer.update()
    return list(poses)


def switch_fingers(context, rig, side, on, used=False):
    frame = context.scene.frame_current
    P = rig.pose.bones
    most = 0
    for _, f, pb in fingers(rig, side):
        if used and pb["FK_IK"] <= 0.0 and not frames.keyed(rig, pb, "FK_IK"):
            continue
        controls = _finger_bones(rig, f, side)
        if frames.whole(context):
            n = frames.finger(context, rig, f, side, pb, on, lambda f=f: finger_state(rig, f, side),
                              lambda state, f=f, pb=pb: put_finger(context, rig, f, side, pb, on, state), controls)
            if n:
                most = max(most, n)
                continue
        was = float(pb["FK_IK"])
        state = finger_state(rig, f, side)
        pb["FK_IK"] = 1.0 if on else 0.0
        rig.update_tag()
        context.view_layer.update()
        moved = put_finger(context, rig, f, side, pb, on, state)
        if auto_key(context):
            for n in moved:
                snap.key_bone(P[n], frame)
            snap.key_switch(rig, pb, "FK_IK", was, pb["FK_IK"], frame)
    rig.update_tag()
    context.view_layer.update()
    return most


def _bone(self):
    rig = snap.rig_named(self.rig)
    pb = rig.pose.bones.get(self.bone) if rig is not None else None
    return rig, pb


class HJT_OT_rig_parent(bpy.types.Operator):
    bl_idname = "hjt_shaders.rig_parent"
    bl_label = "Follows"
    bl_description = "Choose what this control follows. It stays where it is when you switch. With Auto Keying on, the switch is keyed on this frame"
    bl_options = {"REGISTER", "UNDO"}
    rig: bpy.props.StringProperty()
    bone: bpy.props.StringProperty()
    key: bpy.props.StringProperty()
    to: bpy.props.IntProperty(default=-1, options={"SKIP_SAVE"})

    def invoke(self, context, event):
        rig, pb = _bone(self)
        if pb is None or self.key not in pb.keys():
            return {"CANCELLED"}
        if self.to >= 0:
            return self.execute(context)
        names, now, vals = raw_choices(pb, self.key), int(pb[self.key]), (self.rig, self.bone, self.key)

        def draw(menu, _context):
            menu.layout.operator_context = "EXEC_DEFAULT"
            for i, n in enumerate(names):
                op = menu.layout.operator("hjt_shaders.rig_parent", text=nice(n), icon="CHECKMARK" if i == now else "BLANK1")
                op.rig, op.bone, op.key = vals
                op.to = i

        context.window_manager.popup_menu(draw, title="Follows")
        return {"FINISHED"}

    def execute(self, context):
        rig, pb = _bone(self)
        if pb is None or self.key not in pb.keys() or not 0 <= self.to < len(raw_choices(pb, self.key)):
            return {"CANCELLED"}
        n = switch_parent(context, rig, pb, self.key, self.to)
        if n:
            self.report({"INFO"}, "Switched on %d frames" % n)
        return {"FINISHED"}


class HJT_OT_rig_pole(bpy.types.Operator):
    bl_idname = "hjt_shaders.rig_pole"
    bl_label = "Target"
    bl_description = "On: the elbow or knee points at its own control. Off: you turn it with the arrow at the shoulder or hip. The pose stays the same when you switch"
    bl_options = {"REGISTER", "UNDO"}
    rig: bpy.props.StringProperty()
    limb: bpy.props.StringProperty()

    def execute(self, context):
        rig = snap.rig_named(self.rig)
        lb = next((l for l in snap.limbs(rig) if l.label == self.limb), None) if rig else None
        if lb is None or "pole_vector" not in rig.pose.bones[lb.props_bone].keys():
            return {"CANCELLED"}
        on = not rig.pose.bones[lb.props_bone]["pole_vector"]
        n = frames.pole(context, rig, lb, on) if frames.whole(context) else 0
        if n:
            self.report({"INFO"}, "Switched on %d frames" % n)
            return {"FINISHED"}
        snap.set_pole(context, rig, lb, on, auto_key(context))
        return {"FINISHED"}


class HJT_OT_rig_finger_ik(bpy.types.Operator):
    bl_idname = "hjt_shaders.rig_finger_ik"
    bl_label = "Finger IK"
    bl_description = "Turn finger IK on or off for the whole hand. The fingers keep their pose when you switch"
    bl_options = {"REGISTER", "UNDO"}
    rig: bpy.props.StringProperty()
    side: bpy.props.StringProperty()

    def execute(self, context):
        rig = snap.rig_named(self.rig)
        found = fingers(rig, self.side) if rig else []
        if not found:
            return {"CANCELLED"}
        n = switch_fingers(context, rig, self.side, not all(pb["FK_IK"] > 0.5 for _, _, pb in found))
        if n:
            self.report({"INFO"}, "Switched on %d frames" % n)
        return {"FINISHED"}


def _follow(row, rig, pb, key):
    op = row.operator("hjt_shaders.rig_parent", text=parent_name(pb, key), icon="DOWNARROW_HLT")
    op.rig, op.bone, op.key = rig.name, pb.name, key


def draw(layout, rig, width):
    P = rig.pose.bones
    head, body = layout.panel("hjt_rig_settings", default_closed=False)
    head.label(text="Rig Settings")
    if body is None:
        return

    def line(c, label):
        sp = c.split(factor=width, align=True)
        sp.label(text=label)
        return sp.row(align=True)

    torso = P.get("torso")
    if torso is not None:
        box = body.box()
        box.label(text="Head and torso")
        c = box.column(align=True)
        if "neck_follow" in torso.keys():
            line(c, "Neck").prop(torso, '["neck_follow"]', text="Follow", slider=True)
        if "head_follow" in torso.keys():
            line(c, "Head").prop(torso, '["head_follow"]', text="Follow", slider=True)
        if "torso_parent" in torso.keys():
            _follow(line(c, "Torso"), rig, torso, "torso_parent")
    eyes = P.get("face_eyes")
    if eyes is not None:
        box = body.box()
        box.label(text="Face")
        r = line(box.column(align=True), "Eyes")
        r.prop(eyes, '["eye_follow"]', text="Look At Target", slider=True)
        _follow(r, rig, eyes, "eyes_parent")
    limbs = snap.limbs(rig)
    if limbs:
        box = body.box()
        box.label(text="IK controls")
        c = box.column(align=True)
        r = line(c, "")
        for t in ("Hand / foot follows", "Elbow / knee", "Target follows"):
            r.label(text=t)
        for lb in limbs:
            pb = P[lb.props_bone]
            r = line(c, lb.label)
            if "IK_parent" in pb.keys():
                _follow(r, rig, pb, "IK_parent")
            if "pole_vector" in pb.keys():
                on = bool(pb["pole_vector"])
                op = r.operator("hjt_shaders.rig_pole", text="Target" if on else "Arrow", depress=on)
                op.rig, op.limb = rig.name, lb.label
                if "pole_parent" in pb.keys():
                    s = r.row(align=True)
                    s.enabled = on
                    _follow(s, rig, pb, "pole_parent")
        box = body.box()
        box.label(text="Limbs")
        c = box.column(align=True)
        for lb in limbs:
            pb = P[lb.props_bone]
            r = line(c, lb.label)
            if "FK_limb_follow" in pb.keys():
                r.prop(pb, '["FK_limb_follow"]', text="FK Limb Follow", slider=True)
            if "IK_Stretch" in pb.keys() and snap.can_stretch(rig, lb):
                r.prop(pb, '["IK_Stretch"]', text="Stretch", slider=True)
            heel = next((P[n] for n in lb.resets if n in P and "Toe_Roll" in P[n].keys()), None)
            if heel is not None:
                r.prop(heel, '["Toe_Roll"]', text="Toe Roll", slider=True)
    hands = [(s, label, fingers(rig, s)) for s, label in SIDES]
    if any(found for _, _, found in hands):
        box = body.box()
        box.label(text="Finger IK")
        c = box.column(align=True)
        for s, label, found in hands:
            if not found:
                continue
            r = line(c, label)
            on = all(pb["FK_IK"] > 0.5 for _, _, pb in found)
            op = r.operator("hjt_shaders.rig_finger_ik", text="On" if on else "Off", depress=on)
            op.rig, op.side = rig.name, s
            for name, _, pb in found:
                r.prop(pb, '["FK_IK"]', text=name, slider=True)


CLASSES = [HJT_OT_rig_parent, HJT_OT_rig_pole, HJT_OT_rig_finger_ik]
