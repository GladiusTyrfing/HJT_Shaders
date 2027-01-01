import json
import math
import re

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import convex_hull_2d

from . import bodies
from . import face_looks
from . import offsets
from . import parts
from . import util
from .face_looks import ACTIVE, BLUE, EYES, GREEN, LEFT, MIDDLE, MOUTH, QUIET, RIGHT, SELECT, SIDE, UPPER, YELLOW
from .face_looks import closed_curve as _closed_curve
from .face_looks import crescent as _crescent
from .face_looks import lips as _lips
from .face_looks import moon as _moon
from .face_looks import ribbon as _ribbon
from .face_looks import ring as _round
from .face_looks import square as _square
from .face_looks import triangle as _triangle

KEY = "hjt_rig_face"
MID = "hjt_face_mid"
KEY_WAS = "hjt_rig_face_was"
VAR = "hjt"
HEAD = "spine.006"
CHEST = ("spine.003", "spine.002")
LAYERS_WAS = (((UPPER, MOUTH), "Face Rig (Controls)"), ((EYES,), "Face Rig (Eyes)"))
EYES_CTRL = "face_eyes"
FOLLOW, PARENT = "eye_follow", "eyes_parent"
RANGE = "Eye Range"
SEEN, CORNER, LEAST_TURN = 0.6, 0.4, 2.0
STEP = 0.15
TILT = math.radians(20.0)
TRAVEL, TRAVEL_BONE = "control_travel", "MCH-face_travel"
LEAST, MORE, MOST, CLEAR, STAGE = 0.2, 1.5, 0.45, 0.08, 0.08
SPLIT = "hjt_rig_face_split"
VOWELS = (("I", (1, 0), ("ii",)), ("", (1, 1), ("ii",)), ("", (0, 1), ("bpm", "triangle")), ("", (-1, 1), ("uu",)), ("U", (-1, 0), ("uu",)),
          ("O", (-1, -1), ("oo", "uuoo")), ("A", (0, -1), ("aatalk", "aa1", "aa2", "aashout")), ("E", (1, -1), ("ee",)))
POUCH = ((-24.0, 7.5), (-13.0, 6.1), (1.0, 4.5), (11.0, 6.3), (18.0, 12.5), (14.6, 1.5), (3.0, -6.3), (-11.0, -6.9), (-22.4, -1.7))


def present(rig):
    return KEY in rig.data.keys()


def _centred(space, mid):
    return Matrix.Translation((-mid, 0.0, 0.0)) @ space


def _plain(name):
    return re.sub(r"[^\w]", "_", re.sub(r"\.\d{3}$", "", name))


def _find(name, rd):
    return rd.face_shape(_plain(name)) or ("more", "", name)


def _keyed(meshes):
    out = []
    for o in meshes:
        sk = o.data.shape_keys if o.type == "MESH" and o.library is None else None
        if sk is not None and len(sk.key_blocks) > 1 and all(sk != s for _, s in out):
            out.append((o, sk))
    return out


def _halves(sk):
    return json.loads(sk[SPLIT]) if SPLIT in sk.keys() else {}


def _keys(sk):
    ours = _halves(sk)
    return [kb for kb in sk.key_blocks[1:] if kb.name not in ours]


def _faces(meshes, rd):
    keyed = _keyed(meshes)
    named = [o for o, sk in keyed if any(_find(kb.name, rd)[0] != "more" for kb in _keys(sk))]
    return named or [o for o, _ in keyed]


def _guess(o, kb, rd, space):
    area = rd.face_lost(_plain(kb.name))
    if not area:
        return None
    m = np.array(space @ o.matrix_world)
    n = len(o.data.vertices)
    rest = _co(kb.relative_key.data, n)
    move = (_co(kb.data, n) - rest) @ m[:3, :3].T
    far = np.linalg.norm(move, axis=1)
    top = float(far.max()) if n else 0.0
    if top < 1e-6:
        return None
    on = far > 0.5 * top
    x, d = rest[on] @ m[0, :3] + m[0, 3], move[on]
    side = "L" if (x > 0).mean() > 0.97 else "R" if (x < 0).mean() > 0.97 else ""
    go = d.mean(0)
    tall = "up" if go[2] > 0 else "down"
    if area == "eye_open":
        return "eye", side, "open" if go[2] > 0 else "lowopen"
    if area == "eye":
        a = np.abs(x)
        near = a < 0.5 * (a.min() + a.max())
        if near.all() or not near.any():
            return None
        lean = float(d[near, 2].mean() - d[~near, 2].mean())
        return (area, side, "midup" if lean > 0 else "middown") if abs(lean) > 2 * abs(go[2]) else None
    if area == "brow":
        return area, side, tall
    if area != "mouth":
        return None
    if top > 1.5 * float(np.ptp(x)):
        return "teeth", "", tall
    if abs(go[2]) > abs(go[0]):
        return area, side, tall
    if side:
        return area, side, "out" if (go[0] > 0) == (side == "L") else "in"
    return area, side, "left" if go[0] > 0 else "right"


def _shuts(o, sk, name, others, space):
    n, turn = len(o.data.vertices), np.array(space @ o.matrix_world)[:3, :3].T
    move = lambda k: (_co(sk.key_blocks[k].data, n) - _co(sk.key_blocks[k].relative_key.data, n)) @ turn
    d = move(name)
    far = np.linalg.norm(d, axis=1)
    top = float(far.max()) if n else 0.0
    most = max((float(np.linalg.norm(move(k), axis=1).max()) for k in others), default=0.0)
    return top > max(0.15 * most, 1e-6) and float(d[far > 0.3 * top, 2].mean()) < -0.3 * top


def _shapes(o, sk, rd, space):
    out = {kb.name: tuple(_find(kb.name, rd)) for kb in _keys(sk)}
    for kb in _keys(sk):
        if out[kb.name][0] == "more":
            s = _guess(o, kb, rd, space)
            out[kb.name] = s if s and s not in out.values() else ("more", "", kb.name)
    for n in [n for n, s in out.items() if s[0] == "eye" and s[2] == "default"]:
        if _shuts(o, sk, n, [k for k, s in out.items() if s[0] == "eye" and k != n], space):
            out[n] = (*out[n][:2], "rest")
    have = set(out.values())
    return {n: s for n, s in out.items() if s[2] != "default" and not (s[0] in ("eye", "brow") and s[1] and (s[0], "", s[2]) in have
                                                 and (s[0], "R" if s[1] == "L" else "L", s[2]) not in have)}


def _divides(shape, names, rd):
    return (shape[0] in ("eye", "brow") or shape[0] == "mouth" and shape[2] in rd.TWO_SIDED) and not shape[1] and not any((shape[0], s, shape[2]) in names.values() for s in "LR")


def _co(data, n):
    a = np.empty(n * 3, dtype=np.float32)
    data.foreach_get("co", a)
    return a.reshape(-1, 3)


def _settled(sk, rd, n):
    out = np.zeros((n, 3), dtype=np.float32)
    for kb in sk.key_blocks[1:]:
        shape = _find(kb.name, rd)
        if kb.value > 0.0 and not kb.mute and shape[2] == "default" and shape[0] != "eye":
            out += kb.value * (_co(kb.data, n) - _co(kb.relative_key.data, n))
    return out


def _measure(meshes, space, rd, settled=True):
    found = {}
    for o, sk in _keyed(_faces(meshes, rd)):
        m = np.array(space @ o.matrix_world)
        n = len(o.data.vertices)
        names, lean = _shapes(o, sk, rd, space), _settled(sk, rd, n) if settled else 0.0
        base = {}
        for kb in _keys(sk):
            if kb.name not in names:
                continue
            ref = kb.relative_key
            if ref.name not in base:
                base[ref.name] = _co(ref.data, n)
            b = base[ref.name]
            d = _co(kb.data, n) - b
            far = np.linalg.norm(d, axis=1)
            top = float(far.max()) if n else 0.0
            shape = names[kb.name]
            if top < 1e-6:
                found.setdefault(shape, [])
                continue
            on = far > 0.3 * top
            p, d = (b + lean)[on] @ m[:3, :3].T + m[:3, 3], d[on] @ m[:3, :3].T
            todo = [((shape[0], "L", shape[2]), p[:, 0] > 0), ((shape[0], "R", shape[2]), p[:, 0] < 0)] if _divides(shape, names, rd) else [(shape, p[:, 1] < 1e9)]
            for key, w in todo:
                if w.any():
                    q = p[w]
                    found.setdefault(key, []).append((q.mean(0), float(q[:, 1].min()), float(np.abs(q[:, 0]).max()), len(q), q, top, d[w].mean(0), d[w]))
    return found


def _spot(found, test):
    hits = [s for shape, spots in found.items() if test(shape) for s in spots]
    if not hits:
        return None
    w = np.array([h[3] for h in hits], dtype=float)
    c = (np.array([h[0] for h in hits]) * w[:, None]).sum(0) / w.sum()
    return Vector((float(c[0]), min(h[1] for h in hits), float(c[2])))


def _stages(sizes, step=STEP):
    out = [s / max(sizes[-1], 1e-9) for s in sizes]
    out[-1] = 1.0
    for i in range(len(out) - 2, -1, -1):
        out[i] = min(out[i], out[i + 1] - step)
    return [max(p, step * (i + 1)) for i, p in enumerate(out)]


class _Skin:
    def __init__(self, meshes, space, lift, plain=False, rd=None):
        verts, faces = [], []
        for o, sk in [(o, None) for o in meshes] if plain else _keyed(meshes):
            m = np.array(space @ o.matrix_world)
            at = len(verts)
            n = len(o.data.vertices)
            co = _co(sk.key_blocks[0].data if sk else o.data.vertices, n) + (_settled(sk, rd, n) if sk and rd else 0.0)
            verts += (co @ m[:3, :3].T + m[:3, 3]).tolist()
            faces += [[at + v for v in p.vertices] for p in o.data.polygons]
        self.tree = BVHTree.FromPolygons(verts, faces) if faces else None
        self.lift = lift
        self.near = min((v[1] for v in verts), default=0.0) - 1.0

    def y(self, x, z):
        if self.tree is None:
            return 0.0
        hit = self.tree.ray_cast(Vector((x, self.near, z)), Vector((0.0, 1.0, 0.0)))[0]
        if hit is None:
            hit = self.tree.find_nearest(Vector((x, self.near + 0.9, z)))[0]
        return hit.y - self.lift

    def chin(self, x, z, size):
        last, low = self.y(x, z), z
        front, deep, fold = last, last, z
        for k in range(1, 61):
            at = z - k * 0.02 * size
            hit = self.tree.ray_cast(Vector((x, self.near, at)), Vector((0.0, 1.0, 0.0)))[0] if self.tree else None
            if hit is None or hit.y - self.lift > last + 0.12 * size:
                break
            last, low = hit.y - self.lift, at
            front = min(front, last) if deep < front + 0.15 * size else front
            if last > deep:
                deep, fold = last, at
            elif deep > front + 0.15 * size and last < deep - 0.08 * size:
                return fold
        return low

    def on(self, pts, closed=False):
        y = np.array([self.y(x, z) for x, z in pts])
        n, flat = len(y), np.array(pts)
        if n > 4:
            to = (flat - flat.mean(0)) / max(np.ptp(flat, 0).max(), 1e-6)
            small = np.ptp(flat, 0).max() < 11 * self.lift
            rows = np.c_[np.ones(n), to] if small else np.c_[np.ones(n), to[:, 0], to[:, 0] ** 2, to[:, 0] ** 3, to[:, 1]]
            near = np.minimum(y, np.quantile(y, 0.9))
            fit = rows @ np.linalg.lstsq(rows, near, rcond=None)[0]
            gap, room = max(float((fit - near).max()), 0.0), 2.0 * self.lift
            if gap > room and not small and n > 12:
                ends = (lambda v: np.r_[v[-1], v, v[0]]) if closed else (lambda v: np.r_[v[0], v, v[-1]])
                w = ends(y)
                w = ends(np.minimum(np.minimum(w[:-2], w[1:-1]), w[2:]))
                y = 0.25 * w[:-2] + 0.5 * w[1:-1] + 0.25 * w[2:]
            else:
                y = fit - min(gap, room)
        return [Vector((x, float(d), z)) for (x, z), d in zip(pts, y)]


def _edge(pts, far, most, way, span=(0.04, 0.96), bins=16):
    lo, hi = np.quantile(pts[:, 0], span)
    edges = np.linspace(lo, hi, bins + 1)
    got = []
    for a, b in zip(edges, edges[1:]):
        w = np.flatnonzero((pts[:, 0] >= a) & (pts[:, 0] <= b))
        if len(w):
            w = w[far[w] >= 0.5 * far[w].max()]
            k = w[(way * pts[w, 2]).argmin()]
            got.append((pts[k, 0], pts[k, 2], far[k]))
    mid, half = (lo + hi) / 2, max((hi - lo) / 2, 1e-6)
    fit = np.polyfit([(g[0] - mid) / half for g in got], [g[1] for g in got], min(most, max(len(got) - 2, 0)), w=[g[2] ** 0.5 for g in got])
    return float(lo), float(hi), lambda x: float(np.polyval(fit, min(max((x - mid) / half, -1.0), 1.0)))


def _upper_line(up, down, size):
    pts, far = up
    if down is not None:
        z, top = down[0][:, 2], float(np.median(pts[:, 2]))
        low = z < top - 0.15 * size
        if low.mean() > 0.5:
            base = float(np.median(z[low]))
            on = pts[:, 2] > base + 0.35 * (top - base)
            if on.mean() > 0.5:
                pts, far = pts[on], far[on]
    for _ in range(6):
        lo, hi, line = _edge(pts, far, 2, 1)
        on = pts[:, 2] > np.array([line(x) for x in pts[:, 0]]) - 0.06 * size
        if on.all():
            break
        pts, far = pts[on], far[on]
    return lo, hi, line


def _curve(pts, pick, most=4, span=(0.0, 1.0), bins=14):
    lo, hi = np.quantile(pts[:, 0], span)
    edges = np.linspace(lo, hi, bins + 1)
    got = [((a + b) / 2, pick(pts[w][:, 2])) for a, b in zip(edges, edges[1:]) for w in [(pts[:, 0] >= a) & (pts[:, 0] <= b)] if w.any()]
    mid, half = (lo + hi) / 2, max((hi - lo) / 2, 1e-6)
    fit = np.polyfit([(g[0] - mid) / half for g in got], [g[1] for g in got], min(most, max(len(got) - 2, 0)))
    return float(lo), float(hi), lambda x: float(np.polyval(fit, min(max((x - mid) / half, -1.0), 1.0)))


def _weighted(meshes):
    out = set()
    for o in meshes:
        if o.type != "MESH":
            continue
        used = {g.group for v in o.data.vertices for g in v.groups if g.weight > 0.1}
        out |= {g.name for g in o.vertex_groups if g.index in used}
    return out


def _eye_bones(arm, body, rd, meshes):
    head = arm.data.bones.get(body.bones.get(HEAD, ""))
    if head is None:
        return {}
    used = None
    out = {}
    for b in sorted(head.children_recursive, key=lambda b: (len(b.parent_recursive), b.name)):
        s = rd.eye_side(b.name)
        if not s or s in out:
            continue
        if used is None:
            used = _weighted(meshes)
        if b.name in used or any(c.name in used for c in b.children_recursive):
            out[s] = b.name
    return out


def _moved_by(meshes, space, names, least=0.5):
    out = []
    for o in meshes:
        mine = {g.index for g in o.vertex_groups if g.name in names}
        on = [v.index for v in o.data.vertices if any(g.group in mine and g.weight > least for g in v.groups)] if mine else ()
        if on:
            m = np.array(space @ o.matrix_world)
            sk = o.data.shape_keys
            out.append((o, (_co(sk.key_blocks[0].data if sk else o.data.vertices, len(o.data.vertices)) @ m[:3, :3].T + m[:3, 3])[on]))
    return out


def _rolls(meshes, space, bone):
    got = [c for _, c in _moved_by(meshes, space, {bone.name} | {c.name for c in bone.children_recursive})]
    if not got:
        return True
    pts = np.concatenate(got)
    off = 0.5 * (pts.min(0) + pts.max(0)) - np.array(bone.head_local)
    wide = float(np.ptp(pts[:, 0]))
    return off[1] < -0.3 * wide or max(abs(off[0]), abs(off[2])) < 0.3 * wide


def _plates(rig, meshes, space, rd, size, wc):
    B = rig.data.bones
    coll = rig.data.collections_all.get(parts.FACE)
    got = {b.name: _moved_by(meshes, space, {b.name}) for b in coll.bones} if coll else {}
    got = {n: g for n, g in got.items() if g}
    if not got:
        return 0
    on = {n: np.concatenate([c for _, c in g]) for n, g in got.items()}
    mid = {n: 0.5 * (c.min(0) + c.max(0)) for n, c in on.items()}
    size = max(size, 0.3 * float(np.ptp(np.concatenate(list(on.values()))[:, 0])))
    skin = _Skin(list({o.name: o for g in got.values() for o, _ in g}.values()), space, 0.015 * size, True)
    lids = [n for n in on if rd.eye_side(n)]
    split = min(on[n][:, 2].min() for n in lids) if lids else float(np.median([c[2] for c in mid.values()]))
    half = rig.data.get(MID, 0.0)
    middle = [n for n in on if abs(mid[n][0] - half) < 0.1 * size]
    jaw = min(middle, key=lambda n: mid[n][2]) if len(middle) > 1 else None
    for n, pts in on.items():
        x, _, z = (float(v) for v in mid[n])
        color = MIDDLE if n in middle else LEFT if x > half else RIGHT
        if n in lids:
            flat = pts[:, [0, 2]]
            loop = [(x + 1.12 * (float(flat[i][0]) - x), z + 1.12 * (float(flat[i][1]) - z)) for i in convex_hull_2d([Vector(p) for p in flat.tolist()])]
        elif n == jaw:
            lo, hi, line = _curve(pts, np.min, 2)
            loop = _crescent(x + 0.7 * (lo - x), x + 0.7 * (hi - x), lambda p: line(x) + 0.15 * size + 0.5 * (line(p) - line(x)), -0.07 * size)
        elif n in middle:
            deep = float(pts[:, 1].min()) > skin.y(x, z) + 0.2 * size
            loop = _square(x, z, (0.032 if deep else 0.05) * size)
            color = QUIET if deep else MIDDLE
        else:
            loop = _round(x, z, 0.06 * size)
        pb, b = rig.pose.bones[n], B[n]
        me = bpy.data.meshes.new("WGT-%s_%s" % (rig.name, n))
        back = b.matrix_local.inverted()
        me.from_pydata([(back @ p) / b.length for p in skin.on(loop)], [(k, (k + 1) % len(loop)) for k in range(len(loop))], [])
        o = bpy.data.objects.new(me.name, me)
        wc.objects.link(o)
        pb.custom_shape = o
        pb.custom_shape_wire_width = 2.0
        for c in (pb.color, b.color):
            c.palette = "CUSTOM"
            c.custom.normal, c.custom.select, c.custom.active = color, SELECT, ACTIVE
        layer = UPPER if n in lids or z > split else MOUTH
        (rig.data.collections_all.get(layer) or rig.data.collections.new(layer)).assign(b)
    return len(on)


class _Plan:
    def __init__(self, unit):
        self.unit = unit
        self.bones = []
        self.moves = {}
        self.board = []
        self.size = self.eye_z = 0.0
        self.grow = None

    def add(self, name, at, parent, layer, limits=None, looks=None, track=False, free=False, still=False, rides=None):
        self.bones.append({"name": name, "at": at, "parent": parent, "layer": layer, "limits": limits, "looks": looks, "track": track, "free": free,
                           "still": still, "rides": rides})

    def join(self, shape, how, parts, start, top, end):
        self.moves.setdefault(shape, []).append((how, parts, start, top, end))


class _Handles:
    def __init__(self, plan, found, size, head, skin, rd, eye_z):
        self.plan, self.found, self.size, self.head, self.skin, self.words = plan, found, size, head, skin, rd.FACE_HANDLES
        self.used, self.limits, self.lids, self.rooms = set(), {}, {}, {}
        self.uppers, self.lowers, self.tracks, self.vowels = {}, {}, {}, []
        self.eye_z, self.lip_z, self.lip_far, self.mid, self.stages = eye_z, 0.0, 0.25 * size, 0.0, _stages
        self.held, self.bare = [], None

    def chain(self, name, axis, sign, shapes, most=0.35):
        shapes = sorted((s for s in shapes if self.found.get(s) and s not in self.used), key=lambda s: max(p[5] for p in self.found[s]))
        if not shapes:
            return
        if axis > 2:
            reach = TILT
        else:
            spot = max(self.found[shapes[-1]], key=lambda p: p[5])
            reach = min(max(abs(float(spot[6][axis])), 0.07 * self.size), most * self.size)
        tops = _stages([max(p[5] for p in self.found[s]) for s in shapes], min(0.3, 0.8 / len(shapes)))
        for k, s in enumerate(shapes):
            self.plan.join(s, "any", [(name, axis, sign / reach)], tops[k - 1] if k else 0.0, tops[k], tops[k + 1] if k + 1 < len(tops) else None)
        self.rooms.setdefault((name, axis, sign), []).append((reach, reach * min(b - a for a, b in zip([0.0] + tops, tops))))
        lim = self.limits.setdefault(name, {})
        lo, hi = lim.get(axis, (0.0, 0.0))
        lim[axis] = (min(lo, sign * reach), max(hi, sign * reach))
        self.used.update(shapes)

    def place(self, name, x, z, film, sliders, parent=None, knob=None, **more):
        if name not in self.limits:
            return
        at = Vector((x, self.skin.y(x, z), z))
        views = {k: face_looks.look(face_looks.art(self.skin, at, v["loops"], v["lines"], v["fills"]), v["color"], v["wide"])
                 for k, v in ((face_looks.FILM, film), (face_looks.SLIDERS, sliders))}
        self.plan.add(name, at, parent if parent in self.limits else self.head,
                      UPPER if name.startswith(("face_brow", "face_lid")) else MOUTH, self.limits[name], views)
        self.plan.bones[-1].update(more)
        if knob is not None:
            self.tracks[name] = knob, at

    def clear(self, name, axis, sign, far):
        at = {b["name"]: b for b in self.plan.bones if b["limits"]}
        if name not in at:
            return far
        for b in at.values():
            off = b["at"] - at[name]["at"]
            gap = sign * off[axis] if b["name"] != name and b["parent"] != name and abs(off[2 - axis]) < 0.15 * self.size else 0.0
            if gap > 0.0 and abs(gap - far) < CLEAR * self.size:
                near = gap - CLEAR * self.size
                far = near if near > LEAST * self.size else gap + CLEAR * self.size
        return far

    def widen(self):
        grow, known = {}, self.plan.grow or {}
        for (name, axis, sign), rooms in self.rooms.items():
            most = max(r for r, _ in rooms)
            k = MORE
            if axis < 3:
                k = max(k, LEAST * self.size / min(r for r, _ in rooms), STAGE * self.size / min(g for _, g in rooms))
                k = max(self.clear(name, axis, sign, min(k * most, max(MOST * self.size, most))) / most, 1.0)
            k = grow[name, axis, sign] = known.get((name, axis, sign), k)
            lo, hi = self.limits[name][axis]
            self.limits[name][axis] = (lo, hi * k) if sign > 0 else (lo * k, hi)
        self.plan.grow = grow
        for moves in self.plan.moves.values():
            for i, (how, parts, a, b, c) in enumerate(moves):
                if how == "any":
                    moves[i] = (how, [(n, axis, k / grow.get((n, axis, 1 if k > 0 else -1), 1.0)) for n, axis, k in parts], a, b, c)

    def lay_tracks(self):
        layers, inner = {b["name"]: b["layer"] for b in self.plan.bones}, ("face_corner.L", "face_corner.R")
        for name, (knob, at) in self.tracks.items():
            lim = dict(self.limits[name])
            if name in inner and 0 in lim:
                near = max(abs(knob[0] - self.mid) - 0.02 * self.size, 0.05 * self.size)
                lim[0] = (max(lim[0][0], -near), lim[0][1]) if knob[0] > self.mid else (lim[0][0], min(lim[0][1], near))
            v = face_looks.track(self.skin, at, (*knob, None), lim, self.size)
            if v is not None:
                self.plan.add("MCH-track-" + name, at, None, layers[name], looks={face_looks.SLIDERS: v}, track=True, rides=name)

    def pair(self, area, side, words, falls=()):
        out = []
        for s in "LR":
            got = self.movers([(area, s, w) for w in words], 0.3, True, falls)
            if got is not None:
                out.append((got[0] * (1.0 if s == side else -1.0, 1.0, 1.0), got[1]))
        return (np.concatenate([p for p, _ in out]), np.concatenate([f for _, f in out])) if out else None

    def leans(self, shapes, axis):
        for s in shapes:
            for p in self.found.get(s, ()):
                x, d = p[4][:, 0], np.linalg.norm(p[7], axis=1)
                if axis == 0:
                    return float((x * d ** 2).sum())
                if (x > 0).any() and (x < 0).any():
                    return float(p[7][x > 0, axis].mean() - p[7][x < 0, axis].mean())
        return 0.0

    def movers(self, shapes, share=0.6, both=False, falls=None):
        for s in shapes:
            got = [p for p in self.found.get(s, ()) if len(p[4]) > 5]
            if got:
                best = max(got, key=lambda p: p[5])
                far = np.linalg.norm(best[7], axis=1)
                on = far >= share * far.max()
                if falls is not None:
                    way = on & ((best[7][:, 2] < 0) == (s[2] in falls))
                    on = way if way.sum() > 5 else on
                return (best[4][on], far[on]) if both else best[4][on]
        return None


def _view(color, wide=2.0, loops=(), lines=(), fills=()):
    return {"color": color, "wide": wide, "loops": loops, "lines": lines, "fills": fills}


def _along(lo, hi, line, n=20):
    return [(float(x), float(line(x))) for x in np.linspace(lo, hi, n)]


def _on_eyes(h, size):
    for s, out in (("L", 1), ("R", -1)):
        lid, low = "face_lid." + s, "face_lid_low." + s
        E = lambda *words: [("eye", s, w) for w in words]
        whole = h.found.get(("eye", s, "close"))
        h.chain(lid, 2, 1, E(*h.words["lid_open"]))
        h.chain(lid, 2, -1, E(*h.words["lid_close" if whole else "lid_no_close"]))
        h.chain(lid, 4, -out, E(*h.words["lid_angry"]))
        h.chain(lid, 4, out, E(*h.words["lid_sad"]))
        h.chain(low, 2, 1, E(*h.words["low_lid_up"]))
        h.chain(low, 2, -1, E(*h.words["low_lid_down"]))
        h.chain(low, 4, -out, E(*h.words["low_lid_inner"]))
        h.chain(low, 4, out, E(*h.words["low_lid_outer"]))
        up = h.pair("eye", s, ("close", "halfclose", "wink", "open"), ("close", "halfclose", "wink"))
        down = h.pair("eye", s, ("lowlidup", "middown", "midup", "wink"), ("middown",))
        if up is not None:
            lo, hi, line = _upper_line(up, down, size)
            x, gap = 0.5 * (lo + hi), 0.03 * size
            over = lambda p, line=line, gap=gap: line(p) + gap
            k = ((hi if out > 0 else lo) + out * 0.09 * size, over(x))
            curve = _along(lo, hi, over)
            h.place(lid, x, over(x), _view(YELLOW, 2.3, lines=[curve]), _view(SIDE[s], lines=[curve], fills=[_round(*k, 0.044 * size)]), knob=k)
            h.lids[s] = [(p, over(p) + 0.06 * size) for p in np.linspace(lo, hi, 15)]
            h.uppers[s] = lo, hi, over
        if down is not None and s in h.lids:
            below = down[0][:, 2] < 0.5 * (max(z for _, z in h.lids[s]) + float(np.median(down[0][:, 2])))
            down = (down[0][below], down[1][below])
        if down is not None and len(down[0]) > 5:
            lo, hi, line = _edge(*down, 2, -1)
            x, gap = 0.5 * (lo + hi), -0.03 * size
            under = lambda p, line=line, gap=gap: line(p) + gap
            curve, k = _along(lo, hi, under), (x, under(x))
            h.place(low, x, under(x), _view(YELLOW, 2.3, lines=[curve]), _view(SIDE[s], lines=[curve], fills=[_round(*k, 0.04 * size)]), knob=k)
            h.lowers[s] = lo, hi, under


def _brow(h, name, s, pts, size, **more):
    lo, hi, top = _curve(pts, np.max, 3)
    _, _, low = _curve(pts, np.min, 3)
    gap = 0.028 * size
    thick = [top(x) - low(x) for x in np.linspace(lo, hi, 9)]
    lean = float(np.polyfit(pts[:, 0], pts[:, 2], 1)[0])
    if max(thick) > 0.22 * size or abs(lean) > 0.5:
        c, half = pts.mean(0), max(0.5 * (hi - lo), 0.3 * size)
        lean, mid = min(max(lean, -0.35), 0.35), float(c[0])
        lo, hi = mid - half, mid + half
        rise = lambda x: float(c[2]) + lean * (x - mid) - 0.06 * size * ((x - mid) / half) ** 2
        up = max([p[1] + 0.1 * size - rise(p[0]) for p in h.lids.get(s, ()) if lo <= p[0] <= hi] + [0.0])
        top, low = (lambda x: rise(x) + up + 0.03 * size), (lambda x: rise(x) + up - 0.03 * size)
    high = lambda x: max(top(x), low(x)) + gap
    under = lambda x: min(top(x), low(x)) - gap
    x = 0.5 * (lo + hi)
    k = (x, high(x) + 0.05 * size)
    h.place(name, x, 0.5 * (high(x) + under(x)), _view(YELLOW, 2.3, loops=[_ribbon(lo - gap, hi + gap, under, high)]),
            _view(SIDE[s], lines=[_along(lo, hi, lambda p: high(p) + 0.05 * size)], fills=[_round(*k, 0.05 * size)]), knob=k, **more)
    near = lo if s == "L" else hi
    return 0.5 * (top(near) + low(near))


def _on_brows(h, size):
    ends = []
    for s, out in (("L", 1), ("R", -1)):
        name = "face_brow." + s
        B = lambda *words: [("brow", s, w) for w in words]
        h.chain(name, 2, 1, B(*h.words["brow_up"]))
        h.chain(name, 2, -1, B(*h.words["brow_down"]))
        h.chain(name, 4, -out, B(*h.words["brow_angry"]))
        h.chain(name, 4, out, B(*h.words["brow_sad"]))
        h.chain(name, 0, -out, B(*h.words["brow_in"]))
        pts = h.movers(B(*h.words["brow_outline"]), 0.5)
        if pts is None:
            continue
        ends.append(_brow(h, name, s, pts, size))
    fronts = [("brow", s, w) for s in ("L", "R", "") for w in h.words["brow_front"]]
    front = [p for s in fronts for p in h.found.get(s, ())]
    if ends and front:
        way = 1 if sum(float(p[6][2]) for p in front) > 0 else -1
        for s in fronts:
            h.chain("face_brow_mid", 2, way, [s])
        z = sum(ends) / len(ends)
        h.place("face_brow_mid", 0.0, z, _view(YELLOW, 1.5, loops=[_triangle(0.0, z, 0.046 * size, False)]), _view(MIDDLE, fills=[_round(0.0, z, 0.038 * size)]), knob=(0.0, z))


SNARLS = ((0.27, 0.5), (0.27, 0.56), (0.24, 0.6), (0.2, 0.66), (0.17, 0.7), (0.27, 0.42), (0.27, 0.36))


def _apart(p, loop):
    a, b = np.array(loop, dtype=float), np.array(loop[1:] + loop[:1], dtype=float)
    d = b - a
    k = np.clip(((np.array(p) - a) * d).sum(1) / np.maximum((d * d).sum(1), 1e-12), 0.0, 1.0)
    return float(np.linalg.norm(a + d * k[:, None] - np.array(p), axis=1).min())


def _tongue(h, x, z, size):
    b, w = (z - 0.17 * size, 0.035 * size) if h.low_teeth else (z - 0.13 * size, 0.05 * size)
    return b, w, [(x - w, b + 0.5 * w), (x + w, b + 0.5 * w)] + [(x + w * math.cos(a), b - w * math.sin(a)) for a in (math.pi * k / 12 for k in range(13))]


def _corner_moon(x, z, a, far, size, way):
    half = far + 0.16 * size
    for k in range(11):
        moon = _moon(a - way * 0.02 * size, z, (0.1 - 0.006 * k) * size, 0.055 * size, way)
        if all((0.27 * (1.0 - u * u) - 0.012) * size > q - z > (0.012 - 0.21 * (1.0 - u ** 2.4)) * size for u, q in ((min(abs(p - x) / half, 1.0), q) for p, q in moon)):
            break
    return moon


def _on_mouth(h, mouth, size):
    lips = "face_mouth"
    W = lambda key: [("mouth", "", w) for w in h.words[key]]
    for w, axis, sign in (("left", 0, 1), ("right", 0, -1), ("up", 2, 1), ("down", 2, -1)):
        h.chain(lips, axis, sign, [("mouth", "", w)])
    h.chain(lips, 2, 1, W("lips_up"))
    smirk = W("lips_tilt")
    h.chain(lips, 4, -1 if h.leans(smirk, 2) > 0 else 1, smirk)
    corners = {}
    for s, out in (("L", 1), ("R", -1)):
        for w, axis, sign in (("out", 0, out), ("in", 0, -out), ("up", 2, 1), ("down", 2, -1)):
            h.chain("face_corner." + s, axis, sign, [("mouth", s, w)])
        pts = [p.mean(0) for p in (h.movers([("mouth", s, w)], 0.85) for w in ("out", "up", "in", "down")) if p is not None]
        if pts:
            at = np.median(pts, axis=0)
            corners[s] = (max(abs(float(at[0]) - mouth.x), 0.16 * size), float(at[2]))
    z = sum(c[1] for c in corners.values()) / len(corners) if corners else mouth.z
    x = mouth.x
    far = sum(c[0] for c in corners.values()) / len(corners) if corners else 0.25 * size
    h.lip_z, h.lip_far, h.mid = z, far, x
    half = far - 0.015 * size
    h.place(lips, x, z, _view(YELLOW, 2.3, loops=[_lips(x, z, far + 0.16 * size, 0.27 * size, 0.21 * size), _lips(x, z, half, 0.09 * size, 0.09 * size)]),
            _view(MIDDLE, 2.5, loops=[_lips(x, z, half, 0.09 * size, 0.09 * size)], fills=[_round(x, z, 0.036 * size)]))
    for s in corners:
        way = 1 if s == "L" else -1
        a = x + way * (far + 0.045 * size)
        h.place("face_corner." + s, a, z, _view(YELLOW, 2.0, loops=[_corner_moon(x, z, a, far, size, way)]),
                _view(SIDE[s], 1.5, fills=[_round(a, z, 0.034 * size)]), lips, (a, z))
    _vowels(h, x, z, size, lips)
    for name, word, way in (("face_teeth_up", "up", 1), ("face_teeth_low", "down", -1)):
        h.chain(name, 2, way, [("teeth", "", word)], 0.12)
        b = z + way * 0.122 * size
        h.place(name, x, b, _view(BLUE, 1.5, loops=[_square(x, b, 0.038 * size, 0.02 * size)]), _view(QUIET, 1.5, fills=[_round(x, b, 0.02 * size)]), lips)
    out, lick = W("tongue_down"), W("tongue_side")
    if any(h.found.get(s) for s in out) and any(h.found.get(s) for s in lick) and abs(h.leans(out, 0)) > abs(h.leans(lick, 0)):
        out, lick = lick, out
    h.chain("face_tongue", 2, -1, out)
    h.chain("face_tongue", 0, 1 if h.leans(lick, 0) > 0 else -1, lick)
    h.chain("face_tongue", 2, 1, W("tongue_up"))
    h.low_teeth = h.low_teeth or "face_teeth_low" in h.limits
    b, w, tongue = _tongue(h, x, z, size)
    h.place("face_tongue", x, b, _view(BLUE, 1.5, loops=[tongue]), _view(QUIET, 1.5, loops=[tongue], fills=[_round(x, b, 0.4 * w)]), lips)
    t, puffs = size / 50.0, []
    nose = _closed_curve([(x + u * t, z + v * t) for u, v in ((0, 38), (4.6, 32.6), (10.4, 25), (8.4, 18.8), (0, 16.8), (-8.4, 18.8), (-10.4, 25), (-4.6, 32.6))])
    for s, out in (("L", 1), ("R", -1)):
        M = lambda key: [("mouth", s, w) for w in h.words[key]]
        h.chain("face_cheek." + s, 2, 1, M("cheek_up"), 0.2)
        h.chain("face_cheek." + s, 2, -1, M("cheek_down"), 0.2)
        h.chain("face_snarl." + s, 2, 1, M("snarl_up"), 0.2)
        h.chain("face_snarl." + s, 2, -1, M("snarl_down"), 0.2)
        a, b = x + out * (far + 0.3 * size), z + 0.34 * size
        mid, wide, tall = a, size / 50.0, z + 0.42 * size
        if s in h.uppers:
            lo, hi, _ = h.uppers[s]
            mid, wide = 0.5 * (lo + hi), min(max((hi - lo) / 48.0, 0.7 * size / 50.0), 1.4 * size / 50.0)
        if s in h.lowers:
            lo, hi, under = h.lowers[s]
            tall = min(tall, min(under(p) for p in np.linspace(lo, hi, 9)) - 0.27 * size)
        pouch = _closed_curve([(mid + out * u * wide, tall + v * size / 50.0) for u, v in POUCH])
        h.place("face_cheek." + s, a, b, _view(YELLOW, 2.3, loops=[pouch]), _view(SIDE[s], 1.5, fills=[_round(a, b, 0.04 * size)]), None, (a, b))
        puffs += [(x + out * (p - x), q) for p, q in pouch] if "face_cheek." + s in h.limits else []
    room = lambda c: min(_apart((x + c[0] * size, z + c[1] * size), k) for k in [nose] + [puffs[i:i + len(pouch)] for i in range(0, len(puffs), len(pouch))]) / size
    side = next((c for c in SNARLS if room(c) > 0.052), None) or max(SNARLS, key=room)
    for s, out in (("L", 1), ("R", -1)):
        a, b = x + out * side[0] * size, z + side[1] * size
        h.place("face_snarl." + s, a, b, _view(BLUE, 1.7, loops=[_round(a, b, 0.036 * size)]), _view(SIDE[s], 1.5, fills=[_round(a, b, 0.034 * size)]), None, (a, b))
    h.chain("face_snarl_mid", 2, 1, W("nose_up"), 0.2)
    h.chain("face_snarl_mid", 2, -1, W("nose_down"), 0.2)
    b = z + 0.4 * size
    h.place("face_snarl_mid", x, b, _view(YELLOW, 2.3, loops=[nose]), _view(MIDDLE, 1.5, fills=[_round(x, b, 0.034 * size)]), None, (x, b))


def _vowels(h, x, z, size, parent):
    found = h.found
    ring = [(label, way, sorted((("mouth", "", w) for w in words if found.get(("mouth", "", w))), key=lambda s: max(p[5] for p in found[s]))) for label, way, words in VOWELS]
    if not any(shapes for _, _, shapes in ring):
        return
    h.vowels = [(label or "M", shapes) for label, way, shapes in ring if shapes and (label or way == (0, 1))]
    have = {way for _, way, shapes in ring if shapes}
    mixed = [(label, way, shapes) for label, way, shapes in ring if label and not shapes and 0 not in way and {(way[0], 0), (0, way[1])} <= have]
    lift = LEAST * size if ring[2][2] else 0.0
    ring = [r for r in ring if r[2] or 0 in r[1]]
    name = "face_jaw"
    opened = [s for _, way, shapes in ring if way == (0, -1) for s in shapes]
    drop = max((p[5] for s in opened for p in found[s]), default=0.0)
    wide, deep = 0.25 * size, MORE * min(max(drop, 0.15 * size), 0.25 * size)
    cross = lambda a, b: a[0] * b[1] - a[1] * b[0]
    span = lambda v: (wide * v[0], (deep if v[1] < 0 else LEAST * size) * v[1])
    xs = np.linspace(-0.42 * size, 0.42 * size, 15)
    chin = np.polyfit(np.abs(xs), [h.skin.chin(x + u, z - 0.1 * size, size) for u in xs], 2)
    chin = lambda p, fit=chin: float(np.polyval(fit, math.hypot(p - x, 0.09 * size)))
    flat = max(0.1 * size - chin(x + 0.36 * size) + chin(x), 0.0)
    chin = lambda p, line=chin: line(p) + flat * ((p - x) / (0.36 * size)) ** 2
    edge = min(max(z - chin(x), 0.35 * size), 0.75 * size)
    mid = min(z - 0.5 * (edge + 0.07 * size), z - 0.266 * size)
    at = Vector((x, h.skin.y(x, mid), mid))
    letters, arc = face_looks.Draw(), face_looks.Draw()
    for i, (label, way, shapes) in enumerate(ring):
        if not shapes or way[1] > 0 and not lift:
            continue
        me, last, after = span(way), span(ring[i - 1][1]), span(ring[(i + 1) % len(ring)][1])
        a, b = cross(me, after), cross(last, me)
        parts = [(name, 0, after[1] / a), (name, 2, -after[0] / a), (name, 0, -last[1] / b), (name, 2, last[0] / b)]
        tops = _stages([max(p[5] for p in found[s]) for s in shapes])
        for k, s in enumerate(shapes):
            h.plan.join(s, "fan", parts, tops[k - 1] if k else 0.0, tops[k], tops[k + 1] if k + 1 < len(tops) else None)
        h.used.update(shapes)
    room = lambda k: all(mid - k * deep - 0.04 * size > chin(x + k * wide * u) + 0.115 * size for u in (0, 1))
    near = next((k for k in np.arange(1.0, 0.4, -0.02) if room(k)), 0.4)
    for label, way, shapes in ring + mixed:
        if label and (shapes or 0 not in way):
            u, v = (near * p for p in span(way)) if way[1] else span(way)
            up = max(v, min(chin(x + u) - mid + 0.125 * size, -0.088 * size)) if way[1] < 0 else v
            for d, w in ((letters, up), (arc, v)):
                d.text(label, u, w, 0.066 * size, "CENTER", h.skin.y(x + u, mid + w) - at.y)
    bow = [(0.82 * wide * math.cos(a), -0.78 * near * deep * math.sin(a)) for a in (math.pi * k / 28 for k in range(29))]
    arc.line([(u, v, h.skin.y(x + u, mid + v) - at.y) for u, v in bow], True)
    h.limits[name] = {0: (-wide, wide), 2: (-deep, lift)}
    h.plan.add("MCH-" + name, at, parent if parent in h.limits else h.head, MOUTH, track=True,
               looks={face_looks.FILM: face_looks.look(letters, QUIET, 1.0), face_looks.SLIDERS: face_looks.look(arc, QUIET, 1.0)})
    c = 0.36 * size
    line = lambda p: chin(p) + 0.025 * size
    h.place(name, x, mid, _view(GREEN, 2.4, [_crescent(x - c, x + c, line, 0.045 * size), _round(x, mid, 0.042 * size)], fills=[_round(x, mid, 0.02 * size, None, 16)]),
            _view(MIDDLE, 2.0, fills=[_round(x, mid, 0.044 * size)]), parent)


def _touched(meshes, space, names):
    out = {}
    for o in meshes:
        mine = {g.index: g.name for g in o.vertex_groups if g.name in names}
        on = [(v.index, mine[g.group], g.weight) for v in o.data.vertices for g in v.groups if g.group in mine and g.weight > 0.05] if mine else ()
        if not on:
            continue
        m, sk = np.array(space @ o.matrix_world), o.data.shape_keys
        co = _co(sk.key_blocks[0].data if sk else o.data.vertices, len(o.data.vertices)) @ m[:3, :3].T + m[:3, 3]
        for i, n, w in on:
            out.setdefault(n, []).append((*co[i], w))
    return {n: np.array(rows) for n, rows in out.items()}


def _own_bones(rig, head, rd, meshes, space, found, eyes):
    B, coll = rig.data.bones, rig.data.collections_all.get(parts.FACE)
    balls = {c.name for n in eyes.values() for c in (B[n], *B[n].children_recursive)}
    areas = {b.name: parts.face_area(b.name) for b in (coll.bones if coll else ())
             if b.name not in balls and not rd.eye_side(b.name) and any(p.name == head for p in b.parent_recursive)}
    areas = {n: a for n, a in areas.items() if a}
    tongue = {w for k in ("tongue_down", "tongue_side", "tongue_up") for w in rd.FACE_HANDLES[k]}
    done = {(s[0], s[1]) for s, spots in found.items() if spots}
    if any(spots and s[0] == "mouth" and s[2] in tongue for s, spots in found.items()):
        done.add(("tongue", ""))
    same = {"brow": "brow", "lid": "eye", "teeth": "teeth", "tongue": "tongue"}
    spots, out = _touched(meshes, space, set(areas)), []
    for n, area in areas.items():
        family = [c.name for c in (B[n], *B[n].children_recursive) if c.name in spots]
        if not family:
            continue
        pts = np.concatenate([spots[c] for c in ([n] if n in spots else family)])
        x, z = (float((pts[:, i] * pts[:, 3]).sum() / pts[:, 3].sum()) for i in (0, 2))
        above = next((p.name for p in B[n].parent_recursive if areas.get(p.name) == area), None)
        side = "L" if x > 0 else "R"
        by = same.get(area, "mouth")
        if (by, "") in done or (by, side) in done:
            continue
        out.append({"bone": n, "area": area, "side": side, "x": x, "z": z, "pts": pts[:, :3], "w": pts[:, 3], "above": above, "parent": B[n].parent.name})
    return out


def _bare(meshes, space, rd, names):
    verts, faces = [], []
    for o, sk in _keyed(_faces(meshes, rd)):
        m, at, n = np.array(space @ o.matrix_world), len(verts), len(o.data.vertices)
        mine = {g.index for g in o.vertex_groups if g.name in names}
        own = {v.index for v in o.data.vertices for g in v.groups if g.group in mine and g.weight > 0.01} if mine else set()
        verts += ((_co(sk.key_blocks[0].data, n) + _settled(sk, rd, n)) @ m[:3, :3].T + m[:3, 3]).tolist()
        faces += [[at + v for v in p.vertices] for p in o.data.polygons if own.isdisjoint(p.vertices)]
    if not faces:
        return None
    tree, near, back = BVHTree.FromPolygons(verts, faces), min(v[1] for v in verts) - 1.0, Vector((0.0, 1.0, 0.0))

    def skin(pts):
        hits = [tree.ray_cast(Vector((float(x), near, float(z))), back)[0] for x, z in pts]
        return np.array([np.nan if p is None else p.y for p in hits])
    return skin


def _powers(x, z):
    return x, z, x * x, x * z, z * z, x ** 3, x * x * z, x * z * z, z ** 3


def _slide(skin, pts, size, tilts):
    flat, home = pts[:, [0, 2]], skin(pts[:, [0, 2]])
    front = home - pts[:, 1]
    on = np.abs(front) < 0.2 * size
    if on.sum() < 4 or on.mean() < 0.6:
        return None
    flat, home, front, c = flat[on], home[on], front[on], flat.mean(0)
    around = np.array([(a, b) for a in np.linspace(-0.12, 0.12, 5) for b in np.linspace(-0.12, 0.12, 5)]) * size

    def lean(off):
        y = skin(c + off + around)
        ok = np.abs(y - np.nanmedian(y)) < 0.25 * size if np.isfinite(y).any() else np.zeros(len(y), bool)
        return np.linalg.lstsq(np.c_[np.ones(ok.sum()), around[ok]], y[ok], rcond=None)[0][1:] if ok.sum() > 12 else None
    flatly = lean(np.zeros(2))
    if flatly is None:
        return None
    rows, ends = [], []
    keep = np.clip(front, 0.0, 0.012 * size)
    for x in np.linspace(-0.24, 0.24, 9) * size:
        for z in np.linspace(-0.37, 0.44, 13) * size:
            tilt = lean(np.array((x, z)))
            if tilt is None:
                continue
            tilt, best = np.clip(tilt - flatly, -0.8, 0.8), []
            for a in tilts:
                turned = (flat - c) @ np.array(((math.cos(a), -math.sin(a)), (math.sin(a), math.cos(a))))
                y = skin(c + (x, z) + turned)
                ok = np.abs(y - home) < 0.6 * size
                if ok.mean() < 0.6:
                    continue
                left = (y - home - turned @ tilt)[ok]
                best.append(min(float(left.mean()), float((left + (front - keep)[ok]).min())))
            if best:
                rows.append(_powers(x, z))
                ends.append((min(best), -math.atan(tilt[1]), math.atan(tilt[0])))
    if len(rows) < 30:
        return None
    rows, ends = np.array(rows), np.array(ends)
    return {"c": pts.mean(0), "rows": rows, "want": ends[:, 0], "y": _under(rows, ends[:, 0]), "rx": _fit(rows, ends[:, 1]), "rz": _fit(rows, ends[:, 2]), "tilt": 0.0}


def _fit(rows, y):
    unit = np.abs(rows).max(0)
    return np.linalg.lstsq(rows / unit, y, rcond=None)[0] / unit


def _under(rows, most):
    want = most.copy()
    for _ in range(12):
        k = _fit(rows, want)
        want -= np.maximum(rows @ k - most, 0.0)
    return _fit(rows, want)


def _clear(h, slides, spots, at):
    verts = {}
    for i, b in enumerate(spots):
        for p, w in zip(b["pts"], b["w"]):
            verts.setdefault(tuple(np.round(p, 6)), {})[i] = float(w)
    v = np.array(list(verts))
    W = np.array([[w.get(i, 0.0) for i in range(len(spots))] for w in verts.values()])
    W /= np.maximum(W.sum(1, keepdims=True), 1.0)
    home, size = h.bare(v[:, [0, 2]]), h.size
    keep = np.clip(home - v[:, 1], 0.0, 0.012 * size)
    on = np.abs(home - v[:, 1]) < 0.2 * size
    poses = [(x, z, a, k) for x in (-0.1, 0.0, 0.1) for z in (-0.13, -0.065, 0.0, 0.07, 0.14, 0.2) for a in (-TILT, 0.0, TILT) for k in (-0.12, 0.0, 0.12)]

    def sunk(poses):
        out = [([], [], [0.0]) for _ in slides]
        bad = []
        for x, z, a, k in poses:
            turn, now, where = Matrix.Rotation(a, 3, "Y"), v * (1.0 - W.sum(1, keepdims=True)), []
            for i, s in enumerate(slides):
                off = s["c"] - at
                go = np.array(turn @ Vector((off[0], 0.0, off[2] + k * size))) + (x * size, 0.0, z * size) - (off[0], 0.0, off[2])
                r = np.array(_powers(go[0], go[2]))
                where.append(r)
                R = np.array(turn @ Matrix.Rotation(r @ s["rz"], 3, "Z") @ Matrix.Rotation(r @ s["rx"], 3, "X"))
                now = now + W[:, i:i + 1] * ((v - s["c"]) @ R.T + s["c"] + (go[0], r @ s["y"] - s["tilt"] * abs(a), go[2]))
            deep = now[:, 1] - (h.bare(now[:, [0, 2]]) - keep)
            deep = np.where(on & (np.abs(deep) < 0.5 * size), deep, 0.0)
            if deep.max() < 0.004 * size:
                continue
            bad.append((x, z, a, k))
            for i, s in enumerate(slides):
                d = float((deep * (W[:, i] > 0.2)).max())
                if d > 0.0:
                    out[i][0].append(where[i])
                    out[i][1].append(float(where[i] @ s["y"]) - 1.5 * d)
                    out[i][2].append(d / abs(a) if a else 0.0)
        return bad, out
    left = poses
    for k in range(11):
        left, out = sunk(poses if k % 5 == 0 else left)
        if not left and k % 5 == 0:
            break
        for s, (rows, most, _) in zip(slides, out):
            if rows:
                s["rows"], s["want"] = np.concatenate([s["rows"], rows]), np.concatenate([s["want"], most])
                s["y"] = _under(s["rows"], s["want"])
    for s, (_, _, most) in zip(slides, sunk(poses)[1]):
        s["tilt"] = 1.1 * max(most)


def _follow(h, name, spots, names, above=""):
    slides = [_slide(h.bare, b["pts"], h.size, (-TILT, 0.0, TILT)) if h.bare else None for b in spots]
    at = {b["name"]: b["at"] for b in h.plan.bones}
    if all(slides):
        _clear(h, slides, spots, np.array(at[name]))
    for b, n, k in zip(spots, names, slides):
        if k is None:
            next(p for p in h.plan.bones if p["name"] == n)["holds"] = (b["bone"],)
            continue
        c, spot = k["c"], n
        if above:
            x, z, spot = c[0] - at[above].x, c[2] - at[above].z, "MCH-spot-" + n
            read = {"a": (n, "LOC_X"), "b": (n, "LOC_Z"), "c": (above, "LOC_X"), "d": (above, "LOC_Z"), "e": (above, "ROT_Y")}
            h.plan.add(spot, Vector(c), h.head, "MCH", free=True)
            h.plan.bones[-1]["drives"] = [("location", 0, "c+(a%+.5f)*cos(e)+(b%+.5f)*sin(e)%+.5f" % (x, z, -x), read), ("location", 2, "d+(b%+.5f)*cos(e)-(a%+.5f)*sin(e)%+.5f" % (z, x, -z), read)]
        read = {"a": (spot, "LOC_X"), "b": (spot, "LOC_Z")}
        line = lambda k: "a*(%.4g%+.4g*a%+.4g*b%+.4g*a*a%+.4g*a*b%+.4g*b*b)+b*(%.4g%+.4g*b%+.4g*b*b)" % tuple(k[i] for i in (0, 2, 3, 5, 6, 7, 1, 4, 8))
        h.plan.add("MCH-skin-" + n, Vector(c), n, "MCH", free=True)
        h.plan.bones[-1].update(holds=(b["bone"],), drives=[("location", 1, line(k["y"]) + ("-%.4g*abs(e)" % k["tilt"] if k["tilt"] else ""), {**read, "e": (above or n, "ROT_Y")}), ("rotation_euler", 0, line(k["rx"]), read), ("rotation_euler", 2, line(k["rz"]), read)])


def _lick(h, name, licks, parent, down):
    pts = np.concatenate([b["pts"] for b in licks])
    size, tip, root = h.size, float(pts[:, 1].min()), float(pts[:, 1].max())
    long, lips = max(root - tip, 0.1 * size), h.skin.y(h.mid, h.lip_z) + h.skin.lift if "face_mouth" in h.limits else tip
    gear, bend = (max(tip - lips, 0.0) + 0.42 * size) / down, 0.9 / size
    back = pts[pts[:, 1] > root - 0.25 * long]
    hub, read = "MCH-root-" + name, {"a": (name, "LOC_X"), "b": (name, "LOC_Z")}
    out = "%.5g*max(-b,0)" % gear
    dip = max(float(pts[:, 2].max()) - h.lip_z + 0.03 * size, 0.0) if "face_mouth" in h.limits else 0.0
    turn = lambda axis: {**read, "c": (name, "ROT_" + axis)}
    h.plan.add(hub, Vector(back.mean(0)), parent, "MCH", free=True)
    h.plan.bones[-1]["drives"] = [("location", 2, "-%.5g*min(max(-b,0)*%.5g,1)" % (dip, 1.2 * gear / max(tip - lips, 0.1 * size)), read),
                                  ("rotation_euler", 0, "c-atan(max(b,0)/%.5g)" % long, turn("X")), ("rotation_euler", 1, "c", turn("Y")),
                                  ("rotation_euler", 2, "c+atan(a/(%.5g+%s))" % (long, out), turn("Z"))]
    for i, b in enumerate(licks):
        c = b["pts"].mean(0)
        past = "max(%s-%.5g,0)" % (out, max(float(c[1]) - lips, 0.0))
        h.plan.add("MCH-lick-%d" % (i + 1), Vector(c), hub, "MCH", free=True)
        h.plan.bones[-1].update(holds=(b["bone"],), drives=[("location", 1, "-" + out, read), ("location", 2, "-%.5g*pow(%s,2)" % (bend, past), read),
                                                           ("rotation_euler", 0, "atan(%.5g*%s)" % (2.0 * bend, past), read)])


def _on_bones(h, own, size):
    box = lambda x, low, high: {0: (-x * size, x * size), 2: (-low * size, high * size)}
    for s in "LR":
        got = sorted((b for b in own if b["area"] == "brow" and b["side"] == s), key=lambda b: abs(b["x"]))
        name = "face_brow." + s
        if not got or name in h.limits:
            continue
        first = [b for b in got if b["above"] is None]
        top = first[0] if len(first) == 1 else None
        spots = [b for b in got if b["above"] == top["bone"]] if top else first
        above = {b["parent"] for b in first}
        h.limits[name] = {**box(0.1, 0.13, 0.2), 4: (-TILT, TILT)}
        _brow(h, name, s, np.concatenate([b["pts"] for b in got]), size, still=True, parent=above.pop() if len(above) == 1 else h.head)
        words = {1: ("mid",), 2: ("in", "out"), 3: ("in", "mid", "out")}.get(len(spots)) or [str(i + 1) for i in range(len(spots))]
        names = ["face_brow_%s.%s" % (w, s) for w in words]
        if top:
            _follow(h, name, [{**top, "pts": np.concatenate([b["pts"] for b in got]), "w": np.concatenate([np.ones(len(b["w"])) for b in got])}], [name])
        for n, b in zip(names, spots):
            h.limits[n] = box(0.1, 0.12, 0.12)
            dot = _round(b["x"], b["z"], 0.034 * size)
            h.place(n, b["x"], b["z"], _view(YELLOW, 1.5, fills=[dot]), _view(SIDE[s], 1.5, fills=[dot]), still=True, parent=b["parent"] if top else name)
        if top:
            for n, b in zip(names, spots):
                _follow(h, n, [b], [n])
        else:
            _follow(h, name, spots, names, name)
        h.held.append(("brow", name, s, names))
    more = [b for b in own if b["area"] != "brow" and b["above"] is None]
    teeth = sorted((b for b in more if b["area"] == "teeth"), key=lambda b: -b["z"])
    lips = "face_mouth" in h.limits
    for i, b in enumerate(teeth if len(teeth) == 2 else ()):
        n, x, z = "face_teeth_" + ("low" if i else "up"), b["x"], b["z"]
        if lips:
            x, z = h.mid, h.lip_z + (-0.122 if i else 0.122) * size
        h.limits[n] = box(0.12, 0.12, 0.12)
        h.place(n, x, z, _view(BLUE, 1.5, loops=[_square(x, z, 0.038 * size, 0.02 * size)]), _view(QUIET, 1.5, fills=[_round(x, z, 0.02 * size)]),
                still=True, holds=(b["bone"],), parent=b["parent"], turn=True)
        h.held.append(("teeth", n, "", ()))
    licks = [b for b in more if b["area"] == "tongue"]
    if licks and "face_tongue" not in h.limits:
        b = min(licks, key=lambda b: float(b["pts"][:, 1].min()))
        x = h.mid if lips else b["x"]
        z, w, loop = _tongue(h, x, h.lip_z if lips else b["z"] + (0.17 if h.low_teeth else 0.13) * size, size)
        h.limits["face_tongue"] = box(0.2, 0.3, 0.2)
        h.place("face_tongue", x, z, _view(BLUE, 1.5, loops=[loop]), _view(QUIET, 1.5, loops=[loop], fills=[_round(x, z, 0.4 * w)]),
                still=True, parent=b["parent"], turn=True)
        _lick(h, "face_tongue", licks, b["parent"], 0.3 * size)
        h.held.append(("tongue", "face_tongue", "", ()))
    for b in more:
        if any(b["bone"] in p.get("holds", ()) for p in h.plan.bones):
            continue
        s = "" if abs(b["x"]) < 0.06 * size else b["side"]
        word = parts.face_word(b["bone"])
        n, k = "face_%s%s" % (word, "." + s if s else ""), 2
        while n in h.limits:
            n, k = "face_%s_%d%s" % (word, k, "." + s if s else ""), k + 1
        h.limits[n] = box(0.2, 0.2, 0.2)
        dot = _round(b["x"], b["z"], 0.045 * size)
        h.place(n, b["x"], b["z"], _view(YELLOW, 2.0, loops=[dot]), _view(SIDE[s], 1.5, fills=[dot]), still=True, holds=(b["bone"],), parent=b["parent"], turn=True,
                layer=UPPER if b["area"] == "lid" else MOUTH)
        h.held.append(("spot", n, "eye" if b["area"] == "lid" else "mouth", (b["x"], b["z"])))


def _on_face(plan, found, mouth, size, head, skin, rd, eye_z, own=(), bare=None):
    h = _Handles(plan, found, size, head, skin, rd, eye_z)
    h.bare = bare
    h.low_teeth = sum(b["area"] == "teeth" and b["above"] is None for b in own) == 2
    _on_eyes(h, size)
    _on_brows(h, size)
    if mouth is not None:
        _on_mouth(h, mouth, size)
    h.widen()
    if own and plan.moves:
        _on_bones(h, own, size)
    h.lay_tracks()
    face_looks.fine(h, mouth, size)


def _irises(meshes, space, rig, eyes, size, middle):
    B = rig.data.bones
    families = {s: {n} | {c.name for c in B[n].children_recursive} for s, n in eyes.items()}
    seen = []
    for o in meshes:
        spots, count = {}, 0
        for s, n in eyes.items():
            got = _moved_by([o], space, families[s])
            if got:
                co = got[0][1]
                c = 0.5 * (co.min(0) + co.max(0))
                if max(abs(c[0] - B[n].head_local.x), abs(c[2] - B[n].head_local.z)) < 0.6 * size:
                    spots[s], count = (float(c[0]), float(c[2])), count + len(co)
        if spots:
            seen.append((spots, count))
    pairs = [(abs(p["L"][0] + p["R"][0] - 2.0 * middle), -count, p) for p, count in seen if len(p) == 2]
    if pairs:
        least = min(p[0] for p in pairs)
        best = min((p for p in pairs if p[0] < least + 0.03 * size), key=lambda p: p[1])[2]
        half, z = 0.5 * (best["L"][0] - best["R"][0]), 0.5 * (best["L"][1] + best["R"][1])
        return {"L": (middle + half, z), "R": (middle - half, z)}
    out = {}
    for spots, _ in sorted(seen, key=lambda p: p[1]):
        out.update(spots)
    return out


def _before(meshes, space, spots, size, middle):
    wide, z = max(abs(p.x - middle) for p in spots) + 0.3 * size, sum(p.z for p in spots) / len(spots)
    out = []
    for o in util.shown(meshes):
        m = np.array(space @ o.matrix_world)
        co = _co(o.data.vertices, len(o.data.vertices)) @ m[:3, :3].T + m[:3, 3]
        w = (np.abs(co[:, 2] - z) < 0.25 * size) & (np.abs(co[:, 0] - middle) < wide)
        if w.any():
            out.append(float(co[w, 1].min()))
    return min(out, default=min(p.y for p in spots) - size)


def _eyes(plan, rig, eyes, size, front, seen, middle, away):
    B = rig.data.bones
    apart = max(2 * max(abs(B[n].head_local.x - middle) for n in eyes.values()), 0.5 * size)
    y = min(B[n].head_local.y for n in eyes.values())
    y = max(min(front, y - 0.5 * size) - 0.08 * size, y - away * apart)
    at = {s: Vector((B[n].head_local.x, y, B[n].head_local.z)) for s, n in eyes.items()}
    off = {s: (seen[s][0] - p.x, seen[s][1] - p.z) if s in seen else (0.0, 0.0) for s, p in at.items()}
    mid = sum(at.values(), Vector()) / len(at)
    if len(at) == 2:
        mid.x = middle
    L, F, S = face_looks, face_looks.FILM, face_looks.SLIDERS
    r, big = 0.13 * size, min(0.2 * size, 0.42 * apart)
    spots = sorted((p.x - mid.x + off[s][0], p.z - mid.z + off[s][1]) for s, p in at.items())
    z = sum(p[1] for p in spots) / len(spots)
    bar = L.Draw().line(_square(0.0, z, 0.045 * size), True)
    if len(spots) == 2 and spots[1][0] - spots[0][0] > 2.1 * big + 0.09 * size:
        bar.line([(spots[0][0] + big, spots[0][1]), (-0.045 * size, z)]).line([(0.045 * size, z), (spots[1][0] - big, spots[1][1])])
    plan.add("MCH-" + EYES_CTRL, mid, None, "MCH")
    plan.add(EYES_CTRL, mid, "MCH-" + EYES_CTRL, EYES, free=True,
             looks={F: L.look(bar, BLUE), S: L.look(L.Draw().line(L.capsule(spots, r), True), MIDDLE, 2.5)})
    for s, p in at.items():
        x, z = off[s]
        plan.add("face_eye." + s, p, EYES_CTRL, EYES, limits={},
                 looks={F: L.look(L.Draw().line(_round(x, z, big, None, 40), True).fill(_round(x, z, 0.018 * size)), BLUE),
                        S: L.look(L.Draw().line(_round(x, z, 0.75 * r, None, 32), True).fill(_round(x, z, 0.3 * r)), SIDE[s], 1.5)})
        plan.add("MCH-face_eye." + s, B[eyes[s]].head_local.copy(), B[eyes[s]].parent.name, "MCH", free=True)
        plan.bones[-1].update(tail=p, holds=(eyes[s],))


def _add_bones(context, rig, plan):
    with util.editing(context, rig):
        E = rig.data.edit_bones
        for spec in plan.bones:
            eb = E.new(spec["name"])
            eb.head = spec["at"]
            eb.tail = spec["at"] + ((spec["tail"] - spec["at"]).normalized() * plan.unit if "tail" in spec else Vector((0, plan.unit, 0)))
            eb.align_roll((0.0, 0.0, 1.0))
            eb.use_deform = False
        for spec in plan.bones:
            if spec["parent"]:
                E[spec["name"]].parent = E[spec["parent"]]
            for n in spec.get("holds", ()):
                E[n].use_connect = False
                E[n].parent = E[spec["name"]]


def _dress(rig, plan):
    D = rig.data
    for spec in plan.bones:
        pb = rig.pose.bones[spec["name"]]
        bc = D.collections_all.get(spec["layer"]) or D.collections.new(spec["layer"])
        if spec["layer"] == "MCH":
            bc.is_visible = False
        bc.assign(pb.bone)
        pb.rotation_mode = "XYZ"
        if spec["track"]:
            pb.bone.hide_select = True
        if spec["free"] or spec["looks"] is None:
            continue
        pb.lock_rotation, pb.lock_rotation_w, pb.lock_scale = (not spec.get("turn"),) * 3, True, (True,) * 3
        lim = spec["limits"]
        if lim == {}:
            continue
        pb.lock_location = [i not in (lim or {}) for i in range(3)]
        if not lim:
            continue
        if 4 in lim:
            pb.lock_rotation[1] = False
            c = pb.constraints.new("LIMIT_ROTATION")
            c.name = "Face Tilt"
            c.owner_space = "LOCAL"
            c.use_transform_limit = c.use_limit_y = True
            c.min_y, c.max_y = lim[4]
        c = pb.constraints.new("LIMIT_LOCATION")
        c.name = "Face Limit"
        c.owner_space = "LOCAL"
        c.use_transform_limit = True
        for i, x in enumerate("xyz"):
            lo, hi = lim.get(i, (0.0, 0.0))
            setattr(c, "use_min_" + x, True)
            setattr(c, "use_max_" + x, True)
            setattr(c, "min_" + x, lo)
            setattr(c, "max_" + x, hi)


def _with_travel(plan, head):
    out, fixed = [], {s["name"]: s["parent"] for s in plan.bones if s["still"]}
    for spec in plan.bones:
        if spec["limits"] and not spec["track"] and not spec["still"]:
            out.append({"name": "MCH-travel-" + spec["name"], "at": spec["at"].copy(), "parent": spec["parent"], "layer": "MCH", "limits": None, "looks": None,
                        "track": False, "free": True, "still": False, "rides": None, "moves": spec["name"]})
            spec["parent"] = out[-1]["name"]
        if spec["rides"]:
            spec["parent"] = fixed.get(spec["rides"]) or "MCH-travel-" + spec["rides"]
        out.append(spec)
    if any("moves" in s for s in out):
        out.append({"name": TRAVEL_BONE, "at": next(s["at"] for s in out if "moves" in s).copy(), "parent": head, "layer": "MCH", "limits": None, "looks": None,
                    "track": False, "free": True, "still": False, "rides": None})
    plan.bones = out


def _travel(rig, plan):
    P = rig.pose.bones
    if TRAVEL_BONE not in P:
        return
    pb = P[TRAVEL_BONE]
    pb[TRAVEL] = 1.0
    pb.id_properties_ui(TRAVEL).update(min=0.5, max=3.0, soft_min=0.5, soft_max=3.0, default=1.0)
    for i in range(3):
        d = pb.driver_add("scale", i).driver
        d.type = "AVERAGE"
        v = d.variables.new()
        v.type = "SINGLE_PROP"
        v.targets[0].id = rig
        v.targets[0].data_path = 'pose.bones["%s"]["%s"]' % (TRAVEL_BONE, TRAVEL)
    for spec in plan.bones:
        if "moves" not in spec:
            continue
        for n, power in ((spec["name"], 1.0), (spec["moves"], -1.0)):
            c = P[n].constraints.new("COPY_SCALE")
            c.name = "Face Travel"
            c.target, c.subtarget = rig, TRAVEL_BONE
            c.owner_space = c.target_space = "LOCAL"
            c.power, c.use_offset = power, power < 0.0


def _steer(rig, plan):
    for spec in plan.bones:
        pb = rig.pose.bones[spec["name"]]
        for path, i, line, read in spec.get("drives", ()):
            d = pb.driver_add(path, i).driver
            d.type = "SCRIPTED"
            for key, (bone, what) in read.items():
                if re.search(r"\b%s\b" % key, line):
                    v = d.variables.new()
                    v.name, v.type = key, "TRANSFORMS"
                    t = v.targets[0]
                    t.id, t.bone_target, t.transform_type, t.transform_space, t.rotation_mode = rig, bone, what, "LOCAL_SPACE", "XYZ"
            d.expression = line


def _reaches(rig):
    out = {}
    for pb in rig.pose.bones:
        c = pb.constraints.get("Face Limit")
        if c is not None and c.type == "LIMIT_LOCATION":
            for i, x in enumerate("xyz"):
                out[pb.name, "location", i] = getattr(c, "min_" + x), getattr(c, "max_" + x)
        c = pb.constraints.get("Face Tilt")
        if c is not None and c.type == "LIMIT_ROTATION":
            out[pb.name, "rotation_euler", 1] = c.min_y, c.max_y
    return out


def _tops(rig):
    out = {}
    for shape, moves in json.loads(rig.data.get(KEY) or "{}") or ():
        for how, parts, _, b, _ in moves:
            if how == "any":
                n, axis, k = parts[0]
                out.setdefault((n, *_way(axis)), {})[tuple(shape), k > 0] = b / k
    return out


def moved(old, new):
    was, now, tops, ends, out = _reaches(old), _reaches(new), _tops(old), _tops(new), {}
    for k in was.keys() & now.keys():
        a, b = tops.get(k, {}), ends.get(k, {})
        pts = sorted({0.0: 0.0, **{x: y for x, y in zip(was[k], now[k]) if x and y}, **({s: b[n] for n, s in a.items()} if a.keys() == b.keys() else {})}.items())
        pts = [p for i, p in enumerate(pts) if not i or p[0] - pts[i - 1][0] > 1e-7]
        if len(pts) > 1 and any(abs(y - x) > 1e-7 for x, y in pts):
            out[k] = pts
    return out


def remap(v, pts):
    (a, x), (b, y) = next(((p, q) for p, q in zip(pts, pts[1:]) if v <= q[0]), pts[-2:])
    if v < pts[0][0] or v > pts[-1][0]:
        a, x, b, y = (0.0, 0.0, *(pts[0] if v < pts[0][0] else pts[-1]))
        return v * y / b if b else v
    return x + (v - a) * (y - x) / (b - a)


def _prop_driver(rig, fc, bone, key, expression):
    d = fc.driver
    d.type = "SCRIPTED"
    v = d.variables.new()
    v.name = "var"
    v.type = "SINGLE_PROP"
    v.targets[0].id = rig
    v.targets[0].data_path = 'pose.bones["%s"]["%s"]' % (bone, key)
    d.expression = expression


def _sight(meshes, faces, space, rig, name):
    B, pivot = rig.data.bones, np.array(rig.data.bones[name].head_local)
    family = {name} | {c.name for c in B[name].children_recursive}
    iris, rest = [], []
    for o in meshes:
        mine = {g.index for g in o.vertex_groups if g.name in family}
        on = np.array([any(g.group in mine and g.weight > 0.5 for g in v.groups) for v in o.data.vertices], dtype=bool) if mine else np.zeros(len(o.data.vertices), dtype=bool)
        if o not in faces and not on.any():
            continue
        m, sk = np.array(space @ o.matrix_world), o.data.shape_keys
        co = _co(sk.key_blocks[0].data if sk else o.data.vertices, len(o.data.vertices)) @ m[:3, :3].T + m[:3, 3]
        o.data.calc_loop_triangles()
        tris = np.empty(len(o.data.loop_triangles) * 3, dtype=np.int32)
        o.data.loop_triangles.foreach_get("vertices", tris)
        tris = tris.reshape(-1, 3)
        ball = on[tris].all(1)
        iris.append(co[tris[ball]])
        rest.append(co[tris[~ball]])
    iris, rest = (np.concatenate(p) if p else np.empty((0, 3, 3)) for p in (iris, rest))
    wide = 0.5 * np.abs(np.cross(iris[:, 1] - iris[:, 0], iris[:, 2] - iris[:, 0])[:, 1])
    iris, wide = iris[wide > 1e-10], wide[wide > 1e-10]
    if not len(iris):
        return None
    pts = np.concatenate([iris.mean(1)] + [0.4 * iris[:, i] + 0.2 * iris.sum(1) for i in range(3)])
    share = np.tile(wide, 4) / (4.0 * wide.sum())
    room = 1.5 * np.ptp(pts, 0).max()
    rest = rest[(np.abs(rest.mean(1) - 0.5 * (pts.min(0) + pts.max(0)))[:, [0, 2]] < room).all(1)]
    if not len(rest):
        return None
    tree = BVHTree.FromPolygons(rest.reshape(-1, 3).tolist(), np.arange(len(rest) * 3).reshape(-1, 3).tolist())
    front, ahead = min(float(rest[:, :, 1].min()), float(pts[:, 1].min())) - room, Vector((0.0, 1.0, 0.0))

    def seen(yaw, pitch):
        turn = np.array(Matrix.Rotation(yaw, 3, "Z") @ Matrix.Rotation(-pitch, 3, "X"))
        return sum(s for (x, y, z), s in zip(((pts - pivot) @ turn.T + pivot).tolist(), share.tolist())
                   if tree.ray_cast(Vector((x, front, z)), ahead, y - front - 1e-5)[0] is None)

    return seen if seen(0.0, 0.0) > 0.05 else None


def _eye_turns(meshes, faces, space, rig, eyes, turn):
    looks = [f for f in (_sight(meshes, faces, space, rig, n) for n in eyes.values()) if f is not None]

    def far(most, *ways):
        best = most
        for f in looks:
            for x, z in ways:
                top = last = f(0.0, 0.0)
                for k in range(1, math.ceil(best) + 1):
                    now = f(math.radians(x * k), math.radians(z * k))
                    top = max(top, now)
                    if now < SEEN * top:
                        best = min(best, k - 1 + max(last - SEEN * top, 0.0) / max(last - now, 1e-9))
                        break
                    last = now
        return max(best, min(LEAST_TURN, most))

    yaw, down, up = far(turn[0], (1, 0), (-1, 0)), far(turn[1], (0, -1)), far(turn[1], (0, 1))
    part = 1.0
    while part > 0.55 and any(f(math.radians(part * x), math.radians(part * z)) < CORNER * f(0.0, 0.0) for f in looks for x in (-yaw, yaw) for z in (-down, up)):
        part -= 0.1
    return tuple(math.radians(part * a) for a in (yaw, down, up))


def _stop_eyes(rig, eyes, turns, start):
    P, B, (yaw, down, up) = rig.pose.bones, rig.data.bones, turns
    for n in (EYES_CTRL, *("face_eye." + s for s in eyes)):
        away = [abs(B[n].head_local.y - B["MCH-face_eye." + s].head_local.y) for s in eyes if n in (EYES_CTRL, "face_eye." + s)]
        far = sum(away) / len(away)
        c = P[n].constraints.new("LIMIT_LOCATION")
        c.name = RANGE
        c.owner_space = "LOCAL"
        c.use_transform_limit = c.use_min_x = c.use_max_x = c.use_min_z = c.use_max_z = True
        c.min_x, c.max_x, c.min_z, c.max_z = -far * math.tan(yaw), far * math.tan(yaw), -far * math.tan(down), far * math.tan(up)
        if n == EYES_CTRL:
            _prop_driver(rig, c.driver_add("influence"), EYES_CTRL, PARENT, "var == %d" % start)


def eye_range(rig, name):
    pb = rig.pose.bones.get(name)
    c = pb.constraints.get(RANGE) if pb is not None else None
    if c is None or name == EYES_CTRL and pb[PARENT] != pb.id_properties_ui(PARENT).as_dict()["default"]:
        return {}
    return {0: (c.min_x, c.max_x), 2: (c.min_z, c.max_z)}


def settle_eyes(rig):
    for pb in rig.pose.bones:
        for i, (lo, hi) in eye_range(rig, pb.name).items():
            pb.location[i] = min(max(pb.location[i], lo), hi)


def _aim(rig, body, eyes, turns):
    P = rig.pose.bones
    ctrl = P[EYES_CTRL]
    head = body.bones[HEAD]
    yaw, down, up = turns
    chest = next((body.bones[c] for c in CHEST if body.bones.get(c) in P), None)
    spots = [(n, b) for n, b in (("root", "root"), ("torso", offsets.last(rig, "torso")), ("chest", chest), ("head", head)) if b in P]
    start = next(i for i, (n, _) in enumerate(spots) if n == "head")
    ctrl[PARENT] = start
    ctrl.id_properties_ui(PARENT).update(min=0, max=len(spots) - 1, soft_min=0, soft_max=len(spots) - 1, default=start,
                                         description="Switch parent of " + EYES_CTRL, items=[("P%d" % i, n, "") for i, (n, _) in enumerate(spots)])
    ctrl[FOLLOW] = 1.0
    ctrl.id_properties_ui(FOLLOW).update(min=0.0, max=1.0, soft_min=0.0, soft_max=1.0, default=1.0)
    c = P["MCH-" + EYES_CTRL].constraints.new("ARMATURE")
    c.name = "SWITCH_PARENT"
    for i, (_, b) in enumerate(spots):
        t = c.targets.new()
        t.target, t.subtarget = rig, b
        _prop_driver(rig, t.driver_add("weight"), EYES_CTRL, PARENT, "var == %d" % i)
    for s in eyes:
        pb = P["MCH-face_eye." + s]
        c = pb.constraints.new("DAMPED_TRACK")
        c.name = "Eye Target"
        c.target, c.subtarget, c.track_axis = rig, "face_eye." + s, "TRACK_Y"
        _prop_driver(rig, c.driver_add("influence"), EYES_CTRL, FOLLOW, "var")
        c = pb.constraints.new("LIMIT_ROTATION")
        c.name = "Eye Limit"
        c.owner_space = "LOCAL"
        c.use_limit_x = c.use_limit_y = c.use_limit_z = True
        c.min_x, c.max_x, c.min_y, c.max_y, c.min_z, c.max_z = -down, up, 0.0, 0.0, -yaw, yaw
    _stop_eyes(rig, eyes, turns, start)


def _layout(rig, arm, body, rd, meshes, space):
    head = body.bones.get(HEAD)
    if head not in rig.data.bones:
        return None, {}
    middle = rig.data.bones[head].head_local.x
    near = _centred(space, middle)
    found = _measure(meshes, near, rd)
    eyes = {s: n for s, n in _eye_bones(arm, body, rd, meshes).items() if n in rig.data.bones and _rolls(meshes, space, rig.data.bones[n])}
    if not found and not eyes:
        return None, {}
    B = rig.data.bones
    mouth = _spot(found, lambda x: x[0] == "mouth" and x[1] == "")
    lids = _spot(found, lambda x: x[0] == "eye")
    balls = sum((B[n].head_local for n in eyes.values()), Vector()) / len(eyes) if eyes else None
    eye = lids or balls or B[head].head_local + Vector((0.0, 0.0, 0.08))
    tall = abs(eye.z - B[head].head_local.z)
    leans = any(np.any(_settled(sk, rd, len(o.data.vertices))) for o, sk in _keyed(_faces(meshes, rd)))
    plain = _measure(meshes, near, rd, False) if leans else found
    lips = _spot(plain, lambda x: x[0] == "mouth" and x[1] == "")
    size = eye.z - lips.z if lips is not None else 0.0
    if not 0.2 * tall < size:
        size = max(0.7 * tall, 0.02)
    for p in (mouth, lips):
        if p is not None and abs(p.x) < 0.1 * size:
            p.x = 0.0
    plan = _Plan(0.12 * size)
    if leans:
        first = _Plan(0.12 * size)
        _on_face(first, plain, lips, size, head, _Skin(_faces(meshes, rd), near, 0.015 * size), rd, eye.z)
        plan.grow = first.grow
    own = _own_bones(rig, head, rd, meshes, near, found, eyes)
    _on_face(plan, found, mouth, size, head, _Skin(_faces(meshes, rd), near, 0.015 * size, rd=rd), rd, eye.z, own,
             _bare(meshes, near, rd, {b["bone"] for b in own if b["area"] == "brow"}) if own else None)
    plan.size, plan.eye_z = size, eye.z
    for spec in plan.bones:
        spec["at"] = spec["at"] + Vector((middle, 0.0, 0.0))
    if eyes:
        _eyes(plan, rig, eyes, size, _before(meshes, space, [B[n].head_local for n in eyes.values()], size, middle), _irises(meshes, space, rig, eyes, size, middle), middle, rd.EYE_AWAY)
    return plan, eyes


def build(context, rig, arm, body, rd, meshes, wc, space, look=None):
    rig.data[KEY] = "{}"
    plan, eyes = _layout(rig, arm, body, rd, meshes, space)
    head = rig.data.bones.get(body.bones.get(HEAD, ""))
    rig.data[MID] = head.head_local.x if head is not None else 0.0
    if head is not None and (plan is None or not plan.moves):
        tops = [b.head_local.z for b in rig.data.bones if rd.eye_side(b.name)]
        _plates(rig, meshes, space, rd, max(0.7 * abs(sum(tops) / len(tops) - head.head_local.z), 0.02) if tops else 0.05, wc)
    if plan is None or not plan.bones:
        return
    _with_travel(plan, body.bones[HEAD])
    twice = [b["name"] for b in plan.bones if b["name"] in rig.data.bones]
    if twice:
        raise RuntimeError("The model has bones named like face controls: %s" % ", ".join(twice[:4]))
    _add_bones(context, rig, plan)
    _dress(rig, plan)
    _travel(rig, plan)
    _steer(rig, plan)
    if eyes:
        _aim(rig, body, eyes, _eye_turns(meshes, _faces(meshes, rd), space, rig, eyes, rd.EYE_TURN))
    rig.data[KEY] = json.dumps([[list(shape), moves] for shape, moves in plan.moves.items()])
    face_looks.store(rig, plan, body.bones[HEAD])
    face_looks.apply(rig, look or face_looks.DEFAULT, wc)


def _skinned(col, rig):
    return [o for o in col.all_objects if o.type == "MESH" and not bodies.is_hull(o)
            and any(m.type == "ARMATURE" and m.object == rig for m in o.modifiers)]


def _path(name):
    return 'key_blocks["%s"].value' % bpy.utils.escape_identifier(name)


def _animated(sk):
    ad = sk.animation_data
    if ad is None or ad.action is None or ad.action_slot is None:
        return set()
    return {fc.data_path for layer in ad.action.layers for strip in layer.strips
            for bag in [strip.channelbag(ad.action_slot)] if bag is not None for fc in bag.fcurves}


def _ours(sk):
    ad = sk.animation_data
    return [fc for fc in (ad.drivers if ad else ()) if any(v.name.startswith(VAR) for v in fc.driver.variables)]


def astray(objects, rigs):
    return any(t.id not in rigs for _, sk in _keyed(objects) for fc in _ours(sk) for v in fc.driver.variables for t in v.targets)


def _drop_drivers(sk):
    for fc in _ours(sk):
        sk.animation_data.drivers.remove(fc)


def _way(axis):
    return ("location", axis) if axis < 3 else ("rotation_euler", axis - 3)


def _start(rig, moves, value):
    how, parts, a, b, _ = moves[0]
    P = rig.pose.bones
    n, axis, k = parts[0]
    if how == "fan":
        (_, i, p), (_, j, q), (_, _, r), (_, _, s) = parts
        v, flat = a + (b - a) * value, p * s - q * r
        if abs(flat) < 1e-6 * (abs(p) + abs(q)) * (abs(r) + abs(s)):
            P[n].location[i] += v * p / (p * p + q * q)
            P[n].location[j] += v * q / (p * p + q * q)
            return
        P[n].location[i] += v * (s - q) / flat
        P[n].location[j] += v * (p - r) / flat
        return
    prop, i = _way(axis)
    spot = getattr(P[n], prop)
    if abs(spot[i]) < 1e-9:
        spot[i] = (a + (b - a) * value) / k


def _drive(rig, sk, name, moves):
    fc = sk.key_blocks[name].driver_add("value")
    d = fc.driver
    d.type = "SCRIPTED"
    known = {}

    def part(bone, axis, k):
        if (bone, axis) not in known:
            v = d.variables.new()
            v.name = VAR + str(len(known))
            v.type = "SINGLE_PROP"
            v.targets[0].id = rig
            v.targets[0].data_path = 'pose.bones["%s"].%s[%d]' % (bpy.utils.escape_identifier(bone), *_way(axis))
            known[bone, axis] = v.name
        return "%s*%.5g" % (known[bone, axis], k)

    def pull(how, parts, scale):
        p = [part(n, axis, k * scale) for n, axis, k in parts]
        return "min(%s+%s,%s+%s)" % tuple(p) if how == "fan" else p[0]

    terms = []
    for how, parts, a, b, c in moves:
        up = pull(how, parts, 1.0 / (b - a)) + ("-%.5g" % (a / (b - a)) if a else "")
        terms.append("max(%s,0)" % up if c is None else "max(min(%s,%.5g-%s),0)" % (up, c / (c - b), pull(how, parts, 1.0 / (c - b))))
    d.expression = "min(%s,1)" % "+".join(terms)


def _spills(o, kb, space, shape):
    if shape[0] not in ("eye", "brow") or not shape[1]:
        return False
    n = len(o.data.vertices)
    m = np.array(space @ o.matrix_world)
    rest = _co(kb.relative_key.data, n)
    x = (rest @ m[0, :3] + m[0, 3]) * (1.0 if shape[1] == "L" else -1.0)
    far = np.linalg.norm(_co(kb.data, n) - rest, axis=1)
    return bool((x < -0.004).any() and far[x < -0.004].max() > max(0.3 * far.max(), 1e-6))


def _divide(o, sk, kb, space, whole=(), sides="LR"):
    ours = _halves(sk)
    got = {s: n for n, (of, s) in ours.items() if of == kb.name and n in sk.key_blocks}
    if len(got) == len(sides):
        return got
    n = len(o.data.vertices)
    m = np.array(space @ o.matrix_world)
    rest, moved = _co(kb.relative_key.data, n), _co(kb.data, n)
    x = rest @ m[0, :3] + m[0, 3]
    far = np.linalg.norm(moved - rest, axis=1)
    on = np.abs(x[far > 0.3 * float(far.max())]) if n and far.max() > 0 else np.zeros(1)
    soft = max(0.25 * float(on.max()), 0.003) if kb.name in whole else 0.003
    w = np.clip((x + soft) / (2 * soft), 0.0, 1.0)
    w = (w * w * (3 - 2 * w))[:, None]
    for s, k in (("L", w), ("R", 1.0 - w)):
        if s not in sides:
            continue
        new = o.shape_key_add(name="%s.%s" % (kb.name, s), from_mix=False)
        new.relative_key = kb.relative_key
        new.data.foreach_set("co", (rest + (moved - rest) * k).astype(np.float32).ravel())
        got[s] = new.name
        ours[new.name] = (kb.name, s)
    sk[SPLIT] = json.dumps(ours)
    return got


def disconnect(objects):
    for o, sk in _keyed(objects):
        _drop_drivers(sk)
        for n in _halves(sk):
            if n in sk.key_blocks:
                o.shape_key_remove(sk.key_blocks[n])
        if SPLIT in sk.keys():
            del sk[SPLIT]
        if KEY_WAS not in sk.keys():
            continue
        for n, v in json.loads(sk[KEY_WAS]).items():
            if n in sk.key_blocks:
                sk.key_blocks[n].value = v
        del sk[KEY_WAS]


def connect(col, rig, rd):
    objects = _skinned(col, rig)
    table = {tuple(s): m for s, m in json.loads(rig.data.get(KEY) or "{}") or ()}
    if not table:
        disconnect(objects)
        return 0
    space = _centred(rig.matrix_world.inverted(), rig.data.get(MID, 0.0))
    count = 0
    faces = _faces(objects, rd)
    disconnect([o for o in objects if o not in faces])
    for o, sk in _keyed(faces):
        _drop_drivers(sk)
        was = json.loads(sk[KEY_WAS]) if KEY_WAS in sk.keys() else {}
        first = []
        taken = _animated(sk) | {fc.data_path for fc in (sk.animation_data.drivers if sk.animation_data else ())}
        names = _shapes(o, sk, rd, space)
        for name, shape in names.items():
            if _path(name) in taken:
                continue
            if _divides(shape, names, rd):
                sides = {s: table.get((shape[0], s, shape[2])) for s in "LR"}
                if not any(sides.values()):
                    continue
                if all(sides.values()):
                    todo = [(n, sides[s]) for s, n in _divide(o, sk, sk.key_blocks[name], space, (name,) if shape[0] == "mouth" else ()).items()]
                else:
                    todo = [(name, sides["L"] or sides["R"])]
            elif shape in table and _spills(o, sk.key_blocks[name], space, shape):
                todo = [(n, table[shape]) for n in _divide(o, sk, sk.key_blocks[name], space, (), shape[1]).values()]
            elif shape in table:
                todo = [(name, table[shape])]
            else:
                continue
            kb = sk.key_blocks[name]
            if name not in was:
                was[name] = kb.value
                if kb.value > 1e-4:
                    first += [(min(kb.value, 1.0), moves) for _, moves in todo]
            if todo[0][0] != name:
                kb.value = 0.0
            for n, moves in todo:
                _drive(rig, sk, n, moves)
                count += 1
        for value, moves in sorted(first, key=lambda x: -x[0]):
            _start(rig, moves, value)
        sk[KEY_WAS] = json.dumps(was)
    return count
