import json

from ... import core
from .. import zzz as game

KINDS = (("hair_proxy", "hair shadow helper"), ("face_sdf", "face"), ("face", "face"), ("brows", "brows"),
         ("seethrough", "see-through hair"), ("hair", "hair"), ("screen", "screen"))


def _form_data(col):
    path = game.char_ctx(col)["FORMS"]
    if not path:
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def report_part(o, col):
    roles = str(o.get("zzz_roles", "")).split(",")
    kind = "head effect" if o.get(game.HEAD_FX_KEY) else next((text for key, text in KINDS if key in roles), "")
    why, notes = [], []
    data = _form_data(col)
    form = str(col.get("zzz_form", "1"))
    src = core.src_name(o)
    cur = data.get("forms", {}).get(form, {})
    if src in data.get("always_hidden", ()):
        why.append("never shown in any form")
    elif src in cur.get("hide", ()):
        why.append("form %s hides it" % cur.get("label", form))
    if "hair_proxy" in roles:
        why.append("helper that only casts the hair shadow")
    if o.get("zzz_no_uv3"):
        notes.append("the face has no UV3, so the game's face shadow cannot be used")
    return kind, why, notes


def report_state(col):
    forms = _form_data(col).get("forms", {})
    out = []
    if len(forms) > 1:
        form = str(col.get("zzz_form", "1"))
        out.append(("Form", "%s (available: %s)" % (forms.get(form, {}).get("label", form),
                                                  ", ".join(v.get("label", k) for k, v in forms.items()))))
    else:
        out.append(("Form", "only one"))
    out.append(("Character data for this model", "matched (%s)" % col["zzz_agent_key"] if col.get("zzz_agent_key") else "none"))
    if col.get("zzz_outfit"):
        out.append(("Outfit", str(col["zzz_outfit"])))
    return out


def report_checks(col):
    return []
