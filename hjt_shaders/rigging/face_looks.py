import json
import math

import bpy
import numpy as np
from mathutils import Vector

KEY = "hjt_rig_face_looks"
KEY_LOOK = "hjt_rig_face_look"
FILM, BOARD, SLIDERS = "FILM", "BOARD", "SLIDERS"
LOOKS = ((FILM, "Film Rig", "Thin loops on the face, one for each part of it"),
         (BOARD, "Face Board", "The face stays free. All sliders are on a board on the HJT_Rigs page"),
         (SLIDERS, "Sliders", "One round handle on a short track for each part of the face"))
DEFAULT = FILM
UPPER, MOUTH, EYES = "Face Rig (Upper Face)", "Face Rig (Mouth)", "Face Rig (Eye Target)"
LEFT, RIGHT, MIDDLE, QUIET = (0.16, 0.47, 0.95), (0.93, 0.2, 0.2), (0.97, 0.78, 0.18), (0.85, 0.85, 0.85)
SIDE = {"L": LEFT, "R": RIGHT, "": MIDDLE}
YELLOW, BLUE, GREEN = (0.96, 0.87, 0.2), (0.28, 0.52, 1.0), (0.36, 0.84, 0.47)
SELECT, ACTIVE = (0.314, 0.784, 1.0), (0.549, 1.0, 1.0)
FINE = "face_shape."
REACH = 0.15
HEAD_LINE = ((0.0, -31.2), (14.1, -29.1), (27.0, -23.0), (38.0, -14.3), (46.8, -4.0), (53.8, 6.8), (59.4, 17.4), (64.0, 27.8), (67.9, 37.9), (71.4, 47.8), (74.8, 58.0),
             (77.6, 68.6), (79.4, 79.8), (79.7, 91.5), (78.6, 103.7), (76.2, 116.3), (72.3, 129.4), (66.3, 142.4), (57.6, 154.1), (46.0, 163.0), (32.4, 168.3), (18.0, 170.6), (0.0, 171.2))
EAR = ((74.9, 62.0), (79.5, 67.0), (83.0, 65.5), (84.0, 58.0), (82.0, 49.0), (77.5, 40.0), (72.0, 34.0), (64.5, 31.0))


class Draw:
    def __init__(self):
        self.v, self.e, self.f = [], [], []

    def line(self, pts, closed=False):
        i = len(self.v)
        self.v += pts
        self.e += [(i + k, i + k + 1) for k in range(len(pts) - 1)]
        if closed:
            self.e.append((i + len(pts) - 1, i))
        return self

    def fill(self, pts):
        i = len(self.v)
        self.v += pts
        turn = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, [*pts[1:], pts[0]]))
        self.f.append(tuple(range(i, i + len(pts)))[::1 if turn > 0.0 else -1])
        return self

    def text(self, text, x, z, size, align="LEFT", deep=0.0):
        cu = bpy.data.curves.new("HJT Text", "FONT")
        ob = bpy.data.objects.new("HJT Text", cu)
        me = None
        try:
            cu.body, cu.size, cu.align_x, cu.align_y, cu.resolution_u = text, size, align, "CENTER", 2
            me = bpy.data.meshes.new_from_object(ob)
            i = len(self.v)
            self.v += [(x + v.co.x, z + v.co.y, deep) for v in me.vertices]
            self.f += [tuple(i + k for k in p.vertices) for p in me.polygons]
        finally:
            bpy.data.objects.remove(ob)
            bpy.data.curves.remove(cu)
            if me is not None:
                bpy.data.meshes.remove(me)
        return self


def art(skin, at, loops=(), lines=(), fills=(), deep=None):
    d = Draw()

    def put(pts, closed):
        if deep is not None:
            return [(x - at.x, z - at.z, deep - at.y) for x, z in pts]
        return [(p.x - at.x, p.z - at.z, p.y - at.y) for p in skin.on(pts, closed)]
    for pts in loops:
        d.line(put(pts, True), True)
    for pts in lines:
        d.line(put(pts, False))
    for pts in fills:
        got = put(pts, True)
        y = [p[2] for p in got]
        if max(y) - min(y) > 0.9 * (max(p[0] for p in got) - min(p[0] for p in got)):
            got = [(a, b, sorted(y)[len(y) // 2]) for a, b, _ in got]
        d.fill(got)
    return d


def ribbon(lo, hi, low, top, n=28):
    xs = [lo + (hi - lo) * 0.5 * (1.0 - math.cos(math.pi * k / n)) for k in range(n + 1)]
    ends = [math.sqrt(max(1.0 - abs(2.0 * (x - lo) / (hi - lo) - 1.0) ** 5, 0.0)) for x in xs]
    mid = [0.5 * (low(x) + top(x)) for x in xs]
    half = [0.5 * (top(x) - low(x)) * e for x, e in zip(xs, ends)]
    return [(x, m + h) for x, m, h in zip(xs, mid, half)] + [(x, m - h) for x, m, h in list(zip(xs, mid, half))[-2:0:-1]]


def crescent(lo, hi, line, thick, n=28):
    xs = [lo + (hi - lo) * k / n for k in range(n + 1)]
    fat = [thick * (1.0 - (2.0 * k / n - 1.0) ** 2) for k in range(n + 1)]
    return [(x, line(x) + f) for x, f in zip(xs, fat)] + [(x, line(x)) for x in xs[-2:0:-1]]


def square(x, z, r, rz=None, n=3):
    rz = r if rz is None else rz
    c, out = 0.35 * min(r, rz), []
    for cx, cz, a0 in ((r - c, rz - c, 0), (c - r, rz - c, 1), (c - r, c - rz, 2), (r - c, c - rz, 3)):
        out += [(x + cx + c * math.cos(math.pi / 2 * (a0 + k / n)), z + cz + c * math.sin(math.pi / 2 * (a0 + k / n))) for k in range(n + 1)]
    return out


def ring(x, z, r, rz=None, n=24):
    rz = r if rz is None else rz
    return [(x + r * math.cos(2 * math.pi * k / n), z + rz * math.sin(2 * math.pi * k / n)) for k in range(n)]


def capsule(spots, r, n=20):
    (ax, az), (bx, bz) = min(spots), max(spots)
    if ax == bx:
        return ring(ax, az, r, None, 2 * n)
    a = [(ax + r * math.cos(math.pi * (0.5 + k / n)), az + r * math.sin(math.pi * (0.5 + k / n))) for k in range(n + 1)]
    return a + [(bx + r * math.cos(math.pi * (1.5 + k / n)), bz + r * math.sin(math.pi * (1.5 + k / n))) for k in range(n + 1)]


def triangle(x, z, r, up=True):
    k = 1.0 if up else -1.0
    return [(x - r, z - 0.75 * k * r), (x, z + k * r), (x + r, z - 0.75 * k * r)]


def moon(x, z, tall, wide, out):
    a = [math.pi * (k / 16 - 0.5) for k in range(17)]
    return [(x + out * wide * math.cos(t), z + tall * math.sin(t)) for t in a] + [(x + out * 0.45 * wide * math.cos(t), z + tall * math.sin(t)) for t in a[-2:0:-1]]


def closed_curve(pts, n=5):
    p, out = np.array(pts, dtype=float), []
    k = len(p)
    for i in range(k):
        a, b, c, d = p[i - 1], p[i], p[(i + 1) % k], p[(i + 2) % k]
        for j in range(n):
            t = j / n
            out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)))
    return [(float(x), float(z)) for x, z in out]


def lips(x, z, half, tall, low):
    us = [math.cos(math.pi * k / 24) for k in range(25)]
    top = [(x + half * u, z + tall * (1 - u * u) - 0.27 * tall * math.exp(-(u / 0.2) ** 2)) for u in us]
    return top + [(x + half * u, z - low * (1 - abs(u) ** 2.4)) for u in reversed(us)][1:-1]


def look(draw, color, wide=2.0):
    return {"draw": draw, "color": color, "wide": wide}


def track(skin, at, knob, limits, size):
    (x, z, deep), t = knob, 0.025 * size
    y = skin.y(x, z) if deep is None else deep
    d = Draw()

    def put(*pts):
        d.line([(a - at.x, b - at.z, y - at.y) for a, b in pts])
    if 0 in limits and 2 in limits:
        return None
    if 2 in limits:
        lo, hi = limits[2]
        put((x, z + lo), (x, z + hi))
        for b in (lo, hi):
            put((x - t, z + b), (x + t, z + b))
    elif 0 in limits:
        lo, hi = limits[0]
        put((x + lo, z), (x + hi, z))
        for a in (lo, hi):
            put((x + a, z - t), (x + a, z + t))
    return look(d, QUIET, 1.5) if d.e else None


def _name(area, word, side):
    return FINE + "%s_%s%s" % (area, word, "." + side if side else "")


def _spread(n, lo=0.1, hi=0.9):
    return [0.5 * (lo + hi)] if n == 1 else [lo + (hi - lo) * k / (n - 1) for k in range(n)]


def _direction(h, shape):
    push = sum((np.array(p[6]) * p[3] for p in h.found.get(shape, ())), np.zeros(3))
    axis = 0 if abs(push[0]) > 1.3 * abs(push[2]) else 2
    return axis, 1 if push[axis] >= 0 else -1


def fine(h, mouth, size):
    plan, reach = h.plan, REACH * size
    spoken = {s for _, shapes in h.vowels for s in shapes}
    bones, there = {}, {b["name"] for b in plan.bones}
    for s in [s for s in plan.moves if s not in spoken]:
        area, side, word = s
        axis, sign = _direction(h, s)
        known = {"up": (2, 1), "down": (2, -1), "left": (0, 1), "right": (0, -1)}
        if area == "mouth" and word in known:
            axis, sign = known[word]
        if area == "eye" and word in ("close", "halfclose", "shut", "open", "wink"):
            axis, sign = 2, 1 if word == "open" else -1
        name, x, z = _name(*(area, word, side)), mouth.x if mouth is not None else 0.0, mouth.z if mouth is not None else h.eye_z
        at = Vector((x, h.skin.y(x, z), z))
        main = plan.moves[s][0][1][0][0]
        if word == "rest" and 2 in h.limits.get(main, {}):
            bones[s] = (main, 2, h.limits[main][2][0])
            continue
        plan.add(name, at, main if main in there else h.head, UPPER if area in ("eye", "brow") else MOUTH,
                 {axis: (0.0, reach) if sign > 0 else (-reach, 0.0)}, {}, still=True)
        plan.join(s, "any", [(name, axis, sign / reach)], 0.0, 1.0, None)
        bones[s] = (name, axis, sign * reach)
    for label, shapes in h.vowels:
        name = FINE + "vowel_" + label
        at = Vector((mouth.x, h.skin.y(mouth.x, mouth.z), mouth.z))
        plan.add(name, at, h.head, MOUTH, {2: (0.0, reach)}, {}, still=True)
        tops = h.stages([max(p[5] for p in h.found[s]) for s in shapes])
        for k, s in enumerate(shapes):
            plan.join(s, "any", [(name, 2, 1.0 / reach)], tops[k - 1] if k else 0.0, tops[k], tops[k + 1] if k + 1 < len(tops) else None)
        bones["vowel", "", label] = (name, 2, reach)
    plan.board = _board(h, bones)


def _row(items, a, b, spread, fan=0.0):
    out = []
    for t, item in zip(_spread(len(items), -1.0, 1.0) if items else (), items):
        out.append((item, (a[0] + t * spread, a[1]), (b[0] + t * (spread + fan), b[1])))
    return out


def _board(h, bones):
    W, out, left = h.words, [], dict(bones)

    def take(area, side, *keys, words=()):
        got = [s for s in left if s[0] == area and s[1] == side and (s[2] in words or any(s[2] in W[k] for k in keys))]
        return [(s, left.pop(s)) for s in got]

    def rest(area, side):
        return [(s, left.pop(s)) for s in [s for s in left if s[0] == area and s[1] == side]]

    def rails(rows, k=1):
        for (s, (bone, axis, reach)), a, b in rows:
            out.append({"kind": "rail", "bone": bone, "axis": axis, "reach": reach, "a": (k * a[0], a[1]), "b": (k * b[0], b[1]), "group": s[0]})

    def box(name, x, z, r, rz, group, axes=(0, 2)):
        lim = h.limits.get(name, {})
        if any(a in lim for a in axes):
            out.append({"kind": "box", "bone": name, "at": (x, z), "half": (r, rz), "group": group, "lim": [list(lim.get(a, (0.0, 0.0))) for a in (0, 2)]})

    for kind, name, side, more in h.held:
        k = -1 if side == "R" else 1
        if kind == "brow":
            box(name, k * 39, 104, 17, 6.5, "brow")
            for t, n in zip(_spread(len(more), -1.0, 1.0) if more else (), more):
                box(n, k * (39 + 19 * t), 87, min(7.0, 17.0 / len(more)), 5.5, "brow")
        elif kind == "teeth":
            box(name, -58, -46 if name.endswith("up") else -58, 11, 4.5, "teeth")
        elif kind == "spot":
            box(name, (more[0] - h.mid) * 49 / h.size, 50 + (more[1] - h.eye_z) * 49 / h.size, 5, 5, side)
    for side, k in (("L", 1), ("R", -1)):
        rails(_row(take("brow", side, "brow_up"), (39, 96), (39, 112), 12, 4), k)
        low = [("brow_angry", (22, 88), (14, 71)), ("brow_down", (40, 90), (40, 78)), ("brow_sad", (59, 89), (68, 73)), ("brow_in", (12, 96), (12, 84))]
        for key, a, b in low:
            rails(_row(take("brow", side, key), a, b, 3.5), k)
        rails(_row(rest("brow", side), (62, 100), (68, 112), 4), k)
        rails(_row(take("eye", side, words=("wink",)), (66, 58), (66, 42), 2), k)
        rails(_row(take("eye", side, "low_lid_up", "low_lid_down", "low_lid_inner", "low_lid_outer"), (38, 30), (38, 37.5), 9), k)
        lids = sorted(rest("eye", side), key=lambda s: 0 if s[0][2] in W["lid_angry"] else 2 if s[0][2] in W["lid_sad"] else 1)
        rails(_row(lids, (38, 74), (38, 63), 16, 3), k)
        rails(_row(take("mouth", side, "cheek_up", "cheek_down"), (47, 16), (56, 27), 6), k)
        rails(_row(take("mouth", side, "snarl_up", "snarl_down"), (14, 23), (17, 34), 3), k)
        for word, a, b in (("out", (21, 1), (38, 1)), ("up", (20, 7), (33, 16)), ("down", (20, -5), (32, -13)), ("in", (11, -11), (4, -11))):
            rails(_row(take("mouth", side, words=(word,)), a, b, 0), k)
        rails(_row(rest("mouth", side), (28, 20), (31, 28), 4), k)
        out.append({"kind": "eye", "bone": "face_eye." + side, "at": (k * 38, 50), "half": (10.5, 10.5), "group": "eye"})
    out.append({"kind": "eye", "bone": "face_eyes", "at": (0, 50), "half": (9, 9), "group": "eye"})
    rails(_row(rest("brow", ""), (0, 96), (0, 80), 6))
    rails(_row(take("mouth", "", "nose_up", "nose_down"), (0, 23), (0, 35), 6))
    for word in ("left", "right", "up", "down"):
        take("mouth", "", words=(word,))
    box("face_mouth", 0, 1, 9.5, 7.5, "mouth")
    if "face_tongue" in h.limits:
        take("mouth", "", "tongue_down", "tongue_side", "tongue_up")
        box("face_tongue", 58, -52, 8.5, 8.5, "tongue")
    rails(_row(rest("mouth", ""), (0, 11), (0, 18), 9))
    for word, a, b in (("up", (52, -58), (52, -46)), ("down", (64, -46), (64, -58))):
        rails(_row(take("teeth", "", words=(word,)), a, b, 0), -1)
    rails(_row(rest("teeth", ""), (-58, -58), (-58, -46), 2))
    said = [("vowel", "", v) for v in "AIUEOM" if ("vowel", "", v) in left]
    for i, s in enumerate(said):
        x = 13 * (i - 0.5 * (len(said) - 1)) if len(said) < 6 else 11.4 * (i - 2.5)
        rails([((s, left.pop(s)), (x, -61.5), (x, -47.5))])
        out[-1]["label"] = s[2]
    return out


def store(rig, plan, head):
    bones = {}
    for spec in plan.bones:
        views = spec["looks"]
        if views is None:
            continue
        bones[spec["name"]] = {"layer": spec["layer"], **{k: {
            "v": [[round(c, 5) for c in (*p, 0.0)[:3]] for p in v["draw"].v], "e": v["draw"].e, "f": v["draw"].f, "c": [round(c, 3) for c in v["color"]],
            "w": v["wide"]} for k, v in views.items()}}
    rig.data[KEY] = json.dumps({"size": round(plan.size, 5), "eye": round(plan.eye_z, 5), "head": head, "unit": plan.unit, "bones": bones, "board": plan.board}, separators=(",", ":"))


_read = {}


def data(rig):
    raw = rig.data.get(KEY)
    if not raw:
        return None
    key = rig.data.session_uid
    if key not in _read or _read[key][0] != raw:
        if len(_read) > 32:
            _read.clear()
        _read[key] = raw, json.loads(raw)
    return _read[key][1]


def current(rig):
    got = rig.data.get(KEY_LOOK)
    return got if any(got == k for k, _, _ in LOOKS) else DEFAULT


def present(rig):
    return KEY in rig.data.keys()


def apply(rig, chosen, wc):
    d, D = data(rig), rig.data
    if d is None:
        return False
    D[KEY_LOOK] = chosen
    hidden = D.collections_all.get("MCH") or D.collections.new("MCH")
    hidden.is_visible, gone = False, []
    for name, views in d["bones"].items():
        pb = rig.pose.bones.get(name)
        if pb is None:
            continue
        v, was = views.get(chosen), pb.custom_shape
        pb.custom_shape = None
        if was is not None and was.users <= len(was.users_collection) and was.name.startswith("WGT-"):
            gone += [was] + [was.data] * (was.data.users < 2)
        if v is None:
            hidden.assign(pb.bone)
            if views["layer"] in D.collections_all:
                D.collections_all[views["layer"]].unassign(pb.bone)
            pb.select = False
            continue
        (D.collections_all.get(views["layer"]) or D.collections.new(views["layer"])).assign(pb.bone)
        pb.custom_shape = _widget(wc, "WGT-%s_%s" % (rig.name, name), v, d["unit"])
        pb.custom_shape_wire_width = v["w"]
        for c in (pb.color, pb.bone.color):
            c.palette = "CUSTOM"
            c.custom.normal, c.custom.select, c.custom.active = v["c"], SELECT, ACTIVE
    bpy.data.batch_remove(gone)
    return True


def _widget(wc, name, v, unit):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(a / unit, c / unit, b / unit) for a, b, c in v["v"]], v["e"], v["f"])
    me.update()
    o = bpy.data.objects.new(name, me)
    if wc is not None:
        wc.objects.link(o)
    return o


def old(rig):
    return not present(rig) and len(json.loads(rig.data.get("hjt_rig_face") or "[]")) > 0


def moved_unseen(rig):
    d = data(rig)
    if d is None:
        return []
    chosen, out = current(rig), []
    there = {e["bone"] for e in d["board"]} if chosen == BOARD else {n for n, views in d["bones"].items() if chosen in views}
    for name in d["bones"]:
        pb = rig.pose.bones.get(name)
        if pb is None or name in there or pb.bone.hide_select:
            continue
        if any(abs(v) > 1e-5 and not lock for v, lock in zip(pb.location, pb.lock_location)) or abs(pb.rotation_euler[1]) > 1e-4 and not pb.lock_rotation[1]:
            out.append(name)
    return out
