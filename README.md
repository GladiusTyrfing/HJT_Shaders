<p align="center">
  <img src="assets/banner.webp" alt="HJT Studio" width="100%">
</p>

<h1 align="center">HJT_Shaders</h1>

<p align="center">
  Game-accurate toon shaders for Blender, rebuilt from the games' own shader code.<br>
  Pick a game, pick a model folder, press Apply.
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
- [Zenless Zone Zero](#zenless-zone-zero)
  - [Playable agents](#playable-agents)
  - [Shader features](#shader-features)
  - [W-Engines](#w-engines)
  - [Bangboo](#bangboo)
  - [NPCs and creatures](#npcs-and-creatures)
  - [Post processing](#post-processing)
  - [Character LUT grade](#character-lut-grade)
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
  <tr><td align="center"><img src="assets/games/genshin.webp" width="40" height="40" alt="Genshin Impact"></td><td>Genshin Impact</td><td>In development</td></tr>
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

Need a model to use with the shaders? Download models from the **[HJT Studio website](https://hjtstudio.com/)**, then point HJT_Shaders' *Model folder* at the downloaded folder and press **Import + Apply Shader**.

The website is also the home of HJT Studio's other projects and news.

---

## Installation

**Requirements**

- [Blender **5.3**](https://www.blender.org/download/) or newer
- [HJT FBX+](https://github.com/Jideeh1/HJT-FBX-PLUS), the companion importer for game FBX files. HJT_Shaders offers to install it for you.
- Online access enabled in Blender (`Edit > Preferences > System > Network > Allow Online Access`), for the game data, HJT FBX+ and updates

**Steps**

1. Download `hjt_shaders-<version>.zip` from the [latest release](https://github.com/GladiusTyrfing/HJT_Shaders/releases/latest).
2. In Blender: `Edit > Preferences > Get Extensions`, open the menu at the top right and choose **Install from Disk**, then pick the zip.
3. Open the 3D viewport sidebar (`N`) and select the **HJT_Shaders** tab.
4. If HJT FBX+ is not installed yet, a message asks for it. Press **Install HJT FBX+**: the latest release is downloaded from its GitHub page and installed.
5. Choose a game and press **Download** next to *Game data not downloaded*. The data (LUTs, matcaps, reflection panoramas, tonemap LUTs and per-character data) is fetched from this repository and checked file by file.

---

## Quick start

1. **Game**: pick the game in the panel.
2. **Model folder**: pick the folder of an exported model (the FBX and its textures).
3. Press **Import + Apply Shader**. The model is imported with HJT FBX+. For a model that is already in the scene, select it and press **Apply to Selected**.
4. The character appears in the **Characters** list. Use the eye button to show it, and the refresh button to rebuild it.
5. The **Agent** section shows who it is: the add-on recognises every playable agent and their outfits from the model name, and loads that agent's extra game data.
5. Rotate the sun with **Light > Rotation**. Everything else is a toggle or a slider in the panel.

Nothing in the panel recompiles the shader: rotating the light, switching features and moving sliders update instantly.

---

## Zenless Zone Zero

The ZZZ profile rebuilds the game's character, weapon and scene shaders node for node, using the same textures, material values and vertex data as the game.

### Playable agents

<table>
  <tr>
    <td align="center"><img src="assets/renders/Playables_4.webp" width="300"><br><sub>Ellen</sub></td>
    <td align="center"><img src="assets/renders/Playables_3.webp" width="300"><br><sub>Zhu Yuan</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders/Playables_2.webp" width="300"><br><sub>Evelyn</sub></td>
    <td align="center"><img src="assets/renders/Playables_1.webp" width="300"><br><sub>Ban Yue</sub></td>
  </tr>
</table>

The add-on ships a list of every playable agent and outfit. Imported models are recognised from their names, and agents with extra game data (signature W-Engine glow, forms) get it automatically.

### Shader features

#### Toon lighting

- **Five material IDs per material**, read from the game's data texture. Every ID has its own shadow colour, shallow (mid-tone) colour, band softness, specular colour and matcap settings, exactly as in the game.
- **Lit, shallow and shadow bands** with the game's smoothing, front-light and SSS terms.
- **Cloth shading** and **SSS** toggles.
- **Self Shadow** and **Cast Shadow**: the character shadows itself, other objects shadow the character. **Soft Shadows** blurs the shadow edge.

#### Face

- **Face SDF shadows**: the game's face shadow map, driven by the sun direction relative to the head, so the nose and cheek shadows move like in the game.
- **Hair shadow on face**: the screen-space shadow the fringe casts on the forehead, with an X/Y/Z offset per character.
- **See-through fringe**: eyes and brows show through the hair like in the game, with strength, front and up limits.
- **Eyes** and **nose line** as separate game passes, including the eye shadow under the upper lid.

#### Highlights and metallics

<table>
  <tr>
    <td align="center"><img src="assets/renders/Metalics_1.webp" width="300"><br><sub>Leather and latex</sub></td>
    <td align="center"><img src="assets/renders/Metalics_2.webp" width="300"><br><sub>Metal armour</sub></td>
  </tr>
</table>

- **Specular**: game GGX and toon specular with hair highlight shapes.
- **MatCap**: up to five matcap slots per material (per material ID), with colour and alpha burst, blend modes, refraction and scrolling. Metal, leather and latex get their look from these.
- **Rim light**: the game's back and side rim, tinted by the light and ambient colours.

#### Emission

- **Emission** from the game's emission mask.
- **Custom emission**: add your own glow texture to any character from the panel, optionally masked by the texture's alpha.

#### Outlines

- Game inverted-hull outlines: width and depth push from the model's vertex colours, smoothed outline normals from the model's UV1, colour per material ID.
- Width follows the camera distance and works in perspective and orthographic views.
- One toggle and a width slider for every character.

#### Forms and screen faces

- **Forms**: characters with several forms or outfit states switch with one button (meshes, material variants and hair shadow follow).
- **Screen faces**: characters with a screen for a face play the game's emotion atlases, and the emotion can be keyframed.

### W-Engines

<table>
  <tr>
    <td align="center"><img src="assets/renders/W-Engines_2.webp" width="300"><br><sub>Joyau Doré</sub></td>
    <td align="center"><img src="assets/renders/W-Engines_1.webp" width="300"><br><sub>Qingming Birdcage</sub></td>
  </tr>
</table>

- The game's weapon shader: reflection panorama sampled at the game's mip levels, matcap with refraction, GGX and toon specular with the game's area-light highlight, optional HDR.

**Signature W-Engine glow**

<table>
  <tr>
    <td align="center"><img src="assets/renders/With_W-Engine_Off.webp" width="300"><br><sub>Off</sub></td>
    <td align="center"><img src="assets/renders/With_W-Engine_On.webp" width="300"><br><sub>On</sub></td>
  </tr>
</table>

- Agents glow when they hold their own signature W-Engine. The add-on recreates that secondary emission layer from the game data, with strength and colour controls.

### Bangboo

<table>
  <tr>
    <td align="center"><img src="assets/renders/Bangboo_Normal.webp" width="200"><br><sub>Normal</sub></td>
    <td align="center"><img src="assets/renders/Bangboo_Happy.webp" width="200"><br><sub>Happy</sub></td>
    <td align="center"><img src="assets/renders/Bangboo_Angry.webp" width="200"><br><sub>Angry</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders/Bangboo_Angry2.webp" width="200"><br><sub>Angry 2</sub></td>
    <td align="center"><img src="assets/renders/Bangboo_Sad.webp" width="200"><br><sub>Sad</sub></td>
    <td align="center"><img src="assets/renders/Bangboo_Sluggish.webp" width="200"><br><sub>Sluggish</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders/Bangboo_Surprise.webp" width="200"><br><sub>Surprise</sub></td>
    <td align="center"><img src="assets/renders/Bangboo_Fear.webp" width="200"><br><sub>Fear</sub></td>
    <td align="center"><img src="assets/renders/Bangboo_XX.webp" width="200"><br><sub>Knocked out</sub></td>
  </tr>
</table>

- **Expression switcher**: every Bangboo eye expression from the model, one click each, keyframeable for animation.

### NPCs and creatures

<table>
  <tr>
    <td align="center"><img src="assets/renders/Crowd_NPC_1.webp" width="300"><br><sub>Crowd NPC</sub></td>
    <td align="center"><img src="assets/renders/Crowd_NPC_2.webp" width="300"><br><sub>Crowd NPC</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders/NPC_1.webp" width="300"><br><sub>Bertha</sub></td>
    <td align="center"><img src="assets/renders/NPC_2.webp" width="300"><br><sub>Orange Tabby</sub></td>
  </tr>
</table>

- NPCs, enemies and creatures use the same character shader as agents.
- **Crowd dye**: crowd NPCs get their colour variations from the game's channel mixer and UV4 masks.
- Props and vehicles use the game's scene PBR shader.

### Post processing

<table>
  <tr>
    <td align="center"><img src="assets/renders/With_Bloom_Off.webp" width="300"><br><sub>Bloom off</sub></td>
    <td align="center"><img src="assets/renders/With_Bloom_On.webp" width="300"><br><sub>Bloom on</sub></td>
  </tr>
</table>

Set up automatically in the compositor and shown live in the viewport:

- **Game tonemap**: the game's UberPost colour LUTs, with a choice of scene LUT and exposure.
- **Bloom**: the game's bloom chain with its in-world and menu presets, threshold and strength.
- **Hair shadow** pass for the face, anti-aliased and softened like in the game.

### Character LUT grade

The game's own colour grading LUTs, applied to the characters only, with mix, exposure and tint controls. Every LUT the game ships is included. Same frame, one LUT per image:

<details>
<summary><b>Login and other</b> (4)</summary>
<br>

<table>
  <tr>
    <td align="center"><img src="assets/renders/LUT_1.webp" width="150"><br><sub>MainCityWorkshop</sub></td>
    <td align="center"><img src="assets/renders/LUT_2.webp" width="150"><br><sub>AnimePalette lut</sub></td>
    <td align="center"><img src="assets/renders/LUT_3.webp" width="150"><br><sub>GeppettoBossFight sRGB LUT</sub></td>
    <td align="center"><img src="assets/renders/LUT_4.webp" width="150"><br><sub>NavMapColorCorrection0418</sub></td>
  </tr>
</table>

</details>

<details>
<summary><b>Photo mode</b> (16)</summary>
<br>

<table>
  <tr>
    <td align="center"><img src="assets/renders/LUT_5.webp" width="150"><br><sub>Concert</sub></td>
    <td align="center"><img src="assets/renders/LUT_6.webp" width="150"><br><sub>ConstructionSite</sub></td>
    <td align="center"><img src="assets/renders/LUT_7.webp" width="150"><br><sub>MainCity 01</sub></td>
    <td align="center"><img src="assets/renders/LUT_8.webp" width="150"><br><sub>MainCity 02</sub></td>
    <td align="center"><img src="assets/renders/LUT_9.webp" width="150"><br><sub>MainCity 03</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders/LUT_10.webp" width="150"><br><sub>MainCity 04</sub></td>
    <td align="center"><img src="assets/renders/LUT_11.webp" width="150"><br><sub>MainCity 05</sub></td>
    <td align="center"><img src="assets/renders/LUT_12.webp" width="150"><br><sub>MainCity 06</sub></td>
    <td align="center"><img src="assets/renders/LUT_13.webp" width="150"><br><sub>MainCity 07</sub></td>
    <td align="center"><img src="assets/renders/LUT_14.webp" width="150"><br><sub>MainCity 08</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders/LUT_15.webp" width="150"><br><sub>MainCity 10</sub></td>
    <td align="center"><img src="assets/renders/LUT_16.webp" width="150"><br><sub>MainCity 11</sub></td>
    <td align="center"><img src="assets/renders/LUT_17.webp" width="150"><br><sub>Metro</sub></td>
    <td align="center"><img src="assets/renders/LUT_18.webp" width="150"><br><sub>OuterRing</sub></td>
    <td align="center"><img src="assets/renders/LUT_19.webp" width="150"><br><sub>SkyScraper</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders/LUT_20.webp" width="150"><br><sub>port</sub></td>
  </tr>
</table>

</details>

<details>
<summary><b>Scenes</b> (28)</summary>
<br>

<table>
  <tr>
    <td align="center"><img src="assets/renders/LUT_21.webp" width="150"><br><sub>12 RTX</sub></td>
    <td align="center"><img src="assets/renders/LUT_22.webp" width="150"><br><sub>Beach DuskSunny</sub></td>
    <td align="center"><img src="assets/renders/LUT_23.webp" width="150"><br><sub>Beach MidnightSunny</sub></td>
    <td align="center"><img src="assets/renders/LUT_24.webp" width="150"><br><sub>Beach MorningSunny</sub></td>
    <td align="center"><img src="assets/renders/LUT_25.webp" width="150"><br><sub>Beach NoonSunny</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders/LUT_26.webp" width="150"><br><sub>DataCenter</sub></td>
    <td align="center"><img src="assets/renders/LUT_27.webp" width="150"><br><sub>HandOffice Noon 01 2</sub></td>
    <td align="center"><img src="assets/renders/LUT_28.webp" width="150"><br><sub>HiveLord Part1</sub></td>
    <td align="center"><img src="assets/renders/LUT_29.webp" width="150"><br><sub>HivelordPart1 03</sub></td>
    <td align="center"><img src="assets/renders/LUT_30.webp" width="150"><br><sub>Port ExtrmeRain 3</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders/LUT_31.webp" width="150"><br><sub>ReverbArena</sub></td>
    <td align="center"><img src="assets/renders/LUT_32.webp" width="150"><br><sub>ReverbArena Dusk CC 4</sub></td>
    <td align="center"><img src="assets/renders/LUT_33.webp" width="150"><br><sub>Roscaelifer DuskRainy</sub></td>
    <td align="center"><img src="assets/renders/LUT_34.webp" width="150"><br><sub>Roscaelifer DuskSunny</sub></td>
    <td align="center"><img src="assets/renders/LUT_35.webp" width="150"><br><sub>Roscaelifer MidnightRainy</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders/LUT_36.webp" width="150"><br><sub>Roscaelifer MidnightSunny</sub></td>
    <td align="center"><img src="assets/renders/LUT_37.webp" width="150"><br><sub>Roscaelifer MorningRainy</sub></td>
    <td align="center"><img src="assets/renders/LUT_38.webp" width="150"><br><sub>Roscaelifer MorningSunny</sub></td>
    <td align="center"><img src="assets/renders/LUT_39.webp" width="150"><br><sub>Roscaelifer NoonRainy</sub></td>
    <td align="center"><img src="assets/renders/LUT_40.webp" width="150"><br><sub>Roscaelifer NoonSunny</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders/LUT_41.webp" width="150"><br><sub>Suburbs DuskSunny</sub></td>
    <td align="center"><img src="assets/renders/LUT_42.webp" width="150"><br><sub>Suburbs NoonSunny</sub></td>
    <td align="center"><img src="assets/renders/LUT_43.webp" width="150"><br><sub>WhitField Underground</sub></td>
    <td align="center"><img src="assets/renders/LUT_44.webp" width="150"><br><sub>WhitField Underground Cloudy</sub></td>
    <td align="center"><img src="assets/renders/LUT_45.webp" width="150"><br><sub>Whitfield DuskSunny</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders/LUT_46.webp" width="150"><br><sub>Whitfield MidnightSunny</sub></td>
    <td align="center"><img src="assets/renders/LUT_47.webp" width="150"><br><sub>Whitfield MorningSunny</sub></td>
    <td align="center"><img src="assets/renders/LUT_48.webp" width="150"><br><sub>Whitfield NoonSunny</sub></td>
  </tr>
</table>

</details>

<details>
<summary><b>Weather</b> (17)</summary>
<br>

<table>
  <tr>
    <td align="center"><img src="assets/renders/LUT_49.webp" width="150"><br><sub>Afternoon Fog</sub></td>
    <td align="center"><img src="assets/renders/LUT_50.webp" width="150"><br><sub>Afternoon Overcast</sub></td>
    <td align="center"><img src="assets/renders/LUT_51.webp" width="150"><br><sub>Afternoon Rainy</sub></td>
    <td align="center"><img src="assets/renders/LUT_52.webp" width="150"><br><sub>Afternoon Storm</sub></td>
    <td align="center"><img src="assets/renders/LUT_53.webp" width="150"><br><sub>Afternoon Sunny</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders/LUT_54.webp" width="150"><br><sub>Evening Fog</sub></td>
    <td align="center"><img src="assets/renders/LUT_55.webp" width="150"><br><sub>Evening Overcast</sub></td>
    <td align="center"><img src="assets/renders/LUT_56.webp" width="150"><br><sub>Evening Rainy</sub></td>
    <td align="center"><img src="assets/renders/LUT_57.webp" width="150"><br><sub>Evening Sunny</sub></td>
    <td align="center"><img src="assets/renders/LUT_58.webp" width="150"><br><sub>Event</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders/LUT_59.webp" width="150"><br><sub>Night Fog</sub></td>
    <td align="center"><img src="assets/renders/LUT_60.webp" width="150"><br><sub>Night Overcast</sub></td>
    <td align="center"><img src="assets/renders/LUT_61.webp" width="150"><br><sub>Night Rainy</sub></td>
    <td align="center"><img src="assets/renders/LUT_62.webp" width="150"><br><sub>Night Sunny</sub></td>
    <td align="center"><img src="assets/renders/LUT_63.webp" width="150"><br><sub>Zero Lv1</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/renders/LUT_64.webp" width="150"><br><sub>Zero Lv2</sub></td>
    <td align="center"><img src="assets/renders/LUT_65.webp" width="150"><br><sub>Zero Lv3</sub></td>
  </tr>
</table>

</details>

---

## Performance

- Feature toggles are **Switch** nodes: a feature that is off is removed from the compiled shader and costs nothing.
- Rotating the sun, toggling features and moving sliders **never recompile** shaders. Values reach the shader through object, scene and light data instead of being written into every material.
- All characters share the same shader groups, so adding more characters does not add more shaders to compile.

---

## Known issues

- **Beta and test models**: models taken from beta or test builds of a game can be missing data the shader relies on, for example the UV1 channel that holds the smoothed outline normals. The add-on fills in what it can (missing outline normals are rebuilt from the mesh), but such models can still show uneven outlines or other small differences from the game.
- **Exports without vertex colours or extra UV channels** show the same kind of differences. Export models with all UV channels and vertex colours.

Found something else? Report it on [Discord](https://discord.gg/J4p9EmasYF) with a screenshot and the model name.

---

## Updating

- **Add-on**: HJT_Shaders updates itself from this repository. It checks once a day when Blender starts (switch this off in the add-on preferences), or press **Check for Updates** in the panel's *Addon* section. When an update is shown, press **Update**: only the changed files are downloaded, checked and installed, and the add-on reloads. Your scenes keep working.
- **Game data**: press the refresh button next to *Game data ready* in the panel. Only changed files are downloaded.

---

## Community and support

<p align="center">
  <a href="https://discord.gg/J4p9EmasYF"><img src="https://img.shields.io/badge/Join%20the%20HJT%20Studio%20Discord-5865F2?style=for-the-badge&logo=discord&logoColor=white" alt="Join the HJT Studio Discord"></a>
</p>

Everything happens on the [HJT Studio Discord](https://discord.gg/J4p9EmasYF): questions, help with a model, bug reports, feature ideas, showcases of your renders, and news about updates and new game profiles. The Discord button in the add-on's panel opens the server too.

**Reporting a bug?** Include these and it gets fixed much faster:

- Blender version and HJT_Shaders version (shown in the panel's *Addon* section)
- The game and the model (character, weapon or prop)
- What you did, what you expected and what you saw
- A screenshot or render, and any error message from the Info bar or *Window > Toggle System Console*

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
