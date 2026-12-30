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
SIG_DATA = read_json(SIG, {}) if SIG else {}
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
SP_PATH = os.path.join(SHARED_DIR, "shader_props.json")
SHADER_PROPS = {}
if os.path.exists(SP_PATH):
    with open(SP_PATH, "rb") as fh:
        raw = fh.read()
    BUILD_KEY = BUILD_KEY + hashlib.sha1(raw).hexdigest()[:8]
    SHADER_PROPS = {k: set(v) for k, v in json.loads(raw.decode("utf-8")).items()}
KNOWN_SHADERS = {k.split("/")[-1] for k in SHADER_PROPS}


def role_shader(js):
    return data_shader(js, KNOWN_SHADERS)


def game_props(js):
    sh = js.get("m_Shader", {})
    name = sh.get("Name") or ""
    if name in SHADER_PROPS:
        return SHADER_PROPS[name]
    short = (name or globals().get("SHADER_IDS", {}).get(str(sh.get("m_PathID")), "")).split("/")[-1]
    return next((v for k, v in SHADER_PROPS.items() if k.split("/")[-1] == short), None) if short else None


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
SH_CHEEKS = "NapAvatarFlushedCheeks"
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


TEX_CS = {}


def note_cs(ent, name):
    c = ((ent or {}).get("m_TextureInfo") or {}).get("colorSpace")
    if c in ("sRGB", "Linear") and name:
        TEX_CS[name] = "sRGB" if c == "sRGB" else "Non-Color"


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
            note_cs(ent, hit)
            continue
        alt = tex_key(t.get("Original"))
        if alt:
            t["Name"] = alt
            t["Baked"] = False
            note_cs(ent, alt)
        else:
            t["Missing"] = True
    return js


def wrap_of(ent):
    info = (ent or {}).get("m_TextureInfo") or {}
    wu, wv = info.get("wrapU"), info.get("wrapV")
    if wu == "Clamp" and wv == "Clamp":
        return "EXTEND"
    if wu == "Mirror" and wv == "Mirror":
        return "MIRROR"
    return "REPEAT"


def load_image(name, cs):
    name = tex_key(name) or name
    cs = TEX_CS.get(name, cs)
    p = pngs.get(name)
    img = None
    if not (p and p.lower().endswith(".exr")):
        img = next((i for i in bpy.data.images if i.packed_file and os.path.splitext(i.name)[0] == name), None)
    if not img:
        if not p:
            return None
        img = bpy.data.images.load(p, check_existing=True)
    if img.get("zzz_cs", cs) != cs:
        first = img
        img = next((i for i in bpy.data.images if i.get("zzz_cs_of") == first.name and i.get("zzz_cs") == cs), None)
        if img is None:
            img = first.copy()
            img["zzz_cs_of"] = first.name
    img["zzz_cs"] = cs
    img.colorspace_settings.name = cs
    img.alpha_mode = "CHANNEL_PACKED"
    return img


COPY_DROP = ("zzz_outline_mat", "zzz_through_mat", "zzz_keep_outline", "zzz_built", "zzz_user_changed")


def drop_outline(mat):
    linked = mat.get("zzz_outline_mat", "")
    for om in [m for m in bpy.data.materials if m.get("zzz_outline_of")]:
        owner = om["zzz_outline_of"]
        if owner == mat.name or (om.name == linked and owner not in bpy.data.materials):
            bpy.data.materials.remove(om)
    for k in ("zzz_outline_mat", "zzz_keep_outline", "zzz_through_mat"):
        if k in mat.keys():
            del mat[k]


def has_outline(mat):
    om = bpy.data.materials.get(mat.get("zzz_outline_mat", ""))
    return not mat.get("zzz_outline") or (om is not None and om.get("zzz_outline_of") == mat.name)


def is_seethrough(name):
    return mat_base(name).endswith("_Hair_T") or mat_base(name).endswith("_Hair_Pro_T")


FORCE_STAGES = globals().get("FORCE_STAGES") or {}


def setin(g, name, value):
    s = g.inputs.get(name)
    if s is not None:
        s.default_value = value


def make_shader(name, stages, outline):
    maker = globals().get("MAKE_SHADER")
    if maker is not None:
        maker(name, tuple(stages), bool(outline))
    if name not in bpy.data.node_groups:
        raise RuntimeError("shader group missing: " + name)


def _upstream(t, node):
    seen = {node}
    todo = [node]
    while todo:
        n = todo.pop()
        for l in t.links:
            if l.to_node == n and l.from_node not in seen:
                seen.add(l.from_node)
                todo.append(l.from_node)
    for n in t.nodes:
        if n.bl_idname == "NodeClosureInput" and getattr(n, "paired_output", None) in seen and n not in seen:
            seen.add(n)
            todo.append(n)
    while todo:
        n = todo.pop()
        for l in t.links:
            if l.to_node == n and l.from_node not in seen:
                seen.add(l.from_node)
                todo.append(l.from_node)
    return seen


def outline_shader(mat, g, om, stages):
    t = om.node_tree
    og = next(n for n in t.nodes if n.type == "GROUP" and n.node_tree == g.node_tree)
    oname, ost = avatar_name(stages, outline=True)
    make_shader(oname, ost, True)
    vals = {}
    for s in g.inputs:
        if not s.is_linked and hasattr(s, "default_value"):
            v = s.default_value
            vals[s.name] = tuple(v) if hasattr(v, "__len__") and not isinstance(v, str) else v
    links = [(l.from_node.name, l.from_socket.identifier, l.to_socket.name) for l in mat.node_tree.links if l.to_node == g]
    outs = [(l.from_socket.name, l.to_node.name, l.to_socket.identifier) for l in t.links if l.from_node == og]
    for l in [l for l in t.links if l.to_node == og]:
        t.links.remove(l)
    og.node_tree = bpy.data.node_groups[oname]
    og.label = oname
    for fs, tn, tid in outs:
        so = og.outputs.get(fs)
        b2 = t.nodes.get(tn)
        si = next((i for i in b2.inputs if i.identifier == tid), None) if b2 else None
        if so is not None and si is not None and not si.is_linked:
            t.links.new(so, si)
    for k, v in vals.items():
        s = og.inputs.get(k)
        if s is not None:
            try:
                s.default_value = v
            except (TypeError, ValueError, AttributeError):
                pass
    for fn, fid, ts in links:
        a = t.nodes.get(fn)
        so = next((o for o in a.outputs if o.identifier == fid), None) if a else None
        si = og.inputs.get(ts)
        if so is not None and si is not None:
            t.links.new(so, si)
    keep = _upstream(t, og) | {n for n in t.nodes if n.type == "OUTPUT_MATERIAL"}
    for n in [n for n in t.nodes if n not in keep and n.type != "FRAME"]:
        t.nodes.remove(n)
    for n in [n for n in t.nodes if n.type == "FRAME" and not any(c.parent == n for c in t.nodes)]:
        t.nodes.remove(n)
    return og


def capture_custom(t):
    g = next((n for n in t.nodes if n.type == "GROUP" and is_avatar_tree(n.node_tree)), None)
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
    shader = role_shader(js)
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
    props = game_props(js)

    def has(k):
        return props is None or k in props

    is_trans = shader.endswith("Transparent") or is_eye
    cheeks = shader == SH_CHEEKS
    gun = props is not None and "_GunEyeState" in props
    kwl = js.get("m_ValidKeywords") or js.get("m_ShaderKeywords") or []
    kwl = kwl.split() if isinstance(kwl, str) else list(kwl)
    org_on = fl.get("_OverrideRimGlow", 0.0) > 0.5 and has("_OverrideRimGlow") and (not kwl or "_FX_UNCLIP_SECONDARY_EMISSION_RIM_GLOW" in kwl)
    ez_on = ("_FX_UNCLIP_ELECTRO" in kwl) if kwl else (fl.get("_AbnormalProperty", 0.0) > 0.5 and fl.get("_AbnormalPropertyElectro", 0.0) > 0.5)
    ez_on = ez_on and has("_AbnormalPropertyElectro")
    bz_on = ("_FX_UNCLIP_BURN" in kwl) if kwl else (fl.get("_AbnormalProperty", 0.0) > 0.5 and fl.get("_AbnormalPropertyBurn", 0.0) > 0.5)
    bz_on = bz_on and has("_AbnormalPropertyBurn")
    oo_on = ("_OVERRIDE_OUTLINE" in kwl) if kwl else fl.get("_OverrideOutline", 0.0) > 0.5
    oo_on = oo_on and has("_OverrideOutline") and fl.get("_OverrideOutline", 0.0) > 0.5
    face_img = None
    if is_face:
        ent = tx.get("_LightTex")
        face_img = load_image(ent["m_Texture"]["Name"], "Non-Color") if ent and not ent["m_Texture"]["IsNull"] else None
    nose_on = is_face and not is_eye and "Albedo" in imgs
    mix_ent = tx.get("_ChannelMixTex")
    pre_dyed = bool(((tx.get("_MainTex") or {}).get("m_Texture") or {}).get("Baked"))
    mix_img = None
    if not pre_dyed and fl.get("_UseChannelMixer", 0.0) >= 0.5 and (not kwl or "_CHANNEL_MIXER" in kwl) and mix_ent and not mix_ent["m_Texture"]["IsNull"]:
        mix_img = load_image(mix_ent["m_Texture"]["Name"], "Non-Color")
    matcap_on = fl.get("_MatCap", 0.0) > 0.5 and has("_MatCap")
    ui_on = any(k.startswith("_UISunColor") for k in co) and has("_UISunColor") and (org_on or not (is_face or gun))
    sig = signature_for(mat.name)
    ovs = dict(material_layers(fl, co, tx), **sig)
    stages = set()
    for key, on in (("face", bool(face_img)), ("nose", nose_on), ("eye", is_eye), ("matcap", matcap_on), ("dye", bool(mix_img)),
                    ("cheeks", cheeks), ("gun eye", gun), ("transparent", is_trans or see), ("see through", see),
                    ("glow", "secondary" in ovs), ("glow b", "special" in ovs), ("screen", "screen" in ovs),
                    ("rim glow", org_on), ("outline glow", oo_on), ("electro", ez_on), ("burn", bz_on), ("ui", ui_on)):
        if on:
            stages.add(key)
    stages |= set(FORCE_STAGES.get(mat.name, ()))
    gname, gst = avatar_name(stages)
    make_shader(gname, gst, False)
    b.new_frame("", rows=1, color=(0.15, 0.2, 0.25), colw=320)
    g = b.new("ShaderNodeGroup", gname)
    g.node_tree = bpy.data.node_groups[gname]
    g.width = 300
    mat["zzz_stages"] = ",".join(gst)

    def pick(k, i, alt=None):
        key = k if i == 1 else "%s%d" % (k, i)
        if has(key):
            return key
        if has(k):
            return k
        return alt if alt and has(alt) else None

    c = co.get("_Color")
    if c:
        g.inputs["Color"].default_value = (c["r"], c["g"], c["b"], 1.0)
    for s, k in SINGLE.items():
        if k in fl and has(k):
            g.inputs[s].default_value = fl[k]
    for s, k in PER.items():
        for i in range(1, 6):
            key = pick(k, i, "_RimGlowColor" if k == "_RimGlowLightColor" else None)
            if not key:
                continue
            sock = g.inputs["%s %d" % (s, i)]
            if sock.type == "RGBA" and key in co:
                v = co[key]
                sock.default_value = (v["r"], v["g"], v["b"], 1.0)
            elif sock.type == "VALUE" and key in fl:
                sock.default_value = fl[key]
    for i in range(1, 6):
        ok = pick("_OutlineColor", i)
        oc = co.get(ok) if ok else None
        if oc:
            g.inputs["Outline Color %d" % i].default_value = (oc["r"], oc["g"], oc["b"], 1.0)
            g.inputs["Outline Albedo %d" % i].default_value = oc["a"]
    if ui_on:
        for i in range(1, 6):
            uk = pick("_UISunColor", i)
            uc = co.get(uk) if uk else None
            if uc:
                g.inputs["UI Sun Color %d" % i].default_value = (uc["r"], uc["g"], uc["b"], 1.0)
    g.inputs["Outline Width"].default_value = fl.get("_OutlineWidth", 1.0)
    g.inputs["Outline Z Offset"].default_value = fl.get("_MaxOutlineZOffset", 0.001)
    for i in range(1, 6):
        rk = pick("_RefractParam", i)
        rp = co.get(rk) if rk else None
        if rp:
            g.inputs["MatCap Refract Scale %d" % i].default_value = (rp["r"], rp["g"], 0.0)
            g.inputs["MatCap Refract Offset %d" % i].default_value = (rp["b"], rp["a"], 0.0)
    for sock_name, n in imgs.items():
        t.links.new(n.outputs["Color"], g.inputs[sock_name])
    g.inputs["Specular"].default_value = bool(spec_on)
    setin(g, "Transparent", is_trans or see)
    setin(g, "See Through", see)
    mat["zzz_seethrough"] = 1 if see and not is_trans else 0
    setin(g, "Additive", is_trans and fl.get("_Surface", 0.0) > 0.5)
    mat.surface_render_method = "BLENDED" if is_trans else "DITHERED"
    if hasattr(mat, "use_transparency_overlap"):
        mat.use_transparency_overlap = bool(is_trans or see)
    g.inputs["Emission"].default_value = fl.get("_Emission", 0.0) > 0.5 and has("_Emission")
    setin(g, "Rim", fl.get("_RimGlow", 1.0) > 0.5 and not (is_face or gun) and bool(bpy.data.collections[AGENT].get("zzz_rim_on", 0)))
    setin(g, "Gun Eye", gun)
    if gun:
        GUN_MATS.add(mat.name)
        g.inputs["Gun Eye State"].default_value = fl.get("_GunEyeState", 0.0)
        g.inputs["Gun Eye Cycle Speed"].default_value = fl.get("_Glossiness", 0.0)
        g.inputs["Gun Eye Squash"].default_value = fl.get("_BumpScale", 0.0)
        for i in range(1, 6):
            r = [co.get(pick(k, i) or "", {}).get("a", 0.0) for k in ("_SpecularColor", "_RimGlowLightColor", "_EmissionColor")]
            g.inputs["Gun Eye Radii %d" % i].default_value = tuple(r)
        for s in ("Specular", "Rim", "Emission", "MatCap"):
            setin(g, s, False)
    clip = not kwl or "_FX_CLIP" in kwl
    g.inputs["Dither Fade"].default_value = (1.0 - fl.get("_DitherAlpha", 1.0) * fl.get("_DitherAlpha2", 1.0)) if clip else 0.0
    setin(g, "Override Rim Glow", org_on)
    setin(g, "Electro", ez_on)
    if ez_on:
        def c4(k, d=(0.0, 0.0, 0.0, 0.0)):
            c = co.get(k)
            return (c["r"], c["g"], c["b"], c["a"]) if c else d
        for s, k in (("Property", "_PropertyColor"), ("Detail", "_DetailColor"), ("Fresnel", "_FresnelColor")):
            c = c4(k)
            g.inputs["Electro %s Color" % s].default_value = (c[0], c[1], c[2], 1.0)
            g.inputs["Electro %s Alpha" % s].default_value = c[3]
        for s, k in (("Pattern", "_PropertyTexUVSpeed"), ("Crackle", "_PropertyMaskUVSpeed")):
            c = c4(k, (1.0, 1.0, 0.0, 0.0))
            g.inputs["Electro %s Grid" % s].default_value = (c[0], c[1], 0.0)
        for s, k in (("Pattern", "_MatCapTexFx"), ("Crackle", "_OverrideRimGlowTexFX")):
            st, of = _st_of(tx, k)
            g.inputs["Electro %s Tiling" % s].default_value = st
            g.inputs["Electro %s Offset" % s].default_value = of
        for s, k, d in (("Pattern Flip", "_PropertyTexUVFlipSpeed", 0.0), ("Crackle Flip", "_PropertyMaskUVFlipSpeed", 0.0),
                        ("Fresnel Mask Width", "_FresnelMaskWidth", 1.0), ("Fresnel Width", "_FresnelWidth", 1.0),
                        ("Fresnel Flashing", "_FresnelFlashing", 0.0)):
            g.inputs["Electro " + s].default_value = fl.get(k, d)
        g.inputs["Electro Crackle Channel"].default_value = int(fl.get("_PropertyMaskChannel", 0.0))
        g.inputs["Electro UV2"].default_value = fl.get("_PropertyTexUseUV2", 0.0) > 0.5
        for key, sock_name, label in (("_MatCapTexFx", "Electro Maps", "Electro pattern"), ("_OverrideRimGlowTexFX", "Electro Crackle Map", "Electro crackle")):
            ent = tx.get(key)
            eimg = load_image(ent["m_Texture"]["Name"], "sRGB" if key == "_MatCapTexFx" else "Non-Color") if ent and not ent["m_Texture"]["IsNull"] else None
            b.new_frame(label, rows=3, color=(0.25, 0.2, 0.15), colw=320)
            ci, cc = b.closure([("UV", "VECTOR")], [("Color", "RGBA"), ("Alpha", "FLOAT")], label)
            if eimg:
                tn = b.new("ShaderNodeTexImage", key, image=eimg, interpolation="Linear", extension=wrap_of(ent))
                t.links.new(ci.outputs["UV"], tn.inputs[0])
                t.links.new(tn.outputs["Color"], cc.inputs["Color"])
                t.links.new(tn.outputs["Alpha"], cc.inputs["Alpha"])
            t.links.new(cc.outputs[0], g.inputs[sock_name])
    setin(g, "Burn", bz_on)
    if bz_on:
        def v4(k, d=(0.0, 0.0, 0.0, 0.0)):
            c = co.get(k)
            return (c["r"], c["g"], c["b"], c["a"]) if c else d
        for s, k in (("Property", "_PropertyColor"), ("Detail", "_DetailColor")):
            c = v4(k)
            g.inputs["Burn %s Color" % s].default_value = (c[0], c[1], c[2], 1.0)
            g.inputs["Burn %s Alpha" % s].default_value = c[3]
        for s, k in (("Fire Speed", "_PropertyTexUVSpeed"), ("Mask Speed", "_PropertyMaskUVSpeed"),
                     ("Ember Speed", "_PropertyMask2UVSpeed"), ("Normal UV Speed", "_PropertyNormalUVSpeed")):
            c = v4(k)
            g.inputs["Burn " + s].default_value = (c[0], c[1], 0.0)
        for s, k in (("Fire", "_MatCapTexFx"), ("Mask", "_OverrideRimGlowTexFX"), ("Ember", "_OverrideOutlineTex")):
            st, of = _st_of(tx, k)
            g.inputs["Burn %s Tiling" % s].default_value = st
            g.inputs["Burn %s Offset" % s].default_value = of
        for s, k, d in (("Tex UV Flip Speed", "_PropertyTexUVFlipSpeed", 0.0), ("Mask UV Flip Speed", "_PropertyMaskUVFlipSpeed", 1.0),
                        ("Fresnel Flashing", "_FresnelFlashing", 0.0), ("Fresnel Mask Width", "_FresnelMaskWidth", 1.0),
                        ("Fresnel Width", "_FresnelWidth", 0.0)):
            g.inputs["Burn " + s].default_value = fl.get(k, d)
        g.inputs["Burn Mask Channel"].default_value = int(fl.get("_PropertyMaskChannel", 0.0))
        g.inputs["Burn Ember Channel"].default_value = int(fl.get("_PropertyMask2Channel", 0.0))
        for s, k in (("Fire UV2", "_PropertyTexUseUV2"), ("Mask UV2", "_PropertyMaskUseUV2"), ("Ember UV2", "_PropertyMask2UseUV2")):
            g.inputs["Burn " + s].default_value = fl.get(k, 0.0) > 0.5
        for key, sock_name, label, cs in (("_MatCapTexFx", "Burn Fire Map", "Burn fire", "sRGB"),
                                          ("_OverrideRimGlowTexFX", "Burn Mask Map", "Burn mask", "Non-Color"),
                                          ("_OverrideOutlineTex", "Burn Ember Map", "Burn embers", "Non-Color")):
            ent = tx.get(key)
            bimg = load_image(ent["m_Texture"]["Name"], cs) if ent and not ent["m_Texture"]["IsNull"] else None
            b.new_frame(label, rows=3, color=(0.25, 0.15, 0.12), colw=320)
            ci, cc = b.closure([("UV", "VECTOR")], [("Color", "RGBA"), ("Alpha", "FLOAT")], label)
            if bimg:
                tn = b.new("ShaderNodeTexImage", key, image=bimg, interpolation="Linear", extension=wrap_of(ent))
                t.links.new(ci.outputs["UV"], tn.inputs[0])
                t.links.new(tn.outputs["Color"], cc.inputs["Color"])
                t.links.new(tn.outputs["Alpha"], cc.inputs["Alpha"])
            t.links.new(cc.outputs[0], g.inputs[sock_name])
    setin(g, "Override Outline", oo_on)
    if oo_on:
        c = co.get("_OverrideOutlineColor") or {"r": 1.0, "g": 1.0, "b": 1.0, "a": 1.0}
        g.inputs["Override Outline Color"].default_value = (c["r"], c["g"], c["b"], 1.0)
        g.inputs["Override Outline Alpha"].default_value = c["a"]
        g.inputs["Override Outline UV2"].default_value = fl.get("_OverrideOutlineUseUV2", 0.0) > 0.5
        st, of = _st_of(tx, "_OverrideOutlineTex")
        g.inputs["Override Outline Tiling"].default_value = st
        g.inputs["Override Outline Offset"].default_value = of
        sp = co.get("_OverrideOutlineSpeed") or {"r": 0.0, "g": 0.0}
        g.inputs["Override Outline Speed"].default_value = (sp["r"], sp["g"], 0.0)
        ent = tx.get("_OverrideOutlineTex")
        oimg = load_image(ent["m_Texture"]["Name"], "sRGB") if ent and not ent["m_Texture"]["IsNull"] else None
        b.new_frame("Override outline", rows=3, color=(0.25, 0.15, 0.12), colw=320)
        ci, cc = b.closure([("UV", "VECTOR")], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Override outline")
        if oimg:
            tn = b.new("ShaderNodeTexImage", "_OverrideOutlineTex", image=oimg, interpolation="Linear", extension=wrap_of(ent))
            t.links.new(ci.outputs["UV"], tn.inputs[0])
            t.links.new(tn.outputs["Color"], cc.inputs["Color"])
            t.links.new(tn.outputs["Alpha"], cc.inputs["Alpha"])
        else:
            cc.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
            cc.inputs["Alpha"].default_value = 1.0
        t.links.new(cc.outputs[0], g.inputs["Override Outline Map"])
    if org_on:
        oc = co.get("_OverrideRimGlowColor") or {"r": 1.0, "g": 1.0, "b": 1.0, "a": 1.0}
        g.inputs["Override Rim Glow Color"].default_value = (oc["r"], oc["g"], oc["b"], 1.0)
        g.inputs["Override Rim Glow Alpha"].default_value = oc["a"]
        g.inputs["Override Rim Glow Additive"].default_value = fl.get("_OverrideRimGlowMode", 0.0) > 0.5
        g.inputs["Override Rim Glow UV2"].default_value = fl.get("_OverrideRimGlowUseUV2", 0.0) > 0.5
        s, o = _st_of(tx, "_OverrideRimGlowTexFX")
        g.inputs["Override Rim Glow Tiling"].default_value = s
        g.inputs["Override Rim Glow Offset"].default_value = o
        sv = co.get("_OverrideRimGlowSpeed") or {"r": 0.0, "g": 0.0}
        g.inputs["Override Rim Glow Speed"].default_value = (sv["r"], sv["g"], 0.0)
        ent = tx.get("_OverrideRimGlowTexFX")
        oimg = load_image(ent["m_Texture"]["Name"], "sRGB") if ent and not ent["m_Texture"]["IsNull"] else None
        b.new_frame("Override Rim Glow", rows=3, color=(0.25, 0.15, 0.12), colw=320)
        ci, cc = b.closure([("UV", "VECTOR")], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Rim glow tex")
        if oimg:
            tn = b.new("ShaderNodeTexImage", "_OverrideRimGlowTexFX", image=oimg, interpolation="Linear", extension=wrap_of(ent))
            t.links.new(ci.outputs["UV"], tn.inputs[0])
            t.links.new(tn.outputs["Color"], cc.inputs["Color"])
            t.links.new(tn.outputs["Alpha"], cc.inputs["Alpha"])
        else:
            cc.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
            cc.inputs["Alpha"].default_value = 1.0
        t.links.new(cc.outputs[0], g.inputs["Override Rim Glow Map"])
    if face_img:
        b.new_frame("Face SDF", rows=3, color=(0.2, 0.22, 0.12), colw=320)
        ci, cf = b.closure([("UV", "VECTOR")], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Face SDF")
        tn = b.new("ShaderNodeTexImage", "Face lightmap", image=face_img, interpolation="Linear", extension="EXTEND")
        t.links.new(ci.outputs["UV"], tn.inputs[0])
        t.links.new(tn.outputs["Color"], cf.inputs["Color"])
        t.links.new(tn.outputs["Alpha"], cf.inputs["Alpha"])
        t.links.new(cf.outputs[0], g.inputs["Face SDF Map"])
        g.inputs["Face"].default_value = True
    if nose_on:
        t.links.new(imgs["Albedo"].outputs["Alpha"], g.inputs["Albedo Alpha"])
        g.inputs["Nose Line"].default_value = True
        g.inputs["Nose Line Hori"].default_value = fl.get("_NoseLineHoriDisp", 0.92)
        g.inputs["Nose Line LookDown"].default_value = fl.get("_NoseLineLkDnDisp", 0.62)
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
    if mix_img:
        uv4 = fl.get("_ChannelMixerUsingUV4", 0.0) >= 0.5
        if uv4:
            b.new_frame("Channel Mask", rows=3, color=(0.25, 0.2, 0.15), colw=320)
            ci, cc = b.closure([("UV", "VECTOR")], [("Color", "RGBA"), ("Alpha", "FLOAT")], "Channel mix mask")
            mn = b.new("ShaderNodeTexImage", "_ChannelMixTex", image=mix_img, interpolation="Linear")
            t.links.new(ci.outputs["UV"], mn.inputs[0])
            t.links.new(mn.outputs["Color"], cc.inputs["Color"])
            t.links.new(mn.outputs["Alpha"], cc.inputs["Alpha"])
            t.links.new(cc.outputs[0], g.inputs["Channel Mix Sampler"])
        else:
            b.new_frame("Channel Mask", rows=1, color=(0.25, 0.2, 0.15), colw=320)
            mn = b.new("ShaderNodeTexImage", "_ChannelMixTex", image=mix_img, interpolation="Linear")
            t.links.new(mn.outputs["Color"], g.inputs["Channel Mix Map"])
            t.links.new(mn.outputs["Alpha"], g.inputs["Channel Mix Alpha"])
        g.inputs["Channel Mix UV4"].default_value = uv4
        g.inputs["Channel Mixer"].default_value = True
        for c, v in dye_colors(sp, int(mat.get("zzz_colour_id", 0))).items():
            g.inputs["%s Channel Color" % c].default_value = (v[0], v[1], v[2], 1.0)
    mc_names = []
    for i in range(1, 6):
        mk = pick("_MatCapTex", i)
        ent = tx.get(mk) if mk else None
        mc_names.append(ent["m_Texture"]["Name"] if ent and not ent["m_Texture"]["IsNull"] else None)
    if matcap_on and any(mc_names):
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
    elif matcap_on:
        g.inputs["MatCap"].default_value = True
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
    setin(g, "Flushed Cheeks", cheeks)
    if cheeks:
        g.inputs["Albedo"].default_value = (1.0, 1.0, 1.0, 1.0)
        g.inputs["OtherData"].default_value = (0.0, 0.0, 0.0, 1.0)
    outline = fl.get("_Outline", 0.0) > 0.5 and (see or not is_trans) and not cheeks
    mat["zzz_outline"] = 1 if outline else 0
    mat.displacement_method = "BUMP"
    mat["zzz_backuv"] = int(fl.get("_DoubleSided", 0.0) > 0.5 and fl.get("_Cull", 2.0) == 0.0 and not (is_trans or see))
    mat.use_backface_culling = bool(mat["zzz_backuv"])
    oname = mat.name.split(".")[0] + "_Outline"
    drop_outline(mat)
    if outline:
        om = mat.copy()
        om.name = oname
        om["zzz_outline"] = 0
        om["zzz_backuv"] = 0
        om["zzz_outline_of"] = mat.name
        for k in COPY_DROP:
            if k in om.keys():
                del om[k]
        og = outline_shader(mat, g, om, stages)
        oo = next(n for n in om.node_tree.nodes if n.type == "OUTPUT_MATERIAL")
        om.node_tree.links.new(og.outputs["Displacement"], oo.inputs["Displacement"])
        om.displacement_method = "DISPLACEMENT"
        om.use_backface_culling = True
        om.use_backface_culling_shadow = True
        om.surface_render_method = "DITHERED"
        if hasattr(om, "use_transparent_shadow"):
            om.use_transparent_shadow = True
        mat["zzz_outline_mat"] = om.name
        mat["zzz_keep_outline"] = om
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
    drop_outline(mat)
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
    drop_outline(mat)
    mat.surface_render_method = "DITHERED"
    mat.use_backface_culling = fl.get("_Cull", 2.0) == 2.0
    return sorted(imgs)


SH_ENERGY = {"NapAvatarStandardEnergy": "ZZZ Energy", "NapAvatarStandardEnergyFlow": "ZZZ Energy Flow"}
GUN_MATS = set()


def gun_eye_positions(o):
    arm = next((m.object for m in o.modifiers if m.type == "ARMATURE" and m.object), None)
    me = o.data
    if not arm or me.attributes.get("zzz_guneye_pos") and o.get("zzz_guneye_arm") == arm.name:
        return 0
    idx = {i for i, m in enumerate(me.materials) if m and m.name in GUN_MATS}
    verts = set()
    for p in me.polygons:
        if p.material_index in idx:
            verts.update(p.vertices)
    names = {vg.index: vg.name for vg in o.vertex_groups}
    to_arm = arm.matrix_world.inverted() @ o.matrix_world
    inv = {}
    pos = [0.0] * (3 * len(me.vertices))
    done = 0
    for vi in verts:
        v = me.vertices[vi]
        best = max((g for g in v.groups if names.get(g.group) in arm.data.bones), key=lambda g: g.weight, default=None)
        if best is None:
            continue
        bn = names[best.group]
        if bn not in inv:
            inv[bn] = arm.data.bones[bn].matrix_local.inverted()
        lp = inv[bn] @ (to_arm @ v.co)
        pos[3 * vi:3 * vi + 3] = (lp.x, lp.y, lp.z)
        done += 1
    at = me.attributes.get("zzz_guneye_pos") or me.attributes.new("zzz_guneye_pos", "FLOAT_VECTOR", "POINT")
    at.data.foreach_set("vector", pos)
    o["zzz_guneye_arm"] = arm.name
    return done


def _st_of(tx, key):
    ent = tx.get(key) or {}
    s, o = ent.get("m_Scale") or {}, ent.get("m_Offset") or {}
    return (s.get("X", 1.0), s.get("Y", 1.0), 0.0), (o.get("X", 0.0), o.get("Y", 0.0), 0.0)


def build_energy(mat, js, shader):
    sp = js["m_SavedProperties"]
    fl = sp["m_Floats"]
    co = sp["m_Colors"]
    tx = sp["m_TexEnvs"]
    flow = SH_ENERGY[shader] == "ZZZ Energy Flow"
    mat.use_nodes = True
    t = mat.node_tree
    t.nodes.clear()
    b = B(t, -1400, 500)
    b.rowh = 300
    used = []
    g = None
    clos = {}
    for key, label, cs in (("_MainTex", "Main Map", "sRGB"), ("_LightTex", "Light Map", "Non-Color"),
                           ("_OtherDataTex", "Noise Map", "Non-Color")):
        ent = tx.get(key)
        img = load_image(ent["m_Texture"]["Name"], cs) if ent and not ent["m_Texture"]["IsNull"] else None
        if not img:
            continue
        b.new_frame(label, rows=3, color=(0.25, 0.2, 0.15), colw=320)
        ci, cc = b.closure([("UV", "VECTOR")], [("Color", "RGBA"), ("Alpha", "FLOAT")], label)
        tn = b.new("ShaderNodeTexImage", key, image=img, interpolation="Linear", extension=wrap_of(ent))
        t.links.new(ci.outputs["UV"], tn.inputs[0])
        t.links.new(tn.outputs["Color"], cc.inputs["Color"])
        t.links.new(tn.outputs["Alpha"], cc.inputs["Alpha"])
        clos[label] = cc
        used.append(key)
    b.new_frame("", rows=1, color=(0.15, 0.2, 0.25), colw=320)
    g = b.new("ShaderNodeGroup", SH_ENERGY[shader])
    g.node_tree = bpy.data.node_groups[SH_ENERGY[shader]]
    g.width = 300
    for label, cc in clos.items():
        t.links.new(cc.outputs[0], g.inputs[label])

    def col(key, d=(1.0, 1.0, 1.0, 1.0)):
        c = co.get(key)
        return (c["r"], c["g"], c["b"], c["a"]) if c else d

    c = col("_Color")
    g.inputs["Color"].default_value = (c[0], c[1], c[2], 1.0)
    if flow:
        g.inputs["Alpha"].default_value = c[3]
    else:
        s = col("_ShallowColor", (0.0, 0.0, 0.0, 1.0))
        g.inputs["Shallow Color"].default_value = (s[0], s[1], s[2], 1.0)
        s = col("_ShadowColor", (0.6, 0.6, 0.6, 1.0))
        g.inputs["Shadow Color"].default_value = (s[0], s[1], s[2], 1.0)
    oc = col("_OverrideColor")
    g.inputs["Override Color"].default_value = (oc[0], oc[1], oc[2], 1.0)
    g.inputs["Override"].default_value = fl.get("_Override", 0.0) * oc[3]
    dc = co.get("_DecolorizationContrast")
    g.inputs["Decolorize"].default_value = dc["r"] if dc else 1.0
    g.inputs["Contrast"].default_value = dc["g"] if dc else 1.0
    for name, key in (("Main", "_MainTex"), ("Light", "_LightTex")):
        s, o = _st_of(tx, key)
        g.inputs[name + " Tiling"].default_value = s
        g.inputs[name + " Offset"].default_value = o
    for name, key in (("Noise A", "_SpecularColor"), ("Noise B", "_RimGlowShadowColor")):
        c = col(key, (1.0, 1.0, 0.0, 0.0))
        g.inputs[name + " Tiling"].default_value = (c[0], c[1], 0.0)
        g.inputs[name + " Offset"].default_value = (c[2], c[3], 0.0)
    speeds = [("Noise A Speed", "_ShapeSoftness", "_ShapeFresnelScale"), ("Main Speed", "_BumpScale", "_Glossiness"),
              ("Noise B Speed", "_ShapeFresnelOffset", "_HighlightShape")]
    if not flow:
        speeds.append(("Light Speed", "_Metallic", "_ToonSpecular"))
    for name, a, k2 in speeds:
        g.inputs[name].default_value = (fl.get(a, 0.0), fl.get(k2, 0.0), 0.0)
    g.inputs["Main Distort"].default_value = fl.get("_AlbedoSmoothness", 0.0)
    g.inputs["Mask Strength" if flow else "Light Distort"].default_value = fl.get("_SpecIntensity", 0.0)
    b.new_frame("", rows=1)
    out = b.new("ShaderNodeOutputMaterial")
    t.links.new(g.outputs["Shader"], out.inputs["Surface"])
    organize(t, b, material=True)
    mat["zzz_outline"] = 0
    drop_outline(mat)
    mat.surface_render_method = "BLENDED"
    mat.use_backface_culling = (not flow) or fl.get("_Cull", 2.0) == 2.0
    if hasattr(mat, "use_transparency_overlap"):
        mat.use_transparency_overlap = True
    if not flow:
        g.inputs["Energy"].default_value = True
        g.inputs["Back Pass"].default_value = False
        energy_back(mat)
    return used


ENERGY_BACK = " Back"
ENERGY_MOD = "ZZZ Energy Back"


def energy_back(mat):
    name = mat.name + ENERGY_BACK
    old = bpy.data.materials.get(name)
    if old:
        bpy.data.materials.remove(old)
    bk = mat.copy()
    bk.name = name
    bk["zzz_energy_back_of"] = mat.name
    for k in ("gs_key",) + COPY_DROP:
        if k in bk.keys():
            del bk[k]
    for n in bk.node_tree.nodes:
        if n.type == "GROUP" and n.inputs.get("Back Pass") is not None:
            n.inputs["Back Pass"].default_value = True
    bk.surface_render_method = "DITHERED"
    bk.use_backface_culling = False
    if hasattr(bk, "use_transparency_overlap"):
        bk.use_transparency_overlap = False
    mat["zzz_energy_back"] = bk.name
    return bk


def build_energy_backs(col):
    grp = None
    out = {}
    for o in col.all_objects:
        if o.type != "MESH" or o.get("zzz_outline_of"):
            continue
        pairs = []
        for m in o.data.materials:
            bk = bpy.data.materials.get(m.get("zzz_energy_back", "")) if m else None
            if bk and (m.name, bk) not in pairs:
                pairs.append((m.name, bk))
        old = [md for md in o.modifiers if md.name.startswith(ENERGY_MOD)]
        for md in old[len(pairs):]:
            o.modifiers.remove(md)
        for k, (base, bk) in enumerate(pairs):
            grp = grp or extra_pass_group()
            mn = ENERGY_MOD if k == 0 else "%s %d" % (ENERGY_MOD, k + 1)
            md = o.modifiers.get(mn) or o.modifiers.new(mn, "NODES")
            md.node_group = grp
            ids = {i.name: i.identifier for i in grp.interface.items_tree if getattr(i, "in_out", "") == "INPUT"}
            getattr(md.properties.inputs, ids["Base Material"]).value = bpy.data.materials[base]
            getattr(md.properties.inputs, ids["Material"]).value = bk
        if pairs:
            out[o.name] = [p[1].name for p in pairs]
    return out


SH_HEAD = "NapAvatarStandardEnergyHead"
SH_HEAD_GROUP = "ZZZ Energy Head"


def build_energy_head(mat, js):
    sp = js["m_SavedProperties"]
    fl = sp["m_Floats"]
    co = sp["m_Colors"]
    tx = sp["m_TexEnvs"]
    mat.use_nodes = True
    t = mat.node_tree
    t.nodes.clear()
    b = B(t, -1400, 500)
    b.rowh = 300
    used = []
    clos = {}
    kw = js.get("m_ValidKeywords") or js.get("m_ShaderKeywords") or []
    kw = kw.split() if isinstance(kw, str) else list(kw)

    def element(word, prop):
        return (word in kw) if kw else fl.get(prop, 0.0) > 0.5

    elems = {"Ice": element("_OPENDICE_ON", "_OpendIce"), "Fire": element("_OPENDFIRE_ON", "_OpendFire"),
             "Electric": element("_OPENDELECTRIC_ON", "_OpendElectric")}
    maps = [("_RingTex", "Ring Map", "sRGB"), ("_FlowMap", "Flow Map", "Non-Color"),
            ("_FlowLight", "Flow Light", "sRGB"), ("_ColorMask", "Mask Map", "Non-Color")]
    for e, rows in (("Ice", (("_IceNormal", "Ice Normal", "Non-Color"), ("_MainTex", "Ice Map", "sRGB"))),
                    ("Fire", (("_FireNoise", "Fire Noise", "Non-Color"), ("_FireHitTex", "Fire Hit", "Non-Color"))),
                    ("Electric", (("_Electric", "Electric Map", "sRGB"), ("_LineMask", "Line Mask", "sRGB")))):
        if elems[e]:
            maps.extend(rows)
    for key, label, cs in maps:
        ent = tx.get(key)
        img = load_image(ent["m_Texture"]["Name"], cs) if ent and not ent["m_Texture"]["IsNull"] else None
        if not img:
            continue
        b.new_frame(label, rows=3, color=(0.25, 0.2, 0.15), colw=320)
        ci, cc = b.closure([("UV", "VECTOR")], [("Color", "RGBA"), ("Alpha", "FLOAT")], label)
        tn = b.new("ShaderNodeTexImage", key, image=img, interpolation="Linear", extension=wrap_of(ent))
        t.links.new(ci.outputs["UV"], tn.inputs[0])
        t.links.new(tn.outputs["Color"], cc.inputs["Color"])
        t.links.new(tn.outputs["Alpha"], cc.inputs["Alpha"])
        clos[label] = cc
        used.append(key)
    b.new_frame("", rows=1, color=(0.15, 0.2, 0.25), colw=320)
    g = b.new("ShaderNodeGroup", SH_HEAD_GROUP)
    g.node_tree = bpy.data.node_groups[SH_HEAD_GROUP]
    g.width = 300
    for label, cc in clos.items():
        t.links.new(cc.outputs[0], g.inputs[label])

    def col(key, d=(1.0, 1.0, 1.0, 1.0)):
        c = co.get(key)
        return (c["r"], c["g"], c["b"], c["a"]) if c else d

    g.inputs["UV4"].default_value = "_USE_UV4_ON" in kw or fl.get("_USE_UV4", 0.0) > 0.5
    for e, on in elems.items():
        g.inputs[e].default_value = on
    if any(elems.values()):
        sm = col("_SphereMinMax", (1.06, 3.39, 0.0, 0.0))
        g.inputs["Sphere Min"].default_value = sm[0]
        g.inputs["Sphere Max"].default_value = sm[1]
        g.inputs["Sphere Scale"].default_value = fl.get("_Sphere_Scale", 100.0)
    for e, cols, vecs, flts, mms in (
            ("Ice", (("Ice Color", "_MainColor"),), (), (("Ice Normal Scale", "_Normar_Scale", 0.0),),
             (("Ice Outline", "_IceOutLineMinMax", (3.3, 5.7)),)),
            ("Fire", (("Fire Color", "_FireColor"), ("Hit Color", "_HitColor")),
             (("Hit Speed", "_FireHitTexSpeed"), ("Fire Noise Speed", "_FireNoiseSpeed")),
             (("Fire Smoothstep", "_FireSmoothstep", 0.687),), (("Fire Outline", "_FireOutLineMinMax", (2.4, 13.4)),)),
            ("Electric", (("Electric Color", "_ElectricColor"), ("Line Color", "_LineColor")),
             (("Line Grid", "_LineMaskFlip_ColumsRows"), ("Electric Grid", "_ElectricFlip")),
             (("Line Flip Speed", "_LineMaskFlipSpeed", 50.0), ("Electric Speed", "_ElectricSpeed", 20.0)),
             (("Electric Outline", "_ElectricOutLineMinMax", (2.36, 9.19)),))):
        if not elems[e]:
            continue
        for s, k in cols:
            c = col(k, tuple(g.inputs[s].default_value))
            g.inputs[s].default_value = (c[0], c[1], c[2], 1.0)
        for s, k in vecs:
            v = col(k, tuple(g.inputs[s].default_value) + (0.0,))
            g.inputs[s].default_value = (v[0], v[1], 0.0)
        for s, k, d in flts:
            g.inputs[s].default_value = fl.get(k, d)
        for s, k, d in mms:
            v = col(k, (d[0], d[1], 0.0, 0.0))
            g.inputs[s + " Min"].default_value = v[0]
            g.inputs[s + " Max"].default_value = v[1]
    second = ("_SECONDSTAGE_ON" in kw) if kw else fl.get("_SecondStage", 0.0) > 0.5
    g.inputs["Second Stage"].default_value = second
    if second:
        for s, k in (("Inner Color 1", "_Incolor_01"), ("Inner Color 2", "_Incolor_02")):
            c = col(k, (0.0, 0.0, 0.0, 1.0))
            g.inputs[s].default_value = (c[0], c[1], c[2], 1.0)
        g.inputs["Inner Scale"].default_value = fl.get("_Scale", 1.0)
        g.inputs["Inner Speed"].default_value = fl.get("_Speed", 0.0)
    for s, k in (("Ring Color 1", "_RingTexColor_01"), ("Ring Color 2", "_RingTexColor_02"), ("Flow Color", "_Flow_Color"),
                 ("Fresnel Color", "_FresnelColor")):
        c = col(k)
        g.inputs[s].default_value = (c[0], c[1], c[2], 1.0)
    rs = col("_RingTexSpeed", (1.0, 1.0, 0.0, 0.0))
    g.inputs["Noise Tiling"].default_value = (rs[0], rs[1], 0.0)
    g.inputs["Noise Speed"].default_value = (rs[2], rs[3], 0.0)
    sp2 = col("_Scale_Point", (0.5, 0.5, 0.0, 0.0))
    g.inputs["Scale Point"].default_value = (sp2[0], sp2[1], 0.0)
    fs = col("_FlowStrength", (0.0, 0.0, 0.0, 0.0))
    g.inputs["Flow Strength"].default_value = (fs[0], fs[1], 0.0)
    for s, k, d in (("Fresnel Power", "_Fresnel_Power", 1.0), ("Fresnel Intensity", "_Fresnel_Intensity", 1.0),
                    ("Ring Scale", "_Ring_Scale", 1.0), ("Ring 1 Distort", "_RingTex01Dis", 0.0), ("Ring 2 Distort", "_RingTex02Dis", 0.0),
                    ("Ring 1 Spin", "_RingTex_Rot_01", 0.0), ("Ring 2 Spin", "_RingTex_Rot_02", 0.0), ("Scale UV", "_Scale_UV", 1.0),
                    ("Size", "_Size", 1.0), ("Flow Speed", "_FlowSpeed", 0.0)):
        g.inputs[s].default_value = fl.get(k, d)
    for name, key in (("Light", "_FlowLight"), ("Mask", "_ColorMask")):
        s, o = _st_of(tx, key)
        g.inputs[name + " Tiling"].default_value = s
        g.inputs[name + " Offset"].default_value = o
    dc = co.get("_DecolorizationContrast")
    g.inputs["Decolorize"].default_value = dc["r"] if dc else 1.0
    g.inputs["Contrast"].default_value = dc["g"] if dc else 1.0
    b.new_frame("", rows=1)
    out = b.new("ShaderNodeOutputMaterial")
    t.links.new(g.outputs["Shader"], out.inputs["Surface"])
    organize(t, b, material=True)
    mat["zzz_outline"] = 0
    drop_outline(mat)
    mat.surface_render_method = "BLENDED"
    mat.use_backface_culling = fl.get("_Cull", 0.0) == 2.0
    HEAD_MATS.add(mat.name)
    return used


HEAD_MATS = set()
FACE_CON = "ZZZ Face Target"
TRACKS = ((0, "TRACK_X", "TRACK_NEGATIVE_X"), (1, "TRACK_Y", "TRACK_NEGATIVE_Y"), (2, "TRACK_Z", "TRACK_NEGATIVE_Z"))


def is_head(m):
    return bool(m and (m.name in HEAD_MATS or (m.node_tree and any(
        n.type == "GROUP" and n.node_tree and n.node_tree.name == SH_HEAD_GROUP for n in m.node_tree.nodes))))


def face_target(col, arm):
    name = "ZZZ_FaceTarget_" + col.name
    e = bpy.data.objects.get(name)
    if not e:
        e = bpy.data.objects.new(name, None)
        e.empty_display_type = "SPHERE"
        e.empty_display_size = 0.15
        col.objects.link(e)
        e.location = (0.0, -10.0, 1.5)
    if arm and e.parent != arm:
        mw = e.matrix_world.copy()
        e.parent = arm
        e.matrix_parent_inverse = arm.matrix_world.inverted()
        e.matrix_world = mw
    e["zzz_agent"] = col.name
    c = e.constraints.get("ZZZ Follow") or e.constraints.new("COPY_LOCATION")
    c.name = "ZZZ Follow"
    if c.target is None and bpy.context.scene.camera:
        c.target = bpy.context.scene.camera
    return e


def face_pieces(o, tgt):
    arm = next((m.object for m in o.modifiers if m.type == "ARMATURE" and m.object), None)
    me = o.data
    if not arm:
        return 0
    idx = {i for i, m in enumerate(me.materials) if is_head(m)}
    names = {vg.index: vg.name for vg in o.vertex_groups}
    rot = arm.matrix_world.to_3x3().inverted() @ o.matrix_world.to_3x3()
    acc = {}
    for p in me.polygons:
        if p.material_index not in idx:
            continue
        v = me.vertices[p.vertices[0]]
        best = max((g for g in v.groups if names.get(g.group) in arm.data.bones), key=lambda g: g.weight, default=None)
        if best is None:
            continue
        bn = names[best.group]
        acc[bn] = acc.get(bn, rot @ (p.normal * 0.0)) + rot @ (p.normal * p.area)
    done = 0
    for bn, n in acc.items():
        if n.length < 1e-9:
            continue
        ln = arm.data.bones[bn].matrix_local.to_3x3().inverted() @ n
        k = max(range(3), key=lambda i: abs(ln[i]))
        pb = arm.pose.bones[bn]
        c = pb.constraints.get(FACE_CON) or pb.constraints.new("DAMPED_TRACK")
        c.name = FACE_CON
        c.target = tgt
        c.track_axis = TRACKS[k][1] if ln[k] > 0 else TRACKS[k][2]
        done += 1
    return done


SH_DISSOLVE = "Particles_Dissolve_CustomColor_Mask"
SH_DISSOLVE_GROUP = "ZZZ Particle Dissolve"
FX_KEYS = (("Main", "_MainTex", "sRGB", "_MainTexUVSpeed"), ("Mask", "_MaskTex", "Non-Color", "_MaskTexUVSpeed"),
           ("Dissolve", "_DissolveTex", "Non-Color", "_DissolveUVSpeed"), ("Distortion", "_DistortionTex", "Non-Color", "_DistortionUVSpeed"),
           ("Distortion 2", "_DistortionTex2", "Non-Color", "_Distortion2UVSpeed"), ("Ramp", "_RampTex", "sRGB", None))


def build_particle_dissolve(mat, js):
    sp = js["m_SavedProperties"]
    fl = sp["m_Floats"]
    co = sp["m_Colors"]
    tx = sp["m_TexEnvs"]
    kw = js.get("m_ValidKeywords") or js.get("m_ShaderKeywords") or []
    kw = kw.split() if isinstance(kw, str) else list(kw)
    mat.use_nodes = True
    t = mat.node_tree
    t.nodes.clear()
    b = B(t, -1400, 500)
    b.rowh = 300
    used = []
    clos = {}
    for name, key, cs, _ in FX_KEYS:
        ent = tx.get(key)
        img = load_image(ent["m_Texture"]["Name"], cs) if ent and not ent["m_Texture"]["IsNull"] else None
        if not img:
            continue
        b.new_frame(name, rows=3, color=(0.25, 0.2, 0.15), colw=320)
        ci, cc = b.closure([("UV", "VECTOR")], [("Color", "RGBA"), ("Alpha", "FLOAT")], name)
        tn = b.new("ShaderNodeTexImage", key, image=img, interpolation="Linear", extension=wrap_of(ent))
        t.links.new(ci.outputs["UV"], tn.inputs[0])
        t.links.new(tn.outputs["Color"], cc.inputs["Color"])
        t.links.new(tn.outputs["Alpha"], cc.inputs["Alpha"])
        clos[name] = cc
        used.append(key)
    b.new_frame("", rows=1, color=(0.15, 0.2, 0.25), colw=320)
    g = b.new("ShaderNodeGroup", SH_DISSOLVE_GROUP)
    g.node_tree = bpy.data.node_groups[SH_DISSOLVE_GROUP]
    g.width = 300
    for name, cc in clos.items():
        t.links.new(cc.outputs[0], g.inputs[name + " Map"])

    def f(k, d=0.0):
        return fl.get(k, d)

    def on(k):
        return f(k) > 0.5

    def has_kw(k, prop=None):
        return (k in kw) if kw else (on(prop) if prop else False)

    I = g.inputs
    I["Use Dissolve"].default_value = has_kw("_USEDISSOLVETEX_ON") and "Dissolve" in clos
    I["Use Distortion"].default_value = has_kw("_USEDISTORTIONTEXTURE_ON") and "Distortion" in clos
    I["Use Distortion 2"].default_value = has_kw("_USEDISTORTIONTEXTURE2_ON") and "Distortion 2" in clos
    I["Use Mask"].default_value = has_kw("_USEMASK_ON") and "Mask" in clos
    I["Use Ramp"].default_value = has_kw("_RAMPTEX_ON") and "Ramp" in clos
    I["Soft Edge"].default_value = has_kw("_SOFT_EDGE_ON", "_SoftEdge") and not on("_SoftEdgeUsingOldFunction")
    I["Additive"].default_value = f("_BlendMode") > 0.5 and f("_DstFactor", 10.0) == 1.0
    I["Alpha As Dissolve"].default_value = on("_UsingAlphaAsDissolve") and I["Use Dissolve"].default_value
    I["Dissolve Affects 2Tone"].default_value = on("_DissolveAffects2Tone")
    I["Ignore Vertex Color"].default_value = on("_IgnoreVertexColor")
    I["Ramp Only Alpha"].default_value = on("_RampTexOnlyAffectAlpha")
    I["Ramp Main UV"].default_value = on("_RampTex_UseMainTexUV")
    I["Main Scroll"].default_value = on("_UVMove")
    ca = co.get("_CustomDataColor") or {"r": 1.0, "g": 1.0, "b": 1.0, "a": 1.0}
    I["Color A"].default_value = (ca["r"], ca["g"], ca["b"], 1.0)
    I["Color A Alpha"].default_value = ca["a"]
    cb = co.get("_MultiplyParticleColor") or {"r": 1.0, "g": 1.0, "b": 1.0}
    I["Color B"].default_value = (cb["r"], cb["g"], cb["b"], 1.0)
    I["Color B Alpha"].default_value = cb.get("a", 1.0)
    I["Two Tone Vertex Alpha"].default_value = on("_2ToneUsingVertexAlpha")
    am = co.get("_AmbientColor") or {"r": 0.0, "g": 0.0, "b": 0.0}
    I["Ambient"].default_value = (am["r"], am["g"], am["b"], 1.0)
    for s, k, d in (("Lerp Brightness", "_LerpBrightness", 0.0), ("Dissolve Progress", "_DissolveProgress", 0.0),
                    ("Soft Range", "_SoftRange", 0.0), ("Power RGB", "_PowerRGB", 1.0), ("Power Alpha", "_PowerAlpha", 1.0),
                    ("Distortion Strength", "_DistortionIntensity_NonPSR", 0.0), ("Main Distortion", "_DistortionIntensity", 0.0),
                    ("Main Distortion 2", "_Distortion2Intensity", 0.0), ("Dissolve Distortion", "_DissolveDistortionIntensity", 0.0),
                    ("Dissolve Distortion 2", "_DissolveDistortion2Intensity", 0.0), ("Mask Distortion", "_MaskDistortionIntensity", 0.0),
                    ("Mask Distortion 2", "_MaskDistortion2Intensity", 0.0), ("Mask Affects Distortion", "_MaskAffectsDistortion", 0.0)):
        I[s].default_value = f(k, d)
    I["Alpha Fade"].default_value = f("_AlphaFade", 1.0) * f("_AlphaFade_Timeline", 1.0) * f("_OpaquenessFadeByScript", 1.0)
    for s, k in (("Color Channel", "_ColorChannelMapping"), ("Alpha Channel", "_AlphaChannelMapping"), ("Ramp Channel", "_RampTexChannelMapping"),
                 ("Dissolve Channel", "_DissolveChannel"), ("Mask Channel", "_MaskChannelMapping"),
                 ("Mask Distortion Channel", "_MaskDistortionChannelMapping"), ("Distortion Channel", "_DistortionChannel"),
                 ("Distortion 2 Channel", "_Distortion2Channel")):
        I[s].default_value = int(f(k))
    prefix = {"Main": "_MainTex", "Mask": "_MaskTex", "Dissolve": "_DissolveTex", "Distortion": "_DistortionTex",
              "Distortion 2": "_DistortionTex2", "Ramp": "_RampTex"}
    for name, key, _, speed in FX_KEYS:
        p = prefix[name]
        mode = int(f(p + "UVMode"))
        I[name + " UV Source"].default_value = 1 if mode in (1, 3) else 2 if mode == 5 else 0
        fp = int(f(p + "Flip"))
        I[name + " Rotate"].default_value = f(p + "Rotation") > 0.5
        I[name + " Flip X"].default_value = fp in (1, 3)
        I[name + " Flip Y"].default_value = fp in (2, 3)
        I[name + " Clamp U"].default_value = on(p + "ClampU")
        I[name + " Clamp V"].default_value = on(p + "ClampV")
        s, o = _st_of(tx, key)
        I[name + " Tiling"].default_value = s
        I[name + " Offset"].default_value = o
        if speed:
            v = co.get(speed) or {"r": 0.0, "g": 0.0}
            I[name + " Speed"].default_value = (v["r"], v["g"], 0.0)
    b.new_frame("", rows=1)
    out = b.new("ShaderNodeOutputMaterial")
    t.links.new(g.outputs["Shader"], out.inputs["Surface"])
    organize(t, b, material=True)
    mat["zzz_outline"] = 0
    drop_outline(mat)
    mat.surface_render_method = "BLENDED"
    if hasattr(mat, "use_transparency_overlap"):
        mat.use_transparency_overlap = True
    mat.use_backface_culling = f("_Cull", 2.0) == 2.0
    if hasattr(mat, "use_transparent_shadow"):
        mat.use_transparent_shadow = True
    return used


SH_FIRE = "Particles_SunbringerFire01"
SH_FIRE_GROUP = "ZZZ Sunbringer Fire"
FIRE_TEX_KEYS = (("Distortion", "_DistortionTex"), ("Distortion 2", "_DistortionTex2"), ("Dissolve", "_DissolveTex"),
                 ("Main", "_MainTex"), ("Mask", "_MaskTex"), ("Remap", "_Remap"), ("Remap Mul", "_RemapMul"))
FIRE_FLOATS = (("Distortion Zx", "_DistortionTexZx"), ("Distortion 2 Zx", "_DistortionTex2Zx"),
               ("Distortion Dissolve", "_DistortionTexDissolveMul"), ("Distortion 2 Dissolve", "_DistortionTex2DissolveMul"),
               ("Dissolve One Minus", "_DissolveTex_Oneminus"), ("Dissolve Progress", "_DissolveTexProgress"),
               ("Transition Completion", "_TransitionCompletion"), ("Progress Flag Key", "_DissolveTexProgressFlagKey"),
               ("DissG Flip", "_DissGUV180"), ("DissG Point", "_DissG_Point"), ("DissG Spread", "_DissG_Spread_L"),
               ("DissG Pow", "_DissG_Pow"), ("Edge Width", "_DissolveTexEdgeWidth"), ("Hardness", "_DissolveTexHardness"),
               ("Main Distort", "_MainTex_DistorMul"), ("Main Distort 2", "_MainTex_Distor2Mul"),
               ("Main Diss Distort", "_MainTex_DissDistorMul"), ("Main Radians", "_MainTex_Radians"), ("Main Alpha", "_MainTex_Alpha"),
               ("Alpha Fade", "_AlphaFade"), ("Mask Distort", "_MaskTexDistorMul"), ("Mask Distort 2", "_MaskTexDistor2Mul"),
               ("Mask Radians", "_MaskTexRadians"), ("Mask Not A", "_MaskTexNotA"), ("GradientA Distort", "_GradientA_DistorMul"),
               ("GradientA Distort 2", "_GradientA_Distor2Mul"), ("GradientA Flip", "_GradientA_180"), ("GradientA Sub", "_GradientA_Sub"),
               ("GradientA Mul", "_GradientA_Mul"), ("GradientA Min", "_GradientA_Min"), ("Pow Alpha", "_PowAlpha"),
               ("Alpha Min", "_FinalAlphaMinNew"), ("Alpha Max", "_FinalAlphaMaxNew"), ("Remap Diss Distort", "_Remap_DissDistor"),
               ("Remap Channel", "_Remap_Channel"), ("Remap Mul Alpha", "_Remap_MulFinalAlpha"), ("Remap Pow", "_Remap_Pow"),
               ("Remap Min Old", "_Remap_Minold"), ("Remap Max Old", "_Remap_Maxold"),
               ("Dissolve Color Mul Alpha", "_DissolveTex_ColorMulFinalAlpha"), ("Dissolve Edge", "_DissolveTex_Edge"),
               ("Gradient Distort", "_Gradient_DistorMul"), ("Gradient Distort 2", "_Gradient_Distor2Mul"), ("Gradient Flip", "_Gradient_180"),
               ("Gradient Sub", "_Gradient_Sub"), ("Gradient Mul", "_Gradient_Mul"), ("Gradient Min", "_Gradient_Min"),
               ("Color Mul", "_ColorMul"), ("Mask RGB", "_MaskTexRGB"), ("Mask RGB Pow", "_MaskTexRGBpow"),
               ("Mask Flag RGB", "_MaskTex_FlagRGB"), ("Pow Color", "_PowColor"), ("Opaqueness", "_OpaquenessFadeByScript"),
               ("Alpha Cutoff", "_AlphaCutoff"))
FIRE_INTS = (("Dissolve Channel", "_DissolveTexRgbChannel"), ("DissG Axis", "_DissGUV"), ("Main Alpha Channel", "_MainTexAlphaChannel"),
             ("Main RGB Channel", "_MainTexRgbChannel"), ("Mask Alpha Channel", "_MaskTexAlphaChannel"),
             ("Mask RGB Channel", "_MaskTexRgbChannel"), ("GradientA Axis", "_GradientA"), ("Gradient Axis", "_Gradient"))
FIRE_BOOLS = (("Main Clamp U", "_MainTex_ClampU"), ("Main Clamp V", "_MainTex_ClampV"), ("Mask Clamp U", "_MaskTex_ClampU"),
              ("Mask Clamp V", "_MaskTex_ClampV"))
FIRE_COLORS = (("Main Color", "_MainTexColor"), ("Mask Color", "_MaskTexColor"), ("Remap Color", "_Remap_Color"),
               ("Remap Mul Color", "_RemapMul_Color"), ("Dissolve Color", "_DissolveTex_Color"), ("Gradient White", "_Gradient_White"),
               ("Gradient Dark", "_Gradient_Dark"))
FIRE_SPEEDS = (("Distortion Speed", "_DistortionTexSpeed"), ("Distortion 2 Speed", "_DistortionTex2Speed"),
               ("Dissolve Speed", "_DissolveTexUVspeed"), ("Main Speed", "_MainTexSpeed"), ("Mask Speed", "_MaskTexSpeed"),
               ("Remap Speed", "_Remap_UVMoveSpeed"))


def build_sunbringer_fire(mat, js):
    sp = js["m_SavedProperties"]
    fl = sp["m_Floats"]
    co = sp["m_Colors"]
    tx = sp["m_TexEnvs"]
    mat.use_nodes = True
    t = mat.node_tree
    t.nodes.clear()
    b = B(t, -1400, 500)
    b.rowh = 300
    used = []
    clos = {}
    for name, key in FIRE_TEX_KEYS:
        ent = tx.get(key)
        img = load_image(ent["m_Texture"]["Name"], "sRGB") if ent and not ent["m_Texture"]["IsNull"] else None
        b.new_frame(name, rows=3, color=(0.25, 0.2, 0.15), colw=320)
        ci, cc = b.closure([("UV", "VECTOR")], [("Color", "RGBA"), ("Alpha", "FLOAT")], name)
        if img:
            tn = b.new("ShaderNodeTexImage", key, image=img, interpolation="Linear", extension=wrap_of(ent))
            t.links.new(ci.outputs["UV"], tn.inputs[0])
            t.links.new(tn.outputs["Color"], cc.inputs["Color"])
            t.links.new(tn.outputs["Alpha"], cc.inputs["Alpha"])
            used.append(key)
        else:
            cc.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
            cc.inputs["Alpha"].default_value = 1.0
        clos[name] = cc
    b.new_frame("", rows=1, color=(0.15, 0.2, 0.25), colw=320)
    g = b.new("ShaderNodeGroup", SH_FIRE_GROUP)
    g.node_tree = bpy.data.node_groups[SH_FIRE_GROUP]
    g.width = 300
    for name, cc in clos.items():
        t.links.new(cc.outputs[0], g.inputs[name + " Map"])
    I = g.inputs

    def vec(k):
        c = co.get(k)
        if c:
            return (c["r"], c["g"], c["b"], c["a"])
        v = fl.get(k)
        return (v, v, 0.0, 0.0) if v is not None else None

    for s, k in FIRE_FLOATS:
        if k in fl:
            I[s].default_value = fl[k]
    for s, k in FIRE_INTS:
        if k in fl:
            I[s].default_value = int(fl[k])
    for s, k in FIRE_BOOLS:
        I[s].default_value = fl.get(k, 0.0) > 0.5
    for s, k in FIRE_COLORS:
        c = vec(k)
        if c:
            I[s].default_value = (c[0], c[1], c[2], 1.0)
    for s, k in FIRE_SPEEDS:
        c = vec(k)
        if c:
            I[s].default_value = (c[0], c[1], 0.0)
    for name, key in FIRE_TEX_KEYS:
        s, o = _st_of(tx, key)
        I[name + " Tiling"].default_value = s
        I[name + " Offset"].default_value = o
    kw = js.get("m_ValidKeywords") or js.get("m_ShaderKeywords") or []
    kw = kw.split() if isinstance(kw, str) else list(kw)
    for s, k in (("Use Mask", "_ASE_MASKTEX_ON"), ("Use Gradient", "_ASE_GRADIENT_ON"), ("Use Gradient A", "_ASE_GRADIENTA_ON"),
                 ("Use Remap", "_ASE_REMAP_ON"), ("Use Remap Mul", "_ASE_REMAPMUL_ON")):
        I[s].default_value = (k in kw) if kw else True
    rm = vec("_RemapMul_DissDistor_Speed") or (0.0, 0.0, 0.0, 0.0)
    I["Remap Mul Diss Distort"].default_value = (rm[0], rm[1], 0.0)
    I["Remap Mul Speed"].default_value = (rm[2], rm[3], 0.0)
    b.new_frame("", rows=1)
    out = b.new("ShaderNodeOutputMaterial")
    t.links.new(g.outputs["Shader"], out.inputs["Surface"])
    organize(t, b, material=True)
    mat["zzz_outline"] = 0
    drop_outline(mat)
    mat.surface_render_method = "BLENDED"
    if hasattr(mat, "use_transparency_overlap"):
        mat.use_transparency_overlap = False
    mat.use_backface_culling = fl.get("_Cull", 0.0) == 2.0
    return used


EXTRA_GN = "ZZZ Extra Pass GN"
EXTRA_MOD = "ZZZ Extra Pass"


def extra_pass_group():
    g = bpy.data.node_groups.get(EXTRA_GN)
    if g and g.get("zzz_ver") == 1:
        return g
    if g:
        g.nodes.clear()
        g.interface.clear()
    else:
        g = bpy.data.node_groups.new(EXTRA_GN, "GeometryNodeTree")
    g.is_modifier = True
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Base Material", in_out="INPUT", socket_type="NodeSocketMaterial")
    g.interface.new_socket("Material", in_out="INPUT", socket_type="NodeSocketMaterial")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n = g.nodes
    f1 = n.new("NodeFrame")
    f1.label = "Base material faces"
    f2 = n.new("NodeFrame")
    f2.label = "Copy drawn on top"
    gi = n.new("NodeGroupInput")
    ms = n.new("GeometryNodeMaterialSelection")
    sep = n.new("GeometryNodeSeparateGeometry")
    sep.domain = "FACE"
    sm = n.new("GeometryNodeSetMaterial")
    jn = n.new("GeometryNodeJoinGeometry")
    go = n.new("NodeGroupOutput")
    for nd, (fr, x, y) in {gi: (f1, 0, 0), ms: (f1, 240, -200), sep: (f1, 480, 0), sm: (f2, 760, 0), jn: (f2, 1000, 0), go: (f2, 1240, 0)}.items():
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
    g["zzz_ver"] = 1
    return g


LAYER_RE = re.compile(r"^(.*)_(\d{2})((?:_LOD\d+)?)$")


def is_particle_json(name):
    p, _ = find_json(name)
    if not p:
        return False
    sh = normalize(read_json(p, {})).get("m_Shader", {})
    full = sh.get("Name") or globals().get("SHADER_IDS", {}).get(str(sh.get("m_PathID")), "")
    return "/Particles/" in full or full.split("/")[-1].startswith("Particles_")


def layer_passes(col):
    meshes = [o for o in col.all_objects if o.type == "MESH" and not o.get("zzz_outline_of")]
    used = {m.name.split(".")[0] for o in meshes for m in o.data.materials if m}
    out = {}
    for o in meshes:
        mats = [m for m in o.data.materials if m]
        if not mats:
            continue
        last = mats[-1].name.split(".")[0]
        m = LAYER_RE.match(last)
        if not m or m.group(2) != "01" or not is_particle_json(last):
            continue
        extra, k = [], 2
        while k < 100:
            nm = "%s_%02d%s" % (m.group(1), k, m.group(3))
            if nm in used or not find_json(nm)[0] or not is_particle_json(nm):
                break
            extra.append(nm)
            k += 1
        if extra:
            out[o.name.split(".")[0]] = (last, extra, o.data.name.split(".")[0])
    return out


def renderer_passes(col=None):
    path = next((os.path.join(ROOT, f) for f in os.listdir(ROOT) if f.endswith("_renderers.json")), None) if os.path.isdir(ROOT) else None
    if not path:
        return layer_passes(col) if col is not None else {}
    data = read_json(path)
    if data is None:
        return layer_passes(col) if col is not None else {}
    out = {}
    for r in data.get("renderers", []):
        n, mats = r.get("subMeshes") or 0, r.get("materials") or []
        if n < 1 or len(mats) <= n:
            continue
        extra = []
        for name in mats[n:]:
            if not name:
                continue
            p, _ = find_json(name)
            if not p:
                continue
            js = read_json(p)
            if js is None:
                continue
            sh = role_shader(normalize(js))
            if sh in (SH_PROXY, "NapAvatarShadowProxy") or sh.startswith("NapAvatarResetStencil") or sh.startswith("NapAvatarSetStencil"):
                continue
            extra.append(name)
        if extra:
            out[r.get("object", "")] = (mats[n - 1], extra, r.get("mesh") or "")
    return out


def short_name(n):
    return n if len(n) <= 63 else n[:55] + "_" + hashlib.sha1(n.encode("utf-8")).hexdigest()[:7]


def renderer_of(o, passes):
    names = {o.name.split(".")[0], o.data.name.split(".")[0]}
    for k, v in passes.items():
        mesh = v[2]
        cands = {k, short_name(k)} | ({mesh, short_name(mesh)} if mesh else set())
        if names & cands or (k and o.data.name.split(".")[0].endswith(k)):
            return k
    return None


def is_screen_distortion(js):
    m = mat_props(js)
    return "_DTTex" in m and "_MainTex" not in m and "_TintColor" not in m


def build_screen_distortion(mat, js):
    mat.use_nodes = True
    t = mat.node_tree
    t.nodes.clear()
    b = B(t, 0, 0)
    b.new_frame("Screen distortion", rows=2)
    tr = b.new("ShaderNodeBsdfTransparent")
    out = b.new("ShaderNodeOutputMaterial")
    t.links.new(tr.outputs[0], out.inputs["Surface"])
    organize(t, b, material=True)
    mat.surface_render_method = "BLENDED"
    mat["zzz_outline"] = 0
    mat["zzz_screen_distortion"] = 1
    return mat.name


def build_by_shader(mat, js):
    shader = role_shader(js)
    if is_screen_distortion(js):
        return build_screen_distortion(mat, js)
    if shader == SH_SCREEN:
        return build_screen(mat, js)
    if shader in SH_SCENE:
        return build_scene(mat, js)
    if shader == SH_WEAPON:
        return build_weapon(mat, js)
    if shader in SH_ENERGY:
        return build_energy(mat, js, shader)
    if shader == SH_GLITCH:
        return build_glitch(mat, js)
    if shader == SH_HEAD:
        return build_energy_head(mat, js)
    if shader == SH_DISSOLVE:
        return build_particle_dissolve(mat, js)
    if shader == SH_FIRE:
        return build_sunbringer_fire(mat, js)
    return build(mat, js)


def file_key(path, js):
    with open(path, "rb") as fh:
        h = hashlib.sha1(fh.read())
    envs = ((js or {}).get("m_SavedProperties") or {}).get("m_TexEnvs")
    for ent in (envs.values() if isinstance(envs, dict) else ()):
        tx = (ent or {}).get("m_Texture") or {}
        if tx.get("Missing"):
            h.update(str(tx.get("Name")).encode("utf-8"))
    return BUILD_KEY + h.hexdigest()[:16]


def is_fresh(mat, shader, key):
    if FORCE or mat.get("gs_key") != key or not mat.node_tree or not has_outline(mat):
        return False
    back = mat.get("zzz_energy_back")
    if back and (back not in bpy.data.materials or bpy.data.materials[back].get("zzz_energy_back_of") != mat.name):
        return False
    want = (SH_SCREEN_GROUP if shader == SH_SCREEN else SH_SCENE_GROUP if shader in SH_SCENE
            else SH_WEAPON_GROUP if shader == SH_WEAPON else SH_GLITCH_GROUP if shader == SH_GLITCH
            else SH_HEAD_GROUP if shader == SH_HEAD else SH_DISSOLVE_GROUP if shader == SH_DISSOLVE
            else SH_FIRE_GROUP if shader == SH_FIRE else SH_ENERGY.get(shader))

    def uses(n):
        if n.type != "GROUP" or not n.node_tree:
            return False
        return n.node_tree.name == want if want else (is_avatar_tree(n.node_tree) and n.node_tree.name != AV_LEGACY)

    return any(uses(n) for n in mat.node_tree.nodes)


def extra_material(name, owner, ours):
    first = bpy.data.materials.get(name)
    if first is not None and (first.get("zzz_extra_of", owner) in ours or first["zzz_extra_of"] not in bpy.data.materials):
        return first
    mine = next((m for m in bpy.data.materials if re.sub(r"\.\d{3,}$", "", m.name) == name and m.get("zzz_extra_of") in ours), None)
    return mine or bpy.data.materials.new(name)


def build_extra_passes(col):
    passes = renderer_passes(col)
    ours = {m.name for o in col.all_objects if o.type == "MESH" for m in o.data.materials if m}
    made, wired = {}, {}
    grp = None
    for o in col.all_objects:
        if o.type != "MESH" or o.get("zzz_outline_of"):
            continue
        key = renderer_of(o, passes)
        old = [m for m in o.modifiers if m.name.startswith(EXTRA_MOD)]
        if not key:
            for m in old:
                o.modifiers.remove(m)
            continue
        base, extra, _ = passes[key]
        bm = next((m for m in o.data.materials if m and m.name.split(".")[0] == base), None) or next((m for m in o.data.materials if m), None)
        if not bm:
            continue
        for m in old[len(extra):]:
            o.modifiers.remove(m)
        for k, name in enumerate(extra):
            if name not in made:
                p, _ = find_json(name)
                js = fix_textures(normalize(read_json(p, {})))
                em = extra_material(name, bm.name, ours)
                em["zzz_extra_of"] = bm.name
                key = file_key(p, js)
                still = em.get("zzz_screen_distortion") and em.get("gs_key") == key and not FORCE
                if not (still if is_screen_distortion(js) else is_fresh(em, role_shader(js), key)):
                    build_by_shader(em, js)
                    em["gs_key"] = key
                made[name] = em
            grp = grp or extra_pass_group()
            mn = EXTRA_MOD if k == 0 else "%s %d" % (EXTRA_MOD, k + 1)
            mod = o.modifiers.get(mn) or o.modifiers.new(mn, "NODES")
            mod.node_group = grp
            ids = {i.name: i.identifier for i in grp.interface.items_tree if getattr(i, "in_out", "") == "INPUT"}
            getattr(mod.properties.inputs, ids["Base Material"]).value = bm
            getattr(mod.properties.inputs, ids["Material"]).value = made[name]
        wired[o.name] = extra
    return {"built": sorted(made), "objects": wired}


SH_GLITCH = "NapAvatarEffectGlitch"
SH_GLITCH_GROUP = "ZZZ Glitch"


def build_glitch(mat, js):
    sp = js["m_SavedProperties"]
    fl = sp["m_Floats"]
    co = sp["m_Colors"]
    tx = sp["m_TexEnvs"]
    mat.use_nodes = True
    t = mat.node_tree
    t.nodes.clear()
    b = B(t, -1400, 500)
    b.rowh = 300
    used = []
    clos = {}
    for key, label, dflt in (("_BlockMaskTex", "Block Map", 0.0), ("_TransitionTex", "Transition Map", 1.0),
                             ("_OverrideOutlineTex", "Noise Map", 1.0)):
        ent = tx.get(key)
        img = load_image(ent["m_Texture"]["Name"], "Non-Color") if ent and not ent["m_Texture"]["IsNull"] else None
        b.new_frame(label, rows=3, color=(0.25, 0.2, 0.15), colw=320)
        ci, cc = b.closure([("UV", "VECTOR")], [("Color", "RGBA"), ("Alpha", "FLOAT")], label)
        if img:
            tn = b.new("ShaderNodeTexImage", key, image=img, interpolation="Linear", extension=wrap_of(ent))
            t.links.new(ci.outputs["UV"], tn.inputs[0])
            t.links.new(tn.outputs["Color"], cc.inputs["Color"])
            t.links.new(tn.outputs["Alpha"], cc.inputs["Alpha"])
            used.append(key)
        else:
            cc.inputs["Color"].default_value = (dflt, dflt, dflt, 1.0)
            cc.inputs["Alpha"].default_value = dflt
        clos[label] = cc
    b.new_frame("", rows=1, color=(0.15, 0.2, 0.25), colw=320)
    g = b.new("ShaderNodeGroup", SH_GLITCH_GROUP)
    g.node_tree = bpy.data.node_groups[SH_GLITCH_GROUP]
    g.width = 300
    for label, cc in clos.items():
        t.links.new(cc.outputs[0], g.inputs[label])

    def col(key, d):
        c = co.get(key)
        return (c["r"], c["g"], c["b"], c["a"]) if c else d

    g.inputs["Glitch"].default_value = fl.get("_Glitch", 0.0) > 0.5
    s, o = _st_of(tx, "_BlockMaskTex")
    g.inputs["Block Tiling"].default_value = s
    g.inputs["Block Offset"].default_value = o
    sp2 = col("_BlockMoveSpeed", (0.0, 0.0, 0.0, 0.0))
    g.inputs["Block Speed"].default_value = (sp2[0], sp2[1], 0.0)
    for n in "ABCD":
        c = col("_BlockColor" + n, (0.0, 0.0, 0.0, 1.0))
        g.inputs["Color " + n].default_value = (c[0], c[1], c[2], 1.0)
    oc = col("_OverrideColor", (1.0, 1.0, 1.0, 1.0))
    g.inputs["Override Color"].default_value = (oc[0], oc[1], oc[2], 1.0)
    g.inputs["Override"].default_value = fl.get("_Override", 0.0) * oc[3]
    kw = js.get("m_ValidKeywords") or js.get("m_ShaderKeywords") or []
    kw = kw.split() if isinstance(kw, str) else list(kw)
    g.inputs["Transition"].default_value = fl.get("_Transition", 0.0) > 0.5 and (not kw or "_FX_CLIP" in kw)
    g.inputs["Transition UV2"].default_value = fl.get("_OverrideOutlineUseUV2", 0.0) > 0.5
    for name, key in (("Transition", "_TransitionTex"), ("Noise", "_OverrideOutlineTex")):
        s, o = _st_of(tx, key)
        g.inputs[name + " Tiling"].default_value = s
        g.inputs[name + " Offset"].default_value = o
    g.inputs["Transition Width"].default_value = fl.get("_TransitionWidth", 0.0)
    g.inputs["Transition Completion"].default_value = fl.get("_TransitionCompletion", 0.0)
    c = col("_TransitionColor", (1.0, 1.0, 1.0, 1.0))
    g.inputs["Transition Color"].default_value = (c[0], c[1], c[2], 1.0)
    b.new_frame("", rows=1)
    out = b.new("ShaderNodeOutputMaterial")
    t.links.new(g.outputs["Shader"], out.inputs["Surface"])
    organize(t, b, material=True)
    mat["zzz_outline"] = 0
    drop_outline(mat)
    mat.surface_render_method = "DITHERED"
    mat.use_backface_culling = fl.get("_Cull", 2.0) == 2.0
    return used


REFL_DIR = os.path.join(SHARED_DIR, "reflection")


def weapon_cube(name):
    p = os.path.join(REFL_DIR, "cubes.json")
    m = json.load(open(p, encoding="utf-8-sig")) if os.path.exists(p) else {}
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
        mn = b.new("ShaderNodeTexImage", "MatCap", image=mimg, interpolation="Linear", extension=wrap_of(ent))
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
    drop_outline(mat)
    if outline:
        om = mat.copy()
        om.name = oname
        om["zzz_outline"] = 0
        om["zzz_outline_of"] = mat.name
        for k in COPY_DROP:
            if k in om.keys():
                del om[k]
        og = next(n for n in om.node_tree.nodes if n.type == "GROUP" and n.node_tree and n.node_tree.name == SH_WEAPON_GROUP)
        og.inputs["Outline Pass"].default_value = True
        oo = next(n for n in om.node_tree.nodes if n.type == "OUTPUT_MATERIAL")
        om.node_tree.links.new(og.outputs["Displacement"], oo.inputs["Displacement"])
        om.displacement_method = "DISPLACEMENT"
        om.use_backface_culling = True
        om.use_backface_culling_shadow = True
        if hasattr(om, "use_transparent_shadow"):
            om.use_transparent_shadow = True
        mat["zzz_outline_mat"] = om.name
        mat["zzz_keep_outline"] = om
    return sorted(imgs) + (["reflection"] if ref else [])


def screen_props(o):
    for k, v, lo, hi in (("zzz_screen_index", 0, 0, 255), ("zzz_screen_cols", 1, 1, 16), ("zzz_screen_rows", 1, 1, 16)):
        if k not in o.keys():
            o[k] = v
        o.id_properties_ui(k).update(min=lo, max=hi, soft_min=lo, soft_max=hi)


report = {}
col = bpy.data.collections[AGENT]
done = set()
for o in parts_of(col):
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
        js = read_json(p)
        if js is None:
            report[mat.name] = "damaged json"
            continue
        js = fix_textures(normalize(js))
        shader = role_shader(js)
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
            key = file_key(p, js)
            if is_fresh(mat, shader, key):
                report[mat.name] = "unchanged"
            elif shader == SH_SCREEN:
                report[mat.name] = build_screen(mat, js)
            elif shader in SH_SCENE:
                report[mat.name] = build_scene(mat, js)
            elif shader == SH_WEAPON:
                report[mat.name] = build_weapon(mat, js)
            elif shader in SH_ENERGY:
                report[mat.name] = build_energy(mat, js, shader)
            elif shader == SH_GLITCH:
                report[mat.name] = build_glitch(mat, js)
            elif shader == SH_HEAD:
                report[mat.name] = build_energy_head(mat, js)
            elif shader == SH_DISSOLVE:
                report[mat.name] = build_particle_dissolve(mat, js)
            elif shader == SH_FIRE:
                report[mat.name] = build_sunbringer_fire(mat, js)
            else:
                report[mat.name] = build(mat, js)
            mat["gs_key"] = key
            done.add(mat.name)
    o["zzz_roles"] = ",".join(sorted(roles))
    o.shadow_terminator_geometry_offset = 1.0
    o.shadow_terminator_normal_offset = 0.01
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
if GUN_MATS:
    for o in col.all_objects:
        if o.type == "MESH" and not o.get("zzz_outline_of") and any(m and m.name in GUN_MATS for m in o.data.materials):
            report["gun eye: " + o.name] = gun_eye_positions(o)
report["extra passes"] = build_extra_passes(col)
report["energy backs"] = build_energy_backs(col)
heads = [o for o in col.all_objects if o.type == "MESH" and not o.get("zzz_outline_of") and any(is_head(m) for m in o.data.materials)]
if heads:
    tgt = face_target(col, next((m.object for o in heads for m in o.modifiers if m.type == "ARMATURE" and m.object), None))
    for o in heads:
        report["face target: " + o.name] = face_pieces(o, tgt)
meshes = [o for o in col.all_objects if o.type == "MESH"]
hairs ={o.name for o in meshes if not o.get("zzz_outline_of") and "hair" in o.get("zzz_roles", "").split(",")}
for o in meshes:
    src = o.get("zzz_outline_of") or o.name
    if hairs:
        o["zzz_hs_nocast"] = 0.0 if src in hairs else 1.0
    elif "zzz_hs_nocast" in o.keys():
        del o["zzz_hs_nocast"]
pairs = []
if FORMS and os.path.exists(FORMS):
    for fm in (read_json(FORMS, {}).get("forms") or {}).values():
        pairs += list(fm["swap"].items())
        for nm in list(fm["swap"].keys()) + list(fm["swap"].values()):
            p = os.path.join(MATS, nm + ".json")
            if nm in done or not os.path.exists(p):
                continue
            js = read_json(p)
            if js is None:
                continue
            js = fix_textures(normalize(js))
            mat = bpy.data.materials.get(nm) or bpy.data.materials.new(nm)
            mat.use_fake_user = False
            key = file_key(p, js)
            if not FORCE and mat.get("gs_key") == key and mat.node_tree and len(mat.node_tree.nodes) and has_outline(mat):
                report[nm] = "unchanged"
            else:
                report[nm] = build(mat, js)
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
