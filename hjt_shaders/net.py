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
    tmp = path + ".part"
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
    import os
    os.replace(tmp, path)
    return path


def redraw():
    def _do():
        wm = getattr(bpy.context, "window_manager", None)
        for win in (wm.windows if wm else ()):
            if win.screen is None:
                continue
            for area in win.screen.areas:
                if area.type in ("VIEW_3D", "PREFERENCES"):
                    area.tag_redraw()
        return None
    try:
        bpy.app.timers.register(_do, first_interval=0.0)
    except Exception:
        pass


def run(target, *args, name="hjt-shaders-net"):
    t = threading.Thread(target=target, args=args, name=name, daemon=True)
    t.start()
    return t
