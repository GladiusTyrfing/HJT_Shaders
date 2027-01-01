import bmesh
import bpy
import numpy as np
from mathutils import Matrix

AGENT = globals().get("AGENT", "Ellen")
MOD = "ZZZ Outline"
BACK_MOD = "ZZZ Back Faces"
GN = "ZZZ Outline Hull GN"
OLD_GN = "ZZZ Live Hull GN"
OUTLINE_GN = "ZZZ Outline GN"
OUTLINE_VER = 6
SIZE = "zzz_outline_size"
SUFFIX = {MOD: "_Outline", BACK_MOD: "_BackFaces"}
SLOTS = 16
PIN = "zzz_rim_pin"
NUV = "zzz_outline_uv1"
on = bool(bpy.context.scene.get("zzz_outline_on", 1))
agent_col = bpy.data.collections[AGENT]


def clear_old(o):
    me = o.data
    for name in (MOD, BACK_MOD):
        mod = o.modifiers.get(name)
        if mod:
            o.modifiers.remove(mod)
    for k in ("zzz_outline_on", PIN, NUV):
        if k in me.attributes:
            me.attributes.remove(me.attributes[k])
    while len(me.materials) and (me.materials[-1] is None or me.materials[-1].get("zzz_outline_of")):
        me.materials.pop(index=len(me.materials) - 1)


def keys(co):
    return np.round(co / 1e-5).astype(np.int64)


def smooth_normals(me, keep):
    nv, nl, nf = len(me.vertices), len(me.loops), len(me.polygons)
    co = np.zeros((nv, 3))
    me.vertices.foreach_get("co", co.ravel())
    cv = np.zeros(nl, dtype=np.int64)
    me.loops.foreach_get("vertex_index", cv)
    cn = np.zeros((nl, 3))
    me.corner_normals.foreach_get("vector", cn.ravel())
    mi = np.zeros(nf, dtype=np.int64)
    me.polygons.foreach_get("material_index", mi)
    lt = np.zeros(nf, dtype=np.int64)
    me.polygons.foreach_get("loop_total", lt)
    used = np.repeat(np.isin(mi, list(keep)), lt)
    return keys(co), cv[used], cn[used]


def plain_copy(me):
    t = me.copy()
    for k in ("custom_normal", "zzz_outline_on", "sharp_face", PIN, NUV):
        if k in t.attributes:
            t.attributes.remove(t.attributes[k])
    return t


def read_tangents(t):
    nl = len(t.loops)
    tg = np.zeros((nl, 3)); n = np.zeros((nl, 3)); s = np.zeros(nl)
    t.calc_tangents(uvmap=t.uv_layers[0].name)
    t.loops.foreach_get("tangent", tg.ravel())
    t.loops.foreach_get("normal", n.ravel())
    t.loops.foreach_get("bitangent_sign", s)
    t.free_tangents()
    return tg, n, s


def tangents(t):
    if all(p.loop_total <= 4 for p in t.polygons):
        return read_tangents(t)
    nl = len(t.loops)
    tri = t.copy()
    tri.attributes.new("zzz_corner", "INT", "CORNER").data.foreach_set("value", np.arange(nl, dtype=np.int32))
    bm = bmesh.new()
    bm.from_mesh(tri)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bm.to_mesh(tri)
    bm.free()
    back = np.zeros(len(tri.loops), dtype=np.int32)
    tri.attributes["zzz_corner"].data.foreach_get("value", back)
    tg, _, s = read_tangents(tri)
    bpy.data.meshes.remove(tri)
    n = np.zeros((nl, 3))
    t.corner_normals.foreach_get("vector", n.ravel())
    ot = np.zeros((nl, 3)); os_ = np.ones(nl)
    ot[back] = tg
    os_[back] = s
    ot -= n * (ot * n).sum(1)[:, None]
    ot /= np.linalg.norm(ot, axis=1, keepdims=True) + 1e-12
    return ot, n, os_


def bake_uv1(me, src_keys, src_cv, src_cn):
    t = plain_copy(me)
    nv, nl = len(t.vertices), len(t.loops)
    co = np.zeros((nv, 3))
    t.vertices.foreach_get("co", co.ravel())
    allk = np.concatenate([src_keys, keys(co)])
    _, inv = np.unique(allk, axis=0, return_inverse=True)
    inv = inv.ravel()
    acc = np.zeros((inv.max() + 1, 3))
    np.add.at(acc, inv[src_cv], src_cn)
    acc /= np.linalg.norm(acc, axis=1, keepdims=True) + 1e-12
    tg, n, s = tangents(t)
    cv = np.zeros(nl, dtype=np.int64)
    t.loops.foreach_get("vertex_index", cv)
    bpy.data.meshes.remove(t)
    ns = acc[inv[len(src_keys):][cv]]
    bt = s[:, None] * np.cross(n, tg)
    uv = np.stack([(ns * tg).sum(1), (ns * bt).sum(1)], 1)
    w = (ns * n).sum(1)
    ln = np.linalg.norm(uv, axis=1)
    fix = (w < 0) | (ln > 1)
    uv[fix] /= ln[fix, None] + 1e-12
    a = me.attributes.new(NUV, "FLOAT_VECTOR", "CORNER")
    a.data.foreach_set("vector", np.concatenate([uv, np.zeros((nl, 1))], 1).astype(np.float32).ravel())
    return int(fix.sum())


def pin_rims(me, keep, fold=0.5):
    col = me.color_attributes.get("Col")
    if not col or col.domain != "CORNER":
        return 0
    hm = plain_copy(me)
    bm = bmesh.new()
    bm.from_mesh(hm)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index not in keep], context="FACES")
    bm.to_mesh(hm)
    bm.free()
    nv, nl, nf = len(hm.vertices), len(hm.loops), len(hm.polygons)
    co = np.zeros((nv, 3))
    hm.vertices.foreach_get("co", co.ravel())
    wk, wid = np.unique(keys(co), axis=0, return_inverse=True)
    wid = wid.ravel()
    cv = np.zeros(nl, dtype=np.int64)
    hm.loops.foreach_get("vertex_index", cv)
    ls = np.zeros(nf, dtype=np.int64)
    hm.polygons.foreach_get("loop_start", ls)
    lt = np.zeros(nf, dtype=np.int64)
    hm.polygons.foreach_get("loop_total", lt)
    fn = np.zeros((nf, 3))
    hm.polygons.foreach_get("normal", fn.ravel())
    bpy.data.meshes.remove(hm)
    edges = {}
    for f in range(nf):
        w = wid[cv[ls[f]:ls[f] + lt[f]]]
        for i in range(lt[f]):
            a, b = int(w[i]), int(w[(i + 1) % lt[f]])
            if a != b:
                edges.setdefault((min(a, b), max(a, b)), []).append(f)
    adj = {}
    for fs in edges.values():
        for f in fs:
            adj.setdefault(f, set()).update(fs)
    pins = set()
    for (a, b), fs in edges.items():
        if len(fs) != 1:
            continue
        f = fs[0]
        near = set(adj.get(f, ()))
        for g in list(near):
            near |= adj.get(g, set())
        near.discard(f)
        if any(float(fn[g] @ fn[f]) < fold for g in near):
            pins.update((a, b))
    if not pins:
        return 0
    pk = {tuple(k) for k in wk[sorted(pins)]}
    sco = np.zeros((len(me.vertices), 3))
    me.vertices.foreach_get("co", sco.ravel())
    mark = np.array([tuple(k) in pk for k in keys(sco)], dtype=np.float32)
    me.attributes.new(PIN, "FLOAT", "POINT").data.foreach_set("value", mark)
    return len(pins)


def enabled_in(n, k):
    return [s for s in n.inputs if s.enabled][k]


def outline_group():
    old = bpy.data.node_groups.get(OUTLINE_GN)
    if old and old.get("zzz_ver") == OUTLINE_VER:
        return old
    g = bpy.data.node_groups.new(OUTLINE_GN + " (new)", "GeometryNodeTree")
    g.is_modifier = True
    it = g.interface
    it.new_socket("Source", in_out="INPUT", socket_type="NodeSocketObject")
    it.new_socket("Back Faces", in_out="INPUT", socket_type="NodeSocketBool")
    for nm in ("Rim Pins", "Baked Normal", "Has UV3"):
        it.new_socket(nm, in_out="INPUT", socket_type="NodeSocketBool")
    for i in range(SLOTS):
        it.new_socket("Slot %d" % i, in_out="INPUT", socket_type="NodeSocketMaterial")
    it.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = g.nodes, g.links.new
    frames = {}

    def frame(name, x):
        f = N.new("NodeFrame")
        f.label = name
        f.label_size = 20
        frames[name] = (f, x)
        return name

    def node(t, fr, dx, dy, **kw):
        n = N.new(t)
        for k, v in kw.items():
            setattr(n, k, v)
        f, x = frames[fr]
        n.parent = f
        n.location = (x + dx, dy)
        return n

    def gin(fr, dx, dy, names):
        n = node("NodeGroupInput", fr, dx, dy)
        for s in n.outputs:
            s.hide = s.name not in names and s.name != ""
        return n

    def named(fr, dx, dy, name, dt):
        n = node("GeometryNodeInputNamedAttribute", fr, dx, dy, data_type=dt)
        n.inputs["Name"].default_value = name
        return n

    def store(fr, dx, dy, name, dt, dom, geo, val):
        n = node("GeometryNodeStoreNamedAttribute", fr, dx, dy, data_type=dt, domain=dom)
        n.inputs["Name"].default_value = name
        L(geo, n.inputs["Geometry"])
        L(val, n.inputs["Value"])
        return n

    def remove(fr, dx, dy, geo, name):
        n = node("GeometryNodeRemoveAttribute", fr, dx, dy)
        n.inputs["Name"].default_value = name
        L(geo, n.inputs["Geometry"])
        return n

    def switch(fr, dx, dy, t, cond, a, b):
        n = node("GeometryNodeSwitch", fr, dx, dy, input_type=t)
        L(cond, n.inputs["Switch"])
        L(a, n.inputs["False"])
        L(b, n.inputs["True"])
        return n

    slot_names = ["Slot %d" % i for i in range(SLOTS)]
    frame("Source Mesh", 0)
    frame("Hull Faces", 600)
    frame("Rim Pins", 1500)
    frame("Outline Normal", 2300)
    frame("Back Faces", 1500)
    frame("Model Size", 3300)
    frame("Output", 5100)

    gs = gin("Source Mesh", 0, 0, {"Source"})
    oi = node("GeometryNodeObjectInfo", "Source Mesh", 240, 0, transform_space="RELATIVE")
    L(gs.outputs["Source"], oi.inputs["Object"])
    src = oi.outputs["Geometry"]

    gk = gin("Hull Faces", 0, 300, set(slot_names))
    sw = node("GeometryNodeIndexSwitch", "Hull Faces", 500, 300, data_type="BOOLEAN")
    while len(sw.index_switch_items) < SLOTS:
        sw.index_switch_items.new()
    for i in range(SLOTS):
        c = node("FunctionNodeCompare", "Hull Faces", 260, 300 - i * 40, data_type="MATERIAL", operation="NOT_EQUAL")
        c.hide = True
        L(gk.outputs[slot_names[i]], enabled_in(c, 0))
        L(c.outputs[0], sw.inputs[i + 1])
    mi = node("GeometryNodeInputMaterialIndex", "Hull Faces", 260, 400)
    L(mi.outputs[0], sw.inputs["Index"])
    nk = node("FunctionNodeBooleanMath", "Hull Faces", 700, 300, operation="NOT")
    L(sw.outputs[0], nk.inputs[0])
    dl = node("GeometryNodeDeleteGeometry", "Hull Faces", 700, 0, domain="FACE", mode="ALL")
    L(src, dl.inputs["Geometry"])
    L(nk.outputs[0], dl.inputs["Selection"])
    hull = dl.outputs[0]

    pin = named("Rim Pins", 0, -200, PIN, "FLOAT")
    colr = named("Rim Pins", 0, -380, "Col", "FLOAT_COLOR")
    sep = node("FunctionNodeSeparateColor", "Rim Pins", 220, -380)
    L(colr.outputs["Attribute"], sep.inputs[0])
    keepw = node("ShaderNodeMath", "Rim Pins", 220, -200, operation="SUBTRACT")
    keepw.inputs[0].default_value = 1.0
    L(pin.outputs["Attribute"], keepw.inputs[1])
    rr = node("ShaderNodeMath", "Rim Pins", 420, -260, operation="MULTIPLY")
    L(sep.outputs[0], rr.inputs[0])
    L(keepw.outputs[0], rr.inputs[1])
    cmb = node("FunctionNodeCombineColor", "Rim Pins", 600, -300)
    L(rr.outputs[0], cmb.inputs[0])
    L(sep.outputs[1], cmb.inputs[1])
    L(sep.outputs[2], cmb.inputs[2])
    L(sep.outputs[3], cmb.inputs[3])
    st = store("Rim Pins", 600, 0, "Col", "BYTE_COLOR", "CORNER", hull, cmb.outputs[0])
    gp = gin("Rim Pins", 400, -120, {"Rim Pins"})
    s1 = switch("Rim Pins", 800, 0, "GEOMETRY", gp.outputs["Rim Pins"], hull, st.outputs[0])

    nuv = named("Outline Normal", 0, -200, NUV, "FLOAT_VECTOR")
    su = store("Outline Normal", 220, 0, "UV1", "FLOAT2", "CORNER", s1.outputs[0], nuv.outputs["Attribute"])
    gn = gin("Outline Normal", 220, -200, {"Baked Normal"})
    s2 = switch("Outline Normal", 420, 0, "GEOMETRY", gn.outputs["Baked Normal"], s1.outputs[0], su.outputs[0])
    r = s2.outputs[0]
    for k, nm in enumerate(("custom_normal", "sharp_face", "zzz_outline_on", PIN, NUV)):
        r = remove("Outline Normal", 600 + k * 30, -k * 60, r, nm).outputs[0]
    ff0 = node("GeometryNodeFlipFaces", "Outline Normal", 800, 0)
    L(r, ff0.inputs["Mesh"])

    gz = gin("Model Size", 0, -200, {"Source"})
    oz = node("GeometryNodeObjectInfo", "Model Size", 200, -200, transform_space="RELATIVE")
    L(gz.outputs["Source"], oz.inputs["Object"])
    ln = node("ShaderNodeVectorMath", "Model Size", 400, -200, operation="LENGTH")
    L(oz.outputs["Scale"], ln.inputs[0])

    def calc(dx, dy, op, a, c, label):
        n = node("ShaderNodeMath", "Model Size", dx, dy, operation=op)
        n.label = label
        for s, v in zip(n.inputs, (a, c)):
            if isinstance(v, float):
                s.default_value = v
            else:
                L(v, s)
        return n.outputs[0]

    scale = calc(600, -200, "DIVIDE", ln.outputs["Value"], 3.0 ** 0.5, "scale")
    small = calc(800, -200, "LESS_THAN", scale, 0.04, "metres saved as cm")
    large = calc(800, -400, "GREATER_THAN", scale, 25.0, "cm saved as metres")
    unit = calc(1200, -200, "POWER", 100.0, calc(1000, -200, "SUBTRACT", small, large, ""), "file unit")
    sz = store("Model Size", 1600, 0, SIZE, "FLOAT", "POINT", ff0.outputs[0], calc(1400, -200, "MULTIPLY", scale, unit, "model size"))
    outline_geo = sz.outputs[0]

    bn = node("GeometryNodeInputNormal", "Back Faces", 0, -900)
    neg = node("ShaderNodeVectorMath", "Back Faces", 200, -900, operation="SCALE")
    neg.inputs["Scale"].default_value = -1.0
    L(bn.outputs["Normal"], neg.inputs[0])
    sb = store("Back Faces", 400, -700, "zzz_back_normal", "FLOAT_VECTOR", "CORNER", hull, neg.outputs["Vector"])
    fb = node("GeometryNodeFlipFaces", "Back Faces", 600, -700)
    L(sb.outputs[0], fb.inputs["Mesh"])
    smn = node("GeometryNodeSetMeshNormal", "Back Faces", 800, -700, mode="FREE", domain="CORNER")
    L(fb.outputs[0], smn.inputs["Mesh"])
    L(named("Back Faces", 600, -900, "zzz_back_normal", "FLOAT_VECTOR").outputs["Attribute"], smn.inputs["Custom Normal"])
    uv3 = named("Back Faces", 800, -950, "UV3", "FLOAT_VECTOR")
    s0 = store("Back Faces", 1000, -700, "UV0", "FLOAT2", "CORNER", smn.outputs[0], uv3.outputs["Attribute"])
    g3 = gin("Back Faces", 1000, -950, {"Has UV3"})
    s3 = switch("Back Faces", 1200, -700, "GEOMETRY", g3.outputs["Has UV3"], smn.outputs[0], s0.outputs[0])
    r = s3.outputs[0]
    for k, nm in enumerate(("zzz_back_normal", "zzz_outline_on", PIN, NUV)):
        r = remove("Back Faces", 1400 + k * 30, -700 - k * 60, r, nm).outputs[0]
    back_geo = r

    gb = gin("Output", 0, -200, {"Back Faces"})
    so = switch("Output", 220, 0, "GEOMETRY", gb.outputs["Back Faces"], outline_geo, back_geo)
    go = node("NodeGroupOutput", "Output", 440, 0)
    L(so.outputs[0], go.inputs[0])
    g["zzz_ver"] = OUTLINE_VER
    if old:
        old.user_remap(g)
        bpy.data.node_groups.remove(old)
    g.name = OUTLINE_GN
    return g


def set_inputs(mod, values):
    for item in mod.node_group.interface.items_tree:
        if getattr(item, "in_out", None) == "INPUT" and item.name in values:
            getattr(mod.properties.inputs, item.identifier).value = values[item.name]


def drop(h):
    me = h.data
    bpy.data.objects.remove(h)
    if me and me.users == 0:
        bpy.data.meshes.remove(me)


def add_outline(o, name, slots, back, flags=None):
    h = was.pop((o.name, name), None)
    if h is not None and h.data.users > 1:
        h.data = h.data.copy()
    if h is not None and h["zzz_outline_of"] != o.name:
        h.name = o.name + SUFFIX[name]
    if h is None:
        h = bpy.data.objects.new(o.name + SUFFIX[name], bpy.data.meshes.new(o.data.name + SUFFIX[name]))
        put_back(h, [(sub_col(agent_col, "Outlines"), -1)])
    if len(h.data.materials) != len(slots):
        h.data.materials.clear()
        for _ in slots:
            h.data.materials.append(None)
    for s, m in zip(h.material_slots, slots):
        s.link = "OBJECT"
        s.material = m
    h["zzz_outline_of"] = o.name
    h["zzz_roles"] = ""
    for k in ("zzz_hs_nocast", "zzz_light_id"):
        if k in o.keys():
            h[k] = o[k]
        elif k in h.keys():
            del h[k]
    h.visible_shadow = False
    h.matrix_basis = Matrix.Identity(4)
    h.hide_viewport = o.hide_viewport
    h.hide_render = o.hide_render
    same_eye(h, o)
    mod = h.modifiers.get(name)
    if mod is None:
        mod = h.modifiers.new(name, "NODES")
        mod.show_expanded = False
    grp = outline_group()
    if mod.node_group != grp:
        mod.node_group = grp
    vals = {"Slot %d" % i: None for i in range(len(slots), SLOTS)}
    vals.update({"Source": o, "Back Faces": back})
    vals.update(flags or {})
    for i, m in enumerate(slots[:SLOTS]):
        vals["Slot %d" % i] = m
    set_inputs(mod, vals)
    return h, mod


def make_backfaces(o):
    me = o.data
    flags = [m if m and m.get("zzz_backuv") else None for m in me.materials]
    if not any(flags):
        return None
    mi = np.zeros(len(me.polygons), dtype=np.int64)
    me.polygons.foreach_get("material_index", mi)
    n = int(np.isin(mi, [i for i, m in enumerate(flags) if m]).sum())
    if not n:
        return None
    h, _ = add_outline(o, BACK_MOD, flags, True, {"Has UV3": "UV3" in me.uv_layers})
    h["zzz_backfaces"] = 1
    return (n, "UV3" if "UV3" in me.uv_layers else "UV0")


def drawn_part(h):
    for mod in h.modifiers:
        if mod.type == "NODES" and mod.node_group and mod.node_group.name in (OUTLINE_GN, GN, OLD_GN):
            for item in mod.node_group.interface.items_tree:
                if getattr(item, "in_out", None) == "INPUT" and item.name == "Source":
                    return getattr(mod.properties.inputs, item.identifier).value
    return bpy.data.objects.get(h["zzz_outline_of"])


was = {}
parts = parts_of(agent_col)
own = {o.name for o in parts}
rows = []
for h in bpy.data.objects:
    if h.library is None and h.get("zzz_outline_of") and not h.get("zzz_through"):
        src = drawn_part(h)
        if src and src.name in own:
            rows.append((src.name != h["zzz_outline_of"], h.name, src.name))
        elif (src is None or not src.users_collection) and (h["zzz_outline_of"] in own or h.name in agent_col.all_objects):
            rows.append((True, h.name, None))
for _other, name, src in sorted(rows, key=lambda r: r[:2]):
    h = bpy.data.objects[name]
    k = (src, BACK_MOD if h.get("zzz_backfaces") else MOD)
    if src is None or k in was:
        drop(h)
    else:
        was[k] = h
g = bpy.data.node_groups.get(GN)
out = {}
pinned = {}
over = {}
for o in parts:
    if "hair_proxy" in o.get("zzz_roles", "").split(","):
        continue
    clear_old(o)
    me = o.data
    outl = [bpy.data.materials.get(m.get("zzz_outline_mat", "")) if m and m.get("zzz_outline", 0) else None for m in me.materials]
    if not any(outl):
        continue
    if len(outl) > SLOTS and any(outl[SLOTS:]):
        over[o.name] = len(outl)
    keep = {i for i, m in enumerate(outl) if m}
    baked = "UV1" not in me.uv_layers and len(me.uv_layers) > 0
    if baked:
        bake_uv1(me, *smooth_normals(me, keep))
    pinned[o.name] = pin_rims(me, keep)
    _, mod = add_outline(o, MOD, outl, False, {"Rim Pins": bool(pinned[o.name]), "Baked Normal": baked})
    mod.show_viewport = on
    mod.show_render = on
    mi = np.zeros(len(me.polygons), dtype=np.int64)
    me.polygons.foreach_get("material_index", mi)
    out[o.name] = int(np.isin(mi, list(keep)).sum())


backs = {}
for o in parts:
    if "hair_proxy" in o.get("zzz_roles", "").split(","):
        continue
    r = make_backfaces(o)
    if r:
        backs[o.name] = r
out["back_faces"] = backs
for o in was.values():
    drop(o)
if g and g.users == 0:
    bpy.data.node_groups.remove(g)
og = bpy.data.node_groups.get(OLD_GN)
if og and og.users == 0:
    bpy.data.node_groups.remove(og)
for m in bpy.data.materials:
    if m.get("zzz_outline_of") and m.use_fake_user:
        m.use_fake_user = False
result = {"outline_objects": out, "rim_pins": {k: v for k, v in pinned.items() if v}}
if over:
    result["slots_over_%d" % SLOTS] = over
