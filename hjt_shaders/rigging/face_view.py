import json
import math
import time

import blf
import bpy
import gpu
import numpy as np
from bpy.app.handlers import persistent
from bpy.utils import previews
from gpu_extras.batch import batch_for_shader
from mathutils import Matrix, Vector
from mathutils.geometry import tessellate_polygon

from . import bodies
from . import body
from . import face
from . import face_looks

PANEL, PREVIEW = "hjt_rig_face_view", "hjt_rig_face_preview"
BACK, SHADE, SKIN = (0.118, 0.122, 0.137), 0.84, (0.72, 0.62, 0.57)
HALF, DROP = 1.65, 0.32
BOARD_TALL, BOARD_MID = 250.0, 53.0
GREY, FAINT, LABEL, WHITE = (0.60, 0.62, 0.67), (0.36, 0.38, 0.42), (0.70, 0.72, 0.77), (0.93, 0.93, 0.95)
CREASE = ((14, 76), (20, 77.8), (27, 79.6), (34, 81.6), (40.5, 82.8), (46, 82.4), (52, 81.4), (63, 78))
FINER, FAINTEST, EDGE = 0.25, 1e-6, 8
LEAST_GAP, SHARE = 0.1, 6.0
SIDES = {"L": "Left", "R": "Right"}
AREAS = {"eye": "Eye", "brow": "Brow", "mouth": "Mouth", "teeth": "Teeth", "vowel": "Vowel"}

_state = {"icons": None, "handle": None, "keys": [], "views": {}, "shader": None, "pieces": {}, "tris": {}, "skins": {}, "costs": {}, "grab": False, "box": None, "waits": False, "stop": False}


def _flat(points):
    return np.asarray(points, dtype=np.float32)


def _game(rig):
    col = bpy.data.collections.get(rig.get(body.KEY_OF, ""))
    return bodies.rig_data(col.get("gs_game")) if col is not None else None


def _skins(rig):
    now, had = time.perf_counter(), _state["skins"].get(rig.name)
    if had is None or now - had[0] > 1.0:
        had = _state["skins"][rig.name] = now, [o.name for o in bpy.data.objects if o.type == "MESH" and any(m.type == "ARMATURE" and m.object == rig for m in o.modifiers)
                                                and not bodies.is_hull(o)]
    return [o for o in map(bpy.data.objects.get, had[1]) if o is not None]


def _picture(mat, words):
    if mat is None or mat.node_tree is None:
        return None
    got = []
    for n in mat.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image is not None and n.image.colorspace_settings.name == "sRGB":
            to = [l.to_socket.name.lower() for s in n.outputs for l in s.links]
            got.append((next((i for i, w in enumerate(words) if any(w in t for t in to)), len(words)), len(got), n.image.name))
    return min(got)[2] if got else None


def _seen(o):
    me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    return me if me is not None and (len(me.vertices), len(me.loops)) != (len(o.data.vertices), len(o.data.loops)) else o.data


def _eye_verts(o, me, names):
    mine = {g.index for g in o.vertex_groups if g.name in names}
    if not mine:
        return None
    on = np.zeros(len(me.vertices), dtype=bool)
    for v in me.vertices:
        on[v.index] = any(g.group in mine and g.weight > 0.5 for g in v.groups)
    return on if on.any() else None


def _pieces(rig, rd, d):
    objects = _skins(rig)
    shown = {o.name: _seen(o) for o in objects}
    key = tuple((o.name, len(shown[o.name].vertices), len(shown[o.name].loops), tuple(m.name if m else "" for m in o.data.materials)) for o in objects)
    had = _state["pieces"].get(rig.name)
    if had is not None and had[0] == key:
        return had[1]
    out, size, space = [], d["size"], rig.matrix_world.inverted()
    keyed = face._faces(objects, rd)
    balls = {c.name for b in rig.data.bones if rd.eye_side(b.name) for c in (b, *b.children_recursive)}
    for o in objects:
        me = shown[o.name]
        eyes = None if o in keyed else _eye_verts(o, me, balls)
        if o not in keyed and eyes is None or not me.uv_layers:
            continue
        n, same = len(me.vertices), me == o.data
        rest = face._co(me.shape_keys.key_blocks[0].data if same and me.shape_keys else me.vertices, n)
        m = np.array((space if same else _head(rig, d) @ space) @ o.matrix_world)
        rest = rest @ m[:3, :3].T + m[:3, 3]
        good = (rest[:, 2] > d["eye"] - 2.6 * size) & (np.abs(rest[:, 0] - rig.data.get(face.MID, 0.0)) < 2.4 * size)
        if eyes is not None:
            good &= eyes
        me.calc_loop_triangles()
        count = len(me.loop_triangles)
        loops, verts, slots = np.empty(count * 3, np.int32), np.empty(count * 3, np.int32), np.empty(count, np.int32)
        me.loop_triangles.foreach_get("loops", loops)
        me.loop_triangles.foreach_get("vertices", verts)
        me.loop_triangles.foreach_get("material_index", slots)
        uv = np.empty(len(me.loops) * 2, np.float32)
        me.uv_layers[0].data.foreach_get("uv", uv)
        uv, keep = uv.reshape(-1, 2), good[verts].reshape(-1, 3).all(1)
        for i in np.unique(slots[keep]):
            w = np.repeat(keep & (slots == i), 3)
            mat = o.material_slots[i].material if i < len(o.material_slots) else None
            out.append({"object": o.name, "verts": verts[w], "uv": np.ascontiguousarray(uv[loops[w]]), "count": n,
                        "image": _picture(mat, rd.FACE_PICTURE), "cull": bool(mat and mat.use_backface_culling)})
    if len(_state["pieces"]) > 32:
        _state["pieces"].clear()
    _state["pieces"][rig.name] = key, out
    return out


def _shader():
    if _state["shader"] is None:
        info = gpu.types.GPUShaderCreateInfo()
        link = gpu.types.GPUStageInterfaceInfo("hjt_face_view")
        link.smooth("VEC2", "at")
        info.push_constant("MAT4", "view")
        info.push_constant("VEC4", "tint")
        info.push_constant("FLOAT", "plain")
        info.push_constant("FLOAT", "packed_alpha")
        info.sampler(0, "FLOAT_2D", "picture")
        info.vertex_in(0, "VEC3", "pos")
        info.vertex_in(1, "VEC2", "uv")
        info.vertex_out(link)
        info.fragment_out(0, "VEC4", "color")
        info.vertex_source("void main() { at = uv; gl_Position = view * vec4(pos, 1.0); }")
        info.fragment_source("""
void main()
{
  vec4 c = texture(picture, fract(at));
  vec3 rgb = (packed_alpha < 0.5 && c.a > 0.004) ? c.rgb / c.a : c.rgb;
  rgb = mix(1.055 * pow(clamp(rgb, 0.0, 1.0), vec3(1.0 / 2.4)) - 0.055, rgb * 12.92, vec3(lessThan(rgb, vec3(0.0031308))));
  color = vec4(mix(rgb, vec3(1.0), plain) * tint.rgb, 1.0);
}
""")
        _state["shader"] = gpu.shader.create_from_info(info)
    return _state["shader"]


def _triangles(rig, name, look, view):
    key = rig.data.session_uid, name, look, len(view["v"])
    if key not in _state["tris"]:
        if len(_state["tris"]) > 600:
            _state["tris"].clear()
        out = []
        for f in view["f"]:
            if len(f) == 3:
                out.append(tuple(f))
            elif len(f) > 3:
                out += [tuple(f[i] for i in t) for t in tessellate_polygon([[Vector((view["v"][i][0], view["v"][i][1], 0.0)) for i in f]])]
        _state["tris"][key] = np.array(out, dtype=np.int32).reshape(-1, 3)
    return _state["tris"][key]


def _head(rig, d):
    pb = rig.pose.bones.get(d["head"])
    return pb.bone.matrix_local @ pb.matrix.inverted() if pb is not None else Matrix()


class _Paper:
    def __init__(self, n):
        self.n, self.lines, self.fills, self.marks, self.words = n, {}, [], {}, []

    def line(self, pts, edges, color, wide):
        self.lines.setdefault((tuple(color), wide), []).append(pts[np.asarray(edges, dtype=np.int32).ravel()])

    def path(self, pts, color, wide, closed=False):
        p = _flat(pts)
        self.line(p, [(i, i + 1) for i in range(len(p) - 1)] + ([(len(p) - 1, 0)] if closed else []), color, wide)

    def fill(self, pts, tris, color):
        if len(tris):
            self.fills.append((pts[tris.ravel()], color))

    def knob(self, x, y, r, color):
        a = np.linspace(0.0, 2.0 * math.pi, 21)[:-1]
        p = np.stack([x + r * np.cos(a), y + r * np.sin(a)], 1).astype(np.float32)
        self.fill(p, np.array([(0, i, i + 1) for i in range(1, 19)], dtype=np.int32), color)

    def text(self, text, x, y, size, color, left=False):
        self.words.append((text, x, y, size, color, left))

    def show(self, scale):
        pad = lambda p: np.concatenate([p, np.zeros((len(p), 1), np.float32)], 1)
        sh = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
        gpu.state.blend_set("ALPHA")
        flat = gpu.shader.from_builtin("UNIFORM_COLOR")
        for p, color in self.fills:
            flat.bind()
            flat.uniform_float("color", (*color, 1.0))
            batch_for_shader(flat, "TRIS", {"pos": pad(p)}).draw(flat)
        for (color, wide), parts in self.lines.items():
            sh.bind()
            sh.uniform_float("viewportSize", (self.n, self.n))
            sh.uniform_float("lineWidth", wide * scale)
            sh.uniform_float("color", (*color, 1.0))
            batch_for_shader(sh, "LINES", {"pos": pad(np.concatenate(parts))}).draw(sh)
        for text, x, y, size, color, left in self.words:
            blf.size(0, size)
            blf.color(0, *color, 1.0)
            w, h = blf.dimensions(0, text)
            blf.position(0, x if left else x - 0.5 * w, y - 0.5 * h, 0.0)
            blf.draw(0, text)
        gpu.state.blend_set("NONE")


class _Canvas:
    def __init__(self, n):
        self.n = self.width = self.height = n
        self.color = gpu.types.GPUTexture((n, n), format="RGBA8")
        self.depth = gpu.types.GPUTexture((n, n), format="DEPTH_COMPONENT32F")
        self.fb = gpu.types.GPUFrameBuffer(depth_slot=self.depth, color_slots=self.color)


def _textures(pieces):
    out = {}
    for p in pieces:
        image = bpy.data.images.get(p["image"] or "")
        if image is not None and image.name not in out:
            try:
                out[image.name] = gpu.texture.from_image(image), 1.0 if image.alpha_mode in {"CHANNEL_PACKED", "NONE"} else 0.0
            except (RuntimeError, ReferenceError):
                pass
    out[None] = gpu.types.GPUTexture((1, 1), format="RGBA8"), 0.0
    return out


def _face_picture(rig, d, pieces, frame, turn, pictures):
    dg = bpy.context.evaluated_depsgraph_get()
    vl, near, seen = bpy.context.view_layer, 12.0 * d["size"], {}
    (cx, cz), half = frame
    y0 = rig.pose.bones[d["head"]].bone.head_local.y
    view = Matrix(((1 / half, 0, 0, -cx / half), (0, 0, 1 / half, -cz / half), (0, 1 / near, 0, -y0 / near), (0, 0, 0, 1)))
    sh, drawn = _shader(), 0
    base = turn @ rig.matrix_world.inverted()
    gpu.state.depth_test_set("LESS_EQUAL")
    gpu.state.depth_mask_set(True)
    for p in pieces:
        o = bpy.data.objects.get(p["object"])
        if o is None or o.name not in vl.objects or not o.visible_get():
            continue
        if o.name not in seen:
            e = o.evaluated_get(dg)
            me = e.data
            m = np.array(base @ e.matrix_world)
            seen[o.name] = (face._co(me.vertices, len(me.vertices)) @ m[:3, :3].T + m[:3, 3]).astype(np.float32) if len(me.vertices) == p["count"] else None
        if seen[o.name] is None:
            continue
        name = p["image"] if p["image"] in pictures else None
        tex, packed = pictures[name]
        sh.bind()
        sh.uniform_sampler("picture", tex)
        sh.uniform_float("view", view)
        sh.uniform_float("plain", 0.0 if name else 1.0)
        sh.uniform_float("packed_alpha", packed)
        sh.uniform_float("tint", (SHADE, SHADE, SHADE, 1.0) if name else (*SKIN, 1.0))
        gpu.state.face_culling_set("BACK" if p["cull"] else "NONE")
        batch_for_shader(sh, "TRIS", {"pos": seen[o.name][p["verts"]], "uv": p["uv"]}).draw(sh)
        drawn += 1
    gpu.state.face_culling_set("NONE")
    gpu.state.depth_mask_set(False)
    gpu.state.depth_test_set("NONE")
    return drawn


def _frame(rig, d):
    return (rig.data.get(face.MID, 0.0), d["eye"] - DROP * d["size"]), HALF * d["size"]


def _controls(paper, rig, d, look, frame, turn):
    (cx, cz), half = frame
    n = paper.n
    for name, views in d["bones"].items():
        v, pb = views.get(look), rig.pose.bones.get(name)
        if v is None or pb is None or not v["v"]:
            continue
        m = np.array(turn @ pb.matrix)
        co = _flat(v["v"])[:, (0, 2, 1)] @ m[:3, :3].T.astype(np.float32) + m[:3, 3].astype(np.float32)
        p = np.stack([(co[:, 0] - cx) / half, (co[:, 2] - cz) / half], 1) * (0.5 * n) + 0.5 * n
        held = pb.select
        color, tris = face_looks.SELECT if held else v["c"], _triangles(rig, name, look, v)
        paper.fill(p, tris, color)
        if v["e"]:
            paper.line(p, v["e"], color, v["w"])
        if not pb.bone.hide_select:
            paper.marks[name] = p / n, np.asarray(v["e"], dtype=np.int32).reshape(-1, 2), tris, None


def _eye_room(rig, name):
    s = name[-1] if name[-2:] in (".L", ".R") else "L" if "MCH-face_eye.L" in rig.pose.bones else "R"
    a, b = rig.pose.bones.get("MCH-face_eye." + s), rig.pose.bones.get("face_eye." + s)
    c = a.constraints.get("Eye Limit") if a is not None else None
    if b is None or c is None:
        return (-0.1, 0.1), (-0.1, 0.1)
    far = abs(b.bone.head_local.y - a.bone.head_local.y)
    return tuple(tuple(far * math.tan(min(max(v, -1.2), 1.2)) for v in p) for p in ((c.min_z, c.max_z), (c.min_x, c.max_x)))


def _spread(v, lo, hi):
    return min(max(v / hi if v > 0 and hi > FAINTEST else v / -lo if v < 0 and lo < -FAINTEST else 0.0, -1.0), 1.0)


def _board(paper, rig, d):
    P, k = rig.pose.bones, paper.n / BOARD_TALL
    X, Z = (lambda x: 0.5 * paper.n + x * k), (lambda z: 0.5 * paper.n + (z - BOARD_MID) * k)
    put = lambda pts: [(X(x), Z(z)) for x, z in pts]
    line = face_looks.HEAD_LINE
    paper.path(put(face_looks.closed_curve([p for p in line] + [(-x, z) for x, z in line[-2:0:-1]], 4)), GREY, 2.0, True)
    small = max(3.7 * k, 9.0 * paper.scale)
    for s in (1, -1):
        paper.path(put([(s * x, z) for x, z in face_looks.EAR]), GREY, 2.0)
        paper.path(put([(s * x, z) for x, z in CREASE]), FAINT, 1.5)
    paper.path(put([(-7, -13.2), (7, -13.2)]), FAINT, 1.5)
    groups = {e["group"] for e in d["board"]}
    for group, text, x, z in (("brow", "BROWS", 0, 121), ("eye", "EYES", 0, 64), ("mouth", "MOUTH", 0, -20.5)):
        if group in groups:
            paper.text(text, X(x), Z(z), small, LABEL)
    said = [e for e in d["board"] if e["group"] == "vowel"]
    for group, text, x, w in (("vowel", "VOWELS", 0, 34), ("teeth", "TEETH", -58, 16), ("tongue", "TONGUE", 58, 16)):
        if group in groups:
            paper.path(put(face_looks.square(x, -52, w, 13)), GREY, 1.4, True)
            paper.text(text, X(x), Z(-35.4), small, LABEL)
    for e in said:
        paper.text(e["label"], X(e["b"][0]), Z(-43.0), small, WHITE)
    yellow = face_looks.YELLOW
    for e in d["board"]:
        pb = P.get(e["bone"])
        if pb is None:
            continue
        held = pb.select
        if e["kind"] == "rail":
            a, b = np.array(e["a"], float), np.array(e["b"], float)
            t = min(max(pb.location[e["axis"]] / e["reach"], 0.0), 1.0)
            way = (b - a) / max(np.linalg.norm(b - a), 1e-6)
            side, at = np.array((-way[1], way[0])) * 1.3, a + t * (b - a)
            paper.path(put([a, b]), yellow, 1.5)
            paper.path(put([b - side, b + side]), yellow, 1.5)
            size, area = 1.6 * k, _flat(put([a, b]))
        else:
            (x, z), (r, rz) = e["at"], e["half"]
            room = e["lim"] if e["kind"] == "box" else _eye_room(rig, e["bone"])
            u, w = (_spread(pb.location[i], *room[j]) for j, i in enumerate((0, 2)))
            box = put(face_looks.square(x, z, r, rz))
            paper.path(box, GREY, 1.6, True)
            size, area, at = 1.9 * k, _flat(box), np.array((x + u * r, z + w * rz))
        px, pz = X(at[0]), Z(at[1])
        paper.knob(px, pz, max(size, 2.6 * paper.scale) * (1.25 if held else 1.0), face_looks.SELECT if held else yellow)
        paper.marks[e["bone"]] = area / paper.n, None, None, (px / paper.n, pz / paper.n, e)


def _title(name):
    if name in ("face_eyes",):
        return "Both eyes"
    parts = name[len(face_looks.FINE):] if name.startswith(face_looks.FINE) else name[5:]
    side = SIDES.get(parts[-1], "") if parts[-2:] in (".L", ".R") else ""
    text = parts[:-2] if side else parts
    area, _, word = text.partition("_")
    text = (AREAS.get(area, area.capitalize()) + " " + word.replace("_", " ")).strip()
    return ("%s: %s" % (text, side)) if side else text


def render(rig, size, scale=2.0, ui=1.0, canvas=None):
    d, rd = face_looks.data(rig), _game(rig)
    look, n = face_looks.current(rig), max(int(size * scale), 16)
    paper = _Paper(n)
    paper.scale = scale * ui
    off, drawn = canvas if canvas is not None and canvas.n == n else _Canvas(n), 0
    pieces = _pieces(rig, rd, d) if rd is not None and look != face_looks.BOARD else []
    pictures = _textures(pieces)
    with off.fb.bind():
        off.fb.viewport_set(0, 0, n, n)
        off.fb.clear(color=(*BACK, 1.0), depth=1.0)
        with gpu.matrix.push_pop(), gpu.matrix.push_pop_projection():
            gpu.matrix.load_matrix(Matrix())
            if look == face_looks.BOARD:
                drawn = 1
                _board(paper, rig, d)
            else:
                frame, turn = _frame(rig, d), _head(rig, d)
                gpu.matrix.load_projection_matrix(Matrix())
                drawn = _face_picture(rig, d, pieces, frame, turn, pictures)
                if drawn:
                    _controls(paper, rig, d, look, frame, turn)
            if not drawn:
                paper.text("Show the model to see its face here", 0.5 * n, 0.5 * n, 11.0 * paper.scale, LABEL)
            held = [k for k in paper.marks if rig.pose.bones[k].select]
            if held:
                paper.text(_title(held[0]) if len(held) == 1 else "%d controls" % len(held), 8.0 * paper.scale, 12.0 * paper.scale, 11.0 * paper.scale, WHITE, True)
            gpu.matrix.load_projection_matrix(Matrix(((2 / n, 0, 0, -1), (0, 2 / n, 0, -1), (0, 0, -1, 0), (0, 0, 0, 1))))
            paper.show(paper.scale)
    return off, paper.marks


def _spot(region):
    fb, vp, want = gpu.state.active_framebuffer_get(), gpu.state.viewport_get(), np.array(BACK) * 255.0

    def run(x, y, w, h):
        px = np.array(fb.read_color(vp[0] + x, vp[1] + y, w, h, 4, 0, "UBYTE"), dtype=np.uint8).reshape(-1, 4)
        on = np.concatenate([[False], (np.abs(px[:, :3] - want) < 1.6).all(1), [False]])
        edges = np.flatnonzero(on[1:] != on[:-1]).reshape(-1, 2)
        return max(edges.tolist(), key=lambda e: e[1] - e[0], default=(0, 0))
    lo, hi = run(region.width // 2, 0, 1, region.height)
    if hi - lo < 4:
        return None
    x, end = run(0, (lo + hi) // 2, region.width, 1)
    size = end - x
    if size < 40 or hi - lo > size + 2:
        return None
    return x, hi - size if hi - lo < size and lo <= EDGE else lo, size, lo, hi


def _paint():
    if _state["stop"]:
        return
    region = bpy.context.region
    view = _state["views"].get(region.as_pointer()) if region is not None else None
    if view is None:
        return
    rig = bpy.data.objects.get(view["rig"])
    port, cut = gpu.state.viewport_get(), gpu.state.scissor_get()
    part = view["spot"] is not None and cut[2] * cut[3] < 0.98 * region.width * region.height
    spot = view["spot"] if part else _spot(region) if rig is not None and face_looks.present(rig) else None
    view["spot"] = spot
    if spot is None:
        return
    x, y, size, lo, hi = spot
    began, other = time.perf_counter(), view["off"] is None or view["size"] != size or view["made"] != view["rig"]
    if view["dirty"] and not other and began - view["drawn"] < _gap():
        _wait()
    elif view["dirty"] or other:
        target = gpu.state.active_framebuffer_get()
        try:
            view["off"], view["marks"] = render(rig, size, 2.0, bpy.context.preferences.system.ui_scale, view.get("off"))
            view["error"] = ""
        except Exception as e:
            view["off"], view["marks"], view["error"] = None, {}, str(e)
        view["dirty"], view["size"], view["made"] = False, size, view["rig"]
        if gpu.state.active_framebuffer_get() != target:
            _state["stop"] = True
            return
        gpu.state.viewport_set(*port)
        gpu.state.scissor_set(*cut)
        view["drawn"] = time.perf_counter()
        _state["costs"]["paint"] = view["drawn"] - began
    sh = gpu.shader.from_builtin("IMAGE" if view["off"] is not None else "UNIFORM_COLOR")
    a, b = (lo - y) / size, (hi - y) / size
    pos = ((x, lo), (x + size, lo), (x + size, hi), (x, lo), (x + size, hi), (x, hi))
    sh.bind()
    if view["off"] is None:
        sh.uniform_float("color", (*BACK, 1.0))
        batch_for_shader(sh, "TRIS", {"pos": pos}).draw(sh)
        return
    sh.uniform_sampler("image", view["off"].color)
    batch_for_shader(sh, "TRIS", {"pos": pos, "texCoord": ((0, a), (1, a), (1, b), (0, a), (1, b), (0, b))}).draw(sh)
    if _state["box"] is not None:
        (u0, v0), (u1, v1) = _state["box"]
        edge = [(x + u * size, min(max(y + v * size, lo), hi)) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1), (u0, v0))]
        sh = gpu.shader.from_builtin("UNIFORM_COLOR")
        sh.bind()
        sh.uniform_float("color", (*WHITE, 1.0))
        batch_for_shader(sh, "LINE_STRIP", {"pos": edge}).draw(sh)


def _away(q, a, b):
    ab = b - a
    t = np.clip(((q - a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-12), 0.0, 1.0)
    return float(np.sqrt((((a + t[:, None] * ab) - q) ** 2).sum(1)).min())


def _inside(q, p, tris):
    a, b, c = (p[tris[:, i]] for i in range(3))
    cross = lambda u, v: u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
    s = [cross(v - u, q - u) for u, v in ((a, b), (b, c), (c, a))]
    return bool(((s[0] >= 0) & (s[1] >= 0) & (s[2] >= 0) | (s[0] <= 0) & (s[1] <= 0) & (s[2] <= 0)).any())


def pick(marks, u, v, size, near=9.0):
    q, best = np.array((u, v)), (near, None)
    for name, (p, edges, tris, knob) in marks.items():
        if knob is not None:
            x, y, e = knob
            far = min(math.hypot(u - x, v - y) * size, near)
            if e["kind"] == "rail":
                far = min(far, 1.0 + _away(q, p[:1], p[1:2]) * size)
            elif (p.min(0) <= q).all() and (q <= p.max(0)).all():
                far = min(far, 2.0)
        else:
            far = near
            if len(tris) and _inside(q, p, tris):
                far = 0.0
            elif len(edges):
                far = _away(q, p[edges[:, 0]], p[edges[:, 1]]) * size
            if len(tris):
                far = min(far, float(np.sqrt(((p[np.unique(tris)] - q) ** 2).sum(1)).min()) * size)
            far += 0.5 * min(float(np.ptp(p, 0).max()), 1.0)
        if far < best[0]:
            best = far, name
    return best[1]


class Hold:
    def __init__(self, rig, name, knob=None, reaches=None):
        self.name, self.pb, self.knob = name, rig.pose.bones[name], knob
        self.loc, self.turn = self.pb.location.copy(), self.pb.rotation_euler.copy()
        self.reach = {k[1:]: lim for k, lim in (reaches if reaches is not None else face._reaches(rig)).items() if k[0] == name}
        d = face_looks.data(rig)
        self.half = _frame(rig, d)[1]
        pb, up = self.pb, self.pb.parent
        base = pb.bone.convert_local_to_pose(Matrix(), pb.bone.matrix_local, parent_matrix=up.matrix, parent_matrix_local=up.bone.matrix_local) if up else pb.bone.matrix_local
        self.back = (_head(rig, d) @ base).to_3x3().inverted_safe()
        self.room = _eye_room(rig, name)
        self.reach.update({("location", i): lim for i, lim in face.eye_range(rig, name).items()})
        self.twin, self.adds = None, rig.pose.use_mirror_relative

    def with_twin(self, rig, reaches):
        n = bpy.utils.flip_name(self.name)
        if rig.pose.use_mirror_x and n != self.name and n in rig.pose.bones and not rig.pose.bones[n].select:
            self.twin = Hold(rig, n, None, reaches)
        return self

    def _mirror(self):
        h = self.twin
        if h is None:
            return
        for prop, was, mine, signs in (("location", self.loc, h.loc, (-1, 1, 1)), ("rotation_euler", self.turn, h.turn, (1, -1, -1))):
            now = getattr(self.pb, prop)
            if any(abs(a - b) > FAINTEST for a, b in zip(now, was)):
                setattr(h.pb, prop, [h._clamp(prop, i, mine[i] + s * (now[i] - was[i]) if self.adds else s * now[i]) for i, s in enumerate(signs)])
            else:
                setattr(h.pb, prop, mine)

    def _clamp(self, prop, i, v):
        lim = self.reach.get((prop, i))
        return min(max(v, lim[0]), lim[1]) if lim is not None else v

    def turns(self):
        return self.knob is None and ("rotation_euler", 1) in self.reach

    def move(self, du, dv):
        loc = self.loc.copy()
        if self.knob is not None:
            e = self.knob[2]
            du, dv = du * BOARD_TALL, dv * BOARD_TALL
            if e["kind"] == "rail":
                (ax, az), (bx, bz) = e["a"], e["b"]
                t = self.loc[e["axis"]] / e["reach"] + (du * (bx - ax) + dv * (bz - az)) / max((bx - ax) ** 2 + (bz - az) ** 2, 1e-9)
                loc[e["axis"]] = min(max(t, 0.0), 1.0) * e["reach"]
            else:
                for i, j, k in ((0, 0, du), (2, 1, dv)):
                    lo, hi = (e["lim"] if e["kind"] == "box" else self.room)[j]
                    t = min(max(_spread(self.loc[i], lo, hi) + k / e["half"][j], -1.0), 1.0)
                    loc[i] = t * hi if t > 0 else -t * lo
        else:
            step = self.back @ Vector((2.0 * self.half * du, 0.0, 2.0 * self.half * dv))
            for i in (0, 2):
                if not self.pb.lock_location[i]:
                    loc[i] = self._clamp("location", i, self._clamp("location", i, self.loc[i]) + step[i])
        self.pb.location = loc
        self._mirror()

    def tilt(self, angle):
        if self.turns():
            turn = self.turn.copy()
            turn[1] = self._clamp("rotation_euler", 1, turn[1] - angle)
            self.pb.rotation_euler = turn
            self._mirror()

    def scale(self, k):
        self.pb.location = [self._clamp("location", i, k * v) for i, v in enumerate(self.loc)]
        if self.turns():
            self.pb.rotation_euler = [self._clamp("rotation_euler", i, k * v) for i, v in enumerate(self.turn)]
        self._mirror()

    def back_to_start(self):
        self.pb.location, self.pb.rotation_euler = self.loc, self.turn
        if self.twin is not None:
            self.twin.back_to_start()

    def rest(self, loc=True, turn=True):
        if loc:
            self.pb.location = (0.0, 0.0, 0.0)
        if turn:
            self.pb.rotation_euler = (0.0, 0.0, 0.0)
        if self.twin is not None:
            self.twin.rest(loc, turn)

    def key(self, context, every=False):
        if not every and not context.scene.tool_settings.use_keyframe_insert_auto:
            return 0
        done = self.twin.key(context, every) if self.twin is not None else 0
        for prop, was, lock in (("location", self.loc, self.pb.lock_location), ("rotation_euler", self.turn, self.pb.lock_rotation)):
            for i, (a, b) in enumerate(zip(was, getattr(self.pb, prop))):
                if every and not lock[i] or abs(a - b) > FAINTEST:
                    self.pb.keyframe_insert(prop, index=i, frame=context.scene.frame_current_final, group=self.name)
                    done += 1
        return done


def _gap():
    return 0.0 if _state["grab"] else max(LEAST_GAP, SHARE * sum(_state["costs"].values()))


def spent(part, seconds):
    _state["costs"][part] = seconds


def _wait():
    if not _state["waits"]:
        _state["waits"] = True
        bpy.app.timers.register(_later, first_interval=_gap())


def _later():
    _state["waits"] = False
    for r in _regions():
        if _state["views"][r.as_pointer()]["dirty"]:
            r.tag_redraw()


def _regions():
    views = _state["views"]
    there = [r for w in bpy.context.window_manager.windows for area in w.screen.areas if area.type == "VIEW_3D" for r in area.regions if r.type == "UI" and r.as_pointer() in views]
    alive = {r.as_pointer() for r in there}
    for k in [k for k in views if k not in alive]:
        views.pop(k)
    return [r for r in there if r.width > 1 and views[r.as_pointer()]["spot"] is not None]


def touch(names=None, now=True):
    if not _state["views"] or bpy.context.window_manager is None:
        return
    for v in _state["views"].values():
        if names is None or v["rig"] in names:
            v["dirty"] = True
            if now:
                v["drawn"] = 0.0
    for r in _regions():
        v = _state["views"][r.as_pointer()]
        if not v["dirty"]:
            continue
        if time.perf_counter() - v["drawn"] >= _gap():
            r.tag_redraw()
        else:
            _wait()


@persistent
def _on_frame(scene, dg=None):
    if _state["views"]:
        touch(now=False)


@persistent
def _on_change(scene, dg=None):
    if not _state["views"] or dg is None:
        return
    rigs = {v["rig"] for v in _state["views"].values()}
    watch = {p["object"]: n for n in rigs if n in _state["pieces"] for p in _state["pieces"][n][1]}
    hit = {n if n in rigs else watch[n] for u in dg.updates if isinstance(u.id, bpy.types.Object) for n in [u.id.name] if n in rigs or n in watch}
    if hit:
        touch(hit, False)


@persistent
def _on_load(*_):
    for k in ("views", "pieces", "tris", "skins", "costs"):
        _state[k].clear()
    _state["grab"], _state["box"] = False, None


class _Under:
    bl_options = {"INTERNAL"}

    @classmethod
    def poll(cls, context):
        r = context.region
        return r is not None and r.type == "UI" and r.as_pointer() in _state["views"]

    def find(self, context, event):
        r = context.region
        view = _state["views"][r.as_pointer()]
        rig, spot = bpy.data.objects.get(view["rig"]), view["spot"]
        if rig is None or not spot or not view["marks"]:
            return False
        x, y, size, lo, hi = spot
        if not (x <= event.mouse_x - r.x < x + size and lo <= event.mouse_y - r.y < hi):
            return False
        self.region, self.area, self.spot, self.rig, self.marks = r, context.area, spot, rig.name, {n: m for n, m in view["marks"].items() if n in rig.pose.bones}
        return True

    def at(self, event):
        x, y, size = self.spot[:3]
        return (event.mouse_x - self.region.x - x) / size, (event.mouse_y - self.region.y - y) / size

    def bones(self):
        rig = bpy.data.objects.get(self.rig)
        return rig, [n for n in self.marks if rig.pose.bones[n].select] if rig is not None else []

    def middle(self, name):
        p, _, _, knob = self.marks[name]
        return np.array(knob[:2]) if knob is not None else 0.5 * (p.min(0) + p.max(0))


def _select(rig, names, add=False, active=None):
    for x in rig.pose.bones:
        on = x.name in names or add and x.select
        if x.select != on:
            x.select = on
    if active is not None:
        rig.data.bones.active = rig.data.bones[active]


class HJT_OT_rig_face_pick(_Under, bpy.types.Operator):
    bl_idname = "hjt_shaders.rig_face_pick"
    bl_label = "Select Face Control"
    bl_description = "Select a face control in the Face View. Shift: add or take away. Drag on a free spot: select all in the box"

    def invoke(self, context, event):
        if not self.find(context, event):
            return {"PASS_THROUGH"}
        rig = bpy.data.objects[self.rig]
        self.start, self.add = self.at(event), event.shift
        name = pick(self.marks, *self.start, self.spot[2] / context.preferences.system.ui_scale)
        if name is None:
            context.window_manager.modal_handler_add(self)
            return {"RUNNING_MODAL"}
        if self.add and rig.pose.bones[name].select:
            rig.pose.bones[name].select = False
        else:
            _select(rig, {name}, self.add, name)
        touch({self.rig})
        return {"FINISHED"}

    def modal(self, context, event):
        if event.type.startswith("TIMER"):
            return {"PASS_THROUGH"}
        rig, end = bpy.data.objects.get(self.rig), self.at(event)
        stop = rig is None or event.type in {"ESC", "RIGHTMOUSE"}
        if stop or event.type == "LEFTMOUSE" and event.value == "RELEASE":
            _state["box"] = None
            if not stop:
                lo, hi = np.minimum(self.start, end), np.maximum(self.start, end)
                small = (hi - lo).max() * self.spot[2] < 4.0
                inside = set() if small else {n for n in self.marks if (lo <= self.middle(n)).all() and (self.middle(n) <= hi).all()}
                _select(rig, inside, self.add)
            touch({self.rig})
            return {"CANCELLED"} if stop else {"FINISHED"}
        if event.type == "MOUSEMOVE":
            _state["box"] = self.start, tuple(min(max(v, 0.0), 1.0) for v in end)
            self.region.tag_redraw()
        return {"RUNNING_MODAL"}


class HJT_OT_rig_face_move(_Under, bpy.types.Operator):
    bl_idname = "hjt_shaders.rig_face_move"
    bl_label = "Move Face Controls"
    bl_description = "Move, tilt or strengthen the selected face controls in the Face View"
    bl_options = {"INTERNAL", "UNDO", "GRAB_CURSOR", "BLOCKING"}
    mode: bpy.props.EnumProperty(items=(("G", "Move", ""), ("R", "Tilt", ""), ("S", "Strength", "")), options={"SKIP_SAVE"})

    def begin(self, mode, u, v):
        rig, names = self.bones()
        for h in getattr(self, "holds", ()):
            h.back_to_start()
        P, reaches = rig.pose.bones, face._reaches(rig)
        holds = [Hold(rig, n, self.marks[n][3], reaches).with_twin(rig, reaches) for n in names if self.marks[n][3] is not None or not any(p.select for p in P[n].parent_recursive)]
        if mode == "R" and not any(h.turns() for h in holds):
            return False
        self.holds, self.now, self.last = holds, mode, (u, v)
        self.pivot = sum(self.middle(h.name) for h in holds) / len(holds)
        self.first = max(math.hypot(u - self.pivot[0], v - self.pivot[1]), 0.02)
        self.sum, self.angle, self.size, self.axis, self.typed = [0.0, 0.0], 0.0, 1.0, "", ""
        return True

    def invoke(self, context, event):
        if not self.find(context, event):
            return {"PASS_THROUGH"}
        if not self.bones()[1]:
            self.report({"INFO"}, "Click a control in the Face View first")
            return {"CANCELLED"}
        if not self.begin(self.mode, *self.at(event)):
            self.report({"INFO"}, "Only the brows, eyelids and mouth can tilt")
            return {"CANCELLED"}
        _state["grab"] = True
        context.window_manager.modal_handler_add(self)
        self.apply()
        return {"RUNNING_MODAL"}

    def number(self):
        try:
            return float(self.typed)
        except ValueError:
            return None

    def apply(self):
        n = self.number()
        for h in self.holds:
            if self.now == "G":
                h.move(0.0 if self.axis == "Z" else self.sum[0], 0.0 if self.axis == "X" else self.sum[1])
            elif self.now == "R":
                h.tilt(self.angle if n is None else math.radians(n))
            else:
                h.scale(self.size if n is None else n)
        what = {"G": "Move" + (" along " + self.axis if self.axis else ""), "R": "Tilt %.1f" % (math.degrees(self.angle) if n is None else n),
                "S": "Strength %.2f" % (self.size if n is None else n)}[self.now]
        if self.area is not None:
            self.area.header_text_set("%s   |   Click or Enter: done   Esc: undo   Shift: slower   %s" % (what, "X, Z: one direction" if self.now == "G" else "Type a number"))
        touch({self.rig})

    def end(self, context, keep):
        _state["grab"] = False
        self.area.header_text_set(None)
        if bpy.data.objects.get(self.rig) is not None:
            for h in self.holds:
                h.key(context) if keep else h.back_to_start()
        touch({self.rig})
        return {"FINISHED"} if keep else {"CANCELLED"}

    def modal(self, context, event):
        if event.type.startswith("TIMER"):
            return {"PASS_THROUGH"}
        if bpy.data.objects.get(self.rig) is None:
            return self.end(context, False)
        if event.type == "MOUSEMOVE":
            (u, v), (a, b), (x, y) = self.at(event), self.last, self.pivot
            k = FINER if event.shift else 1.0
            self.sum = [self.sum[0] + k * (u - a), self.sum[1] + k * (v - b)]
            self.angle += k * math.remainder(math.atan2(v - y, u - x) - math.atan2(b - y, a - x), 2.0 * math.pi)
            self.size += k * (math.hypot(u - x, v - y) - math.hypot(a - x, b - y)) / self.first
            self.last = u, v
            self.apply()
        elif event.value == "PRESS":
            if event.type in {"LEFTMOUSE", "RET", "NUMPAD_ENTER", "SPACE"}:
                return self.end(context, True)
            if event.type in {"ESC", "RIGHTMOUSE"}:
                return self.end(context, False)
            if event.type in {"G", "R", "S"}:
                self.begin(event.type, *self.at(event))
            elif event.type in {"X", "Z"} and self.now == "G":
                self.axis = "" if self.axis == event.type else event.type
            elif event.type == "BACK_SPACE":
                self.typed = self.typed[:-1]
            elif self.now != "G" and event.unicode and event.unicode in "0123456789.-":
                self.typed += event.unicode
            self.apply()
        return {"RUNNING_MODAL"}

    def cancel(self, context):
        self.end(context, False)


class HJT_OT_rig_face_do(_Under, bpy.types.Operator):
    bl_idname = "hjt_shaders.rig_face_do"
    bl_label = "Face Controls"
    bl_description = "Put the selected face controls back to rest, key them, or select none"
    bl_options = {"INTERNAL", "UNDO"}
    what: bpy.props.EnumProperty(items=(("LOC", "Clear Move", ""), ("ROT", "Clear Tilt", ""), ("KEY", "Insert Keys", ""), ("NONE", "Select None", "")), options={"SKIP_SAVE"})

    def invoke(self, context, event):
        if not self.find(context, event):
            return {"PASS_THROUGH"}
        rig, names = self.bones()
        if self.what == "NONE":
            _select(rig, set())
        elif not names:
            self.report({"INFO"}, "Click a control in the Face View first")
            return {"CANCELLED"}
        reaches = face._reaches(rig)
        for h in [Hold(rig, n, None, reaches).with_twin(rig, reaches) for n in names] if self.what != "NONE" else ():
            if self.what != "KEY":
                h.rest(self.what == "LOC", self.what == "ROT")
            h.key(context, self.what == "KEY")
        touch({self.rig})
        return {"FINISHED"}


class HJT_OT_rig_face_look(bpy.types.Operator):
    bl_idname = "hjt_shaders.rig_face_look"
    bl_label = "Face Design"
    bl_options = {"REGISTER", "UNDO"}
    rig: bpy.props.StringProperty(options={"HIDDEN"})
    look: bpy.props.EnumProperty(name="Design", items=face_looks.LOOKS)

    @classmethod
    def description(cls, context, props):
        return next(text for k, _, text in face_looks.LOOKS if k == props.look) + ". The expression and the animation stay"

    def execute(self, context):
        rig = bpy.data.objects.get(self.rig)
        col = bpy.data.collections.get(rig.get(body.KEY_OF, "")) if rig is not None else None
        if col is None or not face_looks.apply(rig, self.look, body.widgets(col)):
            return {"CANCELLED"}
        opts = json.loads(rig.get(body.KEY_OPTS, "{}"))
        opts["face_look"] = self.look
        rig[body.KEY_OPTS] = json.dumps(opts)
        touch({rig.name})
        return {"FINISHED"}


class HJT_OT_rig_face_rest(bpy.types.Operator):
    bl_idname = "hjt_shaders.rig_face_rest"
    bl_label = "Reset Them"
    bl_description = "Put the face controls that this design does not show back to rest. With Auto Keying on, this sets a key on this frame"
    bl_options = {"REGISTER", "UNDO"}
    rig: bpy.props.StringProperty(options={"HIDDEN"})

    def execute(self, context):
        rig = bpy.data.objects.get(self.rig)
        if rig is None:
            return {"CANCELLED"}
        names = face_looks.moved_unseen(rig)
        for n in names:
            h = Hold(rig, n)
            h.rest()
            h.key(context)
        touch({rig.name})
        self.report({"INFO"}, "%d face controls are back at rest" % len(names))
        return {"FINISHED"}


def draw(layout, context, rig):
    if not face.present(rig):
        return
    head, box = layout.panel(PANEL, default_closed=False)
    head.label(text="Face View")
    region, now = context.region, face_looks.current(rig)
    shown = box is not None and face_looks.present(rig) and (now == face_looks.BOARD or getattr(context.scene, PREVIEW, True))
    if not shown and region is not None:
        _state["views"].pop(region.as_pointer(), None)
    if box is None:
        return
    if not face_looks.present(rig):
        if face_looks.old(rig):
            box.label(text="To get it: press Edit, then Apply", icon="INFO")
        return
    r = box.row(align=True)
    for k, label, _ in face_looks.LOOKS:
        op = r.operator("hjt_shaders.rig_face_look", text=label, depress=k == now)
        op.rig, op.look = rig.name, k
    if now != face_looks.BOARD and hasattr(context.scene, PREVIEW):
        box.prop(context.scene, PREVIEW, toggle=True, icon="HIDE_OFF" if shown else "HIDE_ON")
    if not shown:
        pass
    elif _state["stop"]:
        box.label(text="The Face View cannot draw here", icon="ERROR")
    elif region is not None and region.type == "UI" and _state["icons"] is not None:
        v = _state["views"].setdefault(region.as_pointer(), {"rig": rig.name, "dirty": True, "off": None, "size": 0, "made": "", "marks": {}, "spot": None, "drawn": 0.0, "error": ""})
        v["rig"] = rig.name
        box.template_icon(icon_value=_state["icons"]["spot"].icon_id, scale=max(region.width / (20.0 * context.preferences.system.ui_scale), 4.0))
        c = box.column(align=True)
        c.scale_y = 0.8
        c.label(text="Click to select. G: move%s. S: strength" % (", R: tilt" if now != face_looks.BOARD else ""))
        c.label(text="Alt+G%s: back to rest. I: key" % (", Alt+R" if now != face_looks.BOARD else ""))
    unseen = face_looks.moved_unseen(rig)
    if unseen:
        r = box.row()
        r.label(text="%d hidden controls still move the face" % len(unseen) if len(unseen) > 1 else "1 hidden control still moves the face", icon="INFO")
        r.operator("hjt_shaders.rig_face_rest", icon="LOOP_BACK").rig = rig.name


CLASSES = [HJT_OT_rig_face_pick, HJT_OT_rig_face_move, HJT_OT_rig_face_do, HJT_OT_rig_face_look, HJT_OT_rig_face_rest]
KEYS = [(HJT_OT_rig_face_pick, "LEFTMOUSE", {"any": True}, {})] + [(HJT_OT_rig_face_move, k, {}, {"mode": k}) for k in "GRS"] + [
    (HJT_OT_rig_face_do, k, {"alt": alt}, {"what": what}) for k, alt, what in (("G", True, "LOC"), ("R", True, "ROT"), ("A", True, "NONE"), ("I", False, "KEY"))]
HANDLERS = (("frame_change_post", _on_frame), ("depsgraph_update_post", _on_change), ("load_post", _on_load), ("undo_post", _on_frame), ("redo_post", _on_frame))


def hook():
    setattr(bpy.types.Scene, PREVIEW, bpy.props.BoolProperty(
        name="Preview", default=True, description="Show the face here in the panel. Turn it off to save speed: the controls on the face still work. The Face Board always shows"))
    icons = previews.new()
    p = icons.new("spot")
    p.image_size = (64, 64)
    p.image_pixels_float.foreach_set(np.tile(np.array((*BACK, 1), dtype=np.float32), 64 * 64))
    _state["icons"] = icons
    if not bpy.app.background:
        _state["handle"] = bpy.types.SpaceView3D.draw_handler_add(_paint, (), "UI", "POST_PIXEL")
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc is not None:
        km = kc.keymaps.new(name="3D View Generic", space_type="VIEW_3D")
        for op, key, how, props in KEYS:
            kmi = km.keymap_items.new(op.bl_idname, key, "PRESS", **how)
            for k, v in props.items():
                setattr(kmi.properties, k, v)
            _state["keys"].append((km, kmi))
    for name, fn in HANDLERS:
        getattr(bpy.app.handlers, name).append(fn)


def unhook():
    for name, fn in HANDLERS:
        there = getattr(bpy.app.handlers, name)
        for x in [x for x in there if x == fn]:
            there.remove(x)
    if _state["handle"] is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_state["handle"], "UI")
    for km, kmi in _state["keys"]:
        km.keymap_items.remove(kmi)
    if _state["icons"] is not None:
        previews.remove(_state["icons"])
    _state.update(icons=None, handle=None, keys=[], shader=None, stop=False, waits=False)
    if bpy.app.timers.is_registered(_later):
        bpy.app.timers.unregister(_later)
    _on_load()
    if hasattr(bpy.types.Scene, PREVIEW):
        delattr(bpy.types.Scene, PREVIEW)
