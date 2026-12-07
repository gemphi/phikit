"""The decor pieces' shapes (data/character/decor.tsv) that are not turned or blocks: a blade -
petal, sepal, leaf, palmette lobe - swept along a bending line and cupped across; the flower's
stems, blooms, buds and stamens; a palmette's fan, a clock's hour marks and hands, a hanging
swag, a scrolled board.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import car_part
import car_shape
import finish

ALONG, ACROSS = 24, 8  # a blade's points along and across
GOLDEN = 137.5         # degrees between one leaf or stem and the next, as a plant sets them


def shaped(way, u):
    """How wide a blade is along it (0 at its root, 1 at its tip), a share of its width."""
    match way:
        case 'petal':
            return max(math.sin(math.pi * u ** 0.8) ** 0.7, 0.18 * (1 - u))
        case 'leaf':
            return (1 - u ** 3) ** 0.5 * min(1.0, u * 8 + 0.2)
        case _:
            raise ValueError('decor_shape: no blade %r' % way)


def blade(name, root, frame, length, width, lift, bend, cup, way, collection, material, thick=0.0012):
    """A blade: its middle line rising at `lift` (radians over its frame's out) and bending over by
    `bend` along its length, cupped across by `cup`; `frame` the matrix whose columns are its out,
    across and up. UVs run across and along, for a petal's or leaf's gradient."""
    from mathutils import Vector
    step, here, line = length / ALONG, Vector((0.0, 0.0)), []
    for k in range(ALONG + 1):
        angle = lift - bend * k / ALONG
        line.append((here.copy(), angle))
        here += Vector((math.cos(angle), math.sin(angle))) * step
    points, uvs = [], []
    for k, (p, angle) in enumerate(line):
        u = k / ALONG
        w = width * shaped(way, u)
        normal = Vector((-math.sin(angle), math.cos(angle)))
        for j in range(ACROSS + 1):
            v = 2 * j / ACROSS - 1
            lift_off = cup * w * v * v
            local = Vector((p.x + normal.x * lift_off, v * w, p.y + normal.y * lift_off))
            points.append(tuple(Vector(root) + frame @ local))
            uvs.append((v * 0.5 + 0.5, u))
    n = ACROSS + 1
    faces = [(k * n + j, k * n + j + 1, (k + 1) * n + j + 1, (k + 1) * n + j) for k in range(ALONG) for j in range(ACROSS)]
    thing = car_shape.placed(name, points, faces, 1, collection, material)
    layer = thing.data.uv_layers.new(name='along')
    for loop in thing.data.loops:
        layer.data[loop.index].uv = uvs[loop.vertex_index]
    solid = thing.modifiers.new('thick', 'SOLIDIFY')
    solid.thickness = thick
    thing.modifiers.move(len(thing.modifiers) - 1, 0)
    return thing


def turned_frame(azimuth, tilt=0.0):
    """A frame turned `azimuth` degrees round z, its up tipped `tilt` degrees toward its out."""
    from mathutils import Matrix
    return Matrix.Rotation(math.radians(azimuth), 3, 'Z') @ Matrix.Rotation(math.radians(-tilt), 3, 'Y')


def leaves(root, count, length, width, bend, look, collection):
    """Blades arching out of a root, each set round from the last by the golden angle."""
    for k in range(int(count)):
        spread = (k * 0.618) % 1.0
        blade('leaf', root, turned_frame(k * GOLDEN), length * (0.7 + 0.3 * spread), width, 1.40 - 0.45 * ((k * 0.382) % 1.0),
              bend * (0.7 + 0.3 * spread), 0.35, 'leaf', collection, finish.made(look), 0.002)


def stems(root, count, high, thick, look, collection):
    """Flower stems rising from the root, leaning out a little, each set round by the golden angle;
    their tops and the way each top points."""
    from mathutils import Vector
    tops = []
    for k in range(int(count)):
        turn = math.radians(k * GOLDEN + 20)
        out = Vector((math.cos(turn), math.sin(turn), 0.0))
        h = high * (1 - 0.1 * k)
        line = [Vector(root) + out * (0.18 * h * t * t) + Vector((0, 0, h * t)) for t in (i / 8 for i in range(9))]
        car_part.tube('stem', [tuple(p) for p in line], thick, False, collection, finish.made(look))
        tops.append((line[-1], (line[-1] - line[-2]).normalized(), math.degrees(turn)))
    return tops


def bloom(top, length, petal, sepal, cup, recurve, rise, look, stamens, stamen_looks, collection):
    """An open flower: three broad petals and three narrow sepals between them, rising from the
    throat and curling back; its stamens curving up from the middle, an anther at each tip."""
    from mathutils import Vector
    where, _, azimuth = top
    frame = turned_frame(azimuth, 55)
    for k in range(6):
        wide = petal if k % 2 == 0 else sepal
        tepal = frame @ turned_frame(k * 60 + 30)
        blade('tepal', where, tepal, length, length * wide, rise, recurve, cup, 'petal', collection, finish.made(look))
    filament, anther = stamen_looks
    for k in range(int(stamens)):
        turn = math.radians(k * 360 / int(stamens))
        line = [where + frame @ Vector((math.cos(turn) * 0.25 * length * t, math.sin(turn) * 0.25 * length * t, 0.8 * length * t * (1 - 0.25 * t)))
                for t in (i / 6 for i in range(7))]
        car_part.tube('stamen', [tuple(p) for p in line], 0.0009, False, collection, finish.made(filament))
        car_shape.boxed('anther', tuple(line[-1]), (0.008, 0.003, 0.003), (0, 0, math.degrees(turn) + 90), collection, finish.made(anther), 1)


def bud(top, length, thick, look, collection):
    """A closed flower: a slim spindle along its stem's way."""
    where, way, _ = top
    tilt = math.degrees(math.acos(max(-1.0, min(1.0, way.z))))
    profile = [(0.001, 0.0), (thick * 0.6, length * 0.1), (thick, length * 0.45), (thick * 0.55, length * 0.85), (0.001, length)]
    part = car_shape.turned('bud', profile, collection, finish.made(look), (0.0, 0.0, 0.0), 'z')
    part.location, part.rotation_euler = where, (0.0, math.radians(tilt), math.atan2(way.y, way.x))


def fan(root, count, length, opens, look, collection):
    """A palmette: lobes opening upward from a root on a front face."""
    from mathutils import Matrix
    for k in range(int(count)):
        angle = math.radians(90 - opens / 2 + opens * k / max(1, int(count) - 1))
        frame = Matrix(((0, 0, 1), (math.cos(angle), -math.sin(angle), 0), (math.sin(angle), math.cos(angle), 0)))
        blade('lobe', root, frame, length * (0.75 + 0.25 * math.sin(math.pi * k / max(1, int(count) - 1))), length * 0.24, 0.0, 0.0, 0.15, 'petal', collection, finish.made(look), 0.003)


def ring(centre, radius, count, size, look, collection):
    """Small blocks round a circle on a front face, each pointing out from the middle."""
    for k in range(int(count)):
        angle = 360 * k / int(count)
        a = math.radians(angle)
        where = (centre[0], centre[1] + radius * math.sin(a), centre[2] + radius * math.cos(a))
        car_shape.boxed('mark', where, size, (-angle, 0, 0), collection, finish.made(look), 1)


def hand(pivot, length, wide, angle, look, collection):
    """A clock hand from its pivot, `angle` degrees round from twelve with the clock."""
    a = math.radians(angle)
    where = (pivot[0], pivot[1] + length / 2 * math.sin(a), pivot[2] + length / 2 * math.cos(a))
    car_shape.boxed('hand', where, (0.002, wide, length), (-angle, 0, 0), collection, finish.made(look), 1)


def swag(start, stop, sag, thick, look, collection):
    """A garland hanging between two points, bellied out from the face a little."""
    from mathutils import Vector
    a, b = Vector(start), Vector(stop)
    line = [a + (b - a) * t + Vector((sag * 0.3 * math.sin(math.pi * t), 0, -sag * math.sin(math.pi * t))) for t in (i / 16 for i in range(17))]
    car_part.tube('swag', [tuple(p) for p in line], thick, False, collection, finish.made(look))


def scroll(width, thick, look, pairs, collection):
    """A flat board along a line in the y-z plane, as wide as `width` across x, curling over."""
    import bpy
    from mathutils import Matrix
    line = bpy.data.curves.new('scroll', 'CURVE')
    line.dimensions, line.extrude, line.bevel_depth, line.bevel_resolution = '2D', width / 2, thick / 2, 3
    spline = line.splines.new('NURBS')
    spline.points.add(len(pairs) - 1)
    for point, (y, z) in zip(spline.points, pairs):
        point.co = (y, z, 0.0, 1.0)
    spline.use_endpoint_u, spline.order_u = True, 4
    line.materials.append(finish.made(look))
    thing = bpy.data.objects.new('scroll', line)
    thing.matrix_world = Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
    collection.objects.link(thing)
