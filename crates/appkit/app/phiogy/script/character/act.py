"""The singer's moves (data/character/act.tsv): a move is struck on the rig from rest - her
trunk leant, her controls turned, her limbs pointed along ways given in her own space, her
feet stepped - so a move is a few rows of ways, not angles tried on bones. The rig's own
limits on a control are let go while she holds a move (in memory only: the file is never
saved)."""
import math

import bpy
from mathutils import Euler, Matrix, Vector

import heel
import table

LIMIT = ('LIMIT_ROTATION', 'LIMIT_LOCATION', 'LIMIT_SCALE')
KIND = ('lean', 'turn', 'aim', 'step', 'knee', 'grip', 'face')  # what a move's rows do
FINGER = ('thumb.01_master', 'f_index.01_master', 'f_middle.01_master', 'f_ring.01_master', 'f_pinky.01_master')
CLOSED = 0.45  # a finger's control drawn in to this of its length is a fist
FRAMED = ('DEF-spine', 'DEF-upper_arm', 'DEF-forearm', 'DEF-hand', 'DEF-thigh', 'DEF-shin', 'DEF-foot', 'DEF-toe')  # the bones a picture is framed on


def rows():
    return table.rows('act')


def moves(name='act'):
    """A table's moves (her own, or another table's written the same way): name to its rows,
    by what they do."""
    out, told = {}, table.rows(name)
    for kind in KIND:
        for name, *cells in table.of(told, kind):
            out.setdefault(name, {what: [] for what in KIND})[kind].append(cells)
    return out


def views():
    """The pictures taken of a move: name to where from and its pixels."""
    return {name: (tuple(float(cell) for cell in (x, y, z)), (int(across), int(down))) for name, x, y, z, across, down in table.of(rows(), 'view')}


def freed(bone):
    """A control's own limits let go."""
    for limit in bone.constraints:
        if limit.type in LIMIT:
            limit.mute = True


def placed(rig, name, move=(0.0, 0.0, 0.0), turn=None):
    """A control moved, and turned about its own foot, in her space (`turn`: a rotation)."""
    bone = rig.pose.bones[name]
    freed(bone)
    was = bone.matrix.copy()
    foot = was.translation.copy()
    spin = (turn or Matrix.Identity(3)).to_4x4()
    bone.matrix = Matrix.Translation(foot + Vector(move)) @ spin @ Matrix.Translation(-foot) @ was
    bpy.context.view_layer.update()


def spun(angles):
    """Degrees about x, then y, then z, as a rotation."""
    return Euler(tuple(math.radians(a) for a in angles), 'XYZ').to_matrix()


def rested(rig):
    """Every control back where the rig rests."""
    for bone in rig.pose.bones:
        bone.location, bone.scale = (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)
        bone.rotation_quaternion, bone.rotation_euler = (1.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()


def depth(rig, name):
    return len(rig.pose.bones[name].parent_recursive)


def struck(rig, move, turn, staged=False):
    """A move struck: from rest, her feet turned for her shoe (`turn`, heel.py), then the
    move's rows, each control after the ones it hangs from. What a picture of her needs: the
    middle of her and how wide she is, as she now stands. `staged`: on her stage she is turned
    as the move's `face` row says, so the house sees the move from its telling side."""
    rig.data.pose_position = 'POSE'
    rested(rig)
    heel.stood(rig, turn)
    number = lambda cells: [float(cell) for cell in cells]
    for cells in move['lean']:
        dx, dy, dz, rx, ry, rz = number(cells)
        placed(rig, 'torso', (dx, dy, dz), spun((rx, ry, rz)))
    for side, *cells in move['step']:
        dx, dy, dz, rx, ry, rz = number(cells)
        placed(rig, 'foot_ik.%s' % side, (dx, dy, dz), spun((rx, ry, rz)))
    for side, *cells in move['knee']:
        placed(rig, 'thigh_ik_target.%s' % side, number(cells))
    jobs = [(name, 'turn', number(cells)) for name, *cells in move['turn']] + [(name, 'aim', number(cells)) for name, *cells in move['aim']]
    jobs += [('root', 'turn', [0.0, 0.0, float(cells[0])]) for cells in move['face']] if staged else []
    # A move's ways are in her own space as she stands at rest: turned on her stage, every
    # turn and aim after her root's is carried round with her.
    facing = spun([0.0, 0.0, float(move['face'][0][0])]) if staged and move['face'] else Matrix.Identity(3)
    for name, kind, cells in sorted(jobs, key=lambda job: depth(rig, job[0])):
        match kind:
            case 'turn':
                placed(rig, name, turn=spun(cells) if name == 'root' else facing @ spun(cells) @ facing.inverted())
            case 'aim':
                bone = rig.pose.bones[name]
                along = (bone.matrix.to_3x3() @ Vector((0.0, 1.0, 0.0))).normalized()
                placed(rig, name, turn=along.rotation_difference(facing @ Vector(cells).normalized()).to_matrix())
    for side, how in move['grip']:
        for finger in FINGER:
            bone = rig.pose.bones['%s.%s' % (finger, side)]
            freed(bone)
            bone.scale = (1.0, 1.0 - float(how) * (1.0 - CLOSED), 1.0)
    bpy.context.view_layer.update()
    joints = [rig.matrix_world @ end for bone in rig.pose.bones if bone.name.startswith(FRAMED) for end in (bone.head, bone.tail)]
    low, high = Vector(min(p[i] for p in joints) for i in range(3)), Vector(max(p[i] for p in joints) for i in range(3))
    room = float(table.one(rows(), 'room')[0])
    return {'centre': (low + high) / 2, 'wide': max(high.z - low.z, high.x - low.x, high.y - low.y) * (1 + 2 * room)}


def held(rig):
    """The move she holds: where every control stands from its own rest."""
    return {bone.name: bone.matrix_basis.copy() for bone in rig.pose.bones}


def between(rig, first, second, share):
    """She put between two held moves: every control a share of the way from the first to the
    second (its place and size straight, its turn the short way round)."""
    for bone in rig.pose.bones:
        bone.matrix_basis = first[bone.name].lerp(second[bone.name], share)
    bpy.context.view_layer.update()
