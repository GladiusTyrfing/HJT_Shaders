import bpy
import numpy as np

AGENT = globals()["AGENT"]
STATUS = globals().get("STATUS", "")
TREE = "GI Hair Mask"
GN = "GI Hair Mask GN"
MOD = "GI Hair Mask"
ATTR = "gi_hair_mask_on"
MASK_OF = "gi_hair_mask_of"
OF = "gs_outline_of"
SUFFIX = "_HairMask"
VER = 2
HULL = "GI Outline Hull"
FADES = ("death", "dissolve")
CUTS = {"music", "water animal", "shell fur", "death", "char dissolve", "status dissolve", "cutoff mask", "weapon dissolve"}
F, V, BO, S = "NodeSocketFloat", "NodeSocketVector", "NodeSocketBool", "NodeSocketShader"
col = bpy.data.collections[AGENT]


def shader_tree():
    g = bpy.data.node_groups.get(TREE)
    if g and g.get("gi_ver") == VER:
        return g
    hull = bpy.data.node_groups[HULL]
    g = fresh_group(TREE)
    names = [s for s in hull.interface.items_tree if s.item_type == "SOCKET" and s.in_out == "INPUT"
             and s.socket_type != "NodeSocketClosure"]
    for s in names:
        sock(g, s.name, "INPUT", s.socket_type, s.default_value)
    sock(g, "Push Back", "INPUT", F, 0.25, None, 0.0)
    sock(g, "Main Alpha", "INPUT", F, 1.0)
    sock(g, "Alpha Clip", "INPUT", BO, False)
    sock(g, "Main Tex Alpha Cutoff", "INPUT", F, 0.5)
    sock(g, "Shader", "OUTPUT", S)
    sock(g, "Displacement", "OUTPUT", V)
    b = B(g, 0, 0)
    gi, go = g.nodes.new("NodeGroupInput"), g.nodes.new("NodeGroupOutput")
    G = gi.outputs
    b.new_frame("Hair Outline Shape", rows=4, color=(0.15, 0.2, 0.25))
    hn = b.group(HULL)
    for s in names:
        b.link(G[s.name], hn.inputs[s.name])
    an = b.attr("gi_outline_normal", "GEOMETRY", "shell faces only")
    shell = b.m("GREATER_THAN", b.v("LENGTH", an.outputs["Vector"]), 0.5, label="shell face")
    hull_off = b.v("SCALE", hn.outputs["Displacement"], scale=shell, label="outline shape")
    b.new_frame("Push Back Along View", rows=5, color=(0.25, 0.15, 0.12))
    fw = b.new("ShaderNodeVectorTransform", "camera forward", vector_type="VECTOR", convert_from="CAMERA", convert_to="WORLD")
    b.put(fw.inputs["Vector"], (0.0, 0.0, 1.0))
    cp = b.new("ShaderNodeVectorTransform", "camera position", vector_type="POINT", convert_from="CAMERA", convert_to="WORLD")
    b.put(cp.inputs["Vector"], (0.0, 0.0, 0.0))
    geo = b.new("ShaderNodeNewGeometry")
    ray = b.mixv(b.attr("gi_outline_ortho", label="ortho view").outputs["Fac"],
                 b.v("NORMALIZE", b.v("SUBTRACT", geo.outputs["Position"], cp.outputs[0])), b.v("NORMALIZE", fw.outputs[0]),
                 label="view ray")
    vd = b.new("ShaderNodeVectorDisplacement", space="WORLD")
    b.put(vd.inputs["Vector"], b.v("SCALE", ray, scale=G["Push Back"]))
    b.put(vd.inputs["Midlevel"], 0.0)
    b.put(vd.inputs["Scale"], 1.0)
    b.link(b.v("ADD", hull_off, vd.outputs[0], label="shape + push"), go.inputs["Displacement"])
    b.new_frame("Model Mark", rows=4, color=(0.2, 0.22, 0.12))
    own = b.new("ShaderNodeOutputAOV", "AOV gi_character")
    own.aov_name = "gi_character"
    b.put(own.inputs["Value"], 1.0)
    keep = b.switch("FLOAT", G["Alpha Clip"], 1.0,
                    b.m("SUBTRACT", 1.0, b.m("LESS_THAN", G["Main Alpha"], G["Main Tex Alpha Cutoff"])), "Alpha Clip")
    em = b.new("ShaderNodeEmission", "black")
    b.put(em.inputs["Color"], (0.0, 0.0, 0.0, 1.0))
    mix = b.new("ShaderNodeMixShader", "cut-outs")
    b.put(mix.inputs[0], keep)
    b.link(b.new("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[1])
    b.link(em.outputs[0], mix.inputs[2])
    b.link(mix.outputs[0], go.inputs["Shader"])
    b.end_frame()
    organize(g, b, go)
    g["gi_ver"] = VER
    return commit_group(g)


def object_tree():
    g = bpy.data.node_groups.get(GN)
    if g and g.get("gi_ver") == VER:
        return g
    g = fresh_group(GN, "GeometryNodeTree")
    g.is_modifier = True
    g.interface.new_socket("Source", in_out="INPUT", socket_type="NodeSocketObject")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gi, go = g.nodes.new("NodeGroupInput"), g.nodes.new("NodeGroupOutput")
    b = B(g, 0, 0)
    b.new_frame("Live Hair Faces", rows=3, color=(0.15, 0.2, 0.25))
    src = b.new("GeometryNodeObjectInfo", "source", transform_space="RELATIVE")
    b.link(gi.outputs["Source"], src.inputs["Object"])
    sel = b.new("GeometryNodeInputNamedAttribute", "hair faces", data_type="BOOLEAN")
    sel.inputs["Name"].default_value = ATTR
    sep = b.new("GeometryNodeSeparateGeometry", "hair faces", domain="FACE")
    b.link(src.outputs["Geometry"], sep.inputs["Geometry"])
    b.link(sel.outputs["Attribute"], sep.inputs["Selection"])
    b.new_frame("Source Mesh Scale", rows=3, color=(0.2, 0.22, 0.12))
    size = b.new("GeometryNodeStoreNamedAttribute", "for the outline width", data_type="FLOAT", domain="POINT")
    size.inputs["Name"].default_value = "gi_outline_size"
    b.link(sep.outputs["Selection"], size.inputs["Geometry"])
    b.put(size.inputs["Value"], b.m("DIVIDE", b.v("LENGTH", src.outputs["Scale"]), 3.0 ** 0.5, label="scale"))
    b.link(size.outputs["Geometry"], go.inputs[0])
    b.end_frame()
    organize(g, b, go)
    g["gi_ver"] = VER
    return commit_group(g)


def hair_node(m):
    return next((n for n in m.node_tree.nodes if n.type == "GROUP" and is_shader_tree(n.node_tree)), None) if m.node_tree else None


def see_through_hair(m):
    if not m or not m.get("gi_hair_see") or not (m.surface_render_method == "BLENDED" or m.get("gi_veil_hair")):
        return False
    n = hair_node(m)
    return n is not None and not CUTS & set(n.node_tree.get("gs_stages", "").split(","))


def mask_material(m, push):
    name = m.name + SUFFIX
    k = next((x for x in bpy.data.materials if x.library is None and x.get(MASK_OF) == m.name), None) or bpy.data.materials.new(name)
    k[MASK_OF] = m.name
    k.use_nodes = True
    t = k.node_tree
    t.nodes.clear()
    n, out = t.nodes.new("ShaderNodeGroup"), t.nodes.new("ShaderNodeOutputMaterial")
    n.node_tree = shader_tree()
    n.width, n.location, out.location = 260.0, (0.0, 0.0), (340.0, 0.0)
    h = hair_node(m)
    for s in n.inputs:
        o = h.inputs.get("Shell " + s.name) or h.inputs.get(s.name)
        if o is not None and hasattr(o, "default_value"):
            s.default_value = o.default_value
    n.inputs["Use Face Map Width"].default_value = 0.0
    n.inputs["Push Back"].default_value = push
    alpha = h.inputs.get("Main Alpha")
    if n.inputs["Alpha Clip"].default_value and alpha is not None and alpha.is_linked:
        tex = alpha.links[0].from_node
        if getattr(tex, "image", None) is not None:
            c = t.nodes.new("ShaderNodeTexImage")
            c.image, c.interpolation, c.extension, c.location = tex.image, tex.interpolation, tex.extension, (-340.0, 0.0)
            t.links.new(c.outputs["Alpha"], n.inputs["Main Alpha"])
    t.links.new(n.outputs["Shader"], out.inputs["Surface"])
    t.links.new(n.outputs["Displacement"], out.inputs["Displacement"])
    k.surface_render_method = "DITHERED"
    k.displacement_method = "DISPLACEMENT"
    k.max_vertex_displacement = push * 1.2
    k.use_backface_culling = m.use_backface_culling
    return k


def mark_faces(me, idx):
    at = me.attributes.get(ATTR)
    if not idx:
        if at is not None:
            me.attributes.remove(at)
        return 0
    mi = np.zeros(len(me.polygons), np.int32)
    me.polygons.foreach_get("material_index", mi)
    on = np.isin(mi, idx)
    if at is not None and (at.domain != "FACE" or at.data_type != "BOOLEAN"):
        me.attributes.remove(at)
        at = None
    at = at or me.attributes.new(ATTR, "BOOLEAN", "FACE")
    at.data.foreach_set("value", on.tolist())
    return int(on.sum())


others = any(c.get("gs_game") and c["gs_game"] != col["gs_game"] for c in bpy.data.collections if c.library is None)
wanted = others and STATUS not in FADES
old = shells.claim(col, (MOD,), GN, of=MASK_OF)
out = {}
for o in [o for o in col.all_objects if o.type == "MESH" and not o.get(OF)]:
    mats = [s.material for s in o.material_slots]
    idx = [i for i, m in enumerate(mats) if see_through_hair(m)] if wanted and not o.get("gi_extra") else []
    faces = mark_faces(o.data, idx)
    if not faces:
        continue
    size = o.get("gi_eye_size")
    push = 2.0 * float(size[0]) if size else 0.1
    made = {mats[i].name: mask_material(mats[i], push) for i in idx}
    first = made[mats[idx[0]].name]
    h = shells.take(old, o, MOD, SUFFIX, of=MASK_OF)
    if not h.users_collection:
        put_back(h, [(sub_col(col, "Outlines"), -1)])
    shells.set_slots(h, [made.get(m.name, first) if m else first for m in mats])
    h.visible_shadow = False
    h.visible_raycast = False
    h.matrix_world = o.matrix_world.copy()
    h.hide_viewport, h.hide_render = o.hide_viewport, o.hide_render
    mod = shells.own_modifier(h, MOD, object_tree())
    key = next(i.identifier for i in mod.node_group.interface.items_tree if getattr(i, "in_out", "") == "INPUT")
    getattr(mod.properties.inputs, key).value = o
    out[o.name] = {"faces": faces, "mask": h.name, "push": round(push, 3)}
for h in old.values():
    shells.drop(h)
for k in [k for k in bpy.data.materials if k.library is None and k.get(MASK_OF) and k.users == 0]:
    bpy.data.materials.remove(k)
for n in (GN, TREE):
    g = bpy.data.node_groups.get(n)
    if g is not None and g.users == 0:
        bpy.data.node_groups.remove(g)
view_sync.sync_hair_masks(bpy.context.scene)
result = {"hair_mask": out}
