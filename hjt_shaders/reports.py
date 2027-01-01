import datetime
import importlib
import json
import os
import re

import bpy

from . import core, datacheck, fx_kit, logs, looks


def _val(v):
    if isinstance(v, float):
        return round(v, 4)
    if hasattr(v, "__len__") and not isinstance(v, str):
        return [round(x, 4) if isinstance(x, float) else x for x in v]
    return v


def _json_for(model_dir, mat):
    mats = os.path.join(model_dir or "", "Materials")
    if not os.path.isdir(mats):
        mats = os.path.join(model_dir or "", "materials")
    if not os.path.isdir(mats):
        return None, None, None
    index = {f.lower(): f for f in os.listdir(mats)}
    base = mat.name.split(".")[0]
    for stem in (base, re.sub(r"_\d{7}$", "", base)):
        hit = index.get((stem + ".json").lower())
        if hit:
            try:
                with open(os.path.join(mats, hit), encoding="utf-8-sig") as f:
                    js = json.load(f)
            except (OSError, ValueError):
                return hit, None, None
            sh = (js.get("m_Shader") or {}).get("Name") or js.get("shader") or ""
            return hit, sh, js
    return None, None, None


def _tex_stems(model_dir):
    out = set()
    if not model_dir or not os.path.isdir(model_dir):
        return out
    for dp, dn, fn in os.walk(model_dir):
        for f in fn:
            if f.lower().endswith((".png", ".tga", ".exr", ".jpg", ".dds")):
                out.add(os.path.splitext(f)[0].lower())
    return out


def _stem(path):
    return re.sub(r"\.[A-Za-z0-9]+$", "", (path or "").replace("\\", "/").rsplit("/", 1)[-1])


def _requests(js):
    out = []
    if not isinstance(js, dict):
        return out
    if isinstance(js.get("textures"), list):
        for t in js["textures"]:
            if t.get("slot") and t.get("name") and not t.get("empty", False):
                out.append((t["slot"], t["name"], _stem(t.get("file"))))
        return out
    envs = (js.get("m_SavedProperties") or {}).get("m_TexEnvs")
    if isinstance(envs, dict):
        for slot, ent in envs.items():
            t = (ent or {}).get("m_Texture") or {}
            if t.get("Name") and not t.get("IsNull"):
                out.append((slot, t["Name"], ""))
    return out


def _image_line(img):
    if img is None:
        return "(none)"
    path = bpy.path.abspath(img.filepath) if img.filepath else ""
    if img.packed_file:
        where = "packed"
    elif not path:
        where = "generated"
    elif os.path.isfile(path):
        where = "file ok"
    else:
        where = "FILE MISSING"
    w, h = img.size
    return "%s  %dx%d  %s  %s" % (img.name, w, h, img.colorspace_settings.name, where)


def _group_prefixes():
    return tuple(getattr(p, "GROUP_PREFIX", p.ID.upper() + " ") for p in core.profiles())


def _prefixes():
    return tuple(g.strip().lower() + "_" for g in _group_prefixes()) + ("gs_",)


def _first(idb, pf, key):
    for x in pf:
        v = idb.get(x + key)
        if v:
            return v
    return None


def _shader_node(m):
    gp = _group_prefixes()
    ours = [n for n in (m.node_tree.nodes if m.node_tree else ()) if n.type == "GROUP" and n.node_tree and n.node_tree.name.startswith(gp)]
    return max(ours, key=lambda n: len(n.inputs), default=None)


MAX_NAMES = 8


def _hooks(p):
    if p is None or not os.path.isfile(os.path.join(core.PROFILE_DIR, p.ID, "report.py")):
        return None
    try:
        return importlib.import_module(p.__name__ + ".report")
    except Exception as exc:
        logs.error("Report checks of %s did not load" % p.NAME, exc)
        return None


def _ask(hooks, name, default, *args):
    fn = getattr(hooks, name, None)
    if fn is None:
        return default
    try:
        return fn(*args) or default
    except Exception as exc:
        logs.error("Character report: %s failed" % name, exc)
        return default


def _names(items):
    items = list(items)
    return ", ".join(items[:MAX_NAMES]) + (" and %d more" % (len(items) - MAX_NAMES) if len(items) > MAX_NAMES else "")


def _label(name):
    for g in _group_prefixes():
        if name.startswith(g):
            name = name[len(g):]
    return re.sub(r"\.\d+$", "", name).lower()


def _chains(context):
    out = {}

    def walk(lc, chain):
        chain = chain + [lc]
        out.setdefault(lc.collection, []).append(chain)
        for c in lc.children:
            walk(c, chain)
    walk(context.view_layer.layer_collection, [])
    return out


def _lc_view(lc):
    c = lc.collection
    if lc.exclude:
        return "collection %s is switched off (checkbox)" % c.name
    if lc.hide_viewport:
        return "collection %s is hidden (eye icon)" % c.name
    if c.hide_viewport:
        return "collection %s is off in viewports (monitor icon)" % c.name
    return ""


def _lc_render(lc):
    c = lc.collection
    if lc.exclude:
        return "collection %s is switched off (checkbox)" % c.name
    return "collection %s is off in renders (camera icon)" % c.name if c.hide_render else ""


def _blocked(chains, test):
    first = []
    for chain in chains:
        hit = next((x for x in map(test, chain) if x), "")
        if not hit:
            return ""
        first.append(hit)
    return first[0] if first else "not in this view layer"


def _model_blocks(col, chains):
    own = chains.get(col, [])
    return _blocked(own, _lc_view), _blocked(own, _lc_render)


def _below(o, col, chains):
    out = []
    for c in o.users_collection:
        for chain in chains.get(c, []):
            cut = next((i for i, lc in enumerate(chain) if lc.collection == col), None)
            out.append(chain[cut + 1:] if cut is not None else chain)
    return out


def _hidden(context, o, col, chains):
    view, render = [], []
    if o.name in context.view_layer.objects and o.hide_get():
        view.append("eye icon")
    if o.hide_viewport:
        view.append("viewport switch (monitor icon)")
    if o.hide_render:
        render.append("render switch (camera icon)")
    below = _below(o, col, chains)
    for out, test in ((view, _lc_view), (render, _lc_render)):
        hit = _blocked(below, test)
        if hit:
            out.append(hit)
    return view, render


def _drawn_verts(o, deps):
    if deps is None or not o.visible_get():
        return None
    me = o.evaluated_get(deps).data
    return len(me.vertices) if hasattr(me, "vertices") else None


def _mod_inputs(md):
    out = []
    ins = getattr(getattr(md, "properties", None), "inputs", None)
    if ins is None or md.node_group is None:
        return out
    for it in md.node_group.interface.items_tree:
        if getattr(it, "in_out", "") != "INPUT":
            continue
        sock = getattr(ins, it.identifier, None)
        if not hasattr(sock, "value"):
            continue
        v = sock.value
        if v is None or v == "":
            continue
        out.append("%s=%s" % (it.name, v.name if isinstance(v, bpy.types.ID) else _val(v)))
    return out


def _mod_line(md):
    state = "on" if md.show_viewport and md.show_render else "off" if not md.show_viewport and not md.show_render else \
        "viewport %s, render %s" % tuple("on" if x else "OFF" for x in (md.show_viewport, md.show_render))
    text = "%s [%s] %s" % (md.name, md.type, state)
    if md.type == "NODES":
        ins = _mod_inputs(md)
        text += " | group %s%s" % (md.node_group.name if md.node_group else "NONE", (" | " + "; ".join(ins)) if ins else "")
    elif getattr(md, "object", None) is not None:
        text += " -> %s" % md.object.name
    elif md.type == "ARMATURE":
        text += " -> NOTHING"
    return text


def _broken_drivers(idb):
    ad = idb.animation_data if idb is not None else None
    return ["%s[%d]" % (d.data_path, d.array_index) for d in (ad.drivers if ad else ()) if not d.mute and not (d.is_valid and d.driver.is_valid)]


def _own_values(o, pf):
    out = []
    for k in sorted(o.keys()):
        if not k.startswith(pf + ("hjt_",)) or k.endswith(("_of", "_roles")) or k == core.SRC_KEY:
            continue
        v = o[k]
        if hasattr(v, "to_dict") or isinstance(v, bpy.types.ID):
            continue
        v = _val(v)
        if v in ("", None) or len(str(v)) > 80:
            continue
        out.append("%s=%s" % (k, v))
    return out


def _is_rig(o):
    return o.type == "ARMATURE" and ("rig_id" in o.data.keys() or any(pb.custom_shape for pb in (o.pose.bones if o.pose else ())))


def _helper_kind(o, p):
    if o.type == "LIGHT":
        return "light, energy %s" % _val(o.data.energy)
    if o.type == "ARMATURE":
        return "%s, %d bones" % ("rig" if _is_rig(o) else "armature", len(o.data.bones))
    if o.type == "EMPTY":
        head = getattr(p, "HEAD_PREFIX", "")
        return "head controller" if head and o.name.startswith(head) else "empty"
    return o.type.lower()


def _part(context, o, col, chains, hooks, pf, deps):
    view, render = _hidden(context, o, col, chains)
    r = {"o": o, "view": view, "render": render, "source": "", "why": [], "notes": [], "verts": None}
    src = _first(o, pf, "outline_of") or _first(o, pf, "layer_of")
    if src:
        md = next(iter(o.modifiers), None)
        r["kind"] = "%s of %s" % (_label(md.name) if md else "outline", src)
        r["source"] = src
    else:
        kind, why, notes = _ask(hooks, "report_part", ("", [], []), o, col)
        r["kind"] = kind or (_first(o, pf, "roles") or "").replace(",", ", ") or "part"
        r["why"], r["notes"] = list(why), list(notes)
        if o.get(core.HIDDEN_KEY):
            r["why"].append("the game keeps this part hidden")
        if fx_kit.HID_KEY in o.keys():
            r["why"].append("its effects are switched off in the Effects list")
        if "hjt_rig_was" in o.keys():
            r["why"].append("hidden together with its rig")
    r["verts"] = _drawn_verts(o, deps)
    if r["verts"] == 0 and (src or len(o.data.vertices)):
        on = [md.name for md in o.modifiers if md.show_viewport and md.type == "NODES"]
        r["notes"].append("draws nothing: its modifiers remove every face (%s)" % (_names(on) or "none is on"))
    return r


def _hidden_text(r):
    if not r["view"] and not r["render"]:
        return "shown"
    if r["view"] and r["render"]:
        text = "HIDDEN by " + ", ".join(dict.fromkeys(r["view"] + r["render"]))
    elif r["view"]:
        text = "HIDDEN in the viewport by %s (still in renders)" % ", ".join(r["view"])
    else:
        text = "HIDDEN in renders by %s (still in the viewport)" % ", ".join(r["render"])
    if r["source"]:
        return text
    return text + " | why: %s" % ("; ".join(r["why"]) or "not set by the add-on (by hand or by the importer)")


def _parts(context, col, hooks, pf):
    chains = _chains(context)
    try:
        deps = context.evaluated_depsgraph_get()
    except Exception:
        deps = None
    widgets = core.rig_widgets(col)
    parts, others, wgt = [], [], []
    for o in sorted(col.all_objects, key=lambda o: o.name):
        if o in widgets or o.name.startswith("WGT-"):
            wgt.append(o)
        elif o.type == "MESH":
            parts.append(_part(context, o, col, chains, hooks, pf, deps))
        else:
            others.append((o, _hidden(context, o, col, chains)))
    return parts, others, wgt, _model_blocks(col, chains)


def _summary(ctx):
    context, col, p, add = ctx["context"], ctx["col"], ctx["p"], ctx["add"]
    view, render = ctx["blocks"]
    add("Model shown: %s" % ("yes" if not view and not render else "NO, " + ", ".join(dict.fromkeys(x for x in (view, render) if x))))
    real = [r for r in ctx["parts"] if not r["source"]]
    off = [r["o"].name for r in real if r["view"] or r["render"]]
    add("Parts: %d, hidden %d%s" % (len(real), len(off), (": " + _names(off)) if off else ""))
    empty = [r["o"].name for r in real if r["verts"] == 0]
    if empty:
        add("Parts that draw nothing: %s" % _names(empty))
    for label, value in _ask(ctx["hooks"], "report_state", (), col):
        add("%s: %s" % (label, value))
    look = looks.look_of(col)
    if look:
        add("Look: %s" % look)
    effects = {e[0]: e[1] for e in fx_kit.status_list(p)}
    if effects:
        sid = str(col.get(p.STATUS_KEY, "")) if hasattr(p, "STATUS_KEY") else ""
        root = fx_kit.fx_root(col, p) if sid else None
        strength = getattr(getattr(root, "hjt_fx", None), "status", None)
        add("Status effect: %s%s" % (effects.get(sid, sid) if sid else "none", " (strength %s)" % _val(strength) if strength is not None else ""))
    if hasattr(p, "env_on"):
        add("ENV lights: %s" % ("on" if p.env_on(col) else "off"))
    if hasattr(p, "char_light"):
        lo = p.char_light(col)
        add("Model light: %s" % ("%s, energy %s" % (lo.name, _val(lo.data.energy)) if lo else "NONE"))
        if lo is None:
            ctx["warn"].append("The model has no light of its own: press Rebuild")
    arms = [o for o in col.all_objects if o.type == "ARMATURE"]
    rigs = [o.name for o in arms if _is_rig(o)]
    add("Rig: %s" % (_names(rigs) if rigs else "no"))
    sc = context.scene
    add("Frame: %d (%d to %d)" % (sc.frame_current, sc.frame_start, sc.frame_end))
    acts = ["%s on %s" % (o.animation_data.action.name, o.name) for o in col.all_objects if o.animation_data and o.animation_data.action]
    add("Actions: %s" % (_names(acts) or "none"))


def _missing(ctx):
    col, add, warn = ctx["col"], ctx["add"], ctx["warn"]
    miss = datacheck.scan(col, ctx["data_dirs"])
    if miss is None:
        add("Not checked (model folder not found)")
        return
    if not miss["materials"] and not miss["textures"] and not miss.get("meshes"):
        add("None: every material file and texture the materials ask for is in the export")
        return
    hidden = {r["o"].name for r in ctx["parts"] if r["view"] and r["render"]}
    seen = {m.name.split(".")[0] for m in ctx["visible"]}
    for oname in miss.get("meshes") or ():
        add("Part without material: %s%s" % (oname, "  (hidden part)" if oname in hidden else ""))
        if oname not in hidden:
            warn.append("Missing game data: part %s has no material in the export" % oname)
    for mname in miss["materials"]:
        add("Material file missing: %s%s" % (mname, "" if mname in seen else "  (only on hidden parts)"))
        if mname in seen:
            warn.append("Missing game data: material file %s is not in the export" % mname)
    for tname, users in miss["textures"].items():
        add("Texture missing: %s  (used by %s)" % (tname, ", ".join(users)))
        warn.append("Missing game data: texture %s is not in the export (used by %s)" % (tname, ", ".join(users[:3])))


def _objects(ctx):
    add, warn, pf = ctx["add"], ctx["warn"], ctx["pf"]
    for r in (r for r in ctx["parts"] if not r["source"]):
        o, me = r["o"], r["o"].data
        add("%s  [%s]  %s" % (o.name, r["kind"], _hidden_text(r)))
        src = core.src_name(o)
        add("    verts %d%s  faces %d%s" % (len(me.vertices), "" if r["verts"] is None else " (%d after modifiers)" % r["verts"],
                                            len(me.polygons), " | game name: %s" % src if src != o.name else ""))
        for n in r["notes"]:
            add("    note: %s" % n)
        add("    UV maps: %s | colour attributes: %s" % (
            ", ".join(u.name for u in me.uv_layers) or "NONE", ", ".join("%s(%s)" % (a.name, a.data_type) for a in me.color_attributes) or "-"))
        for md in o.modifiers:
            add("    modifier %s" % _mod_line(md))
        keys = ["%s=%s" % (k.name, _val(k.value)) for k in (me.shape_keys.key_blocks if me.shape_keys else ()) if abs(k.value) > 1e-4 and not k.mute]
        if keys:
            add("    shape keys: %s" % "; ".join(keys))
        vals = _own_values(o, pf)
        if vals:
            add("    object values: %s" % "; ".join(vals))
        if not me.uv_layers and not r["view"]:
            warn.append("%s has no UV map" % o.name)
    made = [r for r in ctx["parts"] if r["source"]]
    if made:
        add("Made by the add-on:")
    for r in made:
        add("    %s  (%s)  %s%s" % (r["o"].name, r["kind"], _hidden_text(r), "" if r["verts"] is None else ", %d verts" % r["verts"]))
        if len(r["o"].modifiers):
            add("        modifier %s" % _mod_line(r["o"].modifiers[0]))
    for o, (view, render) in ctx["others"]:
        parent = "  parent %s%s" % (o.parent.name, (" bone " + o.parent_bone) if o.parent_bone else "") if o.parent else ""
        why = list(dict.fromkeys(view + render))
        add("%s  [%s]%s%s" % (o.name, _helper_kind(o, ctx["p"]), parent, ("  HIDDEN by " + ", ".join(why)) if why else ""))
    if ctx["widgets"]:
        add("Rig control shapes (WGT): %d objects" % len(ctx["widgets"]))
    for o in ctx["col"].all_objects:
        bad = _broken_drivers(o)
        if bad:
            add("%s broken drivers: %s" % (o.name, _names(bad)))
            warn.append("%s has %d broken driver%s" % (o.name, len(bad), "" if len(bad) == 1 else "s"))


def _defaults(tree):
    return {i.identifier: i.default_value for i in tree.interface.items_tree if getattr(i, "in_out", "") == "INPUT" and hasattr(i, "default_value")}


def _same(a, b):
    a, b = _val(a), _val(b)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) < 1e-4
    return a == b


def _values(n):
    every, changed, base = [], [], _defaults(n.node_tree)
    for i in n.inputs:
        if i.is_linked:
            every.append("%s=<linked>" % i.name)
        elif hasattr(i, "default_value"):
            text = "%s=%s" % (i.name, _val(i.default_value))
            every.append(text)
            if i.identifier not in base or not _same(i.default_value, base[i.identifier]):
                changed.append(text)
    return every, changed


def _materials(ctx):
    add, warn, pf, md = ctx["add"], ctx["warn"], ctx["pf"], ctx["model_dir"]
    stems = _tex_stems(md)
    add("Texture files in model folder: %d" % len(stems))
    for d in ctx["data_dirs"]:
        stems |= _tex_stems(d)
    for m, users in ctx["materials"].items():
        add("%s" % m.name)
        add("    used by: %s%s" % (_names(users), "" if m in ctx["visible"] else "  (all hidden)"))
        if m.get("gs_look_of"):
            add("    runtime look of %s (from the game data)" % m["gs_look_of"])
            continue
        jf, sh, js = _json_for(md, m)
        n = _shader_node(m)
        built = _first(m, pf, "shader") or ""
        game = sh or _first(m, pf, "game_shader") or ""
        if game:
            text = game + (" | built as: %s" % built if built and built != game else "")
        else:
            text = "%s (worked out, the file does not name it)" % built if built else "not named in the file"
        add("    game material file: %s | game shader: %s" % (jf or "NOT FOUND", text))
        extra = ["%s: %s" % (k, _first(m, pf, k)) for k in ("role", "feat", "stages") if _first(m, pf, k)]
        add("    shader node: %s | render: %s%s%s" % (n.node_tree.name if n else "NONE", getattr(m, "surface_render_method", "?"),
                                                     " | colour id: %s" % m["zzz_colour_id"] if "zzz_colour_id" in m.keys() else "",
                                                     (" | " + " | ".join(extra)) if extra else ""))
        if not n and m in ctx["visible"]:
            warn.append("%s has no HJT shader node" % m.name)
        if not fx_kit.fx_on(m):
            add("    effects: switched off in the Effects list")
        bad = _broken_drivers(m.node_tree)
        if bad:
            add("    broken drivers: %s" % _names(bad))
            warn.append("%s has %d broken driver%s" % (m.name, len(bad), "" if len(bad) == 1 else "s"))
        for slot, tname, fstem in _requests(js):
            has_file = bool(fstem) and fstem.lower() in stems
            has_name = tname.lower() in stems
            state = "file found" if has_file else "plain texture found" if has_name else "NOT IN MODEL FOLDER"
            add("    asks for [%s]: %s%s  -> %s" % (slot, tname, (" | file " + fstem) if fstem and fstem.lower() != tname.lower() else "", state))
        for t in (x for x in m.node_tree.nodes if x.type == "TEX_IMAGE") if m.node_tree else ():
            line = _image_line(t.image)
            add("    texture [%s]: %s" % (t.label or t.name, line))
            if "MISSING" in line or t.image is None:
                warn.append("%s: texture %s is missing" % (m.name, t.label or t.name))
        if n:
            every, changed = _values(n)
            add("    values that differ from the shader's defaults: " + ("; ".join(changed) or "none"))
            ctx["dump"].append((m.name, every))


def _scene(ctx):
    add, pf, sc, col = ctx["add"], ctx["pf"], ctx["context"].scene, ctx["col"]
    add("Render engine: %s | view transform: %s | film transparent: %s" % (sc.render.engine, sc.view_settings.view_transform, sc.render.film_transparent))
    for k in sorted(sc.keys()):
        if k.startswith(pf):
            add("  %s = %s" % (k, _val(sc[k])))
    mine = set(col.all_objects)
    game = tuple(x.upper() for x in pf)
    other = 0
    for o in sc.objects:
        if o.type != "LIGHT":
            continue
        if o in mine or o.name.startswith(game):
            add("Light %s%s: %s energy %.3f rotation %s%s" % (o.name, " (this model's)" if o in mine else "", o.data.type, o.data.energy,
                                                             _val(tuple(o.rotation_euler)), "" if o.visible_get() else "  (off)"))
        else:
            other += 1
    if other:
        add("Other lights in the scene: %d" % other)
    for g in [n for e in sc.compositor_effects if e.node_group for n in e.node_group.nodes]:
        if g.type == "GROUP" and g.node_tree:
            vals = ["%s=%s" % (i.name, _val(i.default_value)) for i in g.inputs if not i.is_linked and hasattr(i, "default_value")]
            add("Compositor %s: %s" % (g.node_tree.name, "; ".join(vals)))


def _dump(ctx):
    for name, vals in ctx["dump"]:
        ctx["add"](name)
        ctx["add"]("    " + "; ".join(vals))


SECTIONS = (("Summary", _summary), ("Missing game data", _missing), ("Parts", _objects), ("Materials", _materials),
            ("Scene", _scene), ("All shader values", _dump))


def _users(parts):
    mats, visible = {}, set()
    for r in parts:
        if r["source"]:
            continue
        for m in dict.fromkeys(s.material for s in r["o"].material_slots if s.material):
            mats.setdefault(m, []).append(r["o"].name)
            if not r["view"] or not r["render"]:
                visible.add(m)
    return mats, visible


def build(context, col=None):
    s = context.scene.hjt_shaders
    p = (core.get(col.get("gs_game", "")) if col is not None else None) or core.shown(context)[0]
    if col is None:
        col = p.active(context) if p and hasattr(p, "active") else None
    lines, warn = [], []
    pf = _prefixes()
    add = lines.append
    add("HJT_Shaders character report  %s" % datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))
    add(logs.header())
    add("Game profile: %s" % (p.NAME if p else s.game))
    if col is None:
        add("No character selected.")
        return "\n".join(lines), warn
    md = col.get("gs_model_dir", "")
    found = bool(md) and os.path.isdir(md)
    add("Character: %s" % col.name)
    add("Model folder: %s (%s)" % (os.path.basename(md) or "(none)", "found" if found else "MISSING"))
    if md and not found:
        warn.append("The model folder stored for this character does not exist on this PC")
    model = core.find_model(md) if found else None
    add("Model file: %s" % (os.path.basename(model) if model else "(not found)"))
    for k in sorted(col.keys()):
        if k.startswith(pf) and k != "gs_model_dir":
            add("  %s = %s" % (k, _val(col[k])))
    hooks = _hooks(p)
    parts, others, widgets, blocks = _parts(context, col, hooks, pf)
    mats, visible = _users(parts)
    try:
        from . import gamedata
        data_dirs = (gamedata.root(p.ID),) if p else ()
    except Exception:
        data_dirs = ()
    ctx = {"context": context, "col": col, "p": p, "pf": pf, "hooks": hooks, "add": add, "warn": warn, "parts": parts, "others": others,
           "widgets": widgets, "blocks": blocks, "materials": mats, "visible": visible, "model_dir": md, "data_dirs": data_dirs, "dump": []}
    for title, fn in SECTIONS:
        add("")
        add("== %s ==" % title)
        try:
            fn(ctx)
        except Exception as exc:
            add("This part of the report failed: %s: %s" % (type(exc).__name__, exc))
            logs.error("Character report: %s failed" % title, exc)
    warn += [str(x) for x in _ask(hooks, "report_checks", (), col)]
    return "\n".join(lines), warn


def deliver(op, context, name, body, warn):
    text = ("WARNINGS:\n" + "\n".join("  - " + w for w in warn) + "\n\n" if warn else "") + body
    text = logs.scrub(text)
    name = re.sub(r"[^A-Za-z0-9_-]+", "_", name)[:40]
    path = os.path.join(logs.log_dir(), "report_%s_%s.txt" % (name, datetime.datetime.now().strftime("%Y%m%d_%H%M%S")))
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    context.window_manager.clipboard = text
    op.report({"WARNING"} if warn else {"INFO"}, "Report saved and copied to the clipboard%s" % (
        " (%d warning%s)" % (len(warn), "" if len(warn) == 1 else "s") if warn else ""))
    return {"FINISHED"}


class HJT_OT_char_report(bpy.types.Operator):
    bl_idname = "hjt_shaders.char_report"
    bl_label = "Character Report"
    bl_description = ("Write a report of the active character (what each part is and why it is hidden, missing game data, materials, game shaders, "
                      "textures, every shader value, scene and compositor settings) to the logs folder and copy it to the clipboard, "
                      "to share when asking for help. No personal or PC information is included")

    name: bpy.props.StringProperty(options={"SKIP_SAVE"})

    @classmethod
    def description(cls, context, props):
        if props and props.name:
            return ("Write a report of %s (what each part is and why it is hidden, missing game data, materials, game shaders, textures, every shader "
                    "value, scene and compositor settings) to the logs folder and copy it to the clipboard, to share when "
                    "asking for help. No personal or PC information is included" % props.name)
        return cls.bl_description

    def execute(self, context):
        col = bpy.data.collections.get(self.name) if self.name else None
        body, warn = build(context, col)
        name = (col.name if col else context.scene.hjt_shaders.character) or "none"
        return deliver(self, context, name, body, warn)


def register():
    bpy.utils.register_class(HJT_OT_char_report)


def unregister():
    bpy.utils.unregister_class(HJT_OT_char_report)
