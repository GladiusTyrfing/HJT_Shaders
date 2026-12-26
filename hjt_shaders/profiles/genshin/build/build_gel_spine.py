import bpy

AGENT = globals()["AGENT"]
col = bpy.data.collections[AGENT]
PROP = "gi_gel_p%d"


def gel_materials(o):
    return [(i, m) for i, m in enumerate(o.data.materials) if m and m.get("gi_gel_count")]


def weighted_bones(o, slots):
    polys = [p for p in o.data.polygons if p.material_index in slots]
    verts = {v for p in polys for v in p.vertices}
    names = {g.index: g.name for g in o.vertex_groups}
    w = {}
    for vi in verts:
        for ge in o.data.vertices[vi].groups:
            if ge.weight > 0.01 and ge.group in names:
                w[names[ge.group]] = w.get(names[ge.group], 0.0) + ge.weight
    return w


def spine(arm, w):
    bones = arm.data.bones
    inside = {n for n in w if n in bones}
    memo = {}

    def longest(b):
        if b.name not in memo:
            subs = [(longest(c)[0] + (c.head_local - b.head_local).length, longest(c)[1]) for c in b.children if c.name in inside]
            sub = max(subs, key=lambda x: x[0]) if subs else (0.0, [])
            memo[b.name] = (sub[0], [b] + sub[1])
        return memo[b.name]
    roots = [bones[n] for n in inside if bones[n].parent is None or bones[n].parent.name not in inside]
    paths = [longest(b) for b in roots]
    best = max(paths, key=lambda x: x[0]) if paths else (0.0, [])
    return best[1] if len(best[1]) > 1 else []


def joints(chain):
    return [(c.name, "head") for c in chain], [c.head_local.copy() for c in chain]


def clear(o):
    for k in range(GEL_POINTS):
        if PROP % k in o.keys():
            for i in range(3):
                o.driver_remove('["%s"]' % (PROP % k), i)
            del o[PROP % k]


def drive(o, k, arm, ja, jb, f):
    key = PROP % k
    o[key] = (0.0, 0.0, 0.0)
    for i in range(3):
        o.driver_remove('["%s"]' % key, i)
        d = o.driver_add('["%s"]' % key, i).driver
        d.type = "SCRIPTED"
        for vn, (bone, end) in (("a", ja), ("b", jb)):
            v = d.variables.new()
            v.name = vn
            v.type = "SINGLE_PROP"
            v.targets[0].id_type = "OBJECT"
            v.targets[0].id = arm
            v.targets[0].data_path = 'pose.bones["%s"].%s[%d]' % (bone, end, i)
        d.expression = "a" if f <= 0.0 else "b" if f >= 1.0 else "a + (b - a) * %.6f" % f


done = {}
for o in [x for x in model_objs(col) if x.type == "MESH"]:
    mats = gel_materials(o)
    if not mats:
        if any(PROP % k in o.keys() for k in range(GEL_POINTS)):
            clear(o)
        continue
    arm = o.find_armature()
    chain = spine(arm, weighted_bones(o, {i for i, m in mats})) if arm else []
    if not chain:
        clear(o)
        done[o.name] = "no bone chain"
        continue
    m = mats[0][1]
    count = int(m["gi_gel_count"])
    js, pos = joints(chain)
    seg = [(pos[i + 1] - pos[i]).length for i in range(len(pos) - 1)]
    total = sum(seg)
    strip = min(float(m.get("gi_gel_length", total)), total)
    for k in range(GEL_POINTS):
        s = strip * min(k, count - 1) / (count - 1)
        j, acc = 0, 0.0
        while j < len(seg) - 1 and acc + seg[j] < s:
            acc += seg[j]
            j += 1
        f = (s - acc) / seg[j] if seg[j] > 1e-8 else 0.0
        drive(o, k, arm, js[j], js[j + 1], f)
    o.update_tag()
    done[o.name] = {"bones": [c.name for c in chain], "points": count, "strip": round(strip, 3), "chain": round(total, 3)}
result = done
