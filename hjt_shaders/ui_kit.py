import bpy

from . import core, icons

CE = "Custom Emission"


def section(layout, pid, sid, title, icon="NONE", closed=False, info="", card=False):
    head, body = layout.panel("gs_%s_%s" % (pid, sid), default_closed=closed)
    ic = icons.get("sec_" + sid)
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


def _char_rows(layout, cs, act, p):
    col = layout.box().column(align=True)
    for c in cs:
        on = c == act
        row = col.row(align=True)
        vis = core.char_visible(c.name)
        q = row.row(align=True)
        q.emboss = "NONE"
        q.operator("hjt_shaders.char_visible", text="", icon="HIDE_OFF" if vis else "HIDE_ON").name = c.name
        n = row.row(align=True)
        if not on:
            n.emboss = "NONE"
        op = n.operator(p.SHOW_OP, text=c.name, depress=on, icon="LAYER_ACTIVE" if on else "LAYER_USED")
        op.name = c.name
        q = row.row(align=True)
        q.emboss = "NONE"
        if not c.get("gs_model_dir"):
            q.label(text="", icon="ERROR")
        q.operator(p.REBUILD_OP, text="", icon="FILE_REFRESH").name = c.name
        if hasattr(p, "char_kind"):
            q.context_pointer_set("hjt_char", c)
            q.menu("HJT_MT_char_kind", text="", icon="DOWNARROW_HLT")
    if any(not c.get("gs_model_dir") for c in cs):
        r = layout.row()
        r.scale_y = 0.85
        r.label(text="Marked: no model folder stored, Apply its folder once", icon="ERROR")


def kind_icon(kid, fallback):
    ic = icons.get("kind_" + kid)
    return {"icon_value": ic} if ic else {"icon": fallback}


def draw_characters(body, context, p):
    cs = p.characters()
    act = p.active(context)
    if not cs:
        body.label(text="None yet: pick a model folder and Apply", icon="INFO")
        return
    if not hasattr(p, "char_kind"):
        _char_rows(body, cs, act, p)
        return
    groups = {}
    for c in cs:
        groups.setdefault(p.char_kind(c), []).append(c)
    present = [k for k in KINDS if groups.get(k[0])]
    tab = context.scene.hjt_shaders.char_tab
    if tab not in groups:
        own = p.char_kind(act) if act else ""
        tab = own if own in groups else present[0][0]
    bar = body.row(align=True)
    bar.scale_y = 1.35
    for kid, title, icon in present:
        op = bar.operator("hjt_shaders.char_tab", text=str(len(groups[kid])), depress=kid == tab, **kind_icon(kid, icon))
        op.kind = kid
    title, icon = next((t, i) for k, t, i in KINDS if k == tab)
    head = body.row()
    head.label(text=title, **kind_icon(tab, icon))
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
        title = next((t for k, t, i in KINDS if k == props.kind), props.kind)
        return "Show the %s in the list" % title

    def execute(self, context):
        context.scene.hjt_shaders.char_tab = self.kind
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
        for kid, title, icon in KINDS:
            kw = {"icon": "CHECKBOX_HLT"} if cur == kid else kind_icon(kid, icon)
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


def emission_materials(context, p):
    act = p.active(context)
    if not act:
        return []
    out, seen = [], set()
    for o in act.all_objects:
        if o.type != "MESH" or o.get("zzz_outline_of") or o.get("gs_outline_of"):
            continue
        for m in o.data.materials:
            if not m or m.name in seen or m.get("zzz_outline_of") or m.get("gs_outline_of"):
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


SHARED = {
    "characters": ("Characters", "OUTLINER_COLLECTION", False, draw_characters),
    "light": ("Light", "LIGHT_SUN", False, draw_light),
    "emission": ("Custom emission", "LIGHT", None, draw_emission),
}


def draw_profile(layout, context, p):
    act = p.active(context) if hasattr(p, "active") else None
    col = layout.column()
    for spec in p.ui_sections(context):
        if isinstance(spec, str):
            title, icon, closed, fn = SHARED[spec]
            if spec != "characters" and not act and spec != "light":
                continue
            if closed is None:
                closed = not emission_open(context, p)
            info = ""
            if spec == "characters":
                info = str(len(p.characters()))
                if hasattr(p, "char_kind"):
                    title = "Models"
            body = section(col, p.ID, spec, title, icon, closed, info=info, card=spec != "characters")
            if body:
                fn(body, context, p)
            continue
        sid, title, icon, closed, fn = spec
        body = section(col, p.ID, sid, title, icon, closed, card=True)
        if body:
            fn(body, context)


class HJT_OT_select_light(bpy.types.Operator):
    bl_idname = "hjt_shaders.select_light"
    bl_label = "Select Light"
    bl_description = "Select this game's sun and make it active (rotate it with R in the viewport)"
    name: bpy.props.StringProperty()

    def execute(self, context):
        o = bpy.data.objects.get(self.name)
        if not o:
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
           HJT_OT_char_tab, HJT_MT_char_kind)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
