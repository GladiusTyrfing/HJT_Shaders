import bpy

from . import core

CE = "Custom Emission"


def section(layout, pid, sid, title, icon="NONE", closed=False):
    head, body = layout.panel("gs_%s_%s" % (pid, sid), default_closed=closed)
    head.label(text=title, icon=icon)
    return body


def material_node(m):
    if not m or not m.node_tree:
        return None
    return next((n for n in m.node_tree.nodes if n.type == "GROUP" and n.node_tree and CE + " Map" in n.inputs), None)


def ce_image(n):
    s = n.inputs.get(CE + " Map")
    if s and s.is_linked and s.links[0].from_node.type == "TEX_IMAGE":
        return s.links[0].from_node
    return None


def draw_characters(body, context, p):
    cs = p.characters()
    act = p.active(context)
    if not cs:
        body.label(text="None yet: pick a model folder and Apply", icon="INFO")
        return
    col = body.column(align=True)
    for c in cs:
        row = col.row(align=True)
        vis = core.char_visible(c.name)
        row.operator("hjt_shaders.char_visible", text="", icon="HIDE_OFF" if vis else "HIDE_ON", depress=vis).name = c.name
        op = row.operator(p.SHOW_OP, text=c.name, depress=(c == act), icon="RADIOBUT_ON" if c == act else "RADIOBUT_OFF")
        op.name = c.name
        row.operator(p.REBUILD_OP, text="", icon="FILE_REFRESH").name = c.name
        if not c.get("gs_model_dir"):
            col.label(text="No model folder stored: Apply its folder once", icon="INFO")


def _owner(sun, owner):
    return sun if owner == "object" else bpy.context.scene if owner == "scene" else sun.data


def _light_prop(box, sun, key, label, owner):
    idb = _owner(sun, owner)
    if key in idb.keys():
        box.prop(idb, '["%s"]' % key, text=label)
        return True
    return False


def draw_light(body, context, p):
    sun = bpy.data.objects.get(getattr(p, "LIGHT_NAME", "") or "")
    if not sun or sun.type != "LIGHT":
        body.label(text="No light yet: Apply a model first", icon="INFO")
        return
    row = body.row(align=True)
    row.label(text=sun.name, icon="LIGHT_SUN")
    row.operator("hjt_shaders.select_light", text="", icon="RESTRICT_SELECT_OFF").name = sun.name
    col = body.column(align=True)
    col.prop(sun, "rotation_euler", text="Rotation")
    body.prop(sun.data, "color")
    body.prop(sun.data, "energy", text="Strength")
    for key, label, owner in getattr(p, "LIGHT_PROPS", ()):
        _light_prop(body, sun, key, label, owner)
    for gid, title, icon, props in getattr(p, "LIGHT_GROUPS", ()):
        if not any(k in _owner(sun, o).keys() for k, l, o in props):
            continue
        sub = section(body, p.ID, "light_" + gid, title, icon, closed=False)
        if sub:
            c = sub.column(align=True)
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
    for spec in p.ui_sections(context):
        if isinstance(spec, str):
            title, icon, closed, fn = SHARED[spec]
            if spec != "characters" and not act and spec != "light":
                continue
            if closed is None:
                closed = not emission_open(context, p)
            sid = spec
            if spec == "emission" and act:
                title = "Custom emission: " + act.name
            body = section(layout, p.ID, sid, title, icon, closed)
            if body:
                fn(body, context, p)
            continue
        sid, title, icon, closed, fn = spec
        body = section(layout, p.ID, sid, title, icon, closed)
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


classes = (HJT_OT_select_light, HJT_OT_emission_add, HJT_OT_emission_remove, HJT_OT_emission_mask)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
