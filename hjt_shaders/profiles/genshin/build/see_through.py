import json
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

AGENT = globals()["AGENT"]
MODEL_DIR = globals()["MODEL_DIR"]
MATS = os.path.join(MODEL_DIR, "Materials")
RES = 256
MASK_TEX = "Avatar_Tex_Appear_Face_Mask"
col = bpy.data.collections[AGENT]
meshes = [o for o in model_objs(col) if o.type == "MESH"]
hairs = [o for o in meshes if o.get("gi_see_through")]
veils = [o for o in meshes if any(m and m.get("gi_veil") for m in o.data.materials)]
base = part_name
head = bpy.data.objects.get("GI_Head_" + AGENT)
result = {"skipped": "no see-through in the game data (no eye mask on the face, no hair alpha limit)"}
for _m in {m for o in meshes for m in o.data.materials if m and "gi_shell_self" in m}:
    del _m["gi_shell_self"]
for _m in {m for o in meshes for m in o.data.materials if m and "gi_veil_hair" in m}:
    del _m["gi_veil_hair"]
for _o in [o for o in meshes if "gi_veil_on" in o]:
    del _o["gi_veil_on"]
if "gi_veiled" in col:
    del col["gi_veiled"]


def linked_mask():
    for o in meshes:
        if head_part(o) not in ("Face_Eye", "Face"):
            continue
        for m in o.data.materials:
            g = char_group(m) if m and m.node_tree else None
            s = g.inputs.get("Eye Mask") if g else None
            if s is not None and s.is_linked and s.links[0].from_node.type == "TEX_IMAGE" and s.links[0].from_node.image:
                return s.links[0].from_node.image
    return None


def mask_pixels():
    img = linked_mask()
    if img is None:
        tex = texture_index(MODEL_DIR, DATA)
        path = tex.get(MASK_TEX) or next((p for k, p in sorted(tex.items())
                                          if k.startswith("Avatar_Tex_Appear_Face") and k.endswith("_Mask")), None)
        if not path:
            return None
        img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.name = "Non-Color"
    w, h = img.size
    return np.array(img.pixels[:], np.float32).reshape(h, w, 4)[..., 0]


def region_tris(o, mpx, axes, masked):
    hp, hr, hu, hf = axes
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    me.calc_loop_triangles()
    mw = ev.matrix_world
    pts = np.array([tuple(mw @ v.co) for v in me.vertices], np.float64).reshape(-1, 3)
    rel = pts - np.array(hp)
    s, u, f = rel @ np.array(hr), rel @ np.array(hu), rel @ np.array(hf)
    uv = me.uv_layers.get("UV0") or (me.uv_layers[0] if len(me.uv_layers) else None)
    uv1 = me.uv_layers.get("UV1")
    keep, skin, flo, cand = [], [], [], []
    for t in me.loop_triangles:
        if head_part(o) == "Brow":
            flo.append(t.vertices[:])
            continue
        if head_part(o) in ("Face_Eye", "Face"):
            if not masked or mpx is None or uv is None:
                skin.append(t.vertices[:])
                continue
            if uv1 is not None and any((uv1.data[li].uv - uv.data[li].uv).length > 1e-4 for li in t.loops):
                flo.append(t.vertices[:])
                continue
            cand.append((t.vertices[:], [tuple(uv.data[li].uv) for li in t.loops]))
            continue
        keep.append(t.vertices[:])
    ev.to_mesh_clear()
    return s, u, f, keep, skin, flo, cand


def raster_masked(reg, skin, cand, s, u, f, lo, size, mpx):
    RH, RW = reg.shape
    MH, MW = mpx.shape
    px = np.stack([(s - lo[0]) / size[0] * RW, (u - lo[1]) / size[1] * RH], 1)
    for (a, b2, c), uvs in cand:
        A, Bv, C = px[a], px[b2], px[c]
        x0, x1 = int(max(0, min(A[0], Bv[0], C[0]))), int(min(RW - 1, max(A[0], Bv[0], C[0]) + 1))
        y0, y1 = int(max(0, min(A[1], Bv[1], C[1]))), int(min(RH - 1, max(A[1], Bv[1], C[1]) + 1))
        if x1 < x0 or y1 < y0:
            continue
        Y, X = np.mgrid[y0:y1 + 1, x0:x1 + 1] + 0.5
        dd = (Bv[1] - C[1]) * (A[0] - C[0]) + (C[0] - Bv[0]) * (A[1] - C[1])
        if abs(dd) < 1e-12:
            continue
        w0 = ((Bv[1] - C[1]) * (X - C[0]) + (C[0] - Bv[0]) * (Y - C[1])) / dd
        w1 = ((C[1] - A[1]) * (X - C[0]) + (A[0] - C[0]) * (Y - C[1])) / dd
        w2 = 1.0 - w0 - w1
        ins = (w0 >= -0.01) & (w1 >= -0.01) & (w2 >= -0.01)
        dep = f[a] * w0 + f[b2] * w1 + f[c] * w2
        ux = uvs[0][0] * w0 + uvs[1][0] * w1 + uvs[2][0] * w2
        uy = uvs[0][1] * w0 + uvs[1][1] * w1 + uvs[2][1] * w2
        mv = mpx[np.clip((uy * MH).astype(int), 0, MH - 1), np.clip((ux * MW).astype(int), 0, MW - 1)]
        sub = (slice(y0, y1 + 1), slice(x0, x1 + 1))
        reg[sub] = np.maximum(reg[sub], np.where(ins & (mv >= 0.5), dep, -1e9))
        skin[sub] = np.maximum(skin[sub], np.where(ins & (mv < 0.5), dep, -1e9))


def raster(mask, tris, s, u, lo, size, f=None):
    RH, RW = mask.shape
    px = np.stack([(s - lo[0]) / size[0] * RW, (u - lo[1]) / size[1] * RH], 1)
    for a, b2, c in tris:
        A, Bv, C = px[a], px[b2], px[c]
        x0, x1 = int(max(0, min(A[0], Bv[0], C[0]))), int(min(RW - 1, max(A[0], Bv[0], C[0]) + 1))
        y0, y1 = int(max(0, min(A[1], Bv[1], C[1]))), int(min(RH - 1, max(A[1], Bv[1], C[1]) + 1))
        if x1 < x0 or y1 < y0:
            continue
        Y, X = np.mgrid[y0:y1 + 1, x0:x1 + 1] + 0.5
        dd = (Bv[1] - C[1]) * (A[0] - C[0]) + (C[0] - Bv[0]) * (A[1] - C[1])
        if abs(dd) < 1e-12:
            continue
        w0 = ((Bv[1] - C[1]) * (X - C[0]) + (C[0] - Bv[0]) * (Y - C[1])) / dd
        w1 = ((C[1] - A[1]) * (X - C[0]) + (A[0] - C[0]) * (Y - C[1])) / dd
        ins = (w0 >= -0.01) & (w1 >= -0.01) & (w0 + w1 <= 1.01)
        val = ins.astype(np.float32) if f is None else np.where(
            ins, f[a] * w0 + f[b2] * w1 + f[c] * (1.0 - w0 - w1), -1e9)
        mask[y0:y1 + 1, x0:x1 + 1] = np.maximum(mask[y0:y1 + 1, x0:x1 + 1], val)


def upsample(c, H, W):
    h, w = c.shape
    y = np.clip((np.arange(H) + 0.5) / 2.0 - 0.5, 0, h - 1)
    x = np.clip((np.arange(W) + 0.5) / 2.0 - 0.5, 0, w - 1)
    y0, x0 = np.floor(y).astype(int), np.floor(x).astype(int)
    y1, x1 = np.minimum(y0 + 1, h - 1), np.minimum(x0 + 1, w - 1)
    fy, fx = (y - y0)[:, None], (x - x0)[None, :]
    top = c[y0][:, x0] * (1 - fx) + c[y0][:, x1] * fx
    bot = c[y1][:, x0] * (1 - fx) + c[y1][:, x1] * fx
    return top * (1 - fy) + bot * fy


def fill(v, m):
    H, W = v.shape
    if H <= 1 and W <= 1:
        return np.where(m > 0.5, v, 0.0)
    H2, W2 = (H + 1) // 2, (W + 1) // 2
    vp = np.zeros((H2 * 2, W2 * 2), np.float64)
    mp = np.zeros((H2 * 2, W2 * 2), np.float64)
    vp[:H, :W] = np.where(m > 0.5, v, 0.0)
    mp[:H, :W] = m > 0.5
    vs = vp.reshape(H2, 2, W2, 2).sum((1, 3))
    ms = mp.reshape(H2, 2, W2, 2).sum((1, 3))
    cv = np.where(ms > 0, vs / np.maximum(ms, 1e-9), 0.0)
    c = fill(cv, (ms > 0).astype(np.float64))
    return np.where(m > 0.5, v, upsample(c, H, W))


def dilate(m, rx, ry):
    out = m.astype(np.float32)
    for r, ax in ((rx, 1), (ry, 0)):
        acc = out.copy()
        n = out.shape[ax]
        for k in range(1, min(r, n - 1) + 1):
            if ax == 1:
                acc[:, k:] = np.maximum(acc[:, k:], out[:, :-k])
                acc[:, :-k] = np.maximum(acc[:, :-k], out[:, k:])
            else:
                acc[k:] = np.maximum(acc[k:], out[:-k])
                acc[:-k] = np.maximum(acc[:-k], out[k:])
        out = acc
    return out


def char_group(m):
    t = m.node_tree
    return next((n for n in t.nodes if n.type == "GROUP" and is_shader_tree(n.node_tree)), None)


def box(m, g, img, label, sockname, tag, dy):
    if sockname not in g.inputs:
        return
    t = m.node_tree
    for n in [n for n in t.nodes if n.get(tag)]:
        t.nodes.remove(n)
    fr = t.nodes.new("NodeFrame")
    fr.label = label
    fr.label_size = 18
    fr.shrink = True
    ci = t.nodes.new("NodeClosureInput")
    cout = t.nodes.new("NodeClosureOutput")
    ci.pair_with_output(cout)
    cout.input_items.new("VECTOR", "UV")
    cout.output_items.new("RGBA", "Color")
    cout.output_items.new("FLOAT", "Alpha")
    tn = t.nodes.new("ShaderNodeTexImage")
    tn.image = img
    tn.interpolation = "Linear"
    tn.extension = "CLIP"
    x, y = g.location.x - 900, g.location.y - 1900 - dy
    for k, n in enumerate((fr, ci, tn, cout)):
        n[tag] = 1
        if n is not fr:
            n.parent = fr
            n.location = (x + (k - 1) * 220, y)
    t.links.new(ci.outputs["UV"], tn.inputs[0])
    t.links.new(tn.outputs["Color"], cout.inputs["Color"])
    t.links.new(tn.outputs["Alpha"], cout.inputs["Alpha"])
    t.links.new(cout.outputs[0], g.inputs[sockname])


def hook_hair(m, img, fl, co):
    g = char_group(m)
    if not g or "See Through" not in g.inputs:
        return False
    box(m, g, img, "See-through eye-region mask (head space, sampled by the shader)", "See Through Mask", "gi_st", 0)
    g.inputs["See Through"].default_value = True
    m["gi_feat"] = ",".join(sorted(set(m.get("gi_feat", "").split(",")) - {""} | {"See Through"}))
    g.inputs["Hair Transparent Value"].default_value = fl.get("_HairTransparentValue", 0.5)
    g.inputs["Use Hair Alpha Limitation"].default_value = fl.get("_UseHairAlphaLimitation", 0.0)
    g.inputs["Use Hair Alpha Mask"].default_value = fl.get("_UseHairAlphaMask", 0.0)
    hori = co.get("_HairTransRemapHori", {"b": 5.0, "a": 4.0})
    vert = co.get("_HairTransRemapVert", {"b": 1.5385, "a": 0.0})
    g.inputs["Hair Trans Remap Hori"].default_value = (hori["b"], hori["a"], 0.0)
    g.inputs["Hair Trans Remap Vert"].default_value = (vert["b"], vert["a"], 0.0)
    m.surface_render_method = "BLENDED"
    m.use_transparency_overlap = False
    om = bpy.data.materials.get(m.get("gi_outline_mat", ""))
    og = next((n for n in om.node_tree.nodes if n.type == "GROUP" and n.node_tree and n.node_tree.name.split(" + ")[0] == "GI Outline"),
              None) if om and om.node_tree else None
    if og is not None and "Outline Shell" in g.inputs:
        g.inputs["Outline Shell"].default_value = True
        for s in og.inputs:
            k = "Shell " + s.name
            if k in g.inputs and hasattr(s, "default_value"):
                try:
                    g.inputs[k].default_value = s.default_value
                except (TypeError, ValueError):
                    pass
        out = next((n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if out is not None:
            m.node_tree.links.new(g.outputs["Displacement"], out.inputs["Displacement"])
        m.displacement_method = "DISPLACEMENT"
        m["gi_shell_self"] = 1
    return True


def veil_node(objs):
    names = [m.name for o in objs for m in o.data.materials if m and m.get("gi_veil")]
    for o in objs:
        names += [x for pair in json.loads(o.get("gi_extra_passes", "[]")) for x in pair]
    for m in [bpy.data.materials[n] for n in names if n in bpy.data.materials]:
        g = next((n for n in m.node_tree.nodes if n.type == "GROUP" and "Veil Eye Alpha" in n.inputs), None) if m.node_tree else None
        if g is not None:
            return m, g
    return None, None


VEIL_LINKS = (("gi_veil_skin", "Veil Distance Fade", "Veil Alpha", "Veil Distance Alpha"),
              ("gi_veil_eye", "Veil Eye Distance Fade", "Veil Eye Alpha", "Veil Eye Distance Alpha"),
              ("gi_veil_skin_range", None, None, "Veil Distance Range"),
              ("gi_veil_eye_range", None, None, "Veil Eye Distance Range"))


def link_veil(objs, veil_objs):
    for o in objs:
        for k, *_ in VEIL_LINKS:
            o.driver_remove('["%s"]' % k)
            if k in o:
                del o[k]
    m, g = veil_node(veil_objs)
    if g is None:
        return []
    path = lambda name, i=None: 'node_tree.nodes["%s"].inputs[%d].default_value%s' % (
        bpy.utils.escape_identifier(g.name), g.inputs.find(name), "" if i is None else "[%d]" % i)
    done = []
    for o in objs:
        for k, fade, flat, vec in VEIL_LINKS:
            o[k] = (0.0, 0.0, 0.0)
            for i in range(2):
                d = o.driver_add('["%s"]' % k, i).driver
                d.type = "SCRIPTED"
                for vn, p in (("v", path(vec, i)),) + ((("f", path(fade)), ("a", path(flat))) if fade else ()):
                    var = d.variables.new()
                    var.name = vn
                    var.type = "SINGLE_PROP"
                    var.targets[0].id_type = "MATERIAL"
                    var.targets[0].id = m
                    var.targets[0].data_path = p
                d.expression = "v if f else a" if fade else "v"
        done.append(o.name)
    return done


def hook_eye(m, eimg, himg, fl, co):
    g = char_group(m)
    if not g or "Hair Shadow Extrusion" not in g.inputs:
        return False
    box(m, g, eimg, "Eye-region mask (head space)", "See Through Mask", "gi_st", 0)
    box(m, g, himg, "Hair coverage + depth map (head space) for the hair shadow", "Hair Cover Map", "gi_hs", 380)
    g.inputs["Hair Shadow"].default_value = True
    m["gi_feat"] = ",".join(sorted(set(m.get("gi_feat", "").split(",")) - {""} | {"Hair Shadow"}))
    g.inputs["Hair Shadow Extrusion"].default_value = fl.get("_HairShadowExtrusion", 1.0)
    g.inputs["Hair Shadow Light Shift"].default_value = fl.get("_HairShadowLightShift", 0.0)
    sh = co.get("_HairShadowStencilShift", {"r": 0.0, "g": 0.0})
    vr = co.get("_HairShadowVerticalRemap", {"b": 1.0, "a": 0.0})
    g.inputs["Hair Shadow Stencil Shift"].default_value = (sh["r"], sh["g"], 0.0)
    g.inputs["Hair Shadow Vertical Remap"].default_value = (vr["b"], vr["a"], 0.0)
    return True


def hair_tris(o, axes):
    hp, hr, hu, hf = axes
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    me.calc_loop_triangles()
    mw = ev.matrix_world
    rel = np.array([tuple(mw @ v.co) for v in me.vertices], np.float64).reshape(-1, 3) - np.array(hp)
    s, u, f = rel @ np.array(hr), rel @ np.array(hu), rel @ np.array(hf)
    hm = [bool(m) and bool(m.get("gi_hair_see")) for m in o.data.materials]
    tris = [t.vertices[:] for t in me.loop_triangles if t.material_index < len(hm) and hm[t.material_index]]
    ev.to_mesh_clear()
    return s, u, f, tris


def new_image(name, rgba):
    old = bpy.data.images.get(name)
    if old:
        bpy.data.images.remove(old)
    img = bpy.data.images.new(name, rgba.shape[1], rgba.shape[0], alpha=True, float_buffer=True)
    img.alpha_mode = "CHANNEL_PACKED"
    img.pixels.foreach_set(rgba.ravel())
    img.update()
    img.pack()
    img.colorspace_settings.name = "Non-Color"
    return img

names, parts, used = [], [], []
face = next((o for o in meshes if "face" in o.get("gi_roles", "").split(",") and "gi_head_pos" in o), None)
if (hairs or veils) and head:
    result = {"skipped": "the face parts are deleted or hidden"}
if (hairs or veils) and head and face:
    bpy.context.view_layer.update()
    axes = [Vector(face["gi_head_pos"]), Vector(face["gi_head_right"]), Vector(face["gi_head_up"]),
            Vector(face["gi_head_fwd"])]
    mpx = mask_pixels()
    eye_mats = {m for o in meshes if head_part(o) == "Face_Eye" for m in o.data.materials if m}
    heads = [o for o in meshes if head_part(o) in ("Pupil", "Brow", "Face_Eye", "Face") and not o.hide_viewport]
    lids = [kb for o in heads if head_part(o) == "Face_Eye" and o.data.shape_keys
            for kb in o.data.shape_keys.key_blocks if kb.name.endswith("_Default")]

    def head_parts():
        return [head_part(o) for o in heads], [
            region_tris(o, mpx, axes, head_part(o) == "Face_Eye" or any(m in eye_mats for m in o.data.materials if m)) for o in heads]

    def pupil_shown():
        area = []
        for o in heads:
            s, u, f, k, sk, fl, _ = region_tris(o, None, axes, False)
            area.append((head_part(o) == "Pupil", s, u, f, k + sk + fl))
        pup = [a for a in area if a[0] and a[4]]
        if not pup:
            return 0
        ps, pu = np.concatenate([a[1] for a in pup]), np.concatenate([a[2] for a in pup])
        plo = np.array([ps.min(), pu.min()])
        psize = np.maximum(np.array([ps.max(), pu.max()]) - plo, 1e-6)
        grid = {k: np.full((128, 256), -1e9, np.float32) for k in (True, False)}
        for k, s, u, f, tr in area:
            raster(grid[k], tr, s, u, plo, psize, f)
        return int(((grid[True] > -1e8) & (grid[True] >= grid[False] - 0.0005)).sum())

    poses = []
    keep_lids = [kb.value for kb in lids]
    try:
        shown = []
        for v in ((1.0, 0.0) if lids else (None,)):
            for kb in lids:
                kb.value = v
            bpy.context.view_layer.update()
            shown.append(pupil_shown() if lids else 0)
            if not poses or shown[0] < shown[1] * 0.5:
                poses.append(head_parts())
    finally:
        for kb, v in zip(lids, keep_lids):
            kb.value = v
        bpy.context.view_layer.update()
    names = [n for ns, _ in poses for n in ns]
    parts = [p for _, ps in poses for p in ps]

    def mask_at(uvs):
        hgt, wid = mpx.shape
        return any(mpx[min(hgt - 1, max(0, int(y * hgt))), min(wid - 1, max(0, int(x * wid)))] >= 0.5
                   for x, y in uvs)

    for p in parts:
        vs = list(p[3]) + list(p[5]) + [t for t, uvs in p[6] if mpx is not None and mask_at(uvs)]
        if vs:
            used.append((p, np.unique(np.array(vs).ravel())))
if used:
    used_s = np.concatenate([p[0][ix] for p, ix in used])
    used_u = np.concatenate([p[1][ix] for p, ix in used])
    pup = [p for n, p in zip(names, parts) if n == "Pupil" and p[3]]
    plane_f = float(np.mean(pup[0][2])) if pup else float(np.mean(next(p[2] for p in parts if len(p[2]))))
    lo = np.array([used_s.min(), used_u.min()])
    hi = np.array([used_s.max(), used_u.max()])
    pad = (hi - lo) * 0.05
    lo, hi = lo - pad, hi + pad
    size = hi - lo
    EW = int(min(2048, max(256, size[0] / 0.0001)))
    EH = int(min(1024, max(128, size[1] / 0.0001)))
    solid = np.full((EH, EW), -1e9, np.float32)
    art = np.full((EH, EW), -1e9, np.float32)
    eyes, floating = np.zeros((EH, EW), bool), np.zeros((EH, EW), bool)
    for ns, ps in poses:
        reg = np.full((EH, EW), -1e9, np.float32)
        flo = np.full((EH, EW), -1e9, np.float32)
        skin = np.full((EH, EW), -1e9, np.float32)
        for n, (s, u, f, tris, sk, fl, cd) in zip(ns, ps):
            raster(reg, tris, s, u, lo, size, f)
            raster(skin, sk, s, u, lo, size, f)
            raster(flo, fl, s, u, lo, size, f)
            if cd:
                raster_masked(reg, skin, cd, s, u, f, lo, size, mpx)
        near = np.maximum(reg, skin)
        ey = (reg > -1e8) & (reg >= skin - 0.0005)
        fo = (flo > -1e8) & (flo >= near - 0.0005)
        art = np.maximum(art, np.maximum(np.where(ey, reg, -1e9), np.where(fo, flo, -1e9)))
        solid = np.maximum(solid, near)
        eyes |= ey
        floating |= fo
    mask = (eyes | floating).astype(np.float32)
    valid = (solid > -1e8) | floating
    both = np.maximum(solid, np.where(floating, art, -1e9))
    dmin = float(both[valid].min()) if valid.any() else plane_f
    drange = max(float(both[valid].max()) - dmin, 1e-4) if valid.any() else 1e-4
    sheet = fill(np.where(mask > 0.5, art, dmin), mask.astype(np.float64)) if (mask > 0.5).any() \
        else np.full_like(skin, dmin)
    rmin = float(both[mask > 0.5].min()) - 0.002 if (mask > 0.5).any() else dmin
    rmax = float(both[mask > 0.5].max()) + 0.002 if (mask > 0.5).any() else dmin + drange
    rgba = np.zeros((EH, EW, 4), np.float32)
    rgba[..., 0] = eyes
    rgba[..., 1] = dilate(mask > 0.5, int(0.001 / (size[0] / EW)) + 1, int(0.001 / (size[1] / EH)) + 1)
    rgba[..., 2] = (sheet - dmin) / drange
    rgba[..., 3] = floating
    img = new_image("GI Eye Region " + AGENT, rgba)
    hlo = lo - np.array([0.01, 0.0])
    hsize = size + np.array([0.02, 0.025])
    cov = np.full((RES, RES), -1e9, np.float32)
    for o in hairs:
        s, u, f, tris = hair_tris(o, axes)
        raster(cov, tris, s, u, hlo, hsize, f)
    fskin = np.full((RES, RES), -1e9, np.float32)
    for o in meshes:
        if head_part(o) in ("Face", "Face_Eye", "Pupil") and not o.hide_viewport:
            s, u, f, keep, sk, fl, _ = region_tris(o, None, axes, False)
            raster(fskin, keep + sk + fl, s, u, hlo, hsize, f)
    hit = (cov > -1e8) & (fskin > -1e8) & (cov > fskin + 0.001)
    fmin, frange = 0.0, 1.0
    hrgba = np.zeros((RES, RES, 4), np.float32)
    hrgba[..., 0] = hit
    hrgba[..., 1] = 1.0
    hrgba[..., 3] = 1.0
    himg = new_image("GI Hair Cover " + AGENT, hrgba)
    for o in hairs + veils:
        o["gi_eye_lo"] = (float(lo[0]), float(lo[1]), plane_f)
        o["gi_eye_size"] = (float(size[0]), float(size[1]), 1.0)
        o["gi_eye_depth"] = (dmin, drange, 0.0)
        o["gi_eye_band"] = (rmin, rmax, 0.0)
    hooked, eyes = [], []
    veiled = link_veil([o for o in meshes if head_part(o) in ("Face", "Face_Eye", "Pupil", "Brow")], veils)
    hair_js = ({}, {}, {})
    for m in {m for o in hairs for m in o.data.materials if m and m.get("gi_hair_see")}:
        p = os.path.join(MATS, base(m) + ".json")
        hair_js = props(load_json(p)) if os.path.isfile(p) else ({}, {}, {})
        if hook_hair(m, img, hair_js[0], hair_js[1]):
            hooked.append(m.name)
            if veils:
                m["gi_veil_hair"] = 1
    if veils:
        for o in hairs + [x for x in meshes if head_part(x) in ("Face", "Face_Eye", "Pupil", "Brow")]:
            o["gi_veil_on"] = -1.0
        col["gi_veiled"] = 1
        view_sync.sync_veil(col)
    eye_mats = {m for o in meshes if head_part(o) in ("Face_Eye", "Pupil") for m in o.data.materials if m}
    for m in eye_mats:
        if hook_eye(m, img, himg, hair_js[0], hair_js[1]):
            eyes.append(m.name)
    for part, mode in (("Face", 3.0), ("Face_Eye", 2.0), ("Pupil", 1.0), ("Brow", 1.0)):
        for m in {m for o in meshes if head_part(o) == part for m in o.data.materials if m}:
            g = char_group(m)
            if g is not None and "Stencil Source" in g.inputs:
                brow_mask = part == "Brow" and "Eye Mask" in g.inputs and g.inputs["Eye Mask"].is_linked
                g.inputs["Stencil Source"].default_value = 2.0 if brow_mask else mode
    for o in meshes:
        if any(m in eye_mats for m in o.data.materials):
            o["gi_eye_lo"] = (float(lo[0]), float(lo[1]), plane_f)
            o["gi_eye_size"] = (float(size[0]), float(size[1]), 1.0)
            o["gi_hs_lo"] = (float(hlo[0]), float(hlo[1]), fmin + frange)
            o["gi_hs_size"] = (float(hsize[0]), float(hsize[1]), frange)
    result = {"poses": len(poses), "hairs": [o.name for o in hairs], "materials": hooked, "eye_materials": eyes, "veils": veiled,
              "mask_px": int(mask.sum()), "hair_px": int(hit.sum()),
              "rect_m": [round(float(v), 4) for v in (*lo, *size)], "plane_f": round(plane_f, 4)}