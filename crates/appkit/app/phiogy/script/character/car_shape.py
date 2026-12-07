"""The made cars' shapes (data/character/car.tsv): a hull lofted through its stations, so its
skin runs unbroken from nose to tail; everything round - a tyre, a rim, a lamp, a pad - turned
from a profile about its axle; slats, trims, seats and fins from the same rows.

    car_shape.made(told, key, collection)   every part of a made car, into its collection
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import finish
import table

BETWEEN = 6   # rings lofted between two stations
ROUND = 40    # points round a smooth ring, or a turned part
FACETS = 12   # points round a faceted ring (a part never smoothed)


def eased(stations, steps=BETWEEN):
    """The stations, and rings between them on a Catmull-Rom curve through every number."""
    held = [stations[0]] + stations + [stations[-1]]
    out = []
    for k in range(1, len(held) - 2):
        p0, p1, p2, p3 = held[k - 1:k + 3]
        for s in range(steps):
            t = s / steps
            out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
                             for a, b, c, d in zip(p0, p1, p2, p3)))
    out.append(stations[-1])
    return out


def ring(x, half, floor, waist, crown, square, count):
    """One cross-section: a superellipse, its upper half up to the crown, its lower down to the
    floor; the first point on the right at the waist."""
    out = []
    for k in range(count):
        turn = 2 * math.pi * k / count
        c, s = math.cos(turn), math.sin(turn)
        y = half * math.copysign(abs(c) ** (2 / square), c)
        z = waist + (crown - waist if s > 0 else waist - floor) * math.copysign(abs(s) ** (2 / square), s)
        out.append((x, y, z))
    return out


def stations(told, key, part):
    return [tuple(float(v) for v in row[2:]) for row in table.of(told, 'station') if row[0] == key and row[1] == part]


def lofted(name, rings, smooth, collection, material):
    """A closed skin through rings of equal count, capped at both ends with a point of its own."""
    import bpy
    count = len(rings[0])
    points = [p for r in rings for p in r]
    ends = [tuple(sum(p[i] for p in r) / count for i in range(3)) for r in (rings[0], rings[-1])]
    points += ends
    faces = [(a * count + k, a * count + (k + 1) % count, (a + 1) * count + (k + 1) % count, (a + 1) * count + k)
             for a in range(len(rings) - 1) for k in range(count)]
    tail, nose = len(points) - 2, len(points) - 1
    faces += [(tail, (k + 1) % count, k) for k in range(count)]
    last = (len(rings) - 1) * count
    faces += [(nose, last + k, last + (k + 1) % count) for k in range(count)]
    return placed(name, points, faces, smooth, collection, material)


def placed(name, points, faces, smooth, collection, material):
    """A mesh object made from points and faces, smoothed so many times, in its finish."""
    import bpy
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    mesh.validate()
    import bmesh
    shell = bmesh.new()
    shell.from_mesh(mesh)
    bmesh.ops.remove_doubles(shell, verts=shell.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(shell, faces=shell.faces)
    shell.to_mesh(mesh)
    shell.free()
    mesh.materials.append(material)
    thing = bpy.data.objects.new(name, mesh)
    collection.objects.link(thing)
    if smooth:
        mesh.shade_smooth()
        rounder = thing.modifiers.new('round', 'SUBSURF')
        rounder.levels = rounder.render_levels = int(smooth)
    else:
        mesh.shade_flat()
    return thing


def turned(name, profile, collection, material, where, facing):
    """A round part: a profile (radius out from the axle, place along it) turned once round the
    axle, the axle along `facing` ('x', 'y' or 'z') through `where`."""
    count = ROUND
    points, faces = [], []
    for k in range(count):
        turn = 2 * math.pi * k / count
        for radius, along in profile:
            a, b = radius * math.cos(turn), radius * math.sin(turn)
            match facing:
                case 'y':
                    points.append((where[0] + a, where[1] + along, where[2] + b))
                case 'x':
                    points.append((where[0] + along, where[1] + a, where[2] + b))
                case 'z':
                    points.append((where[0] + a, where[1] + b, where[2] + along))
                case _:
                    raise ValueError('car_shape: no axle %r' % facing)
    n = len(profile)
    faces = [(k * n + j, k * n + j + 1, ((k + 1) % count) * n + j + 1, ((k + 1) % count) * n + j) for k in range(count) for j in range(n - 1)]
    return placed(name, points, faces, 1, collection, material)


def boxed(name, centre, size, turn, collection, material, smooth=2):
    """A rounded block: a box `size` about `centre`, turned `turn` (degrees about x, y, z),
    bevelled and smoothed so its edges run round."""
    from mathutils import Euler, Vector
    sx, sy, sz = (v / 2 for v in size)
    corners = [Vector((x * sx, y * sy, z * sz)) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    spin = Euler([math.radians(a) for a in turn]).to_matrix()
    points = [tuple(Vector(centre) + spin @ c) for c in corners]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    thing = placed(name, points, faces, smooth, collection, material)
    bevel = thing.modifiers.new('edge', 'BEVEL')
    bevel.width, bevel.segments, bevel.limit_method = min(size) * 0.3, 3, 'NONE'
    thing.modifiers.move(len(thing.modifiers) - 1, 0)
    return thing


def wheel(told, key, row, collection):
    x, track, axle, radius, wide, spokes, rim, tyre, caliper = row
    x, track, axle, radius, wide, spokes = float(x), float(track), float(axle), float(radius), float(wide), int(spokes)
    for side in (1, -1):
        hub = (x, side * track, axle)
        w = wide / 2
        tread = [(radius * 0.70, -w), (radius * 0.93, -w), (radius, -w * 0.7), (radius, w * 0.7), (radius * 0.93, w), (radius * 0.70, w)]
        turned('%s-tyre' % key, [(r, side * a) for r, a in tread], collection, finish.made(tyre), hub, 'y')
        dish = [(radius * 0.70, side * w * 0.9), (radius * 0.66, side * w * 0.6), (radius * 0.18, side * w * 0.75), (radius * 0.10, side * w * 1.0), (0.001, side * w * 1.0)]
        turned('%s-rim' % key, dish, collection, finish.made(rim), hub, 'y')
        for k in range(spokes):
            angle = 360 * k / spokes
            out = radius * 0.42
            centre = (x + out * math.cos(math.radians(angle)), side * (track + w * 0.78), axle + out * math.sin(math.radians(angle)))
            boxed('%s-spoke' % key, centre, (radius * 0.54, 0.03, 0.045), (0, -angle, 0), collection, finish.made(rim), 1)
        boxed('%s-caliper' % key, (x - radius * 0.35, side * (track + w * 0.25), axle + radius * 0.35), (radius * 0.42, 0.06, radius * 0.22), (0, 45, 0), collection, finish.made(caliper), 1)


def ringed(told, key, part):
    """A part's rings, lofted from its stations."""
    smooth = int(next(row[3] for row in table.of(told, 'hull') if row[0] == key and row[1] == part))
    return [ring(*s, ROUND if smooth else FACETS) for s in eased(stations(told, key, part))], smooth


def made(told, key, collection):
    """Every part of a made car, in its finishes, into `collection`; its hulls by part."""
    import bpy
    hulls = {}
    for _, part, look, _, cut in (row for row in table.of(told, 'hull') if row[0] == key):
        rings, smooth = ringed(told, key, part)
        hulls[part] = (lofted('%s-%s' % (key, part), rings, smooth, collection, finish.made(look)), cut)
    for row in (r[1:] for r in table.of(told, 'wheel') if r[0] == key):
        wheel(told, key, row, collection)
    for x, track, height, wide, deep, look in (r[1:] for r in table.of(told, 'pad') if r[0] == key):
        w, d = float(wide), float(deep)
        disc = [(0.001, d), (w * 0.85, d), (w, d * 0.5), (w * 0.8, 0.0), (0.001, 0.0)]
        for side in (1, -1):
            turned('%s-pad' % key, disc, collection, finish.made(look), (float(x), side * float(track), float(height) - d), 'z')
    for x, across, height, radius, way, look in (r[1:] for r in table.of(told, 'lamp') if r[0] == key):
        r, sign = float(radius), float(way)
        face = [(0.001, 0.0), (r * 0.8, 0.0), (r, -sign * 0.012), (r, -sign * 0.03)]
        for side in ((1, -1) if float(across) else (1,)):
            turned('%s-lamp' % key, [(a, sign * -b) for a, b in face], collection, finish.made(look), (float(x), side * float(across), float(height)), 'x')
    return hulls
