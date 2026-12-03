import os

import bpy
import numpy as np
from mathutils import Vector

AGENT = globals()["AGENT"]
MODEL_DIR = globals()["MODEL_DIR"]
MATS = os.path.join(MODEL_DIR, "Materials")
RES = 256
MASK_TEX = "Avatar_Tex_Appear_Face_Mask"
col = bpy.data.collections[AGENT]
meshes = [o for o in col.objects if o.type == "MESH"]
hairs = [o for o in meshes if o.get("gi_see_through")]
base = lambda o: o.name.split(".")[0]
head = bpy.data.objects.get("GI_Head_" + AGENT)
result = {"skipped": "not a new-generation model (no Pupil mesh)"}
for _m in {m for o in meshes for m in o.data.materials if m and "gi_shell_self" in m}:
    del _m["gi_shell_self"]


def mask_pixels():
    tex = texture_index(MODEL_DIR, DATA)
    path = tex.get(MASK_TEX)
    if not path:
        return None
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.name = "Non-Color"
    w, h = img.size
    return np.array(img.pixels[:], np.float32).reshape(h, w, 4)[..., 0]


def region_tris(o, mpx, axes):
    hp, hr, hu, hf = axes
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    me.calc_loop_triangles()
    mw = ev.matrix_world
    pts = np.array([tuple(mw @ v.co) for v in me.vertices], np.float64)
    rel = pts - np.array(hp)
    s, u, f = rel @ np.array(hr), rel @ np.array(hu), rel @ np.array(hf)
    uv = me.uv_layers.get("UV0") or (me.uv_layers[0] if len(me.uv_layers) else None)
    uv1 = me.uv_layers.get("UV1")
    keep, skin, flo = [], [], []
    for t in me.loop_triangles:
        if base(o) == "Brow":
            flo.append(t.vertices[:])
            continue
        if base(o) in ("Face_Eye", "Face"):
            px = 0.0
            if mpx is not None and uv is not None:
                c = sum((uv.data[li].uv for li in t.loops), Vector((0.0, 0.0))) / 3.0
                hgt, wid = mpx.shape
                px = mpx[min(hgt - 1, max(0, int(c.y * hgt))), min(wid - 1, max(0, int(c.x * wid)))]
            if px < 0.5 or base(o) == "Face":
                skin.append(t.vertices[:])
                continue
            if uv1 is not None and any((uv1.data[li].uv - uv.data[li].uv).length > 1e-4 for li in t.loops):
                flo.append(t.vertices[:])
                continue
        keep.append(t.vertices[:])
    ev.to_mesh_clear()
    return s, u, f, keep, skin, flo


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
    return next((n for n in t.nodes if n.type == "GROUP" and n.node_tree and n.node_tree.name == "GI Character"), None)


def box(m, g, img, label, sockname, tag, dy):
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
    if not g:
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
    og = next((n for n in om.node_tree.nodes if n.type == "GROUP" and n.node_tree and n.node_tree.name == "GI Outline"),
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


def hook_eye(m, eimg, himg, fl, co):
    g = char_group(m)
    if not g:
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
    rel = np.array([tuple(mw @ v.co) for v in me.vertices], np.float64) - np.array(hp)
    s, u, f = rel @ np.array(hr), rel @ np.array(hu), rel @ np.array(hf)
    hm = [bool(m) and base(m).endswith("_Mat_Hair") for m in o.data.materials]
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

if hairs and head:
    face = next(o for o in meshes if "face" in o.get("gi_roles", "").split(","))
    bpy.context.view_layer.update()
    axes = [Vector(face["gi_head_pos"]), Vector(face["gi_head_right"]), Vector(face["gi_head_up"]),
            Vector(face["gi_head_fwd"])]
    mpx = mask_pixels()
    names, parts = [], []
    for o in meshes:
        if base(o) in ("Pupil", "Brow", "Face_Eye", "Face") and not o.hide_viewport:
            names.append(base(o))
            parts.append(region_tris(o, mpx, axes))
    used_s = np.concatenate([p[0][np.unique(np.array(p[3] + p[5]).ravel())] for p in parts if p[3] or p[5]])
    used_u = np.concatenate([p[1][np.unique(np.array(p[3] + p[5]).ravel())] for p in parts if p[3] or p[5]])
    pup = [p for n, p in zip(names, parts) if n == "Pupil" and p[3]]
    plane_f = float(np.mean(pup[0][2])) if pup else float(np.mean(parts[0][2]))
    lo = np.array([used_s.min(), used_u.min()])
    hi = np.array([used_s.max(), used_u.max()])
    pad = (hi - lo) * 0.05
    lo, hi = lo - pad, hi + pad
    size = hi - lo
    EW = int(min(2048, max(256, size[0] / 0.0001)))
    EH = int(min(1024, max(128, size[1] / 0.0001)))
    reg = np.full((EH, EW), -1e9, np.float32)
    flo = np.full((EH, EW), -1e9, np.float32)
    skin = np.full((EH, EW), -1e9, np.float32)
    for n, (s, u, f, tris, sk, fl) in zip(names, parts):
        raster(reg, tris, s, u, lo, size, f)
        raster(skin, sk, s, u, lo, size, f)
        raster(flo, fl, s, u, lo, size, f)
    solid = np.maximum(reg, skin)
    eyes = (reg > -1e8) & (reg >= skin - 0.0005)
    floating = (flo > -1e8) & (flo >= solid - 0.0005)
    mask = (eyes | floating).astype(np.float32)
    valid = (solid > -1e8) | floating
    both = np.maximum(solid, np.where(floating, flo, -1e9))
    dmin = float(both[valid].min()) if valid.any() else plane_f
    drange = max(float(both[valid].max()) - dmin, 1e-4) if valid.any() else 1e-4
    art = np.maximum(np.where(eyes, reg, -1e9), np.where(floating, flo, -1e9))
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
        if base(o) in ("Face", "Face_Eye", "Pupil") and not o.hide_viewport:
            s, u, f, keep, sk, fl = region_tris(o, None, axes)
            raster(fskin, keep + sk + fl, s, u, hlo, hsize, f)
    hit = (cov > -1e8) & (fskin > -1e8) & (cov > fskin + 0.001)
    fmin, frange = 0.0, 1.0
    hrgba = np.zeros((RES, RES, 4), np.float32)
    hrgba[..., 0] = hit
    hrgba[..., 1] = 1.0
    hrgba[..., 3] = 1.0
    himg = new_image("GI Hair Cover " + AGENT, hrgba)
    for o in hairs:
        o["gi_eye_lo"] = (float(lo[0]), float(lo[1]), plane_f)
        o["gi_eye_size"] = (float(size[0]), float(size[1]), 1.0)
        o["gi_eye_depth"] = (dmin, drange, 0.0)
        o["gi_eye_band"] = (rmin, rmax, 0.0)
    hooked, eyes = [], []
    hair_js = ({}, {}, {})
    for m in {m for o in hairs for m in o.data.materials if m and base(m).endswith("_Mat_Hair")}:
        p = os.path.join(MATS, base(m) + ".json")
        hair_js = props(load_json(p)) if os.path.isfile(p) else ({}, {}, {})
        if hook_hair(m, img, hair_js[0], hair_js[1]):
            hooked.append(m.name)
    eye_mats = {m for o in meshes if base(o) in ("Face_Eye", "Pupil") for m in o.data.materials if m}
    for m in eye_mats:
        if hook_eye(m, img, himg, hair_js[0], hair_js[1]):
            eyes.append(m.name)
    for part, mode in (("Face_Eye", 2.0), ("Pupil", 1.0), ("Brow", 1.0)):
        for m in {m for o in meshes if base(o) == part for m in o.data.materials if m}:
            g = char_group(m)
            if g is not None and "Stencil Source" in g.inputs:
                g.inputs["Stencil Source"].default_value = mode
    for o in meshes:
        if any(m in eye_mats for m in o.data.materials):
            o["gi_eye_lo"] = (float(lo[0]), float(lo[1]), plane_f)
            o["gi_eye_size"] = (float(size[0]), float(size[1]), 1.0)
            o["gi_hs_lo"] = (float(hlo[0]), float(hlo[1]), fmin + frange)
            o["gi_hs_size"] = (float(hsize[0]), float(hsize[1]), frange)
    result = {"hairs": [o.name for o in hairs], "materials": hooked, "eye_materials": eyes,
              "mask_px": int(mask.sum()), "hair_px": int(hit.sum()),
              "rect_m": [round(float(v), 4) for v in (*lo, *size)], "plane_f": round(plane_f, 4)}