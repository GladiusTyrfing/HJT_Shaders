import bpy
import json
import numpy as np

AGENT = globals()["AGENT"]
GN = "GI Vertex Noise GN"
MOD = "GI Vertex Noise"
ATTR = "gi_vtx_noise"
VER = 1
INS = (("Noise", "NodeSocketImage", None), ("Tiling", "NodeSocketFloat", 1.0), ("Speed", "NodeSocketFloat", 0.0),
       ("Channel", "NodeSocketInt", 0), ("Scale", "NodeSocketFloat", 0.0), ("Offset", "NodeSocketFloat", 0.5),
       ("Transform Scale", "NodeSocketVector", (1.0, 1.0, 1.0)), ("Direction", "NodeSocketVector", (-1.0, -1.0, 1.0)),
       ("Vertex Channel", "NodeSocketInt", 4), ("Vertex Weight", "NodeSocketFloat", 1.0),
       ("FX Speed", "NodeSocketFloat", 1.0), ("FX Time Offset", "NodeSocketFloat", 0.0))
FX = (("FX Speed", "gi_fx_speed_delta", "v + 1.0"), ("FX Time Offset", "gi_fx_time_offset", "v"))


def noise_group():
    g = bpy.data.node_groups.get(GN)
    if g and g.get("gi_ver") == VER:
        return g
    g = fresh_group(GN, "GeometryNodeTree")
    g.is_modifier = True
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    for n, typ, d in INS:
        s = g.interface.new_socket(n, in_out="INPUT", socket_type=typ)
        if d is not None:
            s.default_value = d
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gi = g.nodes.new("NodeGroupInput")
    go = g.nodes.new("NodeGroupOutput")
    b = B(g, 0, 0)
    b.rowh = 200
    b.colw = 240
    G = gi.outputs
    b.new_frame("1 Planar view UV from the active camera (Monster_Necalevia VS): sv = (camera right, camera up) . "
                "(world P - object origin) / _TransformScale", rows=7, color=(0.2, 0.2, 0.2))
    so = b.new("GeometryNodeSelfObject")
    oi = b.new("GeometryNodeObjectInfo", "self", transform_space="ORIGINAL")
    b.link(so.outputs[0], oi.inputs["Object"])
    cam = b.new("GeometryNodeInputActiveCamera")
    ci = b.new("GeometryNodeObjectInfo", "camera", transform_space="ORIGINAL")
    b.link(cam.outputs[0], ci.inputs["Object"])
    pos = b.new("GeometryNodeInputPosition")
    tp = b.new("FunctionNodeTransformPoint", "object -> world")
    b.link(pos.outputs[0], tp.inputs["Vector"])
    b.link(oi.outputs["Transform"], tp.inputs["Transform"])
    d = b.v("SUBTRACT", tp.outputs[0], oi.outputs["Location"])
    axes = []
    for ax in ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0)):
        rv = b.new("FunctionNodeRotateVector", "camera right" if ax[0] else "camera up")
        b.put(rv.inputs["Vector"], ax)
        b.link(ci.outputs["Rotation"], rv.inputs["Rotation"])
        axes.append(rv.outputs[0])
    tx, ty, _ = b.sepxyz(G["Transform Scale"])
    sv = b.xyz(b.m("DIVIDE", b.v("DOT_PRODUCT", d, axes[0]), tx), b.m("DIVIDE", b.v("DOT_PRODUCT", d, axes[1]), ty), 0.0,
               label="sv")
    b.new_frame("2 Noise at sv * tiling + frac(t * speed) (live Effects speed / time offset by drivers), channel select",
                rows=7, color=(0.15, 0.2, 0.25))
    tm = b.new("GeometryNodeInputSceneTime")
    t = b.m("MULTIPLY_ADD", tm.outputs["Seconds"], G["FX Speed"], G["FX Time Offset"], label="effect time")
    f = b.m("FRACT", b.m("MULTIPLY", t, G["Speed"]))
    uv = b.v("ADD", b.v("SCALE", sv, scale=G["Tiling"]), b.xyz(f, f, 0.0), label="noise UV")
    it = b.new("GeometryNodeImageTexture", "noise", interpolation="Linear", extension="REPEAT")
    b.link(G["Noise"], it.inputs["Image"])
    b.link(uv, it.inputs["Vector"])
    sc = b.new("FunctionNodeSeparateColor")
    b.link(it.outputs["Color"], sc.inputs["Color"])
    nv = b.index_switch("FLOAT", G["Channel"], [sc.outputs[0], sc.outputs[1], sc.outputs[2], it.outputs["Alpha"]], "channel")
    b.new_frame("3 Vertex colour weight: channel 4 -> 1, else 1 - COLOR[ch] * weight (raw bytes)", rows=7,
                color=(0.22, 0.15, 0.2))
    ca = b.new("GeometryNodeInputNamedAttribute", "Col", data_type="FLOAT_COLOR")
    ca.inputs["Name"].default_value = "Col"
    vs = b.new("FunctionNodeSeparateColor")
    b.link(ca.outputs["Attribute"], vs.inputs["Color"])
    chs = [b.m("POWER", b.m("MAXIMUM", vs.outputs[i], 0.0), 1.0 / 2.2) for i in range(3)] + [vs.outputs[3], 0.0]
    wv = b.m("SUBTRACT", 1.0, b.m("MULTIPLY", b.index_switch("FLOAT", G["Vertex Channel"], chs, "vertex channel"),
                                  G["Vertex Weight"]), label="w")
    b.new_frame("4 Offset (n - offset) * scale * w along the object diagonal (Unity (1, 1, 1) = Blender (-1, -1, 1)), "
                "faces with gi_vtx_noise", rows=7, color=(0.25, 0.2, 0.12))
    k = b.m("MULTIPLY", b.m("MULTIPLY", b.m("SUBTRACT", nv, G["Offset"]), G["Scale"]), wv, label="offset")
    sel = b.new("GeometryNodeInputNamedAttribute", ATTR, data_type="BOOLEAN")
    sel.inputs["Name"].default_value = ATTR
    sp = b.new("GeometryNodeSetPosition")
    b.link(G["Geometry"], sp.inputs["Geometry"])
    b.link(sel.outputs["Attribute"], sp.inputs["Selection"])
    b.link(b.v("SCALE", G["Direction"], scale=k), sp.inputs["Offset"])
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
    idx = [i for i, m in enumerate(mats) if m and "gi_vtx_noise" in m]
    mod = o.modifiers.get(MOD)
    if not idx or o.get("gi_extra"):
        if mod:
            o.modifiers.remove(mod)
        if ATTR in me.attributes:
            me.attributes.remove(me.attributes[ATTR])
        continue
    cfg = json.loads(mats[idx[0]]["gi_vtx_noise"])
    img = bpy.data.images.get(cfg["image"])
    if img is None:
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
    grp = grp or noise_group()
    if not mod:
        mod = o.modifiers.new(MOD, "NODES")
        arm = next((i for i, m in enumerate(o.modifiers) if m.type == "ARMATURE"), -1)
        o.modifiers.move(o.modifiers.find(MOD), arm + 1)
    mod.node_group = grp
    ids = inputs(grp)
    vals = {"Noise": img, "Tiling": cfg["tiling"], "Speed": cfg["speed"], "Channel": cfg["channel"], "Scale": cfg["scale"],
            "Offset": cfg["offset"], "Transform Scale": tuple(cfg["transform"]), "Vertex Channel": cfg["vc_channel"],
            "Vertex Weight": cfg["vc_weight"]}
    for k, v in vals.items():
        getattr(mod.properties.inputs, ids[k]).value = v
    for name, prop, expr in FX:
        drive(o, mod, ids[name], prop, expr)
    out[o.name] = int(on.sum())
result = {"vertex_noise": out}
