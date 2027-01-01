import json

import bpy
from bpy_extras import anim_utils

from .. import core
from . import bodies as bodies_mod
from . import body
from . import face
from . import face_looks
from . import frames
from . import merge
from . import offsets
from . import parts
from . import settings
from . import snap
from . import util

LIVE = ("stretch", "poles", "face_look")
PIVOTS = {"pivots": ("torso_pivot", "hand_ik_pivot", "hand2_ik_pivot", "foot_ik_pivot"), "wrist_pivot": ("hand_ik_wrist", "hand2_ik_wrist"),
          "offsets": snap.TORSO_OFFSETS + ("hand_ik_offset", "hand2_ik_offset")}
KEY_BUILT = body.KEY_BUILT
OBJECT_ATTRS = ("rotation_mode", "location", "rotation_euler", "rotation_quaternion", "rotation_axis_angle", "scale", "delta_location",
                "delta_rotation_euler", "delta_rotation_quaternion", "delta_scale", "lock_location", "lock_rotation", "lock_scale",
                "hide_render", "hide_viewport", "hide_select", "show_in_front", "show_name", "show_axis", "display_type", "color", "pass_index")
DATA_ATTRS = ("display_type", "show_names", "show_axes", "show_bone_custom_shapes", "show_bone_colors", "pose_position",
              "relation_line_position", "axes_position")
LIMB_SCALE_BUILD = 4
LOOSE_FK_BUILD = 8
BONE_ATTRS = ("rotation_mode", "location", "rotation_quaternion", "rotation_euler", "rotation_axis_angle", "scale", "lock_location", "lock_rotation",
              "lock_rotation_w", "lock_rotations_4d", "lock_scale", "custom_shape_scale_xyz", "custom_shape_translation",
              "custom_shape_rotation_euler", "ik_stretch")
NO_COPY = {"rna_type", "name", "type", "active", "select", "is_active", "action", "strips", "fcurves", "modifiers"}


def current(col, rig):
    rigs = body.rigs_of(col)
    raw = rig.get(body.KEY_OPTS) or next((r[body.KEY_OPTS] for r in rigs if r.get(body.KEY_OPTS)), "{}")
    opts = body.options(json.loads(raw))
    limbs = snap.limbs(rig)
    opts["tweaks"] = bool(merge.tweak_parts(rig))
    opts["face"] = face.present(rig)
    opts["face_look"] = face_looks.current(rig)
    opts["offsets"] = offsets.present(rig)
    opts["stretch"] = any(snap.can_stretch(rig, lb) for lb in limbs)
    opts["poles"] = any(rig.pose.bones[lb.props_bone].get("pole_vector") for lb in limbs)
    return opts


def offered(col, rig):
    opts = current(col, rig)
    if (_built(rig) or {}).get("build", 1) < LOOSE_FK_BUILD:
        opts["offsets"] = True
    return opts


def why_not(context, col, rig):
    if "rigify" not in context.preferences.addons:
        return "Turn on Rigify first (it comes with Blender)"
    if rig is None:
        return "This model has no rig"
    if body.is_old(rig):
        return "Made with an older version: Revert, then rig again"
    if merge.source(col) is None:
        return "The original armature is missing, so this rig cannot be edited"
    lc = util.layer_collection(context, col)
    if lc is None or not lc.is_visible:
        return "Show the model first"
    if rig.animation_data is not None and rig.animation_data.use_tweak_mode:
        return "Leave tweak mode in the NLA editor first (Tab)"
    return None


def _plain_copy(src, dst, names):
    for a in names:
        if hasattr(src, a) and hasattr(dst, a):
            v = getattr(src, a)
            setattr(dst, a, v.copy() if hasattr(v, "copy") else v)


def _built(rig):
    raw = rig.data.get(KEY_BUILT)
    return json.loads(raw) if raw else None


def _object_state(old, new):
    keep = {body.KEY_OPTS, body.KEY_OF, body.KEY_BODY, body.KEY_NAME}
    for k in [k for k in new.keys() if k not in old.keys() and k not in keep]:
        del new[k]
    for k in old.keys():
        if k not in keep:
            new[k] = old[k]
    if hasattr(old, "bl_system_properties_get"):
        a = old.bl_system_properties_get()
        if a is not None:
            merge.fill(new.bl_system_properties_get(do_create=True), a)
    new.parent = old.parent
    new.parent_type = old.parent_type
    new.parent_bone = old.parent_bone
    new.matrix_parent_inverse = old.matrix_parent_inverse.copy()
    _plain_copy(old, new, OBJECT_ATTRS)
    _plain_copy(old.data, new.data, DATA_ATTRS)
    for c in list(new.constraints):
        new.constraints.remove(c)
    for c in old.constraints:
        merge.carry_constraint(c, new)


def _bone_props(old, new, built):
    known = None if built is None else {n: set(ks) for n, ks in built["props"].items()}
    for k in old.keys():
        if k in new.keys():
            names = settings.raw_choices(old, k)
            if names:
                there, i = settings.raw_choices(new, k), int(old[k])
                if 0 <= i < len(names) and names[i] in there:
                    new[k] = there.index(names[i])
                continue
        elif known is None or k in known.get(old.name, ()):
            continue
        v = merge.plain(old[k])
        if isinstance(v, (int, float, str, bool, list)):
            new[k] = v


def _layers(old, new, built):
    known = None if built is None else set(built["colls"])
    there = new.data.collections_all
    before = {c.name: c.is_visible for c in old.data.collections_all}
    for names, source in ((parts.LAYERS, parts.LOOSE), ((merge.TORSO_FK,), "Torso (Tweak)")) + face.LAYERS_WAS:
        for n in names:
            if n in there and n not in before and source in before:
                there[n].is_visible = before[source]
    for c in old.data.collections_all:
        if c.name in there:
            there[c.name].is_visible = c.is_visible
            there[c.name].is_solo = c.is_solo and c.name not in merge.HIDDEN
        elif known is not None and c.name not in known:
            n = new.data.collections.new(c.name)
            for b in c.bones:
                if b.name in new.data.bones:
                    n.assign(new.data.bones[b.name])
            n.is_visible = c.is_visible


def _turned(a, b):
    c = a.bone.matrix_local.to_3x3().normalized().inverted() @ b.bone.matrix_local.to_3x3().normalized()
    return c.to_4x4() if c.to_quaternion().angle > 1e-3 else None


def _actions(rig):
    def walk(strips):
        for s in strips:
            if s.action is not None:
                yield s.action, s.action_slot
            yield from walk(s.strips)

    ad = rig.animation_data
    if ad is None:
        return
    if ad.action is not None:
        yield ad.action, ad.action_slot
    for t in ad.nla_tracks:
        yield from walk(t.strips)


def _curves(rig, names):
    heads = tuple('pose.bones["%s"]' % bpy.utils.escape_identifier(n) for n in names)
    for action, slot in _actions(rig):
        bag = anim_utils.action_get_channelbag_for_slot(action, slot) if slot is not None else None
        for fc in bag.fcurves if bag is not None else ():
            if fc.data_path.startswith(heads):
                yield fc


def _face_pose(rig, by):
    for (n, prop, i), k in by.items():
        spot = getattr(rig.pose.bones[n], prop)
        spot[i] = face.remap(spot[i], k)


def _plays(ob):
    def walk(strips):
        for s in strips:
            if s.action is not None:
                yield s
            yield from walk(s.strips)

    ad = ob.animation_data
    if ad is None:
        return
    if ad.action is not None:
        yield ad
    for t in ad.nla_tracks:
        yield from walk(t.strips)


def _own_action(holder, fresh):
    old, slot = holder.action, holder.action_slot
    span = [(k, getattr(holder, k)) for k in ("action_frame_start", "action_frame_end", "frame_start", "frame_end") if hasattr(holder, k)]
    if old not in fresh:
        fresh[old] = old.copy()
    holder.action = fresh[old]
    holder.action_slot = next(s for s in fresh[old].slots if s.handle == slot.handle)
    for k, v in span:
        setattr(holder, k, v)


def _face_keys(rig, old, name, by):
    paths = {('pose.bones["%s"].%s' % (bpy.utils.escape_identifier(n), prop), i): k for (n, prop, i), k in by.items()}

    def curves(action, slot):
        bag = anim_utils.action_get_channelbag_for_slot(action, slot)
        return [fc for fc in (bag.fcurves if bag is not None else ()) if (fc.data_path, fc.array_index) in paths]

    pair = lambda h: (h.action, h.action_slot.handle)
    busy = {pair(h) for o in bpy.data.objects if o not in (rig, old) for h in _plays(o) if h.action_slot is not None}
    fresh, todo = {}, {}
    for h in list(_plays(rig)):
        if h.action_slot is None or not curves(h.action, h.action_slot):
            continue
        if pair(h) in busy or not h.action.is_editable:
            _own_action(h, fresh)
        todo[pair(h)] = h.action, h.action_slot
    for action in bpy.data.actions:
        for slot in action.slots if action.is_editable else ():
            if slot.identifier == "OB" + name and (action, slot.handle) not in busy and action not in fresh.values():
                todo.setdefault((action, slot.handle), (action, slot))
    for action, slot in todo.values():
        for fc in curves(action, slot):
            k = paths[fc.data_path, fc.array_index]
            for p in fc.keyframe_points:
                p.co.y, p.handle_left.y, p.handle_right.y = (face.remap(v, k) for v in (p.co.y, p.handle_left.y, p.handle_right.y))
            fc.update()


def _still(rig, names):
    for fc in _curves(rig, names):
        if fc.data_path.endswith(".location"):
            for k in fc.keyframe_points:
                k.co.y = k.handle_left.y = k.handle_right.y = 0.0
            fc.update()


def _fresh_fk(old, new):
    P = old.pose.bones
    for lb in snap.limbs(new):
        pr = P.get(lb.props_bone)
        names = [n for n in lb.fk if n in P]
        used = pr is None or pr.get("IK_FK", 0.0) > 0.0 or any(True for _ in _curves(old, names))
        used = used or any(fc.data_path.endswith('["IK_FK"]') for fc in _curves(old, [lb.props_bone]))
        used = used or any(abs(P[n].matrix_basis[i][j] - (i == j)) > 1e-5 for n in names for i in range(3) for j in range(4))
        new.pose.bones[lb.props_bone][snap.FOLLOW] = 0.0 if used else 1.0


def _pose_state(old, new, game):
    built = _built(old)
    was = (built or {}).get("build", 1)
    older = was < LIMB_SCALE_BUILD
    free = {lb.props_bone: tuple(new.pose.bones[lb.props_bone].lock_scale) for lb in snap.limbs(new)} if older else {}
    loose = [n for lb in snap.limbs(new) for n in lb.fk[:3] if n in old.pose.bones] if was < LOOSE_FK_BUILD else []
    stuck = [n for n in loose if old.data.bones[n].use_connect]
    for a in old.pose.bones:
        b = new.pose.bones.get(a.name)
        if b is None:
            continue
        _plain_copy(a, b, BONE_ATTRS)
        c = _turned(a, b)
        if c is not None:
            b.matrix_basis = c.inverted() @ a.matrix_basis @ c
        _bone_props(a, b, built)
        if a.name not in game and a.custom_shape is None and not a.name.startswith("face_"):
            continue
        there = {c.name for c in b.constraints}
        made = set((built or {"cons": {}})["cons"].get(a.name, ()))
        for c in a.constraints:
            if not c.name.startswith(body.CON) and c.name not in there and c.name not in made:
                merge.carry_constraint(c, b)
    for lb in snap.limbs(new):
        for n in (lb.ik_base, lb.ik_mid):
            new.pose.bones[n].ik_stretch = 0.0
    for n, locks in free.items():
        new.pose.bones[n].lock_scale = locks
    for n in loose:
        new.pose.bones[n].lock_location = (False, False, False)
    for n in stuck:
        new.pose.bones[n].location = (0.0, 0.0, 0.0)
    if stuck:
        _still(old, stuck)
    if was < LOOSE_FK_BUILD:
        _fresh_fk(old, new)
    _layers(old, new, built)


def _copy_rna(src, dst):
    for p in src.bl_rna.properties:
        if p.identifier in NO_COPY or p.is_readonly or p.type in {"POINTER", "COLLECTION"}:
            continue
        try:
            setattr(dst, p.identifier, getattr(src, p.identifier))
        except (AttributeError, TypeError, ValueError):
            continue


def _strips(strips):
    return [(s.name, s.type, s.frame_start, s.frame_end, s.action, len(s.fcurves), _strips(s.strips)) for s in strips]


def _tracks(ob):
    return [(t.name, _strips(t.strips)) for t in ob.animation_data.nla_tracks]


def _copy_animation(context, src, dst):
    vl = context.view_layer
    for o in list(context.selected_objects):
        o.select_set(False)
    dst.select_set(True)
    vl.objects.active = src
    with context.temp_override(active_object=src, object=src):
        bpy.ops.object.make_links_data(type="ANIMATION")


def _carry_tracks(context, old, new):
    carrier, own = (bpy.data.objects.new("HJT Anim", None) for _ in range(2))
    shown = {k: getattr(new, k) for k in ("hide_viewport", "hide_select")}
    eye = new.hide_get()
    try:
        for o in (carrier, own):
            context.scene.collection.objects.link(o)
        kept = own.animation_data_create().drivers
        for fc in new.animation_data.drivers:
            kept.from_existing(src_driver=fc)
        new.hide_viewport = new.hide_select = False
        new.hide_set(False)
        context.view_layer.update()
        _copy_animation(context, old, carrier)
        _copy_animation(context, carrier, new)
        drivers = new.animation_data.drivers
        for fc in list(drivers):
            drivers.remove(fc)
        for fc in kept:
            back = drivers.from_existing(src_driver=fc)
            back.is_valid = back.driver.is_valid = True
    finally:
        for o in (carrier, own):
            bpy.data.objects.remove(o)
        for k, v in shown.items():
            setattr(new, k, v)
        new.hide_set(eye)
    if _tracks(old) != _tracks(new):
        raise body.RigError("The NLA tracks could not be carried over, so the rig was left as it was")


def _motion(context, old, new):
    a = old.animation_data
    if a is None:
        return
    b = new.animation_data or new.animation_data_create()
    if a.nla_tracks:
        _carry_tracks(context, old, new)
        b = new.animation_data
    have = {(fc.data_path, fc.array_index) for fc in b.drivers}
    for fc in a.drivers:
        if (fc.data_path, fc.array_index) in have:
            continue
        try:
            new.path_resolve(fc.data_path)
        except ValueError:
            continue
        b.drivers.from_existing(src_driver=fc)
    if a.nla_tracks:
        return
    for t in list(b.nla_tracks):
        b.nla_tracks.remove(t)
    b.action = a.action
    if a.action is not None and a.action_slot is not None:
        b.action_slot = a.action_slot
    _copy_rna(a, b)


def _alive(old, new, name, game, last):
    b = old.data.bones.get(name)
    while b is not None and b.name not in new.data.bones:
        b = b.parent
    return b.name if b is not None else merge.nearest(game, old.data.bones.get(name), last)


def _swap(col, old, new):
    lost = {n for n in old.data.bones.keys() if n not in new.data.bones}
    aims = merge.aimed_at([old])
    game = [b for b in merge.source(col).data.bones if b.name in new.data.bones]
    last = bodies_mod.rig_data(col.get("gs_game")).LAST_CHOICE
    away = {n: _alive(old, new, n, game, last) for n in lost}
    held = [(o, o.matrix_world.copy(), away[o.parent_bone]) for o in old.children if o.parent_type == "BONE" and o.parent_bone in lost]
    util.take_over(old, new)
    merge.reaim(aims, new, lambda rig, bone: away[bone])
    for o, mw, bone in held:
        o.parent_type = "BONE" if bone else "OBJECT"
        o.parent_bone = bone
        o.matrix_world = mw


def rebuild(context, col, rig, opts):
    arm = merge.source(col)
    rd = bodies_mod.rig_data(col.get("gs_game"))
    found = bodies_mod.complete(bodies_mod.find_bodies(arm, rd))
    i = next((i for i, b in enumerate(found) if b.tag == rig.get(body.KEY_BODY)), None)
    if i is None:
        raise body.RigError("This character was not found in the original armature")
    b = found[i]
    b.name = rig.get(body.KEY_NAME) or b.name
    names = body.split_bones(arm, found)[i]
    if not opts["fingers"]:
        body.drop_fingers(b)
    meshes = [o for o in core.part_meshes(col)
              if not bodies_mod.is_hull(o) and any(m.type == "ARMATURE" and m.object == rig for m in o.modifiers)]
    parts = [core.src_name(o) for o in meshes]
    wc = body.widgets(col)
    name, made, hidden, picked = rig.name, [], rig.hide_get(), rig.select_get()
    data_name, old_data = rig.data.name, rig.data
    shared_data = old_data.users > 1
    texts, spot = set(bpy.data.texts), util.outliner_spot(col, [rig])
    with util.kept_state(context):
        if wc is None:
            wc = util.link_new_collection(context, col, body.widgets_name(col))
            wc[body.KEY_COLL] = 1
        util.put_away(context, wc, False)
        rig.name = name + " Old"
        rig.data.name = data_name + " Old"
        try:
            new = body.build_one(context, col, arm, b, rd, wc, len(found) > 1, made, parts, names, opts, skin=rig, name=name, meshes=meshes)
            new[body.KEY_OPTS] = json.dumps(opts)
            _object_state(rig, new)
            _pose_state(rig, new, set(names))
            travel = face.moved(rig, new)
            _face_pose(new, travel)
            face.settle_eyes(new)
            _motion(context, rig, new)
            context.view_layer.update()
            _swap(col, rig, new)
            face.connect(col, new, rd)
            if travel:
                _face_keys(new, rig, name, travel)
                context.scene.frame_set(context.scene.frame_current, subframe=context.scene.frame_subframe)
        except Exception as e:
            if context.view_layer.objects.active and context.view_layer.objects.active.mode != "OBJECT":
                bpy.ops.object.mode_set(mode="OBJECT")
            for x in made:
                util.take_over(x, rig)
            face.connect(col, rig, rd)
            body.drop_rigs(made)
            body.drop_metarigs(col)
            rig.name = name
            rig.data.name = data_name
            raise e if isinstance(e, body.RigError) else body.RigError(str(e)) from e
        finally:
            for t in set(bpy.data.texts) - texts:
                bpy.data.texts.remove(t)
            merge.drop_unused_widgets(wc, body.rigs_of(col))
            util.put_away(context, wc)
        body.drop_rigs([rig])
        merge.drop_unused_widgets(wc, body.rigs_of(col))
        new.name = name
        if shared_data:
            old_data.name = data_name
        else:
            new.data.name = data_name
        merge.note_children(col, body.rigs_of(col))
        util.outliner_place(col, spot, [new])
    if hidden and new.name in context.view_layer.objects:
        new.hide_set(True)
    elif picked and new.name in context.view_layer.objects:
        new.select_set(True)
    return new


def _let_go(context, rig, now, want):
    with frames.every_key(context):
        if now["finger_ik"] and want["fingers"] and not want["finger_ik"]:
            for side, _ in settings.SIDES:
                settings.switch_fingers(context, rig, side, False, True)
        gone = [n for k, names in PIVOTS.items() if now[k] and not want[k] for n in names]
        roll = now["toe_roll"] and not want["toe_roll"]
        if gone or roll:
            frames.let_go(context, rig, gone, roll)


def apply(context, col, rig, given):
    why = why_not(context, col, rig)
    if why:
        raise body.RigError(why)
    util.listed_once(rig)
    body.claim(col)
    own = {r.name: current(col, r) for r in body.rigs_of(col) if not r.get(body.KEY_OPTS)}
    for n, o in own.items():
        bpy.data.objects[n][body.KEY_OPTS] = json.dumps(o)
    wc = body.widgets(col)
    if wc is not None:
        util.put_away(context, wc)
    now, want = current(col, rig), body.options(given)
    changed = [k for k in body.OPTIONS if now[k] != want[k]]
    outdated = (_built(rig) or {}).get("build", 1) != body.BUILD
    if outdated or any(k not in LIVE for k in changed):
        name, away = rig.name, body.KEY_WAS in rig.keys()
        if away:
            body.show_body(context, col, rig, True)
        try:
            _let_go(context, rig, now, want)
            rig = rebuild(context, col, rig, want)
        finally:
            if away:
                body.show_body(context, col, bpy.data.objects[name], False)
    if "stretch" in changed:
        for lb in snap.limbs(rig):
            snap.set_stretch(rig, lb, want["stretch"])
    if "poles" in changed:
        with frames.every_key(context):
            for lb in snap.limbs(rig):
                if bool(rig.pose.bones[lb.props_bone]["pole_vector"]) != want["poles"] and not frames.pole(context, rig, lb, want["poles"]):
                    snap.set_pole(context, rig, lb, want["poles"], False)
    if "face_look" in changed and face_looks.current(rig) != want["face_look"]:
        face_looks.apply(rig, want["face_look"], body.widgets(col))
    if changed:
        rig[body.KEY_OPTS] = json.dumps(want)
        rig.update_tag()
        context.view_layer.update()
    return rig, changed or outdated
