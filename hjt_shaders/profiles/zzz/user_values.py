import json
import math
import re

import bpy

BUILT = "zzz_built"
CHANGED = "zzz_user_changed"
NODE_KEY = "zzz_node_key"
SHADER = "shader"
OUR_NODES = ("zzz_hs", "zzz_st")
SETTINGS = ("surface_render_method", "use_backface_culling", "use_backface_culling_shadow", "use_transparency_overlap")


def _load(text):
    try:
        return json.loads(text) if text else None
    except (TypeError, ValueError):
        return None


def materials(col):
    out = {}

    def add(m):
        if m is not None and m.node_tree and m.library is None and "gs_key" in m.keys():
            out[m.name] = m

    for o in col.all_objects:
        if o.type != "MESH":
            continue
        for m in [*o.data.materials, *(s.material for s in o.material_slots)]:
            add(m)
        for k in ("zzz_keep", "gs_look_keep"):
            for m in (o[k].values() if k in o.keys() and hasattr(o[k], "values") else ()):
                add(m)
    for m in bpy.data.materials:
        if m.get("zzz_extra_of") in out:
            add(m)
    return list(out.values())


def _parts(m):
    out = {"own": m}
    for part, link, owner in (("outline", "zzz_outline_mat", "zzz_outline_of"), ("back", "zzz_energy_back", "zzz_energy_back_of")):
        x = bpy.data.materials.get(str(m.get(link, "")))
        if x is not None and x.node_tree and x.get(owner) == m.name:
            out[part] = x
    return out


def _shader_node(tree):
    return next((n for n in tree.nodes if n.type == "GROUP" and n.node_tree and any(s.type == "SHADER" for s in n.outputs)), None)


def _fresh(m):
    n = _shader_node(m.node_tree)
    return n is None or not n.get(NODE_KEY) or BUILT not in m.keys()


def _tag(tree):
    shader, count = _shader_node(tree), {}
    for n in tree.nodes:
        if n.type == "FRAME" or any(n.get(k) for k in OUR_NODES):
            continue
        base = "%s|%s" % (n.bl_idname, n.label)
        count[base] = count.get(base, -1) + 1
        k = SHADER if n == shader else "%s|%d" % (base, count[base])
        if n.get(NODE_KEY) != k:
            n[NODE_KEY] = k


def _nodes(tree):
    out = {}
    for n in tree.nodes:
        k = n.get(NODE_KEY)
        if k:
            out.setdefault(k, n)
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
    out = {}
    for i, s in enumerate(node.inputs):
        if s.is_linked or not hasattr(s, "default_value"):
            continue
        path = 'nodes["%s"].inputs[' % node.name
        if path + '"%s"].default_value' % s.name in driven or path + "%d].default_value" % i in driven:
            continue
        out[s.name if node.type == "GROUP" else str(i)] = s
    return out


def _read(m):
    driven, nodes = _driven(m.node_tree), {}
    for k, n in _nodes(m.node_tree).items():
        vals = {name: _value(s) for name, s in _inputs(n, driven).items()}
        ent = {"in": {a: v for a, v in vals.items() if v is not None}}
        if n.type == "TEX_IMAGE":
            ent["image"] = n.image.name if n.image else ""
        if ent["in"] or "image" in ent:
            nodes[k] = ent
    return {"nodes": nodes, "settings": {k: getattr(m, k) for k in SETTINGS if hasattr(m, k)}}


def _same(a, b):
    if isinstance(a, str) or isinstance(b, str):
        return a == b
    if isinstance(a, list) or isinstance(b, list):
        return isinstance(a, list) and isinstance(b, list) and len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return math.isclose(float(a), float(b), rel_tol=1e-6)


def _switched_off(m):
    return (_load(m.get("hjt_fx_off")) or {}).get("sw") or {}


def _diff(m, off):
    built = _load(m.get(BUILT))
    if not built or _fresh(m):
        return None
    now = _read(m)
    out = {"nodes": {}, "settings": {k: v for k, v in now["settings"].items() if built["settings"].get(k, v) != v}}
    for k, ent in now["nodes"].items():
        was = built["nodes"].get(k)
        if was is None:
            continue
        ch = {}
        for name, v in ent["in"].items():
            if k == SHADER and v is False and off.get(name):
                v = True
            if name in was["in"] and not _same(v, was["in"][name]):
                ch[name] = v
        new = {"in": ch} if ch else {}
        if ent.get("image") and ent["image"] != was.get("image", ent["image"]):
            new["image"] = ent["image"]
        if new:
            out["nodes"][k] = new
    return out if out["nodes"] or out["settings"] else None


def collect(col, reset=False):
    n = 0
    for m in materials(col):
        keep = {} if reset else _load(m.get(CHANGED)) or {}
        off = _switched_off(m)
        for part, x in ({} if reset else _parts(m)).items():
            new = _diff(x, off)
            if new is None:
                continue
            have = keep.setdefault(part, {"nodes": {}, "settings": {}})
            have["settings"].update(new["settings"])
            for k, ent in new["nodes"].items():
                node = have["nodes"].setdefault(k, {})
                node.setdefault("in", {}).update(ent.get("in", {}))
                if "image" in ent:
                    node["image"] = ent["image"]
        if keep:
            m[CHANGED] = json.dumps(keep)
            n += 1
        elif CHANGED in m.keys():
            del m[CHANGED]
    return n


def _apply(m, changed):
    done = 0
    nodes, driven = _nodes(m.node_tree), _driven(m.node_tree)
    for k, ent in changed["nodes"].items():
        n = nodes.get(k)
        if n is None:
            continue
        socks = _inputs(n, driven)
        for name, v in ent.get("in", {}).items():
            if name not in socks:
                continue
            try:
                socks[name].default_value = v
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
        changed = _load(m.get(CHANGED)) or {}
        for part, x in _parts(m).items():
            fresh = _fresh(x)
            _tag(x.node_tree)
            if fresh:
                x[BUILT] = json.dumps(_read(x), separators=(",", ":"))
                if part in changed:
                    kept += _apply(x, changed[part])
        if CHANGED in m.keys():
            del m[CHANGED]
    return kept


def rearm_switches(col):
    for m in materials(col):
        off = _switched_off(m)
        for x in _parts(m).values() if off else ():
            n = _shader_node(x.node_tree)
            for name, v in off.items():
                s = n.inputs.get(name) if n is not None else None
                if s is not None and s.type == "BOOLEAN" and not s.is_linked and v and not s.default_value:
                    s.default_value = True
