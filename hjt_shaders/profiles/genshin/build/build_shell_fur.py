import bpy
import json
import math
import os
import numpy as np
from mathutils import Vector

AGENT = globals()["AGENT"]
MODEL_DIR = globals().get("MODEL_DIR", "")
GN = "GI Shell Fur GN"
MOD = "GI Shell Fur"
ATTR = "gi_shell_fur"
H_ATTR = "gi_shell_h"
OF = "gs_outline_of"
FUR_OF = "gi_shell_fur_of"
FALLBACK = "gi_shell_fallback"
SUFFIX = "_Fur"
VER = 4
LAYERS = 16
INS = (("Source", "NodeSocketObject", None), ("Faces", "NodeSocketString", ATTR), ("Layers", "NodeSocketInt", LAYERS),
       ("Height", "NodeSocketImage", None), ("Mask", "NodeSocketImage", None),
       ("Max Length", "NodeSocketFloat", 0.02), ("Fade Max Length", "NodeSocketFloat", 0.001),
       ("Grazing Threshold", "NodeSocketFloat", 0.0), ("Grazing Softness", "NodeSocketFloat", 0.001),
       ("Grazing Hide Scale", "NodeSocketFloat", 1.0), ("Gravity", "NodeSocketFloat", 0.0),
       ("Wind Strength", "NodeSocketFloat", 0.0), ("Wind Speed", "NodeSocketFloat", 0.0),
       ("Wind Frequency", "NodeSocketFloat", 0.0), ("Wind Stiffness", "NodeSocketFloat", 0.0),
       ("Clump Strength", "NodeSocketFloat", 0.0), ("Clump Frequency", "NodeSocketFloat", 1.0),
       ("Clump X Channel", "NodeSocketInt", 0), ("Clump Y Channel", "NodeSocketInt", 1),
       ("Flow World", "NodeSocketBool", False), ("Flow Strength", "NodeSocketFloat", 0.0))
col = bpy.data.collections[AGENT]


def fur_group():
    g = bpy.data.node_groups.get(GN)
    if g and g.get("gi_ver") == VER:
        return g
    g = fresh_group(GN, "GeometryNodeTree")
    g.is_modifier = True
    for n, typ, d in INS:
        s = g.interface.new_socket(n, in_out="INPUT", socket_type=typ)
        if d is not None:
            s.default_value = d
        if n == "Layers":
            s.min_value = 1
            s.max_value = 128
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gi = g.nodes.new("NodeGroupInput")
    go = g.nodes.new("NodeGroupOutput")
    b = B(g, 0, 0)
    b.rowh = 200
    b.colw = 240
    G = gi.outputs
    b.new_frame("1 Live source mesh, its shell fur faces, one copy per layer with h = (layer + .5) / layers "
                "(Character_Uber_ShellFur _ShellIndex / _ShellCount)", rows=7, color=(0.2, 0.2, 0.2))
    src = b.new("GeometryNodeObjectInfo", "source", transform_space="RELATIVE")
    b.link(G["Source"], src.inputs["Object"])
    sel = b.new("GeometryNodeInputNamedAttribute", "fur faces", data_type="BOOLEAN")
    b.link(G["Faces"], sel.inputs["Name"])
    sep = b.new("GeometryNodeSeparateGeometry", "fur faces", domain="FACE")
    b.link(src.outputs["Geometry"], sep.inputs["Geometry"])
    b.link(sel.outputs["Attribute"], sep.inputs["Selection"])
    gti = b.new("GeometryNodeGeometryToInstance")
    b.link(sep.outputs["Selection"], gti.inputs[0])
    dup = b.new("GeometryNodeDuplicateElements", "layers", domain="INSTANCE")
    b.link(gti.outputs[0], dup.inputs["Geometry"])
    b.link(G["Layers"], dup.inputs["Amount"])
    hv = b.m("DIVIDE", b.m("ADD", dup.outputs["Duplicate Index"], 0.5), G["Layers"], label="h")
    st = b.new("GeometryNodeStoreNamedAttribute", H_ATTR, data_type="FLOAT", domain="INSTANCE")
    st.inputs["Name"].default_value = H_ATTR
    b.link(dup.outputs["Geometry"], st.inputs["Geometry"])
    b.link(hv, st.inputs["Value"])
    real = b.new("GeometryNodeRealizeInstances")
    b.link(st.outputs[0], real.inputs["Geometry"])
    b.new_frame("2 Direction D = normalize(N + .2 down); length lerp(max, fade max, min(1, .2 + .04 camera distance)) x "
                "grazing hide sat((|V.D| - threshold) / softness) (1 - hide) + hide; gravity Dg = normalize(D + down x "
                "gravity h^2)", rows=9, color=(0.15, 0.2, 0.25))
    so = b.new("GeometryNodeSelfObject")
    oi = b.new("GeometryNodeObjectInfo", "self", transform_space="ORIGINAL")
    b.link(so.outputs[0], oi.inputs["Object"])
    inv = b.new("FunctionNodeInvertMatrix")
    b.link(oi.outputs["Transform"], inv.inputs["Matrix"])
    td = b.new("FunctionNodeTransformDirection", "world down")
    b.put(td.inputs["Direction"], (0.0, 0.0, -1.0))
    b.link(inv.outputs["Matrix"], td.inputs["Transform"])
    down = b.v("NORMALIZE", td.outputs[0], label="down")
    hn = b.new("GeometryNodeInputNamedAttribute", H_ATTR, data_type="FLOAT")
    hn.inputs["Name"].default_value = H_ATTR
    h = hn.outputs["Attribute"]
    P = b.new("GeometryNodeInputPosition").outputs[0]
    N = b.v("NORMALIZE", b.new("GeometryNodeInputNormal").outputs[0])
    cam = b.new("GeometryNodeInputActiveCamera")
    ci = b.new("GeometryNodeObjectInfo", "camera", transform_space="RELATIVE")
    b.link(cam.outputs[0], ci.inputs["Object"])
    toc = b.v("SUBTRACT", ci.outputs["Location"], P, label="to camera")
    dist = b.v("LENGTH", toc, label="distance")
    V = b.v("NORMALIZE", toc)
    D = b.v("NORMALIZE", b.v("ADD", N, b.v("SCALE", down, scale=0.2)), label="D")
    f = b.m("MINIMUM", b.m("MULTIPLY_ADD", dist, 0.04, 0.2), 1.0)
    L = b.m("MULTIPLY_ADD", b.m("SUBTRACT", G["Fade Max Length"], G["Max Length"]), f, G["Max Length"], label="length")
    gz = b.sat(b.m("DIVIDE", b.m("SUBTRACT", b.m("ABSOLUTE", b.v("DOT_PRODUCT", V, D)), G["Grazing Threshold"]),
                   b.m("MAXIMUM", G["Grazing Softness"], 0.001)))
    gz = b.m("MULTIPLY_ADD", gz, b.m("SUBTRACT", 1.0, G["Grazing Hide Scale"]), G["Grazing Hide Scale"], label="grazing")
    L = b.m("MULTIPLY", L, gz, label="L")
    hh = b.m("MULTIPLY", h, h, label="h^2")
    Dg = b.v("NORMALIZE", b.v("ADD", D, b.v("SCALE", down, scale=b.m("MULTIPLY", G["Gravity"], hh))), label="Dg")
    b.new_frame("3 Strand frame: UV0 tangent made normal to Dg, B = Dg x T'; wind w = h^(2 stiff + 1.2) (1 - .85 stiff), "
                "phase frac(t speed / 2pi) 2pi + P.(.17, .11, .13) freq (Unity axes), (B sin + T' cos) w strength L",
                rows=9, color=(0.25, 0.2, 0.15))
    uvn = b.new("GeometryNodeInputNamedAttribute", "UV0", data_type="FLOAT_VECTOR")
    uvn.inputs["Name"].default_value = "UV0"
    uv = uvn.outputs["Attribute"]
    tan = b.new("GeometryNodeUVTangent")
    b.link(uv, tan.inputs["UV"])
    T = b.v("NORMALIZE", tan.outputs["Tangent"], label="T")
    Tp = b.v("NORMALIZE", b.v("SUBTRACT", T, b.v("SCALE", Dg, scale=b.v("DOT_PRODUCT", T, Dg))), label="T'")
    Bt = b.v("CROSS_PRODUCT", Dg, Tp, label="B")
    stf = b.sat(G["Wind Stiffness"])
    w = b.m("MULTIPLY", b.m("POWER", h, b.m("MULTIPLY_ADD", stf, 2.0, 1.2)), b.m("MULTIPLY_ADD", stf, -0.85, 1.0), label="w")
    t = b.new("GeometryNodeInputSceneTime").outputs["Seconds"]
    ph = b.m("MULTIPLY", b.m("FRACT", b.m("DIVIDE", b.m("MULTIPLY", t, G["Wind Speed"]), 2.0 * math.pi)), 2.0 * math.pi)
    ph = b.m("MULTIPLY_ADD", b.v("DOT_PRODUCT", P, (-0.17, -0.13, 0.11)), G["Wind Frequency"], ph, label="phase")
    wd = b.v("ADD", b.v("SCALE", Bt, scale=b.m("SINE", ph)), b.v("SCALE", Tp, scale=b.m("COSINE", ph)))
    wind = b.v("SCALE", wd, scale=b.m("MULTIPLY", b.m("MULTIPLY", w, G["Wind Strength"]), L), label="wind")
    b.new_frame("4 Clump: height map at UV0 x frequency, (T' (c[x] 2 - 1) + B (c[y] 2 - 1)) x strength h^2 L; flow: mask.rg - "
                ".5 on (T, normalize(N x T)) or world (Unity x, z), x |tip - P| x strength; P' = P + h (tip - P)", rows=9,
                color=(0.22, 0.15, 0.2))
    cit = b.new("GeometryNodeImageTexture", "clump", interpolation="Linear", extension="REPEAT")
    b.link(G["Height"], cit.inputs["Image"])
    b.link(b.v("SCALE", uv, scale=G["Clump Frequency"]), cit.inputs["Vector"])
    cs = b.new("FunctionNodeSeparateColor")
    b.link(cit.outputs["Color"], cs.inputs["Color"])
    chs = [cs.outputs[0], cs.outputs[1], cs.outputs[2], cit.outputs["Alpha"]]
    cx = b.m("MULTIPLY_ADD", b.index_switch("FLOAT", G["Clump X Channel"], chs, "clump x"), 2.0, -1.0)
    cy = b.m("MULTIPLY_ADD", b.index_switch("FLOAT", G["Clump Y Channel"], chs, "clump y"), 2.0, -1.0)
    clump = b.v("SCALE", b.v("ADD", b.v("SCALE", Tp, scale=cx), b.v("SCALE", Bt, scale=cy)),
                scale=b.m("MULTIPLY", b.m("MULTIPLY", G["Clump Strength"], hh), L), label="clump")
    tip = b.v("ADD", b.v("ADD", b.v("ADD", P, b.v("SCALE", Dg, scale=L)), wind), clump, label="tip")
    mit = b.new("GeometryNodeImageTexture", "mask", interpolation="Linear", extension="REPEAT")
    b.link(G["Mask"], mit.inputs["Image"])
    b.link(uv, mit.inputs["Vector"])
    ms = b.new("FunctionNodeSeparateColor")
    b.link(mit.outputs["Color"], ms.inputs["Color"])
    mx = b.m("SUBTRACT", ms.outputs[0], 0.5)
    my = b.m("SUBTRACT", ms.outputs[1], 0.5)
    Bn = b.v("NORMALIZE", b.v("CROSS_PRODUCT", N, T))
    ft = b.v("ADD", b.v("SCALE", T, scale=mx), b.v("SCALE", Bn, scale=my), label="tangent flow")
    fw = b.xyz(b.m("MULTIPLY", mx, -1.0), b.m("MULTIPLY", my, -1.0), 0.0, label="world flow")
    fsw = b.new("GeometryNodeSwitch", "Flow World", input_type="VECTOR")
    b.link(G["Flow World"], fsw.inputs["Switch"])
    b.link(ft, fsw.inputs["False"])
    b.link(fw, fsw.inputs["True"])
    flow = b.v("SCALE", fsw.outputs[0], scale=b.m("MULTIPLY", b.v("LENGTH", b.v("SUBTRACT", tip, P)), G["Flow Strength"]))
    tip = b.v("ADD", tip, flow, label="tip + flow")
    pos = b.v("ADD", P, b.v("SCALE", b.v("SUBTRACT", tip, P), scale=h), label="P + h (tip - P)")
    b.new_frame("5 Shading normal: the game keeps each layer's own undeformed normal (vertex o9 = input normal), so "
                "clumped layers that fold never get bent, flipped or zero normals", rows=5, color=(0.2, 0.22, 0.12))
    cap = b.new("GeometryNodeCaptureAttribute", "undeformed normal", domain="CORNER")
    cap.capture_items.new("VECTOR", "Normal")
    b.link(real.outputs[0], cap.inputs["Geometry"])
    b.link(b.new("GeometryNodeInputNormal").outputs[0], cap.inputs["Normal"])
    sp = b.new("GeometryNodeSetPosition")
    b.link(cap.outputs["Geometry"], sp.inputs["Geometry"])
    b.link(pos, sp.inputs["Position"])
    smn = b.new("GeometryNodeSetMeshNormal", "keep layer normals", mode="FREE", domain="CORNER")
    b.link(sp.outputs[0], smn.inputs["Mesh"])
    b.link(cap.outputs["Normal"], smn.inputs["Custom Normal"])
    b.link(smn.outputs[0], go.inputs[0])
    organize(g, b, go)
    g["gi_ver"] = VER
    return commit_group(g)


def inputs(g):
    return {i.name: i.identifier for i in g.interface.items_tree
            if getattr(i, "item_type", "") == "SOCKET" and i.in_out == "INPUT"}


def world_box(o):
    m = o.matrix_world
    pts = np.array([tuple(m @ Vector(c)) for c in o.bound_box])
    return np.concatenate([pts.min(0), pts.max(0)])


def mono_shell_fallbacks():
    names = set()
    if not MODEL_DIR or not os.path.isdir(MODEL_DIR):
        return names
    for fn in os.listdir(MODEL_DIR):
        if not fn.endswith("_renderers.json"):
            continue
        data = read_json(os.path.join(MODEL_DIR, fn), {})
        for c in data.get("components", []):
            if c.get("script") == "MonoShell":
                t = ((c.get("fields") or {}).get("shellDisabledRenderer") or {}).get("target")
                if t:
                    names.add(t)
    return names


def src_name(o):
    return (o.get("hjt_src_name") or o.name).split(".")[0]


for o in [o for o in col.all_objects if o.get(FALLBACK)]:
    o.hide_viewport = False
    o.hide_render = False
    del o[FALLBACK]
old_shells = shells.claim(col, (MOD,), GN, of=FUR_OF)
grp = None
out = {}
meshes = [o for o in col.all_objects if o.type == "MESH" and not o.get(OF)]
mono = mono_shell_fallbacks()
for o in meshes:
    me = o.data
    mats = list(me.materials)
    idx = [i for i, m in enumerate(mats) if m and "gi_shell_fur" in m]
    if not idx or o.get("gi_extra"):
        if ATTR in me.attributes:
            me.attributes.remove(me.attributes[ATTR])
        continue
    cfg = json.loads(mats[idx[0]]["gi_shell_fur"])
    hi, mi = bpy.data.images.get(cfg["Height"]), bpy.data.images.get(cfg["Mask"])
    if hi is None or mi is None:
        continue
    mx = np.zeros(len(me.polygons), np.int32)
    me.polygons.foreach_get("material_index", mx)
    on = np.isin(mx, idx)
    at = me.attributes.get(ATTR)
    if at is not None and (at.domain != "FACE" or at.data_type != "BOOLEAN"):
        me.attributes.remove(at)
        at = None
    at = at or me.attributes.new(ATTR, "BOOLEAN", "FACE")
    at.data.foreach_set("value", on.tolist())
    h = shells.take(old_shells, o, MOD, SUFFIX, of=FUR_OF)
    if not h.users_collection:
        put_back(h, [(col, -1)])
    shells.set_slots(h, mats)
    h.visible_shadow = False
    for k in ("shadow_terminator_geometry_offset", "shadow_terminator_normal_offset", "shadow_terminator_shading_offset"):
        setattr(h, k, getattr(o, k))
    h.matrix_world = o.matrix_world.copy()
    h.hide_viewport = o.hide_viewport
    h.hide_render = o.hide_render
    shells.same_eye(h, o)
    grp = grp or fur_group()
    mod = shells.own_modifier(h, MOD, grp)
    ids = inputs(grp)
    vals = {"Source": o, "Faces": ATTR, "Layers": LAYERS, "Height": hi, "Mask": mi}
    for k, v in cfg.items():
        if k in ids and k not in vals:
            vals[k] = (v > 0.5) if k == "Flow World" else (int(v) if "Channel" in k else v)
    for k, v in vals.items():
        getattr(mod.properties.inputs, ids[k]).value = v
    box = world_box(o)
    hidden = []
    for f in meshes:
        if f is o or f.get(FALLBACK) or any(m and "gi_shell_fur" in m for m in f.data.materials):
            continue
        if src_name(f) in mono or (not mono and np.abs(world_box(f) - box).max() < 0.005):
            f.hide_viewport = True
            f.hide_render = True
            f[FALLBACK] = o.name
            hidden.append(f.name)
    out[o.name] = {"faces": int(on.sum()), "fur": h.name, "fallback_hidden": hidden}
for h in old_shells.values():
    shells.drop(h)
old = bpy.data.node_groups.get(GN)
if old is not None and old.users == 0:
    bpy.data.node_groups.remove(old)
result = {"shell_fur": out}
