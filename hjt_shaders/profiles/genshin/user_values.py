import json
import math
import re

import bpy

BUILT = "gi_built"
CHANGED = "gi_user_changed"
NODE_KEY = "gi_node_key"
BUILDING = "gi_building"
SHADER = "shader"
SETTINGS = ("surface_render_method", "use_backface_culling", "use_backface_culling_shadow", "use_transparency_overlap")


def materials(col):
    out = {}

    def add(m):
        if m is None or m.name in out:
            return
        out[m.name] = m
        for k in ("gi_outline_mat", "gi_nightsoul_mat"):
            add(bpy.data.materials.get(str(m.get(k, ""))))

    for o in list(col.all_objects):
        if o.type != "MESH":
            continue
        for m in [*o.data.materials, *(s.material for s in o.material_slots)]:
            add(m)
        for pair in _load(o.get("gi_extra_passes")) or ():
            add(bpy.data.materials.get(pair[1]))
    return [m for m in out.values() if m.node_tree and m.library is None]


def _load(text):
    try:
        return json.loads(text) if text else None
    except (TypeError, ValueError):
        return None


def _shader_node(tree):
    return next((n for n in tree.nodes if n.type == "GROUP" and n.node_tree and any(s.type == "SHADER" for s in n.outputs)), None)


def _tag(tree):
    shader, count = _shader_node(tree), {}
    for n in tree.nodes:
        if n.type == "FRAME":
            continue
        base = SHADER if n == shader else "%s|%s" % (n.bl_idname, n.label)
        i = count[base] = count.get(base, -1) + 1
        n[NODE_KEY] = base if n == shader else "%s|%d" % (base, i)


def _nodes(tree):
    out = {}
    for n in tree.nodes:
        k = n.get(NODE_KEY)
        if k and k not in out:
            out[k] = n
    return out


def _driven(tree):
    ad = tree.animation_data
    return {re.sub(r"\[\d+\]$", "", d.data_path) for d in ad.drivers} if ad else set()


def _value(sock):
    v = sock.default_value
    if isinstance(v, (bool, int, float, str)):
        return v
    try:
        return [float(x) for x in v]
    except (TypeError, ValueError):
        return None


def _inputs(node, driven):
    named = node.type == "GROUP"
    for i, s in enumerate(node.inputs):
        if s.is_linked or not hasattr(s, "default_value"):
            continue
        if 'nodes["%s"].inputs["%s"].default_value' % (node.name, s.name) in driven or \
                'nodes["%s"].inputs[%d].default_value' % (node.name, i) in driven:
            continue
        yield (s.name if named else str(i)), s


def _read(m):
    driven = _driven(m.node_tree)
    nodes = {}
    for k, n in _nodes(m.node_tree).items():
        vals = {name: _value(s) for name, s in _inputs(n, driven)}
        ent = {"in": {a: v for a, v in vals.items() if v is not None}}
        if n.type == "TEX_IMAGE":
            ent["image"] = n.image.name if n.image else ""
        if ent["in"] or "image" in ent:
            nodes[k] = ent
    return {"nodes": nodes, "settings": {k: getattr(m, k) for k in SETTINGS if hasattr(m, k)
                                         and not (k == "surface_render_method" and m.get("gi_veil_hair"))}}


def _same(a, b, tol=0.0):
    if isinstance(a, str) or isinstance(b, str):
        return a == b
    if isinstance(a, list) or isinstance(b, list):
        n = len(a) if isinstance(a, list) else len(b)
        a = a if isinstance(a, list) else [a] * n
        b = b if isinstance(b, list) else [b] * n
        return all(_same(x, y, tol) for x, y in zip(a, b))
    return math.isclose(float(a), float(b), rel_tol=1e-6, abs_tol=tol)


def _form_values(m, form):
    src, part = m, "shader"
    if m.get("gi_form_values_of"):
        src, part = bpy.data.materials.get(m["gi_form_values_of"]), "outline"
    per = _load(src.get("gi_form_values")) if src else None
    return ((per.get(form) or per.get("1") or {}).get(part) or {}) if per else {}


def _switched_off(m):
    return (_load(m.get("hjt_fx_off")) or {}).get("sw") or {}


def _diff(m, form):
    built = _load(m.get(BUILT))
    if not built:
        return None
    now, formed, off = _read(m), _form_values(m, form), _switched_off(m)
    out = {"nodes": {}, "settings": {k: v for k, v in now["settings"].items() if k in built["settings"] and built["settings"][k] != v}}
    for k, ent in now["nodes"].items():
        was = built["nodes"].get(k)
        if was is None:
            continue
        ch = {}
        for name, v in ent["in"].items():
            if name not in was["in"]:
                continue
            if k == SHADER and v is False and off.get(name):
                v = True
            game, tol = (formed[name], 2e-6) if k == SHADER and name in formed else (was["in"][name], 0.0)
            if not _same(v, game, tol):
                ch[name] = v
        new = {"in": ch} if ch else {}
        if ent.get("image") and "image" in was and ent["image"] != was["image"]:
            new["image"] = ent["image"]
        if new:
            out["nodes"][k] = new
    return out


def collect(col, reset=False):
    form = str(col.get("gi_form", "1"))
    stopped = BUILDING in col
    col[BUILDING] = 1
    n = 0
    for m in materials(col):
        old = None if reset else _load(m.get(CHANGED))
        new = None if reset or stopped else _diff(m, form)
        if old and new:
            for k, ent in new["nodes"].items():
                have = old["nodes"].setdefault(k, {})
                have.setdefault("in", {}).update(ent.get("in", {}))
                if "image" in ent:
                    have["image"] = ent["image"]
            old["settings"].update(new["settings"])
        keep = old or new
        if keep and (keep["nodes"] or keep["settings"]):
            m[CHANGED] = json.dumps(keep)
            n += 1
        elif CHANGED in m:
            del m[CHANGED]
    return n


def _apply(m, changed):
    done = 0
    nodes, driven = _nodes(m.node_tree), _driven(m.node_tree)
    for k, ent in changed["nodes"].items():
        n = nodes.get(k)
        if n is None:
            continue
        socks = dict(_inputs(n, driven)) if ent.get("in") else {}
        for name, v in ent.get("in", {}).items():
            s = socks.get(name)
            if s is None:
                continue
            try:
                s.default_value = v
                done += 1
            except (TypeError, ValueError, AttributeError):
                pass
        img = bpy.data.images.get(ent.get("image", ""))
        if img is not None and n.type == "TEX_IMAGE":
            n.image = img
            done += 1
    for k, v in changed["settings"].items():
        try:
            setattr(m, k, v)
            done += 1
        except (TypeError, ValueError, AttributeError):
            pass
    return done


def finish(col):
    kept = 0
    for m in materials(col):
        _tag(m.node_tree)
        m[BUILT] = json.dumps(_read(m), separators=(",", ":"))
        changed = _load(m.get(CHANGED))
        if changed:
            kept += _apply(m, changed)
        if CHANGED in m:
            del m[CHANGED]
    if BUILDING in col:
        del col[BUILDING]
    return kept
