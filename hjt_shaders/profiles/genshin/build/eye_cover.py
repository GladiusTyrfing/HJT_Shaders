import os
import struct
import zlib

import bpy

AGENT = globals()["AGENT"]
FBX = globals()["FBX"]
MATS = os.path.join(os.path.dirname(FBX), "Materials")
GROUP = "GI Eye Cover"
ATTR = "gi_eye_cover"


def _prop(b, o):
    t = chr(b[o])
    o += 1
    simple = {"Y": ("<h", 2), "C": ("<?", 1), "I": ("<i", 4), "F": ("<f", 4), "D": ("<d", 8), "L": ("<q", 8)}
    if t in simple:
        fmt, n = simple[t]
        return struct.unpack_from(fmt, b, o)[0], o + n
    if t in "SR":
        n = struct.unpack_from("<I", b, o)[0]
        return bytes(b[o + 4:o + 4 + n]), o + 4 + n
    n, enc, clen = struct.unpack_from("<III", b, o)
    o += 12
    raw = bytes(b[o:o + clen])
    if enc == 1:
        raw = zlib.decompress(raw)
    fmt = {"f": "f", "d": "d", "l": "q", "i": "i", "b": "b"}[t]
    return struct.unpack("<%d%s" % (n, fmt), raw), o + clen


def _node(b, o, wide, want):
    if wide:
        end, nprops, plen = struct.unpack_from("<QQQ", b, o)
        o += 24
    else:
        end, nprops, plen = struct.unpack_from("<III", b, o)
        o += 12
    nlen = b[o]
    o += 1
    if end == 0:
        return None, o
    name = bytes(b[o:o + nlen]).decode("latin1")
    o += nlen
    if not want(name):
        return (name, None, []), end
    props = []
    for _ in range(nprops):
        p, o = _prop(b, o)
        props.append(p)
    kids = []
    while end - o > (25 if wide else 13):
        c, o = _node(b, o, wide, lambda n: True)
        if c is None:
            break
        kids.append(c)
    return (name, props, kids), end


def geometries(path):
    b = memoryview(open(path, "rb").read())
    wide = struct.unpack_from("<I", b, 23)[0] >= 7500
    o = 27
    while o < len(b) - 160:
        n, o = _node(b, o, wide, lambda nm: nm == "Objects")
        if n is None:
            break
        if n[0] != "Objects":
            continue
        for name, props, kids in n[2]:
            if name == "Geometry" and props:
                yield props[1].split(b"\x00")[0].decode("latin1"), {k[0]: k for k in kids}, kids
        break


def child(node, name):
    return next((k for k in node[2] if k[0] == name), None)


def cover_flags(kids):
    lt = next((k for k in kids if k[0] == "LayerElementTangent"), None)
    pvi = next((k for k in kids if k[0] == "PolygonVertexIndex"), None)
    if not lt or not pvi:
        return None
    tan = child(lt, "Tangents")[1][0]
    idx = child(lt, "TangentsIndex")
    mapping = child(lt, "MappingInformationType")[1][0]
    corners = pvi[1][0]
    flags = []
    for i, c in enumerate(corners):
        if mapping == b"ByPolygonVertex":
            j = idx[1][0][i] if idx else i
        else:
            j = c if c >= 0 else -c - 1
        flags.append(abs(tan[j * 3]) + abs(tan[j * 3 + 1]) > 1e-6)
    faces, cur = [], []
    for i, c in enumerate(corners):
        cur.append(flags[i])
        if c < 0:
            faces.append(cur)
            cur = []
    return faces


def ensure_group():
    g = bpy.data.node_groups.get(GROUP)
    if g and g.get("gi_ver") == 2:
        return g
    if not g:
        g = bpy.data.node_groups.new(GROUP, "GeometryNodeTree")
    g.nodes.clear()
    g.interface.clear()
    g["gi_ver"] = 2
    g.is_modifier = True
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    s = g.interface.new_socket("Hide Cover", in_out="INPUT", socket_type="NodeSocketBool")
    s.default_value = True
    s = g.interface.new_socket("Expression", in_out="INPUT", socket_type="NodeSocketBool")
    s.default_value = False
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n = g.nodes
    fr = n.new("NodeFrame")
    fr.label = ("Game vertex shader: normal eyes collapse the cover (UV2.x > 0.05); "
                "a flipbook expression collapses everything else on Face_Eye")
    gi = n.new("NodeGroupInput")
    na = n.new("GeometryNodeInputNamedAttribute")
    na.data_type = "BOOLEAN"
    na.inputs["Name"].default_value = ATTR
    an = n.new("FunctionNodeBooleanMath")
    an.operation = "AND"
    nt = n.new("FunctionNodeBooleanMath")
    nt.operation = "NOT"
    sel = n.new("GeometryNodeSwitch")
    sel.input_type = "BOOLEAN"
    dl = n.new("GeometryNodeDeleteGeometry")
    dl.domain = "FACE"
    go = n.new("NodeGroupOutput")
    for nd, xy in ((gi, (0, 0)), (na, (0, -200)), (an, (240, 0)), (nt, (240, -200)), (sel, (480, 0)),
                   (dl, (720, 0)), (go, (960, 0))):
        nd.parent = fr
        nd.location = xy
    g.links.new(gi.outputs["Hide Cover"], an.inputs[0])
    g.links.new(na.outputs["Attribute"], an.inputs[1])
    g.links.new(na.outputs["Attribute"], nt.inputs[0])
    g.links.new(gi.outputs["Expression"], sel.inputs["Switch"])
    g.links.new(an.outputs["Boolean"], sel.inputs["False"])
    g.links.new(nt.outputs["Boolean"], sel.inputs["True"])
    g.links.new(gi.outputs["Geometry"], dl.inputs["Geometry"])
    g.links.new(sel.outputs["Output"], dl.inputs["Selection"])
    g.links.new(dl.outputs["Geometry"], go.inputs["Geometry"])
    return g


def uv_expression(o):
    for m in o.data.materials:
        if not m:
            continue
        p = os.path.join(MATS, mat_base(m.name) + ".json")
        if not os.path.isfile(p):
            continue
        js = load_json(p)
        fl = props(js)[0]
        if "FacialUVExpression" in shader_name(js) and fl.get("_FacialUVExpressionEnable", 0) > 0.5:
            return True
    return False


col = bpy.data.collections[AGENT]
meshes = [o for o in col.objects if o.type == "MESH"]
result = {}
for o in meshes:
    if o.modifiers.get("GI Eye Cover"):
        o.modifiers.remove(o.modifiers["GI Eye Cover"])
        if ATTR in o.data.attributes:
            o.data.attributes.remove(o.data.attributes[ATTR])
def uv2_flags(me):
    uv = me.uv_layers["UV2"].data
    return [[uv[li].uv.x > 0.05 for li in p.loop_indices] for p in me.polygons]


fbx_faces = None
for gname, _, kids in geometries(FBX):
    if gname == "Face_Eye":
        fbx_faces = cover_flags(kids)
        break
for o in meshes:
    if o.name.split(".")[0] != "Face_Eye":
        continue
    me = o.data
    if "UV2" in me.uv_layers:
        faces, src = uv2_flags(me), "UV2"
    elif fbx_faces and len(fbx_faces) == len(me.polygons):
        faces, src = fbx_faces, "FBX tangents (old Trident export)"
    else:
        continue
    if not any(any(f) for f in faces) or all(all(f) for f in faces):
        continue
    if ATTR in me.attributes:
        me.attributes.remove(me.attributes[ATTR])
    at = me.attributes.new(ATTR, "BOOLEAN", "FACE")
    at.data.foreach_set("value", [all(f) for f in faces])
    mixed = sum(1 for f in faces if any(f) and not all(f))
    md = o.modifiers.get("GI Eye Cover") or o.modifiers.new("GI Eye Cover", "NODES")
    md.node_group = ensure_group()
    on = uv_expression(o)
    key = next(i.identifier for i in md.node_group.interface.items_tree
               if getattr(i, "in_out", "") == "INPUT" and i.name == "Hide Cover")
    getattr(md.properties.inputs, key).value = on
    result[o.name] = {"cover_faces": sum(all(f) for f in faces), "mixed": mixed, "hide": on, "source": src}
