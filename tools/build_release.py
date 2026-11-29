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
DEV_PROFILES = {"genshin"}


def version():
    with open(os.path.join(PKG, "blender_manifest.toml"), encoding="utf-8") as f:
        return re.search(r'^version\s*=\s*"([^"]+)"', f.read(), re.M).group(1)


def build(out_dir=DIST):
    v = version()
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "hjt_shaders-%s.zip" % v)
    n = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for dp, dn, fn in os.walk(PKG):
            rel = os.path.relpath(dp, PKG).replace(os.sep, "/")
            dn[:] = sorted(d for d in dn if d not in SKIP_DIRS and not (rel == "profiles" and d in DEV_PROFILES))
            for name in sorted(fn):
                if os.path.splitext(name)[1].lower() in SKIP_EXT:
                    continue
                full = os.path.join(dp, name)
                z.write(full, os.path.relpath(full, PKG).replace(os.sep, "/"))
                n += 1
    return out, n, v


if __name__ == "__main__":
    path, count, v = build(sys.argv[1] if len(sys.argv) > 1 else DIST)
    print("%s  version=%s  files=%d  KB=%.0f" % (path, v, count, os.path.getsize(path) / 1024))
