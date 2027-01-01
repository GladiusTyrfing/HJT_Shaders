import re

WEAPON, HAIR, EARS, FACE, CHEST, TOP, SKIRT, LEGWEAR, TAIL, WINGS, LIMBS, EXTRA, BODY, LOOSE = (
    "Weapons and Props", "Hair", "Ears", "Face", "Chest", "Top", "Skirt", "Legwear", "Tail", "Wings", "Extra Limbs",
    "Accessories", "Body", "Loose Parts")
LAYERS = (HAIR, EARS, FACE, CHEST, TOP, SKIRT, LEGWEAR, TAIL, WINGS, LIMBS, EXTRA, WEAPON, BODY, LOOSE)

WORDS = (
    (WEAPON, 100, "weapon wpn wep prop gun pistol rifle shotgun cannon sword blade katana knife dagger scabbard sheath hilt hammer axe "
                  "spear lance bow_arrow quiver arrow bullet magazine catalyst shield umbrella scooter motorbike motorcycle moto book phone "
                  "lantern drone robot guitar wp ammo grenade bomb missile trigger grip barrel katanas saber sabre staff wand chainsaw"),
    (HAIR, 90, "hair hairs bang bangs fringe ponytail pony pigtail twintail braid braids plait plaits ahoge backhair longhair sidehair "
               "facehair hairpin hairband hairtie hairbow hairbowknot beard mustache moustache"),
    (TAIL, 80, "tail tails"),
    (WINGS, 78, "wing wings"),
    (LIMBS, 76, "tentacle tentacles claw claws pincer pincers"),
    (EARS, 74, "ear ears"),
    (FACE, 72, "eye eyes eyeball eyebrow eyebrows brow brows eyelid eyelids eyelash lash mouth lip lips jaw tongue teeth tooth cheek "
               "nose pupil pupils iris highlight highlights chin face"),
    (SKIRT, 66, "skirt skirts dress"),
    (TOP, 60, "sleeve sleeves collar coat overcoat jacket vest cape cloak mantle shawl scarf hood uniform suit cheongsam furisode "
              "bowtie necktie tie neckline neckwear shirt robe cuff cuffs gusset breastplate cloth clothes hem amice gauze veil drapery "
              "capelet shawls trailing suspenders swallowtail"),
    (LEGWEAR, 58, "pants trousers shorts sock socks stocking stockings shoe shoes shoelace boot boots heel sandal garter footwear trouser "
                  "trousers"),
    (EXTRA, 50, "accessory accessories acc ribbon bowknot bow knot belt strap straps string strings chain chains link rope lace tape "
                "tassel pendant pendent necklace earring earrings eardrop earphone earphones headphone headphones earwear anklet bracelet "
                "wristband armband ring rings bell button badge gem jade feather feathers flower leaf butterfly ornament ornaments orn "
                "adorn decoration hat cap helmet crown horn horns mask glasses goggles headband headwear backwear eyewear watch bag "
                "backpack pocket pouch towel band bandage fur star coin tube line slider egg gourd streamer streamers armor armour plate "
                "wire hoop doll let lets armlet armlets amulet riband brooch rosette jewel zipper garniture decor deco plume plumage "
                "metal vision jitte mic"),
    (TOP, 45, "top"),
    (SKIRT, 45, "bottom"),
    (CHEST, 40, "breast breasts boob boobs bust chest oppai mune"),
    (BODY, 10, "twist twists rootw fix shake body bodies clavicle shoulder scapula oxter pelvis hip hips crotch thigh calf knee elbow "
               "arm upperarm forearm fore wrist hand palm finger thumb leg foot toe ankle spine neck head waist stomach butt nail muscle "
               "muscles skin half rotate buns buttocks"),
)
PINYIN = (
    (WEAPON, 100, "dancang danjia shoupao wuqi feiren dao jian qiang dun chuizi"),
    (HAIR, 90, "toufa mawei maweibian shuangmawei liuhai bianzi fashao faji fasi suifa fashi longfashi fadai huzi"),
    (TAIL, 80, "weiba"),
    (WINGS, 78, "chibang"),
    (LIMBS, 76, "chushou"),
    (EARS, 74, "erduo"),
    (FACE, 72, "meimao shetou yanjing yanqiu yachi"),
    (SKIRT, 66, "qun qunzi qunbai qunbian"),
    (TOP, 60, "majia yijiao lingzi lingdai xiuzi xiukou pifeng xiongjia xiongjin doupeng waitao yifu yizi weijin"),
    (LEGWEAR, 58, "kuzi xiezi xie wazi"),
    (EXTRA, 50, "yaodai daizi piaodai baodai tielian tuishi hubi hudie xiongzhen jianjia peishi peijian shipin lianzi shengzi xianglian "
                "yidai lalian diaozui diaozhui shengsuo erhuan maozi yanzhao"),
    (CHEST, 40, "xiong xiongbu"),
    (BODY, 10, "routui"),
)
NOT_INSIDE = ("machine", "wheel", "spring", "flash", "splash", "sawtooth")
SPREADS = (WEAPON, TAIL, WINGS, LIMBS)
SPLIT = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+")
OTHER_BODY = re.compile(r"^(Bip\d+)\b", re.I)
FACE_AREAS = tuple((area, frozenset(words.split())) for area, words in (
    ("brow", "eyebrow eyebrows brow brows meimao"),
    ("lid", "eyelid eyelids eyelash lash"),
    ("teeth", "teeth tooth yachi"),
    ("tongue", "tongue shetou"),
    ("jaw", "jaw chin"),
    ("mouth", "mouth lip lips"),
    ("cheek", "cheek cheeks cheekbone cheekbones"),
    ("nose", "nose")))
FACE_PLAIN = frozenset("skn ctr bdy pt bn bone l r m".split())


def face_area(name):
    words = [w.lower() for w in SPLIT.findall(name)]
    runs = set(words) | {a + b for a, b in zip(words, words[1:])}
    return next((area for area, known in FACE_AREAS if runs & known), None)


def face_word(name):
    return "_".join(w for w in re.sub(r"[^a-z0-9]+", " ", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name).lower()).split() if w not in FACE_PLAIN) or "part"


class Sorter:
    def __init__(self, *more):
        self.table = {}
        for layer, rank, words in WORDS + tuple(row for rows in more for row in rows):
            for w in words.split():
                self.table.setdefault(w.replace("_", ""), (rank, layer))
        self.long = sorted((w for w in self.table if len(w) >= 4), key=len, reverse=True)
        self.known = {}

    def _inside(self, word):
        if len(word) < 5 or any(w in word for w in NOT_INSIDE):
            return None
        hits = [self.table[w] for w in self.long if word.startswith(w) or word.endswith(w)]
        return max(hits) if hits else None

    def by_name(self, name):
        if name not in self.known:
            self.known[name] = self._by_name(name)
        return self.known[name]

    def _by_name(self, name):
        words = [w.lower() for w in SPLIT.findall(name)]
        best, i = None, 0
        while i < len(words):
            for n in (3, 2, 1):
                run = "".join(words[i:i + n])
                if i + n > len(words) or (n > 1 and len(run) < 4):
                    continue
                hit = self.table.get(run) or (self._inside(run) if n == 1 else None)
                if hit:
                    best = max(best or hit, hit)
                    i += n
                    break
            else:
                i += 1
        return best[1] if best else None

    def _named(self, name, tag):
        layer = self.by_name(name)
        m = OTHER_BODY.match(name)
        return None if layer == BODY and m and m.group(1) != tag else layer

    def sort(self, loose, parent, tag="", head=()):
        wanted = set(loose)
        out = {}

        def up(n):
            p = parent.get(n)
            return p if p in wanted else None

        depth = {}
        for n in loose:
            k, d = n, 0
            while up(k) is not None and d < 500:
                k, d = up(k), d + 1
            depth[n] = d
        order = sorted(loose, key=lambda n: (depth[n], n))
        for n in order:
            out[n] = self._named(n, tag)
        votes = {}
        for n in reversed(order):
            p = up(n)
            mine = votes.get(n, {})
            if out[n] is None and mine:
                top = max(mine.values())
                out[n] = next(x for x in LAYERS if mine.get(x) == top)
            if p is not None and out[n] is not None and out[n] != BODY:
                v = votes.setdefault(p, {})
                v[out[n]] = v.get(out[n], 0) + 1
        for n in order:
            p = up(n)
            above = out.get(p)
            if above in SPREADS or (out[n] is None and above is not None):
                out[n] = above
            elif out[n] is None:
                q = parent.get(n)
                out[n] = HAIR if q in head else LOOSE
        return out
