import bpy
from bpy.app.handlers import persistent

from ... import core

INTERVAL = 0.2
OUTLINE_MOD = "ZZZ Outline"
KEYS = ("zzz_outline_tan", "zzz_outline_ortho", "zzz_outline_ortho_h")


def from_projection(p, persp):
    k = abs(p[1][1]) or 1.0
    aspect = k / (abs(p[0][0]) or 1.0)
    if persp:
        return {"zzz_outline_tan": 1.0 / k, "zzz_outline_ortho": 0.0, "zzz_view_aspect": aspect}
    return {"zzz_outline_ortho": 1.0, "zzz_outline_ortho_h": 1.0 / k, "zzz_view_aspect": aspect}


BLADES = {3: "TRIANGLE", 4: "SQUARE", 5: "PENTAGON", 6: "HEXAGON", 7: "HEPTAGON", 8: "OCTAGON"}
COMP, SHARP, FOCUS, EYES = "ZZZ Compositor", "ZZZ Sharp Image", "ZZZ Depth Of Field", "ZZZ Exact See Through"
NEARBY = "ZZZ Darkest Nearby"


def put(o, k, v):
    old = getattr(o, k)
    if abs(old - v) > 1e-4 if isinstance(v, float) else old != v:
        setattr(o, k, v)


def focus_values(cam, tan):
    dof, f = cam.data.dof, cam.data.lens / 1000.0
    dist = dof.focus_distance
    if dof.focus_object is not None:
        m = cam.matrix_world
        dist = abs((dof.focus_object.matrix_world.translation - m.translation).dot(m.col[2].xyz.normalized()))
    if cam.data.type == "ORTHO":
        return dist, 1000.0
    return dist, f / max(dof.aperture_fstop, 0.01) / (4.0 * max(tan, 1e-5) * max(dist - f, 1e-4))


def write_focus(scene, looking, render=False):
    t = core.comp_tree(scene, COMP) if scene else None
    nodes = [n for n in (t.nodes.get(SHARP), t.nodes.get(FOCUS)) if n is not None] if t else []
    if len(nodes) < 2:
        return
    cam = scene.camera
    dof = cam.data.dof if looking and cam is not None and cam.type == "CAMERA" else None
    on = dof is not None and dof.use_dof
    jitter = on and render and scene.eevee.use_bokeh_jittered
    on = on and not jitter
    eyes = t.nodes.get(EYES)
    if eyes is not None and "Blurred Passes" in eyes.inputs:
        put(eyes.inputs["Blurred Passes"], "default_value", jitter)
    for n in nodes:
        put(n.inputs["Depth of Field"], "default_value", on)
    blur = nodes[1].node_tree.nodes.get(FOCUS)
    if blur is None:
        return
    put(blur, "mute", not on)
    near = nodes[1].node_tree.nodes.get(NEARBY)
    if near is not None:
        put(near, "mute", not on)
    if on:
        put(blur, "f_stop", min(max(dof.aperture_fstop, 0.01), 128.0))
        put(blur, "blur_max", scene.eevee.bokeh_max_size * 0.5)
        dist, size = focus_values(cam, float(scene.get("zzz_outline_tan", 0.4142)))
        put(nodes[1].inputs["Focus Distance"], "default_value", dist)
        put(nodes[1].inputs["Blur Size"], "default_value", size)
        put(blur, "bokeh", BLADES.get(dof.aperture_blades, "CIRCLE"))
        put(blur, "angle", dof.aperture_rotation)


def view_score(area):
    sp = area.spaces.active
    shade = {"RENDERED": 2, "MATERIAL": 1}.get(sp.shading.type, 0)
    return shade > 0, sp.region_3d.view_perspective == "CAMERA", shade, area.width * area.height


def viewport_values():
    best = None
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            if area.type != "VIEW_3D":
                continue
            sp = area.spaces.active
            score = view_score(area)
            if best is None or score > best[0]:
                best = (score, win.scene, sp.region_3d, sp.shading)
    if not best:
        return None, None, False
    _, scene, r3, shade = best
    cam = r3.view_perspective == "CAMERA" and scene.camera is not None
    vals = camera_values(scene) if cam else from_projection(r3.window_matrix, r3.is_perspective)
    vals["zzz_st_live"] = float(shade.use_compositor == "ALWAYS" or shade.use_compositor == "CAMERA" and cam)
    return scene, vals, cam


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


def _val(v):
    return list(v) if hasattr(v, "__len__") and not isinstance(v, str) else v


MESH_SKIP = ("zzz_light_id", "zzz_face_of", "zzz_template", "zzz_light_dir")
_MESH_KEYS = {}


def light_props(lo):
    out = {}
    for src in (lo.data, lo):
        for k in src.keys():
            if k.startswith("zzz_") and k not in MESH_SKIP:
                out[k] = _val(src[k])
    return out


def sync_mesh_props(force=False):
    lights = {}
    for lo in bpy.data.objects:
        if lo.type == "LIGHT" and lo.get("zzz_light_id") and not lo.get("zzz_face_of"):
            lights[round(float(lo["zzz_light_id"]))] = lo
    todo = {}
    for lid, lo in lights.items():
        p = light_props(lo)
        key = (bpy.data.filepath, lo.name)
        sig = repr(sorted(p.items()))
        if force or _MESH_KEYS.get(key) != sig:
            todo[lid] = p
            _MESH_KEYS[key] = sig
    if not todo:
        return 0
    n = 0
    for o in bpy.data.objects:
        if o.type != "MESH" or "zzz_light_id" not in o.keys():
            continue
        p = todo.get(round(float(o["zzz_light_id"])))
        if p is None:
            continue
        hit = False
        for k, v in p.items():
            if k not in o.keys() or _val(o[k]) != v:
                o[k] = v
                hit = True
        if hit:
            o.update_tag()
            n += 1
    return n


def sync_outlines(scene=None):
    scene = scene or bpy.context.scene
    on = bool(scene.get("zzz_outline_on", 1)) if scene else True
    n = 0
    for o in bpy.data.objects:
        if o.type != "MESH":
            continue
        mod = o.modifiers.get(OUTLINE_MOD)
        if mod is None or mod.type != "NODES":
            continue
        if mod.show_viewport != on:
            mod.show_viewport = on
            n += 1
        if mod.show_render != on:
            mod.show_render = on
            n += 1
    return n


SUBS = ("Lights", "Outlines")
_SHOWN = {}


def model_layers(lc, game="zzz"):
    for c in lc.children:
        if c.collection.get("gs_game") == game:
            yield c
        else:
            yield from model_layers(c, game)


def subs_on(lc, kinds=SUBS):
    off = [s for s in lc.children if s.exclude and s.collection.get("hjt_sub") in kinds]
    for s in off:
        s.exclude = False
    return len(off)


def keep_lighting(name="ZZZ Lighting", game="zzz"):
    root = bpy.context.view_layer.layer_collection
    lights = next((c for c in root.children if c.name == name), None)
    models = list(model_layers(root, game))
    changed = False
    if lights is not None and lights.exclude and any(not c.exclude for c in models):
        lights.exclude = False
        changed = True
    for c in models:
        key = (bpy.data.filepath, c.name)
        was = _SHOWN.get(key)
        _SHOWN[key] = not c.exclude
        core.keep_order(c.collection, not c.exclude)
        if c.exclude:
            continue
        if subs_on(c, SUBS if was is False else ("Lights",)):
            changed = True
    return changed


def _tick():
    if bpy.app.is_job_running("RENDER"):
        return INTERVAL
    try:
        keep_lighting()
    except Exception:
        pass
    try:
        scene, vals, looking = viewport_values()
        write(scene, vals)
        write_focus(scene, looking)
    except Exception:
        pass
    try:
        sync_mesh_props()
    except Exception:
        pass
    return INTERVAL


FACE_VL = "ZZZ See Through"


@persistent
def _render_pre(scene, *args):
    try:
        sync_mesh_props()
    except Exception:
        pass
    if not scene.camera or "zzz_outline_tan" not in scene.keys():
        return
    vals = camera_values(scene)
    vals["zzz_st_live"] = float(scene.render.use_compositing)
    write(scene, vals)
    write_focus(scene, True, True)


@persistent
def _frame_pre(scene, *args):
    try:
        sync_mesh_props()
    except Exception:
        pass


def register_extra():
    if not bpy.app.timers.is_registered(_tick):
        bpy.app.timers.register(_tick, first_interval=INTERVAL, persistent=True)
    if _render_pre not in bpy.app.handlers.render_pre:
        bpy.app.handlers.render_pre.append(_render_pre)
    if _frame_pre not in bpy.app.handlers.frame_change_pre:
        bpy.app.handlers.frame_change_pre.append(_frame_pre)


def unregister_extra():
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    for lst, name in ((bpy.app.handlers.render_pre, "_render_pre"), (bpy.app.handlers.frame_change_pre, "_frame_pre"),
                      (bpy.app.handlers.render_complete, "_render_done"), (bpy.app.handlers.render_cancel, "_render_done")):
        for h in list(lst):
            if getattr(h, "__name__", "") == name and getattr(h, "__module__", "").endswith("view_sync"):
                lst.remove(h)
