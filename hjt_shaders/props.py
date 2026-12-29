import os

import bpy

from . import core


def _model_dir_changed(self, context):
    raw = core.clean_path(self.model_dir)
    if raw != self.model_dir:
        self.model_dir = raw
        return
    path = bpy.path.abspath(raw)
    if raw and not raw.endswith(("\\", "/")) and os.path.isdir(path):
        self.model_dir = raw + os.sep


class HJT_Prefs(bpy.types.AddonPreferences):
    bl_idname = __package__

    auto_reload: bpy.props.BoolProperty(name="Auto reload on file change", default=True,
                                        description="Reload the addon when its source files change")
    auto_update_check: bpy.props.BoolProperty(name="Check automatically", default=True,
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


_LIGHT_ITEMS = []


def _light_profile(self):
    p = core.shown(bpy.context)[0]
    return next((q for q in [p, *core.profiles()] if hasattr(q, "light_presets")), p)


def _light_area_items(self, context):
    p = _light_profile(self)
    fn = getattr(p, "light_presets", None)
    items = [(i, label, desc) for i, label, desc in (fn() if fn else [])]
    _LIGHT_ITEMS[:] = items or [("NONE", "No game lighting data", "Download the game data first")]
    return _LIGHT_ITEMS


_WEATHER_ITEMS = []


def _light_weather_items(self, context):
    p = _light_profile(self)
    fn = getattr(p, "light_weathers", None)
    items = fn(self.light_area)[0] if fn and self.light_area != "NONE" else []
    _WEATHER_ITEMS[:] = items or [("NONE", "Default", "The area's own weather")]
    return _WEATHER_ITEMS


def _light_game_changed(self, context):
    p = _light_profile(self)
    if self.light_game:
        fn = getattr(p, "save_light_state", None)
        if fn:
            fn(context)
        _light_changed(self, context)
    else:
        fn = getattr(p, "restore_light_state", None)
        if fn:
            fn(context)


def _light_changed(self, context):
    p = _light_profile(self)
    fn = getattr(p, "apply_light_preset", None)
    if fn and self.light_game and self.light_area != "NONE":
        w = self.light_weather if self.light_weather != "NONE" else ""
        fn(context, self.light_area, self.light_hour, weather=w)


def _light_area_changed(self, context):
    p = _light_profile(self)
    fn = getattr(p, "light_weathers", None)
    if fn and self.light_area != "NONE":
        items, default = fn(self.light_area)
        if default and any(i[0] == default for i in items):
            _light_weather_items(self, context)
            if self.light_weather != default:
                self.light_weather = default
                return
    _light_changed(self, context)


class HJT_Settings(bpy.types.PropertyGroup):
    game: bpy.props.EnumProperty(name="Game", items=core.profile_items)
    model_dir: bpy.props.StringProperty(name="Model", subtype="FILE_PATH",
                                        description="The exported character: its folder (model, materials, textures), a model file "
                                                    "(.fbx, .uemodel, .obj) or an archive (.zip, .7z, .rar, unpacked next to it). "
                                                    "Imported with HJT FBX+",
                                        update=_model_dir_changed)
    save_after: bpy.props.BoolProperty(name="Save after apply", default=False,
                                       description="Save the .blend after applying (only if it has a file path)")
    character: bpy.props.StringProperty(name="Character")
    char_tab: bpy.props.StringProperty(name="Character Group")
    list_game: bpy.props.StringProperty(name="Listed Game")
    list_for: bpy.props.StringProperty(name="Listed From")
    ui_tab: bpy.props.StringProperty(name="Settings Tab")
    light_game: bpy.props.BoolProperty(name="Game Lighting", default=False, update=_light_game_changed,
                                       description="On: the area, weather and time of day set the light the way the game "
                                                   "does. Off: your own light settings come back and the game lighting "
                                                   "changes nothing. No shader recompile")
    light_area: bpy.props.EnumProperty(name="Area", items=_light_area_items, update=_light_area_changed,
                                       description="Use the game's lighting of this area: sun colour and strength, character "
                                                   "light, ambient, scene LUT, exposure and bloom")
    light_weather: bpy.props.EnumProperty(name="Weather", items=_light_weather_items, update=_light_changed,
                                          description="The game's weather for this area. Changes the sun colour and the "
                                                      "ambient light the way the weather does in the game")
    light_hour: bpy.props.FloatProperty(name="Time of day", min=0.0, max=24.0, default=12.0, step=50, precision=1,
                                        update=_light_changed,
                                        description="Hour of the in-game day (0 midnight, 12 noon). Changes the character "
                                                    "lighting the way the game does at this hour: light colour, warm or "
                                                    "cool shadows, ambient, exposure and bloom. The sun direction stays yours")


classes = (HJT_Prefs, HJT_Settings)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.hjt_shaders = bpy.props.PointerProperty(type=HJT_Settings)


def unregister():
    del bpy.types.Scene.hjt_shaders
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
