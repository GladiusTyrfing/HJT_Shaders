import bpy
from bpy.app.handlers import persistent

from ... import core
from . import shells

INTERVAL = 0.2


def from_projection(p, persp):
    k = abs(p[1][1]) or 1.0
    if persp:
        return {"gi_outline_tan": 1.0 / k, "gi_outline_ortho": 0.0}
    return {"gi_outline_ortho": 1.0, "gi_outline_ortho_h": 1.0 / k}


def rim_nodes(scene):
    t = core.comp_tree(scene, "GI Compositor")
    if t is None:
        return []
    return [n for n in (t.nodes.get("GI Rim Screen"), t.nodes.get("GI See Through Screen")) if n is not None]


def _is_shader(tree):
    from . import is_shader_tree
    return is_shader_tree(tree)


def _model_light(name):
    from . import char_light, light_named
    col = bpy.data.collections.get(name)
    return char_light(col) if col else light_named(name)


def _sat(x):
    return min(1.0, max(0.0, x))


def _shown(head):
    col = bpy.data.collections.get(head.name[len("GI_Head_"):])
    if col is None:
        return head.visible_get()
    return any(o.type == "MESH" and o.visible_get() for o in col.all_objects)


def hair_alpha(scene, head, pos, fwd, persp):
    col = bpy.data.collections.get(head.name[len("GI_Head_"):])
    hair = next((o for o in col.all_objects if o.get("gi_see_through")), None) if col else None
    if hair is None or "gi_head_fwd" not in hair:
        return 0.5
    g = None
    for m in hair.data.materials:
        if m and m.get("gi_hair_see") and m.node_tree:
            g = next((n for n in m.node_tree.nodes if n.type == "GROUP" and _is_shader(n.node_tree)
                      and "Hair Trans Remap Vert" in n.inputs), None)
            if g:
                break
    if g is None:
        return 0.5
    from mathutils import Vector
    hp, hf, hu = Vector(hair["gi_head_pos"]), Vector(hair["gi_head_fwd"]), Vector(hair["gi_head_up"])
    v = (pos - hp).normalized() if persp else -fwd
    vert, hori = g.inputs["Hair Trans Remap Vert"].default_value, g.inputs["Hair Trans Remap Hori"].default_value
    a = _sat(hu.dot(v) * vert[0] - vert[1])
    b = _sat(abs(hu.cross(hf).dot(v)) * hori[0] - hori[1])
    t = (a + (1.0 - a) * b) if hf.dot(v) > 0.0 else 1.0
    if g.inputs["Use Hair Alpha Limitation"].default_value <= 0.5:
        t = 0.0
    htv = g.inputs["Hair Transparent Value"].default_value
    al = htv + (1.0 - htv) * t
    s = float(scene.view_layers[0].get("gi_see_through_strength", scene.get("gi_see_through_strength", 1.0))) \
        if scene.view_layers else float(scene.get("gi_see_through_strength", 1.0))
    return _sat(1.0 - (1.0 - al) * s)


def sync_veil(col, render=False):
    parts = [o for o in col.all_objects if o.type == "MESH"]
    veils = [o for o in parts if any(m and m.get("gi_veil") for m in o.data.materials)]
    if render:
        off = {o for c in [col, *col.children_recursive] if c.hide_render for o in c.all_objects}
        worn = any(not o.hide_render and o not in off for o in veils)
    else:
        worn = any(o.visible_get() for o in veils)
    for o in parts:
        if "gi_veil_on" in o and o["gi_veil_on"] != float(worn):
            o["gi_veil_on"] = float(worn)
            o.update_tag()
    want = "DITHERED" if worn else "BLENDED"
    for m in {m for o in parts for m in o.data.materials if m and m.get("gi_veil_hair")}:
        if m.surface_render_method != want:
            m.surface_render_method = want


def sync_veils(render=False):
    for c in bpy.data.collections:
        if c.get("gi_veiled"):
            sync_veil(c, render)


def sync_hair_masks(scene):
    masks = [h for h in bpy.data.objects if h.get("gi_hair_mask_of")]
    if not masks:
        return
    several = len(core.shown_games(scene)) > 1
    for h in masks:
        src = shells.shell_source(h)
        mod = next((m for m in h.modifiers if m.type == "NODES"), None)
        if mod is None:
            continue
        seen = several and src is not None and src.visible_get()
        if mod.show_viewport != seen:
            mod.show_viewport = seen
        if mod.show_render != several:
            mod.show_render = several


def rim_values(scene, cam_to_world, persp, half_h):
    pos = cam_to_world.translation
    right = cam_to_world.col[0].xyz.normalized()
    up = cam_to_world.col[1].xyz.normalized()
    fwd = -cam_to_world.col[2].xyz.normalized()
    heads = [o for o in scene.objects if o.name.startswith("GI_Head_") and _shown(o)]
    heads = heads or [o for o in scene.objects if o.name.startswith("GI_Head_") and o.visible_get()]
    heads = heads or [o for o in scene.objects if o.name.startswith("GI_Head_")]
    if persp and heads:
        d = min(max((o.matrix_world.translation - pos).dot(fwd), 0.05) for o in heads)
    else:
        d = half_h / 0.41421
    near = min(heads, key=lambda o: (o.matrix_world.translation - pos).length) if heads else None
    model = near.name[len("GI_Head_"):] if near else None
    sun = (model and _model_light(model)) or bpy.data.objects.get("GI_Light")
    if sun is None:
        lr, lu, back = 0.0, 0.5, 0.5
    else:
        L = sun.matrix_world.col[2].xyz.normalized()
        lr, lu = L.dot(right), L.dot(up)
        back = (L.x * fwd.x + L.y * fwd.y) * 0.5 + 0.5
    ha = hair_alpha(scene, near, pos, fwd, persp) if near else 0.5
    return {"Depth": d, "Light Right": lr, "Light Up": lu, "Back Light": back, "View Half Height": half_h,
            "Ortho": 0.0 if persp else 1.0, "Hair Alpha": ha}


def write_rim(scene, vals):
    if not vals:
        return
    for n in rim_nodes(scene):
        for k, v in vals.items():
            s = n.inputs.get(k)
            if s is not None and abs(s.default_value - v) > 1e-4:
                s.default_value = v


BLADES = {3: "TRIANGLE", 4: "SQUARE", 5: "PENTAGON", 6: "HEXAGON", 7: "HEPTAGON", 8: "OCTAGON"}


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
    t = core.comp_tree(scene, "GI Compositor")
    nodes = [n for n in (t.nodes.get("GI Sharp Image"), t.nodes.get("GI Depth Of Field")) if n is not None] if t else []
    if len(nodes) < 2:
        return
    cam = scene.camera
    dof = cam.data.dof if looking and cam is not None and cam.type == "CAMERA" else None
    on = dof is not None and dof.use_dof and not (render and scene.eevee.use_bokeh_jittered)
    for n in nodes:
        put(n.inputs["Depth of Field"], "default_value", on)
    blur = nodes[1].node_tree.nodes.get("GI Depth Of Field")
    if blur is None:
        return
    put(blur, "mute", not on)
    if on:
        put(blur, "f_stop", min(max(dof.aperture_fstop, 0.01), 128.0))
        put(blur, "blur_max", scene.eevee.bokeh_max_size * 0.5)
        dist, size = focus_values(cam, float(scene.get("gi_outline_tan", 0.4142)))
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
                best = (score, win.scene, sp.region_3d)
    if not best:
        return None, None, None, False
    scene, r3 = best[1], best[2]
    if r3.view_perspective == "CAMERA" and scene.camera:
        vals, rim = camera_values(scene)
        return scene, vals, rim, True
    k = abs(r3.window_matrix[1][1]) or 1.0
    rim = rim_values(scene, r3.view_matrix.inverted(), r3.is_perspective, 1.0 / k)
    return scene, from_projection(r3.window_matrix, r3.is_perspective), rim, False


def camera_values(scene):
    cam = scene.camera
    r = scene.render
    dg = bpy.context.evaluated_depsgraph_get()
    p = cam.calc_matrix_camera(dg, x=r.resolution_x, y=r.resolution_y, scale_x=r.pixel_aspect_x,
                               scale_y=r.pixel_aspect_y)
    persp = cam.data.type != "ORTHO"
    return from_projection(p, persp), rim_values(scene, cam.matrix_world, persp, 1.0 / (abs(p[1][1]) or 1.0))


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


def model_layers(lc, game="genshin"):
    for c in lc.children:
        if c.collection.get("gs_game") == game:
            yield c
        else:
            yield from model_layers(c, game)


def keep_lighting(name="GI Lighting", game="genshin"):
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
        for s in c.children:
            sub = s.collection.get("hjt_sub")
            if s.exclude and (sub == "Lights" or (sub and was is False)):
                s.exclude = False
                changed = True
    return changed


_SHOWN = {}
_BLOOM_SEEN = [None]


def refresh_old_bloom():
    g = bpy.data.node_groups.get("GI Bloom")
    if g is None or g.library is not None or g.session_uid == _BLOOM_SEEN[0]:
        return False
    _BLOOM_SEEN[0] = g.session_uid
    if not any(n.bl_idname == "CompositorNodeScale" and n.inputs["Type"].default_value == "Absolute" for n in g.nodes):
        return False
    from . import run
    run("build_rim.py", ONLY_BLOOM=True)
    return True


def _gi_tick():
    if bpy.app.is_job_running("RENDER"):
        return INTERVAL
    try:
        refresh_old_bloom()
    except Exception:
        pass
    try:
        keep_lighting()
    except Exception:
        pass
    try:
        sync_veils()
    except Exception:
        pass
    try:
        sync_hair_masks(bpy.context.scene)
    except Exception:
        pass
    try:
        scene, vals, rim, looking = viewport_values()
        write(scene, vals)
        write_rim(scene, rim)
        write_focus(scene, looking)
    except Exception:
        pass
    return INTERVAL


@persistent
def _gi_render_pre(scene, *args):
    sync_veils(True)
    sync_hair_masks(scene)
    if not scene.camera or "gi_outline_tan" not in scene.keys():
        return
    vals, rim = camera_values(scene)
    write(scene, vals)
    write_rim(scene, rim)
    write_focus(scene, True, True)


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
