import bpy
import json
import numpy as np
import os
import re
from mathutils.bvhtree import BVHTree
from mathutils.geometry import intersect_point_line

AGENT = globals()["AGENT"]
ROOT = MODEL_DIR
MATS = os.path.join(ROOT, "Materials")
SHARED = os.path.join(DATA, "shared")
TEX = texture_index(ROOT, SHARED)
try:
    with open(os.path.join(SHARED, "texture_colorspace.json"), encoding="utf-8") as _fh:
        TEX_COLORSPACE = json.load(_fh)
except (OSError, ValueError):
    TEX_COLORSPACE = {}
NONCOLOR =("_LightMapTex", "_BumpMap", "_FaceSdfMap", "_FaceMapTex", "_EyeMask")
KIND = globals().get("KIND") or "other"

GLOBAL_MAP = {"Light Area": "_LightArea", "Shadow Ramp Width": "_ShadowRampWidth",
              "Use Vertex Ramp Width": "_UseVertexRampWidth", "Use Vertex Color AO": "_UseVertexColorAO",
              "Use LightMap AO": "_UseLightMapColorAO", "Use Cool Shadow": "_UseCoolShadowColorOrTex",
              "Use Material 2": "_UseMaterial2", "Use Material 3": "_UseMaterial3", "Use Material 4": "_UseMaterial4",
              "Use Material 5": "_UseMaterial5", "Main Tex Alpha Use": "_MainTexAlphaUse",
              "Main Tex Alpha Cutoff": "_MainTexAlphaCutoff", "Main Tex Transparent Alpha": "_TransparentAlpha",
              "Emission Scaler": "_EmissionScaler", "Emission Color": "_EmissionColor_MHY",
              "Spec In Shadow": "_SpecualrInShaow", "Hair Map Anti Alias": "_HairMapAntiAlias",
              "Use Shadow Transition": "_UseShadowTransition",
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
              "Face Blush Strength": "_FaceBlushStrength", "Face Blush Color": "_FaceBlushColor",
              "Leather Specular Color": "_LeatherSpecularColor", "Leather Specular Shift": "_LeatherSpecularShift",
              "Leather Specular Range": "_LeatherSpecularRange", "Leather Specular Sharpe": "_LeatherSpecularSharpe",
              "Leather Specular Scale": "_LeatherSpecularScale", "Leather Detail Color": "_LeatherSpecularDetailColor",
              "Leather Detail Range": "_LeatherSpecularDetailRange", "Leather Detail Sharpe": "_LeatherSpecularDetailSharpe",
              "Leather Detail Scale": "_LeatherSpecularDetailScale", "Leather Laser Scale": "_LeatherLaserScale",
              "Leather Laser Tiling": "_LeatherLaserTiling", "Leather Laser Offset": "_LeatherLaserOffset",
              "Leather Reflect Scale": "_LeatherReflectScale", "Leather Reflect Offset": "_LeatherReflectOffset"}
PER_MAP = {"Color": "_Color%s", "Shininess": "_Shininess%s", "Spec Multi": "_SpecMulti%s",
           "Spec Color": "_SpecularColor%s", "Spec Opacity": "_SpecOpacity%s", "Soft On": "_useShadowSoft%s",
           "Soft Range": "_shadowSoftRange%s", "First Shadow": "_FirstShadowMultColor%s",
           "Cool Shadow": "_CoolShadowMultColor%s", "Transition Range": "_ShadowTransitionRange%s",
           "Transition Softness": "_ShadowTransitionSoftness%s"}
PER_MAP_N = {"Emission Scaler": "_EmissionScaler%d", "Emission Color": "_EmissionColor_MHY%d"}
SIMPLE_TOON = {"Light Area": 0.5, "Use Shadow Transition": 1.0, "Use Vertex Color AO": 0.0, "Use LightMap AO": 1.0,
               "Transition Range 1": 0.015, "Transition Softness 1": 0.44}
SIMPLE_TOON.update({"%s %d" % (s, k): v for k in range(2, 6) for s, v in (("Transition Range", 0.01), ("Transition Softness", 0.5))})


def simple_toon(fl, co):
    return "_FirstShadowMultColor" in co and "_Scale" in fl and "_LightArea" not in fl and "_OutlineWidth" not in fl


def skin_outline(fl, co):
    if "_SkinTintColorOutlineLerp" not in fl or "_SkinTintColor" not in co or "_SkinTintSecondColor" not in co:
        return None
    col = bpy.data.collections.get(AGENT)
    tone = tone_by_id(col.get(TONE_KEY)) if col is not None and col.get(TONE_KEY) else None
    if tone:
        v = tone_values(tone)
        return tone_outline(v["Skin Tint Color"], v["Skin Tint Second Color"], fl["_SkinTintColorOutlineLerp"])
    return tone_outline(lin(co["_SkinTintColor"]), lin(co["_SkinTintSecondColor"]), fl["_SkinTintColorOutlineLerp"])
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
    want = TEX_COLORSPACE.get(name) or ("Non-Color" if noncolor else "sRGB")
    img = bpy.data.images.load(path, check_existing=True)
    if img.get("gi_cs", want) != want:
        img = next((i for i in bpy.data.images if i.filepath == img.filepath and i.get("gi_cs") == want), None) \
            or bpy.data.images.load(path, check_existing=False)
    img["gi_cs"] = want
    img.colorspace_settings.name = want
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


WEAPON_TEX = (("_EmissionADDWarpR", "Warp", "REPEAT", "Linear"), ("_WeaponPatternTex", "Pattern", "REPEAT", "Linear"),
              ("_WeaponDissolveTex", "Dissolve", "EXTEND", "Closest"), ("_ScanPatternTex", "Scan", "REPEAT", "Linear"),
              ("_Emission_ADD_Noise", "Noise", "REPEAT", "Linear"), ("_EmissionColorTex", "Color", "REPEAT", "Linear"))


def weapon_box(t, tx, x, y):
    found = [(key, out, ext, image(tx[key], True), ip) for key, out, ext, ip in WEAPON_TEX if key in tx]
    found = [f for f in found if f[3]]
    if not found:
        return None, set()
    f = t.nodes.new("NodeFrame")
    f.label = "Weapon textures (sampled by the shader)"
    f.label_size = 18
    f.shrink = True
    f.use_custom_color = True
    f.color = (0.2, 0.22, 0.12)
    ci = t.nodes.new("NodeClosureInput")
    co = t.nodes.new("NodeClosureOutput")
    ci.pair_with_output(co)
    for key, out, ext, ip in WEAPON_TEX:
        co.input_items.new("VECTOR", out + " UV")
    for key, out, ext, ip in WEAPON_TEX:
        co.output_items.new("RGBA", out)
    ci.parent = co.parent = f
    set_loc(ci, x, y)
    set_loc(co, x + 500, y)
    for i, (key, out, ext, img, ip) in enumerate(found):
        n = t.nodes.new("ShaderNodeTexImage")
        n.label = out
        n.image = img
        n.interpolation = ip
        n.extension = ext
        n.parent = f
        set_loc(n, x + 180, y - i * 300)
        t.links.new(ci.outputs[out + " UV"], n.inputs[0])
        t.links.new(n.outputs["Color"], co.inputs[out])
    fill_white(co, [o for k, o, e, i in WEAPON_TEX if o in ("Pattern", "Warp", "Noise", "Color") and o not in {f[1] for f in found}])
    return co.outputs[0], {f[1] for f in found}


def fill_white(co, names):
    for nm in names:
        s = co.inputs.get(nm)
        if s is not None and not s.is_linked and hasattr(s, "default_value"):
            s.default_value = 1.0 if s.type == "VALUE" else (1.0, 1.0, 1.0, 1.0)


def tex_st(js, key):
    te = (normalize(js).get("m_SavedProperties") or {}).get("m_TexEnvs") or {}
    v = te.get(key) or {}
    s = v.get("m_Scale") or {"X": 1.0, "Y": 1.0}
    o = v.get("m_Offset") or {"X": 0.0, "Y": 0.0}
    return (s["X"], s["Y"], 0.0), (o["X"], o["Y"], 0.0)


def main_st_map(t, b, js, nodes):
    st = tex_st(js, "_MainTex")
    if st == ((1.0, 1.0, 0.0), (0.0, 0.0, 0.0)) or not nodes:
        return None
    uvn = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0")
    mp = b.new("ShaderNodeMapping", "_MainTex_ST (game UV tiling)")
    mp.inputs["Scale"].default_value = st[0]
    mp.inputs["Location"].default_value = st[1]
    t.links.new(uvn.outputs["UV"], mp.inputs["Vector"])
    for n in nodes:
        t.links.new(mp.outputs["Vector"], n.inputs["Vector"])
    return mp


def weapon_inputs(t, g, b, js, fl, co, tx, by):
    box, have = weapon_box(t, tx, -1400, by)
    if box is not None:
        link_in(t, box, g, "Weapon Maps")
    mask = False
    if "_EmissionADDMaskR" in tx:
        img = image(tx["_EmissionADDMaskR"], True)
        if img:
            mn = b.new("ShaderNodeTexImage", "_EmissionADDMaskR", image=img, interpolation="Linear")
            link_in(t, mn.outputs["Color"], g, "Weapon Mask")
            mask = True
            mst = tex_st(js, "_EmissionADDMaskR")
            if mst != ((1.0, 1.0, 0.0), (0.0, 0.0, 0.0)):
                mp = b.new("ShaderNodeMapping", "_EmissionADDMaskR_ST")
                mp.inputs["Scale"].default_value = mst[0]
                mp.inputs["Location"].default_value = mst[1]
                t.links.new(b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"], mp.inputs["Vector"])
                t.links.new(mp.outputs["Vector"], mn.inputs["Vector"])
    from_alpha = fl.get("_UseMainTexAlphaEmission", 0) > 0.5
    ws, wo = tex_st(js, "_EmissionADDWarpR")
    pscale, poff = tex_st(js, "_WeaponPatternTex")

    def c(k, d=(0.0, 0.0, 0.0, 1.0)):
        return lin(co[k]) if k in co else d
    vals = {"Weapon Mask From Main Alpha": from_alpha, "Emission ADD Color": c("_Emission_ADD_Color"),
            "Emission ADD Scale": fl.get("_Emission_ADD_Scale", 0.0),
            "Emission ADD Warp Soft": fl.get("_EmissionADDWarpSoft", 1.0), "Emission ADD Warp Scale": ws,
            "Emission ADD Warp Offset": wo,
            "Emission ADD Speed": (fl.get("_Emission_ADD_USpeed", 0.0), fl.get("_Emission_ADD_VSpeed", 0.0), 0.0),
            "Weapon Pattern Color": c("_WeaponPatternColor", (1.0, 1.0, 1.0, 1.0)), "Weapon Pattern Scale": pscale,
            "Weapon Pattern Offset": poff, "Pattern Speed": fl.get("_Pattern_Speed", 0.0),
            "Weapon Dissolve Value": fl.get("_WeaponDissolveValue", 1.0),
            "Dissolve Direction": fl.get("_DissolveDirection_Toggle", 0) > 0.5,
            "Skill Emission Color": c("_SkillEmisssionColor"), "Skill Emission Power": fl.get("_SkillEmisssionPower", 1.0),
            "Skill Emission Scaler": fl.get("_SkillEmissionScaler", 0.0)}
    sname = shader_name(js)
    declared = set(_shader_props().get(sname) or ())
    wd = wd_family(sname)
    ns, no = tex_st(js, "_Emission_ADD_Noise")
    cs, cof = tex_st(js, "_EmissionColorTex")
    vals.update({"Emission ADD Noise Scale": ns, "Emission ADD Noise Offset": no,
                 "Emission ADD Noise Speed": (fl.get("_Emission_Noise_Uspeed", 0.0), fl.get("_Emission_Noise_Vspeed", 0.0), 0.0),
                 "Emission ADD Noise Strength": fl.get("_EmissionNoiseScale", 0.0),
                 "Emission ADD Tex Color": fl.get("_USE_TexColor", 0) > 0.5, "Emission ADD Color Scale": cs,
                 "Emission ADD Color Offset": cof, "Emission ADD Color Strength": fl.get("_EmissionColorScale", 0.0)})
    ss, so = tex_st(js, "_ScanPatternTex")
    vals.update({"Scan Scale": ss, "Scan Offset": so, "Scan Speed": fl.get("_ScanSpeed", 0.0),
                 "Scan Flip": fl.get("_ScanDirection_Switch", 0) > 0.5, "Scan Color": c("_ScanColor", (1.0, 1.0, 1.0, 1.0)),
                 "Scan Color Scaler": fl.get("_ScanColorScaler", 1.0), "Weapon Dissolve Clip": wd and "Dissolve" in have})
    for k, v in vals.items():
        set_input(g, k, v)
    skill = c("_SkillEmisssionColor")
    emis_always = "_EmissionADDWarpR" in declared and "_UseCharacterWeaponEmission" not in declared
    set_input(g, "Weapon Emission", ((fl.get("_UseCharacterWeaponEmission", 0) > 0.5 and "Warp" in have) or emis_always)
              and (mask or from_alpha))
    set_input(g, "Weapon Effects", (fl.get("_UseCharacterWeaponEffects", 0) > 0.5 and {"Pattern", "Dissolve"} <= have)
              or (wd and "Dissolve" in have))
    skill_on = fl.get("_UseSkillEmisssion", 0) > 0.5 if "_UseSkillEmisssion" in declared else wd
    set_input(g, "Skill Emission", skill_on and max(skill[:3]) > 0.0)
    set_input(g, "Weapon Scan", wd and "Scan" in have and fl.get("_ScanColorScaler", 1.0) != 0.0)
    if wd:
        set_input(g, "AO Remap", 0.0)
        set_input(g, "Spec In Shadow", fl.get("_SpecualrInShaow", 0.0))


def multi_box(t, label, ins, outs, texs, x, y):
    f = t.nodes.new("NodeFrame")
    f.label = "%s (sampled by the shader)" % label
    f.label_size = 18
    f.shrink = True
    f.use_custom_color = True
    f.color = (0.2, 0.22, 0.12)
    ci = t.nodes.new("NodeClosureInput")
    co = t.nodes.new("NodeClosureOutput")
    ci.pair_with_output(co)
    for n in ins:
        co.input_items.new("VECTOR", n)
    for n, typ in outs:
        co.output_items.new(typ, n)
    ci.parent = co.parent = f
    set_loc(ci, x, y)
    set_loc(co, x + 500, y)
    for i, (img, uv_in, links, ip, ext) in enumerate(texs):
        n = t.nodes.new("ShaderNodeTexImage")
        n.label = img.name[:22]
        n.image = img
        n.interpolation = ip
        n.extension = ext
        n.parent = f
        set_loc(n, x + 180, y - i * 300)
        t.links.new(ci.outputs[uv_in], n.inputs[0])
        for src, dst in links:
            t.links.new(n.outputs[src], co.inputs[dst])
    return co.outputs[0]


def music_inputs(t, g, b, fl, co, tx, by):
    need = ("_MusicMaskTex", "_MusicNoiseTex", "_MainTex", "_LightMapTex")
    if not all(k in tx for k in need):
        return False
    mask, noise, main, lm = (image(tx[need[0]], True), image(tx[need[1]], True), image(tx[need[2]], False),
                             image(tx[need[3]], True))
    if not all((mask, noise, main, lm)):
        return False
    box = multi_box(t, "Main Box", ["UV"], [("Main", "RGBA"), ("Alpha", "FLOAT"), ("LightMap", "RGBA"),
                                            ("LightMap Alpha", "FLOAT")],
                    [(main, "UV", [("Color", "Main"), ("Alpha", "Alpha")], "Linear", "REPEAT"),
                     (lm, "UV", [("Color", "LightMap"), ("Alpha", "LightMap Alpha")], "Linear", "REPEAT")], -2000, by)
    link_in(t, box, g, "Main Box")
    nbox = multi_box(t, "Music Maps", ["Noise UV"], [("Noise", "RGBA")],
                     [(noise, "Noise UV", [("Color", "Noise")], "Closest", "REPEAT")], -2000, by - 700)
    link_in(t, nbox, g, "Music Maps")
    mn = b.new("ShaderNodeTexImage", "_MusicMaskTex", image=mask, interpolation="Closest")
    link_in(t, mn.outputs["Color"], g, "Music Mask")
    rc = co.get("_RotationsCenters", {"r": 0.5, "g": 0.5})
    vals = {"Music Color": lin(co["_MusicColor"]) if "_MusicColor" in co else (1.0, 1.0, 1.0, 1.0),
            "Music Intensity": fl.get("_MusicIntensity", 1.0), "Music Speed": fl.get("_MusicSpeeds", 0.0),
            "Music Height": fl.get("_MusicHeight", 0.0), "Rotation Center": (rc["r"], rc["g"], 0.0),
            "Rotation Speed": fl.get("_RotationsSpeeds", 0.0), "Weapon Music": True}
    for k, v in vals.items():
        set_input(g, k, v)
    return True


def maps_box(t, label, spec, tx, x, y, default=(1.0, 1.0, 1.0, 1.0)):
    texs, have = [], set()
    for key, uv_in, out, ip, ext, nc in spec:
        img = image(tx[key], nc) if key in tx else None
        if img:
            texs.append((img, uv_in, [("Color", out)], ip, ext))
            have.add(out)
    box = multi_box(t, label, [s[1] for s in spec], [(s[2], "RGBA") for s in spec], texs, x, y)
    for key, uv_in, out, ip, ext, nc in spec:
        s = box.node.inputs.get(out)
        if out not in have and s is not None:
            s.default_value = default
    return box, have


def vec2(co, key, d=(0.0, 0.0)):
    v = co.get(key)
    return (v["r"], v["g"], 0.0) if v else (d[0], d[1], 0.0)


FIRE_TEX = (("_BaseMaskTex", "Mask UV", "Mask", "Linear", "REPEAT", True),
            ("_Eff_DetailTex", "Detail UV", "Detail", "Linear", "REPEAT", False),
            ("_DetailNoiseTex", "Detail Noise UV", "Detail Noise", "Linear", "REPEAT", True),
            ("_NoiseTex", "Noise UV", "Noise", "Linear", "REPEAT", True),
            ("_DiffuseRampTex", "Ramp UV", "Ramp", "Linear", "EXTEND", False))


def fire_inputs(t, g, b, js, fl, co, tx, by):
    if "Fire Maps" not in g.inputs:
        return False
    box, have = maps_box(t, "Fire Maps", FIRE_TEX, tx, -2000, by - 1400)
    link_in(t, box, g, "Fire Maps")

    def c(k, d=(0.0, 0.0, 0.0, 1.0)):
        return lin(co[k]) if k in co else d
    ms, mo = tex_st(js, "_BaseMaskTex")
    ns, no = tex_st(js, "_NoiseTex")
    dns, dno = tex_st(js, "_DetailNoiseTex")
    ds, do = tex_st(js, "_Eff_DetailTex")
    vals = {"Fire Intensity": fl.get("_EffIntensity", 1.0), "Fire Color": c("_EffColor", (1.0, 1.0, 1.0, 1.0)),
            "Fire Alpha Color": c("_EmissionlColor", (1.0, 1.0, 1.0, 1.0)), "Fire Ramp Speed": vec2(co, "_RampUV"),
            "Fire Noise Scale": ns, "Fire Noise Offset": no, "Fire Noise Speed": vec2(co, "_NoiseUV"),
            "Fire Noise Bright": fl.get("_NoiseBright", 0.15), "Fire Detail Noise Scale": dns, "Fire Detail Noise Offset": dno,
            "Fire Detail Noise Speed": vec2(co, "_DetailNoiseUV"), "Fire Detail Noise Bright": fl.get("_DetailNoiseBright", 0.15),
            "Fire Mask Scale": ms, "Fire Mask Offset": mo, "Fire Detail Color": c("_Eff_DetailColor", (1.0, 1.0, 1.0, 1.0)),
            "Fire Detail Scale": ds, "Fire Detail Offset": do, "Fire Detail Speed": vec2(co, "_Eff_DetailTex_UV"),
            "Weapon Fire": fl.get("_EffIntensity", 1.0) != 0.0}
    for k, v in vals.items():
        set_input(g, k, v)
    return True


def st4(co, key, d=(1.0, 1.0, 0.0, 0.0)):
    v = co.get(key)
    v = (v["r"], v["g"], v["b"], v["a"]) if v else d
    return (v[0], v[1], 0.0), (v[2], v[3], 0.0)


def star_inputs(t, g, b, js, fl, co, tx, by):
    if "Star Maps" not in g.inputs:
        return False
    box, have = maps_box(t, "Star Maps", (("_StarMap", "Star UV", "Star", "Linear", "REPEAT", True),
                                          ("_ADDEmissionMask", "Star Mask UV", "Star Mask", "Linear", "REPEAT", True)),
                         tx, -2000, by - 1400)
    link_in(t, box, g, "Star Maps")
    ss, so = tex_st(js, "_StarMap")
    ms, mo = tex_st(js, "_ADDEmissionMask")
    vals = {"Star Color": lin(co["_StarColor"]) if "_StarColor" in co else (1.0, 1.0, 1.0, 1.0),
            "Star Scale": fl.get("_StarScale", 1.0), "Star Map Scale": ss, "Star Map Offset": so,
            "Star Map Speed": (fl.get("_StarMap_Uspeed", 0.0), fl.get("_StarMap_Vspeed", 0.0), 0.0),
            "Star Mask Scale": ms, "Star Mask Offset": mo, "Weapon Star": fl.get("_StarScale", 1.0) != 0.0}
    for k, v in vals.items():
        set_input(g, k, v)
    return True


def mosaic_inputs(t, g, b, js, fl, co, tx, by):
    if "Mosaic Maps" not in g.inputs:
        return False
    box, have = maps_box(t, "Mosaic Maps", (("_MosaicEffectTex", "Mosaic UV", "Mosaic", "Linear", "REPEAT", True),), tx, -2000,
                         by - 1400)
    link_in(t, box, g, "Mosaic Maps")

    def c(k):
        return lin(co[k]) if k in co else (0.0, 0.0, 0.0, 1.0)
    vals = {"Mosaic Color Top": c("_MosaicColorTop"), "Mosaic Color Down": c("_MosaicColorDown"),
            "Line Color Top": c("_LineColorTop"), "Line Color Down": c("_LineColorDown"),
            "Mosaic Color Height": fl.get("_MosaicColorHeight", 0.0), "Mosaic Color Range": fl.get("_MosaicColorRange", 0.1),
            "Mosaic Local UV": fl.get("_UseLocalUV", 0.0), "Mosaic Tiling": fl.get("_Mosaictiling", 0.0),
            "Mosaic Offset Speed": vec2(co, "_MosaicOffset"), "Mosaic Speed": fl.get("_MosaicSpeed", 0.0),
            "Mosaic Columns": fl.get("_Columnsandrow", 0.0), "Mosaic Line Scale": fl.get("_LineScale", 0.0),
            "Mosaic Scale": fl.get("_MosaicScale", 0.0),
            "Weapon Mosaic": fl.get("_LineScale", 0.0) != 0.0 or fl.get("_MosaicScale", 0.0) != 0.0}
    for k, v in vals.items():
        set_input(g, k, v)
    return True


def parallax_inputs(t, g, b, js, fl, co, tx, by):
    if "Parallax Maps" not in g.inputs or "_MainTex" not in tx:
        return False
    main = image(tx["_MainTex"], False)
    lm = image(tx["_LightMapTex"], True) if "_LightMapTex" in tx else None
    if not main:
        return False
    texs = [(main, "UV", [("Color", "Main"), ("Alpha", "Alpha")], "Linear", "REPEAT")]
    if lm:
        texs.append((lm, "UV", [("Color", "LightMap"), ("Alpha", "LightMap Alpha")], "Linear", "REPEAT"))
    box = multi_box(t, "Main Box", ["UV"], [("Main", "RGBA"), ("Alpha", "FLOAT"), ("LightMap", "RGBA"), ("LightMap Alpha", "FLOAT")],
                    texs, -2000, by - 1400)
    if not lm:
        box.node.inputs["LightMap"].default_value = (0.5, 0.5, 0.5, 1.0)
    link_in(t, box, g, "Main Box")
    pbox, have = maps_box(t, "Parallax Maps", (("_ParallaxMaskTex", "Parallax Mask UV", "Parallax Mask", "Linear", "REPEAT", True),),
                          tx, -2000, by - 2100, default=(0.0, 0.0, 0.0, 1.0))
    link_in(t, pbox, g, "Parallax Maps")
    pc = co.get("_ParallaxMaskColor", {"r": 1.0, "g": 1.0, "b": 1.0, "a": 1.0})
    vals = {"Parallax Intensity": fl.get("_ParallaxIntensity", 0.0), "Parallax Mask": fl.get("_UseParallaxMask", 0) > 0.5,
            "Parallax Mask Intensity": fl.get("_ParallaxMaskIntensity", 0.0), "Parallax Mask Color": lin(pc),
            "Parallax Mask Alpha": pc.get("a", 1.0), "Weapon Parallax": True}
    for k, v in vals.items():
        set_input(g, k, v)
    return True


LAMP_KEYS = (("Color", "_CharacterEmissionTwoColorTex", "_CharacterEmissionTwoColor%s", "Tex"),
             ("Mask", "_CharacterEmissionTwoColorMask", "_CharacterEmissionTwoColorMask%s", ""),
             ("Noise", "_CharacterFireLightNoiseTex", "_CharacterFireLightNoise%s", "Tex"),
             ("Base", "_CharacterFireLightBaseTex", "_CharacterFireLightBase%s", "Tex"),
             ("Mask Noise", "_CharacterFireLightMaskNoiseTex", "_CharacterFireLightMaskNoise%s", "Tex"),
             ("Dir", "_CharacterFireLightDirMaskTex", "_CharacterFireLightDirMask%s", "Tex"),
             ("Matcap", "_CharacterFireLightMatcap", "_CharacterFireLightMatcap%s", ""))


def lamp_inputs(t, g, b, js, fl, co, tx, by):
    if "Lamp Maps" not in g.inputs:
        return False
    texs, have = [], set()
    for name, key, pat, tx_ in LAMP_KEYS:
        img = image(tx[key], True) if key in tx else None
        if img:
            ext = "EXTEND" if name == "Matcap" or "Clamp" in img.name else "REPEAT"
            texs.append((img, name + " UV", [("Color", name), ("Alpha", name + " Alpha")], "Linear", ext))
            have.add(name)
    outs = []
    for name, key, pat, tx_ in LAMP_KEYS:
        outs += [(name, "RGBA"), (name + " Alpha", "FLOAT")]
    box = multi_box(t, "Lamp Maps", [k[0] + " UV" for k in LAMP_KEYS], outs, texs, -2000, by - 1400)
    for name, key, pat, tx_ in LAMP_KEYS:
        if name not in have:
            fill_white(box.node, [name, name + " Alpha"])
    link_in(t, box, g, "Lamp Maps")

    def c(k, d=(1.0, 1.0, 1.0, 1.0)):
        return lin(co[k]) if k in co else d
    vals = {"Lamp Two Color": fl.get("_EnableCharacterEmissionTwoColor", 0) > 0.5,
            "Lamp Fire Light": fl.get("_EnableCharacterFireLight", 0) > 0.5,
            "Lamp Color Light": c("_CharacterEmissionColorLight"), "Lamp Color Dark": c("_CharacterEmissionColorDark", (0.0, 0.0, 0.0, 1.0)),
            "Lamp Gradient Offset": fl.get("_CharacterEmissionTwoColorTexGradientOffset", 0.0),
            "Lamp Gradient Softness": fl.get("_CharacterEmissionTwoColorTexGradientSoftness", 1.0),
            "Lamp Mask Brightness": fl.get("_CharacterEmissionTwoColorMaskBrightne", 1.0),
            "Lamp Noise Strength": fl.get("_CharacterFireLightNoiseScale", 0.0),
            "Lamp Noise Bias": fl.get("_CharacterFireLightNoiseOffset", 0.0),
            "Lamp Base Light": c("_CharacterFireLightBaseLerpColorLight"),
            "Lamp Base Dark": c("_CharacterFireLightBaseLerpColorDark", (0.0, 0.0, 0.0, 1.0)),
            "Lamp Side Range": fl.get("_CharacterFireLightSideMaskRange", 0.5), "Lamp Side Fade": fl.get("_CharacterFireLightSideMaskFade", 0.5),
            "Lamp Side Noise Strength": fl.get("_CharacterFireLightSideMaskNoiseScale", 0.5),
            "Lamp Side Noise Bias": fl.get("_CharacterFireLightSideMaskNoiseOffset", 0.5),
            "Lamp Dir Range": fl.get("_CharacterFireLightDirMaskRange", 0.5), "Lamp Dir Fade": fl.get("_CharacterFireLightDirMaskFade", 0.5),
            "Lamp Dir Noise Strength": fl.get("_CharacterFireLightDirMaskNoiseScale", 0.5),
            "Lamp Dir Noise Bias": fl.get("_CharacterFireLightDirMaskNoiseOffset", 0.5),
            "Lamp Matcap Size": fl.get("_CharacterFireLightMatcapSize", 1.0),
            "Lamp Matcap Light": c("_CharacterFireLightMatcapLerpColorLight"),
            "Lamp Matcap Dark": c("_CharacterFireLightMatcapLerpColorDark", (0.0, 0.0, 0.0, 1.0))}
    for name, key, pat, tx_ in LAMP_KEYS:
        tp = pat % "Tex" if name in ("Color", "Base") else pat % ""
        if name != "Matcap":
            vals["Lamp %s UV1" % name] = fl.get(tp + "UVSwitch", 0) > 0.5
            vals["Lamp %s Scale" % name], vals["Lamp %s Offset" % name] = st4(co, pat % (tx_ + "ST"))
        cp = pat % "Tex" if name in ("Color", "Base", "Dir") else pat % ""
        vals["Lamp %s Channel" % name] = int(fl.get(cp + "ChannelSwitch", 0))
        if name in ("Noise", "Base", "Mask Noise"):
            vals["Lamp %s Speed" % name] = (fl.get(tp + "_Uspeed", 0.0), fl.get(tp + "_Vspeed", 0.0), 0.0)
    for tog, key in (("Lamp Noise", "_CharacterFireLightNoiseToggle"), ("Lamp Base", "_CharacterFireLightBaseTexToggle"),
                     ("Lamp Side Mask", "_CharacterFireLightSideMaskToggle"), ("Lamp Dir Mask", "_CharacterFireLightDirMaskToggle"),
                     ("Lamp Mask Noise", "_CharacterFireLightMaskNoiseToggle"), ("Lamp Matcap", "_CharacterFireLightMatcapToggle")):
        vals[tog] = fl.get(key, 0) > 0.5
    vals["Weapon Lamp"] = vals["Lamp Two Color"] or vals["Lamp Fire Light"]
    for k, v in vals.items():
        set_input(g, k, v)
    return vals["Weapon Lamp"]


WEAPON_EXTRAS = (("weapon fire", fire_inputs, "Weapon Fire"), ("weapon star", star_inputs, "Weapon Star"),
                 ("weapon mosaic", mosaic_inputs, "Weapon Mosaic"), ("weapon parallax", parallax_inputs, "Weapon Parallax"),
                 ("weapon lamp", lamp_inputs, "Weapon Lamp"))


SLIME_KIND = (("Slime_Fire", "Slime Flow", False), ("Monster_Water_Silme", "Slime Flow", True),
              ("Slime_Electric", "Slime Electric", False), ("Monster_Electric_Silme", "Slime Electric", True),
              ("Slime_Ice", "Slime Ice", False), ("Monster_Ice_Silme", "Slime Ice", True))


def slime_inputs(t, g, b, js, fl, co, tx, by, sname):
    kind = next(((f, u) for k, f, u in SLIME_KIND if sname.endswith("/" + k)), None)
    if not kind:
        return None
    feat, uber = kind

    def vst(key, tex):
        if uber:
            v = co.get(key) or {"r": 1.0, "g": 1.0, "b": 0.0, "a": 0.0}
            return (v["r"], v["g"], 0.0), (v["b"], v["a"], 0.0)
        return tex_st(js, tex)

    def colr(key, d=(0.0, 0.0, 0.0, 1.0)):
        return lin(co[key]) if key in co else d

    def vec(key, d=(0.0, 0.0, 0.0)):
        v = co.get(key)
        return (v["r"], v["g"], v["b"]) if v else d

    vals = {feat: True}
    if not uber:
        vals["Slime UV Scale"], vals["Slime UV Offset"] = tex_st(js, "_MainTex")
    noise, maps = [], []
    if feat == "Slime Flow":
        for i in (1, 2):
            vals["Noise %d Scale" % i], vals["Noise %d Offset" % i] = vst("_NoiseTex0%dST" % i, "_NoiseTex0%d" % i)
            vals["Noise %d Speed" % i] = (fl.get("_NoiseTex0%d_Uspeed" % i, 0.0), fl.get("_NoiseTex0%d_Vspeed" % i, 0.0), 0.0)
            vals["Mask %d Scale" % i], vals["Mask %d Offset" % i] = vst("_MaskTexture0%dST" % i, "_MaskTexture0%d" % i)
            vals["Mask %d Speed" % i] = fl.get("_MaskTex0%dSpeed" % i, 0.0)
            img = image(tx.get("_NoiseTex0%d" % i, ""), True)
            if img:
                noise.append((img, "Noise %d UV" % i, [("Color", "Noise %d" % i)], "Linear", "REPEAT"))
            img = image(tx.get("_MaskTexture0%d" % i, ""), True)
            if img:
                maps.append((img, "Mask %d UV" % i, [("Color", "Mask %d" % i)], "Linear", "REPEAT"))
        for s, k in (("Noise Offset", "_NoiseOffset"), ("Noise Brightness", "_NoiseBrightness"),
                     ("Noise Brightness Scale", "_NoiseBrightnessScale"), ("Noise Mask Power", "_NoiseMaskPower"),
                     ("Noise Mask Range", "_NoiseMaskRange"), ("Emissive Fresnel Power", "_EmissiveFresnelPower"),
                     ("Charge Value", "_ChargeValue"), ("On Fire Stage", "_OnFireStage")):
            if k in fl:
                vals[s] = fl[k]
        vals["Emissive Color"] = colr("_EmissiveColor")
        vals["Charge Color"] = colr("_ChargeColor")
        alb = image(tx.get("_MainTexNoise" if uber else "_MainTex", ""), False)
        if alb:
            maps.append((alb, "Albedo UV", [("Color", "Albedo")], "Linear", "REPEAT"))
    elif feat == "Slime Electric":
        vals["Electric Mask Scale"], vals["Electric Mask Offset"] = vst("_MaskTextureST", "_MaskTexture")
        sp = co.get("_MaskTex_Speed")
        vals["Electric Mask Speed"] = (sp["r"], sp["g"], 0.0) if sp else (0.0, 0.0, 0.0)
        vals["Electric Mask Brightness"] = fl.get("_MaskBrightness", 1.5)
        vals["Electric Mask Color"] = colr("_MaskColor", (1.0, 1.0, 1.0, 1.0))
        img = image(tx.get("_MaskTexture", ""), True)
        if img:
            maps.append((img, "Electric UV", [("Color", "Electric Mask")], "Linear", "REPEAT"))
    else:
        for s, k, tk in (("Ice Normal", "_NormalMapST", "_NormalMap"), ("Ice Bump", "_IceBumpTexST", "_IceBumpTex"),
                         ("Ice Mask", "_IceMaskTexST", "_IceMaskTex"), ("Ice Pattern", "_IcePatternST", "_IcePattern")):
            vals[s + " Scale"], vals[s + " Offset"] = vst(k, tk)
        for tk, uvn, out in (("_NormalMap", "Normal UV", "Normal"), ("_IceBumpTex", "Bump UV", "Bump"),
                             ("_IceMaskTex", "Ice Mask UV", "Ice Mask"), ("_IcePattern", "Pattern UV", "Pattern")):
            img = image(tx.get(tk, ""), True)
            if img:
                maps.append((img, uvn, [("Color", out)], "Linear", "REPEAT"))
        vals["Ice Normal Intensity"] = vec("_NormalIntensity", (0.0, 0.0, 1.0))
        for s, k in (("Bump Offset Height", "_BumpOffsetHeight"), ("Bump Tex Intensity", "_BumpTexIntensity"),
                     ("Cube Map Brightness", "_CubeMapBrightness"), ("Cube Map Intensity", "_CubeMapIntensity"),
                     ("Ice Brightness", "_IceBightness"), ("Ice Fresnel Scale", "_Fresnal_Scale"),
                     ("Ice Fresnel Power", "_Fresnal_Power")):
            if k in fl:
                vals[s] = fl[k]
        for s, k in (("Ice Dark Color", "_IceDarkColor"), ("Ice Light Color", "_IceLightColor"),
                     ("Pattern Color 1", "_PatternColor01"), ("Pattern Color 2", "_PatternColor02"),
                     ("Ice Highlight Color", "_Highlight_Color")):
            vals[s] = colr(k)
        vals["Ice Mask Saturate"] = uber
        vals["Has Cube Map"] = False
    for k, v in vals.items():
        set_input(g, k, v)
    if noise:
        link_in(t, multi_box(t, "Slime Noise", ["Noise 1 UV", "Noise 2 UV"], [("Noise 1", "RGBA"), ("Noise 2", "RGBA")],
                              noise, -2000, by), g, "Slime Noise")
    if maps:
        ins = ["Albedo UV", "Mask 1 UV", "Mask 2 UV", "Normal UV", "Bump UV", "Ice Mask UV", "Pattern UV", "Electric UV"]
        outs = [("Albedo", "RGBA"), ("Mask 1", "RGBA"), ("Mask 2", "RGBA"), ("Normal", "RGBA"), ("Bump", "RGBA"),
                ("Ice Mask", "RGBA"), ("Pattern", "RGBA"), ("Cube", "RGBA"), ("Electric Mask", "RGBA")]
        link_in(t, multi_box(t, "Slime Maps", ins, outs, maps, -2000, by - 700), g, "Slime Maps")
    return feat


LAVA_TEX = (("_LavaLiquidTex", "Top", False, "Linear", "REPEAT"), ("_LavaLiquidBottomTex", "Bottom", False, "Linear", "REPEAT"),
            ("_LavaLiquidNormalTex", "Normal", True, "Linear", "REPEAT"), ("_LavaMatcapTex", "Matcap", False, "Linear", "REPEAT"),
            ("_LavaLiquidRampTex", "Top Ramp", False, "Closest", "EXTEND"),
            ("_LavaLiquidBottomRampTex", "Bottom Ramp", False, "Closest", "EXTEND"))


EFFIGY_ICE_TEX = (("_MainTex", "UV", [("Color", "Main"), ("Alpha", "Main Alpha")], False),
                  ("_GradientTex", "UV", [("Color", "Gradient")], True),
                  ("_IceBumpMap", "UV", [("Color", "Bump")], True),
                  ("_MaskTex", "Mask UV", [("Color", "Mask"), ("Alpha", "Mask Alpha")], True))


def effect_node(mat, group, box_label, ins, outs, texs):
    t = mat.node_tree
    t.nodes.clear()
    box = multi_box(t, box_label, ins, outs, texs, -1400, 300)
    g = t.nodes.new("ShaderNodeGroup")
    g.node_tree = bpy.data.node_groups[group]
    g.label = group
    g.width = 300
    set_loc(g, -400, 300)
    t.links.new(box, g.inputs[box_label])
    out = t.nodes.new("ShaderNodeOutputMaterial")
    set_loc(out, 0, 300)
    t.links.new(g.outputs["Shader"], out.inputs["Surface"])
    return g


def build_effigy_ice(mat, js, fl, co, tx):
    texs = []
    for key, uvn, links, nc in EFFIGY_ICE_TEX:
        img = image(tx[key], nc) if key in tx else None
        if img:
            texs.append((img, uvn, links, "Linear", "REPEAT"))
    g = effect_node(mat, "GI Effigy Ice", "Effigy Maps", ["UV", "Mask UV", "Cube Dir"],
                    [("Main", "RGBA"), ("Main Alpha", "FLOAT"), ("Gradient", "RGBA"), ("Bump", "RGBA"), ("Mask", "RGBA"),
                     ("Mask Alpha", "FLOAT"), ("Cube", "RGBA")], texs)
    ms, mo = tex_st(js, "_MaskTex")
    vals = {"Mask Scale": ms, "Mask Offset": mo, "Mask Speed": (fl.get("_MaskU", 0.0), fl.get("_MaskV", 0.0), 0.0),
            "Mask Channel": int(fl.get("_Mask_Tex", 0)), "Mask Flip U": fl.get("_MaskTex_FlipU", 0) > 0.5,
            "Mask Flip V": fl.get("_MaskTex_FlipV", 0) > 0.5, "Mask Swap UV": fl.get("_MaskTex_SwapUV", 0) > 0.5,
            "Color Brightness": fl.get("_ColorBrightness", 1.0), "Use Vertex Color RGB": fl.get("_UseVertexColorRGB", 0) > 0.5,
            "Ice Smoothness": fl.get("_IceSmoothness", 0.7), "Fresnel Scale": fl.get("_FresnelScale", 3.0),
            "Fresnel Power": fl.get("_FresnelPower", 5.0), "Has Cube Map": False}
    for s, k in (("Main Light Color", "_MainLightColor"), ("Main Dark Color", "_MainDarkColor"),
                 ("Reflect Color", "_ReflectColor"), ("Thaw Inner Color", "_ThawInnerColor"),
                 ("Thaw Fresnel Color", "_ThawFresnelColor"), ("Day Color", "_DayColor")):
        if k in co:
            vals[s] = lin(co[k])
    for k, v in vals.items():
        set_input(g, k, v)
    mat.use_backface_culling = fl.get("_Cull", 2) == 2
    mat["gi_feat"] = "Effigy Ice"
    return {"mode": "effigy_ice", "textures": [x[0].name for x in texs]}


def build_effigy_fire(mat, js, fl, co, tx):
    texs = []
    for key, links, nc in (("_BaseTexCold", [("Color", "Base")], True),
                           ("_PatternTex", [("Color", "Pattern"), ("Alpha", "Pattern Alpha")], True),
                           ("_NormalMap", [("Color", "Normal")], True)):
        img = image(tx[key], nc) if key in tx else None
        if img:
            texs.append((img, "UV", links, "Linear", "REPEAT"))
    g = effect_node(mat, "GI Effigy Fire", "Effigy Maps", ["UV", "Cube Dir"],
                    [("Base", "RGBA"), ("Pattern", "RGBA"), ("Pattern Alpha", "FLOAT"), ("Normal", "RGBA"), ("Cube", "RGBA")], texs)
    t = mat.node_tree
    va = image(tx["_Vertex_Ani"], True) if "_Vertex_Ani" in tx else None
    if va:
        link_in(t, multi_box(t, "Vertex Ani Map", ["UV"], [("Value", "RGBA")],
                              [(va, "UV", [("Color", "Value")], "Linear", "REPEAT")], -1400, -700), g, "Vertex Ani Map")
        out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
        t.links.new(g.outputs["Displacement"], out.inputs["Displacement"])
        mat.displacement_method = "BOTH"
    vals = {"Brightness": fl.get("_Brightness", 1.0), "Emission Scale": fl.get("_EmissionScale", 1.0),
            "Emission Power": fl.get("_EmissionPower", 1.0), "Pattern Channel": int(fl.get("_PatternTexChannelToggle", 2)),
            "Normal Intensity": fl.get("_Intensity", 0.0), "Frequency": fl.get("_Frequency", 1.0),
            "Frequency Min": fl.get("_FrequencyMin", 0.0), "Frequency Max": fl.get("_FrequencyMax", 0.0),
            "Reflect Scale": fl.get("_ReflectScale", 1.0), "Scale And Offset": fl.get("_ScaleAndOffset", 0.15),
            "Has Cube Map": False, "Vertex Animation": bool(va), "Vertex Ani Tiling": fl.get("_Vertex_Ani_Tiling", 0.3),
            "Vertex Ani Intensity": fl.get("_Ver_Ani_Intensity", 1.0), "Vertex Scale": fl.get("_Vertex_Scale", -1.0),
            "Vertex Ani Speed": fl.get("_Vertex_Ani_Speed", 0.0)}
    for s, k in (("Main Tex Color", "_MainTexColor"), ("Emission Color", "_EmissionColor"),
                 ("Emission Color Dark", "_EmissionColorDark"), ("Pattern Color", "_PatternColor"),
                 ("Reflect Color", "_ReflectColor")):
        if k in co:
            vals[s] = lin(co[k])
    for k, v in vals.items():
        set_input(g, k, v)
    mat.use_backface_culling = fl.get("_Cull", 2) == 2
    mat["gi_feat"] = "Effigy Fire"
    return {"mode": "effigy_fire", "textures": [x[0].name for x in texs]}


EFFIGY_WATER_UV = ("Base UV", "Distort UV", "Noise UV", "Mask 2 UV", "Mask G UV", "Mask B UV")
EFFIGY_WATER_MAPS = (("Base", "RGBA"), ("Base 2", "RGBA"), ("Noise", "RGBA"), ("Mask 2", "RGBA"), ("Mask G", "RGBA"),
                     ("Mask B", "RGBA"))
EFFIGY_WATER_TEX = (("_Base_Tex", "Base UV", "Base"), ("_Base_Tex", "Distort UV", "Base 2"), ("_Noise_Tex", "Noise UV", "Noise"),
                    ("_Mask_Tex2", "Mask 2 UV", "Mask 2"), ("_Mask_Tex", "Mask G UV", "Mask G"), ("_Mask_Tex", "Mask B UV", "Mask B"))


def build_effigy_water(mat, js, fl, co, tx):
    texs = []
    for key, uvn, out in EFFIGY_WATER_TEX:
        img = image(tx[key], True) if key in tx else None
        if img:
            texs.append((img, uvn, [("Color", out)], "Linear", "REPEAT"))
    g = effect_node(mat, "GI Effigy Water", "Effigy Maps", list(EFFIGY_WATER_UV), list(EFFIGY_WATER_MAPS), texs)
    have = {x[2][0][1] for x in texs}
    box = g.inputs["Effigy Maps"].links[0].from_node
    if "Mask 2" not in have:
        fill_white(box, ["Mask 2"])
    if "Noise" not in have:
        box.inputs["Noise"].default_value = (0.5, 0.5, 1.0, 1.0)
    t = mat.node_tree
    va = image(tx["_Vertex_Ani"], True) if "_Vertex_Ani" in tx else None
    anim = bool(va) and fl.get("_Ver_Ani_Intensity", 0.0) != 0.0
    if anim:
        link_in(t, multi_box(t, "Vertex Ani Map", ["UV"], [("Value", "RGBA")],
                              [(va, "UV", [("Color", "Value")], "Linear", "REPEAT")], -1400, -1500), g, "Vertex Ani Map")
        out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
        t.links.new(g.outputs["Displacement"], out.inputs["Displacement"])
        mat.displacement_method = "BOTH"
    sp = lambda u, v: (fl.get(u, 0.0), fl.get(v, 0.0), 0.0)
    vals = {"Line Intensity": fl.get("_Line_Intensity", 1.0), "Ring Intensity": fl.get("_Ring_Intensity", 1.0),
            "Dot Intensity": fl.get("_Dot_Intensity", 1.0), "Fresnel Scale": fl.get("_Fresnal_Scale", 0.5),
            "Fresnel Power": fl.get("_Fresnal_Power", 1.0), "Line Highlight Range": fl.get("_Line_Highlight_Range", 0.2),
            "Mask Intensity": fl.get("_Mask_Intensity", 1.0), "Noise Intensity": fl.get("_Noise_Instence", 0.0),
            "Noise Speed": sp("_Noise_USpeed", "_Noise_VSpeed"), "Mask 2 Speed": sp("_Mask_Tex2_USpeed", "_Mask_Tex2_VSpeed"),
            "Mask G Speed": sp("_Mask_Tex_gb_USpeed", "_Mask_Tex_gb_VSpeed"),
            "Mask B Speed": sp("_Mask_Tex_g_USpeed", "_Mask_Tex_g_VSpeed"), "Vertex Animation": anim,
            "Vertex Ani Tiling": fl.get("_Vertex_Ani_Tiling", 0.3), "Vertex Ani Intensity": fl.get("_Ver_Ani_Intensity", 1.0),
            "Vertex Scale": fl.get("_Vertex_Scale", -1.0), "Vertex Ani Speed": fl.get("_Vertex_Ani_Speed", 0.0)}
    for p, key in (("Base", "_Base_Tex"), ("Noise", "_Noise_Tex"), ("Mask 2", "_Mask_Tex2"), ("Mask", "_Mask_Tex")):
        vals[p + " Scale"], vals[p + " Offset"] = tex_st(js, key)
    for s, k in (("Main Color", "_Main_Color"), ("Line Color", "_Line_Color"), ("Ring Color", "_Ring_Color"),
                 ("Dot Color", "_Dot_Color"), ("Fresnel Color", "_FresnelColor"), ("Line Highlight Color", "_Line_Highlight_Color"),
                 ("Mask G Color", "_Mask_g_Color"), ("Mask BG Color", "_Mask_bg_Color")):
        if k in co:
            vals[s] = lin(co[k])
    for k, v in vals.items():
        set_input(g, k, v)
    mat.use_backface_culling = fl.get("_Cull", 2) == 2
    mat["gi_feat"] = "Effigy Water"
    return {"mode": "effigy_water", "textures": [x[0].name for x in texs]}


def palette_inputs(t, g, js, fl, co, tx, by, pattern=False):
    if "_PalletteTex" not in tx or "_EmissionMask" not in tx:
        return False
    noise = image(tx.get("_NoiseTex", ""), True)
    mask = image(tx["_EmissionMask"], True)
    pal = image(tx["_PalletteTex"], True)
    if not (mask and pal):
        return False
    if noise:
        link_in(t, multi_box(t, "Palette Noise", ["Noise UV"], [("Noise", "RGBA")],
                              [(noise, "Noise UV", [("Color", "Noise")], "Linear", "REPEAT")], -2000, by - 1400), g, "Palette Noise")
    link_in(t, multi_box(t, "Palette Maps", ["Mask UV", "Palette UV"],
                          [("Noise", "RGBA"), ("Mask", "RGBA"), ("Mask Alpha", "FLOAT"), ("Palette", "RGBA"), ("Palette Alpha", "FLOAT")],
                          [(mask, "Mask UV", [("Color", "Mask"), ("Alpha", "Mask Alpha")], "Linear", "REPEAT"),
                           (pal, "Palette UV", [("Color", "Palette"), ("Alpha", "Palette Alpha")], "Linear", "REPEAT")],
                          -2000, by - 2000), g, "Palette Maps")
    ns, no = tex_st(js, "_NoiseTex")
    es, eo = tex_st(js, "_EmissionMask")
    ps, po = tex_st(js, "_PalletteTex")
    on = lambda k: fl.get(k, 0) > 0.5
    vals = {"Palette Emission": fl.get("_Pallette_Scale", 0.0) != 0.0, "Palette Noise Scale": ns, "Palette Noise Offset": no,
            "Palette Noise Speed": (fl.get("_Noise_Uspeed", 0.0), fl.get("_Noise_Vspeed", 0.0), 0.0),
            "Noise Flip U": on("_NoiseTex_FlipU"), "Noise Flip V": on("_NoiseTex_FlipV"), "Noise Swap UV": on("_NoiseTex_SwapUV"),
            "Mask Use UV1": on("_EmissionMaskUVMode"), "Emission Mask Scale": es, "Emission Mask Offset": eo,
            "Emission Mask Channel": int(fl.get("_EmissionChannelSwitch", 0)),
            "MainTex Noise Scale": fl.get("_MainTex_NoiseScale", 0.0) if noise else 0.0,
            "Emission Noise Scale": fl.get("_Emission_NoiseScale", 0.0) if noise else 0.0,
            "Palette Use UV1": on("_PalletteTexUVMode"), "Palette Scale UV": ps, "Palette Offset UV": po,
            "Palette Speed": (fl.get("_Pallette_Uspeed", 0.0), fl.get("_Pallette_Vspeed", 0.0), 0.0),
            "Palette Channel": int(fl.get("_PalletteTexChannelSwitch", 0)),
            "Palette Color": lin(co["_PalletteColor"]) if "_PalletteColor" in co else (1.0, 1.0, 1.0, 1.0),
            "Palette Strength": fl.get("_Pallette_Scale", 0.0)}
    for k, v in vals.items():
        set_input(g, k, v)
    for k in range(1, 6) if not pattern else ():
        set_input(g, "Emission Color %d" % k, (1.0, 1.0, 1.0, 1.0))
        set_input(g, "Emission Scaler %d" % k, 1.0)
    return vals["Palette Emission"]


def colr(co, key, d=(1.0, 1.0, 1.0, 1.0)):
    return lin(co[key]) if key in co else d


def vec3(co, key, d=(0.0, 0.0, 0.0)):
    v = co.get(key)
    return (v["r"], v["g"], v["b"]) if v else d


def uv_image(t, b, img, label, uv_map=None, st=None, ext="REPEAT"):
    n = b.new("ShaderNodeTexImage", label, image=img, interpolation="Linear", extension=ext)
    src = b.new("ShaderNodeUVMap", uv_map, uv_map=uv_map).outputs["UV"] if uv_map else None
    if st and st != ((1.0, 1.0, 0.0), (0.0, 0.0, 0.0)):
        mp = b.new("ShaderNodeMapping", label[:16] + " ST")
        mp.inputs["Scale"].default_value = st[0]
        mp.inputs["Location"].default_value = st[1]
        if src is None:
            src = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
        t.links.new(src, mp.inputs["Vector"])
        src = mp.outputs["Vector"]
    if src is not None:
        t.links.new(src, n.inputs["Vector"])
    return n


def add_feat(mat, name):
    mat["gi_feat"] = ",".join(sorted(set(mat.get("gi_feat", "").split(",")) - {""} | {name}))


def hit_rim(fl, co):
    hc, ec = colr(co, "_HitColor", (0.0, 0.0, 0.0, 1.0)), colr(co, "_ElementRimColor", (0.0, 0.0, 0.0, 1.0))
    s = fl.get("_HitColorScaler", 0.0)
    return tuple(max(a, c) * s for a, c in zip(hc[:3], ec[:3])) + (1.0,)


NECA_TEX = (("_BaseTex", "Pattern UV", [("Color", "Pattern"), ("Alpha", "Pattern Alpha")], True, "REPEAT"),
            ("_DetailTex", "Detail UV", [("Color", "Detail"), ("Alpha", "Detail Alpha")], True, "REPEAT"),
            ("_NormalTex", "Normal UV", [("Color", "Normal")], True, "REPEAT"),
            ("_FresnelRamp", "Ramp UV", [("Color", "Ramp")], False, "EXTEND"),
            ("_Matcap", "Matcap UV", [("Color", "Matcap")], False, "EXTEND"))


def necalevia_inputs(mat, t, g, b, js, fl, co, tx, by):
    noise = image(tx.get("_Noise", ""), True)
    texs = []
    for key, uvn, links, nc, ext in NECA_TEX:
        img = image(tx.get(key, ""), nc)
        if img:
            texs.append((img, uvn, links, "Linear", ext))
    have = {x[1] for x in texs}
    nbox = multi_box(t, "Necalevia Noise", ["Noise UV"], [("Noise", "RGBA"), ("Noise Alpha", "FLOAT")],
                     [(noise, "Noise UV", [("Color", "Noise"), ("Alpha", "Noise Alpha")], "Linear", "REPEAT")] if noise else [],
                     -2000, by)
    mbox = multi_box(t, "Necalevia Maps", ["Pattern UV", "Detail UV", "Normal UV", "Ramp UV", "Matcap UV"],
                     [("Pattern", "RGBA"), ("Pattern Alpha", "FLOAT"), ("Detail", "RGBA"), ("Detail Alpha", "FLOAT"),
                      ("Normal", "RGBA"), ("Ramp", "RGBA"), ("Matcap", "RGBA")], texs, -2000, by - 700)
    for box, defaults in ((nbox, {"Noise": (1.0, 1.0, 1.0, 1.0), "Noise Alpha": 1.0}),
                          (mbox, {"Pattern": (1.0, 1.0, 1.0, 1.0), "Pattern Alpha": 1.0, "Detail": (1.0, 1.0, 1.0, 1.0),
                                  "Detail Alpha": 1.0, "Normal": (0.5, 0.5, 1.0, 1.0), "Ramp": (1.0, 1.0, 1.0, 1.0),
                                  "Matcap": (0.0, 0.0, 0.0, 1.0)})):
        for name, val in defaults.items():
            s = box.node.inputs.get(name)
            if s is not None and not s.is_linked:
                s.default_value = val
    link_in(t, nbox, g, "Necalevia Noise")
    link_in(t, mbox, g, "Necalevia Maps")
    eye = image(tx.get("_EyeTexture", ""), False)
    if eye:
        en = uv_image(t, b, eye, "_EyeTexture", "UV1" if fl.get("_EyeTexUVMode", 0) > 0.5 else None)
        link_in(t, en.outputs["Color"], g, "Eye Tex")
        link_in(t, en.outputs["Alpha"], g, "Eye Tex Alpha")
    on = lambda k: fl.get(k, 0) > 0.5
    ps, po = tex_st(js, "_BaseTex")
    ds, do = tex_st(js, "_DetailTex")
    ts = vec3(co, "_TransformScale", (1.0, 1.0, 1.0))
    eyec = co.get("_EyeTintColor", {"a": 1.0})
    vals = {"Necalevia Pattern": True, "Transform Scale": ts, "Pattern Noise Tiling": fl.get("_NoiseTilling", 1.0),
            "Pattern Noise Speed": fl.get("_NoiseSpeed", 0.0), "Pattern Noise Channel": int(fl.get("_NoiseTexColorChannelToggle", 0)),
            "Pattern Noise Scale": fl.get("_NoiseScale", 0.0), "Pattern Noise Offset": fl.get("_NoiseOffset", 0.5),
            "Pattern Scale": ps, "Pattern Offset": po, "Pattern Channel": int(fl.get("_BaseTexColorChannelToggle", 0)),
            "Band Color High": colr(co, "_Color0", (0.0, 0.0, 0.0, 1.0)), "Band Color Low": colr(co, "_Color1"),
            "Band Color Mid": colr(co, "_PatternOutlineCol"), "Pattern Base Color": colr(co, "_BaseColor"),
            "Detail Scale": ds, "Detail Offset": do,
            "Detail Speed": (fl.get("_DetailTex_USpeed", 0.0), fl.get("_DetailTex_VSpeed", 0.0), 0.0),
            "Detail Channel": int(fl.get("_DetailTexColorChannelToggle", 0)), "Detail Blend": int(fl.get("_DetailBlendMode", 0)),
            "Detail Brightness": fl.get("_DetailBrightness", 1.0) if "Detail UV" in have else 0.0,
            "Detail Contrast": fl.get("_DetailContrast", 1.0), "Detail Color": colr(co, "_DetailColor"),
            "Detail Bottom UV1": on("_DetailBottomMaskUvMode"), "Detail Bottom Range": fl.get("_DetailBottomMaskRange", 0.0),
            "Detail Bottom Softness": fl.get("_DetialBottomMaskSoftness", 0.001), "Bottom UV1": on("_BottomUvMode"),
            "Bottom Color": colr(co, "_BottomColor"), "Bottom Range": fl.get("_BottomColorRange", 0.0),
            "Bottom Fade": fl.get("_BottomColorFade", 0.001), "Bottom Pattern Weight": fl.get("_BottomColorPatternWeight", 0.8),
            "Vertex Mask Channel": int(fl.get("_VertexColorChannelSwitch", 4)), "Vertex Mask Color": colr(co, "_VertexMaskColor"),
            "Vertex Mask Weight": fl.get("_VertexMaskColorWeight", 1.0), "Use Eye Alpha Mask": on("_UseEyeAlphaMask") or not eye,
            "Eye Tint Color": colr(co, "_EyeTintColor"), "Eye Tint Alpha": eyec["a"] if eye else 0.0,
            "Eye Fresnel Weight": fl.get("_EyeAlphaFresnelRampWeight", 0.0),
            "Iridescence": fl.get("_FresnelRampMode", 0) > 0.5, "Iridescence Scale": fl.get("_IridescenceScale", 1.0),
            "Iridescence Offset": fl.get("_IridescenceOffset", 0.0), "Fresnel Tint": colr(co, "_FresnelTintColor"),
            "Fresnel Opacity": fl.get("_FresnelOpacity", 0.74) if "Ramp UV" in have else 0.0,
            "Fresnel Range": fl.get("_FresnelRange", 0.63), "Fresnel Softness": fl.get("_FresnelSoftness", 0.33),
            "Invert Fresnel": on("_InvertFresnelToggle"),
            "Pattern Normal Map": "Normal UV" in have and abs(fl.get("_NormalScale", 0.0)) > 1e-6,
            "Pattern Normal Tiling": fl.get("_NormalTilling", 0.5), "Pattern Normal Scale": fl.get("_NormalScale", 1.0),
            "Pattern Matcap": "Matcap UV" in have and max(colr(co, "_MatcapColor")[:3]) > 0.0,
            "Pattern Matcap Tiling": fl.get("_MatcapTilling", 1.0), "Pattern Matcap Color": colr(co, "_MatcapColor"),
            "Noise Color": colr(co, "_NoiseColor"), "Noise Color Lerp": fl.get("_NoiseColorLerp", 0.0),
            "Fresnel Detail Power": fl.get("_FresnelDetailPow", 1.0),
            "Fresnel Detail Color": colr(co, "_FresnelDetailColor", (0.0, 0.0, 0.0, 1.0))}
    for k, v in vals.items():
        set_input(g, k, v)
    if noise and fl.get("_VerOffsetScale", 0.0) != 0.0:
        mat["gi_vtx_noise"] = json.dumps({"image": noise.name, "tiling": fl.get("_NoiseTilling", 1.0),
                                          "speed": fl.get("_NoiseSpeed", 0.0),
                                          "channel": int(fl.get("_NoiseTexColorChannelToggle", 0)),
                                          "scale": fl.get("_VerOffsetScale", 0.0), "offset": fl.get("_VerOffsetScaleOffset", 0.5),
                                          "transform": list(ts), "vc_channel": int(fl.get("_VerOffsetByVerColChannelSwitch", 4)),
                                          "vc_weight": fl.get("_VerOffsetByVerColWeight", 1.0)})
    return True


DEVOURER_TEX = (("_StarTex", "Star UV", "Star", False, "REPEAT"), ("_StarTex2", "Star 2 UV", "Star 2", False, "REPEAT"),
                ("_StarRampTex", "Ramp UV", "Star Ramp", False, "EXTEND"),
                ("_StarRampTex2", "Ramp UV", "Star Ramp 2", False, "EXTEND"),
                ("_MaskGRampTex", "Ramp UV", "Mask G Ramp", False, "EXTEND"), ("_FlowMask", "Flow UV", "Flow", True, "REPEAT"),
                ("_BrightLineTex", "Bright Line UV", "Bright Line", True, "REPEAT"),
                ("_BrightLineMask", "Bright Mask UV", "Bright Mask", True, "REPEAT"),
                ("_CrystalNoiseTex", "Crystal UV", "Crystal", True, "REPEAT"))


def devourer_inputs(mat, t, g, b, js, fl, co, tx, by):
    texs = []
    for key, uvn, out, nc, ext in DEVOURER_TEX:
        img = image(tx.get(key, ""), nc)
        if img:
            texs.append((img, uvn, [("Color", out)], "Linear", ext))
    have = {x[2][0][1] for x in texs}
    if "Star" not in have:
        return False
    link_in(t, multi_box(t, "Devourer Maps", ["Star UV", "Star 2 UV", "Ramp UV", "Flow UV", "Bright Line UV", "Bright Mask UV",
                                               "Crystal UV"],
                          [(n, "RGBA") for n in ("Star", "Star 2", "Star Ramp", "Star Ramp 2", "Mask G Ramp", "Flow", "Bright Line",
                                                 "Bright Mask", "Crystal")], texs, -2000, by), g, "Devourer Maps")
    on = lambda k: fl.get(k, 0) > 0.5
    fs, fo = tex_st(js, "_FlowMask")
    bs, bo = tex_st(js, "_BrightLineMask")
    cs, coff = tex_st(js, "_CrystalNoiseTex")
    hr = hit_rim(fl, co)
    vals = {"Devourer Stars": True, "Star Transform Scale": vec3(co, "_TransformScale", (1.0, 1.0, 1.0))[0],
            "Star Color": colr(co, "_StarColor"), "Star Speed": vec3(co, "_StarSpeed"), "Star Tiling": fl.get("_StarTiling", 1.0),
            "Star Height": fl.get("_StarHeight", 1.0), "Star Ramp Multiply": on("_StarRampBlendMode"),
            "Star Ramp Brightness": fl.get("_StarRampBrightness", 0.0) if "Star Ramp" in have else 0.0,
            "Star Ramp Weight": fl.get("_StarRampWeight", 0.0) if "Star Ramp" in have else 0.0,
            "Star Flicker Range": fl.get("_StarFlickerRange", 0.5),
            "Star Flicker Color": colr(co, "_StarFlickerColor", (0.0, 0.0, 0.0, 1.0)),
            "Star Flicker Params": vec3(co, "_StarFlickerParameters", (1.0, 15.0, 0.6)),
            "Star 2 Color": colr(co, "_Star2Color") if "Star 2" in have else (0.0, 0.0, 0.0, 1.0),
            "Star 2 Speed": vec3(co, "_Star2Speed"), "Star 2 Tiling": fl.get("_Star2Tiling", 1.0),
            "Star 2 Height": fl.get("_Star2Height", 1.0),
            "Star Ramp 2 Brightness": fl.get("_StarRamp2Brightness", 0.0) if "Star Ramp 2" in have else 0.0,
            "Star Ramp 2 Weight": fl.get("_StarRamp2Weight", 0.0) if "Star Ramp 2" in have else 0.0,
            "Flow Mask Scale": fs, "Flow Mask Offset": fo, "Mask R Weight": fl.get("_MaskRWeight", 1.0),
            "Mask G Ramp Weight": fl.get("_MaskGRampWeight", 0.0) if "Mask G Ramp" in have else 0.0,
            "Mask G Ramp Brightness": fl.get("_MaskGRampBrightness", 1.0), "Mask B Weight": fl.get("_MaskBWeight", 0.0),
            "Mask B Color": colr(co, "_MaskBColor", (0.0, 0.0, 0.0, 1.0)), "UV Lerp Use UV2": on("_UVLerpMode"),
            "UV Lerp Skip By G": on("_SkipUVLerpColByVerColG"), "UV Lerp Color 1": colr(co, "_UVLerpColor1"),
            "UV Lerp Color 2": colr(co, "_UVLerpColor2"), "UV Lerp Blend": int(fl.get("_UVLerpColorBlendMode", 0)),
            "UV Lerp Weight": fl.get("_UVLerpWeight", 1.0), "UV Lerp Range": fl.get("_UVLerpRange", 0.0),
            "UV Lerp Softness": fl.get("_UVLerpSoftness", 0.001), "Devourer Fresnel Power": fl.get("_FresnelPower", 1.0),
            "Devourer Fresnel Color": colr(co, "_FresnelColor"), "Bright Line": "Bright Line" in have,
            "Bright Line Color": colr(co, "_BrightLineColor"), "Bright Line Use UV0": on("_BrightLineUVMode"),
            "Bright Line Mask By UV": fl.get("_BrightLineMaskByUV", 0.0), "Bright Mask Scale": bs, "Bright Mask Offset": bo,
            "Bright Mask Speed": vec3(co, "_BrightLineMaskSpeed"), "Crystal": "Crystal" in have,
            "Crystal Color": colr(co, "_CrystalNoiseColor", (0.0, 0.0, 0.0, 1.0)), "Crystal Use UV0": on("_CrystalNoiseTexUVMode"),
            "Crystal Scale": cs, "Crystal Offset": coff, "Crystal Speed": vec3(co, "_CrystalNoiseSpeed"),
            "Crystal Range": fl.get("_CrystalRange", 0.5), "Crystal Softness": fl.get("_CrystalRangeSoftness", 0.001),
            "Crystal Skip By G": fl.get("_SkipCrystalByVerColG", 0.0), "Hit Rim": max(hr[:3]) > 0.0, "Hit Rim Color": hr,
            "Hit Rim Power": fl.get("_HitColorFresnelPower", 1.5)}
    if "Bright Mask" not in have:
        vals["Bright Line"] = False
    for k, v in vals.items():
        set_input(g, k, v)
    return True


def water_animal_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Water Animal Maps" not in g.inputs or "_RippleMap_R" not in tx or "_Drop" not in tx:
        return False
    texs, have = [], set()
    for key, uvn, outs, nc in WANIMAL_TEX:
        img = image(tx.get(key, ""), nc)
        if img:
            texs.append((img, uvn, outs, "Linear", "REPEAT"))
            have.add(outs[0][1])
    if "Water Main" not in have:
        return False
    link_in(t, multi_box(t, "Water Animal Maps", [x[1] for x in WANIMAL_TEX], list(WANIMAL_MAPS), texs, -2000, by - 4800),
            g, "Water Animal Maps")
    vals = spec_vals(WANIMAL_SPEC, js, fl, co)
    for pre, key, spd in (("Water Noise", "_NoiseMap", "_Noise_Speed"), ("Water Ripple", "_RippleMap_R", "_Ripple_Speed"),
                          ("Water Drop", "_Drop", "_Drop_Speed"), ("Water Palette", "_PaletteTex", "_PaletteTex_Speed"),
                          ("Water Dissolve", "_DissovleTex", "_Dissolve_Speed")):
        s, o = tex_st(js, key)
        vals.update({pre + " Tiling": s, pre + " Offset": o, pre + " Speed": (fl.get(spd + "_U", 0.0), fl.get(spd + "_V", 0.0), 0.0)})
    vals["Water Animal"] = True
    if "Dissolve" not in have:
        vals["Water Dissolve"] = 0.0
    for k, v in vals.items():
        set_input(g, k, v)
    return True


def devourer_simple_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Devourer Simple Maps" not in g.inputs or "_StarTex" not in tx or "_StarMask" not in tx:
        return False
    texs, have = [], set()
    for key, uvn, outs, nc in DSIMPLE_TEX:
        img = image(tx.get(key, ""), nc)
        if img:
            texs.append((img, uvn, outs, "Linear", "REPEAT"))
            have.add(outs[0][1])
    if "Star" not in have:
        return False
    link_in(t, multi_box(t, "Devourer Simple Maps", [x[1] for x in DSIMPLE_TEX], list(DSIMPLE_MAPS), texs, -2000, by - 4800),
            g, "Devourer Simple Maps")
    vals = spec_vals(DSIMPLE_SPEC, js, fl, co)
    for n, typ, d, k in DSIMPLE_SPEC:
        if typ == "VECTOR" and k != "_StarMask":
            vals[n] = vec3(co, k, d)
    ms, mo = tex_st(js, "_StarMask")
    gwc = co.get("_GoldWaveColor") or {}
    hr = hit_rim(fl, co)
    vals.update({"Devourer Simple": True, "Simple Mask Tiling": ms, "Simple Mask Offset": mo,
                 "Simple Star 2 White": "Star 2" not in have, "Gold Wave Strength": gwc.get("a", 1.0),
                 "Gold Wave": vals["Gold Wave"] and "Gold Wave" in have, "Color Glitter": vals["Color Glitter"] and "Glitter" in have,
                 "Hit Rim": max(hr[:3]) > 0.0, "Hit Rim Color": hr, "Hit Rim Power": fl.get("_HitColorFresnelPower", 1.5)})
    if "Disturb" not in have:
        vals["Disturb Noise"] = False
    for k, v in vals.items():
        set_input(g, k, v)
    return True


def eldritch_inputs(mat, t, g, b, js, fl, co, tx, by):
    texs = []
    for key, uvn, out, ch in (("_NoiseTex", "Noise UV", "Noise", 0), ("_Mask01", "Mask 1 UV", "Mask 1", 0),
                              ("_Mask02", "Mask 2 UV", "Mask 2", 0), ("_Mask_03", "Mask 3 UV", "Mask 3", 1)):
        img = image(tx.get(key, ""), True)
        if img:
            texs.append((img, uvn, [("Color", out)], "Linear", "REPEAT"))
    have = {x[2][0][1] for x in texs}
    if not have & {"Mask 1", "Mask 2", "Mask 3"}:
        return False
    link_in(t, multi_box(t, "Eldritch Maps", ["Noise UV", "Mask 1 UV", "Mask 2 UV", "Mask 3 UV"],
                          [(n, "RGBA") for n in ("Noise", "Mask 1", "Mask 2", "Mask 3")], texs, -2000, by), g, "Eldritch Maps")
    dt = image(tx.get("_DiffuseTex", ""), True)
    if dt:
        dn = uv_image(t, b, dt, "_DiffuseTex", None, tex_st(js, "_DiffuseTex"))
        link_in(t, dn.outputs["Color"], g, "Glow Mask")
        link_in(t, dn.outputs["Alpha"], g, "Glow Mask Alpha")
    else:
        set_input(g, "Glow Mask", (1.0, 1.0, 1.0, 1.0))
    mm = image(tx.get("_MouthMask", ""), True)
    if mm:
        mn = uv_image(t, b, mm, "_MouthMask", None, tex_st(js, "_MouthMask"))
        link_in(t, mn.outputs["Color"], g, "Mouth Mask")
    vals = {"Eldritch Glow": True, "Glow Noise Speed": (fl.get("_NoiseTex_Uspeed", 0.0), fl.get("_NoiseTex_Vspeed", 0.0), 0.0),
            "Glow Noise Add": fl.get("_NoiseOffset", 0.0),
            "Glow Noise Intensity": fl.get("_NoiseIntensity", 0.0) if "Noise" in have else 0.0}
    vals["Glow Noise Scale"], vals["Glow Noise Offset"] = tex_st(js, "_NoiseTex")
    for k, key, sp in ((1, "_Mask01", "_Mask01_%sspeed"), (2, "_Mask02", "_Mask02_%sspeed"), (3, "_Mask_03", "_Mask_03_%sSpeed")):
        vals["Glow Mask %d Scale" % k], vals["Glow Mask %d Offset" % k] = tex_st(js, key)
        vals["Glow Mask %d Speed" % k] = (fl.get(sp % "U", 0.0), fl.get(sp % "V", 0.0), 0.0)
        vals["Glow Mask %d Color" % k] = colr(co, key + "_Color") if "Mask %d" % k in have else (0.0, 0.0, 0.0, 1.0)
        vals["Glow Mask %d Strength" % k] = fl.get(key + "_Scale", 1.0)
    lp = vec3(co, "_LightPos", (0.0, 0.0, 1.0))
    ac = colr(co, "_AttackLightning", (0.0, 0.0, 0.0, 1.0))
    s = fl.get("_AttacLightning_Scale", 1.0)
    hr = hit_rim(fl, co)
    vals.update({"Blend Exponent": fl.get("_Blend_Exponent", 1.0), "Blend Abs Range": fl.get("_Blend_AbsRange", 0.0),
                 "Blend Scale": fl.get("_Blend_Scale", 1.0) * fl.get("_Blend_ScaleExp", 1.0),
                 "Blend Dark Color": colr(co, "_Blend_DarkColor"), "Mask Dark Color": colr(co, "_Dark_Color"),
                 "Mask Bright Color": colr(co, "_Bright_Color"), "Custom Light": "_LightPos" in co,
                 "Custom Light Pos": lp, "Custom Light Color": colr(co, "_LightColor"), "Custom Dark Color": colr(co, "_DarkColor"),
                 "Custom Shadow Range": fl.get("_ShadowRange", 0.0), "Custom Shadow Soft": fl.get("_ShadowSoft", 0.5),
                 "Mouth Color": colr(co, "_MouthColor") if mm else (0.0, 0.0, 0.0, 1.0),
                 "Attack Color": (ac[0] * s, ac[1] * s, ac[2] * s, 1.0), "Attack Mask": fl.get("_AttacLightningMask", 1.0),
                 "Hit Rim": max(hr[:3]) > 0.0, "Hit Rim Color": hr, "Hit Rim Power": fl.get("_HitColorFresnelPower", 1.5),
                 "AO Remap": 0.0})
    for k, v in vals.items():
        set_input(g, k, v)
    return True


def mask_ids(t, g, b, js, fl, co, tx, uvm):
    mimg = image(tx.get("_MaterialMasksTex", ""), True)
    if mimg:
        mn = uv_image(t, b, mimg, "_MaterialMasksTex", uvm, tex_st(js, "_MaterialMasksTex"), "EXTEND")
        if uvm is None and not mn.inputs["Vector"].is_linked:
            t.links.new(b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"], mn.inputs["Vector"])
        link_in(t, mn.outputs["Color"], g, "Material Mask")
        link_in(t, mn.outputs["Alpha"], g, "Material Mask Alpha")
        tint = fl.get("_TintColorScale", 1.0)
        c1 = colr(co, "_Color")
        vals = {"Material Mask IDs": True, "Color 1": (c1[0] * tint, c1[1] * tint, c1[2] * tint, 1.0), "Emission Scaler 1": 1.0}
        spec = colr(co, "_SpecularColor")
        for k in range(1, 6):
            vals["Spec Color %d" % k] = spec
            vals["Spec Opacity %d" % k] = 0.0
            vals["Emission Color %d" % k] = (1.0, 1.0, 1.0, 1.0)
            if k > 1:
                vals["Emission Scaler %d" % k] = fl.get("_EmissionScale%d" % k, 1.0)
                for s, key in (("Shininess", "_Shininess"), ("Spec Multi", "_SpecMulti"),
                               ("Transition Range", "_ShadowTransitionRange"), ("Transition Softness", "_ShadowTransitionSoftness")):
                    if key in fl:
                        vals["%s %d" % (s, k)] = fl[key]
        for k, v in vals.items():
            set_input(g, k, v)
        return True
    return False


def lerptex_inputs(mat, t, g, b, js, fl, co, tx, by):
    on = lambda k: fl.get(k, 0) > 0.5
    done = False
    if on("_UseMaterialMasksTex"):
        done = mask_ids(t, g, b, js, fl, co, tx, "UV1" if on("_MaterialMasksUvMode") or on("_MainTexUVMode") else None)
    texs = []
    for k in ("02", "03"):
        img = image(tx.get("_MainTex%s" % k, ""), True)
        if img:
            texs.append((img, "Tex %s UV" % k, [("Color", "Tex %s" % k), ("Alpha", "Tex %s Alpha" % k)], "Linear", "REPEAT"))
    if texs:
        link_in(t, multi_box(t, "Lerp Maps", ["Tex 02 UV", "Tex 03 UV"], [("Tex 02", "RGBA"), ("Tex 02 Alpha", "FLOAT"),
                                                                          ("Tex 03", "RGBA"), ("Tex 03 Alpha", "FLOAT")], texs, -2000, by), g, "Lerp Maps")
        vals = {"Lerp Tex Ramp": True, "Main Tex Luminance": fl.get("_MainTexLuminanceWeight", 0.0)}
        for k in ("02", "03"):
            vals["Lerp %s Scale" % k] = tex_st(js, "_MainTex%s" % k)[0]
            vals["Lerp %s Channel" % k] = int(fl.get("_MainTex%sColorChannel" % k, 0))
            vals["Lerp %s Light" % k] = colr(co, "_MainTex%s_LightColor" % k)
            vals["Lerp %s Dark" % k] = colr(co, "_MainTex%s_DarkColor" % k, (0.0, 0.0, 0.0, 1.0))
            vals["Global Lerp %s" % k] = fl.get("_GlobalLerp%sTex" % k, 0.0)
            for m in range(2, 6):
                vals["Lerp %s Mask %d" % (k, m)] = fl.get("_Lerp%sTex%d" % (k, m), 0.0)
        for k, v in vals.items():
            set_input(g, k, v)
        done = True
    dimg = image(tx.get("_DetailColorMask", ""), True) if on("_UseDetailColorMask") else None
    if dimg:
        dn = uv_image(t, b, dimg, "_DetailColorMask", "UV1" if on("_MainTexUVMode") else "UV0", tex_st(js, "_MainTex"))
        link_in(t, dn.outputs["Color"], g, "Detail Mask Map")
        set_input(g, "Detail Color Mask", True)
        for c in "RGB":
            key = "_Detail%sChannelColor" % c
            set_input(g, "Detail %s Color" % c, colr(co, key))
            set_input(g, "Detail %s Alpha" % c, co.get(key, {"a": 1.0})["a"])
        done = True
    return done


def clip_inputs(mat, t, g, b, js, fl, co, tx, by):
    if fl.get("_UseBumpMap", 0) <= 0.5 or "_BumpMap" not in tx:
        return False
    vals = {"Clip Bump": True, "Texture Line": True, "Texture Line Thickness": fl.get("_TextureLineThickness", 0.6),
            "Texture Line Smoothness": fl.get("_TextureLineSmoothness", 0.1),
            "Texture Line Distance": vec3(co, "_TextureLineDistanceControl", (0.1, 0.6, 1.0)),
            "Texture Line Multiplier": colr(co, "_TextureLineMultiplier", (0.0, 0.0, 0.0, 1.0))}
    for k, v in vals.items():
        set_input(g, k, v)
    return True


def death_inputs(mat, t, g, b, js, fl, co, tx, by):
    img = image(tx.get("_DissolveNoise", ""), True)
    if not img:
        return False
    n = uv_image(t, b, img, "_DissolveNoise", "UV0", tex_st(js, "_DissolveNoise"))
    link_in(t, n.outputs["Color"], g, "Death Noise")
    vals = {"Death Dissolve": True, "Death Dissolve Value": fl.get("_DissolveValue", 0.0),
            "Death Edge Width": fl.get("_DissolveEdgeWidth", 1.1), "Death Edge Color": colr(co, "_DissolveColor"),
            "Death Edge Scaler": fl.get("_DissolveColorScaler", 1.0), "Death Tint Color": colr(co, "_DeathTintColor")}
    for k, v in vals.items():
        set_input(g, k, v)
    return True


ABYSS_TEX = (("_AbyssBaseTex", "Base"), ("_AbyssBaseTex2", "Base 2"), ("_AbyssDetailTex", "Detail"), ("_AbyssDetailColorMask", "Mask"),
             ("_AbyssChargeTex", "Charge"), ("_AbyssChargeTex2", "Charge 2"), ("_AbyssChargeMask", "Charge Mask"))


def abyss_inputs(mat, t, g, b, js, fl, co, tx, by):
    xiu = shader_name(js).endswith("Xiuhcoatl")
    on = lambda k: fl.get(k, 0) > 0.5
    texs = []
    for key, out in ABYSS_TEX:
        img = image(tx.get(key, ""), True)
        if img:
            texs.append((img, out + " UV", [("Color", out), ("Alpha", out + " Alpha")], "Linear", "REPEAT"))
    have = {x[2][0][1] for x in texs}
    if not texs:
        return False
    outs = []
    for key, out in ABYSS_TEX:
        outs += [(out, "RGBA"), (out + " Alpha", "FLOAT")]
    link_in(t, multi_box(t, "Abyss Maps", [o + " UV" for k, o in ABYSS_TEX], outs, texs, -2000, by), g, "Abyss Maps")
    am = image(tx.get("_AbyssAreaMask", ""), True)
    if am:
        an = uv_image(t, b, am, "_AbyssAreaMask", "UV0", tex_st(js, "_MainTex"))
        link_in(t, an.outputs["Color"], g, "Abyss Area Mask")
        link_in(t, an.outputs["Alpha"], g, "Abyss Area Mask Alpha")
    if "_MainTex" not in tx:
        set_input(g, "Main Tex", (1.0, 1.0, 1.0, 1.0))
        set_input(g, "Main Alpha", 1.0)
    i = lambda k, d=0: int(fl.get(k, d))
    bs, bo = tex_st(js, "_AbyssBaseTex")
    b2s, b2o = tex_st(js, "_AbyssBaseTex2")
    ms, mo = tex_st(js, "_AbyssDetailColorMask")
    cs, coff = tex_st(js, "_AbyssChargeTex")
    c2s, c2o = tex_st(js, "_AbyssChargeTex2")
    vals = {"Abyss": True, "Abyss Mode": 1 if xiu else 0, "Abyss Global Lerp": fl.get("_AbyssGlobalLerp", 0.0),
            "Abyss Desaturate": fl.get("_CharacterColorDesaturate", 0.0), "Abyss Color Tint": colr(co, "_CharacterColorTint"),
            "Abyss Skip Emission": on("_AbyssSkipEmissionPart"), "Abyss Area Channel": i("_AbyssAreaMaskChannelSwitch"),
            "Abyss Base": on("_AbyssBaseTexToggle") and "Base" in have,
            "Abyss Base Tiling": vec3(co, "_AbyssBaseTexTiling", (1.0, 1.0, 1.0)), "Abyss Base Speed": vec3(co, "_AbyssBaseTexSpeed"),
            "Abyss Base Fade": fl.get("_AbyssBaseTexTriplanarFade", 3.0), "Abyss Base Channel": i("_AbyssBaseTexChannelSwitch", 4),
            "Abyss Base Tint": colr(co, "_AbyssBaseTexTint"), "Abyss Base Light": colr(co, "_AbyssBaseTexLightColor"),
            "Abyss Base Dark": colr(co, "_AbyssBaseTexDarkColor", (0.0, 0.0, 0.0, 1.0)), "Abyss Base UV": i("_AbyssBaseTexUVSwitch"),
            "Abyss Base Scale": bs, "Abyss Base Offset": bo, "Abyss Base 2 UV": i("_AbyssBaseTex2UVSwitch"),
            "Abyss Base 2 Scale": b2s, "Abyss Base 2 Offset": b2o, "Abyss Base 2 Speed": vec3(co, "_AbyssBaseTex2Speed"),
            "Abyss Distance Tiling": on("_AbyssBaseTexTilingDistanceToggle"),
            "Abyss Distance Scale": fl.get("_AbyssBaseTexTilingDistanceScale", 1.0),
            "Abyss Distance": fl.get("_AbyssBaseTexTilingDistance", 0.0),
            "Abyss Distance Fade": fl.get("_AbyssBaseTexTilingDistanceFade", 1.0),
            "Abyss Blend Channel": i("_BlendMaskVerColChannelSwitch", 1),
            "Abyss Blend Weight": fl.get("_BlendWeight", 0.0) if xiu and "Base 2" in have else 0.0,
            "Abyss Detail": on("_AbyssDetailTexToggle") and "Detail" in have,
            "Abyss Detail Tiling": vec3(co, "_AbyssDetailTexTiling", (1.0, 1.0, 1.0)),
            "Abyss Detail Speed": vec3(co, "_AbyssDetailTexSpeed"), "Abyss Detail Fade": fl.get("_AbyssDetailTexTriplanarFade", 3.0),
            "Abyss Detail Channel": i("_AbyssDetailTexChannelSwitch"), "Abyss Detail Tint": colr(co, "_AbyssDetailTexTint"),
            "Abyss Detail Multiply": on("_AbyssDetailTexBlendMode"),
            "Abyss Transform Scale": vec3(co, "_TransformScale", (1.0, 1.0, 1.0))[0] if xiu else 1.0,
            "Abyss Detail Mask": on("_AbyssDetailColorMaskToggle") and "Mask" in have,
            "Abyss Mask UV Mode": i("_AbyssDetailColorMaskUVMode"), "Abyss Mask Scale": ms, "Abyss Mask Offset": mo,
            "Abyss Mask Speed": vec3(co, "_AbyssDetailColorMaskSpeed"), "Abyss Mask Channel": i("_AbyssDetailColorMaskChannelSwitch"),
            "Abyss Charge": xiu and on("_AbyssChargeToggle") and "Charge" in have, "Abyss Charge UV": i("_AbyssChargeTexUVSwitch"),
            "Abyss Charge Scale": cs, "Abyss Charge Offset": coff, "Abyss Charge 2 UV": i("_AbyssChargeTex2UVSwitch"),
            "Abyss Charge 2 Scale": c2s, "Abyss Charge 2 Offset": c2o,
            "Abyss Charge Blend Channel": i("_ChargeBlendMaskVerColChannelSwitch", 1),
            "Abyss Charge Blend Weight": fl.get("_ChargeBlendWeight", 0.0) if "Charge 2" in have else 0.0,
            "Abyss Charge Light": colr(co, "_AbyssChargeTexLightColor"),
            "Abyss Charge Dark": colr(co, "_AbyssChargeTexDarkColor", (0.0, 0.0, 0.0, 1.0)),
            "Abyss Charge Mask Channel": i("_AbyssChargeMaskChannelSwitch", 1), "Abyss Charge Rim Mask": on("_AbyssChargeRimMaskToggle"),
            "Abyss Charge Rim Range": fl.get("_AbyssChargeRimMaskRange", 0.5),
            "Abyss Charge Rim Fade": fl.get("_AbyssChargeRimMaskEdgeFade", 0.5), "Abyss Charge Flow": on("_AbyssChargeFlowToggle"),
            "Abyss Charge Flow By Value": on("_AbyssChargeFlowByValueToggle"),
            "Abyss Charge Flow Value": fl.get("_AbyssChargeFlowValue", 0.0), "Abyss Charge Flow Speed": fl.get("_AbyssChargeFlowSpeed", 0.0),
            "Abyss Charge Flow Channel": i("_AbyssChargeFlowTexChannelSwitch", 2),
            "Abyss Charge Flow Tiling": fl.get("_AbyssChargeFlowTiling", 1.0), "Abyss Charge Flow Range": fl.get("_AbyssChargeFlowRange", 0.0),
            "Abyss Charge Flow Softness": fl.get("_AbyssChargeFlowSoftness", 1.0),
            "Abyss Height Color": on("_AbyssHeightLerpColorToggle"), "Abyss Height Mode": i("_AbyssLerpColorMode"),
            "Abyss Height Offset": fl.get("_CharaHeightOffset", 0.0), "Abyss Top Range": fl.get("_AbyssLerpColorTopRange", 0.6),
            "Abyss Top Fade": fl.get("_AbyssLerpColorTopEdgeFade", 0.0), "Abyss Top Color": colr(co, "_AbyssLerpColorTopColor"),
            "Abyss Middle Color": colr(co, "_AbyssLerpColorMiddleColor"),
            "Abyss Bottom Range": fl.get("_AbyssLerpColorBottomRange", 0.3),
            "Abyss Bottom Fade": fl.get("_AbyssLerpColorBottomEdgeFade", 0.0), "Abyss Bottom Color": colr(co, "_AbyssLerpColorBottomColor"),
            "Abyss Rim": on("_AbyssRimColorToggle"), "Abyss Rim Color": colr(co, "_AbyssRimColor"),
            "Abyss Rim Width": fl.get("_AbyssRimWidth", 0.5), "Abyss Rim Fade": fl.get("_AbyssRimEdgeFade", 0.5)}
    if xiu:
        vals["AO Remap"] = 0.0
    for k, v in vals.items():
        set_input(g, k, v)
    return True


UVMOVE_KEYS = (("Noise", "_NoiseTex01", "_NoiseTex01"), ("Base", "_BaseTex", "_BaseTex"), ("Mask", "_MaskTexture", "_MaskTex"),
               ("Mask 2", "_MaskTexture02", "_MaskTex02"))


def fade_vals(fl):
    on = lambda k: fl.get(k, 0) > 0.5
    return {"Distance Fade": on("_AlphaFadeByDistanceToggle"), "Fade Distance": fl.get("_AlphaFadeDistance", 2.0),
            "Fade Offset": fl.get("_AlphaFadeOffset", 0.0),
            "Fade Invert": on("_AlphaFadeDistanceInvertToggle") or on("_DistanceInvert"),
            "Fade Two Way": on("_AlphaFadeDistanceTwoWayToggle"), "Fade Distance Two Way": fl.get("_AlphaFadeDistanceTwoWay", 1000.0),
            "Fade Offset Two Way": fl.get("_AlphaFadeOffsetTwoWay", 0.0)}


def particle_blend(mat, fl):
    src, dst = fl.get("_SrcBlendMode", 5), fl.get("_DstBlendMode", 10)
    mode = 2 if (src, dst) == (1, 0) else 1 if dst == 1 else 0
    cull = fl.get("_Cull", 0)
    mat.surface_render_method = "DITHERED" if mode == 2 else "BLENDED"
    mat.use_backface_culling = cull == 2
    mat.use_transparency_overlap = True
    return mode, cull == 1


UVMOVE_NEW_KEYS = (("Noise", "_NoiseTex", "_NoiseTex"), ("Base", "_BaseTex", "_BaseTex"), ("Mask", "_MaskTex", "_MaskTex"),
                   ("Mask 2", "_MaskTexture02", "_MaskTex02"))


def build_hand_effect(mat, js, fl, co, tx):
    texs = []
    main = image(tx.get("_MainTex", ""), True)
    if main:
        for k in range(1, 6):
            texs.append((main, "Tex %d UV" % k, [("Color", "Tex %d" % k), ("Alpha", "Tex %d Alpha" % k)], "Linear", "REPEAT"))
    mask = image(tx.get("_Mask", ""), True)
    if mask:
        texs.append((mask, "Mask UV", [("Color", "Mask")], "Linear", "REPEAT"))
    g = effect_node(mat, "GI Hand Effect", "Hand Maps", ["Tex %d UV" % k for k in range(1, 6)] + ["Mask UV"], list(HAND_MAPS), texs)
    vals = {}
    for k in range(1, 6):
        st = co.get("_Tex%02d_UV" % k)
        vals["Tex %d Scale" % k] = (st["r"], st["g"], 0.0) if st else (1.0, 1.0, 0.0)
        vals["Tex %d Offset" % k] = (st["b"], st["a"], 0.0) if st else (0.0, 0.0, 0.0)
        vals["Tex %d Speed" % k] = (fl.get("_Tex%02d_Speed_U" % k, 0.0), fl.get("_Tex%02d_Speed_V" % k, 0.0), 0.0)
    vals["Mask Scale"], vals["Mask Offset"] = tex_st(js, "_Mask")
    mode, cull_front = particle_blend(mat, fl)
    vals.update({"Mask Speed U": fl.get("_Mask_Speed_U", 0.0), "Fresnel Color": colr(co, "_FresnelColor", (0.0, 0.0, 0.0, 1.0)),
                 "Fresnel Scale": fl.get("_FresnelScale", 0.0), "Fresnel Power": fl.get("_FresnelPower", 5.0),
                 "Shadow Color": colr(co, "_ShadowColor", (0.0, 0.0, 0.0, 1.0)), "Line Color": colr(co, "_LineColor"),
                 "Light Color": colr(co, "_LightColor"), "Shadow Width": fl.get("_ShadowWidth", 0.5),
                 "Top Mask Range": fl.get("_TopMaskRange", 0.0), "Top Line Range": fl.get("_TopLineRange", 0.0),
                 "Down Mask Range": fl.get("_DownMaskRange", 0.0), "Gradient Power": fl.get("_GradientPower", 1.0),
                 "Gradient Scale": fl.get("_GradientScale", 1.0), "Blend Mode": mode, "Cull Front": cull_front})
    for k, v in vals.items():
        set_input(g, k, v)
    mat["gi_feat"] = "Hand Effect"
    return {"mode": "hand_effect", "textures": [x[0].name for x in texs]}


def build_uv_move(mat, js, fl, co, tx):
    one = shader_name(js).endswith("/UVmove_New")
    keys = UVMOVE_NEW_KEYS if one else UVMOVE_KEYS
    texs = []
    for p, key, sp in keys:
        img = image(tx[key], p != "Base") if key in tx else None
        clamp = fl.get(key + "_ClampU", 0) > 0.5 or fl.get(key + "_ClampV", 0) > 0.5
        if img:
            texs.append((img, p + " UV", [("Color", p), ("Alpha", p + " Alpha")], "Linear", "EXTEND" if clamp else "REPEAT"))
    outs = []
    for p, key, sp in keys:
        outs += [(p, "RGBA"), (p + " Alpha", "FLOAT")]
    g = effect_node(mat, "GI UV Move", "UV Move Maps", [p + " UV" for p, k, s in keys], outs, texs)
    have = {x[1].replace(" UV", "") for x in texs}
    co_node = g.inputs["UV Move Maps"].links[0].from_node
    for p, key, sp in keys:
        if p not in have:
            fill_white(co_node, [p, p + " Alpha"])
    on = lambda k: fl.get(k, 0) > 0.5
    users = mesh_users(mat)
    vals = {"Noise Channel": int(fl.get("_NoiseTex01ChannelToggle", 0)),
            "Base Color Channel": int(fl.get("_BaseTexColorChannelToggle", 0)),
            "Base Alpha Channel": int(fl.get("_BaseTexAlphaChannelToggle", 0)), "Base Alpha Scaler": fl.get("_BaseTexAlphaScaler", 1.0),
            "Mask Channel": int(fl.get("_MaskTexChannelToggle", 0)), "Mask Scaler": fl.get("_MaskTexScaler", 1.0),
            "Mask 2 Channel": int(fl.get("_MaskTex02ChannelToggle", 0)), "Mask 2 Scaler": fl.get("_MaskTex02Scaler", 1.0),
            "Noise On Mask 2": fl.get("_NoiseIntensityOnMask02", 0.0), "Masks Add": on("_2MaskTexBlendModeToggle"),
            "Use Mask": True, "Use Mask 2": True, "Noise On Base": 1.0}
    if one:
        vals.update({"Noise Channel": int(fl.get("_NoiseTexChannelSwitch", 0)),
                     "Base Color Channel": int(fl.get("_BaseTexColorChannelSwitch", 0)),
                     "Base Alpha Channel": int(fl.get("_BaseTexAlphaChannelSwitch", 0)),
                     "Base Alpha Scaler": fl.get("_BaseTexAlphaBrightness", 1.0),
                     "Mask Channel": int(fl.get("_MaskTexChannelSwitch", 2)), "Mask Scaler": fl.get("_MaskTexBrightness", 1.0),
                     "Use Mask": on("_MaskTexToggle"), "Use Mask 2": False,
                     "Noise On Base": fl.get("_NoiseIntensityOnBaseTex", 1.0)})
    mode, cull_front = particle_blend(mat, fl)
    vals.update({"Use Noise": on("_NoiseTexToggle") and "Noise" in have, "Noise Brightness": fl.get("_Noise_Brightness", 0.0),
                 "Noise Add": fl.get("_Noise_Offset", 0.0), "Noise On Mask": fl.get("_NoiseIntensityOnMask", 0.0),
                 "Mask Alpha Add": on("_MaskTexBlendModeToggle"),
                 "Main Color": colr(co, "_MainColor"), "Main Color Alpha": co.get("_MainColor", {"a": 1.0})["a"],
                 "Color Brightness": fl.get("_ColorBrightness", 1.0), "Alpha Brightness": fl.get("_AlphaBrightness", 1.0),
                 "Alpha": fl.get("_Alpha", 1.0), "Day Color": colr(co, "_DayColor"), "Day Alpha": co.get("_DayColor", {"a": 1.0})["a"],
                 "Use Vertex Color": any(len(o.data.color_attributes) for o in users),
                 "Soft Edge": on("_AlphaSoftedgeToggle"), "Soft Edge Two Side": on("_AlphaSoftedgeTwoSideToggle"),
                 "Soft Edge Scale": fl.get("_AlphaSoftedgeScale", 1.0), "Soft Edge Power": fl.get("_AlphaSoftedgePower", 1.0),
                 "Blend Mode": mode, "Cull Front": cull_front})
    vals.update(fade_vals(fl))
    for p, key, sp in keys:
        vals[p + " Scale"], vals[p + " Offset"] = tex_st(js, key)
        vals[p + " Speed"] = (fl.get(sp + "_Uspeed", 0.0), fl.get(sp + "_Vspeed", 0.0), 0.0)
        vals[p + " Flip U"] = on(sp + "_FlipU")
        vals[p + " Flip V"] = on(sp + "_FlipV")
        vals[p + " Swap UV"] = on(sp + "_SwapUV")
    for k, v in vals.items():
        set_input(g, k, v)
    mat["gi_feat"] = "UV Move"
    return {"mode": "uv_move", "textures": [x[0].name for x in texs]}


SKK_TEX = (("_BaseTex", "Base UV", [("Color", "Base"), ("Alpha", "Base Alpha")], False),
           ("_EnhanceMaskTex", "Base UV", [("Color", "Enhance"), ("Alpha", "Enhance Alpha")], True),
           ("_ScreenTex", "Screen UV", [("Color", "Screen")], True),
           ("_GlitterOffsetTex", "Glitter Offset UV", [("Color", "Glitter Offset")], True),
           ("_GlitterTex", "Glitter UV", [("Color", "Glitter")], True))


def build_skk(mat, js, fl, co, tx):
    texs = []
    for key, uv_in, links, nc in SKK_TEX:
        img = image(tx[key], nc) if key in tx else None
        if img:
            texs.append((img, uv_in, links, "Linear", "REPEAT"))
    g = effect_node(mat, "GI Weapon SKK", "SKK Maps", ["Base UV", "Glitter Offset UV", "Screen UV", "Glitter UV"],
                    [("Base", "RGBA"), ("Base Alpha", "FLOAT"), ("Enhance", "RGBA"), ("Enhance Alpha", "FLOAT"), ("Screen", "RGBA"),
                     ("Glitter Offset", "RGBA"), ("Glitter", "RGBA")], texs)
    co_node = g.inputs["SKK Maps"].links[0].from_node
    have = {l[1] for x in texs for l in x[2]}
    fill_white(co_node, [n for n in ("Base", "Base Alpha", "Screen", "Glitter Offset", "Glitter") if n not in have])
    on = lambda k: fl.get(k, 0) > 0.5
    bs, bo = tex_st(js, "_BaseTex")
    ss, so = tex_st(js, "_ScreenTex")
    gs, go_ = tex_st(js, "_GlitterTex")
    os_, oo = tex_st(js, "_GlitterOffsetTex")
    vals = {"SKK Main Color": colr(co, "_MainColor"), "SKK Use Base": on("_UseBaseTexture"), "SKK Base Scale": bs, "SKK Base Offset": bo,
            "SKK Enhance Color": colr(co, "_EnhanceColor"), "SKK Enhance Channel": int(fl.get("_EnhanceMaskTexChannelSwitch", 0)),
            "SKK Use Screen": on("_UseScreenTexture"), "SKK Screen Scale": ss, "SKK Screen Speed": so,
            "SKK Base Color Dark": colr(co, "_BaseColorDark"), "SKK Base Color Light": colr(co, "_BaseColorLight"),
            "SKK Lerp Axis": int(fl.get("_LerpColorDir", 2)), "SKK Lerp Color Dark": colr(co, "_LerpColorDark"),
            "SKK Lerp Color Light": colr(co, "_LerpColorLight"), "SKK Ramp Scale": fl.get("_RampScale", 1.0),
            "SKK Ramp Offset": fl.get("_RampOffset", 0.0), "SKK Ramp Mirror": fl.get("_RampMirror", 1.0),
            "SKK Overlay Intensity": fl.get("_ScreenOverlayIntensity", 0.0), "SKK Use Glitter": on("_UseGlitterTexture"),
            "SKK Glitter Scale": gs, "SKK Glitter Speed": go_, "SKK Glitter Color": colr(co, "_GlitterColor"),
            "SKK Glitter Intensity": fl.get("_GlitterAddIntensity", 0.0), "SKK Use Glitter Offset": on("_UseGlitterOffsetTex"),
            "SKK Glitter Offset Scale": os_, "SKK Glitter Offset Offset": oo}
    for k, v in vals.items():
        set_input(g, k, v)
    mat.use_backface_culling = fl.get("_CullMode", 2) == 2
    mat["gi_feat"] = "SKK"
    return {"mode": "weapon_skk", "textures": [x[0].name for x in texs]}


def white_main(g, tx):
    if "_MainTex" not in tx:
        set_input(g, "Main Tex", (1.0, 1.0, 1.0, 1.0))
        set_input(g, "Main Alpha", 1.0)


def fresnel_vals(fl, co):
    fa = fl.get("_FresnelAlpha", 0.0)
    return {"Fresnel": fl.get("_EnableFresnel", 0) > 0.5, "Fresnel Color": colr(co, "_FresnelColor"),
            "Fresnel Scale": fl.get("_FresnelScale", 1.0), "Fresnel Power": fl.get("_FresnelPower", 5.0),
            "Fresnel Additive": fl.get("_FresnelColorAdditive", 0) > 0.5, "Fresnel Invert": fl.get("_FresnelInvert", 0) > 0.5,
            "Fresnel Alpha": 0.5 < fa < 2.5}


def fp_inputs(mat, t, g, b, js, fl, co, tx, by):
    on = lambda k: fl.get(k, 0) > 0.5
    vals = {}
    if on("_UseCharacterNbrSpecular"):
        img = image(tx.get("_NbrParallaxTex", ""), True)
        if img:
            link_in(t, closure_box(t, img, "Nbr Maps", -2000, by, "Linear", "REPEAT"), g, "Nbr Maps")
        vals.update({"Nbr Specular": True, "Nbr Roughness": fl.get("_NbrSpecularRoughness", 0.5),
                     "Nbr Specular Scale": fl.get("_NbrSpecularScale", 0.5),
                     "Nbr Main Spec Color": colr(co, "_NbrMainSpecularColor", (0.0, 0.0, 0.0, 1.0)),
                     "Nbr Specular Range": fl.get("_NbrSpecularRange", 1.0), "Nbr Dir Scale": fl.get("_NbrSpecularDirScale", 0.0),
                     "Nbr Intensity": fl.get("_NbrSpecularIntensity", 0.0), "Nbr Specular Color": colr(co, "_NbrSpecularColor"),
                     "Nbr MatCap": on("_UseMatCapReflection") and bool(img),
                     "Nbr MatCap Tiling": fl.get("_MatCapSpecularRefTiling", 1.0),
                     "Nbr MatCap Scale": fl.get("_MatCapSpecularRefScale", 0.0),
                     "Nbr MatCap Color": colr(co, "_MatCapSpecularRefColor"), "Nbr Ref Scale": fl.get("_NbrSpecularRefScale", 0.5)})
    if on("_EnableColorBlend_CopyID_1"):
        img = image(tx.get("_ParallaxTex", ""), True)
        if img:
            link_in(t, closure_box(t, img, "Parallax Map", -2000, by - 700, "Linear", "REPEAT"), g, "Parallax Map")
        ps, po = tex_st(js, "_ParallaxTex")
        pch = int(fl.get("_ParallaxTexColorChannelSwitch", 0))
        vals.update({"Color Blend Copy ID 1": True, "Color Blend": True, "Parallax": on("_EnableParallax") and bool(img),
                     "Parallax Tint": colr(co, "_ParallaxTint"), "Parallax Scale": ps, "Parallax Offset": po,
                     "Parallax Height": fl.get("_ParallaxHeight", 0.1), "Parallax Channel": pch if 0 <= pch <= 4 else 0,
                     "Parallax Blend Amount": fl.get("_ParallaxBlendAmount", 0.0), "Color Blend Mode": int(fl.get("_BlendMode", 0)),
                     "Color Blend Amount": 0.0 if on("_UseInput") else fl.get("_Alpha", 0.0),
                     "Copy ID 1 Mode": int(fl.get("_BlendMode_CopyID_1", 0)), "Copy ID 1 Use Input": on("_UseInput_CopyID_1"),
                     "Copy ID 1 Amount": fl.get("_Alpha_CopyID_1", 0.0)})
        vals.update(fresnel_vals(fl, co))
    for k, v in vals.items():
        set_input(g, k, v)
    return bool(vals)


def watcher_inputs(mat, t, g, b, js, fl, co, tx, by):
    on = lambda k: fl.get(k, 0) > 0.5
    if on("_UseMaterialMasksTex"):
        mask_ids(t, g, b, js, fl, co, tx, None)
    vals = fresnel_vals(fl, co)
    vals.update({"Effect Blend": on("_EnableEffectBlend"), "Effect Blend Mode": int(fl.get("_EffectBlendTypeSwitch", 0)),
                 "Effect Blend Opacity": fl.get("_EffectBlendOpacity", 1.0),
                 "Effect Blend Channel": int(fl.get("_VertexColorMaskSwitch", 0))})
    vals.update(starflow_vals(t, g, fl, co, tx, by, True))
    for k, v in vals.items():
        set_input(g, k, v)
    return True


def starflow_vals(t, g, fl, co, tx, by, watcher):
    star = image(tx.get("_StarflowTex", ""), True) if fl.get("_EnableStarflow", 0) > 0.5 else None
    vals = {}
    if star:
        texs = [(star, "Star 1 UV", [("Color", "Star 1"), ("Alpha", "Star 1 Alpha")], "Linear", "REPEAT"),
                (star, "Star 2 UV", [("Color", "Star 2"), ("Alpha", "Star 2 Alpha")], "Linear", "REPEAT")]
        nz = image(tx.get("_StarflowNoise", ""), True)
        if nz:
            texs.append((nz, "Noise UV", [("Color", "Noise")], "Linear", "REPEAT"))
        box = multi_box(t, "Starflow Maps", ["Star 1 UV", "Star 2 UV", "Noise UV"],
                        [("Star 1", "RGBA"), ("Star 1 Alpha", "FLOAT"), ("Star 2", "RGBA"), ("Star 2 Alpha", "FLOAT"), ("Noise", "RGBA")],
                        texs, -2000, by)
        if not nz:
            fill_white(box.node, ["Noise"])
        link_in(t, box, g, "Starflow Maps")
        st = co.get("_StarflowTexST") or {"r": 1.0, "g": 1.0, "b": 0.0, "a": 0.0}
        ns = co.get("_StarflowNoiseST") or {"r": 1.0, "g": 1.0, "b": 0.0, "a": 0.0}
        sp = lambda k: (lambda v: (v["r"], v["g"], 0.0))(co.get(k) or {"r": 0.0, "g": 0.0})
        uvm = int(fl.get("_StarflowTexUVSwitch", 0))
        vals.update({"Starflow": True, "Starflow UV": min(uvm, 1) if watcher else min(uvm, 3), "Starflow Band": watcher,
                     "Starflow Scale": (st["r"], st["g"], 0.0), "Starflow Offset": (st["b"], st["a"], 0.0),
                     "Starflow Speed 1": sp("_StarflowSpeed1"), "Starflow Speed 2": sp("_StarflowSpeed2"),
                     "Starflow Channel 1": int(fl.get("_StarflowTexChannelSwitch1", 0)),
                     "Starflow Channel 2": int(fl.get("_StarflowTexChannelSwitch2", 0)),
                     "Starflow Strength": fl.get("_StarflowStrength", 1.0), "Starflow Clamp": fl.get("_StarflowClamp", 0.0),
                     "Starflow Noise Scale": (ns["r"], ns["g"], 0.0), "Starflow Noise Offset": (ns["b"], ns["a"], 0.0),
                     "Starflow Noise Speed": sp("_StarNoiseSpeed"), "Starflow Noise Pow": fl.get("_StarNoisePow", 0.5),
                     "Starflow Color 1": colr(co, "_StarColor1"), "Starflow Color 2": colr(co, "_StarColor2")})
    return vals


def starflow_prop_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Starflow Maps" not in g.inputs or g.inputs["Starflow Maps"].is_linked or _sh(shader_name(js), STAGES_SHADERS):
        return False
    vals = starflow_vals(t, g, fl, co, tx, by - 3000, False)
    put_vals(g, vals)
    return bool(vals)


def tint_blend_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Tint Blend" not in g.inputs:
        return False
    kw = mat_keywords(js)
    vals = spec_vals(TINT_BLEND_SPEC, js, fl, co)
    vals["Tint Blend"] = ("ENABLE_EFFECT_BLEND_ON" in kw) if kw else fl.get("_EnableEffectBlend", 0) > 0.5
    put_vals(g, vals)
    return vals["Tint Blend"]


def magnetic_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Magnetic Maps" not in g.inputs:
        return False
    for key, label, uvn, out, nc, y in (("_MagneticTex", "Magnetic Maps", "Magnetic UV", "Magnetic", False, by - 4600),
                                        ("_MagneticWarpTex", "Magnetic Warp", "Warp UV", "Warp", True, by - 5000)):
        img = image(tx.get(key, ""), nc)
        texs = [(img, uvn, [("Color", out)], "Linear", "REPEAT")] if img else []
        box = multi_box(t, label, [uvn], [(out, "RGBA")], texs, -2000, y)
        if not img:
            fill_white(box.node, [out])
        link_in(t, box, g, label)
    kw = mat_keywords(js)
    vals = spec_vals(MAGNETIC_SPEC, js, fl, co)
    vals["Magnetic"] = ("ENABLE_CHARACTER_MAGNETIC_ON" in kw) if kw else fl.get("_UseCharacterMagnetic", 0) > 0.5
    put_vals(g, vals)
    return vals["Magnetic"]


def material_mask_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Material Mask" not in g.inputs or g.inputs["Material Mask"].is_linked or fl.get("_UseMaterialMasksTex", 0) < 0.5:
        return False
    if "MATERIAL_MASK" not in mat_keywords(js) and mat_keywords(js):
        return False
    uvm = "UV1" if fl.get("_MaterialMasksUvMode", 0) > 0.5 or fl.get("_MainTexUVMode", 0) > 0.5 else None
    if not mask_ids(t, g, b, js, fl, co, tx, uvm):
        return False
    if "_SpecOpacity" in fl:
        for k in range(1, 6):
            set_input(g, "Spec Opacity %d" % k, fl["_SpecOpacity"])
    return True


def cutoff_mask_on(js, fl, tx):
    kw = mat_keywords(js)
    on = ("ENABLE_MASK_TEX_ON" in kw) if kw else fl.get("_EnableMaskTex", 0) > 0.5
    return on and "_MaskTexBrightness" in fl and bool(tx.get("_MaskTex")) and bool(image(tx["_MaskTex"], True))


def cutoff_mask_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Cutoff Mask Maps" not in g.inputs:
        return False
    img = image(tx.get("_MaskTex", ""), True)
    texs = [(img, "Mask Coords", [("Color", "Cutoff Mask"), ("Alpha", "Cutoff Mask Alpha")], "Linear", "REPEAT")] if img else []
    box = multi_box(t, "Cutoff Mask Maps", ["Mask Coords"], list(CUTMASK_MAPS), texs, -2000, by - 4600)
    link_in(t, box, g, "Cutoff Mask Maps")
    vals = spec_vals(CUTMASK_SPEC, js, fl, co)
    vals["Cutoff Mask"] = cutoff_mask_on(js, fl, tx)
    put_vals(g, vals)
    return vals["Cutoff Mask"]


def dissolve_lerp_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Dissolve Lerp Maps" not in g.inputs:
        return False
    texs = []
    for key, links, nc in (("_BaseOneTexture", [("Color", "Base One"), ("Alpha", "Base One Alpha")], False),
                           ("_BaseOneRamp", [("Color", "Base One Ramp"), ("Alpha", "Base One Ramp Alpha")], False),
                           ("_DirectionDissolveTex", [("Color", "Lerp Noise"), ("Alpha", "Lerp Noise Alpha")], True)):
        img = image(tx.get(key, ""), nc)
        if img:
            uvn = {"_BaseOneTexture": "Base One Coords", "_BaseOneRamp": "Ramp Coords"}.get(key, "Lerp Coords")
            texs.append((img, uvn, links, "Linear", "REPEAT"))
    box = multi_box(t, "Dissolve Lerp Maps", ["Base One Coords", "Ramp Coords", "Lerp Coords"], list(DLERP_MAPS), texs, -2000,
                    by - 4400)
    link_in(t, box, g, "Dissolve Lerp Maps")
    kw = mat_keywords(js)
    vals = spec_vals(DLERP_SPEC, js, fl, co)
    zw = lambda k, d: (co[k].get("b", d[0]), co[k].get("a", d[1]), 0.0) if k in co else (d[0], d[1], 0.0)
    vals["Lerp Edge Color Ramp"] = zw("_DirectionDissolveEdgeColorRamp", (1.0, 0.0))
    vals["Lerp Edge Alpha Ramp"] = zw("_DirectionDissolveEdgeAlphaRamp", (1.0, 0.0))
    vals["Lerp Mask Ramp"] = zw("_DirectionMaskRamp", (1.0, 0.0))
    md = co.get("_DirectionMaskDir")
    vals["Lerp Mask Dir"] = (md.get("r", 0.0), md.get("g", 1.0), md.get("b", 0.0)) if md else (0.0, 1.0, 0.0)
    on = lambda k, f: (k in kw) if kw else fl.get(f, 0) > 0.5
    vals["Dissolve Lerp"] = on("ENABLE_DIRECTION_DISSOLVE_ON", "_EnableDirectionDissolve") and on("ENABLE_BASE_ONE_ON", "_EnableBaseOne")
    put_vals(g, vals)
    return vals["Dissolve Lerp"]


def track_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Track Maps" not in g.inputs:
        return False
    texs = []
    for key, links, nc in (("_TrackMainTex", [("Color", "Track Main")], False),
                           ("_TrackLightmapTex", [("Color", "Track LightMap"), ("Alpha", "Track LightMap Alpha")], True),
                           ("_TrackNormalTex", [("Color", "Track Normal")], True)):
        img = image(tx.get(key, ""), nc)
        if img:
            texs.append((img, "Track UV", links, "Linear", "REPEAT"))
    box = multi_box(t, "Track Maps", ["Track UV"], list(TRACK_MAPS), texs, -2000, by - 4200)
    link_in(t, box, g, "Track Maps")
    kw = mat_keywords(js)
    vals = spec_vals(TRACK_SPEC, js, fl, co)
    vals["Track"] = ("ENABLE_CHARACTER_TRACK_TEX_LERP_ON" in kw) if kw else fl.get("_EnableCharacterTrackTexLerp", 0) > 0.5
    put_vals(g, vals)
    return vals["Track"]


def nbr_prop_inputs(mat, t, g, b, js, fl, co, tx, by):
    sname = shader_name(js)
    if any(stage_hit(sname, sfx) for sfx, fn, feat, sis, aor in MONSTER_STAGES):
        return False
    kw = mat_keywords(js)
    vals = {}
    if "Clip Bump" in g.inputs and flat_bump(fl, tx, kw):
        vals["Clip Bump"] = True
    if "Nbr Maps" in g.inputs and nbr_on(fl, kw) and "_LightMapTex" in tx:
        vals.update(nbr_base(t, g, fl, co, tx, by, False, True))
    if "Emission Ramp Maps" in g.inputs and eramp_on(fl, kw):
        wmt = ("ENABLE_CHARACTER_EMISSION_RAMP_WITH_MAIN_TEX_ON" in kw) if kw else fl.get("_EnableCharacterEmissionRampWithMainTex", 0) > 0.5
        vals.update(emission_ramp(t, g, js, fl, co, tx, by, wmt))
    if not vals:
        return False
    put_vals(g, vals)
    return True


def yuv_eye_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "YUV Eye Maps" not in g.inputs:
        return False
    img = image(tx["_ChromaTex"], True) if tx.get("_ChromaTex") else None
    texs = [(img, "Chroma UV", [("Color", "Chroma"), ("Alpha", "Chroma Alpha")], "Linear", "REPEAT")] if img else []
    box = multi_box(t, "YUV Eye Maps", ["Chroma UV"], list(YUVEYE_MAPS), texs, -2000, by - 3800)
    if not img:
        fill_white(box.node, ["Chroma", "Chroma Alpha"])
    link_in(t, box, g, "YUV Eye Maps")
    kw = mat_keywords(js)
    vals = spec_vals(YUVEYE_SPEC, js, fl, co)
    vals["YUV Eye"] = ("ENABLE_YUV_EYE_BLEND_ON" in kw) if kw else fl.get("_EnableYUVEyeBlend", 0) > 0.5
    put_vals(g, vals)
    return True


def depth_eye_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Depth Eye Maps" not in g.inputs:
        return False
    main, lay = image(tx.get("_MainTex", ""), False), image(tx.get("_LayersTex", ""), True)
    texs = [(main, "Iris UV", [("Color", "Iris"), ("Alpha", "Iris Alpha")], "Linear", "REPEAT")] if main else []
    if lay:
        texs += [(lay, "Iris UV", [("Color", "Star Masks")], "Linear", "REPEAT"), (lay, "Streak UV", [("Color", "Streaks")], "Linear", "REPEAT")]
    link_in(t, multi_box(t, "Depth Eye Maps", ["Iris UV", "Streak UV"], list(DEYE_MAPS), texs, -2000, by - 3800), g, "Depth Eye Maps")
    vals = spec_vals(DEYE_SPEC, js, fl, co)
    kw = mat_keywords(js)
    for k, key in ((1, "ENABLE_CHARACTER_SHINING_ON"), (2, "ENABLE_CHARACTER_SHINING_2_ON")):
        n = "Depth Eye Stars %d " % k
        vals[n + "On"] = (key in kw if kw else vals[n + "On"]) and vals[n + "Density"] > 0.0
    lo, do = co.get("_CausticLightDirectionOffset") or {}, co.get("_DepthCenterOffset") or {}
    vals["Depth Eye Caustic Offset"] = (-lo.get("r", 0.0), -lo.get("b", 0.0), lo.get("g", 0.0))
    vals["Depth Eye Offset Bend"] = do.get("b", 0.0)
    vals["Depth Eye UV Set"] = 2 if mat_has_uv(mat, "UV2") else 0
    vals.update({"Depth Eye": True, "Face": False, "Specular": False, "Metal": False, "Shadow Ramp": False})
    put_vals(g, vals)
    return True


def needs_tone(img):
    import numpy as np
    if img is None or not img.size[0]:
        return False
    px = np.empty(img.size[0] * img.size[1] * img.channels, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(-1, img.channels)[::97]
    if img.channels < 3:
        return True
    keep = px[:, 3] > 0.5 if img.channels > 3 else np.ones(len(px), bool)
    px = px[keep] if keep.any() else px
    return float(px[:, 2].mean()) < 0.03 or float(np.abs(px[:, 0] - px[:, 2]).mean()) < 0.06


def skin_tone_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Skin Tone" not in g.inputs:
        return False
    vals = spec_vals(SKINTONE_SPEC, js, fl, co)
    vals["Skin Tone"] = needs_tone(image(tx.get("_MainTex", ""), False))
    vals["Skin Tone Face"] = "_FaceMapTex" in tx
    vals["Nose Highlight"] = fl.get("_UseNoseHighlight", 0) > 0.5
    if vals["Skin Tone Face"]:
        for n in ("First Shadow", "Cool Shadow", "Color"):
            if n + " 1" in g.inputs:
                v = tuple(g.inputs[n + " 1"].default_value)
                vals.update({"%s %d" % (n, k): v for k in range(2, 6) if "%s %d" % (n, k) in g.inputs})
    agent = bpy.data.collections.get(AGENT)
    tone = model_tone(agent, co, vals["Skin Tone"])
    if agent is not None:
        mark_painted(agent, mat, not vals["Skin Tone"] and tone_match(co))
    if tone:
        vals.update(tone_values(tone))
    mat["gi_skin_outline_lerp"] = fl.get("_SkinTintColorOutlineLerp", 1.0)
    put_vals(g, vals)
    return True


def v2_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "V2 Maps" not in g.inputs:
        return False
    texs, have = [], []
    for key, out in V2_TEX:
        img = image(tx[key], key != "_BaseTexV2") if tx.get(key) else None
        if img:
            texs.append((img, out + " UV", [("Color", out), ("Alpha", out + " Alpha")], "Linear", "REPEAT"))
            have.append(out)
    box = multi_box(t, "V2 Maps", list(V2_UVS), list(V2_MAPS), texs, -2000, by - 3400)
    fill_white(box.node, [n for n, typ in V2_MAPS if n.replace(" Alpha", "") not in have])
    link_in(t, box, g, "V2 Maps")
    vals = spec_vals(V2_SPEC, js, fl, co)
    put_vals(g, vals)
    return True


OLD_LAVA = "miHoYo/Character/Monster_Lava_Liquid"
OLD_LAVA_TEX = (("_LavaTex", "Top", "Linear", "REPEAT"), ("_LavaBottomTex", "Bottom", "Linear", "REPEAT"),
                ("_LavaNormalTex", "Normal", "Linear", "REPEAT"), ("_Matcap", "Matcap", "Linear", "REPEAT"),
                ("_LavaRampTex", "Top Ramp", "Closest", "EXTEND"), ("_LavaBottomRampTex", "Bottom Ramp", "Closest", "EXTEND"),
                ("_DisturbMask", "Disturb", "Linear", "REPEAT"))


def old_lava_inputs(mat, t, g, b, js, fl, co, tx, by):
    texs = []
    for key, out, ip, ext in OLD_LAVA_TEX:
        img = image(tx[key], key == "_LavaNormalTex") if key in tx else None
        if img:
            texs.append((img, out + " UV", [("Color", out), ("Alpha", out + " Alpha")], ip, ext))
    outs = []
    for key, out, ip, ext in OLD_LAVA_TEX:
        outs += [(out, "RGBA"), (out + " Alpha", "FLOAT")]
    link_in(t, multi_box(t, "Lava Maps", [o + " UV" for k, o, i, e in OLD_LAVA_TEX], outs, texs, -2000, by), g, "Lava Maps")
    have = {x[1].replace(" UV", "") for x in texs}
    on = lambda k: fl.get(k, 0) > 0.5

    def c3(k, d=(0.0, 0.0, 0.0)):
        v = co.get(k)
        return (v["r"], v["g"], v["b"]) if v else d
    vals = {"Lava Lit": True, "Lava Normal": on("_EnableLavaNormalTex") and "Normal" in have,
            "Lava Top": on("_EnableLava") and "Top" in have, "Lava Top Ramp": on("_EnableLavaRamp") and "Top Ramp" in have,
            "Lava Bottom": on("_EnableLavaBottom") and "Bottom" in have,
            "Lava Bottom Ramp": on("_EnableLavaBottomRamp") and "Bottom Ramp" in have,
            "Lava Matcap": on("_EnableMatcap") and "Matcap" in have, "Lava Height Color": on("_EnableLerpColor"),
            "Lava Rim": on("_EnableRimColor"), "Lava Disturb Mask": on("_EnableDisturbMask") and "Disturb" in have,
            "Lava Flow Tangent": True}
    L = {"Normal Swap UV": on("_LavaNormalTex_SwapUV"), "Normal Tiling": c3("_LavaNormalTiling", (1.0, 1.0, 1.0)),
         "Normal Offset": c3("_LavaNormalOffset"), "Normal Speed": c3("_LavaNormalSpeed"),
         "Normal Sharpness": fl.get("_NormalTriplanarSamplerFade", 1.0), "Normal Strength": fl.get("_LavaNormalScale", 1.0),
         "Top Channel": int(fl.get("_LavaTexColorChannelSwitch", 1)), "Top Tiling": c3("_LavaTiling", (1.0, 1.0, 1.0)),
         "Top Offset": c3("_LavaOffset"), "Top Speed": c3("_LavaSpeed"), "Top Sharpness": fl.get("_LavaTriplanarSamplerFade", 1.0),
         "Top Skip Y": on("_SkipNormalYLavaTex"), "Top Distort": fl.get("_DisturbLavaTexScale", 0.0), "Top Color": colr(co, "_LavaColor"),
         "Top Alpha": co.get("_LavaColor", {"a": 1.0})["a"], "Top Range": fl.get("_LavaRange", 0.5),
         "Top Edge Fade": fl.get("_LavaEdgeFade", 0.5), "Bottom Channel": int(fl.get("_LavaBottomTexColorChannelSwitch", 1)),
         "Bottom Tiling": c3("_LavaBottomTiling", (1.0, 1.0, 1.0)), "Bottom Offset": c3("_LavaBottomOffset"),
         "Bottom Speed": c3("_LavaBottomSpeed"), "Bottom Sharpness": fl.get("_BottomTriplanarSamplerFade", 1.0),
         "Bottom Distort": fl.get("_DisturbLavaBottomTexScale", 0.0), "Bottom Color": colr(co, "_LavaBottomColor"),
         "Matcap Channel": int(fl.get("_MatcapColorChannelSwitch", 0)), "Matcap Tiling": fl.get("_MatcapTilling", 1.0),
         "Matcap Color": colr(co, "_MatcapColor"), "Height Color": colr(co, "_LerpColor"),
         "Height Range": fl.get("_LerpColorRang", 1.0), "Height Edge Fade": fl.get("_LerpColorEdgeFade", 0.0),
         "Height Offset": fl.get("_LerpColorRangOffset", 0.0), "Rim Color": colr(co, "_RimColor"),
         "Rim Strength": co.get("_RimColor", {"a": 0.0})["a"], "Rim Range": fl.get("_RimColorRang", 1.0),
         "Rim Edge Fade": fl.get("_RimColorEdgeFade", 0.0), "Disturb Mask Channel": int(fl.get("_DisturbMaskChannelSwitch", 0)),
         "Disturb Mask Scale": fl.get("_DisturbMaskScale", 0.0)}
    vals.update({"Lava Liquid " + k: v for k, v in L.items()})
    vals.update({"Light Area": fl.get("_LavaLightArea", 0.5), "Use Vertex Color AO": 0.0})
    for k in range(1, 6):
        vals["Color %d" % k] = (1.0, 1.0, 1.0, 1.0)
    for k, v in vals.items():
        set_input(g, k, v)
    white_main(g, tx)
    return True


def colorblend_inputs(mat, t, g, b, js, fl, co, tx, by):
    texs = []
    noise = image(tx.get("_NoiseTexture", ""), True)
    if noise:
        texs.append((noise, "Noise UV", [("Color", "Noise"), ("Alpha", "Noise Alpha")], "Linear", "REPEAT"))
    mask = image(tx.get("_MaskTexture", ""), True)
    if mask:
        texs.append((mask, "Mask UV", [("Color", "Mask")], "Linear", "REPEAT"))
    box = multi_box(t, "Color Blend UV2 Maps", ["Noise UV", "Mask UV"], [("Noise", "RGBA"), ("Noise Alpha", "FLOAT"), ("Mask", "RGBA")],
                    texs, -2000, by)
    fill_white(box.node, [n for n, ok in (("Mask", mask), ("Noise", noise), ("Noise Alpha", noise)) if not ok])
    link_in(t, box, g, "Color Blend UV2 Maps")

    def sc(k, s, d=(0.0, 0.0, 0.0, 1.0)):
        c = colr(co, k, d)
        return (c[0] * fl.get(s, 1.0), c[1] * fl.get(s, 1.0), c[2] * fl.get(s, 1.0), 1.0)
    ns, no = tex_st(js, "_NoiseTexture")
    ms, mo = tex_st(js, "_MaskTexture")
    vals = {"Color Blend UV2": True, "UV2 Blend Lerp Mode": int(fl.get("_LerpMode", 0)),
            "UV2 Blend Direction": int(fl.get("_DissolveDirection", 0)), "UV2 Blend Inverse": fl.get("_Inverse", 0) > 0.5,
            "UV2 Blend Lerp Value": fl.get("_LerpValue", 0.0), "UV2 Blend Edge": fl.get("_EdgeValue", 0.0),
            "UV2 Blend Soft Edge": fl.get("_SoftEdge", 0.0), "UV2 Blend Noise Scale": ns, "UV2 Blend Noise Offset": no,
            "UV2 Blend Noise Speed": (fl.get("_NoiseSpeedU", 0.0), fl.get("_NoiseSpeedV", 0.0), 0.0),
            "UV2 Blend Noise Channel": int(fl.get("_NoiseTextureChannels", 0)), "UV2 Blend Mask Scale": ms,
            "UV2 Blend Mask Offset": mo, "UV2 Blend Mask Speed": (fl.get("_MaskSpeedU", 0.0), fl.get("_MaskSpeedV", 0.0), 0.0),
            "UV2 Blend Mask Noise": fl.get("_MaskNoiseScale", 0.0), "UV2 Blend Mask R Scale": fl.get("_MaskRScale", 1.0),
            "UV2 Blend Color 1": sc("_UseBlendEmissionColor01", "_UseEmissionScale01", (1.0, 1.0, 1.0, 1.0)),
            "UV2 Blend Color 2": sc("_UseBlendEmissionColor02", "_UseEmissionScale02"),
            "UV2 Blend Mask G Color": sc("_MaskGDarkColor", "_MaskGScale"),
            "UV2 Blend Mask B Color": sc("_MaskBSpecularColor", "_MaskBScale")}
    for k, v in vals.items():
        set_input(g, k, v)
    white_main(g, tx)
    return True


def furina_inputs(mat, t, g, b, js, fl, co, tx, by):
    if fl.get("_UsePatternMode", 0) < 0.5 or not palette_inputs(t, g, js, fl, co, tx, by, pattern=True):
        return False
    lc = co.get("_LerpColor", {"a": 1.0})
    pc = co.get("_PatternColor", {"a": 1.0})
    vals = {"Palette Mode": 1, "Palette Use UV1": True, "Palette Channel": 0, "Palette Lerp Color": colr(co, "_LerpColor"),
            "Palette Lerp Alpha": lc["a"], "Palette Lerp Channel": int(fl.get("_LerpColorMaskChannelSwitch", 2)),
            "Palette Pattern Color": colr(co, "_PatternColor"), "Palette Pattern Alpha": pc["a"],
            "Palette Pattern Channel": int(fl.get("_PatternMaskChannelSwitch", 1)),
            "Palette Pattern Noise": fl.get("_PatternNoiseScale", 0.0)}
    for k, v in vals.items():
        set_input(g, k, v)
    return True


def st_vec(co, key, d=(1.0, 1.0, 0.0, 0.0)):
    v = co.get(key)
    v = (v["r"], v["g"], v["b"], v["a"]) if v else d
    return (v[0], v[1], 0.0), (v[2], v[3], 0.0)


def put_vals(g, vals):
    for k, v in vals.items():
        set_input(g, k, v)


def mat_has_uv(mat, name):
    return any(name in o.data.uv_layers for o in model_objs(col) if o.type == "MESH" and mat.name in [m.name for m in o.data.materials if m])


def nbr_base(t, g, fl, co, tx, by, raw, metal_cut):
    img = image(tx.get("_NbrRefTex", ""), False)
    if img:
        link_in(t, closure_box(t, img, "Nbr Maps", -2000, by - 1400, "Linear", "EXTEND"), g, "Nbr Maps")
    return {"Nbr Specular": True, "Nbr Mode": 1, "Nbr Roughness": fl.get("_NbrRoughness", 0.5),
            "Nbr Specular Scale": fl.get("_NbrScale", 0.5), "Nbr Main Spec Color": colr(co, "_NbrBaseColor", (0.0, 0.0, 0.0, 1.0)),
            "Nbr AO By LightMap G": fl.get("_NbrBaseAOByLightmapG", 0) > 0.5, "Nbr Ref Scale": fl.get("_NbrRefScale", 0.0) if img else 0.0,
            "Nbr MatCap Tiling": fl.get("_NbrRefTiling", 1.0), "Nbr Base Raw Albedo": raw, "Nbr Metal Cut": metal_cut}


CRYSTAL_BOX = [("MatCap", "RGBA"), ("MatCap Alpha", "FLOAT"), ("Cube", "RGBA")]


def crystal_inputs(mat, t, g, b, js, fl, co, tx, by):
    on = lambda k: fl.get(k, 0) > 0.5
    vals = {"Crystal Effect": True, "Crystal Use Input": int(fl.get("_UseInput", 0)), "Crystal Alpha": fl.get("_Alpha", 0.0),
            "Crystal Blend Mode": int(round(fl.get("_BlendMode", 0))), "Crystal HDR Protect": on("_ColorBlendHDRProtect"),
            "Crystal Desaturation": fl.get("_CrystalDesaturation", 0.0), "Crystal Brightness": fl.get("_CrystalBrightness", 1.0),
            "Crystal Normal Scale": fl.get("_NormalScale", 1.0), "Emission Scaler 1": 1.0, "Emission Color 1": (1.0, 1.0, 1.0, 1.0),
            "Emission Fix": fl.get("_EmissionFix", 0) >= 0.5}
    pimg = image(tx.get("_ParallaxTex", ""), True) if on("_EnableParallax") else None
    if pimg:
        link_in(t, closure_box(t, pimg, "Parallax Map", -2000, by, "Linear", "REPEAT"), g, "Parallax Map")
        ps, po = tex_st(js, "_ParallaxTex")
        pch = int(fl.get("_ParallaxTexColorChannelSwitch", 0))
        vals.update({"Crystal Parallax": True, "Parallax Tint": colr(co, "_ParallaxTint"), "Parallax Scale": ps, "Parallax Offset": po,
                     "Parallax Height": fl.get("_ParallaxHeight", 0.1), "Parallax Channel": pch if 0 <= pch <= 4 else 0,
                     "Parallax Blend Amount": fl.get("_ParallaxBlendAmount", 0.0),
                     "Parallax Dispersion": fl.get("_ParallaxDispersion", 0.0), "Parallax View Angle": fl.get("_ParallaxViewAngle", 0.0),
                     "Parallax View Mask": fl.get("_ParallaxViewMask", 0.0)})
    if on("_EnablePBRLighting"):
        vals.update({"Crystal PBR": True, "Crystal Metallic": fl.get("_Metallic", 0.0), "Crystal Roughness": fl.get("_Roughness", 0.5),
                     "Crystal F0": fl.get("_F0", 0.04), "Crystal Spec Color": colr(co, "_SpecCol")})
    mimg = image(tx.get("_MatCap", ""), False) if on("_EnableMatCap") else None
    cimg = image(tx.get("_CubeMap", ""), False) if on("_EnableCubeMap") else None
    if mimg or cimg:
        texs = [(mimg, "MatCap UV", [("Color", "MatCap"), ("Alpha", "MatCap Alpha")], "Linear", "EXTEND")] if mimg else []
        box = multi_box(t, "Crystal Maps", ["MatCap UV", "Cube Dir"], CRYSTAL_BOX, texs, -2000, by - 700)
        if cimg:
            en = t.nodes.new("ShaderNodeTexEnvironment")
            en.label = "_CubeMap"
            en.image = cimg
            en.parent = box.node.parent
            ci = next(n for n in t.nodes if n.bl_idname == "NodeClosureInput" and n.parent == box.node.parent)
            t.links.new(ci.outputs["Cube Dir"], en.inputs["Vector"])
            t.links.new(en.outputs["Color"], box.node.inputs["Cube"])
        link_in(t, box, g, "Crystal Maps")
    vals.update({"Crystal MatCap": bool(mimg), "Crystal MatCap Size": fl.get("_MatCapSize", 1.0),
                 "Crystal MatCap Hue Shift": fl.get("_MatCapHueShift", 0.0), "Crystal MatCap Intensity": fl.get("_MatCapIntensity", 1.0),
                 "Has Cube Map": bool(cimg), "Cube Map Brightness": fl.get("_CubeMapBrightness", 1.0),
                 "Crystal Cube Channel": int(fl.get("_CubeChannelSwitch", 0)), "Crystal Cube Use Light Dir": on("_CubeMapUseLightDir"),
                 "Crystal Fresnel": fl.get("_EnableFresnel", 0.0), "Fresnel Color": colr(co, "_FresnelColor"),
                 "Fresnel Scale": fl.get("_FresnelScale", 1.0), "Fresnel Power": fl.get("_FresnelPower", 5.0),
                 "Fresnel Additive": on("_FresnelColorAdditive"), "Fresnel Invert": on("_FresnelInvert")})
    if on("_UseCharacterNbrBase"):
        vals.update(nbr_base(t, g, fl, co, tx, by, True, False))
    put_vals(g, vals)
    return True


FROZEN_BOX = [("Crack", "RGBA"), ("Crack 2", "RGBA"), ("Impurity Alpha", "FLOAT"), ("Impurity 2 Alpha", "FLOAT"), ("Underlayer", "RGBA")]


def frozen_inputs(mat, t, g, b, js, fl, co, tx, by):
    on = lambda k: fl.get(k, 0) > 0.5
    nsh, cet, und = image(tx.get("_CrackNSH", ""), True), image(tx.get("_CrackEffectTex", ""), True), image(tx.get("_UnderlayerMask", ""), False)
    texs = []
    if nsh:
        texs += [(nsh, "Crack UV", [("Color", "Crack")], "Linear", "REPEAT"), (nsh, "Crack 2 UV", [("Color", "Crack 2")], "Linear", "REPEAT")]
    if cet:
        texs += [(cet, "Impurity UV", [("Alpha", "Impurity Alpha")], "Linear", "REPEAT"),
                 (cet, "Impurity 2 UV", [("Alpha", "Impurity 2 Alpha")], "Linear", "REPEAT")]
    if und:
        texs.append((und, "Underlayer UV", [("Color", "Underlayer")], "Linear", "REPEAT"))
    box = multi_box(t, "Frozen Maps", ["Crack UV", "Crack 2 UV", "Impurity UV", "Impurity 2 UV", "Underlayer UV"], FROZEN_BOX, texs, -2000, by)
    if not nsh:
        for n in ("Crack", "Crack 2"):
            box.node.inputs[n].default_value = (0.5, 0.5, 1.0, 1.0)
    fill_white(box.node, ([] if cet else ["Impurity Alpha", "Impurity 2 Alpha"]) + ([] if und else ["Underlayer"]))
    link_in(t, box, g, "Frozen Maps")
    cs, cof = st_vec(co, "_CrackST")
    us, uo = st_vec(co, "_UnderlayerST")
    ims, imo = st_vec(co, "_CrackImpurityST")
    sm = co.get("_CrackSmoothMinMax", {"r": 0.0, "g": 0.0})
    tr = co.get("_TotalRefractScl", {"r": 0.0, "g": 0.0})
    vals = {"Frozen": True, "Specular": False, "Metal": False, "Shadow Ramp": False,
            "Frozen Crack": on("_EnableIceCrackCalc"), "Frozen UV1 Source": 2 if mat_has_uv(mat, "UV1") else 0,
            "Frozen Crack UV1": on("_CrackNrmUVSet"), "Frozen Crack Scale": cs, "Frozen Crack Offset": cof,
            "Frozen Crack Normal Scale": fl.get("_CrackNrmScl", 0.0), "Frozen Smooth Min": sm["r"], "Frozen Smooth Max": sm["g"],
            "Frozen Tint Lit": colr(co, "_CrackTotalTintLit"), "Frozen Tint Dark": colr(co, "_CrackTotalTintDark", (0.0, 0.0, 0.0, 1.0)),
            "Frozen Total Refract": (tr["r"], tr["g"], 0.0), "Frozen Underlayer Scale": us, "Frozen Underlayer Offset": uo,
            "Frozen Underlayer Tint": colr(co, "_UnderlayerTint"), "Frozen Underlayer Depth": fl.get("_UnderlayerDepth", 0.0),
            "Frozen Underlayer Affect Tint": fl.get("_UnderlayerAffectTint", 0.0), "Frozen Grazing Fade": fl.get("_UnderlayerGrazingFade", 1.0),
            "Frozen Colorize Impurity": fl.get("_UnderlayerColorizeImpurity", 0.0),
            "Frozen Impurity Lum": fl.get("_UnderlayerAffectImpurityLum", 0.0),
            "Frozen Colorize Fresnel": fl.get("_UnderlayerColorizeFresnel", 0.0), "Frozen Impurity UV1": on("_CrackImpurityUVSet"),
            "Frozen Impurity Scale": ims, "Frozen Impurity Offset": imo,
            "Frozen Impurity Tint": colr(co, "_CrackImpurityTint", (0.0, 0.0, 0.0, 1.0)),
            "Frozen Impurity Depth": fl.get("_CrackImpurityDepth", 0.0), "Frozen Crack Fresnel": on("_EnableCrackFresnel"),
            "Frozen Fresnel Color": colr(co, "_CrackFresnelColor"), "Frozen Fresnel Power": fl.get("_CrackFresnelPower", 1.0),
            "Frozen Light Intensity": fl.get("_SceneLightingIntensity", 1.0) if on("_EnableCharacterSceneLighting") else 0.0,
            "Frozen Smoothness": fl.get("_SceneLightingSmoothness", 0.5), "Frozen Diffuse Wrap": fl.get("_SceneLightingDiffuseWrap", 0.0),
            "Frozen Diffuse Color": colr(co, "_SLDiffuseCustomColor"), "Frozen Diffuse Mix": fl.get("_SLDiffuseColorMix", 0.0),
            "Frozen Spec Color": colr(co, "_SLSpecularCustomColor"), "Frozen Spec Mix": fl.get("_SLSpecularColorMix", 0.0),
            "Frozen Ambient Color": colr(co, "_SLAmbientCustomColor", (0.0, 0.0, 0.0, 1.0)),
            "Frozen Ambient Intensity": fl.get("_SceneLightingAmbientIntensity", 1.0), "Frozen Desaturate": fl.get("_DesaturateScale", 0.0),
            "Frozen Final Tint": colr(co, "_FinalTintColor"), "Frozen Force Emission": fl.get("_ForceEmission", 0.0)}
    put_vals(g, vals)
    return True


ERAMP_BOX = [("Ramp Tex", "RGBA"), ("Ramp Tex Alpha", "FLOAT"), ("Ramp", "RGBA"), ("Mask", "RGBA"), ("Mask Alpha", "FLOAT")]


def emission_ramp(t, g, js, fl, co, tx, by, main_tex):
    pre = "_CharacterEmissionRampWithMainTex" if main_tex else "_CharacterEmissionRamp"
    ramp = image(tx.get(pre if main_tex else "_CharacterEmissionRamp", ""), False)
    if not ramp:
        return {}
    texs = [(ramp, "Ramp UV", [("Color", "Ramp")], "Linear", "EXTEND")]
    if not main_tex:
        for key, uvn, links in (("_CharacterEmissionRampTex", "Ramp Tex UV", [("Color", "Ramp Tex"), ("Alpha", "Ramp Tex Alpha")]),
                                ("_CharacterEmissionRampMask", "Mask UV", [("Color", "Mask"), ("Alpha", "Mask Alpha")])):
            img = image(tx.get(key, ""), False)
            if img:
                texs.append((img, uvn, links, "Linear", "REPEAT"))
    box = multi_box(t, "Emission Ramp Maps", ["Ramp Tex UV", "Ramp UV", "Mask UV"], ERAMP_BOX, texs, -2000, by - 700)
    fill_white(box.node, [n for n in ("Ramp Tex", "Mask", "Ramp Tex Alpha", "Mask Alpha") if not box.node.inputs[n].is_linked])
    link_in(t, box, g, "Emission Ramp Maps")
    if main_tex:
        return {"Emission Ramp": True, "Emission Ramp Source": 1,
                "Emission Ramp Tex Channel": int(fl.get(pre + "ChannelSwitch", 0)),
                "Emission Ramp Gradient Offset": fl.get(pre + "TexGradientOffset", 0.0),
                "Emission Ramp Gradient Softness": fl.get(pre + "TexGradientSoftness", 1.0),
                "Emission Ramp Brightness": fl.get(pre + "Brightness", 1.0),
                "Emission Ramp Mask Channel": int(fl.get(pre + "MaskChannelSwitch", 0)),
                "Emission Ramp Mask Brightness": fl.get(pre + "MaskBrightne", 1.0), "Emission Ramp Strength": 1.0}
    ts, to = st_vec(co, pre + "TexST")
    ms, mo = st_vec(co, pre + "MaskST")
    return {"Emission Ramp": True, "Emission Ramp Source": 0, "Emission Ramp Tex UV": int(fl.get(pre + "TexUVSwitch", 0)),
            "Emission Ramp Tex Scale": ts, "Emission Ramp Tex Offset": to,
            "Emission Ramp Tex Channel": int(fl.get(pre + "TexChannelSwitch", 0)),
            "Emission Ramp Gradient Offset": fl.get(pre + "TexGradientOffset", 0.0),
            "Emission Ramp Gradient Softness": fl.get(pre + "TexGradientSoftness", 1.0),
            "Emission Ramp Brightness": fl.get(pre + "Brightness", 1.0), "Emission Ramp Mask UV": int(fl.get(pre + "MaskUVSwitch", 0)),
            "Emission Ramp Mask Scale": ms, "Emission Ramp Mask Offset": mo,
            "Emission Ramp Mask Channel": int(fl.get(pre + "MaskChannelSwitch", 0)),
            "Emission Ramp Mask Brightness": fl.get(pre + "MaskBrightne", 1.0),
            "Emission Ramp Strength": fl.get(pre + "EmissionStrength", 1.0)}


def nbrbase_inputs(mat, t, g, b, js, fl, co, tx, by):
    on = lambda k: fl.get(k, 0) > 0.5
    lm = "_LightMapTex" in tx
    vals = {"Clip Bump": on("_UseBumpMap") and "_BumpMap" in tx}
    if on("_UseCharacterNbrBase") and lm:
        vals.update(nbr_base(t, g, fl, co, tx, by, False, True))
    if not lm:
        vals["Metal"] = False
    if on("_EnableCharacterEmissionRamp"):
        vals.update(emission_ramp(t, g, js, fl, co, tx, by, False))
    put_vals(g, vals)
    return bool(vals.get("Emission Ramp"))


def magforce_inputs(mat, t, g, b, js, fl, co, tx, by):
    on = lambda k: fl.get(k, 0) > 0.5
    if on("_UseMaterialMasksTex"):
        mask_ids(t, g, b, js, fl, co, tx, None)
    vals = {}
    for k in range(1, 6):
        vals.update({"Shininess %d" % k: fl.get("_Shininess", 10.0), "Spec Multi %d" % k: fl.get("_SpecMulti", 0.1),
                     "Spec Color %d" % k: colr(co, "_SpecularColor"), "Spec Opacity %d" % k: fl.get("_SpecOpacity", 0.0),
                     "Emission Color %d" % k: (1.0, 1.0, 1.0, 1.0), "Emission Scaler %d" % k: 1.0})
    vals["Clip Bump"] = on("_UseBumpMap") and "_BumpMap" in tx
    if on("_UseCharacterNbrBase") and "_LightMapTex" in tx:
        vals.update(nbr_base(t, g, fl, co, tx, by, False, True))
    if on("_EnableCharacterEmissionRampWithMainTex"):
        vals.update(emission_ramp(t, g, js, fl, co, tx, by, True))
    if on("_EnableCharacterMagForce") or on("_EnableCharacterMagForce_CopyID_1"):
        texs = []
        for key, uvn, links in (("_CharacterMagForceLineNoise", "Noise UV", [("Color", "Noise"), ("Alpha", "Noise Alpha")]),
                                ("_CharacterMagForceMask", "Mask UV", [("Color", "Mask"), ("Alpha", "Mask Alpha")]),
                                ("_CharacterMagForceLineRampTex", "Line Ramp UV", [("Color", "Line Ramp")]),
                                ("_CharacterMagForceLineNoise_CopyID_1", "Noise 2 UV", [("Color", "Noise 2"), ("Alpha", "Noise 2 Alpha")]),
                                ("_CharacterMagForceMask_CopyID_1", "Mask 2 UV", [("Color", "Mask 2"), ("Alpha", "Mask 2 Alpha")]),
                                ("_CharacterMagForceLineRampTex_CopyID_1", "Line Ramp 2 UV", [("Color", "Line Ramp 2")]),
                                ("_GradientRampTex", "Gradient Ramp UV", [("Color", "Gradient Ramp")])):
            ramp = "RampTex" in key
            img = image(tx.get(key, ""), not ramp)
            if img:
                texs.append((img, uvn, links, "Linear", "EXTEND" if ramp else "REPEAT"))
        box = multi_box(t, "Mag Force Maps", list(MAGF_UVS), list(MAGF_MAPS), texs, -2000, by - 1050)
        fill_white(box.node, [n for n, ty in MAGF_MAPS if not box.node.inputs[n].is_linked])
        link_in(t, box, g, "Mag Force Maps")
        ns, no = st_vec(co, "_CharacterMagForceLineNoiseST")
        ms, mo = st_vec(co, "_CharacterMagForceMaskST")
        dd = co.get("_CharacterDirectionMaskDir", {"r": -1.0, "g": 0.0})
        ld = co.get("_CharacterMagForceLineDir", {"r": 1.0, "g": 1.0})
        lc = co.get("_CharacterMagForceLineColor", {"a": 1.0})
        rc = co.get("_CharacterMagForceRimColor", {"a": 0.0})
        p = "_CharacterMagForce"
        q = "_CharacterMagForce"
        ns2, no2 = st_vec(co, q + "LineNoiseST_CopyID_1")
        ms2, mo2 = st_vec(co, q + "MaskST_CopyID_1")
        ld2 = co.get(q + "LineDir_CopyID_1", {"r": 1.0, "g": 1.0})
        lc2 = co.get(q + "LineColor_CopyID_1", {"a": 1.0})
        lp = co.get("_CharacterLocalPosDirectionMaskDir", {"r": 0.0, "g": 0.0, "b": 1.0})
        rcf = co.get("_RampClampFactor") or {"r": 0.0, "g": 1.0}
        vals.update({"Mag Layer 1": on("_EnableCharacterMagForce"), "Mag Force 2": on("_EnableCharacterMagForce_CopyID_1"),
                     "Mag 2 Line UV": int(fl.get(q + "LineUVSwitch_CopyID_1", 0)), "Mag 2 Line Dir": (ld2["r"], ld2["g"], 0.0),
                     "Mag 2 Line Frequency": fl.get(q + "LineFrequency_CopyID_1", 1.0),
                     "Mag 2 Line Speed": fl.get(q + "LineSpeed_CopyID_1", 0.0), "Mag 2 Line Width": fl.get(q + "LineWidth_CopyID_1", 1.0),
                     "Mag 2 Line Edge Fade": fl.get(q + "LineEdgeFade_CopyID_1", 0.5),
                     "Mag 2 Line Color": colr(co, q + "LineColor_CopyID_1"), "Mag 2 Line Alpha": lc2.get("a", 1.0),
                     "Mag 2 Line Opacity": fl.get(q + "LineOpacity_CopyID_1", 1.0), "Mag 2 Line Noise": on(q + "LineNoiseToggle_CopyID_1"),
                     "Mag 2 Noise UV": int(fl.get(q + "LineNoiseUVSwitch_CopyID_1", 0)), "Mag 2 Noise Scale": ns2, "Mag 2 Noise Offset": no2,
                     "Mag 2 Noise Speed": (fl.get(q + "LineNoiseUSpeed_CopyID_1", 0.0), fl.get(q + "LineNoiseVSpeed_CopyID_1", 0.0), 0.0),
                     "Mag 2 Noise Channel": int(fl.get(q + "LineNoiseChannelSwitch_CopyID_1", 0)),
                     "Mag 2 Noise Intensity": fl.get(q + "LineNoiseIntensity_CopyID_1", 0.0), "Mag 2 Mask": on(q + "MaskToggle_CopyID_1"),
                     "Mag 2 Mask UV": int(fl.get(q + "MaskUVSwitch_CopyID_1", 0)), "Mag 2 Mask Scale": ms2, "Mag 2 Mask Offset": mo2,
                     "Mag 2 Mask Speed": (fl.get(q + "MaskUSpeed_CopyID_1", 0.0), fl.get(q + "MaskVSpeed_CopyID_1", 0.0), 0.0),
                     "Mag 2 Mask Channel": int(fl.get(q + "MaskChannelSwitch_CopyID_1", 0)),
                     "Mag 2 Mask Gradient Offset": fl.get(q + "MaskGradientOffset_CopyID_1", 0.0),
                     "Mag 2 Mask Softness": fl.get(q + "MaskGradientSoftness_CopyID_1", 1.0),
                     "Local Dir Mask": on("_EnableCharacterLocalPosDirectionMask"),
                     "Local Dir Mask Dir": (lp.get("r", 0.0), lp.get("g", 0.0), lp.get("b", 1.0)),
                     "Local Dir Mask Range": fl.get("_CharacterLocalPosDirectionMaskRange", 0.0),
                     "Local Dir Mask Fade": fl.get("_CharacterLocalPosDirectionMaskFade", 1.0),
                     "Mag Gradient Ramp": on("_EnableGradientRamp") and bool(image(tx.get("_GradientRampTex", ""), False)),
                     "Mag Ramp Invert": on("_InvGradientRamp"), "Mag Ramp Clamp": (rcf.get("r", 0.0), rcf.get("g", 1.0), 0.0),
                     "Mag Ramp Intensity": fl.get("_RampIntensity", 1.0)})
        vals.update({"Mag Force": True, "Direction Mask": on("_EnableCharacterUVDirectionMask"),
                     "Direction Mask UV": int(fl.get("_CharacterDirectionMaskUVSwitch", 0)), "Direction Mask Dir": (dd["r"], dd["g"], 0.0),
                     "Direction Mask Range": fl.get("_CharacterDirectionMaskRange", 0.0),
                     "Direction Mask Fade": fl.get("_CharacterDirectionMaskFade", 1.0),
                     "Mag Line UV": int(fl.get(p + "LineUVSwitch", 0)), "Mag Line Dir": (ld["r"], ld["g"], 0.0),
                     "Mag Line Frequency": fl.get(p + "LineFrequency", 1.0), "Mag Line Speed": fl.get(p + "LineSpeed", 0.0),
                     "Mag Line Width": fl.get(p + "LineWidth", 1.0), "Mag Line Edge Fade": fl.get(p + "LineEdgeFade", 0.5),
                     "Mag Line Color": colr(co, p + "LineColor"), "Mag Line Alpha": lc["a"],
                     "Mag Line Opacity": fl.get(p + "LineOpacity", 1.0), "Mag Line Noise": on(p + "LineNoiseToggle"),
                     "Mag Noise UV": int(fl.get(p + "LineNoiseUVSwitch", 0)), "Mag Noise Scale": ns, "Mag Noise Offset": no,
                     "Mag Noise Speed": (fl.get(p + "LineNoiseUSpeed", 0.0), fl.get(p + "LineNoiseVSpeed", 0.0), 0.0),
                     "Mag Noise Channel": int(fl.get(p + "LineNoiseChannelSwitch", 0)),
                     "Mag Noise Intensity": fl.get(p + "LineNoiseIntensity", 0.0), "Mag Mask": on(p + "MaskToggle"),
                     "Mag Mask UV": int(fl.get(p + "MaskUVSwitch", 0)), "Mag Mask Scale": ms, "Mag Mask Offset": mo,
                     "Mag Mask Speed": (fl.get(p + "MaskUSpeed", 0.0), fl.get(p + "MaskVSpeed", 0.0), 0.0),
                     "Mag Mask Channel": int(fl.get(p + "MaskChannelSwitch", 0)),
                     "Mag Mask Gradient Offset": fl.get(p + "MaskGradientOffset", 0.0),
                     "Mag Mask Softness": fl.get(p + "MaskGradientSoftness", 1.0), "Mag Rim": on(p + "RimColorToggle"),
                     "Mag Rim Range": fl.get(p + "RimColorRange", 0.0), "Mag Rim Edge Fade": fl.get(p + "RimColorEdgeFade", 0.5),
                     "Mag Rim Color": colr(co, p + "RimColor"), "Mag Rim Alpha": rc["a"]})
    put_vals(g, vals)
    return bool(vals.get("Mag Force"))


def granite_vals(js, fl, co):
    on = lambda k: fl.get(k, 0) > 0.5
    vals = {"Granite": True, "AO Off Value": 0.0}
    ns, no = st_vec(co, "_NoiseTexST")
    nrs, nro = st_vec(co, "_NoiseTexUVRandomST")
    nms, nmo = st_vec(co, "_NoiseTexMaskST")
    vals.update({"Granite Noise": on("_EnableNoiseTex"), "Granite Noise UV": int(fl.get("_NoiseTexUVSwitch", 0)),
                 "Granite Noise Scale": ns, "Granite Noise Offset": no,
                 "Granite Noise Speed": (fl.get("_NoiseTex_Uspeed", 1.0), fl.get("_NoiseTex_Vspeed", 1.0), 0.0),
                 "Granite Noise Channel": int(fl.get("_NoiseTexChannelSwitch", 0)), "Granite Noise Brightness": fl.get("_Noise_Brightness", 1.0),
                 "Granite Noise Add": fl.get("_Noise_Offset", 0.0), "Granite Noise Random": on("_NoiseTexUVRandomToggle"),
                 "Granite Noise Random Scale": nrs, "Granite Noise Random Offset": nro, "Granite Noise Mask": on("_NoiseMaskToggle"),
                 "Granite Noise Mask Scale": nms, "Granite Noise Mask Offset": nmo,
                 "Granite Noise Mask Channel": int(fl.get("_NoiseTexMaskChannelSwitch", 0)),
                 "Granite Noise Mask Brightness": fl.get("_NoiseMask_Brightness", 1.0), "Granite Noise Mask Add": fl.get("_NoiseMask_Offset", 0.0)})
    ps, po = st_vec(co, "_ParallaxNoiseMapST")
    sp = lambda k, d=(0.0, 0.0): (lambda v: (v["r"], v["g"], 0.0))(co.get(k) or {"r": d[0], "g": d[1]})
    vals.update({"Granite Parallax UV": int(fl.get("_ParallaxUVSet", 0)), "Granite Parallax Scale": ps, "Granite Parallax Offset": po,
                 "Granite Detail Intensity": fl.get("_DetailIntensity", 1.0), "Granite Detail Clamp": int(fl.get("_DetailBlendMethod", 0)) == 0,
                 "Granite Flow": on("_UseDetailFlowTex"), "Granite Flow Speed": sp("_DetailFlowSpeed"),
                 "Granite Flow Speed R": sp("_ParallaxFlowSpeedR", (0.25, 0.25)), "Granite Flow Speed G": sp("_ParallaxFlowSpeedG", (0.25, 0.25)),
                 "Granite Flow Noise": fl.get("_EnableParallaxFlowNoise", 0.0), "Granite Flow Channel": int(fl.get("_ParallaxFlowChannel", 0)),
                 "Granite Flow Scale": fl.get("_DetailFlowTexScale", 1.0), "Granite Falloff Scale": fl.get("_DetailFallOffScale", 0.0),
                 "Granite Falloff Power": fl.get("_DetailFallOffPower", 0.1)})
    for c, k in (("R", 0), ("G", 1)):
        vals.update({"Granite Detail %s Channel" % c: int(fl.get("_DetailShape%dChannel" % k, k)),
                     "Granite Detail %s Color" % c: colr(co, "_Detail%sColor" % c),
                     "Granite Detail %s Min" % c: colr(co, "_Detail%sMinColor" % c, (0.0, 0.0, 0.0, 1.0)),
                     "Granite Detail %s Tiling" % c: fl.get("_Detial%sTilling" % c, 1.0),
                     "Granite Detail %s Fade" % c: fl.get("_Detial%sDepthFade" % c, 1000.0),
                     "Granite Detail %s Depth" % c: fl.get("_Detial%sDepthOffset" % c, 0.0)})
    bs, bo = st_vec(co, "_BaseTexST")
    brs, bro = st_vec(co, "_BaseTexRandomST")
    bc = co.get("_BaseColor", {"a": 1.0})
    vals.update({"Granite Blend Channel": int(fl.get("_VertexColorMaskSwitch", 0)), "Granite Blend Type": int(fl.get("_EffectBlendTypeSwitch", 0)),
                 "Granite Blend Opacity": fl.get("_EffectBlendOpacity", 1.0), "Granite Fresnel Power": fl.get("_FresnelPower", 5.0),
                 "Granite Fresnel Scale": fl.get("_FresnelScale", 1.0), "Granite Fresnel Invert": on("_FresnelInvert"),
                 "Granite Fresnel Alpha": 0.5 < fl.get("_FresnelAlpha", 0.0) < 2.5, "Granite Base UV": int(fl.get("_BaseTexUVSwitch", 0)),
                 "Granite Base Scale": bs, "Granite Base Offset": bo, "Granite Base Scale Tiling": on("_ScaleTilingToggle"),
                 "Granite Base Channel": int(fl.get("_BaseTexColorChannelSwitch", 0)),
                 "Granite Base Alpha Channel": int(fl.get("_BaseTexAlphaChannelSwitch", 0)),
                 "Granite Base Alpha Brightness": fl.get("_BaseTexAlphaBrightness", 1.0), "Granite Base Random U": on("_BaseTexURandomToggle"),
                 "Granite Base Random V": on("_BaseTexVRandomToggle"), "Granite Base Random Scale": brs, "Granite Base Random Offset": bro,
                 "Granite Base Speed": (fl.get("_BaseTex_Uspeed", 1.0), fl.get("_BaseTex_Vspeed", 1.0), 0.0),
                 "Granite Base UV Offset": (fl.get("_BaseTex_Uoffset", 0.0), fl.get("_BaseTex_Voffset", 0.0), 0.0),
                 "Granite Base Color": colr(co, "_BaseColor"), "Granite Base Alpha": bc["a"],
                 "Granite Base Tint 1": colr(co, "_BaseTexTintColor1"), "Granite Base Tint 2": colr(co, "_BaseTexTintColor2", (0.0, 0.0, 0.0, 1.0)),
                 "Granite Base Tint Scaler": fl.get("_BaseTexTintScaler", 1.0)})
    for k in range(1, 6):
        vals["Granite Blend %d" % k] = int(fl.get("_CharacterBlendSwitch%d" % k, 0))
    return vals


GRANITE_KEYS = (("_NoiseTex", ("Noise", "Noise 2", "Noise Mask")), ("_ParallaxNoiseMap", ("Flow", "Detail R", "Detail G")),
                ("_BaseTex", ("Base", "Base 2")))


def granite_box(t, g, tx, by):
    texs = []
    for key, outs in GRANITE_KEYS:
        img = image(tx.get(key, ""), key != "_BaseTex")
        if img:
            texs += [(img, o + " UV", [("Color", o), ("Alpha", o + " Alpha")], "Linear", "REPEAT") for o in outs]
    names = [n for key, outs in GRANITE_KEYS for n in outs]
    box = multi_box(t, "Granite Maps", [n + " UV" for n in names], [x for n in names for x in ((n, "RGBA"), (n + " Alpha", "FLOAT"))],
                    texs, -2000, by)
    fill_white(box.node, [s.name for s in box.node.inputs if s.name and not s.is_linked])
    link_in(t, box, g, "Granite Maps")


def death_noise(t, b, g, js, fl, co, tx, raw_uv, vec_key, tex_key):
    img = image(tx.get(tex_key, ""), True)
    if not img:
        return False
    if raw_uv:
        st = st_vec(co, vec_key)
    else:
        (ms, mo), (ds, do) = tex_st(js, "_MainTex"), tex_st(js, tex_key)
        st = ((ms[0] * ds[0], ms[1] * ds[1], 0.0), (mo[0] * ds[0] + do[0], mo[1] * ds[1] + do[1], 0.0))
    n = uv_image(t, b, img, tex_key, "UV0", st)
    link_in(t, n.outputs["Color"], g, "Death Noise")
    return True


def keywords(js):
    return set(normalize(js).get("m_ValidKeywords") or [])


def granite_inputs(mat, t, g, b, js, fl, co, tx, by):
    kw = keywords(js)
    vals = {"Clip Bump": ("BUMP_TEXTURELINE_MAP" in kw or not kw) and fl.get("_UseBumpMap", 0) > 0.5 and "_BumpMap" in tx,
            "AO Off Value": 0.0}
    if kw and "ENABLE_CHARACTER_BLENDS_ALL_ON" not in kw:
        put_vals(g, vals)
        return False
    granite_box(t, g, tx, by)
    vals.update(granite_vals(js, fl, co))
    if kw:
        vals["Granite Noise"] = vals["Granite Noise"] and "ENABLE_NOISE_TEX_ON" in kw
    if shader_name(js).endswith("/Character_Uber_MonsterGraniteSimple"):
        vals.update({"Shadow From Lit": True, "Emission Bloom": fl.get("_EnableEmissionBloom", 0) > 0,
                     "Bloom Color": colr(co, "_EmissionBloomColor"), "Bloom Scale": fl.get("_EmissionBloomScale", 1.3)})
    put_vals(g, vals)
    return True


def simple_granite_inputs(mat, t, g, b, js, fl, co, tx, by):
    granite_box(t, g, tx, by)
    vals = granite_vals(js, fl, co)
    vals.update({"Granite Parallax Albedo": True, "Specular": True})
    if death_noise(t, b, g, js, fl, co, tx, True, "_DissolveNoiseST", "_DissolveNoise"):
        vals.update({"Death Dissolve": True, "Death Mode": 0, "Death Dissolve Value": fl.get("_DissolveValue", 0.0),
                     "Death Edge Width": fl.get("_DissolveEdgeWidth", 1.1), "Death Edge Color": colr(co, "_DissolveColor"),
                     "Death Edge Scaler": fl.get("_DissolveColorScaler", 1.0), "Death Tint Color": colr(co, "_DeathTintColor")})
    put_vals(g, vals)
    return True


def dither_inputs(mat, t, g, b, js, fl, co, tx, by):
    raw = int(fl.get("_DissolveDitherUVSwitch", 0))
    img = image(tx.get("_DissolveDitherNoiseTex", ""), True)
    vals = {"Shadow From Lit": True}
    if img:
        n = uv_image(t, b, img, "_DissolveDitherNoiseTex", "UV1" if raw else "UV0", st_vec(co, "_DissolveDitherNoiseTexST"))
        link_in(t, n.outputs["Color"], g, "Death Noise")
    else:
        set_input(g, "Death Noise", (1.0, 1.0, 1.0, 1.0))
    dc = colr(co, "_DissolveDitherColor", (0.0, 0.0, 0.0, 1.0))
    vals.update({"Death Dissolve": True, "Death Mode": 2, "Death Dissolve Value": fl.get("_DissolveDitherValue", 0.0),
                 "Death Edge Width": fl.get("_DissolveDitherEdgeValue", 0.0), "Death Edge Color": dc,
                 "Death Edge Scaler": fl.get("_DissolveDitherColorScale", 0.0), "Death Tint Color": (1.0, 1.0, 1.0, 1.0)})
    put_vals(g, vals)
    return True


def monster_death_inputs(mat, t, g, b, js, fl, co, tx, by):
    uber = shader_name(js).endswith("/Effect_MonsterDie")
    if not death_noise(t, b, g, js, fl, co, tx, uber, "_DissolveNoiseST", "_DissolveNoise"):
        set_input(g, "Death Noise", (1.0, 1.0, 1.0, 1.0))
    vals = {"Death Dissolve": True, "Death Mode": 1, "Death Dissolve Value": fl.get("_DissolveValue", 0.0),
            "Death Edge Width": fl.get("_DissolveEdgeWidth", 0.9), "Death Edge Color": colr(co, "_DissolveColor", (0.0, 0.0, 0.0, 1.0)),
            "Death Edge Scaler": fl.get("_DissolveColorScaler", 0.0), "Death Tint Color": (1.0, 1.0, 1.0, 1.0),
            "Death Base Color": colr(co, "_DissolveBaseColor", (0.0, 0.0, 0.0, 1.0))}
    if uber:
        vals.update({"Spec In Shadow": 1.0 + fl.get("_SpecualrInShaow", 0.0), "Emission Bloom": fl.get("_EnableEmissionBloom", 0) > 0,
                     "Bloom Color": colr(co, "_EmissionBloomColor"), "Bloom Scale": fl.get("_EmissionBloomScale", 1.3)})
    else:
        rc = colr(co, "_RimColor", (0.0, 0.0, 0.0, 1.0))
        s = fl.get("_RimColorScaler", 6.0)
        spec = colr(co, "_SpecularColor")
        vals.update({"Death Rim": fl.get("_EnableRim", 0) > 0.5, "Death Rim Color": (rc[0] * s, rc[1] * s, rc[2] * s, 1.0),
                     "Death Rim Power": fl.get("_RimFresnelPower", 1.5), "Spec In Shadow": 1.0})
        for k in range(1, 6):
            vals.update({"Spec Color %d" % k: spec, "Spec Opacity %d" % k: 0.0, "Emission Color %d" % k: (1.0, 1.0, 1.0, 1.0)})
    put_vals(g, vals)
    return True


def uber_abyss_inputs(mat, t, g, b, js, fl, co, tx, by):
    if not abyss_inputs(mat, t, g, b, js, fl, co, tx, by):
        return False
    hr = hit_rim(fl, co)
    put_vals(g, {"Abyss Lit": True, "Hit Rim": max(hr[:3]) > 0.0, "Hit Rim Color": hr,
                 "Hit Rim Power": fl.get("_HitColorFresnelPower", 1.5)})
    return True


def outline_emission_inputs(mat, t, g, b, js, fl, co, tx, by):
    hr = hit_rim(fl, co)
    put_vals(g, {"Hit Rim": max(hr[:3]) > 0.0, "Hit Rim Color": hr, "Hit Rim Power": fl.get("_HitColorFresnelPower", 1.5)})
    return False


def back_uv1(t, b, nodes):
    if not nodes:
        return
    geo = b.new("ShaderNodeNewGeometry", "Back faces")
    mx = b.new("ShaderNodeMix", "UV1 on back faces", data_type="VECTOR", clamp_factor=True)
    t.links.new(geo.outputs["Backfacing"], mx.inputs[0])
    t.links.new(b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"], mx.inputs[4])
    t.links.new(b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"], mx.inputs[5])
    for n in nodes:
        t.links.new(mx.outputs[1], n.inputs["Vector"])


def moster_slime_inputs(mat, t, g, b, js, fl, co, tx, by):
    on = lambda k: fl.get(k, 0) > 0.5
    hr = hit_rim(fl, co)
    back = int(fl.get("_BackFaceColorMode", 0))
    vals = {"Shadow From Lit": True, "Emission Color": (1.0, 1.0, 1.0, 1.0), "Emission Scaler": 1.0,
            "Emission Color 1": colr(co, "_EmissionColor_MHY"), "Emission Scaler 1": fl.get("_EmissionScaler", 1.0),
            "Mask Channel Order": 1, "Mask Override": on("_MaterialMaskOverrideToggle"),
            "Mask Override Channel": int(fl.get("_MaterialMaskOverrideChannel", 0)),
            "Hit Rim": max(hr[:3]) > 0.0, "Hit Rim Color": hr, "Hit Rim Power": fl.get("_HitColorFresnelPower", 1.5),
            "Back Face UV1": back == 1, "Back Face Outline": back == 2,
            "Back Face Color": colr(co, "_OutlineColor", (0.0, 0.0, 0.0, 1.0))}
    mimg = image(tx.get("_MaterialMasksTex", ""), True) if on("_UseMaterialMasksTex") else None
    if mimg:
        mn = uv_image(t, b, mimg, "_MaterialMasksTex", "UV0", tex_st(js, "_MaterialMasksTex"), "EXTEND")
        link_in(t, mn.outputs["Color"], g, "Material Mask")
        link_in(t, mn.outputs["Alpha"], g, "Material Mask Alpha")
        vals["Material Mask IDs"] = True
    if back == 1:
        back_uv1(t, b, [n for n in t.nodes if n.type == "TEX_IMAGE" and n.label in ("_MainTex", "_MaterialMasksTex")])
    star = on("_EnableCharacterSkirkStar")
    if star:
        img = image(tx.get("_StarTex", ""), True)
        if img:
            link_in(t, closure_box(t, img, "Skirk Star Maps", -2000, by, "Linear", "REPEAT"), g, "Skirk Star Maps")
        ss, so = st_vec(co, "_StarTexST")
        sp = vec3(co, "_StarTexSpeed")
        vals.update({"Skirk Star": True, "Skirk Star Scale": ss, "Skirk Star Offset": so, "Skirk Star Speed": (sp[0], sp[1], 0.0),
                     "Skirk Star Channel": int(fl.get("_StarTexChannelSwitch", 2)),
                     "Skirk Star Shape Channel": int(fl.get("_StarShapeMaskChannelSwitch", 3)),
                     "Skirk Star Color": colr(co, "_StarColor"), "Skirk Star Flick": on("_StarFlickToggle"),
                     "Skirk Star Flick Color": colr(co, "_StarFlickColor"), "Skirk Star Flick Range": fl.get("_StarFlickRange", 0.2),
                     "Skirk Star Intensity": fl.get("_StarFinalIntensity", 1.0), "Skirk Star Fresnel": on("_StarFresnelToggle"),
                     "Skirk Star Fresnel Scale": fl.get("_StarFresnelScale", 1.0),
                     "Skirk Star Fresnel Power": fl.get("_StarFresnelPower", 3.0),
                     "Skirk Star Mask Channel": int(fl.get("_StarMaskChannelSwitch", 5)),
                     "Skirk Star Mask Min": fl.get("_StarMaskMin", 0.0), "Skirk Star Mask Max": fl.get("_StarMaskMax", 1.0),
                     "Skirk Star Mask Contrast": fl.get("_StarMaskContrast", 1.0),
                     "Skirk Star Mask Softness": fl.get("_StarMaskSoftness", 1.0),
                     "Skirk Star Emission": fl.get("_StarEmissionStrength", 1.0)})
    vals.update(fresnel_vals(fl, co))
    pre = "_ShaderLerpCharAvatarDie_"
    dimg = image(tx.get(pre + "DissolveNoise", ""), True)
    if dimg:
        dn = uv_image(t, b, dimg, "AvatarDie noise", "UV0", tex_st(js, "_MainTex"))
        link_in(t, dn.outputs["Color"], g, "Death Noise")
        vals.update({"Death Dissolve": True, "Death Mode": 3, "Death Dissolve Value": fl.get(pre + "DissolveValue", 0.0),
                     "Death Edge Width": fl.get(pre + "DissolveEdgeWidth", 1.1),
                     "Death Edge Color": colr(co, pre + "DissolveColor", (0.1578, 1.0, 0.8475, 1.0)),
                     "Death Edge Scaler": fl.get(pre + "DissolveColorScaler", 1.0), "Death Tint Color": colr(co, pre + "DeathTintColor")})
    put_vals(g, vals)
    if star:
        add_feat(mat, "Skirk Star")
    if dimg:
        add_feat(mat, "Death")
    return False


CLOAK_TEX = (("_NoiseMap", "Noise"), ("_FlowMap", "Flow"), ("_FlowMap02", "Flow 2"), ("_FlowMask", "Mask"))


def cloak_inputs(mat, t, g, b, js, fl, co, tx, by):
    hr = hit_rim(fl, co)
    spec = colr(co, "_SpecularColor")
    vals = {"Specular": fl.get("_UseToonSpecular", 1) > 0.5, "Hit Rim": max(hr[:3]) > 0.0, "Hit Rim Color": hr,
            "Hit Rim Power": fl.get("_HitColorFresnelPower", 1.5)}
    for k in range(1, 6):
        vals.update({"Spec Color %d" % k: spec, "Spec Opacity %d" % k: 0.0})
    flow = abs(fl.get("_MainTexAlphaUse", 0) - 2.0) < 0.1
    if flow:
        texs, have = [], set()
        for key, out in CLOAK_TEX:
            img = image(tx.get(key, ""), True)
            if img:
                texs.append((img, out + " UV", [("Color", out)], "Linear", "REPEAT"))
                have.add(out)
        box = multi_box(t, "Cloak Flow Maps", [o + " UV" for k, o in CLOAK_TEX], [(o, "RGBA") for k, o in CLOAK_TEX], texs, -2000, by)
        fill_white(box.node, [o for k, o in CLOAK_TEX if o not in have])
        link_in(t, box, g, "Cloak Flow Maps")
        st = {o: tex_st(js, k) for k, o in CLOAK_TEX}
        sp = lambda k: (vec3(co, k)[0], vec3(co, k)[1], 0.0)
        vals.update({"Cloak Flow": True, "Cloak Noise Scale": st["Noise"][0], "Cloak Noise Offset": st["Noise"][1],
                     "Cloak Noise Speed": sp("_NoiseSpeed"), "Cloak Noise Strength": fl.get("_NoiseScale", 0.0),
                     "Cloak Flow Scale": st["Flow"][0], "Cloak Flow Offset": st["Flow"][1], "Cloak Flow Speed": sp("_FlowMaskSpeed"),
                     "Cloak Flow 2 Scale": st["Flow 2"][0], "Cloak Flow 2 Offset": st["Flow 2"][1],
                     "Cloak Flow 2 Speed": sp("_FlowMask02Speed"), "Cloak Mask Scale": st["Mask"][0], "Cloak Mask Offset": st["Mask"][1],
                     "Cloak Flow Color": colr(co, "_FlowColor"), "Cloak Flow Brightness": fl.get("_FlowScale", 1.0),
                     "Cloak Flow Mask Scale": fl.get("_FlowMaskScale", 1.0), "Cloak Flow Mask Power": fl.get("_FlowMaskPower", 1.0),
                     "Cloak Bottom Color 1": colr(co, "_BottomColor01", (0.0, 0.0, 0.0, 1.0)),
                     "Cloak Bottom Color 2": colr(co, "_BottomColor02", (1.0, 0.0, 0.0, 1.0)),
                     "Cloak Bottom Scale": fl.get("_BottomScale", 1.0), "Cloak Bottom Power": fl.get("_BottomPower", 1.0)})
    put_vals(g, vals)
    return flow


def data_stripe_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Data Stripe Maps" not in g.inputs:
        return False
    vals, texs, any_on = {}, [], False
    for (pre, feat, suf), out in zip(DSTRIPE_LAYERS, ("Mask", "Mask 2")):
        on = fl.get("_EnableDataStripe" + suf, 0) > 0.5
        any_on = any_on or on
        vals[feat] = on
        img = image(tx.get("_StripeMask" + suf, ""), True)
        if img:
            texs.append((img, out + " UV", [("Color", out), ("Alpha", out + " Alpha")], "Linear", "REPEAT"))
        for n, typ, d, k in DSTRIPE_SPEC:
            key = k + suf
            if typ == "RGBA":
                vals[pre + n] = colr(co, key, d)
            elif typ == "VECTOR":
                v = vec3(co, key)
                vals[pre + n] = (v[0], v[1], 0.0) if key in co else d
            elif typ == "BOOLEAN":
                vals[pre + n] = fl.get(key, 0.0) > 0.5
            elif typ == "INT":
                vals[pre + n] = int(round(fl.get(key, d)))
            else:
                vals[pre + n] = float(fl.get(key, d))
    if not any_on:
        return False
    box = multi_box(t, "Data Stripe Maps", ["Mask UV", "Mask 2 UV"], [("Mask", "RGBA"), ("Mask Alpha", "FLOAT"), ("Mask 2", "RGBA"),
                                                                     ("Mask 2 Alpha", "FLOAT")], texs, -2000, by)
    fill_white(box.node, [o for o in ("Mask", "Mask 2") if not any(x[1] == o + " UV" for x in texs)])
    link_in(t, box, g, "Data Stripe Maps")
    put_vals(g, vals)
    return True


def iridescence_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Iri FX Maps" not in g.inputs or fl.get("_StripeIriFXEnable", 0) < 0.5 and fl.get("_StripeIriViewEnable", 0) < 0.5:
        return False
    if "_StripeIriFXTex" not in tx and "_StripeIriMatCapTex" not in tx:
        return False
    vals = {"Stripe Iridescence": True}
    for n, typ, d, k in IRI_SPEC:
        if typ == "RGBA":
            vals[n] = colr(co, k, d)
        elif typ == "VECTOR":
            v = co.get(k)
            if not v:
                vals[n] = d
            elif n == "Iri Refract Offset":
                vals[n] = (v.get("b", 0.0), v.get("a", 0.0), 0.0)
            else:
                vals[n] = (v.get("r", 0.0), v.get("g", 0.0), 0.0)
        elif typ == "BOOLEAN":
            vals[n] = fl.get(k, 0.0) > 0.5
        elif typ == "INT":
            vals[n] = int(round(fl.get(k, d)))
        else:
            vals[n] = float(fl.get(k, d))
    masks, fxs = [], []
    img = image(tx.get("_StripeIriMaskTex", ""), True)
    if img:
        masks.append((img, "Mask UV", [("Color", "Mask"), ("Alpha", "Mask Alpha")], "Linear", "REPEAT"))
    img = image(tx.get("_StripeIriFXTex", ""), False)
    if img:
        masks.append((img, "Noise UV", [("Color", "Noise"), ("Alpha", "Noise Alpha")], "Linear", "REPEAT"))
        fxs.append((img, "FX UV", [("Color", "FX")], "Linear", "REPEAT"))
    img = image(tx.get("_StripeIriMatCapTex", ""), False)
    if img:
        fxs.append((img, "Matcap UV", [("Color", "Matcap")], "Linear", "EXTEND"))
    box = multi_box(t, "Iri Masks", ["Mask UV", "Noise UV"], [("Mask", "RGBA"), ("Mask Alpha", "FLOAT"), ("Noise", "RGBA"),
                                                            ("Noise Alpha", "FLOAT")], masks, -2000, by)
    fill_white(box.node, [o for o, u in (("Mask", "Mask UV"), ("Mask Alpha", "Mask UV")) if not any(x[1] == u for x in masks)])
    link_in(t, box, g, "Iri Masks")
    box2 = multi_box(t, "Iri FX Maps", ["FX UV", "Matcap UV"], [("FX", "RGBA"), ("Matcap", "RGBA")], fxs, -2000, by - 400)
    for o, u in (("FX", "FX UV"), ("Matcap", "Matcap UV")):
        s = box2.node.inputs.get(o)
        if s is not None and not s.is_linked and not any(x[1] == u for x in fxs):
            s.default_value = (0.0, 0.0, 0.0, 1.0)
    link_in(t, box2, g, "Iri FX Maps")
    put_vals(g, vals)
    return True


def spec_vals(spec, js, fl, co):
    vals = {}
    for n, typ, d, k in spec:
        if typ == "VECTOR" and k.endswith(("Tex", "Tex2")):
            s, o = tex_st(js, k)
            vals[n] = s if n.endswith("Scale") else o
        elif typ == "RGBA":
            vals[n] = colr(co, k, d)
        elif typ == "VECTOR":
            v = co.get(k)
            if not v:
                vals[n] = d
            elif re.sub(r"(_?V2)?(_CopyID_\d+)?$", "", k).endswith("ST") and "Offset" in n:
                vals[n] = (v.get("b", 0.0), v.get("a", 0.0), 0.0)
            else:
                vals[n] = (v.get("r", 0.0), v.get("g", 0.0), 0.0)
        elif typ == "BOOLEAN":
            vals[n] = fl.get(k, 0.0) > 0.5
        elif typ == "INT":
            vals[n] = int(round(fl.get(k, d)))
        else:
            vals[n] = float(fl.get(k, d))
    return vals


def star_twinkle_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Twinkle Maps" not in g.inputs or fl.get("_EnableStarTwinkle", 0) < 0.5 or "_StarTwinkleTex" not in tx:
        return False
    texs = []
    for key, out in (("_StarTwinkleTex", "Star"), ("_StarTwinkleNoiseTex", "Noise")):
        img = image(tx.get(key, ""), True)
        if img:
            texs.append((img, out + " UV", [("Color", out), ("Alpha", out + " Alpha")], "Linear", "REPEAT"))
    box = multi_box(t, "Twinkle Maps", ["Star UV", "Noise UV"], list(TWINKLE_MAPS), texs, -2000, by)
    for o in ("Noise", "Noise Alpha"):
        s = box.node.inputs.get(o)
        if s is not None and not s.is_linked and not any(x[1] == "Noise UV" for x in texs):
            s.default_value = 0.0 if s.type == "VALUE" else (0.0, 0.0, 0.0, 1.0)
    link_in(t, box, g, "Twinkle Maps")
    vals = spec_vals(TWINKLE_SPEC, js, fl, co)
    vals["Star Twinkle"] = True
    put_vals(g, vals)
    return True


def sparkle_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Sparkle Tiling" not in g.inputs or fl.get("_UseCharacterShining", 0) < 0.5:
        return False
    kw = mat_keywords(js)
    if kw and "ENABLE_CHARACTER_SHINING_ON" not in kw:
        return False
    vals = spec_vals(SPARKLE_SPEC, js, fl, co)
    uvs = min(max(vals["Sparkle UV Set"], 0), 2)
    vals["Sparkle UV Set"] = uvs if mat_has_uv(mat, "UV%d" % uvs) else 0
    decl = set(_shader_props().get(shader_name(js)) or ())
    scale = next((fl[k] for k in ("_ShiningCameraOffset", "_ShiningCameraOffsetScale") if k in decl and k in fl), None)
    if scale is None and CRYSTAL_BLOCK <= decl:
        scale = 2.5
    vals["Sparkle Camera World"] = scale is not None
    vals["Sparkle Camera Scale"] = 1.0 if scale is None else scale
    vals["Sparkle"] = True
    put_vals(g, vals)
    return True


def light_flow_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Light Flow Tex" not in g.inputs or "_EnableCharacterGradientLightFlow" not in fl:
        return False
    nodes = {}
    for key, sock in (("_CharacterGradientLightFlowTex", "Light Flow Tex"), ("_CharacterGradientLightFlowMask", "Light Flow Mask")):
        img = image(tx.get(key, ""), True)
        if not img:
            continue
        n = nodes.get(img.name) or uv_image(t, b, img, key)
        nodes[img.name] = n
        link_in(t, n.outputs["Color"], g, sock)
        link_in(t, n.outputs["Alpha"], g, sock + " Alpha")
    if "Light Flow Tex" not in {l.to_socket.name for l in t.links if l.to_node == g}:
        return False
    vals = spec_vals(LFLOW_SPEC, js, fl, co)
    vals["Light Flow Alpha"] = co.get("_CharacterLightFlowColor", {"a": 1.0}).get("a", 1.0)
    vals["Light Flow"] = True
    put_vals(g, vals)
    if fl.get("_EnableCharacterGradientLightFlow", 0) < 0.5 and not mat.get("hjt_fx_started"):
        mat["hjt_fx_start_off"] = ",".join(s for s in (str(mat.get("hjt_fx_start_off") or ""), "Light Flow") if s)
    return True


def sdf_spec_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "SDF Spec Strength" not in g.inputs or fl.get("_EnableSdfSpecA", 0) < 0.5 or "_FaceSdfMap" not in tx:
        return False
    kw = mat_keywords(js)
    if kw and "ENABLE_FACE_SDF_ON" not in kw:
        return False
    vals = spec_vals(SDFSPEC_SPEC, js, fl, co)
    for n, key, ch, d in SDFSPEC_VEC:
        c = co.get(key)
        vals[n] = (c.get(ch[0], 0.0), c.get(ch[1], 0.0), 0.0) if c else d
    vals["SDF Spec"] = True
    put_vals(g, vals)
    return True


def mask_ramp_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Mask Ramp Maps" not in g.inputs or fl.get("_EnableMetatronMaskRamp", 0) < 0.5 or "_MetatronMaskTex" not in tx:
        return False
    img = image(tx["_MetatronMaskTex"], True)
    if not img:
        return False
    texs = [(img, "Mask UV", [("Color", "Mask"), ("Alpha", "Mask Alpha")], "Linear", "REPEAT"),
            (img, "Height UV", [("Color", "Height"), ("Alpha", "Height Alpha")], "Linear", "REPEAT")]
    link_in(t, multi_box(t, "Mask Ramp Maps", ["Mask UV", "Height UV"], list(MASKRAMP_MAPS), texs, -2000, by), g, "Mask Ramp Maps")
    vals = spec_vals(MASKRAMP_SPEC, js, fl, co)
    uvs = min(max(vals["Mask Ramp UV"], 0), 2)
    vals["Mask Ramp UV"] = uvs if mat_has_uv(mat, "UV%d" % uvs) else 0
    vals["Metatron Mask Ramp"] = True
    put_vals(g, vals)
    return True


def parallax_v2_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Parallax V2 Maps" not in g.inputs or fl.get("_EnableParallaxV2", 0) < 0.5 or "_ParallaxV2Tex" not in tx:
        return False
    texs = []
    for key, out, nc in (("_ParallaxV2Tex", "Layer 1", False), ("_ParallaxV2Tex2", "Layer 2", False), ("_ParallaxV2MaskTex", "Mask", True)):
        img = image(tx.get(key, ""), nc)
        if img:
            texs.append((img, out + " UV", [("Color", out)], "Linear", "REPEAT"))
    box = multi_box(t, "Parallax V2 Maps", ["Layer 1 UV", "Layer 2 UV", "Mask UV"], list(PARV2_MAPS), texs, -2000, by)
    for o in ("Layer 1", "Layer 2"):
        s = box.node.inputs.get(o)
        if s is not None and not s.is_linked:
            s.default_value = (0.0, 0.0, 0.0, 1.0)
    fill_white(box.node, ["Mask"] if not any(x[1] == "Mask UV" for x in texs) else [])
    link_in(t, box, g, "Parallax V2 Maps")
    vals = spec_vals(PARV2_SPEC, js, fl, co)
    vals["Parallax V2"] = True
    put_vals(g, vals)
    return True


def metatron_decal_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Decal Maps" not in g.inputs or fl.get("_EnableMetatronDecal", 0) < 0.5:
        return False
    gradient = "_MetatronDecalTex" not in tx and "_MetatronDecalGradientRange" in co and "_LightMapTex" in tx
    if "_MetatronDecalTex" not in tx and not gradient:
        return False
    texs = []
    img = image(tx.get("_MetatronDecalTex", ""), True)
    if img:
        texs.append((img, "Decal UV", [("Color", "Decal"), ("Alpha", "Decal Alpha")], "Linear", "CLIP"))
    img = image(tx.get("_MetatronDecalMaskTex", ""), True)
    if img:
        texs.append((img, "Mask UV", [("Color", "Mask"), ("Alpha", "Mask Alpha")], "Linear", "REPEAT"))
    if gradient:
        img = image(tx.get("_LightMapTex", ""), True)
        if img:
            texs.append((img, "LightMap UV", [("Alpha", "LightMap Alpha")], "Closest", "EXTEND"))
    box = multi_box(t, "Decal Maps", ["Decal UV", "Mask UV", "LightMap UV"], list(DECAL_MAPS), texs, -2000, by)
    fill_white(box.node, [] if any(x[1] == "Mask UV" for x in texs) else ["Mask", "Mask Alpha"])
    link_in(t, box, g, "Decal Maps")
    vals = spec_vals(DECAL_SPEC, js, fl, co)
    vals["Metatron Decal"] = True
    vals["Decal Gradient"] = gradient
    put_vals(g, vals)
    return True


def face_decal_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Face Decal Maps" not in g.inputs or "_EnableCharacterFaceDecal" not in fl:
        return False
    img = image(tx.get("_CharacterFaceDecalMask", ""), True)
    if not img:
        return False
    box = multi_box(t, "Face Decal Maps", ["Decal UV"], list(FDECAL_MAPS),
                    [(img, "Decal UV", [("Color", "Mask"), ("Alpha", "Mask Alpha")], "Linear", "EXTEND")], -2000, by)
    link_in(t, box, g, "Face Decal Maps")
    vals = spec_vals(FDECAL_SPEC, js, fl, co)
    vals["Face Decal"] = fl.get("_EnableCharacterFaceDecal", 0.0) > 0.5
    put_vals(g, vals)
    return True


def shell_fur_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "gi_shell_fur" in mat:
        del mat["gi_shell_fur"]
    if "Shell Fur Maps" not in g.inputs or fl.get("_EnableShell", 0.0) <= 0.5:
        return False
    hi = image(tx.get("_ShellHeight", ""), True)
    mi = image(tx.get("_ShellMask", ""), True)
    if not (hi and mi):
        return False
    texs = [(hi, "Height UV", [("Color", "Height"), ("Alpha", "Height Alpha")], "Linear", "REPEAT"),
            (hi, "Detail UV", [("Color", "Detail"), ("Alpha", "Detail Alpha")], "Linear", "REPEAT"),
            (hi, "AO UV", [("Color", "AO Height"), ("Alpha", "AO Height Alpha")], "Linear", "REPEAT"),
            (mi, "Mask UV", [("Color", "Mask"), ("Alpha", "Mask Alpha")], "Linear", "REPEAT")]
    box = multi_box(t, "Shell Fur Maps", ["Height UV", "Detail UV", "AO UV", "Mask UV"], list(SHELLF_MAPS), texs, -2000, by)
    link_in(t, box, g, "Shell Fur Maps")
    vals = spec_vals(SHELLF_SPEC, js, fl, co)
    vals["Shell Height Tiling"], vals["Shell Height Offset"] = tex_st(js, "_ShellHeight")
    vals["Shell Fur"] = True
    put_vals(g, vals)
    cfg = {n: float(fl.get(k, d)) for n, k, d in SHELLF_VERTEX}
    cfg["Height"] = hi.name
    cfg["Mask"] = mi.name
    mat["gi_shell_fur"] = json.dumps(cfg)
    return True


STARCLOTH_TEX = (("_StarTex", "Star UV", [("Color", "Star"), ("Alpha", "Star Alpha")], True, "Closest"),
                 ("_StarTex", "Flicker UV", [("Color", "Flicker"), ("Alpha", "Flicker Alpha")], True, "Closest"),
                 ("_StarMask", "UV", [("Color", "Shape")], True, "Linear"),
                 ("_BlockHighlightMask", "UV", [("Color", "Block"), ("Alpha", "Block Alpha")], True, "Linear"),
                 ("_BrightLineTex", "UV", [("Color", "Line"), ("Alpha", "Line Alpha")], False, "Linear"),
                 ("_BrightLineMask", "Line Mask UV", [("Color", "Line Mask"), ("Alpha", "Line Mask Alpha")], True, "Linear"))
STARCLOTH_OUT = (("Star", "RGBA"), ("Star Alpha", "FLOAT"), ("Flicker", "RGBA"), ("Flicker Alpha", "FLOAT"), ("Shape", "RGBA"),
                 ("Block", "RGBA"), ("Block Alpha", "FLOAT"), ("Line", "RGBA"), ("Line Alpha", "FLOAT"), ("Line Mask", "RGBA"),
                 ("Line Mask Alpha", "FLOAT"))


def star_cloth_inputs(mat, t, g, b, js, fl, co, tx, by):
    on = lambda k: fl.get(k, 0) > 0.5
    if on("_EnableSKKCloak"):
        mat["gi_skk_cloak"] = True
        mat["gi_hide_cloak"] = on("_HideCloak")
    elif "gi_skk_cloak" in mat:
        del mat["gi_skk_cloak"]
    if not on("_EnableCharacterSkirkStar") or "Star Cloth Maps" not in g.inputs:
        return False
    texs = []
    for key, uv, links, nc, ip in STARCLOTH_TEX:
        img = image(tx.get(key, ""), nc)
        if img:
            texs.append((img, uv, links, ip, "REPEAT"))
    box = multi_box(t, "Star Cloth Maps", ["Star UV", "Flicker UV", "UV", "Line Mask UV"], list(STARCLOTH_OUT), texs, -2000, by)
    link_in(t, box, g, "Star Cloth Maps")
    ss, so = st_vec(co, "_StarTexST")
    sp, lsp = vec3(co, "_StarTexSpeed"), vec3(co, "_BrightLineMaskSpeed")
    se, esl = float(fl.get("_StarEmissionStrength", 1.0)), float(fl.get("_EmissionStrengthLerp", 0.0))
    put_vals(g, {"Star Cloth": True, "Star Cloth Scale": ss, "Star Cloth Offset": so, "Star Cloth Speed": (sp[0], sp[1], 0.0),
                 "Star Cloth Channel": int(fl.get("_StarTexChannelSwitch", 2)), "Star Cloth Color": colr(co, "_StarColor"),
                 "Star Cloth Flick": on("_StarFlickToggle"), "Star Cloth Flick Color": colr(co, "_StarFlickColor"),
                 "Star Cloth Flick Range": fl.get("_StarFlickRange", 0.2),
                 "Block Light View": fl.get("_BlockHighlightViewWeight", 0.5), "Block Light Range": fl.get("_BlockHighlightRange", 0.9),
                 "Block Light Softness": fl.get("_BlockHighlightSoftness", 0.3),
                 "Block Light Color": colr(co, "_BlockHighlightColor", (0.0, 0.0, 0.0, 1.0)),
                 "Cloth Line Channel": int(fl.get("_BrightLineTexChannelSwitch", 3)), "Cloth Line Color": colr(co, "_BrightLineColor"),
                 "Cloth Line Mask Channel": int(fl.get("_BrightLineMaskChannelSwitch", 3)),
                 "Cloth Line Mask Speed": (lsp[0], lsp[1], 0.0), "Cloth Line Contrast": fl.get("_BrightLineMaskContrast", 1.0),
                 "Emission Strength": min(max(1.0 - (1.0 - se) * (1.0 - esl), 0.0), 1.0)})
    return True


def build_skirk_trans(mat, js, fl, co, tx):
    t = mat.node_tree
    t.nodes.clear()
    b = B(t, -1400, 500)
    b.rowh = 300
    b.new_frame("Textures", rows=3, color=(0.25, 0.2, 0.15), colw=320)
    st = tex_st(js, "_MainTex")
    main = image(tx["_MainTex"], False) if "_MainTex" in tx else None
    mask = image(tx["_OutlineMaskTex"], True) if "_OutlineMaskTex" in tx else None
    mn = uv_image(t, b, main, "_MainTex", "UV0", st) if main else None
    kn = uv_image(t, b, mask, "_OutlineMaskTex", "UV0", st) if mask else None
    b.new_frame("GI Skirk Trans (all game values are inputs on this node)", rows=1, color=(0.15, 0.2, 0.25), colw=320)
    g = b.new("ShaderNodeGroup", "GI Skirk Trans")
    g.node_tree = bpy.data.node_groups["GI Skirk Trans"]
    g.width = 300
    if mn:
        link_in(t, mn.outputs["Color"], g, "Main Tex")
        link_in(t, mn.outputs["Alpha"], g, "Main Tex Alpha")
    if kn:
        link_in(t, kn.outputs["Color"], g, "Outline Mask")
    on = lambda k: fl.get(k, 0) > 0.5
    oc = co.get("_OutLinesColor", {"a": 0.0})
    dc = vec3(co, "_TextureLineDistanceControl", (0.1, 0.6, 1.0))
    vals = {"Main Color": colr(co, "_MainColor"), "Main Color Scaler": fl.get("_MainColorScaler", 1.0),
            "Lights Color": colr(co, "_LightsColor"), "Shadows Color": colr(co, "_ShadowsColor"), "Shadow Area": fl.get("_ShadowArea", 0.5),
            "Specular Colors": colr(co, "_SpecularColors"), "Specular Scales": fl.get("_SpecularScales", 0.0),
            "Specular Ranges": fl.get("_SpecularRanges", 0.05), "Specular Shadow Scales": fl.get("_SpecularShadowScales", 0.0),
            "Texture Line": on("_DummyTextureLine") and kn is not None, "Texture Line Thickness": fl.get("_TextureLineThickness", 0.6),
            "Texture Line Smoothness": fl.get("_TextureLineSmoothness", 0.1), "Texture Line Distance": dc,
            "Fresnel Outline": on("_UseFresnelOutline") and kn is not None, "Fresnel Outline Step": fl.get("_FresnelOutlineStep", 0.7),
            "Outlines Color": colr(co, "_OutLinesColor"), "Outlines Tex Mix": oc.get("a", 0.0), "Alpha": fl.get("_MainAlpha", 1.0)}
    vals["Blend Mode"], vals["Cull Front"] = particle_blend(mat, fl)
    mat.use_backface_culling = fl.get("_CullMode", fl.get("_Cull", 0)) == 2
    put_vals(g, vals)
    b.new_frame("Output", rows=1)
    out = b.new("ShaderNodeOutputMaterial")
    t.links.new(g.outputs["Shader"], out.inputs["Surface"])
    mat["gi_feat"] = "Skirk Trans"
    return {"mode": "skirk_trans", "textures": [n for n in ("_MainTex", "_OutlineMaskTex") if n in tx]}


def raw4(co, key, d):
    v = co.get(key)
    return (v["r"], v["g"], v["b"], v["a"]) if v else d


SHINING_LAYER_KEYS = (("Intensity", "_ShiningIntensity", 1.0), ("Frequency", "_ShiningFrequency", 0.0), ("Density", "_ShiningDensity", 1.0),
                      ("Spec Threshold", "_ShiningSpecularThreshold", 0.5), ("Spec Softness", "_ShiningSpecularSoftness", 0.1),
                      ("Highlight Dark", "_ShiningHighlightDarkIntensity", 0.3), ("Highlight Width", "_ShiningHighlightWidth", 0.3),
                      ("Highlight Softness", "_ShiningHighlightSoftness", 0.1), ("Highlight Strength", "_ShiningHighlightStrength", 1.0),
                      ("Color Blend", "_ShiningColorBlend", 0.0), ("Saturation", "_ShiningSaturation", 1.0),
                      ("Gray Amount", "_ShiningRandomGrayAmount", 0.0), ("Gray Brightness", "_ShiningRandomGrayBrightness", 1.0),
                      ("Shadow Intensity", "_ShiningShadowColorIntensity", 0.8))
SHINING_LAYER_BOOLS = (("Shape", "_UseShiningCustomShape"), ("Full Brightness", "_UseFullBrightnessAnimation"), ("Spec", "_UseShiningSpect"),
                       ("Highlight", "_UseShiningHightLight"), ("Random Gray", "_UseShiningRandomGray"), ("VCol Mask", "_UseShiningVColorMask"))
SHINING_LAYER_INTS = (("Sample", "_ShiningSampleDataIDChannel"), ("Region", "_ShiningCustomIDChannel"), ("VCol Channel", "_ShiningVColorMaskChannel"))
SHINING_ID_KEYS = (("Tiling", "_ShiningTiling_ID%d", 40.0), ("Seed Jitter", "_ShiningDensitySeedJitter_ID%d", 1.0),
                   ("Tile Offset", "_ShiningUVTileRandomOffset_ID%d", 0.0), ("Camera Offset", "_CameraOffsetShining_ID%d", 1.0),
                   ("Random Size", "_ShiningRandomSize_ID%d", 0.0), ("Size Min", "_ShiningRandomSizeMin_ID%d", 1.0),
                   ("Size Max", "_ShiningRandomSizeMax_ID%d", 1.0), ("UV Random", "_ShiningUVRandomOffset_ID%d", 0.0),
                   ("Rotation", "_ShiningRotation_ID%d", 0.0), ("Random Rotation", "_ShiningRandomRotation_ID%d", 0.0),
                   ("Symmetric Axis", "_SymmetricRotationAxisX_ID%d", 0.5))
SHINING_ID_BOOLS = (("On", "_UseID%dUVcustom"), ("Density VCol", "_ShiningDensitySource_ID%d"), ("Random", "_UseRandomCustom_ID%d"),
                    ("Symmetric", "_UseSymmetricRotation_ID%d"))


def shining_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Shining Maps" not in g.inputs or "_ShiningTiling_ID1" not in set(_shader_props().get(shader_name(js)) or ()):
        return False
    kw = mat_keywords(js)
    on = lambda k: fl.get(k, 0) > 0.5
    layers = [k in kw if kw else on("_UseCharacterShining" + s) for k, s in zip(SHINING_LAYER_KEYWORD, SHINING_LAYER_SUFFIX)]
    if not any(layers):
        return False
    smap = on("_UseShiningMap_V2")
    vals = {"Shining": True, "Shining ID From Normal": smap and on("_UseNormalBAsID"),
            "Shining ID Map": smap and not on("_UseNormalBAsID") and on("_UseIDMapSampling"),
            "Shining ID Map Channel": int(fl.get("_ShiningCustomIDMaskChannel_V2", 0)), "Shining Shape Map": smap,
            "Shining Max Distance": fl.get("_ShiningMaxDistance_V2", 1.0), "Shining Far Near": fl.get("_ShiningFarNearBlend_V2", 1.0),
            "Shining Size Near": fl.get("_ShiningSizeNear_V2", 1.0), "Shining Size Far": fl.get("_ShiningSizeFar_V2", 1.0)}
    vals["Shining ID Map Scale"], vals["Shining ID Map Offset"] = tex_st(js, "_ShiningCustomIDMask_V2")
    used = set()
    for i, (lon, suf) in enumerate(zip(layers, SHINING_LAYER_SUFFIX)):
        pre = "Shining Layer %d " % (i + 1)
        vals[pre + "On"] = lon
        for n, key, d in SHINING_LAYER_KEYS:
            vals[pre + n] = fl.get(key + suf, d)
        for n, key in SHINING_LAYER_BOOLS:
            vals[pre + n] = on(key + suf)
        for n, key in SHINING_LAYER_INTS:
            vals[pre + n] = int(fl.get(key + suf, 0))
        vals[pre + "Color"] = colr(co, "_ShiningColor" + suf)
        if lon:
            used.add(min(max(int(fl.get("_ShiningSampleDataIDChannel" + suf, 0)), 0), 3) + 1)
    for k in range(1, 5):
        pre = "Shining Sample %d " % k
        for n, key, d in SHINING_ID_KEYS:
            vals[pre + n] = fl.get(key % k, d)
        for n, key in SHINING_ID_BOOLS:
            vals[pre + n] = on(key % k)
        vals[pre + "On"] = vals[pre + "On"] and k in used
        uvs = int(fl.get("_ShiningUVSwitch_ID%d" % k, 0))
        vals[pre + "UV Set"] = uvs if uvs in (0, 1, 2) and mat_has_uv(mat, "UV%d" % uvs) else 0
        vals[pre + "Density Channel"] = int(fl.get("_ShiningDensityVColorChannel_ID%d" % k, 0))
        vals[pre + "Mask Channel"] = int(fl.get("_ShiningCustomMaskChannel_ID%d" % k, 0))
        rs = raw4(co, "_ShiningCustomIDTextureRectSizeOffset_ID%d" % k, (1.0, 1.0, 0.0, 0.0))
        ms = raw4(co, "_ShiningCustomIDMask_ID%dST" % k, (1.0, 1.0, 0.0, 0.0))
        vals[pre + "Rect Size"], vals[pre + "Rect Offset"] = (rs[0], rs[1], 0.0), (rs[2], rs[3], 0.0)
        vals[pre + "Mask Scale"], vals[pre + "Mask Offset"] = (ms[0], ms[1], 0.0), (ms[2], ms[3], 0.0)
    img = image(tx.get("_ShiningCustomIDMask_V2", ""), True)
    if img:
        texs = [(img, "Sample %d UV" % k, [("Color", "Sample %d" % k), ("Alpha", "Sample %d Alpha" % k)], "Linear", "EXTEND")
                for k in range(1, 5)] + [(img, "ID UV", [("Color", "ID Map"), ("Alpha", "ID Map Alpha")], "Linear", "REPEAT")]
        outs = [x for k in range(1, 5) for x in (("Sample %d" % k, "RGBA"), ("Sample %d Alpha" % k, "FLOAT"))] + \
            [("ID Map", "RGBA"), ("ID Map Alpha", "FLOAT")]
        box = multi_box(t, "Shining Maps", ["Sample %d UV" % k for k in range(1, 5)] + ["ID UV"], outs, texs, -2000, by - 2200)
        link_in(t, box, g, "Shining Maps")
    else:
        vals["Shining Shape Map"] = False
        vals["Shining ID Map"] = False
    put_vals(g, vals)
    mat["gi_shining_samples"] = ",".join(str(k) for k in sorted(used))
    return True


def stockings_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Stockings Maps" not in g.inputs or fl.get("_UseCharacterStockings", 0) < 0.5:
        return False
    if mat_keywords(js) and "ENABLE_CHARACTER_STOCKINGS_ON" not in mat_keywords(js):
        return False
    on = lambda k: fl.get(k, 0) > 0.5
    det = image(tx.get("_StockingsDetailTex", ""), True)
    ramp = image(tx.get("_StockingsShadowRamp", ""), False)
    texs = []
    if det:
        texs += [(det, "Near UV", [("Color", "Near")], "Linear", "REPEAT"),
                 (det, "UV", [("Color", "Detail"), ("Alpha", "Detail Alpha")], "Linear", "REPEAT"),
                 (det, "Pattern UV", [("Color", "Pattern")], "Linear", "REPEAT")]
    if ramp:
        texs.append((ramp, "UV", [("Color", "Ramp")], "Linear", "EXTEND"))
    box = multi_box(t, "Stockings Maps", ["Near UV", "UV", "Pattern UV"],
                    [("Near", "RGBA"), ("Detail", "RGBA"), ("Detail Alpha", "FLOAT"), ("Pattern", "RGBA"), ("Ramp", "RGBA")], texs, -2000, by - 1800)
    if not det:
        box.node.inputs["Near"].default_value = (0.5, 0.5, 1.0, 1.0)
        fill_white(box.node, ["Detail", "Detail Alpha", "Pattern"])
    if not ramp:
        fill_white(box.node, ["Ramp"])
    link_in(t, box, g, "Stockings Maps")
    vals = {"Stockings": True, "Stocking UV Set": 2 if mat_has_uv(mat, "UV2") else 0,
            "Stocking Detail Scale": fl.get("_StockingsDetailScale", 1.0) if det else 0.0,
            "Stocking Tiling Near": fl.get("_StockingsDetailTilingNear", 1.0),
            "Stocking Pattern Tiling": fl.get("_StockingsDetailPattenTiling", 10.0),
            "Stocking Pattern Scale": fl.get("_StockingsDetailPattenScale", 0.0),
            "Stocking Pattern Color": colr(co, "_StockingsDetailPattenColor", (0.0, 0.0, 0.0, 1.0)),
            "Stocking Spec Shift": fl.get("_StockingsSpecularShift", -0.5), "Stocking Spec Range": fl.get("_StockingsSpecularRange", 50.0),
            "Stocking Spec Sharpe": fl.get("_StockingsSpecularSharpe", 1.0), "Stocking Spec Scale": fl.get("_StockingsSpecularScale", 0.0),
            "Stocking Spec Color": colr(co, "_StockingsSpecularColor"),
            "Stocking Detail Spec Range": fl.get("_StockingsSpecularDetailRange", 50.0),
            "Stocking Detail Spec Sharpe": fl.get("_StockingsSpecularDetailSharpe", 1.0),
            "Stocking Detail Spec Scale": fl.get("_StockingsSpecularDetailScale", 0.0),
            "Stocking Detail Spec Color": colr(co, "_StockingsSpecularDetailColor"),
            "Stocking Spec Distance": fl.get("_StockingsSpecularDistance", 3.0), "Stocking Spec Fade": fl.get("_StockingsSpecularFade", 1.0),
            "Stocking Shadow Range": fl.get("_StockingsShadowRange", 1.0), "Stocking Shadow Color": colr(co, "_StockingsShadowColor"),
            "Stocking Second Fresnel": fl.get("_UseSecondFresnel", 0) > 0.0,
            "Stocking Second Range": fl.get("_StockingsSecondShadowRange", 0.5),
            "Stocking Second Soft": fl.get("_StockingsSecondShadowSoft", 0.01),
            "Stocking Second Color": colr(co, "_StockingsSecondShadowColor"),
            "Stocking Light Range": fl.get("_StockingsLightRange", 1.0), "Stocking Light Scale": fl.get("_StockingsLightScale", 1.0),
            "Stocking Light Color": colr(co, "_StockingsLightColor"),
            "Stocking Light Scale Shadow": fl.get("_StockingsLightScaleInShadow", 0.5),
            "Stocking Light Dark Color": colr(co, "_StockingsLightDarkColor"), "Stocking White": on("_UseStockingWhite"),
            "Stocking Gradient": fl.get("_UseGradientStocking", 0) > 0.0,
            "Stocking Gradient Type": int(fl.get("_StockingsGradientTypeChoose", 0)),
            "Stocking Gradient Length": fl.get("_StockingsGradientLength", 1.0),
            "Stocking Gradient Strength": fl.get("_StockingsGradientStrength", 0.5),
            "Stocking Gradient Light": colr(co, "_StockingsGradientLightColor"),
            "Stocking Gradient Dark": colr(co, "_StockingsGradientDarkColor"),
            "Stocking Gradient Ramp": fl.get("_UseGradientStockingRampColor", 0.0) if ramp else 0.0,
            "Stocking Ambient": fl.get("_UseStockingAmbientColor", 0) > 0.0,
            "Stocking Ambient Strength": fl.get("_StockingAmbientColorStrength", 0.0)}
    put_vals(g, vals)
    return True


CUBE_FACES = ("px", "nx", "py", "ny", "pz", "nz")


def cube_equirect(name, w=512):
    old = bpy.data.images.get(name + " (equirect)")
    if old and old.packed_file and tuple(old.size) == (w, w // 2):
        return old
    paths = [TEX.get("%s_%s" % (name, f)) for f in CUBE_FACES]
    if not all(paths):
        return image(name, False) if TEX.get(name) else None
    import numpy as np
    faces = []
    for p in paths:
        fi = bpy.data.images.load(p, check_existing=True)
        a = np.array(fi.pixels[:], dtype=np.float32).reshape(fi.size[1], fi.size[0], fi.channels)[:, :, :3]
        faces.append(a)
        if fi.users == 0:
            bpy.data.images.remove(fi)
    h = w // 2
    u = (np.arange(w) + 0.5) / w
    v = (np.arange(h) + 0.5) / h
    uu, vv = np.meshgrid(u, v)
    phi = (0.5 - uu) * 2.0 * np.pi
    th = (vv - 0.5) * np.pi
    bx, by, bz = np.cos(th) * np.cos(phi), np.cos(th) * np.sin(phi), np.sin(th)
    x, y, z = -bx, bz, -by
    ax, ay, az = np.abs(x), np.abs(y), np.abs(z)
    out = np.zeros((h, w, 3), dtype=np.float32)
    sel = [(ax >= ay) & (ax >= az) & (x > 0), (ax >= ay) & (ax >= az) & (x <= 0), (ay > ax) & (ay >= az) & (y > 0),
           (ay > ax) & (ay >= az) & (y <= 0), (az > ax) & (az > ay) & (z > 0), (az > ax) & (az > ay) & (z <= 0)]
    sc_tc = [(-z, -y, ax), (z, -y, ax), (x, z, ay), (x, -z, ay), (x, -y, az), (-x, -y, az)]
    for i, m in enumerate(sel):
        sc, tc, ma = sc_tc[i]
        f = faces[i]
        fh, fw = f.shape[0], f.shape[1]
        fu = np.clip(((sc[m] / np.maximum(ma[m], 1e-6)) + 1.0) * 0.5, 0.0, 1.0)
        fv = np.clip(((tc[m] / np.maximum(ma[m], 1e-6)) + 1.0) * 0.5, 0.0, 1.0)
        px = np.minimum((fu * fw).astype(int), fw - 1)
        py = np.minimum(((1.0 - fv) * fh).astype(int), fh - 1)
        out[m] = f[py, px]
    if old:
        old.name = name + " (equirect old)"
    img = bpy.data.images.new(name + " (equirect)", w, h, alpha=False)
    img.colorspace_settings.name = "sRGB"
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = out
    img.pixels.foreach_set(rgba.ravel())
    img.update()
    img.pack()
    if old:
        old.user_remap(img)
        bpy.data.images.remove(old)
    return img


def uber_crystal_inputs(mat, t, g, b, js, fl, co, tx, by):
    declared = set(_shader_props().get(shader_name(js)) or ())
    if "Uber Crystal Maps" not in g.inputs or not CRYSTAL_BLOCK <= declared:
        return False
    on = lambda k: fl.get(k, 0) > 0.5
    kw = mat_keywords(js)
    kon = lambda k, f: (k in kw) if kw else on(f)
    feats = {"Refraction": kon("ENABLE_CRYSTAL_REFRACTION_ON", "_EnableRefraction"),
             "Internal": kon("ENABLE_FAKEDIAMONDINTERNAL_LIGHT_ON", "_EnableFakeDiamondInternalLight"),
             "Cube": kon("ENABLE_CRYSTAL_CUBEMAP_ON", "_EnableCubeMap"), "MatCap": kon("ENABLE_CRYSTAL_MATCAP_ON", "_EnableMatCap"),
             "PBR": on("_EnablePBRLighting"), "Fresnel": on("_EnableFresnel"),
             "Parallax": kon("ENABLE_CRYSTAL_PARALLAX_ON", "_EnableParallax")}
    if not any(feats[k] for k in ("Refraction", "Internal", "Cube", "MatCap", "Parallax")):
        return False
    plx = image(tx.get("_ParallaxTex", ""), True) if feats["Parallax"] else None
    feats["Parallax"] = feats["Parallax"] and bool(plx)
    facet = image(tx.get("_NormalTex", ""), True) if feats["Internal"] else None
    mcap = image(tx.get("_MatCap", ""), False) if feats["MatCap"] else None
    cube = cube_equirect(tx.get("_CubeMap", "")) if feats["Cube"] and tx.get("_CubeMap") else None
    feats["Internal"] = feats["Internal"] and bool(facet)
    feats["MatCap"] = feats["MatCap"] and bool(mcap)
    feats["Cube"] = feats["Cube"] and bool(cube)
    texs = []
    if facet:
        texs.append((facet, "Facet UV", [("Color", "Facet")], "Closest", "REPEAT"))
    if mcap:
        texs.append((mcap, "MatCap UV", [("Color", "MatCap"), ("Alpha", "MatCap Alpha")], "Linear", "EXTEND"))
    if plx:
        texs.append((plx, "Parallax UV", [("Color", "Parallax")], "Linear", "REPEAT"))
        texs.append((plx, "Parallax Mask UV", [("Alpha", "Parallax Mask")], "Linear", "EXTEND"))
        texs.append((plx, "Parallax Flow UV", [("Color", "Parallax Flow"), ("Alpha", "Parallax Flow Alpha")], "Linear", "REPEAT"))
    box = multi_box(t, "Uber Crystal Maps", list(UBERCRYSTAL_UVS), list(UBERCRYSTAL_MAPS), texs, -2000, by - 2600)
    if cube:
        en = t.nodes.new("ShaderNodeTexEnvironment")
        en.label = "_CubeMap"
        en.image = cube
        en.parent = box.node.parent
        ci = next(n for n in t.nodes if n.bl_idname == "NodeClosureInput" and n.parent == box.node.parent)
        t.links.new(ci.outputs["Cube Dir"], en.inputs["Vector"])
        t.links.new(en.outputs["Color"], box.node.inputs["Cube"])
        mat["gi_cube_from_faces"] = cube.name
    link_in(t, box, g, "Uber Crystal Maps")
    vals = {"Uber Crystal": True, "Uber Crystal IOR": fl.get("_RefractionIOR", 1.5), "Uber Crystal Tex Scale": fl.get("_TexScale", 1.0),
            "Uber Crystal Power": fl.get("_PowerExponent", 1.0), "Uber Crystal Internal Color": colr(co, "_InternalLightColor"),
            "Uber Crystal Metallic": fl.get("_Metallic", 0.0), "Uber Crystal F0": fl.get("_F0", 0.04),
            "Uber Crystal Roughness": fl.get("_Roughness", 0.5), "Uber Crystal Spec Color": colr(co, "_SpecCol"),
            "Uber Crystal Cube Inverse": on("_CubeMapDirInverseToggle"), "Uber Crystal Cube Brightness": fl.get("_CubeMapBrightness", 1.0),
            "Uber Crystal MatCap Size": fl.get("_MatCapSize", 1.0), "Uber Crystal Face To Cam": on("_FaceToCamToggle"),
            "Uber Crystal MatCap Hue": fl.get("_MatCapHueShift", 0.0), "Uber Crystal MatCap Intensity": fl.get("_MatCapIntensity", 1.0),
            "Uber Crystal Fresnel Power": fl.get("_FresnelPower", 5.0), "Uber Crystal Fresnel Scale": fl.get("_FresnelScale", 1.0),
            "Uber Crystal Fresnel Invert": on("_FresnelInvert"), "Uber Crystal Fresnel Additive": on("_FresnelColorAdditive"),
            "Uber Crystal Fresnel Color": colr(co, "_FresnelColor"), "Uber Crystal Use Input": int(fl.get("_UseInput", 0)),
            "Uber Crystal Alpha": fl.get("_Alpha", 1.0), "Uber Crystal Blend Mode": int(fl.get("_BlendMode", 0)),
            "Uber Crystal HDR Protect": on("_ColorBlendHDRProtect"), "Uber Crystal Base One": on("_EnableBaseOne"),
            "Uber Crystal Mask Channel": int(fl.get("_CrystalMaskCH", 0)),
            "Uber Crystal Parallax Dispersion": fl.get("_ParallaxDispersion", 0.0),
            "Uber Crystal Parallax Tint": colr(co, "_ParallaxTint"), "Uber Crystal Parallax Mask": on("_UseParallaxMask"),
            "Uber Crystal Parallax Mask Color": colr(co, "_ParallaxMaskColor"), "Uber Crystal Parallax Flow": on("_ParallaxFlowUVSwitch"),
            "Uber Crystal Parallax Flow Channel": int(fl.get("_ParallaxTexFlowChannelSwitch", 0)),
            "Uber Crystal Parallax Flow Speed": fl.get("_ParallaxFlowSpeed", 0.0),
            "Uber Crystal Parallax Flow Distortion": fl.get("_ParallaxFlowDistortionCorrect", 0.5),
            "Uber Crystal Parallax Blend": fl.get("_ParallaxBlendAmount", 0.0)}
    fpar = co.get("_ParallaxFlowParameters") or {"r": 0.2, "g": 0.3, "b": 0.4, "a": 0.6}
    vals["Uber Crystal Parallax Flow Ramp"] = (fpar["r"], fpar["g"], fpar["b"])
    vals["Uber Crystal Parallax Flow Ramp W"] = fpar["a"]
    vals["Uber Crystal Parallax Tiling"], vals["Uber Crystal Parallax Offset"] = tex_st(js, "_ParallaxTex")
    for k, v in feats.items():
        vals["Uber Crystal " + k] = v
    put_vals(g, vals)
    return True


def effect_blend_inputs(mat, t, g, b, js, fl, co, tx, by):
    sn = shader_name(js)
    if "Effect Blend On Top" not in g.inputs or _sh(sn, STAGES_SHADERS):
        return False
    if not effect_blend_family(sn):
        if not fresnel_only_family(sn):
            return False
        vals = fresnel_vals(fl, co)
        vals.update({"Fresnel": _kon("ENABLE_FRESNEL_ON", "_EnableFresnel", fl), "Effect Blend": False, "Effect Blend On Top": True})
        put_vals(g, vals)
        return vals["Fresnel"]
    kw = mat_keywords(js)
    kon = lambda k, f: (k in kw) if kw else fl.get(f, 0) > 0.5
    vals = fresnel_vals(fl, co)
    vals.update({"Fresnel": kon("ENABLE_FRESNEL_ON", "_EnableFresnel"), "Effect Blend": kon("ENABLE_EFFECT_BLEND_ON", "_EnableEffectBlend"),
                 "Effect Blend Mode": int(fl.get("_EffectBlendTypeSwitch", 0)), "Effect Blend Opacity": fl.get("_EffectBlendOpacity", 1.0),
                 "Effect Blend Channel": int(fl.get("_VertexColorMaskSwitch", 0)), "Effect Blend On Top": True})
    if fresnel_add_family(sn) and "Effect Blend Add" in g.inputs:
        vals.update({"Effect Blend Add": True, "Fresnel Alpha": abs(fl.get("_FresnelAlpha", 0.0) - 1.0) < 0.5})
    put_vals(g, vals)
    return vals["Fresnel"] or vals["Effect Blend"]


def fresnel_noise_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Fresnel Noise Maps" not in g.inputs:
        return False
    kw = mat_keywords(js)
    if not ((("ENABLE_FRESNEL_NOISES_ON" in kw) if kw else fl.get("_EnableFresnelNoises", 0) > 0.5)):
        return False
    img = image(tx["_FresnelNoiseTexs"], True) if tx.get("_FresnelNoiseTexs") else None
    if img:
        box = multi_box(t, "Fresnel Noise Maps", ["Noise UV"], list(FNOISE_MAPS),
                        [(img, "Noise UV", [("Color", "Fresnel Noise")], "Linear", "REPEAT")], -2000, by - 2600)
        link_in(t, box, g, "Fresnel Noise Maps")
    mk = image(tx["_FresnelMaskTexs"], True) if tx.get("_FresnelMaskTexs") else None
    if mk:
        n = uv_image(t, b, mk, "fresnel mask", "UV0", ((1.0, 1.0, 0.0), (0.0, 0.0, 0.0)))
        link_in(t, n.outputs["Color"], g, "Fresnel Noise Mask")
    vals = spec_vals(FNOISE_SPEC, js, fl, co)
    vals["Fresnel Noise"] = True
    vals["Fresnel Noise Tex"] = bool(img)
    put_vals(g, vals)
    return True


def sdf_crack_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "SDF Crack Maps" not in g.inputs:
        return False
    kw = mat_keywords(js)
    kon = lambda k, f: (k in kw) if kw else fl.get(f, 0) > 0.5
    K = "_CharacterWildHuntSDFCrack"
    main = kon("ENABLE_CHARACTER_WILD_HUNT_SDF_CRACK_ON", "_EnableCharacterWildHuntSDFCrack") and bool(tx.get(K + "Mask"))
    simple = kon("ENABLE_CHARACTER_WILD_HUNT_SDF_CRACK_SIMPLE_ON", "_EnableCharacterWildHuntSDFCrackSimple") and bool(tx.get(K + "SimpleMask"))
    if not (main or simple):
        return False
    texs = []
    for key, uv, out in ((K + "Mask", "Crack Mask UV", "Crack Mask"), (K + "GradientTintMask", "Crack Tint UV", "Crack Tint Mask"),
                         (K + "DetailTex", "Crack Detail UV", "Crack Detail"), (K + "SimpleMask", "Crack Simple UV", "Crack Simple Mask")):
        img = image(tx.get(key, ""), True) if tx.get(key) else None
        if img:
            texs.append((img, uv, [("Color", out), ("Alpha", out + " Alpha")], "Linear", "REPEAT"))
    box = multi_box(t, "SDF Crack Maps", list(SDFCRACK_UVS), list(SDFCRACK_MAPS), texs, -2000, by - 2600)
    link_in(t, box, g, "SDF Crack Maps")
    vals = spec_vals(SDFCRACK_SPEC, js, fl, co)
    vals["SDF Crack"] = True
    vals["Crack Main"] = main
    vals["Crack Simple"] = simple
    vals["Crack Tint"] = vals["Crack Tint"] and bool(tx.get(K + "GradientTintMask"))
    vals["Crack Detail"] = vals["Crack Detail"] and bool(tx.get(K + "DetailTex"))
    put_vals(g, vals)
    return True


def mermaid_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Mermaid Maps" not in g.inputs or "_GelSegmentCount" not in fl:
        return False
    vals = spec_vals(MERMAID_SPEC, js, fl, co)
    mcap = image(tx.get("_MatCap", ""), False) if vals["Mermaid MatCap"] else None
    cube = cube_equirect(tx.get("_CubeMap", "")) if vals["Mermaid Cube"] and tx.get("_CubeMap") else None
    vals["Mermaid MatCap"] = bool(mcap)
    vals["Mermaid Cube"] = bool(cube)
    texs = [(mcap, "MatCap UV", [("Color", "MatCap"), ("Alpha", "MatCap Alpha")], "Linear", "EXTEND")] if mcap else []
    box = multi_box(t, "Mermaid Maps", ["Cube Dir", "Refract Dir", "MatCap UV"], list(MERMAID_MAPS), texs, -2000, by - 2600)
    if cube:
        ci = next(n for n in t.nodes if n.bl_idname == "NodeClosureInput" and n.parent == box.node.parent)
        for out, src in (("Cube", "Cube Dir"), ("Refract", "Refract Dir")):
            en = t.nodes.new("ShaderNodeTexEnvironment")
            en.label = "_CubeMap"
            en.image = cube
            en.parent = box.node.parent
            t.links.new(ci.outputs[src], en.inputs["Vector"])
            t.links.new(en.outputs["Color"], box.node.inputs[out])
        mat["gi_cube_from_faces"] = cube.name
    link_in(t, box, g, "Mermaid Maps")
    gel = image(tx.get("_GelPlaneTex", ""), True) if vals["Mermaid Bubbles"] else None
    vals["Mermaid Bubbles"] = bool(gel)
    if gel:
        gbox = multi_box(t, "Gel Maps", ["Gel UV"], list(GEL_MAPS), [(gel, "Gel UV", [("Color", "Gel")], "Linear", "REPEAT")],
                         -2000, by - 3200)
        link_in(t, gbox, g, "Gel Maps")
        mat["gi_gel_count"] = max(2, min(GEL_POINTS, int(fl.get("_GelSegmentCount", GEL_POINTS))))
        mat["gi_gel_length"] = float(fl.get("_GelStripLength", 1.0))
    else:
        for k in ("gi_gel_count", "gi_gel_length"):
            if k in mat:
                del mat[k]
    vals["Mermaid"] = True
    put_vals(g, vals)
    return True


def char_dissolve_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Dissolve Maps" not in g.inputs or "_CharacterDirectionDissolveTex" not in tx:
        return False
    vals = spec_vals(CDIS_SPEC, js, fl, co)
    for n, typ, d, k in CDIS_SPEC:
        if k.endswith(".a"):
            vals[n] = float((co.get(k[:-2]) or {}).get("a", d))
    if not (vals["Char Dissolve"] or vals["Char Dissolve 2"]):
        return False
    noise = image(tx.get("_NoiseTex", ""), True) if vals["Dissolve Noise"] else None
    vals["Dissolve Noise"] = bool(noise)
    texs = []
    if noise:
        texs = [(noise, "Noise UV", [("Color", "Noise"), ("Alpha", "Noise Alpha")], "Linear", "REPEAT"),
                (noise, "Mask UV", [("Color", "Mask"), ("Alpha", "Mask Alpha")], "Linear", "REPEAT")]
    box = multi_box(t, "Dissolve Noise Maps", ["Noise UV", "Mask UV"], list(CDIS_NOISE_MAPS), texs, -2000, by - 2600)
    link_in(t, box, g, "Dissolve Noise Maps")
    texs = []
    for key, out, feat in (("_CharacterDirectionDissolveTex", "Dissolve", "Char Dissolve"),
                           ("_CharacterDirectionDissolveTex_CopyID_1", "Dissolve 2", "Char Dissolve 2")):
        img = image(tx.get(key, ""), True) if vals[feat] else None
        vals[feat] = bool(img)
        if img:
            texs.append((img, out + " UV", [("Color", out), ("Alpha", out + " Alpha")], "Linear", "REPEAT"))
    box = multi_box(t, "Dissolve Maps", ["Dissolve UV", "Dissolve 2 UV"], list(CDIS_MAPS), texs, -2000, by - 2900)
    link_in(t, box, g, "Dissolve Maps")
    texs = []
    for key, out in (("_CharacterDirectionDissolveEdgeRamp", "Ramp"), ("_CharacterDirectionDissolveEdgeRamp_CopyID_1", "Ramp 2")):
        img = image(tx.get(key, ""), False)
        if img:
            texs.append((img, out + " UV", [("Color", out)], "Linear", "EXTEND"))
    box = multi_box(t, "Dissolve Ramp Maps", ["Ramp UV", "Ramp 2 UV"], list(CDIS_RAMP_MAPS), texs, -2000, by - 3200)
    link_in(t, box, g, "Dissolve Ramp Maps")
    if not (vals["Char Dissolve"] or vals["Char Dissolve 2"]):
        return False
    put_vals(g, vals)
    return True


def ns_vals(spec, js, fl, co):
    vals = spec_vals(spec, js, fl, co)
    for n, typ, d, k in spec:
        if k.endswith(".ba"):
            c = co.get(k[:-3]) or {}
            vals[n] = (c.get("b", d[0]), c.get("a", d[1]), 0.0)
    return vals


def nightsoul_boxes(t, tx, g, by, mask=False):
    noise = image(tx.get("_NyxStateOutlineNoise", ""), True)
    ramp = image(tx.get("_NyxStateOutlineColorRamp", ""), False)
    if not (noise and ramp):
        return False
    box = multi_box(t, "Nightsoul Noise Maps", ["Noise UV"], list(NIGHTSOUL_NOISE),
                    [(noise, "Noise UV", [("Color", "Noise")], "Linear", "REPEAT")], -2000, by - 2600)
    link_in(t, box, g, "Nightsoul Noise Maps")
    box = multi_box(t, "Nightsoul Ramp Maps", ["Ramp UV", "Ramp Day UV"], list(NIGHTSOUL_RAMP),
                    [(ramp, "Ramp UV", [("Color", "Ramp")], "Linear", "EXTEND"),
                     (ramp, "Ramp Day UV", [("Color", "Ramp Day")], "Linear", "EXTEND")], -2000, by - 2900)
    link_in(t, box, g, "Nightsoul Ramp Maps")
    if mask:
        mimg = image(tx.get("_TempNyxStatePaintMaskTex", ""), True)
        texs = [(mimg, "Mask UV", [("Color", "Mask"), ("Alpha", "Mask Alpha")], "Linear", "REPEAT")] if mimg else []
        box = multi_box(t, "Nightsoul Mask Maps", ["Mask UV"], list(NIGHTSOUL_MASK), texs, -2000, by - 3200)
        if not mimg:
            for nm in ("Mask", "Mask Alpha"):
                s = box.node.inputs.get(nm)
                if s is not None and not s.is_linked and hasattr(s, "default_value"):
                    s.default_value = 0.0 if s.type == "VALUE" else (0.0, 0.0, 0.0, 1.0)
        link_in(t, box, g, "Nightsoul Mask Maps")
    return True


def nightsoul_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Nightsoul Mask Maps" not in g.inputs or not nightsoul_boxes(t, tx, g, by, True):
        return False
    vals = ns_vals(NIGHTSOUL_SHELL, js, fl, co)
    vals.update(ns_vals(NIGHTSOUL_SPEC, js, fl, co))
    vals["Nightsoul"] = True
    put_vals(g, vals)
    if not mat.get("hjt_fx_started") and "NyxState" not in shader_name(js):
        mat["hjt_fx_start_off"] = ",".join(s for s in (str(mat.get("hjt_fx_start_off") or ""), "Nightsoul") if s)
    return True


def noise_flow_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Noise Flow Maps" not in g.inputs or fl.get("_EnableCharacterNoiseFlowUv", 0) < 0.5:
        return False
    noise = image(tx.get("_NoiseflowTex", ""), True)
    if not noise:
        return False
    warp = image(tx.get("_FlowWarpTex", ""), True)
    texs = [(noise, "Noise UV", [("Color", "Noise")], "Linear", "REPEAT")]
    if warp:
        texs.append((warp, "Warp UV", [("Color", "Warp")], "Linear", "REPEAT"))
    link_in(t, multi_box(t, "Noise Flow Maps", ["Noise UV", "Warp UV"], list(NOISEFLOW_MAPS), texs, -2000, by - 3500), g,
            "Noise Flow Maps")
    vals = spec_vals(NOISEFLOW_SPEC, js, fl, co)
    vals["Noise Flow Speed"] = (fl.get("_NoiseflowSpeedX", 0.0), fl.get("_NoiseflowSpeedY", 0.0), 0.0)
    vals["Noise Flow Warp Speed"] = (fl.get("_FlowWarpSpeedX", 0.0), fl.get("_FlowWarpSpeedY", 0.0), 0.0)
    if not warp:
        vals["Noise Flow Warp Intensity"] = 0.0
    vals["Noise Flow"] = True
    put_vals(g, vals)
    return True


def status_frozen_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Status Frozen Maps" not in g.inputs:
        return False
    texs = []
    for name, uv, out in STATUS_FROZEN_TEX:
        img = image(name, True)
        if img:
            texs.append((img, uv, [("Color", out)], "Linear", "REPEAT"))
    box = multi_box(t, "Status Frozen Maps", ["Normal UV", "Bump UV", "Ice UV", "Cube Dir"], list(STATUS_FROZEN_MAPS), texs,
                    -2000, by - 3800)
    cube = cube_equirect(STATUS_FROZEN_CUBE)
    if cube:
        en = t.nodes.new("ShaderNodeTexEnvironment")
        en.label = "Frozen cube"
        en.image = cube
        en.parent = box.node.parent
        ci = next(n for n in t.nodes if n.bl_idname == "NodeClosureInput" and n.parent == box.node.parent)
        t.links.new(ci.outputs["Cube Dir"], en.inputs["Vector"])
        t.links.new(en.outputs["Color"], box.node.inputs["Cube"])
    have = {o for _, _, outs, _, _ in texs for _, o in outs}
    if "Normal" not in have:
        box.node.inputs["Normal"].default_value = (0.5, 0.5, 1.0, 1.0)
    link_in(t, box, g, "Status Frozen Maps")
    put_vals(g, {"Status Frozen": True, "Status Frozen Intensity": 0.9})
    return True


def status_petrified_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Status Petrified Maps" not in g.inputs:
        return False
    img = image(STATUS_PETRIFIED_TEX, True)
    texs = [(img, "Rock UV", [("Color", "Rock")], "Linear", "REPEAT")] if img else []
    box = multi_box(t, "Status Petrified Maps", ["Rock UV"], list(STATUS_PETRIFIED_MAPS), texs, -2000, by - 4100)
    if not img:
        box.node.inputs["Rock"].default_value = (1.0, 0.0, 0.0, 1.0)
    link_in(t, box, g, "Status Petrified Maps")
    put_vals(g, {"Status Petrified": True, "Status Petrified Intensity": 1.0})
    return True


def fake_point_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Fake Point Maps" not in g.inputs or fl.get("_UseFakePoint", 0) < 0.5:
        return False
    img = image(tx.get("_FakePointNoiseTex", ""), True)
    if not img:
        return False
    link_in(t, multi_box(t, "Fake Point Maps", ["Noise UV"], list(FAKEPOINT_MAPS),
                         [(img, "Noise UV", [("Color", "Noise")], "Linear", "REPEAT")], -2000, by - 4400), g, "Fake Point Maps")
    vals = {n: d for n, t_, d in FAKEPOINT_SPEC}
    kind = "face" if mat_role(js) == "face" else "leather" if "Leather" in shader_name(js) else ""
    vals.update(FAKEPOINT_KIND.get(kind, {}))
    vals["Fake Point"] = fl.get("_EnableFakePoint", 0) > 0.5 or FLAME_STATE
    put_vals(g, vals)
    return True


def uber_hand_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Hand Effect Maps" not in g.inputs or fl.get("_EnableHandEffect", 0) < 0.5:
        return False
    main = image(tx.get("_HandEffectMainTex", ""), True)
    if not main:
        return False
    texs = [(main, "Tex %d UV" % k, [("Color", "Tex %d" % k), ("Alpha", "Tex %d Alpha" % k)], "Linear", "REPEAT") for k in range(1, 6)]
    mask = image(tx.get("_HandEffectMaskTex", ""), True)
    if mask:
        texs.append((mask, "Mask UV", [("Color", "Mask")], "Linear", "REPEAT"))
    link_in(t, multi_box(t, "Hand Effect Maps", ["Tex %d UV" % k for k in range(1, 6)] + ["Mask UV"], list(HAND_MAPS), texs,
                         -2000, by - 4800), g, "Hand Effect Maps")
    vals = spec_vals(UHAND_SPEC, js, fl, co)
    for k in range(1, 6):
        c = co.get("_HandEffectLayer%dTiling" % k)
        if c:
            vals["Hand Layer %d Scale" % k] = (c["r"], c["g"], 0.0)
            vals["Hand Layer %d Offset" % k] = (c["b"], c["a"], 0.0)
        vals["Hand Layer %d Speed" % k] = (fl.get("_HandEffectLayer%dSpeedU" % k, 0.0), fl.get("_HandEffectLayer%dSpeedV" % k, 0.0), 0.0)
    users = [o for o in model_objs(col) if o.type == "MESH" and any(m == mat for m in o.data.materials)]
    if users and not any("UV2" in o.data.uv_layers for o in users):
        vals["Hand UV Set"] = 1
    vals["Hand Effect"] = True
    put_vals(g, vals)
    return True


def fake_point_empty():
    from mathutils import Matrix, Vector
    users = [o for o in model_objs(col) if o.type == "MESH" and any(
        m and char_node(m) is not None and "Fake Point" in char_node(m).inputs for m in o.data.materials)]
    if not users:
        return None
    name = AGENT + "_FakePoint"
    e = bpy.data.objects.get(name)
    arm = next((o.find_armature() for o in users if o.find_armature()), None)
    bones = arm.data.bones if arm else ()
    bone = next((bn for bn in bones if bn.name.endswith(" Pelvis")), None) or bones.get("DEF-spine") if arm else None
    bone = bone or next((bn for bn in bones if bn.name.lower() in ("pelvis", "hips", "def-pelvis", "def-hips")), None)
    if e is None:
        e = bpy.data.objects.new(name, None)
        e.empty_display_type = "SPHERE"
        e.empty_display_size = 0.06
    if e.parent is None or (bone is not None and e.parent_bone != bone.name):
        base = arm.matrix_world @ bone.head_local if bone else users[0].matrix_world.translation
        target = Matrix.Translation(Vector(base) + Vector(FAKEPOINT_OFFSET))
        if arm:
            e.parent = arm
            e.parent_type = "BONE" if bone else "OBJECT"
            e.parent_bone = bone.name if bone else ""
        if bone:
            e.matrix_parent_inverse = Matrix.Identity(4)
            e.matrix_basis = (arm.matrix_world @ bone.matrix_local @ Matrix.Translation((0.0, bone.length, 0.0))).inverted() @ target
        bpy.context.view_layer.update()
        if not bone:
            e.matrix_world = target
    if not e.users_collection:
        col.objects.link(e)
    for o in model_objs(col):
        if o.type != "MESH":
            continue
        o[FAKEPOINT_ATTR] = (0.0, 0.0, 0.0)
        for i, axis in enumerate("XYZ"):
            o.driver_remove('["%s"]' % FAKEPOINT_ATTR, i)
            drv = o.driver_add('["%s"]' % FAKEPOINT_ATTR, i).driver
            drv.type = "AVERAGE"
            v = drv.variables.new()
            v.type = "TRANSFORMS"
            v.targets[0].id = e
            v.targets[0].transform_type = "LOC_" + axis
            v.targets[0].transform_space = "WORLD_SPACE"
    return e.name


def status_dissolve_inputs(mat, t, g, b, js, fl, co, tx, by):
    if (globals().get("STATUS") or "") != "dissolve" or "Status Dissolve Maps" not in g.inputs:
        return False
    texs = []
    for name, uv, out, ip, ext in STATUS_DISSOLVE_TEX:
        img = image(name, True)
        if img:
            texs.append((img, uv, [("Color", out)], ip, ext))
    box = multi_box(t, "Status Dissolve Maps", ["Dissolve UV", "Pattern UV"], list(STATUS_DISSOLVE_MAPS), texs, -2000, by - 4400)
    link_in(t, box, g, "Status Dissolve Maps")
    put_vals(g, STATUS_DISSOLVE)
    return True


def status_death_noise(t, b, g):
    img = image(STATUS_DEATH_NOISE, True)
    if img:
        link_in(t, uv_image(t, b, img, "Death noise", "UV0").outputs["Color"], g, "Death Noise")
    return bool(img)


def status_death_inputs(mat, t, g, b, js, fl, co, tx, by):
    if (globals().get("STATUS") or "") != "death" or "Death Dissolve" not in g.inputs:
        return False
    status_death_noise(t, b, g)
    put_vals(g, STATUS_DEATH)
    return True


def veil_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Veil Alpha" not in g.inputs:
        return False
    put_vals(g, veil_values(fl))
    put_vals(g, {"Rim": False, "Self Shadow": False, "Alpha Clip": False})
    return True


def char_lamp_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Lamp Maps" not in g.inputs or is_weapon(js):
        return False
    if not lamp_inputs(t, g, b, js, fl, co, tx, by):
        return False
    kw = mat_keywords(js)
    if kw:
        two = "ENABLE_CHARACTER_EMISSION_TWO_COLOR_ON" in kw and g.inputs["Lamp Two Color"].default_value
        fire = "ENABLE_CHARACTER_FIRE_LIGHT_ON" in kw and g.inputs["Lamp Fire Light"].default_value
        set_input(g, "Lamp Two Color", two)
        set_input(g, "Lamp Fire Light", fire)
        set_input(g, "Weapon Lamp", two or fire)
        return two or fire
    return True


def character_style_inputs(mat, t, g, b, js, fl, co, tx, by):
    if "Character Style Maps" not in g.inputs:
        return False
    name = (CHAR_DATA.get("style_textures") or {}).get("Character Style Maps")
    img = image(name, True) if name else None
    if img:
        link_in(t, multi_box(t, "Character Style Maps", ["Warp UV"], list(CSTYLE_MAPS),
                             [(img, "Warp UV", [("Color", "Warp")], "Linear", "REPEAT")], -2000, by - 4800), g, "Character Style Maps")
    put_vals(g, {n: d for n, t_, d, k in CSTYLE_SPEC})
    put_vals(g, {"Shadow Style": False, "Dissolve Style": False})
    return True


PROP_STAGES = ((veil_inputs, "Veil"), (stockings_inputs, "Stockings"), (shining_inputs, "Shining"), (uber_crystal_inputs, "Crystal"), (sdf_crack_inputs, "SDF Crack"), (fresnel_noise_inputs, "Fresnel Noise"), (v2_inputs, "Base V2"), (yuv_eye_inputs, "YUV Eye"), (depth_eye_inputs, "Depth Eye"), (skin_tone_inputs, "Skin Tone"), (dissolve_lerp_inputs, "Dissolve Lerp"), (cutoff_mask_inputs, "Cutoff Mask"), (material_mask_inputs, "Material Mask IDs"), (track_inputs, "Track"), (devourer_simple_inputs, "Devourer Simple"), (water_animal_inputs, "Water Animal"), (magnetic_inputs, "Magnetic"), (tint_blend_inputs, "Tint Blend"), (nbr_prop_inputs, "Nbr Specular"), (starflow_prop_inputs, "Starflow"), (effect_blend_inputs, "Effect Blend"),
               (mermaid_inputs, "Mermaid"), (char_dissolve_inputs, "Character Dissolve"), (char_lamp_inputs, "Weapon Lamp"),
               (nightsoul_inputs, "Nightsoul"), (noise_flow_inputs, "Noise Flow"), (status_frozen_inputs, "Status Frozen"),
               (status_petrified_inputs, "Status Petrified"), (status_death_inputs, "Death"),
               (status_dissolve_inputs, "Status Dissolve"),
               (fake_point_inputs, "Fake Point"), (uber_hand_inputs, "Hand Effect"),(character_style_inputs, "Character Style"),
               (star_cloth_inputs, "Star Cloth"), (data_stripe_inputs, "Data Stripe"), (iridescence_inputs, "Stripe Iridescence"),
               (parallax_v2_inputs, "Parallax V2"), (metatron_decal_inputs, "Metatron Decal"), (star_twinkle_inputs, "Star Twinkle"),
               (shell_fur_inputs, "Shell Fur"),
               (sparkle_inputs, "Sparkle"), (light_flow_inputs, "Light Flow"), (mask_ramp_inputs, "Mask Ramp"),
               (sdf_spec_inputs, "SDF Spec"))
INVISIBLE = ("/Character_Uber_SimpleGranite",)
FORCE_TOON = ("/Character_SRP_Frozen", "/Character_Uber_MosterDitherAlpha", "/Character_Uber_SimpleGranite",
              "/Character_Uber_MonsterGranite", "/Character_Uber_MonsterGraniteSimple", "/MonsterDeath", "/Effect_MonsterDie",
              "/Character_Uber_NbrBase", "/Character_SRP_Crystal")
MONSTER_STAGES = (("/Character_Uber_FresnelParallax", fp_inputs, "Effect Stages", None, 1.0),
                  ("/Character_SRP_Crystal", crystal_inputs, "Crystal", None, 1.0),
                  ("/Character_SRP_Frozen", frozen_inputs, "Frozen", None, None),
                  ("/Character_Uber_NbrBase", nbrbase_inputs, "Emission Ramp", None, 1.0),
                  (magforce_family, magforce_inputs, "Mag Force", None, 1.0),
                  ("/Character_Uber_MonsterGranite", granite_inputs, "Granite", None, 0.0),
                  ("/Character_Uber_MonsterGraniteSimple", granite_inputs, "Granite", None, 0.0),
                  ("/Character_Uber_SimpleGranite", simple_granite_inputs, "Granite", None, 0.0),
                  ("/Character_Uber_MosterDitherAlpha", dither_inputs, "Death", None, None),
                  ("/MonsterDeath", monster_death_inputs, "Death", None, 0.0),
                  ("/Effect_MonsterDie", monster_death_inputs, "Death", None, 1.0),
                  ("/Character_Uber_Monster_Watcher_Normal", watcher_inputs, "Starflow", None, 1.0),
                  ("/Monster_Lava_Liquid", old_lava_inputs, "Lava", None, None),
                  ("/ColorBlend_UV2", colorblend_inputs, "Color Blend UV2", None, None),
                  ("/Furina_VerAnim", furina_inputs, "Palette", 0.0, 0.0),
                  ("/Monster_Necalevia", necalevia_inputs, "Necalevia", 1.0, None),
                  ("/Monster_Devourer", devourer_inputs, "Devourer", 1.0, None),
                  ("/Monster_Eldritch_Tentacle", eldritch_inputs, "Eldritch", 1.0, None),
                  ("/Monster_MachinaIustitia_LerpTex", lerptex_inputs, "Lerp Tex", 0.0, 0.0),
                  (clip_family, clip_inputs, "Clip", 0.0, 0.0), ("/AvatarDeath", death_inputs, "Death", 1.0, 0.0),
                  ("/Monster_Abyss", abyss_inputs, "Abyss", 0.0, None),
                  ("/Monster_TheAbyssXiuhcoatl", abyss_inputs, "Abyss", 0.0, 0.0),
                  ("/Character_Uber_Abyss", uber_abyss_inputs, "Abyss", None, 1.0),
                  ("/Character_SRP_MosterSlime", moster_slime_inputs, "Skirk Star", None, None),
                  ("/Monster_OutlineEmission", outline_emission_inputs, "Outline Emission", None, 0.0),
                  ("/Monster_Asmoday_Cloak", cloak_inputs, "Cloak Flow", 1.0, 0.0),
                  )


def stage_hit(sname, key):
    return key(sname) if callable(key) else sname.endswith(key)


DISSOLVE_TEX = (("_NoiseTex", "Noise"), ("_BaseTex", "Base"), ("_DissolveTex", "Dissolve"), ("_MaskTex", "Mask"))


def build_particle_dissolve(mat, js, fl, co, tx):
    texs = []
    for key, out in DISSOLVE_TEX:
        img = image(tx[key], key != "_BaseTex") if key in tx else None
        if img:
            texs.append((img, out + " UV", [("Color", out), ("Alpha", out + " Alpha")], "Linear", "REPEAT"))
    outs = []
    for key, out in DISSOLVE_TEX:
        outs += [(out, "RGBA"), (out + " Alpha", "FLOAT")]
    g = effect_node(mat, "GI Particle Dissolve", "Dissolve Maps", [o + " UV" for k, o in DISSOLVE_TEX], outs, texs)
    have = {x[1].replace(" UV", "") for x in texs}
    on = lambda k: fl.get(k, 0) > 0.5
    users = mesh_users(mat)
    vals = {"Use Noise": on("_NoiseTexToggle") and "Noise" in have, "Noise On Base": on("_NoiseTexToggleOnBaseTex"),
            "Use Mask": on("_MaskTexToggle") and "Mask" in have,
            "Noise Speed": (fl.get("_NoiseTex_Uspeed", 0.0), fl.get("_NoiseTex_Vspeed", 0.0), 0.0),
            "Noise Channel": int(fl.get("_NoiseTexChannelSwitch", 0)), "Noise Offset": fl.get("_Noise_Offset", 0.0),
            "Noise Brightness": fl.get("_Noise_Brightness", 0.0),
            "Base Speed": (fl.get("_BaseTex_Uspeed", 0.0), fl.get("_BaseTex_Vspeed", 0.0), 0.0),
            "Base Color Channel": int(fl.get("_BaseTexColorChannelSwitch", 4)),
            "Base Alpha Channel": int(fl.get("_BaseTexAlphaChannelSwitch", 3)), "Lerp Alpha Scaler": fl.get("_LerpAlphaScaler", 1.0),
            "Dissolve Speed": (fl.get("_DissolveTex_Uspeed", 0.0), fl.get("_DissolveTex_Vspeed", 0.0), 0.0),
            "Dissolve Channel": int(fl.get("_DissolveTexChannelSwitch", 0)), "Alpha Edge Fade": fl.get("_AlphaEdgeFade", 1.0),
            "Mask Speed": (fl.get("_MaskTexUspeed", 0.0), fl.get("_MaskTexVspeed", 0.0), 0.0),
            "Mask Channel": int(fl.get("_MaskTexChannelSwitch", 0)), "Noise On Mask": fl.get("_NoiseIntensityOnMaskTex", 0.0),
            "Mask Gradient Offset": fl.get("_MaskTexGradientOffset", 0.0),
            "Mask Gradient Softness": fl.get("_MaskTexGradientSoftness", 1.0),
            "Main Color Alpha": co.get("_MainColor", {"a": 1.0})["a"], "Color Brightness": fl.get("_ColorBrightness", 1.0),
            "Alpha Brightness": fl.get("_AlphaBrightness", 1.0), "Alpha": fl.get("_Alpha", 1.0),
            "Use Vertex Color": any(len(o.data.color_attributes) for o in users)}
    vals.update(fade_vals(fl))
    vals["Blend Mode"], vals["Cull Front"] = particle_blend(mat, fl)
    for p, key in (("Noise", "_NoiseTex"), ("Base", "_BaseTex"), ("Dissolve", "_DissolveTex"), ("Mask", "_MaskTex")):
        s, o = tex_st(js, key)
        vals[p + " Scale"] = s
        vals[p + (" Offset UV" if p == "Noise" else " Offset")] = o
    for s, k in (("Lerp Color Dark", "_LerpColorDark"), ("Lerp Color Light", "_LerpColorLight"), ("Main Color", "_MainColor"),
                 ("Day Color", "_DayColor")):
        if k in co:
            vals[s] = lin(co[k])
    for k, v in vals.items():
        set_input(g, k, v)
    mat["gi_feat"] = "Particle Dissolve"
    return {"mode": "particle_dissolve", "textures": [x[0].name for x in texs]}


RAMP_TEX = (("Noise", "_NoiseTex"), ("Base", "_BaseTex"), ("Dissolve", "_DissolveTex"), ("Mask", "_MaskTex"),
            ("Second Mask", "_SecondMaskTex"))
RAMP_RAMPS = (("Base Ramp", "_BaseRampTex", "_UseBaseRamp"), ("Edge Ramp", "_DissolveEdgeColorRampTex", "_UseDissolveEdgeColorRamp"),
              ("Fresnel Ramp", "_FresnelRampTex", "_UseFresnelRamp"))


CLAMP_TEX = {"Eff_Ramp_07_NoStream", "Eff_Trail_30", "Eff_Mask_83_01_NoMipmap"}


def clamped(img):
    return bool(img) and os.path.splitext(os.path.basename(img.filepath or img.name))[0].split(".")[0] in CLAMP_TEX


def build_particle_ramp(mat, js, fl, co, tx):
    on = lambda k: fl.get(k, 0) > 0.5
    ghost = shader_name(js).endswith("/Particles/Ghost")
    tk = lambda p, key: "_MainTex" if ghost and p == "Base" else key
    texs = []
    for p, key0 in RAMP_TEX:
        key = tk(p, key0)
        img = image(tx[key], False) if key in tx else None
        clamp = on(key + "_ClampU") or on(key + "_ClampV") or clamped(img)
        if img:
            texs.append((img, p + " UV", [("Color", p), ("Alpha", p + " Alpha")], "Linear", "EXTEND" if clamp else "REPEAT"))
    for p, key, use in RAMP_RAMPS:
        img = image(tx[key], False) if key in tx and on(use) else None
        if img:
            texs.append((img, p + " UV", [("Color", p)], "Linear", "EXTEND"))
    outs = []
    for p, key in RAMP_TEX:
        outs += [(p, "RGBA"), (p + " Alpha", "FLOAT")]
    outs += [(p, "RGBA") for p, k, u in RAMP_RAMPS]
    g = effect_node(mat, "GI Particle Ramp", "Ramp Maps", [p + " UV" for p, k in RAMP_TEX] + [p + " UV" for p, k, u in RAMP_RAMPS],
                    outs, texs)
    have = {x[1].replace(" UV", "") for x in texs}
    fill_white(g.inputs["Ramp Maps"].links[0].from_node, [n for n, typ in outs])
    users = mesh_users(mat)
    vcol = any(len(o.data.color_attributes) for o in users)
    vals = {"Use Noise": on("_NoiseTexToggle") and "Noise" in have, "Use Dissolve": on("_DissolveTexToggle"),
            "Use Mask": on("_MaskTexToggle"), "Noise Brightness": fl.get("_Noise_Brightness", 0.0),
            "Noise Offset": fl.get("_Noise_Offset", 0.0), "Noise On Base": fl.get("_NoiseIntensityOnBaseTex", 0.0),
            "Noise On Dissolve": fl.get("_NoiseIntensityOnDissolve", 0.0), "Noise On Mask": fl.get("_NoiseIntensityOnMask", 0.0),
            "Base Channel": int(fl.get("_BaseTexColorChannelSwitch", 0)), "Base Invert": on("_BaseTexColorChannelInvert"),
            "Base Alpha Channel": int(fl.get("_BaseTexAlphaChannelSwitch", 3)), "Base Alpha Invert": on("_BaseTexAlphaChannelInvert"),
            "Base Alpha Brightness": fl.get("_BaseTexAlphaBrightness", 1.0),
            "Base Gradient Offset": fl.get("_BaseTexGradientOffset", 0.0),
            "Base Gradient Softness": fl.get("_BaseTexGradientSoftness", 1.0),
            "Use Base Ramp": on("_UseBaseRamp") and "Base Ramp" in have, "Lerp Color Dark": colr(co, "_BaseTexLerpColorDark"),
            "Lerp Color Light": colr(co, "_BaseTexLerpColorLight"), "Base Color": colr(co, "_BaseColor"),
            "Dissolve Value": fl.get("_DissolveVal", 0.0), "Vertex Alpha Dissolve": on("_VertColADissolve"),
            "Dissolve Edge Fade": fl.get("_DissolveEdgeFade", 0.1), "Dissolve Edge Color": colr(co, "_DissolveEdgeColor"),
            "Dissolve Edge Width": fl.get("_DissolveEdgeColorWidth", 0.0),
            "Dissolve Edge Color Fade": fl.get("_DissolveEdgeColorFade", 0.1),
            "Use Edge Color Ramp": on("_UseDissolveEdgeColorRamp") and "Edge Ramp" in have,
            "Direction Dissolve": on("_DirectionDissolveToggle"), "Direction Mode": int(fl.get("_DirectionDissolveMode", 0)),
            "Direction Value": fl.get("_DirectionDissolveValue", 0.0), "Vertex Alpha Direction": on("_VertColADirectionDissolve"),
            "Direction": vec3(co, "_DirectionDissolveDir") if "_DirectionDissolveDir" in co else (1.0, 0.0, 0.0),
            "Direction Noise Weight": fl.get("_DirectionDissolveTexWeight", 0.0),
            "Mask Gradient Offset": fl.get("_MaskTexGradientOffset", 0.0),
            "Mask Gradient Softness": fl.get("_MaskTexGradientSoftness", 1.0), "Mask Add": on("_MaskTexBlendMode"),
            "Use Second Mask": on("_SecondMaskTexToggle") and "Second Mask" in have,
            "Second Mask Noise": fl.get("_NoiseIntensityOnSecondMask", 0.0),
            "Second Mask Gradient Offset": fl.get("_SecondMaskTexGradientOffset", 0.0),
            "Second Mask Gradient Softness": fl.get("_SecondMaskTexGradientSoftness", 1.0),
            "Second Mask Add": on("_SecondMaskTexBlendMode"),
            "Main Color": colr(co, "_MainColor"), "Color Brightness": fl.get("_ColorBrightness", 1.0),
            "Alpha Brightness": fl.get("_AlphaBrightness", 1.0), "Alpha": fl.get("_Alpha", 1.0),
            "Day Color": colr(co, "_DayColor"), "Day Alpha": co.get("_DayColor", {"a": 1.0})["a"],
            "Use Vertex Color": on("_VertexColorRGBToggle") and vcol, "Use Vertex Alpha": on("_VertexColorAToggle") and vcol,
            "Dither Alpha": fl.get("_DitherAlpha", 1.0) if on("_UsingDitherAlpha") else 1.0,
            "Alpha Clip": on("_AlphaClipToggle"), "Cutoff": fl.get("_CutOff", 0.1)}
    if "ENABLE_FRESNEL_ON" in mat_keywords(js) or (not mat_keywords(js) and on("_EnableFresnel")):
        vals.update({"Use Fresnel": True, "Fresnel Color Range": fl.get("_FresnelColorRange", 0.5),
                     "Fresnel Color Edge Fade": fl.get("_FresnelColorEdgeFade", 0.1), "Fresnel Color": colr(co, "_FresnelColor"),
                     "Fresnel Color Alpha": co.get("_FresnelColor", {"a": 1.0})["a"], "Fresnel Blend Mode": int(fl.get("_FresnelColorBlendMode", 1)),
                     "Fresnel Color Invert": on("_FresnelColorInvert"), "Use Fresnel Ramp": on("_UseFresnelRamp") and "Fresnel Ramp" in have,
                     "Fresnel Alpha": on("_FresnelAlphaToggle"), "Fresnel Alpha Range": fl.get("_FresnelAlphaRange", 0.25),
                     "Fresnel Alpha Edge Fade": fl.get("_FresnelAlphaEdgeFade", 0.5), "Fresnel Alpha Invert": on("_FresnelAlphaInvert")})
    if "ENABLE_ALPHA_DEPTH_FADE_ON" in mat_keywords(js) or ((ghost or not mat_keywords(js)) and on("_DepthFadeToggle")):
        vals.update({"Depth Fade": True, "Depth Fade Scale": fl.get("_DepthFade", 1.0), "Depth Fade Thresh": fl.get("_DepthThresh", 1.0)})
    vals["Blend Mode"], vals["Cull Front"] = particle_blend(mat, fl)
    if ghost:
        vals.update({"Base Grade": True, "Base Saturation": fl.get("_BaseTexSaturation", 1.0), "Base Contrast": fl.get("_BaseTexContrast", 1.0),
                     "Noise On Base": fl.get("_NoiseIntensityOnBaseTex_U", 0.0)})
        mat["gi_feat"] = "Particle Ghost"
    for p, key in RAMP_TEX:
        fk = tk(p, key)
        s, o = tex_st(js, fk)
        ma = co.get(fk + "_MirrorAdapt", {"r": 1.0, "g": 1.0})
        vals[p + " Scale"] = s
        vals[p + (" Offset UV" if p == "Noise" else " Offset")] = o
        vals[p + " Speed"] = (fl.get(key + "_Uspeed", 0.0) * ma.get("r", 1.0), fl.get(key + "_Vspeed", 0.0) * ma.get("g", 1.0), 0.0)
        vals[p + " UV Set"] = int(fl.get(key + "UVSwitch", 0))
        vals[p + " Flip U"] = on(fk + "_FlipU")
        vals[p + " Flip V"] = on(fk + "_FlipV")
        vals[p + " Swap UV"] = on(fk + "_SwapUV")
        if p != "Base":
            vals[p + " Invert"] = on(key + "ChannelInvert")
            vals[p + " Channel"] = int(fl.get(key + "ChannelSwitch", 0))
    for k, v in vals.items():
        set_input(g, k, v)
    if not ghost:
        mat["gi_feat"] = "Particle Ramp"
    return {"mode": "particle_ramp", "textures": [x[0].name for x in texs]}


def build_one_channel(mat, js, fl, co, tx):
    res = build_particle_ramp(mat, js, fl, co, tx)
    g = next(n for n in mat.node_tree.nodes if n.type == "GROUP" and n.node_tree and n.node_tree.name == "GI Particle Ramp")
    vcol = any(len(o.data.color_attributes) for o in mesh_users(mat))
    white = (1.0, 1.0, 1.0, 1.0)
    for k, v in {"Base Channel": 5, "Base Invert": False, "Base Gradient Offset": 0.0, "Base Gradient Softness": 1.0,
                 "Lerp Color Dark": white, "Lerp Color Light": white, "Base Color": white, "Base Alpha Brightness": 1.0,
                 "Use Noise": False, "Use Dissolve": False, "Use Mask": False, "Use Second Mask": False, "Use Fresnel": False,
                 "Color Brightness": 2.0 * fl.get("_ColorBrightness", 1.0),
                 "Alpha Brightness": 2.0 * fl.get("_AlphaBrightness", 1.0) * co.get("_MainColor", {"a": 1.0})["a"],
                 "Use Vertex Color": vcol, "Use Vertex Alpha": vcol, "Alpha Clip": False,
                 "Depth Fade": "_SOFTPARTICLES_ON" in mat_keywords(js), "Depth Fade Scale": fl.get("_DepthFade", 1.0),
                 "Depth Fade Thresh": fl.get("_DepthThresh", 1.0)}.items():
        set_input(g, k, v)
    mat.use_backface_culling = False
    mat["gi_feat"] = "One Channel"
    res["mode"] = "one_channel"
    return res


FRESNEL_TEX = (("Normal", "_NormalMap"), ("Pattern", "_PatternTex"), ("Grain", "_GrainTex"), ("Mask", "_MaskTex"))


def build_particle_fresnel(mat, js, fl, co, tx):
    texs = []
    for p, key in FRESNEL_TEX:
        img = image(tx[key], True) if key in tx else None
        clamp = fl.get(key + "_ClampU", 0) > 0.5 or fl.get(key + "_ClampV", 0) > 0.5
        if img:
            texs.append((img, p + " UV", [("Color", p), ("Alpha", p + " Alpha")], "Linear", "EXTEND" if clamp else "REPEAT"))
    outs = []
    for p, key in FRESNEL_TEX:
        outs += [(p, "RGBA"), (p + " Alpha", "FLOAT")]
    g = effect_node(mat, "GI Particle Fresnel", "Fresnel Maps", [p + " UV" for p, k in FRESNEL_TEX], outs, texs)
    have = {x[1].replace(" UV", "") for x in texs}
    co_node = g.inputs["Fresnel Maps"].links[0].from_node
    for p, key in FRESNEL_TEX:
        if p not in have:
            fill_white(co_node, [p, p + " Alpha"])
    on = lambda k: fl.get(k, 0) > 0.5
    users = mesh_users(mat)
    vals = {"Use Normal Map": abs(fl.get("_NormalMapToggle", 0) - 1.0) < 1e-3 and "Normal" in have,
            "Normal Intensity": fl.get("_NormalIntensity", 1.0), "Fresnel Scale": fl.get("_Fresnal_Scale", 0.5),
            "Fresnel Power": fl.get("_Fresnal_Power", 1.0), "Use Pattern": on("_PatternTexToggle"),
            "Pattern Channel": int(fl.get("_PatternTexChannelSwitch", 1)), "Pattern Brightness": fl.get("_PatternBrightness", 1.0),
            "Glint": on("_GlintToggle"), "Glint Frequency": fl.get("_GlintFrequency", 1.0),
            "Glint Brightness": fl.get("_GlintBrightness", 0.5), "Glint Add": fl.get("_GlintAdd", 0.0),
            "Use Grain": on("_GrainTexToggle"), "Grain Channel": int(fl.get("_GrainTexChannelSwitch", 0)),
            "Use Mask": on("_MaskTexToggle"), "Main Color": colr(co, "_MainColor"),
            "Main Color Alpha": co.get("_MainColor", {"a": 1.0})["a"], "Color Brightness": fl.get("_ColorBrightness", 1.0),
            "Alpha Brightness": fl.get("_AlphaBrightness", 1.0), "Alpha": fl.get("_Alpha", 1.0),
            "Day Color": colr(co, "_DayColor"), "Day Alpha": co.get("_DayColor", {"a": 1.0})["a"],
            "Use Vertex Color": any(len(o.data.color_attributes) for o in users)}
    ma = co.get("_GrainTex_MirrorAdapt", {"r": 1.0, "g": 1.0})
    vals["Grain Speed"] = (fl.get("_GrainTex_Uspeed", 0.0) * ma.get("r", 1.0), fl.get("_GrainTex_Vspeed", 0.0) * ma.get("g", 1.0), 0.0)
    vals["Blend Mode"], vals["Cull Front"] = particle_blend(mat, fl)
    for p, key in FRESNEL_TEX:
        vals[p + " Scale"], vals[p + " Offset"] = tex_st(js, key)
        vals[p + " Flip U"] = on(key + "_FlipU")
        vals[p + " Flip V"] = on(key + "_FlipV")
        vals[p + " Swap UV"] = on(key + "_SwapUV")
    for k, v in vals.items():
        set_input(g, k, v)
    mat["gi_feat"] = "Particle Fresnel"
    return {"mode": "particle_fresnel", "textures": [x[0].name for x in texs]}


RAINCOAT_KEYS = (("Base", "_BaseTex", False), ("Music", "_TextureSample1", True), ("Ramp", "_TextureSample3", False),
                 ("Music Ramp", "_TextureSample0", False), ("Detail", "_DetailTex", False),
                 ("Crystal Mask", "_CrystalMaskTex", True), ("Crystal", "_CrystalTex", True))
RAINCOAT_CLAMP = ("Ramp", "Music Ramp")


def build_rain_coat(mat, js, fl, co, tx):
    texs = []
    for p, key, nc in RAINCOAT_KEYS:
        img = image(tx[key], nc) if key in tx else None
        if img:
            texs.append((img, p + " UV", [("Color", p), ("Alpha", p + " Alpha")], "Linear",
                         "EXTEND" if p in RAINCOAT_CLAMP else "REPEAT"))
    outs = []
    for p, key, nc in RAINCOAT_KEYS:
        outs += [(p, "RGBA"), (p + " Alpha", "FLOAT")]
    g = effect_node(mat, "GI Rain Coat", "Rain Coat Maps", [p + " UV" for p, k, n in RAINCOAT_KEYS], outs, texs)
    have = {x[1].replace(" UV", "") for x in texs}
    co_node = g.inputs["Rain Coat Maps"].links[0].from_node
    for p, key, nc in RAINCOAT_KEYS:
        if p not in have:
            fill_white(co_node, [p, p + " Alpha"])
    pair = lambda k, d=(0.0, 0.0): (co[k]["r"], co[k]["g"]) if k in co else d
    fb = co.get("_MusicTex_FlipBook", {"r": 1.0, "g": 1.0, "b": 0.0, "a": 0.0})
    vals = {"Base Channel": int(fl.get("_BaseTex_ChanelSwitch", 0)), "Base Alpha Channel": int(fl.get("_BaseTex_Alpha_ChanelSwitch", 3)),
            "Tint Color": colr(co, "_TinColor"), "Fresnel Offset": vec3(co, "_Fresnel_Ofsset"),
            "Fresnel Power": fl.get("_Fresnel_Power", 1.0), "Fresnel Width": fl.get("_OutLine_Wight", 0.0),
            "Fresnel Color": colr(co, "_Fresnel_Color", (0.0, 0.0, 0.0, 1.0)),
            "Music Columns": max(fb["r"], 1.0), "Music Rows": max(fb["g"], 1.0),
            "Music Speed": fb["b"] if abs(fb["b"]) > 1e-6 else RAINCOAT_MUSIC_FPS, "Music Start": fb["a"],
            "Music Channel": int(fl.get("_MusciTex_Channel", 0)), "Music Amplitude": pair("_MusicScale_Offset", (1.0, 0.0))[0],
            "Music Amp Offset": pair("_MusicScale_Offset", (1.0, 0.0))[1], "Music Offset": fl.get("_Music_Offset", 0.0),
            "Music Line Count": max(fl.get("_MusicLine_Count", 1.0), 1.0), "Music Count": fl.get("_Music_Count", 1.0),
            "Music Width": fl.get("_Music_adc", 0.5), "Music Line Range": fl.get("_MusicLine_Range", 0.5),
            "Music Color": colr(co, "_MusicColor", (0.0, 0.0, 0.0, 1.0)),
            "Detail Min": pair("_Detail_Range", (0.0, 1.0))[0], "Detail Max": pair("_Detail_Range", (0.0, 1.0))[1],
            "Pulse Speed": fl.get("_TimeSpeed", 0.0), "Pulse Min": pair("_LightBit_Remap", (1.0, 1.0))[0],
            "Pulse Max": pair("_LightBit_Remap", (1.0, 1.0))[1],
            "Crystal Speed": (*pair("_CrystalTex_UVSpeed"), 0.0),
            "Crystal Line Color": colr(co, "_CrystalColor_02", (0.0, 0.0, 0.0, 1.0)),
            "Crystal Line Channel": int(fl.get("_CrystalMaskLine_ChanelSwitch", 0)),
            "Crystal Color": colr(co, "_CrystalColor", (0.0, 0.0, 0.0, 1.0)),
            "Crystal Noise Channel": int(fl.get("_CrystalNoise_ChanelSwitich", 0)),
            "Crystal Face Channel": int(fl.get("_CrystalMaskFace_ChanelSwitich", 0)),
            "Alpha": fl.get("_Alhpaness", 1.0), "Day Color": colr(co, "_DayColor")}
    for p, key in (("Base", "_BaseTex"), ("Detail", "_DetailTex"), ("Crystal Mask", "_CrystalMaskTex")):
        vals[p + " Scale"], vals[p + " Offset"] = tex_st(js, key)
    vals["Music Scale"], vals["Music Offset UV"] = tex_st(js, "_TextureSample1")
    vals["Blend Mode"], vals["Cull Front"] = particle_blend(mat, fl)
    for k, v in vals.items():
        set_input(g, k, v)
    mat["gi_feat"] = "Rain Coat"
    return {"mode": "rain_coat", "textures": [x[0].name for x in texs]}


RAINCOAT_MUSIC_FPS = 10.0


def build_lava(mat, js, fl, co, tx):
    t = mat.node_tree
    t.nodes.clear()
    mat["gi_feat"] = "Lava"
    texs = []
    for key, out, nc, ip, ext in LAVA_TEX:
        img = image(tx[key], nc) if key in tx else None
        if img:
            texs.append((img, out + " UV", [("Color", out), ("Alpha", out + " Alpha")], ip, ext))
    outs = []
    for key, out, nc, ip, ext in LAVA_TEX:
        outs += [(out, "RGBA"), (out + " Alpha", "FLOAT")]
    box = multi_box(t, "Lava Maps", [o + " UV" for k, o, n, i, e in LAVA_TEX], outs, texs, -1400, 300)
    g = t.nodes.new("ShaderNodeGroup")
    g.node_tree = bpy.data.node_groups["GI Lava"]
    g.label = "GI Lava"
    g.width = 300
    set_loc(g, -400, 300)
    link_in(t, box, g, "Lava Maps")

    def c3(k, d):
        v = co.get(k)
        return (v["r"], v["g"], v["b"]) if v else d

    def col(k, d=(1.0, 1.0, 1.0, 1.0)):
        return lin(co[k]) if k in co else d
    have = {x[1].replace(" UV", "") for x in texs}
    on = lambda k: fl.get(k, 0) > 0.5
    vals = {"Lava Normal": on("_LavaNormalEnable") and on("_EnableLavaNormalTex") and "Normal" in have,
            "Lava Top": on("_LavaEnable") and "Top" in have,
            "Lava Top Ramp": on("_LavaEnableRamp") and "Top Ramp" in have,
            "Lava Bottom": on("_LavaBottomEnable") and "Bottom" in have,
            "Lava Bottom Ramp": on("_LavaBottomEnableRamp") and "Bottom Ramp" in have,
            "Lava Matcap": on("_LavaMatcapEnable") and "Matcap" in have,
            "Lava Height Color": on("_LavaLerpColorEnable"), "Lava Rim": on("_LavaRimColorEnable"),
            "Normal Swap UV": on("_LavaNormalTex_SwapUV"), "Normal Tiling": c3("_LavaLiquidNormalTiling", (0.0, 0.5, 0.0)),
            "Normal Offset": c3("_LavaLiquidNormalOffset", (0.0, 0.0, 0.0)),
            "Normal Speed": c3("_LavaLiquidNormalSpeed", (0.0, 0.0, 0.0)),
            "Normal Sharpness": fl.get("_LavaNormalTriplanarFade", 1.0), "Normal Strength": fl.get("_LavaLiquidNormalScale", 0.0),
            "Top Channel": int(fl.get("_LavaLiquidTexColorChannelSwitch", 1)), "Top Tiling": c3("_LavaLiquidTiling", (1.0, 1.0, 1.0)),
            "Top Offset": c3("_LavaLiquidOffset", (0.0, 0.0, 0.0)), "Top Speed": c3("_LavaLiquidSpeed", (0.0, 0.0, 0.0)),
            "Top Sharpness": fl.get("_LavaTriplanarSamplerFade", 1.0), "Top Skip Y": on("_LavaSkipNormalY"),
            "Top Distort": fl.get("_LavaDisturbScale", 0.0), "Top Color": col("_LavaLiquidColor"),
            "Top Alpha": co.get("_LavaLiquidColor", {"a": 1.0})["a"], "Top Range": fl.get("_LavaLiquidRange", 0.5),
            "Top Edge Fade": fl.get("_LavaLiquidEdgeFade", 0.1),
            "Bottom Channel": int(fl.get("_LavaBottomTexColorChannelSwitch", 1)),
            "Bottom Tiling": c3("_LavaLiquidBottomTiling", (1.0, 1.0, 1.0)),
            "Bottom Offset": c3("_LavaLiquidBottomOffset", (0.0, 0.0, 0.0)),
            "Bottom Speed": c3("_LavaLiquidBottomSpeed", (0.0, 0.0, 0.0)),
            "Bottom Sharpness": fl.get("_LavaBottomTriplanarFade", 1.0), "Bottom Distort": fl.get("_LavaDisturbBottomScale", 0.0),
            "Bottom Color": col("_LavaLiquidBottomColor"),
            "Matcap Channel": int(fl.get("_LavaMatcapChannel", 1)), "Matcap Tiling": fl.get("_LavaMatcapTilling", 1.0),
            "Matcap Color": col("_LavaMatcapColor"), "Height Color": col("_LavaLerpColor"),
            "Height Range": fl.get("_LavaLerpColorRange", 0.5), "Height Edge Fade": fl.get("_LavaLerpColorEdgeFade", 0.5),
            "Height Offset": fl.get("_LavaLerpColorRangeOffset", 0.0), "Rim Color": col("_LavaRimColorValue"),
            "Rim Strength": co.get("_LavaRimColorValue", {"a": 0.0})["a"], "Rim Range": fl.get("_LavaRimColorRange", 0.3),
            "Rim Edge Fade": fl.get("_LavaRimColorEdgeFade", 0.5)}
    for k, v in vals.items():
        set_input(g, k, v)
    out = t.nodes.new("ShaderNodeOutputMaterial")
    set_loc(out, 0, 300)
    t.links.new(g.outputs["Shader"], out.inputs["Surface"])
    mat.use_backface_culling = fl.get("_CullMode", 2) == 2
    return {"mode": "lava", "textures": sorted(have)}


def eye_inputs(g, fl, co, tx):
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
            "Highlight Ramp Width": fl.get("_HighlightRampWidth", 1.0),
            "Highlight Rotation": fl.get("_RotationAngle", 0.0), "Highlight Pivot": c2("_EyeCenterUV", (0.5, 0.5))}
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
                     "L%d Sine Amp" % k: sine[3], "L%d Ramp On" % k: fl.get(p + "UseRamp", 0.0) if "_PackedParallaxLayerRampTex" in tx else 0.0,
                     "L%d Ramp Direction" % k: c2(p + "RampParams", (1.0, 0.0)),
                     "L%d Ramp Strength" % k: fl.get(p + "RampStrength", 1.0),
                     "L%d Ramp Blend" % k: fl.get(p + "RampBlendMode", 0.0)})
    for n, v in vals.items():
        set_input(g, n, v)
    set_input(g, "Eye Uber", True)
    set_input(g, "Face", False)
    set_input(g, "Specular", False)
    set_input(g, "Metal", False)
    set_input(g, "Shadow Ramp", False)


MISSED = {}
CUR_MAT = [None]


def set_input(g, name, val):
    if name in g.inputs:
        g.inputs[name].default_value = val
    elif val is True and name in FEATURE_STAGE and CUR_MAT[0]:
        MISSED.setdefault(CUR_MAT[0], set()).add(FEATURE_STAGE[name])


def link_in(t, out, g, name):
    s = g.inputs.get(name)
    if s is not None:
        t.links.new(out, s)


def build_unlit(mat, tx, alpha=False, custom=None):
    t = mat.node_tree
    if "GI Unlit" not in bpy.data.node_groups:
        return {"mode": "missing shared groups"}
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
        link_in(t, n.outputs["Color"], g, "Color")
        if alpha:
            link_in(t, n.outputs["Alpha"], g, "Alpha")
    g.inputs["Transparent"].default_value = bool(alpha and n)
    if alpha and n:
        mat.surface_render_method = "BLENDED"
    restore_custom(t, g, custom or {}, b)
    b.new_frame("Output", rows=1)
    out = b.new("ShaderNodeOutputMaterial")
    t.links.new(g.outputs["Shader"], out.inputs["Surface"])
    return {"mode": "transparent" if alpha else "unlit"}


def build_veil_shadow(mat, js, fl, co, tx, custom=None):
    t = mat.node_tree
    b = B(t, -1400, 500)
    b.rowh = 300
    b.new_frame("Textures", rows=3, color=(0.25, 0.2, 0.15), colw=320)
    img = image(tx.get("_MainTex", ""), False)
    n = b.new("ShaderNodeTexImage", "_MainTex", image=img, interpolation="Linear") if img else None
    b.new_frame("GI Veil Shadow", rows=1, color=(0.15, 0.2, 0.25), colw=320)
    g = b.new("ShaderNodeGroup", "GI Veil Shadow")
    g.node_tree = bpy.data.node_groups["GI Veil Shadow"]
    g.width = 260
    if n:
        link_in(t, n.outputs["Alpha"], g, "Main Alpha")
    shift = (co.get("_HairShadowStencilShift") or {}).get("g", 0.0)
    put_vals(g, {"Main Tex Alpha Cutoff": fl.get("_MainTexAlphaCutoff", 0.5) if fl.get("_MainTexAlphaUse", 0) > 0.5 else 0.0,
                 "Shadow Color": colr(co, "_FirstShadowMultColor", (1.0, 1.0, 1.0, 1.0)),
                 "Shadow Shift": min(max(1.0 + shift, 0.0), 2.0) * 0.0075})
    put_vals(g, {k: v for k, v in veil_values(fl).items() if k in g.inputs})
    restore_custom(t, g, custom or {}, b)
    b.new_frame("Output", rows=1)
    out = b.new("ShaderNodeOutputMaterial")
    t.links.new(g.outputs["Shader"], out.inputs["Surface"])
    t.links.new(g.outputs["Displacement"], out.inputs["Displacement"])
    mat.displacement_method = "DISPLACEMENT"
    mat.surface_render_method = "BLENDED"
    return {"mode": "veil shadow"}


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


def build_hair_flame(mat, js, fl, co, tx):
    texs = []
    for key, uvn, links, stk, data in HAIRFLAME_TEX:
        img = image(tx[key], data) if key in tx else None
        if img:
            texs.append((img, uvn, links, "Linear", "REPEAT"))
    g = effect_node(mat, "GI Hair Flame", "Hair Flame Maps", ["Vertex UV", "Lerp UV", "Vert UV"], list(HAIRFLAME_MAPS), texs)
    vals = spec_vals(tuple(x for x in HAIRFLAME_SPEC if x[3]), js, fl, co)
    for n, k in (("Vertex Tex Speed", "_VertexTex"), ("Vert Tex Speed", "_VertTex")):
        vals[n] = (fl.get(k + "VS", 0.0), fl.get(k + "US", 0.0), 0.0)
    for pre, stk in (("Vertex Tex", "_VertexTexST"), ("Lerp", "_LerpTextureST"), ("Vert Tex", "_VertTexST")):
        c = co.get(stk)
        if c:
            vals[pre + " Scale"] = (c["r"], c["g"], 0.0)
            vals[pre + " Offset"] = (c["b"], c["a"], 0.0)
    vals.update(HAIRFLAME_RUNTIME)
    kw = mat_keywords(js)
    if not (("ENABLE_HAIR_VERTEX_VAT_ON" in kw) if kw else fl.get("_EnableHairVertexVat", 1.0) > 0.5):
        vals["Vert Power"] = 0.0
    put_vals(g, vals)
    status_death_inputs(mat, mat.node_tree, g, B(mat.node_tree, -1400, -400), js, fl, co, tx, 0)
    t = mat.node_tree
    out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
    t.links.new(g.outputs["Displacement"], out.inputs["Displacement"])
    mat.displacement_method = "DISPLACEMENT"
    return {"mode": "hair flame"}


def build_vat_flame(mat, js, fl, co, tx):
    texs = []
    for key, uvn, links, interp, ext, data in VATFLAME_TEX:
        img = image(tx[key], data) if key in tx else None
        if img:
            texs.append((img, uvn, links, interp, ext))
    g = effect_node(mat, "GI VAT Flame", "VAT Flame Maps", ["Pos UV", "Pos Next UV", "Ramp UV", "Mask UV", "Mask 2 UV"],
                    list(VATFLAME_MAPS), texs)
    vals = spec_vals(tuple(x for x in VATFLAME_SPEC if x[3]), js, fl, co)
    vals["VAT Bound Min"] = tuple(fl.get("_BoundMin" + a, 0.0) for a in "XYZ")
    vals["VAT Bound Max"] = tuple(fl.get("_BoundMax" + a, 0.0) for a in "XYZ")
    for pre, key in (("Mask", "_HighlightMaskTex"), ("Mask 2", "_HighlightMaskTex2")):
        s, o = tex_st(js, key)
        vals[pre + " Scale"] = s
        vals[pre + " Offset"] = o
    vals.update(VATFLAME_RUNTIME)
    put_vals(g, vals)
    status_death_inputs(mat, mat.node_tree, g, B(mat.node_tree, -1400, -400), js, fl, co, tx, 0)
    t = mat.node_tree
    out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
    t.links.new(g.outputs["Displacement"], out.inputs["Displacement"])
    mat.displacement_method = "DISPLACEMENT"
    return {"mode": "vat flame"}


FLAMERIB_KEYS = (("Fire 2", "_Fire02_Tex", "REPEAT"), ("Noise", "_NoiseTex", "REPEAT"), ("Ramp Weak", "_RampTexWeak", "EXTEND"),
                 ("Ramp Strong", "_RampTexStrong", "EXTEND"), ("Fire Noise", "_FireNoiseTex", "REPEAT"), ("Fire", "_FireTex", "EXTEND"),
                 ("Highlight", "_HighlightTex", "REPEAT"), ("Dissolve", "_DissolveTex", "REPEAT"), ("Mask", "_MaskTex", "REPEAT"),
                 ("Mask 2", "_Mask2", "REPEAT"))
_RIBBON_DATA = []


def ribbon_data():
    if not _RIBBON_DATA:
        _RIBBON_DATA.append(model_data.model_data(DATA, ROOT, "flame_ribbons.json", col, (AGENT,)))
    return _RIBBON_DATA[0]


def build_flame_ribbon(mat, js, fl, co, tx):
    ov = (ribbon_data().get("overrides") or {}).get(mat_base(mat.name), {})
    fl = dict(fl)
    co = dict(co)
    st_ov = {}
    for k, v in ov.items():
        if k.endswith("_ST"):
            st_ov[k[:-3]] = ((v[0], v[1], 0.0), (v[2], v[3], 0.0))
        elif isinstance(v, list):
            co[k] = dict(zip("rgba", v))
        else:
            fl[k] = v
    texs = []
    for p, key, ext in FLAMERIB_KEYS:
        img = image(tx[key], False) if key in tx else None
        if img:
            texs.append((img, p + " UV", [("Color", p), ("Alpha", p + " Alpha")], "Linear", ext))
    outs = []
    for p, key, ext in FLAMERIB_KEYS:
        outs += [(p, "RGBA"), (p + " Alpha", "FLOAT")]
    g = effect_node(mat, "GI Flame Ribbon", "Flame Ribbon Maps", [p + " UV" for p, k, e in FLAMERIB_KEYS], outs, texs)
    have = {x[1][:-3] for x in texs}
    co_node = g.inputs["Flame Ribbon Maps"].links[0].from_node
    for p, key, ext in FLAMERIB_KEYS:
        if p not in have:
            fill_white(co_node, [p, p + " Alpha"])
    f = lambda k, d=0.0: float(fl.get(k, d))
    pair = lambda k: (co[k]["r"], co[k]["g"], 0.0) if k in co else (0.0, 0.0, 0.0)
    fm = co.get("_Fire02_TexMask", {"r": 0.0, "g": 0.2, "b": 0.45, "a": 1.1})
    hm = co.get("_HighlightTex_Mask", {"r": 0.8, "g": 0.5})
    vals = {"Fire 2 Speed": pair("_Fire02Tex_UVspeed"), "Fire 2 Channel": int(f("_Fire02Tex_Switch")),
            "Fire 2 Fade In": (fm["r"], fm["g"], 0.0), "Fire 2 Fade Out": (fm["b"], fm["a"], 0.0),
            "Fire 2 Color": colr(co, "_Fire02_Color", (0.0, 0.0, 0.0, 1.0)), "Ramp Power": f("_RampTexScale", 1.0),
            "Ramp Noise": f("_RampTexNoiseBrightness"), "Ramp Strong Mix": f("_RampTexWeakStrongLerp"),
            "Ramp Brightness": f("_RampTexBrightness", 1.0),
            "Noise Speed": (f("_NoiseTex_Uspeed"), f("_NoiseTex_Vspeed"), 0.0), "Noise Back Offset": f("_NoiseTex1TillingAdd2Offset"),
            "Noise Channel": int(f("_NoiseTexSwitch")), "Noise Strength": f("_NoiseInt"), "Noise Bias": f("_NoiseOffset"),
            "Fire Noise Speed": pair("_FireNoiseTex_UVspeed"), "Fire Noise Channel": int(f("_FireNoiseTex_Switch")),
            "Fire Noise Strength": f("_FireNoiseInt"), "Fire Channel": int(f("_FireTex_Switch")),
            "Fire Sway Rate": f("_FireSpeedTime"), "Fire Sway": f("_FireSpeedInt"), "Fire Color": colr(co, "_FireColor"),
            "Highlight Speed": (f("_HighlightTex_Uspeed"), f("_HighlightTex_Vspeed"), 0.0),
            "Highlight Back Offset": f("_HighlightTex1TillingAdd2Offset"), "Highlight Channel": int(f("_HighlightTex_Switch")),
            "Highlight Start": hm["r"], "Highlight End": hm["g"], "Highlight Light": f("_HighlightTex_LightColor", 1.0),
            "Highlight Dark": f("_HighlightTex_DarkColor", 1.0), "Highlight Soft": f("_HighlightSoft", 1.0),
            "Highlight Range": f("_HighlightRange"),
            "Dissolve Speed": (f("_DissolveTex_Uspeed"), f("_DissolveTex_Vspeed"), 0.0),
            "Dissolve Shift": (f("_DissolveTex_Uoffset"), f("_DissolveTex_Voffset"), 0.0),
            "Dissolve Back Offset": f("_DissovleTex1TillingAdd2Offset"), "Dissolve Channel": int(f("_DissolveTex_Switch")),
            "Dissolve Soft": f("_DissolveSoft1", 1.0), "Dissolve Range": f("_DissolveRange1"), "Dissolve Switch": f("_Switch"),
            "Dissolve Edge Width": f("_OutlineWidth"), "Dissolve Edge Color": colr(co, "_OutlineColor", (0.0, 0.0, 0.0, 1.0)),
            "Mask Speed": (f("_MaskTex_Uspeed"), f("_MaskTex_Vspeed"), 0.0), "Mask Back Offset": f("_MaskTex1TillingAdd2Offset"),
            "Mask Channel": int(f("_MaskTexSwitch")), "Mask 2 Speed": pair("_Mask2Speed"), "Mask 2 Noise": f("_Mask2NoiseInt"),
            "Mask 2 Channel": int(f("_Mask2Switch")), "Edge Blur": max(f("_EdgeBlur", 1.0), 1e-4),
            "Edge Blur Power": f("_EdgeBlurPower"), "Brightness": colr(co, "_AllColorBrightness"), "Day Color": colr(co, "_DayColor")}
    for p, key, ext in FLAMERIB_KEYS:
        vals[p + " Scale"], vals[p + " Offset"] = st_ov.get(key) or tex_st(js, key)
    vals["Blend Mode"], vals["Cull Front"] = particle_blend(mat, fl)
    for k, v in vals.items():
        set_input(g, k, v)
    mat.use_backface_culling = False
    mat.surface_render_method = "DITHERED"
    mat["gi_feat"] = "Flame Ribbon"
    return {"mode": "flame_ribbon", "textures": [x[0].name for x in texs], "overrides": sorted(ov)}


def white_where_empty(mat, names):
    co = next(n for n in mat.node_tree.nodes if n.bl_idname == "NodeClosureOutput")
    fill_white(co, names)


def build_glass(mat, js, fl, co, tx):
    texs = []
    for key, uvn, links, data in GLASS_TEX:
        img = image(tx[key], data) if key in tx else None
        if img:
            texs.append((img, uvn, links, "Linear", "REPEAT"))
    g = effect_node(mat, "GI Glass", "Glass Maps", ["Main UV", "Pattern UV", "Dissolve UV", "Specular UV", "Detail UV"], list(GLASS_MAPS), texs)
    white_where_empty(mat, ("Main", "Main Alpha", "Pattern", "Dissolve"))
    vals = spec_vals(tuple(x for x in GLASS_SPEC if x[3]), js, fl, co)
    pc = co.get("_WeaponPatternColor")
    if pc:
        vals["Pattern Color"] = (pc["r"], pc["g"], pc["b"], 1.0)
    vals["Main Color Alpha"] = co.get("_Color", {}).get("a", 1.0)
    vals["Glass Specular"] = glass_specular_on(fl, mat_keywords(js))
    vals["Blend Mode"], vals["Cull Front"] = particle_blend(mat, fl)
    mat.use_backface_culling = fl.get("_Cull", 2) == 2
    put_vals(g, vals)
    mat["gi_feat"] = "Glass"
    return {"mode": "glass", "textures": [x[0].name for x in texs]}


def build_wing(mat, js, fl, co, tx):
    texs = []
    main = image(tx["_MainTex"], False) if "_MainTex" in tx else None
    for key, uvn, links in WING_TEX if main else ():
        texs.append((main, uvn, links, "Linear", "REPEAT"))
    g = effect_node(mat, "GI Wing", "Wing Maps", ["Main UV", "Mesh UV"], list(WING_MAPS), texs)
    if not main:
        white_where_empty(mat, ("Main", "Main Alpha", "Mesh Mask"))
    vals = spec_vals(tuple(x for x in WING_SPEC if x[3]), js, fl, co)
    remap, seed = co.get("_DetailMaskRemap"), co.get("_CellNoiseSeedOffset")
    if remap:
        vals["Detail Min"], vals["Detail Max"] = remap["r"], remap["g"]
    if seed:
        vals["Cell Offset"] = (seed["r"], seed["g"], seed["b"])
    vals["Base Color Alpha"] = co.get("_BaseColor", {}).get("a", 1.0)
    vals["Edge Color Alpha"] = co.get("_EdgeColor", {}).get("a", 1.0)
    if not mat_has_uv(mat, "UV2"):
        for k in ("Dots UV2", "Dots 2 UV2", "Lines UV2"):
            vals[k] = False
    vals["Day Color"] = DAY_COLOR_RUNTIME if fl.get("_UseColorDayColor", 0.0) > 0.5 else (1.0, 1.0, 1.0, 1.0)
    vals["Blend Mode"], vals["Cull Front"] = particle_blend(mat, fl)
    put_vals(g, vals)
    mat["gi_feat"] = "Wing"
    return {"mode": "wing", "textures": [x[0].name for x in texs]}


def prop_effect(fl, co, tx, kw=()):
    if is_glass(fl, co, tx):
        return "GI Glass", build_glass
    if is_wing(fl, co, tx):
        return "GI Wing", build_wing
    if is_flame_ribbon(fl, co, tx):
        return "GI Flame Ribbon", build_flame_ribbon
    if is_vat_flame(fl, co, tx):
        return "GI VAT Flame", build_vat_flame
    if is_hair_flame(fl, co, tx, kw):
        return "GI Hair Flame", build_hair_flame
    return None


def effect_builders():
    return (("/Monster_Effigy_Ice1", "GI Effigy Ice", build_effigy_ice),
            ("/Dissolve_4Texs_VertexAni_New", "GI Particle Dissolve", build_particle_dissolve),
            ("/Monster_Effigy_Fire", "GI Effigy Fire", build_effigy_fire),
            ("/UVmove_2Mask_New", "GI UV Move", build_uv_move),
            ("/UVmove_New", "GI UV Move", build_uv_move),
            ("/Dissolve_4Texs_New", "GI Particle Dissolve", build_particle_dissolve),
            ("/Fresnal_New", "GI Particle Fresnel", build_particle_fresnel),
            ("/RainCoat_Xilone", "GI Rain Coat", build_rain_coat),
            ("/Common_Ramp_WithDither", "GI Particle Ramp", build_particle_ramp),
            ("/Common_Ramp", "GI Particle Ramp", build_particle_ramp),
            ("/Common_Base", "GI Particle Ramp", build_particle_ramp),
            ("/OneChannel_New", "GI Particle Ramp", build_one_channel),
            ("/Particles/Ghost", "GI Particle Ramp", build_particle_ramp),
            ("/VertexAni_4Tex", "GI Effigy Water", build_effigy_water),
            ("/WeaponsSKK", "GI Weapon SKK", build_skk),
            ("/Character_Base_SkirkTrans", "GI Skirk Trans", build_skirk_trans),
            ("/Cg_Asmoday_HandEffect", "GI Hand Effect", build_hand_effect))


PARENT_MIN = 0.85
_PARENTS = {}


def ported_parent(sname):
    if sname in _PARENTS:
        return _PARENTS[sname]
    sp = _shader_props()
    mine = set(sp.get(sname) or ())
    best = None
    if mine:
        for name, ps in sp.items():
            hit = next(((grp, fn) for suffix, grp, fn in effect_builders() if name.endswith(suffix)), None)
            if not hit or name == sname:
                continue
            ps = set(ps)
            score = len(mine & ps) / max(len(mine | ps), 1)
            if score >= PARENT_MIN and (best is None or score > best[0]):
                best = (score, hit)
    _PARENTS[sname] = best[1] if best else None
    return _PARENTS[sname]


VAT_TEX = ("_PosTexture1_SoftBodyTBN", "_PosTexture2_SoftBodyTBN", "_RotTexture_SoftBodyTBN")


def vat_softbody(fl, tx):
    if fl.get("_EnableVATSoftbodyTBN", 0) < 0.5 or any(k not in tx for k in VAT_TEX):
        return None
    imgs = [image(tx[k], True) for k in VAT_TEX]
    if not all(imgs):
        return None
    f = lambda k, d: fl.get(k + "_SoftBodyTBN", d)
    return json.dumps({"images": [i.name for i in imgs], "frames": f("_FrameCount", 1.0), "fps": f("_HoudiniFPS", 30.0),
                       "speed": f("_Speed", 1.0), "frame": f("_CurrentFrame", 0.0), "scale": f("_VATScale", 1.0),
                       "auto": f("_UseAutoPlayback", 1.0) > 0.5, "interp": f("_UseInterframeInterp", 0.0) > 0.5,
                       "min": [f("_BoundMinX", 0.0), f("_BoundMinY", 0.0), f("_BoundMinZ", 0.0)],
                       "max": [f("_BoundMaxX", 0.0), f("_BoundMaxY", 0.0), f("_BoundMaxZ", 0.0)]})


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
    gsn = game_shader(js)
    if gsn and gsn != sname:
        mat["gi_game_shader"] = gsn
    elif "gi_game_shader" in mat:
        del mat["gi_game_shader"]
    mat["gi_feat"] = ""
    mat["gi_depth_bias"] = min(float(fl.get("_PolygonOffsetUnit", 0.0)), 0.0)
    mat.surface_render_method = "DITHERED"
    mat.use_transparency_overlap = True
    have = bpy.data.node_groups.get
    veil = veil_kind(fl)
    if veil:
        mat["gi_veil"] = 1
    elif "gi_veil" in mat:
        del mat["gi_veil"]
    if veil == "shadow" and have("GI Veil Shadow"):
        for tag in ("gi_hair_see", "gi_eye_writer", "gi_backuv", "gi_family"):
            if tag in mat:
                del mat[tag]
        return build_veil_shadow(mat, js, fl, co, tx, custom)
    if "Monster_Lava_Liquid" in sname and sname != OLD_LAVA and have("GI Lava"):
        mat["gi_role"] = "lava"
        return build_lava(mat, js, fl, co, tx)
    hit = prop_effect(fl, co, tx, mat_keywords(js)) or next(((grp, fn) for suffix, grp, fn in effect_builders() if sname.endswith(suffix)), None) \
        or ported_parent(sname)
    if hit and hit[1] is build_one_channel and MONSTER_MODEL and not is_weapon(js):
        hit = None
    if hit and have(hit[0]):
        mat["gi_role"] = "effect_shader"
        return hit[1](mat, js, fl, co, tx)
    if sname == OLD_LAVA or sname.endswith(FORCE_TOON) or magforce_family(sname):
        role = "toon"
        mat["gi_role"] = role
    if sname.endswith(INVISIBLE) and fl.get("_EnableAvatarDie", 0) < 0.5 and have("GI Unlit"):
        mat["gi_role"] = "hidden"
        build_unlit(mat, {}, custom=custom)
        un = next(n for n in t.nodes if n.type == "GROUP" and n.node_tree and n.node_tree.name == "GI Unlit")
        un.inputs["Transparent"].default_value = True
        un.inputs["Alpha"].default_value = 0.0
        mat.surface_render_method = "DITHERED"
        return {"mode": "hidden (no Avatar Die: the game draws nothing)"}
    if MONSTER_MODEL and (role == "effect" or "/UI/Particle" in sname) and not is_weapon(js) and have("GI Unlit"):
        mat["gi_role"] = "hidden_effect"
        build_unlit(mat, {}, custom=custom)
        un = next(n for n in t.nodes if n.type == "GROUP" and n.node_tree and n.node_tree.name == "GI Unlit")
        un.inputs["Transparent"].default_value = True
        un.inputs["Alpha"].default_value = 0.0
        mat.surface_render_method = "DITHERED"
        return {"mode": "hidden (effect shader not ported)"}
    fam, fam_stages = family_for(sname, role, is_weapon(js), KIND, fl, co, tx, mat.name, mat_keywords(js))
    lfl, lco, ltx = live_props(sname, fl, co, tx)
    for tag, on_ in (("gi_hair_see", "outline shell" in fam_stages), ("gi_eye_writer", eye_writer(lfl, ltx))):
        if on_:
            mat[tag] = 1
        elif tag in mat:
            del mat[tag]
    if role in ("unlit", "pupil", "effect", "transparent", "veil_shadow") or not have(fam):
        return build_unlit(mat, tx, alpha=role == "transparent", custom=custom)
    mat["gi_family"] = fam
    fin = {i.name for i in bpy.data.node_groups[fam].interface.items_tree if getattr(i, "in_out", "") == "INPUT"}
    b = B(t, -1400, 500)
    b.rowh = 300
    uv_expr = "expression" in fam_stages
    b.new_frame("Textures" + (" (_MainTex on UV1: facial UV expression)" if uv_expr else ""), rows=3,
                color=(0.25, 0.2, 0.15), colw=320)
    imgs = {}
    for key, nc in (("_MainTex", False), ("_LightMapTex", True), ("_BumpMap", True), ("_EyeMask", True)):
        if key == "_EyeMask" and (not eye_writer(lfl, ltx) or "Eye Mask" not in fin):
            continue
        if key in tx and (key != "_BumpMap" or fl.get("_UseBumpMap", 0) > 0.5 or fl.get("_UseHairAlphaMask", 0) > 0.5
                          or (fl.get("_UseCharacterShining", 0) > 0.5 and fl.get("_ShiningNotUseMask", 0) < 1.0)):
            img = image(tx[key], nc)
            if img:
                imgs[key] = b.new("ShaderNodeTexImage", key, image=img,
                                  interpolation="Cubic" if key == "_BumpMap" else "Linear")
    if uv_expr and "_MainTex" in imgs:
        uv1 = b.new("ShaderNodeUVMap", "UV1", uv_map="UV1")
        t.links.new(uv1.outputs["UV"], imgs["_MainTex"].inputs["Vector"])
    boxes = {}
    by = -650
    for key, sockname, nc, interp in (("_PackedShadowRampTex", "Ramp", False, "Closest"),
                                      ("_MTMap", "Metal Map", False, "Linear"),
                                      ("_MTSpecularRamp", "Spec Ramp", False, "Linear"),
                                      ("_LeatherReflect", "Leather Reflect", False, "Linear"),
                                      ("_LeatherLaserRamp", "Leather Laser Ramp", False, "Linear"),
                                      ("_FaceSdfMap", "Face SDF", True, "Linear"),
                                      ("_FaceMapTex", "Face SDF", True, "Linear"),
                                      ("_FacialExpAtlasTex", "Expression Atlas", False, "Linear")) + (
            (("_MainTex", "Eye Main", False, "Linear"), ("_ParallaxLayer1Tex", "Eye Layer 1", False, "Linear"),
             ("_ParallaxLayer2Tex", "Eye Layer 2", False, "Linear"), ("_ParallaxLayer3Tex", "Eye Layer 3", False, "Linear"),
             ("_PackedParallaxLayerRampTex", "Eye Layer Ramp", False, "Linear"), ("_EyeMaskWithMatcap", "Eye Mask Matcap", True, "Linear"),
             ("_SDFGradientMap", "Eye Highlight SDF", False, "Linear"),
             ("_PackedHighlightRampTex", "Eye Highlight Ramp", False, "Linear")) if role == "eye_uber" else ()):
        if key in tx and sockname not in boxes and sockname in fin:
            img = image(tx[key], nc)
            if img:
                boxes[sockname] = closure_box(t, img, sockname, -1400, by, interp)
                by -= 380
    b.end_frame()
    b.next_x = max(b.next_x, -600)
    b.new_frame(fam + " (all game values are inputs on this node)", rows=1, color=(0.15, 0.2, 0.25), colw=320)
    g = b.new("ShaderNodeGroup", fam)
    g.node_tree = bpy.data.node_groups[fam]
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
    if simple_toon(fl, co):
        put_vals(g, SIMPLE_TOON)
    if "_MainTex" in imgs:
        link_in(t, imgs["_MainTex"].outputs["Color"], g, "Main Tex")
        link_in(t, imgs["_MainTex"].outputs["Alpha"], g, "Main Alpha")
    if "_LightMapTex" in imgs:
        link_in(t, imgs["_LightMapTex"].outputs["Color"], g, "LightMap Color")
        link_in(t, imgs["_LightMapTex"].outputs["Alpha"], g, "LightMap Alpha")
        smooth = b.new("ShaderNodeTexImage", "_LightMapTex (AO, cubic)", image=imgs["_LightMapTex"].image,
                       interpolation="Cubic")
        smooth.location = (imgs["_LightMapTex"].location.x, imgs["_LightMapTex"].location.y - 300)
        smooth.parent = imgs["_LightMapTex"].parent
        link_in(t, smooth.outputs["Color"], g, "LightMap Smooth")
    main_uv1 = "_MainTexUVMode" in set(_shader_props().get(sname) or ()) and fl.get("_MainTexUVMode", 0) > 0.5
    if main_uv1:
        uvn1 = b.new("ShaderNodeUVMap", "UV1 (_MainTexUVMode)", uv_map="UV1")
        for n in list(imgs.values()) + [x for x in t.nodes if x.type == "TEX_IMAGE" and x.label == "_LightMapTex (AO, cubic)"]:
            if n.label in ("_MainTex", "_LightMapTex", "_LightMapTex (AO, cubic)"):
                t.links.new(uvn1.outputs["UV"], n.inputs["Vector"])
    if "_BumpMap" in imgs:
        link_in(t, imgs["_BumpMap"].outputs["Color"], g, "Normal Map")
        if "Normal Map Alpha" in g.inputs:
            link_in(t, imgs["_BumpMap"].outputs["Alpha"], g, "Normal Map Alpha")
        set_input(g, "Bump Scale", fl.get("_BumpScale", 1.0))
        set_input(g, "Use Normal Map", fl.get("_UseBumpMap", 0) > 0.5)
    if not uv_expr and not main_uv1:
        main_st_map(t, b, js, list(imgs.values()) + [x for x in t.nodes if x.type == "TEX_IMAGE" and x.label == "_LightMapTex (AO, cubic)"])
    if "_EyeMask" in imgs:
        link_in(t, imgs["_EyeMask"].outputs["Color"], g, "Eye Mask")
        set_input(g, "Use Eye Mask", False)
    for sockname, out in boxes.items():
        t.links.new(out, g.inputs[sockname])
    is_face = role == "face"
    set_input(g, "Shadow Ramp", fl.get("_UseShadowRamp", 0) > 0.5 and "Ramp" in boxes)
    set_input(g, "Metal", metal_on(sname, fl) and "Metal Map" in boxes)
    leather = lfl.get("_UseCharacterLeather", 0) > 0.5 and "Leather Reflect" in boxes
    set_input(g, "Leather", leather)
    set_input(g, "Use Leather Laser Ramp", leather and "Leather Laser Ramp" in boxes)
    if leather:
        mat["gi_feat"] = ",".join(sorted(set(mat.get("gi_feat", "").split(",")) - {""} | {"Leather"}))
    set_input(g, "Specular", not is_face)
    set_input(g, "Face", is_face)
    set_input(g, "Self Shadow", not is_face)
    set_input(g, "Hair Shadow", HEAD_FLAGS["face"] and head_receiver(role, lfl, ltx, mat.name))
    set_input(g, "Hair Shadow Caster", HEAD_FLAGS["face"] and not head_receiver(role, lfl, ltx, mat.name)
              and hair_caster(lfl, mat.name))
    set_input(g, "New SDF", "_FaceSdfMap" in tx)
    set_input(g, "Emission", abs(fl.get("_MainTexAlphaUse", 0) - 2.0) < 0.1)
    set_input(g, "Expression", uv_expr and "Expression Atlas" in boxes)
    if uv_expr and "Expression Atlas" in boxes:
        mat["gi_feat"] = ",".join(sorted(set(mat.get("gi_feat", "").split(",")) - {""} | {"Expression"}))
        mat["gi_exp_atlas"] = TEX.get(tx["_FacialExpAtlasTex"], "")
    set_input(g, "Alpha Clip", abs(fl.get("_MainTexAlphaUse", 0) - 1.0) < 0.1 and float(fl.get("_MainTexAlphaCutoff", 0.5)) > 0.0)
    if role == "eye_uber" and "Eye Uber" in g.inputs:
        eye_inputs(g, fl, co, tx)
        mat["gi_feat"] = "Eye Uber"
    set_input(g, "Hair Map", fl.get("_UseHairMap", 0) > 0.5 and "_BumpMap" in imgs)
    if sname in ("miHoYo/Character/Base", "miHoYo/Character/Monster_Eldritch_Tentacle"):
        base_spec = lin(co["_SpecularColor"]) if "_SpecularColor" in co else (1.0, 1.0, 1.0, 1.0)
        set_input(g, "Spec In Shadow", 0.0)
        for k in range(1, 6):
            set_input(g, "Spec Color %d" % k, base_spec)
            set_input(g, "Spec Opacity %d" % k, 0.0)
            set_input(g, "Emission Color %d" % k, (1.0, 1.0, 1.0, 1.0))
    declared = set(_shader_props().get(sname) or ())
    if "_EmissionStrengthLerp" in declared or (not declared and "_EmissionStrengthLerp" in fl):
        set_input(g, "Emission Strength", min(max(float(fl.get("_EmissionStrengthLerp", 0.0)), 0.0), 1.0))
    if "_MainTexColoring" in declared and fl.get("_MainTexColoring", 0) > 0.5:
        set_input(g, "Main Tex Coloring", True)
        set_input(g, "Main Tex Tint Color", lin(co["_MainTexTintColor"]) if "_MainTexTintColor" in co else (1.0, 1.0, 1.0, 1.0))
    if "_EmissionPulsingToggle" in declared and pulse_ready(fl):
        set_input(g, "Emission Pulsing", fl.get("_EmissionPulsingToggle", 0) > 0.5)
        set_input(g, "Pulse Frequency", fl.get("_PulsingFrequence", 0.0))
        set_input(g, "Pulse Min", fl.get("_PulsingIntensity_Min", 1.0))
        set_input(g, "Pulse Max", fl.get("_PulsingIntensity_Max", 1.0))
    if "_LerpTex" in declared and "_MainTex02" in tx:
        img2 = image(tx["_MainTex02"], False)
        if img2:
            n2 = b.new("ShaderNodeTexImage", "_MainTex02", image=img2, interpolation="Linear")
            s2, o2 = tex_st(js, "_MainTex02")
            if (s2, o2) != ((1.0, 1.0, 0.0), (0.0, 0.0, 0.0)):
                m2 = b.new("ShaderNodeMapping", "_MainTex02_ST")
                m2.inputs["Scale"].default_value = s2
                m2.inputs["Location"].default_value = o2
                t.links.new(b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"], m2.inputs["Vector"])
                t.links.new(m2.outputs["Vector"], n2.inputs["Vector"])
            link_in(t, n2.outputs["Color"], g, "Main Tex 02")
            set_input(g, "Lerp Tex", fl.get("_LerpTex", 0.0))
    if "_PalletteTex" in declared and not sname.endswith("/Furina_VerAnim") and palette_inputs(t, g, js, fl, co, tx, by):
        mat["gi_feat"] = ",".join(sorted(set(mat.get("gi_feat", "").split(",")) - {""} | {"Palette"}))
    sfeat = slime_inputs(t, g, b, js, fl, co, tx, by, sname)
    if sfeat:
        mat["gi_feat"] = ",".join(sorted(set(mat.get("gi_feat", "").split(",")) - {""} | {"Slime"}))
    if "gi_vtx_noise" in mat:
        del mat["gi_vtx_noise"]
    vat = vat_softbody(fl, tx)
    if vat:
        mat["gi_vat_softbody"] = vat
    elif "gi_vat_softbody" in mat:
        del mat["gi_vat_softbody"]
    for suffix, fn, feat, sis, aor in MONSTER_STAGES:
        if not stage_hit(sname, suffix):
            continue
        if sis is not None:
            set_input(g, "Spec In Shadow", sis)
        if aor is not None:
            set_input(g, "AO Remap", aor)
        if fn(mat, t, g, b, js, fl, co, tx, by):
            add_feat(mat, feat)
    for fn, feat in PROP_STAGES:
        if fn(mat, t, g, b, js, fl, co, tx, by):
            add_feat(mat, feat)
    white_main(g, tx)
    if "_LightMapTex" not in imgs:
        skin = (0.0, 0.5, 0.0, 1.0) if "Skin Tone Face" in g.inputs and not g.inputs["Skin Tone Face"].default_value \
            else (0.5, 0.5, 0.5, 1.0)
        set_input(g, "LightMap Color", skin)
        set_input(g, "LightMap Smooth", skin)
        set_input(g, "Use LightMap AO", 0.0)
    if is_weapon(js):
        weapon_inputs(t, g, b, js, fl, co, tx, by)
        feats = {"Weapon"} | ({"Weapon Music"} if music_inputs(t, g, b, fl, co, tx, by) else set())
        for stage, fn, feat in WEAPON_EXTRAS:
            if stage in fam_stages and fn(t, g, b, js, fl, co, tx, by):
                feats.add(feat)
        mat["gi_feat"] = ",".join(sorted(set(mat.get("gi_feat", "").split(",")) - {""} | feats))
    restore_custom(t, g, custom, b)
    b.new_frame("Output", rows=1)
    out = b.new("ShaderNodeOutputMaterial")
    t.links.new(g.outputs["Shader"], out.inputs["Surface"])
    if abs(fl.get("_MainTexAlphaUse", 0) - 1.0) < 0.1:
        mat.surface_render_method = "DITHERED"
    mat.use_backface_culling = fl.get("_CullMode", 0) == 2
    mat["gi_backuv"] = int(fl.get("_CullMode", 0) == 0 and fl.get("_UseBackFaceUV2", 0) > 0.5)
    if mat["gi_backuv"]:
        mat.use_backface_culling = True
    tdecl = set(_shader_props().get(shader_name(js)) or ())
    solid = ("_TransparentAlphaOffset" in tdecl and fl.get("_TransparentAlphaOffset", 0.0) >= 1.0
             and fl.get("_TransparentAlpha", 1.0) >= 0.999)
    if veil:
        mat.surface_render_method = "BLENDED"
        mat.use_transparency_overlap = False
    elif "Character_Uber_Transparent" in sname and not solid:
        mat["gi_feat"] = "Alpha Blend"
        set_input(g, "Alpha Blend", True)
        mat.surface_render_method = "BLENDED"
        mat.use_transparency_overlap = True
    return {"mode": role, "textures": sorted(imgs), "closures": sorted(boxes)}


col = bpy.data.collections[AGENT]
report = {}
jsons = {}
for f in sorted(os.listdir(MATS)) if os.path.isdir(MATS) else ():
    if f.endswith(".json"):
        _js = load_json(os.path.join(MATS, f))
        if _js:
            jsons[f[:-5]] = _js
FLAME_STATE = any(is_hair_flame(*props(j), mat_keywords(j)) for j in jsons.values() if j)


CHAR_DATA = model_data.model_data(DATA, ROOT, "forms.json", col, (AGENT,))


def form_material_values():
    out = {}
    for form in CHAR_DATA.get("forms", {}).values():
        for mname, props_ in (form.get("material_values") or {}).items():
            out.setdefault(mname, {}).update(props_)
    return out


FORM_VALUES = form_material_values()
MODEL_STAGES = tuple(CHAR_DATA.get("stages", ()))


def spec_props():
    out = {}
    for k, v in list(globals().items()):
        if k.isupper() and isinstance(v, tuple):
            for e in v:
                if isinstance(e, tuple) and len(e) == 4 and isinstance(e[3], str) and e[3].startswith("_"):
                    out.setdefault(e[3], [])
                    if e[0] not in out[e[3]]:
                        out[e[3]].append(e[0])
    return out


TEX_ST_PREFIX = dict({"_HighlightMaskTex": "Mask", "_HighlightMaskTex2": "Mask 2", "_Mask": "Mask"},
                     **{key: p for p, key, ext in FLAMERIB_KEYS})
STATE_NAMES = {"_RampTexWeakStrongLerp": ("Ramp Strong Mix", "f"), "_RampTexScale": ("Ramp Power", "f"),
               "_RampTexBrightness": ("Ramp Brightness", "f"), "_RampTexNoiseBrightness": ("Ramp Noise", "f"),
               "_FireNoiseInt": ("Fire Noise Strength", "f"), "_FireTex_Switch": ("Fire Channel", "i"),
               "_Mask2Switch": ("Mask 2 Channel", "i"), "_HighlightTex_LightColor": ("Highlight Light", "f"),
               "_HighlightTex_DarkColor": ("Highlight Dark", "f"), "_DissolveSoft1": ("Dissolve Soft", "f"),
               "_DissolveRange1": ("Dissolve Range", "f"), "_Switch": ("Dissolve Switch", "f"),
               "_OutlineWidth": ("Dissolve Edge Width", "f"), "_OutlineColor": ("Dissolve Edge Color", "c"),
               "_EdgeBlur": ("Edge Blur", "f"), "_EdgeBlurPower": ("Edge Blur Power", "f"),
               "_AllColorBrightness": ("Brightness", "c"), "_Fire02_Color": ("Fire 2 Color", "c"),
               "_FireColor": ("Fire Color", "c"), "_Mask2Speed": ("Mask 2 Speed", "p")}


def resolve_state(props, names=()):
    rev = {v: k for k, v in GLOBAL_MAP.items()}
    spec = spec_props()
    out, outline, unknown = {}, {}, []
    for p, v in props.items():
        q = "_" + p[len("_Override"):] if p.startswith("_Override") else p
        col = isinstance(v, list) and len(v) == 4
        val = lin({"r": v[0], "g": v[1], "b": v[2], "a": v[3]}) if col and not q.endswith("_ST") else v
        m = re.match(r"^_(FirstShadowMultColor|CoolShadowMultColor)(\d?)$", q)
        st = STATE_NAMES.get(q)
        if st and st[0] in names and not any(n in names for n in spec.get(q, [])):
            out[st[0]] = {"c": val, "i": int(v) if not col else v, "p": (v[0], v[1], 0.0) if col else v}.get(st[1], v)
        elif q.endswith("_ST"):
            pre = TEX_ST_PREFIX.get(q[:-3])
            if pre and col:
                out[pre + " Scale"] = (v[0], v[1], 0.0)
                out[pre + " Offset"] = (v[2], v[3], 0.0)
            else:
                unknown.append(p)
        elif q in ("_UseCharacterShadowStyle", "_EnableShadowStyle"):
            out["Shadow Style"] = v > 0.5
        elif q == "_DissolveStyle":
            out["Dissolve Style"] = v > 0
            out["Dissolve Style Value"] = v
        elif q == "_BumpScale":
            out["Bump Scale"] = v
        elif q == "_MetalMaterial":
            out["Metal"] = v > 0.5
        elif m:
            out["%s %d" % ("First Shadow" if m.group(1).startswith("First") else "Cool Shadow", int(m.group(2) or 1))] = val
        elif re.match(r"^_EmissionScaler\d$", q):
            out["Emission Scaler %s" % q[-1]] = val
        elif q == "_EnableFakePoint":
            out["Fake Point"] = v > 0.5
        elif q.startswith("_FakePoint"):
            out["Fake Point " + re.sub(r"(?<!^)([A-Z])", r" \1", q[len("_FakePoint"):])] = val
        elif q in ("_OutlineWidth", "_OutlineColor"):
            outline["Outline Width" if q == "_OutlineWidth" else "Outline Color 1"] = val
        elif q in spec:
            out[next((n for n in spec[q] if n in names), spec[q][0])] = val
        elif q in rev:
            out[rev[q]] = val
        else:
            unknown.append(p)
    return out, outline, unknown


def store_form_values():
    forms = CHAR_DATA.get("forms") or {}
    if not any(f.get("state_values") or f.get("switches") for f in forms.values()):
        return {}
    report_ = {}
    for o in model_objs(col):
        if o.type != "MESH":
            continue
        for m in o.data.materials:
            if not m or m.get("gi_outline_of") or m.get("gi_nightsoul_of"):
                continue
            base = mat_base(m.name)
            g = char_node(m) or shader_node(m)
            if "gi_form_values" in m:
                del m["gi_form_values"]
            if g is None:
                continue
            om = og = None
            for x in bpy.data.materials:
                if x.get("gi_outline_of") == m.name and x.node_tree:
                    og = next((n for n in x.node_tree.nodes if n.type == "GROUP" and n.node_tree and "Outline Width" in n.inputs), None)
                    if og is not None:
                        om = x
                        break
            per = {}
            for key, f in forms.items():
                sv = f.get("state_values") or {}
                vals, outline, unknown = resolve_state(dict(sv.get(base) or sv.get("*") or {}), set(g.inputs.keys()))
                vals.update(f.get("switches") or {})
                if "UV1" not in o.data.uv_layers:
                    for k in ("Dissolve Style", "Dissolve Style Value"):
                        vals.pop(k, None)
                    report_.setdefault(base, set()).add("no UV1: Dissolve Style left off")
                per[key] = {"shader": {k: v for k, v in vals.items() if k in g.inputs},
                            "outline": {k: v for k, v in outline.items() if og is not None and k in og.inputs}}
                if unknown:
                    report_.setdefault(base, set()).update(unknown)

            def now(node, k):
                v = node.inputs[k].default_value
                return list(v) if hasattr(v, "__len__") else v
            switched = set().union(*[set(f.get("switches") or {}) for f in forms.values()])
            for key, f in forms.items():
                for k in switched - set(f.get("switches") or {}):
                    if k in g.inputs and g.inputs[k].type == "BOOLEAN":
                        per[key]["shader"].setdefault(k, False)
            sk = set().union(*[set(p["shader"]) for p in per.values()])
            ok_ = set().union(*[set(p["outline"]) for p in per.values()])
            if not sk and not ok_:
                continue
            for p in per.values():
                p["shader"] = dict({k: now(g, k) for k in sk}, **p["shader"])
                p["outline"] = dict({k: now(og, k) for k in ok_}, **p["outline"])
            m["gi_form_values"] = json.dumps(per)
            if om is not None:
                om["gi_form_values_of"] = m.name
    return {k: sorted(v) for k, v in report_.items()}


def apply_material_values(name, js):
    vals = FORM_VALUES.get(name)
    if not vals or not js:
        return js
    sp = js.setdefault("m_SavedProperties", {})
    for k, v in vals.items():
        if isinstance(v, (int, float)):
            sp.setdefault("m_Floats", {})[k] = float(v)
        elif isinstance(v, (list, tuple)) and len(v) == 4:
            sp.setdefault("m_Colors", {})[k] = {"r": v[0], "g": v[1], "b": v[2], "a": v[3]}
    return js


for _n in list(jsons):
    jsons[_n] = apply_material_values(_n, jsons[_n])


def pair_veils():
    kinds = {k: veil_kind(props(j)[0]) for k, j in jsons.items()}
    out = {}
    for k, kind in kinds.items():
        if kind != "shadow":
            continue
        tex = props(jsons[k])[2].get("_MainTex")
        mates = [m for m, x in kinds.items() if x == "alpha" and tex and props(jsons[m])[2].get("_MainTex") == tex]
        if mates:
            out[k] = mates
        else:
            fl = normalize(jsons[k])["m_SavedProperties"]["m_Floats"]
            fl.update({"_SrcBlendMode": 5.0, "_DstBlendMode": 10.0, "_MainTexAlphaUse": 0.0})
    return out


VEIL_PAIRS = pair_veils()
AVATAR_MODEL = KIND in ("character", "npc") or any(mat_role(j) == "face" for j in jsons.values())
HEAD_FLAGS = head_flags([(shader_name(j), mat_role(j)) + tuple(props(j)) for j in jsons.values()])
MONSTER_MODEL = KIND == "monster" or any(n.startswith(("Monster_", "Codex_Monster_")) for n in (
    AGENT, os.path.basename(os.path.normpath(ROOT)), *(os.path.splitext(f)[0] for f in os.listdir(ROOT) if f.lower().endswith(".fbx"))))


def planned_families(only=None):
    want = {}

    def slots(o):
        for m in o.data.materials:
            if m:
                yield m.name
                yield from VEIL_PAIRS.get(mat_base(m.name), ())

    for o in model_objs(col):
        if o.type != "MESH":
            continue
        for mname in slots(o):
            js = jsons.get(mat_base(mname))
            if not js:
                continue
            sname, role = shader_name(js), mat_role(js)
            if role in ("unlit", "pupil", "effect", "transparent", "veil_shadow"):
                continue
            fl_, co_, tx_ = props(js)
            if prop_effect(fl_, co_, tx_, mat_keywords(js)) or next((1 for suffix, grp, fn in effect_builders() if sname.endswith(suffix)), None) \
                    or ported_parent(sname):
                continue
            name, stages = family_for(sname, role, is_weapon(js), KIND, fl_, co_, tx_, mname, mat_keywords(js))
            if only is None or mname in only:
                want[name] = stages
    return sorted(want.items())


def status_span(objs):
    import numpy as np
    box = {}
    for o in objs:
        if o.type != "MESH" or not len(o.data.vertices):
            continue
        co = np.empty(len(o.data.vertices) * 3, dtype=np.float32)
        o.data.vertices.foreach_get("co", co)
        mw = world_matrix(o)
        w = co.reshape(-1, 3) @ np.array(mw.to_3x3()).T + np.array(mw.translation)
        box[o] = (w.min(0), w.max(0))
    if not box:
        return
    lo = np.min([a for a, c in box.values()], 0)
    hi = np.max([c for a, c in box.values()], 0)
    for o in set(box) | {x for x in col.all_objects if x.type == "MESH"}:
        oc = np.array(world_matrix(o).translation)
        o["gi_status_lo"] = [float(x) for x in lo - oc]
        o["gi_status_hi"] = [float(x) for x in hi - oc]
        if "gi_status_span" in o:
            del o["gi_status_span"]

FAMILY_PLAN = planned_families()
FAMILY_BUILT = globals()["ENSURE_FAMILIES"](FAMILY_PLAN) if globals().get("ENSURE_FAMILIES") else {}
for o in model_objs(col):
    if o.type != "MESH" or o.get("gi_eye_backing"):
        continue
    ca = o.data.color_attributes
    if "Col" not in ca and len(ca) == 1:
        ca[0].name = "Col"
    if not len(ca):
        wc = ca.new("Col", "BYTE_COLOR", "CORNER")
        wc.data.foreach_set("color", [1.0] * (len(wc.data) * 4))
        ca.active_color = wc
        ca.render_color_index = 0
        o.data["gi_white_col"] = True
    if "UV0" in o.data.uv_layers:
        o.data.uv_layers["UV0"].active_render = True
        o.data.uv_layers.active = o.data.uv_layers["UV0"]
    roles = set()
    for m in o.data.materials:
        if m and mat_base(m.name) in jsons:
            roles.add(mat_role(jsons[mat_base(m.name)]))
    o["gi_roles"] = ",".join(sorted(roles))
    o["gi_agent"] = AGENT
    o.shadow_terminator_geometry_offset = 1.0
    o.shadow_terminator_normal_offset = 0.01
    names = [mat_base(m.name) for m in o.data.materials if m]
    if "gi_import_hidden" not in o:
        o["gi_import_hidden"] = bool(o.hide_viewport)
    if any(n in jsons and is_weapon(jsons[n]) for n in names):
        o["gi_import_hidden"] = False
        o.hide_viewport = False
        o.hide_render = False
    base = part_name(o)
    prop = base.startswith("SkillObj_") and AVATAR_MODEL
    if prop:
        o["gi_prop"] = 1
    elif "gi_prop" in o:
        del o["gi_prop"]
    prop_on = prop and bool(o.get("gi_prop_on"))
    if prop_on:
        o["gi_import_hidden"] = False
        o.hide_viewport = False
        o.hide_render = False
    if o["gi_import_hidden"]:
        o.hide_viewport = True
        o.hide_render = True
    placeholder = [n not in jsons or "UnityBuiltin" in shader_name(jsons[n]) or n.startswith(("Avatar_Default_Mat", "miHoYoDiffuse"))
                   for n in names]
    extra = not prop_on and (prop or base == "EyeStar" or (placeholder and all(placeholder)))
    o["gi_extra"] = bool(extra)
    if extra:
        o.hide_render = True
        o.hide_viewport = True


def mesh_users(mat):
    base = mat.get("gi_extra_of")
    return [o for o in bpy.data.objects if o.type == "MESH" and any(
        m and (m.name == mat.name or (base and mat_base(m.name) == base)) for m in o.data.materials)]


def world_matrix(o):
    if o.parent is None:
        return o.matrix_basis.copy()
    return world_matrix(o.parent) @ o.matrix_parent_inverse @ o.matrix_basis


status_span(model_objs(col))


def mark_overlays(near=0.01, share=0.9):
    from mathutils.kdtree import KDTree
    meshes = [o for o in model_objs(col) if o.type == "MESH" and len(o.data.vertices)]
    shown = [o for o in meshes if not o.get("gi_import_hidden") and not o.get("gi_extra")]
    trees = {}
    found = {}
    for o in meshes:
        if not o.get("gi_import_hidden") or o.get("gi_extra"):
            continue
        mw = world_matrix(o)
        pts = [mw @ v.co for v in o.data.vertices]
        best, best_share = "", 0.0
        for s in shown:
            if s.name not in trees:
                kd = KDTree(len(s.data.vertices))
                sw = world_matrix(s)
                for i, v in enumerate(s.data.vertices):
                    kd.insert(sw @ v.co, i)
                kd.balance()
                trees[s.name] = kd
            kd = trees[s.name]
            hit = sum(1 for p in pts if kd.find(p)[2] < near) / len(pts)
            if hit > best_share:
                best, best_share = s.name, hit
        o["gi_overlays"] = best if best_share >= share else ""
        if o["gi_overlays"]:
            found[o.name] = best
    return found


report["overlays"] = mark_overlays()
by_base = {part_name(o): o for o in model_objs(col) if o.type == "MESH"}
expr_face = by_base.get("Face_Eye")
has_expr = expr_face is not None and any(
    m and "FacialUVExpression" in shader_name(jsons.get(mat_base(m.name), {})) for m in expr_face.data.materials)
plain = by_base.get("Face")
hs_owner = plain if plain is not None else expr_face
for o in [o for o in model_objs(col) if o.type == "MESH"]:
    o.driver_remove('["gi_hs_xyz"]')
    if "gi_hs_xyz" not in o.keys():
        o["gi_hs_xyz"] = (0.0, 0.0, 0.0)
    o.id_properties_ui("gi_hs_xyz").update(min=-3.0, max=3.0, soft_min=-3.0, soft_max=3.0, step=1, precision=2)
    if hs_owner is not None and o != hs_owner:
        for i in range(3):
            dr = o.driver_add('["gi_hs_xyz"]', i).driver
            dr.type = "AVERAGE"
            var = dr.variables.new()
            var.type = "SINGLE_PROP"
            var.targets[0].id = hs_owner
            var.targets[0].data_path = '["gi_hs_xyz"][%d]' % i


def char_node(m):
    if not m or not m.node_tree:
        return None
    return next((n for n in m.node_tree.nodes if n.type == "GROUP" and is_shader_tree(n.node_tree)), None)


def shader_node(m):
    if not m or not m.node_tree:
        return None
    return next((n for n in m.node_tree.nodes if n.type == "GROUP" and n.node_tree
                 and any(s.type == "SHADER" for s in n.outputs)), None)


def link_hair_shadow():
    face_mat, face_node = None, None
    for o in [hs_owner] if hs_owner is not None else []:
        for m in o.data.materials:
            n = char_node(m)
            if n and "Face" in n.inputs and n.inputs["Face"].default_value:
                face_mat, face_node = m, n
                break
    if face_node is None or "Hair Shadow" not in face_node.inputs:
        return 0
    seen_mats = set()
    linked = 0
    for o in [o for o in model_objs(col) if o.type == "MESH"]:
        for m in o.data.materials:
            n = char_node(m)
            if not n or m == face_mat or m.name in seen_mats or "Hair Shadow" not in n.inputs:
                continue
            seen_mats.add(m.name)
            path = 'nodes["%s"].inputs["Hair Shadow"].default_value' % n.name
            m.node_tree.driver_remove(path)
            if n.inputs["Hair Shadow"].default_value:
                dr = m.node_tree.driver_add(path).driver
                dr.type = "AVERAGE"
                var = dr.variables.new()
                var.type = "SINGLE_PROP"
                var.targets[0].id_type = "MATERIAL"
                var.targets[0].id = face_mat
                var.targets[0].data_path = 'node_tree.nodes["%s"].inputs["Hair Shadow"].default_value' % face_node.name
                linked += 1
    return linked


def rim_edges(o, pts):
    keys = [tuple(round(x, 5) for x in p) for p in pts]
    edges = {}
    for poly in o.data.polygons:
        vs = list(poly.vertices)
        for i, j in zip(vs, vs[1:] + vs[:1]):
            edges.setdefault(frozenset((keys[i], keys[j])), []).append((i, j))
    return [e[0] for e in edges.values() if len(e) == 1], keys


def behind_verts(face, over, near=0.001, edge=0.0001):
    fw, ow = world_matrix(face), world_matrix(over)
    fp = [fw @ v.co for v in face.data.vertices]
    op = [ow @ v.co for v in over.data.vertices]
    if not face.data.polygons or not over.data.polygons:
        return []
    f_rim, f_keys = rim_edges(face, fp)
    o_rim, o_keys = rim_edges(over, op)
    f_edge = {f_keys[i] for e in f_rim for i in e}
    o_edge = {o_keys[i] for e in o_rim for i in e}

    def at_rim(p):
        for i, j in o_rim:
            q, t = intersect_point_line(p, op[i], op[j])
            q = op[i] if t < 0.0 else op[j] if t > 1.0 else q
            if (p - q).length < edge:
                return True
        return False

    found = set()
    tree = BVHTree.FromPolygons(op, [tuple(p.vertices) for p in over.data.polygons])
    for i, p in enumerate(fp):
        hit = tree.find_nearest(p, near)[0]
        if hit is not None and not at_rim(hit):
            found.add(i)
    tree = BVHTree.FromPolygons(fp, [tuple(p.vertices) for p in face.data.polygons])
    for k, p in zip(o_keys, op):
        poly = None if k in o_edge else tree.find_nearest(p, near)[2]
        if poly is not None:
            found.update(face.data.polygons[poly].vertices)
    return [i for i in found if f_keys[i] not in f_edge and f_keys[i] not in o_edge]


if plain is not None:
    mod = plain.modifiers.get("GI Face Behind")
    behind = behind_verts(plain, expr_face) if has_expr else []
    group = plain.vertex_groups.get("GI Face Behind")
    if group is not None:
        plain.vertex_groups.remove(group)
    if behind:
        plain.vertex_groups.new(name="GI Face Behind").add(behind, 1.0, "REPLACE")
        if mod is None:
            mod = plain.modifiers.new("GI Face Behind", "DISPLACE")
        mod.vertex_group = "GI Face Behind"
        mod.direction = "NORMAL"
        mod.mid_level = 0.0
        mod.strength = -0.0003
    elif mod is not None:
        plain.modifiers.remove(mod)
OUTLINE_CO = {"Outline Width Adjust Zs": "_OutlineWidthAdjustZs", "Outline Width Adjust Scales": "_OutlineWidthAdjustScales"}
OUTLINE_FL = {"Outline Width": "_OutlineWidth", "Max Outline Z Offset": "_MaxOutlineZOffset",
              "Outline Offset Block B": "_OutlineOffsetBlockBChannel", "Outline Slope Offset": "_OutlinePolygonOffsetFactor",
              "Outline Vertex Color Passthrough": "_OutlineVertexColorPassthrough"}


def outline_plan(m, js):
    fl, co, tx = props(js)
    role = mat_role(js)
    eye_brow = "_Mat_Brow" in m.name and fl.get("_UseEyeMask", 0) > 0.5 and abs(fl.get("_MainTexAlphaUse", 0) - 3.0) < 0.1
    sname = shader_name(js)
    no_pass = sname.endswith(("/Character_Uber_MosterDitherAlpha", "/Character_Base_SkirkTrans")) or m.get("gi_role") == "hidden" or \
        (sname.endswith(("/Monster_OutlineEmission", "/Monster_Asmoday_Cloak")) and fl.get("_OutlineType", 2) < 0.5)
    if sname.endswith(FORCE_TOON) or magforce_family(sname):
        role = "toon"
    simple = simple_toon(fl, co) or skin_outline(fl, co) is not None
    width = fl.get("_Scale", 0.01) * 3.0 if simple else fl.get("_OutlineWidth", 0.0)
    decl = _declared(sname)
    if decl and not simple and not decl & {"_OutlineColor", "_OutlineWidth"}:
        no_pass = True
    if role not in ("toon", "face") or width <= 0.0 or "Transparent" in sname or eye_brow or no_pass:
        return None
    on = lambda k: fl.get(k, 0) > 0.5
    status = globals().get("STATUS") or ""
    st = set()
    if role == "face" and "_FaceMapTex" in tx and image(tx["_FaceMapTex"], True):
        st.add("face map")
    if sname.endswith(("/Monster_Eldritch_Tentacle", "/Monster_Devourer", "/Monster_Asmoday_Cloak")) and \
            fl.get("_SkipRimHitColorToggle", 0) < 0.5:
        st.add("hit")
    if sname.endswith(("/Monster_OutlineEmission", "/Monster_Asmoday_Cloak")):
        st.add("emission")
    if sname.endswith("/Character_SRP_MosterSlime") and on("_UseMaterialMasksTex") and image(tx.get("_MaterialMasksTex", ""), True):
        st.add("mask ids")
    if status == "death" and image(STATUS_DEATH_NOISE, True):
        st.add("death")
    if sname.endswith(("/AvatarDeath", "/MonsterDeath", "/Effect_MonsterDie", "/Character_Uber_SimpleGranite")) and \
            image(tx.get("_DissolveNoise", ""), True):
        st.add("death")
    if magforce_family(sname) and (on("_EnableCharacterMagForce") or on("_EnableCharacterMagForce_CopyID_1")):
        st.add("mag force")
        if on("_EnableGradientRamp") and image(tx.get("_GradientRampTex", ""), False):
            st.add("ramp")
    if STATUS_OUTLINE.get(status):
        st.add("status")
    if status == "dissolve" and image(STATUS_DISSOLVE_TEX[0][0], True):
        st.add("status dissolve")
    if "_MainTex" in tx and on("_EnableHandEffect") and image(tx.get("_HandEffectMainTex", ""), True) and \
            image(tx["_MainTex"], False):
        st.add("hand")
    if outline_ramp_on(js, fl, tx) or outline_crack_on(js, fl, tx):
        st.add("ramp")
    if cutoff_mask_on(js, fl, tx):
        st.add("cutoff mask")
    found = [(k, lbl) for k, lbl in OUTLINE_STAGES if k in st]
    return role, simple, width, family_name("GI Outline", found), tuple(k for k, lbl in found)


def outline_ramp_on(js, fl, tx):
    kw = mat_keywords(js)
    on = ("ENABLE_GRADIENT_RAMP" in kw) if kw else fl.get("_EnableGradientRamp", 0) > 0.5
    return on and bool(tx.get("_GradientRampTex")) and bool(image(tx["_GradientRampTex"], False))


def outline_crack_on(js, fl, tx):
    kw = mat_keywords(js)
    on = ("ENABLE_CHARACTER_WILD_HUNT_SDF_CRACK_ON" in kw) if kw else fl.get("_EnableCharacterWildHuntSDFCrack", 0) > 0.5
    k = "_CharacterWildHuntSDFCrackMask"
    return on and bool(tx.get(k)) and bool(image(tx[k], True)) and "_CharacterWildHuntSDFCrackModelOutlineColor" in \
        set(_shader_props().get(shader_name(js)) or ())


def outline_ramp_inputs(t, b, g, js, fl, co, tx):
    vals = {}
    if "Outline Ramp Maps" in g.inputs and outline_ramp_on(js, fl, tx):
        img = image(tx["_GradientRampTex"], False)
        box = multi_box(t, "Outline Ramp Maps", ["Ramp UV"], [("Ramp", "RGBA")],
                        [(img, "Ramp UV", [("Color", "Ramp")], "Linear", "EXTEND")], -1100, -900)
        link_in(t, box, g, "Outline Ramp Maps")
        rc = co.get("_RampClampFactor") or {"r": 0.0, "g": 1.0}
        vals.update({"Outline Gradient Ramp": True, "Outline Ramp Invert": fl.get("_InvGradientRamp", 0) > 0.5,
                     "Outline Ramp Clamp": (rc.get("r", 0.0), rc.get("g", 1.0), 0.0), "Outline Ramp Intensity": fl.get("_RampIntensity", 1.0)})
    if "Outline Crack" in g.inputs and outline_crack_on(js, fl, tx):
        K = "_CharacterWildHuntSDFCrack"
        st = co.get(K + "MaskST") or {"r": 1.0, "g": 1.0, "b": 0.0, "a": 0.0}
        uvm = "UV1" if fl.get(K + "MaskUVSwitch", 0) > 0.5 else "UV0"
        n = uv_image(t, b, image(tx[K + "Mask"], True), "crack mask", uvm, ((st["r"], st["g"], 0.0), (st["b"], st["a"], 0.0)))
        link_in(t, n.outputs["Color"], g, "Outline Crack Mask")
        link_in(t, n.outputs["Alpha"], g, "Outline Crack Mask Alpha")
        vals.update({"Outline Crack": True, "Outline Crack Color": colr(co, K + "ModelOutlineColor"),
                     "Outline Crack Channel": int(fl.get(K + "MaskChannelSwitch", 0)),
                     "Outline Crack Offset": fl.get(K + "MaskGradientOffset", 0.0), "Outline Crack Softness": fl.get(K + "MaskGradientSoftness", 1.0)})
    put_vals(g, vals)
    return vals


def build_outline(m, js):
    fl, co, tx = props(js)
    name = m.name + "_Outline"
    sname = shader_name(js)
    plan = outline_plan(m, js)
    if plan is None:
        old = bpy.data.materials.get(name)
        if old and old.users == 0:
            bpy.data.materials.remove(old)
        for k in ("gi_outline_mat", "gi_keep_outline"):
            if k in m:
                del m[k]
        return None
    role, simple, width, fam, stages = plan
    if fam not in bpy.data.node_groups and globals().get("ENSURE_FAMILIES"):
        globals()["ENSURE_FAMILIES"]([(fam, stages)])
    if fam not in bpy.data.node_groups:
        fam = "GI Outline"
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
    main_st_map(t, b, js, list(imgs.values()))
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
    g.node_tree = bpy.data.node_groups[fam]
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
    if (globals().get("STATUS") or "") == "death" and "Death Live" in g.inputs and status_death_noise(t, b, g):
        put_vals(g, {"Outline Dissolve": True, "Death Mode": 0, "Death Dissolve Value": 1.0, "Death Live": True,
                     "Death Outline Double": False})
    status_dissolve_inputs(None, t, g, b, None, {}, {}, {}, -400)
    so = STATUS_OUTLINE.get(globals().get("STATUS") or "")
    if so and "Status Outline" in g.inputs:
        put_vals(g, {"Status Outline": True, "Status Outline Color": so[0], "Status Outline Intensity": so[1],
                     "Status Outline Hide": so[2]})
    sk = skin_outline(fl, co)
    if sk:
        put_vals(g, dict([("Outline Color %d" % k, sk) for k in range(1, 6)] + [("Outline Intensity %d" % k, 0.0) for k in range(1, 6)]))
    if simple:
        simp = "_BackFaceColorMode" in fl
        face_b = not simp and "_FaceMapTex" in tx
        put_vals(g, {"Outline Width": width if simp else 0.03,
                     "Max Outline Z Offset": fl.get("_Scale", 0.01) * 100.0 if simp else 1.0 if face_b else fl.get("_OutLineZOffset", 0.0) * 100.0,
                     "Outline Offset Block B": 0.0 if simp or face_b else 1.0,
                     "Outline Width Adjust Zs": (0.01, 2.0, 6.0), "Outline Width Adjust Scales": (0.105, 0.245, 0.6)})
    if shader_name(js).endswith(("/Monster_Eldritch_Tentacle", "/Monster_Devourer", "/Monster_Asmoday_Cloak")) and \
            fl.get("_SkipRimHitColorToggle", 0) < 0.5:
        set_input(g, "Outline Hit Add", hit_rim(fl, co))
    on = lambda k: fl.get(k, 0) > 0.5
    if sname.endswith("/Monster_OutlineEmission"):
        sc = fl.get("_Scale", 0.01) * 100.0
        put_vals(g, {"Outline Width": fl.get("_OutlineWidth", 0.04) * sc, "Max Outline Z Offset": fl.get("_MaxOutlineZOffset", 1.0) * sc,
                     "Outline No Intensity": True, "Outline Emission Strength": fl.get("_OutLineEmissionStrengthLerp", 0.0),
                     "Outline Color Adjust": on("_UseOutlineColorAdjust"), "Outline Adjust Color": colr(co, "_OutlineColorAdjust"),
                     "Outline Color Channel": int(fl.get("_OutlineColorByVertexColorChannel", 0)),
                     "Outline Width Adjust": on("_UseOutlineWidthAdjust"), "Outline Width Adjust Value": fl.get("_OutlineWidthAdjust", 1.0),
                     "Outline Width Channel": int(fl.get("_OutlineWidthByVertexColorChannel", 0))})
    if sname.endswith("/Monster_Asmoday_Cloak"):
        set_input(g, "Outline No Intensity", True)
    mimg = image(tx.get("_MaterialMasksTex", ""), True) if sname.endswith("/Character_SRP_MosterSlime") and on("_UseMaterialMasksTex") else None
    if mimg:
        mn = uv_image(t, b, mimg, "_MaterialMasksTex", "UV0", tex_st(js, "_MaterialMasksTex"), "EXTEND")
        link_in(t, mn.outputs["Color"], g, "Outline Mask")
        link_in(t, mn.outputs["Alpha"], g, "Outline Mask Alpha")
        put_vals(g, {"Outline Mask IDs": True, "Outline Mask Order": 1, "Outline Mask Override": on("_MaterialMaskOverrideToggle"),
                     "Outline Mask Override Channel": int(fl.get("_MaterialMaskOverrideChannel", 0)),
                     "Outline Mask No Tint": on("_MaterialMaskNotUseTinColor")})
    dimg = image(tx["_DissolveNoise"], True) if shader_name(js).endswith("/AvatarDeath") and "_DissolveNoise" in tx else None
    if dimg:
        dn = uv_image(t, b, dimg, "_DissolveNoise", "UV0", tex_st(js, "_DissolveNoise"))
        link_in(t, dn.outputs["Color"], g, "Death Noise")
        set_input(g, "Outline Dissolve", True)
        set_input(g, "Death Dissolve Value", fl.get("_DissolveValue", 0.0))
    if sname.endswith(("/MonsterDeath", "/Effect_MonsterDie", "/Character_Uber_SimpleGranite")):
        legacy = sname.endswith("/MonsterDeath")
        if death_noise(t, b, g, js, fl, co, tx, not legacy, "_DissolveNoiseST", "_DissolveNoise"):
            ec = colr(co, "_DissolveColor", (0.0, 0.0, 0.0, 1.0))
            s = fl.get("_DissolveColorScaler", 0.0)
            put_vals(g, {"Outline Dissolve": True, "Death Dissolve Value": fl.get("_DissolveValue", 0.0),
                         "Death Mode": 0 if sname.endswith("/Character_Uber_SimpleGranite") else 1,
                         "Death Edge Width": fl.get("_DissolveEdgeWidth", 0.9), "Death Edge Color": (ec[0] * s, ec[1] * s, ec[2] * s, 1.0),
                         "Death Base Color": colr(co, "_DissolveBaseColor", (0.0, 0.0, 0.0, 1.0)),
                         "Death Outline Double": sname.endswith("/Effect_MonsterDie")})
    blend_ol = magforce_family(sname) and "_EnableCharacterLocalPosDirectionMask" in _shader_props().get(sname, ())
    if magforce_family(sname) and (fl.get("_EnableCharacterMagForce", 0) > 0.5 or fl.get("_EnableCharacterMagForce_CopyID_1", 0) > 0.5):
        dd = co.get("_CharacterDirectionMaskDir", {"r": -1.0, "g": 0.0})
        ld = co.get("_CharacterLocalPosDirectionMaskDir", {"r": 0.0, "g": 0.0, "b": 1.0})
        if blend_ol and fl.get("_EnableGradientRamp", 0) > 0.5 and "Outline Ramp Maps" in g.inputs:
            img = image(tx.get("_GradientRampTex", ""), False)
            if img:
                link_in(t, multi_box(t, "Outline Ramp Maps", ["Ramp UV"], [("Ramp", "RGBA")],
                                     [(img, "Ramp UV", [("Color", "Ramp")], "Linear", "EXTEND")], -1100, -900), g, "Outline Ramp Maps")
                rc = co.get("_RampClampFactor") or {"r": 0.0, "g": 1.0}
                put_vals(g, {"Outline Gradient Ramp": True, "Outline Ramp Invert": fl.get("_InvGradientRamp", 0) > 0.5,
                             "Outline Ramp Clamp": (rc.get("r", 0.0), rc.get("g", 1.0), 0.0),
                             "Outline Ramp Intensity": fl.get("_RampIntensity", 1.0)})
        put_vals(g, {"Mag Force Outline": not blend_ol, "Mag Blend Outline": blend_ol,
                     "Local Dir Mask": fl.get("_EnableCharacterLocalPosDirectionMask", 0) > 0.5,
                     "Local Dir Mask Dir": (ld.get("r", 0.0), ld.get("g", 0.0), ld.get("b", 1.0)),
                     "Local Dir Mask Range": fl.get("_CharacterLocalPosDirectionMaskRange", 0.0),
                     "Local Dir Mask Fade": fl.get("_CharacterLocalPosDirectionMaskFade", 1.0)})
        put_vals(g, {"Mag Force Outline Color": colr(co, "_CharacterMagForceOutlineColor"),
                     "Direction Mask": fl.get("_EnableCharacterUVDirectionMask", 0) > 0.5,
                     "Direction Mask UV": int(fl.get("_CharacterDirectionMaskUVSwitch", 0)), "Direction Mask Dir": (dd["r"], dd["g"], 0.0),
                     "Direction Mask Range": fl.get("_CharacterDirectionMaskRange", 0.0),
                     "Direction Mask Fade": fl.get("_CharacterDirectionMaskFade", 1.0)})
        body = char_node(m)
        path = 'nodes["%s"].inputs["Direction Mask Range"].default_value' % g.name
        t.driver_remove(path)
        if body is not None:
            dr = t.driver_add(path).driver
            dr.type = "AVERAGE"
            var = dr.variables.new()
            var.type = "SINGLE_PROP"
            var.targets[0].id_type = "MATERIAL"
            var.targets[0].id = m
            var.targets[0].data_path = 'node_tree.nodes["%s"].inputs["Direction Mask Range"].default_value' % body.name
    ramp_vals = outline_ramp_inputs(t, b, g, js, fl, co, tx)
    cutoff_mask_inputs(om, t, g, b, js, fl, co, tx, 0)
    if "_MainTex" in imgs:
        link_in(t, imgs["_MainTex"].outputs["Color"], g, "Main Tex")
        if uber_hand_inputs(om, t, g, b, js, fl, co, tx, 0) or ramp_vals.get("Outline Crack"):
            link_in(t, imgs["_MainTex"].outputs["Alpha"], g, "Main Alpha")
    if "_LightMapTex" in imgs:
        link_in(t, imgs["_LightMapTex"].outputs["Alpha"], g, "LightMap Alpha")
    if box:
        link_in(t, box, g, "Face Map")
    b.new_frame("Output", rows=1)
    out = b.new("ShaderNodeOutputMaterial")
    t.links.new(g.outputs["Shader"], out.inputs["Surface"])
    t.links.new(g.outputs["Displacement"], out.inputs["Displacement"])
    om.displacement_method = "DISPLACEMENT"
    om.use_backface_culling = True
    om.use_backface_culling_shadow = True
    om.surface_render_method = "DITHERED"
    om.use_fake_user = False
    m["gi_keep_outline"] = om
    return om.name


def build_nightsoul_shell(m, js):
    fl, co, tx = props(js)
    name = m.name + "_Nightsoul"
    body = char_node(m)
    if body is None or "Nightsoul" not in body.inputs or "GI Nightsoul Outline" not in bpy.data.node_groups:
        old = bpy.data.materials.get(name)
        if old and old.users == 0:
            bpy.data.materials.remove(old)
        for k in ("gi_nightsoul_mat", "gi_keep_nightsoul"):
            if k in m:
                del m[k]
        return None
    om = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    om.use_nodes = True
    om["gi_nightsoul_of"] = m.name
    om["gi_outline_of"] = m.name
    m["gi_nightsoul_mat"] = om.name
    t = om.node_tree
    t.nodes.clear()
    b = B(t, -1100, 300)
    b.rowh = 300
    b.new_frame("GI Nightsoul Outline (glow shell, all game values are inputs on this node)", rows=1, color=(0.25, 0.15, 0.12),
                colw=320)
    g = b.new("ShaderNodeGroup", "GI Nightsoul Outline")
    g.node_tree = bpy.data.node_groups["GI Nightsoul Outline"]
    g.width = 300
    if not nightsoul_boxes(t, tx, g, 0):
        for k in ("gi_nightsoul_mat", "gi_keep_nightsoul"):
            if k in m:
                del m[k]
        bpy.data.materials.remove(om)
        return None
    put_vals(g, ns_vals(NIGHTSOUL_SHELL, js, fl, co))
    if t.animation_data:
        for d in list(t.animation_data.drivers):
            t.animation_data.drivers.remove(d)
    for s in g.inputs:
        src = body.inputs.get(s.name)
        if src is None or not hasattr(s, "default_value") or not hasattr(src, "default_value") or s.type != src.type:
            continue
        path = 'nodes["%s"].inputs["%s"].default_value' % (g.name, s.name)
        spath = 'node_tree.nodes["%s"].inputs["%s"].default_value' % (body.name, s.name)
        n = len(s.default_value) if s.type in ("RGBA", "VECTOR") else 0
        for i in range(n) if n else (None,):
            fc = t.driver_add(path, i) if i is not None else t.driver_add(path)
            dr = fc.driver
            dr.type = "AVERAGE"
            var = dr.variables.new()
            var.type = "SINGLE_PROP"
            var.targets[0].id_type = "MATERIAL"
            var.targets[0].id = m
            var.targets[0].data_path = spath + ("[%d]" % i if i is not None else "")
    b.new_frame("Output", rows=1)
    out = b.new("ShaderNodeOutputMaterial")
    t.links.new(g.outputs["Shader"], out.inputs["Surface"])
    t.links.new(g.outputs["Displacement"], out.inputs["Displacement"])
    om.displacement_method = "DISPLACEMENT"
    om.use_backface_culling = True
    om.use_backface_culling_shadow = True
    om.surface_render_method = "DITHERED"
    om.use_fake_user = False
    m["gi_keep_nightsoul"] = om
    return om.name


OUTLINE_PLAN = {}
for o in model_objs(col):
    if o.type != "MESH" or o.get("gi_eye_backing"):
        continue
    for m in o.data.materials:
        js = jsons.get(mat_base(m.name)) if m and not m.get("gi_outline_of") else None
        p = outline_plan(m, js) if js else None
        if p:
            OUTLINE_PLAN[p[3]] = p[4]
if OUTLINE_PLAN and globals().get("ENSURE_FAMILIES"):
    globals()["ENSURE_FAMILIES"](sorted(OUTLINE_PLAN.items()))
done = set()
for o in model_objs(col):
    if o.type != "MESH" or o.get("gi_eye_backing"):
        continue
    for m in o.data.materials:
        if not m or m.name in done or m.get("gi_outline_of"):
            continue
        done.add(m.name)
        js = jsons.get(mat_base(m.name))
        CUR_MAT[0] = m.name
        report[m.name] = build(m, js) if js else "no json"
        CUR_MAT[0] = None
        if js and "GI Outline" in bpy.data.node_groups:
            build_outline(m, js)
            build_nightsoul_shell(m, js)
report["fake point"] = fake_point_empty()
if MISSED:
    FORCE_STAGES = {k: tuple(sorted(v)) for k, v in MISSED.items()}
    report["forced stages"] = dict(FORCE_STAGES)
    MISSED.clear()
    if globals().get("ENSURE_FAMILIES"):
        globals()["ENSURE_FAMILIES"](planned_families(set(FORCE_STAGES)))
    for o in model_objs(col):
        if o.type != "MESH" or o.get("gi_eye_backing"):
            continue
        for m in o.data.materials:
            if not m or m.name not in FORCE_STAGES or m.get("gi_outline_of"):
                continue
            js = jsons.get(mat_base(m.name))
            if js:
                report[m.name] = build(m, js)
                if "GI Outline" in bpy.data.node_groups:
                    build_outline(m, js)
                    build_nightsoul_shell(m, js)


def extra_pass_data():
    root = os.path.join(DATA, "characters")
    out = {}
    if not os.path.isdir(root):
        return out
    for d in sorted(os.listdir(root)):
        p = os.path.join(root, d, "extra_passes.json")
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as f:
                passes = json.load(f).get("passes", {})
            for base, names in passes.items():
                out[base] = [(os.path.join(root, d), n) for n in names]
    for fn in os.listdir(ROOT):
        if not fn.endswith("_renderers.json"):
            continue
        info = read_json(os.path.join(ROOT, fn), {})
        for r in info.get("renderers", []):
            mats, subs = r.get("materials") or [], r.get("subMeshes") or 0
            if subs and len(mats) > subs:
                have = out.setdefault(mats[subs - 1], [])
                for n in mats[subs:]:
                    if n not in [x[1] for x in have] and os.path.isfile(os.path.join(MATS, n + ".json")):
                        have.append((ROOT, n))
    for base, mates in VEIL_PAIRS.items():
        have = out.setdefault(base, [])
        have += [(ROOT, n) for n in mates if n not in [x[1] for x in have]]
    return out


def build_extra_passes():
    data = extra_pass_data()
    made = {}
    for o in model_objs(col):
        if o.type != "MESH":
            continue
        pairs = []
        for m in o.data.materials:
            if not m or m.get("gi_outline_of") or mat_base(m.name) not in data:
                continue
            for d, name in data[mat_base(m.name)]:
                path = os.path.join(d, "Materials", name + ".json")
                if not os.path.isfile(path):
                    continue
                if name not in made:
                    for k, v in texture_index(os.path.join(d, "Textures"), None).items():
                        TEX.setdefault(k, v)
                    js = load_json(path)
                    if not js:
                        continue
                    em = bpy.data.materials.get(name) or bpy.data.materials.new(name)
                    em["gi_extra_of"] = mat_base(m.name)
                    made[name] = build(em, js)
                pairs.append([m.name, name])
        if pairs:
            o["gi_extra_passes"] = json.dumps(pairs)
        elif "gi_extra_passes" in o:
            del o["gi_extra_passes"]
    return made


report["extra_passes"] = build_extra_passes()


def build_flame_ribbons():
    rd = ribbon_data()
    arm = next((o for o in model_objs(col) if o.type == "ARMATURE"), None)
    if not rd or arm is None:
        return {}
    bmap = model_data.bone_map(sorted({b for r in rd["ribbons"] for b in r["bones"]}), arm.data.bones.keys())
    if not all(bmap.values()):
        return {"missing bones": sorted(k for k, v in bmap.items() if not v)}
    heads = [tuple(arm.matrix_world @ arm.data.bones[b].head_local) for b in bmap.values()]
    rest = rd.get("rest")
    scale, rot, move = model_data.fit([rest[b] for b in bmap] if rest else heads, heads)
    for k, v in texture_index(os.path.join(rd["dir"], "Textures"), None).items():
        TEX.setdefault(k, v)
    mats, made = {}, {}
    for r in rd["ribbons"]:
        name = r["material"]
        if name in mats:
            continue
        js = load_json(os.path.join(rd["dir"], "Materials", name + ".json"))
        if not js:
            continue
        em = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        made[name] = build(em, js)
        mats[name] = em
    verts, faces, uvs, groups, slots, nrms = [], [], [], {}, [], []
    for r in rd["ribbons"]:
        if r["material"] not in mats:
            continue
        base = len(verts)
        v = r["verts"]
        verts += [tuple(p) for p in (scale * np.array(v).reshape(-1, 3) @ rot.T + move).tolist()]
        tr = r["tris"]
        mi = list(mats).index(r["material"])
        for i in range(0, len(tr), 3):
            faces.append((base + tr[i], base + tr[i + 1], base + tr[i + 2]))
            slots.append(mi)
        u = r["uv"]
        uvs += [(u[i], u[i + 1]) for i in range(0, len(u), 2)]
        nv = r.get("normals") or []
        nrms += [tuple(n) for n in (np.array(nv).reshape(-1, 3) @ rot.T).tolist()] if nv else [(0.0, 0.0, 0.0)] * (len(v) // 3)
        for k, ws in enumerate(r["weights"]):
            for bi, w in ws:
                groups.setdefault(bmap[r["bones"][bi]], []).append((base + k, w))
    oname = "%s_%s" % (AGENT, rd.get("object", "Flame Ribbons"))
    o = next((x for x in model_objs(col) if x.get("gi_ribbons")), None) or bpy.data.objects.get(oname)
    me = bpy.data.meshes.new(oname)
    me.from_pydata(verts, [], faces)
    uvl = me.uv_layers.new(name=rd.get("uv", "UV0"))
    loops = np.zeros(len(me.loops), dtype=np.int64)
    me.loops.foreach_get("vertex_index", loops)
    uvl.data.foreach_set("uv", np.array(uvs, dtype=np.float32)[loops].ravel())
    me.polygons.foreach_set("material_index", slots)
    me.polygons.foreach_set("use_smooth", [True] * len(faces))
    for m in mats.values():
        me.materials.append(m)
    me.update()
    if any(any(n) for n in nrms):
        me.normals_split_custom_set_from_vertices(nrms)
    if o is None:
        o = bpy.data.objects.new(oname, me)
        col.objects.link(o)
    else:
        old = o.data
        o.data = me
        if old.users == 0:
            bpy.data.meshes.remove(old)
        o.vertex_groups.clear()
    me.name = oname
    o.parent = arm
    o.matrix_parent_inverse = arm.matrix_world.inverted()
    o.matrix_basis.identity()
    for bn, items in groups.items():
        vg = o.vertex_groups.new(name=bn)
        for vi, w in items:
            vg.add([vi], w, "REPLACE")
    mod = next((m for m in o.modifiers if m.type == "ARMATURE"), None) or o.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    o["gi_ribbons"] = True
    o["gi_agent"] = AGENT
    o["gi_import_hidden"] = True
    o["gi_extra"] = False
    o["gi_overlays"] = ""
    o["hjt_src_name"] = rd.get("object", "Flame Ribbons")
    o.visible_shadow = False
    o.hide_viewport = True
    o.hide_render = True
    return {"object": o.name, "verts": len(verts), "materials": made}


report["flame_ribbons"] = build_flame_ribbons()
report["form values"] = store_form_values()


def billboards(me):
    nv = len(me.vertices)
    if nv == 0 or nv % 4 or nv > 4000:
        return False
    parent = list(range(nv))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for p in me.polygons:
        vs = list(p.vertices)
        for v in vs[1:]:
            ra, rb = find(vs[0]), find(v)
            if ra != rb:
                parent[ra] = rb
    sizes = {}
    for v in range(nv):
        r = find(v)
        sizes[r] = sizes.get(r, 0) + 1
    return len(sizes) > 1 and all(s == 4 for s in sizes.values())


for o in model_objs(col):
    if o.type != "MESH" or o.get("gi_eye_backing"):
        continue
    ms = [m for m in o.data.materials if m and not m.get("gi_outline_of")]
    fx = [m for m in ms if any(k in m.get("gi_shader", "") for k in EFFECT_SHADERS + ("/UI/Particle",))
          and not any(k in m.get("gi_shader", "") for k in WEAPON_SHADERS)]
    if not ms or len(fx) != len(ms):
        continue
    o.visible_shadow = False
    todo = MONSTER_MODEL and (any(m.get("gi_role") != "effect_shader" for m in fx) or billboards(o.data))
    if todo and not o.get("gi_extra"):
        o["gi_fx_unported"] = True
        o.hide_viewport = True
        o.hide_render = True
    elif not todo and o.get("gi_fx_unported"):
        del o["gi_fx_unported"]
        if not o.get("gi_import_hidden") and not o.get("gi_extra"):
            o.hide_viewport = False
            o.hide_render = False
def mark_eye_parts(limit=0.01):
    from mathutils.bvhtree import BVHTree
    fobs = [o for o in model_objs(col) if o.type == "MESH" and part_name(o) in ("Face", "Face_Eye")]
    if not fobs:
        return {}
    verts, polys = [], []
    for f in fobs:
        off = len(verts)
        verts += [f.matrix_world @ v.co for v in f.data.vertices]
        polys += [[off + i for i in p.vertices] for p in f.data.polygons]
    tree = BVHTree.FromPolygons(verts, polys)
    out = {}
    for o in [o for o in model_objs(col) if o.type == "MESH" and o not in fobs]:
        me = o.data
        hair = {i for i, m in enumerate(me.materials) if m and "_Mat_Hair" in m.name and not m.get("gi_outline_of")}
        flags = np.zeros(len(me.polygons), bool)
        if hair:
            parent = {}

            def find(a):
                while parent.get(a, a) != a:
                    parent[a] = parent.get(parent[a], parent[a])
                    a = parent[a]
                return a

            hp = [p for p in me.polygons if p.material_index in hair]
            for p in hp:
                vs = list(p.vertices)
                for v in vs:
                    parent.setdefault(v, v)
                r0 = find(vs[0])
                for v in vs[1:]:
                    parent[find(v)] = r0
            isl = {}
            for p in hp:
                isl.setdefault(find(p.vertices[0]), []).append(p.index)
            mw = o.matrix_world
            for ps in isl.values():
                vi = {v for i in ps for v in me.polygons[i].vertices}
                if all(tree.find_nearest(mw @ me.vertices[v].co)[3] < limit for v in vi):
                    flags[ps] = True
        at = me.attributes.get("gi_hs_nocast")
        if flags.any():
            if at is None or at.domain != "FACE" or at.data_type != "BOOLEAN":
                if at is not None:
                    me.attributes.remove(at)
                at = me.attributes.new("gi_hs_nocast", "BOOLEAN", "FACE")
            at.data.foreach_set("value", flags.tolist())
            out[o.name] = int(flags.sum())
        elif at is not None:
            me.attributes.remove(at)
    return out


report["hair_shadow_linked"] = link_hair_shadow()
report["hair_shadow_eye_parts"] = mark_eye_parts()
result = report
