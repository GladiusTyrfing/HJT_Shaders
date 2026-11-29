import hashlib
import json
import os

import bpy

from ... import core, gamedata
from . import playables
from .view_sync import FACE_LIGHT, register_extra, sync_face_light, sync_outlines, unregister_extra

ID = "zzz"
NAME = "Zenless Zone Zero"
DESCRIPTION = "ZZZ NapAvatarStandard toon shader (body, face SDF, eye, matcap, hair stencil, LUT grade)"
ORDER = 10

HERE = os.path.dirname(__file__)
BUILD = os.path.join(HERE, "build")
SKIP_DIRS = ("_trident_textures", "_as", "_mat")
SWITCHES = ("MatCap", "Specular", "Rim", "Emission", "Hair Shadow", "Cloth Shading", "See Through", "SSS", "Nose Line",
            "Soft Shadows")
SHADER_GROUP = "ZZZ Avatar Standard"
LIGHT_NAME = "ZZZ_Light"
GROUP_PREFIX = "ZZZ "


def find_model(folder):
    hits = []
    for dp, dn, fn in os.walk(folder):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        for f in fn:
            if f.lower().endswith(".fbx"):
                hits.append(os.path.join(dp, f))
    hits.sort(key=lambda p: (not os.path.isdir(os.path.join(os.path.dirname(p), "Materials")), len(p)))
    return hits[0] if hits else None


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
    sc = bpy.context.scene
    col = bpy.data.collections.get(agent)
    if col and len(col.objects):
        return col, False
    if not col:
        col = bpy.data.collections.new(agent)
        sc.collection.children.link(col)
    before = set(bpy.data.objects)
    before_cols = set(bpy.data.collections)

    def adopt():
        for o in [o for o in bpy.data.objects if o not in before]:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            col.objects.link(o)
            o["zzz_agent"] = agent
        for c in sorted((c for c in bpy.data.collections if c not in before_cols and c != col),
                        key=lambda c: -len(c.children_recursive)):
            if not c.all_objects:
                bpy.data.collections.remove(c)

    if then is not None:
        def done(new, cols, ok, summary):
            if not ok:
                print("[HJT_Shaders] HJT FBX+ import did not finish (%s), using Blender's importer" % summary)
                core.import_fbx(fbx)
            adopt()
            then(col)
        if core.import_fbx(fbx, on_done=done) == "pending":
            return col, "pending"
    else:
        core.import_fbx(fbx)
    adopt()
    return col, True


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


def ensure_shared(force=False):
    out = {}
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
    return out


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
    bl_description = "Make this the active character and exclude the other ZZZ characters (keeps Blender light)"
    name: bpy.props.StringProperty()

    def execute(self, context):
        show(self.name)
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
        if any("hair_proxy" in o.get("zzz_roles", "") for o in col.objects):
            run("build_hair_stencil.py", **char_ctx(col))
        self.report({"INFO"}, "Form %s (%s)" % (self.form, info.get("label")))
        return {"FINISHED"}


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
    return face_objects() if bpy.data.objects.get(LIGHT_NAME) else []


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
    return [o.name for o in faces]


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
           HJT_OT_zzz_bb_expr, HJT_OT_zzz_bb_key, HJT_OT_zzz_wengine)

SHOW_OP = "hjt_shaders.zzz_show"
REBUILD_OP = "hjt_shaders.zzz_rebuild_char"
LIGHT_PROPS = ()
LIGHT_GROUPS = (
    ("rim", "Rim light", "LIGHT_SUN", (
        ("zzz_rim_color", "Color", "object"),
        ("zzz_rim_intensity", "Intensity", "object"),
        ("zzz_rim_style_height", "Top only (1) / all edges (0)", "object"),
        ("zzz_rim_style_below", "Boost from below", "object"),
        ("zzz_rim_rot_x", "Rotation X", "object"),
        ("zzz_rim_rot_y", "Rotation Y", "object"),
        ("zzz_rim_rot_z", "Rotation Z", "object"))),
    ("shadow", "Cast shadow", "SHADING_RENDERED", (
        ("zzz_shadow_strength", "Strength", "object"),)),
)
_forms_cache = {}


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
    for sw in SWITCHES:
        on = any(n.inputs[sw].default_value for m, n in nodes if sw in n.inputs)
        op = grid.operator("hjt_shaders.zzz_switch", text=sw, depress=on)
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


def _draw_wengine(body, context):
    col = _active(context)
    nodes = wengine_nodes(col)
    if not nodes:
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
        colm.label(text=m.name, icon="MATERIAL")
        colm.prop(n.inputs["Glow Strength"], "default_value", text="Strength")
        colm.prop(n.inputs["Glow Color"], "default_value", text="Colour")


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


def _draw_agent(body, context):
    act = _active(context)
    key, a = playables.info(act) if act else (None, None)
    col = body.column(align=True)
    if a:
        name = a.get("name", key)
        if act.get("zzz_outfit"):
            name += " (%s)" % act["zzz_outfit"]
        col.label(text=name, icon="USER")
        col.label(text="Playable agent" if a.get("playable") else "Non-playable character", icon="CHECKMARK" if a.get("playable") else "INFO")
    elif act:
        col.label(text="Not in the playables list (NPC, enemy or prop)", icon="INFO")
    if act:
        ctx = char_ctx(act)
        extras = []
        if ctx["SIG_PATH"] or os.path.isfile(os.path.join(ctx["CHAR_DIR"], "signature_weapon.json")):
            extras.append(("Signature W-Engine glow", "LIGHT_SUN"))
        if ctx["FORMS"]:
            extras.append(("Forms", "MOD_ARMATURE"))
        for text, icon in extras:
            col.label(text=text, icon=icon)
    ag = playables.agents()
    if not ag:
        return
    head, sub = body.panel("gs_zzz_playables_list", default_closed=True)
    play = sorted((v.get("name", k), bool(v.get("data"))) for k, v in ag.items() if v.get("playable"))
    head.label(text="Playable agents (%d)" % len(play))
    if sub:
        grid = sub.grid_flow(columns=3, even_columns=True, align=True)
        for name, extra in play:
            grid.label(text=name, icon="LIGHT_SUN" if extra else "DOT")


def ui_sections(context):
    act = _active(context)
    out = ["characters", ("agent", "Agent", "USER", False, _draw_agent)]
    if act and _forms(char_ctx(act)["FORMS"]):
        out.append(("forms", "Forms", "MOD_ARMATURE", False, _draw_forms))
    out += [("features", "Shader features", "NODE_MATERIAL", False, _draw_features)]
    if screen_objects(act):
        out.append(("screen", "Screen face (flipbook)", "IMAGE_DATA", False, _draw_screen))
    if wengine_nodes(act):
        out.append(("wengine", "W-Engine glow (signature)", "LIGHT_SUN", False, _draw_wengine))
    if bangboo_faces(bangboo_rig(act)):
        out.append(("bangboo", "Bangboo expression", "MONKEY", False, _draw_bangboo))
    out += ["light",
            "emission",
            ("hair_shadow", "Hair shadow on face", "MOD_MASK", True, _draw_hair_shadow),
            ("see_through", "See-through fringe", "HIDE_OFF", True, _draw_see_through),
            ("grade", "Character LUT grade", "COLOR", True, _draw_grade),
            ("bloom", "Bloom + tonemap (game)", "LIGHT_SUN", True, _draw_bloom)]
    return out
