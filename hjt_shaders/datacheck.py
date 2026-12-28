import json
import os
import re

KEY = "hjt_missing"
OWN_KEY = "hjt_own"
IMG_EXT = (".png", ".exr", ".tga", ".jpg", ".jpeg", ".dds", ".tif", ".tiff", ".bmp")
SKIP_SUFFIX = ("_Outline", "_outline", "_BackFace", "_Backface", "_Extra")
CUBE_FACES = ("px", "nx", "py", "ny", "pz", "nz")


def _base(name):
    return name.split(".")[0]


def _find(jsons, b):
    for stem in (b, re.sub(r"_\d{7}$", "", b)):
        hit = jsons.get(stem.lower())
        if hit:
            return hit
    return None


def _helper_object(o):
    return any("outline_of" in k for k in o.keys())


def _image_stems(dirs):
    out = set()
    for d in dirs:
        if not d or not os.path.isdir(d):
            continue
        for dp, dn, fn in os.walk(d):
            for f in fn:
                if f.lower().endswith(IMG_EXT):
                    out.add(os.path.splitext(f)[0].lower())
    return out


def material_textures(js):
    if not isinstance(js, dict):
        return []
    out = []
    if "m_SavedProperties" in js:
        te = (js.get("m_SavedProperties") or {}).get("m_TexEnvs") or {}
        items = te.items() if isinstance(te, dict) else ((t.get("Key") or t.get("first"), t.get("Value") or t.get("second") or {})
                                                        for t in te if isinstance(t, dict))
        for slot, v in items:
            tex = (v or {}).get("m_Texture") or {}
            if tex.get("IsNull") or not tex.get("Name"):
                continue
            out.append((slot, tex["Name"], ""))
    else:
        for t in js.get("textures") or []:
            if not t.get("slot") or t.get("empty", True) or not t.get("name"):
                continue
            out.append((t["slot"], t["name"], t.get("file") or ""))
    return out


def scan(col, extra_dirs=(), skip=None, skip_obj=None):
    md = col.get("gs_model_dir", "") if col else ""
    if not md or not os.path.isdir(md):
        return None
    mats_dir = os.path.join(md, "Materials")
    jsons = {}
    if os.path.isdir(mats_dir):
        for f in os.listdir(mats_dir):
            if f.lower().endswith(".json"):
                jsons[os.path.splitext(f)[0].lower()] = os.path.join(mats_dir, f)
    stems = _image_stems((md,) + tuple(extra_dirs))
    used, no_json, no_tex, no_mat = set(), [], {}, []
    from . import core
    for o in core.part_meshes(col):
        if _helper_object(o) or (skip_obj and skip_obj(o)):
            continue
        if not any(s.material for s in o.material_slots):
            if not col.get(core.KEEP_NAMES):
                no_mat.append(o.name)
            continue
        for s in o.material_slots:
            m = s.material
            if not m:
                continue
            b = _base(m.name)
            if b in used or b.endswith(SKIP_SUFFIX) or _helper_object(m) or m.get("gs_look_of") or m.get(OWN_KEY) or (skip and skip(m)):
                continue
            used.add(b)
            path = _find(jsons, b)
            if not path:
                no_json.append(b)
                continue
            try:
                with open(path, encoding="utf-8-sig") as fh:
                    js = json.load(fh)
            except (OSError, ValueError):
                no_json.append(b)
                continue
            for slot, name, rel in material_textures(js):
                if rel and os.path.exists(os.path.join(md, rel)):
                    continue
                stem = os.path.splitext(os.path.basename(rel))[0] if rel else name
                if stem.lower() in stems or name.lower() in stems:
                    continue
                if all(("%s_%s" % (name, f)).lower() in stems for f in CUBE_FACES):
                    continue
                no_tex.setdefault(name, []).append("%s (%s)" % (b, slot))
    return {"materials": sorted(no_json), "textures": {k: sorted(set(v)) for k, v in sorted(no_tex.items())},
            "meshes": sorted(no_mat)}


def store(col, extra_dirs=(), skip=None, skip_obj=None):
    res = scan(col, extra_dirs, skip, skip_obj)
    if res is None:
        return None
    if res["materials"] or res["textures"] or res["meshes"]:
        col[KEY] = json.dumps(res)
    elif KEY in col:
        del col[KEY]
    return {"missing_materials": len(res["materials"]), "missing_textures": len(res["textures"]),
            "meshes_without_material": len(res["meshes"])}


def get(col):
    md = col.get("gs_model_dir", "") if col else ""
    if not md or not os.path.isdir(md):
        return None
    try:
        return json.loads(col.get(KEY) or "") if col else None
    except ValueError:
        return None
