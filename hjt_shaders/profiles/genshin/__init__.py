import json
import os
import re

import bpy

from ... import core, gamedata
from . import view_sync

ID = "genshin"
NAME = "Genshin Impact"
DESCRIPTION = "Genshin Character_Base_Uber toon shader (ramp, specular, metal, face SDF, expression flipbook)"
ORDER = 20

HERE = os.path.dirname(__file__)
BUILD = os.path.join(HERE, "build")
SHADER_GROUP = "GI Character"
LIGHT_NAME = "GI_Light"
GROUP_PREFIX = "GI "
SWITCHES = ("Shadow Ramp", "Specular", "Metal", "Emission", "Use Normal Map")
LIGHT_DEFAULTS = {"gi_color_tone": 0.681, "gi_brightness": 1.0, "gi_main_light_ratio": 0.3, "gi_shadow_weight": 0.612,
               "gi_env_intensity": 0.4, "gi_shadow_floor": 0.2, "gi_shadow_filter": 0.006, "gi_shadow_enable": 1.0,
               "gi_cloud_shadow": 1.0}
SCENE_PROPS = {"gi_ambient": (0.1315, 0.2746, 0.5109), "gi_see_through_strength": 1.0, "gi_outline_scale": 1.0,
               "gi_outline_correction": 1.43, "gi_outline_tan": 0.4142, "gi_outline_ortho": 0.0,
               "gi_outline_ortho_h": 1.0, "gi_outline_on": 1.0}
LIGHT_COLOR = (0.71705, 0.76859, 0.866)


def find_model(folder):
    return core.find_model(folder)


def detect(folder):
    fbx = find_model(folder)
    if not fbx:
        return False
    mats = os.path.join(os.path.dirname(fbx), "Materials")
    if not os.path.isdir(mats):
        return False
    norm = _lib()["normalize"]
    for f in os.listdir(mats):
        if f.endswith(".json"):
            with open(os.path.join(mats, f), encoding="utf-8") as fh:
                js = norm(json.load(fh))
            name = (js.get("m_Shader") or {}).get("Name") or ""
            if "miHoYo/" in name and "Character_" in name:
                return True
    return False


def _lib():
    ns = {"__name__": "gi_lib"}
    core.run_script(os.path.join(BUILD, "gi_lib.py"), ns)
    return ns


def run(script, **extra):
    ns = _lib()
    ns["__name__"] = "genshin"
    ns["DATA"] = gamedata.root(ID)
    gamedata.relink(ID)
    ns["LIGHT_PROPS"] = LIGHT_DEFAULTS
    ns["SCENE_PROPS"] = SCENE_PROPS
    ns["LIGHT_COLOR"] = LIGHT_COLOR
    ns.update(extra)
    return core.run_script(os.path.join(BUILD, script), ns)


def characters():
    return [c for c in bpy.data.collections if c.get("gs_game") == ID]


def char_ctx(col):
    return {"AGENT": col.name, "MODEL_DIR": col.get("gs_model_dir", "")}


def import_model(fbx, agent, then=None):
    return core.import_model(fbx, agent, "gi_agent", then)


def ensure_shared(force=False):
    out = {}
    if force or SHADER_GROUP not in bpy.data.node_groups:
        out["groups"] = run("build_groups.py")
    out["light"] = run("setup_light.py")
    out["rim"] = run("build_rim.py")
    return out


def _main_tex(col, m):
    p = os.path.join(col.get("gs_model_dir", ""), "Materials", m.name.split(".")[0] + ".json")
    if not os.path.isfile(p):
        return None
    with open(p, encoding="utf-8") as fh:
        tx = (_lib()["normalize"](json.load(fh)).get("m_SavedProperties") or {}).get("m_TexEnvs") or {}
    t = (tx.get("_MainTex") or {}).get("m_Texture") or {}
    return None if t.get("IsNull", True) else t.get("Name")


def outfits(col):
    meshes = [o for o in col.objects if o.type == "MESH"]
    cloths = sorted([o for o in meshes if re.fullmatch(r"Cloth\d+", o.name.split(".")[0])], key=lambda o: o.name)
    if len(cloths) < 2:
        return []
    core_names = ("Body", "Bang", "Hair", "Face", "Face_Eye", "Brow", "Pupil", "EyeStar", "EffectMesh")
    core = [o for o in meshes if o.name.split(".")[0] in core_names]
    core_tex = set().union(*[{_main_tex(col, m) for m in o.data.materials if m} for o in core]) if core else set()
    texs = [({_main_tex(col, m) for m in o.data.materials if m} - {None}) - core_tex for o in cloths]
    groups = [[o] for o in cloths]
    for o in meshes:
        if o in cloths or o in core:
            continue
        ts = {_main_tex(col, m) for m in o.data.materials if m} - {None}
        if not ts:
            continue
        for i, t in enumerate(texs):
            others = set().union(*[x for j, x in enumerate(texs) if j != i])
            if ts <= (t - others):
                groups[i].append(o)
                break
    return groups


def stored_outfits(col):
    try:
        names = json.loads(col.get("gi_outfit_groups", "[]"))
    except ValueError:
        names = []
    return [[bpy.data.objects[n] for n in g if n in bpy.data.objects] for g in names]


def set_outfit(col, index, recompute=False):
    if recompute or "gi_outfit_groups" not in col:
        col["gi_outfit_groups"] = json.dumps([[o.name for o in g] for g in outfits(col)])
    groups = stored_outfits(col)
    if not groups:
        return None
    index = max(0, min(index, len(groups) - 1))
    col["gi_outfit"] = index
    for i, g in enumerate(groups):
        for o in g:
            o.hide_viewport = i != index
            o.hide_render = i != index
    return [[o.name for o in g] for g in groups]


def build_character(col):
    ctx = char_ctx(col)
    if not ctx["MODEL_DIR"] or not os.path.isdir(ctx["MODEL_DIR"]):
        return {"skipped": "no model folder stored, apply it once from its folder"}
    out = {"materials": len(run("build_materials.py", **ctx))}
    fbx = find_model(ctx["MODEL_DIR"])
    if fbx:
        out["eye_cover"] = run("eye_cover.py", FBX=fbx, **ctx)
    out["head"] = run("setup_head.py", **ctx)
    out["see_through"] = run("see_through.py", **ctx)
    out["outfits"] = set_outfit(col, col.get("gi_outfit", 0), recompute=True)
    fo, fm = exp_face(col)
    if fo:
        wire_expression(fo)
        out["expression"] = fo.get("gi_exp", 0)
    out["outline"] = run("build_outline.py", **ctx)
    out["layout"] = run("layout_materials.py", **ctx)
    return out


def show(name):
    def walk(lc):
        yield lc
        for c in lc.children:
            yield from walk(c)
    names = {c.name for c in characters()}
    for lc in walk(bpy.context.view_layer.layer_collection):
        if lc.name in names:
            lc.exclude = lc.name != name
    gs = getattr(bpy.context.scene, "hjt_shaders", None)
    if gs is not None and name in names:
        try:
            gs.character = name
        except Exception:
            pass


def apply(context, folder, then=None):
    fbx = find_model(folder)
    if not fbx:
        raise RuntimeError("no model (.fbx, .uemodel, .obj) in " + folder)
    agent = os.path.splitext(os.path.basename(fbx))[0]

    def finish(col, imported):
        col["gs_game"] = ID
        col["gs_model_dir"] = os.path.dirname(fbx)
        show(agent)
        info = {"imported": imported, "shared": ensure_shared()}
        info.update(build_character(col))
        return agent, info

    if then is not None:
        col, imported = import_model(fbx, agent, then=lambda c: then(*finish(c, "hjt_fbx_plus")))
        if imported == "pending":
            return agent, {"pending": "Importing with HJT FBX+"}
    else:
        col, imported = import_model(fbx, agent)
    return finish(col, imported)


def rebuild(context):
    out = {"shared": ensure_shared(force=True)}
    for col in characters():
        out[col.name] = build_character(col)
    return out


def _shader_nodes(col):
    seen = set()
    for o in col.objects:
        if o.type != "MESH":
            continue
        for m in o.data.materials:
            if not m or not m.node_tree or m.name in seen:
                continue
            seen.add(m.name)
            for n in m.node_tree.nodes:
                if n.type == "GROUP" and n.node_tree and n.node_tree.name == SHADER_GROUP:
                    yield m, n


FEATURES = ("See Through", "Hair Shadow", "Eye Uber", "Alpha Blend")


def _visible(col):
    def walk(lc):
        yield lc
        for c in lc.children:
            yield from walk(c)
    lc = next((l for l in walk(bpy.context.view_layer.layer_collection) if l.collection == col), None)
    return bool(lc) and not lc.exclude


def _active(context):
    cs = characters()
    col = bpy.data.collections.get(context.scene.hjt_shaders.character)
    if col and col in cs and _visible(col):
        return col
    vis = [c for c in cs if _visible(c)]
    if vis:
        return vis[0]
    if col and col in cs:
        return col
    return cs[0] if cs else None


def _uses(m, feature):
    return feature in m.get("gi_feat", "").split(",")


class HJT_OT_gi_show(bpy.types.Operator):
    bl_idname = "hjt_shaders.gi_show"
    bl_label = "Show Character"
    bl_description = ("Click: make this the active character (the panel edits it) and show it, other characters stay visible. "
                      "Ctrl+Click: show only this character (keeps Blender light)")
    name: bpy.props.StringProperty()
    solo: bpy.props.BoolProperty(options={"SKIP_SAVE"})

    def invoke(self, context, event):
        self.solo = event.ctrl
        return self.execute(context)

    def execute(self, context):
        if self.solo:
            show(self.name)
        else:
            core.set_char_visible(self.name, True)
        context.scene.hjt_shaders.character = self.name
        return {"FINISHED"}


class HJT_OT_gi_rebuild_char(bpy.types.Operator):
    bl_idname = "hjt_shaders.gi_rebuild_char"
    bl_label = "Rebuild Character"
    bl_description = "Rebuild this character's materials, head frame, eye cover and see-through from its model folder"
    name: bpy.props.StringProperty()

    def execute(self, context):
        col = bpy.data.collections.get(self.name)
        ensure_shared()
        info = build_character(col)
        print("[HJT_Shaders] genshin", self.name, info)
        if "skipped" in info:
            self.report({"WARNING"}, info["skipped"])
        return {"FINISHED"}


class HJT_OT_gi_switch(bpy.types.Operator):
    bl_idname = "hjt_shaders.gi_switch"
    bl_label = "Toggle Shader Feature"
    bl_description = "Turn a shader feature on or off on the active character (special features only on the materials built with them)"
    name: bpy.props.StringProperty()
    switch: bpy.props.StringProperty()
    value: bpy.props.BoolProperty()

    def execute(self, context):
        for m, n in _shader_nodes(bpy.data.collections.get(self.name)):
            if self.switch in FEATURES and not _uses(m, self.switch):
                continue
            if self.switch in n.inputs:
                n.inputs[self.switch].default_value = self.value
        return {"FINISHED"}


class HJT_OT_gi_outfit(bpy.types.Operator):
    bl_idname = "hjt_shaders.gi_outfit"
    bl_label = "Set Outfit"
    bl_description = "Show this outfit (ClothNN mesh and the meshes that only use its textures) and hide the others"
    name: bpy.props.StringProperty()
    index: bpy.props.IntProperty()

    def execute(self, context):
        set_outfit(bpy.data.collections.get(self.name), self.index)
        return {"FINISHED"}


class HJT_OT_gi_select_light(bpy.types.Operator):
    bl_idname = "hjt_shaders.gi_select_light"
    bl_label = "Select Light"
    bl_description = "Select the Genshin sun to rotate it"

    def execute(self, context):
        sun = bpy.data.objects.get("GI_Light")
        if sun:
            for o in context.selected_objects:
                o.select_set(False)
            sun.select_set(True)
            context.view_layer.objects.active = sun
        return {"FINISHED"}


EXP_SLOTS = (("gi_exp_pick", "gi_exp", "Off"), ("gi_exp_pick_left", "gi_exp_left", "Same as right"),
             ("gi_exp_pick_add", "gi_exp_add", "None"), ("gi_exp_pick_add_left", "gi_exp_add_left", "Same as right"))
_exp = {"prev": None, "items": {}, "rows": {}}


def exp_face(col):
    if not col:
        return None, None
    for o in col.objects:
        if o.type != "MESH" or o.name.split(".")[0] != "Face_Eye":
            continue
        m = next((m for m in o.data.materials if m and _uses(m, "Expression")), None)
        if m:
            return o, m
    return None, None


def _cells(path, rows):
    key = "%s|%d" % (path, rows)
    if key in _exp["items"]:
        return _exp["items"][key]
    import bpy.utils.previews
    if _exp["prev"] is None:
        _exp["prev"] = bpy.app.driver_namespace.get("_gi_exp_previews") or bpy.utils.previews.new()
        bpy.app.driver_namespace["_gi_exp_previews"] = _exp["prev"]
    img = bpy.data.images.load(path, check_existing=True) if path and os.path.isfile(path) else None
    out = []
    if img and img.size[0] > 0:
        import array
        w, h = img.size
        px = array.array("f", [0.0]) * (w * h * 4)
        img.pixels.foreach_get(px)
        cw, ch = w // rows, h // rows
        s = 64
        for i in range(rows * rows):
            c, r = i % rows, rows - 1 - i // rows
            buf = array.array("f", [0.0]) * (s * s * 4)
            seen = False
            for y in range(s):
                sy = r * ch + y * ch // s
                for x in range(s):
                    sx = c * cw + x * cw // s
                    j = (sy * w + sx) * 4
                    a = px[j + 3]
                    seen = seen or a > 0.05
                    k = (y * s + x) * 4
                    buf[k] = px[j] * a + 1.0 - a
                    buf[k + 1] = px[j + 1] * a + 1.0 - a
                    buf[k + 2] = px[j + 2] * a + 1.0 - a
                    buf[k + 3] = 1.0
            if not seen:
                continue
            name = "%s#%d" % (key, i)
            pv = _exp["prev"].get(name) or _exp["prev"].new(name)
            pv.image_size = (s, s)
            pv.image_pixels_float.foreach_set(buf)
            pv.icon_size = (s, s)
            pv.icon_pixels_float.foreach_set(buf)
            out.append((i, pv.icon_id))
    _exp["items"][key] = out
    return out


def _exp_items(off):
    def items(self, context):
        lst = [("0", off, "", "X", 0)]
        try:
            o, m = exp_face(_active(context)) if context else (None, None)
        except (ReferenceError, AttributeError, KeyError):
            o, m = None, None
        if m and m.node_tree:
            rows = 8
            n = next((n for _, n in _shader_nodes_mat(m)), None)
            if n and "Exp Atlas Rows" in n.inputs:
                rows = max(1, int(round(n.inputs["Exp Atlas Rows"].default_value)))
            for i, icon in _cells(m.get("gi_exp_atlas", ""), rows):
                lst.append((str(i + 1), "Cell %d" % i, "Atlas cell %d" % i, icon, i + 1))
        _exp["rows"][off] = lst
        return lst
    return items


def _shader_nodes_mat(m):
    for n in m.node_tree.nodes if m.node_tree else ():
        if n.type == "GROUP" and n.node_tree and n.node_tree.name == SHADER_GROUP:
            yield m, n


EXP_PROPS = ("gi_exp", "gi_exp_left", "gi_exp_add", "gi_exp_add_left", "gi_exp_hide_brow")
HIDE_GROUP = "GI Hide Mesh"


def brows(o):
    cols = o.users_collection
    return [b for c in cols for b in c.objects if b.type == "MESH" and b.name.split(".")[0] == "Brow"]


def _input_key(md, name):
    return next((i.identifier for i in md.node_group.interface.items_tree
                 if getattr(i, "in_out", "") == "INPUT" and i.name == name), None)


def _hide_group():
    g = bpy.data.node_groups.get(HIDE_GROUP)
    if g:
        return g
    g = bpy.data.node_groups.new(HIDE_GROUP, "GeometryNodeTree")
    g.is_modifier = True
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Hide", in_out="INPUT", socket_type="NodeSocketBool")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    fr = g.nodes.new("NodeFrame")
    fr.label = "Hide the whole mesh when Hide is on (driven, so it can be keyframed through the driver's source)"
    gi = g.nodes.new("NodeGroupInput")
    dl = g.nodes.new("GeometryNodeDeleteGeometry")
    go = g.nodes.new("NodeGroupOutput")
    for i, nd in enumerate((gi, dl, go)):
        nd.parent = fr
        nd.location = (i * 240, 0)
    g.links.new(gi.outputs["Geometry"], dl.inputs["Geometry"])
    g.links.new(gi.outputs["Hide"], dl.inputs["Selection"])
    g.links.new(dl.outputs["Geometry"], go.inputs["Geometry"])
    return g


def _drive(target, path, src, expr, names):
    target.driver_remove(path)
    d = target.driver_add(path).driver
    d.type = "SCRIPTED"
    for n in names:
        v = d.variables.new()
        v.name = n
        v.type = "SINGLE_PROP"
        v.targets[0].id_type = "OBJECT"
        v.targets[0].id = src
        v.targets[0].data_path = '["%s"]' % n
    d.expression = expr


def wire_expression(o):
    for k in EXP_PROPS:
        if k not in o:
            o[k] = 1 if k == "gi_exp_hide_brow" else 0
        ui = o.id_properties_ui(k)
        ui.update(min=0, max=64 if k != "gi_exp_hide_brow" else 1, soft_min=0)
    md = o.modifiers.get("GI Eye Cover")
    if md and md.node_group:
        key = _input_key(md, "Expression")
        if key:
            _drive(o, 'modifiers["GI Eye Cover"].properties.inputs.%s.value' % key, o, "gi_exp > 0.5", ["gi_exp"])
    for b in brows(o):
        b.hide_viewport = False
        b.hide_render = False
        bm = b.modifiers.get("GI Hide Brow") or b.modifiers.new("GI Hide Brow", "NODES")
        bm.node_group = _hide_group()
        key = _input_key(bm, "Hide")
        _drive(b, 'modifiers["GI Hide Brow"].properties.inputs.%s.value' % key, o,
               "gi_exp > 0.5 and gi_exp_hide_brow > 0.5", ["gi_exp", "gi_exp_hide_brow"])


def key_expression(o, frame):
    for k in EXP_PROPS:
        o.keyframe_insert('["%s"]' % k, frame=frame, group="Expression")
    ad = o.animation_data
    act = ad.action if ad else None
    if not act:
        return
    curves = []
    for lay in getattr(act, "layers", ()):
        for strip in lay.strips:
            for bag in getattr(strip, "channelbags", ()):
                curves += list(bag.fcurves)
    curves += list(getattr(act, "fcurves", ()) or ())
    for fc in curves:
        if fc.data_path.strip('["]') in EXP_PROPS:
            for kp in fc.keyframe_points:
                kp.interpolation = "CONSTANT"


def set_expression(o, prop, value):
    o[prop] = int(value)
    o.update_tag()
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            if area.type == "VIEW_3D":
                area.tag_redraw()


def _exp_get(prop):
    def get(self):
        try:
            o, m = exp_face(_active(bpy.context))
        except (ReferenceError, AttributeError, KeyError):
            return 0
        v = int(o.get(prop, 0)) if o else 0
        ok = {int(x[4]) for x in _exp["rows"].get(dict((p, f) for w, p, f in EXP_SLOTS)[prop], [])} | {0}
        return v if v in ok else 0
    return get


def _exp_set(prop):
    def set_(self, value):
        o, m = exp_face(_active(bpy.context))
        if o:
            set_expression(o, prop, value)
    return set_


def register_extra():
    view_sync.register_extra()
    for wm_prop, prop, off in EXP_SLOTS:
        setattr(bpy.types.WindowManager, wm_prop, bpy.props.EnumProperty(
            name=off, items=_exp_items(off), get=_exp_get(prop), set=_exp_set(prop)))


def unregister_extra():
    view_sync.unregister_extra()
    for wm_prop, prop, off in EXP_SLOTS:
        if hasattr(bpy.types.WindowManager, wm_prop):
            delattr(bpy.types.WindowManager, wm_prop)
    _exp["prev"] = None
    _exp["items"].clear()


class HJT_OT_gi_exp_clear(bpy.types.Operator):
    bl_idname = "hjt_shaders.gi_exp_clear"
    bl_label = "Clear Expression"
    bl_description = "Turn the flipbook expression off and show the normal 3D eyes again"

    def execute(self, context):
        o, m = exp_face(_active(context))
        if o:
            for wm_prop, prop, off in EXP_SLOTS:
                set_expression(o, prop, 0)
        return {"FINISHED"}


class HJT_OT_gi_outline(bpy.types.Operator):
    bl_idname = "hjt_shaders.gi_outline"
    bl_label = "Toggle Outline"
    bl_description = "Show or hide the outline hull on every Genshin character (modifier toggle, no recompile)"
    value: bpy.props.BoolProperty()

    def execute(self, context):
        context.scene["gi_outline_on"] = 1.0 if self.value else 0.0
        for col in characters():
            for o in col.all_objects:
                md = o.modifiers.get("GI Outline") if o.type == "MESH" else None
                if md:
                    md.show_viewport = self.value
                    md.show_render = self.value
        return {"FINISHED"}


class HJT_OT_gi_exp_key(bpy.types.Operator):
    bl_idname = "hjt_shaders.gi_exp_key"
    bl_label = "Key Expression"
    bl_description = "Keyframe all expression values on the current frame (constant: cells snap, never blend)"
    remove: bpy.props.BoolProperty()

    def execute(self, context):
        o, m = exp_face(_active(context))
        if not o:
            return {"CANCELLED"}
        f = context.scene.frame_current
        if self.remove:
            for k in EXP_PROPS:
                try:
                    o.keyframe_delete('["%s"]' % k, frame=f)
                except RuntimeError:
                    pass
        else:
            key_expression(o, f)
        return {"FINISHED"}


class HJT_OT_gi_exp_brow(bpy.types.Operator):
    bl_idname = "hjt_shaders.gi_exp_brow"
    bl_label = "Hide Brows"
    bl_description = "Hide the brow mesh while a flipbook expression is on (the game keeps the brows)"
    value: bpy.props.BoolProperty()

    def execute(self, context):
        o, m = exp_face(_active(context))
        if o:
            set_expression(o, "gi_exp_hide_brow", 1 if self.value else 0)
        return {"FINISHED"}


classes = (HJT_OT_gi_show, HJT_OT_gi_rebuild_char, HJT_OT_gi_switch, HJT_OT_gi_outfit, HJT_OT_gi_select_light,
           HJT_OT_gi_exp_clear, HJT_OT_gi_exp_brow, HJT_OT_gi_exp_key, HJT_OT_gi_outline)


def draw(layout, context):
    cs = characters()
    act = _active(context)
    box = layout.box()
    box.label(text="Characters", icon="OUTLINER_COLLECTION")
    if not cs:
        box.label(text="None yet: pick a model folder and Apply")
    for c in cs:
        row = box.row(align=True)
        op = row.operator("hjt_shaders.gi_show", text=c.name, depress=(c == act),
                          icon="HIDE_OFF" if c == act else "HIDE_ON")
        op.name = c.name
        row.operator("hjt_shaders.gi_rebuild_char", text="", icon="FILE_REFRESH").name = c.name
        if not c.get("gs_model_dir"):
            box.label(text="  no model folder stored: Apply its folder once", icon="INFO")
    if not act:
        return
    groups = stored_outfits(act)
    if groups:
        box = layout.box()
        box.label(text="Outfits: " + act.name, icon="MOD_CLOTH")
        row = box.row(align=True)
        cur = act.get("gi_outfit", 0)
        for i, g in enumerate(groups):
            op = row.operator("hjt_shaders.gi_outfit", text=g[0].name.split(".")[0], depress=(i == cur))
            op.name = act.name
            op.index = i
    nodes = list(_shader_nodes(act))
    if nodes:
        box = layout.box()
        box.label(text="Shader features: " + act.name, icon="NODE_MATERIAL")
        grid = box.grid_flow(columns=2, align=True)
        for sw in SWITCHES + FEATURES:
            use = [(m, n) for m, n in nodes if sw in n.inputs and (sw not in FEATURES or _uses(m, sw))]
            if not use:
                continue
            on = any(n.inputs[sw].default_value for m, n in use)
            op = grid.operator("hjt_shaders.gi_switch", text=sw, depress=on)
            op.name = act.name
            op.switch = sw
            op.value = not on
        mods = [o.modifiers.get("GI Outline") for o in act.all_objects if o.type == "MESH" and o.modifiers.get("GI Outline")]
        if mods:
            on = any(md.show_viewport for md in mods)
            row = box.row(align=True)
            op = row.operator("hjt_shaders.gi_outline", text="Outline", depress=on)
            op.value = not on
            if "gi_outline_scale" in context.scene.keys():
                row.prop(context.scene, '["gi_outline_scale"]', text="Width (1 = game)", slider=True)
        st = [(m, n) for m, n in nodes if _uses(m, "See Through")]
        if st:
            box = layout.box()
            box.label(text="See-through fringe", icon="HIDE_OFF")
            if "gi_see_through_strength" in context.scene.keys():
                box.prop(context.scene, '["gi_see_through_strength"]', text="Strength (0 off, 1 game, 2 double)", slider=True)
            for m, n in st:
                col = box.column(align=True)
                if len(st) > 1:
                    col.label(text=m.name)
                for s, label in (("Hair Transparent Value", "Hair alpha over eyes"),
                                 ("Use Hair Alpha Limitation", "Angle limit (game)")):
                    if s in n.inputs:
                        col.prop(n.inputs[s], "default_value", text=label)
    fo, fm = exp_face(act)
    if fo:
        box = layout.box()
        box.label(text="Expression (flipbook eyes)", icon="MONKEY")
        wm = context.window_manager
        for wm_prop, prop, off in EXP_SLOTS:
            if prop != "gi_exp" and not fo.get("gi_exp", 0):
                continue
            col = box.column(align=True)
            col.label(text={"gi_exp": "Eyes", "gi_exp_left": "Left eye (other cell)",
                            "gi_exp_add": "Addition layer", "gi_exp_add_left": "Addition left"}[prop])
            col.template_icon_view(wm, wm_prop, show_labels=True, scale=4.0, scale_popup=5.0)
        if fo.get("gi_exp", 0):
            hb = fo.get("gi_exp_hide_brow", 1) > 0
            op = box.operator("hjt_shaders.gi_exp_brow", text="Hide brows", depress=hb,
                              icon="HIDE_ON" if hb else "HIDE_OFF")
            op.value = not hb
            box.operator("hjt_shaders.gi_exp_clear", text="Back to normal eyes", icon="LOOP_BACK")
        row = box.row(align=True)
        row.operator("hjt_shaders.gi_exp_key", text="Key expression", icon="KEY_HLT")
        row.operator("hjt_shaders.gi_exp_key", text="", icon="KEY_DEHLT").remove = True
        col = box.column(align=True)
        col.label(text="Animatable values (cell + 1, 0 = off / same)")
        for k, label in (("gi_exp", "Eyes"), ("gi_exp_left", "Left eye"), ("gi_exp_add", "Addition"),
                         ("gi_exp_add_left", "Addition left"), ("gi_exp_hide_brow", "Hide brows")):
            if k in fo:
                col.prop(fo, '["%s"]' % k, text=label)
    sun = bpy.data.objects.get("GI_Light")
    if sun:
        box = layout.box()
        row = box.row()
        row.label(text="Light", icon="LIGHT_SUN")
        row.operator("hjt_shaders.gi_select_light", text="", icon="RESTRICT_SELECT_OFF")
        box.prop(sun, "rotation_euler", text="")
        box.prop(sun.data, "color")
        box.prop(sun.data, "energy")
        for k, label in (("gi_color_tone", "Colour Tone (1 warm, 0 cool)"), ("gi_brightness", "Character Brightness"),
                         ("gi_main_light_ratio", "Light Colour Ratio"), ("gi_shadow_weight", "Scene Shadow Weight"),
                         ("gi_shadow_floor", "Scene Shadow Floor"), ("gi_cloud_shadow", "Cloud Shadow"),
                         ("gi_env_intensity", "Ambient Intensity")):
            if k in sun.data.keys():
                box.prop(sun.data, '["%s"]' % k, text=label)
        if "gi_ambient" in context.scene.keys():
            box.prop(context.scene, '["gi_ambient"]', text="Ambient")


SHOW_OP = "hjt_shaders.gi_show"
REBUILD_OP = "hjt_shaders.gi_rebuild_char"
LIGHT_PROPS = (("gi_color_tone", "Colour Tone (1 warm, 0 cool)", "object"), ("gi_brightness", "Character Brightness", "object"),
               ("gi_main_light_ratio", "Light Colour Ratio", "object"), ("gi_env_intensity", "Ambient Intensity", "object"),
               ("gi_ambient", "Ambient", "scene"))
LIGHT_GROUPS = (("shadow", "Scene shadow", "SHADING_RENDERED", (
    ("gi_shadow_weight", "Scene Shadow Weight", "object"), ("gi_shadow_floor", "Scene Shadow Floor", "object"),
    ("gi_cloud_shadow", "Cloud Shadow", "object"))),)


def active(context):
    return _active(context)


def _draw_outfits(body, context):
    act = _active(context)
    row = body.row(align=True)
    cur = act.get("gi_outfit", 0)
    for i, g in enumerate(stored_outfits(act)):
        op = row.operator("hjt_shaders.gi_outfit", text=g[0].name.split(".")[0], depress=(i == cur))
        op.name = act.name
        op.index = i


def _draw_features(body, context):
    act = _active(context)
    nodes = list(_shader_nodes(act))
    if not nodes:
        body.label(text="No Genshin materials on this character", icon="INFO")
        return
    grid = body.grid_flow(columns=2, align=True)
    for sw in SWITCHES + FEATURES:
        use = [(m, n) for m, n in nodes if sw in n.inputs and (sw not in FEATURES or _uses(m, sw))]
        if not use:
            continue
        on = any(n.inputs[sw].default_value for m, n in use)
        op = grid.operator("hjt_shaders.gi_switch", text=sw, depress=on)
        op.name = act.name
        op.switch = sw
        op.value = not on
    mods = [o.modifiers.get("GI Outline") for o in act.all_objects if o.type == "MESH" and o.modifiers.get("GI Outline")]
    if mods:
        on = any(md.show_viewport for md in mods)
        row = body.row(align=True)
        op = row.operator("hjt_shaders.gi_outline", text="Outline", depress=on)
        op.value = not on
        if "gi_outline_scale" in context.scene.keys():
            row.prop(context.scene, '["gi_outline_scale"]', text="Width (1 = game)", slider=True)


def _draw_see_through(body, context):
    act = _active(context)
    st = [(m, n) for m, n in _shader_nodes(act) if _uses(m, "See Through")]
    if not st:
        body.label(text="No see-through fringe on this character", icon="INFO")
        return
    if "gi_see_through_strength" in context.scene.keys():
        body.prop(context.scene, '["gi_see_through_strength"]', text="Strength (0 off, 1 game, 2 double)", slider=True)
    for m, n in st:
        col = body.column(align=True)
        if len(st) > 1:
            col.label(text=m.name)
        for s, label in (("Hair Transparent Value", "Hair alpha over eyes"), ("Use Hair Alpha Limitation", "Angle limit (game)")):
            if s in n.inputs:
                col.prop(n.inputs[s], "default_value", text=label)


def _draw_rim(body, context):
    t = getattr(context.scene, "compositing_node_group", None)
    n = t.nodes.get("GI Rim Screen") if t is not None and t.name == "GI Compositor" else None
    if n is None:
        body.label(text="Rim needs the Genshin compositor: press Rebuild All", icon="INFO")
        return
    col = body.column(align=True)
    col.prop(n.inputs["On"], "default_value", text="On (1) / off (0)", slider=True)
    col.prop(n.inputs["Strength"], "default_value", text="Strength (1 = game)")
    col.prop(n.inputs["Front Color"], "default_value", text="Lit side")
    col.prop(n.inputs["Back Color"], "default_value", text="Shadow side")
    if "Transparent Background" in n.inputs:
        body.prop(n.inputs["Transparent Background"], "default_value", text="Transparent background (0 world, 1 alpha)",
                  slider=True)
    body.label(text="Screen-space, like the game: works with the viewport compositor", icon="INFO")


def _draw_expression(body, context):
    fo, fm = exp_face(_active(context))
    if not fo:
        body.label(text="No flipbook face on this character", icon="INFO")
        return
    wm = context.window_manager
    for wm_prop, prop, off in EXP_SLOTS:
        if prop != "gi_exp" and not fo.get("gi_exp", 0):
            continue
        col = body.column(align=True)
        col.label(text={"gi_exp": "Eyes", "gi_exp_left": "Left eye (other cell)",
                        "gi_exp_add": "Addition layer", "gi_exp_add_left": "Addition left"}[prop])
        col.template_icon_view(wm, wm_prop, show_labels=True, scale=4.0, scale_popup=5.0)
    if fo.get("gi_exp", 0):
        hb = fo.get("gi_exp_hide_brow", 1) > 0
        op = body.operator("hjt_shaders.gi_exp_brow", text="Hide brows", depress=hb, icon="HIDE_ON" if hb else "HIDE_OFF")
        op.value = not hb
        body.operator("hjt_shaders.gi_exp_clear", text="Back to normal eyes", icon="LOOP_BACK")
    row = body.row(align=True)
    row.operator("hjt_shaders.gi_exp_key", text="Key expression", icon="KEY_HLT")
    row.operator("hjt_shaders.gi_exp_key", text="", icon="KEY_DEHLT").remove = True
    col = body.column(align=True)
    col.label(text="Animatable values (cell + 1, 0 = off / same)")
    for k, label in (("gi_exp", "Eyes"), ("gi_exp_left", "Left eye"), ("gi_exp_add", "Addition"),
                     ("gi_exp_add_left", "Addition left"), ("gi_exp_hide_brow", "Hide brows")):
        if k in fo:
            col.prop(fo, '["%s"]' % k, text=label)


def ui_sections(context):
    act = _active(context)
    out = ["characters"]
    if act and stored_outfits(act):
        out.append(("outfits", "Outfits", "MOD_CLOTH", False, _draw_outfits))
    out += [("features", "Shader features", "NODE_MATERIAL", False, _draw_features),
            "light",
            ("rim", "Rim light", "LIGHT_HEMI", True, _draw_rim),
            "emission",
            ("expression", "Expression (flipbook eyes)", "MONKEY", True, _draw_expression),
            ("see_through", "See-through fringe", "HIDE_OFF", True, _draw_see_through)]
    return out
