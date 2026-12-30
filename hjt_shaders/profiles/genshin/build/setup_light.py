import bpy
import math

sc = bpy.context.scene
col = bpy.data.collections.get("GI Lighting") or bpy.data.collections.new("GI Lighting")
if col.name not in sc.collection.children:
    sc.collection.children.link(col)
for legacy in ("GI_Sun", "GI_Head"):
    ob = bpy.data.objects.get(legacy)
    if ob:
        data = ob.data
        bpy.data.objects.remove(ob)
        if data is not None and data.users == 0:
            bpy.data.lights.remove(data)
sun = bpy.data.objects.get("GI_Light")
if not sun:
    sun = bpy.data.objects.new("GI_Light", bpy.data.lights.new("GI_Light", "SUN"))
    col.objects.link(sun)
    sun.rotation_euler = (math.radians(50), 0.0, math.radians(-35))
    sun.data.color = globals().get("LIGHT_COLOR", (1.0, 1.0, 1.0))
elif sun.get("gi_template") and "OLD_LIGHT_COLOR" in globals() and all(
        abs(a - b) < 1e-4 for a, b in zip(sun.data.color, globals()["OLD_LIGHT_COLOR"])):
    sun.data.color = LIGHT_COLOR
ld = sun.data
ld.energy = 1.0
ld.angle = 0.0
ld.use_shadow = True
ld.use_shadow_jitter = False
ld.shadow_filter_radius = 1.0
sc.eevee.use_shadows = True
if int(sc.eevee.shadow_pool_size) < 1024:
    sc.eevee.shadow_pool_size = "1024"
sc.eevee.use_shadow_jitter_viewport = False
sc.eevee.use_taa_reprojection = False
sc.eevee.taa_samples = max(sc.eevee.taa_samples, 64)
LIGHT_PROPS = globals().get("LIGHT_PROPS", {})
for idb in (sun, ld):
    for k, v in LIGHT_PROPS.items():
        if k not in idb.keys():
            idb[k] = v
        ui = idb.id_properties_ui(k)
        if isinstance(v, tuple):
            ui.update(subtype="COLOR", min=0.0, soft_max=4.0)
        else:
            ui.update(min=0.0, soft_max=2.0)
SCENE_PROPS = globals().get("SCENE_PROPS", {})
for k, v in SCENE_PROPS.items():
    if k not in sc.keys():
        sc[k] = v
    if isinstance(v, bool):
        continue
    ui = sc.id_properties_ui(k)
    if isinstance(v, tuple):
        ui.update(subtype="COLOR", min=0.0, soft_max=4.0)
    else:
        ui.update(min=0.0, max=2.0, soft_max=2.0)
SUN_DIR = ("cos(rz)*sin(ry)*cos(rx)+sin(rz)*sin(rx)", "sin(rz)*sin(ry)*cos(rx)-cos(rz)*sin(rx)", "cos(ry)*cos(rx)")
if "gi_sun_dir" not in sc.keys():
    sc["gi_sun_dir"] = (0.0, 0.0, 1.0)
sc.id_properties_ui("gi_sun_dir").update(min=-1.0, max=1.0)
for i, expr in enumerate(SUN_DIR):
    sc.driver_remove('["gi_sun_dir"]', i)
    d = sc.driver_add('["gi_sun_dir"]', i).driver
    d.type = "SCRIPTED"
    for vn, ch in (("rx", "ROT_X"), ("ry", "ROT_Y"), ("rz", "ROT_Z")):
        v = d.variables.new()
        v.name = vn
        v.type = "TRANSFORMS"
        t = v.targets[0]
        t.id = sun
        t.transform_type = ch
        t.transform_space = "WORLD_SPACE"
        t.rotation_mode = "XYZ"
    d.expression = expr
sc["gi_time"] = 0.0
sc.driver_remove('["gi_time"]')
td = sc.driver_add('["gi_time"]').driver
td.type = "SCRIPTED"
td.expression = "frame / 24.0"
sc.view_settings.view_transform = "Standard"
sc.view_settings.look = "None"
result = {"light": sun.name, "props": sorted(LIGHT_PROPS), "scene": sorted(SCENE_PROPS)}
