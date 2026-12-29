import bpy
import numpy as np

AGENT = globals()["AGENT"]
GN = "GI Depth Offset GN"
MOD = "GI Depth Offset"
ATTR = "gi_depth_bias"
VER = 1
DEPTH_STEP = 2.0 ** -24


def offset_group():
    g = bpy.data.node_groups.get(GN)
    if g and g.get("gi_ver") == VER:
        return g
    g = fresh_group(GN, "GeometryNodeTree")
    g.is_modifier = True
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    s = g.interface.new_socket("Near Clip", in_out="INPUT", socket_type="NodeSocketFloat")
    s.default_value = 0.1
    s.min_value = 0.001
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n = g.nodes
    f1 = n.new("NodeFrame")
    f1.label = ("1 Game polygon offset (_PolygonOffsetUnit, per face attribute gi_depth_bias): depth step "
                "units * 2^-24 in reversed Z, as a view distance units * step * z^2 / near")
    f2 = n.new("NodeFrame")
    f2.label = ("2 Move each point toward the active camera along its view ray: same place on screen, drawn in "
                "front like the game's depth bias")
    gi = n.new("NodeGroupInput")
    cam = n.new("GeometryNodeInputActiveCamera")
    oi = n.new("GeometryNodeObjectInfo")
    oi.transform_space = "RELATIVE"
    pos = n.new("GeometryNodeInputPosition")
    bias = n.new("GeometryNodeInputNamedAttribute")
    bias.data_type = "FLOAT"
    bias.inputs["Name"].default_value = ATTR
    to = n.new("ShaderNodeVectorMath")
    to.operation = "SUBTRACT"
    z = n.new("ShaderNodeVectorMath")
    z.operation = "LENGTH"
    dirn = n.new("ShaderNodeVectorMath")
    dirn.operation = "NORMALIZE"
    zz = n.new("ShaderNodeMath")
    zz.operation = "MULTIPLY"
    k = n.new("ShaderNodeMath")
    k.operation = "MULTIPLY"
    k.inputs[1].default_value = -DEPTH_STEP
    kn = n.new("ShaderNodeMath")
    kn.operation = "DIVIDE"
    d = n.new("ShaderNodeMath")
    d.operation = "MULTIPLY"
    half = n.new("ShaderNodeMath")
    half.operation = "MULTIPLY"
    half.inputs[1].default_value = 0.5
    lim = n.new("ShaderNodeMath")
    lim.operation = "MINIMUM"
    pos0 = n.new("ShaderNodeMath")
    pos0.operation = "MAXIMUM"
    pos0.inputs[1].default_value = 0.0
    sc = n.new("ShaderNodeVectorMath")
    sc.operation = "SCALE"
    sp = n.new("GeometryNodeSetPosition")
    go = n.new("NodeGroupOutput")
    lay = {gi: (f1, 0, 0), cam: (f1, 0, -200), oi: (f1, 200, -200), pos: (f1, 200, -420), bias: (f1, 200, -560),
           to: (f1, 420, -260), z: (f1, 640, -260), zz: (f1, 860, -260), k: (f1, 640, -560), kn: (f1, 860, -560),
           d: (f1, 1080, -400), half: (f1, 1080, -200), lim: (f1, 1300, -320), pos0: (f1, 1520, -320),
           dirn: (f2, 1760, -160), sc: (f2, 1980, -260), sp: (f2, 2200, 0), go: (f2, 2420, 0)}
    for nd, (fr, x, y) in lay.items():
        nd.parent = fr
        nd.location = (x, y)
    L = g.links.new
    L(cam.outputs["Active Camera"], oi.inputs["Object"])
    L(oi.outputs["Location"], to.inputs[0])
    L(pos.outputs["Position"], to.inputs[1])
    L(to.outputs["Vector"], z.inputs[0])
    L(to.outputs["Vector"], dirn.inputs[0])
    L(z.outputs["Value"], zz.inputs[0])
    L(z.outputs["Value"], zz.inputs[1])
    L(bias.outputs["Attribute"], k.inputs[0])
    L(k.outputs[0], kn.inputs[0])
    L(gi.outputs["Near Clip"], kn.inputs[1])
    L(zz.outputs[0], d.inputs[0])
    L(kn.outputs[0], d.inputs[1])
    L(z.outputs["Value"], half.inputs[0])
    L(d.outputs[0], lim.inputs[0])
    L(half.outputs[0], lim.inputs[1])
    L(lim.outputs[0], pos0.inputs[0])
    L(dirn.outputs["Vector"], sc.inputs[0])
    L(pos0.outputs[0], sc.inputs["Scale"])
    L(gi.outputs["Geometry"], sp.inputs["Geometry"])
    L(sc.outputs["Vector"], sp.inputs["Offset"])
    L(sp.outputs["Geometry"], go.inputs[0])
    g["gi_ver"] = VER
    return commit_group(g)


grp = None
out = {}
for o in list(bpy.data.collections[AGENT].all_objects):
    if o.type != "MESH" or o.get("gs_outline_of"):
        continue
    me = o.data
    vals = np.array([float(m.get("gi_depth_bias", 0.0)) if m else 0.0 for m in me.materials] or [0.0], np.float32)
    mod = o.modifiers.get(MOD)
    per = np.zeros(len(me.polygons), np.float32)
    if (vals < 0).any() and not o.get("gi_extra"):
        mi = np.zeros(len(me.polygons), np.int32)
        me.polygons.foreach_get("material_index", mi)
        per = vals[np.clip(mi, 0, len(vals) - 1)]
    if not (per < 0).any():
        if mod:
            o.modifiers.remove(mod)
        if ATTR in me.attributes:
            me.attributes.remove(me.attributes[ATTR])
        continue
    grp = grp or offset_group()
    at = me.attributes.get(ATTR) or me.attributes.new(ATTR, "FLOAT", "FACE")
    at.data.foreach_set("value", per.tolist())
    if not mod:
        mod = o.modifiers.new(MOD, "NODES")
        arm = next((i for i, m in enumerate(o.modifiers) if m.type == "ARMATURE"), -1)
        o.modifiers.move(o.modifiers.find(MOD), arm + 1)
    mod.node_group = grp
    out[o.name] = float(per.min())
result = {"depth_offset": out}
