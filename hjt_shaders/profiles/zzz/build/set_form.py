import bpy
import json
import os

AGENT = globals().get("AGENT", "Ellen")
FORM = str(globals().get("FORM", "1"))
cfg = json.load(open(FORMS, encoding="utf-8"))
form = cfg["forms"][FORM]
back = {}
for f in cfg["forms"].values():
    for a, b in f["swap"].items():
        back[b] = a
col = bpy.data.collections[AGENT]
hidden = set(cfg.get("always_hidden", [])) | set(form["hide"])
swapped = 0
for o in col.objects:
    if o.type != "MESH":
        continue
    roles = o.get("zzz_roles", "")
    src = o.get("hjt_src_name") or o.name
    if "hair_proxy" in roles:
        o.hide_viewport = src in hidden
        o.hide_render = src in hidden
        o.visible_camera = False
        o.visible_shadow = False
        o.visible_diffuse = False
        o.visible_glossy = False
    else:
        o.hide_viewport = src in hidden
        o.hide_render = src in hidden
    for slot in o.material_slots:
        m = slot.material
        if not m:
            continue
        base = back.get(m.name.split(".")[0], m.name.split(".")[0])
        want = form["swap"].get(base, base)
        if m.name.split(".")[0] != want:
            tgt = bpy.data.materials.get(want)
            if tgt:
                slot.material = tgt
                swapped += 1
proxy = next((o for o in col.all_objects if (o.get("hjt_src_name") or o.name) == form.get("proxy", "")), None)
for o in col.objects:
    mod = o.modifiers.get("ZZZ Hair Stencil")
    if mod and proxy:
        for it in mod.node_group.interface.items_tree:
            if getattr(it, "in_out", None) == "INPUT" and it.name == "Proxy":
                getattr(mod.properties.inputs, it.identifier).value = proxy
col["zzz_form"] = FORM
bpy.context.view_layer.update()
result = {"form": FORM, "label": form["label"], "swapped_slots": swapped, "hidden": sorted(hidden), "proxy": proxy.name if proxy else None}
