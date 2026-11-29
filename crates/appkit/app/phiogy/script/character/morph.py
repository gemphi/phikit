"""One face made of another: `data/character/control.tsv`'s controls move the bones of the face,
and each mesh follows by its own weights, as it would if the rig were posed. The result is
kept on the mesh as a shape key named after the character, beside the original."""
import fnmatch
import math
import re

from mathutils import Matrix, Vector

import face
import table

ALONG = {'wide': 0, 'deep': 1, 'high': 2}


def side(name):
    """A bone's side: 1 the left, -1 the right, 0 the middle."""
    found = re.search(r'\.([LR])(\.|$)', name)
    return {'L': 1, 'R': -1}[found.group(1)] if found else 0


def about(mark, name, s):
    """The landmark a control works about, for a bone of that side: the left's as written, the right's its twin, the middle's on the middle."""
    if name in ('middle', '-'):
        return Vector((0.0, 0.0, 0.0))
    p = face.point(mark, name)
    return Vector((p.x * s, p.y, p.z))


def change(does, along, value, centre, s):
    """What one control does to a bone of a side, as a matrix."""
    there, back = Matrix.Translation(centre), Matrix.Translation(-centre)
    match does:
        case 'scale':
            factor = [1.0, 1.0, 1.0]
            for word in along.split():
                factor[ALONG[word]] = value
            return there @ Matrix.Diagonal((*factor, 1.0)) @ back
        case 'turn' if along == 'down':
            return there @ Matrix.Rotation(math.radians(value), 4, 'X') @ back
        case 'turn':
            return there @ Matrix.Rotation(-math.radians(value) * s, 4, 'Y') @ back
        case 'move':
            way = {'apart': Vector((s, 0, 0)), 'up': Vector((0, 0, 1)), 'out': Vector((0, -1, 0))}[along]
            return Matrix.Translation(way * value / 1000)
    raise ValueError(does)


def shaped(base, value):
    """A face's bones moved: each bone's matrix, and its landmarks where they now stand.
    `base` the original's landmarks, `value` the character's figure for each control it sets."""
    mark, moved = dict(base), {}
    bone = sorted({name.split(':')[0] for name in base})
    for key, does, along, centre, pattern in table.of(table.rows('control'), 'control'):
        if key not in value:
            continue
        for name in bone:
            if not any(fnmatch.fnmatchcase(name, p) for p in pattern.split()):
                continue
            s = side(name)
            m = change(does, along, value[key], about(mark, centre, s), s)
            moved[name] = m @ moved.get(name, Matrix.Identity(4))
            for end in (':head', ':tail'):
                mark[name + end] = m @ mark[name + end]
    return moved, mark


def keyed(part, name, moved):
    """Keep a part's shape under those bones as a shape key of that name; say how far its furthest point went."""
    if part.data.shape_keys is None:
        part.shape_key_add(name='Basis', from_mix=False)
    key = part.shape_key_add(name=name, from_mix=False)
    group = {g.index: g.name.removeprefix('DEF-') for g in part.vertex_groups if g.name.startswith('DEF-')}
    # The bones moved in the world; a part's points are in its own space.
    world = part.matrix_world
    moved = {bone: world.inverted() @ m @ world for bone, m in moved.items()}
    furthest = 0.0
    for vertex in part.data.vertices:
        held = [(group[g.group], g.weight) for g in vertex.groups if g.group in group and g.weight > 0]
        total = sum(w for _, w in held)
        if not total or not any(b in moved for b, _ in held):
            continue
        at = Vector((0.0, 0.0, 0.0))
        for b, w in held:
            at += (moved[b] @ vertex.co if b in moved else vertex.co) * (w / total)
        furthest = max(furthest, (at - vertex.co).length)
        key.data[vertex.index].co = at
    return furthest
