import json
import math
import re

import bpy
from mathutils import Matrix, Vector

from .. import core
from . import bodies as bodies_mod
from . import face
from . import face_looks
from . import follow
from . import helpers
from . import merge
from . import metarig
from . import offsets
from . import settings
from . import snap
from . import util

CON = merge.CON
HELPER = merge.HELPER
KEY_OF = "hjt_rig_of"
KEY_BODIES = "hjt_rig_bodies"
KEY_BODY = "hjt_rig_body"
KEY_NAME = "hjt_rig_name"
KEY_PICK = "hjt_rig_pick"
KEY_WAS = "hjt_rig_was"
KEY_COLL = "hjt_rig_coll"
KEY_OPTS = "hjt_rig_options"
KEY_BUILT = "hjt_rig_built"
BUILD = 17
WIDGET = "WGT-"
RING = 48
OPTIONS = {"fingers": True, "finger_ik": True, "fixes": True, "tweaks": True, "stretch": False, "poles": False, "wrist_pivot": False, "toe_roll": False,
           "pivots": False, "offsets": True, "face": True, "face_look": face_looks.DEFAULT}


class RigError(Exception):
    pass


def options(given=None):
    out = dict(OPTIONS)
    out.update({k: type(OPTIONS[k])(v) for k, v in (given or {}).items() if k in OPTIONS})
    if out["face_look"] not in [k for k, _, _ in face_looks.LOOKS]:
        out["face_look"] = face_looks.DEFAULT
    out["finger_ik"] = out["finger_ik"] and out["fingers"]
    return out


def rig_name(col):
    return col.name + " Rig"


def widgets_name(col):
    return col.name + " Rig Widgets"


def widgets(col):
    kids = col.children_recursive
    return next((c for c in kids if c.name == widgets_name(col)), None) or next((c for c in kids if c.get(KEY_COLL)), None)


def body_rig_name(name):
    return name + " Rig"


def _in(col, o):
    return col.all_objects.get(o.name) == o


def _belongs(col, rig):
    tag = rig.get(KEY_OF)
    if not tag or tag == col.name:
        return bool(tag)
    home = bpy.data.collections.get(tag)
    if home is not None and _in(home, rig):
        return False
    return not any(c.get("gs_game") and _in(c, rig) for c in col.children_recursive)


def _plain_name(name):
    return re.sub(r"\.\d{3,}$", "", name)


def claim(col):
    rigs = _claim(col)
    for c in bpy.data.collections:
        if c != col and c.library is None and c.get("gs_game"):
            other = rigs_of(c)
            if other and face.astray(c.all_objects, other):
                _claim(c)
    return rigs


def _claim(col):
    rigs = rigs_of(col)
    for r in rigs:
        if r.get(KEY_OF) != col.name:
            r[KEY_OF] = col.name
        for k in list(col.keys()):
            v = col[k]
            if isinstance(v, str) and v != r.name and v not in col.all_objects and _plain_name(v) == _plain_name(r.name):
                col[k] = r.name
    arm = merge.source(col)
    if arm is not None and rigs:
        for x in [col] + rigs:
            if x.get(merge.KEY_SRC) != arm:
                x[merge.KEY_SRC] = arm
        for c in list(arm.users_collection):
            if c == col or c in col.children_recursive:
                c.objects.unlink(arm)
    if rigs and (merge.own_faces(col) or face.astray(col.all_objects, rigs)):
        rd = bodies_mod.rig_data(_game_id(col))
        for r in rigs:
            face.connect(col, r, rd)
    return rigs


def rigs_of(col):
    if col is None:
        return []
    out = [o for o in col.all_objects if o.type == "ARMATURE" and _belongs(col, o)]
    return sorted(out, key=lambda o: (o.get(KEY_BODY) or "", o.name))


def rig_of(col):
    rigs = rigs_of(col)
    return rigs[0] if rigs else None


def picked(col):
    rigs = rigs_of(col)
    if not rigs:
        return None
    tag = rigs[0].get(KEY_PICK)
    return next((r for r in rigs if r.get(KEY_BODY) == tag), rigs[0])


def rig_for(col, tag):
    return next((r for r in rigs_of(col) if r.get(KEY_BODY) == tag), None)


def game_armature(col):
    arms = [o for o in col.all_objects if o.type == "ARMATURE" and not o.get(KEY_OF) and "metarig" not in o.name]
    return max(arms, key=lambda a: len(a.data.bones), default=None)


def is_old(rig):
    p = rig.parent if rig is not None else None
    if p is None or p.type != "ARMATURE" or p.get(KEY_OF):
        return False
    if rig.data.get(KEY_BUILT) or merge.KEY_SRC in rig.keys():
        return False
    return not any(c.get(merge.KEY_SRC) is not None and _in(c, rig) for c in bpy.data.collections)


def has_rig(col):
    return bool(rigs_of(col)) or merge.source(col) is not None


def _game_id(col):
    return col.get("gs_game") if col else None


def _bodies(col, arm):
    rd = bodies_mod.rig_data(_game_id(col))
    if rd is None or arm is None:
        return rd, []
    return rd, bodies_mod.complete(bodies_mod.find_bodies(arm, rd))


def body_parts(col, rig):
    skin = rig.parent if is_old(rig) else rig
    meshes = [o for o in core.part_meshes(col) if any(m.type == "ARMATURE" and m.object == skin for m in o.modifiers)]
    keep = {o.name for o in meshes}
    hulls = [o for o in col.all_objects if o.type == "MESH" and o.name not in keep and bodies_mod.hull_sources(o) & keep]
    return meshes + hulls


def is_hidden(rig):
    return KEY_WAS in rig.keys() or rig.hide_viewport or rig.hide_get()


def _put_back(vl, o):
    was = o[KEY_WAS].to_dict()
    del o[KEY_WAS]
    o.hide_viewport = bool(was.get("viewport", 0))
    if o.name in vl.objects:
        o.hide_set(bool(was["eye"]))
    o.hide_render = bool(was["render"])


def put_all_back(vl, col, tag=None):
    for o in [o for o in col.all_objects if KEY_WAS in o.keys()]:
        if tag is None or o[KEY_WAS]["body"] == tag:
            _put_back(vl, o)


def _follow_mesh(col, hulls):
    for o in hulls:
        src = [m for m in (col.all_objects.get(n) for n in bodies_mod.hull_sources(o)) if m is not None]
        if src:
            o.hide_viewport = all(m.hide_viewport for m in src)
            o.hide_render = all(m.hide_render for m in src)


def show_body(context, col, rig, show):
    vl = context.view_layer
    tag = rig.get(KEY_BODY)
    if show:
        made_hidden = [o for o in body_parts(col, rig) if KEY_WAS not in o.keys() and o.hide_viewport and bodies_mod.is_hull(o)]
        put_all_back(vl, col, tag)
        _follow_mesh(col, made_hidden)
        rig.hide_viewport = False
        if rig.name in vl.objects:
            rig.hide_set(False)
        return
    parts = body_parts(col, rig)
    act = vl.objects.active
    if act is not None and act.mode != "OBJECT" and (act == rig or act in parts):
        bpy.ops.object.mode_set(mode="OBJECT")
    for o in parts + [rig]:
        there = o.name in vl.objects
        if KEY_WAS not in o.keys():
            o[KEY_WAS] = {"body": tag, "eye": int(there and o.hide_get()), "render": int(o.hide_render), "viewport": int(o.hide_viewport)}
        if there:
            o.hide_set(True)
        o.hide_viewport = True
        o.hide_render = True


def can_rig(col, context=None):
    context = context or bpy.context
    if "rigify" not in context.preferences.addons:
        return "Turn on Rigify first (it comes with Blender)"
    if has_rig(col):
        return "This model already has a rig"
    if bodies_mod.rig_data(_game_id(col)) is None:
        return "This game has no rig support yet"
    arm = game_armature(col)
    if arm is None:
        return "This model has no armature"
    msg = bodies_mod.foreign_rig(arm)
    if msg:
        return msg
    rd = bodies_mod.rig_data(_game_id(col))
    found = bodies_mod.find_bodies(arm, rd)
    if not bodies_mod.complete(found):
        miss = found[0].missing[:6] if found else rd.REQUIRED[:6]
        return "No complete body found (missing: %s)" % ", ".join(miss)
    lc = util.layer_collection(context, col)
    if lc is None or not lc.is_visible:
        return "Show the model first"
    return None


def names(col):
    arm = game_armature(col)
    _, found = _bodies(col, arm)
    return [b.name for b in bodies_mod.name_bodies(col, arm, found)] if found else []


def _generate(context, meta):
    from rigify import generate
    vl = context.view_layer
    vl.objects.active = meta
    meta.select_set(True)
    try:
        generate.generate_rig(context, meta)
    except Exception as e:
        raise RigError("Rigify could not build the rig: %s" % (str(e).strip() or type(e).__name__))
    if vl.objects.active and vl.objects.active.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")


def _drop_script(rig, meta):
    txt = meta.data.rigify_rig_ui
    mods = set()
    if txt is not None:
        mods.add(txt.name)
        mods.add(txt.name.rsplit(".", 1)[0])
    rid = rig.data.get("rig_id")
    for base in (bpy.types.Panel, bpy.types.Operator, bpy.types.Menu, bpy.types.UIList, bpy.types.PropertyGroup):
        for cls in list(base.__subclasses__()):
            idn = getattr(cls, "bl_idname", "") or ""
            if getattr(cls, "__module__", None) in mods or (rid and idn.endswith(rid)):
                try:
                    bpy.utils.unregister_class(cls)
                except RuntimeError:
                    continue
    for t in (txt, meta.data.rigify_finalize_script):
        if t is not None and t.name in bpy.data.texts:
            bpy.data.texts.remove(t)
    meta.data.rigify_rig_ui = None
    meta.data.rigify_finalize_script = None


def _place_root(context, rig, arm, body):
    g = body.bones.get("spine")
    if g not in arm.data.bones or "root" not in rig.data.bones:
        return
    at = arm.data.bones[g].head_local
    with util.editing(context, rig):
        r = rig.data.edit_bones["root"]
        v = r.tail - r.head
        r.head.x, r.head.y = at.x, at.y
        r.tail = r.head + v


def _points_on(meshes, bone, space):
    out = []
    for o in meshes:
        g = o.vertex_groups.get(bone)
        if g is None:
            continue
        k, mw = g.index, space @ o.matrix_world
        out += [mw @ v.co for v in o.data.vertices if any(w.group == k and w.weight > 0.5 for w in v.groups)]
    return out


def _points_near(meshes, space, low, high):
    out = []
    for o in meshes:
        mw = space @ o.matrix_world
        out += [p for p in (mw @ v.co for v in o.data.vertices) if all(a <= x <= b for a, x, b in zip(low, p, high))]
    return out


def _at(values, part):
    values = sorted(values)
    return values[round(part * (len(values) - 1))]


def _head_ring(rig, body, meshes, space):
    pb = rig.pose.bones.get("head")
    if pb is None or pb.custom_shape is None:
        return
    b = pb.bone
    meshes = util.shown(meshes)
    joint = b.head_local
    pts = _points_on(meshes, body.bones["spine.006"], space)
    top = _at([p.z for p in pts], 0.95) if len(pts) > 50 else 0.0
    high = top - joint.z
    band = [p for p in pts if abs(p.z - joint.z - 0.75 * high) < 0.15 * high]
    if high > b.length and len(band) > 10:
        middle = 0.5 * (_at([p.x for p in band], 0.05) + _at([p.x for p in band], 0.95))
        wide = _at([abs(p.x - middle) for p in band], 0.95)
        front, back = _at([p.y for p in band], 0.03), _at([p.y for p in band], 0.97)
        most, crown = 0.4 * wide, joint.z + 0.9 * high
        hair = _points_near(meshes, space, (middle - wide - most, front - 2.0 * most, crown - 0.15 * high),
                            (middle + wide + most, back + most, crown + 0.15 * high))
        if len(hair) > 10:
            fringe = [p.y for p in hair if abs(p.x - middle) < 0.8 * wide] or [front]
            front, back = min(front, min(fringe)), max(back, _at([p.y for p in hair], 0.97))
            wide = max(wide, _at([abs(p.x - middle) for p in hair], 0.95))
        gap = 0.15 * wide
        rx, ry = wide + gap, max(wide, 0.5 * (back - front)) + gap
        mid = Vector((middle, front - gap + ry, joint.z + 0.9 * high))
    else:
        rx = ry = 2.0 * b.length
        mid = joint + Vector((0.0, 0.0, 3.0 * b.length))
    to_bone = b.matrix_local.inverted()
    size = b.length if pb.use_custom_shape_bone_size else 1.0
    turns = [2.0 * math.pi * i / RING for i in range(RING)]
    me = pb.custom_shape.data
    me.clear_geometry()
    me.from_pydata([(to_bone @ (mid + Vector((rx * math.cos(t), ry * math.sin(t), 0.0)))) / size for t in turns],
                   [(i, (i + 1) % RING) for i in range(RING)], [])
    me.update()
    pb.custom_shape_wire_width = 2.0


def rig_colls(col):
    names = (rig_name(col), widgets_name(col))
    return [c for c in col.children_recursive if c.get(KEY_COLL) or c.name in names]


def _drop_colls(col):
    colls = rig_colls(col)
    used = merge.shapes_in_use()
    for c in reversed(colls):
        for k in list(c.children):
            if k not in colls and k.name not in col.children:
                col.children.link(k)
        for o in list(c.objects):
            if any(u not in colls for u in o.users_collection):
                continue
            if o.type == "MESH" and o.name.startswith(WIDGET):
                if o in used:
                    continue
                me = o.data
                bpy.data.objects.remove(o)
                if me.users == 0:
                    bpy.data.meshes.remove(me)
            else:
                col.objects.link(o)
    for c in reversed(colls):
        bpy.data.collections.remove(c)


def drop_rigs(rigs):
    for o in rigs:
        if o.name not in bpy.data.objects:
            continue
        d = o.data
        if d is not None:
            for t in (d.get("rigify_rig_ui"), getattr(d, "rigify_rig_ui", None)):
                if isinstance(t, bpy.types.Text) and t.name in bpy.data.texts:
                    bpy.data.texts.remove(t)
        bpy.data.objects.remove(o)
        if d is not None and d.users == 0:
            bpy.data.armatures.remove(d)


def lost(col):
    rigs = rigs_of(col)
    return bool(rigs) and merge.source(col) is None and not any(is_old(r) for r in rigs)


def strip(col):
    rigs = claim(col)
    rigs += [o for o in bpy.data.objects if o.type == "ARMATURE" and o.library is None and not o.users_collection
             and o.get(KEY_OF) == col.name and o not in rigs]
    spot = util.outliner_spot(col, [o for o in col.objects if o in rigs or o == game_armature(col)])
    put_all_back(bpy.context.view_layer, col)
    face.disconnect(col.all_objects)
    old = next((r.parent for r in rigs if is_old(r)), None)
    if old is not None and old.pose is not None:
        for pb in old.pose.bones:
            for c in [c for c in pb.constraints if c.name.startswith(CON)]:
                pb.constraints.remove(c)
    arm = merge.give_back(col, rigs) or old or game_armature(col)
    rigs += [o for o in col.all_objects if o.type == "ARMATURE" and o not in rigs and o != arm
             and o.name.startswith(col.name + " ") and "metarig" in o.name]
    drop_rigs(rigs)
    _drop_colls(col)
    drop_orphans(col)
    if arm is not None:
        util.outliner_place(col, spot, [arm])
    return arm


def drop_orphans(col):
    for d in [d for d in bpy.data.armatures if d.users == 0 and d.library is None
              and (d.get(KEY_COLL) or (d.name.startswith(col.name + " ") and "metarig" in d.name))]:
        bpy.data.armatures.remove(d)


def drop_metarigs(col):
    for o in [o for o in col.all_objects if o.type == "ARMATURE" and o.name.startswith(col.name + " ") and "metarig" in o.name]:
        bpy.data.objects.remove(o)
    drop_orphans(col)


def _note_built(rig):
    shaped = [pb for pb in rig.pose.bones if pb.custom_shape is not None or pb.name.startswith("face_")]
    rig.data[KEY_BUILT] = json.dumps({
        "build": BUILD,
        "cons": {pb.name: [c.name for c in pb.constraints] for pb in shaped if len(pb.constraints)},
        "props": {pb.name: list(pb.keys()) for pb in rig.pose.bones if len(pb.keys())},
        "colls": [c.name for c in rig.data.collections_all]})


def build_one(context, col, arm, body, rd, wc, multi, rigs, parts, names, opts, skin=None, name=None, meshes=()):
    meta = metarig.build_metarig(context, arm, body, "", col, rd, col, opts, skin)[0]
    name = name or (body_rig_name(body.name) if multi else rig_name(col))
    rig = merge.new_rig_object(arm, name)
    col.objects.link(rig)
    rig[KEY_OF] = col.name
    rigs.append(rig)
    meta.data.rigify_target_rig = rig
    meta.data.rigify_widgets_collection = wc
    _generate(context, meta)
    _drop_script(rig, meta)
    for k in [k for k in rig.keys() if k not in arm.keys() and k != KEY_OF]:
        del rig[k]
    meta.data.rigify_widgets_collection = None
    md = meta.data
    bpy.data.objects.remove(meta)
    if md.users == 0:
        bpy.data.armatures.remove(md)
    drop_orphans(col)
    if rig.name != name:
        rig.name = name
    rig.data.name = rig.name
    rig.data[KEY_COLL] = 1
    for c in list(rig.users_collection):
        if c != col:
            c.objects.unlink(rig)
    if rig.name not in col.objects:
        col.objects.link(rig)
    if multi:
        _place_root(context, rig, arm, body)
    bad = merge.clashes(rig, names)
    if bad:
        raise RigError("The model has bones named like rig controls: %s" % ", ".join(bad[:4]))
    mapped = {game: m for m, game in body.bones.items()}
    fixed, drivers = helpers.plan(arm, body.tag, rd, parts, mapped) if opts["fixes"] else (set(), set())
    merge.hold_toes(rig)
    merge.keep_finger_twist(rig)
    tied = merge.tie_tweaks(context, rig) if opts["tweaks"] else set()
    follow.add(context, rig, tied)
    if opts["offsets"]:
        offsets.add(context, rig)
    held = merge.add_bones(context, rig, arm, names, mapped, drivers, tied)
    if rd.HIPS_CARRY:
        merge.hang_on_hips(context, rig, body.tag, mapped)
    turned = merge.untwist(context, rig, arm, mapped, rd.UNTWIST) if opts["fixes"] else []
    above = {p.name for n in mapped for p in arm.data.bones[n].parent_recursive}
    merge.sort_bones(rig, names, fixed | set(turned) | set(mapped) | above | {body.tag}, held + turned, mapped, body.tag, rd)
    if opts["fixes"]:
        helpers.drive(rig, body.tag, rd, parts, arm, mapped)
    merge.prune(context, rig, names, tied)
    for lb in snap.limbs(rig):
        pr = rig.pose.bones[lb.props_bone]
        snap.set_stretch(rig, lb, opts["stretch"])
        if opts["poles"]:
            pr["pole_vector"] = True
    _head_ring(rig, body, meshes, (skin or arm).matrix_world.inverted())
    if opts["face"]:
        face.build(context, rig, arm, body, rd, meshes, wc, (skin or arm).matrix_world.inverted(), opts["face_look"])
    rig[KEY_BODY] = body.tag
    rig[KEY_NAME] = body.name
    rig.show_in_front = True
    settings.describe(rig)
    _note_built(rig)
    return rig


def drop_fingers(b):
    b.bones = {m: g for m, g in b.bones.items() if not m.startswith(metarig.FINGERS)}


def split_bones(arm, found):
    owner = bodies_mod.bone_owner(arm, found)
    out = [[] for _ in found]
    for b in arm.data.bones:
        out[owner.get(b.name, 0)].append(b.name)
    return out


def rig_body(context, col, given=None):
    why = can_rig(col, context)
    if why:
        raise RigError(why)
    opts = options(given)
    arm = game_armature(col)
    vl = context.view_layer
    was_active = vl.objects.active == arm
    rd, found = _bodies(col, arm)
    bodies_mod.name_bodies(col, arm, found)
    owned = bodies_mod.meshes_of(col, arm, found, deep=True)
    hulls = {o.name: bodies_mod.hull_sources(o) for o in col.all_objects if o.type == "MESH"}
    names = split_bones(arm, found)
    if not opts["fingers"]:
        for b in found:
            drop_fingers(b)
    rigs, spot = [], util.outliner_spot(col, [arm])
    with util.kept_state(context):
        texts = set(bpy.data.texts)
        try:
            wc = util.link_new_collection(context, col, widgets_name(col))
            wc[KEY_COLL] = 1
            for b, mine in zip(found, names):
                parts = [core.src_name(o) for o in owned.get(b.tag, [])]
                build_one(context, col, arm, b, rd, wc, len(found) > 1, rigs, parts, mine, opts,
                          meshes=owned.get(b.tag, []))[KEY_OPTS] = json.dumps(opts)
                for t in set(bpy.data.texts) - texts:
                    bpy.data.texts.remove(t)
            merge.drop_unused_widgets(wc, rigs)
            rigs[0][KEY_BODIES] = json.dumps([b.tag for b in found])
            util.put_away(context, wc)
            merge.take_over(col, arm, rigs, [owned.get(b.tag, []) for b in found], hulls)
            for r in rigs:
                face.connect(col, r, rd)
            util.outliner_place(col, spot, rigs)
        except Exception as e:
            for t in set(bpy.data.texts) - texts:
                bpy.data.texts.remove(t)
            if vl.objects.active and vl.objects.active.mode != "OBJECT":
                bpy.ops.object.mode_set(mode="OBJECT")
            strip(col)
            if isinstance(e, RigError):
                raise
            raise RigError(str(e)) from e
    if was_active:
        vl.objects.active = rigs[0]
        rigs[0].select_set(True)
    return rigs
