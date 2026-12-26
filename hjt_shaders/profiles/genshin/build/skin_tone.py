import bpy

AGENT = globals()["AGENT"]
TONE = int(globals().get("TONE") or 0)
col = bpy.data.collections[AGENT]
tone = tone_by_id(TONE)
if tone is None:
    result = {"error": "unknown tone %s" % TONE}
else:
    col[TONE_KEY] = TONE
    vals = tone_values(tone)
    done = 0
    mats = {s.material for o in col.all_objects for s in getattr(o, "material_slots", ()) if s.material and s.material.node_tree}
    for m in mats:
        for n in m.node_tree.nodes:
            if n.type == "GROUP" and n.node_tree and "Skin Tone Face" in n.inputs:
                for k, v in vals.items():
                    if k in n.inputs:
                        n.inputs[k].default_value = v
                done += 1
                om = bpy.data.materials.get(m.get("gi_outline_mat", ""))
                if om is not None and om.node_tree:
                    oc = tone_outline(vals["Skin Tint Color"], vals["Skin Tint Second Color"], m.get("gi_skin_outline_lerp", 1.0))
                    for on in om.node_tree.nodes:
                        if on.type == "GROUP":
                            for k in range(1, 6):
                                if "Outline Color %d" % k in on.inputs:
                                    on.inputs["Outline Color %d" % k].default_value = oc
    result = {"tone": tone["name"], "materials": done, "painted": bool(col.get(TONE_PAINTED))}
