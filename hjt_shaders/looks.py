import json
import os
import re

import bpy

from . import core, gamedata, looks_match

KEY = "gs_look"
TAG = "gs_look_of"
SLOTS = "gs_look_slots"
KEEP = "gs_look_keep"
_POOL = {}


def enabled(p):
    return p is not None and bool(getattr(p, "LOOK_DIR", "")) and hasattr(p, "build_look")


def _dir(p):
    d = getattr(p, "LOOK_DIR", "") if p is not None else ""
    return os.path.join(gamedata.root(p.ID), d) if d else ""


def clear_cache(pid=None):
    _POOL.clear()


def pool(p):
    folder = _dir(p)
    if not folder:
        return {}
    hit = _POOL.get(folder)
    if hit is None:
        hit = {}
        if os.path.isdir(folder):
            try:
                with open(os.path.join(folder, "index.json"), encoding="utf-8") as f:
                    idx = json.load(f)
            except (OSError, ValueError):
                idx = {}
            for fn in os.listdir(folder):
                name, ext = os.path.splitext(fn)
                if ext.lower() == ".json" and fn.lower() != "index.json":
                    hit[name] = idx.get(name) or {}
        _POOL[folder] = hit
    return hit


def _objects(col):
    return [o for o in core.part_meshes(col) if not any("outline_of" in k for k in o.keys())]


def _real(m):
    if m is None:
        return None
    tag = m.get(TAG)
    return (bpy.data.materials.get(tag) or m) if tag else m


def _record(o):
    try:
        return json.loads(o.get(SLOTS) or "[]")
    except ValueError:
        return []


def _rows(col):
    for o in _objects(col):
        rec = _record(o)
        for i, s in enumerate(o.material_slots):
            real = _real(s.material)
            if real is None and i < len(rec):
                real = bpy.data.materials.get(rec[i])
            yield o, i, s, real


def _matches(col, p):
    if not enabled(p) or col is None:
        return {}
    bases = sorted({looks_match.base_name(r.name) for _, _, _, r in _rows(col) if r is not None})
    names = p.look_model_names(col) if hasattr(p, "look_model_names") else [col.name]
    return looks_match.match(bases, pool(p), names, getattr(p, "LOOK_MARKER", ""))


def looks_of(col, p):
    lab = getattr(p, "look_label", None) or looks_match.look_label
    return [(lid, lab(lid)) for lid in sorted(_matches(col, p))]


def look_of(col):
    return str(col.get(KEY, "")) if col else ""


def _free_name(pname):
    if bpy.data.materials.get(pname) is None:
        return pname
    i = 1
    while bpy.data.materials.get("%s.%03d" % (pname, i)) is not None:
        i += 1
    return "%s.%03d" % (pname, i)


def _look_mat(p, col, real, pname, out, rebuild):
    m = next((x for x in bpy.data.materials if x.get(TAG) == real.name and looks_match.base_name(x.name) == pname), None)
    if m is not None and not rebuild:
        return m
    name = m.name if m is not None else _free_name(pname)
    res = p.build_look(col, real, os.path.join(_dir(p), pname + ".json"), name)
    if res is None or res.get(TAG) not in (None, real.name):
        out["missing"].append(pname)
        return m
    res[TAG] = real.name
    _capture(res, p, force=True)
    out["built"].append(res.name)
    return res


def _recreate_lost(col):
    made = []
    for o in _objects(col):
        for s in o.material_slots:
            tag = s.material.get(TAG) if s.material is not None else None
            if tag and bpy.data.materials.get(tag) is None:
                bpy.data.materials.new(tag)
                made.append(tag)
    return made


def _put(col, p, look_id, rebuild=False):
    out = {"look": look_id, "swapped": 0, "built": [], "missing": [], "recreated": _recreate_lost(col)}
    rows = _matches(col, p).get(look_id, []) if look_id else []
    pick = {}
    for base, pname in rows:
        pick.setdefault(base, pname)
    made = {}
    recs = {}
    for o, i, s, real in list(_rows(col)):
        rec = recs.setdefault(o.name, [""] * len(o.material_slots))
        if real is None:
            continue
        rec[i] = real.name
        target = real
        pname = pick.get(looks_match.base_name(real.name))
        if pname:
            if real.name not in made:
                made[real.name] = _look_mat(p, col, real, pname, out, rebuild)
            target = made[real.name] or real
        if s.material != target:
            s.material = target
            out["swapped"] += 1
    for o in _objects(col):
        rec = recs.get(o.name, [])
        if any(s.material is not None and s.material.get(TAG) for s in o.material_slots):
            o[SLOTS] = json.dumps(rec)
        elif SLOTS in o.keys():
            del o[SLOTS]
        on = {s.material.name for s in o.material_slots if s.material is not None}
        keep = {n: bpy.data.materials[n] for n in rec if n and n not in on and n in bpy.data.materials}
        if keep:
            o[KEEP] = keep
        elif KEEP in o.keys():
            del o[KEEP]
    _finish(col, p)
    return out


RENDER = "gs_look_render"
GAME = "gs_look_game_"


def _key(sock):
    return "gs_look_" + re.sub(r"\W+", "_", sock.lower()).strip("_")


def holder(col, p):
    from . import fx_kit
    r = fx_kit.fx_root(col, p) if getattr(p, "FX_PREFIX", "") else None
    if r is None and col is not None:
        r = next((o for o in col.all_objects if o.type == "ARMATURE"), None) or next(iter(_objects(col)), None)
    return r


def _look_nodes(col, p):
    socks = [c[0] for c in getattr(p, "LOOK_CONTROLS", ())]
    seen, out = set(), []
    for o in _objects(col):
        for s in o.material_slots:
            m = s.material
            if m is None or not m.get(TAG) or m.name in seen or not m.node_tree:
                continue
            seen.add(m.name)
            groups = [n for n in m.node_tree.nodes if n.type == "GROUP" and n.node_tree]
            n = max(groups, key=lambda x: sum(k in x.inputs for k in socks), default=None)
            if n is not None and any(k in n.inputs for k in socks):
                out.append((m, n))
    return out


def _capture(m, p, force=False):
    for sock, label, mode in getattr(p, "LOOK_CONTROLS", ()):
        for n in m.node_tree.nodes if m.node_tree else ():
            if n.type == "GROUP" and sock in n.inputs and (force or GAME + sock not in m.keys()):
                m[GAME + sock] = float(n.inputs[sock].default_value)
                break


def controls(col, p):
    nodes = _look_nodes(col, p) if col is not None else []
    return [(_key(s), label) for s, label, mode in getattr(p, "LOOK_CONTROLS", ()) if any(s in n.inputs for m, n in nodes)]


def render_of(col):
    return str(col.get(RENDER, "BLENDED")) if col else "BLENDED"


def _finish(col, p):
    nodes = _look_nodes(col, p)
    want = render_of(col)
    for m, n in nodes:
        if m.surface_render_method != want:
            m.surface_render_method = want
    h = holder(col, p)
    if h is None:
        return
    for sock, label, mode in getattr(p, "LOOK_CONTROLS", ()):
        k = _key(sock)
        using = [(m, n) for m, n in nodes if sock in n.inputs]
        for m, n in using:
            _capture(m, p)
        games = [float(m.get(GAME + sock, 0.0)) for m, n in using]
        faded = mode == "mul" and bool(games) and all(g >= 0.99 for g in games)
        state = "faded" if faded else mode
        if using and (k not in h.keys() or h.get(k + "_mode") != state):
            first = k not in h.keys()
            if faded:
                h[k] = 0.0
            elif first or h.get(k + "_mode") == "faded":
                h[k] = 1.0 if mode == "mul" else games[0]
            h[k + "_mode"] = state
            top = 2.0 if state == "mul" else 1.0
            desc = ("%s: this look starts faded out in the game (a cutscene fades it in); 0 shows the body. Can be keyframed" % label
                    if faded else "%s (%s). Can be keyframed" % (label, "1 = game" if mode == "mul" else "0 to 1"))
            h.id_properties_ui(k).update(min=0.0, max=top, soft_min=0.0, soft_max=top, description=desc)
        for m, n in using:
            game = float(m.get(GAME + sock, 0.0))
            path = 'nodes["%s"].inputs[%d].default_value' % (n.name, list(n.inputs).index(n.inputs[sock]))
            t = m.node_tree
            t.driver_remove(path)
            d = t.driver_add(path).driver
            d.type = "SCRIPTED"
            v = d.variables.new()
            v.name = "v"
            v.type = "SINGLE_PROP"
            v.targets[0].id_type = "OBJECT"
            v.targets[0].id = h
            v.targets[0].data_path = '["%s"]' % k
            d.expression = "v * %r" % game if state == "mul" else "v"
    h.update_tag()


def faded_controls(col, p):
    h = holder(col, p) if col is not None else None
    return [k for k, label in controls(col, p) if h is not None and h.get(k + "_mode") == "faded"]


def set_render(col, p, method):
    col[RENDER] = method
    _finish(col, p)


def set_look(col, p, look_id):
    if look_id:
        col[KEY] = look_id
    elif KEY in col.keys():
        del col[KEY]
    out = _put(col, p, look_id)
    if hasattr(p, "after_look"):
        p.after_look(col)
    return out


def restore(col, p):
    if not enabled(p) or col is None:
        return {}
    return _put(col, p, "")


def apply(col, p, rebuild=False):
    if not enabled(p) or col is None:
        return {}
    return _put(col, p, look_of(col), rebuild)


def draw(body, context, p):
    col = p.active(context) if hasattr(p, "active") else None
    items = looks_of(col, p) if col is not None else []
    if not items:
        return
    cur = look_of(col)
    row = body.row(align=True)
    row.scale_y = 1.2
    for lid, label in [("", "Game look")] + items:
        op = row.operator("hjt_shaders.set_look", text=label, depress=cur == lid)
        op.name = col.name
        op.look = lid
    ctl = controls(col, p) if cur else []
    h = holder(col, p) if ctl else None
    if h is not None:
        r = body.row(align=True)
        r.label(text="See-through")
        for method, text in (("BLENDED", "Blended"), ("DITHERED", "Dithered")):
            op = r.operator("hjt_shaders.look_render", text=text, depress=render_of(col) == method)
            op.name = col.name
            op.method = method
        c = body.column()
        c.use_property_split = True
        c.use_property_decorate = True
        for k, label in ctl:
            if k in h.keys():
                c.prop(h, '["%s"]' % k, text=label, slider=True)
        if faded_controls(col, p):
            fh = body.row()
            fh.enabled = False
            fh.label(text="This look starts faded out in the game; raise See-through to fade it", icon="INFO")
    hint = body.row()
    hint.enabled = False
    hint.label(text="The first switch to a look builds it once; after that it is instant", icon="INFO")


class HJT_OT_look_render(bpy.types.Operator):
    bl_idname = "hjt_shaders.look_render"
    bl_label = "See-through Mode"
    bl_description = ("Blended: the see-through parts of the look fade smoothly. "
                      "Dithered: they use a fine noise pattern, which sorts overlapping parts better")
    bl_options = {"UNDO"}
    name: bpy.props.StringProperty()
    method: bpy.props.StringProperty()

    def execute(self, context):
        col = bpy.data.collections.get(self.name)
        p = core.get(col.get("gs_game", "")) if col else None
        if not enabled(p) or self.method not in ("BLENDED", "DITHERED"):
            return {"CANCELLED"}
        set_render(col, p, self.method)
        return {"FINISHED"}


class HJT_OT_set_look(bpy.types.Operator):
    bl_idname = "hjt_shaders.set_look"
    bl_label = "Set Look"
    bl_description = "Show this model with one of the game's runtime looks (for example the cutscene glitch look), or its normal game look"
    bl_options = {"UNDO"}
    name: bpy.props.StringProperty()
    look: bpy.props.StringProperty()

    def execute(self, context):
        col = bpy.data.collections.get(self.name)
        p = core.get(col.get("gs_game", "")) if col else None
        if not enabled(p):
            return {"CANCELLED"}
        info = set_look(col, p, self.look)
        if info["missing"]:
            self.report({"WARNING"}, "Could not build: " + ", ".join(info["missing"]))
        elif info["recreated"]:
            self.report({"WARNING"}, "This model's game materials were lost from the file. Press Rebuild to get them back")
        return {"FINISHED"}


classes = (HJT_OT_set_look, HJT_OT_look_render)


def register():
    for c in classes:
        core.register_fresh(c)


def unregister():
    for c in reversed(classes):
        try:
            bpy.utils.unregister_class(c)
        except RuntimeError:
            pass
    clear_cache()
