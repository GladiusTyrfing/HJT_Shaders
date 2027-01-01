import bpy
import numpy as np

AGENT = globals()["AGENT"]
SHELL_GN = "GI Outline Hull GN"
OBJ_GN = "GI Outline GN"
SHELL_VER = 4
OBJ_VER = 2
MOD = "GI Outline"
NYX_MOD = "GI Nightsoul"
ATTR = "gi_outline_on"
SHELL_ATTR = "gi_shell_on"
NYX_ATTR = "gi_nightsoul_on"
PIVOT = "gi_nightsoul_pivot"
OF = "gs_outline_of"
SUFFIX = {MOD: "_Outline", NYX_MOD: "_Nightsoul"}
SKIP = ("Pupil", "Brow", "EyeStar", "EffectMesh")
MIRROR = ("gi_exp", "gi_eye_", "gi_head_", "gi_hs_", "gi_status_")
ON = bpy.context.scene.get("gi_outline_on", 1) > 0
col = bpy.data.collections[AGENT]


def src_name(o):
    return (o.get("hjt_src_name") or o.name).split(".")[0]


def pelvis_height(o):
    arm = o.find_armature()
    if arm is not None:
        bone = next((bn for bn in arm.data.bones if bn.name.endswith(" Pelvis")), None)
        if bone is not None:
            return (o.matrix_world.inverted() @ arm.matrix_world @ bone.head_local).z
    zs = [v[2] for v in o.bound_box]
    return min(zs) + 0.47 * (max(zs) - min(zs))


def ident(g, name):
    return next(i.identifier for i in g.interface.items_tree if getattr(i, "in_out", "") == "INPUT" and i.name == name)


def set_inputs(mod, values):
    for k, v in values.items():
        getattr(mod.properties.inputs, ident(mod.node_group, k)).value = v


def place(nodes, frame, x0):
    for nd, (x, y) in nodes.items():
        nd.parent = frame
        nd.location = (x0 + x, y)


def frame(g, label):
    f = g.nodes.new("NodeFrame")
    f.label = label
    f.label_size = 20
    return f


def smooth_hull(g, geo, f2, f3, x0):
    n, L = g.nodes, g.links.new
    mrg = n.new("GeometryNodeMergeByDistance")
    mrg.inputs["Distance"].default_value = 0.00001
    nrm = n.new("GeometryNodeInputNormal")
    pos = n.new("GeometryNodeInputPosition")
    near = n.new("GeometryNodeSampleNearest")
    near.domain = "POINT"
    smp = n.new("GeometryNodeSampleIndex")
    smp.data_type = "FLOAT_VECTOR"
    smp.domain = "POINT"
    store = n.new("GeometryNodeStoreNamedAttribute")
    store.data_type = "FLOAT_VECTOR"
    store.domain = "POINT"
    store.inputs["Name"].default_value = "gi_outline_normal"
    flip = n.new("GeometryNodeFlipFaces")
    place({mrg: (0, -260), nrm: (240, -420), pos: (240, -300), near: (480, -300), smp: (720, -260), store: (960, 0)}, f2, x0)
    place({flip: (0, 0)}, f3, x0 + 1240)
    L(geo, mrg.inputs["Geometry"])
    L(mrg.outputs["Geometry"], near.inputs["Geometry"])
    L(pos.outputs["Position"], near.inputs["Sample Position"])
    L(mrg.outputs["Geometry"], smp.inputs["Geometry"])
    L(nrm.outputs["Normal"], smp.inputs["Value"])
    L(near.outputs["Index"], smp.inputs["Index"])
    L(geo, store.inputs["Geometry"])
    L(smp.outputs["Value"], store.inputs["Value"])
    L(store.outputs["Geometry"], flip.inputs["Mesh"])
    return flip.outputs["Mesh"]


def shell_group():
    g = bpy.data.node_groups.get(SHELL_GN)
    if g and g.get("gi_ver") == SHELL_VER:
        return g
    g = fresh_group(SHELL_GN, "GeometryNodeTree")
    g.is_modifier = True
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    so = g.interface.new_socket("Slot Offset", in_out="INPUT", socket_type="NodeSocketInt")
    so.min_value = 0
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n, L = g.nodes, g.links.new
    f1 = frame(g, "1 Self shell faces (gi_shell_on: Blended hair draws its own shell, see-through)")
    f2 = frame(g, "2 Smoothed outline normal: weld, smooth normal, sample back")
    f3 = frame(g, "3 Flip, shell slots, join with the mesh")
    gi = n.new("NodeGroupInput")
    sel = n.new("GeometryNodeInputNamedAttribute")
    sel.data_type = "BOOLEAN"
    sel.inputs["Name"].default_value = SHELL_ATTR
    sep = n.new("GeometryNodeSeparateGeometry")
    sep.domain = "FACE"
    place({gi: (0, 0), sel: (0, -200), sep: (240, 0)}, f1, 0)
    L(gi.outputs["Geometry"], sep.inputs["Geometry"])
    L(sel.outputs["Attribute"], sep.inputs["Selection"])
    hull = smooth_hull(g, sep.outputs["Selection"], f2, f3, 520)
    mi = n.new("GeometryNodeInputMaterialIndex")
    add = n.new("FunctionNodeIntegerMath")
    add.operation = "ADD"
    smi = n.new("GeometryNodeSetMaterialIndex")
    jn = n.new("GeometryNodeJoinGeometry")
    go = n.new("NodeGroupOutput")
    gs = n.new("NodeGroupInput")
    for s in gs.outputs:
        s.hide = s.name not in ("Slot Offset", "")
    place({mi: (240, -220), gs: (240, -380), add: (480, -220), smi: (720, 0), jn: (960, 0), go: (1200, 0)}, f3, 1760)
    L(mi.outputs[0], add.inputs[0])
    L(gs.outputs["Slot Offset"], add.inputs[1])
    L(hull, smi.inputs["Geometry"])
    L(add.outputs[0], smi.inputs["Material Index"])
    L(smi.outputs["Geometry"], jn.inputs[0])
    L(gi.outputs["Geometry"], jn.inputs[0])
    L(jn.outputs[0], go.inputs[0])
    g["gi_ver"] = SHELL_VER
    return commit_group(g)


def object_group():
    g = bpy.data.node_groups.get(OBJ_GN)
    if g and g.get("gi_ver") == OBJ_VER:
        return g
    g = fresh_group(OBJ_GN, "GeometryNodeTree")
    g.is_modifier = True
    g.interface.new_socket("Source", in_out="INPUT", socket_type="NodeSocketObject")
    g.interface.new_socket("Faces", in_out="INPUT", socket_type="NodeSocketString")
    bs = g.interface.new_socket("Base Slots", in_out="INPUT", socket_type="NodeSocketInt")
    bs.min_value = 0
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n, L = g.nodes, g.links.new
    f1 = frame(g, "1 Live source mesh, its marked faces on its own material slots (not back-face or extra-pass copies)")
    f2 = frame(g, "2 Smoothed outline normal: weld, smooth normal, sample back")
    f3 = frame(g, "3 Inverted hull")
    gi = n.new("NodeGroupInput")
    oi = n.new("GeometryNodeObjectInfo")
    oi.transform_space = "RELATIVE"
    sel = n.new("GeometryNodeInputNamedAttribute")
    sel.data_type = "BOOLEAN"
    mi = n.new("GeometryNodeInputMaterialIndex")
    lt = n.new("FunctionNodeCompare")
    lt.data_type = "INT"
    lt.operation = "LESS_THAN"
    both = n.new("FunctionNodeBooleanMath")
    both.operation = "AND"
    sep = n.new("GeometryNodeSeparateGeometry")
    sep.domain = "FACE"
    place({gi: (0, 0), oi: (240, 0), sel: (240, -260), mi: (240, -420), lt: (480, -380), both: (720, -300),
           sep: (960, 0)}, f1, 0)
    L(gi.outputs["Source"], oi.inputs["Object"])
    L(gi.outputs["Faces"], sel.inputs["Name"])
    ins = [x for x in lt.inputs if x.enabled]
    L(mi.outputs[0], ins[0])
    L(gi.outputs["Base Slots"], ins[1])
    L(sel.outputs["Attribute"], both.inputs[0])
    L(lt.outputs[0], both.inputs[1])
    L(oi.outputs["Geometry"], sep.inputs["Geometry"])
    L(both.outputs[0], sep.inputs["Selection"])
    ln = n.new("ShaderNodeVectorMath")
    ln.operation = "LENGTH"
    dv = n.new("ShaderNodeMath")
    dv.operation = "DIVIDE"
    dv.inputs[1].default_value = 3.0 ** 0.5
    size = n.new("GeometryNodeStoreNamedAttribute")
    size.data_type = "FLOAT"
    size.domain = "POINT"
    size.inputs["Name"].default_value = "gi_outline_size"
    f4 = frame(g, "4 Source mesh scale, for the outline width")
    place({ln: (0, -200), dv: (240, -200), size: (480, 0)}, f4, 1240)
    L(oi.outputs["Scale"], ln.inputs[0])
    L(ln.outputs["Value"], dv.inputs[0])
    L(sep.outputs["Selection"], size.inputs["Geometry"])
    L(dv.outputs[0], size.inputs["Value"])
    hull = smooth_hull(g, size.outputs["Geometry"], f2, f3, 2000)
    go = n.new("NodeGroupOutput")
    place({go: (240, 0)}, f3, 3240)
    L(hull, go.inputs[0])
    g["gi_ver"] = OBJ_VER
    return commit_group(g)


SUB_OF = {MOD: "Outlines", NYX_MOD: "Nightsoul"}


def mirror_props(o, h):
    for k in [k for k in h.keys() if k.startswith(MIRROR) and k not in o.keys()]:
        h.driver_remove('["%s"]' % k)
        del h[k]
    for k in list(o.keys()):
        if not k.startswith(MIRROR):
            continue
        v = o[k]
        try:
            size = len(v)
            vals = [float(x) for x in v]
        except (TypeError, ValueError):
            size = 0
            if not isinstance(v, (int, float)):
                continue
        h[k] = vals if size else v
        for i in (range(size) if size else (None,)):
            fc = h.driver_add('["%s"]' % k, i) if i is not None else h.driver_add('["%s"]' % k)
            d = fc.driver
            d.type = "AVERAGE"
            while d.variables:
                d.variables.remove(d.variables[0])
            var = d.variables.new()
            var.type = "SINGLE_PROP"
            var.targets[0].id = o
            var.targets[0].data_path = '["%s"]%s' % (k, "" if i is None else "[%d]" % i)


def add_object(o, kind, slots, faces, nm):
    h = shells.take(old_shells, o, kind, SUFFIX[kind])
    if not h.users_collection:
        put_back(h, [(sub_col(col, SUB_OF[kind]), -1)])
    shells.set_slots(h, slots)
    h.visible_shadow = False
    h.matrix_world = o.matrix_world.copy()
    h.hide_viewport = o.hide_viewport
    h.hide_render = o.hide_render
    shells.same_eye(h, o)
    mirror_props(o, h)
    mod = shells.own_modifier(h, kind, object_group())
    set_inputs(mod, {"Source": o, "Faces": faces, "Base Slots": nm})
    return h, mod


def clear_mesh(o):
    me = o.data
    base = me.get("gi_base_slots")
    if base is not None and base <= len(me.materials):
        while len(me.materials) > base:
            me.materials.pop(index=len(me.materials) - 1)
    while len(me.materials) and (me.materials[-1] is None or me.materials[-1].get("gi_outline_of")):
        me.materials.pop(index=len(me.materials) - 1)
    me["gi_base_slots"] = len(me.materials)
    for k in (PIVOT,):
        if k in o.keys():
            del o[k]


def set_face_attr(me, name, on):
    if on.any():
        at = me.attributes.get(name) or me.attributes.new(name, "BOOLEAN", "FACE")
        at.data.foreach_set("value", on.tolist())
    elif name in me.attributes:
        me.attributes.remove(me.attributes[name])


def outlined_faces(o, me, nm, outl, nyx):
    on = np.zeros(len(me.polygons), bool)
    if not (any(outl) or any(nyx)) or o.get("gi_extra") or head_part(o) in SKIP:
        return on, on.copy(), on.copy()
    mi = np.zeros(len(me.polygons), np.int32)
    me.polygons.foreach_get("material_index", mi)
    idx = np.clip(mi, 0, max(nm - 1, 0))
    keep = np.ones(len(me.polygons), bool)
    ca = me.color_attributes.get("Col")
    if ca is not None and ca.domain == "CORNER" and len(ca.data) == len(me.loops):
        al = np.empty(len(me.loops) * 4, np.float32)
        ca.data.foreach_get("color", al)
        al = al.reshape(-1, 4)[:, 3]
        ls = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get("loop_start", ls)
        keep = np.maximum.reduceat(al, ls) > 0.5 / 255.0
    mats = list(me.materials[:nm])
    has = np.array([x is not None for x in outl], bool)
    self_ = np.array([x is not None and bool(m) and bool(m.get("gi_shell_self")) for m, x in zip(mats, outl)], bool)
    shell = self_[idx] & keep
    obj = (has & ~self_)[idx] & keep
    non = np.array([x is not None for x in nyx], bool)[idx] & keep
    return obj, shell, non


old_shells = shells.claim(col, (NYX_MOD, MOD), OBJ_GN)
out = {}
for o in [o for o in col.all_objects if o.type == "MESH" and not o.get(OF)]:
    me = o.data
    clear_mesh(o)
    nm = len(me.materials)
    outl = [bpy.data.materials.get(m.get("gi_outline_mat", "")) if m else None for m in me.materials]
    nyx = [bpy.data.materials.get(m.get("gi_nightsoul_mat", "")) if m else None for m in me.materials]
    obj, shell, non = outlined_faces(o, me, nm, outl, nyx)
    set_face_attr(me, ATTR, obj)
    set_face_attr(me, SHELL_ATTR, shell)
    set_face_attr(me, NYX_ATTR, non)
    mod = o.modifiers.get(MOD)
    if shell.any():
        for m, om in zip(list(me.materials[:nm]), outl):
            me.materials.append(m if om is not None and m.get("gi_shell_self") else None)
        if not mod:
            before = next((i for i, m in enumerate(o.modifiers) if m.name.startswith(("GI Back Faces", "GI Extra Pass"))), len(o.modifiers))
            mod = o.modifiers.new(MOD, "NODES")
            o.modifiers.move(o.modifiers.find(MOD), before)
        mod.node_group = shell_group()
        set_inputs(mod, {"Slot Offset": nm})
        mod.show_viewport = ON
        mod.show_render = ON
    elif mod:
        o.modifiers.remove(mod)
    made = []
    if obj.any():
        h, hmod = add_object(o, MOD, outl, ATTR, nm)
        hmod.show_viewport = ON
        hmod.show_render = ON
        made.append(h.name)
    if non.any():
        h, _ = add_object(o, NYX_MOD, nyx, NYX_ATTR, nm)
        h[PIVOT] = float(pelvis_height(o))
        made.append(h.name)
    if made or shell.any():
        out[o.name] = {"outline": int(obj.sum()), "self_shell": int(shell.sum()), "nightsoul": int(non.sum()),
                       "objects": made}
for h in old_shells.values():
    shells.drop(h)
for c in [c for c in col.children if c.get("hjt_sub") == "Nightsoul" and not c.all_objects]:
    bpy.data.collections.remove(c)
old = bpy.data.node_groups.get(SHELL_GN)
if old is not None and old.users == 0:
    bpy.data.node_groups.remove(old)
result = {"outlined": out}
