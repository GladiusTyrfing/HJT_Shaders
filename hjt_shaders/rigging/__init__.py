import bpy

from .. import core
from . import face_view
from . import frames
from . import on_setup
from . import report
from . import settings
from . import snap
from . import ui

CLASSES = snap.CLASSES + settings.CLASSES + ui.CLASSES + report.CLASSES + on_setup.CLASSES + face_view.CLASSES
HOOKS = [(frames.register, frames.unregister), (face_view.hook, face_view.unhook), (ui.hook, ui.unhook), (on_setup.hook, on_setup.unhook)]


def _drop(c):
    old = core.registered(c) or (c if c.is_registered else None)
    if old is not None:
        try:
            bpy.utils.unregister_class(old)
        except RuntimeError:
            pass


def register():
    for c in CLASSES:
        _drop(c)
        bpy.utils.register_class(c)
    for fn, _ in HOOKS:
        fn()


def unregister():
    for _, fn in reversed(HOOKS):
        fn()
    for c in reversed(CLASSES):
        _drop(c)
