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

SCENE_PROPS = {"zzz_ambient": (0.18039, 0.19216, 0.2), "zzz_outline_tan": 0.46622, "zzz_outline_scale": 1.0,
               "zzz_outline_ortho": 0.0, "zzz_outline_ortho_h": 1.0, "zzz_see_through_strength": 1.0,
               "zzz_sun_dir": (0.0, 0.0, 1.0)}

for old in ("ZZZ Pick ID Color", "ZZZ Pick ID Float", "ZZZ LightTex Normal", "ZZZ Diffuse", "ZZZ Scene Light", "ZZZ Material Params"):
    if old in bpy.data.node_groups:
        bpy.data.node_groups.remove(bpy.data.node_groups[old])


def scene_props():
    sc = bpy.context.scene
    sc.driver_remove('["zzz_light_dir"]')
    sc.driver_remove('["zzz_light_color"]')
    for k in list(sc.keys()):
        if k.startswith("zzz_") and k not in SCENE_PROPS:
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
            sc.id_properties_ui(k).update(min=0.0, soft_max=4.0)


def start(name):
    g = fresh_group(name)
    gi = g.nodes.new("NodeGroupInput")
    go = g.nodes.new("NodeGroupOutput")
    set_loc(gi, -350, -200)
    return g, gi, go, B(g, 0, 400)


def finish(g, go, b):
    organize(g, b, go)
    for s in go.inputs:
        s.hide = not s.is_linked and s.name == ""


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
        a = b.attr(name, "LIGHT")
        if isinstance(default, float):
            return b.mixf(a.outputs["Alpha"], default, a.outputs["Factor"])
        return b.mixc(a.outputs["Alpha"], default, a.outputs["Color"])

    vals = [("Dir", "VECTOR", ev.outputs["Direction"]), ("Color", "RGBA", col),
            ("Ambient", "RGBA", b.attr("zzz_ambient").outputs["Color"]),
            ("Rim Color", "RGBA", lattr("zzz_rim_color", (1.0, 1.0, 1.0))),
            ("Rim Intensity", "FLOAT", lattr("zzz_rim_intensity", 1.0)),
            ("Rim Style Height", "FLOAT", lattr("zzz_rim_style_height", 1.0)),
            ("Rim Style Below", "FLOAT", lattr("zzz_rim_style_below", 1.0)),
            ("Rim Rotation", "VECTOR", b.v("SCALE", b.xyz(b.attr("zzz_rim_rot_x", "LIGHT", "Rim rotation X (deg)").outputs["Fac"],
                                                          b.attr("zzz_rim_rot_y", "LIGHT", "Rim rotation Y (deg)").outputs["Fac"],
                                                          b.attr("zzz_rim_rot_z", "LIGHT", "Rim rotation Z (deg)").outputs["Fac"]),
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
    b.new_frame("", rows=1)
    sb = b.bundle([("Albedo", "RGBA", albedo), ("Normal", "VECTOR", nm.outputs[0]), ("Geo Normal", "VECTOR", geo.outputs["Normal"]),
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


def weighted(b, g, acc):
    w = b.group("ZZZ Light Weight", "ENV lights").outputs["Weight"]
    for k in ("Diffuse Light", "Glossy Light", "Transmission Light"):
        s = acc.inputs[k]
        if not s.is_linked:
            continue
        src = s.links[0].from_socket
        g.links.remove(s.links[0])
        g.links.new(b.v("SCALE", src, scale=w, label="ENV lights weight"), s)


def light_weight():
    g, gi, go, b = start("ZZZ Light Weight")
    sock(g, "Weight", OUT, F)
    b.new_frame("Character Light Only", rows=6, color=(0.2, 0.22, 0.12))
    lid = b.attr("zzz_light_id", "LIGHT", "this light's character id").outputs["Fac"]
    oid = b.attr("zzz_light_id", "OBJECT", "this object's character id").outputs["Fac"]
    off = b.attr("zzz_env_off", "OBJECT", "ENV lights off").outputs["Fac"]
    own = b.m("LESS_THAN", b.m("ABSOLUTE", b.m("SUBTRACT", lid, oid)), 0.5, label="the character's own light")
    g.links.new(b.mixf(off, 1.0, own, label="ENV off: only its own light"), go.inputs["Weight"])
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
    pw = b.v("SUBTRACT", b.new("ShaderNodeNewGeometry").outputs["Position"], hp)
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
    s = b.unbundle(gi.outputs["Surface"], [("Geo Normal", "VECTOR")])
    l = b.unbundle(gi.outputs["Light"], [("Dir", "VECTOR"), ("Shadow Strength", "FLOAT"), ("Shadow Filter", "FLOAT")])
    w = b.unbundle(gi.outputs["Weights"], WEIGHTS)
    b.new_frame("Ray Start", rows=6, color=(0.2, 0.22, 0.12))
    geo = b.new("ShaderNodeNewGeometry")
    p = b.v("ADD", geo.outputs["Position"], b.v("SCALE", s["Geo Normal"], scale=gi.outputs["Normal Bias"]))
    p = b.v("ADD", p, b.v("SCALE", l["Dir"], scale=b.m("MULTIPLY", gi.outputs["Face Mask"], 0.15)))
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
    b.new_frame("Shadow", rows=5, color=(0.25, 0.15, 0.12))
    lt = b.m("MULTIPLY", sv, 2.0, clamp=True)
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


def rim():
    g, gi, go, b = start("ZZZ Rim")
    sock(g, "Surface", IN, BU)
    sock(g, "Light", IN, BU)
    sock(g, "ID Params", IN, BU)
    sock(g, "NdotL", IN, F)
    sock(g, "Lit", IN, F, 1.0)
    sock(g, "Rim", OUT, C)
    b.new_frame("", rows=3)
    s = b.unbundle(gi.outputs["Surface"], SURF)
    l = b.unbundle(gi.outputs["Light"], LIGHT)
    p = b.unbundle(gi.outputs["ID Params"], IDP)
    lit = gi.outputs["Lit"]
    b.new_frame("Smoothstep", rows=4, color=(0.15, 0.2, 0.25))
    ci, co = b.closure([("X", "FLOAT")], [("Y", "FLOAT")], "Smoothstep")
    g.links.new(b.smooth01(ci.outputs["X"]), co.inputs["Y"])
    ss = co.outputs[0]
    b.new_frame("Fresnel", rows=7, color=(0.12, 0.15, 0.25))
    dist = b.new("ShaderNodeCameraData").outputs["View Distance"]
    k = b.m("MINIMUM", b.m("MULTIPLY", dist, 0.083333336), 1.0)
    thr = b.m("MULTIPLY_ADD", k, -0.3, 0.6)
    fr = b.m("SUBTRACT", 1.0, b.v("DOT_PRODUCT", s["View"], s["Normal"]))
    rm = b.evaluate(ss, [("X", "FLOAT", b.m("MULTIPLY", b.m("SUBTRACT", fr, thr), 5.0, clamp=True))], [("Y", "FLOAT")], "Fresnel edge")["Y"]
    b.new_frame("Rim Rotation", rows=5, color=(0.2, 0.15, 0.25))
    rup = b.new("ShaderNodeVectorRotate", "Rim up axis", rotation_type="EULER_XYZ")
    b.put(rup.inputs["Vector"], (0.0, 0.0, 1.0))
    g.links.new(l["Rim Rotation"], rup.inputs["Rotation"])
    rdir = b.new("ShaderNodeVectorRotate", "Rim light direction", rotation_type="EULER_XYZ")
    g.links.new(l["Dir"], rdir.inputs["Vector"])
    g.links.new(l["Rim Rotation"], rdir.inputs["Rotation"])
    up, ld = rup.outputs[0], rdir.outputs[0]
    b.new_frame("Back Light", rows=8, color=(0.12, 0.15, 0.25))
    back = b.m("MULTIPLY_ADD", b.sat(b.m("MULTIPLY_ADD", b.v("DOT_PRODUCT", s["View"], ld), -0.5, 0.5)), 0.8, 0.2)
    nz = b.v("DOT_PRODUCT", s["Normal"], up)
    hs = b.evaluate(ss, [("X", "FLOAT", b.m("MULTIPLY", b.m("SUBTRACT", b.m("POWER", b.m("MULTIPLY_ADD", nz, 0.5, 0.5), 2.0), 0.2), 1.25, clamp=True))], [("Y", "FLOAT")], "Height")["Y"]
    hy = b.m("MULTIPLY", hs, b.m("MULTIPLY_ADD", b.m("POWER", hs, 5.0), 0.5, 0.5))
    hy = b.m("MULTIPLY_ADD", b.m("SUBTRACT", hy, 0.1), l["Rim Style Height"], 0.1, label="_RimGlowStyleForChara.x: 0.1 + x (h - 0.1)")
    ndl = b.m("ADD", gi.outputs["NdotL"], b.m("SUBTRACT", b.v("DOT_PRODUCT", s["Normal"], ld), b.v("DOT_PRODUCT", s["Normal"], l["Dir"])),
              label="N.L with the rim rotation applied")
    nlt = b.m("MULTIPLY_ADD", b.m("MULTIPLY_ADD", ndl, 0.5, 0.5), 1.4, 0.1)
    b.new_frame("Below / Distance", rows=6, color=(0.12, 0.15, 0.25))
    vz = b.v("DOT_PRODUCT", s["View"], up)
    vcb = s["VC B"]
    dk = b.mixf(b.m("GREATER_THAN", vcb, 0.001), b.m("ADD", s["Metal"], 2.5), 4.5)
    down = b.m("MULTIPLY_ADD", b.m("MULTIPLY", vz, -1.0, clamp=True), dk, -0.5)
    down = b.m("MULTIPLY_ADD", down, l["Rim Style Below"], 1.0, label="_RimGlowStyleForChara.y: 1 + y (sat(-V.z) k - 0.5)")
    fade = b.m("MULTIPLY_ADD", b.m("MULTIPLY_ADD", dist, 0.2, -1.0, clamp=True), -0.7, 1.0)
    b.new_frame("Light Tint", rows=6, color=(0.25, 0.25, 0.12))
    lc = l["Color"]
    l2 = b.v("MULTIPLY", lc, lc)
    l4 = b.v("MULTIPLY", l2, l2)
    l8 = b.v("MULTIPLY", l4, l4)
    lr, lg, lb = b.sep(lc)
    mean = b.m("MULTIPLY", b.m("ADD", b.m("ADD", lr, lg), lb), 0.33)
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
               b.m("MULTIPLY", b.m("MULTIPLY", down, fade), shade))
    half = b.mixf(b.m("GREATER_THAN", vcb, 0.5), 48.0, 24.0, label="48, or 24 where vertex B > 0.5")
    amp = b.m("MULTIPLY", b.m("MULTIPLY", l["Rim Intensity"], half), mask)
    col = b.v("MULTIPLY", b.v("MULTIPLY", tint, base), b.v("MULTIPLY", p["Rim Glow Light Color"], l["Rim Color"]))
    rc = b.v("SCALE", col, scale=amp)
    cr, cg, cb2 = b.sep(rc)
    ssum = b.m("ADD", b.m("ADD", cr, cg), cb2)
    boost = b.m("MULTIPLY_ADD", b.m("MULTIPLY", ssum, ssum), 0.05, 1.0)
    g.links.new(b.v("SCALE", rc, scale=boost), go.inputs["Rim"])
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
    u1 = b.new("ShaderNodeUVMap", uv_map="UV1").outputs["UV"]
    t = fx_time(b)
    tset = b.switch("VECTOR", G["UV2"], u0, u1, "_SecondaryEmissionUseUV2")
    tuv = b.v("ADD", b.v("MULTIPLY_ADD", tset, b.v("SCALE", G["Tex Scale"], scale=fx_size(b)), G["Tex Offset"]), b.v("SCALE", fx_dir(b, G["Tex Speed"]), scale=t), label="tex UV")
    mset = b.switch("VECTOR", G["Mask Follows Tex UV"], b.switch("VECTOR", G["Mask UV2"], u0, u1, "mask UV0 or UV1"), tset, "mask UV set")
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
    b.put(cpos.inputs[0], b.new("ShaderNodeNewGeometry").outputs["Position"])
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
    u1 = b.new("ShaderNodeUVMap", uv_map="UV1").outputs["UV"]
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
    sock(g, "Map", IN, CL)
    sock(g, "Front Min", IN, F, 0.4)
    sock(g, "Up Limit", IN, F, 0.45)
    sock(g, "Alpha", OUT, F)
    sock(g, "Game Alpha", OUT, F)
    b.new_frame("", rows=1)
    s = b.unbundle(gi.outputs["Surface"], [("View", "VECTOR"), ("OD2 R", "FLOAT")])
    V = s["View"]
    b.new_frame("Head Frame", rows=8, color=(0.2, 0.22, 0.12))
    fwd = b.attr("zzz_head_fwd", "OBJECT").outputs["Vector"]
    side = b.attr("zzz_head_side", "OBJECT").outputs["Vector"]
    up = b.attr("zzz_head_up", "OBJECT").outputs["Vector"]
    hp = b.attr("zzz_head_pos", "OBJECT").outputs["Vector"]
    rmin = b.attr("zzz_st_min", "OBJECT").outputs["Vector"]
    rsize = b.attr("zzz_st_size", "OBJECT").outputs["Vector"]
    depth = b.attr("zzz_st_depth", "OBJECT").outputs["Factor"]
    drange = b.attr("zzz_st_drange", "OBJECT").outputs["Vector"]
    dmin, dspan, _ = b.sepxyz(drange)
    b.new_frame("Brow March", rows=10, color=(0.25, 0.15, 0.12))
    rel = b.v("SUBTRACT", b.new("ShaderNodeNewGeometry").outputs["Position"], hp)
    vf = b.m("MAXIMUM", b.v("DOT_PRODUCT", V, fwd), 0.02)
    fp = b.v("DOT_PRODUCT", rel, fwd)

    def hit(d):
        t = b.m("DIVIDE", b.m("SUBTRACT", fp, d), vf)
        q = b.v("SUBTRACT", rel, b.v("SCALE", V, scale=t))
        uv = b.v("DIVIDE", b.v("SUBTRACT", b.xyz(b.v("DOT_PRODUCT", q, side), b.v("DOT_PRODUCT", q, up), 0.0), rmin), rsize)
        return t, uv, b.evaluate(gi.outputs["Map"], [("UV", "VECTOR", uv)], [("Mask", "FLOAT"), ("Depth", "FLOAT")], "Eyebrow map")

    ri, ro = b.repeat([("Depth", "FLOAT", depth)], 3)
    t, uv, smp = hit(ri.outputs["Depth"])
    g.links.new(b.m("MULTIPLY_ADD", smp["Depth"], dspan, dmin), ro.inputs["Depth"])
    t, uv, smp = hit(ro.outputs["Depth"])
    inside = b.m("MULTIPLY", b.m("MULTIPLY", b.m("GREATER_THAN", b.sepxyz(uv)[0], 0.0), b.m("LESS_THAN", b.sepxyz(uv)[0], 1.0)),
                 b.m("MULTIPLY", b.m("GREATER_THAN", b.sepxyz(uv)[1], 0.0), b.m("LESS_THAN", b.sepxyz(uv)[1], 1.0)))
    mask = b.m("MULTIPLY", b.m("MULTIPLY", smp["Mask"], inside), b.m("GREATER_THAN", t, 0.0))
    b.new_frame("View Angle", rows=6, color=(0.15, 0.2, 0.25))
    fm = gi.outputs["Front Min"]
    f = b.sat(b.m("DIVIDE", b.m("SUBTRACT", vf, fm), b.m("MAXIMUM", b.m("SUBTRACT", 1.0, fm), 0.001)))
    ul = gi.outputs["Up Limit"]
    u = b.sat(b.m("DIVIDE", b.m("SUBTRACT", ul, b.v("DOT_PRODUCT", up, V)), b.m("MAXIMUM", ul, 0.001)))
    k = b.m("MULTIPLY", b.m("MINIMUM", f, u), mask, label="see-through amount")
    b.new_frame("Alpha", rows=1, color=(0.25, 0.25, 0.12))
    a = b.mixf(k, 1.0, s["OD2 R"])
    st = b.attr("zzz_see_through_strength").outputs["Fac"]
    a = b.sat(b.m("SUBTRACT", 1.0, b.m("MULTIPLY", b.m("SUBTRACT", 1.0, a), st)))
    g.links.new(a, go.inputs["Alpha"])
    b.new_frame("Game Alpha", rows=4, color=(0.25, 0.25, 0.12))
    fr = b.sat(b.m("DIVIDE", b.m("SUBTRACT", b.v("DOT_PRODUCT", V, fwd), fm), b.m("MAXIMUM", b.m("SUBTRACT", 1.0, fm), 0.001)))
    ga = b.mixf(b.m("MINIMUM", fr, u), 1.0, s["OD2 R"], label="game alpha, no mask")
    ga = b.sat(b.m("SUBTRACT", 1.0, b.m("MULTIPLY", b.m("SUBTRACT", 1.0, ga), st)))
    g.links.new(ga, go.inputs["Game Alpha"])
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
    b.new_frame("Width", rows=9, color=(0.25, 0.2, 0.12))
    cam = b.new("ShaderNodeCameraData")
    d = b.m("MULTIPLY", cam.outputs["View Z Depth"], b.attr("zzz_outline_tan").outputs["Fac"], label="d")
    s = b.m("MULTIPLY", d, 10.0, clamp=True)
    wf = b.m("MULTIPLY", gi.outputs["Weapon"], 1.0, label="Weapon")
    base = b.mixf(wf, 0.005, 0.007, label="Base Width")
    w0 = b.m("MULTIPLY_ADD", b.m("SUBTRACT", d, 0.1, clamp=True), b.m("MULTIPLY_ADD", s, -0.00105, base), b.m("MULTIPLY", s, 0.00105))
    wp = b.mixf(b.m("MULTIPLY_ADD", d, 0.5, -1.05, clamp=True), w0, 0.0035, label="perspective width (m)")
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
    push = b.m("MULTIPLY", b.m("SUBTRACT", gb, 0.502), gi.outputs["Z Offset"])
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


def standard():
    g, gi, go, b = start("ZZZ Avatar Standard")
    pt = g.interface.new_panel("Textures")
    for n, d in (("Albedo", (0.8, 0.8, 0.8)), ("LightTex", (0.5, 0.5, 0.5)), ("OtherData", (1.0, 0.0, 0.0)),
                 ("OtherData2", (1.0, 0.5, 0.0))):
        sock(g, n, IN, C, d, parent=pt)
    sock(g, "Albedo Alpha", IN, F, 1.0, parent=pt)
    sock(g, "Face SDF Map", IN, CL, parent=pt)
    sock(g, "Eye Color Map", IN, CL, parent=pt)
    sock(g, "MatCap Map", IN, CL, parent=pt)
    sock(g, "See Through Map", IN, CL, parent=pt)
    sock(g, "Hair Shadow Map", IN, CL, parent=pt)
    pf = g.interface.new_panel("Features (switches)")
    sock(g, "Face", IN, BO, False, parent=pf)
    sock(g, "Eye", IN, BO, False, parent=pf)
    sock(g, "LUT Grade", IN, BO, True, parent=pf)
    sock(g, "MatCap", IN, BO, False, parent=pf)
    sock(g, "Hair Shadow", IN, BO, True, parent=pf)
    sock(g, "Hair Shadow Screen Space", IN, BO, True, parent=pf)
    sock(g, "Hair Shadow Width", IN, F, 0.6, parent=pf, lo=0.0, hi=3.0)
    sock(g, "Specular", IN, BO, True, parent=pf)
    sock(g, "Rim", IN, BO, True, parent=pf)
    sock(g, "Emission", IN, BO, False, parent=pf)
    sock(g, "Cloth Shading", IN, BO, True, parent=pf)
    sock(g, "Transparent", IN, BO, False, parent=pf)
    sock(g, "Additive", IN, BO, False, parent=pf)
    sock(g, "See Through", IN, BO, False, parent=pf)
    sock(g, "See Through Front Min", IN, F, -0.2, parent=pf, lo=-1.0, hi=0.99)
    sock(g, "See Through Up Limit", IN, F, 2.0, parent=pf, lo=0.01, hi=2.0)
    sock(g, "See Through Stencil", IN, BO, False, parent=pf)
    sock(g, "SSS", IN, BO, True, parent=pf)
    sock(g, "Outline Pass", IN, BO, False, parent=pf)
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
    pw = g.interface.new_panel("W-Engine glow (signature engine: secondary emission)", default_closed=True)
    sock(g, "W-Engine Glow", IN, BO, False, parent=pw)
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
    sock(g, "Glow Always", IN, BO, False, parent=pw)
    sock(g, "Glow B Always", IN, BO, False, parent=pb)
    sock(g, "Screen Always", IN, BO, False, parent=ps)
    pn = g.interface.new_panel("Crowd NPC colours (channel mixer)", default_closed=True)
    sock(g, "Channel Mixer", IN, BO, False, parent=pn)
    sock(g, "Channel Mix Map", IN, C, (0.0, 0.0, 0.0), parent=pn)
    sock(g, "Channel Mix Alpha", IN, F, 0.0, parent=pn, lo=0.0, hi=1.0)
    sock(g, "Channel Mix UV4", IN, BO, False, parent=pn)
    sock(g, "Channel Mix Sampler", IN, CL, parent=pn)
    for n, d in MIXER:
        sock(g, n, IN, C, d, parent=pn)
    param_sockets(g)
    po = g.interface.new_panel("Outline (ID 1-5; face: vertex colour B bits 0-1 -> 1-3)", default_closed=True)
    sock(g, "Outline Width", IN, F, 1.0, parent=po)
    sock(g, "Outline Z Offset", IN, F, 0.001, parent=po)
    for i in range(1, 6):
        sock(g, "Outline Color %d" % i, IN, C, (0.0, 0.0, 0.0), parent=po)
    for i in range(1, 6):
        sock(g, "Outline Albedo %d" % i, IN, F, 1.0, parent=po, lo=0.0, hi=1.0)
    sock(g, "Shader", OUT, S)
    sock(g, "Displacement", OUT, V)
    G = gi.outputs
    b.rowh = 260
    b.new_frame("Material", rows=1, color=(0.2, 0.2, 0.2), colw=300)
    MB = b.bundle([(n, t, G[n]) for n, t in MAT], "Material bundle")
    b.new_frame("Channel Mixer", rows=2, color=(0.25, 0.2, 0.15), colw=300)
    uv4 = b.new("ShaderNodeUVMap", "UV3 = game TEXCOORD3 (_ChannelMixerUsingUV4)", uv_map="UV3").outputs["UV"]
    cs = b.evaluate(G["Channel Mix Sampler"], [("UV", "VECTOR", uv4)], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Mask at UV4")
    cmap = b.switch("RGBA", G["Channel Mix UV4"], G["Channel Mix Map"], cs["Color"], "mask UV0 or UV4")
    calp = b.switch("FLOAT", G["Channel Mix UV4"], G["Channel Mix Alpha"], cs["Alpha"], "mask alpha UV0 or UV4")
    cm = b.group("ZZZ Channel Mixer", Albedo=G["Albedo"], Color=G["Color"], Mix__Map=cmap,
                 Mix__Alpha=calp, **{n.replace(" ", "__"): G[n] for n, d in MIXER})
    alb_in = b.switch("RGBA", G["Channel Mixer"], G["Albedo"], cm.outputs["Albedo"], "Channel Mixer")
    b.new_frame("Surface", rows=2, color=(0.25, 0.2, 0.15), colw=300)
    sf = b.group("ZZZ Surface")
    g.links.new(alb_in, sf.inputs["Albedo"])
    for n in ("LightTex", "OtherData", "OtherData2"):
        g.links.new(G[n], sf.inputs[n])
    g.links.new(MB, sf.inputs["Material"])
    sl = b.group("ZZZ Light", "ZZZ Light (per light)")
    g.links.new(b.unbundle(sf.outputs["Surface"], [("Normal", "VECTOR")], "Normal")["Normal"], sl.inputs["Normal"])
    ID = sf.outputs["ID"]
    b.new_frame("ID Values", rows=6, color=(0.15, 0.2, 0.25), colw=300)
    idp = b.bundle([(n, t, b.index_switch(t, ID, [G["%s %d" % (n, i)] for i in range(1, 6)], n)) for n, t, d in PER], "ID params")
    b.new_frame("Eye", rows=2, color=(0.22, 0.15, 0.2), colw=300)
    ey = b.group("ZZZ Eye", Surface=sf.outputs["Surface"], Eye__Color__Map=G["Eye Color Map"], Albedo__Alpha=G["Albedo Alpha"])
    SE = b.switch("BUNDLE", G["Eye"], sf.outputs["Surface"], ey.outputs["Surface"], "Eye")
    b.new_frame("Nose Line", rows=2, color=(0.22, 0.15, 0.2), colw=300)
    nl = b.group("ZZZ Nose Line", Surface=SE, Albedo__Alpha=G["Albedo Alpha"], Line__Color=G["Outline Color 3"],
                 Hori__Disappear=G["Nose Line Hori"], LookDown__Disappear=G["Nose Line LookDown"])
    SE = b.switch("BUNDLE", G["Nose Line"], SE, nl.outputs["Surface"], "Nose Line")
    b.new_frame("MatCap", rows=2, color=(0.25, 0.25, 0.12), colw=300)
    mcg = b.group("ZZZ MatCap", Surface=SE, ID__Params=idp, Material=MB, MatCap__Map=G["MatCap Map"],
                  ID=sf.outputs["ID"], Emission=G["Emission"])
    SU = b.switch("BUNDLE", G["MatCap"], SE, mcg.outputs["Surface"], "MatCap")
    LI = sl.outputs["Light"]
    b.new_frame("Toon Bands", rows=2, color=(0.12, 0.2, 0.2), colw=300)
    bb = b.group("ZZZ Body Bands", Surface=SU, Light=LI, ID__Params=idp)
    fs = b.group("ZZZ Face SDF", Surface=SU, Light=LI, ID__Params=idp, Body__Weights=bb.outputs["Weights"], SDF__Map=G["Face SDF Map"], Hair__Map=G["Hair Shadow Map"], Hair__Shadow=G["Hair Shadow"],
                 Screen__Space=G["Hair Shadow Screen Space"], Width=G["Hair Shadow Width"])
    wts = b.switch("BUNDLE", G["Face"], bb.outputs["Weights"], fs.outputs["Weights"], "Face")
    b.new_frame("Shadows", rows=3, color=(0.2, 0.22, 0.12), colw=300)
    fmask = b.switch("FLOAT", G["Face"], 0.0, fs.outputs["Face Mask"], "face mask")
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
    fkeep = b.m("MULTIPLY", b.switch("FLOAT", G["Face"], 0.0, 1.0, "is face"),
                b.m("MULTIPLY", b.m("LESS_THAN", sva["VC A"], 0.5), b.m("LESS_THAN", ID, 0.5)),
                label="game face fp 118-120, 691: ID1 and vertex alpha < 0.5 keep plain albedo")
    alb = b.mixc(fkeep, alb, al)
    alb = b.switch("RGBA", G["Eye"], alb, ca.outputs["Albedo"], "Eye Curve")
    b.new_frame("Specular", rows=2, color=(0.25, 0.25, 0.12), colw=300)
    sp = b.group("ZZZ Specular", Surface=SU, Light=LI, ID__Params=idp, Material=MB, Albedo=alb, NdotL=ndl, X=bb.outputs["X"])
    spc = b.switch("RGBA", G["Specular"], (0.0, 0.0, 0.0, 1.0), b.v("SCALE", sp.outputs["Specular"], scale=slit, label="specular in cast shadow"), "Specular")
    b.new_frame("Rim", rows=2, color=(0.12, 0.15, 0.25), colw=300)
    rm = b.group("ZZZ Rim", Surface=SU, Light=LI, ID__Params=idp, NdotL=ndl, Lit=slit)
    rtype = b.attr("zzz_rim_type", label="Rim type (scene: 0 soft, 1 hard)").outputs["Fac"]
    rsoft = b.v("SCALE", rm.outputs["Rim"], scale=b.m("SUBTRACT", 1.0, rtype, clamp=True), label="soft rim (off when hard)")
    rmc = b.switch("RGBA", G["Rim"], (0.0, 0.0, 0.0, 1.0), rsoft, "Rim")
    b.new_frame("Combine", rows=1, color=(0.2, 0.2, 0.2), colw=300)
    cb = b.group("ZZZ Combine", Surface=SU, Light=LI, ID__Params=idp, Albedo=alb, Light__Result=df.outputs["Light Result"],
                 Specular=spc, Rim=rmc, Emission=G["Emission"])
    b.new_frame("Outline", rows=6, color=(0.25, 0.15, 0.12), colw=300)
    OP = G["Outline Pass"]
    hull = b.switch("FLOAT", OP, 0.0, 1.0, "Outline Pass")
    ovc = b.new("ShaderNodeVertexColor", "Vertex colour Col", layer_name="Col")
    _, _, ovb = b.sep(ovc.outputs["Color"])
    fidx = b.m("MINIMUM", b.m("FLOORED_MODULO", b.m("FLOOR", b.m("MULTIPLY_ADD", srgb_byte(b, ovb), 255.0, 0.5)), 4.0), 2.0, label="face: B & 3 -> colour 1-3")
    oidx = b.switch("FLOAT", G["Face"], ID, fidx, "Outline colour index")
    b.new_frame(None, rows=3, color=(0.25, 0.15, 0.12), colw=300)
    occ = b.index_switch("RGBA", oidx, [G["Outline Color %d" % i] for i in range(1, 6)], "Outline colour")
    oca = b.index_switch("FLOAT", oidx, [G["Outline Albedo %d" % i] for i in range(1, 6)], "Outline albedo mix")
    oc = b.group("ZZZ Outline Color", Surface=sf.outputs["Surface"], Light=LI, Color=G["Color"], Outline__Color=occ, Outline__Albedo=oca)
    b.new_frame(None, rows=2, color=(0.25, 0.15, 0.12), colw=300)
    oh = b.group("ZZZ Outline Hull", Width=G["Outline Width"], Z__Offset=G["Outline Z Offset"])
    g.links.new(b.switch("VECTOR", OP, (0.0, 0.0, 0.0), oh.outputs["Displacement"], "Outline Pass"), go.inputs["Displacement"])
    b.new_frame("W-Engine Glow", rows=3, color=(0.25, 0.2, 0.12), colw=300)
    wg = b.group("ZZZ Secondary Emission", "W-Engine glow (game secondary emission layer A)", Albedo=al, Maps=G["Glow Maps"],
                 Color=G["Glow Color"], Color__2=G["Glow Color 2"], Two__Colors=G["Glow Two Colors"], Tex__RGB=G["Glow Tex RGB"],
                 Mask__Channel=G["Glow Mask Channel"], UV2=G["Glow UV2"], Mask__Follows__Tex__UV=G["Glow Mask Follows Tex UV"],
                 Mask__UV2=G["Glow Mask UV2"], Tex__Scale=G["Glow Tex Scale"], Tex__Offset=G["Glow Tex Offset"], Mask__Scale=G["Glow Mask Scale"],
                 Mask__Offset=G["Glow Mask Offset"], Tex__Speed=G["Glow Tex Speed"], Mask__Speed=G["Glow Mask Speed"],
                 Multiply__Albedo=G["Glow Multiply Albedo"], Blend__Mode=G["Glow Blend Mode"])
    wb = b.group("ZZZ Secondary Emission", "W-Engine glow B (game special weapon emission)", Albedo=al, Maps=G["Glow B Maps"],
                 Color=G["Glow B Color"], Color__2=G["Glow B Color 2"], Two__Colors=G["Glow B Two Colors"], Tex__RGB=G["Glow B Tex RGB"],
                 Mask__Channel=G["Glow B Mask Channel"], UV2=G["Glow B UV2"], Mask__Follows__Tex__UV=False, Mask__UV2=G["Glow B Mask UV2"],
                 Tex__Scale=G["Glow B Tex Scale"], Tex__Offset=G["Glow B Tex Offset"], Mask__Scale=G["Glow B Mask Scale"],
                 Mask__Offset=G["Glow B Mask Offset"], Tex__Speed=G["Glow B Tex Speed"], Mask__Speed=G["Glow B Mask Speed"],
                 Multiply__Albedo=G["Glow B Multiply Albedo"], Blend__Mode=G["Glow B Blend Mode"])
    wsi = b.group("ZZZ Screen Image", "W-Engine screen image", Maps=G["Screen Maps"], Color=G["Screen Color"],
                  Color__Alpha=G["Screen Color Alpha"], Multiply=G["Screen Multiply"], Tex__Scale=G["Screen Tex Scale"],
                  Tex__Offset=G["Screen Tex Offset"], UV__Move=G["Screen UV Move"], Mask__UV2=G["Screen Mask UV2"],
                  Mask__Scale=G["Screen Mask Scale"], Mask__Offset=G["Screen Mask Offset"], Screen__Scale=G["Screen Scale"],
                  Blink=G["Screen Blink"], Blink__Frequency=G["Screen Blink Frequency"], Blink__Min=G["Screen Blink Min"],
                  Blink__Max=G["Screen Blink Max"])
    one = (1.0, 1.0, 1.0, 1.0)
    zero = (0.0, 0.0, 0.0, 1.0)

    def layer(node, switch, always, label):
        s = b.m("MULTIPLY", G["Glow Strength"], fx_bright(b), label=label + " strength * live brightness")
        e = b.v("MULTIPLY", b.v("SCALE", node.outputs["Emission"], scale=s), fx_tint(b), label=label + " emission * strength * live tint")
        d = b.v("SCALE", b.v("SUBTRACT", node.outputs["Factor"], (1.0, 1.0, 1.0)), scale=s, label=label + " (factor - 1) * strength")
        up = b.v("MULTIPLY", b.v("MAXIMUM", d, (0.0, 0.0, 0.0)), fx_tint(b), label=label + " brightening part * live tint")
        f = b.v("ADD", b.v("ADD", up, b.v("MINIMUM", d, (0.0, 0.0, 0.0))), (1.0, 1.0, 1.0), label=label + " 1 + tinted gain + darkening")
        if switch is not None:
            e = b.switch("RGBA", switch, zero, e, label)
            f = b.switch("RGBA", switch, one, f, label)
        e = b.switch("RGBA", always, b.switch("RGBA", G["W-Engine Glow"], zero, e, "W-Engine Glow"), e, label + " always on (material)")
        f = b.switch("RGBA", always, b.switch("RGBA", G["W-Engine Glow"], one, f, "W-Engine Glow"), f, label + " always on (material)")
        return e, f

    ea, fa = layer(wg, None, G["Glow Always"], "glow A")
    eb, fb = layer(wb, G["Glow B"], G["Glow B Always"], "glow B")
    es, fs = layer(wsi, G["Screen Image"], G["Screen Always"], "screen")
    wgf = b.v("MULTIPLY", b.v("MULTIPLY", fa, fb), fs, label="all glow factors")
    wgc = b.v("ADD", b.v("MULTIPLY", b.v("ADD", b.v("MULTIPLY", ea, fb), eb), fs), es, label="((A * fB) + B) * fScreen + screen")
    b.new_frame("Lighting", rows=3, color=(0.2, 0.22, 0.12), colw=300)
    acc = b.new("ShaderNodeLightAccumulation")
    g.links.new(b.switch("RGBA", OP, b.v("MULTIPLY", cb.outputs["Diffuse Light"], wgf), oc.outputs["Diffuse Light"], "toon or outline"),
                acc.inputs["Diffuse Light"])
    b.put(acc.inputs["Diffuse Color"], (1.0, 1.0, 1.0, 1.0))
    g.links.new(b.switch("RGBA", OP, b.v("MULTIPLY", cb.outputs["Glossy Light"], wgf), (0.0, 0.0, 0.0, 1.0), "no glossy on outline"),
                acc.inputs["Glossy Light"])
    b.put(acc.inputs["Glossy Color"], (1.0, 1.0, 1.0, 1.0))
    weighted(b, g, acc)
    cem = b.v("SCALE", b.v("MULTIPLY", G["Custom Emission Map"], G["Custom Emission Color"]),
              scale=b.m("MULTIPLY", G["Custom Emission Strength"], G["Custom Emission Mask"]), label="custom emission: map * colour * strength * mask")
    cem = b.switch("RGBA", G["Custom Emission"], (0.0, 0.0, 0.0, 1.0), cem, "Custom Emission")
    cem = b.v("ADD", cem, wgc)
    unl = b.v("ADD", b.v("MULTIPLY", cb.outputs["Unlit"], wgf), cem, label="game unlit * glow factor + custom emission")
    em = b.new("ShaderNodeEmission")
    g.links.new(b.switch("RGBA", OP, unl, oc.outputs["Unlit"], "outline: + colour * ambient"), em.inputs["Color"])
    add = b.new("ShaderNodeAddShader")
    g.links.new(acc.outputs[0], add.inputs[0])
    g.links.new(em.outputs[0], add.inputs[1])
    b.new_frame("AOV", rows=3, color=(0.15, 0.2, 0.25), colw=300)
    aov = b.new("ShaderNodeOutputAOV", "AOV zzz_character", aov_name="zzz_character")
    hgrade = b.m("SUBTRACT", 1.0, b.m("MULTIPLY", hull, b.switch("FLOAT", G["Face"], 1.0, 0.0, "body outline is not graded")))
    b.put(aov.inputs["Value"], b.m("MULTIPLY", b.switch("FLOAT", G["LUT Grade"], 0.0, 1.0, "LUT Grade"), hgrade))
    aova = b.new("ShaderNodeOutputAOV", "AOV zzz_ambient", aov_name="zzz_ambient")
    g.links.new(b.switch("RGBA", OP, cb.outputs["Ambient"], (0.0, 0.0, 0.0, 1.0)), aova.inputs["Color"])
    b.new_frame("Hair Shadow", rows=8, color=(0.25, 0.2, 0.12), colw=300)
    hv = b.group("ZZZ Hair Shadow Vector", Width=G["Hair Shadow Width"])
    aovv = b.new("ShaderNodeOutputAOV", "AOV zzz_hs_vec", aov_name="zzz_hs_vec")
    b.put(aovv.inputs["Color"], hv.outputs["Vector"])
    on = b.m("MULTIPLY", b.switch("FLOAT", G["Face"], 0.0, 1.0, "is face"),
             b.m("MULTIPLY", b.switch("FLOAT", G["Hair Shadow"], 0.0, 1.0, "hair shadow on"), b.switch("FLOAT", G["Hair Shadow Screen Space"], 0.0, 1.0, "screen space")))
    sund = b.group("ZZZ Sun Dir").outputs["Dir"]
    ab = b.group("ZZZ Face SDF Bands", "Face bands outside the light loop (AOV)", Dir=sund, Surface=SU, ID__Params=idp,
                 SDF__Map=G["Face SDF Map"])
    flit = b.m("ADD", b.m("ADD", ab.outputs["Lit"], ab.outputs["Front"]), ab.outputs["SSS"], clamp=True)
    flit = b.mixf(ab.outputs["Mask"], 1.0, flit, label="game: receiver pass forces shadow, so only lit skin gets darker")
    flit = b.switch("FLOAT", G["Face"], 1.0, flit, "face only")
    aovf = b.new("ShaderNodeOutputAOV", "AOV zzz_hs_face", aov_name="zzz_hs_face")
    b.put(aovf.inputs["Value"], b.m("MULTIPLY", b.m("MULTIPLY", on, b.m("SUBTRACT", 1.0, hull)), flit))
    b.new_frame("Hard Rim", rows=6, color=(0.12, 0.15, 0.25), colw=300)
    rsv = b.group("ZZZ Rim Screen Vector")
    body = b.m("SUBTRACT", 1.0, hull, label="character surface, not outline")
    rvx, rvy, _ = b.sepxyz(rsv.outputs["Vector"])
    aovr = b.new("ShaderNodeOutputAOV", "AOV zzz_rim (xy: 1 cm outward on screen, z: surface)", aov_name="zzz_rim")
    b.put(aovr.inputs["Color"], b.xyz(rvx, rvy, b.m("MULTIPLY_ADD", hull, -0.5, 1.0, label="1 surface, 0.5 outline")))
    rk = b.m("MULTIPLY", b.m("MULTIPLY", rsv.outputs["Weight"], rtype), b.m("MULTIPLY", body, b.switch("FLOAT", G["Rim"], 0.0, 1.0, "Rim")))
    aovk = b.new("ShaderNodeOutputAOV", "AOV zzz_rim_k (hard rim weight)", aov_name="zzz_rim_k")
    b.put(aovk.inputs["Value"], rk)
    LIT = add.outputs[0]
    b.new_frame("Transparency", rows=4, color=(0.12, 0.2, 0.25), colw=300)
    od2a = b.unbundle(SU, [("OD2 R", "FLOAT")], "Alpha = OtherData2.R")["OD2 R"]
    alpha = b.switch("FLOAT", G["Eye"], od2a, ey.outputs["Alpha"], "Eye alpha")
    stg = b.group("ZZZ See Through", Surface=SU, Map=G["See Through Map"], Front__Min=G["See Through Front Min"],
                  Up__Limit=G["See Through Up Limit"])
    exact = b.attr("zzz_st_exact", label="F12 exact see-through").outputs["Fac"]
    alpha = b.switch("FLOAT", G["See Through"], alpha, b.mixf(exact, stg.outputs["Alpha"], 1.0), "See-through hair alpha")
    aovh = b.new("ShaderNodeOutputAOV", "AOV zzz_st_hair", aov_name="zzz_st_hair")
    b.put(aovh.inputs["Value"], b.switch("FLOAT", G["See Through"], 0.0, b.m("SUBTRACT", 1.0, stg.outputs["Game Alpha"]), "fringe see-through"))
    aove = b.new("ShaderNodeOutputAOV", "AOV zzz_st_eye", aov_name="zzz_st_eye")
    b.put(aove.inputs["Value"], b.switch("FLOAT", G["See Through Stencil"], 0.0, 1.0, "game stencil 144"))
    aovo = b.new("ShaderNodeOutputAOV", "AOV zzz_hs_occ (hair shadow occluder: opaque only, dithered see-through parts never cast)", aov_name="zzz_hs_occ")
    trans_occ = b.switch("FLOAT", G["See Through"], b.m("GREATER_THAN", alpha, 0.9), 1.0, "see-through fringe always casts (game: proxy)")
    occ = b.switch("FLOAT", G["Transparent"], 1.0, trans_occ, "opaque occluder")
    nocast = b.attr("zzz_hs_nocast", "OBJECT", label="Not hair: never casts").outputs["Fac"]
    occ = b.m("MULTIPLY", occ, b.m("SUBTRACT", 1.0, nocast))
    b.put(aovo.inputs["Value"], b.switch("FLOAT", G["Face"], occ, 0.0, "face, brows, lashes and eyes never cast (game: only the hair proxy casts)"))
    tr = b.new("ShaderNodeBsdfTransparent")
    blend = b.new("ShaderNodeMixShader", "Alpha blend: dst*(1-a) + col*a")
    b.put(blend.inputs[0], alpha)
    g.links.new(tr.outputs[0], blend.inputs[1])
    g.links.new(LIT, blend.inputs[2])
    black = b.new("ShaderNodeEmission")
    b.put(black.inputs["Strength"], 0.0)
    scaled = b.new("ShaderNodeMixShader", "col * a")
    b.put(scaled.inputs[0], alpha)
    g.links.new(black.outputs[0], scaled.inputs[1])
    g.links.new(LIT, scaled.inputs[2])
    addv = b.new("ShaderNodeAddShader", "Additive: dst + col*a")
    g.links.new(tr.outputs[0], addv.inputs[0])
    g.links.new(scaled.outputs[0], addv.inputs[1])
    mode = b.switch("SHADER", G["Additive"], blend.outputs[0], addv.outputs[0], "Additive")
    final = b.switch("SHADER", G["Transparent"], LIT, mode, "Transparent")
    b.new_frame(None, rows=3, color=(0.25, 0.15, 0.12), colw=300)
    noshadow = b.new("ShaderNodeMixShader", "shadow rays see through the hull")
    g.links.new(b.new("ShaderNodeLightPath").outputs["Is Shadow Ray"], noshadow.inputs[0])
    g.links.new(final, noshadow.inputs[1])
    g.links.new(b.new("ShaderNodeBsdfTransparent").outputs[0], noshadow.inputs[2])
    g.links.new(b.switch("SHADER", OP, final, noshadow.outputs[0], "Outline Pass"), go.inputs["Shader"])
    value_barrier(g, b)
    finish(g, go, b)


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
    mx = b.v("CROSS_PRODUCT", (0.0, 1.0, 0.0), uvw)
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
    clamp1 = b.v("MINIMUM", direct, (1.0, 1.0, 1.0))
    direct = b.switch("VECTOR", G["Enable HDR"], clamp1, direct, "Enable HDR (off: game clamps to 1)")
    b.new_frame("Combine", rows=8, color=(0.2, 0.2, 0.2), colw=300)
    acc = b.new("ShaderNodeLightAccumulation")
    b.put(acc.inputs["Diffuse Light"], direct)
    b.put(acc.inputs["Diffuse Color"], (1.0, 1.0, 1.0, 1.0))
    b.put(acc.inputs["Glossy Light"], (0.0, 0.0, 0.0, 1.0))
    weighted(b, g, acc)
    envc = b.switch("VECTOR", G["Enable HDR"], b.v("MINIMUM", env, (1.0, 1.0, 1.0)), env, "Enable HDR")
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


def screen():
    g, gi, go, b = start("ZZZ Screen")
    sock(g, "Base Color", IN, C, (0.05, 0.1, 0.15))
    sock(g, "Screen Map", IN, CL)
    sock(g, "Screen Map On", IN, BO, False)
    sock(g, "Turn Off Screen", IN, BO, False)
    sock(g, "Screen Scale", IN, V, (1.0, 1.0, 0.0))
    sock(g, "Screen Offset", IN, V, (0.0, 0.0, 0.0))
    sock(g, "Shader", OUT, S)
    b.new_frame("Light", rows=8, color=(0.2, 0.22, 0.12))
    geo = b.new("ShaderNodeNewGeometry")
    lb = b.group("ZZZ Light", Normal=geo.outputs["Normal"])
    l = b.unbundle(lb.outputs["Light"], [("Dir", "VECTOR"), ("Color", "RGBA")])
    hl = b.m("MULTIPLY_ADD", b.v("DOT_PRODUCT", geo.outputs["Normal"], l["Dir"]), 0.5, 0.5, label="half-Lambert")
    w = b.m("MULTIPLY_ADD", b.smooth01(b.m("MULTIPLY", b.m("SUBTRACT", hl, 0.48), 25.0)), 0.35, 0.65, label="0.65 + 0.35 x smoothstep")
    dl = b.v("SCALE", l["Color"], scale=w, label="diffuse light")
    b.new_frame("Flipbook UV", rows=10, color=(0.15, 0.2, 0.25))
    uv0 = b.new("ShaderNodeUVMap", uv_map="UV0")
    uv = b.v("MULTIPLY_ADD", uv0.outputs["UV"], gi.outputs["Screen Scale"], gi.outputs["Screen Offset"])
    cols = b.m("MAXIMUM", b.m("ROUND", b.attr("zzz_screen_cols", "OBJECT", "Columns").outputs["Fac"]), 1.0, label="columns")
    rows = b.m("MAXIMUM", b.m("ROUND", b.attr("zzz_screen_rows", "OBJECT", "Rows").outputs["Fac"]), 1.0, label="rows")
    idx = b.m("FLOORED_MODULO", b.m("ROUND", b.attr("zzz_screen_index", "OBJECT", "Index").outputs["Fac"]),
              b.m("MULTIPLY", cols, rows), label="cell index")
    cx = b.m("FLOORED_MODULO", idx, cols, label="column")
    cy = b.m("SUBTRACT", b.m("SUBTRACT", rows, 1.0), b.m("FLOOR", b.m("DIVIDE", idx, cols)), label="row from the top")
    cell = b.v("DIVIDE", b.v("ADD", uv, b.xyz(cx, cy, 0.0)), b.xyz(cols, rows, 1.0), label="atlas UV")
    b.new_frame("Screen Map", rows=4, color=(0.22, 0.15, 0.2))
    smp = b.evaluate(gi.outputs["Screen Map"], [("UV", "VECTOR", cell)], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Screen map")
    on = b.m("MULTIPLY", b.switch("FLOAT", gi.outputs["Screen Map On"], 0.0, 1.0, "Screen Map On"),
             b.switch("FLOAT", gi.outputs["Turn Off Screen"], 1.0, 0.0, "Turn Off Screen"), label="screen on")
    scr = b.v("SCALE", smp["Color"], scale=on, label="screen colour")
    b.new_frame("Combine", rows=6, color=(0.25, 0.25, 0.12))
    sr, sg, sbl = b.sep(scr)
    keep = b.m("SUBTRACT", 1.0, b.m("MAXIMUM", b.m("MAXIMUM", sr, sg), sbl), label="1 - max(screen)")
    acc = b.new("ShaderNodeLightAccumulation")
    b.put(acc.inputs["Diffuse Light"], dl)
    b.put(acc.inputs["Diffuse Color"], b.v("SCALE", gi.outputs["Base Color"], scale=keep))
    b.put(acc.inputs["Glossy Light"], (0.0, 0.0, 0.0, 1.0))
    weighted(b, g, acc)
    em = b.new("ShaderNodeEmission")
    b.put(em.inputs["Color"], scr)
    add = b.new("ShaderNodeAddShader")
    g.links.new(acc.outputs[0], add.inputs[0])
    g.links.new(em.outputs[0], add.inputs[1])
    g.links.new(add.outputs[0], go.inputs["Shader"])
    value_barrier(g, b)
    finish(g, go, b)


scene_props()
light_weight()
sun_dir()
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
combine()
secondary_emission()
screen_image()
see_through()
cast_shadow()
outline_hull()
outline_color()
hair_shadow_vector()
rim_screen_vector()
standard()
screen()
scene_pbr()
weapon_reflection()
weapon_matcap()
weapon_light()
weapon_specular()
weapon()
built = [g for g in bpy.data.node_groups if g.name.startswith("ZZZ") and g.bl_idname == "ShaderNodeTree"]
root = bpy.data.node_groups["ZZZ Avatar Standard"]
for g in built:
    g.use_fake_user = False
root["gs_keep"] = {g.name: g for g in built if g is not root}
if "gs_groups" in root.keys():
    del root["gs_groups"]
result = {g.name: len(g.nodes) for g in built}
