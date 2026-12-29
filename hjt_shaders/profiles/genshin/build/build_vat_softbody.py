import bpy
import json
import numpy as np

AGENT = globals()["AGENT"]
GN = "GI VAT Soft Body GN"
DEC = "GI VAT Decode GN"
MOD = "GI VAT Soft Body"
ATTR = "gi_vat"
VER = 1
IMG = "NodeSocketImage"
FL = "NodeSocketFloat"
VEC = "NodeSocketVector"
BO = "NodeSocketBool"
INS = (("Position A", IMG, None), ("Position B", IMG, None), ("Rotation", IMG, None), ("Frame Count", FL, 1.0),
       ("Houdini FPS", FL, 30.0), ("Speed", FL, 1.0), ("Current Frame", FL, 0.0), ("Auto Playback", BO, True),
       ("Interframe Blend", BO, True), ("VAT Scale", FL, 1.0), ("Bound Min", VEC, (0.0, 0.0, 0.0)),
       ("Bound Max", VEC, (0.0, 0.0, 0.0)), ("FX Speed", FL, 1.0), ("FX Time Offset", FL, 0.0))
FX = (("FX Speed", "gi_fx_speed_delta", "v + 1.0"), ("FX Time Offset", "gi_fx_time_offset", "v"))


def fresh(name, socks, outs):
    g = fresh_group(name, "GeometryNodeTree")
    for n, typ, d in socks:
        s = g.interface.new_socket(n, in_out="INPUT", socket_type=typ)
        if d is not None:
            s.default_value = d
    for n, typ in outs:
        g.interface.new_socket(n, in_out="OUTPUT", socket_type=typ)
    return g, g.nodes.new("NodeGroupInput"), g.nodes.new("NodeGroupOutput")


def decode_group():
    g, gi, go = fresh(DEC, (("Position A", IMG, None), ("Position B", IMG, None), ("Rotation", IMG, None),
                            ("UV", VEC, (0.0, 0.0, 0.0)), ("Bound Min", VEC, (0.0, 0.0, 0.0)),
                            ("Bound Max", VEC, (0.0, 0.0, 0.0))), (("Offset", VEC), ("Normal", VEC)))
    b = B(g, 0, 0)
    b.rowh = 200
    b.colw = 240
    G = gi.outputs
    b.new_frame("1 Sample the three VAT textures at the frame row (closest texel)", rows=5, color=(0.2, 0.2, 0.2))
    tex = {}
    for k in ("Position A", "Position B", "Rotation"):
        it = b.new("GeometryNodeImageTexture", k, interpolation="Closest", extension="REPEAT")
        b.link(G[k], it.inputs["Image"])
        b.link(G["UV"], it.inputs["Vector"])
        tex[k] = it.outputs["Color"]
    b.new_frame("2 Position: (A * 255 << 8 | B * 255) / 65535 * (max - min) + min", rows=5, color=(0.15, 0.2, 0.25))
    hi = b.v("FLOOR", b.v("MULTIPLY_ADD", tex["Position A"], (255.0, 255.0, 255.0), (0.5, 0.5, 0.5)), label="high byte")
    lo = b.v("FLOOR", b.v("MULTIPLY_ADD", tex["Position B"], (255.0, 255.0, 255.0), (0.5, 0.5, 0.5)), label="low byte")
    u16 = b.v("SCALE", b.v("MULTIPLY_ADD", hi, (256.0, 256.0, 256.0), lo), scale=1.0 / 65535.0, label="16 bit")
    pos = b.v("MULTIPLY_ADD", u16, b.v("SUBTRACT", G["Bound Max"], G["Bound Min"]), G["Bound Min"], label="tangent offset")
    b.link(pos, go.inputs["Offset"])
    b.new_frame("3 Normal: normalize(rot * 2 - 1)", rows=5, color=(0.22, 0.15, 0.2))
    rot = b.v("NORMALIZE", b.v("MULTIPLY_ADD", tex["Rotation"], (2.0, 2.0, 2.0), (-1.0, -1.0, -1.0)), label="tangent normal")
    b.link(rot, go.inputs["Normal"])
    organize(g, b, go)
    return commit_group(g)


def vat_group():
    g = bpy.data.node_groups.get(GN)
    if g and g.get("gi_ver") == VER and bpy.data.node_groups.get(DEC):
        return g
    dec = decode_group()
    g, gi, go = fresh(GN, (("Geometry", "NodeSocketGeometry", None),) + INS, (("Geometry", "NodeSocketGeometry"),))
    g.is_modifier = True
    b = B(g, 0, 0)
    b.rowh = 200
    b.colw = 240
    G = gi.outputs
    b.new_frame("1 Frame rows: auto = frac(t * speed * fps / N) * N, manual = _CurrentFrame (VAT Soft Hair VS)",
                rows=9, color=(0.2, 0.2, 0.2))
    tm = b.new("GeometryNodeInputSceneTime")
    t = b.m("MULTIPLY_ADD", tm.outputs["Seconds"], G["FX Speed"], G["FX Time Offset"], label="effect time")
    n = G["Frame Count"]
    pn = b.m("MULTIPLY", b.m("FRACT", b.m("DIVIDE", b.m("MULTIPLY", b.m("MULTIPLY", t, G["Speed"]), G["Houdini FPS"]), n)), n,
             label="playhead")
    a_cur = b.m("FLOOR", pn, label="auto frame")
    a_next = b.m("MODULO", b.m("ADD", a_cur, 1.0), n, label="auto next")
    a_bl = b.m("MULTIPLY", b.m("FRACT", pn), b.m("GREATER_THAN", a_next, 1e-5), label="auto blend")
    cf = G["Current Frame"]
    m_next = b.m("MODULO", b.m("FLOOR", cf), n, label="manual next")
    m_cur = b.m("MODULO", b.m("SUBTRACT", b.m("FLOOR", cf), 1.0), n, label="manual frame")
    cur = b.switch("FLOAT", G["Auto Playback"], m_cur, a_cur, "frame")
    nxt = b.switch("FLOAT", G["Auto Playback"], m_next, a_next, "next frame")
    bl = b.switch("FLOAT", G["Auto Playback"], b.m("FRACT", cf), a_bl, "blend")
    bl = b.switch("FLOAT", G["Interframe Blend"], 0.0, bl, "interframe")
    b.new_frame("2 Rows at UV1 - frame / N, decoded and blended between this frame and the next", rows=9,
                color=(0.15, 0.2, 0.25))
    uv1 = b.new("GeometryNodeInputNamedAttribute", "UV1", data_type="FLOAT_VECTOR")
    uv1.inputs["Name"].default_value = "UV1"
    res = []
    for k, f in (("this frame", cur), ("next frame", nxt)):
        uv = b.v("SUBTRACT", uv1.outputs["Attribute"], b.xyz(0.0, b.m("DIVIDE", f, n), 0.0), label=k + " row")
        d = b.new("GeometryNodeGroup", k)
        d.node_tree = dec
        for s in ("Position A", "Position B", "Rotation", "Bound Min", "Bound Max"):
            b.link(G[s], d.inputs[s])
        b.link(uv, d.inputs["UV"])
        res.append(d)
    off = b.new("ShaderNodeMix", "offset", data_type="VECTOR")
    b.put(off.inputs[0], bl)
    b.link(res[0].outputs["Offset"], off.inputs[4])
    b.link(res[1].outputs["Offset"], off.inputs[5])
    rn = b.new("ShaderNodeMix", "normal", data_type="VECTOR")
    b.put(rn.inputs[0], bl)
    b.link(res[0].outputs["Normal"], rn.inputs[4])
    b.link(res[1].outputs["Normal"], rn.inputs[5])
    b.new_frame("3 Skinned tangent frame: T from UV0, N from the mesh, B = cross(N, T); "
                "Unity's B is -B here (one mirror between Unity and Blender)", rows=9, color=(0.22, 0.15, 0.2))
    nrm = b.new("GeometryNodeInputNormal")
    uv0 = b.new("GeometryNodeInputNamedAttribute", "UV0", data_type="FLOAT_VECTOR")
    uv0.inputs["Name"].default_value = "UV0"
    tg = b.new("GeometryNodeUVTangent")
    b.link(uv0.outputs["Attribute"], tg.inputs["UV"])
    cap = b.new("GeometryNodeCaptureAttribute", "rest frame", domain="CORNER")
    cap.capture_items.new("VECTOR", "Normal")
    cap.capture_items.new("VECTOR", "Tangent")
    b.link(G["Geometry"], cap.inputs[0])
    b.link(nrm.outputs["Normal"], cap.inputs["Normal"])
    b.link(tg.outputs["Tangent"], cap.inputs["Tangent"])
    nn = b.v("NORMALIZE", cap.outputs["Normal"], label="N")
    tt = b.v("NORMALIZE", b.v("SUBTRACT", cap.outputs["Tangent"],
                              b.v("SCALE", nn, scale=b.v("DOT_PRODUCT", nn, cap.outputs["Tangent"]))), label="T")
    bb = b.v("CROSS_PRODUCT", nn, tt, label="B")

    def basis(v, label):
        x, y, z = b.sepxyz(v)
        return b.v("ADD", b.v("ADD", b.v("SCALE", tt, scale=x), b.v("SCALE", bb, scale=b.m("MULTIPLY", y, -1.0))),
                   b.v("SCALE", nn, scale=z), label=label)
    b.new_frame("4 Move by offset * _VATScale and set the VAT normal, only on faces with gi_vat", rows=9,
                color=(0.25, 0.2, 0.12))
    sel = b.new("GeometryNodeInputNamedAttribute", ATTR, data_type="BOOLEAN")
    sel.inputs["Name"].default_value = ATTR
    move = b.v("SCALE", basis(off.outputs[1], "object offset"), scale=G["VAT Scale"])
    vn = b.v("NORMALIZE", basis(rn.outputs[1], "object normal"))
    keep = b.new("GeometryNodeInputNormal", "own normal")
    sn = b.new("GeometryNodeSetMeshNormal", "VAT normal", mode="FREE", domain="CORNER")
    b.link(cap.outputs[0], sn.inputs["Mesh"])
    b.link(b.switch("VECTOR", sel.outputs["Attribute"], keep.outputs["Normal"], vn, "VAT faces"), sn.inputs["Custom Normal"])
    sp = b.new("GeometryNodeSetPosition")
    b.link(sn.outputs[0], sp.inputs["Geometry"])
    b.link(sel.outputs["Attribute"], sp.inputs["Selection"])
    b.link(move, sp.inputs["Offset"])
    b.link(sp.outputs[0], go.inputs[0])
    organize(g, b, go)
    g["gi_ver"] = VER
    return commit_group(g)


def inputs(g):
    return {i.name: i.identifier for i in g.interface.items_tree
            if getattr(i, "item_type", "") == "SOCKET" and i.in_out == "INPUT"}


def drive(o, mod, ident, prop, expr):
    p = getattr(mod.properties.inputs, ident)
    path = p.path_from_id("value")
    o.driver_remove(path)
    if prop not in o.keys():
        o[prop] = 0.0
    dr = o.driver_add(path).driver
    dr.type = "SCRIPTED"
    var = dr.variables.new()
    var.name = "v"
    var.type = "SINGLE_PROP"
    var.targets[0].id = o
    var.targets[0].data_path = '["%s"]' % prop
    dr.expression = expr


grp = None
out = {}
for o in list(bpy.data.collections[AGENT].all_objects):
    if o.type != "MESH" or o.get("gs_outline_of"):
        continue
    me = o.data
    mats = list(me.materials)
    idx = [i for i, m in enumerate(mats) if m and "gi_vat_softbody" in m]
    mod = o.modifiers.get(MOD)
    if not idx or o.get("gi_extra"):
        if mod:
            o.modifiers.remove(mod)
        if ATTR in me.attributes:
            me.attributes.remove(me.attributes[ATTR])
        continue
    cfg = json.loads(mats[idx[0]]["gi_vat_softbody"])
    imgs = [bpy.data.images.get(n) for n in cfg["images"]]
    if not all(imgs) or "UV1" not in me.uv_layers or "UV0" not in me.uv_layers:
        continue
    mi = np.zeros(len(me.polygons), np.int32)
    me.polygons.foreach_get("material_index", mi)
    on = np.isin(mi, idx)
    at = me.attributes.get(ATTR)
    if at is not None and (at.domain != "FACE" or at.data_type != "BOOLEAN"):
        me.attributes.remove(at)
        at = None
    at = at or me.attributes.new(ATTR, "BOOLEAN", "FACE")
    at.data.foreach_set("value", on.tolist())
    grp = grp or vat_group()
    if not mod:
        mod = o.modifiers.new(MOD, "NODES")
        arm = next((i for i, m in enumerate(o.modifiers) if m.type == "ARMATURE"), -1)
        o.modifiers.move(o.modifiers.find(MOD), arm + 1)
    mod.node_group = grp
    ids = inputs(grp)
    vals = {"Position A": imgs[0], "Position B": imgs[1], "Rotation": imgs[2], "Frame Count": max(cfg["frames"], 1.0),
            "Houdini FPS": cfg["fps"], "Speed": cfg["speed"], "Current Frame": cfg["frame"], "Auto Playback": cfg["auto"],
            "Interframe Blend": cfg["interp"], "VAT Scale": cfg["scale"], "Bound Min": tuple(cfg["min"]),
            "Bound Max": tuple(cfg["max"])}
    for k, v in vals.items():
        getattr(mod.properties.inputs, ids[k]).value = v
    for name, prop, expr in FX:
        drive(o, mod, ids[name], prop, expr)
    out[o.name] = int(on.sum())
result = {"vat_softbody": out}
