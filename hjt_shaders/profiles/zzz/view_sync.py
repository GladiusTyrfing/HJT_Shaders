import bpy
from bpy.app.handlers import persistent

INTERVAL = 0.2
KEYS = ("zzz_outline_tan", "zzz_outline_ortho", "zzz_outline_ortho_h")


def from_projection(p, persp):
    k = abs(p[1][1]) or 1.0
    if persp:
        return {"zzz_outline_tan": 1.0 / k, "zzz_outline_ortho": 0.0}
    return {"zzz_outline_ortho": 1.0, "zzz_outline_ortho_h": 1.0 / k}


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


def sync_face_light(lo=None, fl=None):
    lo = lo or bpy.data.objects.get("ZZZ_Light")
    fl = fl or bpy.data.objects.get(FACE_LIGHT)
    if not lo or not fl or lo.type != "LIGHT" or fl.type != "LIGHT":
        return 0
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
        hv = src.hide_viewport or not on
        hr = src.hide_render or not on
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
    except Exception:
        pass
    return INTERVAL


@persistent
def _render_pre(scene, *args):
    if not scene.camera or "zzz_outline_tan" not in scene.keys():
        return
    write(scene, camera_values(scene))


def register_extra():
    if not bpy.app.timers.is_registered(_tick):
        bpy.app.timers.register(_tick, first_interval=INTERVAL, persistent=True)
    if _render_pre not in bpy.app.handlers.render_pre:
        bpy.app.handlers.render_pre.append(_render_pre)


def unregister_extra():
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    for h in list(bpy.app.handlers.render_pre):
        if getattr(h, "__name__", "") == "_render_pre" and getattr(h, "__module__", "").endswith("view_sync"):
            bpy.app.handlers.render_pre.remove(h)
