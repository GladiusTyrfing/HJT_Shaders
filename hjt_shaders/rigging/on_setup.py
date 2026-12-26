import bpy

from . import bodies
from . import body
from . import ui

SID = "rig"
PROP = "hjt_rig_setup"


class HJT_RigSetup(ui.RigOptions, bpy.types.PropertyGroup):
    use: bpy.props.BoolProperty(name="Rig the model", default=False,
                                description="Build the body rig right after the shader is applied")


class Step:
    def ready(self, p):
        return bodies.rig_data(p.ID) is not None

    def draw(self, layout, context):
        st = getattr(context.window_manager, PROP)
        on = ui._rigify_on(context)
        r = layout.row()
        r.scale_y = 1.3
        r.enabled = on
        r.prop(st, "use", icon="ARMATURE_DATA", toggle=True)
        if not on:
            layout.label(text="The rig needs Rigify, which comes with Blender.", icon="INFO")
            layout.operator("hjt_shaders.rig_enable_rigify", icon="CHECKMARK")
        elif st.use:
            st.draw_options(layout)

    def job(self, context):
        st = getattr(context.window_manager, PROP)
        if not st.use or not ui._rigify_on(context):
            return None
        given = st.chosen()

        def run(context, col):
            why = body.can_rig(col, context) if col is not None else "The model was not found"
            if why:
                return "Not rigged: %s" % why
            try:
                body.rig_body(context, col, given)
            except body.RigError as e:
                return "Not rigged: %s" % e
            return ""
        return run


CLASSES = [HJT_RigSetup]


def hook():
    from .. import ops
    setattr(bpy.types.WindowManager, PROP, bpy.props.PointerProperty(type=HJT_RigSetup))
    if hasattr(ops, "add_setup_step"):
        ops.add_setup_step(SID, Step())


def unhook():
    from .. import ops
    if hasattr(ops, "remove_setup_step"):
        ops.remove_setup_step(SID)
    if hasattr(bpy.types.WindowManager, PROP):
        delattr(bpy.types.WindowManager, PROP)
