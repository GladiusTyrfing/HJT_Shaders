from . import snap
from . import util

LAYER = "Offsets"
MAINS = (("torso", snap.TORSO_OFFSETS),) + tuple(("%s_ik.%s" % (h, s), ("%s_ik_offset.%s" % (h, s),)) for h in ("hand", "hand2") for s in ("L", "R"))
SIZES = (0.84, 0.68)
LIGHTER = 0.5


def present(rig):
    return any(n in rig.pose.bones for _, names in MAINS for n in names)


def last(rig, main):
    names = next((names for m, names in MAINS if m == main), ())
    return next((n for n in reversed(names) if n in rig.pose.bones), main)


def _aims(rig):
    for pb in rig.pose.bones:
        for c in pb.constraints:
            for t in (c.targets if c.type == "ARMATURE" else (c,)):
                if getattr(t, "target", None) == rig and getattr(t, "subtarget", ""):
                    yield t, "subtarget"
    for fc in (rig.animation_data.drivers if rig.animation_data else ()):
        for v in fc.driver.variables:
            if v.type != "SINGLE_PROP":
                for t in v.targets:
                    if t.id == rig:
                        yield t, "bone_target"


def _look(rig, main, name, size):
    P, B = rig.pose.bones, rig.data.bones
    a, b = P[main], P[name]
    b.rotation_mode = a.rotation_mode
    b.custom_shape = a.custom_shape
    b.use_custom_shape_bone_size = a.use_custom_shape_bone_size
    b.custom_shape_scale_xyz = a.custom_shape_scale_xyz * size
    b.custom_shape_translation = a.custom_shape_translation
    b.custom_shape_rotation_euler = a.custom_shape_rotation_euler
    b.custom_shape_wire_width = a.custom_shape_wire_width
    src, dst = B[main].color, B[name].color
    dst.palette = "CUSTOM"
    for k in ("normal", "select", "active"):
        setattr(dst.custom, k, [x + (1.0 - x) * LIGHTER for x in getattr(src.custom, k)])


def add(context, rig):
    B, D = rig.data.bones, rig.data
    plan = [(m, names) for m, names in MAINS if m in B]
    with util.editing(context, rig):
        E = D.edit_bones
        for main, names in plan:
            kids, up = list(E[main].children), E[main]
            for n in names:
                eb = E.new(n)
                eb.head, eb.tail, eb.roll = E[main].head, E[main].tail, E[main].roll
                eb.use_deform = False
                eb.parent = up
                eb.use_local_location = E[main].use_local_location
                up = eb
            for k in kids:
                k.use_connect = False
                k.parent = up
    home = D.collections.new(LAYER)
    for main, names in plan:
        for n in names:
            for c in list(B[n].collections):
                c.unassign(B[n])
            home.assign(B[n])
    ends = {main: names[-1] for main, names in plan}
    for t, k in list(_aims(rig)):
        if getattr(t, k) in ends:
            setattr(t, k, ends[getattr(t, k)])
    for main, names in plan:
        for n, size in zip(names, SIZES):
            _look(rig, main, n, size)
        rig.pose.bones[names[-1]].custom_shape_transform = rig.pose.bones[main].custom_shape_transform
        rig.pose.bones[main].custom_shape_transform = None
    spots = [i for i, c in enumerate(D.collections) if c.name.startswith("Torso")]
    if spots:
        D.collections.move(D.collections.find(LAYER), max(spots) + 1)
