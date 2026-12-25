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
        if c.exclude:
            continue
        back = was is False
        if subs_on(c, SUBS if back else ("Lights",)):
            changed = True
        if back:
            core.subs_last(c.collection)
    return changed


def _tick():
    if bpy.app.is_job_running("RENDER"):
        return INTERVAL
    try:
        keep_lighting()
    except Exception:
        pass
    try:
        scene, vals = viewport_values()
        write(scene, vals)
    except Exception:
        pass
    try:
        sync_mesh_props()
    except Exception:
        pass
    return INTERVAL


PASS = "ZZZ See Through Pass"
FACE_VL = "ZZZ See Through"
KEEP = ("ZZZ Lighting",)


def _stencil_mat(m):
    if not m or not m.node_tree:
        return False
    return any(n.type == "GROUP" and n.node_tree and (n.node_tree.name == "ZZZ Avatar Standard" or n.node_tree.get("zzz_avatar"))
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
    try:
        sync_mesh_props()
    except Exception:
        pass
    if not scene.camera or "zzz_outline_tan" not in scene.keys():
        return
    write(scene, camera_values(scene))


@persistent
def _frame_pre(scene, *args):
    try:
        sync_mesh_props()
    except Exception:
        pass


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
