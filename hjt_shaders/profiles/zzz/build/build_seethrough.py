import bpy
import numpy as np

AGENT = globals().get("AGENT", "Ellen")
RES = 512
BLUR = 1
DEPTH_EPS = 0.0
agent_col = bpy.data.collections[AGENT]


def roles(o):
    return o.get("zzz_roles", "").split(",")


def is_brow(m):
    return m and face_part(m.name) == "brows"


hairs = [o for o in parts_of(agent_col) if "seethrough" in roles(o)]
for o in hairs:
    old = o.modifiers.get("ZZZ See Through")
    if old:
        o.modifiers.remove(old)
g_old = bpy.data.node_groups.get("ZZZ See Through Mask")
if g_old and g_old.users == 0:
    bpy.data.node_groups.remove(g_old)
brow_objs = sorted([o for o in parts_of(agent_col) if "brows" in roles(o)], key=lambda o: "face" not in roles(o))
MAIN = "ZZZ_Head_" + AGENT


def key(o):
    k = o.get("zzz_head_obj") or MAIN
    return k if k in bpy.data.objects else MAIN


def bake(hairs, brow_objs, head, name):

    def find_lc(lc):
        if lc.collection == agent_col:
            return lc
        for c in lc.children:
            r = find_lc(c)
            if r:
                return r
        return None

    lc = find_lc(bpy.context.view_layer.layer_collection)
    was_excluded = bool(lc and lc.exclude)
    if was_excluded:
        lc.exclude = False
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    head_inv = head.matrix_world.inverted()
    co_parts, tri_parts, ftri_parts, base_i = [], [], [], 0
    for bo in brow_objs:
        ev = bo.evaluated_get(dg)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        to_head = head_inv @ ev.matrix_world
        co_parts.append(np.array([tuple(to_head @ v.co) for v in me.vertices]).reshape(-1, 3))
        mats = [is_brow(m) for m in bo.data.materials]
        face_mats = [bool(m) and (m.name == bo.get("zzz_face_mat") or face_part(m.name) == "face") for m in bo.data.materials]
        tri_parts.append(np.array([t.vertices[:] for t in me.loop_triangles if t.material_index < len(mats) and mats[t.material_index]]).reshape(-1, 3) + base_i)
        ftri_parts.append(np.array([t.vertices[:] for t in me.loop_triangles if t.material_index < len(face_mats) and face_mats[t.material_index]]).reshape(-1, 3) + base_i)
        base_i += len(me.vertices)
        ev.to_mesh_clear()
    co = np.concatenate(co_parts)
    tris = np.concatenate(tri_parts).astype(np.int64)
    ftris = np.concatenate(ftri_parts).astype(np.int64)
    if was_excluded:
        lc.exclude = True
    s, f, u = co[:, 0], -co[:, 1], co[:, 2]
    if not len(tris):
        return {"skipped": "no triangles use the eyebrow material"}
    used = np.unique(tris)
    lo = np.array([s[used].min(), u[used].min()])
    hi = np.array([s[used].max(), u[used].max()])
    pad = (hi - lo) * 0.08
    lo, hi = lo - pad, hi + pad
    size = hi - lo
    depth = float(f[used].mean())
    px = np.stack([(s - lo[0]) / size[0] * RES, (u - lo[1]) / size[1] * RES], 1)
    dep = np.full((RES, RES), -1e9, np.float32)
    fdep = np.full((RES, RES), -1e9, np.float32)
    fmin, fmax = float(f[used].min()) - 0.01, float(f[used].max()) + 0.01
    yy, xx = np.mgrid[0:RES, 0:RES] + 0.5

    def raster(tlist, target):
        for a, b2, c in tlist:
            A, Bv, C = px[a], px[b2], px[c]
            x0, x1 = int(max(0, min(A[0], Bv[0], C[0]))), int(min(RES - 1, max(A[0], Bv[0], C[0]) + 1))
            y0, y1 = int(max(0, min(A[1], Bv[1], C[1]))), int(min(RES - 1, max(A[1], Bv[1], C[1]) + 1))
            if x1 < x0 or y1 < y0:
                continue
            X, Y = xx[y0:y1 + 1, x0:x1 + 1], yy[y0:y1 + 1, x0:x1 + 1]
            dd = (Bv[1] - C[1]) * (A[0] - C[0]) + (C[0] - Bv[0]) * (A[1] - C[1])
            if abs(dd) < 1e-12:
                continue
            w0 = ((Bv[1] - C[1]) * (X - C[0]) + (C[0] - Bv[0]) * (Y - C[1])) / dd
            w1 = ((C[1] - A[1]) * (X - C[0]) + (A[0] - C[0]) * (Y - C[1])) / dd
            ins = (w0 >= 0) & (w1 >= 0) & (w0 + w1 <= 1)
            fz = f[a] * w0 + f[b2] * w1 + f[c] * (1.0 - w0 - w1)
            cur = target[y0:y1 + 1, x0:x1 + 1]
            target[y0:y1 + 1, x0:x1 + 1] = np.where(ins, np.maximum(cur, fz), cur)

    raster(ftris, fdep)
    raster(tris, dep)
    in_front = (dep > -1e8) & ((fdep < -1e8) | (dep >= fdep - DEPTH_EPS))
    mask = in_front.astype(np.float32)
    hard_px = int(mask.sum())
    filled = dep > -1e8
    known = np.where(filled, dep, 0.0)
    cnt = filled.astype(np.float32)
    for _ in range(24):
        if cnt.min() > 0:
            break
        s_k = sum(np.roll(np.roll(known * cnt, dy, 0), dx, 1) for dy in (-2, 0, 2) for dx in (-2, 0, 2))
        s_c = sum(np.roll(np.roll(cnt, dy, 0), dx, 1) for dy in (-2, 0, 2) for dx in (-2, 0, 2))
        grow = (cnt == 0) & (s_c > 0)
        known = np.where(grow, s_k / np.maximum(s_c, 1e-6), known)
        cnt = np.where(grow, 1.0, cnt)
    known = np.where(cnt > 0, known, depth)
    depn = np.clip((known - fmin) / (fmax - fmin), 0.0, 1.0)
    for axis in (0, 1):
        acc = np.zeros_like(mask)
        for o in range(-BLUR, BLUR + 1):
            acc += np.roll(mask, o, axis=axis)
        mask = acc / (2 * BLUR + 1)
    pass
    old_img = bpy.data.images.get(name)
    if old_img:
        bpy.data.images.remove(old_img)
    img = bpy.data.images.new(name, RES, RES, alpha=False, float_buffer=True)
    rgba = np.ones((RES, RES, 4), np.float32)
    rgba[..., 0] = mask
    rgba[..., 1] = depn
    rgba[..., 2] = 0.0
    img.pixels.foreach_set(rgba.ravel())
    img.update()
    img.pack()
    img.colorspace_settings.name = "Non-Color"

    out = {}
    for h in hairs:
        hulls = [o for o in bpy.data.objects if o.get("zzz_outline_of") == h.name and not o.get("zzz_backfaces")]
        for o in [h] + hulls:
            o["zzz_st_min"] = (float(lo[0]), float(lo[1]), 0.0)
            o["zzz_st_size"] = (float(size[0]), float(size[1]), 1.0)
            o["zzz_st_depth"] = depth
            o["zzz_st_drange"] = (fmin, fmax - fmin, 0.0)
        mats = [m for m in h.data.materials
                if m and (mat_base(m.name).endswith("_Hair_T") or mat_base(m.name).endswith("_Hair_Pro_T"))]
        mats += [bpy.data.materials[m["zzz_outline_mat"]] for m in list(mats)
                 if m.get("zzz_outline_mat", "") in bpy.data.materials]
        for m in mats:
            t = m.node_tree
            for n in [n for n in t.nodes if n.get("zzz_st")]:
                t.nodes.remove(n)
            grp = next(n for n in t.nodes if n.type == "GROUP" and is_avatar_tree(n.node_tree))
            x, y = grp.location.x - 700, grp.location.y - 700
            fr = t.nodes.new("NodeFrame")
            fr.label = "See-through eyebrow mask (head space, sampled by the shader)"
            fr.label_size = 22
            fr["zzz_st"] = 1
            ci = t.nodes.new("NodeClosureInput")
            co_ = t.nodes.new("NodeClosureOutput")
            ci.pair_with_output(co_)
            co_.input_items.new("VECTOR", "UV")
            co_.output_items.new("FLOAT", "Mask")
            co_.output_items.new("FLOAT", "Depth")
            tn = t.nodes.new("ShaderNodeTexImage")
            tn.image = img
            tn.interpolation = "Linear"
            tn.extension = "EXTEND"
            sp = t.nodes.new("ShaderNodeSeparateColor")
            for k, n in enumerate((ci, tn, sp, co_)):
                n["zzz_st"] = 1
                n.parent = fr
                n.location = (x + k * 260, y)
            t.links.new(ci.outputs["UV"], tn.inputs[0])
            t.links.new(tn.outputs["Color"], sp.inputs[0])
            t.links.new(sp.outputs[0], co_.inputs["Mask"])
            t.links.new(sp.outputs[1], co_.inputs["Depth"])
            t.links.new(co_.outputs[0], grp.inputs["See Through Map"])
        out[h.name] = hard_px
    return {"brows": [[o.name for o in brow_objs], len(tris)], "rect_m": [round(float(v), 4) for v in (*lo, *size)], "depth": round(depth, 4), "mask_px": out}


groups = {}
for h in hairs:
    groups.setdefault(key(h), []).append(h)
result = {}
if not hairs or not brow_objs or MAIN not in bpy.data.objects:
    result = {"skipped": "no Hair_T, eyebrows or head", "hairs": [o.name for o in hairs]}
for k, hs in groups.items():
    if MAIN not in bpy.data.objects:
        break
    bs = [o for o in brow_objs if key(o) == k] or brow_objs
    img_name = "ZZZ See Through Mask " + AGENT + ("" if k == MAIN else k[len(MAIN):])
    result[k] = bake(hs, bs, bpy.data.objects[k], img_name)
