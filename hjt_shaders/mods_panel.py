import bpy

from . import core, ui_kit

VALUES = {"NodeSocketFloat", "NodeSocketInt", "NodeSocketBool", "NodeSocketVector", "NodeSocketColor", "NodeSocketMenu"}


def model_of(o):
    if o is None or o.type != "MESH":
        return None
    return next((c for c in bpy.data.collections if c.get("gs_game") and o.name in c.all_objects), None)


def _inputs(m):
    ng = getattr(m, "node_group", None)
    if ng is None:
        return
    vals = m.properties.inputs
    for i in ng.interface.items_tree:
        if getattr(i, "in_out", "") == "INPUT":
            s = getattr(vals, i.identifier, None)
            if s is not None and hasattr(s, "value"):
                yield i, s


def source_of(o):
    if not any(k.endswith("_of") for k in o.keys()):
        return None
    for m in o.modifiers:
        for i, s in _inputs(m):
            if i.socket_type == "NodeSocketObject" and s.value is not None and s.value != o:
                return s.value
    return None


def parts(col, o, prefix):
    base = source_of(o) or o
    out = [(base, m) for m in base.modifiers if core.shader_mod(m, prefix)]
    for x in bpy.data.objects:
        if x != base and x.type == "MESH" and source_of(x) == base:
            out += [(x, m) for m in x.modifiers if core.shader_mod(m, prefix)]
    return base, out


def compositor_effect(scene, p):
    return core.comp_effect(scene, (getattr(p, "POST", None) or {}).get("compositor", ""))


class HJT_OT_select_part(bpy.types.Operator):
    bl_idname = "hjt_shaders.select_part"
    bl_label = "Select Object"
    bl_description = "Select the object this modifier is on"
    bl_options = {"UNDO"}
    name: bpy.props.StringProperty()

    def execute(self, context):
        o = context.view_layer.objects.get(self.name)
        if o is None:
            self.report({"WARNING"}, "%s is not in this view layer, show its model first" % self.name)
            return {"CANCELLED"}
        core.leave_edit_mode(context)
        for x in context.selected_objects:
            x.select_set(False)
        o.select_set(True)
        context.view_layer.objects.active = o
        if not o.select_get():
            self.report({"WARNING"}, "%s is hidden, show it in the Outliner to select it" % self.name)
        return {"FINISHED"}


class HJT_OT_open_compositor(bpy.types.Operator):
    bl_idname = "hjt_shaders.open_compositor"
    bl_label = "Open Scene Effects"
    bl_description = "Open the compositor tab, which lists every compositor effect of the scene"

    @classmethod
    def poll(cls, context):
        return getattr(context.space_data, "type", "") == "PROPERTIES"

    def execute(self, context):
        context.space_data.context = "COMPOSITOR"
        return {"FINISHED"}


class HJT_PT_modifiers(bpy.types.Panel):
    bl_idname = "HJT_PT_modifiers"
    bl_label = "HJT Shaders"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "modifier"

    @classmethod
    def poll(cls, context):
        return model_of(context.object) is not None

    def draw(self, context):
        o = context.object
        col = model_of(o)
        p = core.get(col["gs_game"])
        if p is None:
            return
        prefix = core.mod_prefix(p)
        base, rows = parts(col, o, prefix)
        l = self.layout
        if base != o:
            r = l.row(align=True)
            r.label(text="Part of %s" % base.name, icon="MESH_DATA")
            r.operator("hjt_shaders.select_part", text="", icon="RESTRICT_SELECT_OFF").name = base.name
        box = l.box().column()
        box.label(text="Shader modifiers", icon="MODIFIER")
        if not rows:
            box.label(text="None on this part")
        for x, m in rows:
            self.draw_modifier(box, x, m, prefix, o)
        box = l.box().column()
        box.label(text="Compositor", icon="NODE_COMPOSITING")
        e = compositor_effect(context.scene, p)
        r = box.row(align=True)
        if e is None:
            r.label(text="Not set up yet: use Rebuild All")
        else:
            r.label(text=e.node_group.name)
            r.prop(e, "enable_for_preview", text="")
            r.prop(e, "enable_for_render", text="")
        r.operator("hjt_shaders.open_compositor", text="", icon="PROPERTIES")
        if any("Outline" in m.name for _x, m in rows) and p.active(context) == col:
            box = l.box().column()
            box.label(text="Outline")
            ui_kit.draw_outline(box, context, p)

    def draw_modifier(self, box, x, m, prefix, current):
        vals = [(i, s) for i, s in _inputs(m) if i.socket_type in VALUES and not getattr(i, "hide_in_modifier", False)]
        r = box.row(align=True)
        if vals:
            r.prop(m, "show_expanded", text="", emboss=False)
        else:
            r.label(text="", icon="BLANK1")
        r.label(text=m.name[len(prefix):], icon="GEOMETRY_NODES" if m.type == "NODES" else "MODIFIER")
        r.prop(m, "show_viewport", text="")
        r.prop(m, "show_render", text="")
        s = r.row(align=True)
        s.enabled = x != current
        s.operator("hjt_shaders.select_part", text="", icon="RESTRICT_SELECT_OFF").name = x.name
        if vals and m.show_expanded:
            c = ui_kit.split_props(box.box())
            c.label(text=x.name, icon="OBJECT_DATA")
            for i, v in vals:
                c.prop(v, "value", text=i.name)


classes = (HJT_OT_select_part, HJT_OT_open_compositor, HJT_PT_modifiers)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)