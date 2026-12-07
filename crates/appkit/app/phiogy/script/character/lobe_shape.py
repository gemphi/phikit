"""The shapes this table's earrings (`data/character/lobe.tsv`, lobe.py) are made of, from
nothing but points and faces (none of earring.py, jewel.py or gem.py): a ball, a wire, a cut
stone in its rim, a smooth drop, a ribbon bow, a link, a hoop, a hollow drop, a star, a
crescent hung with drops, a bunch of cut stones, open work, and a plate or a wire in one of
the house's own shapes (a Phi letter, Phiogy's p, Phiegg's egg) - each added to the jewel
being made, in the jewel's own frame: x across, z up, its face to -y."""
import functools
import math
import sys
from pathlib import Path

from mathutils import Vector
from mathutils.geometry import tessellate_polygon

sys.path.insert(0, str(Path(__file__).resolve().parent))
import table

LINK = 0.0010   # metres: a link's radius (under half the gap it hangs in, so it enters neither part)
WIRE = 0.00035  # metres: a link's and a rim's wire
GAP = 0.0022    # metres: what a link takes between two parts


class Made:
    """An earring being made: points, faces, each face's look and whether it is cut flat, and
    the metal its links, rims and caps are of."""

    def __init__(self, metal='silver'):
        self.verts, self.faces, self.look, self.flat, self.metal = [], [], [], [], metal

    def add(self, verts, faces, look, flat=False):
        base = len(self.verts)
        self.verts.extend(verts)
        self.faces.extend(tuple(base + i for i in face) for face in faces)
        self.look.extend([look] * len(faces))
        self.flat.extend([flat] * len(faces))


def outline(shape, wide, tall, steps=40):
    """A stone's outline, (x, z) points round its middle: round, square (its corners eased),
    or pear (its point up)."""
    out = []
    for k in range(steps):
        t = 2 * math.pi * k / steps
        match shape:
            case 'square':
                c, s = math.cos(t), math.sin(t)
                out.append((wide / 2 * math.copysign(abs(c) ** 0.35, c), tall / 2 * math.copysign(abs(s) ** 0.35, s)))
            case 'pear':
                out.append((wide / 2 * math.sin(t) * math.sin(t / 2) / 0.77, tall * (math.cos(t) + 1) / 2 - tall / 2))
            case _:
                out.append((wide / 2 * math.cos(t), tall / 2 * math.sin(t)))
    return out


def spaced(edge, count):
    """`count` places evenly along an outline's own length, the first half a step from its
    start (a pear's points crowd at its tip, so not evenly by their number)."""
    along = [0.0]
    for k in range(len(edge)):
        a, b = edge[k], edge[(k + 1) % len(edge)]
        along.append(along[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    out, at = [], 0
    for k in range(count):
        want = along[-1] * (k + 0.5) / count
        while along[at + 1] < want:
            at += 1
        out.append(edge[at])
    return out


def ball(made, centre, radius, look, squash=(1.0, 1.0, 1.0), rows=14, cols=24, flat=False):
    """A pearl, a bead, or (squashed) a bow's wing or knot; few rows and cut flat, a ball set
    all over with small stones."""
    verts = [centre + Vector((0, 0, radius * squash[2]))]
    for i in range(1, rows):
        a = math.pi * i / rows
        verts += [centre + Vector((radius * squash[0] * math.sin(a) * math.cos(2 * math.pi * k / cols), radius * squash[1] * math.sin(a) * math.sin(2 * math.pi * k / cols),
                                   radius * squash[2] * math.cos(a))) for k in range(cols)]
    verts.append(centre - Vector((0, 0, radius * squash[2])))
    faces = [(0, 1 + (k + 1) % cols, 1 + k) for k in range(cols)]
    for i in range(rows - 2):
        faces += [(1 + i * cols + k, 1 + i * cols + (k + 1) % cols, 1 + (i + 1) * cols + (k + 1) % cols, 1 + (i + 1) * cols + k) for k in range(cols)]
    last = len(verts) - 1
    faces += [(last, 1 + (rows - 2) * cols + k, 1 + (rows - 2) * cols + (k + 1) % cols) for k in range(cols)]
    made.add(verts, faces, look, flat)
    return len(made.verts) - len(verts)


def tube(made, path, radius, look, sides=8):
    """A wire along a closed path."""
    n, verts, faces, last = len(path), [], [], None
    for i in range(n):
        t = (path[(i + 1) % n] - path[i - 1]).normalized()
        u = t.orthogonal() if last is None else last - t * last.dot(t)
        u = (u if u.length > 1e-9 else t.orthogonal()).normalized()
        v, last = t.cross(u), u
        verts += [path[i] + (u * math.cos(2 * math.pi * k / sides) + v * math.sin(2 * math.pi * k / sides)) * radius for k in range(sides)]
    for i in range(n):
        j = (i + 1) % n
        faces += [(i * sides + k, i * sides + (k + 1) % sides, j * sides + (k + 1) % sides, j * sides + k) for k in range(sides)]
    made.add(verts, faces, look)


def turned(edge, turn):
    """An outline turned about its middle (radians; a pear's point, up, goes to the left)."""
    c, s = math.cos(turn), math.sin(turn)
    return [(x * c - z * s, x * s + z * c) for x, z in edge]


def stone(made, centre, shape, wide, tall, look, turn=0.0):
    """A cut stone in a metal rim: over its outline a crown stepping in to a flat table, under
    it a pavilion drawn to a point, every face flat."""
    edge = turned(outline(shape, wide, tall, 16 if shape != 'pear' else 20), turn)
    n, deep = len(edge), min(wide, tall) * 0.30
    girdle = [centre + Vector((x, 0, z)) for x, z in edge]
    table_ = [centre + Vector((x * 0.6, -deep * 0.55, z * 0.6)) for x, z in edge]
    verts = girdle + table_ + [centre + Vector((0, -deep * 0.55, 0)), centre + Vector((0, deep, 0))]
    top, foot = 2 * n, 2 * n + 1
    faces = [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)]
    faces += [(n + k, n + (k + 1) % n, top) for k in range(n)]
    faces += [((k + 1) % n, k, foot) for k in range(n)]
    made.add(verts, faces, look, flat=True)
    tube(made, [centre + Vector((x * 1.04, 0, z * 1.04)) for x, z in turned(outline(shape, wide, tall), turn)], WIRE * 1.4, made.metal)


def drop(made, top, long, wide, look, rows=24, cols=28, deep=1.0):
    """A smooth drop, its point up at `top`, a small cap on it; `deep` under 1, a flat one."""
    verts = [top.copy()]
    for i in range(1, rows):
        t = math.pi * i / rows
        r = wide / 2 * math.sin(t) * math.sin(t / 2) / 0.77
        verts += [top + Vector((r * math.cos(2 * math.pi * k / cols), deep * r * math.sin(2 * math.pi * k / cols), -long * (1 - math.cos(t)) / 2)) for k in range(cols)]
    verts.append(top - Vector((0, 0, long)))
    faces = [(0, 1 + (k + 1) % cols, 1 + k) for k in range(cols)]
    for i in range(rows - 2):
        faces += [(1 + i * cols + k, 1 + i * cols + (k + 1) % cols, 1 + (i + 1) * cols + (k + 1) % cols, 1 + (i + 1) * cols + k) for k in range(cols)]
    last = len(verts) - 1
    faces += [(last, 1 + (rows - 2) * cols + k, 1 + (rows - 2) * cols + (k + 1) % cols) for k in range(cols)]
    made.add(verts, faces, look)
    ball(made, top - Vector((0, 0, long * 0.045)), wide * 0.11, made.metal, squash=(1.0, 1.0, 1.25), rows=8, cols=14)


def bow(made, top, wide, look):
    """A ribbon bow: two full wings drawn in to a knot."""
    tall, deep = wide * 0.50, wide * 0.16
    middle = top - Vector((0, 0, tall * 0.42))
    for side in (1, -1):
        start = ball(made, middle + Vector((side * wide * 0.27, 0, 0)), 1.0, look, squash=(wide * 0.25, deep, tall * 0.5), rows=16, cols=28)
        for v in made.verts[start:]:
            pinch = 0.30 + 0.70 * min(1.0, abs(v.x - middle.x) / (wide * 0.5)) ** 0.8
            v.y, v.z = middle.y + (v.y - middle.y) * pinch, middle.z + (v.z - middle.z) * pinch
    ball(made, middle, 1.0, look, squash=(wide * 0.075, deep * 0.85, tall * 0.26), rows=10, cols=18)
    return middle.z - tall * 0.26


def link(made, top):
    """A small link, seen edge on, between two parts."""
    centre = top - Vector((0, 0, GAP / 2))
    tube(made, [centre + Vector((0, LINK * math.cos(2 * math.pi * k / 16), LINK * math.sin(2 * math.pi * k / 16))) for k in range(16)], WIRE, made.metal)
    return top.z - GAP


def hoop(made, centre, radius, wire, look, steps=48):
    """A round wire, face on."""
    tube(made, [centre + Vector((radius * math.cos(2 * math.pi * k / steps), 0, radius * math.sin(2 * math.pi * k / steps))) for k in range(steps)], wire, look, sides=10)


def loop(made, top, long, wide, wire, look):
    """A hollow drop: a wire round a pear's outline, its point up at `top`, a cap on the point."""
    tube(made, [top + Vector((x, 0, z - long / 2)) for x, z in outline('pear', wide, long, 64)], wire, look, sides=10)
    ball(made, top - Vector((0, 0, wire * 0.5)), wire * 1.5, made.metal, rows=8, cols=14)


def star(made, centre, radius, count, look):
    """A star, a point up, raised to its middle on both faces: every face flat."""
    edge = [centre + Vector(((radius, radius * 0.45)[k % 2] * math.sin(math.pi * k / count), 0, (radius, radius * 0.45)[k % 2] * math.cos(math.pi * k / count))) for k in range(2 * count)]
    n = len(edge)
    verts = edge + [centre + Vector((0, -radius * 0.28, 0)), centre + Vector((0, radius * 0.28, 0))]
    made.add(verts, [((k + 1) % n, k, n) for k in range(n)] + [(k, (k + 1) % n, n + 1) for k in range(n)], look, flat=True)


def crescent(made, top, radius, count, small, look, other):
    """A crescent - a ring, a smaller ring high inside it, grains between them along the
    foot - hung with `count` smooth drops; where the lowest ends (z)."""
    centre = top - Vector((0, 0, radius))
    hoop(made, centre, radius, WIRE * 2.2, look)
    hoop(made, centre + Vector((0, 0, radius * 0.28)), radius * 0.66, WIRE * 2.2, look)
    for k in range(7):
        a = math.radians(204 + 22 * k)
        ball(made, centre + Vector((radius * 0.80 * math.cos(a), 0, radius * 0.80 * math.sin(a))), radius * 0.105, look, rows=8, cols=12)
    for k in range(count):
        a = math.radians(215 + 110 * (k + 0.5) / count)
        drop(made, centre + Vector((radius * math.cos(a), 0, radius * math.sin(a) - WIRE * 2.2)), 4.4 * small, 2 * small, other, rows=14, cols=16)
    return centre.z - radius - WIRE * 2.2 - 4.4 * small


def bunch(made, top, rows, size, look):
    """Cut pears, points up, in rows of one, two ... `rows`, and back to one; where it ends (z)."""
    counts = list(range(1, rows + 1)) + list(range(rows - 1, 0, -1))
    wide = size * 0.66
    for row, count in enumerate(counts):
        for k in range(count):
            stone(made, top + Vector(((k - (count - 1) / 2) * wide * 1.14, 0, -size * (0.5 + 1.05 * row))), 'pear', wide, size, look)
    return top.z - size * (1.05 * len(counts) - 0.05)


def lace(made, top, long, wide, count, look, inner=0.50):
    """Open work: a wire round a pear's outline, a smaller one low inside it, small wire
    rings all round between the two, and a grain in the middle."""
    centre = top - Vector((0, 0, long / 2))
    low = Vector((0, 0, -long * (1 - inner) * 0.30))
    tube(made, [centre + Vector((x, 0, z)) for x, z in outline('pear', wide, long, 64)], WIRE * 1.8, look)
    tube(made, [centre + low + Vector((x * inner, 0, z * inner)) for x, z in outline('pear', wide, long, 64)], WIRE * 1.8, look)
    between, room = (1 + inner) / 2, wide * (1 - inner) / 4
    for x, z in spaced(outline('pear', wide * between, long * between, 240), count):
        hoop(made, centre + low / 2 + Vector((x, 0, z)), room * 0.86, WIRE * 1.2, look, steps=20)
    ball(made, centre + low + Vector((0, 0, -long * inner * 0.16)), wide * inner * 0.20, look, rows=10, cols=16)


@functools.lru_cache(maxsize=None)
def house(key):
    """A house shape of data/character/phi-outline.tsv (a Phi font's letter, Phiogy's p,
    Phiegg's egg): its closed runs of (x, z) points, top at 0, 1 tall, middle at x 0."""
    return tuple(tuple(tuple(float(v) for v in point.split(',')) for point in points.split()) for name, points in table.of(table.rows('phi-outline'), 'run') if name == key)


def shaped(key, top, tall, turn):
    """A house shape's runs as points: `tall` high, turned (radians) about its middle, its top
    at `top`."""
    c, s = math.cos(turn), math.sin(turn)
    runs = [[(x * c - (z + 0.5) * s, x * s + (z + 0.5) * c) for x, z in run] for run in house(key)]
    high, low = max(z for run in runs for _, z in run), min(z for run in runs for _, z in run)
    size = tall / (high - low)
    return [[top + Vector((x * size, 0, (z - high) * size)) for x, z in run] for run in runs]


def cut(made, top, key, tall, look, turn=0.0):
    """A plate cut to a house shape, its counters open, a wire of the jewel's metal round
    every edge of its face."""
    runs = shaped(key, top, tall, turn)
    points = [p for run in runs for p in run]
    n, half = len(points), Vector((0, max(tall * 0.035, WIRE * 2), 0))
    faces = []
    for a, b, c in tessellate_polygon(runs):
        face = (a, b, c) if (points[b] - points[a]).cross(points[c] - points[a]).y < 0 else (a, c, b)
        faces += [face, (face[0] + n, face[2] + n, face[1] + n)]
    start = 0
    for run in runs:
        faces += [(start + k, start + (k + 1) % len(run), n + start + (k + 1) % len(run), n + start + k) for k in range(len(run))]
        start += len(run)
    made.add([p - half for p in points] + [p + half for p in points], faces, look, flat=True)
    for run in runs:
        tube(made, [p - half for p in run], WIRE * 1.3, made.metal, sides=6)


def traced(made, top, key, tall, look, turn=0.0):
    """A house shape in open work: a wire along every edge of it, nothing between."""
    for run in shaped(key, top, tall, turn):
        tube(made, run, max(tall * 0.03, WIRE * 2), look)
