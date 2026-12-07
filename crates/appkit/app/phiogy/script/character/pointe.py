"""A ballet shoe built for the character's own foot (data/character/doll.tsv's `pointe` and
`ribbon` rows): not a shell of her skin (that follows every toe and bends with them) but a
shoe of its own, shaped along her foot as she stands at rest - a heel cup, low sides, a vamp
closed smooth over her toes, a flat box at the tip, a thin sole - riding her foot whole, with
two ribbons wound up from its sides, crossing before and behind her ankle, to a tie above
it. A shoe and its ribbons a foot; each a thing in the scene bound to her rig."""
import math

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

import sheath
import table

ROUND = 20   # points round a section of the shoe
ALONG = 26   # sections along it
WOUND = 48   # steps a ribbon takes round her ankle
SIDE = {'L': 1, 'R': -1}


def told(name):
    """The shoe's measures and the ribbon's, as the look's table gives them."""
    rows = table.rows(name)
    shoe = dict(zip(('spare', 'sole', 'heel', 'side', 'box', 'square'), (float(c) for c in table.one(rows, 'pointe'))))
    ribbon = dict(zip(('wide', 'off', 'low', 'high', 'turns'), (float(c) for c in table.one(rows, 'ribbon'))))
    return shoe, ribbon


def eased(share):
    return share * share * (3 - 2 * share)


def shoe(points, side, measure):
    """A foot's shoe: its points and faces, and which faces are its sole. `points`: her
    skin's points at rest; the foot is what of that side lies under her ankle."""
    foot = [p for p in points if p.x * side > 0 and p.z < measure['heel'] + 0.03]
    back, tip, ground = max(p.y for p in foot), min(p.y for p in foot), min(p.z for p in foot)
    long = back - tip
    at, faces = [], []
    for k in range(ALONG):
        share = k / (ALONG - 1)                      # 0 at her heel's back, 1 at her toes' tip
        y = back + measure['spare'] - share * (long + 4 * measure['spare'])  # the box stands a little longer than her toes
        near = [p for p in foot if abs(p.y - y) < long / ALONG * 1.5] or foot
        left, right = min(p.x for p in near), max(p.x for p in near)
        middle, half = (left + right) / 2, (right - left) / 2 + measure['spare']
        # Its top line: up round the heel, low along the sides, over the toes to the box.
        top = ground + (measure['heel'] + (measure['side'] - measure['heel']) * eased(min(share / 0.3, 1.0)) if share < 0.55
                        else max(measure['side'], max(p.z for p in near) - ground + measure['spare']) * eased(min((share - 0.55) / 0.12, 1.0)) + measure['side'] * (1 - eased(min((share - 0.55) / 0.12, 1.0))))
        # Drawn in at the two ends: round at the heel, to the flat box at the tip.
        half *= 0.72 + 0.28 * math.sin(math.pi * min(share / 0.16, 0.5)) if share < 0.08 else 1.0 - (1 - measure['box']) * eased(max(0.0, (share - 0.82) / 0.18))
        low = ground - measure['sole']
        for j in range(ROUND):
            turn = 2 * math.pi * j / ROUND
            # A section squarer than an ellipse: flat under her foot, upright at its sides.
            across = math.copysign(abs(math.cos(turn)) ** measure['square'], math.cos(turn))
            up = math.copysign(abs(math.sin(turn)) ** measure['square'], math.sin(turn))
            at.append(Vector((middle + across * half, y, (low + top) / 2 + up * (top - low) / 2)))
    for k in range(ALONG - 1):
        for j in range(ROUND):
            a, b = k * ROUND + j, k * ROUND + (j + 1) % ROUND
            faces.append((a, b, b + ROUND, a + ROUND))
    faces += [tuple(range(ROUND))[::-1], tuple((ALONG - 1) * ROUND + j for j in range(ROUND))]
    under = [index for index, face in enumerate(faces) if len(face) == 4 and all(at[i].z < ground - measure['sole'] / 2 + 0.002 for i in face)]
    return at, faces, under


def wound(points, tree, side, measure):
    """A foot's ribbons: two strips wound up from the shoe's sides round her ankle, one each
    way so they cross before and behind it, and a tie round her leg where they end. Their
    points and faces; each point lies off her skin where a line out from her leg's middle
    meets it."""
    leg = [p for p in points if p.x * side > 0 and measure['low'] < p.z < measure['high']]
    middle = Vector((sum(p.x for p in leg) / len(leg), sum(p.y for p in leg) / len(leg), 0.0))
    at, faces = [], []

    def laid(turn, high):
        way = Vector((math.cos(turn), math.sin(turn), 0.0))
        spot = tree.ray_cast(middle + Vector((0.0, 0.0, high)), way, 0.3)[0]  # from within her leg outward: her own skin, not the other leg's
        return (spot if spot is not None else middle + Vector((0.0, 0.0, high))) + way * measure['off']

    def strip(turns, first, rise):
        base = len(at)
        for k in range(WOUND + 1):
            share = k / WOUND
            turn = first + turns * 2 * math.pi * share
            for edge in (-0.5, 0.5):
                at.append(laid(turn, measure['low'] + rise * share + edge * measure['wide']))
        faces.extend((base + 2 * k, base + 2 * k + 2, base + 2 * k + 3, base + 2 * k + 1) for k in range(WOUND))

    rise = measure['high'] - measure['low']
    strip(measure['turns'], math.pi * (0.5 - 0.5 * side), rise)    # from her foot's inner side
    strip(-measure['turns'], math.pi * (0.5 + 0.5 * side), rise)   # from its outer side, the other way
    strip(1.0, 0.0, 0.0)                                           # (the foot of the winding)
    base = len(at)
    for k in range(WOUND + 1):                                     # the tie round her leg
        for edge in (-0.6, 0.6):
            at.append(laid(2 * math.pi * k / WOUND, measure['high'] + edge * measure['wide']))
    faces.extend((base + 2 * k, base + 2 * k + 2, base + 2 * k + 3, base + 2 * k + 1) for k in range(WOUND))
    return at, faces


def thing(scene, rig, name, at, faces, looks, slot, weights):
    """A part of the shoe in the scene: its mesh, its looks' slots, bound to her rig by the
    weights given (a bone's name to all of it, or a weight list a point)."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(p) for p in at], [], faces)
    for _ in looks:
        mesh.materials.append(None)
    mesh.polygons.foreach_set('material_index', slot)
    mesh.polygons.foreach_set('use_smooth', [True] * len(faces))
    mesh.update()
    made = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(made)
    groups = {}
    for index, held in enumerate(weights):
        for bone, share in held:
            if bone not in groups:
                groups[bone] = made.vertex_groups.new(name=bone)
            groups[bone].add([index], share, 'REPLACE')
    made.modifiers.new('rig', 'ARMATURE').object = rig
    made.display.show_shadows = False
    return made


def build(scene, rig, body, name):
    """Both shoes and their ribbons on her, as she stands at rest: the parts to colour, each
    (thing, slot, look) - `slipper`, `sole`, `ribbon`."""
    measure, ribbon = told(name)
    points, _, faces = sheath.rested(rig, body)
    tree = BVHTree.FromPolygons(points, [tuple(face) for face in faces])
    near = KDTree(len(points))
    for index, p in enumerate(points):
        near.insert(p, index)
    near.balance()
    names = {group.index: group.name for group in body.vertex_groups}
    held = lambda p: [(names[w.group], w.weight) for w in body.data.vertices[near.find(p)[1]].groups if w.weight > 0.01]
    parts = []
    for word, side in SIDE.items():
        at, polys, under = shoe(points, side, measure)
        made = thing(scene, rig, 'pointe-%s' % word, at, polys, ('slipper', 'sole'), [1 if index in under else 0 for index in range(len(polys))], [[('DEF-foot.%s' % word, 1.0)]] * len(at))
        smooth = made.modifiers.new('round', 'SUBSURF')
        smooth.levels = smooth.render_levels = 1
        parts += [(made, 0, 'slipper'), (made, 1, 'sole')]
        at, polys = wound(points, tree, side, ribbon)
        tied = thing(scene, rig, 'pointe-ribbon-%s' % word, at, polys, ('ribbon',), [0] * len(polys), [held(p) for p in at])
        tied.modifiers.new('thick', 'SOLIDIFY').thickness = 0.0012
        parts.append((tied, 0, 'ribbon'))
    return parts
