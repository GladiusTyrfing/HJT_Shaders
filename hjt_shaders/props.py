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
        from . import dev_reload, icons, updater
        l = self.layout
        box = l.box()
        row = box.row()
        logo = icons.get("hjt_logo")
        if logo:
            row.template_icon(icon_value=logo, scale=3.0)
        col = row.column(align=True)
        col.separator(factor=0.6)
        col.label(text="HJT Shaders  v%s" % updater.current_version())
        col.label(text="Game toon shaders for Blender by HJT Studio")
        links = row.column(align=True)
        links.scale_y = 1.2
        links.separator(factor=0.6)
        icons.discord_button(links, text="Discord Server")
        icons.github_button(links, text="GitHub")
        links.operator("hjt_shaders.whats_new", text="What's New", icon="INFO").show_all = True
        grid = l.grid_flow(row_major=True, columns=2, even_columns=True, align=False)
        groups = [("Updates", "", "FILE_REFRESH", ("auto_update_check",)),
                  ("Import", "sec_import_opts", "IMPORT", ("use_fbx_plus",)),
                  ("Logs", "sec_logs", "TEXT", ("write_logs",))]
        if dev_reload.DEV:
            groups.append(("Developer", "", "CONSOLE", ("auto_reload",)))
        for title, name, fallback, props in groups:
            b = grid.box()
            ic = icons.get(name) if name else 0
            if ic:
                b.label(text=title, icon_value=ic)
            else:
                b.label(text=title, icon=fallback)
            for p in props:
                b.prop(self, p)


class HJT_Settings(bpy.types.PropertyGroup):
    game: bpy.props.EnumProperty(name="Game", items=core.profile_items)
    model_dir: bpy.props.StringProperty(name="Model", subtype="FILE_PATH",
                                        description="The exported character: its folder (model, materials, textures), a model file "
                                                    "(.fbx, .uemodel, .obj) or an archive (.zip, .7z, .rar, unpacked next to it). "
                                                    "Imported with HJT FBX+")
    save_after: bpy.props.BoolProperty(name="Save after apply", default=True,
                                       description="Save the .blend after applying (only if it has a file path)")
    character: bpy.props.StringProperty(name="Character")
    char_tab: bpy.props.StringProperty(name="Character Group")


classes = (HJT_Prefs, HJT_Settings)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.hjt_shaders = bpy.props.PointerProperty(type=HJT_Settings)


def unregister():
    del bpy.types.Scene.hjt_shaders
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
