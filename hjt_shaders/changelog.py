import json
import os
import textwrap

import bpy
import bpy.utils.previews

from . import releases, updater

HERE = os.path.dirname(os.path.realpath(__file__))
FILE = os.path.join(HERE, "changelog.json")
NAME = "changelog.json"
SEEN_FILE = "changelog_seen.json"
ADDON = "ADDON"
TAB_PROP = "hjt_whats_new_tab"
WRAP = 74


def _files():
    from . import core
    out = [(ADDON, "HJT Shaders", FILE, "hjt_badge")]
    for p in core.profiles():
        f = os.path.join(os.path.dirname(os.path.realpath(p.__file__)), NAME)
        if os.path.isfile(f):
            out.append((p.ID, p.NAME, f, "game_" + getattr(p, "ICON", p.ID)))
    return out


def sources():
    from . import icons
    return [(sid, name, f, icons.get(ic)) for sid, name, f, ic in _files()]


def _source(src):
    return next((s for s in _files() if s[0] == src), None)


def title(src=ADDON):
    s = _source(src)
    return s[1] if s else "HJT Shaders"


def entries(src=ADDON):
    s = _source(src) if src != ADDON else (ADDON, "", FILE, 0)
    if s is None:
        return []
    try:
        with open(s[2], encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return []
    return [e for e in data.get("entries", []) if e.get("id")]


def _seen_path():
    return os.path.join(releases.work_dir("state"), SEEN_FILE)


def _seen_all():
    try:
        with open(_seen_path(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def seen(src=ADDON):
    d = _seen_all()
    if d is None:
        return None
    return d.get("id") if src == ADDON else d.get("games", {}).get(src)


def mark_seen():
    if not releases.installed():
        return
    d = {"games": {}}
    for sid, _n, _f, _i in _files():
        ents = entries(sid)
        if not ents:
            continue
        if sid == ADDON:
            d["id"] = ents[0]["id"]
        else:
            d["games"][sid] = ents[0]["id"]
    try:
        with open(_seen_path(), "w", encoding="utf-8") as f:
            json.dump(d, f)
    except OSError:
        pass


def unseen(src=ADDON):
    ents = entries(src)
    s = seen(src)
    ids = [e["id"] for e in ents]
    if s in ids:
        return ents[:ids.index(s)]
    return ents[:3]


def _tab_items(self, context):
    out = []
    for i, (sid, name, _f, ic) in enumerate(sources()):
        out.append((sid, name, "What's new in %s" % name, ic or "NONE", i) if ic else (sid, name, "", "NONE", i))
    _ITEMS["items"] = out
    return out


_ITEMS = {"items": []}


def _pick_tab(context, unseen_only):
    ids = [s[0] for s in _files()]
    if unseen_only:
        return next((sid for sid in ids if unseen(sid)), ADDON)
    scene = getattr(context, "scene", None)
    gs = getattr(scene, "hjt_shaders", None) if scene else None
    game = getattr(gs, "game", "") if gs else ""
    return game if game in ids and entries(game) else ADDON


IMAGES = os.path.join(HERE, "whatsnew")
WRAP_IMG = 50
IMG_SCALE = 8.0
IMG_ROW = 26.0
_PC = {"pc": None}


def _image(name):
    path = os.path.join(IMAGES, name)
    if not name or not os.path.isfile(path):
        return 0
    if _PC["pc"] is None:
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
        sp.template_icon(icon_value=imgs[0], scale=IMG_SCALE)
        return
    _lines(layout, text, icon)
    row = layout.row(align=True)
    if len(imgs) < 3:
        row.label(text="", icon="BLANK1")
    for ic in imgs:
        row.template_icon(icon_value=ic, scale=min(IMG_SCALE, IMG_ROW / len(imgs)))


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


def as_text(ents, name="HJT_Shaders"):
    out = []
    for e in ents:
        t = e.get("title") or e.get("id", "")
        out.append(("%s %s %s" % (name, t, e.get("date", ""))).strip())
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
    source: bpy.props.StringProperty(default=ADDON, options={"HIDDEN", "SKIP_SAVE"})

    def execute(self, context):
        ents = entries(self.source) if self.show_all else unseen(self.source)
        if not ents:
            self.report({"WARNING"}, "No release notes to copy")
            return {"CANCELLED"}
        name = "HJT_Shaders" if self.source == ADDON else "HJT_Shaders %s" % title(self.source)
        context.window_manager.clipboard = as_text(ents[:6], name)
        self.report({"INFO"}, "Release notes copied")
        return {"FINISHED"}


def new_lines(remote, src=ADDON, label=""):
    local = {e["id"]: e for e in entries(src)}
    out = []
    for e in remote:
        if not isinstance(e, dict) or not e.get("id"):
            continue
        old = local.get(e["id"], {})
        fixed = [t for t in e.get("fixed", []) if t not in old.get("fixed", [])]
        new = [t for t in e.get("new", []) if t not in old.get("new", [])]
        if fixed or new:
            t = e.get("title") or e["id"]
            out.append(dict(e, fixed=fixed, new=new, images=e.get("images", []),
                            title=("%s: %s" % (label, t)) if label else t))
    return out[:3]


class HJT_OT_whats_new(bpy.types.Operator):
    bl_idname = "hjt_shaders.whats_new"
    bl_label = "What's New"
    bl_description = "Show the bug fixes and new features of the latest HJT_Shaders updates"
    show_all: bpy.props.BoolProperty(default=False, options={"SKIP_SAVE"})

    def invoke(self, context, event):
        wm = context.window_manager
        if hasattr(wm, TAB_PROP):
            try:
                setattr(wm, TAB_PROP, _pick_tab(context, not self.show_all))
            except TypeError:
                pass
        return wm.invoke_popup(self, width=560)

    def draw(self, context):
        wm = context.window_manager
        src = getattr(wm, TAB_PROP, ADDON) or ADDON
        layout = self.layout
        if len(_files()) > 1:
            row = layout.row(align=True)
            row.scale_y = 1.2
            row.prop(wm, TAB_PROP, expand=True)
        ents = entries(src) if self.show_all else unseen(src)
        if not ents:
            layout.label(text="Nothing new in %s yet" % title(src) if not self.show_all else "No release notes yet",
                         icon="INFO")
            return
        row = layout.row()
        row.label(text="%s: what's new" % title(src), icon="INFO")
        op = row.operator("hjt_shaders.copy_whats_new", text="Copy", icon="COPYDOWN")
        op.show_all = self.show_all
        op.source = src
        for e in ents[:6]:
            draw_entry(layout, e)

    def execute(self, context):
        mark_seen()
        return {"FINISHED"}


def _startup():
    if bpy.app.background or not releases.installed():
        return None
    if updater.finishing():
        return 1.0
    if _seen_all() is None:
        mark_seen()
        return None
    if not any(unseen(s[0]) for s in _files()):
        return None
    wm = bpy.context.window_manager
    if not wm or not wm.windows:
        return 1.0
    with bpy.context.temp_override(window=wm.windows[0]):
        bpy.ops.hjt_shaders.whats_new("INVOKE_DEFAULT")
    mark_seen()
    return None


def register():
    setattr(bpy.types.WindowManager, TAB_PROP,
            bpy.props.EnumProperty(name="What's New", items=_tab_items,
                                   description="Show the release notes of the add-on or of one game"))
    bpy.utils.register_class(HJT_OT_copy_whats_new)
    bpy.utils.register_class(HJT_OT_whats_new)
    bpy.app.timers.register(_startup, first_interval=2.5, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(_startup):
        bpy.app.timers.unregister(_startup)
    bpy.utils.unregister_class(HJT_OT_whats_new)
    bpy.utils.unregister_class(HJT_OT_copy_whats_new)
    if hasattr(bpy.types.WindowManager, TAB_PROP):
        delattr(bpy.types.WindowManager, TAB_PROP)
    if _PC["pc"] is not None:
        bpy.utils.previews.remove(_PC["pc"])
        _PC["pc"] = None
