"""A face studied through its rig: the bones a rigger set on its features are its landmarks.

`bones` lists them (the work folder's `bone.tsv`), to write the tables from.
`study` measures the face as `data/character/measure.tsv` says and returns the
figures; `make` writes them beside each character.
"""
import math

import bpy
from mathutils import Vector

import table


def opened():
    """The cut file, open: its rig and what the source table says."""
    source = table.source()
    bpy.ops.wm.open_mainfile(filepath=str(source['work'] / 'character.blend'), load_ui=False)
    for thing in bpy.data.objects:
        if thing.type == 'MESH' and thing.data.shape_keys:
            settled(thing)
    return source, bpy.data.objects[source['rig']]
def settled(thing):
    """A mesh as the file shows it, its own shape keys' mix made its rest points and the keys
    dropped. The file's scalp cap (`tail_base`) and framing locks (`strand_front`) are shown
    through a sculpted key (`Key 1`, full on); a character wears only its own keys
    (make.worn), so it wore the unsculpted rest shape, whose hairline has a bite out of the
    middle of the forehead (the user, 1 December 2026)."""
    shown = thing.shape_key_add(name='shown', from_mix=True)
    points = [0.0] * (3 * len(thing.data.vertices))
    shown.data.foreach_get('co', points)
    thing.shape_key_clear()
    thing.data.vertices.foreach_set('co', points)
    thing.data.update()


def under(bone, name):
    """Whether a bone stands under one of that name (or is it)."""
    while bone is not None:
        if bone.name == name:
            return True
        bone = bone.parent
    return False


def of_face(rig, face):
    """The rig's bones that shape the mesh and stand under the face's, and the
    ponytail's, so the hair can be posed through its own rig."""
    return [b for b in rig.data.bones if b.use_deform and (under(b, face) or 'ponytail' in b.name or 'hairstrand' in b.name)]


def landmark(rig, face):
    """Every landmark of a face: a bone's name without `DEF-`, with `:head` or `:tail`, and where it is."""
    out = {}
    for bone in face:
        name = bone.name.removeprefix('DEF-')
        out[name + ':head'] = rig.matrix_world @ bone.head_local
        out[name + ':tail'] = rig.matrix_world @ bone.tail_local
    return out


def bones():
    """Write the face's bones and where they stand to the work folder."""
    source, rig = opened()
    face = of_face(rig, source['face'])
    lines =['# bone\tparent\thead x y z\ttail x y z (metres, Blender: x the left, -y the front, z up)']
    for bone in face:
        head, tail = rig.matrix_world @ bone.head_local, rig.matrix_world @ bone.tail_local
        lines.append('%s\t%s\t%.4f %.4f %.4f\t%.4f %.4f %.4f' % (bone.name, bone.parent.name if bone.parent else '-', *head, *tail))
    out = source['work'] / 'bone.tsv'
    out.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    deform = [b for b in rig.data.bones if b.use_deform]
    print('bone: %d of the face, %d that shape the mesh in all: %s' % (len(face), len(deform), out))


def point(mark, name):
    """A landmark, or the middle of two (`a+b`), or one mirrored onto the middle (`a|`)."""
    if name.endswith('|'):
        p = mark[name[:-1]]
        return Vector((0.0, p.y, p.z))
    if '+' in name:
        a, b = (mark[n] for n in name.split('+'))
        return (a + b) / 2
    return mark[name]


def measured(mark, how, a, b):
    """One figure: a distance (`span`), one along an axis (`wide`, `deep`, `high`), or a slope in degrees (`tilt`)."""
    d = point(mark, b) - point(mark, a)
    match how:
        case 'span':
            return d.length * 1000
        case 'wide':
            return abs(d.x) * 1000
        case 'deep':
            return abs(d.y) * 1000
        case 'high':
            return abs(d.z) * 1000
        case 'tilt':
            return math.degrees(math.atan2(d.z, abs(d.x)))
    raise ValueError(how)


def figures(mark):
    """A face's figures as `data/character/measure.tsv` asks: each its key and its value; a ratio is of two figures before it."""
    out = {}
    for kind, key, _words, _unit, *rest in table.rows('measure'):
        match kind:
            case 'measure':
                out[key] = measured(mark, *rest[:3])
            case 'ratio':
                out[key] = out[rest[0]] / out[rest[1]]
    return out


def study():
    """Print the original's figures."""
    source, rig = opened()
    mark = landmark(rig, of_face(rig, source['face']))
    for key, value in figures(mark).items():
        print('%-18s %8.2f' % (key, value))
