import datetime
import os
import re
from collections import Counter

import bpy

from . import core, fx_kit, logs, reports

V = reports._val
NEAR = 0.01
BIGGEST = 8
STORED = ("outline_tan", "outline_ortho", "outline_ortho_h")
SUBDIVIDE = {"SUBSURF", "MULTIRES", "REMESH", "TRIANGULATE", "SOLIDIFY", "DECIMATE", "ARRAY", "MIRROR", "BEVEL"}


def _plural(n, word):
    return "%d %s%s" % (n, word, "" if n == 1 else "s")


def _close(a, b, part=NEAR):
    return abs(a - b) <= part * max(abs(a), abs(b), 1e-6)


def _read(st, p):
    v = getattr(st, p.identifier)
    if p.type == "ENUM" and p.is_enum_flag:
        return sorted(v)
    return V(v)


def _rna(st):
    out = []
    for p in st.bl_rna.properties:
        if p.type in ("POINTER", "COLLECTION"):
            continue
        try:
            out.append("%s=%s" % (p.identifier, _read(st, p)))
        except Exception:
            continue
    return out


def _label(p, c):
    fn = getattr(p, "model_label", None)
    return (fn(c) if fn else "") or c.name


def _prefix_of(p):
    return getattr(p, "GROUP_PREFIX", p.ID.upper() + " ").strip().lower() + "_"


def _head(p, c):
    name = getattr(p, "HEAD_PREFIX", "")
    o = bpy.data.objects.get(name + c.name) if name else None
    if o is not None:
        return o.matrix_world.translation.copy()
    for a in c.all_objects:
        if a.type != "ARMATURE" or not a.pose:
            continue
        pb = next((b for b in a.pose.bones if re.search(r"(^|[ _.\-])head$", b.name, re.IGNORECASE)), None)
        if pb is not None:
            return a.matrix_world @ pb.head
    return None


def _depth(cam, point):
    m = cam.matrix_world
    return (point - m.translation).dot(-m.col[2].xyz.normalized())


def _projection(scene, cam):
    r = scene.render
    return cam.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(), x=r.resolution_x, y=r.resolution_y,
                                  scale_x=r.pixel_aspect_x, scale_y=r.pixel_aspect_y)


def _view_values(matrix, persp):
    k = 1.0 / (abs(matrix[1][1]) or 1.0)
    return {"outline_tan": k, "outline_ortho": 0.0} if persp else {"outline_ortho": 1.0, "outline_ortho_h": k}


def _stored(ctx):
    sc, out = ctx["scene"], []
    for p in dict.fromkeys(m["p"] for m in ctx["models"]):
        pre = _prefix_of(p)
        vals = {k: float(sc[pre + k]) for k in STORED if pre + k in sc.keys()}
        if "outline_tan" in vals:
            out.append((p, vals))
    return out


def _fits(stored, real):
    return all(k in stored and (_close(stored[k], v) if v else abs(stored[k]) < 1e-6) for k, v in real.items())


def _viewports(context):
    out = []
    for win in context.window_manager.windows:
        for area in win.screen.areas:
            if area.type == "VIEW_3D":
                out.append((win, area, area.spaces.active))
    return out


def _models(context, chains):
    out = []
    for p, c in core.models():
        view, render = reports._model_blocks(c, chains)
        out.append({"p": p, "c": c, "label": _label(p, c), "view": view, "render": render, "shown": not view or not render})
    return out


def _summary(ctx):
    add, sc, models = ctx["add"], ctx["scene"], ctx["models"]
    seen = [m for m in models if m["shown"]]
    add("Models: %d, shown %d%s" % (len(models), len(seen), (": " + reports._names("%s (%s)" % (m["label"], m["p"].NAME) for m in seen)) if seen else ""))
    add("Camera: %s" % (sc.camera.name if sc.camera else "NONE"))
    add("Render: %s, %d x %d at %d%%" % (sc.render.engine, sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage))
    kinds = Counter(o.type for o in sc.objects)
    add("Objects: %d (%s)" % (len(sc.objects), ", ".join("%s %d" % (k.lower(), n) for k, n in kinds.most_common())))
    add("Materials: %d | images: %d | shader groups: %d" % (len(bpy.data.materials), len(bpy.data.images), len(bpy.data.node_groups)))
    add("Scenes in the file: %s" % reports._names(s.name + (" (this report)" if s == sc else "") for s in bpy.data.scenes))
    if models:
        add("For one model in full detail, press the page button next to its name in the model list (Character Report)")


def _camera(ctx):
    add, warn, sc, cam = ctx["add"], ctx["warn"], ctx["scene"], ctx["scene"].camera
    marks = [m for m in sc.timeline_markers if m.camera]
    if marks:
        add("Markers that switch the camera: %s" % reports._names("frame %d -> %s" % (m.frame, m.camera.name) for m in sorted(marks, key=lambda m: m.frame)))
    if cam is None:
        add("This scene has no active camera")
        warn.append("The scene has no active camera: renders do not start")
        return
    if cam.type != "CAMERA":
        add("The active camera is not a camera object: %s [%s]" % (cam.name, cam.type))
        return
    d = cam.data
    add("Active camera: %s%s" % (cam.name, "" if cam.visible_get() else "  (hidden)"))
    size = "scale %s" % V(d.ortho_scale) if d.type == "ORTHO" else "lens %s mm" % V(d.lens)
    add("    type %s | %s | sensor %s, %s x %s mm | shift %s, %s | clip %s to %s" % (
        d.type, size, d.sensor_fit, V(d.sensor_width), V(d.sensor_height), V(d.shift_x), V(d.shift_y), V(d.clip_start), V(d.clip_end)))
    scale = V(cam.matrix_world.to_scale())
    add("    place %s | rotation (degrees) %s%s%s" % (
        V(cam.matrix_world.translation), [round(a * 57.29578, 2) for a in cam.matrix_world.to_euler()],
        "" if all(_close(x, 1.0) for x in scale) else " | scale %s" % scale, " | parent %s" % cam.parent.name if cam.parent else ""))
    if len(cam.constraints):
        add("    constraints: %s" % reports._names("%s [%s]%s" % (c.name, c.type, " off" if c.mute else "") for c in cam.constraints))
    heads = [(m, _depth(cam, h)) for m, h in ((m, _head(m["p"], m["c"])) for m in ctx["models"] if m["shown"]) if h is not None]
    for m, z in heads:
        add("    distance to the head of %s: %s m%s" % (m["label"], V(z), "  (behind the camera)" if z < 0 else ""))
        if z > d.clip_end or 0 < z < d.clip_start:
            warn.append("%s is outside the camera's clip range (%s to %s m), so it is cut off" % (m["label"], V(d.clip_start), V(d.clip_end)))
    f = d.dof
    if not f.use_dof:
        add("    depth of field: off")
    else:
        focus = f.focus_distance
        if f.focus_object is not None:
            pb = f.focus_object.pose.bones.get(f.focus_subtarget) if f.focus_subtarget and f.focus_object.pose else None
            at = f.focus_object.matrix_world @ pb.head if pb else f.focus_object.matrix_world.translation
            focus = _depth(cam, at)
        add("    depth of field: ON | f-stop %s | focus at %s m%s | blades %d, rotation %s, ratio %s" % (
            V(f.aperture_fstop), V(focus), " on %s%s" % (f.focus_object.name, " bone " + f.focus_subtarget if f.focus_subtarget else "") if f.focus_object else "",
            f.aperture_blades, V(f.aperture_rotation), V(f.aperture_ratio)))
        front = [(abs(z - focus), m, z) for m, z in heads if z > 0]
        if front:
            off, m, z = min(front, key=lambda x: x[0])
            if off > 0.25 * z:
                warn.append("Depth of field is on and the focus is %s m %s the head of %s, so the model can look blurred" % (
                    V(off), "behind" if focus > z else "in front of", m["label"]))
    rest = [o for o in sc.objects if o.type == "CAMERA" and o != cam]
    if rest:
        add("Other cameras: %s" % reports._names("%s (%s)" % (o.name, "ortho" if o.data.type == "ORTHO" else "%s mm" % V(o.data.lens)) for o in rest))


def _views(ctx):
    add, warn, sc = ctx["add"], ctx["warn"], ctx["scene"]
    stored = _stored(ctx)
    for p, vals in stored:
        add("Values %s uses for its outlines: %s" % (p.NAME, "; ".join("%s=%s" % (k, round(v, 5)) for k, v in vals.items())))
    cam_real = None
    if sc.camera and sc.camera.type == "CAMERA":
        cam_real = _view_values(_projection(sc, sc.camera), sc.camera.data.type != "ORTHO")
        add("Values of the active camera: %s" % "; ".join("%s=%s" % (k, round(v, 5)) for k, v in cam_real.items()))
    views = _viewports(ctx["context"])
    if not views:
        add("No 3D viewport is open")
    effects = [e for e in sc.compositor_effects if e.node_group]
    used = {m["p"] for m in ctx["models"] if m["shown"]}
    for i, (win, area, sp) in enumerate(views, 1):
        r3, sh = sp.region_3d, sp.shading
        look = r3.view_perspective == "CAMERA"
        local = sp.camera if sp.use_local_camera else None
        add("Viewport %d: %s | %s | %d x %d px%s" % (
            i, sh.type, "camera view" if look else "free view, " + ("perspective" if r3.is_perspective else "orthographic"), area.width, area.height,
            "" if win.scene == sc else " | scene %s" % win.scene.name))
        add("    lens %s mm | clip %s to %s | compositor %s | own camera: %s%s%s" % (
            V(sp.lens), V(sp.clip_start), V(sp.clip_end), sh.use_compositor, local.name if local else "no",
            " | local view (only some objects shown)" if sp.local_view else "", " | render region on" if sp.use_render_border else ""))
        if sh.type == "MATERIAL":
            add("    scene lights %s, scene world %s" % ("on" if sh.use_scene_lights else "OFF", "on" if sh.use_scene_world else "off"))
        elif sh.type == "RENDERED":
            add("    scene lights %s, scene world %s, pass %s" % ("on" if sh.use_scene_lights_render else "OFF", "on" if sh.use_scene_world_render else "off", sh.render_pass))
        if sh.type not in ("MATERIAL", "RENDERED") or win.scene != sc or not used:
            continue
        lit = sh.use_scene_lights if sh.type == "MATERIAL" else sh.use_scene_lights_render
        if not lit:
            warn.append("Viewport %d: Scene Lights is off in its shading menu, so models are not lit by their own light" % i)
        if effects and (sh.use_compositor == "DISABLED" or sh.use_compositor == "CAMERA" and not look):
            warn.append("Viewport %d: its compositor is off, so bloom, final colours and see-through hair can be missing there" % i)
        if look and local is not None and local != sc.camera:
            warn.append("Viewport %d looks through its own camera %s, not the scene's camera" % (i, local.name))
        real = cam_real if look else _view_values(r3.window_matrix, r3.is_perspective)
        for p, vals in stored:
            if p not in used or not real:
                continue
            fits = _fits(vals, real)
            add("    %s outlines are %s this view" % (p.NAME, "set for" if fits else "NOT set for"))
            if not fits:
                warn.append("Viewport %d: %s outlines have the wrong width there, they are set for another view" % (i, p.NAME))


def _model_scale(m):
    arms = [o for o in m["c"].all_objects if o.type == "ARMATURE"]
    wgt = core.rig_widgets(m["c"])
    parts = [o for o in m["c"].all_objects if o.type == "MESH" and o not in wgt and not reports._first(o, reports._prefixes(), "outline_of")]
    return arms, parts


def _model_list(ctx):
    add, warn, pf = ctx["add"], ctx["warn"], ctx["pf"]
    if not ctx["models"]:
        add("No model of the add-on is in this file")
    for m in ctx["models"]:
        p, c = m["p"], m["c"]
        why = ", ".join(dict.fromkeys(x for x in (m["view"], m["render"]) if x))
        state = "shown" if not why else ("HIDDEN by " if not m["shown"] else "partly hidden: ") + why
        add("%s  [%s]  %s" % (m["label"], p.NAME, state))
        if c.name != m["label"]:
            add("    collection: %s" % c.name)
        arms, parts = _model_scale(m)
        for o in arms or parts[:1]:
            s = V(o.matrix_world.to_scale())
            act = o.animation_data.action if o.animation_data else None
            add("    %s %s: world scale %s, place %s%s" % ("rig" if reports._is_rig(o) else o.type.lower(), o.name, s, V(o.matrix_world.translation),
                                                          ", action " + act.name if act else ""))
            if not (_close(s[0], s[1]) and _close(s[1], s[2])):
                warn.append("%s: %s is scaled unevenly (%s), which bends shading and rigs" % (m["label"], o.name, s))
            elif not _close(s[0], 1.0):
                warn.append("%s: %s has a world scale of %s instead of 1, so outlines, shadows and depth of field can look different" % (m["label"], o.name, s[0]))
        odd = [o for o in parts if arms and not all(_close(a, b, 0.02) for a, b in zip(o.matrix_world.to_scale(), arms[0].matrix_world.to_scale()))]
        if odd:
            add("    parts with another scale than the armature: %s" % reports._names("%s %s" % (o.name, V(o.matrix_world.to_scale())) for o in odd))
        off = [o for o in parts if o.hide_viewport and o.hide_render]
        outl = [o for o in c.all_objects if reports._first(o, pf, "outline_of")]
        on = [o for o in outl if any(md.show_viewport for md in o.modifiers)]
        add("    parts %d (%d switched off), %d vertices | outlines %d (%d on)" % (
            len(parts), len(off), sum(len(o.data.vertices) for o in parts if o not in off), len(outl), len(on)))
        heavy = ["%s %s%s" % (o.name, md.type, " (levels %d / render %d)" % (md.levels, md.render_levels) if md.type == "SUBSURF" else "")
                 for o in parts for md in o.modifiers if md.type in SUBDIVIDE]
        if heavy:
            add("    added modifiers: %s" % reports._names(heavy))
        bits = []
        if hasattr(p, "char_light"):
            lo = p.char_light(c)
            bits.append("own light: %s" % (lo.name if lo else "NONE"))
            if lo is None and m["shown"]:
                warn.append("%s has no light of its own: press Rebuild" % m["label"])
        if hasattr(p, "env_on"):
            bits.append("ENV lights %s" % ("on" if p.env_on(c) else "off"))
        if hasattr(p, "STATUS_KEY") and c.get(p.STATUS_KEY):
            bits.append("status effect %s" % c[p.STATUS_KEY])
        bits.append("rig: %s" % ("yes" if any(reports._is_rig(o) for o in arms) else "no"))
        md = c.get("gs_model_dir", "")
        bits.append("model folder %s" % ("found" if md and os.path.isdir(md) else "MISSING" if md else "not set"))
        if md and not os.path.isdir(md) and m["shown"]:
            warn.append("%s: its model folder is not on this PC, so Rebuild cannot read its files" % m["label"])
        add("    " + " | ".join(bits))
        if m["shown"]:
            warn += ["%s: %s" % (m["label"], x) for x in reports._ask(reports._hooks(p), "report_checks", (), c)]


def _render(ctx):
    add, warn, sc = ctx["add"], ctx["warn"], ctx["scene"]
    r, vs, ours = sc.render, sc.view_settings, bool(ctx["models"])
    add("Engine %s | %d x %d at %d%% | pixel aspect %s, %s | %s fps" % (
        r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage, V(r.pixel_aspect_x), V(r.pixel_aspect_y), V(r.fps / (r.fps_base or 1.0))))
    add("Frames %d to %d, now %d | film transparent %s | render compositor %s | simplify %s" % (
        sc.frame_start, sc.frame_end, sc.frame_current, r.film_transparent, r.use_compositing,
        "ON (viewport level %d, render level %d)" % (r.simplify_subdivision, r.simplify_subdivision_render) if r.use_simplify else "off"))
    add("Colour: display %s | view transform %s | look %s | exposure %s | gamma %s%s%s" % (
        sc.display_settings.display_device, vs.view_transform, vs.look, V(vs.exposure), V(vs.gamma), " | curves on" if vs.use_curve_mapping else "",
        " | white balance on" if vs.use_white_balance else ""))
    add("EEVEE: " + "; ".join(x for x in _rna(sc.eevee) if not x.startswith("gi_")))
    if ours and "EEVEE" not in r.engine:
        warn.append("The render engine is %s, but the game shaders only work in EEVEE" % r.engine)
    if ours and (vs.view_transform != "Standard" or vs.look != "None"):
        warn.append("Colour management is %s / %s, but the game shaders are made for Standard / None" % (vs.view_transform, vs.look))
    if ours and (not _close(vs.exposure + 1.0, 1.0, 1e-4) or not _close(vs.gamma, 1.0, 1e-4)):
        warn.append("Colour management changes the picture: exposure %s, gamma %s" % (V(vs.exposure), V(vs.gamma)))
    for vl in sc.view_layers:
        passes = [p.identifier[9:] for p in vl.bl_rna.properties if p.identifier.startswith("use_pass_") and getattr(vl, p.identifier)]
        add("View layer %s%s: passes %s" % (vl.name, "" if vl.use else " (not rendered)", ", ".join(passes) or "none"))
        if len(vl.aovs):
            add("    AOVs: %s" % ", ".join("%s (%s)%s" % (a.name, a.type.lower(), "" if a.is_valid else " NOT VALID") for a in vl.aovs))
        vals = ["%s=%s" % (k, V(vl[k])) for k in sorted(vl.keys()) if k.startswith(ctx["pf"])]
        if vals:
            add("    values: %s" % "; ".join(vals))
        if vl.material_override:
            add("    material override: %s" % vl.material_override.name)
            warn.append("View layer %s replaces every material with %s (Material Override)" % (vl.name, vl.material_override.name))
    vals = ["%s=%s" % (k, V(sc[k])) for k in sorted(sc.keys()) if k.startswith(ctx["pf"]) and not isinstance(sc[k], bpy.types.ID) and len(str(V(sc[k]))) < 80]
    if vals:
        add("Game values of the scene: %s" % "; ".join(vals))


def _tree_faults(t):
    bad = ["%s -> %s" % (x.from_node.name, x.to_node.name) for x in t.links if not x.is_valid]
    lost = [n.name for n in t.nodes if n.bl_idname == "NodeUndefined" or n.type == "GROUP" and n.node_tree is None]
    return bad, lost


def _compositor(ctx):
    add, warn, sc = ctx["add"], ctx["warn"], ctx["scene"]
    effects = list(sc.compositor_effects)
    if not effects:
        add("No compositor effects")
    elif not sc.render.use_compositing:
        warn.append("The compositor is off for renders (Output > Post Processing), so renders miss bloom and final colours")
    for i, e in enumerate(effects, 1):
        t = e.node_group
        add("%d. %s: %s | renders %s, viewport %s" % (i, e.name, t.name if t else "NO NODE GROUP", "on" if e.enable_for_render else "OFF",
                                                       "on" if e.enable_for_preview else "OFF"))
        if t is None:
            warn.append("Compositor effect %s has no node group" % e.name)
            continue
        if e.enable_for_render != e.enable_for_preview:
            warn.append("Compositor effect %s is on in only one of viewport and renders, so they look different" % e.name)
        out = next((n for n in t.nodes if n.type == "GROUP_OUTPUT" and n.is_active_output), None)
        if out is None or not any(s.is_linked for s in out.inputs):
            warn.append("Compositor effect %s has nothing connected to its output" % e.name)
        muted = [n.label or n.name for n in t.nodes if n.mute]
        if muted:
            add("    muted nodes: %s" % reports._names(muted))
        for n in t.nodes:
            if n.type == "GROUP" and n.node_tree:
                vals = ["%s=%s" % (s.name, V(s.default_value)) for s in n.inputs if not s.is_linked and hasattr(s, "default_value")]
                add("    %s: %s" % (n.node_tree.name, "; ".join(vals) or "no values of its own"))
    have = {e.node_group.name for e in effects if e.node_group}
    for p in dict.fromkeys(m["p"] for m in ctx["models"] if m["shown"]):
        name = (getattr(p, "POST", None) or {}).get("compositor", "")
        if name and name not in have:
            add("%s has no compositor effect in this scene (%s)" % (p.NAME, name))


def _list_text(lst):
    if lst is None:
        return "everything"
    put, out = [], []
    for c, s in zip(lst.children, lst.collection_children):
        (out if s.light_linking.link_state == "EXCLUDE" else put).append(c.name)
    for o, s in zip(lst.objects, lst.collection_objects):
        (out if s.light_linking.link_state == "EXCLUDE" else put).append(o.name)
    if put:
        return "only " + reports._names(put) + (", not " + reports._names(out) if out else "")
    return "everything except " + reports._names(out) if out else "everything (the list is empty)"


def _light_line(add, o, whose):
    d = o.data
    size = {"SUN": "angle %s" % V(getattr(d, "angle", 0.0)), "AREA": "size %s" % V(getattr(d, "size", 0.0))}.get(d.type, "radius %s" % V(getattr(d, "shadow_soft_size", 0.0)))
    add("%s  [%s, %s]%s" % (o.name, d.type.lower(), whose, "" if o.visible_get() else "  (off)"))
    add("    strength %s%s | colour %s%s | %s | shadow %s | rotation (degrees) %s" % (
        V(d.energy), ", exposure %s" % V(d.exposure) if d.exposure else "", V(d.color), ", %d K" % d.temperature if d.use_temperature else "", size,
        "on" if d.use_shadow else "off", [round(a * 57.29578, 1) for a in o.matrix_world.to_euler()]))
    k = o.light_linking
    add("    lights %s | shadows from %s" % (_list_text(k.receiver_collection), _list_text(k.blocker_collection)))


def _lights(ctx):
    add, warn, sc = ctx["add"], ctx["warn"], ctx["scene"]
    own = {m["p"].char_light(m["c"]): m for m in ctx["models"] if hasattr(m["p"], "char_light")}
    templates = {getattr(p, "LIGHT_NAME", "") for p in core.profiles()}
    lights = [o for o in sc.objects if o.type == "LIGHT"]
    for o in sorted(lights, key=lambda o: (o not in own, o.name)):
        m = own.get(o)
        _light_line(add, o, "own light of %s" % m["label"] if m else "template, lights nothing itself" if o.name in templates else "added by you")
        if m is None or not m["shown"]:
            continue
        lst = o.light_linking.receiver_collection
        if not o.visible_get():
            warn.append("The own light of %s is switched off or hidden" % m["label"])
        elif o.data.energy <= 0.0:
            warn.append("The own light of %s has a strength of 0" % m["label"])
        if lst is None or m["c"] not in [lst, *lst.children_recursive]:
            warn.append("The own light of %s is not linked to only this model: press Rebuild" % m["label"])
    if not lights:
        add("No lights in this scene")
    w = sc.world
    if w is None:
        add("World: none")
        return
    add("World: %s" % w.name)
    for n in w.node_tree.nodes if w.node_tree else ():
        if n.type == "BACKGROUND":
            add("    background: colour %s, strength %s" % tuple("<linked>" if s.is_linked else V(s.default_value) for s in n.inputs[:2]))
        elif n.type == "TEX_ENVIRONMENT":
            add("    picture: %s" % reports._image_line(n.image))


def _materials(ctx):
    add, warn, pf = ctx["add"], ctx["warn"], ctx["pf"]
    users = {}
    for o in bpy.data.objects:
        for m in {s.material for s in o.material_slots if s.material}:
            users.setdefault(m, []).append(o)
    ours, rest, idle = {}, [], 0
    for m in bpy.data.materials:
        n = reports._shader_node(m)
        if n is not None or any(k.startswith(pf) for k in m.keys()):
            ours.setdefault(n.node_tree.name if n else "no shader node", []).append((m, n))
        elif m in users:
            rest.append(m)
        else:
            idle += 1
    for shader in sorted(ours):
        add("%s  (%s)" % (shader, _plural(len(ours[shader]), "material")))
        for m, n in sorted(ours[shader], key=lambda x: x[0].name):
            us = users.get(m, [])
            nodes = list(m.node_tree.nodes) if m.node_tree else []
            lost = [x.label or x.name for x in nodes if x.type == "TEX_IMAGE" and (x.image is None or "MISSING" in reports._image_line(x.image))]
            bad, gone = _tree_faults(m.node_tree) if m.node_tree else ([], [])
            extra = ["%s %s" % (k, reports._first(m, pf, k)) for k in ("role", "feat", "stages") if reports._first(m, pf, k)]
            add("    %s | %s | used by %s | %d nodes%s%s" % (
                m.name, m.surface_render_method, reports._names([o.name for o in us][:3]) + (" and %d more" % (len(us) - 3) if len(us) > 3 else "") if us else "nothing",
                len(nodes), (" | " + " | ".join(extra)) if extra else "", "" if fx_kit.fx_on(m) else " | effects switched off"))
            for what, names in (("missing textures", lost), ("broken links", bad), ("missing node groups", gone)):
                if names:
                    add("        %s: %s" % (what, reports._names(names)))
                    if us:
                        warn.append("%s: %s (%s)" % (m.name, what, reports._names(names)))
            drv = reports._broken_drivers(m.node_tree)
            if drv:
                add("        broken drivers: %s" % reports._names(drv))
                warn.append("%s has %s" % (m.name, _plural(len(drv), "broken driver")))
    if rest:
        add("Materials that are not from the add-on (%d): %s" % (len(rest), ", ".join("%s (%s)" % (m.name, _plural(len(users[m]), "object")) for m in rest)))
    if idle:
        add("Other materials no object uses: %d" % idle)
    groups = reports._group_prefixes()
    twins = [t.name for t in bpy.data.node_groups if t.name.startswith(groups) and re.search(r"\.\d{3}$", t.name) and bpy.data.node_groups.get(t.name[:-4])]
    if twins:
        add("Shader groups that exist twice: %s" % reports._names(twins))
        warn.append("%s in the file twice (usually from appending): press Merge Duplicate Shader Groups under Utilities" % _plural(len(twins), "shader group"))
    for t in bpy.data.node_groups:
        bad, gone = _tree_faults(t)
        if bad or gone:
            add("Shader group %s: %s" % (t.name, "; ".join(x for x in ("broken links " + reports._names(bad) if bad else "", "missing nodes " + reports._names(gone) if gone else "") if x)))
            if t.name.startswith(groups):
                warn.append("Shader group %s is damaged: press Force Rebuild under Utilities" % t.name)


def _others(ctx):
    add, warn, sc = ctx["add"], ctx["warn"], ctx["scene"]
    mine = {o for m in ctx["models"] for o in m["c"].all_objects}
    rest = [o for o in sc.objects if o not in mine and o.type not in ("LIGHT", "CAMERA")]
    add("Objects that are not part of a model: %d%s" % (len(rest), " (%s)" % ", ".join("%s %d" % (k.lower(), n) for k, n in Counter(o.type for o in rest).most_common()) if rest else ""))
    meshes = sorted((o for o in rest if o.type == "MESH"), key=lambda o: -len(o.data.vertices))
    for o in meshes[:BIGGEST]:
        mods = ["%s%s" % (md.type, "" if md.show_viewport else " (off)") for md in o.modifiers]
        add("    %s: %d vertices%s%s" % (o.name, len(o.data.vertices), " | modifiers " + reports._names(mods) if mods else "", "" if o.visible_get() else " | hidden"))
    if len(meshes) > BIGGEST:
        add("    and %d smaller meshes" % (len(meshes) - BIGGEST))
    inst = [o for o in rest if o.instance_type == "COLLECTION" and o.instance_collection]
    if inst:
        add("Collection instances: %s" % reports._names("%s -> %s" % (o.name, o.instance_collection.name) for o in inst))
    found = []
    for kind in (bpy.data.objects, bpy.data.meshes, bpy.data.armatures, bpy.data.cameras, bpy.data.lights, bpy.data.scenes, bpy.data.worlds, bpy.data.shape_keys, bpy.data.node_groups):
        for x in kind:
            bad = reports._broken_drivers(x)
            if bad:
                found.append("%s (%s)" % (x.name, reports._names(bad)))
    if found:
        add("Broken drivers: %s" % "; ".join(found[:20]))
        warn.append("%s with broken drivers: %s" % (_plural(len(found), "item"), reports._names(x.split(" (")[0] for x in found)))


def _file(ctx):
    add, warn, d = ctx["add"], ctx["warn"], bpy.data
    saved = bool(d.filepath) and os.path.isfile(d.filepath)
    add("File: %s%s | last saved with Blender %s" % (
        os.path.basename(d.filepath) if d.filepath else "not saved yet", ", %.1f MB" % (os.path.getsize(d.filepath) / 1048576.0) if saved else "",
        ".".join(map(str, d.version)) if saved else "-"))
    add("Unsaved changes: %s" % ("yes" if ctx["dirty"] else "no"))
    for lib in d.libraries:
        ok = os.path.isfile(bpy.path.abspath(lib.filepath))
        add("Linked file: %s%s" % (os.path.basename(lib.filepath.replace("\\", "/")), "" if ok else "  MISSING"))
        if not ok:
            warn.append("Linked file %s is missing" % os.path.basename(lib.filepath.replace("\\", "/")))
    lost = [i.name for i in d.images if i.source in ("FILE", "MOVIE") and i.library is None and not i.packed_file and i.filepath
            and not os.path.isfile(bpy.path.abspath(i.filepath))]
    if lost:
        add("Picture files that are missing (%d): %s" % (len(lost), ", ".join(lost)))
        warn.append("%s missing on this PC: %s" % (_plural(len(lost), "picture file"), reports._names(lost)))
    packed = [i.packed_file.size for i in d.images if i.packed_file]
    add("Packed pictures: %d (%.1f MB)" % (len(packed), sum(packed) / 1048576.0))
    add("In the file: " + ", ".join("%s %d" % (k, len(getattr(d, k))) for k in (
        "objects", "meshes", "armatures", "materials", "images", "node_groups", "actions", "collections", "lights", "cameras", "shape_keys")))
    idle = {k: sum(x.users == 0 for x in getattr(d, k)) for k in ("objects", "meshes", "materials", "images", "node_groups", "actions")}
    add("Not used by anything: %s" % (", ".join("%s %d" % (k, n) for k, n in idle.items() if n) or "nothing"))


SECTIONS = (("Summary", _summary), ("Camera", _camera), ("Viewports", _views), ("Models", _model_list), ("Render and colour", _render), ("Compositor", _compositor),
            ("Lights and world", _lights), ("Materials and shaders", _materials), ("Other objects", _others), ("File", _file))


def build(context):
    dirty = bpy.data.is_dirty
    lines, warn = [], []
    add = lines.append
    add("HJT_Shaders scene report  %s" % datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))
    add(logs.header())
    add("Scene: %s" % context.scene.name)
    chains = reports._chains(context)
    ctx = {"context": context, "scene": context.scene, "pf": reports._prefixes(), "add": add, "warn": warn, "models": _models(context, chains), "dirty": dirty}
    for title, fn in SECTIONS:
        add("")
        add("== %s ==" % title)
        try:
            fn(ctx)
        except Exception as exc:
            add("This part of the report failed: %s: %s" % (type(exc).__name__, exc))
            logs.error("Scene report: %s failed" % title, exc)
    return "\n".join(lines), list(dict.fromkeys(warn))


class HJT_OT_scene_report(bpy.types.Operator):
    bl_idname = "hjt_shaders.scene_report"
    bl_label = "Scene Report"
    bl_description = ("Write a report of the whole file (camera, viewports, every model, render and compositor settings, lights, materials, missing files) "
                      "with likely problems at the top, save it to the logs folder and copy it to the clipboard, to share when asking for help. "
                      "It changes nothing in the file. No personal or PC information is included")

    def execute(self, context):
        body, warn = build(context)
        return reports.deliver(self, context, "scene", body, warn)


def register():
    bpy.utils.register_class(HJT_OT_scene_report)


def unregister():
    bpy.utils.unregister_class(HJT_OT_scene_report)
