import re
import time

import bpy

from .. import core
from . import bodies
from . import body
from . import edit
from . import face
from . import face_looks
from . import face_view
from . import frames
from . import merge
from . import offsets
from . import parts
from . import remove
from . import settings
from . import snap

SID = "rig"
NAMES = ("{} Rig", "{} Rig Widgets")
HIDDEN = merge.HIDDEN


def show(context, p, col):
    return col is not None and bodies.rig_data(getattr(p, "ID", None)) is not None


def _rigify_on(context):
    return "rigify" in context.preferences.addons


def _layers(rig):
    out = []
    for c in rig.data.collections_all:
        if c.name in HIDDEN or c.name.startswith("Face (") or not c.bones:
            continue
        out.append(c)
    return out


def draw(layout, context, p, col):
    if not _rigify_on(context):
        c = layout.column(align=True)
        c.label(text="The rig is built with Rigify, which comes with Blender.", icon="INFO")
        c.operator("hjt_shaders.rig_enable_rigify", icon="CHECKMARK")
        if not body.has_rig(col):
            return
    rigs = body.rigs_of(col)
    if not body.has_rig(col):
        why = body.can_rig(col, context)
        r = layout.row()
        r.enabled = why is None
        op = r.operator("hjt_shaders.rig_body", icon="ARMATURE_DATA")
        op.model = col.name
        if why:
            layout.label(text=why, icon="INFO")
        return
    r = layout.row(align=True)
    r.scale_y = 1.3
    op = r.operator("hjt_shaders.rig_revert", icon="LOOP_BACK")
    op.model = col.name
    if rigs:
        op = r.operator("hjt_shaders.rig_edit", icon="PREFERENCES")
        op.model = col.name
        op.rig = body.picked(col).name
    if not rigs:
        layout.label(text="The rig is missing; Revert brings the original back", icon="INFO")
        return
    if any(body.is_old(x) for x in rigs):
        layout.label(text="Made with an older version: Revert, then rig again", icon="INFO")
    rig = body.picked(col)
    box = layout.box()
    box.label(text="Characters" if len(rigs) > 1 else "Character")
    c = box.column(align=True)
    for x in rigs:
        b = c.row(align=True)
        hidden = body.is_hidden(x)
        op = b.operator("hjt_shaders.rig_body_show", text="", icon="HIDE_ON" if hidden else "HIDE_OFF", depress=not hidden)
        op.model = col.name
        op.rig = x.name
        op.show = hidden
        if len(rigs) > 1:
            op = b.operator("hjt_shaders.rig_body_pick", text=x.get(body.KEY_NAME) or x.name, depress=x == rig)
            op.model = col.name
            op.rig = x.name
        else:
            b.label(text=x.get(body.KEY_NAME) or x.name)
    face_view.draw(layout, context, rig)
    limbs = list(snap.limbs(rig))
    if limbs:
        box = layout.box()
        r = box.row()
        r.label(text="IK / FK")
        ts = context.scene.tool_settings
        r.prop(ts, "use_keyframe_insert_auto", text="Auto Keying", icon="RECORD_ON" if ts.use_keyframe_insert_auto else "RECORD_OFF")
        c = box.column(align=True)
        frames.draw(c, context, LABEL_W)
        c.separator()
        for lb in limbs:
            pb = rig.pose.bones[lb.props_bone]
            sp = c.split(factor=LABEL_W, align=True)
            sp.label(text=lb.label)
            r = sp.row(align=True)
            r.prop(pb, '["IK_FK"]', text="IK - FK", slider=True)
            fk = pb.get("IK_FK", 0.0) >= 0.5
            both = frames.whole(context) or (fk and snap.follows(rig, lb) > 0.0)
            for to in ("IK", "FK") if both else ("IK" if fk else "FK",):
                op = r.operator("hjt_shaders.rig_snap", text="To " + to, icon="SNAP_ON")
                op.rig = rig.name
                op.limb = lb.label
                op.to = to
    settings.draw(layout, rig, LABEL_W)
    shown = _layers(rig)
    if shown:
        _draw_layers(layout, rig, _layer_rows(shown))
    r = layout.row(align=True)
    op = r.operator("hjt_shaders.rig_reset_pose", icon="LOOP_BACK")
    op.rig = rig.name
    r.operator("hjt_shaders.rig_report", icon="TEXT").model = col.name


LABEL_W = 0.25
LAYER_GROUPS = (("Face", ((face.UPPER, "Upper"), (face.MOUTH, "Mouth"), (face.EYES, "Eyes"))),
                ("Torso", (("Torso", "Main"), (merge.TORSO_FK, "FK"), ("Torso (Tweak)", "Tweak"))),
                ("Fingers", (("Fingers", "Main"), ("Fingers (Detail)", "Detail"))),
                ("Main", (("Root", "Root"), (offsets.LAYER, "Offsets"))))
LIMB_LAYER = re.compile(r"^(Arm|Leg)( \d+)?\.([LR]) \((.+)\)$")
LIMB_PARTS = ("IK", "FK", "Tweak")
PART_NAMES = {parts.WEAPON: "Weapons"}


def _layer_button(row, lc, text, starred):
    r = row.row(align=True)
    s = r.row(align=True)
    s.active = lc.is_solo or not starred
    s.prop(lc, "is_visible", text=text, toggle=True)
    r.prop(lc, "is_solo", text="", icon="SOLO_ON" if lc.is_solo else "SOLO_OFF")


def _draw_layers(layout, rig, groups):
    starred = rig.data.collections.is_solo_active
    head, body = layout.panel("hjt_rig_layers", default_closed=False)
    head.label(text="Layers")
    if starred:
        head.operator("hjt_shaders.rig_clear_stars", icon="SOLO_OFF").rig = rig.name
    if body is None:
        return
    c = body.box().column(align=True)
    for i, blocks in enumerate(groups):
        if i:
            c.separator(factor=0.5)
        across = c.split() if len(blocks) > 1 else c
        for title, rows in blocks:
            k = across.column(align=True)
            if title:
                k.label(text=title)
            for items in rows:
                r = k.split() if len(items) > 1 else k.row(align=True)
                for lc, text in items:
                    _layer_button(r, lc, text, starred)


def _layer_rows(layers):
    left = {c.name: c for c in layers}
    take = lambda names: [(left.pop(n), text) for n, text in names if n in left]
    out = [[(title, [items])] for title, names in LAYER_GROUPS for items in [take(names)] if items]
    loose = take([(n, PART_NAMES.get(n, n)) for n in parts.LAYERS])
    limbs = {}
    for n in list(left):
        m = LIMB_LAYER.match(n)
        if m:
            kind, number, side, part = m.groups()
            limbs.setdefault((kind, number or ""), {}).setdefault(side, []).append((left.pop(n), part))
    rank = lambda item: (LIMB_PARTS.index(item[1]) if item[1] in LIMB_PARTS else len(LIMB_PARTS), item[1])
    for k in sorted(limbs):
        both = len(limbs[k]) == 2
        out.append([("%s%s %s" % (*k, s), [[x] for x in items] if both else [items]) for s in sorted(limbs[k]) for items in [sorted(limbs[k][s], key=rank)]])
    if left:
        out.append([("", [[(c, n)] for n, c in left.items()])])
    if loose:
        out.append([("Parts", [loose[i:i + 2] for i in range(0, len(loose), 2)])])
    return out


def _col(self):
    return bpy.data.collections.get(self.model)


class RigOptions:
    fingers: bpy.props.BoolProperty(name="Finger controls", default=body.OPTIONS["fingers"],
                                    description="Controls for every finger. Off: the fingers stay as they are on the hand")
    finger_ik: bpy.props.BoolProperty(name="Finger IK", default=body.OPTIONS["finger_ik"],
                                      description="One extra control at each fingertip that bends the whole finger. Turn it on per hand or finger in Rig Settings")
    fixes: bpy.props.BoolProperty(name="Joint fixes", default=body.OPTIONS["fixes"],
                                  description="Elbows, knees, hips and shoulders keep their shape when they bend, like in the game")
    tweaks: bpy.props.BoolProperty(name="Arm and leg tweaks", default=body.OPTIONS["tweaks"],
                                   description="Small controls at the shoulder, elbow, wrist, hip, knee and ankle that move, twist or thicken that part on top of the pose")
    stretch: bpy.props.BoolProperty(name="Stretchy arms and legs", default=body.OPTIONS["stretch"],
                                    description="Arms and legs get longer when their IK control is pulled too far")
    poles: bpy.props.BoolProperty(name="Elbow and knee targets", default=body.OPTIONS["poles"],
                                  description="Elbows and knees point at their own control instead of turning with an arrow")
    wrist_pivot: bpy.props.BoolProperty(name="Fingertip pivot", default=body.OPTIONS["wrist_pivot"],
                                        description="An extra hand control that turns the hand around its fingertips, for hands resting on something")
    toe_roll: bpy.props.BoolProperty(name="Toe tip roll", default=body.OPTIONS["toe_roll"],
                                     description="A slider that lets the foot roll over the tip of the toe instead of the ball of the foot")
    pivots: bpy.props.BoolProperty(name="Movable pivots", default=body.OPTIONS["pivots"],
                                   description="An extra control on the torso, hands and feet: put it anywhere, then turn it to rotate them around that point")
    offsets: bpy.props.BoolProperty(name="Offset controls", default=body.OPTIONS["offsets"],
                                    description="Smaller controls inside the main torso control (two) and each hand IK control (one). They add to the main control, so you can keep one motion apart from another")
    face: bpy.props.BoolProperty(name="Face controls", default=body.OPTIONS["face"],
                                 description="Controls on the face for mouth, eyelids and brows, and a target the eyes look at. Every other face shape stays a normal shape key on the mesh")

    face_look: bpy.props.EnumProperty(name="Face design", default=body.OPTIONS["face_look"], items=face_looks.LOOKS,
                                      description="How the face controls look. You can switch at any time on the HJT_Rigs page; the expression and the animation stay")

    def draw_options(self, layout):
        for title, keys in (("Body", ("fixes", "offsets")), ("Face", ("face",)), ("Arms and legs", ("tweaks", "poles", "stretch", "wrist_pivot", "toe_roll", "pivots"))):
            box = layout.box()
            box.label(text=title)
            c = box.column()
            for k in keys:
                c.prop(self, k)
            if title == "Face":
                r = c.row(align=True)
                r.enabled = self.face
                r.prop(self, "face_look", expand=True)
        box = layout.box()
        box.label(text="Fingers")
        c = box.column()
        c.prop(self, "fingers")
        r = c.row()
        r.enabled = self.fingers
        r.prop(self, "finger_ik")

    def chosen(self):
        return {k: getattr(self, k) for k in body.OPTIONS}


class HJT_OT_rig_body(RigOptions, bpy.types.Operator):
    bl_idname = "hjt_shaders.rig_body"
    bl_label = "Rig Body"
    bl_description = ("Choose what the rig has, then rig this model: IK/FK arms and legs, spine, head and fingers. "
                      "The rig replaces the model's own armature, one rig per character. Revert brings the original back")
    bl_options = {"REGISTER", "UNDO"}
    model: bpy.props.StringProperty(options={"HIDDEN"})
    who: bpy.props.StringProperty(options={"HIDDEN", "SKIP_SAVE"})

    def invoke(self, context, event):
        col = _col(self)
        why = body.can_rig(col, context) if col is not None else "Pick a model first"
        if why:
            self.report({"ERROR"}, why)
            return {"CANCELLED"}
        self.who = "\n".join(body.names(col))
        return context.window_manager.invoke_props_dialog(self, width=320, title="Rig %s" % col.name, confirm_text="Rig")

    def draw(self, context):
        layout = self.layout
        who = [n for n in self.who.split("\n") if n]
        if len(who) > 1:
            box = layout.box()
            box.label(text="%d characters, one rig each" % len(who), icon="ARMATURE_DATA")
            c = box.column(align=True)
            for n in who:
                c.label(text=n, icon="DOT")
        self.draw_options(layout)

    def execute(self, context):
        col = _col(self)
        if col is None:
            return {"CANCELLED"}
        try:
            rigs = body.rig_body(context, col, self.chosen())
        except body.RigError as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}
        self.report({"INFO"}, "Rigged %s (%d %s)" % (col.name, len(rigs), "rigs" if len(rigs) > 1 else "rig"))
        return {"FINISHED"}


class HJT_OT_rig_edit(RigOptions, bpy.types.Operator):
    bl_idname = "hjt_shaders.rig_edit"
    bl_label = "Edit"
    bl_description = "Add or remove parts of this rig, such as finger IK, stretch or extra pivots. The pose, the animation and everything attached to the rig stay"
    bl_options = {"REGISTER", "UNDO"}
    model: bpy.props.StringProperty(options={"HIDDEN"})
    rig: bpy.props.StringProperty(options={"HIDDEN"})
    all_rigs: bpy.props.BoolProperty(name="All characters", default=False, options={"SKIP_SAVE"},
                                     description="Give every character of this model the same parts")

    def _find(self):
        col = _col(self)
        rigs = body.rigs_of(col)
        return col, rigs, next((r for r in rigs if r.name == self.rig), None) or body.picked(col)

    def invoke(self, context, event):
        col, rigs, rig = self._find()
        why = edit.why_not(context, col, rig) if col is not None else "Pick a model first"
        if why:
            self.report({"ERROR"}, why)
            return {"CANCELLED"}
        self.rig = rig.name
        for k, v in edit.offered(col, rig).items():
            setattr(self, k, v)
        return context.window_manager.invoke_props_dialog(self, width=320, title="Edit %s" % rig.name, confirm_text="Apply")

    def draw(self, context):
        if len(self._find()[1]) > 1:
            self.layout.prop(self, "all_rigs")
        self.draw_options(self.layout)

    def execute(self, context):
        col, rigs, rig = self._find()
        if rig is None:
            return {"CANCELLED"}
        names, done = [r.name for r in rigs] if self.all_rigs else [rig.name], []
        for n in names:
            try:
                if edit.apply(context, col, bpy.data.objects[n], self.chosen())[1]:
                    done.append(n)
            except body.RigError as e:
                self.report({"ERROR"}, "%s: %s" % (n, e))
                return {"FINISHED"} if done else {"CANCELLED"}
        self.report({"INFO"}, "Updated %s" % ", ".join(done) if done else "Nothing changed")
        return {"FINISHED"}


class HJT_OT_rig_revert(bpy.types.Operator):
    bl_idname = "hjt_shaders.rig_revert"
    bl_label = "Revert to original"
    bl_description = "Removes the rig and brings back the model's own armature. The rig's animation is kept in the file"
    bl_options = {"REGISTER", "UNDO"}
    model: bpy.props.StringProperty()

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(
            self, event, title="Revert to original",
            message="Removes the rig and brings back the model's own armature. The rig's animation is kept in the file.",
            confirm_text="Revert")

    def execute(self, context):
        col = _col(self)
        if col is None:
            return {"CANCELLED"}
        try:
            kept = remove.remove_rig(context, col)
        except body.RigError as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}
        names = ", ".join(kept[:4]) + (" and %d more" % (len(kept) - 4) if len(kept) > 4 else "")
        self.report({"INFO"}, "Original armature is back" + (" (the rig's animation is kept: %s)" % names if kept else ""))
        return {"FINISHED"}


class HJT_OT_rig_body_pick(bpy.types.Operator):
    bl_idname = "hjt_shaders.rig_body_pick"
    bl_label = "Body"
    bl_description = "Show this character's rig controls and layers (and select its rig)"
    bl_options = {"REGISTER", "UNDO"}
    model: bpy.props.StringProperty()
    rig: bpy.props.StringProperty()

    def execute(self, context):
        rigs = body.rigs_of(_col(self))
        rig = next((r for r in rigs if r.name == self.rig), None)
        if rig is None:
            return {"CANCELLED"}
        rigs[0][body.KEY_PICK] = rig.get(body.KEY_BODY)
        vl = context.view_layer
        if context.mode == "OBJECT" and rig.name in vl.objects and rig.visible_get():
            for o in context.selected_objects:
                o.select_set(False)
            rig.select_set(True)
            vl.objects.active = rig
        return {"FINISHED"}

class HJT_OT_rig_body_show(bpy.types.Operator):
    bl_idname = "hjt_shaders.rig_body_show"
    bl_label = "Show/hide character"
    bl_description = "Show or hide this character in the viewport and in renders: its meshes, their outlines and its rig"
    bl_options = {"REGISTER", "UNDO"}
    model: bpy.props.StringProperty()
    rig: bpy.props.StringProperty()
    show: bpy.props.BoolProperty(default=True)

    def execute(self, context):
        col = _col(self)
        rig = next((r for r in body.rigs_of(col) if r.name == self.rig), None)
        if rig is None:
            return {"CANCELLED"}
        body.show_body(context, col, rig, self.show)
        return {"FINISHED"}


class HJT_OT_rig_clear_stars(bpy.types.Operator):
    bl_idname = "hjt_shaders.rig_clear_stars"
    bl_label = "Clear stars"
    bl_description = "Take the star off every layer, so the layers that are switched on show again"
    bl_options = {"REGISTER", "UNDO"}
    rig: bpy.props.StringProperty()

    def execute(self, context):
        rig = snap.rig_named(self.rig)
        if rig is None:
            return {"CANCELLED"}
        for c in rig.data.collections_all:
            c.is_solo = False
        return {"FINISHED"}


class HJT_OT_rig_enable_rigify(bpy.types.Operator):
    bl_idname = "hjt_shaders.rig_enable_rigify"
    bl_label = "Turn on Rigify"
    bl_description = "Turn on the Rigify add-on that comes with Blender (needed to build the rig)"

    def execute(self, context):
        import addon_utils
        addon_utils.enable("rigify", default_set=True, persistent=True)
        if not _rigify_on(context):
            self.report({"ERROR"}, "Rigify could not be turned on; turn it on in Preferences > Add-ons")
            return {"CANCELLED"}
        return {"FINISHED"}


CLASSES = [HJT_OT_rig_body, HJT_OT_rig_edit, HJT_OT_rig_revert, HJT_OT_rig_body_pick, HJT_OT_rig_body_show,
           HJT_OT_rig_clear_stars, HJT_OT_rig_enable_rigify]


PAGE = "RIGS"


def page(layout, context):
    began = time.perf_counter()
    _page(layout, context)
    face_view.spent("page", time.perf_counter() - began)


def _page(layout, context):
    from .. import ui_kit
    p, act = core.shown(context)
    if p is None:
        layout.label(text="Rigs are not ready for this game yet", icon="INFO")
        return
    col = layout.column()
    ui_kit.draw_models(col, context, p, act, notes=False)
    if bodies.rig_data(p.ID) is None:
        col.label(text="Rigs are not ready for this game yet", icon="INFO")
        return
    if act is None:
        col.label(text="Pick a model in the list", icon="INFO")
        return
    col.separator(factor=0.5)
    body = ui_kit.section(col, p.ID, SID, act.name, "ARMATURE_DATA", False, card=True)
    if body:
        draw(body, context, p, act)


def hook():
    from .. import ui as studio
    if hasattr(studio, "add_page"):
        studio.add_page(PAGE, "HJT_Rigs", "Rig your models: IK/FK, layers and rig reports", "ARMATURE_DATA", 2, page)
    extra = getattr(core, "EXTRA_MODEL_NAMES", None)
    if extra is not None:
        for n in NAMES:
            if n not in extra:
                extra.append(n)


def unhook():
    from .. import ui as studio
    if hasattr(studio, "remove_page"):
        studio.remove_page(PAGE)
    extra = getattr(core, "EXTRA_MODEL_NAMES", None)
    if extra is not None:
        for n in NAMES:
            while n in extra:
                extra.remove(n)
