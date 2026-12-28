import contextlib

import bpy
from mathutils import Vector

from . import snap

NOW, KEYS, RANGE = "NOW", "KEYS", "RANGE"
ITEMS = ((NOW, "This frame", "Switch on the current frame only"),
         (KEYS, "All keys", "Switch the whole animation: every key of that limb is moved to the new controls"),
         (RANGE, "Frame range", "Switch only between two frames; the animation before and after stays as it is"))
WORTH_HIDING = 12
BASE = ("root", "torso", "hips", "chest", "torso_pivot") + snap.TORSO_OFFSETS
ROTATIONS = {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}
PROPS = {
    "hjt_rig_frames": bpy.props.EnumProperty(name="Switch on", items=ITEMS, default=NOW, description="Which frames the IK, FK, target and follow buttons change"),
    "hjt_rig_from": bpy.props.IntProperty(name="From", default=1),
    "hjt_rig_to": bpy.props.IntProperty(name="To", default=250),
}


def register():
    for k, v in PROPS.items():
        setattr(bpy.types.Scene, k, v)


def unregister():
    for k in PROPS:
        if hasattr(bpy.types.Scene, k):
            delattr(bpy.types.Scene, k)


def whole(context):
    return context.scene.hjt_rig_frames != NOW


@contextlib.contextmanager
def every_key(context):
    sc, ts = context.scene, context.scene.tool_settings
    was = sc.hjt_rig_frames, ts.use_keyframe_insert_auto
    sc.hjt_rig_frames, ts.use_keyframe_insert_auto = KEYS, False
    try:
        yield
    finally:
        sc.hjt_rig_frames, ts.use_keyframe_insert_auto = was


def keyed(rig, pb, key):
    return _prop_curve(rig, pb, key) is not None


def draw(layout, context, split):
    sc = context.scene
    sp = layout.split(factor=split, align=True)
    sp.label(text="Switch on")
    sp.row(align=True).prop(sc, "hjt_rig_frames", expand=True)
    if sc.hjt_rig_frames == RANGE:
        sp = layout.split(factor=split, align=True)
        sp.label(text="")
        r = sp.row(align=True)
        r.prop(sc, "hjt_rig_from")
        r.prop(sc, "hjt_rig_to")


def _limits(context):
    sc = context.scene
    if sc.hjt_rig_frames == RANGE:
        return min(sc.hjt_rig_from, sc.hjt_rig_to), max(sc.hjt_rig_from, sc.hjt_rig_to)
    return None


def _path(name):
    return 'pose.bones["%s"]' % bpy.utils.escape_identifier(name)


def _keyed(rig, names, limits):
    heads = tuple(_path(n) for n in names)
    out = {}
    for fc in snap.curves(rig) or ():
        if fc.data_path.startswith(heads):
            for k in fc.keyframe_points:
                if limits is None or limits[0] <= k.co.x <= limits[1]:
                    out.setdefault(round(k.co.x, 3), set()).add(k.interpolation)
    return out


def _prop_curve(rig, pb, key):
    path = '%s["%s"]' % (_path(pb.name), key)
    return next((c for c in snap.curves(rig) or () if c.data_path == path), None)


def _go(context, frame):
    whole_frame = int(frame // 1)
    context.scene.frame_set(whole_frame, subframe=frame - whole_frame)


@contextlib.contextmanager
def _light(context, count):
    sc = context.scene
    at = sc.frame_current_final
    off = [o for o in context.view_layer.objects if o.type == "MESH" and not o.hide_viewport] if count > WORTH_HIDING else []
    for o in off:
        o.hide_viewport = True
    try:
        yield
    finally:
        for o in off:
            o.hide_viewport = False
        _go(context, at)


def _set_prop(rig, pb, key, to, limits):
    fc = _prop_curve(rig, pb, key)
    was = pb[key]
    if limits is None:
        if fc is not None:
            snap.curves(rig).remove(fc)
        pb[key] = to
        return
    lo, hi = limits
    kind = type(to)
    before, after = (kind(fc.evaluate(lo - 1)), kind(fc.evaluate(hi + 1))) if fc is not None else (kind(was), kind(was))
    if fc is not None:
        for k in reversed([k for k in fc.keyframe_points if lo - 1 <= k.co.x <= hi + 1]):
            fc.keyframe_points.remove(k)
    for f, v in ((lo - 1, before), (lo, to), (hi, to), (hi + 1, after)):
        pb[key] = v
        pb.keyframe_insert('["%s"]' % key, frame=f, group=pb.name)
        for _, k in snap.keys_at(rig, pb.name, f, '["%s"]' % key):
            k.interpolation = "CONSTANT"
    pb[key] = to


def _freeze(k):
    k.handle_left_type = k.handle_right_type = "FREE"


def _handles(a, b):
    p0, p3 = Vector(a.co), Vector(b.co)
    h1, h2 = Vector(a.handle_right) - p0, Vector(b.handle_left) - p3
    long = abs(h1.x) + abs(h2.x)
    room = p3.x - p0.x
    if long > room:
        h1, h2 = h1 * (room / long), h2 * (room / long)
    return p0, p0 + h1, p3 + h2, p3


def _split(fc, frame):
    keys = list(fc.keyframe_points)
    here = next((k for k in keys if abs(k.co.x - frame) < 0.01), None)
    if here is not None:
        _freeze(here)
        return
    after = next((i for i, k in enumerate(keys) if k.co.x > frame), len(keys))
    value = fc.evaluate(frame)
    if not 0 < after < len(keys) or keys[after - 1].interpolation != "BEZIER":
        how = keys[after - 1].interpolation if after else "BEZIER"
        for k in keys[max(after - 1, 0):after + 1]:
            _freeze(k)
        k = fc.keyframe_points.insert(frame, value, options={"FAST"})
        k.interpolation = how
        _freeze(k)
        k.handle_left, k.handle_right = (frame - 1.0 / 3.0, value), (frame + 1.0 / 3.0, value)
        fc.update()
        return
    a, b = keys[after - 1], keys[after]
    _freeze(a)
    _freeze(b)
    p0, p1, p2, p3 = _handles(a, b)
    lo, hi = 0.0, 1.0
    for _ in range(48):
        u = (lo + hi) / 2
        x = (1 - u) ** 3 * p0.x + 3 * (1 - u) ** 2 * u * p1.x + 3 * (1 - u) * u * u * p2.x + u ** 3 * p3.x
        lo, hi = (u, hi) if x < frame else (lo, u)
    q0, q1, q2 = p0.lerp(p1, u), p1.lerp(p2, u), p2.lerp(p3, u)
    r0, r1 = q0.lerp(q1, u), q1.lerp(q2, u)
    k = fc.keyframe_points.insert(frame, value, options={"FAST"})
    k.interpolation = "BEZIER"
    _freeze(k)
    i = next(i for i, x in enumerate(fc.keyframe_points) if abs(x.co.x - frame) < 0.01)
    a, k, b = fc.keyframe_points[i - 1], fc.keyframe_points[i], fc.keyframe_points[i + 1]
    a.handle_right, k.handle_left, k.handle_right, b.handle_left = q0, r0, r1, q2
    fc.update()


def key_same(rig, pb, frame):
    curves = {(fc.data_path, fc.array_index): fc for fc in snap.curves(rig) or ()}
    for attr in ("location", ROTATIONS.get(pb.rotation_mode, "rotation_euler"), "scale"):
        for i in range(len(getattr(pb, attr))):
            fc = curves.get(("%s.%s" % (_path(pb.name), attr), i))
            if fc is not None and len(fc.keyframe_points):
                _split(fc, frame)
            else:
                pb.keyframe_insert(attr, index=i, frame=frame, group=pb.name)


def _hold_outside(context, rig, names, limits):
    for f in (limits[0] - 1, limits[1] + 1):
        _go(context, f)
        for n in names:
            key_same(rig, rig.pose.bones[n], f)
            if f < limits[0]:
                for _, k in snap.keys_at(rig, n, f):
                    k.interpolation = "CONSTANT"


def _smooth(pb, last):
    mode = pb.rotation_mode
    if mode == "QUATERNION":
        q = pb.rotation_quaternion.copy()
        if last is not None and q.dot(last) < 0.0:
            pb.rotation_quaternion = q = -q
        return q
    if mode == "AXIS_ANGLE":
        return None
    e = pb.rotation_euler.copy()
    if last is not None:
        e.make_compatible(last)
        pb.rotation_euler = e
    return e


def _spread(context, rig, sources, pb, key, to, read, write, may_move, also=()):
    limits = _limits(context)
    found = _keyed(rig, set(sources) | {pb.name}, limits)
    if not found:
        return 0
    if limits is not None:
        for f in limits:
            found.setdefault(float(f), {"BEZIER"})
    frames = sorted(found)
    P = rig.pose.bones
    wm = context.window_manager
    wm.progress_begin(0, 2 * len(frames))
    try:
        with _light(context, len(frames)):
            kept = []
            for i, f in enumerate(frames):
                _go(context, f)
                kept.append(read())
                wm.progress_update(i)
            if limits is not None:
                _hold_outside(context, rig, [n for n in may_move if n in P], limits)
            if key is not None:
                _set_prop(rig, pb, key, to, limits)
            for k, v in also:
                _set_prop(rig, pb, k, v, limits)
            last = {}
            for i, (f, state) in enumerate(zip(frames, kept)):
                _go(context, f)
                for n in write(state):
                    if n not in P:
                        continue
                    last[n] = _smooth(P[n], last.get(n))
                    snap.key_bone(P[n], f)
                    how = found[f]
                    held = limits is not None and f == limits[1]
                    if held or len(how) == 1:
                        for _, k in snap.keys_at(rig, n, f):
                            k.interpolation = "CONSTANT" if held else next(iter(how))
                wm.progress_update(len(frames) + i)
    finally:
        wm.progress_end()
    rig.update_tag()
    context.view_layer.update()
    return len(frames)


def _limb_sources(rig, lb):
    side = lb.label[-1]
    spine = [pb.name for pb in rig.pose.bones if pb.name.startswith("spine_fk")]
    return lb.fk + [lb.ik, lb.ik_base, lb.pole, lb.props_bone, "shoulder." + side] + lb.resets + [c for c, _ in lb.extra_ik] + list(BASE) + spine


def limb(context, rig, lb, to):
    pb = rig.pose.bones[lb.props_bone]
    live = snap.can_follow(rig, lb)

    def write(poses):
        if to == "IK":
            return snap.snap_ik_to_fk(context, rig, lb, poses) + snap.rest_fk(context, rig, lb)
        return snap.snap_fk_to_ik(context, rig, lb, poses)

    ik = lb.resets + [lb.ik, lb.pole, lb.ik_base] + [c for c, _ in lb.extra_ik] + (lb.fk if live else [])
    return _spread(context, rig, _limb_sources(rig, lb), pb, "IK_FK", 0.0 if to == "IK" else 1.0,
                   lambda: snap.org_poses(rig, lb) if to == "IK" else snap.fk_goal(rig, lb), write, ik if to == "IK" else lb.fk,
                   ((snap.FOLLOW, 1.0 if to == "IK" else 0.0),) if live else ())


def _used(rig, name):
    pb = rig.pose.bones.get(name)
    if pb is None:
        return False
    b = pb.matrix_basis
    spun = any(abs(b[i][j] - (i == j)) > 1e-5 for i in range(3) for j in range(3))
    return spun or ("_pivot" not in name and b.translation.length > 1e-6) or bool(_keyed(rig, [name], None))


def _all_at_once(context, rig, sources, pb, key, to, read, write, may_move):
    if _spread(context, rig, sources, pb, key, to, read, write, may_move):
        return
    state = read()
    if key is not None:
        _set_prop(rig, pb, key, to, None)
    write(state)
    rig.update_tag()
    context.view_layer.update()


def let_go(context, rig, names, toe_roll=False):
    P, B = rig.pose.bones, rig.data.bones
    body, out = "torso_pivot", "MCH-torso_pivot"
    kept = [n for n in ("neck", "head", "face_eyes") if n in P]
    if body in names and _used(rig, body) and out in P:
        top = P[body].parent.name

        def write_torso(state):
            m, held = state
            snap._clear(P[body], False)
            context.view_layer.update()
            P[top].matrix = m @ B[out].matrix_local.inverted() @ B[top].matrix_local
            context.view_layer.update()
            for n, x in zip(kept, held):
                P[n].matrix = x
                context.view_layer.update()
            return [body, top] + kept

        _all_at_once(context, rig, ["torso", top, body] + kept, P["torso"], None, None,
                     lambda: (P[out].matrix.copy(), [P[n].matrix.copy() for n in kept]), write_torso, [])
    chain = [n for n in snap.TORSO_OFFSETS if n in P and n in names]
    if any(_used(rig, n) for n in chain):

        def write_offsets(m):
            for n in chain:
                snap._clear(P[n])
            context.view_layer.update()
            P["torso"].matrix = m
            context.view_layer.update()
            return ["torso"] + chain

        _all_at_once(context, rig, ["torso"] + chain, P["torso"], None, None, lambda: P[chain[-1]].matrix.copy(), write_offsets, [])
    for lb in snap.limbs(rig):
        pr = P[lb.props_bone]
        if pr["IK_FK"] >= 1.0 and not keyed(rig, pr, "IK_FK"):
            continue
        heel = next((P[n] for n in lb.resets if n in P and "Toe_Roll" in P[n].keys()), None) if toe_roll else None
        rolls = heel is not None and (heel["Toe_Roll"] > 0.0 or keyed(rig, heel, "Toe_Roll")) and _used(rig, heel.name)
        if not rolls and not any(_used(rig, n) for n in lb.resets if n[:-2] in names):
            continue
        _all_at_once(context, rig, _limb_sources(rig, lb), heel if rolls else pr, "Toe_Roll" if rolls else None, 0.0 if rolls else None,
                     lambda lb=lb: snap.org_poses(rig, lb), lambda poses, lb=lb: snap.snap_ik_to_fk(context, rig, lb, poses), [])


def pole(context, rig, lb, on):
    pb = rig.pose.bones[lb.props_bone]

    def write(poses):
        snap.match_bend(context, rig, lb, poses)
        return [lb.pole if on else lb.ik_base]

    return _spread(context, rig, _limb_sources(rig, lb), pb, "pole_vector", on,
                   lambda: snap.bend_poses(rig, lb), write, [lb.pole, lb.ik_base])


def parent(context, rig, pb, key, to, ctrl):
    locked = all(ctrl.lock_rotation)

    def read():
        return ctrl.matrix.copy(), getattr(ctrl, ROTATIONS.get(ctrl.rotation_mode, "rotation_euler"))[:], ctrl.scale.copy()

    def write(state):
        ctrl.matrix = state[0]
        if locked:
            setattr(ctrl, ROTATIONS.get(ctrl.rotation_mode, "rotation_euler"), state[1])
            ctrl.scale = state[2]
        context.view_layer.update()
        return [ctrl.name]

    spine = [b.name for b in rig.pose.bones if b.name.startswith("spine_fk")]
    side = ctrl.name[-2:]
    others = [b.name for b in rig.pose.bones if b.name.startswith(("shoulder", "hand_ik", "foot_ik", "head", "neck", "hand_fk", "upper_arm_fk",
                                                                   "forearm_fk", "hand2_ik", "hand2_fk", "upper_arm2_fk", "forearm2_fk", "thigh_fk", "shin_fk", "foot_fk")) and b.name.endswith((side, "head", "neck"))]
    return _spread(context, rig, [ctrl.name] + list(BASE) + spine + others, pb, key, to, read, write, [ctrl.name])


def finger(context, rig, f, side, pb, on, read, write, controls):
    return _spread(context, rig, controls + [pb.name, snap.finger_bone(f, 1, side, "_master")], pb, "FK_IK", 1.0 if on else 0.0,
                   read, write, [pb.name] if on else controls)
