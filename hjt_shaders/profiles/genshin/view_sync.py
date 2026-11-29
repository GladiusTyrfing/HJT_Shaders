import bpy
from bpy.app.handlers import persistent

INTERVAL = 0.2


def from_projection(p, persp):
    k = abs(p[1][1]) or 1.0
    if persp:
        return {"gi_outline_tan": 1.0 / k, "gi_outline_ortho": 0.0}
    return {"gi_outline_ortho": 1.0, "gi_outline_ortho_h": 1.0 / k}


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
    return scene, from_projection(r3.window_matrix, r3.is_perspective)


def write(scene, vals):
    if not scene or not vals or "gi_outline_tan" not in scene.keys():
        return
    changed = False
    for k, v in vals.items():
        if abs(float(scene.get(k, -1.0)) - v) > 1e-5 * max(1.0, abs(v)):
            scene[k] = v
            changed = True
    if changed:
        scene.update_tag()


def _gi_tick():
    try:
        scene, vals = viewport_values()
        write(scene, vals)
    except Exception:
        pass
    return INTERVAL


@persistent
def _gi_render_pre(scene, *args):
    cam = scene.camera
    if not cam or "gi_outline_tan" not in scene.keys():
        return
    r = scene.render
    dg = bpy.context.evaluated_depsgraph_get()
    p = cam.calc_matrix_camera(dg, x=r.resolution_x, y=r.resolution_y, scale_x=r.pixel_aspect_x,
                               scale_y=r.pixel_aspect_y)
    write(scene, from_projection(p, cam.data.type != "ORTHO"))


def register_extra():
    if not bpy.app.timers.is_registered(_gi_tick):
        bpy.app.timers.register(_gi_tick, first_interval=INTERVAL, persistent=True)
    for h in list(bpy.app.handlers.render_pre):
        if getattr(h, "__name__", "") == "_gi_render_pre":
            bpy.app.handlers.render_pre.remove(h)
    bpy.app.handlers.render_pre.append(_gi_render_pre)


def unregister_extra():
    if bpy.app.timers.is_registered(_gi_tick):
        bpy.app.timers.unregister(_gi_tick)
    for h in list(bpy.app.handlers.render_pre):
        if getattr(h, "__name__", "") == "_gi_render_pre":
            bpy.app.handlers.render_pre.remove(h)
