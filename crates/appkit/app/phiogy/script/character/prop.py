"""The things she wears or holds that keep their shape (data/character/singer.tsv: `turn`,
`ring`, `set`): a fedora, hoop earrings, a microphone. Each is made at rest of parts turned as
on a lathe, or of rings, set on her where the table says - on the crown of her head, from her
ear lobes, in her hand - and rides one bone of her rig."""
import math

import bpy
from mathutils import Euler, Matrix, Vector

import table

ROUND = 40  # the steps round a turned part
WIRE = 8    # the steps round a ring's wire


LOOK = 'singer'  # the table the look is read from (singer.py's `wearing` names another)


def rows():
    return table.rows(LOOK)


def turned(outline, deep):
    """A part turned about its upright (z): its points and its faces. `outline`: (out, up)
    from the foot up; `deep`: how deep (y) it is to how wide."""
    points, faces = [], []
    for out, up in outline:
        points += [Vector((out * math.cos(k * 2 * math.pi / ROUND), out * deep * math.sin(k * 2 * math.pi / ROUND), up)) for k in range(ROUND)]
    for ring in range(len(outline) - 1):
        for k in range(ROUND):
            a, b = ring * ROUND + k, ring * ROUND + (k + 1) % ROUND
            faces.append((a, b, b + ROUND, a + ROUND))
    return points, faces


def bent(points, deep, root, lift, dip):
    """A turned part's rim bent out of the round, in place (a hat's brim): beyond `root` out
    from its upright its sides are lifted and its front and back dipped, the more the farther
    out."""
    reach = max(math.hypot(p.x, p.y / deep) for p in points) - root
    for p in points:
        out = math.hypot(p.x, p.y / deep)
        if out > root:
            share, side = ((out - root) / reach) ** 2, (p.x / out) ** 2
            p.z += share * (lift * side - dip * (1 - side))


def dented(points, high, depth, wide):
    """A turned part's top pressed in along its length, in place (a hat's crease): above
    `high`, down by `depth` at its middle line, over `wide` either side of it."""
    top = max(p.z for p in points)
    for p in points:
        if p.z > high:
            p.z -= depth * (p.z - high) / (top - high) * math.exp(-(p.x / wide) ** 2)


def peaked(points, deep, high, count, dip, front):
    """A turned part's wall raised in points round its rim, in place (a crown): above `high`
    its height stands whole at each of `count` points round her, the first before her, and
    falls to the share `dip` of it half-way between two; the point before her and its
    neighbours stand taller by up to the share `front`."""
    for p in points:
        if p.z > high:
            turn = (math.atan2(p.y / deep, p.x) + math.pi / 2) / (2 * math.pi)
            tip = abs(2 * ((turn * count) % 1.0) - 1)
            fore = max(math.cos(2 * math.pi * turn), 0.0)
            p.z = high + (p.z - high) * (dip + (1 - dip) * tip) * (1 + front * fore)


def ringed(radius, wire):
    """A ring standing in the x-z plane, hanging from the origin: its points and its faces."""
    points, faces = [], []
    for k in range(ROUND):
        round_it = k * 2 * math.pi / ROUND
        middle = Vector((radius * math.sin(round_it), 0.0, -radius + radius * math.cos(round_it)))
        outward = Vector((math.sin(round_it), 0.0, math.cos(round_it)))
        points += [middle + (outward * math.cos(j * 2 * math.pi / WIRE) + Vector((0.0, 1.0, 0.0)) * math.sin(j * 2 * math.pi / WIRE)) * wire for j in range(WIRE)]
    for k in range(ROUND):
        for j in range(WIRE):
            a, b = k * WIRE + j, k * WIRE + (j + 1) % WIRE
            c, d = ((k + 1) % ROUND) * WIRE + (j + 1) % WIRE, ((k + 1) % ROUND) * WIRE + j
            faces.append((a, b, c, d))
    return points, faces


def designs():
    """The table's props: name to its parts (look, points, faces) and how it is set."""
    table_rows, out = rows(), {}
    for name, look, deep, *outline in table.of(table_rows, 'turn'):
        points, faces = turned([tuple(float(cell) for cell in point.split(':')) for point in outline], float(deep))
        for root, lift, dip in (cells[2:] for cells in table.of(table_rows, 'bend') if cells[:2] == [name, look]):
            bent(points, float(deep), float(root), float(lift), float(dip))
        for high, depth, wide in (cells[2:] for cells in table.of(table_rows, 'dent') if cells[:2] == [name, look]):
            dented(points, float(high), float(depth), float(wide))
        for high, count, dip, front in (cells[2:] for cells in table.of(table_rows, 'peak') if cells[:2] == [name, look]):
            peaked(points, float(deep), float(high), int(count), float(dip), float(front))
        out.setdefault(name, {'part': []})['part'].append((look, points, faces))
    for name, look, radius, wire in table.of(table_rows, 'ring'):
        points, faces = ringed(float(radius), float(wire))
        out.setdefault(name, {'part': []})['part'].append((look, points, faces))
    for name, bone, how, *measure in table.of(table_rows, 'set'):
        out[name].update(bone=bone, how=how, measure=[float(cell) for cell in measure])
    return out


def places(rig, design, head, pin):
    """Where a prop stands at rest: a matrix for each copy of it. `head`: the points of her
    head; `pin`: the points of the character file's own earring pins."""
    measure = design['measure']
    match design['how']:
        case 'crown':
            top = max(p.z for p in head)
            cap = [p for p in head if p.z > top - 0.08]
            middle = Vector((0.0, sum(p.y for p in cap) / len(cap) + (measure[2] if len(measure) > 2 else 0.0), top - measure[0]))
            return [Matrix.Translation(middle) @ Euler((math.radians(measure[1]), 0.0, 0.0)).to_matrix().to_4x4()]
        case 'lobe':
            out = []
            for side in (1, -1):
                mine = [p for p in pin if p.x * side > 0]
                lobe = Vector((sum(p.x for p in mine) / len(mine), sum(p.y for p in mine) / len(mine), min(p.z for p in mine)))
                out.append(Matrix.Translation(lobe) @ Euler((0.0, 0.0, math.radians(side * measure[0]))).to_matrix().to_4x4())
            return out
        case 'waist':
            bone = rig.data.bones[design['bone']]
            return [Matrix.Translation(Vector((0.0, bone.head_local.y + measure[1], measure[0])))]
        case 'side':
            # On her side at a height (a knot where a sarong ties): the height; which side (1
            # her left, -1 her right); how far off her skin there; how far before her middle; and
            # how far it hangs below that height (it stands clear of the widest of her down to there).
            import sheath
            body = sheath.rested(rig, bpy.data.objects['body'])[0]
            height, side, off = measure[:3]
            reach = measure[4] if len(measure) > 4 else 0.0
            # Her skin's points round that height (her body at rest is coarse: a band of six
            # centimetres), her middle's depth read off them, and of the points on that side near
            # the depth asked (so far before her middle) the outermost.
            band = [p for p in body if height - reach - 0.03 < p.z < height + 0.03]
            depth = (min(p.y for p in band) + max(p.y for p in band)) / 2 - (measure[3] if len(measure) > 3 else 0.0)
            mine = [p for p in band if p.x * side > 0]
            widest = max(abs(p.x) for p in ([p for p in mine if abs(p.y - depth) < 0.04] or mine))
            return [Matrix.Translation(Vector((side * (widest + off), depth, height)))]
        case 'front':
            # On her front at a place read off a picture: how far across from her middle (+ her
            # left); the height; how far off her skin there (her foremost skin at that place).
            import sheath
            body = sheath.rested(rig, bpy.data.objects['body'])[0]
            across, height, off = measure[:3]
            fore = min(p.y for p in body if abs(p.x - across) < 0.03 and abs(p.z - height) < 0.03)  # her body at rest is coarse: six centimetres each way
            return [Matrix.Translation(Vector((across, fore - off, height)))]
        case 'grip':
            bone = rig.data.bones[design['bone']]
            turn = Euler(tuple(math.radians(a) for a in measure[3:6])).to_matrix().to_4x4()
            return [bone.matrix_local @ Matrix.Translation(Vector(measure[:3])) @ turn]


def build(scene, rig, head, pin):
    """Every prop of the table in the scene, a thing each, riding its bone. Name to the thing;
    its parts' looks are its material slots, in order (`thing['look']`)."""
    out = {}
    for name, design in designs().items():
        at, polys, slot, looks = [], [], [], [look for look, _, _ in design['part']]
        for place in places(rig, design, head, pin):
            for index, (_, points, faces) in enumerate(design['part']):
                base = len(at)
                at += [place @ p for p in points]
                polys += [tuple(base + i for i in face) for face in faces]
                slot += [index] * len(faces)
        mesh = bpy.data.meshes.new('prop-%s' % name)
        mesh.from_pydata([tuple(p) for p in at], [], polys)
        for _ in looks:
            mesh.materials.append(None)
        mesh.polygons.foreach_set('material_index', slot)
        mesh.polygons.foreach_set('use_smooth', [True] * len(polys))
        mesh.update()
        thing = bpy.data.objects.new('prop-%s' % name, mesh)
        scene.collection.objects.link(thing)
        thing.vertex_groups.new(name=design['bone']).add(list(range(len(at))), 1.0, 'REPLACE')
        thing.modifiers.new('rig', 'ARMATURE').object = rig
        thing['look'] = looks
        out[name] = thing
    return out
