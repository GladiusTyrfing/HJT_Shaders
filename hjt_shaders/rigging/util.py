from contextlib import contextmanager

import bpy

from .. import core


def _layer_collection(lc, col):
    if lc.collection == col:
        return lc
    for c in lc.children:
        hit = _layer_collection(c, col)
        if hit:
            return hit
    return None


def layer_collection(context, col):
    return _layer_collection(context.view_layer.layer_collection, col)


def listed_once(ob):
    for c in list(ob.users_collection):
        if sum(o == ob for o in c.objects) > 1:
            spare = bpy.data.objects.new("HJT Spare", None)
            c.objects.link(spare)
            bpy.data.objects.remove(spare)


def outliner_spot(col, objects):
    spots = [l.sort_index for o, l in zip(col.objects, getattr(col, "collection_objects", ())) if o in objects and hasattr(l, "sort_index")]
    return min((s for s in spots if s >= 0), default=-1)


def outliner_place(col, spot, objects):
    links = list(zip(col.objects, getattr(col, "collection_objects", ()))) + list(zip(col.children, getattr(col, "collection_children", ())))
    if not links or not hasattr(links[0][1], "sort_index"):
        return
    if spot >= 0:
        for x, l in links:
            if x not in objects and l.sort_index >= spot:
                l.sort_index += len(objects)
        for x, l in links:
            if x in objects:
                l.sort_index = spot + objects.index(x)
    p = core.get(col.get("gs_game"))
    core.subs_last(col, getattr(p, "SUB_ORDER", None))


def take_over(old, new):
    listed_once(old)
    theirs = set(new.users_collection)
    for c in list(old.users_collection):
        if c in theirs:
            c.objects.unlink(old)
    old.user_remap(new)
    listed_once(new)


@contextmanager
def kept_state(context):
    vl = context.view_layer
    act = vl.objects.active
    act_name = act.name if act else None
    mode = act.mode if act else "OBJECT"
    sel = [o.name for o in context.selected_objects]
    cur = context.scene.cursor
    cursor = (cur.location.copy(), cur.rotation_euler.copy())
    alc_name = vl.active_layer_collection.collection.name if vl.active_layer_collection else None
    bones = {}
    if act and act.type == "ARMATURE" and act.pose:
        bones = {pb.name: pb.select for pb in act.pose.bones if hasattr(pb, "select")}
    act = None
    if act_name and mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    try:
        yield
    finally:
        now = vl.objects.active
        if now is not None and now.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        for o in list(context.selected_objects):
            o.select_set(False)
        for n in sel:
            o = bpy.data.objects.get(n)
            if o is not None and o.name in vl.objects:
                o.select_set(True)
        back = bpy.data.objects.get(act_name) if act_name else None
        if back is not None and back.name not in vl.objects:
            back = None
        vl.objects.active = back
        cur.location, cur.rotation_euler = cursor
        lc = None
        if alc_name:
            c = bpy.data.collections.get(alc_name)
            lc = vl.layer_collection if alc_name == context.scene.collection.name else (layer_collection(context, c) if c else None)
        if lc is not None:
            vl.active_layer_collection = lc
        if back is not None and mode != "OBJECT" and back.visible_get():
            bpy.ops.object.mode_set(mode=mode)
            if bones and back.pose:
                for n, s in bones.items():
                    pb = back.pose.bones.get(n)
                    if pb is not None:
                        pb.select = s


def rest(arm, name):
    b = arm.data.bones[name]
    return b.head_local.copy(), b.tail_local.copy(), b.matrix_local.col[2].to_3d().normalized()


def shown(meshes):
    return [o for o in meshes if not o.hide_viewport] or meshes


def put_away(context, col, away=True):
    lc = layer_collection(context, col)
    if lc is not None and lc.exclude != away:
        lc.exclude = away
    col.hide_viewport = col.hide_render = away


def link_new_collection(context, parent, name, exclude=False):
    col = bpy.data.collections.new(name)
    parent.children.link(col)
    if exclude:
        lc = layer_collection(context, col)
        if lc is not None:
            lc.exclude = True
    return col


@contextmanager
def editing(context, obj, mode="EDIT"):
    vl = context.view_layer
    vl.objects.active = obj
    obj.select_set(True)
    with context.temp_override(active_object=obj, object=obj, selected_objects=[obj], selected_editable_objects=[obj]):
        bpy.ops.object.mode_set(mode=mode)
        try:
            yield obj
        finally:
            bpy.ops.object.mode_set(mode="OBJECT")
