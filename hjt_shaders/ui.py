import time

import bpy

from . import config, core, deps, gamedata, icons, logs, ui_kit, updater

CATEGORY = "HJT_Studios"
TAB_PROP = "hjt_studio_tab"
TABS = (("SHADERS", "HJT_Shaders", "Game shaders, looks and effects for your models", "MATERIAL", 0),
        ("IMPORT", "HJT_Import", "Import game models with HJT FBX+", "IMPORT", 1))
PAGES = {}


def studio_tab(context):
    return getattr(context.window_manager, TAB_PROP, "SHADERS")


def _tab_items():
    extra = tuple((tid, v[0], v[1], v[2], v[3]) for tid, v in sorted(PAGES.items(), key=lambda kv: kv[1][3]))
    return TABS[:1] + extra + TABS[1:]


def _set_tab_prop(items):
    ids = [i[0] for i in items]
    wm = getattr(bpy.context, "window_manager", None)
    try:
        if wm is not None and getattr(wm, TAB_PROP, "SHADERS") not in ids:
            setattr(wm, TAB_PROP, "SHADERS")
    except (AttributeError, TypeError):
        pass
    setattr(bpy.types.WindowManager, TAB_PROP,
            bpy.props.EnumProperty(name="HJT Studios tab", items=items, default="SHADERS",
                                   description="Which HJT Studios tools the sidebar shows"))


def add_page(tid, label, description, icon, number, draw):
    PAGES[tid] = (label, description, icon, number, draw)
    _set_tab_prop(_tab_items())


def remove_page(tid):
    if PAGES.pop(tid, None) is not None:
        _set_tab_prop(_tab_items())


def _prefs():
    a = bpy.context.preferences.addons.get(__package__)
    return a.preferences if a else None


def _icon(layout_fn, name, fallback, **kw):
    ic = icons.get(name)
    if ic:
        return layout_fn(icon_value=ic, **kw)
    return layout_fn(icon=fallback, **kw)


def github_button(layout, text=""):
    return icons.github_button(layout, text=text)


def _update_status():
    j = updater.JOB
    available = j.state == "AVAILABLE" and not updater.dev()
    if j.state == "ERROR" and j.error:
        return j.error, "CANCEL", available
    if available:
        return "A new update is ready", "INFO", True
    msg = {"CHECKING": ("Checking for updates", "SORTTIME"), "DOWNLOADING": ("Updating", "SORTTIME"),
           "INSTALLED": ("Updated: reload done", "CHECKMARK"), "UP_TO_DATE": ("Up to date", "CHECKMARK"),
           "AVAILABLE": ("Up to date", "CHECKMARK")}.get(j.state)
    if msg:
        return msg[0], msg[1], False
    return "", "NONE", False


def _import_status():
    up = deps.fbx_plus_updates()
    if up is None:
        return "", "NONE", 0.0
    st = up.STATUS
    if hasattr(up, "status_line"):
        return *up.status_line(), st.checked_at
    text, ic = {"CHECKING": ("Checking for updates", "SORTTIME"), "DOWNLOADING": ("Updating", "SORTTIME"),
                "INSTALLED": ("Updated: restart Blender", "CHECKMARK"), "UP_TO_DATE": ("Up to date", "CHECKMARK"),
                "READY": ("A new update is ready", "INFO"), "AVAILABLE": ("A new update is ready", "INFO"),
                "ERROR": ("Update failed, try again", "CANCEL")}.get(st.state, ("", "NONE"))
    return text, ic, st.checked_at


def draw_updates(layout, context):
    importer = studio_tab(context) == "IMPORT" and deps.fbx_plus_available()
    if importer:
        text, ic, checked = _import_status()
        op, menu = "hjt_fbx_plus.update_check", "HJTFBX_MT_updates"
    else:
        text, ic, _available = _update_status()
        checked = updater.JOB.checked
        op, menu = "hjt_shaders.update_check", "HJT_MT_updates"
    checking = ic == "SORTTIME"
    row = layout.row(align=True)
    btn = row.row(align=True)
    btn.enabled = not checking
    btn.operator(op, text=text if checking else "Check for Updates", icon="FILE_REFRESH")
    if hasattr(bpy.types, menu):
        row.menu(menu, text="", icon="DOWNARROW_HLT")
    if checking:
        return
    when = time.strftime("%H:%M", time.localtime(checked)) if checked else ""
    if not text:
        text, ic = ("", "NONE") if when else ("Not checked yet", "NONE")
    line = "  ·  ".join(x for x in (text, "checked %s" % when if when else "") if x)
    r = layout.row()
    r.alignment = "CENTER"
    r.active = ic in ("INFO", "CANCEL")
    r.label(text=line, icon=ic)


class HJT_MT_updates(bpy.types.Menu):
    bl_label = "Updates"

    def draw(self, context):
        p = _prefs()
        if p:
            self.layout.prop(p, "auto_update_check")


def _icon_op(layout, op, name, fallback, **kw):
    ic = icons.get(name)
    if ic:
        return layout.operator(op, text="", icon_value=ic, emboss=False, **kw)
    return layout.operator(op, text="", icon=fallback, emboss=False, **kw)


def _md(layout, text, fallback):
    try:
        layout.label_markdown(text=text)
    except (AttributeError, TypeError):
        layout.label(text=fallback)


def _link(layout, op, name, fallback, text):
    ic = icons.get(name)
    if ic:
        return layout.operator(op, text=text, icon_value=ic)
    return layout.operator(op, text=text, icon=fallback)


def draw_brand(layout):
    hero = layout.column(align=True)
    logo = icons.get("hjt_logo")
    if logo:
        r = hero.row()
        r.alignment = "CENTER"
        r.template_icon(icon_value=logo, scale=5.0)
    r = hero.row()
    r.alignment = "CENTER"
    t = r.column()
    t.ui_units_x = 5.3
    _md(t, "# HJT Studios", "HJT Studios")
    r = hero.row()
    r.alignment = "CENTER"
    r.enabled = False
    if studio_tab(bpy.context) == "IMPORT":
        v = deps.fbx_plus_version()
        r.label(text="%s  ·  %s" % (config.FBX_PLUS_NAME, ("v" + v) if v else "not installed"))
    else:
        r.label(text="HJT Shaders  ·  v%s%s" % (updater.current_version(), "  dev" if updater.dev() else ""))
    layout.separator(type="LINE")
    links = layout.row(align=True)
    _link(links, "hjt_shaders.open_discord", "discord", "COMMUNITY", "Discord")
    _link(links, "hjt_shaders.open_github", "github", "URL", "GitHub").page = (
        "IMPORT" if studio_tab(bpy.context) == "IMPORT" else "SHADERS")
    if studio_tab(bpy.context) == "IMPORT" and deps.fbx_plus_available():
        links.operator("hjt_fbx_plus.whats_new", text="What's New", icon="INFO")
    else:
        links.operator("hjt_shaders.whats_new", text="What's New", icon="INFO").show_all = True
    j = updater.JOB
    if j.state == "DOWNLOADING":
        layout.progress(factor=j.progress, type="BAR", text="Updating HJT Shaders")
        return
    if _update_status()[2]:
        row = layout.row(align=True)
        row.scale_y = 1.4
        row.alert = True
        row.operator("hjt_shaders.update_install", text="Install the new update", icon="IMPORT")
    if updater.beta() and studio_tab(bpy.context) != "IMPORT":
        layout.label(text="Beta test version", icon="EXPERIMENTAL")
        return
    draw_updates(layout, bpy.context)


def draw_data(layout, p):
    if not p or gamedata.dev(p.ID):
        return
    st = gamedata.status(p.ID)
    if st.state in ("CHECKING", "DOWNLOADING"):
        f = st.bytes_done / st.bytes_total if st.bytes_total else 0.0
        layout.progress(factor=f, type="BAR",
                        text="Game data: %d / %d files" % (st.done, st.total) if st.total else "Checking game data")
        return
    row = layout.row(align=True)
    if gamedata.ready(p.ID):
        m = gamedata.local_manifest(p.ID) or {}
        row.label(text="Game data ready  (%.0f MB)" % gamedata.size_mb(m), icon="CHECKMARK")
        row.operator("hjt_shaders.data_sync", text="", icon="FILE_REFRESH", emboss=False).game = p.ID
    else:
        row.alert = True
        row.operator("hjt_shaders.data_sync", text="Download Game Data", icon="IMPORT").game = p.ID
    if st.state == "ERROR" and st.error:
        layout.label(text=st.error, icon="CANCEL")
    elif st.state == "READY" and st.changed:
        layout.label(text="Updated %d file(s)" % st.changed, icon="INFO")


class _Base:
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = CATEGORY

    @classmethod
    def poll(cls, context):
        return studio_tab(context) == "SHADERS"


def draw_tabs(layout, context):
    if not hasattr(context.window_manager, TAB_PROP):
        return
    many = len(TABS) + len(PAGES) > 3
    row = layout.grid_flow(row_major=True, columns=2, even_columns=True, align=True) if many else layout.row(align=True)
    row.scale_y = 1.3
    row.prop(context.window_manager, TAB_PROP, expand=True)


class HJT_PT_import(_Base, bpy.types.Panel):
    bl_label = "HJT_Import"
    bl_order = 1

    @classmethod
    def poll(cls, context):
        return studio_tab(context) == "IMPORT" and not deps.importer_in_tab(CATEGORY)

    def draw_header(self, context):
        self.layout.label(text="", icon="IMPORT")

    def draw(self, context):
        deps.draw_import(self.layout, CATEGORY)


class HJT_PT_studio(_Base, bpy.types.Panel):
    bl_label = "HJT Studio"
    bl_order = 0

    @classmethod
    def poll(cls, context):
        return True

    def draw_header(self, context):
        ic = icons.get("hjt_badge")
        if ic:
            self.layout.label(text="", icon_value=ic)

    def draw(self, context):
        draw_brand(self.layout)
        deps.draw_status(self.layout)
        draw_tabs(self.layout, context)


class HJT_PT_page(_Base, bpy.types.Panel):
    bl_label = ""
    bl_order = 2

    @classmethod
    def poll(cls, context):
        return studio_tab(context) in PAGES

    def draw_header(self, context):
        pg = PAGES.get(studio_tab(context))
        if pg:
            self.layout.label(text=pg[0].replace("HJT_", ""), icon=pg[2])

    def draw(self, context):
        pg = PAGES.get(studio_tab(context))
        if not pg:
            return
        try:
            pg[4](self.layout, context)
        except Exception as e:
            self.layout.label(text="Draw error: %s" % e, icon="ERROR")


def _step(layout, n, title):
    row = layout.row(align=True)
    _md(row, "**%d**  %s" % (n, title), "%d  %s" % (n, title))
    return row


class HJT_PT_setup(_Base, bpy.types.Panel):
    bl_label = "Character Setup"
    bl_order = 2

    def draw_header(self, context):
        ic = icons.get("hjt_star")
        if ic:
            self.layout.label(text="", icon_value=ic)

    def draw(self, context):
        s = context.scene.hjt_shaders
        p = core.get(s.game)
        l = self.layout
        _step(l, 1, "Game")
        tiles = l.grid_flow(columns=2, even_columns=True, align=True)
        tiles.scale_y = 1.3
        tiles.prop(s, "game", expand=True)
        draw_data(l.column(align=True), p)
        l.separator(type="LINE")
        head = _step(l, 2, "Model")
        head.operator("hjt_shaders.detect", text="", icon="VIEWZOOM", emboss=False)
        l.prop(s, "model_dir", text="")
        l.separator(type="LINE")
        _step(l, 3, "Shader")
        row = l.row(align=True)
        big = row.column(align=True)
        big.scale_y = 1.8
        _icon(big.operator, "hjt_star", "PLAY", operator="hjt_shaders.apply", text="Set up Model")
        big.operator("hjt_shaders.apply_existing", text="Apply Shader", icon="RESTRICT_SELECT_OFF")
        side = row.column(align=True)
        side.scale_y = 3.6
        side.prop(s, "save_after", text="", icon="FILE_TICK", toggle=True)


class HJT_PT_profile(_Base, bpy.types.Panel):
    bl_label = "Settings"
    bl_order = 3

    @classmethod
    def poll(cls, context):
        return super().poll(context) and core.get(context.scene.hjt_shaders.game) is not None

    def draw_header(self, context):
        p = core.get(context.scene.hjt_shaders.game)
        ic = icons.get("game_" + getattr(p, "ICON", p.ID)) if p else 0
        if ic:
            self.layout.label(text=p.NAME, icon_value=ic)
        else:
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


class HJT_PT_tools(_Base, bpy.types.Panel):
    bl_label = "Utilities"
    bl_order = 4

    def draw_header(self, context):
        self.layout.label(text="", icon="TOOL_SETTINGS")

    def draw(self, context):
        s = context.scene.hjt_shaders
        l = self.layout
        col = l.column(align=True)
        row = col.row(align=True)
        row.scale_y = 1.15
        row.operator("hjt_shaders.rebuild", icon="FILE_REFRESH").hard = False
        row.operator("hjt_shaders.rebuild", text="Force Rebuild", icon="RECOVER_LAST").hard = True
        col.operator("hjt_shaders.cleanup", icon="NODETREE")
        col.operator("hjt_shaders.open_folder", text="Open Add-on Folder", icon="FILE_FOLDER")
        body = ui_kit.section(l, "core", "import_opts", "Import options", "IMPORT", closed=True)
        if body:
            p = _prefs()
            if deps.fbx_plus_available():
                body.label(text="%s installed" % config.FBX_PLUS_NAME, icon="CHECKMARK")
                if p:
                    body.prop(p, "use_fbx_plus")
            else:
                deps.draw_status(body)
            body.prop(s, "save_after")
        body = ui_kit.section(l, "core", "logs", "Logs & reports", "TEXT", closed=True)
        if body:
            logs.draw(body)
        body = ui_kit.section(l, "core", "community", "Help & community", "COMMUNITY", closed=True)
        if body:
            col = body.column(align=True)
            icons.discord_button(col, text="Join the Discord")
            github_button(col, text="GitHub Page")
            col.operator("hjt_shaders.whats_new", icon="INFO").show_all = True


class HJT_PT_dev(_Base, bpy.types.Panel):
    bl_label = "Developer"
    bl_order = 5
    bl_options = {"DEFAULT_CLOSED"}

    @classmethod
    def poll(cls, context):
        from . import dev_reload
        return super().poll(context) and dev_reload.DEV

    def draw_header(self, context):
        self.layout.label(text="", icon="CONSOLE")

    def draw(self, context):
        l = self.layout
        p = _prefs()
        if p:
            l.prop(p, "auto_reload")
        l.operator("hjt_shaders.reload", icon="FILE_REFRESH")
        l.label(text=core.ROOT)


classes = (HJT_MT_updates, HJT_PT_studio, HJT_PT_import, HJT_PT_page, HJT_PT_setup, HJT_PT_profile, HJT_PT_tools, HJT_PT_dev)


def register():
    icons.register()
    ui_kit.register()
    _set_tab_prop(_tab_items())
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    PAGES.clear()
    if hasattr(bpy.types.WindowManager, TAB_PROP):
        if deps.fbx_plus_available():
            _set_tab_prop(TABS)
        else:
            delattr(bpy.types.WindowManager, TAB_PROP)
    ui_kit.unregister()
    icons.unregister()
