import os

import bpy

from . import core, fx_kit, icons, looks

CE = "Custom Emission"


def section(layout, pid, sid, title, icon="NONE", closed=False, info="", card=False):
    head, body = layout.panel("gs_%s_%s" % (pid, sid), default_closed=closed)
    ic = icons.get("sec_" + sid) or (icon if isinstance(icon, int) else 0)
    if ic:
        head.label(text=title, icon_value=ic)
    else:
        head.label(text=title, icon=icon)
    if info:
        r = head.row()
        r.alignment = "RIGHT"
        r.enabled = False
        r.label(text=info)
    if body is None or not card:
        return body
    return body.box().column()


def split_props(layout):
    col = layout.column()
    col.use_property_split = True
    col.use_property_decorate = False
    return col


def draw_forms(body, col, forms, cur, op_id):
    row = body.row(align=True)
    for k, label in forms:
        op = row.operator(op_id, text=label, depress=(k == cur))
        op.name = col.name
        op.form = k


def draw_icon_choices(body, col, items, cur, op_id, prop, columns=7, scale=2.0):
    grid = body.grid_flow(row_major=True, columns=columns, even_columns=True, even_rows=True, align=False)
    for k, label, ic in items:
        cell = grid.column(align=True)
        if ic:
            cell = cell.row()
            cell.alignment = "CENTER"
            cell = cell.column(align=True)
            cell.ui_units_x = scale
            cell.template_icon(icon_value=ic, scale=scale)
        r = cell.column(align=True)
        r.scale_y = 0.6 if ic else 1.0
        op = r.operator(op_id, text="" if ic else label, depress=(k == cur),
                        icon="CHECKMARK" if ic and k == cur else "NONE")
        op.name = col.name
        setattr(op, prop, k)
    name = next((label for k, label, ic in items if k == cur), "")
    if name:
        r = body.row()
        r.alignment = "CENTER"
        r.label(text=name)


def material_node(m):
    if not m or not m.node_tree:
        return None
    return next((n for n in m.node_tree.nodes if n.type == "GROUP" and n.node_tree and CE + " Map" in n.inputs), None)


def ce_image(n):
    s = n.inputs.get(CE + " Map")
    if s and s.is_linked and s.links[0].from_node.type == "TEX_IMAGE":
        return s.links[0].from_node
    return None


KINDS = (("agent", "Agents", "OUTLINER_OB_ARMATURE"), ("bangboo", "Bangboo", "GHOST_ENABLED"),
         ("npc", "NPC", "USER"), ("monster", "Monsters", "MONKEY"), ("weapon", "Weapons", "MOD_SCREW"),
         ("prop", "Props", "OBJECT_DATA"), ("other", "Other", "QUESTION"))


def model_label(p, c):
    fn = getattr(p, "model_label", None)
    return (fn(c) if fn else "") or c.name


def _char_rows(layout, cs, act, p):
    col = layout.box().column(align=True)
    for c in cs:
        on = c == act
        row = col.row(align=True)
        vis = core.char_visible(c.name)
        row.operator("hjt_shaders.char_visible", text="", icon="HIDE_OFF" if vis else "HIDE_ON").name = c.name
        op = row.operator(p.SHOW_OP, text=model_label(p, c), depress=on, icon="LAYER_ACTIVE" if on else "LAYER_USED")
        op.name = c.name
        q = row.row(align=True)
        if not c.get("gs_model_dir"):
            q.label(text="", icon="ERROR")
        q.operator("hjt_shaders.char_report", text="", icon="FILE_TEXT").name = c.name
        q.operator(p.REBUILD_OP, text="", icon="FILE_REFRESH").name = c.name
        if hasattr(p, "char_kind"):
            q.context_pointer_set("hjt_char", c)
            q.menu("HJT_MT_char_kind", text="", icon="DOWNARROW_HLT")
    if any(not c.get("gs_model_dir") for c in cs):
        r = layout.row()
        r.scale_y = 0.85
        r.label(text="Marked: no model folder stored, Apply its folder once", icon="ERROR")


def kinds_of(p):
    return getattr(p, "KINDS", None) or KINDS


def _browsing(context, act):
    s = context.scene.hjt_shaders
    return bool(s.list_for) and act is not None and s.list_for == act.name


def list_profile(context, p, act):
    q = core.get(context.scene.hjt_shaders.list_game) if _browsing(context, act) else None
    return q if q is not None and q.characters() else p


def _browse(context, game="", kind=""):
    s = context.scene.hjt_shaders
    p, act = core.shown(context)
    s.list_game = game or getattr(list_profile(context, p, act), "ID", "")
    s.char_tab = kind
    s.list_for = act.name if act else ""


def draw_games(body, games, p):
    bar = body.row(align=True)
    bar.scale_y = 1.35
    for q, n in games:
        ic = icons.get("game_" + getattr(q, "ICON", q.ID))
        kw = {"icon_value": ic} if ic else {"icon": "OUTLINER_COLLECTION"}
        bar.operator("hjt_shaders.list_game", text=str(n), depress=q == p, **kw).game = q.ID
    body.label(text=p.NAME)


def kind_icon(kid, fallback, p=None):
    folder = getattr(p, "KIND_ICON_DIR", "") if p else ""
    ic = icons.get_file("%s_kind_%s" % (p.ID, kid), os.path.join(folder, "kind_%s.png" % kid)) if folder else 0
    ic = ic or icons.get("kind_" + kid)
    return {"icon_value": ic} if ic else {"icon": fallback}


def draw_characters(body, context, p):
    act = p.active(context)
    games = [(q, len(q.characters())) for q in core.profiles() if hasattr(q, "characters")]
    games = [g for g in games if g[1]]
    if len(games) > 1:
        p = list_profile(context, p, act)
        draw_games(body, games, p)
    cs = p.characters()
    if not cs:
        body.label(text="None yet: pick a model folder and Apply", icon="INFO")
        return
    if not hasattr(p, "char_kind"):
        _char_rows(body, cs, act, p)
        return
    kinds = kinds_of(p)
    groups = {}
    for c in cs:
        groups.setdefault(p.char_kind(c), []).append(c)
    present = [k for k in kinds if groups.get(k[0])]
    tab = context.scene.hjt_shaders.char_tab if _browsing(context, act) else ""
    if tab not in groups:
        own = p.char_kind(act) if act in cs else ""
        tab = own if own in groups else present[0][0]
    bar = body.row(align=True)
    bar.scale_y = 1.35
    for kid, title, icon in present:
        op = bar.operator("hjt_shaders.char_tab", text=str(len(groups[kid])), depress=kid == tab, **kind_icon(kid, icon, p))
        op.kind = kid
    title, icon = next((t, i) for k, t, i in kinds if k == tab)
    head = body.row()
    head.label(text=title, **kind_icon(tab, icon, p))
    r = head.row()
    r.alignment = "RIGHT"
    r.enabled = False
    r.label(text="%d of %d" % (len(groups[tab]), len(cs)))
    _char_rows(body, groups[tab], act, p)


class HJT_OT_char_tab(bpy.types.Operator):
    bl_idname = "hjt_shaders.char_tab"
    bl_label = "Show Group"
    bl_options = {"INTERNAL"}
    kind: bpy.props.StringProperty()

    @classmethod
    def description(cls, context, props):
        p = list_profile(context, *core.shown(context))
        title = next((t for k, t, i in kinds_of(p) if k == props.kind), props.kind)
        return "Show the %s in the list" % title

    def execute(self, context):
        _browse(context, kind=self.kind)
        return {"FINISHED"}


class HJT_OT_list_game(bpy.types.Operator):
    bl_idname = "hjt_shaders.list_game"
    bl_label = "Show Game"
    bl_options = {"INTERNAL"}
    game: bpy.props.StringProperty()

    @classmethod
    def description(cls, context, props):
        p = core.get(props.game)
        return "Show the %s models in the list. The settings follow the model you select" % (p.NAME if p else props.game)

    def execute(self, context):
        _browse(context, game=self.game)
        return {"FINISHED"}


class HJT_OT_char_kind(bpy.types.Operator):
    bl_idname = "hjt_shaders.char_kind"
    bl_label = "Move to Group"
    bl_description = "Put this character in another group of the list (Auto = let the add-on decide from the model)"
    bl_options = {"UNDO"}
    name: bpy.props.StringProperty()
    kind: bpy.props.StringProperty()

    def execute(self, context):
        c = bpy.data.collections.get(self.name)
        if not c:
            return {"CANCELLED"}
        if self.kind:
            c["gs_kind"] = self.kind
        elif "gs_kind" in c.keys():
            del c["gs_kind"]
        return {"FINISHED"}


class HJT_MT_char_kind(bpy.types.Menu):
    bl_idname = "HJT_MT_char_kind"
    bl_label = "Group"

    def draw(self, context):
        c = getattr(context, "hjt_char", None)
        lay = self.layout
        if c is None:
            return
        cur = c.get("gs_kind", "")
        op = lay.operator("hjt_shaders.char_kind", text="Auto (from the model)", icon="CHECKBOX_HLT" if not cur else "CHECKBOX_DEHLT")
        op.name = c.name
        op.kind = ""
        lay.separator()
        p = core.get(c.get("gs_game", "")) or core.shown(context)[0]
        for kid, title, icon in kinds_of(p):
            kw = {"icon": "CHECKBOX_HLT"} if cur == kid else kind_icon(kid, icon, p)
            op = lay.operator("hjt_shaders.char_kind", text=title, **kw)
            op.name = c.name
            op.kind = kid


def _owner(sun, owner):
    return sun if owner == "object" else bpy.context.scene if owner == "scene" else sun.data


def _light_prop(box, sun, key, label, owner):
    idb = _owner(sun, owner)
    if key in idb.keys():
        box.prop(idb, '["%s"]' % key, text=label)
        return True
    return False


def draw_light(body, context, p):
    getter = getattr(p, "light_object", None)
    sun = getter(context) if getter else bpy.data.objects.get(getattr(p, "LIGHT_NAME", "") or "")
    if not sun or sun.type != "LIGHT":
        body.label(text="No light yet: Apply a model first", icon="INFO")
        return
    env = getattr(p, "env_lights", None)
    st = env(context) if env else None
    if st:
        op_id, name, on = st
        r = body.row(align=True)
        r.scale_y = 1.3
        op = r.operator(op_id, text="ENV Lights: On" if on else "ENV Lights: Off", icon="WORLD" if on else "LIGHT_SUN",
                        depress=on)
        op.name = name
        op.value = not on
    gs = getattr(context.scene, "hjt_shaders", None)
    if gs is not None and hasattr(p, "light_presets") and hasattr(gs, "light_area"):
        box = body.box()
        on = gs.light_game
        r = box.row(align=True)
        r.scale_y = 1.3
        r.prop(gs, "light_game", text="Game Lighting: On" if on else "Game Lighting: Off",
               icon="WORLD" if on else "LIGHT_SUN", toggle=True)
        c = split_props(box)
        c.enabled = on
        c.prop(gs, "light_area", text="Area")
        if hasattr(p, "light_weathers"):
            c.prop(gs, "light_weather", text="Weather")
        c.prop(gs, "light_hour", text="Time of day", slider=True)
    row = body.row(align=True)
    row.label(text=sun.name, icon="LIGHT_SUN")
    row.operator("hjt_shaders.select_light", text="", icon="RESTRICT_SELECT_OFF").name = sun.name
    sp = split_props(body.box())
    sp.prop(sun, "rotation_euler", text="Rotation")
    sp.separator(factor=0.5)
    sp.prop(sun.data, "color")
    sp.prop(sun.data, "energy", text="Strength")
    for key, label, owner in getattr(p, "LIGHT_PROPS", ()):
        _light_prop(sp, sun, key, label, owner)
    for gid, title, icon, props in getattr(p, "LIGHT_GROUPS", ()):
        if not any(k in _owner(sun, o).keys() for k, l, o in props):
            continue
        sub = section(body, p.ID, "light_" + gid, title, icon, closed=True, card=True)
        if sub:
            c = split_props(sub)
            for key, label, owner in props:
                _light_prop(c, sun, key, label, owner)


def draw_outline(body, context, p):
    sk = getattr(p, "OUTLINE_SCALE", "")
    if sk and sk in context.scene.keys():
        body.prop(context.scene, '["%s"]' % sk, text="Outline width")
    root = fx_kit.fx_root(p.active(context), p) if getattr(p, "FX_PREFIX", "") else None
    if root is None or not hasattr(root, "hjt_fx"):
        return
    col = body.column(align=True)
    row = col.split(factor=0.4, align=True)
    row.label(text="Outline color")
    row.prop(root.hjt_fx, "outline_color", text="")
    col.prop(root.hjt_fx, "outline_mix", text="Outline color mix", slider=True)


def outline_part(idb):
    return any("outline_of" in k for k in idb.keys())


def emission_materials(context, p):
    act = p.active(context)
    if not act:
        return []
    out, seen = [], set()
    for o in act.all_objects:
        if o.type != "MESH" or outline_part(o):
            continue
        for m in o.data.materials:
            if not m or m.name in seen or outline_part(m):
                continue
            seen.add(m.name)
            n = material_node(m)
            if n:
                out.append((m, n))
    return out


def emission_open(context, p):
    return any(ce_image(n) or n.inputs[CE].default_value for m, n in emission_materials(context, p))


def draw_emission(body, context, p):
    mats = emission_materials(context, p)
    if not mats:
        body.label(text="This game's shader has no Custom Emission inputs yet", icon="INFO")
        return
    used = [(m, n) for m, n in mats if ce_image(n) or n.inputs[CE].default_value]
    for m, n in used:
        box = body.box()
        img = ce_image(n)
        row = box.row(align=True)
        row.prop(n.inputs[CE], "default_value", text="")
        row.label(text=m.name, icon="MATERIAL")
        row.operator("hjt_shaders.emission_remove", text="", icon="X").material = m.name
        if img:
            box.template_ID(img, "image", new="image.new", open="image.open")
        else:
            box.operator("hjt_shaders.emission_add", text="Add texture", icon="TEXTURE").material = m.name
        r = box.row(align=True)
        r.prop(n.inputs[CE + " Color"], "default_value", text="")
        r.prop(n.inputs[CE + " Strength"], "default_value", text="Strength")
        if img:
            box.operator("hjt_shaders.emission_mask", text="Glow only where texture alpha is set",
                         depress=n.inputs[CE + " Mask"].is_linked, icon="IMAGE_ALPHA").material = m.name
    rest = [m for m, n in mats if (m, n) not in used]
    if rest:
        sub = section(body, p.ID, "emission_add", "Add to a material", "ADD", closed=bool(used))
        if sub:
            col = sub.column(align=True)
            for m in rest:
                col.operator("hjt_shaders.emission_add", text=m.name, icon="ADD").material = m.name


def post_node(p, key):
    post = getattr(p, "POST", None) or {}
    comp = bpy.data.node_groups.get(post.get("compositor", ""))
    name = post.get(key, "")
    if not comp or not name:
        return None
    return next((n for n in comp.nodes if n.type == "GROUP" and n.node_tree and n.node_tree.name == name), None)


def _game_label(n, sock, text):
    it = next((i for i in n.node_tree.interface.items_tree
               if getattr(i, "in_out", "") == "INPUT" and i.name == sock and hasattr(i, "default_value")), None)
    d = it.default_value if it else None
    if isinstance(d, float) and abs(d - 1.0) < 1e-6:
        return "%s (1 = game)" % text
    if isinstance(d, float):
        return "%s (game %g)" % (text, d)
    return text


def draw_grade(body, context, p):
    gn = post_node(p, "grade")
    if not gn:
        body.label(text="No compositor grade yet: Apply a model first", icon="INFO")
        return
    for s in ("On", "LUT", "Mix", "Exposure", "Invert", "Tint Amount", "Tint Dark", "Tint Bright"):
        if s in gn.inputs:
            body.prop(gn.inputs[s], "default_value", text=s)


def draw_bloom(body, context, p):
    bn = post_node(p, "bloom")
    if not bn:
        body.label(text="No compositor bloom yet: Apply a model first", icon="INFO")
        return
    body.prop(bn.inputs["Bloom"], "default_value", text="Bloom")
    body.prop(bn.inputs["Preset"], "default_value", text="Preset")
    col = body.column(align=True)
    col.prop(bn.inputs["Threshold"], "default_value", text=_game_label(bn, "Threshold", "Threshold"))
    col.prop(bn.inputs["Strength"], "default_value", text="Strength (1 = game)")
    tn = post_node(p, "tonemap")
    if tn:
        body.separator()
        body.prop(tn.inputs["Tonemap"], "default_value", text="Game tonemap (UberPost LUT)")
        col = body.column(align=True)
        if "Preset" in tn.inputs:
            col.prop(tn.inputs["Preset"], "default_value", text="Preset")
        col.prop(tn.inputs["LUT"], "default_value", text="Scene LUT")
        col.prop(tn.inputs["Exposure"], "default_value", text="Exposure")


def draw_props(body, context, p):
    act = p.active(context)
    rows = p.prop_rows(act)
    if len(rows) > 1:
        r = body.row(align=True)
        for text, value in (("All on", True), ("All off", False)):
            op = r.operator("hjt_shaders.prop_show", text=text)
            op.name = act.name
            op.value = value
    col = body.column(align=True)
    for i in range(0, len(rows), 2):
        line = col.row(align=True)
        for part, label, on in rows[i:i + 2]:
            op = line.operator("hjt_shaders.prop_show", text=label, depress=on, icon="HIDE_OFF" if on else "HIDE_ON")
            op.name = act.name
            op.part = part
            op.value = not on


SHARED = {
    "characters": ("Characters", "OUTLINER_COLLECTION", False, draw_characters),
    "light": ("Light", "LIGHT_SUN", False, draw_light),
    "emission": ("Custom emission", "LIGHT", None, draw_emission),
    "fx_speed": ("Effect animation speed", "TIME", False, fx_kit.draw_fx_speed),
    "fx_editor": ("Effects", "SHADERFX", False, fx_kit.draw_fx_only),
    "status": ("Status effect", "FREEZE", False, fx_kit.draw_status),
    "looks": ("Looks", "MATERIAL", False, looks.draw),
    "props": ("Props", "OBJECT_DATA", False, draw_props),
    "grade": ("Character LUT grade", "COLOR", True, draw_grade),
    "bloom": ("Bloom + tonemap (game)", "LIGHT_SUN", True, draw_bloom),
}
ALWAYS = ("characters", "light", "grade", "bloom")


def draw_missing(layout, col):
    from . import datacheck
    info = datacheck.get(col)
    if not info:
        return
    mats, texs, meshes = info.get("materials") or [], info.get("textures") or {}, info.get("meshes") or []
    parts = []
    if mats:
        parts.append("%d material%s" % (len(mats), "" if len(mats) == 1 else "s"))
    if texs:
        parts.append("%d texture%s" % (len(texs), "" if len(texs) == 1 else "s"))
    if meshes:
        parts.append("%d part%s without material" % (len(meshes), "" if len(meshes) == 1 else "s"))
    if not parts:
        return
    box = layout.box()
    head, body = box.panel("hjt_missing_%s" % col.name, default_closed=True)
    head.alert = True
    head.label(text="Missing game data: " + ", ".join(parts), icon="ERROR")
    if not body:
        return
    c = body.column(align=True)
    c.label(text="The export does not have these, so the parts that use them")
    c.label(text="show default colours and effects. Export the model again, then Rebuild.")
    for m in mats:
        body.label(text=m, icon="MATERIAL")
    for m in meshes:
        body.label(text=m + "  (no material in the export)", icon="MESH_DATA")
    for t, users in texs.items():
        r = body.column(align=True)
        r.label(text=t, icon="TEXTURE")
        sub = r.row()
        sub.enabled = False
        sub.label(text="      used by " + ", ".join(users[:2]) + (" +%d more" % (len(users) - 2) if len(users) > 2 else ""))


def draw_needs_rebuild(layout, col, p):
    if not hasattr(p, "needs_rebuild") or not getattr(p, "REBUILD_OP", None):
        return
    try:
        miss = p.needs_rebuild(col)
    except Exception:
        return
    if not miss:
        return
    box = layout.box()
    head, body = box.panel("hjt_rebuild_%s" % col.name, default_closed=True)
    head.alert = True
    head.label(text="%d part%s without outline: Rebuild this model" % (len(miss), "" if len(miss) == 1 else "s"),
               icon="ERROR")
    r = box.row()
    r.scale_y = 1.2
    r.operator(p.REBUILD_OP, text="Rebuild " + col.name, icon="FILE_REFRESH").name = col.name
    if not body:
        return
    c = body.column(align=True)
    c.label(text="These parts are new (separated, duplicated or renamed),")
    c.label(text="so they get their outline only after a Rebuild.")
    for n in miss[:12]:
        body.label(text=n, icon="MESH_DATA")
    if len(miss) > 12:
        body.label(text="+%d more" % (len(miss) - 12))


EXTRA = {}

TABS = (("look", "Look", "MATERIAL"), ("light", "Light", "LIGHT_SUN"), ("face", "Face", "USER"),
        ("fx", "FX", "SHADERFX"), ("post", "Post", "NODE_COMPOSITING"))
TAB_OF = {"forms": "look", "outfits": "look", "looks": "look", "props": "look", "features": "look",
          "light": "light", "rim": "light",
          "head_fx": "face", "face_target": "face", "screen": "face", "expression": "face", "bangboo": "face",
          "hair_shadow": "face", "see_through": "face",
          "fx_speed": "fx", "fx_editor": "fx", "status": "fx", "emission": "fx", "gun_eye": "fx", "wengine": "fx",
          "grade": "post", "bloom": "post"}

FEATURE_GROUPS = (("Surface", ("Specular", "Metal", "SSS", "MatCap", "Cloth Shading")),
                  ("Shadow", ("Self Shadow", "Soft Shadows", "Shadow Ramp", "Hair Shadow", "See Through")),
                  ("Edges", ("Rim", "Outline", "Nose Line")),
                  ("Glow", ("Emission",)))


def add_section(sid, title, icon, closed, draw, show, tab=""):
    EXTRA[sid] = (title, icon, closed, draw, show, tab)


def remove_section(sid):
    EXTRA.pop(sid, None)


def tab_of(p, sid, tab=""):
    return tab or (getattr(p, "UI_TAB_OF", None) or {}).get(sid) or TAB_OF.get(sid, "look")


def feature_cells(layout, p, names):
    group_of = {n: g for g, ns in FEATURE_GROUPS for n in ns}
    group_of.update(getattr(p, "FEATURE_GROUP_OF", None) or {})
    rank = {n: i for g, ns in FEATURE_GROUPS for i, n in enumerate(ns)}
    present = {}
    for n in names:
        present.setdefault(group_of.get(n, "Other"), []).append(n)
    cells = {}
    for g in [g for g, ns in FEATURE_GROUPS] + ["Other"]:
        if g not in present:
            continue
        box = layout.box()
        box.label(text=g)
        col = box.column(align=True)
        ns = sorted(present[g], key=lambda n: rank.get(n, 99))
        for i in range(0, len(ns), 2):
            pair = ns[i:i + 2]
            if len(pair) == 1:
                cells[pair[0]] = col.row(align=True)
                continue
            sp = col.split(factor=0.5, align=True)
            for n in pair:
                cells[n] = sp.row(align=True)
    return cells


def _entries(context, p, act, specs):
    out, extra_done = [], False

    def extras():
        for sid, (title, icon, closed, draw, show, tab) in list(EXTRA.items()):
            try:
                if show(context, p, act):
                    out.append((sid, tab_of(p, sid, tab), ("extra", title, icon, closed, draw)))
            except Exception:
                continue

    for spec in specs:
        if spec == "light" and not extra_done:
            extras()
            extra_done = True
        if isinstance(spec, str):
            if spec == "characters" or (not act and spec not in ALWAYS):
                continue
            out.append((spec, tab_of(p, spec), ("shared", spec)))
        elif act:
            out.append((spec[0], tab_of(p, spec[0]), ("profile",) + tuple(spec[1:])))
    if not extra_done:
        extras()
    return out


def _draw_entry(col, context, p, act, sid, what):
    if what[0] == "shared":
        title, icon, closed, fn = SHARED[sid]
        if closed is None:
            closed = not emission_open(context, p)
        body = section(col, p.ID, sid, title, icon, closed, card=True)
        if body:
            fn(body, context, p)
    elif what[0] == "extra":
        title, icon, closed, draw = what[1:]
        body = section(col, p.ID, sid, title, icon, closed, card=True)
        if body:
            draw(body, context, p, act)
    else:
        title, icon, closed, fn = what[1:5]
        body = section(col, p.ID, sid, title, icon, closed, card=True)
        if body:
            fn(body, context)


def draw_tabs(layout, context, present):
    gs = context.scene.hjt_shaders
    cur = gs.ui_tab if gs.ui_tab in present else present[0]
    bar = layout.row(align=True)
    bar.scale_y = 1.3
    for tid, title, icon in TABS:
        if tid in present:
            ic = icons.get("tab_" + tid)
            kw = {"icon_value": ic} if ic else {"icon": icon}
            bar.operator("hjt_shaders.ui_tab", text=title, depress=tid == cur, **kw).tab = tid
    return cur


def draw_models(col, context, p, act, notes=True):
    title, icon, closed, fn = SHARED["characters"]
    if hasattr(p, "char_kind"):
        title = "Models"
    body = section(col, p.ID, "characters", title, icon, closed, info=str(len(core.models())))
    if body:
        fn(body, context, p)
    if act and notes:
        draw_missing(col, act)
        draw_needs_rebuild(col, act, p)


def draw_profile(layout, context, p):
    act = p.active(context) if hasattr(p, "active") else None
    col = layout.column()
    specs = list(p.ui_sections(context))
    if "characters" in specs:
        draw_models(col, context, p, act)
    entries = _entries(context, p, act, specs)
    present = [t for t, ti, ic in TABS if any(e[1] == t for e in entries)]
    if not present:
        return
    col.separator(factor=0.5)
    cur = draw_tabs(col, context, present)
    for sid, tab, what in entries:
        if tab == cur:
            _draw_entry(col, context, p, act, sid, what)


class HJT_OT_ui_tab(bpy.types.Operator):
    bl_idname = "hjt_shaders.ui_tab"
    bl_label = "Show Tab"
    bl_options = {"INTERNAL"}
    tab: bpy.props.StringProperty()

    @classmethod
    def description(cls, context, props):
        return {"look": "Shader features, looks and forms of the active model",
                "light": "The model's own light, rim light and shadow",
                "face": "Face, head and expression settings",
                "fx": "Effects, status effects and custom emission",
                "post": "Color grade, bloom and tonemap"}.get(props.tab, "")

    def execute(self, context):
        context.scene.hjt_shaders.ui_tab = self.tab
        return {"FINISHED"}


class HJT_OT_prop_show(bpy.types.Operator):
    bl_idname = "hjt_shaders.prop_show"
    bl_label = "Show Prop"
    bl_options = {"REGISTER", "UNDO"}
    name: bpy.props.StringProperty(options={"SKIP_SAVE"})
    part: bpy.props.StringProperty(options={"SKIP_SAVE"})
    value: bpy.props.BoolProperty(options={"SKIP_SAVE"})

    @classmethod
    def description(cls, context, props):
        col = bpy.data.collections.get(props.name)
        tip = getattr(core.get(col.get("gs_game", "")) if col else None, "PROP_TIP", "The game only shows it during a skill")
        return "%s %s. %s. Rebuild keeps your choice" % (
            "Show" if props.value else "Hide", props.part or "every prop of this model", tip)

    def execute(self, context):
        col = bpy.data.collections.get(self.name)
        p = core.get(col.get("gs_game", "")) if col else None
        if p is None or not hasattr(p, "set_props"):
            return {"CANCELLED"}
        parts = [part for part, label, on in p.prop_rows(col) if on != self.value and self.part in ("", part)]
        if parts:
            p.set_props(col, parts, self.value)
        return {"FINISHED"}


class HJT_OT_select_light(bpy.types.Operator):
    bl_idname = "hjt_shaders.select_light"
    bl_label = "Select Light"
    bl_description = "Select this game's sun and make it active (rotate it with R in the viewport)"
    name: bpy.props.StringProperty()

    def execute(self, context):
        o = bpy.data.objects.get(self.name)
        if not o:
            return {"CANCELLED"}
        if o.name not in context.view_layer.objects:
            self.report({"WARNING"}, "Show the model first")
            return {"CANCELLED"}
        for s in context.selected_objects:
            s.select_set(False)
        o.hide_select = False
        o.select_set(True)
        context.view_layer.objects.active = o
        return {"FINISHED"}


class HJT_OT_emission_add(bpy.types.Operator):
    bl_idname = "hjt_shaders.emission_add"
    bl_label = "Add Custom Emission"
    bl_description = "Add an Image Texture wired to this material's Custom Emission Map and turn custom emission on"
    bl_options = {"REGISTER", "UNDO"}
    material: bpy.props.StringProperty()

    def execute(self, context):
        m = bpy.data.materials.get(self.material)
        n = material_node(m)
        if not n:
            self.report({"ERROR"}, "No shader node with Custom Emission inputs in " + self.material)
            return {"CANCELLED"}
        if not ce_image(n):
            img = m.node_tree.nodes.new("ShaderNodeTexImage")
            img.label = "Custom emission texture"
            img.location = (n.location.x - 420, n.location.y - 900)
            m.node_tree.links.new(img.outputs["Color"], n.inputs[CE + " Map"])
        n.inputs[CE].default_value = True
        return {"FINISHED"}


class HJT_OT_emission_remove(bpy.types.Operator):
    bl_idname = "hjt_shaders.emission_remove"
    bl_label = "Remove Custom Emission"
    bl_description = "Remove the custom emission texture from this material and turn custom emission off"
    bl_options = {"REGISTER", "UNDO"}
    material: bpy.props.StringProperty()

    def execute(self, context):
        m = bpy.data.materials.get(self.material)
        n = material_node(m)
        if not n:
            return {"CANCELLED"}
        for name in (CE + " Map", CE + " Mask"):
            s = n.inputs.get(name)
            if s and s.is_linked and s.links[0].from_node.type == "TEX_IMAGE":
                m.node_tree.nodes.remove(s.links[0].from_node)
        n.inputs[CE].default_value = False
        return {"FINISHED"}


class HJT_OT_emission_mask(bpy.types.Operator):
    bl_idname = "hjt_shaders.emission_mask"
    bl_label = "Texture Alpha as Mask"
    bl_description = "Use the custom emission texture's alpha as the emission mask (only those parts glow)"
    bl_options = {"REGISTER", "UNDO"}
    material: bpy.props.StringProperty()

    def execute(self, context):
        m = bpy.data.materials.get(self.material)
        n = material_node(m)
        img = ce_image(n) if n else None
        if not img:
            return {"CANCELLED"}
        s = n.inputs[CE + " Mask"]
        if s.is_linked:
            for l in list(s.links):
                m.node_tree.links.remove(l)
        else:
            m.node_tree.links.new(img.outputs["Alpha"], s)
        return {"FINISHED"}


classes = (HJT_OT_select_light, HJT_OT_emission_add, HJT_OT_emission_remove, HJT_OT_emission_mask, HJT_OT_char_kind,
           HJT_OT_char_tab, HJT_OT_list_game, HJT_MT_char_kind, HJT_OT_ui_tab, HJT_OT_prop_show)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
