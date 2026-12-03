import json
import os
import textwrap

import bpy

from . import releases

HERE = os.path.dirname(os.path.realpath(__file__))
FILE = os.path.join(HERE, "changelog.json")
SEEN_FILE = "changelog_seen.json"
WRAP = 74


def entries():
    try:
        with open(FILE, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return []
    return [e for e in data.get("entries", []) if e.get("id")]


def _seen_path():
    return os.path.join(releases.work_dir("state"), SEEN_FILE)


def seen():
    try:
        with open(_seen_path(), encoding="utf-8") as f:
            return json.load(f).get("id")
    except (OSError, ValueError):
        return None


def mark_seen():
    ents = entries()
    if not ents or not releases.installed():
        return
    try:
        with open(_seen_path(), "w", encoding="utf-8") as f:
            json.dump({"id": ents[0]["id"]}, f)
    except OSError:
        pass


def unseen():
    ents = entries()
    s = seen()
    ids = [e["id"] for e in ents]
    if s in ids:
        return ents[:ids.index(s)]
    return ents[:3]


IMAGES = os.path.join(HERE, "whatsnew")
WRAP_IMG = 50
_PC = {"pc": None}


def _image(name):
    path = os.path.join(IMAGES, name)
    if not name or not os.path.isfile(path):
        return 0
    if _PC["pc"] is None:
        import bpy.utils.previews
        _PC["pc"] = bpy.utils.previews.new()
    pc = _PC["pc"]
    if name not in pc:
        pc.load(name, path, "IMAGE")
    return pc[name].icon_id


def _images_for(e, text):
    low = text.lower()
    out = []
    for it in e.get("images", []):
        if isinstance(it, dict) and it.get("match") and it["match"].lower() in low:
            ic = _image(it.get("file", ""))
            if ic:
                out.append(ic)
    return out


def _lines(layout, text, icon, wrap=WRAP):
    parts = textwrap.wrap(text, wrap) or [""]
    col = layout.column(align=True)
    col.label(text=parts[0], icon=icon)
    for p in parts[1:]:
        col.label(text=p, icon="BLANK1")


def _item(layout, e, text, icon):
    imgs = _images_for(e, text)
    if not imgs:
        _lines(layout, text, icon)
        return
    if len(imgs) == 1:
        sp = layout.split(factor=0.66)
        _lines(sp, text, icon, WRAP_IMG)
        sp.template_icon(icon_value=imgs[0], scale=8.0)
        return
    _lines(layout, text, icon)
    row = layout.row()
    row.label(text="", icon="BLANK1")
    for ic in imgs:
        row.template_icon(icon_value=ic, scale=8.0)


def draw_entry(layout, e):
    box = layout.box()
    title = e.get("title") or e.get("id", "")
    box.label(text="%s   %s" % (title, e.get("date", "")), icon="PACKAGE")
    if e.get("fixed"):
        box.label(text="Fixed")
        for t in e["fixed"]:
            _item(box, e, t, "CHECKMARK")
    if e.get("new"):
        box.label(text="New")
        for t in e["new"]:
            _item(box, e, t, "ADD")


def as_text(ents):
    out = []
    for e in ents:
        title = e.get("title") or e.get("id", "")
        out.append(("HJT_Shaders %s %s" % (title, e.get("date", ""))).strip())
        for key, head in (("fixed", "Fixed"), ("new", "New")):
            if e.get(key):
                out.append("")
                out.append(head)
                out.extend("- " + t for t in e[key])
        out.append("")
    return "\n".join(out).strip() + "\n"


class HJT_OT_copy_whats_new(bpy.types.Operator):
    bl_idname = "hjt_shaders.copy_whats_new"
    bl_label = "Copy What's New"
    bl_description = "Copy these release notes as plain text, ready to paste anywhere"
    show_all: bpy.props.BoolProperty(default=True, options={"SKIP_SAVE"})

    def execute(self, context):
        ents = entries() if self.show_all else unseen()
        if not ents:
            self.report({"WARNING"}, "No release notes to copy")
            return {"CANCELLED"}
        context.window_manager.clipboard = as_text(ents[:6])
        self.report({"INFO"}, "Release notes copied")
        return {"FINISHED"}


def new_lines(remote):
    local = {e["id"]: e for e in entries()}
    out = []
    for e in remote:
        if not isinstance(e, dict) or not e.get("id"):
            continue
        old = local.get(e["id"], {})
        fixed = [t for t in e.get("fixed", []) if t not in old.get("fixed", [])]
        new = [t for t in e.get("new", []) if t not in old.get("new", [])]
        if fixed or new:
            out.append(dict(e, fixed=fixed, new=new, images=e.get("images", [])))
    return out[:3]


class HJT_OT_whats_new(bpy.types.Operator):
    bl_idname = "hjt_shaders.whats_new"
    bl_label = "What's New"
    bl_description = "Show the bug fixes and new features of the latest HJT_Shaders updates"
    show_all: bpy.props.BoolProperty(default=False, options={"SKIP_SAVE"})

    def invoke(self, context, event):
        return context.window_manager.invoke_popup(self, width=560)

    def draw(self, context):
        ents = entries() if self.show_all else unseen()
        layout = self.layout
        if not ents:
            layout.label(text="No release notes yet", icon="INFO")
            return
        row = layout.row()
        row.label(text="HJT_Shaders: what's new", icon="INFO")
        row.operator("hjt_shaders.copy_whats_new", text="Copy", icon="COPYDOWN").show_all = self.show_all
        for e in ents[:6]:
            draw_entry(layout, e)

    def execute(self, context):
        mark_seen()
        return {"FINISHED"}


def _startup():
    if bpy.app.background or not releases.installed():
        return None
    ents = entries()
    if not ents:
        return None
    s = seen()
    if s is None:
        mark_seen()
        return None
    if s == ents[0]["id"]:
        return None
    wm = bpy.context.window_manager
    if not wm or not wm.windows:
        return 1.0
    with bpy.context.temp_override(window=wm.windows[0]):
        bpy.ops.hjt_shaders.whats_new("INVOKE_DEFAULT")
    mark_seen()
    return None


def register():
    bpy.utils.register_class(HJT_OT_copy_whats_new)
    bpy.utils.register_class(HJT_OT_whats_new)
    bpy.app.timers.register(_startup, first_interval=2.5)


def unregister():
    if bpy.app.timers.is_registered(_startup):
        bpy.app.timers.unregister(_startup)
    bpy.utils.unregister_class(HJT_OT_whats_new)
    bpy.utils.unregister_class(HJT_OT_copy_whats_new)
    if _PC["pc"] is not None:
        import bpy.utils.previews
        bpy.utils.previews.remove(_PC["pc"])
        _PC["pc"] = None
