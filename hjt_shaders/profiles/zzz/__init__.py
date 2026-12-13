import hashlib
import json
import os
import re
import sys

import bpy

from ... import core, datacheck, fx_kit, gamedata, icons, ui_kit
from . import playables, view_sync
from .view_sync import FACE_LIGHT, copy_light, sync_face_light, sync_outlines

ID = "zzz"
NAME = "Zenless Zone Zero"
DESCRIPTION = "ZZZ NapAvatarStandard toon shader (body, face SDF, eye, matcap, hair stencil, LUT grade)"
ORDER = 10

HERE = os.path.dirname(__file__)
BUILD = os.path.join(HERE, "build")
SWITCHES = ("MatCap", "Specular", "Rim", "Emission", "Hair Shadow", "Cloth Shading", "See Through", "SSS", "Nose Line",
            "Soft Shadows")
SHADER_GROUP = "ZZZ Avatar Standard"
LIGHT_NAME = "ZZZ_Light"
GROUP_PREFIX = "ZZZ "
POST = {"compositor": "ZZZ Compositor", "grade": "ZZZ Character Grade", "bloom": "ZZZ Bloom", "tonemap": "ZZZ Game Tonemap"}


def find_model(folder):
    return core.find_model(folder)


def detect(folder):
    fbx = find_model(folder)
    if not fbx:
        return False
    mats = os.path.join(os.path.dirname(fbx), "Materials")
    if not os.path.isdir(mats):
        return False
    lib = _lib()
    for f in os.listdir(mats):
        if f.endswith(".json"):
            with open(os.path.join(mats, f), encoding="utf-8") as fh:
                js = json.load(fh)
            name = lib["shader_name"](js)
            full = (lib["normalize"](js).get("m_Shader") or {}).get("Name", "")
            if "NapAvatar" in name or "NapStencil" in name or full in ("miHoYo/Scene/Lit", "miHoYo/Scene/Weapon"):
                return True
    return False


def forms_path(char_dir, model_dir):
    cands = [os.path.join(char_dir, "forms.json")]
    if model_dir:
        cands += [os.path.join(model_dir, "forms.json"), os.path.join(os.path.dirname(model_dir), "forms.json")]
    for p in cands:
        if os.path.exists(p):
            return p
    return ""


def _lib():
    ns = {"__name__": "zzz_lib"}
    core.run_script(os.path.join(BUILD, "zzz_lib.py"), ns)
    return ns


def run(script, **extra):
    ns = _lib()
    ns["__name__"] = "zzz"
    ns["DATA"] = gamedata.root(ID)
    gamedata.relink(ID)
    ns.update(extra)
    return core.run_script(os.path.join(BUILD, script), ns)


def characters():
    out = []
    for c in bpy.data.collections:
        if c.get("gs_game") == ID:
            out.append(c)
        elif any(o.get("zzz_agent") == c.name for o in c.objects):
            out.append(c)
    return out


def char_ctx(col):
    md = col.get("gs_model_dir", "")
    cd = playables.data_dir(col)
    return {"AGENT": col.name, "MODEL_DIR": md, "CHAR_DIR": cd, "SIG_PATH": playables.data_file(col, "signature_weapon"),
            "FORMS": forms_path(cd, md)}


def import_model(fbx, agent, then=None):
    return core.import_model(fbx, agent, "zzz_agent", then)


def src_hash(*names):
    h = hashlib.sha1()
    for n in names:
        with open(os.path.join(BUILD, n), "rb") as f:
            h.update(f.read())
    return h.hexdigest()[:16]


def _group_links():
    keep = []
    for m in bpy.data.materials:
        t = m.node_tree
        for l in (t.links if t else ()):
            ends = (l.from_node, l.to_node)
            if any(n.type == "GROUP" and n.node_tree and n.node_tree.name.startswith("ZZZ ") for n in ends):
                keep.append((m.name, l.from_node.name, l.from_socket.name, l.to_node.name, l.to_socket.name))
    return keep


def _restore_links(keep):
    made = 0
    for mn, fn, fs, tn, ts in keep:
        m = bpy.data.materials.get(mn)
        t = m.node_tree if m else None
        a = t.nodes.get(fn) if t else None
        b = t.nodes.get(tn) if t else None
        so = a.outputs.get(fs) if a else None
        si = b.inputs.get(ts) if b else None
        if so and si and not si.is_linked:
            t.links.new(so, si)
            made += 1
    return made


def _group_values():
    keep = {}
    for m in bpy.data.materials:
        for n in (m.node_tree.nodes if m.node_tree else ()):
            if n.type == "GROUP" and n.node_tree and n.node_tree.name.startswith("ZZZ "):
                vals = {}
                for s in n.inputs:
                    if s.is_linked or not hasattr(s, "default_value"):
                        continue
                    v = s.default_value
                    vals[s.name] = tuple(v) if hasattr(v, "__len__") and not isinstance(v, str) else v
                keep[(m.name, n.name)] = vals
    return keep


def _restore_values(keep):
    n_set = 0
    for (mn, nn), vals in keep.items():
        m = bpy.data.materials.get(mn)
        n = m.node_tree.nodes.get(nn) if m and m.node_tree else None
        if not n:
            continue
        for k, v in vals.items():
            s = n.inputs.get(k)
            if s is None or s.is_linked:
                continue
            try:
                s.default_value = v
                n_set += 1
            except (TypeError, ValueError, AttributeError):
                pass
    return n_set


HEAD_PREFIX = "ZZZ_Head_"


def tidy_heads():
    moved, removed = [], []
    for o in [o for o in bpy.data.objects if o.type == "EMPTY" and o.name.startswith(HEAD_PREFIX)]:
        col = bpy.data.collections.get(o.name[len(HEAD_PREFIX):])
        if col is None or not any(x.type == "ARMATURE" for x in col.objects):
            removed.append(o.name)
            bpy.data.objects.remove(o)
            continue
        if o.name not in col.objects:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            col.objects.link(o)
            o["zzz_agent"] = col.name
            moved.append(o.name)
    return {"moved": moved, "removed": removed}


def ensure_shared(force=False):
    out = {"heads": tidy_heads()}
    hg = src_hash("build_groups.py", "zzz_lib.py")
    g = bpy.data.node_groups.get(SHADER_GROUP)
    lost = bool(g) and any(n not in bpy.data.node_groups for n in g.get("gs_keep", {}).keys())
    if force or not g or g.get("gs_hash") != hg or lost:
        ns = bpy.app.driver_namespace
        pend = ns.get("hjt_zzz_pending", {"links": [], "values": {}})
        keep = dict(pend["values"])
        keep.update(_group_values())
        links = list(dict.fromkeys(pend["links"] + _group_links()))
        ns["hjt_zzz_pending"] = {"links": links, "values": keep}
        out["groups"] = run("build_groups.py")
        bpy.data.node_groups[SHADER_GROUP]["gs_hash"] = hg
        out["kept_links"] = _restore_links(links)
        out["kept_values"] = _restore_values(keep)
        ns.pop("hjt_zzz_pending", None)
    out["light"] = run("setup_light.py")
    hc = src_hash("build_grade.py", "zzz_lib.py")
    c = bpy.data.node_groups.get("ZZZ Compositor")
    if force or not c or c.get("gs_hash") != hc or bpy.context.scene.compositing_node_group != c:
        keep = {}
        for n in (c.nodes if c else ()):
            if n.type == "GROUP" and n.node_tree:
                keep[n.node_tree.name] = {s.name: (tuple(s.default_value) if hasattr(s.default_value, "__len__")
                                                   and not isinstance(s.default_value, str) else s.default_value)
                                          for s in n.inputs if not s.is_linked and hasattr(s, "default_value")}
        out["grade"] = run("build_grade.py")
        c = bpy.data.node_groups["ZZZ Compositor"]
        c["gs_hash"] = hc
        kept = 0
        for n in c.nodes:
            for k, v in keep.get(n.node_tree.name if n.type == "GROUP" and n.node_tree else "", {}).items():
                s = n.inputs.get(k)
                if s is not None and not s.is_linked:
                    try:
                        s.default_value = v
                        kept += 1
                    except (TypeError, ValueError, AttributeError):
                        pass
        out["kept_comp_values"] = kept
    return out


KEPT_MSG = ("This model's game files aren't on this computer, so the shader saved in the file was kept "
            "and its effect controls were reconnected")


def has_game_files(col):
    md = col.get("gs_model_dir", "") if col else ""
    return bool(md) and os.path.isdir(md)


def build_character(col, force=False):
    playables.tag(col)
    ctx = char_ctx(col)
    if not has_game_files(col):
        fx_kit.wire_fx(col, _me())
        return {"skipped": KEPT_MSG}
    g = bpy.data.node_groups.get(SHADER_GROUP)
    key = src_hash("build_materials.py", "zzz_lib.py") + (g.get("gs_hash", "") if g else "")
    out = {"materials": len(run("build_materials.py", FORCE=force, BUILD_KEY=key, **ctx))}
    roles = ",".join(o.get("zzz_roles", "") for o in col.objects)
    if ctx["FORMS"]:
        out["form"] = run("set_form.py", FORM=col.get("zzz_form", "1"), **ctx)
    out["outline"] = run("build_outline.py", **ctx)
    if "face" in roles.split(","):
        out["head"] = run("setup_head.py", **ctx)
        if "hair_proxy" in roles:
            out["stencil"] = run("build_hair_stencil.py", **ctx)
        if "seethrough" in roles.split(","):
            out["seethrough"] = run("build_seethrough.py", **ctx)
    sc = bpy.context.scene
    out["shadows"] = set_shadows(sc, bool(sc.get("zzz_self_shadow", 1)), bool(sc.get("zzz_cast_shadow", 1)))
    rig = bangboo_rig(col)
    if rig:
        out["bangboo_faces"] = wire_bangboo(rig)
    out["fx_states"] = fx_kit.restore_states(_me(), col)
    out["fx_speed"] = wire_fx_speed(col)
    out["env_lights"] = sync_env_lights()
    out["missing"] = datacheck.store(col, (gamedata.root(ID),), lambda m: m.name.startswith("ZZZ "))
    return out


FX_PREFIX = "zzz_fx_"
OUTLINE_SCALE = "zzz_outline_scale"
FX_OLD = {"zzz_fx_speed": "speed", "zzz_fx_angle": "angle", "zzz_fx_size": "size", "zzz_fx_bright": "bright", "zzz_fx_tint": "tint"}


def _me():
    return sys.modules[__name__]


def fx_root(col):
    return fx_kit.fx_root(col, _me())


def wire_fx_speed(col):
    return fx_kit.wire_fx(col, _me())


def fx_live_missing(root):
    return fx_kit.live_missing(root, _me())


def fx_migrate(root, col):
    if "zzz_fx_speed" in col.keys():
        root.hjt_fx.speed = float(col["zzz_fx_speed"])
        del col["zzz_fx_speed"]
    for old, new in FX_OLD.items():
        if old in root.keys():
            v = root[old]
            setattr(root.hjt_fx, new, tuple(v) if hasattr(v, "__len__") else float(v))
            del root[old]
    cb = fx_kit.channelbag(root)
    for fc in (cb.fcurves if cb else ()):
        for old, new in FX_OLD.items():
            if fc.data_path == '["%s"]' % old:
                fc.data_path = "hjt_fx." + new


def prefab_name(col):
    if not col:
        return ""
    roots = [o for o in col.all_objects if o.parent is None or o.parent.name not in col.all_objects]
    for o in roots:
        if not re.match(r"^Armature(\.\d+)?$", o.name):
            return re.sub(r"\.\d+$", "", o.name)
    arm = next((o for o in col.all_objects if o.type == "ARMATURE"), None)
    if arm and arm.data.bones:
        return re.sub(r"\.\d+$", "", arm.data.bones[0].name)
    return ""


KIND_PREFIX = (("monster_", "monster"), ("bangboo_", "bangboo"), ("weapon_", "weapon"), ("npccrowd", "npc"),
               ("timeline_npc", "npc"), ("npc_", "npc"), ("device_", "prop"), ("prop_", "prop"), ("static_", "prop"),
               ("scene_", "prop"))


def char_kind(col):
    if not col:
        return "other"
    k = col.get("gs_kind")
    if k:
        return k
    pre = prefab_name(col).lower()
    for p, kind in KIND_PREFIX:
        if pre.startswith(p):
            return kind
    if pre.startswith("avatar_"):
        hit = playables.identify([pre, col.name], [o.name for o in col.all_objects if o.type == "MESH"])
        return "agent" if hit and hit.get("playable") else "npc"
    arm = next((o for o in col.all_objects if o.type == "ARMATURE"), None)
    if arm is None:
        return "prop"
    if "HitCollider" in arm.data.bones:
        return "monster"
    if col.get("zzz_agent_key"):
        return "agent" if col.get("zzz_playable") else "npc"
    return "other"


FX_MOVING = (("Glow Maps", ("Glow Tex Speed", "Glow Mask Speed")),
             ("Glow B Maps", ("Glow B Tex Speed", "Glow B Mask Speed")),
             ("Screen Maps", ("Screen UV Move",)))


def _nonzero(v):
    return any(abs(float(x)) > 1e-6 for x in (v if hasattr(v, "__len__") else [v]))


def has_moving_fx(col):
    if not col:
        return False
    for o in col.all_objects:
        if o.type != "MESH" or o.get("zzz_outline_of"):
            continue
        for m in o.data.materials:
            if not m or not m.node_tree:
                continue
            for n in m.node_tree.nodes:
                if n.type != "GROUP" or not n.node_tree:
                    continue
                if n.node_tree.name == "ZZZ Weapon" and "MatCap UV Speed" in n.inputs and _nonzero(n.inputs["MatCap UV Speed"].default_value):
                    return True
                if n.node_tree.name != SHADER_GROUP:
                    continue
                for maps, speeds in FX_MOVING:
                    if maps in n.inputs and n.inputs[maps].is_linked and any(
                            s in n.inputs and _nonzero(n.inputs[s].default_value) for s in speeds):
                        return True
                if "Screen Blink" in n.inputs and n.inputs["Screen Maps"].is_linked and n.inputs["Screen Blink"].default_value:
                    return True
    return False


def has_fx(col):
    if not col:
        return False
    for o in col.all_objects:
        if o.type != "MESH" or o.get("zzz_outline_of"):
            continue
        for m in o.data.materials:
            if not m or not m.node_tree:
                continue
            if m.get("zzz_wengine"):
                return True
            for n in m.node_tree.nodes:
                if n.type == "GROUP" and n.node_tree and n.node_tree.name == SHADER_GROUP:
                    if any(k in n.inputs and n.inputs[k].default_value for k in ("Glow Always", "Glow B Always", "Screen Always")):
                        return True
    return False


def show(name):
    def walk(lc):
        yield lc
        for c in lc.children:
            yield from walk(c)
    names = {c.name for c in characters()}
    for lc in walk(bpy.context.view_layer.layer_collection):
        if lc.name in names:
            lc.exclude = lc.name != name
    gs = getattr(bpy.context.scene, "hjt_shaders", None)
    if gs is not None and name in names:
        try:
            gs.character = name
        except Exception:
            pass


def apply(context, folder, then=None):
    fbx = find_model(folder)
    if not fbx:
        raise RuntimeError("no .fbx in " + folder)
    agent = os.path.splitext(os.path.basename(fbx))[0]
    model_dir = os.path.dirname(fbx)

    def finish(col, imported):
        col["gs_game"] = ID
        col["gs_model_dir"] = model_dir
        playables.tag(col)
        show(agent)
        info = {"imported": imported, "shared": ensure_shared()}
        info.update(build_character(col))
        info["check"] = run("check_trees.py")
        return agent, info

    show(agent)
    if then is not None:
        col, imported = import_model(fbx, agent, then=lambda c: then(*finish(c, "hjt_fbx_plus")))
        if imported == "pending":
            return agent, {"pending": "Importing with HJT FBX+"}
    else:
        col, imported = import_model(fbx, agent)
    return finish(col, imported)


def rebuild(context, hard=False):
    chars = characters()
    out = {"shared": ensure_shared(force=hard)} if not chars or any(has_game_files(c) for c in chars) else {}
    for col in chars:
        out[col.name] = build_character(col, force=hard)
    out["check"] = run("check_trees.py")
    return out


def _shader_nodes(col):
    seen = set()
    for o in col.objects:
        if o.type != "MESH":
            continue
        for m in o.data.materials:
            if not m or not m.node_tree or m.name in seen or m.get("zzz_outline_of"):
                continue
            seen.add(m.name)
            for n in m.node_tree.nodes:
                if n.type == "GROUP" and n.node_tree and n.node_tree.name == SHADER_GROUP:
                    yield m, n


def _visible(col):
    def walk(lc):
        yield lc
        for c in lc.children:
            yield from walk(c)
    lc = next((l for l in walk(bpy.context.view_layer.layer_collection) if l.collection == col), None)
    return bool(lc) and not lc.exclude


def _active(context):
    cs = characters()
    name = context.scene.hjt_shaders.character
    col = bpy.data.collections.get(name)
    if col and col in cs and _visible(col):
        return col
    vis = [c for c in cs if _visible(c)]
    if vis:
        return vis[0]
    if col and col in cs:
        return col
    return cs[0] if cs else None


class HJT_OT_zzz_show(bpy.types.Operator):
    bl_idname = "hjt_shaders.zzz_show"
    bl_label = "Show Character"
    bl_description = ("Click: make this the active character (the panel edits it) and show it, other characters stay visible. "
                      "Ctrl+Click: show only this character (keeps Blender light)")
    name: bpy.props.StringProperty()
    solo: bpy.props.BoolProperty(options={"SKIP_SAVE"})

    def invoke(self, context, event):
        self.solo = event.ctrl
        return self.execute(context)

    def execute(self, context):
        if self.solo:
            show(self.name)
        else:
            core.set_char_visible(self.name, True)
        context.scene.hjt_shaders.character = self.name
        return {"FINISHED"}


class HJT_OT_zzz_rebuild_char(bpy.types.Operator):
    bl_idname = "hjt_shaders.zzz_rebuild_char"
    bl_label = "Rebuild Character"
    bl_description = "Rebuild this character's materials, head and hair stencil from its model folder"
    name: bpy.props.StringProperty()

    def execute(self, context):
        col = bpy.data.collections.get(self.name)
        if has_game_files(col):
            ensure_shared()
        info = build_character(col, force=True)
        print("[HJT_Shaders] zzz", self.name, info)
        if "skipped" in info:
            self.report({"WARNING"}, info["skipped"])
        return {"FINISHED"}


class HJT_OT_zzz_form(bpy.types.Operator):
    bl_idname = "hjt_shaders.zzz_form"
    bl_label = "Set Form"
    bl_description = "Switch the character's form (meshes, material variants, hair shadow proxy)"
    name: bpy.props.StringProperty()
    form: bpy.props.StringProperty()

    def execute(self, context):
        col = bpy.data.collections.get(self.name)
        info = run("set_form.py", FORM=self.form, **char_ctx(col))
        run("build_outline.py", **char_ctx(col))
        roles = ",".join(o.get("zzz_roles", "") for o in col.objects).split(",")
        if "face" in roles:
            run("setup_head.py", **char_ctx(col))
            if "seethrough" in roles:
                run("build_seethrough.py", **char_ctx(col))
        if any("hair_proxy" in o.get("zzz_roles", "") for o in col.objects):
            run("build_hair_stencil.py", **char_ctx(col))
        sync_env_lights()
        self.report({"INFO"}, "Form %s (%s)" % (self.form, info.get("label")))
        return {"FINISHED"}


class HJT_OT_zzz_rim_type(bpy.types.Operator):
    bl_idname = "hjt_shaders.zzz_rim_type"
    bl_label = "Rim Type"
    bl_description = ("Soft: the game's rim light, a soft glow on the edges facing away from the camera. "
                      "Hard: a clamped rim line that stays on the outer edges of the character, drawn on screen")
    bl_options = {"UNDO"}
    mode: bpy.props.IntProperty(min=0, max=1)

    def execute(self, context):
        sc = context.scene
        sc["zzz_rim_type"] = self.mode
        sc.update_tag()
        t = getattr(sc, "compositing_node_group", None)
        if t:
            t.update_tag()
        return {"FINISHED"}


class HJT_OT_zzz_st_mode(bpy.types.Operator):
    bl_idname = "hjt_shaders.zzz_st_mode"
    bl_label = "See-through Mode"
    bl_description = ("Dithered: the fringe turns see-through in the viewport and in renders. "
                      "Blend: final renders (F12) show the eyes and brows through the fringe exactly like the game, "
                      "from any angle; the viewport keeps the dithered look")
    bl_options = {"UNDO"}
    mode: bpy.props.IntProperty(min=0, max=1)

    def execute(self, context):
        sc = context.scene
        sc["zzz_st_mode"] = self.mode
        n = view_sync.exact_layer(sc)
        t = getattr(sc, "compositing_node_group", None)
        if t:
            t.update_tag()
        self.report({"INFO"}, "See-through: %s" % ("Blend in F12 renders (%d faces)" % n if self.mode else "Dithered"))
        return {"FINISHED"}


def is_seethrough_only(m):
    if "zzz_seethrough" in m.keys():
        return bool(m["zzz_seethrough"])
    base = m.name.split(".")[0]
    return base.endswith("_Hair_T") or base.endswith("_Hair_Pro_T")


class HJT_OT_zzz_switch(bpy.types.Operator):
    bl_idname = "hjt_shaders.zzz_switch"
    bl_label = "Toggle Shader Feature"
    bl_description = "Turn a shader feature on or off on every material of the active character"
    name: bpy.props.StringProperty()
    switch: bpy.props.StringProperty()
    value: bpy.props.BoolProperty()

    def execute(self, context):
        col = bpy.data.collections.get(self.name)
        if col and self.switch == "Rim":
            col["zzz_rim_on"] = 1 if self.value else 0
        for m, n in _shader_nodes(col):
            if self.switch == "MatCap" and not n.inputs["MatCap Map"].is_linked:
                continue
            if self.switch == "See Through":
                if not n.inputs["See Through Map"].is_linked:
                    n.inputs["See Through"].default_value = False
                    continue
                if is_seethrough_only(m):
                    n.inputs["Transparent"].default_value = self.value
            if self.switch in n.inputs:
                n.inputs[self.switch].default_value = self.value
            om = _shader_node_of(bpy.data.materials.get(m.get("zzz_outline_mat", "")))
            if om and self.switch in om.inputs:
                om.inputs[self.switch].default_value = self.value
        return {"FINISHED"}


BLOCKERS = "ZZZ Shadow Blockers"


def set_shadows(scene, self_on, cast_on):
    scene["zzz_self_shadow"] = int(self_on)
    scene["zzz_cast_shadow"] = int(cast_on)
    col = bpy.data.collections.get(BLOCKERS) or bpy.data.collections.new(BLOCKERS)
    for c in list(col.children):
        col.children.unlink(c)
    for o in list(col.objects):
        col.objects.unlink(o)
    blocker, enable = None, 1.0
    if self_on != cast_on:
        for c in characters():
            col.children.link(c)
        for ch in col.collection_children:
            ch.light_linking.link_state = "INCLUDE" if self_on else "EXCLUDE"
        blocker = col
    elif not self_on:
        enable = 0.0
    for o in scene.objects:
        if o.type != "LIGHT" or not (o.name == LIGHT_NAME or "zzz_rim_color" in o.data.keys()):
            continue
        o.light_linking.blocker_collection = blocker
        for idb in (o, o.data):
            idb["zzz_shadow_enable"] = enable
        o.data.update_tag()
    return {"blocker": blocker.name if blocker else None, "enable": enable}


FACE_RECEIVERS = "ZZZ Face Light Receivers"


def face_objects():
    out = []
    for col in characters():
        for o in col.all_objects:
            if o.type != "MESH":
                continue
            src = bpy.data.objects.get(o.get("zzz_outline_of", "")) if o.get("zzz_outline_of") else o
            if src and {"face_sdf", "screen"} & set(src.get("zzz_roles", "").split(",")):
                out.append(o)
    return out


def light_excludes():
    return face_objects() + env_pbr_objects() if bpy.data.objects.get(LIGHT_NAME) else []


ENV_EXCLUDES = "ZZZ ENV Light Excludes"
SH_SCENE_PBR = "ZZZ Scene PBR"


def env_pbr_objects():
    out = []
    for col in characters():
        if not env_off(col):
            continue
        for o in col.all_objects:
            if o.type == "MESH" and any(m and m.node_tree and any(n.type == "GROUP" and n.node_tree and n.node_tree.name == SH_SCENE_PBR
                                                                    for n in m.node_tree.nodes) for m in o.data.materials):
                out.append(o)
    return out


def _env_exclude_other_lights(pbr):
    ex = bpy.data.collections.get(ENV_EXCLUDES)
    if not pbr:
        for L in bpy.data.objects:
            if L.type == "LIGHT" and ex and L.light_linking.receiver_collection == ex:
                L.light_linking.receiver_collection = None
        if ex:
            bpy.data.collections.remove(ex)
        return 0
    ex = ex or bpy.data.collections.new(ENV_EXCLUDES)
    for o in list(ex.objects):
        if o not in pbr:
            ex.objects.unlink(o)
    for o in pbr:
        if o.name not in ex.objects:
            ex.objects.link(o)
    for co in ex.collection_objects:
        co.light_linking.link_state = "EXCLUDE"
    n = 0
    for L in bpy.data.objects:
        if L.type != "LIGHT" or L.name in (LIGHT_NAME, FACE_LIGHT) or L.get("zzz_light_id") or L.get("zzz_face_of"):
            continue
        if L.light_linking.receiver_collection in (None, ex):
            L.light_linking.receiver_collection = ex
            n += 1
    return n


def post_light_link(lo):
    faces = face_objects()
    fl = bpy.data.objects.get(FACE_LIGHT)
    rc = bpy.data.collections.get(FACE_RECEIVERS)
    if not faces:
        if fl:
            ld = fl.data
            bpy.data.objects.remove(fl)
            if ld and ld.users == 0:
                bpy.data.lights.remove(ld)
        if rc:
            bpy.data.collections.remove(rc)
        return []
    if not fl:
        fl = bpy.data.objects.new(FACE_LIGHT, bpy.data.lights.new(FACE_LIGHT, "SUN"))
        for c in lo.users_collection:
            c.objects.link(fl)
        con = fl.constraints.new("COPY_TRANSFORMS")
        con.target = lo
        fl.hide_select = True
    rc = rc or bpy.data.collections.new(FACE_RECEIVERS)
    for o in list(rc.objects):
        if o not in faces:
            rc.objects.unlink(o)
    for o in faces:
        if o.name not in rc.objects:
            rc.objects.link(o)
    for co in rc.collection_objects:
        co.light_linking.link_state = "INCLUDE"
    fl.light_linking.receiver_collection = rc
    sync_face_light(lo, fl)
    sync_env_lights()
    return [o.name for o in faces]


CHAR_LIGHT = "ZZZ_Light_"
CHAR_FACE_LIGHT = "ZZZ_Light_Face_"
SUN_DIR = ("cos(rz)*sin(ry)*cos(rx)+sin(rz)*sin(rx)", "sin(rz)*sin(ry)*cos(rx)-cos(rz)*sin(rx)", "cos(ry)*cos(rx)")


def env_off(col):
    return bool(col and col.get("zzz_env_off", 0))


def char_lights(col):
    return bpy.data.objects.get(CHAR_LIGHT + col.name), bpy.data.objects.get(CHAR_FACE_LIGHT + col.name)


def light_object(context=None):
    col = _active(context or bpy.context)
    if env_off(col):
        lo, _ = char_lights(col)
        if lo:
            return lo
    return bpy.data.objects.get(LIGHT_NAME)


def env_lights(context):
    col = _active(context)
    if not col:
        return None
    return "hjt_shaders.zzz_env_lights", col.name, not env_off(col)


def _light_id(col):
    if not col.get("zzz_light_id"):
        used = {int(c.get("zzz_light_id", 0)) for c in characters()}
        col["zzz_light_id"] = next(i for i in range(1, 10000) if i not in used)
    return int(col["zzz_light_id"])


def _receivers(name, objs):
    rc = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    for o in list(rc.objects):
        if o not in objs:
            rc.objects.unlink(o)
    for o in objs:
        if o.name not in rc.objects:
            rc.objects.link(o)
    for co in rc.collection_objects:
        co.light_linking.link_state = "INCLUDE"
    return rc


def _sun_dir_drivers(o, lo):
    o["zzz_light_dir"] = (0.0, 0.0, 1.0)
    for i, expr in enumerate(SUN_DIR):
        o.driver_remove('["zzz_light_dir"]', i)
        d = o.driver_add('["zzz_light_dir"]', i).driver
        d.type = "SCRIPTED"
        for vn, ch in (("rx", "ROT_X"), ("ry", "ROT_Y"), ("rz", "ROT_Z")):
            v = d.variables.new()
            v.name = vn
            v.type = "TRANSFORMS"
            t = v.targets[0]
            t.id = lo
            t.transform_type = ch
            t.transform_space = "WORLD_SPACE"
            t.rotation_mode = "XYZ"
        d.expression = expr


def _make_char_lights(col, main):
    arm = next((o for o in col.all_objects if o.type == "ARMATURE"), None)
    lo, fl = char_lights(col)
    if not lo:
        lo = bpy.data.objects.new(CHAR_LIGHT + col.name, main.data.copy())
        lo.data.name = lo.name
        col.objects.link(lo)
        if arm:
            lo.parent = arm
            lo.matrix_parent_inverse = arm.matrix_world.inverted()
        lo.rotation_mode = main.rotation_mode
        lo.location = main.matrix_world.translation.copy()
        lo.rotation_euler = main.rotation_euler.copy()
    for k in main.keys():
        if k.startswith("zzz_") and k not in lo.keys():
            lo[k] = main[k]
    for src, dst in ((main, lo), (main.data, lo.data)):
        for k in src.keys():
            if k.startswith("zzz_") and k in dst.keys():
                try:
                    dst.id_properties_ui(k).update_from(src.id_properties_ui(k))
                except TypeError:
                    pass
    if not fl:
        fl = bpy.data.objects.new(CHAR_FACE_LIGHT + col.name, bpy.data.lights.new(CHAR_FACE_LIGHT + col.name, "SUN"))
        col.objects.link(fl)
        con = fl.constraints.new("COPY_TRANSFORMS")
        con.target = lo
        fl.hide_select = True
    fl["zzz_face_of"] = lo.name
    return lo, fl


def sync_env_lights():
    main = bpy.data.objects.get(LIGHT_NAME)
    faces = set(face_objects())
    out = {}
    for col in characters():
        off = env_off(col)
        lo, fl = char_lights(col)
        meshes = [o for o in col.all_objects if o.type == "MESH" and "hair_proxy" not in o.get("zzz_roles", "")]
        if off and main:
            lid = _light_id(col)
            lo, fl = _make_char_lights(col, main)
            for L in (lo, fl):
                L["zzz_light_id"] = float(lid)
                L.hide_viewport = False
                L.hide_render = False
            copy_light(lo, fl)
            lo.light_linking.receiver_collection = _receivers("ZZZ Light Receivers " + col.name,
                                                              [o for o in meshes if o not in faces])
            fl.light_linking.receiver_collection = _receivers("ZZZ Face Light Receivers " + col.name,
                                                              [o for o in meshes if o in faces])
            for o in meshes:
                o["zzz_light_id"] = float(lid)
                o["zzz_env_off"] = 1.0
                _sun_dir_drivers(o, lo)
                o.update_tag()
            out[col.name] = lo.name
            continue
        for o in meshes:
            if "zzz_env_off" in o.keys():
                o["zzz_env_off"] = 0.0
            if "zzz_light_dir" in o.keys():
                for i in range(3):
                    o.driver_remove('["zzz_light_dir"]', i)
                del o["zzz_light_dir"]
            o.update_tag()
        for L in (lo, fl):
            if L:
                L.hide_viewport = True
                L.hide_render = True
    _env_exclude_other_lights(env_pbr_objects())
    return out


class HJT_OT_zzz_env_lights(bpy.types.Operator):
    bl_idname = "hjt_shaders.zzz_env_lights"
    bl_label = "ENV Lights"
    bl_description = ("On: every light in the scene lights this character. Off: only the character's own light "
                      "(ZZZ_Light_<name>, in its collection, parented to its armature) lights it; other lights have no "
                      "effect. No shader recompile")
    bl_options = {"UNDO"}
    name: bpy.props.StringProperty()
    value: bpy.props.BoolProperty()

    def execute(self, context):
        col = bpy.data.collections.get(self.name)
        if not col:
            return {"CANCELLED"}
        col["zzz_env_off"] = 0 if self.value else 1
        info = sync_env_lights()
        sc = context.scene
        set_shadows(sc, bool(sc.get("zzz_self_shadow", 1)), bool(sc.get("zzz_cast_shadow", 1)))
        self.report({"INFO"}, "ENV lights %s for %s" % ("on" if self.value else "off (own light %s)" % info.get(col.name, "?"),
                                                         col.name))
        return {"FINISHED"}


class HJT_OT_zzz_shadows(bpy.types.Operator):
    bl_idname = "hjt_shaders.zzz_shadows"
    bl_label = "Toggle Shadows"
    bl_description = "Self Shadow: the characters shadow themselves. Cast Shadow: other objects shadow the characters. No shader recompile"
    which: bpy.props.StringProperty()

    def execute(self, context):
        sc = context.scene
        s = bool(sc.get("zzz_self_shadow", 1))
        c = bool(sc.get("zzz_cast_shadow", 1))
        if self.which == "self":
            s = not s
        else:
            c = not c
        set_shadows(sc, s, c)
        return {"FINISHED"}


class HJT_OT_zzz_outline(bpy.types.Operator):
    bl_idname = "hjt_shaders.zzz_outline"
    bl_label = "Toggle Outline"
    bl_description = "Show or hide the outline hull objects (<mesh>_Outline) of the ZZZ characters; no shader recompile"
    name: bpy.props.StringProperty()
    value: bpy.props.BoolProperty()

    def execute(self, context):
        context.scene["zzz_outline_on"] = 1 if self.value else 0
        sync_outlines(context.scene)
        return {"FINISHED"}


class HJT_OT_zzz_select_light(bpy.types.Operator):
    bl_idname = "hjt_shaders.zzz_select_light"
    bl_label = "Select Light"
    bl_description = "Select the ZZZ sun to rotate it"

    def execute(self, context):
        sun = bpy.data.objects.get("ZZZ_Light")
        if sun:
            for o in context.selected_objects:
                o.select_set(False)
            sun.select_set(True)
            context.view_layer.objects.active = sun
        return {"FINISHED"}


SCREEN_GROUP = "ZZZ Screen"


def screen_objects(col):
    return [o for o in (col.objects if col else ()) if o.type == "MESH" and "screen" in o.get("zzz_roles", "").split(",")]


def screen_node(o):
    for m in o.data.materials:
        if m and m.node_tree:
            g = next((n for n in m.node_tree.nodes if n.type == "GROUP" and n.node_tree and n.node_tree.name == SCREEN_GROUP), None)
            if g:
                tex = next((n for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.label == "Screen map"), None)
                return m, g, tex
    return None, None, None


def _redraw(o):
    o.update_tag()
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            if area.type in ("VIEW_3D", "PROPERTIES"):
                area.tag_redraw()


class HJT_OT_zzz_screen_step(bpy.types.Operator):
    bl_idname = "hjt_shaders.zzz_screen_step"
    bl_label = "Next Screen Cell"
    bl_description = "Show the previous or next cell (emotion) of the screen flipbook; no shader recompile"
    name: bpy.props.StringProperty()
    step: bpy.props.IntProperty(default=1)

    def execute(self, context):
        o = bpy.data.objects.get(self.name)
        if not o:
            return {"CANCELLED"}
        n = max(1, int(o.get("zzz_screen_cols", 1))) * max(1, int(o.get("zzz_screen_rows", 1)))
        o["zzz_screen_index"] = (int(o.get("zzz_screen_index", 0)) + self.step) % n
        _redraw(o)
        return {"FINISHED"}


def screen_atlases(col):
    d = col.get("gs_model_dir", "") if col else ""
    for sub in ("textures", "Textures", ""):
        p = os.path.join(d, sub, "screen")
        if d and os.path.isdir(p):
            return sorted(os.path.join(p, f) for f in os.listdir(p) if f.lower().endswith(".png"))
    return []


def atlas_grid(img):
    import numpy as np
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    a = px[3::4].reshape(h, w)
    best = {}
    for axis, size in ((1, w), (0, h)):
        prof = a.sum(axis=1 - axis) if axis == 1 else a.sum(axis=1)
        scores = []
        for n in range(2, 17):
            cell = size / n
            idx = [min(size - 1, int(round(c * cell)) + dx) for c in range(1, n) for dx in (-1, 0)]
            scores.append((float(prof[idx].mean()) / max(float(prof.mean()), 1e-6), n))
        low = min(s for s, n in scores)
        best[axis] = max(n for s, n in scores if s <= low * 1.5 + 0.02)
    return best[1], best[0]


class HJT_OT_zzz_screen_set(bpy.types.Operator):
    bl_idname = "hjt_shaders.zzz_screen_set"
    bl_label = "Use Screen Atlas"
    bl_description = "Put this emotion atlas on the screen face and find its grid (columns x rows) from the alpha"
    name: bpy.props.StringProperty()
    path: bpy.props.StringProperty()

    def execute(self, context):
        o = bpy.data.objects.get(self.name)
        m, g, tex = screen_node(o) if o else (None, None, None)
        if not tex or not os.path.isfile(self.path):
            return {"CANCELLED"}
        img = bpy.data.images.load(self.path, check_existing=True)
        img.colorspace_settings.name = "sRGB"
        tex.image = img
        g.inputs["Screen Map On"].default_value = True
        cols, rows = atlas_grid(img)
        o["zzz_screen_cols"] = cols
        o["zzz_screen_rows"] = rows
        o["zzz_screen_index"] = min(int(o.get("zzz_screen_index", 0)), cols * rows - 1)
        _redraw(o)
        self.report({"INFO"}, "%s: %d x %d cells" % (img.name, cols, rows))
        return {"FINISHED"}


class HJT_OT_zzz_screen_key(bpy.types.Operator):
    bl_idname = "hjt_shaders.zzz_screen_key"
    bl_label = "Key Screen Cell"
    bl_description = "Keyframe the screen flipbook index on this frame (constant, so cells switch without blending)"
    name: bpy.props.StringProperty()

    def execute(self, context):
        o = bpy.data.objects.get(self.name)
        if not o:
            return {"CANCELLED"}
        o.keyframe_insert('["zzz_screen_index"]', frame=context.scene.frame_current, group="Screen")
        act = o.animation_data.action if o.animation_data else None
        curves = list(getattr(act, "fcurves", ()) or ()) if act else []
        for lay in getattr(act, "layers", ()) if act else ():
            for strip in lay.strips:
                for bag in getattr(strip, "channelbags", ()):
                    curves += list(bag.fcurves)
        for fc in curves:
            if fc.data_path == '["zzz_screen_index"]':
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"
        return {"FINISHED"}


def wengine_nodes(col):
    out = []
    for m, n in _shader_nodes(col) if col else ():
        if m.get("zzz_wengine") and "W-Engine Glow" in n.inputs:
            out.append((m, n))
            om = _shader_node_of(bpy.data.materials.get(m.get("zzz_outline_mat", "")))
            if om and "W-Engine Glow" in om.inputs:
                out.append((None, om))
    return out


FX_LAYER_UI = (
    ("Glow (secondary emission)", lambda n: n.inputs["Glow Always"].default_value or n.inputs["Glow Maps"].is_linked,
     ("Glow Strength", "Glow Color", "Glow Two Colors", "Glow Color 2", "Glow Tex Scale", "Glow Tex Offset", "Glow Tex Speed",
      "Glow Mask Speed", "Glow Blend Mode", "Glow Multiply Albedo")),
    ("Glow B (special weapon emission)", lambda n: n.inputs["Glow B"].default_value or n.inputs["Glow B Maps"].is_linked,
     ("Glow B Color", "Glow B Two Colors", "Glow B Color 2", "Glow B Tex Scale", "Glow B Tex Offset", "Glow B Tex Speed",
      "Glow B Mask Speed", "Glow B Blend Mode", "Glow B Multiply Albedo")),
    ("Screen image", lambda n: n.inputs["Screen Image"].default_value or n.inputs["Screen Maps"].is_linked,
     ("Screen Color", "Screen Color Alpha", "Screen Multiply", "Screen Tex Scale", "Screen Tex Offset", "Screen UV Move",
      "Screen Scale", "Screen Blink", "Screen Blink Frequency", "Screen Blink Min", "Screen Blink Max")),
)


def fx_materials(col):
    out = []
    for o in col.all_objects if col else ():
        if o.type != "MESH" or o.get("zzz_outline_of"):
            continue
        for m in o.data.materials:
            n = _shader_node_of(m)
            if not n or m in [x for x, _ in out] or "Glow Always" not in n.inputs:
                continue
            if m.get("zzz_wengine") or any(n.inputs[k].default_value for k in ("Glow Always", "Glow B Always", "Screen Always")):
                out.append((m, n))
    return out


def fx_node(m):
    return _shader_node_of(m)


def fx_switches(n):
    return [s for s in ("Glow Always", "Glow B Always", "Screen Always", "W-Engine Glow") if s in n.inputs]


def fx_stage_kind(s):
    if s in ("Screen Scale", "Screen Blink", "Screen Multiply"):
        return "bool"
    return None


def fx_label(s):
    return s.replace("Glow B ", "").replace("Glow ", "").replace("Screen ", "")


def fx_preview_elsewhere(col):
    return bool(wengine_nodes(col) or sig_targets(col))



class HJT_OT_zzz_wengine(bpy.types.Operator):
    bl_idname = "hjt_shaders.zzz_wengine"
    bl_label = "W-Engine Glow"
    bl_description = ("Show the glow this agent gets with their own signature W-Engine (game secondary emission, "
                      "from characters/<Agent>/signature_weapon.json). Switch node, so off costs nothing")
    name: bpy.props.StringProperty()
    value: bpy.props.BoolProperty()

    def execute(self, context):
        col = bpy.data.collections.get(self.name)
        if not col:
            return {"CANCELLED"}
        col["zzz_wengine_on"] = 1 if self.value else 0
        for m, n in wengine_nodes(col):
            n.inputs["W-Engine Glow"].default_value = self.value
        return {"FINISHED"}


BB_PREFIX = "Ext_Bn_Fac_"
BB_PROP = "zzz_bb_expr"


def bangboo_rig(col):
    for o in (col.all_objects if col else ()):
        if o.type == "ARMATURE" and any(b.name.startswith(BB_PREFIX) for b in o.data.bones):
            return o
    return None


def bangboo_faces(rig):
    return [f for f in rig.get("zzz_bb_faces", "").split(",") if f] if rig else []


def _bb_used(rig):
    used = set()
    for o in bpy.data.objects:
        if o.type != "MESH" or o.get("zzz_outline_of"):
            continue
        if not any(m.type == "ARMATURE" and m.object == rig for m in o.modifiers):
            continue
        idx = {g.index: g.name for g in o.vertex_groups if g.name.startswith(BB_PREFIX)}
        if not idx:
            continue
        for v in o.data.vertices:
            for g in v.groups:
                if g.group in idx and g.weight > 0.5:
                    used.add(idx[g.group])
    return used


def wire_bangboo(rig):
    used = _bb_used(rig)
    bones = [b for b in rig.data.bones if b.name in used]
    if not bones:
        return []
    normal = rig.data.bones.get(BB_PREFIX + "Normal")
    front = normal if normal and normal.name in used else max(bones, key=lambda b: b.head_local.z)
    faces = [front.name] + sorted(b.name for b in bones if b != front)
    rig["zzz_bb_faces"] = ",".join(faces)
    if BB_PROP not in rig.keys():
        rig[BB_PROP] = 0
    rig.id_properties_ui(BB_PROP).update(min=0, max=len(faces) - 1, soft_min=0, soft_max=len(faces) - 1)
    rig[BB_PROP] = min(int(rig[BB_PROP]), len(faces) - 1)
    for i, name in enumerate(faces):
        pb = rig.pose.bones[name]
        b = rig.data.bones[name]
        d = b.matrix_local.to_3x3().inverted() @ (front.head_local - b.head_local)
        pb.driver_remove("location")
        pb.driver_remove("scale")
        for k in range(3):
            for path, expr in (("location", "(e == %d) * %.6f" % (i, d[k])), ("scale", "(e == %d) * 1.0" % i)):
                dr = pb.driver_add(path, k).driver
                dr.type = "SCRIPTED"
                v = dr.variables.new()
                v.name = "e"
                v.type = "SINGLE_PROP"
                v.targets[0].id_type = "OBJECT"
                v.targets[0].id = rig
                v.targets[0].data_path = '["%s"]' % BB_PROP
                dr.expression = expr
    return faces


class HJT_OT_zzz_bb_expr(bpy.types.Operator):
    bl_idname = "hjt_shaders.zzz_bb_expr"
    bl_label = "Bangboo Expression"
    bl_description = "Show this Bangboo eye expression (bone drivers move it to the front, the others fold away; no recompile)"
    name: bpy.props.StringProperty()
    index: bpy.props.IntProperty(default=-1)
    step: bpy.props.IntProperty(default=0)

    def execute(self, context):
        rig = bpy.data.objects.get(self.name)
        faces = bangboo_faces(rig)
        if not faces:
            return {"CANCELLED"}
        i = self.index if self.index >= 0 else int(rig.get(BB_PROP, 0)) + self.step
        rig[BB_PROP] = i % len(faces)
        _redraw(rig)
        return {"FINISHED"}


class HJT_OT_zzz_bb_key(bpy.types.Operator):
    bl_idname = "hjt_shaders.zzz_bb_key"
    bl_label = "Key Bangboo Expression"
    bl_description = "Keyframe the Bangboo expression on this frame (constant, so expressions switch without blending)"
    name: bpy.props.StringProperty()
    remove: bpy.props.BoolProperty()

    def execute(self, context):
        rig = bpy.data.objects.get(self.name)
        if not rig:
            return {"CANCELLED"}
        path = '["%s"]' % BB_PROP
        f = context.scene.frame_current
        if self.remove:
            try:
                rig.keyframe_delete(path, frame=f)
            except RuntimeError:
                pass
            return {"FINISHED"}
        rig.keyframe_insert(path, frame=f, group="Expression")
        act = rig.animation_data.action if rig.animation_data else None
        curves = list(getattr(act, "fcurves", ()) or ()) if act else []
        for lay in getattr(act, "layers", ()) if act else ():
            for strip in lay.strips:
                for bag in getattr(strip, "channelbags", ()):
                    curves += list(bag.fcurves)
        for fc in curves:
            if fc.data_path == path:
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"
        return {"FINISHED"}


classes = (HJT_OT_zzz_show, HJT_OT_zzz_rebuild_char, HJT_OT_zzz_form, HJT_OT_zzz_switch, HJT_OT_zzz_shadows, HJT_OT_zzz_outline,
           HJT_OT_zzz_select_light, HJT_OT_zzz_screen_step, HJT_OT_zzz_screen_set, HJT_OT_zzz_screen_key,
           HJT_OT_zzz_bb_expr, HJT_OT_zzz_bb_key, HJT_OT_zzz_wengine,
           HJT_OT_zzz_st_mode, HJT_OT_zzz_rim_type, HJT_OT_zzz_env_lights)

def register_extra():
    view_sync.register_extra()


def unregister_extra():
    view_sync.unregister_extra()


SHOW_OP = "hjt_shaders.zzz_show"
REBUILD_OP = "hjt_shaders.zzz_rebuild_char"
_REBUILD_CACHE = {}


def _uses_slots(me, slots):
    import numpy as np
    mi = np.zeros(len(me.polygons), dtype=np.int64)
    me.polygons.foreach_get("material_index", mi)
    return bool(np.isin(mi, list(slots)).any())


def _no_outline(objs):
    outl = {o.get("zzz_outline_of") for o in objs if o.get("zzz_outline_of") and not o.get("zzz_backfaces")}
    back = {o.get("zzz_outline_of") for o in objs if o.get("zzz_outline_of") and o.get("zzz_backfaces")}
    miss = []
    for o in objs:
        if o.get("zzz_outline_of") or "hair_proxy" in o.get("zzz_roles", "").split(","):
            continue
        mats = list(o.data.materials)
        need = any(m and m.get("zzz_outline", 0) and bpy.data.materials.get(m.get("zzz_outline_mat", "")) for m in mats)
        if need and o.name not in outl:
            miss.append(o.name)
            continue
        bslots = {i for i, m in enumerate(mats) if m and m.get("zzz_backuv")}
        if bslots and o.name not in back and _uses_slots(o.data, bslots):
            miss.append(o.name)
    return miss


def needs_rebuild(col):
    if not col:
        return []
    objs = [o for o in col.objects if o.type == "MESH" and o.data]
    sig = tuple((o.name, o.data.name, len(o.data.polygons), tuple(m.name if m else "" for m in o.data.materials),
                 o.get("zzz_outline_of"), o.get("zzz_backfaces")) for o in objs)
    hit = _REBUILD_CACHE.get(col.name)
    if hit and hit[0] == sig:
        return hit[1]
    miss = _no_outline(objs)
    if len(_REBUILD_CACHE) > 64:
        _REBUILD_CACHE.clear()
    _REBUILD_CACHE[col.name] = (sig, miss)
    return miss


LIGHT_PROPS = ()
RIM_PROPS = (("zzz_rim_color", "Color"), ("zzz_rim_intensity", "Intensity"),
             ("zzz_rim_style_height", "Top only (1) / all edges (0)"), ("zzz_rim_style_below", "Boost from below"),
             ("zzz_rim_rot_x", "Rotation X"), ("zzz_rim_rot_y", "Rotation Y"), ("zzz_rim_rot_z", "Rotation Z"))
LIGHT_GROUPS = (
    ("shadow", "Cast shadow", "SHADING_RENDERED", (
        ("zzz_shadow_strength", "Strength", "object"),)),
)
_forms_cache = {}


def _rim_node():
    comp = bpy.data.node_groups.get("ZZZ Compositor")
    if not comp:
        return None
    return next((n for n in comp.nodes if n.type == "GROUP" and n.node_tree and n.node_tree.name == "ZZZ Rim Screen"), None)


def _draw_rim(body, context):
    from ... import ui_kit
    sc = context.scene
    mode = int(sc.get("zzz_rim_type", 0))
    row = body.row(align=True)
    for v, text in ((0, "Soft"), (1, "Hard")):
        row.operator("hjt_shaders.zzz_rim_type", text=text, depress=mode == v).mode = v
    if mode == 0:
        sun = light_object(context)
        if not sun:
            body.label(text="No light yet: Apply a model first", icon="INFO")
            return
        sp = ui_kit.split_props(body.box())
        for key, label in RIM_PROPS:
            if key in sun.keys():
                sp.prop(sun, '["%s"]' % key, text=label)
        body.label(text="Turn on Rim in Shader features", icon="INFO")
        return
    rn = _rim_node()
    if not rn:
        body.label(text="Hard rim needs the ZZZ compositor: press Rebuild", icon="INFO")
        return
    col = body.column(align=True)
    col.prop(rn.inputs["Strength"], "default_value", text="Strength")
    col.prop(rn.inputs["Color"], "default_value", text="Color")
    col = body.column(align=True)
    col.prop(rn.inputs["Width"], "default_value", text="Width (cm)")
    col = body.column(align=True)
    col.prop(rn.inputs["Threshold"], "default_value", text="Depth gap (m)")
    col.prop(rn.inputs["Hardness"], "default_value", text="Edge softness (m)")
    body.label(text="Turn on Rim in Shader features", icon="INFO")


def active(context):
    return _active(context)


def _forms(path):
    if not path:
        return {}
    try:
        mt = os.path.getmtime(path)
    except OSError:
        return {}
    hit = _forms_cache.get(path)
    if hit and hit[0] == mt:
        return hit[1]
    with open(path, encoding="utf-8") as f:
        data = json.load(f).get("forms", {})
    _forms_cache[path] = (mt, data)
    return data


def _mod_input(mod, name):
    for it in mod.node_group.interface.items_tree:
        if getattr(it, "in_out", None) == "INPUT" and it.name == name:
            return getattr(mod.properties.inputs, it.identifier, None)
    return None


def _draw_forms(body, context):
    act = _active(context)
    if not act:
        return
    forms = _forms(char_ctx(act)["FORMS"])
    ui_kit.draw_forms(body, act, [(k, v.get("label", k)) for k, v in forms.items()], act.get("zzz_form", "1"),
                      "hjt_shaders.zzz_form")


def _draw_features(body, context):
    act = _active(context)
    nodes = list(_shader_nodes(act))
    if not nodes:
        body.label(text="No ZZZ materials on this character", icon="INFO")
        return
    grid = body.grid_flow(columns=2, align=True)
    has_fringe = any(n.inputs["See Through Map"].is_linked for m, n in nodes if "See Through Map" in n.inputs)
    for sw in SWITCHES:
        on = any(n.inputs[sw].default_value for m, n in nodes if sw in n.inputs
                 and (sw != "See Through" or n.inputs["See Through Map"].is_linked))
        cell = grid
        if sw == "See Through" and not has_fringe:
            cell = grid.row(align=True)
            cell.enabled = False
            on = False
        op = cell.operator("hjt_shaders.zzz_switch", text=sw, depress=on)
        op.name = act.name
        op.switch = sw
        op.value = not on
    for key, label, which in (("zzz_self_shadow", "Self Shadow", "self"), ("zzz_cast_shadow", "Cast Shadow", "cast")):
        grid.operator("hjt_shaders.zzz_shadows", text=label, depress=bool(context.scene.get(key, 1))).which = which
    if any(o.get("zzz_outline_of") for o in act.all_objects):
        on = bool(context.scene.get("zzz_outline_on", 1))
        op = grid.operator("hjt_shaders.zzz_outline", text="Outline", depress=on)
        op.name = act.name
        op.value = not on
        ui_kit.draw_outline(body, context, _me())


def _draw_see_through(body, context):
    act = _active(context)
    st = [(m, n) for m, n in _shader_nodes(act) if "See Through" in n.inputs and n.inputs["See Through"].default_value]
    if not st:
        body.label(text="No see-through fringe on this character", icon="INFO")
        return
    if "zzz_st_mode" in context.scene.keys():
        mode = int(context.scene.get("zzz_st_mode", 0))
        row = body.row(align=True)
        for v, text in ((0, "Dithered"), (1, "Blend")):
            op = row.operator("hjt_shaders.zzz_st_mode", text=text, depress=mode == v)
            op.mode = v
        if mode == 1:
            body.label(text="Blend shows in F12 renders only", icon="INFO")
    if "zzz_see_through_strength" in context.scene.keys():
        body.prop(context.scene, '["zzz_see_through_strength"]', text="Strength (0 off, 1 game, 2 double)", slider=True)
    for m, n in st:
        col = body.column(align=True)
        if len(st) > 1:
            col.label(text=m.name)
        for s, label in (("See Through Front Min", "Front Min (game 0.4)"), ("See Through Up Limit", "Up Limit (game 0.45)")):
            if s in n.inputs:
                col.prop(n.inputs[s], "default_value", text=label)


def _draw_hair_shadow(body, context):
    act = _active(context)
    face = next((o for o in act.objects if "face" in o.get("zzz_roles", "").split(",") and o.get("zzz_face_mat")), None)
    fg = _shader_node_of(bpy.data.materials.get(face["zzz_face_mat"])) if face else None
    if not fg:
        body.label(text="No face found on this character", icon="INFO")
        return
    col = body.column(align=True)
    if "Hair Shadow" in fg.inputs:
        col.prop(fg.inputs["Hair Shadow"], "default_value", text="On")
    if "zzz_hs_xyz" in face.keys():
        for i, label in enumerate(("X (cm)", "Y (cm)", "Z (cm)")):
            col.prop(face, '["zzz_hs_xyz"]', index=i, text=label)


def _draw_screen(body, context):
    objs = screen_objects(_active(context))
    if not objs:
        body.label(text="No screen face on this character", icon="INFO")
        return
    for o in objs:
        m, g, tex = screen_node(o)
        if not g:
            continue
        box = body.box() if len(objs) > 1 else body
        if len(objs) > 1:
            box.label(text=o.name, icon="OBJECT_DATA")
        atl = screen_atlases(_active(context))
        if atl:
            box.label(text="Emotion atlases (textures/screen)")
            grid = box.grid_flow(columns=2, align=True)
            cur = tex.image.filepath if tex and tex.image else ""
            for p in atl:
                nm = os.path.splitext(os.path.basename(p))[0]
                op = grid.operator("hjt_shaders.zzz_screen_set", text=nm.split("_", 2)[-1] if nm.count("_") >= 2 else nm,
                                   depress=bpy.path.abspath(cur).lower() == p.lower())
                op.name = o.name
                op.path = p
        if tex:
            box.template_ID(tex, "image", open="image.open")
        box.prop(g.inputs["Screen Map On"], "default_value", text="Show screen map")
        row = box.row(align=True)
        row.prop(o, '["zzz_screen_cols"]', text="Columns")
        row.prop(o, '["zzz_screen_rows"]', text="Rows")
        row = box.row(align=True)
        op = row.operator("hjt_shaders.zzz_screen_step", text="", icon="TRIA_LEFT")
        op.name = o.name
        op.step = -1
        row.prop(o, '["zzz_screen_index"]', text="Emotion index")
        op = row.operator("hjt_shaders.zzz_screen_step", text="", icon="TRIA_RIGHT")
        op.name = o.name
        op.step = 1
        row.operator("hjt_shaders.zzz_screen_key", text="", icon="KEY_HLT").name = o.name
        col = box.column(align=True)
        col.prop(g.inputs["Base Color"], "default_value", text="Base colour")
        col.prop(g.inputs["Turn Off Screen"], "default_value", text="Turn off screen")


_SIG_CACHE = {}


def sig_targets(col):
    if not col:
        return []
    path = char_ctx(col)["SIG_PATH"]
    if not path:
        return []
    try:
        mt = os.path.getmtime(path)
    except OSError:
        return []
    hit = _SIG_CACHE.get(path)
    if not hit or hit[0] != mt:
        try:
            with open(path, encoding="utf-8") as f:
                rs = [o["renderer"].lower() for o in json.load(f).get("material_overrides", []) if o.get("renderer")]
        except (OSError, ValueError, KeyError):
            rs = []
        hit = _SIG_CACHE[path] = (mt, rs)
    out = set()
    for o in col.all_objects:
        if o.type != "MESH" or o.get("zzz_outline_of"):
            continue
        for m in o.data.materials:
            if m and any(r in m.name.lower() or r in o.name.lower() for r in hit[1]):
                out.add(m.name)
    return sorted(out)


def _draw_wengine(body, context):
    col = _active(context)
    nodes = wengine_nodes(col)
    if not nodes:
        if sig_targets(col):
            body.label(text="Glow data was added after this character was built", icon="INFO")
            body.operator("hjt_shaders.zzz_rebuild_char", text="Rebuild to add the glow", icon="FILE_REFRESH").name = col.name
        else:
            body.label(text="No signature W-Engine data for this agent", icon="INFO")
        return
    on = bool(col.get("zzz_wengine_on", 0))
    op = body.operator("hjt_shaders.zzz_wengine", text="Signature W-Engine glow", depress=on,
                       icon="LIGHT_SUN" if on else "LIGHT")
    op.name = col.name
    op.value = not on
    colm = body.column(align=True)
    for m, n in nodes:
        if not m:
            continue
        row = colm.row(align=True)
        row.label(text=m.name, icon="MATERIAL")
        op = row.operator("hjt_shaders.fx_editor", text="", icon="PREFERENCES")
        op.name = col.name
        op.start = m.name
    fx_kit.open_preview(body, col)


def _draw_bangboo(body, context):
    rig = bangboo_rig(_active(context))
    faces = bangboo_faces(rig)
    if not faces:
        body.label(text="No Bangboo eye bones on this character", icon="INFO")
        return
    cur = int(rig.get(BB_PROP, 0))
    grid = body.grid_flow(columns=3, align=True)
    for i, f in enumerate(faces):
        op = grid.operator("hjt_shaders.zzz_bb_expr", text=f[len(BB_PREFIX):], depress=i == cur)
        op.name = rig.name
        op.index = i
    row = body.row(align=True)
    op = row.operator("hjt_shaders.zzz_bb_expr", text="", icon="TRIA_LEFT")
    op.name = rig.name
    op.step = -1
    row.prop(rig, '["%s"]' % BB_PROP, text="Expression")
    op = row.operator("hjt_shaders.zzz_bb_expr", text="", icon="TRIA_RIGHT")
    op.name = rig.name
    op.step = 1
    row.operator("hjt_shaders.zzz_bb_key", text="", icon="KEY_HLT").name = rig.name
    op = row.operator("hjt_shaders.zzz_bb_key", text="", icon="KEY_DEHLT")
    op.name = rig.name
    op.remove = True


def _shader_node_of(m):
    if not m or not m.node_tree:
        return None
    return next((n for n in m.node_tree.nodes if n.type == "GROUP" and n.node_tree and n.node_tree.name == SHADER_GROUP), None)


def ui_sections(context):
    act = _active(context)
    out = ["characters"]
    if act and _forms(char_ctx(act)["FORMS"]):
        out.append(("forms", "Forms", "MOD_ARMATURE", False, _draw_forms))
    out += [("features", "Shader features", "NODE_MATERIAL", False, _draw_features)]
    if screen_objects(act):
        out.append(("screen", "Screen face (flipbook)", "IMAGE_DATA", False, _draw_screen))
    if wengine_nodes(act) or sig_targets(act):
        out.append(("wengine", "W-Engine glow (signature)", "LIGHT_SUN", False, _draw_wengine))
    if has_moving_fx(act):
        out.append("fx_speed")
    elif has_fx(act) and not (wengine_nodes(act) or sig_targets(act)):
        out.append("fx_editor")
    if bangboo_faces(bangboo_rig(act)):
        out.append(("bangboo", "Bangboo expression", "MONKEY", False, _draw_bangboo))
    out += ["light",
            ("rim", "Rim light", "LIGHT_HEMI", True, _draw_rim),
            "emission",
            ("hair_shadow", "Hair shadow on face", "MOD_MASK", True, _draw_hair_shadow),
            ("see_through", "See-through fringe", "HIDE_OFF", True, _draw_see_through),
            "grade",
            "bloom"]
    return out
