"""The cars, finished (data/character/car.tsv): the designer's flying car dressed in the house
finishes (finish.tsv), its emblems left out; the grand tourer, the glow kart and the shard made
(car_shape.py, car_part.py). Each is kept as the prop folder's `car/<car>/<car>.blend` and
pictured from every view in the studio (studio.py); a sheet of them for approval.

    py -3.13 -I car.py [car ...] [--view ...]    every car, or the ones named; every view, or --front ...
"""
import math
import sys
from pathlib import Path

import bpy  # noqa: F401 - first, so mathutils is there for the modules below

sys.path.insert(0, str(Path(__file__).resolve().parent))
import car_part
import car_shape
import finish
import place
import studio
import table

TABLE = 'car'


def dressed(told, key):
    """The designer's car, every material it wears swapped for the finish its name begins with,
    and the objects it is told to hide left out."""
    import bpy
    rules = [(start, look) for k, start, look in table.of(told, 'dress') if k == key]
    hidden = [start for k, start in table.of(told, 'hide') if k == key]
    for thing in list(bpy.data.objects):
        if any(thing.name.startswith(start) for start in hidden):
            bpy.data.objects.remove(thing)
            continue
        for slot in getattr(thing, 'material_slots', []):
            if slot.material is None:
                continue
            look = next((look for start, look in rules if slot.material.name.startswith(start)), None)
            if look is None:
                print('car: %s keeps %s' % (thing.name, slot.material.name), flush=True)
                continue
            slot.material = finish.made(look)


def built(told, key):
    """A made car, into a collection of its own."""
    import bpy
    bpy.ops.wm.read_homefile(use_empty=True)
    collection = bpy.data.collections.new(key)
    bpy.context.scene.collection.children.link(collection)
    hulls = car_shape.made(told, key, collection)
    car_part.made(told, key, collection, hulls)


def run(names, views):
    import bpy
    told = table.rows(TABLE)
    cars = [row for row in table.of(told, 'car') if not names or row[0] in names]
    for key, name, source, heading, _ in cars:
        folder = place.of('prop', 'car', key)
        folder.mkdir(parents=True, exist_ok=True)
        match source:
            case 'made':
                built(told, key)
            case _:
                bpy.ops.wm.open_mainfile(filepath=str(table.source()['work'] / source))
                dressed(told, key)
        bpy.ops.wm.save_as_mainfile(filepath=str(folder / ('%s.blend' % key)), compress=True)
        shown = [r for r in table.of(told, 'picture') if not views or r[0] in views]
        made = studio.pictured(shown, float(heading), folder, key)
        if not views:
            studio.sheet(made, folder / ('%s-sheet.jpg' % key))
        print('car: %s (%s) - %s' % (name, key, folder), flush=True)


if __name__ == '__main__':
    run([a for a in sys.argv[1:] if not a.startswith('--')], [a[2:] for a in sys.argv[1:] if a.startswith('--')])
