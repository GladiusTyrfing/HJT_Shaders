import bpy

AGENT = globals()["AGENT"]
GN = "GI Hide Cloak GN"
MOD = "GI Hide Cloak"
VER = 1


def cloak_group():
    g = bpy.data.node_groups.get(GN)
    if g and g.get("gi_ver") == VER:
        return g
    g = fresh_group(GN, "GeometryNodeTree")
    g.is_modifier = True
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Material", in_out="INPUT", socket_type="NodeSocketMaterial")
    g.interface.new_socket("Hide", in_out="INPUT", socket_type="NodeSocketBool")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n = g.nodes
    f1 = n.new("NodeFrame")
    f1.label = "1 Cloak faces: this material, every corner with UV1 not zero (game _HideCloak)"
    f2 = n.new("NodeFrame")
    f2.label = "2 Hidden while Hide is on (the game collapses those vertices)"
    gi = n.new("NodeGroupInput")
    uv1 = n.new("GeometryNodeInputNamedAttribute")
    uv1.data_type = "FLOAT_VECTOR"
    uv1.inputs["Name"].default_value = "UV1"
    ln = n.new("ShaderNodeVectorMath")
    ln.operation = "LENGTH"
    gt = n.new("ShaderNodeMath")
    gt.operation = "GREATER_THAN"
    gt.inputs[1].default_value = 1e-4
    ev = n.new("GeometryNodeFieldOnDomain")
    ev.domain = "CORNER"
    ev.data_type = "FLOAT"
    al = n.new("ShaderNodeMath")
    al.operation = "GREATER_THAN"
    al.inputs[1].default_value = 0.999
    ms = n.new("GeometryNodeMaterialSelection")
    a1 = n.new("FunctionNodeBooleanMath")
    a1.operation = "AND"
    a2 = n.new("FunctionNodeBooleanMath")
    a2.operation = "AND"
    dl = n.new("GeometryNodeDeleteGeometry")
    dl.domain = "FACE"
    go = n.new("NodeGroupOutput")
    lay = {gi: (f1, 0, 0), uv1: (f1, 0, -260), ln: (f1, 220, -260), gt: (f1, 420, -260), ev: (f1, 620, -260), al: (f1, 820, -260),
           ms: (f1, 620, -40), a1: (f2, 1060, -120), a2: (f2, 1260, -120), dl: (f2, 1460, 0), go: (f2, 1680, 0)}
    for nd, (fr, x, y) in lay.items():
        nd.parent = fr
        nd.location = (x, y)
    L = g.links.new
    L(uv1.outputs["Attribute"], ln.inputs[0])
    L(ln.outputs["Value"], gt.inputs[0])
    L(gt.outputs[0], ev.inputs[0])
    L(ev.outputs[0], al.inputs[0])
    L(gi.outputs["Material"], ms.inputs["Material"])
    L(ms.outputs["Selection"], a1.inputs[0])
    L(al.outputs[0], a1.inputs[1])
    L(a1.outputs[0], a2.inputs[0])
    L(gi.outputs["Hide"], a2.inputs[1])
    L(gi.outputs["Geometry"], dl.inputs["Geometry"])
    L(a2.outputs[0], dl.inputs["Selection"])
    L(dl.outputs["Geometry"], go.inputs[0])
    g["gi_ver"] = VER
    return commit_group(g)


def sid(g, name):
    return next(i.identifier for i in g.interface.items_tree if getattr(i, "in_out", "") == "INPUT" and i.name == name)


out = {}
grp = None
for o in list(bpy.data.collections[AGENT].all_objects):
    if o.type != "MESH" or o.get("gs_outline_of"):
        continue
    mats = [m for m in o.data.materials if m and m.get("gi_skk_cloak") and not m.get("gi_outline_of")]
    has_uv1 = "UV1" in o.data.uv_layers
    mod = o.modifiers.get(MOD)
    if not mats or not has_uv1:
        if mod:
            o.modifiers.remove(mod)
        continue
    grp = grp or cloak_group()
    if not mod:
        mod = o.modifiers.new(MOD, "NODES")
        arm = next((i for i, m in enumerate(o.modifiers) if m.type == "ARMATURE"), -1)
        o.modifiers.move(o.modifiers.find(MOD), arm + 1)
    mod.node_group = grp
    hide = bool(o.get("gi_hide_cloak", mats[0].get("gi_hide_cloak", False)))
    getattr(mod.properties.inputs, sid(grp, "Material")).value = mats[0]
    getattr(mod.properties.inputs, sid(grp, "Hide")).value = hide
    out[o.name] = {"material": mats[0].name, "hide": hide}
result = {"hide_cloak": out}
