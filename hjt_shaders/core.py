import importlib
import os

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
SKIP_DIRS = ("_trident_textures", "_as", "_mat", "__MACOSX")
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


def resolve_source(path):
    path = os.path.abspath(bpy.path.abspath(path or "")).rstrip("\\/")
    PICKED["file"] = ""
    if os.path.isdir(path):
        return path
    if not os.path.isfile(path):
        raise RuntimeError("Pick a model folder, a model file (.fbx, .uemodel, .obj) or an archive (.zip, .7z, .rar)")
    low = path.lower()
    if low.endswith(MODEL_EXT):
        PICKED["file"] = path
        return os.path.dirname(path)
    if low.endswith(ARCHIVE_EXT):
        return unpack_archive(path)
    raise RuntimeError("%s is not a model or an archive" % os.path.basename(path))


def find_model(folder):
    picked = PICKED["file"]
    if picked and os.path.isfile(picked):
        root = os.path.normcase(os.path.abspath(folder))
        if os.path.normcase(os.path.abspath(picked)).startswith(root):
            return picked
    hits = []
    for dp, dn, fn in os.walk(folder):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        for f in fn:
            if f.lower().endswith(MODEL_EXT):
                hits.append(os.path.join(dp, f))
    hits.sort(key=lambda p: (not os.path.isdir(os.path.join(os.path.dirname(p), "Materials")),
                             not p.lower().endswith(".fbx"), len(p)))
    return hits[0] if hits else None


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


def link_game_lights():
    out = {}
    for p in profiles():
        lo = bpy.data.objects.get(getattr(p, "LIGHT_NAME", "") or "")
        if not lo or lo.type != "LIGHT":
            continue
        others = [c for c in bpy.data.collections if c.get("gs_game") and c.get("gs_game") != p.ID]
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
            for c in list(col.children):
                if c not in others:
                    col.children.unlink(c)
            for c in others:
                if c.name not in col.children:
                    col.children.link(c)
            for o in list(col.objects):
                if o not in extra:
                    col.objects.unlink(o)
            for o in extra:
                if o.name not in col.objects:
                    col.objects.link(o)
            for ch in col.collection_children:
                ch.light_linking.link_state = "EXCLUDE"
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


def registered(c):
    if issubclass(c, bpy.types.Operator) and "." in getattr(c, "bl_idname", ""):
        mod, fn = c.bl_idname.split(".", 1)
        return getattr(bpy.types, "%s_OT_%s" % (mod.upper(), fn), None)
    return getattr(bpy.types, c.__name__, None)


def register_fresh(c):
    old = registered(c)
    if old is not None:
        try:
            bpy.utils.unregister_class(old)
        except RuntimeError:
            pass
    bpy.utils.register_class(c)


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


@bpy.app.handlers.persistent
def hjt_shaders_save(*_):
    recover_and_keep()


def relink_all():
    from . import gamedata
    return sum(gamedata.relink(p.ID) for p in profiles())


@bpy.app.handlers.persistent
def hjt_shaders_relink(*_):
    relink_all()
    recover_and_keep()


def _relink_once():
    relink_all()
    recover_and_keep()
    return None


def _drop_handler():
    for h in list(bpy.app.handlers.load_post):
        if getattr(h, "__name__", "") == "hjt_shaders_relink":
            bpy.app.handlers.load_post.remove(h)
    for h in list(bpy.app.handlers.save_pre):
        if getattr(h, "__name__", "") == "hjt_shaders_save":
            bpy.app.handlers.save_pre.remove(h)


def register():
    _cache["profiles"] = None
    for p in profiles():
        for c in getattr(p, "classes", ()):
            register_fresh(c)
        if hasattr(p, "register_extra"):
            p.register_extra()
    _drop_handler()
    bpy.app.handlers.load_post.append(hjt_shaders_relink)
    bpy.app.handlers.save_pre.append(hjt_shaders_save)
    if not bpy.app.timers.is_registered(_relink_once):
        bpy.app.timers.register(_relink_once, first_interval=0.5)


def unregister():
    _drop_handler()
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
