import json
import os
import re

from ... import fx_kit, gamedata
from .. import genshin as game
from . import model_data

KINDS = {"body": "body", "face": "face", "face_eye": "expression face", "brow": "brows", "pupil": "pupils", "eyestar": "eye stars",
         "hair": "hair", "bang": "hair fringe", "effectmesh": "effect"}
EFFECT_ROLES = ("effect_shader", "hidden_effect")
EMPTY_ROLES = {"hidden": "the game draws nothing with its material", "hidden_effect": "its effect shader is not supported yet"}


def _mats(o):
    return [m for m in o.data.materials if m and not m.get("gi_outline_of") and not m.get("gi_nightsoul_of")]


def _part_name(o, col, data):
    return model_data.part_name(game._base(o), [col.name] + (data or {}).get("names", []))


def _kind(o, col, data):
    if o.get("gi_eye_backing"):
        return "eye backing"
    if o.get("gi_ribbons"):
        return "flame ribbons, effect"
    if o in game.prop_parts(col):
        return "skill prop"
    base = _part_name(o, col, data).lower()
    if base in KINDS:
        return KINDS[base]
    if base.endswith("_eff"):
        return "effect version of %s" % base[:-4]
    if base.startswith("cloth"):
        return "clothes"
    roles = {str(m.get("gi_role", "")) for m in _mats(o)}
    if roles and roles <= set(EFFECT_ROLES):
        return "effect"
    return str(o.get("gi_roles", "")).replace(",", ", ")


def _form_reason(o, col, data):
    form = str(col.get("gi_form", "1"))
    label = dict(game.forms_list(col)).get(form, form)
    if data:
        names = {game._base(o), _part_name(o, col, data)}
        if names & set(data.get("always_hidden", ())):
            return "never shown in any form"
        if names & set(data.get("forms", {}).get(form, {}).get("hide", ())):
            return "form %s hides it" % label
        return ""
    if "gi_form" not in col.keys():
        return ""
    for base, eff in game.form_pairs(col):
        if o == (base if form == "2" else eff):
            return "form %s shows %s instead" % (label, (eff if form == "2" else base).name)
        if o == eff and form == "2" and _mats(o) and not any(fx_kit.fx_on(m) for m in _mats(o)):
            return "its effect is switched off, so %s is shown instead" % base.name
    extras = game.form_extras(col)
    over = [x.name for x in extras if x.get("gi_overlays", "") == o.name]
    if form == "2" and over:
        return "form %s shows %s instead" % (label, ", ".join(over))
    return "only shown in the Skill form" if form != "2" and o in extras else ""


def report_part(o, col):
    data = game.char_forms(col)
    why, notes = [], []
    form = _form_reason(o, col, data)
    if form:
        why.append(form)
    groups = game.stored_outfits(col)
    mine = [i for i, g in enumerate(groups) if o in g]
    if mine and int(col.get("gi_outfit", 0)) not in mine:
        why.append("belongs to outfit %s" % ", ".join(game._base(groups[i][0]) for i in mine if groups[i]))
    if o.get("gi_extra") and o in game.prop_parts(col):
        why.append("skill prop, off in the Props section")
    elif o.get("gi_extra"):
        why.append("spare part: placeholder material or eye stars")
    if o.get("gi_fx_unported"):
        why.append("its effect shader is not supported yet")
    if o.get("gi_import_hidden") and not form:
        why.append("already hidden in the game's model")
    roles = {str(m.get("gi_role", "")) for m in _mats(o)}
    if roles and roles <= set(EMPTY_ROLES):
        notes.append("draws nothing: " + ", ".join(EMPTY_ROLES[r] for r in sorted(roles)))
    if o.get("gi_hide_cloak"):
        notes.append("the current form hides its cloak")
    if o.get("gi_overlays"):
        notes.append("lies over %s" % o["gi_overlays"])
    return _kind(o, col, data), why, notes


def _cell(v):
    return "off" if not v else "cell %d" % (int(v) - 1)


def report_state(col):
    out = []
    data = game.char_forms(col)
    if data or game.form_pairs(col) or game.form_extras(col):
        forms = dict(game.forms_list(col))
        form = str(col.get("gi_form", "1"))
        out.append(("Form", "%s (available: %s)" % (forms.get(form, form), ", ".join(forms.values()))))
    else:
        out.append(("Form", "only one"))
    out.append(("Form data for this model", "matched (%s)" % os.path.basename(data["dir"]) if data else "none"))
    groups = [g for g in game.stored_outfits(col) if g]
    if groups:
        names = [game._base(g[0]) for g in groups]
        cur = int(col.get("gi_outfit", 0))
        out.append(("Outfit", "%s (available: %s)" % (names[cur] if cur < len(names) else cur, ", ".join(names))))
    face, mat = game.exp_face(col)
    if face is None:
        out.append(("Expression", "no expression face on this model"))
    else:
        on = face.get("gi_exp", 0)
        out.append(("Expression", "eyes %s | left eye %s | addition %s | addition left %s | hide brows %s" % (
            _cell(on), _cell(face.get("gi_exp_left", 0)) if face.get("gi_exp_left", 0) else "same", _cell(face.get("gi_exp_add", 0)),
            _cell(face.get("gi_exp_add_left", 0)) if face.get("gi_exp_add_left", 0) else "same",
            "yes" if face.get("gi_exp_hide_brow", 1) > 0 else "no")))
    glow = [fx_kit.fx_on(m) and bool(n.inputs["Nightsoul"].default_value) for m, n in game._shader_nodes(col)
            if "Nightsoul" in n.inputs and game._uses(m, "Nightsoul")]
    out.append(("Nightsoul", "not on this model" if not glow else "on" if any(glow) else "off"))
    if game.has_skin_tone(col):
        out.append(("Skin tone", str(col.get("gi_skin_tone", "default"))))
    return out


def _switched_off(o):
    return bool(o.hide_viewport and o.hide_render)


def _input_value(md, name):
    tree = md.node_group
    for it in (tree.interface.items_tree if tree else ()):
        if getattr(it, "in_out", "") == "INPUT" and it.name == name:
            return getattr(getattr(md.properties.inputs, it.identifier, None), "value", None)
    return None


def _expression_checks(col, parts, data):
    out = []
    for o in parts:
        if _part_name(o, col, data).lower() != "face_eye" or not any(game._uses(m, "Expression") for m in _mats(o)):
            continue
        md = o.modifiers.get("GI Eye Cover")
        if md is None:
            out.append("%s has no GI Eye Cover modifier: its expression layer stays in front of the eyes and hides them (UV maps: %s). "
                       "Rebuild the character" % (o.name, ", ".join(u.name for u in o.data.uv_layers) or "none"))
        elif not md.show_viewport or not md.show_render:
            out.append("%s: the GI Eye Cover modifier is switched off, so its expression layer can hide the eyes" % o.name)
        elif _input_value(md, "Hide Cover") is False:
            out.append("%s: Hide Cover is off in the GI Eye Cover modifier, so its expression layer can hide the eyes" % o.name)
    return out


def _uv_checks(col, parts, data):
    out = []
    for o in parts:
        if o.get("gi_extra") or o.get("gi_fx_unported") or not o.data.uv_layers:
            continue
        if _switched_off(o) and not _form_reason(o, col, data):
            continue
        have = {u.name for u in o.data.uv_layers}
        need = {n.uv_map for m in _mats(o) if m.node_tree for n in m.node_tree.nodes
                if n.type == "UVMAP" and n.uv_map and any(s.is_linked for s in n.outputs)}
        if need - have:
            out.append("%s: its shader reads UV map %s, but the mesh only has %s" % (
                o.name, ", ".join(sorted(need - have)), ", ".join(u.name for u in o.data.uv_layers)))
    return out


def _all_forms():
    base = os.path.join(gamedata.root(game.ID), "characters")
    for d in sorted(os.listdir(base)) if os.path.isdir(base) else ():
        p = os.path.join(base, d, "forms.json")
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as fh:
                yield d, json.load(fh)


def _managed(js):
    return set(js.get("always_hidden") or ()).union(*[set(f.get("hide") or ()) for f in js.get("forms", {}).values()])


def _form_checks(col, parts, data):
    if data:
        out = []
        ribbons = any(o.get("gi_ribbons") for o in parts)
        if os.path.isfile(os.path.join(data["dir"], "flame_ribbons.json")) and not ribbons:
            out.append("The flame ribbons of this character were not built")
        have = {game._base(o) for o in parts} | {_part_name(o, col, data) for o in parts}
        gone = sorted(_managed(data) - have - {"Flame Ribbons"})
        if gone:
            out.append("Form data is matched, but these parts were not found, so forms cannot show or hide them: %s" % ", ".join(gone))
        return out
    names = {game._base(o).lower() for o in parts}
    words = {w for n in [col.name, os.path.basename(os.path.normpath(col.get("gs_model_dir", "") or "."))]
             for w in re.split(r"[^a-z0-9]+", n.lower()) if w}
    for who, js in _all_forms():
        managed = {n.lower() for n in _managed(js)} - {"flame ribbons"}
        same = len(managed) > 2 and all(any(n == m or n.endswith("_" + m) for n in names) for m in managed)
        if same or who.lower() in words:
            return ["This looks like %s, but the form data for that character was not matched, so its forms are missing" % who]
    return []


def report_checks(col):
    data = game.char_forms(col)
    parts = game._parts(col)
    return _expression_checks(col, parts, data) + _uv_checks(col, parts, data) + _form_checks(col, parts, data)
