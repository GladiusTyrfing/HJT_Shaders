import bpy
import json
import os
import re

FRAME_LABEL = 28

def _rgba(v):
    v = [float(x) for x in v] + [1.0] * (4 - len(v))
    return {"r": v[0], "g": v[1], "b": v[2], "a": v[3]}


def normalize(js):
    if not isinstance(js, dict) or "m_SavedProperties" in js:
        return js
    colors = {k: _rgba(v) for k, v in (js.get("colors") or {}).items()}
    for k, v in (js.get("vectors") or {}).items():
        colors.setdefault(k, _rgba(v))
    tex = {}
    for t in js.get("textures") or []:
        if not t.get("slot"):
            continue
        empty = bool(t.get("empty", True)) or not t.get("name")
        til = (list(t.get("tiling") or [1, 1]) + [1, 1])[:2]
        off = (list(t.get("offset") or [0, 0]) + [0, 0])[:2]
        tex[t["slot"]] = {"m_Texture": {"m_FileID": 0, "m_PathID": t.get("pathId", 0), "Name": "" if empty else t["name"],
                                        "IsNull": empty},
                          "m_Scale": {"X": til[0], "Y": til[1]}, "m_Offset": {"X": off[0], "Y": off[1]}}
    name = js.get("name", "")
    return {"m_Shader": {"Name": js.get("shader", ""), "m_FileID": 0, "m_PathID": 0, "IsNull": False},
            "m_SavedProperties": {"m_TexEnvs": tex, "m_Ints": None, "m_Floats": dict(js.get("floats") or {}),
                                  "m_Colors": colors},
            "m_ValidKeywords": list(js.get("keywords") or []), "m_Name": name, "Name": name}


_SHADER_PROPS = {}


def _shader_props():
    if not _SHADER_PROPS:
        p = os.path.join(globals().get("DATA") or "", "shared", "shader_props.json")
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as f:
                _SHADER_PROPS.update(json.load(f))
    return _SHADER_PROPS


_IDENTIFIED = {}


def identify_shader(js):
    sp = js.get("m_SavedProperties") or {}
    keys = set()
    for k in ("m_Floats", "m_Colors", "m_TexEnvs"):
        keys |= set((sp.get(k) or {}).keys())
    memo = frozenset(keys)
    if memo in _IDENTIFIED:
        return _IDENTIFIED[memo]
    best = None
    for n, ps in _shader_props().items():
        if not set(ps) - keys and (best is None or len(ps) > best[0]):
            best = (len(ps), n)
    _IDENTIFIED[memo] = best[1] if best else ""
    return _IDENTIFIED[memo]


def game_shader(js):
    return (normalize(js).get("m_Shader") or {}).get("Name") or ""


def unknown_shader(name):
    return bool(name) and bool(_shader_props()) and name not in _shader_props()


def is_toon_shader(name):
    s = _shader_props().get(name.replace(" (inferred)", "")) or ()
    return "_LightArea" in s or ("_FirstShadowMultColor" in s and ("_LightMapTex" in s or "_SkinTintColor" in s))


def veil_kind(fl):
    if "_EyeTransAlpha" not in fl or "_EnableCameraDirFade" not in fl:
        return ""
    return "shadow" if fl.get("_SrcBlendMode") == 0.0 and fl.get("_DstBlendMode") == 3.0 else "alpha"


DEPTH_EYE_SHADER = "miHoYo/Avatar/Character_Eye_Columbina"


def depth_eye(fl):
    return "_UV2Radius" in fl and "_Layer1Enable" in fl


def shader_name(js):
    js = normalize(js)
    veil = veil_kind((js.get("m_SavedProperties") or {}).get("m_Floats") or {})
    if veil:
        return "miHoYo/Avatar/Character_Uber_TransparentVeil" + ("Shadow" if veil == "shadow" else "")
    name = (js.get("m_Shader") or {}).get("Name") or ""
    if not name or "/" not in name or unknown_shader(name):
        fl = (js.get("m_SavedProperties") or {}).get("m_Floats") or {}
        name = DEPTH_EYE_SHADER if depth_eye(fl) else identify_shader(js) or name
    if name:
        return name
    sp = js.get("m_SavedProperties") or {}
    fl = sp.get("m_Floats") or {}
    tx = sp.get("m_TexEnvs") or {}
    if "_EyeDiscRadius" in fl or "_ParallaxLayer1Tex" in tx:
        return "miHoYo/Avatar/Character_Eye_Uber (inferred)"
    if "_FacialUVExpressionEnable" in fl:
        return "miHoYo/Uber/Character/Character_Uber_FacialUVExpression (inferred)"
    if fl.get("_SrcBlendMode") == 5.0 and fl.get("_DstBlendMode") == 10.0:
        return "miHoYo/Avatar/Character_Uber_Transparent (inferred)"
    if "_LightMapTex" in tx:
        return "miHoYo/Character/Character_Base_Uber (inferred)"
    return ""


_TEX_IDS = {}
BODY_SDF = re.compile(r"^(?:NPC_)?Avatar_(Boy|Girl|Lady|Male|Loli)_")


def _tex_ids():
    if not _TEX_IDS:
        p = os.path.join(globals().get("DATA") or "", "shared", "texture_ids.json")
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as f:
                _TEX_IDS.update(json.load(f))
        _TEX_IDS.setdefault("", "")
    return _TEX_IDS


def name_textures(js):
    sp = js.get("m_SavedProperties") or {}
    te = sp.get("m_TexEnvs") or {}
    ids = _tex_ids()
    for v in te.values():
        t = v.get("m_Texture") or {}
        if not t.get("Name") and t.get("m_PathID") and ids.get(str(t["m_PathID"])):
            t["Name"] = ids[str(t["m_PathID"])]
            t["IsNull"] = False
    fl = sp.get("m_Floats") or {}
    sdf = (te.get("_FaceSdfMap") or {}).get("m_Texture") or {}
    body = BODY_SDF.match(js.get("m_Name") or js.get("Name") or "")
    if fl.get("_UseFaceSDF", 0) > 0.5 and "_FaceSdfMap" in te and not sdf.get("Name") and body:
        te["_FaceSdfMap"]["m_Texture"] = dict(sdf, Name="Avatar_%s_Tex_FaceSDF" % body.group(1), IsNull=False)
        js["gi_guessed"] = sorted(set(js.get("gi_guessed") or []) | {"_FaceSdfMap"})
    return js


def load_json(path):
    js = read_json(path)
    return name_textures(normalize(js)) if js else {}


def props(js):
    sp = normalize(js).get("m_SavedProperties") or {}
    fl = sp.get("m_Floats") or {}
    co = sp.get("m_Colors") or {}
    tx = {k: v["m_Texture"]["Name"] for k, v in (sp.get("m_TexEnvs") or {}).items()
          if v.get("m_Texture") and not v["m_Texture"].get("IsNull", True)}
    return fl, co, tx


EFFECT_SHADERS = ("/Effects/", "/Particles/", "/CG/", "VeilShadow")
WEAPON_SHADERS = ("Weapon_Effects_Uber", "Fire_Weapon", "WeaponsDissolve", "WeaponsSKK")


def is_weapon(js):
    return any(k in shader_name(js) for k in WEAPON_SHADERS)


def wd_family(name):
    ps = set(_shader_props().get(name.replace(" (inferred)", "")) or ())
    return "_WeaponDissolveTex" in ps and "_UseCharacterWeaponEffects" not in ps and "_LightArea" in ps


DSTRIPE_SPEC = (("Blend Mode", "INT", 0, "_DataStripeColorBlendMode"), ("UV1", "BOOLEAN", False, "_DataStripeUVMode"),
                ("Direction", "VECTOR", (1.0, 0.0, 0.0), "_DataStripeDirection"), ("Count", "FLOAT", 10.0, "_StripeCount"),
                ("Width", "FLOAT", 0.5, "_StripeWidth"), ("Gap Softness", "FLOAT", 0.1, "_StripeGapSoftness"),
                ("Density", "FLOAT", 1.0, "_StripeGradientDensity"), ("Length", "FLOAT", 0.5, "_StripeGradientLength"),
                ("Random Length", "BOOLEAN", False, "_UseRandomLength"), ("Min Length", "FLOAT", 0.2, "_RandomMinLength"),
                ("Max Length", "FLOAT", 0.5, "_RandomMaxLength"), ("Softness", "FLOAT", 0.3, "_StripeGradientSoftness"),
                ("Peak Offset", "FLOAT", 0.0, "_StripeGradientPeakOffset"), ("Random Offset", "FLOAT", 0.0, "_RandomOffset"),
                ("Speed", "FLOAT", 1.0, "_StripeSpeed"), ("Random Speed", "BOOLEAN", False, "_UseRandomSpeed"),
                ("Min Speed", "FLOAT", 0.5, "_RandomMinSpeed"), ("Max Speed", "FLOAT", 2.0, "_RandomMaxSpeed"),
                ("Gap Color", "RGBA", (0.0, 0.0, 0.0, 1.0), "_StripeGapColor"),
                ("Bright Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_StripeBrightColor"),
                ("Dark Color", "RGBA", (0.0, 0.0, 0.0, 1.0), "_StripeDarkColor"),
                ("Random Brightness", "BOOLEAN", False, "_UseRandomBrightness"), ("Min Brightness", "FLOAT", 0.5, "_RandomMinBrightness"),
                ("Brightness Speed", "FLOAT", 0.0, "_RandomBrightnessSpeed"), ("Emission", "FLOAT", 0.0, "_StripeEmissionStrength"),
                ("Seed", "FLOAT", 0.0, "_StripeRandomSeed"), ("Mask Channel", "INT", 0, "_StripeMaskChannelSwitch"),
                ("Mask UV1", "BOOLEAN", False, "_StripeMaskUVMode"))
DSTRIPE_LAYERS = (("Stripe ", "Data Stripe", ""), ("Stripe 2 ", "Data Stripe 2", "_CopyID_1"))
IRI_SPEC = (("Iri Blend Mode", "INT", 0, "_StripeIriBlendMode"), ("Iri Strength", "FLOAT", 1.0, "_StripeIriStrength"),
            ("Iri Offset", "FLOAT", 0.0, "_StripeIriOffset"), ("Iri Mask Channel", "INT", 0, "_StripeIriMaskChannel"),
            ("Iri FX", "BOOLEAN", False, "_StripeIriFXEnable"), ("Iri Sample Mode", "INT", 0, "_StripeIriFXSampleMode"),
            ("Iri Facet Normal", "BOOLEAN", False, "_StripeIriFXFacetNormal"), ("Iri Facet Smooth", "FLOAT", 0.0, "_StripeIriFXFacetSmooth"),
            ("Iri Noise Channel", "INT", 0, "_StripeIriFXNoiseChannel"), ("Iri Form Break", "FLOAT", 0.0, "_StripeIriFXFormBreak"),
            ("Iri FX Weight", "FLOAT", 1.0, "_StripeIriFXWeight"), ("Iri Hue Shift", "FLOAT", 0.0, "_StripeIriFXHueShift"),
            ("Iri Saturation", "FLOAT", 1.0, "_StripeIriFXSaturation"), ("Iri Value", "FLOAT", 1.0, "_StripeIriFXValue"),
            ("Iri Glow", "FLOAT", 0.0, "_StripeIriFXGlow"), ("Iri Key", "BOOLEAN", False, "_StripeIriFXKeyEnable"),
            ("Iri Key Color", "RGBA", (0.0, 0.0, 0.0, 1.0), "_StripeIriFXKeyColor"),
            ("Iri Key Threshold", "FLOAT", 0.0, "_StripeIriFXKeyThreshold"), ("Iri Key Softness", "FLOAT", 0.1, "_StripeIriFXKeySoftness"),
            ("Iri Tiling", "VECTOR", (1.0, 1.0, 0.0), "_StripeIriFXTiling"), ("Iri Flow Dir", "VECTOR", (1.0, 0.0, 0.0), "_StripeIriFXFlowDir"),
            ("Iri Flow Speed", "FLOAT", 0.0, "_StripeIriFXFlowSpeed"), ("Iri Distort", "FLOAT", 0.0, "_StripeIriFXDistort"),
            ("Iri Ramp Range", "FLOAT", 1.0, "_StripeIriFXRampRange"), ("Iri Distort U Speed", "FLOAT", 0.0, "_StripeIriFXDistortUSpeed"),
            ("Iri Distort V Speed", "FLOAT", 0.0, "_StripeIriFXDistortVSpeed"), ("Iri View", "BOOLEAN", False, "_StripeIriViewEnable"),
            ("Iri View Weight", "FLOAT", 1.0, "_StripeIriViewWeight"), ("Iri View Intensity", "FLOAT", 1.0, "_StripeIriViewIntensity"),
            ("Iri View Rotate", "FLOAT", 0.0, "_StripeIriViewRotate"), ("Iri View Refract", "BOOLEAN", False, "_StripeIriViewRefract"),
            ("Iri Refract Depth", "FLOAT", 0.0, "_StripeIriViewRefractDepth"),
            ("Iri Refract Scale", "VECTOR", (1.0, 1.0, 0.0), "_StripeIriViewRefractParam"),
            ("Iri Refract Offset", "VECTOR", (0.0, 0.0, 0.0), "_StripeIriViewRefractParam"))
PARV2_SPEC = (("Parallax V2 Blend", "FLOAT", 0.0, "_ParallaxV2BlendAmount"), ("Parallax V2 UV", "INT", 0, "_ParallaxV2UVChannel"),
              ("Parallax V2 Tint", "RGBA", (1.0, 1.0, 1.0, 1.0), "_ParallaxV2Tint"),
              ("Parallax V2 Mask Range", "VECTOR", (0.0, 1.0, 0.0), "_ParallaxV2UVMaskRange"),
              ("Parallax V2 Darken", "FLOAT", 0.0, "_ParallaxV2DarkenStrength"),
              ("Parallax V2 Cull Center", "VECTOR", (0.5, 0.5, 0.0), "_ParallaxV2CullCenter"),
              ("Parallax V2 Cull Radius", "FLOAT", 0.0, "_ParallaxV2CullRadius"),
              ("Parallax V2 Curvature", "FLOAT", 0.0, "_ParallaxV2SphereCurvature"),
              ("Parallax V2 Plane Scale", "VECTOR", (1.0, 1.0, 0.0), "_ParallaxV2SpherePlaneScale"),
              ("Parallax V2 Center", "VECTOR", (0.0, 0.0, 0.0), "_ParallaxV2SphereCenter"),
              ("Parallax V2 View 1", "FLOAT", 0.0, "_ParallaxV2Layer1ViewStrength"),
              ("Parallax V2 Layer 2 Scale", "VECTOR", (1.0, 1.0, 0.0), "_ParallaxV2Layer2Scale"),
              ("Parallax V2 View 2", "FLOAT", 0.0, "_ParallaxV2Layer2ViewStrength"),
              ("Parallax V2 View Dir 2", "VECTOR", (1.0, 1.0, 0.0), "_ParallaxV2Layer2ViewDirection"),
              ("Parallax V2 Mask", "BOOLEAN", False, "_ParallaxV2MaskEnable"),
              ("Parallax V2 Tex Scale", "VECTOR", (1.0, 1.0, 0.0), "_ParallaxV2Tex"),
              ("Parallax V2 Tex Offset", "VECTOR", (0.0, 0.0, 0.0), "_ParallaxV2Tex"),
              ("Parallax V2 Tex 2 Scale", "VECTOR", (1.0, 1.0, 0.0), "_ParallaxV2Tex2"),
              ("Parallax V2 Tex 2 Offset", "VECTOR", (0.0, 0.0, 0.0), "_ParallaxV2Tex2"))
PARV2_MAPS = (("Layer 1", "RGBA"), ("Layer 2", "RGBA"), ("Mask", "RGBA"))
DECAL_SPEC = (("Decal UV", "INT", 0, "_MetatronDecalUVChannel"), ("Decal Rotation", "FLOAT", 0.0, "_MetatronDecalRotation"),
              ("Decal Breath", "BOOLEAN", False, "_MetatronDecalRotBreathEnable"),
              ("Decal Breath Speed", "FLOAT", 1.0, "_MetatronDecalRotBreathSpeed"),
              ("Decal Breath Range", "FLOAT", 0.0, "_MetatronDecalRotBreathRange"),
              ("Decal Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_MetatronDecalColorHead"),
              ("Decal Opacity", "FLOAT", 1.0, "_MetatronDecalOpacity"), ("Decal Emissive", "BOOLEAN", False, "_MetatronDecalEmissive"),
              ("Decal Idle", "BOOLEAN", False, "_MetatronDecalIdleEnable"), ("Decal Float Speed", "FLOAT", 0.0, "_MetatronDecalFloatSpeed"),
              ("Decal Float Amount", "VECTOR", (0.0, 0.0, 0.0), "_MetatronDecalFloatAmount"),
              ("Decal Mask", "BOOLEAN", False, "_MetatronDecalMaskEnable"), ("Decal Mask UV", "INT", 0, "_MetatronDecalMaskUVChannel"),
              ("Decal Mask Channel", "INT", 0, "_MetatronDecalMaskChannel"),
              ("Decal Mask Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_MetatronDecalMaskColor"),
              ("Decal Mask Blend", "FLOAT", 0.0, "_MetatronDecalMaskColorBlend"),
              ("Decal Mask Emissive", "BOOLEAN", False, "_MetatronDecalMaskEmissive"),
              ("Decal Gradient", "BOOLEAN", False, ""), ("Decal Offset", "VECTOR", (0.0, 0.0, 0.0), "_MetatronDecalOffset"),
              ("Decal Scale", "FLOAT", 1.0, "_MetatronDecalScale"), ("Decal Mat ID", "INT", 0, "_MetatronDecalMatID"),
              ("Decal Gradient Dir", "BOOLEAN", False, "_MetatronDecalGradientDir"),
              ("Decal Gradient Range", "VECTOR", (0.0, 1.0, 0.0), "_MetatronDecalGradientRange"),
              ("Decal Color Tail", "RGBA", (1.0, 1.0, 1.0, 1.0), "_MetatronDecalColorTail"))
DECAL_MAPS = (("Decal", "RGBA"), ("Decal Alpha", "FLOAT"), ("Mask", "RGBA"), ("Mask Alpha", "FLOAT"), ("LightMap Alpha", "FLOAT"))
FDECAL_SPEC = (("Face Decal Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_CharacterFaceDecalColor"),
               ("Face Decal Opacity", "FLOAT", 1.0, "_CharacterFaceDecalOpacity"),
               ("Face Decal Multiply", "BOOLEAN", False, "_CharacterFaceDecalBlendMode"),
               ("Face Decal UV", "INT", 0, "_CharacterFaceDecalMaskUVSwitch"),
               ("Face Decal Tiling", "VECTOR", (1.0, 1.0, 0.0), "_CharacterFaceDecalMaskST"),
               ("Face Decal Offset", "VECTOR", (0.0, 0.0, 0.0), "_CharacterFaceDecalMaskST"),
               ("Face Decal Mirror U", "BOOLEAN", False, "_CharacterFaceDecalMask_MirrorU"),
               ("Face Decal Mirror V", "BOOLEAN", False, "_CharacterFaceDecalMask_MirrorV"),
               ("Face Decal Channel", "INT", 0, "_CharacterFaceDecalMaskChannelSwitch"),
               ("Face Decal Grad Offset", "FLOAT", 0.0, "_CharacterFaceDecalMaskGradientOffset"),
               ("Face Decal Softness", "FLOAT", 1.0, "_CharacterFaceDecalMaskGradientSoftness"),
               ("Face Decal Skip G", "BOOLEAN", False, "_CharacterFaceDecalSkipByLightmapG"),
               ("Face Decal Skip A", "BOOLEAN", False, "_CharacterFaceDecalSkipByLightmapA"))
FDECAL_MAPS = (("Mask", "RGBA"), ("Mask Alpha", "FLOAT"))
SHELLF_SPEC = (("Shell Height Tiling", "VECTOR", (1.0, 1.0, 0.0), "_ShellHeight"),
               ("Shell Height Offset", "VECTOR", (0.0, 0.0, 0.0), "_ShellHeight"),
               ("Shell Height Channel", "INT", 0, "_ShellHeightChannel"),
               ("Shell Detail Channel", "INT", 0, "_ShellHeightDetailChannel"),
               ("Shell Detail Mix", "FLOAT", 0.0, "_ShellHeightDetailMix"),
               ("Shell Detail Scale", "FLOAT", 1.0, "_ShellHeightDetailScale"),
               ("Shell Density Add", "FLOAT", 0.0, "_ShellMaskDensityAddScale"),
               ("Shell Dir Mul", "FLOAT", 0.0, "_ShellDirMul"),
               ("Shell AO", "FLOAT", 1.0, "_ShellAO"),
               ("Shell Shadow Dither", "FLOAT", 0.0, "_ShellShadowDitherStrength"),
               ("Shell Shadow Dither Short", "FLOAT", 0.0, "_ShellShadowDitherStrengthShortFur"),
               ("Shell Short Fur Threshold", "FLOAT", 0.5, "_ShellShortFurThreshold"),
               ("Shell SSS Strength", "FLOAT", 0.0, "_ShellSSSStrength"),
               ("Shell SSS Power", "FLOAT", 1.0, "_ShellSSSPower"),
               ("Shell SSS View Normal Mix", "FLOAT", 0.0, "_ShellSSSViewNormalMix"),
               ("Shell SSS Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_ShellSSSColor"),
               ("Shell SSS Fresnel Power", "FLOAT", 1.0, "_ShellSSSFresnelPower"),
               ("Shell SSS Fresnel Softness", "FLOAT", 0.0, "_ShellSSSFresnelSoftness"),
               ("Shell SSS Fresnel Dim Mix", "FLOAT", 0.0, "_ShellSSSFresnelDimMix"),
               ("Shell SSS Root Dim", "FLOAT", 1.0, "_ShellSSSRootDim"),
               ("Shell Rim Strength", "FLOAT", 0.0, "_ShellRimStrength"),
               ("Shell Rim Power", "FLOAT", 1.0, "_ShellRimPower"),
               ("Shell Rim Softness", "FLOAT", 0.0, "_ShellRimSoftness"),
               ("Shell Rim Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_ShellRimColor"))
SHELLF_MAPS = (("Height", "RGBA"), ("Height Alpha", "FLOAT"), ("Detail", "RGBA"), ("Detail Alpha", "FLOAT"),
               ("AO Height", "RGBA"), ("AO Height Alpha", "FLOAT"), ("Mask", "RGBA"), ("Mask Alpha", "FLOAT"))
SHELLF_VERTEX = (("Max Length", "_ShellMaxLength", 0.0), ("Fade Max Length", "_ShellFadeMaxLength", 0.0),
                 ("Grazing Threshold", "_ShellGrazingThreshold", 0.0), ("Grazing Softness", "_ShellGrazingSoftness", 0.001),
                 ("Grazing Hide Scale", "_ShellGrazingHideScale", 1.0), ("Gravity", "_ShellGravityStrength", 0.0),
                 ("Wind Strength", "_ShellWindStrength", 0.0), ("Wind Speed", "_ShellWindSpeed", 0.0),
                 ("Wind Frequency", "_ShellWindFrequency", 0.0), ("Wind Stiffness", "_ShellWindStiffness", 0.0),
                 ("Clump Strength", "_ShellClumpStrength", 0.0), ("Clump Frequency", "_ShellClumpFrequency", 1.0),
                 ("Clump X Channel", "_ShellClumpDirXChannel", 0.0), ("Clump Y Channel", "_ShellClumpDirYChannel", 1.0),
                 ("Flow World", "_ShellFlowMode", 0.0), ("Flow Strength", "_ShellFlowVertexStrength", 0.0))
TWINKLE_SPEC = (("Twinkle Channel", "INT", 0, "_StarTwinkleChannel"), ("Twinkle Scale", "VECTOR", (1.0, 1.0, 0.0), "_StarTwinkleTexST"),
                ("Twinkle Offset", "VECTOR", (0.0, 0.0, 0.0), "_StarTwinkleTexST"),
                ("Twinkle Scroll", "VECTOR", (0.0, 0.0, 0.0), "_StarTwinkleScrollSpeed"),
                ("Twinkle Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_StarTwinkleColor"),
                ("Twinkle Intensity", "FLOAT", 1.0, "_StarTwinkleIntensity"), ("Twinkle Noise Channel", "INT", 0, "_StarTwinkleNoiseChannel"),
                ("Twinkle Noise Scale", "VECTOR", (1.0, 1.0, 0.0), "_StarTwinkleNoiseTexST"),
                ("Twinkle Noise Offset UV", "VECTOR", (0.0, 0.0, 0.0), "_StarTwinkleNoiseTexST"),
                ("Twinkle Noise Scroll", "VECTOR", (0.0, 0.0, 0.0), "_StarTwinkleNoiseScroll"),
                ("Twinkle Noise Strength", "FLOAT", 0.0, "_StarTwinkleNoiseStrength"),
                ("Twinkle Noise Offset", "FLOAT", 0.0, "_StarTwinkleNoiseOffset"), ("Twinkle VC Channel", "INT", 0, "_StarTwinkleVCChannel"))
SPARKLE_SPEC = (("Sparkle UV Set", "INT", 0, "_ShiningUVChannel"), ("Sparkle Tiling", "FLOAT", 40.0, "_ShiningTiling"),
                ("Sparkle Size", "FLOAT", 0.2, "_ShiningSize"), ("Sparkle Frequency", "FLOAT", 1.0, "_ShiningFrequencncy"),
                ("Sparkle Density", "FLOAT", 0.02, "_ShiningDensity"), ("Sparkle Intensity", "FLOAT", 1.0, "_ShiningIntensity"),
                ("Sparkle Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_ShiningColor"),
                ("Sparkle Color Blend", "FLOAT", 0.0, "_ShiningColorBlend"), ("Sparkle Size Near", "FLOAT", 1.0, "_ShiningSizeNear"),
                ("Sparkle Size Far", "FLOAT", 1.0, "_ShiningSizeFar"), ("Sparkle Far Near", "FLOAT", 1.0, "_ShiningFarNearBlend"),
                ("Sparkle Max Distance", "FLOAT", 10.0, "_ShiningMaxDistance"),
                ("Sparkle Center Clamp", "BOOLEAN", False, "_UseShiningPhaseCenterClamp"),
                ("Sparkle Fade Softness", "FLOAT", 1.0, "_ShiningFadeSoftness"),
                ("Sparkle Emission", "FLOAT", 0.0, "_ShiningEmissionStrength"),
                ("Sparkle Not Use Mask", "BOOLEAN", False, "_ShiningNotUseMask"),
                ("Sparkle Camera World", "BOOLEAN", False, ""), ("Sparkle Camera Scale", "FLOAT", 1.0, ""))
def effect_blend_family(s):
    d = _declared(s)
    return {"_EffectBlendTypeSwitch", "_FresnelPower"} <= d and not d & {"_StarflowTex", "_DetailBlendMethod"}


def fresnel_add_family(s):
    return effect_blend_family(s) and "_FresnelPower_CopyID_1" in _declared(s)


def tint_blend_family(s):
    d = _declared(s)
    return "_EffectBlendTypeSwitch" in d and "_FresnelPower" not in d and not d & {"_StarflowTex", "_DetailBlendMethod"}


def fresnel_only_family(s):
    d = _declared(s)
    return {"_FresnelPower", "_FresnelColor"} <= d and "_EffectBlendTypeSwitch" not in d and not CRYSTAL_BLOCK <= d


SDFCRACK_SPEC = (
                 ("Crack Main", "BOOLEAN", False, "_EnableCharacterWildHuntSDFCrack"),
                 ("Crack Simple", "BOOLEAN", False, "_EnableCharacterWildHuntSDFCrackSimple"),
                 ("Crack Mask UV Set", "INT", 0, "_CharacterWildHuntSDFCrackMaskUVSwitch"),
                 ("Crack Mask Tiling", "VECTOR", (1.0, 1.0, 0.0), "_CharacterWildHuntSDFCrackMaskST"),
                 ("Crack Mask Offset", "VECTOR", (0.0, 0.0, 0.0), "_CharacterWildHuntSDFCrackMaskST"),
                 ("Crack Mask Channel", "INT", 0, "_CharacterWildHuntSDFCrackMaskChannelSwitch"),
                 ("Crack Gradient Offset", "FLOAT", 0.0, "_CharacterWildHuntSDFCrackMaskGradientOffset"),
                 ("Crack Gradient Softness", "FLOAT", 1.0, "_CharacterWildHuntSDFCrackMaskGradientSoftness"),
                 ("Crack Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_CharacterWildHuntSDFCrackColor"),
                 ("Crack Outline Width", "FLOAT", 0.0, "_CharacterWildHuntSDFCrackOutlineWidth"),
                 ("Crack Outline Fade", "FLOAT", 1.0, "_CharacterWildHuntSDFCrackOutlineEdgeFade"),
                 ("Crack Outline Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_CharacterWildHuntSDFCrackOutlineColor"),
                 ("Crack Tint", "BOOLEAN", False, "_CharacterWildHuntSDFCrackGradientTintToggle"),
                 ("Crack Tint Tiling", "VECTOR", (1.0, 1.0, 0.0), "_CharacterWildHuntSDFCrackGradientTintMaskST"),
                 ("Crack Tint UV Offset", "VECTOR", (0.0, 0.0, 0.0), "_CharacterWildHuntSDFCrackGradientTintMaskST"),
                 ("Crack Tint Channel", "INT", 0, "_CharacterWildHuntSDFCrackGradientTintMaskChannelSwitch"),
                 ("Crack Tint Shift", "FLOAT", 0.0, "_CharacterWildHuntSDFCrackGradientTintOffset"),
                 ("Crack Tint Softness", "FLOAT", 1.0, "_CharacterWildHuntSDFCrackGradientTintSoftness"),
                 ("Crack Tint Color 1", "RGBA", (1.0, 1.0, 1.0, 1.0), "_CharacterWildHuntSDFCrackGradientTintColor1"),
                 ("Crack Tint Color 2", "RGBA", (1.0, 1.0, 1.0, 1.0), "_CharacterWildHuntSDFCrackGradientTintColor2"),
                 ("Crack Detail", "BOOLEAN", False, "_CharacterWildHuntSDFCrackDetailTexToggle"),
                 ("Crack Detail Screen UV", "BOOLEAN", False, "_CharacterWildHuntSDFCrackDetailTexUVSwitch"),
                 ("Crack Detail Tiling", "VECTOR", (1.0, 1.0, 0.0), "_CharacterWildHuntSDFCrackDetailTexST"),
                 ("Crack Detail UV Offset", "VECTOR", (0.0, 0.0, 0.0), "_CharacterWildHuntSDFCrackDetailTexST"),
                 ("Crack Detail Speed", "VECTOR", (0.0, 0.0, 0.0), "_CharacterWildHuntSDFCrackDetailTexUVSpeed"),
                 ("Crack Detail Disturb", "FLOAT", 0.0, "_CharacterWildHuntSDFCrackDetailNormalDisturbScale"),
                 ("Crack Detail Channel", "INT", 0, "_CharacterWildHuntSDFCrackDetailTexChannelSwitch"),
                 ("Crack Detail Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_CharacterWildHuntSDFCrackDetailColor"),
                 ("Crack Detail Tint", "BOOLEAN", False, "_CharacterWildHuntSDFCrackDetailGradientTintToggle"),
                 ("Crack Detail Tint Shift", "FLOAT", 0.0, "_CharacterWildHuntSDFCrackDetailGradientTintOffset"),
                 ("Crack Detail Tint Soft", "FLOAT", 1.0, "_CharacterWildHuntSDFCrackDetailGradientTintSoftness"),
                 ("Crack Detail Tint 1", "RGBA", (1.0, 1.0, 1.0, 1.0), "_CharacterWildHuntSDFCrackDetailGradientTintColor1"),
                 ("Crack Detail Tint 2", "RGBA", (1.0, 1.0, 1.0, 1.0), "_CharacterWildHuntSDFCrackDetailGradientTintColor2"),
                 ("Crack Shadow Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_CharacterWildHuntSDFCrackLightShadowColor"),
                 ("Crack Shadow Range", "FLOAT", 0.0, "_CharacterWildHuntSDFCrackLightShadowRange"),
                 ("Crack Shadow Fade", "FLOAT", 1.0, "_CharacterWildHuntSDFCrackLightShadowFade"),
                 ("Crack Simple UV Set", "INT", 0, "_CharacterWildHuntSDFCrackSimpleMaskUVSwitch"),
                 ("Crack Simple Tiling", "VECTOR", (1.0, 1.0, 0.0), "_CharacterWildHuntSDFCrackSimpleMaskST"),
                 ("Crack Simple UV Offset", "VECTOR", (0.0, 0.0, 0.0), "_CharacterWildHuntSDFCrackSimpleMaskST"),
                 ("Crack Simple Channel", "INT", 0, "_CharacterWildHuntSDFCrackSimpleMaskChannelSwitch"),
                 ("Crack Simple Shift", "FLOAT", 0.0, "_CharacterWildHuntSDFCrackSimpleMaskGradientOffset"),
                 ("Crack Simple Softness", "FLOAT", 1.0, "_CharacterWildHuntSDFCrackSimpleMaskGradientSoftness"),
                 ("Crack Simple Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_CharacterWildHuntSDFCrackSimpleColor"),
                 ("Crack Simple Out Width", "FLOAT", 0.0, "_CharacterWildHuntSDFCrackSimpleOutlineWidth"),
                 ("Crack Simple Out Fade", "FLOAT", 1.0, "_CharacterWildHuntSDFCrackSimpleOutlineEdgeFade"),
                 ("Crack Simple Out Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_CharacterWildHuntSDFCrackSimpleOutlineColor"))
SDFCRACK_MAPS = (("Crack Mask", "RGBA"), ("Crack Mask Alpha", "FLOAT"), ("Crack Tint Mask", "RGBA"), ("Crack Tint Mask Alpha", "FLOAT"),
                 ("Crack Detail", "RGBA"), ("Crack Detail Alpha", "FLOAT"), ("Crack Simple Mask", "RGBA"),
                 ("Crack Simple Mask Alpha", "FLOAT"))
SDFCRACK_UVS = ("Crack Mask UV", "Crack Tint UV", "Crack Detail UV", "Crack Simple UV")
FNOISE_SPEC = (("Fresnel Noise Power", "FLOAT", 0.0, "_FresnelNoisePower"),
               ("Fresnel Noise Scale", "FLOAT", 0.0, "_FresnelNoiseScale"),
               ("Fresnel Noise Speed X", "FLOAT", 0.0, "_FresnelNoiseSpeedX"),
               ("Fresnel Noise Speed Y", "FLOAT", 0.0, "_FresnelNoiseSpeedY"),
               ("Fresnel Noise Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_FresnelNoiseColor"),
               ("Fresnel Noise Contrast", "FLOAT", 5.0, "_FresnelNoiseContrast"),
               ("Fresnel Warp Scale", "FLOAT", 0.0, "_FresnelWarpsScale"),
               ("Fresnel Noise Tiling", "VECTOR", (1.0, 1.0, 0.0), "_FresnelNoiseTexsST"),
               ("Fresnel Noise Offset", "VECTOR", (1.0, 1.0, 0.0), "_FresnelNoiseTexsST"),
               ("Fresnel Warp Tiling", "VECTOR", (1.0, 1.0, 0.0), "_FresnelWarpTexsST"),
               ("Fresnel Warp Offset", "VECTOR", (1.0, 1.0, 0.0), "_FresnelWarpTexsST"))
FNOISE_MAPS = (("Fresnel Noise", "RGBA"),)
TINT_BLEND_SPEC = (("Tint Blend", "BOOLEAN", False, "_EnableEffectBlend"),
                   ("Tint Blend Mode", "INT", 0, "_EffectBlendTypeSwitch"),
                   ("Tint Blend Opacity", "FLOAT", 1.0, "_EffectBlendOpacity"),
                   ("Tint Blend Channel", "INT", 0, "_VertexColorMaskSwitch"))
MAGNETIC_SPEC = (("Magnetic", "BOOLEAN", False, "_UseCharacterMagnetic"),
                 ("Magnetic Color", "RGBA", (0.0, 0.0, 0.0, 1.0), "_MagneticColor"),
                 ("Magnetic Scale", "FLOAT", 0.0, "_MagneticScale"),
                 ("Magnetic UV", "FLOAT", 0.0, "_MagneticUV"),
                 ("Magnetic Speed X", "FLOAT", 0.0, "_MagneticSpeedX"),
                 ("Magnetic Speed Y", "FLOAT", 0.0, "_MagneticSpeedY"),
                 ("Magnetic Tiling", "FLOAT", 1.0, "_MagneticTiling"),
                 ("Magnetic Warp Scale", "FLOAT", 0.0, "_MagneticWarpScale"),
                 ("Mag Warp Tex Scale", "VECTOR", (1.0, 1.0, 0.0), "_MagneticWarpTex"),
                 ("Mag Warp Speed", "VECTOR", (0.0, 0.0, 0.0), "_MagneticWarpTex"),
                 ("Magnetic Emission", "RGBA", (0.0, 0.0, 0.0, 1.0), "_MagneticEmissionColor"),
                 ("Mag Emission Scale", "FLOAT", 0.0, "_MagneticEmissionColorScale"))
TRACK_SPEC = (("Track", "BOOLEAN", False, "_EnableCharacterTrackTexLerp"),
              ("Track Tiling", "VECTOR", (1.0, 1.0, 0.0), "_TrackMainTexST"),
              ("Track Offset", "VECTOR", (0.0, 0.0, 0.0), "_TrackMainTexST"),
              ("Track Normal Scale", "FLOAT", 0.0, "_TrackNormalScale"),
              ("Track Split Axis", "INT", 2, "_TrackSplitAxisSwitch"),
              ("Track Split", "FLOAT", 0.0, "_TrackSplitThreshold"),
              ("Track Right Offset", "FLOAT", 0.0, "_TrackRightOffset"),
              ("Track Left Offset", "FLOAT", 0.0, "_TrackLeftOffset"))
TRACK_MAPS = (("Track Main", "RGBA"), ("Track LightMap", "RGBA"), ("Track LightMap Alpha", "FLOAT"), ("Track Normal", "RGBA"))
DSIMPLE_SPEC = (("Devourer Simple", "BOOLEAN", False, ""),
                ("Simple Star Tiling", "VECTOR", (1.0, 1.0, 1.0), "_StarTiling"),
                ("Simple Star Offset", "VECTOR", (0.0, 0.0, 0.0), "_StarOffset"),
                ("Simple Star Speed", "VECTOR", (0.0, 0.0, 0.0), "_StarSpeed"),
                ("Simple Star Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_StarColor"),
                ("Simple Star 2 Screen", "BOOLEAN", False, "_UseScreenUV"),
                ("Simple Star 2 Tiling", "VECTOR", (1.0, 1.0, 0.0), "_Star2Tiling"),
                ("Simple Star 2 Speed", "VECTOR", (0.0, 0.0, 0.0), "_Star2Speed"),
                ("Simple Star 2 Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_Star2Color"),
                ("Simple Star 2 White", "BOOLEAN", False, ""),
                ("Simple Mask Tiling", "VECTOR", (1.0, 1.0, 0.0), "_StarMask"),
                ("Simple Mask Offset", "VECTOR", (0.0, 0.0, 0.0), "_StarMask"),
                ("Simple Mask R Weight", "FLOAT", 1.0, "_MaskRWeight"),
                ("Simple Mask B Weight", "FLOAT", 0.0, "_MaskBWeight"),
                ("Simple Mask B Color", "RGBA", (0.0, 0.0, 0.0, 1.0), "_MaskBColor"),
                ("Simple UV Lerp Color 1", "RGBA", (1.0, 1.0, 1.0, 1.0), "_UVLerpColor1"),
                ("Simple UV Lerp Color 2", "RGBA", (1.0, 1.0, 1.0, 1.0), "_UVLerpColor2"),
                ("Simple UV Lerp Blend", "INT", 0, "_UVLerpColorBlendMode"),
                ("Simple UV Lerp Weight", "FLOAT", 0.0, "_UVLerpWeight"),
                ("Simple UV Lerp Range", "FLOAT", 0.0, "_UVLerpRange"),
                ("Simple UV Lerp Soft", "FLOAT", 0.001, "_UVLerpSoftness"),
                ("Simple UV Lerp Skip G", "BOOLEAN", False, "_SkipUVLerpColByVerColG"),
                ("Color Glitter", "BOOLEAN", False, "_EnableColorGlitter"),
                ("Glitter Tiling", "VECTOR", (1.0, 1.0, 0.0), "_GlitterTiling"),
                ("Glitter Speed", "VECTOR", (0.0, 0.0, 0.0), "_GlitterMoveSpeed"),
                ("Spark Mask Tiling", "VECTOR", (1.0, 1.0, 0.0), "_MaskTiling"),
                ("Spark Noise Range", "FLOAT", 1.0, "_NoiseRange"),
                ("Spark Noise Intensity", "FLOAT", 0.0, "_NoiseIntense"),
                ("Spark Frequency", "FLOAT", 0.0, "_SparkFreq"),
                ("Spark Tint", "RGBA", (1.0, 1.0, 1.0, 1.0), "_SparkTint"),
                ("Dots Tint", "RGBA", (1.0, 1.0, 1.0, 1.0), "_DotsTint"),
                ("Glitter By Color", "FLOAT", 0.0, "_EffectByCol"),
                ("Disturb Noise", "BOOLEAN", False, "_EnableDisturbNoise"),
                ("Disturb Tiling", "VECTOR", (1.0, 1.0, 1.0), "_DisturbNoiseTiling"),
                ("Disturb Speed", "VECTOR", (0.0, 0.0, 0.0), "_DisturbMoveSpeed"),
                ("Disturb Star Scale", "FLOAT", 0.0, "_DisturbStarScale"),
                ("Disturb Glitter Scale", "FLOAT", 0.0, "_DisturbGlitterScale"),
                ("Disturb Wave Scale", "FLOAT", 0.0, "_DisturbGlodWaveScale"),
                ("Gold Wave", "BOOLEAN", False, "_EnableGoldWave"),
                ("Gold Wave Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_GoldWaveColor"),
                ("Gold Wave Strength", "FLOAT", 1.0, "_GoldWaveColor"),
                ("Gold Wave Tiling", "VECTOR", (1.0, 1.0, 1.0), "_GoldWaveTiling"),
                ("Gold Wave Offset", "VECTOR", (0.0, 0.0, 0.0), "_GoldWaveOffset"),
                ("Gold Wave Speed", "VECTOR", (0.0, 0.0, 0.0), "_GoldWaveSpeed"),
                ("Gold Mask Contrast", "FLOAT", 1.0, "_GoldWaveMaskContrast"),
                ("Gold Mask Brightness", "FLOAT", 1.0, "_GoldWaveMaskBrightness"),
                ("Distance Tint", "BOOLEAN", False, "_UseDistanceTint"),
                ("Distance Tint Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_DistanceTintColor"),
                ("Tint Start Distance", "FLOAT", 20.0, "_TintStartDistance"),
                ("Tint Fade Distance", "FLOAT", 30.0, "_TintFadeDistance"))
VEIL_SPEC = (("Veil Alpha", "FLOAT", 1.0, "_TransparentAlpha"), ("Veil Eye Alpha", "FLOAT", 0.6, "_EyeTransAlpha"),
             ("Veil Distance Fade", "BOOLEAN", False, ""), ("Veil Eye Distance Fade", "BOOLEAN", False, ""),
             ("Veil Distance Range", "VECTOR", (1.0, 5.0, 0.0), ""), ("Veil Eye Distance Range", "VECTOR", (1.0, 5.0, 0.0), ""),
             ("Veil Distance Alpha", "VECTOR", (1.0, 0.5, 0.0), ""), ("Veil Eye Distance Alpha", "VECTOR", (0.6, 0.2, 0.0), ""),
             ("Veil Side Fade", "BOOLEAN", False, "_EnableCameraDirFade"), ("Veil Side Range", "VECTOR", (0.0, 0.8, 0.0), ""),
             ("Veil Side Alpha", "VECTOR", (0.25, 1.0, 0.0), ""))


def veil_values(fl):
    f = lambda k, d: float(fl.get(k, d))
    on = lambda a, b_: f(a, 0.0) > 0.5 and f(b_, 1.0) > 0.5
    return {"Veil Alpha": f("_TransparentAlpha", 1.0), "Veil Eye Alpha": f("_EyeTransAlpha", 0.6),
            "Veil Distance Fade": on("_EnableTransAlphaDistFade", "_TransparentAlphaDistanceEnable"),
            "Veil Eye Distance Fade": on("_EnableEyeTransDistFade", "_EyeTransDistanceEnable"),
            "Veil Distance Range": (f("_TransparentAlphaDistanceMin", 1.0), f("_TransparentAlphaDistanceMax", 5.0), 0.0),
            "Veil Eye Distance Range": (f("_EyeTransDistanceMin", 1.0), f("_EyeTransDistanceMax", 5.0), 0.0),
            "Veil Distance Alpha": (f("_TransparentAlphaDistanceAlphaMin", 1.0), f("_TransparentAlphaDistanceAlphaMax", 0.5), 0.0),
            "Veil Eye Distance Alpha": (f("_EyeTransDistanceAlphaMin", 0.6), f("_EyeTransDistanceAlphaMax", 0.2), 0.0),
            "Veil Side Fade": f("_EnableCameraDirFade", 0.0) > 0.5,
            "Veil Side Range": (f("_CameraDirFadeHorizontalMin", 0.0), f("_CameraDirFadeHorizontalMax", 0.8), 0.0),
            "Veil Side Alpha": (f("_CameraDirFadeAlphaMin", 0.25), f("_CameraDirFadeAlphaMax", 1.0), 0.0)}


WANIMAL_SPEC = (("Water Animal", "BOOLEAN", False, ""),
                ("Water Light Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_LightColor"),
                ("Water Dark Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_DarkColor"),
                ("Water Noise Tiling", "VECTOR", (1.0, 1.0, 0.0), "_NoiseMap"),
                ("Water Noise Offset", "VECTOR", (0.0, 0.0, 0.0), "_NoiseMap"),
                ("Water Noise Speed", "VECTOR", (0.0, 0.0, 0.0), "_Noise_Speed"),
                ("Water Main Shift", "FLOAT", 0.0, "_MainTex_NoiseScale"),
                ("Water Ripple Range", "FLOAT", 1.0, "_RippleRange"),
                ("Water Ripple Soft", "FLOAT", 1.0, "_RippleRangeSoft"),
                ("Water Ripple Tiling", "VECTOR", (1.0, 1.0, 0.0), "_RippleMap_R"),
                ("Water Ripple Offset", "VECTOR", (0.0, 0.0, 0.0), "_RippleMap_R"),
                ("Water Ripple Speed", "VECTOR", (0.0, 0.0, 0.0), "_Ripple_Speed"),
                ("Water Ripple Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_RippleColor"),
                ("Water Ripple Scale", "FLOAT", 0.0, "_RippleScale"),
                ("Water Drop Tiling", "VECTOR", (1.0, 1.0, 0.0), "_Drop"),
                ("Water Drop Offset", "VECTOR", (0.0, 0.0, 0.0), "_Drop"),
                ("Water Drop Speed", "VECTOR", (0.0, 0.0, 0.0), "_Drop_Speed"),
                ("Water Drop Scale", "FLOAT", 0.0, "_DropScale"),
                ("Water Palette Tiling", "VECTOR", (1.0, 1.0, 0.0), "_PaletteTex"),
                ("Water Palette Offset", "VECTOR", (0.0, 0.0, 0.0), "_PaletteTex"),
                ("Water Palette Speed", "VECTOR", (0.0, 0.0, 0.0), "_PaletteTex_Speed"),
                ("Water Palette Shift", "FLOAT", 0.0, "_PaletteTex_NoiseScale"),
                ("Water Palette Channel", "INT", 0, "_PaletteChannelSwitch"),
                ("Water Palette Color", "RGBA", (0.0, 0.0, 0.0, 1.0), "_PaletteColor"),
                ("Water Palette Scale", "FLOAT", 1.0, "_PaletteColor_Scale"),
                ("Water Rim Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_RimColor"),
                ("Water Rim Brightness", "FLOAT", 1.0, "_RimBirghtness"),
                ("Water Rim Scale", "FLOAT", 0.0, "_RimScale"),
                ("Water Rim Power", "FLOAT", 1.0, "_RimPower"),
                ("Water Dissolve", "FLOAT", 0.0, "_Dissovle"),
                ("Water Dissolve Tiling", "VECTOR", (1.0, 1.0, 0.0), "_DissovleTex"),
                ("Water Dissolve Offset", "VECTOR", (0.0, 0.0, 0.0), "_DissovleTex"),
                ("Water Dissolve Speed", "VECTOR", (0.0, 0.0, 0.0), "_Dissolve_Speed"),
                ("Water Dissolve Channel", "INT", 0, "_MaskTexChannelSwitch"))
WANIMAL_MAPS = (("Water Main", "RGBA"), ("Noise", "RGBA"), ("Ripple", "RGBA"), ("Drop", "RGBA"), ("Palette", "RGBA"),
                ("Palette Alpha", "FLOAT"), ("Dissolve", "RGBA"), ("Dissolve Alpha", "FLOAT"))
WANIMAL_TEX = (("_MainTex", "Main UV", [("Color", "Water Main")], False),
               ("_NoiseMap", "Noise UV", [("Color", "Noise")], True),
               ("_RippleMap_R", "Ripple UV", [("Color", "Ripple")], True),
               ("_Drop", "Drop UV", [("Color", "Drop")], True),
               ("_PaletteTex", "Palette UV", [("Color", "Palette"), ("Alpha", "Palette Alpha")], True),
               ("_DissovleTex", "Dissolve UV", [("Color", "Dissolve"), ("Alpha", "Dissolve Alpha")], True))
DSIMPLE_MAPS = (("Star", "RGBA"), ("Star 2", "RGBA"), ("Star Mask", "RGBA"), ("Glitter", "RGBA"), ("Glitter Alpha", "FLOAT"),
                ("Disturb", "RGBA"), ("Gold Wave", "RGBA"))
DSIMPLE_TEX = (("_StarTex", "Star UV", [("Color", "Star")], False),
               ("_StarTex2", "Star 2 UV", [("Color", "Star 2")], False),
               ("_StarMask", "Star Mask UV", [("Color", "Star Mask")], True),
               ("_GlitterTex", "Glitter UV", [("Color", "Glitter"), ("Alpha", "Glitter Alpha")], True),
               ("_DisturbNoiseTex", "Disturb UV", [("Color", "Disturb")], True),
               ("_GoldWaveTex", "Gold Wave UV", [("Color", "Gold Wave")], True))
MAGF_MAPS = (("Noise", "RGBA"), ("Noise Alpha", "FLOAT"), ("Mask", "RGBA"), ("Mask Alpha", "FLOAT"), ("Line Ramp", "RGBA"),
             ("Noise 2", "RGBA"), ("Noise 2 Alpha", "FLOAT"), ("Mask 2", "RGBA"), ("Mask 2 Alpha", "FLOAT"), ("Line Ramp 2", "RGBA"),
             ("Gradient Ramp", "RGBA"))
MAGF_UVS = ("Noise UV", "Mask UV", "Line Ramp UV", "Noise 2 UV", "Mask 2 UV", "Line Ramp 2 UV", "Gradient Ramp UV")
CUTMASK_SPEC = (("Cutoff Mask", "BOOLEAN", False, "_EnableMaskTex"),
                ("Cutoff Mask UV", "INT", 0, "_MaskTexUVSwitch"),
                ("Cutoff Mask Tiling", "VECTOR", (1.0, 1.0, 0.0), "_MaskTexST"),
                ("Cutoff Mask Offset", "VECTOR", (0.0, 0.0, 0.0), "_MaskTexST"),
                ("Cutoff Mask Speed U", "FLOAT", 0.0, "_MaskTex_Uspeed"),
                ("Cutoff Mask Speed V", "FLOAT", 0.0, "_MaskTex_Vspeed"),
                ("Cutoff Mask Noise", "BOOLEAN", False, "_MaskRandomNoiseToggle"),
                ("Cutoff Mask Seed", "FLOAT", 1024.0, "_MaskRandomNoiseSeed"),
                ("Cutoff Mask Noise Amount", "FLOAT", 1.0, "_MaskRandomNoiseIntensity"),
                ("Cutoff Mask Noise UV", "VECTOR", (1.0, 1.0, 0.0), "_MaskRandomNoiseUVMask"),
                ("Cutoff Mask Channel", "INT", 0, "_MaskTexChannelSwitch"),
                ("Cutoff Mask Brightness", "FLOAT", 1.0, "_MaskTexBrightness"),
                ("Cutoff Mask Add One", "BOOLEAN", False, "_MaskTexBlendModeToggle"))
CUTMASK_MAPS = (("Cutoff Mask", "RGBA"), ("Cutoff Mask Alpha", "FLOAT"))
DLERP_SPEC = (("Dissolve Lerp", "BOOLEAN", False, "_EnableDirectionDissolve"),
               ("Base One From Ramp", "BOOLEAN", False, "_BaseOneSwitchTex"),
               ("Base One UV", "INT", 0, "_BaseOneUVSwitch"),
               ("Base One Tiling", "VECTOR", (1.0, 1.0, 0.0), "_BaseOneTextureST"),
               ("Base One Offset", "VECTOR", (0.0, 0.0, 0.0), "_BaseOneTextureST"),
               ("Base One Speed U", "FLOAT", 0.0, "_BaseOneUSpeed"),
               ("Base One Speed V", "FLOAT", 0.0, "_BaseOneVSpeed"),
               ("Base One Ramp Row", "FLOAT", 0.0, "_RampID"),
               ("Lerp UV", "INT", 0, "_DirectionDissolveUVSwitch"),
               ("Lerp Tiling", "VECTOR", (1.0, 1.0, 0.0), "_DirectionDissolveTexST"),
               ("Lerp Offset", "VECTOR", (0.0, 0.0, 0.0), "_DirectionDissolveTexST"),
               ("Lerp Speed U", "FLOAT", 0.0, "_DirectionDissolveUspeed"),
               ("Lerp Speed V", "FLOAT", 0.0, "_DirectionDissolveVspeed"),
               ("Lerp Shift U", "FLOAT", 0.0, "_DirectionDissolveUoffset"),
               ("Lerp Shift V", "FLOAT", 0.0, "_DirectionDissolveVoffset"),
               ("Lerp Random U", "FLOAT", 0.0, "_DirectionDissolveURandomToggle"),
               ("Lerp Random V", "FLOAT", 0.0, "_DirectionDissolveVRandomToggle"),
               ("Lerp Swap UV", "BOOLEAN", False, "_DirectionDissolveSwapUV"),
               ("Lerp Clamp U", "FLOAT", 0.0, "_DirectionDissolveIsSingleU"),
               ("Lerp Clamp V", "FLOAT", 0.0, "_DirectionDissolveIsSingleV"),
               ("Lerp Object Noise", "BOOLEAN", False, "_DirectionDissolveRandomNoiseToggle"),
               ("Lerp Noise Seed", "FLOAT", 1024.0, "_DirectionDissolveRandomNoiseSeed"),
               ("Lerp Noise Amount", "FLOAT", 1.0, "_DirectionDissolveRandomNoiseIntensity"),
               ("Lerp Noise Mask", "VECTOR", (1.0, 1.0, 0.0), "_DirectionDissolveRandomNoiseUVMask"),
               ("Lerp Channel", "INT", 0, "_DirectionDissolveTexChannelSwitch"),
               ("Lerp Intensity", "FLOAT", 1.0, "_DirectionDissolveIntensity"),
               ("Lerp Edge Width", "FLOAT", 0.5, "_DirectionDissolveEdgeWidth"),
               ("Lerp Edge Color 1", "RGBA", (0.0, 0.0, 0.0, 1.0), "_DirectionDissolveEdgeColor1"),
               ("Lerp Edge Color 2", "RGBA", (1.0, 1.0, 1.0, 1.0), "_DirectionDissolveEdgeColor2"),
               ("Lerp Edge Color Ramp", "VECTOR", (1.0, 0.0, 0.0), "_DirectionDissolveEdgeColorRamp"),
               ("Lerp Edge Alpha Ramp", "VECTOR", (1.0, 0.0, 0.0), "_DirectionDissolveEdgeAlphaRamp"),
               ("Lerp Mask", "BOOLEAN", False, "_DirectionMaskToggle"),
               ("Lerp Mask Mode", "INT", 0, "_DirectionMaskSwitch"),
               ("Lerp Mask Bias", "FLOAT", 0.0, "_DirectionMaskIntensity"),
               ("Lerp Mask Dir", "VECTOR", (0.0, 1.0, 0.0), "_DirectionMaskDir"),
               ("Lerp Mask Ramp", "VECTOR", (1.0, 0.0, 0.0), "_DirectionMaskRamp"),
               ("Lerp Invert U", "BOOLEAN", False, "_InvestUToggle"),
               ("Lerp Invert V", "BOOLEAN", False, "_InvestVToggle"),
               ("Lerp Vertex Tint", "FLOAT", 0.0, "_TintVertexColorToggle"))
DLERP_MAPS = (("Base One", "RGBA"), ("Base One Alpha", "FLOAT"), ("Base One Ramp", "RGBA"), ("Base One Ramp Alpha", "FLOAT"),
              ("Lerp Noise", "RGBA"), ("Lerp Noise Alpha", "FLOAT"))
DEYE_STAR = (("On", "BOOLEAN", False, "_UseCharacterShining"), ("Tiling", "FLOAT", 20.0, "_ShiningTiling"),
             ("Size", "FLOAT", 0.02, "_ShiningSize"), ("Frequency", "FLOAT", 4.0, "_ShiningFrequencncy"),
             ("Density", "FLOAT", 0.1, "_ShiningDensity"), ("Intensity", "FLOAT", 1.0, "_ShiningIntensity"),
             ("Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_ShiningColor"), ("Color Blend", "FLOAT", 0.0, "_ShiningColorBlend"),
             ("Size Near", "FLOAT", 1.0, "_ShiningSizeNear"), ("Size Far", "FLOAT", 1.0, "_ShiningSizeFar"),
             ("Max Distance", "FLOAT", 1.0, "_ShiningMaxDistance"), ("Far Near", "FLOAT", 1.0, "_ShiningFarNearBlend"),
             ("Center Clamp", "BOOLEAN", False, "_UseShiningPhaseCenterClamp"),
             ("Not Use Mask", "BOOLEAN", False, "_ShiningNotUseMask"), ("Depth Scale", "FLOAT", 1.0, "_ShiningDepthScale"))
DEYE_SPEC = (("Depth Eye UV Set", "INT", 2, ""), ("Depth Eye Disc Center", "VECTOR", (0.5, 0.5, 0.0), "_UV2Center"),
             ("Depth Eye Disc Radius", "FLOAT", 0.4, "_UV2Radius"), ("Depth Eye Disc Feather", "FLOAT", 0.5, "_UV2Feather"),
             ("Depth Eye Depth Min", "FLOAT", 0.0, "_DepthMin"), ("Depth Eye Depth Max", "FLOAT", 1.0, "_DepthMax"),
             ("Depth Eye Depth Power", "FLOAT", 2.0, "_DepthPower"), ("Depth Eye Parallax Scale", "FLOAT", 0.2, "_ParallaxScale"),
             ("Depth Eye Offset On", "BOOLEAN", False, "_EnableDepthOffset"),
             ("Depth Eye Offset", "VECTOR", (0.0, 0.0, 0.0), "_DepthCenterOffset"),
             ("Depth Eye Offset Bend", "FLOAT", 0.0, ""), ("Depth Eye Iris Center", "VECTOR", (0.5, 0.5, 0.0), "_UV1IrisCenter"),
             ("Depth Eye Iris Scale", "VECTOR", (1.0, 1.0, 0.0), "_UV1IrisScale"),
             ("Depth Eye Streaks On", "BOOLEAN", False, "_Layer1Enable"),
             ("Depth Eye Streaks Intensity", "FLOAT", 1.0, "_Layer1Intensity"),
             ("Depth Eye Streaks Parallax", "FLOAT", 0.0, "_Layer1ParallaxScale"),
             ("Depth Eye Streaks Scroll", "VECTOR", (0.0, 0.0, 0.0), "_Layer1UVScroll"),
             ("Depth Eye Caustic Center", "VECTOR", (0.5, 0.5, 0.0), "_CausticCenter"),
             ("Depth Eye Caustic Intensity", "FLOAT", 0.0, "_CausticIntensity"),
             ("Depth Eye Caustic Back Min", "FLOAT", 0.0, "_CausticBackLightMin"),
             ("Depth Eye Caustic Sharpness", "FLOAT", 1.0, "_CausticDirectionSharpness"),
             ("Depth Eye Caustic Angle", "FLOAT", 1.0, "_CausticAngleResponse"),
             ("Depth Eye Caustic Light", "FLOAT", 0.0, "_CausticLightInfluence"),
             ("Depth Eye Caustic Front Back", "FLOAT", 0.5, "_CausticFrontBackTransition"),
             ("Depth Eye Caustic Offset", "VECTOR", (0.0, 0.0, 0.0), ""),
             ("Depth Eye Caustic Tint", "RGBA", (1.0, 1.0, 1.0, 1.0), "_CausticTint")) + tuple(
    ("Depth Eye Stars %d %s" % (_k, n), t, d, key + ("" if _k == 1 else "2")) for _k in (1, 2) for n, t, d, key in DEYE_STAR)
DEYE_MAPS = (("Iris", "RGBA"), ("Iris Alpha", "FLOAT"), ("Star Masks", "RGBA"), ("Streaks", "RGBA"))
YUVEYE_SPEC = (("YUV Eye", "BOOLEAN", False, "_EnableYUVEyeBlend"),
               ("Personality Blend", "FLOAT", 2.0, "_PersonalityBlend"),
               ("Chroma UV", "INT", 1, "_ChromaUVChannel"))
YUVEYE_MAPS = (("Chroma", "RGBA"), ("Chroma Alpha", "FLOAT"))
SKINTONE_SPEC = (("Skin Tone", "BOOLEAN", False, "_SkinTintColor"),
                 ("Skin Tone Face", "BOOLEAN", False, "_FaceMapTex"),
                 ("Nose Highlight", "BOOLEAN", False, "_UseNoseHighlight"),
                 ("Skin Tint Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_SkinTintColor"),
                 ("Skin Tint Second Color", "RGBA", (0.5, 0.5, 0.5, 1.0), "_SkinTintSecondColor"))
TONE_KEY = "gi_skin_tone"
TONE_PAINTED = "gi_skin_tone_painted"
_TONES = {}


def skin_tones():
    if not _TONES:
        p = os.path.join(globals().get("DATA") or "", "shared", "skin_tones", "skin_tones.json")
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as f:
                _TONES.update(json.load(f))
    return _TONES


def tone_by_id(tid):
    return next((t for t in skin_tones().get("tones", ()) if t["id"] == tid), None)


def _tone_lin(c):
    return tuple((v / 255.0) / 12.92 if v / 255.0 <= 0.04045 else ((v / 255.0 + 0.055) / 1.055) ** 2.4 for v in c[:3]) + (1.0,)


def tone_match(co):
    s, t = co.get("_SkinTintColor"), co.get("_SkinTintSecondColor")
    if not s or not t:
        return None
    a = [round(s[k] * 255) for k in "rgb"] + [round(t[k] * 255) for k in "rgb"]
    for tone in skin_tones().get("tones", ()):
        if all(abs(x - y) <= 2 for x, y in zip(a, list(tone["skin"]) + list(tone["second"]))):
            return tone["id"]
    return None


def tone_values(tone):
    sk, se, fs, cs = (_tone_lin(tone[k]) for k in ("skin", "second", "first_shadow", "cool_shadow"))
    vals = {"Skin Tint Color": sk, "Skin Tint Second Color": se}
    for k in range(1, 6):
        vals["First Shadow %d" % k] = fs
        vals["Cool Shadow %d" % k] = cs
    return vals


def tone_outline(skin, second, lerp):
    tone = [second[i] + (skin[i] - second[i]) * lerp for i in range(3)]
    y = 0.2 * (0.299 * tone[0] + 0.587 * tone[1] + 0.114 * tone[2])
    return tuple(min(1.0, max(0.0, 0.6 * v - 2.0 * y)) for v in tone) + (1.0,)


def model_tone(col, co, raw):
    if col is None:
        return None
    tid = col.get(TONE_KEY)
    if not tid:
        tid = tone_match(co) or (skin_tones().get("default") if raw else None)
        if tid:
            col[TONE_KEY] = tid
    return tone_by_id(tid) if tid else None


def mark_painted(col, mat, painted):
    mat[TONE_PAINTED] = bool(painted)
    mats = {m for o in col.all_objects if o.type == "MESH" for m in o.data.materials if m}
    if any(m.get(TONE_PAINTED) for m in mats):
        col[TONE_PAINTED] = True
    elif TONE_PAINTED in col:
        del col[TONE_PAINTED]

V2_SPEC = (("Base V2", "BOOLEAN", False, "_EnableBaseTexV2"),
               ("Base V2 UV Mode", "INT", 0, "_BaseTexUVSwitchV2"),
               ("Base V2 Tiling", "VECTOR", (1.0, 1.0, 0.0), "_BaseTexSTV2"),
               ("Base V2 Offset", "VECTOR", (0.0, 0.0, 0.0), "_BaseTexSTV2"),
               ("Base V2 Speed U", "FLOAT", 0.0, "_BaseTex_UspeedV2"),
               ("Base V2 Speed V", "FLOAT", 0.0, "_BaseTex_VspeedV2"),
               ("Base V2 Shift U", "FLOAT", 0.0, "_BaseTex_UoffsetV2"),
               ("Base V2 Shift V", "FLOAT", 0.0, "_BaseTex_VoffsetV2"),
               ("Base V2 Rand Tiling", "VECTOR", (1.0, 1.0, 0.0), "_BaseTexRandomSTV2"),
               ("Base V2 Rand Offset", "VECTOR", (0.0, 0.0, 0.0), "_BaseTexRandomSTV2"),
               ("Base V2 Rand U", "BOOLEAN", False, "_BaseTexURandomToggleV2"),
               ("Base V2 Rand V", "BOOLEAN", False, "_BaseTexVRandomToggleV2"),
               ("Base V2 Swap UV", "BOOLEAN", False, "_SwapBaseUVV2"),
               ("Base V2 Single U", "FLOAT", 0.0, "_SingleBaseUV2"),
               ("Base V2 Single V", "FLOAT", 0.0, "_SingleBaseVV2"),
               ("Base V2 Channel", "INT", 0, "_BaseTexColorChannelSwitchV2"),
               ("Base V2 Tint Scale", "FLOAT", 1.0, "_BaseTexTintScalerV2"),
               ("Base V2 Tint 1", "RGBA", (1.0, 1.0, 1.0, 1.0), "_BaseTexTintColor1V2"),
               ("Base V2 Tint 2", "RGBA", (0.0, 0.0, 0.0, 1.0), "_BaseTexTintColor2V2"),
               ("Base V2 Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_BaseColorV2"),
               ("Base V2 Back Off", "FLOAT", 0.0, "_UseBackFace_0"),
               ("Mask V2", "BOOLEAN", False, "_EnableMaskTexV2"),
               ("Mask V2 UV Mode", "INT", 0, "_MaskTexUVSwitch_V2"),
               ("Mask V2 Tiling", "VECTOR", (1.0, 1.0, 0.0), "_MaskTexST_V2"),
               ("Mask V2 Offset", "VECTOR", (0.0, 0.0, 0.0), "_MaskTexST_V2"),
               ("Mask V2 Speed U", "FLOAT", 0.0, "_MaskTex_Uspeed_V2"),
               ("Mask V2 Speed V", "FLOAT", 0.0, "_MaskTex_Vspeed_V2"),
               ("Mask V2 Swap UV", "BOOLEAN", False, "_MaskSwapUV"),
               ("Mask V2 Single U", "FLOAT", 0.0, "_MaskSingleU_V2"),
               ("Mask V2 Single V", "FLOAT", 0.0, "_MaskSingleV_V2"),
               ("Mask V2 Channel", "INT", 2, "_MaskTexChannelSwitch_V2"),
               ("Mask V2 Brightness", "FLOAT", 1.0, "_MaskTexBrightness_V2"),
               ("Mask V2 Add One", "BOOLEAN", False, "_MaskTexBlendModeToggle_V2"),
               ("Mask V2 ID1", "BOOLEAN", False, "_EnableMaskTexV2_CopyID_1"),
               ("Mask V2 ID1 UV Mode", "INT", 0, "_MaskTexUVSwitch_V2_CopyID_1"),
               ("Mask V2 ID1 Tiling", "VECTOR", (1.0, 1.0, 0.0), "_MaskTexST_V2_CopyID_1"),
               ("Mask V2 ID1 Offset", "VECTOR", (0.0, 0.0, 0.0), "_MaskTexST_V2_CopyID_1"),
               ("Mask V2 ID1 Speed U", "FLOAT", 0.0, "_MaskTex_Uspeed_V2_CopyID_1"),
               ("Mask V2 ID1 Speed V", "FLOAT", 0.0, "_MaskTex_Vspeed_V2_CopyID_1"),
               ("Mask V2 ID1 Swap UV", "BOOLEAN", False, "_MaskSwapUV_CopyID_1"),
               ("Mask V2 ID1 Single U", "FLOAT", 0.0, "_MaskSingleU_V2_CopyID_1"),
               ("Mask V2 ID1 Single V", "FLOAT", 0.0, "_MaskSingleV_V2_CopyID_1"),
               ("Mask V2 ID1 Channel", "INT", 2, "_MaskTexChannelSwitch_V2_CopyID_1"),
               ("Mask V2 ID1 Brightness", "FLOAT", 1.0, "_MaskTexBrightness_V2_CopyID_1"),
               ("Mask V2 ID1 Add One", "BOOLEAN", False, "_MaskTexBlendModeToggle_V2_CopyID_1"),
)
V2_MAPS = (("Base V2", "RGBA"), ("Base V2 Alpha", "FLOAT"), ("Mask V2", "RGBA"), ("Mask V2 Alpha", "FLOAT"),
           ("Mask V2 ID1", "RGBA"), ("Mask V2 ID1 Alpha", "FLOAT"))
V2_UVS = ("Base V2 UV", "Mask V2 UV", "Mask V2 ID1 UV")
V2_TEX = (("_BaseTexV2", "Base V2"), ("_MaskTex_V2", "Mask V2"), ("_MaskTex_V2_CopyID_1", "Mask V2 ID1"))
LFLOW_SPEC = (("Light Flow Channel", "INT", 0, "_CharacterGradientLightFlowTexChannelSwitch"),
              ("Light Flow Mask Channel", "INT", 0, "_CharacterGradientLightFlowMaskChannelSwitch"),
              ("Light Flow Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_CharacterLightFlowColor"),
              ("Light Flow Frequency", "FLOAT", 1.0, "_CharacterLightFlowFrequency"),
              ("Light Flow Speed", "FLOAT", 1.0, "_CharacterLightFlowSpeed"), ("Light Flow Width", "FLOAT", 0.5, "_CharacterLightFlowWidth"),
              ("Light Flow Edge Fade", "FLOAT", 0.1, "_CharacterLightFlowEdgeFade"))
SDFSPEC_SPEC = (("SDF Spec Vertical", "BOOLEAN", False, "_SdfSpecA_Vertical"), ("SDF Spec Flip UV", "BOOLEAN", False, "_SdfSpecA_FlipUv"),
                ("SDF Spec Invert", "BOOLEAN", False, "_SdfSpecA_InvertStrength"),
                ("SDF Spec Sharpness", "FLOAT", 10.0, "_SdfSpecA_Sharpness"), ("SDF Spec Strength", "FLOAT", 1.0, "_SdfSpecA_Strength"),
                ("SDF Spec Backlight", "FLOAT", 0.0, "_SdfSpecA_BacklightIntensity"), ("SDF Spec Split Y", "FLOAT", 0.5, "_SdfSpecA_UvSplitY"))
SDFSPEC_VEC = (("SDF Spec Base Offset", "_SdfSpecA_UvBaseOffset", "rg", (0.0, 0.0, 0.0)),
               ("SDF Spec Region A", "_SdfSpecA_RegionParams", "rb", (1.0, 1.0, 0.0)),
               ("SDF Spec Region B", "_SdfSpecA_RegionParams", "ga", (1.0, 1.0, 0.0)),
               ("SDF Spec Offset A", "_SdfSpecA_UvOffsetRegions", "rg", (0.0, 0.0, 0.0)),
               ("SDF Spec Offset B", "_SdfSpecA_UvOffsetRegions", "ba", (0.0, 0.0, 0.0)))
MASKRAMP_SPEC = (("Mask Ramp UV", "INT", 0, "_MetatronMaskUV"), ("Mask Ramp Channel", "INT", 0, "_MetatronMaskChannel"),
                 ("Mask Ramp Min", "FLOAT", 0.0, "_MetatronMaskRampMin"), ("Mask Ramp Max", "FLOAT", 1.0, "_MetatronMaskRampMax"),
                 ("Mask Ramp Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_MetatronMaskRampColor"),
                 ("Mask Ramp Solid Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_MetatronMaskRampSolidColor"),
                 ("Bone Parallax Height", "FLOAT", 0.1, "_MetatronMaskParallaxHeight"),
                 ("Bone Parallax Scale", "VECTOR", (1.0, 1.0, 0.0), "_MetatronMaskParallax_ST"),
                 ("Bone Parallax Offset", "VECTOR", (0.0, 0.0, 0.0), "_MetatronMaskParallax_ST"),
                 ("Bone Height Gamma", "FLOAT", 1.0, "_ParallaxTexGamma"), ("Bone Height Offset", "FLOAT", 0.0, "_ParallaxTexOffset"),
                 ("Bone Strip Clip", "FLOAT", 0.0, "_BoneStripUVClip"), ("Bone Strip Bend", "FLOAT", 0.0, "_BoneStripNormalBend"),
                 ("Bone Strip Rotate Speed", "FLOAT", 0.0, "_BoneStripNormalRotateSpeed"),
                 ("Bone Strip Color 1", "RGBA", (0.0, 0.0, 0.0, 1.0), "_BoneStripUVColor1"),
                 ("Bone Strip Color 2", "RGBA", (1.0, 1.0, 1.0, 1.0), "_BoneStripUVColor2"),
                 ("Bone Strip Alpha", "FLOAT", 1.0, "_BoneStripUVAlpha"), ("Bone Strip Shininess", "FLOAT", 10.0, "_Shininess"),
                 ("Bone Lines", "BOOLEAN", False, "_BonePlaneRandomLinesEnable"),
                 ("Bone Line Count", "FLOAT", 4.0, "_BonePlaneRandomLineCount"), ("Bone Line Seed", "FLOAT", 0.0, "_BonePlaneRandomLineSeed"),
                 ("Bone Line Width", "FLOAT", 0.02, "_BonePlaneRandomLineWidth"),
                 ("Bone Line Softness", "FLOAT", 0.01, "_BonePlaneRandomLineSoftness"),
                 ("Bone Line Alpha", "FLOAT", 1.0, "_BonePlaneRandomLineAlpha"),
                 ("Bone Line Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_BonePlaneRandomLineColor"))
MASKRAMP_MAPS = (("Mask", "RGBA"), ("Mask Alpha", "FLOAT"), ("Height", "RGBA"), ("Height Alpha", "FLOAT"))
W4 = (1.0, 1.0, 1.0, 1.0)
MERMAID_SPEC = (("Mermaid PBR", "BOOLEAN", False, "_EnablePBRLighting"), ("Mermaid Metallic", "FLOAT", 0.0, "_Metallic"),
                ("Mermaid Roughness", "FLOAT", 0.5, "_Roughness"), ("Mermaid F0", "FLOAT", 0.04, "_F0"),
                ("Mermaid Spec Color", "RGBA", W4, "_SpecCol"),
                ("Mermaid Cube", "BOOLEAN", False, "_EnableCubeMap"), ("Mermaid Cube Brightness", "FLOAT", 1.0, "_CubeMapBrightness"),
                ("Mermaid Cube Inverse", "BOOLEAN", False, "_CubeMapDirInverseToggle"),
                ("Mermaid Reflect Channel", "INT", 0, "_ReflectChannelSwitch"),
                ("Mermaid Reflect Hue Tint", "BOOLEAN", False, "_ReflectUseHueTint"),
                ("Mermaid Reflect Hue", "FLOAT", 0.0, "_ReflectTargetHue"), ("Mermaid Reflect Sat", "FLOAT", 0.0, "_ReflectTargetSat"),
                ("Mermaid IOR", "FLOAT", 1.5, "_RefractionIOR"), ("Mermaid Refract Intensity", "FLOAT", 1.0, "_RefractionCubeMapIntensity"),
                ("Mermaid Refract Inverse", "BOOLEAN", False, "_RefractionDirInverseToggle"),
                ("Mermaid Refract Channel", "INT", 0, "_RefractionChannelSwitch"),
                ("Mermaid Refract Hue Tint", "BOOLEAN", False, "_RefractionUseHueTint"),
                ("Mermaid Refract Hue", "FLOAT", 0.0, "_RefractionTargetHue"), ("Mermaid Refract Sat", "FLOAT", 0.0, "_RefractionTargetSat"),
                ("Mermaid MatCap", "BOOLEAN", False, "_EnableMatCap"), ("Mermaid MatCap Size", "FLOAT", 1.0, "_MatCapSize"),
                ("Mermaid MatCap Intensity", "FLOAT", 1.0, "_MatCapIntensity"), ("Mermaid MatCap Hue", "FLOAT", 0.0, "_MatCapHueShift"),
                ("Mermaid Face To Cam", "BOOLEAN", False, "_FaceToCamToggle"),
                ("Mermaid Fresnel", "BOOLEAN", False, "_EnableFresnel"), ("Mermaid Fresnel Power", "FLOAT", 5.0, "_FresnelPower"),
                ("Mermaid Fresnel Scale", "FLOAT", 1.0, "_FresnelScale"), ("Mermaid Fresnel Invert", "BOOLEAN", False, "_FresnelInvert"),
                ("Mermaid Fresnel Additive", "BOOLEAN", False, "_FresnelColorAdditive"),
                ("Mermaid Fresnel Color", "RGBA", W4, "_FresnelColor"),
                ("Mermaid Use Input", "INT", 0, "_UseInput"), ("Mermaid Alpha", "FLOAT", 1.0, "_Alpha"),
                ("Mermaid Blend Mode", "INT", 0, "_BlendMode"),
                ("Mermaid Bubbles", "BOOLEAN", False, "_EnableMermaidBubbles"),
                ("Bubbles Bypass", "BOOLEAN", False, "_BubblesBypassBlend"),
                ("Gel Color", "RGBA", (0.4, 0.8, 1.0, 1.0), "_GelPlaneColor"), ("Gel Strength", "FLOAT", 1.0, "_GelPlaneStrength"),
                ("Gel Strip Width", "FLOAT", 0.2, "_GelStripWidth"),
                ("Gel Tex Scale", "VECTOR", (1.0, 1.0, 0.0), "_GelPlaneTex"), ("Gel Tex Offset", "VECTOR", (0.0, 0.0, 0.0), "_GelPlaneTex"),
                ("Gel Surface Fade", "FLOAT", 0.05, "_GelSurfaceFade"), ("Gel End Fade", "FLOAT", 0.05, "_GelEndFade"),
                ("Gel Fresnel Fade", "FLOAT", 0.3, "_GelFresnelFade"), ("Gel Pitch Fade", "FLOAT", 0.3, "_GelPitchFadeStart"),
                ("Gel Flow Speed", "FLOAT", 0.1, "_GelFlowSpeed"), ("Gel Flow Delta", "FLOAT", 0.0, "_GelFlowSpeedDelta"),
                ("Gel Distortion", "FLOAT", 0.0, "_GelNormalDistortion"), ("Gel Jitter", "FLOAT", 0.0, "_GelBubbleJitter"),
                ("Gel Layer Offset", "FLOAT", 0.0, "_GelLayerOffset"),
                ("Gel Layer UV Offset", "VECTOR", (0.0, 0.0, 0.0), "_GelLayerUVOffset"))
MERMAID_MAPS = (("Cube", "RGBA"), ("Refract", "RGBA"), ("MatCap", "RGBA"), ("MatCap Alpha", "FLOAT"))
GEL_MAPS = (("Gel", "RGBA"),)
GEL_POINTS = 6


def _cdis_layer(pre, suf, ramp=True):
    k = "_CharacterDirectionDissolve"
    out = (("UV", "INT", 0, k + "UVSwitch" + suf), ("Scale", "VECTOR", (1.0, 1.0, 0.0), k + "TexST" + suf),
           ("Offset", "VECTOR", (0.0, 0.0, 0.0), k + "TexST" + suf), ("Channel", "INT", 0, k + "TexChannelSwitch" + suf),
           ("Speed U", "FLOAT", 0.0, k + "Tex_Uspeed" + suf), ("Speed V", "FLOAT", 0.0, k + "Tex_Vspeed" + suf),
           ("Noise", "FLOAT", 0.0, "_NoiseIntensityOnCharacterDirectionDissolve" + suf), ("Value", "FLOAT", 0.0, k + "Val" + suf),
           ("Mode", "INT", 0, k + "Mode" + suf), ("Dir", "RGBA", (0.0, 1.0, 0.0, 0.0), k + "Dir" + suf),
           ("Weight", "FLOAT", 0.0, k + "TexWeight" + suf), ("Edge Color", "RGBA", W4, k + "EdgeColor" + suf),
           ("Edge Alpha", "FLOAT", 1.0, k + "EdgeColor" + suf + ".a"),
           ("Edge Width", "FLOAT", 0.1, k + "EdgeColorWidth" + suf), ("Edge Fade", "FLOAT", 0.1, k + "EdgeColorFade" + suf))
    if ramp:
        out += (("Edge Ramp", "BOOLEAN", False, k + "EdgeRampToggle"),)
    return tuple((pre + n, t, d, key) for n, t, d, key in out)


CDIS_LAYERS = (("Char Dissolve ", "Char Dissolve", ""), ("Char Dissolve 2 ", "Char Dissolve 2", "_CopyID_1"))
CDIS_SPEC = ((("Char Dissolve", "BOOLEAN", False, "_EnableCharacterDirectionDissolve"),
              ("Char Dissolve 2", "BOOLEAN", False, "_EnableCharacterDirectionDissolve_CopyID_1"))
             + _cdis_layer("Char Dissolve ", "") + _cdis_layer("Char Dissolve 2 ", "_CopyID_1", False)
             + (("Dissolve Noise", "BOOLEAN", False, "_EnableNoiseTex"), ("Dissolve Noise UV", "INT", 0, "_NoiseTexUVSwitch"),
                ("Dissolve Noise Scale", "VECTOR", (1.0, 1.0, 0.0), "_NoiseTexST"),
                ("Dissolve Noise Offset", "VECTOR", (0.0, 0.0, 0.0), "_NoiseTexST"),
                ("Dissolve Noise Speed U", "FLOAT", 0.0, "_NoiseTex_Uspeed"), ("Dissolve Noise Speed V", "FLOAT", 0.0, "_NoiseTex_Vspeed"),
                ("Dissolve Noise Channel", "INT", 0, "_NoiseTexChannelSwitch"),
                ("Dissolve Noise Brightness", "FLOAT", 1.0, "_Noise_Brightness"), ("Dissolve Noise Bias", "FLOAT", 0.0, "_Noise_Offset"),
                ("Dissolve Noise Random", "FLOAT", 0.0, "_NoiseTexUVRandomToggle"),
                ("Dissolve Noise Random Scale", "VECTOR", (1.0, 1.0, 0.0), "_NoiseTexUVRandomST"),
                ("Dissolve Noise Random Offset", "VECTOR", (0.0, 0.0, 0.0), "_NoiseTexUVRandomST"),
                ("Dissolve Noise Mask", "BOOLEAN", False, "_NoiseMaskToggle"),
                ("Dissolve Mask Channel", "INT", 0, "_NoiseTexMaskChannelSwitch"),
                ("Dissolve Mask Scale", "VECTOR", (1.0, 1.0, 0.0), "_NoiseTexMaskST"),
                ("Dissolve Mask Offset", "VECTOR", (0.0, 0.0, 0.0), "_NoiseTexMaskST"),
                ("Dissolve Mask Brightness", "FLOAT", 1.0, "_NoiseMask_Brightness"), ("Dissolve Mask Bias", "FLOAT", 0.0, "_NoiseMask_Offset")))
NYX = "_NyxStateOutline"
NIGHTSOUL_COLOR = (("Nightsoul Color Scale", "FLOAT", 1.0, NYX + "ColorScale"),
                   ("Nightsoul Noise Scale", "VECTOR", (1.0, 1.0, 0.0), NYX + "ColorNoiseScale"),
                   ("Nightsoul Noise Speed", "VECTOR", (0.0, 0.0, 0.0), NYX + "ColorNoiseAnim"),
                   ("Nightsoul Noise Speed 2", "VECTOR", (0.0, 0.0, 0.0), NYX + "ColorNoiseAnim.ba"),
                   ("Nightsoul Turbulence", "FLOAT", 0.0, NYX + "ColorNoiseTurbulence"))
NIGHTSOUL_SPEC = NIGHTSOUL_COLOR + (("Nightsoul Body Color", "RGBA", W4, NYX + "ColorOnBodyMultiplier"),
                                    ("Nightsoul Body Opacity", "FLOAT", 0.0, NYX + "ColorOnBodyOpacity"),
                                    ("Nightsoul Mask Channel", "INT", 0, "_TempNyxStatePaintMaskChannel"))
NIGHTSOUL_SHELL = NIGHTSOUL_COLOR + (("Nightsoul Width", "FLOAT", 1.0, NYX + "WidthScale"),
                                     ("Nightsoul Width Range", "VECTOR", (1.0, 1.0, 0.0), NYX + "WidthScaleRange"),
                                     ("Nightsoul Width Lerp", "BOOLEAN", False, "_NyxStateEnableOutlineWidthScaleHeightLerp"),
                                     ("Nightsoul Width Height", "VECTOR", (0.0, 0.0, 0.0), NYX + "WidthScaleLerpHeightRange.ba"),
                                     ("Nightsoul Wobble Scale", "VECTOR", (1.0, 1.0, 0.0), NYX + "VertAnimNoiseScale"),
                                     ("Nightsoul Wobble Speed", "VECTOR", (0.0, 0.0, 0.0), NYX + "VertAnimNoiseAnim"),
                                     ("Nightsoul Wobble", "FLOAT", 0.0, NYX + "VertAnimScale"),
                                     ("Nightsoul Wobble Lerp", "BOOLEAN", False, "_NyxStateEnableOutlineVertAnimScaleHeightLerp"),
                                     ("Nightsoul Wobble Range", "VECTOR", (1.0, 1.0, 0.0), NYX + "VertAnimScaleRange"),
                                     ("Nightsoul Wobble Height", "VECTOR", (0.0, 0.0, 0.0), NYX + "VertAnimScaleLerpHeightRange.ba"))
NIGHTSOUL_NOISE = (("Noise", "RGBA"),)
NIGHTSOUL_RAMP = (("Ramp", "RGBA"), ("Ramp Day", "RGBA"))
NIGHTSOUL_MASK = (("Mask", "RGBA"), ("Mask Alpha", "FLOAT"))
NOISEFLOW_SPEC = (("Noise Flow Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_NoiseflowColor"),
                  ("Noise Flow Intensity", "FLOAT", 0.0, "_NoiseflowIntensity"),
                  ("Noise Flow Channel", "INT", 0, "_NoiseSwitch"),
                  ("Noise Flow Scale", "VECTOR", (1.0, 1.0, 0.0), "_NoiseflowTexST"),
                  ("Noise Flow Offset", "VECTOR", (0.0, 0.0, 0.0), "_NoiseflowTexST"),
                  ("Noise Flow Speed", "VECTOR", (0.0, 0.0, 0.0), ""),
                  ("Noise Flow Warp Channel", "INT", 0, "_WarpUVSwitch"),
                  ("Noise Flow Warp Intensity", "FLOAT", 0.0, "_FlowWarpIntensity"),
                  ("Noise Flow Warp Scale", "VECTOR", (1.0, 1.0, 0.0), "_FlowWarpTexST"),
                  ("Noise Flow Warp Offset", "VECTOR", (0.0, 0.0, 0.0), "_FlowWarpTexST"),
                  ("Noise Flow Warp Speed", "VECTOR", (0.0, 0.0, 0.0), ""),
                  ("Noise Flow Distance", "FLOAT", 0.0, "_DistanceUV"),
                  ("Noise Flow Distance Range", "FLOAT", 1.0, "_DistanceRange"),
                  ("Noise Flow Near UV", "FLOAT", 1.0, "_NearUV"),
                  ("Noise Flow Far UV", "FLOAT", 1.0, "_FarUV"))
NOISEFLOW_MAPS = (("Noise", "RGBA"), ("Warp", "RGBA"))
STATUS_FROZEN_MAPS = (("Normal", "RGBA"), ("Bump", "RGBA"), ("Ice", "RGBA"), ("Cube", "RGBA"))
STATUS_FROZEN_TEX = (("Eff_IceTilling_Normal", "Normal UV", "Normal"), ("Eff_Water_Ice_Noise", "Bump UV", "Bump"),
                     ("Eff_IceTilling_01", "Ice UV", "Ice"))
STATUS_FROZEN_CUBE = "Eff_Status_Frozen_Cube"
STATUS_OUTLINE_SOCKS = (("Status Outline", "BOOLEAN", False), ("Status Outline Color", "RGBA", (0.0, 0.0, 0.0, 1.0)),
                        ("Status Outline Intensity", "FLOAT", 1.0), ("Status Outline Hide", "FLOAT", 2.0))
OUTLINE_STAGES = (("face map", "Face Map"), ("hit", "Hit"), ("emission", "Emission"), ("mask ids", "Mask IDs"),
                  ("death", "Death"), ("mag force", "Mag Force"), ("status", "Status"), ("hand", "Hand Effect"),
                  ("ramp", "Gradient Ramp"), ("cutoff mask", "Cutoff Mask"), ("status dissolve", "Weapon Dissolve"))
STATUS_OUTLINE = {"frozen": ((0.628027678, 0.816779196, 0.889705896, 1.0), 0.9, 0.2),
                  "petrified": ((0.0181779228, 0.0181779228, 0.0181779228, 1.0), 1.0, 2.0)}
STATUS_PETRIFIED_MAPS = (("Rock", "RGBA"),)
STATUS_PETRIFIED_TEX = "Avatar_Tex_Petrified_RockDetail"
CDIS_NOISE_MAPS = (("Noise", "RGBA"), ("Noise Alpha", "FLOAT"), ("Mask", "RGBA"), ("Mask Alpha", "FLOAT"))
CDIS_MAPS = (("Dissolve", "RGBA"), ("Dissolve Alpha", "FLOAT"), ("Dissolve 2", "RGBA"), ("Dissolve 2 Alpha", "FLOAT"))
CDIS_RAMP_MAPS = (("Ramp", "RGBA"), ("Ramp 2", "RGBA"))
HAND_MAPS = tuple(x for k in range(1, 6) for x in (("Tex %d" % k, "RGBA"), ("Tex %d Alpha" % k, "FLOAT"))) + (("Mask", "RGBA"),)
TWINKLE_MAPS = (("Star", "RGBA"), ("Star Alpha", "FLOAT"), ("Noise", "RGBA"), ("Noise Alpha", "FLOAT"))
IRI_MAPS = (("Mask", "RGBA"), ("Mask Alpha", "FLOAT"), ("FX", "RGBA"), ("Noise", "RGBA"), ("Noise Alpha", "FLOAT"), ("Matcap", "RGBA"))
LEGACY_GROUP = "GI Character"
FAMILY_STAGES = (("GI Avatar", ()), ("GI Monster", ()), ("GI Equip", ()))
KIND_BASE = {"character": "GI Avatar", "npc": "GI Avatar", "monster": "GI Monster", "weapon": "GI Equip"}
LEGACY_FAMILIES = ("GI Monster Slime", "GI Monster Palette", "GI Monster Abyss", "GI Monster Necalevia", "GI Monster Devourer",
                   "GI Monster Eldritch", "GI Monster Crystal", "GI Monster Frozen", "GI Monster Granite", "GI Monster Mecha",
                   "GI Monster Stages", "GI Monster Color Blend", "GI Monster Lava", "GI Monster Cloak", "GI Monster Star",
                   "GI Avatar Shining")
FAMILIES = tuple(n for n, s in FAMILY_STAGES)
FAMILY_STAGE_MAP = dict(FAMILY_STAGES)
EFFECT_DETECT = (
    ("data stripe", "Stripes", lambda fl, co, tx: fl.get("_EnableDataStripe", 0) > 0.5 or fl.get("_EnableDataStripe_CopyID_1", 0) > 0.5),
    ("iridescence", "Iridescence", lambda fl, co, tx: (fl.get("_StripeIriFXEnable", 0) > 0.5 or fl.get("_StripeIriViewEnable", 0) > 0.5)
     and ("_StripeIriFXTex" in tx or "_StripeIriMatCapTex" in tx)),
    ("parallax v2", "Universe", lambda fl, co, tx: fl.get("_EnableParallaxV2", 0) > 0.5 and "_ParallaxV2Tex" in tx),
    ("metatron decal", "Decal", lambda fl, co, tx: fl.get("_EnableMetatronDecal", 0) > 0.5 and (
        "_MetatronDecalTex" in tx or ("_MetatronDecalGradientRange" in co and "_LightMapTex" in tx))),
    ("star twinkle", "Twinkle", lambda fl, co, tx: fl.get("_EnableStarTwinkle", 0) > 0.5 and "_StarTwinkleTex" in tx),
    ("shell fur", "Shell Fur", lambda fl, co, tx: fl.get("_EnableShell", 0) > 0.5 and "_ShellHeight" in tx and "_ShellMask" in tx),
    ("star cloth", "Star Cloth", lambda fl, co, tx: fl.get("_EnableCharacterSkirkStar", 0) > 0.5),
    ("sparkle", "Sparkle", lambda fl, co, tx: not depth_eye(fl) and fl.get("_UseCharacterShining", 0) > 0.5 and fl.get("_ShiningDensity", 0) > 0
     and fl.get("_ShiningTiling", 0) > 0),
    ("light flow", "Light Flow", lambda fl, co, tx: "_CharacterGradientLightFlowTex" in tx and "_EnableCharacterGradientLightFlow" in fl),
    ("mask ramp", "Mask Ramp", lambda fl, co, tx: fl.get("_EnableMetatronMaskRamp", 0) > 0.5 and "_MetatronMaskTex" in tx),
    ("sdf spec", "SDF Spec", lambda fl, co, tx: fl.get("_EnableSdfSpecA", 0) > 0.5 and "_FaceSdfMap" in tx),
    ("nightsoul", "Nightsoul", lambda fl, co, tx: "_NyxStateOutlineColorRamp" in tx and "_NyxStateOutlineNoise" in tx),
    ("noise flow", "Noise Flow", lambda fl, co, tx: fl.get("_EnableCharacterNoiseFlowUv", 0) > 0.5 and "_NoiseflowTex" in tx),
    ("fake point", "Fake Point", lambda fl, co, tx: fl.get("_UseFakePoint", 0) > 0.5 and "_FakePointNoiseTex" in tx),
    ("uber hand", "Hand Effect", lambda fl, co, tx: fl.get("_EnableHandEffect", 0) > 0.5 and "_HandEffectMainTex" in tx),
    ("weapon lamp", "Lamp", lambda fl, co, tx: fl.get("_EnableCharacterEmissionTwoColor", 0) > 0.5 or fl.get("_EnableCharacterFireLight", 0) > 0.5),
    ("char dissolve", "Dissolve", lambda fl, co, tx: "_CharacterDirectionDissolveTex" in tx and (
        fl.get("_EnableCharacterDirectionDissolve", 0) > 0.5 or fl.get("_EnableCharacterDirectionDissolve_CopyID_1", 0) > 0.5)),
    ("mermaid", "Mermaid", lambda fl, co, tx: "_GelSegmentCount" in fl and fl.get("_Alpha", 0) > 0 and any(
        fl.get(k, 0) > 0.5 for k in ("_EnableCubeMap", "_EnableMatCap", "_EnableFresnel", "_EnablePBRLighting", "_EnableMermaidBubbles"))),
)
SLIME_SHADERS = ("/Slime_Fire", "/Slime_Electric", "/Slime_Ice", "/Monster_Water_Silme", "/Monster_Electric_Silme",
                 "/Monster_Ice_Silme")
GRANITE_SHADERS = ("/Character_Uber_MonsterGranite", "/Character_Uber_MonsterGraniteSimple", "/Character_Uber_SimpleGranite")
NBR_SHADERS = ("/Character_SRP_Crystal", "/Character_Uber_NbrBase", "/Character_Uber_FresnelParallax",
               "/Character_Uber_Monster_Watcher_Normal")
STAGES_SHADERS = ("/Character_Uber_FresnelParallax", "/Character_Uber_Monster_Watcher_Normal")
CLIP_SHADERS = ("/Character_Uber_NbrBase", "/Character_Uber_MonsterGranite",
                "/Character_Uber_MonsterGraniteSimple")
DEATH_SHADERS = ("/MonsterDeath", "/Effect_MonsterDie", "/Character_Uber_MosterDitherAlpha", "/Character_Uber_SimpleGranite")


SHINING_LAYER_SUFFIX = ("_V2", "_V2_CopyID_1", "_V2_CopyID_2", "_V2_CopyID_3")
SHINING_LAYER_KEYWORD = ("ENABLE_CHARACTER_SHINING_V2_ON", "ENABLE_CHARACTER_SHINING_V2_ON_COPYID_1",
                         "ENABLE_CHARACTER_SHINING_V2_ON_COPYID_2", "ENABLE_CHARACTER_SHINING_V2_ON_COPYID_3")
CRYSTAL_KEYS = (("ENABLE_CRYSTAL_REFRACTION_ON", "_EnableRefraction"), ("ENABLE_FAKEDIAMONDINTERNAL_LIGHT_ON", "_EnableFakeDiamondInternalLight"),
                ("ENABLE_CRYSTAL_CUBEMAP_ON", "_EnableCubeMap"), ("ENABLE_CRYSTAL_MATCAP_ON", "_EnableMatCap"),
               ("ENABLE_CRYSTAL_PARALLAX_ON", "_EnableParallax"))
CRYSTAL_BLOCK = {"_EnableCubeMap", "_EnableMatCap", "_EnableBaseOne", "_CrystalMaskCH"}
UBERCRYSTAL_MAPS = (("Facet", "RGBA"), ("MatCap", "RGBA"), ("MatCap Alpha", "FLOAT"), ("Cube", "RGBA"),
                    ("Parallax", "RGBA"), ("Parallax Mask", "FLOAT"), ("Parallax Flow", "RGBA"), ("Parallax Flow Alpha", "FLOAT"))
UBERCRYSTAL_UVS = ("Facet UV", "MatCap UV", "Cube Dir", "Parallax UV", "Parallax Mask UV", "Parallax Flow UV")
_KW = [set()]


def mat_keywords(js):
    j = normalize(js)
    kw = j.get("m_ShaderKeywords") or j.get("m_ValidKeywords") or ""
    if isinstance(kw, str):
        return set(kw.split())
    return set(str(k) for k in kw)


def _kon(k, f, fl):
    return (k in _KW[0]) if _KW[0] else fl.get(f, 0) > 0.5


def _sh(s, sufs):
    return s.endswith(sufs if isinstance(sufs, tuple) else (sufs,))


def metal_on(s, fl):
    d = _declared(s)
    return _on(fl, "_MetalMaterial") or (bool(d) and "_MTMap" in d and "_MetalMaterial" not in d)


def clip_family(s, fl=None, co=None):
    ps = _shader_props().get(s.replace(" (inferred)", ""))
    if ps:
        return "_ScanLineColorR" in ps and "_Shield" in ps
    return bool(fl is not None and co is not None and "_ScanLineColorR" in co and "_Shield" in fl)


def pulse_ready(fl):
    if fl.get("_EmissionPulsingToggle", 0) > 0.5:
        return True
    return ("_EmissionPulsingToggle" in fl and abs(fl.get("_PulsingFrequence", 0.0)) > 1e-4
            and abs(fl.get("_PulsingIntensity_Max", 1.0) - fl.get("_PulsingIntensity_Min", 1.0)) > 1e-4
            and abs(fl.get("_MainTexAlphaUse", 0.0) - 2.0) < 0.1)


def _bump(fl, tx):
    return fl.get("_UseBumpMap", 0) > 0.5 and "_BumpMap" in tx


def flat_bump(fl, tx, kw=None):
    kw = _KW[0] if kw is None else kw
    return _bump(fl, tx) and "BUMP_TEXTURELINE_MAP" in kw and fl.get("_DummyFixedForNormal", 1.0) < 0.5


def nbr_on(fl, kw=None):
    kw = _KW[0] if kw is None else kw
    return ("ENABLE_CHARACTER_NBRBASE_ON" in kw) if kw else fl.get("_UseCharacterNbrBase", 0) > 0.5


def eramp_on(fl, kw=None):
    kw = _KW[0] if kw is None else kw
    if kw:
        return bool({"ENABLE_CHARACTER_EMISSION_RAMP_ON", "ENABLE_CHARACTER_EMISSION_RAMP_WITH_MAIN_TEX_ON"} & set(kw))
    return fl.get("_EnableCharacterEmissionRamp", 0) > 0.5 or fl.get("_EnableCharacterEmissionRampWithMainTex", 0) > 0.5


SHADER_DETECT = (
    ("slime", "Slime", lambda r, m, s, fl, co, tx: _sh(s, SLIME_SHADERS)),
    ("palette", "Palette", lambda r, m, s, fl, co, tx: "_PalletteTex" in tx or _sh(s, "/Furina_VerAnim")),
    ("abyss", "Abyss", lambda r, m, s, fl, co, tx: _sh(s, ("/Monster_Abyss", "/Monster_TheAbyssXiuhcoatl", "/Character_Uber_Abyss"))),
    ("necalevia", "Necalevia", lambda r, m, s, fl, co, tx: _sh(s, "/Monster_Necalevia")),
    ("devourer", "Devourer", lambda r, m, s, fl, co, tx: _sh(s, "/Monster_Devourer")),
    ("eldritch", "Eldritch", lambda r, m, s, fl, co, tx: _sh(s, "/Monster_Eldritch_Tentacle")),
    ("crystal", "Crystal", lambda r, m, s, fl, co, tx: _sh(s, "/Character_SRP_Crystal")),
    ("frozen", "Ice Cover", lambda r, m, s, fl, co, tx: _sh(s, "/Character_SRP_Frozen")),
    ("granite", "Granite", lambda r, m, s, fl, co, tx: _sh(s, GRANITE_SHADERS)),
    ("nbr", "Nbr", lambda r, m, s, fl, co, tx: _sh(s, NBR_SHADERS) or magforce_family(s) or (nbr_on(fl) and "_LightMapTex" in tx)),
    ("emission ramp", "Emission Ramp", lambda r, m, s, fl, co, tx: ((_sh(s, "/Character_Uber_NbrBase") or magforce_family(s))
     and (fl.get("_EnableCharacterEmissionRamp", 0) > 0.5 or fl.get("_EnableCharacterEmissionRampWithMainTex", 0) > 0.5))
     or (eramp_on(fl) and ("_CharacterEmissionRamp" in tx or "_CharacterEmissionRampWithMainTex" in tx))),
    ("mag force", "Mag Force", lambda r, m, s, fl, co, tx: magforce_family(s)
     and (_on(fl, "_EnableCharacterMagForce") or _on(fl, "_EnableCharacterMagForce_CopyID_1"))),
    ("effect", "Effect", lambda r, m, s, fl, co, tx: _sh(s, STAGES_SHADERS + ("/Character_SRP_MosterSlime",))),
    ("effect", "Effect", lambda r, m, s, fl, co, tx: effect_blend_family(s)
     and (_kon("ENABLE_EFFECT_BLEND_ON", "_EnableEffectBlend", fl) or _kon("ENABLE_FRESNEL_ON", "_EnableFresnel", fl))),
    ("effect", "Effect", lambda r, m, s, fl, co, tx: fresnel_only_family(s) and not _sh(s, STAGES_SHADERS)
     and _kon("ENABLE_FRESNEL_ON", "_EnableFresnel", fl)),
    ("starflow", "Starflow", lambda r, m, s, fl, co, tx: _sh(s, STAGES_SHADERS)
     or (_kon("ENABLE_STARFLOW_ON", "_EnableStarflow", fl) and "_StarflowTex" in tx)),
    ("color blend uv2", "Color Blend", lambda r, m, s, fl, co, tx: _sh(s, "/ColorBlend_UV2")),
    ("lava", "Lava", lambda r, m, s, fl, co, tx: _sh(s, "miHoYo/Character/Monster_Lava_Liquid")),
    ("cloak", "Cloak", lambda r, m, s, fl, co, tx: _sh(s, "/Monster_Asmoday_Cloak")),
    ("skirk", "Skirk Star", lambda r, m, s, fl, co, tx: _sh(s, "/Character_SRP_MosterSlime")),
    ("clip bump", "Clip", lambda r, m, s, fl, co, tx: (_bump(fl, tx) and (_sh(s, CLIP_SHADERS) or clip_family(s, fl, co) or magforce_family(s))) or flat_bump(fl, tx)),
    ("texture line", "Texture Line", lambda r, m, s, fl, co, tx: _bump(fl, tx) and clip_family(s, fl, co)),
    ("death", "Death Fade", lambda r, m, s, fl, co, tx: _sh(s, DEATH_SHADERS) or (_sh(s, "/AvatarDeath") and "_DissolveNoise" in tx)
     or "_ShaderLerpCharAvatarDie_DissolveNoise" in tx),
    ("stockings", "Stockings", lambda r, m, s, fl, co, tx: fl.get("_UseCharacterStockings", 0) > 0.5
     and (not _KW[0] or "ENABLE_CHARACTER_STOCKINGS_ON" in _KW[0])),
    ("shining", "Shining", lambda r, m, s, fl, co, tx: "_ShiningTiling_ID1" in _declared(s)
     and any(_kon(k, "_UseCharacterShining" + x, fl) for k, x in zip(SHINING_LAYER_KEYWORD, SHINING_LAYER_SUFFIX))),
)
WEAPON_DETECT = (
    ("music", "Music", lambda r, m, s, fl, co, tx: all(k in tx for k in ("_MusicMaskTex", "_MusicNoiseTex", "_MainTex", "_LightMapTex"))),
    ("weapon fire", "Fire", lambda r, m, s, fl, co, tx: ("_BaseMaskTex" in tx and "_DetailNoiseTex" in tx or _sh(s, "/Fire_Weapon"))
     and fl.get("_EffIntensity", 1.0) != 0.0),
    ("weapon star", "Stars", lambda r, m, s, fl, co, tx: "_StarMap" in tx and fl.get("_StarScale", 1.0) != 0.0),
    ("weapon mosaic", "Mosaic", lambda r, m, s, fl, co, tx: "_MosaicEffectTex" in tx
     and (fl.get("_LineScale", 0.0) != 0.0 or fl.get("_MosaicScale", 0.0) != 0.0)),
    ("weapon parallax", "Parallax", lambda r, m, s, fl, co, tx: "_ParallaxMaskTex" in tx and "_MainTex" in tx),
)


STATUS_EFFECTS = (("frozen", "status frozen", "Frozen"), ("petrified", "status petrified", "Petrified"), ("death", "death", "Death"),
                  ("dissolve", "status dissolve", "Weapon Dissolve"))
STATUS_DISSOLVE_MAPS = (("Dissolve", "RGBA"), ("Pattern", "RGBA"))
STATUS_DISSOLVE_TEX = (("Eff_WeaponsTotem_Dissolve_00", "Dissolve UV", "Dissolve", "Closest", "EXTEND"),
                       ("Eff_WeaponsTotem_Grain_00", "Pattern UV", "Pattern", "Linear", "REPEAT"))
STATUS_DISSOLVE = {"Status Dissolve": True, "Status Dissolve Color": (3.1392, 2.6938, 0.3866, 1.0)}
STATUS_DEATH = {"Death Dissolve": True, "Death Mode": 0, "Death Dissolve Value": 1.0, "Death Live": True, "Death Edge Width": 1.1,
                "Death Edge Color": (0.0, 0.300544, 1.0, 1.0), "Death Edge Scaler": 5.0, "Death Tint Color": (1.0, 1.0, 1.0, 1.0)}
STATUS_DEATH_NOISE = "Eff_Water_Ice_Noise"
FAKEPOINT_SPEC = (("Fake Point Color", "RGBA", (1.0, 0.318547, 0.132868, 1.0)), ("Fake Point Range", "FLOAT", 1.0),
                  ("Fake Point Intensity", "FLOAT", 0.5), ("Fake Point Frequency", "FLOAT", 0.05),
                  ("Fake Point Skin Intensity", "FLOAT", 0.7), ("Fake Point Skin Saturate", "FLOAT", 0.3),
                  ("Fake Point Frequency Min", "FLOAT", 0.3), ("Fake Point Flicker", "BOOLEAN", True))
FAKEPOINT_KIND = {"face": {"Fake Point Range": 1.33, "Fake Point Frequency": 0.0, "Fake Point Skin Saturate": 0.1},
                  "leather": {"Fake Point Color": (1.0, 0.162647, 0.039682, 1.0), "Fake Point Range": 1.33,
                              "Fake Point Intensity": 1.5, "Fake Point Skin Intensity": 1.0, "Fake Point Skin Saturate": 0.0}}
FAKEPOINT_MAPS = (("Noise", "RGBA"),)
UHAND_SPEC = tuple(x for k in range(1, 6) for x in (
    ("Hand Layer %d" % k, "FLOAT", 0.0, "_HandEffectEnableLayer%d" % k),
    ("Hand Layer %d Scale" % k, "VECTOR", (1.0, 1.0, 0.0), "_HandEffectLayer%dTiling" % k),
    ("Hand Layer %d Offset" % k, "VECTOR", (0.0, 0.0, 0.0), "_HandEffectLayer%dTilingST" % k),
    ("Hand Layer %d Speed" % k, "VECTOR", (0.0, 0.0, 0.0), "_HandEffectLayer%dSpeed" % k))) + (
    ("Hand Mask Scale", "VECTOR", (1.0, 1.0, 0.0), "_HandEffectMaskTex"),
    ("Hand Mask Offset", "VECTOR", (0.0, 0.0, 0.0), "_HandEffectMaskTex"),
    ("Hand Mask Speed U", "FLOAT", 0.0, "_HandEffectMaskSpeedU"),
    ("Hand Top Mask Range", "FLOAT", 0.0, "_HandEffectTopMaskRange"),
    ("Hand Top Line Range", "FLOAT", 0.0, "_HandEffectTopLineRange"),
    ("Hand Down Mask Range", "FLOAT", 0.0, "_HandEffectDownMaskRange"),
    ("Hand Edge Clip", "FLOAT", 0.05, "_HandEffectEdgeClipThreshold"),
    ("Hand Edge Smoothness", "FLOAT", 0.01, "_HandEffectEdgeSmoothness"),
    ("Hand Gradient Power", "FLOAT", 1.0, "_HandEffectGradientPower"),
    ("Hand Gradient Scale", "FLOAT", 1.0, "_HandEffectGradientScale"),
    ("Hand Intensity", "FLOAT", 1.0, "_HandEffectIntensity"),
    ("Hand Line Color", "RGBA", (1.0, 0.0, 0.0, 1.0), "_HandEffectLineColor"),
    ("Hand Line Brightness", "FLOAT", 1.0, "_HandEffectLineBrightness"),
    ("Hand Line Emission", "FLOAT", 0.0, "_HandEffectLineEmission"),
    ("Hand UV Set", "INT", 2, "_HandEffectUVSet"))
CSTYLE_SPEC = (("Shadow Warp Near Tiling", "FLOAT", 1.0, "_ShadowWarpNearTiling"),
               ("Shadow Warp Far Tiling", "FLOAT", 1.0, "_ShadowWarpFarTiling"),
               ("Shadow Warp Distance", "FLOAT", 1.0, "_ShadowWarpDistance"),
               ("Shadow Warp Offset", "FLOAT", 0.05, "_ShadowWarpOffset"),
               ("Shadow Warp Skin Offset", "FLOAT", 0.05, "_ShadowWarpSkinOffset"),
               ("Shadow Warp Density", "FLOAT", 0.0, "_ShadowWarpDensity"),
               ("Shadow Warp Scale", "VECTOR", (1.0, 1.0, 0.0), ""),
               ("Shadow Strock Mask Range", "FLOAT", 1.5, "_ShadowStrockMaskRange"),
               ("Shadow Strock Offset", "FLOAT", 0.5, "_ShadowStrockOffset"),
               ("Shadow Strock Scale", "FLOAT", 0.0, "_ShadowStrockScale"),
               ("Shadow Rim Color", "RGBA", (0.0, 0.0, 0.0, 1.0), "_ShadowRimColor"),
               ("Shadow Rim Scale", "FLOAT", 0.0, "_ShadowRimScale"),
               ("Shadow Rim Range", "FLOAT", 1.0, "_ShadowRimRange"),
               ("Shadow Saturation", "FLOAT", 0.0, "_ShadowSaturation"),
               ("Dissolve Style Value", "FLOAT", 0.5, "_DissolveStyle"))
CSTYLE_MAPS = (("Warp", "RGBA"),)
MODEL_STAGE_LABELS = {"character style": "Style"}
DAY_COLOR_RUNTIME = (0.791298, 0.791298, 0.791298, 1.0)
HAIRFLAME_RUNTIME = {"Vert Power": 0.0, "All Color Brightness": (1.233286, 1.233286, 1.233286, 1.0), "Day Color": DAY_COLOR_RUNTIME}
VATFLAME_RUNTIME = {"Day Color": DAY_COLOR_RUNTIME}
FAKEPOINT_ATTR = "gi_fake_point"
FAKEPOINT_OFFSET = (0.0, -0.271, 0.749)
HAIRFLAME_SPEC = (("Dark Color", "RGBA", (1.0, 0.8, 0.4, 1.0), "_DarkColor"), ("Light Color", "RGBA", (1.0, 1.0, 0.5, 1.0), "_LightColor"),
                  ("Highlights Color", "RGBA", (1.5, 1.5, 1.5, 1.0), "_HighlightsColor"),
                  ("Ahomo Color", "RGBA", (1.5, 0.65, 0.0, 1.0), "_AhomoColor"),
                  ("All Color Brightness", "RGBA", (1.0, 1.0, 1.0, 1.0), "_AllColorBrightness"),
                  ("Day Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_DayColor"),
                  ("Highlights Brightness", "FLOAT", 0.1, "_HighlightsBrightness"), ("Highlights Speed", "FLOAT", 16.0, "_HighlightsSpeed"),
                  ("Noise Power", "FLOAT", -0.007, "_NoisePowerForLerpTex"), ("Vertex Tex Channel", "INT", 1, "_VertexTexSwitch"),
                  ("Vertex Tex Speed", "VECTOR", (0.7, 0.15, 0.0), ""), ("Vert Tex Channel", "INT", 1, "_VertTexSwitch"),
                  ("Vert Tex Speed", "VECTOR", (0.7, 0.15, 0.0), ""), ("Vert Add", "FLOAT", -0.3, "_VertAdd"),
                  ("Vert Power", "FLOAT", 0.009, "_VertPower"), ("Vert Mask", "FLOAT", 1.1, "_VertMask"),
                  ("Vertex Tex Scale", "VECTOR", (2.0, 2.0, 0.0), ""), ("Vertex Tex Offset", "VECTOR", (0.0, 0.0, 0.0), ""),
                  ("Lerp Scale", "VECTOR", (1.0, 1.0, 0.0), ""), ("Lerp Offset", "VECTOR", (0.0, 0.0, 0.0), ""),
                  ("Vert Tex Scale", "VECTOR", (2.0, 2.0, 0.0), ""), ("Vert Tex Offset", "VECTOR", (0.0, 0.0, 0.0), ""))
HAIRFLAME_MAPS = (("Vertex", "RGBA"), ("Vertex Alpha", "FLOAT"), ("Lerp", "RGBA"), ("Vert", "RGBA"), ("Vert Alpha", "FLOAT"))
HAIRFLAME_TEX = (("_VertexTex", "Vertex UV", [("Color", "Vertex"), ("Alpha", "Vertex Alpha")], "_VertexTexST", True),
                 ("_LerpTexture", "Lerp UV", [("Color", "Lerp")], "_LerpTextureST", False),
                 ("_VertTex", "Vert UV", [("Color", "Vert"), ("Alpha", "Vert Alpha")], "_VertTexST", True))


VATFLAME_SPEC = (("VAT Speed", "FLOAT", 0.5, "_Speed"), ("VAT Frame Count", "FLOAT", 60.0, "_FrameCount"),
                 ("VAT FPS", "FLOAT", 60.0, "_HoudiniFPS"), ("VAT Interpolate", "BOOLEAN", True, "_IfInterframeInterp"),
                 ("VAT Bound Min", "VECTOR", (0.0, 0.0, 0.0), ""), ("VAT Bound Max", "VECTOR", (0.0, 0.0, 0.0), ""),
                 ("Ramp Lerp", "FLOAT", 0.0, "_VerticalRampLerp"), ("Ramp Tint", "RGBA", (1.0, 1.0, 1.0, 1.0), "_VerticalRampTint"),
                 ("Highlight Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_HighlightColor"),
                 ("Mask Channel", "INT", 0, "_HighlightMaskTexChannelSwitch"),
                 ("Mask Scale", "VECTOR", (1.0, 1.0, 0.0), ""), ("Mask Offset", "VECTOR", (0.0, 0.0, 0.0), ""),
                 ("Highlight Color 2", "RGBA", (1.0, 1.0, 1.0, 1.0), "_HighlightColor2"),
                 ("Mask 2 Channel", "INT", 0, "_HighlightMaskTex2ChannelSwitch"),
                 ("Mask 2 Scale", "VECTOR", (1.0, 1.0, 0.0), ""), ("Mask 2 Offset", "VECTOR", (0.0, 0.0, 0.0), ""),
                 ("Mask 2 Alpha Offset", "BOOLEAN", False, "_HighlightMaskTex2VOffsetByVerColA"),
                 ("Flame Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_Color"), ("Day Color", "RGBA", (1.0, 1.0, 1.0, 1.0), "_DayColor"))
VATFLAME_MAPS = (("Pos", "RGBA"), ("Pos Next", "RGBA"), ("Ramp", "RGBA"), ("Ramp 2", "RGBA"), ("Mask", "RGBA"),
                 ("Mask Alpha", "FLOAT"), ("Mask 2", "RGBA"), ("Mask 2 Alpha", "FLOAT"))
VATFLAME_TEX = (("_PosTex_A", "Pos UV", [("Color", "Pos")], "Closest", "REPEAT", True),
                ("_PosTex_A", "Pos Next UV", [("Color", "Pos Next")], "Closest", "REPEAT", True),
                ("_VerticalRampTex", "Ramp UV", [("Color", "Ramp")], "Linear", "EXTEND", False),
                ("_VerticalRampTex2", "Ramp UV", [("Color", "Ramp 2")], "Linear", "EXTEND", False),
                ("_HighlightMaskTex", "Mask UV", [("Color", "Mask"), ("Alpha", "Mask Alpha")], "Linear", "REPEAT", False),
                ("_HighlightMaskTex2", "Mask 2 UV", [("Color", "Mask 2"), ("Alpha", "Mask 2 Alpha")], "Linear", "REPEAT", False))


def is_vat_flame(fl, co, tx):
    return "_PosTex_A" in tx and "_FrameCount" in fl and "_VerticalRampTex" in tx


def is_flame_ribbon(fl, co, tx):
    return "_RampTexWeak" in tx and "_RampTexStrong" in tx and all(k in fl for k in ("_FireSpeedTime", "_DissolveSoft1", "_EdgeBlurPower"))


def is_hair_flame(fl, co, tx, kw=()):
    on = ("ENABLE_HAIR_VAT_ON" in kw) if kw else fl.get("_EnableHairVat", 1.0) > 0.5
    return on and "_LerpTexture" in tx and "_VertexTex" in tx and "_HighlightsColor" in co and "_AhomoColor" in co
_W4 = (1.0, 1.0, 1.0, 1.0)
_B4 = (0.0, 0.0, 0.0, 1.0)
GLASS_SPEC = (("Main Color", "RGBA", _W4, "_Color"), ("Main Color Alpha", "FLOAT", 1.0, ""), ("Main Color Scaler", "FLOAT", 1.0, "_MainColorScaler"),
              ("Main Scale", "VECTOR", (1.0, 1.0, 0.0), "_MainTex"), ("Main Offset", "VECTOR", (0.0, 0.0, 0.0), "_MainTex"),
              ("Pattern Color", "RGBA", _B4, ""), ("Pattern Speed", "FLOAT", 0.0, "_Pattern_Speed"),
              ("Pattern Scale", "VECTOR", (1.0, 1.0, 0.0), "_WeaponPatternTex"),
              ("Pattern Offset", "VECTOR", (0.0, 0.0, 0.0), "_WeaponPatternTex"),
              ("Dissolve Value", "FLOAT", 1.0, "_WeaponDissolveValue"), ("Dissolve Flip", "BOOLEAN", False, "_DissolveDirection_Toggle"),
              ("Dissolve Scale", "VECTOR", (1.0, 1.0, 0.0), "_WeaponDissolveTex"),
              ("Dissolve Offset", "VECTOR", (0.0, 0.0, 0.0), "_WeaponDissolveTex"),
              ("Glass Specular", "BOOLEAN", False, ""), ("Specular Color", "RGBA", _B4, "_GlassSpecularColor"),
              ("Specular Scale", "VECTOR", (1.0, 1.0, 0.0), "_GlassSpecularTex"),
              ("Specular Offset", "VECTOR", (0.0, 0.0, 0.0), "_GlassSpecularTex"), ("Specular Tiling", "FLOAT", 1.0, "_GlassTiling"),
              ("Specular View Offset", "FLOAT", 1.0, "_GlassSpecularOffset"), ("Specular Length", "FLOAT", 0.0, "_GlasspecularLength"),
              ("Specular Range", "FLOAT", 0.1, "_GlasspecularLengthRange"), ("Detail Color", "RGBA", _B4, "_GlassSpecularDetailColor"),
              ("Detail Offset", "FLOAT", 0.0, "_GlassSpecularDetailOffset"), ("Detail Length", "FLOAT", 0.0, "_GlassSpecularDetailLength"),
              ("Detail Range", "FLOAT", 0.1, "_GlassSpecularDetailLengthRange"), ("Thickness Color", "RGBA", _B4, "_GlassThicknessColor"),
              ("Thickness", "FLOAT", 1.0, "_GlassThickness"), ("Thickness Scale", "FLOAT", 0.0, "_GlassThicknessScale"),
              ("Blend Mode", "INT", 0, ""), ("Cull Front", "BOOLEAN", False, ""))
GLASS_MAPS = (("Main", "RGBA"), ("Main Alpha", "FLOAT"), ("Pattern", "RGBA"), ("Dissolve", "RGBA"), ("Specular", "RGBA"), ("Detail", "RGBA"))
GLASS_TEX = (("_MainTex", "Main UV", [("Color", "Main"), ("Alpha", "Main Alpha")], False),
             ("_WeaponPatternTex", "Pattern UV", [("Color", "Pattern")], True),
             ("_WeaponDissolveTex", "Dissolve UV", [("Color", "Dissolve")], True),
             ("_GlassSpecularTex", "Specular UV", [("Color", "Specular")], True),
             ("_GlassSpecularTex", "Detail UV", [("Color", "Detail")], True))
WINGDOT_SPEC = (("Density", "VECTOR", (1.0, 1.0, 0.0), "Density"), ("Pan", "VECTOR", (0.0, 0.0, 0.0), "Pan"), ("Size", "FLOAT", 0.2, "Size"),
                ("Size Max", "FLOAT", 1.0, "SizeMax"), ("Size Min", "FLOAT", 0.0, "SizeMin"), ("Size Start", "FLOAT", 0.0, "SizeYStart"),
                ("Size End", "FLOAT", 1.0, "SizeYEnd"), ("Size Curve", "BOOLEAN", False, "SizeYMode"),
                ("Size Exponent", "FLOAT", 1.0, "SizeYExp"), ("Size Invert", "BOOLEAN", False, "SizeYInvert"),
                ("Distance Scale", "FLOAT", 0.0, "DistanceScale"), ("Max Distance", "FLOAT", 0.0, "MaxDistance"),
                ("Jitter", "FLOAT", 0.0, "Jitter"), ("Voronoi", "BOOLEAN", False, "VoronoiToggle"),
                ("Float Amount", "FLOAT", 0.0, "VoroFloatAmp"), ("Float Speed", "FLOAT", 0.0, "VoroFloatSpeed"),
                ("Pulse Amount", "FLOAT", 0.0, "VoroPulseAmp"), ("Pulse Speed", "FLOAT", 0.0, "VoroPulseSpeed"))


def _wing_dots(pre, key, toggle):
    return ((pre + " On", "BOOLEAN", False, toggle), (pre + " UV2", "BOOLEAN", False, key + "UVSource"),
            (pre + " Color", "RGBA", _W4, key + "Color"), (pre + " Intensity", "FLOAT", 1.0, key + "Intensity")) + \
        tuple((pre + " " + n, t, d, key + k) for n, t, d, k in WINGDOT_SPEC)


WINGLINE_SPEC = (("Density", "VECTOR", (0.0, 0.0, 0.0), "_LineDensity"), ("Pan", "VECTOR", (0.0, 0.0, 0.0), "_LinePan"),
                 ("Thickness", "FLOAT", 0.1, "_LineThickness"), ("Thickness X", "FLOAT", 0.0, "_LineThicknessX"),
                 ("Thickness Y", "FLOAT", 0.0, "_LineThicknessY"), ("Curve X", "FLOAT", 0.0, "_LineCurvatureX"),
                 ("Curve Center", "FLOAT", 0.5, "_LineCurvatureCenterX"), ("Curve Y", "FLOAT", 0.0, "_LineCurvatureY"),
                 ("Fade Start", "FLOAT", 0.0, "_LineYFadeStart"), ("Fade End", "FLOAT", 1.0, "_LineYFadeEnd"),
                 ("Fade Invert", "BOOLEAN", False, "_LineYFadeInvert"))
WINGREF_SPEC = (("Cell Noise", "BOOLEAN", False, "_UseCellNoise"), ("Cell Scale", "FLOAT", 1.0, "_CellNoiseScale"),
                ("Cell 3D", "BOOLEAN", True, "_CellNoiseDimension"), ("Cell Offset", "VECTOR", (0.0, 0.0, 0.0), ""),
                ("Cell Remap", "BOOLEAN", True, "_CellNoiseDisplayMode"), ("Cell Mask", "BOOLEAN", True, "_CellNoiseUseRMask"),
                ("Reflection", "BOOLEAN", False, "_ShowReflection"), ("Reflection Swap", "BOOLEAN", False, "_ReflectionMode"),
                ("Reflection Look", "INT", 0, "_ReflectionVisualMode"), ("Glint", "BOOLEAN", False, "_UseReflectionNode"),
                ("Glint Noise Normal", "BOOLEAN", False, "_ReflectionUseNoiseNormal"), ("Glint Exponent", "FLOAT", 1.0, "_ReflectionNodeExp"),
                ("Glint Tint", "RGBA", _W4, "_ReflectionTint"), ("Glint Intensity", "FLOAT", 1.0, "_ReflectionIntensity"),
                ("Camera Blend", "FLOAT", 0.0, "_ReflectionCamBlend"))
WING_SPEC = (("Main Scale", "VECTOR", (1.0, 1.0, 0.0), "_MainTex"), ("Main Offset", "VECTOR", (0.0, 0.0, 0.0), "_MainTex"),
             ("Base Color", "RGBA", _W4, "_BaseColor"), ("Base Color Alpha", "FLOAT", 1.0, ""), ("Use Base Alpha", "BOOLEAN", True, "_UseBaseAlpha"),
             ("Alpha Multiplier", "FLOAT", 1.0, "_AlphaMultiplier"), ("Gradient Color A", "RGBA", _W4, "_GradColorA"),
             ("Gradient Color B", "RGBA", _W4, "_GradColorB"), ("Gradient Scale", "FLOAT", 1.0, "_TintLerpMul"),
             ("Gradient Min", "FLOAT", 0.0, "_GradMin"), ("Gradient Max", "FLOAT", 1.0, "_GradMax"),
             ("Detail Tint", "BOOLEAN", False, "_DetailTintToggle"), ("Detail Color", "RGBA", _W4, "_DetailTintColor"),
             ("Detail Intensity", "FLOAT", 1.0, "_DetailTintIntensity"), ("Detail Blend", "INT", 0, "_DetailBlendMode"),
             ("Detail Min", "FLOAT", 0.0, ""), ("Detail Max", "FLOAT", 1.0, ""), ("Detail Invert", "BOOLEAN", False, "_DetailMaskInvert")) + \
    WINGREF_SPEC + _wing_dots("Dots", "_Dot", "_DotsToggle") + \
    (("Dots Fade Start", "FLOAT", 0.0, "_DotYFadeStart"), ("Dots Fade End", "FLOAT", 1.0, "_DotYFadeEnd"),
     ("Dots Fade Invert", "BOOLEAN", False, "_DotYFadeInvert")) + _wing_dots("Dots 2", "_SecondDot", "_SecondDotsToggle") + \
    (("Lines On", "BOOLEAN", False, "_LinesToggle"), ("Lines UV2", "BOOLEAN", False, "_LineUVSource"),
     ("Lines Color", "RGBA", _W4, "_LineColor"), ("Lines Intensity", "FLOAT", 1.0, "_LineIntensity")) + \
    tuple(("Lines " + n, t, d, k) for n, t, d, k in WINGLINE_SPEC) + \
    (("Edge On", "BOOLEAN", False, "_EdgeMaskToggle"), ("Edge Color", "RGBA", _W4, "_EdgeColor"), ("Edge Color Alpha", "FLOAT", 1.0, ""),
     ("Edge Intensity", "FLOAT", 1.0, "_EdgeIntensity"), ("Edge Sides", "INT", 0, "_EdgeDirMode"), ("Edge Width", "FLOAT", 0.1, "_EdgeWidth"),
     ("Edge Feather", "FLOAT", 0.1, "_EdgeFeather"), ("Edge Fade Start", "FLOAT", 0.0, "_EdgeYStart"), ("Edge Fade End", "FLOAT", 1.0, "_EdgeYEnd"),
     ("Edge Fade Invert", "BOOLEAN", False, "_EdgeYInvert"), ("Shining On", "BOOLEAN", False, "_ShiningTintToggle"),
     ("Shining Color A", "RGBA", _W4, "_ShiningTintColorA"), ("Shining Color B", "RGBA", _W4, "_ShiningTintColorB"),
     ("Shining Intensity", "FLOAT", 1.0, "_ShiningTintIntensity"), ("Shining Min", "FLOAT", 0.0, "_ShiningLerpMin"),
     ("Shining Max", "FLOAT", 1.0, "_ShiningLerpMax"), ("Emission On", "BOOLEAN", False, "_EmissionToggle"),
     ("Emission Color", "RGBA", _W4, "_EmissionColor"), ("Emission Intensity", "FLOAT", 1.0, "_EmissionIntensity"),
     ("Gradient Suppression", "FLOAT", 0.0, "_GradientEmissionSuppression"), ("Detail Suppression", "FLOAT", 0.0, "_DetailEmissionSuppression"),
     ("Edge Suppression", "FLOAT", 0.0, "_EdgeEmissionSuppression"), ("Day Color", "RGBA", _W4, "_DayColor"),
     ("Blend Mode", "INT", 0, ""), ("Cull Front", "BOOLEAN", False, ""))
WING_MAPS = (("Main", "RGBA"), ("Main Alpha", "FLOAT"), ("Mesh Mask", "RGBA"))
WING_TEX = (("_MainTex", "Main UV", [("Color", "Main"), ("Alpha", "Main Alpha")]), ("_MainTex", "Mesh UV", [("Color", "Mesh Mask")]))


def is_glass(fl, co, tx):
    return all(k in fl for k in ("_GlassThickness", "_GlassSpecularDetailLength", "_WeaponDissolveValue")) and "_GlassThicknessColor" in co


def glass_specular_on(fl, kw=()):
    if kw:
        return "ENABLE_CHARACTER_GLASSSPECULAR_ON" in kw
    return max(fl.get("_UseGlassSpecular", 0.0), fl.get("_UseCharacterGlassSpecular", 0.0)) > 0.5


def is_wing(fl, co, tx):
    return all(k in fl for k in ("_CellNoiseScale", "_DotVoroFloatAmp", "_ShiningTintIntensity")) and "_GradColorA" in co and "_LineDensity" in co


STATUS_ROLES = ("toon", "face")


def _on(fl, k):
    return fl.get(k, 0) > 0.5


def _declared(s):
    return set(_shader_props().get(s.replace(" (inferred)", "")) or ())


def magforce_family(s):
    return "_EnableCharacterMagForce" in _declared(s) and "_CharacterMagForceLineFrequency" in _declared(s)


def live_props(s, fl, co, tx):
    d = _declared(s)
    if not d:
        return fl, co, tx
    return ({k: v for k, v in fl.items() if k in d}, {k: v for k, v in co.items() if k in d},
            {k: v for k, v in tx.items() if k in d})


def eye_writer(fl, tx):
    return _on(fl, "_UseEyeMask") and "_EyeMask" in tx


def name_hint(mname, word):
    parts = mname.split(".")[0].split("_")
    return parts[0] != "Eff" and any(t.startswith(word) for t in parts)


def hair_see(fl, mname):
    if veil_kind(fl):
        return False
    if "_UseHairAlphaLimitation" in fl or "_UseHairAlphaMask" in fl:
        return _on(fl, "_UseHairAlphaLimitation") or _on(fl, "_UseHairAlphaMask")
    return name_hint(mname, "Hair")


def hair_caster(fl, mname):
    return hair_see(fl, mname) or name_hint(mname, "Hair")


def head_receiver(role, fl, tx, mname):
    return role in ("face", "eye_uber", "pupil") or eye_writer(fl, tx) or name_hint(mname, "Brow")


def head_flags(items):
    out = {"eye stencil": False, "face": False, "veil": False}
    for sname, role, fl, co, tx in items:
        out["veil"] = out["veil"] or veil_kind(fl) == "alpha"
        fl, co, tx = live_props(sname, fl, co, tx)
        out["face"] = out["face"] or role in ("face", "eye_uber")
        out["eye stencil"] = out["eye stencil"] or eye_writer(fl, tx)
    return out


def _head_flag(k):
    h = globals().get("HEAD_FLAGS")
    return True if h is None else h.get(k, False)


CORE_DETECT = (
    ("metal", "Metal", lambda r, m, s, fl, co, tx: metal_on(s, fl) and "_MTMap" in tx),
    ("extras", "Tint", lambda r, m, s, fl, co, tx: _on(fl, "_MainTexColoring") or pulse_ready(fl)
     or (_on(fl, "_UseMaterialMasksTex") and "_MaterialMasksTex" in tx) or "_MainTex02" in tx or "_MainTex03" in tx
     or (_on(fl, "_UseDetailColorMask") and "_DetailColorMask" in tx)),
    ("face", "Face", lambda r, m, s, fl, co, tx: r == "face"),
    ("expression", "Expression", lambda r, m, s, fl, co, tx: _on(fl, "_FacialUVExpressionEnable") and "_FacialExpAtlasTex" in tx),
    ("eye", "Eye", lambda r, m, s, fl, co, tx: r == "eye_uber" and not depth_eye(fl)),
    ("depth eye", "Depth Eye", lambda r, m, s, fl, co, tx: r == "eye_uber" and depth_eye(fl)),
    ("eye mask", "Eye Cut", lambda r, m, s, fl, co, tx: eye_writer(fl, tx) and r in ("face", "toon")),
    ("see through", "See Through", lambda r, m, s, fl, co, tx: _head_flag("eye stencil")
     and (r in ("face", "eye_uber") or eye_writer(fl, tx) or hair_see(fl, m))),
    ("veil", "Veil", lambda r, m, s, fl, co, tx: veil_kind(fl) == "alpha"),
    ("veil eyes", "Veil Eyes", lambda r, m, s, fl, co, tx: bool((globals().get("HEAD_FLAGS") or {}).get("veil"))
     and head_receiver(r, fl, tx, m)),
    ("hair shadow", "Hair Shadow", lambda r, m, s, fl, co, tx: _head_flag("face")
     and (head_receiver(r, fl, tx, m) or hair_caster(fl, m))),
    ("outline shell", "Shell", lambda r, m, s, fl, co, tx: _head_flag("eye stencil") and hair_see(fl, m)
     and not eye_writer(fl, tx) and r not in ("face", "eye_uber", "pupil")),
    ("leather", "Leather", lambda r, m, s, fl, co, tx: _on(fl, "_UseCharacterLeather") and "_LeatherReflect" in tx),
    ("uber crystal", "Gems", lambda r, m, s, fl, co, tx: CRYSTAL_BLOCK <= _declared(s)
     and any(_kon(k, f, fl) for k, f in CRYSTAL_KEYS) and not _sh(s, "/Character_SRP_Crystal")),
    ("sdf crack", "SDF Crack", lambda r, m, s, fl, co, tx:
     (_kon("ENABLE_CHARACTER_WILD_HUNT_SDF_CRACK_ON", "_EnableCharacterWildHuntSDFCrack", fl) and "_CharacterWildHuntSDFCrackMask" in tx)
     or (_kon("ENABLE_CHARACTER_WILD_HUNT_SDF_CRACK_SIMPLE_ON", "_EnableCharacterWildHuntSDFCrackSimple", fl)
         and "_CharacterWildHuntSDFCrackSimpleMask" in tx)),
    ("fresnel noise", "Fresnel Noise", lambda r, m, s, fl, co, tx: _kon("ENABLE_FRESNEL_NOISES_ON", "_EnableFresnelNoises", fl)),
    ("tint blend", "Tint Blend", lambda r, m, s, fl, co, tx: tint_blend_family(s)
     and _kon("ENABLE_EFFECT_BLEND_ON", "_EnableEffectBlend", fl)),
    ("magnetic", "Magnetic", lambda r, m, s, fl, co, tx: _kon("ENABLE_CHARACTER_MAGNETIC_ON", "_UseCharacterMagnetic", fl)
     and "_MagneticTex" in tx),
    ("track", "Track", lambda r, m, s, fl, co, tx: _kon("ENABLE_CHARACTER_TRACK_TEX_LERP_ON", "_EnableCharacterTrackTexLerp", fl)
     and "_TrackMainTex" in tx),
    ("cutoff mask", "Cutoff Mask", lambda r, m, s, fl, co, tx: _kon("ENABLE_MASK_TEX_ON", "_EnableMaskTex", fl)
     and "_MaskTex" in tx and "_MaskTexBrightness" in fl and "_LightMapTex" in _declared(s)),
    ("dissolve lerp", "Dissolve Lerp", lambda r, m, s, fl, co, tx: _kon("ENABLE_DIRECTION_DISSOLVE_ON", "_EnableDirectionDissolve", fl)
     and _kon("ENABLE_BASE_ONE_ON", "_EnableBaseOne", fl) and "_DirectionDissolveTex" in tx
     and ("_BaseOneTexture" in tx or "_BaseOneRamp" in tx)),
    ("water animal", "Water Animal", lambda r, m, s, fl, co, tx: "_RippleMap_R" in tx and "_Drop" in tx
     and "_RippleRangeSoft" in fl and "_PaletteChannelSwitch" in fl),
    ("devourer simple", "Devourer Simple", lambda r, m, s, fl, co, tx: "_StarTex" in tx and "_StarMask" in tx
     and "_GoldWaveMaskContrast" in fl and "_EnableColorGlitter" in fl),
    ("yuv eye", "YUV Eye", lambda r, m, s, fl, co, tx: _kon("ENABLE_YUV_EYE_BLEND_ON", "_EnableYUVEyeBlend", fl)
     and "_ChromaTex" in tx),
    ("skin tone", "Skin Tone", lambda r, m, s, fl, co, tx: "_SkinTintColor" in co and "_SkinTintSecondColor" in co
     and "_MainTex" in tx),
    ("v2 layer", "V2 Layer", lambda r, m, s, fl, co, tx:
     (_kon("ENABLE_BASE_TEX_V2_ON", "_EnableBaseTexV2", fl) and "_BaseTexV2" in tx)
     or (_kon("ENABLE_MASK_TEX_V2_ON", "_EnableMaskTexV2", fl) and _kon("ENABLE_STARFLOW_ON", "_EnableStarflow", fl))),
)
STAGE_DETECT = CORE_DETECT + SHADER_DETECT + WEAPON_DETECT
STAGE_LABEL = dict([(s, lbl) for s, lbl, hit in STAGE_DETECT] + [(s, lbl) for s, lbl, hit in EFFECT_DETECT]
                   + [("weapon", "Weapon"), ("weapon lamp", "Lamp")])
FEATURE_STAGE = {"Metal": "metal", "Main Tex Coloring": "extras", "Emission Pulsing": "extras", "Material Mask IDs": "extras",
                 "Lerp Tex Ramp": "extras", "Detail Color Mask": "extras", "Face": "face", "Expression": "expression",
                 "Eye Uber": "eye", "Depth Eye": "depth eye", "Use Eye Mask": "eye mask", "See Through": "see through", "Hair Shadow": "hair shadow",
                 "Hair Shadow Caster": "hair shadow", "Outline Shell": "outline shell", "Leather": "leather",
                 "Uber Crystal": "uber crystal", "SDF Crack": "sdf crack", "Fresnel Noise": "fresnel noise", "Base V2": "v2 layer", "YUV Eye": "yuv eye", "Skin Tone": "skin tone", "Dissolve Lerp": "dissolve lerp", "Cutoff Mask": "cutoff mask", "Track": "track", "Devourer Simple": "devourer simple", "Water Animal": "water animal", "Magnetic": "magnetic", "Tint Blend": "tint blend", "Effect Blend": "effect", "Clip Bump": "clip bump", "Texture Line": "texture line",
                 "Death Dissolve": "death", "Emission Ramp": "emission ramp", "Mag Force": "mag force",
                 "Nbr Specular": "nbr", "Granite": "granite", "Starflow": "starflow", "Weapon Music": "music",
                 "Weapon Fire": "weapon fire", "Weapon Star": "weapon star", "Weapon Mosaic": "weapon mosaic",
                 "Weapon Parallax": "weapon parallax", "Weapon Lamp": "weapon lamp", "Stockings": "stockings", "Shining": "shining"}


def family_name(base, extra, keep=()):
    import hashlib
    name = base + "".join(" + " + lbl for s, lbl in extra)
    if len(name) > 63:
        tail = "".join(" + " + lbl for s, lbl in extra if (s, lbl) in keep)
        core = base + "".join(" + " + lbl for s, lbl in extra if (s, lbl) not in keep)
        name = core[:54 - len(tail)] + tail + " #" + hashlib.sha1(name.encode()).hexdigest()[:6]
    return name


def family_for(sname, role, weapon, kind, fl, co, tx, mname="", kw=()):
    _KW[0] = set(kw or ())
    base = "GI Equip" if weapon else KIND_BASE.get(kind, "GI Avatar")
    fl, co, tx = live_props(sname, fl, co, tx)
    force = tuple((globals().get("FORCE_STAGES") or {}).get(mname, ()))
    found = [("weapon", "Weapon")] if weapon else []
    for s, lbl, hit in STAGE_DETECT:
        if s not in [x for x, y in found] and (s in force or hit(role, mname, sname, fl, co, tx)):
            found.append((s, lbl))
    for s, lbl, hit in EFFECT_DETECT:
        if s not in [x for x, y in found] and (s in force or hit(fl, co, tx)):
            found.append((s, lbl))
    found += [(s, STAGE_LABEL.get(s, s.title())) for s in force if s not in [x for x, y in found]]
    keep = []
    if role in STATUS_ROLES:
        found += [(s, MODEL_STAGE_LABELS.get(s, s.title())) for s in globals().get("MODEL_STAGES") or ()
                  if s not in [x for x, y in found]]
        status = globals().get("STATUS") or ""
        keep = [(s, lbl) for sid, s, lbl in STATUS_EFFECTS if sid == status and s not in [x for x, y in found]]
        found += keep
    return family_name(base, found, keep), tuple(s for s, lbl in found)


def part_name(o):
    return (o.get("hjt_src_name") or o.name).split(".")[0]


HEAD_WORDS = (("pupil", "Pupil"), ("brow", "Brow"), ("eyestar", "EyeStar"), ("effectmesh", "EffectMesh"))


def head_part(o):
    mats = [m for m in getattr(o.data, "materials", ()) if m]
    if mats and all(m.get("gi_role") in ("eye_uber", "pupil") for m in mats):
        return "Pupil"
    name = part_name(o)
    toks = [t.lower() for t in re.split(r"[\s_\-]+", name) if t]
    for w, lab in HEAD_WORDS:
        if any(t.startswith(w) for t in toks):
            return lab
    if any(t.startswith("face") for t in toks):
        return "Face_Eye" if any(t.startswith("eye") for t in toks) else "Face"
    return name


def model_objs(col):
    objs = list(col.all_objects)
    shapes = {pb.custom_shape for a in objs if a.type == "ARMATURE" for pb in a.pose.bones if pb.custom_shape}
    return [o for o in objs if o not in shapes and not o.get("gs_outline_of")
            and not (o.type == "MESH" and not any(o.data.materials))]


def is_composed(name):
    return any(name.startswith(f + " + ") for f in FAMILIES + LEGACY_FAMILIES)


def is_shader_tree(tree):
    return tree is not None and (tree.name in FAMILIES + LEGACY_FAMILIES or tree.name == LEGACY_GROUP or is_composed(tree.name))


def mat_role(js):
    fl, co, tx = props(js)
    name = shader_name(js)
    if veil_kind(fl):
        return "veil_shadow" if veil_kind(fl) == "shadow" else "toon"
    if depth_eye(live_props(name, fl, co, tx)[0]) and "_MainTex" in tx:
        return "eye_uber"
    if is_weapon(js):
        return "toon" if "_LightMapTex" in tx or wd_family(name) else "effect"
    if any(k in name for k in EFFECT_SHADERS):
        return "effect"
    if "Transparent" in name and "_LightMapTex" not in tx:
        return "transparent"
    if "Character_Eye_Uber" in name and "_MainTex" in tx:
        return "eye_uber"
    if "_LightMapTex" not in tx and "_MainTex" in tx and "Eye_Uber" in name:
        return "pupil"
    if "_LightMapTex" not in tx and not is_toon_shader(name):
        return "unlit"
    if "_FaceSdfMap" in tx or "_FaceMapTex" in tx:
        if "_UseNoseHighlight" in fl and "_FaceMapSoftness" in fl:
            return "face"
        if fl.get("_UseFaceSDF", 0) > 0.5 or fl.get("_UseFaceMapNew", 0) > 0.5 or "FacialUVExpression" in name:
            return "face"
    if "FacialUVExpression" in name:
        return "face"
    return "toon"


def mat_base(name):
    return name.split(".")[0]


def lin(c):
    def f(x):
        if x <= 0.04045:
            return x / 12.92
        return ((x + 0.055) / 1.055) ** 2.4 if x < 1.0 else x ** 2.2
    return (f(c["r"]), f(c["g"]), f(c["b"]), 1.0)


def texture_index(model_dir, shared_dir):
    out = {}
    for dp, dn, fn in os.walk(model_dir):
        for f in fn:
            if f.lower().endswith((".png", ".exr", ".tga")):
                out.setdefault(os.path.splitext(f)[0], os.path.join(dp, f))
    if shared_dir and os.path.isdir(shared_dir):
        for f in os.listdir(shared_dir):
            if f.lower().endswith((".png", ".exr")):
                out[os.path.splitext(f)[0]] = os.path.join(shared_dir, f)
        common = os.path.join(shared_dir, "textures")
        if os.path.isdir(common):
            for f in os.listdir(common):
                if f.lower().endswith((".png", ".exr")):
                    out.setdefault(os.path.splitext(f)[0], os.path.join(common, f))
        face = os.path.join(shared_dir, "face")
        if os.path.isdir(face):
            for f in os.listdir(face):
                if f.lower().endswith(".exr"):
                    out[os.path.splitext(f)[0]] = os.path.join(face, f)
    return out


TYPE_ITEM = {"NodeSocketFloat": "FLOAT", "NodeSocketColor": "RGBA", "NodeSocketVector": "VECTOR",
             "NodeSocketInt": "INT", "NodeSocketBool": "BOOLEAN", "NodeSocketBundle": "BUNDLE",
             "NodeSocketClosure": "CLOSURE", "NodeSocketShader": "SHADER"}


def set_loc(node, x, y):
    if hasattr(node, "location_absolute"):
        node.location_absolute = (x, y)
    else:
        node.location = (x, y)


def _abs_loc(n):
    if hasattr(n, "location_absolute"):
        return tuple(n.location_absolute)
    x, y = n.location
    p = n.parent
    while p is not None:
        x, y = x + p.location[0], y + p.location[1]
        p = p.parent
    return x, y


def set_locs(tree, places):
    if not places:
        return
    nodes = tree.nodes
    flat = [0.0] * (2 * len(nodes))
    nodes.foreach_get("location", flat)
    idx = {n.as_pointer(): i for i, n in enumerate(nodes)}
    pabs = {}
    for n, x, y in places:
        p = n.parent
        if p is not None:
            k = p.as_pointer()
            if k not in pabs:
                pabs[k] = _abs_loc(p)
            x, y = x - pabs[k][0], y - pabs[k][1]
        i = idx[n.as_pointer()]
        flat[2 * i] = x
        flat[2 * i + 1] = y
    nodes.foreach_set("location", flat)
    tree.update_tag()



def short_title(label):
    t = re.split(r":|;|\(| - |, |\. |->| = ", label or "")[0].strip()
    t = globals().get("FRAME_TITLES", {}).get(t, t)
    if len(t) > FRAME_LABEL:
        t = t[:FRAME_LABEL].rsplit(" ", 1)[0]
    return t


class B:
    def __init__(self, tree, x=0, y=0):
        self.t = tree
        self.frame = None
        self.next_x = x
        self.y0 = y
        self.fx = x
        self.fy = y
        self.i = 0
        self.rows = 7
        self.colw = 200
        self.rowh = 170
        self.sections = []
        self.cur = None
        self.open = False

    def new_frame(self, label, rows=7, color=None, colw=200):
        if label is None and self.cur is not None:
            return self.frame
        self.end_frame()
        f = None
        title = short_title(label)
        if title:
            f = self.t.nodes.new("NodeFrame")
            f.label = title
            f.label_size = 16
            f.shrink = True
            if color:
                f.use_custom_color = True
                f.color = color
        self.frame = f
        self.cur = {"frame": f, "nodes": []}
        self.sections.append(self.cur)
        self.open = True
        self.fx = self.next_x + 30
        self.fy = self.y0 - 50
        self.i = 0
        self.rows = rows
        self.colw = colw
        return f

    def end_frame(self):
        if self.open:
            cols = max(1, (self.i + self.rows - 1) // self.rows)
            self.next_x = self.fx + cols * self.colw + 140
        self.frame = None
        self.open = False

    def link(self, a, sock):
        sock.id_data.links.new(a, sock)

    def new(self, kind, label=None, **props):
        n = self.t.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        if label:
            n.label = label
        if self.frame:
            n.parent = self.frame
        if self.cur is None:
            self.cur = {"frame": None, "nodes": []}
            self.sections.append(self.cur)
        self.cur["nodes"].append(n)
        set_loc(n, self.fx + (self.i // self.rows) * self.colw, self.fy - (self.i % self.rows) * self.rowh)
        self.i += 1
        return n

    def repeat(self, items, iterations, label=None):
        ri = self.new("GeometryNodeRepeatInput", label)
        ro = self.new("GeometryNodeRepeatOutput", label)
        ri.pair_with_output(ro)
        ro.repeat_items.clear()
        for name, typ, val in items:
            ro.repeat_items.new(typ, name)
        self.put(ri.inputs["Iterations"], iterations)
        for name, typ, val in items:
            self.put(ri.inputs[name], val)
        return ri, ro

    def put(self, sock, v):
        if v is None:
            return
        if isinstance(v, bpy.types.NodeSocket):
            self.link(v, sock)
            return
        if sock.type == "RGBA":
            if isinstance(v, (int, float)):
                v = (v, v, v, 1.0)
            elif len(v) == 3:
                v = (v[0], v[1], v[2], 1.0)
        if sock.type == "VECTOR" and isinstance(v, (int, float)):
            v = (v, v, v)
        sock.default_value = v

    def m(self, op, a, b=None, c=None, clamp=False, label=None):
        n = self.new("ShaderNodeMath", label, operation=op, use_clamp=clamp)
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        self.put(n.inputs[2], c)
        return n.outputs[0]

    def sat(self, a):
        return self.m("ADD", a, 0.0, clamp=True)

    def v(self, op, a, b=None, c=None, scale=None, label=None):
        n = self.new("ShaderNodeVectorMath", label, operation=op)
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        self.put(n.inputs[2], c)
        if scale is not None:
            self.put(n.inputs[3], scale)
        if op in ("DOT_PRODUCT", "LENGTH", "DISTANCE"):
            return n.outputs["Value"]
        return n.outputs["Vector"]

    def mixc(self, f, a, b, label=None):
        n = self.new("ShaderNodeMix", label, data_type="RGBA", clamp_factor=True)
        self.put(n.inputs[0], f)
        self.put(n.inputs[6], a)
        self.put(n.inputs[7], b)
        return n.outputs[2]

    def mixf(self, f, a, b, label=None):
        n = self.new("ShaderNodeMix", label, data_type="FLOAT", clamp_factor=True)
        self.put(n.inputs[0], f)
        self.put(n.inputs[2], a)
        self.put(n.inputs[3], b)
        return n.outputs[0]

    def mixv(self, f, a, b, label=None):
        n = self.new("ShaderNodeMix", label, data_type="VECTOR", clamp_factor=True)
        self.put(n.inputs[0], f)
        self.put(n.inputs[4], a)
        self.put(n.inputs[5], b)
        return n.outputs[1]

    def sep(self, c, label=None):
        n = self.new("ShaderNodeSeparateColor", label)
        self.put(n.inputs[0], c)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def sepxyz(self, v, label=None):
        n = self.new("ShaderNodeSeparateXYZ", label)
        self.put(n.inputs[0], v)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def xyz(self, x, y, z, label=None):
        n = self.new("ShaderNodeCombineXYZ", label)
        self.put(n.inputs[0], x)
        self.put(n.inputs[1], y)
        self.put(n.inputs[2], z)
        return n.outputs[0]

    def powc(self, c, e, label=None):
        n = self.new("ShaderNodeGamma", label)
        self.put(n.inputs[0], c)
        self.put(n.inputs[1], e)
        return n.outputs[0]

    def group(self, name, label=None, **ins):
        n = self.new("ShaderNodeGroup", label or name)
        n.node_tree = bpy.data.node_groups[name]
        n.width = 240
        for k, val in ins.items():
            self.put(n.inputs[k.replace("__", " ")], val)
        return n

    def smooth01(self, x):
        s = self.sat(x)
        a = self.m("MULTIPLY_ADD", s, -2.0, 3.0)
        b = self.m("MULTIPLY", s, s)
        return self.m("MULTIPLY", a, b)

    def attr(self, name, kind="VIEW_LAYER", label=None):
        return self.new("ShaderNodeAttribute", label or name, attribute_type=kind, attribute_name=name)

    def bundle(self, items, label=None):
        n = self.new("NodeCombineBundle", label)
        for name, typ, val in items:
            n.bundle_items.new(typ, name)
        for name, typ, val in items:
            self.put(n.inputs[name], val)
        return n.outputs[0]

    def unbundle(self, src, items, label=None):
        n = self.new("NodeSeparateBundle", label)
        for name, typ in items:
            n.bundle_items.new(typ, name)
        self.put(n.inputs[0], src)
        return {name: n.outputs[name] for name, typ in items}

    def switch(self, typ, cond, false, true, label=None):
        n = self.new("GeometryNodeSwitch", label, input_type=typ)
        self.put(n.inputs[0], cond)
        self.put(n.inputs[1], false)
        self.put(n.inputs[2], true)
        return n.outputs[0]

    def index_switch(self, typ, index, values, label=None):
        n = self.new("GeometryNodeIndexSwitch", label, data_type=typ)
        while len(n.index_switch_items) < len(values):
            n.index_switch_items.new()
        self.put(n.inputs[0], index)
        for i, val in enumerate(values):
            self.put(n.inputs[i + 1], val)
        return n.outputs[0]

    def closure(self, ins, outs, label=None):
        ci = self.new("NodeClosureInput", (label or "Closure") + " in")
        co = self.new("NodeClosureOutput", (label or "Closure") + " out")
        ci.pair_with_output(co)
        for name, typ in ins:
            co.input_items.new(typ, name)
        for name, typ in outs:
            co.output_items.new(typ, name)
        return ci, co

    def evaluate(self, clos, ins, outs, label=None):
        n = self.new("NodeEvaluateClosure", label)
        for name, typ, val in ins:
            n.input_items.new(typ, name)
        for name, typ in outs:
            n.output_items.new(typ, name)
        self.put(n.inputs[0], clos)
        for name, typ, val in ins:
            self.put(n.inputs[name], val)
        return {name: n.outputs[name] for name, typ in outs}


def tidy_group_inputs(tree):
    src = [n for n in tree.nodes if n.bl_idname == "NodeGroupInput"]
    if not src:
        return
    links = [l for l in tree.links if l.from_node in src]
    by_frame = {}
    for l in links:
        fr = l.to_node.parent
        by_frame.setdefault(fr, []).append(l)
    for fr, ls in by_frame.items():
        gi = tree.nodes.new("NodeGroupInput")
        gi.label = "Inputs"
        targets = [l.to_node for l in ls]
        xs = [getattr(n, "location_absolute", n.location)[0] for n in targets]
        ys = [getattr(n, "location_absolute", n.location)[1] for n in targets]
        if fr is not None:
            gi.parent = fr
        set_loc(gi, min(xs) - 200, sum(ys) / len(ys))
        for l in ls:
            name = l.from_socket.identifier
            to = l.to_socket
            out = next(s for s in gi.outputs if s.identifier == name)
            tree.links.remove(l)
            tree.links.new(out, to)
        for s in gi.outputs:
            s.hide = not s.is_linked
    for n in src:
        tree.nodes.remove(n)



def split_unbundles(tree):
    for src in [n for n in tree.nodes if n.bl_idname == "NodeSeparateBundle"]:
        feed = src.inputs[0].links[0].from_socket if src.inputs[0].is_linked else None
        uses = {}
        for out in src.outputs:
            for l in out.links:
                tn = l.to_node
                uses.setdefault(tn.parent, []).append((out.name, out.type, l.to_socket, tn))
        for fr, items in uses.items():
            n = tree.nodes.new("NodeSeparateBundle")
            n.label = src.label
            names = []
            for name, typ, _, _ in items:
                if name not in names:
                    names.append(name)
                    n.bundle_items.new({"VALUE": "FLOAT"}.get(typ, typ), name)
            targets = [t for _, _, _, t in items]
            items = [x[:3] for x in items]
            xs = [getattr(t, "location_absolute", t.location)[0] for t in targets]
            ys = [getattr(t, "location_absolute", t.location)[1] for t in targets]
            if fr is not None:
                n.parent = fr
            set_loc(n, min(xs) - 220, max(ys))
            if feed is not None:
                tree.links.new(feed, n.inputs[0])
            for name, typ, to in items:
                tree.links.new(n.outputs[name], to)
        tree.nodes.remove(src)


IO_NODES = ("NodeGroupInput", "NodeGroupOutput")
EXTRA_H = {"MATH": 36, "VECT_MATH": 14, "MIX": 60, "TEX_IMAGE": 200, "GROUP": 16, "ATTRIBUTE": 40, "UVMAP": 40,
           "NORMAL_MAP": 86, "VECT_TRANSFORM": 60, "SEPARATE_COLOR": 12, "COMBINE_COLOR": 12, "VALUE": 30,
           "RGB": 170, "MAP_UV": 64, "BLUR": 64, "SCALE": 44, "IMAGE": 170, "LIGHT_PATH": 0, "TEX_ENVIRONMENT": 200,
           "GAMMA": -32, "REPEAT_INPUT": -34, "REPEAT_OUTPUT": -32, "VERTEX_COLOR": 120, "VECTOR_ROTATE": 14,
           "BSDF_PRINCIPLED": -500}
EXTRA_ID = {"GeometryNodeSwitch": 12, "GeometryNodeIndexSwitch": 12, "GeometryNodeMenuSwitch": 12,
            "CompositorNodeImageInfo": 0, "ShaderNodeLightEvaluation": 12, "NodeEvaluateClosure": 16}
MAX_LABEL = 22
MIN_FRAME = 3


def _alive(n):
    try:
        return n.name is not None
    except ReferenceError:
        return False


def _loc(n):
    v = getattr(n, "location_absolute", None)
    return tuple(v) if v is not None else tuple(n.location)


def node_height(n):
    h = 36 + EXTRA_H.get(n.type, 0) + EXTRA_ID.get(n.bl_idname, 0)
    for s in n.outputs:
        if s.enabled and not s.hide:
            h += 22
    for s in n.inputs:
        if not s.enabled or s.hide:
            continue
        if s.is_linked or not hasattr(s, "default_value") or getattr(s, "hide_value", False):
            h += 22
        elif s.type == "VECTOR" and n.type != "GROUP":
            h += 90
        else:
            h += 24
    return h


def _iface_default(tree_of_group, name):
    if tree_of_group is None:
        return None
    for it in tree_of_group.interface.items_tree:
        if getattr(it, "in_out", None) == "INPUT" and it.name == name and hasattr(it, "default_value"):
            v = it.default_value
            return tuple(v) if hasattr(v, "__len__") and not isinstance(v, str) else v
    return None


def _same(a, b):
    if a is None or b is None:
        return False
    if isinstance(a, tuple) or isinstance(b, tuple):
        try:
            return all(abs(float(x) - float(y)) < 1e-6 for x, y in zip(a, b))
        except TypeError:
            return False
    try:
        return abs(float(a) - float(b)) < 1e-6
    except (TypeError, ValueError):
        return a == b


def hide_sockets(tree, keep_group_inputs=False):
    for n in tree.nodes:
        if n.type in ("FRAME", "REROUTE") or n.bl_idname == "NodeGroupOutput":
            continue
        if n.bl_idname == "NodeGroupInput":
            for s in n.outputs:
                s.hide = not s.is_linked
            continue
        if keep_group_inputs and n.type == "GROUP":
            continue
        outs = [s for s in n.outputs if s.enabled]
        if len(outs) > 1:
            for s in outs:
                s.hide = not s.is_linked
        if n.bl_idname in ("NodeSeparateBundle", "NodeEvaluateClosure"):
            for s in n.inputs:
                if not s.is_linked and s.type in ("BUNDLE", "CLOSURE"):
                    s.hide = False
        if n.type == "GROUP" and not keep_group_inputs:
            for s in n.inputs:
                if not s.is_linked and hasattr(s, "default_value"):
                    v = s.default_value
                    v = tuple(v) if hasattr(v, "__len__") and not isinstance(v, str) else v
                    if _same(v, _iface_default(n.node_tree, s.name)):
                        s.hide = True
                elif not s.is_linked and s.type in ("BUNDLE", "CLOSURE", "SHADER"):
                    s.hide = True


def _sections(tree, b):
    secs = []
    seen = set()
    for s in (b.sections if b else []):
        ns = [n for n in s["nodes"] if _alive(n) and n.name in tree.nodes and n.bl_idname not in IO_NODES]
        f = s["frame"] if s["frame"] is not None and _alive(s["frame"]) else None
        for n in ns:
            seen.add(n.name)
        secs.append({"frame": f, "nodes": ns})
    loose = [n for n in tree.nodes if n.type != "FRAME" and n.bl_idname not in IO_NODES and n.name not in seen]
    for n in loose:
        host = next((s for s in secs if s["frame"] is not None and n.parent == s["frame"]), None)
        if host is None and secs:
            x = _loc(n)[0]
            host = min(secs, key=lambda s: min((abs(_loc(m)[0] - x) for m in s["nodes"]), default=1e9))
        if host is None:
            host = {"frame": None, "nodes": []}
            secs.append(host)
        host["nodes"].append(n)
    return [s for s in secs if s["nodes"]]


def _drop_small_frames(tree, secs):
    for s in secs:
        f = s["frame"]
        real = [n for n in s["nodes"] if n.bl_idname not in IO_NODES and n.type != "REROUTE"]
        if f is not None and (len(real) < MIN_FRAME or not f.label):
            for n in s["nodes"]:
                if n.parent == f:
                    p = _loc(n)
                    n.parent = None
                    set_loc(n, *p)
            tree.nodes.remove(f)
            s["frame"] = None
    for f in [n for n in tree.nodes if n.type == "FRAME"]:
        if not any(m.parent == f for m in tree.nodes if m != f):
            tree.nodes.remove(f)


def _section_inputs(tree, secs):
    src = [n for n in tree.nodes if n.bl_idname == "NodeGroupInput"]
    if not src:
        return
    where = {}
    for i, s in enumerate(secs):
        for n in s["nodes"]:
            where[n.name] = i
    by = {}
    srcn = {n.name for n in src}
    keep = src[0]
    gl = [l for l in tree.links if l.from_node.name in srcn]
    for l in gl:
        tn = l.to_node.name
        i = where.get(tn, len(secs) - 1)
        by.setdefault(i, []).append((l.from_socket.identifier, l.to_socket, tn, l.from_node.name == keep.name))
    jobs = []
    for i, pairs in sorted(by.items()):
        byn = {}
        for ident, to, tn, own in pairs:
            byn.setdefault(tn, []).append((ident, to, own))
        chunks, cur, ids = [], [], set()
        for ps in byn.values():
            new = {p[0] for p in ps}
            if cur and len(ids | new) > GI_CAP:
                chunks.append(cur)
                cur, ids = [], set()
            cur += ps
            ids |= new
        if cur:
            chunks.append(cur)
        for k, ch in enumerate(chunks):
            jobs.append((i, k, ch))
    jobs.sort(key=lambda j: -len(j[2]))
    made = {}
    for n_job, (i, k, ch) in enumerate(jobs):
        reuse = n_job == 0
        gi = keep if reuse else tree.nodes.new("NodeGroupInput")
        if secs[i]["frame"] is not None:
            gi.parent = secs[i]["frame"]
        outs = {s.identifier: s for s in gi.outputs}
        for ident, to, own in ch:
            if reuse and own:
                continue
            tree.links.new(outs[ident], to)
        made[(i, k)] = gi
    for i in sorted({i for i, k, ch in jobs}):
        gis = [made[(i, k)] for k in sorted(k for j, k in made if j == i)]
        secs[i]["nodes"][0:0] = gis
    for n in src:
        if n != keep or not jobs:
            tree.nodes.remove(n)


def _merge_loose(secs):
    out = []
    for s in secs:
        if s["frame"] is None and out and out[-1]["frame"] is None:
            out[-1]["nodes"].extend(s["nodes"])
        else:
            out.append({"frame": s["frame"], "nodes": list(s["nodes"])})
    return out


BAND_COLS = 6
ASPECT = 1.7
COL_MAX = 1300.0
GI_CAP = 24


def _block(tree, s, gap, vgap, band_gap=90):
    every = [n for n in s["nodes"] if _alive(n)]
    framed = s["frame"] is not None
    inset = 40.0 if framed else 0.0
    top = 60.0 if framed else 0.0
    allnames = {n.name for n in every}
    att = {}
    for n in every:
        if n.bl_idname != "NodeGroupInput":
            continue
        to = {l.to_node.name for l in tree.links if l.from_node == n}
        if len(to) == 1:
            c = next(iter(to))
            if c in allnames and c not in att:
                att[c] = n
    hosted = {g.name for g in att.values()}
    ns = [n for n in every if n.name not in hosted]
    names = {n.name for n in ns}
    preds = {n.name: [l.from_node for l in tree.links if l.to_node == n and l.from_node.name in names] for n in ns}
    depth = {}

    def d(n, stack=()):
        if n.name in depth:
            return depth[n.name]
        if n.name in stack:
            return 0
        v = 0 if not preds[n.name] else 1 + max(d(p, stack + (n.name,)) for p in preds[n.name])
        depth[n.name] = v
        return v
    for n in ns:
        d(n)
    cols = {}
    for n in ns:
        cols.setdefault(depth[n.name], []).append(n)
    order = [cols[k] for k in sorted(cols)]
    per = BAND_COLS if len(order) > BAND_COLS + 1 else len(order)
    bands = [order[i:i + per] for i in range(0, len(order), per)]
    rel = {}
    by = top
    width = 0.0
    for band in bands:
        cx = inset
        bh = 0.0
        for col in band:
            col.sort(key=lambda n: (sum(rel[p.name][1] for p in preds[n.name] if p.name in rel) /
                                    max(1, len([p for p in preds[n.name] if p.name in rel])))
                     if any(p.name in rel for p in preds[n.name]) else 0.0)
            lead = max((att[n.name].width + 30.0 for n in col if n.name in att), default=0.0)
            y = by
            cw = 0.0
            for n in col:
                gi = att.get(n.name)
                nh = max(node_height(n), node_height(gi) if gi else 0.0) + vgap
                if y > by and y - by + nh > COL_MAX:
                    cx += cw + gap
                    y, cw = by, 0.0
                rel[n.name] = (cx + lead, y)
                if gi is not None:
                    rel[gi.name] = (cx + lead - gi.width - 30.0, y)
                y += nh
                cw = max(cw, lead + n.width)
                bh = max(bh, y - by)
            cx += cw + gap
        width = max(width, cx - gap + inset)
        by += bh + band_gap
    height = by - band_gap + (30.0 if framed else 0.0)
    return every, rel, width, height


def _pack(blocks, limit, colh, sec_gap, row_gap, stack_gap=90):
    x = y0 = row_h = cy = cw = width = 0.0
    spots = []
    for ns, rel, w, h in blocks:
        if cy > 0.0 and cy + h > colh:
            x += cw + sec_gap
            cy = cw = 0.0
        if x > 0.0 and cy == 0.0 and x + w > limit:
            y0 += row_h + row_gap
            x = row_h = 0.0
        spots.append((x, y0 + cy))
        cy += h + stack_gap
        cw = max(cw, w)
        row_h = max(row_h, cy - stack_gap)
        width = max(width, x + cw)
    return spots, width, y0 + row_h


def _material_order(tree, secs):
    def out(s):
        names = {n.name for n in s["nodes"]}
        return sum(1 for l in tree.links if l.from_node.name in names and l.to_node.name not in names)
    sinks = [s for s in secs if any(n.type in ("GROUP", "OUTPUT_MATERIAL") for n in s["nodes"])]
    rest = sorted([s for s in secs if s not in sinks], key=out)
    if sinks and all(s["frame"] is None for s in sinks):
        sinks = [{"frame": None, "nodes": [n for s in sinks for n in s["nodes"]]}]
    else:
        sinks.sort(key=out, reverse=True)
    return rest + sinks


def _arrange(tree, secs, go, gap=60, sec_gap=120, vgap=26, row_gap=140, row=False):
    blocks = [_block(tree, s, gap, vgap) for s in secs if any(_alive(n) for n in s["nodes"])]
    if not blocks:
        return
    places = []
    if row:
        x = 0.0
        for ns, rel, w, h in blocks:
            for n in ns:
                rx, ry = rel[n.name]
                places.append((n, x + rx, -ry))
            x += w + sec_gap
        set_locs(tree, places)
        return
    lo = max(w for _, _, w, _ in blocks)
    hi = sum(w + sec_gap for _, _, w, _ in blocks)
    hmax = max(h for _, _, _, h in blocks)
    used = sum(w * h for _, _, w, h in blocks)
    best = None
    for j in range(8):
        colh = hmax * (1.0 + 0.25 * j) if j else 0.0
        for i in range(31):
            spots, w, h = _pack(blocks, lo + (hi - lo) * i / 30.0, colh, sec_gap, row_gap)
            score = abs((w + 300.0) / max(h, 1.0) - ASPECT) / ASPECT + 0.6 * (1.0 - used / max(w * h, 1.0))
            if best is None or score < best[0] - 0.01:
                best = (score, spots)
    spots = best[1]
    for (ns, rel, w, h), (x, y) in zip(blocks, spots):
        for n in ns:
            rx, ry = rel[n.name]
            places.append((n, x + rx, -(y + ry)))
    if go is not None and _alive(go):
        (ns, rel, w, h), (x, y) = blocks[-1], spots[-1]
        places.append((go, x + w + gap, -(y + 60.0)))
    set_locs(tree, places)


def organize(tree, b=None, go=None, material=False):
    if b is not None:
        b.end_frame()
    secs = _sections(tree, b)
    _drop_small_frames(tree, secs)
    secs = _merge_loose(secs)
    if not material:
        _section_inputs(tree, secs)
    for n in tree.nodes:
        if n.type != "FRAME" and len(n.label) > MAX_LABEL:
            n.label = ""
    hide_sockets(tree, keep_group_inputs=material)
    if go is None:
        go = next((n for n in tree.nodes if n.bl_idname == "NodeGroupOutput"), None)
    if material:
        secs = _material_order(tree, secs)
    _arrange(tree, secs, go, row=material)


BUS_SKIP = ("NodeGroupInput", "NodeGroupOutput", "NodeClosureInput", "NodeClosureOutput", "GeometryNodeRepeatInput",
            "GeometryNodeRepeatOutput", "NodeCombineBundle", "NodeSeparateBundle")
BUS_TYPES = {"VALUE": "FLOAT", "RGBA": "RGBA", "VECTOR": "VECTOR", "INT": "INT", "BOOLEAN": "BOOLEAN"}


def _frame_of(n):
    f = n.parent
    while f is not None and f.parent is not None:
        f = f.parent
    return f


def auto_bundle(tree, b):
    order = {}
    for i, s in enumerate(b.sections):
        if s["frame"] is not None:
            order[s["frame"].name] = i
    links = []
    for l in tree.links:
        a, c = l.from_node, l.to_node
        if a.bl_idname in BUS_SKIP or c.bl_idname in BUS_SKIP or l.from_socket.type not in BUS_TYPES:
            continue
        fa, fc = _frame_of(a), _frame_of(c)
        if fa is None or fc is None or fa == fc:
            continue
        links.append((l.from_socket, l.to_socket, fa, fc, a.label))
    by_src = {}
    for fs, ts, fa, fc, al in links:
        by_src.setdefault(fa.name, []).append((fs, ts, fa, fc, al))
    for src, items in by_src.items():
        socks, seen, label_of = [], set(), {}
        for fs, ts, fa, fc, al in items:
            p = fs.as_pointer()
            if p not in seen:
                seen.add(p)
                socks.append(fs)
                label_of[p] = al
        items = [x[:4] for x in items]
        if len(socks) < 2 and len({fc.name for _, _, _, fc in items}) < 2:
            continue
        fa = items[0][2]
        names, used = {}, set()
        for s in socks:
            base = re.sub(r"[^A-Za-z0-9 ]+", " ", label_of[s.as_pointer()] or s.name or "v").strip()[:18].strip() or "v"
            nm, k = base, 2
            while nm in used:
                nm, k = "%s %d" % (base, k), k + 1
            used.add(nm)
            names[s.as_pointer()] = nm
        cb = tree.nodes.new("NodeCombineBundle")
        cb.label = (fa.label or "values")[:18]
        cb.parent = fa
        for s in socks:
            cb.bundle_items.new(BUS_TYPES[s.type], names[s.as_pointer()])
        for s in socks:
            tree.links.new(s, cb.inputs[names[s.as_pointer()]])
        for sec in b.sections:
            if sec["frame"] is not None and sec["frame"].name == fa.name:
                sec["nodes"].append(cb)
        by_dst = {}
        for fs, ts, _, fc in items:
            by_dst.setdefault(fc.name, (fc, []))[1].append((fs, ts))
        for dst, (fc, pairs) in by_dst.items():
            sb = tree.nodes.new("NodeSeparateBundle")
            sb.label = cb.label
            sb.parent = fc
            need = []
            for fs, ts in pairs:
                nm = names[fs.as_pointer()]
                if nm not in need:
                    need.append(nm)
                    sb.bundle_items.new(BUS_TYPES[fs.type], nm)
            tree.links.new(cb.outputs[0], sb.inputs[0])
            for fs, ts in pairs:
                tree.links.new(sb.outputs[names[fs.as_pointer()]], ts)
            for sec in b.sections:
                if sec["frame"] is not None and sec["frame"].name == fc.name:
                    sec["nodes"].insert(0, sb)


BARRIER_TYPES = ("VALUE", "RGBA", "VECTOR")
BARRIER_SKIP = tuple("Use Material %d" % k for k in range(2, 6))
BARRIER_LOG = {}


def value_barrier(tree, b, skip=BARRIER_SKIP, groups=True):
    gis = {n.name for n in tree.nodes if n.bl_idname == "NodeGroupInput"}
    todo = [(l, l.from_socket, l.to_socket, l.to_node) for l in tree.links
            if l.from_node.name in gis and l.from_socket.type in BARRIER_TYPES and l.from_socket.name not in skip
            and (groups or l.to_node.type != "GROUP")]
    b.new_frame("Values: + dynamic zero (no constant folding, value changes never recompile)", rows=2,
                color=(0.2, 0.2, 0.2))
    geo = b.new("ShaderNodeNewGeometry")
    z = b.m("LESS_THAN", geo.outputs["Backfacing"], geo.outputs["Backfacing"], label="dynamic zero")
    b.end_frame()
    b.sections.insert(0, b.sections.pop())
    adds, kept = {}, []
    for l, fs, ts, tn in todo:
        if ts.type not in BARRIER_TYPES:
            kept.append("%s -> %s.%s" % (fs.name, tn.label or tn.name, ts.name))
            continue
        fr = tn.parent
        x, y = _loc(tn)
        key = fr.name if fr is not None else ""
        k = (key, fs.identifier)
        if k not in adds:
            if fs.type == "VALUE":
                n = tree.nodes.new("ShaderNodeMath")
                tree.links.new(fs, n.inputs[0])
                tree.links.new(z, n.inputs[1])
            elif fs.type == "VECTOR":
                n = tree.nodes.new("ShaderNodeVectorMath")
                tree.links.new(fs, n.inputs[0])
                tree.links.new(z, n.inputs[1])
            else:
                n = tree.nodes.new("ShaderNodeMix")
                n.data_type = "RGBA"
                n.blend_type = "ADD"
                n.clamp_factor = False
                n.inputs[0].default_value = 1.0
                tree.links.new(fs, n.inputs[6])
                tree.links.new(z, n.inputs[7])
            n.label = (fs.name or "value")[:MAX_LABEL]
            n.parent = fr
            set_loc(n, x - 180, y)
            adds[k] = next(o for o in n.outputs if o.enabled)
        tree.links.new(adds[k], ts)
    BARRIER_LOG[tree.name] = {"adds": len(adds), "zeros": 1, "kept": kept}
    return kept


_SWAP = {}


def fresh_group(name, kind="ShaderNodeTree"):
    g = bpy.data.node_groups.get(name)
    if g is not None and g.bl_idname == kind and g.users > int(g.use_fake_user):
        tmp = bpy.data.node_groups.new(name[:50] + " (building)", kind)
        _SWAP[tmp.as_pointer()] = name
        return tmp
    if g is not None and g.bl_idname != kind:
        g.name = name[:50] + " (old)"
        g = None
    if g is not None:
        bpy.data.node_groups.remove(g)
    return bpy.data.node_groups.new(name, kind)


def commit_group(g):
    name = _SWAP.pop(g.as_pointer(), None)
    if name is None:
        return g
    old = bpy.data.node_groups.get(name)
    if old is not None and old != g:
        old.user_remap(g)
        bpy.data.node_groups.remove(old)
    g.name = name
    return g


def commit_all():
    for ptr, name in list(_SWAP.items()):
        g = next((x for x in bpy.data.node_groups if x.as_pointer() == ptr), None)
        if g is None:
            _SWAP.pop(ptr, None)
        else:
            commit_group(g)


def sock(g, name, io, typ, default=None, parent=None, lo=None, hi=None):
    s = g.interface.new_socket(name=name, in_out=io, socket_type=typ, parent=parent)
    if default is not None and hasattr(s, "default_value"):
        if typ == "NodeSocketColor" and len(default) == 3:
            default = (default[0], default[1], default[2], 1.0)
        s.default_value = default
    if lo is not None and hasattr(s, "min_value"):
        s.min_value = lo
    if hi is not None and hasattr(s, "max_value"):
        s.max_value = hi
    return s


def place_io(g, b, y=0):
    b.end_frame()
    gi = g.nodes.new("NodeGroupInput")
    go = g.nodes.new("NodeGroupOutput")
    set_loc(gi, -400, y)
    set_loc(go, b.next_x + 100, y)
    return gi, go
