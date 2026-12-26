import ast
import hashlib
import json
import os
import re
import shutil
import time

import bpy

from . import config, logs, net, releases

PKG_DIR = os.path.dirname(os.path.realpath(__file__))
SRC = config.PACKAGE_DIR
CODE_EXT = (".py", ".toml", ".json", ".txt")
STATE_FILE = "update_check.json"
CHECK_EVERY = 3600
TICK = 600
JOB = releases.Job()
JOB.state = "IDLE"
JOB.files = []
JOB.removed = []
JOB.checked = 0.0
JOB.notes = []
JOB.notified = ""
_LOADED = False
_FINISH = {"step": ""}
_VERSION = {"key": None, "v": "0.0.0"}


def dev():
    return not releases.installed()


def current_version():
    path = os.path.join(PKG_DIR, "blender_manifest.toml")
    try:
        key = os.stat(path).st_mtime_ns
        if key != _VERSION["key"]:
            import tomllib
            with open(path, "rb") as f:
                _VERSION.update(v=tomllib.load(f).get("version", "0.0.0"), key=key)
        return _VERSION["v"]
    except Exception:
        return "0.0.0"


def beta():
    return "-" in current_version()


def unfinished():
    return releases.installed() and not beta() and any(
        not os.path.isfile(os.path.join(PKG_DIR, "profiles", p, n)) for p in config.SHIPPED_PROFILES for n in ("__init__.py", "changelog.json"))


def finishing():
    return _FINISH["step"] != "DONE" and unfinished() and net.online_allowed()


def _finish_step():
    if JOB.busy():
        return
    step = _FINISH["step"]
    if not step:
        JOB.set(state="IDLE")
        _FINISH["step"] = "CHECK" if check() else "DONE"
    elif step == "CHECK" and JOB.state == "AVAILABLE":
        _FINISH["step"] = "UPDATE" if update() else "DONE"
    elif step == "CHECK" or JOB.state == "ERROR":
        _FINISH["step"] = "DONE"
        JOB.notified = ""


def _skip(rel, shipped=None):
    parts = rel.split("/")
    if "__pycache__" in parts or rel.endswith((".pyc", ".pyo")):
        return True
    return len(parts) > 2 and parts[0] == "profiles" and parts[1] not in (shipped or config.SHIPPED_PROFILES)


def _blob_sha(path):
    with open(path, "rb") as f:
        data = f.read()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def _local_files(shipped=None):
    out = {}
    for dp, dn, fn in os.walk(PKG_DIR):
        dn[:] = [d for d in dn if d != "__pycache__"]
        for name in fn:
            full = os.path.join(dp, name)
            rel = os.path.relpath(full, PKG_DIR).replace(os.sep, "/")
            if not _skip(rel, shipped):
                out[rel] = full
    return out


def _state_path():
    return os.path.join(releases.work_dir("state"), STATE_FILE)


def _save():
    try:
        with open(_state_path(), "w", encoding="utf-8") as f:
            json.dump({"checked": JOB.checked, "info": JOB.info, "files": JOB.files, "removed": JOB.removed,
                       "notes": JOB.notes, "notified": JOB.notified}, f)
    except OSError:
        pass


def load():
    try:
        with open(_state_path(), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return
    JOB.checked = float(d.get("checked", 0.0))
    JOB.notified = d.get("notified", "")
    if d.get("files") or d.get("removed"):
        JOB.info, JOB.files, JOB.removed = d.get("info"), d.get("files", []), d.get("removed", [])
        JOB.notes = d.get("notes", [])
        JOB.state = "AVAILABLE"


def _remote_shipped(sha):
    with net.get(config.raw("%s/config.py" % SRC, ref=sha)) as r:
        text = r.read().decode("utf-8")
    m = re.search(r"^SHIPPED_PROFILES\s*=\s*(\(.*?\))", text, re.M | re.S)
    names = ast.literal_eval(m.group(1)) if m else ()
    return [str(n) for n in names] or list(config.SHIPPED_PROFILES)


def _remote():
    commits = net.read_json(config.commits_api(SRC))
    if not commits:
        raise RuntimeError("no commits found for %s on %s" % (SRC, config.BRANCH))
    c = commits[0]
    sha = c["sha"]
    tree = net.read_json(config.tree_api(sha))
    if tree.get("truncated"):
        raise RuntimeError("the repository tree is too large to read in one request")
    files = {}
    prefix = SRC + "/"
    shipped = _remote_shipped(sha)
    for e in tree.get("tree", []):
        if e.get("type") == "blob" and e["path"].startswith(prefix):
            rel = e["path"][len(prefix):]
            if not _skip(rel, shipped):
                files[rel] = e["sha"]
    msg = (c.get("commit", {}).get("message") or "").strip()
    date = (c.get("commit", {}).get("committer", {}).get("date") or "")[:10]
    return {"sha": sha, "message": msg, "date": date, "shipped": shipped}, files


def _diff(remote, shipped=None):
    local = _local_files(shipped)
    changed = sorted(rel for rel, sha in remote.items() if rel not in local or _blob_sha(local[rel]) != sha)
    removed = sorted(rel for rel in local if rel not in remote and rel.endswith(CODE_EXT))
    return changed, removed


def _remote_notes(sha, remote):
    from . import changelog, core
    out = []
    try:
        data = net.read_json(config.raw("%s/changelog.json" % SRC, ref=sha))
        out.extend(changelog.new_lines(data.get("entries", [])))
    except Exception:
        pass
    for p in core.profiles():
        rel = "profiles/%s/%s" % (os.path.basename(os.path.dirname(os.path.realpath(p.__file__))), changelog.NAME)
        if rel not in remote:
            continue
        try:
            data = net.read_json(config.raw("%s/%s" % (SRC, rel), ref=sha))
            out.extend(changelog.new_lines(data.get("entries", []), p.ID, p.NAME))
        except Exception:
            pass
    return out[:6]


def _check_worker():
    try:
        info, remote = _remote()
        changed, removed = _diff(remote, info["shipped"])
        available = bool(changed or removed)
        JOB.files, JOB.removed = changed, removed
        JOB.notes = _remote_notes(info["sha"], remote) if available else []
        JOB.set(state="AVAILABLE" if available else "UP_TO_DATE", info=info, error="", checked=time.time())
        _save()
        if available:
            releases.on_main(notify)
    except Exception as exc:
        logs.error("Update check failed", exc)
        JOB.set(state="ERROR", error=_reason(exc), checked=time.time())


def notify():
    if bpy.app.background or dev() or finishing() or JOB.state != "AVAILABLE":
        return
    sha = (JOB.info or {}).get("sha", "")
    if not sha or sha == JOB.notified:
        return
    wm = bpy.context.window_manager
    if not wm or not wm.windows:
        return
    try:
        bpy.ops.hjt_shaders.update_popup("INVOKE_DEFAULT")
    except Exception:
        return
    JOB.notified = sha
    _save()


def _reason(exc):
    code = getattr(exc, "code", None)
    if code == 403:
        return "GitHub is rate limiting update checks, try again later"
    if code == 404:
        return "The add-on repository was not found on GitHub"
    return "Could not reach GitHub: %s" % exc


def check():
    if beta():
        return False
    if not net.online_allowed():
        JOB.set(state="ERROR", error="Online access is off (Preferences > System > Network)")
        return False
    if JOB.busy():
        return False
    JOB.set(state="CHECKING", error="")
    return JOB.start(_check_worker)


def _download_worker():
    try:
        info, remote = _remote()
        changed, removed = _diff(remote, info["shipped"])
        stage = releases.work_dir("staging")
        shutil.rmtree(stage, ignore_errors=True)
        os.makedirs(stage, exist_ok=True)
        for i, rel in enumerate(changed):
            dst = os.path.join(stage, *rel.split("/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            net.download(config.raw("%s/%s" % (SRC, rel), ref=info["sha"]), dst)
            if _blob_sha(dst) != remote[rel]:
                raise ValueError("download check failed for %s" % rel)
            JOB.set(progress=(i + 1) / max(1, len(changed)))
        JOB.set(info=info, files=changed, removed=removed)
        releases.on_main(lambda: _apply(stage, changed, removed))
    except Exception as exc:
        logs.error("Update download failed", exc)
        JOB.set(state="ERROR", error=_reason(exc) if getattr(exc, "code", None) else "Update failed: %s" % exc)


def _apply(stage, changed, removed):
    try:
        for rel in changed:
            dst = os.path.join(PKG_DIR, *rel.split("/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            os.replace(os.path.join(stage, *rel.split("/")), dst)
        for rel in removed:
            try:
                os.remove(os.path.join(PKG_DIR, *rel.split("/")))
            except OSError:
                pass
        shutil.rmtree(stage, ignore_errors=True)
        JOB.files, JOB.removed, JOB.notes = [], [], []
        JOB.set(state="INSTALLED", error="", progress=1.0)
        _save()
        bpy.app.timers.register(_reload, first_interval=0.2)
    except Exception as exc:
        logs.error("Writing the update failed", exc)
        JOB.set(state="ERROR", error="Could not write the update (%s). Install the latest release instead" % exc)
        _fallback()


def _reload():
    import addon_utils
    import sys
    from . import core
    if core.file_window_open():
        return 1.0
    pkg = __package__
    addon_utils.disable(pkg, default_set=False)
    for name in [n for n in sys.modules if n == pkg or n.startswith(pkg + ".")]:
        del sys.modules[name]
    addon_utils.enable(pkg, default_set=False, persistent=True)
    return None


def _fallback():
    def worker():
        try:
            info = releases.latest(config.REPO, config.RELEASE_ASSET)
            if not info:
                return
            path = releases.fetch(info, "downloads")
            releases.on_main(lambda: _install_release(path))
        except Exception as exc:
            JOB.set(state="ERROR", error="Update failed: %s" % exc)
    net.run(worker, name="hjt-shaders-release")


def _install_release(path):
    try:
        repo = __package__.split(".")[1] if releases.installed() else None
        releases.install_zip(path, repo)
        JOB.set(state="INSTALLED", error="")
    except Exception as exc:
        JOB.set(state="ERROR", error="Release install failed: %s" % exc)


def update():
    if beta():
        JOB.set(state="ERROR", error="This is a beta: install the next version from its zip")
        return False
    if dev():
        JOB.set(state="ERROR", error="This is the development copy: update it with git, not the updater")
        return False
    if not net.online_allowed():
        JOB.set(state="ERROR", error="Online access is off (Preferences > System > Network)")
        return False
    if JOB.busy():
        return False
    JOB.set(state="DOWNLOADING", progress=0.0, error="")
    return JOB.start(_download_worker)


def auto_check():
    global _LOADED
    if beta():
        return None
    if not _LOADED:
        load()
        _LOADED = True
    if finishing():
        _finish_step()
        return 1.0
    prefs = bpy.context.preferences.addons.get(__package__)
    on = getattr(prefs.preferences, "auto_update_check", True) if prefs else True
    if not on or JOB.busy():
        return TICK
    if net.online_allowed() and time.time() - JOB.checked > CHECK_EVERY:
        check()
    elif JOB.state == "AVAILABLE":
        releases.on_main(notify)
    return TICK
