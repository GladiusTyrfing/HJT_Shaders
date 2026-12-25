import re


def base_name(name):
    return re.sub(r"_\d{7}$", "", re.sub(r"\.\d{3}$", "", name or ""))


def look_label(look_id):
    parts = [str(int(p)) if p.isdigit() else p for p in re.split(r"[_\s]+", look_id or "") if p]
    return " ".join(parts) or "Look"


def _lid(name, entry, marker):
    if entry.get("label"):
        return entry["label"]
    i = name.find(marker) if marker else -1
    if i >= 0:
        return name[i + len(marker):] or "Look"
    return name


def _body(bases, stems):
    own = [b for b in bases if any(s in b.lower() for s in stems)] or bases
    return next((b for b in own if "body" in b.lower()), own[0])


def match(bases, pool, model_names, marker):
    out = {}
    used = set()
    ub = list(dict.fromkeys(b for b in bases if b))

    def add(lid, base, pname):
        rows = out.setdefault(lid, [])
        if (base, pname) not in rows:
            rows.append((base, pname))
        used.add(pname)

    for pname in sorted(pool):
        for b in ub:
            if marker and pname.startswith(b + marker):
                add(_lid(pname, pool[pname] or {}, marker), b, pname)
    for pname in sorted(pool):
        e = pool[pname] or {}
        if pname in used or e.get("base") not in ub:
            continue
        add(_lid(pname, e, marker), e["base"], pname)
    if out:
        return out
    low = [n.lower() for n in model_names if n]
    for pname in sorted(pool):
        e = pool[pname] or {}
        if pname in used or not ub:
            continue
        hit = [o for o in (e.get("owners") or ()) if o and any(n.startswith(o.lower()) for n in low)]
        if not hit:
            continue
        stems = [o.split("_", 1)[-1].lower() for o in hit]
        add(_lid(pname, e, marker), _body(ub, stems), pname)
    return out
