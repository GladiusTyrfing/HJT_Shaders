import re

from ...rigging import flavour
from ...rigging import parts

HELPERS = (
    (("+ElbowS %s A01",), "Forearm", "share", 0.52),
    (("+KneeF %s A01",), "Calf", "share", 0.39),
    (("Bone_ElbowA01_%s", "Bone_Elbow01_%s"), "Forearm", "share", 0.5),
    (("Bone_KneeA01_%s", "Bone_Knee01_%s"), "Calf", "share", 0.5),
    (("+ForearmTwistS %s A01", "+ForeArmTwistS %s A01", "Bone_ForearmTwistA01_%s", "Bone_ForearmTwist01_%s"), "Hand", "twist", 0.5),
    (("+HandS %s A01",), "Hand", "share", 1.0),
    (("+ThumbS %s A01",), "Finger0", "share", 1.0),
    (("+ThumbS %s A01",), "Finger01", "share", 1.0),
    (("+ThumbS %s A02",), "Finger02", "share", 1.0),
    (("+IdexS %s A01",), "Finger1", "share", 1.0),
    (("+IdexS %s A01",), "Finger11", "share", 1.0),
    (("+IdexS %s A02",), "Finger12", "share", 1.0),
    (("+MiddleS %s A01",), "Finger2", "share", 1.0),
    (("+MiddleS %s A01",), "Finger21", "share", 1.0),
    (("+MiddleS %s A02",), "Finger22", "share", 1.0),
)
HELPER_RULES = {"rules": {n % s: {"drivers": [{"bone": s + " " + bone, way: part} for names, bone, way, part in HELPERS if n in names]}
                          for n in dict.fromkeys(n for names, *_ in HELPERS for n in names) for s in "LR"}}

FACE_SHAPE = re.compile(r"^(Eye|Brow|Mouth)_([A-Za-z]+\d*)(?:_([LR]))?$")
FACE_WORD = {
    "eye": {"ha": "open", "jito": "halfclose", "tired": "tired", "winkc": "flat", "close": "shut", "winkb": "close", "winka": "wink",
            "lowereyelid": "lowlidup", "hostility": "angry", "wup": "raise", "wail": "sad", "wdown": "droop"},
    "brow": {"trouble": "sad"},
    "mouth": {"open01": "aa1", "a01": "aatalk", "a": "aatalk", "a02": "aa2", "fury01": "aashout", "fury": "aashout", "line01": "ii", "line02": "uu", "small": "uu",
              "smile01": "smile", "smile02": "laugh", "smile03": "laugh1", "smile04": "laugh2", "angry01": "frown", "angry": "frown",
              "angry02": "angry", "angry03": "angry3", "doya01": "smirk", "doya02": "smirk2", "neko01": "cat",
              "pero01": "tongueside", "pero02": "tongue", "bigtongue01": "tonguewide"},
}
EYE_BONE = re.compile(r"^\+EyeBone ([LR]) A01$")

LAYER_WORDS = (
    (parts.TOP, 60, "flycloak choth clothcover gallus"),
    (parts.EXTRA, 50, "leglet badg laciness barid"),
    (parts.BODY, 10, "jigbuns"),
)


class Genshin(flavour.Biped):
    ROOT_BONE = "Root"
    BODY_ALSO = {"DMZ %s 0%d" % (s, j): "thumb.0%d.%s" % (j, s) for s in flavour.SIDES for j in (1, 2, 3)}
    FINGER_SPARE = {"+%sS %s A0%d" % (word, s, j): "%s.0%d.%s" % (f, j, s) for s in flavour.SIDES for j in (1, 2, 3)
                    for word, f in (("Thumb", "thumb"), ("Idex", "f_index"), ("Middle", "f_middle"), ("Gloves", "f_middle"))}
    HELPER_RULES = HELPER_RULES
    HIPS_CARRY = True
    UNTWIST = (("upper_arm", re.compile(r"^(?:\+|Bone_)UpperArmTwist")),)
    LAYER_WORDS = (parts.PINYIN, LAYER_WORDS)
    FACE_HANDLES = flavour.handles(lid_close=("tired", "flat", "shut"), lid_no_close=("tired",), lid_angry=("raise",), lid_sad=("droop",),
                                   brow_sad=("smily", "shy"), brow_in=("squeeze",), lips_up=("cat",), lips_tilt=("smirk", "smirk2"),
                                   tongue_down=("tongue",), tongue_side=("tongueside",), tongue_up=("tonguewide",))

    def eye_side(self, name):
        m = EYE_BONE.match(name)
        return m.group(1) if m else None

    def face_shape(self, name):
        m = FACE_SHAPE.match(name)
        if not m:
            return None
        area, word = m.group(1).lower(), m.group(2).lower()
        return area, m.group(3) or "", FACE_WORD[area].get(word, word)


FLAVOUR = Genshin()
