import json
import os
import re

from ...rigging import flavour
from ...rigging import parts

BODY_KIND = re.compile(r"(?:^|_)((?:Fem|M)ale_Size\d+)(?=_|$)")
FACE_SHAPE = re.compile(r"^Fac_(Eye|Ebr|Eyebrow|Mth|Tooth)_(?:([LR])_)?(.+?)(?:_Body)?$")
FACE_SHAPE_OLD = re.compile(r"^(Mouth|Eye|EB)_(.+)_[A-Z][A-Za-z]+$", re.I)
FACE_AREA = {"eye": "eye", "ebr": "brow", "eyebrow": "brow", "eb": "brow", "mth": "mouth", "mouth": "mouth", "tooth": "teeth"}
FACE_WORD = {"aa3shout": "aashout", "\u4e0b\u773c\u7751": "lowlidup", "\u534a\u95ed": "halfclose", "\u56f0\u6270": "sad", "\u8ba4\u771f": "serious"}
EYE_BONE = re.compile(r"^(?:Skn|Bdy|PT|Ctr)_(?:(?:[A-Za-z]{2,4}_)?([LR])_Eye(?:_Skin|_01)?|Bn_Eye_([LR]))$|^(?:Bn_)?(?:Eye|EYE)_([LR])$")

LAYER_WORDS = (
    (parts.WEAPON, 100, "wepon weapen bangboo"),
    (parts.HAIR, 90, "hairdm"),
    (parts.LIMBS, 76, "palpus"),
    (parts.FACE, 72, "fac"),
    (parts.SKIRT, 66, "hipcovering"),
    (parts.TOP, 60, "jac cappa"),
    (parts.EXTRA, 50, "bowknont bownot fea waistacc legacc armacc amor bagb footbrow access bdai"),
    (parts.CHEST, 40, "brest"),
    (parts.BODY, 10, "twistskin adv finesse uparm"),
)

with open(os.path.join(os.path.dirname(__file__), "rig_helpers.json"), encoding="utf-8") as _f:
    HELPER_RULES = json.load(_f)


def _also():
    out = {}
    for s in flavour.SIDES:
        for i, f in enumerate(flavour.FINGERS):
            for j in (1, 2, 3):
                out["Ctr_%s_Finger_%d%d" % (s, i, j)] = "%s.0%d.%s" % (f, j, s)
                out["Ctr_%s_FingerA_%d%d" % (s, i, j)] = "%s2.0%d.%s" % (f, j, s)
        out.update({"Skn_%s_UpperArmA" % s: "upper_arm2." + s, "Skn_%s_ForearmA" % s: "forearm2." + s, "Ctr_%s_HandA" % s: "hand2." + s})
    return out


def _kind_in(names):
    return next((m.group(1) for m in (BODY_KIND.search(n or "") for n in names) if m), None)


class ZZZ(flavour.Biped):
    ROOT_BONE = "Bone_Root"
    BODY_ALSO = _also()
    HELPER_RULES = HELPER_RULES
    LAYER_WORDS = (parts.PINYIN, LAYER_WORDS)
    FACE_HANDLES = {**flavour.handles(lid_angry=("serious",), brow_angry=("angry01", "angry02"), nose_up=("angry_up", "teshu1", "teshu2"), nose_down=("angry_down",),
                                       snarl_up=("angry1",), snarl_down=("angry2",)),
                    "brow_outline": ("up", "down", "relax", "angry", "angry01", "angry02", "sad")}
    TWO_SIDED = flavour.Flavour.TWO_SIDED + ("angry2",)
    LAST_CHOICE = ("Skn_",)

    def face_shape(self, name):
        m = FACE_SHAPE.match(name)
        if m:
            word = m.group(3).lower()
            return FACE_AREA[m.group(1).lower()], m.group(2) or "", FACE_WORD.get(word, word)
        m = FACE_SHAPE_OLD.match(name)
        if not m:
            return None
        area, word, side = FACE_AREA[m.group(1).lower()], m.group(2).lower(), ""
        if word[-2:] in ("_l", "_r"):
            word, side = word[:-2], word[-1].upper()
        if word.strip("_") in FACE_WORD:
            return area, side, FACE_WORD[word.strip("_")]
        return None if word != word.strip("_") or not word else (area, side, word)

    def eye_side(self, name):
        m = EYE_BONE.match(name)
        return (m.group(1) or m.group(2) or m.group(3)) if m else None

    def face_lost(self, name):
        m = FACE_SHAPE_OLD.match(name)
        if m and self.face_shape(name) is None and m.group(1).lower() == "eye" and m.group(2).lower().strip("_") == "open":
            return "eye_open"
        return FACE_AREA[m.group(1).lower()] if m and self.face_shape(name) is None and m.group(2).lower().strip("_") in ("", "oo") else None

    def helper_key(self, name):
        got = super().helper_key(name)
        if got or not name.startswith("Skn_"):
            return got
        words = name[4:].split("_")
        return next((k for k in ("_".join(words[i:]) for i in range(len(words))) if k in self.HELPER_RULES["rules"]), None)

    def body_kind(self, arm, names=()):
        import bpy
        from . import playables
        from ... import core
        from ...rigging import merge
        own = _kind_in(names)
        if own:
            return own
        col = next((c for c in bpy.data.collections if c.get("gs_game") == "zzz" and (c.all_objects.get(arm.name) == arm or c.get(merge.KEY_SRC) == arm)), None)
        if col is None:
            return None
        key, a = playables.info(col)
        if a is None:
            md = col.get("gs_model_dir", "")
            known = [col.name, os.path.basename(md.rstrip("/\\")) if md else ""]
            if md and os.path.isdir(md):
                known += [os.path.splitext(f)[0] for f in os.listdir(md) if f.lower().endswith(".fbx")]
            pieces = [core.src_name(o) for o in col.all_objects if o.type == "MESH" and not o.get("zzz_outline_of")]
            hit = playables.identify(known, pieces)
            a = playables.agents().get(hit["key"]) if hit else None
            if not (a or {}).get("body"):
                return _kind_in(known + pieces)
        return a.get("body")


FLAVOUR = ZZZ()
