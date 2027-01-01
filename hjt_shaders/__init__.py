bl_info = {
    "name": "HJT_Shaders",
    "author": "GladiusTyrfing, HJT Studio",
    "version": (2, 0, 4),
    "blender": (5, 3, 0),
    "location": "View3D > Sidebar (N) > HJT Shaders",
    "description": "Game toon shaders: pick a game, pick a model folder, apply the game's shader and data",
    "doc_url": "https://github.com/GladiusTyrfing/HJT_Shaders",
    "tracker_url": "https://discord.gg/J4p9EmasYF",
    "category": "Material",
}

import importlib
import os

_SUBMODULES = ("core", "comp_focus", "fx_kit", "looks", "props", "ops", "ui", "mods_panel", "changelog", "logs", "reports", "scene_report", "dev_reload")
_NOT_OPTIONAL = ("profiles",)


def _optional():
    here = os.path.dirname(__file__)
    return [d for d in sorted(os.listdir(here))
            if d not in _NOT_OPTIONAL and not d.startswith(("_", ".")) and os.path.isfile(os.path.join(here, d, "__init__.py"))]


def _modules():
    out = []
    for m in _SUBMODULES:
        try:
            out.append(importlib.import_module(f"{__name__}.{m}"))
        except ModuleNotFoundError:
            if m != "dev_reload":
                raise
    for d in _optional():
        try:
            m = importlib.import_module(f"{__name__}.{d}")
        except Exception as e:
            print("[HJT_Shaders] optional package %s not loaded: %s" % (d, e))
            continue
        if hasattr(m, "register") and hasattr(m, "unregister"):
            out.append(m)
    return out


def register():
    for m in _modules():
        m.register()


def unregister():
    for m in reversed(_modules()):
        m.unregister()
