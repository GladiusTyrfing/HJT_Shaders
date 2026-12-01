import bpy

from . import core


class HJT_Prefs(bpy.types.AddonPreferences):
    bl_idname = __package__

    auto_reload: bpy.props.BoolProperty(name="Auto reload on file change", default=True,
                                        description="Reload the addon when its source files change")
    auto_update_check: bpy.props.BoolProperty(name="Check for updates", default=True,
                                              description="Look for a newer version on GitHub when Blender starts and every "
                                                          "hour while it is open, and show a popup when one is found")
    use_fbx_plus: bpy.props.BoolProperty(name="Import with HJT FBX+", default=True,
                                         description="Import game models with HJT FBX+ when it is installed")
    write_logs: bpy.props.BoolProperty(name="Write logs", default=True,
                                       description="Keep a log of add-on errors and crashes (no personal or PC information) "
                                                   "so problems are easier to report")

    def draw(self, context):
        from . import dev_reload, icons
        l = self.layout
        icons.discord_button(l, text="Join the HJT Studio Discord: help, questions and updates")
        l.prop(self, "auto_update_check")
        l.prop(self, "use_fbx_plus")
        l.prop(self, "write_logs")
        if dev_reload.DEV:
            l.prop(self, "auto_reload")


class HJT_Settings(bpy.types.PropertyGroup):
    game: bpy.props.EnumProperty(name="Game", items=core.profile_items)
    model_dir: bpy.props.StringProperty(name="Model", subtype="FILE_PATH",
                                        description="The exported character: its folder (model, materials, textures), a model file "
                                                    "(.fbx, .uemodel, .obj) or an archive (.zip, .7z, .rar, unpacked next to it). "
                                                    "Imported with HJT FBX+")
    save_after: bpy.props.BoolProperty(name="Save after apply", default=True,
                                       description="Save the .blend after applying (only if it has a file path)")
    character: bpy.props.StringProperty(name="Character")


classes = (HJT_Prefs, HJT_Settings)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.hjt_shaders = bpy.props.PointerProperty(type=HJT_Settings)


def unregister():
    del bpy.types.Scene.hjt_shaders
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
