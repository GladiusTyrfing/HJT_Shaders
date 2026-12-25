import json
import os
import sys

import bpy
from mathutils import Matrix, Vector

_src_path = os.path.join(os.path.dirname(os.path.abspath(sys._getframe().f_code.co_filename)), "build_materials.py")
with open(_src_path, encoding="utf-8") as _fh:
    _src = _fh.read()
exec(compile(_src[:_src.index("\nreport = {}\n")], _src_path, "exec"), globals())

HEAD_FX_DIR = os.path.join(DATA, "shared", "head_effects")
HEAD_BONES = ("head_core", "headcore", "ctr_headfx", "ctr_head", "bip001 head")
TAG = "zzz_head_fx"
PLACED_BY = []
ATTACH_ORDER = ("Ether_Core", "HeadPoint")


def head_effects():
    return sorted(d for d in os.listdir(HEAD_FX_DIR) if os.path.isdir(os.path.join(HEAD_FX_DIR, d))) if os.path.isdir(HEAD_FX_DIR) else []


def head_bone(arm):
    names = [b.name for b in arm.data.bones]
    for key in HEAD_BONES:
        hit = [n for n in names if key in n.lower()]
        if hit:
            return sorted(hit, key=len)[0]
    return None


def attach_points():
    if not MODEL_DIR or not os.path.isdir(MODEL_DIR):
        return []
    p = next((os.path.join(MODEL_DIR, f) for f in os.listdir(MODEL_DIR) if f.endswith("_renderers.json")), None)
    if not p:
        return []
    return json.load(open(p, encoding="utf-8-sig")).get("attachPoints") or []


def fit_axes(pairs):
    best = None
    for perm in ((0, 1, 2), (0, 2, 1), (1, 0, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0)):
        for sx in (1, -1):
            for sy in (1, -1):
                for sz in (1, -1):
                    sg = (sx, sy, sz)
                    mapped = [Vector([sg[i] * u[perm[i]] for i in range(3)]) for u, _ in pairs]
                    cu = sum(mapped, Vector()) / len(mapped)
                    cb = sum((b for _, b in pairs), Vector()) / len(pairs)
                    den = sum((m - cu).length_squared for m in mapped)
                    s = (sum((m - cu).dot(b - cb) for m, (_, b) in zip(mapped, pairs)) / den) if den > 1e-12 else 1.0
                    err = sum(((m - cu) * s + cb - b).length_squared for m, (_, b) in zip(mapped, pairs))
                    if best is None or err < best[0]:
                        best = (err, perm, sg, s, cu, cb)
    _, perm, sg, s, cu, cb = best
    return lambda u: (Vector([sg[i] * u[perm[i]] for i in range(3)]) - cu) * s + cb


def head_point(arm, name="HeadPoint"):
    pts = attach_points()
    ap = next((a for a in pts if a.get("name") == name), None)
    if not ap:
        return None, None, "name rule"
    bones = arm.data.bones
    obj = ap.get("object")
    if obj in bones:
        return obj, arm.matrix_world @ bones[obj].head_local, "attach point (bone)"
    pairs = []
    for a in pts:
        o = a.get("object")
        m = a.get("matrix") or []
        if o in bones and len(m) == 16:
            pairs.append((Vector(m[12:15]), arm.matrix_world @ bones[o].head_local))
    m = ap.get("matrix") or []
    if len(pairs) < 2 or len(m) != 16:
        return None, None, "name rule"
    pos = fit_axes(pairs)(Vector(m[12:15]))
    parent = ap.get("parent") if ap.get("parent") in bones else None
    return parent, pos, "attach point (helper)"


def clear(col):
    gone = 0
    for o in list(col.all_objects):
        if o.get(TAG):
            data = o.data
            bpy.data.objects.remove(o)
            if data is not None and data.users == 0 and isinstance(data, bpy.types.Mesh):
                bpy.data.meshes.remove(data)
            gone += 1
    return gone


def import_effect(name):
    root = os.path.join(HEAD_FX_DIR, name)
    fbx = os.path.join(root, name + ".fbx")
    before = set(bpy.data.objects)
    for o in bpy.context.selected_objects:
        o.select_set(False)
    bpy.ops.import_scene.fbx(filepath=fbx)
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == "MESH"]
    for o in meshes:
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
    for o in new:
        if o.type != "MESH":
            bpy.data.objects.remove(o)
    return root, meshes


def build_effect_materials(root, meshes):
    done = {}
    mats_dir = os.path.join(root, "Materials")
    for o in meshes:
        for slot in o.material_slots:
            m = slot.material
            if not m:
                continue
            base = m.name.split(".")[0]
            p = os.path.join(mats_dir, base + ".json")
            if not os.path.exists(p):
                continue
            if base not in done:
                mat = bpy.data.materials.get(base)
                if mat is None or mat == m:
                    mat = m
                    mat.name = base
                js = fix_textures(normalize(json.load(open(p, encoding="utf-8-sig"))))
                build_by_shader(mat, js)
                done[base] = mat
            slot.material = done[base]
    for m in list(bpy.data.materials):
        if m.users == 0 and "." in m.name and m.name.split(".")[0] in done:
            bpy.data.materials.remove(m)
    return sorted(done)


def _key(s):
    return "".join(ch if ch.isalnum() else "_" for ch in s.split(".")[0]).strip("_").lower()


def _gradient_color(g):
    st = g.get("minMaxState", 0)
    hi = g.get("maxColor") or {}
    lo = g.get("minColor") or hi
    if st == 2:
        return {k: (hi.get(k, 1.0) + lo.get(k, 1.0)) * 0.5 for k in "rgba"}
    return {k: hi.get(k, 1.0) for k in "rgba"}


def particle_colors(root, name, meshes):
    p = os.path.join(root, name + "_renderers.json")
    if not os.path.exists(p):
        return []
    parts = {_key(e.get("object", "")): e for e in json.load(open(p, encoding="utf-8-sig")).get("particles") or []}
    done = []
    for o in meshes:
        e = parts.get(_key(o.name))
        cd = ((e or {}).get("system") or {}).get("CustomDataModule") or {}
        if not cd.get("enabled") or cd.get("mode1") != 2:
            continue
        mats = [s.material.name.split(".")[0] for s in o.material_slots if s.material]
        mp = os.path.join(root, "Materials", mats[0] + ".json") if mats else ""
        if not os.path.exists(mp):
            continue
        fl = ((json.load(open(mp, encoding="utf-8-sig")).get("m_SavedProperties") or {}).get("m_Floats") or {})
        if "_UsingNonPSR" not in fl or fl["_UsingNonPSR"] > 0.5:
            continue
        c = _gradient_color(cd.get("color1") or {})
        o["zzz_fx_psr"] = 1.0
        o["zzz_fx_custom_color"] = (c["r"], c["g"], c["b"])
        o["zzz_fx_custom_alpha"] = c["a"]
        done.append(o.name)
    return done


def place(col, arm, meshes):
    bn, head, how = None, None, "name rule"
    for point in ATTACH_ORDER:
        bn, head, how = head_point(arm, point)
        if head is not None:
            how = "%s: %s" % (point, how)
            break
    if head is None:
        bn = head_bone(arm)
        head = (arm.matrix_world @ arm.data.bones[bn].head_local) if bn else arm.matrix_world.translation
    PLACED_BY.append(how)
    tgt = face_target(col, arm)
    placed = []
    for o in meshes:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)
        loc, rot, sca = o.matrix_world.decompose()
        o.parent = arm
        if bn:
            o.parent_type = "BONE"
            o.parent_bone = bn
        o.matrix_world = Matrix.Translation(head) @ rot.to_matrix().to_4x4() @ Matrix.Diagonal(sca.to_4d())
        co = [v.co for v in o.data.vertices]
        ext = [max(v[i] for v in co) - min(v[i] for v in co) for i in range(3)] if co else [1.0, 1.0, 0.0]
        k = min(range(3), key=lambda i: ext[i])
        c = o.constraints.get(FACE_CON) or o.constraints.new("DAMPED_TRACK")
        c.name = FACE_CON
        c.target = tgt
        c.track_axis = TRACKS[k][1]
        o.visible_shadow = False
        o[TAG] = 1
        o["zzz_agent"] = col.name
        placed.append(o.name)
    return bn, placed


col = bpy.data.collections[AGENT]
arm = next((o for o in col.all_objects if o.type == "ARMATURE"), None)
want = globals().get("EFFECT", col.get(TAG, ""))
removed = clear(col)
result = {"effects": head_effects(), "removed": removed, "effect": want}
if want and arm and want in result["effects"]:
    root, meshes = import_effect(want)
    result["materials"] = build_effect_materials(root, meshes)
    result["particle colours"] = particle_colors(root, want, meshes)
    result["bone"], result["objects"] = place(col, arm, meshes)
    result["placed by"] = PLACED_BY[-1] if PLACED_BY else ""
    col[TAG] = want
elif not want and TAG in col.keys():
    del col[TAG]
