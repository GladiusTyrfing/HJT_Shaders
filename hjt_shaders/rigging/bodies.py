import importlib
import re

from .. import core
from . import metarig


_NO_RIG = set()


class Body:
    def __init__(self, tag, bones, missing):
        self.tag = tag
        self.name = tag
        self.bones = bones
        self.missing = missing

    def __repr__(self):
        return "Body(%s, %d bones, missing %s)" % (self.tag, len(self.bones), self.missing)


def rig_data(game_id):
    if not game_id or game_id in _NO_RIG:
        return None
    name = "%s.profiles.%s.rig" % (core.__package__, game_id)
    try:
        return importlib.import_module(name).FLAVOUR
    except ModuleNotFoundError as e:
        if not name.startswith(e.name or name):
            raise
        _NO_RIG.add(game_id)
        return None


def _under(bone, tag):
    return any(p.name.startswith(tag + " ") for p in bone.parent_recursive)


def _whole_fingers(arm, tag, bones, rd):
    for f in metarig.FINGERS:
        for a in ("", "2"):
            for s in metarig.SIDES:
                chain = ["%s%s.0%d%s" % (f, a, i, s) for i in (1, 2, 3)]
                if all(m in bones for m in chain[:2]):
                    continue
                for m in chain:
                    bones.pop(m, None)
                spare = {m: g for g, m in rd.FINGER_SPARE.items() if m in chain and g in arm.data.bones and _under(arm.data.bones[g], tag)}
                if all(m in spare for m in chain[:2]):
                    bones.update(spare)


def find_bodies(arm, rd):
    names = set(arm.data.bones.keys())
    rx = re.compile(rd.BODY_PREFIX)
    tags = sorted({m.group(1) for m in (rx.match(n) for n in names) if m})
    out = []
    for tag in tags:
        bones = {}
        for suffix, meta in rd.BODY_MAP.items():
            game = "%s %s" % (tag, suffix)
            if game in names and meta not in bones:
                bones[meta] = game
        for game, meta in rd.BODY_ALSO.items():
            if game in names and meta not in bones and _under(arm.data.bones[game], tag):
                bones[meta] = game
        for s in metarig.SIDES:
            if not all(b + s in bones for b in metarig.SECOND_ARM):
                bones = {m: g for m, g in bones.items() if not (metarig.is_second(m) and m.endswith(s))}
        _whole_fingers(arm, tag, bones, rd)
        missing = [m for m in rd.REQUIRED if m not in bones]
        if len(missing) < len(rd.REQUIRED):
            out.append(Body(tag, bones, missing))
    return out


def complete(bodies):
    return [b for b in bodies if not b.missing]


def is_hull(o):
    return any("outline_of" in k for k in o.keys())


def hull_sources(o):
    out = {o[k] for k in o.keys() if "outline_of" in k and isinstance(o[k], str)}
    if not out:
        return out
    for m in o.modifiers:
        if m.type != "NODES" or m.node_group is None:
            continue
        for it in m.node_group.interface.items_tree:
            if it.item_type == "SOCKET" and it.in_out == "INPUT" and it.socket_type == "NodeSocketObject":
                src = getattr(getattr(m.properties.inputs, it.identifier, None), "value", None)
                if src is not None:
                    out.add(src.name)
    return out


def bone_owner(arm, bodies):
    tags = [b.tag for b in bodies]
    out = {}
    for bone in arm.data.bones:
        b = bone
        while b is not None:
            t = next((i for i, p in enumerate(tags) if b.name == p or b.name.startswith(p + " ")), None)
            if t is not None:
                out[bone.name] = t
                break
            b = b.parent
    return out


def meshes_of(col, arm, bodies, deep=False):
    tags = [b.tag + " " for b in bodies]
    out = {b.tag: [] for b in bodies}
    owner = bone_owner(arm, bodies) if deep else {}
    for o in core.part_meshes(col):
        if is_hull(o) or not any(m.type == "ARMATURE" and m.object == arm for m in o.modifiers):
            continue
        idx = {}
        for g in o.vertex_groups:
            t = owner.get(g.name) if deep else next((i for i, p in enumerate(tags) if g.name.startswith(p)), None)
            if t is not None:
                idx[g.index] = t
        if not idx:
            continue
        count = [0] * len(tags)
        for v in o.data.vertices:
            for g in v.groups:
                t = idx.get(g.group)
                if t is not None and g.weight > 0.001:
                    count[t] += 1
        best = max(range(len(tags)), key=count.__getitem__)
        if count[best]:
            out[bodies[best].tag].append(o)
    return out


def _part_names(objs):
    srcs = [re.sub(r"\.\d+$", "", core.src_name(o)) for o in objs]
    clear = [n for n in srcs if not core.unclear_name(n)]
    return clear or [n.rsplit("_Model_", 1)[-1] for n in srcs]


def _common(names):
    parts = [n.split("_") for n in names]
    if not parts:
        return ""
    head = []
    for tokens in zip(*parts):
        if any(t != tokens[0] for t in tokens):
            break
        head.append(tokens[0])
    return "_".join(head)


def name_bodies(col, arm, bodies):
    if len(bodies) == 1:
        bodies[0].name = col.name
        return bodies
    groups = meshes_of(col, arm, bodies)
    names = [_common(_part_names(groups.get(b.tag) or ())) for b in bodies]
    for b, n in zip(bodies, names):
        b.name = n if n and names.count(n) == 1 else "%s %s" % (col.name, b.tag)
    return bodies


def foreign_rig(arm):
    if arm.get("game_rigify") or any(n.startswith(("DEF-", "ORG-", "MCH-")) for n in arm.data.bones.keys()):
        return "This model was rigged by another tool; re-import it to use the HJT rig"
    return None
