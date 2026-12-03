import bpy

IN, OUT = "INPUT", "OUTPUT"
F, C, V, S, I, BO, BU, CL = ("NodeSocketFloat", "NodeSocketColor", "NodeSocketVector", "NodeSocketShader",
                             "NodeSocketInt", "NodeSocketBool", "NodeSocketBundle", "NodeSocketClosure")
SOCK = {"RGBA": C, "FLOAT": F, "VECTOR": V, "INT": I, "BOOLEAN": BO}
WHITE = (1.0, 1.0, 1.0, 1.0)
CUR = [None]
FRAME_TITLES = {
    "Per light": "Per Light", "Game globals from light": "Light Globals", "Scene shadow": "Scene Shadow",
    "Light bundle": "Light Bundle", "Material ID from lightmap": "Material ID", "Bundles": "Bundles",
    "Shadow test and ramp U": "Shadow Test", "Ramp rows": "Ramp Rows", "Toon colour": "Toon Colour",
    "No-ramp path": "No Ramp", "Dim light": "Dim Light", "theta": "Light Angle",
    "U flipped on one light side": "Face Flip", "Face map": "Face Map", "Blinn-Phong toon": "Blinn Phong",
    "SpecMulti * SpecColor *": "Specular Colour", "Matcap UV": "Matcap UV", "Metal colour": "Metal Colour",
    "Second highlight": "Second Highlight", "G-buffer 'Albedo'": "Lit Colour", "G-buffer 'U'": "Shadow Colour",
    "Deferred character pass": "Deferred Pass", "Brightness limit": "Brightness Limit",
    "Pixel in head space": "Head Space", "Eye region": "Eye Region", "Game hair-shadow pass": "Shadow Shift",
    "Hair map": "Hair Map", "0 Game values": "Params", "1 Vertex colour": "Vertex Colour",
    "1b Normal map": "Normal Map", "1c HAIR_MAP": "Hair Map", "2 Head axes": "Head Axes", "3 Surface": "Surface",
    "4 Light": "Light", "5 Diffuse ramp / Face": "Toon Bands", "5b Eye Uber": "Eye Uber", "6 Specular": "Specular",
    "7b Per-pixel metal blend": "Metal Blend", "7c Expression flipbook on UV1": "Expression",
    "7c Expression flipbook on": "Expression", "8 Combine": "Combine", "9 Light Accumulation": "Lighting",
    "9a See-through stencil": "AOV", "9b Custom emission": "Custom Emission",
    "10 Outline shell drawn by this same material": "Outline Shell", "10 Outline shell drawn by": "Outline Shell",
    "Unlit part": "Unlit", "Head axes": "Head Frame", "Game globals from light props": "Light Globals",
    "Material ID from lightmap alpha": "Material ID", "SpecMulti * SpecColor * lightmap.R * lerp": "Specular Colour",
}
BLACK = (0.0, 0.0, 0.0, 1.0)

PER_ID = [("Color", "RGBA", (1.0, 1.0, 1.0)), ("Shininess", "FLOAT", 10.0), ("Spec Multi", "FLOAT", 0.1),
          ("Spec Color", "RGBA", (1.0, 1.0, 1.0)), ("Spec Opacity", "FLOAT", 0.0), ("Soft On", "FLOAT", 0.0),
          ("Soft Range", "FLOAT", 0.0), ("First Shadow", "RGBA", (0.9, 0.7, 0.75)),
          ("Cool Shadow", "RGBA", (0.9, 0.7, 0.75)), ("Emission Scaler", "FLOAT", 1.0),
          ("Emission Color", "RGBA", (1.0, 1.0, 1.0))]
GLOBAL = [("Light Area", "FLOAT", 0.55), ("Shadow Ramp Width", "FLOAT", 1.0), ("Use Vertex Ramp Width", "FLOAT", 1.0),
          ("Use Vertex Color AO", "FLOAT", 1.0), ("Use LightMap AO", "FLOAT", 1.0), ("Use Cool Shadow", "FLOAT", 1.0),
          ("Use Material 2", "FLOAT", 1.0), ("Use Material 3", "FLOAT", 1.0), ("Use Material 4", "FLOAT", 1.0),
          ("Use Material 5", "FLOAT", 1.0), ("Spec In Shadow", "FLOAT", 0.15),
          ("Hair Map Anti Alias", "FLOAT", 0.0), ("AO Shadow Warp Scale", "FLOAT", 1.0), ("Select Mat ID", "FLOAT", 0.0),
          ("Main Tex Alpha Use", "FLOAT", 0.0), ("Main Tex Alpha Cutoff", "FLOAT", 0.5),
          ("Main Tex Transparent Alpha", "FLOAT", 1.0),
          ("Face Blush Strength", "FLOAT", 0.0), ("Face Blush Color", "RGBA", (1.0, 0.6, 0.45)),
          ("Emission Scaler", "FLOAT", 1.0), ("Emission Color", "RGBA", (1.0, 1.0, 1.0)),
          ("MT Map Brightness", "FLOAT", 3.0), ("MT Map Tile Scale", "FLOAT", 1.0), ("MT Shininess", "FLOAT", 4.0),
          ("MT Specular Scale", "FLOAT", 1.0), ("MT Sharp Layer Offset", "FLOAT", 0.95),
          ("MT Sharp Layer Color", "RGBA", (1.0, 1.0, 1.0)), ("MT Map Dark Color", "RGBA", (0.45, 0.25, 0.19)),
          ("MT Map Light Color", "RGBA", (1.0, 1.0, 1.0)), ("MT Shadow Multi Color", "RGBA", (0.71, 0.71, 0.81)),
          ("MT Specular Offset", "FLOAT", 0.0), ("MT Use Specular Ramp", "FLOAT", 1.0),
          ("MT Specular Color", "RGBA", (1.0, 1.0, 1.0)), ("MT Specular AO", "FLOAT", 0.0),
          ("MT Specular Shadow Scale", "FLOAT", 0.0),
          ("Face Map Softness", "FLOAT", 0.001), ("Face Map Rotate Offset", "FLOAT", 0.0),
          ("Face SDF Sharpness", "FLOAT", 100.0), ("Face Shadow Offset", "FLOAT", 0.0),
          ("Face SDF Threshold Min", "FLOAT", 0.03), ("Face SDF Threshold Max", "FLOAT", 0.97),
          ("Face Shadow Ramp Min", "FLOAT", 0.0), ("Face Shadow Ramp Max", "FLOAT", 1.0)]
SEE = [("Hair Transparent Value", "FLOAT", 0.5), ("Use Hair Alpha Limitation", "FLOAT", 0.0), ("Use Hair Alpha Mask", "FLOAT", 0.0),
       ("Hair Trans Remap Hori", "VECTOR", (5.0, 4.0, 0.0)), ("Hair Trans Remap Vert", "VECTOR", (1.5385, 0.0, 0.0))]
HSH = [("Hair Shadow Extrusion", "FLOAT", 1.0), ("Hair Shadow Stencil Shift", "VECTOR", (0.0, 0.0, 0.0)),
       ("Hair Shadow Vertical Remap", "VECTOR", (1.0, 0.0, 0.0)), ("Hair Shadow Light Shift", "FLOAT", 0.0)]
EYE = [("Eye Disc Center", "VECTOR", (0.5, 0.5, 0.0)), ("Eye Disc Radius", "FLOAT", 0.4),
       ("Eye Disc Feather", "FLOAT", 0.065), ("Eye Parallax Scale", "FLOAT", 0.2), ("Eye Depth Power", "FLOAT", 1.2),
       ("Eye Iris Center", "VECTOR", (0.5, 0.5, 0.0)), ("Eye Iris Scale", "VECTOR", (1.0, 1.0, 0.0)),
       ("Eye Mask Remap", "VECTOR", (0.0, 1.0, 0.0)), ("Eye Shadow Tint", "RGBA", (1.0, 1.0, 1.0)),
       ("Caustic Refracted", "FLOAT", 1.0), ("Caustic Center", "VECTOR", (0.5, 0.5, 0.0)),
       ("Caustic Color", "RGBA", (0.34, 0.29, 1.49)), ("Caustic Light Offset", "VECTOR", (0.0, 0.0, 0.0)),
       ("Caustic Sharpness", "FLOAT", 2.46), ("Caustic Angle Response", "FLOAT", 0.45),
       ("Caustic Light Influence", "FLOAT", 0.698), ("Caustic Front Back", "FLOAT", 0.087),
       ("Caustic Back Light Min", "FLOAT", 0.35), ("Caustic Binary", "FLOAT", 0.0), ("Caustic Threshold", "FLOAT", 0.5)]
for _k in (1, 2, 3):
    EYE += [("L%d On" % _k, "BOOLEAN", False), ("L%d Tint" % _k, "RGBA", (1.0, 1.0, 1.0)), ("L%d Intensity" % _k, "FLOAT", 1.0),
            ("L%d Blend" % _k, "FLOAT", 0.0), ("L%d Parallax" % _k, "FLOAT", 0.1),
            ("L%d Scroll" % _k, "VECTOR", (0.0, 0.0, 0.0)), ("L%d Scale" % _k, "VECTOR", (1.0, 1.0, 0.0)),
            ("L%d Pivot" % _k, "VECTOR", (0.5, 0.5, 0.0)), ("L%d Rot Speed" % _k, "FLOAT", 0.0),
            ("L%d Rot Offset" % _k, "FLOAT", 0.0), ("L%d Sine Dir" % _k, "VECTOR", (0.0, 0.0, 0.0)),
            ("L%d Sine Speed" % _k, "FLOAT", 0.0), ("L%d Sine Amp" % _k, "FLOAT", 0.0),
            ("L%d Use Ramp" % _k, "FLOAT", 0.0), ("L%d Ramp Strength" % _k, "FLOAT", 1.0),
            ("L%d Ramp Blend" % _k, "FLOAT", 0.0)]
RING = [("Tint", "RGBA"), ("Intensity", "FLOAT"), ("Blend", "FLOAT"), ("Parallax", "FLOAT"), ("Scroll", "VECTOR"),
        ("Scale", "VECTOR"), ("Pivot", "VECTOR"), ("Rot Speed", "FLOAT"), ("Rot Offset", "FLOAT"), ("Sine Dir", "VECTOR"),
        ("Sine Speed", "FLOAT"), ("Sine Amp", "FLOAT"), ("Use Ramp", "FLOAT"), ("Ramp Strength", "FLOAT"), ("Ramp Blend", "FLOAT")]
EYE += [("Matcap Intensity", "FLOAT", 0.0), ("Matcap Blend", "FLOAT", 0.0), ("Matcap Spherical Lerp", "FLOAT", 0.3),
        ("Matcap Invert UV", "VECTOR", (0.0, 0.0, 0.0)), ("Matcap Threshold", "FLOAT", 0.5),
        ("Matcap Smoothness", "FLOAT", 0.5), ("Matcap Use Binary", "FLOAT", 0.0), ("Matcap Tint", "RGBA", (1.0, 1.0, 1.0)),
        ("Highlight Color", "RGBA", (1.0, 1.0, 1.0)), ("Highlight Intensity", "FLOAT", 1.0),
        ("Highlight Center", "FLOAT", 0.5), ("Highlight Invert", "FLOAT", 0.0), ("Highlight Use Ramp", "FLOAT", 0.0),
        ("Highlight Ramp Width", "FLOAT", 1.0)]
EYE_TEX = ("Eye Main", "Eye Layer 1", "Eye Layer 2", "Eye Layer 3", "Eye Mask Matcap", "Eye Highlight SDF", "Eye Highlight Ramp")
PARAMS = [(n, t) for n, t, d in GLOBAL] + [("%s %d" % (n, k), t) for n, t, d in PER_ID for k in range(1, 6)]
IDP = [(n, t) for n, t, d in PER_ID]
SURF = [("Albedo", "RGBA"), ("Alpha", "FLOAT"), ("ID", "FLOAT"), ("AO", "FLOAT"), ("AO Raw", "FLOAT"), ("Spec Mask", "FLOAT"),
        ("Spec Thresh", "FLOAT"), ("Metal Mask", "FLOAT"), ("Face Region", "FLOAT"), ("Ramp Width", "FLOAT"),
        ("Normal", "VECTOR"), ("View", "VECTOR"), ("Emission", "RGBA"), ("Emission Alpha", "FLOAT")]
LIGHT = [("Dir", "VECTOR"), ("Tint", "RGBA"), ("Dim", "FLOAT"), ("Tone", "FLOAT"), ("Brightness", "FLOAT"),
         ("Shadow", "FLOAT"), ("Shadow Weight", "FLOAT"), ("Env Intensity", "FLOAT")]
SHADE = [("Toon", "RGBA"), ("Shadow Color", "RGBA"), ("In Shadow", "FLOAT")]
EXP_LAYERS = ("Exp", "Exp Add")
EXPR = [("Exp Atlas Rows", "FLOAT", 8.0), ("Exp Shadow Threshold", "FLOAT", 0.0),
        ("Exp Shadow Softness", "FLOAT", 0.5), ("Exp Shadow Strength", "FLOAT", 0.5)]
for _l in EXP_LAYERS:
    EXPR += [("%s Mirror" % _l, "FLOAT", 1.0), ("%s Left Flip" % _l, "FLOAT", 0.0), ("%s Right Flip" % _l, "FLOAT", 0.0),
             ("%s Left Offset X" % _l, "FLOAT", -0.142), ("%s Left Offset Y" % _l, "FLOAT", -0.02),
             ("%s Right Offset X" % _l, "FLOAT", -0.142), ("%s Right Offset Y" % _l, "FLOAT", -0.02),
             ("%s Left Scale" % _l, "VECTOR", (4.0, 4.0, 0.0)), ("%s Right Scale" % _l, "VECTOR", (4.0, 4.0, 0.0)),
             ("%s Left Angle" % _l, "FLOAT", 0.0), ("%s Right Angle" % _l, "FLOAT", 0.0),
             ("%s Left Speed" % _l, "FLOAT", 0.0), ("%s Right Speed" % _l, "FLOAT", 0.0)]


def start(name):
    g = fresh_group(name)
    b = B(g, 0, 0)
    b.rowh = 230
    b.colw = 260
    CUR[0] = b
    gi = g.nodes.new("NodeGroupInput")
    go = g.nodes.new("NodeGroupOutput")
    set_loc(gi, -400, 0)
    return g, gi, go, b


def finish_tree(g, go, b):
    b.end_frame()
    gone = {n.as_pointer() for n in g.nodes if n.bl_idname == "NodeSeparateBundle"}
    for sec in b.sections:
        sec["nodes"] = [n for n in sec["nodes"] if n.as_pointer() not in gone]
    split_unbundles(g)
    auto_bundle(g, b)
    organize(g, b, go)
    for s in go.inputs:
        s.hide = not s.is_linked and s.name == ""


def finish(g, go, b):
    finish_tree(g, go, b)


def link(g, a, sockname, go):
    CUR[0].link(a, go.inputs[sockname])


def ramp_eval(b, clos, u, v, label):
    return b.evaluate(clos, [("UV", "VECTOR", b.xyz(u, v, 0.0))], [("Color", "RGBA"), ("Alpha", "FLOAT")], label)["Color"]


def light_attr(b, name, default):
    a = b.attr(name, "LIGHT")
    return b.mixf(a.outputs["Alpha"], default, a.outputs["Factor"], "%s (default %g)" % (name, default))


def light_group():
    g, gi, go, b = start("GI Light")
    sock(g, "Normal", IN, V)
    sock(g, "Geo Normal", IN, V)
    sock(g, "Hair Shadow", IN, F, 1.0)
    sock(g, "Self Shadow", IN, F, 1.0)
    sock(g, "Light", OUT, BU)
    b.new_frame("Per light (5.3 Light Evaluation + Light Info): direction, colour, power", rows=6,
                color=(0.2, 0.22, 0.12))
    geo = b.new("ShaderNodeNewGeometry")
    ev = b.new("ShaderNodeLightEvaluation", mode="DIFFUSE")
    b.put(ev.inputs["Position"], geo.outputs["Position"])
    b.put(ev.inputs["Normal"], gi.outputs["Normal"])
    inf = b.new("ShaderNodeLightInfo")
    power = b.m("MULTIPLY", inf.outputs["Power"], 3.14159265, label="power (sun strength 1 = 1)")
    b.new_frame("Game globals from light props: _ES_CharacterMainLightColor ratio, colour tone, brightness, "
                "dim = min(1, 2 _LightColor0.w)", rows=7, color=(0.25, 0.2, 0.15))
    ratio = light_attr(b, "gi_main_light_ratio", 0.3)
    tint = b.mixc(ratio, WHITE, inf.outputs["Color"], "lerp(1, light colour, ratio)")
    dim = b.m("MINIMUM", b.m("MULTIPLY", power, 2.0), 1.0, label="dim")
    tone = light_attr(b, "gi_color_tone", 0.681)
    bright = light_attr(b, "gi_brightness", 1.0)
    weight = light_attr(b, "gi_shadow_weight", 0.612)
    env = light_attr(b, "gi_env_intensity", 0.4)
    b.new_frame("Scene shadow (deferred: lerp(0.2, 1, shadow map)); one Shadow Raycast, softened by EEVEE "
                "(light angle + jitter + filter radius, set by setup_light)", rows=8, color=(0.15, 0.2, 0.25))
    p = b.v("ADD", geo.outputs["Position"], b.v("SCALE", gi.outputs["Geo Normal"], scale=0.003))
    d = ev.outputs["Direction"]
    sr = b.new("ShaderNodeShadowRaycast")
    b.put(sr.inputs["Position"], p)
    raw = b.sep(sr.outputs["Color"])[0]
    on = light_attr(b, "gi_shadow_enable", 1.0)
    on = b.m("MULTIPLY", on, gi.outputs["Self Shadow"], label="x Self Shadow (off on faces: the game face gets no shadow-map self shadow)")
    raw = b.mixf(on, 1.0, raw, "shadows on")
    floor = light_attr(b, "gi_shadow_floor", 0.2)
    sh = b.mixf(raw, floor, 1.0, "lerp(floor, 1, shadow)")
    cloud = light_attr(b, "gi_cloud_shadow", 1.0)
    sh = b.m("MULTIPLY", sh, cloud, label="x cloud layer shadow (game _cloudLayerShadow)")
    sh = b.m("MULTIPLY", sh, gi.outputs["Hair Shadow"], label="x hair shadow (new models, eye region)")
    b.new_frame("Light bundle", rows=1)
    link(g, b.bundle([("Dir", "VECTOR", d), ("Tint", "RGBA", tint), ("Dim", "FLOAT", dim), ("Tone", "FLOAT", tone),
                      ("Brightness", "FLOAT", bright), ("Shadow", "FLOAT", sh), ("Shadow Weight", "FLOAT", weight),
                      ("Env Intensity", "FLOAT", env)]), "Light", go)
    finish(g, go, b)


def material_id(b, a, P):
    ids = 1.0
    for idn, lo, hi in ((2, 0.8, 9.0), (3, 0.4, 0.6), (4, 0.2, 0.4), (5, 0.6, 0.8)):
        inside = b.m("MULTIPLY", b.m("GREATER_THAN", a, lo - 1e-4), b.m("LESS_THAN", a, hi))
        ids = b.mixf(b.m("MULTIPLY", inside, P["Use Material %d" % idn]), ids, float(idn), "ID %d" % idn)
    return ids


def surface_group():
    g, gi, go, b = start("GI Surface")
    sock(g, "Main Tex", IN, C, (0.8, 0.8, 0.8))
    sock(g, "Main Alpha", IN, F, 0.0)
    sock(g, "LightMap Color", IN, C, (0.0, 0.5, 0.0))
    sock(g, "LightMap Alpha", IN, F, 0.0)
    sock(g, "LightMap Smooth", IN, C, (0.0, 0.5, 0.0))
    sock(g, "Vertex Color", IN, C, (1.0, 0.5, 0.0))
    sock(g, "Normal", IN, V)
    sock(g, "Hair AO", IN, F, 0.5)
    sock(g, "Hair Select", IN, F, 0.0)
    sock(g, "Params", IN, BU)
    sock(g, "Surface", OUT, BU)
    sock(g, "ID Params", OUT, BU)
    G = gi.outputs
    b.new_frame("Params", rows=1)
    P = b.unbundle(G["Params"], PARAMS)
    b.new_frame("Material ID from lightmap alpha (>=.8 -> 2, .6-.8 -> 5, .4-.6 -> 3, .2-.4 -> 4)", rows=7,
                color=(0.25, 0.2, 0.15))
    ids = material_id(b, G["LightMap Alpha"], P)
    index = b.m("SUBTRACT", ids, 1.0, label="index 0..4")
    b.new_frame("AO (lightmap G, or hair map R on HAIR_MAP pixels) and ramp width (game remap)", rows=8,
                color=(0.2, 0.2, 0.15))
    lr, lg0, lb = b.sep(G["LightMap Color"], "LightMap R spec/metal B spec thresh (linear, like the game)")
    lg = b.sep(G["LightMap Smooth"], "LightMap G ao (cubic copy: no scalloped toon edges)")[1]
    vr, vg, vb = b.sep(G["Vertex Color"], "Vertex colour R ao G ramp width")
    src = b.mixf(G["Hair Select"], lg, G["Hair AO"], "AO source")
    ao = b.mixf(P["Use LightMap AO"], 0.5, src)
    x = b.m("SUBTRACT", ao, 0.5)
    ao = b.m("MULTIPLY_ADD", b.m("MULTIPLY", x, b.m("ABSOLUTE", x)), 2.0, 0.5, label="0.5 + 2x|x|")
    ao = b.mixf(P["Use Vertex Color AO"], ao, b.m("MULTIPLY", ao, vr))
    ao_raw = ao
    warped = b.m("MULTIPLY_ADD", b.m("SUBTRACT", ao, 0.5), P["AO Shadow Warp Scale"], 0.5)
    ao = b.mixf(G["Hair Select"], ao, warped, "AO shadow warp (hair map)")
    width = b.mixf(P["Use Vertex Ramp Width"], P["Shadow Ramp Width"],
                   b.m("MULTIPLY", P["Shadow Ramp Width"], b.m("MAXIMUM", b.m("MULTIPLY", vg, 2.0), 0.01)))
    metal = b.m("GREATER_THAN", lr, 0.9, label="metal where R > 0.9")
    face = b.m("GREATER_THAN", lr, 0.5, label="face map region R > 0.5")
    picked = []
    b.new_frame("ID Values", rows=6, color=(0.15, 0.2, 0.25), colw=260)
    for n, t in IDP:
        picked.append((n, t, b.index_switch(t, index, [P["%s %d" % (n, k)] for k in range(1, 6)], n)))
    IP = {n: s for n, t, s in picked}
    b.new_frame("Albedo: blush (alpha use 3), x _Color(ID); emission (alpha use 2)", rows=8, color=(0.2, 0.2, 0.2))
    use = P["Main Tex Alpha Use"]
    blush = b.mixc(b.m("MULTIPLY", b.m("MULTIPLY", P["Face Blush Strength"], G["Main Alpha"]),
                       b.m("COMPARE", use, 3.0, 0.1)), G["Main Tex"], P["Face Blush Color"], "face blush")
    albedo = b.v("MULTIPLY", blush, IP["Color"], label="albedo * _Color(ID)")
    ea = b.m("MULTIPLY", b.m("MULTIPLY", b.m("COMPARE", use, 2.0, 0.1), b.m("GREATER_THAN", G["Main Alpha"], 0.01)),
             G["Main Alpha"], label="emission alpha")
    em = b.v("MULTIPLY", b.v("SCALE", b.v("MULTIPLY", albedo, P["Emission Color"]), scale=P["Emission Scaler"]),
             b.v("SCALE", IP["Emission Color"], scale=IP["Emission Scaler"]), label="emission colour")
    geo = b.new("ShaderNodeNewGeometry")
    view = b.v("SCALE", geo.outputs["Incoming"], scale=1.0)
    b.new_frame("Bundles", rows=2)
    surf = b.bundle([("Albedo", "RGBA", albedo), ("Alpha", "FLOAT", G["Main Alpha"]), ("ID", "FLOAT", ids),
                     ("AO", "FLOAT", ao), ("AO Raw", "FLOAT", ao_raw), ("Spec Mask", "FLOAT", lr), ("Spec Thresh", "FLOAT", lb),
                     ("Metal Mask", "FLOAT", metal), ("Face Region", "FLOAT", face), ("Ramp Width", "FLOAT", width),
                     ("Normal", "VECTOR", G["Normal"]), ("View", "VECTOR", view), ("Emission", "RGBA", em),
                     ("Emission Alpha", "FLOAT", ea)], "Surface")
    b.link(surf, go.inputs["Surface"])
    b.link(b.bundle(picked, "ID Params"), go.inputs["ID Params"])
    finish(g, go, b)


def ndl(b, SU, LI):
    return b.v("DOT_PRODUCT", SU["Normal"], LI["Dir"], label="N.L")


def ndh(b, SU, LI):
    h = b.v("NORMALIZE", b.v("ADD", LI["Dir"], SU["View"]), label="H")
    return b.v("DOT_PRODUCT", SU["Normal"], h, label="N.H")


def half_lambert_shadow(b, SU, LI, P):
    hl = b.m("MULTIPLY_ADD", ndl(b, SU, LI), 0.4975, 0.5, label="half lambert")
    s = b.m("MULTIPLY", b.m("ADD", hl, SU["AO"]), 0.5)
    s = b.mixf(b.m("GREATER_THAN", SU["AO Raw"], 0.95), s, 1.0)
    s = b.mixf(b.m("LESS_THAN", SU["AO Raw"], 0.05), s, 0.0, "(hl + ao) / 2, ao < .05 -> 0, > .95 -> 1 (before warp)")
    insh = b.m("LESS_THAN", s, P["Light Area"], label="in shadow")
    return s, insh


def flat_shadow(b, IP, LI):
    return b.mixc(LI["Tone"], IP["Cool Shadow"], IP["First Shadow"], "lerp(Cool, First, tone)")


def diffuse_group():
    g, gi, go, b = start("GI Diffuse")
    sock(g, "Surface", IN, BU)
    sock(g, "ID Params", IN, BU)
    sock(g, "Params", IN, BU)
    sock(g, "Light", IN, BU)
    sock(g, "Ramp", IN, CL)
    sock(g, "Use Ramp", IN, BO, True)
    sock(g, "Shade", OUT, BU)
    G = gi.outputs
    b.new_frame("Bundles", rows=4)
    SU = b.unbundle(G["Surface"], SURF)
    IP = b.unbundle(G["ID Params"], IDP)
    P = b.unbundle(G["Params"], PARAMS)
    LI = b.unbundle(G["Light"], LIGHT)
    b.new_frame("Shadow test and ramp U (lit U = 1)", rows=7, color=(0.2, 0.2, 0.15))
    s, insh = half_lambert_shadow(b, SU, LI, P)
    la = P["Light Area"]
    t = b.m("DIVIDE", b.m("DIVIDE", b.m("SUBTRACT", la, s), la), SU["Ramp Width"])
    u = b.mixf(insh, 1.0, b.m("SUBTRACT", 1.0, b.m("MINIMUM", t, 1.0)), "ramp U")
    b.new_frame("Ramp rows: warm 1-((ID-1)*.1+.05), cool 1-((ID-1)*.1+.55), lerp(cool, warm, tone)", rows=8,
                color=(0.15, 0.2, 0.25), colw=240)
    row = b.m("MULTIPLY", b.m("SUBTRACT", SU["ID"], 1.0), 0.1)
    vw = b.m("SUBTRACT", 0.95, row)
    vc = b.m("SUBTRACT", 0.45, row)
    cool_on = P["Use Cool Shadow"]
    ru = b.mixc(b.mixf(cool_on, 1.0, LI["Tone"]), ramp_eval(b, G["Ramp"], u, vc, "Ramp cool (U)"),
                ramp_eval(b, G["Ramp"], u, vw, "Ramp warm (U)"), "ramp(U)")
    r0 = b.mixc(b.mixf(cool_on, 1.0, LI["Tone"]), ramp_eval(b, G["Ramp"], 0.0, vc, "Ramp cool (0)"),
                ramp_eval(b, G["Ramp"], 0.0, vw, "Ramp warm (0)"), "ramp(0)")
    b.new_frame("Toon colour: shadow ramp(U) * albedo, lit albedo * brightness; soft shadow per ID", rows=8,
                color=(0.2, 0.2, 0.2))
    lit = b.v("SCALE", SU["Albedo"], scale=LI["Brightness"], label="lit")
    shaded = b.v("MULTIPLY", ru, SU["Albedo"])
    hard = b.mixc(insh, lit, shaded, "lit or ramp")
    rr, rg, rb = b.sep(ru)
    f = b.sat(b.m("MULTIPLY_ADD", b.m("MULTIPLY", b.m("MULTIPLY", rr, rg), rb), 2.0, -1.0))
    f = b.m("MINIMUM", b.m("DIVIDE", f, b.m("MAXIMUM", IP["Soft Range"], 0.001)), 1.0)
    soft = b.mixc(f, shaded, lit, "soft: lerp(ramp(U) albedo, lit, f)")
    ramp_toon = b.mixc(b.m("GREATER_THAN", IP["Soft On"], 0.0), hard, soft, "soft on")
    ramp_sc = b.v("MULTIPLY", r0, SU["Albedo"], label="shadow target ramp(0) * albedo")
    b.new_frame("No-ramp path: First / Cool Shadow Mult Color", rows=4, color=(0.25, 0.2, 0.15))
    flat_sc = b.v("MULTIPLY", flat_shadow(b, IP, LI), SU["Albedo"])
    flat_toon = b.mixc(insh, lit, flat_sc)
    toon = b.switch("RGBA", G["Use Ramp"], flat_toon, ramp_toon, "Use Ramp")
    sc = b.switch("RGBA", G["Use Ramp"], flat_sc, ramp_sc, "Use Ramp (shadow)")
    b.new_frame("Dim light: lerp(shadow target, toon, min(1, 2 power))", rows=3, color=(0.2, 0.22, 0.12))
    toon = b.mixc(LI["Dim"], sc, toon, "dim")
    link(g, b.bundle([("Toon", "RGBA", toon), ("Shadow Color", "RGBA", sc), ("In Shadow", "FLOAT", insh)]),
         "Shade", go)
    finish(g, go, b)


def face_group():
    g, gi, go, b = start("GI Face")
    sock(g, "Surface", IN, BU)
    sock(g, "ID Params", IN, BU)
    sock(g, "Params", IN, BU)
    sock(g, "Light", IN, BU)
    sock(g, "Face SDF", IN, CL)
    sock(g, "UV", IN, V)
    sock(g, "Head Forward", IN, V, (0.0, -1.0, 0.0))
    sock(g, "Head Right", IN, V, (1.0, 0.0, 0.0))
    sock(g, "New SDF", IN, BO, False)
    sock(g, "Flip", IN, F, 0.0)
    sock(g, "Shade", OUT, BU)
    G = gi.outputs
    b.new_frame("Bundles", rows=4)
    SU = b.unbundle(G["Surface"], SURF)
    IP = b.unbundle(G["ID Params"], IDP)
    P = b.unbundle(G["Params"], PARAMS)
    LI = b.unbundle(G["Light"], LIGHT)
    b.new_frame("theta = atan2(L.right, L.forward); thr = smoothstep(sat((|theta|/pi - max(0,o)) / "
                "(min(1,1+o) - max(0,o)))) clamped [1e-4, .9999]", rows=8, color=(0.2, 0.15, 0.12), colw=240)
    lr = b.v("DOT_PRODUCT", LI["Dir"], G["Head Right"])
    lf = b.v("DOT_PRODUCT", LI["Dir"], G["Head Forward"])
    th = b.m("ARCTAN2", lr, lf, label="theta")
    off = P["Face Map Rotate Offset"]
    lo = b.m("MAXIMUM", off, 0.0)
    hi = b.m("MINIMUM", b.m("ADD", off, 1.0), 1.0)
    r = b.m("DIVIDE", b.m("SUBTRACT", b.m("MULTIPLY", b.m("ABSOLUTE", th), 0.318309886), lo),
            b.m("MAXIMUM", b.m("SUBTRACT", hi, lo), 1e-4))
    thr = b.m("MINIMUM", b.m("MAXIMUM", b.smooth01(r), 1e-4), 0.9999, label="threshold")
    b.new_frame("U flipped on one light side (game: _FaceFlipFactor auto branch; Flip input swaps the side)",
                rows=5, color=(0.15, 0.2, 0.25), colw=240)
    u, v, _ = b.sepxyz(G["UV"])
    side = b.m("LESS_THAN", th, 0.0)
    side = b.m("ABSOLUTE", b.m("SUBTRACT", side, G["Flip"]), label="flip side")
    uv = b.xyz(b.mixf(side, u, b.m("SUBTRACT", 1.0, u)), v, 0.0)
    smp = b.evaluate(G["Face SDF"], [("UV", "VECTOR", uv)], [("Color", "RGBA"), ("Alpha", "FLOAT")],
                     "Face map / SDF (flipped U)")
    b.new_frame("Face map: s = smoothstep(lo, hi, map.a), lo = clamp(thr - soft), hi = min(thr + soft, .9999)",
                rows=8, color=(0.15, 0.2, 0.25), colw=240)
    soft = b.m("MAXIMUM", P["Face Map Softness"], 1e-6)
    flo = b.m("MINIMUM", b.m("MAXIMUM", b.m("SUBTRACT", thr, soft), 1e-4), 0.9989)
    fhi = b.m("MINIMUM", b.m("ADD", thr, soft), 0.9999)
    s_old = b.smooth01(b.m("DIVIDE", b.m("SUBTRACT", smp["Alpha"], flo), b.m("MAXIMUM", b.m("SUBTRACT", fhi, flo), 1e-5)))
    b.new_frame("New SDF (Mitya type): S = (R + A) / 2, thr = 0.5 - 0.5 cos + offset, logistic edge", rows=8,
                color=(0.15, 0.2, 0.25), colw=240)
    val = b.m("MULTIPLY", b.m("ADD", b.sep(smp["Color"], "R")[0], smp["Alpha"]), 0.5, label="S")
    cs = b.m("DIVIDE", lf, b.m("MAXIMUM", b.m("SQRT", b.m("ADD", b.m("MULTIPLY", lf, lf), b.m("MULTIPLY", lr, lr))), 1e-4))
    tn = b.m("ADD", b.m("MULTIPLY_ADD", cs, -0.5, 0.5), P["Face Shadow Offset"])
    tn = b.m("MINIMUM", b.m("MAXIMUM", tn, P["Face SDF Threshold Min"]),
             b.m("MAXIMUM", P["Face SDF Threshold Max"], b.m("ADD", P["Face SDF Threshold Min"], 0.001)))
    k = b.m("MULTIPLY", b.m("SUBTRACT", val, tn), b.m("MULTIPLY", P["Face SDF Sharpness"], -34.5388))
    sig = b.m("DIVIDE", 1.0, b.m("ADD", 1.0, b.m("EXPONENT", b.m("MINIMUM", k, 80.0))))
    s_new = b.m("MULTIPLY_ADD", sig, b.m("SUBTRACT", P["Face Shadow Ramp Max"], P["Face Shadow Ramp Min"]),
                P["Face Shadow Ramp Min"])
    s = b.switch("FLOAT", G["New SDF"], s_old, s_new, "New SDF")
    b.new_frame("Shade: in shadow (face region: s < 1, else half lambert) -> albedo * lerp(1, shadow, 1 - s)",
                rows=8, color=(0.25, 0.2, 0.15))
    s_hl, insh_hl = half_lambert_shadow(b, SU, LI, P)
    insh = b.mixf(SU["Face Region"], insh_hl, b.m("LESS_THAN", s, 0.999), "in shadow")
    scol = flat_shadow(b, IP, LI)
    kcol = b.mixc(b.m("SUBTRACT", 1.0, s), WHITE, scol, "lerp(1, shadow, 1 - s)")
    lit = b.v("SCALE", SU["Albedo"], scale=LI["Brightness"])
    toon = b.mixc(insh, lit, b.v("MULTIPLY", SU["Albedo"], kcol), "face toon")
    sc = b.v("MULTIPLY", SU["Albedo"], scol, label="shadow target")
    toon = b.mixc(LI["Dim"], sc, toon, "dim")
    link(g, b.bundle([("Toon", "RGBA", toon), ("Shadow Color", "RGBA", sc), ("In Shadow", "FLOAT", insh)]),
         "Shade", go)
    finish(g, go, b)


def specular_group():
    g, gi, go, b = start("GI Specular")
    sock(g, "Surface", IN, BU)
    sock(g, "ID Params", IN, BU)
    sock(g, "Light", IN, BU)
    sock(g, "Specular", OUT, C)
    G = gi.outputs
    b.new_frame("Bundles", rows=3)
    SU = b.unbundle(G["Surface"], SURF)
    IP = b.unbundle(G["ID Params"], IDP)
    LI = b.unbundle(G["Light"], LIGHT)
    b.new_frame("Blinn-Phong toon: on where pow(N.H, Shininess) > 1 - lightmap.B", rows=6, color=(0.25, 0.25, 0.12))
    p = b.m("POWER", b.m("MAXIMUM", ndh(b, SU, LI), 1e-4), IP["Shininess"])
    on = b.m("GREATER_THAN", p, b.m("SUBTRACT", 1.0, SU["Spec Thresh"]))
    b.new_frame("SpecMulti * SpecColor * lightmap.R * lerp(1, albedo, opacity) * brightness", rows=6,
                color=(0.25, 0.25, 0.12))
    c = b.v("SCALE", IP["Spec Color"], scale=b.m("MULTIPLY", IP["Spec Multi"], SU["Spec Mask"]))
    c = b.v("MULTIPLY", c, b.mixc(IP["Spec Opacity"], WHITE, SU["Albedo"]))
    b.link(b.v("SCALE", c, scale=b.m("MULTIPLY", on, LI["Brightness"])), go.inputs["Specular"])
    finish(g, go, b)


def metal_group():
    g, gi, go, b = start("GI Metal")
    sock(g, "Surface", IN, BU)
    sock(g, "Params", IN, BU)
    sock(g, "Light", IN, BU)
    sock(g, "In Shadow", IN, F, 0.0)
    sock(g, "Metal Map", IN, CL)
    sock(g, "Spec Ramp", IN, CL)
    sock(g, "Shade", OUT, BU)
    sock(g, "Metal Spec", OUT, C)
    G = gi.outputs
    b.new_frame("Bundles", rows=3)
    SU = b.unbundle(G["Surface"], SURF)
    P = b.unbundle(G["Params"], PARAMS)
    LI = b.unbundle(G["Light"], LIGHT)
    b.new_frame("Matcap UV: view-space normal n, uv = (x, y + offset) / |(x, y + offset, z)| * .5 + .5 (x * tile)",
                rows=7, color=(0.15, 0.2, 0.25))
    vt = b.new("ShaderNodeVectorTransform", vector_type="NORMAL", convert_from="WORLD", convert_to="CAMERA")
    b.put(vt.inputs["Vector"], SU["Normal"])
    x, y, z = b.sepxyz(vt.outputs[0])
    n = b.v("NORMALIZE", b.xyz(x, b.m("ADD", y, P["MT Specular Offset"]), z))
    nx, ny, nw = b.sepxyz(n)
    uv = b.xyz(b.m("MULTIPLY_ADD", b.m("MULTIPLY", nx, P["MT Map Tile Scale"]), 0.5, 0.5),
               b.m("MULTIPLY_ADD", ny, 0.5, 0.5), 0.0)
    b.new_frame("Metal colour: lerp(dark, light, sat(brightness * map.r)) * albedo; shadow x MTShadowMultiColor, "
                "lit x brightness", rows=7, color=(0.25, 0.2, 0.15))
    mt = b.sep(b.evaluate(G["Metal Map"], [("UV", "VECTOR", uv)], [("Color", "RGBA"), ("Alpha", "FLOAT")],
                          "Metal Map")["Color"], "R")[0]
    m = b.sat(b.m("MULTIPLY", mt, P["MT Map Brightness"]))
    col = b.v("MULTIPLY", b.mixc(m, P["MT Map Dark Color"], P["MT Map Light Color"]), SU["Albedo"])
    sc = b.v("MULTIPLY", col, P["MT Shadow Multi Color"], label="shadow target")
    toon = b.mixc(G["In Shadow"], b.v("SCALE", col, scale=LI["Brightness"]), sc)
    toon = b.mixc(LI["Dim"], sc, toon, "dim")
    b.new_frame("Highlight: ramp(sat(scale * pow(N.H, MTShininess)), .5) * lightmap.B, sharp layer, x brightness",
                rows=8, color=(0.25, 0.25, 0.12), colw=240)
    sp = b.sat(b.m("MULTIPLY", b.m("POWER", b.m("MAXIMUM", ndh(b, SU, LI), 0.001), P["MT Shininess"]),
                   P["MT Specular Scale"]))
    rc = ramp_eval(b, G["Spec Ramp"], sp, 0.5, "Spec Ramp")
    flat = b.v("SCALE", P["MT Specular Color"], scale=sp)
    c = b.mixc(P["MT Use Specular Ramp"], flat, rc)
    c = b.v("SCALE", c, scale=SU["Spec Thresh"])
    c = b.mixc(b.m("GREATER_THAN", sp, P["MT Sharp Layer Offset"]), c, P["MT Sharp Layer Color"], "sharp layer")
    b.new_frame("Second highlight: light mirrored horizontally (Unity -x, y, -z = Blender -x, -y, z), "
                "min(1, pow(N.H', 10 MTShininess)) * MTSpecularShadowScale * lightmap.B", rows=6,
                color=(0.25, 0.25, 0.12))
    lx, ly, lz = b.sepxyz(LI["Dir"])
    h2 = b.v("NORMALIZE", b.v("ADD", b.xyz(b.m("MULTIPLY", lx, -1.0), b.m("MULTIPLY", ly, -1.0), lz), SU["View"]))
    p2 = b.m("POWER", b.m("MAXIMUM", b.v("DOT_PRODUCT", SU["Normal"], h2), 0.001),
             b.m("MULTIPLY", P["MT Shininess"], 10.0))
    p2 = b.m("MULTIPLY", b.m("MULTIPLY", b.m("MINIMUM", p2, 1.0), P["MT Specular Shadow Scale"]), SU["Spec Thresh"])
    c = b.v("ADD", c, b.xyz(p2, p2, p2))
    ao =b.mixf(b.m("GREATER_THAN", P["MT Specular AO"], 0.0), 1.0, b.m("SUBTRACT", 1.0, G["In Shadow"]))
    c = b.v("SCALE", c, scale=b.m("MULTIPLY", ao, LI["Brightness"]))
    link(g, b.bundle([("Toon", "RGBA", toon), ("Shadow Color", "RGBA", sc), ("In Shadow", "FLOAT", G["In Shadow"])]),
         "Shade", go)
    b.link(c, go.inputs["Metal Spec"])
    finish(g, go, b)


def combine_group():
    g, gi, go, b = start("GI Combine")
    sock(g, "Surface", IN, BU)
    sock(g, "Params", IN, BU)
    sock(g, "Light", IN, BU)
    sock(g, "Shade", IN, BU)
    sock(g, "Specular", IN, C, BLACK)
    sock(g, "Use Emission", IN, BO, True)
    sock(g, "Ambient", IN, C, (0.13, 0.27, 0.51))
    sock(g, "Diffuse Light", OUT, C)
    G = gi.outputs
    b.new_frame("Bundles", rows=4)
    SU = b.unbundle(G["Surface"], SURF)
    P = b.unbundle(G["Params"], PARAMS)
    LI = b.unbundle(G["Light"], LIGHT)
    SH = b.unbundle(G["Shade"], SHADE)
    b.new_frame("G-buffer 'Albedo' (lit): toon + spec x dim, emission lerp by alpha", rows=6, color=(0.2, 0.22, 0.12))
    spec = b.v("SCALE", G["Specular"], scale=LI["Dim"])
    lit = b.v("ADD", SH["Toon"], spec)
    ea = b.switch("FLOAT", G["Use Emission"], 0.0, SU["Emission Alpha"], "Emission")
    lit = b.mixc(ea, lit, SU["Emission"], "emission")
    b.new_frame("G-buffer 'U' (in scene shadow): shadow target + SpecInShadow * spec, pulled to lit by weight",
                rows=5, color=(0.15, 0.2, 0.25))
    sh = b.v("ADD", SH["Shadow Color"], b.v("SCALE", spec, scale=P["Spec In Shadow"]))
    sh = b.mixc(LI["Shadow Weight"], lit, sh, "lerp(lit, shadow, OneMinusMainLocalLightWeight)")
    b.new_frame("Deferred character pass: lerp(shadow, lit, scene shadow) * tint + shadow * ambient * env", rows=7,
                color=(0.25, 0.2, 0.15))
    base = b.mixc(LI["Shadow"], sh, lit, "scene shadow")
    base = b.v("MULTIPLY", base, LI["Tint"])
    amb = b.v("SCALE", b.v("MULTIPLY", sh, G["Ambient"]), scale=LI["Env Intensity"])
    col = b.v("ADD", base, amb)
    col = b.mixc(ea, col, lit, "emission keeps lit")
    b.new_frame("Brightness limit: max channel > 1 -> scaled to min(max, 1.1) (emission keeps max)", rows=7,
                color=(0.2, 0.2, 0.2))
    cr, cg, cb = b.sep(col)
    mx = b.m("MAXIMUM", b.m("MAXIMUM", cr, cg), cb)
    over = b.m("GREATER_THAN", mx, 1.0)
    target = b.mixf(ea, b.m("MINIMUM", mx, 1.1), mx)
    scale = b.mixf(over, 1.0, b.m("DIVIDE", target, b.m("MAXIMUM", mx, 1e-4)))
    b.link(b.v("SCALE", col, scale=scale), go.inputs["Diffuse Light"])
    finish(g, go, b)


EXP_ITEMS = [("Mirror", "FLOAT", 1.0), ("Left Flip", "FLOAT", 0.0), ("Right Flip", "FLOAT", 0.0),
             ("Left Offset X", "FLOAT", -0.142), ("Left Offset Y", "FLOAT", -0.02), ("Right Offset X", "FLOAT", -0.142),
             ("Right Offset Y", "FLOAT", -0.02), ("Left Scale", "VECTOR", (4.0, 4.0, 0.0)),
             ("Right Scale", "VECTOR", (4.0, 4.0, 0.0)), ("Left Angle", "FLOAT", 0.0), ("Right Angle", "FLOAT", 0.0),
             ("Left Speed", "FLOAT", 0.0), ("Right Speed", "FLOAT", 0.0)]


def expression_layer_group():
    g, gi, go, b = start("GI Expression Layer")
    sock(g, "UV1", IN, V)
    sock(g, "Atlas", IN, CL)
    sock(g, "Rows", IN, F, 8.0)
    sock(g, "Index", IN, F, 0.0)
    sock(g, "Left Index", IN, F, 0.0)
    for n, t, d in EXP_ITEMS:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Color", OUT, C)
    sock(g, "Alpha", OUT, F)
    G = gi.outputs
    b.new_frame("Pick Cell", rows=6, color=(0.25, 0.2, 0.15))
    u, v, _ = b.sepxyz(G["UV1"])
    left = b.m("LESS_THAN", u, 0.5, label="left side")
    mir = b.m("GREATER_THAN", G["Mirror"], 0.0)
    use_l = b.m("MULTIPLY", left, b.m("SUBTRACT", 1.0, mir), label="left values")
    has_l = b.m("GREATER_THAN", G["Left Index"], 0.5)
    idx = b.m("SUBTRACT", b.mixf(b.m("MULTIPLY", left, has_l), G["Index"], G["Left Index"]), 1.0, label="cell index")
    flip = b.mixf(left, G["Right Flip"], G["Left Flip"])
    flip = b.mixf(mir, flip, G["Right Flip"], "horizontal flip")
    b.new_frame("Atlas Cell", rows=6, color=(0.15, 0.2, 0.25))
    rows = G["Rows"]
    col = b.m("FLOORED_MODULO", b.m("FLOOR", idx), rows)
    row = b.m("SUBTRACT", b.m("SUBTRACT", rows, 1.0), b.m("FLOOR", b.m("DIVIDE", b.m("FLOOR", idx), rows)))
    cell = b.v("SCALE", b.xyz(col, row, 0.0), scale=b.m("DIVIDE", 1.0, rows))
    b.new_frame("Cell UV", rows=8, color=(0.2, 0.2, 0.15), colw=260)
    px = b.mixf(mir, b.m("SUBTRACT", u, 0.5), b.m("ABSOLUTE", b.m("SUBTRACT", u, 0.5)))
    py = b.m("SUBTRACT", v, 0.5)
    px = b.m("ADD", px, b.mixf(use_l, G["Right Offset X"], b.m("MULTIPLY", G["Left Offset X"], -1.0)))
    py = b.m("ADD", py, b.mixf(use_l, G["Right Offset Y"], G["Left Offset Y"]))
    tm = b.attr("gi_time", "VIEW_LAYER")
    ang = b.m("MULTIPLY_ADD", tm.outputs["Factor"], b.mixf(use_l, G["Right Speed"], G["Left Speed"]),
              b.mixf(use_l, G["Right Angle"], G["Left Angle"]))
    sn = b.m("SINE", ang)
    cn = b.m("COSINE", ang)
    rx = b.m("SUBTRACT", b.m("MULTIPLY", cn, px), b.m("MULTIPLY", sn, py))
    ry = b.m("ADD", b.m("MULTIPLY", sn, px), b.m("MULTIPLY", cn, py))
    sx, sy, _ = b.sepxyz(b.mixv(use_l, G["Right Scale"], G["Left Scale"]))
    rx = b.m("MULTIPLY", rx, sx)
    ry = b.m("MULTIPLY", ry, sy)
    rx = b.mixf(b.m("GREATER_THAN", flip, 0.5), rx, b.m("MULTIPLY", rx, -1.0))
    auv = b.v("ADD", b.v("SCALE", b.xyz(b.sat(b.m("ADD", rx, 0.5)), b.sat(b.m("ADD", ry, 0.5)), 0.0),
                         scale=b.m("DIVIDE", 1.0, rows)), cell)
    smp = b.evaluate(G["Atlas"], [("UV", "VECTOR", auv)], [("Color", "RGBA"), ("Alpha", "FLOAT")], "atlas")
    b.link(smp["Color"], go.inputs["Color"])
    b.link(smp["Alpha"], go.inputs["Alpha"])
    finish(g, go, b)


def exp_layer(b, G, lay, idx, left_idx):
    n = b.group("GI Expression Layer", lay)
    b.link(G["UV1"], n.inputs["UV1"])
    b.link(G["Atlas"], n.inputs["Atlas"])
    b.link(G["Exp Atlas Rows"], n.inputs["Rows"])
    b.link(idx, n.inputs["Index"])
    b.link(left_idx, n.inputs["Left Index"])
    for name, t, d in EXP_ITEMS:
        b.link(G["%s %s" % (lay, name)], n.inputs[name])
    return n.outputs["Color"], n.outputs["Alpha"]


def expression_group():
    g, gi, go, b = start("GI Expression")
    sock(g, "UV1", IN, V)
    sock(g, "Atlas", IN, CL)
    sock(g, "Normal", IN, V)
    sock(g, "Light Dir", IN, V)
    sock(g, "Shadow Mult", IN, C, (1.0, 1.0, 1.0))
    for n, t, d in EXPR:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Lit", OUT, C)
    sock(g, "Shadow", OUT, C)
    sock(g, "Alpha", OUT, F)
    G = gi.outputs
    b.new_frame("Runtime Picks", rows=4, color=(0.2, 0.15, 0.12))
    ri = b.attr("gi_exp", "OBJECT").outputs["Factor"]
    li = b.attr("gi_exp_left", "OBJECT").outputs["Factor"]
    add_i = b.attr("gi_exp_add", "OBJECT").outputs["Factor"]
    ali = b.attr("gi_exp_add_left", "OBJECT").outputs["Factor"]
    b.new_frame("Layers", rows=2, color=(0.25, 0.2, 0.15))
    col, a = exp_layer(b, G, "Exp", ri, li)
    acol, aa = exp_layer(b, G, "Exp Add", add_i, ali)
    b.new_frame("Addition Layer", rows=6, color=(0.22, 0.15, 0.2), colw=260)
    u, v, _ = b.sepxyz(G["UV1"])
    aon = b.m("MULTIPLY", aa, b.m("GREATER_THAN", add_i, 0.5))
    col = b.mixc(aon, col, acol, "addition over main")
    a = b.m("MULTIPLY", a, b.m("GREATER_THAN", b.m("ABSOLUTE", b.m("SUBTRACT", u, 0.5)), 0.0099))
    a = b.m("MULTIPLY", a, b.m("GREATER_THAN", ri, 0.5), label="alpha")
    b.new_frame("Flipbook Light", rows=7, color=(0.25, 0.2, 0.15), colw=260)
    sh = b.mixc(G["Exp Shadow Strength"], col, b.v("MULTIPLY", col, G["Shadow Mult"]), "shaded")
    ndl = b.v("DOT_PRODUCT", G["Normal"], G["Light Dir"])
    k = b.sat(b.m("DIVIDE", b.m("SUBTRACT", ndl, G["Exp Shadow Threshold"]),
                  b.m("MAXIMUM", G["Exp Shadow Softness"], 1e-4)))
    b.link(b.mixc(k, sh, col, "lit"), go.inputs["Lit"])
    b.link(sh, go.inputs["Shadow"])
    b.link(a, go.inputs["Alpha"])
    finish(g, go, b)


def see_through_group():
    g, gi, go, b = start("GI See Through")
    sock(g, "Mask", IN, CL)
    sock(g, "Alpha Mask", IN, F, 1.0)
    for n, t, d in SEE:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Alpha", OUT, F)
    G = gi.outputs
    b.new_frame("Head Frame", rows=7, color=(0.2, 0.15, 0.12))
    hf = b.attr("gi_head_fwd", "OBJECT").outputs["Vector"]
    hr = b.attr("gi_head_right", "OBJECT").outputs["Vector"]
    hu = b.attr("gi_head_up", "OBJECT").outputs["Vector"]
    hp = b.attr("gi_head_pos", "OBJECT").outputs["Vector"]
    geo = b.new("ShaderNodeNewGeometry")
    inc = geo.outputs["Incoming"]
    lo = b.attr("gi_eye_lo", "OBJECT").outputs["Vector"]
    size = b.attr("gi_eye_size", "OBJECT").outputs["Vector"]
    los, lou, plane = b.sepxyz(lo, "mask rect min (right, up), eye plane depth")
    sx, sy, _ = b.sepxyz(size, "mask rect size")
    dmin, drange, _ = b.sepxyz(b.attr("gi_eye_depth", "OBJECT").outputs["Vector"], "baked depth (min, range)")
    b.new_frame("View Ray", rows=7, color=(0.15, 0.2, 0.25))
    rel = b.v("SUBTRACT", geo.outputs["Position"], hp, label="hair - head")
    dirv = b.v("SCALE", inc, scale=-1.0)
    s0, u0, f0 = b.v("DOT_PRODUCT", rel, hr), b.v("DOT_PRODUCT", rel, hu), b.v("DOT_PRODUCT", rel, hf)
    ds, du, df = b.v("DOT_PRODUCT", dirv, hr), b.v("DOT_PRODUCT", dirv, hu), b.v("DOT_PRODUCT", dirv, hf)
    facing = b.m("LESS_THAN", df, -0.15, label="into the face")
    dfs = b.m("MINIMUM", df, -0.15)
    fbot, ftop, _ = b.sepxyz(b.attr("gi_eye_band", "OBJECT").outputs["Vector"], "eye depth band")
    t0 = b.m("MAXIMUM", b.m("DIVIDE", b.m("SUBTRACT", ftop, f0), dfs), 0.0, label="t band front")
    t1 = b.m("DIVIDE", b.m("SUBTRACT", fbot, f0), dfs, label="t band back")
    b.new_frame("Sheet Lookup", rows=7, color=(0.22, 0.15, 0.2))
    ci, co = b.closure([("T", "FLOAT")], [("Below", "FLOAT"), ("Zone", "FLOAT")], "Look")
    t = ci.outputs["T"]
    uu = b.m("DIVIDE", b.m("SUBTRACT", b.m("MULTIPLY_ADD", ds, t, s0), los), sx)
    ww = b.m("DIVIDE", b.m("SUBTRACT", b.m("MULTIPLY_ADD", du, t, u0), lou), sy)
    mk = b.evaluate(G["Mask"], [("UV", "VECTOR", b.xyz(uu, ww, 0.0))], [("Color", "RGBA"), ("Alpha", "FLOAT")],
                    "Eye map")
    _, mg, mb = b.sep(mk["Color"])
    b.put(co.inputs["Below"], b.m("LESS_THAN", b.m("MULTIPLY_ADD", df, t, f0), b.m("MULTIPLY_ADD", mb, drange, dmin)))
    b.put(co.inputs["Zone"], mg)
    look = co.outputs[0]

    def call(tv, label):
        return b.evaluate(look, [("T", "FLOAT", tv)], [("Below", "FLOAT"), ("Zone", "FLOAT")], label)

    b.new_frame("March", rows=7, color=(0.25, 0.15, 0.12))
    steps = 12
    ri, ro = b.repeat([("Found", "FLOAT", 0.0), ("Lo", "FLOAT", t0), ("Hi", "FLOAT", t1), ("Prev", "FLOAT", t0)],
                      steps, "March")
    ti = b.m("MULTIPLY_ADD", b.m("SUBTRACT", t1, t0),
             b.m("DIVIDE", b.m("ADD", ri.outputs["Iteration"], 1.0), float(steps)), t0, label="t")
    first = b.m("MULTIPLY", call(ti, "Look")["Below"], b.m("SUBTRACT", 1.0, ri.outputs["Found"]))
    b.put(ro.inputs["Lo"], b.mixf(first, ri.outputs["Lo"], ri.outputs["Prev"]))
    b.put(ro.inputs["Hi"], b.mixf(first, ri.outputs["Hi"], ti))
    b.put(ro.inputs["Found"], b.m("MAXIMUM", ri.outputs["Found"], first))
    b.put(ro.inputs["Prev"], ti)
    b.new_frame("Bisect", rows=7, color=(0.25, 0.15, 0.12))
    bi, bo = b.repeat([("Lo", "FLOAT", ro.outputs["Lo"]), ("Hi", "FLOAT", ro.outputs["Hi"])], 4, "Bisect")
    mid = b.m("MULTIPLY", b.m("ADD", bi.outputs["Lo"], bi.outputs["Hi"]), 0.5, label="mid")
    below = call(mid, "Look")["Below"]
    b.put(bo.inputs["Hi"], b.mixf(below, bi.outputs["Hi"], mid))
    b.put(bo.inputs["Lo"], b.mixf(below, mid, bi.outputs["Lo"]))
    b.new_frame("Eye Zone", rows=7, color=(0.22, 0.15, 0.2))
    zone = b.m("GREATER_THAN", call(bo.outputs["Hi"], "Look")["Zone"], 0.5)
    ahead = b.m("GREATER_THAN", t1, 0.0005, label="eyes behind hair")
    cover = b.m("MULTIPLY", b.m("MULTIPLY", facing, ahead), b.m("MULTIPLY", ro.outputs["Found"], zone),
                label="hair over eyes")
    b.new_frame("Alpha", rows=4, color=(0.2, 0.2, 0.2))
    s = b.attr("gi_see_through_strength", "VIEW_LAYER").outputs["Fac"]
    on = b.m("MULTIPLY", cover, b.m("GREATER_THAN", s, 0.0))
    b.link(b.m("SUBTRACT", 1.0, b.m("MULTIPLY", on, 0.5)), go.inputs["Alpha"])
    finish(g, go, b)


EYEB = [("T", "VECTOR"), ("B", "VECTOR"), ("N", "VECTOR"), ("VX", "FLOAT"), ("VY", "FLOAT"), ("VZ", "FLOAT"),
        ("U", "FLOAT"), ("W", "FLOAT"), ("UV", "VECTOR"), ("DU", "FLOAT"), ("DW", "FLOAT"), ("R", "FLOAT"),
        ("Mask", "FLOAT")]
EYE_IRIS = [n for n, t, d in EYE if n.startswith(("Eye Disc", "Eye Parallax", "Eye Depth", "Eye Iris", "Eye Mask",
                                                  "Caustic"))]
EYE_RING = [n for n, t, d in EYE if n[:1] == "L" and n[1:2].isdigit()]
EYE_FIN = [n for n, t, d in EYE if n.startswith(("Matcap", "Highlight", "Eye Shadow Tint"))]


def wire(b, node, G):
    names = {o.name for o in G}
    for s in node.inputs:
        if s.name in names and not s.is_linked:
            b.link(G[s.name], s)


def eye_iris_group():
    g, gi, go, b = start("GI Eye Iris")
    for n in ("Eye Main", "Eye Mask Matcap"):
        sock(g, n, IN, CL)
    sock(g, "Light Dir", IN, V, (0.0, 0.0, 1.0))
    for n, t, d in EYE:
        if n in EYE_IRIS:
            sock(g, n, IN, SOCK[t], d)
    sock(g, "Eye", OUT, BU)
    sock(g, "Color", OUT, C)
    sock(g, "Base", OUT, C)
    G = gi.outputs

    def tex(name, uv, tag):
        r = b.evaluate(G[name], [("UV", "VECTOR", uv)], [("Color", "RGBA"), ("Alpha", "FLOAT")], tag)
        return r["Color"], r["Alpha"]

    def vxy(v):
        x, y, _ = b.sepxyz(v)
        return x, y

    b.new_frame("Tangent Frame", rows=8, color=(0.2, 0.15, 0.12))
    geo = b.new("ShaderNodeNewGeometry")
    tg = b.new("ShaderNodeTangent", "UV0 tangent", direction_type="UV_MAP", uv_map="UV0")
    N = geo.outputs["Normal"]
    T = b.v("NORMALIZE", tg.outputs["Tangent"])
    Bt = b.v("NORMALIZE", b.v("CROSS_PRODUCT", N, T))
    inc = geo.outputs["Incoming"]
    vx, vy, vz = b.v("DOT_PRODUCT", inc, T), b.v("DOT_PRODUCT", inc, Bt), b.m("MAXIMUM", b.v("DOT_PRODUCT", inc, N), 1e-3)
    uvn = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0")
    u0, w0 = vxy(uvn.outputs["UV"])
    cx, cy = vxy(G["Eye Disc Center"])
    R = G["Eye Disc Radius"]
    r2 = b.m("MULTIPLY", R, R)
    p = b.m("MULTIPLY", G["Eye Depth Power"], 0.5)
    sc = G["Eye Parallax Scale"]

    def depth(u, w):
        du, dw = b.m("SUBTRACT", u, cx), b.m("SUBTRACT", w, cy)
        x = b.m("MINIMUM", b.m("DIVIDE", b.m("ADD", b.m("MULTIPLY", du, du), b.m("MULTIPLY", dw, dw)), r2), 1.0)
        return b.m("SUBTRACT", 1.0, b.m("POWER", b.m("MAXIMUM", x, 1e-6), p))

    b.new_frame("Iris Parallax", rows=8, color=(0.15, 0.2, 0.25))
    ox = b.m("DIVIDE", b.m("MULTIPLY", vx, sc), vz)
    oy = b.m("DIVIDE", b.m("MULTIPLY", vy, sc), vz)
    ri, ro = b.repeat([("U", "FLOAT", u0), ("W", "FLOAT", w0)], 4, "POM")
    d = depth(ri.outputs["U"], ri.outputs["W"])
    b.put(ro.inputs["U"], b.m("SUBTRACT", u0, b.m("MULTIPLY", ox, d)))
    b.put(ro.inputs["W"], b.m("SUBTRACT", w0, b.m("MULTIPLY", oy, d)))
    pu, pw = ro.outputs["U"], ro.outputs["W"]
    icx, icy = vxy(G["Eye Iris Center"])
    isx, isy = vxy(G["Eye Iris Scale"])
    puv = b.xyz(b.m("MULTIPLY_ADD", b.m("SUBTRACT", pu, cx), isx, icx), b.m("MULTIPLY_ADD", b.m("SUBTRACT", pw, cy), isy, icy), 0.0)
    pc, pa = tex("Eye Main", puv, "iris")
    bc, ba = tex("Eye Main", uvn.outputs["UV"], "base")
    b.new_frame("Disc Mask", rows=6, color=(0.22, 0.15, 0.2))
    du, dw = b.m("SUBTRACT", u0, cx), b.m("SUBTRACT", w0, cy)
    rr = b.m("ADD", b.m("MULTIPLY", du, du), b.m("MULTIPLY", dw, dw))
    inner = b.m("MULTIPLY", r2, b.m("SUBTRACT", 1.0, G["Eye Disc Feather"]))
    s = b.sat(b.m("DIVIDE", b.m("SUBTRACT", rr, inner), b.m("MAXIMUM", b.m("SUBTRACT", r2, inner), 1e-6)))
    mc_col, mc_a = tex("Eye Mask Matcap", uvn.outputs["UV"], "mask")
    rmx, rmy = vxy(G["Eye Mask Remap"])
    m = b.m("MULTIPLY", b.m("SUBTRACT", 1.0, b.smooth01(s)), b.sat(b.mixf(mc_a, rmx, rmy)), label="disc mask")
    b.new_frame("Caustic", rows=12, color=(0.25, 0.25, 0.12))
    L = b.v("NORMALIZE", b.v("ADD", G["Light Dir"], G["Caustic Light Offset"]))
    lx, ly, ln = b.v("DOT_PRODUCT", L, T), b.v("DOT_PRODUCT", L, Bt), b.v("DOT_PRODUCT", L, N)
    ccx, ccy = vxy(G["Caustic Center"])
    cu = b.mixf(G["Caustic Refracted"], u0, pu)
    cw = b.mixf(G["Caustic Refracted"], w0, pw)
    dirc = b.v("NORMALIZE", b.xyz(b.m("SUBTRACT", cu, ccx), b.m("SUBTRACT", cw, ccy), 0.0))
    ldir = b.v("NORMALIZE", b.xyz(b.m("MULTIPLY", lx, -1.0), b.m("MULTIPLY", ly, -1.0), 0.0))
    A = b.m("POWER", b.sat(b.v("DOT_PRODUCT", dirc, ldir)), G["Caustic Sharpness"])
    fw = G["Caustic Front Back"]
    fb = b.smooth01(b.m("DIVIDE", b.m("ADD", ln, fw), b.m("MAXIMUM", b.m("MULTIPLY", fw, 2.0), 1e-4)))
    Bf = b.m("MULTIPLY", fb, b.m("POWER", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, b.m("ABSOLUTE", ln)), 1e-5),
                                   G["Caustic Angle Response"]))
    caus = b.m("MAXIMUM", b.mixf(G["Caustic Light Influence"], 1.0, b.m("MULTIPLY", A, Bf)),
               b.m("MULTIPLY", b.m("SUBTRACT", 1.0, fb), G["Caustic Back Light Min"]))
    caus = b.mixf(G["Caustic Binary"], caus, b.m("GREATER_THAN", caus, G["Caustic Threshold"]))
    caus = b.m("MULTIPLY", caus, b.mixf(G["Caustic Refracted"], ba, pa), label="caustic")
    ccol = b.new("ShaderNodeMix", "caustic colour", data_type="RGBA", blend_type="MULTIPLY", clamp_factor=True)
    b.put(ccol.inputs[0], 1.0)
    b.put(ccol.inputs[6], G["Caustic Color"])
    b.put(ccol.inputs[7], b.xyz(caus, caus, caus))
    ccol = ccol.outputs[2]
    col = b.mixc(G["Caustic Refracted"], pc, b.v("ADD", pc, ccol))
    b.new_frame("Eye Bundle", rows=4, color=(0.2, 0.2, 0.2))
    b.link(b.bundle([("T", "VECTOR", T), ("B", "VECTOR", Bt), ("N", "VECTOR", N), ("VX", "FLOAT", vx),
                     ("VY", "FLOAT", vy), ("VZ", "FLOAT", vz), ("U", "FLOAT", u0), ("W", "FLOAT", w0),
                     ("UV", "VECTOR", uvn.outputs["UV"]), ("DU", "FLOAT", du), ("DW", "FLOAT", dw), ("R", "FLOAT", R),
                     ("Mask", "FLOAT", m)], "Eye"), go.inputs["Eye"])
    b.link(col, go.inputs["Color"])
    b.link(bc, go.inputs["Base"])
    finish(g, go, b)


def eye_rings_group():
    g, gi, go, b = start("GI Eye Rings")
    sock(g, "Color", IN, C, (0.0, 0.0, 0.0))
    sock(g, "Eye", IN, BU)
    for k in (1, 2, 3):
        sock(g, "Eye Layer %d" % k, IN, CL)
    for n, t, d in EYE:
        if n in EYE_RING:
            sock(g, n, IN, SOCK[t], d)
    sock(g, "Color", OUT, C)
    G = gi.outputs

    def vxy(v):
        x, y, _ = b.sepxyz(v)
        return x, y

    b.new_frame("Eye Values", rows=6, color=(0.2, 0.15, 0.12))
    E = b.unbundle(G["Eye"], EYEB, "Eye")
    vx, vy, vz, u0, w0, m = E["VX"], E["VY"], E["VZ"], E["U"], E["W"], E["Mask"]
    col = G["Color"]
    tm = b.attr("gi_time", "VIEW_LAYER").outputs["Fac"]
    b.new_frame("Ring Layer", rows=14, color=(0.2, 0.22, 0.12))
    ci, co = b.closure([("Color", "RGBA"), ("Params", "BUNDLE"), ("Map", "CLOSURE")], [("Color", "RGBA")], "Ring Layer")
    P = b.unbundle(ci.outputs["Params"], [(n, t) for n, t in RING], "Layer values")
    cin = ci.outputs["Color"]
    pk = b.m("MULTIPLY", b.m("MULTIPLY", m, P["Parallax"]), -1.0)
    sxk, syk = vxy(P["Scroll"])
    pvx, pvy = vxy(P["Pivot"])
    lu = b.m("SUBTRACT", b.m("ADD", b.m("MULTIPLY_ADD", b.m("DIVIDE", vx, vz), pk, u0), sxk), pvx)
    lw = b.m("SUBTRACT", b.m("ADD", b.m("MULTIPLY_ADD", b.m("DIVIDE", vy, vz), pk, w0), syk), pvy)
    ang = b.m("SUBTRACT", b.m("MULTIPLY", tm, P["Rot Speed"]), b.m("RADIANS", P["Rot Offset"]))
    sa, ca = b.m("SINE", ang), b.m("COSINE", ang)
    ru = b.m("ADD", b.m("SUBTRACT", b.m("MULTIPLY", lu, ca), b.m("MULTIPLY", sa, lw)), pvx)
    rw = b.m("ADD", b.m("ADD", b.m("MULTIPLY", lw, ca), b.m("MULTIPLY", sa, lu)), pvy)
    kx, ky = vxy(P["Scale"])
    sdx, sdy = vxy(b.v("NORMALIZE", P["Sine Dir"]))
    sn = b.m("MULTIPLY", b.m("SINE", b.m("MULTIPLY", tm, P["Sine Speed"])), P["Sine Amp"])
    fu = b.m("MULTIPLY_ADD", sdx, sn, b.m("ADD", b.m("DIVIDE", b.m("SUBTRACT", ru, 0.5), b.m("MAXIMUM", kx, 1e-5)), 0.5))
    fv = b.m("MULTIPLY_ADD", sdy, sn, b.m("ADD", b.m("DIVIDE", b.m("SUBTRACT", rw, 0.5), b.m("MAXIMUM", ky, 1e-5)), 0.5))
    b.new_frame("Ring Sample", rows=8, color=(0.2, 0.22, 0.12))
    lsm = b.evaluate(ci.outputs["Map"], [("UV", "VECTOR", b.xyz(fu, fv, 0.0))], [("Color", "RGBA"), ("Alpha", "FLOAT")],
                     "layer map")
    lc, la = lsm["Color"], lsm["Alpha"]
    lt = b.new("ShaderNodeMix", "tint", data_type="RGBA", blend_type="MULTIPLY", clamp_factor=True)
    b.put(lt.inputs[0], 1.0)
    b.put(lt.inputs[6], lc)
    b.put(lt.inputs[7], P["Tint"])
    lt = lt.outputs[2]
    b.new_frame("Ring Ramp", rows=8, color=(0.2, 0.22, 0.12))
    rs = P["Ramp Strength"]
    ramp_add = b.v("ADD", lt, b.xyz(rs, rs, rs))
    ramp_mul = b.mixc(rs, lt, lt)
    ramp_rep = b.mixc(rs, lt, WHITE)
    rl = b.index_switch("RGBA", b.m("MINIMUM", b.m("ROUND", P["Ramp Blend"]), 2.0), [ramp_add, ramp_mul, ramp_rep],
                        "ramp blend")
    lt = b.mixc(b.m("GREATER_THAN", P["Use Ramp"], 0.5), lt, rl)
    b.new_frame("Ring Blend", rows=8, color=(0.2, 0.22, 0.12))
    I = P["Intensity"]
    li = b.v("SCALE", lt, scale=I)
    a = b.m("MULTIPLY", m, b.sat(b.m("MULTIPLY", la, I)))
    m_lerp = b.mixc(a, cin, li)
    m_add = b.v("ADD", cin, b.v("SCALE", li, scale=a))
    m_mul = b.v("ADD", cin, b.v("SCALE", b.v("MULTIPLY", cin, li), scale=a))
    ov = b.new("ShaderNodeMix", "overlay (sRGB)", data_type="RGBA", blend_type="OVERLAY", clamp_factor=True)
    b.put(ov.inputs[0], 1.0)
    b.put(ov.inputs[6], b.powc(cin, 1 / 2.2))
    b.put(ov.inputs[7], b.powc(li, 1 / 2.2))
    m_ov = b.mixc(a, cin, b.powc(ov.outputs[2], 2.2))
    m_mult = b.mixc(a, cin, b.v("MULTIPLY", cin, li))
    b.put(co.inputs["Color"], b.index_switch("RGBA", b.m("MINIMUM", b.m("ROUND", P["Blend"]), 4.0),
                                             [m_lerp, m_add, m_mul, m_ov, m_mult], "layer blend"))
    ring = co.outputs[0]
    b.new_frame("Ring Layers 1-3", rows=9, color=(0.2, 0.22, 0.12))
    for k in (1, 2, 3):
        bun = b.bundle([(n, t, G["L%d %s" % (k, n)]) for n, t in RING], "Layer %d" % k)
        ev = b.evaluate(ring, [("Color", "RGBA", col), ("Params", "BUNDLE", bun),
                               ("Map", "CLOSURE", G["Eye Layer %d" % k])], [("Color", "RGBA")], "Layer %d" % k)
        col = b.switch("RGBA", G["L%d On" % k], col, ev["Color"], "Layer %d" % k)
    b.link(col, go.inputs["Color"])
    finish(g, go, b)


def eye_finish_group():
    g, gi, go, b = start("GI Eye Finish")
    sock(g, "Color", IN, C, (0.0, 0.0, 0.0))
    sock(g, "Base", IN, C, (0.0, 0.0, 0.0))
    sock(g, "Eye", IN, BU)
    for n in ("Eye Mask Matcap", "Eye Highlight SDF", "Eye Highlight Ramp"):
        sock(g, n, IN, CL)
    sock(g, "Vertex Color", IN, C, (0.0, 0.0, 0.0))
    for n, t, d in EYE:
        if n in EYE_FIN:
            sock(g, n, IN, SOCK[t], d)
    sock(g, "Color", OUT, C)
    sock(g, "Shadow Color", OUT, C)
    sock(g, "Alpha", OUT, F)
    G = gi.outputs

    def tex(name, uv, tag):
        r = b.evaluate(G[name], [("UV", "VECTOR", uv)], [("Color", "RGBA"), ("Alpha", "FLOAT")], tag)
        return r["Color"], r["Alpha"]

    def vxy(v):
        x, y, _ = b.sepxyz(v)
        return x, y

    b.new_frame("Eye Values", rows=6, color=(0.2, 0.15, 0.12))
    E = b.unbundle(G["Eye"], EYEB, "Eye")
    T, Bt, N, du, dw, R, m, uv0 = E["T"], E["B"], E["N"], E["DU"], E["DW"], E["R"], E["Mask"], E["UV"]
    col, bc = G["Color"], G["Base"]
    b.new_frame("Eye Matcap", rows=10, color=(0.25, 0.2, 0.15))
    fx, fy, _ = b.sepxyz(G["Matcap Invert UV"])
    sxm = b.m("SUBTRACT", 1.0, b.m("MULTIPLY", b.m("GREATER_THAN", fx, 0.5), 2.0))
    sym = b.m("SUBTRACT", 1.0, b.m("MULTIPLY", b.m("GREATER_THAN", fy, 0.5), 2.0))
    ex = b.m("MULTIPLY", b.m("DIVIDE", du, R), sxm)
    ey = b.m("MULTIPLY", b.m("DIVIDE", dw, R), sym)
    e2 = b.m("ADD", b.m("MULTIPLY", ex, ex), b.m("MULTIPLY", ey, ey))
    ez = b.m("SQRT", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, e2), 0.0))
    sph = b.v("NORMALIZE", b.v("ADD", b.v("ADD", b.v("SCALE", T, scale=ex), b.v("SCALE", Bt, scale=ey)),
                                b.v("SCALE", N, scale=ez)))
    nn = b.v("NORMALIZE", b.mixv(G["Matcap Spherical Lerp"], N, sph))
    nn = b.mixv(b.m("LESS_THAN", e2, 1.0), N, nn)
    vt = b.new("ShaderNodeVectorTransform", "to view", vector_type="NORMAL", convert_from="WORLD", convert_to="CAMERA")
    b.put(vt.inputs["Vector"], nn)
    nx, ny, _ = b.sepxyz(vt.outputs["Vector"])
    mcc, _ = tex("Eye Mask Matcap", b.xyz(b.m("MULTIPLY_ADD", nx, 0.5, 0.5), b.m("MULTIPLY_ADD", ny, 0.5, 0.5), 0.0),
                 "matcap")
    mt = b.new("ShaderNodeMix", "matcap tint", data_type="RGBA", blend_type="MULTIPLY", clamp_factor=True)
    b.put(mt.inputs[0], 1.0)
    b.put(mt.inputs[6], mcc)
    b.put(mt.inputs[7], G["Matcap Tint"])
    mt = mt.outputs[2]
    rgb = b.new("ShaderNodeRGBToBW")
    b.put(rgb.inputs[0], mt)
    th, sm = G["Matcap Threshold"], G["Matcap Smoothness"]
    lo_ = b.m("MULTIPLY_ADD", sm, -0.5, th)
    bn = b.smooth01(b.m("DIVIDE", b.m("SUBTRACT", rgb.outputs[0], lo_), b.m("MAXIMUM", sm, 1e-4)))
    mcv = b.v("SCALE", b.mixc(G["Matcap Use Binary"], mt, b.xyz(bn, bn, bn)), scale=G["Matcap Intensity"])
    col = b.v("ADD", col, b.mixc(G["Matcap Blend"], mcv, b.v("MULTIPLY", col, mcv)))
    eye = b.mixc(m, bc, col, "base outside the disc")
    b.new_frame("Highlight Quads", rows=8, color=(0.2, 0.2, 0.2))
    hs, _ = tex("Eye Highlight SDF", uv0, "highlight SDF")
    hv = b.sep(hs)[0]
    hv = b.mixf(G["Highlight Invert"], hv, b.m("SUBTRACT", 1.0, hv))
    hv = b.m("SUBTRACT", hv, b.sat(G["Highlight Center"]))
    hr_, _ = tex("Eye Highlight Ramp", b.xyz(b.sat(b.m("DIVIDE", hv, b.m("MAXIMUM", G["Highlight Ramp Width"], 0.01))),
                                             0.875, 0.0), "highlight ramp")
    hramp = b.mixc(b.m("GREATER_THAN", G["Highlight Use Ramp"], 0.5), WHITE, hr_)
    hcol = b.new("ShaderNodeMix", "highlight colour", data_type="RGBA", blend_type="MULTIPLY", clamp_factor=True)
    b.put(hcol.inputs[0], 1.0)
    b.put(hcol.inputs[6], hramp)
    b.put(hcol.inputs[7], G["Highlight Color"])
    hcol = b.v("SCALE", hcol.outputs[2], scale=G["Highlight Intensity"])
    part = b.m("GREATER_THAN", b.sep(G["Vertex Color"])[0], 0.5, label="highlight part")
    out = b.mixc(part, eye, hcol)
    alpha = b.mixf(part, 1.0, b.m("GREATER_THAN", hv, 0.0))
    st = b.new("ShaderNodeMix", "in-shadow colour", data_type="RGBA", blend_type="MULTIPLY", clamp_factor=True)
    b.put(st.inputs[0], 1.0)
    b.put(st.inputs[6], out)
    b.put(st.inputs[7], G["Eye Shadow Tint"])
    b.link(out, go.inputs["Color"])
    b.link(st.outputs[2], go.inputs["Shadow Color"])
    b.link(alpha, go.inputs["Alpha"])
    finish(g, go, b)


def eye_uber_group():
    g, gi, go, b = start("GI Eye Uber")
    for n in EYE_TEX:
        sock(g, n, IN, CL)
    sock(g, "Vertex Color", IN, C, (0.0, 0.0, 0.0))
    sock(g, "Light Dir", IN, V, (0.0, 0.0, 1.0))
    for n, t, d in EYE:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Color", OUT, C)
    sock(g, "Shadow Color", OUT, C)
    sock(g, "Alpha", OUT, F)
    G = gi.outputs
    b.new_frame("Iris", rows=2, color=(0.15, 0.2, 0.25))
    iris = b.group("GI Eye Iris")
    wire(b, iris, G)
    b.new_frame("Rings", rows=2, color=(0.2, 0.22, 0.12))
    rings = b.group("GI Eye Rings")
    b.link(iris.outputs["Color"], rings.inputs["Color"])
    b.link(iris.outputs["Eye"], rings.inputs["Eye"])
    wire(b, rings, G)
    b.new_frame("Finish", rows=2, color=(0.25, 0.2, 0.15))
    fin = b.group("GI Eye Finish")
    b.link(rings.outputs["Color"], fin.inputs["Color"])
    b.link(iris.outputs["Base"], fin.inputs["Base"])
    b.link(iris.outputs["Eye"], fin.inputs["Eye"])
    wire(b, fin, G)
    b.link(fin.outputs["Color"], go.inputs["Color"])
    b.link(fin.outputs["Shadow Color"], go.inputs["Shadow Color"])
    b.link(fin.outputs["Alpha"], go.inputs["Alpha"])
    finish(g, go, b)


def hair_shadow_group():
    g, gi, go, b = start("GI Hair Shadow")
    sock(g, "Eye Mask", IN, CL)
    sock(g, "Hair Map", IN, CL)
    for n, t, d in HSH:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Lit", OUT, F)
    G = gi.outputs
    b.new_frame("Pixel in head space (object props: head axes, baked eye rect and hair map rect)", rows=8,
                color=(0.2, 0.15, 0.12))
    hf = b.attr("gi_head_fwd", "OBJECT").outputs["Vector"]
    hr = b.attr("gi_head_right", "OBJECT").outputs["Vector"]
    hu = b.attr("gi_head_up", "OBJECT").outputs["Vector"]
    hp = b.attr("gi_head_pos", "OBJECT").outputs["Vector"]
    elo, esz = b.sepxyz(b.attr("gi_eye_lo", "OBJECT").outputs["Vector"]), \
        b.sepxyz(b.attr("gi_eye_size", "OBJECT").outputs["Vector"])
    hlo, hsz = b.sepxyz(b.attr("gi_hs_lo", "OBJECT").outputs["Vector"]), \
        b.sepxyz(b.attr("gi_hs_size", "OBJECT").outputs["Vector"])
    geo = b.new("ShaderNodeNewGeometry")
    inc = geo.outputs["Incoming"]
    rel = b.v("SUBTRACT", geo.outputs["Position"], hp)
    s, u, f = b.v("DOT_PRODUCT", rel, hr), b.v("DOT_PRODUCT", rel, hu), b.v("DOT_PRODUCT", rel, hf)
    b.new_frame("Eye region (game: hair shadow is only kept on stencil-165 pixels)", rows=5,
                color=(0.22, 0.15, 0.2))
    eu = b.m("DIVIDE", b.m("SUBTRACT", s, elo[0]), esz[0])
    ev = b.m("DIVIDE", b.m("SUBTRACT", u, elo[1]), esz[1])
    emk = b.evaluate(G["Eye Mask"], [("UV", "VECTOR", b.xyz(eu, ev, 0.0))], [("Color", "RGBA"), ("Alpha", "FLOAT")],
                     "eye mask")
    em = b.m("MAXIMUM", b.m("GREATER_THAN", b.sep(emk["Color"])[0], 0.5), b.m("GREATER_THAN", emk["Alpha"], 0.5))
    b.new_frame("Game hair-shadow pass: hair squeezed by _HairShadowExtrusion, moved down by "
                "(1 + shift.y) * 7.5 mm * (1 - sat(dot(up, V) * remap.x - remap.y)), sideways by shift.x * 4.5 mm", rows=10, color=(0.15, 0.2, 0.25))
    shx, shy, _ = b.sepxyz(G["Hair Shadow Stencil Shift"])
    vrx, vry, _ = b.sepxyz(G["Hair Shadow Vertical Remap"])
    down = b.m("MULTIPLY", b.m("MULTIPLY", b.m("ADD", shy, 1.0), 0.0075),
               b.m("SUBTRACT", 1.0, b.sat(b.m("MULTIPLY_ADD", b.v("DOT_PRODUCT", hu, inc), vrx,
                                                b.m("MULTIPLY", vry, -1.0)))))
    sh_s = b.m("ADD", s, b.m("MULTIPLY", b.m("ADD", shx, G["Hair Shadow Light Shift"]), 0.0045))
    sh_s = b.m("DIVIDE", sh_s, b.m("MAXIMUM", G["Hair Shadow Extrusion"], 0.01))
    sh_u = b.m("ADD", u, down)
    b.new_frame("Hair map: R = hair lying in front of the face (head-space front view); shadow = eye region x hair", rows=7, color=(0.2, 0.22, 0.12))
    hm = b.evaluate(G["Hair Map"], [("UV", "VECTOR", b.xyz(b.m("DIVIDE", b.m("SUBTRACT", sh_s, hlo[0]), hsz[0]),
                                                             b.m("DIVIDE", b.m("SUBTRACT", sh_u, hlo[1]), hsz[1]),
                                                             0.0))], [("Color", "RGBA")], "hair map")["Color"]
    cov = b.sep(hm, "hair")[0]
    shadow = b.m("MULTIPLY", em, b.m("GREATER_THAN", cov, 0.5))
    b.link(b.m("SUBTRACT", 1.0, shadow), go.inputs["Lit"])
    finish(g, go, b)


def character_group():
    g, gi, go, b = start("GI Character")
    pt = g.interface.new_panel("Textures")
    sock(g, "Main Tex", IN, C, (0.8, 0.8, 0.8), pt)
    sock(g, "Main Alpha", IN, F, 1.0, pt)
    sock(g, "LightMap Color", IN, C, (0.0, 0.5, 0.0), pt)
    sock(g, "LightMap Alpha", IN, F, 0.0, pt)
    sock(g, "LightMap Smooth", IN, C, (0.0, 0.5, 0.0), pt)
    sock(g, "Normal Map", IN, C, (0.5, 0.5, 1.0), pt)
    sock(g, "Bump Scale", IN, F, 1.0, pt)
    sock(g, "Eye Mask", IN, C, (0.0, 0.0, 0.0), pt)
    for n in ("Ramp", "Metal Map", "Spec Ramp", "Face SDF", "Expression Atlas", "See Through Mask", "Hair Cover Map") + EYE_TEX:
        sock(g, n, IN, CL, None, pt)
    ps = g.interface.new_panel("Features")
    for n, d in (("Shadow Ramp", True), ("Metal", False), ("Specular", True), ("Face", False), ("New SDF", False),
                 ("Emission", True), ("Use Normal Map", False), ("Expression", False), ("Alpha Clip", False),
                 ("Hair Map", False), ("Use Eye Mask", False), ("See Through", False), ("Hair Shadow", False), ("Self Shadow", True), ("Alpha Blend", False), ("Eye Uber", False)):
        sock(g, n, IN, BO, d, ps)
    sock(g, "Face Flip", IN, F, 0.0, ps)
    pce = g.interface.new_panel("Custom emission (yours, added on top of the game's)", default_closed=True)
    sock(g, "Custom Emission", IN, BO, False, pce)
    sock(g, "Custom Emission Map", IN, C, (1.0, 1.0, 1.0), pce)
    sock(g, "Custom Emission Mask", IN, F, 1.0, pce, 0.0, 1.0)
    sock(g, "Custom Emission Color", IN, C, (1.0, 1.0, 1.0), pce)
    sock(g, "Custom Emission Strength", IN, F, 1.0, pce, 0.0, 100.0)
    pst = g.interface.new_panel("Hair See Through (eyes)", default_closed=True)
    for n, t, d in SEE:
        sock(g, n, IN, SOCK[t], d, pst)
    sock(g, "Stencil Source", IN, F, 0.0, pst, 0.0, 2.0)
    phs = g.interface.new_panel("Hair Shadow (eyes)", default_closed=True)
    for n, t, d in HSH:
        sock(g, n, IN, SOCK[t], d, phs)
    pey = g.interface.new_panel("Eye Uber (Character_Eye_Uber pupils)", default_closed=True)
    for n, t, d in EYE:
        sock(g, n, IN, SOCK[t], d, pey)
    panels = {}
    for n, t, d in GLOBAL:
        pn = "Metal" if n.startswith("MT ") else "Face" if n.startswith("Face") else \
            "Emission / Alpha" if n.startswith("Emission") or n.startswith("Main Tex") else "Shadow"
        if pn not in panels:
            panels[pn] = g.interface.new_panel(pn, default_closed=True)
        sock(g, n, IN, SOCK[t], d, panels[pn])
    pe = g.interface.new_panel("Expression (flipbook)", default_closed=True)
    for n, t, d in EXPR:
        sock(g, n, IN, SOCK[t], d, pe)
    for k in range(1, 6):
        pk = g.interface.new_panel("Material ID %d" % k, default_closed=True)
        for n, t, d in PER_ID:
            sock(g, "%s %d" % (n, k), IN, SOCK[t], d, pk)
    pol = g.interface.new_panel("Outline shell on this material (see-through hair)", default_closed=True)
    sock(g, "Outline Shell", IN, BO, False, pol)
    for n, t, d in OUTLINE:
        sock(g, "Shell " + n, IN, SOCK[t], d, pol)
    sock(g, "Shader", OUT, S)
    sock(g, "Displacement", OUT, V)
    G = gi.outputs
    b.new_frame("0 Game values -> one Params bundle", rows=1, color=(0.25, 0.2, 0.15), colw=300)
    PB = b.bundle([(n, t, G[n]) for n, t in PARAMS], "Params")
    b.new_frame("1 Vertex colour (raw bytes), UV0, normal map", rows=5, color=(0.2, 0.2, 0.2), colw=240)
    vc = b.new("ShaderNodeVertexColor", "Vertex colour", layer_name="")
    vcs = b.powc(vc.outputs["Color"], 1.0 / 2.2, "back to raw bytes (sRGB) like the game")
    uv0 = b.new("ShaderNodeUVMap", "UV0 (active render UV)")
    b.new_frame("1b Normal map, game decode: xy = (RG*2-1)*BumpScale, z = sqrt(1 - min(1, R^2 + G^2)) of raw RG "
                "(blue unused); z > .99 keeps the mesh normal", rows=7, color=(0.2, 0.2, 0.2), colw=240)
    nr, ng, nb = b.sep(G["Normal Map"])
    nx = b.m("MULTIPLY", b.m("MULTIPLY_ADD", nr, 2.0, -1.0), G["Bump Scale"])
    ny = b.m("MULTIPLY", b.m("MULTIPLY_ADD", ng, 2.0, -1.0), G["Bump Scale"])
    nz = b.m("SQRT", b.m("SUBTRACT", 1.0, b.m("MINIMUM", b.m("ADD", b.m("MULTIPLY", nr, nr), b.m("MULTIPLY", ng, ng)), 1.0)))
    tn = b.v("NORMALIZE", b.xyz(nx, ny, b.m("MAXIMUM", nz, 1e-4)))
    tcol = b.v("MULTIPLY_ADD", tn, (0.5, 0.5, 0.5), (0.5, 0.5, 0.5))
    nm = b.new("ShaderNodeNormalMap", "Normal Map", space="TANGENT")
    b.put(nm.inputs["Strength"], 1.0)
    b.put(nm.inputs["Color"], tcol)
    geo = b.new("ShaderNodeNewGeometry")
    mapped = b.mixv(b.m("GREATER_THAN", nz, 0.99), nm.outputs["Normal"], geo.outputs["Normal"], "z > .99: mesh normal")
    b.new_frame("1c HAIR_MAP: on pixels with ID = Select Mat ID (or any ID when 0) the map is not a normal map: "
                "mesh normal, AO = R (R < .25 -> 0 with anti-alias)", rows=7, color=(0.2, 0.2, 0.2), colw=240)
    hid = material_id(b, G["LightMap Alpha"], G)
    selm = b.m("MAXIMUM", b.m("COMPARE", G["Select Mat ID"], 0.0, 0.01), b.m("COMPARE", hid, G["Select Mat ID"], 0.01))
    hsel = b.switch("FLOAT", G["Hair Map"], 0.0, selm, "Hair Map")
    hair_ao = b.m("MULTIPLY", nr, b.mixf(b.m("GREATER_THAN", G["Hair Map Anti Alias"], 0.0), 1.0,
                                         b.m("GREATER_THAN", nr, 0.2499)), label="hair AO")
    mapped = b.mixv(hsel, mapped, geo.outputs["Normal"], "hair map: mesh normal")
    normal = b.switch("VECTOR", G["Use Normal Map"], geo.outputs["Normal"], mapped, "Use Normal Map")
    b.new_frame("2 Head axes (object props, drivers from the head empty)", rows=3, color=(0.2, 0.15, 0.12), colw=240)
    hf = b.attr("gi_head_fwd", "OBJECT").outputs["Vector"]
    hr = b.attr("gi_head_right", "OBJECT").outputs["Vector"]
    b.new_frame("3 Surface (ID, AO, albedo, emission, per-ID values)", rows=2, color=(0.25, 0.2, 0.15), colw=300)
    su = b.group("GI Surface", Main__Tex=G["Main Tex"], Main__Alpha=G["Main Alpha"], LightMap__Color=G["LightMap Color"],
                 LightMap__Smooth=G["LightMap Smooth"],
                 LightMap__Alpha=G["LightMap Alpha"], Vertex__Color=vcs, Normal=normal, Params=PB,
                 Hair__AO=hair_ao, Hair__Select=b.switch("FLOAT", G["Use Normal Map"], 0.0, hsel, "needs the map"))
    SU, IDPS = su.outputs["Surface"], su.outputs["ID Params"]
    b.new_frame("4 Light (per light): direction, tint, dim, tone, scene shadow", rows=2, color=(0.2, 0.22, 0.12),
                colw=300)
    hsg = b.group("GI Hair Shadow", Eye__Mask=G["See Through Mask"], Hair__Map=G["Hair Cover Map"])
    for n, t, d in HSH:
        b.link(G[n], hsg.inputs[n])
    hs = b.switch("FLOAT", G["Hair Shadow"], 1.0, hsg.outputs["Lit"],
                  "Hair Shadow (new models: hair outline shadow on the eye region)")
    exp_on = b.m("GREATER_THAN", b.attr("gi_exp", "OBJECT").outputs["Factor"], 0.5, label="flipbook expression on")
    hs = b.m("MAXIMUM", hs, exp_on, label="no eye hair shadow during a flipbook expression")
    ss = b.switch("FLOAT", G["Self Shadow"], 0.0, 1.0, "Self Shadow")
    LI = b.group("GI Light", Normal=normal, Geo__Normal=geo.outputs["Normal"], Hair__Shadow=hs,
                 Self__Shadow=ss).outputs["Light"]
    b.new_frame("5 Diffuse ramp / Face (Face switch)", rows=3, color=(0.15, 0.2, 0.25), colw=300)
    df = b.group("GI Diffuse", Surface=SU, ID__Params=IDPS, Params=PB, Light=LI, Ramp=G["Ramp"],
                 Use__Ramp=G["Shadow Ramp"])
    fc = b.group("GI Face", Surface=SU, ID__Params=IDPS, Params=PB, Light=LI, Face__SDF=G["Face SDF"],
                 UV=uv0.outputs["UV"], Head__Forward=hf, Head__Right=hr, New__SDF=G["New SDF"], Flip=G["Face Flip"])
    shade = b.switch("BUNDLE", G["Face"], df.outputs["Shade"], fc.outputs["Shade"], "Face")
    b.new_frame("5b Eye Uber (Character_Eye_Uber): parallax iris, caustic, ring layers, matcap, highlight quads; "
                "G-buffer lit = colour, in shadow = colour x _EyeInShadowTintColor (no toon ramp)", rows=3,
                color=(0.22, 0.15, 0.2), colw=300)
    ldir = b.unbundle(LI, [("Dir", "VECTOR")], "light dir")["Dir"]
    eg = b.group("GI Eye Uber", Vertex__Color=vcs, Light__Dir=ldir)
    for n in EYE_TEX:
        b.link(G[n], eg.inputs[n])
    for n, t, d in EYE:
        b.link(G[n], eg.inputs[n])
    eshade = b.bundle([("Toon", "RGBA", eg.outputs["Color"]), ("Shadow Color", "RGBA", eg.outputs["Shadow Color"]),
                       ("In Shadow", "FLOAT", 0.0)], "eye shade")
    shade = b.switch("BUNDLE", G["Eye Uber"], shade, eshade, "Eye Uber")
    eye_alpha = b.switch("FLOAT", G["Eye Uber"], 1.0, eg.outputs["Alpha"], "Eye Uber highlight cut")
    b.new_frame("6 Specular (switch) / 7 Metal (switch, lightmap.R > 0.9)", rows=5, color=(0.25, 0.25, 0.12),
                colw=300)
    sp = b.group("GI Specular", Surface=SU, ID__Params=IDPS, Light=LI)
    spc = b.switch("RGBA", G["Specular"], BLACK, sp.outputs["Specular"], "Specular")
    insh = b.unbundle(shade, [("In Shadow", "FLOAT")], "In Shadow")["In Shadow"]
    mt = b.group("GI Metal", Surface=SU, Params=PB, Light=LI, In__Shadow=insh, Metal__Map=G["Metal Map"],
                 Spec__Ramp=G["Spec Ramp"])
    mask = b.unbundle(SU, [("Metal Mask", "FLOAT")], "Metal mask")["Metal Mask"]
    ism = b.switch("FLOAT", G["Metal"], 0.0, mask, "Metal")
    b.new_frame("7b Per-pixel metal blend (values, not bundles: a bundle cannot switch per pixel)", rows=7,
                color=(0.25, 0.25, 0.12), colw=260)
    sa = b.unbundle(shade, SHADE, "toon shade")
    sm = b.unbundle(mt.outputs["Shade"], SHADE, "metal shade")
    shade = b.bundle([(n, t, (b.mixc if t == "RGBA" else b.mixf)(ism, sa[n], sm[n], "metal " + n)) for n, t in SHADE],
                     "Shade")
    spc = b.mixc(ism, spc, mt.outputs["Metal Spec"], "metal spec")
    b.new_frame("7c Expression flipbook on UV1 (switch; game FacialUVExpression with _FacialExpEnable): replaces the "
                "lit / shadow targets by its alpha, no specular under it", rows=7, color=(0.22, 0.15, 0.2), colw=300)
    uv1 = b.new("ShaderNodeUVMap", "UV1", uv_map="UV1")
    ip = b.unbundle(IDPS, [("First Shadow", "RGBA"), ("Cool Shadow", "RGBA")], "ID shadow colours")
    li = b.unbundle(LI, [("Dir", "VECTOR"), ("Tone", "FLOAT")], "light dir / tone")
    smul = b.mixc(li["Tone"], ip["Cool Shadow"], ip["First Shadow"], "shadow mult")
    ex = b.group("GI Expression", UV1=uv1.outputs["UV"], Atlas=G["Expression Atlas"], Normal=geo.outputs["Normal"],
                 Light__Dir=li["Dir"], Shadow__Mult=smul)
    for n, t, d in EXPR:
        b.link(G[n], ex.inputs[n])
    ea = b.switch("FLOAT", G["Expression"], 0.0, ex.outputs["Alpha"], "Expression")
    sx = b.unbundle(shade, SHADE, "shade (expression)")
    shade = b.bundle([("Toon", "RGBA", b.mixc(ea, sx["Toon"], ex.outputs["Lit"], "flipbook lit")),
                      ("Shadow Color", "RGBA", b.mixc(ea, sx["Shadow Color"], ex.outputs["Shadow"], "flipbook shadow")),
                      ("In Shadow", "FLOAT", sx["In Shadow"])], "Shade")
    spc = b.v("SCALE", spc, scale=b.m("SUBTRACT", 1.0, ea), label="no spec under flipbook")
    b.new_frame("8 Combine (G-buffer colours + deferred character pass)", rows=2, color=(0.2, 0.2, 0.2), colw=300)
    amb = b.attr("gi_ambient", "VIEW_LAYER")
    cb = b.group("GI Combine", Surface=SU, Params=PB, Light=LI, Shade=shade, Specular=spc,
                 Use__Emission=G["Emission"], Ambient=amb.outputs["Color"])
    b.new_frame("9 Light Accumulation (sum over lights); alpha clip (alpha use 1)", rows=5, color=(0.2, 0.22, 0.12),
                colw=300)
    acc = b.new("ShaderNodeLightAccumulation")
    b.link(cb.outputs["Diffuse Light"], acc.inputs["Diffuse Light"])
    b.put(acc.inputs["Diffuse Color"], WHITE)
    b.put(acc.inputs["Glossy Color"], WHITE)
    keep = b.switch("FLOAT", G["Alpha Clip"], 1.0, b.m("GREATER_THAN", G["Main Alpha"], G["Main Tex Alpha Cutoff"]),
                    "Alpha Clip")
    em_r = b.sep(G["Eye Mask"], "Eye mask R")[0]
    eye_keep = b.switch("FLOAT", G["Use Eye Mask"], 1.0, b.m("LESS_THAN", em_r, 0.5),
                        "Use Eye Mask (game: face pass with _EnableEyeMaskDraw cuts the eye opening, pupils show)")
    keep = b.m("MULTIPLY", keep, eye_keep)
    stg = b.group("GI See Through", Mask=G["See Through Mask"], Alpha__Mask=nb)
    for n, t, d in SEE:
        b.link(G[n], stg.inputs[n])
    st = b.switch("FLOAT", G["See Through"], 1.0, stg.outputs["Alpha"],
                  "See Through (new models: hair over the eye region blended, game stencil 165 pass)")
    keep = b.m("MULTIPLY", keep, st)
    ab = b.switch("FLOAT", G["Alpha Blend"], 1.0, b.m("MULTIPLY", G["Main Alpha"], G["Main Tex Transparent Alpha"]),
                  "Alpha Blend (Character_Uber_Transparent: alpha = _MainTex.a * _TransparentAlpha, Blended)")
    keep = b.m("MULTIPLY", keep, ab)
    keep = b.m("MULTIPLY", keep, eye_alpha)
    b.new_frame("9a See-through stencil (game stencil 165) as the AOV gi_see_through: Stencil Source 1 = whole mesh "
                "(pupil, brow), 2 = where _EyeMask R >= .5 (Face_Eye); read by the compositor", rows=4,
                color=(0.15, 0.2, 0.25), colw=300)
    src = G["Stencil Source"]
    sval = b.m("MULTIPLY", b.m("GREATER_THAN", src, 0.5),
               b.mixf(b.m("GREATER_THAN", src, 1.5), 1.0, b.m("GREATER_THAN", em_r, 0.4999)), label="stencil 165")
    aov = b.new("ShaderNodeOutputAOV", "AOV gi_see_through")
    aov.aov_name = "gi_see_through"
    b.put(aov.inputs["Value"], sval)
    b.new_frame("9b Custom emission (yours): map * colour * strength * mask, added after the lights", rows=3,
                color=(0.25, 0.15, 0.2), colw=300)
    cem = b.v("SCALE", b.v("MULTIPLY", G["Custom Emission Map"], G["Custom Emission Color"]),
              scale=b.m("MULTIPLY", G["Custom Emission Strength"], G["Custom Emission Mask"]), label="custom emission")
    cem = b.switch("RGBA", G["Custom Emission"], (0.0, 0.0, 0.0, 1.0), cem, "Custom Emission")
    cen = b.new("ShaderNodeEmission")
    b.link(cem, cen.inputs["Color"])
    lit_sh = b.new("ShaderNodeAddShader")
    b.link(acc.outputs[0], lit_sh.inputs[0])
    b.link(cen.outputs[0], lit_sh.inputs[1])
    tr = b.new("ShaderNodeBsdfTransparent")
    mix = b.new("ShaderNodeMixShader")
    b.put(mix.inputs[0], keep)
    b.link(tr.outputs[0], mix.inputs[1])
    b.link(lit_sh.outputs[0], mix.inputs[2])
    b.new_frame("10 Outline shell drawn by this same material (see-through hair): one Blended material with overlap "
                "off draws only its front-most surface, so the strand hides the shell behind it like the game's depth "
                "test; shell faces carry gi_outline_normal", rows=6, color=(0.15, 0.2, 0.25), colw=300)
    og = b.group("GI Outline", "GI Outline (shell faces)")
    b.link(G["Main Tex"], og.inputs["Main Tex"])
    b.link(G["LightMap Alpha"], og.inputs["LightMap Alpha"])
    for n, t, d in OUTLINE:
        b.link(G["Shell " + n], og.inputs[n])
    an = b.attr("gi_outline_normal", "GEOMETRY", "gi_outline_normal (shell faces only)")
    shell = b.m("GREATER_THAN", b.v("LENGTH", an.outputs["Vector"]), 0.5, label="shell face")
    smix = b.new("ShaderNodeMixShader")
    b.put(smix.inputs[0], shell)
    b.link(mix.outputs[0], smix.inputs[1])
    b.link(og.outputs["Shader"], smix.inputs[2])
    sh_out = b.switch("SHADER", G["Outline Shell"], mix.outputs[0], smix.outputs[0], "Outline Shell")
    disp = b.switch("VECTOR", G["Outline Shell"], (0.0, 0.0, 0.0), b.v("SCALE", og.outputs["Displacement"], scale=shell),
                    "Outline Shell displacement")
    b.link(sh_out, go.inputs["Shader"])
    b.link(disp, go.inputs["Displacement"])
    finish(g, go, b)


OUTLINE = [("Outline Width", "FLOAT", 0.03), ("Max Outline Z Offset", "FLOAT", 1.0),
           ("Outline Offset Block B", "FLOAT", 0.0), ("Outline Vertex Color Passthrough", "FLOAT", 0.0),
           ("Outline Width Adjust Zs", "VECTOR", (0.01, 2.0, 6.0)),
           ("Outline Width Adjust Scales", "VECTOR", (0.105, 0.245, 0.6)), ("Use Face Map Width", "FLOAT", 0.0)]
for _k in range(1, 6):
    OUTLINE += [("Outline Color %d" % _k, "RGBA", (0.0, 0.0, 0.0, 1.0)), ("Color %d" % _k, "RGBA", (1.0, 1.0, 1.0, 1.0)),
                ("Outline Intensity %d" % _k, "FLOAT", 0.0)]
for _k in range(2, 6):
    OUTLINE += [("Use Material %d" % _k, "FLOAT", 0.0)]


def srgb_byte(b, lin, label=None):
    lo = b.m("MULTIPLY", lin, 12.92)
    hi = b.m("SUBTRACT", b.m("MULTIPLY", b.m("POWER", b.m("MAXIMUM", lin, 0.0), 0.41666667), 1.055), 0.055)
    return b.mixf(b.m("GREATER_THAN", lin, 0.0031308), lo, hi, label=label)


OUTLINE_HULL = ("Outline Width", "Max Outline Z Offset", "Outline Offset Block B", "Outline Width Adjust Zs",
                "Outline Width Adjust Scales", "Use Face Map Width")


def outline_hull_group():
    g, gi, go, b = start("GI Outline Hull")
    sock(g, "Face Map", IN, CL)
    for n, t, d in OUTLINE:
        if n in OUTLINE_HULL:
            sock(g, n, IN, SOCK[t], d)
    sock(g, "Displacement", OUT, V)
    sock(g, "Normal", OUT, V)
    G = gi.outputs
    b.new_frame("Outline Normal", rows=4, color=(0.15, 0.2, 0.25))
    an = b.attr("gi_outline_normal", "GEOMETRY", "gi_outline_normal (GI Outline modifier)")
    nt = b.new("ShaderNodeVectorTransform", "object -> world", vector_type="NORMAL", convert_from="OBJECT",
               convert_to="WORLD")
    b.put(nt.inputs["Vector"], an.outputs["Vector"])
    n = b.v("NORMALIZE", nt.outputs[0])
    b.new_frame("Screen Direction", rows=5, color=(0.15, 0.2, 0.25))
    fw = b.new("ShaderNodeVectorTransform", "Camera forward (world)", vector_type="VECTOR", convert_from="CAMERA",
               convert_to="WORLD")
    b.put(fw.inputs["Vector"], (0.0, 0.0, 1.0))
    f = b.v("NORMALIZE", fw.outputs[0])
    d2 = b.v("NORMALIZE", b.v("SUBTRACT", n, b.v("SCALE", f, scale=b.v("DOT_PRODUCT", n, f))))
    b.new_frame("Game Depth", rows=6, color=(0.25, 0.2, 0.12))
    cam = b.new("ShaderNodeCameraData")
    tanv = b.attr("gi_outline_tan", label="tan(fov/2) (addon viewport sync)").outputs["Factor"]
    dp = b.m("MULTIPLY", b.m("MULTIPLY", cam.outputs["View Z Depth"], tanv), 2.414, label="perspective depth")
    orth = b.attr("gi_outline_ortho", label="ortho view").outputs["Factor"]
    do = b.m("MULTIPLY", b.attr("gi_outline_ortho_h", label="ortho half height (m)").outputs["Factor"], 2.414)
    d = b.mixf(orth, dp, do, label="depth")
    b.new_frame("Width Scale", rows=8, color=(0.25, 0.2, 0.12), colw=260)
    zx, zy, zz = b.sepxyz(G["Outline Width Adjust Zs"])
    sx, sy, sz = b.sepxyz(G["Outline Width Adjust Scales"])
    lo = b.m("LESS_THAN", d, zy)
    z0 = b.mixf(lo, zy, zx)
    z1 = b.mixf(lo, zz, zy)
    s0 = b.mixf(lo, sy, sx)
    s1 = b.mixf(lo, sz, sy)
    t = b.sat(b.m("DIVIDE", b.m("SUBTRACT", d, z0), b.m("MAXIMUM", b.m("SUBTRACT", z1, z0), 0.001)))
    sc = b.mixf(t, s0, s1, label="width scale")
    b.new_frame("Vertex Colour", rows=6, color=(0.22, 0.15, 0.2))
    vc = b.new("ShaderNodeVertexColor", "Vertex colour Col", layer_name="Col")
    _, _, cb = b.sep(vc.outputs["Color"])
    va = vc.outputs["Alpha"]
    bb = srgb_byte(b, cb, "B byte")
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0")
    fm = b.evaluate(G["Face Map"], [("UV", "VECTOR", uv0.outputs["UV"])], [("Color", "RGBA"), ("Alpha", "FLOAT")],
                    "Face map (width mask)")
    fmb = b.sep(fm["Color"], "face map B")[2]
    fmask = b.mixf(G["Use Face Map Width"], 1.0, fmb, "face map width")
    b.new_frame("Offset", rows=9, color=(0.25, 0.15, 0.12), colw=260)
    corr = b.attr("gi_outline_correction", label="_OutlineCorrectionWidth (game 1.43)").outputs["Factor"]
    usr = b.attr("gi_outline_scale", label="addon outline width (1 = game)").outputs["Factor"]
    w = b.m("MULTIPLY", b.m("MULTIPLY", sc, G["Outline Width"]), b.m("MULTIPLY", corr, usr))
    w = b.m("MULTIPLY", b.m("MULTIPLY", w, va), b.m("MULTIPLY", fmask, 0.41425), label="view-space width (m)")
    k = b.mixf(b.m("LESS_THAN", G["Outline Offset Block B"], 0.5), 1.0, b.m("SUBTRACT", bb, 0.5), "push factor")
    push = b.m("MULTIPLY", b.m("MULTIPLY", G["Max Outline Z Offset"], 0.01), k, label="push (m)")
    cp = b.new("ShaderNodeVectorTransform", "Camera position (world)", vector_type="POINT", convert_from="CAMERA",
               convert_to="WORLD")
    b.put(cp.inputs["Vector"], (0.0, 0.0, 0.0))
    geo = b.new("ShaderNodeNewGeometry")
    ray = b.mixv(orth, b.v("NORMALIZE", b.v("SUBTRACT", geo.outputs["Position"], cp.outputs[0])), f,
                 label="view ray (ortho: camera forward)")
    off = b.v("ADD", b.v("SCALE", d2, scale=w), b.v("SCALE", ray, scale=push))
    vd = b.new("ShaderNodeVectorDisplacement", space="WORLD")
    b.put(vd.inputs["Vector"], off)
    b.put(vd.inputs["Midlevel"], 0.0)
    b.put(vd.inputs["Scale"], 1.0)
    b.link(vd.outputs[0], go.inputs["Displacement"])
    b.link(n, go.inputs["Normal"])
    finish(g, go, b)


def outline_color_group():
    g, gi, go, b = start("GI Outline Color")
    sock(g, "Main Tex", IN, C, (0.8, 0.8, 0.8))
    sock(g, "LightMap Alpha", IN, F, 0.0)
    sock(g, "Normal", IN, V)
    sock(g, "Hide Back Surface", IN, BO, False)
    for n_, t, d in OUTLINE:
        if n_ not in OUTLINE_HULL:
            sock(g, n_, IN, SOCK[t], d)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("Inputs", rows=3, color=(0.2, 0.2, 0.2))
    vc = b.new("ShaderNodeVertexColor", "Vertex colour Col", layer_name="Col")
    geo = b.new("ShaderNodeNewGeometry")
    n = G["Normal"]
    b.new_frame("Colour per ID", rows=9, color=(0.25, 0.2, 0.15), colw=260)
    P = {"Use Material %d" % k2: G["Use Material %d" % k2] for k2 in range(2, 6)}
    ids = material_id(b, G["LightMap Alpha"], P)
    idx = b.m("SUBTRACT", ids, 1.0, label="index 0..4")
    oc = b.index_switch("RGBA", idx, [b.v("MULTIPLY", G["Outline Color %d" % k2], G["Color %d" % k2])
                                      for k2 in range(1, 6)], "outline colour x _Color")
    it = b.index_switch("FLOAT", idx, [G["Outline Intensity %d" % k2] for k2 in range(1, 6)], "_OutLineIntensity")
    anyid = b.m("GREATER_THAN", b.m("ADD", b.m("ADD", G["Use Material 2"], G["Use Material 3"]),
                                    b.m("ADD", G["Use Material 4"], G["Use Material 5"])), 0.0)
    plain = b.mixc(G["Outline Vertex Color Passthrough"], G["Outline Color 1"], vc.outputs["Color"], "no IDs")
    base = b.mixc(anyid, plain, oc, "IDs on")
    inten = b.mixf(anyid, G["Outline Intensity 1"], it)
    col = b.mixc(inten, base, b.v("SCALE", G["Main Tex"], scale=0.2), "lerp to .2 albedo")
    b.new_frame("Deferred Pass", rows=7, color=(0.2, 0.22, 0.12), colw=260)
    inf = b.new("ShaderNodeLightInfo")
    ratio = light_attr(b, "gi_main_light_ratio", 0.3)
    tint = b.mixc(ratio, WHITE, inf.outputs["Color"], "lerp(1, light colour, ratio)")
    env = light_attr(b, "gi_env_intensity", 0.4)
    amb = b.attr("gi_ambient", "VIEW_LAYER")
    lit = b.v("ADD", b.v("MULTIPLY", col, tint), b.v("SCALE", b.v("MULTIPLY", col, amb.outputs["Color"]), scale=env))
    acc = b.new("ShaderNodeLightAccumulation")
    b.link(lit, acc.inputs["Diffuse Light"])
    b.put(acc.inputs["Diffuse Color"], WHITE)
    b.put(acc.inputs["Glossy Color"], WHITE)
    b.new_frame("Hide Back Surface", rows=6, color=(0.22, 0.15, 0.2), colw=260)
    nv = b.v("DOT_PRODUCT", n, geo.outputs["Incoming"], label="N.V (smoothed outline normal)")
    keep = b.switch("FLOAT", G["Hide Back Surface"], 1.0, b.m("GREATER_THAN", nv, -0.4), "Hide Back Surface")
    tr = b.new("ShaderNodeBsdfTransparent")
    mx = b.new("ShaderNodeMixShader")
    b.put(mx.inputs[0], keep)
    b.link(tr.outputs[0], mx.inputs[1])
    b.link(acc.outputs[0], mx.inputs[2])
    b.link(mx.outputs[0], go.inputs["Shader"])
    finish(g, go, b)


def outline_group():
    g, gi, go, b = start("GI Outline")
    sock(g, "Main Tex", IN, C, (0.8, 0.8, 0.8))
    sock(g, "LightMap Alpha", IN, F, 0.0)
    sock(g, "Face Map", IN, CL)
    sock(g, "Hide Back Surface", IN, BO, False)
    for n, t, d in OUTLINE:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Shader", OUT, S)
    sock(g, "Displacement", OUT, V)
    G = gi.outputs
    b.new_frame("Hull", rows=2, color=(0.15, 0.2, 0.25))
    hull = b.group("GI Outline Hull")
    wire(b, hull, G)
    b.new_frame("Colour", rows=2, color=(0.25, 0.2, 0.15))
    col = b.group("GI Outline Color")
    b.link(hull.outputs["Normal"], col.inputs["Normal"])
    wire(b, col, G)
    b.link(hull.outputs["Displacement"], go.inputs["Displacement"])
    b.link(col.outputs["Shader"], go.inputs["Shader"])
    finish(g, go, b)


def unlit_group():
    g, gi, go, b = start("GI Unlit")
    sock(g, "Color", IN, C, (0.8, 0.8, 0.8))
    sock(g, "Alpha", IN, F, 1.0)
    sock(g, "Transparent", IN, BO, False)
    pce = g.interface.new_panel("Custom emission (yours, added on top of the game's)", default_closed=True)
    sock(g, "Custom Emission", IN, BO, False, pce)
    sock(g, "Custom Emission Map", IN, C, (1.0, 1.0, 1.0), pce)
    sock(g, "Custom Emission Mask", IN, F, 1.0, pce, 0.0, 1.0)
    sock(g, "Custom Emission Color", IN, C, (1.0, 1.0, 1.0), pce)
    sock(g, "Custom Emission Strength", IN, F, 1.0, pce, 0.0, 100.0)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("Unlit part (pupils, effects, transparent bits): own colour + custom emission", rows=4,
                color=(0.15, 0.2, 0.25), colw=300)
    cem = b.v("SCALE", b.v("MULTIPLY", G["Custom Emission Map"], G["Custom Emission Color"]),
              scale=b.m("MULTIPLY", G["Custom Emission Strength"], G["Custom Emission Mask"]), label="custom emission")
    cem = b.switch("RGBA", G["Custom Emission"], (0.0, 0.0, 0.0, 1.0), cem, "Custom Emission")
    em = b.new("ShaderNodeEmission")
    b.link(b.v("ADD", G["Color"], cem), em.inputs["Color"])
    tr = b.new("ShaderNodeBsdfTransparent")
    mix = b.new("ShaderNodeMixShader")
    b.put(mix.inputs[0], b.switch("FLOAT", G["Transparent"], 1.0, G["Alpha"], "Transparent"))
    b.link(tr.outputs[0], mix.inputs[1])
    b.link(em.outputs[0], mix.inputs[2])
    b.link(mix.outputs[0], go.inputs["Shader"])
    finish(g, go, b)


for old in [n for n in bpy.data.node_groups if n.name in ("GI Params",)]:
    bpy.data.node_groups.remove(old)
unlit_group()
light_group()
surface_group()
diffuse_group()
face_group()
specular_group()
metal_group()
combine_group()
expression_layer_group()
expression_group()
see_through_group()
hair_shadow_group()
eye_iris_group()
eye_rings_group()
eye_finish_group()
eye_uber_group()
outline_hull_group()
outline_color_group()
outline_group()
character_group()
result = {g.name: len(g.nodes) for g in bpy.data.node_groups if g.name.startswith("GI ")}
