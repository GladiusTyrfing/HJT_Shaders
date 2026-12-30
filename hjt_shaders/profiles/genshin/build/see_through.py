import json
import os

import bpy
import numpy as np

AGENT = globals()["AGENT"]
MODEL_DIR = globals()["MODEL_DIR"]
MATS = os.path.join(MODEL_DIR, "Materials")
EYE_PARTS = ("Pupil", "Brow", "Face_Eye")
col = bpy.data.collections[AGENT]
meshes = [o for o in model_objs(col) if o.type == "MESH"]
hairs = [o for o in meshes if o.get("gi_see_through")]
veils = [o for o in meshes if any(m and m.get("gi_veil") for m in o.data.materials)]
base = part_name
head = bpy.data.objects.get("GI_Head_" + AGENT)
result = {"skipped": "no see-through in the game data (no eye mask on the face, no hair alpha limit)"}
for _m in {m for o in meshes for m in o.data.materials if m and "gi_shell_self" in m}:
    del _m["gi_shell_self"]
for _m in {m for o in meshes for m in o.data.materials if m and "gi_veil_hair" in m}:
    del _m["gi_veil_hair"]
for _o in [o for o in meshes if "gi_veil_on" in o]:
    del _o["gi_veil_on"]
if "gi_veiled" in col:
    del col["gi_veiled"]
for _m in {m for o in meshes for m in o.data.materials if m and m.node_tree}:
    for _n in [n for n in _m.node_tree.nodes if n.get("gi_st") or n.get("gi_hs")]:
        _m.node_tree.nodes.remove(_n)
for _k in ("GI Eye Region ", "GI Hair Cover "):
    if _k + AGENT in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[_k + AGENT])
for _o in meshes:
    for _k in ("gi_eye_lo", "gi_eye_size", "gi_eye_depth", "gi_eye_band", "gi_hs_lo", "gi_hs_size"):
        if _k in _o:
            del _o[_k]


def char_group(m):
    t = m.node_tree
    return next((n for n in t.nodes if n.type == "GROUP" and is_shader_tree(n.node_tree)), None)


def hook_hair(m, fl, co):
    g = char_group(m)
    if not g or "See Through" not in g.inputs:
        return False
    g.inputs["See Through"].default_value = True
    m["gi_feat"] = ",".join(sorted(set(m.get("gi_feat", "").split(",")) - {""} | {"See Through"}))
    g.inputs["Hair Transparent Value"].default_value = fl.get("_HairTransparentValue", 0.5)
    g.inputs["Use Hair Alpha Limitation"].default_value = fl.get("_UseHairAlphaLimitation", 0.0)
    g.inputs["Use Hair Alpha Mask"].default_value = fl.get("_UseHairAlphaMask", 0.0)
    hori = co.get("_HairTransRemapHori", {"b": 5.0, "a": 4.0})
    vert = co.get("_HairTransRemapVert", {"b": 1.5385, "a": 0.0})
    g.inputs["Hair Trans Remap Hori"].default_value = (hori["b"], hori["a"], 0.0)
    g.inputs["Hair Trans Remap Vert"].default_value = (vert["b"], vert["a"], 0.0)
    m.surface_render_method = "BLENDED"
    m.use_transparency_overlap = False
    om = bpy.data.materials.get(m.get("gi_outline_mat", ""))
    og = next((n for n in om.node_tree.nodes if n.type == "GROUP" and n.node_tree and n.node_tree.name.split(" + ")[0] == "GI Outline"),
              None) if om and om.node_tree else None
    if og is not None and "Outline Shell" in g.inputs:
        g.inputs["Outline Shell"].default_value = True
        for s in og.inputs:
            k = "Shell " + s.name
            if k in g.inputs and hasattr(s, "default_value"):
                try:
                    g.inputs[k].default_value = s.default_value
                except (TypeError, ValueError):
                    pass
        out = next((n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if out is not None:
            m.node_tree.links.new(g.outputs["Displacement"], out.inputs["Displacement"])
        m.displacement_method = "DISPLACEMENT"
        m["gi_shell_self"] = 1
    return True


def veil_node(objs):
    names = [m.name for o in objs for m in o.data.materials if m and m.get("gi_veil")]
    for o in objs:
        names += [x for pair in json.loads(o.get("gi_extra_passes", "[]")) for x in pair]
    for m in [bpy.data.materials[n] for n in names if n in bpy.data.materials]:
        g = next((n for n in m.node_tree.nodes if n.type == "GROUP" and "Veil Eye Alpha" in n.inputs), None) if m.node_tree else None
        if g is not None:
            return m, g
    return None, None


VEIL_LINKS = (("gi_veil_skin", "Veil Distance Fade", "Veil Alpha", "Veil Distance Alpha"),
              ("gi_veil_eye", "Veil Eye Distance Fade", "Veil Eye Alpha", "Veil Eye Distance Alpha"),
              ("gi_veil_skin_range", None, None, "Veil Distance Range"),
              ("gi_veil_eye_range", None, None, "Veil Eye Distance Range"))


def link_veil(objs, veil_objs):
    for o in objs:
        for k, *_ in VEIL_LINKS:
            o.driver_remove('["%s"]' % k)
            if k in o:
                del o[k]
    m, g = veil_node(veil_objs)
    if g is None:
        return []
    path = lambda name, i=None: 'node_tree.nodes["%s"].inputs[%d].default_value%s' % (
        bpy.utils.escape_identifier(g.name), g.inputs.find(name), "" if i is None else "[%d]" % i)
    done = []
    for o in objs:
        for k, fade, flat, vec in VEIL_LINKS:
            o[k] = (0.0, 0.0, 0.0)
            for i in range(2):
                d = o.driver_add('["%s"]' % k, i).driver
                d.type = "SCRIPTED"
                for vn, p in (("v", path(vec, i)),) + ((("f", path(fade)), ("a", path(flat))) if fade else ()):
                    var = d.variables.new()
                    var.name = vn
                    var.type = "SINGLE_PROP"
                    var.targets[0].id_type = "MATERIAL"
                    var.targets[0].id = m
                    var.targets[0].data_path = p
                d.expression = "v if f else a" if fade else "v"
        done.append(o.name)
    return done


def hook_eye(m):
    g = char_group(m)
    if not g or "Hair Shadow" not in g.inputs:
        return False
    g.inputs["Hair Shadow"].default_value = True
    m["gi_feat"] = ",".join(sorted(set(m.get("gi_feat", "").split(",")) - {""} | {"Hair Shadow"}))
    return True


SPOTS = np.array(((1, 0, 0), (0, 1, 0), (0, 0, 1), (.5, .5, 0), (0, .5, .5), (.5, 0, .5), (.34, .33, .33)))


def mask_pixels(o):
    for m in o.data.materials:
        g = char_group(m) if m and m.node_tree else None
        s = g.inputs.get("Eye Mask") if g else None
        img = getattr(s.links[0].from_node, "image", None) if s and s.is_linked else None
        if img and img.size[0] and img.size[1]:
            px = np.empty(img.size[0] * img.size[1] * 4, np.float32)
            img.pixels.foreach_get(px)
            return px.reshape(img.size[1], img.size[0], 4)[..., 0]
    return None


def masked_verts(me, px):
    if not me.uv_layers:
        return np.arange(len(me.vertices))
    me.calc_loop_triangles()
    n = len(me.loop_triangles)
    uv, loops, verts = np.empty(len(me.loops) * 2, np.float32), np.empty(n * 3, np.int32), np.empty(n * 3, np.int32)
    me.uv_layers[0].data.foreach_get("uv", uv)
    me.loop_triangles.foreach_get("loops", loops)
    me.loop_triangles.foreach_get("vertices", verts)
    at = np.einsum("kj,tjc->tkc", SPOTS, uv.reshape(-1, 2)[loops.reshape(-1, 3)])
    x = np.clip((at[..., 0] * px.shape[1]).astype(int), 0, px.shape[1] - 1)
    y = np.clip((at[..., 1] * px.shape[0]).astype(int), 0, px.shape[0] - 1)
    return np.unique(verts.reshape(-1, 3)[(px[y, x] >= 0.5).any(1)])


def place(o, arm):
    if o.parent == arm and o.parent_type in ("OBJECT", "ARMATURE"):
        return o.matrix_parent_inverse @ o.matrix_basis
    return arm.matrix_world.inverted() @ o.matrix_world


def key_mix(o):
    co = np.empty(len(o.data.vertices) * 3, np.float32)
    o.data.vertices.foreach_get("co", co)
    keys = o.data.shape_keys.key_blocks if o.data.shape_keys else ()
    if len(keys) < 2:
        return co
    first, key = np.empty_like(co), np.empty_like(co)
    keys[0].data.foreach_get("co", first)
    co = first.copy()
    for kb in keys[1:]:
        if kb.value and not kb.mute:
            kb.data.foreach_get("co", key)
            co += kb.value * (key - first)
    return co


def eye_box(objs, axes):
    hp, *ax = (np.array(a) for a in axes)
    ax = np.stack(ax, 1)
    dg = bpy.context.evaluated_depsgraph_get()
    arm = head.parent
    world = arm.matrix_world.copy() if arm is not None else None
    bone = arm.data.bones.get(head.parent_bone) if arm is not None and arm.type == "ARMATURE" else None
    still, still_at = ax, hp
    if bone is not None:
        at_rest = world @ bone.matrix_local
        still_at = np.array(at_rest.translation)
        m = np.array((at_rest @ head.matrix_basis).to_3x3().normalized())
        still = np.stack((m[:, 0], m[:, 2], -m[:, 1]), 1)
    pts = []
    for o in objs:
        px = mask_pixels(o) if head_part(o) in ("Face_Eye", "Face") else None
        if px is None and head_part(o) == "Face":
            continue
        resting = bone is not None and not o.visible_get()
        if resting:
            me, co = o.data, key_mix(o)
        else:
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            co = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get("co", co)
        pick = np.arange(len(me.vertices)) if px is None else masked_verts(me, px)
        if not resting:
            ev.to_mesh_clear()
        if not len(pick):
            continue
        turn = np.array(world @ place(o, arm) if resting else o.matrix_world)
        at, to = (still_at, still) if resting else (hp, ax)
        rest = ((co.reshape(-1, 3) @ turn[:3, :3].T + turn[:3, 3] - at) @ to)[pick]
        pts.append(rest)
        keys = o.data.shape_keys.key_blocks if o.data.shape_keys else ()
        if len(keys) < 2 or len(o.data.vertices) * 3 != len(co):
            continue
        first, key = np.empty_like(co), np.empty_like(co)
        keys[0].data.foreach_get("co", first)
        for kb in keys[1:]:
            kb.data.foreach_get("co", key)
            pts.append(rest + ((key - first).reshape(-1, 3)[pick] @ turn[:3, :3].T) @ still)
    return (np.min([p.min(0) for p in pts], 0), np.max([p.max(0) for p in pts], 0)) if pts else None


face = next((o for o in meshes if "face" in o.get("gi_roles", "").split(",") and "gi_head_pos" in o), None)
if (hairs or veils) and head:
    result = {"skipped": "the face parts are deleted or hidden"}
if (hairs or veils) and head and face:
    bpy.context.view_layer.update()
    live = next((o for o in meshes if "gi_head_pos" in o and o.visible_get()), face)
    axes = [tuple(live[k]) for k in ("gi_head_pos", "gi_head_right", "gi_head_up", "gi_head_fwd")]
    box = eye_box([o for o in meshes if head_part(o) in EYE_PARTS + ("Face",)], axes)
    if box:
        lo, hi = box
        for o in hairs:
            o["gi_eye_lo"] = (float(lo[0]), float(lo[1]), 0.0)
            o["gi_eye_size"] = (float(hi[0] - lo[0]), float(hi[1] - lo[1]), 0.0)
            o["gi_eye_band"] = (float(lo[2]), float(hi[2]), 0.0)
        hooked = []
        veiled = link_veil([o for o in meshes if head_part(o) in EYE_PARTS + ("Face",)], veils)
        for m in {m for o in hairs for m in o.data.materials if m and m.get("gi_hair_see")}:
            p = os.path.join(MATS, base(m) + ".json")
            js = props(load_json(p)) if os.path.isfile(p) else ({}, {}, {})
            if hook_hair(m, js[0], js[1]):
                hooked.append(m.name)
                if veils:
                    m["gi_veil_hair"] = 1
        if veils:
            for o in hairs + [x for x in meshes if head_part(x) in EYE_PARTS + ("Face",)]:
                o["gi_veil_on"] = -1.0
            col["gi_veiled"] = 1
            view_sync.sync_veil(col)
        eyes = [m.name for m in {m for o in meshes if head_part(o) in ("Face_Eye", "Pupil") for m in o.data.materials if m}
                if hook_eye(m)]
        for part, mode in (("Face", 3.0), ("Face_Eye", 2.0), ("Pupil", 1.0), ("Brow", 1.0)):
            for m in {m for o in meshes if head_part(o) == part for m in o.data.materials if m}:
                g = char_group(m)
                if g is not None and "Stencil Source" in g.inputs:
                    brow_mask = part == "Brow" and "Eye Mask" in g.inputs and g.inputs["Eye Mask"].is_linked
                    g.inputs["Stencil Source"].default_value = 2.0 if brow_mask else mode
        result = {"hairs": [o.name for o in hairs], "materials": hooked, "eye_materials": eyes, "veils": veiled,
                  "box_m": [round(float(v), 4) for v in (*lo, *hi)]}
