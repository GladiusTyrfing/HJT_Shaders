import bpy

RIM = "GI Rim Screen"
ST = "GI See Through Screen"
AOV = "gi_see_through"
COMP = "GI Compositor"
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


def shifted(b, g, img, x, y, label, nearest=False):
    t = b.new("CompositorNodeTranslate", label)
    g.links.new(img, t.inputs["Image"])
    b.put(t.inputs["X"], x)
    b.put(t.inputs["Y"], y)
    if nearest:
        menu(t.inputs["Interpolation"], "Nearest", "NEAREST")
        menu(t.inputs["Extension X"], "Extend", "EXTEND")
        menu(t.inputs["Extension Y"], "Extend", "EXTEND")
    else:
        menu(t.inputs["Interpolation"], "Bilinear", "BILINEAR")
        menu(t.inputs["Extension X"], "Clip", "CLIP", "Zero", "ZERO")
        menu(t.inputs["Extension Y"], "Clip", "CLIP", "Zero", "ZERO")
    return b.sepxyz(t.outputs["Image"], label + " alpha")[0]


def rim_group():
    g = comp_group(RIM)
    sock(g, "Image", "INPUT", C, (0.0, 0.0, 0.0))
    sock(g, "Alpha", "INPUT", F, 1.0)
    sock(g, "Depth Pass", "INPUT", F, 1.0)
    sock(g, "Environment", "INPUT", C, (0.0, 0.0, 0.0))
    sock(g, "Transparent Background", "INPUT", F, 0.0, lo=0.0, hi=1.0)
    sock(g, "On", "INPUT", F, 1.0, lo=0.0, hi=1.0)
    sock(g, "Strength", "INPUT", F, 1.0, lo=0.0, hi=4.0)
    sock(g, "Front Color", "INPUT", C, (1.11833, 1.09754, 1.06948))
    sock(g, "Back Color", "INPUT", C, (1.11833, 1.09754, 1.06948))
    sock(g, "Depth", "INPUT", F, 2.0, lo=0.0)
    sock(g, "Light Right", "INPUT", F, 0.0)
    sock(g, "Light Up", "INPUT", F, 0.5)
    sock(g, "Back Light", "INPUT", F, 0.5)
    sock(g, "Image", "OUTPUT", C)
    gi = g.nodes.new("NodeGroupInput")
    go = g.nodes.new("NodeGroupOutput")
    set_loc(gi, -400, 0)
    b = B(g, 0, 400)
    G = gi.outputs
    b.new_frame("Game offset (deferred character pass, capture 35624 draw 1301): 3 x .00782 x image height / "
                "(eye depth + 3) px, sideways", rows=6, color=(0.25, 0.2, 0.12), colw=260)
    info = b.new("CompositorNodeImageInfo", "Image size")
    g.links.new(G["Image"], info.inputs[0])
    dim = next(o for o in info.outputs if "Dimension" in o.name or "Resolution" in o.name or "Size" in o.name)
    hpx = b.sepxyz(dim)[1]
    off = b.m("DIVIDE", b.m("MULTIPLY", hpx, 0.023467), b.m("ADD", G["Depth"], 3.0), label="offset (px)")
    neg = b.m("MULTIPLY", off, -1.0)
    b.new_frame("Character coverage (film alpha, Blended hair included) at the offset pixels", rows=8,
                color=(0.15, 0.2, 0.25), colw=260)
    a_l = shifted(b, g, G["Alpha"], off, 0.0, "coverage, pixel to the left")
    a_r = shifted(b, g, G["Alpha"], neg, 0.0, "coverage, pixel to the right")
    a_d = shifted(b, g, G["Alpha"], 0.0, off, "coverage, pixel below")
    a_u = shifted(b, g, G["Alpha"], 0.0, neg, "coverage, pixel above")
    b.new_frame("Rim where this pixel is character and the sideways sample is not (the game's depth jump to "
                "background)", rows=6, color=(0.25, 0.2, 0.12), colw=260)
    outside = b.m("MAXIMUM", b.m("SUBTRACT", 1.0, a_l), b.m("SUBTRACT", 1.0, a_r), label="side sample outside")
    rim = b.m("MULTIPLY", G["Alpha"], outside, clamp=True, label="rim")
    b.new_frame("Overlaps (opaque parts, Depth pass): the game's depth-jump rim, smoothstep(sat((pow(jump / far 6000, "
                ".015) - .82) x 12.5)); Blended hair is not in the Depth pass, so hair-over-face overlaps are left out",
                rows=8, color=(0.25, 0.2, 0.12), colw=260)
    z_l = shifted(b, g, G["Depth Pass"], off, 0.0, "depth, pixel to the left", nearest=True)
    z_r = shifted(b, g, G["Depth Pass"], neg, 0.0, "depth, pixel to the right", nearest=True)
    jump = b.m("MAXIMUM", b.m("SUBTRACT", z_l, G["Depth Pass"]), b.m("SUBTRACT", z_r, G["Depth Pass"]),
               label="depth jump (m)")
    x = b.m("POWER", b.m("MAXIMUM", b.m("DIVIDE", jump, 6000.0), 1e-6), 0.015)
    xs = b.sat(b.m("MULTIPLY", b.m("SUBTRACT", x, 0.82), 12.5))
    zr = b.m("MULTIPLY", b.m("MULTIPLY", xs, xs), b.m("MULTIPLY_ADD", xs, -2.0, 3.0), label="overlap rim")
    rim = b.m("MAXIMUM", rim, b.m("MULTIPLY", zr, G["Alpha"]), label="rim (background or overlap)")
    b.new_frame("Edge normal on screen (outward = where coverage drops); N.L = n.x (L.right) + n.y (L.up); "
                "front x sat(N.L) + back x sat(-N.L)", rows=8, color=(0.15, 0.2, 0.25), colw=260)
    nx = b.m("SUBTRACT", a_l, a_r)
    ny = b.m("SUBTRACT", a_d, a_u)
    ln = b.m("MAXIMUM", b.m("SQRT", b.m("ADD", b.m("MULTIPLY", nx, nx), b.m("MULTIPLY", ny, ny))), 1e-4)
    nl = b.m("DIVIDE", b.m("ADD", b.m("MULTIPLY", nx, G["Light Right"]), b.m("MULTIPLY", ny, G["Light Up"])), ln,
             label="N.L")
    col = b.v("ADD", b.v("SCALE", G["Front Color"], scale=b.sat(nl)),
              b.v("SCALE", G["Back Color"], scale=b.sat(b.m("MULTIPLY", nl, -1.0))))
    b.new_frame("x sat(colour x 5 + .3) x back-light term x strength, added (premultiplied) on top", rows=7,
                color=(0.25, 0.25, 0.12), colw=260)
    am = b.m("MAXIMUM", G["Alpha"], 0.001)
    cr, cg, cb = b.sepxyz(G["Image"])
    lift = b.xyz(b.sat(b.m("MULTIPLY_ADD", b.m("DIVIDE", cr, am), 5.0, 0.3)),
                 b.sat(b.m("MULTIPLY_ADD", b.m("DIVIDE", cg, am), 5.0, 0.3)),
                 b.sat(b.m("MULTIPLY_ADD", b.m("DIVIDE", cb, am), 5.0, 0.3)))
    k = b.m("MULTIPLY", b.m("MULTIPLY", rim, G["Back Light"]), b.m("MULTIPLY", G["Strength"], G["On"]))
    k = b.m("MULTIPLY", k, G["Alpha"])
    add = b.v("SCALE", b.v("MULTIPLY", lift, col), scale=k)
    lit = b.v("ADD", G["Image"], add)
    b.new_frame("World background back under the character (the film is transparent for the coverage)", rows=4,
                color=(0.2, 0.2, 0.2), colw=260)
    sa = b.new("CompositorNodeSetAlpha", "Coverage as alpha")
    g.links.new(lit, sa.inputs["Image"])
    g.links.new(G["Alpha"], sa.inputs["Alpha"])
    menu(sa.inputs["Type"], "Replace Alpha", "REPLACE_ALPHA")
    ao = b.new("CompositorNodeAlphaOver", "Over the world")
    g.links.new(G["Environment"], ao.inputs["Background"])
    g.links.new(sa.outputs["Image"], ao.inputs["Foreground"])
    keep = b.mixc(G["Transparent Background"], ao.outputs["Image"], sa.outputs["Image"],
                  "Transparent Background: keep the film alpha")
    g.links.new(keep, go.inputs["Image"])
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
    sock(g, "On", "INPUT", F, 1.0, lo=0.0, hi=1.0)
    sock(g, "Hair Alpha", "INPUT", F, 0.5, lo=0.0, hi=1.0)
    sock(g, "Depth", "INPUT", F, 2.0, lo=0.0)
    sock(g, "View Half Height", "INPUT", F, 0.41421, lo=0.0)
    sock(g, "Ortho", "INPUT", F, 0.0, lo=0.0, hi=1.0)
    sock(g, "Image", "OUTPUT", C)
    sock(g, "Alpha", "OUTPUT", F)
    gi = g.nodes.new("NodeGroupInput")
    go = g.nodes.new("NodeGroupOutput")
    set_loc(gi, -400, 0)
    b = B(g, 0, 400)
    G = gi.outputs
    b.new_frame("Zone around the eye pieces on screen: the AOV mask (stencil 165) grown by 6 mm (the hair shader "
                "opens 1 mm)",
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
    zone = dilate_node(b, g, G["Mask"], rad, "AOV mask grown")
    b.new_frame("Transparent pass (the hair shader uses alpha .5 in its zone): Ta = coverage, c = sat(2 Ta) = how much "
                "of the pixel is hair, H = T / Ta = hair colour, O = (Image - T) / (1 - Ta) = what is behind the hair",
                rows=8, color=(0.25, 0.2, 0.12), colw=260)
    cs = b.new("CompositorNodeSeparateColor", "Image channels")
    g.links.new(G["Image"], cs.inputs[0])
    ts = b.new("CompositorNodeSeparateColor", "Transparent channels")
    g.links.new(G["Transparent"], ts.inputs[0])
    ta = ts.outputs["Alpha"]
    c = b.m("MULTIPLY", ta, 2.0, clamp=True, label="c")
    inv_ta = b.m("DIVIDE", 1.0, b.m("MAXIMUM", ta, 1e-4))
    inv_bg = b.m("DIVIDE", 1.0, b.m("MAXIMUM", b.m("SUBTRACT", 1.0, ta), 0.4))
    b.new_frame("Game stencil 165: on mask pixels the hair is blended with the game's alpha (lerp(_HairTransparentValue, "
                "1, t), t from the camera-to-head direction, x strength; sent each frame by the add-on), elsewhere in "
                "the zone it is solid: out = O (1 - c v) + H c v, v = mask ? alpha : 1", rows=9,
                color=(0.15, 0.2, 0.25), colw=260)
    usable = b.m("MULTIPLY", b.sat(G["Mask"]), b.m("LESS_THAN", ta, 0.6))
    v = b.mixf(usable, 1.0, G["Hair Alpha"], "hair visibility")
    cv = b.m("MULTIPLY", c, v)
    w = b.m("MULTIPLY", b.m("MULTIPLY", zone, b.m("GREATER_THAN", ta, 0.001)), G["On"], label="weight")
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
    organize(g, b, go)
    return g


sc = bpy.context.scene
vl = bpy.context.view_layer
existing = getattr(sc, "compositing_node_group", None)
if existing is not None and existing.name != COMP:
    result = {"skipped": "scene already uses compositor " + existing.name}
else:
    rg = rim_group()
    sg = see_through_group()
    t = comp_group(COMP)
    sock(t, "Image", "OUTPUT", C)
    b2 = B(t, 0, 0)
    sc.render.film_transparent = True
    for layer in sc.view_layers:
        layer.use_pass_environment = True
        layer.use_pass_z = True
        layer.eevee.use_pass_transparent = True
        if AOV not in layer.aovs:
            a = layer.aovs.add()
            a.name = AOV
            a.type = "VALUE"
    rl = b2.new("CompositorNodeRLayers")
    sn = b2.new("CompositorNodeGroup", ST)
    sn.node_tree = sg
    sn.name = ST
    t.links.new(rl.outputs["Image"], sn.inputs["Image"])
    t.links.new(rl.outputs["Transparent"], sn.inputs["Transparent"])
    t.links.new(rl.outputs[AOV], sn.inputs["Mask"])
    n = b2.new("CompositorNodeGroup", RIM)
    n.node_tree = rg
    n.name = RIM
    t.links.new(sn.outputs["Image"], n.inputs["Image"])
    t.links.new(sn.outputs["Alpha"], n.inputs["Alpha"])
    t.links.new(rl.outputs["Environment"], n.inputs["Environment"])
    t.links.new(rl.outputs["Depth"], n.inputs["Depth Pass"])
    o = b2.new("NodeGroupOutput")
    t.links.new(n.outputs["Image"], o.inputs["Image"])
    organize(t, b2, o)
    sc.compositing_node_group = t
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.shading.use_compositor = "ALWAYS"
    result = {"compositor": t.name, "rim": rg.name}
