import os
import re

import bpy

BLOOM = "GI Bloom"
TONE = "GI Game Tonemap"
LUT_DIR = os.path.join(globals().get("DATA") or "", "shared", "luts")
BLOOM_WORK = 337.5
BLOOM_L0 = 2.591
BLOOM_LEVELS = (("L1", 85.0, 2.120, 0.30), ("L2", 50.0, 3.770, 0.26), ("L3", 20.0, 4.712, 0.15))
BLOOM_W0 = 0.30
BLOOM_PRESETS = (("In-world", 0.70, 2.5, 0.75), ("Menu", 0.80, 2.5, 0.75))
TONE_PRESETS = (("In-world", 1.041511, 1.0), ("Menu", 1.0, 0.0))
RIM = "GI Rim Screen"
ST = "GI See Through Screen"
AOV = "gi_see_through"
HEAD = "gi_head"
VEIL = "gi_veil"
OUTL = "gi_outline"
RIMV = "gi_rim"
RIMK = "gi_rim_k"
RIMZ = "gi_rim_z"
OWN = "gi_character"
SHARP = "GI Sharp Image"
FOCUS = "GI Depth Of Field"
SPREAD = (0.0,)
MARCH = (1.0, 2.0, 3.0, 4.0, 6.0, 9.0, 13.0, 19.0, 27.0)
EDGE_BLUR = 1.0
OCCLUDE = 0.03
OWN_OUTLINE = 0.05
HS = "GI Hair Shadow"
HST = "GI Hair Shadow Tap"
HSF, HSV, HSO = "gi_hs_face", "gi_hs_vec", "gi_hs_occ"
HSTI = "gi_hs_tint"
HS_TINT = (1.0, 1.0, 1.0)
COMP = "GI Compositor"
TAP = "GI Rim Screen Tap"
C, F, V, I = "NodeSocketColor", "NodeSocketFloat", "NodeSocketVector", "NodeSocketInt"


def comp_group(name):
    g = bpy.data.node_groups.get(name)
    if g:
        g.nodes.clear()
        g.interface.clear()
    else:
        g = bpy.data.node_groups.new(name, "CompositorNodeTree")
    return g


def menu(sock_, *names):
    for n in names:
        try:
            sock_.default_value = n
            return n
        except Exception:
            pass
    return None


def tap_group():
    g = comp_group(TAP)
    sock(g, "Pack", "INPUT", V, (0.0, 0.0, 0.0))
    sock(g, "Start", "INPUT", V, (0.0, 0.0, 0.0))
    sock(g, "Direction", "INPUT", V, (0.0, 0.0, 0.0))
    sock(g, "Length", "INPUT", F, 0.0)
    sock(g, "Depth", "INPUT", F, 0.0)
    sock(g, "Threshold", "INPUT", F, 0.1)
    sock(g, "Hardness", "INPUT", F, 0.01)
    sock(g, "Edge", "OUTPUT", F)
    gi = g.nodes.new("NodeGroupInput")
    go = g.nodes.new("NodeGroupOutput")
    set_loc(gi, -350, -200)
    b = B(g, 0, 400)
    G = gi.outputs
    b.new_frame("Steps along the offset (px)", rows=len(MARCH), color=(0.15, 0.2, 0.25), colw=260)
    looks = []
    for f in MARCH:
        d = b.new("CompositorNodeDisplace", "Step %g px" % f)
        g.links.new(G["Pack"], d.inputs["Image"])
        b.put(d.inputs["Displacement"], b.v("ADD", b.v("SCALE", G["Direction"], scale=f), G["Start"]))
        menu(d.inputs["Extension X"], "Extend", "EXTEND", "Clip")
        menu(d.inputs["Extension Y"], "Extend", "EXTEND", "Clip")
        looks.append(b.sepxyz(d.outputs["Image"]))
    b.new_frame("Edge: farthest step wins", rows=8, color=(0.25, 0.15, 0.12))
    hard = b.m("MAXIMUM", G["Hardness"], 0.0001)
    own_tol = b.m("MULTIPLY_ADD", G["Depth"], OWN_OUTLINE, OWN_OUTLINE, label="own outline depth tol")
    edge, olpx, blocked, prev, zprev = None, 0.0, None, 0.0, G["Depth"]
    for f, (ioff, soff, coff) in zip(MARCH, looks):
        zoff = b.m("DIVIDE", coff, b.m("MAXIMUM", ioff, 1e-6), label="surface depth there")
        e = b.m("DIVIDE", b.m("SUBTRACT", b.m("SUBTRACT", zoff, G["Depth"]), G["Threshold"]), hard, clamp=True,
                label="step %g behind" % f)
        e = b.m("MULTIPLY_ADD", coff, b.m("SUBTRACT", e, 1.0), 1.0, clamp=True, label="+ empty part (AA)")
        room = G["Length"] if isinstance(olpx, float) else b.m("ADD", G["Length"], olpx)
        reach = b.sat(b.m("SUBTRACT", room, f - 1.0))
        e = b.m("MULTIPLY", e, reach, label="within Width")
        if blocked is not None:
            e = b.m("MULTIPLY", e, b.m("SUBTRACT", 1.0, blocked), label="not behind a nearer")
        edge = e if edge is None else b.m("MAXIMUM", edge, e)
        ol = b.m("MULTIPLY", b.m("MULTIPLY", b.m("GREATER_THAN", soff, 0.25), b.m("LESS_THAN", soff, 0.75)),
                 b.m("LESS_THAN", b.m("ABSOLUTE", b.m("SUBTRACT", zoff, G["Depth"])), own_tol),
                 label="own outline")
        olpx = b.m("MULTIPLY_ADD", ol, f - prev, olpx, label="outline px crossed")
        prev = f
        near = b.m("MULTIPLY", b.m("MULTIPLY", b.m("GREATER_THAN", b.m("SUBTRACT", zprev, zoff), OCCLUDE),
                                   b.m("GREATER_THAN", coff, 0.5)), b.m("SUBTRACT", 1.0, ol),
                   label="jump to a nearer")
        blocked = near if blocked is None else b.m("MAXIMUM", blocked, near)
        zprev = b.mixf(b.m("GREATER_THAN", coff, 0.5), 1e6, zoff, label="depth so far")
    g.links.new(edge, go.inputs["Edge"])
    organize(g, b, go)
    return g


def rim_group():
    g = comp_group(RIM)
    sock(g, "Image", "INPUT", C, (0.0, 0.0, 0.0))
    sock(g, "Alpha", "INPUT", F, 1.0)
    sock(g, "Inverse Depth", "INPUT", F, 0.0)
    sock(g, "Rim", "INPUT", C, (0.0, 0.0, 0.0))
    sock(g, "Weight", "INPUT", F, 0.0)
    sock(g, "Outline", "INPUT", F, 0.0, lo=0.0, hi=1.0)
    sock(g, "Transparent", "INPUT", C, (0.0, 0.0, 0.0))
    sock(g, "Strength", "INPUT", F, 0.8, lo=0.0, hi=8.0)
    sock(g, "Color", "INPUT", C, (0.99, 0.96, 0.74))
    sock(g, "Width", "INPUT", F, 1.0, lo=0.0, hi=5.0)
    sock(g, "Threshold", "INPUT", F, 0.02, lo=0.0, hi=2.0)
    sock(g, "Hardness", "INPUT", F, 0.35, lo=0.0001, hi=1.0)
    sock(g, "Image", "OUTPUT", C)
    sock(g, "Rim Mask", "OUTPUT", F)
    gi = g.nodes.new("NodeGroupInput")
    go = g.nodes.new("NodeGroupOutput")
    set_loc(gi, -350, -200)
    b = B(g, 0, 400)
    G = gi.outputs
    b.new_frame("Offset", rows=8, color=(0.25, 0.2, 0.12))
    info = b.new("CompositorNodeImageInfo", "Image size")
    g.links.new(G["Image"], info.inputs[0])
    dim = next(o for o in info.outputs if "Dimension" in o.name or "Resolution" in o.name or "Size" in o.name)
    kpx = b.m("MULTIPLY", b.sepxyz(dim)[1], 0.5, label="pixels per screen unit")
    rvx, rvy, rbody = b.sepxyz(G["Rim"])
    px = b.m("MULTIPLY", kpx, G["Width"], label="Width (cm) in pixels")
    ox = b.m("MULTIPLY", rvx, px, label="view normal xy x width (Zhihu 365339160)")
    oy = b.m("MULTIPLY", rvy, px)
    olen = b.m("MAXIMUM", b.m("SQRT", b.m("ADD", b.m("MULTIPLY", ox, ox), b.m("MULTIPLY", oy, oy))), 0.0001,
               label="rim length (px)")
    tx = b.m("DIVIDE", b.m("MULTIPLY", oy, -1.0), olen)
    ty = b.m("DIVIDE", ox, olen)
    udir = b.xyz(b.m("DIVIDE", ox, b.m("MULTIPLY", olen, -1.0)), b.m("DIVIDE", oy, b.m("MULTIPLY", olen, -1.0)), 0.0,
                 label="samples at p - dir")
    marker = b.m("MAXIMUM", b.m("GREATER_THAN", rbody, 0.5), b.m("MULTIPLY", G["Outline"], 0.5),
                 label="1 surface, .5 outline, 0 elsewhere")
    cov = b.sat(b.m("ADD", rbody, G["Outline"]))
    own_z = b.m("DIVIDE", cov, b.m("MAXIMUM", G["Inverse Depth"], 1e-6), label="own depth (m)")
    pack = b.xyz(G["Inverse Depth"], marker, cov)
    b.new_frame("Taps (along the edge, anti-aliased)", rows=6, color=(0.15, 0.2, 0.25), colw=260)
    tg = bpy.data.node_groups[TAP]
    edges = []
    for i, s_ in enumerate(SPREAD):
        tn = b.new("CompositorNodeGroup", "Rim tap %d" % (i + 1))
        tn.node_tree = tg
        g.links.new(pack, tn.inputs["Pack"])
        b.put(tn.inputs["Start"], b.xyz(b.m("MULTIPLY", tx, -s_), b.m("MULTIPLY", ty, -s_), 0.0))
        g.links.new(udir, tn.inputs["Direction"])
        g.links.new(olen, tn.inputs["Length"])
        g.links.new(own_z, tn.inputs["Depth"])
        for k in ("Threshold", "Hardness"):
            g.links.new(G[k], tn.inputs[k])
        edges.append(tn.outputs["Edge"])
    b.new_frame("Rim", rows=6, color=(0.25, 0.15, 0.12))
    ta = b.new("CompositorNodeSeparateColor", "Transparent alpha")
    g.links.new(G["Transparent"], ta.inputs[0])
    eacc = edges[0]
    for e in edges[1:]:
        eacc = b.m("ADD", eacc, e)
    eavg = b.m("MULTIPLY", eacc, 1.0 / len(edges), label="edge avg along edge")
    if EDGE_BLUR > 0:
        eblur = b.new("CompositorNodeBlur", "Edge blur")
        g.links.new(eavg, eblur.inputs["Image"])
        b.put(eblur.inputs["Size"], (EDGE_BLUR, EDGE_BLUR))
        eavg = b.sepxyz(eblur.outputs["Image"])[0]
    surf = b.m("MULTIPLY", b.sat(b.m("MULTIPLY", b.m("SUBTRACT", rbody, G["Outline"]), 1.0)),
               b.m("LESS_THAN", ta.outputs["Alpha"], 0.02), label="surface coverage (AA)")
    rim = b.m("MULTIPLY", eavg, b.m("MULTIPLY", G["Weight"], surf), label="hard rim")
    g.links.new(rim, go.inputs["Rim Mask"])
    b.new_frame("Colour (lifted pixel colour x Color, added)", rows=6, color=(0.25, 0.25, 0.12))
    am = b.m("MAXIMUM", G["Alpha"], 0.001)
    cr, cg, cb = b.sepxyz(G["Image"])
    lift = b.xyz(b.sat(b.m("MULTIPLY_ADD", b.m("DIVIDE", cr, am), 5.0, 0.3)),
                 b.sat(b.m("MULTIPLY_ADD", b.m("DIVIDE", cg, am), 5.0, 0.3)),
                 b.sat(b.m("MULTIPLY_ADD", b.m("DIVIDE", cb, am), 5.0, 0.3)))
    k = b.m("MULTIPLY", b.m("MULTIPLY", rim, G["Strength"]), G["Alpha"])
    lit = b.v("ADD", G["Image"], b.v("SCALE", b.v("MULTIPLY", lift, G["Color"]), scale=k))
    b.new_frame("Render alpha back", rows=4, color=(0.2, 0.2, 0.2), colw=260)
    sa = b.new("CompositorNodeSetAlpha", "Coverage as alpha")
    g.links.new(lit, sa.inputs["Image"])
    g.links.new(G["Alpha"], sa.inputs["Alpha"])
    menu(sa.inputs["Type"], "Replace Alpha", "REPLACE_ALPHA")
    g.links.new(sa.outputs["Image"], go.inputs["Image"])
    organize(g, b, go)
    return g


def dilate_node(b, g, val, size, label):
    d = b.new("CompositorNodeDilateErode", label)
    g.links.new(val, d.inputs["Mask"])
    b.put(d.inputs["Size"], size)
    menu(d.inputs["Type"], "Steps", "Step", "STEP")
    return d.outputs["Mask"]


def see_through_group():
    g = comp_group(ST)
    sock(g, "Image", "INPUT", C, (0.0, 0.0, 0.0))
    sock(g, "Transparent", "INPUT", C, (0.0, 0.0, 0.0))
    sock(g, "Mask", "INPUT", F, 0.0, lo=0.0, hi=1.0)
    sock(g, "Head", "INPUT", F, 0.0, lo=0.0, hi=1.0)
    sock(g, "Veil", "INPUT", F, 0.0, lo=0.0, hi=1.0)
    sock(g, "On", "INPUT", F, 1.0, lo=0.0, hi=1.0)
    sock(g, "Hair Alpha", "INPUT", F, 0.5, lo=0.0, hi=1.0)
    sock(g, "Depth", "INPUT", F, 2.0, lo=0.0)
    sock(g, "View Half Height", "INPUT", F, 0.41421, lo=0.0)
    sock(g, "Ortho", "INPUT", F, 0.0, lo=0.0, hi=1.0)
    sock(g, "Image", "OUTPUT", C)
    sock(g, "Alpha", "OUTPUT", F)
    sock(g, "Hair Coverage", "OUTPUT", F)
    gi = g.nodes.new("NodeGroupInput")
    go = g.nodes.new("NodeGroupOutput")
    set_loc(gi, -400, 0)
    b = B(g, 0, 400)
    G = gi.outputs
    b.new_frame("Fix region: the head AOV (face, eye pieces: everything the half-transparent hair can show) grown "
                "by 3 mm for edges",
                rows=7, color=(0.15, 0.2, 0.25), colw=260)
    info = b.new("CompositorNodeImageInfo", "Image size")
    g.links.new(G["Image"], info.inputs[0])
    dim = next(o for o in info.outputs if "Dimension" in o.name or "Resolution" in o.name or "Size" in o.name)
    hpx = b.sepxyz(dim)[1]
    per_m = b.mixf(G["Ortho"], b.m("DIVIDE", 1.0, b.m("MAXIMUM", b.m("MULTIPLY", G["Depth"], G["View Half Height"]),
                                                       1e-4)),
                   b.m("DIVIDE", 1.0, b.m("MAXIMUM", G["View Half Height"], 1e-4)), "screen half heights per metre")
    rad = b.m("MINIMUM", b.m("MAXIMUM", b.m("MULTIPLY", b.m("MULTIPLY", hpx, 0.003), per_m), 2.0), 400.0,
              label="zone radius (px)")
    zone = dilate_node(b, g, b.m("MAXIMUM", G["Head"], G["Mask"]), rad, "AOV mask grown")
    b.new_frame("Transparent pass (the hair shader uses alpha .9 in its zone): Ta = coverage, c = sat(Ta / .9) = how much "
                "of the pixel is hair, H = T / Ta = hair colour, O = (Image - T) / (1 - Ta) = what is behind the hair",
                rows=8, color=(0.25, 0.2, 0.12), colw=260)
    cs = b.new("CompositorNodeSeparateColor", "Image channels")
    g.links.new(G["Image"], cs.inputs[0])
    ts = b.new("CompositorNodeSeparateColor", "Transparent channels")
    g.links.new(G["Transparent"], ts.inputs[0])
    ta = ts.outputs["Alpha"]
    c = b.m("MULTIPLY", ta, 1.0 / 0.9, clamp=True, label="c")
    inv_ta = b.m("DIVIDE", 1.0, b.m("MAXIMUM", ta, 1e-4))
    inv_bg = b.m("DIVIDE", 1.0, b.m("MAXIMUM", b.m("SUBTRACT", 1.0, ta), 0.04))
    b.new_frame("Game stencil 165: on mask pixels the hair is blended with the game's alpha (lerp(_HairTransparentValue, "
                "1, t), t from the camera-to-head direction, x strength; sent each frame by the add-on), elsewhere in "
                "the zone it is solid: out = O (1 - c v) + H c v, v = mask ? alpha : 1", rows=9,
                color=(0.15, 0.2, 0.25), colw=260)
    usable = b.m("MULTIPLY", b.m("MULTIPLY", b.m("SUBTRACT", G["Mask"], 0.6), 2.5, clamp=True), b.m("LESS_THAN", ta, 0.97),
                 label="stencil, edge pixels stay hair")
    v = b.mixf(usable, 1.0, G["Hair Alpha"], "hair visibility")
    cv = b.m("MULTIPLY", c, v)
    w = b.m("MULTIPLY", b.m("MULTIPLY", zone, b.m("GREATER_THAN", ta, 0.66)), G["On"], label="weight")
    b.new_frame("Veil Over The Eyes", rows=5, color=(0.22, 0.15, 0.2), colw=260)
    under = b.m("GREATER_THAN", G["Veil"], 0.001, label="eyes under a veil")
    cv = b.mixf(under, cv, b.m("MULTIPLY", c, b.m("SUBTRACT", 1.0, G["Veil"])), "veil visibility")
    w = b.mixf(under, w, b.m("GREATER_THAN", ta, 0.001), "weight")
    b.new_frame("Result", rows=9, color=(0.2, 0.2, 0.2), colw=260)
    chans = []
    for name in ("Red", "Green", "Blue"):
        cx, tx = cs.outputs[name], ts.outputs[name]
        hx = b.m("MULTIPLY", tx, inv_ta)
        ox = b.m("MAXIMUM", b.m("MULTIPLY", b.m("SUBTRACT", cx, tx), inv_bg), 0.0)
        res = b.m("MULTIPLY_ADD", b.m("SUBTRACT", hx, ox), cv, ox)
        chans.append(b.m("MULTIPLY_ADD", b.m("SUBTRACT", res, cx), w, cx, label=name.lower()))
    ca = cs.outputs["Alpha"]
    ob = b.m("MULTIPLY", b.m("SUBTRACT", ca, ta), inv_bg, clamp=True, label="behind alpha")
    al = b.m("MULTIPLY_ADD", b.m("SUBTRACT", 1.0, ob), cv, ob, label="alpha")
    alpha = b.m("MULTIPLY_ADD", b.m("SUBTRACT", al, ca), w, ca, label="result alpha")
    cc = b.new("CompositorNodeCombineColor", "Result")
    for k, ch in enumerate(chans):
        g.links.new(ch, cc.inputs[k])
    g.links.new(alpha, cc.inputs[3])
    g.links.new(cc.outputs[0], go.inputs["Image"])
    g.links.new(alpha, go.inputs["Alpha"])
    g.links.new(b.m("MULTIPLY_ADD", b.m("SUBTRACT", cv, ta), w, ta, clamp=True, label="final hair coverage"),
                go.inputs["Hair Coverage"])
    organize(g, b, go)
    return g


def hs_tap_group():
    g = comp_group(HST)
    sock(g, "Pack", "INPUT", V, (0.0, 0.0, 0.0))
    sock(g, "Offset", "INPUT", V, (0.0, 0.0, 0.0))
    sock(g, "Direction", "INPUT", V, (0.0, 0.0, 0.0))
    sock(g, "AA Radius", "INPUT", F, 0.75)
    sock(g, "Depth", "INPUT", F, 0.0)
    sock(g, "Threshold", "INPUT", F, 0.005)
    sock(g, "Fade", "INPUT", F, 0.2)
    sock(g, "Occlusion", "OUTPUT", F)
    gi = g.nodes.new("NodeGroupInput")
    go = g.nodes.new("NodeGroupOutput")
    set_loc(gi, -350, -200)
    b = B(g, 0, 400)
    T = gi.outputs
    b.new_frame("Sample", rows=4, color=(0.15, 0.2, 0.25), colw=260)
    dsp = b.new("CompositorNodeDisplace", "Displace")
    g.links.new(T["Pack"], dsp.inputs["Image"])
    b.put(dsp.inputs["Displacement"], b.v("ADD", b.v("SCALE", T["Direction"], scale=T["AA Radius"]), T["Offset"]))
    menu(dsp.inputs["Extension X"], "Extend", "EXTEND", "Clip")
    menu(dsp.inputs["Extension Y"], "Extend", "EXTEND", "Clip")
    doff, foff, ooff = b.sepxyz(dsp.outputs["Image"])
    b.new_frame("Occlusion", rows=4, color=(0.25, 0.15, 0.12))
    lit = b.m("DIVIDE", b.m("MULTIPLY", b.m("SUBTRACT", doff, b.m("SUBTRACT", T["Depth"], T["Threshold"])), 50.0), T["Fade"],
              clamp=True)
    g.links.new(b.m("MULTIPLY", b.m("MULTIPLY", b.m("SUBTRACT", 1.0, lit), b.m("SUBTRACT", 1.0, foff)), ooff, clamp=True),
                go.inputs["Occlusion"])
    organize(g, b, go)
    return g


def hs_group():
    old = bpy.data.node_groups.get(HS)
    if old is not None and old.bl_idname != "CompositorNodeTree":
        if old.users:
            old.name = "GI Hair Shadow Map (old)"
        else:
            bpy.data.node_groups.remove(old)
    h = comp_group(HS)
    sock(h, "Image", "INPUT", C, (0.0, 0.0, 0.0))
    sock(h, "Depth", "INPUT", F, 0.0)
    sock(h, "Face", "INPUT", F, 0.0)
    sock(h, "Offset", "INPUT", C, (0.0, 0.0, 0.0))
    sock(h, "Occluder", "INPUT", F, 1.0)
    sock(h, "Transparent", "INPUT", C, (0.0, 0.0, 0.0))
    sock(h, "Head", "INPUT", F, 0.0)
    sock(h, "Shadow Color", "INPUT", C, (1.0, 1.0, 1.0))
    sock(h, "Hair Coverage", "INPUT", F, 0.0)
    sock(h, "Threshold", "INPUT", F, 0.005, lo=0.0, hi=0.05)
    sock(h, "Fade", "INPUT", F, 0.2, lo=0.01, hi=2.0)
    sock(h, "Tint", "INPUT", C, HS_TINT)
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
    disp = hb.xyz(hb.m("MULTIPLY", hb.m("MULTIPLY", ofx, kpx), -1.0), hb.m("MULTIPLY", hb.m("MULTIPLY", ofy, kpx), -1.0),
                  0.0, label="samples at p + Offset")
    hb.new_frame("Casters: opaque hair (AOV) and Blended hair over the head (Transparent pass, head AOV under it: "
                 "nearest, never a receiver)", rows=8, color=(0.15, 0.2, 0.25), colw=260)
    ts = hb.new("CompositorNodeSeparateColor", "Transparent channels")
    h.links.new(H["Transparent"], ts.inputs[0])
    ta = ts.outputs["Alpha"]
    bcast = hb.m("MULTIPLY", hb.m("GREATER_THAN", ta, 0.66), hb.m("GREATER_THAN", H["Head"], 0.5),
                 label="Blended hair on head")
    pack = hb.xyz(hb.mixf(bcast, H["Depth"], -1.0e6, "caster depth"),
                  hb.m("MULTIPLY", H["Face"], hb.m("SUBTRACT", 1.0, bcast)),
                  hb.m("MAXIMUM", H["Occluder"], bcast))
    TAPS = [(0.0, 0.0), (0.7071, 0.7071), (-0.7071, 0.7071), (0.7071, -0.7071), (-0.7071, -0.7071)]
    hb.new_frame("Taps", rows=5, color=(0.15, 0.2, 0.25), colw=260)
    tg = bpy.data.node_groups[HST]
    taps = []
    for i, (tx, ty) in enumerate(TAPS):
        tn = hb.new("CompositorNodeGroup", "Tap %d" % (i + 1))
        tn.node_tree = tg
        h.links.new(pack, tn.inputs["Pack"])
        h.links.new(disp, tn.inputs["Offset"])
        tn.inputs["Direction"].default_value = (tx, ty, 0.0)
        for k in ("AA Radius", "Depth", "Threshold", "Fade"):
            h.links.new(H[k], tn.inputs[k])
        taps.append(tn.outputs["Occlusion"])
    hb.new_frame("Average", rows=5, color=(0.25, 0.15, 0.12))
    acc = taps[0]
    for t_ in taps[1:]:
        acc = hb.m("ADD", acc, t_)
    avg = hb.m("MULTIPLY", acc, 1.0 / len(taps), label="anti-aliased occlusion")
    hb.new_frame("Soften", rows=4, color=(0.25, 0.15, 0.12))
    bl = hb.new("CompositorNodeBlur", "Edge blur")
    h.links.new(avg, bl.inputs["Image"])
    hb.put(bl.inputs["Size"], hb.xyz(H["Edge Blur"], H["Edge Blur"], 0.0))
    recv = hb.m("MULTIPLY", H["Face"], hb.m("SUBTRACT", 1.0, H["Hair Coverage"], clamp=True),
                label="visible face (after see-through)")
    shad = hb.m("MULTIPLY", hb.sepxyz(bl.outputs["Image"])[0], recv, clamp=True, label="hair shadow")
    hb.new_frame("Apply", rows=2, color=(0.2, 0.2, 0.2))
    tint = hb.v("MULTIPLY", H["Shadow Color"], H["Tint"], label="face shadow colour x Tint")
    h.links.new(hb.v("MULTIPLY", H["Image"], hb.mixc(shad, (1.0, 1.0, 1.0), tint)), hgo.inputs["Image"])
    organize(h, hb, hgo)
    return h


def rgba(b, img, label):
    n = b.new("CompositorNodeSeparateColor", label)
    b.link(img, n.inputs[0])
    return [n.outputs[k] for k in ("Red", "Green", "Blue", "Alpha")]


def combine(b, chans, label):
    n = b.new("CompositorNodeCombineColor", label)
    for k, c in enumerate(chans):
        b.put(n.inputs[k], c)
    return n.outputs[0]


def sharp_group():
    g = comp_group(SHARP)
    sock(g, "Image", "INPUT", C, (0.0, 0.0, 0.0))
    sock(g, "Direct", "INPUT", C, (0.0, 0.0, 0.0))
    sock(g, "Transparent", "INPUT", C, (0.0, 0.0, 0.0))
    sock(g, "Character", "INPUT", F, 0.0, lo=0.0, hi=1.0)
    sock(g, "Depth of Field", "INPUT", "NodeSocketBool", False)
    sock(g, "Image", "OUTPUT", C)
    gi, go = g.nodes.new("NodeGroupInput"), g.nodes.new("NodeGroupOutput")
    set_loc(gi, -350, -200)
    b = B(g, 0, 400)
    G = gi.outputs
    b.new_frame("Passes", rows=6, color=(0.15, 0.2, 0.25))
    pic, lit, over = rgba(b, G["Image"], "blurred picture"), rgba(b, G["Direct"], "character light"), rgba(b, G["Transparent"], "blended hair")
    b.new_frame("The Model Before The Camera Blur: character light, blended hair over it, the picture where there is no model", rows=7,
                color=(0.25, 0.2, 0.12))
    rest = b.m("SUBTRACT", 1.0, G["Character"], clamp=True, label="no model here")
    see = b.m("SUBTRACT", 1.0, over[3], clamp=True, label="seen past the hair")
    lit[3] = G["Character"]
    out = [b.m("MULTIPLY_ADD", b.m("MULTIPLY_ADD", p, rest, c), see, t) for p, c, t in zip(pic, lit, over)]
    b.new_frame("Only With Depth Of Field", rows=4, color=(0.2, 0.2, 0.2))
    b.link(b.switch("RGBA", G["Depth of Field"], G["Image"], combine(b, out, "sharp picture"), "Depth of Field"), go.inputs["Image"])
    organize(g, b, go)
    return g


def focus_group():
    g = comp_group(FOCUS)
    sock(g, "Image", "INPUT", C, (0.0, 0.0, 0.0))
    sock(g, "Sharp", "INPUT", C, (0.0, 0.0, 0.0))
    sock(g, "Blurred", "INPUT", C, (0.0, 0.0, 0.0))
    sock(g, "Depth", "INPUT", F, 1.0)
    sock(g, "Focus Distance", "INPUT", F, 1.0, lo=0.0)
    sock(g, "Blur Size", "INPUT", F, 0.0, lo=0.0)
    sock(g, "Depth of Field", "INPUT", "NodeSocketBool", False)
    sock(g, "Image", "OUTPUT", C)
    gi, go = g.nodes.new("NodeGroupInput"), g.nodes.new("NodeGroupOutput")
    set_loc(gi, -350, -200)
    b = B(g, 0, 400)
    G = gi.outputs
    b.new_frame("What The Effects Changed", rows=6, color=(0.15, 0.2, 0.25))
    full, sharp = rgba(b, G["Image"], "with effects"), rgba(b, G["Sharp"], "without effects")
    diff = combine(b, [b.m("SUBTRACT", x, y) for x, y in zip(full, sharp)], "difference")
    b.new_frame("The Camera's Own Blur, At Half Size", rows=4, color=(0.25, 0.2, 0.12))
    fn = b.new("CompositorNodeDefocus", "camera blur")
    fn.name = FOCUS
    fn.use_zbuffer = True
    fn.mute = True
    b.link(scale_by(b, g, diff, 0.5, "half size"), fn.inputs["Image"])
    b.link(scale_by(b, g, G["Depth"], 0.5, "half size depth", "Nearest"), fn.inputs["Z"])
    soft = rgba(b, scale_by(b, g, fn.outputs["Image"], 2.0, "full size"), "blurred difference")
    b.new_frame("Full Detail Where The Picture Is In Focus", rows=6, color=(0.15, 0.2, 0.25))
    off = b.m("ABSOLUTE", b.m("SUBTRACT", 1.0, b.m("DIVIDE", G["Focus Distance"], b.m("MAXIMUM", G["Depth"], 1e-4))), label="out of focus")
    px = b.m("MULTIPLY", b.m("MULTIPLY", off, G["Blur Size"]), image_size(b, g, G["Image"], "picture size")[1], label="blur radius (px)")
    far = b.m("DIVIDE", b.m("SUBTRACT", px, 0.75), 1.25, clamp=True, label="blurred part")
    base = rgba(b, G["Blurred"], "blurred picture")
    near = rgba(b, diff, "sharp difference")
    for k in range(3):
        left = b.m("MINIMUM", b.m("DIVIDE", base[k], b.m("MAXIMUM", sharp[k], 1e-4)), 1.0, label="what is left here")
        near[k] = b.m("MULTIPLY", near[k], left, label="in focus")
    soft = [b.mixf(far, x, y) for x, y in zip(near, soft)]
    b.new_frame("No Darker Than The Effects Are Nearby", rows=6, color=(0.22, 0.15, 0.2))
    kept = [b.m("DIVIDE", b.m("ADD", x, 1e-3), b.m("ADD", y, 1e-3)) for x, y in zip(full[:3], sharp[:3])]
    dark = b.m("SUBTRACT", 1.0, b.m("MINIMUM", b.m("MINIMUM", kept[0], kept[1]), kept[2]), clamp=True, label="darkened by")
    reach = b.m("MINIMUM", b.m("MAXIMUM", b.m("MULTIPLY", G["Blur Size"], b.m("MULTIPLY", image_size(b, g, G["Image"], "picture size")[1], 0.5)), 2.0), 50.0, label="reach (half px)")
    near_dark = scale_by(b, g, dilate_node(b, g, scale_by(b, g, dark, 0.5, "half size"), reach, "darkest nearby"), 2.0, "full size")
    least = b.m("SUBTRACT", 1.0, near_dark, clamp=True, label="least that stays")
    b.new_frame("Added To The Blurred Picture", rows=6, color=(0.25, 0.15, 0.12))
    out = [b.m("MAXIMUM", b.m("ADD", x, y), b.m("MULTIPLY", x, least)) for x, y in zip(base[:3], soft[:3])]
    out.append(b.m("MAXIMUM", b.m("ADD", base[3], soft[3]), 0.0))
    b.link(b.switch("RGBA", G["Depth of Field"], G["Image"], combine(b, out, "blurred together"), "Depth of Field"), go.inputs["Image"])
    organize(g, b, go)
    return g


def image_size(b, g, img, label):
    info = b.new("CompositorNodeImageInfo", label)
    g.links.new(img, info.inputs[0])
    dim = next(o for o in info.outputs if "Dimension" in o.name or "Resolution" in o.name)
    w, h, _ = b.sepxyz(dim)
    return w, h


def scale_by(b, g, img, factor, label, kind="Bilinear"):
    sn = b.new("CompositorNodeScale", label)
    g.links.new(img, sn.inputs["Image"])
    menu(sn.inputs["Type"], "Relative", "RELATIVE")
    b.put(sn.inputs["X"], factor)
    b.put(sn.inputs["Y"], factor)
    menu(sn.inputs["Interpolation"], kind, kind.upper())
    menu(sn.inputs["Extension X"], "Extend", "EXTEND")
    menu(sn.inputs["Extension Y"], "Extend", "EXTEND")
    return sn.outputs["Image"]


def blur_node(b, g, img, size, label, kinds=("Gaussian", "GAUSS")):
    bn = b.new("CompositorNodeBlur", label)
    g.links.new(img, bn.inputs["Image"])
    menu(bn.inputs["Type"], *kinds)
    b.put(bn.inputs["Size"], size)
    return bn.outputs["Image"]


def preset_switch(b, g, menu_sock, presets, label):
    ms = b.new("GeometryNodeMenuSwitch", label, data_type="VECTOR")
    ms.enum_items.clear()
    for p in presets:
        ms.enum_items.new(p[0])
    g.links.new(menu_sock, ms.inputs["Menu"])
    for i, p in enumerate(presets):
        vals = list(p[1:]) + [0.0] * (3 - len(p[1:]))
        b.put(ms.inputs[i + 1], tuple(vals[:3]))
    return b.sepxyz(ms.outputs[0])


def bloom_group(keep_sockets=False):
    if keep_sockets:
        g = bpy.data.node_groups[BLOOM]
        g.nodes.clear()
        if not any(i.name == "Source" for i in g.interface.items_tree):
            sock(g, "Source", "INPUT", F, 1.0, lo=0.0, hi=1.0)
    else:
        g = comp_group(BLOOM)
        sock(g, "Image", "INPUT", C, (0.0, 0.0, 0.0))
        sock(g, "Bloom", "INPUT", "NodeSocketBool", False)
        sock(g, "Preset", "INPUT", "NodeSocketMenu")
        sock(g, "Threshold", "INPUT", F, 1.0, lo=0.0, hi=4.0)
        sock(g, "Strength", "INPUT", F, 1.0, lo=0.0, hi=4.0)
        sock(g, "Source", "INPUT", F, 1.0, lo=0.0, hi=1.0)
        sock(g, "Image", "OUTPUT", C)
    gi = g.nodes.new("NodeGroupInput")
    go = g.nodes.new("NodeGroupOutput")
    set_loc(gi, -350, -200)
    b = B(g, 0, 400)
    G = gi.outputs
    b.new_frame("Preset", rows=4, color=(0.2, 0.22, 0.12), colw=260)
    pt, psc, pint = preset_switch(b, g, G["Preset"], BLOOM_PRESETS, "Preset (T, scale, I)")
    b.new_frame("Quarter Size", rows=6, color=(0.15, 0.2, 0.25))
    _, h = image_size(b, g, G["Image"], "Image size")
    h0 = b.m("MULTIPLY", b.m("MAXIMUM", h, 1.0, label="image height"), 0.25, label="h / 4")
    box = blur_node(b, g, b.v("SCALE", G["Image"], scale=G["Source"], label="own pixels"), (2.0, 2.0), "4x4 box", ("Flat", "Box", "FLAT"))
    l0src = scale_by(b, g, box, 0.25, "Down to 1/4")
    b.new_frame("Bright Pass", rows=4, color=(0.25, 0.2, 0.15))
    thr = b.m("MULTIPLY", pt, G["Threshold"], label="threshold")
    bright = b.v("SCALE", b.v("MAXIMUM", b.v("SUBTRACT", l0src, b.xyz(thr, thr, thr)), (0.0, 0.0, 0.0)), scale=psc,
                 label="bright")
    b.new_frame("L0 Blur", rows=4, color=(0.15, 0.2, 0.25))
    s0 = b.m("MULTIPLY", h0, 3.0 * BLOOM_L0 / BLOOM_WORK, label="3 sigma (rel. height)")
    l0 = blur_node(b, g, bright, b.xyz(s0, s0, 0.0), "L0 blur")
    terms = [b.v("SCALE", l0, scale=BLOOM_W0)]
    for name, lh, sigma, wt in BLOOM_LEVELS:
        b.new_frame("%s Blur" % name, rows=5, color=(0.15, 0.2, 0.25))
        down = b.m("DIVIDE", lh, h0, label="%s down" % name)
        small = scale_by(b, g, l0, down, "%s %d px tall" % (name, lh))
        bl = blur_node(b, g, small, (3.0 * sigma, 3.0 * sigma), "%s blur" % name)
        back = b.m("DIVIDE", h0, lh, label="%s back up" % name)
        terms.append(b.v("SCALE", scale_by(b, g, bl, back, "%s up" % name), scale=wt))
    b.new_frame("Levels", rows=4, color=(0.25, 0.25, 0.12))
    mix = terms[0]
    for tm in terms[1:]:
        mix = b.v("ADD", mix, tm)
    b.new_frame("Add", rows=5, color=(0.2, 0.2, 0.2))
    up = scale_by(b, g, mix, 4.0, "Up to image size")
    added = b.v("ADD", G["Image"], b.v("SCALE", up, scale=b.m("MULTIPLY", pint, G["Strength"])), label="image + bloom")
    g.links.new(b.switch("RGBA", G["Bloom"], G["Image"], added, "Bloom on/off"), go.inputs["Image"])
    organize(g, b, go)
    return g


NO_LUT = "No LUT"


def lut_name(base):
    s = re.sub(r"^Stages_", "", base)
    s = re.sub(r"_?LUT$", "", s, flags=re.I)
    return "Scene: " + s.replace("_", " ").strip()


def tonemap_group():
    luts = []
    if os.path.isdir(LUT_DIR):
        for f in sorted(os.listdir(LUT_DIR)):
            if not f.lower().endswith(".png"):
                continue
            img = bpy.data.images.load(os.path.join(LUT_DIR, f), check_existing=True)
            img.colorspace_settings.name = "Non-Color"
            w_, h_ = img.size
            if h_ >= 8 and w_ == h_ * h_:
                luts.append((lut_name(os.path.splitext(f)[0]), img))
    g = comp_group(TONE)
    sock(g, "Image", "INPUT", C, (0.0, 0.0, 0.0))
    sock(g, "Tonemap", "INPUT", "NodeSocketBool", False)
    sock(g, "Preset", "INPUT", "NodeSocketMenu")
    sock(g, "LUT", "INPUT", "NodeSocketMenu")
    sock(g, "Exposure", "INPUT", F, 1.0, lo=0.0, hi=8.0)
    sock(g, "Source", "INPUT", F, 1.0, lo=0.0, hi=1.0)
    sock(g, "Image", "OUTPUT", C)
    gi = g.nodes.new("NodeGroupInput")
    go = g.nodes.new("NodeGroupOutput")
    set_loc(gi, -350, -200)
    b = B(g, 0, 400)
    G = gi.outputs
    b.new_frame("Preset", rows=4, color=(0.2, 0.22, 0.12), colw=260)
    pexp, pamt, _ = preset_switch(b, g, G["Preset"], TONE_PRESETS, "Preset (exp, LUT)")
    b.new_frame("Exposure", rows=4, color=(0.25, 0.2, 0.15))
    x = b.v("MAXIMUM", b.v("SCALE", G["Image"], scale=b.m("MULTIPLY", pexp, G["Exposure"])), (0.0, 0.0, 0.0), label="x")
    b.new_frame("Filmic Curve", rows=7, color=(0.25, 0.15, 0.12))
    num = b.v("MULTIPLY", x, b.v("MULTIPLY_ADD", x, (1.36, 1.36, 1.36), (0.047, 0.047, 0.047)))
    den = b.v("MULTIPLY_ADD", x, b.v("MULTIPLY_ADD", x, (0.93, 0.93, 0.93), (0.56, 0.56, 0.56)), (0.14, 0.14, 0.14))
    tm = b.v("MINIMUM", b.v("MAXIMUM", b.v("DIVIDE", num, den), (0.0, 0.0, 0.0)), (1.0, 1.0, 1.0), label="tonemapped")
    b.new_frame("Game sRGB", rows=4, color=(0.15, 0.2, 0.25))
    s = b.v("MINIMUM", b.v("MAXIMUM", b.v("MULTIPLY_ADD", b.v("POWER", tm, (0.416666657,) * 3), (1.055,) * 3, (-0.055,) * 3),
                                      (0.0, 0.0, 0.0)), (1.0, 1.0, 1.0), label="display value")
    graded = s
    if luts:
        b.new_frame("LUT", rows=8, color=(0.2, 0.22, 0.12), colw=260)
        ims = []
        for n, img in luts:
            im = b.new("CompositorNodeImage", n[:22], image=img)
            im.hide = True
            ims.append(im)
        lms = b.new("GeometryNodeMenuSwitch", "LUT menu", data_type="RGBA")
        lms.enum_items.clear()
        lms.enum_items.new(NO_LUT)
        for n, img in luts:
            lms.enum_items.new(n)
        lms.inputs[NO_LUT].default_value = (0.0, 0.0, 0.0, 0.0)
        for (n, img), im in zip(luts, ims):
            g.links.new(im.outputs["Image"], lms.inputs[n])
        g.links.new(G["LUT"], lms.inputs["Menu"])
        lut = lms.outputs["Output"]
        lw_, lh_ = image_size(b, g, lut, "LUT size")
        b.new_frame("LUT UV", rows=8, color=(0.15, 0.2, 0.25))
        r, gg, bl = b.sepxyz(s)
        nm1 = b.m("SUBTRACT", lh_, 1.0, label="N - 1")
        nn = b.m("MULTIPLY", lh_, lh_, label="N * N")
        z = b.m("MULTIPLY", bl, nm1, label="z = b * (N-1)")
        sl = b.m("FLOOR", z, label="slice")
        u = b.m("ADD", b.m("DIVIDE", b.m("ADD", b.m("MULTIPLY", r, nm1), 0.5), nn), b.m("DIVIDE", sl, lh_), label="u")
        v = b.m("DIVIDE", b.m("ADD", b.m("MULTIPLY", gg, nm1), 0.5), lh_, label="v")
        uvs = (b.xyz(u, v, 1.0, label="UV slice"), b.xyz(b.m("ADD", u, b.m("DIVIDE", 1.0, lh_)), v, 1.0, label="UV next slice"))
        b.new_frame("Sample", rows=2, color=(0.2, 0.22, 0.12), colw=260)
        outs = []
        for uv, lab in zip(uvs, ("LUT slice", "LUT next slice")):
            mp = b.new("CompositorNodeMapUV", lab)
            g.links.new(lut, mp.inputs["Image"])
            b.put(mp.inputs["UV"], uv)
            menu(mp.inputs["Interpolation"], "Bilinear", "BILINEAR", "Linear")
            menu(mp.inputs["Extension X"], "Extend", "EXTEND", "Clip")
            menu(mp.inputs["Extension Y"], "Extend", "EXTEND", "Clip")
            outs.append(mp.outputs["Image"])
        b.new_frame("Grade", rows=3, color=(0.25, 0.25, 0.12))
        lc = b.mixc(b.m("SUBTRACT", z, sl), outs[0], outs[1], label="LUT colour")
        la = b.new("CompositorNodeSeparateColor", "LUT chosen (alpha)")
        g.links.new(outs[0], la.inputs[0])
        graded = b.mixc(b.m("MULTIPLY", pamt, la.outputs["Alpha"]), s, lc, label="LUT amount")
    b.new_frame("To Linear", rows=10, color=(0.15, 0.2, 0.25))
    ch = []
    for c_ in b.sepxyz(graded):
        lo_ = b.m("DIVIDE", c_, 12.92)
        hi_ = b.m("POWER", b.m("DIVIDE", b.m("ADD", c_, 0.055), 1.055), 2.4)
        ch.append(b.mixf(b.m("GREATER_THAN", c_, 0.04045), lo_, hi_))
    toned = b.xyz(ch[0], ch[1], ch[2], label="linear for Standard")
    toned = b.mixc(G["Source"], G["Image"], toned, label="own pixels")
    g.links.new(b.switch("RGBA", G["Tonemap"], G["Image"], toned, "Tonemap on/off"), go.inputs["Image"])
    organize(g, b, go)
    if luts:
        g.interface_update(bpy.context)
        iface = next(i for i in g.interface.items_tree if getattr(i, "in_out", "") == "INPUT" and i.name == "LUT")
        try:
            iface.default_value = NO_LUT
        except (TypeError, ValueError):
            pass
    return g, luts


def node_values(tree, name):
    n = tree.nodes.get(name) if tree else None
    out = {}
    if n:
        for s in n.inputs:
            if not s.is_linked and hasattr(s, "default_value"):
                v = s.default_value
                out[s.name] = tuple(v) if hasattr(v, "__len__") and not isinstance(v, str) else v
    return out


def set_values(n, vals):
    for name, v in vals.items():
        s = n.inputs.get(name)
        if s is not None and not s.is_linked:
            try:
                s.default_value = v
            except (TypeError, ValueError):
                pass


def refresh_bloom():
    comp = bpy.data.node_groups.get(COMP)
    kept = node_values(comp, BLOOM)
    bloom_group(keep_sockets=True)
    n = comp.nodes.get(BLOOM) if comp else None
    if n:
        set_values(n, kept)
    return sorted(kept)


sc = bpy.context.scene
vl = bpy.context.view_layer
if globals().get("ONLY_BLOOM"):
    result = {"bloom": refresh_bloom()}
else:
    kept = {}
    old_t = bpy.data.node_groups.get(COMP)
    old_n = old_t.nodes.get(RIM) if old_t else None
    if old_n:
        for s in old_n.inputs:
            if not s.is_linked and hasattr(s, "default_value"):
                v = s.default_value
                kept[s.name] = tuple(v) if hasattr(v, "__len__") else v
    if "Front Color" in kept:
        kept = {k: v for k, v in kept.items() if k in ("Strength",)}
    hs_kept = {}
    old_h = old_t.nodes.get(HS) if old_t else None
    if old_h:
        for s in old_h.inputs:
            if not s.is_linked and hasattr(s, "default_value"):
                v = s.default_value
                hs_kept[s.name] = tuple(v) if hasattr(v, "__len__") else v
        if "Shadow Color" not in old_h.inputs:
            hs_kept.pop("Tint", None)
    bloom_kept = node_values(old_t, BLOOM)
    tone_kept = node_values(old_t, TONE)
    for stale in ("GI Rim Screen Soft Tap",):
        if stale in bpy.data.node_groups:
            bpy.data.node_groups.remove(bpy.data.node_groups[stale])
    tap_group()
    rg = rim_group()
    sg = see_through_group()
    hs_tap_group()
    hg = hs_group()
    pg, fg = sharp_group(), focus_group()
    bg = bloom_group()
    tg, luts = tonemap_group()
    t = comp_group(COMP)
    sock(t, "Image", "INPUT", C, (0.0, 0.0, 0.0))
    sock(t, "Image", "OUTPUT", C)
    b2 = B(t, 0, 0)
    if old_n is not None and "Transparent Background" in old_n.inputs and not old_t.get("gi_own_film"):
        sc.render.film_transparent = bool(old_n.inputs["Transparent Background"].default_value)
    for layer in sc.view_layers:
        layer.use_pass_z = True
        layer.use_pass_diffuse_direct = True
        layer.eevee.use_pass_transparent = True
        for nm, ty in ((OWN, "VALUE"), (AOV, "VALUE"), (HEAD, "VALUE"), (VEIL, "VALUE"), (OUTL, "VALUE"), (RIMV, "COLOR"), (RIMK, "VALUE"), (RIMZ, "VALUE"),
                       (HSF, "VALUE"), (HSV, "COLOR"), (HSO, "VALUE"), (HSTI, "COLOR")):
            a = layer.aovs.get(nm)
            if a is None:
                a = layer.aovs.add()
                a.name = nm
            a.type = ty
    b2.new_frame("Render Layers", rows=2, color=(0.2, 0.2, 0.2), colw=300)
    pic = b2.new("NodeGroupInput").outputs["Image"]
    rl = b2.new("CompositorNodeRLayers")
    b2.new_frame("Sharp Image", rows=1, color=(0.2, 0.22, 0.12), colw=320)
    pn = b2.new("CompositorNodeGroup", SHARP)
    pn.node_tree = pg
    pn.name = SHARP
    t.links.new(pic, pn.inputs["Image"])
    t.links.new(rl.outputs["Diffuse Direct"], pn.inputs["Direct"])
    t.links.new(rl.outputs["Transparent"], pn.inputs["Transparent"])
    t.links.new(rl.outputs[OWN], pn.inputs["Character"])
    b2.new_frame("See Through", rows=1, color=(0.15, 0.2, 0.25), colw=320)
    sn = b2.new("CompositorNodeGroup", ST)
    sn.node_tree = sg
    sn.name = ST
    t.links.new(pn.outputs["Image"], sn.inputs["Image"])
    t.links.new(rl.outputs["Transparent"], sn.inputs["Transparent"])
    t.links.new(rl.outputs[AOV], sn.inputs["Mask"])
    t.links.new(rl.outputs[HEAD], sn.inputs["Head"])
    t.links.new(rl.outputs[VEIL], sn.inputs["Veil"])
    b2.new_frame("Hair Shadow", rows=1, color=(0.25, 0.2, 0.12), colw=320)
    hn = b2.new("CompositorNodeGroup", HS)
    hn.node_tree = hg
    hn.name = HS
    t.links.new(sn.outputs["Image"], hn.inputs["Image"])
    t.links.new(rl.outputs["Depth"], hn.inputs["Depth"])
    t.links.new(rl.outputs[HSF], hn.inputs["Face"])
    t.links.new(rl.outputs[HSV], hn.inputs["Offset"])
    t.links.new(rl.outputs[HSO], hn.inputs["Occluder"])
    t.links.new(rl.outputs["Transparent"], hn.inputs["Transparent"])
    t.links.new(rl.outputs[HEAD], hn.inputs["Head"])
    t.links.new(rl.outputs[HSTI], hn.inputs["Shadow Color"])
    t.links.new(sn.outputs["Hair Coverage"], hn.inputs["Hair Coverage"])
    for name, v in hs_kept.items():
        s = hn.inputs.get(name)
        if s is not None and not s.is_linked:
            try:
                s.default_value = v
            except (TypeError, ValueError):
                pass
    b2.new_frame("Hard Rim", rows=1, color=(0.12, 0.15, 0.25), colw=320)
    n = b2.new("CompositorNodeGroup", RIM)
    n.node_tree = rg
    n.name = RIM
    t.links.new(hn.outputs["Image"], n.inputs["Image"])
    t.links.new(sn.outputs["Alpha"], n.inputs["Alpha"])
    t.links.new(rl.outputs[OUTL], n.inputs["Outline"])
    t.links.new(rl.outputs["Transparent"], n.inputs["Transparent"])
    t.links.new(rl.outputs[RIMZ], n.inputs["Inverse Depth"])
    t.links.new(rl.outputs[RIMV], n.inputs["Rim"])
    t.links.new(rl.outputs[RIMK], n.inputs["Weight"])
    for name, v in kept.items():
        s = n.inputs.get(name)
        if s is not None and not s.is_linked:
            try:
                s.default_value = v
            except (TypeError, ValueError):
                pass
    b2.new_frame("Depth Of Field", rows=1, color=(0.2, 0.22, 0.12), colw=320)
    dn = b2.new("CompositorNodeGroup", FOCUS)
    dn.node_tree = fg
    dn.name = FOCUS
    t.links.new(n.outputs["Image"], dn.inputs["Image"])
    t.links.new(pn.outputs["Image"], dn.inputs["Sharp"])
    t.links.new(pic, dn.inputs["Blurred"])
    t.links.new(rl.outputs["Depth"], dn.inputs["Depth"])
    b2.new_frame("Bloom", rows=1, color=(0.2, 0.22, 0.12), colw=320)
    bn = b2.new("CompositorNodeGroup", BLOOM)
    bn.node_tree = bg
    bn.name = BLOOM
    bn.width = 300
    t.links.new(dn.outputs["Image"], bn.inputs["Image"])
    menu(bn.inputs["Preset"], "In-world")
    set_values(bn, bloom_kept)
    b2.new_frame("Tonemap", rows=1, color=(0.25, 0.2, 0.15), colw=320)
    tn = b2.new("CompositorNodeGroup", TONE)
    tn.node_tree = tg
    tn.name = TONE
    tn.width = 300
    t.links.new(bn.outputs["Image"], tn.inputs["Image"])
    menu(tn.inputs["Preset"], "In-world")
    if luts:
        menu(tn.inputs["LUT"], luts[0][0])
    set_values(tn, tone_kept)
    b2.new_frame("Keep Render Alpha", rows=2, color=(0.2, 0.2, 0.2), colw=260)
    ra = b2.new("CompositorNodeSeparateColor", "Composited alpha")
    t.links.new(dn.outputs["Image"], ra.inputs[0])
    sa = b2.new("CompositorNodeSetAlpha", "Alpha back")
    menu(sa.inputs["Type"], "Replace Alpha", "REPLACE_ALPHA")
    t.links.new(tn.outputs["Image"], sa.inputs["Image"])
    t.links.new(ra.outputs["Alpha"], sa.inputs["Alpha"])
    b2.new_frame("", rows=1)
    o = b2.new("NodeGroupOutput")
    t.links.new(sa.outputs["Image"], o.inputs["Image"])
    organize(t, b2, o)
    place_comp(sc, t)
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.shading.use_compositor = "ALWAYS"
    result = {"compositor": t.name, "rim": rg.name, "kept": sorted(kept), "luts": [x[0] for x in luts],
              "bloom_kept": sorted(bloom_kept), "tone_kept": sorted(tone_kept)}
