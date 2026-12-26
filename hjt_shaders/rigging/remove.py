from . import body
from . import util


def _strip_actions(strips):
    for s in strips:
        if s.action is not None:
            yield s.action
        yield from _strip_actions(s.strips)


def _actions(rig):
    for ad in (rig.animation_data, rig.data.animation_data):
        if ad is None:
            continue
        if ad.action is not None:
            yield ad.action
        for t in ad.nla_tracks:
            yield from _strip_actions(t.strips)


def remove_rig(context, col):
    if not body.has_rig(col):
        return []
    if body.lost(col):
        raise body.RigError("The original armature is no longer in this file, so there is nothing to go back to. The rig was left as it is")
    rigs = body.rigs_of(col)
    vl = context.view_layer
    was_active = vl.objects.active in rigs
    kept = []
    with util.kept_state(context):
        for rig in rigs:
            for act in _actions(rig):
                if act.library is None:
                    act.use_fake_user = True
                if act.name not in kept:
                    kept.append(act.name)
        arm = body.strip(col)
    if was_active and arm is not None and arm.name in vl.objects:
        vl.objects.active = arm
        arm.select_set(True)
    return kept
