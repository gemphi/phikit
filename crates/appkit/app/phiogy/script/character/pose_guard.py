"""The pose guard: a struck move may never break the character. The rig itself is the
one owner of what a joint allows - its designer authored LIMIT_ROTATION constraints on
every joint that matters (the elbow a hinge, x -10..120 and no twist; the torso's turn
within 20; the head within 25) - but act.py lets those limits go while it strikes
(`freed`), so a bad row can fold an elbow backward or spin a head round. This module
reads the rig's own limits, says what a move breaks, and arms the limits again after a
strike so the evaluated pose is clamped to them - as the momentum reference clamps
joint parameters to their ranges (reference/momentum .../character/parameter_limits.h,
`applyPassiveJointParameterLimits`: limits are data on the character, the solver works
inside them), and as the Apple skeletons never let an editor break a figure.

The heel control (foot_heel_ik) stays out of the guard: its turn is the house's own
shoe machinery (heel.py; the lady heel stands at 52), not a pose's anatomy. Location
limits also stay as the pipeline leaves them: reach is the IK chain's business, and
heel.py frees the torso's height limit by design.

    python -I pose_guard.py TABLE [move ...] [--lady]   each move's breaks, in degrees

For a runner: told(rig) - the limits; broken(rig) - what the pose now breaks;
armed(rig) - the rotation limits re-armed (count), the next update clamps."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import table

SPARED = ('foot_heel_ik',)  # shoe machinery, not anatomy
AXIS = 'xyz'


def told(rig):
    """The rig's own rotation limits: bone name to axis to (min, max), degrees - only
    the axes the designer flagged, only bones the guard watches."""
    out = {}
    for bone in rig.pose.bones:
        if bone.name.startswith(SPARED):
            continue
        for c in bone.constraints:
            if c.type != 'LIMIT_ROTATION':
                continue
            axes = {}
            for axis in AXIS:
                if getattr(c, 'use_limit_%s' % axis):
                    axes[axis] = (math.degrees(getattr(c, 'min_%s' % axis)), math.degrees(getattr(c, 'max_%s' % axis)))
            if axes:
                out[bone.name] = axes
    return out


def held(bone):
    """A posed bone's own rotation, degrees about x, y, z - what the limits judge."""
    return [math.degrees(a) for a in bone.matrix_basis.to_euler('XYZ')]


def broken(rig, known=None, slack=1.0):
    """What the pose as struck breaks: (bone, axis, value, min, max, over) for every
    watched axis more than `slack` degrees outside its range."""
    known = known or told(rig)
    out = []
    for name, axes in known.items():
        value = held(rig.pose.bones[name])
        for axis, (low, high) in axes.items():
            v = value[AXIS.index(axis)]
            if v < low - slack or v > high + slack:
                out.append((name, axis, v, low, high, v - high if v > high else v - low))
    return out


def armed(rig):
    """The rotation limits armed again (act.freed mutes them): how many. The next
    depsgraph update evaluates the pose clamped to them."""
    count = 0
    for bone in rig.pose.bones:
        if bone.name.startswith(SPARED):
            continue
        for c in bone.constraints:
            if c.type == 'LIMIT_ROTATION' and c.mute:
                c.mute = False
                count += 1
    return count


def run(name, names, lady_rig):
    import bpy
    import act
    import heel
    if lady_rig:
        import lady
        import lady_heel
        lady.ready()
        _, rig = lady.opened()
        turn = lady_heel.TURN
    else:
        source = table.source()
        bpy.ops.wm.open_mainfile(filepath=str(source['work'] / 'character-set.blend'), load_ui=False)
        rig = bpy.data.objects[source['rig']]
        turn = 0.0
    known = told(rig)
    print('pose-guard: %d joints watched (the rig authors the ranges)' % len(known))
    for move, rows in act.moves(name).items():
        if names and move not in names:
            continue
        act.struck(rig, rows, turn)
        bpy.context.view_layer.update()
        found = broken(rig, known)
        if not found:
            print('%-16s holds' % move)
        for bone, axis, v, low, high, over in sorted(found, key=lambda f: -abs(f[5])):
            print('%-16s BREAK %-16s %s %+7.1f  allowed %+.0f..%+.0f  over %+6.1f' % (move, bone, axis, v, low, high, over))
        sys.stdout.flush()


if __name__ == '__main__':
    words = sys.argv[1:]
    run(words[0] if words else 'act', [w for w in words[1:] if not w.startswith('--')], '--lady' in words)
