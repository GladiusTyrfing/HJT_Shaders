import os
import sys

import addon_utils
import bpy

PKG = __package__
ROOT = os.path.dirname(__file__)
INTERVAL = 1.0
_state = {"snap": None}
DEV = not PKG.startswith("bl_ext.")


def _snapshot():
    snap = {}
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in ("__pycache__", "data")]
        for f in files:
            if f.endswith((".py", ".json")):
                p = os.path.join(d, f)
                try:
                    snap[p] = os.path.getmtime(p)
                except OSError:
                    pass
    return snap


def do_reload():
    from . import core
    if core.file_window_open():
        print("[HJT_Shaders] reload waits until the file window is closed")
        if not bpy.app.timers.is_registered(do_reload):
            bpy.app.timers.register(do_reload, first_interval=1.0)
        return 1.0
    addon_utils.disable(PKG, default_set=False)
    for name in [n for n in sys.modules if n == PKG or n.startswith(PKG + ".")]:
        del sys.modules[name]
    addon_utils.enable(PKG, default_set=False, persistent=True)
    print("[HJT_Shaders] reloaded from", ROOT)
    return None


def _tick():
    pr = bpy.context.preferences.addons.get(PKG)
    if pr is not None and not getattr(pr.preferences, "auto_reload", True):
        return INTERVAL
    snap = _snapshot()
    if _state["snap"] is not None and snap != _state["snap"]:
        _state["snap"] = snap
        bpy.app.timers.register(do_reload, first_interval=0.05)
        return None
    _state["snap"] = snap
    return INTERVAL


def register():
    if not DEV:
        return
    _state["snap"] = _snapshot()
    if not bpy.app.timers.is_registered(_tick):
        bpy.app.timers.register(_tick, first_interval=INTERVAL, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
