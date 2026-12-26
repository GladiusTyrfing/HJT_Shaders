import math
import re

import bpy
from mathutils import Vector

from .. import core
from . import util

FINGERS = ("thumb", "f_index", "f_middle", "f_ring", "f_pinky")
SPINE = ("spine", "spine.001", "spine.002", "spine.003", "spine.004", "spine.006")
ARM = ("shoulder", "upper_arm", "forearm", "hand")
LEG = ("thigh", "shin", "foot", "toe")
SIDES = (".L", ".R")
SECOND_ARM = ("upper_arm2", "forearm2", "hand2")
ARM_BONE = re.compile(r"^(upper_arm|forearm|hand|thumb|palm|f_[a-z]+)(\..*)$")
HEAD_UP = 0.0538
TOE_LEN = 0.05
HAND_LEN = 0.05
BENT_HAND = math.radians(15.0)


def is_second(name):
    return re.match(r"^[a-z_]+2\.", name) is not None


def _arms(found):
    return [(n, s) for n in ("", "2") for s in SIDES if "hand" + n + s in found]


def _attach(data, a, b):
    if a in data and b in data and (data[b]["head"] - data[a]["head"]).length > 1e-5:
        data[a]["tail"] = data[b]["head"].copy()


def rest_data(arm, body, rd):
    data = {}
    for meta, game in body.bones.items():
        h, t, z = util.rest(arm, game)
        data[meta] = {"head": h, "tail": t, "z": z, "game": game, "child_head": None}
    has_toe = all("toe" + s in data for s in SIDES)
    hd = data.get("spine.006")
    if hd:
        up = hd["head"].z + HEAD_UP
        hd["tail"] = Vector((hd["head"].x, hd["head"].y, up))
    if not has_toe:
        for s in SIDES:
            f = data.get("foot" + s)
            if f:
                f["tail"] = Vector((f["head"].x, f["head"].y - 0.078, min(0.0058, f["head"].z * 0.1)))
                f["z"] = Vector((0.0, 0.0, 1.0))
    for s in SIDES:
        if has_toe:
            _attach(data, "foot" + s, "toe" + s)
        _attach(data, "upper_arm" + s, "forearm" + s)
        _attach(data, "thigh" + s, "shin" + s)
        _attach(data, "forearm" + s, "hand" + s)
        _attach(data, "shoulder" + s, "upper_arm" + s)
        _attach(data, "upper_arm2" + s, "forearm2" + s)
        _attach(data, "forearm2" + s, "hand2" + s)
    chain = [n for n in ("spine", "spine.001", "spine.002", "spine.003", "spine.004") if n in data]
    for a, b in zip(chain, chain[1:]):
        _attach(data, a, b)
    _attach(data, "spine.004", "spine.006")
    for s in SIDES:
        t = data.get("toe" + s)
        if t:
            t["tail"] = t["head"] + Vector((0.0, -TOE_LEN, 0.0))
            t["z"] = None
    if rd.FINGER_ROLL_FROM_GAME:
        palm = Vector((0.0, 1.0, 0.0))
        for s, sign in ((".L", 1.0), (".R", -1.0)):
            thumb = Vector((sign * 0.837, 0.547, 0.0)).normalized()
            for f in FINGERS:
                for i in (1, 2, 3):
                    d = data.get("%s.0%d%s" % (f, i, s))
                    if d:
                        d["z"] = thumb if f == "thumb" else palm
    bones = arm.data.bones
    main = set(body.bones.values())
    for meta, d in data.items():
        m = re.match(r"(thumb2?|f_\w+)\.0(\d)(\.[LR])", meta)
        if not m:
            continue
        nxt = "%s.0%d%s" % (m.group(1), int(m.group(2)) + 1, m.group(3))
        if nxt in data:
            d["child_head"] = data[nxt]["head"].copy()
            continue
        kids = [c for c in bones[d["game"]].children if c.name not in main]
        if kids and (kids[0].head_local - d["head"]).length > 1e-4:
            d["child_head"] = kids[0].head_local.copy()
    return data, has_toe


def _palm_normal(M, a, s):
    hand, mid = M.get("hand" + a + s), M.get("f_middle%s.01%s" % (a, s))
    idx, pk = M.get("f_index%s.01%s" % (a, s)), M.get("f_pinky%s.01%s" % (a, s)) or M.get("f_ring%s.01%s" % (a, s))
    thumb = M.get("thumb%s.01%s" % (a, s))
    if not (hand and mid and (idx and pk or thumb)):
        return None
    along = (mid.head - hand.head).normalized()
    spread = idx.head - pk.head if idx and pk else thumb.head - mid.head
    spread = spread - along * spread.dot(along)
    if spread.length < 1e-5:
        return None
    nrm = along.cross(spread.normalized()).normalized()
    return nrm if s == ".L" else -nrm


def _aim_hand(fa, hd, knuckle):
    fore, along = fa.tail - fa.head, None
    if knuckle is not None:
        along = knuckle["head"] - hd.head
    if along is not None and along.length > 1e-4 and fore.angle(along) > BENT_HAND:
        z = fore.rotation_difference(along) @ fa.z_axis
        hd.tail = hd.head + along.normalized() * max(HAND_LEN, 0.6 * along.length)
        hd.align_roll(z)
        return
    hd.tail = hd.head + fore.normalized() * HAND_LEN
    hd.roll = fa.roll


def _heel(col, skin, game_foot):
    best = []
    for o in core.part_meshes(col):
        if not any(m.type == "ARMATURE" and m.object == skin for m in o.modifiers):
            continue
        g = o.vertex_groups.get(game_foot)
        if not g:
            continue
        idx = g.index
        mw = o.matrix_world
        pts = [mw @ v.co for v in o.data.vertices if any(gg.group == idx and gg.weight >= 0.8 for gg in v.groups)]
        if len(pts) > len(best):
            best = pts
    if len(best) < 4:
        return None
    inv = skin.matrix_world.inverted()
    pts = [inv @ p for p in best]
    return max(p.y for p in pts), min(p.x for p in pts), max(p.x for p in pts), min(p.z for p in pts)


def _keep(data):
    keep = set(SPINE) | {"spine.005"}
    for s in SIDES:
        keep |= {b + s for b in ARM + LEG}
        keep |= {"%s.0%d%s" % (f, i, s) for f in FINGERS for i in (1, 2, 3)}
        keep |= {"palm.0%d%s" % (i, s) for i in (1, 2, 3, 4)}
        keep.add("heel.02" + s)
    if "spine.003" not in data:
        keep.discard("spine.003")
    return keep


def _place(M, data, has_toe, col, skin):
    fwd = Vector((0.0, -1.0, 0.0))

    def place(name, align=None):
        mb, d = M.get(name), data.get(name)
        if not mb or not d:
            return
        mb.head = d["head"]
        mb.tail = d["tail"]
        z = align if align is not None else d["z"]
        if z is None:
            mb.roll = 0.0
        else:
            mb.align_roll(z)

    for n in SPINE:
        place(n, fwd)
    for s in SIDES:
        for b in ARM + LEG + SECOND_ARM:
            place(b + s)
    for s in SIDES:
        th, sh = M.get("thigh" + s), M.get("shin" + s)
        if not th or not sh:
            continue
        ft = M.get("foot" + s)
        hip, knee, ankle = th.head.copy(), sh.head.copy(), (ft.head if ft else sh.tail).copy()
        line = ankle - hip
        if line.length < 1e-5:
            continue
        on_line = hip + line * ((knee - hip).dot(line) / line.length_squared)
        need = line.length * 0.02
        if (on_line - knee).y < need:
            knee = Vector((knee.x, on_line.y - need, knee.z))
            sh.head = knee
            th.tail = knee
        th.align_roll(Vector((0.0, 1.0, 0.0)))
        sh.align_roll(Vector((0.0, 1.0, 0.0)))
    for a, s in _arms(M):
        up, fore = M.get("upper_arm" + a + s), M.get("forearm" + a + s)
        if not up or not fore:
            continue
        hand = M.get("hand" + a + s)
        start, elbow, wrist = up.head.copy(), fore.head.copy(), (hand.head if hand else fore.tail).copy()
        line = wrist - start
        if line.length < 1e-5:
            continue
        off = elbow - (start + line * ((elbow - start).dot(line) / line.length_squared))
        need = line.length * 0.01
        if off.length < need:
            back = Vector((0.0, 1.0, 0.0))
            back = (back - line * (back.dot(line) / line.length_squared)).normalized()
            z1, z2 = up.z_axis.copy(), fore.z_axis.copy()
            up.tail = fore.head = elbow - off + back * need
            up.align_roll(z1)
            fore.align_roll(z2)
    if "spine.003" in M and "spine.004" in M:
        M["spine.003"].tail = M["spine.004"].head
    if all(n in M for n in ("spine.004", "spine.005", "spine.006")):
        mid = (M["spine.004"].head + M["spine.006"].head) / 2
        M["spine.004"].tail = mid
        M["spine.005"].head = mid
        M["spine.005"].tail = M["spine.006"].head
        M["spine.005"].align_roll(fwd)
        M["spine.004"].align_roll(fwd)
    for s in SIDES:
        if not has_toe and "toe" + s in M and "foot" + s in M:
            f = M["foot" + s]
            M["toe" + s].head = f.tail
            M["toe" + s].tail = f.tail + Vector((0.0, -TOE_LEN, 0.0))
            M["toe" + s].roll = 0.0
    for a, s in _arms(M):
        fa, hd = M.get("forearm" + a + s), M.get("hand" + a + s)
        if fa and hd:
            _aim_hand(fa, hd, data.get("f_middle%s.01%s" % (a, s)))
    for a in ("", "2"):
        if "hand" + a + ".L" in M and "hand" + a + ".R" in M:
            M["hand" + a + ".L"].roll = -M["hand" + a + ".R"].roll
    for a, s in _arms(M):
        for f in FINGERS:
            for i in (1, 2, 3):
                n = "%s%s.0%d%s" % (f, a, i, s)
                if n in M and n not in data:
                    M.remove(M[n])
    for a, s in _arms(M):
        _fingers(M, data, a, s)
    for s in SIDES:
        heel, foot = M.get("heel.02" + s), M.get("foot" + s)
        if not heel or not foot:
            continue
        info = _heel(col, skin, data["foot" + s]["game"]) if "foot" + s in data else None
        sign = 1.0 if s == ".L" else -1.0
        ankle = foot.head.copy()
        if info and abs(info[0] - ankle.y) < 0.3:
            rear_y, min_x, max_x, min_z = info
            ground = min(max(min_z, 0.0), ankle.z)
            outer, inner = (max_x, min_x) if s == ".L" else (min_x, max_x)
            heel.head = Vector((outer, rear_y, ground))
            heel.tail = Vector((inner, rear_y, ground))
        else:
            toe = M.get("toe" + s)
            ground = toe.head.z if toe and abs(toe.head.z) < 0.15 else 0.0
            heel.head = Vector((ankle.x + 0.04 * sign, ankle.y + 0.06, ground))
            heel.tail = Vector((ankle.x - 0.04 * sign, ankle.y + 0.06, ground))
        if (heel.tail - heel.head).length < 0.01:
            heel.tail = heel.head + Vector((-0.06 * sign, 0.0, 0.0))
        heel.roll = 0.0
    for s in SIDES:
        if "shoulder" + s in M:
            M["shoulder" + s].align_roll(Vector((0.0, 0.0, 1.0)))
    has_chest = "spine.003" in data
    chains = [["spine", "spine.001", "spine.002", "spine.003"] if has_chest else ["spine", "spine.001", "spine.002"],
              ["spine.004", "spine.005", "spine.006"]]
    for s in SIDES:
        chains += [[b + s for b in ARM[1:]], [b + s for b in SECOND_ARM], [b + s for b in LEG]]
    for a, s in _arms(M):
        chains += [["%s%s.0%d%s" % (f, a, i, s) for i in (1, 2, 3) if "%s%s.0%d%s" % (f, a, i, s) in M] for f in FINGERS]
    for c in chains:
        for a, b in zip(c, c[1:]):
            if a in M and b in M:
                z = M[a].z_axis.copy()
                M[a].tail = M[b].head
                M[a].align_roll(z)
                M[b].use_connect = True


def _fingers(M, data, arm, s):
    prev = None
    for f in FINGERS:
        prev = None
        for i in (1, 2, 3):
            n = "%s%s.0%d%s" % (f, arm, i, s)
            mb, d = M.get(n), data.get(n)
            if not mb or not d:
                continue
            mb.head = d["head"]
            ch = d["child_head"]
            if ch is not None and (ch - d["head"]).length > 1e-4:
                mb.tail = ch
            elif prev is not None:
                mb.tail = d["head"] + (prev[1] - prev[0]).normalized() * max((prev[1] - prev[0]).length * 0.8, 0.005)
            else:
                mb.tail = d["tail"]
            if d["z"] is not None:
                mb.align_roll(d["z"])
            prev = (mb.head.copy(), mb.tail.copy())
    hand = M.get("hand" + arm + s)
    several = sum("%s%s.01%s" % (f, arm, s) in data for f in FINGERS[1:]) > 1
    for idx, f in enumerate(("f_index", "f_middle", "f_ring", "f_pinky"), start=1):
        palm, f1 = M.get("palm%s.0%d%s" % (arm, idx, s)), M.get("%s%s.01%s" % (f, arm, s))
        if palm and hand and f1 and several and "%s%s.01%s" % (f, arm, s) in data:
            palm.tail = f1.head
            palm.head = hand.head * 0.75 + f1.head * 0.25
            palm.roll = 0.0
        elif palm:
            M.remove(palm)
            if f1 and hand:
                f1.parent = hand
    curls = {}
    for f in ("f_index", "f_middle", "f_ring", "f_pinky"):
        segs = [M[n] for n in ("%s%s.0%d%s" % (f, arm, i, s) for i in (1, 2, 3)) if n in M and n in data]
        if len(segs) < 2:
            continue
        d1 = (segs[0].tail - segs[0].head).normalized()
        chord = (segs[-1].tail - segs[0].head).normalized()
        curls[f] = chord - d1 * chord.dot(d1)
    strong = [p.normalized() for p in curls.values() if p.length > 0.03]
    avg = sum(strong, Vector()).normalized() if strong else (hand.z_axis.normalized() if hand else None)
    palm = _palm_normal(M, arm, s)
    for f, p in curls.items():
        want = palm if palm is not None else (p.normalized() if p.length > 0.03 else avg)
        if want is None:
            continue
        if avg is not None and palm is None and want.dot(avg) < 0:
            want = avg
        for i in (1, 2, 3):
            mb = M.get("%s%s.0%d%s" % (f, arm, i, s))
            if mb is None:
                continue
            dvec = (mb.tail - mb.head).normalized()
            z = want - dvec * want.dot(dvec)
            if z.length > 1e-4:
                mb.align_roll(z.normalized())
    if palm is not None:
        aim = M.get("f_pinky%s.01%s" % (arm, s)) or M.get("f_ring%s.01%s" % (arm, s)) or M.get("f_middle%s.01%s" % (arm, s))
        for i in (1, 2, 3):
            mb = M.get("thumb%s.0%d%s" % (arm, i, s))
            if mb is None or aim is None:
                continue
            dvec = (mb.tail - mb.head).normalized()
            z = (aim.head - mb.head) + palm * (aim.head - mb.head).length
            z = z - dvec * z.dot(dvec)
            if z.length > 1e-4:
                mb.align_roll(z.normalized())


def _set(P, bone, name, value):
    rp = getattr(P.get(bone), "rigify_parameters", None)
    if rp is not None and hasattr(rp, name):
        setattr(rp, name, value)


def _params(meta, has_chest, opts):
    P = meta.pose.bones
    finger_ik = opts.get("finger_ik", True)
    for s in SIDES:
        for b in ("upper_arm", "upper_arm2"):
            _set(P, b + s, "make_ik_wrist_pivot", opts.get("wrist_pivot", False))
        _set(P, "thigh" + s, "extra_toe_roll", opts.get("toe_roll", False))
        for b in ("upper_arm", "upper_arm2", "thigh"):
            _set(P, b + s, "make_custom_pivot", opts.get("pivots", False))
            _set(P, b + s, "limb_uniform_scale", True)
            _set(P, b + s, "segments", 1)
            _set(P, b + s, "bbones", 1)
    for s in SIDES:
        for b in ("palm.01", "palm2.01"):
            _set(P, b + s, "palm_both_sides", True)
    _set(P, "spine", "make_custom_pivot", opts.get("pivots", False))
    for a, s in _arms(P):
        for f in FINGERS:
            pb = P.get("%s%s.01%s" % (f, a, s))
            rp = getattr(pb, "rigify_parameters", None) if pb else None
            if rp is None:
                continue
            if hasattr(rp, "make_extra_ik_control"):
                rp.make_extra_ik_control = finger_ik
            if hasattr(rp, "primary_rotation_axis"):
                rp.primary_rotation_axis = "X"
    sp = P.get("spine")
    rp = getattr(sp, "rigify_parameters", None) if sp else None
    if rp is not None and hasattr(rp, "pivot_pos"):
        rp.pivot_pos = 2 if has_chest else 1


def _add_second_arms(meta, data):
    sides = [s for s in SIDES if all(b + s in data for b in SECOND_ARM)]
    if not sides:
        return sides
    M = meta.data.edit_bones
    for b in M:
        b.select = b.select_head = b.select_tail = b.name.endswith(tuple(sides)) and ARM_BONE.match(b.name) is not None
    was = {b.name for b in M}
    bpy.ops.armature.duplicate()
    for b in [b for b in M if b.name not in was]:
        m = ARM_BONE.match(re.sub(r"\.\d{3}$", "", b.name))
        b.name = m.group(1) + "2" + m.group(2)
    for s in sides:
        M["upper_arm2" + s].parent = M["spine.003"] if "spine.003" in M else M["spine.002"]
    return sides


def _second_layers(meta, sides):
    D = meta.data
    for s in sides:
        made = {}
        for part in ("IK", "FK", "Tweak"):
            src = D.collections["Arm%s (%s)" % (s, part)]
            c = made[part] = D.collections.new("Arm 2%s (%s)" % (s, part))
            for k in ("rigify_ui_row", "rigify_ui_title", "rigify_sel_set", "rigify_color_set_id"):
                setattr(c, k, getattr(src, k))
        for b in SECOND_ARM:
            bone = D.bones[b + s]
            for c in list(bone.collections):
                c.unassign(bone)
            made["IK"].assign(bone)
        rp = meta.pose.bones["upper_arm2" + s].rigify_parameters
        for refs, part in ((rp.fk_coll_refs, "FK"), (rp.tweak_coll_refs, "Tweak")):
            refs.clear()
            refs.add().set_collection(made[part])
    names = [c.name for c in D.collections]
    last = max(i for i, n in enumerate(names) if n.startswith("Arm."))
    for k, n in enumerate([n for n in names if n.startswith("Arm 2.")]):
        D.collections.move(D.collections.find(n), last + 1 + k)


def build_metarig(context, arm, body, prefix, col, rd, rig_col, opts, skin=None):
    from rigify.metarigs import human
    skin = skin or arm
    data, has_toe = rest_data(arm, body, rd)
    name = "%s %smetarig" % (col.name, prefix)
    meta = bpy.data.objects.new(name, bpy.data.armatures.new(name))
    rig_col.objects.link(meta)
    meta.matrix_world = skin.matrix_world.copy()
    vl = context.view_layer
    for o in list(vl.objects.selected):
        o.select_set(False)
    vl.objects.active = meta
    meta.select_set(True)
    with context.temp_override(active_object=meta, object=meta, selected_objects=[meta], selected_editable_objects=[meta]):
        human.create(meta)
        bpy.ops.object.mode_set(mode="EDIT")
        M = meta.data.edit_bones
        keep = _keep(data)
        has_chest = "spine.003" in data
        if not has_chest and "spine.003" in M and "spine.004" in M:
            M["spine.004"].parent = M["spine.002"]
        for b in list(M):
            if b.name not in keep:
                M.remove(b)
        for b in M:
            b.use_connect = False
        second = _add_second_arms(meta, data)
        M = meta.data.edit_bones
        _place(M, data, has_toe, col, skin)
        bpy.ops.object.mode_set(mode="POSE")
        if second:
            _second_layers(meta, second)
        _params(meta, has_chest, opts)
        bpy.ops.object.mode_set(mode="OBJECT")
    if prefix:
        for b in meta.data.bones:
            b.name = prefix + b.name
    meta.select_set(False)
    return meta, data
