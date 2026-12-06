import bpy
from bpy.app.handlers import persistent

INTERVAL = 0.2
KEYS = ("zzz_outline_tan", "zzz_outline_ortho", "zzz_outline_ortho_h")


def from_projection(p, persp):
    k = abs(p[1][1]) or 1.0
    aspect = k / (abs(p[0][0]) or 1.0)
    if persp:
        return {"zzz_outline_tan": 1.0 / k, "zzz_outline_ortho": 0.0, "zzz_view_aspect": aspect}
    return {"zzz_outline_ortho": 1.0, "zzz_outline_ortho_h": 1.0 / k, "zzz_view_aspect": aspect}


def viewport_values():
    best = None
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            if area.type != "VIEW_3D":
                continue
            sp = area.spaces.active
            score = 2 if sp.shading.type == "RENDERED" else 1
            if best is None or score > best[0]:
                best = (score, win.scene, sp.region_3d)
    if not best:
        return None, None
    _, scene, r3 = best
    if r3.view_perspective == "CAMERA" and scene.camera:
        return scene, camera_values(scene)
    return scene, from_projection(r3.window_matrix, r3.is_perspective)


def camera_values(scene):
    cam = scene.camera
    r = scene.render
    dg = bpy.context.evaluated_depsgraph_get()
    p = cam.calc_matrix_camera(dg, x=r.resolution_x, y=r.resolution_y, scale_x=r.pixel_aspect_x, scale_y=r.pixel_aspect_y)
    return from_projection(p, cam.data.type != "ORTHO")


def write(scene, vals):
    if not scene or not vals or "zzz_outline_tan" not in scene.keys():
        return
    changed = False
    for k, v in vals.items():
        if abs(float(scene.get(k, -1.0)) - v) > 1e-5 * max(1.0, abs(v)):
            scene[k] = v
            changed = True
    if changed:
        scene.update_tag()


FACE_LIGHT = "ZZZ_Light_Face"
LIGHT_ATTRS = ("color", "energy", "angle", "diffuse_factor", "specular_factor", "volume_factor")


def _val(v):
    return list(v) if hasattr(v, "__len__") and not isinstance(v, str) else v


def copy_light(lo, fl):
    d, fd = lo.data, fl.data
    n = 0
    for a in LIGHT_ATTRS:
        v = _val(getattr(d, a))
        if _val(getattr(fd, a)) != v:
            setattr(fd, a, v)
            n += 1
    for src, dst in ((lo, fl), (d, fd)):
        for k in src.keys():
            if k.startswith("zzz_") and (k not in dst.keys() or _val(dst[k]) != _val(src[k])):
                dst[k] = src[k]
                n += 1
    if fd.use_shadow:
        fd.use_shadow = False
        n += 1
    return n


def sync_char_lights():
    n = 0
    for fl in bpy.data.objects:
        src = fl.get("zzz_face_of")
        if not src or fl.type != "LIGHT":
            continue
        lo = bpy.data.objects.get(src)
        if lo and lo.type == "LIGHT":
            k = copy_light(lo, fl)
            if k:
                fl.data.update_tag()
            n += k
    return n


def sync_face_light(lo=None, fl=None):
    lo = lo or bpy.data.objects.get("ZZZ_Light")
    fl = fl or bpy.data.objects.get(FACE_LIGHT)
    if not lo or not fl or lo.type != "LIGHT" or fl.type != "LIGHT":
        return 0
    fd = fl.data
    n = copy_light(lo, fl)
    fr = fl.light_linking.receiver_collection
    if fr and len(fr.objects):
        ex = lo.light_linking.receiver_collection
        if ex is None:
            ex = bpy.data.collections.get("GS Light Excludes zzz") or bpy.data.collections.new("GS Light Excludes zzz")
            lo.light_linking.receiver_collection = ex
            n += 1
        for o in fr.objects:
            if o.name not in ex.objects:
                ex.objects.link(o)
                n += 1
        for co in ex.collection_objects:
            if co.light_linking.link_state != "EXCLUDE":
                co.light_linking.link_state = "EXCLUDE"
                n += 1
    if n:
        fd.update_tag()
    return n


def sync_outlines(scene=None):
    scene = scene or bpy.context.scene
    on = bool(scene.get("zzz_outline_on", 1)) if scene else True
    layers = list(scene.view_layers) if scene else []
    n = 0
    for h in bpy.data.objects:
        name = h.get("zzz_outline_of")
        if not name:
            continue
        src = h.parent if h.parent and h.parent.name == name else bpy.data.objects.get(name)
        if not src:
            continue
        shown = on or bool(h.get("zzz_backfaces"))
        hv = src.hide_viewport or not shown
        hr = src.hide_render or not shown
        if h.hide_viewport != hv:
            h.hide_viewport = hv
            n += 1
        if h.hide_render != hr:
            h.hide_render = hr
            n += 1
        for vl in layers:
            try:
                want = src.hide_get(view_layer=vl)
                if h.hide_get(view_layer=vl) != want:
                    h.hide_set(want, view_layer=vl)
                    n += 1
            except RuntimeError:
                pass
    return n


def _tick():
    try:
        scene, vals = viewport_values()
        write(scene, vals)
    except Exception:
        pass
    try:
        sync_outlines()
    except Exception:
        pass
    try:
        sync_face_light()
        sync_char_lights()
    except Exception:
        pass
    return INTERVAL


def _speed_curve(root):
    ad = root.animation_data
    if not ad or not ad.action:
        return None
    try:
        from bpy_extras import anim_utils
        cb = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
    except Exception:
        return None
    return next((f for f in (cb.fcurves if cb else ()) if f.data_path == "hjt_fx.speed"), None)


def _integral(fc, f):
    sign = 1.0 if f >= 0 else -1.0
    a = abs(f)
    n = int(a)
    s = lambda x: max(0.0, fc.evaluate(sign * x))
    total = sum((s(i) + s(i + 1)) * 0.5 for i in range(n))
    total += (a - n) * (s(n) + s(a)) * 0.5
    return sign * total


def fx_clock(scene):
    fps = scene.render.fps / (scene.render.fps_base or 1.0)
    f = scene.frame_current + scene.frame_subframe
    for col in bpy.data.collections:
        root = bpy.data.objects.get(col.get("zzz_fx_root", "")) if col.get("zzz_fx_root") else None
        if not root or not root.get("zzz_fx_wired"):
            continue
        fc = _speed_curve(root)
        off = (_integral(fc, f) - f * max(0.0, fc.evaluate(f))) / fps if fc else 0.0
        for o in col.all_objects:
            if o.type == "MESH" and abs(float(o.get("zzz_fx_time_offset", 0.0)) - off) > 1e-6:
                o["zzz_fx_time_offset"] = off
                o.update_tag()


@persistent
def _frame_pre(scene, *args):
    try:
        fx_clock(scene)
    except Exception:
        pass


PASS = "ZZZ See Through Pass"
FACE_VL = "ZZZ See Through"
KEEP = ("ZZZ Lighting",)


def _stencil_mat(m):
    if not m or not m.node_tree:
        return False
    return any(n.type == "GROUP" and n.node_tree and n.node_tree.name == "ZZZ Avatar Standard"
               and "See Through Stencil" in n.inputs and n.inputs["See Through Stencil"].default_value
               for n in m.node_tree.nodes)


def exact_layer(scene):
    fvl = scene.view_layers.get(FACE_VL)
    if fvl is None:
        return 0
    on = int(scene.get("zzz_st_mode", 0)) == 1
    if fvl.use != on:
        fvl.use = on
    if not on:
        return 0
    pc = bpy.data.collections.get(PASS)
    if pc is None:
        pc = bpy.data.collections.new(PASS)
    if pc.name not in scene.collection.children:
        scene.collection.children.link(pc)
    cache = {}
    want = set()
    for o in scene.objects:
        if o.type != "MESH" or o.get("zzz_outline_of") or o.hide_render:
            continue
        for m in o.data.materials:
            if m and m.name not in cache:
                cache[m.name] = _stencil_mat(m)
            if m and cache[m.name]:
                want.add(o)
                break
    for o in scene.objects:
        if o.type == "LIGHT" and o.get("zzz_light_id") and not o.hide_render:
            want.add(o)
    for o in list(pc.objects):
        if o not in want:
            pc.objects.unlink(o)
    for o in want:
        if o.name not in pc.objects:
            pc.objects.link(o)
    for lc in fvl.layer_collection.children:
        ex = lc.collection.name not in (PASS,) + KEEP
        if lc.exclude != ex:
            lc.exclude = ex
    for vl in scene.view_layers:
        if vl == fvl:
            continue
        for lc in vl.layer_collection.children:
            if lc.collection.name == PASS and not lc.exclude:
                lc.exclude = True
    return len(want)


def _exact_flag(scene, value):
    for vl in scene.view_layers:
        if float(vl.get("zzz_st_exact", 0.0)) != value:
            vl["zzz_st_exact"] = value


@persistent
def _render_pre(scene, *args):
    try:
        if int(scene.get("zzz_st_mode", 0)) == 1:
            exact_layer(scene)
            _exact_flag(scene, 1.0)
    except Exception:
        pass
    if not scene.camera or "zzz_outline_tan" not in scene.keys():
        return
    write(scene, camera_values(scene))


@persistent
def _render_done(scene, *args):
    try:
        _exact_flag(scene, 0.0)
    except Exception:
        pass


def register_extra():
    if not bpy.app.timers.is_registered(_tick):
        bpy.app.timers.register(_tick, first_interval=INTERVAL, persistent=True)
    if _render_pre not in bpy.app.handlers.render_pre:
        bpy.app.handlers.render_pre.append(_render_pre)
    if _frame_pre not in bpy.app.handlers.frame_change_pre:
        bpy.app.handlers.frame_change_pre.append(_frame_pre)
    for lst in (bpy.app.handlers.render_complete, bpy.app.handlers.render_cancel):
        if _render_done not in lst:
            lst.append(_render_done)


def unregister_extra():
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    for lst, name in ((bpy.app.handlers.render_pre, "_render_pre"), (bpy.app.handlers.frame_change_pre, "_frame_pre"),
                      (bpy.app.handlers.render_complete, "_render_done"), (bpy.app.handlers.render_cancel, "_render_done")):
        for h in list(lst):
            if getattr(h, "__name__", "") == name and getattr(h, "__module__", "").endswith("view_sync"):
                lst.remove(h)
