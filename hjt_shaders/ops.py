import inspect
import traceback

import bpy

from . import core, gamedata, logs


def _settings(context):
    return context.scene.hjt_shaders


def _missing_data(op, p):
    if gamedata.ready(p.ID):
        return False
    if gamedata.sync(p.ID):
        op.report({"INFO"}, "Downloading %s game data first. Press again when the download has finished" % p.NAME)
    else:
        st = gamedata.status(p.ID)
        op.report({"ERROR"}, st.error or "%s game data is still downloading" % p.NAME)
    return True


class HJT_OT_data_sync(bpy.types.Operator):
    bl_idname = "hjt_shaders.data_sync"
    bl_label = "Download Game Data"
    bl_description = ("Download this game's data from GitHub (textures, LUTs, character data). "
                      "Later runs only fetch files that changed")
    game: bpy.props.StringProperty()

    def execute(self, context):
        pid = self.game or _settings(context).game
        if not gamedata.sync(pid):
            st = gamedata.status(pid)
            if st.error:
                self.report({"ERROR"}, st.error)
                return {"CANCELLED"}
        return {"FINISHED"}


class HJT_OT_detect(bpy.types.Operator):
    bl_idname = "hjt_shaders.detect"
    bl_label = "Detect Game"
    bl_description = "Pick the game profile that matches the model folder"

    def execute(self, context):
        s = _settings(context)
        try:
            folder = core.resolve_source(s.model_dir)
        except RuntimeError as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        p = core.detect(folder)
        if not p:
            self.report({"WARNING"}, "No game profile recognises this folder")
            return {"CANCELLED"}
        s.game = p.ID
        self.report({"INFO"}, "Detected: " + p.NAME)
        return {"FINISHED"}


class HJT_OT_apply(bpy.types.Operator):
    bl_idname = "hjt_shaders.apply"
    bl_label = "Import + Apply Shader"
    bl_description = "Import the model in the folder (if not already in the scene) and apply the game's shader"

    def execute(self, context):
        s = _settings(context)
        p = core.get(s.game)
        if not p:
            self.report({"ERROR"}, "Pick a game")
            return {"CANCELLED"}
        try:
            folder = core.resolve_source(s.model_dir)
        except Exception as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}
        if _missing_data(self, p):
            return {"CANCELLED"}
        try:
            if "then" in inspect.signature(p.apply).parameters:
                name, info = p.apply(context, folder, then=_finish_apply)
            else:
                name, info = p.apply(context, folder)
        except Exception as e:
            traceback.print_exc()
            logs.error("%s failed (%s)" % (self.bl_label, getattr(_settings(context), "model_dir", "")), e)
            self.report({"ERROR"}, "%s: %s" % (type(e).__name__, e))
            return {"CANCELLED"}
        if info and info.get("pending"):
            self.report({"INFO"}, "%s: %s, the shader is applied when it finishes" % (name, info["pending"]))
            return {"FINISHED"}
        saved = _finish_apply(name, info)
        self.report({"INFO"}, "%s: %s%s" % (p.NAME, name, " (saved)" if saved else ""))
        return {"FINISHED"}


def _finish_apply(name, info):
    s = bpy.context.scene.hjt_shaders
    s.character = name
    _after(info)
    saved = s.save_after and core.save_if_saved()
    for k, v in (info or {}).items():
        print("[HJT_Shaders]", k, v)
    from . import net
    net.redraw()
    return saved


def _after(info):
    if info is not None:
        info["lights"] = core.link_game_lights()
        info["merged_groups"] = core.merge_duplicate_groups()


class HJT_OT_apply_existing(bpy.types.Operator):
    bl_idname = "hjt_shaders.apply_existing"
    bl_label = "Apply to Selected"
    bl_description = ("Apply the game's shader to a model already in the scene: select its objects (or its armature), "
                      "set Model Folder to its export folder (for the material files and textures), then click")

    @classmethod
    def poll(cls, context):
        return bool(context.selected_objects)

    def execute(self, context):
        s = _settings(context)
        p = core.get(s.game)
        if not p:
            self.report({"ERROR"}, "Pick a game")
            return {"CANCELLED"}
        try:
            folder = core.resolve_source(s.model_dir)
        except Exception as e:
            self.report({"ERROR"}, "Set Model to the model's export folder or archive (material .json files and textures): %s" % e)
            return {"CANCELLED"}
        if _missing_data(self, p):
            return {"CANCELLED"}
        col = core.target_collection(context)
        if not col:
            self.report({"ERROR"}, "Select the model's objects first")
            return {"CANCELLED"}
        try:
            name, info = core.apply_existing(p, context, folder, col)
        except Exception as e:
            traceback.print_exc()
            logs.error("%s failed (%s)" % (self.bl_label, getattr(_settings(context), "model_dir", "")), e)
            self.report({"ERROR"}, "%s: %s" % (type(e).__name__, e))
            return {"CANCELLED"}
        s.character = name
        _after(info)
        saved = s.save_after and core.save_if_saved()
        self.report({"INFO"}, "%s: %s%s" % (p.NAME, name, " (saved)" if saved else ""))
        for k, v in (info or {}).items():
            print("[HJT_Shaders]", k, v)
        return {"FINISHED"}


class HJT_OT_char_visible(bpy.types.Operator):
    bl_idname = "hjt_shaders.char_visible"
    bl_label = "Show / Hide Character"
    bl_description = "Show or hide this character in the scene; the other characters stay as they are"
    bl_options = {"UNDO"}
    name: bpy.props.StringProperty()

    def execute(self, context):
        core.set_char_visible(self.name, not core.char_visible(self.name))
        return {"FINISHED"}


class HJT_OT_cleanup(bpy.types.Operator):
    bl_idname = "hjt_shaders.cleanup"
    bl_label = "Merge Duplicate Shader Groups"
    bl_description = ("Point every material at one shared copy of each shader node group (removes 'ZZZ ... .001' copies "
                      "made by appending characters from other files) and relink each game's light to its own characters")

    def execute(self, context):
        merged = core.merge_duplicate_groups()
        core.link_game_lights()
        self.report({"INFO"}, "Merged %d duplicate group(s)" % len(merged))
        return {"FINISHED"}


class HJT_OT_rebuild(bpy.types.Operator):
    bl_idname = "hjt_shaders.rebuild"
    bl_label = "Rebuild All"
    bl_description = ("Update every character of this game: only what changed is rebuilt (fast). "
                      "Force: rebuild everything and reset all material values to the game data (slow, recompiles every shader)")
    hard: bpy.props.BoolProperty(name="Force", default=False)

    def execute(self, context):
        p = core.get(_settings(context).game)
        if not p or _missing_data(self, p):
            return {"CANCELLED"}
        try:
            try:
                info = p.rebuild(context, hard=self.hard)
            except TypeError:
                info = p.rebuild(context)
        except Exception as e:
            traceback.print_exc()
            logs.error("%s failed (%s)" % (self.bl_label, getattr(_settings(context), "model_dir", "")), e)
            self.report({"ERROR"}, "%s: %s" % (type(e).__name__, e))
            return {"CANCELLED"}
        _after(info)
        print("[HJT_Shaders] rebuild", info)
        saved = _settings(context).save_after and core.save_if_saved()
        self.report({"INFO"}, "Rebuilt %s%s" % (p.NAME, " (saved)" if saved else ""))
        return {"FINISHED"}


class HJT_OT_reload(bpy.types.Operator):
    bl_idname = "hjt_shaders.reload"
    bl_label = "Reload Addon"
    bl_description = "Reload the addon from its source folder now"

    def execute(self, context):
        from . import dev_reload
        bpy.app.timers.register(dev_reload.do_reload, first_interval=0.05)
        return {"FINISHED"}


class HJT_OT_open_folder(bpy.types.Operator):
    bl_idname = "hjt_shaders.open_folder"
    bl_label = "Open Addon Folder"
    bl_description = "Open the addon's source folder in Explorer"

    def execute(self, context):
        bpy.ops.wm.path_open(filepath=core.ROOT)
        return {"FINISHED"}


class HJT_OT_update_check(bpy.types.Operator):
    bl_idname = "hjt_shaders.update_check"
    bl_label = "Check for Updates"
    bl_description = "Look on GitHub for newer add-on code"

    def execute(self, context):
        from . import updater
        updater.check()
        return {"FINISHED"}


class HJT_OT_update_install(bpy.types.Operator):
    bl_idname = "hjt_shaders.update_install"
    bl_label = "Update Now"
    bl_description = "Download the changed add-on files from GitHub and reload the add-on"

    def execute(self, context):
        from . import updater
        if not updater.update():
            if updater.JOB.error:
                self.report({"ERROR"}, updater.JOB.error)
            return {"CANCELLED"}
        return {"FINISHED"}


class HJT_OT_update_popup(bpy.types.Operator):
    bl_idname = "hjt_shaders.update_popup"
    bl_label = "HJT_Shaders Update"
    bl_description = "A newer version of HJT_Shaders is on GitHub"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=560, title="HJT_Shaders update available",
                                                          confirm_text="Update Now")

    def draw(self, context):
        from . import changelog, updater
        j = updater.JOB
        info = j.info or {}
        l = self.layout
        l.label(text="A new update for HJT_Shaders is on GitHub", icon="INFO")
        if info.get("date"):
            l.label(text="Published %s" % info["date"], icon="TIME")
        if j.notes:
            for e in j.notes:
                changelog.draw_entry(l, e)
        elif info.get("message"):
            l.box().label(text=info["message"].splitlines()[0][:90], icon="TEXT")
        l.label(text="Click Update Now to install it, or update later from the HJT_Shaders panel.")

    def execute(self, context):
        from . import updater
        if not updater.update():
            if updater.JOB.error:
                self.report({"ERROR"}, updater.JOB.error)
            return {"CANCELLED"}
        return {"FINISHED"}


class HJT_OT_fbx_plus_install(bpy.types.Operator):
    bl_idname = "hjt_shaders.fbx_plus_install"
    bl_label = "Install HJT FBX+"
    bl_description = "Download the latest HJT FBX+ release from GitHub and install it as an extension"

    def execute(self, context):
        from . import deps
        if not deps.install():
            if deps.JOB.error:
                self.report({"ERROR"}, deps.JOB.error)
            return {"CANCELLED"}
        return {"FINISHED"}


classes = (HJT_OT_data_sync, HJT_OT_detect, HJT_OT_apply, HJT_OT_apply_existing, HJT_OT_char_visible, HJT_OT_cleanup, HJT_OT_rebuild, HJT_OT_reload,
           HJT_OT_open_folder, HJT_OT_update_check, HJT_OT_update_install, HJT_OT_update_popup,
           HJT_OT_fbx_plus_install)


def register():
    from . import deps, updater
    for c in classes:
        bpy.utils.register_class(c)
    if not bpy.app.background:
        bpy.app.timers.register(updater.auto_check, first_interval=3.0, persistent=True)
        deps.remind()


def unregister():
    from . import updater
    if bpy.app.timers.is_registered(updater.auto_check):
        bpy.app.timers.unregister(updater.auto_check)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
