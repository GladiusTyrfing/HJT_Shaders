import hashlib
import json
import os
import threading

import bpy

from . import config, logs, net

ROOT = os.path.dirname(os.path.realpath(__file__))
PACKAGE = __package__
REPO_DATA = os.path.join(os.path.dirname(ROOT), "data")
BUNDLED = os.path.join(ROOT, "data")
MANIFEST = "manifest.json"


class _Status:
    def __init__(self):
        self.lock = threading.Lock()
        self.state = "IDLE"
        self.done = 0
        self.total = 0
        self.bytes_done = 0
        self.bytes_total = 0
        self.error = ""
        self.revision = ""
        self.changed = 0
        self.thread = None

    def set(self, **kw):
        with self.lock:
            for k, v in kw.items():
                setattr(self, k, v)
        net.redraw()


_STATUS = {}


def status(pid):
    return _STATUS.setdefault(pid, _Status())


def installed():
    return PACKAGE.startswith("bl_ext.")


def bundled(pid):
    return os.path.isfile(os.path.join(BUNDLED, pid, MANIFEST))


def dev(pid):
    return bundled(pid) or (os.path.isfile(os.path.join(REPO_DATA, pid, MANIFEST)) and not installed())


def user_root():
    if installed():
        try:
            return bpy.utils.extension_path_user(PACKAGE, path="data", create=True)
        except Exception:
            pass
    return REPO_DATA


def root(pid):
    if bundled(pid):
        return os.path.join(BUNDLED, pid)
    if not installed() and os.path.isdir(os.path.join(REPO_DATA, pid)):
        return os.path.join(REPO_DATA, pid)
    p = os.path.join(user_root(), pid)
    os.makedirs(p, exist_ok=True)
    return p


def _base(pid):
    if bundled(pid):
        return os.path.join(BUNDLED, pid)
    if not installed() and os.path.isdir(os.path.join(REPO_DATA, pid)):
        return os.path.join(REPO_DATA, pid)
    return os.path.join(user_root(), pid)


def relink(pid):
    base = _base(pid)
    if not os.path.isdir(base):
        return 0
    marks = ("/data/%s/" % pid, "/profiles/%s/data/" % pid)
    fixed = 0
    for im in bpy.data.images:
        if im.source != "FILE" or im.packed_file or not im.filepath:
            continue
        path = bpy.path.abspath(im.filepath)
        if os.path.exists(path):
            continue
        q = path.replace("\\", "/")
        for m in marks:
            i = q.rfind(m)
            if i < 0:
                continue
            new = os.path.join(base, *q[i + len(m):].split("/"))
            if os.path.isfile(new):
                im.filepath = new
                im.reload()
                fixed += 1
            break
    return fixed


def characters(pid):
    return os.path.join(root(pid), "characters")


_LOCAL = {}


def local_manifest(pid):
    path = os.path.join(_base(pid), MANIFEST)
    try:
        st = os.stat(path)
        key = (path, st.st_mtime_ns, st.st_size)
        hit = _LOCAL.get(pid)
        if hit is None or hit[0] != key:
            with open(path, encoding="utf-8") as f:
                hit = _LOCAL[pid] = (key, json.load(f))
        return hit[1]
    except (OSError, ValueError):
        return None


def ready(pid):
    if dev(pid):
        return True
    m = local_manifest(pid)
    return bool(m and m.get("complete"))


def size_mb(manifest):
    return sum(v.get("size", 0) for v in (manifest or {}).get("files", {}).values()) / 1048576.0


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _path(base, rel):
    root = os.path.realpath(base)
    full = os.path.realpath(os.path.join(root, *str(rel).split("/")))
    if not full.startswith(root + os.sep):
        raise ValueError("The game data list has a bad file path (%s). Click Download to try again later" % rel)
    return full


def _needs(base, rel, info, old):
    path = _path(base, rel)
    if not os.path.isfile(path) or os.path.getsize(path) != info["size"]:
        return True
    if old and old.get("files", {}).get(rel, {}).get("sha256") == info["sha256"]:
        return False
    return _sha256(path) != info["sha256"]


GROUPS = (("shared/effects/", "Effect and glow textures"), ("shared/", "Matcaps and other textures"),
          ("luts/", "Colour grading LUTs"), ("tonemap/", "Game tonemap"), ("characters/", "Character data"),
          ("npc/", "NPC data"), ("runtime/", "Cutscene looks"), ("", "Agent list and other small files"))


def group_of(rel):
    return next(label for prefix, label in GROUPS if rel.startswith(prefix))


def plan(pid):
    ref = _data_ref(pid)
    remote = net.read_json(config.raw("data/%s/%s" % (pid, MANIFEST), ref=ref))
    base = _base(pid)
    old = local_manifest(pid) if os.path.isdir(base) else None
    files = remote.get("files", {})
    todo = [(rel, info) for rel, info in files.items() if _needs(base, rel, info, old)]
    sizes = {}
    for rel, info in todo:
        g = group_of(rel)
        n, s = sizes.get(g, (0, 0))
        sizes[g] = (n + 1, s + info["size"])
    order = [label for _, label in GROUPS]
    return {"first": not (old and old.get("complete")), "files": len(todo), "bytes": sum(i["size"] for _, i in todo),
            "total_bytes": sum(i["size"] for i in files.values()),
            "groups": sorted(((g, n, s) for g, (n, s) in sizes.items()), key=lambda x: order.index(x[0]))}


def _data_ref(pid):
    try:
        commits = net.read_json(config.commits_api("data/%s" % pid))
        return commits[0]["sha"] if commits else None
    except Exception:
        return None


def _worker(pid):
    st = status(pid)
    try:
        ref = _data_ref(pid)
        remote = net.read_json(config.raw("data/%s/%s" % (pid, MANIFEST), ref=ref))
        base = root(pid)
        old = local_manifest(pid)
        files = remote.get("files", {})
        todo = [(rel, info) for rel, info in sorted(files.items()) if _needs(base, rel, info, old)]
        st.set(state="DOWNLOADING", done=0, total=len(todo), bytes_done=0,
               bytes_total=sum(i["size"] for _, i in todo), revision=remote.get("revision", ""))
        got = 0
        for i, (rel, info) in enumerate(todo):
            path = _path(base, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)

            def prog(done, total, start=got):
                st.bytes_done = start + done
                net.redraw()
            net.download(config.raw("data/%s/%s" % (pid, rel), ref=ref), path, prog, info["size"])
            if _sha256(path) != info["sha256"]:
                try:
                    os.remove(path)
                except OSError:
                    pass
                raise ValueError("A downloaded file was damaged (%s). Click Download to try again" % rel)
            got += info["size"]
            st.set(done=i + 1, bytes_done=got)
        for rel in (old or {}).get("files", {}):
            if rel not in files:
                try:
                    os.remove(_path(base, rel))
                except (OSError, ValueError):
                    pass
        remote["complete"] = True
        with open(os.path.join(base, MANIFEST), "w", encoding="utf-8") as f:
            json.dump(remote, f, indent=1, sort_keys=True)
        from . import looks
        looks.clear_cache(pid)
        st.set(state="READY", changed=len(todo), error="")
    except Exception as exc:
        logs.error("Game data download failed (%s)" % pid, exc)
        st.set(state="ERROR", error=str(exc))


def sync(pid):
    st = status(pid)
    if dev(pid):
        st.set(state="READY", error="", changed=0)
        return False
    if not net.online_allowed():
        st.set(state="ERROR", error="Online access is off (Preferences > System > Network)")
        return False
    if st.thread is not None and st.thread.is_alive():
        return False
    st.set(state="CHECKING", error="", done=0, total=0)
    st.thread = net.run(_worker, pid, name="hjt-shaders-data-" + pid)
    return True
