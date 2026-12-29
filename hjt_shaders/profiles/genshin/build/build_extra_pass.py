import bpy
import json

AGENT = globals()["AGENT"]
GN = "GI Extra Pass GN"
MOD = "GI Extra Pass"
VER = 1


def pass_group():
    g = bpy.data.node_groups.get(GN)
    if g and g.get("gi_ver") == VER:
        return g
    g = fresh_group(GN, "GeometryNodeTree")
    g.is_modifier = True
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Base Material", in_out="INPUT", socket_type="NodeSocketMaterial")
    g.interface.new_socket("Material", in_out="INPUT", socket_type="NodeSocketMaterial")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n = g.nodes
    f1 = n.new("NodeFrame")
    f1.label = "1 Faces of the base material (the game draws the mesh again with each extra material)"
    f2 = n.new("NodeFrame")
    f2.label = "2 Copy with the extra material, joined after the original so it draws on top"
    gi = n.new("NodeGroupInput")
    ms = n.new("GeometryNodeMaterialSelection")
    sep = n.new("GeometryNodeSeparateGeometry")
    sep.domain = "FACE"
    sm = n.new("GeometryNodeSetMaterial")
    jn = n.new("GeometryNodeJoinGeometry")
    go = n.new("NodeGroupOutput")
    lay = {gi: (f1, 0, 0), ms: (f1, 240, -200), sep: (f1, 480, 0), sm: (f2, 760, 0), jn: (f2, 1000, 0), go: (f2, 1240, 0)}
    for nd, (fr, x, y) in lay.items():
        nd.parent = fr
        nd.location = (x, y)
    L = g.links.new
    L(gi.outputs["Geometry"], sep.inputs["Geometry"])
    L(gi.outputs["Base Material"], ms.inputs["Material"])
    L(ms.outputs["Selection"], sep.inputs["Selection"])
    L(sep.outputs["Selection"], sm.inputs["Geometry"])
    L(gi.outputs["Material"], sm.inputs["Material"])
    L(sm.outputs["Geometry"], jn.inputs[0])
    L(gi.outputs["Geometry"], jn.inputs[0])
    L(jn.outputs[0], go.inputs[0])
    g["gi_ver"] = VER
    return commit_group(g)


def sid(g, name):
    return next(i.identifier for i in g.interface.items_tree if getattr(i, "in_out", "") == "INPUT" and i.name == name)


out = {}
grp = None
for o in list(bpy.data.collections[AGENT].all_objects):
    if o.type != "MESH" or o.get("gs_outline_of"):
        continue
    try:
        pairs = json.loads(o.get("gi_extra_passes", "[]"))
    except ValueError:
        pairs = []
    pairs = [p for p in pairs if p[0] in bpy.data.materials and p[1] in bpy.data.materials]
    old = [m for m in o.modifiers if m.name.startswith(MOD)]
    for m in old[len(pairs):]:
        o.modifiers.remove(m)
    for k, (base, extra) in enumerate(pairs):
        grp = grp or pass_group()
        name = MOD if k == 0 else "%s %d" % (MOD, k + 1)
        mod = o.modifiers.get(name) or o.modifiers.new(name, "NODES")
        mod.node_group = grp
        getattr(mod.properties.inputs, sid(grp, "Base Material")).value = bpy.data.materials[base]
        getattr(mod.properties.inputs, sid(grp, "Material")).value = bpy.data.materials[extra]
    if pairs:
        out[o.name] = pairs
result = {"extra_passes": out}
