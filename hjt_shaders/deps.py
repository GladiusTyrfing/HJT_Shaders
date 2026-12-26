import glob
import os
import shutil
import sys
import time

import bpy

from . import config, net, releases

JOB = releases.Job()
PACKED = os.path.join(os.path.dirname(os.path.realpath(__file__)), "packed")


def packed_importer():
    return next(iter(sorted(glob.glob(os.path.join(PACKED, config.FBX_PLUS_ID + "-*.zip")))), "")


def fbx_plus_available():
    try:
        bpy.ops.hjt_fbx_plus.import_files.get_rna_type()
        return True
    except Exception:
        return False


def importer_in_tab(category):
    cls = getattr(bpy.types, "HJTFBX_PT_main", None)
    return fbx_plus_available() and cls is not None and getattr(cls, "bl_category", "") == category


def installed_module():
    import addon_utils
    return next((m.__name__ for m in addon_utils.modules(refresh=False)
                 if m.__name__.split(".")[-1] == config.FBX_PLUS_ID), "")


_VERSION = {"at": 0.0, "v": ""}


def fbx_plus_version():
    now = time.monotonic()
    if now - _VERSION["at"] < 3.0:
        return _VERSION["v"]
    import addon_utils
    mod = installed_module()
    m = next((x for x in addon_utils.modules(refresh=False) if x.__name__ == mod), None) if mod else None
    v = addon_utils.module_bl_info(m).get("version") if m else None
    _VERSION.update(at=now, v=".".join(str(n) for n in v) if v else "")
    return _VERSION["v"]


def fbx_plus_updates():
    cls = getattr(bpy.types, "HJTFBX_PT_main", None)
    mod = sys.modules.get(cls.__module__.rsplit(".", 2)[0] + ".blender.updater") if cls else None
    return mod if hasattr(mod, "STATUS") else None


def draw_import(layout, category):
    if fbx_plus_available():
        col = layout.column(align=True)
        col.label(text="%s is in its own sidebar tab." % config.FBX_PLUS_NAME, icon="INFO")
        col.label(text="Update it to use it here.", icon="BLANK1")
        r = col.row()
        r.scale_y = 1.3
        r.operator("hjt_shaders.fbx_plus_install", text="Update %s" % config.FBX_PLUS_NAME, icon="IMPORT")
        _job_line(col)
        return
    mod = installed_module()
    if mod and JOB.state not in ("DOWNLOADING", "RESTART"):
        col = layout.column(align=True)
        col.label(text="%s is installed but turned off." % config.FBX_PLUS_NAME, icon="ERROR")
        r = col.row()
        r.scale_y = 1.3
        r.operator("hjt_shaders.fbx_plus_enable", icon="CHECKMARK").module = mod
        return
    draw_status(layout)


def _job_line(col):
    if JOB.state == "DOWNLOADING":
        col.progress(factor=JOB.progress, type="BAR", text="Installing %s" % config.FBX_PLUS_NAME)
    elif JOB.state == "RESTART":
        col.label(text="%s installed: restart Blender to finish" % config.FBX_PLUS_NAME, icon="INFO")
    elif JOB.state == "ERROR" and JOB.error:
        col.label(text=JOB.error, icon="CANCEL")


def fbx_plus_enabled_pref():
    prefs = bpy.context.preferences.addons.get(__package__)
    return getattr(prefs.preferences, "use_fbx_plus", True) if prefs else True


IMPORT_SETTINGS = {"material_mode": "KEEP", "texture_storage": "REFERENCE"}


_IMPORT = {"tick": None}


def import_running():
    fn = _IMPORT["tick"]
    return fn is not None and bpy.app.timers.is_registered(fn)


def start_import(path, on_done, timeout=900.0):
    s = bpy.context.scene.hjt_fbx_plus
    saved = {}
    for k, v in IMPORT_SETTINGS.items():
        if hasattr(s, k):
            saved[k] = getattr(s, k)
            try:
                setattr(s, k, v)
            except Exception:
                pass
    before_objs = set(bpy.data.objects)
    before_cols = set(bpy.data.collections)
    t0 = time.monotonic()
    seen = {"run": False}
    try:
        res = bpy.ops.hjt_fbx_plus.import_files(filepath=path)
    finally:
        for k, v in saved.items():
            try:
                setattr(s, k, v)
            except Exception:
                pass
    if "FINISHED" not in res:
        raise RuntimeError("HJT FBX+ import returned %s" % ", ".join(res))

    def finish(*args):
        try:
            on_done(*args)
        except Exception as e:
            import traceback
            from . import logs, ops
            traceback.print_exc()
            logs.error("Set up Model stopped after the import (%s)" % os.path.basename(path), e)
            ops._popup("The model was imported, but its shader was not finished.\n%s: %s" % (type(e).__name__, str(e).strip()[:120]))

    def tick():
        wm = bpy.context.window_manager
        st = getattr(wm, "hjt_fbx_plus", None)
        running = bool(st and (st.running or st.status_text))
        seen["run"] = seen["run"] or running
        elapsed = time.monotonic() - t0
        if (running or (not seen["run"] and elapsed < 3.0)) and elapsed < timeout:
            return 0.25
        new = [o for o in bpy.data.objects if o not in before_objs]
        cols = [c for c in bpy.data.collections if c not in before_cols]
        summary = getattr(st, "last_summary", "") if st else ""
        win = wm.windows[0] if wm and wm.windows else None
        if win is not None:
            with bpy.context.temp_override(window=win):
                finish(new, cols, bool(new) and not running, summary)
        else:
            finish(new, cols, bool(new) and not running, summary)
        return None
    _IMPORT["tick"] = tick
    bpy.app.timers.register(tick, first_interval=0.25)


def _install_worker():
    try:
        info = releases.latest(config.FBX_PLUS_REPO, config.FBX_PLUS_ASSET)
        if not info:
            raise RuntimeError("no %s release found on GitHub" % config.FBX_PLUS_NAME)
        JOB.set(info=info)

        def prog(done, total):
            JOB.progress = done / total if total else 0.0
            net.redraw()
        path = releases.fetch(info, "downloads", prog)
        releases.on_main(lambda: _install(path))
    except Exception as exc:
        JOB.set(state="ERROR", error="Could not download %s: %s" % (config.FBX_PLUS_NAME, exc))


def _install(path):
    try:
        releases.install_zip(path)
        JOB.set(state="INSTALLED" if fbx_plus_available() else "RESTART", error="")
    except Exception as exc:
        JOB.set(state="ERROR", error="Could not install %s: %s" % (config.FBX_PLUS_NAME, exc))


def _install_packed(src):
    try:
        path = os.path.join(releases.work_dir("downloads"), os.path.basename(src))
        shutil.copyfile(src, path)
    except OSError as exc:
        JOB.set(state="ERROR", error="Could not install %s: %s" % (config.FBX_PLUS_NAME, exc))
        return
    _install(path)


def install():
    src = packed_importer()
    if src:
        JOB.set(state="DOWNLOADING", progress=0.5, error="")
        releases.on_main(lambda: _install_packed(src))
        return True
    if not net.online_allowed():
        JOB.set(state="ERROR", error="Online access is off (Preferences > System > Network)")
        return False
    if JOB.busy():
        return False
    JOB.set(state="DOWNLOADING", progress=0.0, error="")
    return JOB.start(_install_worker)


def draw_status(layout):
    if fbx_plus_available():
        return False
    box = layout.box()
    col = box.column(align=True)
    if JOB.state == "DOWNLOADING":
        col.progress(factor=JOB.progress, type="BAR", text="Installing %s" % config.FBX_PLUS_NAME)
        return True
    if JOB.state == "RESTART":
        col.label(text="%s installed: restart Blender to finish" % config.FBX_PLUS_NAME, icon="INFO")
        return True
    col.alert = True
    col.label(text="%s is needed to import game models" % config.FBX_PLUS_NAME, icon="ERROR")
    col.alert = False
    row = col.row(align=True)
    mod = installed_module()
    if mod:
        row.operator("hjt_shaders.fbx_plus_enable", icon="CHECKMARK").module = mod
    else:
        row.operator("hjt_shaders.fbx_plus_install", icon="IMPORT")
    row.operator("wm.url_open", text="", icon="URL").url = config.page(config.FBX_PLUS_REPO)
    if JOB.state == "ERROR" and JOB.error:
        col.label(text=JOB.error, icon="CANCEL")
    return True


def _popup():
    ns = bpy.app.driver_namespace
    if ns.get("hjt_shaders_fbx_plus_reminded") or fbx_plus_available():
        return None
    ns["hjt_shaders_fbx_plus_reminded"] = True
    if not installed_module() and (packed_importer() or net.online_allowed()) and install():
        return None
    wm = bpy.context.window_manager
    if not wm or not wm.windows:
        return None

    def draw(self, context):
        l = self.layout
        l.label(text="HJT_Shaders uses %s to import game models." % config.FBX_PLUS_NAME)
        mod = installed_module()
        if mod:
            l.label(text="It is installed but turned off. Turn it on now?")
            l.operator("hjt_shaders.fbx_plus_enable", icon="CHECKMARK").module = mod
            return
        l.label(text="It is not installed yet. Install it now from GitHub?")
        l.operator("hjt_shaders.fbx_plus_install", icon="IMPORT")
        l.operator("wm.url_open", text="Open its GitHub page", icon="URL").url = config.page(config.FBX_PLUS_REPO)
    with bpy.context.temp_override(window=wm.windows[0]):
        wm.popup_menu(draw, title="%s needed" % config.FBX_PLUS_NAME, icon="ERROR")
    return None


def remind():
    if not bpy.app.background:
        bpy.app.timers.register(_popup, first_interval=2.0, persistent=True)
