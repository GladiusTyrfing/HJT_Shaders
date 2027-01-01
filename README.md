<p align="center">
  <img src="assets/banner.webp" alt="HJT Studio" width="100%">
</p>

<h1 align="center">HJT_Shaders</h1>

<p align="center">
  Game-accurate toon shaders for Blender, rebuilt from the games' own shader code.<br>
  Pick a game, pick a model, press Set up Model.
</p>

<p align="center">
  <a href="https://github.com/GladiusTyrfing/HJT_Shaders/releases/latest"><img src="https://img.shields.io/github/v/release/GladiusTyrfing/HJT_Shaders?label=release&color=e8384f" alt="Latest release"></a>
  <a href="https://www.blender.org/download/"><img src="https://img.shields.io/badge/Blender-5.3%2B-f5792a?logo=blender&logoColor=white" alt="Blender 5.3+"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0-8a2be2" alt="GPL-3.0"></a>
  <a href="https://discord.gg/J4p9EmasYF"><img src="https://img.shields.io/badge/Discord-Join%20the%20server-5865F2?logo=discord&logoColor=white" alt="Discord"></a>
</p>

---

## Contents

- [Game profiles](#game-profiles)
- [Models and website](#models-and-website)
- [Installation](#installation)
- [Quick start](#quick-start)
- [Choosing the model you work on](#choosing-the-model-you-work-on)
- [The panel at a glance](#the-panel-at-a-glance)
- [Rigging](#rigging)
  - [Face rig designs](#face-rig-designs)
- [Zenless Zone Zero](#zenless-zone-zero)
  - [Playable agents](#playable-agents)
  - [Shader features](#shader-features)
  - [W-Engines](#w-engines)
  - [Effects](#effects)
  - [Bangboo](#bangboo)
  - [NPCs and creatures](#npcs-and-creatures)
  - [Post processing](#post-processing)
  - [Character LUT grade](#character-lut-grade)
- [Genshin Impact](#genshin-impact)
  - [Playable characters](#playable-characters)
  - [Shader features](#shader-features-1)
  - [Status effects](#status-effects)
  - [Nightsoul](#nightsoul)
  - [Forms and character effects](#forms-and-character-effects)
  - [Weapons](#weapons)
  - [Monsters](#monsters)
  - [Player-made characters (UGC)](#player-made-characters-ugc)
  - [Post processing](#post-processing-1)
- [Performance](#performance)
- [Known issues](#known-issues)
- [Updating](#updating)
- [Community and support](#community-and-support)
- [Credits](#credits)
- [Team](#team)
- [Special thanks](#special-thanks)
- [License](#license)

---

## Game profiles

Every game lives in its own **profile**: its own shader groups, its own panel and its own game data.
Profiles are added over time, and each one downloads only the data it needs.

<table>
  <tr><th></th><th align="left">Game</th><th align="left">Status</th></tr>
  <tr><td align="center"><img src="assets/games/zzz.webp" width="40" height="40" alt="Zenless Zone Zero"></td><td>Zenless Zone Zero</td><td><b>Available</b></td></tr>
  <tr><td align="center"><img src="assets/games/genshin.webp" width="40" height="40" alt="Genshin Impact"></td><td>Genshin Impact</td><td><b>Available</b></td></tr>
  <tr><td align="center"><img src="assets/games/hsr.webp" width="40" height="40" alt="Honkai: Star Rail"></td><td>Honkai: Star Rail</td><td>In development</td></tr>
  <tr><td align="center"><img src="assets/games/endfield.webp" width="40" height="40" alt="Arknights: Endfield"></td><td>Arknights: Endfield</td><td>In development</td></tr>
  <tr><td align="center"><img src="assets/games/gfl2.webp" width="40" height="40" alt="Girls' Frontline 2: Exilium"></td><td>Girls' Frontline 2: Exilium</td><td>In development</td></tr>
  <tr><td align="center"><img src="assets/games/pgr.webp" width="40" height="40" alt="Punishing: Gray Raven"></td><td>Punishing: Gray Raven</td><td>In development</td></tr>
  <tr><td align="center"><img src="assets/games/nte.webp" width="40" height="40" alt="Neverness to Everness"></td><td>Neverness to Everness</td><td>In development</td></tr>
  <tr><td align="center"><img src="assets/games/ananta.webp" width="40" height="40" alt="Ananta"></td><td>Ananta</td><td>In development</td></tr>
  <tr><td align="center"><img src="assets/games/hna.webp" width="40" height="40" alt="Honkai: Nexus Anima"></td><td>Honkai: Nexus Anima</td><td>In development</td></tr>
  <tr><td align="center"><img src="assets/games/silver_palace.webp" width="40" height="40" alt="Silver Palace"></td><td>Silver Palace</td><td>In development</td></tr>
</table>

---

## Models and website

<p align="center">
  <a href="https://hjtstudio.com/"><img src="assets/website.webp" alt="HJT Studio website" width="100%"></a>
</p>

<p align="center">
  <a href="https://hjtstudio.com/"><img src="https://img.shields.io/badge/hjtstudio.com-Download%20models-e8384f?style=for-the-badge" alt="hjtstudio.com: download models"></a>
</p>

Need a model to use with the shaders? Download models from the **[HJT Studio website](https://hjtstudio.com/)**, then pick the downloaded folder in step **2 Model** of *Character Setup* and press **Set up Model**.

The website is also the home of HJT Studio's other projects and news.

---

## Installation

**Requirements**

- [Blender **5.3**](https://www.blender.org/download/) or newer
- [HJT FBX+](https://github.com/Jideeh1/HJT-FBX-PLUS), the companion importer for game FBX files. HJT_Shaders installs it for you.
- Online access enabled in Blender (`Edit > Preferences > System > Network > Allow Online Access`), for the game data, HJT FBX+ and updates

**Steps**

1. Download `hjt_shaders-<version>.zip` from the [latest release](https://github.com/GladiusTyrfing/HJT_Shaders/releases/latest).
2. In Blender: `Edit > Preferences > Get Extensions`, open the menu at the top right and choose **Install from Disk**, then pick the zip.
3. Open the 3D viewport sidebar (`N`) and select the **HJT_Studios** tab. The buttons at the top switch between **HJT_Shaders** (the shaders), **HJT_Import** (the HJT FBX+ importer) and **HJT_Rigs** (the rig tools).
4. If HJT FBX+ is not installed yet, it is downloaded from its GitHub page and installed automatically when Blender starts. With online access off, the add-on asks instead; press **Install HJT FBX+** after turning it on.
5. In **Character Setup**, tap your game, then press **Download Game Data**. This is needed only once. The data (LUTs, matcaps, reflection panoramas, tonemap LUTs, effect textures and per-agent data) is fetched from this repository and checked file by file.

---

## Quick start

*Character Setup* walks you through it in three steps:

1. **Game**: tap your game.
2. **Model**: pick the folder of an exported model (the FBX, its `materials` and its `textures`). The magnifier button next to it picks the game for you.
3. **Shader**: press **Set up Model**. If no model is picked yet, it asks for the folder first; sub folders are searched too, and you choose when several models are found. The model is imported with HJT FBX+ and gets the game's shader, outlines and effects. For a model that is already in your scene, select it and press **Apply Shader** (under *Set up Model*) instead.

The model then appears in the **Models** list under *Settings*. Use the eye button to show it and the refresh button to rebuild it. Rotate the sun with **Light > Rotation**; everything else is a toggle or a slider.

Nothing in the panel recompiles the shader: rotating the light, switching features, changing effect speed and moving sliders update instantly.

---

## Choosing the model you work on

Every model the add-on sets up lives in **its own collection**, named after the model. The *Settings* panel always works on one model at a time, so **pick the model first, then turn on effects or change settings**.

**Pick a model in either of two ways:**

- **Outliner**: click the model's **collection** (not one of its objects). The panel switches to that model straight away.
- **Models list**: click the model's name in the list under *Settings*. Its collection is selected in the Outliner too, so the two always match.

Once a model is picked, every control in *Settings* (shader features, forms, effects, effect speed, outlines, lights) works on **all parts of that model**: every object inside its collection, including parts in sub-collections and parts that are hidden right now, like effect meshes or the meshes of another form. You do not need to select its objects in the viewport.

- If no model collection is selected in the Outliner, the panel uses the model of the selected object.
- A hidden model (its collection unchecked in the Outliner) can't be selected in the Outliner: pick it from the **Models** list instead, which shows it again.
- You can **rename a model's collection** any time. Everything the add-on made for that model (its list entry, head helper, own lights and masks) is renamed with it, and the model keeps working.
- **Rigging a model** (or moving its parts into another collection) is fine too: the add-on follows the parts, and the collection that now holds them becomes the model. Bone shapes the rig adds are ignored. Press the model's refresh button once afterwards to rebuild anything the rig tool removed.

---

## The panel at a glance

| Part | What it does |
| :-- | :-- |
| **HJT Studio** | Discord, GitHub and **What's New** buttons, the add-on version, and one line showing whether you are up to date |
| **Character Setup** | The three steps above: game, model, set up model |
| **Settings** | The game's own settings for the picked model (see [Choosing the model you work on](#choosing-the-model-you-work-on)): the **Models** list, shader features, W-Engine glow, effects, light, hair shadow, grading, bloom and tonemap |
| **Utilities** | **Rebuild** and **Force Rebuild** for every model, import options, **Logs & reports** and **Help & community** |

The **Models** list has a tab per group (**Agents**, **Bangboo**, **NPC**, **Monsters**, **Weapons**, **Props**) with a count on each tab. The add-on works out the group from the model itself; the small arrow on each row moves a model to another group.

After an update, the **What's New** window shows what changed. It has a tab for the add-on itself and one for each game, and opens on the game picked in Character Setup. It can be opened again any time from the HJT Studio part, and its **Copy** button copies the notes of the open tab as plain text to paste anywhere.

---

## Rigging

The **HJT_Rigs** button at the top of the HJT_Studios tab holds the rig tools for **Zenless Zone Zero** and **Genshin Impact** characters. The rig is built with Rigify, which comes with Blender; if it is off, one button turns it on.

1. Pick the model in the **Models** list and press **Rig Body**, or turn on **Rig the model** in the *Set up Model* window to do it right after the import.
2. Choose what the rig has: face controls, finger controls and finger IK, joint fixes, arm and leg tweaks, stretch, elbow and knee targets, extra pivots.
3. Pose with the controls. The rig replaces the model's own armature; a model with several characters gets one rig for each.

- **IK / FK**: a slider for each arm and leg, and buttons that line up the other control set with the current pose first. With **Auto Keying** on, the switch is keyed too.
- **Face**: controls for the mouth, eyelids, brows, cheeks and nose, and a target the eyes look at, in [three designs](#face-rig-designs). Pupils stay inside the eyes.
- **Layers**: show or hide body controls, hair, skirt, tail and other parts.
- **Edit** adds or removes parts of a finished rig and keeps the pose and animation. **Revert to original** brings the model's own armature back.
- **Rig Report** writes everything about the rig into a text you can paste into a bug report.

Rigs made for monsters, weapons and Bangboo are not available yet.

### Face rig designs

<p align="center"><img src="assets/face_rig_designs.webp" width="900" alt="Film Rig, Face Board and Sliders on Mavuika (Genshin Impact) and Cissia (Zenless Zone Zero)"></p>

Pick how the face controls look when you rig, or switch later on the HJT_Rigs page. The expression and the animation stay.

- **Film Rig**: thin loops right on the face, one for each part of it.
- **Face Board**: the face stays free, and every face shape has its own small slider on a board in the panel.
- **Sliders**: one round handle on a short track for each part of the face.

The **Face View** on the HJT_Rigs page shows the face from the front with its controls, so you can pose it without turning the 3D view. Keep the mouse over it:

| Key | What it does |
| :-- | :-- |
| Click, Shift + click, drag | Select one control, add more, or select with a box |
| G, R, S | Move, tilt, strength |
| Alt + G, Alt + R | Back to rest |
| I | Set keys |

**Preview** turns the Face View off for Film Rig and Sliders. Characters rigged with an older version get the designs with **Edit**, then **Apply**.

---

## Zenless Zone Zero

The ZZZ profile rebuilds the game's character, weapon and scene shaders node for node, using the same textures, material values and vertex data as the game.

### Playable agents

<table>
  <tr>
    <td align="center"><img src="assets/renders_zzz/Playables_4.webp" width="300"><br><sub>Ellen</sub></td>
    <td align="center"><img src="assets/renders_zzz/Playables_3.webp" width="300"><br><sub>Zhu Yuan</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders_zzz/Playables_2.webp" width="300"><br><sub>Evelyn</sub></td>
    <td align="center"><img src="assets/renders_zzz/Playables_1.webp" width="300"><br><sub>Ban Yue</sub></td>
  </tr>
</table>

The add-on ships a list of every playable agent and outfit. Imported models are recognised from their names and sorted into the **Agents** group, and agents with extra game data (signature W-Engine glow, forms) get it automatically.

### Shader features

#### Toon lighting

- **Five material IDs per material**, read from the game's data texture. Every ID has its own shadow colour, shallow (mid-tone) colour, band softness, specular colour and matcap settings, exactly as in the game.
- **Lit, shallow and shadow bands** with the game's smoothing, front-light and SSS terms.
- **Cloth shading** and **SSS** toggles.
- **Self Shadow** and **Cast Shadow**: the character shadows itself, other objects shadow the character. **Soft Shadows** blurs the shadow edge.

#### Face

- **Face SDF shadows**: the game's face shadow map, driven by the sun direction relative to the head, so the nose and cheek shadows move like in the game.
- **Hair shadow on face**: the screen-space shadow the fringe casts on the forehead, with an X/Y/Z offset per character. Only the hair casts it, like in the game; the face, eyebrows and eyelashes never do.
- **Eyes** and **nose line** as separate game passes, including the eye shadow under the upper lid. Eye colours come from the game's per-eye colour palette, read exactly as the game reads it.

#### See-through fringe

<table>
  <tr>
    <td align="center"><img src="assets/renders_zzz/See_Through_Blend.webp" width="300"></td>
  </tr>
</table>

The eyes, eyelashes and eyebrows show through the fringe like in the game, with the game's own see-through strength per hair pixel.

- **Live**: works the same in the viewport and in renders, with clean edges. It follows closed eyes, shape keys and head movement. In the viewport, keep Blender's **Compositor** option (Viewport Shading) on.
- **Strength**, **Front Min** and **Up Limit** set how strong the effect is and from which angles it shows.

#### Highlights and metallics

<table>
  <tr>
    <td align="center"><img src="assets/renders_zzz/Metalics_1.webp" width="300"><br><sub>Leather and latex</sub></td>
    <td align="center"><img src="assets/renders_zzz/Metalics_2.webp" width="300"><br><sub>Metal armour</sub></td>
  </tr>
</table>

- **Specular**: game GGX and toon specular with hair highlight shapes.
- **MatCap**: up to five matcap slots per material (per material ID), with colour and alpha burst, blend modes, refraction and scrolling. Metal, leather and latex get their look from these.

#### Rim light

<table>
  <tr>
    <td align="center"><img src="assets/renders_zzz/RimLight_Soft.webp" width="300"><br><sub>Soft</sub></td>
    <td align="center"><img src="assets/renders_zzz/RimLight_Sharp.webp" width="300"><br><sub>Hard</sub></td>
  </tr>
</table>

Pick the type in the **Rim light** section (turn on **Rim** in *Shader features*):

- **Soft**: the game's own rim, a soft glow on the back and side edges, tinted by the light and ambient colours.
- **Hard**: a clean, clamped rim line that stays on the outer edges of the character, with strength, colour, width, depth gap and edge softness settings.

Switching the type and moving the sliders never recompiles the shader.

#### Emission

- **Emission** from the game's emission mask.
- **Custom emission**: add your own glow texture to any character from the panel, optionally masked by the texture's alpha.

#### Outlines

- Game inverted-hull outlines: width and depth push from the model's vertex colours, smoothed outline normals from the model's UV1, colour per material ID. The see-through fringe has its outline too, and it turns see-through over the eyes with the hair.
- **Double-sided clothes** show their inside like in the game (for example the red lining of Evelyn's coat), using the game's second UV set on the back faces.
- Width follows the camera distance and works in perspective and orthographic views.
- One toggle and a width slider for every character.

#### Forms and screen faces

- **Forms**: characters with several forms or outfit states switch with one button (meshes, material variants and hair shadow follow).
- **Screen faces**: characters with a screen for a face play the game's emotion atlases, and the emotion can be keyframed.

### W-Engines

<table>
  <tr>
    <td align="center"><img src="assets/renders_zzz/W-Engines_2.webp" width="300"><br><sub>Joyau Doré</sub></td>
    <td align="center"><img src="assets/renders_zzz/W-Engines_1.webp" width="300"><br><sub>Qingming Birdcage</sub></td>
  </tr>
</table>

- The game's weapon shader: reflection panorama sampled at the game's mip levels, matcap with refraction, GGX and toon specular with the game's area-light highlight, optional HDR.

**Signature W-Engine glow**

<table>
  <tr>
    <td align="center"><img src="assets/renders_zzz/With_W-Engine_Off.webp" width="300"><br><sub>Off</sub></td>
    <td align="center"><img src="assets/renders_zzz/With_W-Engine_On.webp" width="300"><br><sub>On</sub></td>
  </tr>
</table>

- Agents glow when they hold their own signature W-Engine. The add-on recreates this for **49 agents** from the game's own masks, colours and settings. The data is picked by agent name, so the exported model does not need to contain it.
- All three kinds of signature effect the game uses are included: the glow itself, a second weapon glow, and the screen-style pattern some agents get on their hair or clothes.
- Turn it on in the **W-Engine glow (signature)** section, with strength and colour controls. Models imported with an older version show a **Rebuild** button there to add it.

### Effects

Select the model's collection in the Outliner (or click it in the **Models** list) before changing its effects, so they reach every part of that model. See [Choosing the model you work on](#choosing-the-model-you-work-on).

- **Built-in glows and sparkles** that are part of a model (for example the spirit bird in the Qingming Birdcage W-Engine, Ye Shunguang's white-hair form and Pyrois) show all the time, like in the game.
- **Effect animation speed**: characters and W-Engines with moving glows get a speed control: **Stop**, **Half**, **Game** or **Double**, or any value on the slider. It changes instantly without recompiling, and it can be keyframed so effects slow down, stop or speed up during an animation, easing smoothly between keys.
- **Looks**: monsters that switch to another look in cutscenes (glitch looks, Geppetto's cutscene look and more) get a **Looks** section: pick the look, or **Game look** to go back. These materials are not part of a model export; they come with the game data download, so a model downloaded from the website gets them too. The look stays through Rebuild and form changes.
- **Material Preview**: the **Open Material Preview** button opens an editor for a character's glows and sparkles. Change the direction they move in, the pattern size, the brightness and the colour, all keyframeable. Each material's own effect settings can be edited too: with *Live view* on every change shows in the viewport straight away; with it off, change freely and press **Apply** once, so Blender recompiles only once.

### Bangboo

<table>
  <tr>
    <td align="center"><img src="assets/renders_zzz/Bangboo_Normal.webp" width="200"><br><sub>Normal</sub></td>
    <td align="center"><img src="assets/renders_zzz/Bangboo_Happy.webp" width="200"><br><sub>Happy</sub></td>
    <td align="center"><img src="assets/renders_zzz/Bangboo_Angry.webp" width="200"><br><sub>Angry</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders_zzz/Bangboo_Angry2.webp" width="200"><br><sub>Angry 2</sub></td>
    <td align="center"><img src="assets/renders_zzz/Bangboo_Sad.webp" width="200"><br><sub>Sad</sub></td>
    <td align="center"><img src="assets/renders_zzz/Bangboo_Sluggish.webp" width="200"><br><sub>Sluggish</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders_zzz/Bangboo_Surprise.webp" width="200"><br><sub>Surprise</sub></td>
    <td align="center"><img src="assets/renders_zzz/Bangboo_Fear.webp" width="200"><br><sub>Fear</sub></td>
    <td align="center"><img src="assets/renders_zzz/Bangboo_XX.webp" width="200"><br><sub>Knocked out</sub></td>
  </tr>
</table>

- **Expression switcher**: every Bangboo eye expression from the model, one click each, keyframeable for animation.

### NPCs and creatures

<table>
  <tr>
    <td align="center"><img src="assets/renders_zzz/Crowd_NPC_1.webp" width="300"><br><sub>Crowd NPC</sub></td>
    <td align="center"><img src="assets/renders_zzz/Crowd_NPC_2.webp" width="300"><br><sub>Crowd NPC</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders_zzz/NPC_1.webp" width="300"><br><sub>Bertha</sub></td>
    <td align="center"><img src="assets/renders_zzz/NPC_2.webp" width="300"><br><sub>Orange Tabby</sub></td>
  </tr>
</table>

- NPCs, enemies and creatures use the same character shader as agents.
- **Crowd dye**: crowd NPCs get their colour variations from the game's channel mixer and UV4 masks.
- Props and vehicles use the game's scene PBR shader.

### Post processing

<table>
  <tr>
    <td align="center"><img src="assets/renders_zzz/With_Bloom_Off.webp" width="300"><br><sub>Bloom off</sub></td>
    <td align="center"><img src="assets/renders_zzz/With_Bloom_On.webp" width="300"><br><sub>Bloom on</sub></td>
  </tr>
</table>

Set up automatically in the compositor and shown live in the viewport:

- **Game tonemap**: the game's UberPost colour LUTs, with a choice of scene LUT and exposure.
- **Bloom**: the game's bloom chain with its in-world and menu presets, threshold and strength.
- **Hair shadow** pass for the face, anti-aliased and softened like in the game.
- **Depth of field**: hair shadow, rim, eyes through the fringe and the colours blur together with the camera.

### Character LUT grade

The game's own colour grading LUTs, applied to the characters only, with mix, exposure and tint controls. Every LUT the game ships is included. Same frame, one LUT per image:

<details>
<summary><b>Login and other</b> (4)</summary>
<br>

<table>
  <tr>
    <td align="center"><img src="assets/renders_zzz/LUT_1.webp" width="150"><br><sub>MainCityWorkshop</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_2.webp" width="150"><br><sub>AnimePalette lut</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_3.webp" width="150"><br><sub>GeppettoBossFight sRGB LUT</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_4.webp" width="150"><br><sub>NavMapColorCorrection0418</sub></td>
  </tr>
</table>

</details>

<details>
<summary><b>Photo mode</b> (16)</summary>
<br>

<table>
  <tr>
    <td align="center"><img src="assets/renders_zzz/LUT_5.webp" width="150"><br><sub>Concert</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_6.webp" width="150"><br><sub>ConstructionSite</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_7.webp" width="150"><br><sub>MainCity 01</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_8.webp" width="150"><br><sub>MainCity 02</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_9.webp" width="150"><br><sub>MainCity 03</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders_zzz/LUT_10.webp" width="150"><br><sub>MainCity 04</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_11.webp" width="150"><br><sub>MainCity 05</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_12.webp" width="150"><br><sub>MainCity 06</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_13.webp" width="150"><br><sub>MainCity 07</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_14.webp" width="150"><br><sub>MainCity 08</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders_zzz/LUT_15.webp" width="150"><br><sub>MainCity 10</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_16.webp" width="150"><br><sub>MainCity 11</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_17.webp" width="150"><br><sub>Metro</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_18.webp" width="150"><br><sub>OuterRing</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_19.webp" width="150"><br><sub>SkyScraper</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders_zzz/LUT_20.webp" width="150"><br><sub>port</sub></td>
  </tr>
</table>

</details>

<details>
<summary><b>Scenes</b> (28)</summary>
<br>

<table>
  <tr>
    <td align="center"><img src="assets/renders_zzz/LUT_21.webp" width="150"><br><sub>12 RTX</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_22.webp" width="150"><br><sub>Beach DuskSunny</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_23.webp" width="150"><br><sub>Beach MidnightSunny</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_24.webp" width="150"><br><sub>Beach MorningSunny</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_25.webp" width="150"><br><sub>Beach NoonSunny</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders_zzz/LUT_26.webp" width="150"><br><sub>DataCenter</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_27.webp" width="150"><br><sub>HandOffice Noon 01 2</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_28.webp" width="150"><br><sub>HiveLord Part1</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_29.webp" width="150"><br><sub>HivelordPart1 03</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_30.webp" width="150"><br><sub>Port ExtrmeRain 3</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders_zzz/LUT_31.webp" width="150"><br><sub>ReverbArena</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_32.webp" width="150"><br><sub>ReverbArena Dusk CC 4</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_33.webp" width="150"><br><sub>Roscaelifer DuskRainy</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_34.webp" width="150"><br><sub>Roscaelifer DuskSunny</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_35.webp" width="150"><br><sub>Roscaelifer MidnightRainy</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders_zzz/LUT_36.webp" width="150"><br><sub>Roscaelifer MidnightSunny</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_37.webp" width="150"><br><sub>Roscaelifer MorningRainy</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_38.webp" width="150"><br><sub>Roscaelifer MorningSunny</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_39.webp" width="150"><br><sub>Roscaelifer NoonRainy</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_40.webp" width="150"><br><sub>Roscaelifer NoonSunny</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders_zzz/LUT_41.webp" width="150"><br><sub>Suburbs DuskSunny</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_42.webp" width="150"><br><sub>Suburbs NoonSunny</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_43.webp" width="150"><br><sub>WhitField Underground</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_44.webp" width="150"><br><sub>WhitField Underground Cloudy</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_45.webp" width="150"><br><sub>Whitfield DuskSunny</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders_zzz/LUT_46.webp" width="150"><br><sub>Whitfield MidnightSunny</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_47.webp" width="150"><br><sub>Whitfield MorningSunny</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_48.webp" width="150"><br><sub>Whitfield NoonSunny</sub></td>
  </tr>
</table>

</details>

<details>
<summary><b>Weather</b> (17)</summary>
<br>

<table>
  <tr>
    <td align="center"><img src="assets/renders_zzz/LUT_49.webp" width="150"><br><sub>Afternoon Fog</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_50.webp" width="150"><br><sub>Afternoon Overcast</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_51.webp" width="150"><br><sub>Afternoon Rainy</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_52.webp" width="150"><br><sub>Afternoon Storm</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_53.webp" width="150"><br><sub>Afternoon Sunny</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders_zzz/LUT_54.webp" width="150"><br><sub>Evening Fog</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_55.webp" width="150"><br><sub>Evening Overcast</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_56.webp" width="150"><br><sub>Evening Rainy</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_57.webp" width="150"><br><sub>Evening Sunny</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_58.webp" width="150"><br><sub>Event</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders_zzz/LUT_59.webp" width="150"><br><sub>Night Fog</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_60.webp" width="150"><br><sub>Night Overcast</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_61.webp" width="150"><br><sub>Night Rainy</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_62.webp" width="150"><br><sub>Night Sunny</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_63.webp" width="150"><br><sub>Zero Lv1</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders_zzz/LUT_64.webp" width="150"><br><sub>Zero Lv2</sub></td>
    <td align="center"><img src="assets/renders_zzz/LUT_65.webp" width="150"><br><sub>Zero Lv3</sub></td>
  </tr>
</table>

</details>

## Genshin Impact

The Genshin profile rebuilds the game's character, monster and weapon shaders from the game's own shader code, using the same textures, material values and vertex data as the game. It works with normal model exports: every feature is picked from the material's own values, so new characters, NPCs and monsters get their effects without any extra setup.

### Playable characters

<p align="center"><img src="assets/renders_genshin/characters.webp" width="900" alt="Keqing, Diluc, Zibai and Danica"></p>

### Shader features

#### Toon lighting

- **Five material IDs per material**, read from the game's lightmap. Every ID has its own shadow ramp, specular and metal settings, exactly as in the game.
- Day and night **shadow ramps**, **specular**, **metal matcaps**, **rim light** and **outlines** with the game's own colours and widths.
- **Depth of field**: rim light, hair shadow and eyes through the fringe blur together with the camera.
- Every model gets **its own light**, so nothing else in the scene lights it. Turn on **ENV lights** to let the scene's lights reach it as well.

#### Face

<table>
  <tr>
      <td align="center"><img src="assets/renders_genshin/Eye%20Seethrough.webp" width="400"><br><sub>Eyes through the fringe</sub></td>
  </tr>
</table>

- **Face shadow** from the game's own face shadow maps, which come with the game data, following the sun around the head.
- **Hair shadow on the face** and **eyes, brows and lashes through the fringe**, like in the game.
- **New-generation eyes** with the game's eye colour blend and highlights.

#### Eye expressions

Every eye expression of the newer characters, picked from a grid in the panel and keyframeable for animation. Expressions can also be mixed.

<p align="center"><img src="assets/renders_genshin/expressions.webp" width="900" alt="All 24 eye expressions and two mixed ones"></p>

### Status effects

<p align="center"><img src="assets/renders_genshin/status_effects.webp" width="900" alt="Frozen, Petrified, Death and Weapon Dissolve"></p>

- **Frozen**, **Petrified**, **Death** and **Weapon Dissolve** work on any model: characters, NPCs, monsters and weapons.
- **Weapon Dissolve** starts from any side (X, Y, Z or the opposite) or from an object you pick, so it can follow a hand or an effect.

### Nightsoul

<p align="center"><img src="assets/renders_genshin/nightsoul.webp" width="560" alt="Normal and Nightsoul"></p>

- Natlan characters switch to their glowing **Nightsoul** look with one toggle, with the game's Nightsoul outline and their glowing parts. **Strength** and **Glow Strength** make the colour and the outline glow stronger or weaker.

### Forms and character effects

<p align="center"><img src="assets/renders_genshin/forms.webp" width="760" alt="Mavuika: normal, Flame and Strong Flame"></p>

- **Forms**: characters with several states switch with one button. Mavuika gets her **Flame** and **Strong Flame** forms with flaming hair, the big flame and her flame ribbons.

<p align="center"><img src="assets/renders_genshin/costume_effects.webp" width="560" alt="Star cloth and mermaid tail"></p>

- **Costume effects** from the game: star cloth with a moving universe, crystal and gem layers, sparkling dresses, fur, mermaid tails and more, switched on from the model's own materials.

### Weapons

<p align="center"><img src="assets/renders_genshin/weapons.webp" width="560" alt="Radiance Sword and Emerald Sword"></p>

- The game's weapon shader with its glows, moving patterns and fire, on any weapon.

### Monsters

<table>
  <tr>
      <td align="center"><img src="assets/renders_genshin/Monsters/Monsters.webp" width="700"><br><sub>Slimes, beasts, Abyss mages, Fatui and machines</sub></td>
  </tr>
</table>

- Monsters use the same core as characters plus their own stages: slime jelly bodies, water bodies, magic glows, moving machine parts, dissolves and more, picked from each material's values.

### Player-made characters (UGC)

<table>
  <tr>
      <td align="center"><img src="assets/renders_genshin/UGC/UGC.webp" width="300"><br><sub>Player-made character</sub></td>
      <td align="center"><img src="assets/renders_genshin/UGC/Skin_Tone.webp" width="400"><br><sub>Skin Tone picker</sub></td>
  </tr>
</table>

- Player-made characters get their own **UGC** tab in the **Models** list.
- **Skin Tone** picker with the game's tones. With the game's own skin textures the tone colours the skin; textures that already have the skin colour painted in keep it, and the tone changes only shadows and outlines.

### Post processing

<p align="center"><img src="assets/renders_genshin/bloom_tonemap.webp" width="900" alt="Bloom off and on, tonemap off and on"></p>

Set up automatically in the compositor and shown live in the viewport, from the **Post** tab:

- **Game tonemap** with the game's scene LUTs and exposure.
- **Bloom** with the game's look, threshold and strength.

For a render without a background, turn on *Render Properties > Film > Transparent* and save as PNG or OpenEXR with **RGBA**.

---

## Performance

- Feature toggles are **Switch** nodes: a feature that is off is removed from the compiled shader and costs nothing.
- Rotating the sun, toggling features and moving sliders **never recompile** shaders. Values reach the shader through object, scene and light data instead of being written into every material.
- All characters share the same shader groups, so adding more characters does not add more shaders to compile.

---

## Known issues

- **Beta and test models**: models taken from beta or test builds of a game can be missing data the shader relies on, for example the UV1 channel that holds the smoothed outline normals. The add-on fills in what it can (missing outline normals are rebuilt from the mesh), but such models can still show uneven outlines or other small differences from the game.
- **Exports without vertex colours or extra UV channels** show the same kind of differences. Export models with all UV channels and vertex colours.
- **NPC packs with missing files**: crowd NPCs share body, face, eye and hair textures. If an export leaves those out of a folder, or has no `materials` folder, parts turn white, grey or pink. Each NPC folder must hold every texture its own material files name. The **Character Report** (*Utilities > Logs & reports*) lists every texture a model needs and marks the ones missing from its folder.

Found something else? Report it on [Discord](https://discord.gg/J4p9EmasYF) with a screenshot and the model name.

---

## Updating

- **Add-on**: HJT_Shaders updates itself from this repository. It checks when Blender starts and every hour while it is open, and a popup tells you when an update is ready. **Check for Updates** in the **HJT Studio** part of the panel checks right away and shows the result below it. The arrow next to it turns automatic checks on or off. When an update is ready, press **Install the new update**: only the changed files are downloaded, checked and installed, and the add-on reloads. **What's New** then shows what changed. Your scenes keep working.
- **Game data**: press the refresh button next to *Game data ready* in *Character Setup*. Only changed files are downloaded.

---

## Community and support

<p align="center">
  <a href="https://discord.gg/J4p9EmasYF"><img src="https://img.shields.io/badge/Join%20the%20HJT%20Studio%20Discord-5865F2?style=for-the-badge&logo=discord&logoColor=white" alt="Join the HJT Studio Discord"></a>
</p>

Everything happens on the [HJT Studio Discord](https://discord.gg/J4p9EmasYF): questions, help with a model, bug reports, feature ideas, showcases of your renders, and news about updates and new game profiles. The Discord button in the add-on's panel opens the server too.

**Reporting a bug?** Include these and it gets fixed much faster:

- Blender version and HJT_Shaders version (shown under the logo in the **HJT Studio** part of the panel)
- The game and the model (character, weapon or prop)
- What you did, what you expected and what you saw
- A screenshot or render
- If something went wrong: press **Copy Last Error** under *Utilities > Logs & reports* and paste it
- If a model looks wrong: press **Character Report** in the same place and paste it. It lists the model's parts, why any are hidden, materials, textures and shader settings, and marks any texture missing from the model folder
- If the whole scene looks wrong (camera, lights, colours, outlines, several models): press **Scene Report** in the same place and paste it. It goes through the whole file and lists likely problems at the top: camera and depth of field, viewports, every model, render and colour settings, lights, compositor, materials and missing files. It changes nothing in your file

The error log never includes your name, PC details or folder locations, and it can be turned off in the add-on's preferences.

---

## Credits

Using HJT_Shaders in your renders, animations or videos? **Credit is appreciated but not required.** If you'd like to credit the shaders, something like this is perfect:

```
Shaders: HJT_Shaders by Gladius_Tyrfing / HJT Studio
```

---

## Team

| | |
| :-- | :-- |
| **Gladius_Tyrfing** | Lead developer |
| **SlitherZen** | Team |
| **NomNom** | Team |
| **Gatox34** | Team |

---

## Special thanks

- **Jideeh**
- **Hiragara**
- **Lambo Xiao Long**

---

## License

HJT_Shaders is released under the **GNU General Public License v3.0** with additional terms. See [LICENSE](LICENSE) and [NOTICE](NOTICE).

- **Learn from it**: you're welcome to read the shaders, study how they work and build your own shaders from what you learn.
- **The original stays the original**: HJT_Shaders may not be republished in modified form under its name. A modified version must use a new name with no HJT names or logo, say clearly that it is modified, not present itself as official or endorsed by HJT Studio, and keep the credit "Based on HJT_Shaders by HJT Studio".
- Official versions are published only here.

HJT_Shaders does not include any game models. It is a fan project and is not affiliated with or endorsed by the developers or publishers of the games it supports. All game names, characters and assets belong to their respective owners.

<p align="center">
  <img src="assets/logo.webp" alt="HJT Studio" width="120"><br>
  <sub>HJT Studio</sub>
</p>
