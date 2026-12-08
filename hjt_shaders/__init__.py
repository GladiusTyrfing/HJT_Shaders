bl_info = {
    "name": "HJT_Shaders",
    "author": "GladiusTyrfing, HJT Studio",
    "version": (1, 1, 1),
    "blender": (5, 3, 0),
    "location": "View3D > Sidebar (N) > HJT Shaders",
    "description": "Game toon shaders: pick a game, pick a model folder, apply the game's shader and data",
    "doc_url": "https://github.com/GladiusTyrfing/HJT_Shaders",
    "tracker_url": "https://discord.gg/J4p9EmasYF",
    "category": "Material",
}

import importlib

_SUBMODULES = ("core", "fx_kit", "props", "ops", "ui", "changelog", "logs", "reports", "dev_reload")


def _modules():
    out = []
    for m in _SUBMODULES:
        try:
            out.append(importlib.import_module(f"{__name__}.{m}"))
        except ModuleNotFoundError:
            if m != "dev_reload":
                raise
    return out


def register():
    for m in _modules():
        m.register()


def unregister():
    for m in reversed(_modules()):
        m.unregister()
