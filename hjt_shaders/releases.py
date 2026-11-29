import os
import re
import threading
import zipfile

import bpy

from . import config, net

PACKAGE = __package__


def installed():
    return PACKAGE.startswith("bl_ext.")


def parse_version(text):
    nums = re.findall(r"\d+", text or "")[:3]
    return tuple(int(n) for n in nums) + (0,) * (3 - len(nums))


def version_text(v):
    return ".".join(str(x) for x in v)


def work_dir(sub):
    if installed():
        try:
            return bpy.utils.extension_path_user(PACKAGE, path=sub, create=True)
        except Exception:
            pass
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "dev", sub)
    os.makedirs(p, exist_ok=True)
    return p


def latest(repo, pattern, prerelease=False):
    rx = re.compile(pattern, re.I)
    best = None
    for r in net.read_json(config.releases_api(repo)):
        if r.get("draft") or (r.get("prerelease") and not prerelease):
            continue
        asset = next((a for a in r.get("assets", []) if rx.match(a.get("name", ""))), None)
        if asset is None:
            continue
        v = parse_version(r.get("tag_name") or r.get("name"))
        if best is None or v > best["version"]:
            best = {"version": v, "tag": r.get("tag_name", ""), "notes": (r.get("body") or "").strip(),
                    "published": (r.get("published_at") or "")[:10], "url": asset.get("browser_download_url", ""),
                    "name": asset.get("name", ""), "size": int(asset.get("size", 0))}
    return best


def fetch(info, sub, progress=None):
    path = os.path.join(work_dir(sub), info["name"])
    net.download(info["url"], path, progress, info["size"])
    with zipfile.ZipFile(path) as z:
        if not any(n.endswith("blender_manifest.toml") for n in z.namelist()):
            raise ValueError("the download is not a Blender extension")
        bad = z.testzip()
        if bad:
            raise ValueError("corrupt file in the download: %s" % bad)
    return path


def user_repo():
    repos = list(bpy.context.preferences.extensions.repos)
    hit = next((r for r in repos if r.module == "user_default" and r.enabled), None)
    hit = hit or next((r for r in repos if r.enabled and not r.use_remote_url), None)
    return hit.module if hit else "user_default"


def install_zip(path, repo=None):
    res = bpy.ops.extensions.package_install_files(filepath=path, repo=repo or user_repo(), enable_on_install=True,
                                                   overwrite=True)
    if "FINISHED" not in res:
        raise RuntimeError("Blender did not install the package (%s)" % ", ".join(res))
    try:
        os.remove(path)
    except OSError:
        pass


def on_main(fn):
    def tick():
        wm = bpy.context.window_manager
        win = wm.windows[0] if wm and wm.windows else None
        if win is not None:
            with bpy.context.temp_override(window=win):
                fn()
        else:
            fn()
        return None
    bpy.app.timers.register(tick, first_interval=0.1)


class Job:
    def __init__(self):
        self.lock = threading.Lock()
        self.state = "IDLE"
        self.info = None
        self.error = ""
        self.progress = 0.0
        self.thread = None

    def set(self, **kw):
        with self.lock:
            for k, v in kw.items():
                setattr(self, k, v)
        net.redraw()

    def busy(self):
        return self.thread is not None and self.thread.is_alive()

    def start(self, target, *args):
        if self.busy():
            return False
        self.thread = net.run(target, *args, name="hjt-shaders-" + target.__name__)
        return True
