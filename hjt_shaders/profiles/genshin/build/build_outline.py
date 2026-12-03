import bpy
import numpy as np

AGENT = globals()["AGENT"]
GN = "GI Outline Hull GN"
MOD = "GI Outline"
ATTR = "gi_outline_on"
SKIP = ("Pupil", "Brow", "EyeStar", "EffectMesh")


def hull_group():
    g = bpy.data.node_groups.get(GN)
    if g and g.get("gi_ver") == 1:
        return g, next(i.identifier for i in g.interface.items_tree
                       if getattr(i, "in_out", "") == "INPUT" and i.name == "Slot Offset")
    if g:
        g.nodes.clear()
        g.interface.clear()
    else:
        g = bpy.data.node_groups.new(GN, "GeometryNodeTree")
    g["gi_ver"] = 1
    g.is_modifier = True
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    so = g.interface.new_socket("Slot Offset", in_out="INPUT", socket_type="NodeSocketInt")
    so.min_value = 0
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n = g.nodes
    f1 = n.new("NodeFrame")
    f1.label = "1 Outlined faces (face attribute gi_outline_on)"
    f2 = n.new("NodeFrame")
    f2.label = ("2 Smoothed outline normal (game: stored in TANGENT): weld split vertices, take the smooth normal, "
                "sample it back to every vertex")
    f3 = n.new("NodeFrame")
    f3.label = "3 Inverted hull: flip faces, use the *_Outline slots, join with the mesh"
    gi = n.new("NodeGroupInput")
    sel = n.new("GeometryNodeInputNamedAttribute")
    sel.data_type = "BOOLEAN"
    sel.inputs["Name"].default_value = ATTR
    sep = n.new("GeometryNodeSeparateGeometry")
    sep.domain = "FACE"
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
    mi = n.new("GeometryNodeInputMaterialIndex")
    add = n.new("FunctionNodeIntegerMath")
    add.operation = "ADD"
    smi = n.new("GeometryNodeSetMaterialIndex")
    jn = n.new("GeometryNodeJoinGeometry")
    go = n.new("NodeGroupOutput")
    lay = {gi: (f1, 0, 0), sel: (f1, 0, -200), sep: (f1, 240, 0),
           mrg: (f2, 520, -260), nrm: (f2, 760, -420), pos: (f2, 760, -300), near: (f2, 1000, -300),
           smp: (f2, 1240, -260), store: (f2, 1480, 0),
           flip: (f3, 1760, 0), mi: (f3, 1760, -220), add: (f3, 2000, -220), smi: (f3, 2240, 0), jn: (f3, 2480, 0),
           go: (f3, 2720, 0)}
    for nd, (fr, x, y) in lay.items():
        nd.parent = fr
        nd.location = (x, y)
    L = g.links.new
    L(gi.outputs["Geometry"], sep.inputs["Geometry"])
    L(sel.outputs["Attribute"], sep.inputs["Selection"])
    L(sep.outputs["Selection"], mrg.inputs["Geometry"])
    L(mrg.outputs["Geometry"], near.inputs["Geometry"])
    L(pos.outputs["Position"], near.inputs["Sample Position"])
    L(mrg.outputs["Geometry"], smp.inputs["Geometry"])
    L(nrm.outputs["Normal"], smp.inputs["Value"])
    L(near.outputs["Index"], smp.inputs["Index"])
    L(sep.outputs["Selection"], store.inputs["Geometry"])
    L(smp.outputs["Value"], store.inputs["Value"])
    L(store.outputs["Geometry"], flip.inputs["Mesh"])
    L(mi.outputs[0], add.inputs[0])
    L(gi.outputs["Slot Offset"], add.inputs[1])
    L(flip.outputs["Mesh"], smi.inputs["Geometry"])
    L(add.outputs[0], smi.inputs["Material Index"])
    L(smi.outputs["Geometry"], jn.inputs[0])
    L(gi.outputs["Geometry"], jn.inputs[0])
    L(jn.outputs[0], go.inputs[0])
    return g, so.identifier


grp, slot_id = hull_group()
out = {}
for o in bpy.data.collections[AGENT].all_objects:
    if o.type != "MESH":
        continue
    me = o.data
    base = me.get("gi_base_slots")
    if base is not None and base <= len(me.materials):
        while len(me.materials) > base:
            me.materials.pop(index=len(me.materials) - 1)
    while len(me.materials) and (me.materials[-1] is None or me.materials[-1].get("gi_outline_of")):
        me.materials.pop(index=len(me.materials) - 1)
    nm = len(me.materials)
    me["gi_base_slots"] = nm
    outl = [bpy.data.materials.get(m.get("gi_outline_mat", "")) if m else None for m in me.materials]
    mod = o.modifiers.get(MOD)
    on = np.zeros(len(me.polygons), bool)
    backing = o.modifiers.get("GI Face Behind") is not None
    if any(outl) and not o.get("gi_extra") and o.name.split(".")[0] not in SKIP and not backing:
        mi = np.zeros(len(me.polygons), np.int32)
        me.polygons.foreach_get("material_index", mi)
        on = np.array([x is not None for x in outl], bool)[np.clip(mi, 0, nm - 1)]
    if not on.any():
        if mod:
            o.modifiers.remove(mod)
        if ATTR in me.attributes:
            me.attributes.remove(me.attributes[ATTR])
        continue
    for m, om in zip(list(me.materials[:nm]), outl):
        me.materials.append(m if om is not None and m.get("gi_shell_self") else om)
    at = me.attributes.get(ATTR) or me.attributes.new(ATTR, "BOOLEAN", "FACE")
    at.data.foreach_set("value", on.tolist())
    if not mod:
        mod = o.modifiers.new(MOD, "NODES")
    mod.node_group = grp
    getattr(mod.properties.inputs, slot_id).value = nm
    mod.show_viewport = bpy.context.scene.get("gi_outline_on", 1) > 0
    mod.show_render = mod.show_viewport
    if o.modifiers.find(MOD) != len(o.modifiers) - 1:
        o.modifiers.move(o.modifiers.find(MOD), len(o.modifiers) - 1)
    out[o.name] = int(on.sum())
result = {"outlined_faces": out}
