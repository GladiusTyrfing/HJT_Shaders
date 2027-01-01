import os
import bpy

IN, OUT = "INPUT", "OUTPUT"
F, C, V, S, I, BO, BU, CL = ("NodeSocketFloat", "NodeSocketColor", "NodeSocketVector", "NodeSocketShader",
                             "NodeSocketInt", "NodeSocketBool", "NodeSocketBundle", "NodeSocketClosure")

TINTS = ["front", "sss", "shallow", "shallow_fade", "shadow", "shadow_fade"]
TN = [t.replace("_", " ").title() for t in TINTS]

SURF = [("Albedo", "RGBA"), ("Normal", "VECTOR"), ("Geo Normal", "VECTOR"), ("View", "VECTOR"), ("Bias", "FLOAT"),
        ("Flag", "FLOAT"), ("Height Blend", "FLOAT"), ("Is Skin", "FLOAT"), ("Metal", "FLOAT"),
        ("Spec Mask", "FLOAT"), ("Smooth", "FLOAT"), ("Emission Mask", "FLOAT"), ("Face Flag", "FLOAT"), ("OD2 R", "FLOAT"),
        ("VC B", "FLOAT"), ("VC A", "FLOAT")]
WEIGHTS = [("Lit", "FLOAT"), ("Front", "FLOAT"), ("SSS", "FLOAT"), ("Shallow", "FLOAT"), ("Shallow Fade", "FLOAT"),
           ("Shadow", "FLOAT"), ("Shadow Fade", "FLOAT")]
LIGHT = [("Dir", "VECTOR"), ("Color", "RGBA"), ("Ambient", "RGBA"), ("Rim Color", "RGBA"), ("Rim Intensity", "FLOAT"),
         ("Rim Style Height", "FLOAT"), ("Rim Style Below", "FLOAT"), ("Rim Rotation", "VECTOR")] + \
        [("Skin " + t, "RGBA") for t in TN] + [("Post " + t, "RGBA") for t in TN] + [("Post Outline Tint", "RGBA")] + \
        [("Shadow Strength", "FLOAT"), ("Shadow Filter", "FLOAT")]
MAT = [("Color", "RGBA"), ("Bump Scale", "FLOAT"), ("Metallic", "FLOAT"), ("Glossiness", "FLOAT"),
       ("Spec Intensity", "FLOAT"), ("Skin Mat Id", "FLOAT"), ("Use MatCap Mask", "FLOAT")]
PER = [("Shallow Color", "RGBA", (0.8, 0.8, 0.8)), ("Shadow Color", "RGBA", (0.6, 0.6, 0.6)),
       ("Albedo Smoothness", "FLOAT", 0.1), ("Specular Color", "RGBA", (1.0, 1.0, 1.0)),
       ("Toon Specular", "FLOAT", 0.01), ("Specular Range", "FLOAT", 1.0), ("Model Size", "FLOAT", 1.0),
       ("Emission Color", "RGBA", (0.0, 0.0, 0.0)), ("Rim Glow Light Color", "RGBA", (1.0, 1.0, 1.0)),
       ("MatCap Tint", "RGBA", (1.0, 1.0, 1.0)), ("MatCap Color Burst", "FLOAT", 1.0), ("MatCap Alpha Burst", "FLOAT", 1.0),
       ("MatCap Blend Mode", "FLOAT", 0.0), ("MatCap Refract", "FLOAT", 0.0), ("MatCap Refract Depth", "FLOAT", 0.5),
       ("MatCap Refract Scale", "VECTOR", (5.0, 5.0, 0.0)), ("MatCap Refract Offset", "VECTOR", (0.0, 0.0, 0.0)),
       ("MatCap U Speed", "FLOAT", 0.0), ("MatCap V Speed", "FLOAT", 0.0),
       ("Highlight Shape", "FLOAT", 0.0), ("Shape Softness", "FLOAT", 0.1)]
IDP = [(n, t) for n, t, d in PER]
SOCK = {"RGBA": C, "FLOAT": F, "VECTOR": V}

SCENE_PROPS = {"zzz_ambient": (0.18039, 0.19216, 0.2), "zzz_outline_tan": 0.46622, "zzz_outline_scale": 0.3,
               "zzz_outline_ortho": 0.0, "zzz_outline_ortho_h": 1.0, "zzz_see_through_strength": 1.0,
               "zzz_st_live": 1.0, "zzz_sun_dir": (0.0, 0.0, 1.0)}

for old in ("ZZZ Pick ID Color", "ZZZ Pick ID Float", "ZZZ LightTex Normal", "ZZZ Diffuse", "ZZZ Scene Light", "ZZZ Material Params",
            "ZZZ Light Weight"):
    if old in bpy.data.node_groups:
        bpy.data.node_groups.remove(bpy.data.node_groups[old])


def scene_props():
    sc = bpy.context.scene
    sc.driver_remove('["zzz_light_dir"]')
    sc.driver_remove('["zzz_light_color"]')
    for k in list(sc.keys()):
        if k.startswith("zzz_") and k not in SCENE_PROPS and k != HOLDER_KEY:
            del sc[k]
    for k, v in SCENE_PROPS.items():
        if k not in sc.keys() or (k == "zzz_ambient" and tuple(round(x, 3) for x in sc[k]) == (0.08, 0.08, 0.1)):
            sc[k] = v
        if k == "zzz_sun_dir":
            sc.id_properties_ui(k).update(min=-1.0, max=1.0)
        elif isinstance(v, tuple):
            sc.id_properties_ui(k).update(subtype="COLOR", min=0.0, soft_max=4.0)
        elif k.endswith("_strength"):
            sc.id_properties_ui(k).update(min=0.0, max=2.0, soft_max=2.0)
        else:
            sc.id_properties_ui(k).update(min=0.0, soft_max=4.0, default=v)


def start(name):
    g = fresh_group(name)
    gi = g.nodes.new("NodeGroupInput")
    go = g.nodes.new("NodeGroupOutput")
    set_loc(gi, -350, -200)
    return g, gi, go, B(g, 0, 400)


def finish(g, go, b):
    if not g.get("zzz_barrier"):
        value_barrier(g, b)
    organize(g, b, go)
    for s in go.inputs:
        s.hide = not s.is_linked and s.name == ""
    swap_in(g)


def prune_inputs(g):
    used = set()
    for n in g.nodes:
        if n.bl_idname == "NodeGroupInput":
            used.update(s.identifier for s in n.outputs if s.is_linked)
    items = list(g.interface.items_tree)
    for it in items:
        if it.item_type == "SOCKET" and it.in_out == "INPUT" and it.identifier not in used:
            g.interface.remove(it)
    for it in reversed(list(g.interface.items_tree)):
        if it.item_type == "PANEL" and not any(getattr(c, "item_type", None) for c in it.interface_items):
            g.interface.remove(it)


def param_sockets(g, closed=True):
    pm = g.interface.new_panel("Material values", default_closed=closed)
    sock(g, "Color", IN, C, (1.0, 1.0, 1.0), parent=pm)
    sock(g, "Bump Scale", IN, F, 1.0, parent=pm)
    sock(g, "Metallic", IN, F, 1.0, parent=pm, lo=0.0, hi=1.0)
    sock(g, "Glossiness", IN, F, 0.5, parent=pm, lo=0.0, hi=1.0)
    sock(g, "Spec Intensity", IN, F, 0.1, parent=pm)
    sock(g, "Skin Mat Id", IN, F, 0.0, parent=pm, lo=0.0, hi=4.0)
    sock(g, "Use MatCap Mask", IN, F, 0.0, parent=pm, lo=0.0, hi=1.0)
    for n, t, d in PER:
        p = g.interface.new_panel(n + " (ID 1-5)", default_closed=True)
        for i in range(1, 6):
            sock(g, "%s %d" % (n, i), IN, SOCK[t], d, parent=p)


def id_values():
    g, gi, go, b = start("ZZZ ID Values")
    sock(g, "ID", IN, I, 0)
    for n, t, d in PER:
        p = g.interface.new_panel(n + " (ID 1-5)", default_closed=True)
        for i in range(1, 6):
            sock(g, "%s %d" % (n, i), IN, SOCK[t], d, parent=p)
    sock(g, "ID Params", OUT, BU)
    b.new_frame("ID Values", rows=6, color=(0.15, 0.2, 0.25), colw=300)
    G = gi.outputs
    idp = b.bundle([(n, t, b.index_switch(t, G["ID"], [G["%s %d" % (n, i)] for i in range(1, 6)], n)) for n, t, d in PER], "ID params")
    g.links.new(idp, go.inputs["ID Params"])
    value_barrier(g, b)
    g["zzz_barrier"] = 1
    finish(g, go, b)


def light():
    g, gi, go, b = start("ZZZ Light")
    sock(g, "Normal", IN, V)
    sock(g, "Light", OUT, BU)
    b.new_frame("Light", rows=6, color=(0.2, 0.22, 0.12))
    geo = b.new("ShaderNodeNewGeometry")
    ev = b.new("ShaderNodeLightEvaluation", mode="DIFFUSE")
    b.put(ev.inputs["Position"], geo.outputs["Position"])
    b.put(ev.inputs["Normal"], gi.outputs["Normal"])
    inf = b.new("ShaderNodeLightInfo")
    col = b.v("SCALE", inf.outputs["Color"], scale=b.m("MULTIPLY", inf.outputs["Power"], 3.14159265), label="Color * Power * pi (sun strength 1 = 1)")
    b.new_frame("Light Props", rows=7, color=(0.2, 0.15, 0.12))

    def lattr(name, default):
        a = b.attr(name, "OBJECT", name[4:22])
        if isinstance(default, float):
            return b.mixf(a.outputs["Alpha"], default, a.outputs["Factor"])
        return b.mixc(a.outputs["Alpha"], default, a.outputs["Color"])

    vals = [("Dir", "VECTOR", ev.outputs["Direction"]), ("Color", "RGBA", col),
            ("Ambient", "RGBA", b.attr("zzz_ambient").outputs["Color"]),
            ("Rim Color", "RGBA", lattr("zzz_rim_color", (1.0, 1.0, 1.0))),
            ("Rim Intensity", "FLOAT", lattr("zzz_rim_intensity", 1.0)),
            ("Rim Style Height", "FLOAT", lattr("zzz_rim_style_height", 1.0)),
            ("Rim Style Below", "FLOAT", lattr("zzz_rim_style_below", 1.0)),
            ("Rim Rotation", "VECTOR", b.v("SCALE", b.xyz(b.attr("zzz_rim_rot_x", "OBJECT", "Rim rotation X (deg)").outputs["Fac"],
                                                          b.attr("zzz_rim_rot_y", "OBJECT", "Rim rotation Y (deg)").outputs["Fac"],
                                                          b.attr("zzz_rim_rot_z", "OBJECT", "Rim rotation Z (deg)").outputs["Fac"]),
                                                    scale=0.017453292, label="degrees -> radians"))]
    for side in ("skin", "post"):
        for t, nice in zip(TINTS, TN):
            vals.append(("%s %s" % (side.title(), nice), "RGBA", lattr("zzz_%s_%s_tint" % (side, t), (1.0, 1.0, 1.0))))
    vals.append(("Post Outline Tint", "RGBA", lattr("zzz_post_outline_tint", (0.75102, 0.72245, 0.8))))
    vals.append(("Shadow Strength", "FLOAT", b.m("MULTIPLY", lattr("zzz_shadow_strength", 0.8), lattr("zzz_shadow_enable", 1.0), label="strength * on (panel toggles)")))
    vals.append(("Shadow Filter", "FLOAT", lattr("zzz_shadow_filter", 0.0087)))
    b.new_frame("", rows=1)
    g.links.new(b.bundle(vals), go.inputs["Light"])
    finish(g, go, b)


def surface():
    g, gi, go, b = start("ZZZ Surface")
    for n, d in (("Albedo", (0.8, 0.8, 0.8)), ("LightTex", (0.5, 0.5, 0.5)), ("OtherData", (1.0, 0.0, 0.0)),
                 ("OtherData2", (1.0, 0.5, 0.0))):
        sock(g, n, IN, C, d)
    sock(g, "Material", IN, BU)
    sock(g, "Face Camera", IN, BO, False)
    sock(g, "Surface", OUT, BU)
    sock(g, "ID", OUT, I)
    G = gi.outputs
    b.new_frame("", rows=1)
    mat = b.unbundle(G["Material"], MAT)
    b.new_frame("Textures", rows=5, color=(0.25, 0.2, 0.15))
    idm, metal_t, specmask = b.sep(G["OtherData"], "OtherData R id G metal B spec")
    od2r, smooth_t, emit_t = b.sep(G["OtherData2"], "OtherData2 R alpha/refract G smooth B emission")
    albedo = b.v("MULTIPLY", G["Albedo"], mat["Color"], label="Albedo * Color")
    metal = b.m("MULTIPLY", metal_t, mat["Metallic"])
    smooth = b.m("MULTIPLY", smooth_t, mat["Glossiness"])
    b.new_frame("Normal", rows=6, color=(0.15, 0.2, 0.25))
    r, gg, bb = b.sep(G["LightTex"])
    nx = b.m("MULTIPLY", b.m("MULTIPLY_ADD", r, 2.0, -1.004), mat["Bump Scale"])
    ny = b.m("MULTIPLY", b.m("MULTIPLY_ADD", gg, 2.0, -1.004), mat["Bump Scale"])
    nz = b.m("SQRT", b.m("SUBTRACT", 1.0, b.m("MINIMUM", b.m("ADD", b.m("MULTIPLY", nx, nx), b.m("MULTIPLY", ny, ny)), 1.0)))
    nm = b.new("ShaderNodeNormalMap", space="TANGENT", uv_map="UV0")
    b.put(nm.inputs["Color"], b.v("MULTIPLY_ADD", b.xyz(nx, ny, nz), (0.5, 0.5, 0.5), (0.5, 0.5, 0.5)))
    bias = b.m("MULTIPLY_ADD", bb, 2.0, -1.0)
    b.new_frame("Material ID", rows=4, color=(0.15, 0.2, 0.25))
    idx = b.m("MAXIMUM", b.m("SUBTRACT", 4.0, b.m("FLOOR", b.m("MULTIPLY", idm, 5.0))), 0.0, label="ID index 0-4")
    skin = b.m("COMPARE", idx, mat["Skin Mat Id"], 0.5, label="Is Skin")
    b.new_frame("Vertex Color", rows=4, color=(0.22, 0.15, 0.2))
    vcn = b.new("ShaderNodeVertexColor", "Vertex colour Col", layer_name="Col")
    _, _, vbl = b.sep(vcn.outputs["Color"])
    lo = b.m("MULTIPLY", vbl, 12.92)
    hi = b.m("SUBTRACT", b.m("MULTIPLY", b.m("POWER", b.m("MAXIMUM", vbl, 0.0), 0.41666667), 1.055), 0.055)
    vb = b.mixf(b.m("GREATER_THAN", vbl, 0.0031308), lo, hi, label="B back to sRGB byte")
    flag = b.m("FLOORED_MODULO", b.m("FLOOR", b.m("DIVIDE", b.m("FLOOR", b.m("MULTIPLY_ADD", vb, 255.0, 0.5)), 32.0)), 2.0)
    hb = b.m("MULTIPLY", b.m("SUBTRACT", 1.0, flag), vcn.outputs["Alpha"])
    fflag = b.m("FLOORED_MODULO", b.m("FLOOR", b.m("DIVIDE", b.m("FLOOR", b.m("MULTIPLY_ADD", vb, 255.0, 0.5)), 16.0)), 2.0, label="Face flag (bit 4)")
    geo = b.new("ShaderNodeNewGeometry")
    view = b.v("NORMALIZE", geo.outputs["Incoming"])
    nrm = b.switch("VECTOR", G["Face Camera"], nm.outputs[0], view, "flushed cheeks: face camera")
    gnrm = b.switch("VECTOR", G["Face Camera"], geo.outputs["Normal"], view, "flushed cheeks: face camera")
    b.new_frame("", rows=1)
    sb = b.bundle([("Albedo", "RGBA", albedo), ("Normal", "VECTOR", nrm), ("Geo Normal", "VECTOR", gnrm),
                   ("View", "VECTOR", view), ("Bias", "FLOAT", bias), ("Flag", "FLOAT", flag), ("Height Blend", "FLOAT", hb),
                   ("Is Skin", "FLOAT", skin), ("Metal", "FLOAT", metal), ("Spec Mask", "FLOAT", specmask),
                   ("Smooth", "FLOAT", smooth), ("Emission Mask", "FLOAT", emit_t), ("Face Flag", "FLOAT", fflag), ("OD2 R", "FLOAT", od2r),
                   ("VC B", "FLOAT", vb), ("VC A", "FLOAT", vcn.outputs["Alpha"])])
    g.links.new(sb, go.inputs["Surface"])
    g.links.new(idx, go.inputs["ID"])
    finish(g, go, b)


MIXER = [("R Channel Color", (1.0, 0.0, 0.0)), ("G Channel Color", (0.0, 1.0, 0.0)), ("B Channel Color", (0.0, 0.0, 1.0)),
         ("A Channel Color", (1.0, 0.0, 1.0))]


def channel_mixer():
    g, gi, go, b = start("ZZZ Channel Mixer")
    sock(g, "Albedo", IN, C, (0.8, 0.8, 0.8))
    sock(g, "Color", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Mix Map", IN, C, (0.0, 0.0, 0.0))
    sock(g, "Mix Alpha", IN, F, 0.0)
    for n, d in MIXER:
        sock(g, n, IN, C, d)
    sock(g, "Albedo", OUT, C)
    G = gi.outputs
    b.new_frame("Channel Mixer", rows=3, color=(0.25, 0.2, 0.15))
    s = b.v("POWER", b.v("MAXIMUM", b.v("MULTIPLY", G["Albedo"], G["Color"]), (0.0, 0.0, 0.0)), (0.5, 0.5, 0.5), label="s")
    mr, mg, mb = b.sepxyz(G["Mix Map"], "mask R G B")
    weights = [mr, mg, mb, G["Mix Alpha"]]
    x = s
    for (n, d), w in zip(MIXER, weights):
        b.new_frame(None, rows=3, color=(0.15, 0.2, 0.25))
        off = b.v("SUBTRACT", (1.0, 1.0, 1.0), G[n], label="1 - colour")
        x = b.mixv(w, x, b.v("MAXIMUM", b.v("SUBTRACT", s, off), (0.0, 0.0, 0.0)), label=n[0] + " region")
    b.new_frame(None, rows=3, color=(0.25, 0.25, 0.12))
    res = b.v("DIVIDE", b.v("MULTIPLY", x, x), b.v("MAXIMUM", G["Color"], (0.0001, 0.0001, 0.0001)), label="x * x / _Color")
    g.links.new(res, go.inputs["Albedo"])
    finish(g, go, b)


def matcap():
    g, gi, go, b = start("ZZZ MatCap")
    sock(g, "Surface", IN, BU)
    sock(g, "ID Params", IN, BU)
    sock(g, "Material", IN, BU)
    sock(g, "MatCap Map", IN, CL)
    sock(g, "ID", IN, I, 0)
    sock(g, "Emission", IN, BO, False)
    sock(g, "Surface", OUT, BU)
    b.new_frame("", rows=3)
    s = b.unbundle(gi.outputs["Surface"], SURF)
    p = b.unbundle(gi.outputs["ID Params"], IDP)
    mt = b.unbundle(gi.outputs["Material"], MAT)
    b.new_frame("Mask", rows=6, color=(0.22, 0.15, 0.2))
    em = s["Emission Mask"]
    shared = b.m("MULTIPLY", b.m("MINIMUM", b.m("MULTIPLY", em, 5.1), 1.0), b.m("LESS_THAN", em, 0.2001))
    mraw = b.switch("FLOAT", gi.outputs["Emission"], em, shared, "Emission shares B")
    mask = b.mixf(mt["Use MatCap Mask"], 1.0, mraw, label="MatCap mask")
    b.new_frame("MatCap UV", rows=7, color=(0.15, 0.2, 0.25))
    vt = b.new("ShaderNodeVectorTransform", vector_type="NORMAL", convert_from="WORLD", convert_to="CAMERA")
    b.put(vt.inputs["Vector"], s["Normal"])
    vuv = b.v("MULTIPLY_ADD", vt.outputs[0], (0.5, 0.5, 0.0), (0.5, 0.5, 0.0))
    uv0 = b.new("ShaderNodeUVMap", uv_map="UV0")
    ruv = b.v("MULTIPLY_ADD", uv0.outputs[0], p["MatCap Refract Scale"], p["MatCap Refract Offset"])
    ruv = b.v("MULTIPLY_ADD", vuv, b.m("MULTIPLY", p["MatCap Refract Depth"], s["OD2 R"]), ruv)
    uv = b.mixv(b.m("GREATER_THAN", p["MatCap Refract"], 0.5), vuv, ruv)
    tm = b.new("GeometryNodeInputSceneTime")
    uv = b.v("ADD", uv, b.v("SCALE", b.xyz(p["MatCap U Speed"], p["MatCap V Speed"], 0.0), scale=tm.outputs["Seconds"]))
    b.new_frame("Sample", rows=3, color=(0.15, 0.2, 0.25))
    outs = [("Color %d" % i, "RGBA") for i in range(1, 6)] + [("Alpha %d" % i, "FLOAT") for i in range(1, 6)]

    def sample(at, label):
        sl = b.evaluate(gi.outputs["MatCap Map"], [("UV", "VECTOR", at)], outs, label)
        return (b.index_switch("RGBA", gi.outputs["ID"], [sl["Color %d" % i] for i in range(1, 6)], "Colour by ID"),
                b.index_switch("FLOAT", gi.outputs["ID"], [sl["Alpha %d" % i] for i in range(1, 6)], "Alpha by ID"))

    c0, a0 = sample(uv, "MatCap Map (5 slots)")
    mc = {"Color": c0, "Alpha": a0}
    c = b.v("MULTIPLY", p["MatCap Tint"], mc["Color"], label="c = tint * matcap")
    a = b.sat(b.m("MULTIPLY", p["MatCap Alpha Burst"], b.m("MULTIPLY", mc["Alpha"], mask)))
    alb = s["Albedo"]
    b.new_frame("Blend", rows=8, color=(0.25, 0.25, 0.12))
    cb = b.v("SCALE", c, scale=p["MatCap Color Burst"])
    m0 = b.mixc(a, alb, cb, label="0 replace")
    m1 = b.v("ADD", alb, b.v("SCALE", cb, scale=a), label="1 add")
    lay = b.v("MULTIPLY_ADD", b.v("SUBTRACT", c, (0.5, 0.5, 0.5)), b.xyz(p["MatCap Color Burst"], p["MatCap Color Burst"], p["MatCap Color Burst"]), c)
    lay = b.v("MULTIPLY_ADD", b.v("SUBTRACT", b.v("MINIMUM", b.v("MAXIMUM", lay, (0.0, 0.0, 0.0)), (1.0, 1.0, 1.0)), (0.5, 0.5, 0.5)), b.xyz(a, a, a), (0.5, 0.5, 0.5))
    ov = b.new("ShaderNodeMix", "2 overlay", data_type="RGBA", blend_type="OVERLAY", clamp_factor=True)
    b.put(ov.inputs[0], 1.0)
    b.put(ov.inputs[6], alb)
    b.put(ov.inputs[7], lay)
    mode = b.m("ROUND", p["MatCap Blend Mode"])
    out = b.index_switch("RGBA", mode, [m0, m1, ov.outputs[2]], "Blend mode")
    b.new_frame("Emission Mask", rows=3, color=(0.25, 0.15, 0.12))
    emr = b.m("MAXIMUM", b.m("MULTIPLY", b.m("SUBTRACT", em, 0.2), 1.25), 0.0)
    emr = b.mixf(mt["Use MatCap Mask"], em, emr, label="Emission mask")
    b.new_frame("", rows=1)
    items = [(n, t, out if n == "Albedo" else emr if n == "Emission Mask" else s[n]) for n, t in SURF]
    g.links.new(b.bundle(items), go.inputs["Surface"])
    finish(g, go, b)


def eye():
    g, gi, go, b = start("ZZZ Eye")
    sock(g, "Surface", IN, BU)
    sock(g, "Eye Color Map", IN, CL)
    sock(g, "Albedo Alpha", IN, F, 1.0)
    sock(g, "Surface", OUT, BU)
    sock(g, "Alpha", OUT, F)
    b.new_frame("", rows=1)
    s = b.unbundle(gi.outputs["Surface"], SURF)
    b.new_frame("Palette UV", rows=7, color=(0.22, 0.15, 0.2))
    vc = b.new("ShaderNodeVertexColor", "Vertex colour Col", layer_name="Col")
    rl, _, _ = b.sep(vc.outputs["Color"])
    srgb = b.mixf(b.m("GREATER_THAN", rl, 0.0031308), b.m("MULTIPLY", rl, 12.92),
                  b.m("SUBTRACT", b.m("MULTIPLY", b.m("POWER", b.m("MAXIMUM", rl, 0.0), 0.41666667), 1.055), 0.055))
    idx = b.m("ROUND", b.m("MULTIPLY", srgb, 255.0), label="Palette index")
    u = b.m("DIVIDE", b.m("ADD", b.m("FLOORED_MODULO", idx, 16.0), 0.5), 16.0)
    v = b.m("SUBTRACT", 1.0, b.m("DIVIDE", b.m("ADD", b.m("FLOOR", b.m("DIVIDE", idx, 16.0)), 0.5), 16.0))
    b.new_frame("Palette", rows=2, color=(0.15, 0.2, 0.25))
    pal = b.evaluate(gi.outputs["Eye Color Map"], [("UV", "VECTOR", b.xyz(u, v, 0.0))], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Eye palette")
    b.new_frame(None, rows=4, color=(0.25, 0.25, 0.12))
    alb = b.v("MULTIPLY", s["Albedo"], b.v("SCALE", pal["Color"], scale=2.0), label="Eye albedo")
    a = b.m("MULTIPLY", gi.outputs["Albedo Alpha"], pal["Alpha"], clamp=True, label="Eye alpha")
    b.new_frame("", rows=1)
    over = {"Albedo": alb, "Is Skin": 0.0, "Flag": 0.0}
    g.links.new(b.bundle([(n, t, over.get(n, s[n])) for n, t in SURF]), go.inputs["Surface"])
    g.links.new(a, go.inputs["Alpha"])
    finish(g, go, b)


def hair_shadow_vector():
    g, gi, go, b = start("ZZZ Hair Shadow Vector")
    sock(g, "Width", IN, F, 1.0)
    sock(g, "Vector", OUT, "NodeSocketVector")
    b.new_frame("Head Axes", rows=6, color=(0.25, 0.2, 0.12))
    hup = b.v("NORMALIZE", b.attr("zzz_head_up", "OBJECT").outputs["Vector"])
    hsd = b.v("NORMALIZE", b.attr("zzz_head_side", "OBJECT").outputs["Vector"])
    hfw = b.v("NORMALIZE", b.attr("zzz_head_fwd", "OBJECT").outputs["Vector"])
    tup = b.new("ShaderNodeVectorTransform", vector_type="VECTOR", convert_from="WORLD", convert_to="CAMERA")
    b.put(tup.inputs["Vector"], hup)
    ux, uy, _ = b.sepxyz(tup.outputs[0])
    dirc = b.v("NORMALIZE", b.xyz(ux, uy, 0.0))
    b.new_frame("Offset", rows=6, color=(0.15, 0.2, 0.25))
    hx, hy, hz = b.sepxyz(b.attr("zzz_hs_xyz", "OBJECT").outputs["Vector"])
    shift = b.v("ADD", b.v("SCALE", hsd, scale=b.m("MULTIPLY", hx, -0.01)),
                b.v("ADD", b.v("SCALE", hup, scale=b.m("MULTIPLY", hy, -0.01)),
                    b.v("SCALE", hfw, scale=b.m("MULTIPLY", hz, -0.01))))
    tsh = b.new("ShaderNodeVectorTransform", vector_type="VECTOR", convert_from="WORLD", convert_to="CAMERA")
    b.put(tsh.inputs["Vector"], shift)
    vec = b.v("ADD", b.v("SCALE", dirc, scale=b.m("MULTIPLY", gi.outputs["Width"], 0.01)), tsh.outputs[0])
    b.new_frame("Screen Scale", rows=6, color=(0.2, 0.22, 0.12))
    tpos = b.new("ShaderNodeVectorTransform", vector_type="POINT", convert_from="WORLD", convert_to="CAMERA")
    b.put(tpos.inputs["Vector"], b.new("ShaderNodeNewGeometry").outputs["Position"])
    _, _, cz = b.sepxyz(tpos.outputs[0])
    half = b.mixf(b.attr("zzz_outline_ortho").outputs["Fac"], b.m("MULTIPLY", cz, b.attr("zzz_outline_tan").outputs["Fac"]),
                  b.attr("zzz_outline_ortho_h").outputs["Fac"], label="Half Height")
    vx, vy, _ = b.sepxyz(b.v("SCALE", vec, scale=b.m("DIVIDE", 1.0, b.m("MAXIMUM", half, 0.0001))))
    g.links.new(b.xyz(vx, vy, 0.0), go.inputs["Vector"])
    finish(g, go, b)


def sun_dir():
    g, gi, go, b = start("ZZZ Sun Dir")
    sock(g, "Dir", OUT, "NodeSocketVector")
    b.new_frame("Main Light Direction", rows=5, color=(0.2, 0.22, 0.12))
    sc_dir = b.attr("zzz_sun_dir", label="ZZZ_Light (scene prop)").outputs["Vector"]
    oa = b.attr("zzz_light_dir", "OBJECT", "own light (ENV off)")
    g.links.new(b.v("NORMALIZE", b.mixv(oa.outputs["Alpha"], sc_dir, oa.outputs["Vector"])), go.inputs["Dir"])
    finish(g, go, b)


def rim_screen_vector():
    g, gi, go, b = start("ZZZ Rim Screen Vector")
    sock(g, "Vector", OUT, "NodeSocketVector")
    sock(g, "Weight", OUT, F)
    b.new_frame("Screen Normal", rows=6, color=(0.15, 0.2, 0.25))
    geo = b.new("ShaderNodeNewGeometry")
    tn = b.new("ShaderNodeVectorTransform", vector_type="NORMAL", convert_from="WORLD", convert_to="CAMERA")
    b.put(tn.inputs["Vector"], geo.outputs["Normal"])
    nx, ny, _ = b.sepxyz(tn.outputs[0])
    dirc = b.xyz(nx, ny, 0.0, label="view normal xy (not normalised: full width only at the silhouette)")
    b.new_frame("Screen Scale", rows=6, color=(0.2, 0.22, 0.12))
    tpos = b.new("ShaderNodeVectorTransform", vector_type="POINT", convert_from="WORLD", convert_to="CAMERA")
    b.put(tpos.inputs["Vector"], geo.outputs["Position"])
    _, _, cz = b.sepxyz(tpos.outputs[0])
    half = b.mixf(b.attr("zzz_outline_ortho").outputs["Fac"], b.m("MULTIPLY", cz, b.attr("zzz_outline_tan").outputs["Fac"]),
                  b.attr("zzz_outline_ortho_h").outputs["Fac"], label="Half Height")
    vec = b.v("SCALE", dirc, scale=b.m("DIVIDE", 0.01, b.m("MAXIMUM", half, 0.0001)), label="1 cm outward, screen units")
    g.links.new(vec, go.inputs["Vector"])
    b.new_frame("Main Sun (game rim terms)", rows=8, color=(0.25, 0.25, 0.12))
    sun = b.group("ZZZ Sun Dir").outputs["Dir"]
    vdl = b.v("DOT_PRODUCT", geo.outputs["Incoming"], sun)
    back = b.m("MULTIPLY_ADD", b.sat(b.m("MULTIPLY_ADD", vdl, -0.5, 0.5)), 0.8, 0.2, label="back light 0.2 + 0.8 sat(.5 - .5 V.L)")
    nlt = b.m("MULTIPLY_ADD", b.m("MULTIPLY_ADD", b.v("DOT_PRODUCT", geo.outputs["Normal"], sun), 0.5, 0.5), 1.4, 0.1,
              label="lit side (N.L/2 + .5) 1.4 + .1")
    dist = b.new("ShaderNodeCameraData").outputs["View Distance"]
    fade = b.m("MULTIPLY_ADD", b.m("MULTIPLY_ADD", dist, 0.2, -1.0, clamp=True), -0.7, 1.0, label="distance fade")
    b.new_frame("Fresnel Mask", rows=4, color=(0.12, 0.15, 0.25))
    fr = b.m("POWER", b.sat(b.m("SUBTRACT", 1.0, b.v("DOT_PRODUCT", geo.outputs["Incoming"], geo.outputs["Normal"]))), 4.0,
             label="pow(1 - N.V, 4): outer edges only")
    g.links.new(b.m("MULTIPLY", b.m("MULTIPLY", back, nlt), b.m("MULTIPLY", fade, fr)), go.inputs["Weight"])
    finish(g, go, b)


def nose_line():
    g, gi, go, b = start("ZZZ Nose Line")
    sock(g, "Surface", IN, BU)
    sock(g, "Albedo Alpha", IN, F, 1.0)
    sock(g, "Line Color", IN, C, (1.0, 0.5, 0.5))
    sock(g, "Hori Disappear", IN, F, 0.92)
    sock(g, "LookDown Disappear", IN, F, 0.62)
    sock(g, "Surface", OUT, BU)
    b.new_frame("", rows=2)
    s = b.unbundle(gi.outputs["Surface"], SURF)
    b.new_frame("Line Color", rows=6, color=(0.22, 0.15, 0.2))
    hsv = b.new("ShaderNodeSeparateColor", mode="HSV")
    b.put(hsv.inputs[0], s["Albedo"])
    h, sa, va = hsv.outputs[0], hsv.outputs[1], hsv.outputs[2]
    rgb = b.new("ShaderNodeCombineColor", mode="HSV")
    b.put(rgb.inputs[0], h)
    b.put(rgb.inputs[1], sa)
    b.put(rgb.inputs[2], b.m("MULTIPLY", va, b.m("MULTIPLY_ADD", b.m("SUBTRACT", b.m("ADD", va, 1.0), sa), -0.2, 0.8)))
    line = b.v("MULTIPLY", rgb.outputs[0], gi.outputs["Line Color"])
    a = gi.outputs["Albedo Alpha"]
    tint = b.mixc(a, line, (1.0, 1.0, 1.0), label="lerp(line, 1, MainTex.a)")
    b.new_frame("Visibility", rows=7, color=(0.2, 0.22, 0.12))
    geo = b.new("ShaderNodeNewGeometry")
    V = b.v("NORMALIZE", geo.outputs["Incoming"])
    fwd = b.v("NORMALIZE", b.attr("zzz_head_fwd", "OBJECT").outputs["Vector"])
    up = b.v("NORMALIZE", b.attr("zzz_head_up", "OBJECT").outputs["Vector"])
    t = b.m("MULTIPLY", b.m("SUBTRACT", 0.85, b.v("DOT_PRODUCT", up, V)), 1.3333333, clamp=True)
    thr = b.mixf(t, gi.outputs["LookDown Disappear"], gi.outputs["Hori Disappear"])
    vis = b.m("MULTIPLY", b.m("SUBTRACT", b.v("DOT_PRODUCT", fwd, V), thr), 50.0, clamp=True)
    on = b.m("GREATER_THAN", b.m("ADD", b.m("SUBTRACT", vis, a), 0.000001), 0.0, label="vis >= alpha")
    b.new_frame(None, rows=2, color=(0.25, 0.25, 0.12))
    alb = b.v("MULTIPLY", s["Albedo"], b.mixc(on, (1.0, 1.0, 1.0), tint))
    g.links.new(b.bundle([(n, t2, alb if n == "Albedo" else s[n]) for n, t2 in SURF]), go.inputs["Surface"])
    finish(g, go, b)


def bands():
    g, gi, go, b = start("ZZZ Toon Bands")
    sock(g, "X", IN, F, 0.0)
    sock(g, "Smoothness", IN, F, 0.05, lo=0.0, hi=1.0)
    sock(g, "Shadow Fade", IN, F, 1.0, lo=0.0, hi=1.0)
    for n in ("Lit", "Front", "SSS", "Shallow", "Shallow Fade", "Shadow", "Shadow Fade"):
        sock(g, n, OUT, F)
    x = gi.outputs["X"]
    b.new_frame("Bands", rows=7, color=(0.12, 0.2, 0.2))
    w = b.m("MAXIMUM", gi.outputs["Smoothness"], 0.00001)
    den = b.m("MULTIPLY_ADD", w, -3.0, 2.0)
    x3 = b.m("MULTIPLY", x, 3.0)
    a0 = b.m("DIVIDE", b.m("ADD", x3, 3.0), den)
    a1 = b.m("DIVIDE", b.m("ADD", b.m("MULTIPLY_ADD", w, -1.5, x3), 1.0), den)
    a2 = b.m("DIVIDE", b.m("SUBTRACT", b.m("MULTIPLY_ADD", w, -4.5, x3), 1.0), den)
    iw = b.m("DIVIDE", 1.0, w)
    b0 = b.m("MULTIPLY_ADD", b.m("ADD", x, 0.3333), iw, 0.5)
    b1 = b.m("MULTIPLY_ADD", b.m("SUBTRACT", x, 0.3333), iw, 0.5)
    b2 = b.m("MULTIPLY_ADD", b.m("SUBTRACT", x, 0.3333), iw, -0.5)
    b.new_frame(None, rows=7, color=(0.12, 0.2, 0.2))
    w11x = b.m("SUBTRACT", 1.0, a0, clamp=True)
    w11y = b.m("MINIMUM", b.m("SUBTRACT", 1.0, b0), a0, clamp=True)
    w11z = b.m("MINIMUM", b0, b.m("SUBTRACT", 1.0, a1), clamp=True)
    w14x = b.m("MINIMUM", b.m("SUBTRACT", 1.0, b1), a1, clamp=True)
    w14y = b.m("MINIMUM", b.m("SUBTRACT", 1.0, b2), b1, clamp=True)
    w9z = b.m("MINIMUM", b2, b.m("SUBTRACT", 1.0, a2), clamp=True)
    w9w = b.sat(a2)
    b.new_frame("Shadow Split", rows=4, color=(0.12, 0.2, 0.2))
    sf = gi.outputs["Shadow Fade"]
    shf = b.m("MULTIPLY", sf, w11x)
    shd = b.m("ADD", b.m("MULTIPLY", b.m("SUBTRACT", 1.0, sf), w11x), w11y)
    for s, n in ((w9w, "Lit"), (w9z, "Front"), (w14y, "SSS"), (w14x, "Shallow"), (w11z, "Shallow Fade"), (shd, "Shadow"), (shf, "Shadow Fade")):
        g.links.new(s, go.inputs[n])
    finish(g, go, b)


def body_bands():
    g, gi, go, b = start("ZZZ Body Bands")
    sock(g, "Surface", IN, BU)
    sock(g, "Light", IN, BU)
    sock(g, "ID Params", IN, BU)
    sock(g, "Weights", OUT, BU)
    sock(g, "NdotL", OUT, F)
    sock(g, "X", OUT, F)
    b.new_frame("", rows=3)
    s = b.unbundle(gi.outputs["Surface"], SURF)
    l = b.unbundle(gi.outputs["Light"], LIGHT)
    p = b.unbundle(gi.outputs["ID Params"], IDP)
    b.new_frame("NdotL", rows=6, color=(0.2, 0.22, 0.12))
    ndl = b.v("DOT_PRODUCT", s["Normal"], l["Dir"], label="NdotL")
    _, _, nz = b.sepxyz(s["Normal"])
    _, _, lz = b.sepxyz(l["Dir"])
    t = b.sat(b.m("MULTIPLY_ADD", b.m("MINIMUM", b.m("MULTIPLY", lz, 3.0), 1.0), -0.5, b.m("ADD", nz, 1.5)))
    xh = b.m("MULTIPLY_ADD", b.m("ADD", ndl, 1.0), t, -1.0)
    x = b.m("MULTIPLY_ADD", s["Bias"], 2.0, b.mixf(s["Height Blend"], ndl, xh), label="x")
    b.new_frame("Bands", rows=1, color=(0.12, 0.2, 0.2))
    bd = b.group("ZZZ Toon Bands")
    g.links.new(x, bd.inputs["X"])
    g.links.new(p["Albedo Smoothness"], bd.inputs["Smoothness"])
    b.new_frame("", rows=1)
    g.links.new(b.bundle([(n, t, bd.outputs[n]) for n, t in WEIGHTS]), go.inputs["Weights"])
    g.links.new(ndl, go.inputs["NdotL"])
    g.links.new(x, go.inputs["X"])
    finish(g, go, b)


def face_bands():
    g, gi, go, b = start("ZZZ Face SDF Bands")
    sock(g, "Dir", IN, V, (0.0, 0.0, 1.0))
    sock(g, "Surface", IN, BU)
    sock(g, "ID Params", IN, BU)
    sock(g, "SDF Map", IN, CL)
    for n in ("Lit", "Front", "SSS", "Shadow", "Mask"):
        sock(g, n, OUT, F)
    b.new_frame("", rows=3)
    s = b.unbundle(gi.outputs["Surface"], SURF)
    p = b.unbundle(gi.outputs["ID Params"], IDP)
    D = gi.outputs["Dir"]
    b.new_frame("Head Space", rows=7, color=(0.2, 0.22, 0.12))
    fwd = b.v("NORMALIZE", b.attr("zzz_head_fwd", "OBJECT").outputs["Vector"])
    side = b.v("NORMALIZE", b.attr("zzz_head_side", "OBJECT").outputs["Vector"])
    sd = b.v("DOT_PRODUCT", D, side, label="Side")
    fw = b.m("MULTIPLY_ADD", b.m("ABSOLUTE", sd), 0.5, b.v("DOT_PRODUCT", D, fwd), label="Forward (+0.5|side|)")
    ang = b.m("ARCTAN2", sd, fw, label="theta")
    th = b.m("DIVIDE", b.m("ABSOLUTE", ang), 3.14159265, label="threshold |theta|/pi")
    mir = b.m("LESS_THAN", ang, 0.0, label="Mirror side")
    b.new_frame("SDF Sample", rows=7, color=(0.15, 0.2, 0.25))
    uv0 = b.new("ShaderNodeUVMap", uv_map="UV0")
    uv3 = b.new("ShaderNodeUVMap", uv_map="UV3")
    u, v, _ = b.sepxyz(uv0.outputs[0])
    um = b.mixf(mir, u, b.m("SUBTRACT", 1.0, u))
    sm = b.evaluate(gi.outputs["SDF Map"], [("UV", "VECTOR", b.xyz(um, v, 0.0))], [("Color", "RGBA"), ("Alpha", "FLOAT")], "SDF mirrored")
    sp = b.evaluate(gi.outputs["SDF Map"], [("UV", "VECTOR", uv0.outputs[0])], [("Color", "RGBA"), ("Alpha", "FLOAT")], "SDF plain")
    mr, mg, _ = b.sep(sm["Color"])
    _, pg, _ = b.sep(sp["Color"])
    b.new_frame("SDF Edge", rows=7, color=(0.15, 0.2, 0.25))
    u3x, u3y, _ = b.sepxyz(uv3.outputs[0])
    nouv3 = b.attr("zzz_no_uv3", "OBJECT", "No UV3 in export: lightmap only").outputs["Factor"]
    ff = b.m("MAXIMUM", s["Face Flag"], nouv3)
    sdf = b.mixf(ff, b.mixf(mir, u3x, u3y), mr, label="SDF")
    inband = b.m("MULTIPLY", b.m("GREATER_THAN", mg, 0.4), b.m("LESS_THAN", mg, 0.95))
    gsel = b.mixf(inband, pg, mg)
    wsm = b.mixf(b.sat(b.m("MULTIPLY", b.m("SUBTRACT", gsel, 0.5), 2.5)), p["Albedo Smoothness"], 0.025)
    wsm = b.m("MULTIPLY", wsm, b.m("MULTIPLY", b.m("LESS_THAN", gsel, 0.9501), b.m("GREATER_THAN", gsel, 0.3999)))
    w = b.m("MAXIMUM", wsm, 0.00001, label="w")
    b.new_frame("Face Bands", rows=7, color=(0.12, 0.2, 0.2))
    t0 = b.m("ADD", b.m("DIVIDE", b.m("MULTIPLY_ADD", sdf, 1.2, -0.6), b.m("MULTIPLY_ADD", w, 4.0, 1.0)), 0.6, label="t0")
    t1 = b.m("SUBTRACT", t0, w)
    t2 = b.m("SUBTRACT", t1, w)
    lit = b.m("MULTIPLY", b.m("SUBTRACT", t2, th), 8.0, clamp=True)
    fr = b.m("MINIMUM", b.m("MULTIPLY", b.m("ADD", b.m("SUBTRACT", th, t2), 0.125), 8.0, clamp=True), b.sat(b.m("DIVIDE", b.m("SUBTRACT", t1, th), w)), label="Front (game _1614)")
    ss = b.m("MINIMUM", b.sat(b.m("DIVIDE", b.m("SUBTRACT", t0, th), w)), b.sat(b.m("DIVIDE", b.m("SUBTRACT", th, t2), w)), label="SSS line (game _1613)")
    sh = b.m("DIVIDE", b.m("SUBTRACT", th, t1), w, clamp=True, label="Shadow (game _1132)")
    b.new_frame("SDF Mask", rows=1, color=(0.2, 0.2, 0.2))
    mask = b.mixf(s["Face Flag"], 1.0, sm["Alpha"], label="Face mask")
    for n, v in (("Lit", lit), ("Front", fr), ("SSS", ss), ("Shadow", sh), ("Mask", mask)):
        g.links.new(v, go.inputs[n])
    finish(g, go, b)


def face_sdf():
    g, gi, go, b = start("ZZZ Face SDF")
    sock(g, "Surface", IN, BU)
    sock(g, "Light", IN, BU)
    sock(g, "ID Params", IN, BU)
    sock(g, "Body Weights", IN, BU)
    sock(g, "SDF Map", IN, CL)
    sock(g, "Hair Map", IN, CL)
    sock(g, "Hair Shadow", IN, BO, True)
    sock(g, "Screen Space", IN, BO, True)
    sock(g, "Width", IN, F, 1.5)
    sock(g, "Weights", OUT, BU)
    sock(g, "Face Mask", OUT, F)
    b.new_frame("", rows=4)
    s = b.unbundle(gi.outputs["Surface"], SURF)
    l = b.unbundle(gi.outputs["Light"], LIGHT)
    bw = b.unbundle(gi.outputs["Body Weights"], WEIGHTS)
    b.new_frame("", rows=1, color=(0.2, 0.22, 0.12), colw=260)
    fb = b.group("ZZZ Face SDF Bands", Dir=l["Dir"], Surface=gi.outputs["Surface"], ID__Params=gi.outputs["ID Params"],
                 SDF__Map=gi.outputs["SDF Map"])
    F_ = fb.outputs
    g.links.new(F_["Mask"], go.inputs["Face Mask"])
    b.new_frame("Blend", rows=7, color=(0.2, 0.2, 0.2))
    face = {"Lit": F_["Lit"], "Front": F_["Front"], "SSS": F_["SSS"], "Shallow": 0.0, "Shallow Fade": 0.0,
            "Shadow": F_["Shadow"], "Shadow Fade": 0.0}
    out = {n: b.mixf(F_["Mask"], bw[n], face[n]) for n, t in WEIGHTS}
    fwd = b.v("NORMALIZE", b.attr("zzz_head_fwd", "OBJECT").outputs["Vector"])
    side = b.v("NORMALIZE", b.attr("zzz_head_side", "OBJECT").outputs["Vector"])
    b.new_frame("Hair Stencil", rows=12, color=(0.25, 0.15, 0.12))
    up = b.v("NORMALIZE", b.attr("zzz_head_up", "OBJECT").outputs["Vector"])
    hp = b.attr("zzz_head_pos", "OBJECT").outputs["Vector"]
    hc = b.attr("zzz_hs_center", "OBJECT").outputs["Vector"]
    hon = b.attr("zzz_hs_on", "OBJECT").outputs["Factor"]
    hrmin, hrspan, _ = b.sepxyz(b.attr("zzz_hs_drange", "OBJECT").outputs["Vector"])
    V = s["View"]
    pw = b.v("SUBTRACT", b.group("ZZZ Position").outputs["Position"], hp)
    cx, cf, cu = b.sepxyz(hc)
    oxr, oyr, ozr = b.sepxyz(b.attr("zzz_hs_xyz", "OBJECT").outputs["Vector"])
    ox = b.m("MULTIPLY", oxr, 0.01)
    oy = b.m("MULTIPLY", oyr, 0.01)
    oz = b.m("MULTIPLY", ozr, 0.01)
    rel = b.xyz(b.m("SUBTRACT", b.m("SUBTRACT", b.v("DOT_PRODUCT", pw, side), cx), ox),
                b.m("SUBTRACT", b.m("SUBTRACT", b.v("DOT_PRODUCT", pw, fwd), cf), oz),
                b.m("SUBTRACT", b.m("SUBTRACT", b.v("DOT_PRODUCT", pw, up), cu), oy))
    vl = b.xyz(b.v("DOT_PRODUCT", V, side), b.v("DOT_PRODUCT", V, fwd), b.v("DOT_PRODUCT", V, up))

    def shell_at(q):
        qs, qf, qu = b.sepxyz(q)
        rq = b.v("LENGTH", q)
        th = b.m("ARCTAN2", qs, qf)
        ph = b.m("ARCSINE", b.m("DIVIDE", qu, b.m("MAXIMUM", rq, 0.00001), clamp=False))
        uv = b.xyz(b.m("MULTIPLY_ADD", th, 0.15915494, 0.5), b.m("MULTIPLY_ADD", ph, 0.31830989, 0.5), 0.0)
        smp = b.evaluate(gi.outputs["Hair Map"], [("UV", "VECTOR", uv)], [("Mask", "FLOAT"), ("Depth", "FLOAT"), ("Offset", "FLOAT")], "Proxy shell map")
        return rq, smp

    b.new_frame("Hair Stencil March", rows=12, color=(0.25, 0.15, 0.12))
    steps, tmax, thick = 12, 0.1, 0.015
    ri, ro = b.repeat([("Hit", "FLOAT", 0.0)], steps)
    t = b.m("MULTIPLY", b.m("ADD", ri.outputs["Iteration"], 0.5), tmax / steps)
    q = b.v("ADD", rel, b.v("SCALE", vl, scale=t))
    rq, sq = shell_at(q)
    rin = b.m("MULTIPLY_ADD", sq["Depth"], hrspan, hrmin)
    inside = b.m("MULTIPLY", b.m("GREATER_THAN", rq, rin), b.m("LESS_THAN", rq, b.m("ADD", rin, thick)))
    g.links.new(b.m("MAXIMUM", ri.outputs["Hit"], b.m("MULTIPLY", inside, sq["Mask"])), ro.inputs["Hit"])
    hm = ro.outputs["Hit"]
    hm_proxy = b.m("MULTIPLY", hm, hon, label="hair stencil (proxy shell)")
    hm = b.switch("FLOAT", gi.outputs["Screen Space"], hm_proxy, 0.0, "Screen Space (done in the compositor)")
    hlit = b.switch("FLOAT", gi.outputs["Hair Shadow"], 1.0, b.m("SUBTRACT", 1.0, hm, clamp=True), "Hair Shadow")
    b.new_frame("Hair Shadow", rows=7, color=(0.25, 0.15, 0.12))
    final = [(n, t, b.mixf(hlit, 1.0 if n == "Shadow" else 0.0, out[n])) for n, t in WEIGHTS]
    g.links.new(b.bundle(final), go.inputs["Weights"])
    finish(g, go, b)


def cast_shadow():
    g, gi, go, b = start("ZZZ Cast Shadow")
    sock(g, "Weights", IN, BU)
    sock(g, "Surface", IN, BU)
    sock(g, "Light", IN, BU)
    sock(g, "Face Mask", IN, F, 0.0)
    sock(g, "Receive Shadows", IN, F, 1.0)
    sock(g, "Normal Bias", IN, F, 0.01)
    sock(g, "Soft Shadows", IN, BO, False)
    sock(g, "Weights", OUT, BU)
    sock(g, "Lit", OUT, F)
    b.new_frame("", rows=3)
    s = b.unbundle(gi.outputs["Surface"], [("Geo Normal", "VECTOR"), ("Normal", "VECTOR")])
    l = b.unbundle(gi.outputs["Light"], [("Dir", "VECTOR"), ("Shadow Strength", "FLOAT"), ("Shadow Filter", "FLOAT")])
    w = b.unbundle(gi.outputs["Weights"], WEIGHTS)
    b.new_frame("Ray Start", rows=6, color=(0.2, 0.22, 0.12))
    p = b.v("ADD", b.group("ZZZ Position").outputs["Position"], b.v("SCALE", s["Geo Normal"], scale=gi.outputs["Normal Bias"]))
    p = b.v("ADD", p, b.v("SCALE", l["Dir"], scale=b.mixf(gi.outputs["Face Mask"], 0.06, 0.15, "0.06 / face 0.15")))
    b.new_frame("Filter Plane", rows=4, color=(0.15, 0.2, 0.25))
    t1 = b.v("NORMALIZE", b.v("CROSS_PRODUCT", l["Dir"], (0.0, 0.0, 1.0)))
    t1 = b.v("NORMALIZE", b.v("ADD", t1, (0.0001, 0.0002, 0.0)))
    t2 = b.v("NORMALIZE", b.v("CROSS_PRODUCT", l["Dir"], t1))
    tx = l["Shadow Filter"]
    b.new_frame("Soft Shadow", rows=9, color=(0.15, 0.2, 0.25))
    taps = [(-1, -1), (-1, 1), (1, -1), (1, 1), (0, 0)]
    acc = None
    for ox, oy in taps:
        q = p
        if ox or oy:
            q = b.v("ADD", p, b.v("ADD", b.v("SCALE", t1, scale=b.m("MULTIPLY", tx, float(ox))), b.v("SCALE", t2, scale=b.m("MULTIPLY", tx, float(oy)))))
        sr = b.new("ShaderNodeShadowRaycast")
        b.put(sr.inputs["Position"], q)
        r, _, _ = b.sep(sr.outputs["Color"])
        acc = r if acc is None else b.m("ADD", acc, r)
    soft = b.m("MULTIPLY", acc, 1.0 / len(taps), label="5-tap shadow")
    b.new_frame("Hard Shadow", rows=3, color=(0.15, 0.2, 0.25))
    one = b.new("ShaderNodeShadowRaycast")
    b.put(one.inputs["Position"], p)
    fast, _, _ = b.sep(one.outputs["Color"])
    sv = b.switch("FLOAT", gi.outputs["Soft Shadows"], fast, soft, "Soft Shadows")
    b.new_frame("Shadow", rows=7, color=(0.25, 0.15, 0.12))
    lt = b.m("MULTIPLY", sv, 4.0, clamp=True, label="lit at .25")
    ndl = b.v("DOT_PRODUCT", s["Normal"], l["Dir"], label="N.L")
    fade = b.smooth01(b.m("DIVIDE", b.m("SUBTRACT", ndl, 0.05), 0.3, label="terminator"))
    lt = b.mixf(fade, 1.0, lt, "no cast at edge")
    k = b.m("MULTIPLY", l["Shadow Strength"], gi.outputs["Receive Shadows"])
    lit = b.m("SUBTRACT", 1.0, b.m("MULTIPLY", k, b.m("SUBTRACT", 1.0, lt)), label="lit")
    b.new_frame(None, rows=7, color=(0.12, 0.2, 0.2))
    out = [(n, t, b.mixf(lit, 1.0 if n == "Shadow" else 0.0, w[n])) for n, t in WEIGHTS]
    g.links.new(b.bundle(out), go.inputs["Weights"])
    g.links.new(lit, go.inputs["Lit"])
    finish(g, go, b)


def diffuse_color():
    g, gi, go, b = start("ZZZ Diffuse Color")
    sock(g, "Surface", IN, BU)
    sock(g, "Light", IN, BU)
    sock(g, "ID Params", IN, BU)
    sock(g, "Weights", IN, BU)
    sock(g, "SSS", IN, BO, True)
    sock(g, "Light Result", OUT, C)
    b.new_frame("", rows=4)
    s = b.unbundle(gi.outputs["Surface"], SURF)
    l = b.unbundle(gi.outputs["Light"], LIGHT)
    p = b.unbundle(gi.outputs["ID Params"], IDP)
    W = b.unbundle(gi.outputs["Weights"], WEIGHTS)
    b.new_frame("Tints", rows=6, color=(0.2, 0.15, 0.12))
    tint = {n: b.mixc(s["Is Skin"], l["Post " + n], l["Skin " + n], label=n + " Tint") for n in TN}
    tint["Sss"] = b.switch("RGBA", gi.outputs["SSS"], tint["Front"], tint["Sss"], "SSS (off: Front tint)")
    b.new_frame("Lit", rows=6, color=(0.25, 0.22, 0.12))
    lit = b.v("ADD", b.v("SCALE", tint["Front"], scale=W["Front"]), b.v("SCALE", tint["Sss"], scale=W["SSS"]))
    lit = b.v("MULTIPLY", b.v("ADD", lit, b.xyz(W["Lit"], W["Lit"], W["Lit"])), l["Color"], label="Lit part")
    lr, lg, lb = b.sep(l["Color"])
    lnorm = b.v("SCALE", l["Color"], scale=b.m("MINIMUM", b.m("DIVIDE", 1.0, b.m("MAXIMUM", b.m("MAXIMUM", b.m("MAXIMUM", lr, lg), lb), 0.00001)), 1.0))
    b.new_frame("Shadow Colors", rows=6, color=(0.12, 0.15, 0.25))
    s1 = b.v("SCALE", b.v("MULTIPLY", p["Shallow Color"], tint["Shallow"]), scale=W["Shallow"])
    s2 = b.v("SCALE", b.v("MULTIPLY", p["Shallow Color"], tint["Shallow Fade"]), scale=W["Shallow Fade"])
    s3 = b.v("SCALE", b.v("MULTIPLY", p["Shadow Color"], tint["Shadow"]), scale=W["Shadow"])
    s4 = b.v("SCALE", b.v("MULTIPLY", p["Shadow Color"], tint["Shadow Fade"]), scale=W["Shadow Fade"])
    shade = b.v("MULTIPLY", b.v("ADD", b.v("ADD", s1, s2), b.v("ADD", s3, s4)), lnorm, label="Shade part")
    res = b.v("ADD", lit, shade, label="Light result")
    g.links.new(res, go.inputs["Light Result"])
    finish(g, go, b)


def cloth():
    g, gi, go, b = start("ZZZ Cloth Albedo")
    sock(g, "Surface", IN, BU)
    sock(g, "Light", IN, BU)
    sock(g, "NdotL", IN, F)
    sock(g, "Albedo", OUT, C)
    b.new_frame("", rows=2)
    s = b.unbundle(gi.outputs["Surface"], SURF)
    l = b.unbundle(gi.outputs["Light"], LIGHT)
    ndl = gi.outputs["NdotL"]
    albedo = s["Albedo"]
    b.new_frame("Darkening", rows=7, color=(0.22, 0.15, 0.2))
    nl2 = b.v("DOT_PRODUCT", l["Dir"], b.mixv(s["Flag"], s["Geo Normal"], s["Normal"]))
    d = b.sat(b.m("MULTIPLY_ADD", b.m("SUBTRACT", nl2, ndl), -3.0, 1.0))
    d = b.m("MINIMUM", b.m("MULTIPLY", b.m("MULTIPLY", d, 2.0), b.m("SQRT", d)), 1.0)
    sndl = b.sat(ndl)
    k = b.m("MULTIPLY_ADD", b.m("SUBTRACT", b.m("MULTIPLY", b.m("MULTIPLY_ADD", ndl, 0.5, 0.5), d), sndl), 0.5, sndl)
    b.new_frame("Albedo Curve", rows=7, color=(0.22, 0.15, 0.2))
    lum = b.v("DOT_PRODUCT", albedo, (0.29, 0.6, 0.11))
    k1 = b.m("MULTIPLY_ADD", lum, 0.2875, 1.4375)
    ar, ag, ab = b.sep(albedo)
    an = b.v("SCALE", albedo, scale=b.m("DIVIDE", 1.0, b.m("MAXIMUM", b.m("MAXIMUM", b.m("MAXIMUM", ar, ag), ab), 1.0)))
    pw = b.powc(an, b.m("MULTIPLY_ADD", k, b.m("SUBTRACT", 1.0, k1), k1))
    mid = b.v("MULTIPLY_ADD", b.v("SUBTRACT", pw, albedo), (0.5, 0.5, 0.5), albedo)
    resa = b.mixc(b.sat(nl2), mid, pw)
    resb = b.v("SCALE", b.powc(albedo, b.m("MULTIPLY_ADD", lum, 0.4, 1.0)), scale=b.m("MULTIPLY_ADD", lum, -0.05, 1.05))
    b.new_frame(None, rows=2, color=(0.2, 0.2, 0.2))
    out = b.mixc(s["Is Skin"], b.mixc(s["Flag"], resa, resb), albedo)
    g.links.new(out, go.inputs["Albedo"])
    finish(g, go, b)


def specular():
    g, gi, go, b = start("ZZZ Specular")
    sock(g, "Surface", IN, BU)
    sock(g, "Light", IN, BU)
    sock(g, "ID Params", IN, BU)
    sock(g, "Material", IN, BU)
    sock(g, "Albedo", IN, C)
    sock(g, "NdotL", IN, F)
    sock(g, "X", IN, F)
    sock(g, "Specular", OUT, C)
    b.new_frame("", rows=4)
    s = b.unbundle(gi.outputs["Surface"], SURF)
    l = b.unbundle(gi.outputs["Light"], LIGHT)
    p = b.unbundle(gi.outputs["ID Params"], IDP)
    mt = b.unbundle(gi.outputs["Material"], MAT)
    b.new_frame("Remap", rows=4, color=(0.15, 0.2, 0.25))
    ci, co = b.closure([("D", "FLOAT")], [("R", "FLOAT")], "Remap")
    g.links.new(b.sat(b.m("MULTIPLY_ADD", b.m("MULTIPLY", ci.outputs["D"], p["Specular Range"]), 0.75, 0.25)), co.inputs["R"])
    remap = co.outputs[0]
    b.new_frame("Half Vector", rows=5, color=(0.25, 0.25, 0.12))
    H = b.v("NORMALIZE", b.v("ADD", s["View"], l["Dir"]))
    nl = b.evaluate(remap, [("D", "FLOAT", gi.outputs["NdotL"])], [("R", "FLOAT")], "N.L")["R"]
    nh = b.evaluate(remap, [("D", "FLOAT", b.v("DOT_PRODUCT", s["Normal"], H))], [("R", "FLOAT")], "N.H")["R"]
    lh = b.evaluate(remap, [("D", "FLOAT", b.v("DOT_PRODUCT", l["Dir"], H))], [("R", "FLOAT")], "L.H")["R"]
    b.new_frame("GGX", rows=7, color=(0.25, 0.25, 0.12))
    gl = s["Smooth"]
    a = b.m("POWER", b.m("SUBTRACT", 1.0, gl), 2.0)
    a2 = b.m("MULTIPLY", a, a)
    dd = b.m("POWER", b.m("MULTIPLY_ADD", b.m("MULTIPLY", nh, nh), b.m("SUBTRACT", a2, 1.0), 1.00001), 2.0)
    den = b.m("MULTIPLY", b.m("MULTIPLY", b.m("MAXIMUM", b.m("MULTIPLY", lh, lh), 0.1), dd), b.m("MULTIPLY_ADD", a, 4.0, 2.0))
    sp = b.m("SUBTRACT", b.m("DIVIDE", a2, den), gl, clamp=True)
    sp = b.m("DIVIDE", b.m("MULTIPLY", sp, nl), b.m("MAXIMUM", a, 0.00001))
    b.new_frame("Toon Step", rows=3, color=(0.25, 0.25, 0.12))
    sp = b.m("MULTIPLY", sp, b.m("MULTIPLY", p["Toon Specular"], p["Model Size"]))
    sp = b.m("MULTIPLY", b.m("MULTIPLY", sp, 10.0, clamp=True), 100.0)
    sp = b.m("MULTIPLY", sp, s["Spec Mask"])
    b.new_frame("Hair Highlight", rows=8, color=(0.22, 0.15, 0.2))
    shp = b.sat(b.m("MULTIPLY_ADD", gi.outputs["X"], 1.5, -0.5))
    shp = b.m("MULTIPLY", shp, shp)
    nhr = b.sat(b.v("DOT_PRODUCT", s["Normal"], H))
    thr = b.m("SUBTRACT", 1.0, b.m("MULTIPLY", shp, nhr))
    smk = b.m("DIVIDE", b.m("SUBTRACT", s["Spec Mask"], thr), b.m("MAXIMUM", p["Shape Softness"], 0.00001), clamp=True)
    sint = b.m("MULTIPLY", b.m("MULTIPLY", b.m("MINIMUM", b.m("DIVIDE", 0.166663, b.m("MAXIMUM", b.m("MULTIPLY", lh, lh), 0.1)), 1.0), nl), 100.0)
    shape_sp = b.m("MULTIPLY", sint, smk)
    b.new_frame("Specular Color", rows=5, color=(0.25, 0.25, 0.12))
    sp = b.mixf(b.m("GREATER_THAN", p["Highlight Shape"], 0.5), sp, shape_sp)
    sp = b.m("MULTIPLY", sp, mt["Spec Intensity"])
    f0 = b.mixc(s["Metal"], (0.04, 0.04, 0.04), gi.outputs["Albedo"])
    spec = b.v("SCALE", b.v("MULTIPLY", p["Specular Color"], f0), scale=sp)
    g.links.new(spec, go.inputs["Specular"])
    finish(g, go, b)


def rim(ui=False):
    g, gi, go, b = start("ZZZ Rim UI" if ui else "ZZZ Rim")
    sock(g, "Surface", IN, BU)
    sock(g, "Light", IN, BU)
    sock(g, "ID Params", IN, BU)
    sock(g, "NdotL", IN, F)
    sock(g, "Lit", IN, F, 1.0)
    if ui:
        sock(g, "ID", IN, I, 0)
        for i in range(1, 6):
            sock(g, "UI Sun Color %d" % i, IN, C, (1.0, 1.0, 1.0))
    sock(g, "Rim", OUT, C)
    sock(g, "Edge", OUT, F)
    b.new_frame("", rows=3)
    s = b.unbundle(gi.outputs["Surface"], SURF)
    l = b.unbundle(gi.outputs["Light"], LIGHT)
    p = b.unbundle(gi.outputs["ID Params"], IDP)
    lit = gi.outputs["Lit"]
    skin = s["Is Skin"]
    b.new_frame("Smoothstep", rows=4, color=(0.15, 0.2, 0.25))
    ci, co = b.closure([("X", "FLOAT")], [("Y", "FLOAT")], "Smoothstep")
    g.links.new(b.smooth01(ci.outputs["X"]), co.inputs["Y"])
    ss = co.outputs[0]
    b.new_frame("Fresnel", rows=7, color=(0.12, 0.15, 0.25))
    dist = b.new("ShaderNodeCameraData").outputs["View Distance"]
    k = b.m("MINIMUM", b.m("MULTIPLY", dist, 0.083333336), 1.0)
    fr = b.m("SUBTRACT", 1.0, b.v("DOT_PRODUCT", s["View"], s["Normal"]))
    if ui:
        thr = b.m("MULTIPLY_ADD", k, -0.45, b.mixf(skin, 0.65, 0.75), label="UI: .75 skin / .65 - .45 k")
        fs = b.mixf(skin, 3.3333333, 5.0, label="UI: 5 skin / 3.33")
        rm = b.evaluate(ss, [("X", "FLOAT", b.m("MULTIPLY", b.m("SUBTRACT", fr, thr), fs, clamp=True))], [("Y", "FLOAT")], "Fresnel edge")["Y"]
    else:
        thr = b.m("MULTIPLY_ADD", k, -0.3, 0.6)
        rm = b.evaluate(ss, [("X", "FLOAT", b.m("MULTIPLY", b.m("SUBTRACT", fr, thr), 5.0, clamp=True))], [("Y", "FLOAT")], "Fresnel edge")["Y"]
    g.links.new(rm, go.inputs["Edge"])
    b.new_frame("Rim Rotation", rows=5, color=(0.2, 0.15, 0.25))
    rup = b.new("ShaderNodeVectorRotate", "Rim up axis", rotation_type="EULER_XYZ")
    b.put(rup.inputs["Vector"], (0.0, 0.0, 1.0))
    g.links.new(l["Rim Rotation"], rup.inputs["Rotation"])
    rdir = b.new("ShaderNodeVectorRotate", "Rim light direction", rotation_type="EULER_XYZ")
    g.links.new(l["Dir"], rdir.inputs["Vector"])
    g.links.new(l["Rim Rotation"], rdir.inputs["Rotation"])
    up, ld = rup.outputs[0], rdir.outputs[0]
    b.new_frame("Back Light", rows=8, color=(0.12, 0.15, 0.25))
    bl = b.sat(b.m("MULTIPLY_ADD", b.v("DOT_PRODUCT", s["View"], ld), -0.5, 0.5))
    nz = b.v("DOT_PRODUCT", s["Normal"], up)
    h = b.m("MULTIPLY_ADD", nz, 0.5, 0.5)
    ndl = b.m("ADD", gi.outputs["NdotL"], b.m("SUBTRACT", b.v("DOT_PRODUCT", s["Normal"], ld), b.v("DOT_PRODUCT", s["Normal"], l["Dir"])),
              label="N.L with the rim rotation applied")
    vcb = s["VC B"]
    if ui:
        back = b.m("MULTIPLY_ADD", b.m("MULTIPLY", bl, bl), 0.5, 0.5, label="UI: .5 + .5 b^2")
        hs = b.evaluate(ss, [("X", "FLOAT", b.sat(b.mixf(skin, b.m("MULTIPLY", h, h), h)))], [("Y", "FLOAT")], "Height")["Y"]
        hk = b.m("MULTIPLY_ADD", b.m("POWER", hs, 5.0), b.mixf(skin, 0.3, -0.5), b.mixf(skin, 0.7, 1.0), label="UI: skin 1 - .5 h5 / .7 + .3 h5")
        hy = b.m("MULTIPLY", hs, hk)
        nlt = b.m("MULTIPLY_ADD", b.m("MULTIPLY", b.sat(ndl), lit), 0.95, 0.05, label="UI: .05 + .95 sat(N.L) shadow")
    else:
        back = b.m("MULTIPLY_ADD", bl, 0.8, 0.2)
        hs = b.evaluate(ss, [("X", "FLOAT", b.m("MULTIPLY", b.m("SUBTRACT", b.m("POWER", h, 2.0), 0.2), 1.25, clamp=True))], [("Y", "FLOAT")], "Height")["Y"]
        hy = b.m("MULTIPLY", hs, b.m("MULTIPLY_ADD", b.m("POWER", hs, 5.0), 0.5, 0.5))
        nlt = b.m("MULTIPLY_ADD", b.m("MULTIPLY_ADD", ndl, 0.5, 0.5), 1.4, 0.1)
    hy = b.m("MULTIPLY_ADD", b.m("SUBTRACT", hy, 0.1), l["Rim Style Height"], 0.1, label="_RimGlowStyleForChara.x: 0.1 + x (h - 0.1)")
    b.new_frame("Below / Distance", rows=6, color=(0.12, 0.15, 0.25))
    if ui:
        down = 1.0
    else:
        vz = b.v("DOT_PRODUCT", s["View"], up)
        dk = b.mixf(b.m("GREATER_THAN", vcb, 0.001), b.m("ADD", s["Metal"], 2.5), 4.5)
        down = b.m("MULTIPLY_ADD", b.m("MULTIPLY", vz, -1.0, clamp=True), dk, -0.5)
        down = b.m("MULTIPLY_ADD", down, l["Rim Style Below"], 1.0, label="_RimGlowStyleForChara.y: 1 + y (sat(-V.z) k - 0.5)")
    fade = b.m("MULTIPLY_ADD", b.m("MULTIPLY_ADD", dist, 0.2, -1.0, clamp=True), -0.7, 1.0)
    b.new_frame("Light Tint", rows=6, color=(0.25, 0.25, 0.12))
    if ui:
        sun = b.index_switch("RGBA", gi.outputs["ID"], [gi.outputs["UI Sun Color %d" % i] for i in range(1, 6)], "UI Sun Color")
        sr, sg, sb = b.sep(sun)
        lum = b.m("ADD", b.m("ADD", b.m("MULTIPLY", sr, 0.3), b.m("MULTIPLY", sg, 0.6)), b.m("MULTIPLY", sb, 0.1), label="UI sun luminance")
        lc = b.mixc(skin, b.xyz(lum, lum, lum), sun, label="UI: grey sun off skin")
        mean = b.mixf(skin, lum, b.m("MULTIPLY", b.m("ADD", b.m("ADD", sr, sg), sb), 0.33))
    else:
        lc = l["Color"]
        lr, lg, lb = b.sep(lc)
        mean = b.m("MULTIPLY", b.m("ADD", b.m("ADD", lr, lg), lb), 0.33)
    l2 = b.v("MULTIPLY", lc, lc)
    l4 = b.v("MULTIPLY", l2, l2)
    l8 = b.v("MULTIPLY", l4, l4)
    q8 = b.m("MAXIMUM", b.m("MULTIPLY", b.v("DOT_PRODUCT", l8, (1.0, 1.0, 1.0)), 0.7), 0.01)
    tint = b.v("SCALE", l8, scale=b.m("DIVIDE", mean, q8))
    b.new_frame("Ambient Tint", rows=5, color=(0.2, 0.15, 0.12))
    amb = l["Ambient"]
    tint = b.mixc(lit, amb, tint, label="cast shadow: ambient")
    wb = b.m("POWER", b.sat(b.m("MULTIPLY_ADD", b.v("DOT_PRODUCT", s["View"], ld), -0.5, 0.5)), 40.0, label="strong back light")
    tint = b.mixc(wb, tint, amb, label="back light: ambient")
    b.new_frame("Surface Hue", rows=8, color=(0.25, 0.25, 0.12))
    metal = s["Metal"]
    dalb = b.v("SCALE", s["Albedo"], scale=b.m("MULTIPLY_ADD", metal, -0.96, 1.0))
    dr, dg, db = b.sep(dalb)
    dm = b.m("MULTIPLY", b.m("ADD", b.m("ADD", dr, dg), db), 0.33)
    kk = b.m("MULTIPLY", b.m("MULTIPLY_ADD", b.m("MULTIPLY", dm, dm), -0.2, 1.0), 0.1)
    p02 = b.xyz(b.m("POWER", b.sat(dr), 0.2), b.m("POWER", b.sat(dg), 0.2), b.m("POWER", b.sat(db), 0.2))
    hue = b.v("SCALE", b.v("NORMALIZE", p02), scale=kk)
    f0 = b.mixc(metal, (0.04, 0.04, 0.04, 1.0), s["Albedo"])
    base = b.mixc(metal, hue, f0, label="non-metal hue / metal F0")
    b.new_frame("Rim Color", rows=8, color=(0.25, 0.25, 0.12))
    shade = b.m("ADD", lit, 0.6, clamp=True, label="game fp 741-745: sat(0.6 + lit)")
    mask = b.m("MULTIPLY", b.m("MULTIPLY", b.m("MULTIPLY", rm, back), b.m("MULTIPLY", hy, nlt)),
               b.m("MULTIPLY", fade, shade) if ui else b.m("MULTIPLY", b.m("MULTIPLY", down, fade), shade))
    if ui:
        half = 48.0
    else:
        half = b.mixf(b.m("GREATER_THAN", vcb, 0.5), 48.0, 24.0, label="48, or 24 where vertex B > 0.5")
    amp = b.m("MULTIPLY", b.m("MULTIPLY", l["Rim Intensity"], half), mask)
    col = b.v("MULTIPLY", b.v("MULTIPLY", tint, base), b.v("MULTIPLY", p["Rim Glow Light Color"], l["Rim Color"]))
    rc = b.v("SCALE", col, scale=amp)
    cr, cg, cb2 = b.sep(rc)
    ssum = b.m("ADD", b.m("ADD", cr, cg), cb2)
    boost = b.m("MULTIPLY_ADD", b.m("MULTIPLY", ssum, ssum), 0.05, 1.0)
    if ui:
        boost = b.m("MULTIPLY", boost, b.mixf(b.m("GREATER_THAN", vcb, 0.5), 1.0, 0.2), label="UI: x .2 where vertex B > .5")
    g.links.new(b.v("SCALE", rc, scale=boost), go.inputs["Rim"])
    finish(g, go, b)


def flipbook(b, uv, grid, tt):
    gx, gy, _ = b.sepxyz(b.v("MAXIMUM", grid, (0.0001, 0.0001, 1.0)))
    n = b.m("MULTIPLY", gx, gy)
    f = b.m("FRACT", b.m("DIVIDE", tt, n), label="frame phase")
    ox = b.m("DIVIDE", b.m("FLOOR", b.m("MULTIPLY", f, n)), gx)
    oy = b.m("DIVIDE", b.m("FLOOR", b.m("MULTIPLY", b.m("SUBTRACT", 1.0, f), gy)), gy)
    return b.v("MULTIPLY_ADD", uv, b.xyz(gx, gy, 1.0), b.xyz(ox, oy, 0.0), label="flip-book UV")


def electro():
    g, gi, go, b = start("ZZZ Electro")
    sock(g, "Pattern Map", IN, CL)
    sock(g, "Crackle Map", IN, CL)
    sock(g, "UV2", IN, BO, False)
    for n, d in (("Pattern Tiling", (1.0, 1.0, 0.0)), ("Pattern Offset", (0.0, 0.0, 0.0)), ("Pattern Grid", (1.0, 1.0, 0.0)),
                 ("Crackle Tiling", (1.0, 1.0, 0.0)), ("Crackle Offset", (0.0, 0.0, 0.0)), ("Crackle Grid", (1.0, 1.0, 0.0))):
        sock(g, n, IN, V, d)
    sock(g, "Pattern Flip", IN, F, 0.0)
    sock(g, "Crackle Flip", IN, F, 0.0)
    sock(g, "Crackle Channel", IN, I, 0)
    sock(g, "Property Color", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Property Alpha", IN, F, 1.0)
    sock(g, "Detail Color", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Detail Alpha", IN, F, 1.0)
    sock(g, "Fresnel Color", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Fresnel Alpha", IN, F, 1.0)
    sock(g, "Fresnel Mask Width", IN, F, 1.0)
    sock(g, "Fresnel Width", IN, F, 1.0)
    sock(g, "Fresnel Flashing", IN, F, 0.0)
    sock(g, "Add", OUT, C)
    G = gi.outputs
    b.new_frame("Fresnel", rows=7, color=(0.15, 0.2, 0.25))
    t = fx_time(b)
    geo = b.new("ShaderNodeNewGeometry")
    fr = b.m("SUBTRACT", 1.0, b.sat(b.v("DOT_PRODUCT", geo.outputs["Normal"], geo.outputs["Incoming"])), label="1 - N.V")
    fr = b.m("MAXIMUM", fr, 1e-6)
    fm = b.m("POWER", fr, G["Fresnel Mask Width"], label="mask fresnel")
    fw = b.m("POWER", fr, G["Fresnel Width"], label="glow fresnel")
    b.new_frame("Pattern", rows=8, color=(0.22, 0.15, 0.2))
    uv = b.switch("VECTOR", G["UV2"], b.new("ShaderNodeUVMap", uv_map="UV0").outputs["UV"],
                  b.new("ShaderNodeUVMap", uv_map="UV2").outputs["UV"], "UV0 or UV2")
    pu = flipbook(b, b.v("MULTIPLY_ADD", uv, G["Pattern Tiling"], G["Pattern Offset"]), G["Pattern Grid"],
                  b.m("MULTIPLY", t, G["Pattern Flip"]))
    pat = b.evaluate(G["Pattern Map"], [("UV", "VECTOR", pu)], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Pattern")["Color"]
    prop = b.v("SCALE", G["Property Color"], scale=b.m("MULTIPLY", G["Property Alpha"], fm), label="property colour")
    b.new_frame("Crackle", rows=8, color=(0.25, 0.2, 0.15))
    wx, wy, _ = b.sepxyz(b.new("ShaderNodeTexCoord").outputs["Window"])
    suv = b.xyz(wx, b.m("SUBTRACT", 1.0, wy), 0.0, label="screen UV (top-left)")
    cu = b.v("MULTIPLY", G["Crackle Tiling"], b.v("MULTIPLY_ADD", suv, G["Crackle Tiling"], G["Crackle Offset"]), label="ST")
    outs = []
    for grid, tt, label in ((G["Crackle Grid"], b.m("MULTIPLY", t, G["Crackle Flip"]), "Crackle A"),
                            (b.v("ADD", G["Crackle Grid"], (1.0, 1.0, 0.0)), b.m("MULTIPLY", t, b.m("ADD", G["Crackle Flip"], 2.0)), "Crackle B")):
        s = b.evaluate(G["Crackle Map"], [("UV", "VECTOR", flipbook(b, cu, grid, tt))], [("Color", "RGBA"), ("Alpha", "FLOAT")], label)
        r, gg, bb = b.sep(s["Color"])
        outs.append(b.index_switch("FLOAT", G["Crackle Channel"], [r, gg, bb, s["Alpha"]], "channel"))
    mask = b.m("MULTIPLY", b.m("MULTIPLY", outs[0], outs[1]), b.m("MULTIPLY", G["Detail Alpha"], fm), label="crackle mask")
    b.new_frame("Glow", rows=8, color=(0.25, 0.25, 0.12))
    flash = b.m("MULTIPLY_ADD", b.m("MULTIPLY_ADD", b.m("SINE", b.m("MULTIPLY", t, G["Fresnel Flashing"])), 0.5, 0.5), 0.4, 0.1, label="flash .1-.5")
    glow = b.v("SCALE", G["Fresnel Color"], scale=b.m("MULTIPLY", b.m("MULTIPLY", G["Fresnel Alpha"], fw), flash))
    add = b.v("ADD", b.v("ADD", b.v("SCALE", G["Detail Color"], scale=mask), glow), b.v("MULTIPLY", prop, pat))
    g.links.new(add, go.inputs["Add"])
    value_barrier(g, b)
    finish(g, go, b)


BURN_MAPS = ["Fire Map", "Mask Map", "Ember Map"]
BURN_FLAGS = ["Fire UV2", "Mask UV2", "Ember UV2"]
BURN_VECS = ["Fire Tiling", "Fire Offset", "Fire Speed", "Mask Tiling", "Mask Offset", "Mask Speed", "Ember Tiling",
             "Ember Offset", "Ember Speed", "Normal UV Speed"]
BURN_FLOATS = ["Tex UV Flip Speed", "Mask UV Flip Speed", "Fresnel Flashing", "Fresnel Mask Width", "Fresnel Width",
               "Property Alpha", "Detail Alpha"]
BURN_INTS = ["Mask Channel", "Ember Channel"]
BURN_COLORS = ["Property Color", "Detail Color"]


def smooth01(b, x, label):
    x = b.sat(x)
    return b.m("MULTIPLY", b.m("MULTIPLY", x, x), b.m("MULTIPLY_ADD", x, -2.0, 3.0), label=label)


def burn():
    g, gi, go, b = start("ZZZ Burn")
    sock(g, "Fire Map", IN, CL)
    sock(g, "Mask Map", IN, CL)
    sock(g, "Ember Map", IN, CL)
    for n in ("Fire UV2", "Mask UV2", "Ember UV2"):
        sock(g, n, IN, BO, False)
    for n, d in (("Fire Tiling", (1.0, 1.0, 0.0)), ("Fire Offset", (0.0, 0.0, 0.0)), ("Fire Speed", (0.0, 0.0, 0.0)),
                 ("Mask Tiling", (1.0, 1.0, 0.0)), ("Mask Offset", (0.0, 0.0, 0.0)), ("Mask Speed", (0.0, 0.0, 0.0)),
                 ("Ember Tiling", (1.0, 1.0, 0.0)), ("Ember Offset", (0.0, 0.0, 0.0)), ("Ember Speed", (0.0, 0.0, 0.0)),
                 ("Normal UV Speed", (0.0, 0.0, 0.0))):
        sock(g, n, IN, V, d)
    for n, d in (("Tex UV Flip Speed", 0.0), ("Mask UV Flip Speed", 1.0), ("Fresnel Flashing", 0.0),
                 ("Fresnel Mask Width", 1.0), ("Fresnel Width", 0.0), ("Property Alpha", 1.0), ("Detail Alpha", 1.0)):
        sock(g, n, IN, F, d)
    sock(g, "Mask Channel", IN, I, 0)
    sock(g, "Ember Channel", IN, I, 0)
    sock(g, "Property Color", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Detail Color", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Fire", OUT, C)
    sock(g, "Mask", OUT, F)
    sock(g, "Add", OUT, C)
    G = gi.outputs
    b.new_frame("UVs", rows=8, color=(0.15, 0.2, 0.25))
    t = fx_time(b)
    geo = b.new("ShaderNodeNewGeometry")
    nx, _, nz = b.sepxyz(geo.outputs["Normal"])
    wob = b.v("SCALE", b.xyz(nx, nz, 0.0), scale=G["Tex UV Flip Speed"], label="normal xy wobble")
    uv0 = b.new("ShaderNodeUVMap", uv_map="UV0").outputs["UV"]
    uv1 = b.new("ShaderNodeUVMap", uv_map="UV2").outputs["UV"]

    def st(flag, name):
        return b.v("MULTIPLY_ADD", b.switch("VECTOR", G[flag], uv0, uv1, flag), G[name + " Tiling"], G[name + " Offset"], label=name + " ST")

    def moving(base, speed, label):
        return b.v("FRACTION", b.v("ADD", b.v("MULTIPLY_ADD", G[speed], b.xyz(t, t, 0.0), base), wob), label=label)

    fuv = moving(st("Fire UV2", "Fire"), "Fire Speed", "fire UV")
    muv = moving(st("Mask UV2", "Mask"), "Mask Speed", "mask UV")
    b.new_frame("Fire Mask", rows=10, color=(0.22, 0.15, 0.2))
    fire = b.evaluate(G["Fire Map"], [("UV", "VECTOR", fuv)], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Fire")["Color"]
    ms = b.evaluate(G["Mask Map"], [("UV", "VECTOR", muv)], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Mask")
    mr, mg, mb = b.sep(ms["Color"])
    m = b.index_switch("FLOAT", G["Mask Channel"], [mr, mg, mb, ms["Alpha"]], "mask channel")
    m = smooth01(b, b.m("DIVIDE", b.m("SUBTRACT", m, G["Fresnel Flashing"]), b.m("MAXIMUM", G["Mask UV Flip Speed"], 1e-4)), "soft threshold")
    fr = b.m("MAXIMUM", b.m("SUBTRACT", 1.0, b.sat(b.v("DOT_PRODUCT", geo.outputs["Normal"], geo.outputs["Incoming"]))), 1e-6, label="1 - N.V")
    m = b.m("MULTIPLY", m, b.m("POWER", fr, G["Fresnel Mask Width"]), label="x fresnel ^ width")
    nus_x, nus_y, _ = b.sepxyz(G["Normal UV Speed"])
    up = b.m("ABSOLUTE", nz, label="|normal up|")
    h = smooth01(b, b.m("DIVIDE", b.m("SUBTRACT", up, nus_x), b.m("MAXIMUM", nus_y, 1e-4)), "height mask")
    m = b.m("MULTIPLY", b.m("MULTIPLY", m, h), G["Property Alpha"], label="burn mask")
    g.links.new(m, go.inputs["Mask"])
    g.links.new(b.v("MULTIPLY", G["Property Color"], fire, label="property colour x fire"), go.inputs["Fire"])
    b.new_frame("Embers", rows=10, color=(0.25, 0.2, 0.15))
    est = st("Ember UV2", "Ember")
    ea = b.evaluate(G["Ember Map"], [("UV", "VECTOR", b.v("FRACTION", b.v("MULTIPLY_ADD", G["Ember Speed"], b.xyz(t, t, 0.0), est)))],
                    [("Color", "RGBA"), ("Alpha", "FLOAT")], "Ember A")
    ang = b.m("MULTIPLY", G["Fresnel Width"], t, label="spin angle")
    s, c = b.m("SINE", ang), b.m("COSINE", ang)
    eu, ev, _ = b.sepxyz(est)
    rot = b.xyz(b.m("SUBTRACT", b.m("MULTIPLY", eu, c), b.m("MULTIPLY", ev, s)), b.m("MULTIPLY_ADD", ev, c, b.m("MULTIPLY", eu, s)), 0.0, label="rotated UV")
    eb = b.evaluate(G["Ember Map"], [("UV", "VECTOR", rot)], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Ember B")
    ch = []
    for e in (ea, eb):
        r, gg, bl = b.sep(e["Color"])
        ch.append(b.index_switch("FLOAT", G["Ember Channel"], [r, gg, bl, e["Alpha"]], "ember channel"))
    pulse = b.m("MULTIPLY_ADD", b.m("MULTIPLY_ADD", b.m("SINE", b.m("MULTIPLY", t, 4.0)), 0.5, 0.5), 0.5, 0.3, label="pulse .3-.8")
    v = b.m("MULTIPLY", b.m("MULTIPLY", b.m("MULTIPLY", ch[0], ch[1]), pulse), b.m("MINIMUM", G["Detail Alpha"], 1000.0), label="ember")
    add = b.v("MULTIPLY", b.v("SCALE", fire, scale=v), b.v("MINIMUM", G["Detail Color"], (1000.0, 1000.0, 1000.0)), label="ember x fire x detail")
    g.links.new(add, go.inputs["Add"])
    value_barrier(g, b)
    finish(g, go, b)


def override_outline():
    g, gi, go, b = start("ZZZ Override Outline")
    sock(g, "Map", IN, CL)
    sock(g, "Color", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Alpha", IN, F, 1.0)
    sock(g, "UV2", IN, BO, False)
    sock(g, "Tiling", IN, V, (1.0, 1.0, 0.0))
    sock(g, "Offset", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Speed", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Color", OUT, C)
    sock(g, "Factor", OUT, F)
    G = gi.outputs
    b.new_frame("UV", rows=6, color=(0.15, 0.2, 0.25))
    t = fx_time(b)
    uv = b.switch("VECTOR", G["UV2"], b.new("ShaderNodeUVMap", uv_map="UV0").outputs["UV"],
                  b.new("ShaderNodeUVMap", uv_map="UV2").outputs["UV"], "UV0 or UV2")
    uv = b.v("MULTIPLY_ADD", G["Speed"], b.xyz(t, t, 0.0), b.v("MULTIPLY_ADD", uv, G["Tiling"], G["Offset"]), label="uv ST + t speed")
    b.new_frame("Colour", rows=6, color=(0.25, 0.15, 0.12))
    s = b.evaluate(G["Map"], [("UV", "VECTOR", uv)], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Outline tex")
    g.links.new(b.v("MULTIPLY", s["Color"], G["Color"], label="tex x colour"), go.inputs["Color"])
    g.links.new(b.m("MULTIPLY", s["Alpha"], G["Alpha"], label="colour a x tex a"), go.inputs["Factor"])
    value_barrier(g, b)
    finish(g, go, b)


def override_rim_glow():
    g, gi, go, b = start("ZZZ Override Rim Glow")
    sock(g, "Rim", IN, C, (0.0, 0.0, 0.0))
    sock(g, "Edge", IN, F, 0.0)
    sock(g, "Map", IN, CL)
    sock(g, "Color", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Alpha", IN, F, 1.0)
    sock(g, "Additive", IN, BO, False)
    sock(g, "UV2", IN, BO, False)
    sock(g, "Tiling", IN, V, (1.0, 1.0, 0.0))
    sock(g, "Offset", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Speed", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Rim", OUT, C)
    G = gi.outputs
    b.new_frame("Glow UV", rows=6, color=(0.15, 0.2, 0.25))
    uv = b.switch("VECTOR", G["UV2"], b.new("ShaderNodeUVMap", uv_map="UV0").outputs["UV"],
                  b.new("ShaderNodeUVMap", uv_map="UV2").outputs["UV"], "UV0 or UV2")
    t = fx_time(b)
    uv = b.v("MULTIPLY_ADD", G["Speed"], b.xyz(t, t, 0.0), b.v("MULTIPLY_ADD", uv, G["Tiling"], G["Offset"]), label="ST + t x speed")
    tex = b.evaluate(G["Map"], [("UV", "VECTOR", uv)], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Glow texture")
    b.new_frame("Glow", rows=8, color=(0.22, 0.15, 0.2))
    oc = b.v("SCALE", b.v("MULTIPLY", G["Color"], tex["Color"]), scale=G["Edge"], label="colour x tex x edge")
    rep = b.mixc(b.m("MULTIPLY", G["Alpha"], tex["Alpha"], clamp=True), G["Rim"], oc, "mode 0: replace")
    add = b.v("ADD", G["Rim"], b.v("SCALE", oc, scale=G["Alpha"]), label="mode 1: add")
    g.links.new(b.switch("RGBA", G["Additive"], rep, add, "_OverrideRimGlowMode"), go.inputs["Rim"])
    value_barrier(g, b)
    finish(g, go, b)


def combine():
    g, gi, go, b = start("ZZZ Combine")
    sock(g, "Surface", IN, BU)
    sock(g, "Light", IN, BU)
    sock(g, "ID Params", IN, BU)
    sock(g, "Albedo", IN, C)
    sock(g, "Light Result", IN, C)
    sock(g, "Specular", IN, C)
    sock(g, "Rim", IN, C)
    sock(g, "Emission", IN, BO, False)
    sock(g, "Diffuse Light", OUT, C)
    sock(g, "Glossy Light", OUT, C)
    sock(g, "Unlit", OUT, C)
    sock(g, "Ambient", OUT, C)
    b.new_frame("", rows=3)
    s = b.unbundle(gi.outputs["Surface"], SURF)
    l = b.unbundle(gi.outputs["Light"], LIGHT)
    p = b.unbundle(gi.outputs["ID Params"], IDP)
    b.new_frame("Graded", rows=6, color=(0.2, 0.2, 0.2))
    dalb = b.v("SCALE", gi.outputs["Albedo"], scale=b.m("MULTIPLY_ADD", s["Metal"], -0.96, 1.0), label="Diffuse albedo")
    specl = b.v("MULTIPLY", gi.outputs["Specular"], gi.outputs["Light Result"])
    dlight = b.v("MULTIPLY", gi.outputs["Light Result"], dalb, label="Diffuse light (per light, incl. shaded albedo)")
    dlight = b.v("ADD", dlight, specl, label="Diffuse + specular (graded)")
    b.new_frame("Ungraded", rows=4, color=(0.25, 0.25, 0.12))
    over = b.v("MAXIMUM", b.v("SUBTRACT", specl, (1.0, 1.0, 1.0)), (0.0, 0.0, 0.0), label="Spec overflow max(s-1, 0)")
    gloss = b.v("ADD", over, gi.outputs["Rim"], label="Glossy light (overflow + rim)")
    b.new_frame("Unlit", rows=5, color=(0.25, 0.15, 0.12))
    plain = b.v("SCALE", s["Albedo"], scale=b.m("MULTIPLY_ADD", s["Metal"], -0.96, 1.0))
    amb = b.v("MULTIPLY", plain, l["Ambient"], label="Ambient")
    em = b.v("SCALE", b.v("MULTIPLY", p["Emission Color"], s["Albedo"]), scale=s["Emission Mask"])
    em = b.switch("RGBA", gi.outputs["Emission"], (0.0, 0.0, 0.0, 1.0), em, "Emission On")
    unlit = b.v("ADD", amb, em)
    g.links.new(dlight, go.inputs["Diffuse Light"])
    g.links.new(gloss, go.inputs["Glossy Light"])
    g.links.new(unlit, go.inputs["Unlit"])
    g.links.new(amb, go.inputs["Ambient"])
    finish(g, go, b)


def fx_time(b):
    t = b.new("GeometryNodeInputSceneTime").outputs["Seconds"]
    speed = b.m("ADD", b.attr("zzz_fx_speed_delta", "OBJECT").outputs["Fac"], 1.0, label="effect speed (1 + object zzz_fx_speed_delta)")
    off = b.attr("zzz_fx_time_offset", "OBJECT").outputs["Fac"]
    return b.m("MULTIPLY_ADD", t, speed, off, label="effect time = t * speed + offset (keyed speed)")


def fx_dir(b, vec):
    rot = b.new("ShaderNodeVectorRotate", "live direction (object zzz_fx_angle_rad)", rotation_type="Z_AXIS")
    b.put(rot.inputs["Vector"], vec)
    b.put(rot.inputs["Angle"], b.attr("zzz_fx_angle_rad", "OBJECT").outputs["Fac"])
    return rot.outputs["Vector"]


def fx_size(b):
    return b.m("ADD", b.attr("zzz_fx_size_delta", "OBJECT").outputs["Fac"], 1.0, label="live pattern size")


def fx_bright(b):
    return b.m("ADD", b.attr("zzz_fx_bright_delta", "OBJECT").outputs["Fac"], 1.0, label="live brightness")


def fx_tint(b):
    return b.v("ADD", b.attr("zzz_fx_tint_delta", "OBJECT").outputs["Vector"], (1.0, 1.0, 1.0), label="live tint")


def secondary_emission():
    g, gi, go, b = start("ZZZ Secondary Emission")
    sock(g, "Albedo", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Maps", IN, CL)
    sock(g, "Color", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Color 2", IN, C, (0.0, 0.0, 0.0))
    sock(g, "Two Colors", IN, BO, True)
    sock(g, "Tex RGB", IN, BO, False)
    sock(g, "Mask Channel", IN, I, 0)
    sock(g, "UV2", IN, BO, False)
    sock(g, "Mask Follows Tex UV", IN, BO, True)
    sock(g, "Mask UV2", IN, BO, True)
    sock(g, "Tex Scale", IN, V, (1.0, 1.0, 0.0))
    sock(g, "Tex Offset", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Mask Scale", IN, V, (1.0, 1.0, 0.0))
    sock(g, "Mask Offset", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Tex Speed", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Mask Speed", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Multiply Albedo", IN, BO, False)
    sock(g, "Blend Mode", IN, I, 0)
    sock(g, "Emission", OUT, C)
    sock(g, "Factor", OUT, C)
    G = gi.outputs
    b.new_frame("UV", rows=10, color=(0.15, 0.2, 0.25))
    u0 = b.new("ShaderNodeUVMap", uv_map="UV0").outputs["UV"]
    u1 = b.new("ShaderNodeUVMap", uv_map="UV2").outputs["UV"]
    t = fx_time(b)
    tset = b.switch("VECTOR", G["UV2"], u0, u1, "_SecondaryEmissionUseUV2")
    tuv = b.v("ADD", b.v("MULTIPLY_ADD", tset, b.v("SCALE", G["Tex Scale"], scale=fx_size(b)), G["Tex Offset"]), b.v("SCALE", fx_dir(b, G["Tex Speed"]), scale=t), label="tex UV")
    mset = b.switch("VECTOR", G["Mask Follows Tex UV"], b.switch("VECTOR", G["Mask UV2"], u0, u1, "mask UV0 or UV2"), tset, "mask UV set")
    muv = b.v("ADD", b.v("MULTIPLY_ADD", mset, G["Mask Scale"], G["Mask Offset"]), b.v("SCALE", fx_dir(b, G["Mask Speed"]), scale=t), label="mask UV")
    b.new_frame("Sample", rows=4, color=(0.22, 0.15, 0.2))
    smp = b.evaluate(G["Maps"], [("Tex UV", "VECTOR", tuv), ("Mask UV", "VECTOR", muv)], [("Tex", "RGBA"), ("Mask", "RGBA")], "Glow maps")
    tr, tg, tb = b.sep(smp["Tex"])
    tex = b.switch("RGBA", G["Tex RGB"], b.xyz(tr, tr, tr), smp["Tex"], "tex R or RGB")
    mr, mg, mb = b.sep(smp["Mask"])
    mask = b.index_switch("FLOAT", G["Mask Channel"], [mr, mg, mb], "mask channel")
    b.new_frame("Glow Color", rows=8, color=(0.25, 0.2, 0.12))
    two = b.v("MULTIPLY_ADD", tex, b.v("SUBTRACT", G["Color"], G["Color 2"]), G["Color 2"], label="lerp(colour 2, colour, tex)")
    one = b.v("MULTIPLY", tex, G["Color"])
    col = b.v("SCALE", b.switch("VECTOR", G["Two Colors"], one, two, "two colours"), scale=mask)
    col = b.switch("VECTOR", G["Multiply Albedo"], col, b.v("MULTIPLY", col, G["Albedo"]), "* albedo")
    b.new_frame("Blend", rows=8, color=(0.2, 0.15, 0.25))
    tsum = b.switch("FLOAT", G["Tex RGB"], tr, b.m("ADD", b.m("ADD", tr, tg), tb), "tex R or R+G+B")
    a1 = b.m("MULTIPLY", mask, b.m("MINIMUM", tsum, 1.0), label="mode 1 amount")
    a2 = b.m("MULTIPLY", mask, b.m("MINIMUM", b.m("ADD", tsum, mask), 1.0), label="mode 2 amount")
    em1 = b.v("SUBTRACT", col, (1.0, 1.0, 1.0))
    f1 = b.v("ADD", b.v("SCALE", em1, scale=a1), (1.0, 1.0, 1.0), label="1 + a * (glow - 1)")
    f2 = b.v("ADD", b.v("SCALE", em1, scale=a2), (1.0, 1.0, 1.0), label="1 + a * (glow - 1), mask added")
    g.links.new(b.index_switch("RGBA", G["Blend Mode"], [col, (0.0, 0.0, 0.0, 1.0), (0.0, 0.0, 0.0, 1.0)], "mode 0 adds"),
                go.inputs["Emission"])
    g.links.new(b.index_switch("RGBA", G["Blend Mode"], [(1.0, 1.0, 1.0, 1.0), f1, f2], "modes 1-2 multiply the lit colour"),
                go.inputs["Factor"])
    finish(g, go, b)


def screen_image():
    g, gi, go, b = start("ZZZ Screen Image")
    sock(g, "Maps", IN, CL)
    sock(g, "Color", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Color Alpha", IN, F, 1.0)
    sock(g, "Multiply", IN, BO, False)
    sock(g, "Tex Scale", IN, V, (1.0, 1.0, 0.0))
    sock(g, "Tex Offset", IN, V, (0.0, 0.0, 0.0))
    sock(g, "UV Move", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Mask UV2", IN, BO, False)
    sock(g, "Mask Scale", IN, V, (1.0, 1.0, 0.0))
    sock(g, "Mask Offset", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Screen Scale", IN, BO, False)
    sock(g, "Blink", IN, BO, False)
    sock(g, "Blink Frequency", IN, F, 1.0)
    sock(g, "Blink Min", IN, F, 0.0)
    sock(g, "Blink Max", IN, F, 1.0)
    sock(g, "Emission", OUT, C)
    sock(g, "Factor", OUT, C)
    G = gi.outputs
    b.new_frame("Screen UV", rows=10, color=(0.15, 0.2, 0.25))
    win = b.new("ShaderNodeTexCoord").outputs["Window"]
    asp = b.attr("zzz_view_aspect").outputs["Fac"]
    asp = b.m("ADD", asp, b.m("LESS_THAN", asp, 0.001), label="aspect (1 if unknown)")
    wx, wy, _ = b.sepxyz(win)
    cx = b.m("MULTIPLY", b.m("MULTIPLY_ADD", wx, 2.0, -1.0), asp, label="centred x * aspect")
    cy = b.m("MULTIPLY_ADD", wy, 2.0, -1.0, label="centred y")
    t = fx_time(b)
    b.new_frame("Screen Scale", rows=8, color=(0.2, 0.2, 0.15))
    cpos = b.new("ShaderNodeVectorTransform", vector_type="POINT", convert_from="WORLD", convert_to="CAMERA")
    b.put(cpos.inputs["Vector"], b.new("ShaderNodeNewGeometry").outputs["Position"])
    _, _, cz = b.sepxyz(cpos.outputs[0])
    tanh = b.attr("zzz_outline_tan").outputs["Fac"]
    orth = b.attr("zzz_outline_ortho").outputs["Fac"]
    orth_h = b.attr("zzz_outline_ortho_h").outputs["Fac"]
    half = b.switch("FLOAT", b.m("GREATER_THAN", orth, 0.5), b.m("MULTIPLY", b.m("ABSOLUTE", cz), tanh), orth_h,
                    "half view height at this depth")
    sc = b.switch("FLOAT", G["Screen Scale"], 1.0, b.m("MULTIPLY", half, 0.5), "_ScreenScale: 0.5 * depth * tan(fov/2)")
    suv = b.v("MULTIPLY_ADD", b.v("SCALE", b.xyz(cx, cy, 0.0), scale=sc), b.v("SCALE", G["Tex Scale"], scale=fx_size(b)), G["Tex Offset"])
    suv = b.v("ADD", b.v("ADD", suv, (0.5, 0.5, 0.0)), b.v("SCALE", fx_dir(b, G["UV Move"]), scale=t), label="screen UV")
    u0 = b.new("ShaderNodeUVMap", uv_map="UV0").outputs["UV"]
    u1 = b.new("ShaderNodeUVMap", uv_map="UV2").outputs["UV"]
    muv = b.v("MULTIPLY_ADD", b.switch("VECTOR", G["Mask UV2"], u0, u1, "_ScreenMaskUV"), G["Mask Scale"], G["Mask Offset"], label="mask UV")
    b.new_frame("Sample", rows=4, color=(0.22, 0.15, 0.2))
    smp = b.evaluate(G["Maps"], [("Tex UV", "VECTOR", suv), ("Mask UV", "VECTOR", muv)],
                     [("Tex", "RGBA"), ("Tex Alpha", "FLOAT"), ("Mask", "RGBA")], "Screen maps")
    b.new_frame("Blend", rows=8, color=(0.2, 0.15, 0.25))
    s = b.v("MULTIPLY", smp["Tex"], G["Color"], label="screen colour")
    a = b.m("MULTIPLY", smp["Tex Alpha"], G["Color Alpha"], label="alpha")
    pulse = b.m("MULTIPLY_ADD", b.m("SINE", b.m("MULTIPLY", b.m("DIVIDE", t, b.m("MAXIMUM", G["Blink Frequency"], 0.01)), 6.2831853)),
                0.5, 0.5, label="sin(2 pi t / frequency) * 0.5 + 0.5")
    blink = b.m("MULTIPLY_ADD", pulse, b.m("SUBTRACT", G["Blink Max"], G["Blink Min"]), G["Blink Min"], label="blink opacity")
    a = b.m("MULTIPLY", a, b.switch("FLOAT", G["Blink"], 1.0, blink, "_Blink"))
    mr, _, _ = b.sep(smp["Mask"])
    k = b.m("MULTIPLY", mr, a, label="mask * alpha")
    rep_f = b.m("SUBTRACT", 1.0, k)
    rep_e = b.v("SCALE", s, scale=k, label="replace: screen * k")
    mul_f = b.v("ADD", b.v("SCALE", b.v("SUBTRACT", s, (1.0, 1.0, 1.0)), scale=k), (1.0, 1.0, 1.0), label="multiply: 1 + k * (screen - 1)")
    g.links.new(b.switch("RGBA", G["Multiply"], rep_e, (0.0, 0.0, 0.0, 1.0), "_MultiplySrcColor"), go.inputs["Emission"])
    g.links.new(b.switch("RGBA", G["Multiply"], b.xyz(rep_f, rep_f, rep_f), mul_f, "_MultiplySrcColor"), go.inputs["Factor"])
    finish(g, go, b)


def see_through():
    g, gi, go, b = start("ZZZ See Through")
    sock(g, "Surface", IN, BU)
    sock(g, "Front Min", IN, F, 0.4)
    sock(g, "Up Limit", IN, F, 0.45)
    sock(g, "Alpha", OUT, F)
    sock(g, "Front", OUT, F)
    b.new_frame("", rows=1)
    s = b.unbundle(gi.outputs["Surface"], [("View", "VECTOR"), ("OD2 R", "FLOAT")])
    V = s["View"]
    b.new_frame("View Angle", rows=6, color=(0.15, 0.2, 0.25))
    fwd = b.attr("zzz_head_fwd", "OBJECT").outputs["Vector"]
    up = b.attr("zzz_head_up", "OBJECT").outputs["Vector"]
    fm = gi.outputs["Front Min"]
    f = b.sat(b.m("DIVIDE", b.m("SUBTRACT", b.v("DOT_PRODUCT", V, fwd), fm), b.m("MAXIMUM", b.m("SUBTRACT", 1.0, fm), 0.001)))
    ul = gi.outputs["Up Limit"]
    u = b.sat(b.m("DIVIDE", b.m("SUBTRACT", ul, b.v("DOT_PRODUCT", up, V)), b.m("MAXIMUM", ul, 0.001)))
    b.new_frame("Game Alpha", rows=4, color=(0.25, 0.25, 0.12))
    ga = b.mixf(b.m("MINIMUM", f, u), 1.0, s["OD2 R"], label="hair alpha over eyes")
    st = b.attr("zzz_see_through_strength").outputs["Fac"]
    g.links.new(b.sat(b.m("SUBTRACT", 1.0, b.m("MULTIPLY", b.m("SUBTRACT", 1.0, ga), st))), go.inputs["Alpha"])
    b.new_frame("Eyes Behind This Hair", rows=8, color=(0.2, 0.22, 0.12))
    side = b.attr("zzz_head_side", "OBJECT").outputs["Vector"]
    rel = b.v("SUBTRACT", b.new("ShaderNodeNewGeometry").outputs["Position"], b.attr("zzz_head_pos", "OBJECT").outputs["Vector"])
    q = b.xyz(b.v("DOT_PRODUCT", rel, side), b.v("DOT_PRODUCT", rel, fwd), b.v("DOT_PRODUCT", rel, up), label="hair in head space")
    d = b.v("ADD", b.xyz(b.v("DOT_PRODUCT", V, side), b.v("DOT_PRODUCT", V, fwd), b.v("DOT_PRODUCT", V, up)), (0.00001, 0.00001, 0.00001), label="view in head space")
    t0 = b.v("DIVIDE", b.v("SUBTRACT", q, b.attr("zzz_st_lo", "OBJECT").outputs["Vector"]), d)
    t1 = b.v("DIVIDE", b.v("SUBTRACT", q, b.attr("zzz_st_hi", "OBJECT").outputs["Vector"]), d)
    ax, ay, az = b.sepxyz(b.v("MINIMUM", t0, t1))
    bx, by, bz = b.sepxyz(b.v("MAXIMUM", t0, t1))
    enter = b.m("MAXIMUM", b.m("MAXIMUM", ax, ay), b.m("MAXIMUM", az, -0.05))
    leave = b.m("MINIMUM", b.m("MINIMUM", bx, by), bz)
    g.links.new(b.m("MULTIPLY", b.m("GREATER_THAN", leave, enter), b.attr("zzz_st_front", "OBJECT").outputs["Fac"], label="eye area"), go.inputs["Front"])
    finish(g, go, b)


THROUGH = 0.9
THROUGH_EYE = 0.993
THROUGH_MOVE = 0.12


def through_ray():
    g, gi, go, b = start("ZZZ Through Ray")
    sock(g, "Ray", OUT, V)
    sock(g, "Move", OUT, F)
    sock(g, "Way Back", OUT, F)
    b.new_frame("View Ray", rows=6, color=(0.15, 0.2, 0.25))
    cp = b.new("ShaderNodeVectorTransform", "Camera position", vector_type="POINT", convert_from="CAMERA", convert_to="WORLD")
    b.put(cp.inputs["Vector"], (0.0, 0.0, 0.0))
    fw = b.new("ShaderNodeVectorTransform", "Camera forward", vector_type="VECTOR", convert_from="CAMERA", convert_to="WORLD")
    b.put(fw.inputs["Vector"], (0.0, 0.0, 1.0))
    orth = b.attr("zzz_outline_ortho", label="ortho view").outputs["Fac"]
    rel = b.v("SUBTRACT", b.new("ShaderNodeNewGeometry").outputs["Position"], cp.outputs[0], label="from the viewer")
    g.links.new(b.mixv(orth, b.v("NORMALIZE", rel), b.v("NORMALIZE", fw.outputs[0]), label="view ray"), go.inputs["Ray"])
    b.new_frame("Distance", rows=4, color=(0.2, 0.22, 0.12))
    dist = b.mixf(orth, b.v("LENGTH", rel), 10.0, label="distance")
    g.links.new(b.m("MINIMUM", THROUGH_MOVE, b.m("MULTIPLY", dist, 0.9), label="towards the viewer"), go.inputs["Move"])
    g.links.new(b.m("MINIMUM", THROUGH_MOVE, b.m("MULTIPLY", dist, 9.0), label="back to the eye"), go.inputs["Way Back"])
    finish(g, go, b)


def real_position():
    g, gi, go, b = start("ZZZ Position")
    sock(g, "Position", OUT, V)
    b.new_frame("Place On The Model", rows=5, color=(0.2, 0.22, 0.12))
    tr = b.group("ZZZ Through Ray")
    back = b.m("MULTIPLY", tr.outputs["Way Back"], b.attr("zzz_through", "OBJECT", label="moved copy").outputs["Fac"])
    g.links.new(b.v("ADD", b.new("ShaderNodeNewGeometry").outputs["Position"], b.v("SCALE", tr.outputs["Ray"], scale=back)), go.inputs["Position"])
    finish(g, go, b)


def through_hair():
    g, gi, go, b = start("ZZZ Through Hair")
    sock(g, "Shader", IN, S)
    sock(g, "Strength", IN, F, THROUGH)
    sock(g, "Shader", OUT, S)
    sock(g, "Displacement", OUT, V)
    b.new_frame("In Front Of The Hair", rows=4, color=(0.25, 0.15, 0.12))
    tr = b.group("ZZZ Through Ray")
    vd = b.new("ShaderNodeVectorDisplacement", space="WORLD")
    b.put(vd.inputs["Vector"], b.v("SCALE", tr.outputs["Ray"], scale=b.m("MULTIPLY", tr.outputs["Move"], -1.0)))
    b.put(vd.inputs["Midlevel"], 0.0)
    b.put(vd.inputs["Scale"], 1.0)
    g.links.new(vd.outputs[0], go.inputs["Displacement"])
    b.new_frame("Only The Front Eye", rows=6, color=(0.2, 0.22, 0.12))
    back = tr.outputs["Way Back"]
    rc = b.new("ShaderNodeRaycast", "what is there")
    b.put(rc.inputs["Position"], b.new("ShaderNodeNewGeometry").outputs["Position"])
    b.put(rc.inputs["Direction"], tr.outputs["Ray"])
    b.put(rc.inputs["Length"], b.m("ADD", back, 0.01))
    near = b.m("MULTIPLY", rc.outputs["Is Hit"], b.m("LESS_THAN", rc.outputs["Hit Distance"], b.m("SUBTRACT", back, 0.00005)), label="something covers it")
    b.new_frame("Copy For The Compositor", rows=4, color=(0.12, 0.2, 0.25))
    live = b.attr("zzz_st_live", label="compositor is on").outputs["Fac"]
    mx = b.new("ShaderNodeMixShader", "read by the compositor")
    b.put(mx.inputs[0], b.m("MULTIPLY", b.m("MULTIPLY", b.m("SUBTRACT", 1.0, near), live), gi.outputs["Strength"]))
    g.links.new(b.new("ShaderNodeBsdfTransparent").outputs[0], mx.inputs[1])
    g.links.new(gi.outputs["Shader"], mx.inputs[2])
    g.links.new(mx.outputs[0], go.inputs["Shader"])
    finish(g, go, b)


def srgb_byte(b, lin, label=None):
    lo = b.m("MULTIPLY", lin, 12.92)
    hi = b.m("SUBTRACT", b.m("MULTIPLY", b.m("POWER", b.m("MAXIMUM", lin, 0.0), 0.41666667), 1.055), 0.055)
    return b.mixf(b.m("GREATER_THAN", lin, 0.0031308), lo, hi, label=label)


def outline_hull():
    g, gi, go, b = start("ZZZ Outline Hull")
    sock(g, "Width", IN, F, 1.0)
    sock(g, "Z Offset", IN, F, 0.001)
    sock(g, "Weapon", IN, BO, False)
    sock(g, "Displacement", OUT, V)
    b.new_frame("Outline Normal", rows=7, color=(0.15, 0.2, 0.25))
    uv1 = b.new("ShaderNodeUVMap", "UV1 (smoothed outline normal)", uv_map="UV1")
    u, v, _ = b.sepxyz(uv1.outputs["UV"])
    z = b.m("SQRT", b.m("SUBTRACT", 1.0, b.m("MINIMUM", b.m("ADD", b.m("MULTIPLY", u, u), b.m("MULTIPLY", v, v)), 1.0)))
    nm = b.new("ShaderNodeNormalMap", "Tangent space (UV0) -> world; hull faces are flipped, so z = -z", space="TANGENT", uv_map="UV0")
    b.put(nm.inputs["Color"], b.v("MULTIPLY_ADD", b.xyz(u, v, b.m("MULTIPLY", z, -1.0)), (0.5, 0.5, 0.5), (0.5, 0.5, 0.5)))
    n = nm.outputs[0]
    b.new_frame("Screen Direction", rows=6, color=(0.15, 0.2, 0.25))
    fw = b.new("ShaderNodeVectorTransform", "Camera forward (world)", vector_type="VECTOR", convert_from="CAMERA", convert_to="WORLD")
    b.put(fw.inputs["Vector"], (0.0, 0.0, 1.0))
    f = b.v("NORMALIZE", fw.outputs[0])
    d2 = b.v("NORMALIZE", b.v("SUBTRACT", n, b.v("SCALE", f, scale=b.v("DOT_PRODUCT", n, f))))
    b.new_frame("Model Size", rows=5, color=(0.2, 0.22, 0.12))
    own = b.new("ShaderNodeVectorTransform", "own scale", vector_type="VECTOR", convert_from="OBJECT", convert_to="WORLD")
    b.put(own.inputs["Vector"], (0.57735, 0.57735, 0.57735))
    src = b.attr("zzz_outline_size", "GEOMETRY", "source mesh scale").outputs["Fac"]
    src = b.mixf(b.m("GREATER_THAN", src, 0.0), 1.0, src, "1 when not stored")
    size = b.m("MAXIMUM", b.m("MULTIPLY", b.v("LENGTH", own.outputs[0]), src), 1e-5, label="model size")
    b.new_frame("Width", rows=9, color=(0.25, 0.2, 0.12))
    cam = b.new("ShaderNodeCameraData")
    d = b.m("MULTIPLY", cam.outputs["View Z Depth"], b.attr("zzz_outline_tan").outputs["Fac"], label="d")
    d = b.m("DIVIDE", d, size, label="d for its size")
    s = b.m("MULTIPLY", d, 10.0, clamp=True)
    wf = b.m("MULTIPLY", gi.outputs["Weapon"], 1.0, label="Weapon")
    base = b.mixf(wf, 0.005, 0.007, label="Base Width")
    w0 = b.m("MULTIPLY_ADD", b.m("SUBTRACT", d, 0.1, clamp=True), b.m("MULTIPLY_ADD", s, -0.00105, base), b.m("MULTIPLY", s, 0.00105))
    wp = b.mixf(b.m("MULTIPLY_ADD", d, 0.5, -1.05, clamp=True), w0, 0.0035, label="perspective width (m)")
    wp = b.m("MULTIPLY", wp, size, label="width for its size")
    orth = b.attr("zzz_outline_ortho", label="ortho view (set by the addon from the viewport)").outputs["Fac"]
    wo = b.m("MULTIPLY", b.attr("zzz_outline_ortho_h", label="ortho half height (m)").outputs["Fac"], 0.005, label="game ortho: OrthoParams.y * 0.005")
    w = b.mixf(orth, wp, wo, label="view-space width (m)")
    b.new_frame("Vertex Color", rows=6, color=(0.22, 0.15, 0.2))
    vc = b.new("ShaderNodeVertexColor", "Vertex colour Col", layer_name="Col")
    cr, cg, _ = b.sep(vc.outputs["Color"])
    r = b.mixf(wf, srgb_byte(b, cr, "R byte"), 1.0, label="Width Scale")
    gb = b.mixf(wf, srgb_byte(b, cg, "G byte"), 0.502, label="Push")
    b.new_frame("Offset", rows=8, color=(0.25, 0.15, 0.12))
    cp = b.new("ShaderNodeVectorTransform", "Camera position (world)", vector_type="POINT", convert_from="CAMERA", convert_to="WORLD")
    b.put(cp.inputs["Vector"], (0.0, 0.0, 0.0))
    geo = b.new("ShaderNodeNewGeometry")
    ray = b.mixv(orth, b.v("NORMALIZE", b.v("SUBTRACT", geo.outputs["Position"], cp.outputs[0])), f, label="ray (ortho: camera forward)")
    wid = b.m("MULTIPLY", b.m("MULTIPLY", w, r), b.m("MULTIPLY", gi.outputs["Width"], b.attr("zzz_outline_scale").outputs["Fac"]))
    push = b.m("MULTIPLY", b.m("SUBTRACT", gb, 0.502), b.m("MULTIPLY", gi.outputs["Z Offset"], size))
    off = b.v("ADD", b.v("SCALE", d2, scale=wid), b.v("SCALE", ray, scale=push))
    vd = b.new("ShaderNodeVectorDisplacement", space="WORLD")
    b.put(vd.inputs["Vector"], off)
    b.put(vd.inputs["Midlevel"], 0.0)
    b.put(vd.inputs["Scale"], 1.0)
    g.links.new(vd.outputs[0], go.inputs["Displacement"])
    finish(g, go, b)


def outline_color():
    g, gi, go, b = start("ZZZ Outline Color")
    sock(g, "Surface", IN, BU)
    sock(g, "Light", IN, BU)
    sock(g, "Color", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Outline Color", IN, C, (0.0, 0.0, 0.0))
    sock(g, "Outline Albedo", IN, F, 1.0)
    sock(g, "Diffuse Light", OUT, C)
    sock(g, "Unlit", OUT, C)
    b.new_frame("", rows=2)
    s = b.unbundle(gi.outputs["Surface"], [("Albedo", "RGBA"), ("Metal", "FLOAT"), ("Geo Normal", "VECTOR")])
    li = b.unbundle(gi.outputs["Light"], [("Dir", "VECTOR"), ("Color", "RGBA"), ("Post Outline Tint", "RGBA"), ("Ambient", "RGBA")])
    b.new_frame("Your Color", rows=2, color=(0.25, 0.15, 0.12))
    uc = b.attr("zzz_fx_outline_color", "OBJECT", "your outline color").outputs["Color"]
    um = b.attr("zzz_fx_outline_mix", "OBJECT", "your color mix").outputs["Fac"]
    b.new_frame("Base", rows=3, color=(0.25, 0.2, 0.15))
    base = b.mixc(gi.outputs["Outline Albedo"], (1.0, 1.0, 1.0), b.v("SCALE", s["Albedo"], scale=b.m("SUBTRACT", 1.0, s["Metal"])))
    b.new_frame("HSV", rows=8, color=(0.12, 0.2, 0.2))
    hsv = b.new("ShaderNodeSeparateColor", mode="HSV")
    b.put(hsv.inputs[0], base)
    h, sa, va = hsv.outputs[0], hsv.outputs[1], hsv.outputs[2]
    vk = b.m("MULTIPLY", va, b.m("MULTIPLY_ADD", b.m("SUBTRACT", b.m("ADD", va, 1.0), sa), -0.2, 0.8))
    nrm = b.v("SCALE", s["Geo Normal"], scale=-1.0, label="flipped hull: outward = -N")
    lit = b.m("MULTIPLY", b.m("SUBTRACT", b.v("DOT_PRODUCT", nrm, li["Dir"]), 0.28), 10.0, clamp=True)
    v2 = b.m("MULTIPLY", vk, b.m("MULTIPLY_ADD", lit, 0.3, 0.7))
    rgb = b.new("ShaderNodeCombineColor", mode="HSV")
    b.put(rgb.inputs[0], h)
    b.put(rgb.inputs[1], sa)
    b.put(rgb.inputs[2], v2)
    b.new_frame("Lit Color", rows=6, color=(0.25, 0.25, 0.12))
    lc = li["Color"]
    lr, lg, lb = b.sep(lc)
    lm = b.m("MAXIMUM", b.m("MAXIMUM", b.m("MAXIMUM", lr, lg), lb), 1.0)
    lcn = b.v("SCALE", lc, scale=b.m("DIVIDE", 1.0, lm))
    c = b.v("MULTIPLY", b.v("MULTIPLY", rgb.outputs[0], gi.outputs["Outline Color"]), gi.outputs["Color"])
    c = b.v("MULTIPLY", b.v("MULTIPLY", c, lcn), li["Post Outline Tint"])
    c = b.mixc(um, c, b.v("MULTIPLY", b.v("MULTIPLY", uc, lcn), li["Post Outline Tint"]), "your color lit")
    g.links.new(c, go.inputs["Diffuse Light"])
    b.new_frame("Ambient", rows=4, color=(0.2, 0.2, 0.2))
    rgb0 = b.new("ShaderNodeCombineColor", mode="HSV")
    b.put(rgb0.inputs[0], h)
    b.put(rgb0.inputs[1], sa)
    b.put(rgb0.inputs[2], vk)
    u = b.v("MULTIPLY", b.v("MULTIPLY", b.v("MULTIPLY", rgb0.outputs[0], gi.outputs["Outline Color"]), gi.outputs["Color"]), li["Ambient"])
    u = b.mixc(um, u, b.v("MULTIPLY", uc, li["Ambient"]), "your color ambient")
    g.links.new(u, go.inputs["Unlit"])
    finish(g, go, b)


def glow_layer():
    g, gi, go, b = start("ZZZ Glow Layer")
    sock(g, "Emission", IN, C, (0.0, 0.0, 0.0))
    sock(g, "Factor", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Strength", IN, F, 1.0)
    sock(g, "Layer On", IN, BO, True)
    sock(g, "Always", IN, BO, False)
    sock(g, "Engine Glow", IN, BO, False)
    sock(g, "Emission", OUT, C)
    sock(g, "Factor", OUT, C)
    G = gi.outputs
    one, zero = (1.0, 1.0, 1.0, 1.0), (0.0, 0.0, 0.0, 1.0)
    b.new_frame("Strength", rows=4, color=(0.25, 0.2, 0.12))
    s = b.m("MULTIPLY", G["Strength"], fx_bright(b), label="strength * brightness")
    tint = fx_tint(b)
    b.new_frame("Emission", rows=4, color=(0.25, 0.2, 0.12))
    e = b.v("MULTIPLY", b.v("SCALE", G["Emission"], scale=s), tint, label="emission * s * tint")
    b.new_frame("Factor", rows=6, color=(0.2, 0.22, 0.12))
    d = b.v("SCALE", b.v("SUBTRACT", G["Factor"], (1.0, 1.0, 1.0)), scale=s, label="(factor - 1) * s")
    up = b.v("MULTIPLY", b.v("MAXIMUM", d, (0.0, 0.0, 0.0)), tint, label="brightening * tint")
    f = b.v("ADD", b.v("ADD", up, b.v("MINIMUM", d, (0.0, 0.0, 0.0))), (1.0, 1.0, 1.0), label="1 + gain + darkening")
    b.new_frame("Switches", rows=4, color=(0.15, 0.2, 0.25))
    e = b.switch("RGBA", G["Layer On"], zero, e, "Layer On")
    f = b.switch("RGBA", G["Layer On"], one, f, "Layer On")
    e = b.switch("RGBA", G["Always"], b.switch("RGBA", G["Engine Glow"], zero, e, "W-Engine Glow"), e, "Always on")
    f = b.switch("RGBA", G["Always"], b.switch("RGBA", G["Engine Glow"], one, f, "W-Engine Glow"), f, "Always on")
    g.links.new(e, go.inputs["Emission"])
    g.links.new(f, go.inputs["Factor"])
    finish(g, go, b)


def custom_emission():
    g, gi, go, b = start("ZZZ Custom Emission")
    sock(g, "On", IN, BO, False)
    sock(g, "Map", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Mask", IN, F, 1.0)
    sock(g, "Color", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Strength", IN, F, 1.0)
    sock(g, "Emission", OUT, C)
    G = gi.outputs
    b.new_frame("Custom Emission", rows=4, color=(0.25, 0.15, 0.2))
    cem = b.v("SCALE", b.v("MULTIPLY", G["Map"], G["Color"]), scale=b.m("MULTIPLY", G["Strength"], G["Mask"]),
              label="map * colour * s * mask")
    g.links.new(b.switch("RGBA", G["On"], (0.0, 0.0, 0.0, 1.0), cem, "Custom Emission"), go.inputs["Emission"])
    finish(g, go, b)


def face_albedo():
    g, gi, go, b = start("ZZZ Face Albedo")
    sock(g, "Albedo", IN, C, (0.8, 0.8, 0.8))
    sock(g, "Plain", IN, C, (0.8, 0.8, 0.8))
    sock(g, "VC A", IN, F, 1.0)
    sock(g, "ID", IN, F, 0.0)
    sock(g, "Face", IN, BO, False)
    sock(g, "Albedo", OUT, C)
    G = gi.outputs
    b.new_frame("Face plain albedo", rows=5, color=(0.22, 0.15, 0.2))
    keep = b.m("MULTIPLY", b.switch("FLOAT", G["Face"], 0.0, 1.0, "is face"),
               b.m("MULTIPLY", b.m("LESS_THAN", G["VC A"], 0.5), b.m("LESS_THAN", G["ID"], 0.5)),
               label="ID1, VC A < .5")
    g.links.new(b.mixc(keep, G["Albedo"], G["Plain"]), go.inputs["Albedo"])
    finish(g, go, b)


def outline_pick():
    g, gi, go, b = start("ZZZ Outline Pick")
    sock(g, "ID", IN, F, 0.0)
    sock(g, "Face", IN, BO, False)
    pc = g.interface.new_panel("Colours (ID 1-5)", default_closed=True)
    for i in range(1, 6):
        sock(g, "Color %d" % i, IN, C, (0.0, 0.0, 0.0), parent=pc)
    for i in range(1, 6):
        sock(g, "Albedo %d" % i, IN, F, 1.0, parent=pc, lo=0.0, hi=1.0)
    sock(g, "Color", OUT, C)
    sock(g, "Albedo", OUT, F)
    G = gi.outputs
    b.new_frame("Face index", rows=6, color=(0.25, 0.15, 0.12))
    ovc = b.new("ShaderNodeVertexColor", "Vertex colour Col", layer_name="Col")
    _, _, ovb = b.sep(ovc.outputs["Color"])
    fidx = b.m("MINIMUM", b.m("FLOORED_MODULO", b.m("FLOOR", b.m("MULTIPLY_ADD", srgb_byte(b, ovb), 255.0, 0.5)), 4.0), 2.0,
               label="face: B & 3")
    idx = b.switch("FLOAT", G["Face"], G["ID"], fidx, "Outline index")
    b.new_frame("Pick", rows=3, color=(0.25, 0.15, 0.12))
    g.links.new(b.index_switch("RGBA", idx, [G["Color %d" % i] for i in range(1, 6)], "Outline colour"), go.inputs["Color"])
    g.links.new(b.index_switch("FLOAT", idx, [G["Albedo %d" % i] for i in range(1, 6)], "Outline albedo"), go.inputs["Albedo"])
    finish(g, go, b)


def hair_shadow_face():
    g, gi, go, b = start("ZZZ Hair Shadow Face")
    sock(g, "Surface", IN, BU)
    sock(g, "ID Params", IN, BU)
    sock(g, "SDF Map", IN, CL)
    sock(g, "Face", IN, BO, False)
    sock(g, "Hair Shadow", IN, BO, True)
    sock(g, "Screen Space", IN, BO, True)
    sock(g, "Outline", IN, F, 0.0)
    sock(g, "Value", OUT, F)
    G = gi.outputs
    b.new_frame("On", rows=4, color=(0.25, 0.2, 0.12))
    on = b.m("MULTIPLY", b.switch("FLOAT", G["Face"], 0.0, 1.0, "is face"),
             b.m("MULTIPLY", b.switch("FLOAT", G["Hair Shadow"], 0.0, 1.0, "hair shadow on"),
                 b.switch("FLOAT", G["Screen Space"], 0.0, 1.0, "screen space")))
    b.new_frame("Face bands (AOV)", rows=6, color=(0.25, 0.2, 0.12))
    sund = b.group("ZZZ Sun Dir").outputs["Dir"]
    ab = b.group("ZZZ Face SDF Bands", "Face bands (AOV)", Dir=sund, Surface=G["Surface"], ID__Params=G["ID Params"],
                 SDF__Map=G["SDF Map"])
    flit = b.m("ADD", b.m("ADD", ab.outputs["Lit"], ab.outputs["Front"]), ab.outputs["SSS"], clamp=True)
    flit = b.mixf(ab.outputs["Mask"], 1.0, flit, label="only lit skin darker")
    flit = b.switch("FLOAT", G["Face"], 1.0, flit, "face only")
    b.new_frame("Value", rows=3, color=(0.25, 0.2, 0.12))
    v = b.m("MULTIPLY", b.m("MULTIPLY", on, b.m("SUBTRACT", 1.0, G["Outline"])), flit, label="surface only")
    g.links.new(v, go.inputs["Value"])
    finish(g, go, b)


def transparency():
    g, gi, go, b = start("ZZZ Transparency")
    sock(g, "Shader", IN, S)
    sock(g, "Alpha", IN, F, 1.0)
    sock(g, "Transparent", IN, BO, False)
    sock(g, "Additive", IN, BO, False)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("Blend", rows=4, color=(0.12, 0.2, 0.25))
    tr = b.new("ShaderNodeBsdfTransparent")
    blend = b.new("ShaderNodeMixShader", "dst*(1-a) + col*a")
    b.put(blend.inputs[0], G["Alpha"])
    g.links.new(tr.outputs[0], blend.inputs[1])
    g.links.new(G["Shader"], blend.inputs[2])
    b.new_frame("Additive", rows=4, color=(0.12, 0.2, 0.25))
    black = b.new("ShaderNodeEmission")
    b.put(black.inputs["Strength"], 0.0)
    scaled = b.new("ShaderNodeMixShader", "col * a")
    b.put(scaled.inputs[0], G["Alpha"])
    g.links.new(black.outputs[0], scaled.inputs[1])
    g.links.new(G["Shader"], scaled.inputs[2])
    addv = b.new("ShaderNodeAddShader", "dst + col*a")
    g.links.new(tr.outputs[0], addv.inputs[0])
    g.links.new(scaled.outputs[0], addv.inputs[1])
    b.new_frame("Mode", rows=2, color=(0.15, 0.2, 0.25))
    mode = b.switch("SHADER", G["Additive"], blend.outputs[0], addv.outputs[0], "Additive")
    g.links.new(b.switch("SHADER", G["Transparent"], G["Shader"], mode, "Transparent"), go.inputs["Shader"])
    finish(g, go, b)


def dither_fade():
    g, gi, go, b = start("ZZZ Dither Fade")
    sock(g, "Shader", IN, S)
    sock(g, "Fade", IN, F, 0.0)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("Dither cut", rows=4, color=(0.12, 0.2, 0.25))
    da = b.m("SUBTRACT", 1.0, G["Fade"], clamp=True, label="dither alpha")
    dcut = b.new("ShaderNodeMixShader", "dither cut")
    b.put(dcut.inputs[0], b.mixf(b.m("LESS_THAN", da, 0.941176), 1.0, da, "below .94 only"))
    g.links.new(b.new("ShaderNodeBsdfTransparent").outputs[0], dcut.inputs[1])
    g.links.new(G["Shader"], dcut.inputs[2])
    g.links.new(dcut.outputs[0], go.inputs["Shader"])
    finish(g, go, b)


def material_pack():
    g, gi, go, b = start("ZZZ Material Pack")
    for n, t in MAT:
        sock(g, n, IN, SOCK[t])
    sock(g, "Material", OUT, BU)
    G = gi.outputs
    b.new_frame("Material bundle", rows=4, color=(0.2, 0.2, 0.2))
    g.links.new(b.bundle([(n, t, G[n]) for n, t in MAT], "Material bundle"), go.inputs["Material"])
    finish(g, go, b)


def specular_mix():
    g, gi, go, b = start("ZZZ Specular Mix")
    sock(g, "Specular", IN, C, (0.0, 0.0, 0.0))
    sock(g, "Lit", IN, F, 1.0)
    sock(g, "On", IN, BO, True)
    sock(g, "Specular", OUT, C)
    G = gi.outputs
    b.new_frame("Specular in cast shadow", rows=3, color=(0.25, 0.25, 0.12))
    sp = b.v("SCALE", G["Specular"], scale=G["Lit"], label="specular in cast shadow")
    g.links.new(b.switch("RGBA", G["On"], (0.0, 0.0, 0.0, 1.0), sp, "Specular"), go.inputs["Specular"])
    finish(g, go, b)


def rim_mix():
    g, gi, go, b = start("ZZZ Rim Mix")
    sock(g, "Rim", IN, C, (0.0, 0.0, 0.0))
    sock(g, "On", IN, BO, True)
    sock(g, "Rim", OUT, C)
    G = gi.outputs
    b.new_frame("Soft rim", rows=4, color=(0.12, 0.15, 0.25))
    rtype = b.attr("zzz_rim_type", label="Rim type (scene: 0 soft, 1 hard)").outputs["Fac"]
    rs = b.v("SCALE", G["Rim"], scale=b.m("SUBTRACT", 1.0, rtype, clamp=True), label="soft rim (off when hard)")
    g.links.new(b.switch("RGBA", G["On"], (0.0, 0.0, 0.0, 1.0), rs, "Rim"), go.inputs["Rim"])
    finish(g, go, b)


def glow_mix():
    g, gi, go, b = start("ZZZ Glow Mix")
    for n in ("Diffuse Light", "Glossy Light", "Unlit", "Custom Emission", "Glow A", "Glow B", "Screen"):
        sock(g, n, IN, C, (0.0, 0.0, 0.0))
    for n in ("Factor A", "Factor B", "Factor Screen"):
        sock(g, n, IN, C, (1.0, 1.0, 1.0))
    for n in ("Diffuse Light", "Glossy Light", "Unlit"):
        sock(g, n, OUT, C)
    G = gi.outputs
    b.new_frame("Glow factor", rows=4, color=(0.25, 0.2, 0.12))
    wgf = b.v("MULTIPLY", b.v("MULTIPLY", G["Factor A"], G["Factor B"]), G["Factor Screen"], label="all glow factors")
    wgc = b.v("ADD", b.v("MULTIPLY", b.v("ADD", b.v("MULTIPLY", G["Glow A"], G["Factor B"]), G["Glow B"]), G["Factor Screen"]),
              G["Screen"], label="((A * fB) + B) * fScreen + screen")
    b.new_frame("Lights", rows=5, color=(0.2, 0.22, 0.12))
    g.links.new(b.v("MULTIPLY", G["Diffuse Light"], wgf), go.inputs["Diffuse Light"])
    g.links.new(b.v("MULTIPLY", G["Glossy Light"], wgf), go.inputs["Glossy Light"])
    g.links.new(b.v("ADD", b.v("MULTIPLY", G["Unlit"], wgf), b.v("ADD", G["Custom Emission"], wgc),
                    label="game unlit * glow factor + custom emission"), go.inputs["Unlit"])
    finish(g, go, b)


def lighting():
    g, gi, go, b = start("ZZZ Lighting")
    for n in ("Diffuse Light", "Glossy Light", "Unlit"):
        sock(g, n, IN, C, (0.0, 0.0, 0.0))
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("Light Accumulation", rows=6, color=(0.2, 0.22, 0.12))
    acc = b.new("ShaderNodeLightAccumulation")
    g.links.new(G["Diffuse Light"], acc.inputs["Diffuse Light"])
    b.put(acc.inputs["Diffuse Color"], (1.0, 1.0, 1.0, 1.0))
    g.links.new(G["Glossy Light"], acc.inputs["Glossy Light"])
    b.put(acc.inputs["Glossy Color"], (1.0, 1.0, 1.0, 1.0))
    em = b.new("ShaderNodeEmission")
    g.links.new(G["Unlit"], em.inputs["Color"])
    add = b.new("ShaderNodeAddShader")
    g.links.new(acc.outputs[0], add.inputs[0])
    g.links.new(em.outputs[0], add.inputs[1])
    g.links.new(add.outputs[0], go.inputs["Shader"])
    finish(g, go, b)


def alpha_mix():
    g, gi, go, b = start("ZZZ Alpha")
    sock(g, "Surface", IN, BU)
    sock(g, "Eye", IN, BO, False)
    sock(g, "Eye Alpha", IN, F, 1.0)
    sock(g, "Solid", IN, BO, False)
    sock(g, "See Through", IN, BO, False)
    sock(g, "See Through Alpha", IN, F, 1.0)
    sock(g, "Transparent", IN, BO, False)
    sock(g, "Alpha", OUT, F)
    sock(g, "See Through Hair", OUT, F)
    sock(g, "Occluder", OUT, F)
    G = gi.outputs
    b.new_frame("Alpha", rows=6, color=(0.12, 0.2, 0.25))
    od2a = b.unbundle(G["Surface"], [("OD2 R", "FLOAT")], "Alpha = OtherData2.R")["OD2 R"]
    alpha = b.switch("FLOAT", G["Eye"], od2a, G["Eye Alpha"], "Eye alpha")
    alpha = b.switch("FLOAT", G["Solid"], alpha, 1.0, "fringe is solid")
    b.new_frame("See-through fringe", rows=3, color=(0.12, 0.2, 0.25))
    sth = b.switch("FLOAT", G["See Through"], 0.0, b.m("SUBTRACT", 1.0, G["See Through Alpha"]), "fringe see-through")
    b.new_frame("Hair shadow occluder", rows=4, color=(0.25, 0.2, 0.12))
    tocc = b.switch("FLOAT", G["See Through"], b.m("GREATER_THAN", alpha, 0.9), 1.0, "see-through fringe always casts (game: proxy)")
    occ = b.switch("FLOAT", G["Transparent"], 1.0, tocc, "opaque occluder")
    g.links.new(alpha, go.inputs["Alpha"])
    g.links.new(sth, go.inputs["See Through Hair"])
    g.links.new(occ, go.inputs["Occluder"])
    finish(g, go, b)


def aovs():
    g, gi, go, b = start("ZZZ AOVs")
    sock(g, "LUT Grade", IN, BO, True)
    sock(g, "Outline", IN, F, 0.0)
    sock(g, "Face", IN, BO, False)
    sock(g, "Ambient", IN, C, (0.0, 0.0, 0.0))
    sock(g, "Hair Shadow Width", IN, F, 0.6)
    sock(g, "Hair Shadow Face", IN, F, 0.0)
    sock(g, "Rim", IN, BO, False)
    sock(g, "See Through Hair", IN, F, 0.0)
    sock(g, "See Through Front", IN, F, 0.0)
    sock(g, "Occluder", IN, F, 1.0)
    G = gi.outputs
    b.new_frame("Grade", rows=5, color=(0.15, 0.2, 0.25))
    face = b.switch("FLOAT", G["Face"], 0.0, 1.0, "is face")
    hgrade = b.m("SUBTRACT", 1.0, b.m("MULTIPLY", G["Outline"], b.m("SUBTRACT", 1.0, face)), label="body outline is not graded")
    aov = b.new("ShaderNodeOutputAOV", "AOV zzz_character", aov_name="zzz_character")
    b.put(aov.inputs["Value"], b.m("MULTIPLY", b.switch("FLOAT", G["LUT Grade"], 0.0, 1.0, "LUT Grade"), hgrade))
    aova = b.new("ShaderNodeOutputAOV", "AOV zzz_ambient", aov_name="zzz_ambient")
    g.links.new(G["Ambient"], aova.inputs["Color"])
    b.new_frame("Hair Shadow", rows=6, color=(0.25, 0.2, 0.12))
    hv = b.group("ZZZ Hair Shadow Vector", Width=G["Hair Shadow Width"])
    aovv = b.new("ShaderNodeOutputAOV", "AOV zzz_hs_vec", aov_name="zzz_hs_vec")
    g.links.new(hv.outputs["Vector"], aovv.inputs["Color"])
    aovf = b.new("ShaderNodeOutputAOV", "AOV zzz_hs_face", aov_name="zzz_hs_face")
    g.links.new(G["Hair Shadow Face"], aovf.inputs["Value"])
    nocast = b.attr("zzz_hs_nocast", "OBJECT", label="Not hair: never casts").outputs["Fac"]
    occ = b.m("MULTIPLY", G["Occluder"], b.m("SUBTRACT", 1.0, nocast))
    aovo = b.new("ShaderNodeOutputAOV", "AOV zzz_hs_occ", aov_name="zzz_hs_occ")
    b.put(aovo.inputs["Value"], b.switch("FLOAT", G["Face"], occ, 0.0, "face parts never cast (game: only the hair proxy casts)"))
    b.new_frame("Hard Rim", rows=7, color=(0.12, 0.15, 0.25))
    rsv = b.group("ZZZ Rim Screen Vector")
    rvx, rvy, _ = b.sepxyz(rsv.outputs["Vector"])
    aovr = b.new("ShaderNodeOutputAOV", "AOV zzz_rim", aov_name="zzz_rim")
    b.put(aovr.inputs["Color"], b.xyz(rvx, rvy, b.m("MULTIPLY_ADD", G["Outline"], -0.5, 1.0, label="1 surface, 0.5 outline")))
    rtype = b.attr("zzz_rim_type", label="Rim type (scene: 0 soft, 1 hard)").outputs["Fac"]
    rk = b.m("MULTIPLY", b.m("MULTIPLY", rsv.outputs["Weight"], rtype),
             b.m("MULTIPLY", b.m("SUBTRACT", 1.0, G["Outline"]), b.switch("FLOAT", G["Rim"], 0.0, 1.0, "Rim")), label="hard rim weight")
    aovk = b.new("ShaderNodeOutputAOV", "AOV zzz_rim_k", aov_name="zzz_rim_k")
    b.put(aovk.inputs["Value"], rk)
    b.new_frame("See-through", rows=4, color=(0.12, 0.2, 0.25))
    aovh = b.new("ShaderNodeOutputAOV", "AOV zzz_st_hair", aov_name="zzz_st_hair")
    g.links.new(G["See Through Hair"], aovh.inputs["Value"])
    aove = b.new("ShaderNodeOutputAOV", "AOV zzz_st_front", aov_name="zzz_st_front")
    g.links.new(G["See Through Front"], aove.inputs["Value"])
    finish(g, go, b)


def emission_add():
    g, gi, go, b = start("ZZZ Emission Add")
    sock(g, "Shader", IN, S)
    sock(g, "Color", IN, C, (0.0, 0.0, 0.0))
    sock(g, "On", IN, BO, False)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("Add glow", rows=4, color=(0.25, 0.2, 0.15))
    em = b.new("ShaderNodeEmission", "glow")
    b.put(em.inputs["Color"], b.switch("RGBA", G["On"], (0.0, 0.0, 0.0, 1.0), G["Color"], "On"))
    add = b.new("ShaderNodeAddShader", "lit + glow")
    g.links.new(G["Shader"], add.inputs[0])
    g.links.new(em.outputs[0], add.inputs[1])
    g.links.new(add.outputs[0], go.inputs["Shader"])
    finish(g, go, b)


def emission_mix():
    g, gi, go, b = start("ZZZ Emission Mix")
    sock(g, "Shader", IN, S)
    sock(g, "Color", IN, C, (0.0, 0.0, 0.0))
    sock(g, "Factor", IN, F, 0.0)
    sock(g, "On", IN, BO, False)
    sock(g, "Scale", IN, F, 1.0)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("Replace with glow", rows=4, color=(0.25, 0.15, 0.12))
    em = b.new("ShaderNodeEmission", "glow")
    g.links.new(G["Color"], em.inputs["Color"])
    mx = b.new("ShaderNodeMixShader", "lit -> glow")
    b.put(mx.inputs[0], b.m("MULTIPLY", b.switch("FLOAT", G["On"], 0.0, G["Factor"], "On"), G["Scale"]))
    g.links.new(G["Shader"], mx.inputs[1])
    g.links.new(em.outputs[0], mx.inputs[2])
    g.links.new(mx.outputs[0], go.inputs["Shader"])
    finish(g, go, b)


def outline_shadow():
    g, gi, go, b = start("ZZZ Outline Shadow")
    sock(g, "Shader", IN, S)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("Shadow rays see through the hull", rows=4, color=(0.25, 0.15, 0.12))
    mx = b.new("ShaderNodeMixShader", "shadow rays see through the hull")
    g.links.new(b.new("ShaderNodeLightPath").outputs["Is Shadow Ray"], mx.inputs[0])
    g.links.new(G["Shader"], mx.inputs[1])
    g.links.new(b.new("ShaderNodeBsdfTransparent").outputs[0], mx.inputs[2])
    g.links.new(mx.outputs[0], go.inputs["Shader"])
    finish(g, go, b)


def standard(name=AV_LEGACY, st=None, outline=None):
    st = set(AV_KEYS) - {"ui", "through"} if st is None else set(st)
    has = st.__contains__
    rims = name == AV_LEGACY or not any(has(k) for k in AV_NO_RIM)
    toon = outline is not True
    lines = outline is not False
    glow_any = has("glow") or has("glow b") or has("screen")
    g, gi, go, b = start(name)
    pt = g.interface.new_panel("Textures")
    for n, d in (("Albedo", (0.8, 0.8, 0.8)), ("LightTex", (0.5, 0.5, 0.5)), ("OtherData", (1.0, 0.0, 0.0)),
                 ("OtherData2", (1.0, 0.5, 0.0))):
        sock(g, n, IN, C, d, parent=pt)
    if has("eye") or has("nose"):
        sock(g, "Albedo Alpha", IN, F, 1.0, parent=pt)
    if has("face"):
        sock(g, "Face SDF Map", IN, CL, parent=pt)
    if has("eye"):
        sock(g, "Eye Color Map", IN, CL, parent=pt)
    if has("matcap"):
        sock(g, "MatCap Map", IN, CL, parent=pt)
    if has("face"):
        sock(g, "Hair Shadow Map", IN, CL, parent=pt)
    pf = g.interface.new_panel("Features (switches)")
    if has("face"):
        sock(g, "Face", IN, BO, False, parent=pf)
    if has("eye"):
        sock(g, "Eye", IN, BO, False, parent=pf)
    sock(g, "LUT Grade", IN, BO, True, parent=pf)
    if has("matcap"):
        sock(g, "MatCap", IN, BO, False, parent=pf)
    if has("face"):
        sock(g, "Hair Shadow", IN, BO, True, parent=pf)
        sock(g, "Hair Shadow Screen Space", IN, BO, True, parent=pf)
        sock(g, "Hair Shadow Width", IN, F, 0.6, parent=pf, lo=0.0, hi=3.0)
    sock(g, "Specular", IN, BO, True, parent=pf)
    if rims:
        sock(g, "Rim", IN, BO, True, parent=pf)
    sock(g, "Emission", IN, BO, False, parent=pf)
    sock(g, "Cloth Shading", IN, BO, True, parent=pf)
    if has("transparent"):
        sock(g, "Transparent", IN, BO, False, parent=pf)
        sock(g, "Additive", IN, BO, False, parent=pf)
    if has("see through"):
        sock(g, "See Through", IN, BO, False, parent=pf)
        sock(g, "See Through Front Min", IN, F, -0.2, parent=pf, lo=-1.0, hi=0.99)
        sock(g, "See Through Up Limit", IN, F, 2.0, parent=pf, lo=0.01, hi=2.0)
    sock(g, "SSS", IN, BO, True, parent=pf)
    if outline is None:
        sock(g, "Outline Pass", IN, BO, False, parent=pf)
    if has("nose"):
        sock(g, "Nose Line", IN, BO, False, parent=pf)
        sock(g, "Nose Line Hori", IN, F, 0.92, parent=pf, lo=0.85, hi=0.98)
        sock(g, "Nose Line LookDown", IN, F, 0.62, parent=pf, lo=0.5, hi=0.7)
    sock(g, "Shadows", IN, BO, True, parent=pf)
    sock(g, "Soft Shadows", IN, BO, False, parent=pf)
    sock(g, "Receive Shadows", IN, F, 1.0, parent=pf, lo=0.0, hi=1.0)
    sock(g, "Shadow Normal Bias", IN, F, 0.01, parent=pf, lo=0.0, hi=0.1)
    pe = g.interface.new_panel("Custom emission (yours, added on top of the game's)", default_closed=True)
    sock(g, "Custom Emission", IN, BO, False, parent=pe)
    sock(g, "Custom Emission Map", IN, C, (1.0, 1.0, 1.0), parent=pe)
    sock(g, "Custom Emission Mask", IN, F, 1.0, parent=pe, lo=0.0, hi=1.0)
    sock(g, "Custom Emission Color", IN, C, (1.0, 1.0, 1.0), parent=pe)
    sock(g, "Custom Emission Strength", IN, F, 1.0, parent=pe, lo=0.0, hi=100.0)
    if glow_any:
        pw = g.interface.new_panel("W-Engine glow (signature engine: secondary emission)", default_closed=True)
        sock(g, "W-Engine Glow", IN, BO, False, parent=pw)
        if has("glow"):
            sock(g, "Glow Maps", IN, CL, parent=pw)
            sock(g, "Glow Color", IN, C, (1.0, 1.0, 1.0), parent=pw)
            sock(g, "Glow Color 2", IN, C, (0.0, 0.0, 0.0), parent=pw)
            sock(g, "Glow Two Colors", IN, BO, True, parent=pw)
            sock(g, "Glow Tex RGB", IN, BO, False, parent=pw)
            sock(g, "Glow Mask Channel", IN, I, 0, parent=pw)
            sock(g, "Glow UV2", IN, BO, False, parent=pw)
            sock(g, "Glow Mask Follows Tex UV", IN, BO, True, parent=pw)
            sock(g, "Glow Mask UV2", IN, BO, True, parent=pw)
            sock(g, "Glow Tex Scale", IN, V, (1.0, 1.0, 0.0), parent=pw)
            sock(g, "Glow Tex Offset", IN, V, (0.0, 0.0, 0.0), parent=pw)
            sock(g, "Glow Mask Scale", IN, V, (1.0, 1.0, 0.0), parent=pw)
            sock(g, "Glow Mask Offset", IN, V, (0.0, 0.0, 0.0), parent=pw)
            sock(g, "Glow Tex Speed", IN, V, (0.0, 0.0, 0.0), parent=pw)
            sock(g, "Glow Mask Speed", IN, V, (0.0, 0.0, 0.0), parent=pw)
            sock(g, "Glow Multiply Albedo", IN, BO, False, parent=pw)
            sock(g, "Glow Blend Mode", IN, I, 0, parent=pw, lo=0, hi=2)
        sock(g, "Glow Strength", IN, F, 1.0, parent=pw, lo=0.0, hi=10.0)
    if has("glow b"):
        pb = g.interface.new_panel("W-Engine glow B (special weapon emission)", default_closed=True)
        sock(g, "Glow B", IN, BO, False, parent=pb)
        sock(g, "Glow B Maps", IN, CL, parent=pb)
        sock(g, "Glow B Color", IN, C, (1.0, 1.0, 1.0), parent=pb)
        sock(g, "Glow B Color 2", IN, C, (1.0, 1.0, 1.0), parent=pb)
        sock(g, "Glow B Two Colors", IN, BO, False, parent=pb)
        sock(g, "Glow B Tex RGB", IN, BO, False, parent=pb)
        sock(g, "Glow B Mask Channel", IN, I, 0, parent=pb)
        sock(g, "Glow B UV2", IN, BO, False, parent=pb)
        sock(g, "Glow B Mask UV2", IN, BO, False, parent=pb)
        sock(g, "Glow B Tex Scale", IN, V, (1.0, 1.0, 0.0), parent=pb)
        sock(g, "Glow B Tex Offset", IN, V, (0.0, 0.0, 0.0), parent=pb)
        sock(g, "Glow B Mask Scale", IN, V, (1.0, 1.0, 0.0), parent=pb)
        sock(g, "Glow B Mask Offset", IN, V, (0.0, 0.0, 0.0), parent=pb)
        sock(g, "Glow B Tex Speed", IN, V, (0.0, 0.0, 0.0), parent=pb)
        sock(g, "Glow B Mask Speed", IN, V, (0.0, 0.0, 0.0), parent=pb)
        sock(g, "Glow B Multiply Albedo", IN, BO, True, parent=pb)
        sock(g, "Glow B Blend Mode", IN, I, 0, parent=pb, lo=0, hi=2)
    if has("screen"):
        ps = g.interface.new_panel("W-Engine screen image", default_closed=True)
        sock(g, "Screen Image", IN, BO, False, parent=ps)
        sock(g, "Screen Maps", IN, CL, parent=ps)
        sock(g, "Screen Color", IN, C, (1.0, 1.0, 1.0), parent=ps)
        sock(g, "Screen Color Alpha", IN, F, 1.0, parent=ps, lo=0.0, hi=1.0)
        sock(g, "Screen Multiply", IN, BO, False, parent=ps)
        sock(g, "Screen Tex Scale", IN, V, (1.0, 1.0, 0.0), parent=ps)
        sock(g, "Screen Tex Offset", IN, V, (0.0, 0.0, 0.0), parent=ps)
        sock(g, "Screen UV Move", IN, V, (0.0, 0.0, 0.0), parent=ps)
        sock(g, "Screen Mask UV2", IN, BO, False, parent=ps)
        sock(g, "Screen Mask Scale", IN, V, (1.0, 1.0, 0.0), parent=ps)
        sock(g, "Screen Mask Offset", IN, V, (0.0, 0.0, 0.0), parent=ps)
        sock(g, "Screen Scale", IN, BO, False, parent=ps)
        sock(g, "Screen Blink", IN, BO, False, parent=ps)
        sock(g, "Screen Blink Frequency", IN, F, 1.0, parent=ps, lo=0.0, hi=5.0)
        sock(g, "Screen Blink Min", IN, F, 0.0, parent=ps, lo=0.0, hi=1.0)
        sock(g, "Screen Blink Max", IN, F, 1.0, parent=ps, lo=0.0, hi=1.0)
    if has("glow"):
        sock(g, "Glow Always", IN, BO, False, parent=pw)
    if has("glow b"):
        sock(g, "Glow B Always", IN, BO, False, parent=pb)
    if has("screen"):
        sock(g, "Screen Always", IN, BO, False, parent=ps)
    if has("dye"):
        pn = g.interface.new_panel("Crowd NPC colours (channel mixer)", default_closed=True)
        sock(g, "Channel Mixer", IN, BO, False, parent=pn)
        sock(g, "Channel Mix Map", IN, C, (0.0, 0.0, 0.0), parent=pn)
        sock(g, "Channel Mix Alpha", IN, F, 0.0, parent=pn, lo=0.0, hi=1.0)
        sock(g, "Channel Mix UV4", IN, BO, False, parent=pn)
        sock(g, "Channel Mix Sampler", IN, CL, parent=pn)
        for n, d in MIXER:
            sock(g, n, IN, C, d, parent=pn)
    pl = g.interface.new_panel("Effect look (override rim glow, dither)", default_closed=True)
    if has("rim glow"):
        sock(g, "Override Rim Glow", IN, BO, False, parent=pl)
        sock(g, "Override Rim Glow Map", IN, CL, parent=pl)
        sock(g, "Override Rim Glow Color", IN, C, (1.0, 1.0, 1.0), parent=pl)
        sock(g, "Override Rim Glow Alpha", IN, F, 1.0, parent=pl, lo=0.0, hi=1.0)
        sock(g, "Override Rim Glow Additive", IN, BO, False, parent=pl)
        sock(g, "Override Rim Glow UV2", IN, BO, False, parent=pl)
        for n, d in (("Tiling", (1.0, 1.0, 0.0)), ("Offset", (0.0, 0.0, 0.0)), ("Speed", (0.0, 0.0, 0.0))):
            sock(g, "Override Rim Glow " + n, IN, V, d, parent=pl)
    sock(g, "Dither Fade", IN, F, 0.0, parent=pl, lo=0.0, hi=1.0)
    if has("electro"):
        pz = g.interface.new_panel("Electro (status effect)", default_closed=True)
        sock(g, "Electro", IN, BO, False, parent=pz)
        sock(g, "Electro Maps", IN, CL, parent=pz)
        sock(g, "Electro Crackle Map", IN, CL, parent=pz)
        sock(g, "Electro UV2", IN, BO, False, parent=pz)
        for n, d in (("Pattern Tiling", (1.0, 1.0, 0.0)), ("Pattern Offset", (0.0, 0.0, 0.0)), ("Pattern Grid", (1.0, 1.0, 0.0)),
                     ("Crackle Tiling", (1.0, 1.0, 0.0)), ("Crackle Offset", (0.0, 0.0, 0.0)), ("Crackle Grid", (1.0, 1.0, 0.0))):
            sock(g, "Electro " + n, IN, V, d, parent=pz)
        for n in ("Pattern Flip", "Crackle Flip", "Property Alpha", "Detail Alpha", "Fresnel Alpha", "Fresnel Mask Width",
                  "Fresnel Width", "Fresnel Flashing"):
            sock(g, "Electro " + n, IN, F, 0.0, parent=pz)
        sock(g, "Electro Crackle Channel", IN, I, 0, parent=pz)
        for n in ("Property Color", "Detail Color", "Fresnel Color"):
            sock(g, "Electro " + n, IN, C, (0.0, 0.0, 0.0), parent=pz)
    if has("cheeks"):
        sock(g, "Flushed Cheeks", IN, BO, False)
    if has("burn"):
        pu = g.interface.new_panel("Burn (status effect)", default_closed=True)
        sock(g, "Burn", IN, BO, False, parent=pu)
        for n in BURN_MAPS:
            sock(g, "Burn " + n, IN, CL, parent=pu)
        for n in BURN_FLAGS:
            sock(g, "Burn " + n, IN, BO, False, parent=pu)
        for n in BURN_VECS:
            sock(g, "Burn " + n, IN, V, (0.0, 0.0, 0.0), parent=pu)
        for n in BURN_FLOATS:
            sock(g, "Burn " + n, IN, F, 0.0, parent=pu)
        for n in BURN_INTS:
            sock(g, "Burn " + n, IN, I, 0, parent=pu)
        for n in BURN_COLORS:
            sock(g, "Burn " + n, IN, C, (0.0, 0.0, 0.0), parent=pu)
    if has("gun eye"):
        pg = g.interface.new_panel("Gun eye (rings drawn around the eye bones)", default_closed=True)
        sock(g, "Gun Eye", IN, BO, False, parent=pg)
        sock(g, "Gun Eye State", IN, F, 0.0, parent=pg, lo=0.0, hi=4.0)
        sock(g, "Gun Eye Cycle Speed", IN, F, 0.0, parent=pg)
        sock(g, "Gun Eye Squash", IN, F, 0.0, parent=pg)
        for i in range(1, 6):
            sock(g, "Gun Eye Radii %d" % i, IN, V, (0.0, 0.0, 0.0), parent=pg)
    if has("ui"):
        pq = g.interface.new_panel("UI model rim (menu versions of agents)", default_closed=True)
        for i in range(1, 6):
            sock(g, "UI Sun Color %d" % i, IN, C, (1.0, 1.0, 1.0), parent=pq)
    param_sockets(g)
    po = g.interface.new_panel("Outline (ID 1-5; face: vertex colour B bits 0-1 -> 1-3)", default_closed=True)
    sock(g, "Outline Width", IN, F, 1.0, parent=po)
    sock(g, "Outline Z Offset", IN, F, 0.001, parent=po)
    for i in range(1, 6):
        sock(g, "Outline Color %d" % i, IN, C, (0.0, 0.0, 0.0), parent=po)
    for i in range(1, 6):
        sock(g, "Outline Albedo %d" % i, IN, F, 1.0, parent=po, lo=0.0, hi=1.0)
    if has("outline glow"):
        sock(g, "Override Outline", IN, BO, False, parent=po)
        sock(g, "Override Outline Map", IN, CL, parent=po)
        sock(g, "Override Outline Color", IN, C, (1.0, 1.0, 1.0), parent=po)
        sock(g, "Override Outline Alpha", IN, F, 1.0, parent=po)
        sock(g, "Override Outline UV2", IN, BO, False, parent=po)
        for n, d in (("Tiling", (1.0, 1.0, 0.0)), ("Offset", (0.0, 0.0, 0.0)), ("Speed", (0.0, 0.0, 0.0))):
            sock(g, "Override Outline " + n, IN, V, d, parent=po)
    sock(g, "Shader", OUT, S)
    sock(g, "Displacement", OUT, V)
    G = gi.outputs
    one = (1.0, 1.0, 1.0, 1.0)
    zero = (0.0, 0.0, 0.0, 1.0)

    def const(x):
        return not isinstance(x, bpy.types.NodeSocket)

    def flag(sname, key):
        return G[sname] if has(key) else False

    def num(f, label=None):
        if const(f):
            return 1.0 if f else 0.0
        return b.switch("FLOAT", f, 0.0, 1.0, label)

    def pick(typ, tv, ov, label=None):
        if outline is None:
            return b.switch(typ, G["Outline Pass"], tv, ov, label)
        return ov if outline else tv

    b.rowh = 260
    b.new_frame("Material", rows=1, color=(0.2, 0.2, 0.2), colw=300)
    MB = b.group("ZZZ Material Pack", **{n.replace(" ", "__"): G[n] for n, t in MAT}).outputs["Material"]
    alb_in = G["Albedo"]
    od_in = G["OtherData"]
    if has("dye"):
        b.new_frame("Channel Mixer", rows=2, color=(0.25, 0.2, 0.15), colw=300)
        uv4 = b.new("ShaderNodeUVMap", "UV3 = game TEXCOORD3 (_ChannelMixerUsingUV4)", uv_map="UV3").outputs["UV"]
        cs = b.evaluate(G["Channel Mix Sampler"], [("UV", "VECTOR", uv4)], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Mask at UV4")
        cmap = b.switch("RGBA", G["Channel Mix UV4"], G["Channel Mix Map"], cs["Color"], "mask UV0 or UV4")
        calp = b.switch("FLOAT", G["Channel Mix UV4"], G["Channel Mix Alpha"], cs["Alpha"], "mask alpha UV0 or UV4")
        cm = b.group("ZZZ Channel Mixer", Albedo=G["Albedo"], Color=G["Color"], Mix__Map=cmap,
                     Mix__Alpha=calp, **{n.replace(" ", "__"): G[n] for n, d in MIXER})
        alb_in = b.switch("RGBA", G["Channel Mixer"], G["Albedo"], cm.outputs["Albedo"], "Channel Mixer")
    if has("gun eye"):
        b.new_frame("Gun Eye", rows=3, color=(0.22, 0.15, 0.2), colw=300)
        gs = b.m("MINIMUM", b.m("MAXIMUM", b.m("ROUND", G["Gun Eye State"]), 0.0), 4.0, label="state 0-4")

        def by_state(n, t="RGBA"):
            return b.index_switch(t, gs, [G["%s %d" % (n, i)] for i in range(1, 6)], n[:22])

        ge = b.group("ZZZ Gun Eye", Eye__Pos=b.attr("zzz_guneye_pos", "GEOMETRY", "eye bone space").outputs["Vector"],
                     Squash=G["Gun Eye Squash"], State=gs, Cycle__Speed=G["Gun Eye Cycle Speed"],
                     Specular=by_state("Specular Color"), Rim=by_state("Rim Glow Light Color"),
                     Emission=by_state("Emission Color"), Outer=by_state("MatCap Tint"), Line=by_state("Outline Color"),
                     Radii=by_state("Gun Eye Radii", "VECTOR"))
        alb_in = b.switch("RGBA", G["Gun Eye"], alb_in, ge.outputs["Albedo"], "Gun Eye")
        od_in = b.switch("RGBA", G["Gun Eye"], G["OtherData"], b.xyz(ge.outputs["ID Value"], 0.0, 0.0), "Gun Eye ID")
    b.new_frame("Surface", rows=2, color=(0.25, 0.2, 0.15), colw=300)
    sf = b.group("ZZZ Surface")
    b.put(sf.inputs["Albedo"], alb_in)
    b.put(sf.inputs["OtherData"], od_in)
    for n in ("LightTex", "OtherData2"):
        g.links.new(G[n], sf.inputs[n])
    g.links.new(MB, sf.inputs["Material"])
    b.put(sf.inputs["Face Camera"], flag("Flushed Cheeks", "cheeks"))
    sl = b.group("ZZZ Light", "ZZZ Light (per light)")
    g.links.new(b.unbundle(sf.outputs["Surface"], [("Normal", "VECTOR")], "Normal")["Normal"], sl.inputs["Normal"])
    ID = sf.outputs["ID"]
    LI = sl.outputs["Light"]
    S0 = sf.outputs["Surface"]
    FACE = flag("Face", "face")
    EYE = flag("Eye", "eye")
    hull = num(G["Outline Pass"], "Outline Pass") if outline is None else (1.0 if outline else 0.0)
    SU = S0
    ey = None
    idp = None
    dl = gl = unl = amb = None
    if toon:
        b.new_frame("ID Values", rows=2, color=(0.15, 0.2, 0.25), colw=300)
        idv = {"%s %d" % (n, i): G["%s %d" % (n, i)] for n, t, d in PER for i in range(1, 6)}
        idp = b.group("ZZZ ID Values", ID=ID, **idv).outputs["ID Params"]
        if has("eye"):
            b.new_frame("Eye", rows=2, color=(0.22, 0.15, 0.2), colw=300)
            ey = b.group("ZZZ Eye", Surface=S0, Eye__Color__Map=G["Eye Color Map"], Albedo__Alpha=G["Albedo Alpha"])
            SU = b.switch("BUNDLE", EYE, SU, ey.outputs["Surface"], "Eye")
        if has("nose"):
            b.new_frame("Nose Line", rows=2, color=(0.22, 0.15, 0.2), colw=300)
            nl = b.group("ZZZ Nose Line", Surface=SU, Albedo__Alpha=G["Albedo Alpha"], Line__Color=G["Outline Color 3"],
                         Hori__Disappear=G["Nose Line Hori"], LookDown__Disappear=G["Nose Line LookDown"])
            SU = b.switch("BUNDLE", G["Nose Line"], SU, nl.outputs["Surface"], "Nose Line")
        if has("matcap"):
            b.new_frame("MatCap", rows=2, color=(0.25, 0.25, 0.12), colw=300)
            mcg = b.group("ZZZ MatCap", Surface=SU, ID__Params=idp, Material=MB, MatCap__Map=G["MatCap Map"],
                          ID=ID, Emission=G["Emission"])
            SU = b.switch("BUNDLE", G["MatCap"], SU, mcg.outputs["Surface"], "MatCap")
        b.new_frame("Toon Bands", rows=2, color=(0.12, 0.2, 0.2), colw=300)
        bb = b.group("ZZZ Body Bands", Surface=SU, Light=LI, ID__Params=idp)
        wts = bb.outputs["Weights"]
        fmask = 0.0
        if has("face"):
            fs = b.group("ZZZ Face SDF", Surface=SU, Light=LI, ID__Params=idp, Body__Weights=bb.outputs["Weights"],
                         SDF__Map=G["Face SDF Map"], Hair__Map=G["Hair Shadow Map"], Hair__Shadow=G["Hair Shadow"],
                         Screen__Space=G["Hair Shadow Screen Space"], Width=G["Hair Shadow Width"])
            wts = b.switch("BUNDLE", FACE, wts, fs.outputs["Weights"], "Face")
            b.new_frame("Shadows", rows=3, color=(0.2, 0.22, 0.12), colw=300)
            fmask = b.switch("FLOAT", FACE, 0.0, fs.outputs["Face Mask"], "face mask")
        else:
            b.new_frame("Shadows", rows=3, color=(0.2, 0.22, 0.12), colw=300)
        csh = b.group("ZZZ Cast Shadow", Weights=wts, Surface=SU, Light=LI, Face__Mask=fmask, Receive__Shadows=G["Receive Shadows"],
                      Normal__Bias=G["Shadow Normal Bias"], Soft__Shadows=G["Soft Shadows"])
        wts = b.switch("BUNDLE", G["Shadows"], wts, csh.outputs["Weights"], "Shadows")
        slit = b.switch("FLOAT", G["Shadows"], 1.0, csh.outputs["Lit"], "Shadows")
        b.new_frame("Diffuse", rows=1, color=(0.12, 0.2, 0.2), colw=300)
        df = b.group("ZZZ Diffuse Color", Surface=SU, Light=LI, ID__Params=idp, Weights=wts, SSS=G["SSS"])
        ndl = bb.outputs["NdotL"]
        b.new_frame("Cloth", rows=2, color=(0.22, 0.15, 0.2), colw=300)
        ca = b.group("ZZZ Cloth Albedo", Surface=SU, Light=LI, NdotL=ndl)
        sva = b.unbundle(SU, [("Albedo", "RGBA"), ("VC A", "FLOAT")], "Plain albedo + vertex alpha")
        al = sva["Albedo"]
        alb = b.switch("RGBA", G["Cloth Shading"], al, ca.outputs["Albedo"], "Cloth Shading")
        if has("face"):
            alb = b.group("ZZZ Face Albedo", Albedo=alb, Plain=al, VC__A=sva["VC A"], ID=ID, Face=FACE).outputs["Albedo"]
        if has("eye"):
            alb = b.switch("RGBA", EYE, alb, ca.outputs["Albedo"], "Eye Curve")
        b.new_frame("Specular", rows=2, color=(0.25, 0.25, 0.12), colw=300)
        sp = b.group("ZZZ Specular", Surface=SU, Light=LI, ID__Params=idp, Material=MB, Albedo=alb, NdotL=ndl, X=bb.outputs["X"])
        spc = b.group("ZZZ Specular Mix", Specular=sp.outputs["Specular"], Lit=slit, On=G["Specular"]).outputs["Specular"]
        rmc = zero
        if rims or has("rim glow"):
            b.new_frame("Rim", rows=2, color=(0.12, 0.15, 0.25), colw=300)
            if has("ui"):
                rm = b.group("ZZZ Rim UI", Surface=SU, Light=LI, ID__Params=idp, NdotL=ndl, Lit=slit, ID=ID,
                             **{"UI__Sun__Color__%d" % i: G["UI Sun Color %d" % i] for i in range(1, 6)})
            else:
                rm = b.group("ZZZ Rim", Surface=SU, Light=LI, ID__Params=idp, NdotL=ndl, Lit=slit)
        if rims:
            rmc = b.group("ZZZ Rim Mix", Rim=rm.outputs["Rim"], On=G["Rim"]).outputs["Rim"]
        if has("rim glow"):
            org = b.group("ZZZ Override Rim Glow", Rim=rmc, Edge=rm.outputs["Edge"], Map=G["Override Rim Glow Map"],
                          Color=G["Override Rim Glow Color"], Alpha=G["Override Rim Glow Alpha"], Additive=G["Override Rim Glow Additive"],
                          UV2=G["Override Rim Glow UV2"], Tiling=G["Override Rim Glow Tiling"], Offset=G["Override Rim Glow Offset"],
                          Speed=G["Override Rim Glow Speed"])
            rmc = b.switch("RGBA", G["Override Rim Glow"], rmc, org.outputs["Rim"], "Override Rim Glow")
        b.new_frame("Combine", rows=1, color=(0.2, 0.2, 0.2), colw=300)
        cb = b.group("ZZZ Combine", Surface=SU, Light=LI, ID__Params=idp, Albedo=alb, Light__Result=df.outputs["Light Result"],
                     Specular=spc, Rim=rmc, Emission=G["Emission"])
        ea = eb = es = zero
        fa = fb = fsc = one
        if glow_any:
            b.new_frame("W-Engine Glow", rows=3, color=(0.25, 0.2, 0.12), colw=300)

            def layer(node, switch, always, label):
                lg = b.group("ZZZ Glow Layer", label, Emission=node.outputs["Emission"], Factor=node.outputs["Factor"],
                             Strength=G["Glow Strength"], Layer__On=True if switch is None else switch, Always=always,
                             Engine__Glow=G["W-Engine Glow"])
                return lg.outputs["Emission"], lg.outputs["Factor"]

            if has("glow"):
                wg = b.group("ZZZ Secondary Emission", "W-Engine glow (game secondary emission layer A)", Albedo=al, Maps=G["Glow Maps"],
                             Color=G["Glow Color"], Color__2=G["Glow Color 2"], Two__Colors=G["Glow Two Colors"], Tex__RGB=G["Glow Tex RGB"],
                             Mask__Channel=G["Glow Mask Channel"], UV2=G["Glow UV2"], Mask__Follows__Tex__UV=G["Glow Mask Follows Tex UV"],
                             Mask__UV2=G["Glow Mask UV2"], Tex__Scale=G["Glow Tex Scale"], Tex__Offset=G["Glow Tex Offset"],
                             Mask__Scale=G["Glow Mask Scale"], Mask__Offset=G["Glow Mask Offset"], Tex__Speed=G["Glow Tex Speed"],
                             Mask__Speed=G["Glow Mask Speed"], Multiply__Albedo=G["Glow Multiply Albedo"], Blend__Mode=G["Glow Blend Mode"])
                ea, fa = layer(wg, None, G["Glow Always"], "glow A")
            if has("glow b"):
                wb = b.group("ZZZ Secondary Emission", "W-Engine glow B (game special weapon emission)", Albedo=al, Maps=G["Glow B Maps"],
                             Color=G["Glow B Color"], Color__2=G["Glow B Color 2"], Two__Colors=G["Glow B Two Colors"],
                             Tex__RGB=G["Glow B Tex RGB"], Mask__Channel=G["Glow B Mask Channel"], UV2=G["Glow B UV2"],
                             Mask__Follows__Tex__UV=False, Mask__UV2=G["Glow B Mask UV2"], Tex__Scale=G["Glow B Tex Scale"],
                             Tex__Offset=G["Glow B Tex Offset"], Mask__Scale=G["Glow B Mask Scale"], Mask__Offset=G["Glow B Mask Offset"],
                             Tex__Speed=G["Glow B Tex Speed"], Mask__Speed=G["Glow B Mask Speed"],
                             Multiply__Albedo=G["Glow B Multiply Albedo"], Blend__Mode=G["Glow B Blend Mode"])
                eb, fb = layer(wb, G["Glow B"], G["Glow B Always"], "glow B")
            if has("screen"):
                wsi = b.group("ZZZ Screen Image", "W-Engine screen image", Maps=G["Screen Maps"], Color=G["Screen Color"],
                              Color__Alpha=G["Screen Color Alpha"], Multiply=G["Screen Multiply"], Tex__Scale=G["Screen Tex Scale"],
                              Tex__Offset=G["Screen Tex Offset"], UV__Move=G["Screen UV Move"], Mask__UV2=G["Screen Mask UV2"],
                              Mask__Scale=G["Screen Mask Scale"], Mask__Offset=G["Screen Mask Offset"], Screen__Scale=G["Screen Scale"],
                              Blink=G["Screen Blink"], Blink__Frequency=G["Screen Blink Frequency"], Blink__Min=G["Screen Blink Min"],
                              Blink__Max=G["Screen Blink Max"])
                es, fsc = layer(wsi, G["Screen Image"], G["Screen Always"], "screen")
        b.new_frame("Custom Emission", rows=3, color=(0.25, 0.15, 0.2), colw=300)
        cem = b.group("ZZZ Custom Emission", On=G["Custom Emission"], Map=G["Custom Emission Map"],
                      Mask=G["Custom Emission Mask"], Color=G["Custom Emission Color"],
                      Strength=G["Custom Emission Strength"]).outputs["Emission"]
        gm = b.group("ZZZ Glow Mix", Diffuse__Light=cb.outputs["Diffuse Light"], Glossy__Light=cb.outputs["Glossy Light"],
                     Unlit=cb.outputs["Unlit"], Custom__Emission=cem, Glow__A=ea, Factor__A=fa, Glow__B=eb, Factor__B=fb,
                     Screen=es, Factor__Screen=fsc)
        dl, gl, unl = gm.outputs["Diffuse Light"], gm.outputs["Glossy Light"], gm.outputs["Unlit"]
        amb = cb.outputs["Ambient"]
    oc = None
    if lines:
        b.new_frame("Outline", rows=6, color=(0.25, 0.15, 0.12), colw=300)
        opk = b.group("ZZZ Outline Pick", ID=ID, Face=FACE,
                      **{"%s__%d" % (k, i): G["Outline %s %d" % (k, i)] for k in ("Color", "Albedo") for i in range(1, 6)})
        oc = b.group("ZZZ Outline Color", Surface=S0, Light=LI, Color=G["Color"], Outline__Color=opk.outputs["Color"],
                     Outline__Albedo=opk.outputs["Albedo"])
        b.new_frame(None, rows=2, color=(0.25, 0.15, 0.12), colw=300)
        oh = b.group("ZZZ Outline Hull", Width=G["Outline Width"], Z__Offset=G["Outline Z Offset"])
        b.put(go.inputs["Displacement"], pick("VECTOR", (0.0, 0.0, 0.0), oh.outputs["Displacement"], "Outline Pass"))
    b.new_frame("Lighting", rows=2, color=(0.2, 0.22, 0.12), colw=300)
    lgt = b.group("ZZZ Lighting")
    b.put(lgt.inputs["Diffuse Light"], pick("RGBA", dl, oc.outputs["Diffuse Light"] if oc else None, "toon or outline"))
    b.put(lgt.inputs["Glossy Light"], pick("RGBA", gl, zero, "no glossy on outline"))
    b.put(lgt.inputs["Unlit"], pick("RGBA", unl, oc.outputs["Unlit"] if oc else None, "outline: + colour * ambient"))
    LIT = lgt.outputs["Shader"]
    if lines and has("outline glow"):
        b.new_frame("Override Outline", rows=3, color=(0.25, 0.15, 0.12), colw=300)
        ovo = b.group("ZZZ Override Outline", Map=G["Override Outline Map"], Color=G["Override Outline Color"],
                      Alpha=G["Override Outline Alpha"], UV2=G["Override Outline UV2"], Tiling=G["Override Outline Tiling"],
                      Offset=G["Override Outline Offset"], Speed=G["Override Outline Speed"])
        LIT = b.group("ZZZ Emission Mix", "outline -> override", Shader=LIT, Color=ovo.outputs["Color"], Factor=ovo.outputs["Factor"],
                      On=G["Override Outline"], Scale=hull).outputs["Shader"]
    if has("electro"):
        b.new_frame("Electro", rows=3, color=(0.25, 0.2, 0.15), colw=300)
        ez = b.group("ZZZ Electro", Pattern__Map=G["Electro Maps"], Crackle__Map=G["Electro Crackle Map"], UV2=G["Electro UV2"],
                     **{n: G["Electro " + n] for n in ("Pattern Tiling", "Pattern Offset", "Pattern Grid", "Crackle Tiling", "Crackle Offset",
                                                       "Crackle Grid", "Pattern Flip", "Crackle Flip", "Crackle Channel", "Property Color",
                                                       "Property Alpha", "Detail Color", "Detail Alpha", "Fresnel Color", "Fresnel Alpha",
                                                       "Fresnel Mask Width", "Fresnel Width", "Fresnel Flashing")})
        LIT = b.group("ZZZ Emission Add", "lit + electro", Shader=LIT, Color=ez.outputs["Add"], On=G["Electro"]).outputs["Shader"]
    if has("burn"):
        b.new_frame("Burn", rows=3, color=(0.25, 0.15, 0.12), colw=300)
        bz = b.group("ZZZ Burn", **{n: G["Burn " + n] for n in BURN_MAPS + BURN_FLAGS + BURN_VECS + BURN_FLOATS + BURN_INTS + BURN_COLORS})
        LIT = b.group("ZZZ Emission Mix", "lerp to fire", Shader=LIT, Color=bz.outputs["Fire"], Factor=bz.outputs["Mask"],
                      On=G["Burn"]).outputs["Shader"]
        LIT = b.group("ZZZ Emission Add", "lit + embers", Shader=LIT, Color=bz.outputs["Add"], On=G["Burn"]).outputs["Shader"]
    b.new_frame("Transparency", rows=3, color=(0.12, 0.2, 0.25), colw=300)
    ain = {"Surface": SU, "Eye": EYE, "Transparent": flag("Transparent", "transparent")}
    if ey is not None:
        ain["Eye Alpha"] = ey.outputs["Alpha"]
    if has("see through"):
        stg = b.group("ZZZ See Through", Surface=SU, Front__Min=G["See Through Front Min"],
                      Up__Limit=G["See Through Up Limit"])
        ain.update({"Solid": True, "See Through": G["See Through"], "See Through Alpha": stg.outputs["Alpha"]})
    am = b.group("ZZZ Alpha", **{k.replace(" ", "__"): v for k, v in ain.items()})
    alpha = am.outputs["Alpha"]
    b.new_frame("AOV", rows=3, color=(0.15, 0.2, 0.25), colw=300)
    hsf = 0.0
    if has("face") and toon:
        hsf = b.group("ZZZ Hair Shadow Face", Surface=SU, ID__Params=idp, SDF__Map=G["Face SDF Map"], Face=FACE,
                      Hair__Shadow=G["Hair Shadow"], Screen__Space=G["Hair Shadow Screen Space"],
                      Outline=hull).outputs["Value"]
    b.group("ZZZ AOVs", LUT__Grade=G["LUT Grade"], Outline=hull, Face=FACE, Ambient=pick("RGBA", amb, zero),
            Hair__Shadow__Width=G["Hair Shadow Width"] if has("face") else 0.6, Hair__Shadow__Face=hsf,
            Rim=G["Rim"] if toon and rims else False, See__Through__Hair=am.outputs["See Through Hair"],
            See__Through__Front=stg.outputs["Front"] if has("see through") else 0.0,
            Occluder=am.outputs["Occluder"])
    final = LIT
    if has("transparent"):
        final = b.group("ZZZ Transparency", Shader=LIT, Alpha=alpha, Transparent=G["Transparent"],
                        Additive=G["Additive"]).outputs["Shader"]
    final = b.group("ZZZ Dither Fade", Shader=final, Fade=G["Dither Fade"]).outputs["Shader"]
    if has("through"):
        b.new_frame("Through Hair", rows=3, color=(0.12, 0.2, 0.25), colw=300)
        th = b.group("ZZZ Through Hair", Shader=final, Strength=THROUGH_EYE if has("eye") else THROUGH)
        final = th.outputs["Shader"]
        g.links.new(th.outputs["Displacement"], go.inputs["Displacement"])
    if lines:
        b.new_frame(None, rows=3, color=(0.25, 0.15, 0.12), colw=300)
        final = pick("SHADER", final, b.group("ZZZ Outline Shadow", Shader=final).outputs["Shader"], "Outline Pass")
    g.links.new(final, go.inputs["Shader"])
    value_barrier(g, b)
    if outline is True:
        prune_inputs(g)
    finish(g, go, b)
    if outline is not None:
        g["zzz_avatar"] = 1
        g["zzz_outline_pass"] = 1 if outline else 0
        g["gs_stages"] = ",".join(k for k in AV_KEYS if k in st)
    return g


def scene_pbr():
    g, gi, go, b = start("ZZZ Scene PBR")
    sock(g, "Base Map", IN, C, (0.8, 0.8, 0.8))
    sock(g, "Normal Map", IN, C, (0.5, 0.5, 1.0))
    sock(g, "Normal Map Alpha", IN, F, 1.0)
    sock(g, "Mask Map", IN, C, (1.0, 0.5, 0.0))
    sock(g, "Base Color", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Bump Scale", IN, F, 1.0)
    sock(g, "Occlusion Strength", IN, F, 1.0, lo=0.0, hi=1.0)
    sock(g, "Metallic", IN, F, 1.0, lo=0.0, hi=1.0)
    sock(g, "Smoothness", IN, F, 1.0, lo=0.0, hi=1.0)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("Albedo", rows=2, color=(0.25, 0.2, 0.15))
    alb = b.v("MULTIPLY", G["Base Map"], G["Base Color"], label="albedo")
    b.new_frame("Mask", rows=5, color=(0.15, 0.2, 0.25))
    ao_t, sm_t, me_t = b.sepxyz(G["Mask Map"], "mask R G B")
    ao = b.m("MULTIPLY_ADD", b.m("SUBTRACT", ao_t, 1.0), G["Occlusion Strength"], 1.0, label="occlusion")
    rough = b.m("MINIMUM", b.m("SUBTRACT", 1.0, b.m("MULTIPLY", sm_t, G["Smoothness"]), clamp=True), 0.99, label="roughness = min(1 - G, 0.99)")
    metal = b.m("MULTIPLY", me_t, G["Metallic"], label="metallic")
    b.new_frame("Normal", rows=7, color=(0.15, 0.2, 0.25))
    nr, ng, _ = b.sepxyz(G["Normal Map"])
    nx = b.m("MULTIPLY", b.m("MULTIPLY_ADD", b.m("MULTIPLY", nr, G["Normal Map Alpha"]), 2.0, -1.0), G["Bump Scale"])
    ny = b.m("MULTIPLY", b.m("MULTIPLY_ADD", ng, 2.0, -1.0), G["Bump Scale"])
    nz = b.m("SQRT", b.m("SUBTRACT", 1.0, b.m("MINIMUM", b.m("ADD", b.m("MULTIPLY", nx, nx), b.m("MULTIPLY", ny, ny)), 1.0)))
    nm = b.new("ShaderNodeNormalMap", space="TANGENT", uv_map="UV0")
    b.put(nm.inputs["Color"], b.v("MULTIPLY_ADD", b.xyz(nx, ny, nz), (0.5, 0.5, 0.5), (0.5, 0.5, 0.5)))
    b.new_frame("PBR", rows=2, color=(0.25, 0.25, 0.12))
    bs = b.new("ShaderNodeBsdfPrincipled")
    b.put(bs.inputs["Base Color"], b.v("SCALE", alb, scale=ao))
    b.put(bs.inputs["Metallic"], metal)
    b.put(bs.inputs["Roughness"], rough)
    g.links.new(nm.outputs[0], bs.inputs["Normal"])
    g.links.new(bs.outputs[0], go.inputs["Shader"])
    value_barrier(g, b)
    finish(g, go, b)


def weapon_reflection():
    g, gi, go, b = start("ZZZ Weapon Reflection")
    sock(g, "Normal", IN, V, (0.0, 0.0, 1.0))
    sock(g, "Reflect", IN, V, (0.0, 0.0, 1.0))
    sock(g, "Roughness", IN, F, 0.5)
    sock(g, "Alpha2", IN, F, 0.0)
    sock(g, "Rotation", IN, F, 0.0)
    sock(g, "Map", IN, CL)
    sock(g, "Map On", IN, BO, False)
    sock(g, "Color", OUT, C)
    G = gi.outputs
    b.new_frame("Direction", rows=8, color=(0.15, 0.2, 0.25))
    bx, by, bz = b.sepxyz(b.mixv(G["Alpha2"], G["Reflect"], G["Normal"]))
    ux, uy, uz = b.m("MULTIPLY", bx, -1.0), bz, b.m("MULTIPLY", by, -1.0)
    cs, sn = b.m("COSINE", G["Rotation"]), b.m("SINE", G["Rotation"])
    dx = b.m("SUBTRACT", b.m("MULTIPLY", cs, ux), b.m("MULTIPLY", sn, uz))
    dz = b.m("ADD", b.m("MULTIPLY", sn, ux), b.m("MULTIPLY", cs, uz))
    b.new_frame("Panorama UV", rows=8, color=(0.25, 0.2, 0.12))
    pu = b.m("MULTIPLY_ADD", b.m("ARCTAN2", dx, dz), 0.15915494, 0.5, label="U")
    pv = b.m("MULTIPLY_ADD", b.m("ARCSINE", b.m("MINIMUM", b.m("MAXIMUM", uy, -1.0), 1.0)), 0.31830989, 0.5)
    pv = b.m("MINIMUM", b.m("MAXIMUM", pv, 0.002), 0.998, label="V")
    r = G["Roughness"]
    lod = b.m("MINIMUM", b.m("MULTIPLY", b.m("MULTIPLY", b.m("SUBTRACT", 2.0, r), r), 5.0), 5.0, label="Mip")
    k0 = b.m("FLOOR", lod)
    k1 = b.m("MINIMUM", b.m("ADD", k0, 1.0), 5.0)
    b.new_frame("Sample", rows=6, color=(0.22, 0.15, 0.2))
    rows = []
    for k in (k0, k1):
        rv = b.m("DIVIDE", b.m("ADD", b.m("SUBTRACT", 5.0, k), pv), 6.0)
        rows.append(b.evaluate(G["Map"], [("UV", "VECTOR", b.xyz(pu, rv, 0.0))], [("Color", "RGBA")], "Reflection")["Color"])
    pano = b.mixc(b.m("FRACT", lod), rows[0], rows[1])
    g.links.new(b.switch("RGBA", G["Map On"], (0.5, 0.5, 0.5, 1.0), pano, "Map On"), go.inputs["Color"])
    finish(g, go, b)


def weapon_matcap():
    g, gi, go, b = start("ZZZ Weapon MatCap")
    sock(g, "Normal", IN, V, (0.0, 0.0, 1.0))
    sock(g, "Map", IN, CL)
    sock(g, "On", IN, BO, False)
    sock(g, "Tint", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Mask", IN, BO, False)
    sock(g, "Mask Alpha", IN, F, 0.0)
    sock(g, "UV Speed", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Refract", IN, BO, False)
    sock(g, "Refract Depth", IN, F, 0.5)
    sock(g, "Refract Scale", IN, V, (5.0, 5.0, 0.0))
    sock(g, "Refract Offset", IN, V, (0.0, 0.0, 0.0))
    sock(g, "MatCap", OUT, V)
    G = gi.outputs
    b.new_frame("View Space", rows=8, color=(0.15, 0.2, 0.25))
    nx_, ny_, nz_ = b.sepxyz(G["Normal"])
    vx_, vy_, vz_ = b.sepxyz(b.new("ShaderNodeNewGeometry").outputs["Incoming"])
    un = b.xyz(b.m("MULTIPLY", nx_, -1.0), nz_, b.m("MULTIPLY", ny_, -1.0), label="N")
    uvw = b.xyz(b.m("MULTIPLY", vx_, -1.0), vz_, b.m("MULTIPLY", vy_, -1.0), label="V")
    cu = b.new("ShaderNodeVectorTransform", "camera up (InvV[1])", vector_type="VECTOR", convert_from="CAMERA", convert_to="WORLD")
    b.put(cu.inputs["Vector"], (0.0, 1.0, 0.0))
    ux_, uy_, uz_ = b.sepxyz(cu.outputs["Vector"])
    cup = b.xyz(b.m("MULTIPLY", ux_, -1.0), uz_, b.m("MULTIPLY", uy_, -1.0), label="camera up")
    mx = b.v("CROSS_PRODUCT", cup, uvw)
    my = b.v("CROSS_PRODUCT", mx, uvw)
    b.new_frame("MatCap UV", rows=8, color=(0.25, 0.25, 0.12))
    muv = b.v("MULTIPLY_ADD", b.xyz(b.v("DOT_PRODUCT", un, mx), b.v("DOT_PRODUCT", un, my), 0.0), (0.5, 0.5, 0.0), (0.5, 0.5, 0.0))
    ruv = b.v("MULTIPLY_ADD", muv, b.xyz(G["Refract Depth"], G["Refract Depth"], 0.0),
              b.v("MULTIPLY_ADD", b.new("ShaderNodeUVMap", uv_map="UV0").outputs["UV"], G["Refract Scale"], G["Refract Offset"]), label="Refract UV")
    muv = b.switch("VECTOR", G["Refract"], muv, ruv, "Refract")
    muv = b.v("ADD", muv, b.v("SCALE", fx_dir(b, G["UV Speed"]), scale=fx_time(b)))
    b.new_frame("Sample", rows=6, color=(0.22, 0.15, 0.2))
    mcc = b.evaluate(G["Map"], [("UV", "VECTOR", muv)], [("Color", "RGBA")], "MatCap")["Color"]
    mcc = b.v("MULTIPLY", mcc, G["Tint"])
    mcc = b.switch("VECTOR", G["Mask"], mcc, b.v("SCALE", mcc, scale=G["Mask Alpha"]), "Mask")
    g.links.new(b.switch("VECTOR", G["On"], (0.0, 0.0, 0.0), mcc, "On"), go.inputs["MatCap"])
    finish(g, go, b)


def weapon_light():
    g, gi, go, b = start("ZZZ Weapon Light")
    sock(g, "Normal", IN, V, (0.0, 0.0, 1.0))
    sock(g, "Reflect", IN, V, (0.0, 0.0, 1.0))
    sock(g, "Area Light Angle", IN, F, 0.03)
    sock(g, "Albedo Smoothness", IN, F, 0.1)
    sock(g, "Color", OUT, C)
    for n in ("Lit", "NdotL", "NdotH", "LdotH"):
        sock(g, n, OUT, F)
    G = gi.outputs
    N, R = G["Normal"], G["Reflect"]
    b.new_frame("Light", rows=4, color=(0.2, 0.22, 0.12))
    lb = b.group("ZZZ Light", Normal=N)
    li = b.unbundle(lb.outputs["Light"], [("Dir", "VECTOR"), ("Color", "RGBA")])
    L = b.v("NORMALIZE", li["Dir"])
    b.new_frame("Area Light", rows=8, color=(0.25, 0.25, 0.12))
    ang = b.m("MULTIPLY", G["Area Light Angle"], 3.14159265)
    ca, sa = b.m("COSINE", ang), b.m("SINE", ang)
    dlr = b.v("DOT_PRODUCT", L, R)
    perp = b.v("NORMALIZE", b.v("SUBTRACT", R, b.v("SCALE", L, scale=dlr)))
    lc = b.v("NORMALIZE", b.v("ADD", b.v("SCALE", L, scale=ca), b.v("SCALE", perp, scale=sa)), label="Disc Edge")
    Ls = b.mixv(b.m("LESS_THAN", dlr, ca), R, lc, label="L")
    b.new_frame("Dots", rows=8, color=(0.15, 0.2, 0.25))
    nl = b.sat(b.v("DOT_PRODUCT", N, Ls))
    H = b.v("NORMALIZE", b.v("ADD", b.new("ShaderNodeNewGeometry").outputs["Incoming"], Ls))
    g.links.new(nl, go.inputs["NdotL"])
    g.links.new(b.sat(b.v("DOT_PRODUCT", N, H)), go.inputs["NdotH"])
    g.links.new(b.sat(b.v("DOT_PRODUCT", Ls, H)), go.inputs["LdotH"])
    g.links.new(b.m("MINIMUM", b.m("DIVIDE", nl, b.m("MAXIMUM", G["Albedo Smoothness"], 0.00001)), 1.0), go.inputs["Lit"])
    g.links.new(li["Color"], go.inputs["Color"])
    finish(g, go, b)


def weapon_specular():
    g, gi, go, b = start("ZZZ Weapon Specular")
    for n, d in (("NdotL", 0.0), ("NdotH", 0.0), ("LdotH", 0.0), ("NdotV", 1.0), ("Alpha", 0.5), ("Alpha2", 0.25)):
        sock(g, n, IN, F, d)
    sock(g, "F0", IN, V, (0.04, 0.04, 0.04))
    sock(g, "Energy", IN, V, (1.0, 1.0, 1.0))
    for n, d in (("Roughness", 0.5), ("Metallic", 1.0), ("Intensity", 1.0), ("Soft", 0.5)):
        sock(g, n, IN, F, d)
    sock(g, "Specular", OUT, V)
    G = gi.outputs
    nl, nh, lh, nv, a, a2, f0 = (G[k] for k in ("NdotL", "NdotH", "LdotH", "NdotV", "Alpha", "Alpha2", "F0"))
    b.new_frame("GGX", rows=10, color=(0.25, 0.25, 0.12))
    dd = b.m("DIVIDE", a, b.m("MAXIMUM", b.m("MULTIPLY_ADD", b.m("MULTIPLY", nh, nh), b.m("SUBTRACT", a2, 1.0), 1.0), 0.000061))
    D = b.m("MINIMUM", b.m("MULTIPLY", dd, dd), 65504.0, label="D")
    om = b.m("SUBTRACT", 1.0, a2)
    gv = b.m("MULTIPLY", nl, b.m("SQRT", b.m("MULTIPLY_ADD", b.m("MULTIPLY", nv, nv), om, a2)))
    gl = b.m("MULTIPLY", nv, b.m("SQRT", b.m("MULTIPLY_ADD", b.m("MULTIPLY", nl, nl), om, a2)))
    vis = b.m("MINIMUM", b.m("DIVIDE", 0.5, b.m("MAXIMUM", b.m("ADD", gv, gl), 0.00001)), 65504.0, label="Vis")
    b.new_frame("Fresnel", rows=8, color=(0.15, 0.2, 0.25))
    f0r, f0g, f0b = b.sepxyz(f0)
    f90 = b.m("MULTIPLY", b.m("ADD", b.m("ADD", f0r, f0g), f0b), 16.5, clamp=True)
    w5 = b.m("POWER", b.m("SUBTRACT", 1.0, lh), 5.0)
    Fr = b.v("MULTIPLY_ADD", b.v("SUBTRACT", b.xyz(f90, f90, f90), f0), b.xyz(w5, w5, w5), f0, label="F")
    s = b.v("MULTIPLY", b.v("SCALE", Fr, scale=b.m("MULTIPLY", D, vis)), G["Energy"], label="GGX")
    b.new_frame("Toon", rows=10, color=(0.25, 0.25, 0.12))
    th = b.m("SUBTRACT", G["Roughness"], 1.0)
    sx, sy, sz = b.sepxyz(s)
    toon = b.xyz(*[b.m("MULTIPLY", nl, b.m("MULTIPLY_ADD", c, G["Intensity"], th, clamp=True)) for c in (sx, sy, sz)])
    t2 = b.mixv(G["Metallic"], toon, s)
    sp = b.mixv(G["Soft"], t2, s)
    g.links.new(b.v("MINIMUM", b.v("MAXIMUM", sp, (0.0, 0.0, 0.0)), (100.0, 100.0, 100.0)), go.inputs["Specular"])
    finish(g, go, b)


def weapon():
    g, gi, go, b = start("ZZZ Weapon")
    pt = g.interface.new_panel("Textures")
    sock(g, "Base Map", IN, C, (0.8, 0.8, 0.8), parent=pt)
    sock(g, "Normal Map", IN, C, (0.5, 0.5, 1.0), parent=pt)
    sock(g, "Normal Map Alpha", IN, F, 1.0, parent=pt)
    sock(g, "Mask Map", IN, C, (0.0, 0.5, 0.0), parent=pt)
    sock(g, "Reflection Map", IN, CL, parent=pt)
    sock(g, "Reflection Map On", IN, BO, False, parent=pt)
    sock(g, "Mask Map Alpha", IN, F, 0.0, parent=pt)
    sock(g, "MatCap Map", IN, CL, parent=pt)
    pc = g.interface.new_panel("MatCap (_MATCAP_ON)", default_closed=True)
    sock(g, "MatCap", IN, BO, False, parent=pc)
    sock(g, "MatCap Tint", IN, C, (1.0, 1.0, 1.0), parent=pc)
    sock(g, "MatCap Mask", IN, BO, False, parent=pc)
    sock(g, "MatCap UV Speed", IN, V, (0.0, 0.0, 0.0), parent=pc)
    sock(g, "MatCap Refract", IN, BO, False, parent=pc)
    sock(g, "Refract Depth", IN, F, 0.5, lo=0.0, hi=2.0, parent=pc)
    sock(g, "Refract Scale", IN, V, (5.0, 5.0, 0.0), parent=pc)
    sock(g, "Refract Offset", IN, V, (0.0, 0.0, 0.0), parent=pc)
    pm = g.interface.new_panel("Material values")
    sock(g, "Base Color", IN, C, (1.0, 1.0, 1.0), parent=pm)
    sock(g, "Light Color", IN, C, (1.0, 1.0, 1.0), parent=pm)
    sock(g, "Shadow Color", IN, C, (0.8, 0.85, 0.95), parent=pm)
    sock(g, "Emission Color", IN, C, (0.0, 0.0, 0.0), parent=pm)
    sock(g, "Metallic", IN, F, 1.0, lo=0.0, hi=1.0, parent=pm)
    sock(g, "Smoothness", IN, F, 1.0, lo=0.0, hi=1.0, parent=pm)
    sock(g, "Albedo Smoothness", IN, F, 0.1, lo=0.0, hi=1.0, parent=pm)
    sock(g, "Specular Soft", IN, F, 0.5, lo=0.0, hi=1.0, parent=pm)
    sock(g, "Specular Intensity", IN, F, 1.0, lo=0.0, parent=pm)
    sock(g, "Reflection Intensity", IN, F, 1.0, lo=0.0, parent=pm)
    sock(g, "Rotation", IN, F, 0.0, parent=pm)
    sock(g, "Area Light Angle", IN, F, 0.03, lo=0.0, hi=0.5, parent=pm)
    sock(g, "Enable HDR", IN, BO, False, parent=pm)
    po = g.interface.new_panel("Outline", default_closed=True)
    sock(g, "Outline Pass", IN, BO, False, parent=po)
    sock(g, "Outline Color", IN, C, (0.2, 0.2, 0.2), parent=po)
    sock(g, "Outline Width", IN, F, 0.5, lo=0.0, parent=po)
    sock(g, "Shader", OUT, S)
    sock(g, "Displacement", OUT, V)
    G = gi.outputs
    b.new_frame("Albedo / Mask", rows=8, color=(0.25, 0.2, 0.15))
    alb = b.v("MULTIPLY", G["Base Map"], G["Base Color"], label="albedo")
    mr, mg, mb = b.sepxyz(G["Mask Map"], "mask R G B")
    metal = b.m("MULTIPLY", mr, G["Metallic"], label="metallic = M.r * _Metallic")
    rraw = b.m("MAXIMUM", b.m("MULTIPLY", mg, G["Smoothness"]), 0.001, label="rough = max(M.g * _Smoothness, 0.001)")
    r = b.m("MINIMUM", b.m("MAXIMUM", rraw, 0.045), 1.0, label="perceptual roughness (0.045..1)")
    a = b.m("MULTIPLY", r, r, label="alpha")
    a2 = b.m("MULTIPLY", a, a, label="alpha^2")
    f0 = b.v("MULTIPLY_ADD", b.v("SUBTRACT", alb, (0.04, 0.04, 0.04)), b.xyz(metal, metal, metal), (0.04, 0.04, 0.04), label="F0 = lerp(0.04, albedo, metallic)")
    b.new_frame("Normal", rows=7, color=(0.15, 0.2, 0.25))
    nr, ng, _ = b.sepxyz(G["Normal Map"])
    nx = b.m("MULTIPLY_ADD", b.m("MULTIPLY", nr, G["Normal Map Alpha"]), 2.0, -1.0)
    ny = b.m("MULTIPLY_ADD", ng, 2.0, -1.0)
    nz = b.m("SQRT", b.m("SUBTRACT", 1.0, b.m("MINIMUM", b.m("ADD", b.m("MULTIPLY", nx, nx), b.m("MULTIPLY", ny, ny)), 1.0)))
    nm = b.new("ShaderNodeNormalMap", space="TANGENT", uv_map="UV0")
    b.put(nm.inputs["Color"], b.v("MULTIPLY_ADD", b.xyz(nx, ny, nz), (0.5, 0.5, 0.5), (0.5, 0.5, 0.5)))
    N = nm.outputs[0]
    b.new_frame("View / FGD", rows=10, color=(0.15, 0.2, 0.25))
    geo = b.new("ShaderNodeNewGeometry")
    Vw = geo.outputs["Incoming"]
    nv = b.m("MAXIMUM", b.v("DOT_PRODUCT", N, Vw), 0.0001, label="NdotV")
    R = b.v("REFLECT", b.v("SCALE", Vw, scale=-1.0), N, label="R = reflect(-V, N)")
    rx = b.m("SUBTRACT", 1.0, r)
    a004 = b.m("MULTIPLY_ADD", b.m("MINIMUM", b.m("MULTIPLY", rx, rx), b.m("POWER", 2.0, b.m("MULTIPLY", nv, -9.28))), rx,
               b.m("MULTIPLY_ADD", r, -0.0275, 0.0425))
    fa = b.m("MULTIPLY_ADD", a004, -1.04, b.m("MULTIPLY_ADD", r, -0.572, 1.04), label="FGD A")
    fb = b.m("MULTIPLY_ADD", a004, 1.04, b.m("MULTIPLY_ADD", r, 0.022, -0.04), label="FGD B (fgd.x)")
    fy = b.m("MAXIMUM", b.m("ADD", fa, fb), 0.001, label="fgd.y = A + B")
    ec = b.v("MULTIPLY_ADD", f0, b.m("SUBTRACT", b.m("DIVIDE", 1.0, fy), 1.0), (1.0, 1.0, 1.0), label="energy comp = 1 + F0 (1/fgd.y - 1)")
    b.new_frame("Environment", rows=6, color=(0.25, 0.2, 0.12))
    rf = b.group("ZZZ Weapon Reflection", Normal=N, Reflect=R, Roughness=r, Alpha2=a2, Rotation=G["Rotation"],
                 Map=G["Reflection Map"], Map__On=G["Reflection Map On"])
    mc = b.group("ZZZ Weapon MatCap", Normal=N, Map=G["MatCap Map"], On=G["MatCap"], Tint=G["MatCap Tint"],
                 Mask=G["MatCap Mask"], Mask__Alpha=G["Mask Map Alpha"], UV__Speed=G["MatCap UV Speed"],
                 Refract=G["MatCap Refract"], Refract__Depth=G["Refract Depth"], Refract__Scale=G["Refract Scale"],
                 Refract__Offset=G["Refract Offset"])
    sfgd = b.v("MULTIPLY_ADD", f0, b.xyz(fa, fa, fa), b.xyz(fb, fb, fb), label="Specular FGD")
    env = b.v("SCALE", b.v("ADD", b.v("MULTIPLY", sfgd, rf.outputs["Color"]), mc.outputs["MatCap"]),
              scale=G["Reflection Intensity"], label="Environment")
    b.new_frame("Light", rows=6, color=(0.2, 0.22, 0.12))
    wl = b.group("ZZZ Weapon Light", Normal=N, Reflect=R, Area__Light__Angle=G["Area Light Angle"],
                 Albedo__Smoothness=G["Albedo Smoothness"])
    lit = wl.outputs["Lit"]
    sp = b.group("ZZZ Weapon Specular", NdotL=wl.outputs["NdotL"], NdotH=wl.outputs["NdotH"], LdotH=wl.outputs["LdotH"],
                 NdotV=nv, Alpha=a, Alpha2=a2, F0=f0, Energy=ec, Roughness=rraw, Metallic=metal,
                 Intensity=G["Specular Intensity"], Soft=G["Specular Soft"]).outputs["Specular"]
    li = {"Color": wl.outputs["Color"]}
    b.new_frame("Direct", rows=10, color=(0.2, 0.22, 0.12))
    dif = b.v("SCALE", alb, scale=b.m("MULTIPLY_ADD", metal, -0.96, 0.96))
    lcr, lcg, lcb = b.sep(G["Light Color"])
    lmax = b.m("MAXIMUM", b.m("MAXIMUM", b.m("MAXIMUM", lcr, lcg), lcb), 1.0)
    lcol = b.v("SCALE", G["Light Color"], scale=b.m("DIVIDE", 1.0, lmax), label="light colour (max 1)")
    tint = b.v("MULTIPLY", lcol, b.mixc(lit, G["Shadow Color"], (1.0, 1.0, 1.0, 1.0)))
    direct = b.v("MULTIPLY", b.v("MULTIPLY", b.v("ADD", dif, b.v("SCALE", sp, scale=lit)), tint), li["Color"])
    env1 = b.v("MINIMUM", env, (1.0, 1.0, 1.0), label="env, clamped to 1")
    room = b.v("MAXIMUM", b.v("SUBTRACT", (1.0, 1.0, 1.0), env1), (0.0, 0.0, 0.0), label="room left: 1 - env")
    clamp1 = b.v("MINIMUM", direct, room)
    direct = b.switch("VECTOR", G["Enable HDR"], clamp1, direct, "Enable HDR (off: game clamps to 1)")
    b.new_frame("Combine", rows=8, color=(0.2, 0.2, 0.2), colw=300)
    acc = b.new("ShaderNodeLightAccumulation")
    b.put(acc.inputs["Diffuse Light"], direct)
    b.put(acc.inputs["Diffuse Color"], (1.0, 1.0, 1.0, 1.0))
    b.put(acc.inputs["Glossy Light"], (0.0, 0.0, 0.0, 1.0))
    envc = b.switch("VECTOR", G["Enable HDR"], env1, env, "Enable HDR")
    emi = b.v("SCALE", b.v("MULTIPLY", G["Emission Color"], alb), scale=mb, label="emission")
    em = b.new("ShaderNodeEmission")
    woc = b.mixc(b.attr("zzz_fx_outline_mix", "OBJECT", "your color mix").outputs["Fac"], G["Outline Color"],
                 b.attr("zzz_fx_outline_color", "OBJECT", "your outline color").outputs["Color"], "your outline color")
    b.put(em.inputs["Color"], b.switch("VECTOR", G["Outline Pass"], b.v("ADD", envc, emi), woc, "Outline Pass"))
    lit_sh = b.new("ShaderNodeAddShader")
    g.links.new(acc.outputs[0], lit_sh.inputs[0])
    g.links.new(em.outputs[0], lit_sh.inputs[1])
    nos = b.new("ShaderNodeMixShader", "outline casts no shadow")
    g.links.new(b.new("ShaderNodeLightPath").outputs["Is Shadow Ray"], nos.inputs[0])
    g.links.new(em.outputs[0], nos.inputs[1])
    g.links.new(b.new("ShaderNodeBsdfTransparent").outputs[0], nos.inputs[2])
    g.links.new(b.switch("SHADER", G["Outline Pass"], lit_sh.outputs[0], nos.outputs[0], "Outline Pass"), go.inputs["Shader"])
    oh = b.group("ZZZ Outline Hull", Width=G["Outline Width"], Weapon=True)
    g.links.new(b.switch("VECTOR", G["Outline Pass"], (0.0, 0.0, 0.0), oh.outputs["Displacement"], "Outline Pass"), go.inputs["Displacement"])
    value_barrier(g, b)
    finish(g, go, b)


def screen_light():
    g, gi, go, b = start("ZZZ Screen Light")
    sock(g, "Diffuse Light", OUT, C)
    b.new_frame("Light", rows=8, color=(0.2, 0.22, 0.12))
    geo = b.new("ShaderNodeNewGeometry")
    lb = b.group("ZZZ Light", Normal=geo.outputs["Normal"])
    l = b.unbundle(lb.outputs["Light"], [("Dir", "VECTOR"), ("Color", "RGBA")])
    hl = b.m("MULTIPLY_ADD", b.v("DOT_PRODUCT", geo.outputs["Normal"], l["Dir"]), 0.5, 0.5, label="half-Lambert")
    w = b.m("MULTIPLY_ADD", b.smooth01(b.m("MULTIPLY", b.m("SUBTRACT", hl, 0.48), 25.0)), 0.35, 0.65, label="0.65 + 0.35 x smoothstep")
    g.links.new(b.v("SCALE", l["Color"], scale=w, label="diffuse light"), go.inputs["Diffuse Light"])
    finish(g, go, b)


def screen_sample():
    g, gi, go, b = start("ZZZ Screen Sample")
    sock(g, "Map", IN, CL)
    sock(g, "Map On", IN, BO, False)
    sock(g, "Turn Off", IN, BO, False)
    sock(g, "Scale", IN, V, (1.0, 1.0, 0.0))
    sock(g, "Offset", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Color", OUT, C)
    G = gi.outputs
    b.new_frame("Flipbook UV", rows=10, color=(0.15, 0.2, 0.25))
    uv0 = b.new("ShaderNodeUVMap", uv_map="UV0")
    uv = b.v("MULTIPLY_ADD", uv0.outputs["UV"], G["Scale"], G["Offset"])
    cols = b.m("MAXIMUM", b.m("ROUND", b.attr("zzz_screen_cols", "OBJECT", "Columns").outputs["Fac"]), 1.0, label="columns")
    rows = b.m("MAXIMUM", b.m("ROUND", b.attr("zzz_screen_rows", "OBJECT", "Rows").outputs["Fac"]), 1.0, label="rows")
    idx = b.m("FLOORED_MODULO", b.m("ROUND", b.attr("zzz_screen_index", "OBJECT", "Index").outputs["Fac"]),
              b.m("MULTIPLY", cols, rows), label="cell index")
    cx = b.m("FLOORED_MODULO", idx, cols, label="column")
    cy = b.m("SUBTRACT", b.m("SUBTRACT", rows, 1.0), b.m("FLOOR", b.m("DIVIDE", idx, cols)), label="row from the top")
    cell = b.v("DIVIDE", b.v("ADD", uv, b.xyz(cx, cy, 0.0)), b.xyz(cols, rows, 1.0), label="atlas UV")
    b.new_frame("Screen Map", rows=4, color=(0.22, 0.15, 0.2))
    smp = b.evaluate(G["Map"], [("UV", "VECTOR", cell)], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Screen map")
    on = b.m("MULTIPLY", b.switch("FLOAT", G["Map On"], 0.0, 1.0, "Screen Map On"),
             b.switch("FLOAT", G["Turn Off"], 1.0, 0.0, "Turn Off Screen"), label="screen on")
    g.links.new(b.v("SCALE", smp["Color"], scale=on, label="screen colour"), go.inputs["Color"])
    finish(g, go, b)


def screen_combine():
    g, gi, go, b = start("ZZZ Screen Combine")
    sock(g, "Base Color", IN, C, (0.05, 0.1, 0.15))
    sock(g, "Screen", IN, C, (0.0, 0.0, 0.0))
    sock(g, "Diffuse Light", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("Combine", rows=6, color=(0.25, 0.25, 0.12))
    sr, sg, sbl = b.sep(G["Screen"])
    keep = b.m("SUBTRACT", 1.0, b.m("MAXIMUM", b.m("MAXIMUM", sr, sg), sbl), label="1 - max(screen)")
    acc = b.new("ShaderNodeLightAccumulation")
    g.links.new(G["Diffuse Light"], acc.inputs["Diffuse Light"])
    b.put(acc.inputs["Diffuse Color"], b.v("SCALE", G["Base Color"], scale=keep))
    b.put(acc.inputs["Glossy Light"], (0.0, 0.0, 0.0, 1.0))
    em = b.new("ShaderNodeEmission")
    g.links.new(G["Screen"], em.inputs["Color"])
    add = b.new("ShaderNodeAddShader")
    g.links.new(acc.outputs[0], add.inputs[0])
    g.links.new(em.outputs[0], add.inputs[1])
    g.links.new(add.outputs[0], go.inputs["Shader"])
    finish(g, go, b)


def screen():
    screen_light()
    screen_sample()
    screen_combine()
    g, gi, go, b = start("ZZZ Screen")
    sock(g, "Base Color", IN, C, (0.05, 0.1, 0.15))
    sock(g, "Screen Map", IN, CL)
    sock(g, "Screen Map On", IN, BO, False)
    sock(g, "Turn Off Screen", IN, BO, False)
    sock(g, "Screen Scale", IN, V, (1.0, 1.0, 0.0))
    sock(g, "Screen Offset", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("Light", rows=2, color=(0.2, 0.22, 0.12))
    dl = b.group("ZZZ Screen Light").outputs["Diffuse Light"]
    b.new_frame("Screen", rows=2, color=(0.22, 0.15, 0.2))
    scr = b.group("ZZZ Screen Sample", Map=G["Screen Map"], Map__On=G["Screen Map On"], Turn__Off=G["Turn Off Screen"],
                  Scale=G["Screen Scale"], Offset=G["Screen Offset"]).outputs["Color"]
    b.new_frame("Combine", rows=2, color=(0.25, 0.25, 0.12))
    sh = b.group("ZZZ Screen Combine", Base__Color=G["Base Color"], Screen=scr, Diffuse__Light=dl).outputs["Shader"]
    g.links.new(sh, go.inputs["Shader"])
    value_barrier(g, b)
    finish(g, go, b)


def gun_eye():
    g, gi, go, b = start("ZZZ Gun Eye")
    sock(g, "Eye Pos", IN, V, (1.0, 1.0, 1.0))
    sock(g, "Squash", IN, F, 0.0)
    sock(g, "State", IN, F, 0.0)
    sock(g, "Cycle Speed", IN, F, 0.0)
    for n in ("Specular", "Rim", "Emission", "Outer", "Line"):
        sock(g, n, IN, C, (1.0, 1.0, 1.0))
    sock(g, "Radii", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Albedo", OUT, C)
    sock(g, "ID Value", OUT, F)
    G = gi.outputs
    b.new_frame("Cycle", rows=8, color=(0.2, 0.22, 0.12))
    w = b.m("FRACT", b.m("MULTIPLY", fx_time(b), G["Cycle Speed"]), label="frac(t x speed)")
    a = b.m("GREATER_THAN", w, 0.6666667, label="w >= 2/3")
    bb = b.m("GREATER_THAN", w, 0.3333333, label="w >= 1/3")
    on = b.m("COMPARE", G["State"], 1.0, 0.5, label="state 1 cycles")
    sp, rm, em = G["Specular"], G["Rim"], G["Emission"]
    sp2 = b.mixc(on, sp, b.mixc(a, b.mixc(bb, sp, em), rm), "specular slot")
    rm2 = b.mixc(on, rm, b.mixc(a, b.mixc(bb, rm, sp), em), "rim slot")
    em2 = b.mixc(on, em, b.mixc(a, b.mixc(bb, em, rm), sp), "emission slot")
    b.new_frame("Rings", rows=8, color=(0.15, 0.2, 0.25))
    p = b.v("MULTIPLY", G["Eye Pos"], b.xyz(1.0, b.m("MULTIPLY_ADD", G["Squash"], -0.9, 1.0), 1.0), label="y x (1 - 0.9 squash)")
    d = b.v("LENGTH", p, label="distance to eye")
    rs, rr, re = b.sepxyz(G["Radii"], "radii S R E")
    r0 = b.m("MULTIPLY", rs, 0.02)
    r1 = b.m("MULTIPLY", b.m("ADD", rs, rr), 0.02)
    r2 = b.m("MULTIPLY", b.m("ADD", b.m("ADD", rs, rr), re), 0.02)
    c = b.mixc(b.m("LESS_THAN", d, r2), G["Outer"], em2, "emission ring")
    c = b.mixc(b.m("LESS_THAN", d, r1), c, rm2, "rim ring")
    c = b.mixc(b.m("LESS_THAN", d, r0), c, sp2, "specular ring")
    b.new_frame("Lines", rows=5, color=(0.22, 0.15, 0.2))
    geo = b.new("ShaderNodeNewGeometry")
    c = b.mixc(geo.outputs["Backfacing"], c, G["Outer"], "front faces only")
    vc = b.new("ShaderNodeVertexColor", "Vertex colour Col", layer_name="Col")
    vr, _, _ = b.sep(vc.outputs["Color"])
    g.links.new(b.mixc(vr, G["Line"], c, "R: line / eye"), go.inputs["Albedo"])
    g.links.new(b.m("MULTIPLY_ADD", G["State"], -0.2, 0.9, label="ID = 0.9 - 0.2 state"), go.inputs["ID Value"])
    value_barrier(g, b)
    finish(g, go, b)


def glitch_blocks():
    g, gi, go, b = start("ZZZ Glitch Blocks")
    sock(g, "Block Map", IN, CL)
    sock(g, "Tiling", IN, V, (1.0, 1.0, 0.0))
    sock(g, "Offset", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Speed", IN, V, (0.0, 0.0, 0.0))
    for n in "ABCD":
        sock(g, "Color " + n, IN, C, (0.0, 0.0, 0.0))
    sock(g, "Color", OUT, C)
    G = gi.outputs
    b.new_frame("Screen UV", rows=8, color=(0.15, 0.2, 0.25))
    win = b.new("ShaderNodeTexCoord").outputs["Window"]
    s = b.v("MULTIPLY_ADD", win, (2.0, 2.0, 0.0), (-1.0, -1.0, 0.0), label="(screen - .5) x 2")
    rx, ry, ax, ay = (b.attr("render." + n, "VIEW_LAYER", n).outputs["Fac"]
                      for n in ("resolution_x", "resolution_y", "pixel_aspect_x", "pixel_aspect_y"))
    asp = b.m("DIVIDE", b.m("MULTIPLY", rx, ax), b.m("MAXIMUM", b.m("MULTIPLY", ry, ay), 1.0), label="width / height")
    s = b.v("MULTIPLY", s, b.xyz(asp, 1.0, 0.0), label="x aspect")
    uv = b.v("MULTIPLY_ADD", s, G["Tiling"], b.v("ADD", G["Offset"], (0.5, 0.5, 0.0)), label="x ST + .5")
    t = b.m("FRACT", fx_time(b), label="frac(t)")
    uv = b.v("MULTIPLY_ADD", G["Speed"], b.xyz(t, t, 0.0), uv, label="+ frac(t) x speed")
    b.new_frame("Block Colours", rows=8, color=(0.22, 0.15, 0.2))
    m, _, _ = b.sep(b.evaluate(G["Block Map"], [("UV", "VECTOR", uv)], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Block mask")["Color"])
    c = b.mixc(b.sat(b.m("MULTIPLY", m, 4.0)), G["Color A"], G["Color B"], "A to B")
    c = b.mixc(b.sat(b.m("MULTIPLY_ADD", m, 4.0, -1.6)), c, G["Color C"], "to C")
    c = b.mixc(b.sat(b.m("MULTIPLY_ADD", m, 4.0, -2.8)), c, G["Color D"], "to D")
    g.links.new(c, go.inputs["Color"])
    value_barrier(g, b)
    finish(g, go, b)


def transition():
    g, gi, go, b = start("ZZZ Transition")
    sock(g, "Transition Map", IN, CL)
    sock(g, "Noise Map", IN, CL)
    sock(g, "UV2", IN, BO, False)
    sock(g, "Map Tiling", IN, V, (1.0, 1.0, 0.0))
    sock(g, "Map Offset", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Noise Tiling", IN, V, (1.0, 1.0, 0.0))
    sock(g, "Noise Offset", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Width", IN, F, 0.0)
    sock(g, "Completion", IN, F, 0.0, lo=0.0, hi=1.0)
    sock(g, "Keep", OUT, F)
    sock(g, "Edge", OUT, F)
    G = gi.outputs
    b.new_frame("Dissolve Noise", rows=8, color=(0.15, 0.2, 0.25))
    uv = b.switch("VECTOR", G["UV2"], b.new("ShaderNodeUVMap", uv_map="UV0").outputs["UV"],
                  b.new("ShaderNodeUVMap", uv_map="UV2").outputs["UV"], "UV0 or UV2")
    tm = b.evaluate(G["Transition Map"], [("UV", "VECTOR", b.v("MULTIPLY_ADD", uv, G["Map Tiling"], G["Map Offset"]))],
                    [("Color", "RGBA"), ("Alpha", "FLOAT")], "Transition map")
    nm = b.evaluate(G["Noise Map"], [("UV", "VECTOR", b.v("MULTIPLY_ADD", uv, G["Noise Tiling"], G["Noise Offset"]))],
                    [("Color", "RGBA"), ("Alpha", "FLOAT")], "Noise map")
    tr, _, _ = b.sep(tm["Color"])
    nr, _, _ = b.sep(nm["Color"])
    b.new_frame("Cut", rows=6, color=(0.22, 0.15, 0.2))
    thr = b.m("SUBTRACT", b.m("MULTIPLY", G["Completion"], b.m("ADD", G["Width"], 1.0)), G["Width"], label="threshold")
    v = b.m("SUBTRACT", b.m("MULTIPLY", tr, nr), thr, label="noise - threshold")
    g.links.new(b.m("GREATER_THAN", v, 0.000999, label="kept (v >= .001)"), go.inputs["Keep"])
    g.links.new(b.m("LESS_THAN", v, G["Width"], label="edge (v < width)"), go.inputs["Edge"])
    value_barrier(g, b)
    finish(g, go, b)


def glitch():
    g, gi, go, b = start("ZZZ Glitch")
    sock(g, "Block Map", IN, CL)
    sock(g, "Transition Map", IN, CL)
    sock(g, "Noise Map", IN, CL)
    sock(g, "Glitch", IN, BO, True)
    for n, d in (("Block Tiling", (1.0, 1.0, 0.0)), ("Block Offset", (0.0, 0.0, 0.0)), ("Block Speed", (0.0, 0.0, 0.0))):
        sock(g, n, IN, V, d)
    for n in "ABCD":
        sock(g, "Color " + n, IN, C, (0.0, 0.0, 0.0))
    sock(g, "Override Color", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Override", IN, F, 0.0, lo=0.0, hi=1.0)
    pt = g.interface.new_panel("Transition (dissolve)", default_closed=True)
    sock(g, "Transition", IN, BO, False, parent=pt)
    sock(g, "Transition UV2", IN, BO, False, parent=pt)
    for n, d in (("Transition Tiling", (1.0, 1.0, 0.0)), ("Transition Offset", (0.0, 0.0, 0.0)),
                 ("Noise Tiling", (1.0, 1.0, 0.0)), ("Noise Offset", (0.0, 0.0, 0.0))):
        sock(g, n, IN, V, d, parent=pt)
    sock(g, "Transition Width", IN, F, 0.0, parent=pt)
    sock(g, "Transition Completion", IN, F, 0.0, parent=pt, lo=0.0, hi=1.0)
    sock(g, "Transition Color", IN, C, (1.0, 1.0, 1.0), parent=pt)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("Glitch", rows=3, color=(0.22, 0.15, 0.2))
    gb = b.group("ZZZ Glitch Blocks", Block__Map=G["Block Map"], Tiling=G["Block Tiling"], Offset=G["Block Offset"],
                 Speed=G["Block Speed"], Color__A=G["Color A"], Color__B=G["Color B"], Color__C=G["Color C"], Color__D=G["Color D"])
    ov = b.v("SCALE", G["Override Color"], scale=G["Override"], label="override colour")
    col = b.switch("RGBA", G["Glitch"], ov, gb.outputs["Color"], "Glitch")
    b.new_frame("Transition", rows=3, color=(0.15, 0.2, 0.25))
    tg = b.group("ZZZ Transition", Transition__Map=G["Transition Map"], Noise__Map=G["Noise Map"], UV2=G["Transition UV2"],
                 Map__Tiling=G["Transition Tiling"], Map__Offset=G["Transition Offset"], Noise__Tiling=G["Noise Tiling"],
                 Noise__Offset=G["Noise Offset"], Width=G["Transition Width"], Completion=G["Transition Completion"])
    edge = b.switch("FLOAT", G["Transition"], 0.0, tg.outputs["Edge"], "edge on")
    keep = b.switch("FLOAT", G["Transition"], 1.0, tg.outputs["Keep"], "cut on")
    col = b.mixc(edge, col, G["Transition Color"], "edge colour")
    b.new_frame("Output", rows=4, color=(0.25, 0.25, 0.12))
    em = b.new("ShaderNodeEmission")
    b.put(em.inputs["Color"], col)
    tr = b.new("ShaderNodeBsdfTransparent")
    mx = b.new("ShaderNodeMixShader")
    b.put(mx.inputs[0], keep)
    g.links.new(tr.outputs[0], mx.inputs[1])
    g.links.new(em.outputs[0], mx.inputs[2])
    g.links.new(mx.outputs[0], go.inputs["Shader"])
    value_barrier(g, b)
    finish(g, go, b)


def rot2(b, uv, ang, label):
    c, s = b.m("COSINE", ang), b.m("SINE", ang)
    x, y, _ = b.sepxyz(b.v("SUBTRACT", uv, (0.5, 0.5, 0.0)))
    rx = b.m("SUBTRACT", b.m("MULTIPLY", x, c), b.m("MULTIPLY", y, s))
    ry = b.m("ADD", b.m("MULTIPLY", x, s), b.m("MULTIPLY", y, c))
    return b.v("ADD", b.xyz(rx, ry, 0.0), (0.5, 0.5, 0.0), label=label)


def head_rings():
    g, gi, go, b = start("ZZZ Head Rings")
    sock(g, "Ring Map", IN, CL)
    sock(g, "Flow Map", IN, CL)
    sock(g, "UV", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Time", IN, F, 0.0)
    sock(g, "Noise Tiling", IN, V, (1.0, 1.0, 0.0))
    sock(g, "Noise Speed", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Ring Scale", IN, F, 1.0)
    sock(g, "Ring 1 Distort", IN, F, 0.0)
    sock(g, "Ring 2 Distort", IN, F, 0.0)
    sock(g, "Ring 1 Spin", IN, F, 0.0)
    sock(g, "Ring 2 Spin", IN, F, 0.0)
    sock(g, "Ring 1", OUT, F)
    sock(g, "Ring 2", OUT, F)
    G = gi.outputs
    t = G["Time"]
    b.new_frame("Distortion", rows=8, color=(0.15, 0.2, 0.25))
    sp = b.v("FRACTION", b.v("SCALE", G["Noise Speed"], scale=t), label="frac(t x speed)")
    nz = b.evaluate(G["Flow Map"], [("UV", "VECTOR", b.v("MULTIPLY_ADD", G["UV"], G["Noise Tiling"], sp))],
                    [("Color", "RGBA"), ("Alpha", "FLOAT")], "Flow noise")
    f = b.v("SUBTRACT", b.v("MULTIPLY", nz["Color"], (1.0, 1.0, 0.0)), (0.5, 0.5, 0.0), label="noise.xy - .5")
    base = b.v("MULTIPLY_ADD", b.v("SUBTRACT", G["UV"], (0.5, 0.5, 0.0)), b.xyz(G["Ring Scale"], G["Ring Scale"], 0.0),
               (0.5, 0.5, 0.0), label="scaled ring UV")
    b.new_frame("Rings", rows=8, color=(0.22, 0.15, 0.2))
    outs = []
    for i in (1, 2):
        a = b.v("MULTIPLY_ADD", f, b.xyz(G["Ring %d Distort" % i], G["Ring %d Distort" % i], 0.0), base)
        a = rot2(b, a, b.m("MULTIPLY", t, G["Ring %d Spin" % i]), "ring %d UV" % i)
        rc = b.evaluate(G["Ring Map"], [("UV", "VECTOR", a)], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Ring %d" % i)["Color"]
        r, gg, _ = b.sep(rc)
        outs.append(r if i == 1 else gg)
    g.links.new(outs[0], go.inputs["Ring 1"])
    g.links.new(outs[1], go.inputs["Ring 2"])
    value_barrier(g, b)
    finish(g, go, b)


def head_flow():
    g, gi, go, b = start("ZZZ Head Flow")
    sock(g, "Flow Map", IN, CL)
    sock(g, "Flow Light", IN, CL)
    sock(g, "UV", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Time", IN, F, 0.0)
    sock(g, "Scale Point", IN, V, (0.5, 0.5, 0.0))
    sock(g, "Scale UV", IN, F, 1.0)
    sock(g, "Size", IN, F, 1.0)
    sock(g, "Flow Strength", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Flow Speed", IN, F, 0.0)
    sock(g, "Light Tiling", IN, V, (1.0, 1.0, 0.0))
    sock(g, "Light Offset", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Flow", OUT, C)
    sock(g, "Base", OUT, C)
    G = gi.outputs
    b.new_frame("Flow UV", rows=8, color=(0.15, 0.2, 0.25))
    p = b.v("MULTIPLY_ADD", b.v("SUBTRACT", G["UV"], G["Scale Point"]), b.xyz(G["Scale UV"], G["Scale UV"], 0.0),
            G["Scale Point"], label="scaled around point")
    fm = b.evaluate(G["Flow Map"], [("UV", "VECTOR", p)], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Flow map")["Color"]
    fl = b.v("MULTIPLY", b.v("MULTIPLY", fm, (1.0, 1.0, 0.0)), G["Flow Strength"], label="flow x strength")
    q = b.v("DIVIDE", p, b.xyz(G["Size"], G["Size"], 1.0), label="uv / size")
    ft = b.m("MULTIPLY", G["Time"], G["Flow Speed"])
    p0 = b.m("FRACT", b.m("ADD", ft, 0.5), label="phase A")
    p1 = b.m("FRACT", ft, label="phase B")
    b.new_frame("Two Phases", rows=8, color=(0.22, 0.15, 0.2))
    la = b.evaluate(G["Flow Light"], [("UV", "VECTOR", b.v("MULTIPLY_ADD", fl, b.xyz(p0, p0, 0.0), q))],
                    [("Color", "RGBA"), ("Alpha", "FLOAT")], "Light A")["Color"]
    lb = b.evaluate(G["Flow Light"], [("UV", "VECTOR", b.v("MULTIPLY_ADD", fl, b.xyz(p1, p1, 0.0), q))],
                    [("Color", "RGBA"), ("Alpha", "FLOAT")], "Light B")["Color"]
    w = b.m("MULTIPLY", b.m("ABSOLUTE", b.m("SUBTRACT", p1, 0.5)), 2.0, label="|B - .5| x 2")
    g.links.new(b.mixc(w, lb, la, "blend phases"), go.inputs["Flow"])
    lt = b.evaluate(G["Flow Light"], [("UV", "VECTOR", b.v("MULTIPLY_ADD", G["UV"], G["Light Tiling"], G["Light Offset"]))],
                    [("Color", "RGBA"), ("Alpha", "FLOAT")], "Light base")["Color"]
    g.links.new(lt, go.inputs["Base"])
    value_barrier(g, b)
    finish(g, go, b)


def head_sphere(b, G):
    d = b.v("SUBTRACT", G["UV"], (0.5, 0.5, 0.0), label="uv - .5")
    dd = b.v("DOT_PRODUCT", d, d)
    qs = b.m("MULTIPLY", b.m("MULTIPLY", dd, dd), G["Sphere Scale"], label="dot(d,d)^2 x sphere scale")
    return d, qs


def band(b, x, lo, hi, label):
    return smooth01(b, b.m("DIVIDE", b.m("SUBTRACT", x, lo), b.m("SUBTRACT", hi, lo)), label)


def head_bulge(b, G, d, qs):
    s = band(b, qs, G["Sphere Min"], G["Sphere Max"], "sphere bulge")
    return b.v("MULTIPLY_ADD", d, b.xyz(s, s, s), G["UV"], label="uv + d x bulge")


def head_elem_socks(g, maps):
    for n in maps:
        sock(g, n, IN, CL)
    sock(g, "Color", IN, C, (0.0, 0.0, 0.0))
    sock(g, "UV", IN, V, (0.0, 0.0, 0.0))
    for n, d in (("Sphere Scale", 100.0), ("Sphere Min", 1.06), ("Sphere Max", 3.39)):
        sock(g, n, IN, F, d)


def head_ice():
    g, gi, go, b = start("ZZZ Head Ice")
    head_elem_socks(g, ("Ice Normal", "Ice Map"))
    sock(g, "Main Color", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Normal Scale", IN, F, 0.0)
    sock(g, "Outline Min", IN, F, 3.3)
    sock(g, "Outline Max", IN, F, 5.7)
    sock(g, "Color", OUT, C)
    G = gi.outputs
    b.new_frame("Sphere UV", rows=8, color=(0.15, 0.2, 0.25))
    d, qs = head_sphere(b, G)
    uv = head_bulge(b, G, d, qs)
    b.new_frame("Ice Normal", rows=8, color=(0.2, 0.22, 0.25))
    nm = b.evaluate(G["Ice Normal"], [("UV", "VECTOR", uv)], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Ice normal")
    nr, ng, _ = b.sep(nm["Color"])
    nxy = b.v("MULTIPLY_ADD", b.xyz(b.m("MULTIPLY", nr, nm["Alpha"]), ng, 0.0), (2.0, 2.0, 0.0), (-1.0, -1.0, 0.0),
              label="normal xy (R x A, G) x 2 - 1")
    uv2 = b.v("MULTIPLY_ADD", nxy, b.xyz(G["Normal Scale"], G["Normal Scale"], 0.0), uv, label="uv + normal x scale")
    b.new_frame("Ice", rows=8, color=(0.18, 0.22, 0.28))
    tex = b.evaluate(G["Ice Map"], [("UV", "VECTOR", uv2)], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Ice map")["Color"]
    o = band(b, qs, G["Outline Min"], G["Outline Max"], "ice outline")
    ice = b.v("MULTIPLY_ADD", b.v("SCALE", G["Main Color"], scale=2.0), tex, b.xyz(o, o, o), label="2 x main x tex + outline")
    g.links.new(b.mixc(0.6, G["Color"], ice, "60% ice"), go.inputs["Color"])
    finish(g, go, b)


def head_fire():
    g, gi, go, b = start("ZZZ Head Fire")
    head_elem_socks(g, ("Fire Noise", "Fire Hit"))
    sock(g, "Time", IN, F, 0.0)
    sock(g, "Fire Color", IN, C, (0.92, 0.8, 1.0))
    sock(g, "Hit Color", IN, C, (17.15, 17.15, 17.15))
    sock(g, "Hit Speed", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Noise Speed", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Fire Smoothstep", IN, F, 0.687)
    sock(g, "Outline Min", IN, F, 2.4)
    sock(g, "Outline Max", IN, F, 13.4)
    sock(g, "Color", OUT, C)
    G = gi.outputs
    t = G["Time"]
    b.new_frame("Sphere UV", rows=8, color=(0.15, 0.2, 0.25))
    d, qs = head_sphere(b, G)
    uv = G["UV"]
    b.new_frame("Hit", rows=10, color=(0.28, 0.16, 0.12))
    pulse = b.m("MULTIPLY_ADD", b.m("ADD", b.m("SINE", b.m("MULTIPLY", t, 6.0)), 1.0), 0.25, 0.3, label="(1 + sin 6t) x .25 + .3")
    h1 = b.evaluate(G["Fire Hit"], [("UV", "VECTOR", rot2(b, uv, b.m("MULTIPLY", t, 0.005), "hit UV turning"))],
                    [("Color", "RGBA"), ("Alpha", "FLOAT")], "Hit A")["Color"]
    hs = b.v("FRACTION", b.v("SCALE", G["Hit Speed"], scale=t), label="frac(hit speed x t)")
    h2 = b.evaluate(G["Fire Hit"], [("UV", "VECTOR", b.v("ADD", hs, uv))], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Hit B")["Color"]
    hit = b.m("MULTIPLY", b.m("MULTIPLY", b.sep(h1)[0], b.sep(h2)[0]), pulse, label="hit A x hit B x pulse")
    b.new_frame("Fire", rows=10, color=(0.3, 0.18, 0.1))
    ns = b.v("FRACTION", b.v("SCALE", G["Noise Speed"], scale=t), label="frac(noise speed x t)")
    nz = b.evaluate(G["Fire Noise"], [("UV", "VECTOR", b.v("ADD", ns, head_bulge(b, G, d, qs)))],
                    [("Color", "RGBA"), ("Alpha", "FLOAT")], "Fire noise")["Color"]
    f = smooth01(b, b.m("DIVIDE", b.m("ADD", b.sep(nz)[0], 0.06), G["Fire Smoothstep"]), "fire shape")
    o = band(b, qs, G["Outline Min"], G["Outline Max"], "fire outline")
    fo = b.m("MULTIPLY", f, o)
    fire = b.v("MULTIPLY_ADD", G["Fire Color"], b.xyz(fo, fo, fo), b.v("SCALE", G["Hit Color"], scale=hit), label="fire + hit")
    g.links.new(b.mixc(0.8, G["Color"], fire, "80% fire"), go.inputs["Color"])
    finish(g, go, b)


def flip_uv(b, uv, cols, rows, phase, label):
    n = b.m("MULTIPLY", cols, rows)
    f = b.m("FRACT", b.m("DIVIDE", phase, n), label="frame phase")
    fx = b.m("DIVIDE", b.m("FLOOR", b.m("MULTIPLY", f, n)), cols)
    fy = b.m("DIVIDE", b.m("FLOOR", b.m("MULTIPLY", b.m("SUBTRACT", 1.0, f), rows)), rows)
    return b.v("ADD", b.v("DIVIDE", uv, b.xyz(cols, rows, 1.0)), b.xyz(fx, fy, 0.0), label=label)


def head_electric():
    g, gi, go, b = start("ZZZ Head Electric")
    head_elem_socks(g, ("Electric Map", "Line Mask"))
    sock(g, "Time", IN, F, 0.0)
    sock(g, "Electric Color", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Line Color", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Line Grid", IN, V, (8.0, 2.0, 0.0))
    sock(g, "Electric Grid", IN, V, (3.0, 3.0, 0.0))
    sock(g, "Line Flip Speed", IN, F, 50.0)
    sock(g, "Electric Speed", IN, F, 20.0)
    sock(g, "Outline Min", IN, F, 2.36)
    sock(g, "Outline Max", IN, F, 9.19)
    sock(g, "Color", OUT, C)
    G = gi.outputs
    t = G["Time"]
    b.new_frame("Sphere UV", rows=8, color=(0.15, 0.2, 0.25))
    d, qs = head_sphere(b, G)
    uv = G["UV"]
    b.new_frame("Lines", rows=12, color=(0.15, 0.18, 0.3))
    lc, lr, _ = b.sepxyz(G["Line Grid"])
    ua = flip_uv(b, uv, lc, lr, b.m("MULTIPLY", t, t), "line flipbook A (t x t)")
    lb_c, lb_r = b.m("ADD", lc, 1.0), b.m("ADD", lr, 1.0)
    ub = flip_uv(b, uv, lb_c, lb_r, b.m("MULTIPLY", t, b.m("ADD", G["Line Flip Speed"], 2.0)), "line flipbook B")
    la = b.evaluate(G["Line Mask"], [("UV", "VECTOR", ua)], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Line A")["Color"]
    lb = b.evaluate(G["Line Mask"], [("UV", "VECTOR", ub)], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Line B")["Color"]
    o = band(b, qs, G["Outline Min"], G["Outline Max"], "electric outline")
    line = b.v("MULTIPLY", b.v("MULTIPLY", b.v("SCALE", G["Line Color"], scale=o), la), lb, label="line colour x A x B")
    b.new_frame("Electric", rows=10, color=(0.12, 0.2, 0.32))
    ec, er, _ = b.sepxyz(G["Electric Grid"])
    ue = flip_uv(b, head_bulge(b, G, d, qs), ec, er, b.m("MULTIPLY", t, G["Electric Speed"]), "electric flipbook")
    em = b.evaluate(G["Electric Map"], [("UV", "VECTOR", ue)], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Electric")["Color"]
    el = b.v("MULTIPLY_ADD", G["Electric Color"], em, line, label="electric + lines")
    g.links.new(b.v("ADD", G["Color"], el, label="add electric"), go.inputs["Color"])
    finish(g, go, b)


def energy_head():
    g, gi, go, b = start("ZZZ Energy Head")
    for n in ("Ring Map", "Flow Map", "Flow Light", "Mask Map"):
        sock(g, n, IN, CL)
    sock(g, "UV4", IN, BO, False)
    sock(g, "Ring Color 1", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Ring Color 2", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Flow Color", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Fresnel Color", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Fresnel Power", IN, F, 1.0)
    sock(g, "Fresnel Intensity", IN, F, 1.0)
    sock(g, "Decolorize", IN, F, 1.0)
    sock(g, "Contrast", IN, F, 1.0)
    pr = g.interface.new_panel("Rings", default_closed=True)
    sock(g, "Noise Tiling", IN, V, (1.0, 1.0, 0.0), parent=pr)
    sock(g, "Noise Speed", IN, V, (0.0, 0.0, 0.0), parent=pr)
    for n, d in (("Ring Scale", 1.0), ("Ring 1 Distort", 0.0), ("Ring 2 Distort", 0.0), ("Ring 1 Spin", 0.0), ("Ring 2 Spin", 0.0)):
        sock(g, n, IN, F, d, parent=pr)
    ps = g.interface.new_panel("Second stage (pulsing inner bands)", default_closed=True)
    sock(g, "Second Stage", IN, BO, False, parent=ps)
    sock(g, "Inner Color 1", IN, C, (0.0, 0.0, 0.0), parent=ps)
    sock(g, "Inner Color 2", IN, C, (0.0, 0.0, 0.0), parent=ps)
    sock(g, "Inner Scale", IN, F, 1.0, parent=ps)
    sock(g, "Inner Speed", IN, F, 0.0, parent=ps)
    pf = g.interface.new_panel("Flow", default_closed=True)
    sock(g, "Scale Point", IN, V, (0.5, 0.5, 0.0), parent=pf)
    for n, d in (("Scale UV", 1.0), ("Size", 1.0), ("Flow Speed", 0.0)):
        sock(g, n, IN, F, d, parent=pf)
    sock(g, "Flow Strength", IN, V, (0.0, 0.0, 0.0), parent=pf)
    for n, d in (("Light Tiling", (1.0, 1.0, 0.0)), ("Light Offset", (0.0, 0.0, 0.0)), ("Mask Tiling", (1.0, 1.0, 0.0)),
                 ("Mask Offset", (0.0, 0.0, 0.0))):
        sock(g, n, IN, V, d, parent=pf)
    pe = g.interface.new_panel("Elements (ice, fire, electric)", default_closed=True)
    for n, d in (("Sphere Scale", 100.0), ("Sphere Min", 1.06), ("Sphere Max", 3.39)):
        sock(g, n, IN, F, d, parent=pe)
    for n in ("Ice", "Fire", "Electric"):
        sock(g, n, IN, BO, False, parent=pe)
    for n in ("Ice Normal", "Ice Map", "Fire Noise", "Fire Hit", "Electric Map", "Line Mask"):
        sock(g, n, IN, CL, parent=pe)
    sock(g, "Ice Color", IN, C, (1.0, 1.0, 1.0), parent=pe)
    for n, d in (("Ice Normal Scale", 0.0), ("Ice Outline Min", 3.3), ("Ice Outline Max", 5.7)):
        sock(g, n, IN, F, d, parent=pe)
    sock(g, "Fire Color", IN, C, (0.92, 0.8, 1.0), parent=pe)
    sock(g, "Hit Color", IN, C, (17.15, 17.15, 17.15), parent=pe)
    sock(g, "Hit Speed", IN, V, (0.0, 0.0, 0.0), parent=pe)
    sock(g, "Fire Noise Speed", IN, V, (0.0, 0.0, 0.0), parent=pe)
    for n, d in (("Fire Smoothstep", 0.687), ("Fire Outline Min", 2.4), ("Fire Outline Max", 13.4)):
        sock(g, n, IN, F, d, parent=pe)
    sock(g, "Electric Color", IN, C, (1.0, 1.0, 1.0), parent=pe)
    sock(g, "Line Color", IN, C, (1.0, 1.0, 1.0), parent=pe)
    sock(g, "Line Grid", IN, V, (8.0, 2.0, 0.0), parent=pe)
    sock(g, "Electric Grid", IN, V, (3.0, 3.0, 0.0), parent=pe)
    for n, d in (("Line Flip Speed", 50.0), ("Electric Speed", 20.0), ("Electric Outline Min", 2.36),
                 ("Electric Outline Max", 9.19)):
        sock(g, n, IN, F, d, parent=pe)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("UV and Time", rows=6, color=(0.2, 0.22, 0.12))
    t = fx_time(b)
    uv0 = b.new("ShaderNodeUVMap", uv_map="UV0").outputs["UV"]
    uvr = b.switch("VECTOR", G["UV4"], b.new("ShaderNodeUVMap", uv_map="UV1").outputs["UV"],
                   b.new("ShaderNodeUVMap", uv_map="UV3").outputs["UV"], "ring UV1 or UV3")
    b.new_frame("Rings", rows=3, color=(0.22, 0.15, 0.2))
    rg = b.group("ZZZ Head Rings", Ring__Map=G["Ring Map"], Flow__Map=G["Flow Map"], UV=uvr, Time=t,
                 Noise__Tiling=G["Noise Tiling"], Noise__Speed=G["Noise Speed"], Ring__Scale=G["Ring Scale"],
                 Ring__1__Distort=G["Ring 1 Distort"], Ring__2__Distort=G["Ring 2 Distort"],
                 Ring__1__Spin=G["Ring 1 Spin"], Ring__2__Spin=G["Ring 2 Spin"])
    b.new_frame("Flow", rows=3, color=(0.15, 0.2, 0.25))
    fg = b.group("ZZZ Head Flow", Flow__Map=G["Flow Map"], Flow__Light=G["Flow Light"], UV=uv0, Time=t,
                 Scale__Point=G["Scale Point"], Scale__UV=G["Scale UV"], Size=G["Size"], Flow__Strength=G["Flow Strength"],
                 Flow__Speed=G["Flow Speed"], Light__Tiling=G["Light Tiling"], Light__Offset=G["Light Offset"])
    b.new_frame("Mask", rows=6, color=(0.25, 0.2, 0.15))
    mk = b.evaluate(G["Mask Map"], [("UV", "VECTOR", b.v("MULTIPLY_ADD", uv0, G["Mask Tiling"], G["Mask Offset"]))],
                    [("Color", "RGBA"), ("Alpha", "FLOAT")], "Mask")["Color"]
    mr, mg, _ = b.sep(mk)
    fres = b.m("MULTIPLY", b.m("POWER", b.m("MAXIMUM", mr, 1e-6), G["Fresnel Power"]), G["Fresnel Intensity"], label="mask R ^ power")
    r1, r2 = rg.outputs["Ring 1"], rg.outputs["Ring 2"]
    a = b.sat(b.m("ADD", b.m("ADD", mg, r2), r1))
    b.new_frame("Combine", rows=8, color=(0.25, 0.25, 0.12))
    fc = b.v("MULTIPLY", G["Flow Color"], fg.outputs["Flow"], label="flow colour")
    mix = b.v("MULTIPLY_ADD", b.v("SUBTRACT", fc, fg.outputs["Base"]), (0.5, 0.5, 0.5), fg.outputs["Base"], label="half to base")
    col = b.v("MULTIPLY_ADD", b.v("SCALE", G["Fresnel Color"], scale=fres), mix, b.v("SCALE", fc, scale=fres))
    ring = b.v("ADD", b.v("SCALE", G["Ring Color 1"], scale=r1), b.v("SCALE", G["Ring Color 2"], scale=r2), label="ring colours")
    b.new_frame("Second Stage", rows=10, color=(0.22, 0.15, 0.2))
    sp_x, sp_y, _ = b.sepxyz(G["Scale Point"])
    spv = b.xyz(sp_x, sp_y, 0.0)
    su = b.v("MULTIPLY_ADD", b.v("SUBTRACT", uvr, spv), b.xyz(G["Scale UV"], G["Scale UV"], 0.0), spv, label="ring UV scaled")
    q = b.v("SCALE", b.v("SUBTRACT", su, (0.5, 0.5, 0.0)), scale=G["Inner Scale"], label="(uv - .5) x scale")
    d = b.m("SUBTRACT", 1.0, b.v("LENGTH", q), label="1 - distance")
    sn = b.m("SINE", b.m("MULTIPLY", G["Inner Speed"], t), label="sin(speed t)")
    ga = b.m("GREATER_THAN", d, b.m("MULTIPLY_ADD", sn, 0.14, 0.65 - 1e-6))
    gb = b.m("GREATER_THAN", d, b.m("MULTIPLY_ADD", sn, 0.13, 0.60 - 1e-6))
    gc = b.m("GREATER_THAN", d, b.m("MULTIPLY_ADD", sn, -0.06, 0.70 - 1e-6))
    ix = b.m("SUBTRACT", ga, gc, label="band 1")
    iy = b.m("SUBTRACT", gb, gc, label="band 2")
    inner = b.v("ADD", b.v("SCALE", G["Inner Color 1"], scale=ix), b.v("SCALE", G["Inner Color 2"], scale=iy), label="inner colours")
    keep = b.sat(b.m("SUBTRACT", 1.0, b.m("ADD", ix, iy)))
    col = b.switch("RGBA", G["Second Stage"], col, b.v("MULTIPLY_ADD", col, b.xyz(keep, keep, keep), inner), "Second Stage")
    col = b.v("ADD", col, ring)
    sph = dict(UV=su, Sphere__Scale=G["Sphere Scale"], Sphere__Min=G["Sphere Min"], Sphere__Max=G["Sphere Max"])
    b.new_frame("Ice", rows=3, color=(0.18, 0.22, 0.28))
    ice = b.group("ZZZ Head Ice", Color=col, Ice__Normal=G["Ice Normal"], Ice__Map=G["Ice Map"], Main__Color=G["Ice Color"],
                  Normal__Scale=G["Ice Normal Scale"], Outline__Min=G["Ice Outline Min"], Outline__Max=G["Ice Outline Max"], **sph)
    col = b.switch("RGBA", G["Ice"], col, ice.outputs["Color"], "Ice")
    b.new_frame("Fire", rows=3, color=(0.3, 0.18, 0.1))
    fire = b.group("ZZZ Head Fire", Color=col, Fire__Noise=G["Fire Noise"], Fire__Hit=G["Fire Hit"], Time=t,
                   Fire__Color=G["Fire Color"], Hit__Color=G["Hit Color"], Hit__Speed=G["Hit Speed"],
                   Noise__Speed=G["Fire Noise Speed"], Fire__Smoothstep=G["Fire Smoothstep"],
                   Outline__Min=G["Fire Outline Min"], Outline__Max=G["Fire Outline Max"], **sph)
    col = b.switch("RGBA", G["Fire"], col, fire.outputs["Color"], "Fire")
    b.new_frame("Electric", rows=3, color=(0.12, 0.2, 0.32))
    elec = b.group("ZZZ Head Electric", Color=col, Electric__Map=G["Electric Map"], Line__Mask=G["Line Mask"], Time=t,
                   Electric__Color=G["Electric Color"], Line__Color=G["Line Color"], Line__Grid=G["Line Grid"],
                   Electric__Grid=G["Electric Grid"], Line__Flip__Speed=G["Line Flip Speed"],
                   Electric__Speed=G["Electric Speed"], Outline__Min=G["Electric Outline Min"],
                   Outline__Max=G["Electric Outline Max"], **sph)
    col = b.switch("RGBA", G["Electric"], col, elec.outputs["Color"], "Electric")
    gr = b.group("ZZZ Energy Grade", "grade", Color=col, Decolorize=G["Decolorize"], Contrast=G["Contrast"]).outputs["Color"]
    gr = b.v("MINIMUM", gr, (1.0, 1.0, 1.0), label="saturate")
    b.new_frame("Output", rows=5, color=(0.12, 0.2, 0.2))
    cov = b.m("MULTIPLY", b.m("MULTIPLY", a, a), a, label="dither a^2 x blend a")
    em = b.new("ShaderNodeEmission")
    b.put(em.inputs["Color"], gr)
    tr = b.new("ShaderNodeBsdfTransparent")
    mx = b.new("ShaderNodeMixShader")
    b.put(mx.inputs[0], cov)
    g.links.new(tr.outputs[0], mx.inputs[1])
    g.links.new(em.outputs[0], mx.inputs[2])
    g.links.new(mx.outputs[0], go.inputs["Shader"])
    value_barrier(g, b)
    finish(g, go, b)


FX_TEX = ("Main", "Mask", "Dissolve", "Distortion", "Distortion 2", "Ramp")


def fx_uv():
    g, gi, go, b = start("ZZZ FX UV")
    sock(g, "Source", IN, I, 0)
    for n in ("Rotate", "Flip X", "Flip Y", "Scroll", "Clamp U", "Clamp V"):
        sock(g, n, IN, BO, False)
    sock(g, "Tiling", IN, V, (1.0, 1.0, 0.0))
    sock(g, "Offset", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Speed", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Time", IN, F, 0.0)
    sock(g, "UV", OUT, V)
    G = gi.outputs
    b.new_frame("Source", rows=5, color=(0.15, 0.2, 0.25))
    uvs = [b.new("ShaderNodeUVMap", uv_map="UV%d" % i).outputs["UV"] for i in range(3)]
    u, v, _ = b.sepxyz(b.index_switch("VECTOR", G["Source"], uvs, "UV0 / UV1 / UV2"))
    b.new_frame("Rotate Flip", rows=9, color=(0.22, 0.15, 0.2))
    a = b.switch("FLOAT", G["Rotate"], u, v, "rot: v")
    bb = b.switch("FLOAT", G["Rotate"], v, b.m("SUBTRACT", 1.0, u), "rot: 1 - u")
    ax = b.switch("FLOAT", G["Flip X"], a, b.m("SUBTRACT", 1.0, a), "flip x")
    by = b.switch("FLOAT", G["Flip Y"], bb, b.m("SUBTRACT", 1.0, bb), "flip y")
    rr = b.switch("FLOAT", G["Rotate"], 0.0, 1.0, "R")
    zx = b.switch("FLOAT", G["Flip X"], 0.0, 1.0, "x pivot")
    wy = b.switch("FLOAT", G["Flip Y"], rr, b.m("SUBTRACT", 1.0, rr), "y pivot")
    piv = b.xyz(zx, wy, 0.0)
    uv = b.v("ADD", b.v("MULTIPLY_ADD", b.v("SUBTRACT", b.xyz(ax, by, 0.0), piv), G["Tiling"], G["Offset"]), piv, label="(uv - p) ST + p")
    b.new_frame("Scroll Clamp", rows=8, color=(0.25, 0.25, 0.12))
    sc = b.v("FRACTION", b.v("SCALE", G["Speed"], scale=G["Time"]), label="frac(t x speed)")
    uv = b.switch("VECTOR", G["Scroll"], uv, b.v("ADD", uv, sc), "scroll")
    cu, cv, _ = b.sepxyz(uv)
    cu = b.switch("FLOAT", G["Clamp U"], cu, b.m("MINIMUM", b.m("MAXIMUM", cu, 0.0), 0.998), "clamp U")
    cv = b.switch("FLOAT", G["Clamp V"], cv, b.m("MINIMUM", b.m("MAXIMUM", cv, 0.0), 0.998), "clamp V")
    g.links.new(b.xyz(cu, cv, 0.0), go.inputs["UV"])
    value_barrier(g, b)
    finish(g, go, b)


def particle_dissolve():
    g, gi, go, b = start("ZZZ Particle Dissolve")
    for n in FX_TEX:
        sock(g, n + " Map", IN, CL)
    pf = g.interface.new_panel("Features")
    for n in ("Use Dissolve", "Use Distortion", "Use Distortion 2", "Use Mask", "Use Ramp", "Additive", "Soft Edge",
              "Alpha As Dissolve", "Dissolve Affects 2Tone", "Ignore Vertex Color", "Ramp Only Alpha", "Ramp Main UV"):
        sock(g, n, IN, BO, False, parent=pf)
    pc = g.interface.new_panel("Colour and alpha")
    sock(g, "Color A", IN, C, (1.0, 1.0, 1.0), parent=pc)
    sock(g, "Color A Alpha", IN, F, 1.0, parent=pc)
    sock(g, "Color B", IN, C, (0.0, 0.0, 0.0), parent=pc)
    sock(g, "Color B Alpha", IN, F, 1.0, parent=pc)
    sock(g, "Two Tone Vertex Alpha", IN, BO, False, parent=pc)
    sock(g, "Ambient", IN, C, (0.0, 0.0, 0.0), parent=pc)
    for n, d in (("Lerp Brightness", 0.0), ("Dissolve Progress", 0.0), ("Soft Range", 0.0), ("Power RGB", 1.0),
                 ("Power Alpha", 1.0), ("Alpha Fade", 1.0)):
        sock(g, n, IN, F, d, parent=pc)
    for n in ("Color Channel", "Alpha Channel", "Ramp Channel", "Dissolve Channel", "Mask Channel", "Mask Distortion Channel",
              "Distortion Channel", "Distortion 2 Channel"):
        sock(g, n, IN, I, 0, parent=pc)
    pd = g.interface.new_panel("Distortion", default_closed=True)
    for n in ("Distortion Strength", "Main Distortion", "Main Distortion 2", "Dissolve Distortion", "Dissolve Distortion 2",
              "Mask Distortion", "Mask Distortion 2", "Mask Affects Distortion"):
        sock(g, n, IN, F, 0.0, parent=pd)
    for t in FX_TEX:
        pt = g.interface.new_panel(t + " UV", default_closed=True)
        sock(g, t + " UV Source", IN, I, 0, parent=pt)
        for n in ("Rotate", "Flip X", "Flip Y", "Clamp U", "Clamp V"):
            sock(g, "%s %s" % (t, n), IN, BO, False, parent=pt)
        sock(g, t + " Tiling", IN, V, (1.0, 1.0, 0.0), parent=pt)
        sock(g, t + " Offset", IN, V, (0.0, 0.0, 0.0), parent=pt)
        if t != "Ramp":
            sock(g, t + " Speed", IN, V, (0.0, 0.0, 0.0), parent=pt)
    sock(g, "Main Scroll", IN, BO, False)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("Texture UVs", rows=6, color=(0.15, 0.2, 0.25), colw=300)
    t = fx_time(b)
    uvs = {}
    for tx in FX_TEX[:5]:
        uvs[tx] = b.group("ZZZ FX UV", tx + " UV", Source=G[tx + " UV Source"], Rotate=G[tx + " Rotate"], Flip__X=G[tx + " Flip X"],
                          Flip__Y=G[tx + " Flip Y"], Clamp__U=G[tx + " Clamp U"], Clamp__V=G[tx + " Clamp V"], Tiling=G[tx + " Tiling"],
                          Offset=G[tx + " Offset"], Speed=G[tx + " Speed"], Time=t,
                          Scroll=G["Main Scroll"] if tx == "Main" else True).outputs["UV"]

    def sample(name, uv, ch, label):
        s = b.evaluate(G[name + " Map"], [("UV", "VECTOR", uv)], [("Color", "RGBA"), ("Alpha", "FLOAT")], label)
        r, gg, bl = b.sep(s["Color"])
        return s, (b.index_switch("FLOAT", ch, [r, gg, bl, s["Alpha"]], label[:14] + " ch") if ch is not None else None)

    b.new_frame("Distortion", rows=10, color=(0.22, 0.15, 0.2), colw=300)
    k2 = b.m("MULTIPLY", G["Distortion Strength"], 2.0, label="2 x strength")
    _, d1 = sample("Distortion", uvs["Distortion"], G["Distortion Channel"], "Distortion")
    d1 = b.switch("FLOAT", G["Use Distortion"], 0.0, b.m("MULTIPLY", b.m("SUBTRACT", d1, 0.498039), k2), "Use Distortion")
    _, d2 = sample("Distortion 2", uvs["Distortion 2"], G["Distortion 2 Channel"], "Distortion 2")
    d2 = b.switch("FLOAT", G["Use Distortion 2"], 0.0, b.m("MULTIPLY", b.m("SUBTRACT", d2, 0.498039), k2), "Use Distortion 2")

    def push(uv, a, c, label):
        return b.v("ADD", uv, b.xyz(b.m("MULTIPLY_ADD", d1, G[a], b.m("MULTIPLY", d2, G[c])),
                                    b.m("MULTIPLY_ADD", d1, G[a], b.m("MULTIPLY", d2, G[c])), 0.0), label=label)

    muv = push(uvs["Mask"], "Mask Distortion", "Mask Distortion 2", "mask UV distorted")
    ms, mk = sample("Mask", muv, G["Mask Channel"], "Mask")
    mr, mg, mb = b.sep(ms["Color"])
    md = b.index_switch("FLOAT", G["Mask Distortion Channel"], [mr, mg, mb, ms["Alpha"]], "mask dist ch")
    mk = b.switch("FLOAT", G["Use Mask"], 1.0, mk, "Use Mask")
    w = b.switch("FLOAT", G["Use Mask"], 1.0, b.m("MULTIPLY_ADD", b.m("SUBTRACT", md, 1.0), G["Mask Affects Distortion"], 1.0), "mask on distortion")
    d1 = b.m("MULTIPLY", d1, w)
    d2 = b.m("MULTIPLY", d2, w)
    b.new_frame("Main and Dissolve", rows=10, color=(0.25, 0.2, 0.15), colw=300)
    mnu = push(uvs["Main"], "Main Distortion", "Main Distortion 2", "main UV distorted")
    dsu = push(uvs["Dissolve"], "Dissolve Distortion", "Dissolve Distortion 2", "dissolve UV distorted")
    mn, _ = sample("Main", mnu, None, "Main")
    mnr, mng, mnb = b.sep(mn["Color"])
    mch = [mnr, mng, mnb, mn["Alpha"]]
    cmask = b.switch("FLOAT", b.m("GREATER_THAN", G["Color Channel"], 3.5), b.index_switch("FLOAT", G["Color Channel"], mch, "colour ch"), 1.0, "rgb mode")
    crgb = b.switch("RGBA", b.m("GREATER_THAN", G["Color Channel"], 3.5), (1.0, 1.0, 1.0, 1.0), mn["Color"], "main rgb")
    ma = b.index_switch("FLOAT", G["Alpha Channel"], mch, "alpha ch")
    _, dv = sample("Dissolve", dsu, G["Dissolve Channel"], "Dissolve")
    dv = b.switch("FLOAT", G["Use Dissolve"], 1.0, dv, "Use Dissolve")
    b.new_frame("Ramp", rows=8, color=(0.2, 0.22, 0.12), colw=300)
    ruv = b.group("ZZZ FX UV", "Ramp UV", Source=0, Rotate=G["Ramp Rotate"], Flip__X=G["Ramp Flip X"], Flip__Y=G["Ramp Flip Y"],
                  Clamp__U=G["Ramp Clamp U"], Clamp__V=G["Ramp Clamp V"], Tiling=G["Ramp Tiling"], Offset=G["Ramp Offset"])
    ruv = b.switch("VECTOR", G["Ramp Main UV"], ruv.outputs["UV"], mnu, "ramp on main UV")
    rs, rch = sample("Ramp", ruv, b.m("MINIMUM", G["Ramp Channel"], 3.0), "Ramp")
    rcol = b.switch("RGBA", b.m("GREATER_THAN", G["Ramp Channel"], 3.5), b.xyz(rch, rch, rch), rs["Color"], "ramp rgb / channel")
    rcol = b.switch("RGBA", G["Ramp Only Alpha"], rcol, (1.0, 1.0, 1.0, 1.0), "only alpha")
    rcol = b.switch("RGBA", G["Use Ramp"], (1.0, 1.0, 1.0, 1.0), rcol, "Use Ramp")
    ra = b.switch("FLOAT", b.m("MULTIPLY", G["Ramp Only Alpha"], G["Use Ramp"]), 1.0, rch, "ramp alpha")
    b.new_frame("Two Tone", rows=8, color=(0.25, 0.25, 0.12), colw=300)
    vc = b.new("ShaderNodeVertexColor", "Vertex colour Col", layer_name="Col")
    vcol = b.switch("RGBA", G["Ignore Vertex Color"], vc.outputs["Color"], (1.0, 1.0, 1.0, 1.0), "Ignore Vertex Color")
    cb = b.v("MULTIPLY", vcol, G["Color B"], label="colour B")
    tk = b.switch("FLOAT", b.m("MULTIPLY", G["Use Dissolve"], G["Dissolve Affects 2Tone"]), 1.0, dv, "dissolve to 2tone")
    tt = b.sat(b.m("MULTIPLY", b.m("MULTIPLY", G["Lerp Brightness"], tk), cmask))
    psr = b.attr("zzz_fx_psr", "OBJECT", "particle sprite").outputs["Fac"]
    ca = b.mixc(psr, G["Color A"], b.attr("zzz_fx_custom_color", "OBJECT", "particle colour A").outputs["Color"], "colour A")
    col = b.v("MULTIPLY", b.v("MULTIPLY", b.mixc(tt, ca, cb, "2 tone"), crgb), rcol)
    col = b.v("MULTIPLY", col, b.v("ADD", G["Ambient"], (1.0, 1.0, 1.0)), label="x (1 + ambient)")
    b.new_frame("Alpha", rows=10, color=(0.12, 0.2, 0.2), colw=300)
    dd = b.switch("FLOAT", G["Alpha As Dissolve"], dv, b.m("MULTIPLY", ma, dv), "alpha as dissolve")
    pr = G["Dissolve Progress"]
    dd = b.m("MULTIPLY_ADD", b.switch("FLOAT", G["Soft Edge"], 0.0, G["Soft Range"], "soft"), b.m("SUBTRACT", 1.0, pr),
             b.m("SUBTRACT", dd, pr), label="d - p + range (1 - p)")
    cut = b.sat(b.m("DIVIDE", dd, b.m("MAXIMUM", G["Soft Range"], 0.001)))
    cut = b.switch("FLOAT", G["Use Dissolve"], 1.0, cut, "dissolve cut")
    am = b.switch("FLOAT", G["Alpha As Dissolve"], ma, 1.0, "main alpha")
    va = b.switch("FLOAT", G["Ignore Vertex Color"], vc.outputs["Alpha"], 1.0, "vertex alpha")
    ab = b.m("MULTIPLY", va, G["Color B Alpha"], label="colour B alpha")
    aa = b.attr("zzz_fx_custom_alpha", "OBJECT", "particle alpha A").outputs["Fac"]
    tone = b.switch("FLOAT", G["Two Tone Vertex Alpha"], ab, b.mixf(ma, aa, ab), "2 tone alpha")
    af = b.mixf(psr, G["Color A Alpha"], tone, "alpha factor")
    a = b.m("MULTIPLY", b.m("MULTIPLY", b.m("MULTIPLY", af, cut), am), mk, label="alpha")
    a = b.m("POWER", b.m("MAXIMUM", a, 0.0), G["Power Alpha"])
    a = b.sat(b.m("MULTIPLY", b.m("MULTIPLY", a, G["Alpha Fade"]), ra))
    pw = G["Power RGB"]
    col = b.v("MAXIMUM", col, (0.0, 0.0, 0.0))
    cr, cg, cbl = b.sep(col)
    col = b.xyz(b.m("POWER", cr, pw), b.m("POWER", cg, pw), b.m("POWER", cbl, pw), label="rgb ^ power")
    b.new_frame("Output", rows=6, color=(0.25, 0.15, 0.12), colw=300)
    em = b.new("ShaderNodeEmission")
    b.put(em.inputs["Color"], col)
    tr = b.new("ShaderNodeBsdfTransparent")
    blend = b.new("ShaderNodeMixShader", "premultiplied")
    b.put(blend.inputs[0], a)
    g.links.new(tr.outputs[0], blend.inputs[1])
    g.links.new(em.outputs[0], blend.inputs[2])
    em2 = b.new("ShaderNodeEmission")
    b.put(em2.inputs["Color"], b.v("SCALE", col, scale=a))
    add = b.new("ShaderNodeAddShader", "additive")
    g.links.new(b.new("ShaderNodeBsdfTransparent").outputs[0], add.inputs[0])
    g.links.new(em2.outputs[0], add.inputs[1])
    g.links.new(b.switch("SHADER", G["Additive"], blend.outputs[0], add.outputs[0], "Additive"), go.inputs["Shader"])
    value_barrier(g, b)
    finish(g, go, b)


def fire_ramp():
    g, gi, go, b = start("ZZZ Fire Ramp")
    for n, d in (("Value", 0.0), ("Distort", 0.0), ("Flip", 0.0), ("Sub", 0.0), ("Mul", 1.0), ("Min", 0.0)):
        sock(g, n, IN, F, d)
    sock(g, "Ramp", OUT, F)
    G = gi.outputs
    b.new_frame("Ramp", rows=6, color=(0.25, 0.2, 0.15))
    v = b.mixf(G["Flip"], b.m("SUBTRACT", 1.0, G["Value"]), G["Value"], label="flip 180")
    x = b.m("MULTIPLY_ADD", b.m("SUBTRACT", b.m("MULTIPLY", b.m("ADD", v, G["Distort"]), 0.5), G["Sub"]), G["Mul"],
            b.m("MULTIPLY", G["Min"], -1.0), label="((v + d) / 2 - sub) * mul - min")
    x = b.sat(b.m("DIVIDE", x, b.m("MAXIMUM", b.m("SUBTRACT", 1.0, G["Min"]), 1e-4)))
    s = b.m("MULTIPLY", b.m("MULTIPLY", x, x), b.m("MULTIPLY_ADD", x, -2.0, 3.0), label="smoothstep")
    g.links.new(b.m("MINIMUM", s, 1.0), go.inputs["Ramp"])
    finish(g, go, b)


FIRE_TEX = ("Distortion", "Distortion 2", "Dissolve", "Main", "Mask", "Remap", "Remap Mul")
FIRE_F = (("Distortion Zx", 1.0), ("Distortion 2 Zx", 1.0), ("Distortion Dissolve", 0.0), ("Distortion 2 Dissolve", 0.0),
          ("Dissolve One Minus", 0.0), ("Dissolve Progress", 0.0), ("Transition Completion", 0.0), ("Progress Flag Key", 0.0),
          ("DissG Flip", 0.0), ("DissG Point", 0.0), ("DissG Spread", 1.0), ("DissG Pow", 1.0), ("Edge Width", 0.0),
          ("Hardness", 0.0), ("Main Distort", 0.0), ("Main Distort 2", 0.0), ("Main Diss Distort", 0.0), ("Main Radians", 0.0),
          ("Main Alpha", 1.0), ("Alpha Fade", 1.0), ("Mask Distort", 0.0), ("Mask Distort 2", 0.0), ("Mask Radians", 0.0),
          ("Mask Not A", 0.0), ("GradientA Distort", 0.0), ("GradientA Distort 2", 0.0), ("GradientA Flip", 0.0),
          ("GradientA Sub", 0.0), ("GradientA Mul", 1.0), ("GradientA Min", 0.0), ("Pow Alpha", 1.0), ("Alpha Min", 0.0),
          ("Alpha Max", 1.0), ("Remap Diss Distort", 0.0), ("Remap Channel", 0.0), ("Remap Mul Alpha", 0.0), ("Remap Pow", 1.0),
          ("Remap Min Old", 0.0), ("Remap Max Old", 1.0), ("Dissolve Color Mul Alpha", 0.0), ("Dissolve Edge", 0.0),
          ("Gradient Distort", 0.0), ("Gradient Distort 2", 0.0), ("Gradient Flip", 0.0), ("Gradient Sub", 0.0),
          ("Gradient Mul", 1.0), ("Gradient Min", 0.0), ("Color Mul", 1.0), ("Mask RGB", 0.0), ("Mask RGB Pow", 1.0),
          ("Mask Flag RGB", 0.0), ("Pow Color", 1.0), ("Opaqueness", 1.0), ("Alpha Cutoff", 0.0))
FIRE_I = ("Dissolve Channel", "DissG Axis", "Main Alpha Channel", "Main RGB Channel", "Mask Alpha Channel", "Mask RGB Channel",
          "GradientA Axis", "Gradient Axis")
FIRE_B = ("Main Clamp U", "Main Clamp V", "Mask Clamp U", "Mask Clamp V")
FIRE_USE = ("Use Mask", "Use Gradient", "Use Gradient A", "Use Remap", "Use Remap Mul")
FIRE_C = (("Main Color", (1.0, 1.0, 1.0)), ("Mask Color", (1.0, 1.0, 1.0)), ("Remap Color", (1.0, 1.0, 1.0)),
          ("Remap Mul Color", (1.0, 1.0, 1.0)), ("Dissolve Color", (0.0, 0.0, 0.0)), ("Gradient White", (1.0, 1.0, 1.0)),
          ("Gradient Dark", (0.0, 0.0, 0.0)))
FIRE_V = ("Distortion Tiling", "Distortion Offset", "Distortion Speed", "Distortion 2 Tiling", "Distortion 2 Offset",
          "Distortion 2 Speed", "Dissolve Tiling", "Dissolve Offset", "Dissolve Speed", "Main Tiling", "Main Offset", "Main Speed",
          "Mask Tiling", "Mask Offset", "Mask Speed", "Remap Tiling", "Remap Offset", "Remap Speed", "Remap Mul Tiling",
          "Remap Mul Offset", "Remap Mul Diss Distort", "Remap Mul Speed")


def sunbringer_fire():
    g, gi, go, b = start("ZZZ Sunbringer Fire")
    for n in FIRE_TEX:
        sock(g, n + " Map", IN, CL)
    for n in FIRE_USE:
        sock(g, n, IN, BO, True)
    pv = g.interface.new_panel("Values", default_closed=True)
    for n, d in FIRE_F:
        sock(g, n, IN, F, d, parent=pv)
    for n in FIRE_I:
        sock(g, n, IN, I, 0, parent=pv)
    for n in FIRE_B:
        sock(g, n, IN, BO, False, parent=pv)
    for n, d in FIRE_C:
        sock(g, n, IN, C, d, parent=pv)
    pu = g.interface.new_panel("UV", default_closed=True)
    for n in FIRE_V:
        sock(g, n, IN, V, (1.0, 1.0, 0.0) if n.endswith("Tiling") else (0.0, 0.0, 0.0), parent=pu)
    sock(g, "Shader", OUT, S)
    G = gi.outputs

    def tex(name, uv, label):
        s = b.evaluate(G[name + " Map"], [("UV", "VECTOR", uv)], [("Color", "RGBA"), ("Alpha", "FLOAT")], label)
        r, gg, bl = b.sep(s["Color"])
        return s, [r, gg, bl, s["Alpha"]]

    def st(name, uv):
        return b.v("MULTIPLY_ADD", uv, G[name + " Tiling"], G[name + " Offset"], label=name + " ST")

    def scroll(name, t):
        return b.v("FRACTION", b.v("SCALE", G[name + " Speed"], scale=t), label="frac(t x " + name + " speed)")

    def rotate(uv, deg, label):
        a = b.m("MULTIPLY", deg, 0.0174532924)
        s, c = b.m("SINE", a), b.m("COSINE", a)
        u, v, _ = b.sepxyz(b.v("SUBTRACT", uv, (0.5, 0.5, 0.0)))
        x = b.m("SUBTRACT", b.m("MULTIPLY", u, c), b.m("MULTIPLY", v, s))
        y = b.m("MULTIPLY_ADD", v, c, b.m("MULTIPLY", u, s))
        return b.v("ADD", b.xyz(x, y, 0.0), (0.5, 0.5, 0.0), label=label)

    def clampuv(uv, cu, cv):
        u, v, _ = b.sepxyz(uv)
        return b.xyz(b.switch("FLOAT", G[cu], u, b.sat(u), cu), b.switch("FLOAT", G[cv], v, b.sat(v), cv), 0.0)

    def chan(ch4, idx, label):
        return b.index_switch("FLOAT", G[idx], ch4, label)

    b.new_frame("Distortion", rows=10, color=(0.15, 0.2, 0.25), colw=300)
    t = fx_time(b)
    uv = b.new("ShaderNodeUVMap", uv_map="UV0").outputs["UV"]
    uu, uvv, _ = b.sepxyz(uv)
    _, d1c = tex("Distortion", b.v("ADD", st("Distortion", uv), scroll("Distortion", t)), "Distortion")
    d1 = b.m("MULTIPLY_ADD", G["Distortion Zx"], -0.5, d1c[0], label="d1")
    _, d2c = tex("Distortion 2", b.v("ADD", st("Distortion 2", uv), scroll("Distortion 2", t)), "Distortion 2")
    d2 = b.m("MULTIPLY_ADD", G["Distortion 2 Zx"], -0.5, d2c[0], label="d2")

    def push(uv, k1, k2, label):
        o = b.m("MULTIPLY_ADD", d1, G[k1], b.m("MULTIPLY", d2, G[k2]))
        return b.v("ADD", uv, b.xyz(o, o, 0.0), label=label)

    b.new_frame("Dissolve", rows=14, color=(0.22, 0.15, 0.2), colw=300)
    duv = b.v("ADD", push(st("Dissolve", uv), "Distortion Dissolve", "Distortion 2 Dissolve", "dissolve UV"), scroll("Dissolve", t))
    _, dsc = tex("Dissolve", duv, "Dissolve")
    ds = chan(dsc, "Dissolve Channel", "dissolve ch")
    ds = b.mixf(G["Dissolve One Minus"], ds, b.m("SUBTRACT", 1.0, ds), label="one minus")
    prog = b.mixf(G["Progress Flag Key"], G["Dissolve Progress"], G["Transition Completion"], label="progress")
    gax = b.index_switch("FLOAT", G["DissG Axis"], [uu, uvv, 0.0, 0.0], "DissG axis")
    gv = b.mixf(G["DissG Flip"], gax, b.m("SUBTRACT", 1.0, gax), label="flip")
    gv = b.sat(b.m("DIVIDE", b.m("SUBTRACT", gv, G["DissG Point"]), b.m("MAXIMUM", b.m("SUBTRACT", 1.0, G["DissG Point"]), 1e-4)))
    gv = b.m("MINIMUM", b.m("MULTIPLY", b.m("MULTIPLY", gv, gv), b.m("MULTIPLY_ADD", gv, -2.0, 3.0)), 1.0, label="smoothstep")
    sp = b.m("MULTIPLY_ADD", prog, b.m("ADD", G["DissG Spread"], 1.0), b.m("MULTIPLY", G["DissG Spread"], -1.0))
    gg = b.m("MAXIMUM", b.m("DIVIDE", b.m("MULTIPLY", b.m("SUBTRACT", gv, sp), 2.0), b.m("MAXIMUM", G["DissG Spread"], 1e-4)), 0.0)
    gg = b.m("POWER", gg, G["DissG Pow"], label="gradient ^ pow")
    dv = b.m("ADD", b.m("SUBTRACT", gg, ds), 1.0, label="g - d + 1")
    w1 = b.m("ADD", G["Edge Width"], 1.0)
    hd2 = b.m("SUBTRACT", 2.0, G["Hardness"])
    hd1 = b.m("MAXIMUM", b.m("SUBTRACT", 1.0, G["Hardness"]), 1e-4)
    edge = b.sat(b.m("DIVIDE", b.m("SUBTRACT", b.m("SUBTRACT", dv, b.m("MULTIPLY", b.m("MULTIPLY", prog, w1), hd2)), G["Hardness"]), hd1))
    pw = b.m("SUBTRACT", b.m("MULTIPLY", prog, w1), G["Edge Width"])
    cut = b.sat(b.m("DIVIDE", b.m("SUBTRACT", b.m("SUBTRACT", dv, b.m("MULTIPLY", pw, hd2)), G["Hardness"]), hd1))

    b.new_frame("Main and Mask", rows=14, color=(0.25, 0.2, 0.15), colw=300)
    muv = clampuv(b.v("ADD", st("Main", uv), scroll("Main", t)), "Main Clamp U", "Main Clamp V")
    muv = push(muv, "Main Distort", "Main Distort 2", "main distort")
    muv = b.v("ADD", muv, b.xyz(b.m("MULTIPLY", edge, G["Main Diss Distort"]), b.m("MULTIPLY", edge, G["Main Diss Distort"]), 0.0))
    ms, mc = tex("Main", rotate(muv, G["Main Radians"], "main rotated"), "Main")
    ma = chan(mc, "Main Alpha Channel", "main alpha ch")
    mg = b.index_switch("FLOAT", G["Main RGB Channel"], mc, "main rgb ch")
    mrgb = b.switch("RGBA", b.m("LESS_THAN", G["Main RGB Channel"], 3.5), ms["Color"], b.xyz(mg, mg, mg), "channel or rgb")
    kuv = clampuv(b.v("ADD", st("Mask", uv), scroll("Mask", t)), "Mask Clamp U", "Mask Clamp V")
    kuv = push(kuv, "Mask Distort", "Mask Distort 2", "mask distort")
    ks, kc = tex("Mask", rotate(kuv, G["Mask Radians"], "mask rotated"), "Mask")
    ka = chan(kc, "Mask Alpha Channel", "mask alpha ch")
    kg = b.index_switch("FLOAT", G["Mask RGB Channel"], kc, "mask rgb ch")
    krgb = b.switch("RGBA", b.m("LESS_THAN", G["Mask RGB Channel"], 3.5), ks["Color"], b.xyz(kg, kg, kg), "channel or rgb")

    b.new_frame("Alpha", rows=12, color=(0.12, 0.2, 0.2), colw=300)
    gad = b.sat(b.m("MULTIPLY_ADD", d1, G["GradientA Distort"], b.m("MULTIPLY", d2, G["GradientA Distort 2"])))
    gav = b.index_switch("FLOAT", G["GradientA Axis"], [uu, uvv, 0.0, 0.0], "gradient A axis")
    gaf = b.group("ZZZ Fire Ramp", "gradient A", Value=gav, Distort=gad, Flip=G["GradientA Flip"], Sub=G["GradientA Sub"],
                  Mul=G["GradientA Mul"], Min=G["GradientA Min"]).outputs["Ramp"]
    gaf = b.switch("FLOAT", G["Use Gradient A"], 1.0, gaf, "Use Gradient A")
    km = b.switch("FLOAT", G["Use Mask"], 1.0, b.mixf(G["Mask Not A"], ka, b.m("SUBTRACT", 1.0, ka)), "Use Mask")
    a0 = b.m("MULTIPLY", b.m("MULTIPLY", b.m("MULTIPLY", ma, G["Main Alpha"]), G["Alpha Fade"]), gaf)
    a0 = b.m("MULTIPLY", b.m("MULTIPLY", a0, km), cut, label="alpha")
    a0 = b.m("POWER", b.m("ABSOLUTE", a0), G["Pow Alpha"])
    fa = b.sat(b.m("MULTIPLY_ADD", a0, b.m("SUBTRACT", G["Alpha Max"], G["Alpha Min"]), G["Alpha Min"]))

    b.new_frame("Remap", rows=14, color=(0.2, 0.22, 0.12), colw=300)
    rst = b.v("MULTIPLY_ADD", b.xyz(uvv, uu, 0.0), b.xyz(b.sepxyz(G["Remap Tiling"])[1], b.sepxyz(G["Remap Tiling"])[0], 0.0),
              b.xyz(b.sepxyz(G["Remap Offset"])[1], b.sepxyz(G["Remap Offset"])[0], 0.0), label="remap ST (swapped)")
    p1, p2, _ = b.sepxyz(b.v("ADD", rst, b.xyz(b.m("MULTIPLY", edge, G["Remap Diss Distort"]), b.m("MULTIPLY", edge, G["Remap Diss Distort"]), 0.0)))
    ru = b.mixf(G["Remap Channel"], edge, p2)
    rv = b.mixf(G["Remap Channel"], p1, edge)
    ruv = b.v("ADD", b.v("MULTIPLY_ADD", b.xyz(ru, rv, 0.0), G["Remap Tiling"], G["Remap Offset"]), scroll("Remap", t), label="remap UV")
    rs, _ = tex("Remap", ruv, "Remap")
    rmf = b.m("MULTIPLY_ADD", G["Remap Mul Alpha"], b.m("SUBTRACT", fa, 1.0), 1.0)
    rc = b.v("SCALE", b.v("MULTIPLY", rs["Color"], G["Remap Color"]), scale=rmf)
    rcx, rcy, rcz = b.sepxyz(rc)
    rc = b.xyz(b.m("POWER", b.m("MAXIMUM", rcx, 0.0), G["Remap Pow"]), b.m("POWER", b.m("MAXIMUM", rcy, 0.0), G["Remap Pow"]),
               b.m("POWER", b.m("MAXIMUM", rcz, 0.0), G["Remap Pow"]), label="remap ^ pow")
    rmd_x, rmd_y, _ = b.sepxyz(G["Remap Mul Diss Distort"])
    rmuv = b.v("ADD", b.v("ADD", st("Remap Mul", uv), b.xyz(b.m("MULTIPLY", edge, rmd_x), b.m("MULTIPLY", edge, rmd_y), 0.0)),
               scroll("Remap Mul", t), label="remap mul UV")
    rms, _ = tex("Remap Mul", rmuv, "Remap Mul")
    rk = b.sat(b.m("DIVIDE", b.m("SUBTRACT", edge, G["Remap Min Old"]),
                   b.m("MAXIMUM", b.m("SUBTRACT", G["Remap Max Old"], G["Remap Min Old"]), 1e-4)))
    rmc = b.switch("RGBA", G["Use Remap Mul"], (1.0, 1.0, 1.0, 1.0), b.v("MULTIPLY", rms["Color"], G["Remap Mul Color"]), "Use Remap Mul")
    rcm = b.v("MULTIPLY", rmc, rc, label="remap colour")
    main_c = b.v("MULTIPLY", mrgb, G["Main Color"], label="main colour")
    col = b.switch("RGBA", G["Use Remap"], main_c, b.mixc(rk, rcm, main_c, "remap -> main"), "Use Remap")

    b.new_frame("Colour", rows=14, color=(0.25, 0.25, 0.12), colw=300)
    dsc_c = G["Dissolve Color"]
    a1 = b.mixc(edge, dsc_c, col, "dissolve colour edge")
    a2 = b.mixc(edge, b.v("SCALE", dsc_c, scale=fa), col, "x final alpha")
    a3 = b.mixc(G["Dissolve Color Mul Alpha"], a1, a2, "mul final alpha")
    col = b.mixc(G["Dissolve Edge"], col, a3, "Dissolve Edge")
    gd = b.sat(b.m("MULTIPLY_ADD", d1, G["Gradient Distort"], b.m("MULTIPLY", d2, G["Gradient Distort 2"])))
    gv2 = b.index_switch("FLOAT", G["Gradient Axis"], [uu, uvv, 0.0, 0.0], "gradient axis")
    gr = b.group("ZZZ Fire Ramp", "gradient", Value=gv2, Distort=gd, Flip=G["Gradient Flip"], Sub=G["Gradient Sub"],
                 Mul=G["Gradient Mul"], Min=G["Gradient Min"]).outputs["Ramp"]
    gcol = b.mixc(gr, G["Gradient Dark"], G["Gradient White"], "dark -> white")
    gcol = b.switch("RGBA", G["Use Gradient"], (1.0, 1.0, 1.0, 1.0), gcol, "Use Gradient")
    col = b.v("MULTIPLY", b.v("SCALE", col, scale=G["Color Mul"]), gcol, label="colour x gradient")
    kcol = b.switch("RGBA", G["Use Mask"], (1.0, 1.0, 1.0, 1.0), b.v("MULTIPLY", krgb, G["Mask Color"]), "mask colour or 1")
    mk = b.v("MULTIPLY_ADD", b.v("SUBTRACT", kcol, (1.0, 1.0, 1.0)), b.xyz(G["Mask RGB"], G["Mask RGB"], G["Mask RGB"]), (1.0, 1.0, 1.0))
    mx_, my_, mz_ = b.sepxyz(mk)
    mk = b.xyz(b.m("POWER", b.m("MAXIMUM", mx_, 0.0), G["Mask RGB Pow"]), b.m("POWER", b.m("MAXIMUM", my_, 0.0), G["Mask RGB Pow"]),
               b.m("POWER", b.m("MAXIMUM", mz_, 0.0), G["Mask RGB Pow"]), label="mask ^ pow")
    col = b.v("MULTIPLY_ADD", col, mk, b.v("SCALE", kcol, scale=G["Mask Flag RGB"]), label="x mask + mask rgb")
    cx, cy, cz = b.sepxyz(col)
    col = b.xyz(b.m("POWER", b.m("ABSOLUTE", cx), G["Pow Color"]), b.m("POWER", b.m("ABSOLUTE", cy), G["Pow Color"]),
                b.m("POWER", b.m("ABSOLUTE", cz), G["Pow Color"]), label="colour ^ pow")

    b.new_frame("Output", rows=8, color=(0.25, 0.15, 0.12), colw=300)
    a = b.m("MULTIPLY", fa, G["Opaqueness"])
    a = b.m("MULTIPLY", a, b.m("GREATER_THAN", b.m("SUBTRACT", a, G["Alpha Cutoff"]), -1e-6), label="alpha cutoff")
    em = b.new("ShaderNodeEmission")
    b.put(em.inputs["Color"], col)
    mx = b.new("ShaderNodeMixShader", "premultiplied over")
    b.put(mx.inputs[0], a)
    g.links.new(b.new("ShaderNodeBsdfTransparent").outputs[0], mx.inputs[1])
    g.links.new(em.outputs[0], mx.inputs[2])
    g.links.new(mx.outputs[0], go.inputs["Shader"])
    value_barrier(g, b)
    finish(g, go, b)


def energy_uv():
    g, gi, go, b = start("ZZZ Energy UV")
    sock(g, "UV", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Tiling", IN, V, (1.0, 1.0, 0.0))
    sock(g, "Offset", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Distort", IN, V, (0.5, 0.5, 0.0))
    sock(g, "Distort Amount", IN, F, 0.0)
    sock(g, "Speed", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Time", IN, F, 0.0)
    sock(g, "UV", OUT, V)
    G = gi.outputs
    b.new_frame("Scroll UV", rows=6, color=(0.15, 0.2, 0.25))
    base = b.v("MULTIPLY_ADD", G["UV"], G["Tiling"], G["Offset"], label="uv x tiling + offset")
    d = b.v("MULTIPLY_ADD", b.v("MINIMUM", b.v("MAXIMUM", G["Distort"], (0.0, 0.0, 0.0)), (1.0, 1.0, 0.0)), (2.0, 2.0, 0.0),
            (-1.0, -1.0, 0.0), label="noise x 2 - 1")
    uv = b.v("MULTIPLY_ADD", d, b.xyz(G["Distort Amount"], G["Distort Amount"], 0.0), base, label="+ distortion")
    uv = b.v("MULTIPLY_ADD", G["Speed"], b.xyz(G["Time"], G["Time"], 0.0), uv, label="+ time x speed")
    g.links.new(uv, go.inputs["UV"])
    finish(g, go, b)


def energy_grade():
    g, gi, go, b = start("ZZZ Energy Grade")
    sock(g, "Color", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Override Color", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Override", IN, F, 0.0)
    sock(g, "Add", IN, C, (0.0, 0.0, 0.0))
    sock(g, "Decolorize", IN, F, 1.0)
    sock(g, "Contrast", IN, F, 1.0)
    sock(g, "Color", OUT, C)
    G = gi.outputs
    b.new_frame("Override", rows=3, color=(0.25, 0.2, 0.15))
    c = b.mixc(G["Override"], G["Color"], G["Override Color"], label="override colour")
    c = b.v("ADD", c, G["Add"], label="+ facing tint")
    b.new_frame("Decolorize", rows=6, color=(0.22, 0.15, 0.2))
    lum = b.v("DOT_PRODUCT", c, (0.299, 0.587, 0.114), label="luminance")
    lv = b.xyz(lum, lum, lum)
    c = b.v("MULTIPLY_ADD", b.v("SUBTRACT", c, lv), b.xyz(G["Decolorize"], G["Decolorize"], G["Decolorize"]), lv, label="saturation")
    c = b.v("MULTIPLY_ADD", b.v("SUBTRACT", c, (0.5, 0.5, 0.5)), b.xyz(G["Contrast"], G["Contrast"], G["Contrast"]),
            (0.5, 0.5, 0.5), label="contrast")
    g.links.new(b.v("MAXIMUM", c, (0.0, 0.0, 0.0), label="max 0"), go.inputs["Color"])
    finish(g, go, b)


def energy_inputs(g, flow):
    sock(g, "Main Map", IN, CL)
    sock(g, "Light Map", IN, CL)
    sock(g, "Noise Map", IN, CL)
    sock(g, "Color", IN, C, (1.0, 1.0, 1.0))
    if flow:
        sock(g, "Alpha", IN, F, 1.0)
    else:
        sock(g, "Shallow Color", IN, C, (0.0, 0.0, 0.0))
        sock(g, "Shadow Color", IN, C, (0.6, 0.6, 0.6))
        sock(g, "Energy", IN, BO, True)
        sock(g, "Back Pass", IN, BO, False)
    sock(g, "Override Color", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Override", IN, F, 0.0, lo=0.0, hi=1.0)
    sock(g, "Decolorize", IN, F, 1.0)
    sock(g, "Contrast", IN, F, 1.0)
    pu = g.interface.new_panel("UV", default_closed=True)
    for n, d in (("Main Tiling", (1.0, 1.0, 0.0)), ("Main Offset", (0.0, 0.0, 0.0)), ("Light Tiling", (1.0, 1.0, 0.0)),
                 ("Light Offset", (0.0, 0.0, 0.0)), ("Noise A Tiling", (1.0, 1.0, 0.0)), ("Noise A Offset", (0.0, 0.0, 0.0)),
                 ("Noise B Tiling", (1.0, 1.0, 0.0)), ("Noise B Offset", (0.0, 0.0, 0.0)), ("Noise A Speed", (0.0, 0.0, 0.0)),
                 ("Main Speed", (0.0, 0.0, 0.0)), ("Noise B Speed", (0.0, 0.0, 0.0))):
        sock(g, n, IN, V, d, parent=pu)
    sock(g, "Main Distort", IN, F, 0.0, parent=pu)
    if flow:
        sock(g, "Mask Strength", IN, F, 0.0, parent=pu)
    else:
        sock(g, "Light Speed", IN, V, (0.0, 0.0, 0.0), parent=pu)
        sock(g, "Light Distort", IN, F, 0.0, parent=pu)
    sock(g, "Shader", OUT, S)


def energy_sample(b, G, uv, t, noise_uv, noise_out, tex, tiling, offset, distort, speed, label):
    nz = b.evaluate(G["Noise Map"], [("UV", "VECTOR", noise_uv)], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Noise")
    if noise_out == "xy":
        dv = nz["Color"]
    else:
        _, _, nb = b.sepxyz(nz["Color"])
        dv = b.xyz(nb, nz["Alpha"], 0.0, label="noise zw")
    u = b.group("ZZZ Energy UV", label, UV=uv, Tiling=G[tiling], Offset=G[offset], Distort=dv,
                **{"Distort Amount": G[distort], "Speed": G[speed], "Time": t})
    return b.evaluate(G[tex], [("UV", "VECTOR", u.outputs["UV"])], [("Color", "RGBA"), ("Alpha", "FLOAT")], label)


def energy():
    g, gi, go, b = start("ZZZ Energy")
    energy_inputs(g, False)
    G = gi.outputs
    b.new_frame("Time", rows=4, color=(0.2, 0.22, 0.12))
    t = fx_time(b)
    uv = b.new("ShaderNodeUVMap", uv_map="UV0").outputs["UV"]
    b.new_frame("Front layer", rows=10, color=(0.15, 0.2, 0.25))
    na = b.group("ZZZ Energy UV", "noise A UV", UV=uv, Tiling=G["Noise A Tiling"], Offset=G["Noise A Offset"],
                 Speed=G["Noise A Speed"], Time=t).outputs["UV"]
    fm = energy_sample(b, G, uv, t, na, "xy", "Main Map", "Main Tiling", "Main Offset", "Main Distort", "Main Speed", "Front")
    geo = b.new("ShaderNodeNewGeometry")
    nv = b.v("DOT_PRODUCT", geo.outputs["Normal"], geo.outputs["Incoming"], label="N.V")
    face = b.v("SCALE", G["Shallow Color"], scale=b.m("MULTIPLY", nv, nv), label="(N.V)^2 x shallow")
    front = b.group("ZZZ Energy Grade", "front grade", Color=b.v("MULTIPLY", fm["Color"], G["Color"]),
                    **{"Override Color": G["Override Color"], "Override": G["Override"], "Add": face,
                       "Decolorize": G["Decolorize"], "Contrast": G["Contrast"]}).outputs["Color"]
    b.new_frame("Back layer", rows=10, color=(0.22, 0.15, 0.2))
    nb = b.group("ZZZ Energy UV", "noise B UV", UV=uv, Tiling=G["Noise B Tiling"], Offset=G["Noise B Offset"],
                 Speed=G["Noise B Speed"], Time=t).outputs["UV"]
    bm = energy_sample(b, G, uv, t, nb, "zw", "Light Map", "Light Tiling", "Light Offset", "Light Distort", "Light Speed", "Back")
    bc = b.v("MULTIPLY", b.v("MINIMUM", b.v("MAXIMUM", bm["Color"], (0.0, 0.0, 0.0)), (1.0, 1.0, 1.0)), G["Shadow Color"])
    back = b.group("ZZZ Energy Grade", "back grade", Color=bc,
                   **{"Override Color": G["Override Color"], "Override": G["Override"],
                      "Decolorize": G["Decolorize"], "Contrast": G["Contrast"]}).outputs["Color"]
    b.new_frame("Front pass: added", rows=6, color=(0.25, 0.25, 0.12))
    efr = b.new("ShaderNodeEmission")
    b.put(efr.inputs["Color"], front)
    add = b.new("ShaderNodeAddShader", "one + one")
    g.links.new(b.new("ShaderNodeBsdfTransparent").outputs[0], add.inputs[0])
    g.links.new(efr.outputs[0], add.inputs[1])
    fsh = b.new("ShaderNodeMixShader", "front faces only")
    b.put(fsh.inputs[0], geo.outputs["Backfacing"])
    g.links.new(add.outputs[0], fsh.inputs[1])
    g.links.new(b.new("ShaderNodeBsdfTransparent").outputs[0], fsh.inputs[2])
    b.new_frame("Back pass: inner faces", rows=6, color=(0.22, 0.15, 0.2))
    ebk = b.new("ShaderNodeEmission")
    b.put(ebk.inputs["Color"], back)
    bsh = b.new("ShaderNodeMixShader", "inner faces only")
    b.put(bsh.inputs[0], geo.outputs["Backfacing"])
    g.links.new(b.new("ShaderNodeBsdfTransparent").outputs[0], bsh.inputs[1])
    g.links.new(ebk.outputs[0], bsh.inputs[2])
    lay = b.switch("SHADER", G["Back Pass"], fsh.outputs[0], bsh.outputs[0], "Back Pass")
    g.links.new(b.switch("SHADER", G["Energy"], b.new("ShaderNodeBsdfTransparent").outputs[0], lay, "Energy"), go.inputs["Shader"])
    value_barrier(g, b)
    finish(g, go, b)


def energy_flow():
    g, gi, go, b = start("ZZZ Energy Flow")
    energy_inputs(g, True)
    G = gi.outputs
    b.new_frame("Time", rows=4, color=(0.2, 0.22, 0.12))
    t = fx_time(b)
    uv = b.new("ShaderNodeUVMap", uv_map="UV0").outputs["UV"]
    b.new_frame("Flow", rows=10, color=(0.15, 0.2, 0.25))
    na = b.group("ZZZ Energy UV", "noise A UV", UV=uv, Tiling=G["Noise A Tiling"], Offset=G["Noise A Offset"],
                 Speed=G["Noise A Speed"], Time=t).outputs["UV"]
    fm = energy_sample(b, G, uv, t, na, "xy", "Main Map", "Main Tiling", "Main Offset", "Main Distort", "Main Speed", "Flow")
    lu = b.v("MULTIPLY_ADD", uv, G["Light Tiling"], G["Light Offset"], label="light UV")
    lm = b.evaluate(G["Light Map"], [("UV", "VECTOR", lu)], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Light")
    vc = b.attr("Col", "GEOMETRY", "vertex colour")
    tint = b.v("MULTIPLY", vc.outputs["Color"], b.v("MINIMUM", b.v("MAXIMUM", lm["Color"], (0.0, 0.0, 0.0)), (1.0, 1.0, 1.0)),
               label="vertex colour x light")
    col = b.v("MULTIPLY", b.v("MULTIPLY", fm["Color"], G["Color"]), tint, label="flow colour")
    b.new_frame("Mask", rows=8, color=(0.22, 0.15, 0.2))
    nb = b.group("ZZZ Energy UV", "noise B UV", UV=uv, Tiling=G["Noise B Tiling"], Offset=G["Noise B Offset"],
                 Speed=G["Noise B Speed"], Time=t).outputs["UV"]
    mk = b.evaluate(G["Noise Map"], [("UV", "VECTOR", nb)], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Mask")
    _, _, mz = b.sepxyz(mk["Color"])
    m = b.m("MULTIPLY_ADD", b.m("SUBTRACT", b.sat(mz), 1.0), G["Mask Strength"], 1.0, label="1 + strength x (mask - 1)")
    a = b.m("MULTIPLY", b.m("MULTIPLY", b.m("MULTIPLY", fm["Alpha"], G["Alpha"]), m), vc.outputs["Alpha"], label="flow alpha")
    b.new_frame("Output", rows=6, color=(0.25, 0.25, 0.12))
    gr = b.group("ZZZ Energy Grade", "grade", Color=col,
                 **{"Override Color": G["Override Color"], "Override": G["Override"],
                    "Decolorize": G["Decolorize"], "Contrast": G["Contrast"]}).outputs["Color"]
    em = b.new("ShaderNodeEmission")
    b.put(em.inputs["Color"], b.v("SCALE", gr, scale=a, label="additive = colour x alpha"))
    tr = b.new("ShaderNodeBsdfTransparent")
    add = b.new("ShaderNodeAddShader")
    g.links.new(tr.outputs[0], add.inputs[0])
    g.links.new(em.outputs[0], add.inputs[1])
    g.links.new(add.outputs[0], go.inputs["Shader"])
    value_barrier(g, b)
    finish(g, go, b)


def avatar_users(name):
    return any(m.node_tree and any(n.type == "GROUP" and n.node_tree and n.node_tree.name == name for n in m.node_tree.nodes)
               for m in bpy.data.materials)


ONLY = globals().get("ONLY_SHADERS")
if ONLY:
    for name, stages, ol in ONLY:
        sg = standard(name, stages, bool(ol))
        sg.use_fake_user = False
    result = {n: len(bpy.data.node_groups[n].nodes) for n, s, o in ONLY}
else:
    scene_props()
    sun_dir()
    id_values()
    through_ray()
    real_position()
    light()
    surface()
    eye()
    nose_line()
    channel_mixer()
    matcap()
    bands()
    body_bands()
    face_bands()
    face_sdf()
    diffuse_color()
    cloth()
    specular()
    rim()
    rim(True)
    combine()
    secondary_emission()
    screen_image()
    see_through()
    through_hair()
    cast_shadow()
    outline_hull()
    outline_color()
    hair_shadow_vector()
    rim_screen_vector()
    override_rim_glow()
    electro()
    burn()
    override_outline()
    gun_eye()
    screen()
    scene_pbr()
    weapon_reflection()
    weapon_matcap()
    weapon_light()
    weapon_specular()
    weapon()
    glitch_blocks()
    transition()
    glitch()
    energy_uv()
    energy_grade()
    energy()
    energy_flow()
    head_rings()
    head_flow()
    head_ice()
    head_fire()
    head_electric()
    energy_head()
    fx_uv()
    particle_dissolve()
    fire_ramp()
    sunbringer_fire()
    glow_layer()
    custom_emission()
    face_albedo()
    outline_pick()
    hair_shadow_face()
    transparency()
    dither_fade()
    material_pack()
    specular_mix()
    rim_mix()
    glow_mix()
    lighting()
    alpha_mix()
    aovs()
    emission_add()
    emission_mix()
    outline_shadow()
    composed =[(t.name, tuple(x for x in t.get("gs_stages", "").split(",") if x), bool(t.get("zzz_outline_pass")))
                for t in bpy.data.node_groups if t.get("zzz_avatar") and t.name != AV_LEGACY]
    legacy = bpy.data.node_groups.get(AV_LEGACY)
    if legacy is not None and avatar_users(AV_LEGACY):
        standard()
    elif legacy is not None:
        bpy.data.node_groups.remove(legacy)
    for name, stages, ol in composed:
        standard(name, stages, ol)
    skip = {AV_LEGACY, AV_ANCHOR}
    built = [t for t in bpy.data.node_groups if t.name.startswith("ZZZ") and t.bl_idname == "ShaderNodeTree"
             and not t.get("zzz_avatar") and t.name not in skip]
    anchor = bpy.data.node_groups.get(AV_ANCHOR) or bpy.data.node_groups.new(AV_ANCHOR, "ShaderNodeTree")
    for t in built + [anchor]:
        t.use_fake_user = False
    anchor["gs_keep"] = {t.name: t for t in built}
    for t in bpy.data.node_groups:
        if t.get("zzz_avatar") or t.name == AV_LEGACY:
            t.use_fake_user = False
            for k in ("gs_keep", "gs_groups"):
                if k in t.keys():
                    del t[k]
    result = {t.name: len(t.nodes) for t in built}
    result.update({n: len(bpy.data.node_groups[n].nodes) for n, s, o in composed})
