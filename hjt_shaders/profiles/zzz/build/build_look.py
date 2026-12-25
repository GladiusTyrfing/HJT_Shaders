import hashlib
import json
import os
import sys

import bpy

_src_path = os.path.join(os.path.dirname(os.path.abspath(sys._getframe().f_code.co_filename)), "build_materials.py")
with open(_src_path, encoding="utf-8") as _fh:
    _src = _fh.read()
exec(compile(_src[:_src.index("\nreport = {}\n")], _src_path, "exec"), globals())

PORTED = {"NapAvatarStandard", "NapAvatarStandardFace", "NapAvatarStandardEye", "NapAvatarStandardTransparent",
          "NapAvatarStandardEnergyOpaque", "NapAvatarStandardGunEye", "NapAvatarProp"}

look_name = globals().get("NAME") or os.path.splitext(os.path.basename(LOOK_JSON))[0]
with open(LOOK_JSON, "rb") as _fh:
    _raw = _fh.read()
js = fix_textures(normalize(json.loads(_raw.decode("utf-8-sig"))))
shader = role_shader(js)
known = (shader in PORTED or shader in SH_ENERGY or shader in SH_SCENE
         or shader in (SH_SCREEN, SH_WEAPON, SH_GLITCH, SH_HEAD, SH_DISSOLVE, SH_FIRE))
if not known or shader == SH_PROXY:
    result = None
else:
    mat = bpy.data.materials.get(look_name)
    fresh = mat is None
    if fresh:
        mat = bpy.data.materials.new(look_name)
    mat["zzz_look_base"] = BASE
    try:
        if shader == SH_SCREEN:
            build_screen(mat, js)
        elif shader in SH_SCENE:
            build_scene(mat, js)
        elif shader == SH_WEAPON:
            build_weapon(mat, js)
        elif shader in SH_ENERGY:
            build_energy(mat, js, shader)
        elif shader == SH_GLITCH:
            build_glitch(mat, js)
        elif shader == SH_HEAD:
            build_energy_head(mat, js)
        elif shader == SH_DISSOLVE:
            build_particle_dissolve(mat, js)
        elif shader == SH_FIRE:
            build_sunbringer_fire(mat, js)
        else:
            build(mat, js)
    except Exception:
        if fresh:
            bpy.data.materials.remove(mat)
        raise
    mat["gs_key"] = BUILD_KEY + hashlib.sha1(_raw).hexdigest()[:16]
    result = mat.name
