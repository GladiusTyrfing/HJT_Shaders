import datetime
import json
import os
import re

import bpy

from . import core, datacheck, logs


def _val(v):
    if isinstance(v, float):
        return round(v, 4)
    if hasattr(v, "__len__") and not isinstance(v, str):
        return [round(x, 4) if isinstance(x, float) else x for x in v]
    return v


def _json_for(model_dir, mat):
    mats = os.path.join(model_dir or "", "Materials")
    if not os.path.isdir(mats):
        mats = os.path.join(model_dir or "", "materials")
    if not os.path.isdir(mats):
        return None, None, None
    index = {f.lower(): f for f in os.listdir(mats)}
    base = mat.name.split(".")[0]
    for stem in (base, re.sub(r"_\d{7}$", "", base)):
        hit = index.get((stem + ".json").lower())
        if hit:
            try:
                with open(os.path.join(mats, hit), encoding="utf-8-sig") as f:
                    js = json.load(f)
            except (OSError, ValueError):
                return hit, None, None
            sh = (js.get("m_Shader") or {}).get("Name") or js.get("shader") or ""
            return hit, sh, js
    return None, None, None


def _tex_stems(model_dir):
    out = set()
    if not model_dir or not os.path.isdir(model_dir):
        return out
    for dp, dn, fn in os.walk(model_dir):
        for f in fn:
            if f.lower().endswith((".png", ".tga", ".exr", ".jpg", ".dds")):
                out.add(os.path.splitext(f)[0].lower())
    return out


def _stem(path):
    return re.sub(r"\.[A-Za-z0-9]+$", "", (path or "").replace("\\", "/").rsplit("/", 1)[-1])


def _requests(js):
    out = []
    if not isinstance(js, dict):
        return out
    if isinstance(js.get("textures"), list):
        for t in js["textures"]:
            if t.get("slot") and t.get("name") and not t.get("empty", False):
                out.append((t["slot"], t["name"], _stem(t.get("file"))))
        return out
    envs = (js.get("m_SavedProperties") or {}).get("m_TexEnvs")
    if isinstance(envs, dict):
        for slot, ent in envs.items():
            t = (ent or {}).get("m_Texture") or {}
            if t.get("Name") and not t.get("IsNull"):
                out.append((slot, t["Name"], ""))
    return out


def _image_line(img):
    if img is None:
        return "(none)"
    path = bpy.path.abspath(img.filepath) if img.filepath else ""
    if img.packed_file:
        where = "packed"
    elif not path:
        where = "generated"
    elif os.path.isfile(path):
        where = "file ok"
    else:
        where = "FILE MISSING"
    w, h = img.size
    return "%s  %dx%d  %s  %s" % (img.name, w, h, img.colorspace_settings.name, where)


def _group_prefixes():
    return tuple(getattr(p, "GROUP_PREFIX", p.ID.upper() + " ") for p in core.profiles())


def _prefixes():
    return tuple(g.strip().lower() + "_" for g in _group_prefixes())


def _first(idb, pf, key):
    for x in pf:
        v = idb.get(x + key)
        if v:
            return v
    return None


def _shader_node(m):
    gp = _group_prefixes()
    for n in (m.node_tree.nodes if m.node_tree else ()):
        if n.type == "GROUP" and n.node_tree and n.node_tree.name.startswith(gp) and len(n.inputs) > 10:
            return n
    return None


def build(context):
    s = context.scene.hjt_shaders
    p = core.get(s.game)
    col = p.active(context) if p and hasattr(p, "active") else None
    lines, warn = [], []
    pf = _prefixes()
    add = lines.append
    add("HJT_Shaders character report  %s" % datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))
    add(logs.header())
    add("Game profile: %s" % (p.NAME if p else s.game))
    if col is None:
        add("No character selected.")
        return "\n".join(lines), warn
    md = col.get("gs_model_dir", "")
    add("Character: %s" % col.name)
    add("Model folder: %s (%s)" % (os.path.basename(md) or "(none)", "found" if md and os.path.isdir(md) else "MISSING"))
    if md and not os.path.isdir(md):
        warn.append("The model folder stored for this character does not exist on this PC")
    model = core.find_model(md) if md and os.path.isdir(md) else None
    add("Model file: %s" % (os.path.basename(model) if model else "(not found)"))
    for k in sorted(col.keys()):
        if k.startswith(pf + ("gs_",)) and k != "gs_model_dir":
            add("  %s = %s" % (k, _val(col[k])))
    add("Visible: %s" % core.char_visible(col.name))
    add("")
    add("== Missing game data ==")
    try:
        from . import gamedata
        extra = (gamedata.root(p.ID),) if p else ()
    except Exception:
        extra = ()
    miss = datacheck.scan(col, extra)
    if miss is None:
        add("Not checked (model folder not found)")
    elif not miss["materials"] and not miss["textures"] and not miss.get("meshes"):
        add("None: every material file and texture the materials ask for is in the export")
    else:
        for oname in miss.get("meshes") or ():
            add("Part without material: %s" % oname)
            warn.append("Missing game data: part %s has no material in the export" % oname)
        for mname in miss["materials"]:
            add("Material file missing: %s" % mname)
            warn.append("Missing game data: material file %s is not in the export" % mname)
        for tname, users in miss["textures"].items():
            add("Texture missing: %s  (used by %s)" % (tname, ", ".join(users)))
            warn.append("Missing game data: texture %s is not in the export (used by %s)" % (tname, ", ".join(users[:3])))
    add("")
    add("== Objects ==")
    seen = []
    for o in sorted(col.all_objects, key=lambda o: o.name):
        if o.type == "MESH":
            me = o.data
            hull = _first(o, pf, "outline_of")
            if hull:
                add("%s  (outline hull of %s)" % (o.name, hull))
                continue
            add("%s  mesh  verts %d  faces %d  roles [%s]%s" % (o.name, len(me.vertices), len(me.polygons), _first(o, pf, "roles") or "",
                                                              "  hidden" if o.hide_get() or o.hide_render else ""))
            add("    UV maps: %s | colour attributes: %s | modifiers: %s" % (
                ", ".join(u.name for u in me.uv_layers) or "-", ", ".join("%s(%s)" % (a.name, a.data_type) for a in me.color_attributes) or "-",
                ", ".join(m.name for m in o.modifiers) or "-"))
            for m in me.materials:
                if m and m not in seen and not _first(m, pf, "outline_of"):
                    seen.append(m)
        elif o.type in ("ARMATURE", "EMPTY", "LIGHT"):
            extra = ""
            if o.type == "ARMATURE":
                extra = "  bones %d" % len(o.data.bones)
            if o.parent:
                extra += "  parent %s%s" % (o.parent.name, (" bone " + o.parent_bone) if o.parent_bone else "")
            add("%s  %s%s" % (o.name, o.type.lower(), extra))
    add("")
    add("== Materials ==")
    stems = _tex_stems(md)
    add("Texture files in model folder: %d" % len(stems))
    for d in extra:
        stems |= _tex_stems(d)
    for m in seen:
        jf, sh, js = _json_for(md, m)
        n = _shader_node(m)
        add("%s" % m.name)
        add("    game material file: %s | game shader: %s" % (jf or "NOT FOUND", sh or "?"))
        add("    shader node: %s | render: %s | colour id: %s" % (n.node_tree.name if n else "NONE", getattr(m, "surface_render_method", "?"),
                                                                m.get("zzz_colour_id", "-")))
        if not n:
            warn.append("%s has no HJT shader node" % m.name)
        for slot, tname, fstem in _requests(js):
            has_file = bool(fstem) and fstem.lower() in stems
            has_name = tname.lower() in stems
            state = "file found" if has_file else "plain texture found" if has_name else "NOT IN MODEL FOLDER"
            add("    asks for [%s]: %s%s  -> %s" % (slot, tname, (" | file " + fstem) if fstem and fstem.lower() != tname.lower() else "", state))
        for t in (x for x in m.node_tree.nodes if x.type == "TEX_IMAGE") if m.node_tree else ():
            line = _image_line(t.image)
            add("    texture [%s]: %s" % (t.label or t.name, line))
            if "MISSING" in line or t.image is None:
                warn.append("%s: texture %s is missing" % (m.name, t.label or t.name))
        if n:
            vals = []
            for i in n.inputs:
                if i.is_linked:
                    vals.append("%s=<linked>" % i.name)
                elif hasattr(i, "default_value"):
                    vals.append("%s=%s" % (i.name, _val(i.default_value)))
            add("    values: " + "; ".join(vals))
    add("")
    add("== Scene ==")
    sc = context.scene
    add("Render engine: %s | view transform: %s | film transparent: %s" % (sc.render.engine, sc.view_settings.view_transform, sc.render.film_transparent))
    for k in sorted(sc.keys()):
        if k.startswith(pf):
            add("  %s = %s" % (k, _val(sc[k])))
    for o in sc.objects:
        if o.type == "LIGHT" and o.name.startswith(tuple(x.upper() for x in pf)):
            add("Light %s: %s energy %.3f rotation %s" % (o.name, o.data.type, o.data.energy, _val(tuple(o.rotation_euler))))
    comp = sc.compositing_node_group
    if comp:
        for g in comp.nodes:
            if g.type == "GROUP" and g.node_tree:
                vals = ["%s=%s" % (i.name, _val(i.default_value)) for i in g.inputs if not i.is_linked and hasattr(i, "default_value")]
                add("Compositor %s: %s" % (g.node_tree.name, "; ".join(vals)))
    return "\n".join(lines), warn


class HJT_OT_char_report(bpy.types.Operator):
    bl_idname = "hjt_shaders.char_report"
    bl_label = "Character Report"
    bl_description = ("Write a report of the active character (missing game data, meshes, materials, game shaders, "
                      "textures, every shader value, scene and compositor settings) to the logs folder and copy it to the clipboard, "
                      "to share when asking for help. No personal or PC information is included")

    def execute(self, context):
        body, warn = build(context)
        text = ("WARNINGS:\n" + "\n".join("  - " + w for w in warn) + "\n\n" if warn else "") + body
        text = logs.scrub(text)
        name = re.sub(r"[^A-Za-z0-9_-]+", "_", context.scene.hjt_shaders.character or "none")[:40]
        path = os.path.join(logs.log_dir(), "report_%s_%s.txt" % (name, datetime.datetime.now().strftime("%Y%m%d_%H%M%S")))
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        context.window_manager.clipboard = text
        self.report({"WARNING"} if warn else {"INFO"}, "Report saved and copied to the clipboard%s" % (
            " (%d warning%s)" % (len(warn), "" if len(warn) == 1 else "s") if warn else ""))
        return {"FINISHED"}


def register():
    bpy.utils.register_class(HJT_OT_char_report)


def unregister():
    bpy.utils.unregister_class(HJT_OT_char_report)
