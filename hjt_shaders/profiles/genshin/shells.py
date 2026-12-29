import bpy

OF = "gs_outline_of"
KIND = "gi_shell_kind"
OUTLINE = "GI Outline"
GROUPS = ("GI Outline GN", "GI Shell Fur GN", "GI Hair Mask GN")
OWN_KEYS = ("gi_shell_fur_of", "gi_hair_mask_of")


def modifier(h, kind, group):
    return h.modifiers.get(kind) or next(
        (m for m in h.modifiers if m.type == "NODES" and m.node_group and m.node_group.name == group), None)


def source(mod):
    if mod is None or mod.node_group is None:
        return None
    key = next((i.identifier for i in mod.node_group.interface.items_tree
                if getattr(i, "in_out", "") == "INPUT" and i.name == "Source"), None)
    return getattr(getattr(mod.properties.inputs, key, None), "value", None) if key else None


def shell_source(h):
    for m in h.modifiers:
        if m.type == "NODES" and m.node_group and m.node_group.name in GROUPS:
            src = source(m)
            if src is not None:
                return src
    return bpy.data.objects.get(h.get(OF, ""))


def pairs(parts):
    names = {o.name for o in parts}
    out = []
    for h in bpy.data.objects:
        if h.library is None and h.type == "MESH" and h.get(OF):
            src = shell_source(h)
            if src is not None and src.name in names:
                out.append((h, src))
    return out


def outline_mods(parts):
    mods = [o.modifiers.get(OUTLINE) for o in parts]
    for h, _src in pairs(parts):
        if h.get(KIND, OUTLINE if h.modifiers.get(OUTLINE) else "") == OUTLINE:
            mods.append(modifier(h, OUTLINE, GROUPS[0]))
    return [m for m in mods if m is not None]


def drop(h):
    me = h.data
    bpy.data.objects.remove(h)
    if me is not None and me.users == 0:
        bpy.data.meshes.remove(me)


def claim(col, kinds, group, of=OF):
    inside = {o.name for o in col.all_objects}
    own = {o.name for o in col.all_objects if o.type == "MESH" and not o.get(OF)}
    rows = []
    for h in bpy.data.objects:
        if h.library is not None or not h.get(of) or (of == OF and any(h.get(k) for k in OWN_KEYS)):
            continue
        kind = h.get(KIND) or next((k for k in kinds if h.modifiers.get(k)), kinds[-1])
        mod = modifier(h, kind, group)
        src = source(mod)
        if src is not None:
            owner = src.name if src.name in own else None
            gone = not src.users_collection
        else:
            owner = h[of] if h[of] in own else None
            gone = owner is None and h[of] not in bpy.data.objects and (mod is not None or h.name in inside)
        if owner or gone:
            rows.append((owner is None, owner != h[of], h.name, owner, kind))
    found = {}
    for _none, _other, name, owner, kind in sorted(rows, key=lambda r: r[:3]):
        h = bpy.data.objects[name]
        if owner is None or (owner, kind) in found:
            drop(h)
        else:
            found[(owner, kind)] = h
    return found


def take(found, o, kind, suffix, of=OF):
    h = found.pop((o.name, kind), None)
    if h is None:
        h = bpy.data.objects.new(o.name + suffix, bpy.data.meshes.new(o.data.name + suffix))
    else:
        if h.data.users > 1:
            h.data = h.data.copy()
        if h[of] != o.name:
            h.name = o.name + suffix
            h.data.name = o.data.name + suffix
    h[OF] = o.name
    h[of] = o.name
    h[KIND] = kind
    return h


def same_eye(h, o):
    try:
        h.hide_set(o.hide_get())
    except RuntimeError:
        pass


def own_modifier(h, kind, group):
    mod = modifier(h, kind, group.name)
    if mod is None:
        mod = h.modifiers.new(kind, "NODES")
        mod.show_expanded = False
    if mod.node_group != group:
        mod.node_group = group
    return mod


def set_slots(h, mats):
    me = h.data
    while len(me.materials) > len(mats):
        me.materials.pop(index=len(me.materials) - 1)
    while len(me.materials) < len(mats):
        me.materials.append(None)
    for s, m in zip(h.material_slots, mats):
        if s.link != "OBJECT":
            s.link = "OBJECT"
        if s.material != m:
            s.material = m
