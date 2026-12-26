import os

import bpy
import numpy as np

AGENT = globals().get("AGENT", "Ellen")
RES = 1024
agent_col = bpy.data.collections[AGENT]


def roles(o):
    return o.get("zzz_roles", "").split(",")


for o in parts_of(agent_col):
    old = o.modifiers.get("ZZZ Hair Stencil")
    if old:
        o.modifiers.remove(old)
for gname in ("ZZZ Hair Stencil Mask", "ZZZ Hair Stencil Offset"):
    gg = bpy.data.node_groups.get(gname)
    if gg and gg.users == 0:
        bpy.data.node_groups.remove(gg)

MAIN = "ZZZ_Head_" + AGENT


def key(o):
    k = o.get("zzz_head_obj") or MAIN
    return k if k in bpy.data.objects else MAIN


proxies = [o for o in parts_of(agent_col) if "hair_proxy" in roles(o)]
picked = None
forms = globals().get("FORMS", "")
if forms and os.path.exists(forms):
    cfg = read_json(forms, {})
    fm = (cfg.get("forms") or {}).get(str(agent_col.get("zzz_form", "1")))
    if fm:
        picked = next((o for o in agent_col.all_objects if (o.get("hjt_src_name") or o.name) == fm.get("proxy", "")), None)
receivers_all = [o for o in parts_of(agent_col) if "face_sdf" in roles(o)]
faces_all = [o for o in parts_of(agent_col) if "face" in roles(o)]


def is_face(o, i):
    m = o.data.materials[i] if i < len(o.data.materials) else None
    return bool(m) and (m.name == o.get("zzz_face_mat") or face_part(m.name) == "face")


def has_face(o):
    slots = {i for i in range(len(o.data.materials)) if is_face(o, i)}
    return any(p.material_index in slots for p in o.data.polygons)


def bake(face, proxy, head, receivers, name):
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
    hid = proxy.hide_viewport
    proxy.hide_viewport = False
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    inv = head.matrix_world.inverted()

    def head_coords(obj, slot_filter=None):
        ev = obj.evaluated_get(dg)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        m = inv @ ev.matrix_world
        co = np.array([tuple(m @ v.co) for v in me.vertices]).reshape(-1, 3)
        tris = np.array([t.vertices[:] for t in me.loop_triangles
                         if slot_filter is None or slot_filter(obj, t.material_index)]).reshape(-1, 3)
        vr = np.zeros(len(me.vertices), np.float32)
        ca = me.color_attributes.get("Col") or (me.color_attributes[0] if len(me.color_attributes) else None)
        if ca:
            lin = np.array([d.color[0] for d in ca.data], np.float32)
            srgb = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(np.maximum(lin, 0.0), 1 / 2.4) - 0.055)
            if ca.domain == "CORNER":
                idx = np.array([l.vertex_index for l in me.loops])
                np.maximum.at(vr, idx, srgb)
            else:
                vr = srgb
        ev.to_mesh_clear()
        return np.stack([co[:, 0], -co[:, 1], co[:, 2]], 1), tris, vr

    fco, ftri, _ = head_coords(face, is_face)
    pco, ptri, pvr = head_coords(proxy)
    proxy.hide_viewport = hid
    if was_excluded:
        lc.exclude = True
    if not len(ftri):
        return {"skipped": "no triangles use the face material"}
    used = np.unique(ftri)
    center = np.array([0.0, float(fco[used, 1].mean()) - 0.06, float(fco[used, 2].mean()) + 0.02])
    WW, HH = 2 * RES, RES
    import hashlib
    key = hashlib.sha1(np.round(pco, 5).tobytes() + ptri.astype(np.int64).tobytes() + np.round(pvr, 4).tobytes()
                       + np.round(center, 5).tobytes() + str(RES).encode()).hexdigest()[:20]
    cached = bpy.data.images.get(name)
    if cached is not None and cached.get("gs_key") != key:
        cached = None

    if cached is not None:
        img = cached
        fmin, fmax, mean_d = float(img["gs_fmin"]), float(img["gs_fmax"]), float(img["gs_mean"])
        rmin, rmax = fmin, fmax
        cover_px = int(img["gs_px"])
    else:
        def sph(p):
            d = p - center
            r = np.linalg.norm(d, axis=1)
            th = np.arctan2(d[:, 0], d[:, 1])
            ph = np.arcsin(np.clip(d[:, 2] / np.maximum(r, 1e-9), -1.0, 1.0))
            return (th + np.pi) / (2 * np.pi) * WW, (ph + np.pi / 2) / np.pi * HH, r

        sx, sy, sr = sph(pco)
        yy, xx = np.mgrid[0:HH, 0:WW] + 0.5
        rad = np.full((HH, WW), 1e9, np.float32)
        vrm = np.zeros((HH, WW), np.float32)
        for a, b2, c in ptri:
            A, Bv, C = (sx[a], sy[a]), (sx[b2], sy[b2]), (sx[c], sy[c])
            if max(A[0], Bv[0], C[0]) - min(A[0], Bv[0], C[0]) > WW / 2:
                continue
            x0, x1 = int(max(0, min(A[0], Bv[0], C[0]))), int(min(WW - 1, max(A[0], Bv[0], C[0]) + 1))
            y0, y1 = int(max(0, min(A[1], Bv[1], C[1]))), int(min(HH - 1, max(A[1], Bv[1], C[1]) + 1))
            if x1 < x0 or y1 < y0:
                continue
            X, Y = xx[y0:y1 + 1, x0:x1 + 1], yy[y0:y1 + 1, x0:x1 + 1]
            dd = (Bv[1] - C[1]) * (A[0] - C[0]) + (C[0] - Bv[0]) * (A[1] - C[1])
            if abs(dd) < 1e-12:
                continue
            w0 = ((Bv[1] - C[1]) * (X - C[0]) + (C[0] - Bv[0]) * (Y - C[1])) / dd
            w1 = ((C[1] - A[1]) * (X - C[0]) + (A[0] - C[0]) * (Y - C[1])) / dd
            ins = (w0 >= 0) & (w1 >= 0) & (w0 + w1 <= 1)
            rz = sr[a] * w0 + sr[b2] * w1 + sr[c] * (1.0 - w0 - w1)
            vz = pvr[a] * w0 + pvr[b2] * w1 + pvr[c] * (1.0 - w0 - w1)
            cur = rad[y0:y1 + 1, x0:x1 + 1]
            win = ins & (rz < cur)
            rad[y0:y1 + 1, x0:x1 + 1] = np.where(win, rz, cur)
            vrm[y0:y1 + 1, x0:x1 + 1] = np.where(win, vz, vrm[y0:y1 + 1, x0:x1 + 1])
        cover = rad < 1e8
        rmin, rmax = (float(rad[cover].min()) - 0.01, float(rad[cover].max()) + 0.01) if cover.any() else (0.05, 0.2)
        mean_r = float(rad[cover].mean()) if cover.any() else 0.1
        known = np.where(cover, rad, 0.0)
        cnt = cover.astype(np.float32)
        for _ in range(60):
            if cnt.min() > 0:
                break
            s_k = sum(np.roll(np.roll(known * cnt, dy, 0), dx, 1) for dy in (-2, 0, 2) for dx in (-2, 0, 2))
            s_c = sum(np.roll(np.roll(cnt, dy, 0), dx, 1) for dy in (-2, 0, 2) for dx in (-2, 0, 2))
            grow = (cnt == 0) & (s_c > 0)
            known = np.where(grow, s_k / np.maximum(s_c, 1e-6), known)
            cnt = np.where(grow, 1.0, cnt)
        known = np.where(cnt > 0, known, mean_r)
        mask = cover.astype(np.float32)
        acc = np.zeros_like(mask)
        for oy in (-1, 0, 1):
            for ox in (-1, 0, 1):
                acc += np.roll(np.roll(mask, oy, 0), ox, 1)
        mask = acc / 9.0
        fmin, fmax, mean_d = rmin, rmax, mean_r
        old_img = bpy.data.images.get(name)
        if old_img:
            bpy.data.images.remove(old_img)
        img = bpy.data.images.new(name, WW, HH, alpha=False, float_buffer=True)
        rgba = np.ones((HH, WW, 4), np.float32)
        rgba[..., 0] = mask
        rgba[..., 1] = np.clip((known - fmin) / (fmax - fmin), 0.0, 1.0)
        rgba[..., 2] = vrm
        img.pixels.foreach_set(rgba.ravel())
        img.update()
        img.pack()
        img.colorspace_settings.name = "Non-Color"
        img["gs_key"] = key
        img["gs_fmin"] = fmin
        img["gs_fmax"] = fmax
        img["gs_mean"] = mean_d
        cover_px = int(cover.sum())
        img["gs_px"] = cover_px

    linked = []
    for o in receivers:
        o["zzz_hs_on"] = 1.0
        o["zzz_face"] = 1.0
        o["zzz_hs_center"] = (float(center[0]), float(center[1]), float(center[2]))
        o["zzz_hs_drange"] = (fmin, fmax - fmin, 0.0)
        o["zzz_hs_depth"] = mean_d
        o.driver_remove('["zzz_hs_offset"]')
        for k in ("zzz_hs_min", "zzz_hs_size", "zzz_hs_offset"):
            if k in o.keys():
                del o[k]
        o.driver_remove('["zzz_hs_xyz"]')
        if "zzz_hs_xyz" not in o.keys():
            o["zzz_hs_xyz"] = (0.0, 0.0, 0.0)
        o.id_properties_ui("zzz_hs_xyz").update(min=-3.0, max=3.0, soft_min=-3.0, soft_max=3.0, step=1, precision=2)
        if o != face:
            for i in range(3):
                dr = o.driver_add('["zzz_hs_xyz"]', i).driver
                dr.type = "AVERAGE"
                var = dr.variables.new()
                var.type = "SINGLE_PROP"
                var.targets[0].id = face
                var.targets[0].data_path = '["zzz_hs_xyz"][%d]' % i
        for m in o.data.materials:
            if not m or not m.node_tree or m.name in linked:
                continue
            t = m.node_tree
            grp = next((n for n in t.nodes if n.type == "GROUP" and is_avatar_tree(n.node_tree)), None)
            if not grp or "Hair Shadow Map" not in grp.inputs or not grp.inputs["Face"].default_value:
                continue
            for n in [n for n in t.nodes if n.get("zzz_hs")]:
                t.nodes.remove(n)
            x, y = grp.location.x - 700, grp.location.y - 1000
            fr = t.nodes.new("NodeFrame")
            fr.label = "Hair shadow proxy map (head space, sampled by the shader)"
            fr.label_size = 22
            fr["zzz_hs"] = 1
            ci = t.nodes.new("NodeClosureInput")
            co_ = t.nodes.new("NodeClosureOutput")
            ci.pair_with_output(co_)
            co_.input_items.new("VECTOR", "UV")
            co_.output_items.new("FLOAT", "Mask")
            co_.output_items.new("FLOAT", "Depth")
            co_.output_items.new("FLOAT", "Offset")
            tn = t.nodes.new("ShaderNodeTexImage")
            tn.image = img
            tn.interpolation = "Linear"
            tn.extension = "REPEAT"
            sp = t.nodes.new("ShaderNodeSeparateColor")
            for k, n in enumerate((ci, tn, sp, co_)):
                n["zzz_hs"] = 1
                n.parent = fr
                n.location = (x + k * 260, y)
            t.links.new(ci.outputs["UV"], tn.inputs[0])
            t.links.new(tn.outputs["Color"], sp.inputs[0])
            t.links.new(sp.outputs[0], co_.inputs["Mask"])
            t.links.new(sp.outputs[1], co_.inputs["Depth"])
            t.links.new(sp.outputs[2], co_.inputs["Offset"])
            t.links.new(co_.outputs[0], grp.inputs["Hair Shadow Map"])
            linked.append(m.name)

    def main_group(mat):
        return next((n for n in mat.node_tree.nodes if n.type == "GROUP" and is_avatar_tree(n.node_tree)), None)

    main = next((bpy.data.materials[n] for n in linked if face_part(n) == "face"), None)
    CTRL = ("Hair Shadow", "Hair Shadow Screen Space", "Hair Shadow Width")
    if main:
        face["zzz_face_mat"] = main.name
        mg = main_group(main)
        for n in linked:
            m = bpy.data.materials[n]
            grp = main_group(m)
            for sname in CTRL:
                idx = list(grp.inputs).index(grp.inputs[sname])
                path = 'nodes["%s"].inputs[%d].default_value' % (grp.name, idx)
                m.node_tree.driver_remove(path)
                if m == main:
                    continue
                dr = m.node_tree.driver_add(path).driver
                dr.type = "AVERAGE"
                var = dr.variables.new()
                var.type = "SINGLE_PROP"
                var.targets[0].id_type = "MATERIAL"
                var.targets[0].id = main
                var.targets[0].data_path = 'node_tree.nodes["%s"].inputs[%d].default_value' % (mg.name, list(mg.inputs).index(mg.inputs[sname]))
    return {"proxy": proxy.name, "R": [round(float(pvr.min()), 4), round(float(np.median(pvr)), 4), round(float(pvr.max()), 4)], "center": [round(float(v), 4) for v in center], "radius": [round(rmin, 4), round(rmax, 4)],
              "proxy_px": cover_px, "cached": cached is not None, "materials": linked}


result = {}
for k in sorted({key(o) for o in faces_all}, key=lambda k: k != MAIN):
    heads = [o for o in faces_all if key(o) == k]
    face = next((o for o in heads if has_face(o)), heads[0] if heads else None)
    own = [o for o in proxies if key(o) == k]
    if picked is not None and key(picked) == k:
        proxy = picked
    elif own:
        proxy = next((o for o in own if not o.hide_render), own[0])
    elif k == MAIN and proxies:
        proxy = next((o for o in proxies if not o.hide_render), proxies[0])
    else:
        proxy = None
    head = bpy.data.objects.get(k)
    if not face or not proxy or not head:
        result[k] = {"skipped": "no face, proxy or head"}
        continue
    recv = [o for o in receivers_all if key(o) == k]
    img_name = "ZZZ Hair Shadow Map " + AGENT + ("" if k == MAIN else k[len(MAIN):])
    result[k] = bake(face, proxy, head, recv, img_name)
if not result:
    result = {"skipped": "no face, proxy or head"}
