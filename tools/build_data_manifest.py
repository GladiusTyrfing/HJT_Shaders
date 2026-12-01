import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
SKIP = {"manifest.json"}
TEXT_EXT = (".json", ".txt", ".csv", ".tsv", ".xml", ".ini", ".cfg")


def to_lf(path):
    with open(path, "rb") as f:
        data = f.read()
    if b"\r\n" in data:
        with open(path, "wb") as f:
            f.write(data.replace(b"\r\n", b"\n"))
        return True
    return False


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build(pid):
    root = os.path.join(DATA, pid)
    files = {}
    for dp, dn, fn in os.walk(root):
        dn[:] = sorted(d for d in dn if not d.startswith("."))
        for name in sorted(fn):
            if name in SKIP or name.startswith("."):
                continue
            full = os.path.join(dp, name)
            if name.lower().endswith(TEXT_EXT):
                to_lf(full)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            files[rel] = {"size": os.path.getsize(full), "sha256": sha256(full)}
    digest = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()[:16]
    man = {"profile": pid, "revision": digest, "files": files}
    with open(os.path.join(root, "manifest.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(man, f, indent=1, sort_keys=True)
    return len(files), sum(v["size"] for v in files.values()), digest


if __name__ == "__main__":
    pids = sys.argv[1:] or sorted(d for d in os.listdir(DATA) if os.path.isdir(os.path.join(DATA, d)))
    for pid in pids:
        n, size, rev = build(pid)
        print("%s: %d files, %.1f MB, revision %s" % (pid, n, size / 1048576, rev))
