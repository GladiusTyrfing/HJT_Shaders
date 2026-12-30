import hashlib
import json
import os
import re
import sys

import bpy

from ... import core, datacheck, fx_kit, gamedata, looks, ui_kit
from . import gamefiles, playables, user_values, view_sync
from .view_sync import FACE_LIGHT, sync_mesh_props, sync_outlines

ID = "zzz"
NAME = "Zenless Zone Zero"
DESCRIPTION = "ZZZ NapAvatarStandard toon shader (body, face SDF, eye, matcap, hair stencil, LUT grade)"
ORDER = 10

HERE = os.path.dirname(__file__)
BUILD = os.path.join(HERE, "build")
SWITCHES = ("MatCap", "Specular", "Rim", "Emission", "Hair Shadow", "Cloth Shading", "See Through", "SSS", "Nose Line",
            "Soft Shadows")
SHADER_GROUP = "ZZZ Avatar Standard"
SHARED_ANCHOR = "ZZZ Shared"
HOLDER_KEY = "zzz_shared"
LIGHT_NAME = "ZZZ_Light"
LIGHT_COLOR = (1.0, 1.0, 1.0)
OLD_LIGHT_COLORS = ((0.75473, 0.80521, 0.85), (1.0, 0.97, 0.93))
GROUP_PREFIX = "ZZZ "
POST = {"compositor": "ZZZ Compositor", "grade": "ZZZ Character Grade", "bloom": "ZZZ Bloom", "tonemap": "ZZZ Game Tonemap",
        "mask": "zzz_character", "layer": view_sync.FACE_VL}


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
            try:
                with open(os.path.join(mats, f), encoding="utf-8-sig") as fh:
                    js = json.load(fh)
            except (OSError, ValueError):
                continue
            name = lib["data_shader"](js)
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


def shader_parts(col):
    return [o for o in core.part_meshes(col) if not o.get("zzz_outline_of") and not o.name.startswith("WGT-")]


def run(script, **extra):
    ns = _lib()
    ns["__name__"] = "zzz"
    ns["DATA"] = gamedata.root(ID)
    ns["MAKE_SHADER"] = make_shader
    ns["HOLDER_KEY"] = HOLDER_KEY
    ns["LIGHT_COLOR"] = LIGHT_COLOR
    ns["OLD_LIGHT_COLORS"] = OLD_LIGHT_COLORS
    ns["read_json"] = gamefiles.read_json
    ns["parts_of"] = shader_parts
    ns["sub_col"] = core.sub_col
    ns["spots"] = core.spots
    ns["put_back"] = core.put_back
    ns["place_comp"] = core.place_comp
    gamedata.relink(ID)
    ns.update(extra)
    return core.run_script(os.path.join(BUILD, script), ns)


def characters():
    out = []
    for c in bpy.data.collections:
        game = c.get("gs_game")
        if game == ID:
            out.append(c)
        elif not game and not c.get(core.SUB_KEY) and any(o.get("zzz_agent") == c.name for o in c.objects):
            out.append(c)
    return out


def char_ctx(col):
    md = col.get("gs_model_dir", "")
    cd = playables.data_dir(col)
    return {"AGENT": col.name, "MODEL_DIR": md, "CHAR_DIR": cd, "SIG_PATH": playables.data_file(col, "signature_weapon"),
            "FORMS": forms_path(cd, md)}


def import_model(fbx, agent, then=None):
    return core.import_model(fbx, agent, "zzz_agent", then)


def is_shader_tree(tree):
    return tree is not None and (tree.name == SHADER_GROUP or bool(tree.get("zzz_avatar")))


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


def _drop_moved_links(keep):
    known = set(keep)
    for mn in {k[0] for k in keep}:
        m = bpy.data.materials.get(mn)
        t = m.node_tree if m else None
        for l in list(t.links) if t else ():
            if (mn, l.from_node.name, l.from_socket.name, l.to_node.name, l.to_socket.name) in known:
                continue
            if any(n.type == "GROUP" and n.node_tree and n.node_tree.name.startswith("ZZZ ") for n in (l.from_node, l.to_node)):
                t.links.remove(l)


def _restore_links(keep):
    _drop_moved_links(keep)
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
        col = bpy.data.collections.get(o.get("zzz_agent") or o.name[len(HEAD_PREFIX):])
        if col is None or (o.parent is None and not any(x.type == "ARMATURE" for x in col.all_objects)):
            removed.append(o.name)
            bpy.data.objects.remove(o)
            continue
        if o.name not in col.all_objects and (not o.users_collection or any(
                c != col and c.get("gs_game") and o.name in c.all_objects for c in bpy.data.collections)):
            for c in list(o.users_collection):
                c.objects.unlink(o)
            col.objects.link(o)
            o["zzz_agent"] = col.name
            moved.append(o.name)
    return {"moved": moved, "removed": removed}


def tidy_fake_users():
    n = 0
    for m in bpy.data.materials:
        if m.library is None and m.use_fake_user and m.get("zzz_outline_of"):
            m.use_fake_user = False
            n += 1
    return n


def own_groups():
    g = bpy.data.node_groups.get(SHARED_ANCHOR)
    if g is not None and g.library is None:
        scenes = [s for s in bpy.data.scenes if s.library is None]
        if scenes and not any(s.get(HOLDER_KEY) == g for s in scenes):
            (bpy.context.scene if bpy.context.scene in scenes else scenes[0])[HOLDER_KEY] = g
    for t in bpy.data.node_groups:
        if t.library is None and is_shader_tree(t) and "gs_keep" in t.keys():
            del t["gs_keep"]


def update_opened():
    if characters() or any(is_shader_tree(t) and t.users for t in bpy.data.node_groups):
        own_groups()
        return
    for s in bpy.data.scenes:
        if s.library is None and HOLDER_KEY in s.keys():
            del s[HOLDER_KEY]


def models_added():
    if characters():
        own_groups()


def ensure_shared(force=False):
    out = {"heads": tidy_heads(), "fake_users": tidy_fake_users()}
    hg = src_hash("build_groups.py", "zzz_lib.py")
    g = bpy.data.node_groups.get(SHARED_ANCHOR)
    lost = bool(g) and any(n not in bpy.data.node_groups for n in g.get("gs_keep", {}).keys())
    if force or not g or g.get("gs_hash") != hg or lost:
        out.update(_rebuild_groups(hg))
    own_groups()
    return _ensure_post(out, force)


def _rebuild_groups(hg, **extra):
    out = {}
    ns = bpy.app.driver_namespace
    pend = ns.get("hjt_zzz_pending", {"links": [], "values": {}})
    keep = dict(pend["values"])
    keep.update(_group_values())
    links = list(dict.fromkeys(pend["links"] + _group_links()))
    ns["hjt_zzz_pending"] = {"links": links, "values": keep}
    out["groups"] = run("build_groups.py", **extra)
    only = {n for n, s, o in extra.get("ONLY_SHADERS", ())}
    for t in bpy.data.node_groups:
        if (t.name in only) if only else (t.name == SHARED_ANCHOR or is_shader_tree(t)):
            t["gs_hash"] = hg
    out["kept_links"] = _restore_links(links)
    out["kept_values"] = _restore_values(keep)
    ns.pop("hjt_zzz_pending", None)
    return out


def make_shader(name, stages, outline):
    hg = src_hash("build_groups.py", "zzz_lib.py")
    g = bpy.data.node_groups.get(name)
    if g is not None and g.get("gs_hash") == hg and g.get("zzz_avatar"):
        return name
    if bpy.data.node_groups.get(SHARED_ANCHOR) is None:
        _rebuild_groups(hg)
        own_groups()
    if g is None:
        run("build_groups.py", ONLY_SHADERS=[(name, tuple(stages), bool(outline))])
        bpy.data.node_groups[name]["gs_hash"] = hg
    else:
        _rebuild_groups(hg, ONLY_SHADERS=[(name, tuple(stages), bool(outline))])
    return name


def drop_legacy():
    g = bpy.data.node_groups.get(SHADER_GROUP)
    if g is None or any(m.node_tree and any(n.type == "GROUP" and n.node_tree == g for n in m.node_tree.nodes)
                        for m in bpy.data.materials):
        return False
    bpy.data.node_groups.remove(g)
    return True


def _ensure_post(out, force):
    out["light"] = run("setup_light.py")
    hc = src_hash("build_grade.py", "zzz_lib.py")
    c = bpy.data.node_groups.get("ZZZ Compositor")
    if force or not c or c.get("gs_hash") != hc or core.comp_effect(bpy.context.scene, c.name) is None:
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
    core.split_post(bpy.context.scene)
    return out


KEPT_MSG = ("This model's game files aren't on this computer, so the shader saved in the file was kept "
            "and its effect controls were reconnected")


def has_game_files(col):
    md = col.get("gs_model_dir", "") if col else ""
    return bool(md) and os.path.isdir(md)


def build_character(col, force=False):
    playables.tag(col)
    renamed = tidy_names(col)
    ctx = char_ctx(col)
    if not has_game_files(col):
        fx_kit.wire_fx(col, _me())
        return {"skipped": KEPT_MSG}
    lc = core.layer_collection(col.name)
    if lc is not None and not lc.exclude and view_sync.subs_on(lc):
        bpy.context.view_layer.update()
    g = bpy.data.node_groups.get(SHARED_ANCHOR)
    key = src_hash("build_materials.py", "zzz_lib.py") + (g.get("gs_hash", "") if g else "")
    gamefiles.start()
    core.mark_arranged(col)
    user_values.collect(col, reset=force)
    looks.restore(col, _me())
    out = {"materials": len(run("build_materials.py", FORCE=force, BUILD_KEY=key, **ctx)), "renamed": len(renamed)}
    out["old_shader_removed"] = drop_legacy()
    roles = ",".join(o.get("zzz_roles", "") for o in col.all_objects)
    form = str(col.get("zzz_form", "1"))
    if form in _forms(ctx["FORMS"]):
        out["form"] = run("set_form.py", FORM=form, **ctx)
    out["looks"] = looks.apply(col, _me(), rebuild=force)
    out["outline"] = run("build_outline.py", **ctx)
    if "face" in roles.split(","):
        out["head"] = run("setup_head.py", **ctx)
        if "hair_proxy" in roles:
            out["stencil"] = run("build_hair_stencil.py", **ctx)
    out["kept_values"] = user_values.finish(col)
    if "seethrough" in roles.split(","):
        out["seethrough"] = run("build_seethrough.py", **ctx)
    rig = bangboo_rig(col)
    if rig:
        out["bangboo_faces"] = wire_bangboo(rig)
    user_values.rearm_switches(col)
    out["fx_states"] = fx_kit.restore_states(_me(), col)
    fx_changed(col)
    out["fx_speed"] = wire_fx_speed(col)
    out["gun_eye"] = wire_gun_eye(col)
    if col.get(HEAD_FX_KEY):
        out["head_fx"] = run("build_head_effect.py", **ctx)
    out["shown_again"] = core.show_game_hidden(col)
    out["env_lights"] = sync_env_lights()
    sc = bpy.context.scene
    out["shadows"] = set_shadows(sc, bool(sc.get("zzz_self_shadow", 1)), bool(sc.get("zzz_cast_shadow", 1)))
    out["missing"] = datacheck.store(col, (gamedata.root(ID),), lambda m: m.name.startswith("ZZZ "),
                                     skip_obj=lambda o: bool(o.get(HEAD_FX_KEY)))
    out["sub_order"] = core.subs_last(col)
    if gamefiles.BAD:
        out["bad_files"] = gamefiles.bad_names()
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


SUB_KEY = core.SUB_KEY
src_name = core.src_name
sub_col = core.sub_col
move_to = core.move_to


def _tidy_skip(o):
    return bool(o.get("zzz_outline_of") or o.get(HEAD_FX_KEY) or o.name.startswith("ZZZ_"))


def tidy_names(col):
    return core.tidy_names(col, _tidy_skip)


def prefab_name(col):
    if not col:
        return ""
    roots = [o for o in col.all_objects if o.parent is None or o.parent.name not in col.all_objects]
    for o in roots:
        n = src_name(o)
        if not re.match(r"^Armature(\.\d+)?$", n) and not n.startswith("ZZZ_") and not o.get(SUB_KEY):
            return re.sub(r"\.\d+$", "", n)
    arm = next((o for o in col.all_objects if o.type == "ARMATURE"), None)
    if arm and arm.data.bones:
        return re.sub(r"\.\d+$", "", arm.data.bones[0].name)
    return ""


KIND_PREFIX = (("monster_", "monster"), ("bangboo_", "bangboo"), ("weapon_", "weapon"), ("npccrowd", "npc"),
               ("timeline_npc", "npc"), ("npc_", "npc"), ("device_", "prop"), ("prop_", "prop"), ("static_", "prop"),
               ("scene_", "prop"))


_kind_cache = {}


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
        playables.agents()
        key = (pre, col.name, len(col.all_objects), playables._cache["mtime"])
        if key not in _kind_cache:
            if len(_kind_cache) > 256:
                _kind_cache.clear()
            hit = playables.identify([pre, col.name], [src_name(o) for o in col.all_objects if o.type == "MESH"])
            _kind_cache[key] = "agent" if hit and hit.get("playable") else "npc"
        return _kind_cache[key]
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
                if not is_shader_tree(n.node_tree):
                    continue
                for maps, speeds in FX_MOVING:
                    if maps in n.inputs and n.inputs[maps].is_linked and any(
                            s in n.inputs and _nonzero(n.inputs[s].default_value) for s in speeds):
                        return True
                if "Screen Blink" in n.inputs and n.inputs["Screen Maps"].is_linked and n.inputs["Screen Blink"].default_value:
                    return True
    return False


def has_fx(col):
    return bool(col) and bool(fx_materials(col))


def show(name):
    def walk(lc):
        yield lc
        for c in lc.children:
            yield from walk(c)
    names = {c.name for c in characters()}
    for lc in walk(bpy.context.view_layer.layer_collection):
        if lc.name in names:
            lc.exclude = lc.name != name
    if name in names:
        try:
            core.set_active_character(bpy.context, name)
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
    out.update(core.build_each(chars, lambda c: build_character(c, force=hard)))
    out["check"] = run("check_trees.py")
    return out


def _shader_nodes(col):
    seen = set()
    for o in (col.all_objects if col else ()):
        if o.type != "MESH":
            continue
        for m in o.data.materials:
            if not m or not m.node_tree or m.name in seen or m.get("zzz_outline_of"):
                continue
            seen.add(m.name)
            for n in m.node_tree.nodes:
                if n.type == "GROUP" and is_shader_tree(n.node_tree):
                    yield m, n


def _visible(col):
    def walk(lc):
        yield lc
        for c in lc.children:
            yield from walk(c)
    lc = next((l for l in walk(bpy.context.view_layer.layer_collection) if l.collection == col), None)
    return bool(lc) and not lc.exclude


def _active(context):
    return core.active_character(context, characters())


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
        core.set_active_character(context, self.name)
        return {"FINISHED"}


class HJT_OT_zzz_rebuild_char(bpy.types.Operator):
    bl_idname = "hjt_shaders.zzz_rebuild_char"
    bl_label = "Rebuild Character"
    bl_description = ("Rebuild this character's materials, head and hair stencil from its model folder. "
                      "This resets its material values to the game data; Rebuild All keeps your changes")
    name: bpy.props.StringProperty()

    def execute(self, context):
        core.leave_edit_mode(context)
        core.sync_names()
        col = bpy.data.collections.get(self.name)
        if has_game_files(col):
            ensure_shared()
        info = build_character(col, force=True)
        print("[HJT_Shaders] zzz", self.name, info)
        if "skipped" in info:
            self.report({"WARNING"}, info["skipped"])
        elif info.get("bad_files"):
            self.report({"WARNING"}, "Damaged files were skipped, export them again: " + ", ".join(info["bad_files"]))
        return {"FINISHED"}


def _after_slots(col):
    ctx = char_ctx(col)
    run("build_outline.py", **ctx)
    roles = ",".join(o.get("zzz_roles", "") for o in col.all_objects).split(",")
    if "face" in roles:
        run("setup_head.py", **ctx)
    if any("hair_proxy" in o.get("zzz_roles", "") for o in col.all_objects):
        run("build_hair_stencil.py", **ctx)
    user_values.finish(col)
    if "seethrough" in roles:
        run("build_seethrough.py", **ctx)
    sync_env_lights()


def after_look(col):
    _after_slots(col)


def switch_form(col, form, forms=None):
    ctx = char_ctx(col)
    if forms:
        ctx["FORMS"] = forms
    looks.restore(col, _me())
    info = run("set_form.py", FORM=form, **ctx)
    looks.apply(col, _me())
    _after_slots(col)
    return info


class HJT_OT_zzz_form(bpy.types.Operator):
    bl_idname = "hjt_shaders.zzz_form"
    bl_label = "Set Form"
    bl_description = "Switch the character's form (meshes, material variants, hair shadow proxy)"
    name: bpy.props.StringProperty()
    form: bpy.props.StringProperty()

    def execute(self, context):
        col = bpy.data.collections.get(self.name)
        info = switch_form(col, self.form)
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
        t = core.comp_tree(sc, POST["compositor"])
        if t:
            t.update_tag()
        return {"FINISHED"}


def _linked(n, name):
    s = n.inputs.get(name)
    return s is not None and s.is_linked


def _on(n, name):
    s = n.inputs.get(name)
    return s is not None and bool(s.default_value)


def _copies(m):
    for k in ("zzz_outline_mat", "zzz_through_mat"):
        x = bpy.data.materials.get(m.get(k, "")) if m.get(k) else None
        n = _shader_node_of(x) if x is not None and x.get("zzz_outline_of") == m.name else None
        if n is not None:
            yield n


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
            if self.switch == "MatCap" and not _linked(n, "MatCap Map"):
                continue
            if self.switch in n.inputs:
                n.inputs[self.switch].default_value = self.value
            for om in _copies(m):
                if self.switch in om.inputs:
                    om.inputs[self.switch].default_value = self.value
        return {"FINISHED"}


BLOCKERS = "ZZZ Shadow Blockers"


def own_lights():
    return [o for o in bpy.data.objects if o.type == "LIGHT" and o.library is None
            and (o.name == LIGHT_NAME or "zzz_rim_color" in o.data.keys())]


def link_blockers():
    col = bpy.data.collections.get(BLOCKERS) or bpy.data.collections.new(BLOCKERS)
    models = [c for c in bpy.data.collections if c.library is None and c.get("gs_game")]
    models += [c for c in characters() if c not in models]
    for o in list(col.objects):
        col.objects.unlink(o)
    for c in list(col.children):
        if c not in models:
            col.children.unlink(c)
    for c in models:
        if c.name not in col.children:
            col.children.link(c)
    for ch in col.collection_children:
        ch.light_linking.link_state = "EXCLUDE"
    for o in own_lights():
        if o.light_linking.blocker_collection != col:
            o.light_linking.blocker_collection = col
    return col


def set_shadows(scene, self_on, cast_on):
    scene["zzz_self_shadow"] = int(self_on)
    scene["zzz_cast_shadow"] = int(cast_on)
    blocker, enable = link_blockers(), 1.0 if self_on else 0.0
    for o in own_lights():
        for idb in (o, o.data):
            idb["zzz_shadow_enable"] = enable
        o.data.update_tag()
    switched = 0
    for c in characters():
        for m, n in _shader_nodes(c):
            s = n.inputs.get("Shadows")
            if s is not None and not s.is_linked and bool(s.default_value) != bool(self_on):
                s.default_value = bool(self_on)
                switched += 1
    return {"blocker": blocker.name if blocker else None, "enable": enable, "switched": switched}


FACE_RECEIVERS = "ZZZ Face Light Receivers"


def light_excludes():
    return []


SH_SCENE_PBR = "ZZZ Scene PBR"


def env_pbr_objects():
    return []


def _template_off(*objs):
    for L in objs:
        if L is None:
            continue
        L["zzz_template"] = 1
        L.hide_viewport = True
        L.hide_render = True


def _drop_light(L):
    if L is None:
        return False
    ld = L.data
    bpy.data.objects.remove(L)
    if ld is not None and ld.users == 0:
        bpy.data.lights.remove(ld)
    return True


def drop_face_lights():
    n = 0
    for L in [o for o in bpy.data.objects if o.type == "LIGHT" and (o.get("zzz_face_of") or o.name == FACE_LIGHT)]:
        n += _drop_light(L)
    for c in [c for c in bpy.data.collections if c.name.startswith(FACE_RECEIVERS)]:
        bpy.data.collections.remove(c)
    return n


def post_light_link(lo):
    drop_face_lights()
    sync_env_lights()
    link_blockers()
    return []


CHAR_LIGHT = "ZZZ_Light_"
CHAR_FACE_LIGHT = "ZZZ_Light_Face_"
SUN_DIR = ("cos(rz)*sin(ry)*cos(rx)+sin(rz)*sin(rx)", "sin(rz)*sin(ry)*cos(rx)-cos(rz)*sin(rx)", "cos(ry)*cos(rx)")


def env_on(col):
    return bool(col and col.get("zzz_env_on", 0))


def char_light(col):
    return bpy.data.objects.get(CHAR_LIGHT + col.name)


def light_object(context=None):
    col = _active(context or bpy.context)
    if col:
        lo = char_light(col)
        if lo:
            return lo
    return bpy.data.objects.get(LIGHT_NAME)


def env_lights(context):
    col = _active(context)
    if not col:
        return None
    return "hjt_shaders.zzz_env_lights", col.name, env_on(col)


def _light_id(col):
    if not col.get("zzz_light_id"):
        used = {int(c.get("zzz_light_id", 0)) for c in characters()}
        col["zzz_light_id"] = next(i for i in range(1, 10000) if i not in used)
    return int(col["zzz_light_id"])


def _receivers(name, col):
    rc = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    for o in list(rc.objects):
        rc.objects.unlink(o)
    for c in list(rc.children):
        if c != col:
            rc.children.unlink(c)
    if col.name not in rc.children:
        rc.children.link(col)
    for cc in rc.collection_children:
        cc.light_linking.link_state = "INCLUDE"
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


def _make_char_light(col, main):
    arm = next((o for o in col.all_objects if o.type == "ARMATURE"), None)
    lo = char_light(col)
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
    return lo


def sync_env_lights():
    main = bpy.data.objects.get(LIGHT_NAME)
    drop_face_lights()
    out = {}
    for col in characters():
        if "zzz_env_off" in col.keys():
            del col["zzz_env_off"]
        meshes = [o for o in col.all_objects if o.type == "MESH" and "hair_proxy" not in o.get("zzz_roles", "")]
        if main is None:
            continue
        lid = _light_id(col)
        lo = _make_char_light(col, main)
        lo["zzz_light_id"] = float(lid)
        lo.hide_viewport = False
        lo.hide_render = False
        move_to(lo, sub_col(col, "Lights"))
        lo.light_linking.receiver_collection = _receivers("ZZZ Light Receivers " + col.name, col)
        for o in meshes:
            o["zzz_light_id"] = float(lid)
            if "zzz_env_off" in o.keys():
                del o["zzz_env_off"]
            _sun_dir_drivers(o, lo)
            o.update_tag()
        out[col.name] = lo.name
    if out:
        _template_off(main)
    core.exclude_env_lights()
    sync_mesh_props(force=True)
    return out


class HJT_OT_zzz_env_lights(bpy.types.Operator):
    bl_idname = "hjt_shaders.zzz_env_lights"
    bl_label = "ENV Lights"
    bl_description = ("Every model is lit by its own light (ZZZ_Light_<name>, in its collection, parented to its "
                      "armature) and no other light. On: the scene's other lights light this model too, on top of its "
                      "own light. No shader recompile")
    bl_options = {"UNDO"}
    name: bpy.props.StringProperty()
    value: bpy.props.BoolProperty()

    def execute(self, context):
        col = bpy.data.collections.get(self.name)
        if not col:
            return {"CANCELLED"}
        col["zzz_env_on"] = 1 if self.value else 0
        info = sync_env_lights()
        sc = context.scene
        set_shadows(sc, bool(sc.get("zzz_self_shadow", 1)), bool(sc.get("zzz_cast_shadow", 1)))
        self.report({"INFO"}, "ENV lights %s for %s (own light %s)" % ("on" if self.value else "off", col.name,
                                                                      info.get(col.name, "?")))
        return {"FINISHED"}


class HJT_OT_zzz_shadows(bpy.types.Operator):
    bl_idname = "hjt_shaders.zzz_shadows"
    bl_label = "Toggle Shadows"
    bl_description = ("Self Shadow: the characters shadow themselves (the game's own clean shadow). Off removes the "
                      "shadow from the shaders, so they draw faster; switching it recompiles them once")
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
    return [o for o in (col.all_objects if col else ()) if o.type == "MESH" and "screen" in o.get("zzz_roles", "").split(",")]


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


_IMG_EXT = (".png", ".tga", ".exr", ".jpg", ".jpeg")


def _used_textures(d):
    used = set()
    for root, dirs, files in os.walk(d):
        for f in files:
            if f.lower().endswith(".json") and os.path.basename(root).lower() == "materials":
                try:
                    with open(os.path.join(root, f), encoding="utf-8") as fh:
                        used.update(n.lower() for n in re.findall(r'"Name":\s*"([^"]+)"', fh.read()))
                except (OSError, UnicodeDecodeError):
                    pass
    return used


_ATLAS_CACHE = {}


def screen_atlases(col):
    d = col.get("gs_model_dir", "") if col else ""
    if not d or not os.path.isdir(d):
        return []
    try:
        stamp = tuple(os.path.getmtime(os.path.join(d, x)) for x in [""] + [x for x in os.listdir(d) if os.path.isdir(os.path.join(d, x))])
    except OSError:
        stamp = ()
    hit = _ATLAS_CACHE.get(d)
    if hit and hit[0] == stamp:
        return hit[1]
    out = _find_atlases(d)
    _ATLAS_CACHE[d] = (stamp, out)
    return out


def _find_atlases(d):
    used = None
    out = []
    base = d.rstrip("/\\").count(os.sep)
    for root, dirs, files in os.walk(d):
        if root.count(os.sep) - base >= 3:
            dirs[:] = []
        in_screen = os.path.basename(root).lower() == "screen"
        for f in files:
            stem, ext = os.path.splitext(f)
            if ext.lower() not in _IMG_EXT:
                continue
            if not in_screen:
                if "screen" not in stem.lower():
                    continue
                if used is None:
                    used = _used_textures(d)
                if stem.lower() in used or f.lower() in used:
                    continue
            out.append(os.path.join(root, f))
    return sorted(out)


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
    ("Glow (secondary emission)", lambda n: _on(n, "Glow Always") or _linked(n, "Glow Maps"),
     ("Glow Strength", "Glow Color", "Glow Two Colors", "Glow Color 2", "Glow Tex Scale", "Glow Tex Offset", "Glow Tex Speed",
      "Glow Mask Speed", "Glow Blend Mode", "Glow Multiply Albedo")),
    ("Glow B (special weapon emission)", lambda n: _on(n, "Glow B") or _linked(n, "Glow B Maps"),
     ("Glow B Color", "Glow B Two Colors", "Glow B Color 2", "Glow B Tex Scale", "Glow B Tex Offset", "Glow B Tex Speed",
      "Glow B Mask Speed", "Glow B Blend Mode", "Glow B Multiply Albedo")),
    ("Screen image", lambda n: _on(n, "Screen Image") or _linked(n, "Screen Maps"),
     ("Screen Color", "Screen Color Alpha", "Screen Multiply", "Screen Tex Scale", "Screen Tex Offset", "Screen UV Move",
      "Screen Scale", "Screen Blink", "Screen Blink Frequency", "Screen Blink Min", "Screen Blink Max")),
    ("Gun eye", lambda n: _on(n, "Gun Eye"), ("Gun Eye Cycle Speed", "Gun Eye Squash")),
    ("Burn (status effect)", lambda n: _on(n, "Burn"),
     ("Burn Property Color", "Burn Detail Color", "Burn Fresnel Mask Width", "Burn Fresnel Flashing", "Burn Mask UV Flip Speed",
      "Burn Mask Speed", "Burn Ember Speed", "Burn Fresnel Width")),
    ("Glowing outline", lambda n: _on(n, "Override Outline"),
     ("Override Outline Color", "Override Outline Alpha", "Override Outline Speed")),
    ("Electro (status effect)", lambda n: _on(n, "Electro"),
     ("Electro Property Color", "Electro Detail Color", "Electro Fresnel Color", "Electro Property Alpha", "Electro Detail Alpha",
      "Electro Fresnel Alpha", "Electro Fresnel Width", "Electro Fresnel Mask Width", "Electro Fresnel Flashing")),
    ("Energy", lambda n: n.node_tree.name == "ZZZ Energy",
     ("Color", "Shallow Color", "Shadow Color", "Main Speed", "Noise A Speed", "Noise B Speed", "Light Speed", "Main Distort",
      "Light Distort", "Override", "Override Color", "Decolorize", "Contrast")),
    ("Energy flow", lambda n: n.node_tree.name == "ZZZ Energy Flow",
     ("Color", "Alpha", "Main Speed", "Noise A Speed", "Noise B Speed", "Main Distort", "Mask Strength", "Override",
      "Override Color", "Decolorize", "Contrast")),
    ("Glitch", lambda n: n.node_tree.name == "ZZZ Glitch",
     ("Glitch", "Color A", "Color B", "Color C", "Color D", "Block Tiling", "Block Speed", "Override", "Override Color",
      "Transition", "Transition Completion", "Transition Width", "Transition Color")),
    ("Energy head", lambda n: n.node_tree.name == "ZZZ Energy Head",
     ("Ring Color 1", "Ring Color 2", "Flow Color", "Fresnel Color", "Fresnel Power", "Fresnel Intensity", "Ring 1 Spin",
      "Ring 2 Spin", "Flow Speed", "Decolorize", "Contrast", "Second Stage", "Inner Color 1", "Inner Color 2", "Inner Scale",
      "Inner Speed")),
    ("Particles", lambda n: n.node_tree.name == "ZZZ Particle Dissolve",
     ("Color A", "Color A Alpha", "Color B", "Alpha Fade", "Dissolve Progress", "Lerp Brightness", "Power RGB", "Main Speed",
      "Distortion Strength")),
    ("Fire", lambda n: n.node_tree.name == "ZZZ Sunbringer Fire",
     ("Color Mul", "Dissolve Progress", "Transition Completion", "Main Alpha", "Pow Alpha", "Gradient White", "Gradient Dark",
      "Main Speed")),
)
FX_SHADERS = ("ZZZ Energy", "ZZZ Energy Flow", "ZZZ Glitch", "ZZZ Energy Head", "ZZZ Particle Dissolve", "ZZZ Sunbringer Fire")
FX_EFFECT_ONLY = ("ZZZ Energy Flow", "ZZZ Energy Head", "ZZZ Particle Dissolve", "ZZZ Sunbringer Fire")


def _fx_group(m):
    if not m or not m.node_tree:
        return None
    return next((n for n in m.node_tree.nodes if n.type == "GROUP" and n.node_tree and n.node_tree.name in FX_SHADERS), None)


def fx_materials(col):
    out, seen = [], set()
    for o in col.all_objects if col else ():
        if o.type != "MESH" or o.get("zzz_outline_of"):
            continue
        for m in o.data.materials:
            if not m or m.name in seen or m.get("zzz_energy_back_of"):
                continue
            n = _shader_node_of(m)
            hit = None
            if n is not None and "Glow Always" in n.inputs and (
                    m.get("zzz_wengine") or any(n.inputs[k].default_value for k in ("Glow Always", "Glow B Always", "Screen Always"))):
                hit = n
            elif n is not None and any(k in n.inputs and n.inputs[k].default_value
                                       for k in ("Gun Eye", "Burn", "Electro", "Override Outline")):
                hit = n
            elif n is None:
                hit = _fx_group(m)
            if hit is not None:
                seen.add(m.name)
                out.append((m, hit))
    return out


def fx_node(m):
    return _shader_node_of(m) or _fx_group(m)


ENERGY_BACK_MOD = "ZZZ Energy Back"


def fx_twins(m):
    if m is None:
        return []
    out = []
    t = bpy.data.materials.get(m.get("zzz_energy_back", "")) if m.get("zzz_energy_back") else None
    n = _fx_group(t)
    if n is not None:
        out.append(n)
    out += _copies(m)
    return out


EXTRA_PASS_MOD = "ZZZ Extra Pass"


def _switch_mods(mods, on):
    for md in mods:
        if md.show_viewport != on or md.show_render != on:
            md.show_viewport = on
            md.show_render = on


def fx_changed(col):
    extra_of = {m["zzz_extra_of"] for m in bpy.data.materials if m.get("zzz_extra_of")}
    for o in (col.all_objects if col else ()):
        slots = [s.material for s in o.material_slots if s.material]
        back = [md for md in o.modifiers if md.name.startswith(ENERGY_BACK_MOD)]
        if back:
            fronts = [m for m in slots if m.get("zzz_energy_back")]
            _switch_mods(back, not fronts or any(fx_kit.fx_on(m) for m in fronts))
        extra = [md for md in o.modifiers if md.name.startswith(EXTRA_PASS_MOD)]
        if extra:
            fronts = [m for m in slots if m.name in extra_of]
            _switch_mods(extra, not fronts or any(fx_kit.fx_on(m) for m in fronts))


def fx_effect_only(n):
    return bool(n is not None and n.node_tree and n.node_tree.name in FX_EFFECT_ONLY)


def fx_switches(n):
    return [s for s in ("Glow Always", "Glow B Always", "Screen Always", "W-Engine Glow", "Glitch", "Gun Eye", "Energy", "Burn", "Electro",
                          "Override Outline") if s in n.inputs]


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
           HJT_OT_zzz_rim_type, HJT_OT_zzz_env_lights)

def register_extra():
    view_sync.register_extra()


def unregister_extra():
    view_sync.unregister_extra()


def model_label(col):
    name = col.get("zzz_agent_name")
    if not name or not col.name.lower().startswith("avatar_"):
        return ""
    outfit, copy = col.get("zzz_outfit"), re.search(r"\.\d+$", col.name)
    return name + (" (%s)" % outfit if outfit else "") + (copy.group() if copy else "")


SHOW_OP = "hjt_shaders.zzz_show"
REBUILD_OP = "hjt_shaders.zzz_rebuild_char"
_REBUILD_CACHE = {}


def _uses_slots(me, slots):
    import numpy as np
    mi = np.zeros(len(me.polygons), dtype=np.int64)
    me.polygons.foreach_get("material_index", mi)
    return bool(np.isin(mi, list(slots)).any())


def _has_mod(o, name):
    m = o.modifiers.get(name)
    return m is not None and m.type == "NODES" and m.node_group is not None


def outline_objs(objs):
    names = {o.name for o in objs}
    return [o for o in bpy.data.objects if o.type == "MESH" and o.get("zzz_outline_of") in names]


def _no_outline(objs):
    objs = list(dict.fromkeys([*objs, *outline_objs(objs)]))
    outl = {o.get("zzz_outline_of") for o in objs if o.get("zzz_outline_of") and _has_mod(o, "ZZZ Outline")}
    back = {o.get("zzz_outline_of") for o in objs if o.get("zzz_outline_of") and _has_mod(o, "ZZZ Back Faces")}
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
    objs = [o for o in col.all_objects if o.type == "MESH" and o.data]
    sig = tuple((o.name, o.data.name, len(o.data.polygons), tuple(m.name if m else "" for m in o.data.materials),
                 _has_mod(o, "ZZZ Outline"), _has_mod(o, "ZZZ Back Faces"), o.get("zzz_outline_of")) for o in objs)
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
    data = gamefiles.read_json(path, {}).get("forms") or {}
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
    has_fringe = any("See Through" in n.inputs for m, n in nodes)
    outline = any(_has_mod(o, "ZZZ Outline") for o in outline_objs(act.all_objects))
    shadows = (("zzz_self_shadow", "Self Shadow", "self"),)
    cells = ui_kit.feature_cells(body, _me(), list(SWITCHES) + [l for k, l, w in shadows] + (["Outline"] if outline else []))
    for sw in SWITCHES:
        on = any(n.inputs[sw].default_value for m, n in nodes if sw in n.inputs)
        cell = cells[sw]
        if sw == "See Through" and not has_fringe:
            cell = cell.row(align=True)
            cell.enabled = False
            on = False
        op = cell.operator("hjt_shaders.zzz_switch", text=sw, depress=on)
        op.name = act.name
        op.switch = sw
        op.value = not on
    for key, label, which in shadows:
        cells[label].operator("hjt_shaders.zzz_shadows", text=label, depress=bool(context.scene.get(key, 1))).which = which
    if outline:
        on = bool(context.scene.get("zzz_outline_on", 1))
        op = cells["Outline"].operator("hjt_shaders.zzz_outline", text="Outline", depress=on)
        op.name = act.name
        op.value = not on
        box = body.box()
        box.label(text="Outline")
        ui_kit.draw_outline(box, context, _me())


def _draw_see_through(body, context):
    act = _active(context)
    st = [(m, n) for m, n in _shader_nodes(act) if "See Through" in n.inputs and n.inputs["See Through"].default_value]
    if not st:
        body.label(text="No see-through fringe on this character", icon="INFO")
        return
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
    face = next((o for o in (act.all_objects if act else ()) if "face" in o.get("zzz_roles", "").split(",")
                 and o.get("zzz_face_mat")), None)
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
        if not atl and not (tex and tex.image):
            hint = box.column(align=True)
            hint.label(text="No screen pictures in the export", icon="INFO")
            hint.label(text="The game sets them while playing. Export the screen")
            hint.label(text="atlases into a folder named screen in the model folder.")
        if atl:
            box.label(text="Emotion atlases")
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
        rs = [o["renderer"].lower() for o in gamefiles.read_json(path, {}).get("material_overrides") or [] if o.get("renderer")]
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
    return next((n for n in m.node_tree.nodes if n.type == "GROUP" and is_shader_tree(n.node_tree)), None)


GUN_KEY = "zzz_gun_eye_state"


def gun_eye_nodes(col):
    return [(m, n) for m, n in _shader_nodes(col) if "Gun Eye State" in n.inputs and "Gun Eye" in n.inputs
            and n.inputs["Gun Eye"].default_value]


def _gun_path(n):
    return 'nodes["%s"].inputs[%d].default_value' % (n.name, list(n.inputs).index(n.inputs["Gun Eye State"]))


def gun_eye_wired(col):
    root = fx_root(col)
    if root is None or GUN_KEY not in root.keys():
        return False
    for m, n in gun_eye_nodes(col):
        ad = m.node_tree.animation_data
        d = next((d for d in (ad.drivers if ad else ()) if d.data_path == _gun_path(n)), None)
        if d is None or not d.driver.variables or d.driver.variables[0].targets[0].id != root:
            return False
    return True


def wire_gun_eye(col):
    nodes = gun_eye_nodes(col)
    root = fx_root(col)
    if not nodes or root is None:
        return 0
    if GUN_KEY not in root.keys():
        root[GUN_KEY] = float(nodes[0][1].inputs["Gun Eye State"].default_value)
    root.id_properties_ui(GUN_KEY).update(min=0.0, max=4.0, soft_min=0.0, soft_max=4.0, step=100, precision=0,
                                          description="Gun eye state (0 to 4): sets the eye colours; state 1 cycles them")
    for m, n in nodes:
        t = m.node_tree
        path = _gun_path(n)
        t.driver_remove(path)
        d = t.driver_add(path).driver
        d.type = "SUM"
        v = d.variables.new()
        v.type = "SINGLE_PROP"
        v.targets[0].id_type = "OBJECT"
        v.targets[0].id = root
        v.targets[0].data_path = '["%s"]' % GUN_KEY
    root.update_tag()
    return len(nodes)


class HJT_OT_zzz_gun_eye(bpy.types.Operator):
    bl_idname = "hjt_shaders.zzz_gun_eye"
    bl_label = "Add Gun Eye Control"
    bl_description = "Add one Gun eye state slider for this model that drives every gun eye on it. No shader recompile"
    bl_options = {"UNDO"}
    name: bpy.props.StringProperty()

    def execute(self, context):
        col = bpy.data.collections.get(self.name)
        if not col or not wire_gun_eye(col):
            return {"CANCELLED"}
        return {"FINISHED"}


classes = classes + (HJT_OT_zzz_gun_eye,)


def _draw_gun_eye(body, context):
    act = _active(context)
    root = fx_root(act)
    if not gun_eye_wired(act):
        body.operator("hjt_shaders.zzz_gun_eye", text="Add the gun eye control", icon="ADD").name = act.name
        return
    c = body.column()
    c.use_property_split = True
    c.use_property_decorate = True
    c.prop(root, '["%s"]' % GUN_KEY, text="Gun eye state", slider=True)
    hint = body.row()
    hint.enabled = False
    hint.label(text="0 to 4 picks the eye colours, 1 cycles them; keyframe it", icon="INFO")


FACE_PREFIX = "ZZZ_FaceTarget_"


def face_target(col):
    e = bpy.data.objects.get(FACE_PREFIX + col.name) if col else None
    return e if e is not None and "ZZZ Follow" in e.constraints else None


class HJT_OT_zzz_face_camera(bpy.types.Operator):
    bl_idname = "hjt_shaders.zzz_face_camera"
    bl_label = "Use Scene Camera"
    bl_description = "Let the glowing head pieces face the scene's active camera"
    bl_options = {"UNDO"}
    name: bpy.props.StringProperty()

    def execute(self, context):
        e = face_target(bpy.data.collections.get(self.name))
        cam = context.scene.camera
        if e is None:
            return {"CANCELLED"}
        if cam is None:
            self.report({"WARNING"}, "This scene has no active camera")
            return {"CANCELLED"}
        e.constraints["ZZZ Follow"].target = cam
        return {"FINISHED"}


classes = classes + (HJT_OT_zzz_face_camera,)


def _draw_face_target(body, context):
    act = _active(context)
    e = face_target(act)
    if e is None:
        return
    con = e.constraints["ZZZ Follow"]
    row = body.row(align=True)
    row.prop(con, "target", text="Face target")
    row.operator("hjt_shaders.zzz_face_camera", text="", icon="CAMERA_DATA").name = act.name
    hint = body.row()
    hint.enabled = False
    if con.target is None:
        hint.label(text="No target: move %s by hand" % e.name, icon="INFO")
    else:
        hint.label(text="The glowing head pieces turn to face it", icon="INFO")


HEAD_FX_KEY = "zzz_head_fx"


def _head_label(d):
    m = re.search(r"(Promote|Demote)_HeadPoint_(\d+)", d)
    if m:
        return "%s %d" % (m.group(1), int(m.group(2)))
    m = re.search(r"HeadPoint_([A-Za-z]+)(?:_(\d+))?$", d)
    if m:
        return m.group(1) + (" %d" % int(m.group(2)) if m.group(2) else "")
    return d


def head_effects():
    root = os.path.join(gamedata.root(ID), "shared", "head_effects")
    ids = sorted(d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d))) if os.path.isdir(root) else []
    return [(d, _head_label(d)) for d in ids]


class HJT_OT_zzz_head_fx(bpy.types.Operator):
    bl_idname = "hjt_shaders.zzz_head_fx"
    bl_label = "Head Effect"
    bl_description = ("Show the game's glowing Ether head on this monster (Promote = enhanced, Demote = weakened, "
                      "Chaos = dark core), or Off. It follows the head and faces the Face target")
    bl_options = {"UNDO"}
    name: bpy.props.StringProperty()
    effect: bpy.props.StringProperty()

    def execute(self, context):
        col = bpy.data.collections.get(self.name)
        if col is None or (self.effect and self.effect not in [i for i, l in head_effects()]):
            return {"CANCELLED"}
        info = run("build_head_effect.py", EFFECT=self.effect, **char_ctx(col)) or {}
        if self.effect and not info.get("objects"):
            self.report({"WARNING"}, "No head bone or armature found for the head effect")
        return {"FINISHED"}


classes = classes + (HJT_OT_zzz_head_fx,)


def _draw_head_fx(body, context):
    act = _active(context)
    cur = act.get(HEAD_FX_KEY, "") if act else ""
    grid = body.grid_flow(columns=3, align=True)
    for eid, label in [("", "Off")] + head_effects():
        op = grid.operator("hjt_shaders.zzz_head_fx", text=label, depress=cur == eid)
        op.name = act.name
        op.effect = eid
    hint = body.row()
    hint.enabled = False
    hint.label(text="Promote = enhanced, Demote = weakened; the disc faces the Face target", icon="INFO")


LOOK_DIR = "runtime"
LOOK_MARKER = "_RuntimeCs"
LOOK_CONTROLS = (("Dither Fade", "See-through", "mul"), ("Override Rim Glow Alpha", "Rim glow", "abs"),
                 ("Screen Color Alpha", "Screen overlay", "abs"))


def look_model_names(col):
    md = col.get("gs_model_dir", "")
    return [n for n in (prefab_name(col), os.path.basename(md.rstrip("/\\")) if md else "", col.name) if n]


if os.path.isfile(os.path.join(BUILD, "build_look.py")):
    def build_look(col, base_mat, json_path, name):
        made = run("build_look.py", BASE=base_mat.name, LOOK_JSON=json_path, NAME=name, **char_ctx(col))
        return bpy.data.materials.get(made) if made else None


MODEL_NAMES = (HEAD_PREFIX + "{}", FACE_PREFIX + "{}", CHAR_LIGHT + "{}", CHAR_FACE_LIGHT + "{}", "ZZZ Light Receivers {}",
               "ZZZ Face Light Receivers {}", "ZZZ Hair Shadow Map {}", "ZZZ See Through Mask {}", "{} Lights",
               "{} Outlines")


def ui_sections(context):
    act = _active(context)
    out = ["characters"]
    if act and _forms(char_ctx(act)["FORMS"]):
        out.append(("forms", "Forms", "MOD_ARMATURE", False, _draw_forms))
    if act and looks.looks_of(act, _me()):
        out.append("looks")
    if act and (act.get(HEAD_FX_KEY) or char_kind(act) == "monster") and head_effects():
        out.append(("head_fx", "Head effect", "LIGHT_SUN", False, _draw_head_fx))
    if face_target(act):
        out.append(("face_target", "Face target", "CAMERA_DATA", False, _draw_face_target))
    out += [("features", "Shader features", "NODE_MATERIAL", False, _draw_features)]
    if screen_objects(act):
        out.append(("screen", "Screen face (flipbook)", "IMAGE_DATA", False, _draw_screen))
    if gun_eye_nodes(act):
        out.append(("gun_eye", "Gun eye", "HIDE_OFF", False, _draw_gun_eye))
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
