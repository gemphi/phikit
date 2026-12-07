"""The roles of `data/character/role.tsv`: a named figure one of the characters plays - the
Queen of Naimia - with a dress of its own (a colour and a flowered cloth drawn here), what it
goes without, and, in match.tsv under its own name, its set of jewels. The colourway run
pictures a role after the cast, into a folder of its own name."""
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import table
import usd

SIDE = 2048    # pixels: the cloth's picture, each way
NEAR = 0.05    # metres: how far above and below the neck's foot the open edges are looked for
UNDER = 0.0003 # metres: how far beneath the head's edge the body's lies where they meet
RINGS = 3      # the rings beyond each edge that follow it
FOLLOW = 0.55  # how far each follows, in what the ring before it moved
SETTLE = 4     # the goes in which the edges are brought together
MET = 'neck-met'  # the shape of the head's skin, and of the body, with the neck met


def cast(people):
    """Each role as the run takes a character: who plays it, its own name, what it goes
    without, and its colourways (name, dress, jacket and, for a flowered cloth, its blooms'
    colour and how many across)."""
    rows = table.rows('role')
    by_key = {person['key']: person for person in people}
    return [(by_key[played], key, set(without.split()) - {'-'},
             [(way, dress, jacket, *((cloth[0], int(cloth[1])) if cloth else ())) for which, way, dress, jacket, *cloth in table.of(rows, 'dress') if which == key])
            for key, _, _, played, without in table.of(rows, 'role')]


def titles():
    """A role's name and city: its key to the two."""
    return {key: (name, city) for key, name, city, _, _ in table.of(table.rows('role'), 'role')}


def cloth(key, way, ground, bloom, across):
    """A flowered cloth, drawn and kept in the work folder: large five-petalled blooms of one
    colour, scattered evenly over a ground of another - `across` of them each way. The same
    cloth every time it is drawn."""
    found = Image.new('RGB', (SIDE, SIDE), tuple(round(255 * c ** (1 / 2.2)) for c in usd.hexed(ground)))
    pen, tone, dice = ImageDraw.Draw(found), tuple(round(255 * c ** (1 / 2.2)) for c in usd.hexed(bloom)), random.Random(key + way)
    cell = SIDE / across
    for row in range(-1, across + 1):
        for col in range(-1, across + 1):
            x, y = (col + 0.5 + 0.5 * (row % 2) + dice.uniform(-0.15, 0.15)) * cell, (row + 0.5 + dice.uniform(-0.15, 0.15)) * cell
            size, turn = cell * dice.uniform(0.30, 0.40), dice.uniform(0, math.tau)
            for k in range(5):
                a = turn + k * math.tau / 5
                px, py = x + size * 0.62 * math.cos(a), y + size * 0.62 * math.sin(a)
                pen.ellipse((px - size * 0.5, py - size * 0.5, px + size * 0.5, py + size * 0.5), fill=tone)
            pen.ellipse((x - size * 0.22, y - size * 0.22, x + size * 0.22, y + size * 0.22), fill=found.getpixel((0, 0)))
    folder = table.source()['work'] / 'role' / key
    folder.mkdir(parents=True, exist_ok=True)
    found.save(folder / ('cloth-%s.png' % way))
    return bpy.data.images.load(str(folder / ('cloth-%s.png' % way)), check_existing=True)


def clothed(material, picture):
    """A material given a cloth's picture to show, laid out as the dress itself is."""
    material.use_nodes = True
    tree = material.node_tree
    shown = tree.nodes.new('ShaderNodeTexImage')
    shown.image = picture
    tree.links.new(shown.outputs['Color'], tree.nodes['Principled BSDF'].inputs['Base Color'])
    tree.nodes.active = shown


def posed(thing):
    """Where each point of a thing's own mesh stands as the rig holds it, and how the surface
    faces there - the mesh as modelled, not rounded and with nothing of it left out."""
    kept = [(mod, mod.show_viewport) for mod in thing.modifiers if mod.type != 'ARMATURE']
    for mod, _ in kept:
        mod.show_viewport = False
    deps = bpy.context.evaluated_depsgraph_get()
    deps.update()
    found = thing.evaluated_get(deps)
    mesh, world = found.to_mesh(), found.matrix_world
    turn = world.to_3x3()
    out = [(world @ v.co, (turn @ v.normal).normalized()) for v in mesh.vertices]
    found.to_mesh_clear()
    for mod, shown in kept:
        mod.show_viewport = shown
    return out


def rim(thing, at, foot):
    """A thing's open edge round the neck's foot: its points, and for every point of the mesh
    the points beside it."""
    count, beside = {}, {}
    for face in thing.data.polygons:
        for key in face.edge_keys:
            count[key] = count.get(key, 0) + 1
    for one, two in count:
        beside.setdefault(one, []).append(two)
        beside.setdefault(two, []).append(one)
    return {i for key, n in count.items() if n == 1 for i in key if abs(at[i][0].z - foot.z) < NEAR and math.hypot(at[i][0].x - foot.x, at[i][0].y - foot.y) < 2 * NEAR}, beside


def shaped(thing):
    """A thing's shape for the neck met (made once, as the thing is modelled), worn."""
    if not thing.data.shape_keys:
        thing.shape_key_add(name='Basis', from_mix=False)
    met = thing.data.shape_keys.key_blocks.get(MET) or thing.shape_key_add(name=MET, from_mix=False)
    for index, place in enumerate(thing.data.shape_keys.reference_key.data):
        met.data[index].co = place.co
    met.value = 1.0
    return met


def whole(*things):
    """The head's skin and the body as they were modelled again, their open edges apart under
    the jacket's collar; nothing made."""
    for thing in things:
        keys = thing.data.shape_keys
        if keys and MET in keys.key_blocks:
            keys.key_blocks[MET].value = 0.0
    return []


def around(ring, at, middle):
    """A ring's points in order round a middle."""
    return sorted(ring, key=lambda i: math.atan2(at[i][0].x - middle.x, -(at[i][0].y - middle.y)))


def followed(moved, ring, beside):
    """What a ring was moved, handed on to the rings beyond it: each FOLLOW of the one before."""
    seen = set()
    for _ in range(RINGS):
        seen |= ring
        beyond = {j for i in ring for j in beside[i]} - seen
        for j in beyond:
            before = [moved[i] for i in beside[j] if i in ring]
            moved[j] = sum(before, Vector()) / len(before) * FOLLOW
        ring = beyond
    return moved


def joined(rig, skin, body):
    """The neck's foot closed: the head's skin and the body are two meshes whose open edges -
    as many points in each, made to meet - stand a centimetre or two apart on the slope from
    neck to shoulder, which the jacket's collar hides. So where no jacket is worn each pair of
    points is brought to the middle between them (the body's a little under the head's, so no
    crack shows), and the rings either side follow, each FOLLOW of the one before - worn as a
    shape of each. Nothing is made; `whole` takes the shapes off again."""
    foot = rig.matrix_world @ rig.pose.bones[dict(table.of(table.rows('rope'), 'measure'))['neck']].head
    shape = {thing.name: shaped(thing) for thing in (skin, body)}
    for _ in range(SETTLE):  # the rig turns what is moved, so it is brought there in a few goes
        head, chest = posed(skin), posed(body)
        (head_rim, head_beside), (chest_rim, chest_beside) = rim(skin, head, foot), rim(body, chest, foot)
        middle = sum((head[i][0] for i in head_rim), Vector()) / len(head_rim)
        up, down = {}, {}
        for i, j in zip(around(head_rim, head, middle), around(chest_rim, chest, middle)):
            meet = (head[i][0] + chest[j][0]) / 2
            up[i], down[j] = meet - head[i][0], meet - head[i][1] * UNDER - chest[j][0]
        for thing, moved, beside in ((skin, followed(up, head_rim, head_beside), head_beside), (body, followed(down, chest_rim, chest_beside), chest_beside)):
            back = thing.matrix_world.inverted().to_3x3()
            for i, by in moved.items():
                shape[thing.name].data[i].co = shape[thing.name].data[i].co + back @ by
            thing.data.update()
    return []
