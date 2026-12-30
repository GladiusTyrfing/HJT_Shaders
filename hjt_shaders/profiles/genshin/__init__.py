import contextlib
import hashlib
import json
import os
import re

import bpy

from ... import core, datacheck, fx_kit, gamedata, icons, ui_kit
from . import face_cover, gamefiles, model_data, shells, user_values, view_sync

ID = "genshin"
NAME = "Genshin Impact"
DESCRIPTION = "Genshin Character_Base_Uber toon shader (ramp, specular, metal, face SDF, expression flipbook)"
ORDER = 20

HERE = os.path.dirname(__file__)
BUILD = os.path.join(HERE, "build")
SHADER_GROUP = "GI Avatar"
LIGHT_NAME = "GI_Light"
OUTLINE_OF = "gs_outline_of"
GROUP_PREFIX = "GI "
POST = {"compositor": "GI Compositor", "bloom": "GI Bloom", "tonemap": "GI Game Tonemap", "mask": "gi_character"}
BLOCKERS = "GI Shadow Blockers"
SWITCHES = ("Shadow Ramp", "Specular", "Metal", "Emission", "Use Normal Map", "Rim")
LIGHT_DEFAULTS = {"gi_color_tone": 0.8645, "gi_brightness": 1.0, "gi_main_light_ratio": 0.3, "gi_shadow_weight": 0.7068,
               "gi_env_intensity": 0.3, "gi_shadow_floor": 0.2, "gi_shadow_filter": 0.006, "gi_shadow_enable": 1.0,
               "gi_cloud_shadow": 1.0}
SCENE_PROPS = {"gi_ambient": (0.143, 0.143, 0.143), "gi_see_through_strength": 1.0, "gi_outline_scale": 1.0,
               "gi_outline_correction": 1.43, "gi_outline_tan": 0.4142, "gi_outline_ortho": 0.0,
               "gi_outline_ortho_h": 1.0, "gi_outline_on": 1.0, "gi_see_through_ignore_mask": False}
LIGHT_COLOR = (1.0, 1.0, 1.0)
OLD_LIGHT_COLOR = (0.9707, 0.8575, 0.7138)


def find_model(folder):
    return core.find_model(folder)


def detect(folder):
    fbx = find_model(folder)
    if not fbx:
        return False
    mats = os.path.join(os.path.dirname(fbx), "Materials")
    if not os.path.isdir(mats):
        return False
    norm = _lib()["normalize"]
    for f in os.listdir(mats):
        if f.endswith(".json"):
            try:
                with open(os.path.join(mats, f), encoding="utf-8-sig") as fh:
                    js = norm(json.load(fh))
            except (OSError, ValueError):
                continue
            name = (js.get("m_Shader") or {}).get("Name") or ""
            if "miHoYo/" in name and any(k in name for k in ("Character", "Weapon", "Monster", "Slime", "Silme")):
                return True
    return False


def _lib():
    ns = {"__name__": "gi_lib", "read_json": gamefiles.read_json}
    core.run_script(os.path.join(BUILD, "gi_lib.py"), ns)
    return ns


_FAM = {}


def families():
    if not _FAM:
        ns = _lib()
        _FAM["names"] = frozenset(ns["FAMILIES"]) | frozenset(ns["LEGACY_FAMILIES"])
        _FAM["order"] = tuple(ns["FAMILIES"])
        _FAM["legacy"] = ns["LEGACY_GROUP"]
    return _FAM["order"]


def is_shader_tree(tree):
    families()
    return tree is not None and (tree.name in _FAM["names"] or tree.name == _FAM["legacy"] or
                                 any(tree.name.startswith(f + " + ") for f in _FAM["names"]))


def ensure_families(wanted):
    hg = src_hash("build_groups.py", "gi_lib.py")
    todo = []
    for name, stages in wanted:
        g = bpy.data.node_groups.get(name)
        if g is None or g.get("gs_hash") != hg:
            todo.append((name, tuple(stages)))
    if not todo:
        return {}
    if missing_stages() and not fill_stages(hg):
        ensure_shared(migrate=False)
    out = run("build_groups.py", ONLY_FAMILIES=todo)
    for name, stages in todo:
        g = bpy.data.node_groups.get(name)
        if g is not None:
            g["gs_hash"] = hg
            g["gs_stages"] = ",".join(stages)
    own_groups()
    return {n: (out or {}).get(n) for n, s in todo}


def drop_legacy():
    families()
    g = bpy.data.node_groups.get(_FAM["legacy"])
    if g is None or any(m.node_tree and any(n.type == "GROUP" and n.node_tree == g for n in m.node_tree.nodes)
                        for m in bpy.data.materials):
        return False
    bpy.data.node_groups.remove(g)
    return True


def run(script, **extra):
    ns = _lib()
    ns["__name__"] = "genshin"
    if "AGENT" in extra and "KIND" not in extra:
        extra["KIND"] = char_kind(bpy.data.collections.get(extra["AGENT"]))
    ns["DATA"] = gamedata.root(ID)
    ns["model_data"] = model_data
    ns["face_cover"] = face_cover
    ns["sub_col"] = core.sub_col
    ns["spots"] = core.spots
    ns["put_back"] = core.put_back
    ns["place_comp"] = core.place_comp
    ns["shells"] = shells
    ns["view_sync"] = view_sync
    gamedata.relink(ID)
    ns["LIGHT_PROPS"] = LIGHT_DEFAULTS
    ns["SCENE_PROPS"] = SCENE_PROPS
    ns["LIGHT_COLOR"] = LIGHT_COLOR
    ns["OLD_LIGHT_COLOR"] = OLD_LIGHT_COLOR
    ns.update(extra)
    return core.run_script(os.path.join(BUILD, script), ns)


def characters():
    return [c for c in bpy.data.collections if c.get("gs_game") == ID]


KINDS = (("character", "Characters", "OUTLINER_OB_ARMATURE"), ("ugc", "UGC", "COMMUNITY"), ("npc", "NPCs", "USER"),
         ("monster", "Monsters", "MONKEY"),
         ("weapon", "Weapons", "MOD_SCREW"), ("other", "Other", "QUESTION"))
KIND_ICON_DIR = os.path.join(HERE, "icons")
KIND_PREFIX = (("equip_", "weapon"), ("monequip_", "weapon"), ("npc_", "npc"), ("monster_", "monster"), ("avatar_", "character"))
_kind_cache = {}


def _base(o):
    return core.src_name(o).split(".")[0]


def _tidy_skip(o):
    return bool(o.name.startswith("GI_") or any(k.startswith(("gi_", "gs_")) and k.endswith("_of") for k in o.keys()))


def _parts(col):
    return [o for o in (col.all_objects if col else ()) if o.type == "MESH" and not o.get(OUTLINE_OF)]


def sync_outline_vis(col):
    n = 0
    for h, src in shells.pairs(_parts(col)):
        for a in ("hide_viewport", "hide_render"):
            if getattr(h, a) != getattr(src, a):
                setattr(h, a, getattr(src, a))
                n += 1
    return n


def _model_names(col):
    d = col.get("gs_model_dir", "")
    key = (col.name, d)
    if key not in _kind_cache:
        names = [os.path.basename(d)]
        if os.path.isdir(d):
            names += [os.path.splitext(f)[0] for f in os.listdir(d) if f.lower().endswith(".fbx")]
        _kind_cache[key] = names
    return [col.name] + _kind_cache[key]


def char_kind(col):
    if not col:
        return "other"
    k = col.get("gs_kind")
    if k:
        return k
    mats = {s.material for o in col.all_objects for s in getattr(o, "material_slots", ()) if s.material}
    if any("Skin Tone" in str(m.get("gi_feat", "")).split(",") or m.name.lower().startswith("beyd_avatar_") for m in mats):
        return "ugc"
    for n in _model_names(col):
        low = n.lower()
        for pre, kind in KIND_PREFIX:
            if low.startswith(pre):
                return kind
    if any(o.type == "MESH" and _base(o) in ("Face", "Face_Eye") for o in col.all_objects):
        return "character"
    return "other"


def char_ctx(col):
    return {"AGENT": col.name, "MODEL_DIR": col.get("gs_model_dir", ""), "STATUS": col.get(STATUS_KEY, "")}


STATUS_KEY = "gi_status"
STATUS_EFFECTS = (("none", "None", "BLANK1", "No status effect"),
                  ("frozen", "Frozen", "FREEZE", "Covered in ice, as when frozen by Cryo + Hydro (Effect_Forzen)"),
                  ("petrified", "Petrified", "MESH_ICOSPHERE",
                   "Turned to dark stone with glowing gold cracks, as when petrified by Geo (Effect_Petrifaction)"),
                  ("death", "Death", "GHOST_ENABLED",
                   "Fades away with a glowing blue edge, as when a character falls (Effect_Avatar_Death). Strength = how far"),
                  ("dissolve", "Weapon Dissolve", "SHADERFX",
                   "Dissolves up the model with a golden glow, like a weapon being summoned or put away (WeaponsDissolve). "
                   "Strength = how far"))
STATUS_START = {"death": 0.627061, "dissolve": 0.5}
STATUS_STRENGTH = {"death": "Fade (0 alive, 1 gone)", "dissolve": "Dissolve (0 whole, 1 gone)"}
STATUS_DIRECTION = {"dissolve": True}


STATUS_CONTROLS = {"frozen": (("status_tint", "Ice tint"), ("status_glow", "Edge glow"), ("status_glow_color", "Glow colour"),
                              ("status_shine", "Reflection"), ("status_size", "Pattern size"), ("status_depth", "Ice depth")),
                   "petrified": (("status_tint", "Stone tint"), ("status_glow", "Crack glow"), ("status_glow_color", "Glow colour"),
                                 ("status_size", "Pattern size"), ("status_depth", "Rock detail")),
                   "death": (("status_glow", "Edge glow"), ("status_glow_color", "Edge colour")),
                   "dissolve": (("status_glow", "Edge glow"), ("status_glow_color", "Glow colour"), ("status_size", "Pattern size"))}


def status_of(col):
    return str(col.get(STATUS_KEY, "")) if col else ""


def set_status(col, sid):
    sid = "" if sid == "none" else sid
    if col is None or sid == status_of(col):
        return {}
    col[STATUS_KEY] = sid
    info = build_character(col)
    fx_kit.wire_fx(col)
    root = fx_kit.fx_root(col, core.get(ID))
    if root is not None and hasattr(root, "hjt_fx"):
        root.hjt_fx.status = STATUS_START.get(sid, 1.0)
    return info


def import_model(fbx, agent, then=None):
    return core.import_model(fbx, agent, "gi_agent", then)


def src_hash(*names):
    h = hashlib.sha1()
    for n in names:
        with open(os.path.join(BUILD, n), "rb") as f:
            h.update(f.read())
    return h.hexdigest()[:16]


def _ours(n):
    return n.type == "GROUP" and n.node_tree is not None and n.node_tree.name.startswith(GROUP_PREFIX)


def _group_links():
    keep = []
    for m in bpy.data.materials:
        t = m.node_tree
        for l in (t.links if t else ()):
            if _ours(l.from_node) or _ours(l.to_node):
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
            if _ours(n):
                vals = {}
                for s in n.inputs:
                    if s.is_linked or not hasattr(s, "default_value"):
                        continue
                    v = s.default_value
                    vals[s.name] = tuple(v) if hasattr(v, "__len__") and not isinstance(v, str) else v
                keep[(m.name, n.name)] = vals
    return keep


def _new_socket_defaults(n, known):
    defaults = {i.name: i.default_value for i in n.node_tree.interface.items_tree
                if getattr(i, "in_out", "") == "INPUT" and hasattr(i, "default_value")}
    for s in n.inputs:
        if s.name in known or s.is_linked or s.name not in defaults or not hasattr(s, "default_value"):
            continue
        try:
            s.default_value = defaults[s.name]
        except (TypeError, ValueError, AttributeError):
            pass


def _restore_values(keep):
    n_set = 0
    for (mn, nn), vals in keep.items():
        m = bpy.data.materials.get(mn)
        n = m.node_tree.nodes.get(nn) if m and m.node_tree else None
        if not n:
            continue
        if n.type == "GROUP" and n.node_tree:
            _new_socket_defaults(n, vals)
        for k, v in vals.items():
            s = n.inputs.get(k)
            if s is None or s.is_linked or not hasattr(s, "default_value"):
                continue
            cur = s.default_value
            if (tuple(cur) if hasattr(cur, "__len__") and not isinstance(cur, str) else cur) == v:
                continue
            try:
                s.default_value = v
                n_set += 1
            except (TypeError, ValueError, AttributeError):
                pass
    return n_set


HEAD_PREFIX = "GI_Head_"


def tidy_heads():
    moved, removed = [], []
    for o in [o for o in bpy.data.objects if o.type == "EMPTY" and o.name.startswith(HEAD_PREFIX)]:
        col = bpy.data.collections.get(o.name[len(HEAD_PREFIX):])
        if col is None or (o.parent is None and not any(x.type == "ARMATURE" for x in col.all_objects)):
            removed.append(o.name)
            bpy.data.objects.remove(o)
            continue
        if o.name not in col.all_objects and (not o.users_collection or any(
                c != col and c.get("gs_game") and o.name in c.all_objects for c in bpy.data.collections)):
            for c in list(o.users_collection):
                c.objects.unlink(o)
            col.objects.link(o)
            o["gi_agent"] = col.name
            moved.append(o.name)
    return {"moved": moved, "removed": removed}


def legacy_characters():
    families()
    g = bpy.data.node_groups.get(_FAM["legacy"])
    if g is None:
        return []
    return [c for c in characters() if any(m and m.node_tree and any(n.type == "GROUP" and n.node_tree == g for n in m.node_tree.nodes)
                                           for o in c.all_objects if o.type == "MESH" for m in o.data.materials)]


LIB_FILE = "gi_groups.blend"
LIB_META = "gi_groups.json"


def _lib_paths():
    root = gamedata.root(ID) or ""
    return os.path.join(root, "shared", LIB_FILE), os.path.join(root, "shared", LIB_META)


def _append_ready(hg):
    lib_p, meta_p = _lib_paths()
    try:
        with open(meta_p, encoding="utf-8") as fh:
            return os.path.isfile(lib_p) and json.load(fh).get("hash") == hg
    except (OSError, ValueError):
        return False


def _load_groups(path, want):
    libs = set(bpy.data.libraries)
    had = {g for g in bpy.data.node_groups if g.library is not None}
    with bpy.data.libraries.load(path, link=True) as (src, dst):
        dst.node_groups = [str(n) for n in src.node_groups if n in want]
    order, seen = [], set()
    for root in [g for g in dst.node_groups if g is not None]:
        stack = [(root, False)]
        while stack:
            g, done = stack.pop()
            if done:
                order.append(g)
            elif g not in seen:
                seen.add(g)
                stack.append((g, True))
                stack += [(n.node_tree, False) for n in g.nodes if getattr(n, "node_tree", None) is not None]
    out = {}
    for g in order:
        c = out[g] = g.copy()
        if "gs_keep" in c.keys():
            del c["gs_keep"]
        for n in c.nodes:
            sub = out.get(getattr(n, "node_tree", None))
            if sub is not None:
                n.node_tree = sub
    named = {g.name: c for g, c in out.items()}
    bpy.data.batch_remove([g for g in bpy.data.node_groups if g.library is not None and g not in had])
    bpy.data.batch_remove([lib for lib in bpy.data.libraries if lib not in libs and not lib.users_id])
    return named


def _append_groups(hg):
    lib_p, meta_p = _lib_paths()
    if not (os.path.isfile(lib_p) and os.path.isfile(meta_p)):
        return None
    try:
        with open(meta_p, encoding="utf-8") as fh:
            meta = json.load(fh)
    except (OSError, ValueError):
        return None
    if meta.get("hash") != hg or not meta.get("groups"):
        return None
    want = list(meta["groups"])
    loaded = _load_groups(lib_p, want)
    olds = {n: bpy.data.node_groups.get(n) for n in loaded}
    olds = {n: o for n, o in olds.items() if o is not None and o != loaded[n]}
    gone = set(olds.values())
    users = bpy.data.user_map(subset=gone) if gone else {}
    for n, o in olds.items():
        if any(u not in gone for u in users[o]):
            o.user_remap(loaded[n])
    if gone:
        bpy.data.batch_remove(gone)
    for n, g in loaded.items():
        g.name = n
        g.use_fake_user = False
    return {n: len(bpy.data.node_groups[n].nodes) for n in loaded}


def _plain_group(g, seen=None):
    seen = set() if seen is None else seen
    if g.name in seen:
        return True
    seen.add(g.name)
    if g.library is not None:
        return False
    for n in g.nodes:
        for attr in ("image", "object", "scene", "material", "collection", "texture"):
            if getattr(n, attr, None) is not None:
                return False
        for s in n.inputs:
            if s.bl_idname in ("NodeSocketObject", "NodeSocketImage", "NodeSocketCollection", "NodeSocketMaterial") and \
                    getattr(s, "default_value", None) is not None:
                return False
        sub = getattr(n, "node_tree", None)
        if sub is not None and not _plain_group(sub, seen):
            return False
    return True


def write_group_library():
    hg = src_hash("build_groups.py", "gi_lib.py")
    fam = [bpy.data.node_groups.get(n) for n in families()]
    if not all(fam) or any(g.get("gs_hash") != hg for g in fam):
        return {"skipped": "shared groups are not built from the current code"}
    names = sorted(n for n in fam[0].get("gs_groups", "").split(",") if n in bpy.data.node_groups and not re.search(r"\.\d{3}$", n)
                   and _plain_group(bpy.data.node_groups[n]))
    lib_p, meta_p = _lib_paths()
    os.makedirs(os.path.dirname(lib_p), exist_ok=True)
    bpy.data.libraries.write(lib_p, {bpy.data.node_groups[n] for n in names}, fake_user=True, compress=True)
    with open(meta_p, "w", encoding="utf-8") as fh:
        json.dump({"hash": hg, "groups": names}, fh, indent=1)
    return {"written": len(names), "file": os.path.basename(lib_p)}


OBSOLETE_GROUPS = ("GI Light Weight",)


HOLDER = "GI Stages"
HOLDER_KEY = "gi_stages"
STAGE_NAMES = "gs_stage_names"


def _holder_scene():
    return next((s for s in bpy.data.scenes if s.library is None and HOLDER_KEY in s.keys() and s[HOLDER_KEY] is not None), None)


def _shader_families():
    return [g for g in bpy.data.node_groups if g.library is None and g.get("gs_fam_src")]


def own_groups(full=False):
    for n in OBSOLETE_GROUPS:
        g = bpy.data.node_groups.get(n)
        if g is not None and g.users <= int(g.use_fake_user):
            bpy.data.node_groups.remove(g)
    fams = _shader_families()
    stages = [g for g in bpy.data.node_groups if g.library is None and g.get("gs_builder")]
    bases = [g for g in (bpy.data.node_groups.get(n) for n in families()) if g is not None and g.library is None]
    kept = [g for g in stages if not re.search(r"\.\d{3}$", g.name)]
    names = {g.name for g in kept}
    if not full:
        for g in bases:
            names |= set(g.get(STAGE_NAMES, "").split(",")) - {""}
    names = ",".join(sorted(names))
    holder = bpy.data.node_groups.get(HOLDER) or bpy.data.node_groups.new(HOLDER, "ShaderNodeTree")
    holder["gs_keep"] = {g.name: g for g in kept + bases}
    sc = _holder_scene() or bpy.context.scene
    if sc.get(HOLDER_KEY) != holder:
        sc[HOLDER_KEY] = holder
    for g in stages + fams + [holder]:
        g.use_fake_user = False
    for g in fams:
        base = bpy.data.node_groups.get(g.name.split(" + ")[0])
        if base is not None and base != g:
            g["gs_keep"] = {base.name: base}
        elif "gs_keep" in g.keys():
            del g["gs_keep"]
    for g in bases:
        g[STAGE_NAMES] = names
    return {"stages": len(stages), "families": len(fams)}


def missing_stages():
    out = set()
    for g in (bpy.data.node_groups.get(n) for n in families()):
        if g is not None:
            out |= {n for n in g.get(STAGE_NAMES, "").split(",") if n and n not in bpy.data.node_groups}
    return sorted(out)


def fill_stages(hg):
    missing = missing_stages()
    if not missing:
        return True
    bases = [g for g in (bpy.data.node_groups.get(n) for n in families()) if g is not None]
    if not _append_ready(hg) or any(g.get("gs_hash") != hg for g in bases):
        return False
    had = {g.name: g for g in bpy.data.node_groups if g.library is None}
    loaded = _load_groups(_lib_paths()[0], missing)
    twice = {n: g for n, g in loaded.items() if n in had}
    for n, g in twice.items():
        g.user_remap(had[n])
    bpy.data.batch_remove(twice.values())
    for n, g in loaded.items():
        if n not in twice:
            g.name = n
            g.use_fake_user = False
    own_groups()
    return not missing_stages()


def _old_keeps():
    return any(len(g.get("gs_keep", {})) > 1 for g in _shader_families())


def tidy_stage_holder():
    sc = _holder_scene()
    if sc is not None and not characters() and not any(_ours(n) for m in bpy.data.materials if m.node_tree for n in m.node_tree.nodes):
        holder = sc[HOLDER_KEY]
        del sc[HOLDER_KEY]
        if holder.users == 0:
            bpy.data.node_groups.remove(holder)
    elif _old_keeps():
        own_groups()


def refresh_families():
    wanted = [(g.name, tuple(s for s in g["gs_stages"].split(",") if s)) for g in bpy.data.node_groups
              if g.library is None and g.name.startswith(GROUP_PREFIX) and g.get("gs_stages") and g.users > int(g.use_fake_user)]
    return ensure_families(wanted)


def ensure_shared(force=False, migrate=True, full=False):
    out = {"heads": tidy_heads()}
    hg = src_hash("build_groups.py", "gi_lib.py")
    gs = [g for g in (bpy.data.node_groups.get(n) for n in families()) if g is not None]
    current = bool(gs) and all(g.get("gs_hash") == hg for g in gs)
    if not force and current:
        if _holder_scene() is None or _old_keeps() or not all(g.get(STAGE_NAMES) for g in gs):
            out["owned"] = own_groups()
        current = fill_stages(hg)
    if force or not current:
        keep = _group_values()
        links = _group_links()
        try:
            out["groups"] = (None if force else _append_groups(hg)) or run("build_groups.py", FULL_REBUILD=full)
            names = ",".join(sorted(n for n in out["groups"] if not re.search(r"\.\d{3}$", n))) if isinstance(out["groups"], dict) else ""
            for n in families():
                bpy.data.node_groups[n]["gs_hash"] = hg
                bpy.data.node_groups[n]["gs_groups"] = names
            out["owned"] = own_groups(full=True)
            if "blender_scripts" in os.path.abspath(__file__).split(os.sep) and not _append_ready(hg):
                out["library"] = write_group_library()
            out["refreshed"] = len(refresh_families())
        finally:
            out["kept_links"] = _restore_links(links)
            out["kept_values"] = _restore_values(keep)
    out["light"] = run("setup_light.py")
    out["rim"] = run("build_rim.py")
    if migrate:
        out["migrated"] = {c.name: build_character(c) for c in legacy_characters()}
    return out


def _main_tex(col, m):
    p = os.path.join(col.get("gs_model_dir", ""), "Materials", m.name.split(".")[0] + ".json")
    if not os.path.isfile(p):
        return None
    tx = (_lib()["normalize"](gamefiles.read_json(p, {})).get("m_SavedProperties") or {}).get("m_TexEnvs") or {}
    t = (tx.get("_MainTex") or {}).get("m_Texture") or {}
    return None if t.get("IsNull", True) else t.get("Name")


def outfits(col):
    meshes = _parts(col)
    cloths = sorted([o for o in meshes if re.fullmatch(r"Cloth\d+", _base(o))], key=lambda o: o.name)
    if len(cloths) < 2:
        return []
    core_names = ("Body", "Bang", "Hair", "Face", "Face_Eye", "Brow", "Pupil", "EyeStar", "EffectMesh")
    core = [o for o in meshes if _base(o) in core_names]
    core_tex = set().union(*[{_main_tex(col, m) for m in o.data.materials if m} for o in core]) if core else set()
    texs = [({_main_tex(col, m) for m in o.data.materials if m} - {None}) - core_tex for o in cloths]
    groups = [[o] for o in cloths]
    for o in meshes:
        if o in cloths or o in core:
            continue
        ts = {_main_tex(col, m) for m in o.data.materials if m} - {None}
        if not ts:
            continue
        for i, t in enumerate(texs):
            others = set().union(*[x for j, x in enumerate(texs) if j != i])
            if ts <= (t - others):
                groups[i].append(o)
                break
    return groups


PROP_PREFIX = "SkillObj_"


def prop_parts(col):
    return [o for o in _parts(col) if o.get("gi_prop") or (o.get("gi_extra") and _base(o).startswith(PROP_PREFIX))]


def prop_label(o):
    words = [w for w in _base(o)[len(PROP_PREFIX):].split("_") if w]
    if len(words) > 1:
        words = words[1:]
    if len(words) > 1 and words[-1].lower() == "model":
        words.pop()
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", " ".join(words)) or o.name


def prop_rows(col):
    return [(o.name, prop_label(o), not o.hide_viewport) for o in sorted(prop_parts(col), key=lambda o: o.name)]


def show_props(col):
    for o in prop_parts(col):
        if o.get("gi_prop_on"):
            o.hide_viewport = False
            o.hide_render = False


def set_props(col, names, on):
    objs = [o for o in prop_parts(col) if o.name in names]
    for o in objs:
        o["gi_prop"] = 1
        o["gi_extra"] = not on
        if on:
            o["gi_prop_on"] = 1
            o["gi_import_hidden"] = False
        elif "gi_prop_on" in o.keys():
            del o["gi_prop_on"]
        o.hide_viewport = not on
        o.hide_render = not on
        if on and o.name in bpy.context.view_layer.objects:
            o.hide_set(False)
    ctx = char_ctx(col)
    if on and any(not o.get("gi_prop_ready") for o in objs) and os.path.isdir(ctx["MODEL_DIR"]):
        with _layer_open(col):
            _build_shells(col, ctx)
            if has_fx(col):
                fx_kit.wire_fx(col)
            subs_last(col)
    sync_outline_vis(col)
    return [o.name for o in objs]


def stored_outfits(col):
    try:
        names = json.loads(col.get("gi_outfit_groups", "[]"))
    except ValueError:
        names = []
    return [[bpy.data.objects[n] for n in g if n in bpy.data.objects] for g in names]


def set_outfit(col, index, recompute=False):
    if recompute or "gi_outfit_groups" not in col:
        col["gi_outfit_groups"] = json.dumps([[o.name for o in g] for g in outfits(col)])
    groups = stored_outfits(col)
    if not groups:
        return None
    index = max(0, min(index, len(groups) - 1))
    col["gi_outfit"] = index
    for i, g in enumerate(groups):
        for o in g:
            off = i != index or bool(o.get("gi_import_hidden"))
            o.hide_viewport = off
            o.hide_render = off
    show_props(col)
    sync_outline_vis(col)
    return [[o.name for o in g] for g in groups]


FORMS = (("1", "Normal"), ("2", "Skill"))


def form_pairs(col):
    meshes = {_base(o): o for o in _parts(col)}
    return [(meshes[k[:-4]], o) for k, o in sorted(meshes.items()) if k.endswith("_Eff") and k[:-4] in meshes]


_forms_cache = {}


def char_forms(col):
    if col is None:
        return None
    key = (col.name, col.get("gs_model_dir", ""))
    if key not in _forms_cache:
        _forms_cache[key] = model_data.model_data(gamedata.root(ID), key[1], "forms.json", col, _model_names(col)) or None
    return _forms_cache[key]


def forms_list(col):
    data = char_forms(col)
    if data:
        return tuple((k, v.get("label", k)) for k, v in data.get("forms", {}).items())
    return FORMS


def set_data_form(col, form, data):
    forms = data.get("forms", {})
    form = form if form in forms else next(iter(forms), "1")
    col["gi_form"] = form
    f = forms.get(form, {})
    hide = set(data.get("always_hidden", ())) | set(f.get("hide", ()))
    managed = set(data.get("always_hidden", ())).union(*[set(v.get("hide", ())) for v in forms.values()])
    cloak = set(f.get("hide_cloak", ()))
    shown, hidden = [], []
    for o in _parts(col):
        base = _base(o)
        if base not in managed and base not in cloak:
            base = model_data.part_name(base, [col.name] + data.get("names", []))
        if base in managed:
            off = base in hide
            o.hide_viewport = off
            o.hide_render = off
            (hidden if off else shown).append(o.name)
        o["gi_hide_cloak"] = base in cloak
        mod = o.modifiers.get("GI Hide Cloak")
        g = mod.node_group if mod else None
        if g:
            sid = next((i.identifier for i in g.interface.items_tree if getattr(i, "in_out", "") == "INPUT" and i.name == "Hide"), None)
            if sid:
                getattr(mod.properties.inputs, sid).value = base in cloak
                o.update_tag()
    show_props(col)
    sync_outline_vis(col)
    return {"form": form, "shown": shown, "hidden": hidden, "hide_cloak": sorted(cloak),
            "values": apply_form_values(col, form)}


def form_extras(col):
    def own(o):
        return [m for m in o.data.materials if m and not m.get("gi_outline_of") and not m.get("gi_nightsoul_of")]
    return [o for o in col.all_objects if o.type == "MESH" and o.get("gi_import_hidden") and not o.get("gi_extra")
            and own(o) and all(m.get("gi_role") == "effect_shader" for m in own(o))]


def _set_input(node, name, v):
    s = node.inputs.get(name)
    if s is None or s.is_linked or not hasattr(s, "default_value"):
        return 0
    cur = s.default_value
    try:
        if hasattr(cur, "__len__") and not isinstance(cur, str):
            old = list(cur)
            new = list(v) if isinstance(v, (list, tuple)) else [float(v)] * len(old)
            new = [float(x) for x in (new + old[len(new):])[:len(old)]]
            if all(abs(a - b) < 1e-6 for a, b in zip(old, new)):
                return 0
            s.default_value = new
        elif s.type == "BOOLEAN":
            if bool(cur) == bool(v):
                return 0
            s.default_value = bool(v)
        elif s.type == "INT":
            if int(cur) == int(round(float(v))):
                return 0
            s.default_value = int(round(float(v)))
        else:
            if abs(float(cur) - float(v)) < 1e-6:
                return 0
            s.default_value = float(v)
    except (TypeError, ValueError):
        return 0
    return 1


def apply_form_values(col, form):
    outlines = {}
    for x in bpy.data.materials:
        if x.get("gi_form_values_of") and x.node_tree:
            outlines.setdefault(x["gi_form_values_of"], []).append(x)
    seen, n = set(), 0
    for o in core.part_meshes(col):
        for m in o.data.materials:
            if not m or m.name in seen or not m.get("gi_form_values"):
                continue
            seen.add(m.name)
            try:
                per = json.loads(m["gi_form_values"])
            except ValueError:
                continue
            vals = per.get(str(form)) or per.get("1") or {}
            sv = vals.get("shader") or {}
            groups = [x for x in (m.node_tree.nodes if m.node_tree else ()) if x.type == "GROUP" and x.node_tree]
            g = max(groups, key=lambda x: sum(k in x.inputs for k in sv), default=None)
            if g is not None and any(k in g.inputs for k in sv):
                n += sum(_set_input(g, k, v) for k, v in sv.items())
            for om in outlines.get(m.name, ()):
                og = next((x for x in om.node_tree.nodes if x.type == "GROUP" and x.node_tree and "Outline Width" in x.inputs), None)
                if og is not None:
                    n += sum(_set_input(og, k, v) for k, v in (vals.get("outline") or {}).items())
    return n


def set_form(col, form):
    data = char_forms(col)
    if data:
        return set_data_form(col, form, data)
    pairs = form_pairs(col)
    extras = form_extras(col)
    if not pairs and not extras:
        return None
    form = form if form in dict(FORMS) else "1"
    col["gi_form"] = form
    skill = form == "2"
    for base, eff in pairs:
        mats = [s.material for s in eff.material_slots if s.material]
        swap = skill and not (mats and all(not fx_kit.fx_on(m) for m in mats))
        for o, off in ((base, swap), (eff, not swap)):
            off = off or bool(o.get("gi_import_hidden")) or bool(o.get("gi_extra"))
            o.hide_viewport = off
            o.hide_render = off
    covered = {o.get("gi_overlays", "") for o in extras} - {""}
    for o in extras:
        o.hide_viewport = not skill
        o.hide_render = not skill
    for name in covered:
        o = col.all_objects.get(name)
        if o is not None and not o.get("gi_import_hidden") and not o.get("gi_extra"):
            o.hide_viewport = skill
            o.hide_render = skill
    show_props(col)
    sync_outline_vis(col)
    return {"form": form, "swaps": [[a.name, b.name] for a, b in pairs], "extras": [o.name for o in extras],
            "replaced": sorted(covered), "values": apply_form_values(col, form)}


def fx_changed(col):
    if form_pairs(col) or form_extras(col):
        set_form(col, str(col.get("gi_form", "1")))
    sync_outline_vis(col)


def _layer_coll(col):
    def walk(lc):
        yield lc
        for c in lc.children:
            yield from walk(c)
    return next((lc for lc in walk(bpy.context.view_layer.layer_collection) if lc.collection == col), None)


_STEM_SKIP = {"avatar": 3, "equip": 2, "monequip": 2, "monster": 1}


def model_name(stem):
    base = re.sub(r"\.\d+$", "", stem)
    t = base.split("_")
    if t and t[0].lower() == "npc":
        t = t[1:]
    n = _STEM_SKIP.get(t[0].lower(), 0) if t else 0
    if not n or len(t) <= n:
        return base
    keep = [w for w in t[n:] if w and not w.isdigit() and w.lower() != "model"]
    return "_".join(keep) or base


@contextlib.contextmanager
def _layer_open(col):
    lc = _layer_coll(col)
    hidden = lc is not None and lc.exclude
    if hidden:
        lc.exclude = False
    for s in (lc.children if lc is not None else ()):
        if s.exclude and s.collection.get(core.SUB_KEY):
            s.exclude = False
    bpy.context.view_layer.update()
    try:
        yield
    finally:
        if hidden:
            lc.exclude = True


def build_character(col, force=False):
    core.rename_collection(core.get(ID), col, model_name(col.get(core.SRC_KEY) or col.name))
    md = col.get("gs_model_dir", "")
    fbx = find_model(md) if md and os.path.isdir(md) else None
    stem = os.path.splitext(os.path.basename(fbx))[0] if fbx else ""
    if stem and stem != col.name and model_name(stem) == re.sub(r"\.\d+$", "", col.name):
        col[core.SRC_KEY] = stem
    ctx = char_ctx(col)
    if not ctx["MODEL_DIR"] or not os.path.isdir(ctx["MODEL_DIR"]):
        return {"skipped": "no model folder stored, apply it once from its folder"}
    if not os.path.isdir(os.path.join(ctx["MODEL_DIR"], "Materials")) and any(o.get("gi_roles") for o in _parts(col)):
        return {"skipped": "the model's Materials folder is missing, so its current shaders were kept"}
    with _layer_open(col):
        return _build_character(col, ctx, force)


SUB_ORDER = ("Outlines", "Nightsoul", "Lights")


def subs_last(col):
    return core.subs_last(col, SUB_ORDER)


def _build_shells(col, ctx):
    out = {"outline": run("build_outline.py", **ctx)}
    out["back_faces"] = run("build_backfaces.py", **ctx)
    out["extra_passes"] = run("build_extra_pass.py", **ctx)
    out["depth_offset"] = run("build_depth_offset.py", **ctx)
    out["vertex_noise"] = run("build_vertex_noise.py", **ctx)
    out["vat_softbody"] = run("build_vat_softbody.py", **ctx)
    out["shell_fur"] = run("build_shell_fur.py", **ctx)
    out["hair_mask"] = run("build_hair_mask.py", **ctx)
    for o in prop_parts(col):
        o["gi_prop_ready"] = 0 if o.get("gi_extra") else 1
    return out


def _exp_curves(o):
    ad = o.animation_data
    act = ad.action if ad else None
    if not act:
        return []
    out = [fc for lay in getattr(act, "layers", ()) for strip in lay.strips for bag in getattr(strip, "channelbags", ()) for fc in bag.fcurves]
    out += list(getattr(act, "fcurves", ()) or ())
    return [fc for fc in out if fc.data_path.strip('["]') in EXP_PROPS]


@contextlib.contextmanager
def _expression_off(col):
    o = exp_face(col)[0]
    v = int(o.get("gi_exp", 0)) if o else 0
    if not v:
        yield
        return
    name = o.name
    curves = [fc.data_path for fc in _exp_curves(o) if not fc.mute]
    for fc in _exp_curves(o):
        fc.mute = True
    o["gi_exp"] = 0
    o.update_tag()
    try:
        yield
    finally:
        o = bpy.data.objects.get(name)
        if o is not None:
            o["gi_exp"] = v
            o.update_tag()
            for fc in _exp_curves(o):
                fc.mute = fc.data_path not in curves
        bpy.context.view_layer.update()


def _form_switches(col):
    out, form = [], str(col.get("gi_form", "1"))
    for m, n in _shader_nodes(col):
        try:
            per = json.loads(m.get("gi_form_values") or "{}")
        except ValueError:
            continue
        for k in ((per.get(form) or per.get("1") or {}).get("shader") or {}):
            s = n.inputs.get(k)
            if s is not None and s.type == "BOOLEAN" and not s.is_linked:
                out.append((s, s.default_value))
    return out


def _build_character(col, ctx, force=False):
    with _expression_off(col):
        return _build_parts(col, ctx, force)


def _build_parts(col, ctx, force):
    core.mark_arranged(col)
    gamefiles.start()
    user_values.collect(col, reset=force)
    renamed = core.tidy_names(col, _tidy_skip, every=True)
    out = {"renamed": len(renamed)}
    out["materials"] = len(run("build_materials.py", ENSURE_FAMILIES=ensure_families, **ctx))
    fbx = find_model(ctx["MODEL_DIR"])
    if fbx:
        out["eye_cover"] = run("eye_cover.py", FBX=fbx, **ctx)
    out["head"] = run("setup_head.py", **ctx)
    out["see_through"] = run("see_through.py", **ctx)
    out["gel_spine"] = run("build_gel_spine.py", **ctx)
    out["outfits"] = set_outfit(col, col.get("gi_outfit", 0), recompute=True)
    out["hide_cloak"] = run("build_hide_cloak.py", **ctx)
    out["form"] = set_form(col, str(col.get("gi_form", "1")))
    fo, fm = exp_face(col)
    if fo:
        wire_expression(fo)
        out["expression"] = fo.name
    out.update(_build_shells(col, ctx))
    out["layout"] = run("layout_materials.py", **ctx)
    out["kept_values"] = user_values.finish(col)
    out["env_lights"] = sync_env_lights()
    switches = _form_switches(col)
    out["fx_states"] = fx_kit.restore_states(core.get(ID), col)
    for s, v in switches:
        if s.default_value != v:
            s.default_value = v
    out["fx"] = fx_kit.wire_fx(col) if has_fx(col) or not fx_kit.live_missing(fx_kit.fx_root(col), fx_kit.profile_of(col)) else 0
    out["legacy_removed"] = drop_legacy()
    out["missing"] = datacheck.store(col, (gamedata.root(ID),), skip_obj=lambda o: str(o.get("gi_import_hidden")) == "True")
    out["sub_order"] = subs_last(col)
    if gamefiles.BAD:
        out["bad_files"] = gamefiles.bad_names()
    return out


FX_PREFIX = "gi_fx_"
OUTLINE_SCALE = "gi_outline_scale"
FX_LAYER_UI = (
    ("Weapon glow (emission ADD)", lambda n: "Weapon Emission" in n.inputs and n.inputs["Weapon Emission"].default_value,
     ("Emission ADD Color", "Emission ADD Scale", "Emission ADD Warp Soft", "Emission ADD Warp Scale",
      "Emission ADD Warp Offset", "Emission ADD Speed")),
    ("Weapon pattern / dissolve", lambda n: "Weapon Effects" in n.inputs and n.inputs["Weapon Effects"].default_value,
     ("Weapon Pattern Color", "Weapon Pattern Scale", "Weapon Pattern Offset", "Pattern Speed", "Weapon Dissolve Value")),
    ("Skill emission (fresnel)", lambda n: "Skill Emission" in n.inputs and n.inputs["Skill Emission"].default_value,
     ("Skill Emission Color", "Skill Emission Power", "Skill Emission Scaler")),
    ("Music (disc spin, equalizer)", lambda n: "Weapon Music" in n.inputs and n.inputs["Weapon Music"].default_value,
     ("Music Color", "Music Intensity", "Music Speed", "Music Height", "Rotation Center", "Rotation Speed")),
)
FX_KINDS = {"Emission ADD Color": "color", "Emission ADD Warp Scale": "vec", "Emission ADD Warp Offset": "vec",
            "Emission ADD Speed": "vec", "Weapon Pattern Color": "color", "Weapon Pattern Scale": "vec",
            "Weapon Pattern Offset": "vec", "Skill Emission Color": "color", "Music Color": "color",
            "Rotation Center": "vec"}


def fx_stage_kind(s):
    return FX_KINDS.get(s)


def fx_node(m):
    if not m or not m.node_tree:
        return None
    gs = [n for n in m.node_tree.nodes if n.type == "GROUP" and n.node_tree is not None]
    return next((n for n in gs if is_shader_tree(n.node_tree)), None) or \
        next((n for n in gs if fx_kit.LAYER_KEY in n.node_tree), None)


def fx_materials(col):
    out, seen = [], set()
    me = core.get(ID)
    for o in col.all_objects if col else ():
        if o.type != "MESH":
            continue
        for m in o.data.materials:
            if not m or m.name in seen:
                continue
            seen.add(m.name)
            n = fx_node(m)
            if n and fx_kit.active_layers(me, n):
                out.append((m, n))
    return out


def has_fx(col):
    if not col:
        return False
    me = core.get(ID)
    for o in list(col.all_objects):
        if o.type != "MESH":
            continue
        for m in o.data.materials:
            if m and (m.get(fx_kit.OFF_KEY) or fx_kit.active_layers(me, fx_node(m))):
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
    if name in names:
        try:
            core.set_active_character(bpy.context, name)
        except Exception:
            pass


def _is_other_model(name, stem):
    col = bpy.data.collections.get(name)
    if col is None or not len(col.all_objects):
        return False
    if not col.get("gs_game"):
        return True
    was = col.get("gs_model_file")
    if not was:
        d = col.get("gs_model_dir", "")
        fbx = find_model(d) if d and os.path.isdir(d) else None
        was = os.path.splitext(os.path.basename(fbx))[0] if fbx else stem
    return was != stem


def apply(context, folder, then=None):
    fbx = find_model(folder)
    if not fbx:
        raise RuntimeError("no model (.fbx, .uemodel, .obj) in " + folder)
    stem = os.path.splitext(os.path.basename(fbx))[0]
    agent = stem if bpy.data.collections.get(stem) or _is_other_model(model_name(stem), stem) else model_name(stem)

    def finish(col, imported):
        col["gs_game"] = ID
        col["gs_model_file"] = stem
        col["gs_model_dir"] = os.path.dirname(fbx)
        show(col.name)
        info = {"imported": imported, "shared": ensure_shared()}
        info.update(build_character(col))
        show(col.name)
        return col.name, info

    show(agent)
    if then is not None:
        col, imported = import_model(fbx, agent, then=lambda c: then(*finish(c, "hjt_fbx_plus")))
        if imported == "pending":
            return agent, {"pending": "Importing with HJT FBX+"}
    else:
        col, imported = import_model(fbx, agent)
    return finish(col, imported)


def rebuild(context, hard=False):
    out = {"shared": ensure_shared(force=hard, migrate=False)}
    out.update(core.build_each(characters(), lambda c: build_character(c, force=hard)))
    return out


def _shader_nodes(col):
    seen = set()
    for o in (col.all_objects if col else ()):
        if o.type != "MESH":
            continue
        for m in o.data.materials:
            if not m or not m.node_tree or m.name in seen:
                continue
            seen.add(m.name)
            for n in m.node_tree.nodes:
                if n.type == "GROUP" and is_shader_tree(n.node_tree):
                    yield m, n


FEATURES = ("See Through", "Hair Shadow", "Eye Uber", "Alpha Blend")
FX_FEATURES = ("Nightsoul",)
FEATURE_GROUP_OF = {"Use Normal Map": "Surface", "Eye Uber": "Surface", "Alpha Blend": "Surface", "Nightsoul": "Glow"}
FX_MODIFIERS = (
    ("GI VAT Soft Body", "gi_vat_softbody", "Soft hair motion",
     ("Speed", "VAT Scale", "Auto Playback", "Current Frame", "Interframe Blend")),
    ("GI Vertex Noise", "gi_vtx_noise", "Vertex noise", ("Tiling", "Speed", "Scale", "Offset", "Vertex Weight")),
    ("GI Shell Fur", "gi_shell_fur", "Fur layers",
     ("Layers", "Max Length", "Gravity", "Wind Strength", "Wind Speed", "Clump Strength")),
)


def _visible(col):
    def walk(lc):
        yield lc
        for c in lc.children:
            yield from walk(c)
    lc = next((l for l in walk(bpy.context.view_layer.layer_collection) if l.collection == col), None)
    return bool(lc) and not lc.exclude


def _active(context):
    return core.active_character(context, characters())


def _uses(m, feature):
    return feature in m.get("gi_feat", "").split(",")


def env_on(col):
    return bool(col and col.get("gi_env_on", 0))


def env_lights(context):
    col = _active(context)
    if not col:
        return None
    return "hjt_shaders.gi_env_lights", col.name, env_on(col)


CHAR_LIGHT = "GI_Light_"
RIG_CHILD_KEY = "hjt_rig_child"
SUN_DIR = ("cos(rz)*sin(ry)*cos(rx)+sin(rz)*sin(rx)", "sin(rz)*sin(ry)*cos(rx)-cos(rz)*sin(rx)", "cos(ry)*cos(rx)")


def char_light_name(col):
    return col.name + "_Light"


def char_light_names(name):
    return name + "_Light", CHAR_LIGHT + name


def light_named(name):
    for nm in char_light_names(name):
        lo = bpy.data.objects.get(nm)
        if lo is not None and lo.type == "LIGHT":
            return lo
    return None


def own_lights(col):
    lid = int(col.get("gi_light_id", 0))
    if not lid:
        return []
    return sorted((o for o in col.all_objects if o.type == "LIGHT" and int(o.get("gi_light_id", 0)) == lid),
                  key=lambda o: o.name, reverse=True)


def char_light(col):
    lo = light_named(col.name)
    if lo is None:
        lo = next(iter(own_lights(col)), None)
    return lo


def _free_light_name(col, lo=None):
    names = char_light_names(col.name)
    for nm in names:
        o = bpy.data.objects.get(nm)
        if o is None or o == lo:
            return nm
    return names[-1]


def _light_copy_name(col, name):
    return re.fullmatch(re.escape(char_light_name(col)) + r"\.\d{3,}", name) is not None


def _same_light(a, b, color=None):
    near = all(abs(x - y) < 1e-4 for ra, rb in zip(a.matrix_world, b.matrix_world) for x, y in zip(ra, rb))
    return near and abs(a.data.energy - b.data.energy) < 1e-4 and all(abs(x - y) < 1e-4 for x, y in zip(a.data.color, color or b.data.color))


def _drop_light_copies(col, lo, main):
    holder = bpy.data.objects.get(char_light_name(col))
    if holder is None or holder.type == "LIGHT":
        return
    for o in own_lights(col):
        if o == lo or not _light_copy_name(col, o.name) or o.children or o.animation_data or o.data.animation_data:
            continue
        if _same_light(o, lo) or _same_light(o, main) or _same_light(o, main, OLD_LIGHT_COLOR):
            if RIG_CHILD_KEY in o.keys() and RIG_CHILD_KEY not in lo.keys():
                lo[RIG_CHILD_KEY] = o[RIG_CHILD_KEY]
            data = o.data
            bpy.data.objects.remove(o)
            if data.users == 0:
                bpy.data.lights.remove(data)


def light_object(context=None):
    col = _active(context or bpy.context)
    if col:
        lo = char_light(col)
        if lo:
            return lo
    return bpy.data.objects.get(LIGHT_NAME)


def game_lights():
    main = bpy.data.objects.get(LIGHT_NAME)
    out = [main] if main is not None and main.type == "LIGHT" else []
    return out + [o for c in characters() for o in [char_light(c)] if o is not None and o.type == "LIGHT"]


def _light_id(col):
    if not col.get("gi_light_id"):
        used = {int(c.get("gi_light_id", 0)) for c in characters()}
        col["gi_light_id"] = next(i for i in range(1, 10000) if i not in used)
    return int(col["gi_light_id"])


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


def _light_dir_drivers(o, lo):
    o["gi_light_dir"] = (0.0, 0.0, 1.0)
    for i, expr in enumerate(SUN_DIR):
        o.driver_remove('["gi_light_dir"]', i)
        d = o.driver_add('["gi_light_dir"]', i).driver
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
    lo = char_light(col)
    if lo:
        _drop_light_copies(col, lo, main)
        want = _free_light_name(col, lo)
        if lo.name != want and (lo.name == CHAR_LIGHT + col.name or _light_copy_name(col, lo.name)):
            lo.name = want
            if lo.data.users == 1:
                lo.data.name = lo.name
    if not lo:
        arm = next((o for o in col.all_objects if o.type == "ARMATURE"), None)
        lo = bpy.data.objects.new(_free_light_name(col), main.data.copy())
        lo.data.name = lo.name
        col.objects.link(lo)
        if arm:
            lo.parent = arm
            lo.matrix_parent_inverse = arm.matrix_world.inverted()
        lo.rotation_mode = main.rotation_mode
        lo.matrix_world = main.matrix_world.copy()
    for src, dst in ((main, lo), (main.data, lo.data)):
        for k in src.keys():
            if k.startswith("gi_") and k != "gi_template" and k not in dst.keys():
                dst[k] = src[k]
                try:
                    dst.id_properties_ui(k).update_from(src.id_properties_ui(k))
                except TypeError:
                    pass
    if "gi_template" in lo.keys():
        del lo["gi_template"]
    if lo.light_linking.blocker_collection != main.light_linking.blocker_collection:
        lo.light_linking.blocker_collection = main.light_linking.blocker_collection
    for a in ("angle", "use_shadow_jitter"):
        if hasattr(main.data, a) and getattr(lo.data, a) != getattr(main.data, a):
            setattr(lo.data, a, getattr(main.data, a))
    return lo


def _template_off(main):
    if main is None:
        return
    main["gi_template"] = 1
    main.hide_viewport = True
    main.hide_render = True


def link_blockers():
    blk = bpy.data.collections.get(BLOCKERS) or bpy.data.collections.new(BLOCKERS)
    models = [c for c in bpy.data.collections if c.get("gs_game") and c.library is None]
    for c in list(blk.children):
        if c not in models:
            blk.children.unlink(c)
    for c in models:
        if c.name not in blk.children:
            blk.children.link(c)
    for ch in blk.collection_children:
        ch.light_linking.link_state = "EXCLUDE"
    for lo in game_lights() + [o for c in characters() for o in own_lights(c)]:
        if lo.light_linking.blocker_collection != blk:
            lo.light_linking.blocker_collection = blk
    return blk


def sync_env_lights():
    main = bpy.data.objects.get(LIGHT_NAME)
    out = {}
    for col in characters():
        if "gi_env_off" in col.keys():
            del col["gi_env_off"]
        if main is None or main.type != "LIGHT":
            continue
        lid = _light_id(col)
        lo = _make_char_light(col, main)
        for idb in (lo, lo.data):
            idb["gi_light_id"] = float(lid)
        lo.hide_viewport = False
        lo.hide_render = False
        core.move_to(lo, core.sub_col(col, "Lights"))
        lo.light_linking.receiver_collection = _receivers("GI Light Receivers " + col.name, col)
        for o in list(col.all_objects):
            if o.type != "MESH":
                continue
            o["gi_light_id"] = float(lid)
            if "gi_env_off" in o.keys():
                del o["gi_env_off"]
            _light_dir_drivers(o, lo)
            o.update_tag()
        out[col.name] = lo.name
    if out:
        _template_off(main)
    link_blockers()
    core.exclude_env_lights()
    return out


def models_added():
    for col in characters():
        if col.library is None:
            run("build_hair_mask.py", **char_ctx(col))


def post_light_link(lo):
    sync_env_lights()
    models_added()
    return []


class HJT_OT_gi_env_lights(bpy.types.Operator):
    bl_idname = "hjt_shaders.gi_env_lights"
    bl_label = "ENV Lights"
    bl_description = ("Every model is lit by its own light (<name>_Light, in its collection, parented to its "
                      "armature) and no other light. On: the scene's other lights light this model too, on top of its "
                      "own light. No shader recompile")
    bl_options = {"UNDO"}
    name: bpy.props.StringProperty()
    value: bpy.props.BoolProperty()

    def execute(self, context):
        col = bpy.data.collections.get(self.name)
        if not col:
            return {"CANCELLED"}
        col["gi_env_on"] = 1 if self.value else 0
        info = sync_env_lights()
        self.report({"INFO"}, "ENV lights %s for %s (own light %s)" % ("on" if self.value else "off", col.name,
                                                                      info.get(col.name, "?")))
        return {"FINISHED"}


class HJT_OT_gi_show(bpy.types.Operator):
    bl_idname = "hjt_shaders.gi_show"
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


class HJT_OT_gi_rebuild_char(bpy.types.Operator):
    bl_idname = "hjt_shaders.gi_rebuild_char"
    bl_label = "Rebuild Character"
    bl_description = ("Rebuild this character's materials, head frame, eye cover and see-through from its model folder. "
                      "This resets its material values to the game data; Rebuild All keeps your changes")
    name: bpy.props.StringProperty()

    def execute(self, context):
        core.leave_edit_mode(context)
        core.sync_names()
        col = bpy.data.collections.get(self.name)
        sh = ensure_shared()
        info = sh["migrated"][col.name] if col and col.name in sh.get("migrated", {}) else build_character(col, force=True)
        print("[HJT_Shaders] genshin", self.name, info)
        if "skipped" in info:
            self.report({"WARNING"}, info["skipped"])
        elif info.get("bad_files"):
            self.report({"WARNING"}, "Damaged files were skipped, export them again: " + ", ".join(info["bad_files"]))
        return {"FINISHED"}


class HJT_OT_gi_switch(bpy.types.Operator):
    bl_idname = "hjt_shaders.gi_switch"
    bl_label = "Toggle Shader Feature"
    bl_description = "Turn a shader feature on or off on the active character (special features only on the materials built with them)"
    name: bpy.props.StringProperty()
    switch: bpy.props.StringProperty()
    value: bpy.props.BoolProperty()

    def execute(self, context):
        col = bpy.data.collections.get(self.name)
        if self.switch in FX_FEATURES:
            p = core.get(ID)
            for m, n in _shader_nodes(col):
                if self.switch not in n.inputs or not _uses(m, self.switch):
                    continue
                fx_kit.set_fx(p, m, n, self.value)
                if fx_kit.fx_on(m):
                    n.inputs[self.switch].default_value = self.value
            fx_kit.sync_fx_visibility(col)
            if hasattr(p, "fx_changed"):
                p.fx_changed(col)
            return {"FINISHED"}
        for m, n in _shader_nodes(col):
            if self.switch in FEATURES and not _uses(m, self.switch):
                continue
            if self.switch in n.inputs:
                n.inputs[self.switch].default_value = self.value
        return {"FINISHED"}


class HJT_OT_gi_outfit(bpy.types.Operator):
    bl_idname = "hjt_shaders.gi_outfit"
    bl_label = "Set Outfit"
    bl_description = "Show this outfit (ClothNN mesh and the meshes that only use its textures) and hide the others"
    name: bpy.props.StringProperty()
    index: bpy.props.IntProperty()

    def execute(self, context):
        set_outfit(bpy.data.collections.get(self.name), self.index)
        return {"FINISHED"}


TONE_DIR = ("shared", "skin_tones")
_TONES = {"key": None, "data": None}


def skin_tones():
    path = os.path.join(gamedata.root(ID) or "", *TONE_DIR, "skin_tones.json")
    try:
        k = (path, os.path.getmtime(path))
    except OSError:
        return None
    if _TONES["key"] != k:
        with open(path, encoding="utf-8") as f:
            _TONES["data"] = json.load(f)
        _TONES["key"] = k
    return _TONES["data"]


def tone_icon(name):
    return icons.get_file("gi_tone_" + os.path.splitext(name)[0],
                          os.path.join(gamedata.root(ID) or "", *TONE_DIR, name))


def has_skin_tone(col):
    return any("Skin Tone Face" in n.inputs for m, n in _shader_nodes(col)) if col else False


class HJT_OT_gi_skin_tone(bpy.types.Operator):
    bl_idname = "hjt_shaders.gi_skin_tone"
    bl_label = "Skin Tone"
    bl_options = {"UNDO"}
    name: bpy.props.StringProperty()
    tone: bpy.props.IntProperty()

    @classmethod
    def description(cls, context, properties):
        t = next((t for t in (skin_tones() or {}).get("tones", ()) if t["id"] == properties.tone), None)
        return t["name"] if t else "Set the skin tone"

    def execute(self, context):
        if not bpy.data.collections.get(self.name):
            return {"CANCELLED"}
        info = run("skin_tone.py", AGENT=self.name, TONE=self.tone) or {}
        if info.get("error"):
            self.report({"WARNING"}, info["error"])
            return {"CANCELLED"}
        self.report({"INFO"}, "Skin tone %s" % info.get("tone"))
        return {"FINISHED"}


class HJT_OT_gi_form(bpy.types.Operator):
    bl_idname = "hjt_shaders.gi_form"
    bl_label = "Set Form"
    bl_description = "Switch the character's form (Skill shows the effect meshes the game swaps in during the skill)"
    name: bpy.props.StringProperty()
    form: bpy.props.StringProperty()

    def execute(self, context):
        info = set_form(bpy.data.collections.get(self.name), self.form)
        self.report({"INFO"}, "Form %s" % (info or {}).get("form"))
        return {"FINISHED"}


class HJT_OT_gi_select_light(bpy.types.Operator):
    bl_idname = "hjt_shaders.gi_select_light"
    bl_label = "Select Light"
    bl_description = "Select the active model's own light to rotate it"

    def execute(self, context):
        sun = light_object(context)
        if sun:
            for o in context.selected_objects:
                o.select_set(False)
            sun.select_set(True)
            context.view_layer.objects.active = sun
        return {"FINISHED"}


EXP_SLOTS = (("gi_exp_pick", "gi_exp", "Off"), ("gi_exp_pick_left", "gi_exp_left", "Same as right"),
             ("gi_exp_pick_add", "gi_exp_add", "None"), ("gi_exp_pick_add_left", "gi_exp_add_left", "Same as right"))
_exp = {"prev": None, "items": {}, "rows": {}}


def exp_face(col):
    if not col:
        return None, None
    for o in list(col.all_objects):
        if o.type != "MESH" or _base(o) != "Face_Eye":
            continue
        m = next((m for m in o.data.materials if m and _uses(m, "Expression")), None)
        if m:
            return o, m
    return None, None


def _cells(path, rows):
    key = "%s|%d" % (path, rows)
    if key in _exp["items"]:
        return _exp["items"][key]
    import bpy.utils.previews
    if _exp["prev"] is None:
        _exp["prev"] = bpy.app.driver_namespace.get("_gi_exp_previews") or bpy.utils.previews.new()
        bpy.app.driver_namespace["_gi_exp_previews"] = _exp["prev"]
    img = bpy.data.images.load(path, check_existing=True) if path and os.path.isfile(path) else None
    out = []
    if img and img.size[0] > 0:
        import array
        w, h = img.size
        px = array.array("f", [0.0]) * (w * h * 4)
        img.pixels.foreach_get(px)
        cw, ch = w // rows, h // rows
        s = 64
        for i in range(rows * rows):
            c, r = i % rows, rows - 1 - i // rows
            buf = array.array("f", [0.0]) * (s * s * 4)
            seen = False
            for y in range(s):
                sy = r * ch + y * ch // s
                for x in range(s):
                    sx = c * cw + x * cw // s
                    j = (sy * w + sx) * 4
                    a = px[j + 3]
                    seen = seen or a > 0.05
                    k = (y * s + x) * 4
                    buf[k] = px[j] * a + 1.0 - a
                    buf[k + 1] = px[j + 1] * a + 1.0 - a
                    buf[k + 2] = px[j + 2] * a + 1.0 - a
                    buf[k + 3] = 1.0
            if not seen:
                continue
            name = "%s#%d" % (key, i)
            pv = _exp["prev"].get(name) or _exp["prev"].new(name)
            pv.image_size = (s, s)
            pv.image_pixels_float.foreach_set(buf)
            pv.icon_size = (s, s)
            pv.icon_pixels_float.foreach_set(buf)
            out.append((i, pv.icon_id))
    _exp["items"][key] = out
    return out


def _exp_items(off):
    def items(self, context):
        lst = [("0", off, "", "X", 0)]
        try:
            m = exp_face(_active(context))[1] if context else None
        except (ReferenceError, AttributeError, KeyError):
            m = None
        if m and m.node_tree:
            rows = 8
            n = next((n for _, n in _shader_nodes_mat(m)), None)
            if n and "Exp Atlas Rows" in n.inputs:
                rows = max(1, int(round(n.inputs["Exp Atlas Rows"].default_value)))
            for i, icon in _cells(m.get("gi_exp_atlas", ""), rows):
                lst.append((str(i + 1), "Cell %d" % i, "Atlas cell %d" % i, icon, i + 1))
        _exp["rows"][off] = lst
        return lst
    return items


def _shader_nodes_mat(m):
    for n in m.node_tree.nodes if m.node_tree else ():
        if n.type == "GROUP" and is_shader_tree(n.node_tree):
            yield m, n


EXP_PROPS = ("gi_exp", "gi_exp_left", "gi_exp_add", "gi_exp_add_left", "gi_exp_hide_brow")
HIDE_GROUP = "GI Hide Mesh"


def brows(o):
    cols = [c for c in characters() if o.name in c.all_objects] or o.users_collection
    return [b for c in cols for b in c.all_objects if b.type == "MESH" and not b.get(OUTLINE_OF) and _base(b) == "Brow"]


def _input_key(md, name):
    return next((i.identifier for i in md.node_group.interface.items_tree
                 if getattr(i, "in_out", "") == "INPUT" and i.name == name), None)


def _hide_group():
    g = bpy.data.node_groups.get(HIDE_GROUP)
    if g:
        return g
    g = bpy.data.node_groups.new(HIDE_GROUP, "GeometryNodeTree")
    g.is_modifier = True
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Hide", in_out="INPUT", socket_type="NodeSocketBool")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    fr = g.nodes.new("NodeFrame")
    fr.label = "Hide the whole mesh when Hide is on (driven, so it can be keyframed through the driver's source)"
    gi = g.nodes.new("NodeGroupInput")
    dl = g.nodes.new("GeometryNodeDeleteGeometry")
    go = g.nodes.new("NodeGroupOutput")
    for i, nd in enumerate((gi, dl, go)):
        nd.parent = fr
        nd.location = (i * 240, 0)
    g.links.new(gi.outputs["Geometry"], dl.inputs["Geometry"])
    g.links.new(gi.outputs["Hide"], dl.inputs["Selection"])
    g.links.new(dl.outputs["Geometry"], go.inputs["Geometry"])
    return g


def _drive(target, path, src, expr, names):
    target.driver_remove(path)
    d = target.driver_add(path).driver
    d.type = "SCRIPTED"
    for n in names:
        v = d.variables.new()
        v.name = n
        v.type = "SINGLE_PROP"
        v.targets[0].id_type = "OBJECT"
        v.targets[0].id = src
        v.targets[0].data_path = '["%s"]' % n
    d.expression = expr


def wire_expression(o):
    for k in EXP_PROPS:
        if k not in o:
            o[k] = 1 if k == "gi_exp_hide_brow" else 0
        ui = o.id_properties_ui(k)
        ui.update(min=0, max=64 if k != "gi_exp_hide_brow" else 1, soft_min=0)
    md = o.modifiers.get("GI Eye Cover")
    if md and md.node_group:
        key = _input_key(md, "Expression")
        if key:
            _drive(o, 'modifiers["GI Eye Cover"].properties.inputs.%s.value' % key, o, "gi_exp > 0.5", ["gi_exp"])
    for b in brows(o):
        b.hide_viewport = False
        b.hide_render = False
        bm = b.modifiers.get("GI Hide Brow") or b.modifiers.new("GI Hide Brow", "NODES")
        bm.node_group = _hide_group()
        key = _input_key(bm, "Hide")
        _drive(b, 'modifiers["GI Hide Brow"].properties.inputs.%s.value' % key, o,
               "gi_exp > 0.5 and gi_exp_hide_brow > 0.5", ["gi_exp", "gi_exp_hide_brow"])


def key_expression(o, frame):
    for k in EXP_PROPS:
        o.keyframe_insert('["%s"]' % k, frame=frame, group="Expression")
    ad = o.animation_data
    act = ad.action if ad else None
    if not act:
        return
    curves = []
    for lay in getattr(act, "layers", ()):
        for strip in lay.strips:
            for bag in getattr(strip, "channelbags", ()):
                curves += list(bag.fcurves)
    curves += list(getattr(act, "fcurves", ()) or ())
    for fc in curves:
        if fc.data_path.strip('["]') in EXP_PROPS:
            for kp in fc.keyframe_points:
                kp.interpolation = "CONSTANT"


def set_expression(o, prop, value):
    o[prop] = int(value)
    o.update_tag()
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            if area.type == "VIEW_3D":
                area.tag_redraw()


def _exp_get(prop):
    def get(self):
        try:
            o, m = exp_face(_active(bpy.context))
        except (ReferenceError, AttributeError, KeyError):
            return 0
        v = int(o.get(prop, 0)) if o else 0
        ok = {int(x[4]) for x in _exp["rows"].get(dict((p, f) for w, p, f in EXP_SLOTS)[prop], [])} | {0}
        return v if v in ok else 0
    return get


def _exp_set(prop):
    def set_(self, value):
        o, m = exp_face(_active(bpy.context))
        if o:
            set_expression(o, prop, value)
    return set_


def register_extra():
    view_sync.register_extra()
    for wm_prop, prop, off in EXP_SLOTS:
        setattr(bpy.types.WindowManager, wm_prop, bpy.props.EnumProperty(
            name=off, items=_exp_items(off), get=_exp_get(prop), set=_exp_set(prop)))


def unregister_extra():
    view_sync.unregister_extra()
    for wm_prop, prop, off in EXP_SLOTS:
        if hasattr(bpy.types.WindowManager, wm_prop):
            delattr(bpy.types.WindowManager, wm_prop)
    _exp["prev"] = None
    _exp["items"].clear()


class HJT_OT_gi_exp_clear(bpy.types.Operator):
    bl_idname = "hjt_shaders.gi_exp_clear"
    bl_label = "Clear Expression"
    bl_description = "Turn the flipbook expression off and show the normal 3D eyes again"

    def execute(self, context):
        o, m = exp_face(_active(context))
        if o:
            for wm_prop, prop, off in EXP_SLOTS:
                set_expression(o, prop, 0)
        return {"FINISHED"}


class HJT_OT_gi_outline(bpy.types.Operator):
    bl_idname = "hjt_shaders.gi_outline"
    bl_label = "Toggle Outline"
    bl_description = "Show or hide the outline hull on every Genshin character (modifier toggle, no recompile)"
    value: bpy.props.BoolProperty()

    def execute(self, context):
        context.scene["gi_outline_on"] = 1.0 if self.value else 0.0
        for col in characters():
            for md in shells.outline_mods(_parts(col)):
                md.show_viewport = self.value
                md.show_render = self.value
        return {"FINISHED"}


class HJT_OT_gi_exp_key(bpy.types.Operator):
    bl_idname = "hjt_shaders.gi_exp_key"
    bl_label = "Key Expression"
    bl_description = "Keyframe all expression values on the current frame (constant: cells snap, never blend)"
    remove: bpy.props.BoolProperty()

    def execute(self, context):
        o, m = exp_face(_active(context))
        if not o:
            return {"CANCELLED"}
        f = context.scene.frame_current
        if self.remove:
            for k in EXP_PROPS:
                try:
                    o.keyframe_delete('["%s"]' % k, frame=f)
                except RuntimeError:
                    pass
        else:
            key_expression(o, f)
        return {"FINISHED"}


class HJT_OT_gi_exp_brow(bpy.types.Operator):
    bl_idname = "hjt_shaders.gi_exp_brow"
    bl_label = "Hide Brows"
    bl_description = "Hide the brow mesh while a flipbook expression is on (the game keeps the brows)"
    value: bpy.props.BoolProperty()

    def execute(self, context):
        o, m = exp_face(_active(context))
        if o:
            set_expression(o, "gi_exp_hide_brow", 1 if self.value else 0)
        return {"FINISHED"}


classes = (HJT_OT_gi_env_lights, HJT_OT_gi_show, HJT_OT_gi_rebuild_char, HJT_OT_gi_switch, HJT_OT_gi_outfit, HJT_OT_gi_form,
           HJT_OT_gi_skin_tone, HJT_OT_gi_select_light,
           HJT_OT_gi_exp_clear, HJT_OT_gi_exp_brow, HJT_OT_gi_exp_key, HJT_OT_gi_outline)


def draw(layout, context):
    cs = characters()
    act = _active(context)
    box = layout.box()
    box.label(text="Characters", icon="OUTLINER_COLLECTION")
    if not cs:
        box.label(text="None yet: pick a model folder and Apply")
    for c in cs:
        row = box.row(align=True)
        op = row.operator("hjt_shaders.gi_show", text=c.name, depress=(c == act),
                          icon="HIDE_OFF" if c == act else "HIDE_ON")
        op.name = c.name
        row.operator("hjt_shaders.gi_rebuild_char", text="", icon="FILE_REFRESH").name = c.name
        if not c.get("gs_model_dir"):
            box.label(text="  no model folder stored: Apply its folder once", icon="INFO")
    if not act:
        return
    groups = stored_outfits(act)
    if groups:
        box = layout.box()
        box.label(text="Outfits: " + act.name, icon="MOD_CLOTH")
        row = box.row(align=True)
        cur = act.get("gi_outfit", 0)
        for i, g in enumerate(groups):
            op = row.operator("hjt_shaders.gi_outfit", text=_base(g[0]), depress=(i == cur))
            op.name = act.name
            op.index = i
    nodes = list(_shader_nodes(act))
    if nodes:
        box = layout.box()
        box.label(text="Shader features: " + act.name, icon="NODE_MATERIAL")
        grid = box.grid_flow(columns=2, align=True)
        for sw in SWITCHES + FEATURES:
            use = [(m, n) for m, n in nodes if sw in n.inputs and (sw not in FEATURES or _uses(m, sw))]
            if not use:
                continue
            on = any(n.inputs[sw].default_value for m, n in use)
            op = grid.operator("hjt_shaders.gi_switch", text=sw, depress=on)
            op.name = act.name
            op.switch = sw
            op.value = not on
        mods = shells.outline_mods(_parts(act))
        if mods:
            on = any(md.show_viewport for md in mods)
            row = box.row(align=True)
            op = row.operator("hjt_shaders.gi_outline", text="Outline", depress=on)
            op.value = not on
            if "gi_outline_scale" in context.scene.keys():
                row.prop(context.scene, '["gi_outline_scale"]', text="Width (1 = game)", slider=True)
        st = [(m, n) for m, n in nodes if _uses(m, "See Through")]
        if st:
            box = layout.box()
            box.label(text="See-through fringe", icon="HIDE_OFF")
            if "gi_see_through_strength" in context.scene.keys():
                box.prop(context.scene, '["gi_see_through_strength"]', text="Strength (0 off, 1 game, 2 double)", slider=True)
            _draw_mask_toggle(box, context, st)
            for m, n in st:
                col = box.column(align=True)
                if len(st) > 1:
                    col.label(text=m.name)
                for s, label in (("Hair Transparent Value", "Hair alpha over eyes"),
                                 ("Use Hair Alpha Limitation", "Angle limit (game)")):
                    if s in n.inputs:
                        col.prop(n.inputs[s], "default_value", text=label)
    fo, fm = exp_face(act)
    if fo:
        box = layout.box()
        box.label(text="Expression (flipbook eyes)", icon="MONKEY")
        wm = context.window_manager
        for wm_prop, prop, off in EXP_SLOTS:
            if prop != "gi_exp" and not fo.get("gi_exp", 0):
                continue
            col = box.column(align=True)
            col.label(text={"gi_exp": "Eyes", "gi_exp_left": "Left eye (other cell)",
                            "gi_exp_add": "Addition layer", "gi_exp_add_left": "Addition left"}[prop])
            col.template_icon_view(wm, wm_prop, show_labels=True, scale=4.0, scale_popup=5.0)
        if fo.get("gi_exp", 0):
            hb = fo.get("gi_exp_hide_brow", 1) > 0
            op = box.operator("hjt_shaders.gi_exp_brow", text="Hide brows", depress=hb,
                              icon="HIDE_ON" if hb else "HIDE_OFF")
            op.value = not hb
            box.operator("hjt_shaders.gi_exp_clear", text="Back to normal eyes", icon="LOOP_BACK")
        row = box.row(align=True)
        row.operator("hjt_shaders.gi_exp_key", text="Key expression", icon="KEY_HLT")
        row.operator("hjt_shaders.gi_exp_key", text="", icon="KEY_DEHLT").remove = True
        col = box.column(align=True)
        col.label(text="Animatable values (cell + 1, 0 = off / same)")
        for k, label in (("gi_exp", "Eyes"), ("gi_exp_left", "Left eye"), ("gi_exp_add", "Addition"),
                         ("gi_exp_add_left", "Addition left"), ("gi_exp_hide_brow", "Hide brows")):
            if k in fo:
                col.prop(fo, '["%s"]' % k, text=label)
    sun = light_object(context)
    if sun:
        box = layout.box()
        row = box.row()
        row.label(text="Light", icon="LIGHT_SUN")
        row.operator("hjt_shaders.gi_select_light", text="", icon="RESTRICT_SELECT_OFF")
        box.prop(sun, "rotation_euler", text="")
        box.prop(sun.data, "color")
        box.prop(sun.data, "energy")
        for k, label in (("gi_color_tone", "Colour Tone (1 warm, 0 cool)"), ("gi_brightness", "Character Brightness"),
                         ("gi_main_light_ratio", "Light Colour Ratio"), ("gi_shadow_weight", "Scene Shadow Weight"),
                         ("gi_shadow_floor", "Scene Shadow Floor"), ("gi_cloud_shadow", "Cloud Shadow"),
                         ("gi_env_intensity", "Ambient Intensity")):
            if k in sun.data.keys():
                box.prop(sun.data, '["%s"]' % k, text=label)
        if "gi_ambient" in context.scene.keys():
            box.prop(context.scene, '["gi_ambient"]', text="Ambient")


SHOW_OP = "hjt_shaders.gi_show"
REBUILD_OP = "hjt_shaders.gi_rebuild_char"
LIGHT_PROPS = (("gi_color_tone", "Color tone (1 warm, 0 cool)", "object"), ("gi_brightness", "Character brightness", "object"),
               ("gi_main_light_ratio", "Light color ratio", "object"), ("gi_env_intensity", "Ambient intensity", "object"),
               ("gi_ambient", "Ambient", "scene"))
LIGHT_GROUPS = (("shadow", "Cast shadow", "SHADING_RENDERED", (
    ("gi_shadow_weight", "Strength", "object"), ("gi_shadow_floor", "Floor (lightest shadow)", "object"),
    ("gi_cloud_shadow", "Cloud shadow", "object"))),)


AREA_FILE = "area_lighting.json"
TONE_BASE = {"In-world": 1.041511, "Menu": 1.0}
BLOOM_BASE = {"In-world": 0.70, "Menu": 0.80}
_AREAS = {}


def _area_data():
    path = os.path.join(gamedata.root(ID), "shared", AREA_FILE)
    try:
        mt = os.path.getmtime(path)
    except OSError:
        return []
    if _AREAS.get("mt") != mt:
        try:
            with open(path, encoding="utf-8") as fh:
                areas = json.load(fh).get("areas") or []
        except (OSError, ValueError):
            areas = []
        _AREAS.update(mt=mt, areas=areas)
    return _AREAS["areas"]


def light_presets():
    return [(a["id"], a["label"], "The game's lighting for %s through the day (sun, character light, ambient, LUT, exposure)" %
             a["label"]) for a in _area_data()]


def _area_sample(area, hour):
    s = area["samples"]
    n = len(s)
    f = (hour % 24.0) / 24.0 * n
    i = int(f) % n
    j = (i + 1) % n
    k = f - int(f)
    out = {}
    for key, a in s[i].items():
        b = s[j].get(key, a)
        out[key] = [x + (y - x) * k for x, y in zip(a, b)] if isinstance(a, list) else a + (b - a) * k
    return out


def _lut_item(base):
    s = re.sub(r"^Stages_", "", base)
    s = re.sub(r"_?LUT$", "", s, flags=re.I)
    return "Scene: " + s.replace("_", " ").strip()


def light_weathers(area_id):
    area = next((a for a in _area_data() if a["id"] == area_id), None)
    if area is None:
        return [], ""
    items = [(w["id"], w["label"], "The game's %s weather for %s" % (w["label"].lower(), area["label"]))
             for w in area.get("weathers") or []]
    return items, area.get("weather") or (items[0][0] if items else "")


OWN_LIGHT_KEY = "gi_own_light"
OWN_KEYS = ("gi_main_light_ratio", "gi_color_tone", "gi_brightness", "gi_env_intensity")


def _post_inputs():
    p = core.get(ID)
    out = []
    tn = ui_kit.post_node(p, "tonemap")
    if tn is not None:
        out += [(tn, k) for k in ("LUT", "Exposure") if k in tn.inputs]
    bn = ui_kit.post_node(p, "bloom")
    if bn is not None and "Threshold" in bn.inputs:
        out.append((bn, "Threshold"))
    return out


def save_light_state(context):
    lights = game_lights()
    if not lights:
        return False
    st = {"lights": {L.name: {"color": list(L.data.color), "energy": L.data.energy,
                              "props": [[i, k, float(idb[k])] for i, idb in enumerate((L, L.data)) for k in OWN_KEYS if k in idb]}
                     for L in lights},
          "post": [[n.name, k, n.inputs[k].default_value if k == "LUT" else float(n.inputs[k].default_value)]
                   for n, k in _post_inputs()]}
    if "gi_ambient" in context.scene:
        st["ambient"] = list(context.scene["gi_ambient"])
    context.scene[OWN_LIGHT_KEY] = json.dumps(st)
    return True


def restore_light_state(context):
    raw = context.scene.get(OWN_LIGHT_KEY)
    if not raw:
        return False
    try:
        st = json.loads(raw)
    except ValueError:
        return False
    for name, ls in st.get("lights", {}).items():
        L = bpy.data.objects.get(name)
        if L is None or L.type != "LIGHT":
            continue
        L.data.color = ls["color"]
        L.data.energy = ls["energy"]
        for i, k, v in ls.get("props", ()):
            (L, L.data)[i][k] = v
    if "ambient" in st:
        context.scene["gi_ambient"] = st["ambient"]
    for n, k in _post_inputs():
        for name, key, v in st.get("post", ()):
            if name == n.name and key == k:
                try:
                    n.inputs[k].default_value = v
                except (TypeError, ValueError):
                    pass
    del context.scene[OWN_LIGHT_KEY]
    if "gi_time_of_day" in context.scene:
        del context.scene["gi_time_of_day"]
    _refresh(context)
    return True


def _refresh(context):
    for L in game_lights():
        L.update_tag()
        L.data.update_tag()
    context.scene.update_tag()
    for area_ui in context.screen.areas if context.screen else ():
        if area_ui.type in ("VIEW_3D", "NODE_EDITOR"):
            area_ui.tag_redraw()


def apply_light_preset(context, area_id, hour, weather=""):
    context.scene["gi_time_of_day"] = float(hour)
    area = next((a for a in _area_data() if a["id"] == area_id), None)
    lights = game_lights()
    if area is None or not lights:
        return False
    v = _area_sample(area, hour)
    w = next((x for x in area.get("weathers") or [] if x["id"] == (weather or area.get("weather"))), None)
    if w and w.get("samples"):
        v.update(_area_sample(w, hour))
    for sun in lights:
        sun.data.color = [min(max(c, 0.0), 1.0) for c in v["sun"]]
        sun.data.energy = max(v["int"], 0.0)
        for key, prop in (("ratio", "gi_main_light_ratio"), ("tone", "gi_color_tone"), ("bright", "gi_brightness"),
                          ("env", "gi_env_intensity")):
            if key in v:
                for idb in (sun, sun.data):
                    idb[prop] = float(v[key])
    k = v.get("ambb", 1.0)
    context.scene["gi_ambient"] = [c * k for c in v["amb"]]
    tn = ui_kit.post_node(core.get(ID), "tonemap")
    if tn is not None:
        if area.get("lut") and "LUT" in tn.inputs:
            try:
                tn.inputs["LUT"].default_value = _lut_item(area["lut"])
            except (TypeError, ValueError):
                pass
        if "Exposure" in tn.inputs:
            base = TONE_BASE.get(str(getattr(tn.inputs.get("Preset"), "default_value", "")), TONE_BASE["In-world"])
            tn.inputs["Exposure"].default_value = max(v["exp"], 0.0) / base
    bn = ui_kit.post_node(core.get(ID), "bloom")
    if bn is not None and "Threshold" in bn.inputs:
        base = BLOOM_BASE.get(str(getattr(bn.inputs.get("Preset"), "default_value", "")), BLOOM_BASE["In-world"])
        bn.inputs["Threshold"].default_value = max(v["thr"], 0.0) / base
    _refresh(context)
    return True


def active(context):
    return _active(context)


def _draw_outfits(body, context):
    act = _active(context)
    row = body.row(align=True)
    cur = act.get("gi_outfit", 0)
    for i, g in enumerate(stored_outfits(act)):
        op = row.operator("hjt_shaders.gi_outfit", text=_base(g[0]), depress=(i == cur))
        op.name = act.name
        op.index = i


def _draw_forms(body, context):
    act = _active(context)
    ui_kit.draw_forms(body, act, forms_list(act), str(act.get("gi_form", "1")), "hjt_shaders.gi_form")


def _draw_skin_tone(body, context):
    act = _active(context)
    data = skin_tones()
    if not data:
        body.label(text="Skin tone data is not downloaded yet", icon="ERROR")
        return
    items = [(t["id"], t["name"], tone_icon(t["icon"])) for t in data["tones"]]
    ui_kit.draw_icon_choices(body, act, items, int(act.get("gi_skin_tone", data.get("default", 0))),
                             "hjt_shaders.gi_skin_tone", "tone")
    if act.get("gi_skin_tone_painted"):
        r = body.row()
        r.enabled = False
        r.label(text="Skin colour is painted into the textures:", icon="INFO")
        r = body.row()
        r.enabled = False
        r.label(text="a new tone only changes shadows and outlines", icon="BLANK1")


def _draw_features(body, context):
    act = _active(context)
    nodes = list(_shader_nodes(act))
    if not nodes:
        body.label(text="No Genshin materials on this character", icon="INFO")
        return
    shown = []
    for sw in SWITCHES + FEATURES:
        use = [(m, n) for m, n in nodes if sw in n.inputs and (sw not in FEATURES or _uses(m, sw))]
        if use:
            shown.append((sw, any(n.inputs[sw].default_value for m, n in use)))
    for sw in FX_FEATURES:
        use = [(m, n) for m, n in nodes if sw in n.inputs and _uses(m, sw)]
        if use:
            shown.append((sw, any(fx_kit.fx_on(m) and n.inputs[sw].default_value for m, n in use)))
    mods = shells.outline_mods(_parts(act))
    cells = ui_kit.feature_cells(body, core.get(ID), [sw for sw, on in shown] + (["Outline"] if mods else []))
    for sw, on in shown:
        op = cells[sw].operator("hjt_shaders.gi_switch", text=sw, depress=on)
        op.name = act.name
        op.switch = sw
        op.value = not on
    if mods:
        on = any(md.show_viewport for md in mods)
        op = cells["Outline"].operator("hjt_shaders.gi_outline", text="Outline", depress=on)
        op.value = not on
        box = body.box()
        box.label(text="Outline")
        ui_kit.draw_outline(box, context, core.get(ID))


def _draw_mask_toggle(layout, context, st):
    key = "gi_see_through_ignore_mask"
    if key not in context.scene.keys():
        return
    if any("Use Hair Alpha Mask" in n.inputs and n.inputs["Use Hair Alpha Mask"].default_value > 0.5 for m, n in st):
        layout.prop(context.scene, '["%s"]' % key, text="See-through on all hair (ignore game mask)")


def _draw_see_through(body, context):
    act = _active(context)
    st = [(m, n) for m, n in _shader_nodes(act) if _uses(m, "See Through")]
    if not st:
        body.label(text="No see-through fringe on this character", icon="INFO")
        return
    if "gi_see_through_strength" in context.scene.keys():
        body.prop(context.scene, '["gi_see_through_strength"]', text="Strength (0 off, 1 game, 2 double)", slider=True)
    _draw_mask_toggle(body, context, st)
    for m, n in st:
        col = body.column(align=True)
        if len(st) > 1:
            col.label(text=m.name)
        for s, label in (("Hair Transparent Value", "Hair alpha over eyes"), ("Use Hair Alpha Limitation", "Angle limit (game)")):
            if s in n.inputs:
                col.prop(n.inputs[s], "default_value", text=label)


def update_opened():
    tidy_stage_holder()
    t = bpy.data.node_groups.get(POST["compositor"])
    n = t.nodes.get("GI Rim Screen") if t is not None and t.library is None else None
    s = n.inputs.get("Transparent Background") if n is not None else None
    if s is None or t.get("gi_own_film"):
        return
    for sc in bpy.data.scenes:
        if sc.library is None and core.comp_tree(sc, t.name) is not None:
            sc.render.film_transparent = bool(s.default_value)
    s.default_value = True
    t["gi_own_film"] = True


def _draw_rim(body, context):
    t = core.comp_tree(context.scene, POST["compositor"])
    n = t.nodes.get("GI Rim Screen") if t is not None else None
    if n is None:
        body.label(text="Rim needs the Genshin compositor: press Rebuild All", icon="INFO")
        return
    if "Threshold" not in n.inputs:
        body.label(text="Rim needs the Genshin compositor: press Rebuild All", icon="INFO")
        return
    col = body.column(align=True)
    col.prop(n.inputs["Strength"], "default_value", text="Strength")
    col.prop(n.inputs["Color"], "default_value", text="Color")
    col = body.column(align=True)
    col.prop(n.inputs["Width"], "default_value", text="Width (cm)")
    col = body.column(align=True)
    col.prop(n.inputs["Threshold"], "default_value", text="Depth gap (m)")
    col.prop(n.inputs["Hardness"], "default_value", text="Edge softness (m)")
    body.label(text="Turn on Rim in Shader features", icon="INFO")


def hair_shadow_face(col):
    if not col:
        return None, None
    meshes = _parts(col)
    order = [o for o in meshes if _base(o) == "Face"] + \
            [o for o in meshes if _base(o) == "Face_Eye"] + \
            [o for o in meshes if "face" in o.get("gi_roles", "").split(",")]
    for o in order:
        for m in o.data.materials:
            if not m or not m.node_tree:
                continue
            n = next((n for n in m.node_tree.nodes if n.type == "GROUP" and is_shader_tree(n.node_tree)
                      and "Face" in n.inputs
                      and n.inputs["Face"].default_value), None)
            if n:
                return o, n
    return None, None


def _draw_hair_shadow(body, context):
    face, fg = hair_shadow_face(_active(context))
    if not fg:
        body.label(text="No face found on this character", icon="INFO")
        return
    col = body.column(align=True)
    if "Hair Shadow" in fg.inputs:
        col.prop(fg.inputs["Hair Shadow"], "default_value", text="On")
    if "gi_hs_xyz" in face.keys():
        for i, label in enumerate(("X (cm)", "Y (cm)", "Z (cm)")):
            col.prop(face, '["gi_hs_xyz"]', index=i, text=label)


def _draw_expression(body, context):
    fo, fm = exp_face(_active(context))
    if not fo:
        body.label(text="No flipbook face on this character", icon="INFO")
        return
    wm = context.window_manager
    for wm_prop, prop, off in EXP_SLOTS:
        if prop != "gi_exp" and not fo.get("gi_exp", 0):
            continue
        col = body.column(align=True)
        col.label(text={"gi_exp": "Eyes", "gi_exp_left": "Left eye (other cell)",
                        "gi_exp_add": "Addition layer", "gi_exp_add_left": "Addition left"}[prop])
        col.template_icon_view(wm, wm_prop, show_labels=True, scale=4.0, scale_popup=5.0)
    if fo.get("gi_exp", 0):
        hb = fo.get("gi_exp_hide_brow", 1) > 0
        op = body.operator("hjt_shaders.gi_exp_brow", text="Hide brows", depress=hb, icon="HIDE_ON" if hb else "HIDE_OFF")
        op.value = not hb
        body.operator("hjt_shaders.gi_exp_clear", text="Back to normal eyes", icon="LOOP_BACK")
    row = body.row(align=True)
    row.operator("hjt_shaders.gi_exp_key", text="Key expression", icon="KEY_HLT")
    row.operator("hjt_shaders.gi_exp_key", text="", icon="KEY_DEHLT").remove = True
    col = body.column(align=True)
    col.label(text="Animatable values (cell + 1, 0 = off / same)")
    for k, label in (("gi_exp", "Eyes"), ("gi_exp_left", "Left eye"), ("gi_exp_add", "Addition"),
                     ("gi_exp_add_left", "Addition left"), ("gi_exp_hide_brow", "Hide brows")):
        if k in fo:
            col.prop(fo, '["%s"]' % k, text=label)


MODEL_NAMES = (HEAD_PREFIX + "{}", "{}_Light", CHAR_LIGHT + "{}", "{}_FakePoint", "GI Light Receivers {}", "GI Eye Region {}",
               "GI Hair Cover {}", "{} Lights", "{} Outlines", "{} Nightsoul")


def ui_sections(context):
    act = _active(context)
    out = ["characters"]
    if act and stored_outfits(act):
        out.append(("outfits", "Outfits", "MOD_CLOTH", False, _draw_outfits))
    if act and (form_pairs(act) or char_forms(act) or form_extras(act)):
        out.append(("forms", "Forms", "MOD_ARMATURE", False, _draw_forms))
    if prop_parts(act):
        out.append("props")
    if has_skin_tone(act):
        out.append(("skin_tone", "Skin Tone", tone_icon("skin_tone.png") or "USER", False, _draw_skin_tone))
    out += [("features", "Shader features", "NODE_MATERIAL", False, _draw_features)]
    if act and char_kind(act) != "weapon":
        out.append("status")
    if has_fx(act):
        out.append("fx_speed")
    if act and exp_face(act)[0]:
        out.append(("expression", "Expression (flipbook eyes)", "MONKEY", False, _draw_expression))
    out += ["light",
            ("rim", "Rim light", "LIGHT_HEMI", True, _draw_rim),
            "emission",
            ("hair_shadow", "Hair shadow on face", "MOD_MASK", True, _draw_hair_shadow),
            ("see_through", "See-through fringe", "HIDE_OFF", True, _draw_see_through),
            "bloom"]
    return out
