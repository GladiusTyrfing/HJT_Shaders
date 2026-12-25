import os

import bpy
import bpy.utils.previews

from . import config

DIR = os.path.join(os.path.dirname(os.path.realpath(__file__)), "icons")
_pcoll = {"main": None}


def get(name):
    pc = _pcoll["main"]
    if pc is None:
        return 0
    if name not in pc:
        path = os.path.join(DIR, name + ".png")
        if not os.path.isfile(path):
            return 0
        pc.load(name, path, "IMAGE")
    return pc[name].icon_id


def get_file(name, path):
    pc = _pcoll["main"]
    if pc is None:
        return 0
    if name not in pc:
        if not os.path.isfile(path):
            return 0
        pc.load(name, path, "IMAGE")
    return pc[name].icon_id


def _button(layout, op, name, text, fallback):
    ic = get(name)
    if ic:
        return layout.operator(op, text=text, icon_value=ic)
    return layout.operator(op, text=text, icon=fallback)


def discord_button(layout, text="", fallback="COMMUNITY"):
    return _button(layout, "hjt_shaders.open_discord", "discord", text, fallback)


def github_button(layout, text="", fallback="URL"):
    return _button(layout, "hjt_shaders.open_github", "github", text, fallback)


class HJT_OT_open_discord(bpy.types.Operator):
    bl_idname = "hjt_shaders.open_discord"
    bl_label = "Discord Server"
    bl_description = "Join the HJT Studio Discord server: help, questions and updates"

    def execute(self, context):
        bpy.ops.wm.url_open(url=config.DISCORD)
        return {"FINISHED"}


class HJT_OT_open_github(bpy.types.Operator):
    bl_idname = "hjt_shaders.open_github"
    bl_label = "GitHub"
    bl_description = "Open the HJT Shaders page on GitHub: downloads, source and bug reports"

    page: bpy.props.EnumProperty(items=(("SHADERS", "HJT Shaders", ""), ("IMPORT", "HJT FBX+", "")),
                                 default="SHADERS", options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def description(cls, context, properties):
        if properties.page == "IMPORT":
            return "Open the %s importer page on GitHub: downloads, source and bug reports" % config.FBX_PLUS_NAME
        return cls.bl_description

    def execute(self, context):
        bpy.ops.wm.url_open(url=config.page(config.FBX_PLUS_REPO) if self.page == "IMPORT" else config.page())
        return {"FINISHED"}


classes = (HJT_OT_open_discord, HJT_OT_open_github)


def preload():
    pc = _pcoll["main"]
    if pc is None or not os.path.isdir(DIR):
        return
    for f in sorted(os.listdir(DIR)):
        name, ext = os.path.splitext(f)
        if ext.lower() != ".png":
            continue
        if name not in pc:
            pc.load(name, os.path.join(DIR, f), "IMAGE")
        p = pc[name]
        p.icon_size[:]
        p.icon_pixels[:1]


def register():
    _pcoll["main"] = bpy.utils.previews.new()
    try:
        preload()
    except Exception:
        pass
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    if _pcoll["main"] is not None:
        bpy.utils.previews.remove(_pcoll["main"])
        _pcoll["main"] = None
