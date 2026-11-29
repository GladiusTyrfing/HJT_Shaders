import bpy
import json
import os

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
        tex[t["slot"]] = {"m_Texture": {"m_FileID": 0, "m_PathID": t.get("pathId", 0), "Name": "" if empty else t["name"],
                                        "IsNull": empty},
                          "m_Scale": {"X": til[0], "Y": til[1]}, "m_Offset": {"X": off[0], "Y": off[1]}}
    name = js.get("name", "")
    return {"m_Shader": {"Name": js.get("shader", ""), "m_FileID": 0, "m_PathID": 0, "IsNull": False},
            "m_SavedProperties": {"m_TexEnvs": tex, "m_Ints": None, "m_Floats": dict(js.get("floats") or {}),
                                  "m_Colors": colors},
            "m_ValidKeywords": list(js.get("keywords") or []), "m_Name": name, "Name": name}


def shader_name(js):
    js = normalize(js)
    name = (js.get("m_Shader") or {}).get("Name") or ""
    if name:
        return name
    sp = js.get("m_SavedProperties") or {}
    fl = sp.get("m_Floats") or {}
    tx = sp.get("m_TexEnvs") or {}
    if "_EyeDiscRadius" in fl or "_ParallaxLayer1Tex" in tx:
        return "miHoYo/Avatar/Character_Eye_Uber (inferred)"
    if "_FacialUVExpressionEnable" in fl:
        return "miHoYo/Uber/Character/Character_Uber_FacialUVExpression (inferred)"
    if fl.get("_SrcBlendMode") == 5.0 and fl.get("_DstBlendMode") == 10.0:
        return "miHoYo/Avatar/Character_Uber_Transparent (inferred)"
    if "_LightMapTex" in tx:
        return "miHoYo/Character/Character_Base_Uber (inferred)"
    return ""


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return normalize(json.load(f))


def props(js):
    sp = normalize(js).get("m_SavedProperties") or {}
    fl = sp.get("m_Floats") or {}
    co = sp.get("m_Colors") or {}
    tx = {k: v["m_Texture"]["Name"] for k, v in (sp.get("m_TexEnvs") or {}).items()
          if v.get("m_Texture") and not v["m_Texture"].get("IsNull", True)}
    return fl, co, tx


EFFECT_SHADERS = ("/Effects/", "/Particles/", "/CG/", "Weapon_Effects", "Flins_Light", "VeilShadow")


def mat_role(js):
    fl, co, tx = props(js)
    name = shader_name(js)
    if any(k in name for k in EFFECT_SHADERS):
        return "effect"
    if "Transparent" in name and "_LightMapTex" not in tx:
        return "transparent"
    if "Character_Eye_Uber" in name and "_MainTex" in tx:
        return "eye_uber"
    if "_LightMapTex" not in tx and "_MainTex" in tx and "Eye_Uber" in name:
        return "pupil"
    if "_LightMapTex" not in tx:
        return "unlit"
    if "_FaceSdfMap" in tx or "_FaceMapTex" in tx:
        if fl.get("_UseFaceSDF", 0) > 0.5 or fl.get("_UseFaceMapNew", 0) > 0.5 or "FacialUVExpression" in name:
            return "face"
    if "FacialUVExpression" in name:
        return "face"
    return "toon"


def mat_base(name):
    return name.split(".")[0]


def lin(c):
    def f(x):
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    return (f(c["r"]), f(c["g"]), f(c["b"]), 1.0)


def texture_index(model_dir, shared_dir):
    out = {}
    for dp, dn, fn in os.walk(model_dir):
        for f in fn:
            if f.lower().endswith((".png", ".exr", ".tga")):
                out.setdefault(os.path.splitext(f)[0], os.path.join(dp, f))
    if shared_dir and os.path.isdir(shared_dir):
        for f in os.listdir(shared_dir):
            if f.lower().endswith((".png", ".exr")):
                out[os.path.splitext(f)[0]] = os.path.join(shared_dir, f)
    return out


TYPE_ITEM = {"NodeSocketFloat": "FLOAT", "NodeSocketColor": "RGBA", "NodeSocketVector": "VECTOR",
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

    def new_frame(self, label, rows=7, color=None, colw=260):
        self.end_frame()
        f = self.t.nodes.new("NodeFrame")
        f.label = label
        f.label_size = 22
        f.shrink = True
        if color:
            f.use_custom_color = True
            f.color = color
        self.frame = f
        self.fx = self.next_x + 30
        self.fy = self.y0 - 50
        self.i = 0
        self.rows = rows
        self.colw = colw
        return f

    def end_frame(self):
        if self.frame is not None:
            cols = max(1, (self.i + self.rows - 1) // self.rows)
            label_w = len(self.frame.label) * self.frame.label_size * 0.6
            self.next_x = self.fx + max(cols * self.colw, label_w) + 520
        self.frame = None

    def new(self, kind, label=None, **props):
        n = self.t.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        if label:
            n.label = label
        if self.frame:
            n.parent = self.frame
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



def split_unbundles(tree):
    for src in [n for n in tree.nodes if n.bl_idname == "NodeSeparateBundle"]:
        feed = src.inputs[0].links[0].from_socket if src.inputs[0].is_linked else None
        uses = {}
        for out in src.outputs:
            for l in out.links:
                uses.setdefault(l.to_node.parent, []).append((out.name, out.type, l.to_socket))
        for fr, items in uses.items():
            n = tree.nodes.new("NodeSeparateBundle")
            n.label = src.label
            names = []
            for name, typ, _ in items:
                if name not in names:
                    names.append(name)
                    n.bundle_items.new({"VALUE": "FLOAT"}.get(typ, typ), name)
            targets = [to.node for _, _, to in items]
            xs = [getattr(t, "location_absolute", t.location)[0] for t in targets]
            ys = [getattr(t, "location_absolute", t.location)[1] for t in targets]
            if fr is not None:
                n.parent = fr
            set_loc(n, min(xs) - 220, max(ys))
            if feed is not None:
                tree.links.new(feed, n.inputs[0])
            for name, typ, to in items:
                tree.links.new(n.outputs[name], to)
        tree.nodes.remove(src)


def fresh_group(name):
    g = bpy.data.node_groups.get(name)
    if g:
        g.nodes.clear()
        g.interface.clear()
    else:
        g = bpy.data.node_groups.new(name, "ShaderNodeTree")
    return g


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
