import json
import os

BAD = []


def start():
    del BAD[:]


def bad_names():
    return sorted({os.path.basename(p) for p in BAD})


def read_json(path, default=None):
    try:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
    except (OSError, ValueError, RecursionError):
        data = None
    if isinstance(data, dict):
        return data
    BAD.append(path)
    print("[HJT_Shaders] genshin: damaged file skipped:", os.path.basename(path))
    return default
