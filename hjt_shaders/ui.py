import bpy

from . import config, core, deps, gamedata, icons, logs, ui_kit, updater


def draw_update_banner(layout):
    j = updater.JOB
    if j.state == "DOWNLOADING":
        layout.progress(factor=j.progress, type="BAR", text="Updating HJT_Shaders")
    elif j.state == "AVAILABLE" and not updater.dev():
        row = layout.box().row(align=True)
        row.label(text="Update available", icon="INFO")
        row.operator("hjt_shaders.update_install", text="Update", icon="IMPORT")
    elif j.state == "INSTALLED":
        layout.label(text="HJT_Shaders updated", icon="CHECKMARK")


def draw_updates(layout):
    j = updater.JOB
    col = layout.column(align=True)
    col.label(text="HJT_Shaders %s%s" % (updater.current_version(), " (development copy)" if updater.dev() else ""), icon="PACKAGE")
    available = j.state == "AVAILABLE" and not updater.dev()
    row = col.row(align=True)
    row.operator("hjt_shaders.update_check", icon="FILE_REFRESH")
    if available:
        row.operator("hjt_shaders.update_install", text="Update", icon="IMPORT")
    col.operator("hjt_shaders.whats_new", icon="INFO").show_all = True
    msg = {"CHECKING": ("Checking for updates", "SORTTIME"), "UP_TO_DATE": ("Up to date", "CHECKMARK"),
           "DOWNLOADING": ("Updating", "SORTTIME"), "INSTALLED": ("Updated", "CHECKMARK")}.get(j.state)
    if j.state == "AVAILABLE":
        msg = ("Update available", "INFO") if available else ("Up to date", "CHECKMARK")
    if j.state == "ERROR" and j.error:
        msg = (j.error, "CANCEL")
    if msg:
        col.label(text=msg[0], icon=msg[1])
    prefs = bpy.context.preferences.addons.get(__package__)
    if prefs:
        col.prop(prefs.preferences, "auto_update_check")
    layout.separator()
    if deps.fbx_plus_available():
        layout.label(text="HJT FBX+ installed", icon="CHECKMARK")
        if prefs:
            layout.prop(prefs.preferences, "use_fbx_plus")
    else:
        deps.draw_status(layout)
    layout.separator()
    logs.draw(layout)
    layout.separator()
    row = layout.row(align=True)
    icons.discord_button(row, text="Join the Discord")
    row.operator("wm.url_open", text="GitHub", icon="URL").url = config.page()


def draw_data(layout, p):
    if not p or gamedata.dev(p.ID):
        return
    st = gamedata.status(p.ID)
    box = layout.box()
    if st.state in ("CHECKING", "DOWNLOADING"):
        f = st.bytes_done / st.bytes_total if st.bytes_total else 0.0
        box.progress(factor=f, type="BAR", text="Game data: %d / %d files" % (st.done, st.total) if st.total else "Checking game data")
        return
    row = box.row(align=True)
    if gamedata.ready(p.ID):
        m = gamedata.local_manifest(p.ID) or {}
        row.label(text="Game data ready (%.0f MB)" % gamedata.size_mb(m), icon="CHECKMARK")
        row.operator("hjt_shaders.data_sync", text="", icon="FILE_REFRESH").game = p.ID
    else:
        row.label(text="Game data not downloaded", icon="ERROR")
        row.operator("hjt_shaders.data_sync", text="Download", icon="IMPORT").game = p.ID
    if st.state == "ERROR" and st.error:
        box.label(text=st.error, icon="CANCEL")
    elif st.state == "READY" and st.changed:
        box.label(text="Updated %d file(s)" % st.changed, icon="INFO")


class HJT_PT_main(bpy.types.Panel):
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "HJT_Shaders"
    bl_label = "HJT_Shaders"

    def draw_header_preset(self, context):
        icons.discord_button(self.layout)

    def draw(self, context):
        s = context.scene.hjt_shaders
        l = self.layout
        deps.draw_status(l)
        draw_update_banner(l)
        l.prop(s, "game")
        draw_data(l, core.get(s.game))
        body = ui_kit.section(l, "core", "import", "Import & apply", "IMPORT")
        if body:
            row = body.row(align=True)
            row.prop(s, "model_dir", text="")
            row.operator("hjt_shaders.detect", text="", icon="VIEWZOOM")
            col = body.column(align=True)
            col.operator("hjt_shaders.apply", icon="IMPORT")
            col.operator("hjt_shaders.apply_existing", icon="RESTRICT_SELECT_OFF")
        body = ui_kit.section(l, "core", "build", "Build", "FILE_REFRESH")
        if body:
            row = body.row(align=True)
            row.operator("hjt_shaders.rebuild", icon="FILE_REFRESH").hard = False
            row.operator("hjt_shaders.rebuild", text="Force", icon="ERROR").hard = True
            row.prop(s, "save_after", text="", icon="FILE_TICK")


class HJT_PT_profile(bpy.types.Panel):
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "HJT_Shaders"
    bl_label = "Profile"
    bl_parent_id = "HJT_PT_main"

    def draw_header(self, context):
        p = core.get(context.scene.hjt_shaders.game)
        self.layout.label(text=p.NAME if p else "No profile")

    def draw(self, context):
        p = core.get(context.scene.hjt_shaders.game)
        if not p:
            return
        try:
            if hasattr(p, "ui_sections"):
                ui_kit.draw_profile(self.layout, context, p)
            elif hasattr(p, "draw"):
                p.draw(self.layout, context)
        except Exception as e:
            self.layout.label(text="Draw error: %s" % e, icon="ERROR")


class HJT_PT_dev(bpy.types.Panel):
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "HJT_Shaders"
    bl_label = "Addon"
    bl_parent_id = "HJT_PT_main"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        from . import dev_reload
        l = self.layout
        draw_updates(l)
        l.separator()
        pr = context.preferences.addons.get(__package__)
        if pr and dev_reload.DEV:
            l.prop(pr.preferences, "auto_reload")
        row = l.row(align=True)
        if dev_reload.DEV:
            row.operator("hjt_shaders.reload", icon="FILE_REFRESH")
        row.operator("hjt_shaders.open_folder", text="", icon="FILE_FOLDER")
        l.operator("hjt_shaders.cleanup", icon="NODETREE")
        if dev_reload.DEV:
            l.label(text=core.ROOT)


classes = (HJT_PT_main, HJT_PT_profile, HJT_PT_dev)


def register():
    icons.register()
    ui_kit.register()
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    ui_kit.unregister()
    icons.unregister()
