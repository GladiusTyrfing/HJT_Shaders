import bpy

NAME = "HJT Mask Blur"
VERSION = 1
INTERVAL = 0.2
BLADES = {3: "TRIANGLE", 4: "SQUARE", 5: "PENTAGON", 6: "HEXAGON", 7: "HEPTAGON", 8: "OCTAGON"}
SOCKETS = (("Mask", "NodeSocketFloat", 0.0), ("Depth", "NodeSocketFloat", 1.0), ("Focus Distance", "NodeSocketFloat", 1.0),
           ("Blur Size", "NodeSocketFloat", 0.0), ("Depth of Field", "NodeSocketBool", False))


class _Build:
    def __init__(self, tree):
        self.t, self.frame, self.x = tree, None, 0.0

    def section(self, label):
        self.frame = self.t.nodes.new("NodeFrame")
        self.frame.label = label
        self.col = 0
        self.x += 120.0

    def node(self, kind, label="", row=0, step=True, **props):
        n = self.t.nodes.new(kind)
        n.label = label
        for k, v in props.items():
            setattr(n, k, v)
        n.parent = self.frame
        n.location = (self.x, -row * 230.0)
        if step:
            self.x += 220.0
        return n

    def inputs(self, *names):
        n = self.node("NodeGroupInput")
        for s in n.outputs:
            s.hide = s.name not in names
        return n.outputs

    def put(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, sock)
        else:
            sock.default_value = v

    def math(self, op, a, b=None, label="", row=0, clamp=False):
        n = self.node("ShaderNodeMath", label, row, operation=op, use_clamp=clamp)
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        return n.outputs[0]

    def scale(self, img, factor, label, kind, row=0, step=True):
        n = self.node("CompositorNodeScale", label, row, step)
        self.put(n.inputs["Image"], img)
        for k, v in (("Type", "Relative"), ("X", factor), ("Y", factor), ("Interpolation", kind), ("Extension X", "Extend"), ("Extension Y", "Extend")):
            n.inputs[k].default_value = v
        return n.outputs["Image"]


def blur_group():
    old = bpy.data.node_groups.get(NAME)
    if old is not None and old.library is None and old.get("hjt_version") == VERSION:
        return old
    t = bpy.data.node_groups.new(NAME, "CompositorNodeTree")
    for name, kind, v in SOCKETS:
        t.interface.new_socket(name, in_out="INPUT", socket_type=kind).default_value = v
    t.interface.new_socket("Mask", in_out="OUTPUT", socket_type="NodeSocketFloat")
    b = _Build(t)
    b.section("The Camera's Blur At Half Size")
    i = b.inputs("Mask", "Depth")
    mask = b.scale(i["Mask"], 0.5, "half size", "Bilinear", step=False)
    depth = b.scale(i["Depth"], 0.5, "half size depth", "Nearest", row=1)
    blur = b.node("CompositorNodeDefocus", "camera blur", use_zbuffer=True, mute=True)
    blur.name = NAME
    b.put(blur.inputs["Image"], mask)
    b.put(blur.inputs["Z"], depth)
    soft = b.scale(blur.outputs["Image"], 2.0, "full size", "Bilinear")
    b.section("Sharp Where The Picture Is In Focus")
    i = b.inputs("Mask", "Depth", "Focus Distance", "Blur Size")
    info = b.node("CompositorNodeImageInfo", "picture size", 1, False)
    b.put(info.inputs[0], i["Mask"])
    near = b.math("MAXIMUM", i["Depth"], 1e-4)
    off = b.math("ABSOLUTE", b.math("SUBTRACT", 1.0, b.math("DIVIDE", i["Focus Distance"], near)), label="out of focus")
    size = b.node("ShaderNodeSeparateXYZ", "height", 1, False)
    b.put(size.inputs[0], next(s for s in info.outputs if "Dimension" in s.name or "Resolution" in s.name))
    px = b.math("MULTIPLY", b.math("MULTIPLY", off, i["Blur Size"]), size.outputs[1], "blur radius (px)")
    part = b.math("DIVIDE", b.math("SUBTRACT", px, 0.75), 1.25, "blurred part", clamp=True)
    mix = b.node("ShaderNodeMix", "sharp or blurred", data_type="FLOAT")
    for s, v in zip([s for s in mix.inputs if s.enabled], (part, i["Mask"], soft)):
        b.put(s, v)
    b.section("Only With Depth Of Field")
    i = b.inputs("Mask", "Depth of Field")
    sw = b.node("GeometryNodeSwitch", "depth of field", input_type="FLOAT")
    for s, v in zip(sw.inputs, (i["Depth of Field"], i["Mask"], mix.outputs[0])):
        b.put(s, v)
    out = b.node("NodeGroupOutput")
    b.put(out.inputs[0], sw.outputs[0])
    t["hjt_version"] = VERSION
    if old is not None:
        old.user_remap(t)
        bpy.data.node_groups.remove(old)
        t.name = NAME
    return t


def add_blur(tree, layers, mask, **place):
    n = tree.nodes.new("CompositorNodeGroup")
    n.node_tree = blur_group()
    n.label = "blurred with camera"
    for k, v in place.items():
        setattr(n, k, v)
    tree.links.new(mask, n.inputs["Mask"])
    tree.links.new(layers.outputs["Depth"], n.inputs["Depth"])
    return n


def blurs(scene):
    return [n for e in scene.compositor_effects if e.node_group is not None and e.node_group.library is None
            for n in e.node_group.nodes if n.type == "GROUP" and n.node_tree is not None and n.node_tree.name == NAME]


def _put(o, k, v):
    old = getattr(o, k)
    if abs(old - v) > 1e-4 * max(1.0, abs(v)) if isinstance(v, float) else old != v:
        setattr(o, k, v)


def _focus_distance(cam):
    d = cam.data.dof
    o = d.focus_object
    if o is None:
        return d.focus_distance
    pb = o.pose.bones.get(d.focus_subtarget) if d.focus_subtarget and o.pose else None
    at = o.matrix_world @ pb.head if pb else o.matrix_world.translation
    m = cam.matrix_world
    return abs((at - m.translation).dot(m.col[2].xyz.normalized()))


def _blur_size(scene, cam, dist):
    if cam.data.type == "ORTHO":
        return 1000.0
    r, lens = scene.render, cam.data.lens / 1000.0
    p = cam.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(), x=r.resolution_x, y=r.resolution_y,
                               scale_x=r.pixel_aspect_x, scale_y=r.pixel_aspect_y)
    return lens / max(cam.data.dof.aperture_fstop, 0.01) * abs(p[1][1]) / (4.0 * max(dist - lens, 1e-4))


def follow(scene, looking, render=False):
    nodes = blurs(scene)
    if not nodes:
        return False
    cam = scene.camera
    dof = cam.data.dof if looking and cam is not None and cam.type == "CAMERA" else None
    on = dof is not None and dof.use_dof and not (render and scene.eevee.use_bokeh_jittered)
    vals = {"Depth of Field": on}
    blur = nodes[0].node_tree.nodes.get(NAME)
    _put(blur, "mute", not on)
    if on:
        dist = _focus_distance(cam)
        vals.update({"Focus Distance": dist, "Blur Size": _blur_size(scene, cam, dist)})
        _put(blur, "f_stop", min(max(dof.aperture_fstop, 0.01), 128.0))
        _put(blur, "blur_max", scene.eevee.bokeh_max_size * 0.5)
        _put(blur, "bokeh", BLADES.get(dof.aperture_blades, "CIRCLE"))
        _put(blur, "angle", dof.aperture_rotation)
    for n in nodes:
        for k, v in vals.items():
            _put(n.inputs[k], "default_value", v)
    return True


def _score(area):
    sp = area.spaces.active
    shade = {"RENDERED": 2, "MATERIAL": 1}.get(sp.shading.type, 0)
    return shade > 0, sp.region_3d.view_perspective == "CAMERA", shade, area.width * area.height


def main_view():
    views = [(win.scene, a) for win in bpy.context.window_manager.windows for a in win.screen.areas if a.type == "VIEW_3D"]
    if not views:
        return None, False
    scene, area = max(views, key=lambda v: _score(v[1]))
    return scene, area.spaces.active.region_3d.view_perspective == "CAMERA" and scene.camera is not None


def _tick():
    if bpy.app.is_job_running("RENDER"):
        return INTERVAL
    try:
        scene, looking = main_view()
        if scene is not None and not follow(scene, looking) and not any(map(blurs, bpy.data.scenes)):
            return None
    except Exception:
        pass
    return INTERVAL


def watch():
    if not bpy.app.timers.is_registered(_tick):
        bpy.app.timers.register(_tick, first_interval=INTERVAL, persistent=True)


@bpy.app.handlers.persistent
def hjt_shaders_mask_focus(scene, *_):
    follow(scene, True, True)


def _drop():
    for h in list(bpy.app.handlers.render_pre):
        if getattr(h, "__name__", "") == "hjt_shaders_mask_focus":
            bpy.app.handlers.render_pre.remove(h)


def register():
    _drop()
    bpy.app.handlers.render_pre.append(hjt_shaders_mask_focus)


def unregister():
    _drop()
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)