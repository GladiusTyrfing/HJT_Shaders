import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data", "zzz")
OUT = os.path.join(DATA, "playables.json")
EXTRA = {"signature_weapon.json": "signature_weapon", "forms.json": "forms", "story_effects.json": "story_effects"}


def nice(code):
    s = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", code.replace("_", " "))
    return re.sub(r"\s+", " ", s).strip()


def norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def load(src):
    with open(src, encoding="utf-8") as f:
        prefabs = json.load(f)
    rows = []
    for full, kinds in prefabs.items():
        m = re.match(r"Avatar_(Female|Male)_(Size\d+)_(\w+)$", full)
        if m:
            rows.append((m.group(3), m.group(1), m.group(2), full, "battle" in kinds))
    return rows


def group(rows):
    codes = sorted({r[0] for r in rows}, key=lambda c: (len(c), c))
    base_of = {}
    for c in codes:
        cands = [b for b in base_of if len(c) > len(b) and c.startswith(b) and (c[len(b)].isupper() or c[len(b)] == "_")]
        base_of[c] = base_of[max(cands, key=len)] if cands else c
    return base_of


def english_names(path):
    with open(path, encoding="utf-8") as f:
        groups = json.load(f).get("Groups", {})
    out = {}
    for p, grp in groups.items():
        m = re.search(r"/(avatar_(?:fe)?male_size\d+_[a-z0-9]+)/\1\.prefab$", p)
        if m and grp.startswith("Agents/"):
            out.setdefault(m.group(1), set()).add(grp.split("/", 1)[1].strip())
    return out


def add_aliases(agents, names):
    for code, a in agents.items():
        found = set(a.get("aliases") or ())
        models = [a.get("model")] + [o.get("model") for o in (a.get("outfits") or {}).values()]
        for model in models:
            found |= names.get((model or "").lower(), set())
        own = {norm(code), norm(a.get("name"))}
        al = sorted(n for n in found if norm(n) and norm(n) not in own)
        if al:
            a["aliases"] = al
        else:
            a.pop("aliases", None)
    return agents


def write(agents):
    out = {"game": "Zenless Zone Zero", "agents": dict(sorted(agents.items()))}
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    return out


def read():
    if not os.path.exists(OUT):
        return {}
    with open(OUT, encoding="utf-8") as f:
        return json.load(f).get("agents", {})


def build(src, names=None):
    rows = load(src)
    base_of = group(rows)
    old = read()
    agents = {}
    for code, sex, size, full, battle in sorted(rows):
        base = base_of[code]
        a = agents.setdefault(base, {"name": old.get(base, {}).get("name", nice(base)), "body": "%s_%s" % (sex, size),
                                     "model": None, "playable": False, "outfits": {}, "data": {}})
        if old.get(base, {}).get("aliases"):
            a["aliases"] = list(old[base]["aliases"])
        if code == base:
            a["model"] = full
            a["playable"] = battle
        else:
            a["outfits"][code] = {"name": old.get(base, {}).get("outfits", {}).get(code, {}).get("name", nice(code[len(base):])),
                                  "model": full}
    for code, a in agents.items():
        d = os.path.join(DATA, "characters", code)
        for fn, key in EXTRA.items():
            if os.path.isfile(os.path.join(d, fn)):
                a["data"][key] = "characters/%s/%s" % (code, fn)
    if names:
        add_aliases(agents, english_names(names))
    return write(agents)


def main(argv):
    names = None
    if "--names" in argv:
        i = argv.index("--names")
        names = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    if argv:
        res = build(argv[0], names)
    elif names:
        res = write(add_aliases(read(), english_names(names)))
    else:
        print("usage: build_playables.py [prefabs.json] [--names names.json]")
        return
    ag = res["agents"]
    print("%d agents, %d playable, %d outfits, %d with extra data, %d with aliases" % (
        len(ag), sum(a["playable"] for a in ag.values()), sum(len(a["outfits"]) for a in ag.values()),
        sum(bool(a["data"]) for a in ag.values()), sum(bool(a.get("aliases")) for a in ag.values())))


if __name__ == "__main__":
    main(sys.argv[1:])
