import bmesh
import bpy
import numpy as np
from mathutils import Matrix

AGENT = globals().get("AGENT", "Ellen")
MOD = "ZZZ Outline"
GN = "ZZZ Outline Hull GN"
on = bool(bpy.context.scene.get("zzz_outline_on", 1))
agent_col = bpy.data.collections[AGENT]


def clear_old(o):
    me = o.data
    mod = o.modifiers.get(MOD)
    if mod:
        o.modifiers.remove(mod)
    if "zzz_outline_on" in me.attributes:
        me.attributes.remove(me.attributes["zzz_outline_on"])
    while len(me.materials) and (me.materials[-1] is None or me.materials[-1].get("zzz_outline_of")):
        me.materials.pop(index=len(me.materials) - 1)


def keys(co):
    return np.round(co / 1e-5).astype(np.int64)


def smooth_normals(me, keep):
    nv, nl, nf = len(me.vertices), len(me.loops), len(me.polygons)
    co = np.zeros((nv, 3))
    me.vertices.foreach_get("co", co.ravel())
    cv = np.zeros(nl, dtype=np.int64)
    me.loops.foreach_get("vertex_index", cv)
    cn = np.zeros((nl, 3))
    me.corner_normals.foreach_get("vector", cn.ravel())
    mi = np.zeros(nf, dtype=np.int64)
    me.polygons.foreach_get("material_index", mi)
    lt = np.zeros(nf, dtype=np.int64)
    me.polygons.foreach_get("loop_total", lt)
    used = np.repeat(np.isin(mi, list(keep)), lt)
    return keys(co), cv[used], cn[used]


def bake_uv1(hm, src_keys, src_cv, src_cn):
    nv, nl = len(hm.vertices), len(hm.loops)
    co = np.zeros((nv, 3))
    hm.vertices.foreach_get("co", co.ravel())
    allk = np.concatenate([src_keys, keys(co)])
    _, inv = np.unique(allk, axis=0, return_inverse=True)
    inv = inv.ravel()
    acc = np.zeros((inv.max() + 1, 3))
    np.add.at(acc, inv[src_cv], src_cn)
    acc /= np.linalg.norm(acc, axis=1, keepdims=True) + 1e-12
    hm.calc_tangents(uvmap=hm.uv_layers[0].name)
    t = np.zeros((nl, 3)); n = np.zeros((nl, 3)); s = np.zeros(nl)
    hm.loops.foreach_get("tangent", t.ravel())
    hm.loops.foreach_get("normal", n.ravel())
    hm.loops.foreach_get("bitangent_sign", s)
    hm.free_tangents()
    cv = np.zeros(nl, dtype=np.int64)
    hm.loops.foreach_get("vertex_index", cv)
    ns = acc[inv[len(src_keys):][cv]]
    bt = s[:, None] * np.cross(n, t)
    uv = np.stack([(ns * t).sum(1), (ns * bt).sum(1)], 1)
    w = -(ns * n).sum(1)
    ln = np.linalg.norm(uv, axis=1)
    fix = (w < 0) | (ln > 1)
    uv[fix] /= ln[fix, None] + 1e-12
    lay = hm.uv_layers.new(name="UV1")
    lay.data.foreach_set("uv", uv.astype(np.float32).ravel())
    return int(fix.sum())


def pin_rims(hm, fold=0.5):
    nv, nl, nf = len(hm.vertices), len(hm.loops), len(hm.polygons)
    co = np.zeros((nv, 3))
    hm.vertices.foreach_get("co", co.ravel())
    _, wid = np.unique(keys(co), axis=0, return_inverse=True)
    wid = wid.ravel()
    cv = np.zeros(nl, dtype=np.int64)
    hm.loops.foreach_get("vertex_index", cv)
    ls = np.zeros(nf, dtype=np.int64)
    hm.polygons.foreach_get("loop_start", ls)
    lt = np.zeros(nf, dtype=np.int64)
    hm.polygons.foreach_get("loop_total", lt)
    fn = np.zeros((nf, 3))
    hm.polygons.foreach_get("normal", fn.ravel())
    edges = {}
    for f in range(nf):
        w = wid[cv[ls[f]:ls[f] + lt[f]]]
        for i in range(lt[f]):
            a, b = int(w[i]), int(w[(i + 1) % lt[f]])
            if a != b:
                edges.setdefault((min(a, b), max(a, b)), []).append(f)
    adj = {}
    for fs in edges.values():
        for f in fs:
            adj.setdefault(f, set()).update(fs)
    pins = set()
    for (a, b), fs in edges.items():
        if len(fs) != 1:
            continue
        f = fs[0]
        near = set(adj.get(f, ()))
        for g in list(near):
            near |= adj.get(g, set())
        near.discard(f)
        if any(float(fn[g] @ fn[f]) < fold for g in near):
            pins.update((a, b))
    col = hm.color_attributes.get("Col")
    if not pins or not col or col.domain != "CORNER":
        return len(pins)
    c = np.zeros(nl * 4)
    col.data.foreach_get("color", c)
    c = c.reshape(-1, 4)
    c[np.isin(wid[cv], list(pins)), 0] = 0.0
    col.data.foreach_set("color", c.ravel())
    return len(pins)


def follow(src, h, sme, hme):
    h.parent = src
    h.parent_type = "OBJECT"
    h.matrix_parent_inverse = Matrix.Identity(4)
    h.matrix_basis = Matrix.Identity(4)
    for md in src.modifiers:
        if md.type == "ARMATURE":
            a = h.modifiers.new(md.name, "ARMATURE")
            a.object = md.object
            a.use_vertex_groups = md.use_vertex_groups
            a.use_bone_envelopes = md.use_bone_envelopes
            a.use_deform_preserve_volume = md.use_deform_preserve_volume
    if hme.shape_keys and sme.shape_keys:
        for kb in hme.shape_keys.key_blocks[1:]:
            if kb.name not in sme.shape_keys.key_blocks:
                continue
            d = kb.driver_add("value").driver
            d.type = "AVERAGE"
            v = d.variables.new()
            v.type = "SINGLE_PROP"
            v.targets[0].id_type = "KEY"
            v.targets[0].id = sme.shape_keys
            v.targets[0].data_path = 'key_blocks["%s"].value' % kb.name


def corner_keys(me):
    nl, nf = len(me.loops), len(me.polygons)
    lv = np.zeros(nl, dtype=np.int64)
    me.loops.foreach_get("vertex_index", lv)
    lt = np.zeros(nf, dtype=np.int64)
    me.polygons.foreach_get("loop_total", lt)
    return np.repeat(np.arange(nf, dtype=np.int64), lt) * (len(me.vertices) + 1) + lv


def make_backfaces(o):
    me = o.data
    flags = [i for i, m in enumerate(me.materials) if m and m.get("zzz_backuv")]
    if not flags:
        return None
    hm = me.copy()
    hm.name = me.name + "_BackFaces"
    bm = bmesh.new()
    bm.from_mesh(hm)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index not in flags], context="FACES")
    bm.to_mesh(hm)
    bm.free()
    if not len(hm.polygons):
        bpy.data.meshes.remove(hm)
        return None
    cn = np.zeros((len(hm.loops), 3))
    hm.corner_normals.foreach_get("vector", cn.ravel())
    k0 = corner_keys(hm)
    hm.flip_normals()
    k1 = corner_keys(hm)
    order = np.argsort(k0)
    idx = order[np.searchsorted(k0[order], k1)]
    for k in ("zzz_outline_on",):
        if k in hm.attributes:
            hm.attributes.remove(hm.attributes[k])
    hm.normals_split_custom_set((-cn[idx]).tolist())
    src_uv = "UV3" if "UV3" in hm.uv_layers else None
    if src_uv and "UV0" in hm.uv_layers:
        uv = np.zeros(len(hm.loops) * 2)
        hm.uv_layers[src_uv].data.foreach_get("uv", uv)
        hm.uv_layers["UV0"].data.foreach_set("uv", uv)
    h = bpy.data.objects.new(o.name + "_BackFaces", hm)
    for c in o.users_collection:
        c.objects.link(h)
    h["zzz_outline_of"] = o.name
    h["zzz_backfaces"] = 1
    h["zzz_roles"] = ""
    if "zzz_hs_nocast" in o.keys():
        h["zzz_hs_nocast"] = o["zzz_hs_nocast"]
    h.hide_select = True
    h.visible_shadow = False
    h.hide_viewport = o.hide_viewport
    h.hide_render = o.hide_render
    follow(o, h, me, hm)
    return (len(hm.polygons), src_uv or "UV0")


for o in list(agent_col.objects):
    if o.get("zzz_outline_of"):
        me = o.data
        bpy.data.objects.remove(o)
        if me and me.users == 0:
            bpy.data.meshes.remove(me)
g = bpy.data.node_groups.get(GN)
out = {}
pinned = {}
for o in [o for o in agent_col.objects if o.type == "MESH"]:
    if "hair_proxy" in o.get("zzz_roles", "").split(","):
        continue
    clear_old(o)
    me = o.data
    outl = [bpy.data.materials.get(m.get("zzz_outline_mat", "")) if m and m.get("zzz_outline", 0) else None for m in me.materials]
    if not any(outl):
        continue
    keep = {i for i, m in enumerate(outl) if m}
    need_uv1 = "UV1" not in me.uv_layers
    if need_uv1:
        sn = smooth_normals(me, keep)
    hm = me.copy()
    hm.name = me.name + "_Outline"
    bm = bmesh.new()
    bm.from_mesh(hm)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index not in keep], context="FACES")
    bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bm.to_mesh(hm)
    bm.free()
    for k in ("custom_normal", "zzz_outline_on", "sharp_face"):
        if k in hm.attributes:
            hm.attributes.remove(hm.attributes[k])
    if need_uv1:
        bake_uv1(hm, *sn)
    pinned[o.name] = pin_rims(hm)
    for i, m in enumerate(outl):
        hm.materials[i] = m
    h = bpy.data.objects.new(o.name + "_Outline", hm)
    for c in o.users_collection:
        c.objects.link(h)
    h["zzz_outline_of"] = o.name
    h["zzz_roles"] = ""
    if "zzz_hs_nocast" in o.keys():
        h["zzz_hs_nocast"] = o["zzz_hs_nocast"]
    h.hide_select = True
    h.visible_shadow = False
    h.hide_viewport = o.hide_viewport or not on
    h.hide_render = o.hide_render or not on
    follow(o, h, me, hm)
    out[o.name] = len(hm.polygons)


backs = {}
for o in [o for o in agent_col.objects if o.type == "MESH" and not o.get("zzz_outline_of")]:
    if "hair_proxy" in o.get("zzz_roles", "").split(","):
        continue
    r = make_backfaces(o)
    if r:
        backs[o.name] = r
out["back_faces"] = backs
if g and g.users == 0:
    bpy.data.node_groups.remove(g)
for m in bpy.data.materials:
    if m.get("zzz_outline_of"):
        m.use_fake_user = True
result = {"outline_objects": out, "rim_pins": {k: v for k, v in pinned.items() if v}}
