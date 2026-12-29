import bpy
import numpy as np

AGENT = globals()["AGENT"]
GN = "GI Back Faces GN"
MOD = "GI Back Faces"
ATTR = "gi_backuv"
VER = 4


def faces_group():
    g = bpy.data.node_groups.get(GN)
    if g and g.get("gi_ver") == VER:
        return g
    g = fresh_group(GN, "GeometryNodeTree")
    g.is_modifier = True
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Use UV1", in_out="INPUT", socket_type="NodeSocketBool")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n = g.nodes
    f1 = n.new("NodeFrame")
    f1.label = ("1 Faces of double-sided materials with _UseBackFaceUV2 (face attribute gi_backuv), not the outline "
                "hull (gi_outline_normal); runs after GI Outline so its join never shifts the hull's material slots")
    f2 = n.new("NodeFrame")
    f2.label = ("2 Back side copy: flip the faces and their custom normals (game: -N), game back faces sample UV1 "
                "(UV0 when the mesh has none)")
    f3 = n.new("NodeFrame")
    f3.label = "3 No outline on the copy, join (the material culls back faces)"
    gi = n.new("NodeGroupInput")
    sel = n.new("GeometryNodeInputNamedAttribute")
    sel.data_type = "BOOLEAN"
    sel.inputs["Name"].default_value = ATTR
    hn = n.new("GeometryNodeInputNamedAttribute")
    hn.data_type = "FLOAT_VECTOR"
    hn.inputs["Name"].default_value = "gi_outline_normal"
    hl = n.new("ShaderNodeVectorMath")
    hl.operation = "LENGTH"
    hp = n.new("GeometryNodeFieldOnDomain")
    hp.data_type = "FLOAT"
    hp.domain = "POINT"
    hull = n.new("ShaderNodeMath")
    hull.operation = "GREATER_THAN"
    hull.inputs[1].default_value = 0.5
    pick = n.new("FunctionNodeBooleanMath")
    pick.operation = "NIMPLY"
    sep = n.new("GeometryNodeSeparateGeometry")
    sep.domain = "FACE"
    nrm = n.new("GeometryNodeInputNormal")
    cap = n.new("GeometryNodeCaptureAttribute")
    cap.domain = "CORNER"
    cap.capture_items.new("VECTOR", "Normal")
    neg = n.new("ShaderNodeVectorMath")
    neg.operation = "SCALE"
    neg.inputs["Scale"].default_value = -1.0
    setn = n.new("GeometryNodeSetMeshNormal")
    setn.mode = "FREE"
    setn.domain = "CORNER"
    flip = n.new("GeometryNodeFlipFaces")
    uv0 = n.new("GeometryNodeInputNamedAttribute")
    uv0.data_type = "FLOAT_VECTOR"
    uv0.inputs["Name"].default_value = "UV0"
    uv1 = n.new("GeometryNodeInputNamedAttribute")
    uv1.data_type = "FLOAT_VECTOR"
    uv1.inputs["Name"].default_value = "UV1"
    sw = n.new("GeometryNodeSwitch")
    sw.input_type = "VECTOR"
    st = n.new("GeometryNodeStoreNamedAttribute")
    st.data_type = "FLOAT2"
    st.domain = "CORNER"
    st.inputs["Name"].default_value = "UV0"
    off = n.new("GeometryNodeStoreNamedAttribute")
    off.data_type = "BOOLEAN"
    off.domain = "FACE"
    off.inputs["Name"].default_value = "gi_outline_on"
    off.inputs["Value"].default_value = False
    jn = n.new("GeometryNodeJoinGeometry")
    go = n.new("NodeGroupOutput")
    lay = {gi: (f1, 0, 0), sel: (f1, 0, -200), hn: (f1, 0, -360), hl: (f1, 0, -520), hp: (f1, 240, -620), hull: (f1, 240, -440),
           pick: (f1, 240, -240), sep: (f1, 480, 0),
           nrm: (f2, 520, -220), cap: (f2, 520, 0), flip: (f2, 760, 0), uv0: (f2, 760, -220), uv1: (f2, 760, -400),
           sw: (f2, 1000, -260), st: (f2, 1240, 0), neg: (f2, 1240, -260), setn: (f2, 1480, 0),
           off: (f3, 1760, 0), jn: (f3, 2000, 0), go: (f3, 2240, 0)}
    for nd, (fr, x, y) in lay.items():
        nd.parent = fr
        nd.location = (x, y)
    L = g.links.new
    L(gi.outputs["Geometry"], sep.inputs["Geometry"])
    L(hn.outputs["Attribute"], hl.inputs[0])
    L(hl.outputs["Value"], hp.inputs[0])
    L(hp.outputs[0], hull.inputs[0])
    L(sel.outputs["Attribute"], pick.inputs[0])
    L(hull.outputs[0], pick.inputs[1])
    L(pick.outputs[0], sep.inputs["Selection"])
    L(sep.outputs["Selection"], cap.inputs["Geometry"])
    L(nrm.outputs["Normal"], cap.inputs["Normal"])
    L(cap.outputs["Geometry"], flip.inputs["Mesh"])
    L(gi.outputs["Use UV1"], sw.inputs["Switch"])
    L(uv0.outputs["Attribute"], sw.inputs["False"])
    L(uv1.outputs["Attribute"], sw.inputs["True"])
    L(flip.outputs["Mesh"], st.inputs["Geometry"])
    L(sw.outputs["Output"], st.inputs["Value"])
    L(cap.outputs["Normal"], neg.inputs[0])
    L(st.outputs["Geometry"], setn.inputs["Mesh"])
    L(neg.outputs["Vector"], setn.inputs["Custom Normal"])
    L(setn.outputs["Mesh"], off.inputs["Geometry"])
    L(off.outputs["Geometry"], jn.inputs[0])
    L(gi.outputs["Geometry"], jn.inputs[0])
    L(jn.outputs[0], go.inputs[0])
    g["gi_ver"] = VER
    return commit_group(g)


grp = None
out = {}
for o in list(bpy.data.collections[AGENT].all_objects):
    if o.type != "MESH" or o.get("gs_outline_of"):
        continue
    me = o.data
    mats = [m for m in me.materials]
    flag = np.array([bool(m) and bool(m.get("gi_backuv")) for m in mats] or [False], bool)
    mod = o.modifiers.get(MOD)
    on = np.zeros(len(me.polygons), bool)
    if flag.any() and not o.get("gi_extra"):
        mi = np.zeros(len(me.polygons), np.int32)
        me.polygons.foreach_get("material_index", mi)
        on = flag[np.clip(mi, 0, len(flag) - 1)]
    if not on.any():
        if mod:
            o.modifiers.remove(mod)
        if ATTR in me.attributes:
            me.attributes.remove(me.attributes[ATTR])
        continue
    grp = grp or faces_group()
    at = me.attributes.get(ATTR) or me.attributes.new(ATTR, "BOOLEAN", "FACE")
    at.data.foreach_set("value", on.tolist())
    if not mod:
        at_end = next((i for i, m in enumerate(o.modifiers) if m.name.startswith("GI Extra Pass")), len(o.modifiers))
        mod = o.modifiers.new(MOD, "NODES")
        o.modifiers.move(o.modifiers.find(MOD), at_end)
    mod.node_group = grp
    sid = next(i.identifier for i in grp.interface.items_tree
               if getattr(i, "in_out", "") == "INPUT" and i.name == "Use UV1")
    getattr(mod.properties.inputs, sid).value = "UV1" in me.uv_layers
    out[o.name] = (int(on.sum()), "UV1" in me.uv_layers)
result = {"back_faces": out}
