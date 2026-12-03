import bpy
import os

AGENT = globals()["AGENT"]
ROOT = MODEL_DIR
MATS = os.path.join(ROOT, "Materials")
SHARED = os.path.join(DATA, "shared")
TEX = texture_index(ROOT, SHARED)
NONCOLOR = ("_LightMapTex", "_BumpMap", "_FaceSdfMap", "_FaceMapTex", "_EyeMask")
SHADER_GROUP = "GI Character"

GLOBAL_MAP = {"Light Area": "_LightArea", "Shadow Ramp Width": "_ShadowRampWidth",
              "Use Vertex Ramp Width": "_UseVertexRampWidth", "Use Vertex Color AO": "_UseVertexColorAO",
              "Use LightMap AO": "_UseLightMapColorAO", "Use Cool Shadow": "_UseCoolShadowColorOrTex",
              "Use Material 2": "_UseMaterial2", "Use Material 3": "_UseMaterial3", "Use Material 4": "_UseMaterial4",
              "Use Material 5": "_UseMaterial5", "Main Tex Alpha Use": "_MainTexAlphaUse",
              "Main Tex Alpha Cutoff": "_MainTexAlphaCutoff", "Main Tex Transparent Alpha": "_TransparentAlpha",
              "Emission Scaler": "_EmissionScaler", "Emission Color": "_EmissionColor_MHY",
              "Spec In Shadow": "_SpecualrInShaow", "Hair Map Anti Alias": "_HairMapAntiAlias",
              "AO Shadow Warp Scale": "_AOShadowWarpScale", "Select Mat ID": "_SelectMatID",
              "MT Map Brightness": "_MTMapBrightness", "MT Map Tile Scale": "_MTMapTileScale",
              "MT Shininess": "_MTShininess", "MT Specular Scale": "_MTSpecularScale",
              "MT Sharp Layer Offset": "_MTSharpLayerOffset", "MT Sharp Layer Color": "_MTSharpLayerColor",
              "MT Map Dark Color": "_MTMapDarkColor", "MT Map Light Color": "_MTMapLightColor",
              "MT Shadow Multi Color": "_MTShadowMultiColor", "MT Specular Atten In Shadow": "_MTSpecularAttenInShadow",
              "MT Specular Offset": "_MTSpecularOffset", "MT Use Specular Ramp": "_MTUseSpecularRamp",
              "MT Specular Color": "_MTSpecularColor", "MT Specular AO": "_MTSpecularAO",
              "MT Specular Shadow Scale": "_MTSpecularShadowScale",
              "Face Map Softness": "_FaceMapSoftness", "Face Map Rotate Offset": "_FaceMapRotateOffset",
              "Face SDF Sharpness": "_FaceSdfShadowSharpness", "Face Shadow Offset": "_NewFaceShadowOffset",
              "Face Shadow Ramp Min": "_NewShadowRampMin", "Face Shadow Ramp Max": "_NewShadowRampMax",
              "Face Blush Strength": "_FaceBlushStrength", "Face Blush Color": "_FaceBlushColor"}
PER_MAP = {"Color": "_Color%s", "Shininess": "_Shininess%s", "Spec Multi": "_SpecMulti%s",
           "Spec Color": "_SpecularColor%s", "Spec Opacity": "_SpecOpacity%s", "Soft On": "_useShadowSoft%s",
           "Soft Range": "_shadowSoftRange%s", "First Shadow": "_FirstShadowMultColor%s",
           "Cool Shadow": "_CoolShadowMultColor%s"}
PER_MAP_N = {"Emission Scaler": "_EmissionScaler%d", "Emission Color": "_EmissionColor_MHY%d"}
EXP_MAP = (("Exp Atlas Rows", "_FacialExpAtlasRows"), ("Exp Shadow Threshold", "_FacialExpShadowThreshold"),
           ("Exp Shadow Softness", "_FacialExpShadowSoftness"), ("Exp Shadow Strength", "_FacialExpShadowStrength"))
for _l, _k in (("Exp", "_FacialExp"), ("Exp Add", "_FacialExpAddition")):
    EXP_MAP += (("%s Mirror" % _l, _k + "Mirror"),)
    for _s in ("Left", "Right"):
        EXP_MAP += (("%s %s Flip" % (_l, _s), "%s%sHoriFlip" % (_k, _s)),
                    ("%s %s Offset X" % (_l, _s), "%s%sOffsetX" % (_k, _s)),
                    ("%s %s Offset Y" % (_l, _s), "%s%sOffsetY" % (_k, _s)),
                    ("%s %s Angle" % (_l, _s), "%s%sRotateAngle" % (_k, _s)),
                    ("%s %s Speed" % (_l, _s), "%s%sRotateSpeed" % (_k, _s)))
EXP_SCALE = (("Exp", "_FacialExp"), ("Exp Add", "_FacialExpAddition"))


def image(name, noncolor):
    path = TEX.get(name)
    if not path:
        return None
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.name = "Non-Color" if noncolor else "sRGB"
    img.alpha_mode = "CHANNEL_PACKED"
    return img


def closure_box(t, img, label, x, y, interp="Linear", ext="EXTEND"):
    f = t.nodes.new("NodeFrame")
    f.label = "%s texture (sampled by the shader)" % label
    f.label_size = 18
    f.shrink = True
    f.use_custom_color = True
    f.color = (0.2, 0.22, 0.12)
    ci = t.nodes.new("NodeClosureInput")
    co = t.nodes.new("NodeClosureOutput")
    ci.pair_with_output(co)
    co.input_items.new("VECTOR", "UV")
    co.output_items.new("RGBA", "Color")
    co.output_items.new("FLOAT", "Alpha")
    n = t.nodes.new("ShaderNodeTexImage")
    n.label = label
    n.image = img
    n.interpolation = interp
    n.extension = ext
    for node, dx in ((ci, 0), (n, 180), (co, 500)):
        node.parent = f
        set_loc(node, x + dx, y)
    t.links.new(ci.outputs["UV"], n.inputs[0])
    t.links.new(n.outputs["Color"], co.inputs["Color"])
    t.links.new(n.outputs["Alpha"], co.inputs["Alpha"])
    return co.outputs[0]


def eye_inputs(g, fl, co):
    def c2(k, d=(0.0, 0.0)):
        v = co.get(k)
        return (v["r"], v["g"], 0.0) if v else (d[0], d[1], 0.0)

    def c4(k):
        v = co.get(k)
        return (v["r"], v["g"], v["b"], v["a"]) if v else (0.0, 0.0, 0.0, 0.0)

    def col(k, d=(1.0, 1.0, 1.0)):
        v = co.get(k)
        return lin(v) if v else (d[0], d[1], d[2], 1.0)

    vals = {"Eye Disc Center": c2("_EyeDiscCenter", (0.5, 0.5)), "Eye Disc Radius": fl.get("_EyeDiscRadius", 0.4),
            "Eye Disc Feather": fl.get("_EyeDiscFeather", 0.065), "Eye Parallax Scale": fl.get("_ParallaxScale", 0.2),
            "Eye Depth Power": fl.get("_DepthPower", 1.2), "Eye Iris Center": c2("_UV1IrisCenter", (0.5, 0.5)),
            "Eye Iris Scale": c2("_UV1IrisScale", (1.0, 1.0)), "Eye Mask Remap": c2("_EyeMaskRemap", (0.0, 1.0)),
            "Eye Shadow Tint": col("_EyeInShadowTintColor"),
            "Caustic Refracted": fl.get("_CausticUseRefractedUV", 1.0), "Caustic Center": c2("_CausticCenter", (0.5, 0.5)),
            "Caustic Color": col("_CausticColor", (0.0, 0.0, 0.0)),
            "Caustic Light Offset": c4("_CausticLightDirectionOffset")[:3],
            "Caustic Sharpness": fl.get("_CausticDirectionSharpness", 1.0),
            "Caustic Angle Response": fl.get("_CausticAngleResponse", 1.0),
            "Caustic Light Influence": fl.get("_CausticLightInfluence", 0.0) * fl.get("_CausticsSettings", 1.0),
            "Caustic Front Back": fl.get("_CausticFrontBackTransition", 0.1),
            "Caustic Back Light Min": fl.get("_CausticBackLightMin", 0.0), "Caustic Binary": fl.get("_CausticBinary", 0.0),
            "Caustic Threshold": fl.get("_CausticThreshold", 0.5),
            "Matcap Intensity": fl.get("_EyeMatcapIntensity", 0.0) * fl.get("_MatcapSettings", 1.0),
            "Matcap Blend": fl.get("_EyeMatcapBlendMode", 0.0),
            "Matcap Spherical Lerp": fl.get("_EyeMatcapSphericalNormalLerp", 0.0),
            "Matcap Invert UV": c2("_EyeMatcapInvertUV"), "Matcap Threshold": fl.get("_EyeMatcapBinaryThreshold", 0.5),
            "Matcap Smoothness": fl.get("_EyeMatcapBinarySmoothness", 0.5),
            "Matcap Use Binary": fl.get("_EyeMatcapUseBinary", 0.0), "Matcap Tint": col("_EyeMatcapTint"),
            "Highlight Color": col("_HighlightColor"), "Highlight Intensity": fl.get("_HighlightIntensity", 1.0),
            "Highlight Center": fl.get("_SDFCenterValue", 0.5), "Highlight Invert": fl.get("_InvertSDFMap", 0.0),
            "Highlight Use Ramp": fl.get("_UseHighlightRamp", 0.0),
            "Highlight Ramp Width": fl.get("_HighlightRampWidth", 1.0)}
    for k in (1, 2, 3):
        p = "_ParallaxLayer%d" % k
        ss = c4(p + "UVScrollAndScale")
        rot = c4(p + "UVRotation")
        sine = c4(p + "UVSineMotion")
        vals.update({"L%d On" % k: fl.get(p, 0.0) > 0.5, "L%d Tint" % k: col(p + "Tint"),
                     "L%d Intensity" % k: fl.get(p + "Intensity", 1.0), "L%d Blend" % k: fl.get(p + "BlendMode", 0.0),
                     "L%d Parallax" % k: fl.get(p + "ParallaxScale", 0.0), "L%d Scroll" % k: (ss[0], ss[1], 0.0),
                     "L%d Scale" % k: (ss[2] or 1.0, ss[3] or 1.0, 0.0), "L%d Pivot" % k: (rot[0], rot[1], 0.0),
                     "L%d Rot Speed" % k: rot[2] * rot[3], "L%d Rot Offset" % k: c4(p + "RotationOffset")[3],
                     "L%d Sine Dir" % k: (sine[0], sine[1], 0.0), "L%d Sine Speed" % k: sine[2],
                     "L%d Sine Amp" % k: sine[3], "L%d Use Ramp" % k: fl.get(p + "UseRamp", 0.0),
                     "L%d Ramp Strength" % k: fl.get(p + "RampStrength", 1.0),
                     "L%d Ramp Blend" % k: fl.get(p + "RampBlendMode", 0.0)})
    for n, v in vals.items():
        set_input(g, n, v)
    set_input(g, "Eye Uber", True)
    set_input(g, "Face", False)
    set_input(g, "Specular", False)
    set_input(g, "Metal", False)
    set_input(g, "Shadow Ramp", False)


def set_input(g, name, val):
    if name in g.inputs:
        g.inputs[name].default_value = val


def build_unlit(mat, tx, alpha=False, custom=None):
    t = mat.node_tree
    b = B(t, -1400, 500)
    b.rowh = 300
    b.new_frame("Textures", rows=3, color=(0.25, 0.2, 0.15), colw=320)
    img = image(tx["_MainTex"], False) if "_MainTex" in tx else None
    n = b.new("ShaderNodeTexImage", "_MainTex", image=img, interpolation="Linear") if img else None
    b.new_frame("GI Unlit (this part's own game shader is not rebuilt yet)" + (", texture alpha" if alpha else ""),
                rows=1, color=(0.15, 0.2, 0.25), colw=320)
    g = b.new("ShaderNodeGroup", "GI Unlit")
    g.node_tree = bpy.data.node_groups["GI Unlit"]
    g.width = 260
    if n:
        t.links.new(n.outputs["Color"], g.inputs["Color"])
        if alpha:
            t.links.new(n.outputs["Alpha"], g.inputs["Alpha"])
    g.inputs["Transparent"].default_value = bool(alpha and n)
    if alpha and n:
        mat.surface_render_method = "BLENDED"
    restore_custom(t, g, custom or {}, b)
    b.new_frame("Output", rows=1)
    out = b.new("ShaderNodeOutputMaterial")
    t.links.new(g.outputs["Shader"], out.inputs["Surface"])
    return {"mode": "transparent" if alpha else "unlit"}


def capture_custom(t):
    g = next((n for n in t.nodes if n.type == "GROUP" and n.node_tree and "Custom Emission Map" in n.inputs), None)
    keep = {}
    if not g:
        return keep
    for s in g.inputs:
        if not s.name.startswith("Custom Emission"):
            continue
        v = s.default_value
        val = tuple(v) if hasattr(v, "__len__") else v
        src = None
        if s.is_linked:
            fs = s.links[0].from_socket
            if fs.node.type == "TEX_IMAGE" and fs.node.image:
                src = (fs.node.image.name, fs.node.interpolation, fs.node.extension, fs.name)
        keep[s.name] = (val, src)
    return keep


def restore_custom(t, g, keep, b):
    if not keep:
        return
    b.new_frame("Custom emission (yours, kept on rebuild)", rows=1, color=(0.25, 0.15, 0.2), colw=320)
    made = {}
    for name, (val, src) in keep.items():
        if name not in g.inputs:
            continue
        s = g.inputs[name]
        try:
            s.default_value = val
        except (TypeError, ValueError):
            pass
        if src and src[0] in bpy.data.images:
            n = made.get(src[:3])
            if not n:
                n = b.new("ShaderNodeTexImage", "Custom emission texture", image=bpy.data.images[src[0]],
                          interpolation=src[1], extension=src[2])
                made[src[:3]] = n
            t.links.new(n.outputs[src[3]], s)


def build(mat, js):
    fl, co, tx = props(js)
    role = mat_role(js)
    sname = shader_name(js)
    mat.use_nodes = True
    t = mat.node_tree
    custom = capture_custom(t)
    t.nodes.clear()
    mat["gi_role"] = role
    mat["gi_shader"] = sname
    mat["gi_feat"] = ""
    if role in ("unlit", "pupil", "effect", "transparent"):
        return build_unlit(mat, tx, alpha=role == "transparent", custom=custom)
    b = B(t, -1400, 500)
    b.rowh = 300
    uv_expr = "FacialUVExpression" in sname and fl.get("_FacialUVExpressionEnable", 0) > 0.5
    b.new_frame("Textures" + (" (_MainTex on UV1: facial UV expression)" if uv_expr else ""), rows=3,
                color=(0.25, 0.2, 0.15), colw=320)
    imgs = {}
    for key, nc in (("_MainTex", False), ("_LightMapTex", True), ("_BumpMap", True), ("_EyeMask", True)):
        if key == "_EyeMask" and (fl.get("_UseEyeMask", 0) < 0.5 or role != "face"):
            continue
        if key in tx and (key != "_BumpMap" or fl.get("_UseBumpMap", 0) > 0.5 or fl.get("_UseHairAlphaMask", 0) > 0.5):
            img = image(tx[key], nc)
            if img:
                imgs[key] = b.new("ShaderNodeTexImage", key, image=img,
                                  interpolation="Cubic" if key == "_BumpMap" else "Linear")
    if uv_expr and "_MainTex" in imgs:
        uv1 = b.new("ShaderNodeUVMap", "UV1", uv_map="UV1")
        t.links.new(uv1.outputs["UV"], imgs["_MainTex"].inputs["Vector"])
    boxes = {}
    by = -650
    for key, sockname, nc, interp in (("_PackedShadowRampTex", "Ramp", False, "Linear"),
                                      ("_MTMap", "Metal Map", False, "Linear"),
                                      ("_MTSpecularRamp", "Spec Ramp", False, "Linear"),
                                      ("_FaceSdfMap", "Face SDF", True, "Linear"),
                                      ("_FaceMapTex", "Face SDF", True, "Linear"),
                                      ("_FacialExpAtlasTex", "Expression Atlas", False, "Linear")) + (
            (("_MainTex", "Eye Main", False, "Linear"), ("_ParallaxLayer1Tex", "Eye Layer 1", False, "Linear"),
             ("_ParallaxLayer2Tex", "Eye Layer 2", False, "Linear"), ("_ParallaxLayer3Tex", "Eye Layer 3", False, "Linear"), ("_EyeMaskWithMatcap", "Eye Mask Matcap", False, "Linear"),
             ("_SDFGradientMap", "Eye Highlight SDF", True, "Linear"),
             ("_PackedHighlightRampTex", "Eye Highlight Ramp", False, "Linear")) if role == "eye_uber" else ()):
        if key in tx and sockname not in boxes:
            img = image(tx[key], nc)
            if img:
                boxes[sockname] = closure_box(t, img, sockname, -1400, by, interp)
                by -= 380
    b.end_frame()
    b.next_x = max(b.next_x, -600)
    b.new_frame("GI Character (all game values are inputs on this node)", rows=1, color=(0.15, 0.2, 0.25), colw=320)
    g = b.new("ShaderNodeGroup", SHADER_GROUP)
    g.node_tree = bpy.data.node_groups[SHADER_GROUP]
    g.width = 300
    for sockname, key in GLOBAL_MAP.items():
        if key in fl:
            set_input(g, sockname, fl[key])
        elif key in co:
            set_input(g, sockname, lin(co[key]))
    for sockname, key in EXP_MAP:
        if key in fl:
            set_input(g, sockname, fl[key])
    for lay, pre in EXP_SCALE:
        for side in ("Left", "Right"):
            k = "%s%sScale" % (pre, side)
            if k in fl:
                set_input(g, "%s %s Scale" % (lay, side), (fl[k] * fl.get(k + "X", 1.0), fl[k] * fl.get(k + "Y", 1.0), 0.0))
    if "_SdfThresholdClamp" in co:
        set_input(g, "Face SDF Threshold Min", co["_SdfThresholdClamp"]["r"])
        set_input(g, "Face SDF Threshold Max", co["_SdfThresholdClamp"]["g"])
    for k in range(1, 6):
        suf = "" if k == 1 else str(k)
        for sockname, pat in PER_MAP.items():
            key = pat % suf
            if key in fl:
                set_input(g, "%s %d" % (sockname, k), fl[key])
            elif key in co:
                set_input(g, "%s %d" % (sockname, k), lin(co[key]))
        for sockname, pat in PER_MAP_N.items():
            key = pat % k
            if key in fl:
                set_input(g, "%s %d" % (sockname, k), fl[key])
            elif key in co:
                set_input(g, "%s %d" % (sockname, k), lin(co[key]))
    if "_MainTex" in imgs:
        t.links.new(imgs["_MainTex"].outputs["Color"], g.inputs["Main Tex"])
        t.links.new(imgs["_MainTex"].outputs["Alpha"], g.inputs["Main Alpha"])
    if "_LightMapTex" in imgs:
        t.links.new(imgs["_LightMapTex"].outputs["Color"], g.inputs["LightMap Color"])
        t.links.new(imgs["_LightMapTex"].outputs["Alpha"], g.inputs["LightMap Alpha"])
        smooth = b.new("ShaderNodeTexImage", "_LightMapTex (AO, cubic)", image=imgs["_LightMapTex"].image,
                       interpolation="Cubic")
        smooth.location = (imgs["_LightMapTex"].location.x, imgs["_LightMapTex"].location.y - 300)
        smooth.parent = imgs["_LightMapTex"].parent
        t.links.new(smooth.outputs["Color"], g.inputs["LightMap Smooth"])
    if "_BumpMap" in imgs:
        t.links.new(imgs["_BumpMap"].outputs["Color"], g.inputs["Normal Map"])
        set_input(g, "Bump Scale", fl.get("_BumpScale", 1.0))
        set_input(g, "Use Normal Map", fl.get("_UseBumpMap", 0) > 0.5)
    if "_EyeMask" in imgs:
        t.links.new(imgs["_EyeMask"].outputs["Color"], g.inputs["Eye Mask"])
        set_input(g, "Use Eye Mask", False)
    for sockname, out in boxes.items():
        t.links.new(out, g.inputs[sockname])
    is_face = role == "face"
    set_input(g, "Shadow Ramp", fl.get("_UseShadowRamp", 0) > 0.5 and "Ramp" in boxes)
    set_input(g, "Metal", fl.get("_MetalMaterial", 0) > 0.5 and "Metal Map" in boxes)
    set_input(g, "Specular", not is_face)
    set_input(g, "Face", is_face)
    set_input(g, "Self Shadow", not is_face)
    set_input(g, "New SDF", "_FaceSdfMap" in tx)
    set_input(g, "Emission", abs(fl.get("_MainTexAlphaUse", 0) - 2.0) < 0.1)
    set_input(g, "Expression", uv_expr and "Expression Atlas" in boxes)
    if uv_expr and "Expression Atlas" in boxes:
        mat["gi_feat"] = ",".join(sorted(set(mat.get("gi_feat", "").split(",")) - {""} | {"Expression"}))
        mat["gi_exp_atlas"] = TEX.get(tx["_FacialExpAtlasTex"], "")
    set_input(g, "Alpha Clip", abs(fl.get("_MainTexAlphaUse", 0) - 1.0) < 0.1)
    if role == "eye_uber":
        eye_inputs(g, fl, co)
        mat["gi_feat"] = "Eye Uber"
    set_input(g, "Hair Map", fl.get("_UseHairMap", 0) > 0.5 and "_BumpMap" in imgs)
    restore_custom(t, g, custom, b)
    b.new_frame("Output", rows=1)
    out = b.new("ShaderNodeOutputMaterial")
    t.links.new(g.outputs["Shader"], out.inputs["Surface"])
    if abs(fl.get("_MainTexAlphaUse", 0) - 1.0) < 0.1:
        mat.surface_render_method = "DITHERED"
    mat.use_backface_culling = fl.get("_CullMode", 0) == 2
    if "Character_Uber_Transparent" in sname:
        mat["gi_feat"] = "Alpha Blend"
        set_input(g, "Alpha Blend", True)
        mat.surface_render_method = "BLENDED"
        mat.use_transparency_overlap = True
    return {"mode": role, "textures": sorted(imgs), "closures": sorted(boxes)}


col = bpy.data.collections[AGENT]
report = {}
jsons = {}
for f in sorted(os.listdir(MATS)):
    if f.endswith(".json"):
        jsons[f[:-5]] = load_json(os.path.join(MATS, f))
for o in col.objects:
    if o.type != "MESH" or o.get("gi_eye_backing"):
        continue
    if "UV0" in o.data.uv_layers:
        o.data.uv_layers["UV0"].active_render = True
        o.data.uv_layers.active = o.data.uv_layers["UV0"]
    roles = set()
    for m in o.data.materials:
        if m and mat_base(m.name) in jsons:
            roles.add(mat_role(jsons[mat_base(m.name)]))
    o["gi_roles"] = ",".join(sorted(roles))
    o["gi_agent"] = AGENT
    names = [mat_base(m.name) for m in o.data.materials if m]
    base = o.name.split(".")[0]
    fx = [n in jsons and mat_role(jsons[n]) == "effect" for n in names]
    extra = base.startswith("SkillObj_") or base in ("EyeStar", "EffectMesh") or (
        names and all(n == "Avatar_Default_Mat" for n in names)) or (fx and all(fx))
    if extra:
        o["gi_extra"] = True
        o.hide_render = True
        o.hide_viewport = True
by_base = {o.name.split(".")[0]: o for o in col.objects if o.type == "MESH"}
expr_face = by_base.get("Face_Eye")
has_expr = expr_face is not None and any(
    m and "FacialUVExpression" in shader_name(jsons.get(mat_base(m.name), {})) for m in expr_face.data.materials)
plain = by_base.get("Face")
if plain is not None:
    mod = plain.modifiers.get("GI Face Behind")
    if has_expr:
        if mod is None:
            mod = plain.modifiers.new("GI Face Behind", "DISPLACE")
        mod.direction = "NORMAL"
        mod.mid_level = 0.0
        mod.strength = -0.0003
    elif mod is not None:
        plain.modifiers.remove(mod)
OUTLINE_CO = {"Outline Width Adjust Zs": "_OutlineWidthAdjustZs", "Outline Width Adjust Scales": "_OutlineWidthAdjustScales"}
OUTLINE_FL = {"Outline Width": "_OutlineWidth", "Max Outline Z Offset": "_MaxOutlineZOffset",
              "Outline Offset Block B": "_OutlineOffsetBlockBChannel",
              "Outline Vertex Color Passthrough": "_OutlineVertexColorPassthrough"}


def build_outline(m, js):
    fl, co, tx = props(js)
    role = mat_role(js)
    name = m.name + "_Outline"
    if role not in ("toon", "face") or fl.get("_OutlineWidth", 0.0) <= 0.0 or "Transparent" in shader_name(js):
        old = bpy.data.materials.get(name)
        if old and old.users == 0:
            bpy.data.materials.remove(old)
        if "gi_outline_mat" in m:
            del m["gi_outline_mat"]
        return None
    om = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    om.use_nodes = True
    om["gi_outline_of"] = m.name
    m["gi_outline_mat"] = om.name
    t = om.node_tree
    t.nodes.clear()
    b = B(t, -1100, 300)
    b.rowh = 300
    b.new_frame("Textures (outline pass: albedo for the .2 x albedo blend, lightmap A for the material ID)", rows=2,
                color=(0.25, 0.2, 0.15), colw=320)
    imgs = {}
    for key, nc in (("_MainTex", False), ("_LightMapTex", True)):
        if key in tx:
            img = image(tx[key], nc)
            if img:
                imgs[key] = b.new("ShaderNodeTexImage", key, image=img, interpolation="Linear")
    use_fm = "_FaceMapTex" in tx and role == "face"
    box = None
    if use_fm:
        img = image(tx["_FaceMapTex"], True)
        if img:
            box = closure_box(t, img, "Face Map", -1100, -400, "Linear")
    b.end_frame()
    b.new_frame("GI Outline (all game outline values are inputs on this node)", rows=1, color=(0.15, 0.2, 0.25),
                colw=320)
    g = b.new("ShaderNodeGroup", "GI Outline")
    g.node_tree = bpy.data.node_groups["GI Outline"]
    g.width = 300
    for s, k in OUTLINE_FL.items():
        if k in fl:
            set_input(g, s, fl[k])
    for s, k in OUTLINE_CO.items():
        if k in co:
            c = co[k]
            set_input(g, s, (c["r"], c["g"], c["b"]))
    for k in range(1, 6):
        suf = "" if k == 1 else str(k)
        if "_OutlineColor" + suf in co:
            set_input(g, "Outline Color %d" % k, lin(co["_OutlineColor" + suf]))
        if "_Color" + suf in co:
            set_input(g, "Color %d" % k, lin(co["_Color" + suf]))
        if "_OutLineIntensity" + suf in fl:
            set_input(g, "Outline Intensity %d" % k, fl["_OutLineIntensity" + suf])
        if k > 1 and "_UseMaterial%d" % k in fl:
            set_input(g, "Use Material %d" % k, fl["_UseMaterial%d" % k])
    set_input(g, "Use Face Map Width", 1.0 if box else 0.0)
    if "_MainTex" in imgs:
        t.links.new(imgs["_MainTex"].outputs["Color"], g.inputs["Main Tex"])
    if "_LightMapTex" in imgs:
        t.links.new(imgs["_LightMapTex"].outputs["Alpha"], g.inputs["LightMap Alpha"])
    if box:
        t.links.new(box, g.inputs["Face Map"])
    b.new_frame("Output", rows=1)
    out = b.new("ShaderNodeOutputMaterial")
    t.links.new(g.outputs["Shader"], out.inputs["Surface"])
    t.links.new(g.outputs["Displacement"], out.inputs["Displacement"])
    om.displacement_method = "DISPLACEMENT"
    om.use_backface_culling = True
    om.surface_render_method = "DITHERED"
    om.use_fake_user = True
    return om.name


done = set()
for o in col.objects:
    if o.type != "MESH" or o.get("gi_eye_backing"):
        continue
    for m in o.data.materials:
        if not m or m.name in done or m.get("gi_outline_of"):
            continue
        done.add(m.name)
        js = jsons.get(mat_base(m.name))
        report[m.name] = build(m, js) if js else "no json"
        if js and "GI Outline" in bpy.data.node_groups:
            build_outline(m, js)
result = report
