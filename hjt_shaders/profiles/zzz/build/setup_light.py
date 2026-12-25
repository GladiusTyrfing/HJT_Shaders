import bpy
import math

sc = bpy.context.scene
col = bpy.data.collections.get("ZZZ Lighting") or bpy.data.collections.new("ZZZ Lighting")
if col.name not in sc.collection.children:
    sc.collection.children.link(col)
sun = bpy.data.objects.get("ZZZ_Light")
if not sun:
    sun = bpy.data.objects.new("ZZZ_Light", bpy.data.lights.new("ZZZ_Light", "SUN"))
    col.objects.link(sun)
    sun.rotation_euler = (math.radians(50), math.radians(20), math.radians(35))
sc.eevee.taa_samples = max(sc.eevee.taa_samples, 16)
sc.eevee.use_taa_reprojection = False
sc.eevee.ray_tracing_options.screen_trace_quality = 1.0
sc.driver_remove('["zzz_light_dir"]')
sc.driver_remove('["zzz_light_color"]')
ld = sun.data
ld.energy = 1.0
if tuple(round(c, 3) for c in ld.color) in ((1.0, 0.97, 0.93), (1.0, 1.0, 1.0)):
    ld.color = (0.75473, 0.80521, 0.85)
ld.angle = 0.0
ld.use_shadow = True
ld.use_shadow_jitter = False
ld.shadow_maximum_resolution = 0.0087
ld.shadow_filter_radius = 1.5
sc.eevee.use_shadows = True
sc.eevee.use_shadow_jitter_viewport = False
if int(sc.eevee.shadow_pool_size) < 1024:
    sc.eevee.shadow_pool_size = "1024"
for lo in sc.objects:
    if lo.type == "LIGHT" and lo.data.type == "SUN" and (lo == sun or "zzz_rim_color" in lo.data.keys()):
        lo.data.angle = 0.0
        lo.data.use_shadow_jitter = False
for cn in ("ZZZ Hair Shadow Casters", "ZZZ Hair Shadow Receivers"):
    if cn in bpy.data.collections:
        bpy.data.collections.remove(bpy.data.collections[cn])
for idb in (sun, ld):
    if "zzz_rim_intensity" in idb.keys() and abs(float(idb["zzz_rim_intensity"]) - 0.35) < 1e-4:
        idb["zzz_rim_intensity"] = 1.0
props = {"zzz_rim_color": (1.0, 1.0, 1.0), "zzz_rim_intensity": 1.0, "zzz_rim_style_height": 1.0, "zzz_rim_style_below": 1.0,
         "zzz_rim_rot_x": 0.0, "zzz_rim_rot_y": 0.0, "zzz_rim_rot_z": 0.0,
         "zzz_post_outline_tint": (0.75102, 0.72245, 0.8),
         "zzz_shadow_strength": 0.8, "zzz_shadow_filter": 0.0087, "zzz_shadow_enable": 1.0}
for idb in (sun, ld):
    if "zzz_shadow_softness" in idb.keys():
        del idb["zzz_shadow_softness"]
    if "zzz_rim_rot" in idb.keys():
        del idb["zzz_rim_rot"]
TINTS = {"front": (1.0, 0.97453, 0.87264), "sss": (1.0, 0.82311, 0.78774), "shallow": (1.0, 0.9, 0.935),
         "shallow_fade": (0.8, 0.68, 0.72138), "shadow": (0.75102, 0.72245, 0.8), "shadow_fade": (0.67663, 0.63587, 0.75)}
for side in ("skin", "post"):
    for t, v in TINTS.items():
        props["zzz_%s_%s_tint" % (side, t)] = v
for idb in (sun, ld):
    for k, v in props.items():
        if k not in idb.keys() or (k.endswith("_tint") and tuple(round(x, 4) for x in idb[k]) == (1.0, 1.0, 1.0)):
            idb[k] = v
        ui = idb.id_properties_ui(k)
        if k.startswith("zzz_rim_rot_"):
            ui.update(min=-360.0, max=360.0, soft_min=-180.0, soft_max=180.0, step=100)
        elif isinstance(v, tuple):
            ui.update(subtype="COLOR", min=0.0, soft_max=4.0)
        elif k.startswith("zzz_rim_style"):
            ui.update(min=0.0, max=1.0)
        else:
            ui.update(min=0.0, soft_max=2.0)
SUN_DIR = ("cos(rz)*sin(ry)*cos(rx)+sin(rz)*sin(rx)", "sin(rz)*sin(ry)*cos(rx)-cos(rz)*sin(rx)", "cos(ry)*cos(rx)")
if "zzz_sun_dir" not in sc.keys():
    sc["zzz_sun_dir"] = (0.0, 0.0, 1.0)
sc.id_properties_ui("zzz_sun_dir").update(min=-1.0, max=1.0)
for i, expr in enumerate(SUN_DIR):
    sc.driver_remove('["zzz_sun_dir"]', i)
    d = sc.driver_add('["zzz_sun_dir"]', i).driver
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
if "zzz_screen_aspect" not in sc.keys():
    sc["zzz_screen_aspect"] = 1.7777778
sc.driver_remove('["zzz_screen_aspect"]')
ad = sc.driver_add('["zzz_screen_aspect"]').driver
ad.type = "SCRIPTED"
for vn, path in (("rx", "render.resolution_x"), ("ry", "render.resolution_y"), ("ax", "render.pixel_aspect_x"),
                 ("ay", "render.pixel_aspect_y")):
    v = ad.variables.new()
    v.name = vn
    v.type = "SINGLE_PROP"
    v.targets[0].id_type = "SCENE"
    v.targets[0].id = sc
    v.targets[0].data_path = path
ad.expression = "(rx * ax) / max(ry * ay, 1)"
old = bpy.data.objects.get("ZZZ_HairStencilLight")
if old:
    bpy.data.objects.remove(old)
if "ZZZ_HairStencilLight" in bpy.data.lights:
    bpy.data.lights.remove(bpy.data.lights["ZZZ_HairStencilLight"])
for name in ("ZZZ_Test_Dir", "ZZZ_Test_Acc", "ZZZ_Test_Fac", "ZZZ_Test_A", "ZZZ_Test_B", "ZZZ_Test_C", "ZZZ_Test_D"):
    o = bpy.data.objects.get(name)
    if o:
        me = o.data
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(me)
    if name in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials[name])
if "ZZZ Test" in bpy.data.collections:
    bpy.data.collections.remove(bpy.data.collections["ZZZ Test"])
result = {"sun_energy": ld.energy, "shadows": ld.use_shadow}
