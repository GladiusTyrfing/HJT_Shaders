import atexit
import datetime
import functools
import getpass
import glob
import json
import os
import platform
import re
import tempfile
import traceback

import bpy

from . import releases

PKG = __package__
PKG_DIR = os.path.dirname(os.path.realpath(__file__))
LOG_FILE = "hjt_shaders.log"
CRUMBS = "breadcrumbs.txt"
SESSION = "session.json"
MAX_BYTES = 1024 * 1024
KEEP = 4
MAX_CRUMBS = 200
_state = {"dir": None, "crumbs": [], "wrapped": set()}


def log_dir():
    if _state["dir"]:
        return _state["dir"]
    d = None
    if not releases.installed():
        dev = os.path.join(os.path.dirname(os.path.dirname(PKG_DIR)), "Addon_Dev")
        if os.path.isdir(dev):
            d = os.path.join(dev, "logs")
    if d is None:
        d = releases.work_dir("logs")
    os.makedirs(d, exist_ok=True)
    _state["dir"] = d
    return d


def enabled():
    try:
        prefs = bpy.context.preferences.addons.get(PKG)
        return getattr(prefs.preferences, "write_logs", True) if prefs else True
    except Exception:
        return True


def _who():
    out = set()
    for f in (getpass.getuser, lambda: os.environ.get("USERNAME", ""), lambda: os.environ.get("USER", "")):
        try:
            v = f()
            if v and len(v) > 2:
                out.add(v)
        except Exception:
            pass
    return out


_PATH = re.compile(r"(?:[A-Za-z]:[\\/]|\\\\|/(?:home|Users|mnt|media|tmp|var|opt)/)[^\s\"'<>|:*?]+(?:[^\s\"'<>|:*?]| (?=[^\s\\/]*[\\/]))*")


def _short(m):
    p = m.group(0).replace("\\", "/").rstrip("/")
    parts = [x for x in p.split("/") if x and not x.endswith(":")]
    return ".../" + "/".join(parts[-2:]) if parts else "..."


def scrub(text):
    text = str(text)
    home = os.path.expanduser("~")
    for h in {home, home.replace("\\", "/")}:
        if h and len(h) > 3:
            text = text.replace(h, "~")
    text = _PATH.sub(_short, text)
    for u in _who():
        text = re.sub(re.escape(u), "<user>", text, flags=re.IGNORECASE)
    host = platform.node()
    if host and len(host) > 2:
        text = re.sub(re.escape(host), "<pc>", text, flags=re.IGNORECASE)
    return text


def addon_version():
    try:
        import tomllib
        with open(os.path.join(PKG_DIR, "blender_manifest.toml"), "rb") as f:
            return tomllib.load(f).get("version", "?")
    except Exception:
        return "?"


def header():
    return "HJT_Shaders %s%s | Blender %s | %s" % (addon_version(), "" if releases.installed() else " (dev)",
                                                   bpy.app.version_string, platform.system() or "?")


def _now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _rotate(path):
    try:
        if os.path.getsize(path) < MAX_BYTES:
            return
    except OSError:
        return
    for i in range(KEEP - 1, 0, -1):
        src = "%s.%d" % (path, i)
        if os.path.exists(src):
            os.replace(src, "%s.%d" % (path, i + 1))
    os.replace(path, path + ".1")


def write(level, title, body=""):
    if not enabled():
        return None
    try:
        path = os.path.join(log_dir(), LOG_FILE)
        _rotate(path)
        text = "\n[%s] %s  %s\n%s\n%s" % (_now(), level, scrub(title), header(), scrub(body).rstrip())
        with open(path, "a", encoding="utf-8") as f:
            f.write(text + "\n")
        return path
    except Exception:
        return None


def error(title, exc=None):
    body = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)) if exc else traceback.format_exc()
    if body.strip() == "NoneType: None":
        body = ""
    crumbs = _state["crumbs"][-12:]
    if crumbs:
        body += "\nLast actions:\n" + "\n".join("  " + c for c in crumbs)
    return write("ERROR", title, body)


def info(title, body=""):
    return write("INFO", title, body)


def crumb(text):
    line = "%s %s" % (datetime.datetime.now().strftime("%H:%M:%S"), scrub(text))
    _state["crumbs"] = (_state["crumbs"] + [line])[-MAX_CRUMBS:]
    if not enabled():
        return
    try:
        path = os.path.join(log_dir(), CRUMBS)
        if os.path.exists(path) and os.path.getsize(path) > 64 * 1024:
            with open(path, encoding="utf-8", errors="replace") as f:
                keep = f.read().splitlines()[-MAX_CRUMBS:]
            with open(path, "w", encoding="utf-8") as f:
                f.write("\n".join(keep) + "\n")
        with open(path, "a", encoding="utf-8") as f:
            f.write(line + "\n")
            f.flush()
            os.fsync(f.fileno())
    except Exception:
        pass


def _op_props(op):
    out = {}
    try:
        for p in op.bl_rna.properties:
            k = p.identifier
            if k in ("rna_type", "has_reports", "options") or k.startswith("bl_") or p.type in ("POINTER", "COLLECTION"):
                continue
            v = getattr(op, k, None)
            if p.subtype == "PASSWORD":
                v = "***"
            out[k] = v if isinstance(v, (int, float, bool, str)) else str(v)
    except Exception:
        pass
    return out


def _wrap(cls, meth):
    fn = getattr(cls, meth, None)
    if fn is None or getattr(fn, "_hjt_logged", False):
        return

    def call(self, context, args):
        name = "%s.%s %s" % (cls.bl_idname, meth, json.dumps(_op_props(self), default=str)[:300])
        if meth != "modal":
            crumb("start " + name)
        try:
            r = fn(self, context, *args)
        except Exception as e:
            crumb("FAILED " + cls.bl_idname)
            char = ""
            try:
                char = " | character: " + context.scene.hjt_shaders.character
            except Exception:
                pass
            error("%s failed%s" % (cls.bl_idname, char), e)
            raise
        if meth != "modal" or not ({"RUNNING_MODAL", "PASS_THROUGH"} & set(r or ())):
            crumb("done  %s %s" % (cls.bl_idname, ",".join(r or ())))
        return r

    if meth == "execute":
        def run(self, context):
            return call(self, context, ())
    else:
        def run(self, context, event):
            return call(self, context, (event,))
    functools.update_wrapper(run, fn)
    run._hjt_logged = True
    setattr(cls, meth, run)


def wrap_operators():
    n = 0
    for cls in bpy.types.Operator.__subclasses__():
        idn = getattr(cls, "bl_idname", "")
        if not idn.startswith("hjt_shaders.") or cls in _state["wrapped"]:
            continue
        for meth in ("execute", "invoke", "modal"):
            _wrap(cls, meth)
        _state["wrapped"].add(cls)
        n += 1
    return n


def _crash_files(since):
    out = []
    for d in {tempfile.gettempdir(), bpy.app.tempdir or ""}:
        if not d:
            continue
        for p in glob.glob(os.path.join(d, "*.crash.txt")):
            try:
                if os.path.getmtime(p) >= since - 5:
                    out.append(p)
            except OSError:
                pass
    return sorted(out, key=os.path.getmtime)


def _check_last_session():
    path = os.path.join(log_dir(), SESSION)
    try:
        with open(path, encoding="utf-8") as f:
            last = json.load(f)
    except (OSError, ValueError):
        return
    if last.get("clean", True):
        return
    started = float(last.get("started", 0))
    try:
        with open(os.path.join(log_dir(), CRUMBS), encoding="utf-8") as f:
            crumbs = f.read().splitlines()[-30:]
    except OSError:
        crumbs = []
    busy = None
    for line in reversed(crumbs):
        m = re.match(r"\S+ (start|done |FAILED) (\S+)", line)
        if m:
            busy = m.group(2) if m.group(1) == "start" else None
            break
    body = ("Blender closed without shutting down (crash or forced close) in the session that started %s.\n" %
            datetime.datetime.fromtimestamp(started).strftime("%Y-%m-%d %H:%M:%S"))
    body += ("HJT_Shaders was running '%s' when it stopped, so the add-on may have caused it.\n" % busy if busy else
             "HJT_Shaders was not running any action at that moment.\n")
    if crumbs:
        body += "\nLast add-on actions:\n" + "\n".join("  " + c for c in crumbs[-15:])
    for p in _crash_files(started)[-1:]:
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                tail = f.read()[-6000:]
            body += "\n\nBlender crash report (%s):\n%s" % (os.path.basename(p), tail)
        except OSError:
            pass
    write("CRASH", "Blender crashed or was closed unexpectedly", body)


def _session(clean):
    if not enabled():
        return
    try:
        with open(os.path.join(log_dir(), SESSION), "w", encoding="utf-8") as f:
            json.dump({"started": _state.get("started", 0), "clean": clean}, f)
    except OSError:
        pass


def _exit():
    _session(True)


def last_error_text():
    try:
        with open(os.path.join(log_dir(), LOG_FILE), encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return ""
    parts = re.split(r"\n(?=\[\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\] )", text)
    hits = [p for p in parts if re.match(r"\s*\[[^\]]+\] (ERROR|CRASH)", p)]
    return hits[-1].strip() if hits else ""


class HJT_OT_open_logs(bpy.types.Operator):
    bl_idname = "hjt_shaders.open_logs"
    bl_label = "Open Logs Folder"
    bl_description = "Open the folder with the add-on's error log, crash notes and reports"

    def execute(self, context):
        bpy.ops.wm.path_open(filepath=log_dir())
        return {"FINISHED"}


class HJT_OT_copy_last_error(bpy.types.Operator):
    bl_idname = "hjt_shaders.copy_last_error"
    bl_label = "Copy Last Error"
    bl_description = "Copy the newest error or crash entry from the log, ready to paste when asking for help"

    def execute(self, context):
        t = last_error_text()
        if not t:
            self.report({"INFO"}, "No errors logged")
            return {"CANCELLED"}
        context.window_manager.clipboard = t
        self.report({"INFO"}, "Last error copied to the clipboard")
        return {"FINISHED"}


class HJT_OT_clear_logs(bpy.types.Operator):
    bl_idname = "hjt_shaders.clear_logs"
    bl_label = "Clear Logs"
    bl_description = "Delete the add-on's log files and reports"

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        d = log_dir()
        n = 0
        for p in glob.glob(os.path.join(d, LOG_FILE + "*")) + glob.glob(os.path.join(d, CRUMBS)) + glob.glob(os.path.join(d, "report_*.txt")):
            try:
                os.remove(p)
                n += 1
            except OSError:
                pass
        _state["crumbs"] = []
        self.report({"INFO"}, "Removed %d log file(s)" % n)
        return {"FINISHED"}


def draw(layout):
    col = layout.column(align=True)
    row = col.row(align=True)
    left = row.column(align=True)
    left.operator("hjt_shaders.char_report", icon="FILE_TEXT")
    left.operator("hjt_shaders.scene_report", icon="SCENE_DATA")
    left.operator("hjt_shaders.copy_last_error", icon="COPYDOWN")
    for op, icon in (("hjt_shaders.open_logs", "FILE_FOLDER"), ("hjt_shaders.clear_logs", "TRASH")):
        tall = row.column(align=True)
        tall.scale_y = 3.0
        tall.operator(op, text="", icon=icon)
    prefs = bpy.context.preferences.addons.get(PKG)
    if prefs and hasattr(prefs.preferences, "write_logs"):
        col.prop(prefs.preferences, "write_logs")


classes = (HJT_OT_open_logs, HJT_OT_copy_last_error, HJT_OT_clear_logs)


def _late_wrap():
    wrap_operators()
    return None


def register():
    import time
    for c in classes:
        bpy.utils.register_class(c)
    _check_last_session()
    _state["started"] = time.time()
    _session(False)
    atexit.unregister(_exit)
    atexit.register(_exit)
    bpy.app.timers.register(_late_wrap, first_interval=0.1, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(_late_wrap):
        bpy.app.timers.unregister(_late_wrap)
    _session(True)
    atexit.unregister(_exit)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
