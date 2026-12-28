import datetime
import os
import re

import addon_utils
import bpy
from mathutils import Matrix

from .. import logs
from . import bodies as bodies_mod
from . import body
from . import helpers
from . import merge
from . import offsets
from . import snap

MAX_LIST = 40


def _f(v):
    if isinstance(v, float):
        return "%.4g" % v
    if hasattr(v, "__len__") and not isinstance(v, str):
        return "(" + ", ".join(_f(x) for x in v) + ")"
    return str(v)


def _rigify_version():
    for m in addon_utils.modules(refresh=False):
        if m.__name__.rsplit(".", 1)[-1] == "rigify":
            v = addon_utils.module_bl_info(m).get("version")
            return ".".join(str(x) for x in v) if v else "?"
    return "?"


def _curves(obj):
    ad = obj.animation_data
    act = ad.action if ad else None
    out = []
    if act is None:
        return act, out
    for layer in getattr(act, "layers", ()):
        for strip in layer.strips:
            for bag in strip.channelbags:
                out += list(bag.fcurves)
    if not out:
        out = list(getattr(act, "fcurves", ()) or ())
    return act, out


def _moved(pb):
    rot = {"QUATERNION": pb.rotation_quaternion, "AXIS_ANGLE": pb.rotation_axis_angle}.get(pb.rotation_mode, pb.rotation_euler)
    rest = {"QUATERNION": (1, 0, 0, 0), "AXIS_ANGLE": (0, 0, 1, 0)}.get(pb.rotation_mode, (0, 0, 0))
    off = any(abs(a) > 1e-5 for a in pb.location) or any(abs(a - b) > 1e-5 for a, b in zip(rot, rest)) or \
        any(abs(a - 1) > 1e-5 for a in pb.scale)
    return off


def _model(context, col, add, warn):
    add("== Model ==")
    add("Collection: %s | game: %s" % (col.name, col.get("gs_game", "?")))
    kept = merge.source(col)
    arm = kept or body.game_armature(col)
    if arm is None:
        add("Game armature: NONE")
        warn.append("The model has no game armature")
        return None
    add("Game armature: %s | bones %d | %s" % (arm.name, len(arm.data.bones), "stored, replaced by the rig" if kept else "in the scene"))
    rd = bodies_mod.rig_data(col.get("gs_game"))
    if rd is None:
        add("Rig data for this game: NONE")
        warn.append("This game has no rig data")
        return arm
    found = bodies_mod.find_bodies(arm, rd)
    add("Bodies found: %d (complete %d)" % (len(found), len(bodies_mod.complete(found))))
    for b in found:
        add("  %s  mapped bones %d  missing %s" % (b.tag, len(b.bones), ", ".join(b.missing) or "-"))
        if b.missing:
            warn.append("Body %s is missing bones: %s" % (b.tag, ", ".join(b.missing[:6])))
    root = rd.ROOT_BONE
    if root:
        add("Root bone: %s (%s)" % (root, "found" if root in arm.data.bones else "MISSING"))
    msg = bodies_mod.foreign_rig(arm)
    if msg:
        add("Foreign rig: %s" % msg)
        warn.append(msg)
    add("")
    return arm


def _game_side(rig, add, warn):
    bones = rig.data.bones
    held, bad, fixes = [], [], 0
    for pb in rig.pose.bones:
        for c in pb.constraints:
            if c.name == body.CON:
                held.append(pb.name)
                if not c.is_valid or c.subtarget not in bones:
                    bad.append(pb.name)
            elif c.name.startswith(helpers.PREFIX):
                fixes += 1
    direct = [b.name for b in bones if b.use_deform and b.parent and b.parent.name.startswith(("ORG-", "DEF-"))]
    add("  Skeleton bones: %d | moved by the controls: %d (%d of them by a constraint)" % (
        sum(1 for b in bones if b.use_deform), len(direct) + len(held), len(held)))
    add("  Joint fix constraints: %d" % fixes)
    if bad:
        warn.append("%s: %d skeleton bones have a broken rig constraint (%s)" % (rig.name, len(bad), ", ".join(bad[:4])))


def _rig(context, col, arm, rig, picked, add, warn):
    add("== Rig: %s ==" % rig.name)
    add("Body: %s | name: %s | picked: %s | hidden: %s | options: %s" % (
        rig.get(body.KEY_BODY, "-"), rig.get(body.KEY_NAME, "-"), rig == picked, body.is_hidden(rig), rig.get(body.KEY_OPTS, "-")))
    add("Parent: %s (%s) | identity transform: %s | in front: %s | rig_id: %s" % (
        rig.parent.name if rig.parent else "-", rig.parent_type, rig.matrix_basis == Matrix.Identity(4),
        rig.show_in_front, rig.data.get("rig_id", "-")))
    if body.is_old(rig):
        warn.append("%s was made with an older version: Revert, then rig again" % rig.name)
    add("Collections: %s" % ", ".join(c.name for c in rig.users_collection))
    add("Bones: %d | pose position: %s | display: %s" % (len(rig.data.bones), rig.data.pose_position, rig.data.display_type))
    add("")
    add("  Bone collections:")
    for bc in rig.data.collections_all:
        add("    %-24s bones %3d  visible %s%s" % (bc.name, len(bc.bones), bc.is_visible, "  starred" if bc.is_solo else ""))
    add("  Offset controls: %s" % ("yes" if offsets.present(rig) else "no"))
    add("")
    add("  IK / FK:")
    limbs = snap.limbs(rig)
    if not limbs:
        add("    no IK/FK limbs found")
        warn.append("%s has no IK/FK limbs" % rig.name)
    act, fcs = _curves(rig)
    keyed = {f.data_path for f in fcs}
    for lb in limbs:
        pb = rig.pose.bones[lb.props_bone]
        path = 'pose.bones["%s"]["IK_FK"]' % lb.props_bone
        keys = next((len(f.keyframe_points) for f in fcs if f.data_path == path), 0)
        extra = ["%s=%s" % (k, _f(pb[k])) for k in sorted(pb.keys()) if k != "IK_FK" and isinstance(pb[k], (int, float))]
        add("    %-6s IK_FK %s  keys %d  %s" % (lb.label, _f(pb.get("IK_FK", 0.0)), keys, " ".join(extra)))
        add("           FK %s | IK %s | IK base %s | pole %s" % (", ".join(lb.fk), lb.ik, lb.ik_base,
                                                                  lb.pole if lb.pole in rig.pose.bones else "-"))
    add("")
    P = rig.pose.bones
    ctrls = [pb for pb in P if not pb.name.startswith(("ORG-", "MCH-", "DEF-", body.HELPER))]
    moved = [pb.name for pb in ctrls if _moved(pb)]
    no_shape = [pb.name for pb in ctrls if pb.custom_shape is None and pb.bone.collections and
                any(c.name not in ("ORG", "MCH", "DEF") for c in pb.bone.collections)]
    add("  Controls: %d | off rest pose: %d | without a widget: %d" % (len(ctrls), len(moved), len(no_shape)))
    if moved:
        add("    off rest: %s%s" % (", ".join(moved[:MAX_LIST]), " ..." if len(moved) > MAX_LIST else ""))
    if no_shape:
        add("    no widget: %s%s" % (", ".join(no_shape[:MAX_LIST]), " ..." if len(no_shape) > MAX_LIST else ""))
    modes = {}
    for pb in ctrls:
        modes[pb.rotation_mode] = modes.get(pb.rotation_mode, 0) + 1
    add("    rotation modes: %s" % ", ".join("%s %d" % kv for kv in sorted(modes.items())))
    cons, invalid = {}, []
    for pb in P:
        for c in pb.constraints:
            cons[c.type] = cons.get(c.type, 0) + 1
            if not c.is_valid and not c.mute:
                invalid.append("%s/%s" % (pb.name, c.name))
    add("  Rig constraints: %s" % (", ".join("%s %d" % kv for kv in sorted(cons.items())) or "-"))
    if invalid:
        add("    invalid: %s" % ", ".join(invalid[:MAX_LIST]))
        warn.append("%s has %d invalid constraints (%s)" % (rig.name, len(invalid), ", ".join(invalid[:3])))
    add("")
    add("  Animation:")
    ad = rig.animation_data
    add("    action: %s | slot: %s | fcurves %d | keyed bones %d" % (
        act.name if act else "-", getattr(getattr(ad, "action_slot", None), "name_display", "-") if ad else "-", len(fcs),
        len({re.sub(r'"\]\..*$', "", p) for p in keyed if p.startswith("pose.bones")})))
    if fcs:
        frames = [k.co[0] for f in fcs for k in f.keyframe_points]
        if frames:
            add("    keyframes from %s to %s" % (_f(min(frames)), _f(max(frames))))
    add("    drivers %d | NLA tracks %d" % (len(ad.drivers) if ad else 0, len(ad.nla_tracks) if ad else 0))
    bad_drv = [d.data_path for d in (ad.drivers if ad else ()) if not d.driver.is_valid]
    if bad_drv:
        add("    broken drivers: %s" % ", ".join(bad_drv[:MAX_LIST]))
        warn.append("%s has %d broken drivers" % (rig.name, len(bad_drv)))
    add("")
    _game_side(rig, add, warn)
    add("")
    add("  Meshes moved by this rig:")
    try:
        parts = body.body_parts(col, rig)
    except Exception as e:
        parts = []
        add("    could not list them: %s" % e)
    for o in parts:
        src = bodies_mod.hull_sources(o)
        if src:
            add("    %s  (outline / back faces of %s)%s" % (o.name, ", ".join(sorted(src)),
                                                       "  hidden by rig" if body.KEY_WAS in o.keys() else ""))
            continue
        mods = [m for m in o.modifiers if m.type == "ARMATURE"]
        add("    %s  verts %d  armature %s%s%s" % (
            o.name, len(o.data.vertices) if o.type == "MESH" else 0, ", ".join(m.object.name if m.object else "NONE" for m in mods) or "-",
            "  hidden by rig" if body.KEY_WAS in o.keys() else "", "  hidden" if o.hide_get() or o.hide_render else ""))
        for m in mods:
            lost = [g.name for g in o.vertex_groups if m.object is not None and g.name not in m.object.data.bones]
            if lost:
                warn.append("%s has %d vertex groups without a bone (%s)" % (o.name, len(lost), ", ".join(lost[:3])))
    add("")


def build(context, col):
    lines, warn = [], []
    add = lines.append
    add("HJT_Shaders rig report  %s" % datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))
    add(logs.header())
    on = "rigify" in context.preferences.addons
    add("Rigify: %s (version %s)" % ("on" if on else "OFF", _rigify_version()))
    if not on:
        warn.append("Rigify is turned off")
    sc = context.scene
    ts = sc.tool_settings
    add("Scene: frame %d (%d-%d) | fps %s | auto keying %s | keying set %s | mode %s" % (
        sc.frame_current, sc.frame_start, sc.frame_end, _f(sc.render.fps / sc.render.fps_base), ts.use_keyframe_insert_auto,
        sc.keying_sets_all.active.bl_label if sc.keying_sets_all.active else "-", context.mode))
    if col is None:
        add("No model selected.")
        return "\n".join(lines), warn
    add("")
    arm = _model(context, col, add, warn)
    rigs = body.rigs_of(col)
    if not rigs:
        add("No rig on this model.")
        why = body.can_rig(col, context)
        add("Can rig: %s" % ("yes" if why is None else why))
        return "\n".join(lines), warn
    add("Rigs: %d | original stored: %s" % (len(rigs), merge.source(col) is not None))
    if merge.source(col) is None:
        warn.append("The original armature is not stored; Revert cannot bring it back")
    colls = body.rig_colls(col)
    for c in colls:
        lc = _layer(context.view_layer.layer_collection, c)
        add("  collection %s  objects %d%s" % (c.name, len(c.objects), "  excluded" if lc and lc.exclude else ""))
    left = [o.name for o in bpy.data.objects if o.type == "ARMATURE" and "metarig" in o.name and o.name.startswith(col.name)]
    if left:
        add("Leftover metarigs: %s" % ", ".join(left))
        warn.append("Leftover metarigs: %s" % ", ".join(left))
    texts = [t.name for t in bpy.data.texts if t.name.startswith("rig_ui")]
    if texts:
        add("Leftover Rigify UI scripts: %s" % ", ".join(texts))
        warn.append("Leftover Rigify UI scripts: %s" % ", ".join(texts))
    add("")
    picked = body.picked(col)
    for rig in rigs:
        _rig(context, col, arm, rig, picked, add, warn)
    return "\n".join(lines), warn


def _layer(lc, c):
    if lc.collection == c:
        return lc
    for k in lc.children:
        r = _layer(k, c)
        if r is not None:
            return r
    return None


class HJT_OT_rig_report(bpy.types.Operator):
    bl_idname = "hjt_shaders.rig_report"
    bl_label = "Rig Report"
    bl_description = ("Write a detailed report of this model's rig (bodies, IK/FK, layers, controls, constraints, "
                      "animation, game bones and meshes it moves) to the logs folder and copy it to the clipboard, "
                      "to share when asking for help. No personal or PC information is included")
    model: bpy.props.StringProperty(options={"SKIP_SAVE"})

    def execute(self, context):
        col = bpy.data.collections.get(self.model) if self.model else None
        text, warn = build(context, col)
        text = ("WARNINGS:\n" + "\n".join("  - " + w for w in warn) + "\n\n" if warn else "") + text
        text = logs.scrub(text)
        name = re.sub(r"[^A-Za-z0-9_-]+", "_", col.name if col else "none")[:40]
        path = os.path.join(logs.log_dir(), "rig_report_%s_%s.txt" % (name, datetime.datetime.now().strftime("%Y%m%d_%H%M%S")))
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        context.window_manager.clipboard = text
        self.report({"WARNING"} if warn else {"INFO"}, "Rig report saved and copied to the clipboard%s" % (
            " (%d warning%s)" % (len(warn), "" if len(warn) == 1 else "s") if warn else ""))
        return {"FINISHED"}


CLASSES = [HJT_OT_rig_report]
