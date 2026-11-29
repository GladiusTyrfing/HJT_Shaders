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


def discord_button(layout, text="", fallback="COMMUNITY"):
    ic = get("discord")
    if ic:
        op = layout.operator("wm.url_open", text=text, icon_value=ic)
    else:
        op = layout.operator("wm.url_open", text=text, icon=fallback)
    op.url = config.DISCORD
    return op


def register():
    _pcoll["main"] = bpy.utils.previews.new()


def unregister():
    if _pcoll["main"] is not None:
        bpy.utils.previews.remove(_pcoll["main"])
        _pcoll["main"] = None
