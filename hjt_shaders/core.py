import importlib
import os
import re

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
    PICKED["file"] = ""
    if not (path or "").strip():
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
        root = os.path.normcase(os.path.abspath(folder))
        if os.path.normcase(os.path.abspath(picked)).startswith(root):
            return picked
    return next(iter(find_models(folder)), None)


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


ENV_EXCLUDES = "HJT ENV Light Excludes"
_ENV_OLD = ("ZZZ ENV Light Excludes", "GI ENV Light Excludes")
_OWN_LIGHT = ("_light_id", "_face_of", "_template")


def exclude_env_lights():
    cols, templates = [], set()
    for p in profiles():
        templates.add(getattr(p, "LIGHT_NAME", ""))
        if hasattr(p, "env_on") and hasattr(p, "char_light"):
            cols += [c for c in p.characters() if not p.env_on(c) and p.char_light(c) is not None]
    ex = bpy.data.collections.get(ENV_EXCLUDES)
    old = [c for c in (bpy.data.collections.get(n) for n in _ENV_OLD) if c is not None]
    if cols:
        ex = ex or bpy.data.collections.new(ENV_EXCLUDES)
        for o in list(ex.objects):
            ex.objects.unlink(o)
        for c in list(ex.children):
            if c not in cols:
                ex.children.unlink(c)
        for c in cols:
            if c.name not in ex.children:
                ex.children.link(c)
        for cc in ex.collection_children:
            cc.light_linking.link_state = "EXCLUDE"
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


def char_of(col, chars):
    if col is None:
        return None
    if col in chars:
        return col
    return next((c for c in chars if col in c.children_recursive), None)


def active_character(context, chars):
    if not chars:
        return None
    vl = getattr(context, "view_layer", None)
    lc = vl.active_layer_collection if vl else None
    hit = char_of(lc.collection if lc else None, chars)
    if hit:
        return hit
    ob = vl.objects.active if vl else None
    if ob is not None:
        hit = next((h for h in (char_of(c, chars) for c in ob.users_collection) if h), None)
        if hit:
            return hit
    s = getattr(context.scene, "hjt_shaders", None)
    col = bpy.data.collections.get(s.character) if s and s.character else None
    if col in chars and char_visible(col.name):
        return col
    return next((c for c in chars if char_visible(c.name)), None) or (col if col in chars else chars[0])


def set_active_character(context, name):
    s = getattr(context.scene, "hjt_shaders", None)
    if s is not None and s.character != name:
        s.character = name
    vl = getattr(context, "view_layer", None)
    lc = layer_collection(name)
    if vl is not None and lc is not None and vl.active_layer_collection != lc:
        vl.active_layer_collection = lc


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
_HEX = re.compile(r"[0-9a-f]{6,8}")
_DROP = {"separatemesh", "model", "avatar", "monster", "npc", "male", "female", "mesh"}


def src_name(o):
    return o.get(SRC_KEY) or o.name


def unclear_name(name):
    return bool(re.match(r"^Armature(\.\d+)?$", name) or name.startswith("SeparateMesh_") or "_Model_" in name
                or re.search(r"\.\d{3,}$", name))


def rename_collection(p, col, new):
    old = col.name
    if not new or new == old or re.sub(r"\.\d+$", "", old) == new:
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


def sub_col(col, kind):
    c = next((c for c in col.children if c.get(SUB_KEY) == kind), None)
    if c is None:
        c = bpy.data.collections.get(col.name + " " + kind) or bpy.data.collections.new(col.name + " " + kind)
        col.children.link(c)
    c[SUB_KEY] = kind
    return c


SUB_ORDER = ("Outlines", "Lights")


def subs_last(col, order=None):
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


def move_to(o, dst):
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


@bpy.app.handlers.persistent
def hjt_shaders_models_moved(*_):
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


@bpy.app.handlers.persistent
def hjt_shaders_save(*_):
    recover_and_keep()


def relink_all():
    from . import gamedata
    return sum(gamedata.relink(p.ID) for p in profiles())


@bpy.app.handlers.persistent
def hjt_shaders_relink(*_):
    relink_all()
    watch_renames()
    recover_and_keep()
    _on_rename()


def _relink_once():
    relink_all()
    watch_renames()
    recover_and_keep()
    _on_rename()
    return None


def _drop_handler():
    for lst, name in ((bpy.app.handlers.load_post, "hjt_shaders_relink"),
                      (bpy.app.handlers.depsgraph_update_post, "hjt_shaders_models_moved"),
                      (bpy.app.handlers.save_pre, "hjt_shaders_save")):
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
    if not bpy.app.timers.is_registered(_relink_once):
        bpy.app.timers.register(_relink_once, first_interval=0.5)


def unregister():
    _drop_handler()
    bpy.msgbus.clear_by_owner(_RENAME_OWNER)
    if bpy.app.timers.is_registered(_follow_later):
        bpy.app.timers.unregister(_follow_later)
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
