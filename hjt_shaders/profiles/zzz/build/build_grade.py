import bpy
import os
import re

LUT_DIR = os.path.join(DATA, "luts")
DEFAULT = "Weather: Afternoon Sunny"
LIB = "ZZZ LUT Library"
GRADE = "ZZZ Character Grade"
COMP = "ZZZ Compositor"
C, F, M = "NodeSocketColor", "NodeSocketFloat", "NodeSocketMenu"

if "ZZZ Grade" in bpy.data.node_groups:
    bpy.data.node_groups.remove(bpy.data.node_groups["ZZZ Grade"])
sc = bpy.context.scene
vl = bpy.context.view_layer
for old in [a for a in vl.aovs if a.name == "zzz_hs_pos"]:
    vl.aovs.remove(old)
for an, at in (("zzz_character", "VALUE"), ("zzz_ambient", "COLOR"), ("zzz_hs_face", "VALUE"), ("zzz_hs_vec", "COLOR"),
               ("zzz_hs_occ", "VALUE"), ("zzz_rim", "COLOR"), ("zzz_rim_k", "VALUE")):
    if an not in [a.name for a in vl.aovs]:
        a = vl.aovs.add()
        a.name = an
        a.type = at
vl.use_pass_diffuse_direct = True
vl.use_pass_z = True
HS = "ZZZ Hair Shadow"
EXACT = "ZZZ Exact See Through"
THROUGH = 0.9
if "zzz_st_mode" in sc.keys():
    del sc["zzz_st_mode"]
if "zzz_rim_type" not in sc.keys():
    sc["zzz_rim_type"] = 0
RIM = "ZZZ Rim Screen"
SHARP = "ZZZ Sharp Image"
FOCUS = "ZZZ Depth Of Field"
FACE_VL = "ZZZ See Through"
fvl = sc.view_layers.get(FACE_VL)
if fvl is not None and fvl != vl and len(sc.view_layers) > 1:
    sc.view_layers.remove(fvl)
if "ZZZ See Through Pass" in bpy.data.collections:
    bpy.data.collections.remove(bpy.data.collections["ZZZ See Through Pass"])
for old in [a for a in vl.aovs if a.name == "zzz_st_eye"]:
    vl.aovs.remove(old)
for an in ("zzz_st_hair", "zzz_st_front"):
    if an not in [a.name for a in vl.aovs]:
        a = vl.aovs.add()
        a.name = an
        a.type = "VALUE"
vl.eevee.use_pass_transparent = True


def comp_group(name):
    g = bpy.data.node_groups.get(name)
    if g:
        g.nodes.clear()
        g.interface.clear()
    else:
        g = bpy.data.node_groups.new(name, "CompositorNodeTree")
    return g


def menu(sock, *names):
    for n in names:
        try:
            sock.default_value = n
            return n
        except Exception:
            pass
    return None


def nice(base):
    s = re.sub(r"\.cube$", "", base)
    s = re.sub(r"\.[A-Za-z0-9_]+_\d{3}_\d{4}$", "", s)
    rules = [(r"^Login_Lookup_Texture_", "Login: "), (r"^Lookup_Texture_", "Weather: "),
             (r"^T_Lut_T_Lut_Lookup_Texture_", "Scene: "), (r"^T_Lut_Lookup_Texture_", "Scene: "),
             (r"^T_Lut_Lookip_", "Scene: "), (r"^T_Lut_Texture_", "Scene: "), (r"^T_Lut_", "Scene: "),
             (r"^MainCityPhoto_LUT_", "Photo: MainCity "), (r"^Photo_LUT_", "Photo: ")]
    for pat, rep in rules:
        if re.match(pat, s):
            s = re.sub(pat, rep, s)
            break
    else:
        if s.endswith("_RTXColorlut"):
            s = "Scene: " + s[:-len("_RTXColorlut")] + " RTX"
        else:
            s = "Other: " + s
    return s.replace("_", " ").strip()


luts, skipped = [], []
for f in sorted(os.listdir(LUT_DIR)):
    if not f.lower().endswith(".png"):
        continue
    base = os.path.splitext(f)[0]
    img = bpy.data.images.load(os.path.join(LUT_DIR, f), check_existing=True)
    img.colorspace_settings.name = "Non-Color"
    w, h = img.size
    if h < 8 or w != h * h:
        skipped.append("%s %dx%d" % (f, w, h))
        continue
    luts.append((nice(base), img))
luts.sort(key=lambda x: x[0])
seen = set()
luts = [(n, i) for n, i in luts if not (n in seen or seen.add(n))]
names = [n for n, i in luts]
default = DEFAULT if DEFAULT in names else names[0]

lib = comp_group(LIB)
sock(lib, "LUT", "INPUT", M)
sock(lib, "Image", "OUTPUT", C)
lgi = lib.nodes.new("NodeGroupInput")
lgo = lib.nodes.new("NodeGroupOutput")
set_loc(lgi, -400, 0)
lb = B(lib, 0, 400)
lb.rowh = 120
lb.new_frame("LUTs", rows=16, color=(0.2, 0.22, 0.12), colw=260)
ims = []
for n, img in luts:
    im = lb.new("CompositorNodeImage", n, image=img)
    im.hide = True
    ims.append(im)
lb.new_frame(None, rows=1, color=(0.15, 0.2, 0.25), colw=260)
ms = lb.new("GeometryNodeMenuSwitch", "LUT menu", data_type="RGBA")
ms.enum_items.clear()
for n in names:
    ms.enum_items.new(n)
for n, im in zip(names, ims):
    lib.links.new(im.outputs["Image"], ms.inputs[n])
lib.links.new(lgi.outputs["LUT"], ms.inputs["Menu"])
lib.links.new(ms.outputs["Output"], lgo.inputs["Image"])
organize(lib, lb, lgo)

g = comp_group(GRADE)
sock(g, "On", "INPUT", "NodeSocketBool", False)
sock(g, "LUT", "INPUT", M)
sock(g, "Image", "INPUT", C, (0.0, 0.0, 0.0))
sock(g, "Graded Part", "INPUT", C, (0.0, 0.0, 0.0))
sock(g, "Mask", "INPUT", F, 0.0, lo=0.0, hi=1.0)
sock(g, "Mix", "INPUT", F, 1.0, lo=0.0, hi=1.0)
sock(g, "Exposure", "INPUT", F, 1.0, lo=0.0)
sock(g, "Invert", "INPUT", F, 0.0, lo=0.0, hi=1.0)
sock(g, "Tint Amount", "INPUT", F, 0.0, lo=0.0, hi=1.0)
sock(g, "Tint Lum Min", "INPUT", F, 0.0)
sock(g, "Tint Lum Scale", "INPUT", F, 1.0)
sock(g, "Tint Dark", "INPUT", C, (0.0, 0.0, 0.0))
sock(g, "Tint Bright", "INPUT", C, (1.0, 1.0, 1.0))
sock(g, "Image", "OUTPUT", C)
gi = g.nodes.new("NodeGroupInput")
go = g.nodes.new("NodeGroupOutput")
set_loc(gi, -350, -200)
b = B(g, 0, 400)
I = gi.outputs

b.new_frame("Input", rows=7, color=(0.25, 0.2, 0.15))
ce = b.v("MAXIMUM", b.v("SCALE", I["Graded Part"], scale=I["Exposure"]), (0.0, 0.0, 0.0))
hdr = b.v("MAXIMUM", b.v("SUBTRACT", ce, (1.0, 1.0, 1.0)), (0.0, 0.0, 0.0), label="HDR above 1 (kept)")
c = b.v("MINIMUM", ce, (1.0, 1.0, 1.0))
s = b.v("MAXIMUM", b.v("MULTIPLY_ADD", b.v("POWER", c, (1 / 2.4, 1 / 2.4, 1 / 2.4)), (1.055, 1.055, 1.055), (-0.055, -0.055, -0.055)), (0.0, 0.0, 0.0), label="sRGB")

b.new_frame("LUT", rows=3, color=(0.2, 0.22, 0.12), colw=260)
ln = b.new("CompositorNodeGroup", "ZZZ LUT Library")
ln.node_tree = lib
ln.width = 240
g.links.new(I["LUT"], ln.inputs["LUT"])
info = None
for k in ("CompositorNodeImageInfo", "CompositorNodeImageCoordinates"):
    try:
        info = b.new(k, "LUT size")
        break
    except Exception:
        info = None
Nsock = 64.0
if info:
    g.links.new(ln.outputs["Image"], info.inputs[0])
    dim = next((o for o in info.outputs if "Dimension" in o.name or "Resolution" in o.name or "Size" in o.name), None)
    if dim:
        Nsock = b.sepxyz(dim, "N = height")[1]

b.new_frame("LUT UV", rows=8, color=(0.15, 0.2, 0.25))
r, gg, bl = b.sepxyz(s)
nm1 = b.m("SUBTRACT", Nsock, 1.0, label="N - 1")
nn = b.m("MULTIPLY", Nsock, Nsock, label="N * N")
z = b.m("MULTIPLY", bl, nm1, label="z = b * (N-1)")
shift = b.m("FLOOR", z, label="slice")
u = b.m("ADD", b.m("DIVIDE", b.m("ADD", b.m("MULTIPLY", r, nm1), 0.5), nn), b.m("DIVIDE", shift, Nsock), label="u")
v = b.m("DIVIDE", b.m("ADD", b.m("MULTIPLY", gg, nm1), 0.5), Nsock, label="v")
uv0 = b.xyz(u, v, 1.0, label="UV slice (z = 1: Map UV alpha)")
uv1 = b.xyz(b.m("ADD", u, b.m("DIVIDE", 1.0, Nsock)), v, 1.0, label="UV next slice")

b.new_frame("Sample", rows=2, color=(0.2, 0.22, 0.12), colw=260)
m0 = b.new("CompositorNodeMapUV", "LUT slice")
m1 = b.new("CompositorNodeMapUV", "LUT next slice")
interp = None
for m, uv in ((m0, uv0), (m1, uv1)):
    g.links.new(ln.outputs["Image"], m.inputs["Image"])
    b.put(m.inputs["UV"], uv)
    interp = menu(m.inputs["Interpolation"], "Bilinear", "BILINEAR", "Linear")
    menu(m.inputs["Extension X"], "Extend", "EXTEND", "Clip")
    menu(m.inputs["Extension Y"], "Extend", "EXTEND", "Clip")

b.new_frame(None, rows=4, color=(0.15, 0.2, 0.25))
lut = b.mixc(b.m("SUBTRACT", z, shift), m0.outputs["Image"], m1.outputs["Image"], label="LUT colour")
lin = b.v("POWER", b.v("DIVIDE", b.v("ADD", lut, (0.055, 0.055, 0.055)), (1.055, 1.055, 1.055)), (2.4, 2.4, 2.4), label="linear")
lin = b.v("ADD", lin, hdr, label="LUT + HDR rest")

b.new_frame("Tone", rows=7, color=(0.25, 0.15, 0.12))
sat = b.v("MINIMUM", b.v("MAXIMUM", lin, (0.0, 0.0, 0.0)), (1.0, 1.0, 1.0))
gc = b.mixc(I["Invert"], lin, b.v("SUBTRACT", (1.0, 1.0, 1.0), sat), label="invert blend")
lum = b.sat(b.m("MULTIPLY", b.m("SUBTRACT", b.v("DOT_PRODUCT", gc, (0.2126729, 0.7151522, 0.072175)), I["Tint Lum Min"]), I["Tint Lum Scale"]))
tint = b.mixc(lum, I["Tint Dark"], I["Tint Bright"], label="tint by luminance")
gc = b.mixc(I["Tint Amount"], gc, tint, label="tint amount")

b.new_frame("Mix", rows=4, color=(0.2, 0.2, 0.2))
f = b.m("MULTIPLY", b.m("MULTIPLY", I["Mask"], I["Mix"], clamp=True), b.switch("FLOAT", I["On"], 0.0, 1.0, "LUT grade on/off"))
delta = b.v("SUBTRACT", gc, I["Graded Part"], label="grade(X) - X")
g.links.new(b.v("MULTIPLY_ADD", delta, b.xyz(f, f, f), I["Image"], label="graded"), go.inputs["Image"])
organize(g, b, go)

V = "NodeSocketVector"
tp = comp_group("ZZZ Hair Shadow Tap")
sock(tp, "Pack", "INPUT", V, (0.0, 0.0, 0.0))
sock(tp, "Offset", "INPUT", V, (0.0, 0.0, 0.0))
sock(tp, "Direction", "INPUT", V, (0.0, 0.0, 0.0))
sock(tp, "AA Radius", "INPUT", F, 0.75)
sock(tp, "Depth", "INPUT", F, 0.0)
sock(tp, "Threshold", "INPUT", F, 0.005)
sock(tp, "Fade", "INPUT", F, 0.2)
sock(tp, "Occlusion", "OUTPUT", F)
tpi = tp.nodes.new("NodeGroupInput")
tpo = tp.nodes.new("NodeGroupOutput")
tpb = B(tp, 0, 400)
T = tpi.outputs
tpb.new_frame("Sample", rows=4, color=(0.15, 0.2, 0.25), colw=260)
dsp = tpb.new("CompositorNodeDisplace", "Displace")
tp.links.new(T["Pack"], dsp.inputs["Image"])
tpb.put(dsp.inputs["Displacement"], tpb.v("ADD", tpb.v("SCALE", T["Direction"], scale=T["AA Radius"]), T["Offset"]))
menu(dsp.inputs["Extension X"], "Extend", "EXTEND", "Clip")
menu(dsp.inputs["Extension Y"], "Extend", "EXTEND", "Clip")
doff, foff, ooff = tpb.sepxyz(dsp.outputs["Image"])
tpb.new_frame("Occlusion", rows=4, color=(0.25, 0.15, 0.12))
lit = tpb.m("DIVIDE", tpb.m("MULTIPLY", tpb.m("SUBTRACT", doff, tpb.m("SUBTRACT", T["Depth"], T["Threshold"])), 50.0), T["Fade"], clamp=True)
tp.links.new(tpb.m("MULTIPLY", tpb.m("MULTIPLY", tpb.m("SUBTRACT", 1.0, lit), tpb.m("SUBTRACT", 1.0, foff)), ooff, clamp=True), tpo.inputs["Occlusion"])
organize(tp, tpb, tpo)

h = comp_group(HS)
sock(h, "Image", "INPUT", C, (0.0, 0.0, 0.0))
sock(h, "Depth", "INPUT", F, 0.0)
sock(h, "Face", "INPUT", F, 0.0)
sock(h, "Offset", "INPUT", C, (0.0, 0.0, 0.0))
sock(h, "Occluder", "INPUT", F, 1.0)
sock(h, "Threshold", "INPUT", F, 0.005, lo=0.0, hi=0.05)
sock(h, "Fade", "INPUT", F, 0.2, lo=0.01, hi=2.0)
sock(h, "Tint", "INPUT", C, (0.80, 0.69, 0.72))
sock(h, "AA Radius", "INPUT", F, 0.75, lo=0.0, hi=3.0)
sock(h, "Edge Blur", "INPUT", F, 1.0, lo=0.0, hi=8.0)
sock(h, "Image", "OUTPUT", C)
hgi = h.nodes.new("NodeGroupInput")
hgo = h.nodes.new("NodeGroupOutput")
set_loc(hgi, -350, -200)
hb = B(h, 0, 400)
H = hgi.outputs
hb.new_frame("Offset", rows=6, color=(0.25, 0.2, 0.12))
info = hb.new("CompositorNodeImageInfo", "Image size")
h.links.new(H["Image"], info.inputs[0])
dim = next(o for o in info.outputs if "Dimension" in o.name or "Resolution" in o.name or "Size" in o.name)
kpx = hb.m("MULTIPLY", hb.sepxyz(dim)[1], 0.5, label="pixels per screen unit")
ofx, ofy, _ = hb.sepxyz(H["Offset"])
disp = hb.xyz(hb.m("MULTIPLY", hb.m("MULTIPLY", ofx, kpx), -1.0), hb.m("MULTIPLY", hb.m("MULTIPLY", ofy, kpx), -1.0), 0.0, label="offset (px, Displace samples at p - d)")
TAPS = [(0.0, 0.0), (0.7071, 0.7071), (-0.7071, 0.7071), (0.7071, -0.7071), (-0.7071, -0.7071)]
pack = hb.xyz(H["Depth"], H["Face"], H["Occluder"])
hb.new_frame("Taps", rows=5, color=(0.15, 0.2, 0.25), colw=260)
taps = []
for i, (tx, ty) in enumerate(TAPS):
    tn = hb.new("CompositorNodeGroup", "Tap %d" % (i + 1))
    tn.node_tree = tp
    h.links.new(pack, tn.inputs["Pack"])
    h.links.new(disp, tn.inputs["Offset"])
    tn.inputs["Direction"].default_value = (tx, ty, 0.0)
    for k in ("AA Radius", "Depth", "Threshold", "Fade"):
        h.links.new(H[k], tn.inputs[k])
    taps.append(tn.outputs["Occlusion"])
hb.new_frame("Average", rows=5, color=(0.25, 0.15, 0.12))
acc = taps[0]
for t in taps[1:]:
    acc = hb.m("ADD", acc, t)
avg = hb.m("MULTIPLY", acc, 1.0 / len(taps), label="anti-aliased occlusion")
hb.new_frame("Soften", rows=4, color=(0.25, 0.15, 0.12))
bl = hb.new("CompositorNodeBlur", "Edge blur")
h.links.new(avg, bl.inputs["Image"])
hb.put(bl.inputs["Size"], hb.xyz(H["Edge Blur"], H["Edge Blur"], 0.0))
shad = hb.m("MULTIPLY", hb.sepxyz(bl.outputs["Image"])[0], H["Face"], clamp=True, label="hair shadow")
hb.new_frame("Apply", rows=2, color=(0.2, 0.2, 0.2))
h.links.new(hb.v("MULTIPLY", H["Image"], hb.mixc(shad, (1.0, 1.0, 1.0), H["Tint"])), hgo.inputs["Image"])
organize(h, hb, hgo)

rt = comp_group("ZZZ Rim Screen Tap")
sock(rt, "Pack", "INPUT", V, (0.0, 0.0, 0.0))
sock(rt, "Offset", "INPUT", V, (0.0, 0.0, 0.0))
sock(rt, "Offset Far", "INPUT", V, (0.0, 0.0, 0.0))
sock(rt, "Depth", "INPUT", F, 0.0)
sock(rt, "Threshold", "INPUT", F, 0.1)
sock(rt, "Hardness", "INPUT", F, 0.01)
sock(rt, "Edge", "OUTPUT", F)
rti = rt.nodes.new("NodeGroupInput")
rto = rt.nodes.new("NodeGroupOutput")
rtb = B(rt, 0, 400)
R = rti.outputs
rtb.new_frame("Sample", rows=6, color=(0.15, 0.2, 0.25), colw=260)
looks = []
for k_, lab in (("Offset", "Displace (rim width)"), ("Offset Far", "Displace (past an outline)")):
    rd = rtb.new("CompositorNodeDisplace", lab)
    rt.links.new(R["Pack"], rd.inputs["Image"])
    rt.links.new(R[k_], rd.inputs["Displacement"])
    menu(rd.inputs["Extension X"], "Extend", "EXTEND", "Clip")
    menu(rd.inputs["Extension Y"], "Extend", "EXTEND", "Clip")
    looks.append(rtb.sepxyz(rd.outputs["Image"]))
rtb.new_frame("Edge", rows=6, color=(0.25, 0.15, 0.12))
eds = []
for zoff, soff, _ in looks:
    jump = rtb.m("SUBTRACT", zoff, R["Depth"], label="depth jump (m)")
    eds.append(rtb.m("DIVIDE", rtb.m("SUBTRACT", jump, R["Threshold"]), rtb.m("MAXIMUM", R["Hardness"], 0.0001), clamp=True,
                     label="behind by more than Threshold"))
near_s = looks[0][1]
is_ol = rtb.m("MULTIPLY", rtb.m("GREATER_THAN", near_s, 0.25), rtb.m("LESS_THAN", near_s, 0.75), label="first sample is an outline")
rt.links.new(rtb.m("MAXIMUM", eds[0], rtb.m("MULTIPLY", eds[1], is_ol)), rto.inputs["Edge"])
organize(rt, rtb, rto)

rg = comp_group(RIM)
sock(rg, "Image", "INPUT", C, (0.0, 0.0, 0.0))
sock(rg, "Depth", "INPUT", F, 0.0)
sock(rg, "Rim", "INPUT", C, (0.0, 0.0, 0.0))
sock(rg, "Weight", "INPUT", F, 0.0)
sock(rg, "Strength", "INPUT", F, 1.0, lo=0.0, hi=8.0)
sock(rg, "Color", "INPUT", C, (1.0, 1.0, 1.0))
sock(rg, "Width", "INPUT", F, 0.3, lo=0.0, hi=5.0)
sock(rg, "Threshold", "INPUT", F, 0.09, lo=0.0, hi=2.0)
sock(rg, "Hardness", "INPUT", F, 0.005, lo=0.0001, hi=0.5)
sock(rg, "Image", "OUTPUT", C)
rgi = rg.nodes.new("NodeGroupInput")
rgo = rg.nodes.new("NodeGroupOutput")
set_loc(rgi, -350, -200)
rb = B(rg, 0, 400)
RG = rgi.outputs
rb.new_frame("Offset", rows=8, color=(0.25, 0.2, 0.12))
rinfo = rb.new("CompositorNodeImageInfo", "Image size")
rg.links.new(RG["Image"], rinfo.inputs[0])
rdim = next(o for o in rinfo.outputs if "Dimension" in o.name or "Resolution" in o.name or "Size" in o.name)
rkpx = rb.m("MULTIPLY", rb.sepxyz(rdim)[1], 0.5, label="pixels per screen unit")
rvx, rvy, rbody = rb.sepxyz(RG["Rim"])
px = rb.m("MULTIPLY", rkpx, RG["Width"], label="Width (cm) in pixels")
ox = rb.m("MULTIPLY", rvx, px, label="view normal xy x width (Zhihu 365339160)")
oy = rb.m("MULTIPLY", rvy, px)
olen = rb.m("MAXIMUM", rb.m("SQRT", rb.m("ADD", rb.m("MULTIPLY", ox, ox), rb.m("MULTIPLY", oy, oy))), 0.0001)
tx = rb.m("DIVIDE", rb.m("MULTIPLY", oy, -1.0), olen)
ty = rb.m("DIVIDE", ox, olen)
rpack = rb.xyz(RG["Depth"], rbody, 0.0)
rb.new_frame("Taps (along the edge, anti-aliased)", rows=6, color=(0.15, 0.2, 0.25), colw=260)
edges = []
for i, s_ in enumerate((0.0, 0.6, -0.6)):
    tn_ = rb.new("CompositorNodeGroup", "Rim tap %d" % (i + 1))
    tn_.node_tree = rt
    nx_ = rb.m("MULTIPLY_ADD", tx, s_, ox)
    ny_ = rb.m("MULTIPLY_ADD", ty, s_, oy)
    d_ = rb.xyz(rb.m("MULTIPLY", nx_, -1.0), rb.m("MULTIPLY", ny_, -1.0), 0.0, label="Displace samples at p - d")
    d2_ = rb.xyz(rb.m("MULTIPLY", nx_, -2.0), rb.m("MULTIPLY", ny_, -2.0), 0.0, label="twice as far (past an outline)")
    rg.links.new(rpack, tn_.inputs["Pack"])
    rg.links.new(d_, tn_.inputs["Offset"])
    rg.links.new(d2_, tn_.inputs["Offset Far"])
    for k in ("Depth", "Threshold", "Hardness"):
        rg.links.new(RG[k], tn_.inputs[k])
    edges.append(tn_.outputs["Edge"])
rb.new_frame("Rim", rows=6, color=(0.25, 0.15, 0.12))
eacc = rb.m("ADD", rb.m("ADD", edges[0], edges[1]), edges[2])
surf = rb.m("GREATER_THAN", rbody, 0.75, label="character surface (not outline)")
rim = rb.m("MULTIPLY", rb.m("MULTIPLY", eacc, 1.0 / 3.0), rb.m("MULTIPLY", rb.m("MULTIPLY", RG["Weight"], RG["Strength"]), surf),
           label="hard rim")
rb.new_frame("Colour (lifted pixel colour x Color, added)", rows=6, color=(0.25, 0.25, 0.12))
cr_, cg_, cb_ = rb.sepxyz(RG["Image"])
lift = rb.xyz(rb.sat(rb.m("MULTIPLY_ADD", cr_, 5.0, 0.3)), rb.sat(rb.m("MULTIPLY_ADD", cg_, 5.0, 0.3)),
              rb.sat(rb.m("MULTIPLY_ADD", cb_, 5.0, 0.3)))
add_ = rb.v("SCALE", rb.v("MULTIPLY", lift, RG["Color"]), scale=rim)
rg.links.new(rb.v("ADD", RG["Image"], add_), rgo.inputs["Image"])
organize(rg, rb, rgo)

BLOOM = "ZZZ Bloom"
BLOOM_H = 192.0
LEVELS = (("L0", 1.41, 0.30), ("L1", 4.79, 0.30), ("L2", 14.48, 0.26), ("L3", 45.2, 0.15))
PRESETS = (("In-world", 1.0, 1.0), ("Menu", 0.8, 1.3))
bg = comp_group(BLOOM)
sock(bg, "Image", "INPUT", C, (0.0, 0.0, 0.0))
sock(bg, "Bloom", "INPUT", "NodeSocketBool", False)
sock(bg, "Preset", "INPUT", M)
sock(bg, "Threshold", "INPUT", F, 0.45, lo=0.0, hi=4.0)
sock(bg, "Strength", "INPUT", F, 1.0, lo=0.0, hi=4.0)
sock(bg, "Source", "INPUT", F, 1.0, lo=0.0, hi=1.0)
sock(bg, "Image", "OUTPUT", C)
bgi = bg.nodes.new("NodeGroupInput")
bgo = bg.nodes.new("NodeGroupOutput")
set_loc(bgi, -350, -200)
bb = B(bg, 0, 400)
BI = bgi.outputs
bb.new_frame("Preset", rows=4, color=(0.2, 0.22, 0.12), colw=260)
ms = bb.new("GeometryNodeMenuSwitch", "Preset (I, S)", data_type="VECTOR")
ms.enum_items.clear()
for p in PRESETS:
    ms.enum_items.new(p[0])
bg.links.new(BI["Preset"], ms.inputs["Menu"])
for i, p in enumerate(PRESETS):
    bb.put(ms.inputs[i + 1], (p[1], p[2], 0.0))
pi, ps, _ = bb.sepxyz(ms.outputs[0])
pv = {"I": pi, "S": ps}
bb.new_frame("Downscale", rows=4, color=(0.15, 0.2, 0.25))
binfo = bb.new("CompositorNodeImageInfo", "Image size")
bg.links.new(BI["Image"], binfo.inputs[0])
bdim = next(o for o in binfo.outputs if "Dimension" in o.name or "Resolution" in o.name)
bh = bb.m("MAXIMUM", bb.sepxyz(bdim)[1], 1.0, label="image height")
down = bb.m("DIVIDE", BLOOM_H, bh, label="192 / height")
sd = bb.new("CompositorNodeScale", "Down to 192 px")
bg.links.new(bb.v("SCALE", BI["Image"], scale=BI["Source"], label="own pixels"), sd.inputs["Image"])
menu(sd.inputs["Type"], "Relative", "RELATIVE")
bb.put(sd.inputs["X"], down)
bb.put(sd.inputs["Y"], down)
bb.new_frame("Bright Pass", rows=4, color=(0.25, 0.2, 0.15))
T = BI["Threshold"]
bright = bb.v("SCALE", bb.v("MAXIMUM", bb.v("SUBTRACT", sd.outputs["Image"], bb.xyz(T, T, T)), (0.0, 0.0, 0.0)), scale=pv["I"], label="bright")
blurred = {}
src = bright
for name, sigma, w in LEVELS:
    bb.new_frame("%s Blur" % name, rows=2, color=(0.15, 0.2, 0.25))
    bn = bb.new("CompositorNodeBlur", name + " blur")
    bg.links.new(src, bn.inputs["Image"])
    menu(bn.inputs["Type"], "Gaussian", "GAUSS")
    bb.put(bn.inputs["Size"], (3.0 * sigma, 3.0 * sigma))
    blurred[name] = bn.outputs["Image"]
    if name == "L0":
        src = bn.outputs["Image"]
bb.new_frame("Levels", rows=4, color=(0.25, 0.25, 0.12))
mix = None
for name, sigma, w in LEVELS:
    term = bb.v("SCALE", blurred[name], scale=w)
    mix = term if mix is None else bb.v("ADD", mix, term)
bb.new_frame("Knee", rows=10, color=(0.25, 0.15, 0.12))
chans = []
for c in bb.sepxyz(mix):
    kn = bb.m("SUBTRACT", bb.m("MULTIPLY", bb.m("POWER", bb.m("MAXIMUM", c, 0.0), 1.0 / 3.0), 1.4938016), 0.7)
    chans.append(bb.mixf(bb.m("GREATER_THAN", c, 0.29999), c, kn))
knee = bb.v("SCALE", bb.xyz(*chans), scale=bb.m("MULTIPLY", pv["S"], BI["Strength"]), label="bloom")
bb.new_frame("Add", rows=4, color=(0.2, 0.2, 0.2))
su = bb.new("CompositorNodeScale", "Up to image size")
bg.links.new(knee, su.inputs["Image"])
menu(su.inputs["Type"], "Relative", "RELATIVE")
up = bb.m("DIVIDE", bh, BLOOM_H, label="height / 192")
bb.put(su.inputs["X"], up)
bb.put(su.inputs["Y"], up)
added = bb.v("ADD", BI["Image"], su.outputs["Image"], label="image + bloom")
bg.links.new(bb.switch("RGBA", BI["Bloom"], BI["Image"], added, "Bloom on/off"), bgo.inputs["Image"])
organize(bg, bb, bgo)

TONE = "ZZZ Game Tonemap"
TONE_DIR = os.path.join(DATA, "tonemap")
TONE_NAMES = {"21518": "In-world 21518", "23066": "In-world 23066", "73133": "Obsidian street 73133"}
tluts = []
for f in sorted(os.listdir(TONE_DIR)) if os.path.isdir(TONE_DIR) else []:
    if f.lower().endswith(".exr"):
        key = os.path.splitext(f)[0].split("_")[-1]
        img = bpy.data.images.load(os.path.join(TONE_DIR, f), check_existing=True)
        img.colorspace_settings.name = "Non-Color"
        tluts.append((TONE_NAMES.get(key, "Capture " + key), img))
tg = comp_group(TONE)
sock(tg, "Image", "INPUT", C, (0.0, 0.0, 0.0))
sock(tg, "Tonemap", "INPUT", "NodeSocketBool", False)
sock(tg, "LUT", "INPUT", M)
sock(tg, "Exposure", "INPUT", F, 1.0, lo=0.0, hi=8.0)
sock(tg, "Source", "INPUT", F, 1.0, lo=0.0, hi=1.0)
sock(tg, "Image", "OUTPUT", C)
tgi = tg.nodes.new("NodeGroupInput")
tgo = tg.nodes.new("NodeGroupOutput")
set_loc(tgi, -350, -200)
tb = B(tg, 0, 400)
TI = tgi.outputs
tb.new_frame("LogC", rows=6, color=(0.25, 0.2, 0.15))
xe = tb.v("MAXIMUM", tb.v("SCALE", TI["Image"], scale=TI["Exposure"]), (0.0, 0.0, 0.0))
lc = []
for c in tb.sepxyz(xe):
    lc.append(tb.m("MULTIPLY_ADD", tb.m("LOGARITHM", tb.m("MULTIPLY_ADD", c, 5.5555558, 0.047996), 2.0), 0.0734998, 0.386036, clamp=True))
tb.new_frame("LUT", rows=8, color=(0.2, 0.22, 0.12), colw=260)
tims = [tb.new("CompositorNodeImage", n, image=img) for n, img in tluts]
tms = tb.new("GeometryNodeMenuSwitch", "LUT menu", data_type="RGBA")
tms.enum_items.clear()
for n, img in tluts:
    tms.enum_items.new(n)
for (n, img), im in zip(tluts, tims):
    tg.links.new(im.outputs["Image"], tms.inputs[n])
tg.links.new(TI["LUT"], tms.inputs["Menu"])
tb.new_frame("LUT UV", rows=8, color=(0.15, 0.2, 0.25))
N = 32.0
z = tb.m("MULTIPLY", lc[2], N - 1.0, label="z = b * 31")
sh = tb.m("FLOOR", z, label="slice")
tu = tb.m("ADD", tb.m("DIVIDE", tb.m("ADD", tb.m("MULTIPLY", lc[0], N - 1.0), 0.5), N * N), tb.m("DIVIDE", sh, N), label="u")
tv = tb.m("SUBTRACT", 1.0, tb.m("DIVIDE", tb.m("ADD", tb.m("MULTIPLY", lc[1], N - 1.0), 0.5), N), label="v (flipped)")
tuv0 = tb.xyz(tu, tv, 1.0)
tuv1 = tb.xyz(tb.m("ADD", tu, 1.0 / N), tv, 1.0)
tb.new_frame("Sample", rows=4, color=(0.2, 0.22, 0.12), colw=260)
outs = []
for uv in (tuv0, tuv1):
    mp = tb.new("CompositorNodeMapUV", "LUT slice")
    tg.links.new(tms.outputs["Output"], mp.inputs["Image"])
    tb.put(mp.inputs["UV"], uv)
    menu(mp.inputs["Interpolation"], "Bilinear", "BILINEAR", "Linear")
    menu(mp.inputs["Extension X"], "Extend", "EXTEND", "Clip")
    menu(mp.inputs["Extension Y"], "Extend", "EXTEND", "Clip")
    outs.append(mp.outputs["Image"])
toned = tb.mixc(tb.m("SUBTRACT", z, sh), outs[0], outs[1], label="tonemapped (linear, 0-1)")
toned = tb.mixc(TI["Source"], TI["Image"], toned, label="own pixels")
tg.links.new(tb.switch("RGBA", TI["Tonemap"], TI["Image"], toned, "Tonemap on/off"), tgo.inputs["Image"])
organize(tg, tb, tgo)

ex = comp_group(EXACT)
for n_, t_ in (("Image", C), ("X", C), ("Transparent", C), ("Fringe", F), ("Hair", F)):
    sock(ex, n_, "INPUT", t_, 0.0 if t_ == F else (0.0, 0.0, 0.0))
sock(ex, "Blurred Passes", "INPUT", "NodeSocketBool", False)
for n_ in ("Image", "X"):
    sock(ex, n_, "OUTPUT", C)
exi = ex.nodes.new("NodeGroupInput")
exo = ex.nodes.new("NodeGroupOutput")
set_loc(exi, -350, -200)
eb = B(ex, 0, 400)
E = exi.outputs
eb.new_frame("Eyes Behind The Hair", rows=6, color=(0.15, 0.2, 0.25))
tsep = eb.new("CompositorNodeSeparateColor", "alpha of the copy")
ex.links.new(E["Transparent"], tsep.inputs[0])
ta = tsep.outputs["Alpha"]
there = eb.m("DIVIDE", ta, THROUGH, clamp=True, label="eye is here")
eye = eb.v("SCALE", E["Transparent"], scale=eb.m("DIVIDE", 1.0, eb.m("MAXIMUM", ta, 0.0001)), label="eye colour")
eb.new_frame("Solid Hair", rows=6, color=(0.2, 0.22, 0.12))
rest = eb.m("DIVIDE", 1.0, eb.m("MAXIMUM", eb.m("SUBTRACT", 1.0, ta), 0.0005))
glow = eb.v("SUBTRACT", eb.v("SCALE", eb.v("SUBTRACT", E["Image"], E["Transparent"]), scale=rest), E["X"], label="glow on the hair")
tol = eb.m("MULTIPLY", rest, 0.001, label="rounding of the passes")
tolv = eb.xyz(tol, tol, tol)
glow = eb.v("SUBTRACT", glow, eb.v("MINIMUM", eb.v("MAXIMUM", glow, eb.v("SCALE", tolv, scale=-1.0)), tolv), label="without rounding")
solid = eb.v("ADD", E["X"], glow, label="hair")
eb.new_frame("Hair x a + Eye x (1 - a)", rows=5, color=(0.25, 0.2, 0.12))
on = E["Hair"]
w = eb.m("MULTIPLY", E["Fringe"], there, clamp=True, label="1 - hair alpha")
clean = eb.mixc(on, E["Image"], eb.mixc(w, solid, eye))
eb.new_frame("When Every Pass Is Blurred (Jitter Camera)", rows=5, color=(0.15, 0.2, 0.25))
part = eb.m("MULTIPLY", eb.m("SUBTRACT", eb.m("MULTIPLY", on, THROUGH), E["Fringe"]), there, label="hair put back")
mixed = eb.v("MAXIMUM", eb.v("ADD", E["Image"], eb.v("SCALE", eb.v("SUBTRACT", E["X"], eye), scale=part)), (0.0, 0.0, 0.0), label="without dividing")
ex.links.new(eb.switch("RGBA", E["Blurred Passes"], clean, mixed, "Blurred Passes"), exo.inputs["Image"])
ex.links.new(eb.mixc(eb.m("MULTIPLY", on, w), E["X"], eye), exo.inputs["X"])
organize(ex, eb, exo)

pg = comp_group(SHARP)
for n_ in ("Image", "X", "Transparent", "Rim"):
    sock(pg, n_, "INPUT", C, (0.0, 0.0, 0.0))
sock(pg, "Depth of Field", "INPUT", "NodeSocketBool", False)
sock(pg, "Image", "OUTPUT", C)
pgi = pg.nodes.new("NodeGroupInput")
pgo = pg.nodes.new("NodeGroupOutput")
set_loc(pgi, -350, -200)
pb = B(pg, 0, 400)
P = pgi.outputs
pb.new_frame("Model Mask", rows=5, color=(0.15, 0.2, 0.25))
here = pb.m("MULTIPLY", pb.sepxyz(P["Rim"])[2], 2.0, clamp=True, label="surface or outline")
psep = pb.new("CompositorNodeSeparateColor", "blended parts")
pg.links.new(P["Transparent"], psep.inputs[0])
see = pb.m("SUBTRACT", 1.0, psep.outputs["Alpha"], clamp=True, label="seen past them")
pb.new_frame("The Model Before The Camera Blur", rows=6, color=(0.25, 0.2, 0.12))
body = pb.v("ADD", pb.v("SCALE", P["X"], scale=see), pb.v("SCALE", P["Transparent"], scale=here), label="solid + blended")
rest = pb.v("SCALE", P["Image"], scale=pb.m("SUBTRACT", 1.0, here), label="no model here")
pb.new_frame("Only With Depth Of Field", rows=4, color=(0.2, 0.2, 0.2))
pg.links.new(pb.switch("RGBA", P["Depth of Field"], P["Image"], pb.v("ADD", body, rest, label="sharp picture"), "Depth of Field"), pgo.inputs["Image"])
organize(pg, pb, pgo)


def scale_by(b, tree, img, factor, label, kind="Bilinear"):
    sn = b.new("CompositorNodeScale", label)
    tree.links.new(img, sn.inputs["Image"])
    menu(sn.inputs["Type"], "Relative", "RELATIVE")
    b.put(sn.inputs["X"], factor)
    b.put(sn.inputs["Y"], factor)
    menu(sn.inputs["Interpolation"], kind, kind.upper())
    menu(sn.inputs["Extension X"], "Extend", "EXTEND")
    menu(sn.inputs["Extension Y"], "Extend", "EXTEND")
    return sn.outputs["Image"]


NEARBY = "ZZZ Darkest Nearby"
fg = comp_group(FOCUS)
for n_ in ("Image", "Sharp", "Blurred"):
    sock(fg, n_, "INPUT", C, (0.0, 0.0, 0.0))
sock(fg, "Depth", "INPUT", F, 1.0)
sock(fg, "Focus Distance", "INPUT", F, 1.0, lo=0.0)
sock(fg, "Blur Size", "INPUT", F, 0.0, lo=0.0)
sock(fg, "Depth of Field", "INPUT", "NodeSocketBool", False)
sock(fg, "Image", "OUTPUT", C)
fgi = fg.nodes.new("NodeGroupInput")
fgo = fg.nodes.new("NodeGroupOutput")
set_loc(fgi, -350, -200)
fb = B(fg, 0, 400)
FI = fgi.outputs
fb.new_frame("What The Effects Changed", rows=3, color=(0.15, 0.2, 0.25))
diff = fb.v("SUBTRACT", FI["Image"], FI["Sharp"], label="difference")
fb.new_frame("The Camera's Own Blur, At Half Size", rows=4, color=(0.25, 0.2, 0.12))
fn = fb.new("CompositorNodeDefocus", "camera blur")
fn.name = FOCUS
fn.use_zbuffer = True
fn.mute = True
fg.links.new(scale_by(fb, fg, diff, 0.5, "half size"), fn.inputs["Image"])
fg.links.new(scale_by(fb, fg, FI["Depth"], 0.5, "half size depth", "Nearest"), fn.inputs["Z"])
soft = scale_by(fb, fg, fn.outputs["Image"], 2.0, "full size")
fb.new_frame("Full Detail Where The Picture Is In Focus", rows=6, color=(0.15, 0.2, 0.25))
finfo = fb.new("CompositorNodeImageInfo", "picture size")
fg.links.new(FI["Image"], finfo.inputs[0])
fdim = next(o for o in finfo.outputs if "Dimension" in o.name or "Resolution" in o.name or "Size" in o.name)
off_ = fb.m("ABSOLUTE", fb.m("SUBTRACT", 1.0, fb.m("DIVIDE", FI["Focus Distance"], fb.m("MAXIMUM", FI["Depth"], 1e-4))), label="out of focus")
fpx = fb.m("MULTIPLY", fb.m("MULTIPLY", off_, FI["Blur Size"]), fb.sepxyz(fdim)[1], label="blur radius (px)")
far_ = fb.m("DIVIDE", fb.m("SUBTRACT", fpx, 0.75), 1.25, clamp=True, label="blurred part")
left = fb.v("MINIMUM", fb.v("DIVIDE", FI["Blurred"], fb.v("MAXIMUM", FI["Sharp"], (1e-4, 1e-4, 1e-4))), (1.0, 1.0, 1.0), label="what is left here")
soft = fb.mixv(far_, fb.v("MULTIPLY", diff, left, label="in focus"), soft)
fb.new_frame("No Darker Than The Effects Are Nearby", rows=6, color=(0.22, 0.15, 0.2))
tiny = (1e-3, 1e-3, 1e-3)
kept_ = fb.sepxyz(fb.v("DIVIDE", fb.v("ADD", FI["Image"], tiny), fb.v("ADD", FI["Sharp"], tiny), label="kept by the effects"))
dark_ = fb.m("SUBTRACT", 1.0, fb.m("MINIMUM", fb.m("MINIMUM", kept_[0], kept_[1]), kept_[2]), clamp=True, label="darkened by")
reach = fb.m("MINIMUM", fb.m("MAXIMUM", fb.m("MULTIPLY", FI["Blur Size"], fb.m("MULTIPLY", fb.sepxyz(fdim)[1], 0.5)), 2.0), 50.0, label="reach (half px)")
grow = fb.new("CompositorNodeDilateErode", "darkest nearby")
grow.name = NEARBY
grow.mute = True
fg.links.new(scale_by(fb, fg, dark_, 0.5, "half size"), grow.inputs["Mask"])
fb.put(grow.inputs["Size"], reach)
menu(grow.inputs["Type"], "Steps", "Step", "STEP")
least = fb.m("SUBTRACT", 1.0, scale_by(fb, fg, grow.outputs["Mask"], 2.0, "full size"), clamp=True, label="least that stays")
fb.new_frame("Added To The Blurred Picture", rows=4, color=(0.25, 0.15, 0.12))
both = fb.v("MAXIMUM", fb.v("ADD", FI["Blurred"], soft), fb.v("SCALE", FI["Blurred"], scale=least), label="blurred together")
fg.links.new(fb.switch("RGBA", FI["Depth of Field"], FI["Image"], both, "Depth of Field"), fgo.inputs["Image"])
organize(fg, fb, fgo)

t = comp_group(COMP)
if t.animation_data:
    for d in list(t.animation_data.drivers):
        t.animation_data.drivers.remove(d)
sock(t, "Image", "INPUT", C, (0.0, 0.0, 0.0))
sock(t, "Image", "OUTPUT", C)
b2 = B(t, 0, 300)
b2.new_frame("", rows=2, color=(0.2, 0.2, 0.2), colw=300)
pic = b2.new("NodeGroupInput").outputs["Image"]
rl = b2.new("CompositorNodeRLayers")
rl.scene = sc
rl.layer = vl.name
xp = b2.v("ADD", rl.outputs["Diffuse Direct"], rl.outputs["zzz_ambient"], label="X = Diffuse Direct + zzz_ambient")
b2.new_frame("Sharp Image", rows=1, color=(0.2, 0.22, 0.12), colw=320)
pn = b2.new("CompositorNodeGroup", SHARP)
pn.node_tree = pg
pn.name = SHARP
pn.width = 260
for a_, b_ in ((pic, "Image"), (xp, "X"), (rl.outputs["Transparent"], "Transparent"), (rl.outputs["zzz_rim"], "Rim")):
    t.links.new(a_, pn.inputs[b_])
b2.new_frame("See Through", rows=2, color=(0.15, 0.2, 0.25), colw=320)
en = b2.new("CompositorNodeGroup", EXACT)
en.node_tree = ex
en.name = EXACT
en.width = 260
for a_, b_ in ((pn.outputs["Image"], "Image"), (xp, "X"), (rl.outputs["Transparent"], "Transparent"), (rl.outputs["zzz_st_hair"], "Fringe"),
               (rl.outputs["zzz_st_front"], "Hair")):
    t.links.new(a_, en.inputs[b_])
b2.new_frame("Character Grade", rows=1, color=(0.15, 0.2, 0.25), colw=320)
gn = b2.new("CompositorNodeGroup", "ZZZ Character Grade")
gn.node_tree = g
gn.width = 300
t.links.new(en.outputs["Image"], gn.inputs["Image"])
t.links.new(en.outputs["X"], gn.inputs["Graded Part"])
t.links.new(rl.outputs["zzz_character"], gn.inputs["Mask"])
b2.new_frame("Hair Shadow", rows=1, color=(0.25, 0.2, 0.12), colw=320)
hn = b2.new("CompositorNodeGroup", HS)
hn.node_tree = h
hn.width = 300
t.links.new(gn.outputs["Image"], hn.inputs["Image"])
t.links.new(rl.outputs["Depth"], hn.inputs["Depth"])
t.links.new(rl.outputs["zzz_hs_face"], hn.inputs["Face"])
t.links.new(rl.outputs["zzz_hs_vec"], hn.inputs["Offset"])
t.links.new(rl.outputs["zzz_hs_occ"], hn.inputs["Occluder"])
b2.new_frame("Hard Rim", rows=1, color=(0.12, 0.15, 0.25), colw=320)
rn = b2.new("CompositorNodeGroup", RIM)
rn.node_tree = rg
rn.name = RIM
rn.width = 300
t.links.new(hn.outputs["Image"], rn.inputs["Image"])
t.links.new(rl.outputs["Depth"], rn.inputs["Depth"])
t.links.new(rl.outputs["zzz_rim"], rn.inputs["Rim"])
t.links.new(rl.outputs["zzz_rim_k"], rn.inputs["Weight"])
b2.new_frame("Depth Of Field", rows=1, color=(0.2, 0.22, 0.12), colw=320)
dn = b2.new("CompositorNodeGroup", FOCUS)
dn.node_tree = fg
dn.name = FOCUS
dn.width = 260
for a_, b_ in ((rn.outputs["Image"], "Image"), (pn.outputs["Image"], "Sharp"), (pic, "Blurred"), (rl.outputs["Depth"], "Depth")):
    t.links.new(a_, dn.inputs[b_])
b2.new_frame("Bloom", rows=1, color=(0.2, 0.22, 0.12), colw=320)
bln = b2.new("CompositorNodeGroup", BLOOM)
bln.node_tree = bg
bln.width = 300
t.links.new(dn.outputs["Image"], bln.inputs["Image"])
menu(bln.inputs["Preset"], "In-world")
b2.new_frame("Tonemap", rows=1, color=(0.25, 0.2, 0.15), colw=320)
tn = b2.new("CompositorNodeGroup", TONE)
tn.node_tree = tg
tn.width = 300
t.links.new(bln.outputs["Image"], tn.inputs["Image"])
if tluts:
    menu(tn.inputs["LUT"], TONE_NAMES["73133"], tluts[-1][0])
b2.new_frame("Keep Alpha", rows=2, color=(0.2, 0.2, 0.2), colw=260)
pa = b2.new("CompositorNodeSeparateColor", "Alpha before")
t.links.new(pic, pa.inputs[0])
sa = b2.new("CompositorNodeSetAlpha", "Alpha back")
menu(sa.inputs["Type"], "Replace Alpha", "REPLACE_ALPHA")
t.links.new(tn.outputs["Image"], sa.inputs["Image"])
t.links.new(pa.outputs["Alpha"], sa.inputs["Alpha"])
b2.new_frame("", rows=1)
o = b2.new("NodeGroupOutput")
t.links.new(sa.outputs["Image"], o.inputs["Image"])
organize(t, b2)
gn.inputs["LUT"].default_value = default
place_comp(sc, t)
if hasattr(sc.render, "compositor_precision"):
    sc.render.compositor_precision = "FULL"
for win in bpy.context.window_manager.windows:
    for area in win.screen.areas:
        if area.type == "VIEW_3D":
            area.spaces.active.shading.use_compositor = "ALWAYS"
result = {"luts": len(luts), "default": default, "skipped": skipped, "interp": interp,
          "size_node": info.bl_idname if info else None, "size_from_image": not isinstance(Nsock, float)}
