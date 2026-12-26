import json
import os
import re

import numpy as np


def material_models(names):
    return {n.split("_Mat_")[0] for n in names if "_Mat_" in n}


def game_names(root):
    if not root or not os.path.isdir(root):
        return set()
    names = {os.path.basename(os.path.normpath(root))}
    names |= {os.path.splitext(f)[0] for f in os.listdir(root) if f.lower().endswith((".fbx", ".uemodel", ".obj"))}
    mats = os.path.join(root, "Materials")
    if os.path.isdir(mats):
        names |= material_models(f[:-5] for f in os.listdir(mats) if f.lower().endswith(".json"))
    return names


def slot_materials(col):
    return {m.name for o in (col.all_objects if col else ()) if o.type == "MESH" for m in o.data.materials if m}


def model_data(data, root, filename, col=None, extra=()):
    names = game_names(root) | material_models(slot_materials(col)) | set(extra)
    low = {n.lower() for n in names}
    base = os.path.join(data, "characters")
    for d in sorted(os.listdir(base)) if os.path.isdir(base) else ():
        p = os.path.join(base, d, filename)
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as fh:
                js = json.load(fh)
            if low & {m.lower() for m in js.get("models", ())}:
                return dict(js, dir=os.path.join(base, d), names=sorted(names, key=len, reverse=True))
    return {}


def part_name(base, names):
    low = base.lower()
    for n in names:
        if n and low.startswith(n.lower() + "_"):
            return base[len(n) + 1:]
    return base


def bone_map(wanted, bones):
    def plain(s):
        return re.sub(r"[^a-z0-9]", "", s.lower())
    have = {}
    for b in bones:
        have.setdefault(plain(b), b)
    exact = set(bones)
    return {w: w if w in exact else have.get(plain(w)) for w in wanted}


def fit(src, dst):
    a, b = np.asarray(src, dtype=np.float64), np.asarray(dst, dtype=np.float64)
    ca, cb = a.mean(0), b.mean(0)
    u, s, vt = np.linalg.svd((a - ca).T @ (b - cb))
    sign = np.array([1.0, 1.0, np.sign(np.linalg.det(vt.T @ u.T)) or 1.0])
    rot = vt.T @ np.diag(sign) @ u.T
    scale = float((s * sign).sum() / ((a - ca) ** 2).sum())
    move = cb - scale * rot @ ca
    if abs(scale - 1.0) < 1e-3 and np.abs(rot - np.eye(3)).max() < 1e-3 and np.abs(move).max() < 1e-3:
        return 1.0, np.eye(3), np.zeros(3)
    return scale, rot, move
