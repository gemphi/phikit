"""The decor pieces (data/character/decor.tsv): the lovers' clock, the marble chaise and the
daylily, each made from its rows - turned parts and rounded blocks (car_shape.py), blades,
fans, swags and scrolls (decor_shape.py), the house's own statues set on them - in the house
finishes (finish.py); kept as the prop folder's `decor/<piece>/<piece>.blend` and pictured in
the studio (studio.py), with a sheet for approval.

    py -3.13 -I decor.py [piece ...] [--view ...]    every piece, or the ones named
"""
import sys
from pathlib import Path

import bpy  # noqa: F401 - first, so mathutils is there for the modules below

sys.path.insert(0, str(Path(__file__).resolve().parent))
import car_shape
import decor_shape
import finish
import place
import studio
import table

TABLE = 'decor'


def mine(told, word, key):
    return [row[1:] for row in table.of(told, word) if row[0] == key]


def numbers(cells):
    return [float(c) for c in cells]


def turns(told, key, collection):
    """The round parts: one, a pair across, or four at the corners."""
    profiles = {name: list(zip(numbers(cells[0::2]), numbers(cells[1::2]))) for name, *cells in table.of(told, 'profile')}
    for name, x, y, z, axle, look, spread in mine(told, 'turn', key):
        x, y, z = numbers((x, y, z))
        match spread:
            case 'one':
                places = [(x, y, z)]
            case 'pair':
                places = [(x, y, z), (x, -y, z)]
            case 'four':
                places = [(sx * x, sy * y, z) for sx in (1, -1) for sy in (1, -1)]
            case _:
                raise ValueError('decor: no spread %r' % spread)
        for where in places:
            car_shape.turned(name, profiles[name], collection, finish.made(look), where, axle)
    for name, *ends, count, axle, look in mine(told, 'row', key):
        a, b, count = numbers(ends[:3]), numbers(ends[3:]), int(count)
        for k in range(count):
            t = k / max(1, count - 1)
            car_shape.turned(name, profiles[name], collection, finish.made(look), tuple(p + (q - p) * t for p, q in zip(a, b)), axle)


def blocks(told, key, collection):
    for *cells, look in mine(told, 'block', key):
        v = numbers(cells)
        car_shape.boxed('block', tuple(v[0:3]), tuple(v[3:6]), tuple(v[6:9]), collection, finish.made(look))


def ornaments(told, key, collection):
    """Fans, hour marks, hands, swags and scrolls."""
    for *cells, look in mine(told, 'fan', key):
        x, y, z, count, length, opens = numbers(cells)
        decor_shape.fan((x, y, z), count, length, opens, look, collection)
    for *cells, look in mine(told, 'ring', key):
        x, y, z, radius, count, *size = numbers(cells)
        decor_shape.ring((x, y, z), radius, count, tuple(size), look, collection)
    for *cells, look in mine(told, 'hand', key):
        x, y, z, length, wide, angle = numbers(cells)
        decor_shape.hand((x, y, z), length, wide, angle, look, collection)
    for *cells, look in mine(told, 'swag', key):
        v = numbers(cells)
        decor_shape.swag(tuple(v[0:3]), tuple(v[3:6]), v[6], v[7], look, collection)
    for width, thick, look, *line in mine(told, 'scroll', key):
        v = numbers(line)
        decor_shape.scroll(float(width), float(thick), look, list(zip(v[0::2], v[1::2])), collection)


def plant(told, key, collection):
    """The flower: its blades, its stems, a bloom or a bud at each stem's top."""
    tops = []
    for *cells, look in mine(told, 'leaves', key):
        x, y, z, count, length, width, bend = numbers(cells)
        decor_shape.leaves((x, y, z), count, length, width, bend, look, collection)
        for count, high, thick, stem_look in mine(told, 'stem', key):
            tops = decor_shape.stems((x, y, z), float(count), float(high), float(thick), stem_look, collection)
    stamen_looks = next(iter(mine(told, 'stamen', key)), (None, None))
    for which, length, petal, sepal, cup, recurve, rise, look, stamens in mine(told, 'bloom', key):
        decor_shape.bloom(tops[int(which)], *numbers((length, petal, sepal, cup, recurve, rise)), look, stamens, stamen_looks, collection)
    for which, length, thick, look in mine(told, 'bud', key):
        decor_shape.bud(tops[int(which)], float(length), float(thick), look, collection)


def statues(told, key, collection):
    """House statues set on the piece: each statue's collection taken from its file, stood where
    the row says, as large as it says, facing its way, cast in its finish."""
    import math
    for name, x, y, z, share, facing, look in mine(told, 'statue', key):
        path = place.of('prop', 'statue', '%s.blend' % name)
        with bpy.data.libraries.load(str(path), link=False) as (source, taken):
            taken.collections = ['STATUE-%s' % name]
        group = taken.collections[0]
        holder = bpy.data.objects.new('statue-%s' % name, None)
        collection.objects.link(holder)
        holder.location, holder.scale = (float(x), float(y), float(z)), (float(share),) * 3
        holder.rotation_euler = (0.0, 0.0, math.radians(float(facing)))
        for thing in group.all_objects:
            collection.objects.link(thing)
            if thing.parent is None:
                thing.parent = holder
            for slot in getattr(thing, 'material_slots', []):
                slot.material = finish.made(look)


def run(names, views):
    told = table.rows(TABLE)
    shown = [r for r in table.of(told, 'picture') if not views or r[0] in views]
    for key, name, _ in (row for row in table.of(told, 'piece') if not names or row[0] in names):
        bpy.ops.wm.read_homefile(use_empty=True)
        collection = bpy.data.collections.new(key)
        bpy.context.scene.collection.children.link(collection)
        for make in (turns, blocks, ornaments, plant, statues):
            make(told, key, collection)
        folder = place.of('prop', 'decor', key)
        folder.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(folder / ('%s.blend' % key)), compress=True)
        made = studio.pictured(shown, 0.0, folder, key)
        if not views:
            studio.sheet(made, folder / ('%s-sheet.jpg' % key))
        print('decor: %s (%s) - %s' % (name, key, folder), flush=True)


if __name__ == '__main__':
    run([a for a in sys.argv[1:] if not a.startswith('--')], [a[2:] for a in sys.argv[1:] if a.startswith('--')])
