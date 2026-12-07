"""The made cars' smaller parts (data/character/car.tsv), on the hulls car_shape.py lofts: the
slats laid over a glass roof, a glowing trim round a part's waist, the seats, the fins, and the
arches cut in a body where its wheels turn.

    car_part.made(told, key, collection, hulls)
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import car_shape
import finish
import table


def tube(name, points, thick, closed, collection, material):
    """A round line through points, `thick` across."""
    import bpy
    line = bpy.data.curves.new(name, 'CURVE')
    line.dimensions, line.bevel_depth, line.bevel_resolution = '3D', thick, 4
    spline = line.splines.new('NURBS')
    spline.points.add(len(points) - 1)
    for point, (x, y, z) in zip(spline.points, points):
        point.co = (x, y, z, 1.0)
    spline.use_cyclic_u, spline.use_endpoint_u, spline.order_u = closed, not closed, 4
    line.materials.append(material)
    thing = bpy.data.objects.new(name, line)
    collection.objects.link(thing)
    return thing


def louvres(told, key, collection):
    """Slats across a glass part, each following its crown from one side's waist to the other."""
    for _, part, start, stop, count, thick, look in (r for r in table.of(told, 'louvre') if r[0] == key):
        stations = car_shape.stations(told, key, part)
        rings = car_shape.eased(stations, 24)
        for k in range(int(count)):
            x = float(start) + (float(stop) - float(start)) * k / max(1, int(count) - 1)
            near = min(rings, key=lambda s: abs(s[0] - x))
            section = car_shape.ring(x, near[1] * 1.015, near[2], near[3], near[4] + float(thick) * 1.5, near[5], car_shape.ROUND)
            crown = [p for p in section if p[2] >= near[3] + 0.6 * (near[4] - near[3])]
            crown.sort(key=lambda p: p[1])
            tube('%s-louvre' % key, crown, float(thick), False, collection, finish.made(look))


def trims(told, key, collection):
    """A glowing (or bright) line round a part at its waist, a touch outside its skin."""
    for _, part, thick, look in (r for r in table.of(told, 'trim') if r[0] == key):
        rings = car_shape.eased(car_shape.stations(told, key, part))
        right = [(s[0], s[1] * 1.012 + float(thick), s[3]) for s in rings]
        left = [(x, -y, z) for x, y, z in right[::-1]]
        tube('%s-trim' % key, right + left, float(thick), True, collection, finish.made(look))


def seats(told, key, collection):
    """A seat: its cushion and its back, rounded blocks, a pair across."""
    for x, across, height, long, wide, back, look in (r[1:] for r in table.of(told, 'seat') if r[0] == key):
        x, across, height, long, wide, back = (float(v) for v in (x, across, height, long, wide, back))
        for side in (1, -1):
            car_shape.boxed('%s-seat' % key, (x, side * across, height), (long, wide, 0.12), (0, 0, 0), collection, finish.made(look))
            car_shape.boxed('%s-back' % key, (x - long / 2, side * across, height + back / 2), (0.12, wide, back), (0, -12, 0), collection, finish.made(look))


def fins(told, key, collection):
    """A flat blade leaning back from its root, splayed out, a pair across where it stands off the middle."""
    for x, across, height, long, high, thick, lean, splay, look in (r[1:] for r in table.of(told, 'fin') if r[0] == key):
        x, across, height, long, high, thick, lean, splay = (float(v) for v in (x, across, height, long, high, thick, lean, splay))
        for side in ((1, -1) if across else (1,)):
            centre = (x - math.sin(math.radians(lean)) * high / 2, side * across, height + math.cos(math.radians(lean)) * high / 2)
            car_shape.boxed('%s-fin' % key, centre, (long, thick, high), (side * splay, lean, 0), collection, finish.made(look), 0)


def arches(told, key, hulls):
    """Each body cut open where a wheel turns: a round hole, a little larger than the wheel,
    from the side in so far; the body's smoothing kept before the cut."""
    import bpy
    rows = [r for r in table.of(told, 'arch') if r[0] == key]
    if not rows:
        return
    larger, inset = float(rows[0][1]), float(rows[0][2])
    for body, cut in hulls.values():
        if cut != 'arch':
            continue
        cutters = []
        for x, track, axle, radius, *_ in (r[1:] for r in table.of(told, 'wheel') if r[0] == key):
            for side in (1, -1):
                r, depth = float(radius) + larger, 1.0
                disc = [(0.001, side * inset), (r, side * inset), (r, side * (inset + depth)), (0.001, side * (inset + depth))]
                cutters.append(car_shape.turned('cutter', disc, bpy.context.scene.collection, finish.made('rubber'), (float(x), 0.0, float(axle)), 'y'))
        for cutter in cutters:
            cutter.modifiers.clear()
            cut_away = body.modifiers.new('arch', 'BOOLEAN')
            cut_away.object, cut_away.operation, cut_away.solver = cutter, 'DIFFERENCE', 'EXACT'
        bpy.context.view_layer.update()
        solid = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mesh = bpy.data.meshes.new_from_object(solid)
        body.modifiers.clear()
        body.data = mesh
        mesh.shade_smooth()
        for cutter in cutters:
            bpy.data.objects.remove(cutter)


def made(told, key, collection, hulls):
    arches(told, key, hulls)
    louvres(told, key, collection)
    trims(told, key, collection)
    seats(told, key, collection)
    fins(told, key, collection)
