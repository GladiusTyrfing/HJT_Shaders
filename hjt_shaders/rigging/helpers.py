import math
import re

from mathutils import Matrix, Vector

PREFIX = "HJT Rig Fix"
TINY_ROT = 0.01
TINY_LOC = 1e-5
TINY_SCALE = 0.005
SCALE_MIN = 0.05
SCALE_MAX = 2.5


def _m3(bone):
    return bone.matrix_local.to_3x3().normalized()


def _body_of(bone, pat):
    b = bone.parent
    while b is not None:
        m = pat.match(b.name)
        if m:
            return m.group(1)
        b = b.parent
    return None


def _units(arm, tag, data):
    bones = arm.data.bones
    a, b = bones.get(tag + " L Thigh"), bones.get(tag + " L Calf")
    if a is None or b is None or not data.get("calf_m"):
        return 1.0
    return (b.head_local - a.head_local).length / data["calf_m"]


def _add(pb, arm, kind, M, sub, label):
    made = 0
    for j, ax in enumerate("xyz"):
        col = [M[i][j] for i in range(3)]
        if max(abs(v) for v in col) < (TINY_ROT if kind == "ROTATION" else TINY_LOC):
            continue
        c = pb.constraints.new("TRANSFORM")
        c.name = "%s %s%d %s" % (PREFIX, kind[0], j, label)
        c.target = arm
        c.subtarget = sub
        c.owner_space = "LOCAL"
        c.target_space = "LOCAL"
        c.map_from = "ROTATION"
        c.from_rotation_mode = "QUATERNION"
        c.map_to = kind
        c.use_motion_extrapolate = True
        setattr(c, "from_min_%s_rot" % ax, -math.pi)
        setattr(c, "from_max_%s_rot" % ax, math.pi)
        c.map_to_x_from = c.map_to_y_from = c.map_to_z_from = ax.upper()
        if kind == "ROTATION":
            c.mix_mode_rot = "ADD"
            c.to_euler_order = "XYZ"
            for i, a in enumerate("xyz"):
                setattr(c, "to_min_%s_rot" % a, -math.pi * col[i])
                setattr(c, "to_max_%s_rot" % a, math.pi * col[i])
        else:
            c.mix_mode = "ADD"
            for i, a in enumerate("xyz"):
                setattr(c, "to_min_%s" % a, -math.pi * col[i])
                setattr(c, "to_max_%s" % a, math.pi * col[i])
        made += 1
    return made


def _knee(pb, arm, kind, vec, sub, label, axis, sign, knot):
    if max(abs(v) for v in vec) < (TINY_ROT if kind == "ROTATION" else TINY_LOC):
        return 0
    ax = "xyz"[axis]
    span = math.pi - knot
    c = pb.constraints.new("TRANSFORM")
    c.name = "%s K%s%d%s %s" % (PREFIX, kind[0], axis, "+" if sign > 0 else "-", label)
    c.target = arm
    c.subtarget = sub
    c.owner_space = "LOCAL"
    c.target_space = "LOCAL"
    c.map_from = "ROTATION"
    c.from_rotation_mode = "QUATERNION"
    c.map_to = kind
    c.use_motion_extrapolate = False
    lo, hi = (knot, math.pi) if sign > 0 else (-math.pi, -knot)
    setattr(c, "from_min_%s_rot" % ax, lo)
    setattr(c, "from_max_%s_rot" % ax, hi)
    c.map_to_x_from = c.map_to_y_from = c.map_to_z_from = ax.upper()
    a, b = (0.0, span) if sign > 0 else (span, 0.0)
    suf = "_rot" if kind == "ROTATION" else ""
    if kind == "ROTATION":
        c.mix_mode_rot = "ADD"
        c.to_euler_order = "XYZ"
    else:
        c.mix_mode = "ADD"
    for i, n in enumerate("xyz"):
        setattr(c, "to_min_%s%s" % (n, suf), a * vec[i])
        setattr(c, "to_max_%s%s" % (n, suf), b * vec[i])
    return 1


def _hinges(db, d):
    if "hinges" not in d or "frame" not in d:
        return
    al = _m3(db).transposed() @ Matrix(d["frame"])
    for hg in d["hinges"]:
        col = al.col[hg["axis"]]
        k = max(range(3), key=lambda i: abs(col[i]))
        if abs(col[k]) < 0.9:
            continue
        yield hg, k, hg["sign"] * (1 if col[k] > 0 else -1)


def _knees(pb, arm, BH, db, d, units):
    made = 0
    for hg, k, sign in _hinges(db, d):
        made += _knee(pb, arm, "ROTATION", BH @ Vector(hg["rot"]), db.name, d["bone"], k, sign, hg["knot"])
        if "loc" in hg:
            made += _knee(pb, arm, "LOCATION", BH @ (Vector(hg["loc"]) * units), db.name, d["bone"], k, sign, hg["knot"])
    return made


def _perm(BH, axes):
    A = Matrix(axes)
    perm = []
    for i in range(3):
        v = BH @ A.col[i]
        k = max(range(3), key=lambda j: abs(v[j]))
        if abs(v[k]) < 0.85 or k in perm:
            return None
        perm.append(k)
    return perm


def _srange(v, sg, knot, lo, hi):
    a, b = sorted(((SCALE_MIN - 1) / v, (SCALE_MAX - 1) / v))
    xa, xb = sorted(((a + knot) / sg, (b + knot) / sg))
    return max(lo, xa), min(hi, xb)


def _scale_term(pb, arm, sub, label, axis, sg, knot, lo, hi, vec):
    outs = [(k, v) for k, v in enumerate(vec) if abs(v) * (hi - lo) >= TINY_SCALE]
    if not outs:
        return 0
    rng = {k: _srange(v, sg, knot, lo, hi) for k, v in outs}
    groups = [outs] if all(r == (lo, hi) for r in rng.values()) else [[o] for o in outs]
    ax = "xyz"[axis]
    made = 0
    for g in groups:
        a, b = rng[g[0][0]]
        if b - a < 1e-4:
            continue
        c = pb.constraints.new("TRANSFORM")
        c.name = "%s S%d%s %s" % (PREFIX, axis, "".join("xyz"[k] for k, _ in g), label)
        c.target = arm
        c.subtarget = sub
        c.owner_space = "LOCAL"
        c.target_space = "LOCAL"
        c.map_from = "ROTATION"
        c.from_rotation_mode = "QUATERNION"
        c.map_to = "SCALE"
        c.mix_mode_scale = "MULTIPLY"
        c.use_motion_extrapolate = False
        setattr(c, "from_min_%s_rot" % ax, a)
        setattr(c, "from_max_%s_rot" % ax, b)
        c.map_to_x_from = c.map_to_y_from = c.map_to_z_from = ax.upper()
        for n in "xyz":
            setattr(c, "to_min_%s_scale" % n, 1.0)
            setattr(c, "to_max_%s_scale" % n, 1.0)
        for k, v in g:
            setattr(c, "to_min_%s_scale" % "xyz"[k], 1 + v * (sg * a - knot))
            setattr(c, "to_max_%s_scale" % "xyz"[k], 1 + v * (sg * b - knot))
        made += 1
    return made


def _scales(pb, arm, db, d, perm):
    if perm is None or "scale" not in d:
        return 0
    Ms = Matrix(d["scale"]) @ _m3(db)
    made = 0
    for j in range(3):
        vec = [0.0, 0.0, 0.0]
        for i in range(3):
            vec[perm[i]] = Ms[i][j]
        made += _scale_term(pb, arm, db.name, d["bone"], j, 1, 0.0, -math.pi, math.pi, vec)
    for hg, k, sign in _hinges(db, d):
        if "scale" not in hg:
            continue
        vec = [0.0, 0.0, 0.0]
        for i in range(3):
            vec[perm[i]] = hg["scale"][i]
        lo, hi = (hg["knot"], math.pi) if sign > 0 else (-math.pi, -hg["knot"])
        made += _scale_term(pb, arm, db.name, d["bone"], k, sign, hg["knot"], lo, hi, vec)
    return made


def _matches(arm, tag, rd, parts, taken):
    if rd is None or not rd.HELPER_RULES or arm is None:
        return
    rules = rd.HELPER_RULES["rules"]
    pat = re.compile(rd.BODY_PREFIX)
    kind = rd.body_kind(arm, parts)
    for hb in arm.data.bones:
        k = rd.helper_key(hb.name)
        if k is None or hb.name in taken or _body_of(hb, pat) != tag:
            continue
        yield hb.name, (rules[k].get("by_body") or {}).get(kind) or rules[k]


def _driver(bones, tag, rd, taken, name):
    full = tag + " " + name
    if full in bones:
        return full
    role = rd.BODY_MAP.get(name)
    return next((game for game, r in dict(taken).items() if r == role and game in bones), full) if role else full


def plan(arm, tag, rd, parts=(), taken=()):
    fixed, drivers = set(), set()
    for name, rule in _matches(arm, tag, rd, parts, taken):
        fixed.add(name)
        drivers.update(_driver(arm.data.bones, tag, rd, taken, d["bone"]) for d in rule["drivers"])
    return fixed, drivers


def _turn(db, d):
    if "twist" in d:
        u = (db.head_local - db.parent.head_local).normalized()
        return Matrix([[d["twist"] * a * b for b in u] for a in u])
    return Matrix(d["rot"])


def _share(pb, arm, sub, label, part):
    c = pb.constraints.new("COPY_ROTATION")
    c.name = "%s R %s" % (PREFIX, label)
    c.target, c.subtarget = arm, sub
    c.owner_space, c.target_space = "LOCAL", "LOCAL_OWNER_ORIENT"
    c.mix_mode = "AFTER"
    c.influence = part
    return 1


def drive(rig, tag, rd, parts=(), arm=None, taken=()):
    arm = arm or rig
    units = _units(arm, tag, rd.HELPER_RULES)
    bones = rig.data.bones
    made = 0
    for name, rule in _matches(arm, tag, rd, parts, taken):
        hb, pb = bones.get(name), rig.pose.bones.get(name)
        if hb is None or pb is None:
            continue
        BH = _m3(hb).transposed()
        perm = _perm(BH, rule["scale_axes"]) if "scale_axes" in rule else None
        for d in rule["drivers"]:
            db = bones.get(_driver(bones, tag, rd, taken, d["bone"]))
            if db is None:
                continue
            if "share" in d:
                made += _share(pb, rig, db.name, d["bone"], d["share"])
                continue
            BD = _m3(db)
            made += _add(pb, rig, "ROTATION", BH @ _turn(db, d) @ BD, db.name, d["bone"])
            if "loc" in d:
                L = BH @ (Matrix(d["loc"]) * units) @ BD
                made += _add(pb, rig, "LOCATION", L, db.name, d["bone"])
            made += _knees(pb, rig, BH, db, d, units)
            made += _scales(pb, rig, db, d, perm)
    return made
