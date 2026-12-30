import re

import bpy

SHADER_IDS = {"3888839570379262989": "NapAvatarStandard", "8174284373312262851": "NapAvatarStandardFace",
              "7755011506878469506": "NapAvatarStandardEye", "-7226258179469871009": "NapAvatarStandardTransparent",
              "9078208572821743001": "NapStencilShadowCaster", "-1264760374214708068": "NapAvatarUI",
              "2497034685900247571": "NapAvatarUIFace", "497480590774261793": "NapAvatarUIEye",
              "-97646000100089233": "NapAvatarUITransparent", "-1321470867920477079": "NapAvatarNPC",
              "7393264008099488228": "NapAvatarSimple", "-4265878170763815041": "NapAvatarSimpleFace",
              "-5325913278203145599": "NapAvatarSimpleTransparent"}
SHADER_ROLE = {"NapAvatarUI": "NapAvatarStandard", "NapAvatarNPC": "NapAvatarStandard",
               "NapAvatarSimple": "NapAvatarStandard", "NapAvatarUIFace": "NapAvatarStandardFace",
               "NapAvatarSimpleFace": "NapAvatarStandardFace", "NapAvatarUIEye": "NapAvatarStandardEye",
               "NapAvatarUITransparent": "NapAvatarStandardTransparent",
               "NapAvatarSimpleTransparent": "NapAvatarStandardTransparent"}


def _rgba(v):
    v = [float(x) for x in v] + [1.0] * (4 - len(v))
    return {"r": v[0], "g": v[1], "b": v[2], "a": v[3]}


def normalize(js):
    if not isinstance(js, dict) or "m_SavedProperties" in js:
        return js
    colors = {k: _rgba(v) for k, v in (js.get("colors") or {}).items()}
    for k, v in (js.get("vectors") or {}).items():
        colors.setdefault(k, _rgba(v))
    tex = {}
    for t in js.get("textures") or []:
        if not t.get("slot"):
            continue
        empty = bool(t.get("empty", True)) or not t.get("name")
        til = (list(t.get("tiling") or [1, 1]) + [1, 1])[:2]
        off = (list(t.get("offset") or [0, 0]) + [0, 0])[:2]
        name = "" if empty else t["name"]
        stem = "" if empty else re.sub(r"\.[A-Za-z0-9]+$", "", (t.get("file") or "").replace("\\", "/").rsplit("/", 1)[-1])
        baked = bool(name and stem and stem.lower() != name.lower())
        tex[t["slot"]] = {"m_Texture": {"m_FileID": 0, "m_PathID": t.get("pathId", 0), "Name": stem or name,
                                        "Original": name, "File": t.get("file") or "", "Baked": baked, "IsNull": empty},
                          "m_Scale": {"X": til[0], "Y": til[1]}, "m_Offset": {"X": off[0], "Y": off[1]}}
    name = js.get("name", "")
    return {"m_Shader": {"Name": js.get("shader", ""), "m_FileID": 0, "m_PathID": 0, "IsNull": False},
            "m_SavedProperties": {"m_TexEnvs": tex, "m_Ints": None, "m_Floats": dict(js.get("floats") or {}),
                                  "m_Colors": colors},
            "m_ValidKeywords": list(js.get("keywords") or []), "m_Name": name, "Name": name}


def shader_name(js):
    js = normalize(js)
    sh = js.get("m_Shader", {})
    name = (sh.get("Name") or SHADER_IDS.get(str(sh.get("m_PathID")), "")).split("/")[-1]
    if name in SHADER_ROLE:
        return SHADER_ROLE[name]
    v = re.match(r"NapAvatar(UI|NPC|Simple)(Face|Eye|Transparent)?$", name)
    return "NapAvatarStandard" + (v.group(2) or "") if v else name


PROP_SHADERS = (("NapAvatarShadowProxy", ("_ShadowPartsIDs",), ()),
                ("NapAvatarScreen", ("_ScreenSequenceSrcBlend",), ()),
                ("NapAvatarScreen", ("_ScreenMap", "_TurnOffScreen"), ()),
                ("NapAvatarStandardEnergyHead", ("_Electric", "_FireColor"), ()),
                ("NapAvatarStandardGunEye", ("_GunEyeState",), ()),
                ("NapAvatarStandardEye", ("_EyeColorMap", "_UseFaceShadowPoint"), ()),
                ("NapAvatarStandardFace", ("_NoseLineScale", "_NoseSpecularScale"), ()))
AVATAR_PROPS = ("_LightMap", "_OtherDataTex")


def mat_props(js):
    p = normalize(js).get("m_SavedProperties", {})
    out = set()
    for k in ("m_TexEnvs", "m_Floats", "m_Colors", "m_Ints"):
        out.update((p.get(k) or {}).keys())
    return out


def data_shader(js, known=()):
    name = shader_name(js)
    if name and name in known:
        return name
    m = mat_props(js)
    if not m:
        return name
    for sh, keys, nots in PROP_SHADERS:
        if all(k in m for k in keys) and not any(k in m for k in nots):
            return sh
    if any(k in m for k in AVATAR_PROPS):
        return "NapAvatarStandard"
    return name


FACE_PARTS =(("brows", ("eyebrow", "eyebrows", "ebr", "brow", "brows")), ("eye", ("eye", "eyes")), ("face", ("face",)))


def face_part(name):
    words = set(mat_base(name).lower().split("_"))
    return next((kind for kind, keys in FACE_PARTS if words & set(keys)), None)


def mat_base(name):
    base = name.split(".")[0]
    return base[:-3] if base.endswith("_UI") else base


TYPE_ITEM ={"NodeSocketFloat": "FLOAT", "NodeSocketColor": "RGBA", "NodeSocketVector": "VECTOR",
             "NodeSocketInt": "INT", "NodeSocketBool": "BOOLEAN", "NodeSocketBundle": "BUNDLE",
             "NodeSocketClosure": "CLOSURE", "NodeSocketShader": "SHADER"}


def set_loc(node, x, y):
    if hasattr(node, "location_absolute"):
        node.location_absolute = (x, y)
    else:
        node.location = (x, y)


class B:
    def __init__(self, tree, x=0, y=0):
        self.t = tree
        self.frame = None
        self.next_x = x
        self.y0 = y
        self.fx = x
        self.fy = y
        self.i = 0
        self.rows = 7
        self.colw = 200
        self.rowh = 170
        self.sections = []
        self.cur = None
        self.open = False

    def new_frame(self, label, rows=7, color=None, colw=200):
        if label is None and self.cur is not None:
            return self.frame
        self.end_frame()
        f = None
        if label:
            f = self.t.nodes.new("NodeFrame")
            f.label = label
            f.label_size = 16
            f.shrink = True
            if color:
                f.use_custom_color = True
                f.color = color
        self.frame = f
        self.cur = {"frame": f, "nodes": []}
        self.sections.append(self.cur)
        self.open = True
        self.fx = self.next_x + 30
        self.fy = self.y0 - 50
        self.i = 0
        self.rows = rows
        self.colw = colw
        return f

    def end_frame(self):
        if self.open:
            cols = max(1, (self.i + self.rows - 1) // self.rows)
            self.next_x = self.fx + cols * self.colw + 140
        self.frame = None
        self.open = False

    def new(self, kind, label=None, **props):
        n = self.t.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        if label:
            n.label = label
        if self.frame:
            n.parent = self.frame
        if self.cur is None:
            self.cur = {"frame": None, "nodes": []}
            self.sections.append(self.cur)
        self.cur["nodes"].append(n)
        set_loc(n, self.fx + (self.i // self.rows) * self.colw, self.fy - (self.i % self.rows) * self.rowh)
        self.i += 1
        return n

    def put(self, sock, v):
        if v is None:
            return
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, sock)
            return
        if sock.type == "RGBA":
            if isinstance(v, (int, float)):
                v = (v, v, v, 1.0)
            elif len(v) == 3:
                v = (v[0], v[1], v[2], 1.0)
        if sock.type == "VECTOR" and isinstance(v, (int, float)):
            v = (v, v, v)
        sock.default_value = v

    def m(self, op, a, b=None, c=None, clamp=False, label=None):
        n = self.new("ShaderNodeMath", label, operation=op, use_clamp=clamp)
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        self.put(n.inputs[2], c)
        return n.outputs[0]

    def sat(self, a):
        return self.m("ADD", a, 0.0, clamp=True)

    def v(self, op, a, b=None, c=None, scale=None, label=None):
        n = self.new("ShaderNodeVectorMath", label, operation=op)
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        self.put(n.inputs[2], c)
        if scale is not None:
            self.put(n.inputs[3], scale)
        if op in ("DOT_PRODUCT", "LENGTH", "DISTANCE"):
            return n.outputs["Value"]
        return n.outputs["Vector"]

    def mixc(self, f, a, b, label=None):
        n = self.new("ShaderNodeMix", label, data_type="RGBA", clamp_factor=True)
        self.put(n.inputs[0], f)
        self.put(n.inputs[6], a)
        self.put(n.inputs[7], b)
        return n.outputs[2]

    def mixf(self, f, a, b, label=None):
        n = self.new("ShaderNodeMix", label, data_type="FLOAT", clamp_factor=True)
        self.put(n.inputs[0], f)
        self.put(n.inputs[2], a)
        self.put(n.inputs[3], b)
        return n.outputs[0]

    def mixv(self, f, a, b, label=None):
        n = self.new("ShaderNodeMix", label, data_type="VECTOR", clamp_factor=True)
        self.put(n.inputs[0], f)
        self.put(n.inputs[4], a)
        self.put(n.inputs[5], b)
        return n.outputs[1]

    def sep(self, c, label=None):
        n = self.new("ShaderNodeSeparateColor", label)
        self.put(n.inputs[0], c)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def sepxyz(self, v, label=None):
        n = self.new("ShaderNodeSeparateXYZ", label)
        self.put(n.inputs[0], v)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def xyz(self, x, y, z, label=None):
        n = self.new("ShaderNodeCombineXYZ", label)
        self.put(n.inputs[0], x)
        self.put(n.inputs[1], y)
        self.put(n.inputs[2], z)
        return n.outputs[0]

    def powc(self, c, e, label=None):
        n = self.new("ShaderNodeGamma", label)
        self.put(n.inputs[0], c)
        self.put(n.inputs[1], e)
        return n.outputs[0]

    def group(self, name, label=None, **ins):
        n = self.new("ShaderNodeGroup", label or name)
        n.node_tree = bpy.data.node_groups[name]
        n.width = 240
        for k, val in ins.items():
            self.put(n.inputs[k.replace("__", " ")], val)
        return n

    def smooth01(self, x):
        s = self.sat(x)
        a = self.m("MULTIPLY_ADD", s, -2.0, 3.0)
        b = self.m("MULTIPLY", s, s)
        return self.m("MULTIPLY", a, b)

    def attr(self, name, kind="VIEW_LAYER", label=None):
        return self.new("ShaderNodeAttribute", label or name, attribute_type=kind, attribute_name=name)

    def bundle(self, items, label=None):
        n = self.new("NodeCombineBundle", label)
        for name, typ, val in items:
            n.bundle_items.new(typ, name)
        for name, typ, val in items:
            self.put(n.inputs[name], val)
        return n.outputs[0]

    def unbundle(self, src, items, label=None):
        n = self.new("NodeSeparateBundle", label)
        for name, typ in items:
            n.bundle_items.new(typ, name)
        self.put(n.inputs[0], src)
        return {name: n.outputs[name] for name, typ in items}

    def switch(self, typ, cond, false, true, label=None):
        n = self.new("GeometryNodeSwitch", label, input_type=typ)
        self.put(n.inputs[0], cond)
        self.put(n.inputs[1], false)
        self.put(n.inputs[2], true)
        return n.outputs[0]

    def index_switch(self, typ, index, values, label=None):
        n = self.new("GeometryNodeIndexSwitch", label, data_type=typ)
        while len(n.index_switch_items) < len(values):
            n.index_switch_items.new()
        self.put(n.inputs[0], index)
        for i, val in enumerate(values):
            self.put(n.inputs[i + 1], val)
        return n.outputs[0]

    def closure(self, ins, outs, label=None):
        ci = self.new("NodeClosureInput", (label or "Closure") + " in")
        co = self.new("NodeClosureOutput", (label or "Closure") + " out")
        ci.pair_with_output(co)
        for name, typ in ins:
            co.input_items.new(typ, name)
        for name, typ in outs:
            co.output_items.new(typ, name)
        return ci, co

    def repeat(self, items, iterations, label=None):
        ri = self.new("GeometryNodeRepeatInput", label)
        ro = self.new("GeometryNodeRepeatOutput", label)
        ri.pair_with_output(ro)
        ro.repeat_items.clear()
        for name, typ, val in items:
            ro.repeat_items.new(typ, name)
        self.put(ri.inputs["Iterations"], iterations)
        for name, typ, val in items:
            self.put(ri.inputs[name], val)
        return ri, ro

    def evaluate(self, clos, ins, outs, label=None):
        n = self.new("NodeEvaluateClosure", label)
        for name, typ, val in ins:
            n.input_items.new(typ, name)
        for name, typ in outs:
            n.output_items.new(typ, name)
        self.put(n.inputs[0], clos)
        for name, typ, val in ins:
            self.put(n.inputs[name], val)
        return {name: n.outputs[name] for name, typ in outs}


def tidy_group_inputs(tree):
    src = [n for n in tree.nodes if n.bl_idname == "NodeGroupInput"]
    if not src:
        return
    links = [l for l in tree.links if l.from_node in src]
    by_frame = {}
    for l in links:
        fr = l.to_node.parent
        by_frame.setdefault(fr, []).append(l)
    for fr, ls in by_frame.items():
        gi = tree.nodes.new("NodeGroupInput")
        gi.label = "Inputs"
        targets = [l.to_node for l in ls]
        xs = [getattr(n, "location_absolute", n.location)[0] for n in targets]
        ys = [getattr(n, "location_absolute", n.location)[1] for n in targets]
        if fr is not None:
            gi.parent = fr
        set_loc(gi, min(xs) - 200, sum(ys) / len(ys))
        for l in ls:
            name = l.from_socket.identifier
            to = l.to_socket
            out = next(s for s in gi.outputs if s.identifier == name)
            tree.links.remove(l)
            tree.links.new(out, to)
        for s in gi.outputs:
            s.hide = not s.is_linked
    for n in src:
        tree.nodes.remove(n)


IO_NODES = ("NodeGroupInput", "NodeGroupOutput")
EXTRA_H = {"MATH": 36, "VECT_MATH": 14, "MIX": 60, "TEX_IMAGE": 200, "GROUP": 16, "ATTRIBUTE": 40, "UVMAP": 40,
           "NORMAL_MAP": 86, "VECT_TRANSFORM": 60, "SEPARATE_COLOR": 12, "COMBINE_COLOR": 12, "VALUE": 30,
           "RGB": 170, "MAP_UV": 64, "BLUR": 64, "SCALE": 44, "IMAGE": 170, "LIGHT_PATH": 0, "TEX_ENVIRONMENT": 200,
           "GAMMA": -32, "REPEAT_INPUT": -34, "REPEAT_OUTPUT": -32, "VERTEX_COLOR": 120, "VECTOR_ROTATE": 14,
           "BSDF_PRINCIPLED": -500}
EXTRA_ID = {"GeometryNodeSwitch": 12, "GeometryNodeIndexSwitch": 12, "GeometryNodeMenuSwitch": 12,
            "CompositorNodeImageInfo": 0, "ShaderNodeLightEvaluation": 12, "NodeEvaluateClosure": 16}
MAX_LABEL = 22
MIN_FRAME = 3


def _alive(n):
    try:
        return n.name is not None
    except ReferenceError:
        return False


def _loc(n):
    v = getattr(n, "location_absolute", None)
    return tuple(v) if v is not None else tuple(n.location)


def node_height(n):
    h = 36 + EXTRA_H.get(n.type, 0) + EXTRA_ID.get(n.bl_idname, 0)
    for s in n.outputs:
        if s.enabled and not s.hide:
            h += 22
    for s in n.inputs:
        if not s.enabled or s.hide:
            continue
        if s.is_linked or not hasattr(s, "default_value") or getattr(s, "hide_value", False):
            h += 22
        elif s.type == "VECTOR" and n.type != "GROUP":
            h += 90
        else:
            h += 24
    return h


def _iface_default(tree_of_group, name):
    if tree_of_group is None:
        return None
    for it in tree_of_group.interface.items_tree:
        if getattr(it, "in_out", None) == "INPUT" and it.name == name and hasattr(it, "default_value"):
            v = it.default_value
            return tuple(v) if hasattr(v, "__len__") and not isinstance(v, str) else v
    return None


def _same(a, b):
    if a is None or b is None:
        return False
    if isinstance(a, tuple) or isinstance(b, tuple):
        try:
            return all(abs(float(x) - float(y)) < 1e-6 for x, y in zip(a, b))
        except TypeError:
            return False
    try:
        return abs(float(a) - float(b)) < 1e-6
    except (TypeError, ValueError):
        return a == b


def hide_sockets(tree, keep_group_inputs=False):
    for n in tree.nodes:
        if n.type in ("FRAME", "REROUTE") or n.bl_idname == "NodeGroupOutput":
            continue
        if n.bl_idname == "NodeGroupInput":
            for s in n.outputs:
                s.hide = not s.is_linked
            continue
        if keep_group_inputs and n.type == "GROUP":
            continue
        outs = [s for s in n.outputs if s.enabled]
        if len(outs) > 1:
            for s in outs:
                s.hide = not s.is_linked
        if n.bl_idname in ("NodeSeparateBundle", "NodeEvaluateClosure"):
            for s in n.inputs:
                if not s.is_linked and s.type in ("BUNDLE", "CLOSURE"):
                    s.hide = False
        if n.type == "GROUP" and not keep_group_inputs:
            for s in n.inputs:
                if not s.is_linked and hasattr(s, "default_value"):
                    v = s.default_value
                    v = tuple(v) if hasattr(v, "__len__") and not isinstance(v, str) else v
                    if _same(v, _iface_default(n.node_tree, s.name)):
                        s.hide = True
                elif not s.is_linked and s.type in ("BUNDLE", "CLOSURE", "SHADER"):
                    s.hide = True


def _sections(tree, b):
    secs = []
    seen = set()
    for s in (b.sections if b else []):
        ns = [n for n in s["nodes"] if _alive(n) and n.name in tree.nodes and n.bl_idname not in IO_NODES]
        f = s["frame"] if s["frame"] is not None and _alive(s["frame"]) else None
        for n in ns:
            seen.add(n.name)
        secs.append({"frame": f, "nodes": ns})
    loose = [n for n in tree.nodes if n.type != "FRAME" and n.bl_idname not in IO_NODES and n.name not in seen]
    for n in loose:
        host = next((s for s in secs if s["frame"] is not None and n.parent == s["frame"]), None)
        if host is None and secs:
            x = _loc(n)[0]
            host = min(secs, key=lambda s: min((abs(_loc(m)[0] - x) for m in s["nodes"]), default=1e9))
        if host is None:
            host = {"frame": None, "nodes": []}
            secs.append(host)
        host["nodes"].append(n)
    return [s for s in secs if s["nodes"]]


def _drop_small_frames(tree, secs):
    for s in secs:
        f = s["frame"]
        real = [n for n in s["nodes"] if n.bl_idname not in IO_NODES and n.type != "REROUTE"]
        if f is not None and (len(real) < MIN_FRAME or not f.label):
            for n in s["nodes"]:
                if n.parent == f:
                    p = _loc(n)
                    n.parent = None
                    set_loc(n, *p)
            tree.nodes.remove(f)
            s["frame"] = None
    for f in [n for n in tree.nodes if n.type == "FRAME"]:
        if not any(m.parent == f for m in tree.nodes if m != f):
            tree.nodes.remove(f)


def _section_inputs(tree, secs):
    src = [n for n in tree.nodes if n.bl_idname == "NodeGroupInput"]
    if not src:
        return
    where = {}
    for i, s in enumerate(secs):
        for n in s["nodes"]:
            where[n.name] = i
    by = {}
    for l in [l for l in tree.links if l.from_node in src]:
        i = where.get(l.to_node.name, len(secs) - 1)
        by.setdefault(i, []).append((l.from_socket.identifier, l.to_socket))
    for l in [l for l in tree.links if l.from_node in src]:
        tree.links.remove(l)
    for i, pairs in sorted(by.items()):
        byn = {}
        for ident, to in pairs:
            byn.setdefault(to.node.name, []).append((ident, to))
        chunks, cur, ids = [], [], set()
        for ps in byn.values():
            new = {p[0] for p in ps}
            if cur and len(ids | new) > GI_CAP:
                chunks.append(cur)
                cur, ids = [], set()
            cur += ps
            ids |= new
        if cur:
            chunks.append(cur)
        for ch in reversed(chunks):
            gi = tree.nodes.new("NodeGroupInput")
            if secs[i]["frame"] is not None:
                gi.parent = secs[i]["frame"]
            for ident, to in ch:
                out = next(s for s in gi.outputs if s.identifier == ident)
                tree.links.new(out, to)
            secs[i]["nodes"].insert(0, gi)
    for n in src:
        tree.nodes.remove(n)


def _merge_loose(secs):
    out = []
    for s in secs:
        if s["frame"] is None and out and out[-1]["frame"] is None:
            out[-1]["nodes"].extend(s["nodes"])
        else:
            out.append({"frame": s["frame"], "nodes": list(s["nodes"])})
    return out


BAND_COLS = 6
ASPECT = 1.7
COL_MAX = 1300.0
GI_CAP = 24


def _block(tree, s, gap, vgap, band_gap=90):
    every = [n for n in s["nodes"] if _alive(n)]
    framed = s["frame"] is not None
    inset = 40.0 if framed else 0.0
    top = 60.0 if framed else 0.0
    allnames = {n.name for n in every}
    att = {}
    for n in every:
        if n.bl_idname != "NodeGroupInput":
            continue
        to = {l.to_node.name for l in tree.links if l.from_node == n}
        if len(to) == 1:
            c = next(iter(to))
            if c in allnames and c not in att:
                att[c] = n
    hosted = {g.name for g in att.values()}
    ns = [n for n in every if n.name not in hosted]
    names = {n.name for n in ns}
    preds = {n.name: [l.from_node for l in tree.links if l.to_node == n and l.from_node.name in names] for n in ns}
    depth = {}

    def d(n, stack=()):
        if n.name in depth:
            return depth[n.name]
        if n.name in stack:
            return 0
        v = 0 if not preds[n.name] else 1 + max(d(p, stack + (n.name,)) for p in preds[n.name])
        depth[n.name] = v
        return v
    for n in ns:
        d(n)
    cols = {}
    for n in ns:
        cols.setdefault(depth[n.name], []).append(n)
    order = [cols[k] for k in sorted(cols)]
    per = BAND_COLS if len(order) > BAND_COLS + 1 else len(order)
    bands = [order[i:i + per] for i in range(0, len(order), per)]
    rel = {}
    by = top
    width = 0.0
    for band in bands:
        cx = inset
        bh = 0.0
        for col in band:
            col.sort(key=lambda n: (sum(rel[p.name][1] for p in preds[n.name] if p.name in rel) /
                                    max(1, len([p for p in preds[n.name] if p.name in rel])))
                     if any(p.name in rel for p in preds[n.name]) else 0.0)
            lead = max((att[n.name].width + 30.0 for n in col if n.name in att), default=0.0)
            y = by
            cw = 0.0
            for n in col:
                gi = att.get(n.name)
                nh = max(node_height(n), node_height(gi) if gi else 0.0) + vgap
                if y > by and y - by + nh > COL_MAX:
                    cx += cw + gap
                    y, cw = by, 0.0
                rel[n.name] = (cx + lead, y)
                if gi is not None:
                    rel[gi.name] = (cx + lead - gi.width - 30.0, y)
                y += nh
                cw = max(cw, lead + n.width)
                bh = max(bh, y - by)
            cx += cw + gap
        width = max(width, cx - gap + inset)
        by += bh + band_gap
    height = by - band_gap + (30.0 if framed else 0.0)
    return every, rel, width, height


def _pack(blocks, limit, colh, sec_gap, row_gap, stack_gap=90):
    x = y0 = row_h = cy = cw = width = 0.0
    spots = []
    for ns, rel, w, h in blocks:
        if cy > 0.0 and cy + h > colh:
            x += cw + sec_gap
            cy = cw = 0.0
        if x > 0.0 and cy == 0.0 and x + w > limit:
            y0 += row_h + row_gap
            x = row_h = 0.0
        spots.append((x, y0 + cy))
        cy += h + stack_gap
        cw = max(cw, w)
        row_h = max(row_h, cy - stack_gap)
        width = max(width, x + cw)
    return spots, width, y0 + row_h


def _material_order(tree, secs):
    def out(s):
        names = {n.name for n in s["nodes"]}
        return sum(1 for l in tree.links if l.from_node.name in names and l.to_node.name not in names)
    sinks = [s for s in secs if any(n.type in ("GROUP", "OUTPUT_MATERIAL") for n in s["nodes"])]
    rest = sorted([s for s in secs if s not in sinks], key=out)
    if sinks and all(s["frame"] is None for s in sinks):
        sinks = [{"frame": None, "nodes": [n for s in sinks for n in s["nodes"]]}]
    else:
        sinks.sort(key=out, reverse=True)
    return rest + sinks


def _arrange(tree, secs, go, gap=60, sec_gap=120, vgap=26, row_gap=140, row=False):
    blocks = [_block(tree, s, gap, vgap) for s in secs if any(_alive(n) for n in s["nodes"])]
    if not blocks:
        return
    if row:
        x = 0.0
        for ns, rel, w, h in blocks:
            for n in ns:
                rx, ry = rel[n.name]
                set_loc(n, x + rx, -ry)
            x += w + sec_gap
        return
    lo = max(w for _, _, w, _ in blocks)
    hi = sum(w + sec_gap for _, _, w, _ in blocks)
    hmax = max(h for _, _, _, h in blocks)
    used = sum(w * h for _, _, w, h in blocks)
    best = None
    for j in range(8):
        colh = hmax * (1.0 + 0.25 * j) if j else 0.0
        for i in range(31):
            spots, w, h = _pack(blocks, lo + (hi - lo) * i / 30.0, colh, sec_gap, row_gap)
            score = abs((w + 300.0) / max(h, 1.0) - ASPECT) / ASPECT + 0.6 * (1.0 - used / max(w * h, 1.0))
            if best is None or score < best[0] - 0.01:
                best = (score, spots)
    spots = best[1]
    for (ns, rel, w, h), (x, y) in zip(blocks, spots):
        for n in ns:
            rx, ry = rel[n.name]
            set_loc(n, x + rx, -(y + ry))
    if go is not None and _alive(go):
        (ns, rel, w, h), (x, y) = blocks[-1], spots[-1]
        set_loc(go, x + w + gap, -(y + 60.0))


def organize(tree, b=None, go=None, material=False):
    if b is not None:
        b.end_frame()
    secs = _sections(tree, b)
    _drop_small_frames(tree, secs)
    secs = _merge_loose(secs)
    if not material:
        _section_inputs(tree, secs)
    for n in tree.nodes:
        if n.type != "FRAME" and len(n.label) > MAX_LABEL:
            n.label = ""
    hide_sockets(tree, keep_group_inputs=material)
    if go is None:
        go = next((n for n in tree.nodes if n.bl_idname == "NodeGroupOutput"), None)
    if material:
        secs = _material_order(tree, secs)
    _arrange(tree, secs, go, row=material)


BARRIER_TYPES = ("VALUE", "RGBA", "VECTOR")
BARRIER_SKIP = ("Skin Mat Id", "Use MatCap Mask", "Receive Shadows") + \
    tuple("%s %d" % (n, k) for n in ("MatCap Blend Mode", "MatCap Refract", "Highlight Shape") for k in range(1, 6))


def value_barrier(tree, b, skip=BARRIER_SKIP):
    b.end_frame()
    gis = [n for n in tree.nodes if n.bl_idname == "NodeGroupInput"]
    zeros, adds = {}, {}
    for l in [l for l in tree.links if l.from_node in gis]:
        fs, ts = l.from_socket, l.to_socket
        if fs.type not in BARRIER_TYPES or ts.type not in BARRIER_TYPES or fs.name in skip:
            continue
        if ts.node.type == "GROUP" and ts.node.node_tree is not None and ts.node.node_tree.get("zzz_barrier"):
            continue
        fr = ts.node.parent
        x, y = _loc(ts.node)
        key = fr.name if fr is not None else ""
        if key not in zeros:
            geo = tree.nodes.new("ShaderNodeNewGeometry")
            z = tree.nodes.new("ShaderNodeMath")
            z.operation = "LESS_THAN"
            z.label = "dynamic zero"
            tree.links.new(geo.outputs["Backfacing"], z.inputs[0])
            tree.links.new(geo.outputs["Backfacing"], z.inputs[1])
            for n in (geo, z):
                n.parent = fr
            set_loc(geo, x - 520, y)
            set_loc(z, x - 340, y)
            zeros[key] = z.outputs[0]
        z = zeros[key]
        k = (key, fs.identifier)
        if k not in adds:
            if fs.type == "VALUE":
                n = tree.nodes.new("ShaderNodeMath")
                n.operation = "ADD"
                tree.links.new(fs, n.inputs[0])
                tree.links.new(z, n.inputs[1])
            elif fs.type == "VECTOR":
                n = tree.nodes.new("ShaderNodeVectorMath")
                n.operation = "ADD"
                tree.links.new(fs, n.inputs[0])
                tree.links.new(z, n.inputs[1])
            else:
                n = tree.nodes.new("ShaderNodeMix")
                n.data_type = "RGBA"
                n.blend_type = "ADD"
                n.clamp_factor = False
                n.inputs[0].default_value = 1.0
                tree.links.new(fs, n.inputs[6])
                tree.links.new(z, n.inputs[7])
            n.label = (fs.name or "value")[:MAX_LABEL]
            n.parent = fr
            set_loc(n, x - 180, y)
            adds[k] = next(o for o in n.outputs if o.enabled)
        tree.links.remove(l)
        tree.links.new(adds[k], ts)
    tree["zzz_barrier"] = 1
    return len(adds)


SWAP_KEY = "zzz_swap_of"
TEMP_PREFIX = "zzz_tmp_"


def fresh_group(name):
    if bpy.data.node_groups.get(name) is None:
        return bpy.data.node_groups.new(name, "ShaderNodeTree")
    i = 0
    while bpy.data.node_groups.get("%s%04d" % (TEMP_PREFIX, i)) is not None:
        i += 1
    g = bpy.data.node_groups.new("%s%04d" % (TEMP_PREFIX, i), "ShaderNodeTree")
    g[SWAP_KEY] = name
    return g


def swap_in(g):
    name = g.get(SWAP_KEY)
    if not name:
        return g
    del g[SWAP_KEY]
    old = bpy.data.node_groups.get(name)
    if old is not None and old != g:
        old.user_remap(g)
        bpy.data.node_groups.remove(old)
    g.name = name
    return g


def same_eye(h, o):
    try:
        h.hide_set(o.hide_get())
    except RuntimeError:
        pass


def swap_all():
    n = 0
    for g in [g for g in bpy.data.node_groups if g.get(SWAP_KEY)]:
        swap_in(g)
        n += 1
    for g in [g for g in bpy.data.node_groups if g.name.startswith(TEMP_PREFIX) and g.users == 0]:
        bpy.data.node_groups.remove(g)
    return n


def sock(g, name, io, typ, default=None, parent=None, lo=None, hi=None):
    s = g.interface.new_socket(name=name, in_out=io, socket_type=typ, parent=parent)
    if default is not None and hasattr(s, "default_value"):
        if typ == "NodeSocketColor" and len(default) == 3:
            default = (default[0], default[1], default[2], 1.0)
        s.default_value = default
    if lo is not None and hasattr(s, "min_value"):
        s.min_value = lo
    if hi is not None and hasattr(s, "max_value"):
        s.max_value = hi
    return s


def place_io(g, b, y=0):
    b.end_frame()
    gi = g.nodes.new("NodeGroupInput")
    go = g.nodes.new("NodeGroupOutput")
    set_loc(gi, -400, y)
    set_loc(go, b.next_x + 100, y)
    return gi, go


AV_STAGES = (("face", "Face"), ("nose", "Nose"), ("eye", "Eye"), ("matcap", "MatCap"), ("dye", "Dye"), ("cheeks", "Cheeks"),
             ("gun eye", "Gun Eye"), ("transparent", "Transparent"), ("see through", "See Through"), ("glow", "Glow"),
             ("glow b", "Glow B"), ("screen", "Screen"), ("rim glow", "Rim Glow"), ("outline glow", "Glow Outline"),
             ("electro", "Electro"), ("burn", "Burn"), ("ui", "UI"), ("through", "Through Hair"))
AV_KEYS = tuple(k for k, l in AV_STAGES)
AV_NO_RIM = ("face", "nose", "eye", "gun eye")
AV_OUTLINE_KEYS = ("face", "dye", "gun eye", "transparent", "see through", "outline glow", "electro", "burn")
AV_LEGACY = "ZZZ Avatar Standard"
AV_BASE = "ZZZ Avatar"
AV_OUTLINE = "ZZZ Avatar Outline"
AV_ANCHOR = "ZZZ Shared"


def avatar_name(stages, outline=False):
    import hashlib
    keys = [k for k in AV_KEYS if k in stages and (not outline or k in AV_OUTLINE_KEYS)]
    name = (AV_OUTLINE if outline else AV_BASE) + "".join(" + " + l for k, l in AV_STAGES if k in keys)
    if len(name) > 63:
        name = name[:54] + " #" + hashlib.sha1(name.encode()).hexdigest()[:6]
    return name, tuple(keys)


def is_avatar_tree(tree):
    return tree is not None and (tree.name == AV_LEGACY or bool(tree.get("zzz_avatar")))
