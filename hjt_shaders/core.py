import importlib
import json
import os
import re
import traceback

import bpy

ROOT = os.path.dirname(__file__)
PROFILE_DIR = os.path.join(ROOT, "profiles")
_cache = {"profiles": None, "items": []}


def _drop_unshipped(names):
    import shutil
    for name in names:
        shutil.rmtree(os.path.join(PROFILE_DIR, name), ignore_errors=True)
        try:
            os.remove(os.path.join(ROOT, "icons", "game_%s.png" % name))
        except OSError:
            pass


def profiles():
    if _cache["profiles"] is None:
        from . import config
        names = [n for n in sorted(os.listdir(PROFILE_DIR)) if os.path.isfile(os.path.join(PROFILE_DIR, n, "__init__.py"))]
        if __package__.startswith("bl_ext."):
            _drop_unshipped([n for n in names if n not in config.SHIPPED_PROFILES])
            names = [n for n in names if n in config.SHIPPED_PROFILES]
        out = [importlib.import_module(f"{__package__}.profiles.{name}") for name in names]
        out.sort(key=lambda p: getattr(p, "ORDER", 100))
        _cache["profiles"] = out
    return _cache["profiles"]


def get(pid):
    return next((p for p in profiles() if p.ID == pid), None)


def profile_items(self, context):
    from . import icons
    out = []
    for i, p in enumerate(profiles()):
        ic = icons.get("game_" + getattr(p, "ICON", p.ID))
        out.append((p.ID, p.NAME, p.DESCRIPTION, ic, i) if ic else (p.ID, p.NAME, p.DESCRIPTION, "NONE", i))
    _cache["items"] = out or [("NONE", "No profiles", "")]
    return _cache["items"]


MODEL_EXT = (".fbx", ".uemodel", ".obj")
ARCHIVE_EXT = (".zip", ".7z", ".rar")
SKIP_DIRS = ("_trident_textures", "_as", "_mat", "__MACOSX", "HJT_Model")
UNPACK_MARK = ".hjt_unpacked"
PICKED = {"file": ""}


def _fbx_plus_archives():
    import importlib
    import sys
    for name in list(sys.modules):
        if name.endswith(".hjt_fbx_plus"):
            try:
                return importlib.import_module(name + ".archives")
            except ImportError:
                return None
    return None


def unpack_archive(path):
    stem = os.path.splitext(os.path.basename(path))[0]
    dest = os.path.join(os.path.dirname(path), stem)
    mark = os.path.join(dest, UNPACK_MARK)
    st = os.stat(path)
    sig = "%d %d" % (st.st_size, int(st.st_mtime))
    try:
        with open(mark, encoding="utf-8") as f:
            if f.read().strip() == sig:
                return dest
    except OSError:
        pass
    os.makedirs(dest, exist_ok=True)
    arc = _fbx_plus_archives()
    if arc is not None:
        try:
            with arc.open_archive(path) as r:
                enc = getattr(r, "has_encrypted", False)
                if enc() if callable(enc) else enc:
                    raise RuntimeError("%s is password protected: extract it yourself and pick the folder" % os.path.basename(path))
                r.extract(r.files(), dest)
        except arc.ArchiveError as e:
            raise RuntimeError("Could not unpack %s: %s" % (os.path.basename(path), e))
    elif path.lower().endswith(".zip"):
        import zipfile
        with zipfile.ZipFile(path) as z:
            root = os.path.realpath(dest)
            for info in z.infolist():
                target = os.path.realpath(os.path.join(dest, info.filename))
                if not target.startswith(root + os.sep) and target != root:
                    continue
                z.extract(info, dest)
    else:
        raise RuntimeError("Unpacking .7z / .rar needs HJT FBX+")
    with open(mark, "w", encoding="utf-8") as f:
        f.write(sig)
    return dest


def clean_path(path):
    return (path or "").strip().strip('"').strip()


def resolve_source(path):
    PICKED["file"] = ""
    path = clean_path(path)
    if not path:
        raise RuntimeError("Pick a model folder first")
    path = os.path.abspath(bpy.path.abspath(path)).rstrip("\\/")
    if os.path.isdir(path):
        return path
    parent = os.path.dirname(path)
    if not os.path.exists(path) and not os.path.splitext(path)[1] and os.path.isdir(parent):
        return parent
    if not os.path.isfile(path):
        raise RuntimeError("Pick a model folder, a model file (.fbx, .uemodel, .obj) or an archive (.zip, .7z, .rar)")
    low = path.lower()
    if low.endswith(MODEL_EXT):
        PICKED["file"] = path
        return os.path.dirname(path)
    if low.endswith(ARCHIVE_EXT):
        return unpack_archive(path)
    raise RuntimeError("%s is not a model or an archive" % os.path.basename(path))


def find_models(folder):
    hits = []
    for dp, dn, fn in os.walk(folder):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        for f in fn:
            if f.lower().endswith(MODEL_EXT):
                hits.append(os.path.join(dp, f))
    hits.sort(key=lambda p: (not os.path.isdir(os.path.join(os.path.dirname(p), "Materials")),
                             not p.lower().endswith(".fbx"), len(p)))
    return hits


def find_model(folder):
    picked = PICKED["file"]
    if picked and os.path.isfile(picked):
        root = os.path.join(os.path.normcase(os.path.abspath(folder)), "")
        if os.path.normcase(os.path.abspath(picked)).startswith(root):
            return picked
    return next(iter(find_models(folder)), None)


def drop_empty(col):
    if col.all_objects:
        return False
    for c in list(col.children_recursive):
        bpy.data.collections.remove(c)
    bpy.data.collections.remove(col)
    return True


def import_model(path, agent, tag, then=None):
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
            o[tag] = agent
        for c in sorted((c for c in bpy.data.collections if c not in before_cols and c != col),
                        key=lambda c: -len(c.children_recursive)):
            if not c.all_objects:
                bpy.data.collections.remove(c)

    if then is not None:
        def done(new, cols, ok, summary):
            if not ok and not new:
                print("[HJT_Shaders] HJT FBX+ import did not finish (%s)" % summary)
                from . import logs
                logs.write("ERROR", "HJT FBX+ import did not finish (%s)" % os.path.basename(path), summary or "")
                if path.lower().endswith((".fbx", ".obj")):
                    import_fbx(path)
            adopt()
            if drop_empty(col):
                from . import ops
                ops._popup("Nothing was imported from %s.\n%s" % (os.path.basename(path), str(summary or "")[:120]))
                return
            then(col)
        if import_fbx(path, on_done=done) == "pending":
            return col, "pending"
    else:
        import_fbx(path)
    adopt()
    return col, True


def fbx_is_binary(path):
    with open(path, "rb") as f:
        return f.read(18) == b"Kaydara FBX Binary"


def import_fbx(path, on_done=None):
    from . import deps
    use_plus = not bpy.app.background and deps.fbx_plus_enabled_pref() and deps.fbx_plus_available()
    if on_done is not None and use_plus:
        try:
            deps.start_import(path, on_done)
            return "pending"
        except Exception as e:
            print("[HJT_Shaders] HJT FBX+ import failed:", e)
            from . import logs
            logs.error("HJT FBX+ import could not start (%s)" % os.path.basename(path), e)
    low = path.lower()
    if low.endswith(".uemodel"):
        raise RuntimeError("UEModel files are imported with HJT FBX+: install or enable it (Addon section)")
    if low.endswith(".obj"):
        bpy.ops.wm.obj_import(filepath=path)
        return "obj"
    if fbx_is_binary(path):
        bpy.ops.import_scene.fbx(filepath=path, use_custom_normals=True, use_image_search=False, ignore_leaf_bones=True,
                                 automatic_bone_orientation=False)
        return "classic"
    bpy.ops.wm.fbx_import(filepath=path, use_custom_normals=True, ignore_leaf_bones=True, import_colors="SRGB")
    return "ufbx (ASCII FBX)"


def run_script(path, ns):
    with open(path, encoding="utf-8") as f:
        code = compile(f.read(), path, "exec")
    exec(code, ns)
    return ns.get("result")


def save_if_saved():
    if bpy.data.filepath:
        bpy.ops.wm.save_mainfile()
        return True
    return False


ENV_EXCLUDES = "HJT ENV Light Excludes"
_ENV_OLD = ("ZZZ ENV Light Excludes", "GI ENV Light Excludes")
_OWN_LIGHT = ("_light_id", "_face_of", "_template")


def open_layers(scene):
    helpers = {_post(p, "layer") for p in profiles()}
    open_in = [w.view_layer for w in bpy.context.window_manager.windows if w.scene == scene]
    return [vl for vl in scene.view_layers if vl.name not in helpers and (vl.use or vl in open_in)]


def used_collections():
    out = set()
    for scene in bpy.data.scenes:
        for vl in open_layers(scene):
            stack = [vl.layer_collection]
            while stack:
                lc = stack.pop()
                stack += lc.children
                c = lc.collection
                if not lc.exclude and not (c.hide_viewport and c.hide_render):
                    out.add(c)
    for o in bpy.data.objects:
        c = o.instance_collection
        if c is not None and c not in out:
            out |= {c, *c.children_recursive}
    return out


def fill_light_list(lst, models, used=None):
    used = used_collections() if used is None else used
    want = [c for c in models if c in used]
    have = list(lst.children)
    for c in have:
        if c not in want:
            lst.children.unlink(c)
    for c in want:
        if c not in have:
            lst.children.link(c)
    for cc in lst.collection_children:
        if cc.light_linking.link_state != "EXCLUDE":
            cc.light_linking.link_state = "EXCLUDE"


def game_models(skip=None):
    return [c for c in bpy.data.collections if c.library is None and c.get("gs_game") and c.get("gs_game") != skip]


def untagged_model(c, key):
    return not (c.get("gs_game") or c.get(SUB_KEY) or c.name.endswith(" Rig Widgets")) and any(o.get(key) == c.name for o in c.objects)


def _env_off_models():
    return [c for p in profiles() if hasattr(p, "env_on") and hasattr(p, "char_light")
            for c in p.characters() if not p.env_on(c) and p.char_light(c) is not None]


def sync_light_lists():
    used = used_collections()
    for p in profiles():
        lst = bpy.data.collections.get("GS Light Excludes " + p.ID)
        if lst is not None:
            fill_light_list(lst, game_models(p.ID), used)
        lst = bpy.data.collections.get(getattr(p, "BLOCKERS", "") or "")
        if lst is not None:
            fill_light_list(lst, dict.fromkeys(game_models() + p.characters()), used)
    lst = bpy.data.collections.get(ENV_EXCLUDES)
    if lst is not None:
        fill_light_list(lst, _env_off_models(), used)


def exclude_env_lights():
    cols = _env_off_models()
    templates = {getattr(p, "LIGHT_NAME", "") for p in profiles()}
    ex = bpy.data.collections.get(ENV_EXCLUDES)
    old = [c for c in bpy.data.collections if c != ex and c.library is None and c.name.startswith((ENV_EXCLUDES,) + _ENV_OLD)]
    if cols:
        ex = ex or bpy.data.collections.new(ENV_EXCLUDES)
        for o in list(ex.objects):
            ex.objects.unlink(o)
        fill_light_list(ex, cols)
    n = 0
    for lo in bpy.data.objects:
        if lo.type != "LIGHT" or lo.library is not None:
            continue
        cur = lo.light_linking.receiver_collection
        ours = cur is not None and (cur == ex or cur in old)
        own = lo.name in templates or any(k.endswith(_OWN_LIGHT) and lo.get(k) for k in lo.keys())
        if own or not cols:
            if ours:
                lo.light_linking.receiver_collection = None
        elif cur is None or ours:
            if cur != ex:
                lo.light_linking.receiver_collection = ex
            n += 1
    for c in old + ([ex] if ex is not None and not cols else []):
        bpy.data.collections.remove(c)
    return n


def comp_effect(scene, name):
    return next((e for e in scene.compositor_effects if name and e.node_group and e.node_group.name == name), None)


def comp_tree(scene, name):
    e = comp_effect(scene, name)
    return e.node_group if e else None


def _post(p, key):
    return (getattr(p, "POST", None) or {}).get(key, "")


def shown_games(scene):
    out = set()
    for vl in open_layers(scene):
        stack = [vl.layer_collection]
        while stack:
            lc = stack.pop()
            stack += lc.children
            c = lc.collection
            pid = c.get("gs_game")
            if not pid or pid in out or lc.exclude or (c.hide_viewport and c.hide_render):
                continue
            if any(o.type == "MESH" and not (o.hide_viewport and o.hide_render) for o in c.all_objects):
                out.add(pid)
    return out


def split_post(scene):
    from . import comp_focus
    games = [(p, comp_tree(scene, _post(p, "compositor"))) for p in profiles()]
    games = [(p, t) for p, t in games if t is not None and t.library is None]
    if not games:
        return
    seen = shown_games(scene)
    on = [p for p, _t in games if p.ID in seen] if seen else [p for p, _t in games]
    for p, t in games:
        own = _post(p, "mask")
        others = [_post(q, "mask") for q in on if q is not p and _post(q, "mask")]
        want = ["off"] if p not in on else [] if len(on) < 2 else ["own", own] if own else ["rest", *others] if others else []
        made = [n for n in t.nodes if n.get("hjt_split")]
        mark = json.dumps(["blur", *want])
        if made and made[0]["hjt_split"] == mark or not made and not want:
            continue
        for n in made:
            t.nodes.remove(n)
        users = [n for n in t.nodes if n.type == "GROUP" and n.node_tree and "Source" in n.inputs
                 and n.node_tree.name in (_post(p, "bloom"), _post(p, "tonemap"))]
        rl = max((n for n in t.nodes if n.type == "R_LAYERS"), key=lambda n: sum(o.is_linked for o in n.outputs), default=None)
        names = want[1:]
        if not want or not users or names and (rl is None or any(n not in rl.outputs for n in names)):
            continue
        layer = scene.view_layers.get(rl.layer) if names else None
        if layer is not None and not layer.use_pass_z:
            layer.use_pass_z = True
        x = min(n.location_absolute.x for n in users)
        y = min(n.location_absolute.y - max(n.height, 100.0) for n in t.nodes) - 200.0
        frame = t.nodes.new("NodeFrame")
        frame.label = "Own Pixels Only"
        frame["hjt_split"] = mark
        out = rl.outputs[names[0]] if names else None
        if want[0] == "off":
            v = t.nodes.new("ShaderNodeValue")
            v.label = "no model shown"
            v.parent, v.location = frame, (x, y)
            v["hjt_split"] = mark
            out = v.outputs[0]
            out.default_value = 0.0
        elif want[0] == "rest":
            for i, name in enumerate(names):
                m = t.nodes.new("ShaderNodeMath")
                m.operation, m.use_clamp = "SUBTRACT", True
                m.label = "without other game"
                m.parent, m.location = frame, (x + i * 200.0, y)
                m["hjt_split"] = mark
                if i:
                    t.links.new(out, m.inputs[0])
                else:
                    m.inputs[0].default_value = 1.0
                t.links.new(rl.outputs[name], m.inputs[1])
                out = m.outputs[0]
        else:
            r = t.nodes.new("NodeReroute")
            r.label = "own pixels"
            r.parent, r.location = frame, (x, y)
            r["hjt_split"] = mark
            t.links.new(out, r.inputs[0])
            out = r.outputs[0]
        if names:
            n = comp_focus.add_blur(t, rl, out, parent=frame, location=(x + len(names) * 200.0, y), width=180.0)
            n["hjt_split"] = mark
            out = n.outputs["Mask"]
        for n in users:
            t.links.new(out, n.inputs["Source"])
    if comp_focus.blurs(scene):
        comp_focus.watch()


def place_comp(scene, tree):
    if comp_effect(scene, tree.name) is None:
        e = scene.compositor_effects.new(tree.name)
        e.node_group = tree
    split_post(scene)


def link_game_lights():
    out = {}
    for p in profiles():
        lo = bpy.data.objects.get(getattr(p, "LIGHT_NAME", "") or "")
        if not lo or lo.type != "LIGHT":
            continue
        others = game_models(p.ID)
        extra = list(getattr(p, "light_excludes", lambda: [])())
        name = "GS Light Excludes " + p.ID
        col = bpy.data.collections.get(name)
        if not others and not extra:
            lo.light_linking.receiver_collection = None
            if col:
                bpy.data.collections.remove(col)
            out[lo.name] = []
        else:
            col = col or bpy.data.collections.new(name)
            fill_light_list(col, others)
            for o in list(col.objects):
                if o not in extra:
                    col.objects.unlink(o)
            for o in extra:
                if o.name not in col.objects:
                    col.objects.link(o)
            for co in col.collection_objects:
                co.light_linking.link_state = "EXCLUDE"
            lo.light_linking.receiver_collection = col
            out[lo.name] = [c.name for c in others] + [o.name for o in extra]
        hook = getattr(p, "post_light_link", None)
        if hook:
            out[lo.name + " (extra)"] = hook(lo)
    return out


def merge_duplicate_groups():
    prefixes = tuple(getattr(p, "GROUP_PREFIX", "") for p in profiles() if getattr(p, "GROUP_PREFIX", ""))
    merged = []
    for g in list(bpy.data.node_groups):
        base, dot, num = g.name.rpartition(".")
        if not dot or not num.isdigit() or len(num) != 3 or not base.startswith(prefixes) or g.library:
            continue
        keep = bpy.data.node_groups.get(base)
        if not keep or keep == g or keep.bl_idname != g.bl_idname:
            continue
        g.user_remap(keep)
        merged.append(g.name)
        bpy.data.node_groups.remove(g)
    return merged


def leave_edit_mode(context):
    if context.mode in {"OBJECT", "POSE"} or not bpy.ops.object.mode_set.poll():
        return
    bpy.ops.object.mode_set(mode="OBJECT")


def build_each(cols, build):
    from . import logs
    out, failed = {}, []
    for name in [c.name for c in cols]:
        col = bpy.data.collections.get(name)
        if col is None:
            continue
        try:
            out[name] = build(col)
        except Exception as e:
            traceback.print_exc()
            logs.error("Rebuild failed for %s" % name, e)
            failed.append(name)
    if failed:
        out["failed"] = failed
    return out


def apply_existing(p, context, folder, col):
    fbx = p.find_model(folder) if hasattr(p, "find_model") else None
    col["gs_game"] = p.ID
    col["gs_model_dir"] = os.path.dirname(fbx) if fbx else folder
    info = {"shared": p.ensure_shared()}
    info.update(p.build_character(col))
    return col.name, info


def layer_collection(name):
    def walk(lc):
        yield lc
        for c in lc.children:
            yield from walk(c)
    return next((lc for lc in walk(bpy.context.view_layer.layer_collection) if lc.name == name), None)


def char_visible(name):
    lc = layer_collection(name)
    return bool(lc) and not lc.exclude


def set_char_visible(name, on):
    lc = layer_collection(name)
    if lc is not None:
        lc.exclude = not on
        sync_light_lists()


def char_of(col, chars):
    if col is None:
        return None
    if col in chars:
        return col
    return next((c for c in chars if col in c.children_recursive), None)


def char_of_object(ob, chars):
    while ob is not None:
        hit = next((h for h in (char_of(c, chars) for c in ob.users_collection) if h), None)
        if hit:
            return hit
        ob = ob.parent
    return None


_PICKED_IN = {"key": None}


def _work_key(ob):
    if ob is None or ob.mode == "OBJECT":
        return None
    bone = ob.data.bones.active if ob.type == "ARMATURE" else None
    return ob.name, ob.mode, bone.name if bone else ""


def _selected_character(vl, chars):
    ob = vl.objects.active
    if _PICKED_IN["key"] is not None:
        if _PICKED_IN["key"] == _work_key(ob):
            return None
        _PICKED_IN["key"] = None
    if ob is None or not ob.select_get(view_layer=vl):
        ob = next(iter(vl.objects.selected), None)
    return char_of_object(ob, chars)


def chosen_character(context, chars):
    vl = getattr(context, "view_layer", None)
    if vl is not None:
        lc = vl.active_layer_collection
        hit = (_selected_character(vl, chars) or char_of(lc.collection if lc else None, chars)
               or char_of_object(vl.objects.active, chars))
        if hit:
            return hit
    s = getattr(context.scene, "hjt_shaders", None)
    col = bpy.data.collections.get(s.character) if s and s.character else None
    return col if col in chars and char_visible(col.name) else None


def active_character(context, chars):
    if not chars:
        return None
    return chosen_character(context, chars) or next((c for c in chars if char_visible(c.name)), None) or chars[0]


def models():
    return [(p, c) for p in profiles() if hasattr(p, "characters") for c in p.characters()]


def shown(context):
    s = getattr(context.scene, "hjt_shaders", None)
    menu = get(s.game) if s else None
    pairs = models()
    if not pairs:
        return menu, None
    chars = [c for p, c in pairs]
    col = chosen_character(context, chars)
    if col is None:
        col = active_character(context, [c for p, c in pairs if p == menu] or chars)
    return next(p for p, c in pairs if c == col), col


def set_active_character(context, name):
    s = getattr(context.scene, "hjt_shaders", None)
    if s is not None and s.character != name:
        s.character = name
    vl = getattr(context, "view_layer", None)
    if vl is None:
        return
    lc = layer_collection(name)
    if lc is not None and vl.active_layer_collection != lc:
        vl.active_layer_collection = lc
    chars = [c for p, c in models()]
    ob = vl.objects.active
    _PICKED_IN["key"] = None
    if _work_key(ob) is not None:
        own = char_of_object(ob, chars)
        if own is not None and own.name != name:
            _PICKED_IN["key"] = _work_key(ob)
        return
    for o in list(vl.objects.selected):
        own = char_of_object(o, chars)
        if own is not None and own.name != name:
            o.select_set(False, view_layer=vl)


def target_collection(context):
    sel = [o for o in context.selected_objects if o.type in ("MESH", "ARMATURE", "EMPTY")]
    if not sel:
        return None
    root = context.scene.collection
    cols = {c for o in sel for c in o.users_collection}
    if len(cols) == 1:
        c = next(iter(cols))
        if c != root:
            return c
    arm = next((o for o in sel if o.type == "ARMATURE"), None) or next((o.parent for o in sel if o.parent and o.parent.type == "ARMATURE"), None)
    name = (arm.name if arm else sel[0].name).split(".")[0]
    col = bpy.data.collections.new(name)
    root.children.link(col)
    move = set(sel)
    for o in list(move):
        if o.parent:
            move.add(o.parent)
        move.update(o.children_recursive)
    for o in move:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)
    return col


def detect(folder):
    for p in profiles():
        try:
            if p.detect(folder):
                return p
        except Exception:
            pass
    return None


def _open_sidebars():
    return [a.spaces.active for w in bpy.context.window_manager.windows for a in w.screen.areas
            if getattr(a.spaces.active, "show_region_ui", False)]


def reload_addon(pkg):
    shut = [sp.as_pointer() for sp in _open_sidebars()]
    for sp in _open_sidebars():
        sp.show_region_ui = False

    def show():
        for w in bpy.context.window_manager.windows:
            for a in w.screen.areas:
                if a.spaces.active.as_pointer() in shut:
                    a.spaces.active.show_region_ui = True

    def swap():
        import addon_utils
        import sys
        try:
            addon_utils.disable(pkg, default_set=False)
            for name in [n for n in sys.modules if n == pkg or n.startswith(pkg + ".")]:
                del sys.modules[name]
            addon_utils.enable(pkg, default_set=False, persistent=True)
        finally:
            bpy.app.timers.register(show, first_interval=0.2)

    bpy.app.timers.register(swap, first_interval=0.3)


def file_window_open():
    wm = bpy.context.window_manager
    for w in (wm.windows if wm else ()):
        for a in w.screen.areas:
            if a.type == "FILE_BROWSER" and (w.screen.is_temporary or a.spaces.active.active_operator is not None):
                return True
    return False


def registered(c):
    if issubclass(c, bpy.types.Operator) and "." in getattr(c, "bl_idname", ""):
        mod, fn = c.bl_idname.split(".", 1)
        return getattr(bpy.types, "%s_OT_%s" % (mod.upper(), fn), None)
    return getattr(bpy.types, c.__name__, None) or (c if getattr(c, "is_registered", False) else None)


def register_fresh(c):
    old = registered(c)
    if old is not None:
        try:
            bpy.utils.unregister_class(old)
        except RuntimeError:
            pass
    bpy.utils.register_class(c)


NAME_KEY = "gs_name"
NAME_TYPES = ("objects", "lights", "collections", "images", "node_groups", "materials")
EXTRA_MODEL_NAMES = []
_RENAME_OWNER = object()


def rename_model(p, old, new):
    done = {old: new}
    for fmt in tuple(getattr(p, "MODEL_NAMES", ())) + tuple(EXTRA_MODEL_NAMES):
        a, b = fmt.replace("{}", old), fmt.replace("{}", new)
        for attr in NAME_TYPES:
            data = getattr(bpy.data, attr)
            idb = data.get(a)
            if idb is not None and idb.library is None and data.get(b) is None:
                idb.name = b
                done[a] = idb.name
    for data in (bpy.data.objects, bpy.data.collections, bpy.data.lights):
        for idb in data:
            if idb.library is not None:
                continue
            for k in list(idb.keys()):
                v = idb.get(k)
                if isinstance(v, str) and v in done and k != SRC_KEY:
                    idb[k] = done[v]
    for sc in bpy.data.scenes:
        gs = getattr(sc, "hjt_shaders", None)
        if gs is not None and gs.character == old:
            gs.character = new
    return done


def rig_widgets(col):
    out = set()
    for o in (col.all_objects if col else ()):
        if o.type == "ARMATURE" and o.pose:
            out.update(pb.custom_shape for pb in o.pose.bones if pb.custom_shape)
    return out


def part_meshes(col):
    skip = rig_widgets(col)
    return [o for o in (col.all_objects if col else ()) if o.type == "MESH" and o not in skip]


SRC_KEY = "hjt_src_name"
SUB_KEY = "hjt_sub"
KEEP_NAMES = "hjt_keep_names"
_HEX = re.compile(r"[0-9a-f]{6,8}")
_DROP = {"separatemesh", "model", "avatar", "monster", "npc", "male", "female", "mesh"}


def src_name(o):
    return o.get(SRC_KEY) or o.name


def unclear_name(name):
    return bool(re.match(r"^Armature(\.\d+)?$", name) or name.startswith("SeparateMesh_") or "_Model_" in name
                or re.search(r"\.\d{3,}$", name))


def rename_collection(p, col, new):
    old = col.name
    if col.get(KEEP_NAMES) or not new or new == old or re.sub(r"\.\d+$", "", old) == new:
        return old
    if SRC_KEY not in col.keys():
        col[SRC_KEY] = old
    col.name = new
    rename_model(p, old, col.name)
    col[NAME_KEY] = col.name
    return col.name


def part_label(src, col):
    tail = re.sub(r"\.\d+$", "", src).rsplit("_Model_", 1)[-1]
    get = getattr(col, "get", None)
    orig = get(SRC_KEY) if get else None
    names = [col.name] + ([re.sub(r"\.\d+$", "", orig)] if isinstance(orig, str) and orig else [])
    words = {w.lower() for n in names for w in re.split(r"[\s_\-]+", n) if w}
    squashes = [re.sub(r"[\s_\-]", "", n).lower() for n in names]
    keep = []
    for t in tail.split("_"):
        lo = t.lower()
        if not t or _HEX.fullmatch(lo) or lo in words or lo in _DROP or re.fullmatch(r"size\d+", lo):
            continue
        if len(lo) >= 3 and any(s.startswith(lo) for s in squashes):
            continue
        keep.append(t)
    return "_".join(keep) or "Body"


def owned(o):
    return any(k.endswith("_of") and isinstance(o.get(k), str) for k in o.keys())


def tidy_names(col, skip=None, every=False):
    done = {}
    if col.get(KEEP_NAMES):
        return done
    widgets = rig_widgets(col)
    objs = [o for o in col.all_objects if o.type in ("MESH", "ARMATURE") and o not in widgets
            and not owned(o) and not (skip and skip(o))]
    for o in sorted(objs, key=src_name):
        src = src_name(o)
        if not (every or unclear_name(src)):
            continue
        want = col.name + ("_Armature" if o.type == "ARMATURE" else "_" + part_label(src, col))
        if re.sub(r"\.\d+$", "", o.name) == want:
            continue
        old = o.name
        o[SRC_KEY] = src
        o.name = want
        if o.data and o.data.users == 1 and o.data.library is None:
            o.data.name = o.name
        done[old] = o.name
    if done:
        for o in col.all_objects:
            owner = next((o.get(k) for k in o.keys() if k.endswith("_of") and o.get(k) in done), None)
            if owner and o.name.startswith(owner + "_"):
                old = o.name
                o.name = done[owner] + o.name[len(owner):]
                if o.data and o.data.users == 1 and o.data.library is None:
                    o.data.name = o.name
                done[old] = o.name
        for data in (bpy.data.objects, bpy.data.collections, bpy.data.lights):
            for idb in data:
                if idb.library is not None:
                    continue
                for k in list(idb.keys()):
                    v = idb.get(k)
                    if isinstance(v, str) and v in done and k != SRC_KEY:
                        idb[k] = done[v]
    return done


def _has_parent(c):
    return any(c.name in sc.collection.children for sc in bpy.data.scenes) or \
        any(c.name in x.children for x in bpy.data.collections if x != c)


def sub_col(col, kind):
    c = next((c for c in col.children_recursive if c.get(SUB_KEY) == kind), None)
    if c is None:
        name = col.name + " " + kind
        c = bpy.data.collections.get(name)
        if c is None or c.library is not None:
            c = bpy.data.collections.new(name)
        if not _has_parent(c):
            col.children.link(c)
    c[SUB_KEY] = kind
    return c


def mod_prefix(p):
    word = (getattr(p, "POST", None) or {}).get("compositor", "").split(" ")[0]
    return word + " " if word else ""


def shader_mod(m, prefix):
    return m.type != "ARMATURE" and bool(prefix) and m.name.startswith(prefix)


SUB_ORDER = ("Outlines", "Lights")


ARRANGED = "hjt_arranged"
ORDER_KEY = "hjt_order"
_ORDER = {}


def _sort_links(col):
    out = [("o:" + o.name, l) for o, l in zip(col.objects, getattr(col, "collection_objects", ()))
           if o.parent is None or o.parent.name not in col.objects]
    out += [("c:" + c.name, l) for c, l in zip(col.children, getattr(col, "collection_children", ()))]
    return out if out and hasattr(out[0][1], "sort_index") else []


def mark_arranged(col):
    if ARRANGED not in col.keys() and any(c.get(SUB_KEY) for c in col.children_recursive):
        col[ARRANGED] = 1


def keep_order(col, shown):
    key = (bpy.data.filepath, col.name)
    if not shown:
        was = _ORDER.pop(key, None)
        if was:
            col[ORDER_KEY] = json.dumps(was)
        return False
    links, changed = _sort_links(col), False
    if ORDER_KEY in col.keys():
        want = {n: i for i, n in enumerate(json.loads(col[ORDER_KEY]))}
        del col[ORDER_KEY]
        links.sort(key=lambda x: (want.get(x[0], len(want)), x[1].sort_index))
        for i, (_n, l) in enumerate(links):
            if l.sort_index != i:
                l.sort_index = i
                changed = True
    if any(l.sort_index >= 0 for _n, l in links):
        _ORDER[key] = [n for n, l in sorted(links, key=lambda x: x[1].sort_index)]
    else:
        _ORDER.pop(key, None)
    return changed


def subs_last(col, order=None):
    if col.get(ARRANGED):
        links = dict(_sort_links(col))
        last = max((l.sort_index for l in links.values()), default=-1)
        for c in col.children:
            l = links.get("c:" + c.name)
            if l is not None and l.sort_index < 0 and c.get(SUB_KEY):
                last += 1
                l.sort_index = last
        return []
    col[ARRANGED] = 1
    order = tuple(order or SUB_ORDER)
    pos = lambda c: order.index(c[SUB_KEY]) if c[SUB_KEY] in order else len(order)
    links = getattr(col, "collection_children", None)
    olinks = getattr(col, "collection_objects", None)
    if links is None or olinks is None or not hasattr(links[0] if len(links) else None, "sort_index"):
        return [c.name for c in sorted((c for c in col.children if c.get(SUB_KEY)), key=pos)]
    rank = lambda v: v if v >= 0 else 1 << 30
    tops = [l for o, l in zip(col.objects, olinks) if o.parent is None or o.parent.name not in col.objects]
    kids = list(zip(col.children, links))
    rest = [l for c, l in kids if not c.get(SUB_KEY)]
    subs = sorted(((c, l) for c, l in kids if c.get(SUB_KEY)), key=lambda x: pos(x[0]))
    for i, l in enumerate(sorted(tops + rest, key=lambda l: rank(l.sort_index)) + [l for c, l in subs]):
        if l.sort_index != i:
            l.sort_index = i
    return [c.name for c, l in subs]


def spots(o):
    return [(c, next((l.sort_index for x, l in zip(c.objects, c.collection_objects) if x == o), -1)) for c in o.users_collection]


def put_back(o, where):
    for c, i in where:
        c.objects.link(o)
        if i >= 0:
            next(l for x, l in zip(c.objects, c.collection_objects) if x == o).sort_index = i


PLACED = "hjt_placed"


def move_to(o, dst):
    if o.get(PLACED):
        return
    o[PLACED] = 1
    if any(not c.get("gs_game") for c in o.users_collection):
        return
    if o.name not in dst.objects:
        dst.objects.link(o)
    for c in list(o.users_collection):
        if c != dst:
            c.objects.unlink(o)


HIDDEN_KEY = "gs_game_hidden"


def show_game_hidden(col):
    shown = []
    parts = part_meshes(col)
    for o in parts:
        if HIDDEN_KEY not in o.keys():
            continue
        if o[HIDDEN_KEY]:
            o.hide_viewport = False
            o.hide_render = False
            shown.append(o.name)
        del o[HIDDEN_KEY]
    for h in parts:
        src = next((h[k] for k in h.keys() if "outline_of" in k and isinstance(h[k], str)), None)
        if src in shown:
            h.hide_viewport = False
            h.hide_render = False
    return shown


_FOLLOW_TRIED = set()


def _master(c):
    return any(c == sc.collection for sc in bpy.data.scenes)


def follow_moved_models(retry=True):
    if retry:
        _FOLLOW_TRIED.clear()
    out = []
    for col in [c for c in bpy.data.collections if c.get("gs_game") and c.library is None]:
        if col.name in _FOLLOW_TRIED or any(o.type == "MESH" for o in col.all_objects):
            continue
        p = get(col["gs_game"])
        names = {col.name, col.get(NAME_KEY) or col.name}
        count = {}
        for o in bpy.data.objects:
            if o.library is not None or not any(k.endswith("_agent") and o.get(k) in names for k in o.keys()):
                continue
            for c in o.users_collection:
                if c != col and c.library is None and not c.get("gs_game") and not _master(c):
                    count[c] = count.get(c, 0) + 1
        if p is None or not count:
            _FOLLOW_TRIED.add(col.name)
            continue
        target = max(count, key=count.get)
        old = col.name
        keys = list(col.keys())
        for k in keys:
            if k != NAME_KEY:
                target[k] = col[k]
            del col[k]
        target[NAME_KEY] = target.name
        if target.name != old:
            rename_model(p, old, target.name)
        prefix = getattr(p, "FX_PREFIX", "")
        rk = prefix + "root"
        if prefix and rk in target.keys() and target[rk] not in target.all_objects:
            del target[rk]
            from . import fx_kit
            fx_kit.wire_fx(target, p)
        out.append((old, target.name))
    return out


def _follow_later():
    try:
        if follow_moved_models(retry=False):
            sync_names(follow=False)
    except Exception as e:
        from . import logs
        logs.error("Following a moved model failed", e)
    return None


def _post_later():
    if bpy.app.is_job_running("RENDER"):
        return 1.0
    try:
        for s in bpy.data.scenes:
            if s.library is None:
                split_post(s)
    except Exception as e:
        from . import logs
        logs.error("Matching the screen effects to the shown models failed", e)
    try:
        sync_light_lists()
    except Exception as e:
        from . import logs
        logs.error("Matching the light lists to the shown models failed", e)
    return None


def watch_post():
    if not bpy.app.timers.is_registered(_post_later):
        bpy.app.timers.register(_post_later, first_interval=0.2)


@bpy.app.handlers.persistent
def hjt_shaders_models_moved(*_):
    watch_post()
    if bpy.app.timers.is_registered(_follow_later):
        return
    for c in bpy.data.collections:
        if c.get("gs_game") and c.library is None and c.name not in _FOLLOW_TRIED \
                and not any(o.type == "MESH" for o in c.all_objects):
            bpy.app.timers.register(_follow_later, first_interval=0.2)
            return


def sync_names(follow=True):
    if follow:
        follow_moved_models()
    chars = {}
    for p in profiles():
        fn = getattr(p, "characters", None)
        for c in (fn() if fn else ()):
            chars.setdefault(c, p)
    out = []
    for col, p in chars.items():
        if col.library is not None:
            continue
        old = col.get(NAME_KEY)
        if old == col.name:
            continue
        if old and bpy.data.collections.get(old) not in chars:
            out.append(rename_model(p, old, col.name))
        col[NAME_KEY] = col.name
    return out


def _on_rename(*_):
    try:
        sync_names()
    except Exception as e:
        from . import logs
        logs.error("Following a model rename failed", e)


def watch_renames():
    bpy.msgbus.clear_by_owner(_RENAME_OWNER)
    bpy.msgbus.subscribe_rna(key=(bpy.types.Collection, "name"), owner=_RENAME_OWNER, args=(), notify=_on_rename)


MODEL_COPY = "gs_model"


def agent_key(p):
    pre = getattr(p, "FX_PREFIX", "")
    return pre[:-3] + "agent" if pre.endswith("fx_") else ""


def _scene_roots():
    return {s.collection for s in bpy.data.scenes}


def keep_model_copies():
    for c in bpy.data.collections:
        if c.library is not None or not c.get("gs_game"):
            continue
        data = {k: c[k] for k in c.keys() if isinstance(c[k], (str, int, float))}
        for o in c.all_objects:
            if o.type != "ARMATURE" or o.library is not None:
                continue
            old = o[MODEL_COPY].to_dict() if MODEL_COPY in o.keys() else None
            if old != data:
                o[MODEL_COPY] = data


def recover_models():
    out = []
    roots = _scene_roots()
    for p in profiles():
        ak = agent_key(p)
        if not ak:
            continue
        groups = {}
        for o in bpy.data.objects:
            v = o.get(ak)
            if o.library is None and isinstance(v, str) and v:
                groups.setdefault(v, []).append(o)
        models = [c for c in bpy.data.collections if c.library is None and c.get("gs_game") == p.ID]
        for name, objs in groups.items():
            if not any(o.type == "MESH" for o in objs):
                continue
            if any(o.name in c.all_objects for c in models for o in objs):
                continue
            col = bpy.data.collections.get(name)
            if col is None or col.library is not None or col.get("gs_game") not in (None, p.ID):
                col = bpy.data.collections.new(name)
            if not any(col == r or col in r.children_recursive for r in roots):
                bpy.context.scene.collection.children.link(col)
            moving, stack = [], list(objs)
            while stack:
                o = stack.pop()
                if o in moving:
                    continue
                moving.append(o)
                stack += list(o.children)
            for o in moving:
                if o.name not in col.objects:
                    col.objects.link(o)
                for c in list(o.users_collection):
                    if c != col and (c in roots or any(x.type == "LIGHT" for x in c.objects)):
                        c.objects.unlink(o)
            arm = next((o for o in objs if o.type == "ARMATURE" and MODEL_COPY in o.keys()), None)
            for k, v in (arm[MODEL_COPY].to_dict() if arm else {}).items():
                if k not in col.keys():
                    col[k] = v
            col["gs_game"] = p.ID
            for o in objs:
                if o.get(ak) != col.name:
                    o[ak] = col.name
            rk = p.FX_PREFIX + "root"
            if rk in col.keys() and col[rk] not in col.all_objects:
                del col[rk]
            if rk not in col.keys():
                from . import fx_kit
                fx_kit.wire_fx(col, p)
            models.append(col)
            out.append(col.name)
    return out


def recover_and_keep():
    try:
        out = recover_models()
        keep_model_copies()
        return out
    except Exception as e:
        from . import logs
        logs.error("Finding the models in this file failed", e)
        return []


OWN_BLOCKERS = "hjt_own_blockers"
_SAVED_BLOCKERS = {}


def link_all_blockers():
    for p in profiles():
        fn = getattr(p, "link_blockers", None)
        if fn is None or not p.characters():
            continue
        try:
            fn()
        except Exception as exc:
            from . import logs
            logs.error("Linking the shadow blockers failed (%s)" % p.ID, exc)


def _own_blockers(col, have):
    own = have.get(col)
    if own is None:
        own = bpy.data.collections.new(col.name + " Own Blockers")
        own[OWN_BLOCKERS] = 1
        own.children.link(col)
        have[col] = own
    for cc in own.collection_children:
        cc.light_linking.link_state = "EXCLUDE"
    return own


def split_blockers():
    restore_blockers()
    have = {}
    for c in [c for c in bpy.data.collections if c.library is None and c.get(OWN_BLOCKERS)]:
        kids = list(c.children)
        if len(kids) == 1 and kids[0].get("gs_game") and kids[0] not in have:
            have[kids[0]] = c
        elif not c.users:
            bpy.data.collections.remove(c)
    for m in [c for c in bpy.data.collections if c.library is None and c.get("gs_game")]:
        for o in m.all_objects:
            if o.type != "LIGHT" or o.library is not None:
                continue
            blk = o.light_linking.blocker_collection
            if blk is None or blk.get(OWN_BLOCKERS) or not any(c != m and c.get("gs_game") for c in blk.children):
                continue
            _SAVED_BLOCKERS[o.name] = blk.name
            o.light_linking.blocker_collection = _own_blockers(m, have)


def restore_blockers():
    for name, blk in _SAVED_BLOCKERS.items():
        o, c = bpy.data.objects.get(name), bpy.data.collections.get(blk)
        if o is not None and c is not None:
            o.light_linking.blocker_collection = c
    _SAVED_BLOCKERS.clear()


VIEW_HIDDEN = "hjt_view_hidden"


def mark_hidden():
    for m in [c for c in bpy.data.collections if c.library is None and c.get("gs_game")]:
        for o in m.all_objects:
            if o.library is None and o.hide_viewport:
                o[VIEW_HIDDEN] = 1


def clear_hidden_marks():
    for o in bpy.data.objects:
        if o.library is None and VIEW_HIDDEN in o.keys():
            del o[VIEW_HIDDEN]


def hide_again(cols):
    for c in cols:
        for o in c.all_objects:
            if o.library is None and VIEW_HIDDEN in o.keys():
                o.hide_viewport = True
                del o[VIEW_HIDDEN]


@bpy.app.handlers.persistent
def hjt_shaders_save(*_):
    recover_and_keep()
    try:
        mark_hidden()
    except Exception as e:
        from . import logs
        logs.error("Noting the hidden parts for the saved file failed", e)
    try:
        split_blockers()
    except Exception as e:
        from . import logs
        logs.error("Keeping the models apart in the saved file failed", e)
        restore_blockers()


@bpy.app.handlers.persistent
def hjt_shaders_saved(*_):
    restore_blockers()
    clear_hidden_marks()


def gather_imported(cols):
    fresh = set(cols)
    tree = set()
    for r in _scene_roots():
        tree |= {r, *r.children_recursive}
    out = []
    for c in cols:
        if not c.get("gs_game") or c in tree:
            continue
        loose = [(o, u) for o in c.all_objects for u in o.users_collection if u in tree and u not in fresh]
        if not loose:
            continue
        loose[0][1].children.link(c)
        for o, u in loose:
            u.objects.unlink(o)
        out.append(c.name)
    return out


def models_added():
    for p in profiles():
        fn = getattr(p, "models_added", None)
        if fn is None:
            continue
        try:
            fn()
        except Exception as exc:
            from . import logs
            logs.error("Finishing the added models failed (%s)" % p.ID, exc)


@bpy.app.handlers.persistent
def hjt_shaders_imported(ctx, *_):
    try:
        cols = [i.id for i in ctx.import_items if isinstance(i.id, bpy.types.Collection)]
        if any(c.get("gs_game") for c in cols):
            gather_imported(cols)
            hide_again([c for c in cols if c.get("gs_game") and c.library is None])
            exclude_env_lights()
            link_all_blockers()
            models_added()
    except Exception as e:
        from . import logs
        logs.error("Keeping an appended model together failed", e)


def relink_all():
    from . import gamedata
    return sum(gamedata.relink(p.ID) for p in profiles())


def update_opened():
    for p in profiles():
        fn = getattr(p, "update_opened", None)
        if fn is None:
            continue
        try:
            fn()
        except Exception as exc:
            from . import logs
            logs.error("Updating the opened file failed (%s)" % p.ID, exc)


@bpy.app.handlers.persistent
def hjt_shaders_relink(*_):
    clear_hidden_marks()
    update_opened()
    relink_all()
    watch_renames()
    recover_and_keep()
    _on_rename()
    link_all_blockers()
    watch_post()


def _relink_once():
    update_opened()
    relink_all()
    watch_renames()
    recover_and_keep()
    _on_rename()
    link_all_blockers()
    watch_post()
    return None


def _drop_handler():
    for lst, name in ((bpy.app.handlers.load_post, "hjt_shaders_relink"),
                      (bpy.app.handlers.depsgraph_update_post, "hjt_shaders_models_moved"),
                      (bpy.app.handlers.save_pre, "hjt_shaders_save"),
                      (bpy.app.handlers.save_post, "hjt_shaders_saved"),
                      (bpy.app.handlers.save_post_fail, "hjt_shaders_saved"),
                      (bpy.app.handlers.blend_import_post, "hjt_shaders_imported")):
        for h in list(lst):
            if getattr(h, "__name__", "") == name:
                lst.remove(h)


def register():
    _cache["profiles"] = None
    for p in profiles():
        for c in getattr(p, "classes", ()):
            register_fresh(c)
        if hasattr(p, "register_extra"):
            p.register_extra()
    _drop_handler()
    bpy.app.handlers.load_post.append(hjt_shaders_relink)
    bpy.app.handlers.depsgraph_update_post.append(hjt_shaders_models_moved)
    bpy.app.handlers.save_pre.append(hjt_shaders_save)
    bpy.app.handlers.save_post.append(hjt_shaders_saved)
    bpy.app.handlers.save_post_fail.append(hjt_shaders_saved)
    bpy.app.handlers.blend_import_post.append(hjt_shaders_imported)
    if not bpy.app.timers.is_registered(_relink_once):
        bpy.app.timers.register(_relink_once, first_interval=0.5)


def unregister():
    _drop_handler()
    bpy.msgbus.clear_by_owner(_RENAME_OWNER)
    if bpy.app.timers.is_registered(_follow_later):
        bpy.app.timers.unregister(_follow_later)
    if bpy.app.timers.is_registered(_post_later):
        bpy.app.timers.unregister(_post_later)
    if bpy.app.timers.is_registered(_relink_once):
        bpy.app.timers.unregister(_relink_once)
    for p in reversed(profiles()):
        if hasattr(p, "unregister_extra"):
            p.unregister_extra()
        for c in reversed(getattr(p, "classes", ())):
            for k in (c, registered(c)):
                if k is None:
                    continue
                try:
                    bpy.utils.unregister_class(k)
                except RuntimeError:
                    pass
    _cache["profiles"] = None
