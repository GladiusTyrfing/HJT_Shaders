import hashlib
import json
import re

import bpy

IN, OUT = "INPUT", "OUTPUT"
F, C, V, S, I, BO, BU, CL = ("NodeSocketFloat", "NodeSocketColor", "NodeSocketVector", "NodeSocketShader",
                             "NodeSocketInt", "NodeSocketBool", "NodeSocketBundle", "NodeSocketClosure")
SOCK = {"RGBA": C, "FLOAT": F, "VECTOR": V, "INT": I, "BOOLEAN": BO}
WHITE = (1.0, 1.0, 1.0, 1.0)
CUR = [None]
FRAME_TITLES = {
    "Per light": "Per Light", "Game globals from light": "Light Globals", "Scene shadow": "Scene Shadow",
    "Light bundle": "Light Bundle", "Material ID from lightmap": "Material ID", "Bundles": "Bundles",
    "Shadow test and ramp U": "Shadow Test", "Ramp rows": "Ramp Rows", "Toon colour": "Toon Colour",
    "No-ramp path": "No Ramp", "Dim light": "Dim Light", "theta": "Light Angle",
    "U flipped on one light side": "Face Flip", "Face map": "Face Map", "Blinn-Phong toon": "Blinn Phong",
    "SpecMulti * SpecColor *": "Specular Colour", "Matcap UV": "Matcap UV", "Metal colour": "Metal Colour",
    "Second highlight": "Second Highlight", "G-buffer 'Albedo'": "Lit Colour", "G-buffer 'U'": "Shadow Colour",
    "Deferred character pass": "Deferred Pass", "Brightness limit": "Brightness Limit",
    "Pixel in head space": "Head Space", "Eye region": "Eye Region", "Game hair-shadow pass": "Shadow Shift",
    "Hair map": "Hair Map", "0 Game values": "Params", "1 Vertex colour": "Vertex Colour",
    "1b Normal map": "Normal Map", "1c HAIR_MAP": "Hair Map", "2 Head axes": "Head Axes", "3 Surface": "Surface",
    "4 Light": "Light", "5 Diffuse ramp / Face": "Toon Bands", "5b Eye Uber": "Eye Uber", "5b Depth eye": "Depth Eye", "6 Specular": "Specular",
    "7b Per-pixel metal blend": "Metal Blend", "7c Expression flipbook on UV1": "Expression",
    "7c Expression flipbook on": "Expression", "7c2 Face decal": "Face Decal", "2b Shell fur": "Shell Fur", "7g Shell fur light": "Shell Fur", "8 Combine": "Combine", "9 Light Accumulation": "Lighting",
    "9a See-through stencil": "AOV", "9b Custom emission": "Custom Emission",
    "10 Outline shell drawn by this same material": "Outline Shell", "10 Outline shell drawn by": "Outline Shell",
    "Unlit part": "Unlit", "Head axes": "Head Frame", "Game globals from light props": "Light Globals",
    "Material ID from lightmap alpha": "Material ID", "SpecMulti * SpecColor * lightmap.R * lerp": "Specular Colour",
    "1g Monster Granite family": "Granite", "7k Lit effect chain head": "Lit Effect Head",
    "7j Lit effect chain after the effect stages": "Lit Effect Chain",
}
BLACK = (0.0, 0.0, 0.0, 1.0)

PER_ID = [("Color", "RGBA", (1.0, 1.0, 1.0)), ("Shininess", "FLOAT", 10.0), ("Spec Multi", "FLOAT", 0.1),
          ("Spec Color", "RGBA", (1.0, 1.0, 1.0)), ("Spec Opacity", "FLOAT", 0.0), ("Soft On", "FLOAT", 0.0),
          ("Soft Range", "FLOAT", 0.0), ("First Shadow", "RGBA", (0.9, 0.7, 0.75)),
          ("Cool Shadow", "RGBA", (0.9, 0.7, 0.75)), ("Emission Scaler", "FLOAT", 1.0),
          ("Emission Color", "RGBA", (1.0, 1.0, 1.0)), ("Transition Range", "FLOAT", 0.01),
          ("Transition Softness", "FLOAT", 0.5)]
GLOBAL = [("Light Area", "FLOAT", 0.55), ("Shadow Ramp Width", "FLOAT", 1.0), ("Use Vertex Ramp Width", "FLOAT", 1.0),
          ("Use Vertex Color AO", "FLOAT", 1.0), ("Use LightMap AO", "FLOAT", 1.0), ("AO Remap", "FLOAT", 1.0),
          ("AO Off Value", "FLOAT", 0.5),
          ("Use Cool Shadow", "FLOAT", 1.0),
          ("Use Material 2", "FLOAT", 1.0), ("Use Material 3", "FLOAT", 1.0), ("Use Material 4", "FLOAT", 1.0),
          ("Use Material 5", "FLOAT", 1.0), ("Spec In Shadow", "FLOAT", 0.15), ("Use Shadow Transition", "FLOAT", 0.0),
          ("Hair Map Anti Alias", "FLOAT", 0.0), ("AO Shadow Warp Scale", "FLOAT", 1.0), ("Select Mat ID", "FLOAT", 0.0),
          ("Main Tex Alpha Use", "FLOAT", 0.0), ("Main Tex Alpha Cutoff", "FLOAT", 0.5),
          ("Main Tex Transparent Alpha", "FLOAT", 1.0),
          ("Face Blush Strength", "FLOAT", 0.0), ("Face Blush Color", "RGBA", (1.0, 0.6, 0.45)),
          ("Emission Scaler", "FLOAT", 1.0), ("Emission Color", "RGBA", (1.0, 1.0, 1.0)),
          ("Emission Strength", "FLOAT", 0.0),
          ("MT Map Brightness", "FLOAT", 3.0), ("MT Map Tile Scale", "FLOAT", 1.0), ("MT Shininess", "FLOAT", 4.0),
          ("MT Specular Scale", "FLOAT", 1.0), ("MT Sharp Layer Offset", "FLOAT", 0.95),
          ("MT Sharp Layer Color", "RGBA", (1.0, 1.0, 1.0)), ("MT Map Dark Color", "RGBA", (0.45, 0.25, 0.19)),
          ("MT Map Light Color", "RGBA", (1.0, 1.0, 1.0)), ("MT Shadow Multi Color", "RGBA", (0.71, 0.71, 0.81)),
          ("MT Specular Offset", "FLOAT", 0.0), ("MT Use Specular Ramp", "FLOAT", 1.0),
          ("MT Specular Color", "RGBA", (1.0, 1.0, 1.0)), ("MT Specular AO", "FLOAT", 0.0),
          ("MT Specular Shadow Scale", "FLOAT", 0.0),
          ("Face Map Softness", "FLOAT", 0.001), ("Face Map Rotate Offset", "FLOAT", 0.0),
          ("Face SDF Sharpness", "FLOAT", 100.0), ("Face Shadow Offset", "FLOAT", 0.0),
          ("Face SDF Threshold Min", "FLOAT", 0.03), ("Face SDF Threshold Max", "FLOAT", 0.97),
          ("Face Shadow Ramp Min", "FLOAT", 0.0), ("Face Shadow Ramp Max", "FLOAT", 1.0),
          ("Leather Specular Color", "RGBA", (1.0, 1.0, 1.0)), ("Leather Specular Shift", "FLOAT", -1.0),
          ("Leather Specular Range", "FLOAT", 50.0), ("Leather Specular Sharpe", "FLOAT", 1.0),
          ("Leather Specular Scale", "FLOAT", 0.0), ("Leather Detail Color", "RGBA", (1.0, 1.0, 1.0)),
          ("Leather Detail Range", "FLOAT", 50.0), ("Leather Detail Sharpe", "FLOAT", 1.0),
          ("Leather Detail Scale", "FLOAT", 0.0), ("Leather Laser Scale", "FLOAT", 0.5),
          ("Leather Laser Tiling", "FLOAT", 1.0), ("Leather Laser Offset", "FLOAT", 0.0),
          ("Leather Reflect Scale", "FLOAT", 1.0), ("Leather Reflect Offset", "FLOAT", 0.5)]
SEE = [("Hair Transparent Value", "FLOAT", 0.5), ("Use Hair Alpha Limitation", "FLOAT", 0.0), ("Use Hair Alpha Mask", "FLOAT", 0.0),
       ("Hair Trans Remap Hori", "VECTOR", (5.0, 4.0, 0.0)), ("Hair Trans Remap Vert", "VECTOR", (1.5385, 0.0, 0.0))]
HSH = [("Hair Shadow Extrusion", "FLOAT", 1.0), ("Hair Shadow Stencil Shift", "VECTOR", (0.0, 0.0, 0.0)),
       ("Hair Shadow Vertical Remap", "VECTOR", (1.0, 0.0, 0.0)), ("Hair Shadow Light Shift", "FLOAT", 0.0)]
EYE = [("Eye Disc Center", "VECTOR", (0.5, 0.5, 0.0)), ("Eye Disc Radius", "FLOAT", 0.4),
       ("Eye Disc Feather", "FLOAT", 0.065), ("Eye Parallax Scale", "FLOAT", 0.2), ("Eye Depth Power", "FLOAT", 1.2),
       ("Eye Iris Center", "VECTOR", (0.5, 0.5, 0.0)), ("Eye Iris Scale", "VECTOR", (1.0, 1.0, 0.0)),
       ("Eye Mask Remap", "VECTOR", (0.0, 1.0, 0.0)), ("Eye Shadow Tint", "RGBA", (1.0, 1.0, 1.0)),
       ("Caustic Refracted", "FLOAT", 1.0), ("Caustic Center", "VECTOR", (0.5, 0.5, 0.0)),
       ("Caustic Color", "RGBA", (0.34, 0.29, 1.49)), ("Caustic Light Offset", "VECTOR", (0.0, 0.0, 0.0)),
       ("Caustic Sharpness", "FLOAT", 2.46), ("Caustic Angle Response", "FLOAT", 0.45),
       ("Caustic Light Influence", "FLOAT", 0.698), ("Caustic Front Back", "FLOAT", 0.087),
       ("Caustic Back Light Min", "FLOAT", 0.35), ("Caustic Binary", "FLOAT", 0.0), ("Caustic Threshold", "FLOAT", 0.5)]
for _k in (1, 2, 3):
    EYE += [("L%d On" % _k, "BOOLEAN", False), ("L%d Tint" % _k, "RGBA", (1.0, 1.0, 1.0)), ("L%d Intensity" % _k, "FLOAT", 1.0),
            ("L%d Blend" % _k, "FLOAT", 0.0), ("L%d Parallax" % _k, "FLOAT", 0.1),
            ("L%d Scroll" % _k, "VECTOR", (0.0, 0.0, 0.0)), ("L%d Scale" % _k, "VECTOR", (1.0, 1.0, 0.0)),
            ("L%d Pivot" % _k, "VECTOR", (0.5, 0.5, 0.0)), ("L%d Rot Speed" % _k, "FLOAT", 0.0),
            ("L%d Rot Offset" % _k, "FLOAT", 0.0), ("L%d Sine Dir" % _k, "VECTOR", (0.0, 0.0, 0.0)),
            ("L%d Sine Speed" % _k, "FLOAT", 0.0), ("L%d Sine Amp" % _k, "FLOAT", 0.0),
            ("L%d Use Ramp" % _k, "FLOAT", 0.0), ("L%d Ramp Strength" % _k, "FLOAT", 1.0),
            ("L%d Ramp Blend" % _k, "FLOAT", 0.0)]
RING = [("Tint", "RGBA"), ("Intensity", "FLOAT"), ("Blend", "FLOAT"), ("Parallax", "FLOAT"), ("Scroll", "VECTOR"),
        ("Scale", "VECTOR"), ("Pivot", "VECTOR"), ("Rot Speed", "FLOAT"), ("Rot Offset", "FLOAT"), ("Sine Dir", "VECTOR"),
        ("Sine Speed", "FLOAT"), ("Sine Amp", "FLOAT"), ("Use Ramp", "FLOAT"), ("Ramp Strength", "FLOAT"), ("Ramp Blend", "FLOAT")]
EYE += [("Matcap Intensity", "FLOAT", 0.0), ("Matcap Blend", "FLOAT", 0.0), ("Matcap Spherical Lerp", "FLOAT", 0.3),
        ("Matcap Invert UV", "VECTOR", (0.0, 0.0, 0.0)), ("Matcap Threshold", "FLOAT", 0.5),
        ("Matcap Smoothness", "FLOAT", 0.5), ("Matcap Use Binary", "FLOAT", 0.0), ("Matcap Tint", "RGBA", (1.0, 1.0, 1.0)),
        ("Highlight Color", "RGBA", (1.0, 1.0, 1.0)), ("Highlight Intensity", "FLOAT", 1.0),
        ("Highlight Center", "FLOAT", 0.5), ("Highlight Invert", "FLOAT", 0.0), ("Highlight Use Ramp", "FLOAT", 0.0),
        ("Highlight Ramp Width", "FLOAT", 1.0)]
WEAPON = [("Weapon Mask From Main Alpha", "BOOLEAN", False), ("Emission ADD Color", "RGBA", (1.0, 1.0, 1.0)),
          ("Emission ADD Scale", "FLOAT", 0.0), ("Emission ADD Warp Soft", "FLOAT", 1.0),
          ("Emission ADD Warp Scale", "VECTOR", (1.0, 1.0, 0.0)), ("Emission ADD Warp Offset", "VECTOR", (0.0, 0.0, 0.0)),
          ("Emission ADD Speed", "VECTOR", (0.0, 0.0, 0.0)), ("Weapon Pattern Color", "RGBA", (1.0, 1.0, 1.0)),
          ("Weapon Pattern Scale", "VECTOR", (1.0, 1.0, 0.0)), ("Weapon Pattern Offset", "VECTOR", (0.0, 0.0, 0.0)),
          ("Pattern Speed", "FLOAT", 0.0), ("Weapon Dissolve Value", "FLOAT", 1.0), ("Dissolve Direction", "BOOLEAN", False),
          ("Skill Emission Color", "RGBA", (0.0, 0.0, 0.0)), ("Skill Emission Power", "FLOAT", 1.0),
          ("Skill Emission Scaler", "FLOAT", 0.0), ("Weapon Dissolve Clip", "BOOLEAN", False),
          ("Scan Scale", "VECTOR", (1.0, 1.0, 0.0)), ("Scan Offset", "VECTOR", (0.0, 0.0, 0.0)), ("Scan Speed", "FLOAT", 0.0),
          ("Scan Flip", "BOOLEAN", False), ("Scan Color", "RGBA", (1.0, 1.0, 1.0)), ("Scan Color Scaler", "FLOAT", 1.0),
          ("Emission ADD Noise Scale", "VECTOR", (1.0, 1.0, 0.0)), ("Emission ADD Noise Offset", "VECTOR", (0.0, 0.0, 0.0)),
          ("Emission ADD Noise Speed", "VECTOR", (0.0, 0.0, 0.0)), ("Emission ADD Noise Strength", "FLOAT", 0.0),
          ("Emission ADD Tex Color", "BOOLEAN", False), ("Emission ADD Color Scale", "VECTOR", (1.0, 1.0, 0.0)),
          ("Emission ADD Color Offset", "VECTOR", (0.0, 0.0, 0.0)), ("Emission ADD Color Strength", "FLOAT", 0.0)]
WEAPON_FEAT = ("Weapon Emission", "Weapon Effects", "Skill Emission", "Weapon Scan")
MUSIC = [("Music Color", "RGBA", (1.0, 1.0, 1.0)), ("Music Intensity", "FLOAT", 1.0), ("Music Speed", "FLOAT", 0.0),
         ("Music Height", "FLOAT", 0.0), ("Rotation Center", "VECTOR", (0.5, 0.5, 0.0)), ("Rotation Speed", "FLOAT", 0.0)]
FIRE = [("Fire Intensity", "FLOAT", 1.0), ("Fire Color", "RGBA", (1.0, 1.0, 1.0)), ("Fire Alpha Color", "RGBA", (0.0, 0.0, 0.0)),
        ("Fire Ramp Speed", "VECTOR", (0.0, 0.0, 0.0)), ("Fire Noise Scale", "VECTOR", (1.0, 1.0, 0.0)),
        ("Fire Noise Offset", "VECTOR", (0.0, 0.0, 0.0)), ("Fire Noise Speed", "VECTOR", (0.0, 0.0, 0.0)),
        ("Fire Noise Bright", "FLOAT", 0.15), ("Fire Detail Noise Scale", "VECTOR", (1.0, 1.0, 0.0)),
        ("Fire Detail Noise Offset", "VECTOR", (0.0, 0.0, 0.0)), ("Fire Detail Noise Speed", "VECTOR", (0.0, 0.0, 0.0)),
        ("Fire Detail Noise Bright", "FLOAT", 0.15), ("Fire Mask Scale", "VECTOR", (1.0, 1.0, 0.0)),
        ("Fire Mask Offset", "VECTOR", (0.0, 0.0, 0.0)), ("Fire Detail Color", "RGBA", (1.0, 1.0, 1.0)),
        ("Fire Detail Scale", "VECTOR", (1.0, 1.0, 0.0)), ("Fire Detail Offset", "VECTOR", (0.0, 0.0, 0.0)),
        ("Fire Detail Speed", "VECTOR", (0.0, 0.0, 0.0))]
STAR = [("Star Color", "RGBA", (1.0, 1.0, 1.0)), ("Star Scale", "FLOAT", 1.0), ("Star Map Scale", "VECTOR", (1.0, 1.0, 0.0)),
        ("Star Map Offset", "VECTOR", (0.0, 0.0, 0.0)), ("Star Map Speed", "VECTOR", (0.0, 0.0, 0.0)),
        ("Star Mask Scale", "VECTOR", (1.0, 1.0, 0.0)), ("Star Mask Offset", "VECTOR", (0.0, 0.0, 0.0))]
PARALLAX = [("Parallax Intensity", "FLOAT", 0.0), ("Parallax Mask", "BOOLEAN", False), ("Parallax Mask Intensity", "FLOAT", 0.0),
            ("Parallax Mask Color", "RGBA", (1.0, 1.0, 1.0)), ("Parallax Mask Alpha", "FLOAT", 1.0)]
MOSAIC = [("Mosaic Color Top", "RGBA", (0.0, 0.0, 0.0)), ("Mosaic Color Down", "RGBA", (0.0, 0.0, 0.0)),
          ("Line Color Top", "RGBA", (0.0, 0.0, 0.0)), ("Line Color Down", "RGBA", (0.0, 0.0, 0.0)),
          ("Mosaic Color Height", "FLOAT", 0.0), ("Mosaic Color Range", "FLOAT", 0.1), ("Mosaic Local UV", "FLOAT", 0.0),
          ("Mosaic Tiling", "FLOAT", 1.0), ("Mosaic Offset Speed", "VECTOR", (0.0, 0.0, 0.0)), ("Mosaic Speed", "FLOAT", 0.0),
          ("Mosaic Columns", "FLOAT", 1.0), ("Mosaic Line Scale", "FLOAT", 0.0), ("Mosaic Scale", "FLOAT", 0.0)]
LAMP_TEX = ("Color", "Mask", "Noise", "Base", "Mask Noise", "Dir", "Matcap")
LAMP = [("Lamp Color UV1", "BOOLEAN", False), ("Lamp Color Scale", "VECTOR", (1.0, 1.0, 0.0)),
        ("Lamp Color Offset", "VECTOR", (0.0, 0.0, 0.0)), ("Lamp Color Channel", "INT", 0),
        ("Lamp Color Light", "RGBA", (1.0, 1.0, 1.0)), ("Lamp Color Dark", "RGBA", (0.0, 0.0, 0.0)),
        ("Lamp Gradient Offset", "FLOAT", 0.0), ("Lamp Gradient Softness", "FLOAT", 1.0),
        ("Lamp Mask UV1", "BOOLEAN", False), ("Lamp Mask Scale", "VECTOR", (1.0, 1.0, 0.0)),
        ("Lamp Mask Offset", "VECTOR", (0.0, 0.0, 0.0)), ("Lamp Mask Channel", "INT", 0), ("Lamp Mask Brightness", "FLOAT", 1.0),
        ("Lamp Noise", "BOOLEAN", False), ("Lamp Noise UV1", "BOOLEAN", False), ("Lamp Noise Scale", "VECTOR", (1.0, 1.0, 0.0)),
        ("Lamp Noise Offset", "VECTOR", (0.0, 0.0, 0.0)), ("Lamp Noise Speed", "VECTOR", (0.0, 0.0, 0.0)),
        ("Lamp Noise Channel", "INT", 0), ("Lamp Noise Strength", "FLOAT", 0.0), ("Lamp Noise Bias", "FLOAT", 0.0),
        ("Lamp Base", "BOOLEAN", False), ("Lamp Base UV1", "BOOLEAN", False), ("Lamp Base Scale", "VECTOR", (1.0, 1.0, 0.0)),
        ("Lamp Base Offset", "VECTOR", (0.0, 0.0, 0.0)), ("Lamp Base Speed", "VECTOR", (0.0, 0.0, 0.0)),
        ("Lamp Base Channel", "INT", 0), ("Lamp Base Light", "RGBA", (1.0, 1.0, 1.0)), ("Lamp Base Dark", "RGBA", (0.0, 0.0, 0.0)),
        ("Lamp Side Mask", "BOOLEAN", False), ("Lamp Side Range", "FLOAT", 0.5), ("Lamp Side Fade", "FLOAT", 0.5),
        ("Lamp Side Noise Strength", "FLOAT", 0.5), ("Lamp Side Noise Bias", "FLOAT", 0.5),
        ("Lamp Dir Mask", "BOOLEAN", False), ("Lamp Dir UV1", "BOOLEAN", False), ("Lamp Dir Scale", "VECTOR", (1.0, 1.0, 0.0)),
        ("Lamp Dir Offset", "VECTOR", (0.0, 0.0, 0.0)), ("Lamp Dir Channel", "INT", 0), ("Lamp Dir Range", "FLOAT", 0.5),
        ("Lamp Dir Fade", "FLOAT", 0.5), ("Lamp Dir Noise Strength", "FLOAT", 0.5), ("Lamp Dir Noise Bias", "FLOAT", 0.5),
        ("Lamp Mask Noise", "BOOLEAN", False), ("Lamp Mask Noise UV1", "BOOLEAN", False),
        ("Lamp Mask Noise Scale", "VECTOR", (1.0, 1.0, 0.0)), ("Lamp Mask Noise Offset", "VECTOR", (0.0, 0.0, 0.0)),
        ("Lamp Mask Noise Speed", "VECTOR", (0.0, 0.0, 0.0)), ("Lamp Mask Noise Channel", "INT", 0),
        ("Lamp Matcap", "BOOLEAN", False), ("Lamp Matcap Size", "FLOAT", 1.0), ("Lamp Matcap Channel", "INT", 0),
        ("Lamp Matcap Light", "RGBA", (1.0, 1.0, 1.0)), ("Lamp Matcap Dark", "RGBA", (0.0, 0.0, 0.0))]
LAMP_FEAT = ("Lamp Two Color", "Lamp Fire Light")
SKK = [("SKK Main Color", "RGBA", (1.0, 1.0, 1.0)), ("SKK Use Base", "BOOLEAN", False), ("SKK Base Scale", "VECTOR", (1.0, 1.0, 0.0)),
       ("SKK Base Offset", "VECTOR", (0.0, 0.0, 0.0)), ("SKK Enhance Color", "RGBA", (1.0, 1.0, 1.0)), ("SKK Enhance Channel", "INT", 0),
       ("SKK Use Screen", "BOOLEAN", False), ("SKK Screen Scale", "VECTOR", (1.0, 1.0, 0.0)),
       ("SKK Screen Speed", "VECTOR", (0.0, 0.0, 0.0)), ("SKK Base Color Dark", "RGBA", (1.0, 1.0, 1.0)),
       ("SKK Base Color Light", "RGBA", (1.0, 1.0, 1.0)), ("SKK Lerp Axis", "INT", 2), ("SKK Lerp Color Dark", "RGBA", (1.0, 1.0, 1.0)),
       ("SKK Lerp Color Light", "RGBA", (1.0, 1.0, 1.0)), ("SKK Ramp Scale", "FLOAT", 1.0), ("SKK Ramp Offset", "FLOAT", 0.0),
       ("SKK Ramp Mirror", "FLOAT", 1.0), ("SKK Overlay Intensity", "FLOAT", 0.0), ("SKK Use Glitter", "BOOLEAN", False),
       ("SKK Glitter Scale", "VECTOR", (1.0, 1.0, 0.0)), ("SKK Glitter Speed", "VECTOR", (0.0, 0.0, 0.0)),
       ("SKK Glitter Color", "RGBA", (1.0, 1.0, 1.0)), ("SKK Glitter Intensity", "FLOAT", 0.0),
       ("SKK Use Glitter Offset", "BOOLEAN", False), ("SKK Glitter Offset Scale", "VECTOR", (1.0, 1.0, 0.0)),
       ("SKK Glitter Offset Offset", "VECTOR", (0.0, 0.0, 0.0))]
ST1 = (1.0, 1.0, 0.0)
ST0 = (0.0, 0.0, 0.0)
W3 = (1.0, 1.0, 1.0)
K3 = (0.0, 0.0, 0.0)
SLIME = [("Slime UV Scale", "VECTOR", ST1), ("Slime UV Offset", "VECTOR", ST0),
         ("Noise 1 Scale", "VECTOR", ST1), ("Noise 1 Offset", "VECTOR", ST0), ("Noise 1 Speed", "VECTOR", (-0.04, -0.04, 0.0)),
         ("Noise 2 Scale", "VECTOR", ST1), ("Noise 2 Offset", "VECTOR", ST0), ("Noise 2 Speed", "VECTOR", (0.03, 0.03, 0.0)),
         ("Mask 1 Scale", "VECTOR", ST1), ("Mask 1 Offset", "VECTOR", ST0), ("Mask 1 Speed", "FLOAT", 0.02),
         ("Mask 2 Scale", "VECTOR", ST1), ("Mask 2 Offset", "VECTOR", ST0), ("Mask 2 Speed", "FLOAT", 0.03),
         ("Noise Offset", "FLOAT", -0.6), ("Noise Brightness", "FLOAT", 0.06), ("Noise Brightness Scale", "FLOAT", 0.5),
         ("Noise Mask Power", "FLOAT", 1.0), ("Noise Mask Range", "FLOAT", 0.0),
         ("Emissive Color", "RGBA", (1.0, 0.0, 0.0)), ("Emissive Fresnel Power", "FLOAT", 0.0),
         ("Charge Color", "RGBA", (1.0, 0.0, 0.0)), ("Charge Value", "FLOAT", 0.0), ("On Fire Stage", "FLOAT", 1.0),
         ("Electric Mask Scale", "VECTOR", ST1), ("Electric Mask Offset", "VECTOR", ST0),
         ("Electric Mask Speed", "VECTOR", ST0), ("Electric Mask Brightness", "FLOAT", 1.5),
         ("Electric Mask Color", "RGBA", (1.0, 1.0, 1.0)),
         ("Ice Normal Scale", "VECTOR", ST1), ("Ice Normal Offset", "VECTOR", ST0),
         ("Ice Normal Intensity", "VECTOR", (0.0, 0.0, 1.0)), ("Ice Bump Scale", "VECTOR", ST1),
         ("Ice Bump Offset", "VECTOR", ST0), ("Bump Offset Height", "FLOAT", 1.0), ("Bump Tex Intensity", "FLOAT", 1.0),
         ("Ice Dark Color", "RGBA", (0.0, 0.0, 0.0)), ("Ice Light Color", "RGBA", (1.0, 1.0, 1.0)),
         ("Has Cube Map", "BOOLEAN", False), ("Cube Map Brightness", "FLOAT", 1.0), ("Cube Map Intensity", "FLOAT", 0.0),
         ("Ice Mask Saturate", "BOOLEAN", False), ("Ice Mask Scale", "VECTOR", ST1), ("Ice Mask Offset", "VECTOR", ST0),
         ("Ice Pattern Scale", "VECTOR", ST1), ("Ice Pattern Offset", "VECTOR", ST0),
         ("Pattern Color 1", "RGBA", (0.0, 0.0, 0.0)), ("Pattern Color 2", "RGBA", (0.0, 0.0, 0.0)),
         ("Ice Brightness", "FLOAT", 1.0), ("Ice Fresnel Scale", "FLOAT", 1.0), ("Ice Fresnel Power", "FLOAT", 1.0),
         ("Ice Highlight Color", "RGBA", (0.0, 0.0, 0.0))]
SLIME_FEAT = ("Slime Flow", "Slime Electric", "Slime Ice")
EXTRAS = [("Main Tex 02", "RGBA", (1.0, 1.0, 1.0)), ("Lerp Tex", "FLOAT", 0.0), ("Main Tex Tint Color", "RGBA", (1.0, 1.0, 1.0)), ("Pulse Frequency", "FLOAT", 0.0),
          ("Pulse Min", "FLOAT", 1.0), ("Pulse Max", "FLOAT", 1.0)]
EXTRAS_FEAT = ("Main Tex Coloring", "Emission Pulsing")
SLIME_NOISE = (("Noise 1", "RGBA"), ("Noise 2", "RGBA"))
SLIME_MAPS = (("Albedo", "RGBA"), ("Mask 1", "RGBA"), ("Mask 2", "RGBA"), ("Normal", "RGBA"), ("Bump", "RGBA"),
              ("Ice Mask", "RGBA"), ("Pattern", "RGBA"), ("Cube", "RGBA"), ("Electric Mask", "RGBA"))
TEXIN = [("Main Tex", "RGBA"), ("Main Alpha", "FLOAT"), ("LightMap Color", "RGBA"), ("LightMap Alpha", "FLOAT"),
         ("LightMap Smooth", "RGBA")]
EYE_TEX = ("Eye Main", "Eye Layer 1", "Eye Layer 2", "Eye Layer 3", "Eye Mask Matcap", "Eye Highlight SDF", "Eye Highlight Ramp")
PARAMS = [(n, t) for n, t, d in GLOBAL] + [("%s %d" % (n, k), t) for n, t, d in PER_ID for k in range(1, 6)]
IDP = [(n, t) for n, t, d in PER_ID]
MASKW = [("Mask %d" % k, "FLOAT") for k in range(2, 6)]
LERP = [("Main Tex Luminance", "FLOAT", 0.0)]
for _k in ("02", "03"):
    LERP += [("Lerp %s Scale" % _k, "VECTOR", (1.0, 1.0, 0.0)), ("Lerp %s Channel" % _k, "INT", 0),
             ("Lerp %s Light" % _k, "RGBA", (1.0, 1.0, 1.0)), ("Lerp %s Dark" % _k, "RGBA", (0.0, 0.0, 0.0)),
             ("Global Lerp %s" % _k, "FLOAT", 0.0)] + [("Lerp %s Mask %d" % (_k, m), "FLOAT", 0.0) for m in range(2, 6)]
for _c in "RGB":
    LERP += [("Detail %s Color" % _c, "RGBA", (1.0, 1.0, 1.0)), ("Detail %s Alpha" % _c, "FLOAT", 1.0)]
TEXLINE = [("Texture Line Thickness", "FLOAT", 0.6), ("Texture Line Smoothness", "FLOAT", 0.1),
           ("Texture Line Distance", "VECTOR", (0.1, 0.6, 1.0)), ("Texture Line Multiplier", "RGBA", (0.0, 0.0, 0.0))]
DEATH = [("Death Dissolve Value", "FLOAT", 0.0), ("Death Edge Width", "FLOAT", 1.1), ("Death Edge Color", "RGBA", (1.0, 1.0, 1.0)),
         ("Death Edge Scaler", "FLOAT", 1.0), ("Death Tint Color", "RGBA", (1.0, 1.0, 1.0)), ("Death Mode", "INT", 0),
         ("Death Base Color", "RGBA", (0.0, 0.0, 0.0)), ("Death Rim", "BOOLEAN", False), ("Death Rim Color", "RGBA", (0.0, 0.0, 0.0)),
         ("Death Rim Power", "FLOAT", 1.5), ("Death Live", "BOOLEAN", False)]
SURF = [("Albedo", "RGBA"), ("Alpha", "FLOAT"), ("ID", "FLOAT"), ("AO", "FLOAT"), ("AO Raw", "FLOAT"), ("Spec Mask", "FLOAT"),
        ("Spec Thresh", "FLOAT"), ("Metal Mask", "FLOAT"), ("Face Region", "FLOAT"), ("Ramp Width", "FLOAT"),
        ("Normal", "VECTOR"), ("View", "VECTOR"), ("Emission", "RGBA"), ("Emission Alpha", "FLOAT"),
        ("AO Lit", "FLOAT"), ("AO Dark", "FLOAT"), ("LightMap G", "FLOAT")]
LIGHT =[("Dir", "VECTOR"), ("Tint", "RGBA"), ("Dim", "FLOAT"), ("Tone", "FLOAT"), ("Brightness", "FLOAT"),
         ("Shadow", "FLOAT"), ("Shadow Weight", "FLOAT"), ("Env Intensity", "FLOAT")]
SHADE = [("Toon", "RGBA"), ("Shadow Color", "RGBA"), ("In Shadow", "FLOAT")]
EXP_LAYERS = ("Exp", "Exp Add")
EXPR = [("Exp Atlas Rows", "FLOAT", 8.0), ("Exp Shadow Threshold", "FLOAT", 0.0),
        ("Exp Shadow Softness", "FLOAT", 0.5), ("Exp Shadow Strength", "FLOAT", 0.5)]
for _l in EXP_LAYERS:
    EXPR += [("%s Mirror" % _l, "FLOAT", 1.0), ("%s Left Flip" % _l, "FLOAT", 0.0), ("%s Right Flip" % _l, "FLOAT", 0.0),
             ("%s Left Offset X" % _l, "FLOAT", -0.142), ("%s Left Offset Y" % _l, "FLOAT", -0.02),
             ("%s Right Offset X" % _l, "FLOAT", -0.142), ("%s Right Offset Y" % _l, "FLOAT", -0.02),
             ("%s Left Scale" % _l, "VECTOR", (4.0, 4.0, 0.0)), ("%s Right Scale" % _l, "VECTOR", (4.0, 4.0, 0.0)),
             ("%s Left Angle" % _l, "FLOAT", 0.0), ("%s Right Angle" % _l, "FLOAT", 0.0),
             ("%s Left Speed" % _l, "FLOAT", 0.0), ("%s Right Speed" % _l, "FLOAT", 0.0)]


def start(name):
    g = fresh_group(name)
    g.use_fake_user = False
    b = B(g, 0, 0)
    b.rowh = 230
    b.colw = 260
    CUR[0] = b
    gi = g.nodes.new("NodeGroupInput")
    go = g.nodes.new("NodeGroupOutput")
    set_loc(gi, -400, 0)
    return g, gi, go, b


def finish_tree(g, go, b):
    b.end_frame()
    gone = {n.as_pointer() for n in g.nodes if n.bl_idname == "NodeSeparateBundle"}
    for sec in b.sections:
        sec["nodes"] = [n for n in sec["nodes"] if n.as_pointer() not in gone]
    split_unbundles(g)
    auto_bundle(g, b)
    organize(g, b, go)
    for s in go.inputs:
        s.hide = not s.is_linked and s.name == ""


STAGE_MIN = 60
STAGE_ZONE = 100
STAGE_TINY = 6
STAGE_IO = ("NodeGroupInput", "NodeGroupOutput", "NodeFrame", "NodeReroute")
STAGE_ZONES = ("NodeClosureInput", "GeometryNodeRepeatInput")
STAGE_VALUES = {"VALUE": F, "RGBA": C, "VECTOR": V, "INT": I, "BOOLEAN": BO}
STAGE_OTHER = {"CLOSURE": CL, "BUNDLE": BU, "SHADER": S}
STAGE_TITLES = {"Laser ramp at u": "Laser ramp", "Intensity and rock detail": "Rock detail", "Intensity and rock det": "Rock detail",
                "Sum of the layers": "Layer sum", "Wobble Smooth": "Wobble", "Monster_Abyss /": "Space", "Albedo A": "Area blend", "Abyss Lit": "Lit blend", "Blend onto the lit and": "Blend",
                "Blend into the lit and": "Blend", "Blend on lit and shadow": "Blend", "F": "Fresnel",
                "Monster_Devourer object": "Space", "Star layer 2 and flow mask": "Star layer 2", "Colour glitter on A": "Glitter",
                "Monster_Devourer_Simple": "Space", "Lerp": "Blend", "base": "Ice base", "Character_SRP_Frozen inputs": "Inputs",
                "Underlayer U": "Underlayer", "Trace both layers through": "Trace", "View ray from the surface": "View ray",
                "Camera-facing strip axes at": "Strip axes", "Character Blends All": "Material blends",
                "Effect Blend EB": "Effect blend", "Monster Granite inputs": "Inputs", "Noise n": "Noise",
                "Direction mask dm": "Direction mask", "Bottom colour lerp": "Bottom colour", "Pattern / detail / normal /": "Map UVs",
                "Mag force outline lerp": "Mag force", "Monster_OutlineEmission": "Outline emission",
                "Status effect outline": "Status effect", "Gradient ramp outline": "Gradient ramp", "RainCoat_Xilone UVs": "Map UVs",
                "Crack mask m": "Crack mask", "Spec": "Specular", "Fresnel bands on N.V": "Fresnel bands", "Out": "Output",
                "Refraction r": "Refraction", "ENABLE_HAND_EFFECT_ON UVs": "Map UVs", "Soft edge a *= 1": "Soft edge",
                "UVmove_2Mask_New /": "Map UVs", "MHY blend modes": "Blend modes", "Add up and output": "Output",
                "Monster_Eldritch_Tentacle": "Glow masks", "Glow DT.r * G": "Glow and rim", "Post tint on both G-buffer": "Tint",
                "Fresnal_New": "Map UVs", "Pattern f": "Pattern", "Dissolve_4Texs_VertexAni_New": "Map UVs", "col": "Base colour",
                "WeaponsSKK": "Base", "Fresnel fr": "Fresnel", "Lit effect closure on C0": "Blend", "Cg_Asmoday_HandEffect": "Map UVs",
                "Star colour sc": "Star colour", "Mask mk": "Mask", "VertexAni_4Tex": "Map UVs",
                "Death status on an emissive": "Death status", "Character_Base_SkirkTrans": "Light and specular",
                "Monster_Regisvine_Fire noise": "Noise", "Mask m0": "Mask", "WeaponsDissolve": "Dissolve",
                "WeaponsDissolve scan": "Scan", "Monster_WaterAnimal1 space": "Space", "NbrSpecular GGX": "GGX", "NbrBase": "Base",
                "Nbr": "Blend", "Monster_Effigy_Ice1": "Map UVs", "Bump Nw": "Bump normal", "Fragment": "Reflection",
                "Death Mode 0 AvatarDeath": "Mode 0 Avatar", "Death Mode 1 Monster Die": "Mode 1 Monster",
                "Death Mode 2 Dither": "Mode 2 Dither", "Death Mode 3 SRP status": "Mode 3 Status",
                "Lit effect closure chain": "Lit effects", "Shadow multipliers from the": "Shadow tint", "V2 UVs": "Base UV"}


def real_name(g):
    return _SWAP.get(g.as_pointer(), g.name)


def stage_sections(g, b):
    gone = {n.as_pointer() for n in g.nodes if n.bl_idname == "NodeSeparateBundle"}
    for sec in b.sections:
        sec["nodes"] = [n for n in sec["nodes"] if n.as_pointer() not in gone]
    split_unbundles(g)
    where, frames = {}, {}
    for i, sec in enumerate(b.sections):
        if sec["frame"] is not None:
            frames[sec["frame"].name] = i
        for n in sec["nodes"]:
            where[n.name] = i
    for n in g.nodes:
        if n.bl_idname in STAGE_IO or n.name in where:
            continue
        f = _frame_of(n)
        if f is not None and f.name in frames:
            where[n.name] = frames[f.name]
        else:
            to = [l.to_node.name for o in n.outputs for l in o.links]
            where[n.name] = next((where[x] for x in to if x in where), 0)
    titles = {i: (sec["frame"].label if sec["frame"] is not None else "") for i, sec in enumerate(b.sections)}
    return where, titles


def stage_chunks(g, where):
    nodes = [n.name for n in g.nodes if n.bl_idname not in STAGE_IO]
    known = set(nodes)
    succ, pred = {n: set() for n in nodes}, {n: set() for n in nodes}
    for l in g.links:
        a, c = l.from_node.name, l.to_node.name
        if a in known and c in known:
            succ[a].add(c)
            pred[c].add(a)
    unit = {n: n for n in nodes}

    def root(n):
        while unit[n] != n:
            n = unit[n]
        return n
    for n in g.nodes:
        if n.bl_idname not in STAGE_ZONES:
            continue
        out = n.paired_output.name
        body, todo = {n.name, out}, list(succ[n.name])
        while todo:
            k = todo.pop()
            if k not in body:
                body.add(k)
                todo += succ[k]
        if len(body) > STAGE_ZONE and len({where[k] for k in body}) > 1:
            return None
        for k in body:
            where[k] = where[out]
            unit[root(k)] = root(out)
    members = {}
    for n in nodes:
        members.setdefault(root(n), []).append(n)
    up = {u: {root(p) for n in ms for p in pred[n]} - {u} for u, ms in members.items()}
    sec = {u: where[u] for u in members}
    done, chunks, left = set(), [], set(members)
    while left:
        best = None
        for s in sorted({sec[u] for u in left}):
            mine = [u for u in members if u in left and sec[u] == s]
            take, grew = set(), True
            while grew:
                more = [u for u in mine if u not in take and up[u] <= done | take]
                take.update(more)
                grew = bool(more)
            if take and (best is None or (len(take) == len(mine), len(take) / len(mine)) > best[0]):
                best = ((len(take) == len(mine), len(take) / len(mine)), s, take)
        if best is None:
            return None
        chunks.append((best[1], best[2]))
        done |= best[2]
        left -= best[2]
    size = lambda c: sum(len(members[u]) for u in c[1])
    again = True
    while again and len(chunks) > 1:
        again = False
        for i, c in enumerate(chunks):
            if size(c) >= STAGE_TINY:
                continue
            after = [j for j in range(i + 1, len(chunks)) if any(up[u] & c[1] for u in chunks[j][1])]
            before = [j for j in range(i) if any(up[u] & chunks[j][1] for u in c[1])]
            same = [j for j in after[:1] + before[-1:] if chunks[j][0] == c[0]]
            j = same[0] if same else after[0] if after else before[-1] if before else None
            if j is None:
                continue
            chunks[j] = (chunks[j][0], chunks[j][1] | c[1])
            del chunks[i]
            again = True
            break
    return [(s, [n for u in us for n in members[u]]) for s, us in chunks]


def stage_copy(g, name):
    BUILT_NOW.append(name)
    old = bpy.data.node_groups.get(name)
    if old is not None:
        old.name = name[:50] + " (old)"
        RETIRED.append(old)
    t = g.copy()
    t.interface.clear()
    t.name = name
    return t


def drop_unused(groups):
    left = [g for g in dict.fromkeys(groups)]
    while left:
        users = bpy.data.user_map(subset=left)
        dead = [g for g in left if not any(not isinstance(u, bpy.types.NodeTree) or any(getattr(n, "node_tree", None) == g for n in u.nodes)
                                           for u in users[g])]
        if not dead:
            break
        left = [g for g in left if g not in dead]
        bpy.data.batch_remove(dead)


def stage_names(name, titles, chunks):
    out, used = [], {"Values"}
    for s, ns in chunks:
        nm = STAGE_TITLES.get(titles.get(s, ""), titles.get(s, "")) or "Inputs"
        k, one_ = 2, nm
        while one_ in used:
            one_, k = "%s %d" % (nm, k), k + 1
        used.add(one_)
        out.append(one_)
    last = name.split()[-1].lower()
    short = [x.split(" ", 1)[1] if " " in x and x.split()[0].lower() == last else x for x in out]
    return out, ["%s %s" % (name, s if short.count(s) == 1 and s != "Values" else x) for x, s in zip(out, short)]


def clean_name(s, label):
    return re.sub(r"[^A-Za-z0-9 ]+", " ", label or s or "v").strip()[:22].strip() or "v"


def stage_values(name, items):
    cur = CUR[0]
    g, gi, go, b = start(name + " Values")
    for n, typ, d in items:
        sock(g, n, IN, STAGE_VALUES[typ], d)
    sock(g, "Params", OUT, BU)
    b.new_frame("Params", rows=1, color=(0.25, 0.2, 0.15), colw=300)
    link(g, b.bundle([(n, {"VALUE": "FLOAT"}.get(typ, typ), gi.outputs[n]) for n, typ, d in items], "Params"), "Params", go)
    finish(g, go, b)
    CUR[0] = cur
    return name + " Values"


def split_stages(g, go, b):
    b.end_frame()
    if sum(n.bl_idname not in STAGE_IO for n in g.nodes) < STAGE_MIN or real_name(g).endswith(" Values"):
        return False
    where, titles = stage_sections(g, b)
    chunks = stage_chunks(g, where)
    if not chunks or len(chunks) < 2:
        return False
    name = real_name(g)
    labels, names = stage_names(name, titles, chunks)
    home = {n: i for i, (s, ns) in enumerate(chunks) for n in ns}
    face = {i.identifier: i for i in g.interface.items_tree if getattr(i, "in_out", "") == "INPUT"}
    recs = []
    for l in g.links:
        a, c = l.from_node, l.to_node
        ca = home.get(a.name, "game" if a.bl_idname == "NodeGroupInput" else None)
        cc = home.get(c.name, "out" if c == go else None)
        if ca is None or cc is None or ca == cc:
            continue
        oi = next(i for i, s in enumerate(a.outputs) if s == l.from_socket)
        ti = next(i for i, s in enumerate(c.inputs) if s == l.to_socket)
        key = ("game", l.from_socket.identifier) if ca == "game" else (a.name, oi)
        recs.append({"key": key, "a": ca, "c": cc, "type": l.from_socket.type, "name": l.from_socket.name, "label": a.label,
                     "to": (c.name, ti), "sock": l.to_socket.name})
    params, outs = [], [{} for _ in chunks]
    for r in recs:
        if r["a"] == "game":
            if r["type"] in STAGE_VALUES and r["c"] != "out" and r["key"][1] not in params:
                params.append(r["key"][1])
        else:
            o = outs[r["a"]].setdefault(r["key"], {"type": r["type"], "stages": False, "out": None, "name": clean_name(r["name"], r["label"])})
            if r["c"] == "out":
                o["out"] = r["sock"]
            else:
                o["stages"] = True
    params.sort(key=[i for i in face].index)
    pname = {}
    for k in params:
        nm0 = nm = re.sub(r"[./]+", " ", face[k].name).strip()
        j = 2
        while nm in pname.values():
            nm, j = "%s %d" % (nm0, j), j + 1
        pname[k] = nm
    plan = []
    for i, os_ in enumerate(outs):
        packed = [k for k, o in os_.items() if o["stages"] and o["type"] in STAGE_VALUES]
        packed = packed if len(packed) > 1 else []
        used, socks, fields = {labels[i]} if packed else set(), {}, {}
        for k, o in os_.items():
            if k in packed:
                nm, j = o["name"], 2
                while nm in fields.values():
                    nm, j = "%s %d" % (o["name"], j), j + 1
                fields[k] = nm
            if k not in packed or o["out"]:
                nm0 = nm = o["out"] or o["name"]
                j = 2
                while nm in used:
                    nm, j = "%s %d" % (nm0, j), j + 1
                used.add(nm)
                socks[k] = nm
        plan.append({"fields": fields, "socks": socks})
    trees, wires = [], []
    for i, (s, ns) in enumerate(chunks):
        t = stage_copy(g, names[i])
        keep = set(ns)
        for n in list(t.nodes):
            if n.bl_idname in STAGE_IO and n.bl_idname != "NodeFrame" or n.bl_idname != "NodeFrame" and n.name not in keep:
                t.nodes.remove(n)
        gi2, go2 = t.nodes.new("NodeGroupInput"), t.nodes.new("NodeGroupOutput")
        for f in [n for n in t.nodes if n.bl_idname == "NodeFrame"]:
            f.label = STAGE_TITLES.get(f.label, f.label)
        secs = {}
        for n in t.nodes:
            if n.bl_idname not in STAGE_IO:
                f = _frame_of(n)
                secs.setdefault(f.name if f is not None else "", {"frame": f, "nodes": []})["nodes"].append(n)
        need, order = {}, []
        for r in recs:
            if r["c"] != i:
                continue
            if r["a"] == "game":
                kind = ("params",) if r["type"] in STAGE_VALUES else ("game", r["key"][1])
                field = pname.get(r["key"][1])
            elif r["key"] in plan[r["a"]]["fields"]:
                kind, field = ("pack", r["a"]), plan[r["a"]]["fields"][r["key"]]
            else:
                kind, field = ("one", r["a"], r["key"]), None
            if kind not in need:
                need[kind] = []
                order.append(kind)
            need[kind].append((field, r))
        order.sort(key=lambda k: ("game", "params", "pack", "one").index(k[0]))
        used = set()
        for kind in order:
            r = need[kind][0][1]
            nm0 = {"params": "Params", "game": r["name"]}.get(kind[0]) or (labels[kind[1]] if kind[0] == "pack" else plan[kind[1]]["socks"][kind[2]])
            nm, j = nm0, 2
            while nm in used:
                nm, j = "%s %d" % (nm0, j), j + 1
            used.add(nm)
            typ = BU if kind[0] in ("params", "pack") else {**STAGE_VALUES, **STAGE_OTHER}[r["type"]]
            sock(t, nm, IN, typ)
            wires.append((kind, i, nm))
            src = gi2.outputs[nm]
            if kind[0] in ("params", "pack"):
                groups = {}
                for field, r in need[kind]:
                    f = _frame_of(t.nodes[r["to"][0]])
                    groups.setdefault(f.name if f is not None else "", []).append((field, r))
                for fn, items in groups.items():
                    sb = t.nodes.new("NodeSeparateBundle")
                    sb.label = nm[:MAX_LABEL]
                    sb.parent = secs[fn]["frame"]
                    secs[fn]["nodes"].insert(0, sb)
                    have = set()
                    for field, r in items:
                        if field not in have:
                            have.add(field)
                            sb.bundle_items.new({"VALUE": "FLOAT"}.get(r["type"], r["type"]), field)
                    t.links.new(src, sb.inputs[0])
                    for field, r in items:
                        t.links.new(sb.outputs[field], t.nodes[r["to"][0]].inputs[r["to"][1]])
            else:
                for field, r in need[kind]:
                    t.links.new(src, t.nodes[r["to"][0]].inputs[r["to"][1]])
        if plan[i]["fields"]:
            sock(t, labels[i], OUT, BU)
            cb = t.nodes.new("NodeCombineBundle")
            cb.label = labels[i][:MAX_LABEL]
            last = list(secs.values())[-1]
            cb.parent = last["frame"]
            last["nodes"].append(cb)
            for k, nm in plan[i]["fields"].items():
                typ = outs[i][k]["type"]
                cb.bundle_items.new({"VALUE": "FLOAT"}.get(typ, typ), nm)
            for k, nm in plan[i]["fields"].items():
                t.links.new(t.nodes[k[0]].outputs[k[1]], cb.inputs[nm])
            t.links.new(cb.outputs[0], go2.inputs[labels[i]])
        for k, nm in plan[i]["socks"].items():
            sock(t, nm, OUT, {**STAGE_VALUES, **STAGE_OTHER}[outs[i][k]["type"]])
            t.links.new(t.nodes[k[0]].outputs[k[1]], go2.inputs[nm])
        sb_ = B(t, 0, 0)
        sb_.sections = list(secs.values())
        organize(t, sb_, go2)
        for s_ in go2.inputs:
            s_.hide = not s_.is_linked and s_.name == ""
        trees.append(commit_group(t))
    for n in list(g.nodes):
        if n.name in home or n.bl_idname == "NodeFrame":
            g.nodes.remove(n)
    b.sections, b.cur, b.frame, b.open, b.i, b.next_x = [], None, None, False, 0, 0
    gin = next(n for n in g.nodes if n.bl_idname == "NodeGroupInput")
    gout = {s.identifier: s for s in gin.outputs}
    pv = None
    if params:
        vname = stage_values(name, [(pname[k], gout[k].type, tuple(face[k].default_value) if hasattr(face[k].default_value, "__len__")
                                    else face[k].default_value) for k in params])
        b.new_frame("Game values", rows=1, color=(0.25, 0.2, 0.15), colw=320)
        vn = b.group(vname, "Params")
        for k in params:
            g.links.new(gout[k], vn.inputs[pname[k]])
        pv = vn.outputs["Params"]
    b.new_frame("Stages", rows=2, color=(0.15, 0.2, 0.25), colw=320)
    calls = [b.group(t.name, labels[i][:MAX_LABEL]) for i, t in enumerate(trees)]
    for kind, i, nm in wires:
        src = pv if kind[0] == "params" else gout[kind[1]] if kind[0] == "game" else calls[kind[1]].outputs[labels[kind[1]] if kind[0] == "pack"
                                                                                                             else plan[kind[1]]["socks"][kind[2]]]
        g.links.new(src, calls[i].inputs[nm])
    for r in recs:
        if r["c"] == "out" and r["a"] != "game":
            g.links.new(calls[r["a"]].outputs[plan[r["a"]]["socks"][r["key"]]], go.inputs[r["to"][1]])
    if any(l.from_node.bl_idname == "NodeGroupInput" and l.to_node.type != "GROUP" and l.from_socket.type in ("VALUE", "RGBA", "VECTOR")
           for l in g.links):
        value_barrier(g, b, groups=False)
    return True


OUTLINE_PANELS = (("Outline", (), (), ()),
                  ("Textures", (), (), ("Main Tex", "Main Alpha", "LightMap Alpha", "Face Map", "Normal")),
                  ("Colours (ID 1-5)", (), (), tuple("%s %d" % (p, k) for p in ("Outline Color", "Color", "Outline Intensity", "Use Material")
                                                     for k in range(1, 6))),
                  ("Death (status effect)", (), (), ("Death ",)),
                  ("Mag force", (), (), ("Mag ", "Direction Mask", "Local Dir Mask")),
                  ("Outline mask", (), (), ("Outline Mask",)), ("Your colour", (), (), ("Your ", "Custom ")))
PANEL_PARTS = {
    "GI Hair Flame": (("Colour", (), (), ()), ("Motion", (), (), ("Vert", "Noise Power", "Lerp ")),
                      ("Death (status effect)", (), (), ("Death ",))),
    "GI VAT Flame": (("Colour", (), (), ()), ("Animation", (), (), ("VAT ",)), ("Masks", (), (), ("Mask ",)),
                     ("Death (status effect)", (), (), ("Death ",))),
    "GI Nightsoul Outline": (("Nightsoul colour", (), (), ()), ("Width", (), (), ("Nightsoul Width",)),
                             ("Wobble", (), (), ("Nightsoul Wobble",))),
    "GI Outline": OUTLINE_PANELS, "GI Outline Color": OUTLINE_PANELS}


def fold_panels(g):
    name = real_name(g)
    layers, spec = fx_group_layers().get(name), PANEL_PARTS.get(name.split(" + ")[0])
    if not (layers or spec) or any(i.item_type == "PANEL" for i in g.interface.items_tree):
        return
    ids = {i.name: i.identifier for i in g.interface.items_tree if i.in_out == "INPUT" and i.socket_type not in (CL, BU, S)
           and i.name not in ("Blend Mode", "Cull Front")}
    if len(ids) < 9:
        return
    panels = {}
    for label, needs, toggles, vals in layers or parts(tuple(ids), spec):
        for n in list(toggles) + list(vals):
            ident = ids.pop(n, None)
            if ident is None:
                continue
            if label not in panels:
                panels[label] = g.interface.new_panel(label, default_closed=True)
            it = next(i for i in g.interface.items_tree if i.item_type == "SOCKET" and i.identifier == ident)
            g.interface.move_to_parent(it, panels[label], len(panels[label].interface_items))


def finish(g, go, b, barrier=True):
    if barrier and not any(n.label == "dynamic zero" for n in g.nodes) and not split_stages(g, go, b):
        value_barrier(g, b)
    finish_tree(g, go, b)
    fold_panels(g)
    commit_group(g)


def link(g, a, sockname, go):
    CUR[0].link(a, go.inputs[sockname])


def ramp_eval(b, clos, u, v, label):
    return b.evaluate(clos, [("UV", "VECTOR", b.xyz(u, v, 0.0))], [("Color", "RGBA"), ("Alpha", "FLOAT")], label)["Color"]


def light_attr(b, name, default):
    a = b.attr(name, "LIGHT")
    return b.mixf(a.outputs["Alpha"], default, a.outputs["Factor"], "%s (default %g)" % (name, default))


def light_group():
    g, gi, go, b = start("GI Light")
    sock(g, "Normal", IN, V)
    sock(g, "Geo Normal", IN, V)
    sock(g, "Hair Shadow", IN, F, 1.0)
    sock(g, "Self Shadow", IN, BO, True)
    sock(g, "Light", OUT, BU)
    b.new_frame("Per light (5.3 Light Evaluation + Light Info): direction, colour, power", rows=6,
                color=(0.2, 0.22, 0.12))
    geo = b.new("ShaderNodeNewGeometry")
    ev = b.new("ShaderNodeLightEvaluation", mode="DIFFUSE")
    b.put(ev.inputs["Position"], geo.outputs["Position"])
    b.put(ev.inputs["Normal"], gi.outputs["Normal"])
    inf = b.new("ShaderNodeLightInfo")
    power = b.m("MULTIPLY", inf.outputs["Power"], 3.14159265, label="power (sun strength 1 = 1)")
    b.new_frame("Game globals from light props: _ES_CharacterMainLightColor ratio, colour tone, brightness, "
                "dim = min(1, 2 _LightColor0.w)", rows=7, color=(0.25, 0.2, 0.15))
    ratio = light_attr(b, "gi_main_light_ratio", 0.3)
    tint = b.mixc(ratio, WHITE, inf.outputs["Color"], "lerp(1, light colour, ratio)")
    dim = b.m("MINIMUM", b.m("MULTIPLY", power, 2.0), 1.0, label="dim")
    tone = light_attr(b, "gi_color_tone", 0.681)
    bright = light_attr(b, "gi_brightness", 1.0)
    weight = light_attr(b, "gi_shadow_weight", 0.612)
    env = light_attr(b, "gi_env_intensity", 0.4)
    b.new_frame("Scene shadow (deferred: lerp(0.2, 1, shadow map)); one Shadow Raycast from 0.01 off the surface and "
                "0.06 towards the light (no triangle steps), 0.25 and up = lit, faded out where N.L < .35 (the ramp "
                "already darkens there); the sun itself does not self-shadow characters (blocker set by setup_light)",
                rows=8, color=(0.15, 0.2, 0.25))
    d = ev.outputs["Direction"]
    p = b.v("MULTIPLY_ADD", gi.outputs["Geo Normal"], (0.01, 0.01, 0.01), geo.outputs["Position"], label="normal bias")
    p = b.v("MULTIPLY_ADD", d, (0.06, 0.06, 0.06), p, label="start to light")
    sr = b.new("ShaderNodeShadowRaycast")
    b.put(sr.inputs["Position"], p)
    raw = b.sat(b.m("MULTIPLY", b.sep(sr.outputs["Color"])[0], 4.0, label="lit at .25"))
    ndl = b.v("DOT_PRODUCT", gi.outputs["Normal"], d, label="N.L")
    fade = b.smooth01(b.m("DIVIDE", b.m("SUBTRACT", ndl, 0.05), 0.3, label="terminator"))
    raw = b.mixf(fade, 1.0, raw, "no cast at edge")
    on = light_attr(b, "gi_shadow_enable", 1.0)
    raw = b.mixf(on, 1.0, raw, "shadows on")
    raw = b.switch("FLOAT", gi.outputs["Self Shadow"], 1.0, raw, "Self Shadow")
    floor = light_attr(b, "gi_shadow_floor", 0.2)
    sh = b.mixf(raw, floor, 1.0, "lerp(floor, 1, shadow)")
    cloud = light_attr(b, "gi_cloud_shadow", 1.0)
    sh = b.m("MULTIPLY", sh, cloud, label="x cloud layer shadow (game _cloudLayerShadow)")
    sh = b.m("MULTIPLY", sh, gi.outputs["Hair Shadow"], label="x hair shadow (new models, eye region)")
    b.new_frame("Light bundle", rows=1)
    link(g, b.bundle([("Dir", "VECTOR", d), ("Tint", "RGBA", tint), ("Dim", "FLOAT", dim), ("Tone", "FLOAT", tone),
                      ("Brightness", "FLOAT", bright), ("Shadow", "FLOAT", sh), ("Shadow Weight", "FLOAT", weight),
                      ("Env Intensity", "FLOAT", env)]), "Light", go)
    finish(g, go, b)


def sun_dir_group():
    g, gi, go, b = start("GI Sun Dir")
    sock(g, "Dir", OUT, V)
    b.new_frame("Main Light Direction", rows=5, color=(0.2, 0.22, 0.12))
    sc_dir = b.attr("gi_sun_dir", label="GI_Light (scene prop)").outputs["Vector"]
    oa = b.attr("gi_light_dir", "OBJECT", "own light")
    g.links.new(b.v("NORMALIZE", b.mixv(oa.outputs["Alpha"], sc_dir, oa.outputs["Vector"])), go.inputs["Dir"])
    finish(g, go, b)


def material_id(b, a, P):
    ids = 1.0
    for idn, lo, hi in ((2, 0.8, 9.0), (3, 0.4, 0.6), (4, 0.2, 0.4), (5, 0.6, 0.8)):
        inside = b.m("MULTIPLY", b.m("GREATER_THAN", a, lo - 1e-4), b.m("LESS_THAN", a, hi))
        ids = b.mixf(b.m("MULTIPLY", inside, P["Use Material %d" % idn]), ids, float(idn), "ID %d" % idn)
    return ids


def surface_group():
    g, gi, go, b = start("GI Surface")
    sock(g, "Main Tex", IN, C, (0.8, 0.8, 0.8))
    sock(g, "Main Alpha", IN, F, 0.0)
    sock(g, "LightMap Color", IN, C, (0.0, 0.5, 0.0))
    sock(g, "LightMap Alpha", IN, F, 0.0)
    sock(g, "LightMap Smooth", IN, C, (0.0, 0.5, 0.0))
    sock(g, "Vertex Color", IN, C, (1.0, 0.5, 0.0))
    sock(g, "Normal", IN, V)
    sock(g, "Hair AO", IN, F, 0.5)
    sock(g, "Hair Select", IN, F, 0.0)
    sock(g, "Params", IN, BU)
    sock(g, "Material Mask IDs", IN, BO, False)
    sock(g, "Mask Weights", IN, BU)
    sock(g, "AO Offset", IN, F, 0.0)
    sock(g, "Surface", OUT, BU)
    sock(g, "ID Params", OUT, BU)
    G = gi.outputs
    b.new_frame("Params", rows=1)
    P = b.unbundle(G["Params"], PARAMS)
    MW = b.unbundle(G["Mask Weights"], MASKW, "Mask Weights")
    b.new_frame("Material ID from lightmap alpha (>=.8 -> 2, .6-.8 -> 5, .4-.6 -> 3, .2-.4 -> 4)", rows=7,
                color=(0.25, 0.2, 0.15))
    ids = material_id(b, G["LightMap Alpha"], P)
    index = b.m("SUBTRACT", ids, 1.0, label="index 0..4")
    b.new_frame("AO (lightmap G, or hair map R on HAIR_MAP pixels) and ramp width (game remap)", rows=8,
                color=(0.2, 0.2, 0.15))
    lr, lg0, lb = b.sep(G["LightMap Color"], "LightMap R spec/metal B spec thresh (linear, like the game)")
    lg = b.sep(G["LightMap Smooth"], "LightMap G ao (cubic copy: no scalloped toon edges)")[1]
    vr, vg, vb = b.sep(G["Vertex Color"], "Vertex colour R ao G ramp width")
    src = b.mixf(G["Hair Select"], lg, G["Hair AO"], "AO source")
    ao = b.mixf(P["Use LightMap AO"], P["AO Off Value"], src, "AO off value (Granite 0)")
    ao = b.sat(b.m("ADD", ao, G["AO Offset"], label="+ AO offset (shell fur shadow dither)"))
    x = b.m("SUBTRACT", ao, 0.5)
    rem = b.m("MULTIPLY_ADD", b.m("MULTIPLY", x, b.m("ABSOLUTE", x)), 2.0, 0.5, label="0.5 + 2x|x|")
    ao = b.mixf(P["AO Remap"], ao, rem, "AO Remap (off: raw AO, Eldritch)")
    ao = b.mixf(P["Use Vertex Color AO"], ao, b.m("MULTIPLY", ao, vr))
    ao_raw = ao

    b.new_frame("AO clamps (game: > .95 lit, < .05 dark)", rows=4, color=(0.2, 0.2, 0.15))
    lit_c = b.m("GREATER_THAN", ao_raw, 0.95)
    dark_c = b.m("LESS_THAN", ao_raw, 0.05)
    warped = b.m("MULTIPLY_ADD", b.m("SUBTRACT", ao, 0.5), P["AO Shadow Warp Scale"], 0.5)
    ao = b.mixf(G["Hair Select"], ao, warped, "AO shadow warp (hair map)")
    width = b.mixf(P["Use Vertex Ramp Width"], P["Shadow Ramp Width"],
                   b.m("MULTIPLY", P["Shadow Ramp Width"], b.m("MAXIMUM", b.m("MULTIPLY", vg, 2.0), 0.01)))
    metal = b.m("GREATER_THAN", lr, 0.9, label="metal where R > 0.9")
    face = b.m("GREATER_THAN", lr, 0.5, label="face map region R > 0.5")
    picked = []
    b.new_frame("ID Values: lightmap ID, or material-mask soft weights lerp(lerp(lerp(lerp(v1, v2, m2), v3, m3), v4, "
                "m4), v5, m5) (Material Mask IDs)", rows=6, color=(0.15, 0.2, 0.25), colw=260)
    for n, t in IDP:
        vals = [P["%s %d" % (n, k)] for k in range(1, 6)]
        chain = vals[0]
        for k in range(2, 6):
            chain = (b.mixc if t == "RGBA" else b.mixf)(MW["Mask %d" % k], chain, vals[k - 1])
        picked.append((n, t, b.switch(t, G["Material Mask IDs"], b.index_switch(t, index, vals, n), chain, n)))
    IP = {n: s for n, t, s in picked}
    b.new_frame("Albedo: blush (alpha use 3), x _Color(ID); emission (alpha use 2)", rows=8, color=(0.2, 0.2, 0.2))
    use = P["Main Tex Alpha Use"]
    blush = b.mixc(b.m("MULTIPLY", b.m("MULTIPLY", P["Face Blush Strength"], G["Main Alpha"]),
                       b.m("COMPARE", use, 3.0, 0.1)), G["Main Tex"], P["Face Blush Color"], "face blush")
    albedo = b.v("MULTIPLY", blush, IP["Color"], label="albedo * _Color(ID)")
    ea = b.m("MULTIPLY", b.m("MULTIPLY", b.m("COMPARE", use, 2.0, 0.1), b.m("GREATER_THAN", G["Main Alpha"], 0.01)),
             G["Main Alpha"], label="emission alpha")
    em = b.v("MULTIPLY", b.v("SCALE", b.v("MULTIPLY", albedo, P["Emission Color"]), scale=P["Emission Scaler"]),
             b.v("SCALE", IP["Emission Color"], scale=IP["Emission Scaler"]), label="emission colour")
    geo = b.new("ShaderNodeNewGeometry")
    view = b.v("SCALE", geo.outputs["Incoming"], scale=1.0)
    b.new_frame("Bundles", rows=2)
    surf = b.bundle([("Albedo", "RGBA", albedo), ("Alpha", "FLOAT", G["Main Alpha"]), ("ID", "FLOAT", ids),
                     ("AO", "FLOAT", ao), ("AO Raw", "FLOAT", ao_raw), ("Spec Mask", "FLOAT", lr), ("Spec Thresh", "FLOAT", lb),
                     ("Metal Mask", "FLOAT", metal), ("Face Region", "FLOAT", face), ("Ramp Width", "FLOAT", width),
                     ("Normal", "VECTOR", G["Normal"]), ("View", "VECTOR", view), ("Emission", "RGBA", em),
                     ("Emission Alpha", "FLOAT", ea), ("AO Lit", "FLOAT", lit_c), ("AO Dark", "FLOAT", dark_c),
                     ("LightMap G", "FLOAT", lg0)], "Surface")
    b.link(surf, go.inputs["Surface"])
    b.link(b.bundle(picked, "ID Params"), go.inputs["ID Params"])
    finish(g, go, b)


def ndl(b, SU, LI):
    return b.v("DOT_PRODUCT", SU["Normal"], LI["Dir"], label="N.L")


def ndh(b, SU, LI):
    h = b.v("NORMALIZE", b.v("ADD", LI["Dir"], SU["View"]), label="H")
    return b.v("DOT_PRODUCT", SU["Normal"], h, label="N.H")


def half_lambert_shadow(b, SU, LI, P):
    hl = b.m("MULTIPLY_ADD", ndl(b, SU, LI), 0.4975, 0.5, label="half lambert")
    s = b.m("MULTIPLY", b.m("ADD", hl, SU["AO"]), 0.5)
    s = b.mixf(SU["AO Lit"], s, 1.0)
    s = b.mixf(SU["AO Dark"], s, 0.0, "(hl + ao) / 2, ao < .05 -> 0, > .95 -> 1 (before warp)")
    insh = b.m("LESS_THAN", s, P["Light Area"], label="in shadow")
    return s, insh


def flat_shadow(b, IP, LI):
    return b.mixc(LI["Tone"], IP["Cool Shadow"], IP["First Shadow"], "lerp(Cool, First, tone)")


def diffuse_group():
    g, gi, go, b = start("GI Diffuse")
    sock(g, "Surface", IN, BU)
    sock(g, "ID Params", IN, BU)
    sock(g, "Params", IN, BU)
    sock(g, "Light", IN, BU)
    sock(g, "Ramp", IN, CL)
    sock(g, "Use Ramp", IN, BO, True)
    sock(g, "Shade", OUT, BU)
    G = gi.outputs
    b.new_frame("Bundles", rows=4)
    SU = b.unbundle(G["Surface"], SURF)
    IP = b.unbundle(G["ID Params"], IDP)
    P = b.unbundle(G["Params"], PARAMS)
    LI = b.unbundle(G["Light"], LIGHT)
    b.new_frame("Shadow test and ramp U (lit U = 1)", rows=7, color=(0.2, 0.2, 0.15))
    s, insh = half_lambert_shadow(b, SU, LI, P)
    la = P["Light Area"]
    t = b.m("DIVIDE", b.m("DIVIDE", b.m("SUBTRACT", la, s), la), SU["Ramp Width"])
    u = b.mixf(insh, 1.0, b.m("SUBTRACT", 1.0, b.m("MINIMUM", t, 1.0)), "ramp U")
    b.new_frame("Ramp rows: warm 1-((ID-1)*.1+.05), cool 1-((ID-1)*.1+.55), lerp(cool, warm, tone)", rows=8,
                color=(0.15, 0.2, 0.25), colw=240)
    row = b.m("MULTIPLY", b.m("SUBTRACT", SU["ID"], 1.0), 0.1)
    vw = b.m("SUBTRACT", 0.95, row)
    vc = b.m("SUBTRACT", 0.45, row)
    cool_on = P["Use Cool Shadow"]
    ru = b.mixc(b.mixf(cool_on, 1.0, LI["Tone"]), ramp_eval(b, G["Ramp"], u, vc, "Ramp cool (U)"),
                ramp_eval(b, G["Ramp"], u, vw, "Ramp warm (U)"), "ramp(U)")
    r0 = b.mixc(b.mixf(cool_on, 1.0, LI["Tone"]), ramp_eval(b, G["Ramp"], 0.0, vc, "Ramp cool (0)"),
                ramp_eval(b, G["Ramp"], 0.0, vw, "Ramp warm (0)"), "ramp(0)")
    b.new_frame("Toon colour: shadow ramp(U) * albedo, lit albedo * brightness; soft shadow per ID", rows=8,
                color=(0.2, 0.2, 0.2))
    lit = b.v("SCALE", SU["Albedo"], scale=LI["Brightness"], label="lit")
    shaded = b.v("MULTIPLY", ru, SU["Albedo"])
    hard = b.mixc(insh, lit, shaded, "lit or ramp")
    rr, rg, rb = b.sep(ru)
    f = b.sat(b.m("MULTIPLY_ADD", b.m("MULTIPLY", b.m("MULTIPLY", rr, rg), rb), 2.0, -1.0))
    f = b.m("MINIMUM", b.m("DIVIDE", f, b.m("MAXIMUM", IP["Soft Range"], 0.001)), 1.0)
    soft = b.mixc(f, shaded, lit, "soft: lerp(ramp(U) albedo, lit, f)")
    ramp_toon = b.mixc(b.m("GREATER_THAN", IP["Soft On"], 0.0), hard, soft, "soft on")
    ramp_sc = b.v("MULTIPLY", r0, SU["Albedo"], label="shadow target ramp(0) * albedo")
    b.new_frame("No-ramp path: First / Cool Shadow Mult Color; _UseShadowTransition: t = (LightArea - s) / range, "
                "w = t >= 1 ? 1 : min((t + .01)^softness, 1), albedo * lerp(1, shadow, w)", rows=6, color=(0.25, 0.2, 0.15))
    fsc = flat_shadow(b, IP, LI)
    flat_sc = b.v("MULTIPLY", fsc, SU["Albedo"])
    tt = b.m("DIVIDE", b.m("SUBTRACT", la, s), b.m("MAXIMUM", IP["Transition Range"], 1e-5))
    ww = b.m("MINIMUM", b.m("POWER", b.m("MAXIMUM", b.m("ADD", tt, 0.01), 0.0), IP["Transition Softness"]), 1.0)
    ww = b.mixf(b.m("GREATER_THAN", tt, 0.9999), ww, 1.0, "t >= 1 -> 1")
    ww = b.mixf(P["Use Shadow Transition"], 1.0, ww, "_UseShadowTransition")
    flat_tr = b.v("MULTIPLY", b.mixc(ww, WHITE, fsc, "lerp(1, shadow, w)"), SU["Albedo"])
    flat_toon = b.mixc(insh, lit, flat_tr)
    toon = b.switch("RGBA", G["Use Ramp"], flat_toon, ramp_toon, "Use Ramp")
    sc = b.switch("RGBA", G["Use Ramp"], flat_sc, ramp_sc, "Use Ramp (shadow)")
    b.new_frame("Dim light: lerp(shadow target, toon, min(1, 2 power))", rows=3, color=(0.2, 0.22, 0.12))
    toon = b.mixc(LI["Dim"], sc, toon, "dim")
    link(g, b.bundle([("Toon", "RGBA", toon), ("Shadow Color", "RGBA", sc), ("In Shadow", "FLOAT", insh)]),
         "Shade", go)
    finish(g, go, b)


def face_group():
    g, gi, go, b = start("GI Face")
    sock(g, "Surface", IN, BU)
    sock(g, "ID Params", IN, BU)
    sock(g, "Params", IN, BU)
    sock(g, "Light", IN, BU)
    sock(g, "Face SDF", IN, CL)
    sock(g, "UV", IN, V)
    sock(g, "Head Forward", IN, V, (0.0, -1.0, 0.0))
    sock(g, "Head Right", IN, V, (1.0, 0.0, 0.0))
    sock(g, "New SDF", IN, BO, False)
    sock(g, "Flip", IN, F, 0.0)
    sock(g, "Shade", OUT, BU)
    G = gi.outputs
    b.new_frame("Bundles", rows=4)
    SU = b.unbundle(G["Surface"], SURF)
    IP = b.unbundle(G["ID Params"], IDP)
    P = b.unbundle(G["Params"], PARAMS)
    LI = b.unbundle(G["Light"], LIGHT)
    b.new_frame("theta = atan2(L.right, L.forward); thr = smoothstep(sat((|theta|/pi - max(0,o)) / "
                "(min(1,1+o) - max(0,o)))) clamped [1e-4, .9999]", rows=8, color=(0.2, 0.15, 0.12), colw=240)
    lr = b.v("DOT_PRODUCT", LI["Dir"], G["Head Right"])
    lf = b.v("DOT_PRODUCT", LI["Dir"], G["Head Forward"])
    th = b.m("ARCTAN2", lr, lf, label="theta")
    off = P["Face Map Rotate Offset"]
    lo = b.m("MAXIMUM", off, 0.0)
    hi = b.m("MINIMUM", b.m("ADD", off, 1.0), 1.0)
    r = b.m("DIVIDE", b.m("SUBTRACT", b.m("MULTIPLY", b.m("ABSOLUTE", th), 0.318309886), lo),
            b.m("MAXIMUM", b.m("SUBTRACT", hi, lo), 1e-4))
    thr = b.m("MINIMUM", b.m("MAXIMUM", b.smooth01(r), 1e-4), 0.9999, label="threshold")
    b.new_frame("U flipped on one light side (game: _FaceFlipFactor auto branch; Flip input swaps the side)",
                rows=5, color=(0.15, 0.2, 0.25), colw=240)
    u, v, _ = b.sepxyz(G["UV"])
    side = b.m("LESS_THAN", th, 0.0)
    side = b.m("ABSOLUTE", b.m("SUBTRACT", side, G["Flip"]), label="flip side")
    uv = b.xyz(b.mixf(side, u, b.m("SUBTRACT", 1.0, u)), v, 0.0)
    smp = b.evaluate(G["Face SDF"], [("UV", "VECTOR", uv)], [("Color", "RGBA"), ("Alpha", "FLOAT")],
                     "Face map / SDF (flipped U)")
    b.new_frame("Face map: s = smoothstep(lo, hi, map.a), lo = clamp(thr - soft), hi = min(thr + soft, .9999)",
                rows=8, color=(0.15, 0.2, 0.25), colw=240)
    soft = b.m("MAXIMUM", P["Face Map Softness"], 1e-6)
    flo = b.m("MINIMUM", b.m("MAXIMUM", b.m("SUBTRACT", thr, soft), 1e-4), 0.9989)
    fhi = b.m("MINIMUM", b.m("ADD", thr, soft), 0.9999)
    s_old = b.smooth01(b.m("DIVIDE", b.m("SUBTRACT", smp["Alpha"], flo), b.m("MAXIMUM", b.m("SUBTRACT", fhi, flo), 1e-5)))
    b.new_frame("New SDF (Mitya type): S = (R + A) / 2, thr = 0.5 - 0.5 cos + offset, logistic edge", rows=8,
                color=(0.15, 0.2, 0.25), colw=240)
    val = b.m("MULTIPLY", b.m("ADD", b.sep(smp["Color"], "R")[0], smp["Alpha"]), 0.5, label="S")
    cs = b.m("DIVIDE", lf, b.m("MAXIMUM", b.m("SQRT", b.m("ADD", b.m("MULTIPLY", lf, lf), b.m("MULTIPLY", lr, lr))), 1e-4))
    tn = b.m("ADD", b.m("MULTIPLY_ADD", cs, -0.5, 0.5), P["Face Shadow Offset"])
    tn = b.m("MINIMUM", b.m("MAXIMUM", tn, P["Face SDF Threshold Min"]),
             b.m("MAXIMUM", P["Face SDF Threshold Max"], b.m("ADD", P["Face SDF Threshold Min"], 0.001)))
    k = b.m("MULTIPLY", b.m("SUBTRACT", val, tn), b.m("MULTIPLY", P["Face SDF Sharpness"], -34.5388))
    sig = b.m("DIVIDE", 1.0, b.m("ADD", 1.0, b.m("EXPONENT", b.m("MINIMUM", k, 80.0))))
    s_new = b.m("MULTIPLY_ADD", sig, b.m("SUBTRACT", P["Face Shadow Ramp Max"], P["Face Shadow Ramp Min"]),
                P["Face Shadow Ramp Min"])
    s = b.switch("FLOAT", G["New SDF"], s_old, s_new, "New SDF")
    b.new_frame("Shade: in shadow (face region: s < 1, else half lambert) -> albedo * lerp(1, shadow, 1 - s)",
                rows=8, color=(0.25, 0.2, 0.15))
    s_hl, insh_hl = half_lambert_shadow(b, SU, LI, P)
    insh = b.mixf(SU["Face Region"], insh_hl, b.m("LESS_THAN", s, 0.999), "in shadow")
    scol = flat_shadow(b, IP, LI)
    kcol = b.mixc(b.m("SUBTRACT", 1.0, s), WHITE, scol, "lerp(1, shadow, 1 - s)")
    lit = b.v("SCALE", SU["Albedo"], scale=LI["Brightness"])
    toon = b.mixc(insh, lit, b.v("MULTIPLY", SU["Albedo"], kcol), "face toon")
    sc = b.v("MULTIPLY", SU["Albedo"], scol, label="shadow target")
    toon = b.mixc(LI["Dim"], sc, toon, "dim")
    link(g, b.bundle([("Toon", "RGBA", toon), ("Shadow Color", "RGBA", sc), ("In Shadow", "FLOAT", insh)]),
         "Shade", go)
    finish(g, go, b)


def specular_group():
    g, gi, go, b = start("GI Specular")
    sock(g, "Surface", IN, BU)
    sock(g, "ID Params", IN, BU)
    sock(g, "Light", IN, BU)
    sock(g, "Specular", OUT, C)
    G = gi.outputs
    b.new_frame("Bundles", rows=3)
    SU = b.unbundle(G["Surface"], SURF)
    IP = b.unbundle(G["ID Params"], IDP)
    LI = b.unbundle(G["Light"], LIGHT)
    b.new_frame("Blinn-Phong toon: on where pow(N.H, Shininess) > 1 - lightmap.B", rows=6, color=(0.25, 0.25, 0.12))
    p = b.m("POWER", b.m("MAXIMUM", ndh(b, SU, LI), 1e-4), IP["Shininess"])
    on = b.m("GREATER_THAN", p, b.m("SUBTRACT", 1.0, SU["Spec Thresh"]))
    b.new_frame("SpecMulti * SpecColor * lightmap.R * lerp(1, albedo, opacity) * brightness", rows=6,
                color=(0.25, 0.25, 0.12))
    c = b.v("SCALE", IP["Spec Color"], scale=b.m("MULTIPLY", IP["Spec Multi"], SU["Spec Mask"]))
    c = b.v("MULTIPLY", c, b.mixc(IP["Spec Opacity"], WHITE, SU["Albedo"]))
    b.link(b.v("SCALE", c, scale=b.m("MULTIPLY", on, LI["Brightness"])), go.inputs["Specular"])
    finish(g, go, b)


def metal_group():
    g, gi, go, b = start("GI Metal")
    sock(g, "Surface", IN, BU)
    sock(g, "Params", IN, BU)
    sock(g, "Light", IN, BU)
    sock(g, "In Shadow", IN, F, 0.0)
    sock(g, "Metal Map", IN, CL)
    sock(g, "Spec Ramp", IN, CL)
    sock(g, "Shade", OUT, BU)
    sock(g, "Metal Spec", OUT, C)
    G = gi.outputs
    b.new_frame("Bundles", rows=3)
    SU = b.unbundle(G["Surface"], SURF)
    P = b.unbundle(G["Params"], PARAMS)
    LI = b.unbundle(G["Light"], LIGHT)
    b.new_frame("Matcap UV: view-space normal n, uv = (x, y + offset) / |(x, y + offset, z)| * .5 + .5 (x * tile)",
                rows=7, color=(0.15, 0.2, 0.25))
    vt = b.new("ShaderNodeVectorTransform", vector_type="NORMAL", convert_from="WORLD", convert_to="CAMERA")
    b.put(vt.inputs["Vector"], SU["Normal"])
    x, y, z = b.sepxyz(vt.outputs[0])
    n = b.v("NORMALIZE", b.xyz(x, b.m("ADD", y, P["MT Specular Offset"]), z))
    nx, ny, nw = b.sepxyz(n)
    uv = b.xyz(b.m("MULTIPLY_ADD", b.m("MULTIPLY", nx, P["MT Map Tile Scale"]), 0.5, 0.5),
               b.m("MULTIPLY_ADD", ny, 0.5, 0.5), 0.0)
    b.new_frame("Metal colour: lerp(dark, light, sat(brightness * map.r)) * albedo; shadow x MTShadowMultiColor, "
                "lit x brightness", rows=7, color=(0.25, 0.2, 0.15))
    mt = b.sep(b.evaluate(G["Metal Map"], [("UV", "VECTOR", uv)], [("Color", "RGBA"), ("Alpha", "FLOAT")],
                          "Metal Map")["Color"], "R")[0]
    m = b.sat(b.m("MULTIPLY", mt, P["MT Map Brightness"]))
    col = b.v("MULTIPLY", b.mixc(m, P["MT Map Dark Color"], P["MT Map Light Color"]), SU["Albedo"])
    sc = b.v("MULTIPLY", col, P["MT Shadow Multi Color"], label="shadow target")
    toon = b.mixc(G["In Shadow"], b.v("SCALE", col, scale=LI["Brightness"]), sc)
    toon = b.mixc(LI["Dim"], sc, toon, "dim")
    b.new_frame("Highlight: ramp(sat(scale * pow(N.H, MTShininess)), .5) * lightmap.B, sharp layer, x brightness",
                rows=8, color=(0.25, 0.25, 0.12), colw=240)
    sp = b.sat(b.m("MULTIPLY", b.m("POWER", b.m("MAXIMUM", ndh(b, SU, LI), 0.001), P["MT Shininess"]),
                   P["MT Specular Scale"]))
    rc = ramp_eval(b, G["Spec Ramp"], sp, 0.5, "Spec Ramp")
    flat = b.v("SCALE", P["MT Specular Color"], scale=sp)
    c = b.mixc(P["MT Use Specular Ramp"], flat, rc)
    c = b.v("SCALE", c, scale=SU["Spec Thresh"])
    c = b.mixc(b.m("GREATER_THAN", sp, P["MT Sharp Layer Offset"]), c, P["MT Sharp Layer Color"], "sharp layer")
    b.new_frame("Second highlight: light mirrored horizontally (Unity -x, y, -z = Blender -x, -y, z), "
                "min(1, pow(N.H', 10 MTShininess)) * MTSpecularShadowScale * lightmap.B", rows=6,
                color=(0.25, 0.25, 0.12))
    lx, ly, lz = b.sepxyz(LI["Dir"])
    h2 = b.v("NORMALIZE", b.v("ADD", b.xyz(b.m("MULTIPLY", lx, -1.0), b.m("MULTIPLY", ly, -1.0), lz), SU["View"]))
    p2 = b.m("POWER", b.m("MAXIMUM", b.v("DOT_PRODUCT", SU["Normal"], h2), 0.001),
             b.m("MULTIPLY", P["MT Shininess"], 10.0))
    p2 = b.m("MULTIPLY", b.m("MULTIPLY", b.m("MINIMUM", p2, 1.0), P["MT Specular Shadow Scale"]), SU["Spec Thresh"])
    c = b.v("ADD", c, b.xyz(p2, p2, p2))
    ao =b.mixf(b.m("GREATER_THAN", P["MT Specular AO"], 0.0), 1.0, b.m("SUBTRACT", 1.0, G["In Shadow"]))
    c = b.v("SCALE", c, scale=b.m("MULTIPLY", ao, LI["Brightness"]))
    link(g, b.bundle([("Toon", "RGBA", toon), ("Shadow Color", "RGBA", sc), ("In Shadow", "FLOAT", G["In Shadow"])]),
         "Shade", go)
    b.link(c, go.inputs["Metal Spec"])
    finish(g, go, b)


def hair_shadow_vector():
    g, gi, go, b = start("GI Hair Shadow Vector")
    sock(g, "Width", IN, F, 1.0)
    sock(g, "Vector", OUT, V)
    b.new_frame("Head Axes", rows=6, color=(0.25, 0.2, 0.12))
    hup = b.v("NORMALIZE", b.attr("gi_head_up", "OBJECT").outputs["Vector"])
    hsd = b.v("NORMALIZE", b.attr("gi_head_right", "OBJECT").outputs["Vector"])
    hfw = b.v("NORMALIZE", b.attr("gi_head_fwd", "OBJECT").outputs["Vector"])
    tup = b.new("ShaderNodeVectorTransform", vector_type="VECTOR", convert_from="WORLD", convert_to="CAMERA")
    b.put(tup.inputs["Vector"], hup)
    ux, uy, _ = b.sepxyz(tup.outputs[0])
    dirc = b.v("NORMALIZE", b.xyz(ux, uy, 0.0))
    b.new_frame("Offset", rows=6, color=(0.15, 0.2, 0.25))
    hx, hy, hz = b.sepxyz(b.attr("gi_hs_xyz", "OBJECT").outputs["Vector"])
    shift = b.v("ADD", b.v("SCALE", hsd, scale=b.m("MULTIPLY", hx, -0.01)),
                b.v("ADD", b.v("SCALE", hup, scale=b.m("MULTIPLY", hy, -0.01)),
                    b.v("SCALE", hfw, scale=b.m("MULTIPLY", hz, -0.01))))
    tsh = b.new("ShaderNodeVectorTransform", vector_type="VECTOR", convert_from="WORLD", convert_to="CAMERA")
    b.put(tsh.inputs["Vector"], shift)
    vec = b.v("ADD", b.v("SCALE", dirc, scale=b.m("MULTIPLY", gi.outputs["Width"], 0.01)), tsh.outputs[0])
    b.new_frame("Screen Scale", rows=6, color=(0.2, 0.22, 0.12))
    tpos = b.new("ShaderNodeVectorTransform", vector_type="POINT", convert_from="WORLD", convert_to="CAMERA")
    b.put(tpos.inputs["Vector"], b.new("ShaderNodeNewGeometry").outputs["Position"])
    _, _, cz = b.sepxyz(tpos.outputs[0])
    half = b.mixf(b.attr("gi_outline_ortho").outputs["Fac"], b.m("MULTIPLY", cz, b.attr("gi_outline_tan").outputs["Fac"]),
                  b.attr("gi_outline_ortho_h").outputs["Fac"], label="Half Height")
    vx, vy, _ = b.sepxyz(b.v("SCALE", vec, scale=b.m("DIVIDE", 1.0, b.m("MAXIMUM", half, 0.0001))))
    g.links.new(b.xyz(vx, vy, 0.0), go.inputs["Vector"])
    finish(g, go, b)


def rim_screen_vector():
    g, gi, go, b = start("GI Rim Screen Vector")
    sock(g, "Vector", OUT, V)
    sock(g, "Weight", OUT, F)
    b.new_frame("Screen Normal", rows=6, color=(0.15, 0.2, 0.25))
    geo = b.new("ShaderNodeNewGeometry")
    tn = b.new("ShaderNodeVectorTransform", vector_type="NORMAL", convert_from="WORLD", convert_to="CAMERA")
    b.put(tn.inputs["Vector"], geo.outputs["Normal"])
    nx, ny, _ = b.sepxyz(tn.outputs[0])
    dirc = b.xyz(nx, ny, 0.0, label="view normal xy (not normalised: full width only at the silhouette)")
    b.new_frame("Screen Scale (game: Width 1 = rim width 3, x .007822 x H / (eye depth + 3) px)", rows=6,
                color=(0.2, 0.22, 0.12))
    tpos = b.new("ShaderNodeVectorTransform", vector_type="POINT", convert_from="WORLD", convert_to="CAMERA")
    b.put(tpos.inputs["Vector"], geo.outputs["Position"])
    _, _, cz = b.sepxyz(tpos.outputs[0])
    eye = b.mixf(b.attr("gi_outline_ortho").outputs["Fac"], b.m("MAXIMUM", cz, 0.0),
                 b.m("DIVIDE", b.attr("gi_outline_ortho_h").outputs["Fac"], 0.41421), label="eye depth (ortho zoom)")
    vec = b.v("SCALE", dirc, scale=b.m("DIVIDE", 0.04693, b.m("ADD", eye, 3.0)),
              label="game width/(depth+3)")
    g.links.new(vec, go.inputs["Vector"])
    b.new_frame("Main Sun (game rim terms: char_light sub 1188)", rows=8, color=(0.25, 0.25, 0.12))
    sun = b.v("NORMALIZE", b.group("GI Sun Dir", "Light direction").outputs["Dir"])
    sx, sy, _ = b.sepxyz(sun)
    ix, iy, _ = b.sepxyz(geo.outputs["Incoming"])
    lvh = b.m("ADD", b.m("MULTIPLY", sx, ix), b.m("MULTIPLY", sy, iy), label="horizontal L.V")
    back = b.m("MULTIPLY_ADD", lvh, -0.5, 0.5, clamp=True, label="back light .5-.5 L.V")
    nlt = b.m("ADD", b.v("DOT_PRODUCT", geo.outputs["Normal"], sun), 0.0, clamp=True, label="front rim sat(N.L)")
    g.links.new(b.m("MULTIPLY", back, nlt), go.inputs["Weight"])
    finish(g, go, b)


def leather_group():
    g, gi, go, b = start("GI Leather")
    sock(g, "Surface", IN, BU)
    sock(g, "Params", IN, BU)
    sock(g, "Light", IN, BU)
    sock(g, "Specular", IN, C, (0.0, 0.0, 0.0))
    sock(g, "Leather Reflect", IN, CL)
    sock(g, "Leather Laser Ramp", IN, CL)
    sock(g, "Use Laser Ramp", IN, BO, False)
    sock(g, "Specular", OUT, C)
    G = gi.outputs
    b.new_frame("Bundles", rows=3)
    SU = b.unbundle(G["Surface"], [("Normal", "VECTOR"), ("View", "VECTOR"), ("Spec Thresh", "FLOAT")], "Surface")
    P = b.unbundle(G["Params"], [(n, t) for n, t, d in GLOBAL if n.startswith("Leather")] +
                   [("MT Map Tile Scale", "FLOAT")], "Params")
    LI = b.unbundle(G["Light"], [("Dir", "VECTOR")], "Light")
    b.new_frame("Shifted view: V' = normalize(V + up x _LeatherSpecularShift) (Unity y = Blender z)", rows=5,
                color=(0.15, 0.2, 0.25))
    vx, vy, vz = b.sepxyz(SU["View"])
    vs = b.v("NORMALIZE", b.xyz(vx, vy, b.m("ADD", vz, P["Leather Specular Shift"])), label="V'")
    h = b.v("NORMALIZE", b.v("ADD", vs, LI["Dir"]), label="H'")
    nh = b.m("MAXIMUM", b.v("DOT_PRODUCT", SU["Normal"], h), 1e-4, label="N.H'")
    b.new_frame("Leather highlights: smoothstep(sat((min(N.H'^range, 1) - .5) / (sharpe - .5))) x scale",
                rows=8, color=(0.25, 0.25, 0.12), colw=240)
    cols = []
    for pre, cn in (("Leather Specular", "Leather Specular Color"), ("Leather Detail", "Leather Detail Color")):
        p = b.m("MINIMUM", b.m("POWER", nh, P[pre + " Range"]), 1.0)
        t = b.sat(b.m("DIVIDE", b.m("SUBTRACT", p, 0.5), b.m("SUBTRACT", P[pre + " Sharpe"], 0.5)))
        sm = b.m("MULTIPLY", b.m("MULTIPLY", t, t), b.m("MULTIPLY_ADD", t, -2.0, 3.0))
        cols.append(b.v("SCALE", P[cn], scale=b.m("MULTIPLY", sm, P[pre + " Scale"]), label=pre))
    hl = b.v("ADD", cols[0], cols[1], label="highlights")
    b.new_frame("Laser ramp at u = sat(N.V' x -.5 + .5) x tiling + offset (no ramp: UnityGrey .214) x laser scale",
                rows=6, color=(0.22, 0.15, 0.2), colw=240)
    lu = b.m("MULTIPLY_ADD", b.sat(b.m("MULTIPLY_ADD", b.v("DOT_PRODUCT", SU["Normal"], vs), -0.5, 0.5)),
             P["Leather Laser Tiling"], P["Leather Laser Offset"], label="laser u")
    lr = ramp_eval(b, G["Leather Laser Ramp"], lu, lu, "Leather Laser Ramp")
    lr = b.switch("RGBA", G["Use Laser Ramp"], (0.214, 0.214, 0.214, 1.0), lr, "Use Laser Ramp")
    la = b.v("SCALE", lr, scale=P["Leather Laser Scale"], label="laser")
    b.new_frame("Reflect matcap: view-space normal, uv = (x tile, y + offset) / |(x, z, y + offset)| x .5 + .5",
                rows=7, color=(0.15, 0.2, 0.25))
    vt = b.new("ShaderNodeVectorTransform", vector_type="NORMAL", convert_from="WORLD", convert_to="CAMERA")
    b.put(vt.inputs["Vector"], SU["Normal"])
    x, y, z = b.sepxyz(vt.outputs[0])
    n = b.v("NORMALIZE", b.xyz(x, b.m("ADD", y, P["Leather Reflect Offset"]), z))
    nx, ny, nw = b.sepxyz(n)
    uv = b.xyz(b.m("MULTIPLY_ADD", b.m("MULTIPLY", nx, P["MT Map Tile Scale"]), 0.5, 0.5),
               b.m("MULTIPLY_ADD", ny, 0.5, 0.5), 0.0)
    rf = b.evaluate(G["Leather Reflect"], [("UV", "VECTOR", uv)], [("Color", "RGBA"), ("Alpha", "FLOAT")],
                    "Leather Reflect")["Color"]
    rf = b.v("SCALE", rf, scale=P["Leather Reflect Scale"], label="reflect")
    b.new_frame("Leather specular: lightmap.B x sat(laser^2 + max(reflect, highlights) + specular)", rows=6,
                color=(0.25, 0.2, 0.15))
    s = b.v("ADD", b.v("ADD", b.v("MULTIPLY", la, la), b.v("MAXIMUM", rf, hl)), G["Specular"])
    sx, sy, sz = b.sepxyz(s)
    s = b.xyz(b.sat(sx), b.sat(sy), b.sat(sz))
    b.link(b.v("SCALE", s, scale=SU["Spec Thresh"]), go.inputs["Specular"])
    finish(g, go, b)


def combine_group():
    g, gi, go, b = start("GI Combine")
    sock(g, "Surface", IN, BU)
    sock(g, "Params", IN, BU)
    sock(g, "Light", IN, BU)
    sock(g, "Shade", IN, BU)
    sock(g, "Specular", IN, C, BLACK)
    sock(g, "Use Emission", IN, BO, True)
    sock(g, "Ambient", IN, C, (0.13, 0.27, 0.51))
    sock(g, "Post Mul", IN, C, WHITE)
    sock(g, "Post Add", IN, C, BLACK)
    sock(g, "Edge", IN, F, 0.0)
    sock(g, "Edge Color", IN, C, BLACK)
    sock(g, "Death Tint", IN, C, WHITE)
    sock(g, "Lit Effect", IN, CL)
    sock(g, "Use Lit Effect", IN, BO, False)
    sock(g, "Emission Alpha Add", IN, F, 0.0)
    sock(g, "Emission Fix", IN, BO, False)
    sock(g, "Shadow From Lit", IN, BO, False)
    sock(g, "Burnt", IN, F, 1.0)
    sock(g, "Burnt Color", IN, C, BLACK)
    sock(g, "Emission Bloom", IN, BO, False)
    sock(g, "Bloom Color", IN, C, WHITE)
    sock(g, "Bloom Scale", IN, F, 1.3)
    sock(g, "Back Face Outline", IN, BO, False)
    sock(g, "Back Face Color", IN, C, BLACK)
    sock(g, "Diffuse Light", OUT, C)
    G = gi.outputs
    b.new_frame("Bundles", rows=4)
    SU = b.unbundle(G["Surface"], SURF)
    P = b.unbundle(G["Params"], PARAMS)
    LI = b.unbundle(G["Light"], LIGHT)
    SH = b.unbundle(G["Shade"], SHADE)
    b.new_frame("G-buffer 'Albedo' (lit): toon + spec x dim, emission lerp by alpha (Emission Fix: emission keeps the spec)",
                rows=6, color=(0.2, 0.22, 0.12))
    spec = b.v("SCALE", G["Specular"], scale=LI["Dim"])
    lit = b.v("ADD", SH["Toon"], spec)
    ea = b.switch("FLOAT", G["Use Emission"], 0.0, SU["Emission Alpha"], "Emission")
    ea = b.sat(b.m("ADD", ea, G["Edge"], label="+ dissolve edge"))
    em = b.mixc(G["Edge"], SU["Emission"], G["Edge Color"], "edge colour")
    em = b.switch("RGBA", G["Emission Fix"], em, b.v("ADD", em, spec), "Emission Fix")
    lit = b.mixc(ea, lit, em, "emission")
    b.new_frame("Lit effect closure chain (effect stages, emission ramp, mag force, crystal, frozen) on the lit and shadow "
                "colours after the emission lerp; emission alpha add (starflow)", rows=6, color=(0.22, 0.15, 0.2))
    le = b.evaluate(G["Lit Effect"], [("Color", "RGBA", lit), ("Emission Alpha", "FLOAT", ea),
                                      ("Shadow Color", "RGBA", SH["Shadow Color"]), ("In Shadow", "FLOAT", SH["In Shadow"])],
                    [("Color", "RGBA"), ("Emission Alpha", "FLOAT"), ("Shadow Color", "RGBA")], "lit effect")
    lit = b.switch("RGBA", G["Use Lit Effect"], lit, le["Color"], "Use Lit Effect")
    ea = b.switch("FLOAT", G["Use Lit Effect"], ea, le["Emission Alpha"], "Use Lit Effect alpha")
    shc = b.switch("RGBA", G["Use Lit Effect"], SH["Shadow Color"], le["Shadow Color"], "Use Lit Effect shadow")
    ea = b.sat(b.m("ADD", ea, G["Emission Alpha Add"], label="+ alpha add"))
    lit = b.mixc(G["Burnt"], G["Burnt Color"], b.v("MULTIPLY", lit, G["Death Tint"], label="death tint"), "burnt")
    lit_pre = lit
    lit = b.v("MULTIPLY_ADD", lit, G["Post Mul"], G["Post Add"], label="post tint x mul + add")
    bfc = b.mixc(b.new("ShaderNodeNewGeometry").outputs["Backfacing"], lit, G["Back Face Color"], "back face colour")
    lit = b.switch("RGBA", G["Back Face Outline"], lit, bfc, "Back Face Outline")
    b.new_frame("G-buffer 'U' (in scene shadow): shadow target + SpecInShadow * spec, pulled to lit by weight; Shadow From "
                "Lit: the lit colour + SpecInShadow * spec", rows=5, color=(0.15, 0.2, 0.25))
    sis = b.v("SCALE", spec, scale=P["Spec In Shadow"])
    sh = b.v("ADD", shc, sis)
    sh = b.v("MULTIPLY", b.mixc(G["Edge"], sh, G["Edge Color"], "edge (shadow)"), G["Death Tint"], label="death tint (shadow)")
    sh = b.mixc(G["Burnt"], G["Burnt Color"], sh, "burnt (shadow)")
    sh = b.switch("RGBA", G["Shadow From Lit"], sh, b.v("ADD", lit_pre, sis), "Shadow From Lit")
    sh = b.v("MULTIPLY_ADD", sh, G["Post Mul"], G["Post Add"], label="post tint (shadow)")
    bfs = b.mixc(b.new("ShaderNodeNewGeometry").outputs["Backfacing"], sh, G["Back Face Color"], "back face (shadow)")
    sh = b.switch("RGBA", G["Back Face Outline"], sh, bfs, "Back Face Outline")
    sh = b.mixc(LI["Shadow Weight"], lit, sh, "lerp(lit, shadow, OneMinusMainLocalLightWeight)")
    b.new_frame("Deferred character pass: lerp(shadow, lit, scene shadow) * tint + shadow * ambient * env", rows=7,
                color=(0.25, 0.2, 0.15))
    base = b.mixc(LI["Shadow"], sh, lit, "scene shadow")
    base = b.v("MULTIPLY", base, LI["Tint"])
    amb = b.v("SCALE", b.v("MULTIPLY", sh, G["Ambient"]), scale=LI["Env Intensity"])
    col = b.v("ADD", base, amb)
    b.new_frame("G-buffer emission strength (SV4) = lerp(emission alpha, 1, _EmissionStrengthLerp); deferred: "
                "lerp(lit + ambient, lit colour, SV4)", rows=4, color=(0.25, 0.2, 0.12))
    es = b.mixf(P["Emission Strength"], ea, 1.0, "SV4 strength")
    col = b.mixc(es, col, lit, "emission keeps lit")
    b.new_frame("Brightness limit: max channel > 1 -> scaled to lerp(min(max, 1.1), max, SV4)", rows=7,
                color=(0.2, 0.2, 0.2))
    cr, cg, cb = b.sep(col)
    mx = b.m("MAXIMUM", b.m("MAXIMUM", cr, cg), cb)
    over = b.m("GREATER_THAN", mx, 1.0)
    target = b.mixf(es, b.m("MINIMUM", mx, 1.1), mx)
    scale = b.mixf(over, 1.0, b.m("DIVIDE", target, b.m("MAXIMUM", mx, 1e-4)))
    col = b.v("SCALE", col, scale=scale)
    b.new_frame("Emission Bloom (GraniteSimple, Effect_MonsterDie): unlit glow = bloom colour x lit colour / max(1, max "
                "channel) x bloom scale", rows=6, color=(0.25, 0.15, 0.2))
    lr, lg, lb = b.sep(lit)
    lm = b.m("MAXIMUM", b.m("MAXIMUM", b.m("MAXIMUM", lr, lg), lb), 1.0)
    glow = b.v("SCALE", b.v("MULTIPLY", G["Bloom Color"], lit), scale=b.m("DIVIDE", G["Bloom Scale"], lm), label="bloom glow")
    b.link(b.switch("RGBA", G["Emission Bloom"], col, glow, "Emission Bloom"), go.inputs["Diffuse Light"])
    finish(g, go, b)


EXP_ITEMS = [("Mirror", "FLOAT", 1.0), ("Left Flip", "FLOAT", 0.0), ("Right Flip", "FLOAT", 0.0),
             ("Left Offset X", "FLOAT", -0.142), ("Left Offset Y", "FLOAT", -0.02), ("Right Offset X", "FLOAT", -0.142),
             ("Right Offset Y", "FLOAT", -0.02), ("Left Scale", "VECTOR", (4.0, 4.0, 0.0)),
             ("Right Scale", "VECTOR", (4.0, 4.0, 0.0)), ("Left Angle", "FLOAT", 0.0), ("Right Angle", "FLOAT", 0.0),
             ("Left Speed", "FLOAT", 0.0), ("Right Speed", "FLOAT", 0.0)]


def expression_layer_group():
    g, gi, go, b = start("GI Expression Layer")
    sock(g, "UV1", IN, V)
    sock(g, "Atlas", IN, CL)
    sock(g, "Rows", IN, F, 8.0)
    sock(g, "Index", IN, F, 0.0)
    sock(g, "Left Index", IN, F, 0.0)
    for n, t, d in EXP_ITEMS:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Color", OUT, C)
    sock(g, "Alpha", OUT, F)
    G = gi.outputs
    b.new_frame("Pick Cell", rows=6, color=(0.25, 0.2, 0.15))
    u, v, _ = b.sepxyz(G["UV1"])
    left = b.m("LESS_THAN", u, 0.5, label="left side")
    mir = b.m("GREATER_THAN", G["Mirror"], 0.0)
    use_l = b.m("MULTIPLY", left, b.m("SUBTRACT", 1.0, mir), label="left values")
    has_l = b.m("GREATER_THAN", G["Left Index"], 0.5)
    idx = b.m("SUBTRACT", b.mixf(b.m("MULTIPLY", left, has_l), G["Index"], G["Left Index"]), 1.0, label="cell index")
    flip = b.mixf(left, G["Right Flip"], G["Left Flip"])
    flip = b.mixf(mir, flip, G["Right Flip"], "horizontal flip")
    b.new_frame("Atlas Cell", rows=6, color=(0.15, 0.2, 0.25))
    rows = G["Rows"]
    col = b.m("FLOORED_MODULO", b.m("FLOOR", idx), rows)
    row = b.m("SUBTRACT", b.m("SUBTRACT", rows, 1.0), b.m("FLOOR", b.m("DIVIDE", b.m("FLOOR", idx), rows)))
    cell = b.v("SCALE", b.xyz(col, row, 0.0), scale=b.m("DIVIDE", 1.0, rows))
    b.new_frame("Cell UV", rows=8, color=(0.2, 0.2, 0.15), colw=260)
    px = b.mixf(mir, b.m("SUBTRACT", u, 0.5), b.m("ABSOLUTE", b.m("SUBTRACT", u, 0.5)))
    py = b.m("SUBTRACT", v, 0.5)
    px = b.m("ADD", px, b.mixf(use_l, G["Right Offset X"], b.m("MULTIPLY", G["Left Offset X"], -1.0)))
    py = b.m("ADD", py, b.mixf(use_l, G["Right Offset Y"], G["Left Offset Y"]))
    tm = b.attr("gi_time", "VIEW_LAYER")
    ang = b.m("MULTIPLY_ADD", tm.outputs["Factor"], b.mixf(use_l, G["Right Speed"], G["Left Speed"]),
              b.mixf(use_l, G["Right Angle"], G["Left Angle"]))
    sn = b.m("SINE", ang)
    cn = b.m("COSINE", ang)
    rx = b.m("SUBTRACT", b.m("MULTIPLY", cn, px), b.m("MULTIPLY", sn, py))
    ry = b.m("ADD", b.m("MULTIPLY", sn, px), b.m("MULTIPLY", cn, py))
    sx, sy, _ = b.sepxyz(b.mixv(use_l, G["Right Scale"], G["Left Scale"]))
    rx = b.m("MULTIPLY", rx, sx)
    ry = b.m("MULTIPLY", ry, sy)
    rx = b.mixf(b.m("GREATER_THAN", flip, 0.5), rx, b.m("MULTIPLY", rx, -1.0))
    auv = b.v("ADD", b.v("SCALE", b.xyz(b.sat(b.m("ADD", rx, 0.5)), b.sat(b.m("ADD", ry, 0.5)), 0.0),
                         scale=b.m("DIVIDE", 1.0, rows)), cell)
    smp = b.evaluate(G["Atlas"], [("UV", "VECTOR", auv)], [("Color", "RGBA"), ("Alpha", "FLOAT")], "atlas")
    b.link(smp["Color"], go.inputs["Color"])
    b.link(smp["Alpha"], go.inputs["Alpha"])
    finish(g, go, b)


def exp_layer(b, G, lay, idx, left_idx):
    n = b.group("GI Expression Layer", lay)
    b.link(G["UV1"], n.inputs["UV1"])
    b.link(G["Atlas"], n.inputs["Atlas"])
    b.link(G["Exp Atlas Rows"], n.inputs["Rows"])
    b.link(idx, n.inputs["Index"])
    b.link(left_idx, n.inputs["Left Index"])
    for name, t, d in EXP_ITEMS:
        b.link(G["%s %s" % (lay, name)], n.inputs[name])
    return n.outputs["Color"], n.outputs["Alpha"]


def expression_group():
    g, gi, go, b = start("GI Expression")
    sock(g, "UV1", IN, V)
    sock(g, "Atlas", IN, CL)
    sock(g, "Normal", IN, V)
    sock(g, "Light Dir", IN, V)
    sock(g, "Shadow Mult", IN, C, (1.0, 1.0, 1.0))
    for n, t, d in EXPR:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Lit", OUT, C)
    sock(g, "Shadow", OUT, C)
    sock(g, "Alpha", OUT, F)
    G = gi.outputs
    b.new_frame("Runtime Picks", rows=4, color=(0.2, 0.15, 0.12))
    ri = b.attr("gi_exp", "OBJECT").outputs["Factor"]
    li = b.attr("gi_exp_left", "OBJECT").outputs["Factor"]
    add_i = b.attr("gi_exp_add", "OBJECT").outputs["Factor"]
    ali = b.attr("gi_exp_add_left", "OBJECT").outputs["Factor"]
    b.new_frame("Layers", rows=2, color=(0.25, 0.2, 0.15))
    col, a = exp_layer(b, G, "Exp", ri, li)
    acol, aa = exp_layer(b, G, "Exp Add", add_i, ali)
    b.new_frame("Addition Layer", rows=6, color=(0.22, 0.15, 0.2), colw=260)
    u, v, _ = b.sepxyz(G["UV1"])
    aon = b.m("MULTIPLY", aa, b.m("GREATER_THAN", add_i, 0.5))
    col = b.mixc(aon, col, acol, "addition over main")
    a = b.m("MULTIPLY", a, b.m("GREATER_THAN", b.m("ABSOLUTE", b.m("SUBTRACT", u, 0.5)), 0.0099))
    a = b.m("MULTIPLY", a, b.m("GREATER_THAN", ri, 0.5), label="alpha")
    b.new_frame("Flipbook Light", rows=7, color=(0.25, 0.2, 0.15), colw=260)
    sh = b.mixc(G["Exp Shadow Strength"], col, b.v("MULTIPLY", col, G["Shadow Mult"]), "shaded")
    ndl = b.v("DOT_PRODUCT", G["Normal"], G["Light Dir"])
    k = b.sat(b.m("DIVIDE", b.m("SUBTRACT", ndl, G["Exp Shadow Threshold"]),
                  b.m("MAXIMUM", G["Exp Shadow Softness"], 1e-4)))
    b.link(b.mixc(k, sh, col, "lit"), go.inputs["Lit"])
    b.link(sh, go.inputs["Shadow"])
    b.link(a, go.inputs["Alpha"])
    finish(g, go, b)


def see_through_group():
    g, gi, go, b = start("GI See Through")
    sock(g, "Mask", IN, CL)
    sock(g, "Alpha Mask", IN, F, 1.0)
    for n, t, d in SEE:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Alpha", OUT, F)
    G = gi.outputs
    b.new_frame("Head Frame", rows=7, color=(0.2, 0.15, 0.12))
    hf = b.attr("gi_head_fwd", "OBJECT").outputs["Vector"]
    hr = b.attr("gi_head_right", "OBJECT").outputs["Vector"]
    hu = b.attr("gi_head_up", "OBJECT").outputs["Vector"]
    hp = b.attr("gi_head_pos", "OBJECT").outputs["Vector"]
    geo = b.new("ShaderNodeNewGeometry")
    inc = geo.outputs["Incoming"]
    lo = b.attr("gi_eye_lo", "OBJECT").outputs["Vector"]
    size = b.attr("gi_eye_size", "OBJECT").outputs["Vector"]
    los, lou, plane = b.sepxyz(lo, "mask rect min (right, up), eye plane depth")
    sx, sy, _ = b.sepxyz(size, "mask rect size")
    dmin, drange, _ = b.sepxyz(b.attr("gi_eye_depth", "OBJECT").outputs["Vector"], "baked depth (min, range)")
    b.new_frame("View Ray", rows=7, color=(0.15, 0.2, 0.25))
    rel = b.v("SUBTRACT", geo.outputs["Position"], hp, label="hair - head")
    dirv = b.v("SCALE", inc, scale=-1.0)
    s0, u0, f0 = b.v("DOT_PRODUCT", rel, hr), b.v("DOT_PRODUCT", rel, hu), b.v("DOT_PRODUCT", rel, hf)
    ds, du, df = b.v("DOT_PRODUCT", dirv, hr), b.v("DOT_PRODUCT", dirv, hu), b.v("DOT_PRODUCT", dirv, hf)
    facing = b.m("LESS_THAN", df, -0.15, label="into the face")
    dfs = b.m("MINIMUM", df, -0.15)
    fbot, ftop, _ = b.sepxyz(b.attr("gi_eye_band", "OBJECT").outputs["Vector"], "eye depth band")
    t0 = b.m("MAXIMUM", b.m("DIVIDE", b.m("SUBTRACT", ftop, f0), dfs), 0.0, label="t band front")
    t1 = b.m("DIVIDE", b.m("SUBTRACT", fbot, f0), dfs, label="t band back")
    b.new_frame("Sheet Lookup", rows=7, color=(0.22, 0.15, 0.2))
    ci, co = b.closure([("T", "FLOAT")], [("Below", "FLOAT"), ("Zone", "FLOAT")], "Look")
    t = ci.outputs["T"]
    uu = b.m("DIVIDE", b.m("SUBTRACT", b.m("MULTIPLY_ADD", ds, t, s0), los), sx)
    ww = b.m("DIVIDE", b.m("SUBTRACT", b.m("MULTIPLY_ADD", du, t, u0), lou), sy)
    mk = b.evaluate(G["Mask"], [("UV", "VECTOR", b.xyz(uu, ww, 0.0))], [("Color", "RGBA"), ("Alpha", "FLOAT")],
                    "Eye map")
    _, mg, mb = b.sep(mk["Color"])
    b.put(co.inputs["Below"], b.m("LESS_THAN", b.m("MULTIPLY_ADD", df, t, f0), b.m("MULTIPLY_ADD", mb, drange, dmin)))
    b.put(co.inputs["Zone"], mg)
    look = co.outputs[0]

    def call(tv, label):
        return b.evaluate(look, [("T", "FLOAT", tv)], [("Below", "FLOAT"), ("Zone", "FLOAT")], label)

    b.new_frame("March", rows=7, color=(0.25, 0.15, 0.12))
    steps = 12
    ri, ro = b.repeat([("Found", "FLOAT", 0.0), ("Lo", "FLOAT", t0), ("Hi", "FLOAT", t1), ("Prev", "FLOAT", t0)],
                      steps, "March")
    ti = b.m("MULTIPLY_ADD", b.m("SUBTRACT", t1, t0),
             b.m("DIVIDE", b.m("ADD", ri.outputs["Iteration"], 1.0), float(steps)), t0, label="t")
    first = b.m("MULTIPLY", call(ti, "Look")["Below"], b.m("SUBTRACT", 1.0, ri.outputs["Found"]))
    b.put(ro.inputs["Lo"], b.mixf(first, ri.outputs["Lo"], ri.outputs["Prev"]))
    b.put(ro.inputs["Hi"], b.mixf(first, ri.outputs["Hi"], ti))
    b.put(ro.inputs["Found"], b.m("MAXIMUM", ri.outputs["Found"], first))
    b.put(ro.inputs["Prev"], ti)
    b.new_frame("Bisect", rows=7, color=(0.25, 0.15, 0.12))
    bi, bo = b.repeat([("Lo", "FLOAT", ro.outputs["Lo"]), ("Hi", "FLOAT", ro.outputs["Hi"])], 4, "Bisect")
    mid = b.m("MULTIPLY", b.m("ADD", bi.outputs["Lo"], bi.outputs["Hi"]), 0.5, label="mid")
    below = call(mid, "Look")["Below"]
    b.put(bo.inputs["Hi"], b.mixf(below, bi.outputs["Hi"], mid))
    b.put(bo.inputs["Lo"], b.mixf(below, mid, bi.outputs["Lo"]))
    b.new_frame("Eye Zone", rows=7, color=(0.22, 0.15, 0.2))
    zone = b.m("GREATER_THAN", call(bo.outputs["Hi"], "Look")["Zone"], 0.5)
    ahead = b.m("GREATER_THAN", t1, 0.0005, label="eyes behind hair")
    cover = b.m("MULTIPLY", b.m("MULTIPLY", facing, ahead), b.m("MULTIPLY", ro.outputs["Found"], zone),
                label="hair over eyes")
    b.new_frame("Hair Alpha Mask", rows=3, color=(0.15, 0.2, 0.15))
    ign = b.attr("gi_see_through_ignore_mask", "VIEW_LAYER").outputs["Fac"]
    use = b.m("MULTIPLY", b.m("GREATER_THAN", G["Use Hair Alpha Mask"], 0.5), b.m("LESS_THAN", ign, 0.5),
              label="mask on")
    am = b.mixf(use, 1.0, G["Alpha Mask"], label="bump B")
    cover = b.m("MULTIPLY", cover, am, label="painted area")
    b.new_frame("Alpha", rows=4, color=(0.2, 0.2, 0.2))
    s = b.attr("gi_see_through_strength", "VIEW_LAYER").outputs["Fac"]
    on = b.m("MULTIPLY", cover, b.m("GREATER_THAN", s, 0.0))
    worn = b.attr("gi_veil_on", "OBJECT", "veil shown").outputs["Fac"]
    on = b.m("MULTIPLY", on, b.m("LESS_THAN", worn, 0.5), label="off under a veil")
    b.link(b.m("SUBTRACT", 1.0, b.m("MULTIPLY", on, 0.1)), go.inputs["Alpha"])
    finish(g, go, b)


VEIL = [(n, t, d) for n, t, d, k in VEIL_SPEC]
VEIL_SIDE = ("Veil Side Fade", "Veil Side Range", "Veil Side Alpha")


def veil_view_group():
    g, gi, go, b = start("GI Veil View")
    for n, t, d in VEIL:
        if n in VEIL_SIDE:
            sock(g, n, IN, SOCK[t], d)
    sock(g, "Side Fade", OUT, F)
    sock(g, "Distance", OUT, F)
    G = gi.outputs
    b.new_frame("Camera", rows=5, color=(0.15, 0.2, 0.25))
    cp = b.new("ShaderNodeVectorTransform", "Camera position", vector_type="POINT", convert_from="CAMERA", convert_to="WORLD")
    b.put(cp.inputs["Vector"], (0.0, 0.0, 0.0))
    fw = b.new("ShaderNodeVectorTransform", "Camera forward", vector_type="VECTOR", convert_from="CAMERA", convert_to="WORLD")
    b.put(fw.inputs["Vector"], (0.0, 0.0, 1.0))
    orth = b.attr("gi_outline_ortho", label="ortho view").outputs["Fac"]
    rel = b.v("SUBTRACT", cp.outputs[0], b.attr("gi_head_pos", "OBJECT").outputs["Vector"], label="head to camera")
    dirv = b.mixv(orth, b.v("NORMALIZE", rel), b.v("SCALE", b.v("NORMALIZE", fw.outputs[0]), scale=-1.0), "view direction")
    b.new_frame("Distance", rows=5, color=(0.25, 0.2, 0.12))
    tanv = b.attr("gi_outline_tan", label="tan(fov / 2)").outputs["Fac"]
    fov = b.m("ADD", b.m("SUBTRACT", tanv, 0.41421), 1.0, clamp=True, label="field of view scale")
    dist = b.mixf(orth, b.m("MULTIPLY", b.v("LENGTH", rel), fov),
                  b.m("DIVIDE", b.attr("gi_outline_ortho_h", label="ortho half height").outputs["Fac"], 0.41421), "distance")
    b.link(dist, go.inputs["Distance"])
    b.new_frame("Side Fade", rows=7, color=(0.22, 0.15, 0.2))
    lo, hi, _ = b.sepxyz(G["Veil Side Range"], "side range")
    amin, amax, _ = b.sepxyz(G["Veil Side Alpha"], "side alpha")
    face = b.v("DOT_PRODUCT", b.attr("gi_head_fwd", "OBJECT").outputs["Vector"], dirv, label="front")
    f = b.smooth01(b.m("DIVIDE", b.m("SUBTRACT", face, lo), b.m("MAXIMUM", b.m("SUBTRACT", hi, lo), 0.0001)))
    up = b.m("ABSOLUTE", b.v("DOT_PRODUCT", b.attr("gi_head_up", "OBJECT").outputs["Vector"], dirv))
    u = b.smooth01(b.m("MULTIPLY", up, 3.3333))
    fade = b.mixf(u, b.mixf(f, amin, amax), 1.0, "side fade")
    b.link(b.switch("FLOAT", G["Veil Side Fade"], 1.0, fade, "Veil Side Fade"), go.inputs["Side Fade"])
    finish(g, go, b)


def veil_distance(b, dist, rng, alpha, label):
    lo, hi, _ = b.sepxyz(rng, "distance range")
    a0, a1, _ = b.sepxyz(alpha, "distance alpha")
    k = b.m("DIVIDE", b.m("SUBTRACT", dist, lo), b.m("MAXIMUM", b.m("SUBTRACT", hi, lo), 0.0001), clamp=True)
    return b.mixf(k, a0, a1, label)


def veil_group():
    g, gi, go, b = start("GI Veil")
    sock(g, "Main Alpha", IN, F, 1.0)
    for n, t, d in VEIL:
        if not n.startswith("Veil Eye"):
            sock(g, n, IN, SOCK[t], d)
    sock(g, "Alpha", OUT, F)
    G = gi.outputs
    b.new_frame("View", rows=3, color=(0.15, 0.2, 0.25), colw=300)
    vw = b.group("GI Veil View")
    for n in VEIL_SIDE:
        b.put(vw.inputs[n], G[n])
    b.new_frame("Alpha By Distance", rows=6, color=(0.25, 0.2, 0.15))
    al = veil_distance(b, vw.outputs["Distance"], G["Veil Distance Range"], G["Veil Distance Alpha"], "alpha by distance")
    al = b.switch("FLOAT", G["Veil Distance Fade"], G["Veil Alpha"], al, "Veil Distance Fade")
    b.new_frame("Alpha", rows=4, color=(0.2, 0.2, 0.2))
    al = b.m("MULTIPLY", b.m("MULTIPLY", al, vw.outputs["Side Fade"]), G["Main Alpha"], clamp=True, label="veil alpha")
    b.link(b.m("MULTIPLY", al, 0.9, label="room for the eyes"), go.inputs["Alpha"])
    finish(g, go, b)


def veil_eyes_group():
    g, gi, go, b = start("GI Veil Eyes")
    sock(g, "Stencil", IN, F, 0.0)
    G = gi.outputs
    b.new_frame("Veil Values", rows=5, color=(0.25, 0.2, 0.15))
    at = {k: b.attr("gi_veil_" + k, "OBJECT").outputs["Vector"] for k in ("skin", "skin_range", "eye", "eye_range")}
    dist = b.group("GI Veil View").outputs["Distance"]
    b.new_frame("Alpha By Distance", rows=6, color=(0.22, 0.15, 0.2))
    skin = veil_distance(b, dist, at["skin_range"], at["skin"], "veil over the skin")
    eyes = veil_distance(b, dist, at["eye_range"], at["eye"], "veil over the eyes")
    b.new_frame("AOV", rows=5, color=(0.15, 0.2, 0.25))
    cutv = b.m("SUBTRACT", 1.0, b.m("DIVIDE", eyes, b.m("MAXIMUM", skin, 0.0001)), clamp=True, label="veil removed")
    aov = b.new("ShaderNodeOutputAOV", "AOV gi_veil")
    aov.aov_name = "gi_veil"
    worn = b.m("GREATER_THAN", b.attr("gi_veil_on", "OBJECT").outputs["Fac"], 0.5, label="veil shown")
    b.put(aov.inputs["Value"], b.m("MULTIPLY", b.m("MULTIPLY", G["Stencil"], cutv), b.m("MULTIPLY", b.m("GREATER_THAN", skin, 0.0), worn)))
    finish(g, go, b)


def veil_shadow_group():
    g, gi, go, b = start("GI Veil Shadow")
    sock(g, "Main Alpha", IN, F, 1.0)
    sock(g, "Main Tex Alpha Cutoff", IN, F, 0.5)
    sock(g, "Shadow Color", IN, C, WHITE)
    sock(g, "Shadow Shift", IN, F, 0.0)
    for n, t, d in VEIL:
        if n in VEIL_SIDE:
            sock(g, n, IN, SOCK[t], d)
    sock(g, "Shader", OUT, S)
    sock(g, "Displacement", OUT, V)
    G = gi.outputs
    b.new_frame("Shadow Colour", rows=5, color=(0.25, 0.2, 0.15), colw=300)
    vw = b.group("GI Veil View")
    for n in VEIL_SIDE:
        b.put(vw.inputs[n], G[n])
    w = b.m("MULTIPLY", vw.outputs["Side Fade"], b.m("GREATER_THAN", G["Main Alpha"], G["Main Tex Alpha Cutoff"]), label="shadow")
    tr = b.new("ShaderNodeBsdfTransparent")
    b.link(b.mixc(w, WHITE, G["Shadow Color"], "multiply colour"), tr.inputs["Color"])
    b.link(tr.outputs[0], go.inputs["Shader"])
    b.new_frame("Shift", rows=4, color=(0.15, 0.2, 0.25))
    vt = b.new("ShaderNodeVectorTransform", "down and away", vector_type="VECTOR", convert_from="CAMERA", convert_to="WORLD")
    b.put(vt.inputs["Vector"], b.xyz(0.0, b.m("MULTIPLY", G["Shadow Shift"], -1.0), 0.001))
    vd = b.new("ShaderNodeVectorDisplacement", space="WORLD")
    b.put(vd.inputs["Vector"], vt.outputs[0])
    b.put(vd.inputs["Midlevel"], 0.0)
    b.put(vd.inputs["Scale"], 1.0)
    b.link(vd.outputs[0], go.inputs["Displacement"])
    finish(g, go, b)


EYEB = [("T", "VECTOR"), ("B", "VECTOR"), ("N", "VECTOR"), ("VX", "FLOAT"), ("VY", "FLOAT"), ("VZ", "FLOAT"),
        ("U", "FLOAT"), ("W", "FLOAT"), ("UV", "VECTOR"), ("DU", "FLOAT"), ("DW", "FLOAT"), ("R", "FLOAT"),
        ("Mask", "FLOAT")]
EYE_IRIS = [n for n, t, d in EYE if n.startswith(("Eye Disc", "Eye Parallax", "Eye Depth", "Eye Iris", "Eye Mask",
                                                  "Caustic"))]
EYE_RING = [n for n, t, d in EYE if n[:1] == "L" and n[1:2].isdigit()]
EYE_FIN = [n for n, t, d in EYE if n.startswith(("Matcap", "Highlight", "Eye Shadow Tint"))]


def wire(b, node, G):
    names = {o.name for o in G}
    for s in node.inputs:
        if s.name in names and not s.is_linked:
            b.link(G[s.name], s)


def eye_iris_group():
    g, gi, go, b = start("GI Eye Iris")
    for n in ("Eye Main", "Eye Mask Matcap"):
        sock(g, n, IN, CL)
    sock(g, "Light Dir", IN, V, (0.0, 0.0, 1.0))
    for n, t, d in EYE:
        if n in EYE_IRIS:
            sock(g, n, IN, SOCK[t], d)
    sock(g, "Eye", OUT, BU)
    sock(g, "Color", OUT, C)
    sock(g, "Base", OUT, C)
    G = gi.outputs

    def tex(name, uv, tag):
        r = b.evaluate(G[name], [("UV", "VECTOR", uv)], [("Color", "RGBA"), ("Alpha", "FLOAT")], tag)
        return r["Color"], r["Alpha"]

    def vxy(v):
        x, y, _ = b.sepxyz(v)
        return x, y

    b.new_frame("Tangent Frame", rows=8, color=(0.2, 0.15, 0.12))
    geo = b.new("ShaderNodeNewGeometry")
    tg = b.new("ShaderNodeTangent", "UV0 tangent", direction_type="UV_MAP", uv_map="UV0")
    N = geo.outputs["Normal"]
    T = b.v("NORMALIZE", tg.outputs["Tangent"])
    Bt = b.v("NORMALIZE", b.v("CROSS_PRODUCT", N, T))
    inc = geo.outputs["Incoming"]
    vx, vy, vz = b.v("DOT_PRODUCT", inc, T), b.v("DOT_PRODUCT", inc, Bt), b.m("MAXIMUM", b.v("DOT_PRODUCT", inc, N), 1e-3)
    uvn = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0")
    u0, w0 = vxy(uvn.outputs["UV"])
    cx, cy = vxy(G["Eye Disc Center"])
    R = G["Eye Disc Radius"]
    r2 = b.m("MULTIPLY", R, R)
    p = b.m("MULTIPLY", G["Eye Depth Power"], 0.5)
    sc = G["Eye Parallax Scale"]

    def depth(u, w):
        du, dw = b.m("SUBTRACT", u, cx), b.m("SUBTRACT", w, cy)
        x = b.m("MINIMUM", b.m("DIVIDE", b.m("ADD", b.m("MULTIPLY", du, du), b.m("MULTIPLY", dw, dw)), r2), 1.0)
        return b.m("SUBTRACT", 1.0, b.m("POWER", b.m("MAXIMUM", x, 1e-6), p))

    b.new_frame("Iris Parallax", rows=8, color=(0.15, 0.2, 0.25))
    ox = b.m("DIVIDE", b.m("MULTIPLY", vx, sc), vz)
    oy = b.m("DIVIDE", b.m("MULTIPLY", vy, sc), vz)
    ri, ro = b.repeat([("U", "FLOAT", u0), ("W", "FLOAT", w0)], 4, "POM")
    d = depth(ri.outputs["U"], ri.outputs["W"])
    b.put(ro.inputs["U"], b.m("SUBTRACT", u0, b.m("MULTIPLY", ox, d)))
    b.put(ro.inputs["W"], b.m("SUBTRACT", w0, b.m("MULTIPLY", oy, d)))
    pu, pw = ro.outputs["U"], ro.outputs["W"]
    icx, icy = vxy(G["Eye Iris Center"])
    isx, isy = vxy(G["Eye Iris Scale"])
    puv = b.xyz(b.m("MULTIPLY_ADD", b.m("SUBTRACT", pu, cx), isx, icx), b.m("MULTIPLY_ADD", b.m("SUBTRACT", pw, cy), isy, icy), 0.0)
    pc, pa = tex("Eye Main", puv, "iris")
    bc, ba = tex("Eye Main", uvn.outputs["UV"], "base")
    b.new_frame("Disc Mask", rows=6, color=(0.22, 0.15, 0.2))
    du, dw = b.m("SUBTRACT", u0, cx), b.m("SUBTRACT", w0, cy)
    rr = b.m("ADD", b.m("MULTIPLY", du, du), b.m("MULTIPLY", dw, dw))
    inner = b.m("MULTIPLY", r2, b.m("SUBTRACT", 1.0, G["Eye Disc Feather"]))
    s = b.sat(b.m("DIVIDE", b.m("SUBTRACT", rr, inner), b.m("MAXIMUM", b.m("SUBTRACT", r2, inner), 1e-6)))
    mc_col, mc_a = tex("Eye Mask Matcap", uvn.outputs["UV"], "mask")
    rmx, rmy = vxy(G["Eye Mask Remap"])
    m = b.m("MULTIPLY", b.m("SUBTRACT", 1.0, b.smooth01(s)), b.sat(b.mixf(mc_a, rmx, rmy)), label="disc mask")
    b.new_frame("Caustic", rows=12, color=(0.25, 0.25, 0.12))
    L = b.v("NORMALIZE", b.v("ADD", G["Light Dir"], G["Caustic Light Offset"]))
    lx, ly, ln = b.v("DOT_PRODUCT", L, T), b.v("DOT_PRODUCT", L, Bt), b.v("DOT_PRODUCT", L, N)
    ccx, ccy = vxy(G["Caustic Center"])
    cu = b.mixf(G["Caustic Refracted"], u0, pu)
    cw = b.mixf(G["Caustic Refracted"], w0, pw)
    dirc = b.v("NORMALIZE", b.xyz(b.m("SUBTRACT", cu, ccx), b.m("SUBTRACT", cw, ccy), 0.0))
    ldir = b.v("NORMALIZE", b.xyz(b.m("MULTIPLY", lx, -1.0), b.m("MULTIPLY", ly, -1.0), 0.0))
    A = b.m("POWER", b.sat(b.v("DOT_PRODUCT", dirc, ldir)), G["Caustic Sharpness"])
    fw = G["Caustic Front Back"]
    fb = b.smooth01(b.m("DIVIDE", b.m("ADD", ln, fw), b.m("MAXIMUM", b.m("MULTIPLY", fw, 2.0), 1e-4)))
    Bf = b.m("MULTIPLY", fb, b.m("POWER", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, b.m("ABSOLUTE", ln)), 1e-5),
                                   G["Caustic Angle Response"]))
    caus = b.m("MAXIMUM", b.mixf(G["Caustic Light Influence"], 1.0, b.m("MULTIPLY", A, Bf)),
               b.m("MULTIPLY", b.m("SUBTRACT", 1.0, fb), G["Caustic Back Light Min"]))
    caus = b.mixf(G["Caustic Binary"], caus, b.m("GREATER_THAN", caus, G["Caustic Threshold"]))
    caus = b.m("MULTIPLY", caus, b.mixf(G["Caustic Refracted"], ba, pa), label="caustic")
    ccol = b.new("ShaderNodeMix", "caustic colour", data_type="RGBA", blend_type="MULTIPLY", clamp_factor=True)
    b.put(ccol.inputs[0], 1.0)
    b.put(ccol.inputs[6], G["Caustic Color"])
    b.put(ccol.inputs[7], b.xyz(caus, caus, caus))
    ccol = ccol.outputs[2]
    col = b.mixc(G["Caustic Refracted"], pc, b.v("ADD", pc, ccol))
    b.new_frame("Eye Bundle", rows=4, color=(0.2, 0.2, 0.2))
    b.link(b.bundle([("T", "VECTOR", T), ("B", "VECTOR", Bt), ("N", "VECTOR", N), ("VX", "FLOAT", vx),
                     ("VY", "FLOAT", vy), ("VZ", "FLOAT", vz), ("U", "FLOAT", u0), ("W", "FLOAT", w0),
                     ("UV", "VECTOR", uvn.outputs["UV"]), ("DU", "FLOAT", du), ("DW", "FLOAT", dw), ("R", "FLOAT", R),
                     ("Mask", "FLOAT", m)], "Eye"), go.inputs["Eye"])
    b.link(col, go.inputs["Color"])
    b.link(bc, go.inputs["Base"])
    finish(g, go, b)


def eye_rings_group():
    g, gi, go, b = start("GI Eye Rings")
    sock(g, "Color", IN, C, (0.0, 0.0, 0.0))
    sock(g, "Eye", IN, BU)
    for k in (1, 2, 3):
        sock(g, "Eye Layer %d" % k, IN, CL)
    for n, t, d in EYE:
        if n in EYE_RING:
            sock(g, n, IN, SOCK[t], d)
    sock(g, "Color", OUT, C)
    G = gi.outputs

    def vxy(v):
        x, y, _ = b.sepxyz(v)
        return x, y

    b.new_frame("Eye Values", rows=6, color=(0.2, 0.15, 0.12))
    E = b.unbundle(G["Eye"], EYEB, "Eye")
    vx, vy, vz, u0, w0, m = E["VX"], E["VY"], E["VZ"], E["U"], E["W"], E["Mask"]
    col = G["Color"]
    tm = b.attr("gi_time", "VIEW_LAYER").outputs["Fac"]
    b.new_frame("Ring Layer", rows=14, color=(0.2, 0.22, 0.12))
    ci, co = b.closure([("Color", "RGBA"), ("Params", "BUNDLE"), ("Map", "CLOSURE")], [("Color", "RGBA")], "Ring Layer")
    P = b.unbundle(ci.outputs["Params"], [(n, t) for n, t in RING], "Layer values")
    cin = ci.outputs["Color"]
    pk = b.m("MULTIPLY", b.m("MULTIPLY", m, P["Parallax"]), -1.0)
    sxk, syk = vxy(P["Scroll"])
    pvx, pvy = vxy(P["Pivot"])
    lu = b.m("SUBTRACT", b.m("ADD", b.m("MULTIPLY_ADD", b.m("DIVIDE", vx, vz), pk, u0), sxk), pvx)
    lw = b.m("SUBTRACT", b.m("ADD", b.m("MULTIPLY_ADD", b.m("DIVIDE", vy, vz), pk, w0), syk), pvy)
    ang = b.m("SUBTRACT", b.m("MULTIPLY", tm, P["Rot Speed"]), b.m("RADIANS", P["Rot Offset"]))
    sa, ca = b.m("SINE", ang), b.m("COSINE", ang)
    ru = b.m("ADD", b.m("SUBTRACT", b.m("MULTIPLY", lu, ca), b.m("MULTIPLY", sa, lw)), pvx)
    rw = b.m("ADD", b.m("ADD", b.m("MULTIPLY", lw, ca), b.m("MULTIPLY", sa, lu)), pvy)
    kx, ky = vxy(P["Scale"])
    sdx, sdy = vxy(b.v("NORMALIZE", P["Sine Dir"]))
    sn = b.m("MULTIPLY", b.m("SINE", b.m("MULTIPLY", tm, P["Sine Speed"])), P["Sine Amp"])
    fu = b.m("MULTIPLY_ADD", sdx, sn, b.m("ADD", b.m("DIVIDE", b.m("SUBTRACT", ru, 0.5), b.m("MAXIMUM", kx, 1e-5)), 0.5))
    fv = b.m("MULTIPLY_ADD", sdy, sn, b.m("ADD", b.m("DIVIDE", b.m("SUBTRACT", rw, 0.5), b.m("MAXIMUM", ky, 1e-5)), 0.5))
    b.new_frame("Ring Sample", rows=8, color=(0.2, 0.22, 0.12))
    lsm = b.evaluate(ci.outputs["Map"], [("UV", "VECTOR", b.xyz(fu, fv, 0.0))], [("Color", "RGBA"), ("Alpha", "FLOAT")],
                     "layer map")
    lc, la = lsm["Color"], lsm["Alpha"]
    lt = b.new("ShaderNodeMix", "tint", data_type="RGBA", blend_type="MULTIPLY", clamp_factor=True)
    b.put(lt.inputs[0], 1.0)
    b.put(lt.inputs[6], lc)
    b.put(lt.inputs[7], P["Tint"])
    lt = lt.outputs[2]
    b.new_frame("Ring Ramp", rows=8, color=(0.2, 0.22, 0.12))
    rs = P["Ramp Strength"]
    ramp_add = b.v("ADD", lt, b.xyz(rs, rs, rs))
    ramp_mul = b.mixc(rs, lt, lt)
    ramp_rep = b.mixc(rs, lt, WHITE)
    rl = b.index_switch("RGBA", b.m("MINIMUM", b.m("ROUND", P["Ramp Blend"]), 2.0), [ramp_add, ramp_mul, ramp_rep],
                        "ramp blend")
    lt = b.mixc(b.m("GREATER_THAN", P["Use Ramp"], 0.5), lt, rl)
    b.new_frame("Ring Blend", rows=8, color=(0.2, 0.22, 0.12))
    I = P["Intensity"]
    li = b.v("SCALE", lt, scale=I)
    a = b.m("MULTIPLY", m, b.sat(b.m("MULTIPLY", la, I)))
    m_lerp = b.mixc(a, cin, li)
    m_add = b.v("ADD", cin, b.v("SCALE", li, scale=a))
    m_mul = b.v("ADD", cin, b.v("SCALE", b.v("MULTIPLY", cin, li), scale=a))
    ov = b.new("ShaderNodeMix", "overlay (sRGB)", data_type="RGBA", blend_type="OVERLAY", clamp_factor=True)
    b.put(ov.inputs[0], 1.0)
    b.put(ov.inputs[6], b.powc(cin, 1 / 2.2))
    b.put(ov.inputs[7], b.powc(li, 1 / 2.2))
    m_ov = b.mixc(a, cin, b.powc(ov.outputs[2], 2.2))
    m_mult = b.mixc(a, cin, b.v("MULTIPLY", cin, li))
    b.put(co.inputs["Color"], b.index_switch("RGBA", b.m("MINIMUM", b.m("ROUND", P["Blend"]), 4.0),
                                             [m_lerp, m_add, m_mul, m_ov, m_mult], "layer blend"))
    ring = co.outputs[0]
    b.new_frame("Ring Layers 1-3", rows=9, color=(0.2, 0.22, 0.12))
    for k in (1, 2, 3):
        bun = b.bundle([(n, t, G["L%d %s" % (k, n)]) for n, t in RING], "Layer %d" % k)
        ev = b.evaluate(ring, [("Color", "RGBA", col), ("Params", "BUNDLE", bun),
                               ("Map", "CLOSURE", G["Eye Layer %d" % k])], [("Color", "RGBA")], "Layer %d" % k)
        col = b.switch("RGBA", G["L%d On" % k], col, ev["Color"], "Layer %d" % k)
    b.link(col, go.inputs["Color"])
    finish(g, go, b)


def eye_finish_group():
    g, gi, go, b = start("GI Eye Finish")
    sock(g, "Color", IN, C, (0.0, 0.0, 0.0))
    sock(g, "Base", IN, C, (0.0, 0.0, 0.0))
    sock(g, "Eye", IN, BU)
    for n in ("Eye Mask Matcap", "Eye Highlight SDF", "Eye Highlight Ramp"):
        sock(g, n, IN, CL)
    sock(g, "Vertex Color", IN, C, (0.0, 0.0, 0.0))
    for n, t, d in EYE:
        if n in EYE_FIN:
            sock(g, n, IN, SOCK[t], d)
    sock(g, "Color", OUT, C)
    sock(g, "Shadow Color", OUT, C)
    sock(g, "Alpha", OUT, F)
    G = gi.outputs

    def tex(name, uv, tag):
        r = b.evaluate(G[name], [("UV", "VECTOR", uv)], [("Color", "RGBA"), ("Alpha", "FLOAT")], tag)
        return r["Color"], r["Alpha"]

    def vxy(v):
        x, y, _ = b.sepxyz(v)
        return x, y

    b.new_frame("Eye Values", rows=6, color=(0.2, 0.15, 0.12))
    E = b.unbundle(G["Eye"], EYEB, "Eye")
    T, Bt, N, du, dw, R, m, uv0 = E["T"], E["B"], E["N"], E["DU"], E["DW"], E["R"], E["Mask"], E["UV"]
    col, bc = G["Color"], G["Base"]
    b.new_frame("Eye Matcap", rows=10, color=(0.25, 0.2, 0.15))
    fx, fy, _ = b.sepxyz(G["Matcap Invert UV"])
    sxm = b.m("SUBTRACT", 1.0, b.m("MULTIPLY", b.m("GREATER_THAN", fx, 0.5), 2.0))
    sym = b.m("SUBTRACT", 1.0, b.m("MULTIPLY", b.m("GREATER_THAN", fy, 0.5), 2.0))
    ex = b.m("MULTIPLY", b.m("DIVIDE", du, R), sxm)
    ey = b.m("MULTIPLY", b.m("DIVIDE", dw, R), sym)
    e2 = b.m("ADD", b.m("MULTIPLY", ex, ex), b.m("MULTIPLY", ey, ey))
    ez = b.m("SQRT", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, e2), 0.0))
    sph = b.v("NORMALIZE", b.v("ADD", b.v("ADD", b.v("SCALE", T, scale=ex), b.v("SCALE", Bt, scale=ey)),
                                b.v("SCALE", N, scale=ez)))
    nn = b.v("NORMALIZE", b.mixv(G["Matcap Spherical Lerp"], N, sph))
    nn = b.mixv(b.m("LESS_THAN", e2, 1.0), N, nn)
    vt = b.new("ShaderNodeVectorTransform", "to view", vector_type="NORMAL", convert_from="WORLD", convert_to="CAMERA")
    b.put(vt.inputs["Vector"], nn)
    nx, ny, _ = b.sepxyz(vt.outputs["Vector"])
    mcc, _ = tex("Eye Mask Matcap", b.xyz(b.m("MULTIPLY_ADD", nx, 0.5, 0.5), b.m("MULTIPLY_ADD", ny, 0.5, 0.5), 0.0),
                 "matcap")
    mt = b.new("ShaderNodeMix", "matcap tint", data_type="RGBA", blend_type="MULTIPLY", clamp_factor=True)
    b.put(mt.inputs[0], 1.0)
    b.put(mt.inputs[6], mcc)
    b.put(mt.inputs[7], G["Matcap Tint"])
    mt = mt.outputs[2]
    rgb = b.new("ShaderNodeRGBToBW")
    b.put(rgb.inputs[0], mt)
    th, sm = G["Matcap Threshold"], G["Matcap Smoothness"]
    lo_ = b.m("MULTIPLY_ADD", sm, -0.5, th)
    bn = b.smooth01(b.m("DIVIDE", b.m("SUBTRACT", rgb.outputs[0], lo_), b.m("MAXIMUM", sm, 1e-4)))
    mcv = b.v("SCALE", b.mixc(G["Matcap Use Binary"], mt, b.xyz(bn, bn, bn)), scale=G["Matcap Intensity"])
    col = b.v("ADD", col, b.mixc(G["Matcap Blend"], mcv, b.v("MULTIPLY", col, mcv)))
    eye = b.mixc(m, bc, col, "base outside the disc")
    b.new_frame("Highlight Quads", rows=8, color=(0.2, 0.2, 0.2))
    hs, _ = tex("Eye Highlight SDF", uv0, "highlight SDF")
    hv = b.sep(hs)[0]
    hv = b.mixf(G["Highlight Invert"], hv, b.m("SUBTRACT", 1.0, hv))
    hv = b.m("SUBTRACT", hv, b.sat(G["Highlight Center"]))
    hr_, _ = tex("Eye Highlight Ramp", b.xyz(b.sat(b.m("DIVIDE", hv, b.m("MAXIMUM", G["Highlight Ramp Width"], 0.01))),
                                             0.875, 0.0), "highlight ramp")
    hramp = b.mixc(b.m("GREATER_THAN", G["Highlight Use Ramp"], 0.5), WHITE, hr_)
    hcol = b.new("ShaderNodeMix", "highlight colour", data_type="RGBA", blend_type="MULTIPLY", clamp_factor=True)
    b.put(hcol.inputs[0], 1.0)
    b.put(hcol.inputs[6], hramp)
    b.put(hcol.inputs[7], G["Highlight Color"])
    hcol = b.v("SCALE", hcol.outputs[2], scale=G["Highlight Intensity"])
    part = b.m("GREATER_THAN", b.sep(G["Vertex Color"])[0], 0.5, label="highlight part")
    out = b.mixc(part, eye, hcol)
    alpha = b.mixf(part, 1.0, b.m("GREATER_THAN", hv, 0.0))
    st = b.new("ShaderNodeMix", "in-shadow colour", data_type="RGBA", blend_type="MULTIPLY", clamp_factor=True)
    b.put(st.inputs[0], 1.0)
    b.put(st.inputs[6], out)
    b.put(st.inputs[7], G["Eye Shadow Tint"])
    b.link(out, go.inputs["Color"])
    b.link(st.outputs[2], go.inputs["Shadow Color"])
    b.link(alpha, go.inputs["Alpha"])
    finish(g, go, b)


def eye_uber_group():
    g, gi, go, b = start("GI Eye Uber")
    for n in EYE_TEX:
        sock(g, n, IN, CL)
    sock(g, "Vertex Color", IN, C, (0.0, 0.0, 0.0))
    sock(g, "Light Dir", IN, V, (0.0, 0.0, 1.0))
    for n, t, d in EYE:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Color", OUT, C)
    sock(g, "Shadow Color", OUT, C)
    sock(g, "Alpha", OUT, F)
    G = gi.outputs
    b.new_frame("Iris", rows=2, color=(0.15, 0.2, 0.25))
    iris = b.group("GI Eye Iris")
    wire(b, iris, G)
    b.new_frame("Rings", rows=2, color=(0.2, 0.22, 0.12))
    rings = b.group("GI Eye Rings")
    b.link(iris.outputs["Color"], rings.inputs["Color"])
    b.link(iris.outputs["Eye"], rings.inputs["Eye"])
    wire(b, rings, G)
    b.new_frame("Finish", rows=2, color=(0.25, 0.2, 0.15))
    fin = b.group("GI Eye Finish")
    b.link(rings.outputs["Color"], fin.inputs["Color"])
    b.link(iris.outputs["Base"], fin.inputs["Base"])
    b.link(iris.outputs["Eye"], fin.inputs["Eye"])
    wire(b, fin, G)
    b.link(fin.outputs["Color"], go.inputs["Color"])
    b.link(fin.outputs["Shadow Color"], go.inputs["Shadow Color"])
    b.link(fin.outputs["Alpha"], go.inputs["Alpha"])
    finish(g, go, b)


def hair_shadow_group():
    g, gi, go, b = start("GI Hair Shadow Map")
    sock(g, "Eye Mask", IN, CL)
    sock(g, "Hair Map", IN, CL)
    for n, t, d in HSH:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Lit", OUT, F)
    G = gi.outputs
    b.new_frame("Pixel in head space (object props: head axes, baked eye rect and hair map rect)", rows=8,
                color=(0.2, 0.15, 0.12))
    hf = b.attr("gi_head_fwd", "OBJECT").outputs["Vector"]
    hr = b.attr("gi_head_right", "OBJECT").outputs["Vector"]
    hu = b.attr("gi_head_up", "OBJECT").outputs["Vector"]
    hp = b.attr("gi_head_pos", "OBJECT").outputs["Vector"]
    elo, esz = b.sepxyz(b.attr("gi_eye_lo", "OBJECT").outputs["Vector"]), \
        b.sepxyz(b.attr("gi_eye_size", "OBJECT").outputs["Vector"])
    hlo, hsz = b.sepxyz(b.attr("gi_hs_lo", "OBJECT").outputs["Vector"]), \
        b.sepxyz(b.attr("gi_hs_size", "OBJECT").outputs["Vector"])
    geo = b.new("ShaderNodeNewGeometry")
    inc = geo.outputs["Incoming"]
    rel = b.v("SUBTRACT", geo.outputs["Position"], hp)
    s, u, f = b.v("DOT_PRODUCT", rel, hr), b.v("DOT_PRODUCT", rel, hu), b.v("DOT_PRODUCT", rel, hf)
    b.new_frame("Eye region (game: hair shadow is only kept on stencil-165 pixels)", rows=5,
                color=(0.22, 0.15, 0.2))
    eu = b.m("DIVIDE", b.m("SUBTRACT", s, elo[0]), esz[0])
    ev = b.m("DIVIDE", b.m("SUBTRACT", u, elo[1]), esz[1])
    emk = b.evaluate(G["Eye Mask"], [("UV", "VECTOR", b.xyz(eu, ev, 0.0))], [("Color", "RGBA"), ("Alpha", "FLOAT")],
                     "eye mask")
    em = b.m("MAXIMUM", b.m("GREATER_THAN", b.sep(emk["Color"])[0], 0.5), b.m("GREATER_THAN", emk["Alpha"], 0.5))
    b.new_frame("Game hair-shadow pass: hair squeezed by _HairShadowExtrusion, moved down by "
                "(1 + shift.y) * 7.5 mm * (1 - sat(dot(up, V) * remap.x - remap.y)), sideways by shift.x * 4.5 mm", rows=10, color=(0.15, 0.2, 0.25))
    shx, shy, _ = b.sepxyz(G["Hair Shadow Stencil Shift"])
    vrx, vry, _ = b.sepxyz(G["Hair Shadow Vertical Remap"])
    down = b.m("MULTIPLY", b.m("MULTIPLY", b.m("ADD", shy, 1.0), 0.0075),
               b.m("SUBTRACT", 1.0, b.sat(b.m("MULTIPLY_ADD", b.v("DOT_PRODUCT", hu, inc), vrx,
                                                b.m("MULTIPLY", vry, -1.0)))))
    sh_s = b.m("ADD", s, b.m("MULTIPLY", b.m("ADD", shx, G["Hair Shadow Light Shift"]), 0.0045))
    sh_s = b.m("DIVIDE", sh_s, b.m("MAXIMUM", G["Hair Shadow Extrusion"], 0.01))
    sh_u = b.m("ADD", u, down)
    b.new_frame("Hair map: R = hair lying in front of the face (head-space front view); shadow = eye region x hair", rows=7, color=(0.2, 0.22, 0.12))
    hm = b.evaluate(G["Hair Map"], [("UV", "VECTOR", b.xyz(b.m("DIVIDE", b.m("SUBTRACT", sh_s, hlo[0]), hsz[0]),
                                                             b.m("DIVIDE", b.m("SUBTRACT", sh_u, hlo[1]), hsz[1]),
                                                             0.0))], [("Color", "RGBA")], "hair map")["Color"]
    cov = b.sep(hm, "hair")[0]
    shadow = b.m("MULTIPLY", em, b.m("GREATER_THAN", cov, 0.5))
    b.link(b.m("SUBTRACT", 1.0, shadow), go.inputs["Lit"])
    finish(g, go, b)


def fx_time(b):
    t = b.new("GeometryNodeInputSceneTime").outputs["Seconds"]
    speed = b.m("ADD", b.attr("gi_fx_speed_delta", "OBJECT").outputs["Fac"], 1.0, label="effect speed (1 + object gi_fx_speed_delta)")
    off = b.attr("gi_fx_time_offset", "OBJECT").outputs["Fac"]
    return b.m("MULTIPLY_ADD", t, speed, off, label="effect time = t * speed + offset (keyed speed)")


def fx_dir(b, vec):
    rot = b.new("ShaderNodeVectorRotate", "live direction (object gi_fx_angle_rad)", rotation_type="Z_AXIS")
    b.put(rot.inputs["Vector"], vec)
    b.put(rot.inputs["Angle"], b.attr("gi_fx_angle_rad", "OBJECT").outputs["Fac"])
    return rot.outputs["Vector"]


def fx_size(b):
    return b.m("ADD", b.attr("gi_fx_size_delta", "OBJECT").outputs["Fac"], 1.0, label="live pattern size")


def fx_bright(b):
    return b.m("ADD", b.attr("gi_fx_bright_delta", "OBJECT").outputs["Fac"], 1.0, label="live brightness")


def fx_tint(b):
    return b.v("ADD", b.attr("gi_fx_tint_delta", "OBJECT").outputs["Vector"], (1.0, 1.0, 1.0), label="live tint")


def weapon_group():
    g, gi, go, b = start("GI Weapon")
    sock(g, "Weapon Maps", IN, CL)
    sock(g, "Weapon Mask", IN, C, (0.0, 0.0, 0.0))
    sock(g, "Main Alpha", IN, F, 1.0)
    sock(g, "Normal", IN, V)
    for n in WEAPON_FEAT:
        sock(g, n, IN, BO, False)
    for n, t, d in WEAPON:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Emission", OUT, C)
    sock(g, "Keep", OUT, F)
    G = gi.outputs
    b.new_frame("Time, UV1, N.V (game: _Time.y, second UV set TEXCOORD1 for warp / pattern / dissolve; the mask "
                "stays on UV0); live Effects controls: speed, direction, pattern size", rows=6, color=(0.2, 0.2, 0.2))
    t = fx_time(b)
    uv = b.v("SCALE", b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"], scale=fx_size(b))
    u, v, _ = b.sepxyz(uv)
    geo = b.new("ShaderNodeNewGeometry")
    ndv = b.v("DOT_PRODUCT", G["Normal"], geo.outputs["Incoming"])
    fres = b.m("MAXIMUM", b.m("SUBTRACT", 1.0, ndv), 1e-4, label="1 - N.V")
    b.new_frame("Scrolled UVs: warp uv * ST + noise.r * strength + frac(speed * t), pattern uv * ST + frac(speed * t), "
                "dissolve (u, value * 2.1 + v - 1)", rows=8, color=(0.15, 0.2, 0.25))
    nzuv = scrolled(b, uv, G["Emission ADD Noise Scale"], G["Emission ADD Noise Offset"], G["Emission ADD Noise Speed"], t)
    nz = b.sep(b.evaluate(G["Weapon Maps"], [("Noise UV", "VECTOR", nzuv)], [("Noise", "RGBA")], "warp noise")["Noise"])[0]
    wuv = b.v("ADD", b.v("ADD", b.v("MULTIPLY_ADD", uv, G["Emission ADD Warp Scale"], G["Emission ADD Warp Offset"]),
                         b.v("FRACTION", b.v("SCALE", fx_dir(b, G["Emission ADD Speed"]), scale=t))),
              b.v("SCALE", (1.0, 1.0, 0.0), scale=b.m("MULTIPLY", nz, G["Emission ADD Noise Strength"])), label="warp UV")
    cuv = b.v("MULTIPLY_ADD", uv, G["Emission ADD Color Scale"], G["Emission ADD Color Offset"], label="colour UV")
    pf = b.m("FRACT", b.m("MULTIPLY", G["Pattern Speed"], t))
    puv = b.v("ADD", b.v("MULTIPLY_ADD", uv, G["Weapon Pattern Scale"], G["Weapon Pattern Offset"]), b.xyz(pf, pf, 0.0),
              label="pattern UV")
    dvv = b.switch("FLOAT", G["Dissolve Direction"], v, b.m("SUBTRACT", 1.0, v), "_DissolveDirection_Toggle")
    duv = b.xyz(u, b.m("ADD", b.m("MULTIPLY_ADD", G["Weapon Dissolve Value"], 2.1, dvv), -1.0), 0.0, label="dissolve UV")
    su_, sv_, _ = b.sepxyz(b.v("MULTIPLY_ADD", uv, G["Scan Scale"], G["Scan Offset"]))
    sv_ = b.switch("FLOAT", G["Scan Flip"], sv_, b.m("SUBTRACT", 1.0, sv_), "_ScanDirection_Switch")
    suv = b.xyz(su_, b.m("MULTIPLY_ADD", sv_, 0.5, b.m("MULTIPLY", t, G["Scan Speed"])), 0.0, label="scan UV")
    smp = b.evaluate(G["Weapon Maps"], [("Warp UV", "VECTOR", wuv), ("Pattern UV", "VECTOR", puv),
                                        ("Dissolve UV", "VECTOR", duv), ("Scan UV", "VECTOR", suv), ("Color UV", "VECTOR", cuv)],
                     [("Warp", "RGBA"), ("Pattern", "RGBA"), ("Dissolve", "RGBA"), ("Scan", "RGBA"), ("Color", "RGBA")],
                     "weapon maps")
    b.new_frame("Emission ADD: mask * sat(warp.r (x colour tex * strength) * warp soft) * colour * scale", rows=6,
                color=(0.25, 0.2, 0.12))
    wr = b.sep(smp["Warp"])[0]
    wv = b.switch("VECTOR", G["Emission ADD Tex Color"], b.xyz(wr, wr, wr),
                  b.v("SCALE", smp["Color"], scale=b.m("MULTIPLY", wr, G["Emission ADD Color Strength"])), "_USE_TexColor")
    warp = b.v("MINIMUM", b.v("MAXIMUM", b.v("SCALE", wv, scale=G["Emission ADD Warp Soft"]), (0.0, 0.0, 0.0)), (1.0, 1.0, 1.0))
    mr = b.sep(G["Weapon Mask"])[0]
    mask = b.switch("FLOAT", G["Weapon Mask From Main Alpha"], mr, G["Main Alpha"], "_UseMainTexAlphaEmission")
    add = b.v("SCALE", b.v("MULTIPLY", G["Emission ADD Color"], warp), scale=b.m("MULTIPLY", mask, G["Emission ADD Scale"]))
    add = b.switch("RGBA", G["Weapon Emission"], BLACK, add, "Weapon Emission")
    b.new_frame("Weapon effects: ((1 - N.V)^3 * 1.1 + pattern.r) * (sin((value - .25) * 6.28) + 1) / 2 + dissolve.g * 3",
                rows=7, color=(0.2, 0.15, 0.25))
    pr = b.sep(smp["Pattern"])[0]
    dg = b.sep(smp["Dissolve"])[1]
    wave = b.m("MULTIPLY", b.m("ADD", b.m("SINE", b.m("MULTIPLY", b.m("SUBTRACT", G["Weapon Dissolve Value"], 0.25),
                                                       6.28)), 1.0), 0.5)
    e = b.m("MULTIPLY_ADD", b.m("MULTIPLY_ADD", b.m("POWER", fres, 3.0), 1.1, pr), wave, b.m("MULTIPLY", dg, 3.0))
    eff = b.switch("RGBA", G["Weapon Effects"], BLACK, b.v("SCALE", G["Weapon Pattern Color"], scale=e), "Weapon Effects")
    b.new_frame("Skill emission: (1 - sat(N.V))^power * colour * scaler", rows=5, color=(0.25, 0.15, 0.15))
    sk = b.m("POWER", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, b.sat(ndv)), 0.001), G["Skill Emission Power"])
    skill = b.v("SCALE", G["Skill Emission Color"], scale=b.m("MULTIPLY", sk, G["Skill Emission Scaler"]))
    skill = b.switch("RGBA", G["Skill Emission"], BLACK, skill, "Skill Emission")
    b.new_frame("WeaponsDissolve scan: scaler * scan(u, (flip ? 1 - v : v) * .5 + t * speed).r * colour; discard where "
                "dissolve.r < .001 (Weapon Dissolve Clip)", rows=6, color=(0.2, 0.22, 0.12))
    scan = b.v("SCALE", G["Scan Color"], scale=b.m("MULTIPLY", b.sep(smp["Scan"])[0], G["Scan Color Scaler"]))
    scan = b.switch("RGBA", G["Weapon Scan"], BLACK, scan, "Weapon Scan")
    keep = b.m("SUBTRACT", 1.0, b.m("LESS_THAN", b.sep(smp["Dissolve"])[0], 0.001))
    keep = b.switch("FLOAT", G["Weapon Dissolve Clip"], 1.0, keep, "Weapon Dissolve Clip")
    link(g, keep, "Keep", go)
    glow = b.v("ADD", b.v("ADD", b.v("ADD", add, eff), skill), scan, label="weapon glow")
    glow = b.v("SCALE", b.v("MULTIPLY", glow, fx_tint(b)), scale=fx_bright(b), label="live brightness and tint")
    link(g, glow, "Emission", go)
    finish(g, go, b)


def music_group():
    g, gi, go, b = start("GI Weapon Music")
    sock(g, "Weapon Music", IN, BO, False)
    for n, t in TEXIN:
        sock(g, n, IN, SOCK[t])
    sock(g, "Main Box", IN, CL)
    sock(g, "Music Maps", IN, CL)
    sock(g, "Music Mask", IN, C, (0.0, 0.0, 0.0))
    for n, t, d in MUSIC:
        sock(g, n, IN, SOCK[t], d)
    for n, t in TEXIN:
        sock(g, n, OUT, SOCK[t])
    sock(g, "Keep", OUT, F)
    G = gi.outputs
    b.new_frame("Disc spin (game: mask.r >= .95 rotates UV0 about _RotationsCenters by _RotationsSpeeds * t)",
                rows=8, color=(0.15, 0.2, 0.25))
    t = fx_time(b)
    uv = b.new("ShaderNodeUVMap", "UV0").outputs["UV"]
    u, v, _ = b.sepxyz(uv)
    mr, mg, _ = b.sep(G["Music Mask"])
    cx, cy, _ = b.sepxyz(G["Rotation Center"])
    ang = b.m("MULTIPLY", G["Rotation Speed"], t)
    cs, sn = b.m("COSINE", ang), b.m("SINE", ang)
    dx, dy = b.m("SUBTRACT", u, cx), b.m("SUBTRACT", v, cy)
    ru = b.m("FRACT", b.m("ADD", b.m("MULTIPLY_ADD", dx, cs, b.m("MULTIPLY", dy, sn)), cx))
    rv = b.m("FRACT", b.m("ADD", b.m("MULTIPLY_ADD", dy, cs, b.m("MULTIPLY", b.m("MULTIPLY", dx, sn), -1.0)), cy))
    spin = b.m("GREATER_THAN", mr, 0.9499)
    uvr = b.mixv(spin, uv, b.xyz(ru, rv, 0.0), "spun UV")
    box = b.evaluate(G["Main Box"], [("UV", "VECTOR", uvr)],
                     [("Main", "RGBA"), ("Alpha", "FLOAT"), ("LightMap", "RGBA"), ("LightMap Alpha", "FLOAT")], "main box")
    b.new_frame("Equalizer: noise flipbook u = (uv.x + floor(frac(_MusicSpeeds * t) * 512)) / 512; bands by mask.r "
                "(0-.3 noise.r, .3-.5 .g, .5-.7 .b): sat(uv.y * 10 + 1 - 11 * sat(noise + _MusicHeight)); "
                "cut where alpha < sum * (1 - sat(uv.x * 10 - 1.2)) + .001", rows=9, color=(0.2, 0.15, 0.25))
    ru2, rv2, _ = b.sepxyz(uvr)
    fr = b.m("FRACT", b.m("MULTIPLY", G["Music Speed"], t))
    nuv = b.xyz(b.m("MULTIPLY", b.m("ADD", ru2, b.m("FLOOR", b.m("MULTIPLY", fr, 512.0))), 1.0 / 512.0),
                b.m("ADD", rv2, b.m("FLOOR", fr)), 0.0, label="noise UV")
    nz = b.evaluate(G["Music Maps"], [("Noise UV", "VECTOR", nuv)], [("Noise", "RGBA")], "music noise")["Noise"]
    nr, ng, nb = b.sep(nz)
    lvl = b.m("MULTIPLY_ADD", v, 10.0, 1.0)

    def band(ch, lo, hi):
        bar = b.sat(b.m("MULTIPLY_ADD", b.sat(b.m("ADD", ch, G["Music Height"])), -11.0, lvl))
        inb = b.m("MULTIPLY", b.m("GREATER_THAN", mr, lo), b.m("LESS_THAN", mr, hi))
        return b.m("MULTIPLY", bar, inb)
    s = b.m("ADD", b.m("ADD", band(nr, 0.0, 0.3), band(ng, 0.3, 0.5)), band(nb, 0.5, 0.7))
    cut = b.m("MULTIPLY_ADD", s, b.m("SUBTRACT", 1.0, b.sat(b.m("MULTIPLY_ADD", u, 10.0, -1.2))), 0.001)
    keep = b.m("SUBTRACT", 1.0, b.m("LESS_THAN", box["Alpha"], cut))
    b.new_frame("Glow: diffuse + sat(mask.g * diffuse * _MusicColor * _MusicIntensity)", rows=4,
                color=(0.25, 0.2, 0.12))
    glow = b.v("MINIMUM", b.v("MAXIMUM", b.v("SCALE", b.v("MULTIPLY", box["Main"], G["Music Color"]),
                                            scale=b.m("MULTIPLY", b.m("MULTIPLY", mg, G["Music Intensity"]),
                                                      fx_bright(b))), (0.0, 0.0, 0.0)),
               (1.0, 1.0, 1.0))
    glow = b.v("MULTIPLY", glow, fx_tint(b), label="live tint")
    main = b.v("ADD", box["Main"], glow, label="music diffuse")
    on = G["Weapon Music"]
    link(g, b.switch("RGBA", on, G["Main Tex"], main, "Weapon Music"), "Main Tex", go)
    link(g, b.switch("FLOAT", on, G["Main Alpha"], box["Alpha"], "Weapon Music"), "Main Alpha", go)
    link(g, b.switch("RGBA", on, G["LightMap Color"], box["LightMap"], "Weapon Music"), "LightMap Color", go)
    link(g, b.switch("FLOAT", on, G["LightMap Alpha"], box["LightMap Alpha"], "Weapon Music"), "LightMap Alpha", go)
    link(g, b.switch("RGBA", on, G["LightMap Smooth"], box["LightMap"], "Weapon Music"), "LightMap Smooth", go)
    link(g, b.switch("FLOAT", on, 1.0, keep, "Weapon Music"), "Keep", go)
    finish(g, go, b)


def scrolled(b, uv, scale, off, speed, t):
    return b.v("ADD", b.v("MULTIPLY_ADD", uv, scale, off), b.v("FRACTION", b.v("SCALE", fx_dir(b, speed), scale=t)))


def fire_group():
    g, gi, go, b = start("GI Weapon Fire")
    sock(g, "Weapon Fire", IN, BO, False)
    sock(g, "Fire Maps", IN, CL)
    sock(g, "Main Alpha", IN, F, 1.0)
    for n, t, d in FIRE:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Emission", OUT, C)
    G = gi.outputs
    b.new_frame("Time, UV0 / UV1 (game: _Time.y; mask on UV0, flame layers on UV1)", rows=5, color=(0.2, 0.2, 0.2))
    t = fx_time(b)
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    uv1 = b.v("SCALE", b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"], scale=fx_size(b))
    b.new_frame("Noise chain: detail noise.g bends the noise UV, noise.g bends the ramp UV; detail UV = (uv1 * ST)^2 "
                "+ frac(t * speed) as in the game", rows=9, color=(0.15, 0.2, 0.25))
    muv = b.v("MULTIPLY_ADD", uv0, G["Fire Mask Scale"], G["Fire Mask Offset"], label="mask UV")
    dst = b.v("MULTIPLY_ADD", uv1, G["Fire Detail Scale"], G["Fire Detail Offset"])
    duv = b.v("ADD", b.v("MULTIPLY", dst, dst), b.v("FRACTION", b.v("SCALE", fx_dir(b, G["Fire Detail Speed"]), scale=t)),
              label="detail UV")
    dnuv = scrolled(b, uv1, G["Fire Detail Noise Scale"], G["Fire Detail Noise Offset"], G["Fire Detail Noise Speed"], t)
    first = b.evaluate(G["Fire Maps"], [("Mask UV", "VECTOR", muv), ("Detail UV", "VECTOR", duv),
                                        ("Detail Noise UV", "VECTOR", dnuv)],
                       [("Mask", "RGBA"), ("Detail", "RGBA"), ("Detail Noise", "RGBA")], "fire maps 1")
    dn = b.sep(first["Detail Noise"])[1]
    nuv = b.v("ADD", scrolled(b, uv1, G["Fire Noise Scale"], G["Fire Noise Offset"], G["Fire Noise Speed"], t),
              b.v("SCALE", (1.0, 1.0, 0.0), scale=b.m("MULTIPLY", dn, G["Fire Detail Noise Bright"])), label="noise UV")
    nz = b.sep(b.evaluate(G["Fire Maps"], [("Noise UV", "VECTOR", nuv)], [("Noise", "RGBA")], "fire noise")["Noise"])[1]
    ruv = b.v("ADD", b.v("ADD", uv1, b.v("FRACTION", b.v("SCALE", fx_dir(b, G["Fire Ramp Speed"]), scale=t))),
              b.v("SCALE", (1.0, 1.0, 0.0), scale=b.m("MULTIPLY", nz, G["Fire Noise Bright"])), label="ramp UV")
    ramp = b.evaluate(G["Fire Maps"], [("Ramp UV", "VECTOR", ruv)], [("Ramp", "RGBA")], "fire ramp")["Ramp"]
    b.new_frame("Fire: (detail * colour * mask.r + ramp * colour * mask.g + alpha colour * main alpha) * intensity, "
                "added after the lights", rows=6, color=(0.25, 0.15, 0.1))
    mr, mg, _ = b.sep(first["Mask"])
    det = b.v("SCALE", b.v("MULTIPLY", first["Detail"], G["Fire Detail Color"]), scale=mr)
    rmp = b.v("SCALE", b.v("MULTIPLY", ramp, G["Fire Color"]), scale=mg)
    alp = b.v("SCALE", G["Fire Alpha Color"], scale=G["Main Alpha"])
    fire = b.v("SCALE", b.v("ADD", b.v("ADD", det, rmp), alp), scale=b.m("MULTIPLY", G["Fire Intensity"], fx_bright(b)),
               label="fire glow")
    fire = b.v("MULTIPLY", fire, fx_tint(b), label="live tint")
    link(g, b.switch("RGBA", G["Weapon Fire"], BLACK, fire, "Weapon Fire"), "Emission", go)
    finish(g, go, b)


def star_group():
    g, gi, go, b = start("GI Weapon Star")
    sock(g, "Weapon Star", IN, BO, False)
    sock(g, "Star Maps", IN, CL)
    for n, t, d in STAR:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Emission", OUT, C)
    G = gi.outputs
    b.new_frame("Star UVs (game: UV0; star map scrolls by t * (U, V) speed, no frac; mask at UV0 * ST)", rows=6,
                color=(0.15, 0.2, 0.25))
    t = fx_time(b)
    uv0 = b.v("SCALE", b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"], scale=fx_size(b))
    suv = b.v("ADD", b.v("MULTIPLY_ADD", uv0, G["Star Map Scale"], G["Star Map Offset"]),
              b.v("SCALE", fx_dir(b, G["Star Map Speed"]), scale=t), label="star UV")
    muv = b.v("MULTIPLY_ADD", uv0, G["Star Mask Scale"], G["Star Mask Offset"], label="mask UV")
    smp = b.evaluate(G["Star Maps"], [("Star UV", "VECTOR", suv), ("Star Mask UV", "VECTOR", muv)],
                     [("Star", "RGBA"), ("Star Mask", "RGBA")], "star maps")
    b.new_frame("Star glow: mask.r * star.r * colour * scale, added after the lights", rows=4, color=(0.2, 0.15, 0.25))
    s = b.m("MULTIPLY", b.sep(smp["Star"])[0], b.sep(smp["Star Mask"])[0])
    glow = b.v("SCALE", G["Star Color"], scale=b.m("MULTIPLY", b.m("MULTIPLY", s, G["Star Scale"]), fx_bright(b)), label="star glow")
    glow = b.v("MULTIPLY", glow, fx_tint(b), label="live tint")
    link(g, b.switch("RGBA", G["Weapon Star"], BLACK, glow, "Weapon Star"), "Emission", go)
    finish(g, go, b)


def mosaic_group():
    g, gi, go, b = start("GI Weapon Mosaic")
    sock(g, "Weapon Mosaic", IN, BO, False)
    sock(g, "Mosaic Maps", IN, CL)
    for n, t, d in MOSAIC:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Emission", OUT, C)
    G = gi.outputs
    b.new_frame("Height band h = 1 - sat((object z - height) / range) (Unity object axes); colours lerp top -> down", rows=6,
                color=(0.15, 0.2, 0.25))
    ox, oy, oz = b.sepxyz(unity_object(b))
    h = b.m("SUBTRACT", 1.0, b.sat(b.m("DIVIDE", b.m("SUBTRACT", oz, G["Mosaic Color Height"]),
                                       b.m("MAXIMUM", G["Mosaic Color Range"], 0.01))), label="h")
    line = b.mixc(h, G["Line Color Top"], G["Line Color Down"], "line colour")
    mcol = b.mixc(h, G["Mosaic Color Top"], G["Mosaic Color Down"], "mosaic colour")
    b.new_frame("Flipbook UV: (lerp(uv0, object xz, local) * tiling + frac(t * offset speed) + (floor(f), floor(f / n))) / n, "
                "f = speed * frac(t)", rows=8, color=(0.2, 0.2, 0.2))
    t = fx_time(b)
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    base = b.mixv(G["Mosaic Local UV"], uv0, b.xyz(ox, oz, 0.0), "local UV")
    f = b.m("MULTIPLY", G["Mosaic Speed"], b.m("FRACT", t))
    n = b.m("MAXIMUM", G["Mosaic Columns"], 1e-4)
    cell = b.xyz(b.m("FLOOR", f), b.m("FLOOR", b.m("DIVIDE", f, n)), 0.0, label="cell")
    muv = b.v("ADD", b.v("ADD", b.v("SCALE", base, scale=b.m("MULTIPLY", G["Mosaic Tiling"], fx_size(b))),
                         b.v("FRACTION", b.v("SCALE", fx_dir(b, G["Mosaic Offset Speed"]), scale=t))), cell)
    muv = b.v("SCALE", muv, scale=b.m("DIVIDE", 1.0, n), label="mosaic UV")
    mr, mg, _ = b.sep(b.evaluate(G["Mosaic Maps"], [("Mosaic UV", "VECTOR", muv)], [("Mosaic", "RGBA")], "mosaic")["Mosaic"])
    b.new_frame("Glow: line colour * m.g * line scale + mosaic colour * m.r * mosaic scale, added after the lights", rows=4,
                color=(0.25, 0.2, 0.12))
    glow = b.v("ADD", b.v("SCALE", line, scale=b.m("MULTIPLY", mg, G["Mosaic Line Scale"])),
               b.v("SCALE", mcol, scale=b.m("MULTIPLY", mr, G["Mosaic Scale"])))
    glow = b.v("SCALE", b.v("MULTIPLY", glow, fx_tint(b)), scale=fx_bright(b), label="live brightness and tint")
    link(g, b.switch("RGBA", G["Weapon Mosaic"], BLACK, glow, "Weapon Mosaic"), "Emission", go)
    finish(g, go, b)


def parallax_group():
    g, gi, go, b = start("GI Weapon Parallax")
    sock(g, "Weapon Parallax", IN, BO, False)
    for n, t in TEXIN:
        sock(g, n, IN, SOCK[t])
    sock(g, "Main Box", IN, CL)
    sock(g, "Parallax Maps", IN, CL)
    sock(g, "Normal", IN, V)
    for n, t, d in PARALLAX:
        sock(g, n, IN, SOCK[t], d)
    for n, t in TEXIN:
        sock(g, n, OUT, SOCK[t])
    G = gi.outputs
    b.new_frame("View in UV0 tangent space: T, B = unit UV0 tangent / bitangent, o = (V.T, V.B) / V.N (game: cotangent frame "
                "from screen derivatives)", rows=7, color=(0.15, 0.2, 0.25))
    geo = b.new("ShaderNodeNewGeometry")
    vv = geo.outputs["Incoming"]
    frame = []
    for col in ((1.0, 0.5, 0.5, 1.0), (0.5, 1.0, 0.5, 1.0)):
        nmp = b.new("ShaderNodeNormalMap", "UV0 tangent axis", space="TANGENT", uv_map="UV0")
        nmp.inputs["Color"].default_value = col
        frame.append(nmp.outputs["Normal"])
    ndv = b.v("DOT_PRODUCT", b.v("NORMALIZE", G["Normal"]), vv)
    ndv = b.mixf(b.m("LESS_THAN", b.m("ABSOLUTE", ndv), 1e-4), ndv, 1e-4, "N.V guard")
    o = b.xyz(b.m("DIVIDE", b.v("DOT_PRODUCT", frame[0], vv), ndv), b.m("DIVIDE", b.v("DOT_PRODUCT", frame[1], vv), ndv), 0.0,
              label="view offset")
    uv = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    puv = b.v("MULTIPLY_ADD", o, b.xyz(G["Parallax Intensity"], G["Parallax Intensity"], 0.0), uv, label="parallax UV")
    b.new_frame("Main textures at uv + intensity * o; mask: lerp to mask colour where mask(sat(uv + mask intensity * o)).r >= .5",
                rows=7, color=(0.2, 0.15, 0.25))
    box = b.evaluate(G["Main Box"], [("UV", "VECTOR", puv)],
                     [("Main", "RGBA"), ("Alpha", "FLOAT"), ("LightMap", "RGBA"), ("LightMap Alpha", "FLOAT")], "main box")
    muv = b.v("MULTIPLY_ADD", o, b.xyz(G["Parallax Mask Intensity"], G["Parallax Mask Intensity"], 0.0), uv)
    muv = b.v("MINIMUM", b.v("MAXIMUM", muv, (0.0, 0.0, 0.0)), (1.0, 1.0, 1.0), label="mask UV")
    mk = b.sep(b.evaluate(G["Parallax Maps"], [("Parallax Mask UV", "VECTOR", muv)], [("Parallax Mask", "RGBA")],
                          "parallax mask")["Parallax Mask"])[0]
    mk = b.m("GREATER_THAN", mk, 0.4999, label="mask >= .5")
    mk = b.switch("FLOAT", G["Parallax Mask"], 0.0, mk, "_UseParallaxMask")
    main = b.mixc(mk, box["Main"], G["Parallax Mask Color"], "mask colour")
    alpha = b.mixf(mk, box["Alpha"], G["Parallax Mask Alpha"], "mask alpha")
    on = G["Weapon Parallax"]
    link(g, b.switch("RGBA", on, G["Main Tex"], main, "Weapon Parallax"), "Main Tex", go)
    link(g, b.switch("FLOAT", on, G["Main Alpha"], alpha, "Weapon Parallax"), "Main Alpha", go)
    link(g, b.switch("RGBA", on, G["LightMap Color"], box["LightMap"], "Weapon Parallax"), "LightMap Color", go)
    link(g, b.switch("FLOAT", on, G["LightMap Alpha"], box["LightMap Alpha"], "Weapon Parallax"), "LightMap Alpha", go)
    link(g, b.switch("RGBA", on, G["LightMap Smooth"], box["LightMap"], "Weapon Parallax"), "LightMap Smooth", go)
    finish(g, go, b)


def smooth_cut(b, x, rng, fade):
    lo = b.m("SUBTRACT", rng, fade)
    tt = b.sat(b.m("DIVIDE", b.m("SUBTRACT", x, lo), b.mixf(b.m("LESS_THAN", b.m("ABSOLUTE", fade), 1e-5), fade, 1e-5)))
    return b.m("SUBTRACT", 1.0, b.smooth01(tt), label="1 - smoothstep")


def lamp_group():
    g, gi, go, b = start("GI Weapon Lamp")
    sock(g, "Weapon Lamp", IN, BO, False)
    sock(g, "Lamp Maps", IN, CL)
    sock(g, "Normal", IN, V)
    for n in LAMP_FEAT:
        sock(g, n, IN, BO, False)
    for n, t, d in LAMP:
        sock(g, n, IN, SOCK[t], d)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    G = gi.outputs
    b.new_frame("UVs per layer (UV0 or UV1) * ST, scrolling layers + frac(t * speed); fire noise n bends base and mask noise",
                rows=10, color=(0.15, 0.2, 0.25))
    t = fx_time(b)
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    uv1 = b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"]

    def luv(key, speed=False):
        u = b.switch("VECTOR", G["Lamp %s UV1" % key], uv0, uv1, "UV1 " + key)
        u = b.v("MULTIPLY_ADD", u, G["Lamp %s Scale" % key], G["Lamp %s Offset" % key])
        if speed:
            u = b.v("ADD", u, b.v("FRACTION", b.v("SCALE", fx_dir(b, G["Lamp %s Speed" % key]), scale=t)))
        return u

    def ch(img, key):
        return channel(b, img["Color"], img["Alpha"], G["Lamp %s Channel" % key])

    def smp(name, uv):
        return b.evaluate(G["Lamp Maps"], [(name + " UV", "VECTOR", uv)], [(name, "RGBA"), (name + " Alpha", "FLOAT")], name)

    def rn(r):
        return {"Color": r[list(r.keys())[0]], "Alpha": r[list(r.keys())[1]]}

    nz = b.m("MULTIPLY", b.m("SUBTRACT", ch(rn(smp("Noise", luv("Noise", True))), "Noise"), G["Lamp Noise Bias"]),
             G["Lamp Noise Strength"], label="fire noise n")
    nz = b.switch("FLOAT", G["Lamp Noise"], 0.0, nz, "Lamp Noise")
    nv = b.xyz(nz, nz, 0.0)
    b.new_frame("Two colour: lerp(dark, light, sat((tex[ch] + offset) / softness)); m = sat(mask[ch] * brightness); "
                "lit colour = lerp(lit, two colour, m)", rows=8, color=(0.2, 0.15, 0.25))
    cv = ch(rn(smp("Color", luv("Color"))), "Color")
    tc = b.sat(b.m("DIVIDE", b.m("ADD", cv, G["Lamp Gradient Offset"]),
                   b.mixf(b.m("LESS_THAN", b.m("ABSOLUTE", G["Lamp Gradient Softness"]), 1e-5), G["Lamp Gradient Softness"], 1e-5)))
    two = b.mixc(tc, G["Lamp Color Dark"], G["Lamp Color Light"], "two colour")
    two = b.v("SCALE", b.v("MULTIPLY", two, fx_tint(b)), scale=fx_bright(b), label="live brightness and tint")
    mv = b.sat(b.m("MULTIPLY", ch(rn(smp("Mask", luv("Mask"))), "Mask"), G["Lamp Mask Brightness"]))
    mv = b.switch("FLOAT", G["Lamp Two Color"], 0.0, mv, "Lamp Two Color")
    b.new_frame("Fire light: base = lerp(dark, light, base[ch] at uv + n) (else 1) x side mask x direction mask + matcap, added "
                "to the lit colour", rows=12, color=(0.25, 0.15, 0.1))
    bv = ch(rn(smp("Base", b.v("ADD", luv("Base", True), nv))), "Base")
    base = b.switch("RGBA", G["Lamp Base"], WHITE, b.mixc(bv, G["Lamp Base Dark"], G["Lamp Base Light"], "base colour"), "Lamp Base")
    mn = ch(rn(smp("Mask Noise", b.v("ADD", luv("Mask Noise", True), nv))), "Mask Noise")
    mn = b.switch("FLOAT", G["Lamp Mask Noise"], 0.0, mn, "Lamp Mask Noise")
    b.new_frame("Side mask", rows=10, color=(0.15, 0.2, 0.25))
    oi = b.new("ShaderNodeObjectInfo")
    cam = b.new("ShaderNodeCameraData")
    geo = b.new("ShaderNodeNewGeometry")
    cpos = b.v("MULTIPLY_ADD", geo.outputs["Incoming"], b.xyz(cam.outputs["View Distance"], cam.outputs["View Distance"],
                                                                 cam.outputs["View Distance"]), geo.outputs["Position"], label="camera")
    vc = b.v("NORMALIZE", b.v("SUBTRACT", cpos, oi.outputs["Location"]), label="object -> camera")
    xd = b.new("ShaderNodeVectorTransform", "object X axis", vector_type="VECTOR", convert_from="OBJECT", convert_to="WORLD")
    xd.inputs["Vector"].default_value = (1.0, 0.0, 0.0)
    sd = b.v("NORMALIZE", b.v("CROSS_PRODUCT", xd.outputs["Vector"], vc), label="side axis")
    sv = b.m("MULTIPLY_ADD", b.m("SUBTRACT", mn, G["Lamp Side Noise Bias"]), G["Lamp Side Noise Strength"],
             b.v("DOT_PRODUCT", sd, b.v("NORMALIZE", G["Normal"])))
    side = smooth_cut(b, b.m("ABSOLUTE", sv), G["Lamp Side Range"], G["Lamp Side Fade"])
    base = b.switch("RGBA", G["Lamp Side Mask"], base, b.v("SCALE", base, scale=side), "Lamp Side Mask")
    b.new_frame("Direction mask", rows=8, color=(0.15, 0.2, 0.25))
    du, dv_, _ = b.sepxyz(luv("Dir"))
    duv = b.xyz(du, b.m("MULTIPLY_ADD", b.m("SUBTRACT", mn, G["Lamp Dir Noise Bias"]), G["Lamp Dir Noise Strength"], dv_), 0.0)
    dm = smooth_cut(b, ch(rn(smp("Dir", duv)), "Dir"), G["Lamp Dir Range"], G["Lamp Dir Fade"])
    base = b.switch("RGBA", G["Lamp Dir Mask"], base, b.v("SCALE", base, scale=dm), "Lamp Dir Mask")
    b.new_frame("Matcap light", rows=8, color=(0.15, 0.2, 0.25))
    vn = b.new("ShaderNodeVectorTransform", "view-space normal", vector_type="NORMAL", convert_from="WORLD", convert_to="CAMERA")
    b.link(G["Normal"], vn.inputs["Vector"])
    vx, vy, _ = b.sepxyz(vn.outputs["Vector"])
    hs = b.m("MULTIPLY", G["Lamp Matcap Size"], 0.5)
    mcuv = b.xyz(b.m("MULTIPLY_ADD", vx, hs, 0.5), b.m("MULTIPLY_ADD", vy, hs, 0.5), 0.0, label="matcap UV")
    mc = b.mixc(ch(rn(smp("Matcap", mcuv)), "Matcap"), G["Lamp Matcap Dark"], G["Lamp Matcap Light"], "matcap colour")
    fire = b.switch("RGBA", G["Lamp Matcap"], base, b.v("ADD", base, mc), "Lamp Matcap")
    fire = b.v("SCALE", b.v("MULTIPLY", fire, fx_tint(b)), scale=fx_bright(b), label="live brightness and tint")
    fire = b.switch("RGBA", G["Lamp Fire Light"], BLACK, fire, "Lamp Fire Light")
    b.new_frame("Blend", rows=10, color=(0.15, 0.2, 0.25))
    ci, co, cur = le_chain(b, G, "Weapon Lamp", "Weapon Lamp")
    new = {"Color": b.v("ADD", b.mixc(mv, cur["Color"], two, "lerp to two colour"), fire),
           "Emission Alpha": cur["Emission Alpha"]}
    le_finish(b, g, go, G, "Weapon Lamp", co, cur, new)
    finish(g, go, b)


def skk_group():
    g, gi, go, b = start("GI Weapon SKK")
    sock(g, "SKK Maps", IN, CL)
    for n, t, d in SKK:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("WeaponsSKK (unlit G-buffer colour): base = BaseTex(uv0 * ST), lerp to base * enhance by mask[ch]", rows=7,
                color=(0.2, 0.2, 0.2))
    t = fx_time(b)
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    uv1 = b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"]
    buv = b.v("MULTIPLY_ADD", uv0, G["SKK Base Scale"], G["SKK Base Offset"], label="base UV")
    ofs = b.v("MULTIPLY_ADD", uv0, G["SKK Glitter Offset Scale"], G["SKK Glitter Offset Offset"], label="glitter offset UV")
    win = b.new("ShaderNodeTexCoord").outputs["Window"]
    scuv = b.v("ADD", b.v("MULTIPLY", win, G["SKK Screen Scale"]),
               b.v("FRACTION", b.v("SCALE", fx_dir(b, G["SKK Screen Speed"]), scale=t)), label="screen UV")
    first = b.evaluate(G["SKK Maps"], [("Base UV", "VECTOR", buv), ("Glitter Offset UV", "VECTOR", ofs), ("Screen UV", "VECTOR", scuv)],
                       [("Base", "RGBA"), ("Base Alpha", "FLOAT"), ("Enhance", "RGBA"), ("Enhance Alpha", "FLOAT"),
                        ("Screen", "RGBA"), ("Glitter Offset", "RGBA")], "skk maps")
    em = channel(b, first["Enhance"], first["Enhance Alpha"], G["SKK Enhance Channel"])
    base = b.mixc(em, first["Base"], b.v("MULTIPLY", first["Base"], G["SKK Enhance Color"]), "enhance")
    use_base = G["SKK Use Base"]
    rgb = b.switch("RGBA", use_base, BLACK, base, "SKK Use Base")
    a = b.switch("FLOAT", use_base, 1.0, first["Base Alpha"], "base alpha")
    b.new_frame("Screen: s = screen(uv * ST.xy + frac(t * ST.zw)).r; X = lerp(lerp dark, light, ramp(object axis)) * lerp(1, "
                "lerp(dark, light, s), a); overlay(base, X) by intensity (no base: X)", rows=10, color=(0.15, 0.2, 0.25))
    sc = b.mixc(b.sep(first["Screen"])[0], G["SKK Base Color Dark"], G["SKK Base Color Light"], "screen colour")
    sc = b.mixc(a, WHITE, sc, "x base alpha")
    ox, oy, oz = b.sepxyz(unity_object(b))
    d = b.index_switch("FLOAT", G["SKK Lerp Axis"], [ox, oy, oz], "object axis")
    r1 = b.sat(b.m("MULTIPLY_ADD", d, G["SKK Ramp Scale"], G["SKK Ramp Offset"]))
    r2 = b.sat(b.m("MULTIPLY_ADD", b.m("SUBTRACT", b.m("MULTIPLY", G["SKK Ramp Mirror"], 2.0), d), G["SKK Ramp Scale"],
                   G["SKK Ramp Offset"]))
    ramp = b.mixf(b.m("LESS_THAN", d, G["SKK Ramp Mirror"]), r2, r1, "mirrored ramp")
    x = b.v("MULTIPLY", b.mixc(ramp, G["SKK Lerp Color Dark"], G["SKK Lerp Color Light"], "lerp colour"), sc, label="X")
    xr, xg, xb = b.sepxyz(x)
    br, bg, bb = b.sepxyz(rgb)

    def ovl(bc, xc):
        lo = b.m("MULTIPLY", b.m("MULTIPLY", bc, xc), 2.0)
        hi = b.m("SUBTRACT", 1.0, b.m("MULTIPLY", b.m("MULTIPLY", b.m("SUBTRACT", 1.0, xc), b.m("SUBTRACT", 1.0, bc)), 2.0))
        return b.mixf(b.m("GREATER_THAN", xc, 0.5), lo, hi)
    over = b.xyz(ovl(br, xr), ovl(bg, xg), ovl(bb, xb), label="overlay")
    mixed = b.mixv(G["SKK Overlay Intensity"], rgb, over, "overlay intensity")
    scr = b.switch("VECTOR", use_base, x, mixed, "with base")
    rgb = b.switch("VECTOR", G["SKK Use Screen"], rgb, scr, "SKK Use Screen")
    b.new_frame("Glitter: glitter((offset tex.xy or uv1) * ST.xy + frac(t * ST.zw)).r * colour * intensity * (base ? 1 - a : 1)",
                rows=7, color=(0.25, 0.2, 0.12))
    gsrc = b.switch("VECTOR", G["SKK Use Glitter Offset"], uv1, first["Glitter Offset"], "SKK Use Glitter Offset")
    gu, gv, _ = b.sepxyz(gsrc)
    guv = b.v("ADD", b.v("MULTIPLY", b.xyz(gu, gv, 0.0), G["SKK Glitter Scale"]),
              b.v("FRACTION", b.v("SCALE", fx_dir(b, G["SKK Glitter Speed"]), scale=t)), label="glitter UV")
    gl = b.sep(b.evaluate(G["SKK Maps"], [("Glitter UV", "VECTOR", guv)], [("Glitter", "RGBA")], "glitter")["Glitter"])[0]
    gw = b.switch("FLOAT", use_base, 1.0, b.m("SUBTRACT", 1.0, a), "glitter weight")
    glit = b.v("SCALE", G["SKK Glitter Color"], scale=b.m("MULTIPLY", b.m("MULTIPLY", gl, G["SKK Glitter Intensity"]), gw))
    rgb = b.switch("VECTOR", G["SKK Use Glitter"], rgb, b.v("ADD", rgb, glit), "SKK Use Glitter")
    b.new_frame("Output: main colour * rgb as emission (the game writes it as both G-buffer colours, normal up)", rows=4,
                color=(0.2, 0.22, 0.12))
    col = b.v("SCALE", b.v("MULTIPLY", b.v("MULTIPLY", rgb, G["SKK Main Color"]), fx_tint(b)), scale=fx_bright(b), label="colour")
    em_ = b.new("ShaderNodeEmission")
    b.link(col, em_.inputs["Color"])
    link(g, em_.outputs[0], "Shader", go)
    finish(g, go, b)


EFFIGY_ICE = [("Main Light Color", "RGBA", (1.0, 1.0, 1.0)), ("Main Dark Color", "RGBA", (1.0, 1.0, 1.0)),
              ("Color Brightness", "FLOAT", 1.0), ("Use Vertex Color RGB", "BOOLEAN", False),
              ("Reflect Color", "RGBA", (1.0, 1.0, 1.0)), ("Ice Smoothness", "FLOAT", 0.7),
              ("Thaw Inner Color", "RGBA", (1.0, 1.0, 1.0)), ("Thaw Fresnel Color", "RGBA", (1.0, 1.0, 1.0)),
              ("Fresnel Scale", "FLOAT", 3.0), ("Fresnel Power", "FLOAT", 5.0), ("Mask Scale", "VECTOR", ST1),
              ("Mask Offset", "VECTOR", ST0), ("Mask Speed", "VECTOR", ST0), ("Mask Channel", "INT", 0),
              ("Mask Flip U", "BOOLEAN", False), ("Mask Flip V", "BOOLEAN", False), ("Mask Swap UV", "BOOLEAN", False),
              ("Day Color", "RGBA", (1.0, 1.0, 1.0)), ("Has Cube Map", "BOOLEAN", False)]
EFFIGY_ICE_MAPS = (("Main", "RGBA"), ("Main Alpha", "FLOAT"), ("Gradient", "RGBA"), ("Bump", "RGBA"), ("Mask", "RGBA"),
                   ("Mask Alpha", "FLOAT"), ("Cube", "RGBA"))


def channel_pick_group():
    g, gi, go, b = start("GI Channel Pick")
    sock(g, "Color", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Alpha", IN, F, 1.0)
    sock(g, "Channel", IN, I, 0)
    sock(g, "Value", OUT, F)
    G = gi.outputs
    b.new_frame("Picked channel", rows=4, color=(0.2, 0.22, 0.12))
    link(g, channel_nodes(b, G["Color"], G["Alpha"], G["Channel"]), "Value", go)
    finish(g, go, b)


def channel(b, rgb, a, ch):
    return b.group("GI Channel Pick", "channel", Color=rgb, Alpha=a, Channel=ch).outputs["Value"]


def channel_nodes(b, rgb, a, ch):
    r, gg, bb = b.sep(rgb)
    out = r
    for i, v in ((1, gg), (2, bb), (3, a)):
        out = b.mixf(b.m("COMPARE", ch, float(i), 0.1), out, v)
    return out


def maxc(b, c):
    r, gg, bb = b.sep(c)
    return b.m("MAXIMUM", b.m("MAXIMUM", r, gg), bb)


def channel_rgb(b, rgb, a, ch, label="channel"):
    r, gg, bb = b.sep(rgb)
    return b.index_switch("RGBA", ch, [rgb, b.xyz(r, r, r), b.xyz(gg, gg, gg), b.xyz(bb, bb, bb), b.xyz(a, a, a)], label)


def uv_set(b, idx, n=4, label="UV set"):
    return b.index_switch("VECTOR", idx, [b.new("ShaderNodeUVMap", "UV%d" % k, uv_map="UV%d" % k).outputs["UV"]
                                          for k in range(n)], label)


def local_dir_mask(b, on, d, rng, fade):
    p = unity_axes(b, b.new("ShaderNodeTexCoord").outputs["Object"])
    m = b.sat(b.m("DIVIDE", b.m("ADD", b.v("DOT_PRODUCT", p, b.v("NORMALIZE", d)), rng), b.m("MAXIMUM", fade, 1e-5)))
    return b.switch("FLOAT", on, 0.0, m, "Local Dir Mask")


def dir_mask(b, on, uv_idx, d, rng, fade):
    dx, dy, _ = b.sepxyz(d)
    dn = b.v("NORMALIZE", b.xyz(dx, dy, 0.0))
    dm = b.sat(b.m("DIVIDE", b.m("ADD", b.v("DOT_PRODUCT", uv_set(b, uv_idx, 3, "mask UV"), dn), rng),
                   b.m("MAXIMUM", fade, 1e-5)))
    return b.switch("FLOAT", on, 1.0, dm, "Direction Mask")


LE_IN = [("Color", "RGBA"), ("Emission Alpha", "FLOAT"), ("Shadow Color", "RGBA"), ("In Shadow", "FLOAT")]
LE_OUT = [("Color", "RGBA"), ("Emission Alpha", "FLOAT"), ("Shadow Color", "RGBA")]


def le_socks(g):
    sock(g, "Lit Effect", IN, CL)
    sock(g, "Use Lit Effect", IN, BO, False)


def le_chain(b, G, feat, label):
    ci, co = b.closure(LE_IN, LE_OUT, label)
    prev = b.evaluate(G["Lit Effect"], [(n, t, ci.outputs[n]) for n, t in LE_IN], LE_OUT, "previous effects")
    cur = {n: b.switch(t, G["Use Lit Effect"], ci.outputs[n], prev[n], "previous " + n) for n, t in LE_OUT}
    cur["In Shadow"] = ci.outputs["In Shadow"]
    return ci, co, cur


def le_finish(b, g, go, G, feat, co, cur, new):
    for n, t in LE_OUT:
        b.link(b.switch(t, G[feat], cur[n], new.get(n, cur[n]), feat + " " + n), co.inputs[n])
    link(g, co.outputs[0], "Lit Effect", go)
    link(g, b.switch("BOOLEAN", G[feat], G["Use Lit Effect"], True, "any effect"), "On", go)


def effigy_ice_group():
    g, gi, go, b = start("GI Effigy Ice")
    sock(g, "Effigy Maps", IN, CL)
    for n, t, d in EFFIGY_ICE:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("Monster_Effigy_Ice1 (unlit, forward): time, UV0, mask UV = uv * ST + t * (U, V), flips, swap; view, "
                "UV0 tangent frame", rows=7, color=(0.2, 0.2, 0.2))
    t = fx_time(b)
    uv = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    mu, mv, _ = b.sepxyz(b.v("ADD", b.v("MULTIPLY_ADD", uv, G["Mask Scale"], G["Mask Offset"]), b.v("SCALE", G["Mask Speed"], scale=t)))
    mu = b.mixf(G["Mask Flip U"], mu, b.m("SUBTRACT", 1.0, mu))
    mv = b.mixf(G["Mask Flip V"], mv, b.m("SUBTRACT", 1.0, mv))
    muv = b.mixv(G["Mask Swap UV"], b.xyz(mu, mv, 0.0), b.xyz(mv, mu, 0.0), "swap UV")
    geo = b.new("ShaderNodeNewGeometry")
    vw = geo.outputs["Incoming"]
    nn = geo.outputs["Normal"]
    tg = b.new("ShaderNodeTangent", "UV0 tangent", direction_type="UV_MAP", uv_map="UV0").outputs["Tangent"]
    bt = b.v("CROSS_PRODUCT", nn, tg, label="bitangent")
    pre = b.evaluate(G["Effigy Maps"], [("UV", "VECTOR", uv), ("Mask UV", "VECTOR", muv)],
                     list(EFFIGY_ICE_MAPS), "effigy maps")
    b.new_frame("Bump Nw = T*x + B*y + N*z with nT = rgb*2-1, xy * smoothness (not normalised); fresnel "
                "sat(scale * (1 - Nw.V)^power); cube at V - 2(Nw.V)Nw (white when unassigned)", rows=7, color=(0.15, 0.2, 0.25))
    nx, ny, nz = b.sep(pre["Bump"])
    nx = b.m("MULTIPLY", b.m("MULTIPLY_ADD", nx, 2.0, -1.0), G["Ice Smoothness"])
    ny = b.m("MULTIPLY", b.m("MULTIPLY_ADD", ny, 2.0, -1.0), G["Ice Smoothness"])
    nz = b.m("MULTIPLY_ADD", nz, 2.0, -1.0)
    nw = b.v("ADD", b.v("ADD", b.v("SCALE", tg, scale=nx), b.v("SCALE", bt, scale=ny)), b.v("SCALE", nn, scale=nz), label="Nw")
    fr = b.sat(b.m("MULTIPLY", G["Fresnel Scale"], b.m("POWER", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, b.v("DOT_PRODUCT", nw, vw)), 1e-4),
                                                         G["Fresnel Power"])))
    cube = b.switch("RGBA", G["Has Cube Map"], WHITE, pre["Cube"], "Has Cube Map")
    b.new_frame("Colour: dark * D.rgb + light * D.a * mask + reflect * g, + cube * reflect * g, + fresnel, * lerp(thaw "
                "fresnel, thaw inner, f) * brightness * day colour * vertex colour", rows=8, color=(0.25, 0.2, 0.12))
    m = channel(b, pre["Mask"], pre["Mask Alpha"], G["Mask Channel"])
    gr = b.sep(pre["Gradient"])[0]
    c = b.v("ADD", b.v("MULTIPLY", G["Main Dark Color"], pre["Main"]),
            b.v("SCALE", G["Main Light Color"], scale=b.m("MULTIPLY", pre["Main Alpha"], m)))
    refl = b.v("SCALE", G["Reflect Color"], scale=gr)
    c = b.v("ADD", c, refl)
    c = b.v("ADD", c, b.v("MULTIPLY", cube, refl))
    c = b.v("ADD", c, b.xyz(fr, fr, fr))
    c = b.v("MULTIPLY", c, b.mixc(fr, G["Thaw Fresnel Color"], G["Thaw Inner Color"], "thaw"))
    vc = b.powc(b.new("ShaderNodeVertexColor", "Vertex colour", layer_name="").outputs["Color"], 1.0 / 2.2, "raw bytes")
    c = b.v("MULTIPLY", c, b.mixc(G["Use Vertex Color RGB"], WHITE, vc, "vertex colour"))
    c = b.v("MULTIPLY", b.v("SCALE", c, scale=b.m("MULTIPLY", G["Color Brightness"], fx_bright(b))), G["Day Color"])
    c = b.v("MULTIPLY", c, fx_tint(b), label="live tint")
    em = b.new("ShaderNodeEmission")
    b.link(c, em.inputs["Color"])
    link(g, em.outputs[0], "Shader", go)
    finish(g, go, b)


EFFIGY_FIRE = [("Main Tex Color", "RGBA", (1.0, 1.0, 1.0)), ("Brightness", "FLOAT", 1.0),
               ("Emission Color", "RGBA", (1.0, 1.0, 1.0)), ("Emission Color Dark", "RGBA", (0.0, 0.0, 0.0)),
               ("Emission Scale", "FLOAT", 1.0), ("Emission Power", "FLOAT", 1.0),
               ("Pattern Color", "RGBA", (1.0, 1.0, 1.0)), ("Pattern Channel", "INT", 2), ("Normal Intensity", "FLOAT", 0.0),
               ("Frequency", "FLOAT", 1.0), ("Frequency Min", "FLOAT", 0.0), ("Frequency Max", "FLOAT", 0.0),
               ("Reflect Color", "RGBA", (1.0, 1.0, 1.0)), ("Reflect Scale", "FLOAT", 1.0), ("Scale And Offset", "FLOAT", 0.15),
               ("Has Cube Map", "BOOLEAN", False), ("Vertex Animation", "BOOLEAN", False), ("Vertex Ani Tiling", "FLOAT", 0.3),
               ("Vertex Ani Intensity", "FLOAT", 1.0), ("Vertex Scale", "FLOAT", -1.0), ("Vertex Ani Speed", "FLOAT", 0.0)]
EFFIGY_FIRE_MAPS = (("Base", "RGBA"), ("Pattern", "RGBA"), ("Pattern Alpha", "FLOAT"), ("Normal", "RGBA"), ("Cube", "RGBA"))
VERTEX_ANI = [("Vertex Ani Tiling", "FLOAT", 0.3), ("Vertex Ani Intensity", "FLOAT", 1.0), ("Vertex Scale", "FLOAT", -1.0),
              ("Vertex Ani Speed", "FLOAT", 0.0)]
EFFIGY_WATER = [("Main Color", "RGBA", W3), ("Line Color", "RGBA", W3), ("Line Intensity", "FLOAT", 1.0),
                ("Ring Color", "RGBA", W3), ("Ring Intensity", "FLOAT", 1.0), ("Dot Color", "RGBA", W3),
                ("Dot Intensity", "FLOAT", 1.0), ("Fresnel Color", "RGBA", W3), ("Fresnel Scale", "FLOAT", 0.5),
                ("Fresnel Power", "FLOAT", 1.0), ("Line Highlight Color", "RGBA", W3), ("Line Highlight Range", "FLOAT", 0.2),
                ("Mask G Color", "RGBA", W3), ("Mask BG Color", "RGBA", W3), ("Mask Intensity", "FLOAT", 1.0),
                ("Base Scale", "VECTOR", ST1), ("Base Offset", "VECTOR", ST0), ("Noise Scale", "VECTOR", ST1),
                ("Noise Offset", "VECTOR", ST0), ("Noise Speed", "VECTOR", ST0), ("Noise Intensity", "FLOAT", 0.0),
                ("Mask 2 Scale", "VECTOR", ST1), ("Mask 2 Offset", "VECTOR", ST0), ("Mask 2 Speed", "VECTOR", ST0),
                ("Mask Scale", "VECTOR", ST1), ("Mask Offset", "VECTOR", ST0), ("Mask G Speed", "VECTOR", ST0),
                ("Mask B Speed", "VECTOR", ST0), ("Vertex Animation", "BOOLEAN", False)] + VERTEX_ANI
EFFIGY_WATER_UV = ("Base UV", "Distort UV", "Noise UV", "Mask 2 UV", "Mask G UV", "Mask B UV")
EFFIGY_WATER_MAPS = (("Base", "RGBA"), ("Base 2", "RGBA"), ("Noise", "RGBA"), ("Mask 2", "RGBA"), ("Mask G", "RGBA"),
                     ("Mask B", "RGBA"))
VA_AXES = (1, 3, 2)


def vertex_ani_group():
    g, gi, go, b = start("GI Vertex Ani")
    sock(g, "Vertex Ani Map", IN, CL)
    for n, t, d in VERTEX_ANI:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Displacement", OUT, V)
    G = gi.outputs
    b.new_frame("Vertex animation (VertexAni_4Tex, Monster_Effigy_Fire; object space): a = tex(UVk * tiling + t * speed).r, "
                "UV1 -> X, UV3 -> Y, UV2 -> Z (Blender axes: each set is the plane across its axis); offset = intensity * "
                "pos * (a + scale)", rows=7, color=(0.2, 0.2, 0.2))
    t = fx_time(b)
    sh = b.m("MULTIPLY", t, G["Vertex Ani Speed"])
    axes = []
    for k in VA_AXES:
        uvk = b.v("ADD", b.v("SCALE", b.new("ShaderNodeUVMap", "UV%d" % k, uv_map="UV%d" % k).outputs["UV"],
                                scale=G["Vertex Ani Tiling"]), b.xyz(sh, sh, 0.0))
        axes.append(b.sep(b.evaluate(G["Vertex Ani Map"], [("UV", "VECTOR", uvk)], [("Value", "RGBA")], "vertex ani %d" % k)["Value"])[0])
    b.new_frame("Offset: intensity * pos * (a + scale), object -> world", rows=6, color=(0.15, 0.2, 0.25))
    pos = b.new("ShaderNodeTexCoord").outputs["Object"]
    a = b.v("ADD", b.xyz(*axes), b.xyz(G["Vertex Scale"], G["Vertex Scale"], G["Vertex Scale"]))
    off = b.v("SCALE", b.v("MULTIPLY", pos, a), scale=G["Vertex Ani Intensity"])
    tw = b.new("ShaderNodeVectorTransform", "object -> world", vector_type="VECTOR", convert_from="OBJECT", convert_to="WORLD")
    b.put(tw.inputs["Vector"], off)
    link(g, tw.outputs["Vector"], "Displacement", go)
    finish(g, go, b)


def effigy_water_group():
    g, gi, go, b = start("GI Effigy Water")
    sock(g, "Effigy Maps", IN, CL)
    sock(g, "Vertex Ani Map", IN, CL)
    for n, t, d in EFFIGY_WATER:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Shader", OUT, S)
    sock(g, "Displacement", OUT, V)
    G = gi.outputs
    b.new_frame("Vertex animation (shared GI Vertex Ani)", rows=2, color=(0.2, 0.2, 0.2))
    va = b.group("GI Vertex Ani", Vertex__Ani__Map=G["Vertex Ani Map"])
    for n, t_, d in VERTEX_ANI:
        b.link(G[n], va.inputs[n])
    link(g, b.switch("VECTOR", G["Vertex Animation"], (0.0, 0.0, 0.0), va.outputs["Displacement"], "Vertex Animation"),
         "Displacement", go)
    b.new_frame("VertexAni_4Tex (unlit, opaque): UV0 * ST + t * speed; noise n = noise.r * 2 - 1; d = intensity * n * "
                "(1 - base.r); distorted base UV = uvB + (uvB - .5) * d", rows=8, color=(0.15, 0.2, 0.25))
    t = fx_time(b)
    uv = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]

    def st(p, speed=None):
        v = b.v("MULTIPLY_ADD", uv, G[p + " Scale"], G[p + " Offset"])
        return b.v("ADD", v, b.v("SCALE", G[speed], scale=t)) if speed else v
    uvb = st("Base")
    first = b.evaluate(G["Effigy Maps"], [("Base UV", "VECTOR", uvb), ("Noise UV", "VECTOR", st("Noise", "Noise Speed"))],
                       list(EFFIGY_WATER_MAPS), "base, noise")
    n = b.m("MULTIPLY_ADD", b.sep(first["Noise"])[0], 2.0, -1.0, label="signed noise")
    d = b.m("MULTIPLY", b.m("MULTIPLY", G["Noise Intensity"], n), b.m("SUBTRACT", 1.0, b.sep(first["Base"])[0]), label="d")
    uvb2 = b.v("MULTIPLY_ADD", b.v("SUBTRACT", uvb, (0.5, 0.5, 0.0)), b.xyz(d, d, 0.0), uvb, label="distorted base UV")
    uvk = st("Mask")
    mx = b.evaluate(G["Effigy Maps"], [("Distort UV", "VECTOR", uvb2), ("Mask 2 UV", "VECTOR", st("Mask 2", "Mask 2 Speed")),
                                       ("Mask G UV", "VECTOR", b.v("ADD", uvk, b.v("SCALE", G["Mask G Speed"], scale=t))),
                                       ("Mask B UV", "VECTOR", b.v("ADD", uvk, b.v("SCALE", G["Mask B Speed"], scale=t)))],
                    list(EFFIGY_WATER_MAPS), "effigy maps")
    b.new_frame("Colour: main + line * B.r + ring * B.g + dots * M2.b + fresnel; highlight step (hl * colour > range) adds "
                "1; lerp to mask colours by G (and G * B) * (1 - B.r)", rows=9, color=(0.25, 0.2, 0.12))
    br, bg, _ = b.sep(mx["Base 2"])
    _, m2g, m2b = b.sep(mx["Mask 2"])
    geo = b.new("ShaderNodeNewGeometry")
    fr = b.m("MULTIPLY", G["Fresnel Scale"], b.m("POWER", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, b.v("DOT_PRODUCT", geo.outputs["Incoming"],
                                                                                                   geo.outputs["Normal"])), 1e-4),
                                                 G["Fresnel Power"]), label="fresnel")
    c = b.v("ADD", G["Main Color"], b.v("SCALE", G["Line Color"], scale=b.m("MULTIPLY", G["Line Intensity"], br)))
    c = b.v("ADD", c, b.v("SCALE", G["Ring Color"], scale=b.m("MULTIPLY", G["Ring Intensity"], bg)))
    c = b.v("ADD", c, b.v("SCALE", G["Dot Color"], scale=b.m("MULTIPLY", G["Dot Intensity"], m2b)))
    c = b.v("ADD", c, b.v("SCALE", G["Fresnel Color"], scale=fr))
    hl = b.m("MULTIPLY", b.m("MULTIPLY_ADD", br, 2.0, -1.0), m2g, label="hl")
    hx, hy, hz = b.sepxyz(b.v("SCALE", G["Line Highlight Color"], scale=hl))
    c = b.v("ADD", c, b.xyz(*[b.m("GREATER_THAN", h, G["Line Highlight Range"]) for h in (hx, hy, hz)]), label="highlight")
    mg = b.sep(mx["Mask G"])[1]
    mb = b.sep(mx["Mask B"])[2]
    inv = b.m("SUBTRACT", 1.0, br)
    c = b.mixc(b.sat(b.m("MULTIPLY", b.m("MULTIPLY", mg, G["Mask Intensity"]), inv)), c, G["Mask G Color"], "mask g")
    c = b.mixc(b.sat(b.m("MULTIPLY", b.m("MULTIPLY", mg, mb), inv)), c, G["Mask BG Color"], "mask bg")
    c = b.v("MULTIPLY", b.v("SCALE", c, scale=fx_bright(b)), fx_tint(b), label="live brightness and tint")
    em = b.new("ShaderNodeEmission")
    b.link(c, em.inputs["Color"])
    link(g, em.outputs[0], "Shader", go)
    finish(g, go, b)


def effigy_fire_group():
    g, gi, go, b = start("GI Effigy Fire")
    sock(g, "Effigy Maps", IN, CL)
    sock(g, "Vertex Ani Map", IN, CL)
    for n, t, d in EFFIGY_FIRE:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Shader", OUT, S)
    sock(g, "Displacement", OUT, V)
    G = gi.outputs
    b.new_frame("Vertex animation (shared GI Vertex Ani): UV1-3 noise scales the object-space position", rows=2,
                color=(0.2, 0.2, 0.2))
    va = b.group("GI Vertex Ani", Vertex__Ani__Map=G["Vertex Ani Map"])
    for n, t_, d in VERTEX_ANI:
        b.link(G[n], va.inputs[n])
    link(g, b.switch("VECTOR", G["Vertex Animation"], (0.0, 0.0, 0.0), va.outputs["Displacement"], "Vertex Animation"),
         "Displacement", go)
    t = fx_time(b)
    b.new_frame("Fragment: Nw = normalize(T*x + B*y + N*z), n.xy * intensity; reflection cube(V - 2(V.Nw)Nw) * scale * "
                "colour; lam = k * (L.Nw + 1); pulse = |sin(t * freq)| * max + min", rows=8, color=(0.15, 0.2, 0.25))
    uv = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    pre = b.evaluate(G["Effigy Maps"], [("UV", "VECTOR", uv)], list(EFFIGY_FIRE_MAPS), "effigy maps")
    geo = b.new("ShaderNodeNewGeometry")
    nn = geo.outputs["Normal"]
    tg = b.new("ShaderNodeTangent", "UV0 tangent", direction_type="UV_MAP", uv_map="UV0").outputs["Tangent"]
    bt = b.v("CROSS_PRODUCT", nn, tg)
    nx, ny, nz = b.sep(pre["Normal"])
    nx = b.m("MULTIPLY", b.m("MULTIPLY_ADD", nx, 2.0, -1.0), G["Normal Intensity"])
    ny = b.m("MULTIPLY", b.m("MULTIPLY_ADD", ny, 2.0, -1.0), G["Normal Intensity"])
    nw = b.v("NORMALIZE", b.v("ADD", b.v("ADD", b.v("SCALE", tg, scale=nx), b.v("SCALE", bt, scale=ny)),
                              b.v("SCALE", nn, scale=b.m("MULTIPLY_ADD", nz, 2.0, -1.0))))
    sun = b.v("NORMALIZE", b.group("GI Sun Dir", "Light direction").outputs["Dir"])
    lam = b.m("MULTIPLY", G["Scale And Offset"], b.m("ADD", b.v("DOT_PRODUCT", sun, nw), 1.0), label="lam")
    cube = b.switch("RGBA", G["Has Cube Map"], WHITE, pre["Cube"], "Has Cube Map")
    rf = b.v("SCALE", b.v("MULTIPLY", cube, G["Reflect Color"]), scale=G["Reflect Scale"])
    p = b.m("MULTIPLY_ADD", b.m("ABSOLUTE", b.m("SINE", b.m("MULTIPLY", t, G["Frequency"]))), G["Frequency Max"],
            G["Frequency Min"], label="pulse")
    b.new_frame("Colour: A = colour * base.r * brightness; e = sat(scale * (A.r * base.g * pulse)^power); lerp(A * lam, "
                "lerp(dark, emission, e), e) + (1 - base.g) * reflection + pattern colour * pattern[channel]", rows=8,
                color=(0.25, 0.2, 0.12))
    br, bg, _ = b.sep(pre["Base"])
    a_c = b.v("SCALE", G["Main Tex Color"], scale=b.m("MULTIPLY", br, G["Brightness"]))
    e = b.sat(b.m("MULTIPLY", G["Emission Scale"], b.m("POWER", b.m("MAXIMUM", b.m("MULTIPLY", b.m("MULTIPLY", b.sep(a_c)[0], bg), p),
                                                                      1e-4), G["Emission Power"])))
    ce = b.mixc(e, b.v("SCALE", a_c, scale=lam), b.mixc(e, G["Emission Color Dark"], G["Emission Color"], "emission"), "lit / emission")
    pat = channel(b, pre["Pattern"], pre["Pattern Alpha"], G["Pattern Channel"])
    c = b.v("ADD", b.v("ADD", ce, b.v("SCALE", rf, scale=b.m("SUBTRACT", 1.0, bg))), b.v("SCALE", G["Pattern Color"], scale=pat))
    c = b.v("MULTIPLY", b.v("SCALE", c, scale=fx_bright(b)), fx_tint(b), label="live brightness and tint")
    em = b.new("ShaderNodeEmission")
    b.link(c, em.inputs["Color"])
    link(g, em.outputs[0], "Shader", go)
    finish(g, go, b)


PALETTE = [("Palette Noise Scale", "VECTOR", ST1), ("Palette Noise Offset", "VECTOR", ST0),
           ("Palette Noise Speed", "VECTOR", ST0), ("Noise Flip U", "BOOLEAN", False), ("Noise Flip V", "BOOLEAN", False),
           ("Noise Swap UV", "BOOLEAN", False), ("Mask Use UV1", "BOOLEAN", False), ("Emission Mask Scale", "VECTOR", ST1),
           ("Emission Mask Offset", "VECTOR", ST0), ("Emission Mask Channel", "INT", 0), ("MainTex Noise Scale", "FLOAT", 0.0),
           ("Emission Noise Scale", "FLOAT", 0.0), ("Palette Use UV1", "BOOLEAN", True), ("Palette Scale UV", "VECTOR", ST1),
           ("Palette Offset UV", "VECTOR", ST0), ("Palette Speed", "VECTOR", ST0), ("Palette Channel", "INT", 0),
           ("Palette Color", "RGBA", (1.0, 1.0, 1.0)), ("Palette Strength", "FLOAT", 0.0), ("Palette Mode", "INT", 0),
           ("Palette Lerp Color", "RGBA", W3), ("Palette Lerp Alpha", "FLOAT", 1.0), ("Palette Lerp Channel", "INT", 2),
           ("Palette Pattern Color", "RGBA", W3), ("Palette Pattern Alpha", "FLOAT", 1.0),
           ("Palette Pattern Channel", "INT", 1), ("Palette Pattern Noise", "FLOAT", 0.0)]
PALETTE_MAPS = (("Noise", "RGBA"), ("Mask", "RGBA"), ("Mask Alpha", "FLOAT"), ("Palette", "RGBA"), ("Palette Alpha", "FLOAT"))


def palette_group():
    g, gi, go, b = start("GI Palette")
    sock(g, "Palette Emission", IN, BO, False)
    sock(g, "Palette Noise", IN, CL)
    sock(g, "Palette Maps", IN, CL)
    for n, t, d in PALETTE:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Emission", OUT, C)
    sock(g, "Post Add", OUT, C)
    G = gi.outputs
    b.new_frame("Monster_Regisvine_Fire noise: n = noise(FLIP(uv1 * ST + t * speed)).r (always UV1); flips, swap",
                rows=6, color=(0.2, 0.2, 0.2))
    t = fx_time(b)
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    uv1 = b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"]
    nu, nv, _ = b.sepxyz(b.v("ADD", b.v("MULTIPLY_ADD", uv1, G["Palette Noise Scale"], G["Palette Noise Offset"]),
                             b.v("SCALE", G["Palette Noise Speed"], scale=t)))
    nu = b.mixf(G["Noise Flip U"], nu, b.m("SUBTRACT", 1.0, nu))
    nv = b.mixf(G["Noise Flip V"], nv, b.m("SUBTRACT", 1.0, nv))
    nuv = b.mixv(G["Noise Swap UV"], b.xyz(nu, nv, 0.0), b.xyz(nv, nu, 0.0), "swap UV")
    n = b.sep(b.evaluate(G["Palette Noise"], [("Noise UV", "VECTOR", nuv)], [("Noise", "RGBA")], "palette noise")["Noise"])[0]
    b.new_frame("Mask m0 = mask(uvE).a; mask channel at uvE + m0 * mainNoise * n; palette at (UV1/UV0) * ST + t * speed + "
                "m0 * emissionNoise * n; emission = colour * P * M * scale (unlit add)", rows=8, color=(0.25, 0.2, 0.12))
    uve = b.v("MULTIPLY_ADD", b.mixv(G["Mask Use UV1"], uv0, uv1, "mask UV set"), G["Emission Mask Scale"], G["Emission Mask Offset"])
    mk0 = b.evaluate(G["Palette Maps"], [("Mask UV", "VECTOR", uve)], list(PALETTE_MAPS), "mask")
    m0 = mk0["Mask Alpha"]
    d1 = b.m("MULTIPLY", b.m("MULTIPLY", m0, G["MainTex Noise Scale"]), n)
    d2 = b.m("MULTIPLY", b.m("MULTIPLY", m0, G["Emission Noise Scale"]), n)
    puv0 = b.v("ADD", b.v("MULTIPLY_ADD", b.mixv(G["Palette Use UV1"], uv0, uv1, "palette UV set"), G["Palette Scale UV"],
                          G["Palette Offset UV"]), b.v("SCALE", G["Palette Speed"], scale=t), label="palette UV")
    puv = b.v("ADD", puv0, b.xyz(d2, d2, 0.0))
    mx = b.evaluate(G["Palette Maps"], [("Mask UV", "VECTOR", b.v("ADD", uve, b.xyz(d1, d1, 0.0))), ("Palette UV", "VECTOR", puv)],
                    list(PALETTE_MAPS), "palette maps")
    m = channel(b, mx["Mask"], mx["Mask Alpha"], G["Emission Mask Channel"])
    p = channel(b, mx["Palette"], mx["Palette Alpha"], G["Palette Channel"])
    em = b.v("SCALE", G["Palette Color"], scale=b.m("MULTIPLY", b.m("MULTIPLY", p, m), b.m("MULTIPLY", G["Palette Strength"], fx_bright(b))))
    em = b.v("MULTIPLY", em, fx_tint(b), label="live tint")
    b.new_frame("Pattern mode (Furina_VerAnim): P = palette(uv * ST + t * speed + n * emissionNoise)[ch]; base = lerp(colour "
                "* scale, lerp colour, lm); c = lerp(P * base, lerp(pattern, lerp colour, lm), pm) * em, added to both "
                "G-buffer colours", rows=9, color=(0.2, 0.15, 0.25))
    em_m = channel(b, mk0["Mask"], m0, G["Emission Mask Channel"])
    lm = b.m("MULTIPLY", channel(b, mk0["Mask"], m0, G["Palette Lerp Channel"]), G["Palette Lerp Alpha"], label="lm")
    dn = b.m("MULTIPLY", n, G["Emission Noise Scale"])
    pn = b.m("MULTIPLY", b.m("MULTIPLY_ADD", n, 2.0, -1.0), G["Palette Pattern Noise"])
    px = b.evaluate(G["Palette Maps"], [("Mask UV", "VECTOR", b.v("ADD", uve, b.xyz(pn, pn, 0.0))),
                                        ("Palette UV", "VECTOR", b.v("ADD", puv0, b.xyz(dn, dn, 0.0)))], list(PALETTE_MAPS),
                    "pattern maps")
    pp = channel(b, px["Palette"], px["Palette Alpha"], G["Palette Channel"])
    pm = b.m("MULTIPLY", channel(b, px["Mask"], px["Mask Alpha"], G["Palette Pattern Channel"]), G["Palette Pattern Alpha"], label="pm")
    base = b.mixc(lm, b.v("SCALE", G["Palette Color"], scale=G["Palette Strength"]), G["Palette Lerp Color"], "base")
    pc = b.mixc(lm, G["Palette Pattern Color"], G["Palette Lerp Color"], "pattern colour")
    pat = b.mixc(pm, b.v("SCALE", base, scale=pp), pc, "pattern")
    pat = b.v("MULTIPLY", b.v("SCALE", pat, scale=b.m("MULTIPLY", em_m, fx_bright(b))), fx_tint(b), label="live tint")
    on = G["Palette Emission"]
    link(g, b.switch("RGBA", on, BLACK, b.index_switch("RGBA", G["Palette Mode"], [em, BLACK], "Palette Mode"), "Palette Emission"),
         "Emission", go)
    link(g, b.switch("RGBA", on, BLACK, b.index_switch("RGBA", G["Palette Mode"], [BLACK, pat], "Palette Mode"), "Palette Emission"),
         "Post Add", go)
    finish(g, go, b)


FADE = [("Distance Fade", "BOOLEAN", False), ("Fade Distance", "FLOAT", 2.0), ("Fade Offset", "FLOAT", 0.0),
        ("Fade Invert", "BOOLEAN", False), ("Fade Two Way", "BOOLEAN", False), ("Fade Distance Two Way", "FLOAT", 1000.0),
        ("Fade Offset Two Way", "FLOAT", 0.0)]


def distance_fade(b, G):
    d = b.new("ShaderNodeCameraData", "Camera").outputs["View Z Depth"]
    f1 = b.sat(b.m("DIVIDE", b.m("SUBTRACT", d, G["Fade Offset"]), b.m("MAXIMUM", G["Fade Distance"], 1e-5)))
    f2 = b.sat(b.m("DIVIDE", b.m("SUBTRACT", d, G["Fade Offset Two Way"]), b.m("MAXIMUM", G["Fade Distance Two Way"], 1e-5)))
    fd = b.switch("FLOAT", G["Fade Invert"], b.m("SUBTRACT", 1.0, f1), f1, "invert")
    fd = b.switch("FLOAT", G["Fade Two Way"], fd, b.m("MINIMUM", fd, b.m("SUBTRACT", 1.0, f2)), "two way")
    return b.switch("FLOAT", G["Distance Fade"], 1.0, fd, "Distance Fade")


DISSOLVE = [("Use Noise", "BOOLEAN", False), ("Noise On Base", "BOOLEAN", False), ("Use Mask", "BOOLEAN", False),
            ("Noise Scale", "VECTOR", ST1), ("Noise Offset UV", "VECTOR", ST0), ("Noise Speed", "VECTOR", ST0),
            ("Noise Channel", "INT", 0), ("Noise Offset", "FLOAT", 0.0), ("Noise Brightness", "FLOAT", 0.0),
            ("Base Scale", "VECTOR", ST1), ("Base Offset", "VECTOR", ST0), ("Base Speed", "VECTOR", ST0),
            ("Base Color Channel", "INT", 4), ("Base Alpha Channel", "INT", 3), ("Lerp Color Dark", "RGBA", (1.0, 1.0, 1.0)),
            ("Lerp Color Light", "RGBA", (1.0, 1.0, 1.0)), ("Lerp Alpha Scaler", "FLOAT", 1.0),
            ("Dissolve Scale", "VECTOR", ST1), ("Dissolve Offset", "VECTOR", ST0), ("Dissolve Speed", "VECTOR", ST0),
            ("Dissolve Channel", "INT", 0), ("Alpha Edge Fade", "FLOAT", 1.0), ("Mask Scale", "VECTOR", ST1),
            ("Mask Offset", "VECTOR", ST0), ("Mask Speed", "VECTOR", ST0), ("Mask Channel", "INT", 0),
            ("Noise On Mask", "FLOAT", 0.0), ("Mask Gradient Offset", "FLOAT", 0.0), ("Mask Gradient Softness", "FLOAT", 1.0),
            ("Main Color", "RGBA", (1.0, 1.0, 1.0)), ("Main Color Alpha", "FLOAT", 1.0), ("Color Brightness", "FLOAT", 1.0),
            ("Alpha Brightness", "FLOAT", 1.0), ("Alpha", "FLOAT", 1.0), ("Day Color", "RGBA", (1.0, 1.0, 1.0)),
            ("Use Vertex Color", "BOOLEAN", True)] + FADE + [("Blend Mode", "INT", 0), ("Cull Front", "BOOLEAN", False)]
DISSOLVE_MAPS = (("Noise", "RGBA"), ("Noise Alpha", "FLOAT"), ("Base", "RGBA"), ("Base Alpha", "FLOAT"),
                 ("Dissolve", "RGBA"), ("Dissolve Alpha", "FLOAT"), ("Mask", "RGBA"), ("Mask Alpha", "FLOAT"))


def dissolve_group():
    g, gi, go, b = start("GI Particle Dissolve")
    sock(g, "Dissolve Maps", IN, CL)
    for n, t, d in DISSOLVE:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("Dissolve_4Texs_VertexAni_New (unlit, alpha blended): nd = (noise[ch] - offset) * brightness; base UV "
                "+ nd; dissolve UV + nd; mask UV + frac(t * speed) + nd * k", rows=7, color=(0.2, 0.2, 0.2))
    t = fx_time(b)
    uv = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]

    def st(p, speed):
        return b.v("ADD", b.v("MULTIPLY_ADD", uv, G[p + " Scale"], G[p + (" Offset UV" if p == "Noise" else " Offset")]), speed)
    nz = b.evaluate(G["Dissolve Maps"], [("Noise UV", "VECTOR", st("Noise", b.v("SCALE", G["Noise Speed"], scale=t)))],
                    list(DISSOLVE_MAPS), "noise")
    nd = b.m("MULTIPLY", b.m("SUBTRACT", channel(b, nz["Noise"], nz["Noise Alpha"], G["Noise Channel"]), G["Noise Offset"]),
             G["Noise Brightness"])
    nd = b.switch("FLOAT", G["Use Noise"], 0.0, nd, "_NOISETEXTOGGLE_ON")
    ndb = b.switch("FLOAT", G["Noise On Base"], 0.0, nd, "_NOISETEXTOGGLEONBASETEX_ON")
    mk_off = b.m("MULTIPLY", nd, G["Noise On Mask"])
    mx = b.evaluate(G["Dissolve Maps"], [
        ("Base UV", "VECTOR", b.v("ADD", st("Base", b.v("SCALE", G["Base Speed"], scale=t)), b.xyz(ndb, ndb, 0.0))),
        ("Dissolve UV", "VECTOR", b.v("ADD", st("Dissolve", b.v("SCALE", G["Dissolve Speed"], scale=t)), b.xyz(nd, nd, 0.0))),
        ("Mask UV", "VECTOR", b.v("ADD", st("Mask", b.v("FRACTION", b.v("SCALE", G["Mask Speed"], scale=t))), b.xyz(mk_off, mk_off, 0.0)))],
        list(DISSOLVE_MAPS), "dissolve maps")
    b.new_frame("col = base channel 4 ? base.rgb : lerp(dark, light, sat(scaler * base[ch])); aE = sat(fade * (base "
                "alpha[ch] * dissolve[ch] - (1 - vc.a * main.a))); mask gradient sat((m + offset) / softness)", rows=8,
                color=(0.25, 0.2, 0.12))
    cb = channel(b, mx["Base"], mx["Base Alpha"], G["Base Color Channel"])
    col = b.mixc(b.sat(b.m("MULTIPLY", G["Lerp Alpha Scaler"], cb)), G["Lerp Color Dark"], G["Lerp Color Light"], "lerp colour")
    col = b.mixc(b.m("COMPARE", G["Base Color Channel"], 4.0, 0.1), col, mx["Base"], "channel 4: base rgb")
    ab = b.mixf(b.m("COMPARE", G["Base Alpha Channel"], 4.0, 0.1), channel(b, mx["Base"], mx["Base Alpha"], G["Base Alpha Channel"]), 1.0)
    vcn = b.new("ShaderNodeVertexColor", "Vertex colour", layer_name="")
    vc = b.mixc(G["Use Vertex Color"], WHITE, b.powc(vcn.outputs["Color"], 1.0 / 2.2, "raw bytes"), "vertex colour")
    va = b.mixf(G["Use Vertex Color"], 1.0, vcn.outputs["Alpha"])
    dis = channel(b, mx["Dissolve"], mx["Dissolve Alpha"], G["Dissolve Channel"])
    ae = b.sat(b.m("MULTIPLY", G["Alpha Edge Fade"], b.m("SUBTRACT", b.m("MULTIPLY", ab, dis),
                                                         b.m("SUBTRACT", 1.0, b.m("MULTIPLY", va, G["Main Color Alpha"])))))
    mg = b.sat(b.m("DIVIDE", b.m("ADD", channel(b, mx["Mask"], mx["Mask Alpha"], G["Mask Channel"]), G["Mask Gradient Offset"]),
                   b.m("MAXIMUM", G["Mask Gradient Softness"], 1e-4)))
    mg = b.switch("FLOAT", G["Use Mask"], 1.0, mg, "_MASKTEXTOGGLE_ON")
    rgb = b.v("MULTIPLY", b.v("MULTIPLY", b.v("MULTIPLY", G["Main Color"], vc), col), G["Day Color"])
    rgb = b.v("MULTIPLY", b.v("SCALE", rgb, scale=b.m("MULTIPLY", G["Color Brightness"], fx_bright(b))), fx_tint(b))
    b.new_frame("Distance fade (Dissolve_4Texs_New, _ALPHAFADEDISTANCETOGGLE_ON): view depth ramps, inside the saturate",
                rows=6, color=(0.15, 0.2, 0.25))
    fd = distance_fade(b, G)
    alpha = b.m("MULTIPLY", b.m("MULTIPLY", G["Alpha"], b.sat(b.m("MULTIPLY", b.m("MULTIPLY", G["Alpha Brightness"], fd), ae))), mg,
                label="alpha")
    b.new_frame("Output: game blend mode and culling (GI Particle Blend)", rows=2, color=(0.2, 0.15, 0.25))
    pb = b.group("GI Particle Blend", Color=rgb, Alpha=alpha, Blend__Mode=G["Blend Mode"], Cull__Front=G["Cull Front"])
    link(g, pb.outputs["Shader"], "Shader", go)
    finish(g, go, b)


MASKSET = [("Mask Channel Order", "INT", 0), ("Mask Override", "BOOLEAN", False), ("Mask Override Channel", "INT", 0)]


def mask_weights_group():
    g, gi, go, b = start("GI Mask Weights")
    sock(g, "On", IN, BO, False)
    sock(g, "Material Mask", IN, C, BLACK)
    sock(g, "Material Mask Alpha", IN, F, 0.0)
    for k in range(2, 6):
        sock(g, "Use Material %d" % k, IN, F, 0.0)
    for n, t, d in MASKSET:
        sock(g, n, IN, SOCK[t], d)
    for k in range(2, 6):
        sock(g, "Mask %d" % k, OUT, F)
    G = gi.outputs
    b.new_frame("Material mask weights (MATERIAL_MASK): order 0 (LerpTex) m2..m5 = A, R, G, B, order 1 (MosterSlime) = R, G, "
                "B, A; override sets one channel to 1; m = use n x channel", rows=8, color=(0.15, 0.2, 0.25))
    mr, mg, mb = b.sep(G["Material Mask"], "material mask")
    ma = G["Material Mask Alpha"]
    for k, pair in zip(range(2, 6), ((ma, mr), (mr, mg), (mg, mb), (mb, ma))):
        ch = b.index_switch("FLOAT", G["Mask Channel Order"], list(pair), "channel order")
        ov = b.switch("FLOAT", G["Mask Override"], 0.0, b.m("COMPARE", G["Mask Override Channel"], float(k - 2), 0.1),
                      "Mask Override")
        ch = b.mixf(ov, ch, 1.0, "override m%d" % k)
        link(g, b.switch("FLOAT", G["On"], 0.0, b.m("MULTIPLY", G["Use Material %d" % k], ch), "m%d" % k), "Mask %d" % k, go)
    finish(g, go, b)


def extras_group():
    g, gi, go, b = start("GI Main Tex Extras")
    for n in EXTRAS_FEAT:
        sock(g, n, IN, BO, False)
    sock(g, "Main Tex", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Emission Scaler", IN, F, 1.0)
    for n, t, d in EXTRAS:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Material Mask IDs", IN, BO, False)
    sock(g, "Lerp Tex Ramp", IN, BO, False)
    sock(g, "Detail Color Mask", IN, BO, False)
    sock(g, "Lerp Maps", IN, CL)
    sock(g, "Detail Mask Map", IN, C, BLACK)
    sock(g, "Main Alpha", IN, F, 1.0)
    sock(g, "Material Mask", IN, C, BLACK)
    sock(g, "Material Mask Alpha", IN, F, 0.0)
    for k in range(2, 6):
        sock(g, "Use Material %d" % k, IN, F, 0.0)
    for n, t, d in MASKSET:
        sock(g, n, IN, SOCK[t], d)
    for n, t, d in LERP:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Main Tex", OUT, C)
    sock(g, "Emission Scaler", OUT, F)
    sock(g, "Mask Weights", OUT, BU)
    sock(g, "Main Alpha", OUT, F)
    G = gi.outputs
    b.new_frame("Material mask weights (shared GI Mask Weights: channel order LerpTex A, R, G, B or MosterSlime R, G, B, A, "
                "override)", rows=3, color=(0.15, 0.2, 0.25))
    mwg = b.group("GI Mask Weights", "mask weights")
    for n in ("Material Mask", "Material Mask Alpha") + tuple("Use Material %d" % k for k in range(2, 6)) + tuple(n for n, t, d in MASKSET):
        b.link(G[n], mwg.inputs[n])
    b.link(G["Material Mask IDs"], mwg.inputs["On"])
    mw = {k: mwg.outputs["Mask %d" % k] for k in range(2, 6)}
    link(g, b.bundle([("Mask %d" % k, "FLOAT", mw[k]) for k in range(2, 6)], "Mask Weights"), "Mask Weights", go)
    b.new_frame("Main Texture Tint (MAIN_TEX_COLORING_ON): overlay, D > .5 ? 1 - 2(1 - D)(1 - tint) : 2 D tint",
                rows=6, color=(0.25, 0.2, 0.15))
    ch = []
    for d, tn in zip(b.sep(G["Main Tex"]), b.sep(G["Main Tex Tint Color"])):
        hi = b.m("SUBTRACT", 1.0, b.m("MULTIPLY", b.m("MULTIPLY", b.m("SUBTRACT", 1.0, d), b.m("SUBTRACT", 1.0, tn)), 2.0))
        lo = b.m("MULTIPLY", b.m("MULTIPLY", d, tn), 2.0)
        ch.append(b.mixf(b.m("GREATER_THAN", d, 0.5), lo, hi))
    tinted = b.new("ShaderNodeCombineColor")
    for i, c in enumerate(ch):
        b.link(c, tinted.inputs[i])
    main = b.switch("RGBA", G["Main Tex Coloring"], G["Main Tex"], tinted.outputs[0], "Main Tex Coloring")
    b.new_frame("BaseLerpTex: lerp(_MainTex, _MainTex02, _LerpTex)", rows=3, color=(0.2, 0.15, 0.25))
    main = b.mixc(G["Lerp Tex"], main, G["Main Tex 02"], "lerp tex")
    b.new_frame("Lerp texture ramps (Monster_MachinaIustitia_LerpTex): D -> luminance; Tn = lerp(dark, light, texN(uv1 * "
                "ST.xy)[ch]); lerp to T2, T3 by global weights, then by dot(per-mask weights, m)", rows=9, color=(0.2, 0.15, 0.25))
    lum = b.v("DOT_PRODUCT", main, (0.0397, 0.4580, 0.0061), label="luminance (game weights)")
    x = b.mixc(G["Main Tex Luminance"], main, b.xyz(lum, lum, lum), "luminance")
    uv1 = b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"]
    lm = b.evaluate(G["Lerp Maps"], [("Tex 02 UV", "VECTOR", b.v("MULTIPLY", uv1, G["Lerp 02 Scale"])),
                                     ("Tex 03 UV", "VECTOR", b.v("MULTIPLY", uv1, G["Lerp 03 Scale"]))],
                    [("Tex 02", "RGBA"), ("Tex 02 Alpha", "FLOAT"), ("Tex 03", "RGBA"), ("Tex 03 Alpha", "FLOAT")], "lerp maps")
    tn = {}
    for k in ("02", "03"):
        c = channel(b, lm["Tex %s" % k], lm["Tex %s Alpha" % k], G["Lerp %s Channel" % k])
        tn[k] = b.mixc(c, G["Lerp %s Dark" % k], G["Lerp %s Light" % k], "T" + k)
    for k in ("02", "03"):
        x = b.mixc(G["Global Lerp %s" % k], x, tn[k], "global " + k)
    for k in ("02", "03"):
        w = None
        for m in range(2, 6):
            term = b.m("MULTIPLY", G["Lerp %s Mask %d" % (k, m)], mw[m])
            w = term if w is None else b.m("ADD", w, term)
        x = b.mixc(b.sat(w), x, tn[k], "per mask " + k)
    main = b.switch("RGBA", G["Lerp Tex Ramp"], main, x, "Lerp Tex Ramp")
    b.new_frame("Detail colour mask (_UseDetailColorMask): lerp the colour and alpha to the R, G, B colours by the mask "
                "channels, in that order (alpha feeds the emission mask)", rows=7, color=(0.25, 0.2, 0.15))
    dr, dg, db = b.sep(G["Detail Mask Map"], "detail mask")
    dc, da = main, G["Main Alpha"]
    for ch, k in ((dr, "R"), (dg, "G"), (db, "B")):
        dc = b.mixc(ch, dc, G["Detail %s Color" % k], "detail " + k)
        da = b.mixf(ch, da, G["Detail %s Alpha" % k], "alpha " + k)
    link(g, b.switch("RGBA", G["Detail Color Mask"], main, dc, "Detail Color Mask"), "Main Tex", go)
    link(g, b.switch("FLOAT", G["Detail Color Mask"], G["Main Alpha"], da, "Detail Color Mask"), "Main Alpha", go)
    b.new_frame("Emission pulse (Character_Emission_Pulsing): min + (max - min) * (1 + sin(t * freq)) / 2 scales "
                "the emission", rows=5, color=(0.25, 0.15, 0.15))
    t = fx_time(b)
    p = b.m("MULTIPLY_ADD", b.m("MULTIPLY", b.m("ADD", b.m("SINE", b.m("MULTIPLY", t, G["Pulse Frequency"])), 1.0), 0.5),
            b.m("SUBTRACT", G["Pulse Max"], G["Pulse Min"]), G["Pulse Min"], label="pulse")
    link(g, b.switch("FLOAT", G["Emission Pulsing"], G["Emission Scaler"], b.m("MULTIPLY", G["Emission Scaler"], p),
                     "Emission Pulsing"), "Emission Scaler", go)
    finish(g, go, b)


def slime_group():
    g, gi, go, b = start("GI Slime")
    for n in SLIME_FEAT:
        sock(g, n, IN, BO, False)
    sock(g, "Slime Noise", IN, CL)
    sock(g, "Slime Maps", IN, CL)
    sock(g, "Main Tex", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Main Alpha", IN, F, 1.0)
    sock(g, "Main Tex Alpha Use", IN, F, 0.0)
    sock(g, "Normal", IN, V)
    for n, t, d in SLIME:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Main Tex", OUT, C)
    sock(g, "Emission", OUT, C)
    G = gi.outputs
    b.new_frame("Time, slime UV (Slime_*: uv0 * _MainTex_ST; Uber: raw uv0), view, N.V, object Z (Unity object z = "
                "Blender local -Y)", rows=7, color=(0.2, 0.2, 0.2))
    t = fx_time(b)
    uv = b.v("MULTIPLY_ADD", b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"], G["Slime UV Scale"],
             G["Slime UV Offset"], label="slime uvM")
    geo = b.new("ShaderNodeNewGeometry")
    vw = geo.outputs["Incoming"]
    ndv = b.v("DOT_PRODUCT", G["Normal"], vw)
    f = b.m("MAXIMUM", b.m("SUBTRACT", 1.0, ndv), 1e-4, label="f = 1 - N.V")
    f5 = b.m("MAXIMUM", b.m("POWER", f, 5.0), 1e-4, label="f5")
    oz = b.m("MULTIPLY", b.sepxyz(b.new("ShaderNodeTexCoord").outputs["Object"])[1], -1.0, label="unity object z")

    def st(scale, off, speed):
        return b.v("ADD", b.v("MULTIPLY_ADD", uv, G[scale], G[off]), b.v("SCALE", speed, scale=t))

    b.new_frame("Flow (Slime_Fire, Monster_Water_Silme): n = (noise1.r + noise2.r + _NoiseOffset) * _NoiseBrightness; "
                "h = sat((1 - z)^power - range)", rows=8, color=(0.15, 0.2, 0.25))
    nz = b.evaluate(G["Slime Noise"], [("Noise 1 UV", "VECTOR", st("Noise 1 Scale", "Noise 1 Offset", G["Noise 1 Speed"])),
                                       ("Noise 2 UV", "VECTOR", st("Noise 2 Scale", "Noise 2 Offset", G["Noise 2 Speed"]))],
                    list(SLIME_NOISE), "slime noise")
    n = b.m("MULTIPLY", b.m("ADD", b.m("ADD", b.sep(nz["Noise 1"])[0], b.sep(nz["Noise 2"])[0]), G["Noise Offset"]),
            G["Noise Brightness"], label="n")
    h = b.sat(b.m("SUBTRACT", b.m("POWER", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, oz), 1e-4), G["Noise Mask Power"]),
                  G["Noise Mask Range"]))
    nh = b.m("MULTIPLY", n, h, label="n * h")
    nsh = b.m("MULTIPLY", nh, G["Noise Brightness Scale"], label="n * scale * h")
    duv = b.v("ADD", uv, b.xyz(nh, nh, 0.0), label="distorted albedo UV")

    def muv(scale, off, speed):
        s = b.m("MULTIPLY_ADD", G[speed], t, nsh)
        return b.v("ADD", b.v("MULTIPLY_ADD", uv, G[scale], G[off]), b.xyz(s, s, 0.0))

    b.new_frame("Ice (Slime_Ice, Monster_Ice_Silme) UVs: Nw = T*nT.x + B*nT.y + N*nT.z, bump parallax "
                "uv + normalize(Vts).xy * (height - 1) * .1, reflection reflect(-V, Nw)", rows=8, color=(0.2, 0.15, 0.25))
    tg = b.new("ShaderNodeTangent", "UV0 tangent", direction_type="UV_MAP", uv_map="UV0").outputs["Tangent"]
    bt = b.v("CROSS_PRODUCT", G["Normal"], tg, label="bitangent")
    vts = b.v("NORMALIZE", b.xyz(b.v("DOT_PRODUCT", tg, vw), b.v("DOT_PRODUCT", bt, vw), ndv))
    buv = b.v("ADD", b.v("MULTIPLY_ADD", uv, G["Ice Bump Scale"], G["Ice Bump Offset"]),
              b.v("SCALE", vts, scale=b.m("MULTIPLY", b.m("SUBTRACT", G["Bump Offset Height"], 1.0), 0.1)), label="bump UV")
    nuv = b.v("MULTIPLY_ADD", uv, G["Ice Normal Scale"], G["Ice Normal Offset"])
    mxs = b.evaluate(G["Slime Maps"], [("Albedo UV", "VECTOR", duv),
                                       ("Mask 1 UV", "VECTOR", muv("Mask 1 Scale", "Mask 1 Offset", "Mask 1 Speed")),
                                       ("Mask 2 UV", "VECTOR", muv("Mask 2 Scale", "Mask 2 Offset", "Mask 2 Speed")),
                                       ("Normal UV", "VECTOR", nuv), ("Bump UV", "VECTOR", buv),
                                       ("Ice Mask UV", "VECTOR", b.v("MULTIPLY_ADD", uv, G["Ice Mask Scale"], G["Ice Mask Offset"])),
                                       ("Pattern UV", "VECTOR", b.v("MULTIPLY_ADD", uv, G["Ice Pattern Scale"], G["Ice Pattern Offset"])),
                                       ("Electric UV", "VECTOR", st("Electric Mask Scale", "Electric Mask Offset", G["Electric Mask Speed"]))],
                     list(SLIME_MAPS), "slime maps")
    b.new_frame("Flow glow: pulse * (m1 + m2) + albedo.r + f5^power; charge = colour * value * f5^clamp(1 - value, "
                ".2, 1); fire = lerp(charge, glow * _EmissiveColor, _OnFireStage)", rows=7, color=(0.25, 0.2, 0.12))
    dd = mxs["Albedo"]
    pulse = b.m("MULTIPLY_ADD", b.m("ADD", b.m("SINE", b.m("MULTIPLY", t, 1.5)), 1.0), 0.225, 0.3, label="pulse")
    glow = b.m("ADD", b.m("MULTIPLY_ADD", pulse, b.m("ADD", b.sep(mxs["Mask 1"])[0], b.sep(mxs["Mask 2"])[0]),
                          b.sep(dd)[0]), b.m("POWER", f5, G["Emissive Fresnel Power"]), label="glow")
    cv = G["Charge Value"]
    charge = b.v("SCALE", G["Charge Color"], scale=b.m("MULTIPLY", cv, b.m("POWER", f5, b.m("MINIMUM", b.m("MAXIMUM",
                                                                                             b.m("SUBTRACT", 1.0, cv), 0.2), 1.0))))
    fire = b.mixc(G["On Fire Stage"], charge, b.v("SCALE", G["Emissive Color"], scale=glow), "fire")
    fire = b.switch("RGBA", G["Slime Flow"], BLACK, fire, "Slime Flow")
    b.new_frame("Electric (Slime_Electric, Monster_Electric_Silme): mask colour * brightness * mask.r * alpha, added "
                "to the alpha-emission colour (only with _MainTexAlphaUse = 2)", rows=5, color=(0.2, 0.22, 0.12))
    em_on = b.m("COMPARE", G["Main Tex Alpha Use"], 2.0, 0.1)
    ek = b.m("MULTIPLY", b.m("MULTIPLY", b.sep(mxs["Electric Mask"])[0], b.m("MULTIPLY", G["Main Alpha"], G["Main Alpha"])),
             b.m("MULTIPLY", G["Electric Mask Brightness"], em_on))
    elec = b.switch("RGBA", G["Slime Electric"], BLACK, b.v("SCALE", G["Electric Mask Color"], scale=ek), "Slime Electric")
    b.new_frame("Ice colour: lerp(dark, light, bump.r * k), cube by mask, + pattern1 * P.r, lerp to pattern2 by P.g, "
                "* brightness + (scale * f)^power * highlight", rows=9, color=(0.2, 0.15, 0.25))
    nr, ng, nb = b.sep(mxs["Normal"])
    nt = b.v("MULTIPLY", b.v("MULTIPLY_ADD", b.xyz(nr, ng, nb), (2.0, 2.0, 2.0), (-1.0, -1.0, -1.0)), G["Ice Normal Intensity"])
    ntx, nty, ntz = b.sepxyz(nt)
    nw = b.v("ADD", b.v("ADD", b.v("SCALE", tg, scale=ntx), b.v("SCALE", bt, scale=nty)),
             b.v("SCALE", G["Normal"], scale=ntz), label="ice normal Nw")
    fi = b.m("MAXIMUM", b.m("SUBTRACT", 1.0, b.v("DOT_PRODUCT", nw, vw)), 1e-4)
    c = b.mixc(b.m("MULTIPLY", b.sep(mxs["Bump"])[0], G["Bump Tex Intensity"]), G["Ice Dark Color"], G["Ice Light Color"], "dark / light")
    mi = b.m("MULTIPLY", b.sep(mxs["Ice Mask"])[0], G["Cube Map Intensity"])
    mi = b.switch("FLOAT", G["Ice Mask Saturate"], mi, b.sat(mi), "Uber: saturate")
    cube = b.mixc(mi, c, b.v("SCALE", mxs["Cube"], scale=G["Cube Map Brightness"]), "cube reflection")
    c = b.switch("RGBA", G["Has Cube Map"], c, cube, "Has Cube Map")
    pr, pg, _ = b.sep(mxs["Pattern"])
    c = b.mixc(pg, b.v("ADD", c, b.v("SCALE", G["Pattern Color 1"], scale=pr)), G["Pattern Color 2"], "pattern")
    hl = b.v("SCALE", G["Ice Highlight Color"], scale=b.m("POWER", b.m("MAXIMUM", b.m("MULTIPLY", G["Ice Fresnel Scale"], fi), 1e-4),
                                                          G["Ice Fresnel Power"]))
    cice = b.v("ADD", b.v("SCALE", c, scale=G["Ice Brightness"]), hl, label="ice albedo")
    b.new_frame("Out: albedo (flow: distorted texture, ice: ice colour, else the texture); unlit slime emission with "
                "the live Effects brightness / tint", rows=4, color=(0.25, 0.2, 0.15))
    main = b.switch("RGBA", G["Slime Flow"], G["Main Tex"], dd, "Slime Flow")
    main = b.switch("RGBA", G["Slime Ice"], main, cice, "Slime Ice")
    link(g, main, "Main Tex", go)
    emis = b.v("SCALE", b.v("MULTIPLY", b.v("ADD", fire, elec), fx_tint(b)), scale=fx_bright(b), label="slime emission")
    link(g, emis, "Emission", go)
    finish(g, go, b)


LAVA = [("Normal Swap UV", "BOOLEAN", True), ("Normal Tiling", "VECTOR", (0.0, 0.5, 0.0)),
        ("Normal Offset", "VECTOR", (0.2, 0.0, 0.0)), ("Normal Speed", "VECTOR", (0.04, 0.05, 0.04)),
        ("Normal Sharpness", "FLOAT", 1.0), ("Normal Strength", "FLOAT", 0.329),
        ("Top Channel", "INT", 2), ("Top Tiling", "VECTOR", (0.4, 0.4, 0.45)), ("Top Offset", "VECTOR", (0.0, 0.39, 0.0)),
        ("Top Speed", "VECTOR", (0.1, 0.02, 0.1)), ("Top Sharpness", "FLOAT", 2.0), ("Top Skip Y", "BOOLEAN", True),
        ("Top Distort", "FLOAT", 0.1), ("Top Color", "RGBA", (1.0, 1.0, 1.0)), ("Top Alpha", "FLOAT", 1.0),
        ("Top Range", "FLOAT", 0.09), ("Top Edge Fade", "FLOAT", 0.07),
        ("Bottom Channel", "INT", 1), ("Bottom Tiling", "VECTOR", (0.4, 0.4, 0.45)),
        ("Bottom Offset", "VECTOR", (1.0, 0.0, 0.0)), ("Bottom Speed", "VECTOR", (0.1, 0.05, 0.1)),
        ("Bottom Sharpness", "FLOAT", 3.0), ("Bottom Distort", "FLOAT", 0.0), ("Bottom Color", "RGBA", (1.0, 1.0, 1.0)),
        ("Matcap Channel", "INT", 3), ("Matcap Tiling", "FLOAT", 0.88), ("Matcap Color", "RGBA", (1.0, 1.0, 1.0)),
        ("Height Color", "RGBA", (1.0, 1.0, 1.0)), ("Height Range", "FLOAT", 0.7), ("Height Edge Fade", "FLOAT", 0.5),
        ("Height Offset", "FLOAT", 0.0), ("Rim Color", "RGBA", (1.0, 1.0, 1.0)), ("Rim Strength", "FLOAT", 0.0),
        ("Rim Range", "FLOAT", 0.3), ("Rim Edge Fade", "FLOAT", 0.5), ("Disturb Mask Channel", "INT", 3),
        ("Disturb Mask Scale", "FLOAT", 0.0)]
LAVA_FEAT = ("Lava Normal", "Lava Top", "Lava Top Ramp", "Lava Bottom", "Lava Bottom Ramp", "Lava Matcap",
             "Lava Height Color", "Lava Rim", "Lava Disturb Mask", "Lava Flow Tangent")
LAVA_MAPS = ("Top", "Bottom", "Normal", "Matcap", "Top Ramp", "Bottom Ramp", "Disturb")


def triplanar_group():
    g, gi, go, b = start("GI Triplanar")
    sock(g, "Sample", IN, CL)
    for n, d in (("Position", None), ("Normal", None), ("Tiling", (1.0, 1.0, 1.0)), ("Offset", None), ("Speed", None)):
        sock(g, n, IN, V, d)
    for n, d in (("Sharpness", 1.0), ("Distort", 0.0), ("Flow", 0.0), ("Skip Y", 0.0), ("Time", 0.0)):
        sock(g, n, IN, F, d)
    sock(g, "Swap UV", IN, BO, False)
    sock(g, "Color", OUT, C)
    sock(g, "Alpha", OUT, F)
    G = gi.outputs
    b.new_frame("Game triplanar: c = P * tiling + offset + flow * distort, t = frac(speed * time), s = sign(N); "
                "X (c.z s.x + t.z, c.y + t.y), Y (c.x s.y + t.x, c.z + t.z), Z (-c.x s.z + t.x, c.y + t.y); "
                "swap: X (c.y s.x + t.z, c.z + t.y), Y (c.z s.y + t.x, c.x + t.z)", rows=10, color=(0.15, 0.2, 0.25))
    c = b.v("ADD", b.v("MULTIPLY_ADD", G["Position"], G["Tiling"], G["Offset"]),
            b.xyz(*[b.m("MULTIPLY", G["Flow"], G["Distort"])] * 3), label="c")
    f = b.v("FRACTION", b.v("SCALE", G["Speed"], scale=G["Time"]), label="t")
    s = b.v("SIGN", G["Normal"])
    cx, cy, cz = b.sepxyz(c)
    fx, fy, fz = b.sepxyz(f)
    sx, sy, sz = b.sepxyz(s)
    uvx = b.mixv(G["Swap UV"], b.xyz(b.m("MULTIPLY_ADD", cz, sx, fz), b.m("ADD", cy, fy), 0.0),
                 b.xyz(b.m("MULTIPLY_ADD", cy, sx, fz), b.m("ADD", cz, fy), 0.0), "X projection")
    uvy = b.mixv(G["Swap UV"], b.xyz(b.m("MULTIPLY_ADD", cx, sy, fx), b.m("ADD", cz, fz), 0.0),
                 b.xyz(b.m("MULTIPLY_ADD", cz, sy, fx), b.m("ADD", cx, fz), 0.0), "Y projection")
    uvz = b.xyz(b.m("MULTIPLY_ADD", b.m("MULTIPLY", cx, -1.0), sz, fx), b.m("ADD", cy, fy), 0.0, label="Z projection")
    b.new_frame("Weights |N|^sharpness / sum (Y weight times 1 - skip Y), three samples blended", rows=8,
                color=(0.25, 0.2, 0.12))
    a = b.v("POWER", b.v("ABSOLUTE", G["Normal"]), b.xyz(G["Sharpness"], G["Sharpness"], G["Sharpness"]))
    w = b.v("DIVIDE", a, b.xyz(*[b.m("MAXIMUM", b.v("DOT_PRODUCT", a, (1.0, 1.0, 1.0)), 1e-6)] * 3))
    w = b.v("MULTIPLY", w, b.xyz(1.0, b.m("SUBTRACT", 1.0, G["Skip Y"]), 1.0))
    wx, wy, wz = b.sepxyz(w)
    col, alpha = None, None
    for uv, wk in ((uvx, wx), (uvy, wy), (uvz, wz)):
        smp = b.evaluate(G["Sample"], [("UV", "VECTOR", uv)], [("Color", "RGBA"), ("Alpha", "FLOAT")], "sample")
        cc = b.v("SCALE", smp["Color"], scale=wk)
        aa = b.m("MULTIPLY", smp["Alpha"], wk)
        col = cc if col is None else b.v("ADD", col, cc)
        alpha = aa if alpha is None else b.m("ADD", alpha, aa)
    link(g, col, "Color", go)
    link(g, alpha, "Alpha", go)
    finish(g, go, b)


def lava_group():
    g, gi, go, b = start("GI Lava")
    sock(g, "Lava Maps", IN, CL)
    for n in LAVA_FEAT:
        sock(g, n, IN, BO, n in ("Lava Top", "Lava Bottom"))
    for n, t, d in LAVA:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Shader", OUT, S)
    sock(g, "Color", OUT, C)
    G = gi.outputs
    b.new_frame("Game space: P = world pos - object origin, N = normal, both in Unity axes (x, y, z) = (-X, Z, -Y)",
                rows=8, color=(0.2, 0.2, 0.2))
    geo = b.new("ShaderNodeNewGeometry")
    oi = b.new("ShaderNodeObjectInfo")
    t = fx_time(b)
    flip = (-1.0, -1.0, 1.0)

    def unity(v):
        x, y, z = b.sepxyz(v)
        return b.xyz(b.m("MULTIPLY", x, -1.0), z, b.m("MULTIPLY", y, -1.0))

    P = unity(b.v("SUBTRACT", geo.outputs["Position"], oi.outputs["Location"]))
    Ng = unity(geo.outputs["Normal"])

    def sampler(name):
        ci, co = b.closure([("UV", "VECTOR")], [("Color", "RGBA"), ("Alpha", "FLOAT")], name)
        smp = b.evaluate(G["Lava Maps"], [(name + " UV", "VECTOR", ci.outputs["UV"])],
                         [(name, "RGBA"), (name + " Alpha", "FLOAT")], name.lower() + " map")
        b.link(smp[name], co.inputs["Color"])
        b.link(smp[name + " Alpha"], co.inputs["Alpha"])
        return co.outputs[0]

    def tri(name, tiling, offset, speed, sharp, distort=0.0, flow=0.0, swap=False, skip_y=0.0):
        n = b.group("GI Triplanar", name + " triplanar", Sample=sampler(name), Position=P, Normal=Ng, Tiling=tiling,
                    Offset=offset, Speed=speed, Sharpness=sharp, Distort=distort, Flow=flow, Swap__UV=swap,
                    Skip__Y=skip_y, Time=t)
        r, gg, bb = b.sep(n.outputs["Color"])
        return [r, gg, bb, n.outputs["Alpha"]]

    def channel(px, ch):
        return b.index_switch("FLOAT", b.m("SUBTRACT", ch, 1.0), px, "channel (1 R, 2 G, 3 B, 4 A)")

    b.new_frame("Disturb mask (old Monster_Lava_Liquid): Dm = 1 - mask(UV0)[ch] (0-based), shifts the normal UVs by Dm * "
                "scale and cuts the top mask sat(s - Dm)", rows=6, color=(0.2, 0.15, 0.25))
    dsm = b.evaluate(G["Lava Maps"], [("Disturb UV", "VECTOR", b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"])],
                     [("Disturb", "RGBA"), ("Disturb Alpha", "FLOAT")], "disturb mask")
    dr, dg, db = b.sep(dsm["Disturb"])
    dm = b.m("SUBTRACT", 1.0, b.index_switch("FLOAT", G["Disturb Mask Channel"], [dr, dg, db, dsm["Disturb Alpha"]], "channel 0-based"))
    dm = b.switch("FLOAT", G["Lava Disturb Mask"], 0.0, dm, "Lava Disturb Mask")
    b.new_frame("Flow normal (triplanar fluid normal): F = n.r distorts the lava UVs; N = normalize(z * Ng + "
                "((2r-1) * strength, 0, (2g-1) * strength)); old shader: normalize(dx T + dy B + z N) (UV0 tangent)",
                rows=10, color=(0.15, 0.2, 0.25))
    on_n = G["Lava Normal"]
    nrm = tri("Normal", G["Normal Tiling"], G["Normal Offset"], G["Normal Speed"], G["Normal Sharpness"],
              G["Disturb Mask Scale"], dm, swap=G["Normal Swap UV"])
    fd = b.switch("FLOAT", on_n, 0.0, nrm[0], "Lava Normal")
    d = b.v("SCALE", b.v("MULTIPLY_ADD", b.xyz(nrm[0], 0.5, nrm[1]), (2.0, 0.0, 2.0), (-1.0, 0.0, -1.0)),
            scale=G["Normal Strength"], label="(dx, 0, dz)")
    zz = b.m("SQRT", b.m("SUBTRACT", 1.0, b.m("MINIMUM", b.v("DOT_PRODUCT", d, d), 1.0)))
    nu = b.v("NORMALIZE", b.v("MULTIPLY_ADD", Ng, b.xyz(zz, zz, zz), d))
    ux, uy, uz = b.sepxyz(nu)
    n_flow = b.v("MULTIPLY", b.xyz(ux, uz, uy), flip, label="flow normal back to Blender axes")
    dx, _, dz = b.sepxyz(d)
    tg = b.new("ShaderNodeTangent", "UV0 tangent", direction_type="UV_MAP", uv_map="UV0").outputs["Tangent"]
    gn = geo.outputs["Normal"]
    n_tan = b.v("NORMALIZE", b.v("ADD", b.v("ADD", b.v("SCALE", tg, scale=dx), b.v("SCALE", b.v("CROSS_PRODUCT", gn, tg), scale=dz)),
                                 b.v("SCALE", gn, scale=zz)), label="tangent-frame flow normal")
    n_flow = b.switch("VECTOR", G["Lava Flow Tangent"], n_flow, n_tan, "Lava Flow Tangent")
    N = b.switch("VECTOR", on_n, geo.outputs["Normal"], n_flow, "Lava Normal")
    b.new_frame("Bottom layer: triplanar lava, channel select, ramp(s) or s, times colour", rows=8, color=(0.25, 0.2, 0.12))
    bt = tri("Bottom", G["Bottom Tiling"], G["Bottom Offset"], G["Bottom Speed"], G["Bottom Sharpness"],
             G["Bottom Distort"], fd)

    sb = channel(bt, G["Bottom Channel"])
    rb = b.evaluate(G["Lava Maps"], [("Bottom Ramp UV", "VECTOR", b.xyz(sb, sb, 0.0))],
                    [("Bottom Ramp", "RGBA"), ("Bottom Ramp Alpha", "FLOAT")], "bottom ramp")["Bottom Ramp"]
    bcol = b.switch("RGBA", G["Lava Bottom Ramp"], b.xyz(sb, sb, sb), rb, "Lava Bottom Ramp")
    bottom = b.switch("RGBA", G["Lava Bottom"], BLACK, b.v("MULTIPLY", bcol, G["Bottom Color"]), "Lava Bottom")
    b.new_frame("Top layer (Y projection skipped when set) and mask: smooth(sat((s - (range - fade)) / 2fade)) * alpha",
                rows=10, color=(0.25, 0.15, 0.12))
    tt = tri("Top", G["Top Tiling"], G["Top Offset"], G["Top Speed"], G["Top Sharpness"], G["Top Distort"], fd,
             skip_y=b.switch("FLOAT", G["Top Skip Y"], 0.0, 1.0, "_LavaSkipNormalY"))
    st = channel(tt, G["Top Channel"])
    rt = b.evaluate(G["Lava Maps"], [("Top Ramp UV", "VECTOR", b.xyz(st, st, 0.0))],
                    [("Top Ramp", "RGBA"), ("Top Ramp Alpha", "FLOAT")], "top ramp")["Top Ramp"]
    tcol = b.v("MULTIPLY", b.switch("RGBA", G["Lava Top Ramp"], b.xyz(st, st, st), rt, "Lava Top Ramp"), G["Top Color"])
    m = b.sat(b.m("DIVIDE", b.m("SUBTRACT", b.sat(b.m("SUBTRACT", st, dm)), b.m("SUBTRACT", G["Top Range"], G["Top Edge Fade"])),
                  b.m("MAXIMUM", b.m("MULTIPLY", G["Top Edge Fade"], 2.0), 1e-5)))
    kl = b.m("MULTIPLY", b.smooth01(m), G["Top Alpha"])
    lava = b.switch("RGBA", G["Lava Top"], bottom, b.mixc(kl, bottom, tcol, "lerp(bottom, top, mask)"), "Lava Top")
    b.new_frame("Matcap (view-space flow normal), height colour band, rim colour", rows=10, color=(0.2, 0.15, 0.25))
    vn = b.new("ShaderNodeVectorTransform", "normal to camera", vector_type="NORMAL", convert_from="WORLD",
               convert_to="CAMERA")
    b.put(vn.inputs["Vector"], N)
    vx, vy, _ = b.sepxyz(b.v("NORMALIZE", vn.outputs[0]))
    half = b.m("MULTIPLY", G["Matcap Tiling"], 0.5)
    muv = b.xyz(b.m("MULTIPLY_ADD", vx, half, 0.5), b.m("MULTIPLY_ADD", vy, half, 0.5), 0.0)
    msm = b.evaluate(G["Lava Maps"], [("Matcap UV", "VECTOR", muv)], [("Matcap", "RGBA"), ("Matcap Alpha", "FLOAT")],
                     "matcap")
    mr, mg, mb = b.sep(msm["Matcap"])
    mc = channel([mr, mg, mb, msm["Matcap Alpha"]], G["Matcap Channel"])
    c1 = b.switch("RGBA", G["Lava Matcap"], lava, b.v("ADD", lava, b.v("SCALE", G["Matcap Color"], scale=mc)), "Lava Matcap")
    pz = b.sepxyz(geo.outputs["Position"])[2]
    oz = b.sepxyz(oi.outputs["Location"])[2]
    h = b.m("ABSOLUTE", b.m("SUBTRACT", pz, b.m("ADD", G["Height Offset"], oz)))
    kh = b.smooth01(b.m("DIVIDE", b.m("SUBTRACT", h, b.m("SUBTRACT", G["Height Range"], G["Height Edge Fade"])),
                        b.m("MAXIMUM", b.m("MULTIPLY", G["Height Edge Fade"], 2.0), 1e-5)))
    c2 = b.switch("RGBA", G["Lava Height Color"], c1, b.mixc(kh, G["Height Color"], c1, "height band"), "Lava Height Color")
    ndv = b.v("DOT_PRODUCT", N, geo.outputs["Incoming"])
    kr = b.m("MULTIPLY", b.smooth01(b.m("DIVIDE", b.m("SUBTRACT", b.m("ADD", G["Rim Range"], G["Rim Edge Fade"]), ndv),
                                        b.m("MAXIMUM", b.m("MULTIPLY", G["Rim Edge Fade"], 2.0), 1e-5))), G["Rim Strength"])
    c3 = b.switch("RGBA", G["Lava Rim"], c2, b.mixc(kr, c2, G["Rim Color"], "rim colour"), "Lava Rim")
    c3 = b.v("SCALE", b.v("MULTIPLY", c3, fx_tint(b)), scale=fx_bright(b), label="live brightness and tint")
    em = b.new("ShaderNodeEmission")
    b.link(c3, em.inputs["Color"])
    link(g, em.outputs[0], "Shader", go)
    link(g, c3, "Color", go)
    finish(g, go, b)


NECA = [("Transform Scale", "VECTOR", W3), ("Pattern Noise Tiling", "FLOAT", 1.0), ("Pattern Noise Speed", "FLOAT", 0.0),
        ("Pattern Noise Channel", "INT", 0), ("Pattern Noise Scale", "FLOAT", 0.0), ("Pattern Noise Offset", "FLOAT", 0.5),
        ("Pattern Scale", "VECTOR", ST1), ("Pattern Offset", "VECTOR", ST0), ("Pattern Channel", "INT", 0),
        ("Band Color High", "RGBA", K3), ("Band Color Low", "RGBA", W3), ("Band Color Mid", "RGBA", W3),
        ("Pattern Base Color", "RGBA", W3), ("Detail Scale", "VECTOR", ST1), ("Detail Offset", "VECTOR", ST0),
        ("Detail Speed", "VECTOR", ST0), ("Detail Channel", "INT", 0), ("Detail Blend", "INT", 0),
        ("Detail Brightness", "FLOAT", 1.0), ("Detail Contrast", "FLOAT", 1.0), ("Detail Color", "RGBA", W3),
        ("Detail Bottom UV1", "BOOLEAN", True), ("Detail Bottom Range", "FLOAT", 0.0),
        ("Detail Bottom Softness", "FLOAT", 0.001), ("Bottom UV1", "BOOLEAN", True), ("Bottom Color", "RGBA", W3),
        ("Bottom Range", "FLOAT", 0.0), ("Bottom Fade", "FLOAT", 0.001), ("Bottom Pattern Weight", "FLOAT", 0.8),
        ("Vertex Mask Channel", "INT", 4), ("Vertex Mask Color", "RGBA", W3), ("Vertex Mask Weight", "FLOAT", 1.0),
        ("Use Eye Alpha Mask", "BOOLEAN", True), ("Eye Tint Color", "RGBA", W3), ("Eye Tint Alpha", "FLOAT", 1.0),
        ("Eye Fresnel Weight", "FLOAT", 0.0), ("Iridescence", "BOOLEAN", False), ("Iridescence Scale", "FLOAT", 1.0),
        ("Iridescence Offset", "FLOAT", 0.0), ("Fresnel Tint", "RGBA", W3), ("Fresnel Opacity", "FLOAT", 0.74),
        ("Fresnel Range", "FLOAT", 0.63), ("Fresnel Softness", "FLOAT", 0.33), ("Invert Fresnel", "BOOLEAN", False),
        ("Pattern Normal Map", "BOOLEAN", False), ("Pattern Normal Tiling", "FLOAT", 0.5),
        ("Pattern Normal Scale", "FLOAT", 1.0), ("Pattern Matcap", "BOOLEAN", False),
        ("Pattern Matcap Tiling", "FLOAT", 1.0), ("Pattern Matcap Color", "RGBA", W3), ("Noise Color", "RGBA", W3),
        ("Noise Color Lerp", "FLOAT", 0.0), ("Fresnel Detail Power", "FLOAT", 1.0), ("Fresnel Detail Color", "RGBA", K3)]
NECA_MAPS = (("Pattern", "RGBA"), ("Pattern Alpha", "FLOAT"), ("Detail", "RGBA"), ("Detail Alpha", "FLOAT"),
             ("Normal", "RGBA"), ("Ramp", "RGBA"), ("Matcap", "RGBA"))
HIT_RIM = [("Hit Rim Color", "RGBA", K3), ("Hit Rim Power", "FLOAT", 1.5)]
DEVOURER = [("Star Transform Scale", "FLOAT", 1.0), ("Star Color", "RGBA", W3), ("Star Speed", "VECTOR", ST0),
            ("Star Tiling", "FLOAT", 1.0), ("Star Height", "FLOAT", 1.0), ("Star Ramp Multiply", "BOOLEAN", False),
            ("Star Ramp Brightness", "FLOAT", 0.0), ("Star Ramp Weight", "FLOAT", 0.0), ("Star Flicker Range", "FLOAT", 0.5),
            ("Star Flicker Color", "RGBA", K3), ("Star Flicker Params", "VECTOR", (1.0, 15.0, 0.6)),
            ("Star 2 Color", "RGBA", W3), ("Star 2 Speed", "VECTOR", ST0), ("Star 2 Tiling", "FLOAT", 1.0),
            ("Star 2 Height", "FLOAT", 1.0), ("Star Ramp 2 Brightness", "FLOAT", 0.0), ("Star Ramp 2 Weight", "FLOAT", 0.0),
            ("Flow Mask Scale", "VECTOR", ST1), ("Flow Mask Offset", "VECTOR", ST0), ("Mask R Weight", "FLOAT", 1.0),
            ("Mask G Ramp Weight", "FLOAT", 0.0), ("Mask G Ramp Brightness", "FLOAT", 1.0), ("Mask B Weight", "FLOAT", 0.0),
            ("Mask B Color", "RGBA", K3), ("UV Lerp Use UV2", "BOOLEAN", True), ("UV Lerp Skip By G", "BOOLEAN", True),
            ("UV Lerp Color 1", "RGBA", W3), ("UV Lerp Color 2", "RGBA", W3), ("UV Lerp Blend", "INT", 0),
            ("UV Lerp Weight", "FLOAT", 1.0), ("UV Lerp Range", "FLOAT", 0.0), ("UV Lerp Softness", "FLOAT", 0.001),
            ("Devourer Fresnel Power", "FLOAT", 1.0), ("Devourer Fresnel Color", "RGBA", W3),
            ("Bright Line Color", "RGBA", W3), ("Bright Line Use UV0", "BOOLEAN", False),
            ("Bright Line Mask By UV", "FLOAT", 0.0), ("Bright Mask Scale", "VECTOR", ST1),
            ("Bright Mask Offset", "VECTOR", ST0), ("Bright Mask Speed", "VECTOR", ST0), ("Crystal Color", "RGBA", K3),
            ("Crystal Use UV0", "BOOLEAN", False), ("Crystal Scale", "VECTOR", ST1), ("Crystal Offset", "VECTOR", ST0),
            ("Crystal Speed", "VECTOR", ST0), ("Crystal Range", "FLOAT", 0.5), ("Crystal Softness", "FLOAT", 0.001),
            ("Crystal Skip By G", "FLOAT", 0.0)]
DEVOURER_FEAT = ("Devourer Stars", "Bright Line", "Crystal")
DEVOURER_MAPS = ("Star", "Star 2", "Star Ramp", "Star Ramp 2", "Mask G Ramp", "Flow", "Bright Line", "Bright Mask", "Crystal")
DEVOURER_UVS = ("Star UV", "Star 2 UV", "Ramp UV", "Flow UV", "Bright Line UV", "Bright Mask UV", "Crystal UV")
ELDRITCH = [("Glow Noise Scale", "VECTOR", ST1), ("Glow Noise Offset", "VECTOR", ST0), ("Glow Noise Speed", "VECTOR", ST0),
            ("Glow Noise Add", "FLOAT", 0.0), ("Glow Noise Intensity", "FLOAT", 0.0)]
for _k in (1, 2, 3):
    ELDRITCH += [("Glow Mask %d Scale" % _k, "VECTOR", ST1), ("Glow Mask %d Offset" % _k, "VECTOR", ST0),
                 ("Glow Mask %d Speed" % _k, "VECTOR", ST0), ("Glow Mask %d Color" % _k, "RGBA", W3),
                 ("Glow Mask %d Strength" % _k, "FLOAT", 1.0)]
ELDRITCH += [("Blend Exponent", "FLOAT", 1.0), ("Blend Abs Range", "FLOAT", 0.0), ("Blend Scale", "FLOAT", 1.0),
             ("Blend Dark Color", "RGBA", W3), ("Mask Dark Color", "RGBA", W3), ("Mask Bright Color", "RGBA", W3),
             ("Custom Light Pos", "VECTOR", (0.0, 0.0, 1.0)), ("Custom Light Color", "RGBA", W3),
             ("Custom Dark Color", "RGBA", W3), ("Custom Shadow Range", "FLOAT", 0.0), ("Custom Shadow Soft", "FLOAT", 0.5),
             ("Mouth Color", "RGBA", W3), ("Attack Color", "RGBA", K3), ("Attack Mask", "FLOAT", 1.0)]
ELDRITCH_FEAT = ("Eldritch Glow", "Custom Light")
ELDRITCH_MAPS = ("Noise", "Mask 1", "Mask 2", "Mask 3")


def unity_axes(b, v):
    x, y, z = b.sepxyz(v)
    return b.xyz(b.m("MULTIPLY", x, -1.0), z, b.m("MULTIPLY", y, -1.0), label="Unity axes")


def unity_object(b):
    vt = b.new("ShaderNodeVectorTransform", "object axes to world", vector_type="VECTOR", convert_from="OBJECT", convert_to="WORLD")
    b.link(b.new("ShaderNodeTexCoord").outputs["Object"], vt.inputs["Vector"])
    return unity_axes(b, vt.outputs["Vector"])


def soft_band(b, x, edge, soft):
    return b.sat(b.m("DIVIDE", b.m("ADD", b.m("SUBTRACT", x, edge), soft), b.m("MAXIMUM", b.m("MULTIPLY", soft, 2.0), 1e-5)))


def necalevia_group():
    g, gi, go, b = start("GI Necalevia")
    sock(g, "Necalevia Pattern", IN, BO, False)
    sock(g, "Necalevia Noise", IN, CL)
    sock(g, "Necalevia Maps", IN, CL)
    sock(g, "Main Tex", IN, C, WHITE)
    sock(g, "Eye Tex", IN, C, WHITE)
    sock(g, "Eye Tex Alpha", IN, F, 0.0)
    sock(g, "Vertex Color", IN, C, WHITE)
    sock(g, "Vertex Alpha", IN, F, 1.0)
    sock(g, "Normal", IN, V)
    for n, t, d in NECA:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Main Tex", OUT, C)
    G = gi.outputs
    b.new_frame("Planar view UV (Monster_Necalevia VS): sv = camera-space xy of (P - object origin) / _TransformScale, "
                "screen-locked to the render view; noise UV sv * tiling + frac(t * speed)", rows=8, color=(0.2, 0.2, 0.2))
    t = fx_time(b)
    geo = b.new("ShaderNodeNewGeometry")
    oi = b.new("ShaderNodeObjectInfo")
    vt = b.new("ShaderNodeVectorTransform", "world -> camera", vector_type="VECTOR", convert_from="WORLD", convert_to="CAMERA")
    b.put(vt.inputs["Vector"], b.v("SUBTRACT", geo.outputs["Position"], oi.outputs["Location"]))
    cx, cy, _ = b.sepxyz(vt.outputs["Vector"])
    tx, ty, _ = b.sepxyz(G["Transform Scale"])
    sv = b.xyz(b.m("DIVIDE", cx, tx), b.m("DIVIDE", cy, ty), 0.0, label="sv")
    nf = b.m("FRACT", b.m("MULTIPLY", t, G["Pattern Noise Speed"]))
    uvn = b.v("ADD", b.v("SCALE", sv, scale=G["Pattern Noise Tiling"]), b.xyz(nf, nf, 0.0), label="noise UV")
    nz = b.evaluate(G["Necalevia Noise"], [("Noise UV", "VECTOR", uvn)], [("Noise", "RGBA"), ("Noise Alpha", "FLOAT")], "noise")
    n = channel(b, nz["Noise"], nz["Noise Alpha"], G["Pattern Noise Channel"])
    nd = b.m("MULTIPLY", b.m("SUBTRACT", n, G["Pattern Noise Offset"]), G["Pattern Noise Scale"], label="scale * (n - offset)")
    nd3 = b.xyz(nd, nd, 0.0)
    b.new_frame("Pattern / detail / normal / matcap UVs: sv * ST + noise; detail + frac(t * speed); matcap = view normal "
                "xy * tiling * .5 + .5", rows=8, color=(0.15, 0.2, 0.25))
    puv = b.v("ADD", b.v("MULTIPLY_ADD", sv, G["Pattern Scale"], G["Pattern Offset"]), nd3, label="pattern UV")
    duv = b.v("ADD", b.v("ADD", b.v("MULTIPLY_ADD", sv, G["Detail Scale"], G["Detail Offset"]),
                         b.v("FRACTION", b.v("SCALE", G["Detail Speed"], scale=t))), nd3, label="detail UV")
    nuv = b.v("SCALE", sv, scale=G["Pattern Normal Tiling"], label="normal UV")
    N = G["Normal"]
    vn = b.new("ShaderNodeVectorTransform", "normal -> camera", vector_type="NORMAL", convert_from="WORLD", convert_to="CAMERA")
    b.put(vn.inputs["Vector"], b.v("NORMALIZE", N))
    mx_, my_, _ = b.sepxyz(vn.outputs["Vector"])
    half = b.m("MULTIPLY", G["Pattern Matcap Tiling"], 0.5)
    muv = b.xyz(b.m("MULTIPLY_ADD", mx_, half, 0.5), b.m("MULTIPLY_ADD", my_, half, 0.5), 0.0, label="matcap UV")
    mx = b.evaluate(G["Necalevia Maps"], [("Pattern UV", "VECTOR", puv), ("Detail UV", "VECTOR", duv),
                                          ("Normal UV", "VECTOR", nuv), ("Matcap UV", "VECTOR", muv)],
                    list(NECA_MAPS), "pattern maps")
    b.new_frame("Bands: P = pattern[ch]; P > .666 high colour, P < .333 low colour, else mid (pattern outline); bottom "
                "weight 1 on the high band", rows=6, color=(0.25, 0.2, 0.12))
    p = channel(b, mx["Pattern"], mx["Pattern Alpha"], G["Pattern Channel"])
    hi = b.m("GREATER_THAN", p, 0.666)
    cp = b.mixc(b.m("LESS_THAN", p, 0.333), G["Band Color Mid"], G["Band Color Low"], "low band")
    cp = b.mixc(hi, cp, G["Band Color High"], "high band")
    bw = b.mixf(hi, G["Bottom Pattern Weight"], 1.0, "bottom weight")
    b.new_frame("Detail: x = (ch 4 ? rgb : detail[ch])^contrast * brightness; blend 0 multiply, 1 add, 2 grayscale lerp; "
                "masked by sat((v - range + s) / 2s)", rows=8, color=(0.2, 0.15, 0.25))
    dch = G["Detail Channel"]
    dsc = channel(b, mx["Detail"], mx["Detail Alpha"], dch)
    x = b.mixc(b.m("COMPARE", dch, 4.0, 0.1), b.xyz(dsc, dsc, dsc), mx["Detail"], "channel 4: rgb")
    dc = G["Detail Contrast"]
    x = b.v("SCALE", b.v("POWER", x, b.xyz(dc, dc, dc)), scale=G["Detail Brightness"], label="x")
    cd0 = b.v("MULTIPLY", b.v("MULTIPLY", G["Detail Color"], x), cp)
    cd1 = b.v("ADD", b.v("MULTIPLY", x, G["Detail Color"]), cp)
    cd2 = b.mixc(b.sat(b.sepxyz(x)[0]), cp, G["Detail Color"], "grayscale lerp")
    cd = b.index_switch("RGBA", G["Detail Blend"], [cd0, cd1, cd2, BLACK], "Detail Blend")
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    uv1 = b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"]
    v0 = b.sepxyz(uv0)[1]
    v1 = b.sepxyz(uv1)[1]
    vd = b.switch("FLOAT", G["Detail Bottom UV1"], v0, v1, "detail mask UV1")
    c = b.mixc(soft_band(b, vd, G["Detail Bottom Range"], G["Detail Bottom Softness"]), cp, cd, "detail")
    b.new_frame("Bottom colour lerp(lerp(C, bottom, w), C, sat((v - range + fade) / 2fade)); vertex mask colour; eye "
                "overlay lerp(C, eye * tint, eye mask ? tint.a * eye.a : 1)", rows=8, color=(0.25, 0.2, 0.15))
    vb = b.switch("FLOAT", G["Bottom UV1"], v0, v1, "bottom UV1")
    bb = soft_band(b, vb, G["Bottom Range"], G["Bottom Fade"])
    c = b.mixc(bb, b.mixc(bw, c, G["Bottom Color"], "bottom colour"), c, "bottom fade")
    vch = G["Vertex Mask Channel"]
    vm = b.m("MULTIPLY", channel(b, G["Vertex Color"], G["Vertex Alpha"], vch), G["Vertex Mask Weight"])
    vm = b.mixf(b.m("COMPARE", vch, 4.0, 0.1), vm, 0.0, "channel 4: off")
    c = b.mixc(vm, c, G["Vertex Mask Color"], "vertex mask")
    ea = b.m("MULTIPLY", G["Eye Tint Alpha"], G["Eye Tex Alpha"], label="eye alpha")
    em = b.switch("FLOAT", G["Use Eye Alpha Mask"], 1.0, ea, "Use Eye Alpha Mask")
    c = b.mixc(em, c, b.v("MULTIPLY", G["Eye Tex"], G["Eye Tint Color"]), "eye")
    b.new_frame("Fresnel ramp: Nn = planar normal map (off: N), NV = V.Nn; ramp at N.L * .5 + .5 with the main sun (or iridescence); "
                "fr = sat((range - NV + soft) / 2soft) * opacity", rows=9, color=(0.15, 0.2, 0.25))
    vw = geo.outputs["Incoming"]
    tg = b.new("ShaderNodeTangent", "UV0 tangent", direction_type="UV_MAP", uv_map="UV0").outputs["Tangent"]
    bt = b.v("CROSS_PRODUCT", N, tg, label="bitangent")
    nr, ng, nb = b.sep(mx["Normal"])
    ns = G["Pattern Normal Scale"]
    ntx = b.m("MULTIPLY", b.m("MULTIPLY_ADD", nr, 2.0, -1.0), ns)
    nty = b.m("MULTIPLY", b.m("MULTIPLY_ADD", ng, 2.0, -1.0), ns)
    ntz = b.m("MULTIPLY_ADD", nb, 2.0, -1.0)
    nn = b.v("NORMALIZE", b.v("ADD", b.v("ADD", b.v("SCALE", tg, scale=ntx), b.v("SCALE", bt, scale=nty)),
                              b.v("SCALE", N, scale=ntz)), label="Nn")
    nn = b.switch("VECTOR", G["Pattern Normal Map"], N, nn, "Pattern Normal Map")
    nts = b.switch("VECTOR", G["Pattern Normal Map"], (0.0, 0.0, 1.0), b.xyz(ntx, nty, ntz), "tangent nT")
    ndv = b.v("DOT_PRODUCT", vw, nn, label="NV")
    ld = b.v("NORMALIZE", b.group("GI Sun Dir", "Light direction").outputs["Dir"])
    hlf = b.m("MULTIPLY_ADD", b.v("DOT_PRODUCT", N, ld), 0.5, 0.5, label="N.L * .5 + .5")
    hv = b.v("NORMALIZE", b.v("ADD", vw, ld), label="H")
    ir = b.m("ABSOLUTE", b.m("MULTIPLY_ADD", b.m("FRACT", b.m("MULTIPLY_ADD", b.m("ADD", b.v("DOT_PRODUCT", hv, nts), ndv),
                                                                      G["Iridescence Scale"], G["Iridescence Offset"])),
                                          2.0, -1.0), label="iridescence")
    ur = b.switch("FLOAT", G["Iridescence"], hlf, ir, "Iridescence")
    ramp = b.evaluate(G["Necalevia Maps"], [("Ramp UV", "VECTOR", b.xyz(ur, 0.5, 0.0))], list(NECA_MAPS), "fresnel ramp")["Ramp"]
    fs = G["Fresnel Softness"]
    fr = b.sat(b.m("DIVIDE", b.m("ADD", b.m("SUBTRACT", G["Fresnel Range"], ndv), fs), b.m("MAXIMUM", b.m("MULTIPLY", fs, 2.0), 1e-5)))
    fr = b.switch("FLOAT", G["Invert Fresnel"], fr, b.m("SUBTRACT", 1.0, fr), "Invert Fresnel")
    fr = b.m("MULTIPLY", b.m("MULTIPLY", fr, G["Fresnel Opacity"]),
             b.m("SUBTRACT", 1.0, b.m("MULTIPLY", ea, G["Eye Fresnel Weight"])), label="fresnel")
    b.new_frame("Colour: lerp(C * base + matcap, ramp * tint, fr), lerp to noise colour, + (1 - NV)^pow * fresnel detail; "
                "replaces the albedo (live Effects brightness / tint)", rows=8, color=(0.25, 0.2, 0.12))
    mc = b.switch("RGBA", G["Pattern Matcap"], BLACK, b.v("MULTIPLY", mx["Matcap"], G["Pattern Matcap Color"]), "Pattern Matcap")
    c = b.v("ADD", b.v("MULTIPLY", c, G["Pattern Base Color"]), mc)
    c = b.mixc(fr, c, b.v("MULTIPLY", ramp, G["Fresnel Tint"]), "fresnel ramp")
    c = b.mixc(G["Noise Color Lerp"], c, b.v("SCALE", G["Noise Color"], scale=n), "noise colour")
    fd = b.m("POWER", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, ndv), 1e-4), G["Fresnel Detail Power"])
    c = b.v("ADD", c, b.v("SCALE", G["Fresnel Detail Color"], scale=fd), label="+ fresnel detail")
    c = b.v("SCALE", b.v("MULTIPLY", c, fx_tint(b)), scale=fx_bright(b), label="live brightness and tint")
    link(g, b.switch("RGBA", G["Necalevia Pattern"], G["Main Tex"], c, "Necalevia Pattern"), "Main Tex", go)
    finish(g, go, b)


def devourer_group():
    g, gi, go, b = start("GI Devourer")
    for n in DEVOURER_FEAT + ("Hit Rim",):
        sock(g, n, IN, BO, False)
    sock(g, "Devourer Maps", IN, CL)
    sock(g, "Main Tex", IN, C, WHITE)
    sock(g, "Vertex Color", IN, C, WHITE)
    sock(g, "Normal", IN, V)
    for n, t, d in DEVOURER + HIT_RIM:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Main Tex", OUT, C)
    G = gi.outputs
    b.new_frame("Monster_Devourer object space: raw position and normal in Unity axes (x, y, z) = (-X, Z, -Y); time, "
                "UV0-3, N.V", rows=8, color=(0.2, 0.2, 0.2))
    t = fx_time(b)
    tc = b.new("ShaderNodeTexCoord")
    P = unity_axes(b, tc.outputs["Object"])
    Nu = unity_axes(b, tc.outputs["Normal"])
    uv = {k: b.new("ShaderNodeUVMap", "UV%d" % k, uv_map="UV%d" % k).outputs["UV"] for k in range(4)}
    geo = b.new("ShaderNodeNewGeometry")
    ndv = b.v("DOT_PRODUCT", b.v("NORMALIZE", G["Normal"]), geo.outputs["Incoming"], label="NV")
    u2x, u2y, _ = b.sepxyz(uv[2])
    vg = b.sep(G["Vertex Color"], "vertex colour G")[1]
    ts = b.m("MAXIMUM", G["Star Transform Scale"], 1e-5)

    def sampler(name):
        ci, co = b.closure([("UV", "VECTOR")], [("Color", "RGBA"), ("Alpha", "FLOAT")], name)
        smp = b.evaluate(G["Devourer Maps"], [(name + " UV", "VECTOR", ci.outputs["UV"])], [(name, "RGBA")],
                         name.lower() + " map")
        b.link(smp[name], co.inputs["Color"])
        return co.outputs[0]

    def tri(name, pre):
        k = b.m("DIVIDE", G[pre + " Tiling"], ts)
        off = b.v("ADD", b.v("FRACTION", b.v("SCALE", G[pre + " Speed"], scale=t)),
                  b.v("SCALE", Nu, scale=b.m("SUBTRACT", G[pre + " Height"], 1.0)), label="frac(t * speed) + N(height - 1)")
        n = b.group("GI Triplanar", name + " triplanar", Sample=sampler(name), Position=P, Normal=Nu, Tiling=b.xyz(k, k, k),
                    Offset=off, Speed=(0.0, 0.0, 0.0), Sharpness=4.0, Time=0.0)
        return n.outputs["Color"]

    b.new_frame("Star layer 1: object triplanar (|n|^4 weights, sign flips), ramp blend (mode 1: grey x ramp), "
                "flicker frac(NV * y + frac(t * x)) >= z on star.r >= range", rows=9, color=(0.15, 0.2, 0.25))
    st = tri("Star", "Star")
    sr, sg, sb = b.sep(st)
    avg = b.m("MULTIPLY", b.m("ADD", b.m("ADD", sr, sg), sb), 0.3333)
    mul = G["Star Ramp Multiply"]
    sx = b.switch("RGBA", mul, st, b.xyz(avg, avg, avg), "Star Ramp Multiply")
    fx_, fy_, fz_ = b.sepxyz(G["Star Flicker Params"])
    fl = b.m("GREATER_THAN", b.m("FRACT", b.m("MULTIPLY_ADD", ndv, fy_, b.m("FRACT", b.m("MULTIPLY", t, fx_)))),
             b.m("SUBTRACT", fz_, 1e-6), label="flicker")
    fl = b.m("MULTIPLY", fl, b.m("GREATER_THAN", sr, b.m("SUBTRACT", G["Star Flicker Range"], 1e-6)))
    s1 = b.v("ADD", b.v("MULTIPLY", sx, G["Star Color"]), b.v("SCALE", G["Star Flicker Color"], scale=fl), label="S1")
    fuv = b.v("MULTIPLY_ADD", uv[0], G["Flow Mask Scale"], G["Flow Mask Offset"])
    rm = b.evaluate(G["Devourer Maps"], [("Ramp UV", "VECTOR", b.xyz(u2y, u2y, 0.0)), ("Flow UV", "VECTOR", fuv)],
                    [("Star Ramp", "RGBA"), ("Star Ramp 2", "RGBA"), ("Mask G Ramp", "RGBA"), ("Flow", "RGBA")], "ramps, flow mask")
    rr = b.v("SCALE", rm["Star Ramp"], scale=G["Star Ramp Brightness"])
    a1 = b.switch("RGBA", mul, b.mixc(G["Star Ramp Weight"], s1, rr, "ramp lerp"), b.v("MULTIPLY", s1, rr), "Star Ramp Multiply")
    fr, fg, fb = b.sep(rm["Flow"], "flow mask")
    l1 = b.mixc(fg, a1, s1, "L1")
    b.new_frame("Star layer 2 and flow mask mix: lerp(L2, L1, sat(R w + G)), G ramp, B colour", rows=8, color=(0.2, 0.15, 0.25))
    s2 = b.v("MULTIPLY", tri("Star 2", "Star 2"), G["Star 2 Color"])
    l2 = b.mixc(G["Star Ramp 2 Weight"], s2, b.v("SCALE", rm["Star Ramp 2"], scale=G["Star Ramp 2 Brightness"]), "L2")
    c = b.mixc(b.sat(b.m("MULTIPLY_ADD", fr, G["Mask R Weight"], fg)), l2, l1, "flow R")
    c = b.mixc(b.m("MULTIPLY", G["Mask G Ramp Weight"], fg), c, b.v("SCALE", rm["Mask G Ramp"], scale=G["Mask G Ramp Brightness"]),
               "flow G ramp")
    c = b.mixc(b.m("MULTIPLY", G["Mask B Weight"], fb), c, G["Mask B Color"], "flow B colour")
    b.new_frame("UV lerp colour: t = sat((v - (range - soft)) / 2soft) on UV1.v or UV2.v; lerp(1 - mode, colour, G); "
                "mode 0 multiply, 1 add, 2 lerp(C, colour, weight t)", rows=8, color=(0.25, 0.2, 0.15))
    vs = b.switch("FLOAT", G["UV Lerp Use UV2"], b.sepxyz(uv[1])[1], u2y, "UV Lerp Use UV2")
    sft = G["UV Lerp Softness"]
    tt = b.sat(b.m("DIVIDE", b.m("SUBTRACT", vs, b.m("SUBTRACT", G["UV Lerp Range"], sft)), b.m("MAXIMUM", b.m("MULTIPLY", sft, 2.0), 1e-5)))
    cu = b.mixc(tt, G["UV Lerp Color 1"], G["UV Lerp Color 2"], "UV lerp colour")
    gk = b.switch("FLOAT", G["UV Lerp Skip By G"], 1.0, vg, "UV Lerp Skip By G")
    k0 = b.m("SUBTRACT", 1.0, G["UV Lerp Blend"])
    cu = b.mixc(gk, b.xyz(k0, k0, k0), cu, "skip by G")
    c = b.index_switch("RGBA", G["UV Lerp Blend"], [b.v("MULTIPLY", cu, c), b.v("ADD", cu, c),
                                                   b.mixc(b.m("MULTIPLY", G["UV Lerp Weight"], tt), c, cu, "lerp mode")],
                       "UV Lerp Blend")
    b.new_frame("Extras: bright line (UV3 or UV0) x scrolling mask, crystal noise (UV1 or UV0) by uv2.x - uv2.y, fresnel "
                "rim (1 - NV)^power, hit rim; skipped where vertex G", rows=9, color=(0.25, 0.15, 0.12))
    skg = b.m("SUBTRACT", 1.0, b.m("MULTIPLY", vg, G["Crystal Skip By G"]), label="skip by G")
    crs = G["Crystal Softness"]
    cr = b.sat(b.m("DIVIDE", b.m("SUBTRACT", b.m("SUBTRACT", u2x, u2y), b.m("SUBTRACT", G["Crystal Range"], crs)),
                   b.m("MAXIMUM", b.m("MULTIPLY", crs, 2.0), 1e-5)), )
    bmuv = b.v("ADD", b.v("MULTIPLY_ADD", uv[0], G["Bright Mask Scale"], G["Bright Mask Offset"]),
               b.v("FRACTION", b.v("SCALE", G["Bright Mask Speed"], scale=t)), label="bright mask UV")
    bluv = b.switch("VECTOR", G["Bright Line Use UV0"], uv[3], uv[0], "bright line UV0")
    cuv = b.v("ADD", b.v("MULTIPLY_ADD", b.switch("VECTOR", G["Crystal Use UV0"], uv[1], uv[0], "crystal UV0"),
                         G["Crystal Scale"], G["Crystal Offset"]), b.v("FRACTION", b.v("SCALE", G["Crystal Speed"], scale=t)),
              label="crystal UV")
    ex = b.evaluate(G["Devourer Maps"], [("Bright Line UV", "VECTOR", bluv), ("Bright Mask UV", "VECTOR", bmuv),
                                         ("Crystal UV", "VECTOR", cuv)],
                    [("Bright Line", "RGBA"), ("Bright Mask", "RGBA"), ("Crystal", "RGBA")], "bright line, crystal")
    blk = b.m("MULTIPLY", b.m("MULTIPLY", b.sep(ex["Bright Line"])[0], b.mixf(G["Bright Line Mask By UV"], 1.0, cr, "mask by UV")),
              b.m("MULTIPLY", skg, b.sep(ex["Bright Mask"])[0]))
    bl = b.switch("RGBA", G["Bright Line"], BLACK, b.v("SCALE", G["Bright Line Color"], scale=blk), "Bright Line")
    ck = b.m("MULTIPLY", b.m("MULTIPLY", b.sep(ex["Crystal"])[0], cr), skg)
    cc = b.switch("RGBA", G["Crystal"], BLACK, b.v("SCALE", G["Crystal Color"], scale=ck), "Crystal")
    f = b.m("MAXIMUM", b.m("SUBTRACT", 1.0, b.sat(ndv)), 1e-4, label="1 - sat(NV)")
    fres = b.v("SCALE", G["Devourer Fresnel Color"], scale=b.m("POWER", f, G["Devourer Fresnel Power"]), label="fresnel rim")
    rh = b.switch("RGBA", G["Hit Rim"], BLACK, b.v("SCALE", G["Hit Rim Color"], scale=b.m("POWER", f, G["Hit Rim Power"])), "Hit Rim")
    b.new_frame("Albedo = bright line + stars + hit rim + fresnel + crystal (all shadowed, x _Color in Surface); live "
                "Effects brightness / tint", rows=6, color=(0.25, 0.2, 0.12))
    cd = b.v("ADD", b.v("ADD", b.v("ADD", bl, c), b.v("ADD", rh, fres)), cc, label="Devourer albedo")
    cd = b.v("SCALE", b.v("MULTIPLY", cd, fx_tint(b)), scale=fx_bright(b), label="live brightness and tint")
    link(g, b.switch("RGBA", G["Devourer Stars"], G["Main Tex"], cd, "Devourer Stars"), "Main Tex", go)
    finish(g, go, b)


def eldritch_group():
    g, gi, go, b = start("GI Eldritch")
    for n in ELDRITCH_FEAT + ("Hit Rim",):
        sock(g, n, IN, BO, False)
    sock(g, "Eldritch Maps", IN, CL)
    sock(g, "Glow Mask", IN, C, BLACK)
    sock(g, "Glow Mask Alpha", IN, F, 1.0)
    sock(g, "Mouth Mask", IN, C, BLACK)
    sock(g, "Normal", IN, V)
    for n, t, d in ELDRITCH + HIT_RIM:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Post Mul", OUT, C)
    sock(g, "Post Add", OUT, C)
    G = gi.outputs
    b.new_frame("Monster_Eldritch_Tentacle glow on UV1: noise(uv1 * ST + t * speed).r + offset wobbles masks 1, 2; "
                "G = s1 c1 m1.r + s2 c2 m2.r + c3 m3.g", rows=9, color=(0.2, 0.2, 0.2))
    t = fx_time(b)
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    uv1 = b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"]

    def st(pre):
        return b.v("ADD", b.v("MULTIPLY_ADD", uv1, G[pre + " Scale"], G[pre + " Offset"]), b.v("SCALE", G[pre + " Speed"], scale=t))
    nz = b.evaluate(G["Eldritch Maps"], [("Noise UV", "VECTOR", st("Glow Noise"))], [("Noise", "RGBA")], "glow noise")
    d = b.m("MULTIPLY", b.m("ADD", b.sep(nz["Noise"])[0], G["Glow Noise Add"]), G["Glow Noise Intensity"], label="noise offset")
    d3 = b.xyz(d, d, 0.0)
    mk = b.evaluate(G["Eldritch Maps"], [("Mask 1 UV", "VECTOR", b.v("ADD", st("Glow Mask 1"), d3)),
                                         ("Mask 2 UV", "VECTOR", b.v("ADD", st("Glow Mask 2"), d3)),
                                         ("Mask 3 UV", "VECTOR", st("Glow Mask 3"))],
                    [("Mask 1", "RGBA"), ("Mask 2", "RGBA"), ("Mask 3", "RGBA")], "glow masks")
    gl = None
    for k, ch in ((1, 0), (2, 0), (3, 1)):
        a = b.m("MULTIPLY", b.sep(mk["Mask %d" % k])[ch], G["Glow Mask %d Strength" % k])
        term = b.v("SCALE", G["Glow Mask %d Color" % k], scale=a)
        gl = term if gl is None else b.v("ADD", gl, term)
    b.new_frame("Glow DT.r * G, static hit rim (1 - N.V)^power * colour, blend sat(scale * (v0 - range)^exp), "
                "lerp(dark, bright, DT.g)", rows=8, color=(0.25, 0.2, 0.12))
    dr, dg, _ = b.sep(G["Glow Mask"], "DT")
    glow = b.v("SCALE", b.v("MULTIPLY", b.v("SCALE", gl, scale=dr), fx_tint(b)), scale=fx_bright(b), label="glow")
    geo = b.new("ShaderNodeNewGeometry")
    f = b.m("MAXIMUM", b.m("SUBTRACT", 1.0, b.sat(b.v("DOT_PRODUCT", geo.outputs["Incoming"], b.v("NORMALIZE", G["Normal"])))), 1e-4)
    rh = b.switch("RGBA", G["Hit Rim"], BLACK, b.v("SCALE", G["Hit Rim Color"], scale=b.m("POWER", f, G["Hit Rim Power"])), "Hit Rim")
    v0 = b.sepxyz(uv0)[1]
    bl = b.sat(b.m("MULTIPLY", G["Blend Scale"], b.m("POWER", b.m("MAXIMUM", b.m("SUBTRACT", v0, G["Blend Abs Range"]), 1e-4),
                                                     G["Blend Exponent"])))
    mul = b.v("MULTIPLY", b.mixc(bl, G["Blend Dark Color"], WHITE, "blend"), b.mixc(dg, G["Mask Dark Color"], G["Mask Bright Color"], "dark / bright"))
    b.new_frame("Custom light (object space): Lo = normalize(W2O * _LightPos - P), k = smooth(sat((Lo.N * .5 + .5 - "
                "range) / soft)), lerp(light colour, dark colour, k)", rows=8, color=(0.15, 0.2, 0.25))
    lx, ly, lz = b.sepxyz(G["Custom Light Pos"])
    lw = b.xyz(b.m("MULTIPLY", lx, -1.0), b.m("MULTIPLY", lz, -1.0), ly, label="Unity world -> Blender")
    lo = b.new("ShaderNodeVectorTransform", "world -> object", vector_type="VECTOR", convert_from="WORLD", convert_to="OBJECT")
    b.put(lo.inputs["Vector"], lw)
    tc = b.new("ShaderNodeTexCoord")
    ldir = b.v("NORMALIZE", b.v("SUBTRACT", lo.outputs["Vector"], tc.outputs["Object"]), label="Lo")
    kl = b.smooth01(b.m("DIVIDE", b.m("SUBTRACT", b.m("MULTIPLY_ADD", b.v("DOT_PRODUCT", ldir, tc.outputs["Normal"]), 0.5, 0.5),
                                      G["Custom Shadow Range"]), b.m("MAXIMUM", G["Custom Shadow Soft"], 1e-5)))
    cl = b.switch("RGBA", G["Custom Light"], WHITE, b.mixc(kl, G["Custom Light Color"], G["Custom Dark Color"], "custom light"),
                  "Custom Light")
    mul = b.v("MULTIPLY", mul, cl, label="post mul")
    b.new_frame("Post tint on both G-buffer colours: X' = (X + glow + rim) * mul + mouth + attack (mouth, attack unlit)",
                rows=7, color=(0.25, 0.15, 0.15))
    al = b.v("SCALE", b.v("MULTIPLY", G["Attack Color"], gl),
             scale=b.m("MULTIPLY", b.m("SUBTRACT", 1.0, b.sat(b.m("ADD", G["Attack Mask"], v0))), G["Glow Mask Alpha"]), label="attack")
    mo = b.v("SCALE", G["Mouth Color"], scale=b.sep(G["Mouth Mask"])[0], label="mouth")
    add = b.v("ADD", b.v("MULTIPLY", b.v("ADD", glow, rh), mul), b.v("ADD", mo, al), label="post add")
    on = G["Eldritch Glow"]
    link(g, b.switch("RGBA", on, WHITE, mul, "Eldritch Glow"), "Post Mul", go)
    link(g, b.switch("RGBA", on, BLACK, add, "Eldritch Glow"), "Post Add", go)
    finish(g, go, b)


def texture_line_group():
    g, gi, go, b = start("GI Texture Line")
    sock(g, "Texture Line", IN, BO, False)
    sock(g, "Main Tex", IN, C, WHITE)
    sock(g, "Normal Map", IN, C, (0.5, 0.5, 1.0))
    for n, t, d in TEXLINE:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Main Tex", OUT, C)
    G = gi.outputs
    b.new_frame("Clip texture line: line map = normal map B; th = min(.99, dc.y, dc.x * depth + thickness), soft = "
                "smoothness when depth >= dc.z; tl = sat((B - (1 - th) + s) / 2s); albedo x lerp(1, multiplier, tl)",
                rows=9, color=(0.25, 0.2, 0.15))
    d = b.new("ShaderNodeCameraData").outputs["View Z Depth"]
    dx, dy, dz = b.sepxyz(G["Texture Line Distance"])
    th = b.m("MINIMUM", b.m("MINIMUM", 0.99, dy), b.m("MULTIPLY_ADD", dx, d, G["Texture Line Thickness"]), label="thickness")
    sm = b.m("MULTIPLY", G["Texture Line Smoothness"], b.m("GREATER_THAN", d, b.m("SUBTRACT", dz, 1e-6)), label="softness")
    lb = b.sep(G["Normal Map"], "line map B")[2]
    tl = b.sat(b.m("DIVIDE", b.m("ADD", b.m("SUBTRACT", lb, b.m("SUBTRACT", 1.0, th)), sm),
                   b.m("MAXIMUM", b.m("MULTIPLY", sm, 2.0), 1e-5)))
    out = b.mixc(tl, G["Main Tex"], b.v("MULTIPLY", G["Main Tex"], G["Texture Line Multiplier"]), "texture line")
    link(g, b.switch("RGBA", G["Texture Line"], G["Main Tex"], out, "Texture Line"), "Main Tex", go)
    finish(g, go, b)


def death_dissolve_group():
    g, gi, go, b = start("GI Death Dissolve")
    sock(g, "Death Dissolve", IN, BO, False)
    sock(g, "Death Noise", IN, C, WHITE)
    for n, t, d in DEATH:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Normal", IN, V)
    sock(g, "Keep", OUT, F)
    sock(g, "Edge", OUT, F)
    sock(g, "Edge Color", OUT, C)
    sock(g, "Death Tint", OUT, C)
    sock(g, "Burnt", OUT, F)
    sock(g, "Burnt Color", OUT, C)
    sock(g, "Post Add", OUT, C)
    G = gi.outputs
    b.new_frame("Death Mode 0 AvatarDeath: th = value * 1.2 - .1; discard noise.r < th; edge where width * th >= noise.r "
                "(emission lerp to edge colour x scaler); both colours x _DeathTintColor", rows=8, color=(0.25, 0.15, 0.15))
    dn = b.sep(G["Death Noise"], "noise R")[0]
    v = b.switch("FLOAT", G["Death Live"], G["Death Dissolve Value"],
                 b.m("MULTIPLY", G["Death Dissolve Value"], b.m("ADD", b.attr("gi_fx_status_delta", "OBJECT").outputs["Fac"], 1.0),
                     label="x live Strength"), "Death Live")
    ew = G["Death Edge Width"]
    th = b.m("MULTIPLY_ADD", v, 1.2, -0.1, label="threshold")
    on = G["Death Dissolve"]
    mode = G["Death Mode"]
    keep0 = b.m("SUBTRACT", 1.0, b.m("LESS_THAN", dn, th))
    edge0 = b.m("SUBTRACT", 1.0, b.m("LESS_THAN", b.m("MULTIPLY", ew, th), dn), label="edge")
    b.new_frame("Death Mode 1 Monster Die (MonsterDeath, Effect_MonsterDie): edge width x 2v >= noise; burnt b = noise > 1.52v "
                "(lerp both colours to the base colour); keep noise > 1.52v - .76", rows=8, color=(0.2, 0.15, 0.15))
    v152 = b.m("MULTIPLY", v, 1.52)
    edge1 = b.m("SUBTRACT", 1.0, b.m("LESS_THAN", b.m("MULTIPLY", ew, b.m("MULTIPLY", v, 2.0)), dn), label="edge")
    burnt1 = b.m("GREATER_THAN", dn, v152, label="b")
    keep1 = b.m("GREATER_THAN", dn, b.m("SUBTRACT", v152, 0.76))
    b.new_frame("Death Mode 2 Dither (MosterDitherAlpha): keep noise - .001 >= v - .01; edge band noise < v + width (v > 0); edge "
                "colour added (no emission flag)", rows=8, color=(0.15, 0.15, 0.2))
    keep2 = b.m("SUBTRACT", 1.0, b.m("LESS_THAN", b.m("SUBTRACT", dn, 0.001), b.m("SUBTRACT", v, 0.01)))
    et = b.m("ADD", v, b.m("MULTIPLY", ew, b.m("GREATER_THAN", b.m("ABSOLUTE", v), 0.0)))
    edge2 = b.m("MULTIPLY", keep2, b.m("LESS_THAN", dn, et), label="edge")
    ec = b.v("SCALE", b.v("MULTIPLY", G["Death Edge Color"], fx_tint(b)), scale=b.m("MULTIPLY", G["Death Edge Scaler"], fx_bright(b)))
    sgc = b.v("ADD", b.attr("gi_fx_status_glow_color_delta", "OBJECT").outputs["Vector"], (1.0, 1.0, 1.0), label="live edge colour")
    sgl = b.m("ADD", b.attr("gi_fx_status_glow_delta", "OBJECT").outputs["Fac"], 1.0, label="live edge glow")
    ec = b.switch("RGBA", G["Death Live"], ec, b.v("SCALE", b.v("MULTIPLY", ec, sgc), scale=sgl, label="edge x live"), "Death Live edge")
    b.new_frame("Death Mode 3 SRP status (MosterSlime AvatarDie): no cut; edge as mode 0; tint lerp(1, tint, sat(th)); edge "
                "colour x full tint (divided by the lerped tint that GI Combine applies)", rows=6, color=(0.2, 0.15, 0.2))
    tint3 = b.mixc(b.sat(th), WHITE, G["Death Tint Color"], "SRP tint")
    ec3 = b.v("DIVIDE", b.v("MULTIPLY", ec, G["Death Tint Color"]), b.v("MAXIMUM", tint3, (1e-4, 1e-4, 1e-4)), label="edge x tint")
    b.new_frame("Mode select; MonsterDeath rim pow(max(1 - V.N, 1e-4), power) x colour (added after the burnt lerp)", rows=8,
                color=(0.25, 0.2, 0.15))
    keep = b.index_switch("FLOAT", mode, [keep0, keep1, keep2, 1.0], "Death Mode keep")
    edge = b.index_switch("FLOAT", mode, [edge0, edge1, 0.0, edge0], "Death Mode edge")
    burnt = b.index_switch("FLOAT", mode, [1.0, burnt1, 1.0, 1.0], "Death Mode burnt")
    add = b.index_switch("RGBA", mode, [BLACK, BLACK, b.v("SCALE", ec, scale=edge2), BLACK], "Death Mode add")
    geo = b.new("ShaderNodeNewGeometry")
    rim = b.m("POWER", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, b.v("DOT_PRODUCT", geo.outputs["Incoming"], b.v("NORMALIZE", G["Normal"]))), 1e-4),
              G["Death Rim Power"])
    add = b.switch("RGBA", G["Death Rim"], add, b.v("ADD", add, b.v("SCALE", G["Death Rim Color"], scale=rim)), "Death Rim")
    link(g, b.switch("FLOAT", on, 1.0, keep, "Death Dissolve"), "Keep", go)
    link(g, b.switch("FLOAT", on, 0.0, edge, "Death Dissolve"), "Edge", go)
    srp = b.m("COMPARE", mode, 3.0, 0.1, label="mode 3")
    link(g, b.mixc(srp, ec, ec3, "edge colour"), "Edge Color", go)
    link(g, b.switch("RGBA", on, WHITE, b.mixc(srp, G["Death Tint Color"], tint3, "death tint"), "Death Dissolve"), "Death Tint", go)
    link(g, b.switch("FLOAT", on, 1.0, burnt, "Death Dissolve"), "Burnt", go)
    link(g, G["Death Base Color"], "Burnt Color", go)
    link(g, b.switch("RGBA", on, BLACK, add, "Death Dissolve"), "Post Add", go)
    finish(g, go, b)


ABYSS = [("Abyss Mode", "INT", 0), ("Abyss Global Lerp", "FLOAT", 0.0), ("Abyss Desaturate", "FLOAT", 0.0),
         ("Abyss Color Tint", "RGBA", (1.0, 1.0, 1.0)), ("Abyss Skip Emission", "BOOLEAN", False), ("Abyss Lit", "BOOLEAN", False),
         ("Abyss Area Channel", "INT", 0),
         ("Abyss Base", "BOOLEAN", False), ("Abyss Base Tiling", "VECTOR", (1.0, 1.0, 1.0)), ("Abyss Base Speed", "VECTOR", ST0),
         ("Abyss Base Fade", "FLOAT", 3.0), ("Abyss Base Channel", "INT", 4), ("Abyss Base Tint", "RGBA", (1.0, 1.0, 1.0)),
         ("Abyss Base Light", "RGBA", (1.0, 1.0, 1.0)), ("Abyss Base Dark", "RGBA", (0.0, 0.0, 0.0)), ("Abyss Base UV", "INT", 0),
         ("Abyss Base Scale", "VECTOR", ST1), ("Abyss Base Offset", "VECTOR", ST0), ("Abyss Base 2 UV", "INT", 0),
         ("Abyss Base 2 Scale", "VECTOR", ST1), ("Abyss Base 2 Offset", "VECTOR", ST0), ("Abyss Base 2 Speed", "VECTOR", ST0),
         ("Abyss Distance Tiling", "BOOLEAN", False), ("Abyss Distance Scale", "FLOAT", 1.0), ("Abyss Distance", "FLOAT", 0.0),
         ("Abyss Distance Fade", "FLOAT", 1.0), ("Abyss Blend Channel", "INT", 1), ("Abyss Blend Weight", "FLOAT", 0.0),
         ("Abyss Detail", "BOOLEAN", False), ("Abyss Detail Tiling", "VECTOR", (1.0, 1.0, 1.0)), ("Abyss Detail Speed", "VECTOR", ST0),
         ("Abyss Detail Fade", "FLOAT", 3.0), ("Abyss Detail Channel", "INT", 0), ("Abyss Detail Tint", "RGBA", (1.0, 1.0, 1.0)),
         ("Abyss Detail Multiply", "BOOLEAN", False), ("Abyss Transform Scale", "FLOAT", 1.0), ("Abyss Detail Mask", "BOOLEAN", False),
         ("Abyss Mask UV Mode", "INT", 0), ("Abyss Mask Scale", "VECTOR", ST1), ("Abyss Mask Offset", "VECTOR", ST0),
         ("Abyss Mask Speed", "VECTOR", ST0), ("Abyss Mask Channel", "INT", 0),
         ("Abyss Charge", "BOOLEAN", False), ("Abyss Charge UV", "INT", 0), ("Abyss Charge Scale", "VECTOR", ST1),
         ("Abyss Charge Offset", "VECTOR", ST0), ("Abyss Charge 2 UV", "INT", 0), ("Abyss Charge 2 Scale", "VECTOR", ST1),
         ("Abyss Charge 2 Offset", "VECTOR", ST0), ("Abyss Charge Blend Channel", "INT", 1), ("Abyss Charge Blend Weight", "FLOAT", 0.0),
         ("Abyss Charge Light", "RGBA", (1.0, 1.0, 1.0)), ("Abyss Charge Dark", "RGBA", (0.0, 0.0, 0.0)),
         ("Abyss Charge Mask Channel", "INT", 1), ("Abyss Charge Rim Mask", "BOOLEAN", False), ("Abyss Charge Rim Range", "FLOAT", 0.5),
         ("Abyss Charge Rim Fade", "FLOAT", 0.5), ("Abyss Charge Flow", "BOOLEAN", False), ("Abyss Charge Flow By Value", "BOOLEAN", False),
         ("Abyss Charge Flow Value", "FLOAT", 0.0), ("Abyss Charge Flow Speed", "FLOAT", 0.0), ("Abyss Charge Flow Channel", "INT", 2),
         ("Abyss Charge Flow Tiling", "FLOAT", 1.0), ("Abyss Charge Flow Range", "FLOAT", 0.0), ("Abyss Charge Flow Softness", "FLOAT", 1.0),
         ("Abyss Height Color", "BOOLEAN", False), ("Abyss Height Mode", "INT", 0), ("Abyss Height Offset", "FLOAT", 0.0),
         ("Abyss Top Range", "FLOAT", 0.6), ("Abyss Top Fade", "FLOAT", 0.0), ("Abyss Top Color", "RGBA", (1.0, 1.0, 1.0)),
         ("Abyss Middle Color", "RGBA", (1.0, 1.0, 1.0)), ("Abyss Bottom Range", "FLOAT", 0.3), ("Abyss Bottom Fade", "FLOAT", 0.0),
         ("Abyss Bottom Color", "RGBA", (1.0, 1.0, 1.0)), ("Abyss Rim", "BOOLEAN", False), ("Abyss Rim Color", "RGBA", (1.0, 1.0, 1.0)),
         ("Abyss Rim Width", "FLOAT", 0.5), ("Abyss Rim Fade", "FLOAT", 0.5)]
ABYSS_MAPS = ("Base", "Base 2", "Detail", "Mask", "Charge", "Charge 2", "Charge Mask")


def abyss_group():
    g, gi, go, b = start("GI Abyss")
    sock(g, "Abyss", IN, BO, False)
    sock(g, "Abyss Maps", IN, CL)
    sock(g, "Abyss Area Mask", IN, C, WHITE)
    sock(g, "Abyss Area Mask Alpha", IN, F, 1.0)
    sock(g, "Surface", IN, BU)
    sock(g, "ID Params", IN, BU)
    sock(g, "Params", IN, BU)
    sock(g, "Vertex Color", IN, C, WHITE)
    sock(g, "Vertex Alpha", IN, F, 1.0)
    for n, t, d in ABYSS:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Surface", OUT, BU)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    G = gi.outputs
    b.new_frame("Monster_Abyss / Monster_TheAbyssXiuhcoatl: object space in Unity axes, time (triplanar scroll uses "
                "_Time.x = t / 20), UV0-3, view, camera distance", rows=9, color=(0.2, 0.2, 0.2))
    SU = b.unbundle(G["Surface"], SURF, "Surface")
    IP = b.unbundle(G["ID Params"], [("Emission Color", "RGBA"), ("Emission Scaler", "FLOAT")], "ID emission")
    P = b.unbundle(G["Params"], [("Emission Color", "RGBA"), ("Emission Scaler", "FLOAT")], "emission")
    t = fx_time(b)
    tx = b.m("DIVIDE", t, 20.0, label="_Time.x")
    tc = b.new("ShaderNodeTexCoord")
    Pu = unity_axes(b, tc.outputs["Object"])
    Nu = unity_axes(b, tc.outputs["Normal"])
    uvs = [b.new("ShaderNodeUVMap", "UV%d" % k, uv_map="UV%d" % k).outputs["UV"] for k in range(4)]
    geo = b.new("ShaderNodeNewGeometry")
    oi = b.new("ShaderNodeObjectInfo")
    ndv = b.v("DOT_PRODUCT", geo.outputs["Incoming"], b.v("NORMALIZE", SU["Normal"]), label="NV")
    xiu = b.m("GREATER_THAN", G["Abyss Mode"], 0.5, label="Xiuhcoatl mode")

    def sampler(name):
        ci, co = b.closure([("UV", "VECTOR")], [("Color", "RGBA"), ("Alpha", "FLOAT")], name)
        smp = b.evaluate(G["Abyss Maps"], [(name + " UV", "VECTOR", ci.outputs["UV"])], [(name, "RGBA"), (name + " Alpha", "FLOAT")],
                         name.lower() + " map")
        b.link(smp[name], co.inputs["Color"])
        b.link(smp[name + " Alpha"], co.inputs["Alpha"])
        return co.outputs[0]

    def tri(name, tiling, speed, fade):
        n = b.group("GI Triplanar", name + " triplanar", Sample=sampler(name), Position=Pu, Normal=Nu, Tiling=tiling,
                    Offset=b.v("FRACTION", b.v("SCALE", speed, scale=tx)), Speed=(0.0, 0.0, 0.0), Sharpness=fade, Time=0.0)
        return n.outputs["Color"], n.outputs["Alpha"]

    def tex(name, uv):
        r = b.evaluate(G["Abyss Maps"], [(name + " UV", "VECTOR", uv)], [(name, "RGBA"), (name + " Alpha", "FLOAT")], name.lower())
        return r[name], r[name + " Alpha"]

    def uvsel(idx, scale, off):
        return b.v("MULTIPLY_ADD", b.index_switch("VECTOR", idx, uvs, "UV set"), scale, off)

    b.new_frame("Base, Abyss: object triplanar (|n|^fade), channel 4 ? rgb : lerp(dark, light, ch); Xiuhcoatl: UV base .r "
                "(+ distance tiling swap, lerp to base 2 by vertex colour); x tint", rows=10, color=(0.15, 0.2, 0.25))
    bc, ba = tri("Base", G["Abyss Base Tiling"], G["Abyss Base Speed"], G["Abyss Base Fade"])
    bch = channel(b, bc, ba, G["Abyss Base Channel"])
    ba_ = b.mixc(b.m("COMPARE", G["Abyss Base Channel"], 4.0, 0.1), b.mixc(bch, G["Abyss Base Dark"], G["Abyss Base Light"]),
                 bc, "channel 4: rgb")
    sx, sy, _ = b.sepxyz(G["Abyss Base Speed"])
    f = b.xyz(b.m("FRACT", b.m("MULTIPLY", t, sx)), b.m("FRACT", b.m("MULTIPLY", t, sy)), 0.0)
    uvb = uvsel(G["Abyss Base UV"], G["Abyss Base Scale"], G["Abyss Base Offset"])
    bx = b.sep(tex("Base", b.v("ADD", uvb, f))[0])[0]
    cpos = b.new("ShaderNodeVectorTransform", "camera position", vector_type="POINT", convert_from="CAMERA", convert_to="WORLD")
    b.put(cpos.inputs["Vector"], (0.0, 0.0, 0.0))
    dc = b.sat(b.m("DIVIDE", b.m("SUBTRACT", b.v("DISTANCE", cpos.outputs["Vector"], oi.outputs["Location"]), G["Abyss Distance"]),
                   b.m("MAXIMUM", G["Abyss Distance Fade"], 1e-5)))
    bd = b.sep(tex("Base", b.v("ADD", b.v("SCALE", uvb, scale=G["Abyss Distance Scale"]), f))[0])[0]
    bx = b.switch("FLOAT", G["Abyss Distance Tiling"], bx, b.mixf(dc, bx, bd), "Abyss Distance Tiling")
    uvb2 = b.v("ADD", uvsel(G["Abyss Base 2 UV"], G["Abyss Base 2 Scale"], G["Abyss Base 2 Offset"]),
               b.v("SCALE", G["Abyss Base 2 Speed"], scale=t))
    b2 = b.sep(tex("Base 2", uvb2)[0])[0]
    vw = b.m("MULTIPLY", channel(b, G["Vertex Color"], G["Vertex Alpha"], G["Abyss Blend Channel"]), G["Abyss Blend Weight"])
    bx = b.mixf(vw, bx, b2, "base 2 by vertex colour")
    bxc = b.mixc(bx, G["Abyss Base Dark"], G["Abyss Base Light"], "Xiuhcoatl base")
    B = b.v("MULTIPLY", b.mixc(xiu, ba_, bxc, "mode"), G["Abyss Base Tint"], label="B")
    B = b.switch("RGBA", G["Abyss Base"], BLACK, B, "Abyss Base")
    b.new_frame("Detail: triplanar sparkles (Xiuhcoatl tiling / _TransformScale.x; channel, or rgb for Abyss channel 4) x tint "
                "x mask[ch] at UV0 / UV1 / screen * ST + frac(t * speed); add or multiply", rows=10, color=(0.2, 0.15, 0.25))
    dtil = b.v("DIVIDE", G["Abyss Detail Tiling"], b.xyz(*[b.m("MAXIMUM", G["Abyss Transform Scale"], 1e-5)] * 3))
    dcl, dal = tri("Detail", dtil, G["Abyss Detail Speed"], G["Abyss Detail Fade"])
    dch = channel(b, dcl, dal, G["Abyss Detail Channel"])
    rgb4 = b.m("MULTIPLY", b.m("COMPARE", G["Abyss Detail Channel"], 4.0, 0.1), b.m("SUBTRACT", 1.0, xiu))
    dt = b.v("MULTIPLY", b.mixc(rgb4, b.xyz(dch, dch, dch), dcl, "channel 4: rgb"), G["Abyss Detail Tint"])
    win = tc.outputs["Window"]
    kuv = b.index_switch("VECTOR", G["Abyss Mask UV Mode"], [uvs[0], uvs[1], win], "mask UV mode")
    kuv = b.v("ADD", b.v("MULTIPLY_ADD", kuv, G["Abyss Mask Scale"], G["Abyss Mask Offset"]),
              b.v("FRACTION", b.v("SCALE", G["Abyss Mask Speed"], scale=t)))
    mk, mka = tex("Mask", kuv)
    dt = b.switch("RGBA", G["Abyss Detail Mask"], dt, b.v("SCALE", dt, scale=channel(b, mk, mka, G["Abyss Mask Channel"])),
                  "Abyss Detail Mask")
    bdt = b.switch("RGBA", G["Abyss Detail Multiply"], b.v("ADD", dt, B), b.v("MULTIPLY", dt, B), "Abyss Detail Multiply")
    B = b.switch("RGBA", G["Abyss Detail"], B, bdt, "Abyss Detail")
    b.new_frame("Charge (Xiuhcoatl): lerp(charge.r, charge2.r, vertex colour) -> lerp(dark, light) x mask[ch]; facing mask "
                "sat((NV - (range - fade)) / fade); flowing bands sat((|frac(mask[ch] * tiling + phase) * 2 - 1| - range) / soft)",
                rows=10, color=(0.25, 0.2, 0.12))
    c1 = b.sep(tex("Charge", uvsel(G["Abyss Charge UV"], G["Abyss Charge Scale"], G["Abyss Charge Offset"]))[0])[0]
    c2 = b.sep(tex("Charge 2", uvsel(G["Abyss Charge 2 UV"], G["Abyss Charge 2 Scale"], G["Abyss Charge 2 Offset"]))[0])[0]
    cv = b.m("MULTIPLY", channel(b, G["Vertex Color"], G["Vertex Alpha"], G["Abyss Charge Blend Channel"]), G["Abyss Charge Blend Weight"])
    cc = b.mixf(cv, c1, c2, "charge blend")
    cm, cma = tex("Charge Mask", uvs[0])
    cco = b.v("SCALE", b.mixc(cc, G["Abyss Charge Dark"], G["Abyss Charge Light"]), scale=channel(b, cm, cma, G["Abyss Charge Mask Channel"]))
    rf = G["Abyss Charge Rim Fade"]
    rm = b.sat(b.m("DIVIDE", b.m("SUBTRACT", ndv, b.m("SUBTRACT", G["Abyss Charge Rim Range"], rf)), b.m("MAXIMUM", rf, 1e-5)))
    cco = b.switch("RGBA", G["Abyss Charge Rim Mask"], cco, b.v("SCALE", cco, scale=rm), "Abyss Charge Rim Mask")
    ph = b.switch("FLOAT", G["Abyss Charge Flow By Value"], b.m("MULTIPLY", t, G["Abyss Charge Flow Speed"]), G["Abyss Charge Flow Value"],
                  "flow by value")
    fx_ = b.m("MULTIPLY_ADD", b.m("FRACT", b.m("MULTIPLY_ADD", channel(b, cm, cma, G["Abyss Charge Flow Channel"]),
                                                G["Abyss Charge Flow Tiling"], ph)), 2.0, -1.0)
    fl = b.sat(b.m("DIVIDE", b.m("SUBTRACT", b.m("ABSOLUTE", fx_), G["Abyss Charge Flow Range"]),
                   b.m("MAXIMUM", G["Abyss Charge Flow Softness"], 1e-5)))
    cco = b.switch("RGBA", G["Abyss Charge Flow"], cco, b.v("SCALE", cco, scale=fl), "Abyss Charge Flow")
    B = b.switch("RGBA", G["Abyss Charge"], B, b.v("ADD", B, cco), "Abyss Charge")
    b.new_frame("Height colour: h = world height above origin - offset / UV0.v / UV1.v; x lerp(bottom, lerp(mid, top, tA), tB); "
                "rim + (1 - sat((NV - (width - fade)) / fade)) * colour", rows=10, color=(0.2, 0.22, 0.12))
    hw = b.m("SUBTRACT", b.m("SUBTRACT", b.sepxyz(geo.outputs["Position"])[2], b.sepxyz(oi.outputs["Location"])[2]),
             G["Abyss Height Offset"])
    h = b.index_switch("FLOAT", G["Abyss Height Mode"], [hw, b.sepxyz(uvs[0])[1], b.sepxyz(uvs[1])[1]], "height mode")
    tf = G["Abyss Top Fade"]
    ta = b.sat(b.m("DIVIDE", b.m("SUBTRACT", h, b.m("SUBTRACT", G["Abyss Top Range"], tf)), b.m("MAXIMUM", tf, 1e-5)))
    tb = b.sat(b.m("DIVIDE", b.m("SUBTRACT", h, G["Abyss Bottom Range"]), b.m("MAXIMUM", G["Abyss Bottom Fade"], 1e-5)))
    hc = b.mixc(tb, G["Abyss Bottom Color"], b.mixc(ta, G["Abyss Middle Color"], G["Abyss Top Color"], "top"), "height colour")
    B = b.switch("RGBA", G["Abyss Height Color"], B, b.v("MULTIPLY", B, hc), "Abyss Height Color")
    rf2 = G["Abyss Rim Fade"]
    rk = b.m("SUBTRACT", 1.0, b.sat(b.m("DIVIDE", b.m("SUBTRACT", ndv, b.m("SUBTRACT", G["Abyss Rim Width"], rf2)),
                                             b.m("MAXIMUM", rf2, 1e-5))))
    B = b.switch("RGBA", G["Abyss Rim"], B, b.v("ADD", B, b.v("SCALE", G["Abyss Rim Color"], scale=rk)), "Abyss Rim")
    B = b.v("SCALE", b.v("MULTIPLY", B, fx_tint(b)), scale=fx_bright(b), label="live brightness and tint")
    b.new_frame("Albedo A = lerp(lerp(lerp(albedo, luminance, desat * am), x tint, am), B, global lerp * am) (am = area mask, "
                "1 for Xiuhcoatl); skip emission part; emission recomputed from A", rows=9, color=(0.25, 0.2, 0.15))
    alb = SU["Albedo"]
    am = channel(b, G["Abyss Area Mask"], G["Abyss Area Mask Alpha"], G["Abyss Area Channel"])
    lum = b.v("DOT_PRODUCT", alb, (0.0397, 0.4580, 0.0061), label="luminance (game weights)")
    a1 = b.mixc(b.m("MULTIPLY", G["Abyss Desaturate"], am), alb, b.xyz(lum, lum, lum), "desaturate")
    a2 = b.mixc(am, a1, b.v("MULTIPLY", a1, G["Abyss Color Tint"]), "tint")
    A = b.mixc(b.m("MULTIPLY", G["Abyss Global Lerp"], am), a2, B, "abyss lerp")
    A = b.switch("RGBA", G["Abyss Skip Emission"], A, b.mixc(SU["Emission Alpha"], A, alb, "skip emission part"), "Abyss Skip Emission")
    em = b.v("MULTIPLY", b.v("SCALE", b.v("MULTIPLY", A, P["Emission Color"]), scale=P["Emission Scaler"]),
             b.v("SCALE", IP["Emission Color"], scale=IP["Emission Scaler"]), label="emission from A")
    gla = b.m("MULTIPLY", G["Abyss Global Lerp"], am, label="global lerp x am")
    sv4 = b.mixf(gla, SU["Emission Alpha"], 1.0, "SV4 lerp(ea, 1, GL am)")
    out = b.bundle([(n, t_, A if n == "Albedo" else em if n == "Emission" else sv4 if n == "Emission Alpha" else SU[n])
                    for n, t_ in SURF], "Surface")
    pre = b.switch("BOOLEAN", G["Abyss Lit"], G["Abyss"], False, "albedo mode")
    link(g, b.switch("BUNDLE", pre, G["Surface"], out, "Abyss"), "Surface", go)
    b.new_frame("Abyss Lit (Character_Uber_Abyss): the same lerp on the final lit colour C as a lit effect, first in the chain; "
                "skip emission lerps back to C by the emission alpha; emission alpha and shadow colour unchanged", rows=9,
                color=(0.22, 0.15, 0.2))
    ci, co = b.closure(LE_IN, LE_OUT, "Abyss Lit")
    c = ci.outputs["Color"]
    lc = b.v("DOT_PRODUCT", c, (0.0397, 0.4580, 0.0061), label="luminance (lit)")
    c1 = b.mixc(b.m("MULTIPLY", G["Abyss Desaturate"], am), c, b.xyz(lc, lc, lc), "desaturate (lit)")
    c2 = b.mixc(am, c1, b.v("MULTIPLY", c1, G["Abyss Color Tint"]), "tint (lit)")
    c3 = b.mixc(gla, c2, B, "abyss lerp (lit)")
    c3 = b.switch("RGBA", G["Abyss Skip Emission"], c3, b.mixc(ci.outputs["Emission Alpha"], c3, c, "skip emission (lit)"),
                  "Abyss Skip Emission")
    b.link(c3, co.inputs["Color"])
    b.link(ci.outputs["Emission Alpha"], co.inputs["Emission Alpha"])
    b.link(ci.outputs["Shadow Color"], co.inputs["Shadow Color"])
    link(g, co.outputs[0], "Lit Effect", go)
    link(g, b.switch("BOOLEAN", G["Abyss"], False, G["Abyss Lit"], "Abyss Lit on"), "On", go)
    finish(g, go, b)


UVMOVE_TEX = ("Noise", "Base", "Mask", "Mask 2")
UVMOVE = []
for _p in UVMOVE_TEX:
    UVMOVE += [("%s Scale" % _p, "VECTOR", ST1), ("%s Offset" % _p, "VECTOR", ST0), ("%s Speed" % _p, "VECTOR", ST0),
               ("%s Flip U" % _p, "BOOLEAN", False), ("%s Flip V" % _p, "BOOLEAN", False), ("%s Swap UV" % _p, "BOOLEAN", False)]
UVMOVE += [("Use Noise", "BOOLEAN", False), ("Noise Channel", "INT", 0), ("Noise Brightness", "FLOAT", 0.0), ("Noise Add", "FLOAT", 0.0),
           ("Base Color Channel", "INT", 0), ("Base Alpha Channel", "INT", 0), ("Base Alpha Scaler", "FLOAT", 1.0),
           ("Mask Channel", "INT", 0), ("Mask Scaler", "FLOAT", 1.0), ("Mask 2 Channel", "INT", 0), ("Mask 2 Scaler", "FLOAT", 1.0),
           ("Noise On Mask", "FLOAT", 0.0), ("Noise On Mask 2", "FLOAT", 0.0), ("Masks Add", "BOOLEAN", False),
           ("Mask Alpha Add", "BOOLEAN", False), ("Main Color", "RGBA", (1.0, 1.0, 1.0)), ("Main Color Alpha", "FLOAT", 1.0),
           ("Color Brightness", "FLOAT", 1.0), ("Alpha Brightness", "FLOAT", 1.0), ("Alpha", "FLOAT", 1.0),
           ("Day Color", "RGBA", (1.0, 1.0, 1.0)), ("Day Alpha", "FLOAT", 1.0), ("Use Vertex Color", "BOOLEAN", True),
           ("Use Mask", "BOOLEAN", True), ("Use Mask 2", "BOOLEAN", True), ("Noise On Base", "FLOAT", 1.0),
           ("Soft Edge", "BOOLEAN", False), ("Soft Edge Two Side", "BOOLEAN", False), ("Soft Edge Scale", "FLOAT", 1.0),
           ("Soft Edge Power", "FLOAT", 1.0)] + FADE + [("Blend Mode", "INT", 0), ("Cull Front", "BOOLEAN", False)]
UVMOVE_MAPS = []
for _p in UVMOVE_TEX:
    UVMOVE_MAPS += [(_p, "RGBA"), (_p + " Alpha", "FLOAT")]


def uv_move_group():
    g, gi, go, b = start("GI UV Move")
    sock(g, "UV Move Maps", IN, CL)
    for n, t, d in UVMOVE:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("UVmove_2Mask_New / UVmove_New (unlit): UV0 * ST + frac(t * speed), flips and swap per texture (clamp = "
                "Extend sampling); noise nd = brightness * (noise[ch] + offset) shifts base (x Noise On Base) and masks", rows=9,
                color=(0.2, 0.2, 0.2))
    t = fx_time(b)
    uv = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]

    def fxuv(p, extra=None):
        v = b.v("ADD", b.v("MULTIPLY_ADD", uv, G[p + " Scale"], G[p + " Offset"]), b.v("FRACTION", b.v("SCALE", G[p + " Speed"], scale=t)))
        if extra is not None:
            v = b.v("ADD", v, b.xyz(extra, extra, 0.0))
        x, y, _ = b.sepxyz(v)
        x = b.switch("FLOAT", G[p + " Flip U"], x, b.m("SUBTRACT", 1.0, x), "flip U")
        y = b.switch("FLOAT", G[p + " Flip V"], y, b.m("SUBTRACT", 1.0, y), "flip V")
        return b.switch("VECTOR", G[p + " Swap UV"], b.xyz(x, y, 0.0), b.xyz(y, x, 0.0), p + " swap")
    nz = b.evaluate(G["UV Move Maps"], [("Noise UV", "VECTOR", fxuv("Noise"))], [("Noise", "RGBA"), ("Noise Alpha", "FLOAT")], "noise")
    nd = b.m("MULTIPLY", G["Noise Brightness"], b.m("ADD", channel(b, nz["Noise"], nz["Noise Alpha"], G["Noise Channel"]), G["Noise Add"]))
    nd = b.switch("FLOAT", G["Use Noise"], 0.0, nd, "_NOISETEXTOGGLE_ON")
    mx = b.evaluate(G["UV Move Maps"], [("Base UV", "VECTOR", fxuv("Base", b.m("MULTIPLY", nd, G["Noise On Base"]))),
                                        ("Mask UV", "VECTOR", fxuv("Mask", b.m("MULTIPLY", nd, G["Noise On Mask"]))),
                                        ("Mask 2 UV", "VECTOR", fxuv("Mask 2", b.m("MULTIPLY", nd, G["Noise On Mask 2"])))],
                    UVMOVE_MAPS[2:], "base, masks")
    b.new_frame("Colour: base channel (0 rgb, 1 R, 2 G, 3 B, 4 A grey); alpha = base alpha channel x scaler (x or +) masks "
                "(k1 x k2 or k1 + k2); rgb = brightness * vertex colour * col * main colour * day; alpha saturated",
                rows=9, color=(0.25, 0.2, 0.12))
    br, bg, bb = b.sep(mx["Base"])
    bal = mx["Base Alpha"]
    col = b.index_switch("RGBA", G["Base Color Channel"], [mx["Base"], b.xyz(br, br, br), b.xyz(bg, bg, bg), b.xyz(bb, bb, bb),
                                                            b.xyz(bal, bal, bal)], "base colour channel")
    ab = b.m("MULTIPLY", b.index_switch("FLOAT", G["Base Alpha Channel"], [bal, br, bg, bb, 1.0], "base alpha channel"),
             G["Base Alpha Scaler"])
    k1 = b.m("MULTIPLY", channel(b, mx["Mask"], mx["Mask Alpha"], G["Mask Channel"]), G["Mask Scaler"])
    k2 = b.m("MULTIPLY", channel(b, mx["Mask 2"], mx["Mask 2 Alpha"], G["Mask 2 Channel"]), G["Mask 2 Scaler"])
    m = b.switch("FLOAT", G["Masks Add"], b.m("MULTIPLY", k1, k2), b.m("ADD", k1, k2), "masks add")
    m = b.switch("FLOAT", G["Use Mask 2"], k1, m, "Use Mask 2")
    a = b.switch("FLOAT", G["Mask Alpha Add"], b.m("MULTIPLY", ab, m), b.m("ADD", ab, m), "mask alpha add")
    a = b.switch("FLOAT", G["Use Mask"], ab, a, "Use Mask")
    b.new_frame("Soft edge a *= 1 - sat(scale * (1 - N.V)^power) (two side: |N.V|); distance fade", rows=8,
                color=(0.15, 0.2, 0.25))
    geo = b.new("ShaderNodeNewGeometry")
    fe = b.v("DOT_PRODUCT", geo.outputs["Incoming"], geo.outputs["Normal"], label="N.V")
    fe = b.switch("FLOAT", G["Soft Edge Two Side"], fe, b.m("ABSOLUTE", fe), "two side")
    se = b.m("SUBTRACT", 1.0, b.sat(b.m("MULTIPLY", G["Soft Edge Scale"], b.m("POWER", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, fe), 1e-4),
                                                                              G["Soft Edge Power"]))))
    a = b.m("MULTIPLY", a, b.switch("FLOAT", G["Soft Edge"], 1.0, se, "Soft Edge"))
    a = b.m("MULTIPLY", a, distance_fade(b, G))
    b.new_frame("Colour: rgb = brightness * vertex colour * col * main colour * day; alpha saturated", rows=8,
                color=(0.25, 0.2, 0.12))
    vcn = b.new("ShaderNodeVertexColor", "Vertex colour", layer_name="")
    vc = b.mixc(G["Use Vertex Color"], WHITE, b.powc(vcn.outputs["Color"], 1.0 / 2.2, "raw bytes"), "vertex colour")
    va = b.mixf(G["Use Vertex Color"], 1.0, vcn.outputs["Alpha"])
    rgb = b.v("MULTIPLY", b.v("MULTIPLY", b.v("MULTIPLY", vc, col), G["Main Color"]), G["Day Color"])
    rgb = b.v("MULTIPLY", b.v("SCALE", rgb, scale=b.m("MULTIPLY", G["Color Brightness"], fx_bright(b))), fx_tint(b), label="rgb")
    alpha = b.sat(b.m("MULTIPLY", b.m("MULTIPLY", b.m("MULTIPLY", G["Alpha"], a), b.m("MULTIPLY", G["Alpha Brightness"], G["Day Alpha"])),
                      b.m("MULTIPLY", va, G["Main Color Alpha"])))
    b.new_frame("Output: game blend mode and culling (GI Particle Blend)", rows=2, color=(0.2, 0.15, 0.25))
    pb = b.group("GI Particle Blend", Color=rgb, Alpha=alpha, Blend__Mode=G["Blend Mode"], Cull__Front=G["Cull Front"])
    link(g, pb.outputs["Shader"], "Shader", go)
    finish(g, go, b)


HAND = [("Tex %d %s" % (k, p), "VECTOR", d) for k in range(1, 6) for p, d in (("Scale", (1.0, 1.0, 0.0)), ("Offset", (0.0, 0.0, 0.0)),
                                                                       ("Speed", (0.0, 0.0, 0.0)))] + \
       [("Mask Scale", "VECTOR", (1.0, 1.0, 0.0)), ("Mask Offset", "VECTOR", (0.0, 0.0, 0.0)), ("Mask Speed U", "FLOAT", 0.0),
        ("Fresnel Color", "RGBA", (0.0, 0.0, 0.0, 1.0)), ("Fresnel Scale", "FLOAT", 0.0), ("Fresnel Power", "FLOAT", 5.0),
        ("Shadow Color", "RGBA", (0.0, 0.0, 0.0, 1.0)), ("Line Color", "RGBA", (1.0, 1.0, 1.0, 1.0)),
        ("Light Color", "RGBA", (1.0, 1.0, 1.0, 1.0)), ("Shadow Width", "FLOAT", 0.5), ("Top Mask Range", "FLOAT", 0.0),
        ("Top Line Range", "FLOAT", 0.0), ("Down Mask Range", "FLOAT", 0.0), ("Gradient Power", "FLOAT", 1.0),
        ("Gradient Scale", "FLOAT", 1.0), ("Blend Mode", "INT", 0), ("Cull Front", "BOOLEAN", False)]


def hand_effect_group():
    g, gi, go, b = start("GI Hand Effect")
    sock(g, "Hand Maps", IN, CL)
    for n, t, d in HAND:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("Cg_Asmoday_HandEffect (unlit): every sample on UV2 (TEXCOORD2); tex k at uv2 x scale + offset + t speed; mask at "
                "uv2 x ST + (t speed U, 0)", rows=8, color=(0.2, 0.2, 0.2))
    t = fx_time(b)
    uv2 = b.new("ShaderNodeUVMap", "UV2", uv_map="UV2").outputs["UV"]
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    ins = [("Tex %d UV" % k, "VECTOR", b.v("ADD", b.v("MULTIPLY_ADD", uv2, G["Tex %d Scale" % k], G["Tex %d Offset" % k]),
                                             b.v("SCALE", G["Tex %d Speed" % k], scale=t))) for k in range(1, 6)]
    ins.append(("Mask UV", "VECTOR", b.v("ADD", b.v("MULTIPLY_ADD", uv2, G["Mask Scale"], G["Mask Offset"]),
                                         b.xyz(b.m("MULTIPLY", t, G["Mask Speed U"]), 0.0, 0.0))))
    mx = b.evaluate(G["Hand Maps"], ins, list(HAND_MAPS), "hand maps")
    T = {k: b.sep(mx["Tex %d" % k]) for k in range(1, 6)}
    A = {k: mx["Tex %d Alpha" % k] for k in range(1, 4)}
    mr, mg, mb = b.sep(mx["Mask"])
    b.new_frame("Lines: line = max(t1.g, t2.g, t3.g, mask.g) - (t3.r mask.b + t1.r t2.r); alpha base = (t3.a mask.r + t1.a t2.a) x "
                "(uv0.x >= down range); top: p = t4.b t5.b, alpha x (p >= top mask), edge = alpha where top mask <= p < top line",
                rows=8, color=(0.15, 0.2, 0.25))
    line = b.m("SUBTRACT", b.m("MAXIMUM", b.m("MAXIMUM", b.m("MAXIMUM", T[1][1], T[2][1]), T[3][1]), mg),
               b.m("ADD", b.m("MULTIPLY", T[3][0], mb), b.m("MULTIPLY", T[1][0], T[2][0])), label="line")
    u0x, _, _ = b.sepxyz(uv0)
    base = b.m("MULTIPLY", b.m("ADD", b.m("MULTIPLY", A[3], mr), b.m("MULTIPLY", A[1], A[2])), ge(b, u0x, G["Down Mask Range"]),
               label="alpha base")
    p = b.m("MULTIPLY", T[4][2], T[5][2])
    top = ge(b, p, G["Top Mask Range"])
    base = b.m("MULTIPLY", base, top, label="alpha")
    edge = b.m("MULTIPLY", b.m("SUBTRACT", top, ge(b, p, G["Top Line Range"])), base, label="top edge")
    L = b.sat(b.m("MAXIMUM", line, edge), )
    b.new_frame("Two tone: lit = shadow width >= 1 - (N.sun .5 + .5); colour = lerp(shadow, light, lit) toward line colour by line; "
                "+ fresnel colour x sat(scale + (1 - N.V)^power); alpha = sat(a x scale x uv2.y^power)", rows=8, color=(0.25, 0.2, 0.15))
    geo = b.new("ShaderNodeNewGeometry")
    sun = b.v("NORMALIZE", b.group("GI Sun Dir", "Light direction").outputs["Dir"])
    ndl = b.m("MULTIPLY_ADD", b.v("DOT_PRODUCT", geo.outputs["Normal"], sun), 0.5, 0.5)
    lit = ge(b, G["Shadow Width"], b.m("SUBTRACT", 1.0, ndl), "lit")
    lc = b.mixc(L, G["Light Color"], G["Line Color"], "light to line")
    sc = b.mixc(L, G["Shadow Color"], G["Line Color"], "shadow to line")
    col = b.mixc(lit, sc, lc, "two tone")
    ndv = b.v("DOT_PRODUCT", geo.outputs["Normal"], geo.outputs["Incoming"])
    fr = b.sat(b.m("ADD", G["Fresnel Scale"], b.m("POWER", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, ndv), 1e-4), G["Fresnel Power"])))
    rgb = b.v("ADD", b.v("SCALE", G["Fresnel Color"], scale=fr), col, label="rgb")
    _, u2y, _ = b.sepxyz(uv2)
    alpha = b.sat(b.m("MULTIPLY", b.m("MULTIPLY", base, G["Gradient Scale"]), b.m("POWER", b.m("MAXIMUM", u2y, 1e-4), G["Gradient Power"])))
    rgb = b.v("MULTIPLY", b.v("SCALE", rgb, scale=fx_bright(b)), fx_tint(b), label="live tint")
    pb = b.group("GI Particle Blend", Color=rgb, Alpha=alpha, Blend__Mode=G["Blend Mode"], Cull__Front=G["Cull Front"])
    link(g, pb.outputs["Shader"], "Shader", go)
    finish(g, go, b)


def particle_blend_group():
    g, gi, go, b = start("GI Particle Blend")
    sock(g, "Color", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Alpha", IN, F, 1.0)
    sock(g, "Blend Mode", IN, I, 0)
    sock(g, "Cull Front", IN, BO, False)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("Blend mode: 0 alpha blend (SrcAlpha / OneMinusSrcAlpha), 1 additive (SrcAlpha / One), 2 opaque (One / "
                "Zero); Cull Front: only back faces drawn", rows=8, color=(0.2, 0.15, 0.25))
    rgb, alpha = G["Color"], G["Alpha"]
    em = b.new("ShaderNodeEmission")
    b.link(rgb, em.inputs["Color"])
    tr = b.new("ShaderNodeBsdfTransparent")
    mix = b.new("ShaderNodeMixShader")
    b.link(alpha, mix.inputs[0])
    b.link(tr.outputs[0], mix.inputs[1])
    b.link(em.outputs[0], mix.inputs[2])
    ema = b.new("ShaderNodeEmission", "rgb * alpha")
    b.link(b.v("SCALE", rgb, scale=alpha), ema.inputs["Color"])
    add = b.new("ShaderNodeAddShader", "additive")
    b.link(b.new("ShaderNodeBsdfTransparent").outputs[0], add.inputs[0])
    b.link(ema.outputs[0], add.inputs[1])
    sh = b.index_switch("SHADER", G["Blend Mode"], [mix.outputs[0], add.outputs[0], em.outputs[0]], "Blend Mode")
    geo = b.new("ShaderNodeNewGeometry")
    cut = b.new("ShaderNodeMixShader", "front faces hidden")
    b.link(geo.outputs["Backfacing"], cut.inputs[0])
    b.link(b.new("ShaderNodeBsdfTransparent").outputs[0], cut.inputs[1])
    b.link(sh, cut.inputs[2])
    link(g, b.switch("SHADER", G["Cull Front"], sh, cut.outputs[0], "Cull Front"), "Shader", go)
    finish(g, go, b)


FRESNEL_TEX = ("Normal", "Pattern", "Grain", "Mask")
FRESNEL = []
for _p in FRESNEL_TEX:
    FRESNEL += [("%s Scale" % _p, "VECTOR", ST1), ("%s Offset" % _p, "VECTOR", ST0),
                ("%s Flip U" % _p, "BOOLEAN", False), ("%s Flip V" % _p, "BOOLEAN", False), ("%s Swap UV" % _p, "BOOLEAN", False)]
FRESNEL += [("Use Normal Map", "BOOLEAN", False), ("Normal Intensity", "FLOAT", 1.0), ("Fresnel Scale", "FLOAT", 0.5),
            ("Fresnel Power", "FLOAT", 1.0), ("Use Pattern", "BOOLEAN", False), ("Pattern Channel", "INT", 1),
            ("Pattern Brightness", "FLOAT", 1.0), ("Glint", "BOOLEAN", False), ("Glint Frequency", "FLOAT", 1.0),
            ("Glint Brightness", "FLOAT", 0.5), ("Glint Add", "FLOAT", 0.0), ("Use Grain", "BOOLEAN", False),
            ("Grain Channel", "INT", 0), ("Grain Speed", "VECTOR", ST0), ("Use Mask", "BOOLEAN", False),
            ("Main Color", "RGBA", (1.0, 1.0, 1.0)), ("Main Color Alpha", "FLOAT", 1.0), ("Color Brightness", "FLOAT", 1.0),
            ("Alpha Brightness", "FLOAT", 1.0), ("Alpha", "FLOAT", 1.0), ("Day Color", "RGBA", (1.0, 1.0, 1.0)),
            ("Day Alpha", "FLOAT", 1.0), ("Use Vertex Color", "BOOLEAN", True), ("Blend Mode", "INT", 0),
            ("Cull Front", "BOOLEAN", False)]
FRESNEL_MAPS = []
for _p in FRESNEL_TEX:
    FRESNEL_MAPS += [(_p, "RGBA"), (_p + " Alpha", "FLOAT")]


def particle_fresnel_group():
    g, gi, go, b = start("GI Particle Fresnel")
    sock(g, "Fresnel Maps", IN, CL)
    for n, t, d in FRESNEL:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("Fresnal_New (unlit): UV0 * ST, flips and swap per texture (clamp = Extend sampling); grain scrolls t * "
                "speed", rows=9, color=(0.2, 0.2, 0.2))
    t = fx_time(b)
    uv = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]

    def fxuv(p, speed=None):
        v = b.v("MULTIPLY_ADD", uv, G[p + " Scale"], G[p + " Offset"])
        if speed is not None:
            v = b.v("ADD", v, b.v("SCALE", speed, scale=t))
        x, y, _ = b.sepxyz(v)
        x = b.switch("FLOAT", G[p + " Flip U"], x, b.m("SUBTRACT", 1.0, x), "flip U")
        y = b.switch("FLOAT", G[p + " Flip V"], y, b.m("SUBTRACT", 1.0, y), "flip V")
        return b.switch("VECTOR", G[p + " Swap UV"], b.xyz(x, y, 0.0), b.xyz(y, x, 0.0), p + " swap")
    mx = b.evaluate(G["Fresnel Maps"], [("Normal UV", "VECTOR", fxuv("Normal")), ("Pattern UV", "VECTOR", fxuv("Pattern")),
                                        ("Grain UV", "VECTOR", fxuv("Grain", G["Grain Speed"])),
                                        ("Mask UV", "VECTOR", fxuv("Mask"))], FRESNEL_MAPS, "fresnel maps")
    b.new_frame("Normal map (_NormalMapToggle): nt = tex * 2 - 1, xy * intensity, tangent frame of UV0; f = scale * (1 - "
                "N.V)^power (no saturate)", rows=8, color=(0.15, 0.2, 0.25))
    nx, ny, nz = b.sepxyz(b.v("MULTIPLY_ADD", mx["Normal"], (2.0, 2.0, 2.0), (-1.0, -1.0, -1.0)))
    k = G["Normal Intensity"]
    nt = b.v("MULTIPLY_ADD", b.xyz(b.m("MULTIPLY", nx, k), b.m("MULTIPLY", ny, k), nz), (0.5, 0.5, 0.5), (0.5, 0.5, 0.5),
             label="tangent normal")
    nm_ = b.new("ShaderNodeNormalMap", "normal map", space="TANGENT", uv_map="UV0")
    b.link(nt, nm_.inputs["Color"])
    geo = b.new("ShaderNodeNewGeometry")
    nw = b.switch("VECTOR", G["Use Normal Map"], geo.outputs["Normal"], nm_.outputs["Normal"], "Use Normal Map")
    ndv = b.v("DOT_PRODUCT", nw, geo.outputs["Incoming"], label="N.V")
    f = b.m("MULTIPLY", G["Fresnel Scale"], b.m("POWER", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, ndv), 1e-4), G["Fresnel Power"]),
            label="fresnel")
    b.new_frame("Pattern f = max(f, pattern[ch] * brightness * glint (0.5 + sin(t * freq) * bright + add)); grain f *= "
                "grain[ch]; mask alpha *= mask.r", rows=8, color=(0.25, 0.2, 0.12))
    glint = b.m("ADD", b.m("MULTIPLY_ADD", b.m("SINE", b.m("MULTIPLY", t, G["Glint Frequency"])), G["Glint Brightness"],
                           G["Glint Add"]), 0.5, label="glint")
    pt = b.m("MULTIPLY", channel(b, mx["Pattern"], mx["Pattern Alpha"], G["Pattern Channel"]), G["Pattern Brightness"])
    pt = b.m("MULTIPLY", pt, b.switch("FLOAT", G["Glint"], 1.0, glint, "Glint"))
    f = b.switch("FLOAT", G["Use Pattern"], f, b.m("MAXIMUM", f, pt), "_PATTERNTEXTOGGLE_ON")
    f = b.switch("FLOAT", G["Use Grain"], f, b.m("MULTIPLY", f, channel(b, mx["Grain"], mx["Grain Alpha"], G["Grain Channel"])),
                 "_GRAINTEXTOGGLE_ON")
    mk = b.switch("FLOAT", G["Use Mask"], 1.0, b.sep(mx["Mask"])[0], "_MASKTEXTOGGLE_ON")
    b.new_frame("Colour: rgb = brightness * main colour * vertex colour * f * day; alpha = Alpha * sat(alpha brightness * "
                "day.a * f * main.a * vc.a * mask)", rows=8, color=(0.25, 0.2, 0.12))
    vcn = b.new("ShaderNodeVertexColor", "Vertex colour", layer_name="")
    vc = b.mixc(G["Use Vertex Color"], WHITE, b.powc(vcn.outputs["Color"], 1.0 / 2.2, "raw bytes"), "vertex colour")
    va = b.mixf(G["Use Vertex Color"], 1.0, vcn.outputs["Alpha"])
    rgb = b.v("MULTIPLY", b.v("SCALE", b.v("MULTIPLY", b.v("MULTIPLY", G["Main Color"], vc), G["Day Color"]), scale=f),
              fx_tint(b))
    rgb = b.v("SCALE", rgb, scale=b.m("MULTIPLY", G["Color Brightness"], fx_bright(b)), label="rgb")
    a = b.m("MULTIPLY", b.m("MULTIPLY", f, b.m("MULTIPLY", G["Main Color Alpha"], va)), mk)
    alpha = b.m("MULTIPLY", G["Alpha"], b.sat(b.m("MULTIPLY", b.m("MULTIPLY", G["Alpha Brightness"], G["Day Alpha"]), a)),
                label="alpha")
    b.new_frame("Output: game blend mode and culling (GI Particle Blend)", rows=2, color=(0.2, 0.15, 0.25))
    pb = b.group("GI Particle Blend", Color=rgb, Alpha=alpha, Blend__Mode=G["Blend Mode"], Cull__Front=G["Cull Front"])
    link(g, pb.outputs["Shader"], "Shader", go)
    finish(g, go, b)


RAINCOAT_TEX = ("Base", "Music", "Ramp", "Music Ramp", "Detail", "Crystal Mask", "Crystal")
RAINCOAT = [("Base Scale", "VECTOR", ST1), ("Base Offset", "VECTOR", ST0), ("Base Channel", "INT", 0),
            ("Base Alpha Channel", "INT", 3), ("Tint Color", "RGBA", (1.0, 1.0, 1.0)),
            ("Fresnel Offset", "VECTOR", ST0), ("Fresnel Power", "FLOAT", 1.0), ("Fresnel Width", "FLOAT", 0.0),
            ("Fresnel Color", "RGBA", (0.0, 0.0, 0.0)),
            ("Music Scale", "VECTOR", ST1), ("Music Offset UV", "VECTOR", ST0), ("Music Columns", "FLOAT", 1.0),
            ("Music Rows", "FLOAT", 1.0), ("Music Speed", "FLOAT", 0.0), ("Music Start", "FLOAT", 0.0),
            ("Music Channel", "INT", 0), ("Music Amplitude", "FLOAT", 1.0), ("Music Amp Offset", "FLOAT", 0.0),
            ("Music Offset", "FLOAT", 0.0), ("Music Line Count", "FLOAT", 1.0), ("Music Count", "FLOAT", 1.0),
            ("Music Width", "FLOAT", 0.5), ("Music Line Range", "FLOAT", 0.5), ("Music Color", "RGBA", (0.0, 0.0, 0.0)),
            ("Detail Scale", "VECTOR", ST1), ("Detail Offset", "VECTOR", ST0), ("Detail Min", "FLOAT", 0.0),
            ("Detail Max", "FLOAT", 1.0), ("Pulse Speed", "FLOAT", 0.0), ("Pulse Min", "FLOAT", 1.0), ("Pulse Max", "FLOAT", 1.0),
            ("Crystal Mask Scale", "VECTOR", ST1), ("Crystal Mask Offset", "VECTOR", ST0), ("Crystal Speed", "VECTOR", ST0),
            ("Crystal Line Color", "RGBA", (0.0, 0.0, 0.0)), ("Crystal Line Channel", "INT", 0),
            ("Crystal Color", "RGBA", (0.0, 0.0, 0.0)), ("Crystal Noise Channel", "INT", 0), ("Crystal Face Channel", "INT", 0),
            ("Alpha", "FLOAT", 1.0), ("Day Color", "RGBA", (1.0, 1.0, 1.0)), ("Blend Mode", "INT", 0),
            ("Cull Front", "BOOLEAN", False)]
RAINCOAT_MAPS = []
for _p in RAINCOAT_TEX:
    RAINCOAT_MAPS += [(_p, "RGBA"), (_p + " Alpha", "FLOAT")]


def rain_coat_group():
    g, gi, go, b = start("GI Rain Coat")
    sock(g, "Rain Coat Maps", IN, CL)
    for n, t, d in RAINCOAT:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("RainCoat_Xilone UVs: base, detail, crystal mask = UV0 * ST; crystal = UV2 + t * speed; music = UV1 * ST "
                "into flipbook frame round(frac((t * speed + start) / n) * n)", rows=9, color=(0.2, 0.2, 0.2))
    t = fx_time(b)
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    uv1 = b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"]
    uv2 = b.new("ShaderNodeUVMap", "UV2", uv_map="UV2").outputs["UV"]
    st = lambda uv, p, o=None: b.v("MULTIPLY_ADD", uv, G[p + " Scale"], G[o or (p + " Offset")])
    muv = st(uv1, "Music", "Music Offset UV")
    cols, rows = G["Music Columns"], G["Music Rows"]
    total = b.m("MULTIPLY", cols, rows)
    frame = b.m("ROUND", b.m("MULTIPLY", b.m("FRACT", b.m("DIVIDE", b.m("MULTIPLY_ADD", t, G["Music Speed"], G["Music Start"]),
                                                             total)), total), label="flipbook frame")
    col = b.m("ROUND", b.m("MULTIPLY", b.m("FRACT", b.m("DIVIDE", frame, cols)), cols))
    row = b.m("ROUND", b.m("MULTIPLY", b.m("FRACT", b.m("DIVIDE", b.m("DIVIDE", b.m("SUBTRACT", frame, col), cols), rows)), rows))
    row = b.m("SUBTRACT", b.m("TRUNC", b.m("SUBTRACT", rows, 1.0)), row, label="row from top")
    mx, my, _ = b.sepxyz(muv)
    fuv = b.xyz(b.m("DIVIDE", b.m("ADD", mx, col), cols), b.m("DIVIDE", b.m("ADD", my, row), rows), 0.0, label="frame UV")
    base_uv = st(uv0, "Base")
    pre = b.evaluate(G["Rain Coat Maps"], [("Base UV", "VECTOR", base_uv), ("Music UV", "VECTOR", fuv),
                                            ("Ramp UV", "VECTOR", (0.0, 0.0, 0.0)), ("Music Ramp UV", "VECTOR", (0.0, 0.0, 0.0)),
                                            ("Detail UV", "VECTOR", st(uv0, "Detail")),
                                            ("Crystal Mask UV", "VECTOR", st(uv0, "Crystal Mask")),
                                            ("Crystal UV", "VECTOR", b.v("ADD", uv2, b.v("SCALE", G["Crystal Speed"], scale=t)))],
                     RAINCOAT_MAPS, "rain coat maps")
    b.new_frame("Music bars: amp = music[ch] * scale + offset; y = sat(offset + UV1.y); bar = (floor(lines * y) / lines >= "
                "amp) (1 - y); columns |frac(count u) - .5| <= width; gaps 2 v range >= |frac(lines v) - .5|",
                rows=9, color=(0.15, 0.2, 0.25))
    amp = b.m("MULTIPLY_ADD", channel(b, pre["Music"], pre["Music Alpha"], G["Music Channel"]), G["Music Amplitude"],
              G["Music Amp Offset"], label="amplitude")
    _, rv, _ = b.sepxyz(uv1)
    y0 = b.m("ADD", G["Music Offset"], rv)
    tz = b.m("TRUNC", y0)
    y = b.sat(b.m("SUBTRACT", b.sat(y0), tz))
    lines = G["Music Line Count"]
    h = b.m("DIVIDE", b.m("FLOOR", b.m("MULTIPLY", lines, y)), lines)
    bar = b.m("MULTIPLY", b.m("SUBTRACT", 1.0, b.m("GREATER_THAN", amp, h)),
              b.m("SUBTRACT", b.m("SUBTRACT", 1.0, y), tz), label="bar")
    su, sv, _ = b.sepxyz(muv)
    cw = b.m("SUBTRACT", 1.0, b.m("GREATER_THAN", b.m("ABSOLUTE", b.m("SUBTRACT", b.m("FRACT", b.m("MULTIPLY", G["Music Count"], su)),
                                                                        0.5)), G["Music Width"]), label="columns")
    gap = b.m("SUBTRACT", 1.0, b.m("GREATER_THAN", b.m("ABSOLUTE", b.m("SUBTRACT", b.m("FRACT", b.m("MULTIPLY", lines, sv)), 0.5)),
                                   b.m("MULTIPLY", b.m("MULTIPLY", sv, 2.0), G["Music Line Range"])), label="line gaps")
    mv = b.m("MULTIPLY", b.m("MULTIPLY", bar, cw), gap, label="music value")
    b.new_frame("Colour: ramp(base[ch]) * tint + (fresnel >= width) * fresnel colour + music ramp(value) * music colour * "
                "base.b * detail * |sin(t * pulse)| + crystal; times day colour", rows=9, color=(0.25, 0.2, 0.12))
    geo = b.new("ShaderNodeNewGeometry")
    ndv = b.sat(b.v("DOT_PRODUCT", b.v("ADD", geo.outputs["Incoming"], G["Fresnel Offset"]), geo.outputs["Normal"]))
    fr = b.m("POWER", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, ndv), 1e-4), G["Fresnel Power"], label="fresnel")
    edge = b.m("SUBTRACT", 1.0, b.m("LESS_THAN", fr, G["Fresnel Width"]), label="fresnel edge")
    bc = channel(b, pre["Base"], pre["Base Alpha"], G["Base Channel"])
    _, _, bb = b.sep(pre["Base"])
    mx2 = b.evaluate(G["Rain Coat Maps"], [("Base UV", "VECTOR", base_uv), ("Music UV", "VECTOR", fuv),
                                            ("Ramp UV", "VECTOR", b.xyz(bc, bc, 0.0)), ("Music Ramp UV", "VECTOR", b.xyz(mv, mv, 0.0)),
                                            ("Detail UV", "VECTOR", (0.0, 0.0, 0.0)), ("Crystal Mask UV", "VECTOR", (0.0, 0.0, 0.0)),
                                            ("Crystal UV", "VECTOR", (0.0, 0.0, 0.0))],
                     (("Ramp", "RGBA"), ("Music Ramp", "RGBA")), "ramps")
    body = b.v("MULTIPLY_ADD", mx2["Ramp"], G["Tint Color"], b.v("SCALE", G["Fresnel Color"], scale=edge), label="ramp and fresnel")
    _, _, db = b.sep(pre["Detail"])
    det = b.m("MULTIPLY_ADD", db, b.m("SUBTRACT", G["Detail Max"], G["Detail Min"]), G["Detail Min"], label="detail")
    pulse = b.m("MULTIPLY_ADD", b.m("ABSOLUTE", b.m("SINE", b.m("MULTIPLY", t, G["Pulse Speed"]))),
                b.m("SUBTRACT", G["Pulse Max"], G["Pulse Min"]), G["Pulse Min"], label="light pulse")
    mus = b.v("SCALE", b.v("MULTIPLY", mx2["Music Ramp"], G["Music Color"]), scale=b.m("MULTIPLY", b.m("MULTIPLY", bb, det), pulse),
              label="music colour")
    cr, _, _ = b.sep(pre["Crystal"])
    line = b.v("SCALE", G["Crystal Line Color"], scale=b.m("MULTIPLY", channel(b, pre["Crystal Mask"], pre["Crystal Mask Alpha"],
                                                                                 G["Crystal Line Channel"]), cr))
    face = b.m("MULTIPLY", channel(b, pre["Crystal"], pre["Crystal Alpha"], G["Crystal Noise Channel"]),
               channel(b, pre["Crystal Mask"], pre["Crystal Mask Alpha"], G["Crystal Face Channel"]))
    crys = b.v("ADD", b.v("SCALE", G["Crystal Color"], scale=face), line, label="crystal")
    rgb = b.v("MULTIPLY", b.v("ADD", b.v("ADD", body, mus), crys), G["Day Color"])
    rgb = b.v("SCALE", b.v("MULTIPLY", rgb, fx_tint(b)), scale=fx_bright(b), label="rgb")
    alpha = b.sat(b.m("MULTIPLY", G["Alpha"], channel(b, pre["Base"], pre["Base Alpha"], G["Base Alpha Channel"])))
    b.new_frame("Output: game blend mode and culling (GI Particle Blend)", rows=2, color=(0.2, 0.15, 0.25))
    pb = b.group("GI Particle Blend", Color=rgb, Alpha=alpha, Blend__Mode=G["Blend Mode"], Cull__Front=G["Cull Front"])
    link(g, pb.outputs["Shader"], "Shader", go)
    finish(g, go, b)


FLAMERIB_TEX = ("Fire 2", "Noise", "Ramp Weak", "Ramp Strong", "Fire Noise", "Fire", "Highlight", "Dissolve", "Mask", "Mask 2")
FLAMERIB_PASS1 = ("Fire 2", "Noise", "Fire Noise", "Highlight", "Dissolve", "Mask")
FLAMERIB = []
for _p in FLAMERIB_TEX:
    FLAMERIB += [(_p + " Scale", "VECTOR", ST1), (_p + " Offset", "VECTOR", ST0)]
    if _p not in ("Ramp Weak", "Ramp Strong", "Fire"):
        FLAMERIB += [(_p + " Speed", "VECTOR", ST0)]
    if _p not in ("Ramp Weak", "Ramp Strong"):
        FLAMERIB += [(_p + " Channel", "INT", 0)]
    if _p in ("Noise", "Highlight", "Dissolve", "Mask"):
        FLAMERIB += [(_p + " Back Offset", "FLOAT", 0.0)]
FLAMERIB += [("Fire 2 Fade In", "VECTOR", (0.0, 0.2, 0.0)), ("Fire 2 Fade Out", "VECTOR", (0.45, 1.1, 0.0)),
             ("Fire 2 Color", "RGBA", (0.0, 0.0, 0.0)), ("Ramp Power", "FLOAT", 1.0), ("Ramp Noise", "FLOAT", 0.0),
             ("Ramp Strong Mix", "FLOAT", 0.0), ("Ramp Brightness", "FLOAT", 1.0), ("Noise Strength", "FLOAT", 0.0),
             ("Noise Bias", "FLOAT", 0.0), ("Fire Noise Strength", "FLOAT", 0.0), ("Fire Sway Rate", "FLOAT", 0.0),
             ("Fire Sway", "FLOAT", 0.0), ("Fire Color", "RGBA", (1.0, 1.0, 1.0)), ("Highlight Start", "FLOAT", 0.8),
             ("Highlight End", "FLOAT", 0.5), ("Highlight Light", "FLOAT", 1.0), ("Highlight Dark", "FLOAT", 1.0),
             ("Highlight Soft", "FLOAT", 1.0), ("Highlight Range", "FLOAT", 0.0), ("Dissolve Shift", "VECTOR", ST0),
             ("Dissolve Soft", "FLOAT", 1.0), ("Dissolve Range", "FLOAT", 0.0), ("Dissolve Switch", "FLOAT", 0.0),
             ("Dissolve Edge Width", "FLOAT", 0.0), ("Dissolve Edge Color", "RGBA", (1.0, 1.0, 1.0)),
             ("Mask 2 Noise", "FLOAT", 0.0), ("Edge Blur", "FLOAT", 1.0), ("Edge Blur Power", "FLOAT", 0.0),
             ("Brightness", "RGBA", (1.0, 1.0, 1.0)), ("Day Color", "RGBA", (1.0, 1.0, 1.0)), ("Blend Mode", "INT", 0),
             ("Cull Front", "BOOLEAN", False)]
FLAMERIB_MAPS = []
for _p in FLAMERIB_TEX:
    FLAMERIB_MAPS += [(_p, "RGBA"), (_p + " Alpha", "FLOAT")]


FLAMERIB_BACK = {"Fire 2": 0.0, "Fire Noise": -0.25, "Mask 2": 1.0}
FLAMERIB_MOVE = ("Fire 2", "Noise", "Fire Noise", "Highlight", "Dissolve", "Mask", "Mask 2")
FLAMERIB_DIRECT = ("Blend Mode", "Cull Front")
FLAMERIB_UVS = [("UV0", "VECTOR"), ("U", "FLOAT"), ("Time", "FLOAT")] + [(_p + " UV", "VECTOR") for _p in FLAMERIB_MOVE]
FLAMERIB_FIRST = [(_p, "FLOAT") for _p in FLAMERIB_PASS1]
FLAMERIB_SECOND = [("Ramp Weak", "RGBA"), ("Ramp Strong", "RGBA"), ("Fire", "FLOAT"), ("Mask 2", "FLOAT")]
FLAMERIB_CUT = [("Keep", "FLOAT"), ("Edge", "FLOAT")]


def flame_values(b, src, *starts):
    return b.unbundle(src, [(n, t) for n, t, d in FLAMERIB if n not in FLAMERIB_DIRECT and n.startswith(starts)], "Params")


def flame_ribbon_values_group():
    g, gi, go, b = start("GI Flame Ribbon Values")
    vals = [(n, t, d) for n, t, d in FLAMERIB if n not in FLAMERIB_DIRECT]
    for n, t, d in vals:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Params", OUT, BU)
    G = gi.outputs
    b.new_frame("Params", rows=1, color=(0.25, 0.2, 0.15), colw=300)
    link(g, b.bundle([(n, t, G[n]) for n, t, d in vals], "Params"), "Params", go)
    finish(g, go, b)


def flame_ribbon_uvs_group():
    g, gi, go, b = start("GI Flame Ribbon UVs")
    sock(g, "Params", IN, BU)
    sock(g, "UVs", OUT, BU)
    G = gi.outputs
    b.new_frame("Moving UV", rows=6, color=(0.22, 0.15, 0.2))
    ci, co = b.closure([("Scale", "VECTOR"), ("Offset", "VECTOR"), ("Speed", "VECTOR"), ("Back", "FLOAT")], [("UV", "VECTOR")], "Moving UV")
    t = fx_time(b)
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    x, y, _ = b.sepxyz(b.v("MULTIPLY_ADD", uv0, ci.outputs["Scale"], ci.outputs["Offset"]))
    y = b.switch("FLOAT", b.new("ShaderNodeNewGeometry").outputs["Backfacing"], y, b.m("SUBTRACT", ci.outputs["Back"], y), "back face v")
    b.put(co.inputs["UV"], b.v("ADD", b.xyz(x, y, 0.0), b.v("FRACTION", b.v("SCALE", ci.outputs["Speed"], scale=t))))
    b.new_frame("Map UVs", rows=4, color=(0.2, 0.2, 0.2), colw=300)
    P = flame_values(b, G["Params"], *FLAMERIB_MOVE)
    out = {}
    for p in FLAMERIB_MOVE:
        back = FLAMERIB_BACK[p] if p in FLAMERIB_BACK else P[p + " Back Offset"]
        out[p] = b.evaluate(co.outputs[0], [("Scale", "VECTOR", P[p + " Scale"]), ("Offset", "VECTOR", P[p + " Offset"]),
                                            ("Speed", "VECTOR", P[p + " Speed"]), ("Back", "FLOAT", back)], [("UV", "VECTOR")], p + " UV")["UV"]
    out["Dissolve"] = b.v("ADD", out["Dissolve"], P["Dissolve Shift"], label="dissolve shift")
    vals = {p + " UV": v for p, v in out.items()}
    vals.update({"UV0": uv0, "U": b.sepxyz(uv0)[0], "Time": t})
    link(g, b.bundle([(n, ty, vals[n]) for n, ty in FLAMERIB_UVS], "UVs"), "UVs", go)
    finish(g, go, b)


def flame_ribbon_maps(b, clos, uvs, outs, label):
    return b.evaluate(clos, [(p + " UV", "VECTOR", uvs.get(p, (0.0, 0.0, 0.0))) for p in FLAMERIB_TEX], outs, label)


def flame_ribbon_maps_group():
    g, gi, go, b = start("GI Flame Ribbon Maps")
    sock(g, "Flame Ribbon Maps", IN, CL)
    sock(g, "Params", IN, BU)
    sock(g, "UVs", IN, BU)
    sock(g, "Masks", OUT, BU)
    G = gi.outputs
    b.new_frame("Maps", rows=4, color=(0.2, 0.2, 0.2), colw=300)
    U = b.unbundle(G["UVs"], FLAMERIB_UVS, "UVs")
    P = b.unbundle(G["Params"], [(p + " Channel", "INT") for p in FLAMERIB_PASS1], "Params")
    tex = flame_ribbon_maps(b, G["Flame Ribbon Maps"], {p: U[p + " UV"] for p in FLAMERIB_PASS1},
                            [(p, "RGBA") for p in FLAMERIB_PASS1] + [(p + " Alpha", "FLOAT") for p in FLAMERIB_PASS1], "first maps")
    picks = [(p, "FLOAT", b.group("GI Channel Pick", p, Color=tex[p], Alpha=tex[p + " Alpha"], Channel=P[p + " Channel"]).outputs["Value"])
             for p in FLAMERIB_PASS1]
    link(g, b.bundle(picks, "Masks"), "Masks", go)
    finish(g, go, b)


def flame_ribbon_warp_group():
    g, gi, go, b = start("GI Flame Ribbon Warp")
    sock(g, "Flame Ribbon Maps", IN, CL)
    sock(g, "Params", IN, BU)
    sock(g, "UVs", IN, BU)
    sock(g, "Masks", IN, BU)
    sock(g, "Warped", OUT, BU)
    G = gi.outputs
    U = b.unbundle(G["UVs"], FLAMERIB_UVS, "UVs")
    M = b.unbundle(G["Masks"], FLAMERIB_FIRST, "Masks")
    P = flame_values(b, G["Params"], "Noise ", "Ramp ", "Fire ", "Mask 2 ")
    b.new_frame("Ramp UV", rows=6, color=(0.15, 0.2, 0.25))
    n = b.m("MULTIPLY_ADD", M["Noise"], P["Noise Strength"], P["Noise Bias"], label="noise")
    rx, ry, _ = b.sepxyz(b.v("MULTIPLY_ADD", U["UV0"], P["Ramp Weak Scale"], P["Ramp Weak Offset"]))
    pw = lambda x: b.m("POWER", b.m("MAXIMUM", x, 1e-4), P["Ramp Power"])
    kn = b.m("MULTIPLY", P["Ramp Noise"], n)
    ramp_uv = b.xyz(b.m("ADD", pw(rx), kn), b.m("ADD", pw(b.m("MULTIPLY", ry, b.m("SUBTRACT", 1.0, ry))), kn), 0.0, label="ramp UV")
    b.new_frame("Fire UV", rows=5, color=(0.25, 0.2, 0.12))
    fx, fy, _ = b.sepxyz(b.v("MULTIPLY_ADD", U["UV0"], P["Fire Scale"], P["Fire Offset"]))
    fx = b.m("MULTIPLY_ADD", b.m("SINE", b.m("MULTIPLY", U["Time"], P["Fire Sway Rate"])), P["Fire Sway"], fx, label="fire sway")
    fn = b.m("MULTIPLY", M["Fire Noise"], P["Fire Noise Strength"])
    fire_uv = b.v("ADD", b.xyz(fx, fy, 0.0), b.xyz(fn, fn, 0.0), label="fire UV")
    b.new_frame("Mask 2 UV", rows=3, color=(0.2, 0.22, 0.12))
    m2n = b.m("MULTIPLY", n, P["Mask 2 Noise"])
    m2_uv = b.v("ADD", U["Mask 2 UV"], b.xyz(m2n, m2n, 0.0), label="mask 2 UV")
    b.new_frame("Warped maps", rows=4, color=(0.2, 0.2, 0.2), colw=300)
    tex = flame_ribbon_maps(b, G["Flame Ribbon Maps"], {"Ramp Weak": ramp_uv, "Ramp Strong": ramp_uv, "Fire": fire_uv, "Mask 2": m2_uv},
                            [("Ramp Weak", "RGBA"), ("Ramp Strong", "RGBA"), ("Fire", "RGBA"), ("Fire Alpha", "FLOAT"),
                             ("Mask 2", "RGBA"), ("Mask 2 Alpha", "FLOAT")], "second maps")
    vals = {"Ramp Weak": tex["Ramp Weak"], "Ramp Strong": tex["Ramp Strong"]}
    for p in ("Fire", "Mask 2"):
        vals[p] = b.group("GI Channel Pick", p, Color=tex[p], Alpha=tex[p + " Alpha"], Channel=P[p + " Channel"]).outputs["Value"]
    link(g, b.bundle([(k, ty, vals[k]) for k, ty in FLAMERIB_SECOND], "Warped"), "Warped", go)
    finish(g, go, b)


def flame_ribbon_color_group():
    g, gi, go, b = start("GI Flame Ribbon Colour")
    sock(g, "Params", IN, BU)
    sock(g, "UVs", IN, BU)
    sock(g, "Masks", IN, BU)
    sock(g, "Warped", IN, BU)
    sock(g, "Color", OUT, C)
    G = gi.outputs
    P = flame_values(b, G["Params"], "Ramp ", "Fire ", "Highlight ")
    u = b.unbundle(G["UVs"], FLAMERIB_UVS, "UVs")["U"]
    M = b.unbundle(G["Masks"], FLAMERIB_FIRST, "Masks")
    W = b.unbundle(G["Warped"], FLAMERIB_SECOND, "Warped")
    b.new_frame("Fade", rows=4, color=(0.22, 0.15, 0.2))
    ci, co = b.closure([("X", "FLOAT"), ("Low", "FLOAT"), ("High", "FLOAT")], [("Value", "FLOAT")], "Fade")
    b.put(co.inputs["Value"], smooth01(b, b.sat(b.m("DIVIDE", b.m("SUBTRACT", ci.outputs["X"], ci.outputs["Low"]),
                                                    b.m("SUBTRACT", ci.outputs["High"], ci.outputs["Low"])))))
    fade = lambda x, lo, hi, label: b.evaluate(co.outputs[0], [("X", "FLOAT", x), ("Low", "FLOAT", lo), ("High", "FLOAT", hi)],
                                               [("Value", "FLOAT")], label)["Value"]
    b.new_frame("Ramp and fire", rows=4, color=(0.25, 0.2, 0.12))
    ramp = b.v("ADD", W["Ramp Weak"], b.v("SCALE", b.v("SUBTRACT", W["Ramp Strong"], W["Ramp Weak"]), scale=P["Ramp Strong Mix"]), label="ramp")
    rb = b.v("SCALE", ramp, scale=P["Ramp Brightness"])
    c = b.v("ADD", rb, b.v("SCALE", b.v("SUBTRACT", P["Fire Color"], rb), scale=W["Fire"]), label="fire colour")
    b.new_frame("Highlight", rows=6, color=(0.15, 0.2, 0.25))
    soft = P["Highlight Soft"]
    hs = b.m("MINIMUM", fade(u, P["Highlight Start"], P["Highlight End"], "along the ribbon"), 1.0)
    hk = b.m("MULTIPLY_ADD", b.m("SUBTRACT", 1.0, P["Highlight Range"]), b.m("SUBTRACT", -1.0, soft), soft)
    hl = b.m("MULTIPLY", hs, b.sat(b.m("SUBTRACT", b.m("MULTIPLY", M["Highlight"], soft), hk)), label="highlight")
    lit = b.v("SCALE", c, scale=P["Highlight Light"])
    c = b.v("ADD", lit, b.v("SCALE", b.v("SUBTRACT", b.v("SCALE", c, scale=P["Highlight Dark"]), lit), scale=hl), label="highlight colour")
    b.new_frame("Fire 2", rows=5, color=(0.25, 0.15, 0.15))
    in_lo, in_hi, _ = b.sepxyz(P["Fire 2 Fade In"])
    out_lo, out_hi, _ = b.sepxyz(P["Fire 2 Fade Out"])
    f2 = b.m("MULTIPLY", b.m("MULTIPLY", M["Fire 2"], fade(b.m("SUBTRACT", 1.0, u), in_lo, in_hi, "fade in")),
             fade(u, out_lo, out_hi, "fade out"), label="fire 2")
    link(g, b.v("ADD", c, b.v("SCALE", P["Fire 2 Color"], scale=f2)), "Color", go)
    finish(g, go, b)


def flame_ribbon_dissolve_group():
    g, gi, go, b = start("GI Flame Ribbon Dissolve")
    sock(g, "Params", IN, BU)
    sock(g, "UVs", IN, BU)
    sock(g, "Masks", IN, BU)
    sock(g, "Dissolve", OUT, BU)
    G = gi.outputs
    P = flame_values(b, G["Params"], "Dissolve ")
    u = b.unbundle(G["UVs"], FLAMERIB_UVS, "UVs")["U"]
    M = b.unbundle(G["Masks"], FLAMERIB_FIRST, "Masks")
    b.new_frame("Mask and switch", rows=5, color=(0.2, 0.22, 0.12))
    sw = b.sat(b.m("MULTIPLY", b.m("SUBTRACT", u, b.m("SUBTRACT", P["Dissolve Switch"], 0.25)), 2.0))
    base = b.m("ADD", M["Mask"], b.m("MAXIMUM", b.m("SUBTRACT", 1.0, smooth01(b, sw)), 0.0), label="mask and switch")
    b.new_frame("Dissolve cut", rows=5, color=(0.22, 0.15, 0.2))
    ci, co = b.closure([("Range", "FLOAT")], [("Cut", "FLOAT")], "Dissolve cut")
    ds = P["Dissolve Soft"]
    k = b.m("MULTIPLY_ADD", b.sat(b.m("SUBTRACT", 1.0, b.m("ADD", ci.outputs["Range"], base))), b.m("SUBTRACT", -1.0, ds), ds)
    b.put(co.inputs["Cut"], b.sat(b.m("SUBTRACT", b.m("MULTIPLY", M["Dissolve"], ds), k)))
    cut = lambda x, label: b.evaluate(co.outputs[0], [("Range", "FLOAT", x)], [("Cut", "FLOAT")], label)["Cut"]
    b.new_frame("Keep and edge", rows=4, color=(0.25, 0.2, 0.12))
    keep = cut(P["Dissolve Range"], "keep")
    outer = cut(b.m("ADD", P["Dissolve Range"], P["Dissolve Edge Width"]), "outer")
    edge = b.m("MULTIPLY", b.m("SUBTRACT", keep, outer), smooth01(b, b.sat(b.m("MULTIPLY", b.m("SUBTRACT", u, 0.6), -5.0))), label="dissolve edge")
    link(g, b.bundle([("Keep", "FLOAT", keep), ("Edge", "FLOAT", edge)], "Dissolve"), "Dissolve", go)
    finish(g, go, b)


def flame_ribbon_output_group():
    g, gi, go, b = start("GI Flame Ribbon Output")
    sock(g, "Color", IN, C, (1.0, 1.0, 1.0))
    sock(g, "Params", IN, BU)
    sock(g, "Warped", IN, BU)
    sock(g, "Dissolve", IN, BU)
    sock(g, "Blend Mode", IN, I, 0)
    sock(g, "Cull Front", IN, BO, False)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    P = flame_values(b, G["Params"], "Dissolve Edge Color", "Edge ", "Brightness", "Day Color")
    D = b.unbundle(G["Dissolve"], FLAMERIB_CUT, "Dissolve")
    m2 = b.unbundle(G["Warped"], FLAMERIB_SECOND, "Warped")["Mask 2"]
    b.new_frame("Final colour", rows=5, color=(0.25, 0.2, 0.12))
    c = b.v("ADD", G["Color"], b.v("SCALE", b.v("SUBTRACT", P["Dissolve Edge Color"], G["Color"]), scale=D["Edge"]), label="edge colour")
    rgb = b.v("MULTIPLY", b.v("MULTIPLY", c, P["Brightness"]), P["Day Color"])
    rgb = b.v("SCALE", b.v("MULTIPLY", rgb, fx_tint(b)), scale=fx_bright(b), label="rgb")
    b.new_frame("Alpha", rows=5, color=(0.2, 0.2, 0.25))
    geo = b.new("ShaderNodeNewGeometry")
    ndv = b.m("MAXIMUM", b.m("ABSOLUTE", b.v("DOT_PRODUCT", geo.outputs["Normal"], geo.outputs["Incoming"])), 1e-4)
    eb = b.m("DIVIDE", b.m("POWER", ndv, P["Edge Blur Power"]), P["Edge Blur"], clamp=True, label="edge blur")
    alpha = b.m("MULTIPLY", b.m("MULTIPLY", D["Keep"], m2), eb, clamp=True, label="alpha")
    b.new_frame("Blend", rows=2, color=(0.2, 0.15, 0.25))
    pb = b.group("GI Particle Blend", Color=rgb, Alpha=alpha, Blend__Mode=G["Blend Mode"], Cull__Front=G["Cull Front"])
    link(g, pb.outputs["Shader"], "Shader", go)
    finish(g, go, b)


def flame_ribbon_group():
    g, gi, go, b = start("GI Flame Ribbon")
    sock(g, "Flame Ribbon Maps", IN, CL)
    for n, t, d in FLAMERIB:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("Game values", rows=1, color=(0.25, 0.2, 0.15), colw=320)
    P = b.group("GI Flame Ribbon Values", "Params", **{n.replace(" ", "__"): G[n] for n, t, d in FLAMERIB if n not in FLAMERIB_DIRECT}).outputs["Params"]
    b.new_frame("Maps", rows=1, color=(0.2, 0.2, 0.2), colw=320)
    U = b.group("GI Flame Ribbon UVs", "UVs", Params=P).outputs["UVs"]
    M = b.group("GI Flame Ribbon Maps", "Maps", Flame__Ribbon__Maps=G["Flame Ribbon Maps"], Params=P, UVs=U).outputs["Masks"]
    W = b.group("GI Flame Ribbon Warp", "Warped maps", Flame__Ribbon__Maps=G["Flame Ribbon Maps"], Params=P, UVs=U, Masks=M).outputs["Warped"]
    b.new_frame("Colour and dissolve", rows=2, color=(0.25, 0.2, 0.12), colw=320)
    c = b.group("GI Flame Ribbon Colour", "Colour", Params=P, UVs=U, Masks=M, Warped=W).outputs["Color"]
    D = b.group("GI Flame Ribbon Dissolve", "Dissolve", Params=P, UVs=U, Masks=M).outputs["Dissolve"]
    b.new_frame("Output", rows=1, color=(0.2, 0.15, 0.25), colw=320)
    out = b.group("GI Flame Ribbon Output", "Output", Color=c, Params=P, Warped=W, Dissolve=D, Blend__Mode=G["Blend Mode"], Cull__Front=G["Cull Front"])
    link(g, out.outputs["Shader"], "Shader", go)
    finish(g, go, b, barrier=False)


RAMP_TEX = ("Noise", "Base", "Dissolve", "Mask", "Second Mask")
RAMP = []
for _p in RAMP_TEX:
    RAMP += [("%s Scale" % _p, "VECTOR", ST1), ("%s Offset UV" % _p if _p == "Noise" else "%s Offset" % _p, "VECTOR", ST0),
             ("%s Speed" % _p, "VECTOR", ST0), ("%s UV Set" % _p, "INT", 0), ("%s Flip U" % _p, "BOOLEAN", False),
             ("%s Flip V" % _p, "BOOLEAN", False), ("%s Swap UV" % _p, "BOOLEAN", False), ("%s Channel" % _p, "INT", 0),
             ("%s Invert" % _p, "BOOLEAN", False)]
RAMP += [("Use Noise", "BOOLEAN", False), ("Noise Brightness", "FLOAT", 0.0), ("Noise Offset", "FLOAT", 0.0),
         ("Noise On Base", "FLOAT", 0.0), ("Noise On Dissolve", "FLOAT", 0.0), ("Noise On Mask", "FLOAT", 0.0),
         ("Base Alpha Channel", "INT", 3), ("Base Alpha Invert", "BOOLEAN", False), ("Base Alpha Brightness", "FLOAT", 1.0),
         ("Base Gradient Offset", "FLOAT", 0.0), ("Base Gradient Softness", "FLOAT", 1.0), ("Use Base Ramp", "BOOLEAN", False),
         ("Lerp Color Dark", "RGBA", (0.5, 0.5, 0.5)), ("Lerp Color Light", "RGBA", (1.0, 1.0, 1.0)),
         ("Base Color", "RGBA", (1.0, 1.0, 1.0)), ("Base Grade", "BOOLEAN", False), ("Base Saturation", "FLOAT", 1.0),
         ("Base Contrast", "FLOAT", 1.0),
         ("Use Dissolve", "BOOLEAN", False), ("Dissolve Value", "FLOAT", 0.0), ("Vertex Alpha Dissolve", "BOOLEAN", False),
         ("Dissolve Edge Fade", "FLOAT", 0.1), ("Dissolve Edge Color", "RGBA", (1.0, 1.0, 1.0)),
         ("Dissolve Edge Width", "FLOAT", 0.0), ("Dissolve Edge Color Fade", "FLOAT", 0.1),
         ("Use Edge Color Ramp", "BOOLEAN", False), ("Direction Dissolve", "BOOLEAN", False), ("Direction Mode", "INT", 0),
         ("Direction Value", "FLOAT", 0.0), ("Vertex Alpha Direction", "BOOLEAN", False), ("Direction", "VECTOR", (1.0, 0.0, 0.0)),
         ("Direction Noise Weight", "FLOAT", 0.0),
         ("Use Mask", "BOOLEAN", False), ("Mask Gradient Offset", "FLOAT", 0.0), ("Mask Gradient Softness", "FLOAT", 1.0),
         ("Mask Add", "BOOLEAN", False),
         ("Use Second Mask", "BOOLEAN", False), ("Second Mask Noise", "FLOAT", 0.0), ("Second Mask Gradient Offset", "FLOAT", 0.0),
         ("Second Mask Gradient Softness", "FLOAT", 1.0), ("Second Mask Add", "BOOLEAN", False),
         ("Use Fresnel", "BOOLEAN", False), ("Fresnel Color Range", "FLOAT", 0.5), ("Fresnel Color Edge Fade", "FLOAT", 0.1),
         ("Fresnel Color", "RGBA", (1.0, 1.0, 1.0)), ("Fresnel Color Alpha", "FLOAT", 1.0), ("Fresnel Blend Mode", "INT", 1),
         ("Fresnel Color Invert", "BOOLEAN", False), ("Use Fresnel Ramp", "BOOLEAN", False), ("Fresnel Alpha", "BOOLEAN", False),
         ("Fresnel Alpha Range", "FLOAT", 0.25), ("Fresnel Alpha Edge Fade", "FLOAT", 0.5), ("Fresnel Alpha Invert", "BOOLEAN", False),
         ("Depth Fade", "BOOLEAN", False), ("Depth Fade Scale", "FLOAT", 1.0), ("Depth Fade Thresh", "FLOAT", 1.0),
         ("Main Color", "RGBA", (1.0, 1.0, 1.0)), ("Color Brightness", "FLOAT", 1.0), ("Alpha Brightness", "FLOAT", 1.0),
         ("Alpha", "FLOAT", 1.0), ("Day Color", "RGBA", (1.0, 1.0, 1.0)), ("Day Alpha", "FLOAT", 1.0),
         ("Use Vertex Color", "BOOLEAN", False), ("Use Vertex Alpha", "BOOLEAN", False), ("Dither Alpha", "FLOAT", 1.0),
         ("Alpha Clip", "BOOLEAN", False), ("Cutoff", "FLOAT", 0.1), ("Blend Mode", "INT", 0), ("Cull Front", "BOOLEAN", False)]
RAMP_MAPS = []
for _p in RAMP_TEX:
    RAMP_MAPS += [(_p, "RGBA"), (_p + " Alpha", "FLOAT")]
RAMP_MAPS += [("Base Ramp", "RGBA"), ("Edge Ramp", "RGBA"), ("Fresnel Ramp", "RGBA")]


def particle_ramp_group():
    g, gi, go, b = start("GI Particle Ramp")
    sock(g, "Ramp Maps", IN, CL)
    for n, t, d in RAMP:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("Texture UVs: UV set (0 UV0, 1 UV1, 2 screen) * ST + frac(t * speed) + noise * k, then flip U, flip V, "
                "swap (clamp = Extend sampling)", rows=9, color=(0.2, 0.2, 0.2))
    t = fx_time(b)
    sets = [b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"], b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"],
            b.new("ShaderNodeTexCoord", "screen").outputs["Window"]]

    def fxuv(p, extra=None):
        off = G[p + (" Offset UV" if p == "Noise" else " Offset")]
        uv = b.index_switch("VECTOR", G[p + " UV Set"], sets, p + " UV set")
        v = b.v("ADD", b.v("MULTIPLY_ADD", uv, G[p + " Scale"], off), b.v("FRACTION", b.v("SCALE", G[p + " Speed"], scale=t)))
        if extra is not None:
            v = b.v("ADD", v, b.xyz(extra, extra, 0.0))
        x, y, _ = b.sepxyz(v)
        x = b.switch("FLOAT", G[p + " Flip U"], x, b.m("SUBTRACT", 1.0, x), "flip U")
        y = b.switch("FLOAT", G[p + " Flip V"], y, b.m("SUBTRACT", 1.0, y), "flip V")
        return b.switch("VECTOR", G[p + " Swap UV"], b.xyz(x, y, 0.0), b.xyz(y, x, 0.0), p + " swap")

    def pick(px, p):
        v = channel(b, px[p], px[p + " Alpha"], G[p + " Channel"])
        return b.switch("FLOAT", G[p + " Invert"], v, b.m("SUBTRACT", 1.0, v), p + " invert")
    nz = b.evaluate(G["Ramp Maps"], [("Noise UV", "VECTOR", fxuv("Noise"))], [("Noise", "RGBA"), ("Noise Alpha", "FLOAT")], "noise")
    nd = b.m("MULTIPLY", G["Noise Brightness"], b.m("ADD", pick(nz, "Noise"), G["Noise Offset"]), label="noise")
    nd = b.switch("FLOAT", G["Use Noise"], 0.0, nd, "ENABLE_NOISE_TEX_ON")
    mx = b.evaluate(G["Ramp Maps"], [("Base UV", "VECTOR", fxuv("Base", b.m("MULTIPLY", nd, G["Noise On Base"]))),
                                     ("Dissolve UV", "VECTOR", fxuv("Dissolve", b.m("MULTIPLY", nd, G["Noise On Dissolve"]))),
                                     ("Mask UV", "VECTOR", fxuv("Mask", b.m("MULTIPLY", nd, G["Noise On Mask"])))],
                    RAMP_MAPS[2:8], "base, dissolve, mask")
    b.new_frame("Base Colour: channel 4 = rgb, 5 = white; else g = sat((ch (inv) + offset) / softness), colour = ramp(g) or "
                "lerp(dark, light, g); alpha = channel (4 = 1) (inv) * brightness", rows=9, color=(0.25, 0.2, 0.12))
    br, bgc, bbc = b.sep(mx["Base"])
    bal = mx["Base Alpha"]
    cv = b.index_switch("FLOAT", G["Base Channel"], [br, bgc, bbc, bal, br, 1.0], "base channel")
    cv = b.switch("FLOAT", G["Base Invert"], cv, b.m("SUBTRACT", 1.0, cv), "base invert")
    gr = b.sat(b.m("DIVIDE", b.m("ADD", cv, G["Base Gradient Offset"]), b.m("MAXIMUM", G["Base Gradient Softness"], 1e-4)))
    rp = b.evaluate(G["Ramp Maps"], [("Base Ramp UV", "VECTOR", b.xyz(gr, gr, 0.0))], [("Base Ramp", "RGBA")], "base ramp")
    col = b.switch("RGBA", G["Use Base Ramp"], b.mixc(gr, G["Lerp Color Dark"], G["Lerp Color Light"], "lerp colour"), rp["Base Ramp"],
                   "Use Base Ramp")
    col = b.mixc(b.m("COMPARE", G["Base Channel"], 4.0, 0.1), col, mx["Base"], "channel 4: rgb")
    lum = b.v("DOT_PRODUCT", col, (0.2126, 0.7152, 0.0722))
    sat_c = b.v("MULTIPLY_ADD", b.v("SUBTRACT", col, b.xyz(lum, lum, lum)), b.xyz(G["Base Saturation"], G["Base Saturation"], G["Base Saturation"]),
                b.xyz(lum, lum, lum), label="saturation")
    grd = b.v("MULTIPLY_ADD", b.v("SUBTRACT", sat_c, (0.5, 0.5, 0.5)),
                b.xyz(G["Base Contrast"], G["Base Contrast"], G["Base Contrast"]), (0.5, 0.5, 0.5), label="contrast")
    col = b.switch("RGBA", G["Base Grade"], col, grd, "Base Grade (Ghost: saturation, contrast)")
    ab = b.index_switch("FLOAT", G["Base Alpha Channel"], [br, bgc, bbc, bal, 1.0], "base alpha channel")
    ab = b.switch("FLOAT", G["Base Alpha Invert"], ab, b.m("SUBTRACT", 1.0, ab), "alpha invert")
    ab = b.m("MULTIPLY", ab, G["Base Alpha Brightness"], label="base alpha")
    b.new_frame("Fresnel (ENABLE_FRESNEL_ON): nv = |N.V|, f = smoothstep(sat((nv - range) / edge fade)), colour weight 1 - f (invert: "
                "f) x fresnel colour (x ramp); mode 1 add, 2 multiply lerp(1, F, w), 3 lerp(c, F, F.a w); alpha x 1 - f' (invert: f')",
                rows=12, color=(0.22, 0.15, 0.2))
    nv = b.m("ABSOLUTE", b.v("DOT_PRODUCT", b.new("ShaderNodeNewGeometry").outputs["Normal"],
                              b.new("ShaderNodeNewGeometry").outputs["Incoming"]), label="|N.V|")
    fs = b.smooth01(b.m("DIVIDE", b.m("SUBTRACT", nv, G["Fresnel Color Range"]), b.m("MAXIMUM", G["Fresnel Color Edge Fade"], 1e-5)))
    fw = b.switch("FLOAT", G["Fresnel Color Invert"], b.m("SUBTRACT", 1.0, fs), fs, "Fresnel Color Invert")
    fr = b.evaluate(G["Ramp Maps"], [("Fresnel Ramp UV", "VECTOR", b.xyz(fw, fw, 0.0))], [("Fresnel Ramp", "RGBA")], "fresnel ramp")
    fcol = b.switch("RGBA", G["Use Fresnel Ramp"], G["Fresnel Color"], b.v("MULTIPLY", fr["Fresnel Ramp"], G["Fresnel Color"]),
                    "Use Fresnel Ramp")
    cb = b.v("MULTIPLY", col, G["Base Color"], label="base x base colour")
    fm = G["Fresnel Blend Mode"]
    f_add = b.v("ADD", cb, b.v("SCALE", fcol, scale=fw))
    f_mul = b.v("MULTIPLY", cb, b.mixc(fw, WHITE, fcol))
    f_lerp = b.mixc(b.m("MULTIPLY", fw, G["Fresnel Color Alpha"]), cb, fcol)
    cbf = b.index_switch("RGBA", b.m("MINIMUM", fm, 4.0), [cb, f_add, f_mul, f_lerp, cb], "fresnel blend mode")
    cb = b.switch("RGBA", G["Use Fresnel"], cb, cbf, "ENABLE_FRESNEL_ON")
    fa = b.smooth01(b.m("DIVIDE", b.m("SUBTRACT", nv, G["Fresnel Alpha Range"]), b.m("MAXIMUM", G["Fresnel Alpha Edge Fade"], 1e-5)))
    fa = b.switch("FLOAT", G["Fresnel Alpha Invert"], b.m("SUBTRACT", 1.0, fa), fa, "Fresnel Alpha Invert")
    fa = b.switch("FLOAT", G["Fresnel Alpha"], 1.0, fa, "Fresnel Alpha")
    ab = b.m("MULTIPLY", ab, b.switch("FLOAT", G["Use Fresnel"], 1.0, fa, "ENABLE_FRESNEL_ON alpha"), label="x fresnel alpha")
    b.new_frame("Dissolve: d = dissolve (inv); direction: p = dot(UV0 | UV1 | object | world - origin, dir), d = lerp(p, d, "
                "weight); w = max(width, fade), thr = v * (1 + 2w) - w; aE = sat((d - thr) / fade); e = sat((d - thr - width "
                "+ edge fade) / edge fade)", rows=10, color=(0.15, 0.2, 0.25))
    vcn = b.new("ShaderNodeVertexColor", "Vertex colour", layer_name="")
    ia = b.m("SUBTRACT", 1.0, vcn.outputs["Alpha"], label="1 - vertex alpha")
    dis = pick(mx, "Dissolve")
    dn = b.v("NORMALIZE", G["Direction"])
    dxn, dyn, _ = b.sepxyz(dn)
    d2 = b.xyz(dxn, dyn, 0.0)
    tc = b.new("ShaderNodeTexCoord")
    ox, oy, oz = b.sepxyz(tc.outputs["Object"])
    obj = b.xyz(b.m("MULTIPLY", ox, -1.0), oz, b.m("MULTIPLY", oy, -1.0), label="object (Unity axes)")
    wp = b.v("SUBTRACT", b.new("ShaderNodeNewGeometry").outputs["Position"], b.new("ShaderNodeObjectInfo").outputs["Location"])
    wx, wy, wz = b.sepxyz(wp)
    wld = b.xyz(b.m("MULTIPLY", wx, -1.0), wz, b.m("MULTIPLY", wy, -1.0), label="world-origin Unity")
    pr = b.index_switch("FLOAT", G["Direction Mode"], [b.v("DOT_PRODUCT", sets[0], d2), b.v("DOT_PRODUCT", sets[1], d2),
                                                     b.v("DOT_PRODUCT", obj, dn), b.v("DOT_PRODUCT", wld, dn)], "direction mode")
    dd = b.mixf(G["Direction Noise Weight"], pr, dis)
    dval = b.switch("FLOAT", G["Vertex Alpha Direction"], G["Direction Value"], ia, "vertex alpha direction")
    pval = b.switch("FLOAT", G["Vertex Alpha Dissolve"], G["Dissolve Value"], ia, "vertex alpha dissolve")
    d = b.switch("FLOAT", G["Direction Dissolve"], dis, dd, "Direction Dissolve")
    v = b.switch("FLOAT", G["Direction Dissolve"], pval, dval, "dissolve value")
    w = b.m("MAXIMUM", G["Dissolve Edge Width"], G["Dissolve Edge Fade"])
    thr = b.m("SUBTRACT", b.m("MULTIPLY", v, b.m("MULTIPLY_ADD", w, 2.0, 1.0)), w, label="threshold")
    ae = b.sat(b.m("DIVIDE", b.m("SUBTRACT", d, thr), b.m("MAXIMUM", G["Dissolve Edge Fade"], 1e-5)))
    e = b.sat(b.m("DIVIDE", b.m("ADD", b.m("SUBTRACT", d, b.m("ADD", thr, G["Dissolve Edge Width"])), G["Dissolve Edge Color Fade"]),
                  b.m("MAXIMUM", G["Dissolve Edge Color Fade"], 1e-5)))
    er = b.evaluate(G["Ramp Maps"], [("Edge Ramp UV", "VECTOR", b.xyz(e, e, 0.0))], [("Edge Ramp", "RGBA")], "edge ramp")
    ec = b.switch("RGBA", G["Use Edge Color Ramp"], G["Dissolve Edge Color"], b.v("MULTIPLY", er["Edge Ramp"], G["Dissolve Edge Color"]),
                  "Use Edge Color Ramp")
    ae = b.switch("FLOAT", G["Use Dissolve"], 1.0, ae, "ENABLE_DISSOVE_ON")
    e = b.switch("FLOAT", G["Use Dissolve"], 1.0, e, "ENABLE_DISSOVE_ON")
    col = b.mixc(e, ec, cb, "edge colour mix")
    b.new_frame("Mask: m = sat((mask (inv) + offset) / softness); a = mask add ? base a * aE + m : base a * aE * m", rows=6,
                color=(0.25, 0.2, 0.12))
    mg = b.sat(b.m("DIVIDE", b.m("ADD", pick(mx, "Mask"), G["Mask Gradient Offset"]), b.m("MAXIMUM", G["Mask Gradient Softness"], 1e-4)))
    a0 = b.m("MULTIPLY", ab, ae)
    am = b.switch("FLOAT", G["Mask Add"], b.m("MULTIPLY", a0, mg), b.m("ADD", a0, mg), "mask add")
    a = b.switch("FLOAT", G["Use Mask"], a0, am, "ENABLE_MASK_TEX_ON")
    b.new_frame("Second mask (Common_Ramp_TwoMask): m2 = sat((second mask (inv) + offset) / softness) at its own UV (+ noise x k); "
                "a = add ? a + m2 : a x m2", rows=6, color=(0.25, 0.2, 0.12))
    sm = b.evaluate(G["Ramp Maps"], [("Second Mask UV", "VECTOR", fxuv("Second Mask", b.m("MULTIPLY", nd, G["Second Mask Noise"])))],
                    [("Second Mask", "RGBA"), ("Second Mask Alpha", "FLOAT")], "second mask")
    m2 = b.sat(b.m("DIVIDE", b.m("ADD", pick(sm, "Second Mask"), G["Second Mask Gradient Offset"]),
                   b.m("MAXIMUM", G["Second Mask Gradient Softness"], 1e-4)))
    a2 = b.switch("FLOAT", G["Second Mask Add"], b.m("MULTIPLY", a, m2), b.m("ADD", a, m2), "second mask add")
    a = b.switch("FLOAT", G["Use Second Mask"], a, a2, "Use Second Mask")
    b.new_frame("Depth fade (ENABLE_ALPHA_DEPTH_FADE_ON, soft particle): d = eye-depth distance to the opaque surface behind (Raycast "
                "along the view ray, screen space), fade = lerp(sat(d / thresh), 1, sat(d x scale)); no hit = 1", rows=10,
                color=(0.15, 0.2, 0.25))
    geo_f = b.new("ShaderNodeNewGeometry")
    rdir = b.v("SCALE", geo_f.outputs["Incoming"], scale=-1.0, label="view ray")
    rc = b.new("ShaderNodeRaycast", "behind")
    b.put(rc.inputs["Position"], geo_f.outputs["Position"])
    b.put(rc.inputs["Direction"], rdir)
    b.put(rc.inputs["Length"], 50.0)
    cf = b.new("ShaderNodeVectorTransform", "camera forward", vector_type="VECTOR", convert_from="CAMERA", convert_to="WORLD")
    b.put(cf.inputs["Vector"], (0.0, 0.0, -1.0))
    dz = b.m("MULTIPLY", rc.outputs["Hit Distance"], b.m("ABSOLUTE", b.v("DOT_PRODUCT", rdir, b.v("NORMALIZE", cf.outputs["Vector"]))),
             label="eye depth difference")
    fd = b.mixf(b.sat(b.m("MULTIPLY", dz, G["Depth Fade Scale"])), b.sat(b.m("DIVIDE", dz, b.m("MAXIMUM", G["Depth Fade Thresh"], 1e-5))),
                1.0, "soft fade")
    fd = b.mixf(rc.outputs["Is Hit"], 1.0, fd, "no hit: 1")
    a = b.m("MULTIPLY", a, b.switch("FLOAT", G["Depth Fade"], 1.0, fd, "Depth Fade"), label="x depth fade")
    b.new_frame("Output Colour: rgb = col * vertex rgb * main * brightness * day; alpha = sat(vertex a * a * alpha brightness * "
                "day a * alpha), dither alpha as a factor, clip below cutoff", rows=8, color=(0.25, 0.2, 0.12))
    vc = b.mixc(G["Use Vertex Color"], WHITE, b.powc(vcn.outputs["Color"], 1.0 / 2.2, "raw bytes"), "vertex colour")
    va = b.mixf(G["Use Vertex Alpha"], 1.0, vcn.outputs["Alpha"])
    rgb = b.v("MULTIPLY", b.v("MULTIPLY", b.v("MULTIPLY", col, vc), G["Main Color"]), G["Day Color"])
    rgb = b.v("MULTIPLY", b.v("SCALE", rgb, scale=b.m("MULTIPLY", G["Color Brightness"], fx_bright(b))), fx_tint(b), label="rgb")
    alpha = b.sat(b.m("MULTIPLY", va, b.m("MULTIPLY", b.m("MULTIPLY", a, G["Alpha Brightness"]), b.m("MULTIPLY", G["Day Alpha"], G["Alpha"]))))
    alpha = b.m("MULTIPLY", alpha, G["Dither Alpha"])
    alpha = b.switch("FLOAT", G["Alpha Clip"], alpha, b.m("MULTIPLY", alpha, b.m("GREATER_THAN", alpha, b.m("SUBTRACT", G["Cutoff"], 1e-6))),
                     "Alpha Clip")
    b.new_frame("Output: game blend mode and culling (GI Particle Blend)", rows=2, color=(0.2, 0.15, 0.25))
    pb = b.group("GI Particle Blend", Color=rgb, Alpha=alpha, Blend__Mode=G["Blend Mode"], Cull__Front=G["Cull Front"])
    link(g, pb.outputs["Shader"], "Shader", go)
    finish(g, go, b)


EFFECT_FEAT = ("Parallax", "Color Blend", "Fresnel", "Color Blend Copy ID 1", "Effect Blend")
EFFECT = [("Parallax Tint", "RGBA", W3), ("Parallax Scale", "VECTOR", ST1), ("Parallax Offset", "VECTOR", ST0),
          ("Parallax Height", "FLOAT", 0.1), ("Parallax Channel", "INT", 0), ("Parallax Blend Amount", "FLOAT", 0.0),
          ("Color Blend Mode", "INT", 0), ("Color Blend Amount", "FLOAT", 0.0), ("Fresnel Color", "RGBA", W3),
          ("Fresnel Scale", "FLOAT", 1.0), ("Fresnel Power", "FLOAT", 5.0), ("Fresnel Additive", "BOOLEAN", False),
          ("Fresnel Invert", "BOOLEAN", False), ("Fresnel Alpha", "BOOLEAN", False), ("Copy ID 1 Mode", "INT", 0),
          ("Copy ID 1 Use Input", "BOOLEAN", False), ("Copy ID 1 Amount", "FLOAT", 0.0), ("Effect Blend Mode", "INT", 0),
          ("Effect Blend Opacity", "FLOAT", 1.0), ("Effect Blend Channel", "INT", 0), ("Effect Blend On Top", "BOOLEAN", False),
          ("Effect Blend Add", "BOOLEAN", False)]
NBR = [("Nbr Roughness", "FLOAT", 0.5), ("Nbr Specular Scale", "FLOAT", 0.5), ("Nbr Main Spec Color", "RGBA", K3),
       ("Nbr Specular Range", "FLOAT", 1.0), ("Nbr Dir Scale", "FLOAT", 0.0), ("Nbr Intensity", "FLOAT", 0.0),
       ("Nbr Specular Color", "RGBA", W3), ("Nbr MatCap", "BOOLEAN", False), ("Nbr MatCap Tiling", "FLOAT", 1.0),
       ("Nbr MatCap Scale", "FLOAT", 0.0), ("Nbr MatCap Color", "RGBA", W3), ("Nbr Ref Scale", "FLOAT", 0.5),
       ("Nbr Mode", "INT", 0), ("Nbr AO By LightMap G", "BOOLEAN", False), ("Nbr Base Raw Albedo", "BOOLEAN", False),
       ("Nbr Metal Cut", "BOOLEAN", False)]
STARFLOW = [("Starflow UV", "INT", 0), ("Starflow Scale", "VECTOR", ST1), ("Starflow Offset", "VECTOR", ST0),
            ("Starflow Speed 1", "VECTOR", ST0), ("Starflow Speed 2", "VECTOR", ST0), ("Starflow Channel 1", "INT", 0),
            ("Starflow Channel 2", "INT", 0), ("Starflow Strength", "FLOAT", 1.0), ("Starflow Clamp", "FLOAT", 0.0),
            ("Starflow Noise Scale", "VECTOR", ST1), ("Starflow Noise Offset", "VECTOR", ST0),
            ("Starflow Noise Speed", "VECTOR", ST0), ("Starflow Noise Pow", "FLOAT", 0.5), ("Starflow Color 1", "RGBA", W3),
            ("Starflow Color 2", "RGBA", W3), ("Starflow Band", "BOOLEAN", True)]
STARFLOW_MAPS = (("Star 1", "RGBA"), ("Star 1 Alpha", "FLOAT"), ("Star 2", "RGBA"), ("Star 2 Alpha", "FLOAT"), ("Noise", "RGBA"))
CBUV2 = [("UV2 Blend Lerp Mode", "INT", 0), ("UV2 Blend Direction", "INT", 0), ("UV2 Blend Inverse", "BOOLEAN", False),
         ("UV2 Blend Lerp Value", "FLOAT", 0.0), ("UV2 Blend Edge", "FLOAT", 0.0), ("UV2 Blend Soft Edge", "FLOAT", 0.0),
         ("UV2 Blend Noise Scale", "VECTOR", ST1), ("UV2 Blend Noise Offset", "VECTOR", ST0),
         ("UV2 Blend Noise Speed", "VECTOR", ST0), ("UV2 Blend Noise Channel", "INT", 0),
         ("UV2 Blend Mask Scale", "VECTOR", ST1), ("UV2 Blend Mask Offset", "VECTOR", ST0),
         ("UV2 Blend Mask Speed", "VECTOR", ST0), ("UV2 Blend Mask Noise", "FLOAT", 0.0), ("UV2 Blend Mask R Scale", "FLOAT", 1.0),
         ("UV2 Blend Color 1", "RGBA", W3), ("UV2 Blend Color 2", "RGBA", K3), ("UV2 Blend Mask G Color", "RGBA", K3),
         ("UV2 Blend Mask B Color", "RGBA", K3)]
CBUV2_MAPS = (("Noise", "RGBA"), ("Noise Alpha", "FLOAT"), ("Mask", "RGBA"))


BLEND_CHANNEL = ("Overlay", "Soft Light", "Hard Light", "Dodge", "Burn")


def blend_channel_group():
    g, gi, go, b = start("GI Blend Channel")
    sock(g, "Base", IN, F, 0.0)
    sock(g, "Top", IN, F, 0.0)
    for n in BLEND_CHANNEL:
        sock(g, n, OUT, F)
    b.new_frame("One channel", rows=8, color=(0.2, 0.15, 0.25))
    bc, tc = gi.outputs["Base"], gi.outputs["Top"]
    lo = b.m("MULTIPLY", b.m("MULTIPLY", bc, tc), 2.0)
    ib, it = b.m("SUBTRACT", 1.0, bc), b.m("SUBTRACT", 1.0, tc)
    hi = b.m("SUBTRACT", 1.0, b.m("MULTIPLY", b.m("MULTIPLY", ib, it), 2.0))
    link(g, b.mixf(b.m("GREATER_THAN", bc, 0.5), lo, hi), "Overlay", go)
    top_hi = b.m("GREATER_THAN", tc, 0.5)
    s_lo = b.m("ADD", bc, b.m("DIVIDE", b.m("MULTIPLY", ib, tc), b.m("MULTIPLY", b.m("MAXIMUM", it, 1e-4), 2.0)))
    s_hi = b.m("SUBTRACT", bc, b.m("DIVIDE", b.m("MULTIPLY", ib, it), b.m("MULTIPLY", b.m("MAXIMUM", tc, 1e-4), 2.0)))
    link(g, b.mixf(top_hi, s_lo, s_hi), "Soft Light", go)
    link(g, b.mixf(top_hi, hi, lo), "Hard Light", go)
    link(g, b.m("MINIMUM", b.m("DIVIDE", bc, b.m("MAXIMUM", it, 0.001)), 1.0), "Dodge", go)
    link(g, b.m("MAXIMUM", b.m("SUBTRACT", 1.0, b.m("DIVIDE", ib, b.m("MAXIMUM", tc, 0.001))), 0.0), "Burn", go)
    finish(g, go, b, barrier=False)


def blend_mode_group():
    g, gi, go, b = start("GI Blend Mode")
    sock(g, "Base", IN, C, WHITE)
    sock(g, "Top", IN, C, WHITE)
    sock(g, "Amount", IN, F, 1.0)
    sock(g, "Mode", IN, I, 0)
    sock(g, "HDR Protect", IN, BO, False)
    sock(g, "Color", OUT, C)
    G = gi.outputs
    b.new_frame("HDR protect (Crystal, modes >= 2): a = max(B, 0) / max(1, max channel), t likewise, result x max of both",
                rows=8, color=(0.25, 0.2, 0.12))
    zero = (0.0, 0.0, 0.0)
    bp = b.v("MAXIMUM", G["Base"], zero)
    tp = b.v("MAXIMUM", G["Top"], zero)
    ma = b.m("MAXIMUM", maxc(b, bp), 1.0, label="ma")
    mb = b.m("MAXIMUM", maxc(b, tp), 1.0, label="mb")
    prot = b.switch("BOOLEAN", G["HDR Protect"], False, b.m("MULTIPLY", b.m("GREATER_THAN", G["Mode"], 1.5),
                                                            b.m("SUBTRACT", 1.0, b.m("COMPARE", G["Mode"], 8.0, 0.5))), "HDR Protect")
    B0 = b.switch("RGBA", prot, G["Base"], b.v("SCALE", bp, scale=b.m("DIVIDE", 1.0, ma)), "a")
    T0 = b.switch("RGBA", prot, G["Top"], b.v("SCALE", tp, scale=b.m("DIVIDE", 1.0, mb)), "b")
    s = b.switch("FLOAT", prot, 1.0, b.m("MAXIMUM", ma, mb), "s")
    base = b.switch("RGBA", prot, G["Base"], bp, "protected base")
    b.new_frame("MHY blend modes: 0 copy T, 1 multiply B T, 2 overlay (B <= .5 ? 2 B T : 1 - 2(1 - B)(1 - T)), 3 screen "
                "1 - (1 - B)(1 - T); Crystal 4 soft light, 5 hard light (as coded), 6 dodge, 7 burn, 8+ add; lerp(B, result, amount)",
                rows=8, color=(0.2, 0.15, 0.25))
    one = (1.0, 1.0, 1.0)
    mul = b.v("MULTIPLY", B0, T0, label="multiply")
    scr = b.v("SUBTRACT", one, b.v("MULTIPLY", b.v("SUBTRACT", one, B0), b.v("SUBTRACT", one, T0)), label="screen")
    ch, sl, hl, dg, bn = [], [], [], [], []
    for k, bc, tc in zip("RGB", b.sep(B0), b.sep(T0)):
        one_ = b.group("GI Blend Channel", "channel " + k, Base=bc, Top=tc).outputs
        for lst, n in zip((ch, sl, hl, dg, bn), BLEND_CHANNEL):
            lst.append(one_[n])
    ov = b.xyz(*ch, label="overlay")
    res = b.index_switch("RGBA", b.m("MINIMUM", G["Mode"], 8.0), [T0, mul, ov, scr, b.xyz(*sl, label="soft light"),
                                                                  b.xyz(*hl, label="hard light"), b.xyz(*dg, label="dodge"),
                                                                  b.xyz(*bn, label="burn"), b.v("ADD", B0, T0, label="add")],
                         "blend mode")
    res = b.v("SCALE", res, scale=s, label="x s")
    link(g, b.mixc(G["Amount"], base, res, "amount"), "Color", go)
    finish(g, go, b)


def effect_stages_group():
    g, gi, go, b = start("GI Effect Stages")
    for n in EFFECT_FEAT:
        sock(g, n, IN, BO, False)
    sock(g, "Parallax Map", IN, CL)
    sock(g, "Normal", IN, V)
    sock(g, "Main Alpha", IN, F, 1.0)
    sock(g, "LightMap Alpha", IN, F, 0.0)
    sock(g, "Vertex Color", IN, C, WHITE)
    sock(g, "Vertex Alpha", IN, F, 1.0)
    for n, t, d in EFFECT:
        sock(g, n, IN, SOCK[t], d)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    G = gi.outputs
    b.new_frame("Parallax (Character_Uber_FresnelParallax): uvP = uv1 * ST - height * (V.x, V.z) / N.V (Unity world axes); "
                "P = tint * tex(uvP)[ch] (1 R .. 4 A, else rgb)", rows=8, color=(0.15, 0.2, 0.25))
    geo = b.new("ShaderNodeNewGeometry")
    vw = geo.outputs["Incoming"]
    nn = b.v("NORMALIZE", G["Normal"])
    vx, vy, vz = b.sepxyz(unity_axes(b, vw))
    ndv = b.v("DOT_PRODUCT", nn, vw, label="N.V")
    uv1 = b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"]
    k = b.m("DIVIDE", G["Parallax Height"], ndv)
    uvp = b.v("SUBTRACT", b.v("MULTIPLY_ADD", uv1, G["Parallax Scale"], G["Parallax Offset"]), b.xyz(b.m("MULTIPLY", vx, k),
                                                                                               b.m("MULTIPLY", vz, k), 0.0), label="uvP")
    pt = b.evaluate(G["Parallax Map"], [("UV", "VECTOR", uvp)], [("Color", "RGBA"), ("Alpha", "FLOAT")], "parallax map")
    pr, pg, pb = b.sep(pt["Color"])
    pa = pt["Alpha"]
    pc = b.index_switch("RGBA", G["Parallax Channel"], [pt["Color"], b.xyz(pr, pr, pr), b.xyz(pg, pg, pg), b.xyz(pb, pb, pb),
                                                         b.xyz(pa, pa, pa)], "channel")
    P = b.v("MULTIPLY", G["Parallax Tint"], pc, label="P")
    b.new_frame("Fresnel fr = sat(scale * (1 - min(1, |N.V|))^power), invert; effect blend weight o = sat(opacity * vertex "
                "colour[ch]); copy ID 1 weight = use input ? lightmap A : amount", rows=8, color=(0.25, 0.2, 0.12))
    fr = b.sat(b.m("MULTIPLY", G["Fresnel Scale"], b.m("POWER", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, b.m("MINIMUM", b.m("ABSOLUTE", ndv), 1.0)),
                                                                    1e-4), G["Fresnel Power"])))
    fr = b.switch("FLOAT", G["Fresnel Invert"], fr, b.m("SUBTRACT", 1.0, fr), "Fresnel Invert")
    af = b.switch("FLOAT", G["Fresnel Alpha"], 1.0, fr, "Fresnel Alpha")
    o = b.sat(b.m("MULTIPLY", G["Effect Blend Opacity"], channel(b, G["Vertex Color"], G["Vertex Alpha"], G["Effect Blend Channel"])))
    k1 = b.switch("FLOAT", G["Copy ID 1 Use Input"], G["Copy ID 1 Amount"], G["LightMap Alpha"], "Copy ID 1 Use Input")
    b.new_frame("Lit effect closure on C0 (lit colour after the emission lerp): parallax lerp, colour blend with P * sat(1 - "
                "avg C0), fresnel tint, copy ID 1 blend from lerp(C0, shadow colour, sat(shadowed - D.a)), or Watcher "
                "effect blend(F, C0, o) with alpha", rows=10, color=(0.22, 0.15, 0.2))
    ci, co, cur = le_chain(b, G, "Effect Stages", "Lit Effect")
    b.link(cur["Shadow Color"], co.inputs["Shadow Color"])
    c0 = cur["Color"]
    ea = cur["Emission Alpha"]
    pout =b.switch("RGBA", G["Parallax"], c0, b.mixc(G["Parallax Blend Amount"], c0, P, "parallax blend"), "Parallax")
    w = b.sat(b.m("SUBTRACT", 1.0, b.v("DOT_PRODUCT", c0, (0.333322, 0.333322, 0.333322))))
    cb = b.group("GI Blend Mode", "Color Blend", Base=c0, Top=b.v("SCALE", pout, scale=w), Amount=G["Color Blend Amount"],
                 Mode=G["Color Blend Mode"]).outputs["Color"]
    cb = b.switch("RGBA", G["Color Blend"], c0, cb, "Color Blend")
    fa = b.switch("RGBA", G["Fresnel Additive"], b.v("MULTIPLY", G["Fresnel Color"], cb), b.v("ADD", G["Fresnel Color"], cb), "additive")
    f = b.switch("RGBA", G["Fresnel"], cb, b.mixc(fr, cb, fa, "fresnel"), "Fresnel")
    base = b.mixc(b.sat(b.m("SUBTRACT", ci.outputs["In Shadow"], G["Main Alpha"])), c0, cur["Shadow Color"], "copy base")
    cp = b.group("GI Blend Mode", "Copy ID 1", Base=base, Top=f, Amount=k1, Mode=G["Copy ID 1 Mode"]).outputs["Color"]
    x = b.switch("RGBA", G["Color Blend Copy ID 1"], f, cp, "Color Blend Copy ID 1")
    top = G["Effect Blend On Top"]
    eb = b.group("GI Blend Mode", "Effect Blend", Base=f, Top=c0, Amount=o, Mode=G["Effect Blend Mode"]).outputs["Color"]
    eba = b.group("GI Blend Mode", "Effect Blend alpha", Base=b.xyz(af, af, af), Top=(0.0, 0.0, 0.0), Amount=o,
                  Mode=G["Effect Blend Mode"]).outputs["Color"]
    ebt = b.group("GI Blend Mode", "Effect Blend on top", Base=c0, Top=f, Amount=o, Mode=G["Effect Blend Mode"]).outputs["Color"]
    ebta = b.group("GI Blend Mode", "on top alpha", Base=b.xyz(ea, ea, ea), Top=b.xyz(af, af, af), Amount=o,
                   Mode=G["Effect Blend Mode"]).outputs["Color"]
    eb = b.switch("RGBA", top, eb, ebt, "Effect Blend On Top")
    eat = b.switch("FLOAT", top, b.sat(b.m("ADD", b.sep(eba)[0], ea)), b.sep(ebta)[0], "on top alpha")
    b.new_frame("Fresnel add (TwoFresnel): C0 + w * (additive ? fr * colour : 0), alpha sat(A + w * fr * alpha on); w = o, "
                "0 for modes 1 and 2", rows=6, color=(0.22, 0.15, 0.2))
    md = G["Effect Blend Mode"]
    ow = b.m("MULTIPLY", o, b.m("SUBTRACT", 1.0, b.m("MAXIMUM", b.m("COMPARE", md, 1.0, 0.5), b.m("COMPARE", md, 2.0, 0.5))),
             label="add weight")
    fw = b.m("MULTIPLY", fr, ow, label="fresnel x weight")
    k = b.m("MULTIPLY", fw, b.m("MULTIPLY", b.switch("FLOAT", G["Fresnel Additive"], 0.0, 1.0, "add colour on"),
                                 b.switch("FLOAT", G["Fresnel"], 0.0, 1.0, "fresnel on")), label="add amount")
    ebadd = b.v("ADD", c0, b.v("SCALE", G["Fresnel Color"], scale=k), label="fresnel add")
    eaadd = b.sat(b.m("ADD", ea, b.m("MULTIPLY", fw, b.switch("FLOAT", G["Fresnel Alpha"], 0.0, 1.0, "add alpha on"))))
    eb = b.switch("RGBA", G["Effect Blend Add"], eb, ebadd, "Effect Blend Add")
    eat = b.switch("FLOAT", G["Effect Blend Add"], eat, eaadd, "add alpha")
    x = b.switch("RGBA", G["Effect Blend"], x, eb, "Effect Blend")
    ea2 = b.switch("FLOAT", G["Effect Blend"], ea, eat, "Effect Blend alpha")
    b.link(x, co.inputs["Color"])
    b.link(ea2, co.inputs["Emission Alpha"])
    link(g, co.outputs[0], "Lit Effect", go)
    on = G["Use Lit Effect"]
    for n in EFFECT_FEAT:
        on = b.switch("BOOLEAN", G[n], on, True, "any stage")
    link(g, on, "On", go)
    finish(g, go, b)


def nbr_specular_group():
    g, gi, go, b = start("GI Nbr Specular")
    sock(g, "Nbr Specular", IN, BO, False)
    sock(g, "Nbr Maps", IN, CL)
    sock(g, "Surface", IN, BU)
    sock(g, "Light", IN, BU)
    sock(g, "LightMap Alpha", IN, F, 0.0)
    sock(g, "Main Tex", IN, C, WHITE)
    for n, t, d in NBR:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Specular", OUT, C)
    sock(g, "Metal Cut", OUT, F)
    G = gi.outputs
    b.new_frame("Bundles", rows=2)
    SU = b.unbundle(G["Surface"], [("Normal", "VECTOR"), ("View", "VECTOR"), ("Albedo", "RGBA"), ("Spec Mask", "FLOAT"),
                                   ("Spec Thresh", "FLOAT"), ("LightMap G", "FLOAT")], "Surface")
    LI = b.unbundle(G["Light"], [("Dir", "VECTOR")], "Light")
    b.new_frame("NbrSpecular GGX: r = (roughness * LM.b)^2, D = r / (pi (N.H^2 (r - 1) + 1)^2), lerp(A, main colour, "
                "|main colour|) * scale * pi * sat(N.L), only where LM.r >= .5", rows=8, color=(0.25, 0.25, 0.12))
    pr = b.m("GREATER_THAN", SU["Spec Mask"], 0.4999, label="LM.r >= .5")
    h = b.v("NORMALIZE", b.v("ADD", LI["Dir"], SU["View"]), label="H")
    nh = b.v("DOT_PRODUCT", SU["Normal"], h, label="N.H")
    nhs = b.sat(nh)
    r = b.m("POWER", b.m("MULTIPLY", G["Nbr Roughness"], SU["Spec Thresh"]), 2.0)
    den = b.m("MULTIPLY", b.m("POWER", b.m("MULTIPLY_ADD", b.m("MULTIPLY", nhs, nhs), b.m("SUBTRACT", r, 1.0), 1.0), 2.0), 3.14159265)
    dg = b.m("DIVIDE", r, den, label="D ggx")
    cg = b.mixc(b.v("LENGTH", G["Nbr Main Spec Color"]), SU["Albedo"], G["Nbr Main Spec Color"], "Cg")
    ggx = b.v("SCALE", cg, scale=b.m("MULTIPLY", b.m("MULTIPLY", b.m("MULTIPLY", pr, dg), b.m("MULTIPLY", G["Nbr Specular Scale"], 3.14159265)),
                                     b.sat(b.v("DOT_PRODUCT", SU["Normal"], LI["Dir"]))), label="ggx")
    b.new_frame("Stepped highlight (N.H^(20 range) >= .5) x (LM.r >= .5 ? dir scale : intensity) x colour; matcap A at "
                "camera-space normal (tiling x, y) * .5 + .5 x scale x colour (x ref scale where LM.r >= .5)", rows=8,
                color=(0.15, 0.2, 0.25))
    on = b.m("GREATER_THAN", b.m("POWER", b.m("MAXIMUM", nh, 1e-4), b.m("MULTIPLY", G["Nbr Specular Range"], 20.0)), 0.4999)
    stp = b.v("SCALE", G["Nbr Specular Color"], scale=b.m("MULTIPLY", on, b.mixf(pr, G["Nbr Intensity"], G["Nbr Dir Scale"])), label="step")
    vt = b.new("ShaderNodeVectorTransform", vector_type="NORMAL", convert_from="WORLD", convert_to="CAMERA")
    b.put(vt.inputs["Vector"], SU["Normal"])
    cx, cy, _ = b.sepxyz(vt.outputs[0])
    muv = b.xyz(b.m("MULTIPLY_ADD", b.m("MULTIPLY", cx, G["Nbr MatCap Tiling"]), 0.5, 0.5), b.m("MULTIPLY_ADD", cy, 0.5, 0.5), 0.0)
    ma = b.evaluate(G["Nbr Maps"], [("UV", "VECTOR", muv)], [("Color", "RGBA"), ("Alpha", "FLOAT")], "matcap")["Alpha"]
    mc = b.v("SCALE", G["Nbr MatCap Color"], scale=b.m("MULTIPLY", b.m("MULTIPLY", ma, G["Nbr MatCap Scale"]),
                                                      b.mixf(pr, 1.0, G["Nbr Ref Scale"])), label="matcap")
    mc = b.switch("RGBA", G["Nbr MatCap"], BLACK, mc, "Nbr MatCap")
    b.new_frame("NbrBase (Crystal, Uber NbrBase / MagForce): lerp(albedo or raw texture, base colour, |base colour|) x D x "
                "scale x pi x sat(N.L) + ref matcap R x ref scale, x 2 LM.g (AO by lightmap G)", rows=8, color=(0.2, 0.22, 0.12))
    alb = b.switch("RGBA", G["Nbr Base Raw Albedo"], SU["Albedo"], G["Main Tex"], "Nbr Base Raw Albedo")
    cgb = b.mixc(b.v("LENGTH", G["Nbr Main Spec Color"]), alb, G["Nbr Main Spec Color"], "Cg base")
    ggb = b.v("SCALE", cgb, scale=b.m("MULTIPLY", b.m("MULTIPLY", dg, b.m("MULTIPLY", G["Nbr Specular Scale"], 3.14159265)),
                                      b.sat(b.v("DOT_PRODUCT", SU["Normal"], LI["Dir"]))), label="ggx base")
    ref = b.m("MULTIPLY", b.sep(b.evaluate(G["Nbr Maps"], [("UV", "VECTOR", muv)], [("Color", "RGBA"), ("Alpha", "FLOAT")],
                                           "ref matcap")["Color"])[0], G["Nbr Ref Scale"], label="ref")
    ao = b.switch("FLOAT", G["Nbr AO By LightMap G"], 1.0, b.m("MULTIPLY", SU["LightMap G"], 2.0), "Nbr AO By LightMap G")
    base = b.v("SCALE", b.v("ADD", ggb, b.xyz(ref, ref, ref)), scale=ao, label="NbrBase")
    b.new_frame("Nbr = (LM.a >= .8) x (Specular: ggx + step + matcap | Base), added to the specular; metal cut on that band "
                "(Uber)", rows=4, color=(0.25, 0.2, 0.15))
    band = b.m("GREATER_THAN", G["LightMap Alpha"], 0.7999, label="LM.a >= .8")
    nbr = b.index_switch("RGBA", G["Nbr Mode"], [b.v("ADD", b.v("ADD", ggx, stp), mc), base], "Nbr Mode")
    nbr = b.v("SCALE", nbr, scale=band)
    link(g, b.switch("RGBA", G["Nbr Specular"], BLACK, nbr, "Nbr Specular"), "Specular", go)
    cut = b.switch("FLOAT", G["Nbr Metal Cut"], 0.0, band, "Nbr Metal Cut")
    link(g, b.switch("FLOAT", G["Nbr Specular"], 0.0, cut, "Nbr Specular cut"), "Metal Cut", go)
    finish(g, go, b)


def starflow_group():
    g, gi, go, b = start("GI Starflow")
    sock(g, "Starflow", IN, BO, False)
    sock(g, "Starflow Maps", IN, CL)
    sock(g, "LightMap Alpha", IN, F, 0.0)
    sock(g, "Starflow Mask", IN, F, 1.0)
    for n, t, d in STARFLOW:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Post Add", OUT, C)
    sock(g, "Alpha Add", OUT, F)
    G = gi.outputs
    b.new_frame("Starflow (Watcher): u = UV0 / UV1 * ST; s1 = star(u + frac(t/20 * speed1))[ch1], s2 = star(1 - (u + "
                "frac(t/20 * speed2)))[ch2]; st = sat(strength s1 s2), clamped", rows=9, color=(0.15, 0.2, 0.25))
    tx = b.m("DIVIDE", fx_time(b), 20.0, label="_Time.x")
    scr = star_screen_uv(b, (1.0, 1.0, 0.0), (0.0, 0.0, 0.0))
    uvs = b.index_switch("VECTOR", G["Starflow UV"], [b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"],
                                                      b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"], scr, scr],
                         "UV set")
    u = b.v("MULTIPLY_ADD", uvs, G["Starflow Scale"], G["Starflow Offset"])
    u1 = b.v("ADD", u, b.v("FRACTION", b.v("SCALE", G["Starflow Speed 1"], scale=tx)))
    u2 = b.v("SUBTRACT", (1.0, 1.0, 0.0), b.v("ADD", u, b.v("FRACTION", b.v("SCALE", G["Starflow Speed 2"], scale=tx))))
    nuv = b.v("ADD", b.v("MULTIPLY_ADD", uvs, G["Starflow Noise Scale"], G["Starflow Noise Offset"]),
              b.v("FRACTION", b.v("SCALE", G["Starflow Noise Speed"], scale=tx)))
    sm = b.evaluate(G["Starflow Maps"], [("Star 1 UV", "VECTOR", u1), ("Star 2 UV", "VECTOR", u2), ("Noise UV", "VECTOR", nuv)],
                    list(STARFLOW_MAPS), "starflow maps")
    s1 = channel(b, sm["Star 1"], sm["Star 1 Alpha"], G["Starflow Channel 1"])
    s2 = channel(b, sm["Star 2"], sm["Star 2 Alpha"], G["Starflow Channel 2"])
    st = b.sat(b.m("MULTIPLY", b.m("MULTIPLY", s1, s2), G["Starflow Strength"]))
    cl = G["Starflow Clamp"]
    st = b.m("MULTIPLY", b.m("GREATER_THAN", st, b.m("SUBTRACT", cl, 1e-6)),
             b.m("DIVIDE", b.m("SUBTRACT", st, cl), b.m("MAXIMUM", b.m("SUBTRACT", 1.0, cl), 1e-6)), label="clamped")
    b.new_frame("Colour lerp(c1, c2, min(1, noise^pow)) x st on the LM.a band sat(10a - 2) sat(6 - 10a); added to both "
                "G-buffer colours and to the emission alpha", rows=8, color=(0.25, 0.2, 0.12))
    nz = b.sep(sm["Noise"])[0]
    cs = b.v("SCALE", b.mixc(b.m("MINIMUM", b.m("POWER", b.m("MAXIMUM", nz, 1e-6), G["Starflow Noise Pow"]), 1.0),
                             G["Starflow Color 1"], G["Starflow Color 2"], "star colour"), scale=st)
    la = G["LightMap Alpha"]
    band = b.m("MULTIPLY", b.sat(b.m("MULTIPLY_ADD", la, 10.0, -2.0)), b.sat(b.m("MULTIPLY_ADD", la, -10.0, 6.0)), label="band")
    band = b.m("MULTIPLY", b.mixf(G["Starflow Band"], 1.0, band, "LM band (Watcher)"), G["Starflow Mask"], label="band x V2 mask")
    add = b.v("MULTIPLY", b.v("SCALE", cs, scale=b.m("MULTIPLY", band, fx_bright(b))), fx_tint(b), label="live tint")
    link(g, b.switch("RGBA", G["Starflow"], BLACK, add, "Starflow"), "Post Add", go)
    link(g, b.switch("FLOAT", G["Starflow"], 0.0, b.m("MULTIPLY", band, st), "Starflow"), "Alpha Add", go)
    finish(g, go, b)


def color_blend_uv2_group():
    g, gi, go, b = start("GI Color Blend UV2")
    sock(g, "Color Blend UV2", IN, BO, False)
    sock(g, "Color Blend UV2 Maps", IN, CL)
    for n, t, d in CBUV2:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Post Add", OUT, C)
    G = gi.outputs
    b.new_frame("ColorBlend_UV2: noise[ch](uv0 * ST + t * speed) offsets the mask UV; x = mode 0 sat(d + lv) (d = UV1 "
                "u / v, inverse) or mode 1 sat(sat(R scale * mask.r) + lv), lv = 2 lerp - 1", rows=9, color=(0.15, 0.2, 0.25))
    t = fx_time(b)
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    uv1 = b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"]
    nz = b.evaluate(G["Color Blend UV2 Maps"], [("Noise UV", "VECTOR", b.v("ADD", b.v("MULTIPLY_ADD", uv0, G["UV2 Blend Noise Scale"],
                                                                                       G["UV2 Blend Noise Offset"]),
                                                                           b.v("SCALE", G["UV2 Blend Noise Speed"], scale=t)))],
                    list(CBUV2_MAPS), "noise")
    n = b.m("MULTIPLY", channel(b, nz["Noise"], nz["Noise Alpha"], G["UV2 Blend Noise Channel"]), G["UV2 Blend Mask Noise"])
    muv = b.v("ADD", b.v("ADD", b.v("MULTIPLY_ADD", uv0, G["UV2 Blend Mask Scale"], G["UV2 Blend Mask Offset"]),
                         b.v("SCALE", G["UV2 Blend Mask Speed"], scale=t)), b.xyz(n, n, 0.0))
    kr, kg, kb = b.sep(b.evaluate(G["Color Blend UV2 Maps"], [("Mask UV", "VECTOR", muv)], list(CBUV2_MAPS), "mask")["Mask"])
    u1, v1, _ = b.sepxyz(uv1)
    d = b.index_switch("FLOAT", G["UV2 Blend Direction"], [u1, v1, 0.0], "direction")
    d = b.switch("FLOAT", G["UV2 Blend Inverse"], b.m("SUBTRACT", 1.0, d), d, "inverse")
    lv = b.m("MULTIPLY_ADD", G["UV2 Blend Lerp Value"], 2.0, -1.0, label="lv")
    x = b.index_switch("FLOAT", G["UV2 Blend Lerp Mode"], [b.sat(b.m("ADD", d, lv)),
                                                           b.sat(b.m("ADD", b.sat(b.m("MULTIPLY", G["UV2 Blend Mask R Scale"], kr)), lv)), 0.0],
                       "lerp mode")
    b.new_frame("A = lerp(lerp(c1, c2, smooth(sat((x - edge) / soft))), G dark colour, mask.g) + B colour x mask.b, added to "
                "both G-buffer colours", rows=8, color=(0.25, 0.2, 0.12))
    tt = b.smooth01(b.m("DIVIDE", b.m("SUBTRACT", x, G["UV2 Blend Edge"]), b.m("MAXIMUM", G["UV2 Blend Soft Edge"], 1e-5)))
    ec = b.mixc(tt, G["UV2 Blend Color 1"], G["UV2 Blend Color 2"], "emission colour")
    a = b.v("ADD", b.mixc(kg, ec, G["UV2 Blend Mask G Color"], "mask g"), b.v("SCALE", G["UV2 Blend Mask B Color"], scale=kb))
    a = b.v("MULTIPLY", b.v("SCALE", a, scale=fx_bright(b)), fx_tint(b), label="live brightness and tint")
    link(g, b.switch("RGBA", G["Color Blend UV2"], BLACK, a, "Color Blend UV2"), "Post Add", go)
    finish(g, go, b)


CRYSTAL_FEAT = ("Crystal Effect", "Crystal Parallax", "Crystal PBR", "Crystal MatCap")
CRYSTAL = [("Crystal Use Input", "INT", 0), ("Crystal Alpha", "FLOAT", 0.0), ("Crystal Blend Mode", "INT", 0),
           ("Crystal HDR Protect", "BOOLEAN", False), ("Crystal Desaturation", "FLOAT", 0.0), ("Crystal Brightness", "FLOAT", 1.0),
           ("Crystal Normal Scale", "FLOAT", 1.0), ("Parallax Dispersion", "FLOAT", 0.0), ("Parallax View Angle", "FLOAT", 0.0),
           ("Parallax View Mask", "FLOAT", 0.0), ("Crystal Metallic", "FLOAT", 0.0), ("Crystal Roughness", "FLOAT", 0.5),
           ("Crystal F0", "FLOAT", 0.04), ("Crystal Spec Color", "RGBA", W3), ("Crystal Cube Channel", "INT", 0),
           ("Crystal Cube Use Light Dir", "BOOLEAN", False), ("Crystal MatCap Size", "FLOAT", 1.0),
           ("Crystal MatCap Hue Shift", "FLOAT", 0.0), ("Crystal MatCap Intensity", "FLOAT", 1.0), ("Crystal Fresnel", "FLOAT", 0.0)]
CRYSTAL_SHARED = ("Parallax Tint", "Parallax Scale", "Parallax Offset", "Parallax Height", "Parallax Channel",
                  "Parallax Blend Amount", "Fresnel Color", "Fresnel Scale", "Fresnel Power", "Fresnel Additive", "Fresnel Invert",
                  "Has Cube Map", "Cube Map Brightness")
CRYSTAL_MAPS = (("MatCap", "RGBA"), ("MatCap Alpha", "FLOAT"), ("Cube", "RGBA"))
FROZEN = [("Frozen Crack", "BOOLEAN", True), ("Frozen UV1 Source", "INT", 0), ("Frozen Crack UV1", "BOOLEAN", False),
          ("Frozen Crack Scale", "VECTOR", ST1), ("Frozen Crack Offset", "VECTOR", ST0), ("Frozen Crack Normal Scale", "FLOAT", 0.0),
          ("Frozen Smooth Min", "FLOAT", 1.0), ("Frozen Smooth Max", "FLOAT", 1.0), ("Frozen Tint Lit", "RGBA", W3),
          ("Frozen Tint Dark", "RGBA", K3), ("Frozen Total Refract", "VECTOR", ST0), ("Frozen Underlayer Scale", "VECTOR", ST1),
          ("Frozen Underlayer Offset", "VECTOR", ST0), ("Frozen Underlayer Tint", "RGBA", W3), ("Frozen Underlayer Depth", "FLOAT", 0.0),
          ("Frozen Underlayer Affect Tint", "FLOAT", 0.0), ("Frozen Grazing Fade", "FLOAT", 1.0),
          ("Frozen Colorize Impurity", "FLOAT", 0.0), ("Frozen Impurity Lum", "FLOAT", 0.0), ("Frozen Colorize Fresnel", "FLOAT", 0.0),
          ("Frozen Impurity UV1", "BOOLEAN", False), ("Frozen Impurity Scale", "VECTOR", ST1), ("Frozen Impurity Offset", "VECTOR", ST0),
          ("Frozen Impurity Tint", "RGBA", K3), ("Frozen Impurity Depth", "FLOAT", 0.0), ("Frozen Crack Fresnel", "BOOLEAN", False),
          ("Frozen Fresnel Color", "RGBA", W3), ("Frozen Fresnel Power", "FLOAT", 1.0), ("Frozen Light Intensity", "FLOAT", 1.0),
          ("Frozen Smoothness", "FLOAT", 0.5), ("Frozen Diffuse Wrap", "FLOAT", 0.0), ("Frozen Diffuse Color", "RGBA", W3),
          ("Frozen Diffuse Mix", "FLOAT", 0.0), ("Frozen Spec Color", "RGBA", W3), ("Frozen Spec Mix", "FLOAT", 0.0),
          ("Frozen Ambient Color", "RGBA", K3), ("Frozen Ambient Intensity", "FLOAT", 1.0), ("Frozen Desaturate", "FLOAT", 0.0),
          ("Frozen Final Tint", "RGBA", W3), ("Frozen Force Emission", "FLOAT", 0.0)]
FROZEN_MAPS = (("Crack", "RGBA"), ("Crack 2", "RGBA"), ("Impurity Alpha", "FLOAT"), ("Impurity 2 Alpha", "FLOAT"),
               ("Underlayer", "RGBA"))
ERAMP = [("Emission Ramp Source", "INT", 0), ("Emission Ramp Tex UV", "INT", 0), ("Emission Ramp Tex Scale", "VECTOR", ST1),
         ("Emission Ramp Tex Offset", "VECTOR", ST0), ("Emission Ramp Tex Channel", "INT", 0),
         ("Emission Ramp Gradient Offset", "FLOAT", 0.0), ("Emission Ramp Gradient Softness", "FLOAT", 1.0),
         ("Emission Ramp Brightness", "FLOAT", 1.0), ("Emission Ramp Mask UV", "INT", 0), ("Emission Ramp Mask Scale", "VECTOR", ST1),
         ("Emission Ramp Mask Offset", "VECTOR", ST0), ("Emission Ramp Mask Channel", "INT", 0),
         ("Emission Ramp Mask Brightness", "FLOAT", 1.0), ("Emission Ramp Strength", "FLOAT", 1.0)]
ERAMP_MAPS = (("Ramp Tex", "RGBA"), ("Ramp Tex Alpha", "FLOAT"), ("Ramp", "RGBA"), ("Mask", "RGBA"), ("Mask Alpha", "FLOAT"))
DIRMASK = [("Direction Mask", "BOOLEAN", False), ("Direction Mask UV", "INT", 2), ("Direction Mask Dir", "VECTOR", (-1.0, 0.0, 0.0)),
           ("Direction Mask Range", "FLOAT", 0.0), ("Direction Mask Fade", "FLOAT", 1.0)]
LOCALDIR = [("Local Dir Mask", "BOOLEAN", False), ("Local Dir Mask Dir", "VECTOR", (0.0, 0.0, 1.0)),
            ("Local Dir Mask Range", "FLOAT", 0.0), ("Local Dir Mask Fade", "FLOAT", 1.0)]
MAGF2 = [("Mag Layer 1", "BOOLEAN", True), ("Mag Force 2", "BOOLEAN", False), ("Mag 2 Line UV", "INT", 0),
         ("Mag 2 Line Dir", "VECTOR", (1.0, 1.0, 0.0)), ("Mag 2 Line Frequency", "FLOAT", 1.0), ("Mag 2 Line Speed", "FLOAT", 0.0),
         ("Mag 2 Line Width", "FLOAT", 1.0), ("Mag 2 Line Edge Fade", "FLOAT", 0.5), ("Mag 2 Line Color", "RGBA", W3),
         ("Mag 2 Line Alpha", "FLOAT", 1.0), ("Mag 2 Line Opacity", "FLOAT", 1.0), ("Mag 2 Line Noise", "BOOLEAN", False),
         ("Mag 2 Noise UV", "INT", 0), ("Mag 2 Noise Scale", "VECTOR", ST1), ("Mag 2 Noise Offset", "VECTOR", ST0),
         ("Mag 2 Noise Speed", "VECTOR", ST0), ("Mag 2 Noise Channel", "INT", 0), ("Mag 2 Noise Intensity", "FLOAT", 0.0),
         ("Mag 2 Mask", "BOOLEAN", False), ("Mag 2 Mask UV", "INT", 0), ("Mag 2 Mask Scale", "VECTOR", ST1),
         ("Mag 2 Mask Offset", "VECTOR", ST0), ("Mag 2 Mask Speed", "VECTOR", ST0), ("Mag 2 Mask Channel", "INT", 0),
         ("Mag 2 Mask Gradient Offset", "FLOAT", 0.0), ("Mag 2 Mask Softness", "FLOAT", 1.0)] + LOCALDIR + [
         ("Mag Gradient Ramp", "BOOLEAN", False), ("Mag Ramp Invert", "BOOLEAN", False), ("Mag Ramp Clamp", "VECTOR", (0.0, 1.0, 0.0)),
         ("Mag Ramp Intensity", "FLOAT", 1.0)]
MAGF = DIRMASK + [("Mag Line UV", "INT", 1), ("Mag Line Dir", "VECTOR", (1.0, 1.0, 0.0)), ("Mag Line Frequency", "FLOAT", 1.0),
                  ("Mag Line Speed", "FLOAT", 0.0), ("Mag Line Width", "FLOAT", 1.0), ("Mag Line Edge Fade", "FLOAT", 0.5),
                  ("Mag Line Color", "RGBA", W3), ("Mag Line Alpha", "FLOAT", 1.0), ("Mag Line Opacity", "FLOAT", 1.0),
                  ("Mag Line Noise", "BOOLEAN", False), ("Mag Noise UV", "INT", 1), ("Mag Noise Scale", "VECTOR", ST1),
                  ("Mag Noise Offset", "VECTOR", ST0), ("Mag Noise Speed", "VECTOR", ST0), ("Mag Noise Channel", "INT", 0),
                  ("Mag Noise Intensity", "FLOAT", 0.0), ("Mag Mask", "BOOLEAN", False), ("Mag Mask UV", "INT", 1),
                  ("Mag Mask Scale", "VECTOR", ST1), ("Mag Mask Offset", "VECTOR", ST0), ("Mag Mask Speed", "VECTOR", ST0),
                  ("Mag Mask Channel", "INT", 0), ("Mag Mask Gradient Offset", "FLOAT", 0.0), ("Mag Mask Softness", "FLOAT", 1.0),
                  ("Mag Rim", "BOOLEAN", False), ("Mag Rim Range", "FLOAT", 0.0), ("Mag Rim Edge Fade", "FLOAT", 0.5),
                  ("Mag Rim Color", "RGBA", W3), ("Mag Rim Alpha", "FLOAT", 0.0)] + MAGF2
GRANITE = [("Granite Noise", "BOOLEAN", False), ("Granite Noise UV", "INT", 0), ("Granite Noise Scale", "VECTOR", ST1),
           ("Granite Noise Offset", "VECTOR", ST0), ("Granite Noise Speed", "VECTOR", (1.0, 1.0, 0.0)), ("Granite Noise Channel", "INT", 0),
           ("Granite Noise Brightness", "FLOAT", 1.0), ("Granite Noise Add", "FLOAT", 0.0), ("Granite Noise Random", "BOOLEAN", False),
           ("Granite Noise Random Scale", "VECTOR", ST1), ("Granite Noise Random Offset", "VECTOR", ST0),
           ("Granite Noise Mask", "BOOLEAN", False), ("Granite Noise Mask Scale", "VECTOR", ST1),
           ("Granite Noise Mask Offset", "VECTOR", ST0), ("Granite Noise Mask Channel", "INT", 0),
           ("Granite Noise Mask Brightness", "FLOAT", 1.0), ("Granite Noise Mask Add", "FLOAT", 0.0),
           ("Granite Parallax UV", "INT", 0), ("Granite Parallax Scale", "VECTOR", ST1), ("Granite Parallax Offset", "VECTOR", ST0),
           ("Granite Detail Intensity", "FLOAT", 1.0), ("Granite Detail Clamp", "BOOLEAN", True), ("Granite Flow", "BOOLEAN", False),
           ("Granite Flow Speed", "VECTOR", ST0), ("Granite Flow Speed R", "VECTOR", (0.25, 0.25, 0.0)),
           ("Granite Flow Speed G", "VECTOR", (0.25, 0.25, 0.0)), ("Granite Flow Noise", "FLOAT", 0.0),
           ("Granite Flow Channel", "INT", 0), ("Granite Flow Scale", "FLOAT", 1.0)]
for _c, _ch in (("R", 0), ("G", 1)):
    GRANITE += [("Granite Detail %s Channel" % _c, "INT", _ch), ("Granite Detail %s Color" % _c, "RGBA", W3),
                ("Granite Detail %s Min" % _c, "RGBA", K3), ("Granite Detail %s Tiling" % _c, "FLOAT", 1.0),
                ("Granite Detail %s Fade" % _c, "FLOAT", 1000.0), ("Granite Detail %s Depth" % _c, "FLOAT", 0.0)]
GRANITE += [("Granite Falloff Scale", "FLOAT", 0.0), ("Granite Falloff Power", "FLOAT", 0.1), ("Granite Blend Channel", "INT", 0),
            ("Granite Blend Type", "INT", 0), ("Granite Blend Opacity", "FLOAT", 1.0), ("Granite Fresnel Power", "FLOAT", 5.0),
            ("Granite Fresnel Scale", "FLOAT", 1.0), ("Granite Fresnel Invert", "BOOLEAN", False),
            ("Granite Fresnel Alpha", "BOOLEAN", False), ("Granite Base UV", "INT", 0), ("Granite Base Scale", "VECTOR", ST1),
            ("Granite Base Offset", "VECTOR", ST0), ("Granite Base Scale Tiling", "BOOLEAN", False), ("Granite Base Channel", "INT", 0),
            ("Granite Base Alpha Channel", "INT", 0), ("Granite Base Alpha Brightness", "FLOAT", 1.0),
            ("Granite Base Random U", "BOOLEAN", False), ("Granite Base Random V", "BOOLEAN", False),
            ("Granite Base Random Scale", "VECTOR", ST1), ("Granite Base Random Offset", "VECTOR", ST0),
            ("Granite Base Speed", "VECTOR", (1.0, 1.0, 0.0)), ("Granite Base UV Offset", "VECTOR", ST0),
            ("Granite Base Color", "RGBA", W3), ("Granite Base Alpha", "FLOAT", 1.0), ("Granite Base Tint 1", "RGBA", W3),
            ("Granite Base Tint 2", "RGBA", K3), ("Granite Base Tint Scaler", "FLOAT", 1.0),
            ("Granite Parallax Albedo", "BOOLEAN", False)] + [("Granite Blend %d" % _k, "INT", 0) for _k in range(1, 6)]
GRANITE_TEX = ("Noise", "Noise 2", "Noise Mask", "Flow", "Detail R", "Detail G", "Base", "Base 2")
GRANITE_MAPS = tuple(x for n in GRANITE_TEX for x in ((n, "RGBA"), (n + " Alpha", "FLOAT")))
BLOOM = [("Bloom Color", "RGBA", W3), ("Bloom Scale", "FLOAT", 1.3)]
NEW_FEAT = CRYSTAL_FEAT + ("Frozen", "Emission Ramp", "Mag Force", "Granite", "Emission Fix", "Shadow From Lit", "Emission Bloom")


def shared_default(n):
    return next((t, d) for k, t, d in EFFECT + SLIME if k == n)


def ggx_group():
    g, gi, go, b = start("GI GGX")
    sock(g, "Normal", IN, V)
    sock(g, "View", IN, V)
    sock(g, "Light", IN, V)
    sock(g, "A2", IN, F, 0.25)
    sock(g, "F0", IN, F, 0.04)
    sock(g, "Value", OUT, F)
    G = gi.outputs
    b.new_frame("GGX (Crystal PBR, Frozen scene light): D = min(12, a2 / (pi (sat(N.H)^2 (a2 - 1) + 1)^2)), F = F0 + (1 - F0) "
                "(1 - sat(L.H))^5 x 2 (1 - a2)", rows=8, color=(0.25, 0.25, 0.12))
    h = b.v("NORMALIZE", b.v("ADD", G["View"], G["Light"]), label="H")
    nh = b.sat(b.v("DOT_PRODUCT", G["Normal"], h))
    a2 = G["A2"]
    den = b.m("MULTIPLY", b.m("POWER", b.m("MULTIPLY_ADD", b.m("MULTIPLY", nh, nh), b.m("SUBTRACT", a2, 1.0), 1.0), 2.0), 3.14159265)
    d = b.m("MINIMUM", b.m("DIVIDE", a2, b.m("MAXIMUM", den, 1e-8)), 12.0, label="D")
    lh = b.sat(b.v("DOT_PRODUCT", G["Light"], h))
    f5 = b.m("MULTIPLY", b.m("POWER", b.m("SUBTRACT", 1.0, lh), 5.0), b.m("MULTIPLY", b.m("SUBTRACT", 1.0, a2), 2.0))
    fr = b.m("MULTIPLY_ADD", b.m("SUBTRACT", 1.0, G["F0"]), f5, G["F0"], label="F")
    link(g, b.m("MULTIPLY", d, fr), "Value", go)
    finish(g, go, b)


def crystal_surface_group():
    g, gi, go, b = start("GI Crystal Surface")
    sock(g, "Crystal Effect", IN, BO, False)
    sock(g, "Surface", IN, BU)
    sock(g, "LightMap Color", IN, C, (0.5, 0.5, 1.0))
    sock(g, "Crystal Use Input", IN, I, 0)
    sock(g, "Crystal Normal Scale", IN, F, 1.0)
    sock(g, "Surface", OUT, BU)
    sock(g, "Crystal Mask", OUT, F)
    sock(g, "Crystal Normal", OUT, V)
    G = gi.outputs
    b.new_frame("Crystal IDs: Use Input 0 all, 1 none, 2..6 -> ID = Use Input - 1", rows=8, color=(0.25, 0.2, 0.15))
    SU = b.unbundle(G["Surface"], SURF, "Surface")
    cm = b.index_switch("FLOAT", G["Crystal Use Input"], [1.0, 0.0] + [b.m("COMPARE", SU["ID"], float(k), 0.01) for k in range(1, 6)],
                        "crystal ID mask")
    cm = b.switch("FLOAT", G["Crystal Effect"], 0.0, cm, "Crystal Effect")
    b.new_frame("Lightmap normal: n = normalize(LM.rgb * 2 - 1), th = acos(n.z) x scale, Unity (n.x s, cos th, n.y s) as a world "
                "normal (no TBN) -> Blender (-n.x s, -n.y s, cos th)", rows=8, color=(0.15, 0.2, 0.25))
    lr, lg, lb = b.sep(G["LightMap Color"])
    n = b.v("NORMALIZE", b.xyz(b.m("MULTIPLY_ADD", lr, 2.0, -1.0), b.m("MULTIPLY_ADD", lg, 2.0, -1.0), b.m("MULTIPLY_ADD", lb, 2.0, -1.0)))
    nx, ny, nz = b.sepxyz(n)
    th = b.m("MULTIPLY", b.m("ARCCOSINE", b.m("MINIMUM", b.m("MAXIMUM", nz, -1.0), 1.0)), G["Crystal Normal Scale"], label="th")
    s = b.m("DIVIDE", b.m("SINE", th), b.m("SQRT", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, b.m("MULTIPLY", nz, nz)), 1e-8)), label="s")
    nc = b.v("NORMALIZE", b.xyz(b.m("MULTIPLY", b.m("MULTIPLY", nx, s), -1.0), b.m("MULTIPLY", b.m("MULTIPLY", ny, s), -1.0),
                                b.m("COSINE", th)), label="Nc")
    link(g, b.mixv(cm, SU["Normal"], nc, "crystal normal"), "Crystal Normal", go)
    link(g, cm, "Crystal Mask", go)
    b.new_frame("Lightmap override on crystal IDs: LM := (0, 1, .5, .5): no spec, no metal, AO .5, LM.g 1", rows=8,
                color=(0.2, 0.2, 0.15))
    over = {"AO": 0.5, "AO Raw": 0.5, "Spec Mask": 0.0, "Spec Thresh": 0.5, "Metal Mask": 0.0, "Face Region": 0.0, "AO Lit": 0.0,
            "AO Dark": 0.0, "LightMap G": 1.0}
    out = b.bundle([(k, t, b.mixf(cm, SU[k], over[k], k) if k in over else SU[k]) for k, t in SURF], "Surface")
    link(g, b.switch("BUNDLE", G["Crystal Effect"], G["Surface"], out, "Crystal Effect"), "Surface", go)
    finish(g, go, b)


def crystal_group():
    g, gi, go, b = start("GI Crystal")
    for n in CRYSTAL_FEAT:
        sock(g, n, IN, BO, False)
    sock(g, "Crystal Maps", IN, CL)
    sock(g, "Parallax Map", IN, CL)
    sock(g, "Surface", IN, BU)
    sock(g, "Light", IN, BU)
    sock(g, "Crystal Mask", IN, F, 0.0)
    sock(g, "Crystal Normal", IN, V)
    for n, t, d in CRYSTAL:
        sock(g, n, IN, SOCK[t], d)
    for n in CRYSTAL_SHARED:
        t, d = shared_default(n)
        sock(g, n, IN, SOCK[t], d)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    G = gi.outputs
    b.new_frame("Inputs: view, mesh normal, UV0 tangent frame, light, crystal normal Nc", rows=7, color=(0.2, 0.2, 0.2))
    SU = b.unbundle(G["Surface"], [("Normal", "VECTOR")], "Surface")
    LI = b.unbundle(G["Light"], [("Dir", "VECTOR")], "Light")
    geo = b.new("ShaderNodeNewGeometry")
    vw = geo.outputs["Incoming"]
    nn = b.v("NORMALIZE", SU["Normal"])
    nc = b.v("NORMALIZE", G["Crystal Normal"])
    tg = b.new("ShaderNodeTangent", "UV0 tangent", direction_type="UV_MAP", uv_map="UV0").outputs["Tangent"]
    bt = b.v("CROSS_PRODUCT", nn, tg, label="bitangent")
    cm = G["Crystal Mask"]
    b.new_frame("Parallax: uvP = uv0 x ST - height (T.V, B.V) / N.V; dispersion samples R at +d, B at -d; channel; x tint x "
                "blend x lerp(1, smoothstep(angle - .5, angle, sat(N.V)), view mask)", rows=9, color=(0.15, 0.2, 0.25))
    ndv = b.v("DOT_PRODUCT", nn, vw, label="N.V")
    k = b.m("DIVIDE", G["Parallax Height"], ndv)
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    uvp = b.v("SUBTRACT", b.v("MULTIPLY_ADD", uv0, G["Parallax Scale"], G["Parallax Offset"]),
              b.xyz(b.m("MULTIPLY", b.v("DOT_PRODUCT", tg, vw), k), b.m("MULTIPLY", b.v("DOT_PRODUCT", bt, vw), k), 0.0), label="uvP")
    dd = G["Parallax Dispersion"]
    out = [("Color", "RGBA"), ("Alpha", "FLOAT")]
    p0 = b.evaluate(G["Parallax Map"], [("UV", "VECTOR", uvp)], out, "parallax")
    pr = b.evaluate(G["Parallax Map"], [("UV", "VECTOR", b.v("ADD", uvp, b.xyz(dd, dd, 0.0)))], out, "parallax + d")
    pb = b.evaluate(G["Parallax Map"], [("UV", "VECTOR", b.v("SUBTRACT", uvp, b.xyz(dd, dd, 0.0)))], out, "parallax - d")
    _, g0, _ = b.sep(p0["Color"])
    disp = b.xyz(b.sep(pr["Color"])[0], g0, b.sep(pb["Color"])[2], label="dispersed")
    pt = b.switch("RGBA", b.m("LESS_THAN", dd, 0.001), disp, p0["Color"], "dispersion off")
    pc = channel_rgb(b, pt, p0["Alpha"], G["Parallax Channel"])
    sv = b.smooth01(b.m("MULTIPLY", b.m("ADD", b.m("SUBTRACT", b.sat(ndv), G["Parallax View Angle"]), 0.5), 2.0))
    vm = b.mixf(G["Parallax View Mask"], 1.0, sv, "view mask")
    fp = b.v("SCALE", b.v("MULTIPLY", pc, G["Parallax Tint"]), scale=b.m("MULTIPLY", G["Parallax Blend Amount"], vm), label="Fp")
    fp = b.switch("RGBA", G["Crystal Parallax"], BLACK, fp, "Crystal Parallax")
    b.new_frame("PBR: fake back light Lb = normalize(Unity L x (-1, .5, -1)) = Blender (-x, -y, .5 z); GGX(Nc, Lb; a2 = rough^4, "
                "F0 (1 - metallic)) x spec colour x Nc.Lb (not clamped)", rows=8, color=(0.25, 0.25, 0.12))
    lx, ly, lz = b.sepxyz(LI["Dir"])
    lbk = b.v("NORMALIZE", b.xyz(b.m("MULTIPLY", lx, -1.0), b.m("MULTIPLY", ly, -1.0), b.m("MULTIPLY", lz, 0.5)), label="Lb")
    a2 = b.m("POWER", G["Crystal Roughness"], 4.0, label="a2")
    f0 = b.m("MULTIPLY", G["Crystal F0"], b.m("SUBTRACT", 1.0, G["Crystal Metallic"]))
    gg = b.group("GI GGX", Normal=nc, View=vw, Light=lbk, A2=a2, F0=f0).outputs["Value"]
    fpbr = b.v("SCALE", G["Crystal Spec Color"], scale=b.m("MULTIPLY", gg, b.v("DOT_PRODUCT", nc, lbk)), label="Fpbr")
    fpbr = b.switch("RGBA", G["Crystal PBR"], BLACK, fpbr, "Crystal PBR")
    b.new_frame("Cube (texture not exported: Has Cube Map off): Unity Nq = (Nc.x, Nc.z, Nc.y) (+ L), R = V - 2 (V.Nq) Nq, back to "
                "Blender axes; channel x brightness. MatCap: view-space Nc x size x .5 + .5, hue shift x sat(intensity x A)",
                rows=10, color=(0.2, 0.15, 0.25))
    ncx, ncy, ncz = b.sepxyz(nc)
    nq = b.xyz(b.m("MULTIPLY", ncx, -1.0), b.m("MULTIPLY", ncy, -1.0), ncz, label="Nq (Unity)")
    nq = b.switch("VECTOR", G["Crystal Cube Use Light Dir"], nq, b.v("NORMALIZE", b.v("ADD", nq, unity_axes(b, LI["Dir"]))), "use light dir")
    vu = unity_axes(b, vw)
    rq = b.v("SUBTRACT", vu, b.v("SCALE", nq, scale=b.m("MULTIPLY", b.v("DOT_PRODUCT", vu, nq), 2.0)), label="Rq (Unity)")
    rx, ry, rz = b.sepxyz(rq)
    rqb = b.xyz(b.m("MULTIPLY", rx, -1.0), b.m("MULTIPLY", rz, -1.0), ry, label="cube dir (Blender)")
    vt = b.new("ShaderNodeVectorTransform", vector_type="NORMAL", convert_from="WORLD", convert_to="CAMERA")
    b.put(vt.inputs["Vector"], nc)
    cx, cy, _ = b.sepxyz(vt.outputs[0])
    sz = b.m("MULTIPLY", G["Crystal MatCap Size"], 0.5)
    muv = b.xyz(b.m("MULTIPLY_ADD", cx, sz, 0.5), b.m("MULTIPLY_ADD", cy, sz, 0.5), 0.0, label="matcap UV")
    cmp_ = b.evaluate(G["Crystal Maps"], [("MatCap UV", "VECTOR", muv), ("Cube Dir", "VECTOR", rqb)], list(CRYSTAL_MAPS), "crystal maps")
    fc = b.v("SCALE", channel_rgb(b, cmp_["Cube"], 0.0, G["Crystal Cube Channel"], "cube channel"), scale=G["Cube Map Brightness"])
    fc = b.switch("RGBA", G["Has Cube Map"], BLACK, fc, "Has Cube Map")
    hs = b.new("ShaderNodeHueSaturation", "matcap hue shift")
    b.put(hs.inputs["Hue"], b.m("FRACT", b.m("MULTIPLY_ADD", G["Crystal MatCap Hue Shift"], 0.15915494, 0.5)))
    b.put(hs.inputs["Color"], cmp_["MatCap"])
    fm = b.v("SCALE", hs.outputs["Color"], scale=b.sat(b.m("MULTIPLY", G["Crystal MatCap Intensity"], cmp_["MatCap Alpha"])), label="Fm")
    fm = b.switch("RGBA", G["Crystal MatCap"], BLACK, fm, "Crystal MatCap")
    b.new_frame("F = Fp + Fpbr + Fcube + Fm; fresnel fr = sat(scale (1 - min(1, |V.Nc|))^power) (invert), F += factor ((additive "
                "? colour + F : colour F) - F) fr", rows=8, color=(0.25, 0.2, 0.12))
    fsum = b.v("ADD", b.v("ADD", fp, fpbr), b.v("ADD", fc, fm), label="F")
    fr = b.sat(b.m("MULTIPLY", G["Fresnel Scale"], b.m("POWER", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, b.m("MINIMUM", b.m("ABSOLUTE", b.v(
        "DOT_PRODUCT", vw, nc)), 1.0)), 1e-4), G["Fresnel Power"])))
    fr = b.switch("FLOAT", G["Fresnel Invert"], fr, b.m("SUBTRACT", 1.0, fr), "Fresnel Invert")
    fa = b.switch("RGBA", G["Fresnel Additive"], b.v("MULTIPLY", G["Fresnel Color"], fsum), b.v("ADD", G["Fresnel Color"], fsum), "additive")
    fsum = b.v("ADD", fsum, b.v("SCALE", b.v("SUBTRACT", fa, fsum), scale=b.m("MULTIPLY", G["Crystal Fresnel"], fr)), label="F + fresnel")
    b.new_frame("Blend onto the lit and shadow colours: GI Blend Mode (8 modes, HDR protect), weight alpha x crystal mask; then "
                "lerp(C, luminance, desat) x brightness on crystal IDs", rows=10, color=(0.22, 0.15, 0.2))
    ka = b.m("MULTIPLY", G["Crystal Alpha"], cm, label="k")
    ds = b.m("MULTIPLY", G["Crystal Desaturation"], cm)
    br = b.mixf(cm, 1.0, G["Crystal Brightness"], "brightness")
    ci, co, cur = le_chain(b, G, "Crystal Effect", "Crystal")
    new = {}
    for n in ("Color", "Shadow Color"):
        x = b.group("GI Blend Mode", "Crystal blend " + n, Base=cur[n], Top=fsum, Amount=ka, Mode=G["Crystal Blend Mode"],
                    HDR__Protect=G["Crystal HDR Protect"]).outputs["Color"]
        lum = b.v("DOT_PRODUCT", x, (0.0397, 0.4580, 0.0061), label="luminance")
        new[n] = b.v("SCALE", b.mixc(ds, x, b.xyz(lum, lum, lum), "desaturate"), scale=br, label="brightness " + n)
    le_finish(b, g, go, G, "Crystal Effect", co, cur, new)
    finish(g, go, b)


def frozen_group():
    g, gi, go, b = start("GI Frozen")
    sock(g, "Frozen", IN, BO, False)
    sock(g, "Frozen Maps", IN, CL)
    sock(g, "Main Tex", IN, C, WHITE)
    sock(g, "Surface", IN, BU)
    sock(g, "Params", IN, BU)
    sock(g, "Light", IN, BU)
    for n, t, d in FROZEN:
        sock(g, n, IN, SOCK[t], d)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    G = gi.outputs
    b.new_frame("Character_SRP_Frozen inputs: UV0, UV1 source (0 zeros = missing channel, 1 UV0, 2 UV1), UV0 tangent frame, "
                "Vt = (T.V, B.V), N.V", rows=8, color=(0.2, 0.2, 0.2))
    SU = b.unbundle(G["Surface"], [("Normal", "VECTOR"), ("Emission Alpha", "FLOAT")], "Surface")
    P = b.unbundle(G["Params"], [("Emission Color", "RGBA"), ("Emission Scaler", "FLOAT")], "emission")
    LI = b.unbundle(G["Light"], [("Dir", "VECTOR")], "Light")
    geo = b.new("ShaderNodeNewGeometry")
    vw = geo.outputs["Incoming"]
    nn = b.v("NORMALIZE", SU["Normal"])
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    uv1 = b.index_switch("VECTOR", G["Frozen UV1 Source"], [(0.0, 0.0, 0.0), uv0,
                                                            b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"]], "UV1 source")
    tg = b.new("ShaderNodeTangent", "UV0 tangent", direction_type="UV_MAP", uv_map="UV0").outputs["Tangent"]
    bt = b.v("CROSS_PRODUCT", nn, tg, label="bitangent")
    ndv = b.v("DOT_PRODUCT", nn, vw, label="N.V")
    vt = b.xyz(b.v("DOT_PRODUCT", tg, vw), b.v("DOT_PRODUCT", bt, vw), 0.0, label="Vt")
    trx, tr_y, _ = b.sepxyz(G["Frozen Total Refract"])
    par = b.v("SCALE", vt, scale=b.m("DIVIDE", 1.0, b.mixf(b.m("GREATER_THAN", tr_y, 1e-5), b.m("MAXIMUM", ndv, 1e-5),
                                                            b.m("MAXIMUM", tr_y, b.m("ABSOLUTE", ndv)))), label="par")
    b.new_frame("Crack map (NSH): RG normal (uv0, or UV1 x ST), B = crack mask z; n2 = (rg * 2 - 1) x scale; smoothness, tint "
                "lerp(dark, lit, z) x z; ro = refract.x x n2", rows=9, color=(0.15, 0.2, 0.25))
    cuv2 = b.v("MULTIPLY_ADD", uv1, G["Frozen Crack Scale"], G["Frozen Crack Offset"])
    mp = b.evaluate(G["Frozen Maps"], [("Crack UV", "VECTOR", uv0), ("Crack 2 UV", "VECTOR", cuv2)],
                    [("Crack", "RGBA"), ("Crack 2", "RGBA")], "crack maps")
    c0r, c0g, z = b.sep(mp["Crack"])
    c2r, c2g, _ = b.sep(mp["Crack 2"])
    cr = b.switch("FLOAT", G["Frozen Crack UV1"], c0r, c2r, "crack UV1 r")
    cg = b.switch("FLOAT", G["Frozen Crack UV1"], c0g, c2g, "crack UV1 g")
    n2 = b.v("SCALE", b.xyz(b.m("MULTIPLY_ADD", cr, 2.0, -1.0), b.m("MULTIPLY_ADD", cg, 2.0, -1.0), 0.0),
             scale=G["Frozen Crack Normal Scale"], label="n2")
    sm = b.sat(b.m("MULTIPLY_ADD", z, b.m("SUBTRACT", G["Frozen Smooth Min"], G["Frozen Smooth Max"]), G["Frozen Smooth Max"]))
    tz = b.v("SCALE", b.mixc(z, G["Frozen Tint Dark"], G["Frozen Tint Lit"], "tint"), scale=z, label="tz")
    ro = b.v("SCALE", n2, scale=trx, label="ro")
    b.new_frame("Underlayer U = tex((uv0 + ro d - par d) ST) x tint; impurity (UV1 or uv0 + ro d - par d) two samples (+ .333) "
                "of A x tint; luminance colourise (Rec.709)", rows=10, color=(0.25, 0.2, 0.12))
    ud = G["Frozen Underlayer Depth"]
    shift_u = b.v("SUBTRACT", b.v("SCALE", ro, scale=ud), b.v("SCALE", par, scale=ud))
    uvu = b.v("MULTIPLY_ADD", b.v("ADD", uv0, shift_u), G["Frozen Underlayer Scale"], G["Frozen Underlayer Offset"], label="uvU")
    idp = G["Frozen Impurity Depth"]
    shift_i = b.v("SUBTRACT", b.v("SCALE", ro, scale=idp), b.v("SCALE", par, scale=idp))
    ib = b.switch("VECTOR", G["Frozen Impurity UV1"], uv0, b.v("MULTIPLY_ADD", uv1, G["Frozen Impurity Scale"], G["Frozen Impurity Offset"]),
                  "impurity UV1")
    uvi = b.v("ADD", ib, shift_i, label="uvI")
    uvi2 = b.v("ADD", b.v("ADD", uvi, shift_i), (0.333, 0.333, 0.0))
    mq = b.evaluate(G["Frozen Maps"], [("Underlayer UV", "VECTOR", uvu), ("Impurity UV", "VECTOR", uvi), ("Impurity 2 UV", "VECTOR", uvi2)],
                    [("Underlayer", "RGBA"), ("Impurity Alpha", "FLOAT"), ("Impurity 2 Alpha", "FLOAT")], "underlayer, impurity")
    rec = (0.2127, 0.7152, 0.0722)
    U = b.v("MULTIPLY", mq["Underlayer"], G["Frozen Underlayer Tint"], label="U")
    lu = b.m("MAXIMUM", b.v("DOT_PRODUCT", U, rec), 1e-5, label="lum U")
    uc = b.v("SCALE", U, scale=b.m("DIVIDE", 1.0, lu), label="Uc")
    imp = b.m("ADD", mq["Impurity Alpha"], mq["Impurity 2 Alpha"])
    ic = b.v("SCALE", G["Frozen Impurity Tint"], scale=imp, label="iC")
    li = b.v("DOT_PRODUCT", ic, rec)
    li2 = b.mixf(G["Frozen Impurity Lum"], li, b.m("MULTIPLY", li, lu))
    ic2 = b.mixc(G["Frozen Colorize Impurity"], b.v("SCALE", ic, scale=b.m("DIVIDE", li2, b.m("MAXIMUM", li, 1e-5))),
                 b.v("SCALE", uc, scale=li2), "iC'")
    b.new_frame("base = (tz + affect (1 - tz)) iC' + tz + U min(1, sat(N.V)^grazing); crack normal Nf; crack fresnel; emission "
                "lerp(base, base x emission colour x scaler, alpha)", rows=10, color=(0.2, 0.22, 0.12))
    one = (1.0, 1.0, 1.0)
    w = b.v("ADD", tz, b.v("SCALE", b.v("SUBTRACT", one, tz), scale=G["Frozen Underlayer Affect Tint"]))
    base = b.v("ADD", b.v("ADD", b.v("MULTIPLY", w, ic2), tz),
               b.v("SCALE", U, scale=b.m("MINIMUM", b.m("POWER", b.m("MAXIMUM", b.sat(ndv), 1e-6), G["Frozen Grazing Fade"]), 1.0)), label="base")
    n2x, n2y, _ = b.sepxyz(n2)
    nzf = b.m("SQRT", b.m("SUBTRACT", 1.0, b.m("MINIMUM", b.v("DOT_PRODUCT", n2, n2), 1.0)))
    nf = b.v("NORMALIZE", b.v("ADD", b.v("ADD", b.v("SCALE", tg, scale=n2x), b.v("SCALE", bt, scale=n2y)), b.v("SCALE", nn, scale=nzf)),
             label="Nf")
    fcl = G["Frozen Fresnel Color"]
    fcol = b.mixc(G["Frozen Colorize Fresnel"], fcl, b.v("SCALE", uc, scale=b.v("DOT_PRODUCT", fcl, rec)), "fresnel colour")
    fpow = b.m("POWER", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, b.sat(b.v("DOT_PRODUCT", nf, vw))), 1e-4), G["Frozen Fresnel Power"])
    base = b.switch("RGBA", G["Frozen Crack Fresnel"], base, b.v("ADD", base, b.v("SCALE", fcol, scale=fpow)), "Frozen Crack Fresnel")
    ea = SU["Emission Alpha"]
    crack = G["Frozen Crack"]
    base = b.switch("RGBA", crack, G["Main Tex"], base, "Frozen Crack")
    nf = b.switch("VECTOR", crack, nn, nf, "Frozen Crack normal")
    sm = b.switch("FLOAT", crack, 0.0, sm, "Frozen Crack smoothness")
    A = b.mixc(ea, base, b.v("SCALE", b.v("MULTIPLY", base, P["Emission Color"]), scale=P["Emission Scaler"]), "emission")
    b.new_frame("Scene lighting: wrap sat((Nf.L + w) / (1 + w)^2) x lerp(1, diffuse colour, mix) + ambient, GGX(a2 = (1 - "
                "sat(smooth x sm))^4, F0 .04) x lerp(1, spec colour, mix) x sat(Nf.L); lerp(A, lit, intensity); desaturate; "
                "x final tint", rows=10, color=(0.25, 0.25, 0.12))
    ld = LI["Dir"]
    nl = b.v("DOT_PRODUCT", nf, ld, label="Nf.L")
    wr = G["Frozen Diffuse Wrap"]
    wrap = b.sat(b.m("DIVIDE", b.m("ADD", nl, wr), b.m("POWER", b.m("ADD", wr, 1.0), 2.0)), )
    cd = b.mixc(G["Frozen Diffuse Mix"], WHITE, G["Frozen Diffuse Color"], "diffuse colour")
    a2 = b.m("POWER", b.m("SUBTRACT", 1.0, b.sat(b.m("MULTIPLY", G["Frozen Smoothness"], sm))), 4.0, label="a2")
    gg = b.group("GI GGX", Normal=nf, View=vw, Light=ld, A2=a2, F0=0.04).outputs["Value"]
    spec = b.v("SCALE", b.mixc(G["Frozen Spec Mix"], WHITE, G["Frozen Spec Color"], "spec colour"), scale=b.m("MULTIPLY", gg, b.sat(nl)))
    amb = b.v("SCALE", G["Frozen Ambient Color"], scale=G["Frozen Ambient Intensity"], label="ambient")
    litc = b.v("ADD", b.v("MULTIPLY", b.v("ADD", b.v("SCALE", cd, scale=wrap), amb), A), spec)
    c = b.mixc(G["Frozen Light Intensity"], A, litc, "scene light")
    csh = b.mixc(G["Frozen Light Intensity"], A, b.v("MULTIPLY", amb, A), "scene light (shadow)")
    res = {}
    for n, x in (("Color", c), ("Shadow Color", csh)):
        lum = b.v("DOT_PRODUCT", x, (0.0397, 0.4580, 0.0061))
        res[n] = b.v("MULTIPLY", b.mixc(G["Frozen Desaturate"], x, b.xyz(lum, lum, lum), "desaturate"), G["Frozen Final Tint"],
                     label="final tint " + n)
    ci, co, cur = le_chain(b, G, "Frozen", "Frozen")
    res["Emission Alpha"] = b.m("MAXIMUM", cur["Emission Alpha"], G["Frozen Force Emission"], label="force emission")
    le_finish(b, g, go, G, "Frozen", co, cur, res)
    finish(g, go, b)


def emission_ramp_group():
    g, gi, go, b = start("GI Emission Ramp")
    sock(g, "Emission Ramp", IN, BO, False)
    sock(g, "Emission Ramp Maps", IN, CL)
    sock(g, "Surface", IN, BU)
    sock(g, "Main Alpha", IN, F, 1.0)
    for n, t, d in ERAMP:
        sock(g, n, IN, SOCK[t], d)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    G = gi.outputs
    b.new_frame("Emission ramp: g = sat((ramp tex[ch] + offset) / softness) (source 1 = main texture: albedo rgb + alpha), "
                "colour = ramp(g, .5) x brightness, mask m = sat(brightness x mask[ch])", rows=10, color=(0.25, 0.2, 0.12))
    SU = b.unbundle(G["Surface"], [("Albedo", "RGBA")], "Surface")
    uvr = b.v("MULTIPLY_ADD", uv_set(b, G["Emission Ramp Tex UV"], 2), G["Emission Ramp Tex Scale"], G["Emission Ramp Tex Offset"])
    uvk = b.v("MULTIPLY_ADD", uv_set(b, G["Emission Ramp Mask UV"], 2), G["Emission Ramp Mask Scale"], G["Emission Ramp Mask Offset"])
    sm = b.evaluate(G["Emission Ramp Maps"], [("Ramp Tex UV", "VECTOR", uvr), ("Mask UV", "VECTOR", uvk)],
                    [("Ramp Tex", "RGBA"), ("Ramp Tex Alpha", "FLOAT"), ("Mask", "RGBA"), ("Mask Alpha", "FLOAT")], "ramp tex, mask")
    src = G["Emission Ramp Source"]
    gv = b.index_switch("FLOAT", src, [channel(b, sm["Ramp Tex"], sm["Ramp Tex Alpha"], G["Emission Ramp Tex Channel"]),
                                       channel(b, SU["Albedo"], G["Main Alpha"], G["Emission Ramp Tex Channel"])], "source")
    gv = b.sat(b.m("DIVIDE", b.m("ADD", gv, G["Emission Ramp Gradient Offset"]), b.m("MAXIMUM", G["Emission Ramp Gradient Softness"], 1e-5)))
    rc = b.evaluate(G["Emission Ramp Maps"], [("Ramp UV", "VECTOR", b.xyz(gv, 0.5, 0.0))], [("Ramp", "RGBA")], "ramp")["Ramp"]
    rc = b.v("SCALE", b.v("MULTIPLY", rc, fx_tint(b)), scale=b.m("MULTIPLY", G["Emission Ramp Brightness"], fx_bright(b)), label="ramp colour")
    mk = b.index_switch("FLOAT", src, [channel(b, sm["Mask"], sm["Mask Alpha"], G["Emission Ramp Mask Channel"]),
                                       channel(b, SU["Albedo"], G["Main Alpha"], G["Emission Ramp Mask Channel"])], "mask source")
    m = b.sat(b.m("MULTIPLY", mk, G["Emission Ramp Mask Brightness"]), )
    ci, co, cur = le_chain(b, G, "Emission Ramp", "Emission Ramp")
    new = {"Color": b.mixc(m, cur["Color"], rc, "ramp colour"),
           "Emission Alpha": b.mixf(m, cur["Emission Alpha"], G["Emission Ramp Strength"], "ramp strength")}
    le_finish(b, g, go, G, "Emission Ramp", co, cur, new)
    finish(g, go, b)


def mag_force_group():
    g, gi, go, b = start("GI Mag Force")
    sock(g, "Mag Force", IN, BO, False)
    sock(g, "Mag Force Maps", IN, CL)
    sock(g, "Normal", IN, V)
    for n, t, d in MAGF:
        sock(g, n, IN, SOCK[t], d)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    G = gi.outputs
    b.new_frame("Direction mask dm = sat((uv[set].dir + range) / fade) (Range is the runtime charge sweep); time; noise "
                "(ch * 2 - 1) x intensity at uv x ST + frac(t speed)", rows=9, color=(0.2, 0.2, 0.2))
    dm = dir_mask(b, G["Direction Mask"], G["Direction Mask UV"], G["Direction Mask Dir"], G["Direction Mask Range"],
                  G["Direction Mask Fade"])
    t = fx_time(b)
    nuv = b.v("ADD", b.v("MULTIPLY_ADD", uv_set(b, G["Mag Noise UV"], 2), G["Mag Noise Scale"], G["Mag Noise Offset"]),
              b.v("FRACTION", b.v("SCALE", G["Mag Noise Speed"], scale=t)), label="noise UV")
    kuv = b.v("ADD", b.v("MULTIPLY_ADD", uv_set(b, G["Mag Mask UV"], 2), G["Mag Mask Scale"], G["Mag Mask Offset"]),
              b.v("FRACTION", b.v("SCALE", G["Mag Mask Speed"], scale=t)), label="mask UV")
    mm = b.evaluate(G["Mag Force Maps"], [("Noise UV", "VECTOR", nuv), ("Mask UV", "VECTOR", kuv)],
                    [("Noise", "RGBA"), ("Noise Alpha", "FLOAT"), ("Mask", "RGBA"), ("Mask Alpha", "FLOAT")], "noise, mask")
    nz = b.m("MULTIPLY", b.m("MULTIPLY_ADD", channel(b, mm["Noise"], mm["Noise Alpha"], G["Mag Noise Channel"]), 2.0, -1.0),
             G["Mag Noise Intensity"])
    nz = b.switch("FLOAT", G["Mag Line Noise"], 0.0, nz, "Mag Line Noise")
    b.new_frame("Lines: ph = frac((uv.dir + noise) x frequency + t / 20 x speed), l = sat((|2 ph - 1| - width + fade) / fade), "
                "colour x ramp(l, l); mask sat((mask[ch] + offset) / softness) x dm; a = alpha x mask x sat(opacity l)",
                rows=10, color=(0.15, 0.2, 0.25))
    ldx, ldy, _ = b.sepxyz(G["Mag Line Dir"])
    ld = b.v("NORMALIZE", b.xyz(ldx, ldy, 0.0))
    ph = b.m("FRACT", b.m("MULTIPLY_ADD", b.m("ADD", b.v("DOT_PRODUCT", uv_set(b, G["Mag Line UV"], 2), ld), nz), G["Mag Line Frequency"],
                          b.m("MULTIPLY", b.m("DIVIDE", t, 20.0), G["Mag Line Speed"])), label="phase")
    ef = b.m("MAXIMUM", G["Mag Line Edge Fade"], 1e-5)
    lv = b.sat(b.m("DIVIDE", b.m("ADD", b.m("SUBTRACT", b.m("ABSOLUTE", b.m("MULTIPLY_ADD", ph, 2.0, -1.0)), G["Mag Line Width"]), ef), ef),
               )
    lr = b.evaluate(G["Mag Force Maps"], [("Line Ramp UV", "VECTOR", b.xyz(lv, lv, 0.0))], [("Line Ramp", "RGBA")], "line ramp")["Line Ramp"]
    lc = b.v("MULTIPLY", b.v("MULTIPLY", G["Mag Line Color"], lr), b.v("SCALE", fx_tint(b), scale=fx_bright(b)), label="line colour")
    mk = b.sat(b.m("DIVIDE", b.m("ADD", channel(b, mm["Mask"], mm["Mask Alpha"], G["Mag Mask Channel"]), G["Mag Mask Gradient Offset"]),
                   b.m("MAXIMUM", G["Mag Mask Softness"], 1e-5)))
    mk = b.m("MULTIPLY", b.switch("FLOAT", G["Mag Mask"], 1.0, mk, "Mag Mask"), dm, label="mask x dm")
    al = b.m("MULTIPLY", b.m("MULTIPLY", G["Mag Line Alpha"], mk), b.sat(b.m("MULTIPLY", G["Mag Line Opacity"], lv)), label="line alpha")
    b.new_frame("Rim: t = sat((range + fade - N.V) / fade), a = alpha x dm x smoothstep(t), lerp to the rim colour", rows=7,
                color=(0.25, 0.2, 0.12))
    geo = b.new("ShaderNodeNewGeometry")
    ndv = b.v("DOT_PRODUCT", b.v("NORMALIZE", G["Normal"]), geo.outputs["Incoming"], label="N.V")
    rf = b.m("MAXIMUM", G["Mag Rim Edge Fade"], 1e-5)
    rt = b.smooth01(b.m("DIVIDE", b.m("SUBTRACT", b.m("ADD", G["Mag Rim Range"], rf), ndv), rf))
    ar = b.switch("FLOAT", G["Mag Rim"], 0.0, b.m("MULTIPLY", b.m("MULTIPLY", G["Mag Rim Alpha"], dm), rt), "Mag Rim")
    rc = b.v("MULTIPLY", G["Mag Rim Color"], b.v("SCALE", fx_tint(b), scale=fx_bright(b)), label="rim colour")
    b.new_frame("Layer 2 (MagForce_Blend, Copy ID 1): same lines, mask x dm and opacity; added as line colour x ramp x alpha x M, "
                "M = gradient ramp(clamp(local direction mask, inverted), .5) x intensity, or the colour before the mag force",
                rows=12, color=(0.15, 0.2, 0.25))
    nuv2 = b.v("ADD", b.v("MULTIPLY_ADD", uv_set(b, G["Mag 2 Noise UV"], 2), G["Mag 2 Noise Scale"], G["Mag 2 Noise Offset"]),
               b.v("FRACTION", b.v("SCALE", G["Mag 2 Noise Speed"], scale=t)), label="noise 2 UV")
    kuv2 = b.v("ADD", b.v("MULTIPLY_ADD", uv_set(b, G["Mag 2 Mask UV"], 2), G["Mag 2 Mask Scale"], G["Mag 2 Mask Offset"]),
               b.v("FRACTION", b.v("SCALE", G["Mag 2 Mask Speed"], scale=t)), label="mask 2 UV")
    mm2 = b.evaluate(G["Mag Force Maps"], [("Noise 2 UV", "VECTOR", nuv2), ("Mask 2 UV", "VECTOR", kuv2)],
                     [("Noise 2", "RGBA"), ("Noise 2 Alpha", "FLOAT"), ("Mask 2", "RGBA"), ("Mask 2 Alpha", "FLOAT")], "noise 2, mask 2")
    nz2 = b.m("MULTIPLY", b.m("MULTIPLY_ADD", channel(b, mm2["Noise 2"], mm2["Noise 2 Alpha"], G["Mag 2 Noise Channel"]), 2.0, -1.0),
              G["Mag 2 Noise Intensity"])
    nz2 = b.switch("FLOAT", G["Mag 2 Line Noise"], 0.0, nz2, "Mag 2 Line Noise")
    b.new_frame("Layer 2 lines", rows=10, color=(0.15, 0.2, 0.25))
    l2x, l2y, _ = b.sepxyz(G["Mag 2 Line Dir"])
    ph2 = b.m("FRACT", b.m("MULTIPLY_ADD", b.m("ADD", b.v("DOT_PRODUCT", uv_set(b, G["Mag 2 Line UV"], 2),
                                                          b.v("NORMALIZE", b.xyz(l2x, l2y, 0.0))), nz2),
                           G["Mag 2 Line Frequency"], b.m("MULTIPLY", b.m("DIVIDE", t, 20.0), G["Mag 2 Line Speed"])), label="phase 2")
    ef2 = b.m("MAXIMUM", G["Mag 2 Line Edge Fade"], 1e-5)
    lv2 = b.sat(b.m("DIVIDE", b.m("ADD", b.m("SUBTRACT", b.m("ABSOLUTE", b.m("MULTIPLY_ADD", ph2, 2.0, -1.0)), G["Mag 2 Line Width"]), ef2),
                    ef2))
    lr2 = b.evaluate(G["Mag Force Maps"], [("Line Ramp 2 UV", "VECTOR", b.xyz(lv2, lv2, 0.0))], [("Line Ramp 2", "RGBA")],
                     "line ramp 2")["Line Ramp 2"]
    mk2 = b.sat(b.m("DIVIDE", b.m("ADD", channel(b, mm2["Mask 2"], mm2["Mask 2 Alpha"], G["Mag 2 Mask Channel"]),
                                  G["Mag 2 Mask Gradient Offset"]), b.m("MAXIMUM", G["Mag 2 Mask Softness"], 1e-5)))
    mk2 = b.m("MULTIPLY", b.switch("FLOAT", G["Mag 2 Mask"], 1.0, mk2, "Mag 2 Mask"), dm, label="mask 2 x dm")
    a2 = b.m("MULTIPLY", b.m("MULTIPLY", G["Mag 2 Line Alpha"], mk2), b.sat(b.m("MULTIPLY", G["Mag 2 Line Opacity"], lv2)),
             label="line 2 alpha")
    l2 = b.v("SCALE", b.v("MULTIPLY", b.v("MULTIPLY", G["Mag 2 Line Color"], lr2), b.v("SCALE", fx_tint(b), scale=fx_bright(b))),
             scale=a2, label="line 2")
    l2 = b.switch("VECTOR", G["Mag Force 2"], b.xyz(0.0, 0.0, 0.0), l2, "Mag Force 2")
    b.new_frame("Layer 2 gradient", rows=8, color=(0.15, 0.2, 0.25))
    lm = local_dir_mask(b, G["Local Dir Mask"], G["Local Dir Mask Dir"], G["Local Dir Mask Range"], G["Local Dir Mask Fade"])
    gv = b.switch("FLOAT", G["Mag Ramp Invert"], lm, b.m("SUBTRACT", 1.0, lm), "Mag Ramp Invert")
    glo, ghi, _ = b.sepxyz(G["Mag Ramp Clamp"])
    gv = b.m("MINIMUM", b.m("MAXIMUM", gv, glo), ghi, label="ramp clamp")
    grc = b.v("SCALE", b.evaluate(G["Mag Force Maps"], [("Gradient Ramp UV", "VECTOR", b.xyz(gv, 0.5, 0.0))], [("Gradient Ramp", "RGBA")],
                                  "gradient ramp")["Gradient Ramp"], scale=G["Mag Ramp Intensity"], label="ramp x intensity")
    b.new_frame("Blend", rows=10, color=(0.15, 0.2, 0.25))
    ci, co, cur = le_chain(b, G, "Mag Force", "Mag Force")
    al = b.switch("FLOAT", G["Mag Layer 1"], 0.0, al, "Mag Layer 1")
    ar = b.switch("FLOAT", G["Mag Layer 1"], 0.0, ar, "Mag Layer 1")
    add2 = b.v("MULTIPLY", l2, b.switch("RGBA", G["Mag Gradient Ramp"], cur["Color"], grc, "Mag Gradient Ramp"), label="layer 2 add")
    new = {}
    for n in ("Color", "Shadow Color"):
        new[n] = b.v("ADD", b.mixc(ar, b.mixc(al, cur[n], lc, "line " + n), rc, "rim " + n), add2, label="+ layer 2 " + n)
    new["Emission Alpha"] = b.mixf(ar, b.mixf(al, cur["Emission Alpha"], 1.0, "line alpha"), 1.0, "rim alpha")
    le_finish(b, g, go, G, "Mag Force", co, cur, new)
    finish(g, go, b)


def granite_group():
    g, gi, go, b = start("GI Granite")
    sock(g, "Granite", IN, BO, False)
    sock(g, "Granite Maps", IN, CL)
    sock(g, "Main Tex", IN, C, WHITE)
    sock(g, "LightMap Alpha", IN, F, 0.0)
    for k in range(2, 6):
        sock(g, "Use Material %d" % k, IN, F, 0.0)
    sock(g, "Vertex Color", IN, C, WHITE)
    sock(g, "Vertex Alpha", IN, F, 1.0)
    sock(g, "Normal", IN, V)
    for n, t, d in GRANITE:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Main Tex", OUT, C)
    G = gi.outputs

    def smp(name, uv):
        r = b.evaluate(G["Granite Maps"], [(name + " UV", "VECTOR", uv)], [(name, "RGBA"), (name + " Alpha", "FLOAT")], name.lower())
        return r[name], r[name + " Alpha"]

    def frac_t(speed, add=None):
        v = b.v("SCALE", speed, scale=t)
        return b.v("FRACTION", v if add is None else b.v("ADD", v, add))
    b.new_frame("Monster Granite inputs: time, UV0-3, screen UV, view, N.V (not clamped), camera distance", rows=9,
                color=(0.2, 0.2, 0.2))
    t = fx_time(b)
    uvs = [b.new("ShaderNodeUVMap", "UV%d" % k, uv_map="UV%d" % k).outputs["UV"] for k in range(4)]
    scr = b.new("ShaderNodeTexCoord").outputs["Window"]
    geo = b.new("ShaderNodeNewGeometry")
    vw = geo.outputs["Incoming"]
    ndv = b.v("DOT_PRODUCT", G["Normal"], vw, label="NV")
    dist = b.new("ShaderNodeCameraData").outputs["View Distance"]
    D = G["Main Tex"]
    b.new_frame("Noise n = brightness (tex[ch] + add) (turbulent: min of two samples, player distance 0), x mask[ch] x brightness "
                "+ add; off -> 1 (only scales the parallax offset)", rows=10, color=(0.15, 0.2, 0.25))
    nb = b.index_switch("VECTOR", G["Granite Noise UV"], [uvs[0], uvs[0], scr, uvs[0], uvs[1]], "noise UV mode")
    fn = frac_t(G["Granite Noise Speed"])
    uvn = b.v("ADD", b.v("MULTIPLY_ADD", nb, G["Granite Noise Scale"], G["Granite Noise Offset"]), fn)
    uvn = b.switch("VECTOR", G["Granite Noise Random"], uvn, b.v("ADD", uvn, b.v("MULTIPLY_ADD", uvs[1], G["Granite Noise Random Scale"],
                                                                                 G["Granite Noise Random Offset"])), "random UV")
    turb = b.m("COMPARE", G["Granite Noise UV"], 3.0, 0.1, label="turbulent")
    n1, n1a = smp("Noise", b.mixv(turb, uvn, b.v("SUBTRACT", b.v("SCALE", fn, scale=2.0), uvn), "turbulent UV"))
    n2, n2a = smp("Noise 2", b.v("SCALE", uvn, scale=-1.0))
    c1 = channel(b, n1, n1a, G["Granite Noise Channel"])
    nch = b.mixf(turb, c1, b.m("MINIMUM", c1, channel(b, n2, n2a, G["Granite Noise Channel"])), "turbulent min")
    nval = b.m("MULTIPLY", G["Granite Noise Brightness"], b.m("ADD", nch, G["Granite Noise Add"]), label="n")
    nm, nma = smp("Noise Mask", b.v("MULTIPLY_ADD", nb, G["Granite Noise Mask Scale"], G["Granite Noise Mask Offset"]))
    nmk = b.m("MULTIPLY_ADD", channel(b, nm, nma, G["Granite Noise Mask Channel"]), G["Granite Noise Mask Brightness"],
              G["Granite Noise Mask Add"])
    nval = b.switch("FLOAT", G["Granite Noise Mask"], nval, b.m("MULTIPLY", nval, nmk), "Granite Noise Mask")
    nval = b.switch("FLOAT", G["Granite Noise"], 1.0, nval, "Granite Noise")
    b.new_frame("Parallax detail: pv = Unity world (V.x, V.z) / N.V; R / G slices lerp(min, colour, map[ch](uvP x tiling + depth "
                "pv n + flow)) x sat(.1 (fade - distance)); x intensity fall-off (clamped for Copy)", rows=10,
                color=(0.25, 0.2, 0.12))
    vux, _, vuz = b.sepxyz(unity_axes(b, vw))
    pv = b.v("SCALE", b.xyz(vux, vuz, 0.0), scale=b.m("DIVIDE", 1.0, ndv), label="pv")
    uvp = b.v("MULTIPLY_ADD", b.index_switch("VECTOR", G["Granite Parallax UV"], uvs, "parallax UV set"), G["Granite Parallax Scale"],
              G["Granite Parallax Offset"], label="uvP")
    fl_c, fl_a = smp("Flow", b.v("ADD", uvp, frac_t(G["Granite Flow Speed"])))
    fl = b.m("MULTIPLY", b.m("MULTIPLY", channel(b, fl_c, fl_a, G["Granite Flow Channel"]), G["Granite Flow Scale"]),
             G["Granite Flow Noise"])
    det = None
    for c in ("R", "G"):
        o = b.v("ADD", frac_t(G["Granite Flow Speed %s" % c]), b.xyz(fl, fl, 0.0))
        o = b.switch("VECTOR", G["Granite Flow"], (0.0, 0.0, 0.0), o, "Granite Flow " + c)
        duv = b.v("ADD", b.v("ADD", b.v("SCALE", uvp, scale=G["Granite Detail %s Tiling" % c]),
                             b.v("SCALE", pv, scale=b.m("MULTIPLY", G["Granite Detail %s Depth" % c], nval))), o, label="detail %s UV" % c)
        dc, da = smp("Detail " + c, duv)
        fade = b.sat(b.m("MULTIPLY", b.m("SUBTRACT", G["Granite Detail %s Fade" % c], dist), 0.1))
        col = b.v("SCALE", b.mixc(channel(b, dc, da, G["Granite Detail %s Channel" % c]), G["Granite Detail %s Min" % c],
                                  G["Granite Detail %s Color" % c], "slice " + c), scale=fade)
        det = col if det is None else b.v("ADD", det, col)
    kk = b.m("MULTIPLY", G["Granite Detail Intensity"], b.m("ADD", 1.0, b.m("MULTIPLY", G["Granite Falloff Scale"], b.m("SUBTRACT", b.m(
        "MULTIPLY", ndv, b.m("POWER", 2.0, b.m("MULTIPLY", G["Granite Falloff Power"], b.m("SUBTRACT", ndv, 1.0)))), 1.0))), label="kk")
    kk = b.switch("FLOAT", G["Granite Detail Clamp"], kk, b.sat(kk), "Copy clamps")
    pd = b.v("SCALE", det, scale=kk, label="Pd")
    b.new_frame("Effect Blend EB = lerp(D, blend(D, Pd), sat(opacity x vertex colour[ch])); Fresnel; Base Texture BT = lerp(D, "
                "colour, alpha x fresnel) (scroll, random, turbulent, tint ramp)", rows=10, color=(0.2, 0.15, 0.25))
    em = b.sat(b.m("MULTIPLY", G["Granite Blend Opacity"], channel(b, G["Vertex Color"], G["Vertex Alpha"], G["Granite Blend Channel"])))
    eb = b.group("GI Blend Mode", "Granite Effect Blend", Base=D, Top=pd, Amount=em, Mode=G["Granite Blend Type"]).outputs["Color"]
    fr = b.sat(b.m("MULTIPLY", G["Granite Fresnel Scale"], b.m("POWER", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, b.m("MINIMUM", b.m("ABSOLUTE", ndv),
                                                                                                        1.0)), 1e-4), G["Granite Fresnel Power"])))
    fr = b.switch("FLOAT", G["Granite Fresnel Invert"], fr, b.m("SUBTRACT", 1.0, fr), "Granite Fresnel Invert")
    fa = b.switch("FLOAT", G["Granite Fresnel Alpha"], 1.0, fr, "Granite Fresnel Alpha")
    sc = 1.0
    lens = []
    for ax in ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)):
        vt = b.new("ShaderNodeVectorTransform", vector_type="VECTOR", convert_from="OBJECT", convert_to="WORLD")
        b.put(vt.inputs["Vector"], ax)
        lens.append(b.v("LENGTH", vt.outputs[0]))
    sc = b.switch("FLOAT", G["Granite Base Scale Tiling"], 1.0, b.m("MULTIPLY", b.m("ADD", b.m("ADD", lens[0], lens[1]), lens[2]), 0.33),
                  "object scale tiling")
    bb = b.index_switch("VECTOR", G["Granite Base UV"], [uvs[0], uvs[0], scr, (0.0, 0.0, 0.0), uvs[0], uvs[1]], "base UV mode")
    fb = frac_t(G["Granite Base Speed"], G["Granite Base UV Offset"])
    rnd = b.v("MULTIPLY", b.v("MULTIPLY_ADD", uvs[1], G["Granite Base Random Scale"], G["Granite Base Random Offset"]),
              b.xyz(G["Granite Base Random U"], G["Granite Base Random V"], 0.0))
    uvb = b.v("ADD", b.v("ADD", b.v("MULTIPLY_ADD", b.v("SCALE", bb, scale=sc), G["Granite Base Scale"], G["Granite Base Offset"]), fb), rnd,
              label="uvB")
    bturb = b.m("COMPARE", G["Granite Base UV"], 4.0, 0.1, label="turbulent")
    b1, b1a = smp("Base", b.mixv(bturb, uvb, b.v("SUBTRACT", b.v("SCALE", fb, scale=2.0), uvb), "turbulent UV"))
    b2, b2a = smp("Base 2", b.v("SCALE", uvb, scale=-1.0))
    tb = b.mixc(bturb, b1, b.v("MINIMUM", b1, b2), "turbulent min")
    tba = b.mixf(bturb, b1a, b.m("MINIMUM", b1a, b2a))
    col = channel_rgb(b, tb, tba, G["Granite Base Channel"], "base channel")
    tint = b.mixc(b.sat(b.m("MULTIPLY", G["Granite Base Tint Scaler"], b.sep(col)[0])), G["Granite Base Tint 2"], G["Granite Base Tint 1"],
                  "tint ramp")
    col = b.v("MULTIPLY", b.mixc(b.m("GREATER_THAN", G["Granite Base Channel"], 0.5), col, tint, "channel != 0: tint"), G["Granite Base Color"])
    br, bg_, bb_ = b.sep(tb)
    ba = b.index_switch("FLOAT", G["Granite Base Alpha Channel"], [tba, br, bg_, bb_], "base alpha channel")
    ba = b.m("MULTIPLY", b.m("MULTIPLY", ba, b.m("MULTIPLY", G["Granite Base Alpha"], G["Granite Base Alpha Brightness"])), fa)
    bt = b.mixc(ba, D, col, "BT")
    b.new_frame("Character Blends All: per-ID switch 0 None (texture), 1 A (Effect Blend), 2 B (Base Texture), 3-5 black; "
                "SimpleGranite: albedo = Pd", rows=8, color=(0.25, 0.2, 0.15))
    ids = material_id(b, G["LightMap Alpha"], {"Use Material %d" % k: G["Use Material %d" % k] for k in range(2, 6)})
    sel = b.index_switch("INT", b.m("SUBTRACT", ids, 1.0), [G["Granite Blend %d" % k] for k in range(1, 6)], "blend switch (ID)")
    dsel = b.index_switch("RGBA", sel, [D, eb, bt, BLACK, BLACK, BLACK], "blend letter")
    dsel = b.switch("RGBA", G["Granite Parallax Albedo"], dsel, pd, "Granite Parallax Albedo")
    link(g, b.switch("RGBA", G["Granite"], D, dsel, "Granite"), "Main Tex", go)
    finish(g, go, b)


SKIRK = [("Skirk Star Scale", "VECTOR", ST1), ("Skirk Star Offset", "VECTOR", ST0), ("Skirk Star Speed", "VECTOR", ST0),
         ("Skirk Star Channel", "INT", 2), ("Skirk Star Shape Channel", "INT", 3), ("Skirk Star Color", "RGBA", W3),
         ("Skirk Star Flick", "BOOLEAN", False), ("Skirk Star Flick Color", "RGBA", W3), ("Skirk Star Flick Range", "FLOAT", 0.2),
         ("Skirk Star Intensity", "FLOAT", 1.0), ("Skirk Star Fresnel", "BOOLEAN", False), ("Skirk Star Fresnel Scale", "FLOAT", 1.0),
         ("Skirk Star Fresnel Power", "FLOAT", 3.0), ("Skirk Star Mask Channel", "INT", 5), ("Skirk Star Mask Min", "FLOAT", 0.0),
         ("Skirk Star Mask Max", "FLOAT", 1.0), ("Skirk Star Mask Contrast", "FLOAT", 1.0), ("Skirk Star Mask Softness", "FLOAT", 1.0),
         ("Skirk Star Emission", "FLOAT", 1.0), ("Back Face UV1", "BOOLEAN", False)]
CLOAK = [("Cloak Noise Scale", "VECTOR", ST1), ("Cloak Noise Offset", "VECTOR", ST0), ("Cloak Noise Speed", "VECTOR", ST0),
         ("Cloak Noise Strength", "FLOAT", 0.0), ("Cloak Flow Scale", "VECTOR", ST1), ("Cloak Flow Offset", "VECTOR", ST0),
         ("Cloak Flow Speed", "VECTOR", ST0), ("Cloak Flow 2 Scale", "VECTOR", ST1), ("Cloak Flow 2 Offset", "VECTOR", ST0),
         ("Cloak Flow 2 Speed", "VECTOR", ST0), ("Cloak Mask Scale", "VECTOR", ST1), ("Cloak Mask Offset", "VECTOR", ST0),
         ("Cloak Flow Color", "RGBA", W3), ("Cloak Flow Brightness", "FLOAT", 1.0), ("Cloak Flow Mask Scale", "FLOAT", 1.0),
         ("Cloak Flow Mask Power", "FLOAT", 1.0), ("Cloak Bottom Color 1", "RGBA", K3), ("Cloak Bottom Color 2", "RGBA", (1.0, 0.0, 0.0)),
         ("Cloak Bottom Scale", "FLOAT", 1.0), ("Cloak Bottom Power", "FLOAT", 1.0),
         ("Cloak Flip V", "BOOLEAN", True)]
CLOAK_MAPS = (("Noise", "RGBA"), ("Flow", "RGBA"), ("Flow 2", "RGBA"), ("Mask", "RGBA"))
NEW2_FEAT = ("Skirk Star", "Back Face Outline", "Cloak Flow")
STARCLOTH = [("Star Cloth Scale", "VECTOR", ST1), ("Star Cloth Offset", "VECTOR", ST0), ("Star Cloth Speed", "VECTOR", ST0),
             ("Star Cloth Channel", "INT", 2), ("Star Cloth Color", "RGBA", W3), ("Star Cloth Flick", "BOOLEAN", False),
             ("Star Cloth Flick Color", "RGBA", W3), ("Star Cloth Flick Range", "FLOAT", 0.2), ("Block Light View", "FLOAT", 0.5),
             ("Block Light Range", "FLOAT", 0.9), ("Block Light Softness", "FLOAT", 0.3), ("Block Light Color", "RGBA", K3),
             ("Cloth Line Channel", "INT", 3), ("Cloth Line Color", "RGBA", W3), ("Cloth Line Mask Channel", "INT", 3),
             ("Cloth Line Mask Speed", "VECTOR", ST0), ("Cloth Line Contrast", "FLOAT", 1.0)]
STARCLOTH_MAPS = (("Star", "RGBA"), ("Star Alpha", "FLOAT"), ("Flicker", "RGBA"), ("Flicker Alpha", "FLOAT"), ("Shape", "RGBA"),
                  ("Block", "RGBA"), ("Block Alpha", "FLOAT"), ("Line", "RGBA"), ("Line Alpha", "FLOAT"), ("Line Mask", "RGBA"),
                  ("Line Mask Alpha", "FLOAT"))
SKIRKTRANS = [("Main Color", "RGBA", W3), ("Main Color Scaler", "FLOAT", 1.0), ("Lights Color", "RGBA", W3),
              ("Shadows Color", "RGBA", W3), ("Shadow Area", "FLOAT", 0.5), ("Specular Colors", "RGBA", W3),
              ("Specular Scales", "FLOAT", 0.0), ("Specular Ranges", "FLOAT", 0.05), ("Specular Shadow Scales", "FLOAT", 0.0),
              ("Texture Line", "BOOLEAN", False)] + TEXLINE[:3] + \
             [("Fresnel Outline", "BOOLEAN", False), ("Fresnel Outline Step", "FLOAT", 0.7), ("Outlines Color", "RGBA", W3),
              ("Outlines Tex Mix", "FLOAT", 0.0), ("Alpha", "FLOAT", 1.0), ("Blend Mode", "INT", 0), ("Cull Front", "BOOLEAN", False)]


def star_screen_uv(b, scale, offset):
    vx, vy, vz = b.sepxyz(b.new("ShaderNodeCameraData").outputs["View Vector"])
    tanv = b.attr("gi_outline_tan", label="tan(fov/2)").outputs["Factor"]
    tanv = b.mixf(b.m("GREATER_THAN", tanv, 1e-4), 0.4142, tanv, "tan or 45 deg")
    iz = b.m("DIVIDE", 1.0, b.m("MULTIPLY", b.m("MAXIMUM", b.m("ABSOLUTE", vz), 1e-4), tanv))
    ndc = b.xyz(b.m("MULTIPLY", vx, iz), b.m("MULTIPLY", vy, iz), 0.0, "NDC x aspect")
    cpos = b.new("ShaderNodeVectorTransform", "camera position", vector_type="POINT", convert_from="CAMERA", convert_to="WORLD")
    b.put(cpos.inputs["Vector"], (0.0, 0.0, 0.0))
    dist = b.v("DISTANCE", cpos.outputs["Vector"], b.new("ShaderNodeObjectInfo").outputs["Location"], label="object distance")
    pc = b.new("ShaderNodeVectorTransform", "position (camera)", vector_type="POINT", convert_from="WORLD", convert_to="CAMERA")
    b.put(pc.inputs["Vector"], b.new("ShaderNodeNewGeometry").outputs["Position"])
    px, py, _ = b.sepxyz(pc.outputs["Vector"])
    ndo = b.xyz(b.m("MULTIPLY", px, 2.414), b.m("MULTIPLY", py, 2.414), 0.0, "ortho xy x 2.414")
    ndd = b.mixv(b.attr("gi_outline_ortho", label="ortho view").outputs["Factor"], b.v("SCALE", ndc, scale=dist), ndo, "ortho view")
    return b.v("MULTIPLY_ADD", ndd, scale, offset, label="star UV")


def star_cloth_group():
    g, gi, go, b = start("GI Star Cloth")
    sock(g, "Star Cloth", IN, BO, False)
    sock(g, "Star Cloth Maps", IN, CL)
    sock(g, "Main Tex", IN, C, WHITE)
    for n, t, d in STARCLOTH:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Main Tex", OUT, C)
    G = gi.outputs
    b.new_frame("Star UV: aspect-correct NDC x object distance x ST + frac(t x speed) (as GI Skirk Star); flicker sample at "
                "uv x .95 + .05 without the scroll; line mask at UV0 + frac(t x speed)", rows=9, color=(0.15, 0.2, 0.25))
    t = fx_time(b)
    suv = star_screen_uv(b, G["Star Cloth Scale"], G["Star Cloth Offset"])
    s1 = b.v("ADD", suv, b.v("FRACTION", b.v("SCALE", G["Star Cloth Speed"], scale=t)), label="star scroll UV")
    s2 = b.v("MULTIPLY_ADD", suv, (0.95, 0.95, 0.0), (0.05, 0.05, 0.0), label="flicker UV")
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    luv = b.v("ADD", uv0, b.v("FRACTION", b.v("SCALE", G["Cloth Line Mask Speed"], scale=t)), label="line mask UV")
    mx = b.evaluate(G["Star Cloth Maps"], [("Star UV", "VECTOR", s1), ("Flicker UV", "VECTOR", s2), ("UV", "VECTOR", uv0),
                                           ("Line Mask UV", "VECTOR", luv)], list(STARCLOTH_MAPS), "star cloth maps")
    b.new_frame("Stars: st = star[ch]; flick = (st >= range) x (flicker[ch] >= range), toggle off: st >= range; stars = (colour "
                "x st + flick colour x flick) x (1 - star mask.r)", rows=9, color=(0.2, 0.15, 0.25))
    ch = G["Star Cloth Channel"]
    st = channel(b, mx["Star"], mx["Star Alpha"], ch)
    rng = b.m("SUBTRACT", G["Star Cloth Flick Range"], 1e-6)
    fl = b.m("GREATER_THAN", st, rng, label="st >= range")
    fl = b.switch("FLOAT", G["Star Cloth Flick"], fl, b.m("MULTIPLY", fl, b.m("GREATER_THAN", channel(b, mx["Flicker"], mx["Flicker Alpha"], ch),
                                                                              rng)), "Star Cloth Flick")
    shape = b.m("SUBTRACT", 1.0, b.sep(mx["Shape"], "star mask")[0], label="1 - star mask.r")
    stars = b.v("SCALE", b.v("ADD", b.v("SCALE", G["Star Cloth Color"], scale=st), b.v("SCALE", G["Star Cloth Flick Color"], scale=fl)),
                scale=shape, label="stars")
    b.new_frame("Block highlight: p = (V.z + L.z) x view weight (Unity world z = -Blender y; L = sun) + (0, .2, .5, .8); w = sat((1 - "
                "|frac(p) x 2 - 1| - range + soft) / soft); block = sat(mask.rgba . w) x colour", rows=10, color=(0.25, 0.2, 0.12))
    geo = b.new("ShaderNodeNewGeometry")
    sun = b.v("NORMALIZE", b.group("GI Sun Dir", "Light direction").outputs["Dir"])
    vy = b.sepxyz(geo.outputs["Incoming"])[1]
    ly = b.sepxyz(sun)[1]
    ph = b.m("MULTIPLY", b.m("ADD", vy, ly), b.m("MULTIPLY", G["Block Light View"], -1.0), label="(V.z + L.z) x weight")
    soft = b.m("MAXIMUM", G["Block Light Softness"], 1e-5)
    br, bgr, bb = b.sep(mx["Block"], "block mask")
    blk = None
    for o, w in ((0.0, br), (0.2, bgr), (0.5, bb), (0.8, mx["Block Alpha"])):
        tri = b.m("SUBTRACT", 1.0, b.m("ABSOLUTE", b.m("MULTIPLY_ADD", b.m("FRACT", b.m("ADD", ph, o)), 2.0, -1.0)), label="band %.1f" % o)
        k = b.m("MULTIPLY", w, b.sat(b.m("DIVIDE", b.m("ADD", b.m("SUBTRACT", tri, G["Block Light Range"]), G["Block Light Softness"]), soft)))
        blk = k if blk is None else b.m("ADD", blk, k)
    block = b.v("SCALE", G["Block Light Color"], scale=b.sat(blk), label="block highlight")
    b.new_frame("Bright lines: line[ch] x pow(max(line mask[ch], 1e-4), contrast) x colour; all three added to the main texture "
                "(game: before x _Color), live brightness / tint", rows=8, color=(0.2, 0.22, 0.12))
    ln = channel(b, mx["Line"], mx["Line Alpha"], G["Cloth Line Channel"])
    lm = b.m("POWER", b.m("MAXIMUM", channel(b, mx["Line Mask"], mx["Line Mask Alpha"], G["Cloth Line Mask Channel"]), 1e-4),
             G["Cloth Line Contrast"], label="line mask ^ contrast")
    line = b.v("SCALE", G["Cloth Line Color"], scale=b.m("MULTIPLY", ln, lm), label="bright lines")
    add = b.v("ADD", b.v("ADD", stars, block), line, label="added colour")
    add = b.v("MULTIPLY", b.v("SCALE", add, scale=fx_bright(b)), fx_tint(b), label="live tint")
    out = b.v("ADD", G["Main Tex"], add, label="main tex + effects")
    link(g, b.switch("RGBA", G["Star Cloth"], G["Main Tex"], out, "Star Cloth"), "Main Tex", go)
    finish(g, go, b)


def skirk_trans_group():
    g, gi, go, b = start("GI Skirk Trans")
    sock(g, "Main Tex", IN, C, WHITE)
    sock(g, "Main Tex Alpha", IN, F, 1.0)
    sock(g, "Outline Mask", IN, C, BLACK)
    for n, t, d in SKIRKTRANS:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("Character_Base_SkirkTrans (forward, unlit): lit = N.L >= shadow area (L = sun, N faces the viewer); spec = "
                "(sat(N.H) >= 1 - range) x scale x colour, x shadow scale in shadow; alpha = sat(spec.r + tex.a)", rows=10,
                color=(0.15, 0.2, 0.25))
    geo = b.new("ShaderNodeNewGeometry")
    n = geo.outputs["Normal"]
    sun = b.v("NORMALIZE", b.group("GI Sun Dir", "Light direction").outputs["Dir"])
    lit = b.m("GREATER_THAN", b.v("DOT_PRODUCT", n, sun), b.m("SUBTRACT", G["Shadow Area"], 1e-6), label="N.L >= shadow area")
    hv = b.v("NORMALIZE", b.v("ADD", geo.outputs["Incoming"], sun), label="H")
    sp = b.m("GREATER_THAN", b.sat(b.v("DOT_PRODUCT", n, hv)), b.m("SUBTRACT", b.m("SUBTRACT", 1.0, G["Specular Ranges"]), 1e-6),
             label="N.H >= 1 - range")
    spec = b.v("SCALE", G["Specular Colors"], scale=b.m("MULTIPLY", sp, G["Specular Scales"]), label="spec")
    spec = b.mixc(lit, b.v("SCALE", spec, scale=G["Specular Shadow Scales"]), spec, "spec in shadow")
    base = b.v("MULTIPLY", G["Main Color"], G["Main Tex"], label="main colour x tex")
    col = b.mixc(lit, b.v("MULTIPLY", base, G["Shadows Color"]),
                 b.v("MULTIPLY", b.v("SCALE", base, scale=G["Main Color Scaler"]), G["Lights Color"]), "lit / shadow colour")
    col = b.v("ADD", col, spec, label="+ spec")
    a = b.sat(b.m("ADD", b.sep(spec, "spec")[0], G["Main Tex Alpha"]))
    b.new_frame("Lines: texture line = outline mask R by view depth (as GI Texture Line); fresnel line = (1 - sat(n.xz . v.xz, view "
                "space))^5 >= step x outline mask G, front faces; t = sat(sum); colour -> lerp(outline colour, x tex, mix)",
                rows=10, color=(0.25, 0.2, 0.12))
    d = b.new("ShaderNodeCameraData").outputs["View Z Depth"]
    dx, dy, dz = b.sepxyz(G["Texture Line Distance"])
    th = b.m("MINIMUM", b.m("MINIMUM", 0.99, dy), b.m("MULTIPLY_ADD", dx, d, G["Texture Line Thickness"]), label="thickness")
    sm = b.m("MULTIPLY", G["Texture Line Smoothness"], b.m("GREATER_THAN", d, b.m("SUBTRACT", dz, 1e-6)), label="softness")
    mr, mg, _ = b.sep(G["Outline Mask"], "outline mask")
    tl = b.sat(b.m("DIVIDE", b.m("ADD", b.m("SUBTRACT", mr, b.m("SUBTRACT", 1.0, th)), sm), b.m("MAXIMUM", b.m("MULTIPLY", sm, 2.0), 1e-5)))
    tl = b.switch("FLOAT", G["Texture Line"], 0.0, tl, "Texture Line")
    nvt = b.new("ShaderNodeVectorTransform", "normal (camera)", vector_type="NORMAL", convert_from="WORLD", convert_to="CAMERA")
    b.put(nvt.inputs["Vector"], n)
    vvt = b.new("ShaderNodeVectorTransform", "view (camera)", vector_type="VECTOR", convert_from="WORLD", convert_to="CAMERA")
    b.put(vvt.inputs["Vector"], geo.outputs["Incoming"])
    nx, _, nz = b.sepxyz(b.v("NORMALIZE", nvt.outputs["Vector"]))
    vx, _, vz = b.sepxyz(b.v("NORMALIZE", vvt.outputs["Vector"]))
    fd = b.m("SUBTRACT", 1.0, b.sat(b.m("ADD", b.m("MULTIPLY", nx, vx), b.m("MULTIPLY", nz, vz))), label="1 - n.v (xz)")
    fr = b.m("GREATER_THAN", b.m("POWER", b.m("MAXIMUM", fd, 0.0), 5.0), b.m("SUBTRACT", G["Fresnel Outline Step"], 1e-6))
    fr = b.m("MULTIPLY", b.m("MULTIPLY", fr, mg), b.m("SUBTRACT", 1.0, geo.outputs["Backfacing"]), label="fresnel line")
    fr = b.switch("FLOAT", G["Fresnel Outline"], 0.0, fr, "Fresnel Outline")
    tt = b.sat(b.m("ADD", fr, tl))
    oc = b.mixc(G["Outlines Tex Mix"], G["Outlines Color"], b.v("MULTIPLY", G["Outlines Color"], G["Main Tex"]), "outline colour")
    rgb = b.mixc(tt, col, oc, "lines")
    rgb = b.v("MULTIPLY", b.v("SCALE", rgb, scale=fx_bright(b)), fx_tint(b), label="live tint")
    alpha = b.m("MULTIPLY", b.m("MINIMUM", b.m("ADD", tt, a), 1.0), G["Alpha"], label="alpha")
    b.new_frame("Output: game blend (GI Particle Blend); no cast shadow (the game draws no shadow for it)", rows=4,
                color=(0.2, 0.15, 0.25))
    pb = b.group("GI Particle Blend", Color=rgb, Alpha=alpha, Blend__Mode=G["Blend Mode"], Cull__Front=G["Cull Front"])
    lp = b.new("ShaderNodeLightPath")
    mix = b.new("ShaderNodeMixShader", "no shadow")
    b.link(lp.outputs["Is Shadow Ray"], mix.inputs[0])
    b.link(pb.outputs["Shader"], mix.inputs[1])
    b.link(b.new("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[2])
    link(g, mix.outputs[0], "Shader", go)
    finish(g, go, b)


def spec_socks(g, spec):
    for n, t, d, k in spec:
        sock(g, n, IN, SOCK[t], d)


def fade01(b, x, lo, hi, inv, label):
    f = b.sat(b.m("DIVIDE", b.m("SUBTRACT", x, lo), b.m("MAXIMUM", b.m("SUBTRACT", hi, lo), 1e-5)))
    return b.switch("FLOAT", inv, f, b.m("SUBTRACT", 1.0, f), label)


def sat_vec(b, v, label=None):
    return b.v("MINIMUM", b.v("MAXIMUM", v, (0.0, 0.0, 0.0)), (1.0, 1.0, 1.0), label=label)


def cell_random(b, cell, shift, label):
    n = b.new("ShaderNodeTexWhiteNoise", label, noise_dimensions="3D")
    b.put(n.inputs["Vector"], b.v("ADD", cell, shift) if shift else cell)
    return n.outputs["Color"], n.outputs["Value"]


def flat_random(b, cell, shift, label):
    x, y, _ = b.sepxyz(cell_random(b, cell, shift, label)[0])
    return b.xyz(x, y, 0.0)


def glass_group():
    g, gi, go, b = start("GI Glass")
    sock(g, "Glass Maps", IN, CL)
    spec_socks(g, GLASS_SPEC)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("Texture UVs", rows=8, color=(0.2, 0.22, 0.12))
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    uv1 = b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"]
    geo = b.new("ShaderNodeNewGeometry")
    vx, vy, _ = b.sepxyz(unity_axes(b, geo.outputs["Incoming"]))
    puv = b.v("MULTIPLY_ADD", uv1, G["Pattern Scale"], G["Pattern Offset"])
    pt = b.m("MULTIPLY", fx_time(b), G["Pattern Speed"])
    puv = b.v("ADD", puv, b.xyz(pt, pt, 0.0), label="pattern UV")
    dx, dy, _ = b.sepxyz(b.v("MULTIPLY_ADD", uv1, G["Dissolve Scale"], G["Dissolve Offset"]))
    dy = b.switch("FLOAT", G["Dissolve Flip"], dy, b.m("SUBTRACT", 1.0, dy), "Dissolve Flip")
    duv = b.xyz(dx, b.m("SUBTRACT", b.m("MULTIPLY_ADD", G["Dissolve Value"], 2.1, dy), 1.0), 0.0, "dissolve UV")
    suv = b.v("MULTIPLY_ADD", b.v("SCALE", uv1, scale=G["Specular Tiling"]), G["Specular Scale"], G["Specular Offset"])
    suv = b.v("ADD", suv, b.v("SCALE", b.xyz(vx, vy, 0.0), scale=b.m("SUBTRACT", G["Specular View Offset"], 1.0)), label="specular UV")
    tex = b.evaluate(G["Glass Maps"], [("Main UV", "VECTOR", b.v("MULTIPLY_ADD", uv0, G["Main Scale"], G["Main Offset"])),
                                       ("Pattern UV", "VECTOR", puv), ("Dissolve UV", "VECTOR", duv), ("Specular UV", "VECTOR", suv),
                                       ("Detail UV", "VECTOR", b.v("ADD", suv, b.xyz(G["Detail Offset"], 0.0, 0.0)))],
                     list(GLASS_MAPS), "Glass Maps")
    b.new_frame("Base and pattern", rows=8, color=(0.15, 0.2, 0.25))
    keep, glow, _ = b.sep(tex["Dissolve"], "dissolve")
    wave = b.m("ADD", b.m("SINE", b.m("MULTIPLY", b.m("SUBTRACT", G["Dissolve Value"], 0.25), 6.28)), 1.0)
    pat = b.m("MULTIPLY", b.m("MULTIPLY", b.sep(tex["Pattern"], "pattern")[0], wave), 0.5)
    pat = b.v("SCALE", G["Pattern Color"], scale=b.m("MULTIPLY_ADD", glow, 3.0, pat), label="pattern")
    col = b.v("SCALE", b.v("MULTIPLY", tex["Main"], G["Main Color"]), scale=G["Main Color Scaler"])
    col = b.v("ADD", col, pat, label="base + pattern")
    alpha = b.m("MULTIPLY", b.m("MULTIPLY", tex["Main Alpha"], keep), G["Main Color Alpha"], label="alpha")
    b.new_frame("Glass specular", rows=8, color=(0.2, 0.15, 0.25))
    v1 = b.sepxyz(uv1)[1]
    s1 = b.m("MULTIPLY", b.sep(tex["Specular"], "specular")[0],
             b.sat(b.m("DIVIDE", b.m("SUBTRACT", v1, G["Specular Length"]), b.m("MAXIMUM", G["Specular Range"], 1e-5))))
    s2 = b.m("MULTIPLY", b.sep(tex["Detail"], "detail")[1],
             b.sat(b.m("DIVIDE", b.m("SUBTRACT", v1, G["Detail Length"]), b.m("MAXIMUM", G["Detail Range"], 1e-5))))
    spec = b.v("ADD", b.v("SCALE", G["Specular Color"], scale=s1), b.v("SCALE", G["Detail Color"], scale=s2))
    ndv = b.m("SUBTRACT", 1.0, b.sat(b.v("DOT_PRODUCT", geo.outputs["Normal"], geo.outputs["Incoming"])), label="1 - N.V")
    th = b.m("MULTIPLY", b.m("POWER", ndv, G["Thickness"]), G["Thickness Scale"])
    spec = b.v("ADD", spec, sat_vec(b, b.v("SCALE", G["Thickness Color"], scale=th), "thickness"), label="glass light")
    col = b.v("ADD", col, b.switch("VECTOR", G["Glass Specular"], (0.0, 0.0, 0.0), spec, "Glass Specular"))
    b.new_frame("Output", rows=6, color=(0.2, 0.15, 0.25))
    col = b.v("MULTIPLY", b.v("SCALE", col, scale=fx_bright(b)), fx_tint(b), label="live tint")
    pb = b.group("GI Particle Blend", Color=col, Alpha=b.sat(alpha), Blend__Mode=G["Blend Mode"], Cull__Front=G["Cull Front"])
    link(g, pb.outputs["Shader"], "Shader", go)
    finish(g, go, b)


def wing_dots_group():
    g, gi, go, b = start("GI Wing Dots")
    sock(g, "UV", IN, V)
    sock(g, "Time", IN, F, 0.0)
    spec_socks(g, WINGDOT_SPEC)
    sock(g, "Dots", OUT, F)
    G = gi.outputs
    b.new_frame("Dot size", rows=8, color=(0.15, 0.2, 0.25))
    f = fade01(b, b.sepxyz(G["UV"])[1], G["Size Start"], G["Size End"], G["Size Invert"], "Size Invert")
    f = b.switch("FLOAT", G["Size Curve"], f, b.m("POWER", f, b.m("MAXIMUM", G["Size Exponent"], 0.1)), "Size Curve")
    size = b.m("MULTIPLY", G["Size"], b.mixf(f, G["Size Max"], G["Size Min"]), label="size")
    cam = b.new("ShaderNodeVectorTransform", "camera position", vector_type="POINT", convert_from="CAMERA", convert_to="WORLD")
    b.put(cam.inputs["Vector"], (0.0, 0.0, 0.0))
    dist = b.v("DISTANCE", cam.outputs["Vector"], b.new("ShaderNodeNewGeometry").outputs["Position"], label="camera distance")
    near = b.m("MULTIPLY", b.m("MINIMUM", b.m("MULTIPLY", dist, 0.1), 1.0), G["Distance Scale"])
    size = b.m("MULTIPLY", size, b.m("SUBTRACT", 1.0, near))
    far = b.m("MULTIPLY", b.m("GREATER_THAN", G["Max Distance"], 0.001), b.m("GREATER_THAN", dist, G["Max Distance"]))
    size = b.m("MULTIPLY", size, b.m("SUBTRACT", 1.0, far), label="size by distance")
    b.new_frame("Cells", rows=6, color=(0.2, 0.22, 0.12))
    p = b.v("MULTIPLY", b.v("ADD", G["UV"], b.v("SCALE", G["Pan"], scale=G["Time"])), b.v("MAXIMUM", G["Density"], (1e-4, 1e-4, 0.0)))
    p = b.v("ADD", p, (1e-4, 1e-4, 0.0), label="p")
    base = b.v("FLOOR", p, label="cell")
    b.new_frame("Nearest of 9 cells", rows=8, color=(0.25, 0.2, 0.12))
    ri, ro = b.repeat([("Best", "FLOAT", 1e9), ("Delta", "VECTOR", (0.0, 0.0, 0.0)), ("Cell", "VECTOR", base)], 9, "Cells")
    i = ri.outputs["Iteration"]
    ox = b.m("SUBTRACT", b.m("FLOORED_MODULO", i, 3.0), 1.0)
    oy = b.m("SUBTRACT", b.m("FLOOR", b.m("DIVIDE", b.m("ADD", i, 0.5), 3.0)), 1.0)
    cell = b.v("ADD", base, b.xyz(ox, oy, 0.0), label="neighbour")
    way = b.v("NORMALIZE", b.v("SUBTRACT", flat_random(b, cell, (19.7, 97.3, 5.0), "float way"), (0.5, 0.5, 0.0)))
    sway = b.m("SINE", b.m("MULTIPLY_ADD", G["Time"], G["Float Speed"], b.v("DOT_PRODUCT", cell, (1.37, 2.17, 0.0))))
    sway = b.m("MULTIPLY", b.m("MULTIPLY_ADD", sway, 0.5, 0.5), b.m("MINIMUM", b.m("MAXIMUM", G["Float Amount"], 0.0), 0.49), label="sway")
    pt = b.v("ADD", b.v("ADD", cell, flat_random(b, cell, None, "dot place")), b.v("SCALE", way, scale=sway))
    d = b.v("SUBTRACT", pt, p, label="to the dot")
    q = b.v("DOT_PRODUCT", d, d)
    hit = b.m("LESS_THAN", q, ri.outputs["Best"], label="nearer")
    b.put(ro.inputs["Best"], b.mixf(hit, ri.outputs["Best"], q))
    b.put(ro.inputs["Delta"], b.mixv(hit, ri.outputs["Delta"], d))
    b.put(ro.inputs["Cell"], b.mixv(hit, ri.outputs["Cell"], cell))
    b.new_frame("Dot shape", rows=8, color=(0.2, 0.15, 0.25))
    cell = b.switch("VECTOR", G["Voronoi"], base, ro.outputs["Cell"], "Voronoi")
    d = b.switch("VECTOR", G["Voronoi"], b.v("SUBTRACT", b.v("FRACTION", p), (0.5, 0.5, 0.0)), ro.outputs["Delta"], "Voronoi")
    jit = b.v("SUBTRACT", flat_random(b, cell, (37.23, 37.23, 9.0), "jitter"), (0.5, 0.5, 0.0))
    d = b.v("SUBTRACT", d, b.v("SCALE", jit, scale=b.m("MULTIPLY", b.sat(G["Jitter"]), 2.0)))
    ph = b.m("MULTIPLY", cell_random(b, cell, (0.0, 0.0, 3.0), "pulse phase")[1], 6.2831853)
    pulse = b.m("MULTIPLY_ADD", b.m("SINE", b.m("MULTIPLY_ADD", G["Time"], G["Pulse Speed"], ph)), 0.5, 0.5)
    pulse = b.m("MULTIPLY_ADD", pulse, G["Pulse Amount"], 1.0)
    size = b.m("MULTIPLY", size, b.switch("FLOAT", G["Voronoi"], 1.0, pulse, "Voronoi"))
    link(g, b.m("GREATER_THAN", size, b.v("LENGTH", d), label="inside the dot"), "Dots", go)
    finish(g, go, b)


def wing_lines_group():
    g, gi, go, b = start("GI Wing Lines")
    sock(g, "UV", IN, V)
    sock(g, "Time", IN, F, 0.0)
    spec_socks(g, WINGLINE_SPEC)
    sock(g, "Lines", OUT, F)
    G = gi.outputs
    b.new_frame("Curved line UV", rows=8, color=(0.15, 0.2, 0.25))
    u, v, _ = b.sepxyz(b.v("ADD", G["UV"], b.v("SCALE", G["Pan"], scale=G["Time"])))
    nx, ny, _ = b.sepxyz(G["Density"])
    cu = b.m("SUBTRACT", v, G["Curve Center"])
    cv = b.m("SUBTRACT", u, 0.5)
    axes = ((b.m("MULTIPLY_ADD", b.m("MULTIPLY", cu, cu), G["Curve X"], u), nx, "Thickness X"),
            (b.m("MULTIPLY_ADD", b.m("MULTIPLY", cv, cv), G["Curve Y"], v), ny, "Thickness Y"))
    b.new_frame("Lines", rows=8, color=(0.2, 0.22, 0.12))
    out = []
    for x, n, tn in axes:
        w = b.mixf(b.m("GREATER_THAN", G[tn], 0.0), G["Thickness"], G[tn], tn)
        d = b.m("ABSOLUTE", b.m("SUBTRACT", b.m("FRACT", b.m("MULTIPLY", x, b.m("MAXIMUM", n, 0.0))), 0.5))
        out.append(b.m("MULTIPLY", b.m("GREATER_THAN", w, d), b.m("GREATER_THAN", n, 1e-4)))
    fade = fade01(b, b.sepxyz(G["UV"])[1], G["Fade Start"], G["Fade End"], G["Fade Invert"], "Fade Invert")
    link(g, b.m("MULTIPLY", b.m("MAXIMUM", out[0], out[1]), fade, label="lines"), "Lines", go)
    finish(g, go, b)


def wing_reflection_group():
    g, gi, go, b = start("GI Wing Reflection")
    sock(g, "Color", IN, C, WHITE)
    sock(g, "Mask", IN, F, 0.0)
    spec_socks(g, WINGREF_SPEC)
    sock(g, "Color", OUT, C)
    G = gi.outputs
    b.new_frame("Cell noise", rows=8, color=(0.2, 0.22, 0.12))
    k = b.switch("FLOAT", G["Cell Mask"], 1.0, G["Mask"], "Cell Mask")
    pos = b.v("SCALE", b.v("ADD", unity_object(b), G["Cell Offset"]), scale=G["Cell Scale"])
    pos = b.switch("VECTOR", G["Cell 3D"], b.v("MULTIPLY", pos, (1.0, 1.0, 0.0)), pos, "Cell 3D")
    rnd = cell_random(b, b.v("FLOOR", pos), None, "cell noise")[0]
    noise = b.v("MULTIPLY_ADD", rnd, (2.0, 2.0, 2.0), (-1.0, -1.0, -1.0), label="noise -1..1")
    col = b.mixc(k, G["Color"], b.switch("VECTOR", G["Cell Remap"], noise, rnd, "Cell Remap"))
    col = b.switch("RGBA", G["Cell Noise"], G["Color"], col, "Cell Noise")
    b.new_frame("View ray", rows=8, color=(0.15, 0.2, 0.25))
    geo = b.new("ShaderNodeNewGeometry")
    cz = b.new("ShaderNodeVectorTransform", "camera back axis", vector_type="VECTOR", convert_from="CAMERA", convert_to="WORLD")
    b.put(cz.inputs["Vector"], (0.0, 0.0, -1.0))
    cz = b.v("NORMALIZE", unity_axes(b, cz.outputs["Vector"]))
    ray = b.v("SCALE", unity_axes(b, geo.outputs["Incoming"]), scale=-1.0)
    ray = b.v("NORMALIZE", b.mixv(G["Camera Blend"], ray, cz), label="ray")
    n = b.v("NORMALIZE", unity_axes(b, geo.outputs["Normal"]))
    b.new_frame("Reflection colour", rows=8, color=(0.2, 0.15, 0.25))
    rx, ry, rz = b.sepxyz(b.v("REFLECT", ray, n))
    r = b.switch("VECTOR", G["Reflection Swap"], b.v("REFLECT", b.v("SCALE", ray, scale=-1.0), n), b.xyz(rz, rx, ry), "Reflection Swap")
    rs = sat_vec(b, r)
    look = b.index_switch("VECTOR", b.m("MINIMUM", b.m("MAXIMUM", G["Reflection Look"], 0.0), 3.0),
                          [b.v("MULTIPLY_ADD", r, (0.5, 0.5, 0.5), (0.5, 0.5, 0.5)), rs, b.powc(rs, 0.75),
                           b.v("ABSOLUTE", r)], "Reflection Look")
    col = b.switch("RGBA", G["Reflection"], col, b.mixc(k, col, look), "Reflection")
    b.new_frame("Glint", rows=8, color=(0.25, 0.2, 0.12))
    gn = b.switch("VECTOR", G["Glint Noise Normal"], n, b.v("NORMALIZE", noise), "Glint Noise Normal")
    s = b.m("SUBTRACT", 1.0, b.m("ABSOLUTE", b.v("DOT_PRODUCT", b.v("REFLECT", ray, gn), cz)))
    s = b.m("POWER", b.m("MAXIMUM", s, 0.0), b.m("MAXIMUM", G["Glint Exponent"], 1e-4), label="glint")
    gl = b.v("SCALE", G["Glint Tint"], scale=b.m("MULTIPLY", s, G["Glint Intensity"]))
    link(g, b.switch("RGBA", G["Glint"], col, b.mixc(k, col, gl), "Glint"), "Color", go)
    finish(g, go, b)


def wing_detail_group():
    g, gi, go, b = start("GI Wing Detail")
    sock(g, "Color", IN, C, WHITE)
    sock(g, "Tint", IN, V)
    sock(g, "Mode", IN, I, 0)
    sock(g, "Color", OUT, C)
    G = gi.outputs
    b.new_frame("Detail blend modes", rows=8, color=(0.2, 0.15, 0.25))
    c, t = G["Color"], G["Tint"]
    one3 = (1.0, 1.0, 1.0)
    burn = b.v("SUBTRACT", one3, sat_vec(b, b.v("DIVIDE", b.v("SUBTRACT", one3, c), b.v("MAXIMUM", t, (0.001, 0.001, 0.001)))), label="burn")
    linear = sat_vec(b, b.v("SUBTRACT", b.v("ADD", c, t), one3), "linear burn")
    sub = sat_vec(b, b.v("SUBTRACT", c, t), "subtract")
    lo = b.v("SCALE", b.v("MULTIPLY", c, t), scale=2.0)
    hi = b.v("SUBTRACT", one3, b.v("SCALE", b.v("MULTIPLY", b.v("SUBTRACT", one3, c), b.v("SUBTRACT", one3, t)), scale=2.0))
    both = []
    for x, name in ((c, "overlay"), (t, "hard light")):
        s = b.v("CEIL", sat_vec(b, b.v("SUBTRACT", x, (0.5, 0.5, 0.5))))
        both.append(b.v("MULTIPLY_ADD", b.v("SUBTRACT", hi, lo), s, lo, label=name))
    m = b.m("MINIMUM", b.m("MAXIMUM", G["Mode"], 0.0), 6.0)
    link(g, b.index_switch("VECTOR", m, [b.v("MULTIPLY", c, t), b.v("MINIMUM", c, t), burn, linear, sub] + both, "Detail Blend"), "Color", go)
    finish(g, go, b)


def wing_group():
    g, gi, go, b = start("GI Wing")
    sock(g, "Wing Maps", IN, CL)
    spec_socks(g, WING_SPEC)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("Textures", rows=8, color=(0.2, 0.22, 0.12))
    uv = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    uv1 = b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"]
    uv2 = b.new("ShaderNodeUVMap", "UV2", uv_map="UV2").outputs["UV"]
    muv = b.v("MULTIPLY_ADD", uv, G["Main Scale"], G["Main Offset"], label="main UV")
    tex = b.evaluate(G["Wing Maps"], [("Main UV", "VECTOR", muv), ("Mesh UV", "VECTOR", uv)], list(WING_MAPS), "Wing Maps")
    mr, mg, mb = b.sep(tex["Main"], "masks")
    inv = b.sat(b.m("SUBTRACT", 1.0, mr))
    t = fx_time(b)
    b.new_frame("Gradient colour", rows=8, color=(0.15, 0.2, 0.25))
    f = b.m("DIVIDE", b.m("SUBTRACT", b.sat(b.m("MULTIPLY", G["Gradient Scale"], mg)), G["Gradient Min"]),
            b.m("MAXIMUM", b.m("SUBTRACT", G["Gradient Max"], G["Gradient Min"]), 1e-5))
    col = b.v("SCALE", b.mixc(b.smooth01(f), G["Gradient Color A"], G["Gradient Color B"]), scale=mr)
    col = b.v("MULTIPLY", col, G["Base Color"], label="base")
    b.new_frame("Detail tint", rows=8, color=(0.25, 0.2, 0.12))
    dm = fade01(b, mb, G["Detail Min"], G["Detail Max"], G["Detail Invert"], "Detail Invert")
    dm = b.switch("FLOAT", G["Detail Tint"], 0.0, dm, "Detail Tint")
    tint = b.group("GI Wing Detail", Color=col, Tint=b.v("SCALE", G["Detail Color"], scale=G["Detail Intensity"]), Mode=G["Detail Blend"])
    col = b.mixc(dm, col, tint.outputs["Color"], "detail")
    b.new_frame("Cell noise and reflection", rows=4, color=(0.2, 0.15, 0.25))
    ref = b.group("GI Wing Reflection", Color=col, Mask=inv, **{n.replace(" ", "__"): G[n] for n, ty, d, k in WINGREF_SPEC})
    col = ref.outputs["Color"]
    b.new_frame("Dots and lines", rows=6, color=(0.2, 0.22, 0.12))
    out_side = b.sat(b.m("SUBTRACT", 1.0, b.sep(tex["Mesh Mask"], "mesh mask")[0]))
    adds = []
    for pre in ("Dots", "Dots 2"):
        duv = b.switch("VECTOR", G[pre + " UV2"], uv1, uv2, pre + " UV2")
        n = b.group("GI Wing Dots", pre, UV=duv, Time=t, **{n.replace(" ", "__"): G[pre + " " + n] for n, ty, d, k in WINGDOT_SPEC})
        x = b.m("MULTIPLY", n.outputs["Dots"], out_side)
        if pre == "Dots":
            x = b.m("MULTIPLY", x, fade01(b, b.sepxyz(duv)[1], G["Dots Fade Start"], G["Dots Fade End"], G["Dots Fade Invert"], "Dots Fade Invert"))
        adds.append((pre + " On", b.v("SCALE", G[pre + " Color"], scale=b.m("MULTIPLY", x, G[pre + " Intensity"]))))
    luv = b.switch("VECTOR", G["Lines UV2"], uv1, uv2, "Lines UV2")
    n = b.group("GI Wing Lines", UV=luv, Time=t, **{n.replace(" ", "__"): G["Lines " + n] for n, ty, d, k in WINGLINE_SPEC})
    adds.append(("Lines On", b.v("SCALE", G["Lines Color"], scale=b.m("MULTIPLY", n.outputs["Lines"], G["Lines Intensity"]))))
    b.new_frame("Soft edge", rows=8, color=(0.15, 0.2, 0.25))
    u, v, _ = b.sepxyz(uv)
    iu, iv = b.m("SUBTRACT", 1.0, u), b.m("SUBTRACT", 1.0, v)
    eu, ev = b.m("MINIMUM", u, iu), b.m("MINIMUM", v, iv)
    e = b.index_switch("FLOAT", b.m("MINIMUM", b.m("MAXIMUM", G["Edge Sides"], 0.0), 6.0),
                       [b.m("MINIMUM", eu, ev), u, iu, v, iv, eu, ev], "Edge Sides")
    fe = b.m("MAXIMUM", G["Edge Feather"], 1e-5)
    e = b.m("DIVIDE", b.m("ADD", b.m("SUBTRACT", e, b.m("MAXIMUM", G["Edge Width"], 1e-5)), fe), fe)
    edge = b.m("MULTIPLY", b.m("SUBTRACT", 1.0, b.smooth01(e)),
               fade01(b, b.sepxyz(muv)[1], G["Edge Fade Start"], G["Edge Fade End"], G["Edge Fade Invert"], "Edge Fade Invert"))
    edge = b.switch("FLOAT", G["Edge On"], 0.0, b.sat(b.m("MULTIPLY", edge, mr)), "Edge On")
    adds.append((None, b.v("SCALE", G["Edge Color"], scale=b.m("MULTIPLY", b.m("MULTIPLY", edge, G["Edge Color Alpha"]), G["Edge Intensity"]))))
    b.new_frame("Shining", rows=6, color=(0.25, 0.2, 0.12))
    sf = b.m("DIVIDE", b.m("SUBTRACT", b.sat(tex["Main Alpha"]), G["Shining Min"]),
             b.m("MAXIMUM", b.m("SUBTRACT", G["Shining Max"], G["Shining Min"]), 1e-5))
    adds.append(("Shining On", b.v("SCALE", b.mixc(b.smooth01(sf), G["Shining Color A"], G["Shining Color B"]),
                                   scale=b.m("MULTIPLY", inv, G["Shining Intensity"]))))
    b.new_frame("Emission", rows=6, color=(0.25, 0.15, 0.15))
    em = b.mixc(b.sat(b.m("MULTIPLY_ADD", mg, 0.5, 0.5)), G["Gradient Color A"], G["Gradient Color B"])
    em = b.v("SCALE", b.v("MULTIPLY", em, G["Emission Color"]), scale=b.m("MULTIPLY", mr, G["Emission Intensity"]))
    keep = None
    for x, name in ((mr, "Gradient Suppression"), (dm, "Detail Suppression"), (edge, "Edge Suppression")):
        s = b.m("SUBTRACT", 1.0, b.m("MULTIPLY", x, G[name]))
        keep = s if keep is None else b.m("MULTIPLY", keep, s)
    adds.append(("Emission On", b.v("SCALE", em, scale=keep, label="emission")))
    b.new_frame("Add up and output", rows=8, color=(0.2, 0.15, 0.25))
    for on, x in adds:
        col = b.v("ADD", col, b.switch("VECTOR", G[on], (0.0, 0.0, 0.0), x, on) if on else x)
    col = b.v("MULTIPLY", b.v("MULTIPLY", col, G["Day Color"]), b.v("SCALE", fx_tint(b), scale=fx_bright(b)), label="live tint")
    a = b.sat(b.m("MULTIPLY", b.m("MULTIPLY", tex["Main Alpha"], G["Base Color Alpha"]), G["Alpha Multiplier"]))
    a = b.switch("FLOAT", G["Use Base Alpha"], 1.0, a, "Use Base Alpha")
    pb = b.group("GI Particle Blend", Color=col, Alpha=a, Blend__Mode=G["Blend Mode"], Cull__Front=G["Cull Front"])
    link(g, pb.outputs["Shader"], "Shader", go)
    finish(g, go, b)


def skirk_star_group():
    g, gi, go, b = start("GI Skirk Star")
    sock(g, "Skirk Star", IN, BO, False)
    sock(g, "Skirk Star Maps", IN, CL)
    sock(g, "Surface", IN, BU)
    sock(g, "Mask Weights", IN, BU)
    sock(g, "Vertex Color", IN, C, WHITE)
    sock(g, "Vertex Alpha", IN, F, 1.0)
    for n, t, d in SKIRK:
        sock(g, n, IN, SOCK[t], d)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    G = gi.outputs
    b.new_frame("Skirk star UV: aspect-correct NDC (camera ray xy / depth / tan(fov / 2); ortho: camera-space xy x 2.414 for NDC x distance) "
                "x object distance x ST + frac(t x "
                "speed); flicker sample at uv x .95 + .05; shape at the mesh UV (UV1 on back faces)", rows=10, color=(0.15, 0.2, 0.25))
    SU = b.unbundle(G["Surface"], [("Emission", "RGBA"), ("Normal", "VECTOR")], "Surface")
    MW = b.unbundle(G["Mask Weights"], [("Mask 5", "FLOAT")], "Mask Weights")
    t = fx_time(b)
    suv = star_screen_uv(b, G["Skirk Star Scale"], G["Skirk Star Offset"])
    s1 = b.v("ADD", suv, b.v("FRACTION", b.v("SCALE", G["Skirk Star Speed"], scale=t)))
    s2 = b.v("MULTIPLY_ADD", suv, (0.95, 0.95, 0.0), (0.05, 0.05, 0.0), label="flicker UV")
    geo = b.new("ShaderNodeNewGeometry")
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    uv1 = b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"]
    uva = b.switch("VECTOR", G["Back Face UV1"], uv0, b.mixv(geo.outputs["Backfacing"], uv0, uv1, "back faces UV1"), "Back Face UV1")
    b.new_frame("Star colour sc = (colour x st + flick colour x (st >= range, flicker sample too)) x (1 - shape[ch]) x intensity "
                "x fresnel scale pow(1 - sat(N.V), power)", rows=10, color=(0.2, 0.15, 0.25))
    out = [("Color", "RGBA"), ("Alpha", "FLOAT")]
    a = b.evaluate(G["Skirk Star Maps"], [("UV", "VECTOR", s1)], out, "star")
    f2 = b.evaluate(G["Skirk Star Maps"], [("UV", "VECTOR", s2)], out, "flicker")
    sh = b.evaluate(G["Skirk Star Maps"], [("UV", "VECTOR", uva)], out, "shape")
    ch = G["Skirk Star Channel"]
    st = channel(b, a["Color"], a["Alpha"], ch)
    rng = b.m("SUBTRACT", G["Skirk Star Flick Range"], 1e-6)
    fl = b.m("GREATER_THAN", st, rng, label="st >= range")
    fl = b.switch("FLOAT", G["Skirk Star Flick"], fl, b.m("MULTIPLY", fl, b.m("GREATER_THAN", channel(b, f2["Color"], f2["Alpha"], ch), rng)),
                  "Skirk Star Flick")
    shape = b.m("SUBTRACT", 1.0, channel(b, sh["Color"], sh["Alpha"], G["Skirk Star Shape Channel"]), label="shape")
    ndv = b.sat(b.v("DOT_PRODUCT", b.v("NORMALIZE", SU["Normal"]), geo.outputs["Incoming"]))
    fr = b.m("MULTIPLY", G["Skirk Star Fresnel Scale"], b.m("POWER", b.m("SUBTRACT", 1.0, ndv), G["Skirk Star Fresnel Power"]))
    fr = b.switch("FLOAT", G["Skirk Star Fresnel"], 1.0, fr, "Skirk Star Fresnel")
    sc = b.v("ADD", b.v("SCALE", G["Skirk Star Color"], scale=st), b.v("SCALE", G["Skirk Star Flick Color"], scale=fl))
    sc = b.v("SCALE", sc, scale=b.m("MULTIPLY", b.m("MULTIPLY", shape, G["Skirk Star Intensity"]), b.m("MULTIPLY", fr, fx_bright(b))))
    sc = b.v("MULTIPLY", sc, fx_tint(b), label="live tint")
    b.new_frame("Mask mk: m = vertex R / G / B / A, material mask 5, white; t = sat((m - min) / (max - min)); mk = pow(lerp(m >= "
                "mid, smoothstep(t), softness), contrast); C' = lerp(C, E, mk x strength) + sc mk", rows=10, color=(0.25, 0.2, 0.12))
    vr, vg, vb = b.sep(G["Vertex Color"], "vertex colour")
    m = b.index_switch("FLOAT", G["Skirk Star Mask Channel"], [vr, vg, vb, G["Vertex Alpha"], MW["Mask 5"], 1.0], "mask channel")
    lo, hi = G["Skirk Star Mask Min"], G["Skirk Star Mask Max"]
    ss = b.smooth01(b.m("DIVIDE", b.m("SUBTRACT", m, lo), b.m("MAXIMUM", b.m("SUBTRACT", hi, lo), 1e-5)))
    hm = b.m("GREATER_THAN", m, b.m("SUBTRACT", b.m("MULTIPLY", b.m("ADD", lo, hi), 0.5), 1e-6), label="m >= mid")
    mk = b.m("POWER", b.mixf(G["Skirk Star Mask Softness"], hm, ss, "softness"), G["Skirk Star Mask Contrast"], label="mk")
    k = b.m("MULTIPLY", mk, G["Skirk Star Emission"], label="mk x strength")
    add = b.v("SCALE", sc, scale=mk, label="sc x mk")
    ci, co, cur = le_chain(b, G, "Skirk Star", "Skirk Star")
    new = {n: b.v("ADD", b.mixc(k, cur[n], SU["Emission"], "to emission " + n[:6]), add) for n in ("Color", "Shadow Color")}
    new["Emission Alpha"] = b.mixf(k, cur["Emission Alpha"], 1.0, "ea + k (1 - ea)")
    le_finish(b, g, go, G, "Skirk Star", co, cur, new)
    finish(g, go, b)


def cloak_flow_group():
    g, gi, go, b = start("GI Cloak Flow")
    sock(g, "Cloak Flow", IN, BO, False)
    sock(g, "Cloak Flow Maps", IN, CL)
    sock(g, "Surface", IN, BU)
    for n, t, d in CLOAK:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Surface", OUT, BU)
    G = gi.outputs
    b.new_frame("Monster_Asmoday_Cloak flow (UV2 = TEXCOORD2, V flipped: the export has v = 1 at the top, the shader's bottom "
                "colour wants y = 1 at the hem): n = noise(uv2 ST + t speed).r; flow 1 at uv2 ST + n x strength + "
                "t speed, flow 2 at uv2 ST + t speed, mask at UV0 ST", rows=9, color=(0.15, 0.2, 0.25))
    SU = b.unbundle(G["Surface"], SURF, "Surface")
    t = fx_time(b)
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    uv2 = b.new("ShaderNodeUVMap", "UV2", uv_map="UV2").outputs["UV"]
    ux, uy, _ = b.sepxyz(uv2)
    uv2 = b.switch("VECTOR", G["Cloak Flip V"], uv2, b.xyz(ux, b.m("SUBTRACT", 1.0, uy), 0.0), "Cloak Flip V")
    nuv = b.v("ADD", b.v("MULTIPLY_ADD", uv2, G["Cloak Noise Scale"], G["Cloak Noise Offset"]), b.v("SCALE", G["Cloak Noise Speed"], scale=t))
    n = b.sep(b.evaluate(G["Cloak Flow Maps"], [("Noise UV", "VECTOR", nuv)], list(CLOAK_MAPS), "noise")["Noise"])[0]
    nk = b.m("MULTIPLY", n, G["Cloak Noise Strength"], label="n x strength")
    f1 = b.v("ADD", b.v("ADD", b.v("MULTIPLY_ADD", uv2, G["Cloak Flow Scale"], G["Cloak Flow Offset"]), b.xyz(nk, nk, 0.0)),
             b.v("SCALE", G["Cloak Flow Speed"], scale=t), label="flow UV")
    f2 = b.v("ADD", b.v("MULTIPLY_ADD", uv2, G["Cloak Flow 2 Scale"], G["Cloak Flow 2 Offset"]), b.v("SCALE", G["Cloak Flow 2 Speed"], scale=t),
             label="flow 2 UV")
    mu = b.v("MULTIPLY_ADD", uv0, G["Cloak Mask Scale"], G["Cloak Mask Offset"], label="mask UV")
    mx = b.evaluate(G["Cloak Flow Maps"], [("Flow UV", "VECTOR", f1), ("Flow 2 UV", "VECTOR", f2), ("Mask UV", "VECTOR", mu)],
                    list(CLOAK_MAPS), "flow maps")
    b.new_frame("F = (f1 + f2) x colour x scale x sat(mask scale y^power) x mask + lerp(bottom 1, bottom 2, sat(scale y^power)), y "
                "= max(uv2.v, 1e-4); F replaces the emission colour (alpha-use-2 lerp)", rows=9, color=(0.25, 0.2, 0.12))
    y = b.m("MAXIMUM", b.sepxyz(uv2)[1], 1e-4, label="y")
    fm = b.sat(b.m("MULTIPLY", G["Cloak Flow Mask Scale"], b.m("POWER", y, G["Cloak Flow Mask Power"])))
    bt = b.sat(b.m("MULTIPLY", G["Cloak Bottom Scale"], b.m("POWER", y, G["Cloak Bottom Power"])))
    bot = b.mixc(bt, G["Cloak Bottom Color 1"], G["Cloak Bottom Color 2"], "bottom")
    w = b.m("MULTIPLY", b.m("MULTIPLY", b.m("ADD", b.sep(mx["Flow"])[0], b.sep(mx["Flow 2"])[0]), G["Cloak Flow Brightness"]),
            b.m("MULTIPLY", fm, b.sep(mx["Mask"])[0]), label="flow weight")
    fc = b.v("ADD", b.v("SCALE", G["Cloak Flow Color"], scale=w), bot, label="F")
    fc = b.v("MULTIPLY", b.v("SCALE", fc, scale=fx_bright(b)), fx_tint(b), label="live tint")
    out = b.bundle([(n_, t_, fc if n_ == "Emission" else SU[n_]) for n_, t_ in SURF], "Surface")
    link(g, b.switch("BUNDLE", G["Cloak Flow"], G["Surface"], out, "Cloak Flow"), "Surface", go)
    finish(g, go, b)


SHINING_ID = [("On", "BOOLEAN", False), ("UV Set", "INT", 0), ("Tiling", "FLOAT", 40.0), ("Seed Jitter", "FLOAT", 1.0),
              ("Tile Offset", "FLOAT", 0.0), ("Density VCol", "BOOLEAN", False), ("Density Channel", "INT", 0),
              ("Camera Offset", "FLOAT", 1.0), ("Random", "BOOLEAN", False), ("Random Size", "FLOAT", 0.0),
              ("Size Min", "FLOAT", 1.0), ("Size Max", "FLOAT", 1.0), ("UV Random", "FLOAT", 0.0), ("Rotation", "FLOAT", 0.0),
              ("Random Rotation", "FLOAT", 0.0), ("Symmetric", "BOOLEAN", False), ("Symmetric Axis", "FLOAT", 0.5),
              ("Rect Size", "VECTOR", ST1), ("Rect Offset", "VECTOR", ST0), ("Mask Scale", "VECTOR", ST1),
              ("Mask Offset", "VECTOR", ST0), ("Mask Channel", "INT", 0)]
SHINING_LAYER = [("On", "BOOLEAN", False), ("Sample", "INT", 0), ("Region", "INT", 0), ("Shape", "BOOLEAN", True),
                 ("Intensity", "FLOAT", 1.0), ("Color", "RGBA", W3), ("Frequency", "FLOAT", 0.0), ("Density", "FLOAT", 1.0),
                 ("Full Brightness", "BOOLEAN", False), ("Spec", "BOOLEAN", False), ("Spec Threshold", "FLOAT", 0.5),
                 ("Spec Softness", "FLOAT", 0.1), ("Highlight", "BOOLEAN", False), ("Highlight Dark", "FLOAT", 0.3),
                 ("Highlight Width", "FLOAT", 0.3), ("Highlight Softness", "FLOAT", 0.1), ("Highlight Strength", "FLOAT", 1.0),
                 ("Color Blend", "FLOAT", 0.0), ("Saturation", "FLOAT", 1.0), ("Random Gray", "BOOLEAN", False),
                 ("Gray Amount", "FLOAT", 0.0), ("Gray Brightness", "FLOAT", 1.0), ("VCol Mask", "BOOLEAN", False),
                 ("VCol Channel", "INT", 0), ("Shadow Intensity", "FLOAT", 0.8)]
SHINING = [("Shining ID From Normal", "BOOLEAN", False), ("Shining ID Map", "BOOLEAN", False),
           ("Shining ID Map Scale", "VECTOR", ST1), ("Shining ID Map Offset", "VECTOR", ST0), ("Shining ID Map Channel", "INT", 0),
           ("Shining Shape Map", "BOOLEAN", True), ("Shining Max Distance", "FLOAT", 1.0), ("Shining Far Near", "FLOAT", 1.0),
           ("Shining Size Near", "FLOAT", 1.0), ("Shining Size Far", "FLOAT", 1.0)]
for _k in range(1, 5):
    SHINING += [("Shining Sample %d %s" % (_k, n), t, d) for n, t, d in SHINING_ID]
for _k in range(1, 5):
    SHINING += [("Shining Layer %d %s" % (_k, n), t, d) for n, t, d in SHINING_LAYER]
SHINING_MAPS = tuple(x for _k in range(1, 5) for x in (("Sample %d" % _k, "RGBA"), ("Sample %d Alpha" % _k, "FLOAT"))) + \
    (("ID Map", "RGBA"), ("ID Map Alpha", "FLOAT"))
STOCKINGS = [("Stocking UV Set", "INT", 2), ("Stocking Detail Scale", "FLOAT", 1.0), ("Stocking Tiling Near", "FLOAT", 1.0),
             ("Stocking Pattern Tiling", "FLOAT", 10.0), ("Stocking Pattern Scale", "FLOAT", 0.0),
             ("Stocking Pattern Color", "RGBA", K3), ("Stocking Spec Shift", "FLOAT", -0.5), ("Stocking Spec Range", "FLOAT", 50.0),
             ("Stocking Spec Sharpe", "FLOAT", 1.0), ("Stocking Spec Scale", "FLOAT", 0.0), ("Stocking Spec Color", "RGBA", W3),
             ("Stocking Detail Spec Range", "FLOAT", 50.0), ("Stocking Detail Spec Sharpe", "FLOAT", 1.0),
             ("Stocking Detail Spec Scale", "FLOAT", 0.0), ("Stocking Detail Spec Color", "RGBA", W3),
             ("Stocking Spec Distance", "FLOAT", 3.0), ("Stocking Spec Fade", "FLOAT", 1.0), ("Stocking Shadow Range", "FLOAT", 1.0),
             ("Stocking Shadow Color", "RGBA", W3), ("Stocking Second Fresnel", "BOOLEAN", False),
             ("Stocking Second Range", "FLOAT", 0.5), ("Stocking Second Soft", "FLOAT", 0.01), ("Stocking Second Color", "RGBA", W3),
             ("Stocking Light Range", "FLOAT", 1.0), ("Stocking Light Scale", "FLOAT", 1.0), ("Stocking Light Color", "RGBA", W3),
             ("Stocking Light Scale Shadow", "FLOAT", 0.5), ("Stocking Light Dark Color", "RGBA", W3),
             ("Stocking White", "BOOLEAN", False), ("Stocking Gradient", "BOOLEAN", False), ("Stocking Gradient Type", "INT", 0),
             ("Stocking Gradient Length", "FLOAT", 1.0), ("Stocking Gradient Strength", "FLOAT", 0.5),
             ("Stocking Gradient Light", "RGBA", W3), ("Stocking Gradient Dark", "RGBA", W3), ("Stocking Gradient Ramp", "FLOAT", 0.0),
             ("Stocking Ambient", "BOOLEAN", False), ("Stocking Ambient Strength", "FLOAT", 0.0)]
STOCKING_MAPS = (("Near", "RGBA"), ("Detail", "RGBA"), ("Detail Alpha", "FLOAT"), ("Pattern", "RGBA"), ("Ramp", "RGBA"))


def ge(b, a, c, label=None):
    return b.m("SUBTRACT", 1.0, b.m("LESS_THAN", a, c), label=label)


def hash44(b, cx, cy):
    p = [b.m("FRACT", b.m("MULTIPLY", s, k)) for s, k in ((cx, 0.0973), (cy, 0.103), (cx, 0.1031), (cy, 0.0973))]
    d = None
    for a, c in ((2, 3), (1, 0), (0, 2), (3, 1)):
        t = b.m("MULTIPLY", p[a], b.m("ADD", p[c], 33.33))
        d = t if d is None else b.m("ADD", d, t)
    p = [b.m("ADD", x, d) for x in p]
    zy, xw = b.m("MULTIPLY", p[2], p[1]), b.m("MULTIPLY", p[0], p[3])
    return [b.m("FRACT", b.m("MULTIPLY_ADD", p[i], k, base), label="hash %d" % i)
            for i, k, base in ((0, 0.618309915, zy), (1, 0.367879391, zy), (2, 0.525, xw), (3, 0.525, xw))]


def hash_b(b, x, y, off):
    xo, yo = b.m("ADD", x, off), b.m("ADD", y, off)
    q = [b.m("FRACT", b.m("MULTIPLY", s, k)) for s, k in ((xo, 0.1031), (yo, 0.103), (xo, 0.0973), (yo, 0.0973))]
    d = None
    for a, c in ((0, 3), (1, 2), (2, 0), (3, 1)):
        t = b.m("MULTIPLY", q[a], b.m("ADD", q[c], 33.33))
        d = t if d is None else b.m("ADD", d, t)
    q0, q1, q2 = (b.m("ADD", q[i], d) for i in range(3))
    return b.m("FRACT", b.m("MULTIPLY_ADD", q2, 0.618309915, b.m("MULTIPLY", q0, q1)), label="hash")


def shining_cell_group():
    g, gi, go, b = start("GI Shining Cell")
    sock(g, "UV", IN, V)
    sock(g, "Tile Scale", IN, F, 1.0)
    sock(g, "Vertex Color", IN, C, WHITE)
    sock(g, "Vertex Alpha", IN, F, 1.0)
    sock(g, "Shape Map", IN, BO, True)
    for n, t, d in SHINING_ID[1:]:
        sock(g, n, IN, SOCK[t], d)
    for n, t in (("Shape UV", V), ("Inside", F), ("Density", F), ("Rand", V), ("Rand W", F), ("Gray", F), ("Phase", F)):
        sock(g, n, OUT, t)
    G = gi.outputs
    b.new_frame("Cells: p = uv x tiling x tile scale, h = hash44(floor(p)); tile offset > .01: p += (h.xy - .5) x 2 x offset and "
                "the cell is cut again (h kept)", rows=10, color=(0.15, 0.2, 0.25))
    u, v, _ = b.sepxyz(G["UV"])
    k = b.m("MULTIPLY", G["Tiling"], G["Tile Scale"], label="tiling")
    px, py = b.m("MULTIPLY", u, k), b.m("MULTIPLY", v, k)
    h = hash44(b, b.m("FLOOR", px), b.m("FLOOR", py))
    to = b.m("GREATER_THAN", G["Tile Offset"], 0.01, label="tile offset on")
    to2 = b.m("MULTIPLY", G["Tile Offset"], 2.0)
    px = b.mixf(to, px, b.m("MULTIPLY_ADD", b.m("SUBTRACT", h[0], 0.5), to2, px), "offset x")
    py = b.mixf(to, py, b.m("MULTIPLY_ADD", b.m("SUBTRACT", h[1], 0.5), to2, py), "offset y")
    cx, cy = b.m("FLOOR", px, label="cell x"), b.m("FLOOR", py, label="cell y")
    fx, fy = b.m("SUBTRACT", px, cx), b.m("SUBTRACT", py, cy)
    b.new_frame("Density: vertex colour[channel] (at the pixel; game: at the cell centre from screen derivatives) >= hash(cell + "
                "(h.xy - .5) x jitter); off = 1", rows=8, color=(0.2, 0.15, 0.25))
    vr, vg, vb = b.sep(G["Vertex Color"], "vertex colour")
    vc = b.sat(b.index_switch("FLOAT", b.m("MINIMUM", G["Density Channel"], 4.0), [vr, vg, vb, G["Vertex Alpha"], 1.0], "density channel"))
    jx = b.m("MULTIPLY_ADD", b.m("SUBTRACT", h[0], 0.5), G["Seed Jitter"], cx)
    jy = b.m("MULTIPLY_ADD", b.m("SUBTRACT", h[1], 0.5), G["Seed Jitter"], cy)
    dens = b.switch("FLOAT", G["Density VCol"], 1.0, ge(b, vc, hash_b(b, jx, jy, 300.0), "colour >= seed"), "Density VCol")
    b.new_frame("Shape UV: rot = rotation x (symmetric: uv.x >= axis ? 1 : -1) deg; random: size 1 + rs (lerp(min, max, h.z) - 1), "
                "offset (h.xy - .5) 2 uvr, rot + rr (h.x - .5) 2 pi; q = rotate(f - .5) / (rect size x size) + rect offset + "
                "offset + .5; inside = q in 0..1; uv = sat(q) x mask ST", rows=12, color=(0.25, 0.2, 0.12))
    sgn = b.switch("FLOAT", G["Symmetric"], 1.0, b.mixf(ge(b, u, G["Symmetric Axis"]), -1.0, 1.0, "side"), "Symmetric")
    rot = b.m("MULTIPLY", b.m("MULTIPLY", G["Rotation"], sgn), 0.0174532924, label="rotation rad")
    rnd = G["Random"]
    rs = G["Random Size"]
    size = b.m("MULTIPLY_ADD", rs, b.m("SUBTRACT", b.mixf(h[2], G["Size Min"], G["Size Max"]), 1.0), 1.0)
    size = b.switch("FLOAT", rnd, 1.0, b.mixf(b.m("GREATER_THAN", rs, 0.01), 1.0, size), "random size")
    uvr = b.m("MULTIPLY", b.m("MULTIPLY", G["UV Random"], 2.0), b.switch("FLOAT", rnd, 0.0, b.m("GREATER_THAN", G["UV Random"], 0.01)))
    ox, oy = b.m("MULTIPLY", b.m("SUBTRACT", h[0], 0.5), uvr), b.m("MULTIPLY", b.m("SUBTRACT", h[1], 0.5), uvr)
    rr = b.m("MULTIPLY", G["Random Rotation"], b.switch("FLOAT", rnd, 0.0, b.m("GREATER_THAN", G["Random Rotation"], 0.01)))
    rot = b.m("MULTIPLY_ADD", b.m("MULTIPLY", rr, b.m("SUBTRACT", h[0], 0.5)), 6.28318501, rot, label="random rotation")
    s, c = b.m("SINE", rot), b.m("COSINE", rot)
    qx, qy = b.m("SUBTRACT", fx, 0.5), b.m("SUBTRACT", fy, 0.5)
    rx = b.m("SUBTRACT", b.m("MULTIPLY", qx, c), b.m("MULTIPLY", qy, s))
    ry = b.m("MULTIPLY_ADD", qy, c, b.m("MULTIPLY", qx, s))
    rsx, rsy, _ = b.sepxyz(G["Rect Size"], "rect size")
    rox, roy, _ = b.sepxyz(G["Rect Offset"], "rect offset")
    sx = b.m("ADD", b.m("ADD", b.m("DIVIDE", rx, b.m("MULTIPLY", rsx, size)), rox), b.m("ADD", ox, 0.5))
    sy = b.m("ADD", b.m("ADD", b.m("DIVIDE", ry, b.m("MULTIPLY", rsy, size)), roy), b.m("ADD", oy, 0.5))
    ins = b.m("MULTIPLY", b.m("MULTIPLY", ge(b, sx, 0.0), ge(b, 1.0, sx)), b.m("MULTIPLY", ge(b, sy, 0.0), ge(b, 1.0, sy)), label="inside")
    ins = b.switch("FLOAT", G["Shape Map"], 0.0, ins, "Shape Map")
    msx, msy, _ = b.sepxyz(G["Mask Scale"], "mask scale")
    mox, moy, _ = b.sepxyz(G["Mask Offset"], "mask offset")
    suv = b.xyz(b.m("MULTIPLY_ADD", b.sat(sx), msx, mox), b.m("MULTIPLY_ADD", b.sat(sy), msy, moy), 0.0, "shape UV")
    b.new_frame("Gray hash(cell + 789.123); phase offset = |camera - object| with Unity x, y (Blender x, z) x camera offset",
                rows=8, color=(0.2, 0.22, 0.12))
    gray = hash_b(b, cx, cy, 789.123)
    cam = b.new("ShaderNodeVectorTransform", "camera position", vector_type="POINT", convert_from="CAMERA", convert_to="WORLD")
    b.put(cam.inputs["Vector"], (0.0, 0.0, 0.0))
    dx, dy, dz = b.sepxyz(b.v("SUBTRACT", cam.outputs["Vector"], b.new("ShaderNodeObjectInfo").outputs["Location"]))
    ko = G["Camera Offset"]
    ph = b.v("LENGTH", b.xyz(b.m("MULTIPLY", dx, ko), b.m("MULTIPLY", dz, ko), dy), label="phase offset")
    for n, val in (("Shape UV", suv), ("Inside", ins), ("Density", dens), ("Rand", b.xyz(h[0], h[1], h[2])), ("Rand W", h[3]),
                   ("Gray", gray), ("Phase", ph)):
        link(g, val, n, go)
    finish(g, go, b)


def shining_layer_group():
    g, gi, go, b = start("GI Shining Layer")
    for n, t in (("Shape", F), ("Sample Density", F), ("Rand", V), ("Rand W", F), ("Gray", F), ("Phase", F), ("Region", F),
                 ("VCol", F), ("Time", F), ("N.V", F), ("Light Dir", V)):
        sock(g, n, IN, t, 0.0 if t == F else None)
    for n, t, d in SHINING_LAYER:
        if n not in ("On", "Sample", "Region", "VCol Channel", "Shape"):
            sock(g, n, IN, SOCK[t], d)
    sock(g, "Add", OUT, C)
    sock(g, "Shadow Add", OUT, C)
    sock(g, "Alpha", OUT, F)
    G = gi.outputs
    b.new_frame("Twinkle: col = (h.xyz x .5 + .5) x shape; w = sin(2 pi ((1 - h.w) / density + phase) + t x frequency) (full: x .5 "
                "+ .5, else max 0) x (h.w >= 1 - density)", rows=10, color=(0.15, 0.2, 0.25))
    valid = b.m("MULTIPLY", b.m("GREATER_THAN", G["Sample Density"], 0.0), b.m("GREATER_THAN", G["Shape"], 0.0), label="valid")
    col = b.v("SCALE", b.v("MULTIPLY_ADD", G["Rand"], (0.5, 0.5, 0.5), (0.5, 0.5, 0.5)), scale=G["Shape"], label="star colour")
    dn = G["Density"]
    ph = b.m("ADD", b.m("DIVIDE", b.m("SUBTRACT", 1.0, G["Rand W"]), b.m("MAXIMUM", dn, 1e-4)), G["Phase"])
    w = b.m("SINE", b.m("MULTIPLY_ADD", ph, 6.28318501, b.m("MULTIPLY", G["Time"], G["Frequency"])), label="twinkle")
    w = b.switch("FLOAT", G["Full Brightness"], b.m("MAXIMUM", w, 0.0), b.m("MULTIPLY_ADD", w, 0.5, 0.5), "Full Brightness")
    w = b.m("MULTIPLY", w, ge(b, G["Rand W"], b.m("SUBTRACT", 1.0, dn), "h.w >= 1 - density"))
    col = b.v("SCALE", col, scale=w)
    b.new_frame("Spec: x smoothstep(thr - soft, thr + soft, sat(N.V)); highlight in the ground plane: a = L.xy, v = V.xy, x = "
                "sat(v . normalize(a + v)), s = smoothstep(1 - width - soft, 1 - width + soft, x), x s (s strength + 1 - dark) + dark",
                rows=12, color=(0.25, 0.2, 0.12))
    lo = b.m("SUBTRACT", G["Spec Threshold"], G["Spec Softness"])
    sm = b.smooth01(b.m("DIVIDE", b.m("SUBTRACT", b.sat(G["N.V"]), lo), b.m("MAXIMUM", b.m("MULTIPLY", G["Spec Softness"], 2.0), 1e-5)))
    col = b.v("SCALE", col, scale=b.switch("FLOAT", G["Spec"], 1.0, sm, "Spec"))
    lx, ly, _ = b.sepxyz(G["Light Dir"])
    ix, iy, _ = b.sepxyz(b.new("ShaderNodeNewGeometry").outputs["Incoming"])
    a = b.v("NORMALIZE", b.xyz(lx, ly, 0.0))
    vv = b.v("NORMALIZE", b.xyz(ix, iy, 0.0))
    x = b.sat(b.v("DOT_PRODUCT", vv, b.v("NORMALIZE", b.v("ADD", a, vv))))
    lo = b.m("SUBTRACT", b.m("SUBTRACT", 1.0, G["Highlight Width"]), G["Highlight Softness"])
    hs = b.smooth01(b.m("DIVIDE", b.m("SUBTRACT", x, lo), b.m("MAXIMUM", b.m("MULTIPLY", G["Highlight Softness"], 2.0), 1e-5)))
    hf = b.m("MULTIPLY_ADD", hs, b.m("SUBTRACT", b.m("MULTIPLY_ADD", hs, G["Highlight Strength"], 1.0), G["Highlight Dark"]),
             G["Highlight Dark"], label="highlight")
    col = b.v("SCALE", col, scale=b.switch("FLOAT", G["Highlight"], 1.0, hf, "Highlight"))
    b.new_frame("Colour: c x valid x intensity x colour; lerp(c, lum x colour, blend); saturation; random gray x bright (amount (g - 1) "
                "+ 1); x region x vertex colour mask; lit + c, shadow + c x shadow intensity, emission alpha + max(c)", rows=12,
                color=(0.2, 0.15, 0.25))
    c = b.v("MULTIPLY", b.v("SCALE", col, scale=b.m("MULTIPLY", valid, G["Intensity"])), G["Color"], label="c")
    lum = b.v("DOT_PRODUCT", c, (0.2125, 0.7154, 0.0721))
    c = b.mixc(G["Color Blend"], c, b.v("SCALE", G["Color"], scale=lum), "colour blend")
    lum = b.v("DOT_PRODUCT", c, (0.2125, 0.7154, 0.0721))
    c = b.v("ADD", b.v("SCALE", b.v("SUBTRACT", c, b.xyz(lum, lum, lum)), scale=G["Saturation"]), b.xyz(lum, lum, lum), label="saturation")
    gk = b.m("MULTIPLY", G["Gray Brightness"], b.m("MULTIPLY_ADD", G["Gray Amount"], b.m("SUBTRACT", G["Gray"], 1.0), 1.0))
    c = b.v("SCALE", c, scale=b.switch("FLOAT", G["Random Gray"], 1.0, gk, "Random Gray"))
    c = b.v("SCALE", c, scale=b.m("MULTIPLY", G["Region"], G["VCol"]))
    c = b.v("MAXIMUM", c, (0.0, 0.0, 0.0))
    c = b.v("MULTIPLY", b.v("SCALE", c, scale=fx_bright(b)), fx_tint(b), label="live tint")
    link(g, c, "Add", go)
    link(g, b.v("SCALE", c, scale=G["Shadow Intensity"]), "Shadow Add", go)
    link(g, maxc(b, c), "Alpha", go)
    finish(g, go, b)


DSTRIPE = [(pre + n, t, d) for pre, feat, suf in DSTRIPE_LAYERS for n, t, d, k in DSTRIPE_SPEC]
DSTRIPE_FEAT = tuple(feat for pre, feat, suf in DSTRIPE_LAYERS)
DSTRIPE_MAPS = (("Mask", "RGBA"), ("Mask Alpha", "FLOAT"), ("Mask 2", "RGBA"), ("Mask 2 Alpha", "FLOAT"))


def hash_sin(b, x, y, k, label):
    d = b.m("ADD", b.m("MULTIPLY", x, 12.9898), b.m("MULTIPLY", y, 78.233))
    return b.m("FRACT", b.m("MULTIPLY", b.m("SINE", d), k), label=label)


def smooth01(b, x):
    return b.m("MULTIPLY", b.m("MULTIPLY", x, x), b.m("MULTIPLY_ADD", x, -2.0, 3.0))


def data_stripe_group():
    g, gi, go, b = start("GI Data Stripe")
    sock(g, "Data Stripe", IN, BO, False)
    for n, t, d, k in DSTRIPE_SPEC:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Mask", IN, C, WHITE)
    sock(g, "Mask Alpha", IN, F, 1.0)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    G = gi.outputs
    b.new_frame("Stripe space: uv = UV1 ? uv1 : uv0, d = normalize(direction.xy), a = uv.d, s = count (uv.y d.x - uv.x d.y)", rows=6,
                color=(0.2, 0.2, 0.2))
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    uv1 = b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"]
    uv = b.switch("VECTOR", G["UV1"], uv0, uv1, "stripe UV")
    dx, dy, _ = b.sepxyz(b.v("NORMALIZE", b.v("MULTIPLY", G["Direction"], (1.0, 1.0, 0.0))))
    ux, uy, _ = b.sepxyz(uv)
    a = b.m("ADD", b.m("MULTIPLY", ux, dx), b.m("MULTIPLY", uy, dy), label="a = uv.d")
    s = b.m("MULTIPLY", G["Count"], b.m("SUBTRACT", b.m("MULTIPLY", uy, dx), b.m("MULTIPLY", ux, dy)), label="s")
    b.new_frame("Gap: g = smooth(sat((|frac(s) - .5| 2 / width - 1) / -gap softness)); per stripe hash h = frac(sin((floor s, seed)."
                "(12.9898, 78.233)) 4378.5454)", rows=6, color=(0.15, 0.2, 0.25))
    gw = b.m("SUBTRACT", b.m("DIVIDE", b.m("MULTIPLY", b.m("ABSOLUTE", b.m("SUBTRACT", b.m("FRACT", s), 0.5)), 2.0), G["Width"]), 1.0)
    gap = smooth01(b, b.sat(b.m("DIVIDE", gw, b.m("MINIMUM", b.m("MULTIPLY", G["Gap Softness"], -1.0), -1e-5))))
    h = hash_sin(b, b.m("FLOOR", s), G["Seed"], 4378.5454, "h")
    b.new_frame("Flow: off = 2 (h - .5) random offset, speed = lerp(speed, lerp(min, max, h), random), p = a density - off + "
                "frac(t / 128) speed 128", rows=6, color=(0.2, 0.22, 0.12))
    off = b.m("MULTIPLY", b.m("SUBTRACT", h, 0.5), b.m("MULTIPLY", G["Random Offset"], 2.0), label="offset")
    rs = b.mixf(h, G["Min Speed"], G["Max Speed"], "random speed")
    spd = b.switch("FLOAT", G["Random Speed"], G["Speed"], rs, "Random Speed")
    t = fx_time(b)
    tw = b.m("MULTIPLY", b.m("FRACT", b.m("MULTIPLY", t, 0.0078125)), b.m("MULTIPLY", spd, 128.0), label="frac(t/128) speed 128")
    p = b.m("ADD", b.m("SUBTRACT", b.m("MULTIPLY", a, G["Density"]), off), tw, label="p")
    b.new_frame("Gradient: f = frac(p), pk = sat(.5 + peak), q = f < pk ? (pk - f) / pk : (f - pk) / (1 - pk), / length, "
                "grad = 1 - smooth(sat((q - sf) / (1 - sf))), sf = 1 - softness", rows=7, color=(0.25, 0.2, 0.15))
    f = b.m("FRACT", p)
    pk = b.sat(b.m("ADD", G["Peak Offset"], 0.5))
    q0 = b.m("DIVIDE", b.m("SUBTRACT", pk, f), b.m("MAXIMUM", pk, 1e-4))
    q1 = b.m("DIVIDE", b.m("SUBTRACT", f, pk), b.m("MAXIMUM", b.m("SUBTRACT", 1.0, pk), 1e-4))
    q = b.mixf(b.m("LESS_THAN", f, pk), q1, q0, "q")
    ln = b.switch("FLOAT", G["Random Length"], G["Length"], b.mixf(h, G["Min Length"], G["Max Length"]), "Random Length")
    q = b.m("DIVIDE", q, b.m("MAXIMUM", ln, 1e-4))
    sf = b.m("SUBTRACT", 1.0, G["Softness"])
    w = b.sat(b.m("DIVIDE", b.m("SUBTRACT", q, sf), b.m("MAXIMUM", G["Softness"], 1e-5)))
    grad = b.m("MAXIMUM", b.m("SUBTRACT", 1.0, smooth01(b, w)), 0.0, label="grad")
    b.new_frame("Colour: bri = lerp(1, lerp(min, 1, frac(sin((floor p, t speed).(12.9898, 78.233)) 3.2754)), random), col = "
                "lerp(gap colour, lerp(dark, bright bri, grad), g); mask = map[channel]", rows=7, color=(0.22, 0.15, 0.2))
    rb = hash_sin(b, b.m("FLOOR", p), b.m("MULTIPLY", t, G["Brightness Speed"]), 3.2754, "brightness hash")
    bri = b.switch("FLOAT", G["Random Brightness"], 1.0, b.mixf(rb, G["Min Brightness"], 1.0), "Random Brightness")
    col = b.mixc(gap, G["Gap Color"], b.mixc(grad, G["Dark Color"], b.v("SCALE", G["Bright Color"], scale=bri), "dark to bright"),
                 "stripe colour")
    msk = channel(b, G["Mask"], G["Mask Alpha"], G["Mask Channel"])
    ci, co, cur = le_chain(b, G, "Data Stripe", "data stripe")
    b.new_frame("Blend on lit and shadow colours: 0 overlay (clamped), 1 multiply, 2 add; lerp by mask; emission alpha = "
                "e + emission mask (1 - e)", rows=8, color=(0.2, 0.15, 0.25))

    def blend(x, tag):
        outs = []
        for mode, clamp in (("OVERLAY", True), ("MULTIPLY", False), ("ADD", False)):
            mx = b.new("ShaderNodeMix", "%s %s" % (tag, mode.lower()), data_type="RGBA", blend_type=mode, clamp_result=clamp)
            b.put(mx.inputs[0], 1.0)
            b.put(mx.inputs[6], x)
            b.put(mx.inputs[7], col)
            outs.append(mx.outputs[2])
        return b.mixc(msk, x, b.index_switch("RGBA", G["Blend Mode"], outs, tag + " blend"), tag + " by mask")

    ea = cur["Emission Alpha"]
    new = {"Color": blend(cur["Color"], "lit"), "Shadow Color": blend(cur["Shadow Color"], "shadow"),
           "Emission Alpha": b.m("MULTIPLY_ADD", b.m("MULTIPLY", G["Emission"], msk), b.m("SUBTRACT", 1.0, ea), ea, label="emission alpha")}
    le_finish(b, g, go, G, "Data Stripe", co, cur, new)
    finish(g, go, b)


IRI = [(n, t, d) for n, t, d, k in IRI_SPEC]
IRI_MASKS = (("Mask", "RGBA"), ("Mask Alpha", "FLOAT"), ("Noise", "RGBA"), ("Noise Alpha", "FLOAT"))
IRI_FX = (("FX", "RGBA"), ("Matcap", "RGBA"))


def vsat(b, x):
    return b.v("MINIMUM", b.v("MAXIMUM", x, (0.0, 0.0, 0.0)), (1.0, 1.0, 1.0))


def iridescence_group():
    g, gi, go, b = start("GI Stripe Iridescence")
    sock(g, "Stripe Iridescence", IN, BO, False)
    sock(g, "Iri Masks", IN, CL)
    sock(g, "Iri FX Maps", IN, CL)
    sock(g, "Normal", IN, V)
    for n, t, d in IRI:
        sock(g, n, IN, SOCK[t], d)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    G = gi.outputs
    b.new_frame("Normal: Facet Normal = lerp(true face normal, N, facet smooth); view normal = camera-space N", rows=6,
                color=(0.2, 0.2, 0.2))
    geo = b.new("ShaderNodeNewGeometry")
    nn = b.v("NORMALIZE", G["Normal"])
    facet = b.v("NORMALIZE", b.mixv(b.sat(G["Iri Facet Smooth"]), geo.outputs["True Normal"], nn, "facet smooth"))
    n = b.switch("VECTOR", G["Iri Facet Normal"], nn, facet, "Facet Normal")
    vt = b.new("ShaderNodeVectorTransform", "view normal", vector_type="NORMAL", convert_from="WORLD", convert_to="CAMERA")
    b.link(n, vt.inputs["Vector"])
    vx, vy, _ = b.sepxyz(vt.outputs["Vector"])
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    b.new_frame("FX UV: mode 0 screen (x * 16/9), 1 UV0, 2 view normal .5 + .5, 3 world normal .5 + .5; lerp to UV0 by form "
                "break; x tiling; flow = frac(normalize(flow dir) (t speed + offset))", rows=8, color=(0.15, 0.2, 0.25))
    wx, wy, _ = b.sepxyz(b.new("ShaderNodeTexCoord").outputs["Window"])
    nx, ny, nz = b.sepxyz(n)
    half = lambda a: b.m("MULTIPLY_ADD", a, 0.5, 0.5)
    base = b.index_switch("VECTOR", b.m("MINIMUM", G["Iri Sample Mode"], 3.0),
                          [b.xyz(b.m("MULTIPLY", wx, 1.7778), wy, 0.0), uv0, b.xyz(half(vx), half(vy), 0.0), b.xyz(half(nx), half(nz), 0.0)],
                          "sample mode")
    base = b.mixv(G["Iri Form Break"], base, uv0, "form break")
    t = fx_time(b)
    tl = b.v("MULTIPLY", base, b.v("MULTIPLY", G["Iri Tiling"], (1.0, 1.0, 0.0)), label="tiled")
    fd = b.v("NORMALIZE", b.v("MULTIPLY", G["Iri Flow Dir"], (1.0, 1.0, 0.0)))
    flow = b.v("FRACTION", b.v("SCALE", fd, scale=b.m("MULTIPLY_ADD", t, G["Iri Flow Speed"], G["Iri Offset"])), label="flow")
    duv = b.v("FRACTION", b.v("SCALE", b.xyz(G["Iri Distort U Speed"], G["Iri Distort V Speed"], 0.0), scale=t))
    nuv = b.v("ADD", b.v("SCALE", tl, scale=G["Iri Ramp Range"]), duv, label="noise UV")
    mk = b.evaluate(G["Iri Masks"], [("Mask UV", "VECTOR", uv0), ("Noise UV", "VECTOR", nuv)], list(IRI_MASKS), "iri masks")
    nz_ = b.m("MULTIPLY", channel(b, mk["Noise"], mk["Noise Alpha"], G["Iri Noise Channel"]), G["Iri Distort"], label="noise x distort")
    fuv = b.v("ADD", b.v("ADD", tl, flow), b.xyz(nz_, nz_, 0.0), label="FX UV")
    b.new_frame("View matcap UV: view normal rotated by view rotate (degrees) .5 + .5; refract = scale UV0 + uv depth + offset",
                rows=6, color=(0.2, 0.22, 0.12))
    ang = b.m("MULTIPLY", G["Iri View Rotate"], 0.0174533)
    c, s = b.m("COSINE", ang), b.m("SINE", ang)
    rx = b.m("SUBTRACT", b.m("MULTIPLY", vx, c), b.m("MULTIPLY", vy, s))
    ry = b.m("ADD", b.m("MULTIPLY", vy, c), b.m("MULTIPLY", vx, s))
    uvv = b.xyz(half(rx), half(ry), 0.0)
    refr = b.v("ADD", b.v("ADD", b.v("MULTIPLY", G["Iri Refract Scale"], uv0), b.v("SCALE", uvv, scale=G["Iri Refract Depth"])),
               G["Iri Refract Offset"], label="refract UV")
    muv = b.switch("VECTOR", G["Iri View Refract"], uvv, refr, "View Refract")
    fx = b.evaluate(G["Iri FX Maps"], [("FX UV", "VECTOR", fuv), ("Matcap UV", "VECTOR", muv)], list(IRI_FX), "iri fx maps")
    b.new_frame("FX colour: key = smooth(sat((max - min - threshold) / softness)); HSV hue + shift, sat x saturation, value x value; "
                "x FX weight", rows=8, color=(0.25, 0.2, 0.15))
    r, gg, bb = b.sep(fx["FX"])
    chroma = b.m("SUBTRACT", b.m("MAXIMUM", b.m("MAXIMUM", r, gg), bb), b.m("MINIMUM", b.m("MINIMUM", r, gg), bb), label="chroma")
    key = smooth01(b, b.sat(b.m("DIVIDE", b.m("SUBTRACT", chroma, G["Iri Key Threshold"]), b.m("ADD", G["Iri Key Softness"], 1e-5))))
    key = b.switch("FLOAT", G["Iri Key"], 1.0, key, "Key")
    hsv = b.new("ShaderNodeSeparateColor", "FX HSV", mode="HSV")
    b.link(fx["FX"], hsv.inputs["Color"])
    back = b.new("ShaderNodeCombineColor", "shifted HSV", mode="HSV")
    b.link(b.m("FRACT", b.m("ADD", hsv.outputs["Red"], G["Iri Hue Shift"])), back.inputs["Red"])
    b.link(b.sat(b.m("MULTIPLY", hsv.outputs["Green"], G["Iri Saturation"])), back.inputs["Green"])
    b.link(b.m("MULTIPLY", hsv.outputs["Blue"], G["Iri Value"]), back.inputs["Blue"])
    F = b.switch("RGBA", G["Iri FX"], BLACK, b.v("SCALE", back.outputs["Color"], scale=G["Iri FX Weight"]), "FX")
    key = b.switch("FLOAT", G["Iri FX"], 1.0, key, "FX key")
    b.new_frame("Weights: w = strength mask key; matcap M = matcap view weight x intensity x strength; glow = glow max(0, F - key "
                "colour FX weight)", rows=6, color=(0.22, 0.15, 0.2))
    msk = channel(b, mk["Mask"], mk["Mask Alpha"], G["Iri Mask Channel"])
    w = b.m("MULTIPLY", b.m("MULTIPLY", G["Iri Strength"], msk), key, label="w")
    M = b.v("SCALE", fx["Matcap"], scale=b.m("MULTIPLY", b.m("MULTIPLY", G["Iri View Weight"], G["Iri View Intensity"]), G["Iri Strength"]))
    M = b.switch("RGBA", G["Iri View"], BLACK, M, "View")
    glow = b.v("SCALE", b.v("MAXIMUM", b.v("SUBTRACT", F, b.v("SCALE", G["Iri Key Color"], scale=G["Iri FX Weight"])), (0.0, 0.0, 0.0)),
               scale=G["Iri Glow"], label="glow")
    lum = b.v("DOT_PRODUCT", F, (0.299, 0.587, 0.114), label="luma")
    fn = b.v("SCALE", F, scale=b.m("DIVIDE", 1.0, b.m("MAXIMUM", lum, 0.001)))
    ci, co, cur = le_chain(b, G, "Stripe Iridescence", "iridescence")
    b.new_frame("Blend on lit and shadow colours: 0 sat(C + (F - .5) w), 1 C + F w, 2 C lerp(1, F / luma, w), 3 screen, 4 multiply, "
                "5 overlay (lerp by w); + matcap x mask + glow x w; emission alpha = max(e, max(glow w))", rows=10, color=(0.2, 0.15, 0.25))

    def blend(x, tag):
        ov = b.new("ShaderNodeMix", tag + " overlay", data_type="RGBA", blend_type="OVERLAY", clamp_result=False)
        b.put(ov.inputs[0], 1.0)
        b.put(ov.inputs[6], x)
        b.put(ov.inputs[7], F)
        modes = [vsat(b, b.v("ADD", x, b.v("SCALE", b.v("SUBTRACT", F, (0.5, 0.5, 0.5)), scale=w))),
                 b.v("ADD", x, b.v("SCALE", F, scale=w)),
                 b.v("MULTIPLY", x, b.mixc(w, WHITE, fn)),
                 b.mixc(w, x, b.v("SUBTRACT", b.v("ADD", x, F), b.v("MULTIPLY", x, F))),
                 b.mixc(w, x, b.v("MULTIPLY", x, F)),
                 b.mixc(w, x, ov.outputs[2])]
        out = b.index_switch("RGBA", b.m("MINIMUM", G["Iri Blend Mode"], 5.0), modes, tag + " blend")
        return b.v("ADD", b.v("ADD", out, b.v("SCALE", M, scale=msk)), b.v("SCALE", glow, scale=w), label=tag + " + matcap + glow")

    gr, gg2, gb = b.sep(b.v("SCALE", glow, scale=w))
    gmax = b.sat(b.m("MAXIMUM", b.m("MAXIMUM", gr, gg2), gb))
    new = {"Color": blend(cur["Color"], "lit"), "Shadow Color": blend(cur["Shadow Color"], "shadow"),
           "Emission Alpha": b.m("MAXIMUM", cur["Emission Alpha"], gmax, label="emission alpha")}
    le_finish(b, g, go, G, "Stripe Iridescence", co, cur, new)
    finish(g, go, b)


PARV2 = [(n, t, d) for n, t, d, k in PARV2_SPEC]
DECAL = [(n, t, d) for n, t, d, k in DECAL_SPEC]
FDECAL = [(n, t, d) for n, t, d, k in FDECAL_SPEC]
SHELLF = [(n, t, d) for n, t, d, k in SHELLF_SPEC]
SHELLF_LIT = [x for x in SHELLF if x[0].startswith(("Shell SSS", "Shell Rim")) or x[0] == "Shell AO"]
SHELLF_CUT = [x for x in SHELLF if x not in SHELLF_LIT]


def parallax_v2_group():
    g, gi, go, b = start("GI Parallax V2")
    sock(g, "Parallax V2", IN, BO, False)
    sock(g, "Parallax V2 Maps", IN, CL)
    for n, t, d in PARV2:
        sock(g, n, IN, SOCK[t], d)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    G = gi.outputs
    P = lambda n: G["Parallax V2 " + n]
    b.new_frame("UV and sphere: uv = channel (0/1 UV0, 2 UV1, 3 UV2); sphere uv = (atan2(x, z)/2pi + .5, asin(y)/pi + .5) of the "
                "normalized object position (game y up = Blender z); lerp by curvature; cull ring around the cull center", rows=8,
                color=(0.2, 0.2, 0.2))
    uvp = uv_set(b, b.m("MINIMUM", b.m("MAXIMUM", b.m("SUBTRACT", P("UV"), 1.0), 0.0), 2.0), 3, "parallax UV")
    on = b.v("NORMALIZE", b.new("ShaderNodeTexCoord").outputs["Object"])
    ox, oy, oz = b.sepxyz(on)
    su = b.m("MULTIPLY_ADD", b.m("ARCTAN2", ox, oy), 0.1591549, 0.5, label="sphere u")
    sv = b.m("MULTIPLY_ADD", b.m("ARCSINE", b.m("MINIMUM", b.m("MAXIMUM", oz, -1.0), 1.0)), 0.3183099, 0.5, label="sphere v")
    uvb = b.mixv(b.sat(P("Curvature")), uvp, b.xyz(su, sv, 0.0), "curvature")
    half = b.m("MAXIMUM", b.m("MULTIPLY", P("Cull Radius"), 0.5), 1e-5)
    d = b.v("LENGTH", b.v("SUBTRACT", b.v("MULTIPLY", uvp, (1.0, 1.0, 0.0)), b.v("MULTIPLY", P("Cull Center"), (1.0, 1.0, 0.0))))
    cull = smooth01(b, b.sat(b.m("DIVIDE", b.m("SUBTRACT", d, half), half)))
    b.new_frame("Two universe layers: (uv plane scale + center + view.xz x view) x ST; view = Incoming (game v6 = normalize(camera - "
                "pos))", rows=8, color=(0.15, 0.2, 0.25))
    ix, iy, _ = b.sepxyz(b.new("ShaderNodeNewGeometry").outputs["Incoming"])
    vd = b.xyz(ix, iy, 0.0)
    l1 = b.v("ADD", b.v("ADD", b.v("MULTIPLY", uvb, P("Plane Scale")), P("Center")), b.v("SCALE", vd, scale=P("View 1")))
    l1 = b.v("MULTIPLY_ADD", l1, P("Tex Scale"), P("Tex Offset"), label="layer 1 UV")
    l2 = b.v("ADD", b.v("ADD", b.v("MULTIPLY", uvb, P("Layer 2 Scale")), P("Center")),
             b.v("MULTIPLY", b.v("SCALE", vd, scale=P("View 2")), P("View Dir 2")))
    l2 = b.v("MULTIPLY_ADD", l2, P("Tex 2 Scale"), P("Tex 2 Offset"), label="layer 2 UV")
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    mx = b.evaluate(G["Parallax V2 Maps"], [("Layer 1 UV", "VECTOR", l1), ("Layer 2 UV", "VECTOR", l2), ("Mask UV", "VECTOR", uv0)],
                    list(PARV2_MAPS), "parallax maps")
    b.new_frame("Colour and weight: (layer 1 + layer 2) tint x (1 - smooth(uv.y range) cull darken); w = blend cull (x mask R)",
                rows=8, color=(0.25, 0.2, 0.15))
    col = b.v("MULTIPLY", b.v("ADD", mx["Layer 1"], mx["Layer 2"]), P("Tint"), label="universe")
    rx, ry, _ = b.sepxyz(P("Mask Range"))
    _, uy, _ = b.sepxyz(uvp)
    um = smooth01(b, b.sat(b.m("DIVIDE", b.m("SUBTRACT", uy, rx), b.m("MAXIMUM", b.m("SUBTRACT", ry, rx), 1e-5))))
    dark = b.m("SUBTRACT", 1.0, b.m("MULTIPLY", b.m("MULTIPLY", um, cull), b.sat(P("Darken"))), label="darken")
    col = b.v("SCALE", col, scale=dark)
    w = b.m("MULTIPLY", b.sat(P("Blend")), cull)
    w = b.m("MULTIPLY", w, b.switch("FLOAT", P("Mask"), 1.0, b.sat(b.sep(mx["Mask"])[0]), "Mask"), label="w")
    ci, co, cur = le_chain(b, G, "Parallax V2", "parallax v2")
    new = {"Color": b.mixc(w, cur["Color"], col, "lit"), "Shadow Color": b.mixc(w, cur["Shadow Color"], col, "shadow")}
    le_finish(b, g, go, G, "Parallax V2", co, cur, new)
    finish(g, go, b)


TWINKLE = [(n, t, d) for n, t, d, k in TWINKLE_SPEC]


def star_twinkle_group():
    g, gi, go, b = start("GI Star Twinkle")
    sock(g, "Star Twinkle", IN, BO, False)
    sock(g, "Twinkle Maps", IN, CL)
    sock(g, "Vertex Color", IN, C, WHITE)
    sock(g, "Vertex Alpha", IN, F, 1.0)
    for n, t, d in TWINKLE:
        sock(g, n, IN, SOCK[t], d)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    G = gi.outputs
    b.new_frame("Screen UV (x * 16/9); noise = strength (noise[channel] + offset) at screen x noise ST + frac(t scroll); star at "
                "screen x ST + frac(t scroll) + noise", rows=8, color=(0.2, 0.2, 0.2))
    t = fx_time(b)
    wx, wy, _ = b.sepxyz(b.new("ShaderNodeTexCoord").outputs["Window"])
    scr = b.xyz(b.m("MULTIPLY", wx, 1.7778), wy, 0.0)
    nuv = b.v("ADD", b.v("MULTIPLY_ADD", scr, G["Twinkle Noise Scale"], G["Twinkle Noise Offset UV"]),
              b.v("FRACTION", b.v("SCALE", G["Twinkle Noise Scroll"], scale=t)), label="noise UV")
    nm = b.evaluate(G["Twinkle Maps"], [("Noise UV", "VECTOR", nuv), ("Star UV", "VECTOR", nuv)], list(TWINKLE_MAPS), "noise map")
    n = b.m("MULTIPLY", b.m("ADD", channel(b, nm["Noise"], nm["Noise Alpha"], G["Twinkle Noise Channel"]), G["Twinkle Noise Offset"]),
            G["Twinkle Noise Strength"], label="noise")
    suv = b.v("ADD", b.v("ADD", b.v("MULTIPLY_ADD", scr, G["Twinkle Scale"], G["Twinkle Offset"]),
                         b.v("FRACTION", b.v("SCALE", G["Twinkle Scroll"], scale=t))), b.xyz(n, n, 0.0), label="star UV")
    sm = b.evaluate(G["Twinkle Maps"], [("Noise UV", "VECTOR", nuv), ("Star UV", "VECTOR", suv)], list(TWINKLE_MAPS), "star map")
    b.new_frame("Stars: s = intensity sat(star[channel] x vertex colour channel (0 = off)); added to lit and shadow colours, emission "
                "alpha = max(e, sat(s))", rows=6, color=(0.22, 0.15, 0.2))
    vr, vg, vb = b.sep(G["Vertex Color"])
    vcm = b.index_switch("FLOAT", b.m("MINIMUM", G["Twinkle VC Channel"], 4.0), [1.0, vr, vg, vb, G["Vertex Alpha"]], "VC channel")
    s = b.m("MULTIPLY", b.sat(b.m("MULTIPLY", channel(b, sm["Star"], sm["Star Alpha"], G["Twinkle Channel"]), vcm)),
            G["Twinkle Intensity"], label="stars")
    add = b.v("SCALE", G["Twinkle Color"], scale=s)
    ci, co, cur = le_chain(b, G, "Star Twinkle", "star twinkle")
    new = {"Color": b.v("ADD", cur["Color"], add), "Shadow Color": b.v("ADD", cur["Shadow Color"], add),
           "Emission Alpha": b.m("MAXIMUM", cur["Emission Alpha"], b.sat(s))}
    le_finish(b, g, go, G, "Star Twinkle", co, cur, new)
    finish(g, go, b)


UHAND = [(n, t, d) for n, t, d, k in UHAND_SPEC]


def uber_hand_group():
    g, gi, go, b = start("GI Uber Hand Effect")
    sock(g, "Hand Effect", IN, BO, False)
    sock(g, "Hand Effect Maps", IN, CL)
    sock(g, "Main Alpha", IN, F, 1.0)
    for n, t, d in UHAND:
        sock(g, n, IN, SOCK[t], d)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    sock(g, "Keep", OUT, F)
    G = gi.outputs
    b.new_frame("ENABLE_HAND_EFFECT_ON UVs: layer k at uvE x tiling.xy + tiling.zw + frac(t speed); mask at uvE x ST + "
                "(frac(t speed U), 0); uvE = TEXCOORD2 (Hand UV Set)", rows=8, color=(0.2, 0.2, 0.2))
    t = fx_time(b)
    uve = uv_set(b, G["Hand UV Set"], 3, "effect UV")
    ins = [("Tex %d UV" % k, "VECTOR", b.v("ADD", b.v("MULTIPLY_ADD", uve, G["Hand Layer %d Scale" % k], G["Hand Layer %d Offset" % k]),
                                             b.v("FRACTION", b.v("SCALE", G["Hand Layer %d Speed" % k], scale=t)),
                                             label="layer %d UV" % k)) for k in range(1, 6)]
    ins.append(("Mask UV", "VECTOR", b.v("ADD", b.v("MULTIPLY_ADD", uve, G["Hand Mask Scale"], G["Hand Mask Offset"]),
                                         b.xyz(b.m("FRACT", b.m("MULTIPLY", t, G["Hand Mask Speed U"])), 0.0, 0.0), label="mask UV")))
    mx = b.evaluate(G["Hand Effect Maps"], ins, list(HAND_MAPS), "hand maps")
    T = {k: b.sep(mx["Tex %d" % k]) for k in range(1, 6)}
    E = {k: G["Hand Layer %d" % k] for k in range(1, 6)}
    R = {k: b.m("MULTIPLY", T[k][0], E[k]) for k in range(1, 4)}
    GG = {k: b.m("MULTIPLY", T[k][1], E[k]) for k in range(1, 4)}
    A = {k: b.m("MULTIPLY", mx["Tex %d Alpha" % k], E[k]) for k in range(1, 4)}
    mr, mg, mb = b.sep(mx["Mask"])
    b.new_frame("Cut: p = L4.b L5.b; top = p >= top mask; line = top - (p >= top line); a = (L1.a L2.a + M.r L3.a) x "
                "(uv0.x >= down) x top; s = smoothstep(sat((a - clip) / smooth))", rows=8, color=(0.15, 0.2, 0.25))
    p = b.m("MULTIPLY", b.m("MULTIPLY", T[4][2], E[4]), b.m("MULTIPLY", T[5][2], E[5]), label="p")
    top = ge(b, p, G["Hand Top Mask Range"], "top")
    tline = b.m("SUBTRACT", top, ge(b, p, G["Hand Top Line Range"]), label="top line")
    u0x, _, _ = b.sepxyz(b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"])
    base = b.m("ADD", b.m("MULTIPLY", A[1], A[2]), b.m("MULTIPLY", mr, A[3]))
    a = b.m("MULTIPLY", b.m("MULTIPLY", base, ge(b, u0x, G["Hand Down Mask Range"])), top, label="a")
    s = smooth01(b, b.sat(b.m("DIVIDE", b.m("SUBTRACT", a, G["Hand Edge Clip"]), b.m("MAXIMUM", G["Hand Edge Smoothness"], 1e-5))))
    b.new_frame("Line: lw = sat(max(max(L1.g, L2.g, L3.g, M.g) - (L1.r L2.r + M.b L3.r), s x line)); alpha = sat(I s "
                "uvE.y^power x scale) x main alpha; keep alpha >= .001 or main alpha <= .001", rows=8, color=(0.22, 0.15, 0.2))
    lm = b.m("SUBTRACT", b.m("MAXIMUM", b.m("MAXIMUM", GG[1], GG[2]), b.m("MAXIMUM", GG[3], mg)),
             b.m("ADD", b.m("MULTIPLY", R[1], R[2]), b.m("MULTIPLY", mb, R[3])), label="line mask")
    lw = b.sat(b.m("MAXIMUM", lm, b.m("MULTIPLY", s, tline)))
    _, uy, _ = b.sepxyz(uve)
    grad = b.m("MULTIPLY", b.m("POWER", b.m("MAXIMUM", uy, 1e-4), G["Hand Gradient Power"]), G["Hand Gradient Scale"], label="gradient")
    alpha = b.m("MULTIPLY", b.sat(b.m("MULTIPLY", G["Hand Intensity"], b.m("MULTIPLY", s, grad))), G["Main Alpha"], label="alpha")
    keep = b.m("MAXIMUM", ge(b, alpha, 0.001), b.m("LESS_THAN", G["Main Alpha"], 0.001), label="keep (main alpha 0 kept)")
    b.new_frame("Colour: + line colour x lw x brightness x alpha x line emission on lit and shadow; emission alpha = "
                "max(e, sat(lw alpha) x (line emission > 0))", rows=6, color=(0.25, 0.15, 0.12))
    k = b.m("MULTIPLY", b.m("MULTIPLY", lw, G["Hand Line Brightness"]), b.m("MULTIPLY", alpha, G["Hand Line Emission"]))
    add = b.v("SCALE", G["Hand Line Color"], scale=k)
    ea = b.m("MULTIPLY", b.sat(b.m("MULTIPLY", lw, alpha)), ge(b, G["Hand Line Emission"], 1e-4))
    ci, co, cur = le_chain(b, G, "Hand Effect", "hand effect")
    new = {"Color": b.v("ADD", cur["Color"], add), "Shadow Color": b.v("ADD", cur["Shadow Color"], add),
           "Emission Alpha": b.m("MAXIMUM", cur["Emission Alpha"], ea)}
    le_finish(b, g, go, G, "Hand Effect", co, cur, new)
    link(g, b.switch("FLOAT", G["Hand Effect"], 1.0, keep, "Hand Effect"), "Keep", go)
    finish(g, go, b)


SPARKLE = [(n, t, d) for n, t, d, k in SPARKLE_SPEC]


def sparkle_hash4(b, sx, sy):
    o = b.group("GI Sparkle Hash", "hash", X=sx, Y=sy).outputs
    return [o["Hash %d" % i] for i in range(1, 5)]


def sparkle_hash_nodes(b, sx, sy):
    p = [b.m("FRACT", b.m("MULTIPLY", s, k)) for s, k in ((sx, 0.0973), (sy, 0.103), (sx, 0.1031), (sy, 0.0973))]
    d = None
    for a, c in ((2, 3), (1, 0), (0, 2), (3, 1)):
        t = b.m("MULTIPLY", p[a], b.m("ADD", p[c], 33.33))
        d = t if d is None else b.m("ADD", d, t)
    x, y, z, w = (b.m("ADD", v, d) for v in p)
    return [b.m("FRACT", b.m("MULTIPLY_ADD", s, k, b.m("MULTIPLY", u, v)), label="hash %d" % i)
            for i, (s, k, u, v) in enumerate(((x, 0.618309915, z, y), (y, 0.618309915, z, w), (z, 0.618309915, x, y),
                                               (w, 0.525, x, w)))]


def sparkle_offset(b, cx, cy, add=0.1):
    qx, qy = (b.m("ADD", cx, add), b.m("ADD", cy, add)) if add else (cx, cy)
    q = [b.m("FRACT", b.m("MULTIPLY", s, k)) for s, k in ((qx, 0.1031), (qy, 0.103), (qx, 0.0973), (qy, 0.0973))]
    d = None
    for a, c in ((0, 3), (1, 2), (2, 0), (3, 1)):
        t = b.m("MULTIPLY", q[a], b.m("ADD", q[c], 33.33))
        d = t if d is None else b.m("ADD", d, t)
    q0, q1, q2 = (b.m("ADD", q[i], d) for i in range(3))
    ab = b.m("MULTIPLY", q0, q1)
    return [b.m("MULTIPLY_ADD", b.m("FRACT", b.m("MULTIPLY_ADD", s, 0.618309915, ab)), 2.0, -1.0, label=lbl)
            for s, lbl in ((q2, "offset x"), (q1, "offset y"))]


def sparkle_dot_nodes(b, G, fx, fy, h, cx, cy, lo, size, t, cam, label):
    clamp = G["Sparkle Center Clamp"]
    c = [b.switch("FLOAT", clamp, v, b.m("MINIMUM", b.m("MAXIMUM", v, lo), 0.75), "Clamp") for v in (cx, cy)]
    dx, dy = b.m("SUBTRACT", fx, c[0]), b.m("SUBTRACT", fy, c[1])
    rr = b.m("MULTIPLY", size, b.m("ADD", h[2], 0.5))
    s = b.sat(b.m("DIVIDE", b.m("SUBTRACT", rr, b.m("MULTIPLY_ADD", dx, dx, b.m("MULTIPLY", dy, dy))), b.m("ADD", rr, 1e-5)))
    dn = G["Sparkle Density"]
    ph = b.m("ADD", b.m("DIVIDE", b.m("SUBTRACT", 1.0, h[3]), b.m("MAXIMUM", dn, 1e-4)), cam)
    w = b.m("SINE", b.m("MULTIPLY_ADD", ph, 6.28318548, b.m("MULTIPLY", t, G["Sparkle Frequency"])))
    w = b.m("POWER", b.m("MAXIMUM", w, 0.0), G["Sparkle Fade Softness"])
    return b.m("MULTIPLY", b.m("MULTIPLY", s, w), ge(b, h[3], b.m("SUBTRACT", 1.0, dn)), label=label)


def sparkle_hash_group():
    g, gi, go, b = start("GI Sparkle Hash")
    sock(g, "X", IN, F, 0.0)
    sock(g, "Y", IN, F, 0.0)
    for i in range(1, 5):
        sock(g, "Hash %d" % i, OUT, F)
    b.new_frame("Hash", rows=8, color=(0.2, 0.2, 0.2))
    for i, v in enumerate(sparkle_hash_nodes(b, gi.outputs["X"], gi.outputs["Y"])):
        link(g, v, "Hash %d" % (i + 1), go)
    finish(g, go, b, barrier=False)


SPARKLE_DOT = ("Sparkle Density", "Sparkle Frequency", "Sparkle Fade Softness")
SPARKLE_DOT_IN = ("Cell X", "Cell Y", "Hash 3", "Hash 4", "Center X", "Center Y", "Lowest", "Size", "Time", "Camera Phase")


def sparkle_dot_group():
    g, gi, go, b = start("GI Sparkle Dot")
    for n in SPARKLE_DOT_IN + SPARKLE_DOT:
        sock(g, n, IN, F, 0.0)
    sock(g, "Sparkle Center Clamp", IN, BO, False)
    sock(g, "Dot", OUT, F)
    G = gi.outputs
    b.new_frame("Dot", rows=8, color=(0.15, 0.2, 0.25))
    v = sparkle_dot_nodes(b, G, G["Cell X"], G["Cell Y"], (None, None, G["Hash 3"], G["Hash 4"]), G["Center X"], G["Center Y"], G["Lowest"],
                          G["Size"], G["Time"], G["Camera Phase"], "dot")
    link(g, v, "Dot", go)
    finish(g, go, b, barrier=False)


def sparkle_dot(b, G, fx, fy, h, cx, cy, lo, size, t, cam, label):
    n = b.group("GI Sparkle Dot", label)
    for k, v in zip(SPARKLE_DOT_IN, (fx, fy, h[2], h[3], cx, cy, lo, size, t, cam)):
        b.put(n.inputs[k], v)
    for k in SPARKLE_DOT + ("Sparkle Center Clamp",):
        b.put(n.inputs[k], G[k])
    return n.outputs["Dot"]


def sparkle_group():
    g, gi, go, b = start("GI Sparkle")
    sock(g, "Sparkle", IN, BO, False)
    for n, t, d in SPARKLE:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Normal Map", IN, C, (0.5, 0.5, 1.0, 1.0))
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    G = gi.outputs
    b.new_frame("Cells: k = sat(sat(camera distance / max distance) / far near); tiling = lerp(T (2 - near), T (2 - far), k); size = "
                "lerp(near, far, k) x size; p = uv (UV set) x tiling", rows=8, color=(0.2, 0.2, 0.2))
    t = fx_time(b)
    camd = b.new("ShaderNodeCameraData")
    dist = camd.outputs["View Distance"]
    b.new_frame("Camera phase: camera position = P + incoming x view distance; world form = length(Unity camera x (s, s, 1)) "
                "(NewShining / crystal), else length(camera - object origin) (Stockings); added to every dot's phase",
                rows=8, color=(0.2, 0.2, 0.2))
    geo = b.new("ShaderNodeNewGeometry")
    cpos = b.v("ADD", geo.outputs["Position"], b.v("SCALE", geo.outputs["Incoming"], scale=dist), label="camera position")
    ux_, uy_, uz_ = b.sepxyz(unity_axes(b, cpos))
    sc = G["Sparkle Camera Scale"]
    wlen = b.v("LENGTH", b.xyz(b.m("MULTIPLY", ux_, sc), b.m("MULTIPLY", uy_, sc), uz_, "camera x (s, s, 1)"))
    olen = b.v("LENGTH", b.v("SUBTRACT", cpos, b.new("ShaderNodeObjectInfo").outputs["Location"]), label="camera to object")
    cam = b.switch("FLOAT", G["Sparkle Camera World"], olen, wlen, "Camera World")
    k = b.sat(b.m("DIVIDE", b.sat(b.m("DIVIDE", dist, b.m("MAXIMUM", G["Sparkle Max Distance"], 1e-4))),
                  b.m("MAXIMUM", G["Sparkle Far Near"], 1e-4)))
    tn = b.m("MULTIPLY", G["Sparkle Tiling"], b.m("SUBTRACT", 2.0, G["Sparkle Size Near"]))
    tf = b.m("MULTIPLY", G["Sparkle Tiling"], b.m("SUBTRACT", 2.0, G["Sparkle Size Far"]))
    tile = b.m("MULTIPLY_ADD", k, b.m("SUBTRACT", tf, tn), tn, label="tiling")
    sn = b.m("MULTIPLY", G["Sparkle Size Near"], G["Sparkle Size"])
    sf = b.m("MULTIPLY", G["Sparkle Size Far"], G["Sparkle Size"])
    size = b.m("MULTIPLY_ADD", k, b.m("SUBTRACT", sf, sn), sn, label="size")
    uv = uv_set(b, b.m("MINIMUM", b.m("MAXIMUM", G["Sparkle UV Set"], 0.0), 2.0), 3, "sparkle UV")
    ux, uy, _ = b.sepxyz(uv)
    px, py = b.m("MULTIPLY", ux, tile), b.m("MULTIPLY", uy, tile)
    cx, cy = b.m("FLOOR", px, label="cell x"), b.m("FLOOR", py, label="cell y")
    fx, fy = b.m("FRACT", px), b.m("FRACT", py)
    b.new_frame("Two dots per cell: dot 1 hashed at cell + .5, center .5 + h.xy (clamp <= .75); dot 2 at cell + offset (hash of cell "
                "+ .1, x 2 - 1), center offset + h.xy (clamp 0.25 to 0.75); radius size (h.z + .5); s = sat((r - d^2) / r) x max(0, sin(2 pi "
                "(1 - h.w) / density + t freq))^fade x (h.w >= 1 - density)", rows=12, color=(0.15, 0.2, 0.25))
    h1 = sparkle_hash4(b, b.m("ADD", cx, 0.5), b.m("ADD", cy, 0.5))
    ox, oy = sparkle_offset(b, cx, cy)
    h2 = sparkle_hash4(b, b.m("ADD", cx, ox), b.m("ADD", cy, oy))
    s1 = sparkle_dot(b, G, fx, fy, h1, b.m("ADD", h1[0], 0.5), b.m("ADD", h1[1], 0.5), -1e9, size, t, cam, "dot 1")
    s2 = sparkle_dot(b, G, fx, fy, h2, b.m("ADD", ox, h2[0]), b.m("ADD", oy, h2[1]), 0.25, size, t, cam, "dot 2")
    b.new_frame("Colour: (s1 h1.xyz + s2 h2.xyz) x colour x intensity, lerp to luminance x colour by colour blend; added to lit and "
                "shadow colours, emission alpha = max(e, sat(emission x max(rgb)))", rows=8, color=(0.22, 0.15, 0.2))
    col = b.v("ADD", b.v("SCALE", b.xyz(h1[0], h1[1], h1[2]), scale=s1), b.v("SCALE", b.xyz(h2[0], h2[1], h2[2]), scale=s2))
    col = b.v("MULTIPLY", col, b.v("SCALE", G["Sparkle Color"], scale=G["Sparkle Intensity"]), label="sparkles")
    lum = b.v("DOT_PRODUCT", col, (0.2125, 0.7154, 0.0721))
    col = b.mixv(G["Sparkle Color Blend"], col, b.v("SCALE", G["Sparkle Color"], scale=lum), "colour blend")
    msk = b.switch("FLOAT", G["Sparkle Not Use Mask"], b.sep(G["Normal Map"], "normal map B")[2], 1.0, "Not Use Mask")
    col = b.v("SCALE", col, scale=msk, label="x mask (normal map B)")
    r, gg, bb = b.sepxyz(col)
    em = b.sat(b.m("MULTIPLY", G["Sparkle Emission"], b.m("MAXIMUM", r, b.m("MAXIMUM", gg, bb))))
    ci, co, cur = le_chain(b, G, "Sparkle", "sparkle")
    new = {"Color": b.v("ADD", cur["Color"], col), "Shadow Color": b.v("ADD", cur["Shadow Color"], col),
           "Emission Alpha": b.m("MAXIMUM", cur["Emission Alpha"], em)}
    le_finish(b, g, go, G, "Sparkle", co, cur, new)
    finish(g, go, b)


DEYEB = [("VX", "FLOAT"), ("VY", "FLOAT"), ("VZ", "FLOAT"), ("U", "FLOAT"), ("W", "FLOAT"), ("Mask", "FLOAT"), ("Masks", "RGBA")]
DEYE_STARS = [(n, t, d) for n, t, d, k in DEYE_STAR if n not in ("On", "Not Use Mask")]


def depth_eye_height_group():
    g, gi, go, b = start("GI Depth Eye Height")
    sock(g, "Point", IN, V)
    sock(g, "Offset", IN, V)
    for n, d in (("Depth Min", 0.0), ("Depth Max", 1.0), ("Depth Power", 2.0)):
        sock(g, n, IN, F, d)
    sock(g, "Height", OUT, F)
    G = gi.outputs
    b.new_frame("Depth Of The Eye", rows=8, color=(0.15, 0.2, 0.25))
    px, py, _ = b.sepxyz(G["Point"])
    ax, ay, _ = b.sepxyz(G["Offset"])
    zx, zy = b.m("ADD", px, ax), b.m("ADD", py, ay)
    d = b.m("MULTIPLY_ADD", ax, px, b.m("MULTIPLY_ADD", ay, py, 1.0))
    k = b.m("SUBTRACT", b.m("MULTIPLY", ay, px), b.m("MULTIPLY", ax, py))
    den = b.m("MAXIMUM", b.m("MULTIPLY_ADD", d, d, b.m("MULTIPLY", k, k)), 1e-6)
    x = b.m("MINIMUM", b.m("DIVIDE", b.m("MULTIPLY_ADD", zx, zx, b.m("MULTIPLY", zy, zy)), den), 1.0, label="moved radius squared")
    x = b.m("POWER", b.m("MAXIMUM", x, 1e-6), b.m("MULTIPLY", G["Depth Power"], 0.5))
    link(g, b.mixf(x, G["Depth Max"], G["Depth Min"], "height"), "Height", go)
    finish(g, go, b, barrier=False)


def depth_eye_iris_group():
    g, gi, go, b = start("GI Depth Eye Iris")
    sock(g, "Depth Eye Maps", IN, CL)
    sock(g, "Light Dir", IN, V, (0.0, 0.0, 1.0))
    for n, t, d in DEYE:
        if " Stars " not in n:
            sock(g, n, IN, SOCK[t], d)
    sock(g, "Color", OUT, C)
    sock(g, "Eye", OUT, BU)
    sock(g, "Blend", OUT, F)
    G = {k.name.replace("Depth Eye ", ""): k for k in gi.outputs}

    def vxy(v):
        x, y, _ = b.sepxyz(v)
        return x, y

    b.new_frame("View In Eye Space", rows=9, color=(0.2, 0.15, 0.12))
    geo = b.new("ShaderNodeNewGeometry")
    N, inc = geo.outputs["Normal"], geo.outputs["Incoming"]
    hu = b.attr("gi_head_up", "OBJECT").outputs["Vector"]
    hu = b.mixv(b.m("GREATER_THAN", b.v("LENGTH", hu), 0.5), (0.0, 0.0, 1.0), hu, "head up")
    B_ = b.v("NORMALIZE", b.v("SUBTRACT", hu, b.v("SCALE", N, scale=b.v("DOT_PRODUCT", hu, N))), label="eye up")
    side = b.v("CROSS_PRODUCT", B_, N)
    tg = b.new("ShaderNodeTangent", "UV0 tangent", direction_type="UV_MAP", uv_map="UV0").outputs["Tangent"]
    sg = b.m("MULTIPLY_ADD", b.m("GREATER_THAN", b.v("DOT_PRODUCT", side, tg), 0.0), 2.0, -1.0, label="mirrored eye")
    T = b.v("SCALE", side, scale=sg, label="eye side")
    vx, vy, vz = b.v("DOT_PRODUCT", inc, T), b.v("DOT_PRODUCT", inc, B_), b.m("MAXIMUM", b.v("DOT_PRODUCT", inc, N), 0.02)
    b.new_frame("Disc", rows=9, color=(0.22, 0.15, 0.2))
    u0, w0 = vxy(b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"])
    u2, w2 = vxy(uv_set(b, G["UV Set"], 3, "disc UV"))
    cx, cy = vxy(G["Disc Center"])
    R = b.m("MAXIMUM", G["Disc Radius"], 1e-4)
    r2 = b.m("MULTIPLY", R, R)
    du, dw = b.m("SUBTRACT", u2, cx), b.m("SUBTRACT", w2, cy)
    rr = b.m("DIVIDE", b.m("MULTIPLY_ADD", du, du, b.m("MULTIPLY", dw, dw)), r2, label="radius squared")

    def disc(f, tag):
        x = b.sat(b.m("DIVIDE", b.m("ADD", b.m("SUBTRACT", rr, 1.0), f), b.m("MAXIMUM", f, 1e-4)))
        return b.m("SUBTRACT", 1.0, b.smooth01(x), label=tag)

    mask, blend = disc(0.02, "hard disc"), disc(G["Disc Feather"], "soft disc")
    b.new_frame("Depth Offset", rows=6, color=(0.2, 0.2, 0.2))

    def limit(v):
        return b.v("SCALE", v, scale=b.m("MINIMUM", b.m("DIVIDE", 0.99, b.m("MAXIMUM", b.v("LENGTH", v), 1e-5)), 1.0))

    off = b.switch("VECTOR", G["Offset On"], (0.0, 0.0, 0.0), b.v("MULTIPLY", G["Offset"], (1.0, 1.0, 0.0)), "Offset On")
    a1, a2 = limit(off), limit(b.v("SCALE", off, scale=G["Offset Bend"]))
    b.new_frame("Find The Iris Depth", rows=9, color=(0.15, 0.2, 0.25))
    k = b.m("DIVIDE", b.m("MULTIPLY", G["Parallax Scale"], mask), b.m("MULTIPLY", vz, R))
    p0 = b.xyz(b.m("DIVIDE", du, R), b.m("DIVIDE", dw, R), 0.0, "point in the disc")
    ray = b.xyz(b.m("MULTIPLY", vx, k), b.m("MULTIPLY", vy, k), 0.0, "ray")

    def below(t):
        h = b.group("GI Depth Eye Height", "height", Point=b.v("SUBTRACT", p0, b.v("SCALE", ray, scale=t)), Offset=a1)
        for n in ("Depth Min", "Depth Max", "Depth Power"):
            b.put(h.inputs[n], G[n])
        return b.m("LESS_THAN", t, h.outputs["Height"], label="still above")

    ri, ro = b.repeat([("Depth", "FLOAT", 0.0), ("Run", "FLOAT", 1.0)], 16, "steps")
    t = b.m("ADD", ri.outputs["Depth"], 0.0625)
    run = b.m("MULTIPLY", ri.outputs["Run"], below(t), label="keep going")
    b.put(ro.inputs["Depth"], b.mixf(run, ri.outputs["Depth"], t))
    b.put(ro.inputs["Run"], run)
    b.new_frame("Refine The Depth", rows=9, color=(0.15, 0.2, 0.25))
    si, so = b.repeat([("Depth", "FLOAT", ro.outputs["Depth"]), ("Step", "FLOAT", 0.03125)], 4, "halving")
    t = b.m("ADD", si.outputs["Depth"], si.outputs["Step"])
    b.put(so.inputs["Depth"], b.mixf(below(t), si.outputs["Depth"], t))
    b.put(so.inputs["Step"], b.m("MULTIPLY", si.outputs["Step"], 0.5))
    p = b.v("SUBTRACT", p0, b.v("SCALE", ray, scale=b.m("ADD", so.outputs["Depth"], so.outputs["Step"])), label="point on the iris")
    b.new_frame("Bend Around The Offset", rows=8, color=(0.2, 0.2, 0.2))
    px, py = vxy(p)
    ax, ay = vxy(a2)
    zx, zy = b.m("ADD", px, ax), b.m("ADD", py, ay)
    d = b.m("MULTIPLY_ADD", ax, px, b.m("MULTIPLY_ADD", ay, py, 1.0))
    q = b.m("SUBTRACT", b.m("MULTIPLY", ay, px), b.m("MULTIPLY", ax, py))
    den = b.m("MAXIMUM", b.m("MULTIPLY_ADD", d, d, b.m("MULTIPLY", q, q)), 1e-6)
    mx = b.m("DIVIDE", b.m("MULTIPLY_ADD", zx, d, b.m("MULTIPLY", zy, q)), den)
    my = b.m("DIVIDE", b.m("SUBTRACT", b.m("MULTIPLY", zy, d), b.m("MULTIPLY", zx, q)), den)
    iuv = b.v("MULTIPLY_ADD", b.v("SCALE", b.xyz(mx, my, 0.0), scale=R), G["Iris Scale"], G["Iris Center"], label="iris UV")
    b.new_frame("Streak UV", rows=7, color=(0.2, 0.22, 0.12))
    sk = b.m("DIVIDE", b.m("MULTIPLY", G["Streaks Parallax"], mask), vz)
    suv = b.xyz(b.m("SUBTRACT", b.m("SUBTRACT", u0, cx), b.m("MULTIPLY", vx, sk)),
                b.m("SUBTRACT", b.m("SUBTRACT", w0, cy), b.m("MULTIPLY", vy, sk)), 0.0)
    suv = b.v("MULTIPLY_ADD", suv, G["Iris Scale"], G["Iris Center"])
    suv = b.v("ADD", suv, b.v("SCALE", G["Streaks Scroll"], scale=fx_time(b)), label="streak UV")
    mp = b.evaluate(G["Maps"], [("Iris UV", "VECTOR", iuv), ("Streak UV", "VECTOR", suv)], list(DEYE_MAPS), "eye maps")
    iris = mp["Iris"]
    b.new_frame("Light Streaks", rows=8, color=(0.2, 0.22, 0.12))
    w = b.m("MULTIPLY", b.m("MULTIPLY", b.sep(mp["Streaks"], "streak map")[0], G["Streaks Intensity"]), mask, label="streak")
    s = b.powc(b.v("MINIMUM", b.v("MAXIMUM", iris, (0.0, 0.0, 0.0)), (1.0, 1.0, 1.0)), 1 / 2.4)
    s = b.v("MAXIMUM", b.v("MULTIPLY_ADD", s, (1.055, 1.055, 1.055), (-0.055, -0.055, -0.055)), (0.0, 0.0, 0.0))
    s = b.v("MINIMUM", b.v("SCALE", s, scale=2.0), (1.0, 1.0, 1.0), label="overlay with white")
    y = b.v("MULTIPLY_ADD", s, (0.305306017,) * 3, (0.682171106,) * 3)
    y = b.v("MULTIPLY", s, b.v("MULTIPLY_ADD", s, y, (0.0125228781,) * 3))
    col = b.switch("RGBA", G["Streaks On"], iris, b.mixc(w, iris, y, "streaks"), "Streaks On")
    b.new_frame("Caustic", rows=11, color=(0.25, 0.25, 0.12))
    Ld = b.v("NORMALIZE", b.v("ADD", G["Light Dir"], G["Caustic Offset"]))
    ln = b.v("DOT_PRODUCT", Ld, N)
    ccx, ccy = vxy(G["Caustic Center"])
    cd = b.v("NORMALIZE", b.xyz(b.m("SUBTRACT", b.m("MULTIPLY_ADD", px, R, cx), ccx), b.m("SUBTRACT", b.m("MULTIPLY_ADD", py, R, cy), ccy), 0.0))
    ll = b.v("NORMALIZE", b.xyz(b.m("MULTIPLY", b.v("DOT_PRODUCT", Ld, T), -1.0), b.m("MULTIPLY", b.v("DOT_PRODUCT", Ld, B_), -1.0), 0.0))
    fa = b.m("POWER", b.sat(b.v("DOT_PRODUCT", cd, ll)), G["Caustic Sharpness"])
    fw = G["Caustic Front Back"]
    fb = b.smooth01(b.sat(b.m("DIVIDE", b.m("ADD", ln, fw), b.m("MAXIMUM", b.m("MULTIPLY", fw, 2.0), 1e-4))))
    fa = b.m("MULTIPLY", fa, b.m("MULTIPLY", fb, b.m("POWER", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, b.m("ABSOLUTE", ln)), 1e-5), G["Caustic Angle"])))
    ca = b.m("MAXIMUM", b.m("MULTIPLY", G["Caustic Intensity"], b.mixf(G["Caustic Light"], 1.0, fa)),
             b.m("MULTIPLY", G["Caustic Back Min"], b.m("SUBTRACT", 1.0, fb)))
    ca = b.m("MULTIPLY", ca, mp["Iris Alpha"], label="caustic")
    col = b.v("ADD", col, b.v("SCALE", G["Caustic Tint"], scale=ca))
    b.new_frame("Eye Bundle", rows=4, color=(0.2, 0.2, 0.2))
    link(g, col, "Color", go)
    link(g, blend, "Blend", go)
    link(g, b.bundle([("VX", "FLOAT", vx), ("VY", "FLOAT", vy), ("VZ", "FLOAT", vz), ("U", "FLOAT", b.m("SUBTRACT", u0, cx)),
                      ("W", "FLOAT", b.m("SUBTRACT", w0, cy)), ("Mask", "FLOAT", mask), ("Masks", "RGBA", mp["Star Masks"])], "Eye"), "Eye", go)
    finish(g, go, b)


def depth_eye_cells_group():
    g, gi, go, b = start("GI Depth Eye Cells")
    sock(g, "UV", IN, V)
    sock(g, "Seed 1", IN, V)
    sock(g, "Seed 2", IN, V)
    for n in ("Size", "Density", "Frequency", "Time", "Camera Phase"):
        sock(g, n, IN, F, 0.0)
    sock(g, "Center Clamp", IN, BO, False)
    sock(g, "Color", OUT, C)
    G = gi.outputs
    b.new_frame("Cells", rows=6, color=(0.2, 0.2, 0.2))
    u, v, _ = b.sepxyz(G["UV"])
    cx, cy = b.m("FLOOR", u, label="cell x"), b.m("FLOOR", v, label="cell y")
    fx, fy = b.m("SUBTRACT", u, cx), b.m("SUBTRACT", v, cy)
    gs = {"Sparkle Density": G["Density"], "Sparkle Frequency": G["Frequency"], "Sparkle Fade Softness": 1.0,
          "Sparkle Center Clamp": G["Center Clamp"]}
    out = []
    for i, (mul, add) in enumerate(((0.3, 0.5), (1.0, 0.0)), 1):
        b.new_frame("Star %d" % i, rows=8, color=(0.15, 0.2, 0.25))
        sx, sy, _ = b.sepxyz(G["Seed %d" % i])
        ox, oy = sparkle_offset(b, b.m("ADD", cx, sx), b.m("ADD", cy, sy), 0.0)
        ox, oy = b.m("MULTIPLY_ADD", ox, mul, add), b.m("MULTIPLY_ADD", oy, mul, add)
        h = sparkle_hash4(b, b.m("ADD", cx, ox), b.m("ADD", cy, oy))
        s = sparkle_dot(b, gs, fx, fy, h, b.m("ADD", ox, h[0]), b.m("ADD", oy, h[1]), 0.25, G["Size"], G["Time"], G["Camera Phase"], "star %d" % i)
        out.append(b.v("SCALE", b.xyz(h[0], h[1], h[2]), scale=s))
    link(g, b.v("ADD", *out), "Color", go)
    finish(g, go, b, barrier=False)


def depth_eye_stars_group():
    g, gi, go, b = start("GI Depth Eye Stars")
    sock(g, "Eye", IN, BU)
    sock(g, "Mask", IN, F, 1.0)
    for n, d in (("Depth Min", 0.0), ("Depth Max", 1.0), ("Parallax Scale", 0.2)):
        sock(g, n, IN, F, d)
    sock(g, "Iris Center", IN, V, (0.5, 0.5, 0.0))
    sock(g, "Iris Scale", IN, V, (1.0, 1.0, 0.0))
    for n, t, d in DEYE_STARS:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Color", OUT, C)
    G = gi.outputs
    b.new_frame("Size By Distance", rows=8, color=(0.2, 0.2, 0.2))
    E = b.unbundle(G["Eye"], DEYEB, "Eye")
    geo = b.new("ShaderNodeNewGeometry")
    dist = b.new("ShaderNodeCameraData").outputs["View Distance"]
    k = b.sat(b.m("DIVIDE", b.sat(b.m("DIVIDE", dist, b.m("MAXIMUM", G["Max Distance"], 1e-4))), b.m("MAXIMUM", G["Far Near"], 1e-4)), )
    tile = b.m("MULTIPLY", G["Tiling"], b.m("SUBTRACT", 2.0, b.mixf(k, G["Size Near"], G["Size Far"])), label="tiling")
    size = b.m("MULTIPLY", G["Size"], b.mixf(k, G["Size Near"], G["Size Far"]), label="size")
    cam = b.v("ADD", geo.outputs["Position"], b.v("SCALE", geo.outputs["Incoming"], scale=dist), label="camera position")
    cam = b.v("LENGTH", b.v("MULTIPLY", unity_axes(b, cam), (2.5, 2.5, 1.0)), label="camera phase")
    t = fx_time(b)
    lo, hi = G["Depth Min"], G["Depth Max"]
    mid = b.m("MULTIPLY", b.m("ADD", lo, hi), 0.5)
    k = b.m("DIVIDE", b.m("MULTIPLY", b.m("MULTIPLY", G["Parallax Scale"], G["Depth Scale"]), E["Mask"]), E["VZ"], label="depth to UV")
    view = b.xyz(b.m("MULTIPLY", E["VX"], k), b.m("MULTIPLY", E["VY"], k), 0.0)
    uv0 = b.xyz(E["U"], E["W"], 0.0)
    cols = []
    for i, (dep, s1, s2) in enumerate(((lo, (0.0, 0.0, 0.0), (31.1, 37.4, 0.0)), (mid, (17.3, 23.7, 0.0), (48.4, 61.1, 0.0)),
                                       (hi, (34.6, 47.4, 0.0), (65.7, 84.8, 0.0))), 1):
        b.new_frame("Star Depth %d" % i, rows=6, color=(0.15, 0.2, 0.25))
        uv = b.v("MULTIPLY_ADD", b.v("SUBTRACT", uv0, b.v("SCALE", view, scale=dep)), G["Iris Scale"], G["Iris Center"])
        c = b.group("GI Depth Eye Cells", "stars at depth %d" % i, UV=b.v("SCALE", uv, scale=tile), Seed__1=s1, Seed__2=s2, Size=size,
                    Density=G["Density"], Frequency=G["Frequency"], Time=t, Camera__Phase=cam, Center__Clamp=G["Center Clamp"])
        cols.append(c.outputs["Color"])
    b.new_frame("Star Colour", rows=7, color=(0.22, 0.15, 0.2))
    col = b.v("ADD", b.v("ADD", cols[0], cols[1]), cols[2])
    col = b.v("MULTIPLY", col, b.v("SCALE", G["Color"], scale=G["Intensity"]))
    lum = b.v("DOT_PRODUCT", col, (0.2125, 0.7154, 0.0721))
    col = b.mixv(G["Color Blend"], col, b.v("SCALE", G["Color"], scale=lum), "colour blend")
    link(g, b.v("SCALE", col, scale=G["Mask"]), "Color", go)
    finish(g, go, b)


def depth_eye_group():
    g, gi, go, b = start("GI Depth Eye")
    sock(g, "Main Tex", IN, C, WHITE)
    sock(g, "Depth Eye Maps", IN, CL)
    sock(g, "Light Dir", IN, V, (0.0, 0.0, 1.0))
    for n, t, d in DEYE:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Color", OUT, C)
    G = gi.outputs
    b.new_frame("Iris", rows=2, color=(0.15, 0.2, 0.25), colw=300)
    iris = b.group("GI Depth Eye Iris")
    wire(b, iris, G)
    col, blend = iris.outputs["Color"], iris.outputs["Blend"]
    masks = b.sep(b.unbundle(iris.outputs["Eye"], DEYEB, "Eye")["Masks"], "star masks")
    for k in (1, 2):
        pre = "Depth Eye Stars %d " % k
        b.new_frame("Stars %d" % k, rows=5, color=(0.2, 0.22, 0.12), colw=300)
        m = b.m("MULTIPLY", blend, b.switch("FLOAT", G[pre + "Not Use Mask"], masks[k], 1.0, "Not Use Mask"))
        st = b.group("GI Depth Eye Stars", "Stars %d" % k, Mask=m)
        b.link(iris.outputs["Eye"], st.inputs["Eye"])
        for n in ("Depth Min", "Depth Max", "Parallax Scale", "Iris Center", "Iris Scale"):
            b.put(st.inputs[n], G["Depth Eye " + n])
        for n, t, d in DEYE_STARS:
            b.put(st.inputs[n], G[pre + n])
        col = b.switch("RGBA", G[pre + "On"], col, b.v("ADD", col, st.outputs["Color"]), "Stars %d On" % k)
    b.new_frame("Base Around The Iris", rows=3, color=(0.25, 0.2, 0.15))
    link(g, b.mixc(blend, G["Main Tex"], col, "inside the disc"), "Color", go)
    finish(g, go, b)


LFLOW = [(n, t, d) for n, t, d, k in LFLOW_SPEC] + [("Light Flow Alpha", "FLOAT", 1.0)]
LFLOW_TEX = (("Light Flow Tex", C, BLACK), ("Light Flow Tex Alpha", F, 0.0), ("Light Flow Mask", C, WHITE),
             ("Light Flow Mask Alpha", F, 1.0))


def light_flow_group():
    g, gi, go, b = start("GI Light Flow")
    sock(g, "Light Flow", IN, BO, False)
    for n, t, d in LFLOW_TEX:
        sock(g, n, IN, t, d)
    for n, t, d in LFLOW:
        sock(g, n, IN, SOCK[t], d)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    G = gi.outputs
    b.new_frame("Flow: p = frac(tex[channel] x frequency + t/20 x speed); w = sat((|2p - 1| - width) / edge fade) x mask[channel]",
                rows=8, color=(0.15, 0.2, 0.25))
    t = fx_time(b)
    f = channel(b, G["Light Flow Tex"], G["Light Flow Tex Alpha"], G["Light Flow Channel"])
    p = b.m("FRACT", b.m("MULTIPLY_ADD", f, G["Light Flow Frequency"], b.m("MULTIPLY", b.m("MULTIPLY", t, 0.05), G["Light Flow Speed"])),
            label="flow phase")
    w = b.sat(b.m("DIVIDE", b.m("SUBTRACT", b.m("ABSOLUTE", b.m("MULTIPLY_ADD", p, 2.0, -1.0)), G["Light Flow Width"]),
                  b.m("MAXIMUM", G["Light Flow Edge Fade"], 1e-5)))
    w = b.m("MULTIPLY", w, channel(b, G["Light Flow Mask"], G["Light Flow Mask Alpha"], G["Light Flow Mask Channel"]), label="flow")
    b.new_frame("Colour: lit colour lerps to the flow colour by colour.a x w; emission alpha = sat(w (1 - e) + e); shadow colour "
                "untouched", rows=6, color=(0.22, 0.15, 0.2))
    ci, co, cur = le_chain(b, G, "Light Flow", "light flow")
    e = cur["Emission Alpha"]
    new = {"Color": b.mixc(b.m("MULTIPLY", G["Light Flow Alpha"], w), cur["Color"], G["Light Flow Color"], "flow colour"),
           "Emission Alpha": b.sat(b.m("MULTIPLY_ADD", w, b.m("SUBTRACT", 1.0, e), e))}
    le_finish(b, g, go, G, "Light Flow", co, cur, new)
    finish(g, go, b)


SDFSPEC = [(n, t, d) for n, t, d, k in SDFSPEC_SPEC] + [(n, "VECTOR", d) for n, k, ch, d in SDFSPEC_VEC]


def logistic(b, x, k, label=None):
    return b.m("DIVIDE", 1.0, b.m("ADD", 1.0, b.m("EXPONENT", b.m("MINIMUM", b.m("MULTIPLY", x, -k), 80.0))), label=label)


def sdf_spec_group():
    g, gi, go, b = start("GI SDF Spec")
    sock(g, "SDF Spec", IN, BO, False)
    sock(g, "Face SDF", IN, CL)
    for n, t, d in SDFSPEC:
        sock(g, n, IN, SOCK[t], d)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    G = gi.outputs
    b.new_frame("Head-space light (game VS o9): L in the head frame; h = (fwd, -right) / |..| horizontal, v = (-up, -fwd) / |..| "
                "vertical; r = vertical ? (v.x, v.y, h.x) : (h.x, h.y, v.x)", rows=8, color=(0.2, 0.2, 0.2))
    ld = b.v("NORMALIZE", b.group("GI Sun Dir", "Light direction").outputs["Dir"])
    hf = b.attr("gi_head_fwd", "OBJECT").outputs["Vector"]
    hr = b.attr("gi_head_right", "OBJECT").outputs["Vector"]
    hu = b.v("NORMALIZE", b.v("CROSS_PRODUCT", hf, hr), label="head up")
    lf, lr, lu = (b.v("DOT_PRODUCT", ld, a) for a in (hf, hr, hu))
    nh = b.m("MAXIMUM", b.m("SQRT", b.m("MULTIPLY_ADD", lf, lf, b.m("MULTIPLY", lr, lr))), 1e-4)
    nv = b.m("MAXIMUM", b.m("SQRT", b.m("MULTIPLY_ADD", lu, lu, b.m("MULTIPLY", lf, lf))), 1e-4)
    hx, hy = b.m("DIVIDE", lf, nh), b.m("DIVIDE", b.m("MULTIPLY", lr, -1.0), nh)
    vx, vy = b.m("DIVIDE", b.m("MULTIPLY", lu, -1.0), nv), b.m("DIVIDE", b.m("MULTIPLY", lf, -1.0), nv)
    vert = G["SDF Spec Vertical"]
    rx = b.switch("FLOAT", vert, hx, vx, "vertical x")
    ry = b.switch("FLOAT", vert, hy, vy, "vertical y")
    rz = b.switch("FLOAT", vert, vx, hx, "vertical z")
    b.new_frame("SDF UV: u flipped when r.y <= 0 (Flip UV); split = v >= split Y picks region A/B (strength, sharpness, UV offset); "
                "u + offset (B: mirrored by frac(u) >= .5), v wrapped inside its split band", rows=10, color=(0.15, 0.2, 0.25))
    u, v, _ = b.sepxyz(b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"])
    side = b.m("SUBTRACT", 1.0, b.m("GREATER_THAN", ry, 0.0), label="r.y <= 0")
    uf = b.mixf(side, u, b.m("SUBTRACT", 1.0, u), "flip u")
    us = b.switch("FLOAT", G["SDF Spec Flip UV"], u, uf, "SDF Spec Flip UV")
    sy = G["SDF Spec Split Y"]
    split = ge(b, v, sy, "split")
    rega = b.sepxyz(G["SDF Spec Region A"])
    regb = b.sepxyz(G["SDF Spec Region B"])
    strength = b.m("MULTIPLY", G["SDF Spec Strength"], b.mixf(split, rega[0], regb[0]), label="strength")
    sharp = b.m("MULTIPLY", G["SDF Spec Sharpness"], b.m("MAXIMUM", b.mixf(split, rega[1], regb[1]), 0.001), label="sharpness")
    oa = b.sepxyz(G["SDF Spec Offset A"])
    ob = b.sepxyz(G["SDF Spec Offset B"])
    ou, ov = b.mixf(split, oa[0], ob[0]), b.mixf(split, oa[1], ob[1])
    bo = b.sepxyz(G["SDF Spec Base Offset"])
    px, py = b.m("ADD", us, bo[0]), b.m("ADD", v, bo[1])
    fx, fy = b.m("FRACT", px), b.m("FRACT", py)
    sgn = b.m("MULTIPLY_ADD", ge(b, fx, 0.5), 2.0, -1.0)
    uu = b.mixf(split, b.m("ADD", px, ou), b.m("MULTIPLY_ADD", ou, sgn, px), "region u")
    hi = ge(b, fy, sy, "upper band")
    base = b.m("MULTIPLY", sy, hi)
    rng = b.m("MAXIMUM", b.m("MULTIPLY_ADD", hi, b.m("MULTIPLY_ADD", sy, -2.0, 1.0), sy), 0.001)
    vv = b.m("MULTIPLY_ADD", b.m("FRACT", b.m("DIVIDE", b.m("ADD", b.m("SUBTRACT", fy, base), ov), rng)), rng, base, label="band v")
    smp = b.evaluate(G["Face SDF"], [("UV", "VECTOR", b.xyz(uu, vv, 0.0))], [("Color", "RGBA"), ("Alpha", "FLOAT")], "SDF spec map")
    _, sg, sb = b.sep(smp["Color"])
    b.new_frame("Spec: w = 1 - |r.y|; s = sig((w - (1 - B)) k) (1 - sig((w - G) k)) x strength x (back x backlight + max(0, .5 -+ .5 "
                "r.x)), back = (r.x <= 0)(1.1 - max(0, -r.z)); lit colour + s, shadow colour + s x backlight", rows=10,
                color=(0.25, 0.2, 0.12))
    w = b.m("SUBTRACT", 1.0, b.m("ABSOLUTE", ry), label="1 - |r.y|")
    a = logistic(b, b.m("MULTIPLY", b.m("SUBTRACT", w, b.m("SUBTRACT", 1.0, sb)), sharp), 34.5388)
    c = b.m("SUBTRACT", 1.0, logistic(b, b.m("MULTIPLY", b.m("SUBTRACT", w, sg), sharp), 34.5388))
    lt = b.m("MAXIMUM", b.switch("FLOAT", G["SDF Spec Invert"], b.m("MULTIPLY_ADD", rx, 0.5, 0.5), b.m("MULTIPLY_ADD", rx, -0.5, 0.5),
                                 "SDF Spec Invert"), 0.0)
    back = b.m("MULTIPLY", b.m("SUBTRACT", 1.0, b.m("GREATER_THAN", rx, 0.0)), b.m("SUBTRACT", 1.1, b.m("MAXIMUM", b.m("MULTIPLY", rz, -1.0), 0.0)))
    s = b.m("MULTIPLY", b.m("MULTIPLY", b.m("MULTIPLY", a, c), strength), b.m("MULTIPLY_ADD", back, G["SDF Spec Backlight"], lt), label="spec")
    ci, co, cur = le_chain(b, G, "SDF Spec", "sdf spec")
    new = {"Color": b.v("ADD", cur["Color"], b.xyz(s, s, s)),
           "Shadow Color": b.v("ADD", cur["Shadow Color"], b.v("SCALE", b.xyz(s, s, s), scale=G["SDF Spec Backlight"]))}
    le_finish(b, g, go, G, "SDF Spec", co, cur, new)
    finish(g, go, b)


MASKRAMP = [(n, t, d) for n, t, d, k in MASKRAMP_SPEC]


def line_hash(b, a, k, label=None):
    ma = b.m("SUBTRACT", a, b.m("MULTIPLY", b.m("FLOOR", b.m("DIVIDE", a, 1024.0)), 1024.0))
    x = b.m("FRACT", b.m("MULTIPLY_ADD", ma, 0.0671105608, k * 0.00583714992))
    return b.m("FLOOR", b.m("MULTIPLY", b.m("FRACT", b.m("MULTIPLY", x, 52.9829178)), 4096.0), label=label)


def metatron_line_group():
    g, gi, go, b = start("GI Metatron Line")
    for n in ("Index", "X", "Y", "Seed", "Count", "Width", "Softness"):
        sock(g, n, IN, F, 0.0)
    sock(g, "Line", OUT, F)
    G = gi.outputs
    b.new_frame("Point and angle", rows=8, color=(0.2, 0.2, 0.2))
    a = b.m("FLOOR", b.m("MULTIPLY_ADD", G["Seed"], 901.0, G["Index"]))
    cx = b.m("MULTIPLY_ADD", line_hash(b, a, 1.0), 0.00048828125, -1.0)
    cy = b.m("MULTIPLY_ADD", line_hash(b, a, 2.0), 0.00048828125, -1.0)
    an = b.m("MULTIPLY", b.m("FLOOR", b.m("MULTIPLY", line_hash(b, a, 3.0), 0.0625)), 0.0245436933)
    b.new_frame("Line", rows=6, color=(0.22, 0.15, 0.2))
    nx, ny = b.m("MULTIPLY", b.m("SINE", an), -1.0), b.m("COSINE", an)
    dd = b.m("SUBTRACT", b.m("ABSOLUTE", b.m("MULTIPLY_ADD", b.m("SUBTRACT", G["X"], cx), nx,
                                             b.m("MULTIPLY", b.m("SUBTRACT", G["Y"], cy), ny))), G["Width"])
    ln = b.m("SUBTRACT", 1.0, b.smooth01(b.sat(b.m("DIVIDE", dd, G["Softness"]))))
    link(g, b.m("MULTIPLY", ln, b.m("LESS_THAN", G["Index"], G["Count"])), "Line", go)
    finish(g, go, b, barrier=False)


def mask_ramp_group():
    g, gi, go, b = start("GI Metatron Mask Ramp")
    sock(g, "Metatron Mask Ramp", IN, BO, False)
    sock(g, "Mask Ramp Maps", IN, CL)
    for n, t, d in MASKRAMP:
        sock(g, n, IN, SOCK[t], d)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    G = gi.outputs
    P = lambda n: G[n]
    b.new_frame("Mask ramp: m = sat(mask[channel] (0 r, 1 g, 2 b)) at UV (0 UV0, 1 UV1, 2 UV2); m >= min -> ramp colour, m >= max "
                "-> solid colour (bone strip area)", rows=8, color=(0.2, 0.2, 0.2))
    muv = uv_set(b, b.m("MINIMUM", b.m("MAXIMUM", P("Mask Ramp UV"), 0.0), 2.0), 3, "mask UV")
    mm = b.evaluate(G["Mask Ramp Maps"], [("Mask UV", "VECTOR", muv), ("Height UV", "VECTOR", muv)], list(MASKRAMP_MAPS), "mask")
    mr, mg, mb = b.sep(mm["Mask"])
    m = b.sat(b.index_switch("FLOAT", b.m("MINIMUM", P("Mask Ramp Channel"), 3.0), [mr, mg, mb, 0.0], "mask channel"))
    lo = b.m("MINIMUM", P("Mask Ramp Min"), P("Mask Ramp Max"))
    hi = b.m("MAXIMUM", P("Mask Ramp Min"), P("Mask Ramp Max"))
    inr, solid = ge(b, m, lo, "in ramp"), ge(b, m, hi, "solid")
    b.new_frame("Bone strip height: parallax uv = mask uv x ST + ST offset - height (T.V, B.V) / max(N.V, .001) (T, B from UV0); "
                "h = max(0, pow(height.a, gamma) + offset), 0 when clip >= h, min 1", rows=9, color=(0.15, 0.2, 0.25))
    geo = b.new("ShaderNodeNewGeometry")
    nn, vv = geo.outputs["Normal"], geo.outputs["Incoming"]
    tg = b.new("ShaderNodeTangent", "UV0 tangent", direction_type="UV_MAP", uv_map="UV0").outputs["Tangent"]
    tt = b.v("NORMALIZE", b.v("SUBTRACT", tg, b.v("SCALE", nn, scale=b.v("DOT_PRODUCT", tg, nn))), label="T")
    bb = b.v("NORMALIZE", b.v("CROSS_PRODUCT", nn, tt), label="B")
    ndv = b.m("MAXIMUM", b.v("DOT_PRODUCT", nn, vv), 0.001)
    k = b.m("DIVIDE", P("Bone Parallax Height"), ndv)
    off = b.xyz(b.m("MULTIPLY", b.v("DOT_PRODUCT", tt, vv), k), b.m("MULTIPLY", b.v("DOT_PRODUCT", bb, vv), k), 0.0)
    puv = b.v("SUBTRACT", b.v("MULTIPLY_ADD", muv, P("Bone Parallax Scale"), P("Bone Parallax Offset")), off, label="parallax UV")
    hm = b.evaluate(G["Mask Ramp Maps"], [("Mask UV", "VECTOR", muv), ("Height UV", "VECTOR", puv)], list(MASKRAMP_MAPS), "height")
    h = b.m("MAXIMUM", b.m("ADD", b.m("POWER", b.m("MAXIMUM", hm["Height Alpha"], 0.0), P("Bone Height Gamma")), P("Bone Height Offset")), 0.0)
    h = b.m("MULTIPLY", b.m("MINIMUM", h, 1.0), b.m("GREATER_THAN", h, P("Bone Strip Clip")), label="h")
    b.new_frame("Bone strip highlight: a = 2 pi h (+ frac(t speed) 2 pi); d = sin a B + cos a T (on the surface); N' = cos(bend) N + "
                "sin(bend) d, bend = sat(bend) pi/2; s = min(1, pow(N'.H, max(.1, shininess))); colour = lerp(c1, c2, s) (h = 0: solid)",
                rows=10, color=(0.25, 0.2, 0.12))
    t = fx_time(b)
    rot = b.switch("FLOAT", b.m("GREATER_THAN", P("Bone Strip Rotate Speed"), 0.0), 0.0,
                   b.m("MULTIPLY", b.m("FRACT", b.m("MULTIPLY", t, P("Bone Strip Rotate Speed"))), 6.28318548), "rotate")
    ang = b.m("MULTIPLY_ADD", h, 6.28318548, rot, label="angle")
    d = b.v("ADD", b.v("SCALE", bb, scale=b.m("SINE", ang)), b.v("SCALE", tt, scale=b.m("COSINE", ang)))
    d = b.v("NORMALIZE", b.v("SUBTRACT", d, b.v("SCALE", nn, scale=b.v("DOT_PRODUCT", d, nn))))
    bend = b.m("MULTIPLY", b.sat(P("Bone Strip Bend")), 1.57079637)
    n2 = b.v("NORMALIZE", b.v("ADD", b.v("SCALE", nn, scale=b.m("COSINE", bend)), b.v("SCALE", d, scale=b.m("SINE", bend))), label="bent N")
    ld = b.v("NORMALIZE", b.group("GI Sun Dir", "Light direction").outputs["Dir"])
    hv = b.v("NORMALIZE", b.v("ADD", vv, ld), label="H")
    sp = b.m("MINIMUM", b.m("POWER", b.m("MAXIMUM", b.v("DOT_PRODUCT", n2, hv), 1e-4), b.m("MAXIMUM", P("Bone Strip Shininess"), 0.1)), 1.0)
    strip = b.mixc(sp, P("Bone Strip Color 1"), P("Bone Strip Color 2"), "strip colour")
    strip = b.mixc(b.m("GREATER_THAN", h, 0.0), P("Mask Ramp Solid Color"), strip, "h > 0")
    b.new_frame("Random lines (up to 16): p = parallax uv x 2 - 1; per line hashed point c and angle (256 steps); line = 1 - "
                "smoothstep(sat((|(p - c) . n| - width) / softness)); a = max x sat(alpha) x sat(strip alpha); lerp to line colour",
                rows=10, color=(0.22, 0.15, 0.2))
    px, py, _ = b.sepxyz(b.v("MULTIPLY_ADD", puv, (2.0, 2.0, 0.0), (-1.0, -1.0, 0.0)))
    cnt = b.m("MINIMUM", b.m("MAXIMUM", b.m("FLOOR", b.m("ADD", P("Bone Line Count"), 0.5)), 1.0), 16.0)
    seed = b.m("FRACT", b.m("MULTIPLY", b.m("ABSOLUTE", b.m("FLOOR", P("Bone Line Seed"))), 0.0188679248), label="seed")
    wd = b.m("MAXIMUM", b.m("MULTIPLY", P("Bone Line Width"), 0.01), 1e-5)
    aa = b.m("MAXIMUM", b.m("MULTIPLY", P("Bone Line Softness"), 0.01), 0.002)
    acc = 0.0
    for i in range(16):
        ln = b.group("GI Metatron Line", "line %d" % (i + 1), Index=float(i), X=px, Y=py, Seed=seed, Count=cnt, Width=wd, Softness=aa).outputs["Line"]
        acc = ln if i == 0 else b.m("MAXIMUM", acc, ln)
    la = b.m("MULTIPLY", b.sat(b.m("MULTIPLY", acc, b.sat(P("Bone Line Alpha")))), b.sat(P("Bone Strip Alpha")))
    la = b.switch("FLOAT", P("Bone Lines"), 0.0, la, "Bone Lines")
    strip = b.mixc(la, strip, P("Bone Line Color"), "lines")
    ci, co, cur = le_chain(b, G, "Metatron Mask Ramp", "mask ramp")
    rc = b.mixc(solid, P("Mask Ramp Color"), strip, "solid")
    new = {n: b.mixc(inr, cur[n], rc, "ramp " + n[:6]) for n in ("Color", "Shadow Color")}
    le_finish(b, g, go, G, "Metatron Mask Ramp", co, cur, new)
    finish(g, go, b)


def metatron_decal_group():
    g, gi, go, b = start("GI Metatron Decal")
    sock(g, "Metatron Decal", IN, BO, False)
    sock(g, "Decal Maps", IN, CL)
    for n, t, d in DECAL:
        sock(g, n, IN, SOCK[t], d)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    G = gi.outputs
    b.new_frame("Decal UV: channel (0 UV0, 1 UV1, 2 UV2); rotate around .5 by rotation (+ sin(t speed) range); inside 0..1; idle "
                "float + (sin, cos)(t speed) amount", rows=8, color=(0.2, 0.2, 0.2))
    t = fx_time(b)
    uvd = uv_set(b, b.m("MINIMUM", G["Decal UV"], 2.0), 3, "decal UV")
    ang = b.switch("FLOAT", G["Decal Breath"], G["Decal Rotation"],
                   b.m("MULTIPLY_ADD", b.m("SINE", b.m("MULTIPLY", t, G["Decal Breath Speed"])), G["Decal Breath Range"], G["Decal Rotation"]),
                   "Breath")
    ang = b.m("MULTIPLY", ang, 0.0174533)
    c, s = b.m("COSINE", ang), b.m("SINE", ang)
    ux, uy, _ = b.sepxyz(uvd)
    px, py = b.m("SUBTRACT", ux, 0.5), b.m("SUBTRACT", uy, 0.5)
    rx = b.m("ADD", b.m("SUBTRACT", b.m("MULTIPLY", px, c), b.m("MULTIPLY", py, s)), 0.5)
    ry = b.m("ADD", b.m("ADD", b.m("MULTIPLY", py, c), b.m("MULTIPLY", px, s)), 0.5)
    inside = b.m("MULTIPLY", b.m("MULTIPLY", ge(b, rx, 0.0), ge(b, 1.0, rx)), b.m("MULTIPLY", ge(b, ry, 0.0), ge(b, 1.0, ry)), label="inside")
    ft = b.m("MULTIPLY", t, G["Decal Float Speed"])
    fx_, fy_, _ = b.sepxyz(G["Decal Float Amount"])
    ruv = b.switch("VECTOR", G["Decal Idle"], b.xyz(rx, ry, 0.0),
                   b.xyz(b.m("MULTIPLY_ADD", b.m("SINE", ft), fx_, rx), b.m("MULTIPLY_ADD", b.m("COSINE", ft), fy_, ry), 0.0), "Idle")
    muv = uv_set(b, b.m("MINIMUM", G["Decal Mask UV"], 2.0), 3, "mask UV")
    b.new_frame("Gradient mode (MetatronHair): p = (UV0 - .5 - offset) / scale + .5; lightmap alpha re-read at sat(p) picks the "
                "material ID", rows=6, color=(0.15, 0.2, 0.25))
    u0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    pp = b.v("ADD", b.v("DIVIDE", b.v("SUBTRACT", b.v("SUBTRACT", u0, (0.5, 0.5, 0.0)), b.v("MULTIPLY", G["Decal Offset"], (1.0, 1.0, 0.0))),
                        b.xyz(b.m("MAXIMUM", G["Decal Scale"], 1e-4), b.m("MAXIMUM", G["Decal Scale"], 1e-4), 1.0)), (0.5, 0.5, 0.0),
             label="gradient p")
    mx = b.evaluate(G["Decal Maps"], [("Decal UV", "VECTOR", ruv), ("Mask UV", "VECTOR", muv), ("LightMap UV", "VECTOR", vsat(b, pp))],
                    list(DECAL_MAPS), "decal maps")
    b.new_frame("Weight: w = sat(decal alpha) inside smooth(min(1, 100 |uv|)) x opacity; mask m = channel (0 avg, 1 r, 2 g, 3 b, 4 a); "
                "C2 = C1 m + blend (lerp(mask colour, C1, m) - C1 m)", rows=8, color=(0.25, 0.2, 0.15))
    edge = smooth01(b, b.m("MINIMUM", b.m("MULTIPLY", b.v("LENGTH", b.v("MULTIPLY", uvd, (1.0, 1.0, 0.0))), 100.0), 1.0))
    w0 = b.m("MULTIPLY", b.m("MULTIPLY", b.sat(mx["Decal Alpha"]), inside), edge, label="decal alpha")
    w = b.m("MULTIPLY", w0, G["Decal Opacity"])
    mr, mg, mb = b.sep(mx["Mask"])
    avg = b.m("MULTIPLY", b.m("ADD", b.m("ADD", mr, mg), mb), 0.3333)
    m = b.sat(b.index_switch("FLOAT", b.m("MINIMUM", G["Decal Mask Channel"], 4.0), [avg, mr, mg, mb, mx["Mask Alpha"]], "mask channel"))
    blend = b.sat(G["Decal Mask Blend"])
    ci, co, cur = le_chain(b, G, "Metatron Decal", "metatron decal")

    def paint(x, tag):
        c1 = b.mixc(w, x, G["Decal Color"], tag + " decal")
        cm = b.v("SCALE", c1, scale=m)
        c2 = b.v("ADD", cm, b.v("SCALE", b.v("SUBTRACT", b.mixc(m, G["Decal Mask Color"], c1), cm), scale=blend))
        return b.switch("RGBA", G["Decal Mask"], c1, c2, tag + " Mask")

    mem = b.switch("FLOAT", G["Decal Mask"], 0.0, b.m("MULTIPLY", b.m("SUBTRACT", 1.0, m), blend), "mask emission")
    ea = b.m("MAXIMUM", cur["Emission Alpha"], b.switch("FLOAT", G["Decal Emissive"], 0.0, b.m("MINIMUM", w0, 1.0), "Emissive"))
    ea = b.m("MAXIMUM", ea, b.switch("FLOAT", G["Decal Mask Emissive"], 0.0, mem, "Mask Emissive"), label="emission alpha")
    b.new_frame("Gradient colour: ID = lightmap alpha bands (>= .8 2, .4-.6 3, .2-.4 4, .6-.8 5, else 1) == mat ID + 1; g = "
                "sat((p.x or p.y - range.x) / (range.y - range.x)); lerp(head, tail, g) x opacity", rows=8, color=(0.25, 0.2, 0.15))
    la = mx["LightMap Alpha"]
    band = lambda lo, hi: b.m("MULTIPLY", ge(b, la, lo), b.m("LESS_THAN", la, hi))
    lid = b.m("ADD", 1.0, b.m("ADD", b.m("ADD", ge(b, la, 0.8), b.m("MULTIPLY", band(0.4, 0.6), 2.0)),
                                b.m("ADD", b.m("MULTIPLY", band(0.2, 0.4), 3.0), b.m("MULTIPLY", band(0.6, 0.8), 4.0))), label="material ID")
    gm = b.m("COMPARE", lid, b.m("ADD", G["Decal Mat ID"], 1.0), 0.5, label="on mat ID")
    px_, py_, _ = b.sepxyz(pp)
    rgx, rgy, _ = b.sepxyz(G["Decal Gradient Range"])
    gsel = b.switch("FLOAT", G["Decal Gradient Dir"], px_, py_, "Gradient Dir")
    gr = b.sat(b.m("DIVIDE", b.m("SUBTRACT", gsel, rgx), b.m("MAXIMUM", b.m("SUBTRACT", rgy, rgx), 1e-4)))
    gcol = b.mixc(gr, G["Decal Color"], G["Decal Color Tail"], "head to tail")
    gw = b.m("MULTIPLY", G["Decal Opacity"], gm, label="gradient w")
    gea = b.switch("FLOAT", G["Decal Emissive"], cur["Emission Alpha"], b.m("MAXIMUM", cur["Emission Alpha"], gm), "gradient emissive")
    new = {"Color": b.switch("RGBA", G["Decal Gradient"], paint(cur["Color"], "lit"), b.mixc(gw, cur["Color"], gcol, "lit gradient"),
                             "Gradient lit"),
           "Shadow Color": b.switch("RGBA", G["Decal Gradient"], paint(cur["Shadow Color"], "shadow"),
                                    b.mixc(gw, cur["Shadow Color"], gcol, "shadow gradient"), "Gradient shadow"),
           "Emission Alpha": b.switch("FLOAT", G["Decal Gradient"], ea, gea, "Gradient emission")}
    le_finish(b, g, go, G, "Metatron Decal", co, cur, new)
    finish(g, go, b)


def face_decal_group():
    g, gi, go, b = start("GI Face Decal")
    sock(g, "Face Decal", IN, BO, False)
    sock(g, "Face Decal Maps", IN, CL)
    sock(g, "Shade", IN, BU)
    sock(g, "LightMap Color", IN, C, (0.5, 0.5, 0.5, 1.0))
    sock(g, "LightMap Alpha", IN, F, 0.0)
    for n, t, d in FDECAL:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Shade", OUT, BU)
    G = gi.outputs
    b.new_frame("Decal UV: 0 head space (side, up from the head bone, the game's object space), 1 UV0, 2 UV1; mirror = "
                "|2uv - 1|; uv * tiling + offset", rows=7, color=(0.2, 0.2, 0.2))
    geo = b.new("ShaderNodeNewGeometry")
    rel = b.v("SUBTRACT", geo.outputs["Position"], b.attr("gi_head_pos", "OBJECT").outputs["Vector"], label="pixel - head")
    hs = b.xyz(b.v("DOT_PRODUCT", rel, b.v("NORMALIZE", b.attr("gi_head_right", "OBJECT").outputs["Vector"])),
               b.v("DOT_PRODUCT", rel, b.v("NORMALIZE", b.attr("gi_head_up", "OBJECT").outputs["Vector"])), 0.0)
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    uv1 = b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"]
    uv = b.index_switch("VECTOR", b.m("MINIMUM", G["Face Decal UV"], 2.0), [hs, uv0, uv1], "decal UV source")
    ux, uy, _ = b.sepxyz(uv)
    ux = b.switch("FLOAT", G["Face Decal Mirror U"], ux, b.m("ABSOLUTE", b.m("MULTIPLY_ADD", ux, 2.0, -1.0)), "Mirror U")
    uy = b.switch("FLOAT", G["Face Decal Mirror V"], uy, b.m("ABSOLUTE", b.m("MULTIPLY_ADD", uy, 2.0, -1.0)), "Mirror V")
    tx_, ty_, _ = b.sepxyz(G["Face Decal Tiling"])
    ox_, oy_, _ = b.sepxyz(G["Face Decal Offset"])
    duv = b.xyz(b.m("MULTIPLY_ADD", ux, tx_, ox_), b.m("MULTIPLY_ADD", uy, ty_, oy_), 0.0)
    mx = b.evaluate(G["Face Decal Maps"], [("Decal UV", "VECTOR", duv)], list(FDECAL_MAPS), "face decal maps")
    b.new_frame("Weight w = sat((mask channel + offset) / softness) x opacity, x lightmap G (skip G), x (lightmap A != 1) "
                "(skip A); lit / shadow = lerp(C, colour, w) or lerp(C, C colour, w) (multiply)", rows=8, color=(0.25, 0.2, 0.15))
    mr, mg, mb = b.sep(mx["Mask"])
    m = b.index_switch("FLOAT", b.m("MINIMUM", G["Face Decal Channel"], 3.0), [mr, mg, mb, mx["Mask Alpha"]], "mask channel")
    w = b.sat(b.m("DIVIDE", b.m("ADD", m, G["Face Decal Grad Offset"]), b.m("MAXIMUM", G["Face Decal Softness"], 1e-4)))
    w = b.m("MULTIPLY", w, G["Face Decal Opacity"], label="decal weight")
    _, lg, _ = b.sep(G["LightMap Color"])
    w = b.switch("FLOAT", G["Face Decal Skip G"], w, b.m("MULTIPLY", w, lg), "Skip G")
    not_one = b.m("SUBTRACT", 1.0, b.m("COMPARE", G["LightMap Alpha"], 1.0, 0.001))
    w = b.switch("FLOAT", G["Face Decal Skip A"], w, b.m("MULTIPLY", w, not_one), "Skip A")
    sh = b.unbundle(G["Shade"], SHADE, "shade")

    def paint(x, tag):
        rep = b.mixc(w, x, G["Face Decal Color"], tag + " replace")
        mul = b.mixc(w, x, b.v("MULTIPLY", x, G["Face Decal Color"]), tag + " multiply")
        return b.switch("RGBA", G["Face Decal Multiply"], rep, mul, tag + " Multiply")

    lit = b.switch("RGBA", G["Face Decal"], sh["Toon"], paint(sh["Toon"], "lit"), "Face Decal lit")
    shd = b.switch("RGBA", G["Face Decal"], sh["Shadow Color"], paint(sh["Shadow Color"], "shadow"), "Face Decal shadow")
    out = b.bundle([("Toon", "RGBA", lit), ("Shadow Color", "RGBA", shd), ("In Shadow", "FLOAT", sh["In Shadow"])], "Shade")
    link(g, out, "Shade", go)
    finish(g, go, b)


def shell_fur_cut_group():
    g, gi, go, b = start("GI Shell Fur Cut")
    sock(g, "Shell Fur", IN, BO, False)
    sock(g, "Shell Fur Maps", IN, CL)
    for n, t, d in SHELLF_CUT:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Keep", OUT, F)
    sock(g, "AO Offset", OUT, F)
    G = gi.outputs
    b.new_frame("Layer h = gi_shell_h from the fur object (0 on the base mesh = the body pass); shell mask at UV0", rows=6,
                color=(0.2, 0.2, 0.2))
    h = b.attr("gi_shell_h", "GEOMETRY").outputs["Factor"]
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    mk = b.evaluate(G["Shell Fur Maps"], [("Mask UV", "VECTOR", uv0)], [("Mask", "RGBA"), ("Mask Alpha", "FLOAT")], "shell mask")
    mr, mg, mb = b.sep(mk["Mask"])
    b.new_frame("Height UV = uv x ST; comb (mask.rg - .5) x h x DirMul; cut-out UV x (1 + density add x mask.b) + comb; "
                "shadow UV = height UV + comb; detail UV = cut-out UV x detail scale", rows=8, color=(0.15, 0.2, 0.25))
    huv0 = b.v("MULTIPLY_ADD", uv0, G["Shell Height Tiling"], G["Shell Height Offset"], label="height UV")
    comb = b.v("SCALE", b.xyz(b.m("SUBTRACT", mr, 0.5), b.m("SUBTRACT", mg, 0.5), 0.0),
               scale=b.m("MULTIPLY", h, G["Shell Dir Mul"]), label="comb")
    huv = b.v("ADD", b.v("SCALE", huv0, scale=b.m("MULTIPLY_ADD", G["Shell Density Add"], mb, 1.0)), comb, label="cut-out UV")
    auv = b.v("ADD", huv0, comb, label="shadow UV")
    duv = b.v("SCALE", huv, scale=G["Shell Detail Scale"], label="detail UV")
    hm = b.evaluate(G["Shell Fur Maps"], [("Height UV", "VECTOR", huv), ("Detail UV", "VECTOR", duv), ("AO UV", "VECTOR", auv)],
                    [n for n in SHELLF_MAPS if n[0] != "Mask" and n[0] != "Mask Alpha"], "shell height")
    b.new_frame("Fur height H = height[ch] x ((detail[ch] - 1) x mix + 1); keep where 2 x mask.a x H >= h (Shell Fur off: "
                "only the base mesh)", rows=8, color=(0.25, 0.2, 0.15))
    ch = G["Shell Height Channel"]
    det = b.m("MULTIPLY_ADD", b.m("SUBTRACT", channel(b, hm["Detail"], hm["Detail Alpha"], G["Shell Detail Channel"]), 1.0),
              G["Shell Detail Mix"], 1.0, label="detail")
    H = b.m("MULTIPLY", channel(b, hm["Height"], hm["Height Alpha"], ch), det, label="H")
    cut = b.m("SUBTRACT", b.m("MULTIPLY", b.m("MULTIPLY", mk["Mask Alpha"], 2.0), H), h, label="2 mask.a H - h")
    keep = b.switch("FLOAT", G["Shell Fur"], b.m("LESS_THAN", h, 1e-5), b.m("GREATER_THAN", cut, -1e-5), "Shell Fur keep")
    b.new_frame("Shadow dither: AO += (H at shadow UV - .5) x (mask.b >= short fur threshold ? short : dither)", rows=6,
                color=(0.22, 0.15, 0.2))
    short = b.m("SUBTRACT", 1.0, b.m("LESS_THAN", mb, G["Shell Short Fur Threshold"]), label="short fur")
    ds = b.mixf(short, G["Shell Shadow Dither"], G["Shell Shadow Dither Short"], "dither strength")
    aoo = b.m("MULTIPLY", b.m("SUBTRACT", channel(b, hm["AO Height"], hm["AO Height Alpha"], ch), 0.5), ds, label="AO offset")
    aoo = b.switch("FLOAT", G["Shell Fur"], 0.0, aoo, "Shell Fur AO")
    link(g, keep, "Keep", go)
    link(g, aoo, "AO Offset", go)
    finish(g, go, b)


def shell_fur_light_group():
    g, gi, go, b = start("GI Shell Fur Light")
    sock(g, "Shell Fur", IN, BO, False)
    sock(g, "Surface", IN, BU)
    sock(g, "Light", IN, BU)
    for n, t, d in SHELLF_LIT:
        sock(g, n, IN, SOCK[t], d)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    G = gi.outputs
    ci, co, cur = le_chain(b, G, "Shell Fur", "shell fur light")
    b.new_frame("Fur layers only (h > 0; the base mesh is the body pass): AO lerp(Shell AO, 1, h), SSS root dim "
                "lerp(root dim, 1, h)", rows=6, color=(0.2, 0.2, 0.2))
    h = b.attr("gi_shell_h", "GEOMETRY").outputs["Factor"]
    layer = b.m("GREATER_THAN", h, 1e-5, label="fur layer")
    aoh = b.mixf(layer, 1.0, b.mixf(h, G["Shell AO"], 1.0), "shell AO")
    rd = b.mixf(layer, 1.0, b.mixf(h, G["Shell SSS Root Dim"], 1.0), "root dim")
    SU = b.unbundle(G["Surface"], [("Albedo", "RGBA"), ("Normal", "VECTOR"), ("View", "VECTOR")], "Surface")
    LI = b.unbundle(G["Light"], [("Dir", "VECTOR")], "Light")
    N = b.v("NORMALIZE", SU["Normal"])
    V = b.v("NORMALIZE", SU["View"])
    rnv = b.m("SUBTRACT", 1.0, b.sat(b.v("DOT_PRODUCT", N, V)), label="1 - N.V")
    b.new_frame("SSS: s = strength x sat(normalize(V + mix (N - V)) . -L)^power x root dim; s += dim mix (s fres - s), "
                "fres = sat(1 - N.V + soft)^power; + SSS colour x s x albedo", rows=8, color=(0.15, 0.2, 0.25))
    hv = b.v("NORMALIZE", b.v("ADD", V, b.v("SCALE", b.v("SUBTRACT", N, V), scale=G["Shell SSS View Normal Mix"])))
    back = b.sat(b.v("DOT_PRODUCT", hv, b.v("SCALE", LI["Dir"], scale=-1.0)))
    s = b.m("MULTIPLY", b.m("MULTIPLY", b.m("POWER", back, G["Shell SSS Power"]), G["Shell SSS Strength"]), rd, label="s")
    fr = b.m("POWER", b.sat(b.m("ADD", rnv, G["Shell SSS Fresnel Softness"])), G["Shell SSS Fresnel Power"], label="fres")
    s = b.m("MULTIPLY_ADD", b.m("SUBTRACT", b.m("MULTIPLY", s, fr), s), G["Shell SSS Fresnel Dim Mix"], s, label="SSS")
    sss = b.v("MULTIPLY", b.v("SCALE", G["Shell SSS Color"], scale=s), SU["Albedo"], label="SSS colour")
    b.new_frame("Rim: strength x sat(1 - N.V + soft)^power x colour; lit = colour x AO + SSS + rim, shadow = shadow x AO "
                "+ rim", rows=8, color=(0.25, 0.2, 0.15))
    r = b.m("MULTIPLY", b.m("POWER", b.sat(b.m("ADD", rnv, G["Shell Rim Softness"])), G["Shell Rim Power"]),
            G["Shell Rim Strength"], label="rim")
    rim = b.v("SCALE", G["Shell Rim Color"], scale=r)
    col = b.v("ADD", b.v("ADD", b.v("SCALE", cur["Color"], scale=aoh), sss), rim, label="fur lit")
    shc = b.v("ADD", b.v("SCALE", cur["Shadow Color"], scale=aoh), rim, label="fur shadow")
    le_finish(b, g, go, G, "Shell Fur", co, cur, {"Color": col, "Shadow Color": shc})
    finish(g, go, b)


def shining_group():
    g, gi, go, b = start("GI Shining")
    sock(g, "Shining", IN, BO, False)
    sock(g, "Shining Maps", IN, CL)
    sock(g, "Normal", IN, V)
    sock(g, "Light", IN, BU)
    sock(g, "Normal Map", IN, C, (0.5, 0.5, 1.0))
    sock(g, "Vertex Color", IN, C, WHITE)
    sock(g, "Vertex Alpha", IN, F, 1.0)
    for n, t, d in SHINING:
        sock(g, n, IN, SOCK[t], d)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    G = gi.outputs
    b.new_frame("Distance tile scale: t = min(1, distance / (far near x max distance)), lerp(2 - size near, 2 - size far, t); time, "
                "N.V, light", rows=8, color=(0.2, 0.22, 0.12))
    LI = b.unbundle(G["Light"], [("Dir", "VECTOR")], "Light")
    geo = b.new("ShaderNodeNewGeometry")
    ndv = b.v("DOT_PRODUCT", b.v("NORMALIZE", G["Normal"]), geo.outputs["Incoming"], label="N.V")
    t = fx_time(b)
    cam = b.new("ShaderNodeVectorTransform", "camera position", vector_type="POINT", convert_from="CAMERA", convert_to="WORLD")
    b.put(cam.inputs["Vector"], (0.0, 0.0, 0.0))
    dist = b.v("DISTANCE", cam.outputs["Vector"], geo.outputs["Position"], label="camera distance")
    tn = b.m("MINIMUM", b.m("DIVIDE", dist, b.m("MAXIMUM", b.m("MULTIPLY", G["Shining Far Near"], G["Shining Max Distance"]), 1e-4)), 1.0)
    tsc = b.mixf(tn, b.m("SUBTRACT", 2.0, G["Shining Size Near"]), b.m("SUBTRACT", 2.0, G["Shining Size Far"]), "tile scale")
    cells = []
    for k in range(1, 5):
        pre = "Shining Sample %d " % k
        b.new_frame("Sample %d: cells, density, shape UV (GI Shining Cell, off when the sample is unused)" % k, rows=3,
                    color=(0.15, 0.2, 0.25))
        cg = b.group("GI Shining Cell", "Sample %d" % k, UV=uv_set(b, G[pre + "UV Set"], 4, "sample UV"), Tile__Scale=tsc,
                     Vertex__Color=G["Vertex Color"], Vertex__Alpha=G["Vertex Alpha"], Shape__Map=G["Shining Shape Map"])
        for n, tp, d in SHINING_ID[1:]:
            b.put(cg.inputs[n], G[pre + n])
        cells.append(cg)
    b.new_frame("Shape maps (closure box): one sample per cell set at its shape UV, ID map at UV0 x ST", rows=8, color=(0.25, 0.2, 0.15))
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    iduv = b.v("MULTIPLY_ADD", uv0, G["Shining ID Map Scale"], G["Shining ID Map Offset"], label="ID map UV")
    mx = b.evaluate(G["Shining Maps"], [("Sample %d UV" % k, "VECTOR", cells[k - 1].outputs["Shape UV"]) for k in range(1, 5)] +
                    [("ID UV", "VECTOR", iduv)], list(SHINING_MAPS), "shining maps")
    data = []
    for k in range(1, 5):
        pre = "Shining Sample %d " % k
        on = G[pre + "On"]
        cg = cells[k - 1]
        shp = b.m("MULTIPLY", channel(b, mx["Sample %d" % k], mx["Sample %d Alpha" % k], G[pre + "Mask Channel"]), cg.outputs["Inside"])
        data.append({"Shape": b.switch("FLOAT", on, 0.0, shp, "sample %d on" % k),
                     "Sample Density": b.switch("FLOAT", on, 1.0, cg.outputs["Density"]),
                     "Rand": b.switch("VECTOR", on, (1.0, 1.0, 1.0), cg.outputs["Rand"]),
                     "Rand W": b.switch("FLOAT", on, 1.0, cg.outputs["Rand W"]),
                     "Gray": b.switch("FLOAT", on, 1.0, cg.outputs["Gray"]),
                     "Phase": b.switch("FLOAT", on, 0.0, cg.outputs["Phase"])})
    b.new_frame("Regions: id = normal map B (ID From Normal) or ID map[channel]; >= .8, .4-.6, .2-.4, none; region 0 none, 1 >= .8, "
                "2 .4-.6, 3 .2-.4, else everywhere", rows=10, color=(0.2, 0.15, 0.25))
    idm = channel(b, mx["ID Map"], mx["ID Map Alpha"], G["Shining ID Map Channel"])
    idv = b.switch("FLOAT", G["Shining ID From Normal"], b.switch("FLOAT", G["Shining ID Map"], 0.0, idm, "ID Map"),
                   b.sep(G["Normal Map"], "normal map B")[2], "ID From Normal")
    f1 = ge(b, idv, 0.8)
    f2 = b.m("MULTIPLY", ge(b, idv, 0.4), b.m("LESS_THAN", idv, 0.6))
    f3 = b.m("MULTIPLY", ge(b, idv, 0.2), b.m("LESS_THAN", idv, 0.4))
    f4 = b.m("MULTIPLY", ge(b, idv, 0.6), b.m("LESS_THAN", idv, 0.8))
    none = b.m("MAXIMUM", b.m("SUBTRACT", 1.0, b.m("ADD", b.m("ADD", f1, f2), b.m("ADD", f3, f4))), 0.0, label="no ID")
    vr, vg, vb = b.sep(G["Vertex Color"], "vertex colour")
    adds, sadds, alphas = [], [], []
    for k in range(1, 5):
        pre = "Shining Layer %d " % k
        b.new_frame("Layer %d: sample data by Sample, region, vertex colour mask (GI Shining Layer, off when unused)" % k, rows=10,
                    color=(0.15, 0.2, 0.25))
        si = b.m("MINIMUM", G[pre + "Sample"], 3.0)
        pick = {n: b.index_switch("VECTOR" if n == "Rand" else "FLOAT", si, [d[n] for d in data], n) for n in data[0]}
        reg = b.index_switch("FLOAT", b.m("MINIMUM", G[pre + "Region"], 4.0), [none, f1, f2, f3, 1.0], "region")
        vcm = b.sat(b.index_switch("FLOAT", b.m("MINIMUM", G[pre + "VCol Channel"], 4.0), [vr, vg, vb, G["Vertex Alpha"], 1.0], "vcol"))
        lg = b.group("GI Shining Layer", "Layer %d" % k, Region=reg, Time=t, Light__Dir=LI["Dir"],
                     VCol=b.switch("FLOAT", G[pre + "VCol Mask"], 1.0, vcm, "VCol Mask"))
        b.put(lg.inputs["N.V"], ndv)
        for n, v in pick.items():
            b.put(lg.inputs[n], v)
        for n, tp, d in SHINING_LAYER:
            if n not in ("On", "Sample", "Region", "VCol Channel", "Shape"):
                b.put(lg.inputs[n], G[pre + n])
        on = b.m("MULTIPLY", G[pre + "On"], G[pre + "Shape"], label="on, custom shape")
        adds.append(b.switch("RGBA", on, BLACK, lg.outputs["Add"], "layer %d" % k))
        sadds.append(b.switch("RGBA", on, BLACK, lg.outputs["Shadow Add"], "layer %d shadow" % k))
        alphas.append(b.switch("FLOAT", on, 0.0, lg.outputs["Alpha"], "layer %d alpha" % k))
    b.new_frame("Sum of the layers, added to the lit and shadow colours and the emission alpha (lit effect chain)", rows=10,
                color=(0.25, 0.2, 0.12))
    add, sadd, al = adds[0], sadds[0], alphas[0]
    for i in range(1, 4):
        add = b.v("ADD", add, adds[i])
        sadd = b.v("ADD", sadd, sadds[i])
        al = b.m("ADD", al, alphas[i])
    ci, co, cur = le_chain(b, G, "Shining", "Shining")
    new = {"Color": b.v("ADD", cur["Color"], add), "Shadow Color": b.v("ADD", cur["Shadow Color"], sadd),
           "Emission Alpha": b.m("ADD", cur["Emission Alpha"], al)}
    le_finish(b, g, go, G, "Shining", co, cur, new)
    finish(g, go, b)


def stockings_normal_group():
    g, gi, go, b = start("GI Stockings Normal")
    sock(g, "Stockings", IN, BO, False)
    sock(g, "Stockings Maps", IN, CL)
    sock(g, "LightMap Color", IN, C, (0.0, 0.5, 0.0))
    sock(g, "LightMap Alpha", IN, F, 0.0)
    sock(g, "Normal", IN, V)
    for n in ("Stocking UV Set", "Stocking Detail Scale", "Stocking Tiling Near", "Stocking Pattern Tiling"):
        tp, d = next((SOCK[t], d) for nn, t, d in STOCKINGS if nn == n)
        sock(g, n, IN, tp, d)
    sock(g, "Normal", OUT, V)
    sock(g, "Mask", OUT, F)
    G = gi.outputs
    b.new_frame("Stocking pixels: lightmap A in [.2, .4) (material ID 4); detail normal where lightmap B <= .95: xy = (detail.xy at "
                "UV x tiling near x 2 - 1) x scale, N = normalize(normalize(detail) + N)", rows=12, color=(0.2, 0.2, 0.2))
    a = G["LightMap Alpha"]
    mask = b.m("MULTIPLY", b.m("GREATER_THAN", a, 0.2 - 1e-4), b.m("LESS_THAN", a, 0.4), label="stocking pixels")
    mask = b.switch("FLOAT", G["Stockings"], 0.0, mask, "Stockings")
    uv = uv_set(b, G["Stocking UV Set"], 3, "stocking UV")
    mx = b.evaluate(G["Stockings Maps"], [("Near UV", "VECTOR", b.v("SCALE", uv, scale=G["Stocking Tiling Near"])), ("UV", "VECTOR", uv),
                                          ("Pattern UV", "VECTOR", b.v("SCALE", uv, scale=G["Stocking Pattern Tiling"]))],
                    list(STOCKING_MAPS), "stocking maps")
    nr, ng, _ = b.sep(mx["Near"], "detail xy")
    dx = b.m("MULTIPLY", b.m("MULTIPLY_ADD", nr, 2.0, -1.0), G["Stocking Detail Scale"])
    dy = b.m("MULTIPLY", b.m("MULTIPLY_ADD", ng, 2.0, -1.0), G["Stocking Detail Scale"])
    dz = b.m("SQRT", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, b.m("MINIMUM", b.m("ADD", b.m("MULTIPLY", dx, dx), b.m("MULTIPLY", dy, dy)), 1.0)), 0.0))
    nm = b.new("ShaderNodeNormalMap", "Detail normal", space="TANGENT")
    b.put(nm.inputs["Strength"], 1.0)
    b.put(nm.inputs["Color"], b.v("MULTIPLY_ADD", b.v("NORMALIZE", b.xyz(dx, dy, b.m("MAXIMUM", dz, 1e-4))), (0.5, 0.5, 0.5), (0.5, 0.5, 0.5)))
    n2 = b.v("NORMALIZE", b.v("ADD", nm.outputs["Normal"], b.v("NORMALIZE", G["Normal"])), label="detail + N")
    use = b.m("MULTIPLY", mask, b.m("LESS_THAN", b.sep(G["LightMap Color"], "lightmap B")[2], 0.95 + 1e-4))
    link(g, b.mixv(use, G["Normal"], n2, "stocking normal"), "Normal", go)
    link(g, mask, "Mask", go)
    finish(g, go, b)


def stockings_group():
    g, gi, go, b = start("GI Stockings")
    sock(g, "Stockings", IN, BO, False)
    sock(g, "Stockings Maps", IN, CL)
    sock(g, "Shade", IN, BU)
    sock(g, "Specular", IN, C, BLACK)
    sock(g, "Surface", IN, BU)
    sock(g, "Light", IN, BU)
    sock(g, "Mask", IN, F, 0.0)
    sock(g, "Ambient", IN, C, WHITE)
    for n, t, d in STOCKINGS:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Shade", OUT, BU)
    sock(g, "Specular", OUT, C)
    G = gi.outputs
    b.new_frame("Bundles", rows=3)
    SU = b.unbundle(G["Surface"], [("Normal", "VECTOR"), ("View", "VECTOR"), ("Spec Mask", "FLOAT"), ("Spec Thresh", "FLOAT")], "Surface")
    LI = b.unbundle(G["Light"], [("Dir", "VECTOR")], "Light")
    SH = b.unbundle(G["Shade"], SHADE, "Shade")
    b.new_frame("Stocking highlights: V' = normalize(V + up x shift), H = normalize(V' + L); smoothstep(sat((min(N.H^range, 1) - .5) / "
                "(sharpe - .5))) x scale x colour, main + detail", rows=12, color=(0.25, 0.25, 0.12))
    n = b.v("NORMALIZE", SU["Normal"])
    vx, vy, vz = b.sepxyz(SU["View"])
    vs = b.v("NORMALIZE", b.xyz(vx, vy, b.m("ADD", vz, G["Stocking Spec Shift"])), label="V'")
    nh = b.m("MAXIMUM", b.v("DOT_PRODUCT", n, b.v("NORMALIZE", b.v("ADD", vs, LI["Dir"]))), 1e-4, label="N.H'")
    spec = None
    for pre in ("Stocking Spec", "Stocking Detail Spec"):
        p = b.m("MINIMUM", b.m("POWER", nh, G[pre + " Range"]), 1.0)
        s = b.smooth01(b.m("DIVIDE", b.m("SUBTRACT", p, 0.5), b.m("SUBTRACT", G[pre + " Sharpe"], 0.5)))
        c = b.v("SCALE", G[pre + " Color"], scale=b.m("MULTIPLY", s, G[pre + " Scale"]))
        spec = c if spec is None else b.v("ADD", spec, c, label="stocking spec")
    b.new_frame("Fresnel bands on N.V: shadow = 1 - min(1, N.V^range); second fresnel s2 = 1 - min(1, N.V^range2) snapped by soft, "
                "w = sat(shadow + s2), colour lerp(shadow, second, s2); light = min(1, N.V^light range); spec fade by distance",
                rows=12, color=(0.15, 0.2, 0.25))
    nv = b.m("MAXIMUM", b.v("DOT_PRODUCT", n, SU["View"]), 0.001, label="N.V")
    sh = b.m("SUBTRACT", 1.0, b.m("MINIMUM", b.m("POWER", nv, G["Stocking Shadow Range"]), 1.0), label="shadow band")
    s2 = b.m("SUBTRACT", 1.0, b.m("MINIMUM", b.m("POWER", nv, G["Stocking Second Range"]), 1.0))
    soft = G["Stocking Second Soft"]
    s2 = b.m("MULTIPLY_ADD", soft, b.m("SUBTRACT", b.m("MULTIPLY", ge(b, s2, 0.5), soft), s2), s2, label="second band")
    w = b.switch("FLOAT", G["Stocking Second Fresnel"], sh, b.sat(b.m("ADD", sh, s2)), "Second Fresnel")
    scol = b.switch("RGBA", G["Stocking Second Fresnel"], G["Stocking Shadow Color"],
                    b.mixc(s2, G["Stocking Shadow Color"], G["Stocking Second Color"]), "Second Fresnel colour")
    lit_k = b.m("MINIMUM", b.m("POWER", nv, G["Stocking Light Range"]), 1.0, label="light band")
    cam = b.new("ShaderNodeVectorTransform", "camera position", vector_type="POINT", convert_from="CAMERA", convert_to="WORLD")
    b.put(cam.inputs["Vector"], (0.0, 0.0, 0.0))
    dist = b.v("DISTANCE", cam.outputs["Vector"], b.new("ShaderNodeNewGeometry").outputs["Position"])
    fade = b.mixf(b.sat(b.m("MULTIPLY", b.m("SUBTRACT", dist, G["Stocking Spec Distance"]), 2.0)), 1.0, G["Stocking Spec Fade"], "spec fade")
    b.new_frame("Pattern: m = sat(1 - detail.a + (scale (pattern.b - 1) + 1)), colour lerp(pattern colour, 1, m); lit side lerp(toon, "
                "sat(toon x light colour x light scale), (1 - lightmap B) x light) x pattern; shadow side lerp(pattern, sat(scale in "
                "shadow x dark colour x pattern), 1 - lightmap B)", rows=14, color=(0.25, 0.2, 0.15))
    uv = uv_set(b, G["Stocking UV Set"], 3, "stocking UV")
    mx = b.evaluate(G["Stockings Maps"], [("Near UV", "VECTOR", uv), ("UV", "VECTOR", uv),
                                          ("Pattern UV", "VECTOR", b.v("SCALE", uv, scale=G["Stocking Pattern Tiling"]))],
                    list(STOCKING_MAPS), "stocking maps")
    dw = mx["Detail Alpha"]
    pb = b.sep(mx["Pattern"], "pattern")[2]
    pp = b.m("MULTIPLY_ADD", G["Stocking Pattern Scale"], b.m("SUBTRACT", pb, 1.0), 1.0, label="pattern")
    pc = b.mixc(b.sat(b.m("ADD", b.m("SUBTRACT", 1.0, dw), pp)), G["Stocking Pattern Color"], WHITE, "pattern colour")
    ilb = b.m("SUBTRACT", 1.0, SU["Spec Thresh"], label="1 - lightmap B")
    dark = b.v("MULTIPLY", b.v("SCALE", G["Stocking Light Dark Color"], scale=G["Stocking Light Scale Shadow"]), pc)
    r13 = b.mixc(ilb, pc, b.v("MINIMUM", b.v("MAXIMUM", dark, (0.0, 0.0, 0.0)), (1.0, 1.0, 1.0)), "shadow side")
    toon = SH["Toon"]
    lc = b.v("SCALE", b.v("MULTIPLY", toon, G["Stocking Light Color"]), scale=G["Stocking Light Scale"])
    lc = b.v("MINIMUM", b.v("MAXIMUM", lc, (0.0, 0.0, 0.0)), (1.0, 1.0, 1.0))
    r15 = b.mixc(b.m("MULTIPLY", ilb, lit_k), toon, lc, "lit side")
    r16 = b.v("MULTIPLY", r15, pc, label="x pattern")
    r, gg, bb = b.sep(pc, "pattern rgb")
    kw = b.m("MULTIPLY", b.m("MINIMUM", b.m("MINIMUM", r, gg), bb), b.sat(b.m("MULTIPLY", b.m("SUBTRACT", 1.0, pp), dw)))
    lit = b.switch("RGBA", G["Stocking White"], r16, b.mixc(kw, r16, pc, "white"), "Stocking White")
    b.new_frame("Gradient: g = sat((uv - .5) x length + .5), type 0 g.v, 1 1 - g.v, 2 1 - v(1 - v), 3 1 - u(1 - u), 4 1 - g.u; colour "
                "lerp(light, dark, g) (or ramp), lit and shadow side lerp to it by strength", rows=12, color=(0.2, 0.15, 0.25))
    u, v, _ = b.sepxyz(uv)
    gl = G["Stocking Gradient Length"]
    gu = b.sat(b.m("MULTIPLY_ADD", b.m("SUBTRACT", u, 0.5), gl, 0.5))
    gv = b.sat(b.m("MULTIPLY_ADD", b.m("SUBTRACT", v, 0.5), gl, 0.5))
    sel = b.index_switch("FLOAT", b.m("MINIMUM", G["Stocking Gradient Type"], 5.0),
                         [gv, b.m("SUBTRACT", 1.0, gv), b.m("SUBTRACT", 1.0, b.m("MULTIPLY", gv, b.m("SUBTRACT", 1.0, gv))),
                          b.m("SUBTRACT", 1.0, b.m("MULTIPLY", gu, b.m("SUBTRACT", 1.0, gu))), b.m("SUBTRACT", 1.0, gu), 1.0], "gradient type")
    gc = b.mixc(sel, G["Stocking Gradient Light"], G["Stocking Gradient Dark"], "gradient")
    gc = b.mixc(G["Stocking Gradient Ramp"], gc, mx["Ramp"], "ramp colour")
    gs = G["Stocking Gradient Strength"]
    lit = b.switch("RGBA", G["Stocking Gradient"], lit, b.mixc(gs, lit, gc), "Stocking Gradient")
    r13 = b.switch("RGBA", G["Stocking Gradient"], r13, b.mixc(gs, r13, gc), "Stocking Gradient shadow")
    b.new_frame("Out: lit = sat(lerp(lit, lit x band colour, w)); shadow target x lerp(side, side x band colour, w) (x ambient by "
                "strength) where the detail alpha is not 0; spec = stocking spec x lightmap R x fade x pattern + toon spec",
                rows=12, color=(0.2, 0.22, 0.12))
    litf = b.mixc(w, lit, b.v("MULTIPLY", lit, scol))
    litf = b.v("MINIMUM", b.v("MAXIMUM", litf, (0.0, 0.0, 0.0)), (1.0, 1.0, 1.0), label="stocking lit")
    r8 = b.mixc(w, r13, b.v("MULTIPLY", r13, scol), "shadow mult")
    r8 = b.switch("RGBA", G["Stocking Ambient"], r8, b.mixc(G["Stocking Ambient Strength"], r8, b.v("MULTIPLY", r8, G["Ambient"])),
                  "Stocking Ambient")
    smul = b.mixc(b.m("MULTIPLY", G["Mask"], b.m("GREATER_THAN", dw, 0.0)), WHITE, b.v("MULTIPLY", pc, r8), "shadow x")
    spt = b.v("ADD", b.v("MULTIPLY", b.v("SCALE", spec, scale=b.m("MULTIPLY", SU["Spec Mask"], fade)), pc), G["Specular"], label="+ toon spec")
    msk = G["Mask"]
    new = b.bundle([("Toon", "RGBA", b.mixc(msk, toon, litf, "stocking toon")),
                    ("Shadow Color", "RGBA", b.v("MULTIPLY", SH["Shadow Color"], smul)), ("In Shadow", "FLOAT", SH["In Shadow"])], "Shade")
    link(g, b.switch("BUNDLE", G["Stockings"], G["Shade"], new, "Stockings"), "Shade", go)
    link(g, b.switch("RGBA", G["Stockings"], G["Specular"], b.mixc(msk, G["Specular"], spt, "stocking spec"), "Stockings spec"),
         "Specular", go)
    finish(g, go, b)


UBERCRYSTAL = [("Uber Crystal Refraction", "BOOLEAN", False), ("Uber Crystal IOR", "FLOAT", 1.5),
               ("Uber Crystal Internal", "BOOLEAN", False), ("Uber Crystal Tex Scale", "FLOAT", 1.0),
               ("Uber Crystal Power", "FLOAT", 1.0), ("Uber Crystal Internal Color", "RGBA", W3),
               ("Uber Crystal PBR", "BOOLEAN", False), ("Uber Crystal Metallic", "FLOAT", 0.0), ("Uber Crystal F0", "FLOAT", 0.04),
               ("Uber Crystal Roughness", "FLOAT", 0.5), ("Uber Crystal Spec Color", "RGBA", W3),
               ("Uber Crystal Cube", "BOOLEAN", False), ("Uber Crystal Cube Inverse", "BOOLEAN", False),
               ("Uber Crystal Cube Brightness", "FLOAT", 1.0), ("Uber Crystal MatCap", "BOOLEAN", False),
               ("Uber Crystal MatCap Size", "FLOAT", 1.0), ("Uber Crystal Face To Cam", "BOOLEAN", False), ("Uber Crystal MatCap Hue", "FLOAT", 0.0),
               ("Uber Crystal MatCap Intensity", "FLOAT", 1.0), ("Uber Crystal Fresnel", "BOOLEAN", False),
               ("Uber Crystal Fresnel Power", "FLOAT", 5.0), ("Uber Crystal Fresnel Scale", "FLOAT", 1.0),
               ("Uber Crystal Fresnel Invert", "BOOLEAN", False), ("Uber Crystal Fresnel Additive", "BOOLEAN", False),
               ("Uber Crystal Fresnel Color", "RGBA", W3), ("Uber Crystal Use Input", "INT", 0), ("Uber Crystal Alpha", "FLOAT", 1.0),
               ("Uber Crystal Blend Mode", "INT", 0), ("Uber Crystal HDR Protect", "BOOLEAN", False),
               ("Uber Crystal Base One", "BOOLEAN", True), ("Uber Crystal Mask Channel", "INT", 0),
               ("Uber Crystal Parallax", "BOOLEAN", False), ("Uber Crystal Parallax Tiling", "VECTOR", (1.0, 1.0, 0.0)),
               ("Uber Crystal Parallax Offset", "VECTOR", (0.0, 0.0, 0.0)), ("Uber Crystal Parallax Dispersion", "FLOAT", 0.0),
               ("Uber Crystal Parallax Tint", "RGBA", W3), ("Uber Crystal Parallax Mask", "BOOLEAN", False),
               ("Uber Crystal Parallax Mask Color", "RGBA", W3), ("Uber Crystal Parallax Flow", "BOOLEAN", False),
               ("Uber Crystal Parallax Flow Channel", "INT", 0), ("Uber Crystal Parallax Flow Speed", "FLOAT", 0.0),
               ("Uber Crystal Parallax Flow Distortion", "FLOAT", 0.5),
               ("Uber Crystal Parallax Flow Ramp", "VECTOR", (0.2, 0.3, 0.4)), ("Uber Crystal Parallax Flow Ramp W", "FLOAT", 0.6),
               ("Uber Crystal Parallax Blend", "FLOAT", 0.0)]


def uber_crystal_group():
    g, gi, go, b = start("GI Uber Crystal")
    sock(g, "Uber Crystal", IN, BO, False)
    sock(g, "Uber Crystal Maps", IN, CL)
    sock(g, "Normal", IN, V)
    sock(g, "Light", IN, BU)
    sock(g, "Surface", IN, BU)
    sock(g, "Normal Map", IN, C, (0.5, 0.5, 1.0))
    for n, t, d in UBERCRYSTAL:
        sock(g, n, IN, SOCK[t], d)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    G = gi.outputs
    P = lambda n: G["Uber Crystal " + n]
    b.new_frame("Inputs: N, V (to camera), L, UV0 tangent frame; Unity axes for the facet and cube directions", rows=8,
                color=(0.2, 0.2, 0.2))
    LI = b.unbundle(G["Light"], [("Dir", "VECTOR")], "Light")
    SU = b.unbundle(G["Surface"], [("ID", "FLOAT")], "Surface")
    geo = b.new("ShaderNodeNewGeometry")
    vw = geo.outputs["Incoming"]
    n = b.v("NORMALIZE", G["Normal"])
    tg = b.new("ShaderNodeTangent", "UV0 tangent", direction_type="UV_MAP", uv_map="UV0").outputs["Tangent"]
    bt = b.v("CROSS_PRODUCT", n, tg, label="bitangent")
    b.new_frame("Refraction r = refract(-V, N, 1 / IOR) (0 on total reflection); fake internal light: d = r (or N) in Unity axes, "
                "cube-face UV of d x floor(tex scale), facet normal f, |V . (T.f, B.f, N.f)|^power x colour", rows=14,
                color=(0.15, 0.2, 0.25))
    eta = b.m("DIVIDE", 1.0, b.m("MAXIMUM", P("IOR"), 1e-4))
    c = b.v("DOT_PRODUCT", b.v("SCALE", vw, scale=-1.0), n)
    k = b.m("SUBTRACT", 1.0, b.m("MULTIPLY", b.m("MULTIPLY", eta, eta), b.m("SUBTRACT", 1.0, b.m("MULTIPLY", c, c))))
    rr = b.v("SUBTRACT", b.v("SCALE", vw, scale=b.m("MULTIPLY", eta, -1.0)),
             b.v("SCALE", n, scale=b.m("ADD", b.m("MULTIPLY", eta, c), b.m("SQRT", b.m("MAXIMUM", k, 0.0)))), label="refract")
    rr = b.v("SCALE", rr, scale=ge(b, k, 0.0))
    dvec = b.switch("VECTOR", P("Refraction"), n, rr, "Refraction")
    b.new_frame("Facet UV", rows=12, color=(0.15, 0.2, 0.25))
    ux, uy, uz = b.sepxyz(b.v("NORMALIZE", unity_axes(b, dvec)))
    ax, ay, az = b.m("ABSOLUTE", ux), b.m("ABSOLUTE", uy), b.m("ABSOLUTE", uz)
    mx = ge(b, ax, b.m("MAXIMUM", ay, az), "x major")
    my = ge(b, ay, b.m("MAXIMUM", ax, az), "y major")
    mz = ge(b, az, b.m("MAXIMUM", ax, ay), "z major")
    sx = lambda a, d: b.m("DIVIDE", a, b.m("MAXIMUM", d, 1e-6))
    fu = b.m("ADD", b.m("ADD", b.m("MULTIPLY", mx, sx(uz, ax)), b.m("MULTIPLY", my, sx(ux, ay))), b.m("MULTIPLY", mz, sx(ux, az)))
    fv = b.m("ADD", b.m("ADD", b.m("MULTIPLY", mx, sx(uy, ax)), b.m("MULTIPLY", my, sx(uz, ay))), b.m("MULTIPLY", mz, sx(uy, az)))
    ts = b.m("FLOOR", P("Tex Scale"))
    fuv = b.xyz(b.m("MULTIPLY", b.m("MULTIPLY_ADD", fu, 0.5, 0.5), ts), b.m("MULTIPLY", b.m("MULTIPLY_ADD", fv, 0.5, 0.5), ts), 0.0, "facet UV")
    b.new_frame("Cube and matcap UV", rows=10, color=(0.15, 0.2, 0.25))
    cvw = b.v("SCALE", vw, scale=b.switch("FLOAT", P("Cube Inverse"), 1.0, -1.0, "Cube Inverse"))
    rq = b.v("SUBTRACT", cvw, b.v("SCALE", n, scale=b.m("MULTIPLY", b.v("DOT_PRODUCT", cvw, n), 2.0)), label="cube dir")
    vt = b.new("ShaderNodeVectorTransform", vector_type="NORMAL", convert_from="WORLD", convert_to="CAMERA")
    b.put(vt.inputs["Vector"], n)
    cx, cy, _ = b.sepxyz(vt.outputs[0])
    cam = b.new("ShaderNodeVectorTransform", "camera position", vector_type="POINT", convert_from="CAMERA", convert_to="WORLD")
    b.put(cam.inputs["Vector"], (0.0, 0.0, 0.0))
    dcam = b.v("SUBTRACT", cam.outputs["Vector"], b.new("ShaderNodeObjectInfo").outputs["Location"], label="object to camera")
    dx_, dy_, _ = b.sepxyz(dcam)
    rgt = b.v("NORMALIZE", b.xyz(b.m("MULTIPLY", dy_, -1.0), dx_, 0.0), label="face right")
    upv = b.v("CROSS_PRODUCT", b.v("NORMALIZE", dcam), rgt, label="face up")
    cx = b.switch("FLOAT", P("Face To Cam"), cx, b.v("DOT_PRODUCT", n, rgt), "Face To Cam x")
    cy = b.switch("FLOAT", P("Face To Cam"), cy, b.v("DOT_PRODUCT", n, upv), "Face To Cam y")
    sz = b.m("MULTIPLY", P("MatCap Size"), 0.5)
    muv = b.xyz(b.m("MULTIPLY_ADD", cx, sz, 0.5), b.m("MULTIPLY_ADD", cy, sz, 0.5), 0.0, "matcap UV")
    b.new_frame("Parallax UVs (TransparentCrystal): UV0 x ST - dispersion; mask at sat(UV0); flow on (v - .5, u - .5) of the "
                "ST UV (sat(UV0) when the mask is on): u = frac((2 r)^distortion - frac(speed x 2 t)), v = atan2 / 2 pi + .5",
                rows=14, color=(0.2, 0.22, 0.12))
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    pst = b.v("MULTIPLY_ADD", uv0, P("Parallax Tiling"), P("Parallax Offset"), label="UV0 x ST")
    disp = P("Parallax Dispersion")
    puv = b.v("SUBTRACT", pst, b.xyz(disp, disp, 0.0, "dispersion"), label="parallax UV")
    u0, v0, _ = b.sepxyz(uv0)
    muv0 = b.xyz(b.sat(u0), b.sat(v0), 0.0, "sat(UV0)")
    fsrc = b.switch("VECTOR", P("Parallax Mask"), pst, muv0, "flow source")
    fu_, fv_, _ = b.sepxyz(fsrc)
    dy, dx = b.m("SUBTRACT", fv_, 0.5), b.m("SUBTRACT", fu_, 0.5)
    rr = b.m("MULTIPLY", b.m("SQRT", b.m("ADD", b.m("MULTIPLY", dx, dx), b.m("MULTIPLY", dy, dy))), 2.0, label="2 r")
    ang = b.m("MULTIPLY_ADD", b.m("ARCTAN2", dy, dx), 0.159154943, 0.5, label="angle / 2 pi + .5")
    tz = b.m("FRACT", b.m("MULTIPLY", b.m("MULTIPLY", fx_time(b), 2.0), P("Parallax Flow Speed")), label="frac(speed _Time.z)")
    ru = b.m("FRACT", b.m("SUBTRACT", b.m("POWER", b.m("MAXIMUM", rr, 1e-6), P("Parallax Flow Distortion")), tz))
    fluv = b.xyz(ru, b.m("FRACT", ang), 0.0, "flow UV")
    mp = b.evaluate(G["Uber Crystal Maps"], [("Facet UV", "VECTOR", fuv), ("MatCap UV", "VECTOR", muv), ("Cube Dir", "VECTOR", rq),
                                            ("Parallax UV", "VECTOR", puv), ("Parallax Mask UV", "VECTOR", muv0),
                                            ("Parallax Flow UV", "VECTOR", fluv)],
                    list(UBERCRYSTAL_MAPS), "crystal maps")
    b.new_frame("Internal light", rows=10, color=(0.15, 0.2, 0.25))
    fr, fg, _ = b.sep(mp["Facet"], "facet xy")
    fxn, fyn = b.m("MULTIPLY_ADD", fr, 2.0, -1.0), b.m("MULTIPLY_ADD", fg, 2.0, -1.0)
    fzn = b.m("SQRT", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, b.m("MINIMUM", b.m("ADD", b.m("MULTIPLY", fxn, fxn), b.m("MULTIPLY", fyn, fyn)), 1.0)), 0.0))
    fn_ = b.v("NORMALIZE", b.xyz(fxn, fyn, fzn), label="facet normal")
    tf = b.xyz(b.v("DOT_PRODUCT", tg, fn_), b.v("DOT_PRODUCT", bt, fn_), b.v("DOT_PRODUCT", n, fn_), label="(T.f, B.f, N.f)")
    il = b.m("POWER", b.m("MAXIMUM", b.m("ABSOLUTE", b.v("DOT_PRODUCT", vw, tf)), 1e-6), P("Power"), label="internal")
    eff = b.switch("RGBA", P("Internal"), BLACK, b.v("SCALE", P("Internal Color"), scale=il), "Internal")
    b.new_frame("Parallax colour: B x tint (mask alpha >= .5: mask colour); flow max(ramp(2 r) x tint x channel, colour); "
                "x blend amount, added with PBR, cube and matcap", rows=12, color=(0.2, 0.22, 0.12))
    pc = b.v("SCALE", P("Parallax Tint"), scale=b.sep(mp["Parallax"], "parallax B")[2], label="B x tint")
    pm = b.m("MULTIPLY", ge(b, mp["Parallax Mask"], 0.5), b.switch("FLOAT", P("Parallax Mask"), 0.0, 1.0, "Parallax Mask"))
    pc = b.mixc(pm, pc, P("Parallax Mask Color"), "mask colour")
    fr_, fg_, fb_ = b.sep(mp["Parallax Flow"], "flow rgb")
    fa_ = mp["Parallax Flow Alpha"]
    fch = P("Parallax Flow Channel")
    fone = b.index_switch("FLOAT", b.m("SUBTRACT", b.m("MINIMUM", b.m("MAXIMUM", fch, 1.0), 4.0), 1.0), [fr_, fg_, fb_, fa_], "flow channel")
    fsel = b.switch("RGBA", ge(b, fch, 0.5), mp["Parallax Flow"], b.xyz(fone, fone, fone, "channel"), "flow rgb or one")
    rx, ry, rz = b.sepxyz(P("Parallax Flow Ramp"))
    rw = P("Parallax Flow Ramp W")
    ra = b.sat(b.m("DIVIDE", b.m("SUBTRACT", rr, rx), b.m("ADD", b.m("SUBTRACT", ry, rx), 1e-4)))
    rb = b.sat(b.m("DIVIDE", b.m("SUBTRACT", rr, rw), b.m("ADD", b.m("SUBTRACT", rz, rw), 1e-4)))
    flow = b.v("MULTIPLY", b.v("SCALE", P("Parallax Tint"), scale=b.m("MULTIPLY", ra, rb)), fsel, label="flow")
    pc = b.switch("RGBA", P("Parallax Flow"), pc, b.v("MAXIMUM", flow, pc), "Parallax Flow")
    eff = b.v("ADD", eff, b.switch("RGBA", P("Parallax"), BLACK, b.v("SCALE", pc, scale=P("Parallax Blend")), "Parallax"))
    b.new_frame("PBR (GGX D x F, a2 = roughness^4, F0 (1 - metallic)) x spec colour x max(0, N.L); cube x brightness; matcap hue "
                "rotation about grey by the hue angle x sat(intensity x A); fresnel lerp to colour (+ or x)", rows=14,
                color=(0.25, 0.25, 0.12))
    a2 = b.m("POWER", P("Roughness"), 4.0)
    f0 = b.m("MULTIPLY", P("F0"), b.m("SUBTRACT", 1.0, P("Metallic")))
    gg = b.group("GI GGX", Normal=n, View=vw, Light=LI["Dir"], A2=a2, F0=f0).outputs["Value"]
    pbr = b.v("SCALE", P("Spec Color"), scale=b.m("MULTIPLY", gg, b.m("MAXIMUM", b.v("DOT_PRODUCT", n, LI["Dir"]), 0.0)))
    eff = b.v("ADD", eff, b.switch("RGBA", P("PBR"), BLACK, pbr, "PBR"))
    eff = b.v("ADD", eff, b.switch("RGBA", P("Cube"), BLACK, b.v("SCALE", mp["Cube"], scale=P("Cube Brightness")), "Cube"))
    mc = mp["MatCap"]
    s3 = 0.577350259
    kk = (s3, s3, s3)
    hc, hs = b.m("COSINE", P("MatCap Hue")), b.m("SINE", P("MatCap Hue"))
    kxc = b.v("CROSS_PRODUCT", kk, mc)
    rot = b.v("ADD", b.v("ADD", b.v("SCALE", mc, scale=hc), b.v("SCALE", kxc, scale=hs)),
              b.v("SCALE", kk, scale=b.m("MULTIPLY", b.v("DOT_PRODUCT", kk, mc), b.m("SUBTRACT", 1.0, hc))), label="hue rotation")
    mcf = b.v("SCALE", rot, scale=b.sat(b.m("MULTIPLY", P("MatCap Intensity"), mp["MatCap Alpha"])))
    eff = b.v("ADD", eff, b.switch("RGBA", P("MatCap"), BLACK, mcf, "MatCap"))
    fw = b.sat(b.m("MULTIPLY", P("Fresnel Scale"), b.m("POWER", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, b.m("MINIMUM", b.m("ABSOLUTE",
                b.v("DOT_PRODUCT", vw, n)), 1.0)), 1e-4), P("Fresnel Power"))))
    fw = b.switch("FLOAT", P("Fresnel Invert"), fw, b.m("SUBTRACT", 1.0, fw), "Fresnel Invert")
    ft = b.switch("RGBA", P("Fresnel Additive"), b.v("MULTIPLY", P("Fresnel Color"), eff), b.v("ADD", P("Fresnel Color"), eff), "Fresnel Additive")
    eff = b.switch("RGBA", P("Fresnel"), eff, b.mixc(fw, eff, ft, "fresnel"), "Fresnel")
    eff = b.v("MULTIPLY", b.v("SCALE", eff, scale=fx_bright(b)), fx_tint(b), label="live tint")
    b.new_frame("Blend into the lit and shadow colours: mode 0 replace, 1 multiply, 2 overlay, 3 screen (others: replace); weight = "
                "alpha x (use input 0: 1, 1: normal map B, n: material ID n - 1)", rows=12, color=(0.22, 0.15, 0.2))
    ui = P("Use Input")
    nb = b.switch("FLOAT", b.m("COMPARE", P("Mask Channel"), 0.0, 0.01), 1.0, b.sep(G["Normal Map"], "normal map B")[2], "mask channel 0")
    nb = b.switch("FLOAT", P("Base One"), 0.0, nb, "Base One")
    wsel = b.index_switch("FLOAT", b.m("MINIMUM", ui, 2.0), [1.0, nb,
                                                            b.m("COMPARE", SU["ID"], b.m("SUBTRACT", ui, 1.0), 0.01)], "use input")
    w = b.m("MULTIPLY", P("Alpha"), wsel, label="crystal weight")
    ci, co, cur = le_chain(b, G, "Uber Crystal", "Uber Crystal")
    new = {}
    for nm_ in ("Color", "Shadow Color"):
        new[nm_] = b.group("GI Blend Mode", "crystal " + nm_[:6], Base=cur[nm_], Top=eff, Amount=w, Mode=P("Blend Mode"),
                           HDR__Protect=P("HDR Protect")).outputs["Color"]
    le_finish(b, g, go, G, "Uber Crystal", co, cur, new)
    finish(g, go, b)


SDFCRACK = [(n, t, d) for n, t, d, k in SDFCRACK_SPEC]
V2 = [(n, t, d) for n, t, d, k in V2_SPEC]
YUVEYE = [(n, t, d) for n, t, d, k in YUVEYE_SPEC]
DEYE = [(n, t, d) for n, t, d, k in DEYE_SPEC]
SKINTONE = [(n, t, d) for n, t, d, k in SKINTONE_SPEC]
DLERP = [(n, t, d) for n, t, d, k in DLERP_SPEC]
CUTMASK = [(n, t, d) for n, t, d, k in CUTMASK_SPEC]
TRACK = [(n, t, d) for n, t, d, k in TRACK_SPEC]
DSIMPLE = [(n, t, d) for n, t, d, k in DSIMPLE_SPEC]
WANIMAL = [(n, t, d) for n, t, d, k in WANIMAL_SPEC]
MAGNETIC = [(n, t, d) for n, t, d, k in MAGNETIC_SPEC]
TINT_BLEND = [(n, t, d) for n, t, d, k in TINT_BLEND_SPEC]
FNOISE = [(n, t, d) for n, t, d, k in FNOISE_SPEC] + [("Fresnel Noise Mask", "RGBA", (1.0, 1.0, 1.0, 1.0)),
                                                     ("Fresnel Noise Tex", "BOOLEAN", False)]


def tint_blend_group():
    g, gi, go, b = start("GI Tint Blend")
    sock(g, "Surface", IN, BU)
    sock(g, "ID Params", IN, BU)
    sock(g, "Main Tex", IN, C, WHITE)
    sock(g, "Vertex Color", IN, C, WHITE)
    sock(g, "Vertex Alpha", IN, F, 1.0)
    for n, t, d in TINT_BLEND:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Surface", OUT, BU)
    G = gi.outputs
    b.new_frame("Effect blend on the ID tint (no-fresnel Uber shaders, e.g. Magnetic): o = sat(opacity x raw vertex "
                "colour[ch]); mode 1 keeps the tint, mode 2 lerps to (c <= .5 ? c : 1 - c), other modes lerp to white; "
                "albedo = main x blended tint", rows=8, color=(0.2, 0.2, 0.15))
    o = b.sat(b.m("MULTIPLY", G["Tint Blend Opacity"], channel(b, G["Vertex Color"], G["Vertex Alpha"], G["Tint Blend Channel"])))
    c = b.unbundle(G["ID Params"], [("Color", "RGBA")], "ID tint")["Color"]
    folded = b.new("ShaderNodeCombineColor")
    for i, ch in enumerate(b.sep(c)):
        b.link(b.mixf(b.m("GREATER_THAN", ch, 0.5), ch, b.m("SUBTRACT", 1.0, ch)), folded.inputs[i])
    to_white = b.mixc(o, c, WHITE, "to white")
    m2 = b.mixc(o, c, folded.outputs[0], "mode 2")
    bt = b.index_switch("RGBA", G["Tint Blend Mode"], [to_white, c, m2, to_white, to_white, to_white, to_white, to_white, to_white],
                        "blend mode")
    su = b.unbundle(G["Surface"], SURF, "Surface")
    alb = b.v("MULTIPLY", G["Main Tex"], bt, label="main x blended tint")
    alb = b.switch("RGBA", G["Tint Blend"], su["Albedo"], alb, "Tint Blend")
    link(g, b.bundle([(n, t, alb if n == "Albedo" else su[n]) for n, t in SURF], "Surface"), "Surface", go)
    finish(g, go, b)


def magnetic_group():
    g, gi, go, b = start("GI Magnetic")
    sock(g, "Magnetic Maps", IN, CL)
    sock(g, "Magnetic Warp", IN, CL)
    sock(g, "Surface", IN, BU)
    sock(g, "LightMap Alpha", IN, F, 0.0)
    for n, t, d in MAGNETIC:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Post Add", OUT, C)
    G = gi.outputs
    b.new_frame("Magnetic UVs (Character_Uber_Magnetic): m = lerp(uv0, uv1, Magnetic UV); warp = tex(m * warp ST.xy + "
                "frac(t * warp ST.zw)).xy; uv = m * tiling + frac(t * speed) + warp * warp scale", rows=6,
                color=(0.15, 0.2, 0.25))
    t = fx_time(b)
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    uv1 = b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"]
    muv = b.mixv(G["Magnetic UV"], uv0, uv1, "magnetic source UV")
    wuv = b.v("MULTIPLY_ADD", muv, G["Mag Warp Tex Scale"], b.v("FRACTION", b.v("SCALE", G["Mag Warp Speed"], scale=t)),
              label="warp UV")
    wp = b.evaluate(G["Magnetic Warp"], [("Warp UV", "VECTOR", wuv)], [("Warp", "RGBA")], "warp")["Warp"]
    wx, wy = b.sep(wp)[:2]
    spd = b.v("FRACTION", b.v("SCALE", b.xyz(G["Magnetic Speed X"], G["Magnetic Speed Y"], 0.0), scale=t), label="frac(t * speed)")
    suv = b.v("ADD", b.v("MULTIPLY_ADD", muv, b.xyz(G["Magnetic Tiling"], G["Magnetic Tiling"], 0.0), spd),
              b.v("SCALE", b.xyz(wx, wy, 0.0), scale=G["Magnetic Warp Scale"]), label="magnetic UV")
    mg = b.evaluate(G["Magnetic Maps"], [("Magnetic UV", "VECTOR", suv)], [("Magnetic", "RGBA")], "magnetic")["Magnetic"]
    b.new_frame("Added after the lights: tex.rgb * colour * scale * (lightmap A > .8) * raw vertex B + emission colour * "
                "scale * albedo * main alpha", rows=6, color=(0.2, 0.15, 0.25))
    su = b.unbundle(G["Surface"], [("Albedo", "RGBA"), ("Alpha", "FLOAT")], "surface")
    idm = b.m("GREATER_THAN", G["LightMap Alpha"], 0.8, label="lightmap A > .8")
    vb = b.m("POWER", b.sep(b.new("ShaderNodeVertexColor", "Vertex colour", layer_name="").outputs["Color"])[2], 1.0 / 2.2,
             label="raw vertex B")
    k = b.m("MULTIPLY", b.m("MULTIPLY", G["Magnetic Scale"], idm), vb, label="scale x ID x vertex B")
    glow = b.v("SCALE", b.v("MULTIPLY", mg, G["Magnetic Color"]), scale=k, label="magnetic glow")
    em = b.v("SCALE", b.v("MULTIPLY", G["Magnetic Emission"], su["Albedo"]),
             scale=b.m("MULTIPLY", G["Mag Emission Scale"], su["Alpha"]), label="emission tint")
    link(g, b.switch("RGBA", G["Magnetic"], BLACK, b.v("ADD", glow, em), "Magnetic"), "Post Add", go)
    finish(g, go, b)


def track_group():
    g, gi, go, b = start("GI Track")
    sock(g, "Track Maps", IN, CL)
    for n, t in TEXIN:
        sock(g, n, IN, SOCK[t])
    for n, t, d in TRACK:
        sock(g, n, IN, SOCK[t], d)
    for n, t in TEXIN:
        sock(g, n, OUT, SOCK[t])
    sock(g, "Track Normal", OUT, V)
    sock(g, "Track Mask", OUT, F)
    G = gi.outputs
    b.new_frame("Track UV (Character_Uber_Track): uv0 * ST.xy + ST.zw; u += right offset where the Unity object axis "
                "(x, y, z, 1 by Split Axis) > Split, else left offset", rows=6, color=(0.15, 0.2, 0.25))
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    uv = b.v("MULTIPLY_ADD", uv0, G["Track Tiling"], G["Track Offset"], label="track UV")
    px, py, pz = b.sepxyz(unity_axes(b, b.new("ShaderNodeTexCoord").outputs["Object"]))
    pa = b.index_switch("FLOAT", G["Track Split Axis"], [px, py, pz, 1.0], "split axis")
    off = b.mixf(b.m("GREATER_THAN", pa, G["Track Split"]), G["Track Left Offset"], G["Track Right Offset"], "side offset")
    tuv = b.v("ADD", uv, b.xyz(off, 0.0, 0.0), label="scrolled UV")
    tm = b.evaluate(G["Track Maps"], [("Track UV", "VECTOR", tuv)], list(TRACK_MAPS), "track maps")
    b.new_frame("Tread pixels (vertex colour G < .1, raw byte): track main, lightmap and normal replace the body ones; "
                "normal = normalize(rg * 2 - 1, max(.001, 1 - scale)), z > .99 keeps the mesh normal", rows=7,
                color=(0.2, 0.15, 0.25))
    vg = b.sep(b.new("ShaderNodeVertexColor", "Vertex colour", layer_name="").outputs["Color"])[1]
    mk = b.m("LESS_THAN", b.m("POWER", vg, 1.0 / 2.2), 0.1, label="G < .1")
    mk = b.switch("FLOAT", G["Track"], 0.0, mk, "Track")
    nr, ng = b.sep(tm["Track Normal"])[:2]
    tz = b.m("MAXIMUM", b.m("SUBTRACT", 1.0, G["Track Normal Scale"]), 0.001)
    tn = b.v("NORMALIZE", b.xyz(b.m("MULTIPLY_ADD", nr, 2.0, -1.0), b.m("MULTIPLY_ADD", ng, 2.0, -1.0), tz))
    nm = b.new("ShaderNodeNormalMap", "Track normal", space="TANGENT", uv_map="UV0")
    b.put(nm.inputs["Strength"], 1.0)
    b.put(nm.inputs["Color"], b.v("MULTIPLY_ADD", tn, (0.5, 0.5, 0.5), (0.5, 0.5, 0.5)))
    geo = b.new("ShaderNodeNewGeometry")
    tnorm = b.mixv(b.m("GREATER_THAN", b.sepxyz(tn)[2], 0.99), nm.outputs["Normal"], geo.outputs["Normal"], "z > .99")
    link(g, b.mixc(mk, G["Main Tex"], tm["Track Main"], "track main"), "Main Tex", go)
    link(g, G["Main Alpha"], "Main Alpha", go)
    link(g, b.mixc(mk, G["LightMap Color"], tm["Track LightMap"], "track lightmap"), "LightMap Color", go)
    link(g, b.mixf(mk, G["LightMap Alpha"], tm["Track LightMap Alpha"], "track lightmap A"), "LightMap Alpha", go)
    link(g, b.mixc(mk, G["LightMap Smooth"], tm["Track LightMap"], "track lightmap S"), "LightMap Smooth", go)
    link(g, tnorm, "Track Normal", go)
    link(g, mk, "Track Mask", go)
    finish(g, go, b)


def devourer_simple_group():
    g, gi, go, b = start("GI Devourer Simple")
    sock(g, "Devourer Simple Maps", IN, CL)
    sock(g, "Main Tex", IN, C, WHITE)
    sock(g, "Vertex Color", IN, C, WHITE)
    sock(g, "Normal", IN, V)
    sock(g, "Hit Rim", IN, BO, False)
    for n, t, d in DSIMPLE + HIT_RIM:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Main Tex", OUT, C)
    G = gi.outputs
    b.new_frame("Monster_Devourer_Simple space: raw object position and normal in Unity axes, time, UV0, UV1.v, N.V, "
                "camera distance to the object origin, screen = (window * 2 - 1) * distance", rows=8, color=(0.2, 0.2, 0.2))
    t = fx_time(b)
    tc = b.new("ShaderNodeTexCoord")
    P = unity_axes(b, tc.outputs["Object"])
    Nu = unity_axes(b, tc.outputs["Normal"])
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    v1 = b.sepxyz(b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"])[1]
    geo = b.new("ShaderNodeNewGeometry")
    ndv = b.v("DOT_PRODUCT", b.v("NORMALIZE", G["Normal"]), geo.outputs["Incoming"], label="NV")
    cpos = b.new("ShaderNodeVectorTransform", "camera position", vector_type="POINT", convert_from="CAMERA", convert_to="WORLD")
    b.put(cpos.inputs["Vector"], (0.0, 0.0, 0.0))
    dist = b.v("DISTANCE", cpos.outputs["Vector"], b.new("ShaderNodeObjectInfo").outputs["Location"], label="camera distance")
    scr = b.v("SCALE", b.v("MULTIPLY_ADD", tc.outputs["Window"], (2.0, 2.0, 0.0), (-1.0, -1.0, 0.0)), scale=dist, label="screen")
    vg = b.sep(G["Vertex Color"], "vertex colour G")[1]
    n2 = b.v("MULTIPLY", Nu, Nu)
    n4 = b.v("MULTIPLY", n2, n2)
    w = b.v("DIVIDE", n4, b.xyz(*[b.m("MAXIMUM", b.v("DOT_PRODUCT", n4, (1.0, 1.0, 1.0)), 1e-6)] * 3), label="|n|^4 weights")
    wx, wy, wz = b.sepxyz(w)

    def tri(name, tiling, offset, speed, shift):
        c = b.v("ADD", b.v("MULTIPLY_ADD", P, tiling, offset), b.v("FRACTION", b.v("SCALE", speed, scale=t)), label="c")
        if shift is not None:
            c = b.v("ADD", c, b.xyz(shift, shift, shift), label="+ disturb")
        cx, cy, cz = b.sepxyz(c)
        ncz = b.m("MULTIPLY", cz, -1.0)
        col = None
        for uv, wk in ((b.xyz(ncz, cy, 0.0), wx), (b.xyz(ncz, cx, 0.0), wy), (b.xyz(cy, cx, 0.0), wz)):
            smp = b.evaluate(G["Devourer Simple Maps"], [(name + " UV", "VECTOR", uv)], [(name, "RGBA")], name.lower() + " map")
            cc = b.v("SCALE", smp[name], scale=wk)
            col = cc if col is None else b.v("ADD", col, cc)
        return col

    b.new_frame("Disturb noise: object triplanar (-z, y) (-z, x) (y, x), |n|^4 weights; shifts star, glitter and gold wave; "
                "gold mask = sat(brightness d) ^ contrast", rows=7, color=(0.2, 0.15, 0.25))
    dr = b.sep(tri("Disturb", G["Disturb Tiling"], (0.0, 0.0, 0.0), G["Disturb Speed"], None))[0]
    d = b.switch("FLOAT", G["Disturb Noise"], 0.0, dr, "Disturb Noise")
    gm = b.switch("FLOAT", G["Disturb Noise"], 1.0,
                  b.m("POWER", b.sat(b.m("MULTIPLY", G["Gold Mask Brightness"], dr)), G["Gold Mask Contrast"]), "gold mask")
    b.new_frame("Stars: A = object triplanar star x colour, B = star 2 (UV0 or screen) x colour; UV lerp colour on UV1.v, "
                "mode 0 multiply, 1 add, 2 lerp by weight", rows=8, color=(0.15, 0.2, 0.25))
    a = b.v("MULTIPLY", tri("Star", G["Simple Star Tiling"], G["Simple Star Offset"], G["Simple Star Speed"],
                            b.m("MULTIPLY", d, G["Disturb Star Scale"])), G["Simple Star Color"], label="A")
    suv = b.switch("VECTOR", G["Simple Star 2 Screen"], uv0, scr, "Star 2 screen UV")
    suv = b.v("ADD", b.v("MULTIPLY", suv, G["Simple Star 2 Tiling"]),
              b.v("FRACTION", b.v("SCALE", G["Simple Star 2 Speed"], scale=t)), label="star 2 UV")
    s2 = b.evaluate(G["Devourer Simple Maps"], [("Star 2 UV", "VECTOR", suv)], [("Star 2", "RGBA")], "star 2 map")["Star 2"]
    s2 = b.switch("RGBA", G["Simple Star 2 White"], s2, WHITE, "no texture: white")
    bb = b.v("MULTIPLY", s2, G["Simple Star 2 Color"], label="B")
    sft = G["Simple UV Lerp Soft"]
    tt = b.sat(b.m("DIVIDE", b.m("SUBTRACT", v1, b.m("SUBTRACT", G["Simple UV Lerp Range"], sft)),
                   b.m("MAXIMUM", b.m("MULTIPLY", sft, 2.0), 1e-5)))
    cu = b.mixc(tt, G["Simple UV Lerp Color 1"], G["Simple UV Lerp Color 2"], "UV lerp colour")
    k0 = b.m("SUBTRACT", 1.0, G["Simple UV Lerp Blend"])
    cu = b.mixc(b.switch("FLOAT", G["Simple UV Lerp Skip G"], 1.0, vg, "skip by G"), b.xyz(k0, k0, k0), cu, "skip by G")
    wl = G["Simple UV Lerp Weight"]
    a = b.index_switch("RGBA", G["Simple UV Lerp Blend"], [b.v("MULTIPLY", cu, a), b.v("ADD", cu, a), b.mixc(wl, a, cu, "lerp A")],
                       "UV lerp A")
    bb = b.index_switch("RGBA", G["Simple UV Lerp Blend"], [b.v("MULTIPLY", cu, bb), b.v("ADD", cu, bb), b.mixc(wl, bb, cu, "lerp B")],
                        "UV lerp B")
    b.new_frame("Colour glitter on A: glitter(UV0 * tiling + frac(t * speed) + disturb).rga, sparks = two screen mask taps "
                "(.b) moving by frac(tiling * t * freq); A * (1 + noise) + (dots g + sparks r) x tint", rows=9,
                color=(0.25, 0.2, 0.15))
    guv = b.v("ADD", b.v("ADD", b.v("MULTIPLY", uv0, G["Glitter Tiling"]), b.v("FRACTION", b.v("SCALE", G["Glitter Speed"], scale=t))),
              b.xyz(*[b.m("MULTIPLY", d, G["Disturb Glitter Scale"])] * 2, 0.0), label="glitter UV")
    gl = b.evaluate(G["Devourer Simple Maps"], [("Glitter UV", "VECTOR", guv)], [("Glitter", "RGBA"), ("Glitter Alpha", "FLOAT")],
                    "glitter map")
    gx, gy = b.sep(gl["Glitter"])[:2]
    o = b.v("FRACTION", b.v("SCALE", G["Spark Mask Tiling"], scale=b.m("MULTIPLY", t, G["Spark Frequency"])), label="spark offset")
    sm = b.v("MULTIPLY", scr, G["Spark Mask Tiling"])
    taps = [b.sep(b.evaluate(G["Devourer Simple Maps"], [("Glitter UV", "VECTOR", b.v(op, sm, o))], [("Glitter", "RGBA")],
                             "spark mask")["Glitter"])[2] for op in ("ADD", "SUBTRACT")]
    sp = b.m("MULTIPLY", b.m("MULTIPLY", taps[0], taps[1]), gx, label="sparks")
    lum = b.v("DOT_PRODUCT", a, (0.299, 0.587, 0.114), label="luma")
    nn = b.m("MULTIPLY_ADD", gl["Glitter Alpha"], 2.0, -1.0)
    k = b.m("MULTIPLY_ADD", b.m("MULTIPLY", nn, b.m("SUBTRACT", 1.0, b.sat(b.m("MULTIPLY", G["Spark Noise Range"], lum)))),
            G["Spark Noise Intensity"], 1.0, label="1 + noise")
    tb = b.mixc(G["Glitter By Color"], b.xyz(lum, lum, lum), a, "tint base")
    add = b.v("MULTIPLY", b.v("ADD", b.v("SCALE", G["Dots Tint"], scale=gy), b.v("SCALE", G["Spark Tint"], scale=sp)), tb)
    a = b.switch("RGBA", G["Color Glitter"], a, b.v("ADD", b.v("SCALE", a, scale=k), add), "Color Glitter")
    b.new_frame("Gold wave: object triplanar wave (.r) x colour alpha x gold mask lerps A to the wave colour; then lerp(B, A, "
                "sat(R weight mask.r)), lerp(., B colour, B weight mask.b)", rows=8, color=(0.25, 0.15, 0.12))
    gw = b.sep(tri("Gold Wave", G["Gold Wave Tiling"], G["Gold Wave Offset"], G["Gold Wave Speed"],
                   b.m("MULTIPLY", d, G["Disturb Wave Scale"])))[0]
    gw = b.m("MULTIPLY", b.m("MULTIPLY", gw, G["Gold Wave Strength"]), gm, label="wave")
    a = b.switch("RGBA", G["Gold Wave"], a, b.mixc(gw, a, G["Gold Wave Color"], "gold wave"), "Gold Wave")
    muv = b.v("MULTIPLY_ADD", uv0, G["Simple Mask Tiling"], G["Simple Mask Offset"], label="mask UV")
    mr, _, mb = b.sep(b.evaluate(G["Devourer Simple Maps"], [("Star Mask UV", "VECTOR", muv)], [("Star Mask", "RGBA")],
                                 "star mask")["Star Mask"])[:3]
    c = b.mixc(b.sat(b.m("MULTIPLY", G["Simple Mask R Weight"], mr)), bb, a, "mask R")
    c = b.mixc(b.m("MULTIPLY", G["Simple Mask B Weight"], mb), c, G["Simple Mask B Color"], "mask B")
    b.new_frame("Hit rim (1 - sat(NV))^power x colour; distance tint smoothstep((dist - start) / fade); live Effects "
                "brightness / tint; replaces the main texture (shadowed, x _Color in Surface)", rows=7, color=(0.2, 0.2, 0.12))
    f = b.m("MAXIMUM", b.m("SUBTRACT", 1.0, b.sat(ndv)), 1e-4, label="1 - sat(NV)")
    c = b.v("ADD", c, b.switch("RGBA", G["Hit Rim"], BLACK, b.v("SCALE", G["Hit Rim Color"], scale=b.m("POWER", f, G["Hit Rim Power"])),
                               "Hit Rim"))
    dt = b.sat(b.m("DIVIDE", b.m("SUBTRACT", dist, G["Tint Start Distance"]), b.m("MAXIMUM", G["Tint Fade Distance"], 1e-5)))
    dt = b.m("MULTIPLY", b.m("MULTIPLY", dt, dt), b.m("MULTIPLY_ADD", dt, -2.0, 3.0), label="smoothstep")
    c = b.switch("RGBA", G["Distance Tint"], c, b.mixc(dt, c, b.v("MULTIPLY", c, G["Distance Tint Color"]), "distance tint"),
                 "Distance Tint")
    c = b.v("SCALE", b.v("MULTIPLY", c, fx_tint(b)), scale=fx_bright(b), label="live brightness and tint")
    link(g, b.switch("RGBA", G["Devourer Simple"], G["Main Tex"], c, "Devourer Simple"), "Main Tex", go)
    finish(g, go, b)


def water_animal_group():
    g, gi, go, b = start("GI Water Animal")
    sock(g, "Water Animal Maps", IN, CL)
    sock(g, "Main Tex", IN, C, WHITE)
    sock(g, "Normal", IN, V)
    for n, t, d in WANIMAL:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Main Tex", OUT, C)
    sock(g, "Keep", OUT, F)
    G = gi.outputs
    M = G["Water Animal Maps"]
    b.new_frame("Monster_WaterAnimal1 space: time, UV0, UV1, N.V; every map is UV * ST + frac(t * speed)", rows=6,
                color=(0.2, 0.2, 0.2))
    t = fx_time(b)
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    uv1 = b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"]
    v1 = b.sepxyz(uv1)[1]
    ndv = b.v("DOT_PRODUCT", b.v("NORMALIZE", G["Normal"]), b.new("ShaderNodeNewGeometry").outputs["Incoming"], label="NV")

    def coords(uv, pre, shift=None):
        c = b.v("ADD", b.v("MULTIPLY_ADD", uv, G[pre + " Tiling"], G[pre + " Offset"]),
                b.v("FRACTION", b.v("SCALE", G[pre + " Speed"], scale=t)), label=pre.lower() + " UV")
        return c if shift is None else b.v("ADD", c, b.xyz(shift, shift, 0.0), label="+ noise")

    def tap(name, uv, outs):
        return b.evaluate(M, [(name + " UV", "VECTOR", uv)], outs, name.lower() + " map")

    b.new_frame("Water body: noise(UV1).r shifts the main texture; lerp(light x main, dark x main, sat(soft x (1 - v1)^range)) "
                "+ ripple(UV1).r^2 x colour x scale x that range", rows=8, color=(0.12, 0.2, 0.28))
    n = b.sep(tap("Noise", coords(uv1, "Water Noise"), [("Noise", "RGBA")])["Noise"])[0]
    muv = b.v("ADD", uv0, b.xyz(*[b.m("MULTIPLY", n, G["Water Main Shift"])] * 2, 0.0), label="main UV")
    mc = tap("Main", muv, [("Water Main", "RGBA")])["Water Main"]
    k = b.m("POWER", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, v1), 1e-4), G["Water Ripple Range"])
    k = b.sat(b.m("MULTIPLY", k, G["Water Ripple Soft"], label="ripple range"))
    c = b.mixc(k, b.v("MULTIPLY", G["Water Light Color"], mc), b.v("MULTIPLY", G["Water Dark Color"], mc), "light to dark")
    r = b.sep(tap("Ripple", coords(uv1, "Water Ripple"), [("Ripple", "RGBA")])["Ripple"])[0]
    r = b.m("MULTIPLY", b.m("MULTIPLY", r, r), b.m("MULTIPLY", G["Water Ripple Scale"], k), label="ripple")
    c = b.v("ADD", c, b.v("SCALE", G["Water Ripple Color"], scale=r))
    b.new_frame("Drops and palette: p = min(1, palette(UV1)[channel]^3), drop(UV0).r x scale + palette colour x scale, "
                "both shifted by noise x palette shift; rim lerps to rim colour by sat(scale x (1 - NV)^power)", rows=8,
                color=(0.15, 0.22, 0.25))
    sh = b.m("MULTIPLY", n, G["Water Palette Shift"], label="noise shift")
    pt = tap("Palette", coords(uv1, "Water Palette", sh), [("Palette", "RGBA"), ("Palette Alpha", "FLOAT")])
    pr, pg, pb = b.sep(pt["Palette"])[:3]
    p = b.index_switch("FLOAT", G["Water Palette Channel"], [pr, pg, pb, pt["Palette Alpha"]], "palette channel")
    p = b.m("MINIMUM", b.m("POWER", b.m("MAXIMUM", p, 1e-4), 3.0), 1.0, label="palette ^ 3")
    dr = b.sep(tap("Drop", coords(uv0, "Water Drop", sh), [("Drop", "RGBA")])["Drop"])[0]
    dc = b.v("ADD", b.v("SCALE", G["Water Palette Color"], scale=G["Water Palette Scale"]),
             b.xyz(*[b.m("MULTIPLY", dr, G["Water Drop Scale"])] * 3), label="drop colour")
    c = b.v("ADD", c, b.v("SCALE", dc, scale=p))
    f = b.m("POWER", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, ndv), 1e-4), G["Water Rim Power"])
    f = b.sat(b.m("MULTIPLY", f, G["Water Rim Scale"], label="rim"))
    c = b.mixc(f, c, b.v("SCALE", G["Water Rim Color"], scale=G["Water Rim Brightness"]), "rim colour")
    c = b.v("SCALE", b.v("MULTIPLY", c, fx_tint(b)), scale=fx_bright(b), label="live brightness and tint")
    link(g, b.switch("RGBA", G["Water Animal"], G["Main Tex"], c, "Water Animal"), "Main Tex", go)
    b.new_frame("Dissolve cut: d = sat(dissolve(UV0)[channel] - (dissolve x 2 - 1)); discard where d < .001", rows=5,
                color=(0.22, 0.15, 0.2))
    dt = tap("Dissolve", coords(uv0, "Water Dissolve"), [("Dissolve", "RGBA"), ("Dissolve Alpha", "FLOAT")])
    xr, xg, xb = b.sep(dt["Dissolve"])[:3]
    d = b.index_switch("FLOAT", G["Water Dissolve Channel"], [xr, xg, xb, dt["Dissolve Alpha"]], "dissolve channel")
    d = b.sat(b.m("SUBTRACT", d, b.m("MULTIPLY_ADD", G["Water Dissolve"], 2.0, -1.0)))
    keep = b.m("SUBTRACT", 1.0, b.m("LESS_THAN", d, 0.001), label="keep")
    link(g, b.switch("FLOAT", G["Water Animal"], 1.0, keep, "Water Animal"), "Keep", go)
    finish(g, go, b)


def cutoff_mask_group():
    g, gi, go, b = start("GI Cutoff Mask")
    sock(g, "Cutoff Mask Maps", IN, CL)
    for n, t, d in CUTMASK:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Keep", OUT, F)
    G = gi.outputs
    b.new_frame("Mask UV (CutoffMask, WildHuntSDFCrack): uv0 (modes 0, 1, 3), screen (2), uv1 (4); * ST + frac(t * speed); "
                "object noise frac(tan(seed * L) * (y + z))", rows=7, color=(0.15, 0.2, 0.25))
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    uv1 = b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"]
    win = b.new("ShaderNodeTexCoord").outputs["Window"]
    uv = b.index_switch("VECTOR", G["Cutoff Mask UV"], [uv0, uv0, win, uv0, uv1], "mask UV")
    t = fx_time(b)
    sc = b.xyz(b.m("FRACT", b.m("MULTIPLY", t, G["Cutoff Mask Speed U"])), b.m("FRACT", b.m("MULTIPLY", t, G["Cutoff Mask Speed V"])), 0.0)
    x, y = b.sepxyz(b.v("ADD", b.v("MULTIPLY_ADD", uv, G["Cutoff Mask Tiling"], G["Cutoff Mask Offset"]), sc, label="mask coords"))[:2]
    ox, oy, oz = b.sepxyz(unity_axes(b, b.new("ShaderNodeObjectInfo").outputs["Location"]))
    p1 = b.m("ADD", oy, oz, label="y + z")
    ln = b.m("MULTIPLY", b.v("LENGTH", b.xyz(p1, b.m("ADD", oz, ox), 0.0)), 0.618034, label="L")
    n1 = b.m("MAXIMUM", b.m("FRACT", b.m("MULTIPLY", b.m("TANGENT", b.m("MULTIPLY", G["Cutoff Mask Seed"], ln)), p1)), 1e-4)
    n2 = b.m("MAXIMUM", b.m("FRACT", b.m("MULTIPLY", b.m("TANGENT", b.m("MULTIPLY", b.m("ADD", G["Cutoff Mask Seed"], 3.14159274), ln)), p1)), 1e-4)
    mx, my = b.sepxyz(G["Cutoff Mask Noise UV"])[:2]
    x = b.switch("FLOAT", G["Cutoff Mask Noise"], x, b.m("ADD", x, b.m("MULTIPLY", b.m("MULTIPLY", n1, b.sat(mx)), G["Cutoff Mask Noise Amount"])), "noise x")
    y = b.switch("FLOAT", G["Cutoff Mask Noise"], y, b.m("ADD", y, b.m("MULTIPLY", b.m("MULTIPLY", n2, b.sat(my)), G["Cutoff Mask Noise Amount"])), "noise y")
    b.new_frame("Cut: m = mask[channel] * brightness (+ 1 in add mode); discard where m < .001", rows=5, color=(0.22, 0.15, 0.2))
    tm = b.evaluate(G["Cutoff Mask Maps"], [("Mask Coords", "VECTOR", b.xyz(x, y, 0.0))], list(CUTMASK_MAPS), "mask")
    r, gg, bb = b.sep(tm["Cutoff Mask"])[:3]
    m = b.index_switch("FLOAT", G["Cutoff Mask Channel"], [r, gg, bb, tm["Cutoff Mask Alpha"]], "mask channel")
    m = b.m("MULTIPLY", m, G["Cutoff Mask Brightness"], label="x brightness")
    m = b.switch("FLOAT", G["Cutoff Mask Add One"], m, b.m("ADD", m, 1.0), "Cutoff Mask Add One")
    keep = b.m("SUBTRACT", 1.0, b.m("LESS_THAN", m, 0.001), label="keep")
    link(g, b.switch("FLOAT", G["Cutoff Mask"], 1.0, keep, "Cutoff Mask"), "Keep", go)
    finish(g, go, b)


SDISS = [("Status Dissolve Color", "RGBA", (3.1392, 2.6938, 0.3866, 1.0)), ("Status Dissolve Pattern Scale", "VECTOR", (2.0, 2.0, 0.0)),
         ("Status Dissolve Surface Glow", "FLOAT", 0.12), ("Status Dissolve Edge Sharpness", "FLOAT", 8.0),
         ("Status Dissolve Edge Noise", "FLOAT", 0.12), ("Status Dissolve Noise Scale", "FLOAT", 6.0)]


def status_dissolve_group():
    g, gi, go, b = start("GI Status Dissolve")
    sock(g, "Status Dissolve", IN, BO, False)
    sock(g, "Status Dissolve Maps", IN, CL)
    for n, t, d in SDISS:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Normal", IN, V)
    sock(g, "Keep", OUT, F)
    sock(g, "Emission", OUT, C)
    G = gi.outputs
    b.new_frame("Start side: object gi_fx_status_dir (unit world axis, default -Z = from the feet up); model box gi_status_lo / "
                "gi_status_hi (world axes, from each object's origin); h = (max - P.d) / (max - min), 0 where it starts",
                rows=8, color=(0.15, 0.2, 0.25))
    vt = b.new("ShaderNodeVectorTransform", "object to world axes", vector_type="VECTOR", convert_from="OBJECT", convert_to="WORLD")
    b.link(b.new("ShaderNodeTexCoord").outputs["Object"], vt.inputs["Vector"])
    P = vt.outputs["Vector"]
    da = b.attr("gi_fx_status_dir", "OBJECT").outputs["Vector"]
    d = b.switch("VECTOR", b.m("GREATER_THAN", b.v("LENGTH", da), 0.5), (0.0, 0.0, -1.0), b.v("NORMALIZE", da), "start side set")
    lo = b.attr("gi_status_lo", "OBJECT").outputs["Vector"]
    hi = b.attr("gi_status_hi", "OBJECT").outputs["Vector"]
    one = (1.0, 1.0, 1.0)
    mn = b.v("DOT_PRODUCT", b.v("MINIMUM", b.v("MULTIPLY", lo, d), b.v("MULTIPLY", hi, d)), one)
    mx = b.v("DOT_PRODUCT", b.v("MAXIMUM", b.v("MULTIPLY", lo, d), b.v("MULTIPLY", hi, d)), one)
    hd = b.m("DIVIDE", b.m("SUBTRACT", mx, b.v("DOT_PRODUCT", P, d)), b.m("MAXIMUM", b.m("SUBTRACT", mx, mn), 1e-4), label="h from side")
    b.new_frame("Start object (gi_fx_status_from_object 1): h = distance to gi_fx_status_origin / distance to the model's "
                "farthest box corner, so it spreads out from the object", rows=6, color=(0.15, 0.2, 0.25))
    E = b.attr("gi_fx_status_origin", "OBJECT").outputs["Vector"]
    O = b.new("ShaderNodeObjectInfo").outputs["Location"]
    Pw = b.new("ShaderNodeNewGeometry").outputs["Position"]
    far = b.v("LENGTH", b.v("MAXIMUM", b.v("ABSOLUTE", b.v("SUBTRACT", b.v("ADD", O, lo), E)),
                             b.v("ABSOLUTE", b.v("SUBTRACT", b.v("ADD", O, hi), E))))
    ho = b.m("DIVIDE", b.v("DISTANCE", Pw, E), b.m("MAXIMUM", far, 1e-4), label="h from object")
    h = b.mixf(b.sat(b.attr("gi_fx_status_from_object", "OBJECT").outputs["Fac"]), hd, ho)
    nz = b.new("ShaderNodeTexNoise", "edge noise", noise_dimensions="3D")
    b.link(b.new("ShaderNodeTexCoord").outputs["Object"], nz.inputs["Vector"])
    b.put(nz.inputs["Scale"], G["Status Dissolve Noise Scale"])
    nz.inputs["Detail"].default_value = 4.0
    h = b.m("MULTIPLY_ADD", b.m("SUBTRACT", nz.outputs["Fac"], 0.5), G["Status Dissolve Edge Noise"], h, label="ragged h")
    v = b.m("SUBTRACT", 1.0, b.sat(b.m("ADD", b.attr("gi_fx_status_delta", "OBJECT").outputs["Fac"], 1.0)), label="dissolve value")
    b.new_frame("WeaponsDissolve: dissolve (u0, value * 2.1 + h - 1), cut r < .001; burning edge sat(2 g)^sharpness; surface "
                "glow ((1 - N.V)^3 * 1.1 + grain.r) * (sin((value - .25) * 6.28) + 1) / 2 x Surface Glow", rows=9,
                color=(0.2, 0.15, 0.25))
    u0 = b.sepxyz(b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"])[0]
    duv = b.xyz(u0, b.m("ADD", b.m("MULTIPLY_ADD", v, 2.1, h), -1.0), 0.0, label="dissolve UV")
    puv = b.v("SCALE", b.v("MULTIPLY", b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"], G["Status Dissolve Pattern Scale"]),
              scale=b.m("ADD", b.attr("gi_fx_status_size_delta", "OBJECT").outputs["Fac"], 1.0), label="pattern UV")
    smp = b.evaluate(G["Status Dissolve Maps"], [("Dissolve UV", "VECTOR", duv), ("Pattern UV", "VECTOR", puv)],
                     list(STATUS_DISSOLVE_MAPS), "dissolve maps")
    dr, dg, _ = b.sep(smp["Dissolve"])
    pr = b.sep(smp["Pattern"])[0]
    ndv = b.v("DOT_PRODUCT", b.v("NORMALIZE", G["Normal"]), b.new("ShaderNodeNewGeometry").outputs["Incoming"])
    fres = b.m("MAXIMUM", b.m("SUBTRACT", 1.0, ndv), 1e-4, label="1 - N.V")
    wave = b.m("MULTIPLY", b.m("ADD", b.m("SINE", b.m("MULTIPLY", b.m("SUBTRACT", v, 0.25), 6.28)), 1.0), 0.5, label="wave")
    surf = b.m("MULTIPLY", b.m("MULTIPLY", b.m("MULTIPLY_ADD", b.m("POWER", fres, 3.0), 1.1, pr), wave), G["Status Dissolve Surface Glow"],
               label="surface glow")
    edge = b.m("POWER", b.sat(b.m("MULTIPLY", dg, 2.0)), G["Status Dissolve Edge Sharpness"], label="burning edge")
    e = b.m("ADD", surf, edge, label="glow")
    sgc = b.v("ADD", b.attr("gi_fx_status_glow_color_delta", "OBJECT").outputs["Vector"], (1.0, 1.0, 1.0), label="live glow colour")
    sgl = b.m("ADD", b.attr("gi_fx_status_glow_delta", "OBJECT").outputs["Fac"], 1.0, label="live glow")
    em = b.v("SCALE", b.v("MULTIPLY", G["Status Dissolve Color"], sgc), scale=b.m("MULTIPLY", e, sgl), label="dissolve glow")
    keep = b.m("SUBTRACT", 1.0, b.m("LESS_THAN", dr, 0.001), label="keep")
    link(g, b.switch("FLOAT", G["Status Dissolve"], 1.0, keep, "Status Dissolve"), "Keep", go)
    link(g, b.switch("RGBA", G["Status Dissolve"], BLACK, em, "Status Dissolve"), "Emission", go)
    finish(g, go, b)

def dissolve_lerp_group():
    g, gi, go, b = start("GI Dissolve Lerp")
    sock(g, "Dissolve Lerp Maps", IN, CL)
    sock(g, "Main Tex", IN, C, WHITE)
    sock(g, "Main Alpha", IN, F, 1.0)
    for n, t, d in DLERP:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Main Tex", OUT, C)
    sock(g, "Main Alpha", OUT, F)
    G = gi.outputs
    b.new_frame("Base One UV: uv[0-3] * ST.xy + ST.zw + frac(t * speed); ramp mode reads (frac(t * speed u) + uv.x, "
                "ramp row)", rows=6, color=(0.15, 0.2, 0.25))
    uvs = [b.new("ShaderNodeUVMap", "UV%d" % k, uv_map="UV%d" % k).outputs["UV"] for k in range(4)]
    t = fx_time(b)
    su = b.m("FRACT", b.m("MULTIPLY", t, G["Base One Speed U"]), label="scroll u")
    sv = b.m("FRACT", b.m("MULTIPLY", t, G["Base One Speed V"]), label="scroll v")
    buv = b.index_switch("VECTOR", G["Base One UV"], uvs, "base one UV")
    bco = b.v("ADD", b.v("MULTIPLY_ADD", buv, G["Base One Tiling"], G["Base One Offset"]), b.xyz(su, sv, 0.0), label="base one coords")
    rco = b.xyz(b.m("ADD", su, b.sepxyz(buv)[0]), G["Base One Ramp Row"], 0.0, label="ramp coords")
    b.new_frame("Lerp noise UV: uv0 / uv1 * ST + frac(t * speed) + shift + uv1 * random; swap, clamp; object noise "
                "frac(tan(seed * L) * (y + z)) from the Unity object position", rows=8, color=(0.2, 0.15, 0.25))
    luv = b.mixv(b.m("COMPARE", G["Lerp UV"], 1.0, 0.5), uvs[0], uvs[1], "lerp UV")
    pu, pv = b.sepxyz(b.v("MULTIPLY_ADD", luv, G["Lerp Tiling"], G["Lerp Offset"]))[:2]
    u1, v1 = b.sepxyz(uvs[1])[:2]
    pu = b.m("ADD", pu, b.m("ADD", b.m("FRACT", b.m("MULTIPLY", t, G["Lerp Speed U"])), b.m("MULTIPLY_ADD", u1, G["Lerp Random U"], G["Lerp Shift U"])), label="u")
    pv = b.m("ADD", pv, b.m("ADD", b.m("FRACT", b.m("MULTIPLY", t, G["Lerp Speed V"])), b.m("MULTIPLY_ADD", v1, G["Lerp Random V"], G["Lerp Shift V"])), label="v")
    sw = G["Lerp Swap UV"]
    x = b.switch("FLOAT", sw, pu, pv, "swap x")
    y = b.switch("FLOAT", sw, pv, pu, "swap y")
    x = b.mixf(G["Lerp Clamp U"], x, b.sat(x), "clamp u")
    y = b.mixf(G["Lerp Clamp V"], y, b.sat(y), "clamp v")
    ox, oy, oz = b.sepxyz(unity_axes(b, b.new("ShaderNodeObjectInfo").outputs["Location"]))
    p1 = b.m("ADD", oy, oz, label="y + z")
    p2 = b.m("ADD", oz, ox, label="z + x")
    ln = b.m("MULTIPLY", b.v("LENGTH", b.xyz(p1, p2, 0.0)), 0.618034, label="L")
    n1 = b.m("MAXIMUM", b.m("FRACT", b.m("MULTIPLY", b.m("TANGENT", b.m("MULTIPLY", G["Lerp Noise Seed"], ln)), p1)), 1e-4)
    n2 = b.m("MAXIMUM", b.m("FRACT", b.m("MULTIPLY", b.m("TANGENT", b.m("MULTIPLY", b.m("ADD", G["Lerp Noise Seed"], 3.14159274), ln)), p1)), 1e-4)
    mx, my = b.sepxyz(G["Lerp Noise Mask"])[:2]
    nx = b.m("MULTIPLY", b.m("MULTIPLY", n1, b.sat(mx)), G["Lerp Noise Amount"])
    ny = b.m("MULTIPLY", b.m("MULTIPLY", n2, b.sat(my)), G["Lerp Noise Amount"])
    x = b.switch("FLOAT", G["Lerp Object Noise"], x, b.m("ADD", x, nx), "object noise x")
    y = b.switch("FLOAT", G["Lerp Object Noise"], y, b.m("ADD", y, ny), "object noise y")
    tm = b.evaluate(G["Dissolve Lerp Maps"], [("Base One Coords", "VECTOR", bco), ("Ramp Coords", "VECTOR", rco),
                                              ("Lerp Coords", "VECTOR", b.xyz(x, y, 0.0))], list(DLERP_MAPS), "lerp maps")
    nr, ng, nb = b.sep(tm["Lerp Noise"])[:3]
    n = b.sat(b.index_switch("FLOAT", G["Lerp Channel"], [nr, ng, nb, tm["Lerp Noise Alpha"]], "noise channel"))
    b.new_frame("Direction mask: world / object dot(pos, dir), uv0.x, uv0.y, uv1.x, uv1.y (inverted by toggles); m = "
                "(mask + bias) * tint; d = min(intensity, 1 - sat(m * ramp.z - ramp.w)); no mask: d = intensity", rows=8,
                color=(0.25, 0.2, 0.15))
    vb = b.sep(b.powc(b.new("ShaderNodeVertexColor", "Vertex colour", layer_name="").outputs["Color"], 1.0 / 2.2, "raw bytes"))[2]
    tv = b.mixf(b.m("GREATER_THAN", G["Lerp Vertex Tint"], 1.95), vb, 1.0, "tint value")
    ut = b.m("GREATER_THAN", G["Lerp Vertex Tint"], 0.9, label="use tint")
    dn = b.v("NORMALIZE", G["Lerp Mask Dir"])
    geo = b.new("ShaderNodeNewGeometry")
    wp = unity_axes(b, b.v("SUBTRACT", geo.outputs["Position"], b.new("ShaderNodeObjectInfo").outputs["Location"]))
    m0 = b.v("DOT_PRODUCT", wp, dn, label="world dir")
    m1 = b.v("DOT_PRODUCT", unity_axes(b, b.new("ShaderNodeTexCoord").outputs["Object"]), dn, label="object dir")
    u0, v0 = b.sepxyz(uvs[0])[:2]
    inv = lambda tog, c: b.switch("FLOAT", G[tog], c, b.m("SUBTRACT", 1.0, c), tog)
    mm = b.index_switch("FLOAT", G["Lerp Mask Mode"], [m0, m1, inv("Lerp Invert U", u0), inv("Lerp Invert V", v0),
                                                         inv("Lerp Invert V", u1), inv("Lerp Invert V", v1), 1.0], "mask mode")
    m = b.m("ADD", mm, G["Lerp Mask Bias"])
    m = b.mixf(ut, m, b.m("MULTIPLY", m, tv), "x tint")
    rz, rw = b.sepxyz(G["Lerp Mask Ramp"])[:2]
    dm = b.m("MINIMUM", G["Lerp Intensity"], b.m("SUBTRACT", 1.0, b.sat(b.m("MULTIPLY_ADD", m, rz, b.m("MULTIPLY", rw, -1.0)))))
    dn0 = b.mixf(ut, G["Lerp Intensity"], b.m("MULTIPLY", b.m("SUBTRACT", 1.0, tv), G["Lerp Intensity"]), "no mask")
    d = b.sat(b.switch("FLOAT", G["Lerp Mask"], dn0, dm, "Lerp Mask"))
    b.new_frame("Lerp: e = sat((n - 2 d + W) / W); edge = lerp(C1, C2, sat(e * cr.z - cr.w)) * (1 - sat(e * ar.z - ar.w)); "
                "main = lerp(main, base one, e) + edge; alpha = lerp(main A, base one A, e)", rows=8, color=(0.2, 0.22, 0.12))
    w = b.sat(G["Lerp Edge Width"])
    e = b.sat(b.m("DIVIDE", b.m("ADD", b.m("MULTIPLY_ADD", d, -2.0, n), w), b.m("MAXIMUM", w, 1e-5)), )
    cz, cw = b.sepxyz(G["Lerp Edge Color Ramp"])[:2]
    az, aw = b.sepxyz(G["Lerp Edge Alpha Ramp"])[:2]
    cr = b.sat(b.m("MULTIPLY_ADD", e, cz, b.m("MULTIPLY", cw, -1.0)))
    ar = b.sat(b.m("MULTIPLY_ADD", e, az, b.m("MULTIPLY", aw, -1.0)))
    edge = b.v("SCALE", b.mixc(cr, G["Lerp Edge Color 1"], G["Lerp Edge Color 2"], "edge colour"), scale=b.m("SUBTRACT", 1.0, ar))
    rm = G["Base One From Ramp"]
    b1 = b.switch("RGBA", rm, tm["Base One"], tm["Base One Ramp"], "Base One From Ramp")
    b1a = b.switch("FLOAT", rm, tm["Base One Alpha"], tm["Base One Ramp Alpha"], "ramp alpha")
    col = b.v("ADD", b.mixc(e, G["Main Tex"], b1, "two tex lerp"), edge, label="plus edge")
    on = G["Dissolve Lerp"]
    link(g, b.switch("RGBA", on, G["Main Tex"], col, "Dissolve Lerp"), "Main Tex", go)
    link(g, b.switch("FLOAT", on, G["Main Alpha"], b.mixf(e, G["Main Alpha"], b1a, "alpha lerp"), "lerp alpha"), "Main Alpha", go)
    finish(g, go, b)


def yuv_eye_group():
    g, gi, go, b = start("GI YUV Eye")
    sock(g, "YUV Eye Maps", IN, CL)
    sock(g, "Main Tex", IN, C, WHITE)
    for n, t, d in YUVEYE:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Main Tex", OUT, C)
    G = gi.outputs
    b.new_frame("YUV eye blend (ZiBaiEye, ENABLE_YUV_EYE_BLEND_ON): Y = luma(main); chroma - .5 gives U, V sets (2x, 2y) "
                "and (2z, 2w); U, V = lerp(set 1, set 2, min(blend, 1)); R = Y + 1.14 V, G = Y - .395 U - .581 V, "
                "B = Y + 2.03 U; lerp to the main colour by sat(blend - 1); blend 2 = untouched", rows=10,
                color=(0.2, 0.15, 0.25))
    uvs = [b.new("ShaderNodeUVMap", "UV%d" % k, uv_map="UV%d" % k).outputs["UV"] for k in range(4)]
    uv = b.index_switch("VECTOR", G["Chroma UV"], uvs, "chroma UV")
    cm = b.evaluate(G["YUV Eye Maps"], [("Chroma UV", "VECTOR", uv)], list(YUVEYE_MAPS), "chroma")
    cx, cy, cz = b.sep(cm["Chroma"])[:3]
    cw = cm["Chroma Alpha"]
    two = lambda c: b.m("MULTIPLY_ADD", c, 2.0, -1.0)
    k = b.m("MINIMUM", G["Personality Blend"], 1.0, label="set blend")
    u = b.mixf(k, two(cx), two(cz), "U")
    v = b.mixf(k, two(cy), two(cw), "V")
    y = b.v("DOT_PRODUCT", G["Main Tex"], (0.299, 0.587, 0.114), label="Y")
    r = b.sat(b.m("MULTIPLY_ADD", v, 1.13983, y))
    gg = b.sat(b.m("SUBTRACT", b.m("SUBTRACT", y, b.m("MULTIPLY", u, 0.39465)), b.m("MULTIPLY", v, 0.5806)))
    bb = b.sat(b.m("MULTIPLY_ADD", u, 2.03211, y))
    rgb = b.new("ShaderNodeCombineColor")
    for i, c in enumerate((r, gg, bb)):
        b.link(c, rgb.inputs[i])
    col = b.mixc(b.sat(b.m("SUBTRACT", G["Personality Blend"], 1.0)), rgb.outputs[0], G["Main Tex"], "back to main")
    col = b.switch("RGBA", b.m("LESS_THAN", G["Personality Blend"], 1.99), G["Main Tex"], col, "blend < 1.99")
    link(g, b.switch("RGBA", G["YUV Eye"], G["Main Tex"], col, "YUV Eye"), "Main Tex", go)
    finish(g, go, b)


def skin_tone_group():
    g, gi, go, b = start("GI Skin Tone")
    sock(g, "Main Tex", IN, C, WHITE)
    sock(g, "LightMap Color", IN, C, (0.0, 0.5, 0.0))
    sock(g, "LightMap Smooth", IN, C, (0.0, 0.5, 0.0))
    for n, t, d in SKINTONE:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Main Tex", OUT, C)
    sock(g, "LightMap Color", OUT, C)
    sock(g, "LightMap Smooth", OUT, C)
    G = gi.outputs
    b.new_frame("Miliastra skin (Character_Ugc_Skin / _Face): tone = lerp(_SkinTintSecondColor, _SkinTintColor, main R); "
                "body: main G is the shadow AO (raw byte); face: lerp(main, tone, 1 - lightmap B), nose highlight lerp(c, 1, "
                "lightmap R x (smoothstep(sat(1.43 dot(c, (.0397, .458, .0061)))) .99 + .01)), off when the tone is already painted; "
                "face lightmap: G > .5 picks the face map (moved to R for GI Surface)",
                rows=9, color=(0.25, 0.2, 0.15))
    mr, mg, mb = b.sep(G["Main Tex"])
    toned = b.mixc(mr, G["Skin Tint Second Color"], G["Skin Tint Color"], "tone from main R")
    ao = b.m("MULTIPLY_ADD", b.m("POWER", b.m("MAXIMUM", mg, 0.0), 1.0 / 2.4), 1.055, -0.055, label="main G as raw byte")
    lm_body = b.xyz(0.0, ao, 0.0, label="AO lightmap")
    lr, lg, lb = b.sep(G["LightMap Color"])
    face = b.mixc(b.m("SUBTRACT", 1.0, lb), G["Main Tex"], toned, "tone where lightmap B < 1")
    br = b.sat(b.m("MULTIPLY", b.v("DOT_PRODUCT", face, (0.0396819152, 0.45802179, 0.00609653955)), 1.42857146, label="brightness"))
    sm = b.m("MULTIPLY_ADD", b.m("MULTIPLY", b.m("MULTIPLY", br, br), b.m("MULTIPLY_ADD", br, -2.0, 3.0)), 0.99, 0.01, label="shown")
    nose = b.mixc(b.m("MULTIPLY", lr, sm), face, WHITE, "nose highlight")
    face = b.switch("RGBA", G["Nose Highlight"], face, nose, "Nose Highlight")
    main = b.switch("RGBA", G["Skin Tone Face"], toned, face, "Skin Tone Face")
    lm_face = b.xyz(lg, lg, lb, label="face map region G")
    lmc = b.switch("RGBA", G["Skin Tone"], G["LightMap Color"], lm_body, "Skin Tone (lightmap)")
    lms = b.switch("RGBA", G["Skin Tone"], G["LightMap Smooth"], lm_body, "Skin Tone (smooth)")
    link(g, b.switch("RGBA", G["Skin Tone"], G["Main Tex"], main, "Skin Tone"), "Main Tex", go)
    link(g, b.switch("RGBA", G["Skin Tone Face"], lmc, lm_face, "Skin Tone Face (lightmap)"), "LightMap Color", go)
    link(g, b.switch("RGBA", G["Skin Tone Face"], lms, G["LightMap Smooth"], "Skin Tone Face (smooth)"), "LightMap Smooth", go)
    finish(g, go, b)


def v2_uv(b, G, pre, modes, t, shift=False, rand=False):
    src = b.index_switch("VECTOR", G[pre + " UV Mode"], modes, "UV source")
    uv = b.v("MULTIPLY_ADD", src, G[pre + " Tiling"], G[pre + " Offset"])
    su = b.m("FRACT", b.m("MULTIPLY", t, G[pre + " Speed U"]))
    sv = b.m("FRACT", b.m("MULTIPLY", t, G[pre + " Speed V"]))
    if shift:
        su = b.m("ADD", su, G[pre + " Shift U"])
        sv = b.m("ADD", sv, G[pre + " Shift V"])
    uv = b.v("ADD", uv, b.xyz(su, sv, 0.0, "scroll"))
    if rand:
        r = b.v("MULTIPLY_ADD", b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"], G[pre + " Rand Tiling"],
                G[pre + " Rand Offset"])
        uv = b.v("MULTIPLY_ADD", r, b.xyz(G[pre + " Rand U"], G[pre + " Rand V"], 0.0, "random on"), uv)
    ux, uy, _ = b.sepxyz(uv)
    uv = b.switch("VECTOR", G[pre + " Swap UV"], uv, b.xyz(uy, ux, 0.0, "swapped"), "swap UV")
    ux, uy, _ = b.sepxyz(uv)
    cu = b.m("MULTIPLY_ADD", G[pre + " Single U"], b.m("SUBTRACT", b.sat(ux), ux), ux)
    cv = b.m("MULTIPLY_ADD", G[pre + " Single V"], b.m("SUBTRACT", b.sat(uy), uy), uy)
    return b.xyz(cu, cv, 0.0, pre[:16] + " UV")


def v2_mask(b, G, pre, rgba, alpha):
    m = b.m("MULTIPLY", channel(b, rgba, alpha, G[pre + " Channel"]), G[pre + " Brightness"])
    return b.m("ADD", m, G[pre + " Add One"])


def v2_layer_group():
    g, gi, go, b = start("GI V2 Layer")
    sock(g, "V2 Maps", IN, CL)
    for n, t, d in V2:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Post Add", OUT, C)
    sock(g, "Starflow Mask", OUT, F)
    G = gi.outputs
    b.new_frame("V2 UVs (Character_Uber_LightFlow / Ronova / DetailNoise): source UV0 / UV0 / screen / none / UV0 / UV1 "
                "(base) or UV0 / UV0 / screen / UV0 / UV1 / none (masks); x ST + frac(t x speed); swap; single U / V clamp",
                rows=8, color=(0.15, 0.2, 0.25))
    t = fx_time(b)
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    uv1 = b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"]
    win = b.new("ShaderNodeTexCoord").outputs["Window"]
    zero = b.xyz(0.0, 0.0, 0.0, "no UV")
    buv = v2_uv(b, G, "Base V2", [uv0, uv0, win, zero, uv0, uv1], t, shift=True, rand=True)
    b.new_frame("Mask UV", rows=8, color=(0.15, 0.2, 0.25))
    muv = v2_uv(b, G, "Mask V2", [uv0, uv0, win, uv0, uv1, zero], t)
    b.new_frame("Mask ID1 UV", rows=8, color=(0.15, 0.2, 0.25))
    iuv = v2_uv(b, G, "Mask V2 ID1", [uv0, uv0, win, uv0, uv1, zero], t)
    b.new_frame("V2 maps", rows=8, color=(0.15, 0.2, 0.25))
    mp = b.evaluate(G["V2 Maps"], [("Base V2 UV", "VECTOR", buv), ("Mask V2 UV", "VECTOR", muv), ("Mask V2 ID1 UV", "VECTOR", iuv)],
                    list(V2_MAPS), "V2 maps")
    b.new_frame("Base V2: channel 0 = RGB, 1-4 = R G B A, 5 = black; channels tint lerp(tint 2, tint 1, sat(scale x c)); "
                "x colour x mask ID1 x sat(1 - back off); added after the lights", rows=8, color=(0.25, 0.2, 0.12))
    rgb = mp["Base V2"]
    r, gg, bb = b.sep(rgb)[:3]
    ch = G["Base V2 Channel"]
    c = b.index_switch("FLOAT", ch, [r, r, gg, bb, mp["Base V2 Alpha"], 0.0], "channel")
    tint = b.mixc(b.sat(b.m("MULTIPLY", G["Base V2 Tint Scale"], c)), G["Base V2 Tint 2"], G["Base V2 Tint 1"], "tint")
    col = b.switch("RGBA", b.m("GREATER_THAN", ch, 0.5), rgb, tint, "RGB or tinted")
    col = b.v("MULTIPLY", col, G["Base V2 Color"])
    mi = b.mixf(G["Mask V2 ID1"], 1.0, v2_mask(b, G, "Mask V2 ID1", mp["Mask V2 ID1"], mp["Mask V2 ID1 Alpha"]), "mask ID1")
    w = b.m("MULTIPLY", mi, b.sat(b.m("SUBTRACT", 1.0, G["Base V2 Back Off"])))
    add = b.v("SCALE", col, scale=w)
    link(g, b.switch("RGBA", G["Base V2"], BLACK, add, "Base V2"), "Post Add", go)
    b.new_frame("Mask V2: masks the starflow layer; sat(channel x brightness (+1))", rows=3, color=(0.2, 0.15, 0.25))
    m0 = b.sat(v2_mask(b, G, "Mask V2", mp["Mask V2"], mp["Mask V2 Alpha"]))
    link(g, b.mixf(G["Mask V2"], 1.0, m0, "starflow mask"), "Starflow Mask", go)
    finish(g, go, b)


def fresnel_noise_group():
    g, gi, go, b = start("GI Fresnel Noise")
    sock(g, "Fresnel Noise", IN, BO, False)
    sock(g, "Fresnel Noise Maps", IN, CL)
    for n, t, d in FNOISE:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Emission", OUT, C)
    G = gi.outputs
    b.new_frame("Fresnel: f = sat(scale x (1 - min(1, |N.V|)) ^ power)", rows=4, color=(0.15, 0.2, 0.25))
    geo = b.new("ShaderNodeNewGeometry")
    nv = b.m("MINIMUM", b.m("ABSOLUTE", b.v("DOT_PRODUCT", geo.outputs["Incoming"], geo.outputs["Normal"])), 1.0)
    f = b.sat(b.m("MULTIPLY", G["Fresnel Noise Scale"],
                  b.m("POWER", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, nv), 1e-4), G["Fresnel Noise Power"])))
    b.new_frame("Noise UVs (Unity object xy): warp = noise(xy x warp ST).r; noise UV = xy x noise ST + frac(t x speed) + warp "
                "x warp scale", rows=6, color=(0.2, 0.15, 0.25))
    ox, oy, oz = b.sepxyz(unity_object(b))
    oxy = b.xyz(ox, oy, 0.0, label="object xy")
    t = fx_time(b)
    sp = b.xyz(b.m("FRACT", b.m("MULTIPLY", t, G["Fresnel Noise Speed X"])),
               b.m("FRACT", b.m("MULTIPLY", t, G["Fresnel Noise Speed Y"])), 0.0, label="scroll")
    wuv = b.v("MULTIPLY_ADD", oxy, G["Fresnel Warp Tiling"], G["Fresnel Warp Offset"], label="warp UV")
    w = b.sep(b.evaluate(G["Fresnel Noise Maps"], [("Noise UV", "VECTOR", wuv)], list(FNOISE_MAPS), "warp")["Fresnel Noise"])[0]
    nuv = b.v("ADD", b.v("MULTIPLY_ADD", oxy, G["Fresnel Noise Tiling"], G["Fresnel Noise Offset"]), sp)
    nuv = b.v("ADD", nuv, b.xyz(b.m("MULTIPLY", w, G["Fresnel Warp Scale"]), b.m("MULTIPLY", w, G["Fresnel Warp Scale"]), 0.0),
              label="noise UV")
    n = b.sep(b.evaluate(G["Fresnel Noise Maps"], [("Noise UV", "VECTOR", nuv)], list(FNOISE_MAPS), "noise")["Fresnel Noise"])[0]
    n = b.switch("FLOAT", G["Fresnel Noise Tex"], 1.0, n, "noise tex (empty = white)")
    b.new_frame("Glow: y = f (1 + noise); y = sat(y (1 + 2 contrast) - contrast); colour x y x mask.r, added after the "
                "lights", rows=4, color=(0.25, 0.2, 0.12))
    y = b.m("MULTIPLY_ADD", f, n, f)
    c = G["Fresnel Noise Contrast"]
    y = b.sat(b.m("SUBTRACT", b.m("MULTIPLY", y, b.m("MULTIPLY_ADD", c, 2.0, 1.0)), c))
    glow = b.v("SCALE", G["Fresnel Noise Color"], scale=b.m("MULTIPLY", y, b.sep(G["Fresnel Noise Mask"])[0]), label="fresnel glow")
    link(g, b.switch("RGBA", G["Fresnel Noise"], BLACK, glow, "Fresnel Noise"), "Emission", go)
    finish(g, go, b)


def sdf_crack_group():
    g, gi, go, b = start("GI SDF Crack")
    sock(g, "SDF Crack", IN, BO, False)
    sock(g, "SDF Crack Maps", IN, CL)
    sock(g, "Normal", IN, V)
    sock(g, "Light", IN, BU)
    sock(g, "Surface", IN, BU)
    for n, t, d in SDFCRACK:
        sock(g, n, IN, SOCK[t], d)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    G = gi.outputs
    P = lambda n: G["Crack " + n]
    b.new_frame("Inputs: UV sets, view-space screen UV from the object origin x camera distance, view normal, time",
                rows=8, color=(0.2, 0.2, 0.2))
    LI = b.unbundle(G["Light"], [("Dir", "VECTOR")], "Light")
    SU = b.unbundle(G["Surface"], [("Alpha", "FLOAT")], "Surface")
    n = b.v("NORMALIZE", G["Normal"])
    geo = b.new("ShaderNodeNewGeometry")
    cam = b.new("ShaderNodeCameraData")
    vd = cam.outputs["View Distance"]
    cpos = b.v("MULTIPLY_ADD", geo.outputs["Incoming"], b.xyz(vd, vd, vd), geo.outputs["Position"], label="camera position")
    org = b.new("ShaderNodeObjectInfo").outputs["Location"]
    pc = b.new("ShaderNodeVectorTransform", vector_type="POINT", convert_from="WORLD", convert_to="CAMERA")
    b.link(geo.outputs["Position"], pc.inputs["Vector"])
    oc = b.new("ShaderNodeVectorTransform", vector_type="POINT", convert_from="WORLD", convert_to="CAMERA")
    b.link(org, oc.inputs["Vector"])
    nc = b.new("ShaderNodeVectorTransform", vector_type="NORMAL", convert_from="WORLD", convert_to="CAMERA")
    b.link(n, nc.inputs["Vector"])
    px, py, pz = b.sepxyz(pc.outputs[0])
    ox, oy, oz = b.sepxyz(oc.outputs[0])
    dist = b.v("DISTANCE", cpos, org, label="camera distance")
    sx = b.m("MULTIPLY", b.m("SUBTRACT", b.m("DIVIDE", px, pz), b.m("DIVIDE", ox, oz)), dist, label="screen u")
    sy = b.m("MULTIPLY", b.m("SUBTRACT", b.m("DIVIDE", py, pz), b.m("DIVIDE", oy, oz)), dist, label="screen v")
    nx, ny, _ = b.sepxyz(nc.outputs[0])
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    st = lambda uv, k: b.v("MULTIPLY_ADD", uv, P(k + " Tiling"), P(k + (" Offset" if k == "Mask" else " UV Offset")))
    muv = st(uv_set(b, P("Mask UV Set"), 2, "mask UV set"), "Mask")
    tuv = st(uv0, "Tint")
    duv = b.switch("VECTOR", P("Detail Screen UV"), uv0, b.xyz(sx, sy, 0.0), "detail UV")
    duv = b.v("MULTIPLY_ADD", b.v("SCALE", P("Detail Speed"), scale=fx_time(b)), b.xyz(1.0, 1.0, 0.0), st(duv, "Detail"))
    duv = b.v("MULTIPLY_ADD", b.xyz(nx, ny, 0.0), b.xyz(P("Detail Disturb"), P("Detail Disturb"), 0.0), duv, label="+ normal disturb")
    suv = st(uv_set(b, P("Simple UV Set"), 2, "simple UV set"), "Simple")
    mp = b.evaluate(G["SDF Crack Maps"], [("Crack Mask UV", "VECTOR", muv), ("Crack Tint UV", "VECTOR", tuv),
                                          ("Crack Detail UV", "VECTOR", duv), ("Crack Simple UV", "VECTOR", suv)],
                    list(SDFCRACK_MAPS), "crack maps")
    b.new_frame("Crack mask m = channel + offset; outline o = sat((m + width) / fade); w = sat(m / softness); both x (1 - main alpha)",
                rows=6, color=(0.22, 0.15, 0.2))
    keep = b.m("SUBTRACT", 1.0, SU["Alpha"], label="1 - main alpha")
    m = b.m("ADD", channel(b, mp["Crack Mask"], mp["Crack Mask Alpha"], P("Mask Channel")), P("Gradient Offset"), label="crack mask")
    o = b.m("MULTIPLY", b.sat(b.m("DIVIDE", b.m("ADD", m, P("Outline Width")), P("Outline Fade"))), keep, label="crack outline")
    w = b.m("MULTIPLY", b.sat(b.m("DIVIDE", m, P("Gradient Softness"))), keep, label="crack weight")
    b.new_frame("Crack colour: colour x tint gradient, detail texture lerp (detail tint from the tint mask)", rows=6,
                color=(0.22, 0.15, 0.2))
    tv = b.switch("FLOAT", P("Tint"), 0.0, channel(b, mp["Crack Tint Mask"], mp["Crack Tint Mask Alpha"], P("Tint Channel")),
                  "tint mask")
    tg = b.sat(b.m("DIVIDE", b.m("ADD", tv, P("Tint Shift")), P("Tint Softness")))
    c = b.switch("RGBA", P("Tint"), P("Color"), b.v("MULTIPLY", P("Color"), b.mixc(tg, P("Tint Color 1"), P("Tint Color 2"))),
                 "tinted crack")
    dg = b.sat(b.m("DIVIDE", b.m("ADD", tv, P("Detail Tint Shift")), P("Detail Tint Soft")))
    dc = b.switch("RGBA", P("Detail Tint"), P("Detail Color"),
                  b.v("MULTIPLY", P("Detail Color"), b.mixc(dg, P("Detail Tint 1"), P("Detail Tint 2"))), "detail colour")
    dm = channel(b, mp["Crack Detail"], mp["Crack Detail Alpha"], P("Detail Channel"))
    c = b.switch("RGBA", P("Detail"), c, b.mixc(dm, c, dc), "crack detail")
    b.new_frame("Crack light: sat((N.L + range) / fade) between colour x shadow colour and colour; lit, shadow and emission "
                "alpha lerp by w", rows=6, color=(0.22, 0.15, 0.2))
    ndl = b.v("DOT_PRODUCT", n, LI["Dir"], label="N.L")
    lt = b.sat(b.m("DIVIDE", b.m("ADD", ndl, P("Shadow Range")), P("Shadow Fade")))
    cs = b.v("MULTIPLY", c, P("Shadow Color"))
    cl = b.mixc(lt, cs, c, "lit crack")
    ci, co, cur = le_chain(b, G, "SDF Crack", "SDF Crack")
    lit = b.mixc(o, cur["Color"], P("Outline Color"), "outline lit")
    sh = b.mixc(o, cur["Shadow Color"], P("Outline Color"), "outline shadow")
    lit = b.mixc(w, lit, cl, "crack lit")
    sh = b.mixc(w, sh, cs, "crack shadow")
    ea = b.mixf(w, cur["Emission Alpha"], 1.0, "crack alpha")
    lit = b.switch("RGBA", P("Main"), cur["Color"], lit, "main crack")
    sh = b.switch("RGBA", P("Main"), cur["Shadow Color"], sh, "main crack shadow")
    ea = b.switch("FLOAT", P("Main"), cur["Emission Alpha"], ea, "main crack alpha")
    b.new_frame("Simple crack: s = channel + offset; outline lerp by sat((s + width) / fade), colour lerp by sat(s / softness)",
                rows=6, color=(0.22, 0.15, 0.2))
    sm = b.m("ADD", channel(b, mp["Crack Simple Mask"], mp["Crack Simple Mask Alpha"], P("Simple Channel")), P("Simple Shift"),
             label="simple mask")
    so = b.sat(b.m("DIVIDE", b.m("ADD", sm, P("Simple Out Width")), P("Simple Out Fade")))
    sw = b.sat(b.m("DIVIDE", sm, P("Simple Softness")))
    slit = b.mixc(sw, b.mixc(so, lit, P("Simple Out Color"), "simple outline"), P("Simple Color"), "simple lit")
    ssh = b.mixc(sw, b.mixc(so, sh, P("Simple Out Color"), "simple out shadow"), P("Simple Color"), "simple shadow")
    sea = b.mixf(sw, ea, 1.0, "simple alpha")
    new = {"Color": b.switch("RGBA", P("Simple"), lit, slit, "simple crack"),
           "Shadow Color": b.switch("RGBA", P("Simple"), sh, ssh, "simple crack shadow"),
           "Emission Alpha": b.switch("FLOAT", P("Simple"), ea, sea, "simple crack alpha")}
    le_finish(b, g, go, G, "SDF Crack", co, cur, new)
    finish(g, go, b)


MERMAID = [(n, t, d) for n, t, d, k in MERMAID_SPEC]
GEL_HITS = [("TA", "FLOAT"), ("XA", "FLOAT"), ("WA", "FLOAT"), ("TB", "FLOAT"), ("XB", "FLOAT"), ("WB", "FLOAT")]
GEL_FAR = 1e10


def gel_tri_group():
    g, gi, go, b = start("GI Gel Tri")
    for n in ("O", "R", "A", "B", "C"):
        sock(g, n, IN, V)
    for n in ("T", "U", "V"):
        sock(g, n, OUT, F)
    G = gi.outputs
    b.new_frame("Ray (O, R) vs triangle (A, B, C): Moller-Trumbore, T = far when missed", rows=8, color=(0.15, 0.2, 0.25))
    e1 = b.v("SUBTRACT", G["B"], G["A"], label="e1")
    e2 = b.v("SUBTRACT", G["C"], G["A"], label="e2")
    p = b.v("CROSS_PRODUCT", G["R"], e2, label="p")
    det = b.v("DOT_PRODUCT", e1, p, label="det")
    inv = b.m("DIVIDE", 1.0, det, label="1 / det")
    s = b.v("SUBTRACT", G["O"], G["A"], label="s")
    u = b.m("MULTIPLY", b.v("DOT_PRODUCT", s, p), inv, label="u")
    q = b.v("CROSS_PRODUCT", s, e1, label="q")
    v = b.m("MULTIPLY", b.v("DOT_PRODUCT", G["R"], q), inv, label="v")
    t = b.m("MULTIPLY", b.v("DOT_PRODUCT", e2, q), inv, label="t")
    ok = ge(b, b.m("ABSOLUTE", det), 1e-6, "det ok")
    ok = b.m("MULTIPLY", ok, b.m("MULTIPLY", ge(b, u, 0.0), ge(b, 1.0, u)), label="0 <= u <= 1")
    ok = b.m("MULTIPLY", ok, b.m("MULTIPLY", ge(b, v, 0.0), ge(b, 1.0, b.m("ADD", u, v))), label="v >= 0, u + v <= 1")
    ok = b.m("MULTIPLY", ok, b.m("GREATER_THAN", t, 0.0), label="t > 0")
    link(g, b.mixf(ok, GEL_FAR, t, "hit t"), "T", go)
    link(g, u, "U", go)
    link(g, v, "V", go)
    finish(g, go, b)


def gel_pick(b, hit, best, keys, label):
    near = b.m("LESS_THAN", hit[keys[0]], best[keys[0]], label=label)
    return {k: b.switch("FLOAT", near, best[k], hit[k], k) for k in keys}


def gel_segment_group():
    g, gi, go, b = start("GI Gel Segment")
    for n in ("O", "R", "Cam", "P0", "P1", "D0", "D1"):
        sock(g, n, IN, V)
    for n in ("W0", "W1", "Half Width", "Layer Offset"):
        sock(g, n, IN, F)
    sock(g, "Hits", IN, BU)
    sock(g, "Hits", OUT, BU)
    G = gi.outputs
    b.new_frame("Camera-facing strip axes at both ends: facing F = to-camera minus its part along D, width X = F x D", rows=8,
                color=(0.2, 0.2, 0.2))

    def facing(p, d):
        tc = b.v("SUBTRACT", G["Cam"], p)
        return b.v("NORMALIZE", b.v("SUBTRACT", tc, b.v("SCALE", d, scale=b.v("DOT_PRODUCT", tc, d))), label="facing")
    f0, f1 = facing(G["P0"], G["D0"]), facing(G["P1"], G["D1"])
    x0 = b.v("NORMALIZE", b.v("CROSS_PRODUCT", f0, G["D0"]), label="width 0")
    x1 = b.v("NORMALIZE", b.v("CROSS_PRODUCT", f1, G["D1"]), label="width 1")
    seg = b.v("SUBTRACT", G["P1"], G["P0"], label="segment")
    hw = G["Half Width"]
    best = b.unbundle(G["Hits"], GEL_HITS, "hits so far")
    for k in (0, 1):
        a_, c_ = 0.5 * k, 0.5 * (k + 1)
        b.new_frame("Half %d: corners of both layers (offset along the facing), two triangles each, nearest hit kept" % (k + 1),
                    rows=12, color=(0.15, 0.2, 0.25))
        ca = b.v("ADD", G["P0"], b.v("SCALE", seg, scale=a_))
        cb = b.v("ADD", G["P0"], b.v("SCALE", seg, scale=c_))
        fa = b.v("NORMALIZE", b.mixv(a_, f0, f1))
        fb = b.v("NORMALIZE", b.mixv(c_, f0, f1))
        xa = b.v("SCALE", b.v("NORMALIZE", b.mixv(a_, x0, x1)), scale=hw)
        xb = b.v("SCALE", b.v("NORMALIZE", b.mixv(c_, x0, x1)), scale=hw)
        wa = b.mixf(a_, G["W0"], G["W1"])
        wb = b.mixf(c_, G["W0"], G["W1"])
        dw = b.m("SUBTRACT", wb, wa)
        for layer, sign in (("A", -1.0), ("B", 1.0)):
            off = b.m("MULTIPLY", G["Layer Offset"], sign)
            la = b.v("ADD", ca, b.v("SCALE", fa, scale=off))
            lb = b.v("ADD", cb, b.v("SCALE", fb, scale=off))
            a0, a1 = b.v("SUBTRACT", la, xa), b.v("ADD", la, xa)
            b0, b1 = b.v("SUBTRACT", lb, xb), b.v("ADD", lb, xb)
            t1 = b.group("GI Gel Tri", "tri 1 " + layer, O=G["O"], R=G["R"], A=a0, B=a1, C=b1).outputs
            t2 = b.group("GI Gel Tri", "tri 2 " + layer, O=G["O"], R=G["R"], A=a0, B=b1, C=b0).outputs
            h1 = {"T" + layer: t1["T"], "X" + layer: b.m("ADD", t1["U"], t1["V"]),
                  "W" + layer: b.m("MULTIPLY_ADD", t1["V"], dw, wa)}
            h2 = {"T" + layer: t2["T"], "X" + layer: t2["U"],
                  "W" + layer: b.m("MULTIPLY_ADD", b.m("ADD", t2["U"], t2["V"]), dw, wa)}
            keys = ("T" + layer, "X" + layer, "W" + layer)
            best.update(gel_pick(b, gel_pick(b, h2, h1, keys, "nearer triangle"), best, keys, "nearer than before"))
    b.new_frame("Hits", rows=1)
    link(g, b.bundle([(n, t, best[n]) for n, t in GEL_HITS], "Hits"), "Hits", go)
    finish(g, go, b)


def gel_bubbles_group():
    g, gi, go, b = start("GI Gel Bubbles")
    sock(g, "Gel Maps", IN, CL)
    sock(g, "Normal", IN, V)
    for n, t, d in MERMAID:
        if n.startswith("Gel "):
            sock(g, n, IN, SOCK[t], d)
    sock(g, "Color", OUT, C)
    G = gi.outputs
    b.new_frame("Spine points (object gi_gel_p0.., armature space, driven by the tail bones) to world; directions from the "
                "neighbours, w = length along the strip 0..1", rows=10, color=(0.2, 0.22, 0.12))
    pts = []
    for k in range(GEL_POINTS):
        vt = b.new("ShaderNodeVectorTransform", "point %d" % k, vector_type="POINT", convert_from="OBJECT", convert_to="WORLD")
        b.link(b.attr("gi_gel_p%d" % k, "OBJECT", "point %d" % k).outputs["Vector"], vt.inputs["Vector"])
        pts.append(vt.outputs["Vector"])
    last = GEL_POINTS - 1
    dirs = []
    for k in range(GEL_POINTS):
        lo, hi = pts[max(k - 1, 0)], pts[min(k + 1, last)]
        dirs.append(b.v("NORMALIZE", b.v("SUBTRACT", hi, lo), label="dir %d" % k))
    acc = [0.0]
    for k in range(last):
        acc.append(b.m("ADD", acc[-1], b.v("LENGTH", b.v("SUBTRACT", pts[k + 1], pts[k]))))
    total = b.m("MAXIMUM", acc[-1], 1e-6, label="strip length")
    ws = [0.0] + [b.m("DIVIDE", acc[k], total) for k in range(1, GEL_POINTS)]
    b.new_frame("View ray from the surface into the tail; fades: tail axis vs view (pitch) and N.V (fresnel)", rows=10,
                color=(0.2, 0.2, 0.2))
    geo = b.new("ShaderNodeNewGeometry")
    vw = geo.outputs["Incoming"]
    n = b.v("NORMALIZE", G["Normal"])
    camn = b.new("ShaderNodeVectorTransform", "camera position", vector_type="POINT", convert_from="CAMERA", convert_to="WORLD")
    b.put(camn.inputs["Vector"], (0.0, 0.0, 0.0))
    cam = camn.outputs["Vector"]
    ray = b.v("SCALE", vw, scale=-1.0, label="camera to surface")
    axis = b.v("SUBTRACT", pts[last], pts[0])
    has = ge(b, b.v("LENGTH", axis), 1e-4)
    axis = b.v("NORMALIZE", b.mixv(has, (0.0, 0.0, 1.0), axis), label="tail axis")
    mid = b.v("SCALE", b.v("ADD", pts[0], pts[last]), scale=0.5)
    tv = b.v("NORMALIZE", b.v("SUBTRACT", mid, cam))
    ps = G["Gel Pitch Fade"]
    pitch = b.m("SUBTRACT", 1.0, smooth01(b, b.sat(b.m("DIVIDE", b.m("SUBTRACT", b.m("ABSOLUTE", b.v("DOT_PRODUCT", tv, axis)), ps),
                                                                   b.m("MAXIMUM", b.m("SUBTRACT", 1.0, ps), 1e-4)))), label="pitch fade")
    fres = smooth01(b, b.sat(b.m("DIVIDE", b.v("DOT_PRODUCT", n, vw), b.m("MAXIMUM", G["Gel Fresnel Fade"], 1e-4))))
    gate = b.m("MULTIPLY", pitch, fres, label="pitch x fresnel")
    b.new_frame("Trace both layers through every segment", rows=4, color=(0.15, 0.2, 0.25))
    hits = b.bundle([(nm, t, GEL_FAR if nm[0] == "T" else 0.0) for nm, t in GEL_HITS], "no hits")
    for k in range(last):
        hits = b.group("GI Gel Segment", "segment %d" % (k + 1), O=geo.outputs["Position"], R=ray, Cam=cam, P0=pts[k],
                       P1=pts[k + 1], D0=dirs[k], D1=dirs[k + 1], W0=ws[k], W1=ws[k + 1],
                       Half__Width=b.m("MULTIPLY", G["Gel Strip Width"], 0.5), Layer__Offset=G["Gel Layer Offset"],
                       Hits=hits).outputs["Hits"]
    h = b.unbundle(hits, GEL_HITS, "nearest hits")
    b.new_frame("Each layer: UV (across, w / width + flow), jitter (G), normal distortion, mask (R) x colour x fades", rows=12,
                color=(0.25, 0.2, 0.15))
    t_ = fx_time(b)
    vn = b.new("ShaderNodeVectorTransform", "view normal", vector_type="NORMAL", convert_from="WORLD", convert_to="CAMERA")
    b.put(vn.inputs["Vector"], n)
    nx, ny, _ = b.sepxyz(vn.outputs[0])
    dist = b.xyz(b.m("MULTIPLY", nx, G["Gel Distortion"]), b.m("MULTIPLY", ny, G["Gel Distortion"]), 0.0, "distortion")
    sx, sy, _ = b.sepxyz(G["Gel Tex Scale"])
    inv_w = b.m("DIVIDE", 1.0, b.m("MAXIMUM", G["Gel Strip Width"], 1e-5))
    col = None
    for layer, flow, uvoff in (("A", b.m("MULTIPLY", t_, b.m("ADD", G["Gel Flow Speed"], G["Gel Flow Delta"])), G["Gel Layer UV Offset"]),
                               ("B", b.m("MULTIPLY", t_, G["Gel Flow Speed"]), (0.0, 0.0, 0.0))):
        b.new_frame("Layer " + layer, rows=10, color=(0.25, 0.2, 0.15))
        tt, xx, ww = h["T" + layer], h["X" + layer], h["W" + layer]
        uv = b.v("ADD", b.xyz(xx, b.m("MULTIPLY_ADD", ww, inv_w, flow), 0.0), uvoff)
        uv = b.v("MULTIPLY_ADD", uv, G["Gel Tex Scale"], G["Gel Tex Offset"], label="layer %s UV" % layer)
        juv = b.v("SUBTRACT", uv, b.xyz(0.0, b.m("MULTIPLY", sy, flow), 0.0))
        jit = b.sep(b.evaluate(G["Gel Maps"], [("Gel UV", "VECTOR", juv)], list(GEL_MAPS), "jitter " + layer)["Gel"])[1]
        ux, uy, _ = b.sepxyz(uv)
        uv = b.xyz(b.m("MULTIPLY_ADD", b.m("MULTIPLY_ADD", jit, 2.0, -1.0), G["Gel Jitter"], ux), uy, 0.0)
        uv = b.v("ADD", uv, dist)
        mask = b.sep(b.evaluate(G["Gel Maps"], [("Gel UV", "VECTOR", uv)], list(GEL_MAPS), "mask " + layer)["Gel"])[0]
        sw = b.sat(ww)
        endf = b.sat(b.m("DIVIDE", b.m("MINIMUM", b.m("SUBTRACT", 1.0, sw), sw), b.m("MAXIMUM", G["Gel End Fade"], 1e-5)))
        surf = smooth01(b, b.sat(b.m("DIVIDE", tt, b.m("MAXIMUM", G["Gel Surface Fade"], 1e-5))))
        a = b.m("MULTIPLY", b.m("MULTIPLY", b.m("MULTIPLY", G["Gel Strength"], mask), b.m("MULTIPLY", surf, gate)), endf)
        a = b.m("MULTIPLY", a, b.m("LESS_THAN", tt, 1e9), label="layer %s amount" % layer)
        c_ = b.v("SCALE", b.v("SCALE", G["Gel Color"], scale=mask), scale=a)
        col = c_ if col is None else b.v("ADD", col, c_)
    link(g, col, "Color", go)
    finish(g, go, b)


def hue_tint(b, c, on, hue, sat):
    lum = b.v("DOT_PRODUCT", c, (0.0396819152, 0.45802179, 0.00609653955))
    hsv = b.new("ShaderNodeCombineColor", "hue tint", mode="HSV")
    b.put(hsv.inputs[0], hue)
    b.put(hsv.inputs[1], sat)
    b.put(hsv.inputs[2], lum)
    return b.switch("RGBA", on, c, hsv.outputs[0], "hue tint")


def pick_channel(b, c, ch):
    r, gg, bb = b.sep(c)
    return b.index_switch("RGBA", b.m("MINIMUM", b.m("MAXIMUM", ch, 0.0), 3.0),
                          [c, b.xyz(r, r, r), b.xyz(gg, gg, gg), b.xyz(bb, bb, bb)], "channel")


def mermaid_blend(b, mode, base, top):
    return b.group("GI Mermaid Blend Modes", "blend", Mode=mode, Base=base, Effect=top).outputs["Color"]


def mermaid_blend_group():
    g, gi, go, b = start("GI Mermaid Blend Modes")
    sock(g, "Mode", IN, I, 0)
    sock(g, "Base", IN, C, (0.0, 0.0, 0.0))
    sock(g, "Effect", IN, C, (0.0, 0.0, 0.0))
    sock(g, "Color", OUT, C)
    G = gi.outputs
    b.new_frame("Blend modes", rows=8, color=(0.22, 0.15, 0.2))
    link(g, mermaid_blend_nodes(b, G["Mode"], G["Base"], G["Effect"]), "Color", go)
    finish(g, go, b, barrier=False)


def mermaid_blend_nodes(b, mode, base, top):
    nz = b.m("SUBTRACT", 1.0, b.m("MINIMUM", b.m("ADD", b.m("COMPARE", mode, 0.0, 0.5), b.m("ADD", b.m("COMPARE", mode, 1.0, 0.5),
                                                                                            b.m("COMPARE", mode, 5.0, 0.5))), 1.0),
             label="HDR protect (modes 2-4)")
    bp = b.v("MAXIMUM", base, (0.0, 0.0, 0.0))
    tp = b.v("MAXIMUM", top, (0.0, 0.0, 0.0))
    mb = b.m("MAXIMUM", maxc(b, bp), 1.0)
    mt = b.m("MAXIMUM", maxc(b, tp), 1.0)
    bn = b.mixv(nz, base, b.v("SCALE", bp, scale=b.m("DIVIDE", 1.0, mb)), "base 0..1")
    tn = b.mixv(nz, top, b.v("SCALE", tp, scale=b.m("DIVIDE", 1.0, mt)), "effect 0..1")
    big = b.mixf(nz, 1.0, b.m("MAXIMUM", mb, mt))
    mul = b.v("MULTIPLY", bn, tn)
    hi = b.v("SUBTRACT", W3, b.v("MULTIPLY", b.v("SCALE", b.v("SUBTRACT", W3, bn), scale=2.0), b.v("SUBTRACT", W3, tn)))
    br, bg, bb = b.sep(bn)
    lo_mask = b.xyz(ge(b, 0.5, br), ge(b, 0.5, bg), ge(b, 0.5, bb))
    ov = b.v("ADD", hi, b.v("MULTIPLY", lo_mask, b.v("SUBTRACT", b.v("SCALE", mul, scale=2.0), hi)), label="overlay")
    scr = b.v("SUBTRACT", W3, b.v("MULTIPLY", b.v("SUBTRACT", W3, tn), b.v("SUBTRACT", W3, bn)), label="screen")
    dodge = b.v("MINIMUM", b.v("DIVIDE", bn, b.v("MAXIMUM", b.v("SUBTRACT", W3, tn), (0.001, 0.001, 0.001))), W3, label="dodge")
    add = b.v("ADD", bn, tn, label="add")
    out = b.index_switch("RGBA", b.m("MINIMUM", b.m("MAXIMUM", mode, 0.0), 5.0), [add, mul, ov, scr, dodge, add], "blend mode")
    return b.v("SCALE", out, scale=big)


def mermaid_group():
    g, gi, go, b = start("GI Mermaid")
    sock(g, "Mermaid", IN, BO, False)
    sock(g, "Mermaid Maps", IN, CL)
    sock(g, "Gel Maps", IN, CL)
    sock(g, "Normal", IN, V)
    sock(g, "Light", IN, BU)
    sock(g, "Surface", IN, BU)
    for n, t, d in MERMAID:
        sock(g, n, IN, SOCK[t], d)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    G = gi.outputs
    P = lambda nm: G["Mermaid " + nm]
    b.new_frame("Inputs: N, V (to camera), L; reflect and refract directions for the cube map", rows=8, color=(0.2, 0.2, 0.2))
    LI = b.unbundle(G["Light"], [("Dir", "VECTOR")], "Light")
    SU = b.unbundle(G["Surface"], [("ID", "FLOAT")], "Surface")
    geo = b.new("ShaderNodeNewGeometry")
    vw = geo.outputs["Incoming"]
    n = b.v("NORMALIZE", G["Normal"])
    cvw = b.v("SCALE", vw, scale=b.switch("FLOAT", P("Cube Inverse"), 1.0, -1.0, "Cube Inverse"))
    rq = b.v("SUBTRACT", cvw, b.v("SCALE", n, scale=b.m("MULTIPLY", b.v("DOT_PRODUCT", cvw, n), 2.0)), label="reflect dir")
    iv = b.v("SCALE", vw, scale=b.switch("FLOAT", P("Refract Inverse"), -1.0, 1.0, "Refract Inverse"))
    eta = b.m("DIVIDE", 1.0, b.m("MAXIMUM", P("IOR"), 1e-4))
    dt = b.v("DOT_PRODUCT", iv, n)
    k = b.m("SUBTRACT", 1.0, b.m("MULTIPLY", b.m("MULTIPLY", eta, eta), b.m("SUBTRACT", 1.0, b.m("MULTIPLY", dt, dt))))
    rf = b.v("SUBTRACT", b.v("SCALE", iv, scale=eta), b.v("SCALE", n, scale=b.m("ADD", b.m("MULTIPLY", eta, dt),
                                                                                 b.m("SQRT", b.m("MAXIMUM", k, 0.0)))))
    rf = b.v("SCALE", rf, scale=ge(b, k, 0.0), label="refract dir")
    b.new_frame("Matcap UV: view normal, or the object-facing frame (Face To Cam)", rows=8, color=(0.15, 0.2, 0.25))
    vt = b.new("ShaderNodeVectorTransform", vector_type="NORMAL", convert_from="WORLD", convert_to="CAMERA")
    b.put(vt.inputs["Vector"], n)
    cx, cy, _ = b.sepxyz(vt.outputs[0])
    cam = b.new("ShaderNodeVectorTransform", "camera position", vector_type="POINT", convert_from="CAMERA", convert_to="WORLD")
    b.put(cam.inputs["Vector"], (0.0, 0.0, 0.0))
    dcam = b.v("SUBTRACT", cam.outputs["Vector"], b.new("ShaderNodeObjectInfo").outputs["Location"], label="object to camera")
    dx_, dy_, _ = b.sepxyz(dcam)
    rgt = b.v("NORMALIZE", b.xyz(b.m("MULTIPLY", dy_, -1.0), dx_, 0.0), label="face right")
    upv = b.v("CROSS_PRODUCT", b.v("NORMALIZE", dcam), rgt, label="face up")
    cx = b.switch("FLOAT", P("Face To Cam"), cx, b.v("DOT_PRODUCT", n, rgt), "Face To Cam x")
    cy = b.switch("FLOAT", P("Face To Cam"), cy, b.v("DOT_PRODUCT", n, upv), "Face To Cam y")
    sz = b.m("MULTIPLY", P("MatCap Size"), 0.5)
    muv = b.xyz(b.m("MULTIPLY_ADD", cx, sz, 0.5), b.m("MULTIPLY_ADD", cy, sz, 0.5), 0.0, "matcap UV")
    mp = b.evaluate(G["Mermaid Maps"], [("Cube Dir", "VECTOR", rq), ("Refract Dir", "VECTOR", rf), ("MatCap UV", "VECTOR", muv)],
                    list(MERMAID_MAPS), "mermaid maps")
    b.new_frame("Effect: PBR (GGX), reflect + refract cube (channel, x brightness / intensity, hue tint), matcap (hue rotation), "
                "fresnel", rows=14, color=(0.25, 0.25, 0.12))
    a2 = b.m("POWER", P("Roughness"), 4.0)
    f0 = b.m("MULTIPLY", P("F0"), b.m("SUBTRACT", 1.0, P("Metallic")))
    gg = b.group("GI GGX", Normal=n, View=vw, Light=LI["Dir"], A2=a2, F0=f0).outputs["Value"]
    pbr = b.v("SCALE", P("Spec Color"), scale=b.m("MULTIPLY", gg, b.m("MAXIMUM", b.v("DOT_PRODUCT", n, LI["Dir"]), 0.0)))
    eff = b.switch("RGBA", P("PBR"), BLACK, pbr, "PBR")
    refl = hue_tint(b, b.v("SCALE", pick_channel(b, mp["Cube"], P("Reflect Channel")), scale=P("Cube Brightness")),
                    P("Reflect Hue Tint"), P("Reflect Hue"), P("Reflect Sat"))
    refr = hue_tint(b, b.v("SCALE", pick_channel(b, mp["Refract"], P("Refract Channel")), scale=P("Refract Intensity")),
                    P("Refract Hue Tint"), P("Refract Hue"), P("Refract Sat"))
    eff = b.v("ADD", eff, b.switch("RGBA", P("Cube"), BLACK, b.v("ADD", refl, refr), "Cube"))
    mc = mp["MatCap"]
    s3 = 0.577350259
    kk = (s3, s3, s3)
    hc, hs = b.m("COSINE", P("MatCap Hue")), b.m("SINE", P("MatCap Hue"))
    rot = b.v("ADD", b.v("ADD", b.v("SCALE", mc, scale=hc), b.v("SCALE", b.v("CROSS_PRODUCT", kk, mc), scale=hs)),
              b.v("SCALE", kk, scale=b.m("MULTIPLY", b.v("DOT_PRODUCT", kk, mc), b.m("SUBTRACT", 1.0, hc))), label="hue rotation")
    mcf = b.v("SCALE", rot, scale=b.sat(b.m("MULTIPLY", P("MatCap Intensity"), mp["MatCap Alpha"])))
    eff = b.v("ADD", eff, b.switch("RGBA", P("MatCap"), BLACK, mcf, "MatCap"))
    fw = b.sat(b.m("MULTIPLY", P("Fresnel Scale"), b.m("POWER", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, b.m("MINIMUM", b.m("ABSOLUTE",
                b.v("DOT_PRODUCT", vw, n)), 1.0)), 1e-4), P("Fresnel Power"))))
    fw = b.switch("FLOAT", P("Fresnel Invert"), fw, b.m("SUBTRACT", 1.0, fw), "Fresnel Invert")
    ft = b.switch("RGBA", P("Fresnel Additive"), b.v("MULTIPLY", P("Fresnel Color"), eff), b.v("ADD", P("Fresnel Color"), eff),
                  "Fresnel Additive")
    eff = b.switch("RGBA", P("Fresnel"), eff, b.mixc(fw, eff, ft, "fresnel"), "Fresnel")
    b.new_frame("Gel bubbles: added to the effect, or straight onto the colour when Bubbles Bypass is on", rows=4,
                color=(0.15, 0.2, 0.25))
    bub = b.group("GI Gel Bubbles", "gel bubbles", Gel__Maps=G["Gel Maps"], Normal=n,
                  **{nm.replace(" ", "__"): G[nm] for nm, t, d in MERMAID if nm.startswith("Gel ")}).outputs["Color"]
    bub = b.switch("RGBA", P("Bubbles"), BLACK, bub, "Mermaid Bubbles")
    eff = b.v("ADD", eff, b.switch("RGBA", G["Bubbles Bypass"], bub, BLACK, "into effect"))
    post = b.switch("RGBA", G["Bubbles Bypass"], BLACK, bub, "onto colour")
    eff = b.v("MULTIPLY", b.v("SCALE", eff, scale=fx_bright(b)), fx_tint(b), label="live tint")
    b.new_frame("Blend into the lit and shadow colours: mode 0 add, 1 multiply, 2 overlay, 3 screen, 4 dodge; weight = alpha x "
                "(use input 0: all, 1: none, n: material ID n - 1)", rows=12, color=(0.22, 0.15, 0.2))
    ui = P("Use Input")
    wsel = b.index_switch("FLOAT", b.m("MINIMUM", ui, 2.0), [1.0, 0.0, b.m("COMPARE", SU["ID"], b.m("SUBTRACT", ui, 1.0), 0.01)],
                          "use input")
    w = b.m("MULTIPLY", P("Alpha"), wsel, label="mermaid weight")
    post = b.v("SCALE", post, scale=b.m("GREATER_THAN", w, 1e-4))
    ci, co, cur = le_chain(b, G, "Mermaid", "Mermaid")
    new = {}
    for nm_ in ("Color", "Shadow Color"):
        base = cur[nm_]
        new[nm_] = b.v("ADD", b.mixc(w, base, mermaid_blend(b, P("Blend Mode"), base, eff), "mermaid " + nm_[:6]), post)
    le_finish(b, g, go, G, "Mermaid", co, cur, new)
    finish(g, go, b)


CDIS = [(n, t, d) for n, t, d, k in CDIS_SPEC]


def char_dissolve_group():
    g, gi, go, b = start("GI Character Dissolve")
    for n in ("Dissolve Noise Maps", "Dissolve Maps", "Dissolve Ramp Maps"):
        sock(g, n, IN, CL)
    for n, t, d in CDIS:
        sock(g, n, IN, SOCK[t], d)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    sock(g, "Keep", OUT, F)
    G = gi.outputs
    t_ = fx_time(b)
    b.new_frame("Noise: UV (0/1 UV0, 2 screen, 4 UV1) x ST + frac(t speed) + UV1 x random ST x toggle; channel x brightness "
                "+ bias x brightness, x mask", rows=10, color=(0.2, 0.2, 0.2))
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    uv1 = b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"]
    scr = b.new("ShaderNodeTexCoord").outputs["Window"]
    nuv = b.index_switch("VECTOR", b.m("MINIMUM", G["Dissolve Noise UV"], 4.0), [uv0, uv0, scr, uv0, uv1], "noise UV set")

    def scroll(uv, su, sv):
        return b.v("ADD", uv, b.xyz(b.m("FRACT", b.m("MULTIPLY", t_, su)), b.m("FRACT", b.m("MULTIPLY", t_, sv)), 0.0))
    nst = b.v("MULTIPLY_ADD", nuv, G["Dissolve Noise Scale"], G["Dissolve Noise Offset"])
    nst = scroll(nst, G["Dissolve Noise Speed U"], G["Dissolve Noise Speed V"])
    rnd = b.v("MULTIPLY_ADD", uv1, G["Dissolve Noise Random Scale"], G["Dissolve Noise Random Offset"])
    nst = b.v("ADD", nst, b.v("SCALE", rnd, scale=G["Dissolve Noise Random"]), label="noise UV")
    muv = b.v("MULTIPLY_ADD", nuv, G["Dissolve Mask Scale"], G["Dissolve Mask Offset"], label="mask UV")
    nm = b.evaluate(G["Dissolve Noise Maps"], [("Noise UV", "VECTOR", nst), ("Mask UV", "VECTOR", muv)], list(CDIS_NOISE_MAPS),
                    "noise maps")
    br = G["Dissolve Noise Brightness"]
    nv = b.m("MULTIPLY_ADD", channel(b, nm["Noise"], nm["Noise Alpha"], G["Dissolve Noise Channel"]), br,
             b.m("MULTIPLY", G["Dissolve Noise Bias"], br))
    mk = b.m("MULTIPLY_ADD", channel(b, nm["Mask"], nm["Mask Alpha"], G["Dissolve Mask Channel"]), G["Dissolve Mask Brightness"],
             G["Dissolve Mask Bias"])
    nv = b.switch("FLOAT", G["Dissolve Noise Mask"], nv, b.m("MULTIPLY", nv, mk), "noise mask")
    nv = b.switch("FLOAT", G["Dissolve Noise"], 0.0, nv, "noise")
    b.new_frame("Each layer: tex UV (0 UV0, 1 UV1, 2+ UV2) x ST + frac(t speed) + noise x intensity; gradient by mode (0 UV0, 1 UV1, "
                "2 object, 3 world - origin, 4 UV2) . dir; v = lerp(gradient, tex, weight) - value", rows=12, color=(0.15, 0.2, 0.25))
    uv2 = b.new("ShaderNodeUVMap", "UV2", uv_map="UV2").outputs["UV"]
    obj = unity_object(b)
    wrl = unity_axes(b, b.v("SUBTRACT", b.new("ShaderNodeNewGeometry").outputs["Position"],
                            b.new("ShaderNodeObjectInfo").outputs["Location"]))
    duvs, grads = [], []
    for pre, feat, suf in CDIS_LAYERS:
        P = lambda n: G[pre + n]
        b.new_frame("Layer UV " + ("2" if duvs else "1"), rows=10, color=(0.15, 0.2, 0.25))
        tuv = uv_set(b, b.m("MINIMUM", P("UV"), 2.0), 3, feat + " UV set")
        tuv = scroll(b.v("MULTIPLY_ADD", tuv, P("Scale"), P("Offset")), P("Speed U"), P("Speed V"))
        duvs.append(b.v("ADD", tuv, b.xyz(b.m("MULTIPLY", nv, P("Noise")), b.m("MULTIPLY", nv, P("Noise")), 0.0), label=feat + " UV"))
        dn = b.v("NORMALIZE", P("Dir"))
        dx, dy, _ = b.sepxyz(dn)
        d2 = b.xyz(dx, dy, 0.0)
        grads.append(b.index_switch("FLOAT", b.m("MINIMUM", P("Mode"), 4.0),
                                    [b.v("DOT_PRODUCT", uv0, d2), b.v("DOT_PRODUCT", uv1, d2), b.v("DOT_PRODUCT", obj, dn),
                                     b.v("DOT_PRODUCT", wrl, dn), b.v("DOT_PRODUCT", uv2, d2)], feat + " gradient"))
    b.new_frame("Dissolve maps", rows=10, color=(0.15, 0.2, 0.25))
    dm = b.evaluate(G["Dissolve Maps"], [("Dissolve UV", "VECTOR", duvs[0]), ("Dissolve 2 UV", "VECTOR", duvs[1])], list(CDIS_MAPS),
                    "dissolve maps")
    vs, ts = [], []
    for (pre, feat, suf), grad, out in zip(CDIS_LAYERS, grads, ("Dissolve", "Dissolve 2")):
        P = lambda n: G[pre + n]
        tex = channel(b, dm[out], dm[out + " Alpha"], P("Channel"))
        v = b.m("SUBTRACT", b.mixf(P("Weight"), grad, tex), P("Value"), label=feat + " v")
        vs.append(v)
        ts.append(b.m("SUBTRACT", 1.0, b.sat(b.m("DIVIDE", v, b.m("MAXIMUM", P("Edge Width"), 1e-5)))))
    rm = b.evaluate(G["Dissolve Ramp Maps"], [("Ramp UV", "VECTOR", b.xyz(ts[0], ts[0], 0.0)),
                                              ("Ramp 2 UV", "VECTOR", b.xyz(ts[1], ts[1], 0.0))], list(CDIS_RAMP_MAPS), "edge ramps")
    b.new_frame("Edge: e = 1 - sat((v - width + fade) / fade), or with the edge ramp e = colour.a sat(t / fade), colour x ramp(t); "
                "lerp lit and shadow colours to it, emission alpha += e (1 - alpha); cut where v < .001 (layer 2: v1 v2)",
                rows=12, color=(0.25, 0.15, 0.12))
    ci, co, cur = le_chain(b, G, "Char Dissolve", "Char Dissolve")
    col, shd, ea = cur["Color"], cur["Shadow Color"], cur["Emission Alpha"]
    ramp_on = G["Char Dissolve Edge Ramp"]
    keep_v = 1.0
    for (pre, feat, suf), v, tt, rk in zip(CDIS_LAYERS, vs, ts, ("Ramp", "Ramp 2")):
        P = lambda n: G[pre + n]
        fade = b.m("MAXIMUM", P("Edge Fade"), 1e-5)
        e0 = b.m("SUBTRACT", 1.0, b.sat(b.m("DIVIDE", b.m("ADD", b.m("SUBTRACT", v, P("Edge Width")), P("Edge Fade")), fade)))
        e1 = b.m("MULTIPLY", P("Edge Alpha"), b.sat(b.m("DIVIDE", tt, fade)))
        ecol_r = b.v("MULTIPLY", P("Edge Color"), rm[rk])
        e = b.switch("FLOAT", ramp_on, e0, e1, feat + " edge")
        ecol = b.switch("RGBA", ramp_on, P("Edge Color"), ecol_r, feat + " edge colour")
        on = G[feat]
        e = b.switch("FLOAT", on, 0.0, e, feat + " on")
        col = b.mixc(e, col, ecol, feat + " lit")
        shd = b.mixc(e, shd, ecol, feat + " shadow")
        ea = b.m("MULTIPLY_ADD", e, b.m("SUBTRACT", 1.0, ea), ea, label=feat + " emission")
        vk = b.switch("FLOAT", on, 1.0, v, feat + " cut v")
        keep_v = vk if keep_v == 1.0 else b.m("MULTIPLY", keep_v, vk, label="v1 v2")
        if feat == "Char Dissolve":
            first = vk
    le_finish(b, g, go, G, "Char Dissolve", co, cur, {"Color": col, "Shadow Color": shd, "Emission Alpha": ea})
    keep = b.m("MULTIPLY", ge(b, first, 0.001), ge(b, keep_v, 0.001), label="keep")
    link(g, b.switch("FLOAT", b.m("MAXIMUM", G["Char Dissolve"], G["Char Dissolve 2"]), 1.0, keep, "any layer"), "Keep", go)
    finish(g, go, b)


def normalize_max(b, c, label):
    return b.v("SCALE", c, scale=b.m("DIVIDE", 1.0, b.m("MAXIMUM", maxc(b, c), 1.0)), label=label)


NSCOL = [(n, t, d) for n, t, d, k in NIGHTSOUL_COLOR]
NSBODY = [(n, t, d) for n, t, d, k in NIGHTSOUL_SPEC]
NSSHELL = [(n, t, d) for n, t, d, k in NIGHTSOUL_SHELL]
NSPOWER = [("Nightsoul Strength", "FLOAT", 1.0)]
NSGLOWPOWER = [("Nightsoul Glow Strength", "FLOAT", 1.0)]
NSUI = NSPOWER + NSBODY + NSGLOWPOWER + [x for x in NSSHELL if x[0] not in {n for n, t, d in NSBODY}] + \
    [("Nightsoul Behind", "FLOAT", 1.0), ("Nightsoul Wobble Smooth", "FLOAT", 0.0)]
NSGLOW = ("Nightsoul Glow", "Nightsoul Width", "Nightsoul Wobble", "Nightsoul Behind")


def nightsoul_color_group():
    g, gi, go, b = start("GI Nightsoul Color")
    sock(g, "Nightsoul Noise Maps", IN, CL)
    sock(g, "Nightsoul Ramp Maps", IN, CL)
    for n, t, d in NSCOL:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Color", OUT, C)
    G = gi.outputs
    b.new_frame("Screen noise: uv = window (x, y H/W) x noise scale + frac(t speed); second read shifted by the first x "
                "turbulence", rows=10, color=(0.2, 0.2, 0.2))
    win = b.new("ShaderNodeTexCoord").outputs["Window"]
    wx, wy, _ = b.sepxyz(win)
    asp = b.attr("gi_screen_aspect", "VIEW_LAYER", "screen H / W")
    aspect = b.mixf(asp.outputs["Alpha"], 0.5625, asp.outputs["Fac"], "aspect (16:9 if unset)")
    suv = b.xyz(wx, b.m("MULTIPLY", wy, aspect), 0.0, "screen uv")
    t_ = fx_time(b)

    def flow(spd):
        sx, sy, _ = b.sepxyz(fx_dir(b, spd))
        return b.xyz(b.m("FRACT", b.m("MULTIPLY", t_, sx)), b.m("FRACT", b.m("MULTIPLY", t_, sy)), 0.0)
    base = b.v("SCALE", b.v("MULTIPLY", suv, G["Nightsoul Noise Scale"]), scale=fx_size(b), label="live pattern size")
    uva = b.v("ADD", base, flow(G["Nightsoul Noise Speed 2"]), label="noise uv 1")
    uvb = b.v("ADD", base, flow(G["Nightsoul Noise Speed"]), label="noise uv 2")
    n1 = b.sep(b.evaluate(G["Nightsoul Noise Maps"], [("Noise UV", "VECTOR", uva)], list(NIGHTSOUL_NOISE), "noise 1")["Noise"])[0]
    sh = b.m("MULTIPLY", n1, G["Nightsoul Turbulence"])
    uvb = b.v("ADD", uvb, b.xyz(sh, sh, 0.0), label="turbulent uv")
    n2 = b.sep(b.evaluate(G["Nightsoul Noise Maps"], [("Noise UV", "VECTOR", uvb)], list(NIGHTSOUL_NOISE), "noise 2")["Noise"])[0]
    b.new_frame("Colour = ramp(noise, .75) x ramp(time of day / 24, .25) (top row by noise, bottom row by the hour)", rows=8,
                color=(0.25, 0.2, 0.15))
    tod = b.attr("gi_time_of_day", "VIEW_LAYER", "time of day (Game Lighting)")
    hour = b.mixf(tod.outputs["Alpha"], 12.0, tod.outputs["Fac"], "hour (noon if unset)")
    rm = b.evaluate(G["Nightsoul Ramp Maps"], [("Ramp UV", "VECTOR", b.xyz(n2, 0.75, 0.0)),
                                               ("Ramp Day UV", "VECTOR", b.xyz(b.m("MULTIPLY", hour, 0.041666), 0.25, 0.0))],
                    list(NIGHTSOUL_RAMP), "ramps")
    link(g, b.v("MULTIPLY", rm["Ramp"], rm["Ramp Day"], label="nightsoul colour"), "Color", go)
    finish(g, go, b)


def nightsoul_group():
    g, gi, go, b = start("GI Nightsoul")
    sock(g, "Nightsoul", IN, BO, False)
    for n in ("Nightsoul Noise Maps", "Nightsoul Ramp Maps", "Nightsoul Mask Maps"):
        sock(g, n, IN, CL)
    for n, t, d in NSPOWER + NSBODY:
        sock(g, n, IN, SOCK[t], d)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    G = gi.outputs
    b.new_frame("Body: colour x body multiplier x scale, masked by the paint mask channel x opacity; lit colour only, "
                "emission alpha up by the mask", rows=10, color=(0.25, 0.15, 0.12))
    col = b.group("GI Nightsoul Color", "nightsoul colour", Nightsoul__Noise__Maps=G["Nightsoul Noise Maps"],
                  Nightsoul__Ramp__Maps=G["Nightsoul Ramp Maps"],
                  **{n.replace(" ", "__"): G[n] for n, t, d in NSCOL}).outputs["Color"]
    col = b.v("SCALE", b.v("MULTIPLY", col, G["Nightsoul Body Color"]), scale=G["Nightsoul Color Scale"], label="body colour")
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    mk = b.evaluate(G["Nightsoul Mask Maps"], [("Mask UV", "VECTOR", uv0)], list(NIGHTSOUL_MASK), "paint mask")
    m = b.m("MULTIPLY", channel(b, mk["Mask"], mk["Mask Alpha"], G["Nightsoul Mask Channel"]), G["Nightsoul Body Opacity"],
            label="mask")
    m = b.m("MULTIPLY", m, b.sat(G["Nightsoul Strength"]), label="fade below 1")
    ci, co, cur = le_chain(b, G, "Nightsoul", "Nightsoul")
    power = b.m("MULTIPLY", fx_bright(b), b.m("MAXIMUM", G["Nightsoul Strength"], 1.0), label="brighter above 1")
    live = b.mixv(m, (1.0, 1.0, 1.0), b.v("SCALE", fx_tint(b), scale=power), label="live brightness and tint (masked)")
    tinted = normalize_max(b, b.mixc(m, cur["Color"], col), "nightsoul lit (max 1)")
    new = {"Color": b.v("MULTIPLY", b.mixc(m, cur["Color"], tinted, label="unmasked keeps lit"), live),
           "Emission Alpha": b.m("MULTIPLY_ADD", m, b.m("SUBTRACT", 1.0, cur["Emission Alpha"]), cur["Emission Alpha"])}
    le_finish(b, g, go, G, "Nightsoul", co, cur, new)
    finish(g, go, b)


def nightsoul_outline_group():
    g, gi, go, b = start("GI Nightsoul Outline")
    sock(g, "Nightsoul", IN, BO, False)
    for n in ("Nightsoul Noise Maps", "Nightsoul Ramp Maps"):
        sock(g, n, IN, CL)
    for n, t, d in NSGLOWPOWER + NSSHELL:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Nightsoul Behind", IN, F, 1.0)
    sock(g, "Nightsoul Wobble Smooth", IN, F, 0.0)
    sock(g, "Shader", OUT, S)
    sock(g, "Displacement", OUT, V)
    G = gi.outputs
    b.new_frame("Glow colour (fully emissive shell, NYXSTATEOUTLINE pass)", rows=6, color=(0.25, 0.15, 0.12))
    col = b.group("GI Nightsoul Color", "nightsoul colour", Nightsoul__Noise__Maps=G["Nightsoul Noise Maps"],
                  Nightsoul__Ramp__Maps=G["Nightsoul Ramp Maps"],
                  **{n.replace(" ", "__"): G[n] for n, t, d in NSCOL}).outputs["Color"]
    col = normalize_max(b, b.v("SCALE", col, scale=G["Nightsoul Color Scale"]), "glow colour (max 1)")
    power = b.m("MULTIPLY", fx_bright(b), b.m("MAXIMUM", G["Nightsoul Glow Strength"], 1.0), label="brighter above 1")
    col = b.v("SCALE", b.v("MULTIPLY", col, fx_tint(b)), scale=power, label="live brightness and tint")
    b.new_frame("Width = height lerp(range x scale) + wobble noise(object pos) x height lerp(range x wobble); offset "
                "0.005 x vertex alpha x width, sideways to the view (outline normal)", rows=12, color=(0.15, 0.2, 0.25))
    an = b.attr("gi_outline_normal", "GEOMETRY", "gi_outline_normal (GI Outline modifier)")
    nt = b.new("ShaderNodeVectorTransform", "object -> world", vector_type="NORMAL", convert_from="OBJECT", convert_to="WORLD")
    b.put(nt.inputs["Vector"], an.outputs["Vector"])
    n = b.v("NORMALIZE", nt.outputs[0])
    fw = b.new("ShaderNodeVectorTransform", "Camera forward (world)", vector_type="VECTOR", convert_from="CAMERA", convert_to="WORLD")
    b.put(fw.inputs["Vector"], (0.0, 0.0, 1.0))
    f = b.v("NORMALIZE", fw.outputs[0])
    raw = b.v("SUBTRACT", n, b.v("SCALE", f, scale=b.v("DOT_PRODUCT", n, f)), label="view-plane normal")
    side = b.v("SCALE", raw, scale=b.m("INVERSE_SQRT", b.m("ADD", b.v("DOT_PRODUCT", raw, raw), 0.0001)),
               label="normalize(xy, 0.01).xy")
    ox, oy, oz = b.sepxyz(b.new("ShaderNodeTexCoord").outputs["Object"])
    piv = b.attr("gi_nightsoul_pivot", "OBJECT", "pelvis height (game root)")
    height = b.m("SUBTRACT", oz, piv.outputs["Fac"], label="height above pelvis")

    def hlerp(rng, scale, on, hr, label):
        rx, ry, _ = b.sepxyz(rng)
        lo = b.m("MULTIPLY", rx, scale)
        hi = b.m("MULTIPLY", ry, scale)
        hz, hw, _ = b.sepxyz(hr)
        k = b.sat(b.m("SUBTRACT", b.m("MULTIPLY", height, hz), hw))
        return b.switch("FLOAT", on, scale, b.mixf(k, lo, hi), label)
    width = hlerp(G["Nightsoul Width Range"], G["Nightsoul Width"], G["Nightsoul Width Lerp"], G["Nightsoul Width Height"], "width")
    wob = hlerp(G["Nightsoul Wobble Range"], G["Nightsoul Wobble"], G["Nightsoul Wobble Lerp"], G["Nightsoul Wobble Height"], "wobble")
    sx, sy, _ = b.sepxyz(b.v("SCALE", G["Nightsoul Wobble Scale"], scale=fx_size(b), label="live pattern size"))
    vx, vy, _ = b.sepxyz(fx_dir(b, G["Nightsoul Wobble Speed"]))
    t_ = fx_time(b)
    wuv = b.xyz(b.m("ADD", b.m("MULTIPLY", b.m("MULTIPLY", b.m("SUBTRACT", ox, height), sx), 0.5), b.m("FRACT", b.m("MULTIPLY", t_, vx))),
                b.m("ADD", b.m("MULTIPLY", oy, sy), b.m("FRACT", b.m("MULTIPLY", t_, vy))), 0.0, "wobble uv")
    def tap(uv, label):
        return b.sep(b.evaluate(G["Nightsoul Noise Maps"], [("Noise UV", "VECTOR", uv)], list(NIGHTSOUL_NOISE), label)["Noise"])[1]
    wn = tap(wuv, "wobble noise")
    b.new_frame("Wobble Smooth (add-on, 0 = game): average of 4 taps around the wobble uv, softens the hard flame edges",
                rows=8, color=(0.2, 0.2, 0.2))
    r = b.m("MULTIPLY", G["Nightsoul Wobble Smooth"], 0.06, label="blur radius (uv)")
    nr = b.m("MULTIPLY", r, -1.0)
    taps = [tap(b.v("ADD", wuv, b.xyz(dx, dy, 0.0)), "wobble tap") for dx, dy in ((r, 0.0), (nr, 0.0), (0.0, r), (0.0, nr))]
    avg = b.m("MULTIPLY", b.m("ADD", b.m("ADD", taps[0], taps[1]), b.m("ADD", taps[2], taps[3])), 0.25, label="4-tap average")
    wn = b.mixf(b.sat(G["Nightsoul Wobble Smooth"]), wn, b.m("MULTIPLY_ADD", avg, 0.8, b.m("MULTIPLY", wn, 0.2)), "smoothed noise")
    w = b.m("MULTIPLY_ADD", wn, wob, width, label="shell width")
    va = b.new("ShaderNodeVertexColor", "Vertex colour Col", layer_name="Col").outputs["Alpha"]
    off = b.m("MULTIPLY", b.m("MULTIPLY", va, 0.005), w, label="offset (m)")
    b.new_frame("Behind the character (game: stencil NotEqual): move back along this point's own view ray (Incoming, "
                "right for perspective and ortho), so the screen position stays the same", rows=6, color=(0.25, 0.2, 0.12))
    inc = b.v("NORMALIZE", b.new("ShaderNodeNewGeometry").outputs["Incoming"], label="towards the viewer")
    disp = b.v("ADD", b.v("SCALE", side, scale=off), b.v("SCALE", inc, scale=b.m("MULTIPLY", G["Nightsoul Behind"], -1.0)),
               label="widen + push back")
    disp = b.switch("VECTOR", G["Nightsoul"], (0.0, 0.0, 0.0), disp, "Nightsoul")
    vd = b.new("ShaderNodeVectorDisplacement", space="WORLD")
    b.put(vd.inputs["Vector"], disp)
    b.put(vd.inputs["Midlevel"], 0.0)
    b.put(vd.inputs["Scale"], 1.0)
    link(g, vd.outputs[0], "Displacement", go)
    b.new_frame("Shader: emission, transparent while Nightsoul is off", rows=4, color=(0.2, 0.2, 0.2))
    em = b.new("ShaderNodeEmission")
    b.put(em.inputs["Color"], col)
    tr = b.new("ShaderNodeBsdfTransparent")
    lp = b.new("ShaderNodeLightPath")
    show = b.m("MULTIPLY", b.switch("FLOAT", G["Nightsoul"], 0.0, 1.0, "Nightsoul on"), b.m("SUBTRACT", 1.0, lp.outputs["Is Shadow Ray"]),
               label="no shadow")
    show = b.m("MULTIPLY", show, b.sat(G["Nightsoul Glow Strength"]), label="fade below 1")
    mx = b.new("ShaderNodeMixShader")
    b.put(mx.inputs[0], show)
    b.link(tr.outputs[0], mx.inputs[1])
    b.link(em.outputs[0], mx.inputs[2])
    link(g, mx.outputs[0], "Shader", go)
    finish(g, go, b)


NFLOW = [(n, t, d) for n, t, d, k in NOISEFLOW_SPEC]


def noise_flow_group():
    g, gi, go, b = start("GI Noise Flow")
    sock(g, "Noise Flow", IN, BO, False)
    sock(g, "Noise Flow Maps", IN, CL)
    for n, t, d in NFLOW:
        sock(g, n, IN, SOCK[t], d)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    G = gi.outputs
    b.new_frame("Object screen UV: pixel screen uv minus the object origin's screen uv (persp: xy / (z tan), ortho: xy / "
                "half height)", rows=10, color=(0.2, 0.2, 0.2))
    po = b.new("ShaderNodeVectorTransform", "Origin (camera)", vector_type="POINT", convert_from="OBJECT", convert_to="CAMERA")
    b.put(po.inputs["Vector"], (0.0, 0.0, 0.0))
    pos = b.new("ShaderNodeNewGeometry").outputs["Position"]
    pf = b.new("ShaderNodeVectorTransform", "Pixel (camera)", vector_type="POINT", convert_from="WORLD", convert_to="CAMERA")
    b.put(pf.inputs["Vector"], pos)
    tanv = b.attr("gi_outline_tan", label="tan(fov/2)").outputs["Factor"]
    asp = b.attr("gi_screen_aspect", "VIEW_LAYER", "screen H / W")
    aspect = b.mixf(asp.outputs["Alpha"], 0.5625, asp.outputs["Fac"], "aspect (16:9 if unset)")
    oh = b.attr("gi_outline_ortho_h", label="ortho half height").outputs["Factor"]
    orth = b.attr("gi_outline_ortho", label="ortho view").outputs["Factor"]

    def ndc(p):
        x, y, z = b.sepxyz(p)
        zz = b.m("MAXIMUM", z, 0.001)
        px = b.m("DIVIDE", x, b.m("MULTIPLY", zz, b.m("DIVIDE", tanv, aspect)))
        py = b.m("DIVIDE", y, b.m("MULTIPLY", zz, tanv))
        ox = b.m("DIVIDE", x, b.m("DIVIDE", oh, aspect))
        oy = b.m("DIVIDE", y, oh)
        return b.mixv(orth, b.xyz(px, py, 0.0), b.xyz(ox, oy, 0.0))
    suv = b.v("SCALE", b.v("SUBTRACT", ndc(pf.outputs[0]), ndc(po.outputs[0])), scale=0.5, label="object screen uv")
    suv = b.v("SCALE", suv, scale=fx_size(b), label="live pattern size")
    b.new_frame("Distance: d = sat((camera distance - Distance) / Range), uv scale lerp(Near, Far, d)", rows=5,
                color=(0.15, 0.2, 0.25))
    cp = b.new("ShaderNodeVectorTransform", "Camera position (world)", vector_type="POINT", convert_from="CAMERA",
               convert_to="WORLD")
    b.put(cp.inputs["Vector"], (0.0, 0.0, 0.0))
    dist = b.v("LENGTH", b.v("SUBTRACT", pos, cp.outputs[0]))
    dk = b.sat(b.m("DIVIDE", b.m("SUBTRACT", dist, G["Noise Flow Distance"]), b.m("MAXIMUM", G["Noise Flow Distance Range"], 1e-4)))
    k = b.mixf(dk, G["Noise Flow Near UV"], G["Noise Flow Far UV"], "uv scale")
    t_ = fx_time(b)

    def flow(spd):
        sx, sy, _ = b.sepxyz(fx_dir(b, spd))
        return b.xyz(b.m("FRACT", b.m("MULTIPLY", t_, sx)), b.m("FRACT", b.m("MULTIPLY", t_, sy)), 0.0)
    b.new_frame("Warp: channel(FlowWarp((uv st) k + frac(t speed))) x intensity shifts the noise uv; noise: "
                "channel(Noise((uv st + warp) k + frac(t speed))) x intensity x colour x vertex R, added to the lit colour",
                rows=12, color=(0.25, 0.2, 0.15))
    wuv = b.v("ADD", b.v("SCALE", b.v("MULTIPLY_ADD", suv, G["Noise Flow Warp Scale"], G["Noise Flow Warp Offset"]), scale=k),
              flow(G["Noise Flow Warp Speed"]), label="warp uv")
    wm = b.evaluate(G["Noise Flow Maps"], [("Noise UV", "VECTOR", (0.0, 0.0, 0.0)), ("Warp UV", "VECTOR", wuv)],
                    list(NOISEFLOW_MAPS), "warp")
    w = b.m("MULTIPLY", channel(b, wm["Warp"], 0.0, G["Noise Flow Warp Channel"]), G["Noise Flow Warp Intensity"], label="warp")
    base = b.v("ADD", b.v("MULTIPLY_ADD", suv, G["Noise Flow Scale"], G["Noise Flow Offset"]), b.xyz(w, w, 0.0))
    nuv = b.v("ADD", b.v("SCALE", base, scale=k), flow(G["Noise Flow Speed"]), label="noise uv")
    nm_ = b.evaluate(G["Noise Flow Maps"], [("Noise UV", "VECTOR", nuv), ("Warp UV", "VECTOR", (0.0, 0.0, 0.0))],
                     list(NOISEFLOW_MAPS), "noise")
    n = b.m("MULTIPLY", channel(b, nm_["Noise"], 0.0, G["Noise Flow Channel"]), G["Noise Flow Intensity"], label="noise")
    vr = b.sep(b.new("ShaderNodeVertexColor", "Vertex colour Col", layer_name="Col").outputs["Color"])[0]
    add = b.v("SCALE", G["Noise Flow Color"], scale=b.m("MULTIPLY", n, vr), label="noise colour")
    add = b.v("SCALE", b.v("MULTIPLY", add, fx_tint(b)), scale=fx_bright(b), label="live brightness and tint")
    ci, co, cur = le_chain(b, G, "Noise Flow", "Noise Flow")
    le_finish(b, g, go, G, "Noise Flow", co, cur, {"Color": b.v("ADD", cur["Color"], add, label="lit + noise")})
    finish(g, go, b)


SFROZEN = [("Status Frozen Intensity", "FLOAT", 0.9)]


def status_frozen_group():
    g, gi, go, b = start("GI Status Frozen")
    sock(g, "Status Frozen", IN, BO, False)
    sock(g, "Status Frozen Maps", IN, CL)
    for n, t, d in SFROZEN:
        sock(g, n, IN, SOCK[t], d)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    G = gi.outputs
    b.new_frame("Tangent frame (UV0) and view: T, B from Normal Map nodes, N = normal, V = to camera; "
                "Vts = normalize(T.V, B.V, N.V); parallax uv = UV0 - Vts.xy x 0.065", rows=10, color=(0.15, 0.2, 0.25))
    geo = b.new("ShaderNodeNewGeometry")
    nrm = geo.outputs["Normal"]
    vw = geo.outputs["Incoming"]

    def basis(c, label):
        nm = b.new("ShaderNodeNormalMap", label, space="TANGENT", uv_map="UV0")
        b.put(nm.inputs["Color"], c)
        return nm.outputs["Normal"]
    tt = basis((1.0, 0.5, 0.5, 1.0), "tangent T")
    bt = basis((0.5, 1.0, 0.5, 1.0), "bitangent B")
    def live(name, label):
        return b.m("ADD", b.attr("gi_fx_" + name, "OBJECT").outputs["Fac"], 1.0, label=label)

    def live_rgb(name, label):
        return b.v("ADD", b.attr("gi_fx_" + name, "OBJECT").outputs["Vector"], (1.0, 1.0, 1.0), label=label)
    size = live("status_size_delta", "live pattern size")
    depth = live("status_depth_delta", "live ice depth")
    uv = b.v("SCALE", b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"], scale=size, label="UV0 x size")
    vts = b.v("NORMALIZE", b.xyz(b.v("DOT_PRODUCT", tt, vw), b.v("DOT_PRODUCT", bt, vw), b.v("DOT_PRODUCT", nrm, vw)),
              label="view (tangent)")
    vx, vy, _ = b.sepxyz(vts)
    par = b.m("MULTIPLY", 0.065, depth, label="parallax x depth")
    puv = b.v("SUBTRACT", uv, b.xyz(b.m("MULTIPLY", vx, par), b.m("MULTIPLY", vy, par), 0.0), label="parallax uv")
    b.new_frame("Ice (Effect_Forzen, constants compiled in): tn = (TillingNormal x 2 - 1) x (.3144, .3215, .5756), "
                "N' = T tn.x + B tn.y + N tn.z (not normalized); f = (1 - N'.V)^5; ice = IceBump(parallax).r x blue; "
                "col = lerp(ice, Cube(reflect(-V, N')) x 1.5, Triplanar.g x .3) + (.7 f)^1.5 x cyan", rows=14,
                color=(0.15, 0.22, 0.28))
    m1 = b.evaluate(G["Status Frozen Maps"], [("Normal UV", "VECTOR", uv), ("Bump UV", "VECTOR", puv), ("Ice UV", "VECTOR", uv),
                                               ("Cube Dir", "VECTOR", (0.0, 0.0, 1.0))], list(STATUS_FROZEN_MAPS), "ice maps")
    tn = b.v("MULTIPLY", b.v("MULTIPLY_ADD", m1["Normal"], (2.0, 2.0, 2.0), (-1.0, -1.0, -1.0)),
             (0.31440717, 0.321472287, 0.575645328), label="tiling normal (scaled)")
    tnx, tny, tnz = b.sepxyz(tn)
    tnx = b.m("MULTIPLY", tnx, depth, label="bump x depth")
    tny = b.m("MULTIPLY", tny, depth, label="bump y depth")
    np_ = b.v("ADD", b.v("ADD", b.v("SCALE", tt, scale=tnx), b.v("SCALE", bt, scale=tny)), b.v("SCALE", nrm, scale=tnz),
              label="N' (not normalized)")
    f5 = b.m("POWER", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, b.v("DOT_PRODUCT", np_, vw)), 1e-4), 5.0, label="fresnel ^5")
    rim = b.m("POWER", b.m("MAXIMUM", b.m("MULTIPLY", f5, 0.7), 1e-4), 1.5, label="rim (.7 f)^1.5")
    rd = b.v("NORMALIZE", b.v("SUBTRACT", b.v("SCALE", np_, scale=b.m("MULTIPLY", b.v("DOT_PRODUCT", vw, np_), 2.0)), vw),
             label="reflect dir")
    m2 = b.evaluate(G["Status Frozen Maps"], [("Normal UV", "VECTOR", uv), ("Bump UV", "VECTOR", uv), ("Ice UV", "VECTOR", uv),
                                               ("Cube Dir", "VECTOR", rd)], list(STATUS_FROZEN_MAPS), "cube map")
    bump = b.sep(m1["Bump"])[0]
    tri = b.sep(m1["Ice"])[1]
    ice = b.v("MULTIPLY_ADD", b.xyz(bump, bump, bump), (0.258037686, 0.52074641, 0.687476039),
              (0.000727850478, 0.00213609892, 0.00395620242), label="ice tint")
    b.new_frame("Live look controls (object attributes, 1 = game, no recompile): tint on the ice tint, reflection on the cube, "
                "edge glow x glow colour on the cyan rim; size and depth above", rows=8, color=(0.2, 0.2, 0.25))
    ice = b.v("MULTIPLY", ice, live_rgb("status_tint_delta", "live ice tint"), label="ice tint x live")
    shine = b.m("MULTIPLY", 1.5, live("status_shine_delta", "live reflection"), label="cube x reflection")
    col = b.mixc(b.m("MULTIPLY", tri, 0.3), ice, b.v("SCALE", m2["Cube"], scale=shine), "ice + cube")
    glow = b.v("SCALE", b.v("MULTIPLY", (0.542570591, 0.872235656, 1.0), live_rgb("status_glow_color_delta", "live glow colour")),
               scale=b.m("MULTIPLY", rim, live("status_glow_delta", "live edge glow")), label="edge glow")
    col = b.v("ADD", col, glow, label="ice colour")
    b.new_frame("Blend: lit and shadow colours lerp to the ice colour by Intensity x live Strength (object gi_fx_status_delta); "
                "emission alpha to 0.6", rows=6, color=(0.2, 0.2, 0.25))
    fi = b.sat(b.m("MULTIPLY", G["Status Frozen Intensity"],
                   b.m("ADD", b.attr("gi_fx_status_delta", "OBJECT").outputs["Fac"], 1.0), label="frozen intensity"))
    ci, co, cur = le_chain(b, G, "Status Frozen", "Status Frozen")
    le_finish(b, g, go, G, "Status Frozen", co, cur,
              {"Color": b.mixc(fi, cur["Color"], col, "frozen lit"), "Shadow Color": b.mixc(fi, cur["Shadow Color"], col, "frozen shadow"),
               "Emission Alpha": b.mixf(fi, cur["Emission Alpha"], 0.6, "frozen alpha")})
    finish(g, go, b)


SFAKE = [(n, t, d) for n, t, d in FAKEPOINT_SPEC]


def fake_point_group():
    g, gi, go, b = start("GI Fake Point")
    sock(g, "Fake Point", IN, BO, False)
    sock(g, "Fake Point Maps", IN, CL)
    for n, t, d in SFAKE:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "LightMap Alpha", IN, F, 0.0)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    G = gi.outputs
    b.new_frame("Fake point light (Character_Base_Uber ENABLE_FAKEPOINT_ON): flicker = max(min, Noise(frac(t f), 0).r); "
                "k = sat(1 - (|P - point| - range) x 3.333); point = object gi_fake_point (an Empty on the rig)", rows=10,
                color=(0.28, 0.18, 0.12))
    t_ = fx_time(b)
    fu = b.m("FRACT", b.m("MULTIPLY", t_, G["Fake Point Frequency"]), label="flicker u")
    nz = b.evaluate(G["Fake Point Maps"], [("Noise UV", "VECTOR", b.xyz(fu, 0.0, 0.0))], list(FAKEPOINT_MAPS), "flicker")
    flick = b.m("MAXIMUM", G["Fake Point Frequency Min"], b.sep(nz["Noise"])[0], label="flicker")
    flick = b.switch("FLOAT", G["Fake Point Flicker"], 1.0, flick, "Fake Point Flicker")
    pos = b.new("ShaderNodeNewGeometry").outputs["Position"]
    pt = b.attr(FAKEPOINT_ATTR, "OBJECT", "fake point (world)").outputs["Vector"]
    d = b.v("LENGTH", b.v("SUBTRACT", pos, pt), label="distance")
    k = b.sat(b.m("MULTIPLY_ADD", b.m("SUBTRACT", d, G["Fake Point Range"]), -3.33333325, 1.0, label="falloff"))
    b.new_frame("Skin (lightmap A >= .8): skin intensity and colour greyed by skin saturate; lit colour x (1 + k I colour "
                "flicker); shadow colour untouched", rows=8, color=(0.25, 0.2, 0.15))
    skin = b.m("SUBTRACT", 1.0, b.m("LESS_THAN", G["LightMap Alpha"], 0.8), label="skin (A >= .8)")
    inten = b.mixf(skin, G["Fake Point Intensity"], G["Fake Point Skin Intensity"], "intensity")
    col = G["Fake Point Color"]
    lum = b.v("DOT_PRODUCT", col, (0.298999995, 0.587000012, 0.114), label="colour luma")
    skc = b.mixc(G["Fake Point Skin Saturate"], col, b.xyz(lum, lum, lum), "skin colour")
    col = b.mixc(skin, col, skc, "colour")
    add = b.v("SCALE", b.v("SCALE", col, scale=b.m("MULTIPLY", k, inten)), scale=b.m("MULTIPLY", flick, fx_bright(b)),
              label="fake light")
    add = b.v("MULTIPLY", add, fx_tint(b), label="x live tint")
    ci, co, cur = le_chain(b, G, "Fake Point", "Fake Point")
    le_finish(b, g, go, G, "Fake Point", co, cur,
              {"Color": b.v("MULTIPLY_ADD", cur["Color"], add, cur["Color"], label="lit x (1 + light)")})
    finish(g, go, b)


SCSTYLE = [(n, t, d) for n, t, d, k in CSTYLE_SPEC]


def character_style_group():
    g, gi, go, b = start("GI Character Style")
    sock(g, "Shadow Style", IN, BO, False)
    sock(g, "Dissolve Style", IN, BO, False)
    sock(g, "Character Style Maps", IN, CL)
    for n, t, d in SCSTYLE:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Surface", IN, BU)
    sock(g, "Light", IN, BU)
    sock(g, "Normal Map", IN, C, (0.5, 0.5, 1.0))
    sock(g, "LightMap Alpha", IN, F, 0.0)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    sock(g, "Keep", OUT, F)
    G = gi.outputs
    SU = b.unbundle(G["Surface"], [("Normal", "VECTOR"), ("View", "VECTOR")], "Surface")
    LI = b.unbundle(G["Light"], [("Dir", "VECTOR")], "Light")
    ci, co, cur = le_chain(b, G, "Shadow Style", "Shadow Style")
    b.new_frame("Shadow style (Character_Uber_ShadowStyle, _EnableShadowStyle): halftone dots from the warp texture break the "
                "shadow edge; t = N.L - offset; tiling near / far by camera distance; line map (normal B) .85 - .95 keeps "
                "the plain pick", rows=10, color=(0.2, 0.18, 0.28))
    ndl = b.v("DOT_PRODUCT", SU["Normal"], LI["Dir"], label="N.L")
    lb = b.sep(G["Normal Map"], "line map")[2]
    keep_pick = b.m("MULTIPLY", b.m("SUBTRACT", 1.0, b.m("LESS_THAN", lb, 0.85)), b.m("LESS_THAN", lb, 0.95), label="plain pick")
    skin = b.m("MULTIPLY", b.m("SUBTRACT", 1.0, b.m("LESS_THAN", G["LightMap Alpha"], 0.6)),
               b.m("LESS_THAN", G["LightMap Alpha"], 0.8), label="skin (.6 - .8)")
    t = b.m("SUBTRACT", ndl, b.mixf(skin, G["Shadow Warp Offset"], G["Shadow Warp Skin Offset"], "warp offset"), label="t")
    t = b.m("MAXIMUM", t, b.sat(b.m("SUBTRACT", b.m("ABSOLUTE", t), 1.0)), label="t clamped")
    far = b.sat(b.m("MULTIPLY", b.m("SUBTRACT", b.new("ShaderNodeCameraData").outputs["View Distance"], G["Shadow Warp Distance"]),
                    100.0, label="far"))
    til = b.mixf(far, G["Shadow Warp Near Tiling"], G["Shadow Warp Far Tiling"], "tiling")
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    wuv = b.v("MULTIPLY", b.v("SCALE", uv0, scale=til), G["Shadow Warp Scale"], label="halftone uv")
    wp = b.evaluate(G["Character Style Maps"], [("Warp UV", "VECTOR", wuv)], list(CSTYLE_MAPS), "halftone")
    d = b.sat(b.m("SUBTRACT", b.sep(wp["Warp"])[0], G["Shadow Warp Density"], label="dot"))
    h = b.m("MINIMUM", b.m("MULTIPLY", b.m("MULTIPLY_ADD", t, b.m("SUBTRACT", 1.0, d), d, label="dot to lit"), 2.0), 1.0,
            label="halftone")
    ins = cur["In Shadow"]
    dots = b.m("MAXIMUM", ins, b.m("LESS_THAN", h, 1.0), label="shadow by dots")
    use = b.mixf(keep_pick, dots, ins, "use shadow")
    col = b.mixc(use, cur["Color"], cur["Shadow Color"], "halftone colour")
    b.new_frame("Strokes: s = 1.176 min(line, .85); k = min(1, 3 max(sat(|N.L - offset| - range), N.L - offset)); colour x "
                "lerp(1, lerp(s, 1, k), scale). Rim: + colour x scale x sat(10 (1 - (N.V)^range) - 5) x (1 - sat(N.L)); lit "
                "colour desaturated by Shadow Saturation", rows=10, color=(0.22, 0.18, 0.26))
    s = b.m("MULTIPLY", b.m("MINIMUM", b.m("MAXIMUM", lb, 0.0), 0.85), 1.17647052, label="stroke line")
    q = b.m("SUBTRACT", ndl, G["Shadow Strock Offset"], label="q")
    k = b.m("MINIMUM", b.m("MULTIPLY", b.m("MAXIMUM", b.sat(b.m("SUBTRACT", b.m("ABSOLUTE", q), G["Shadow Strock Mask Range"])), q),
                           3.0), 1.0, label="stroke k")
    fac = b.m("MULTIPLY_ADD", b.m("SUBTRACT", b.mixf(k, s, 1.0, "stroke"), 1.0), G["Shadow Strock Scale"], 1.0, label="stroke factor")
    nv = b.m("MAXIMUM", b.v("DOT_PRODUCT", SU["Normal"], SU["View"]), 1e-4, label="N.V")
    rim = b.m("MULTIPLY", b.sat(b.m("MULTIPLY_ADD", b.m("SUBTRACT", 1.0, b.m("POWER", nv, G["Shadow Rim Range"])), 10.0, -5.0)),
              G["Shadow Rim Scale"], label="shadow rim")
    rim = b.m("MULTIPLY", rim, b.m("SUBTRACT", 1.0, b.sat(ndl)), label="rim off lit")
    lit = b.v("MULTIPLY_ADD", col, b.xyz(fac, fac, fac), b.v("SCALE", G["Shadow Rim Color"], scale=rim), label="styled colour")
    lum = b.v("DOT_PRODUCT", lit, (0.298999995, 0.587000012, 0.114), label="luma")
    lit = b.mixc(G["Shadow Saturation"], lit, b.xyz(lum, lum, lum), "saturation")
    shd = b.v("SCALE", cur["Shadow Color"], scale=fac, label="styled shadow")
    le_finish(b, g, go, G, "Shadow Style", co, cur, {"Color": lit, "Shadow Color": shd})
    b.new_frame("Dissolve style (Character_Uber_DissolveStyle, _DissolveStyle): x = UV1.y - value - .001; cut below 0, dithered "
                "fade over .095 (x 170 vs a 4x4 dither of 0..16)", rows=4, color=(0.25, 0.15, 0.15))
    uv1 = b.sepxyz(b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"])[1]
    dkeep = b.sat(b.m("MULTIPLY", b.m("SUBTRACT", b.m("SUBTRACT", uv1, G["Dissolve Style Value"]), 0.001), 10.625, label="style fade"))
    link(g, b.switch("FLOAT", G["Dissolve Style"], 1.0, dkeep, "Dissolve Style"), "Keep", go)
    finish(g, go, b)


SFLAME = [(n, t, d) for n, t, d, k in HAIRFLAME_SPEC]


def death_socks(g):
    sock(g, "Death Dissolve", IN, BO, False)
    sock(g, "Death Noise", IN, C, WHITE)
    for n, t, d in DEATH:
        sock(g, n, IN, SOCK[t], d)


def effect_death(b, G, shader):
    b.new_frame("Death status on an emissive effect (AvatarDeath): the flame lerps to the edge colour on the edge band, "
                "cut where the noise is under the threshold; off = the flame as is", rows=4, color=(0.25, 0.15, 0.15))
    ddg = b.group("GI Death Dissolve", Normal=b.new("ShaderNodeNewGeometry").outputs["Normal"])
    for n in ("Death Dissolve", "Death Noise") + tuple(n for n, t, d in DEATH):
        b.link(G[n], ddg.inputs[n])
    em = b.new("ShaderNodeEmission", "edge glow")
    b.link(ddg.outputs["Edge Color"], em.inputs["Color"])
    glow = b.new("ShaderNodeMixShader", "flame to edge")
    b.link(ddg.outputs["Edge"], glow.inputs[0])
    b.link(shader, glow.inputs[1])
    b.link(em.outputs[0], glow.inputs[2])
    cut = b.new("ShaderNodeMixShader", "death cut")
    b.link(ddg.outputs["Keep"], cut.inputs[0])
    b.link(b.new("ShaderNodeBsdfTransparent").outputs[0], cut.inputs[1])
    b.link(glow.outputs[0], cut.inputs[2])
    return cut.outputs[0]


def hair_flame_group():
    g, gi, go, b = start("GI Hair Flame")
    sock(g, "Hair Flame Maps", IN, CL)
    for n, t, d in SFLAME:
        sock(g, n, IN, SOCK[t], d)
    death_socks(g)
    sock(g, "Shader", OUT, S)
    sock(g, "Displacement", OUT, V)
    G = gi.outputs
    b.new_frame("Flaming hair (Character_Uber_Effect_HairVat): time, UV1 noise scrolled by speed (VertexTex for colour, "
                "VertTex for the push), UV0 colour map offset by the noise", rows=10, color=(0.28, 0.18, 0.12))
    t_ = fx_time(b)
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    uv1 = b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"]

    def scroll(pre, label):
        sx, sy, _ = b.sepxyz(fx_dir(b, G[pre + " Speed"]))
        base = b.v("MULTIPLY_ADD", uv1, G[pre + " Scale"], G[pre + " Offset"])
        return b.v("ADD", base, b.xyz(b.m("MULTIPLY", t_, sx), b.m("MULTIPLY", t_, sy), 0.0), label=label)
    m1 = b.evaluate(G["Hair Flame Maps"], [("Vertex UV", "VECTOR", scroll("Vertex Tex", "colour noise uv")),
                                            ("Lerp UV", "VECTOR", uv0), ("Vert UV", "VECTOR", scroll("Vert Tex", "push noise uv"))],
                    list(HAIRFLAME_MAPS), "noise")
    n = channel(b, m1["Vertex"], m1["Vertex Alpha"], G["Vertex Tex Channel"])
    luv = b.v("MULTIPLY_ADD", uv0, G["Lerp Scale"], G["Lerp Offset"])
    m2 = b.evaluate(G["Hair Flame Maps"], [("Vertex UV", "VECTOR", uv1), ("Vert UV", "VECTOR", uv1),
                                            ("Lerp UV", "VECTOR", b.v("ADD", luv, b.xyz(b.m("MULTIPLY", n, G["Noise Power"]),
                                                                                         b.m("MULTIPLY", n, G["Noise Power"]), 0.0),
                                                                        label="colour map uv"))],
                    list(HAIRFLAME_MAPS), "colour map")
    lr, lg, lb = b.sep(m2["Lerp"], "colour map")
    b.new_frame("Colour: hl = 1 + sin(t speed) bright; fresnel = 1.4 (1 - N.V)^2.32 + .3; lerp(dark, light, g) -> lerp to "
                "highlights x hl by fresnel x b -> lerp to ahomo x hl by r; x all brightness x day colour; emissive",
                rows=10, color=(0.28, 0.2, 0.12))
    hl = b.m("MULTIPLY_ADD", b.m("SINE", b.m("MULTIPLY", t_, G["Highlights Speed"])), G["Highlights Brightness"], 1.0, label="flicker")
    geo = b.new("ShaderNodeNewGeometry")
    ndv = b.v("DOT_PRODUCT", geo.outputs["Normal"], geo.outputs["Incoming"], label="N.V")
    fres = b.m("ADD", b.m("MULTIPLY", b.m("POWER", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, ndv), 1e-4), 2.32), 1.4), 0.3, label="fresnel")
    c = b.mixc(lg, G["Dark Color"], G["Light Color"], "dark to light")
    c = b.mixc(b.m("MULTIPLY", fres, lb), c, b.v("SCALE", G["Highlights Color"], scale=hl), "highlights")
    c = b.mixc(lr, c, b.v("SCALE", G["Ahomo Color"], scale=hl), "ahomo")
    c = b.v("MULTIPLY", b.v("MULTIPLY", c, G["All Color Brightness"]), G["Day Color"], label="flame colour")
    c = b.v("SCALE", b.v("MULTIPLY", c, fx_tint(b)), scale=fx_bright(b), label="live tint")
    em = b.new("ShaderNodeEmission")
    b.link(c, em.inputs["Color"])
    link(g, effect_death(b, G, em.outputs[0]), "Shader", go)
    b.new_frame("Push (vertex): (channel(VertTex) + add) x power x vertex R x sat(mask + vertex B) along the normal", rows=8,
                color=(0.15, 0.2, 0.25))
    vc = b.new("ShaderNodeVertexColor", "Vertex colour Col", layer_name="Col")
    vr, _, vb = b.sep(b.powc(vc.outputs["Color"], 1.0 / 2.2, "raw bytes"), "vertex colour")
    pv = channel(b, m1["Vert"], m1["Vert Alpha"], G["Vert Tex Channel"])
    off = b.m("MULTIPLY", b.m("MULTIPLY", b.m("ADD", pv, G["Vert Add"]), G["Vert Power"]),
              b.m("MULTIPLY", vr, b.sat(b.m("ADD", G["Vert Mask"], vb))), label="push")
    vd = b.new("ShaderNodeVectorDisplacement", "push (world)", space="WORLD")
    b.link(b.v("SCALE", geo.outputs["Normal"], scale=off), vd.inputs["Vector"])
    link(g, vd.outputs[0], "Displacement", go)
    finish(g, go, b)


SVAT = [(n, t, d) for n, t, d, k in VATFLAME_SPEC]


def vat_flame_group():
    g, gi, go, b = start("GI VAT Flame")
    sock(g, "VAT Flame Maps", IN, CL)
    for n, t, d in SVAT:
        sock(g, n, IN, SOCK[t], d)
    death_socks(g)
    sock(g, "Shader", OUT, S)
    sock(g, "Displacement", OUT, V)
    G = gi.outputs
    b.new_frame("Houdini VAT (Eff_Mavuika_VAT_Ramp): p = frac(t speed fps / N); frames cur = floor(pN)/N, next wraps; "
                "rows v = UV1.y - frame; blend by frac(pN)", rows=10, color=(0.28, 0.18, 0.12))
    t_ = fx_time(b)
    nf = b.m("MAXIMUM", G["VAT Frame Count"], 1.0, label="frames")
    p = b.m("FRACT", b.m("DIVIDE", b.m("MULTIPLY", b.m("MULTIPLY", t_, G["VAT Speed"]), G["VAT FPS"]), nf), label="playback")
    fn = b.m("MULTIPLY", p, nf, label="frame")
    cur = b.m("DIVIDE", b.m("FLOOR", fn), nf, label="current row")
    nxt = b.m("FRACT", b.m("DIVIDE", b.m("ADD", b.m("FLOOR", fn), 1.0), nf), label="next row")
    a = b.m("MULTIPLY", b.m("FRACT", fn), b.m("GREATER_THAN", nxt, 1e-5), label="blend")
    a = b.switch("FLOAT", G["VAT Interpolate"], 0.0, a, "Interpolate")
    uv1 = b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"]
    ux, uy, _ = b.sepxyz(uv1)
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"]
    u0x, u0y, _ = b.sepxyz(uv0)
    vc = b.new("ShaderNodeVertexColor", "Vertex colour Col", layer_name="Col")
    msx, msy, _ = b.sepxyz(G["Mask Scale"])
    mox, moy, _ = b.sepxyz(G["Mask Offset"])
    m2sx, m2sy, _ = b.sepxyz(G["Mask 2 Scale"])
    m2ox, m2oy, _ = b.sepxyz(G["Mask 2 Offset"])
    m2a = b.switch("FLOAT", G["Mask 2 Alpha Offset"], 0.0, vc.outputs["Alpha"], "alpha offset")
    mp = b.evaluate(G["VAT Flame Maps"], [
        ("Pos UV", "VECTOR", b.xyz(ux, b.m("SUBTRACT", uy, cur), 0.0)),
        ("Pos Next UV", "VECTOR", b.xyz(ux, b.m("SUBTRACT", uy, nxt), 0.0)),
        ("Ramp UV", "VECTOR", b.xyz(u0y, 0.5, 0.0)),
        ("Mask UV", "VECTOR", b.xyz(b.m("MULTIPLY_ADD", u0y, msy, moy), b.m("MULTIPLY_ADD", u0x, msx, mox), 0.0)),
        ("Mask 2 UV", "VECTOR", b.xyz(b.m("MULTIPLY_ADD", u0y, m2sy, m2oy), b.m("ADD", b.m("MULTIPLY_ADD", u0x, m2sx, m2ox), m2a), 0.0))],
        list(VATFLAME_MAPS), "flame maps")
    b.new_frame("Offset = floor(rgb 255) 256 / 65535 x (max - min) + min, blended; pushed in tangent space (T, N x T, N); "
                "the game's N x T runs along -V, Blender's bitangent along +V, so y is negated", rows=8, color=(0.15, 0.2, 0.25))

    def decode(c, label):
        q = b.v("MULTIPLY", b.v("FLOOR", b.v("SCALE", c, scale=255.0)), (256.0 / 65535.0, 256.0 / 65535.0, 256.0 / 65535.0))
        return b.v("MULTIPLY_ADD", q, b.v("SUBTRACT", G["VAT Bound Max"], G["VAT Bound Min"]), G["VAT Bound Min"], label=label)
    off = b.mixv(a, decode(mp["Pos"], "current offset"), decode(mp["Pos Next"], "next offset"), "VAT offset")
    off = b.v("MULTIPLY", off, (1.0, -1.0, 1.0), label="bitangent to Blender")
    vd = b.new("ShaderNodeVectorDisplacement", "VAT push (tangent)", space="TANGENT")
    b.link(off, vd.inputs["Vector"])
    link(g, vd.outputs[0], "Displacement", go)
    b.new_frame("Colour: ramps by UV0.y lerped, x tint; to highlight by mask, to highlight 2 by mask 2; x colour x day colour; "
                "emissive", rows=8, color=(0.28, 0.2, 0.12))
    ramp = b.v("MULTIPLY", b.mixc(G["Ramp Lerp"], mp["Ramp"], mp["Ramp 2"], "ramp"), G["Ramp Tint"], label="ramp x tint")
    m1 = channel(b, mp["Mask"], mp["Mask Alpha"], G["Mask Channel"])
    m2 = channel(b, mp["Mask 2"], mp["Mask 2 Alpha"], G["Mask 2 Channel"])
    c = b.mixc(m1, ramp, G["Highlight Color"], "highlight")
    c = b.mixc(m2, c, G["Highlight Color 2"], "highlight 2")
    c = b.v("MULTIPLY", b.v("MULTIPLY", c, G["Flame Color"]), G["Day Color"], label="flame colour")
    c = b.v("SCALE", b.v("MULTIPLY", c, fx_tint(b)), scale=fx_bright(b), label="live tint")
    em = b.new("ShaderNodeEmission")
    b.link(c, em.inputs["Color"])
    link(g, effect_death(b, G, em.outputs[0]), "Shader", go)
    finish(g, go, b)


SPETRI = [("Status Petrified Intensity", "FLOAT", 1.0)]


def status_petrified_group():
    g, gi, go, b = start("GI Status Petrified")
    sock(g, "Status Petrified", IN, BO, False)
    sock(g, "Status Petrified Maps", IN, CL)
    for n, t, d in SPETRI:
        sock(g, n, IN, SOCK[t], d)
    sock(g, "Surface", IN, BU)
    sock(g, "Light", IN, BU)
    sock(g, "Shade", IN, BU)
    sock(g, "Specular", IN, C, BLACK)
    le_socks(g)
    sock(g, "Lit Effect", OUT, CL)
    sock(g, "On", OUT, BO)
    G = gi.outputs
    SU = b.unbundle(G["Surface"], [("Albedo", "RGBA"), ("Emission", "RGBA")], "Surface")
    LI = b.unbundle(G["Light"], [("Dim", "FLOAT")], "Light")
    SH = b.unbundle(G["Shade"], SHADE, "Shade")

    def live(name, label):
        return b.m("ADD", b.attr("gi_fx_" + name, "OBJECT").outputs["Fac"], 1.0, label=label)

    def live_rgb(name, label):
        return b.v("ADD", b.attr("gi_fx_" + name, "OBJECT").outputs["Vector"], (1.0, 1.0, 1.0), label=label)

    def luma(v, label):
        return b.v("DOT_PRODUCT", v, (0.298999995, 0.587000012, 0.114), label=label)

    def toward(v, target, f, label):
        return b.v("MULTIPLY_ADD", b.v("SUBTRACT", target, v), b.xyz(f, f, f), v, label=label)
    b.new_frame("Intensity and rock detail (Effect_Petrifaction): PI = Intensity x live Strength, k = 1.111 PI; "
                "d = RockDetail(UV0 x size): R rock shade (x live depth), G cracks", rows=8, color=(0.25, 0.22, 0.15))
    pi = b.sat(b.m("MULTIPLY", G["Status Petrified Intensity"],
                   b.m("ADD", b.attr("gi_fx_status_delta", "OBJECT").outputs["Fac"], 1.0), label="petrify intensity"))
    k = b.m("MULTIPLY", pi, 1.11111116, label="k = 1.111 PI")
    uv = b.v("SCALE", b.new("ShaderNodeUVMap", "UV0", uv_map="UV0").outputs["UV"], scale=live("status_size_delta", "live pattern size"),
             label="UV0 x size")
    rk = b.evaluate(G["Status Petrified Maps"], [("Rock UV", "VECTOR", uv)], list(STATUS_PETRIFIED_MAPS), "rock detail")
    dx, dy, _ = b.sep(rk["Rock"])
    dx = b.m("MAXIMUM", b.m("MULTIPLY_ADD", b.m("SUBTRACT", dx, 1.0), live("status_depth_delta", "live rock detail"), 1.0), 0.0,
             label="rock shade x detail")
    b.new_frame("Stone albedo: B = A + .76 (1 - A); rock = B x d.r half desaturated; A' = lerp(A, rock x live tint, PI)",
                rows=8, color=(0.22, 0.2, 0.15))
    al = SU["Albedo"]
    bb = b.v("MULTIPLY_ADD", b.v("SUBTRACT", (1.0, 1.0, 1.0), al), (0.75999999, 0.75999999, 0.75999999), al, label="lightened albedo")
    rock = b.v("SCALE", bb, scale=dx, label="rock")
    rl = luma(rock, "rock luma")
    rock = toward(rock, b.xyz(rl, rl, rl), 0.5, "rock half grey")
    rock = b.v("MULTIPLY", rock, live_rgb("status_tint_delta", "live stone tint"), label="rock x stone tint")
    ap = toward(al, rock, pi, "stone albedo A'")
    b.new_frame("Shadow multipliers from the toon stage: lit M = Toon / A, shadow S = Shadow Color / A; grey them toward "
                "luma(.75 M) by PI (lit side only where in shadow); spec greyed by PI", rows=10, color=(0.15, 0.2, 0.25))
    safe = b.v("MAXIMUM", al, (0.001, 0.001, 0.001), label="albedo (safe)")
    mlit = b.v("MINIMUM", b.v("DIVIDE", SH["Toon"], safe), (4.0, 4.0, 4.0), label="lit multiplier")
    msh = b.v("MINIMUM", b.v("DIVIDE", SH["Shadow Color"], safe), (4.0, 4.0, 4.0), label="shadow multiplier")

    def grey(m, label):
        l = b.m("MULTIPLY", luma(m, label + " luma"), 0.75)
        return toward(m, b.xyz(l, l, l), pi, label)
    mlit = toward(mlit, grey(mlit, "lit grey"), SH["In Shadow"], "lit stone mult")
    msh = grey(msh, "shadow stone mult")
    spec = b.v("SCALE", G["Specular"], scale=LI["Dim"], label="spec x dim")
    sl = luma(spec, "spec luma")
    spec = toward(spec, b.xyz(sl, sl, sl), pi, "stone spec")
    b.new_frame("Cracks: E' = lerp(emission, (20, 8.64, 0) x live glow colour x edge glow, k), w = lerp(alpha, d.g, k); "
                "colour = lerp(colour, E', w) where k (d.g - f) + f >= 0; then x (1 - PI (.872, .864, .883)); "
                "emission alpha = lerp(alpha, max(.56, d.g), k)", rows=12, color=(0.28, 0.2, 0.12))
    ci, co, cur = le_chain(b, G, "Status Petrified", "Status Petrified")
    ea = cur["Emission Alpha"]
    hot = b.v("SCALE", b.v("MULTIPLY", (20.0, 8.63809109, 0.0), live_rgb("status_glow_color_delta", "live glow colour")),
              scale=live("status_glow_delta", "live crack glow"), label="crack glow")
    ep = toward(SU["Emission"], hot, k, "crack emission E'")
    w = b.m("MULTIPLY_ADD", b.m("SUBTRACT", dy, ea), k, ea, label="crack weight")
    f = b.m("GREATER_THAN", ea, 0.01, label="emission alpha used")
    crack = ge(b, b.m("MULTIPLY_ADD", b.m("SUBTRACT", dy, f), k, f), 0.0, "crack test")
    dark = b.v("SUBTRACT", (1.0, 1.0, 1.0), b.v("SCALE", (0.8724702, 0.863901436, 0.883424222), scale=pi), label="stone darkening")

    def finish_col(c, tag):
        c = b.v("ADD", c, spec, label=tag + " + spec")
        c = b.mixc(crack, c, toward(c, ep, w, tag + " cracks"), tag + " crack test")
        return b.v("MULTIPLY", c, dark, label="stone " + tag)
    lit = finish_col(b.v("MULTIPLY", mlit, ap), "lit")
    shc = finish_col(b.v("MULTIPLY", msh, ap), "shadow")
    eap = b.m("MULTIPLY_ADD", b.m("SUBTRACT", b.m("MAXIMUM", dy, 0.56), ea), k, ea, label="stone emission alpha")
    le_finish(b, g, go, G, "Status Petrified", co, cur,
              {"Color": b.mixc(pi, cur["Color"], lit, "petrified lit"), "Shadow Color": b.mixc(pi, cur["Shadow Color"], shc, "petrified shadow"),
               "Emission Alpha": b.mixf(pi, ea, b.sat(eap), "petrified alpha")})
    finish(g, go, b)


def stage_socks():
    def names(*ls):
        return tuple(n for l in ls for n, t, d in l)
    mt = tuple(n for n, t, d in GLOBAL if n.startswith("MT "))
    lea = tuple(n for n, t, d in GLOBAL if n.startswith("Leather"))
    fac = tuple(n for n, t, d in GLOBAL if n.startswith("Face"))
    core = ("Main Tex", "Main Alpha", "LightMap Color", "LightMap Alpha", "LightMap Smooth", "Normal Map", "Bump Scale", "Ramp",
            "Shadow Ramp", "Specular", "Rim", "Emission", "Use Normal Map", "Alpha Clip", "Self Shadow", "Alpha Blend", "Hair Map",
            "Emission Fix", "Shadow From Lit", "Emission Bloom", "Back Face Outline", "Back Face Color", "Custom Emission",
            "Custom Emission Map", "Custom Emission Mask", "Custom Emission Color", "Custom Emission Strength") + names(BLOOM) + \
        tuple(n for n, t, d in GLOBAL if n not in mt + lea + fac) + tuple("%s %d" % (n, k) for n, t, d in PER_ID for k in range(1, 6))
    return {
        "core": core,
        "metal": ("Metal", "Metal Map", "Spec Ramp") + mt,
        "extras": EXTRAS_FEAT + names(EXTRAS) + ("Material Mask IDs", "Lerp Tex Ramp", "Detail Color Mask", "Lerp Maps",
                                                 "Detail Mask Map", "Material Mask", "Material Mask Alpha") + names(LERP, MASKSET),
        "leather": ("Leather", "Use Leather Laser Ramp", "Leather Reflect", "Leather Laser Ramp") + lea,
        "face": ("Face", "New SDF", "Face Flip", "Face SDF") + fac,
        "expression": ("Expression", "Expression Atlas") + names(EXPR),
        "eye": ("Eye Uber",) + EYE_TEX + names(EYE),
        "depth eye": ("Depth Eye", "Depth Eye Maps") + names(DEYE),
        "eye mask": ("Use Eye Mask", "Eye Mask"),
        "see through": ("See Through", "See Through Mask", "Stencil Source") + names(SEE),
        "veil": names(VEIL),
        "veil eyes": (),
        "hair shadow": ("Hair Shadow", "Hair Shadow Screen Space", "Hair Shadow Caster", "Hair Shadow Width", "See Through Mask",
                        "Stencil Source",
                        "Hair Cover Map") + names(HSH),
        "outline shell": ("Outline Shell",) + tuple("Shell " + n for n, t, d in OUTLINE),
        "weapon": WEAPON_FEAT + ("Weapon Maps", "Weapon Mask") + names(WEAPON),
        "music": ("Weapon Music", "Main Box", "Music Maps", "Music Mask") + names(MUSIC),
        "weapon fire": ("Weapon Fire", "Fire Maps") + names(FIRE),
        "weapon star": ("Weapon Star", "Star Maps") + names(STAR),
        "weapon mosaic": ("Weapon Mosaic", "Mosaic Maps") + names(MOSAIC),
        "weapon parallax": ("Weapon Parallax", "Main Box", "Parallax Maps") + names(PARALLAX),
        "weapon lamp": ("Weapon Lamp", "Lamp Maps") + LAMP_FEAT + names(LAMP),
        "slime": SLIME_FEAT + ("Slime Noise", "Slime Maps") + names(SLIME),
        "palette": ("Palette Emission", "Palette Noise", "Palette Maps") + names(PALETTE),
        "necalevia": ("Necalevia Pattern", "Necalevia Noise", "Necalevia Maps", "Eye Tex", "Eye Tex Alpha") + names(NECA),
        "devourer": DEVOURER_FEAT + ("Hit Rim", "Devourer Maps") + names(DEVOURER, HIT_RIM),
        "eldritch": ELDRITCH_FEAT + ("Hit Rim", "Eldritch Maps", "Glow Mask", "Glow Mask Alpha", "Mouth Mask") + names(ELDRITCH, HIT_RIM),
        "clip bump": ("Clip Bump",),
        "texture line": ("Texture Line",) + names(TEXLINE),
        "death": ("Death Dissolve", "Death Noise") + names(DEATH),
        "abyss": ("Abyss", "Abyss Maps", "Abyss Area Mask", "Abyss Area Mask Alpha") + names(ABYSS),
        "cloak": ("Cloak Flow", "Cloak Flow Maps") + names(CLOAK),
        "crystal": CRYSTAL_FEAT + ("Crystal Maps", "Parallax Map") + names(CRYSTAL) + CRYSTAL_SHARED,
        "nbr": ("Nbr Specular", "Nbr Maps") + names(NBR),
        "skirk": ("Skirk Star", "Skirk Star Maps") + names(SKIRK),
        "star cloth": ("Star Cloth", "Star Cloth Maps") + names(STARCLOTH),
        "stockings": ("Stockings", "Stockings Maps") + names(STOCKINGS),
        "shining": ("Shining", "Shining Maps") + names(SHINING),
        "uber crystal": ("Uber Crystal", "Uber Crystal Maps") + names(UBERCRYSTAL),
        "sdf crack": ("SDF Crack", "SDF Crack Maps") + names(SDFCRACK),
        "fresnel noise": ("Fresnel Noise", "Fresnel Noise Maps") + names(FNOISE),
        "v2 layer": ("V2 Maps",) + names(V2),
        "yuv eye": ("YUV Eye Maps",) + names(YUVEYE),
        "skin tone": names(SKINTONE),
        "dissolve lerp": ("Dissolve Lerp Maps",) + names(DLERP),
        "cutoff mask": ("Cutoff Mask Maps",) + names(CUTMASK),
        "track": ("Track Maps",) + names(TRACK),
        "devourer simple": ("Devourer Simple Maps", "Hit Rim") + names(DSIMPLE, HIT_RIM),
        "water animal": ("Water Animal Maps",) + names(WANIMAL),
        "magnetic": ("Magnetic Maps", "Magnetic Warp") + names(MAGNETIC),
        "tint blend": names(TINT_BLEND),
        "data stripe": DSTRIPE_FEAT + ("Data Stripe Maps",) + names(DSTRIPE),
        "iridescence": ("Stripe Iridescence", "Iri Masks", "Iri FX Maps") + names(IRI),
        "parallax v2": ("Parallax V2", "Parallax V2 Maps") + names(PARV2),
        "metatron decal": ("Metatron Decal", "Decal Maps") + names(DECAL),
        "face decal": ("Face Decal", "Face Decal Maps") + names(FDECAL),
        "shell fur": ("Shell Fur", "Shell Fur Maps") + names(SHELLF),
        "star twinkle": ("Star Twinkle", "Twinkle Maps") + names(TWINKLE),
        "sparkle": ("Sparkle",) + names(SPARKLE),
        "light flow": ("Light Flow",) + tuple(n for n, t, d in LFLOW_TEX) + names(LFLOW),
        "mask ramp": ("Metatron Mask Ramp", "Mask Ramp Maps") + names(MASKRAMP),
        "sdf spec": ("SDF Spec", "Face SDF") + names(SDFSPEC),
        "mermaid": ("Mermaid", "Mermaid Maps", "Gel Maps") + names(MERMAID),
        "char dissolve": ("Dissolve Noise Maps", "Dissolve Maps", "Dissolve Ramp Maps") + names(CDIS),
        "nightsoul": ("Nightsoul", "Nightsoul Noise Maps", "Nightsoul Ramp Maps", "Nightsoul Mask Maps") + names(NSUI),
        "noise flow": ("Noise Flow", "Noise Flow Maps") + names(NFLOW),
        "status frozen": ("Status Frozen", "Status Frozen Maps") + names(SFROZEN),
        "fake point": ("Fake Point", "Fake Point Maps") + names(SFAKE),
        "uber hand": ("Hand Effect", "Hand Effect Maps") + names(UHAND),
        "character style": ("Shadow Style", "Dissolve Style", "Character Style Maps") + names(SCSTYLE),
        "status petrified": ("Status Petrified", "Status Petrified Maps") + names(SPETRI),
        "status dissolve": ("Status Dissolve", "Status Dissolve Maps") + names(SDISS),
        "effect": EFFECT_FEAT + ("Parallax Map",) + names(EFFECT),
        "emission ramp": ("Emission Ramp", "Emission Ramp Maps") + names(ERAMP),
        "mag force": ("Mag Force", "Mag Force Maps") + names(MAGF),
        "frozen": ("Frozen", "Frozen Maps") + names(FROZEN),
        "starflow": ("Starflow", "Starflow Maps") + names(STARFLOW),
        "color blend uv2": ("Color Blend UV2", "Color Blend UV2 Maps") + names(CBUV2),
        "lava": ("Lava Lit", "Lava Maps") + LAVA_FEAT + tuple("Lava Liquid " + n for n, t, d in LAVA),
        "granite": ("Granite", "Granite Maps") + names(GRANITE),
    }


N_KEEP = 6
N_EMIT = 6


def game_values_group():
    g, gi, go, b = start("GI Game Values")
    for n, t, d in GLOBAL:
        sock(g, n, IN, SOCK[t], d)
    for k in range(1, 6):
        for n, t, d in PER_ID:
            sock(g, "%s %d" % (n, k), IN, SOCK[t], d)
    sock(g, "Params", OUT, BU)
    G = gi.outputs
    b.new_frame("All game values -> one Params bundle: every stage reads it through one link", rows=1,
                color=(0.25, 0.2, 0.15), colw=300)
    link(g, b.bundle([(n, t, G[n]) for n, t in PARAMS], "Params"), "Params", go)
    finish(g, go, b)


def normal_decode_group():
    g, gi, go, b = start("GI Normal Decode")
    for n, typ, d in (("Normal Map", C, (0.5, 0.5, 1.0)), ("Bump Scale", F, 1.0), ("LightMap Alpha", F, 0.0),
                      ("Hair Map Anti Alias", F, 0.0), ("Select Mat ID", F, 0.0)):
        sock(g, n, IN, typ, d)
    for k in range(2, 6):
        sock(g, "Use Material %d" % k, IN, F, 1.0)
    for n in ("Use Normal Map", "Hair Map", "Clip Bump"):
        sock(g, n, IN, BO, False)
    sock(g, "Track Normal", IN, V)
    sock(g, "Track Mask", IN, F, 0.0)
    for n in ("Normal",):
        sock(g, n, OUT, V)
    for n in ("Hair AO", "Hair Select", "Normal B"):
        sock(g, n, OUT, F)
    G = gi.outputs
    b.new_frame("Normal map, game decode: xy = (RG*2-1)*BumpScale, z = sqrt(1 - min(1, R^2 + G^2)) of raw RG (blue unused); "
                "z > .99 keeps the mesh normal; Clip Bump: (rg*2-1, 1 - scale)", rows=8, color=(0.2, 0.2, 0.2))
    nr, ng, nb = b.sep(G["Normal Map"])
    nx = b.m("MULTIPLY", b.m("MULTIPLY_ADD", nr, 2.0, -1.0), G["Bump Scale"])
    ny = b.m("MULTIPLY", b.m("MULTIPLY_ADD", ng, 2.0, -1.0), G["Bump Scale"])
    nz = b.m("SQRT", b.m("SUBTRACT", 1.0, b.m("MINIMUM", b.m("ADD", b.m("MULTIPLY", nr, nr), b.m("MULTIPLY", ng, ng)), 1.0)))
    tn = b.v("NORMALIZE", b.xyz(nx, ny, b.m("MAXIMUM", nz, 1e-4)))
    cn = b.v("NORMALIZE", b.xyz(b.m("MULTIPLY_ADD", nr, 2.0, -1.0), b.m("MULTIPLY_ADD", ng, 2.0, -1.0),
                                b.m("MAXIMUM", b.m("SUBTRACT", 1.0, G["Bump Scale"]), 0.001)), label="Clip: rg, 1 - scale")
    tn = b.switch("VECTOR", G["Clip Bump"], tn, cn, "Clip Bump")
    nz = b.switch("FLOAT", G["Clip Bump"], nz, b.sepxyz(cn)[2], "Clip Bump z")
    nm = b.new("ShaderNodeNormalMap", "Normal Map", space="TANGENT")
    b.put(nm.inputs["Strength"], 1.0)
    b.put(nm.inputs["Color"], b.v("MULTIPLY_ADD", tn, (0.5, 0.5, 0.5), (0.5, 0.5, 0.5)))
    geo = b.new("ShaderNodeNewGeometry")
    mapped = b.mixv(b.m("GREATER_THAN", nz, 0.99), nm.outputs["Normal"], geo.outputs["Normal"], "z > .99: mesh normal")
    b.new_frame("HAIR_MAP: on pixels with ID = Select Mat ID (or any ID when 0) the map is not a normal map: mesh normal, "
                "AO = R (R < .25 -> 0 with anti-alias)", rows=8, color=(0.2, 0.2, 0.2))
    hid = material_id(b, G["LightMap Alpha"], G)
    selm = b.m("MAXIMUM", b.m("COMPARE", G["Select Mat ID"], 0.0, 0.01), b.m("COMPARE", hid, G["Select Mat ID"], 0.01))
    hsel = b.switch("FLOAT", G["Hair Map"], 0.0, selm, "Hair Map")
    hao = b.m("MULTIPLY", nr, b.mixf(b.m("GREATER_THAN", G["Hair Map Anti Alias"], 0.0), 1.0, b.m("GREATER_THAN", nr, 0.2499)),
              label="hair AO")
    mapped = b.mixv(hsel, mapped, geo.outputs["Normal"], "hair map: mesh normal")
    nout = b.switch("VECTOR", G["Use Normal Map"], geo.outputs["Normal"], mapped, "Use Normal Map")
    link(g, b.mixv(G["Track Mask"], nout, G["Track Normal"], "track normal"), "Normal", go)
    link(g, hao, "Hair AO", go)
    link(g, b.switch("FLOAT", G["Use Normal Map"], 0.0, hsel, "needs the map"), "Hair Select", go)
    link(g, nb, "Normal B", go)
    finish(g, go, b)


def output_group():
    g, gi, go, b = start("GI Output")
    sock(g, "Diffuse Light", IN, C, BLACK)
    for n, typ, d in (("Main Alpha", F, 1.0), ("Main Tex Alpha Cutoff", F, 0.5), ("Main Tex Transparent Alpha", F, 1.0),
                      ("Eye Mask", C, BLACK), ("Custom Emission Map", C, WHITE), ("Custom Emission Mask", F, 1.0),
                      ("Custom Emission Color", C, WHITE), ("Custom Emission Strength", F, 1.0)):
        sock(g, n, IN, typ, d)
    for n in ("Alpha Clip", "Alpha Blend", "Use Eye Mask", "Custom Emission"):
        sock(g, n, IN, BO, False)
    for k in range(1, N_KEEP + 1):
        sock(g, "Keep %d" % k, IN, F, 1.0)
    for k in range(1, N_EMIT + 1):
        sock(g, "Emission %d" % k, IN, C, BLACK)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("Light Accumulation (sum over lights)", rows=4, color=(0.2, 0.22, 0.12))
    acc = b.new("ShaderNodeLightAccumulation")
    b.link(G["Diffuse Light"], acc.inputs["Diffuse Light"])
    b.put(acc.inputs["Diffuse Color"], WHITE)
    b.put(acc.inputs["Glossy Color"], WHITE)
    b.new_frame("Cut-outs: alpha clip (alpha use 1, keeps alpha = cutoff), eye mask opening (face pass), alpha blend "
                "(Character_Uber_Transparent), times every stage's keep", rows=8, color=(0.22, 0.15, 0.2))
    keep = b.switch("FLOAT", G["Alpha Clip"], 1.0, b.m("SUBTRACT", 1.0, b.m("LESS_THAN", G["Main Alpha"], G["Main Tex Alpha Cutoff"])),
                    "Alpha Clip")
    em_r = b.sep(G["Eye Mask"], "Eye mask R")[0]
    keep = b.m("MULTIPLY", keep, b.switch("FLOAT", G["Use Eye Mask"], 1.0, b.m("LESS_THAN", em_r, 0.5), "Use Eye Mask"))
    keep = b.m("MULTIPLY", keep, b.switch("FLOAT", G["Alpha Blend"], 1.0, b.m("MULTIPLY", G["Main Alpha"],
                                                                                G["Main Tex Transparent Alpha"]), "Alpha Blend"))
    for k in range(1, N_KEEP + 1):
        keep = b.m("MULTIPLY", keep, G["Keep %d" % k], label="keep %d" % k)
    b.new_frame("Emission after the lights: your custom emission + stage emissions (weapon glow, fire, slime, palette)",
                rows=6, color=(0.25, 0.15, 0.2))
    cem = b.v("SCALE", b.v("MULTIPLY", G["Custom Emission Map"], G["Custom Emission Color"]),
              scale=b.m("MULTIPLY", G["Custom Emission Strength"], G["Custom Emission Mask"]), label="custom emission")
    cem = b.switch("RGBA", G["Custom Emission"], BLACK, cem, "Custom Emission")
    for k in range(1, N_EMIT + 1):
        cem = b.v("ADD", cem, G["Emission %d" % k], label="+ emission %d" % k)
    cen = b.new("ShaderNodeEmission")
    b.link(cem, cen.inputs["Color"])
    add = b.new("ShaderNodeAddShader")
    b.link(acc.outputs[0], add.inputs[0])
    b.link(cen.outputs[0], add.inputs[1])
    mix = b.new("ShaderNodeMixShader")
    b.put(mix.inputs[0], keep)
    b.link(b.new("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[1])
    b.link(add.outputs[0], mix.inputs[2])
    link(g, mix.outputs[0], "Shader", go)
    finish(g, go, b)


def rim_aov_group():
    g, gi, go, b = start("GI Rim AOV")
    sock(g, "Rim", IN, BO, True)
    G = gi.outputs
    b.new_frame("Rim (screen-space, as ZZZ): AOV gi_rim = view normal xy x 1 cm in screen units, z = 1 on this surface; "
                "gi_rim_k = hard rim weight; gi_rim_z = 1 / view depth (anti-aliased)", rows=8, color=(0.15, 0.2, 0.25))
    rsv = b.group("GI Rim Screen Vector")
    rvx, rvy, _ = b.sepxyz(rsv.outputs["Vector"])
    rv = b.new("ShaderNodeOutputAOV", "AOV gi_rim")
    rv.aov_name = "gi_rim"
    b.put(rv.inputs["Color"], b.xyz(rvx, rvy, 1.0))
    rk = b.new("ShaderNodeOutputAOV", "AOV gi_rim_k")
    rk.aov_name = "gi_rim_k"
    b.put(rk.inputs["Value"], b.m("MULTIPLY", rsv.outputs["Weight"], b.switch("FLOAT", G["Rim"], 0.0, 1.0, "Rim")))
    rz = b.new("ShaderNodeOutputAOV", "AOV gi_rim_z")
    rz.aov_name = "gi_rim_z"
    b.put(rz.inputs["Value"], b.m("DIVIDE", 1.0, b.new("ShaderNodeCameraData", "Camera").outputs["View Z Depth"],
                                  label="anti-aliased depth"))
    finish(g, go, b)


def stencil_aov_group():
    g, gi, go, b = start("GI Stencil AOV")
    sock(g, "Stencil Source", IN, F, 0.0)
    sock(g, "Eye Mask", IN, C, BLACK)
    sock(g, "Stencil", OUT, F)
    G = gi.outputs
    b.new_frame("See-through stencil (game stencil 165) as the AOV gi_see_through: Stencil Source 1 = whole mesh (pupil, "
                "brow), 2 = where _EyeMask R >= .5 (Face_Eye), 3 = head only; AOV gi_head = any source", rows=6,
                color=(0.15, 0.2, 0.25))
    src = G["Stencil Source"]
    em_r = b.sep(G["Eye Mask"], "Eye mask R")[0]
    head = b.m("GREATER_THAN", src, 0.5, label="head")
    sval = b.m("MULTIPLY", b.m("MULTIPLY", head, b.m("LESS_THAN", src, 2.5)),
               b.mixf(b.m("GREATER_THAN", src, 1.5), 1.0, b.m("GREATER_THAN", em_r, 0.4999)), label="stencil 165")
    aov = b.new("ShaderNodeOutputAOV", "AOV gi_see_through")
    aov.aov_name = "gi_see_through"
    b.put(aov.inputs["Value"], sval)
    b.link(sval, go.inputs["Stencil"])
    hv = b.new("ShaderNodeOutputAOV", "AOV gi_head")
    hv.aov_name = "gi_head"
    b.put(hv.inputs["Value"], head)
    finish(g, go, b)


def hair_shadow_aov_group():
    g, gi, go, b = start("GI Hair Shadow AOV")
    for n in ("Surface", "ID Params", "Params"):
        sock(g, n, IN, BU)
    sock(g, "Face SDF", IN, CL)
    for n in ("UV", "Head Forward", "Head Right"):
        sock(g, n, IN, V)
    for n in ("New SDF", "Face", "Hair Shadow", "Hair Shadow Screen Space", "Hair Shadow Caster"):
        sock(g, n, IN, BO, False)
    sock(g, "Face Flip", IN, F, 0.0)
    sock(g, "Hair Shadow Width", IN, F, 0.25)
    G = gi.outputs
    b.new_frame("Hair shadow on face (screen-space, as ZZZ): AOV gi_hs_vec = offset to the hair in screen units, gi_hs_face = "
                "lit face pixels that receive, gi_hs_occ = opaque hair that casts, gi_hs_tint = shadow / lit colour",
                rows=10, color=(0.25, 0.2, 0.12))
    hsv = b.group("GI Hair Shadow Vector", Width=G["Hair Shadow Width"])
    aovv = b.new("ShaderNodeOutputAOV", "AOV gi_hs_vec")
    aovv.aov_name = "gi_hs_vec"
    b.put(aovv.inputs["Color"], hsv.outputs["Vector"])
    hon = b.m("MULTIPLY", b.switch("FLOAT", G["Hair Shadow"], 0.0, 1.0, "hair shadow on"),
              b.switch("FLOAT", G["Hair Shadow Screen Space"], 0.0, 1.0, "screen space"))
    sund = b.v("NORMALIZE", b.group("GI Sun Dir", "Light direction").outputs["Dir"])
    li_sun = b.bundle([("Dir", "VECTOR", sund), ("Tint", "RGBA", WHITE), ("Dim", "FLOAT", 1.0), ("Tone", "FLOAT", 1.0),
                       ("Brightness", "FLOAT", 1.0), ("Shadow", "FLOAT", 1.0), ("Shadow Weight", "FLOAT", 1.0),
                       ("Env Intensity", "FLOAT", 0.0)], "Sun only")
    fcs = b.group("GI Face", "Face bands (sun only)", Surface=G["Surface"], ID__Params=G["ID Params"], Params=G["Params"],
                  Light=li_sun, Face__SDF=G["Face SDF"], UV=G["UV"], Head__Forward=G["Head Forward"],
                  Head__Right=G["Head Right"], New__SDF=G["New SDF"], Flip=G["Face Flip"])
    fsh = b.unbundle(fcs.outputs["Shade"], [("In Shadow", "FLOAT"), ("Shadow Color", "RGBA")], "face shade (sun)")
    sua = b.unbundle(G["Surface"], [("Albedo", "RGBA"), ("Face Region", "FLOAT")], "albedo, face region")
    ratio = b.v("MINIMUM", b.v("DIVIDE", fsh["Shadow Color"], b.v("MAXIMUM", sua["Albedo"], (0.001, 0.001, 0.001))),
                (1.0, 1.0, 1.0), label="shadow / lit colour")
    aovt = b.new("ShaderNodeOutputAOV", "AOV gi_hs_tint")
    aovt.aov_name = "gi_hs_tint"
    b.put(aovt.inputs["Color"], ratio)
    flit = b.mixf(sua["Face Region"], 1.0, b.m("SUBTRACT", 1.0, fsh["In Shadow"]), "only lit skin darkens")
    flit = b.switch("FLOAT", G["Face"], 1.0, flit, "face materials")
    aovf = b.new("ShaderNodeOutputAOV", "AOV gi_hs_face")
    aovf.aov_name = "gi_hs_face"
    b.put(aovf.inputs["Value"], b.m("MULTIPLY", hon, flit))
    aovo = b.new("ShaderNodeOutputAOV", "AOV gi_hs_occ")
    aovo.aov_name = "gi_hs_occ"
    eyepart = b.attr("gi_hs_nocast", "GEOMETRY", "eye parts never cast").outputs["Fac"]
    b.put(aovo.inputs["Value"], b.m("MULTIPLY", b.switch("FLOAT", G["Hair Shadow Caster"], 0.0, 1.0, "hair casts"),
                                    b.m("SUBTRACT", 1.0, eyepart)))
    finish(g, go, b)


def loose_barrier(g, b):
    gis = [n for n in g.nodes if n.bl_idname == "NodeGroupInput"]
    loose = {l.from_socket.name for l in g.links if l.from_node in gis and l.to_node.bl_idname != "ShaderNodeGroup"}
    names = {s.name for n in gis for s in n.outputs}
    return value_barrier(g, b, skip=tuple(names - loose))


def character_group(name, stages):
    st = set(stages)
    on = st.__contains__
    ss = stage_socks()
    need = set(ss["core"])
    for s in stages:
        need |= set(ss[s])
    g, gi, go, b = start(name)
    made, DEF, panels = set(), {}, {}

    def put(title, n, typ, d=None, lo=None, hi=None, closed=True):
        DEF.setdefault(n, d)
        if n not in need or n in made:
            return
        if title not in panels:
            panels[title] = g.interface.new_panel(title, default_closed=closed)
        made.add(n)
        sock(g, n, IN, typ, d, panels[title], lo, hi)

    tx = "Textures"
    for n, typ, d in (("Main Tex", C, (0.8, 0.8, 0.8)), ("Main Alpha", F, 1.0), ("LightMap Color", C, (0.0, 0.5, 0.0)),
                      ("LightMap Alpha", F, 0.0), ("LightMap Smooth", C, (0.0, 0.5, 0.0)), ("Normal Map", C, (0.5, 0.5, 1.0)),
                      ("Bump Scale", F, 1.0), ("Eye Mask", C, (0.0, 0.0, 0.0))):
        put(tx, n, typ, d, closed=False)
    for n in ("Ramp", "Metal Map", "Spec Ramp", "Leather Reflect", "Leather Laser Ramp", "Face SDF", "Expression Atlas",
              "See Through Mask", "Hair Cover Map", "Weapon Maps", "Main Box", "Music Maps", "Fire Maps", "Star Maps", "Mosaic Maps",
              "Parallax Maps", "Lamp Maps", "Slime Noise", "Slime Maps", "Palette Noise",
              "Palette Maps", "Necalevia Noise", "Necalevia Maps", "Devourer Maps", "Eldritch Maps", "Lerp Maps", "Abyss Maps",
              "Parallax Map", "Nbr Maps", "Starflow Maps", "Color Blend UV2 Maps", "Lava Maps", "Crystal Maps", "Frozen Maps",
              "Emission Ramp Maps", "Mag Force Maps", "Granite Maps", "Skirk Star Maps", "Cloak Flow Maps",
              "Star Cloth Maps", "Stockings Maps", "Shining Maps", "Uber Crystal Maps", "SDF Crack Maps", "Fresnel Noise Maps", "V2 Maps", "YUV Eye Maps", "Depth Eye Maps", "Dissolve Lerp Maps", "Cutoff Mask Maps", "Track Maps", "Devourer Simple Maps", "Water Animal Maps", "Magnetic Maps", "Magnetic Warp", "Data Stripe Maps", "Iri Masks",
              "Iri FX Maps", "Parallax V2 Maps", "Decal Maps", "Face Decal Maps", "Shell Fur Maps", "Twinkle Maps", "Mask Ramp Maps", "Mermaid Maps",
              "Gel Maps", "Dissolve Noise Maps", "Dissolve Maps", "Dissolve Ramp Maps", "Nightsoul Noise Maps",
              "Nightsoul Ramp Maps", "Nightsoul Mask Maps", "Noise Flow Maps", "Status Frozen Maps", "Status Petrified Maps", "Status Dissolve Maps", "Fake Point Maps", "Hand Effect Maps", "Character Style Maps") + EYE_TEX:
        put(tx, n, CL, closed=False)
    for n, typ, d in (("Weapon Mask", C, (0.0, 0.0, 0.0)), ("Music Mask", C, (0.0, 0.0, 0.0)), ("Eye Tex", C, WHITE),
                      ("Eye Tex Alpha", F, 0.0), ("Glow Mask", C, BLACK), ("Glow Mask Alpha", F, 1.0), ("Mouth Mask", C, BLACK),
                      ("Material Mask", C, BLACK), ("Material Mask Alpha", F, 0.0), ("Detail Mask Map", C, BLACK),
                      ("Death Noise", C, WHITE), ("Abyss Area Mask", C, WHITE), ("Abyss Area Mask Alpha", F, 1.0)) + LFLOW_TEX:
        put(tx, n, typ, d, closed=False)
    for n, d in (("Shadow Ramp", True), ("Metal", False), ("Leather", False), ("Use Leather Laser Ramp", False),
                 ("Specular", True), ("Rim", True), ("Face", False), ("New SDF", False),
                 ("Emission", True), ("Use Normal Map", False), ("Expression", False), ("Alpha Clip", False),
                 ("Hair Map", False), ("Use Eye Mask", False), ("See Through", False), ("Hair Shadow", False),
                 ("Hair Shadow Screen Space", True), ("Hair Shadow Caster", False), ("Self Shadow", True),
                 ("Alpha Blend", False), ("Eye Uber", False)) + tuple((n, False) for n in WEAPON_FEAT + ("Weapon Music", "Weapon Fire", "Weapon Star", "Weapon Mosaic", "Weapon Parallax",
                                                                                   "Weapon Lamp") + LAMP_FEAT + SLIME_FEAT
                                                                       + EXTRAS_FEAT + ("Palette Emission",)
                                                                       + ("Necalevia Pattern",) + DEVOURER_FEAT + ELDRITCH_FEAT + ("Hit Rim",)
                                                                       + ("Material Mask IDs", "Lerp Tex Ramp", "Detail Color Mask", "Clip Bump", "Texture Line",
                                                                          "Death Dissolve", "Abyss") + EFFECT_FEAT
                                                                       + ("Nbr Specular", "Starflow", "Color Blend UV2", "Lava Lit")
                                                                       + LAVA_FEAT + NEW_FEAT + NEW2_FEAT + ("Star Cloth", "Stockings", "Shining", "Uber Crystal", "SDF Crack", "Fresnel Noise", "Base V2", "YUV Eye", "Depth Eye", "Skin Tone", "Dissolve Lerp", "Cutoff Mask", "Track", "Devourer Simple", "Water Animal", "Magnetic", "Tint Blend")
                                                                       + DSTRIPE_FEAT + ("Stripe Iridescence", "Parallax V2", "Metatron Decal", "Face Decal", "Shell Fur",
                                                                                         "Star Twinkle", "Sparkle", "Light Flow",
                                                                                         "Metatron Mask Ramp", "SDF Spec", "Mermaid",
                                                                                         "Char Dissolve", "Char Dissolve 2", "Nightsoul",
                                                                                         "Noise Flow", "Status Frozen", "Status Petrified", "Status Dissolve",
                                                                                         "Fake Point", "Hand Effect", "Shadow Style",
                                                                                         "Dissolve Style")):
        put("Features", n, BO, d, closed=False)
    put("Features", "Hair Shadow Width", F, 0.25, 0.0, 3.0, closed=False)
    put("Features", "Face Flip", F, 0.0, closed=False)
    pce = "Custom emission (yours, added on top of the game's)"
    put(pce, "Custom Emission", BO, False)
    put(pce, "Custom Emission Map", C, (1.0, 1.0, 1.0))
    put(pce, "Custom Emission Mask", F, 1.0, 0.0, 1.0)
    put(pce, "Custom Emission Color", C, (1.0, 1.0, 1.0))
    put(pce, "Custom Emission Strength", F, 1.0, 0.0, 100.0)
    for n, t, d in SEE:
        put("Hair See Through (eyes)", n, SOCK[t], d)
    put("Hair See Through (eyes)", "Stencil Source", F, 0.0, 0.0, 3.0)
    for n, t, d in VEIL:
        put("Veil", n, SOCK[t], d)
    for n, t, d in HSH:
        put("Hair Shadow (eyes)", n, SOCK[t], d)
    for n, t, d in WEAPON + MUSIC:
        put("Weapon (Weapon_Effects_Uber glow)", n, SOCK[t], d)
    for title, items in (("Weapon fire (Fire_Weapon)", FIRE), ("Weapon star (WeaponsDissolve_Star)", STAR),
                         ("Weapon mosaic (WeaponsDissolve_MosaicEffect)", MOSAIC),
                         ("Weapon parallax (WeaponsDissolve_Parallax)", PARALLAX), ("Weapon lamp (WeaponsDissolve_Flins_Lamp)", LAMP)):
        for n, t, d in items:
            put(title, n, SOCK[t], d)
    for n, t, d in EXTRAS:
        put("Main texture tint, emission pulse", n, SOCK[t], d)
    for n, t, d in PALETTE:
        put("Palette emission (Monster_Regisvine_Fire)", n, SOCK[t], d)
    for n, t, d in SLIME:
        put("Slime (Slime_Fire / Electric / Ice, Monster_*_Silme)", n, SOCK[t], d)
    shared = [x for x in SLIME + EFFECT if x[0] in CRYSTAL_SHARED]
    for title, items in (("Necalevia pattern (Monster_Necalevia)", NECA), ("Devourer stars (Monster_Devourer)", DEVOURER),
                         ("Eldritch glow (Monster_Eldritch_Tentacle)", ELDRITCH), ("Hit rim (monster fresnel colour)", HIT_RIM),
                         ("Lerp texture ramps (Monster_MachinaIustitia_LerpTex)", LERP), ("Texture line (Clip)", TEXLINE),
                         ("Death dissolve (AvatarDeath)", DEATH), ("Abyss (Monster_Abyss, Monster_TheAbyssXiuhcoatl)", ABYSS),
                         ("Effect stages (Character_Uber_FresnelParallax, Watcher)", EFFECT),
                         ("Nbr specular (Character_Uber_FresnelParallax)", NBR), ("Starflow (Watcher)", STARFLOW),
                         ("Colour blend UV2 (ColorBlend_UV2)", CBUV2),
                         ("Lava (old Monster_Lava_Liquid)", [("Lava Liquid " + n, t_, d_) for n, t_, d_ in LAVA]),
                         ("Crystal (Character_SRP_Crystal)", CRYSTAL + shared), ("Frozen ice (Character_SRP_Frozen)", FROZEN),
                         ("Emission ramp (Uber NbrBase, MagForce)", ERAMP), ("Mag force (MagForce, MagForce_Blend)", MAGF),
                         ("Granite (Monster Granite family)", GRANITE), ("Emission bloom", BLOOM),
                         ("Material mask order, Skirk star, back face (Character_SRP_MosterSlime)",
                          MASKSET + SKIRK + [("Back Face Color", "RGBA", K3)]),
                         ("Cloak flow (Monster_Asmoday_Cloak)", CLOAK), ("Star cloth (Character_Uber_SkirkStar)", STARCLOTH),
                         ("Stockings (Character_Uber_StockingShining)", STOCKINGS), ("Shining glitter (Character Shining V2)", SHINING),
                         ("Crystal gems (Character_Uber_Crystal)", UBERCRYSTAL),
                         ("SDF crack (Character WildHunt SDF Crack)", SDFCRACK),
        ("Fresnel noise (Character Uber FresnelNoise)", FNOISE),
        ("V2 layer (LightFlow / Ronova / DetailNoise)", V2),
        ("YUV eye blend (ZiBaiEye)", YUVEYE),
        ("Depth eye (Character_Eye_Columbina)", DEYE),
        ("Miliastra skin tone (Character_Ugc_Skin / _Face)", SKINTONE),
        ("Dissolve lerp (TwoTexDissolveLerp)", DLERP),
        ("Cutoff mask (CutoffMask)", CUTMASK),
        ("Track (Character_Uber_Track)", TRACK),
        ("Devourer simple (Monster_Devourer_Simple)", DSIMPLE),
        ("Water animal (Monster_WaterAnimal1)", WANIMAL),
        ("Magnetic (Character_Uber_Magnetic)", MAGNETIC),
        ("Effect blend on the ID tint", TINT_BLEND),
                         ("Data stripe (Character_Uber_Data_Stripe)", DSTRIPE),
                         ("Stripe iridescence (Character_Uber_Data_Stripe_Holo)", IRI),
                         ("Parallax V2 universe (Character_Uber_MetatronDress)", PARV2),
                         ("Metatron decal (Character_Uber_MetatronDress, MetatronHair)", DECAL),
                         ("Face decal (Character_Uber_FaceDecal)", FDECAL),
                         ("Shell fur (Character_Uber_ShellFur)", SHELLF),
                         ("Star twinkle (Character_Uber_MetatronHair)", TWINKLE),
                         ("Sparkle (Character Shining, MetatronDress)", SPARKLE),
                         ("Light flow (Character_Uber_LightFlow)", LFLOW),
                         ("Mask ramp and bone strip (Character_Uber_MetatronDress)", MASKRAMP),
                         ("SDF face specular (Character_Base_Uber, ENABLE_FACE_SDF_ON)", SDFSPEC),
                         ("Mermaid tail and gel bubbles (Character_Uber_Mermaid)", MERMAID),
                         ("Character dissolve (Character_Uber_Fire, direction dissolve)",
                          [x for x in CDIS if x[0] not in ("Char Dissolve", "Char Dissolve 2")]),
                         ("Nightsoul (Character_NyxState_Uber, Natlan)", NSUI),
                         ("Noise flow (Character_Uber_NPC_NyxState)", NFLOW),
                         ("Frozen status (Effect_Forzen)", SFROZEN),
                         ("Petrified status (Effect_Petrifaction)", SPETRI),
                         ("Weapon dissolve status (WeaponsDissolve)", SDISS),
                         ("Fake point light (ENABLE_FAKEPOINT_ON)", SFAKE),
                         ("Hand effect (ENABLE_HAND_EFFECT_ON)", UHAND),
                         ("Character style (Character_Uber_ShadowStyle, DissolveStyle)", SCSTYLE)):
        for n, t, d in items:
            put(title, n, SOCK[t], d)
    for n, t, d in EYE:
        put("Eye Uber (Character_Eye_Uber pupils)", n, SOCK[t], d)
    for n, t, d in GLOBAL:
        pn = "Metal" if n.startswith("MT ") else "Leather" if n.startswith("Leather") else \
            "Face" if n.startswith("Face") else \
            "Emission / Alpha" if n.startswith("Emission") or n.startswith("Main Tex") else "Shadow"
        put(pn, n, SOCK[t], d)
    for n, t, d in EXPR:
        put("Expression (flipbook)", n, SOCK[t], d)
    for k in range(1, 6):
        for n, t, d in PER_ID:
            put("Material ID %d" % k, "%s %d" % (n, k), SOCK[t], d)
    pol = "Outline shell on this material (see-through hair)"
    put(pol, "Outline Shell", BO, False)
    for n, t, d in OUTLINE:
        put(pol, "Shell " + n, SOCK[t], d)
    lost = sorted(need - made)
    if lost:
        raise RuntimeError("%s: sockets without a spec: %s" % (name, lost[:12]))
    sock(g, "Shader", OUT, S)
    sock(g, "Displacement", OUT, V)
    G = gi.outputs

    def I(n):
        s = G.get(n)
        return s if s is not None else DEF.get(n)

    def feed(node, names):
        for n in names:
            b.put(node.inputs[n], I(n))

    def total(vals, op, label):
        vals = [v for v in vals if v is not None]
        out = vals[0] if vals else None
        for v in vals[1:]:
            out = b.v(op, out, v, label=label)
        return out

    TX = {n: I(n) for n, t in TEXIN}
    keeps = []
    mus = None
    if on("music"):
        b.new_frame("0a Weapon music (WeaponsDissolve_JumpEffect): disc spin, equalizer cut, glow; off = textures as "
                    "they come", rows=2, color=(0.15, 0.2, 0.25), colw=300)
        mus = b.group("GI Weapon Music")
        feed(mus, ("Weapon Music", "Main Box", "Music Maps", "Music Mask") + tuple(n for n, t in TEXIN) + tuple(n for n, t, d in MUSIC))
        TX = {n: mus.outputs[n] for n, t in TEXIN}
        keeps.append((mus.outputs["Keep"], "music equalizer cut"))
    if on("weapon parallax"):
        b.new_frame("0a Weapon parallax (WeaponsDissolve_Parallax): main textures read at a view-offset UV, optional mask colour",
                    rows=2, color=(0.15, 0.2, 0.25), colw=300)
        pxg = b.group("GI Weapon Parallax")
        feed(pxg, ("Weapon Parallax", "Main Box", "Parallax Maps") + tuple(n for n, t, d in PARALLAX))
        for n, t in TEXIN:
            b.put(pxg.inputs[n], TX[n])
        b.link(b.new("ShaderNodeNewGeometry").outputs["Normal"], pxg.inputs["Normal"])
        TX = {n: pxg.outputs[n] for n, t in TEXIN}
    trk = None
    if on("track"):
        b.new_frame("0a Track (Character_Uber_Track): tread pixels read the scrolled track textures", rows=2,
                    color=(0.15, 0.2, 0.25), colw=300)
        trk = b.group("GI Track")
        feed(trk, ("Track Maps",) + tuple(n for n, t, d in TRACK))
        for n, t in TEXIN:
            b.put(trk.inputs[n], TX[n])
        TX = {n: trk.outputs[n] for n, t in TEXIN}
    if on("dissolve lerp"):
        b.new_frame("0a2 Dissolve lerp (TwoTexDissolveLerp): the main texture lerps into the Base One texture", rows=2,
                    color=(0.15, 0.2, 0.25), colw=300)
        dlg = b.group("GI Dissolve Lerp")
        feed(dlg, ("Dissolve Lerp Maps",) + tuple(n for n, t, d in DLERP))
        b.put(dlg.inputs["Main Tex"], TX["Main Tex"])
        b.put(dlg.inputs["Main Alpha"], TX["Main Alpha"])
        TX = dict(TX)
        TX["Main Tex"] = dlg.outputs["Main Tex"]
        TX["Main Alpha"] = dlg.outputs["Main Alpha"]
    escale, maskw = I("Emission Scaler"), None
    if on("extras"):
        b.new_frame("0b Main texture tint (overlay) and emission pulse", rows=2, color=(0.25, 0.2, 0.15), colw=300)
        ext = b.group("GI Main Tex Extras")
        feed(ext, EXTRAS_FEAT + ("Emission Scaler",) + tuple(n for n, t, d in EXTRAS))
        b.put(ext.inputs["Main Tex"], TX["Main Tex"])
        b.put(ext.inputs["Main Alpha"], TX["Main Alpha"])
        feed(ext, ("Material Mask IDs", "Lerp Tex Ramp", "Detail Color Mask", "Lerp Maps", "Detail Mask Map", "Material Mask",
                   "Material Mask Alpha") + tuple("Use Material %d" % k for k in range(2, 6)) + tuple(n for n, t, d in LERP + MASKSET))
        TX["Main Tex"] = ext.outputs["Main Tex"]
        TX["Main Alpha"] = ext.outputs["Main Alpha"]
        escale, maskw = ext.outputs["Emission Scaler"], ext.outputs["Mask Weights"]
    if on("yuv eye"):
        b.new_frame("0b YUV eye blend (ZiBaiEye): pupil recoloured from a chroma map by Personality Blend", rows=2,
                    color=(0.2, 0.15, 0.25), colw=300)
        yeg = b.group("GI YUV Eye")
        feed(yeg, ("YUV Eye Maps",) + tuple(n for n, t, d in YUVEYE))
        b.put(yeg.inputs["Main Tex"], TX["Main Tex"])
        TX["Main Tex"] = yeg.outputs["Main Tex"]
    if on("skin tone"):
        b.new_frame("0b Skin tone (Character_Ugc_Skin / _Face): mask textures get the chosen skin colour; off when it is "
                    "already painted in", rows=2, color=(0.25, 0.2, 0.15), colw=300)
        stg = b.group("GI Skin Tone")
        feed(stg, tuple(n for n, t, d in SKINTONE))
        for n in ("Main Tex", "LightMap Color", "LightMap Smooth"):
            b.put(stg.inputs[n], TX[n])
        TX = dict(TX)
        for n in ("Main Tex", "LightMap Color", "LightMap Smooth"):
            TX[n] = stg.outputs[n]
    b.new_frame("0c Game values -> one Params bundle (GI Game Values)", rows=1, color=(0.25, 0.2, 0.15), colw=300)
    gvg = b.group("GI Game Values")
    feed(gvg, tuple(n for n, t in PARAMS if n != "Emission Scaler"))
    b.put(gvg.inputs["Emission Scaler"], escale)
    PB = gvg.outputs["Params"]
    b.new_frame("1 Vertex colour (raw bytes), UV0, normal map and hair map (GI Normal Decode)", rows=5, color=(0.2, 0.2, 0.2),
                colw=240)
    vc = b.new("ShaderNodeVertexColor", "Vertex colour", layer_name="")
    vcs = b.powc(vc.outputs["Color"], 1.0 / 2.2, "back to raw bytes (sRGB) like the game")
    uv0 = b.new("ShaderNodeUVMap", "UV0 (active render UV)")
    geo = b.new("ShaderNodeNewGeometry")
    ndg = b.group("GI Normal Decode", LightMap__Alpha=TX["LightMap Alpha"])
    feed(ndg, ("Normal Map", "Bump Scale", "Hair Map Anti Alias", "Select Mat ID", "Use Normal Map", "Hair Map")
         + tuple("Use Material %d" % k for k in range(2, 6)) + (("Clip Bump",) if on("clip bump") else ()))
    if trk:
        b.put(ndg.inputs["Track Normal"], trk.outputs["Track Normal"])
        b.put(ndg.inputs["Track Mask"], trk.outputs["Track Mask"])
    normal, hair_ao, hsel, nb = (ndg.outputs[n] for n in ("Normal", "Hair AO", "Hair Select", "Normal B"))
    if on("texture line"):
        b.new_frame("1f Texture line (Clip): normal-map blue is a line map that darkens the albedo by view depth", rows=2,
                    color=(0.25, 0.2, 0.15), colw=300)
        tlg = b.group("GI Texture Line")
        feed(tlg, ("Texture Line", "Normal Map") + tuple(n for n, t, d in TEXLINE))
        b.put(tlg.inputs["Main Tex"], TX["Main Tex"])
        TX["Main Tex"] = tlg.outputs["Main Tex"]
    smask = None
    if on("stockings"):
        b.new_frame("1i Stockings (ENABLE_CHARACTER_STOCKINGS): material ID 4 pixels get the stocking detail normal", rows=2,
                    color=(0.2, 0.2, 0.2), colw=300)
        sng = b.group("GI Stockings Normal", LightMap__Color=TX["LightMap Color"], LightMap__Alpha=TX["LightMap Alpha"], Normal=normal)
        feed(sng, ("Stockings", "Stockings Maps", "Stocking UV Set", "Stocking Detail Scale", "Stocking Tiling Near",
                   "Stocking Pattern Tiling"))
        normal = sng.outputs["Normal"]
        smask = sng.outputs["Mask"]
    if on("star cloth"):
        b.new_frame("1h Star cloth (Character_Uber_SkirkStar): screen-space stars, block highlight and bright lines added to the "
                    "main texture", rows=2, color=(0.15, 0.2, 0.25), colw=300)
        scg = b.group("GI Star Cloth")
        feed(scg, ("Star Cloth", "Star Cloth Maps") + tuple(n for n, t, d in STARCLOTH))
        b.put(scg.inputs["Main Tex"], TX["Main Tex"])
        TX["Main Tex"] = scg.outputs["Main Tex"]
    slg = None
    if on("slime"):
        b.new_frame("1d Slime (Slime_Fire / Electric / Ice, Monster_*_Silme): flow-distorted or ice albedo, unlit slime "
                    "emission; off = texture as it comes", rows=2, color=(0.15, 0.2, 0.25), colw=300)
        slg = b.group("GI Slime")
        feed(slg, SLIME_FEAT + ("Slime Noise", "Slime Maps", "Main Tex Alpha Use") + tuple(n for n, t, d in SLIME))
        b.put(slg.inputs["Main Tex"], TX["Main Tex"])
        b.put(slg.inputs["Main Alpha"], TX["Main Alpha"])
        b.link(geo.outputs["Normal"], slg.inputs["Normal"])
        TX["Main Tex"] = slg.outputs["Main Tex"]
    if on("necalevia") or on("devourer"):
        b.new_frame("1e Monster albedo (Monster_Necalevia pattern, Monster_Devourer stars): procedural albedo replaces the "
                    "texture; off = texture as it comes", rows=2, color=(0.15, 0.2, 0.25), colw=300)
    if on("necalevia"):
        neg = b.group("GI Necalevia")
        feed(neg, ("Necalevia Pattern", "Necalevia Noise", "Necalevia Maps", "Eye Tex", "Eye Tex Alpha") + tuple(n for n, t, d in NECA))
        b.put(neg.inputs["Main Tex"], TX["Main Tex"])
        b.link(vcs, neg.inputs["Vertex Color"])
        b.link(vc.outputs["Alpha"], neg.inputs["Vertex Alpha"])
        b.link(geo.outputs["Normal"], neg.inputs["Normal"])
        TX["Main Tex"] = neg.outputs["Main Tex"]
    if on("devourer"):
        dvg = b.group("GI Devourer")
        feed(dvg, DEVOURER_FEAT + ("Hit Rim", "Devourer Maps") + tuple(n for n, t, d in DEVOURER + HIT_RIM))
        b.put(dvg.inputs["Main Tex"], TX["Main Tex"])
        b.link(vcs, dvg.inputs["Vertex Color"])
        b.link(geo.outputs["Normal"], dvg.inputs["Normal"])
        TX["Main Tex"] = dvg.outputs["Main Tex"]
    if on("devourer simple"):
        b.new_frame("1e2 Monster_Devourer_Simple: triplanar stars, glitter, gold wave and hit rim replace the texture", rows=2,
                    color=(0.15, 0.2, 0.25), colw=300)
        dsg = b.group("GI Devourer Simple")
        feed(dsg, ("Devourer Simple Maps", "Hit Rim") + tuple(n for n, t, d in DSIMPLE + HIT_RIM))
        b.put(dsg.inputs["Main Tex"], TX["Main Tex"])
        b.link(vcs, dsg.inputs["Vertex Color"])
        b.link(geo.outputs["Normal"], dsg.inputs["Normal"])
        TX["Main Tex"] = dsg.outputs["Main Tex"]
    if on("water animal"):
        b.new_frame("1e3 Monster_WaterAnimal1: Oceanid water animals; noise, ripples, drops, palette and rim replace the "
                    "texture, then a dissolve cut", rows=2, color=(0.12, 0.2, 0.28), colw=300)
        wag = b.group("GI Water Animal")
        feed(wag, ("Water Animal Maps",) + tuple(n for n, t, d in WANIMAL))
        b.put(wag.inputs["Main Tex"], TX["Main Tex"])
        b.link(geo.outputs["Normal"], wag.inputs["Normal"])
        TX["Main Tex"] = wag.outputs["Main Tex"]
        keeps.append((wag.outputs["Keep"], "water animal cut"))
    if on("granite"):
        b.new_frame("1g Monster Granite family: noise, world-XZ parallax detail, effect blend / base texture + fresnel picked per "
                    "ID (Character Blends All) or the parallax colour (SimpleGranite); off = texture as it comes", rows=2,
                    color=(0.15, 0.2, 0.25), colw=300)
        grg = b.group("GI Granite")
        feed(grg, ("Granite", "Granite Maps") + tuple("Use Material %d" % k for k in range(2, 6)) + tuple(n for n, t, d in GRANITE))
        b.put(grg.inputs["Main Tex"], TX["Main Tex"])
        b.put(grg.inputs["LightMap Alpha"], TX["LightMap Alpha"])
        b.link(vcs, grg.inputs["Vertex Color"])
        b.link(vc.outputs["Alpha"], grg.inputs["Vertex Alpha"])
        b.link(geo.outputs["Normal"], grg.inputs["Normal"])
        TX["Main Tex"] = grg.outputs["Main Tex"]
    if on("face") or on("hair shadow"):
        b.new_frame("2 Head axes (object props, drivers from the head empty)", rows=3, color=(0.2, 0.15, 0.12), colw=240)
        hf = b.attr("gi_head_fwd", "OBJECT").outputs["Vector"]
        hr = b.attr("gi_head_right", "OBJECT").outputs["Vector"]
    ao_off = 0.0
    if on("shell fur"):
        b.new_frame("2b Shell fur (Character_Uber_ShellFur): fur layers cut where 2 mask.a H < h, shadow dither on the AO",
                    rows=2, color=(0.22, 0.15, 0.2), colw=300)
        sfc = b.group("GI Shell Fur Cut")
        feed(sfc, ("Shell Fur", "Shell Fur Maps") + tuple(n for n, t, d in SHELLF_CUT))
        keeps.append((sfc.outputs["Keep"], "shell fur cut"))
        ao_off = sfc.outputs["AO Offset"]
    b.new_frame("3 Surface (ID, AO, albedo, emission, per-ID values)", rows=2, color=(0.25, 0.2, 0.15), colw=300)
    su = b.group("GI Surface", Main__Tex=TX["Main Tex"], Main__Alpha=TX["Main Alpha"], LightMap__Color=TX["LightMap Color"],
                 LightMap__Smooth=TX["LightMap Smooth"],
                 LightMap__Alpha=TX["LightMap Alpha"], Vertex__Color=vcs, Normal=normal, Params=PB,
                 Hair__AO=hair_ao, Hair__Select=hsel,
                 Material__Mask__IDs=I("Material Mask IDs"), Mask__Weights=maskw, AO__Offset=ao_off)
    SU, IDPS = su.outputs["Surface"], su.outputs["ID Params"]
    if on("tint blend"):
        b.new_frame("3a Effect blend on the ID tint (no-fresnel Uber shaders): vertex colour lerps the tint before the albedo",
                    rows=2, color=(0.2, 0.2, 0.15), colw=300)
        tbg = b.group("GI Tint Blend", Surface=SU, ID__Params=IDPS, Main__Tex=TX["Main Tex"], Vertex__Color=vcs,
                      Vertex__Alpha=vc.outputs["Alpha"])
        feed(tbg, tuple(n for n, t, d in TINT_BLEND))
        SU = tbg.outputs["Surface"]
    le, leon = None, None
    if on("abyss"):
        b.new_frame("3b Abyss corruption (Monster_Abyss / Monster_TheAbyssXiuhcoatl): triplanar or UV base, sparkle detail, "
                    "charge, height colour, rim lerped into the albedo before lighting; off = Surface as it comes", rows=2,
                    color=(0.22, 0.15, 0.2), colw=300)
        aby = b.group("GI Abyss", Surface=SU, ID__Params=IDPS, Params=PB, Vertex__Color=vcs, Vertex__Alpha=vc.outputs["Alpha"])
        feed(aby, ("Abyss", "Abyss Maps", "Abyss Area Mask", "Abyss Area Mask Alpha") + tuple(n for n, t, d in ABYSS))
        SU = aby.outputs["Surface"]
        le, leon = aby.outputs["Lit Effect"], aby.outputs["On"]
    if on("cloak"):
        b.new_frame("3d Cloak flow (Monster_Asmoday_Cloak): UV2 flow maps, noise offset and bottom gradient replace the emission "
                    "colour; off = Surface as it comes", rows=2, color=(0.22, 0.15, 0.2), colw=300)
        cfg = b.group("GI Cloak Flow", Surface=SU)
        feed(cfg, ("Cloak Flow", "Cloak Flow Maps") + tuple(n for n, t, d in CLOAK))
        SU = cfg.outputs["Surface"]
    if on("crystal"):
        b.new_frame("3c Crystal IDs (Character_SRP_Crystal): lightmap RGB becomes a world normal Nc, lightmap reset to (0, 1, .5, .5) "
                    "on those IDs (no spec / metal, AO .5); off = Surface as it comes", rows=2, color=(0.22, 0.15, 0.2), colw=300)
        csg = b.group("GI Crystal Surface", Surface=SU, LightMap__Color=TX["LightMap Color"])
        feed(csg, ("Crystal Effect", "Crystal Use Input", "Crystal Normal Scale"))
        SU = csg.outputs["Surface"]
    b.new_frame("4 Light (per light): direction, tint, dim, tone, scene shadow", rows=2, color=(0.2, 0.22, 0.12),
                colw=300)
    hs = 1.0
    if on("hair shadow"):
        hsg = b.group("GI Hair Shadow Map", Eye__Mask=I("See Through Mask"), Hair__Map=I("Hair Cover Map"))
        feed(hsg, tuple(n for n, t, d in HSH))
        hs = b.switch("FLOAT", I("Hair Shadow Screen Space"), hsg.outputs["Lit"], 1.0, "Screen Space: compositor instead")
        hs = b.switch("FLOAT", I("Hair Shadow"), 1.0, hs,
                      "Hair Shadow (fallback: game eye-region map in the shader)")
        exp_on = b.m("GREATER_THAN", b.attr("gi_exp", "OBJECT").outputs["Factor"], 0.5, label="flipbook expression on")
        hs = b.m("MAXIMUM", hs, exp_on, label="no eye hair shadow during a flipbook expression")
    LI = b.group("GI Light", Normal=normal, Geo__Normal=geo.outputs["Normal"], Hair__Shadow=hs,
                 Self__Shadow=I("Self Shadow")).outputs["Light"]
    b.new_frame("5 Diffuse ramp / Face (Face switch)", rows=3, color=(0.15, 0.2, 0.25), colw=300)
    df = b.group("GI Diffuse", Surface=SU, ID__Params=IDPS, Params=PB, Light=LI, Ramp=I("Ramp"),
                 Use__Ramp=I("Shadow Ramp"))
    shade = df.outputs["Shade"]
    if on("face"):
        fc = b.group("GI Face", Surface=SU, ID__Params=IDPS, Params=PB, Light=LI, Face__SDF=I("Face SDF"),
                     UV=uv0.outputs["UV"], Head__Forward=hf, Head__Right=hr, New__SDF=I("New SDF"), Flip=I("Face Flip"))
        shade = b.switch("BUNDLE", I("Face"), shade, fc.outputs["Shade"], "Face")
    eye_alpha = None
    if on("eye"):
        b.new_frame("5b Eye Uber (Character_Eye_Uber): parallax iris, caustic, ring layers, matcap, highlight quads; "
                    "G-buffer lit = colour, in shadow = colour x _EyeInShadowTintColor (no toon ramp)", rows=3,
                    color=(0.22, 0.15, 0.2), colw=300)
        ldir = b.unbundle(LI, [("Dir", "VECTOR")], "light dir")["Dir"]
        eg = b.group("GI Eye Uber", Vertex__Color=vcs, Light__Dir=ldir)
        feed(eg, EYE_TEX + tuple(n for n, t, d in EYE))
        eshade = b.bundle([("Toon", "RGBA", eg.outputs["Color"]), ("Shadow Color", "RGBA", eg.outputs["Shadow Color"]),
                           ("In Shadow", "FLOAT", 0.0)], "eye shade")
        shade = b.switch("BUNDLE", I("Eye Uber"), shade, eshade, "Eye Uber")
        eye_alpha = b.switch("FLOAT", I("Eye Uber"), 1.0, eg.outputs["Alpha"], "Eye Uber highlight cut")
    if on("depth eye"):
        b.new_frame("5b Depth eye (Character_Eye_Columbina): deep iris, light streaks, two sets of stars; lit and shadow "
                    "colour are the same (no toon ramp)", rows=3, color=(0.22, 0.15, 0.2), colw=300)
        ldir = b.unbundle(LI, [("Dir", "VECTOR")], "light dir")["Dir"]
        dg = b.group("GI Depth Eye", Main__Tex=TX["Main Tex"], Light__Dir=ldir)
        feed(dg, ("Depth Eye Maps",) + tuple(n for n, t, d in DEYE))
        dshade = b.bundle([("Toon", "RGBA", dg.outputs["Color"]), ("Shadow Color", "RGBA", dg.outputs["Color"]),
                           ("In Shadow", "FLOAT", 0.0)], "depth eye shade")
        shade = b.switch("BUNDLE", I("Depth Eye"), shade, dshade, "Depth Eye")
    b.new_frame("6 Specular (switch) / 7 Metal (switch, lightmap.R > 0.9)", rows=5, color=(0.25, 0.25, 0.12),
                colw=300)
    sp = b.group("GI Specular", Surface=SU, ID__Params=IDPS, Light=LI)
    spc = b.switch("RGBA", I("Specular"), BLACK, sp.outputs["Specular"], "Specular")
    ism = None
    if on("metal"):
        insh = b.unbundle(shade, [("In Shadow", "FLOAT")], "In Shadow")["In Shadow"]
        mt = b.group("GI Metal", Surface=SU, Params=PB, Light=LI, In__Shadow=insh, Metal__Map=I("Metal Map"),
                     Spec__Ramp=I("Spec Ramp"))
        mask = b.unbundle(SU, [("Metal Mask", "FLOAT")], "Metal mask")["Metal Mask"]
        ism = b.switch("FLOAT", I("Metal"), 0.0, mask, "Metal")
    nbg = None
    if on("nbr"):
        b.new_frame("7g Nbr specular (Character_Uber_FresnelParallax Specular mode, Crystal / Uber NbrBase Base mode): where "
                    "lightmap A >= .8, added to the specular; Uber cuts metal on that band", rows=2, color=(0.25, 0.25, 0.12), colw=300)
        nbg = b.group("GI Nbr Specular", Surface=SU, Light=LI, LightMap__Alpha=TX["LightMap Alpha"], Main__Tex=TX["Main Tex"])
        feed(nbg, ("Nbr Specular", "Nbr Maps") + tuple(n for n, t, d in NBR))
        if ism is not None:
            ism = b.m("MULTIPLY", ism, b.m("SUBTRACT", 1.0, nbg.outputs["Metal Cut"]), label="metal cut (Nbr band)")
    if ism is not None and smask is not None:
        ism = b.m("MULTIPLY", ism, b.m("SUBTRACT", 1.0, smask), label="no metal on stockings")
    if ism is not None:
        b.new_frame("7b Per-pixel metal blend (values, not bundles: a bundle cannot switch per pixel)", rows=7,
                    color=(0.25, 0.25, 0.12), colw=260)
        sa = b.unbundle(shade, SHADE, "toon shade")
        sm = b.unbundle(mt.outputs["Shade"], SHADE, "metal shade")
        shade = b.bundle([(n, t, (b.mixc if t == "RGBA" else b.mixf)(ism, sa[n], sm[n], "metal " + n)) for n, t in SHADE],
                         "Shade")
        spc = b.mixc(ism, spc, mt.outputs["Metal Spec"], "metal spec")
    if on("leather"):
        b.new_frame("7d Leather (switch; game Character_Uber_Leather, material ID 5 with _UseMaterial5): reflect matcap, "
                    "laser ramp and leather highlights replace the specular", rows=5, color=(0.25, 0.2, 0.15), colw=300)
        lt = b.group("GI Leather", Surface=SU, Params=PB, Light=LI, Specular=spc, Leather__Reflect=I("Leather Reflect"),
                     Leather__Laser__Ramp=I("Leather Laser Ramp"), Use__Laser__Ramp=I("Use Leather Laser Ramp"))
        lid = b.unbundle(SU, [("ID", "FLOAT")], "ID (leather)")["ID"]
        isl = b.m("COMPARE", lid, 5.0, 0.01, label="material ID 5")
        spc = b.switch("RGBA", I("Leather"), spc, b.mixc(isl, spc, lt.outputs["Specular"], "leather spec"), "Leather")
    if on("stockings"):
        b.new_frame("7m Stockings (Character_Uber_StockingShining): fresnel bands, pattern, gradient and stocking highlights on "
                    "material ID 4 pixels", rows=2, color=(0.25, 0.2, 0.15), colw=300)
        sk = b.group("GI Stockings", Shade=shade, Specular=spc, Surface=SU, Light=LI, Mask=smask,
                     Ambient=b.attr("gi_ambient", "VIEW_LAYER").outputs["Color"])
        feed(sk, ("Stockings", "Stockings Maps") + tuple(n for n, t, d in STOCKINGS))
        shade, spc = sk.outputs["Shade"], sk.outputs["Specular"]
    if on("expression"):
        b.new_frame("7c Expression flipbook on UV1 (switch; game FacialUVExpression with _FacialExpEnable): replaces the "
                    "lit / shadow targets by its alpha, no specular under it", rows=7, color=(0.22, 0.15, 0.2), colw=300)
        uv1 = b.new("ShaderNodeUVMap", "UV1", uv_map="UV1")
        ip = b.unbundle(IDPS, [("First Shadow", "RGBA"), ("Cool Shadow", "RGBA")], "ID shadow colours")
        li = b.unbundle(LI, [("Dir", "VECTOR"), ("Tone", "FLOAT")], "light dir / tone")
        smul = b.mixc(li["Tone"], ip["Cool Shadow"], ip["First Shadow"], "shadow mult")
        ex = b.group("GI Expression", UV1=uv1.outputs["UV"], Atlas=I("Expression Atlas"), Normal=geo.outputs["Normal"],
                     Light__Dir=li["Dir"], Shadow__Mult=smul)
        feed(ex, tuple(n for n, t, d in EXPR))
        ea = b.switch("FLOAT", I("Expression"), 0.0, ex.outputs["Alpha"], "Expression")
        sx = b.unbundle(shade, SHADE, "shade (expression)")
        shade = b.bundle([("Toon", "RGBA", b.mixc(ea, sx["Toon"], ex.outputs["Lit"], "flipbook lit")),
                          ("Shadow Color", "RGBA", b.mixc(ea, sx["Shadow Color"], ex.outputs["Shadow"], "flipbook shadow")),
                          ("In Shadow", "FLOAT", sx["In Shadow"])], "Shade")
        spc = b.v("SCALE", spc, scale=b.m("SUBTRACT", 1.0, ea), label="no spec under flipbook")
    if on("face decal"):
        b.new_frame("7c2 Face decal (Character_Uber_FaceDecal): mask in head space or UV paints the lit / shadow colours "
                    "after the flipbook (face black)", rows=2, color=(0.22, 0.15, 0.2), colw=300)
        fdg = b.group("GI Face Decal", Shade=shade, LightMap__Color=TX["LightMap Color"], LightMap__Alpha=TX["LightMap Alpha"])
        feed(fdg, ("Face Decal", "Face Decal Maps") + tuple(n for n, t, d in FDECAL))
        shade = fdg.outputs["Shade"]
    elg = ddg = None
    if on("eldritch"):
        b.new_frame("7e Eldritch glow and custom-light tint (Monster_Eldritch_Tentacle): both G-buffer colours x mul + add; "
                    "off = white / black", rows=2, color=(0.22, 0.15, 0.2), colw=300)
        elg = b.group("GI Eldritch")
        feed(elg, ELDRITCH_FEAT + ("Hit Rim", "Eldritch Maps", "Glow Mask", "Glow Mask Alpha", "Mouth Mask") +
             tuple(n for n, t, d in ELDRITCH + HIT_RIM))
        b.link(geo.outputs["Normal"], elg.inputs["Normal"])
    if on("death"):
        b.new_frame("7f Death dissolve (AvatarDeath): noise threshold cuts the surface, edge band glows, death tint", rows=2,
                    color=(0.25, 0.15, 0.15), colw=300)
        ddg = b.group("GI Death Dissolve", Normal=geo.outputs["Normal"])
        feed(ddg, ("Death Dissolve", "Death Noise") + tuple(n for n, t, d in DEATH))
        keeps.append((ddg.outputs["Keep"], "death dissolve cut"))
    if nbg is not None:
        spc = b.v("ADD", spc, nbg.outputs["Specular"], label="+ Nbr specular")

    def chain(node, le, leon):
        b.put(node.inputs["Lit Effect"], le)
        b.put(node.inputs["Use Lit Effect"], leon)
        return node.outputs["Lit Effect"], node.outputs["On"]

    if on("shell fur"):
        b.new_frame("7g Shell fur light: layers x lerp(Shell AO, 1, h), back-light SSS x albedo, fur rim", rows=2,
                    color=(0.22, 0.15, 0.2), colw=300)
        sfl = b.group("GI Shell Fur Light", Surface=SU, Light=LI)
        feed(sfl, ("Shell Fur",) + tuple(n for n, t, d in SHELLF_LIT))
        le, leon = chain(sfl, le, leon)

    if on("skirk") or on("effect"):
        b.new_frame("7h Effect stages (FresnelParallax parallax / colour blend / fresnel / copy ID 1, Watcher fresnel + effect "
                    "blend): a closure applied by GI Combine to the lit colour", rows=2, color=(0.22, 0.15, 0.2), colw=300)
    if on("skirk"):
        b.new_frame("7k Lit effect chain head: Abyss Lit (Character_Uber_Abyss) then Skirk star (Character_SRP_MosterSlime: screen "
                    "star field, mask-driven emission lerp), before the effect stages", rows=2, color=(0.22, 0.15, 0.2), colw=300)
        skg = b.group("GI Skirk Star", Surface=SU, Mask__Weights=maskw, Vertex__Color=vcs, Vertex__Alpha=vc.outputs["Alpha"])
        feed(skg, ("Skirk Star", "Skirk Star Maps") + tuple(n for n, t, d in SKIRK))
        le, leon = chain(skg, le, leon)
    if on("effect"):
        esg = b.group("GI Effect Stages", Normal=normal, Main__Alpha=TX["Main Alpha"], LightMap__Alpha=TX["LightMap Alpha"],
                      Vertex__Color=vcs, Vertex__Alpha=vc.outputs["Alpha"])
        feed(esg, EFFECT_FEAT + ("Parallax Map",) + tuple(n for n, t, d in EFFECT))
        le, leon = chain(esg, le, leon)
    if on("emission ramp") or on("mag force") or on("crystal") or on("frozen"):
        b.new_frame("7j Lit effect chain after the effect stages: emission ramp (Uber NbrBase / MagForce), mag force lines and rim, "
                    "crystal effect blend (Character_SRP_Crystal), frozen ice scene lighting (Character_SRP_Frozen)", rows=4,
                    color=(0.22, 0.15, 0.2), colw=300)
    if on("emission ramp"):
        erg = b.group("GI Emission Ramp", Surface=SU, Main__Alpha=TX["Main Alpha"])
        feed(erg, ("Emission Ramp", "Emission Ramp Maps") + tuple(n for n, t, d in ERAMP))
        le, leon = chain(erg, le, leon)
    if on("mag force"):
        mfg = b.group("GI Mag Force", Normal=geo.outputs["Normal"])
        feed(mfg, ("Mag Force", "Mag Force Maps") + tuple(n for n, t, d in MAGF))
        le, leon = chain(mfg, le, leon)
    if on("crystal"):
        crg = b.group("GI Crystal", Surface=SU, Light=LI, Crystal__Mask=csg.outputs["Crystal Mask"],
                      Crystal__Normal=csg.outputs["Crystal Normal"])
        feed(crg, CRYSTAL_FEAT + ("Crystal Maps", "Parallax Map") + tuple(n for n, t, d in CRYSTAL) + CRYSTAL_SHARED)
        le, leon = chain(crg, le, leon)
    if on("frozen"):
        fzg = b.group("GI Frozen", Main__Tex=TX["Main Tex"], Surface=SU, Params=PB, Light=LI)
        feed(fzg, ("Frozen", "Frozen Maps") + tuple(n for n, t, d in FROZEN))
        le, leon = chain(fzg, le, leon)
    if on("shining"):
        b.new_frame("7n Shining glitter (Character Shining V2): hashed UV cells with shape-map sparkles that twinkle with time and view, "
                    "added to the lit and shadow colours", rows=2, color=(0.22, 0.15, 0.2), colw=300)
        shg = b.group("GI Shining", Normal=normal, Light=LI, Normal__Map=I("Normal Map"), Vertex__Color=vcs,
                      Vertex__Alpha=vc.outputs["Alpha"])
        feed(shg, ("Shining", "Shining Maps") + tuple(n for n, t, d in SHINING))
        le, leon = chain(shg, le, leon)
    if on("uber crystal"):
        b.new_frame("7o Crystal gems (Character_Uber_Crystal): refraction facets, internal light, PBR, cube, matcap, fresnel blended into "
                    "the lit and shadow colours", rows=2, color=(0.22, 0.15, 0.2), colw=300)
        ucg = b.group("GI Uber Crystal", Normal=normal, Light=LI, Surface=SU, Normal__Map=I("Normal Map"))
        feed(ucg, ("Uber Crystal", "Uber Crystal Maps") + tuple(n for n, t, d in UBERCRYSTAL))
        le, leon = chain(ucg, le, leon)
    if on("sdf crack"):
        b.new_frame("7p SDF crack (Wild Hunt): crack mask outline and gradient, tint, detail texture, crack light; simple crack "
                    "on top, blended into the lit and shadow colours", rows=2, color=(0.22, 0.15, 0.2), colw=300)
        scg = b.group("GI SDF Crack", Normal=normal, Light=LI, Surface=SU)
        feed(scg, ("SDF Crack", "SDF Crack Maps") + tuple(n for n, t, d in SDFCRACK))
        le, leon = chain(scg, le, leon)
    if on("mermaid"):
        b.new_frame("7y Mermaid tail (Character_Uber_Mermaid): reflect / refract cube, matcap, fresnel and ray-traced gel bubble "
                    "ribbons along the tail spine, blended into the lit and shadow colours", rows=2, color=(0.22, 0.15, 0.2), colw=300)
        mmg = b.group("GI Mermaid", Normal=normal, Light=LI, Surface=SU)
        feed(mmg, ("Mermaid", "Mermaid Maps", "Gel Maps") + tuple(n for n, t, d in MERMAID))
        le, leon = chain(mmg, le, leon)
    if on("data stripe"):
        b.new_frame("7p Data stripe (Character_Uber_Data_Stripe, layer 2 = Copy ID 1): scrolling stripes blended into the lit and "
                    "shadow colours by each layer's mask, layer 2 on the result of layer 1", rows=3, color=(0.22, 0.15, 0.2), colw=300)
        uv1d = b.new("ShaderNodeUVMap", "UV1", uv_map="UV1").outputs["UV"]
        muv = [b.switch("VECTOR", I(pre + "Mask UV1"), uv0.outputs["UV"], uv1d, feat + " mask UV") for pre, feat, suf in DSTRIPE_LAYERS]
        mx = b.evaluate(I("Data Stripe Maps"), [("Mask UV", "VECTOR", muv[0]), ("Mask 2 UV", "VECTOR", muv[1])], list(DSTRIPE_MAPS),
                        "stripe masks")
        for (pre, feat, suf), mk in zip(DSTRIPE_LAYERS, ("Mask", "Mask 2")):
            dsg = b.group("GI Data Stripe", feat, Mask=mx[mk], Mask__Alpha=mx[mk + " Alpha"])
            b.put(dsg.inputs["Data Stripe"], I(feat))
            for n, t, d, k in DSTRIPE_SPEC:
                b.put(dsg.inputs[n], I(pre + n))
            le, leon = chain(dsg, le, leon)
    if on("iridescence"):
        b.new_frame("7q Stripe iridescence (Character_Uber_Data_Stripe_Holo): flowing hue-shifted FX texture and view matcap "
                    "blended into the lit and shadow colours by the iridescence mask", rows=2, color=(0.22, 0.15, 0.2), colw=300)
        irg = b.group("GI Stripe Iridescence", Normal=normal)
        feed(irg, ("Stripe Iridescence", "Iri Masks", "Iri FX Maps") + tuple(n for n, t, d in IRI))
        le, leon = chain(irg, le, leon)
    if on("parallax v2"):
        b.new_frame("7r Parallax V2 universe (Character_Uber_MetatronDress): two view-shifted sphere-mapped layers blended over the "
                    "colour", rows=2, color=(0.22, 0.15, 0.2), colw=300)
        pvg = b.group("GI Parallax V2")
        feed(pvg, ("Parallax V2", "Parallax V2 Maps") + tuple(n for n, t, d in PARV2))
        le, leon = chain(pvg, le, leon)
    if on("metatron decal"):
        b.new_frame("7s Metatron decal (Character_Uber_MetatronDress, MetatronHair): rotating, floating decal colour with mask "
                    "colour blend and emission", rows=2, color=(0.22, 0.15, 0.2), colw=300)
        mdg = b.group("GI Metatron Decal")
        feed(mdg, ("Metatron Decal", "Decal Maps") + tuple(n for n, t, d in DECAL))
        le, leon = chain(mdg, le, leon)
    if on("mask ramp"):
        b.new_frame("7w Mask ramp (Character_Uber_MetatronDress): mask ranges become the ramp / solid colour; the solid area gets a "
                    "parallax bone-strip highlight and random lines", rows=2, color=(0.22, 0.15, 0.2), colw=300)
        mrg = b.group("GI Metatron Mask Ramp")
        feed(mrg, ("Metatron Mask Ramp", "Mask Ramp Maps") + tuple(n for n, t, d in MASKRAMP))
        le, leon = chain(mrg, le, leon)
    if on("star twinkle"):
        b.new_frame("7t Star twinkle (Character_Uber_MetatronHair): screen-space stars shifted by scrolling noise, added to the lit "
                    "and shadow colours", rows=2, color=(0.22, 0.15, 0.2), colw=300)
        stg2 = b.group("GI Star Twinkle", Vertex__Color=vcs, Vertex__Alpha=vc.outputs["Alpha"])
        feed(stg2, ("Star Twinkle", "Twinkle Maps") + tuple(n for n, t, d in TWINKLE))
        le, leon = chain(stg2, le, leon)
    if on("sparkle"):
        b.new_frame("7u Sparkle (Character Shining, MetatronDress): two hashed twinkling dots per UV cell, sized by camera "
                    "distance, masked by normal map B, added to the lit and shadow colours", rows=2, color=(0.22, 0.15, 0.2), colw=300)
        spk = b.group("GI Sparkle", Normal__Map=I("Normal Map"))
        feed(spk, ("Sparkle",) + tuple(n for n, t, d in SPARKLE))
        le, leon = chain(spk, le, leon)
    if on("light flow"):
        b.new_frame("7v Light flow (Character_Uber_LightFlow): bands flowing along the flow texture lerp the lit colour to the flow "
                    "colour (off in the game until a skill turns it on)", rows=2, color=(0.22, 0.15, 0.2), colw=300)
        lfg = b.group("GI Light Flow")
        feed(lfg, ("Light Flow",) + tuple(n for n, t, d in LFLOW_TEX) + tuple(n for n, t, d in LFLOW))
        le, leon = chain(lfg, le, leon)
    if on("sdf spec"):
        b.new_frame("7x SDF face specular (Character_Base_Uber): highlight shapes from the face SDF map's G / B channels, placed by "
                    "the head-space light; added to the lit colour (shadow colour x backlight)", rows=2, color=(0.22, 0.15, 0.2), colw=300)
        sdg = b.group("GI SDF Spec")
        feed(sdg, ("SDF Spec", "Face SDF") + tuple(n for n, t, d in SDFSPEC))
        le, leon = chain(sdg, le, leon)
    if on("weapon lamp"):
        b.new_frame("7l Weapon lamp (WeaponsDissolve_Flins_Lamp): lit colour lerps to the two-colour emission, fire light added; "
                    "a lit effect, the shadow colour is untouched", rows=2, color=(0.25, 0.15, 0.1), colw=300)
        lmg = b.group("GI Weapon Lamp")
        feed(lmg, ("Weapon Lamp", "Lamp Maps") + LAMP_FEAT + tuple(n for n, t, d in LAMP))
        b.link(normal, lmg.inputs["Normal"])
        le, leon = chain(lmg, le, leon)
    if on("char dissolve"):
        b.new_frame("7z Character dissolve (Character_Uber_Fire, Flins_Light): direction-dissolve layers with scrolling textures "
                    "and noise cut the mesh, edge colour on the lit and shadow colours", rows=2, color=(0.25, 0.15, 0.12), colw=300)
        cdg = b.group("GI Character Dissolve")
        feed(cdg, ("Dissolve Noise Maps", "Dissolve Maps", "Dissolve Ramp Maps") + tuple(n for n, t, d in CDIS))
        le, leon = chain(cdg, le, leon)
        keeps.append((cdg.outputs["Keep"], "character dissolve cut"))
    if on("status dissolve"):
        b.new_frame("7z3 Weapon dissolve status (WeaponsDissolve, picked in Status effect): sweeps up the model height, "
                    "golden glow band and fresnel", rows=2, color=(0.2, 0.15, 0.25), colw=300)
        sdg = b.group("GI Status Dissolve", Normal=geo.outputs["Normal"])
        feed(sdg, ("Status Dissolve", "Status Dissolve Maps") + tuple(n for n, t, d in SDISS))
        keeps.append((sdg.outputs["Keep"], "weapon dissolve cut"))
    if on("cutoff mask"):
        b.new_frame("7z2 Cutoff mask (CutoffMask, WildHuntSDFCrack): a scrolled mask texture cuts the mesh", rows=2,
                    color=(0.22, 0.15, 0.2), colw=300)
        cmg = b.group("GI Cutoff Mask")
        feed(cmg, ("Cutoff Mask Maps",) + tuple(n for n, t, d in CUTMASK))
        keeps.append((cmg.outputs["Keep"], "cutoff mask cut"))
    if on("noise flow"):
        b.new_frame("7n1 Noise flow (Character_Uber_NPC_NyxState): warped screen noise in the object's own screen space, "
                    "added to the lit colour", rows=2, color=(0.25, 0.2, 0.15), colw=300)
        nfg = b.group("GI Noise Flow")
        feed(nfg, ("Noise Flow", "Noise Flow Maps") + tuple(n for n, t, d in NFLOW))
        le, leon = chain(nfg, le, leon)
    if on("character style"):
        b.new_frame("7m Character style (Varesa Fiery Passion / Nightsoul): halftone shadow, strokes and shadow rim on the "
                    "lit and shadow colours; dissolve style cuts by UV1", rows=2, color=(0.2, 0.18, 0.28), colw=300)
        csg = b.group("GI Character Style", Surface=SU, Light=LI, Normal__Map=I("Normal Map"),
                      LightMap__Alpha=TX["LightMap Alpha"])
        feed(csg, ("Shadow Style", "Dissolve Style", "Character Style Maps") + tuple(n for n, t, d in SCSTYLE))
        le, leon = chain(csg, le, leon)
        keeps.append((csg.outputs["Keep"], "dissolve style cut"))
    if on("uber hand"):
        b.new_frame("7h Hand effect (ENABLE_HAND_EFFECT_ON): scrolling layers cut the mesh into blades, red line colour added "
                    "to the lit and shadow colours", rows=2, color=(0.25, 0.12, 0.12), colw=300)
        uhg = b.group("GI Uber Hand Effect", Main__Alpha=TX["Main Alpha"])
        feed(uhg, ("Hand Effect", "Hand Effect Maps") + tuple(n for n, t, d in UHAND))
        le, leon = chain(uhg, le, leon)
        keeps.append((uhg.outputs["Keep"], "hand effect cut"))
    if on("fake point"):
        b.new_frame("7n0 Fake point light (ENABLE_FAKEPOINT_ON): a flickering coloured point (Empty on the rig) brightens the "
                    "lit colour within range; skin uses its own intensity", rows=2, color=(0.28, 0.18, 0.12), colw=300)
        fpg = b.group("GI Fake Point", LightMap__Alpha=TX["LightMap Alpha"])
        feed(fpg, ("Fake Point", "Fake Point Maps") + tuple(n for n, t, d in SFAKE))
        le, leon = chain(fpg, le, leon)
    if on("nightsoul"):
        b.new_frame("7n2 Nightsoul (Character_NyxState_Uber): flowing ramp colour on the body where the paint mask is set "
                    "(the glow outline is a separate shell)", rows=2, color=(0.25, 0.15, 0.12), colw=300)
        nsg = b.group("GI Nightsoul")
        feed(nsg, ("Nightsoul", "Nightsoul Noise Maps", "Nightsoul Ramp Maps", "Nightsoul Mask Maps") + tuple(n for n, t, d in NSPOWER + NSBODY))
        le, leon = chain(nsg, le, leon)
    if on("status frozen"):
        b.new_frame("7s1 Frozen status (Effect_Forzen, picked in Status effect): ice normal, parallax ice tint, cube reflection "
                    "and cyan rim replace the lit and shadow colours by the intensity", rows=2, color=(0.15, 0.2, 0.28), colw=300)
        sfz = b.group("GI Status Frozen")
        feed(sfz, ("Status Frozen", "Status Frozen Maps") + tuple(n for n, t, d in SFROZEN))
        le, leon = chain(sfz, le, leon)
    if on("status petrified"):
        b.new_frame("7s2 Petrified status (Effect_Petrifaction, picked in Status effect): greyed stone albedo from the rock "
                    "detail, greyed shadow and spec, glowing gold cracks, darkened", rows=2, color=(0.25, 0.22, 0.15), colw=300)
        spt = b.group("GI Status Petrified", Surface=SU, Light=LI, Shade=shade, Specular=spc)
        feed(spt, ("Status Petrified", "Status Petrified Maps") + tuple(n for n, t, d in SPETRI))
        le, leon = chain(spt, le, leon)
    sfg = cbg = plg = lvg = None
    v2g, mgg = None, None
    if on("magnetic"):
        b.new_frame("7h2 Magnetic (Character_Uber_Magnetic): warped scrolling glow and albedo emission added after the lights",
                    rows=2, color=(0.25, 0.2, 0.12), colw=300)
        mgg = b.group("GI Magnetic", Surface=SU, LightMap__Alpha=TX["LightMap Alpha"])
        feed(mgg, ("Magnetic Maps", "Magnetic Warp") + tuple(n for n, t, d in MAGNETIC))
    if on("v2 layer"):
        b.new_frame("7h V2 layer (LightFlow / Ronova / DetailNoise): base V2 texture added after the lights, V2 mask on the "
                    "starflow", rows=3, color=(0.25, 0.2, 0.12), colw=300)
        v2g = b.group("GI V2 Layer")
        feed(v2g, ("V2 Maps",) + tuple(n for n, t, d in V2))
    if on("starflow") or on("color blend uv2") or on("palette") or on("lava"):
        b.new_frame("7i Post tints on both G-buffer colours: Watcher starflow, ColorBlend_UV2, palette pattern (Furina_VerAnim) "
                    "add; old lava colour multiplies (Lava Lit)", rows=4, color=(0.25, 0.2, 0.12), colw=300)
    if on("starflow"):
        sfg = b.group("GI Starflow", LightMap__Alpha=TX["LightMap Alpha"])
        feed(sfg, ("Starflow", "Starflow Maps") + tuple(n for n, t, d in STARFLOW))
        if v2g is not None:
            b.link(v2g.outputs["Starflow Mask"], sfg.inputs["Starflow Mask"])
    if on("color blend uv2"):
        cbg = b.group("GI Color Blend UV2")
        feed(cbg, ("Color Blend UV2", "Color Blend UV2 Maps") + tuple(n for n, t, d in CBUV2))
    if on("palette"):
        plg = b.group("GI Palette")
        feed(plg, ("Palette Emission", "Palette Noise", "Palette Maps") + tuple(n for n, t, d in PALETTE))
    if on("lava"):
        lvg = b.group("GI Lava", Lava__Maps=I("Lava Maps"))
        feed(lvg, LAVA_FEAT)
        for n, t, d in LAVA:
            b.put(lvg.inputs[n], I("Lava Liquid " + n))
    out = lambda node, s: node.outputs[s] if node is not None else None
    lava_mul = b.switch("RGBA", I("Lava Lit"), WHITE, lvg.outputs["Color"], "Lava Lit") if lvg is not None else None
    pmul = total([out(elg, "Post Mul"), lava_mul], "MULTIPLY", "post mul")
    padd = total([out(v2g, "Post Add"), out(mgg, "Post Add"), out(elg, "Post Add"), out(sfg, "Post Add"), out(cbg, "Post Add"), out(plg, "Post Add"), out(ddg, "Post Add")],
                 "ADD", "post add")
    b.new_frame("8 Combine (G-buffer colours + deferred character pass)", rows=2, color=(0.2, 0.2, 0.2), colw=300)
    amb = b.attr("gi_ambient", "VIEW_LAYER")
    cb = b.group("GI Combine", Surface=SU, Params=PB, Light=LI, Shade=shade, Specular=spc,
                 Use__Emission=I("Emission"), Ambient=amb.outputs["Color"], Post__Mul=pmul,
                 Post__Add=padd, Edge=out(ddg, "Edge"), Edge__Color=out(ddg, "Edge Color"),
                 Death__Tint=out(ddg, "Death Tint"), Lit__Effect=le,
                 Use__Lit__Effect=leon, Emission__Alpha__Add=out(sfg, "Alpha Add"),
                 Burnt=out(ddg, "Burnt"), Burnt__Color=out(ddg, "Burnt Color"))
    feed(cb, ("Emission Fix", "Shadow From Lit", "Emission Bloom", "Bloom Color", "Bloom Scale", "Back Face Outline", "Back Face Color"))
    emits = []
    sta = None
    if on("see through"):
        b.new_frame("9a See-through (game stencil 165): hair over the eye region blended; stencil AOV for the compositor",
                    rows=3, color=(0.15, 0.2, 0.25), colw=300)
        stg = b.group("GI See Through", Mask=I("See Through Mask"), Alpha__Mask=nb)
        feed(stg, tuple(n for n, t, d in SEE))
        keeps.append((b.switch("FLOAT", I("See Through"), 1.0, stg.outputs["Alpha"], "See Through"), "see through"))
        sta = b.group("GI Stencil AOV", Stencil__Source=I("Stencil Source"), Eye__Mask=I("Eye Mask"))
    if on("veil"):
        b.new_frame("9a Veil", rows=2, color=(0.15, 0.2, 0.25), colw=300)
        vlg = b.group("GI Veil", Main__Alpha=TX["Main Alpha"])
        feed(vlg, tuple(n for n, t, d in VEIL if n in vlg.inputs))
        keeps.append((vlg.outputs["Alpha"], "veil"))
    if eye_alpha is not None:
        keeps.append((eye_alpha, "eye highlight cut"))
    b.new_frame("9c Rim AOVs (screen-space rim, as ZZZ)", rows=2, color=(0.15, 0.2, 0.25), colw=300)
    b.group("GI Rim AOV", Rim=I("Rim"))
    if on("hair shadow"):
        b.new_frame("9d Hair shadow on face AOVs (screen-space, as ZZZ)", rows=2, color=(0.25, 0.2, 0.12), colw=300)
        hsa = b.group("GI Hair Shadow AOV", Surface=SU, ID__Params=IDPS, Params=PB, Face__SDF=I("Face SDF"), UV=uv0.outputs["UV"],
                      Head__Forward=hf, Head__Right=hr, New__SDF=I("New SDF"), Face__Flip=I("Face Flip"))
        feed(hsa, ("Face", "Hair Shadow", "Hair Shadow Screen Space", "Hair Shadow Caster", "Hair Shadow Width"))
        if not on("see through"):
            sta = b.group("GI Stencil AOV", Stencil__Source=I("Stencil Source"), Eye__Mask=I("Eye Mask"))
    if on("veil eyes") and sta is not None:
        b.new_frame("9d Veil Eyes", rows=2, color=(0.15, 0.2, 0.25), colw=300)
        b.group("GI Veil Eyes", Stencil=sta.outputs["Stencil"])
    if on("weapon"):
        b.new_frame("9e Weapon glow (Weapon_Effects_Uber): emission ADD, pattern / dissolve, skill fresnel, added after "
                    "the lights like the game's G-buffer emission", rows=3, color=(0.25, 0.2, 0.12), colw=300)
        wg = b.group("GI Weapon")
        feed(wg, ("Weapon Maps", "Weapon Mask") + WEAPON_FEAT + tuple(n for n, t, d in WEAPON))
        b.put(wg.inputs["Main Alpha"], TX["Main Alpha"])
        b.link(normal, wg.inputs["Normal"])
        emits.append(wg.outputs["Emission"])
        keeps.append((wg.outputs["Keep"], "weapon dissolve cut"))
    if on("weapon fire"):
        fg = b.group("GI Weapon Fire")
        feed(fg, ("Weapon Fire", "Fire Maps") + tuple(n for n, t, d in FIRE))
        b.put(fg.inputs["Main Alpha"], TX["Main Alpha"])
        emits.append(fg.outputs["Emission"])
    if on("weapon star"):
        wsg = b.group("GI Weapon Star")
        feed(wsg, ("Weapon Star", "Star Maps") + tuple(n for n, t, d in STAR))
        emits.append(wsg.outputs["Emission"])
    if on("weapon mosaic"):
        msg = b.group("GI Weapon Mosaic")
        feed(msg, ("Weapon Mosaic", "Mosaic Maps") + tuple(n for n, t, d in MOSAIC))
        emits.append(msg.outputs["Emission"])
    if on("fresnel noise"):
        b.new_frame("9f Fresnel noise (FresnelNoise): noisy edge glow added after the lights", rows=3, color=(0.25, 0.2, 0.12),
                    colw=300)
        fng = b.group("GI Fresnel Noise")
        feed(fng, ("Fresnel Noise", "Fresnel Noise Maps") + tuple(n for n, t, d in FNOISE))
        emits.append(fng.outputs["Emission"])
    if on("status dissolve"):
        emits.append(sdg.outputs["Emission"])
    if slg is not None:
        emits.append(slg.outputs["Emission"])
    if plg is not None:
        emits.append(plg.outputs["Emission"])
    if len(keeps) > N_KEEP or len(emits) > N_EMIT:
        raise RuntimeError("%s: GI Output takes %d keeps / %d emissions" % (name, N_KEEP, N_EMIT))
    b.new_frame("9 Output (GI Output): light sum, cut-outs (alpha clip, eye mask, alpha blend, stage keeps), custom and stage "
                "emission after the lights", rows=2, color=(0.2, 0.22, 0.12), colw=300)
    og_ = b.group("GI Output", Diffuse__Light=cb.outputs["Diffuse Light"], Main__Alpha=TX["Main Alpha"])
    feed(og_, ("Alpha Clip", "Main Tex Alpha Cutoff", "Alpha Blend", "Main Tex Transparent Alpha", "Custom Emission",
               "Custom Emission Map", "Custom Emission Mask", "Custom Emission Color", "Custom Emission Strength")
         + (("Use Eye Mask", "Eye Mask") if on("eye mask") else ()))
    for k, (kv, label) in enumerate(keeps):
        b.put(og_.inputs["Keep %d" % (k + 1)], kv)
    for k, ev in enumerate(emits):
        b.put(og_.inputs["Emission %d" % (k + 1)], ev)
    mix = og_
    sh_out = og_.outputs["Shader"]
    if on("outline shell"):
        b.new_frame("10 Outline shell drawn by this same material (see-through hair): one Blended material with overlap "
                    "off draws only its front-most surface, so the strand hides the shell behind it like the game's depth "
                    "test; shell faces carry gi_outline_normal", rows=6, color=(0.15, 0.2, 0.25), colw=300)
        og = b.group("GI Outline", "GI Outline (shell faces)")
        b.put(og.inputs["Mark Outline"], 0.0)
        b.put(og.inputs["Main Tex"], TX["Main Tex"])
        b.put(og.inputs["LightMap Alpha"], TX["LightMap Alpha"])
        for n, t, d in OUTLINE:
            if n in og.inputs:
                b.put(og.inputs[n], I("Shell " + n))
        sm = b.group("GI Outline Shell Mix", "surface or shell")
        b.link(mix.outputs[0], sm.inputs["Shader"])
        b.link(og.outputs["Shader"], sm.inputs["Outline Shader"])
        b.link(og.outputs["Displacement"], sm.inputs["Outline Displacement"])
        sh_out = b.switch("SHADER", I("Outline Shell"), mix.outputs[0], sm.outputs["Shader"], "Outline Shell")
        disp = b.switch("VECTOR", I("Outline Shell"), (0.0, 0.0, 0.0), sm.outputs["Displacement"], "Outline Shell displacement")
        b.link(disp, go.inputs["Displacement"])
    b.link(sh_out, go.inputs["Shader"])
    loose_barrier(g, b)
    finish(g, go, b, barrier=False)


OUTLINE = [("Outline Width", "FLOAT", 0.03), ("Max Outline Z Offset", "FLOAT", 1.0),
           ("Outline Offset Block B", "FLOAT", 0.0), ("Outline Vertex Color Passthrough", "FLOAT", 0.0),
           ("Outline Width Adjust Zs", "VECTOR", (0.01, 2.0, 6.0)),
           ("Outline Width Adjust Scales", "VECTOR", (0.105, 0.245, 0.6)), ("Use Face Map Width", "FLOAT", 0.0)]
for _k in range(1, 6):
    OUTLINE += [("Outline Color %d" % _k, "RGBA", (0.0, 0.0, 0.0, 1.0)), ("Color %d" % _k, "RGBA", (1.0, 1.0, 1.0, 1.0)),
                ("Outline Intensity %d" % _k, "FLOAT", 0.0)]
for _k in range(2, 6):
    OUTLINE += [("Use Material %d" % _k, "FLOAT", 0.0)]
OUTLINE += [("Outline Hit Add", "RGBA", (0.0, 0.0, 0.0, 1.0)), ("Outline Dissolve", "BOOLEAN", False),
            ("Death Noise", "RGBA", (1.0, 1.0, 1.0, 1.0)), ("Death Dissolve Value", "FLOAT", 0.0), ("Death Mode", "INT", 0),
            ("Death Edge Width", "FLOAT", 0.9), ("Death Edge Color", "RGBA", (0.0, 0.0, 0.0, 1.0)),
            ("Death Base Color", "RGBA", (0.0, 0.0, 0.0, 1.0)), ("Death Outline Double", "BOOLEAN", False),
            ("Death Live", "BOOLEAN", False),
            ("Mag Force Outline", "BOOLEAN", False), ("Mag Force Outline Color", "RGBA", (1.0, 1.0, 1.0, 1.0)),
            ("Mag Blend Outline", "BOOLEAN", False)] + DIRMASK + LOCALDIR
OUTLINE += [("Outline Mask IDs", "BOOLEAN", False), ("Outline Mask", "RGBA", (0.0, 0.0, 0.0, 1.0)), ("Outline Mask Alpha", "FLOAT", 0.0),
            ("Outline Mask Order", "INT", 0), ("Outline Mask Override", "BOOLEAN", False), ("Outline Mask Override Channel", "INT", 0),
            ("Outline Mask No Tint", "BOOLEAN", False), ("Outline No Intensity", "BOOLEAN", False),
            ("Outline Emission Strength", "FLOAT", 0.0), ("Outline Color Adjust", "BOOLEAN", False),
            ("Outline Adjust Color", "RGBA", (1.0, 1.0, 1.0, 1.0)), ("Outline Color Channel", "INT", 0),
            ("Outline Width Adjust", "BOOLEAN", False), ("Outline Width Adjust Value", "FLOAT", 1.0), ("Outline Width Channel", "INT", 0)]
OUTLINE += [("Outline Gradient Ramp", "BOOLEAN", False), ("Outline Ramp Invert", "BOOLEAN", False),
            ("Outline Ramp Clamp", "VECTOR", (0.0, 1.0, 0.0)), ("Outline Ramp Intensity", "FLOAT", 1.0),
            ("Outline Crack", "BOOLEAN", False), ("Outline Crack Color", "RGBA", (1.0, 1.0, 1.0, 1.0)),
            ("Outline Crack Mask", "RGBA", (0.0, 0.0, 0.0, 1.0)), ("Outline Crack Mask Alpha", "FLOAT", 0.0),
            ("Outline Crack Channel", "INT", 0), ("Outline Crack Offset", "FLOAT", 0.0), ("Outline Crack Softness", "FLOAT", 1.0)]


OUTLINE_STAGE_SOCKS = {
    "face map": ("Face Map", "Use Face Map Width"),
    "hit": ("Outline Hit Add",),
    "emission": ("Outline No Intensity", "Outline Emission Strength", "Outline Color Adjust", "Outline Adjust Color",
                 "Outline Color Channel", "Outline Width Adjust", "Outline Width Adjust Value", "Outline Width Channel"),
    "mask ids": ("Outline Mask IDs", "Outline Mask", "Outline Mask Alpha", "Outline Mask Order", "Outline Mask Override",
                 "Outline Mask Override Channel", "Outline Mask No Tint"),
    "death": ("Outline Dissolve", "Death Noise", "Death Dissolve Value", "Death Mode", "Death Edge Width", "Death Edge Color",
              "Death Base Color", "Death Outline Double", "Death Live"),
    "mag force": ("Mag Force Outline", "Mag Force Outline Color", "Mag Blend Outline") + tuple(n for n, t, d in DIRMASK + LOCALDIR),
    "status": tuple(n for n, t, d in STATUS_OUTLINE_SOCKS),
    "hand": ("Main Alpha", "Hand Effect", "Hand Effect Maps") + tuple(n for n, t, d in UHAND),
    "cutoff mask": ("Cutoff Mask Maps",) + tuple(n for n, t, d in CUTMASK),
    "status dissolve": ("Status Dissolve", "Status Dissolve Maps") + tuple(n for n, t, d in SDISS),
    "ramp": ("Main Alpha", "Outline Ramp Maps", "Outline Gradient Ramp", "Outline Ramp Invert", "Outline Ramp Clamp",
             "Outline Ramp Intensity", "Outline Crack", "Outline Crack Color", "Outline Crack Mask", "Outline Crack Mask Alpha",
             "Outline Crack Channel", "Outline Crack Offset", "Outline Crack Softness"),
}
OUTLINE_DEFAULTS = {n: d for n, t, d in OUTLINE + list(STATUS_OUTLINE_SOCKS)}


def srgb_byte(b, lin, label=None):
    lo = b.m("MULTIPLY", lin, 12.92)
    hi = b.m("SUBTRACT", b.m("MULTIPLY", b.m("POWER", b.m("MAXIMUM", lin, 0.0), 0.41666667), 1.055), 0.055)
    return b.mixf(b.m("GREATER_THAN", lin, 0.0031308), lo, hi, label=label)


def vertex_byte_channel(b, vc, ch):
    r, gg, bb = b.sep(vc.outputs["Color"], "vertex colour")
    raw = b.xyz(srgb_byte(b, r, "R byte"), srgb_byte(b, gg, "G byte"), srgb_byte(b, bb, "B byte"), "raw bytes")
    return channel(b, raw, vc.outputs["Alpha"], ch)


OUTLINE_HULL = ("Outline Width", "Max Outline Z Offset", "Outline Offset Block B", "Outline Width Adjust Zs",
                "Outline Width Adjust Scales", "Use Face Map Width", "Outline Width Adjust", "Outline Width Adjust Value",
                "Outline Width Channel")


def outline_hull_group():
    g, gi, go, b = start("GI Outline Hull")
    sock(g, "Face Map", IN, CL)
    for n, t, d in OUTLINE:
        if n in OUTLINE_HULL:
            sock(g, n, IN, SOCK[t], d)
    sock(g, "Displacement", OUT, V)
    sock(g, "Normal", OUT, V)
    G = gi.outputs
    b.new_frame("Outline Normal", rows=4, color=(0.15, 0.2, 0.25))
    an = b.attr("gi_outline_normal", "GEOMETRY", "gi_outline_normal (GI Outline modifier)")
    nt = b.new("ShaderNodeVectorTransform", "object -> world", vector_type="NORMAL", convert_from="OBJECT",
               convert_to="WORLD")
    b.put(nt.inputs["Vector"], an.outputs["Vector"])
    n = b.v("NORMALIZE", nt.outputs[0])
    b.new_frame("Screen Direction", rows=5, color=(0.15, 0.2, 0.25))
    fw = b.new("ShaderNodeVectorTransform", "Camera forward (world)", vector_type="VECTOR", convert_from="CAMERA",
               convert_to="WORLD")
    b.put(fw.inputs["Vector"], (0.0, 0.0, 1.0))
    f = b.v("NORMALIZE", fw.outputs[0])
    raw = b.v("SUBTRACT", n, b.v("SCALE", f, scale=b.v("DOT_PRODUCT", n, f)), label="view-plane normal")
    d2 = b.v("SCALE", raw, scale=b.m("INVERSE_SQRT", b.m("ADD", b.v("DOT_PRODUCT", raw, raw), 0.0001)),
             label="normalize(xy, 0.01).xy")
    b.new_frame("Game Depth", rows=6, color=(0.25, 0.2, 0.12))
    cam = b.new("ShaderNodeCameraData")
    tanv = b.attr("gi_outline_tan", label="tan(fov/2) (addon viewport sync)").outputs["Factor"]
    dp = b.m("MULTIPLY", b.m("MULTIPLY", cam.outputs["View Z Depth"], tanv), 2.414, label="perspective depth")
    orth = b.attr("gi_outline_ortho", label="ortho view").outputs["Factor"]
    do = b.m("MULTIPLY", b.attr("gi_outline_ortho_h", label="ortho half height (m)").outputs["Factor"], 2.414)
    d = b.mixf(orth, dp, do, label="depth")
    b.new_frame("Width Scale", rows=8, color=(0.25, 0.2, 0.12), colw=260)
    zx, zy, zz = b.sepxyz(G["Outline Width Adjust Zs"])
    sx, sy, sz = b.sepxyz(G["Outline Width Adjust Scales"])
    lo = b.m("LESS_THAN", d, zy)
    z0 = b.mixf(lo, zy, zx)
    z1 = b.mixf(lo, zz, zy)
    s0 = b.mixf(lo, sy, sx)
    s1 = b.mixf(lo, sz, sy)
    t = b.sat(b.m("DIVIDE", b.m("SUBTRACT", d, z0), b.m("MAXIMUM", b.m("SUBTRACT", z1, z0), 0.001)))
    sc = b.mixf(t, s0, s1, label="width scale")
    b.new_frame("Vertex Colour", rows=6, color=(0.22, 0.15, 0.2))
    vc = b.new("ShaderNodeVertexColor", "Vertex colour Col", layer_name="Col")
    _, _, cb = b.sep(vc.outputs["Color"])
    va = vc.outputs["Alpha"]
    bb = srgb_byte(b, cb, "B byte")
    uv0 = b.new("ShaderNodeUVMap", "UV0", uv_map="UV0")
    fm = b.evaluate(G["Face Map"], [("UV", "VECTOR", uv0.outputs["UV"])], [("Color", "RGBA"), ("Alpha", "FLOAT")],
                    "Face map (width mask)")
    fmb = b.sep(fm["Color"], "face map B")[2]
    fmask = b.mixf(G["Use Face Map Width"], 1.0, fmb, "face map width")
    b.new_frame("Offset", rows=9, color=(0.25, 0.15, 0.12), colw=260)
    corr = b.attr("gi_outline_correction", label="_OutlineCorrectionWidth (game 1.43)").outputs["Factor"]
    usr = b.attr("gi_outline_scale", label="addon outline width (1 = game)").outputs["Factor"]
    w = b.m("MULTIPLY", b.m("MULTIPLY", sc, G["Outline Width"]), b.m("MULTIPLY", corr, usr))
    w = b.m("MULTIPLY", b.m("MULTIPLY", w, va), b.m("MULTIPLY", fmask, 0.41425), label="view-space width (m)")
    wa = b.mixf(vertex_byte_channel(b, vc, G["Outline Width Channel"]), 1.0, G["Outline Width Adjust Value"], "width by vertex")
    w = b.m("MULTIPLY", w, b.switch("FLOAT", G["Outline Width Adjust"], 1.0, wa, "Outline Width Adjust"))
    k = b.mixf(b.m("LESS_THAN", G["Outline Offset Block B"], 0.5), 1.0, b.m("SUBTRACT", bb, 0.5), "push factor")
    push = b.m("MULTIPLY", b.m("MULTIPLY", G["Max Outline Z Offset"], 0.01), k, label="push (m)")
    cp = b.new("ShaderNodeVectorTransform", "Camera position (world)", vector_type="POINT", convert_from="CAMERA",
               convert_to="WORLD")
    b.put(cp.inputs["Vector"], (0.0, 0.0, 0.0))
    geo = b.new("ShaderNodeNewGeometry")
    ray = b.mixv(orth, b.v("NORMALIZE", b.v("SUBTRACT", geo.outputs["Position"], cp.outputs[0])), f,
                 label="view ray (ortho: camera forward)")
    b.new_frame("Depth Bias: 2 px constant + 4 px x slope, so a shell with no width or push never ties with its own surface",
                rows=7, color=(0.15, 0.2, 0.25))
    nv = b.m("MAXIMUM", b.m("ABSOLUTE", b.v("DOT_PRODUCT", n, ray)), 0.7071, label="|N.V|")
    tn = b.m("DIVIDE", b.m("SQRT", b.m("MAXIMUM", b.m("SUBTRACT", 1.0, b.m("MULTIPLY", nv, nv)), 0.0)), nv, label="slope tan")
    pix = b.mixf(orth, b.m("MULTIPLY", cam.outputs["View Z Depth"], tanv), b.attr("gi_outline_ortho_h", label="ortho h").outputs["Factor"],
                 label="half view height")
    pix = b.m("DIVIDE", b.m("MULTIPLY", pix, 2.0), 1080.0, label="pixel size (m)")
    bias = b.m("MULTIPLY", pix, b.m("MULTIPLY_ADD", tn, 4.0, 2.0), label="bias 2 + slope 4 (m)")
    push = b.m("ADD", push, bias, label="push + bias")
    off = b.v("ADD", b.v("SCALE", d2, scale=w), b.v("SCALE", ray, scale=push))
    vd = b.new("ShaderNodeVectorDisplacement", space="WORLD")
    b.put(vd.inputs["Vector"], off)
    b.put(vd.inputs["Midlevel"], 0.0)
    b.put(vd.inputs["Scale"], 1.0)
    b.link(vd.outputs[0], go.inputs["Displacement"])
    b.link(n, go.inputs["Normal"])
    finish(g, go, b)


def outline_color_group():
    g, gi, go, b = start("GI Outline Color")
    sock(g, "Main Tex", IN, C, (0.8, 0.8, 0.8))
    sock(g, "LightMap Alpha", IN, F, 0.0)
    sock(g, "Normal", IN, V)
    sock(g, "Hide Back Surface", IN, BO, False)
    sock(g, "Main Alpha", IN, F, 0.0)
    sock(g, "Outline Ramp Maps", IN, CL)
    for n_, t, d in OUTLINE:
        if n_ not in OUTLINE_HULL:
            sock(g, n_, IN, SOCK[t], d)
    for n_, t, d in STATUS_OUTLINE_SOCKS:
        sock(g, n_, IN, SOCK[t], d)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("Inputs", rows=3, color=(0.2, 0.2, 0.2))
    vc = b.new("ShaderNodeVertexColor", "Vertex colour Col", layer_name="Col")
    geo = b.new("ShaderNodeNewGeometry")
    n = G["Normal"]
    b.new_frame("Colour per ID", rows=9, color=(0.25, 0.2, 0.15), colw=260)
    P = {"Use Material %d" % k2: G["Use Material %d" % k2] for k2 in range(2, 6)}
    ids = material_id(b, G["LightMap Alpha"], P)
    idx = b.m("SUBTRACT", ids, 1.0, label="index 0..4")
    oc = b.index_switch("RGBA", idx, [b.v("MULTIPLY", G["Outline Color %d" % k2], G["Color %d" % k2])
                                      for k2 in range(1, 6)], "outline colour x _Color")
    it = b.index_switch("FLOAT", idx, [G["Outline Intensity %d" % k2] for k2 in range(1, 6)], "_OutLineIntensity")
    anyid = b.m("GREATER_THAN", b.m("ADD", b.m("ADD", G["Use Material 2"], G["Use Material 3"]),
                                    b.m("ADD", G["Use Material 4"], G["Use Material 5"])), 0.0)
    plain = b.mixc(G["Outline Vertex Color Passthrough"], G["Outline Color 1"], vc.outputs["Color"], "no IDs")
    base = b.mixc(anyid, plain, oc, "IDs on")
    inten = b.mixf(anyid, G["Outline Intensity 1"], it)
    b.new_frame("Material mask IDs (MosterSlime outline): soft chain of outline colour and intensity by the mask weights, x the "
                "chained _Color red channel; Not Use Tint: plain outline colour", rows=9, color=(0.15, 0.2, 0.25), colw=260)
    mwg = b.group("GI Mask Weights", "mask weights", On=G["Outline Mask IDs"], Material__Mask=G["Outline Mask"],
                  Material__Mask__Alpha=G["Outline Mask Alpha"], Mask__Channel__Order=G["Outline Mask Order"],
                  Mask__Override=G["Outline Mask Override"], Mask__Override__Channel=G["Outline Mask Override Channel"])
    for k2 in range(2, 6):
        b.link(G["Use Material %d" % k2], mwg.inputs["Use Material %d" % k2])
    moc, mit, mcr = G["Outline Color 1"], G["Outline Intensity 1"], b.sep(G["Color 1"])[0]
    for k2 in range(2, 6):
        wk = mwg.outputs["Mask %d" % k2]
        moc = b.mixc(wk, moc, G["Outline Color %d" % k2], "mask colour %d" % k2)
        mit = b.mixf(wk, mit, G["Outline Intensity %d" % k2], "mask intensity %d" % k2)
        mcr = b.mixf(wk, mcr, b.sep(G["Color %d" % k2])[0], "mask tint %d" % k2)
    base = b.switch("RGBA", G["Outline Mask IDs"], base, moc, "Outline Mask IDs")
    inten = b.switch("FLOAT", G["Outline Mask IDs"], inten, mit, "Outline Mask IDs")
    b.new_frame("Gradient ramp outline (ENABLE_GRADIENT_RAMP): colour = ramp(clamp(UV3 v or 1 - v), .5) x intensity; crack: "
                "lerp to the crack outline colour by sat((mask + offset) / softness) x (1 - main alpha)", rows=8,
                color=(0.22, 0.15, 0.2), colw=260)
    rv = b.sepxyz(b.new("ShaderNodeUVMap", "UV3", uv_map="UV3").outputs["UV"])[1]
    rv = b.switch("FLOAT", G["Mag Blend Outline"], rv, local_dir_mask(b, G["Local Dir Mask"], G["Local Dir Mask Dir"],
                                                                      G["Local Dir Mask Range"], G["Local Dir Mask Fade"]),
                  "Mag Blend Outline")
    rv = b.switch("FLOAT", G["Outline Ramp Invert"], rv, b.m("SUBTRACT", 1.0, rv), "Outline Ramp Invert")
    rlo, rhi, _ = b.sepxyz(G["Outline Ramp Clamp"])
    rv = b.m("MINIMUM", b.m("MAXIMUM", rv, rlo), rhi, label="ramp clamp")
    rmp = b.evaluate(G["Outline Ramp Maps"], [("Ramp UV", "VECTOR", b.xyz(rv, 0.5, 0.0))], [("Ramp", "RGBA")], "outline ramp")
    base = b.switch("RGBA", G["Outline Gradient Ramp"], base, b.v("SCALE", rmp["Ramp"], scale=G["Outline Ramp Intensity"]),
                    "Outline Gradient Ramp")
    cm = b.m("ADD", channel(b, G["Outline Crack Mask"], G["Outline Crack Mask Alpha"], G["Outline Crack Channel"]),
             G["Outline Crack Offset"], label="crack mask")
    cw = b.m("MULTIPLY", b.sat(b.m("DIVIDE", cm, G["Outline Crack Softness"])), b.m("SUBTRACT", 1.0, G["Main Alpha"]),
             label="crack weight")
    base = b.switch("RGBA", G["Outline Crack"], base, b.mixc(cw, base, G["Outline Crack Color"], "crack outline"), "Outline Crack")
    b.new_frame("Mag force outline lerp(colour, outline colour, direction mask); Monster Die: edge ? edge colour : 2 x colour "
                "(Effect_MonsterDie), lerp(base colour, ., burnt), or colour x burnt (MonsterDeath)", rows=9,
                color=(0.22, 0.15, 0.2), colw=260)
    dm = dir_mask(b, G["Direction Mask"], G["Direction Mask UV"], G["Direction Mask Dir"], G["Direction Mask Range"],
                  G["Direction Mask Fade"])
    base = b.switch("RGBA", G["Mag Force Outline"], base, b.mixc(dm, base, G["Mag Force Outline Color"], "mag force outline"),
                    "Mag Force Outline")
    base = b.switch("RGBA", G["Mag Blend Outline"], base, b.v("SCALE", base, scale=dm), "Mag Blend Outline")
    dn = b.sep(G["Death Noise"])[0]
    dv = b.switch("FLOAT", G["Death Live"], G["Death Dissolve Value"],
                  b.m("MULTIPLY", G["Death Dissolve Value"], b.m("ADD", b.attr("gi_fx_status_delta", "OBJECT").outputs["Fac"], 1.0),
                      label="x live Strength"), "Death Live")
    v152 = b.m("MULTIPLY", dv, 1.52)
    burnt = b.m("GREATER_THAN", dn, v152, label="burnt b")
    edge = b.m("SUBTRACT", 1.0, b.m("LESS_THAN", b.m("MULTIPLY", G["Death Edge Width"], b.m("MULTIPLY", dv, 2.0)), dn), label="edge")
    die = b.m("MULTIPLY", b.m("COMPARE", G["Death Mode"], 1.0, 0.1), b.switch("FLOAT", G["Outline Dissolve"], 0.0, 1.0, "dissolve on"))
    dbl = b.mixc(b.switch("FLOAT", G["Death Outline Double"], 0.0, die, "Death Outline Double"), base,
                 b.mixc(burnt, G["Death Base Color"], b.mixc(edge, b.v("SCALE", base, scale=2.0), G["Death Edge Color"], "edge"),
                        "burnt"), "Effect_MonsterDie rule")
    b.new_frame("Status effect outline (Effect_Forzen / Effect_Petrifaction OUTLINE pass): colour lerps to the status colour by "
                "intensity x live Strength; hidden while that is above the hide level (frozen 0.2)", rows=6,
                color=(0.15, 0.2, 0.28), colw=260)
    si = b.sat(b.m("MULTIPLY", G["Status Outline Intensity"],
                   b.m("ADD", b.attr("gi_fx_status_delta", "OBJECT").outputs["Fac"], 1.0), label="status intensity"))
    dbl = b.switch("RGBA", G["Status Outline"], dbl, b.mixc(si, dbl, G["Status Outline Color"], "status colour"), "Status Outline")
    shide = b.switch("FLOAT", G["Status Outline"], 0.0, b.m("GREATER_THAN", si, G["Status Outline Hide"]), "status hide")
    col = b.mixc(inten, dbl, b.v("SCALE", G["Main Tex"], scale=0.2), "lerp to .2 albedo")
    col = b.switch("RGBA", G["Outline No Intensity"], col, dbl, "Outline No Intensity")
    col = b.switch("RGBA", G["Outline Mask IDs"], col, b.v("SCALE", col, scale=mcr), "mask x _Color.r")
    col = b.switch("RGBA", G["Outline Mask No Tint"], col, G["Outline Color 1"], "Outline Mask No Tint")
    b.new_frame("Monster_OutlineEmission: no .2-albedo lerp (above), colour lerp to the adjust colour by a raw vertex channel, "
                "C / max when max > 1", rows=8, color=(0.25, 0.15, 0.2), colw=260)
    cad =b.mixc(vertex_byte_channel(b, vc, G["Outline Color Channel"]), col, G["Outline Adjust Color"], "adjust colour")
    col = b.switch("RGBA", G["Outline Color Adjust"], col, cad, "Outline Color Adjust")
    cn = b.v("SCALE", col, scale=b.m("DIVIDE", 1.0, b.m("MAXIMUM", maxc(b, col), 1.0)), label="C / max")
    col = b.switch("RGBA", G["Outline No Intensity"], col, cn, "Outline No Intensity")
    legacy =b.m("MULTIPLY", die, b.switch("FLOAT", G["Death Outline Double"], 1.0, 0.0, "legacy"))
    col = b.mixc(legacy, col, b.v("SCALE", col, scale=burnt), "MonsterDeath x burnt")
    b.new_frame("Your Color", rows=4, color=(0.25, 0.2, 0.15), colw=260)
    ua = b.attr("gi_fx_outline_color", "OBJECT", "your outline color")
    um = b.attr("gi_fx_outline_mix", "OBJECT", "your color mix")
    col = b.mixc(um.outputs["Factor"], col, ua.outputs["Color"], "your outline color")
    col = b.v("ADD", col, G["Outline Hit Add"], label="+ flat hit colour (zero-normal rim)")
    b.new_frame("Deferred Pass", rows=7, color=(0.2, 0.22, 0.12), colw=260)
    inf = b.new("ShaderNodeLightInfo")
    ratio = light_attr(b, "gi_main_light_ratio", 0.3)
    tint = b.mixc(ratio, WHITE, inf.outputs["Color"], "lerp(1, light colour, ratio)")
    env = light_attr(b, "gi_env_intensity", 0.4)
    amb = b.attr("gi_ambient", "VIEW_LAYER")
    lit = b.v("ADD", b.v("MULTIPLY", col, tint), b.v("SCALE", b.v("MULTIPLY", col, amb.outputs["Color"]), scale=env))
    lit = b.mixc(G["Outline Emission Strength"], lit, col, "emission strength")
    acc = b.new("ShaderNodeLightAccumulation")
    b.link(lit, acc.inputs["Diffuse Light"])
    b.put(acc.inputs["Diffuse Color"], WHITE)
    b.put(acc.inputs["Glossy Color"], WHITE)
    b.new_frame("Hide Back Surface", rows=6, color=(0.22, 0.15, 0.2), colw=260)
    nv = b.v("DOT_PRODUCT", n, geo.outputs["Incoming"], label="N.V (smoothed outline normal)")
    keep = b.switch("FLOAT", G["Hide Back Surface"], 1.0, b.m("GREATER_THAN", nv, -0.4), "Hide Back Surface")
    th = b.m("MULTIPLY_ADD", dv, 1.2, -0.1, label="threshold")
    dk = b.m("SUBTRACT", 1.0, b.m("LESS_THAN", dn, th))
    dk = b.index_switch("FLOAT", G["Death Mode"], [dk, b.m("GREATER_THAN", dn, b.m("SUBTRACT", v152, 0.76)), dk], "Death Mode keep")
    keep = b.m("MULTIPLY", keep, b.switch("FLOAT", G["Outline Dissolve"], 1.0, dk, "Outline Dissolve"))
    keep = b.m("MULTIPLY", keep, b.m("SUBTRACT", 1.0, shide), label="status keep")
    tr = b.new("ShaderNodeBsdfTransparent")
    mx = b.new("ShaderNodeMixShader")
    b.put(mx.inputs[0], keep)
    b.link(tr.outputs[0], mx.inputs[1])
    b.link(acc.outputs[0], mx.inputs[2])
    b.link(mx.outputs[0], go.inputs["Shader"])
    finish(g, go, b)


def outline_shell_mix_group():
    g, gi, go, b = start("GI Outline Shell Mix")
    sock(g, "Shader", IN, S)
    sock(g, "Outline Shader", IN, S)
    sock(g, "Outline Displacement", IN, V)
    sock(g, "Shader", OUT, S)
    sock(g, "Displacement", OUT, V)
    G = gi.outputs
    b.new_frame("Shell faces (gi_outline_normal) draw the outline, alpha .99 marks them for the rim", rows=6,
                color=(0.15, 0.2, 0.25))
    an = b.attr("gi_outline_normal", "GEOMETRY", "gi_outline_normal (shell faces only)")
    shell = b.m("GREATER_THAN", b.v("LENGTH", an.outputs["Vector"]), 0.5, label="shell face")
    tag = b.new("ShaderNodeMixShader", "alpha .99 = outline mark for the rim")
    b.put(tag.inputs[0], 0.99)
    b.link(b.new("ShaderNodeBsdfTransparent").outputs[0], tag.inputs[1])
    b.link(G["Outline Shader"], tag.inputs[2])
    smix = b.new("ShaderNodeMixShader", "surface or shell")
    b.put(smix.inputs[0], shell)
    b.link(G["Shader"], smix.inputs[1])
    b.link(tag.outputs[0], smix.inputs[2])
    b.link(smix.outputs[0], go.inputs["Shader"])
    b.link(b.v("SCALE", G["Outline Displacement"], scale=shell, label="shell faces only"), go.inputs["Displacement"])
    finish(g, go, b)


def hand_cut_group():
    g, gi, go, b = start("GI Hand Effect Cut")
    sock(g, "Shader", IN, S)
    sock(g, "Keep", IN, F, 1.0, None, 0.0, 1.0)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("Hand effect cut: transparent where the blade cut removes the outline", rows=3, color=(0.25, 0.12, 0.12))
    cut = b.new("ShaderNodeMixShader", "hand effect cut")
    b.link(G["Keep"], cut.inputs[0])
    b.link(b.new("ShaderNodeBsdfTransparent").outputs[0], cut.inputs[1])
    b.link(G["Shader"], cut.inputs[2])
    b.link(cut.outputs[0], go.inputs["Shader"])
    finish(g, go, b)


def outline_aov_group():
    g, gi, go, b = start("GI Outline AOV")
    sock(g, "Mark Outline", IN, F, 1.0, None, 0.0, 1.0)
    G = gi.outputs
    b.new_frame("Material ID 5 (game: no rim on outline pixels) as the AOV gi_outline, depth as gi_rim_z", rows=4,
                color=(0.15, 0.2, 0.25))
    aov = b.new("ShaderNodeOutputAOV", "AOV gi_outline")
    aov.aov_name = "gi_outline"
    b.link(G["Mark Outline"], aov.inputs["Value"])
    rz = b.new("ShaderNodeOutputAOV", "AOV gi_rim_z (1 / view depth)")
    rz.aov_name = "gi_rim_z"
    b.put(rz.inputs["Value"], b.m("DIVIDE", 1.0, b.new("ShaderNodeCameraData", "Camera").outputs["View Z Depth"],
                                  label="anti-aliased depth"))
    finish(g, go, b)


def outline_group(name="GI Outline", stages=()):
    drop = {n for s_, socks in OUTLINE_STAGE_SOCKS.items() if s_ not in stages for n in socks} - \
        {n for s_ in stages for n in OUTLINE_STAGE_SOCKS.get(s_, ())}
    g, gi, go, b = start(name)

    def add(n, typ, d=None, lo=None, hi=None):
        if n not in drop:
            sock(g, n, IN, typ, d, None, lo, hi)

    add("Main Tex", C, (0.8, 0.8, 0.8))
    add("LightMap Alpha", F, 0.0)
    add("Face Map", CL)
    add("Hide Back Surface", BO, False)
    add("Mark Outline", F, 1.0, 0.0, 1.0)
    for n, t, d in OUTLINE + list(STATUS_OUTLINE_SOCKS):
        add(n, SOCK[t], d)
    add("Main Alpha", F, 0.0)
    add("Hand Effect", BO, False)
    add("Hand Effect Maps", CL)
    add("Outline Ramp Maps", CL)
    for n, t, d in UHAND:
        add(n, SOCK[t], d)
    add("Cutoff Mask Maps", CL)
    for n, t, d in CUTMASK:
        add(n, SOCK[t], d)
    add("Status Dissolve", BO, False)
    add("Status Dissolve Maps", CL)
    for n, t, d in SDISS:
        add(n, SOCK[t], d)
    sock(g, "Shader", OUT, S)
    sock(g, "Displacement", OUT, V)
    G = gi.outputs
    b.new_frame("Hull", rows=2, color=(0.15, 0.2, 0.25))
    hull = b.group("GI Outline Hull")
    wire(b, hull, G)
    b.new_frame("Colour", rows=2, color=(0.25, 0.2, 0.15))
    col = b.group("GI Outline Color")
    b.link(hull.outputs["Normal"], col.inputs["Normal"])
    wire(b, col, G)
    for nd in (hull, col):
        for s_ in nd.inputs:
            if s_.name in drop and not s_.is_linked and s_.name in OUTLINE_DEFAULTS and hasattr(s_, "default_value"):
                s_.default_value = OUTLINE_DEFAULTS[s_.name]
    b.link(hull.outputs["Displacement"], go.inputs["Displacement"])
    shader = col.outputs["Shader"]
    if "hand" in stages:
        b.new_frame("Hand effect cut (OUTLINE pass of ENABLE_HAND_EFFECT_ON: same blade cut as the body)", rows=3,
                    color=(0.25, 0.12, 0.12))
        hk = b.group("GI Uber Hand Effect", "hand effect cut")
        wire(b, hk, G)
        keep = b.switch("FLOAT", G["Hand Effect"], 1.0, hk.outputs["Keep"], "Hand Effect")
        cut = b.group("GI Hand Effect Cut", "hand effect cut")
        b.link(shader, cut.inputs["Shader"])
        b.put(cut.inputs["Keep"], keep)
        shader = cut.outputs["Shader"]
    if "cutoff mask" in stages:
        b.new_frame("Cutoff mask cut (OUTLINE pass of ENABLE_MASK_TEX_ON: same mask cut as the body)", rows=3,
                    color=(0.22, 0.15, 0.2))
        mk = b.group("GI Cutoff Mask", "cutoff mask cut")
        wire(b, mk, G)
        cut = b.group("GI Hand Effect Cut", "cutoff mask cut")
        b.link(shader, cut.inputs["Shader"])
        b.put(cut.inputs["Keep"], mk.outputs["Keep"])
        shader = cut.outputs["Shader"]
    if "status dissolve" in stages:
        b.new_frame("Weapon dissolve status cut (same height sweep as the body)", rows=3, color=(0.2, 0.15, 0.25))
        sd = b.group("GI Status Dissolve", "weapon dissolve cut")
        wire(b, sd, G)
        cut = b.group("GI Hand Effect Cut", "weapon dissolve cut")
        b.link(shader, cut.inputs["Shader"])
        b.put(cut.inputs["Keep"], sd.outputs["Keep"])
        shader = cut.outputs["Shader"]
    b.link(shader, go.inputs["Shader"])
    b.new_frame("Outline AOVs", rows=2, color=(0.15, 0.2, 0.25))
    oa = b.group("GI Outline AOV", "outline AOVs")
    b.link(G["Mark Outline"], oa.inputs["Mark Outline"])
    value_barrier(g, b)
    finish(g, go, b)


def unlit_group():
    g, gi, go, b = start("GI Unlit")
    sock(g, "Color", IN, C, (0.8, 0.8, 0.8))
    sock(g, "Alpha", IN, F, 1.0)
    sock(g, "Transparent", IN, BO, False)
    pce = g.interface.new_panel("Custom emission (yours, added on top of the game's)", default_closed=True)
    sock(g, "Custom Emission", IN, BO, False, pce)
    sock(g, "Custom Emission Map", IN, C, (1.0, 1.0, 1.0), pce)
    sock(g, "Custom Emission Mask", IN, F, 1.0, pce, 0.0, 1.0)
    sock(g, "Custom Emission Color", IN, C, (1.0, 1.0, 1.0), pce)
    sock(g, "Custom Emission Strength", IN, F, 1.0, pce, 0.0, 100.0)
    sock(g, "Shader", OUT, S)
    G = gi.outputs
    b.new_frame("Unlit part (pupils, effects, transparent bits): own colour + custom emission", rows=4,
                color=(0.15, 0.2, 0.25), colw=300)
    cem = b.v("SCALE", b.v("MULTIPLY", G["Custom Emission Map"], G["Custom Emission Color"]),
              scale=b.m("MULTIPLY", G["Custom Emission Strength"], G["Custom Emission Mask"]), label="custom emission")
    cem = b.switch("RGBA", G["Custom Emission"], (0.0, 0.0, 0.0, 1.0), cem, "Custom Emission")
    em = b.new("ShaderNodeEmission")
    b.link(b.v("ADD", G["Color"], cem), em.inputs["Color"])
    tr = b.new("ShaderNodeBsdfTransparent")
    mix = b.new("ShaderNodeMixShader")
    b.put(mix.inputs[0], b.switch("FLOAT", G["Transparent"], 1.0, G["Alpha"], "Transparent"))
    b.link(tr.outputs[0], mix.inputs[1])
    b.link(em.outputs[0], mix.inputs[2])
    b.link(mix.outputs[0], go.inputs["Shader"])
    value_barrier(g, b)
    finish(g, go, b)


def nm(*ls):
    return tuple(n for l in ls for n, t, d in l)


def parts(names, spec):
    out = [[label, needs, toggles, []] for label, needs, toggles, pre in spec]
    rest = next((i for i, x in enumerate(spec) if not x[3]), 0)
    for n in names:
        k = next((i for i, x in enumerate(spec) if x[3] and n.startswith(x[3])), rest)
        out[k][3].append(n)
    return [tuple(x) for x in out]


def one(label, toggles, names, needs=()):
    return [(label, needs, toggles, names)]


LAVA_PARTS = (("Lava normal", "Normal", "Lava Normal"), ("Lava top", "Top", "Lava Top"), ("Lava bottom", "Bottom", "Lava Bottom"),
              ("Lava matcap", "Matcap", "Lava Matcap"), ("Lava height", "Height", "Lava Height Color"),
              ("Lava rim", "Rim", "Lava Rim"), ("Lava disturb", "Disturb", "Lava Disturb Mask"))


def lava_parts(pre, needs):
    return parts(tuple(pre + n for n, t, d in LAVA), tuple((l, needs, (tg,), (pre + k,)) for l, k, tg in LAVA_PARTS))


def fx_stage_layers():
    return {
        "core": one("Emission bloom", ("Emission Bloom",), nm(BLOOM)),
        "extras": one("Texture tint", ("Main Tex Coloring",), ("Main Tex Tint Color",))
        + one("Emission pulse", ("Emission Pulsing",), ("Pulse Frequency", "Pulse Min", "Pulse Max"))
        + parts(nm(LERP), (("Lerp ramps", (), ("Lerp Tex Ramp",), ()), ("Detail colours", (), ("Detail Color Mask",), ("Detail ",)))),
        "weapon": parts(nm(WEAPON), (("Weapon pattern", (), ("Weapon Effects",), ()),
                                     ("Weapon glow", (), ("Weapon Emission",), ("Emission ADD",)),
                                     ("Skill glow", (), ("Skill Emission",), ("Skill Emission",)),
                                     ("Weapon scan", (), ("Weapon Scan",), ("Scan ",)))),
        "music": one("Music", ("Weapon Music",), nm(MUSIC)),
        "weapon fire": one("Weapon fire", ("Weapon Fire",), nm(FIRE)),
        "weapon star": one("Weapon stars", ("Weapon Star",), nm(STAR)),
        "weapon mosaic": parts(nm(MOSAIC), (("Weapon mosaic", (), ("Weapon Mosaic",), ()),
                                            ("Mosaic lines", (), ("Weapon Mosaic",), ("Line ", "Mosaic Line")))),
        "weapon parallax": one("Weapon parallax", ("Weapon Parallax",), nm(PARALLAX)),
        "weapon lamp": parts(nm(LAMP), (("Lamp two colour", ("Weapon Lamp",), ("Lamp Two Color",), ()),
                                        ("Lamp fire light", ("Weapon Lamp",), ("Lamp Fire Light",),
                                         ("Lamp Noise", "Lamp Base", "Lamp Side", "Lamp Dir", "Lamp Mask Noise", "Lamp Matcap")))),
        "slime": parts(nm(SLIME), (("Slime flow", (), ("Slime Flow",), ()), ("Slime electric", (), ("Slime Electric",), ("Electric ",)),
                                   ("Slime ice", (), ("Slime Ice",), ("Ice ", "Bump ", "Has Cube", "Cube Map", "Pattern Color")))),
        "palette": one("Palette glow", ("Palette Emission",), nm(PALETTE)),
        "necalevia": one("Necalevia pattern", ("Necalevia Pattern",), nm(NECA)),
        "devourer": parts(nm(DEVOURER), (("Devourer stars", (), ("Devourer Stars",), ()), ("Bright line", (), ("Bright Line",), ("Bright ",)),
                                         ("Crystal", (), ("Crystal",), ("Crystal ",)))) + one("Hit rim", ("Hit Rim",), nm(HIT_RIM)),
        "eldritch": parts(nm(ELDRITCH), (("Eldritch glow", (), ("Eldritch Glow",), ()), ("Custom light", (), ("Custom Light",), ("Custom ",))))
        + one("Hit rim", ("Hit Rim",), nm(HIT_RIM)),
        "texture line": one("Texture line", ("Texture Line",), nm(TEXLINE)),
        "death": one("Death dissolve", ("Death Dissolve",), nm(DEATH)),
        "abyss": parts(nm(ABYSS), (("Abyss", ("Abyss",), (), ()), ("Abyss base", ("Abyss",), (), ("Abyss Base",)),
                                   ("Abyss detail", ("Abyss",), (), ("Abyss Detail",)), ("Abyss charge", ("Abyss",), (), ("Abyss Charge",)),
                                   ("Abyss height", ("Abyss",), (), ("Abyss Height", "Abyss Top", "Abyss Middle", "Abyss Bottom")),
                                   ("Abyss rim", ("Abyss",), (), ("Abyss Rim",)))),
        "cloak": one("Cloak flow", ("Cloak Flow",), nm(CLOAK)),
        "crystal": one("Crystal", CRYSTAL_FEAT, nm(CRYSTAL) + CRYSTAL_SHARED),
        "nbr": one("PBR shine", ("Nbr Specular",), nm(NBR)),
        "skirk": one("Star sky", ("Skirk Star",), nm(SKIRK)),
        "star cloth": parts(nm(STARCLOTH), (("Star cloth", (), ("Star Cloth",), ()),
                                            ("Block highlight", (), ("Star Cloth",), ("Block Light",)),
                                            ("Bright lines", (), ("Star Cloth",), ("Cloth Line",)))),
        "stockings": parts(nm(STOCKINGS), (("Stockings", (), ("Stockings",), ()),
                                           ("Stocking highlights", (), ("Stockings",), ("Stocking Spec", "Stocking Detail Spec")),
                                           ("Stocking gradient", (), ("Stockings",), ("Stocking Gradient",)))),
        "shining": parts(nm(SHINING), (("Glitter", (), ("Shining",), ()),) +
                         tuple(("Glitter layer %d" % _k, ("Shining",), ("Shining Layer %d On" % _k,), ("Shining Layer %d " % _k,))
                               for _k in range(1, 5))),
        "uber crystal": one("Crystal gems", ("Uber Crystal",), nm(UBERCRYSTAL)),
        "sdf crack": one("SDF crack", ("SDF Crack",), nm(SDFCRACK)),
        "fresnel noise": one("Fresnel noise", ("Fresnel Noise",), nm(FNOISE)),
        "v2 layer": one("V2 layer", ("Base V2", "Mask V2", "Mask V2 ID1"), nm(V2)),
        "yuv eye": one("YUV eye blend", ("YUV Eye",), nm(YUVEYE)),
        "depth eye": parts(nm(DEYE), (("Eye depth", (), ("Depth Eye",), ()),
                                      ("Eye streaks", ("Depth Eye",), ("Depth Eye Streaks On",), ("Depth Eye Streaks",)),
                                      ("Eye stars 1", ("Depth Eye",), ("Depth Eye Stars 1 On",), ("Depth Eye Stars 1 ",)),
                                      ("Eye stars 2", ("Depth Eye",), ("Depth Eye Stars 2 On",), ("Depth Eye Stars 2 ",)))),
        "skin tone": one("Skin tone", ("Skin Tone",), nm(SKINTONE)),
        "dissolve lerp": one("Dissolve lerp", ("Dissolve Lerp",), nm(DLERP)),
        "cutoff mask": one("Cutoff mask", ("Cutoff Mask",), nm(CUTMASK)),
        "track": one("Track", ("Track",), nm(TRACK)),
        "water animal": one("Water animal", ("Water Animal",), nm(WANIMAL)),
        "devourer simple": parts(nm(DSIMPLE), (("Devourer simple", (), ("Devourer Simple",), ("Simple ",)),
                                               ("Colour glitter", (), ("Color Glitter",), ("Glitter ", "Spark ", "Dots ")),
                                               ("Disturb noise", (), ("Disturb Noise",), ("Disturb ",)),
                                               ("Gold wave", (), ("Gold Wave",), ("Gold ",)),
                                               ("Distance tint", (), ("Distance Tint",), ("Distance Tint ", "Tint ")))) + one("Hit rim", ("Hit Rim",), nm(HIT_RIM)),
        "magnetic": one("Magnetic", ("Magnetic",), nm(MAGNETIC)),
        "tint blend": one("Effect blend (tint)", ("Tint Blend",), nm(TINT_BLEND)),
        "data stripe": [("Data stripes", (), ("Data Stripe",), tuple("Stripe " + n for n, t, d, k in DSTRIPE_SPEC)),
                        ("Data stripes 2", (), ("Data Stripe 2",), tuple("Stripe 2 " + n for n, t, d, k in DSTRIPE_SPEC))],
        "iridescence": parts(nm(IRI), (("Iridescence", (), ("Stripe Iridescence",), ()),
                                       ("Iridescent FX", (), ("Stripe Iridescence",), ("Iri FX", "Iri Sample", "Iri Facet", "Iri Noise",
                                                                                       "Iri Form", "Iri Hue", "Iri Saturation", "Iri Value",
                                                                                       "Iri Glow", "Iri Key", "Iri Tiling", "Iri Flow",
                                                                                       "Iri Distort", "Iri Ramp")),
                                       ("Iridescent view", (), ("Stripe Iridescence",), ("Iri View", "Iri Refract")))),
        "parallax v2": one("Universe layers", ("Parallax V2",), nm(PARV2)),
        "star twinkle": one("Star twinkle", ("Star Twinkle",), nm(TWINKLE)),
        "sparkle": one("Sparkle", ("Sparkle",), nm(SPARKLE)),
        "light flow": one("Light flow", ("Light Flow",), nm(LFLOW)),
        "mask ramp": parts(nm(MASKRAMP), (("Mask ramp", (), ("Metatron Mask Ramp",), ("Mask Ramp",)),
                                          ("Bone strip", (), ("Metatron Mask Ramp",), ("Bone Strip", "Bone Parallax", "Bone Height")),
                                          ("Bone lines", (), ("Metatron Mask Ramp",), ("Bone Line",)))),
        "sdf spec": one("Face SDF specular", ("SDF Spec",), nm(SDFSPEC)),
        "nightsoul": parts(nm(NSUI), (("Nightsoul", (), ("Nightsoul",), ()),
                                      ("Nightsoul outline glow", (), ("Nightsoul",), NSGLOW))),
        "noise flow": one("Noise flow", ("Noise Flow",), nm(NFLOW)),
        "fake point": one("Fake point light", ("Fake Point",), nm(SFAKE)),
        "uber hand": one("Hand effect", ("Hand Effect",), tuple(n for n in nm(UHAND) if n != "Hand UV Set")),
        "character style": parts(nm(SCSTYLE), (("Shadow style", (), ("Shadow Style",), ("Shadow ",)),
                                               ("Dissolve style", (), ("Dissolve Style",), ("Dissolve Style ",)))),
        "char dissolve": parts(nm(CDIS), (("Dissolve 2", (), ("Char Dissolve 2",), ("Char Dissolve 2 ",)),
                                          ("Dissolve", (), ("Char Dissolve",), ("Char Dissolve ", "Dissolve ")))),
        "mermaid": parts(nm(MERMAID), (("Mermaid tail", (), ("Mermaid",), ("Mermaid ",)),
                                       ("Gel bubbles", (), ("Mermaid Bubbles",), ("Gel ", "Bubbles Bypass")))),
        "metatron decal": parts(nm(DECAL), (("Decal", (), ("Metatron Decal",), ()),
                                            ("Decal mask", (), ("Metatron Decal",), ("Decal Mask",)))),
        "face decal": one("Face decal", ("Face Decal",), nm(FDECAL)),
        "shell fur": one("Shell fur", ("Shell Fur",), nm(SHELLF)),
        "effect": one("Effect stages", EFFECT_FEAT, nm(EFFECT)),
        "emission ramp": one("Emission ramp", ("Emission Ramp",), nm(ERAMP)),
        "mag force": parts(nm(MAGF), (("Mag lines", (), ("Mag Force",), ()), ("Direction mask", (), ("Mag Force",), ("Direction Mask",)))),
        "frozen": one("Frozen ice", ("Frozen",), nm(FROZEN)),
        "starflow": one("Starflow", ("Starflow",), nm(STARFLOW)),
        "color blend uv2": one("Colour blend", ("Color Blend UV2",), nm(CBUV2)),
        "lava": lava_parts("Lava Liquid ", ("Lava Lit",)),
        "granite": parts(nm(GRANITE), (("Granite", (), ("Granite",), ()), ("Granite noise", (), ("Granite",), ("Granite Noise",)),
                                       ("Granite detail", (), ("Granite",), ("Granite Detail",)),
                                       ("Granite flow", (), ("Granite",), ("Granite Flow",)),
                                       ("Granite base", (), ("Granite",), ("Granite Base",)))),
    }


def fx_group_layers():
    fade = ("Distance Fade", "Fade ")
    return {
        "GI Weapon SKK": parts(nm(SKK), (("SKK colour", (), (), ()),
                                         ("SKK screen", (), (), ("SKK Screen", "SKK Base Color", "SKK Lerp", "SKK Ramp", "SKK Overlay")),
                                         ("SKK glitter", (), (), ("SKK Glitter",)))),
        "GI Lava": lava_parts("", ()),
        "GI Hand Effect": parts(tuple(n for n in nm(HAND) if n not in ("Blend Mode", "Cull Front")),
                                (("Hand colours", (), (), ()), ("Hand lines", (), (), ("Tex ", "Mask ", "Top ", "Down ")))),
        "GI Skirk Trans": parts(nm(SKIRKTRANS), (("Colour", (), (), ()), ("Specular", (), (), ("Specular ",)),
                                                 ("Texture line", (), ("Texture Line",), ("Texture Line",)),
                                                 ("Fresnel line", (), ("Fresnel Outline",), ("Fresnel Outline", "Outlines ")))),
        "GI Glass": parts(tuple(x[0] for x in GLASS_SPEC if x[0] not in ("Blend Mode", "Cull Front")),
                          (("Colour", (), (), ()), ("Pattern", (), (), ("Pattern ",)), ("Dissolve", (), (), ("Dissolve ",)),
                           ("Glass specular", (), ("Glass Specular",), ("Glass Specular", "Specular ", "Detail ", "Thickness")))),
        "GI Wing": parts(tuple(x[0] for x in WING_SPEC if x[0] not in ("Blend Mode", "Cull Front")),
                         (("Colour", (), (), ()), ("Detail tint", (), ("Detail Tint",), ("Detail ",)), ("Cell noise", (), ("Cell Noise",), ("Cell ",)),
                          ("Reflection", (), ("Reflection",), ("Reflection", "Camera Blend")), ("Glint", (), ("Glint",), ("Glint",)),
                          ("Dots 2", (), ("Dots 2 On",), ("Dots 2 ",)), ("Dots", (), ("Dots On",), ("Dots ",)),
                          ("Lines", (), ("Lines On",), ("Lines ",)), ("Edge", (), ("Edge On",), ("Edge ",)),
                          ("Shining", (), ("Shining On",), ("Shining ",)), ("Emission", (), ("Emission On",), ("Emission ",)))),
        "GI Effigy Ice": one("Ice effigy", (), nm(EFFIGY_ICE)),
        "GI Effigy Fire": parts(nm(EFFIGY_FIRE), (("Fire effigy", (), (), ()), ("Vertex motion", (), (), ("Vertex ",)))),
        "GI Effigy Water": parts(nm(EFFIGY_WATER), (("Water effigy", (), (), ()), ("Vertex motion", (), (), ("Vertex ",)))),
        "GI Particle Dissolve": parts(nm(DISSOLVE), (("Colour", (), (), ()), ("Noise", (), (), ("Noise", "Use Noise")),
                                                     ("Base", (), (), ("Base ",)), ("Dissolve", (), (), ("Dissolve ",)),
                                                     ("Mask", (), (), ("Mask ", "Use Mask")), ("Distance fade", (), (), fade))),
        "GI UV Move": parts(nm(UVMOVE), (("Colour", (), (), ()), ("Noise", (), (), ("Noise", "Use Noise")), ("Base", (), (), ("Base ",)),
                                         ("Mask 2", (), (), ("Mask 2", "Use Mask 2")), ("Mask", (), (), ("Mask", "Use Mask")),
                                         ("Soft edge", (), (), ("Soft Edge",)), ("Distance fade", (), (), fade))),
        "GI Particle Fresnel": parts(nm(FRESNEL), (("Fresnel", (), (), ()), ("Normal map", (), ("Use Normal Map",), ("Normal ", "Use Normal")),
                                                   ("Pattern", (), ("Use Pattern",), ("Pattern ", "Glint", "Use Pattern")),
                                                   ("Grain", (), ("Use Grain",), ("Grain ", "Use Grain")),
                                                   ("Mask", (), ("Use Mask",), ("Mask ", "Use Mask")))),
        "GI Flame Ribbon": parts(nm(FLAMERIB), (("Colour", (), (), ()), ("Fire 2", (), (), ("Fire 2 ",)),
                                                 ("Fire noise", (), (), ("Fire Noise ",)), ("Fire", (), (), ("Fire ",)),
                                                 ("Ramp", (), (), ("Ramp ",)), ("Noise", (), (), ("Noise ",)),
                                                 ("Highlight", (), (), ("Highlight ",)), ("Dissolve", (), (), ("Dissolve ",)),
                                                 ("Mask 2", (), (), ("Mask 2 ",)), ("Mask", (), (), ("Mask ",)),
                                                 ("Edge blur", (), (), ("Edge Blur",)))),
        "GI Rain Coat": parts(nm(RAINCOAT), (("Colour", (), (), ()), ("Fresnel", (), (), ("Fresnel ",)),
                                           ("Music", (), (), ("Music ", "Detail ", "Pulse ")),
                                           ("Crystal", (), (), ("Crystal ",)))),
        "GI Particle Ramp": parts(nm(RAMP), (("Colour", (), (), ()), ("Noise", (), ("Use Noise",), ("Noise", "Use Noise")),
                                             ("Base", (), (), ("Base ", "Lerp Color", "Use Base Ramp")),
                                             ("Dissolve edge", (), ("Use Dissolve",), ("Dissolve ", "Direction", "Use Dissolve",
                                                                                         "Use Edge", "Vertex Alpha D")),
                                             ("Mask", (), ("Use Mask",), ("Mask ", "Use Mask")),
                                             ("Second mask", (), ("Use Second Mask",), ("Second Mask ", "Use Second Mask")),
                                             ("Fresnel", (), ("Use Fresnel",), ("Fresnel ", "Use Fresnel")),
                                             ("Depth fade", (), ("Depth Fade",), ("Depth Fade",)))),
    }


def short_labels(names):
    words = [n.split(" ") for n in names]
    k = 0
    while len(words) > 1 and all(len(w) > k + 1 and w[k] == words[0][k] for w in words):
        k += 1
    return [" ".join(w[k:]) for w in words]


def flat_vector(i):
    if not i.socket_type.startswith("NodeSocketVector"):
        return False
    d = tuple(i.default_value)
    return len(d) == 3 and d[2] == 0.0 and \
        i.name.endswith(("Scale", "Offset", "Speed")) and not any(k in i.name for k in ("Abyss", "Lava", "Transform"))


def record_layers(g, layers):
    items = {i.name: i for i in g.interface.items_tree if getattr(i, "item_type", "") == "SOCKET" and i.in_out == "INPUT"
             and not i.socket_type.startswith(("NodeSocketClosure", "NodeSocketBundle", "NodeSocketShader"))}
    ins = set(items)
    flat = {n for n, i in items.items() if flat_vector(i)}
    out = []
    for label, needs, toggles, names in layers:
        vals = [n for n in dict.fromkeys(names) if n in ins and n not in toggles and n not in needs]
        if not vals or any(t not in ins for t in needs) or (toggles and not any(t in ins for t in toggles)):
            continue
        out.append({"label": label, "needs": list(needs), "toggles": [t for t in toggles if t in ins],
                    "values": [[n, s, "vec2"] if n in flat else [n, s] for n, s in zip(vals, short_labels(vals))]})
    g["gs_layers"] = json.dumps(out)
    return len(out)


BASIC = (str, int, float, bool, type(None))


def _canon(v, fns):
    if isinstance(v, (set, frozenset)):
        return "{" + ",".join(sorted(_canon(x, fns) for x in v)) + "}"
    if isinstance(v, dict):
        return "{" + ",".join(_canon(k, fns) + ":" + _canon(x, fns) for k, x in v.items()) + "}"
    if isinstance(v, (list, tuple)):
        return "[" + ",".join(_canon(x, fns) for x in v) + "]"
    if hasattr(v, "__code__"):
        fns.append(v)
        return "fn:" + v.__name__
    if isinstance(v, BASIC):
        return repr(v)
    return type(v).__name__


def _code(co, h, fns):
    h.update(co.co_code)
    h.update(repr(co.co_names).encode())
    for c in co.co_consts:
        if hasattr(c, "co_code"):
            _code(c, h, fns)
        else:
            h.update(_canon(c, fns).encode())


def _names(co):
    out = set(co.co_names)
    for c in co.co_consts:
        if hasattr(c, "co_code"):
            out |= _names(c)
    return out


VOLATILE = frozenset(("CUR", "_SWAP", "BUILT_NOW", "ONLY", "FULL", "STAGE_BUILDERS", "SIGS"))


def src_sig(*roots):
    ns = globals()
    h = hashlib.sha1()
    seen = set()
    stack = list(roots)
    while stack:
        f = stack.pop()
        if id(f) in seen:
            continue
        seen.add(id(f))
        if isinstance(f, type):
            h.update(f.__name__.encode())
            for k in sorted(vars(f)):
                v = vars(f)[k]
                v = getattr(v, "__func__", v)
                if isinstance(v, property):
                    stack += [x for x in (v.fget, v.fset) if x]
                elif hasattr(v, "__code__"):
                    stack.append(v)
            continue
        fns = []
        h.update(f.__name__.encode())
        _code(f.__code__, h, fns)
        if f.__defaults__:
            h.update(_canon(f.__defaults__, fns).encode())
        for n in sorted(_names(f.__code__)):
            v = ns.get(n)
            if n in VOLATILE or v is None:
                continue
            if hasattr(v, "__code__") and getattr(v, "__globals__", None) is ns:
                stack.append(v)
            elif isinstance(v, type) and v.__module__ in ("gi_lib", "genshin", ns.get("__name__", "")):
                stack.append(v)
            elif isinstance(v, BASIC + (list, tuple, dict, set, frozenset)):
                h.update((n + "=" + _canon(v, fns)).encode())
        stack += [x for x in fns if getattr(x, "__globals__", None) is ns]
    return h.hexdigest()[:16]


def iface_sig(g):
    return hashlib.sha1(repr([(i.item_type, getattr(i, "in_out", ""), i.name, getattr(i, "socket_type", ""))
                              for i in g.interface.items_tree]).encode()).hexdigest()[:16]


def deps_of(g):
    return {n.node_tree.name: iface_sig(n.node_tree) for n in g.nodes if n.type == "GROUP" and n.node_tree is not None}


def deps_ok(g):
    try:
        deps = json.loads(g.get("gs_deps") or "")
    except ValueError:
        return False
    return all(n in bpy.data.node_groups and iface_sig(bpy.data.node_groups[n]) == s for n, s in deps.items())


def mark(g, key, sig):
    g[key] = sig
    g["gs_deps"] = json.dumps(deps_of(g))


BUILT_NOW = []
RETIRED = []
_fresh_group = fresh_group


def fresh_group(name, kind="ShaderNodeTree"):
    BUILT_NOW.append(name)
    return _fresh_group(name, kind)


def builder_current(fn, sig):
    mine = [g for g in bpy.data.node_groups if g.get("gs_builder") == fn.__name__]
    if not mine:
        return False
    try:
        names = set(json.loads(mine[0].get("gs_siblings") or "[]"))
    except ValueError:
        return False
    groups = [bpy.data.node_groups.get(n) for n in names]
    return all(g is not None and g.get("gs_src") == sig and deps_ok(g) for g in groups)


def run_builder(fn, sig):
    BUILT_NOW.clear()
    fn()
    commit_all()
    made = list(dict.fromkeys(BUILT_NOW))
    old = [g for g in bpy.data.node_groups if g.get("gs_builder") == fn.__name__ and g.name not in made]
    drop_unused(RETIRED + [g for g in old if g not in RETIRED])
    RETIRED.clear()
    for n in made:
        g = bpy.data.node_groups.get(n)
        if g is not None:
            g["gs_builder"] = fn.__name__
            g["gs_siblings"] = json.dumps(made)
            mark(g, "gs_src", sig)
    return made


ONLY = globals().get("ONLY_FAMILIES") or ()
FULL = bool(globals().get("FULL_REBUILD"))
STAGE_BUILDERS = (sun_dir_group, channel_pick_group, light_group, surface_group, diffuse_group, face_group, specular_group, metal_group, leather_group, rim_screen_vector, hair_shadow_vector, combine_group, game_values_group, normal_decode_group, output_group, rim_aov_group, stencil_aov_group, hair_shadow_aov_group, expression_layer_group, expression_group, see_through_group, veil_view_group, veil_group, veil_eyes_group, unlit_group, veil_shadow_group, hair_shadow_group, eye_iris_group, eye_rings_group, eye_finish_group, eye_uber_group, mask_weights_group, outline_hull_group, outline_color_group, uber_hand_group, outline_shell_mix_group, hand_cut_group, outline_aov_group, outline_group, weapon_group, music_group, fire_group, star_group, mosaic_group, parallax_group, lamp_group, skk_group, extras_group, palette_group, slime_group, triplanar_group, lava_group, vertex_ani_group, effigy_ice_group, effigy_fire_group, effigy_water_group, particle_blend_group, dissolve_group, particle_fresnel_group, rain_coat_group, particle_ramp_group, necalevia_group, devourer_group, eldritch_group, texture_line_group, death_dissolve_group, abyss_group, uv_move_group, blend_channel_group, blend_mode_group, skirk_star_group, star_cloth_group, skirk_trans_group, cloak_flow_group, effect_stages_group, nbr_specular_group, starflow_group, color_blend_uv2_group, ggx_group, crystal_surface_group, crystal_group, frozen_group, emission_ramp_group, mag_force_group, granite_group, shining_cell_group, shining_layer_group, shining_group, stockings_normal_group, stockings_group, uber_crystal_group, sdf_crack_group, fresnel_noise_group, v2_layer_group, yuv_eye_group, skin_tone_group, dissolve_lerp_group, cutoff_mask_group, status_dissolve_group, track_group, devourer_simple_group, water_animal_group, magnetic_group, tint_blend_group, data_stripe_group, iridescence_group, parallax_v2_group, metatron_decal_group, face_decal_group, shell_fur_cut_group, shell_fur_light_group, star_twinkle_group, sparkle_hash_group, sparkle_dot_group, sparkle_group, depth_eye_height_group, depth_eye_cells_group, depth_eye_stars_group, depth_eye_iris_group, depth_eye_group, light_flow_group, sdf_spec_group, metatron_line_group, mask_ramp_group, gel_tri_group, gel_segment_group, gel_bubbles_group, mermaid_blend_group, mermaid_group, char_dissolve_group, nightsoul_color_group, nightsoul_group, nightsoul_outline_group, noise_flow_group, status_frozen_group, status_petrified_group, fake_point_group, character_style_group, hair_flame_group, vat_flame_group, flame_ribbon_values_group, flame_ribbon_uvs_group, flame_ribbon_maps_group, flame_ribbon_warp_group, flame_ribbon_color_group, flame_ribbon_dissolve_group, flame_ribbon_output_group, flame_ribbon_group, hand_effect_group, glass_group, wing_dots_group, wing_lines_group, wing_reflection_group, wing_detail_group, wing_group)
REBUILT = []
def spec_sig():
    h = hashlib.sha1()
    ns = globals()
    for k in sorted(ns):
        v = ns[k]
        if k.isupper() and isinstance(v, (list, tuple, dict)):
            s = repr(v)
            if " at 0x" not in s:
                h.update((k + "=" + s).encode())
    return h.hexdigest()[:16]


FAM_SIG = src_sig(character_group, record_layers, fx_stage_layers, outline_group) + spec_sig()
SIGS = {} if ONLY else {f.__name__: src_sig(f) for f in STAGE_BUILDERS}
if not ONLY:
    for old in [n for n in bpy.data.node_groups if n.name in ("GI Params",)]:
        bpy.data.node_groups.remove(old)
    for _pass in range(3):
        _todo = [f for f in STAGE_BUILDERS if f.__name__ not in REBUILT and (FULL or not builder_current(f, SIGS[f.__name__]))]
        if not _todo:
            break
        for _build in _todo:
            run_builder(_build, SIGS[_build.__name__])
            REBUILT.append(_build.__name__)
_fx = fx_stage_layers()
for _fam, _stages in (ONLY or FAMILY_STAGES):
    _sig = hashlib.sha1((FAM_SIG + repr(tuple(_stages))).encode()).hexdigest()[:16]
    _g = bpy.data.node_groups.get(_fam)
    if _fam.split(" + ")[0] == "GI Outline":
        if FULL or _g is None or _g.get("gs_fam_src") != _sig or not deps_ok(_g):
            outline_group(_fam, tuple(_stages))
            commit_all()
            mark(bpy.data.node_groups[_fam], "gs_fam_src", _sig)
            REBUILT.append(_fam)
        continue
    _segs = {seg.split(" #")[0] for seg in _fam.split(" + ")[1:]}
    _status = {s for sid, s, lbl in STATUS_EFFECTS if lbl in _segs}
    _layers = [x for s in ("core",) + tuple(_stages) if s not in _status for x in _fx.get(s, ())]
    if not FULL and _g is not None and _g.get("gs_fam_src") == _sig and deps_ok(_g):
        record_layers(_g, _layers)
        continue
    character_group(_fam, _stages)
    commit_all()
    record_layers(bpy.data.node_groups[_fam], _layers)
    mark(bpy.data.node_groups[_fam], "gs_fam_src", _sig)
    REBUILT.append(_fam)
for _name, _layers in (() if ONLY else fx_group_layers().items()):
    record_layers(bpy.data.node_groups[_name], _layers)
commit_all()
drop_unused([g for g in bpy.data.node_groups if g.name.startswith("GI ") and re.search(r" \((building|old)\)(\.\d+)?$", g.name)])
result = {n: len(bpy.data.node_groups[n].nodes) for n, st in ONLY} if ONLY else {g.name: len(g.nodes) for g in bpy.data.node_groups if g.name.startswith("GI ")}
