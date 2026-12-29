import bpy
from mathutils import Vector

AGENT = globals().get("AGENT", "Ellen")
agent_col = bpy.data.collections[AGENT]
MOD = "ZZZ Through Hair"
GN = "ZZZ Through Hair GN"
GN_VER = 4
SUFFIX = "_ThroughHair"
OWN = ("zzz_outline_of", "zzz_roles", "zzz_through", "zzz_backfaces", "zzz_keep", "zzz_st_front")
MAT_DROP = ("zzz_outline_mat", "zzz_through_mat", "zzz_keep_outline", "zzz_built", "zzz_user_changed", "gs_key")


def roles(o):
    return o.get("zzz_roles", "").split(",")


def is_eye(m):
    return bool(m) and "eye" in m.get("zzz_stages", "").split(",")


def is_brow(m):
    return bool(m) and (face_part(m.name) == "brows" or is_eye(m))


def copy_group():
    old = bpy.data.node_groups.get(GN)
    if old and old.get("zzz_ver") == GN_VER:
        return old
    g = bpy.data.node_groups.new(GN + " (new)", "GeometryNodeTree")
    g.is_modifier = True
    g.interface.new_socket("Source", in_out="INPUT", socket_type="NodeSocketObject")
    g.interface.new_socket("Material Slots", in_out="INPUT", socket_type="NodeSocketInt")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    L = g.links.new

    def node(t, frame, x, y, **kw):
        n = g.nodes.new(t)
        for k, v in kw.items():
            setattr(n, k, v)
        n.parent = frame
        n.location = (x, y)
        return n

    def frame(label):
        f = g.nodes.new("NodeFrame")
        f.label = label
        f.label_size = 20
        return f

    def given(frame, x, y, name):
        n = node("NodeGroupInput", frame, x, y)
        for s in n.outputs:
            s.hide = s.name != name
        return n.outputs[name]

    f1, f2 = frame("Live Mesh"), frame("Chosen Materials Only")
    oi = node("GeometryNodeObjectInfo", f1, 220, 0, transform_space="RELATIVE")
    L(given(f1, 0, 0, "Source"), oi.inputs["Object"])
    mi = node("GeometryNodeInputMaterialIndex", f2, 560, -400)
    pw = node("ShaderNodeMath", f2, 760, -400, operation="POWER")
    pw.inputs[0].default_value = 2.0
    L(mi.outputs[0], pw.inputs[1])
    dv = node("ShaderNodeMath", f2, 960, -300, operation="DIVIDE")
    L(given(f2, 560, -260, "Material Slots"), dv.inputs[0])
    L(pw.outputs[0], dv.inputs[1])
    fl = node("ShaderNodeMath", f2, 1160, -300, operation="FLOOR")
    L(dv.outputs[0], fl.inputs[0])
    md = node("ShaderNodeMath", f2, 1360, -300, operation="MODULO")
    L(fl.outputs[0], md.inputs[0])
    md.inputs[1].default_value = 2.0
    no = node("ShaderNodeMath", f2, 1560, -300, operation="LESS_THAN")
    L(md.outputs[0], no.inputs[0])
    no.inputs[1].default_value = 0.5
    dl = node("GeometryNodeDeleteGeometry", f2, 1760, 0, domain="FACE", mode="ALL")
    L(oi.outputs["Geometry"], dl.inputs["Geometry"])
    L(no.outputs[0], dl.inputs["Selection"])
    go = node("NodeGroupOutput", None, 2020, 0)
    L(dl.outputs[0], go.inputs[0])
    g["zzz_ver"] = GN_VER
    if old:
        old.user_remap(g)
        bpy.data.node_groups.remove(old)
    g.name = GN
    return g


def shader_node(t):
    return next((n for n in t.nodes if n.type == "GROUP" and is_avatar_tree(n.node_tree)), None) if t else None


def copy_material(mat):
    for m in [m for m in bpy.data.materials if m.get("zzz_through") and m.get("zzz_outline_of") == mat.name]:
        bpy.data.materials.remove(m)
    if shader_node(mat.node_tree) is None:
        return None
    om = mat.copy()
    om.name = mat.name.split(".")[0] + SUFFIX
    om.use_fake_user = False
    for k in MAT_DROP:
        if k in om.keys():
            del om[k]
    om["zzz_outline_of"] = mat.name
    om["zzz_through"] = 1
    mat["zzz_through_mat"] = om.name
    om["zzz_outline"] = 0
    om["zzz_backuv"] = 0
    t = om.node_tree
    g = shader_node(t)
    name, stages = avatar_name([k for k in mat.get("zzz_stages", "").split(",") if k] + ["through"])
    make = globals().get("MAKE_SHADER")
    if make is not None:
        make(name, stages, False)
    om["zzz_stages"] = ",".join(stages)
    vals = {}
    for s in g.inputs:
        if not s.is_linked and hasattr(s, "default_value"):
            v = s.default_value
            vals[s.name] = tuple(v) if hasattr(v, "__len__") and not isinstance(v, str) else v
    links = [(l.from_socket, l.to_socket.name) for l in t.links if l.to_node == g]
    g.node_tree = bpy.data.node_groups[name]
    g.label = name
    for k, v in vals.items():
        s = g.inputs.get(k)
        if s is not None and not s.is_linked:
            try:
                s.default_value = v
            except (TypeError, ValueError, AttributeError):
                pass
    for a, k in links:
        if k in g.inputs and not g.inputs[k].is_linked:
            t.links.new(a, g.inputs[k])
    out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
    t.links.new(g.outputs["Shader"], out.inputs["Surface"])
    t.links.new(g.outputs["Displacement"], out.inputs["Displacement"])
    om.surface_render_method = "BLENDED"
    om.use_transparency_overlap = True
    om.displacement_method = "DISPLACEMENT"
    return om


def copy_props(src, h):
    for d in list(h.animation_data.drivers) if h.animation_data else ():
        h.animation_data.drivers.remove(d)
    for k in [k for k in h.keys() if k.startswith("zzz_") and k not in OWN and k not in src.keys()]:
        del h[k]
    for k in src.keys():
        if k.startswith("zzz_") and k not in OWN:
            v = src[k]
            h[k] = v.to_list() if hasattr(v, "to_list") else v
    drivers = [d for d in src.animation_data.drivers if d.data_path.startswith('["zzz_')] if src.animation_data else []
    if drivers:
        anim = h.animation_data or h.animation_data_create()
        for d in drivers:
            anim.drivers.from_existing(src_driver=d)


def set_inputs(mod, values):
    for item in mod.node_group.interface.items_tree:
        if getattr(item, "in_out", None) == "INPUT" and item.name in values:
            getattr(mod.properties.inputs, item.identifier).value = values[item.name]


def drawn_part(h):
    mod = h.modifiers.get(MOD)
    if mod and mod.node_group:
        for item in mod.node_group.interface.items_tree:
            if getattr(item, "in_out", None) == "INPUT" and item.name == "Source":
                return getattr(mod.properties.inputs, item.identifier).value
    return bpy.data.objects.get(h["zzz_outline_of"])


def drop(h):
    me = h.data
    bpy.data.objects.remove(h)
    if me and me.users == 0:
        bpy.data.meshes.remove(me)


def follow(h, o):
    for k in ("hide_viewport", "hide_render"):
        h.driver_remove(k)
        d = h.driver_add(k).driver
        d.type = "AVERAGE"
        v = d.variables.new()
        v.targets[0].id = o
        v.targets[0].data_path = k
    for i in range(3):
        h.driver_remove("location", i)
        if "zzz_head_fwd" not in o.keys():
            continue
        d = h.driver_add("location", i).driver
        d.type = "SCRIPTED"
        a, b = d.variables.new(), d.variables.new()
        a.name, b.name = "a", "b"
        a.type = "TRANSFORMS"
        a.targets[0].id = o
        a.targets[0].transform_type = "LOC_" + "XYZ"[i]
        a.targets[0].transform_space = "WORLD_SPACE"
        b.targets[0].id = o
        b.targets[0].data_path = '["zzz_head_fwd"][%d]' % i
        d.expression = "a + b * 0.01"


def helper(o, h, suffix):
    if h is None:
        h = bpy.data.objects.new(o.name + suffix, bpy.data.meshes.new(o.data.name + suffix))
        put_back(h, [(sub_col(agent_col, "Outlines"), -1)])
    if h.data.users > 1:
        h.data = h.data.copy()
    h["zzz_outline_of"] = o.name
    h["zzz_through"] = 1
    h["zzz_roles"] = ""
    h.visible_shadow = False
    h.matrix_basis.identity()
    return h


def add_mod(h, name, group, values):
    mod = h.modifiers.get(name) or h.modifiers.new(name, "NODES")
    mod.show_expanded = False
    if mod.node_group != group:
        mod.node_group = group
    set_inputs(mod, values)


def live_copy(o, mats, h):
    slots = [mats.get(m.name) if m else None for m in o.data.materials]
    h = helper(o, h, SUFFIX)
    if len(h.data.materials) != len(slots):
        h.data.materials.clear()
        for _ in slots:
            h.data.materials.append(None)
    for s, m in zip(h.material_slots, slots):
        s.link = "OBJECT"
        s.material = m
    copy_props(o, h)
    follow(h, o)
    same_eye(h, o)
    h.visible_raycast = False
    add_mod(h, MOD, copy_group(), {"Source": o, "Material Slots": sum(1 << i for i, m in enumerate(slots) if m)})
    return h


def eye_box():
    lo, hi = [1e9] * 3, [-1e9] * 3
    for o in brows:
        head = [Vector(o["zzz_head_" + k]) for k in ("pos", "side", "fwd", "up")] if "zzz_head_pos" in o.keys() else None
        if head is None:
            continue
        ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
        me = ev.to_mesh()
        slots = {i for i, m in enumerate(o.data.materials) if is_brow(m)}
        for v in {i for p in me.polygons if p.material_index in slots for i in p.vertices}:
            q = ev.matrix_world @ me.vertices[v].co - head[0]
            for k in range(3):
                x = q.dot(head[k + 1])
                lo[k], hi[k] = min(lo[k], x), max(hi[k], x)
        ev.to_mesh_clear()
    return (lo, hi) if lo[0] < hi[0] else None


def drop_old_map(hairs):
    for o in hairs:
        old = o.modifiers.get("ZZZ See Through")
        if old:
            o.modifiers.remove(old)
        for k in ("zzz_st_min", "zzz_st_size", "zzz_st_depth", "zzz_st_drange"):
            if k in o.keys():
                del o[k]
        for m in o.data.materials:
            for x in (m, bpy.data.materials.get(m.get("zzz_outline_mat", "")) if m else None):
                for n in [n for n in x.node_tree.nodes if n.get("zzz_st")] if x and x.node_tree else ():
                    x.node_tree.nodes.remove(n)
    name = "ZZZ See Through Mask " + AGENT
    for img in [i for i in bpy.data.images if i.name == name or i.name.startswith(name + " ")]:
        if img.users == 0:
            bpy.data.images.remove(img)
    g = bpy.data.node_groups.get("ZZZ See Through Mask")
    if g and g.users == 0:
        bpy.data.node_groups.remove(g)


parts = list(parts_of(agent_col))
own = {o.name for o in parts}
hairs = [o for o in parts if "seethrough" in roles(o)]
brows = [o for o in parts if any(is_brow(m) for m in o.data.materials)] if hairs else []
front = {o.name for o in hairs}
box = eye_box()
for o in [o for o in agent_col.all_objects if o.type == "MESH" and not o.get("zzz_through")]:
    if box and (o.get("zzz_outline_of") or o.name) in front:
        o["zzz_st_front"] = 1.0
        o["zzz_st_lo"] = [v - 0.02 for v in box[0]]
        o["zzz_st_hi"] = [v + 0.02 for v in box[1]]
        o.visible_raycast = False
    elif "zzz_st_front" in o.keys():
        del o["zzz_st_front"]
        o.visible_raycast = True
drop_old_map(hairs + [o for o in bpy.data.objects if o.type == "MESH" and o.get("zzz_outline_of") in front])
was = {}
for name in [h.name for h in bpy.data.objects if h.library is None and h.get("zzz_through")]:
    h = bpy.data.objects[name]
    src = drawn_part(h)
    if src and src in brows and src.name not in was:
        was[src.name] = h
    elif src is None or not src.users_collection or src.name in own:
        if h["zzz_outline_of"] in own or h.name in agent_col.all_objects:
            drop(h)
mats = {}
for m in {m for o in brows for m in o.data.materials if is_brow(m)}:
    om = copy_material(m)
    if om:
        mats[m.name] = om
made = [live_copy(o, mats, was.pop(o.name, None)).name for o in brows if any(m and m.name in mats for m in o.data.materials)]
for h in was.values():
    drop(h)
result = {"hair": sorted(front), "live": made} if made else {"skipped": "no Hair_T or no eyebrows", "hair": sorted(front)}
