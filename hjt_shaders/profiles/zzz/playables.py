import json
import os
import re
from collections import Counter

from ... import gamedata

ID = "zzz"
_cache = {"mtime": None, "agents": {}}


def path():
    return os.path.join(gamedata.root(ID), "playables.json")


def agents():
    p = path()
    try:
        m = os.path.getmtime(p)
    except OSError:
        return {}
    if _cache["mtime"] != m:
        try:
            with open(p, encoding="utf-8") as f:
                _cache["agents"] = json.load(f).get("agents", {})
        except (OSError, ValueError):
            _cache["agents"] = {}
        _cache["mtime"] = m
    return _cache["agents"]


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _tokens(names):
    out = set()
    for n in names:
        out.update(_norm(t) for t in re.split(r"[_\s\-.()]+", n or "") if t)
    return out


def identify(names, mesh_names=()):
    ag = agents()
    cands = [_norm(n) for n in names if n]
    best = None
    for key, a in ag.items():
        for label in [key, a.get("name")] + list(a.get("aliases") or ()):
            n = _norm(label)
            if len(n) >= 3 and n in cands and (best is None or len(n) > best[0]):
                best = (len(n), key, None)
        options = [(a.get("model"), None)] + [(o.get("model"), k) for k, o in (a.get("outfits") or {}).items()]
        for model, outfit in options:
            m = _norm(model)
            if len(m) < 6:
                continue
            if any(m in c for c in cands) and (best is None or len(m) > best[0]):
                best = (len(m), key, outfit)
    if best is None:
        prefix = Counter(re.split(r"[_\s\-.]+", n)[0] for n in mesh_names if n).most_common(1)
        toks = _tokens(names) | ({_norm(prefix[0][0])} if prefix else set())
        for key, a in ag.items():
            for label in [key] + list(a.get("aliases") or ()):
                k = _norm(label)
                if len(k) >= 3 and k in toks and (best is None or len(k) > best[0]):
                    best = (len(k), key, None)
    if best is None:
        return None
    key, outfit = best[1], best[2]
    a = ag[key]
    return {"key": key, "name": a.get("name", key), "playable": bool(a.get("playable")), "outfit": outfit or "",
            "outfit_name": (a.get("outfits") or {}).get(outfit, {}).get("name", "") if outfit else "",
            "data": a.get("data") or {}}


def tag(col):
    md = col.get("gs_model_dir", "")
    names = [col.name, os.path.basename(md.rstrip("/\\")) if md else ""]
    if md and os.path.isdir(md):
        names += [os.path.splitext(f)[0] for f in os.listdir(md) if f.lower().endswith(".fbx")]
    meshes = [o.get("hjt_src_name") or o.name for o in col.all_objects if o.type == "MESH" and not o.get("zzz_outline_of")]
    hit = identify(names, meshes)
    for k in ("zzz_agent_key", "zzz_agent_name", "zzz_outfit", "zzz_playable"):
        if k in col.keys():
            del col[k]
    if hit:
        col["zzz_agent_key"] = hit["key"]
        col["zzz_agent_name"] = hit["name"]
        col["zzz_outfit"] = hit["outfit_name"]
        col["zzz_playable"] = 1 if hit["playable"] else 0
    return hit


def info(col):
    key = col.get("zzz_agent_key")
    a = agents().get(key) if key else None
    return key, a


def data_dir(col):
    base = gamedata.characters(ID)
    key, a = info(col)
    for name in (col.name, key, a.get("name") if a else None):
        if name and os.path.isdir(os.path.join(base, name)):
            return os.path.join(base, name)
    return os.path.join(base, col.name)


def data_file(col, kind):
    key, a = info(col)
    rel = ((a or {}).get("data") or {}).get(kind)
    if rel:
        p = os.path.join(gamedata.root(ID), *rel.split("/"))
        if os.path.isfile(p):
            return p
    return ""
