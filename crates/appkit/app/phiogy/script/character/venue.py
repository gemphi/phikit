"""The stage the singer is pictured on (data/character/venue.tsv): its couches (couch.py:
Phiogy's own salon couches fine-tuned, and the cushion couch) set out behind her on a round
floor with glowing rings, and its guests (the lion). No city is drawn: that is to be cut out
of the designer's own Bold City file."""
import math

import bpy
from mathutils import Euler, Vector

import couch
import prop
import table
import usd

FAR = 2000.0  # metres: how far a picture of the stage sees
ASIDE = Vector((0.0, 0.0, -0.001))  # a ring lies this much into the floor's top, so the two do not flicker


TABLE = 'venue'  # the table the stage is read from (tableau.py names another, written the same way)


def rows():
    return table.rows(TABLE)


def views():
    """The stage's pictures: name to where from, the middle shown, how wide, its pixels, its
    lens."""
    return {name: (tuple(float(cell) for cell in cells[:3]), tuple(float(cell) for cell in cells[3:6]), float(cells[6]), (int(cells[7]), int(cells[8])), float(cells[9])) for name, *cells in table.of(rows(), 'view')}


def aimed(eye, way, centre, wide, lens):
    """A camera set for a picture of the stage: looking at a middle from a way, far enough
    off that its lens shows so wide there."""
    eye.data.type, eye.data.lens, eye.data.clip_end = 'PERSP', lens, FAR
    eye.location = Vector(centre) + Vector(way).normalized() * (wide * lens / eye.data.sensor_width)
    eye.rotation_euler = (Vector(centre) - eye.location).to_track_quat('-Z', 'Y').to_euler()


def cast():
    """Who stands on the stage with the singer: name to her colourway, her place, her turn,
    and the move she strikes for each of the singer's (`None`: for any other)."""
    table_rows = rows()
    out = {name: {'way': way, 'at': (float(x), float(y)), 'turn': float(turn), 'move': {None: move}} for name, way, x, y, turn, move in table.of(table_rows, 'cast')}
    for name, hers, own in table.of(table_rows, 'beside'):
        out[name]['move'][hers] = own
    return out


def set_down(root, name, at, turn):
    """A brought or built thing's root set at its place, turned about the upright."""
    root.name = 'venue-%s' % name
    root.location = at
    root.rotation_euler = Euler((root.rotation_euler.x, root.rotation_euler.y, math.radians(turn)))


def seated(scene, name, asset, at, turn):
    """A couch of the stage (couch.py: a salon couch fine-tuned, or the one built there) set
    down: every thing of it."""
    root, things = couch.made(scene, asset)
    set_down(root, name, at, turn)
    return things


def invited(name, path, at, turn):
    """A guest of the stage brought in from its USD file as it is, and set down: every thing
    of it."""
    root, things = couch.brought(path)
    set_down(root, name, at, turn)
    return things


def planted(scene, path, name, at, turn):
    """What was plucked out of the designer's city (pluck.py), brought in from its own file
    and set down: every thing of it, under one root."""
    with bpy.data.libraries.load(str(path), link=False) as (theirs, mine):
        mine.collections = [one for one in theirs.collections if one == name]
    root = bpy.data.objects.new('venue-%s' % name, None)
    scene.collection.objects.link(root)
    things = list(mine.collections[0].all_objects)
    for thing in things:
        scene.collection.objects.link(thing)
        if thing.parent is None:
            thing.parent = root
    import room
    bpy.context.view_layer.update()
    room.shaped(name, things)  # a kept room's own reshapings (room.tsv), where it stood when it was kept
    anew = room.raised(name, things)  # and what of it is made anew there
    for thing in anew:
        thing.parent = root
    set_down(root, name, at, turn)
    return [root, *things, *anew]


def figured(scene, path, name, collection, at, turn, tint):
    """One of the designer's own figures brought in from its Blender file as it stands there
    - its rig, its pose, its looks - and set down with the middle of where it stands at a
    place, turned. Its looks show their own colours (their pictures are mostly not on this
    machine); `tint`: the looks, by the starts of their names, given a colour after the
    client's own picture of the figure. Every thing of it."""
    import pluck
    with bpy.data.libraries.load(str(path), link=False) as (theirs, mine):
        mine.collections = [one for one in theirs.collections if one == collection]
    things = list(mine.collections[0].all_objects)
    root = bpy.data.objects.new('venue-%s' % name, None)
    scene.collection.objects.link(root)
    for thing in things:
        scene.collection.objects.link(thing)
    bpy.context.view_layer.update()
    shown = [thing for thing in things if thing.type == 'MESH' and not thing.hide_render and not thing.name.startswith('WGT')]
    low, high = pluck.box(shown)
    spin = Euler((0.0, 0.0, math.radians(turn))).to_matrix()
    for thing in things:
        thing.hide_render = thing not in shown
        if thing.parent is None:
            thing.parent = root
    root.rotation_euler = Euler((0.0, 0.0, math.radians(turn)))
    root.location = Vector(at) - spin @ Vector(((low.x + high.x) / 2, (low.y + high.y) / 2, low.z))
    looks = pluck.coloured(shown)
    for look in {slot.material for thing in shown for slot in thing.material_slots if slot.material}:
        colour = next((colour for start, colour in tint if look.name.startswith(start)), None)
        if colour:
            look.diffuse_color = (*usd.hexed(colour), 1.0)
    print('venue: %s, %d things shown; looks %s' % (name, len(shown), sorted(looks)), flush=True)
    return [root, *things]


def disc(scene, name, wide, thick, top, colour):
    """A round slab, its top at a height, in a colour."""
    points, faces = prop.turned([(0.0, -thick), (wide / 2, -thick), (wide / 2, 0.0), (0.0, 0.0)], 1.0)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(p + top) for p in points], [], faces)
    look = bpy.data.materials.new(name)
    look.diffuse_color = (*usd.hexed(colour), 1.0)
    mesh.materials.append(look)
    thing = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(thing)
    return thing


def build(scene, ground):
    """The stage in the scene, its floor's top at `ground` (where her shoes' soles stand): its
    floor, its rings, its couches, and the sky behind. Everything made, to show."""
    table_rows = rows()
    folder = table.HERE / table.one(table_rows, 'asset')[0]
    made = []
    foot = Vector((0.0, 0.0, ground))
    for wide, thick, colour in table.of(table_rows, 'floor'):  # none: a stage set in a place that has its own floor (a city's terrace)
        made.append(disc(scene, 'venue-floor', float(wide), float(thick), foot, colour))
        for index, (across, glow) in enumerate(table.of(table_rows, 'ring')):
            made.append(disc(scene, 'venue-ring-%d' % index, float(across), float(thick), foot - ASIDE * (index + 1), glow))
    for name, asset, x, y, z, turn in table.of(table_rows, 'seat'):
        made += seated(scene, name, asset, foot + Vector((float(x), float(y), float(z))), float(turn))
    for name, asset, x, y, z, turn in table.of(table_rows, 'guest'):
        made += invited(name, folder / ('%s.usda' % asset), foot + Vector((float(x), float(y), float(z))), float(turn))
    for name, path, collection, x, y, z, turn in table.of(table_rows, 'figure'):
        tint = [(start, colour) for who, start, colour in table.of(table_rows, 'tint') if who == name]
        made += figured(scene, table.source()['work'] / path, name, collection, foot + Vector((float(x), float(y), float(z))), float(turn), tint)
    for where, name, x, y, z, turn in table.of(table_rows, 'city'):
        made += planted(scene, table.source()['work'] / where, name, foot + Vector((float(x), float(y), float(z))), float(turn))
    if scene.world is None:
        scene.world = bpy.data.worlds.new('venue')
    scene.world.color = usd.hexed(table.one(table_rows, 'sky')[0])
    return made
