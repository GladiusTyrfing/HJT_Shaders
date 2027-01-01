import functools
import re

from . import parts

SIDES = ("L", "R")
FINGERS = ("thumb", "f_index", "f_middle", "f_ring", "f_pinky")
FACE_HANDLES = {
    "lid_open": ("open",),
    "lid_close": ("halfclose", "close", "rest"),
    "lid_no_close": ("halfclose", "wink", "rest"),
    "lid_angry": ("angry",),
    "lid_sad": ("sad",),
    "low_lid_up": ("lowlidup", "wink"),
    "low_lid_down": ("lowopen",),
    "low_lid_inner": ("middown",),
    "low_lid_outer": ("midup",),
    "brow_up": ("up", "relax"),
    "brow_down": ("down",),
    "brow_angry": ("angry",),
    "brow_sad": ("sad",),
    "brow_in": (),
    "brow_front": ("front",),
    "brow_outline": ("up", "down", "relax", "angry", "sad"),
    "lips_up": (),
    "lips_tilt": (),
    "tongue_down": (),
    "tongue_side": (),
    "tongue_up": (),
    "cheek_up": ("smile", "laugh", "laugh1", "laugh2"),
    "cheek_down": ("frown",),
    "snarl_up": ("angry", "angry3"),
    "snarl_down": (),
    "nose_up": ("angry",),
    "nose_down": (),
}


def handles(**more):
    return {**FACE_HANDLES, **{k: FACE_HANDLES[k] + tuple(v) for k, v in more.items()}}


class Flavour:
    BODY_PREFIX = ""
    ROOT_BONE = None
    LAST_CHOICE = ()
    BODY_MAP = {}
    BODY_ALSO = {}
    FINGER_SPARE = {}
    REQUIRED = ()
    FINGER_ROLL_FROM_GAME = False
    HELPER_RULES = {}
    HIPS_CARRY = False
    UNTWIST = ()
    LAYER_WORDS = ()
    FACE_HANDLES = FACE_HANDLES
    FACE_PICTURE = ("albedo", "main tex", "diffuse", "base color")
    TWO_SIDED = ("smile", "laugh", "laugh1", "laugh2", "angry3", "frown")
    EYE_AWAY = 4.0
    EYE_TURN = (25.0, 15.0)

    @functools.cached_property
    def layers(self):
        return parts.Sorter(*self.LAYER_WORDS)

    def face_shape(self, name):
        return None

    def face_lost(self, name):
        return None

    def eye_side(self, name):
        return None

    def body_kind(self, arm, names=()):
        return None

    def helper_key(self, name):
        rules = self.HELPER_RULES.get("rules") or {}
        if name in rules:
            return name
        m = re.match(self.BODY_PREFIX, name) if self.BODY_PREFIX else None
        rest = name[m.end():] if m else None
        return rest if rest in rules else None


def _biped():
    out = {"Pelvis": "spine", "Spine": "spine.001", "Spine1": "spine.002", "Spine2": "spine.003", "Neck": "spine.004", "Head": "spine.006"}
    limbs = {"Thigh": "thigh", "Calf": "shin", "Foot": "foot", "Toe0": "toe", "Clavicle": "shoulder", "UpperArm": "upper_arm", "Forearm": "forearm", "Hand": "hand"}
    for s in SIDES:
        out.update({"%s %s" % (s, game): "%s.%s" % (ours, s) for game, ours in limbs.items()})
        out.update({"%s Finger%d%s" % (s, i, joint): "%s.0%d.%s" % (f, j, s) for i, f in enumerate(FINGERS) for j, joint in enumerate(("", "1", "2"), 1)})
    return out


class Biped(Flavour):
    BODY_PREFIX = r"^(Bip\d{3}) "
    BODY_MAP = _biped()
    REQUIRED = ["spine", "spine.001", "spine.002", "spine.004", "spine.006"] + [
        b + "." + s for s in SIDES for b in ("shoulder", "upper_arm", "forearm", "hand", "thigh", "shin", "foot")]
    FINGER_ROLL_FROM_GAME = True
