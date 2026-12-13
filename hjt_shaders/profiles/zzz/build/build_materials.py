import bpy
import hashlib
import json
import os
import re

AGENT = globals().get("AGENT", "Ellen")
FORCE = bool(globals().get("FORCE", False))
BUILD_KEY = globals().get("BUILD_KEY", "") + "g3"
ROOT = MODEL_DIR
MATS = os.path.join(ROOT, "Materials")
pngs = {}
for dp, dn, fn in os.walk(ROOT):
    if "_trident_textures" in dp:
        continue
    for f in fn:
        if f.lower().endswith(".png"):
            pngs[os.path.splitext(f)[0]] = os.path.join(dp, f)
SHARED_DIR = os.path.join(DATA, "shared")
CHAR_DIR = globals().get("CHAR_DIR") or os.path.join(DATA, "characters", AGENT)
for ext in (".png", ".exr", ".hdr"):
    for d in (SHARED_DIR, CHAR_DIR):
        for dp, dn, fn in os.walk(d):
            for f in fn:
                if f.lower().endswith(ext):
                    pngs[os.path.splitext(f)[0]] = os.path.join(dp, f)
SIG = next((p for p in (os.path.join(ROOT, "Materials", "signature_weapon.json"), os.path.join(CHAR_DIR, "signature_weapon.json"), globals().get("SIG_PATH") or "")
            if os.path.exists(p)), None)
SIG_DATA = json.load(open(SIG, encoding="utf-8")) if SIG else {}
if SIG:
    with open(SIG, "rb") as fh:
        BUILD_KEY = BUILD_KEY + hashlib.sha1(fh.read()).hexdigest()[:8]


DYE_PATH = os.path.join(DATA, "npc", "NpcPartOverrideInfosTable.json")
DYE = {}
if os.path.exists(DYE_PATH):
    with open(DYE_PATH, "rb") as fh:
        raw = fh.read()
    BUILD_KEY = BUILD_KEY + hashlib.sha1(raw).hexdigest()[:8]
    for e in json.loads(raw.decode("utf-8-sig")).get("PartOverrideInfoList", []):
        DYE[int(e["id"])] = e
JSON_INDEX = {f.lower(): f for f in os.listdir(MATS)} if os.path.isdir(MATS) else {}


def find_json(name):
    base = name.split(".")[0]
    cands = [(base, 0)]
    m = re.match(r"^(.*)_(\d{7})$", base)
    if m:
        cands.append((m.group(1), int(m.group(2))))
    for stem, cid in cands:
        hit = JSON_INDEX.get((stem + ".json").lower())
        if hit:
            return os.path.join(MATS, hit), cid
    return None, 0


def dye_colors(sp, cid):
    out = {}
    for c in "RGBA":
        v = sp["m_Colors"].get("_%sChannelColor" % c)
        if v:
            out[c] = (v["r"], v["g"], v["b"])
    e = DYE.get(cid) if cid else None
    if e:
        flags = list(e.get("overrideColorArray") or []) + [True] * 4
        for i, c in enumerate("RGBA"):
            col = e.get(c.lower() + "Color")
            if col and flags[i]:
                out[c] = (col["r"] / 255.0, col["g"] / 255.0, col["b"] / 255.0)
    return out


MAT_OBJS = {}
for _o in bpy.data.collections[AGENT].all_objects if AGENT in bpy.data.collections else ():
    if _o.type == "MESH":
        for _m in _o.data.materials:
            if _m:
                MAT_OBJS.setdefault(_m.name, set()).add(_o.name.lower())


def signature_for(name):
    names = [mat_base(name).lower()] + sorted(MAT_OBJS.get(name, ()))
    out = {}
    for o in SIG_DATA.get("material_overrides", []):
        r = (o.get("renderer") or "").lower()
        if r and any(r in n for n in names):
            out.setdefault(o.get("layer", "secondary"), o)
    return out


def _col4(c, d):
    c = c if c is not None else d
    if isinstance(c, dict):
        c = (c.get("r", 1.0), c.get("g", 1.0), c.get("b", 1.0))
    return (float(c[0]), float(c[1]), float(c[2]), 1.0)


def _vec4(v, d):
    if isinstance(v, dict):
        v = (v.get("r", v.get("x", 0.0)), v.get("g", v.get("y", 0.0)), v.get("b", v.get("z", 0.0)), v.get("a", v.get("w", 0.0)))
    v = list(v) if v is not None else list(d)
    return [float(x) for x in (v + [0.0] * 4)[:4]]


def _maps(t, b, label, slots):
    ins = [(uv, "VECTOR") for uv, _, _, _ in slots]
    outs = []
    for _, out, _, alpha in slots:
        outs.append((out, "RGBA"))
        if alpha:
            outs.append((out + " Alpha", "FLOAT"))
    ci, cc = b.closure(ins, outs, label)
    for uv, out, (img, default), alpha in slots:
        cc.inputs[out].default_value = default
        if alpha:
            cc.inputs[out + " Alpha"].default_value = default[3]
        if img:
            n = b.new("ShaderNodeTexImage", label + " " + out.lower(), image=img, interpolation="Linear", extension="REPEAT")
            t.links.new(ci.outputs[uv], n.inputs[0])
            t.links.new(n.outputs["Color"], cc.inputs[out])
            if alpha:
                t.links.new(n.outputs["Alpha"], cc.inputs[out + " Alpha"])
    return cc.outputs[0]


def _st(g, pre, st):
    if st:
        g.inputs[pre + " Scale"].default_value = (st[0], st[1], 0.0)
        g.inputs[pre + " Offset"].default_value = (st[2], st[3], 0.0)


def _glow_secondary(t, g, b, ov, fl, co):
    white = (1.0, 1.0, 1.0, 1.0)
    timg = load_image(ov["tex"], "sRGB") if ov.get("tex") else None
    mimg = load_image(ov["mask"], "sRGB") if ov.get("mask") else None
    t.links.new(_maps(t, b, "W-Engine glow", [("Tex UV", "Tex", (timg, white), False), ("Mask UV", "Mask", (mimg, white), False)]),
                g.inputs["Glow Maps"])
    g.inputs["Glow Color"].default_value = _col4(ov.get("color"), (1.0, 1.0, 1.0))
    g.inputs["Glow Color 2"].default_value = _col4(ov.get("color2"), co.get("_MatCapColorTintFx") or (1.0, 1.0, 1.0))
    two = ov.get("two_colors")
    g.inputs["Glow Two Colors"].default_value = bool(two if two is not None else fl.get("_MatCapUSpeedFx", 0.0) > 0.5)
    follow = ov.get("mask_follows_tex_uv")
    g.inputs["Glow Mask Follows Tex UV"].default_value = bool(follow if follow is not None else fl.get("_MatCapBumpScaleFx", 1.0) > 0.5)
    g.inputs["Glow Mask UV2"].default_value = not bool(ov.get("uv2"))
    g.inputs["Glow Tex RGB"].default_value = bool(ov.get("tex_rgb"))
    g.inputs["Glow UV2"].default_value = bool(ov.get("uv2"))
    g.inputs["Glow Multiply Albedo"].default_value = bool(ov.get("multiply_albedo"))
    g.inputs["Glow Mask Channel"].default_value = int(ov.get("mask_channel", 0))
    g.inputs["Glow Blend Mode"].default_value = int(ov.get("blend_mode", 0 if ov.get("additive", True) else 2))
    _st(g, "Glow Tex", ov.get("tex_st"))
    _st(g, "Glow Mask", ov.get("mask_st"))
    for sock_name, key in (("Glow Tex Speed", "tex_speed"), ("Glow Mask Speed", "mask_speed")):
        sp = ov.get(key)
        if sp:
            g.inputs[sock_name].default_value = (sp[0], sp[1], 0.0)
    return bool(mimg)


def _glow_special(t, g, b, ov, fl, co):
    white = (1.0, 1.0, 1.0, 1.0)
    timg = load_image(ov["tex"], "sRGB") if ov.get("tex") else None
    mimg = load_image(ov["mask"], "sRGB") if ov.get("mask") else None
    t.links.new(_maps(t, b, "W-Engine glow B", [("Tex UV", "Tex", (timg, white), False), ("Mask UV", "Mask", (mimg, white), False)]),
                g.inputs["Glow B Maps"])
    m1 = _vec4(ov.get("merge1"), _vec4(co.get("_SpecialWeaponMergeParam01"), (0.0, 0.0, 1.0, 0.0)))
    m2 = _vec4(ov.get("merge2"), _vec4(co.get("_SpecialWeaponMergeParam02"), (0.0, 0.0, 0.0, 0.0)))
    sp = _vec4(ov.get("speed"), _vec4(co.get("_SpecialWeaponEmissionTexSpeed"), (0.0, 0.0, 0.0, 0.0)))
    g.inputs["Glow B"].default_value = True
    g.inputs["Glow B Color"].default_value = _col4(ov.get("color"), (1.0, 1.0, 1.0))
    g.inputs["Glow B Color 2"].default_value = _col4(ov.get("color2"), co.get("_SpecialWeaponEmissionColor2") or (1.0, 1.0, 1.0))
    g.inputs["Glow B UV2"].default_value = m1[0] > 0.5
    g.inputs["Glow B Tex RGB"].default_value = m1[1] >= 0.5
    g.inputs["Glow B Multiply Albedo"].default_value = m1[2] > 0.5
    g.inputs["Glow B Mask Channel"].default_value = int(round(m1[3]))
    g.inputs["Glow B Mask UV2"].default_value = m2[0] > 0.5
    g.inputs["Glow B Two Colors"].default_value = m2[1] > 0.5
    g.inputs["Glow B Blend Mode"].default_value = int(round(m2[3]))
    _st(g, "Glow B Tex", ov.get("tex_st"))
    _st(g, "Glow B Mask", ov.get("mask_st"))
    g.inputs["Glow B Tex Speed"].default_value = (sp[0], sp[1], 0.0)
    g.inputs["Glow B Mask Speed"].default_value = (sp[2], sp[3], 0.0)
    return bool(mimg or timg)


def _glow_screen(t, g, b, ov, fl, co):
    timg = load_image(ov["tex"], "sRGB") if ov.get("tex") else None
    mimg = load_image(ov["mask"], "sRGB") if ov.get("mask") else None
    t.links.new(_maps(t, b, "W-Engine screen", [("Tex UV", "Tex", (timg, (0.5, 0.5, 0.5, 0.5)), True),
                                                ("Mask UV", "Mask", (mimg, (1.0, 1.0, 1.0, 1.0)), False)]),
                g.inputs["Screen Maps"])
    g.inputs["Screen Image"].default_value = True
    g.inputs["Screen Color"].default_value = _col4(ov.get("color"), (1.0, 1.0, 1.0))
    g.inputs["Screen Color Alpha"].default_value = float(ov.get("alpha", 1.0))
    mul = ov.get("multiply")
    g.inputs["Screen Multiply"].default_value = bool(mul if mul is not None else fl.get("_MultiplySrcColor", 0.0) > 0.5)
    muv = ov.get("mask_uv2")
    g.inputs["Screen Mask UV2"].default_value = bool(muv if muv is not None else fl.get("_ScreenMaskUV", 0.0) > 0.5)
    _st(g, "Screen Tex", ov.get("tex_st"))
    _st(g, "Screen Mask", ov.get("mask_st"))
    mv = _vec4(ov.get("uv_move"), _vec4(co.get("_ScreenImageUvMove"), (0.0, 0.0, 0.0, 0.0)))
    g.inputs["Screen UV Move"].default_value = (mv[0], mv[1], 0.0)
    ss = ov.get("screen_scale")
    g.inputs["Screen Scale"].default_value = bool(ss if ss is not None else fl.get("_ScreenScale", 0.0) > 0.5)
    bl = ov.get("blink")
    g.inputs["Screen Blink"].default_value = bool(bl if bl is not None else fl.get("_Blink", 0.0) > 0.5)
    g.inputs["Screen Blink Frequency"].default_value = float(ov.get("blink_frequency", fl.get("_BlinkFrequency", 1.0)))
    bo = _vec4(ov.get("blink_opacity"), _vec4(co.get("_BlinkOpacity"), (0.0, 1.0, 0.0, 0.0)))
    g.inputs["Screen Blink Min"].default_value = bo[0]
    g.inputs["Screen Blink Max"].default_value = bo[1]
    return True


def _tex(tx, slot):
    ent = tx.get(slot) or {}
    t = ent.get("m_Texture") or {}
    if t.get("IsNull") or not t.get("Name"):
        return None, [1.0, 1.0, 0.0, 0.0]
    s = ent.get("m_Scale") or {}
    o = ent.get("m_Offset") or {}
    return t["Name"], [float(s.get("X", 1.0)), float(s.get("Y", 1.0)), float(o.get("X", 0.0)), float(o.get("Y", 0.0))]


def material_layers(fl, co, tx):
    out = {}
    if fl.get("_SecondaryEmission", 0.0) >= 0.5:
        t, tst = _tex(tx, "_SecondaryEmissionTex")
        m, mst = _tex(tx, "_SecondaryEmissionMaskTex")
        sp = _vec4(co.get("_SecondaryEmissionTexSpeed"), (0.0, 0.0, 0.0, 0.0))
        out["secondary"] = {"tex": t, "mask": m, "tex_st": tst, "mask_st": mst, "always": True,
                            "color": _col4(co.get("_SecondaryEmissionColor"), (1.0, 1.0, 1.0))[:3],
                            "tex_rgb": fl.get("_SecondaryEmissionChannel", 0.0) >= 0.5,
                            "mask_channel": int(fl.get("_SecondaryEmissionMaskChannel", 0.0)),
                            "uv2": fl.get("_SecondaryEmissionUseUV2", 0.0) > 0.5,
                            "multiply_albedo": fl.get("_MultiplyAlbedo", 1.0) > 0.5,
                            "blend_mode": int(round(fl.get("_MatCapFX", 0.0))), "tex_speed": sp[:2], "mask_speed": sp[2:]}
    if fl.get("_SpecialWeaponEmission", 0.0) >= 0.5:
        t, tst = _tex(tx, "_SpecialWeaponEmissionTex")
        m, mst = _tex(tx, "_SpecialWeaponEmissionMaskTex")
        out["special"] = {"tex": t, "mask": m, "tex_st": tst, "mask_st": mst, "always": True,
                          "color": _col4(co.get("_SpecialWeaponEmissionColor"), (1.0, 1.0, 1.0))[:3]}
    if fl.get("_ScreenImage", 0.0) >= 0.5:
        t, tst = _tex(tx, "_ScreenTex")
        m, mst = _tex(tx, "_ScreenMask")
        c = co.get("_ScreenColor") or {"r": 1.0, "g": 1.0, "b": 1.0, "a": 1.0}
        out["screen"] = {"tex": t, "mask": m, "tex_st": tst, "mask_st": mst, "always": True,
                         "color": _col4(c, (1.0, 1.0, 1.0))[:3], "alpha": float(c.get("a", 1.0)) if isinstance(c, dict) else 1.0}
    return out


GLOW_LAYERS = (("secondary", "W-Engine Glow", _glow_secondary, "Glow Always"),
               ("special", "W-Engine Glow B", _glow_special, "Glow B Always"),
               ("screen", "W-Engine Screen Image", _glow_screen, "Screen Always"))


def build_glow(t, g, b, ovs, fl, co):
    for key, frame, fn, always in GLOW_LAYERS:
        ov = ovs.get(key)
        if not ov:
            continue
        b.new_frame(frame if not ov.get("always") else frame.replace("W-Engine", "Material"), rows=3, color=(0.25, 0.2, 0.12), colw=320)
        fn(t, g, b, ov, fl, co)
        g.inputs[always].default_value = bool(ov.get("always"))
    g.inputs["W-Engine Glow"].default_value = bool(bpy.data.collections[AGENT].get("zzz_wengine_on", 0))
    return True

PER = {"Shallow Color": "_ShallowColor", "Shadow Color": "_ShadowColor", "Albedo Smoothness": "_AlbedoSmoothness",
       "Specular Color": "_SpecularColor", "Toon Specular": "_ToonSpecular", "Specular Range": "_SpecularRange",
       "Model Size": "_ModelSize", "Emission Color": "_EmissionColor", "Rim Glow Light Color": "_RimGlowLightColor",
       "MatCap Tint": "_MatCapColorTint", "MatCap Color Burst": "_MatCapColorBurst", "MatCap Alpha Burst": "_MatCapAlphaBurst",
       "MatCap Blend Mode": "_MatCapBlendMode", "MatCap Refract": "_MatCapRefract", "MatCap Refract Depth": "_RefractDepth",
       "MatCap U Speed": "_MatCapUSpeed", "MatCap V Speed": "_MatCapVSpeed",
       "Highlight Shape": "_HighlightShape", "Shape Softness": "_ShapeSoftness"}
SINGLE = {"Bump Scale": "_BumpScale", "Metallic": "_Metallic", "Glossiness": "_Glossiness",
          "Spec Intensity": "_SpecIntensity", "Skin Mat Id": "_SkinMatId", "Use MatCap Mask": "_UseMatCapMask",
          "Receive Shadows": "_ReceiveShadows", "Shadow Normal Bias": "_ShadowNormalBias"}
SH_FACE = "NapAvatarStandardFace"
SH_EYE = "NapAvatarStandardEye"
SH_PROXY = "NapStencilShadowCaster"
SH_SCREEN = "NapAvatarScreen"
SH_SCREEN_GROUP = "ZZZ Screen"
SH_SCENE = ("Lit",)
SH_SCENE_GROUP = "ZZZ Scene PBR"
SH_WEAPON = "Weapon"
SH_WEAPON_GROUP = "ZZZ Weapon"
SLOTS = [("_MainTex", "Albedo", "sRGB"), ("_LightTex", "LightTex", "Non-Color"),
         ("_OtherDataTex", "OtherData", "Non-Color"), ("_OtherDataTex2", "OtherData2", "Non-Color")]


PNG_LOWER = {k.lower(): k for k in pngs}


def tex_key(name):
    if not name:
        return None
    if name in pngs:
        return name
    if name.lower() in PNG_LOWER:
        return PNG_LOWER[name.lower()]
    if any(i.packed_file and os.path.splitext(i.name)[0].lower() == name.lower() for i in bpy.data.images):
        return name
    return None


def fix_textures(js):
    envs = ((js or {}).get("m_SavedProperties") or {}).get("m_TexEnvs")
    if not isinstance(envs, dict):
        return js
    for ent in envs.values():
        t = (ent or {}).get("m_Texture") or {}
        if t.get("IsNull"):
            continue
        hit = tex_key(t.get("Name"))
        if hit:
            t["Name"] = hit
            continue
        alt = tex_key(t.get("Original"))
        if alt:
            t["Name"] = alt
            t["Baked"] = False
        else:
            t["Missing"] = True
    return js


def load_image(name, cs):
    name = tex_key(name) or name
    p = pngs.get(name)
    img = None
    if not (p and p.lower().endswith(".exr")):
        img = next((i for i in bpy.data.images if i.packed_file and os.path.splitext(i.name)[0] == name), None)
    if not img:
        if not p:
            return None
        img = bpy.data.images.load(p, check_existing=True)
    img.colorspace_settings.name = cs
    img.alpha_mode = "CHANNEL_PACKED"
    return img


def is_seethrough(name):
    return mat_base(name).endswith("_Hair_T") or mat_base(name).endswith("_Hair_Pro_T")


def capture_custom(t):
    g = next((n for n in t.nodes if n.type == "GROUP" and n.node_tree and n.node_tree.name == "ZZZ Avatar Standard"), None)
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
            fn = fs.node
            if fn.type == "TEX_IMAGE" and fn.image:
                src = (fn.image.name, fn.interpolation, fn.extension, fs.name)
        keep[s.name] = (val, src)
    return keep


def restore_custom(t, g, keep, b):
    if not keep:
        return
    b.new_frame("Custom Emission", rows=1, color=(0.25, 0.15, 0.2), colw=320)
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
            key = src[:3]
            n = made.get(key)
            if not n:
                n = b.new("ShaderNodeTexImage", "Custom emission texture", image=bpy.data.images[src[0]], interpolation=src[1], extension=src[2])
                made[key] = n
            t.links.new(n.outputs[src[3]], s)


def build(mat, js):
    shader = shader_name(js)
    see = is_seethrough(mat.name)
    is_eye = shader == SH_EYE
    is_face = shader == SH_FACE or is_eye
    no_lighttex = shader in (SH_FACE, SH_EYE)
    spec_on = 0.0 if no_lighttex else 1.0
    sp = js["m_SavedProperties"]
    fl = sp["m_Floats"]
    co = sp["m_Colors"]
    tx = sp["m_TexEnvs"]
    mat.use_nodes = True
    t = mat.node_tree
    custom = capture_custom(t)
    t.nodes.clear()
    b = B(t, -1400, 500)
    b.rowh = 300
    b.new_frame("Textures", rows=3, color=(0.25, 0.2, 0.15), colw=320)
    imgs = {}
    for key, sock_name, cs in SLOTS:
        ent = tx.get(key)
        if not ent or ent["m_Texture"]["IsNull"]:
            continue
        if sock_name == "LightTex" and no_lighttex:
            continue
        img = load_image(ent["m_Texture"]["Name"], cs)
        if not img:
            continue
        n = b.new("ShaderNodeTexImage", key, image=img, interpolation="Linear")
        imgs[sock_name] = n
    b.new_frame("", rows=1, color=(0.15, 0.2, 0.25), colw=320)
    g = b.new("ShaderNodeGroup", "ZZZ Avatar Standard")
    g.node_tree = bpy.data.node_groups["ZZZ Avatar Standard"]
    g.width = 300
    c = co.get("_Color")
    if c:
        g.inputs["Color"].default_value = (c["r"], c["g"], c["b"], 1.0)
    for s, k in SINGLE.items():
        if k in fl:
            g.inputs[s].default_value = fl[k]
    for s, k in PER.items():
        for i in range(1, 6):
            key = k if i == 1 else "%s%d" % (k, i)
            sock = g.inputs["%s %d" % (s, i)]
            if sock.type == "RGBA" and key in co:
                v = co[key]
                sock.default_value = (v["r"], v["g"], v["b"], 1.0)
            elif sock.type == "VALUE" and key in fl:
                sock.default_value = fl[key]
    for i in range(1, 6):
        oc = co.get("_OutlineColor" if i == 1 else "_OutlineColor%d" % i)
        if oc:
            g.inputs["Outline Color %d" % i].default_value = (oc["r"], oc["g"], oc["b"], 1.0)
            g.inputs["Outline Albedo %d" % i].default_value = oc["a"]
    g.inputs["Outline Width"].default_value = fl.get("_OutlineWidth", 1.0)
    g.inputs["Outline Z Offset"].default_value = fl.get("_MaxOutlineZOffset", 0.001)
    for i in range(1, 6):
        rp = co.get("_RefractParam" if i == 1 else "_RefractParam%d" % i)
        if rp:
            g.inputs["MatCap Refract Scale %d" % i].default_value = (rp["r"], rp["g"], 0.0)
            g.inputs["MatCap Refract Offset %d" % i].default_value = (rp["b"], rp["a"], 0.0)
    for sock_name, n in imgs.items():
        t.links.new(n.outputs["Color"], g.inputs[sock_name])
    g.inputs["Specular"].default_value = bool(spec_on)
    is_trans = shader.endswith("Transparent") or is_eye
    g.inputs["Transparent"].default_value = is_trans or see
    g.inputs["See Through"].default_value = see
    mat["zzz_seethrough"] = 1 if see and not is_trans else 0
    g.inputs["Additive"].default_value = is_trans and fl.get("_Surface", 0.0) > 0.5
    mat.surface_render_method = "BLENDED" if is_trans else "DITHERED"
    if hasattr(mat, "use_transparency_overlap"):
        mat.use_transparency_overlap = True
    g.inputs["Emission"].default_value = fl.get("_Emission", 0.0) > 0.5
    g.inputs["Rim"].default_value = fl.get("_RimGlow", 1.0) > 0.5 and bool(bpy.data.collections[AGENT].get("zzz_rim_on", 0))
    if is_face:
        ent = tx.get("_LightTex")
        img = load_image(ent["m_Texture"]["Name"], "Non-Color") if ent and not ent["m_Texture"]["IsNull"] else None
        if img:
            b.new_frame("Face SDF", rows=3, color=(0.2, 0.22, 0.12), colw=320)
            ci, co = b.closure([("UV", "VECTOR")], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Face SDF")
            tn = b.new("ShaderNodeTexImage", "Face lightmap", image=img, interpolation="Linear", extension="EXTEND")
            t.links.new(ci.outputs["UV"], tn.inputs[0])
            t.links.new(tn.outputs["Color"], co.inputs["Color"])
            t.links.new(tn.outputs["Alpha"], co.inputs["Alpha"])
            t.links.new(co.outputs[0], g.inputs["Face SDF Map"])
            g.inputs["Face"].default_value = True
        if not is_eye and "Albedo" in imgs:
            t.links.new(imgs["Albedo"].outputs["Alpha"], g.inputs["Albedo Alpha"])
            g.inputs["Nose Line"].default_value = True
            g.inputs["Nose Line Hori"].default_value = fl.get("_NoseLineHoriDisp", 0.92)
            g.inputs["Nose Line LookDown"].default_value = fl.get("_NoseLineLkDnDisp", 0.62)
    g.inputs["See Through Stencil"].default_value = face_part(mat.name) == "brows"
    if is_eye:
        g.inputs["Eye"].default_value = True
        if "Albedo" in imgs:
            t.links.new(imgs["Albedo"].outputs["Alpha"], g.inputs["Albedo Alpha"])
        ent = tx.get("_EyeColorMap")
        img = load_image(ent["m_Texture"]["Name"], "Non-Color") if ent and not ent["m_Texture"]["IsNull"] else None
        if img:
            b.new_frame("Eye Palette", rows=3, color=(0.22, 0.15, 0.2), colw=320)
            ci, cc = b.closure([("UV", "VECTOR")], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Eye palette")
            tn = b.new("ShaderNodeTexImage", "Eye colour map", image=img, interpolation="Closest", extension="EXTEND")
            t.links.new(ci.outputs["UV"], tn.inputs[0])
            t.links.new(tn.outputs["Color"], cc.inputs["Color"])
            t.links.new(tn.outputs["Alpha"], cc.inputs["Alpha"])
            t.links.new(cc.outputs[0], g.inputs["Eye Color Map"])
    kw = js.get("m_ValidKeywords") or js.get("m_ShaderKeywords") or []
    kw = kw.split() if isinstance(kw, str) else list(kw)
    ent = tx.get("_ChannelMixTex")
    main_ent = tx.get("_MainTex") or {}
    pre_dyed = bool((main_ent.get("m_Texture") or {}).get("Baked"))
    if not pre_dyed and fl.get("_UseChannelMixer", 0.0) >= 0.5 and (not kw or "_CHANNEL_MIXER" in kw) and ent and not ent["m_Texture"]["IsNull"]:
        img = load_image(ent["m_Texture"]["Name"], "Non-Color")
        if img:
            uv4 = fl.get("_ChannelMixerUsingUV4", 0.0) >= 0.5
            if uv4:
                b.new_frame("Channel Mask", rows=3, color=(0.25, 0.2, 0.15), colw=320)
                ci, cc = b.closure([("UV", "VECTOR")], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Channel mix mask")
                mn = b.new("ShaderNodeTexImage", "_ChannelMixTex", image=img, interpolation="Linear")
                t.links.new(ci.outputs["UV"], mn.inputs[0])
                t.links.new(mn.outputs["Color"], cc.inputs["Color"])
                t.links.new(mn.outputs["Alpha"], cc.inputs["Alpha"])
                t.links.new(cc.outputs[0], g.inputs["Channel Mix Sampler"])
            else:
                b.new_frame("Channel Mask", rows=1, color=(0.25, 0.2, 0.15), colw=320)
                mn = b.new("ShaderNodeTexImage", "_ChannelMixTex", image=img, interpolation="Linear")
                t.links.new(mn.outputs["Color"], g.inputs["Channel Mix Map"])
                t.links.new(mn.outputs["Alpha"], g.inputs["Channel Mix Alpha"])
            g.inputs["Channel Mix UV4"].default_value = uv4
            g.inputs["Channel Mixer"].default_value = True
            for c, v in dye_colors(sp, int(mat.get("zzz_colour_id", 0))).items():
                g.inputs["%s Channel Color" % c].default_value = (v[0], v[1], v[2], 1.0)
    mc_names = []
    for i in range(1, 6):
        ent = tx.get("_MatCapTex" if i == 1 else "_MatCapTex%d" % i)
        mc_names.append(ent["m_Texture"]["Name"] if ent and not ent["m_Texture"]["IsNull"] else None)
    if fl.get("_MatCap", 0.0) > 0.5 and any(mc_names):
        b.new_frame("MatCap", rows=4, color=(0.25, 0.25, 0.12), colw=320)
        outs = [("Color %d" % i, "RGBA") for i in range(1, 6)] + [("Alpha %d" % i, "FLOAT") for i in range(1, 6)]
        ci, cc = b.closure([("UV", "VECTOR")], outs, "MatCap textures")
        nodes = {}
        for i, nm in enumerate(mc_names, 1):
            if not nm:
                cc.inputs["Color %d" % i].default_value = (0.0, 0.0, 0.0, 1.0)
                cc.inputs["Alpha %d" % i].default_value = 0.0
                continue
            if nm not in nodes:
                img = load_image(nm, "sRGB")
                tn = b.new("ShaderNodeTexImage", nm, image=img, interpolation="Linear", extension="EXTEND")
                t.links.new(ci.outputs["UV"], tn.inputs[0])
                nodes[nm] = tn
            t.links.new(nodes[nm].outputs["Color"], cc.inputs["Color %d" % i])
            t.links.new(nodes[nm].outputs["Alpha"], cc.inputs["Alpha %d" % i])
        t.links.new(cc.outputs[0], g.inputs["MatCap Map"])
        g.inputs["MatCap"].default_value = True
    elif fl.get("_MatCap", 0.0) > 0.5:
        g.inputs["MatCap"].default_value = True
    sig = signature_for(mat.name)
    base = material_layers(fl, co, tx)
    ovs = dict(base, **sig)
    if ovs:
        build_glow(t, g, b, ovs, fl, co)
    if sig:
        mat["zzz_wengine"] = ",".join(sorted(sig))
    elif "zzz_wengine" in mat.keys():
        del mat["zzz_wengine"]
    restore_custom(t, g, custom, b)
    b.new_frame("", rows=1)
    out = b.new("ShaderNodeOutputMaterial")
    t.links.new(g.outputs["Shader"], out.inputs["Surface"])
    organize(t, b, material=True)
    outline = fl.get("_Outline", 0.0) > 0.5 and (see or not is_trans)
    mat["zzz_outline"] = 1 if outline else 0
    mat.displacement_method = "BUMP"
    mat["zzz_backuv"] = int(fl.get("_DoubleSided", 0.0) > 0.5 and fl.get("_Cull", 2.0) == 0.0 and not (is_trans or see))
    mat.use_backface_culling = bool(mat["zzz_backuv"])
    oname = mat.name.split(".")[0] + "_Outline"
    if oname in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials[oname])
    if outline:
        om = mat.copy()
        om.name = oname
        om["zzz_outline"] = 0
        om["zzz_backuv"] = 0
        om["zzz_outline_of"] = mat.name
        for k in ("zzz_outline_mat", "zzz_keep_outline"):
            if k in om.keys():
                del om[k]
        og = next(n for n in om.node_tree.nodes if n.type == "GROUP" and n.node_tree and n.node_tree.name == "ZZZ Avatar Standard")
        og.inputs["Outline Pass"].default_value = True
        oo = next(n for n in om.node_tree.nodes if n.type == "OUTPUT_MATERIAL")
        om.node_tree.links.new(og.outputs["Displacement"], oo.inputs["Displacement"])
        om.displacement_method = "DISPLACEMENT"
        om.use_backface_culling = True
        om.surface_render_method = "DITHERED"
        if hasattr(om, "use_transparent_shadow"):
            om.use_transparent_shadow = True
        mat["zzz_outline_mat"] = om.name
        mat["zzz_keep_outline"] = om
    else:
        for k in ("zzz_outline_mat", "zzz_keep_outline"):
            if k in mat.keys():
                del mat[k]
    return sorted(imgs)


def build_screen(mat, js):
    sp = js["m_SavedProperties"]
    fl = sp["m_Floats"]
    co = sp["m_Colors"]
    tx = sp["m_TexEnvs"]
    t = mat.node_tree
    keep_img = next((n.image for n in t.nodes if n.type == "TEX_IMAGE" and n.label == "Screen map" and n.image), None) if t else None
    keep_on = None
    if t:
        old = next((n for n in t.nodes if n.type == "GROUP" and n.node_tree and n.node_tree.name == SH_SCREEN_GROUP), None)
        keep_on = old.inputs["Screen Map On"].default_value if old else None
    mat.use_nodes = True
    t = mat.node_tree
    t.nodes.clear()
    b = B(t, -1400, 500)
    b.rowh = 300
    ent = tx.get("_ScreenMap")
    img = load_image(ent["m_Texture"]["Name"], "sRGB") if ent and not ent["m_Texture"]["IsNull"] else keep_img
    b.new_frame("Screen Map", rows=3, color=(0.22, 0.15, 0.2), colw=320)
    ci, cc = b.closure([("UV", "VECTOR")], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Screen map")
    tn = b.new("ShaderNodeTexImage", "Screen map", image=img, interpolation="Linear", extension="EXTEND")
    t.links.new(ci.outputs["UV"], tn.inputs[0])
    t.links.new(tn.outputs["Color"], cc.inputs["Color"])
    t.links.new(tn.outputs["Alpha"], cc.inputs["Alpha"])
    b.new_frame("", rows=1, color=(0.15, 0.2, 0.25), colw=320)
    g = b.new("ShaderNodeGroup", SH_SCREEN_GROUP)
    g.node_tree = bpy.data.node_groups[SH_SCREEN_GROUP]
    g.width = 300
    t.links.new(cc.outputs[0], g.inputs["Screen Map"])
    c = co.get("_BaseColor")
    if c:
        g.inputs["Base Color"].default_value = (c["r"], c["g"], c["b"], 1.0)
    st = co.get("_CustomScreenMap_ST")
    if st:
        g.inputs["Screen Scale"].default_value = (st["r"], st["g"], 0.0)
        g.inputs["Screen Offset"].default_value = (st["b"], st["a"], 0.0)
    g.inputs["Turn Off Screen"].default_value = fl.get("_TurnOffScreen", 0.0) > 0.5
    g.inputs["Screen Map On"].default_value = bool(img) if keep_on is None else (keep_on and bool(img))
    b.new_frame("", rows=1)
    out = b.new("ShaderNodeOutputMaterial")
    t.links.new(g.outputs["Shader"], out.inputs["Surface"])
    organize(t, b, material=True)
    mat["zzz_outline"] = 0
    if "zzz_outline_mat" in mat.keys():
        del mat["zzz_outline_mat"]
    mat.surface_render_method = "DITHERED"
    mat.use_backface_culling = fl.get("_Cull", 2.0) == 2.0
    return ["Screen map"] if img else []


def build_scene(mat, js):
    sp = js["m_SavedProperties"]
    fl = sp["m_Floats"]
    co = sp["m_Colors"]
    tx = sp["m_TexEnvs"]
    mat.use_nodes = True
    t = mat.node_tree
    t.nodes.clear()
    b = B(t, -1400, 500)
    b.rowh = 300
    b.new_frame("Textures", rows=3, color=(0.25, 0.2, 0.15), colw=320)
    imgs = {}
    for key, cs in (("_BaseMap", "sRGB"), ("_BumpMap", "Non-Color"), ("_MetallicGlossMap", "Non-Color")):
        ent = tx.get(key)
        if not ent or ent["m_Texture"]["IsNull"]:
            continue
        img = load_image(ent["m_Texture"]["Name"], cs)
        if img:
            imgs[key] = b.new("ShaderNodeTexImage", key, image=img, interpolation="Linear")
    b.new_frame("", rows=1,
                color=(0.15, 0.2, 0.25), colw=320)
    g = b.new("ShaderNodeGroup", SH_SCENE_GROUP)
    g.node_tree = bpy.data.node_groups[SH_SCENE_GROUP]
    g.width = 300
    for key, sock_name in (("_BaseMap", "Base Map"), ("_BumpMap", "Normal Map"), ("_MetallicGlossMap", "Mask Map")):
        if key in imgs:
            t.links.new(imgs[key].outputs["Color"], g.inputs[sock_name])
    if "_BumpMap" in imgs:
        t.links.new(imgs["_BumpMap"].outputs["Alpha"], g.inputs["Normal Map Alpha"])
    c = co.get("_BaseColor") or co.get("_Color")
    if c:
        g.inputs["Base Color"].default_value = (c["r"], c["g"], c["b"], 1.0)
    for sock_name, key in (("Bump Scale", "_BumpScale"), ("Occlusion Strength", "_OcclusionStrength"),
                           ("Metallic", "_Metallic"), ("Smoothness", "_Smoothness")):
        if key in fl:
            g.inputs[sock_name].default_value = fl[key]
    b.new_frame("", rows=1)
    out = b.new("ShaderNodeOutputMaterial")
    t.links.new(g.outputs["Shader"], out.inputs["Surface"])
    organize(t, b, material=True)
    mat["zzz_outline"] = 0
    if "zzz_outline_mat" in mat.keys():
        del mat["zzz_outline_mat"]
    mat.surface_render_method = "DITHERED"
    mat.use_backface_culling = fl.get("_Cull", 2.0) == 2.0
    return sorted(imgs)


REFL_DIR = os.path.join(SHARED_DIR, "reflection")


def weapon_cube(name):
    p = os.path.join(REFL_DIR, "cubes.json")
    m = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    base = mat_base(name)
    for k in sorted(m, key=len, reverse=True):
        if k != "default" and base.startswith(k):
            return m[k]
    return m.get("default", "outdoor_pano_small")


def build_weapon(mat, js):
    sp = js["m_SavedProperties"]
    fl = sp["m_Floats"]
    co = sp["m_Colors"]
    tx = sp["m_TexEnvs"]
    t = mat.node_tree
    keep_ref = next((n.image for n in t.nodes if n.type == "TEX_IMAGE" and n.label == "Reflection panorama" and n.image), None) if t else None
    if keep_ref and not keep_ref.packed_file and not os.path.exists(bpy.path.abspath(keep_ref.filepath)):
        keep_ref = None
    mat.use_nodes = True
    t = mat.node_tree
    t.nodes.clear()
    b = B(t, -1400, 500)
    b.rowh = 300
    b.new_frame("Textures", rows=3, color=(0.25, 0.2, 0.15), colw=320)
    imgs = {}
    for key, cs in (("_BaseMap", "sRGB"), ("_BumpMap", "Non-Color"), ("_MetallicGlossMap", "Non-Color")):
        ent = tx.get(key)
        if not ent or ent["m_Texture"]["IsNull"]:
            continue
        img = load_image(ent["m_Texture"]["Name"], cs)
        if img:
            imgs[key] = b.new("ShaderNodeTexImage", key, image=img, interpolation="Linear")
    ref = keep_ref or load_image(weapon_cube(mat.name), "Non-Color")
    b.new_frame("Reflection", rows=3, color=(0.25, 0.2, 0.12), colw=320)
    ci, cc = b.closure([("UV", "VECTOR")], [("Color", "RGBA")], "Reflection")
    tn = b.new("ShaderNodeTexImage", "Reflection panorama", image=ref, interpolation="Closest", extension="REPEAT")
    t.links.new(ci.outputs["UV"], tn.inputs[0])
    t.links.new(tn.outputs["Color"], cc.inputs["Color"])
    b.new_frame("", rows=1, color=(0.15, 0.2, 0.25), colw=320)
    g = b.new("ShaderNodeGroup", SH_WEAPON_GROUP)
    g.node_tree = bpy.data.node_groups[SH_WEAPON_GROUP]
    g.width = 300
    for key, sock_name in (("_BaseMap", "Base Map"), ("_BumpMap", "Normal Map"), ("_MetallicGlossMap", "Mask Map")):
        if key in imgs:
            t.links.new(imgs[key].outputs["Color"], g.inputs[sock_name])
    if "_BumpMap" in imgs:
        t.links.new(imgs["_BumpMap"].outputs["Alpha"], g.inputs["Normal Map Alpha"])
    if "_MetallicGlossMap" in imgs:
        t.links.new(imgs["_MetallicGlossMap"].outputs["Alpha"], g.inputs["Mask Map Alpha"])
    t.links.new(cc.outputs[0], g.inputs["Reflection Map"])
    ent = tx.get("_MatCapTex")
    mimg = load_image(ent["m_Texture"]["Name"], "sRGB") if ent and not ent["m_Texture"]["IsNull"] else None
    if mimg and fl.get("_MatCap", 0.0) > 0.5:
        b.new_frame("MatCap", rows=3, color=(0.25, 0.25, 0.12), colw=320)
        mi, mc = b.closure([("UV", "VECTOR")], [("Color", "RGBA")], "MatCap")
        mn = b.new("ShaderNodeTexImage", "MatCap", image=mimg, interpolation="Linear", extension="REPEAT")
        t.links.new(mi.outputs["UV"], mn.inputs[0])
        t.links.new(mn.outputs["Color"], mc.inputs["Color"])
        t.links.new(mc.outputs[0], g.inputs["MatCap Map"])
        g.inputs["MatCap"].default_value = True
    c = co.get("_MatCapColorTint")
    if c:
        g.inputs["MatCap Tint"].default_value = (c["r"], c["g"], c["b"], 1.0)
    g.inputs["MatCap Mask"].default_value = fl.get("_MatCapMask", 0.0) > 0.5
    g.inputs["MatCap Refract"].default_value = fl.get("_MatCapRefract", 0.0) > 0.5
    g.inputs["Refract Depth"].default_value = fl.get("_RefractDepth", 0.5)
    v = co.get("_MatCapUVSpeed")
    if v:
        g.inputs["MatCap UV Speed"].default_value = (v["r"], v["g"], 0.0)
    v = co.get("_RefractParam")
    if v:
        g.inputs["Refract Scale"].default_value = (v["r"], v["g"], 0.0)
        g.inputs["Refract Offset"].default_value = (v["b"], v["a"], 0.0)
    g.inputs["Reflection Map On"].default_value = bool(ref)
    for sock_name, key in (("Base Color", "_BaseColor"), ("Light Color", "_LightColorReplace"), ("Shadow Color", "_ShadowColor"),
                           ("Emission Color", "_EmissionColor"), ("Outline Color", "_OutlineColor")):
        c = co.get(key)
        if c:
            g.inputs[sock_name].default_value = (c["r"], c["g"], c["b"], 1.0)
    for sock_name, key in (("Metallic", "_Metallic"), ("Smoothness", "_Smoothness"), ("Albedo Smoothness", "_AlbedoSmoothness"),
                           ("Specular Soft", "_SpecularSoft"), ("Specular Intensity", "_SpecularIntensity"),
                           ("Reflection Intensity", "_ReflectionIntensity"), ("Rotation", "_Rotation"),
                           ("Area Light Angle", "_Area_Light_Angle"), ("Outline Width", "_OutlineWidth")):
        if key in fl:
            g.inputs[sock_name].default_value = fl[key]
    g.inputs["Enable HDR"].default_value = fl.get("_EnableHDR", 0.0) > 0.5
    b.new_frame("", rows=1)
    out = b.new("ShaderNodeOutputMaterial")
    t.links.new(g.outputs["Shader"], out.inputs["Surface"])
    organize(t, b, material=True)
    mat.surface_render_method = "DITHERED"
    mat.use_backface_culling = fl.get("_Cull", 2.0) == 2.0
    outline = fl.get("_OutlinePassEnabled", 0.0) > 0.5
    mat["zzz_outline"] = 1 if outline else 0
    oname = mat.name.split(".")[0] + "_Outline"
    if oname in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials[oname])
    if outline:
        om = mat.copy()
        om.name = oname
        om["zzz_outline"] = 0
        om["zzz_outline_of"] = mat.name
        for k in ("zzz_outline_mat", "zzz_keep_outline"):
            if k in om.keys():
                del om[k]
        og = next(n for n in om.node_tree.nodes if n.type == "GROUP" and n.node_tree and n.node_tree.name == SH_WEAPON_GROUP)
        og.inputs["Outline Pass"].default_value = True
        oo = next(n for n in om.node_tree.nodes if n.type == "OUTPUT_MATERIAL")
        om.node_tree.links.new(og.outputs["Displacement"], oo.inputs["Displacement"])
        om.displacement_method = "DISPLACEMENT"
        om.use_backface_culling = True
        if hasattr(om, "use_transparent_shadow"):
            om.use_transparent_shadow = True
        mat["zzz_outline_mat"] = om.name
        mat["zzz_keep_outline"] = om
    else:
        for k in ("zzz_outline_mat", "zzz_keep_outline"):
            if k in mat.keys():
                del mat[k]
    return sorted(imgs) + (["reflection"] if ref else [])


def screen_props(o):
    for k, v, lo, hi in (("zzz_screen_index", 0, 0, 255), ("zzz_screen_cols", 1, 1, 16), ("zzz_screen_rows", 1, 1, 16)):
        if k not in o.keys():
            o[k] = v
        o.id_properties_ui(k).update(min=lo, max=hi, soft_min=lo, soft_max=hi)


report = {}
col = bpy.data.collections[AGENT]
done = set()
for o in list(col.objects):
    if o.type != "MESH" or o.get("zzz_outline_of"):
        continue
    sl = o.data.materials
    while len(sl) and (sl[-1] is None or sl[-1].get("zzz_outline_of")):
        sl.pop(index=len(sl) - 1)
    ca = o.data.color_attributes
    if "Col" not in ca and len(ca) == 1:
        ca[0].name = "Col"
    if "UV0" in o.data.uv_layers:
        o.data.uv_layers["UV0"].active_render = True
        o.data.uv_layers.active = o.data.uv_layers["UV0"]
    roles = set()
    face_mat = None
    for mname in [m.name if m else "" for m in o.data.materials]:
        mat = bpy.data.materials.get(mname)
        if not mat:
            continue
        p, cid = find_json(mat.name)
        base = mat_base(mat.name)
        if not p:
            report[mat.name] = "no json"
            continue
        mat["zzz_colour_id"] = cid
        js = fix_textures(normalize(json.load(open(p, encoding="utf-8"))))
        shader = shader_name(js)
        if shader == SH_PROXY:
            roles.add("hair_proxy")
            continue
        part = face_part(mat.name) if shader == SH_FACE else None
        if part == "face":
            roles.add("face")
            if not face_mat:
                face_mat = mat.name
        if shader in (SH_FACE, SH_EYE):
            roles.add("face_sdf")
        if part == "brows":
            roles.add("brows")
        if is_seethrough(mat.name):
            roles.add("seethrough")
            roles.add("hair")
        elif shader not in (SH_FACE, SH_EYE) and "hair" in base.lower():
            roles.add("hair")
        if shader == SH_SCREEN:
            roles.add("screen")
        if mat.name not in done:
            with open(p, "rb") as fh:
                key = BUILD_KEY + hashlib.sha1(fh.read()).hexdigest()[:16]
            has_om = (not mat.get("zzz_outline")) or (mat.get("zzz_outline_mat", "") in bpy.data.materials)
            want = (SH_SCREEN_GROUP if shader == SH_SCREEN else SH_SCENE_GROUP if shader in SH_SCENE
                    else SH_WEAPON_GROUP if shader == SH_WEAPON else "ZZZ Avatar Standard")
            fresh = (not FORCE and mat.get("gs_key") == key and mat.node_tree
                     and any(n.type == "GROUP" and n.node_tree and n.node_tree.name == want for n in mat.node_tree.nodes)
                     and has_om)
            if fresh:
                report[mat.name] = "unchanged"
            elif shader == SH_SCREEN:
                report[mat.name] = build_screen(mat, js)
            elif shader in SH_SCENE:
                report[mat.name] = build_scene(mat, js)
            elif shader == SH_WEAPON:
                report[mat.name] = build_weapon(mat, js)
            else:
                report[mat.name] = build(mat, js)
                mat["gs_key"] = key
            done.add(mat.name)
    o["zzz_roles"] = ",".join(sorted(roles))
    if face_mat:
        o["zzz_face_mat"] = face_mat
    if "screen" in roles:
        screen_props(o)
    if "face_sdf" in roles and "UV3" not in o.data.uv_layers:
        o["zzz_no_uv3"] = 1.0
    elif "zzz_no_uv3" in o.keys():
        del o["zzz_no_uv3"]
    if "hair_proxy" in roles:
        o.hide_render = True
meshes = [o for o in col.objects if o.type == "MESH"]
hairs = {o.name for o in meshes if not o.get("zzz_outline_of") and "hair" in o.get("zzz_roles", "").split(",")}
for o in meshes:
    src = o.get("zzz_outline_of") or o.name
    if hairs:
        o["zzz_hs_nocast"] = 0.0 if src in hairs else 1.0
    elif "zzz_hs_nocast" in o.keys():
        del o["zzz_hs_nocast"]
pairs = []
if FORMS and os.path.exists(FORMS):
    for fm in json.load(open(FORMS, encoding="utf-8"))["forms"].values():
        pairs += list(fm["swap"].items())
        for nm in list(fm["swap"].keys()) + list(fm["swap"].values()):
            p = os.path.join(MATS, nm + ".json")
            if nm in done or not os.path.exists(p):
                continue
            mat = bpy.data.materials.get(nm) or bpy.data.materials.new(nm)
            mat.use_fake_user = False
            with open(p, "rb") as fh:
                raw = fh.read()
            key = BUILD_KEY + hashlib.sha1(raw).hexdigest()[:16]
            if not FORCE and mat.get("gs_key") == key and mat.node_tree and len(mat.node_tree.nodes):
                report[nm] = "unchanged"
            else:
                report[nm] = build(mat, fix_textures(normalize(json.loads(raw.decode("utf-8")))))
                mat["gs_key"] = key
            done.add(nm)
for o in [o for o in col.all_objects if o.type == "MESH" and not o.get("zzz_outline_of")]:
    have = {m.name for m in o.data.materials if m}
    keep = {n: bpy.data.materials[n] for a, b in pairs if a in have or b in have for n in (a, b) if n in bpy.data.materials}
    if keep:
        o["zzz_keep"] = keep
    elif "zzz_keep" in o.keys():
        del o["zzz_keep"]
sc = bpy.context.scene
sc.view_settings.view_transform = "Standard"
sc.view_settings.look = "None"
result = report
