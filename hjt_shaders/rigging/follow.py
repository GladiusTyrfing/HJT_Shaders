from . import merge
from . import snap
from . import util

NAME = "FK Follows IK"
JOINED = "FK Joined"
MOVABLE = 3
END = MOVABLE - 1
LIVE = "MCH-live-"


def _source(rig, org, fk):
    subs = [c.subtarget for c in rig.pose.bones[org].constraints if c.type == "COPY_TRANSFORMS"]
    return next((s for s in subs if s != fk), None)


def _end_name(lb):
    return LIVE + "end-" + lb.org[END][4:]


def _keep_joined(rig, lb, mid, end):
    P = rig.pose.bones
    pb = P[_end_name(lb)]
    c = pb.constraints.new("COPY_TRANSFORMS")
    c.target, c.subtarget = rig, end
    c = pb.constraints.new("COPY_LOCATION")
    c.target, c.subtarget, c.head_tail = rig, mid, 1.0
    for c in P[lb.org[END]].constraints:
        if c.type == "COPY_TRANSFORMS" and c.subtarget == end:
            c.subtarget = pb.name


def _copy(E, src, copies):
    new = E.new(LIVE + src.name)
    new.head, new.tail, new.roll = src.head, src.tail, src.roll
    for a in ("inherit_scale", "use_inherit_rotation", "use_local_location"):
        setattr(new, a, getattr(src, a))
    new.use_deform = False
    new.parent = E[copies.get(src.parent.name, src.parent.name)]
    new.use_connect = src.use_connect
    copies[src.name] = new.name


def _bones(context, rig, plan):
    copies, made = {}, []
    with util.editing(context, rig):
        E = rig.data.edit_bones
        for lb, sources in plan:
            org = E[lb.org[END]]
            eb = E.new(_end_name(lb))
            eb.head, eb.tail, eb.roll = org.head, org.tail, org.roll
            eb.use_deform = False
            eb.parent = E[E[lb.fk[0]].parent.name]
            made.append(eb.name)
            top = E[lb.fk[0]].parent.name
            for n in sources:
                line, eb = [], E[n]
                while eb is not None and eb.name != top and eb.name not in copies and (eb.name == n or eb.name.startswith("MCH-")):
                    line.append(eb)
                    eb = eb.parent
                for src in reversed(line):
                    _copy(E, src, copies)
            for n in list(lb.fk[:MOVABLE]) + list(lb.org[1:MOVABLE]):
                E[n].use_connect = False
    home = rig.data.collections_all.get("MCH")
    for n in made + list(copies.values()):
        b = rig.data.bones[n]
        for c in list(b.collections):
            c.unassign(b)
        if home is not None:
            home.assign(b)
    return copies


def _prop(rig, lb):
    pr = rig.pose.bones[lb.props_bone]
    pr[snap.FOLLOW] = 1.0
    pr.id_properties_ui(snap.FOLLOW).update(min=0.0, max=1.0, soft_min=0.0, soft_max=1.0, default=1.0)
    pr.property_overridable_library_set('["%s"]' % snap.FOLLOW, True)


def _follow(rig, lb, ctrl, live):
    c = rig.pose.bones[ctrl].constraints.new("COPY_TRANSFORMS")
    c.name = NAME
    c.target, c.subtarget = rig, live
    c.owner_space = c.target_space = "LOCAL"
    c.mix_mode = "BEFORE_FULL"
    d = c.driver_add("influence").driver
    d.type = "AVERAGE"
    v = d.variables.new()
    v.type = "SINGLE_PROP"
    v.targets[0].id = rig
    v.targets[0].data_path = 'pose.bones["%s"]["%s"]' % (lb.props_bone, snap.FOLLOW)


def _join(rig, org, end):
    pb = rig.pose.bones[org]
    c = pb.constraints.new("STRETCH_TO")
    c.name = JOINED
    c.target, c.subtarget = rig, end
    c.volume = "NO_VOLUME"
    c.keep_axis = "SWING_Y"
    c.rest_length = pb.bone.length
    pb.constraints.move(len(pb.constraints) - 1, 1)


def add(context, rig, tied):
    P = rig.pose.bones
    plan = []
    for lb in snap.limbs(rig):
        found = {f: _source(rig, o, f) for f, o in zip(lb.fk, lb.org)}
        plan.append((lb, {f: s for f, s in found.items() if s}))
    copies = _bones(context, rig, plan)
    for src, new in copies.items():
        if any(src in sources for _, sources in plan):
            continue
        for c in P[src].constraints:
            merge.carry_constraint(c, P[new])
        for c in P[new].constraints:
            if getattr(c, "subtarget", "") in copies:
                c.subtarget = copies[c.subtarget]
    for lb, sources in plan:
        _keep_joined(rig, lb, sources[lb.fk[END - 1]], sources[lb.fk[END]])
        sources[lb.fk[END]] = _end_name(lb)
        _prop(rig, lb)
        for f, s in sources.items():
            c = P[copies[f]].constraints.new("COPY_TRANSFORMS")
            c.target, c.subtarget = rig, s
            _follow(rig, lb, f, copies[f])
        for f in lb.fk[:MOVABLE]:
            P[f].lock_location = (False, False, False)
        for org, end in zip(lb.org[:MOVABLE - 1], lb.fk[1:MOVABLE]):
            if "DEF-" + org[4:] not in tied:
                _join(rig, org, end)
