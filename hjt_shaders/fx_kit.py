import json
import re

import bpy
from bpy.app.handlers import persistent

from . import core, icons

FX_PATH = "hjt_fx.speed"


def _tag(self, context):
    root = self.id_data
    if root is not None:
        root.update_tag(refresh={"OBJECT"})


def _outline_update(self, context):
    root = self.id_data
    _tag(self, context)
    for p in fx_profiles():
        k = key(p, "outline_mix")
        for col in bpy.data.collections:
            if col.get("gs_game") != p.ID or root.name not in col.all_objects or fx_root(col, p) != root:
                continue
            if any(k not in o.keys() for o in core.part_meshes(col)):
                wire_fx(col, p)


STATUS_SIDES = (("NEG_Z", "-Z", "Start at the bottom (the feet) and move up", (0.0, 0.0, -1.0)),
                ("POS_Z", "+Z", "Start at the top and move down", (0.0, 0.0, 1.0)),
                ("NEG_X", "-X", "Start on the -X side", (-1.0, 0.0, 0.0)),
                ("POS_X", "+X", "Start on the +X side", (1.0, 0.0, 0.0)),
                ("NEG_Y", "-Y", "Start on the -Y side", (0.0, -1.0, 0.0)),
                ("POS_Y", "+Y", "Start on the +Y side", (0.0, 1.0, 0.0)),
                ("OBJECT", "Object", "Spread outward from an object you pick (an Empty or any mesh)", (0.0, 0.0, -1.0)))


def _status_from_update(self, context):
    root = self.id_data
    side = next((s for s in STATUS_SIDES if s[0] == self.status_from), STATUS_SIDES[0])
    self.status_dir = side[3]
    self.status_from_obj = 1.0 if self.status_from == "OBJECT" and self.status_object else 0.0
    for p in fx_profiles():
        if not getattr(p, "STATUS_DIRECTION", None):
            continue
        for col in bpy.data.collections:
            if col.get("gs_game") == p.ID and col.get(key(p, "root")) == root.name:
                wire_origin(col, p)
    _tag(self, context)


def _status_obj_poll(self, o):
    return o.type in {"EMPTY", "MESH"}


class HJT_PG_fx_live(bpy.types.PropertyGroup):
    speed: bpy.props.FloatProperty(name="Speed", default=1.0, min=0.0, soft_max=5.0, max=20.0, update=_tag,
                                   description="Animation speed of the glow and screen effects (0 stops, 1 = game). Can be keyframed")
    angle: bpy.props.FloatProperty(name="Direction", default=0.0, subtype="ANGLE", soft_min=-3.14159265, soft_max=3.14159265,
                                   update=_tag,
                                   description="Direction the effect patterns move in, turned from the game's direction. Can be keyframed")
    size: bpy.props.FloatProperty(name="Pattern size", default=1.0, min=0.05, soft_max=5.0, max=50.0, update=_tag,
                                  description="Size of the moving patterns (2 = twice as big, 0.5 = half). Can be keyframed")
    bright: bpy.props.FloatProperty(name="Brightness", default=1.0, min=0.0, soft_max=5.0, max=100.0, update=_tag,
                                    description="Brightness of all glow and screen effects (0 off, 1 = game). Can be keyframed")
    tint: bpy.props.FloatVectorProperty(name="Tint", size=3, subtype="COLOR", default=(1.0, 1.0, 1.0), min=0.0, soft_max=2.0,
                                        update=_tag,
                                        description="Colour multiplied into the glow and screen effects (white = game). Can be keyframed")
    status: bpy.props.FloatProperty(name="Strength", default=1.0, min=0.0, max=1.0, subtype="FACTOR", update=_tag,
                                    description="How strongly the status effect shows (0 none, 1 = game). Can be keyframed")
    status_tint: bpy.props.FloatVectorProperty(name="Tint", size=3, subtype="COLOR", default=(1.0, 1.0, 1.0), min=0.0, soft_max=2.0,
                                               update=_tag,
                                               description="Colour multiplied into the status effect (white = game). Can be keyframed")
    status_glow: bpy.props.FloatProperty(name="Edge glow", default=1.0, min=0.0, soft_max=5.0, max=50.0, update=_tag,
                                         description="Brightness of the glow on the edges (1 = game). Can be keyframed")
    status_glow_color: bpy.props.FloatVectorProperty(name="Glow colour", size=3, subtype="COLOR", default=(1.0, 1.0, 1.0), min=0.0,
                                                     soft_max=2.0, update=_tag,
                                                     description="Colour multiplied into the edge glow (white = game). Can be keyframed")
    status_shine: bpy.props.FloatProperty(name="Reflection", default=1.0, min=0.0, soft_max=5.0, max=50.0, update=_tag,
                                          description="Strength of the shiny reflection (1 = game). Can be keyframed")
    status_size: bpy.props.FloatProperty(name="Pattern size", default=1.0, min=0.05, soft_max=5.0, max=50.0, update=_tag,
                                         description="Size of the texture pattern (2 = twice as big, 0.5 = half). Can be keyframed")
    status_depth: bpy.props.FloatProperty(name="Depth", default=1.0, min=0.0, soft_max=5.0, max=50.0, update=_tag,
                                          description="Depth of the surface relief: bumps and inner depth (1 = game). Can be keyframed")
    status_from: bpy.props.EnumProperty(name="Start from", items=[s[:3] for s in STATUS_SIDES], default="NEG_Z",
                                        update=_status_from_update,
                                        description="Where the status effect starts: a side of the model, or an object you pick")
    status_object: bpy.props.PointerProperty(name="Object", type=bpy.types.Object, poll=_status_obj_poll,
                                             update=_status_from_update,
                                             description="The effect spreads outward from this object; move it to move the start")
    status_dir: bpy.props.FloatVectorProperty(name="Start side", size=3, default=(0.0, 0.0, -1.0), update=_tag,
                                              options={"HIDDEN"})
    status_from_obj: bpy.props.FloatProperty(name="Start from object", default=0.0, min=0.0, max=1.0, update=_tag,
                                             options={"HIDDEN"})
    outline_color: bpy.props.FloatVectorProperty(name="Outline color", size=3, subtype="COLOR", default=(0.0, 0.0, 0.0), min=0.0,
                                                 soft_max=1.0, update=_outline_update,
                                                 description="Your outline colour for this model. Outline color mix sets how much of it is used. Can be keyframed")
    outline_mix: bpy.props.FloatProperty(name="Outline color mix", default=0.0, min=0.0, max=1.0, subtype="FACTOR",
                                         update=_outline_update,
                                         description="0 = the game's own outline colours, 1 = fully your outline colour. Can be keyframed")


def fx_profiles():
    return [p for p in core.profiles() if getattr(p, "FX_PREFIX", "")]


def key(p, name):
    return p.FX_PREFIX + name


def profile_of(col):
    p = core.get(col.get("gs_game", "")) if col else None
    return p if p is not None and getattr(p, "FX_PREFIX", "") else None


def live_targets(p):
    base = (("speed", key(p, "speed_delta"), "v - 1", None), ("angle", key(p, "angle_rad"), "v", None),
            ("size", key(p, "size_delta"), "1 / max(v, 0.05) - 1", None), ("bright", key(p, "bright_delta"), "v - 1", None),
            ("tint", key(p, "tint_delta"), "v - 1", 3), ("outline_color", key(p, "outline_color"), "v", 3),
            ("outline_mix", key(p, "outline_mix"), "v", None))
    if not getattr(p, "STATUS_EFFECTS", ()):
        return base
    if getattr(p, "STATUS_DIRECTION", None):
        base = base + (("status_dir", key(p, "status_dir"), "v", 3), ("status_from_obj", key(p, "status_from_object"), "v", None))
    return base + (("status", key(p, "status_delta"), "v - 1", None),
                   ("status_tint", key(p, "status_tint_delta"), "v - 1", 3), ("status_glow", key(p, "status_glow_delta"), "v - 1", None),
                   ("status_glow_color", key(p, "status_glow_color_delta"), "v - 1", 3),
                   ("status_shine", key(p, "status_shine_delta"), "v - 1", None),
                   ("status_size", key(p, "status_size_delta"), "1 / max(v, 0.05) - 1", None),
                   ("status_depth", key(p, "status_depth_delta"), "v - 1", None))


STATUS_DEFAULTS = {"status_tint": (1.0, 1.0, 1.0), "status_glow": 1.0, "status_glow_color": (1.0, 1.0, 1.0), "status_shine": 1.0,
                   "status_size": 1.0, "status_depth": 1.0}


def fx_root(col, p=None):
    p = p or profile_of(col)
    if not col or p is None:
        return None
    o = bpy.data.objects.get(col.get(key(p, "root"), ""))
    if o and o.name in col.all_objects and (o.type == "ARMATURE" or not o.hide_viewport):
        return o
    roots = [o for o in col.all_objects if o.parent is None or o.parent.name not in col.all_objects]
    shown = [o for o in roots if not o.hide_viewport]
    return next((o for o in roots if o.type == "ARMATURE"), None) or \
        next((o for o in shown if o.type == "MESH"), None) or next((o for o in roots if o.type == "MESH"), None) or \
        (roots[0] if roots else None)


def _drive(o, path, index, root, src, expr):
    if o.animation_data:
        for d in [d for d in o.animation_data.drivers if d.data_path == path and d.array_index == (index or 0)]:
            o.animation_data.drivers.remove(d)
    fc = o.driver_add(path, index) if index is not None else o.driver_add(path)
    drv = fc.driver
    drv.type = "SCRIPTED"
    var = drv.variables.new()
    var.name = "v"
    var.type = "SINGLE_PROP"
    var.targets[0].id_type = "OBJECT"
    var.targets[0].id = root
    var.targets[0].data_path = src
    drv.expression = expr
    drv.is_valid = True


def wire_origin(col, p):
    root = fx_root(col, p)
    if not getattr(p, "STATUS_DIRECTION", None) or not root or not hasattr(root, "hjt_fx"):
        return
    target = root.hjt_fx.status_object if root.hjt_fx.status_from == "OBJECT" else None
    k = key(p, "status_origin")
    path = '["%s"]' % k
    for o in core.part_meshes(col):
        if k not in o.keys():
            o[k] = [0.0, 0.0, 0.0]
        if o.animation_data:
            for d in [d for d in o.animation_data.drivers if d.data_path == path]:
                o.animation_data.drivers.remove(d)
        if target is None:
            o[k] = [0.0, 0.0, 0.0]
        else:
            for i, t in enumerate(("LOC_X", "LOC_Y", "LOC_Z")):
                drv = o.driver_add(path, i).driver
                drv.type = "AVERAGE"
                var = drv.variables.new()
                var.name = "v"
                var.type = "TRANSFORMS"
                var.targets[0].id = target
                var.targets[0].transform_type = t
                var.targets[0].transform_space = "WORLD_SPACE"
        o.update_tag()


def channelbag(ob):
    ad = ob.animation_data if ob else None
    if not ad or not ad.action:
        return None
    try:
        from bpy_extras import anim_utils
        return anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
    except Exception:
        return None


def _revalidate():
    prefixes = tuple('["' + p.FX_PREFIX for p in fx_profiles())
    for o in bpy.data.objects:
        ad = o.animation_data
        if not ad or not prefixes:
            continue
        hit = False
        for d in ad.drivers:
            if d.data_path.startswith(prefixes) and not d.driver.is_valid:
                d.driver.is_valid = True
                d.driver.expression = d.driver.expression
                hit = True
        if hit:
            o.update_tag()
    return None


def wire_fx(col, p=None):
    p = p or profile_of(col)
    root = fx_root(col, p)
    if p is None or not root or not hasattr(root, "hjt_fx"):
        return 0
    col[key(p, "root")] = root.name
    if hasattr(p, "fx_migrate"):
        p.fx_migrate(root, col)
    root[key(p, "wired")] = 1
    n = 0
    for o in core.part_meshes(col):
        if key(p, "time_offset") not in o.keys():
            o[key(p, "time_offset")] = 0.0
        for attr, target, expr, size in live_targets(p):
            if target not in o.keys():
                o[target] = [0.0] * size if size else 0.0
            if size:
                for i in range(size):
                    _drive(o, '["%s"]' % target, i, root, "hjt_fx.%s[%d]" % (attr, i), expr)
            else:
                _drive(o, '["%s"]' % target, None, root, "hjt_fx." + attr, expr)
        o.update_tag()
        n += 1
    wire_origin(col, p)
    if not bpy.app.timers.is_registered(_revalidate):
        bpy.app.timers.register(_revalidate, first_interval=0.3)
    return n


def live_missing(root, p):
    return not root or p is None or not root.get(key(p, "wired"))


def speed_animated(root):
    cb = channelbag(root)
    return bool(cb and any(f.data_path == FX_PATH for f in cb.fcurves))


def _speed_curve(root):
    cb = channelbag(root)
    return next((f for f in (cb.fcurves if cb else ()) if f.data_path == FX_PATH), None)


_INT_CACHE = {}


def _curve_sig(fc):
    return (fc.extrapolation, fc.mute,
            tuple((tuple(k.co), tuple(k.handle_left), tuple(k.handle_right), k.interpolation, k.easing, k.back,
                   k.amplitude, k.period) for k in fc.keyframe_points))


def _integral(fc, f, cache_key=None):
    sign = 1.0 if f >= 0 else -1.0
    a = abs(f)
    n = int(a)
    s = lambda x: max(0.0, fc.evaluate(sign * x))
    if cache_key is None or len(fc.modifiers):
        whole = sum((s(i) + s(i + 1)) * 0.5 for i in range(n))
    else:
        ck = (cache_key, sign)
        sig = _curve_sig(fc)
        hit = _INT_CACHE.get(ck)
        if hit is None or hit[0] != sig:
            if len(_INT_CACHE) > 256:
                _INT_CACHE.clear()
            hit = _INT_CACHE[ck] = (sig, [0.0])
        cum = hit[1]
        while len(cum) <= n:
            i = len(cum) - 1
            cum.append(cum[i] + (s(i) + s(i + 1)) * 0.5)
        whole = cum[n]
    return sign * (whole + (a - n) * (s(n) + s(a)) * 0.5)


def fx_clock(scene):
    fps = scene.render.fps / (scene.render.fps_base or 1.0)
    f = scene.frame_current + scene.frame_subframe
    for p in fx_profiles():
        rk, wk, ok = key(p, "root"), key(p, "wired"), key(p, "time_offset")
        for col in bpy.data.collections:
            root = bpy.data.objects.get(col.get(rk, "")) if col.get(rk) else None
            if not root or not root.get(wk):
                continue
            fc = _speed_curve(root)
            off = (_integral(fc, f, root.name_full) - f * max(0.0, fc.evaluate(f))) / fps if fc else 0.0
            for o in col.all_objects:
                if o.type == "MESH" and ok in o.keys() and abs(float(o.get(ok, 0.0)) - off) > 1e-6:
                    o[ok] = off
                    o.update_tag()


@persistent
def hjt_fx_frame_pre(scene, *args):
    try:
        fx_clock(scene)
    except Exception:
        pass


def stage_attr(sock_name):
    return re.sub(r"\W+", "_", sock_name.lower())


def stage_kind(p, s):
    if p is not None and hasattr(p, "fx_stage_kind"):
        k = p.fx_stage_kind(s)
        if k:
            return k
    if s.endswith(("Two Colors", "Multiply Albedo")):
        return "bool"
    if s.endswith("Blend Mode"):
        return "int"
    if s.endswith(("Color", "Color 2")):
        return "color"
    if s.endswith(("Scale", "Offset", "Speed", "Move")):
        return "vec"
    return "float"


def layer_ui(p):
    return getattr(p, "FX_LAYER_UI", ()) if p is not None else ()


def fx_node(p, m):
    return p.fx_node(m) if p is not None and hasattr(p, "fx_node") else None


def fx_materials(p, col):
    return p.fx_materials(col) if p is not None and hasattr(p, "fx_materials") and col else []


LAYER_KEY = "gs_layers"
SOCK_KIND = {"RGBA": "color", "VECTOR": "vec3", "INT": "int", "BOOLEAN": "bool", "VALUE": "float"}
KIND_PROP = {"color": "c", "bool": "b", "int": "i", "float": "f", "vec2": "v", "vec3": "v"}
_LAYER_CACHE = {}


def tree_layers(node):
    t = node.node_tree if node is not None and node.type == "GROUP" else None
    raw = t.get(LAYER_KEY) if t is not None else None
    if not raw:
        return None
    hit = _LAYER_CACHE.get(t.name)
    if hit is None or hit[0] != raw:
        try:
            hit = (raw, json.loads(raw))
        except ValueError:
            hit = (raw, [])
        _LAYER_CACHE[t.name] = hit
    return hit[1]


def _on(node, name):
    s = node.inputs.get(name)
    return bool(s is not None and getattr(s, "default_value", False))


def _kind(p, s, sock, hint=None):
    k = p.fx_stage_kind(s) if p is not None and hasattr(p, "fx_stage_kind") else None
    if k:
        return "vec2" if k == "vec" else k
    if hint == "vec2" and sock.type == "VECTOR":
        return hint
    return SOCK_KIND.get(sock.type, "float")


def _editable(node, s):
    sock = node.inputs.get(s)
    return sock is not None and hasattr(sock, "default_value") and not sock.is_linked and sock.type in SOCK_KIND


_ACTIVE_CACHE = {}


def _switch_names(tl):
    return tuple(sorted({t for lay in tl for t in tuple(lay.get("toggles") or ()) + tuple(lay.get("needs") or ())}))


def active_layers(p, node):
    if node is None:
        return []
    tl = tree_layers(node)
    if tl is not None:
        t = node.node_tree
        key = (node.as_pointer(), t.name, len(node.inputs), id(tl))
        hit = _ACTIVE_CACHE.get(key)
        names = hit[0] if hit else _switch_names(tl)
        state = tuple(_on(node, n) for n in names)
        if hit and hit[1] == state:
            return hit[2]
        out = _active_layers(p, node, tl)
        if len(_ACTIVE_CACHE) > 512:
            _ACTIVE_CACHE.clear()
        _ACTIVE_CACHE[key] = (names, state, out)
        return out
    return _active_layers(p, node, None)


def _active_layers(p, node, tl):
    out = []
    if tl is not None:
        for lay in tl:
            tg = lay.get("toggles") or ()
            if not all(_on(node, t) for t in lay.get("needs") or ()) or (tg and not any(_on(node, t) for t in tg)):
                continue
            socks = [(v[0], _kind(p, v[0], node.inputs[v[0]], v[2] if len(v) > 2 else None), v[1])
                     for v in lay.get("values") or () if _editable(node, v[0])]
            if socks:
                out.append((lay["label"], socks))
        return out
    for title, active, names in layer_ui(p):
        try:
            if not active(node):
                continue
        except (KeyError, AttributeError):
            continue
        socks = []
        for s in names:
            if s in node.inputs and hasattr(node.inputs[s], "default_value"):
                k = stage_kind(p, s)
                t = node.inputs[s].type
                if k not in ("bool", "int"):
                    if t == "VECTOR":
                        k = "vec2" if s.endswith(("Scale", "Offset", "Speed", "Move", "Tiling")) else "vec3"
                    else:
                        k = SOCK_KIND.get(t, "float")
                socks.append((s, k, p.fx_label(s) if hasattr(p, "fx_label") else s))
        if socks:
            out.append((title, socks))
    return out


_STAGING = {"busy": False}


def _stage_profile(st):
    return core.get(st.game) if st.game else None


def sock_val(sock):
    v = sock.default_value
    if sock.type in ("RGBA", "VECTOR"):
        return [float(x) for x in v]
    if sock.type == "BOOLEAN":
        return bool(v)
    if sock.type == "INT":
        return int(v)
    return float(v)


def item_val(it):
    k = it.kind
    if k == "color":
        return [float(x) for x in it.c]
    if k in ("vec2", "vec3"):
        return [float(x) for x in it.v]
    if k == "bool":
        return bool(it.b)
    if k == "int":
        return int(it.i)
    return float(it.f)


def _flat(x):
    return [float(a) for a in x] if isinstance(x, list) else [float(x)]


def _differs(it, sock):
    return any(abs(a - b) > 1e-6 for a, b in zip(_flat(item_val(it)), _flat(sock_val(sock))))


def _load_item(it, sock):
    v = sock_val(sock)
    k = it.kind
    if k == "color":
        it.c = (_flat(v) + [1.0] * 4)[:4]
    elif k in ("vec2", "vec3"):
        it.v = (_flat(v) + [0.0] * 3)[:3]
    elif k == "bool":
        it.b = float(_flat(v)[0]) > 0.5
    elif k == "int":
        it.i = int(round(_flat(v)[0]))
    else:
        it.f = float(_flat(v)[0])


def _int_range(node, s):
    t = node.node_tree if node.type == "GROUP" else None
    i = next((i for i in t.interface.items_tree if getattr(i, "item_type", "") == "SOCKET" and i.in_out == "INPUT"
              and i.name == s), None) if t else None
    return getattr(i, "min_value", None), getattr(i, "max_value", None)


def write_item(it, node):
    sock = node.inputs.get(it.sock)
    if sock is None or not hasattr(sock, "default_value") or not _differs(it, sock):
        return False
    v = item_val(it)
    if sock.type in ("RGBA", "VECTOR"):
        cur = list(sock.default_value)
        sock.default_value = (_flat(v) + cur[len(_flat(v)):])[:len(cur)]
    elif sock.type == "INT":
        lo, hi = _int_range(node, it.sock)
        v = int(round(_flat(v)[0]))
        sock.default_value = min(max(v, lo if lo is not None else v), hi if hi is not None else v)
    elif sock.type == "BOOLEAN":
        sock.default_value = bool(_flat(v)[0] > 0.5)
    else:
        sock.default_value = float(_flat(v)[0])
    return True


def _stage_node(st):
    return fx_node(_stage_profile(st), bpy.data.materials.get(st.material))


def fx_twins(p, mat):
    if p is None or mat is None or not hasattr(p, "fx_twins"):
        return []
    return [n for n in p.fx_twins(mat) if n is not None]


def write_all(it, p, mat, node):
    done = write_item(it, node)
    for t in fx_twins(p, mat):
        write_item(it, t)
    return done


def _value_update(self, context):
    if _STAGING["busy"]:
        return
    st = context.window_manager.hjt_fx_stage
    node = _stage_node(st) if st.live_view else None
    if node:
        write_all(self, _stage_profile(st), bpy.data.materials.get(st.material), node)


def _live_toggled(self, context):
    if self.live_view and not _STAGING["busy"]:
        node = _stage_node(self)
        p, mat = _stage_profile(self), bpy.data.materials.get(self.material)
        for it in self.values if node else ():
            write_all(it, p, mat, node)


class HJT_PG_fx_value(bpy.types.PropertyGroup):
    sock: bpy.props.StringProperty()
    kind: bpy.props.StringProperty()
    label: bpy.props.StringProperty()
    f: bpy.props.FloatProperty(name="Value", update=_value_update)
    i: bpy.props.IntProperty(name="Value", update=_value_update)
    b: bpy.props.BoolProperty(name="Value", update=_value_update)
    c: bpy.props.FloatVectorProperty(name="Color", size=4, subtype="COLOR", min=0.0, soft_max=1.0,
                                     default=(1.0, 1.0, 1.0, 1.0), update=_value_update)
    v: bpy.props.FloatVectorProperty(name="Vector", size=3, update=_value_update)


class HJT_PG_fx_stage(bpy.types.PropertyGroup):
    material: bpy.props.StringProperty()
    game: bpy.props.StringProperty()
    show_settings: bpy.props.BoolProperty(name="Material settings", default=True)
    live_view: bpy.props.BoolProperty(name="Live view", default=False, update=_live_toggled,
                                      description="On: every change shows in the viewport straight away. "
                                                  "Off: change freely, then press Apply once")
    values: bpy.props.CollectionProperty(type=HJT_PG_fx_value)
    filter: bpy.props.StringProperty(name="Filter", description="Show only materials or effects whose name contains this text",
                                     options={"TEXTEDIT_UPDATE"})


def stage(mat, p):
    st = bpy.context.window_manager.hjt_fx_stage
    node = fx_node(p, mat)
    if not node:
        return 0
    _STAGING["busy"] = True
    try:
        st.material = mat.name
        st.game = p.ID
        st.values.clear()
        for _, socks in active_layers(p, node):
            for s, k, label in socks:
                if any(it.sock == s for it in st.values):
                    continue
                it = st.values.add()
                it.sock, it.kind, it.label = s, k, label
                _load_item(it, node.inputs[s])
    finally:
        _STAGING["busy"] = False
    return len(st.values)


def stage_dirty(mat, p):
    st = bpy.context.window_manager.hjt_fx_stage
    node = fx_node(p, mat)
    if not node or st.material != mat.name:
        return False
    return any(it.sock in node.inputs and _differs(it, node.inputs[it.sock]) for it in st.values)


def stage_stale(st, mat, lays):
    have = {it.sock for it in st.values}
    return st.material != mat.name or any(s not in have for _, socks in lays for s, k, l in socks)


_FX_ITEMS = {"items": []}


def _fx_mat_items(self, context):
    col = bpy.data.collections.get(self.name)
    items = [(m.name, m.name, "", "MATERIAL", i) for i, (m, _) in enumerate(fx_materials(profile_of(col), col))]
    _FX_ITEMS["items"] = items or [("", "(no effect materials)", "")]
    return _FX_ITEMS["items"]


def _fx_mat_changed(self, context):
    m = bpy.data.materials.get(self.material)
    p = profile_of(bpy.data.collections.get(self.name))
    if m and p:
        stage(m, p)


class HJT_OT_fx_apply(bpy.types.Operator):
    bl_idname = "hjt_shaders.fx_apply"
    bl_label = "Apply Effect Settings"
    bl_description = "Write the edited effect settings to the material (recompiles it once)"
    bl_options = {"UNDO"}
    material: bpy.props.StringProperty()
    game: bpy.props.StringProperty()
    reset: bpy.props.BoolProperty(options={"SKIP_SAVE"})

    def execute(self, context):
        p = core.get(self.game)
        mat = bpy.data.materials.get(self.material)
        node = fx_node(p, mat)
        if not node:
            return {"CANCELLED"}
        if self.reset:
            stage(mat, p)
            return {"FINISHED"}
        st = context.window_manager.hjt_fx_stage
        if st.material != mat.name:
            return {"CANCELLED"}
        n = sum(1 for it in st.values if write_all(it, p, mat, node))
        self.report({"INFO"}, "%d effect setting%s applied" % (n, "" if n == 1 else "s"))
        return {"FINISHED"}


class HJT_OT_fx_editor(bpy.types.Operator):
    bl_idname = "hjt_shaders.fx_editor"
    bl_label = "Material Preview"
    bl_description = ("Open the effect editor for this character: live direction, pattern size, brightness, tint and speed "
                      "(no recompile, can be keyframed), plus each material's effect settings (applied with one button)")
    name: bpy.props.StringProperty(options={"SKIP_SAVE"})
    material: bpy.props.EnumProperty(name="Material", items=_fx_mat_items, update=_fx_mat_changed, options={"SKIP_SAVE"})
    start: bpy.props.StringProperty(options={"SKIP_SAVE", "HIDDEN"})

    def invoke(self, context, event):
        col = bpy.data.collections.get(self.name)
        p = profile_of(col)
        names = [m.name for m, _ in fx_materials(p, col)]
        if names:
            pick = self.start if self.start in names else names[0]
            if self.material != pick:
                self.material = pick
            stage(bpy.data.materials[pick], p)
        return context.window_manager.invoke_popup(self, width=440)

    def execute(self, context):
        return {"FINISHED"}

    def _head(self, layout, title, icon, sec, hint=""):
        row = layout.row()
        ic = icons.get(sec) if sec else 0
        if ic:
            row.label(text=title, icon_value=ic)
        else:
            row.label(text=title, icon=icon)
        if hint:
            r = row.row()
            r.alignment = "RIGHT"
            r.enabled = False
            r.label(text=hint)

    @staticmethod
    def _pairs(layout, entries, draw):
        c = layout.column(align=True)
        for i in range(0, len(entries), 2):
            pair = entries[i:i + 2]
            r = c.row(align=True) if len(pair) == 1 else c.split(factor=0.5, align=True)
            for e in pair:
                draw(r, e)

    def _layer_body(self, body, entries):
        nums = [e for e in entries if e[1] in ("float", "int")]
        cols = [e for e in entries if e[1] == "color"]
        vecs = [e for e in entries if e[1] in ("vec2", "vec3")]
        flags = [e for e in entries if e[1] == "bool"]
        if nums:
            self._pairs(body, nums, lambda r, e: r.prop(e[0], KIND_PROP[e[1]], text=e[2]))
        if cols or vecs:
            c = body.column(align=True)
            c.use_property_split = True
            c.use_property_decorate = False
            for it, k, label in cols:
                c.prop(it, "c", text=label)
            for it, k, label in vecs:
                sp = c.split(factor=0.4, align=True)
                lab = sp.row()
                lab.alignment = "RIGHT"
                lab.label(text=label)
                r = sp.row(align=True)
                r.use_property_split = False
                for j in range(2 if k == "vec2" else 3):
                    r.prop(it, "v", index=j, text="XYZ"[j])
        if flags:
            self._pairs(body, flags, lambda r, e: r.prop(e[0], "b", text=e[2], toggle=True))

    def draw(self, context):
        lay = self.layout
        col = bpy.data.collections.get(self.name)
        p = profile_of(col)
        root = fx_root(col, p)
        if not root:
            lay.label(text="No character", icon="ERROR")
            return
        self._head(lay, "Effects  ·  " + col.name, "SHADERFX", "sec_fx_editor")
        box = lay.box()
        self._head(box, "Live controls", "TIME", "sec_fx_speed", "instant, can be keyframed")
        if live_missing(root, p):
            box.operator(p.REBUILD_OP, text="Rebuild to add speed, direction, size and tint",
                         icon="FILE_REFRESH").name = col.name
        else:
            fx = root.hjt_fx
            sp = box.column()
            sp.use_property_split = True
            sp.use_property_decorate = True
            sp.prop(fx, "speed", text="Speed")
            for a in ("angle", "size", "bright", "tint"):
                sp.prop(fx, a)
        mats = fx_materials(p, col)
        if not mats:
            lay.label(text="No effect materials on this character", icon="INFO")
            return
        st = context.window_manager.hjt_fx_stage
        mat = bpy.data.materials.get(self.material) or mats[0][0]
        node = next((n for m, n in mats if m == mat), mats[0][1])
        box = lay.box()
        self._head(box, "Material effect settings", "NODE_MATERIAL", "sec_features",
                   "%d material%s" % (len(mats), "" if len(mats) == 1 else "s"))
        r = box.row(align=True)
        r.scale_y = 1.15
        r.prop(self, "material", text="")
        lays = active_layers(p, node)
        if stage_stale(st, mat, lays):
            op = box.operator("hjt_shaders.fx_apply", text="Load settings of " + mat.name, icon="IMPORT")
            op.material = mat.name
            op.game = p.ID
            op.reset = True
            return
        r = box.row(align=True)
        r.prop(st, "live_view", text="Live", toggle=True, icon="HIDE_OFF")
        r.prop(st, "live_view", text="Apply when done", toggle=True, invert_checkbox=True, icon="CHECKMARK")
        hint = box.row()
        hint.enabled = False
        hint.label(text="Every change shows straight away" if st.live_view else "Change freely, then press Apply")
        items = {it.sock: it for it in st.values}
        many = len(lays) > 3
        for li, (title, socks) in enumerate(lays):
            head, body = box.panel("hjt_fx_layer_" + stage_attr(title), default_closed=many and li > 0)
            head.label(text=title, icon="SHADERFX")
            if not body:
                continue
            self._layer_body(body, [(items[s], k, label) for s, k, label in socks])
        row = box.row(align=True)
        row.scale_y = 1.2
        if not st.live_view:
            dirty = stage_dirty(mat, p)
            row.alert = dirty
            op = row.operator("hjt_shaders.fx_apply", text="Apply" if dirty else "No changes", icon="CHECKMARK")
            op.material = mat.name
            op.game = p.ID
            row.alert = False
        op = row.operator("hjt_shaders.fx_apply", text="Reset" if not st.live_view else "Reload from material", icon="LOOP_BACK")
        op.material = mat.name
        op.game = p.ID
        op.reset = True


class HJT_OT_fx_speed(bpy.types.Operator):
    bl_idname = "hjt_shaders.fx_speed"
    bl_label = "Effect Speed"
    bl_description = "Set how fast this character's glow and screen effects move (0 stops them, 1 is the game's speed)"
    bl_options = {"UNDO"}
    name: bpy.props.StringProperty()
    value: bpy.props.FloatProperty(min=0.0)
    key: bpy.props.BoolProperty(options={"SKIP_SAVE"})

    def execute(self, context):
        col = bpy.data.collections.get(self.name)
        p = profile_of(col)
        root = fx_root(col, p)
        if not root or not hasattr(root, "hjt_fx"):
            return {"CANCELLED"}
        if live_missing(root, p):
            wire_fx(col, p)
        if not self.key:
            root.hjt_fx.speed = self.value
        if self.key or speed_animated(root):
            root.keyframe_insert(FX_PATH, frame=context.scene.frame_current)
        root.update_tag()
        return {"FINISHED"}


OFF_KEY = "hjt_fx_off"
HID_KEY = "hjt_fx_hid"


def _driven(node, sock):
    ad = node.id_data.animation_data
    if not ad:
        return False
    path = 'nodes["%s"].inputs[%d].default_value' % (node.name, list(node.inputs).index(sock))
    return any(d.data_path == path for d in ad.drivers)


def fx_switches(p, node):
    if node is None:
        return []
    tl = tree_layers(node)
    names = []
    if tl is not None:
        for lay in tl:
            for t in lay.get("toggles") or ():
                if t not in names:
                    names.append(t)
    elif p is not None and hasattr(p, "fx_switches"):
        names = list(p.fx_switches(node))
    out = []
    for s in names:
        sock = node.inputs.get(s)
        if sock is not None and sock.type == "BOOLEAN" and not sock.is_linked and not _driven(node, sock):
            out.append(s)
    return out


def effect_only(node):
    tl = tree_layers(node)
    return bool(tl) and any(not lay.get("toggles") for lay in tl)


def is_effect_only(p, node):
    if node is None:
        return False
    if effect_only(node):
        return True
    return bool(p is not None and hasattr(p, "fx_effect_only") and p.fx_effect_only(node))


def fx_off_info(m):
    try:
        return json.loads(m.get(OFF_KEY) or "")
    except ValueError:
        return None


def fx_on(m):
    return not m.get(OFF_KEY)


def fx_rows(p, col):
    rows, seen = [], set()
    for m, n in fx_materials(p, col):
        if m is None or m.name in seen:
            continue
        ts = [t for t, _ in active_layers(p, n)]
        if ts:
            seen.add(m.name)
            rows.append((m, n, ts, fx_on(m)))
    for o in col.all_objects if col else ():
        if o.type != "MESH":
            continue
        for m in o.data.materials:
            if m and m.name not in seen and m.get(OFF_KEY):
                seen.add(m.name)
                info = fx_off_info(m) or {}
                rows.append((m, fx_node(p, m), info.get("labels") or [], False))
    return rows


def _set_switch(p, m, node, s, v):
    for n in [node] + fx_twins(p, m):
        sock = n.inputs.get(s)
        if sock is not None and sock.type == "BOOLEAN" and sock.default_value != v:
            sock.default_value = v


def set_fx(p, m, node, on):
    if node is None or on == fx_on(m):
        return False
    if not on:
        eo = is_effect_only(p, node)
        sw = [] if eo else fx_switches(p, node)
        info = {"labels": [t for t, _ in active_layers(p, node)], "eo": eo,
                "sw": {s: bool(node.inputs[s].default_value) for s in sw}}
        for s in sw:
            _set_switch(p, m, node, s, False)
        m[OFF_KEY] = json.dumps(info)
    else:
        info = fx_off_info(m) or {}
        for s, v in (info.get("sw") or {}).items():
            _set_switch(p, m, node, s, bool(v))
        del m[OFF_KEY]
    return True


START_KEY = "hjt_fx_start_off"
STARTED_KEY = "hjt_fx_started"


def restore_states(p, col):
    n, seen = 0, set()
    for o in col.all_objects if col else ():
        if o.type != "MESH":
            continue
        for m in o.data.materials:
            if not m or m.name in seen:
                continue
            seen.add(m.name)
            start = [s for s in str(m.get(START_KEY) or "").split(",") if s]
            if START_KEY in m:
                del m[START_KEY]
            node = fx_node(p, m)
            if node is None:
                continue
            if m.get(OFF_KEY):
                info = fx_off_info(m) or {}
                if not info.get("eo"):
                    sw = fx_switches(p, node)
                    labels = [t for t, _ in active_layers(p, node)]
                    info["sw"] = {s: bool(node.inputs[s].default_value) for s in sw}
                    info["labels"] = labels or info.get("labels") or []
                    for s in sw:
                        _set_switch(p, m, node, s, False)
                    m[OFF_KEY] = json.dumps(info)
                continue
            if not start:
                continue
            m[STARTED_KEY] = 1
            act = {t for lay in tree_layers(node) or () for t in lay.get("toggles") or () if _on(node, t)}
            if act <= set(start):
                n += set_fx(p, m, node, False)
            else:
                for s in start:
                    sock = node.inputs.get(s)
                    if sock is not None and sock.type == "BOOLEAN":
                        sock.default_value = False
    sync_fx_visibility(col)
    return n


def sync_fx_visibility(col):
    for o in col.all_objects if col else ():
        if o.type != "MESH":
            continue
        mats = [s.material for s in o.material_slots if s.material]
        hide = bool(mats) and all(m.get(OFF_KEY) and (fx_off_info(m) or {}).get("eo") for m in mats)
        if hide:
            if not o.get(HID_KEY):
                o[HID_KEY] = 1
            if o.visible_camera or o.visible_shadow:
                o.visible_camera = False
                o.visible_shadow = False
        elif o.get(HID_KEY):
            o.visible_camera = True
            o.visible_shadow = True
            del o[HID_KEY]


class HJT_OT_fx_toggle(bpy.types.Operator):
    bl_idname = "hjt_shaders.fx_toggle"
    bl_label = "Effects on / off"
    bl_description = "Turn the effects of this material on or off (every material of the model when used from the All buttons). The shader compiles once after the change"
    bl_options = {"REGISTER", "UNDO"}
    name: bpy.props.StringProperty()
    material: bpy.props.StringProperty()
    on: bpy.props.BoolProperty()

    def execute(self, context):
        col = bpy.data.collections.get(self.name)
        p = profile_of(col)
        if p is None:
            return {"CANCELLED"}
        n = 0
        for m, node, _, _ in fx_rows(p, col):
            if not self.material or m.name == self.material:
                n += set_fx(p, m, node, self.on)
        if not self.material:
            for r in mod_rows(p, col):
                n += set_mod_fx(r, self.on)
        sync_fx_visibility(col)
        if hasattr(p, "fx_changed"):
            p.fx_changed(col)
        for o in col.all_objects:
            if o.type == "MESH":
                o.update_tag()
        return {"FINISHED"} if n else {"CANCELLED"}


def _mod_match(md, name):
    return md.type == "NODES" and md.node_group is not None and (md.name == name or md.name.startswith(name + "."))


def mod_rows(p, col):
    spec = getattr(p, "FX_MODIFIERS", ()) if p is not None else ()
    if not spec or not col:
        return []
    rows = {}
    for o in core.part_meshes(col):
        for md in o.modifiers:
            for name, tag, title, socks in spec:
                if not _mod_match(md, name):
                    continue
                mats = [m for m in o.data.materials if m]
                m = next((x for x in mats if tag in x), None) if tag else (mats[0] if mats else None)
                if m is None:
                    continue
                r = rows.setdefault((m.name, name), {"material": m, "modifier": name, "title": title,
                                                     "socks": tuple(socks), "mods": []})
                r["mods"].append((o, md))
    out = list(rows.values())
    for r in out:
        r["on"] = all(md.show_viewport for _, md in r["mods"])
    return out


def set_mod_fx(row, on):
    n = 0
    for _, md in row["mods"]:
        if md.show_viewport != on or md.show_render != on:
            md.show_viewport = on
            md.show_render = on
            n += 1
    return n


def _mod_driven(o, md, ident):
    ad = o.animation_data
    if not ad:
        return False
    path = 'modifiers["%s"].properties.inputs.%s.value' % (md.name, ident)
    return any(d.data_path == path for d in ad.drivers)


def mod_inputs(o, md, names):
    ins = getattr(getattr(md, "properties", None), "inputs", None)
    if ins is None or md.node_group is None:
        return []
    by = {it.name: it.identifier for it in md.node_group.interface.items_tree
          if getattr(it, "item_type", "") == "SOCKET" and it.in_out == "INPUT"}
    out = []
    for n in names:
        ident = by.get(n)
        v = getattr(ins, ident, None) if ident else None
        if v is not None and hasattr(v, "value") and not _mod_driven(o, md, ident):
            out.append((n, v))
    return out


class HJT_OT_fx_mod_toggle(bpy.types.Operator):
    bl_idname = "hjt_shaders.fx_mod_toggle"
    bl_label = "Effect on / off"
    bl_description = "Turn this effect on or off on every part of the model that has it"
    bl_options = {"REGISTER", "UNDO"}
    name: bpy.props.StringProperty()
    material: bpy.props.StringProperty()
    modifier: bpy.props.StringProperty()
    on: bpy.props.BoolProperty()

    def execute(self, context):
        col = bpy.data.collections.get(self.name)
        n = 0
        for r in mod_rows(profile_of(col), col):
            if r["material"].name == self.material and r["modifier"] == self.modifier:
                n += set_mod_fx(r, self.on)
        return {"FINISHED"} if n else {"CANCELLED"}


class HJT_OT_fx_mod_editor(bpy.types.Operator):
    bl_idname = "hjt_shaders.fx_mod_editor"
    bl_label = "Effect Settings"
    bl_description = "Change this effect's settings (instant, no recompile, can be keyframed)"
    name: bpy.props.StringProperty(options={"SKIP_SAVE"})
    material: bpy.props.StringProperty(options={"SKIP_SAVE"})
    modifier: bpy.props.StringProperty(options={"SKIP_SAVE"})

    def invoke(self, context, event):
        return context.window_manager.invoke_popup(self, width=360)

    def execute(self, context):
        return {"FINISHED"}

    def draw(self, context):
        lay = self.layout
        col = bpy.data.collections.get(self.name)
        row = next((r for r in mod_rows(profile_of(col), col)
                    if r["material"].name == self.material and r["modifier"] == self.modifier), None)
        if row is None:
            lay.label(text="This effect is no longer on the model", icon="INFO")
            return
        lay.label(text=row["title"] + "  ·  " + self.material, icon="SHADERFX")
        many = len(row["mods"]) > 1
        for o, md in row["mods"]:
            box = lay.box()
            if many:
                box.label(text=o.name, icon="OBJECT_DATA")
            sp = box.column()
            sp.use_property_split = True
            sp.use_property_decorate = True
            sp.active = md.show_viewport
            ins = mod_inputs(o, md, row["socks"])
            for label, v in ins:
                sp.prop(v, "value", text=label)
            if not ins:
                sp.label(text="No settings", icon="INFO")
        hint = lay.row()
        hint.enabled = False
        hint.label(text="All instant, no recompile; keyframe any of them", icon="INFO")


def open_preview(layout, col):
    r = layout.row()
    r.scale_y = 1.2
    ic = icons.get("sec_fx_editor")
    if ic:
        op = r.operator("hjt_shaders.fx_editor", text="Open Material Preview", icon_value=ic)
    else:
        op = r.operator("hjt_shaders.fx_editor", text="Open Material Preview", icon="MATERIAL")
    op.name = col.name


def draw_fx_speed(body, context, p):
    col = p.active(context)
    root = fx_root(col, p)
    if live_missing(root, p) or not hasattr(root, "hjt_fx"):
        body.operator(p.REBUILD_OP, text="Rebuild to add the effect controls", icon="FILE_REFRESH").name = col.name
        return
    row = body.row(align=True)
    row.prop(root.hjt_fx, "speed", text="Speed (0 stops, 1 = game)")
    op = row.operator("hjt_shaders.fx_speed", text="", icon="KEY_HLT" if not speed_animated(root) else "KEYINGSET")
    op.name = col.name
    op.key = True
    row = body.row(align=True)
    cur = float(root.hjt_fx.speed)
    for label, v in (("Stop", 0.0), ("Half", 0.5), ("Game", 1.0), ("Double", 2.0)):
        op = row.operator("hjt_shaders.fx_speed", text=label, depress=abs(cur - v) < 1e-4)
        op.name = col.name
        op.value = v
    body.label(text="Keyframe it to change speed over time", icon="INFO")
    if not (hasattr(p, "fx_preview_elsewhere") and p.fx_preview_elsewhere(col)):
        draw_fx_list(body, col, p)
        open_preview(body, col)


def draw_fx_list(layout, col, p):
    rows = fx_rows(p, col)
    mrows = mod_rows(p, col)
    if not rows and not mrows:
        return
    total = len(rows) + len(mrows)
    n_on = sum(1 for r in rows if r[3]) + sum(1 for r in mrows if r["on"])
    head, body = layout.panel("hjt_fx_mat_list", default_closed=total > 8)
    head.label(text="Materials with effects (%d of %d on)" % (n_on, total), icon="MATERIAL")
    if not body:
        return
    r = body.row(align=True)
    states = [x[3] for x in rows] + [x["on"] for x in mrows]
    for label, on, icon in (("All on", True, "HIDE_OFF"), ("All off", False, "HIDE_ON")):
        sub = r.row(align=True)
        sub.enabled = any(s != on for s in states)
        op = sub.operator("hjt_shaders.fx_toggle", text=label, icon=icon)
        op.name = col.name
        op.material = ""
        op.on = on
    st = bpy.context.window_manager.hjt_fx_stage
    flt = ""
    if total > 6:
        body.prop(st, "filter", text="", icon="VIEWZOOM")
        flt = st.filter.strip().lower()
    cl = body.column(align=True)
    shown = 0
    for m, n, ts, on in rows:
        if flt and flt not in m.name.lower() and not any(flt in t.lower() for t in ts):
            continue
        shown += 1
        row = cl.row(align=True)
        op = row.operator("hjt_shaders.fx_toggle", text="", icon="HIDE_OFF" if on else "HIDE_ON", emboss=False)
        op.name = col.name
        op.material = m.name
        op.on = not on
        sub = row.row(align=True)
        sub.active = on
        sub.label(text=m.name, icon="MATERIAL")
        g = row.row(align=True)
        g.enabled = on
        op = g.operator("hjt_shaders.fx_editor", text="", icon="PREFERENCES")
        op.name = col.name
        op.start = m.name
        sub = cl.row()
        sub.enabled = False
        sub.label(text="      " + (", ".join(ts) if on else "Off: " + ", ".join(ts)))
    for mr in mrows:
        m, on, title = mr["material"], mr["on"], mr["title"]
        if flt and flt not in m.name.lower() and flt not in title.lower():
            continue
        shown += 1
        row = cl.row(align=True)
        op = row.operator("hjt_shaders.fx_mod_toggle", text="", icon="HIDE_OFF" if on else "HIDE_ON", emboss=False)
        op.name = col.name
        op.material = m.name
        op.modifier = mr["modifier"]
        op.on = not on
        sub = row.row(align=True)
        sub.active = on
        sub.label(text=m.name, icon="MATERIAL")
        g = row.row(align=True)
        g.enabled = on
        op = g.operator("hjt_shaders.fx_mod_editor", text="", icon="PREFERENCES")
        op.name = col.name
        op.material = m.name
        op.modifier = mr["modifier"]
        sub = cl.row()
        sub.enabled = False
        sub.label(text="      " + (title if on else "Off: " + title))
    if flt and not shown:
        cl.label(text="No material matches the filter", icon="INFO")


def draw_fx_only(body, context, p):
    col = p.active(context)
    draw_fx_list(body, col, p)
    open_preview(body, col)


def status_list(p):
    return getattr(p, "STATUS_EFFECTS", ()) if p is not None else ()


def _status_items(self, context):
    p = profile_of(bpy.data.collections.get(self.name))
    effects = list(status_list(p))
    if not effects:
        seen = set()
        for q in core.profiles():
            for e in status_list(q):
                if e[0] not in seen:
                    seen.add(e[0])
                    effects.append(e)
    items = [(sid, label, desc, icon, i) for i, (sid, label, icon, desc) in enumerate(effects)]
    _STATUS_ITEMS["items"] = items or [("", "None", "")]
    return _STATUS_ITEMS["items"]


_STATUS_ITEMS = {"items": []}


class HJT_OT_set_status(bpy.types.Operator):
    bl_idname = "hjt_shaders.set_status"
    bl_label = "Status Effect"
    bl_description = ("Put a status effect on this character, as the game does (frozen, ...). The first time an effect is used "
                      "its shader is built once; after that Strength changes it instantly")
    bl_options = {"UNDO"}
    name: bpy.props.StringProperty(options={"SKIP_SAVE"})
    status: bpy.props.EnumProperty(name="Status effect", items=_status_items)

    def execute(self, context):
        col = bpy.data.collections.get(self.name)
        p = profile_of(col)
        if p is None or not hasattr(p, "set_status"):
            return {"CANCELLED"}
        p.set_status(col, self.status)
        return {"FINISHED"}


def status_wired(col, p):
    ks = [key(p, "status_depth_delta")] + ([key(p, "status_dir"), key(p, "status_origin")]
                                           if getattr(p, "STATUS_DIRECTION", None) else [])
    return all(k in o.keys() for o in core.part_meshes(col) for k in ks)


class HJT_OT_status_reset(bpy.types.Operator):
    bl_idname = "hjt_shaders.status_reset"
    bl_label = "Reset Status Controls"
    bl_description = "Set the status effect controls back to the game's look (keeps Strength)"
    bl_options = {"UNDO"}
    name: bpy.props.StringProperty(options={"SKIP_SAVE"})
    wire_only: bpy.props.BoolProperty(options={"SKIP_SAVE"})

    def execute(self, context):
        col = bpy.data.collections.get(self.name)
        p = profile_of(col)
        root = fx_root(col, p)
        if not root or not hasattr(root, "hjt_fx"):
            return {"CANCELLED"}
        if not status_wired(col, p) or live_missing(root, p):
            wire_fx(col, p)
        if not self.wire_only:
            for k, v in STATUS_DEFAULTS.items():
                setattr(root.hjt_fx, k, v)
        root.update_tag()
        return {"FINISHED"}


def draw_status(body, context, p):
    col = p.active(context)
    effects = status_list(p)
    if not col or not effects:
        return
    cur = (p.status_of(col) if hasattr(p, "status_of") else "") or "none"
    label, icon = next(((lbl, ic) for sid, lbl, ic, d in effects if sid == cur), ("None", "BLANK1"))
    row = body.row(align=True)
    row.scale_y = 1.2
    op = row.operator_menu_enum("hjt_shaders.set_status", "status", text=label, icon=icon)
    op.name = col.name
    root = fx_root(col, p)
    if cur == "none":
        hint = body.row()
        hint.enabled = False
        hint.label(text="Pick an effect; its shader is built once", icon="INFO")
        return
    if not root or not hasattr(root, "hjt_fx"):
        return
    if live_missing(root, p) or not status_wired(col, p):
        op = body.operator("hjt_shaders.status_reset", text="Add the status controls", icon="ADD")
        op.name = col.name
        op.wire_only = True
        return
    fx = root.hjt_fx
    c = body.column()
    c.use_property_split = True
    c.use_property_decorate = True
    c.prop(fx, "status", text=getattr(p, "STATUS_STRENGTH", {}).get(cur, "Strength"), slider=True)
    if getattr(p, "STATUS_DIRECTION", {}).get(cur):
        c.prop(fx, "status_from", text="Start from")
        if fx.status_from == "OBJECT":
            r = c.row()
            r.alert = fx.status_object is None
            r.prop(fx, "status_object", text="Object")
    ctl = getattr(p, "STATUS_CONTROLS", {}).get(cur, ())
    if ctl:
        head, sub = body.panel("hjt_status_look", default_closed=False)
        head.label(text="Look", icon="SHADING_TEXTURE")
        if sub:
            c = sub.column()
            c.use_property_split = True
            c.use_property_decorate = True
            for prop, text in ctl:
                c.prop(fx, prop, text=text)
            changed = any(abs(a - b) > 1e-6 for k, v in STATUS_DEFAULTS.items()
                          for a, b in zip(list(getattr(fx, k)) if isinstance(v, tuple) else [getattr(fx, k)],
                                          list(v) if isinstance(v, tuple) else [v]))
            r = sub.row()
            r.enabled = changed
            op = r.operator("hjt_shaders.status_reset", text="Reset to game look", icon="LOOP_BACK")
            op.name = col.name
    hint = body.row()
    hint.enabled = False
    hint.label(text="All instant, no recompile; keyframe any of them", icon="INFO")


classes = (HJT_PG_fx_live, HJT_PG_fx_value, HJT_PG_fx_stage, HJT_OT_fx_apply, HJT_OT_fx_editor, HJT_OT_fx_speed,
           HJT_OT_fx_toggle, HJT_OT_fx_mod_toggle, HJT_OT_fx_mod_editor, HJT_OT_set_status, HJT_OT_status_reset)


def tag_roots():
    n = 0
    for o in bpy.data.objects:
        if o.library is None and o.is_property_set("hjt_fx"):
            o.update_tag(refresh={"OBJECT"})
            n += 1
    return n


@persistent
def hjt_fx_load_post(*_):
    try:
        tag_roots()
    except Exception:
        pass


def _tag_once():
    tag_roots()
    return None


def _drop_handler():
    for lst, name in ((bpy.app.handlers.frame_change_pre, "hjt_fx_frame_pre"), (bpy.app.handlers.load_post, "hjt_fx_load_post")):
        for h in list(lst):
            if getattr(h, "__name__", "") == name:
                lst.remove(h)


def register():
    for c in classes:
        core.register_fresh(c)
    bpy.types.Object.hjt_fx = bpy.props.PointerProperty(type=HJT_PG_fx_live)
    bpy.types.WindowManager.hjt_fx_stage = bpy.props.PointerProperty(type=HJT_PG_fx_stage)
    _drop_handler()
    bpy.app.handlers.frame_change_pre.append(hjt_fx_frame_pre)
    bpy.app.handlers.load_post.append(hjt_fx_load_post)
    if not bpy.app.timers.is_registered(_tag_once):
        bpy.app.timers.register(_tag_once, first_interval=0.3)


def unregister():
    _drop_handler()
    if bpy.app.timers.is_registered(_tag_once):
        bpy.app.timers.unregister(_tag_once)
    for owner, name in ((bpy.types.WindowManager, "hjt_fx_stage"), (bpy.types.Object, "hjt_fx")):
        if hasattr(owner, name):
            try:
                delattr(owner, name)
            except (AttributeError, RuntimeError):
                pass
    for c in reversed(classes):
        try:
            bpy.utils.unregister_class(c)
        except RuntimeError:
            pass
    _LAYER_CACHE.clear()
