import json
import re

import bpy
from bpy.app.handlers import persistent

from . import core, icons

FX_PATH = "hjt_fx.speed"


def _outline_update(self, context):
    root = self.id_data
    for p in fx_profiles():
        k = key(p, "outline_mix")
        for col in bpy.data.collections:
            if col.get("gs_game") != p.ID or root.name not in col.all_objects or fx_root(col, p) != root:
                continue
            if any(o.type == "MESH" and k not in o.keys() for o in col.all_objects):
                wire_fx(col, p)


class HJT_PG_fx_live(bpy.types.PropertyGroup):
    speed: bpy.props.FloatProperty(name="Speed", default=1.0, min=0.0, soft_max=5.0, max=20.0,
                                   description="Animation speed of the glow and screen effects (0 stops, 1 = game). Can be keyframed")
    angle: bpy.props.FloatProperty(name="Direction", default=0.0, subtype="ANGLE", soft_min=-3.14159265, soft_max=3.14159265,
                                   description="Direction the effect patterns move in, turned from the game's direction. Can be keyframed")
    size: bpy.props.FloatProperty(name="Pattern size", default=1.0, min=0.05, soft_max=5.0, max=50.0,
                                  description="Size of the moving patterns (2 = twice as big, 0.5 = half). Can be keyframed")
    bright: bpy.props.FloatProperty(name="Brightness", default=1.0, min=0.0, soft_max=5.0, max=100.0,
                                    description="Brightness of all glow and screen effects (0 off, 1 = game). Can be keyframed")
    tint: bpy.props.FloatVectorProperty(name="Tint", size=3, subtype="COLOR", default=(1.0, 1.0, 1.0), min=0.0, soft_max=2.0,
                                        description="Colour multiplied into the glow and screen effects (white = game). Can be keyframed")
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
    return (("speed", key(p, "speed_delta"), "v - 1", None), ("angle", key(p, "angle_rad"), "v", None),
            ("size", key(p, "size_delta"), "1 / max(v, 0.05) - 1", None), ("bright", key(p, "bright_delta"), "v - 1", None),
            ("tint", key(p, "tint_delta"), "v - 1", 3), ("outline_color", key(p, "outline_color"), "v", 3),
            ("outline_mix", key(p, "outline_mix"), "v", None))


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
    for o in col.all_objects:
        if o.type != "MESH":
            continue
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
    for p in fx_profiles():
        rk, wk, ok = key(p, "root"), key(p, "wired"), key(p, "time_offset")
        for col in bpy.data.collections:
            root = bpy.data.objects.get(col.get(rk, "")) if col.get(rk) else None
            if not root or not root.get(wk):
                continue
            fc = _speed_curve(root)
            off = (_integral(fc, f) - f * max(0.0, fc.evaluate(f))) / fps if fc else 0.0
            for o in col.all_objects:
                if o.type == "MESH" and abs(float(o.get(ok, 0.0)) - off) > 1e-6:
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


def active_layers(p, node):
    if node is None:
        return []
    out = []
    tl = tree_layers(node)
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
                socks.append((s, "vec2" if k == "vec" else k, p.fx_label(s) if hasattr(p, "fx_label") else s))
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


def _value_update(self, context):
    if _STAGING["busy"]:
        return
    st = context.window_manager.hjt_fx_stage
    node = _stage_node(st) if st.live_view else None
    if node:
        write_item(self, node)


def _live_toggled(self, context):
    if self.live_view and not _STAGING["busy"]:
        node = _stage_node(self)
        for it in self.values if node else ():
            write_item(it, node)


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
        n = sum(1 for it in st.values if write_item(it, node))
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
            grid = body.grid_flow(columns=2, even_columns=True, align=True)
            vecs = []
            for s, k, label in socks:
                it = items[s]
                if k in ("vec2", "vec3"):
                    vecs.append((it, label, 2 if k == "vec2" else 3))
                else:
                    grid.prop(it, KIND_PROP.get(k, "f"), text=label)
            for it, label, n in vecs:
                row = body.row(align=True)
                row.label(text=label)
                for j in range(n):
                    row.prop(it, "v", index=j, text="XYZ"[j])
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


def set_fx(p, m, node, on):
    if node is None or on == fx_on(m):
        return False
    if not on:
        eo = effect_only(node)
        sw = [] if eo else fx_switches(p, node)
        info = {"labels": [t for t, _ in active_layers(p, node)], "eo": eo,
                "sw": {s: bool(node.inputs[s].default_value) for s in sw}}
        for s in sw:
            node.inputs[s].default_value = False
        m[OFF_KEY] = json.dumps(info)
    else:
        info = fx_off_info(m) or {}
        for s, v in (info.get("sw") or {}).items():
            sock = node.inputs.get(s)
            if sock is not None and sock.type == "BOOLEAN":
                sock.default_value = v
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
                        node.inputs[s].default_value = False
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
        sync_fx_visibility(col)
        if hasattr(p, "fx_changed"):
            p.fx_changed(col)
        for o in col.all_objects:
            if o.type == "MESH":
                o.update_tag()
        return {"FINISHED"} if n else {"CANCELLED"}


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
    if not rows:
        return
    n_on = sum(1 for r in rows if r[3])
    head, body = layout.panel("hjt_fx_mat_list", default_closed=len(rows) > 8)
    head.label(text="Materials with effects (%d of %d on)" % (n_on, len(rows)), icon="MATERIAL")
    if not body:
        return
    r = body.row(align=True)
    for label, on, icon in (("All on", True, "HIDE_OFF"), ("All off", False, "HIDE_ON")):
        sub = r.row(align=True)
        sub.enabled = any(x[3] != on for x in rows)
        op = sub.operator("hjt_shaders.fx_toggle", text=label, icon=icon)
        op.name = col.name
        op.material = ""
        op.on = on
    st = bpy.context.window_manager.hjt_fx_stage
    flt = ""
    if len(rows) > 6:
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
    if flt and not shown:
        cl.label(text="No material matches the filter", icon="INFO")


def draw_fx_only(body, context, p):
    col = p.active(context)
    draw_fx_list(body, col, p)
    open_preview(body, col)


classes = (HJT_PG_fx_live, HJT_PG_fx_value, HJT_PG_fx_stage, HJT_OT_fx_apply, HJT_OT_fx_editor, HJT_OT_fx_speed,
           HJT_OT_fx_toggle)


def _drop_handler():
    for h in list(bpy.app.handlers.frame_change_pre):
        if getattr(h, "__name__", "") == "hjt_fx_frame_pre":
            bpy.app.handlers.frame_change_pre.remove(h)


def register():
    for c in classes:
        core.register_fresh(c)
    bpy.types.Object.hjt_fx = bpy.props.PointerProperty(type=HJT_PG_fx_live)
    bpy.types.WindowManager.hjt_fx_stage = bpy.props.PointerProperty(type=HJT_PG_fx_stage)
    _drop_handler()
    bpy.app.handlers.frame_change_pre.append(hjt_fx_frame_pre)


def unregister():
    _drop_handler()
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
