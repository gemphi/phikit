"""Stones and their settings, for the jewellery built in code (earring.py, jewel.py): a cabochon
(a smooth dome on a flat back), a faceted stone (crown and back cut in flat facets), a pavé ball
(a ball set all over with small stones: flat facets, each turned a little, so it glitters), a
bead, and the metal rim (bezel) a stone sits in.

Each is drawn in its own frame, `put(x, y, z)` to the world: `x` across, `y` down, `z` out
(toward who looks at it), in metres; `add(verts, faces, look, smooth)` takes what is made. The
outlines: `round`, `oval`, `pear` (its point up, as a drop hangs), `pear-down` (point down),
`emerald` (a rectangle, its corners cut) and `cushion` (a rectangle, its corners rounded).

The cuts of the two gem charts the user sent on 1 December 2026 are here beside those:
`marquise` (a pointed oval), `trilliant` (a triangle, its point up), `heart`, `briolette` (a
long drop, more pointed than a pear), `square` and `princess` (a square), `baguette` and
`tapered-baguette` (a narrow rectangle, the tapered one narrower at its head), `octagon`, and
`antique-cushion` (a cushion, rounder than `cushion`). A cut's outline is all that is drawn
here: `square`, `princess` and `baguette` are one rectangle, told apart by the width and height
the caller gives them, not by their facets."""
import math
import random
from mathutils import Vector
SIDES = 20
# A pear's widest share of the `tear` curve below (sin t sin t/2 at its most).
PEAR = 0.7698
# How wide a tapered baguette's head is, a share of its foot.
TAPER = 0.55
def fit_box(points, w, h):
    """Points scaled and shifted so they fill `w` by `h` exactly, their middle at (0, 0): a cut
    drawn from a curve or a ring of corners comes out whatever size its own formula gives."""
    xs, ys = [x for x, _ in points], [y for _, y in points]
    wide, tall = max(xs) - min(xs), max(ys) - min(ys)
    mx, my = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    sx, sy = w / wide if wide > 1e-12 else 1.0, h / tall if tall > 1e-12 else 1.0
    return [((x - mx) * sx, (y - my) * sy) for x, y in points]
def cornered(shape, w, h):
    """The corners of a cut that is drawn as a straight-sided polygon (x right, y down), or
    None where the cut is a curve. `walked` then lays points evenly round them."""
    a, b = w / 2, h / 2
    match shape:
        case 'square' | 'princess' | 'baguette':
            return [(a, -b), (a, b), (-a, b), (-a, -b)]
        case 'tapered-baguette':
            return [(a * TAPER, -b), (a, b), (-a, b), (-a * TAPER, -b)]
        case 'trilliant':
            # A triangle on its base, its point up (y is down, so the point is -b).
            return [(0.0, -b), (a, b), (-a, b)]
        case 'octagon':
            # A regular eight, a flat side at its head and foot (the corners half a step round),
            # brought back to `w` by `h`: its corners stand further out than its flats.
            ring = [(math.sin(2 * math.pi * (k + 0.5) / 8), -math.cos(2 * math.pi * (k + 0.5) / 8)) for k in range(8)]
            return fit_box(ring, w, h)
        case _:
            return None
def outline(shape, w, h, n=SIDES):
    """A stone's outline, its middle at (0, 0): (x, y) points, y down, `w` wide and `h` tall."""
    straight = cornered(shape, w, h)
    if straight is not None:
        return walked(straight, n)
    out = []
    for k in range(n):
        t = 2 * math.pi * k / n
        match shape:
            case 'round' | 'oval':
                out.append((w / 2 * math.sin(t), -h / 2 * math.cos(t)))
            case 'pear' | 'pear-down':
                x, y = w / 2 / PEAR * math.sin(t) * math.sin(t / 2), h * (1 - math.cos(t)) / 2 - h / 2
                out.append((x, y if shape == 'pear' else -y))
            case 'emerald' | 'cushion':
                # Round a rectangle's corners (cushion) or cut them (emerald), by the angle.
                c, s = math.cos(t), math.sin(t)
                p = 8.0 if shape == 'cushion' else 1.0
                if shape == 'emerald':
                    # A rectangle with its corners cut a fifth of the shorter side.
                    cut = 0.2 * min(w, h)
                    corners = [(w / 2 - cut, -h / 2), (w / 2, -h / 2 + cut), (w / 2, h / 2 - cut), (w / 2 - cut, h / 2),
                               (-w / 2 + cut, h / 2), (-w / 2, h / 2 - cut), (-w / 2, -h / 2 + cut), (-w / 2 + cut, -h / 2)]
                    return walked(corners, n)
                r = (abs(s) ** p + abs(c) ** p) ** (-1.0 / p)
                out.append((w / 2 * s * r, -h / 2 * c * r))
            case 'antique-cushion':
                # A cushion rounded further: the same corner, at a lower power.
                c, s = math.cos(t), math.sin(t)
                r = (abs(s) ** 4.0 + abs(c) ** 4.0) ** -0.25
                out.append((w / 2 * s * r, -h / 2 * c * r))
            case 'marquise':
                # A pointed oval, as the cut is: two circular arcs meeting in a point at the
                # head and the foot. For a half-width `a` and half-height `b`, the arc's circle
                # has radius r and stands off the middle by d, so that it passes through the
                # widest point (r - d = a) and through the point (r^2 - b^2 = d^2).
                a, b = w / 2, h / 2
                r = (a * a + b * b) / (2 * a)
                d = r - a
                y = -b * math.cos(t)
                across = math.sqrt(max(0.0, r * r - y * y)) - d
                out.append((math.copysign(across, math.sin(t)) if t % math.pi else 0.0, y))
            case 'briolette':
                # A long drop, its point up: a pear's curve, drawn to a sharper head.
                x = w / 2 / PEAR * math.sin(t) * abs(math.sin(t / 2)) ** 1.35
                out.append((x, h * (1 - math.cos(t)) / 2 - h / 2))
            case 'heart':
                # The heart curve, its notch at the head; brought back to `w` by `h` below.
                out.append((math.sin(t) ** 3,
                            -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) / 16))
            case _:
                raise ValueError(shape)
    return fit_box(out, w, h) if shape == 'heart' else out
def walked(corners, n):
    """`n` points evenly along a closed polygon's edges, from its first corner."""
    edges = [(Vector(corners[i]), Vector(corners[(i + 1) % len(corners)])) for i in range(len(corners))]
    total = sum((b - a).length for a, b in edges)
    out, k = [], 0
    for a, b in edges:
        count = max(1, round(n * (b - a).length / total))
        out.extend(tuple(a + (b - a) * (j / count)) for j in range(count))
        k += count
    return out
def domed(put, ring, top, rings, look, add, smooth, back=0.0):
    """A solid on a ring: shrinking rings rising to `top` at the middle (`rings` the profile:
    (scale, height) pairs, outward to inward), a flat back `back` behind the ring."""
    verts, faces, n = [], [], len(ring)
    for s, z in rings:
        verts.extend(put(x * s, y * s, z) for x, y in ring)
    verts.append(put(0.0, 0.0, top))
    middle = len(verts) - 1
    for r in range(len(rings) - 1):
        faces.extend((r * n + k, r * n + (k + 1) % n, (r + 1) * n + (k + 1) % n, (r + 1) * n + k) for k in range(n))
    last = (len(rings) - 1) * n
    faces.extend((last + k, last + (k + 1) % n, middle) for k in range(n))
    # The back: the ring, flat, a little behind.
    start = len(verts)
    verts.extend(put(x, y, back) for x, y in ring)
    faces.extend((k, start + k, start + (k + 1) % n, (k + 1) % n) for k in range(n))
    faces.append(tuple(start + k for k in reversed(range(n))))
    add(verts, faces, look, smooth)
def cabochon(put, shape, w, h, dome, look, add):
    """A smooth stone, domed `dome` high over its flat back."""
    rings = [(math.cos(math.pi / 2 * k / 6), dome * math.sin(math.pi / 2 * k / 6)) for k in range(6)]
    domed(put, outline(shape, w, h), dome, rings, look, add, True)
def faceted(put, shape, w, h, depth, look, add, both=False):
    """A cut stone: its girdle, a crown of facets to a flat table `depth` out, and behind, a
    pavilion to a point (or, `both`, a second crown: a drop seen from either side)."""
    ring = outline(shape, w, h, 16)
    domed(put, ring, depth * 0.62, [(1.0, 0.0), (0.82, depth * 0.38), (0.55, depth * 0.62)], look, add, False, back=-depth * (0.62 if both else 0.9))
def bezel(put, shape, w, h, wire, look, add, n=SIDES):
    """The metal rim a stone sits in: a wire round its outline, just outside it."""
    ring = outline(shape, w + 2 * wire, h + 2 * wire, n)
    tube(put, [(x, y, 0.0) for x, y in ring], wire, look, add, closed=True)
def tube(put, path, radius, look, add, closed=False, sides=8):
    """A wire along `path`, (x, y, z) points of the frame."""
    points = [put(*p) for p in path]
    world_tube(points, radius, look, add, closed, sides)
def world_tube(points, radius, look, add, closed=False, sides=8):
    """A wire along points in the world, round in section, its open ends capped."""
    n, verts, faces, last = len(points), [], [], None
    for i in range(n):
        ahead = points[(i + 1) % n if closed else min(i + 1, n - 1)]
        behind = points[(i - 1) % n if closed else max(i - 1, 0)]
        t = (ahead - behind).normalized()
        u = t.orthogonal() if last is None else last - t * last.dot(t)
        u = (u if u.length > 1e-9 else t.orthogonal()).normalized()
        v, last = t.cross(u), u
        verts.extend(points[i] + (u * math.cos(c) + v * math.sin(c)) * radius for c in (2 * math.pi * k / sides for k in range(sides)))
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        faces.extend((i * sides + k, i * sides + (k + 1) % sides, j * sides + (k + 1) % sides, j * sides + k) for k in range(sides))
    if not closed:
        faces.append(tuple(reversed(range(sides))))
        faces.append(tuple((n - 1) * sides + k for k in range(sides)))
    add(verts, faces, look, True)
def ball(centre, radius, look, add, rows=10, sides=16):
    """A smooth bead, its middle at `centre` (in the world)."""
    verts, faces = [], []
    for i in range(1, rows):
        a = math.pi * i / rows
        verts.extend(centre + Vector((math.sin(a) * math.cos(b), math.sin(a) * math.sin(b), math.cos(a))) * radius for b in (2 * math.pi * k / sides for k in range(sides)))
    verts.extend([centre + Vector((0, 0, radius)), centre - Vector((0, 0, radius))])
    top, foot = len(verts) - 2, len(verts) - 1
    for i in range(rows - 2):
        faces.extend((i * sides + k, (i + 1) * sides + k, (i + 1) * sides + (k + 1) % sides, i * sides + (k + 1) % sides) for k in range(sides))
    faces.extend((top, k, (k + 1) % sides) for k in range(sides))
    last = (rows - 2) * sides
    faces.extend((foot, last + (k + 1) % sides, last + k) for k in range(sides))
    add(verts, faces, look, True)
_ICO = {}
def icosphere(level):
    """A unit icosphere's points and triangles, `level` times split."""
    if level in _ICO:
        return _ICO[level]
    g = (1 + 5 ** 0.5) / 2
    points = [Vector(p).normalized() for p in ((-1, g, 0), (1, g, 0), (-1, -g, 0), (1, -g, 0), (0, -1, g), (0, 1, g), (0, -1, -g), (0, 1, -g), (g, 0, -1), (g, 0, 1), (-g, 0, -1), (-g, 0, 1))]
    tris = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
            (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    for _ in range(level):
        middle, split = {}, []
        def half(a, b):
            key = (min(a, b), max(a, b))
            if key not in middle:
                points.append(((points[a] + points[b]) / 2).normalized())
                middle[key] = len(points) - 1
            return middle[key]
        for a, b, c in tris:
            ab, bc, ca = half(a, b), half(b, c), half(c, a)
            split.extend([(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)])
        tris = split
    _ICO[level] = (points, tris)
    return _ICO[level]
def pave(centre, radius, look, add, seed=0, level=3):
    """A ball set all over with small stones: an icosphere's flat facets, each point a little in
    or out, so the facets catch the light each its own way."""
    rand = random.Random(seed)
    points, tris = icosphere(level)
    add([centre + p * radius * (1.0 + rand.uniform(-0.05, 0.05)) for p in points], tris, look, False)
def pave_dome(put, shape, w, h, dome, look, add, seed=0):
    """A flat brooch set all over with small stones: a low dome of flat facets, each a little in or out."""
    rand = random.Random(seed)
    ring = outline(shape, w, h, 24)
    rings = [(math.cos(math.pi / 2 * k / 5), dome * math.sin(math.pi / 2 * k / 5)) for k in range(5)]
    jitter = lambda x, y, z: put(x, y, z * (1.0 + rand.uniform(-0.25, 0.25)) + dome * rand.uniform(-0.04, 0.04))
    domed(jitter, ring, dome, rings, look, add, False)
