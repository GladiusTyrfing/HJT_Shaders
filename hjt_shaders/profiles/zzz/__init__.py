import hashlib
import json
import os
import re

import bpy

from ... import core, gamedata, icons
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
    if force or not g or g.get("gs_hash") != hg:
        keep = _group_values()
        links = _group_links()
        out["groups"] = run("build_groups.py")
        bpy.data.node_groups[SHADER_GROUP]["gs_hash"] = hg
        out["kept_links"] = _restore_links(links)
        out["kept_values"] = _restore_values(keep)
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


def build_character(col, force=False):
    playables.tag(col)
    ctx = char_ctx(col)
    if not ctx["MODEL_DIR"] or not os.path.isdir(ctx["MODEL_DIR"]):
        return {"skipped": "no model folder stored, apply it once from its folder"}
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
    out["fx_speed"] = wire_fx_speed(col)
    out["env_lights"] = sync_env_lights()
    return out


FX_SPEED = "zzz_fx_speed"
FX_DELTA = "zzz_fx_speed_delta"
FX_OFFSET = "zzz_fx_time_offset"
FX_ROOT = "zzz_fx_root"


def fx_root(col):
    if not col:
        return None
    o = bpy.data.objects.get(col.get(FX_ROOT, ""))
    if o and o.name in col.all_objects:
        return o
    roots = [o for o in col.all_objects if o.parent is None or o.parent.name not in col.all_objects]
    return next((o for o in roots if o.type == "ARMATURE"), None) or next((o for o in roots if o.type == "MESH"), None) or \
        (roots[0] if roots else None)


FX_WIRED = "zzz_fx_wired"
FX_PATH = "hjt_fx.speed"


class HJT_PG_fx_live(bpy.types.PropertyGroup):
    speed: bpy.props.FloatProperty(name="Speed", default=1.0, min=0.0, soft_max=5.0, max=20.0,
                                   description="Animation speed of the glow and screen effects (0 stops, 1 = game). Can be keyframed")
    angle: bpy.props.FloatProperty(name="Direction", default=0.0, subtype="ANGLE", soft_min=-3.14159265, soft_max=3.14159265,
                                   description="Direction the effect patterns move in, turned from the game's direction. Can be keyframed")
    size: bpy.props.FloatProperty(name="Pattern size", default=1.0, min=0.05, soft_max=5.0, max=50.0,
                                  description="Size of the moving patterns (2 = twice as big, 0.5 = half). Can be keyframed")
    bright: bpy.props.FloatProperty(name="Brightness", default=1.0, min=0.0, soft_max=5.0, max=100.0,
                                    description="Brightness of all glow and screen effects (0 off, 1 = game). Can be keyframed")
    tint: bpy.props.FloatVectorProperty(name="Tint", size=3, subtype="COLOR", default=(1.0, 1.0, 1.0), min=0.0, soft_max=2.0,
                                        description="Colour multiplied into the glow and screen effects (white = game). Can be keyframed")


FX_LIVE = (("speed", FX_DELTA, "v - 1", None), ("angle", "zzz_fx_angle_rad", "v", None),
           ("size", "zzz_fx_size_delta", "1 / max(v, 0.05) - 1", None), ("bright", "zzz_fx_bright_delta", "v - 1", None),
           ("tint", "zzz_fx_tint_delta", "v - 1", 3))
FX_OLD = {"zzz_fx_speed": "speed", "zzz_fx_angle": "angle", "zzz_fx_size": "size", "zzz_fx_bright": "bright", "zzz_fx_tint": "tint"}


def _drive(o, path, index, root, src, expr):
    if o.animation_data:
        for d in [d for d in o.animation_data.drivers if d.data_path == path and d.array_index == (index or 0)]:
            o.animation_data.drivers.remove(d)
    fc = o.driver_add(path, index) if index is not None else o.driver_add(path)
    drv = fc.driver
    drv.type = "SCRIPTED"
    var = drv.variables.new()
    var.name = "v"
    var.type = "SINGLE_PROP"
    var.targets[0].id_type = "OBJECT"
    var.targets[0].id = root
    var.targets[0].data_path = src
    drv.expression = expr
    drv.is_valid = True


def _channelbag(ob):
    ad = ob.animation_data if ob else None
    if not ad or not ad.action:
        return None
    try:
        from bpy_extras import anim_utils
        return anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
    except Exception:
        return None


def _migrate_fx(root, col):
    if FX_SPEED in col.keys():
        root.hjt_fx.speed = float(col[FX_SPEED])
        del col[FX_SPEED]
    for old, new in FX_OLD.items():
        if old in root.keys():
            v = root[old]
            setattr(root.hjt_fx, new, tuple(v) if hasattr(v, "__len__") else float(v))
            del root[old]
    cb = _channelbag(root)
    for fc in (cb.fcurves if cb else ()):
        for old, new in FX_OLD.items():
            if fc.data_path == '["%s"]' % old:
                fc.data_path = "hjt_fx." + new


def _revalidate_fx():
    for o in bpy.data.objects:
        ad = o.animation_data
        if not ad:
            continue
        hit = False
        for d in ad.drivers:
            if d.data_path.startswith('["zzz_fx') and not d.driver.is_valid:
                d.driver.is_valid = True
                d.driver.expression = d.driver.expression
                hit = True
        if hit:
            o.update_tag()
    return None


def wire_fx_speed(col):
    root = fx_root(col)
    if not root or not hasattr(root, "hjt_fx"):
        return 0
    col[FX_ROOT] = root.name
    _migrate_fx(root, col)
    root[FX_WIRED] = 1
    n = 0
    for o in col.all_objects:
        if o.type != "MESH":
            continue
        if FX_OFFSET not in o.keys():
            o[FX_OFFSET] = 0.0
        for attr, target, expr, size in FX_LIVE:
            if target not in o.keys():
                o[target] = [0.0] * size if size else 0.0
            if size:
                for i in range(size):
                    _drive(o, '["%s"]' % target, i, root, "hjt_fx.%s[%d]" % (attr, i), expr)
            else:
                _drive(o, '["%s"]' % target, None, root, "hjt_fx." + attr, expr)
        o.update_tag()
        n += 1
    if not bpy.app.timers.is_registered(_revalidate_fx):
        bpy.app.timers.register(_revalidate_fx, first_interval=0.3)
    return n


def fx_live_missing(root):
    return not root or not root.get(FX_WIRED)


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

    if then is not None:
        col, imported = import_model(fbx, agent, then=lambda c: then(*finish(c, "hjt_fbx_plus")))
        if imported == "pending":
            return agent, {"pending": "Importing with HJT FBX+"}
    else:
        col, imported = import_model(fbx, agent)
    return finish(col, imported)


def rebuild(context, hard=False):
    out = {"shared": ensure_shared(force=hard)}
    for col in characters():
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


_FX_ITEMS = {"items": []}


def _fx_mat_items(self, context):
    col = bpy.data.collections.get(self.name)
    items = [(m.name, m.name, "", "MATERIAL", i) for i, (m, _) in enumerate(fx_materials(col))]
    _FX_ITEMS["items"] = items or [("", "(no effect materials)", "")]
    return _FX_ITEMS["items"]


def _stage_attr(sock_name):
    return re.sub(r"\W+", "_", sock_name.lower())


def _stage_kind(s):
    if s in ("Screen Scale", "Screen Blink", "Screen Multiply") or s.endswith(("Two Colors", "Multiply Albedo")):
        return "bool"
    if s.endswith("Blend Mode"):
        return "int"
    if s.endswith(("Color", "Color 2")):
        return "color"
    if s.endswith(("Scale", "Offset", "Speed", "Move")):
        return "vec"
    return "float"


_STAGING = {"busy": False}


def _stage_write(st, s):
    mat = bpy.data.materials.get(st.material)
    node = _shader_node_of(mat)
    if not node or s not in node.inputs:
        return False
    sock = node.inputs[s]
    new = _stage_get(st, s)
    if new == _sock_val(sock):
        return False
    sock.default_value = new if sock.type in ("RGBA", "VECTOR") else type(sock.default_value)(new)
    return True


def _stage_live_update(s):
    def update(self, context):
        if not _STAGING["busy"] and self.live_view:
            _stage_write(self, s)
    return update


def _live_toggled(self, context):
    if self.live_view and not _STAGING["busy"]:
        mat = bpy.data.materials.get(self.material)
        node = _shader_node_of(mat)
        for s in _layer_socks(node) if node else ():
            _stage_write(self, s)


def _stage_annotations():
    ann = {"material": bpy.props.StringProperty(), "show_settings": bpy.props.BoolProperty(name="Material settings", default=True),
           "live_view": bpy.props.BoolProperty(name="Live view", default=False, update=_live_toggled,
                                               description="On: every change shows in the viewport straight away (recompiles the "
                                                           "material on each change). Off: change freely, then press Apply once")}
    for _, _, socks in FX_LAYER_UI:
        for s in socks:
            k = _stage_kind(s)
            up = _stage_live_update(s)
            if k == "bool":
                p = bpy.props.BoolProperty(name=s, update=up)
            elif k == "int":
                p = bpy.props.IntProperty(name=s, min=0, max=2, update=up)
            elif k == "color":
                p = bpy.props.FloatVectorProperty(name=s, size=4, subtype="COLOR", min=0.0, soft_max=1.0, default=(1.0, 1.0, 1.0, 1.0),
                                                  update=up)
            elif k == "vec":
                p = bpy.props.FloatVectorProperty(name=s, size=3, update=up)
            else:
                p = bpy.props.FloatProperty(name=s, update=up)
            ann[_stage_attr(s)] = p
    return ann


HJT_PG_fx_stage = type("HJT_PG_fx_stage", (bpy.types.PropertyGroup,), {"__annotations__": _stage_annotations()})


def _layer_socks(node):
    return [s for _, active, socks in FX_LAYER_UI if active(node) for s in socks
            if s in node.inputs and hasattr(node.inputs[s], "default_value")]


def _sock_val(sock):
    v = sock.default_value
    if sock.type in ("RGBA", "VECTOR"):
        return [float(x) for x in v]
    if sock.type == "BOOLEAN":
        return bool(v)
    if sock.type == "INT":
        return int(v)
    return float(v)


def _stage_get(st, s):
    v = getattr(st, _stage_attr(s))
    return [float(x) for x in v] if hasattr(v, "__len__") else v


def fx_stage(mat):
    st = bpy.context.window_manager.hjt_fx_stage
    node = _shader_node_of(mat)
    if not node:
        return 0
    _STAGING["busy"] = True
    try:
        st.material = mat.name
        for s in _layer_socks(node):
            setattr(st, _stage_attr(s), _sock_val(node.inputs[s]))
    finally:
        _STAGING["busy"] = False
    return len(_layer_socks(node))


def fx_stage_dirty(mat):
    st = bpy.context.window_manager.hjt_fx_stage
    node = _shader_node_of(mat)
    if not node or st.material != mat.name:
        return False
    for s in _layer_socks(node):
        a = _stage_get(st, s)
        b = _sock_val(node.inputs[s])
        a = a if isinstance(a, list) else [a]
        b = b if isinstance(b, list) else [b]
        if any(abs(float(x) - float(y)) > 1e-6 for x, y in zip(a, b)):
            return True
    return False


def _fx_mat_changed(self, context):
    m = bpy.data.materials.get(self.material)
    if m:
        fx_stage(m)


class HJT_OT_zzz_fx_apply(bpy.types.Operator):
    bl_idname = "hjt_shaders.zzz_fx_apply"
    bl_label = "Apply Effect Settings"
    bl_description = "Write the edited effect settings to the material (recompiles it once)"
    bl_options = {"UNDO"}
    material: bpy.props.StringProperty()
    reset: bpy.props.BoolProperty(options={"SKIP_SAVE"})

    def execute(self, context):
        mat = bpy.data.materials.get(self.material)
        node = _shader_node_of(mat)
        if not node:
            return {"CANCELLED"}
        if self.reset:
            fx_stage(mat)
            return {"FINISHED"}
        st = context.window_manager.hjt_fx_stage
        if st.material != mat.name:
            return {"CANCELLED"}
        n = 0
        for s in _layer_socks(node):
            sock = node.inputs[s]
            new = _stage_get(st, s)
            if new != _sock_val(sock):
                sock.default_value = new if sock.type in ("RGBA", "VECTOR") else type(sock.default_value)(new)
                n += 1
        self.report({"INFO"}, "%d effect setting%s applied" % (n, "" if n == 1 else "s"))
        return {"FINISHED"}


class HJT_OT_zzz_fx_editor(bpy.types.Operator):
    bl_idname = "hjt_shaders.zzz_fx_editor"
    bl_label = "Material Preview"
    bl_description = ("Open the effect editor for this character: live direction, pattern size, brightness, tint and speed "
                      "(no recompile, can be keyframed), plus each material's effect settings (applied with one button)")
    name: bpy.props.StringProperty(options={"SKIP_SAVE"})
    material: bpy.props.EnumProperty(name="Material", items=_fx_mat_items, update=_fx_mat_changed, options={"SKIP_SAVE"})

    def invoke(self, context, event):
        mats = fx_materials(bpy.data.collections.get(self.name))
        names = [m.name for m, _ in mats]
        if names:
            pick = self.material if self.material in names else names[0]
            if self.material != pick:
                self.material = pick
            fx_stage(bpy.data.materials[pick])
        return context.window_manager.invoke_popup(self, width=440)

    def execute(self, context):
        return {"FINISHED"}

    def _head(self, layout, title, icon, sec, hint=""):
        row = layout.row()
        ic = icons.get(sec) if sec else 0
        if ic:
            row.label(text=title, icon_value=ic)
        else:
            row.label(text=title, icon=icon)
        if hint:
            r = row.row()
            r.alignment = "RIGHT"
            r.enabled = False
            r.label(text=hint)

    def draw(self, context):
        lay = self.layout
        col = bpy.data.collections.get(self.name)
        root = fx_root(col)
        if not root:
            lay.label(text="No character", icon="ERROR")
            return
        self._head(lay, "Effects  ·  " + col.name, "SHADERFX", "sec_fx_editor")
        box = lay.box()
        self._head(box, "Live controls", "TIME", "sec_fx_speed", "instant, can be keyframed")
        if fx_live_missing(root):
            box.operator("hjt_shaders.zzz_rebuild_char", text="Rebuild to add speed, direction, size and tint",
                         icon="FILE_REFRESH").name = col.name
        else:
            fx = root.hjt_fx
            sp = box.column()
            sp.use_property_split = True
            sp.use_property_decorate = True
            sp.prop(fx, "speed", text="Speed")
            for p in ("angle", "size", "bright", "tint"):
                sp.prop(fx, p)
        mats = fx_materials(col)
        if not mats:
            lay.label(text="No effect materials on this character", icon="INFO")
            return
        st = context.window_manager.hjt_fx_stage
        mat = bpy.data.materials.get(self.material) or mats[0][0]
        node = next((n for m, n in mats if m == mat), mats[0][1])
        box = lay.box()
        self._head(box, "Material effect settings", "NODE_MATERIAL", "sec_features", "%d material%s" % (len(mats), "" if len(mats) == 1 else "s"))
        r = box.row(align=True)
        r.scale_y = 1.15
        r.prop(self, "material", text="")
        if st.material != mat.name:
            op = box.operator("hjt_shaders.zzz_fx_apply", text="Load settings of " + mat.name, icon="IMPORT")
            op.material = mat.name
            op.reset = True
            return
        r = box.row(align=True)
        r.prop(st, "live_view", text="Live view" if st.live_view else "Apply when done", toggle=True,
               icon="HIDE_OFF" if st.live_view else "CHECKMARK")
        hint = box.row()
        hint.enabled = False
        hint.label(text="Every change recompiles the material" if st.live_view else "Change freely, Apply recompiles once")
        for title, active, socks in FX_LAYER_UI:
            if not active(node):
                continue
            head, body = box.panel("hjt_fx_layer_" + _stage_attr(title), default_closed=False)
            head.label(text=title, icon="SHADERFX")
            if not body:
                continue
            grid = body.grid_flow(columns=2, even_columns=True, align=True)
            vecs = []
            for s in socks:
                if s not in node.inputs:
                    continue
                attr = _stage_attr(s)
                label = s.replace("Glow B ", "").replace("Glow ", "").replace("Screen ", "")
                if _stage_kind(s) == "vec":
                    vecs.append((attr, label))
                else:
                    grid.prop(st, attr, text=label)
            for attr, label in vecs:
                row = body.row(align=True)
                row.label(text=label)
                row.prop(st, attr, index=0, text="X")
                row.prop(st, attr, index=1, text="Y")
        row = box.row(align=True)
        row.scale_y = 1.2
        if not st.live_view:
            dirty = fx_stage_dirty(mat)
            row.alert = dirty
            op = row.operator("hjt_shaders.zzz_fx_apply", text="Apply" if dirty else "No changes", icon="CHECKMARK")
            op.material = mat.name
            row.alert = False
        op = row.operator("hjt_shaders.zzz_fx_apply", text="Reset" if not st.live_view else "Reload from material", icon="LOOP_BACK")
        op.material = mat.name
        op.reset = True


class HJT_OT_zzz_fx_speed(bpy.types.Operator):
    bl_idname = "hjt_shaders.zzz_fx_speed"
    bl_label = "Effect Speed"
    bl_description = "Set how fast this character's glow and screen effects move (0 stops them, 1 is the game's speed)"
    bl_options = {"UNDO"}
    name: bpy.props.StringProperty()
    value: bpy.props.FloatProperty(min=0.0)
    key: bpy.props.BoolProperty(options={"SKIP_SAVE"})

    def execute(self, context):
        col = bpy.data.collections.get(self.name)
        root = fx_root(col)
        if not root or not hasattr(root, "hjt_fx"):
            return {"CANCELLED"}
        if fx_live_missing(root):
            wire_fx_speed(col)
        if not self.key:
            root.hjt_fx.speed = self.value
        if self.key or fx_speed_animated(root):
            root.keyframe_insert(FX_PATH, frame=context.scene.frame_current)
        root.update_tag()
        return {"FINISHED"}


def fx_speed_animated(root):
    cb = _channelbag(root)
    return bool(cb and any(f.data_path == FX_PATH for f in cb.fcurves))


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


classes = (HJT_PG_fx_live, HJT_PG_fx_stage, HJT_OT_zzz_show, HJT_OT_zzz_rebuild_char, HJT_OT_zzz_form, HJT_OT_zzz_switch, HJT_OT_zzz_shadows, HJT_OT_zzz_outline,
           HJT_OT_zzz_select_light, HJT_OT_zzz_screen_step, HJT_OT_zzz_screen_set, HJT_OT_zzz_screen_key,
           HJT_OT_zzz_bb_expr, HJT_OT_zzz_bb_key, HJT_OT_zzz_wengine, HJT_OT_zzz_fx_speed, HJT_OT_zzz_fx_apply, HJT_OT_zzz_fx_editor,
           HJT_OT_zzz_st_mode, HJT_OT_zzz_rim_type, HJT_OT_zzz_env_lights)

def register_extra():
    bpy.types.Object.hjt_fx = bpy.props.PointerProperty(type=HJT_PG_fx_live)
    bpy.types.WindowManager.hjt_fx_stage = bpy.props.PointerProperty(type=HJT_PG_fx_stage)
    view_sync.register_extra()


def unregister_extra():
    view_sync.unregister_extra()
    for owner, name in ((bpy.types.WindowManager, "hjt_fx_stage"), (bpy.types.Object, "hjt_fx")):
        if hasattr(owner, name):
            try:
                delattr(owner, name)
            except (AttributeError, RuntimeError):
                pass


SHOW_OP = "hjt_shaders.zzz_show"
REBUILD_OP = "hjt_shaders.zzz_rebuild_char"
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


def _grade_node():
    comp = bpy.data.node_groups.get("ZZZ Compositor")
    if not comp:
        return None
    return next((n for n in comp.nodes if n.type == "GROUP" and n.node_tree and n.node_tree.name == "ZZZ Character Grade"), None)


def _bloom_node():
    comp = bpy.data.node_groups.get("ZZZ Compositor")
    if not comp:
        return None
    return next((n for n in comp.nodes if n.type == "GROUP" and n.node_tree and n.node_tree.name == "ZZZ Bloom"), None)


def _draw_bloom(body, context):
    bn = _bloom_node()
    if not bn:
        body.label(text="No compositor bloom yet: Apply a model first", icon="INFO")
        return
    body.prop(bn.inputs["Bloom"], "default_value", text="Bloom")
    body.prop(bn.inputs["Preset"], "default_value", text="Preset")
    col = body.column(align=True)
    col.prop(bn.inputs["Threshold"], "default_value", text="Threshold (game 0.45)")
    col.prop(bn.inputs["Strength"], "default_value", text="Strength (1 = game)")
    comp = bpy.data.node_groups.get("ZZZ Compositor")
    tn = next((n for n in comp.nodes if n.type == "GROUP" and n.node_tree and n.node_tree.name == "ZZZ Game Tonemap"), None) if comp else None
    if tn:
        body.separator()
        body.prop(tn.inputs["Tonemap"], "default_value", text="Game tonemap (UberPost LUT)")
        col = body.column(align=True)
        col.prop(tn.inputs["LUT"], "default_value", text="Scene LUT")
        col.prop(tn.inputs["Exposure"], "default_value", text="Exposure")


def _mod_input(mod, name):
    for it in mod.node_group.interface.items_tree:
        if getattr(it, "in_out", None) == "INPUT" and it.name == name:
            return getattr(mod.properties.inputs, it.identifier, None)
    return None


def _draw_forms(body, context):
    act = _active(context)
    forms = _forms(char_ctx(act)["FORMS"]) if act else {}
    row = body.row(align=True)
    cur = act.get("zzz_form", "1")
    for k, v in forms.items():
        op = row.operator("hjt_shaders.zzz_form", text=v.get("label", k), depress=(k == cur))
        op.name = act.name
        op.form = k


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
        if "zzz_outline_scale" in context.scene.keys():
            body.prop(context.scene, '["zzz_outline_scale"]', text="Outline width")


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


def _draw_grade(body, context):
    gn = _grade_node()
    if not gn:
        body.label(text="No compositor grade yet: Apply a model first", icon="INFO")
        return
    for s in ("On", "LUT", "Mix", "Exposure", "Invert", "Tint Amount", "Tint Dark", "Tint Bright"):
        if s in gn.inputs:
            body.prop(gn.inputs[s], "default_value", text=s)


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
        op = row.operator("hjt_shaders.zzz_fx_editor", text="", icon="PREFERENCES")
        op.name = col.name
        op.material = m.name
    _open_preview(body, col)


def _open_preview(layout, col):
    r = layout.row()
    r.scale_y = 1.2
    ic = icons.get("sec_fx_editor")
    if ic:
        op = r.operator("hjt_shaders.zzz_fx_editor", text="Open Material Preview", icon_value=ic)
    else:
        op = r.operator("hjt_shaders.zzz_fx_editor", text="Open Material Preview", icon="MATERIAL")
    op.name = col.name


def _draw_fx_speed(body, context):
    col = _active(context)
    root = fx_root(col)
    if fx_live_missing(root) or not hasattr(root, "hjt_fx"):
        body.operator("hjt_shaders.zzz_rebuild_char", text="Rebuild to add the effect controls", icon="FILE_REFRESH").name = col.name
        return
    row = body.row(align=True)
    row.prop(root.hjt_fx, "speed", text="Speed (0 stops, 1 = game)")
    op = row.operator("hjt_shaders.zzz_fx_speed", text="", icon="KEY_HLT" if not fx_speed_animated(root) else "KEYINGSET")
    op.name = col.name
    op.key = True
    row = body.row(align=True)
    cur = float(root.hjt_fx.speed)
    for label, v in (("Stop", 0.0), ("Half", 0.5), ("Game", 1.0), ("Double", 2.0)):
        op = row.operator("hjt_shaders.zzz_fx_speed", text=label, depress=abs(cur - v) < 1e-4)
        op.name = col.name
        op.value = v
    body.label(text="Keyframe it to change speed over time", icon="INFO")
    if not (wengine_nodes(col) or sig_targets(col)):
        _open_preview(body, col)


def _draw_fx_only(body, context):
    _open_preview(body, _active(context))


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
        out.append(("fx_speed", "Effect animation speed", "TIME", False, _draw_fx_speed))
    elif has_fx(act) and not (wengine_nodes(act) or sig_targets(act)):
        out.append(("fx_editor", "Effects", "SHADERFX", False, _draw_fx_only))
    if bangboo_faces(bangboo_rig(act)):
        out.append(("bangboo", "Bangboo expression", "MONKEY", False, _draw_bangboo))
    out += ["light",
            ("rim", "Rim light", "LIGHT_HEMI", True, _draw_rim),
            "emission",
            ("hair_shadow", "Hair shadow on face", "MOD_MASK", True, _draw_hair_shadow),
            ("see_through", "See-through fringe", "HIDE_OFF", True, _draw_see_through),
            ("grade", "Character LUT grade", "COLOR", True, _draw_grade),
            ("bloom", "Bloom + tonemap (game)", "LIGHT_SUN", True, _draw_bloom)]
    return out
