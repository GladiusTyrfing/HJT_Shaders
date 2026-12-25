import queue
import ssl
import threading
import urllib.request

import bpy

from . import config


def online_allowed():
    return bool(getattr(bpy.app, "online_access", True))


def _context():
    ctx = ssl.create_default_context()
    try:
        import certifi
        ctx.load_verify_locations(certifi.where())
    except Exception:
        pass
    return ctx


def get(url, accept="application/octet-stream"):
    req = urllib.request.Request(url, headers={"User-Agent": config.USER_AGENT, "Accept": accept})
    return urllib.request.urlopen(req, timeout=config.TIMEOUT, context=_context())


def read_json(url):
    import json
    with get(url, accept="application/vnd.github+json") as r:
        return json.loads(r.read().decode("utf-8"))


def download(url, path, progress=None, expected=0, tries=3):
    import time
    for i in range(tries):
        try:
            return _download(url, path, progress, expected)
        except OSError as exc:
            if getattr(exc, "code", None) in (403, 404) or i == tries - 1:
                raise
            time.sleep(1.5 * (i + 1))


def _download(url, path, progress=None, expected=0):
    import os
    tmp = path + ".part"
    try:
        with get(url) as resp, open(tmp, "wb") as out:
            total = int(resp.headers.get("Content-Length") or expected or 0)
            done = 0
            while True:
                chunk = resp.read(1 << 16)
                if not chunk:
                    break
                out.write(chunk)
                done += len(chunk)
                if progress:
                    progress(done, total)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    return path


_QUEUE = queue.Queue()
_DIRTY = threading.Event()
_THREADS = []


def _main():
    return threading.current_thread() is threading.main_thread()


def _tag():
    wm = getattr(bpy.context, "window_manager", None)
    for win in (wm.windows if wm else ()):
        if win.screen is None:
            continue
        for area in win.screen.areas:
            if area.type in ("VIEW_3D", "PREFERENCES"):
                area.tag_redraw()
    return None


def _call(fn):
    try:
        wm = bpy.context.window_manager
        win = wm.windows[0] if wm and wm.windows else None
        if win is not None:
            with bpy.context.temp_override(window=win):
                fn()
        else:
            fn()
    except Exception as exc:
        from . import logs
        logs.error("Background task follow-up failed", exc)


def _pump():
    while True:
        try:
            fn = _QUEUE.get_nowait()
        except queue.Empty:
            break
        _call(fn)
    if _DIRTY.is_set():
        _DIRTY.clear()
        _tag()
    _THREADS[:] = [t for t in _THREADS if t.is_alive()]
    if _THREADS or not _QUEUE.empty() or _DIRTY.is_set():
        return 0.1
    _tag()
    return None


def _start_pump():
    if not bpy.app.timers.is_registered(_pump):
        bpy.app.timers.register(_pump, first_interval=0.1, persistent=True)


def redraw():
    if not _main():
        _DIRTY.set()
        return
    try:
        bpy.app.timers.register(_tag, first_interval=0.0)
    except Exception:
        pass


def call_main(fn):
    if not _main():
        _QUEUE.put(fn)
        return

    def tick():
        _call(fn)
        return None
    bpy.app.timers.register(tick, first_interval=0.1)


def run(target, *args, name="hjt-shaders-net"):
    t = threading.Thread(target=target, args=args, name=name, daemon=True)
    _THREADS.append(t)
    if _main():
        _start_pump()
    t.start()
    return t
