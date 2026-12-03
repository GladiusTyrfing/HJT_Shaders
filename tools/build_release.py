import ast
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
PKG = os.path.join(REPO, "hjt_shaders")
DIST = os.path.join(REPO, "dist")
SKIP_DIRS = {"__pycache__", ".git"}
SKIP_EXT = {".pyc", ".pyo", ".blend1"}


def shipped():
    with open(os.path.join(PKG, "config.py"), encoding="utf-8") as f:
        return set(ast.literal_eval(re.search(r"^SHIPPED_PROFILES\s*=\s*(.+)$", f.read(), re.M).group(1)))


def local_only():
    root = os.path.join(PKG, "profiles")
    return {d for d in os.listdir(root) if os.path.isfile(os.path.join(root, d, "__init__.py"))} - shipped()


def version():
    with open(os.path.join(PKG, "blender_manifest.toml"), encoding="utf-8") as f:
        return re.search(r'^version\s*=\s*"([^"]+)"', f.read(), re.M).group(1)


def build(out_dir=DIST):
    v = version()
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "hjt_shaders-%s.zip" % v)
    n = 0
    wip = local_only()
    wip_icons = {"game_%s.png" % d for d in wip}
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for dp, dn, fn in os.walk(PKG):
            rel = os.path.relpath(dp, PKG).replace(os.sep, "/")
            dn[:] = sorted(d for d in dn if d not in SKIP_DIRS and not (rel == "profiles" and d in wip))
            for name in sorted(fn):
                if os.path.splitext(name)[1].lower() in SKIP_EXT:
                    continue
                if rel == "icons" and name in wip_icons:
                    continue
                full = os.path.join(dp, name)
                z.write(full, os.path.relpath(full, PKG).replace(os.sep, "/"))
                n += 1
    return out, n, v


if __name__ == "__main__":
    path, count, v = build(sys.argv[1] if len(sys.argv) > 1 else DIST)
    print("%s  version=%s  files=%d  KB=%.0f" % (path, v, count, os.path.getsize(path) / 1024))
