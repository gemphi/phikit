"""The earrings built in code (`data/character/earring.tsv`), beside the file's own pair: hoops,
open teardrops and solid drops, pearls, bead strands, studs, chandeliers, a hoop round a
pearl, and letter charms cut from the kit's own Phi-Pill font. They are the earrings of the
runway studies (30 November 2026: large hoops, drop earrings, beaded dangles). Each pair hangs
from the pierce in the lobe, where the file's pair hangs, turned a little toward the front so
a front picture shows its face, and each side is weighted wholly to its ear's lobe bone, so it
moves with the ear as a face moves it. Everything here is in Blender's world (z up, the front
-y); a pair is made for the left ear and mirrored."""
import math

import bpy
import bmesh
from mathutils import Vector

import gem
import glyph
import table

# The pierce in the left lobe, where the file's pair hangs (its pin's top), and the bone the
# lobe follows on each side.
PIERCE = Vector((0.0772, -0.0350, 1.5895))
BONE = {1: 'DEF-ear.L.004', -1: 'DEF-ear.R.004'}
TURN = math.radians(35.0)
SIDES = 10
FONT = table.HERE.parents[1] / 'asset' / 'font' / 'PhiPillOpen-Light.otf'
# The looks: colour (linear), how metal, how rough, how solid.
LOOK = {'gold': ((0.80, 0.474, 0.081), 1.0, 0.28, 1.0), 'silver': ((0.86, 0.86, 0.88), 1.0, 0.22, 1.0),
        'rose': ((0.80, 0.42, 0.33), 1.0, 0.28, 1.0), 'black': ((0.02, 0.02, 0.024), 0.7, 0.3, 1.0),
        'pearl': ((0.86, 0.82, 0.74), 0.0, 0.25, 1.0), 'blush': ((0.926, 0.644, 0.845), 0.0, 0.4, 1.0),
        'pink': ((1.0, 0.09, 0.40), 0.0, 0.3, 1.0), 'turquoise': ((0.05, 0.58, 0.53), 0.0, 0.3, 1.0),
        'red': ((0.58, 0.02, 0.04), 0.0, 0.3, 1.0), 'crystal': ((0.85, 0.92, 1.0), 0.0, 0.05, 0.55),
        'jet': ((0.01, 0.01, 0.012), 0.0, 0.15, 1.0), 'amber': ((0.74, 0.30, 0.03), 0.0, 0.2, 0.8),
        # The runway study of 1 December 2026: deep blue glass, a ball set all over with small
        # crystals (pave), each facet catching the light, and blue-grey glass.
        'sapphire': ((0.012, 0.045, 0.42), 0.0, 0.06, 1.0),
        'pave': ((0.92, 0.93, 0.96), 0.35, 0.14, 1.0), 'slate': ((0.18, 0.26, 0.36), 0.2, 0.08, 1.0),
        # The second generation (1 December 2026): the steel-grey pearls of the blue runway
        # photograph, and the red and the green of the two gem charts.
        'steel': ((0.30, 0.36, 0.44), 0.1, 0.18, 1.0),
        'ruby': ((0.46, 0.012, 0.055), 0.0, 0.06, 1.0), 'emerald': ((0.015, 0.34, 0.20), 0.0, 0.06, 1.0),
        # The studies of 2 December 2026: the lilac and the pink of the resin bangles stacked over
        # a clear glove, and copper gone green, as the maker's own figure of eight has gone.
        'lilac': ((0.62, 0.55, 0.80), 0.0, 0.32, 0.86), 'copper': ((0.58, 0.24, 0.10), 1.0, 0.34, 1.0),
        'verdigris': ((0.22, 0.42, 0.36), 0.35, 0.52, 1.0),
        # The spring 2018 detail sheets (2 December 2026): clear glass, which is not crystal.
        # Crystal here is cut and a little milky, as a crystal bead is; these are big smooth
        # drops of water-clear glass, so they let more light through and hold less of their own.
        # Drawn pale on purpose. A solid view cannot see through anything, so a clear look can
        # only be told by how light it is: at crystal's own colour the big drops came out the
        # grey of lead, which is the one thing clear glass does not look like.
        'glass': ((0.97, 0.99, 1.0), 0.0, 0.05, 0.38),
        'glass-blush': ((1.0, 0.90, 0.94), 0.0, 0.06, 0.42)}


# The generations, each its own table and its own prefix on a name, so a pair made later is a
# pair of its own and no pair already drawn moves: the first (`earring.tsv`), the second
# (`earring-v2.tsv`, the sketch sheet's beaded chandelier clusters and elongated drop chains)
# and the third (`earring-v3.tsv`, the pairs the kit's own font is the shape of).
# and the fourth (`earring-v4.tsv`, the chandeliers read off the spring 2018 detail sheets).
GENERATIONS = (('earring', ''), ('earring-v2', 'v2-'), ('earring-v3', 'v3-'),
               ('earring-v4', 'v4-'), ('earring-v5', 'v5-'))

# What a pair says is read letter for letter, never as a number: `char=0` is the nought of the
# font, and read as a number it would come out 0.0 and the hoop would be cut from a full stop.
# No pair of the first two generations names a digit (their letters are h, i, o and P), so
# nothing already built moves. jewel.py says the same of its own, and why, at more length.
SAID = ('char', 'links')


def here(which):
    """Whether a generation's table is there to be read."""
    return (table.DATA / ('%s.tsv' % which)).exists()


def designs(which='earring'):
    """One table's earrings: name, kind, and its measures and looks."""
    out = []
    for name, kind, made in table.of(table.rows(which), 'earring'):
        values = dict(one.split('=') for one in made.split())
        out.append((name, kind, {k: (v if k in SAID else (float(v) if v[:1].isdigit() or v[:1] == '.' else v))
                                 for k, v in values.items()}))
    return out


def generations():
    """Every generation's earrings, its prefix on each name, so the name is the part's own."""
    out = []
    for which, prefix in GENERATIONS:
        if here(which):
            out.extend((prefix + name, kind, m) for name, kind, m in designs(which))
    return out


def worn():
    """Who wears which, over every generation: a character's key to the earring it wears."""
    out = {}
    for which, prefix in GENERATIONS:
        if here(which):
            out.update({key: prefix + name for key, name in table.of(table.rows(which), 'worn')})
    return out


class Pair:
    """One earring being made, in its own plane: `a` across, `d` down from the pierce, `o` out
    from the head; each point a look."""

    def __init__(self):
        self.verts, self.faces, self.look, self.smooth = [], [], [], []

    def place(self, side, a, d, o):
        across = Vector((side * math.sin(TURN), math.cos(TURN), 0.0))
        out = Vector((side * math.cos(TURN), -math.sin(TURN), 0.0))
        pierce = Vector((side * PIERCE.x, PIERCE.y, PIERCE.z))
        return pierce + across * a + Vector((0.0, 0.0, -d)) + out * o

    def add(self, verts, faces, look, smooth=True):
        base = len(self.verts)
        self.verts.extend(verts)
        self.faces.extend(tuple(base + v for v in f) for f in faces)
        self.look.extend([look] * len(faces))
        self.smooth.extend([smooth] * len(faces))
    def framed(self, side, a0, d0, o0=0.0):
        """A stone's frame (gem.py: x across, y down, z out) on one ear, its middle at (a0, d0, o0)."""
        return lambda x, y, z: self.place(side, a0 + x, d0 + y, o0 + z)

    def tube(self, path, radius, look, closed=False):
        """A wire along a path of (a, d, o) points, on both ears."""
        for side in (1, -1):
            points = [self.place(side, *p) for p in path]
            n, verts, faces, last = len(points), [], [], None
            for i in range(n):
                ahead, behind = points[(i + 1) % n if closed else min(i + 1, n - 1)], points[(i - 1) % n if closed else max(i - 1, 0)]
                t = (ahead - behind).normalized()
                u = t.orthogonal() if last is None else last - t * last.dot(t)
                u = (u if u.length > 1e-9 else t.orthogonal()).normalized()
                v, last = t.cross(u), u
                verts.extend(points[i] + (u * math.cos(c) + v * math.sin(c)) * radius for c in (2 * math.pi * k / SIDES for k in range(SIDES)))
            for i in range(n if closed else n - 1):
                j = (i + 1) % n
                faces.extend((i * SIDES + k, i * SIDES + (k + 1) % SIDES, j * SIDES + (k + 1) % SIDES, j * SIDES + k) for k in range(SIDES))
            if not closed:
                verts.extend([points[0], points[-1]])
                first, end = len(verts) - 2, len(verts) - 1
                faces.extend((first, (k + 1) % SIDES, k) for k in range(SIDES))
                faces.extend((end, (n - 1) * SIDES + k, (n - 1) * SIDES + (k + 1) % SIDES) for k in range(SIDES))
            self.add(verts, faces, look)

    def lathe(self, top, profile, look, sides=16):
        """A solid turned round the line down from `top` (a, d, o): `profile` its (down, radius)
        pairs, from its top to its foot."""
        for side in (1, -1):
            verts, faces = [], []
            for d, r in profile:
                for k in range(sides):
                    c = 2 * math.pi * k / sides
                    verts.append(self.place(side, top[0] + r * math.cos(c), top[1] + d, top[2] + r * math.sin(c)))
            rows = len(profile)
            for i in range(rows - 1):
                faces.extend((i * sides + k, (i + 1) * sides + k, (i + 1) * sides + (k + 1) % sides, i * sides + (k + 1) % sides) for k in range(sides))
            verts.extend([self.place(side, top[0], top[1] + profile[0][0], top[2]), self.place(side, top[0], top[1] + profile[-1][0], top[2])])
            first, end = len(verts) - 2, len(verts) - 1
            faces.extend((first, (k + 1) % sides, k) for k in range(sides))
            faces.extend((end, (rows - 1) * sides + k, (rows - 1) * sides + (k + 1) % sides) for k in range(sides))
            self.add(verts, faces, look)

    def ball(self, centre, radius, look, rows=10, sides=16):
        """A bead or a pearl, its middle at `centre` (a, d, o)."""
        profile = [(-radius * math.cos(math.pi * i / rows), radius * math.sin(math.pi * i / rows)) for i in range(1, rows)]
        self.lathe(centre, profile, look, sides)


def ring(r, d0=0.0, steps=48):
    """A hoop's path: a circle hanging from the pierce, `r` round, its top `d0` down."""
    return [(r * math.sin(2 * math.pi * k / steps), d0 + r - r * math.cos(2 * math.pi * k / steps), 0.0) for k in range(steps)]


def tear(length, width, d0=0.0, steps=48):
    """A teardrop's outline, its point at the top `d0` down, its round foot `length` below."""
    return [(width * math.sin(t) * math.sin(t / 2), d0 + length * (1 - math.cos(t)) / 2, 0.0) for t in (2 * math.pi * k / steps for k in range(steps))]


def letter(pair, char, height, look, d0):
    """A charm: a letter of the Phi-Pill font, cut out and given depth, hanging `d0` down."""
    curve = bpy.data.curves.new('charm', 'FONT')
    curve.font = bpy.data.fonts.load(str(FONT), check_existing=True)
    curve.body, curve.size, curve.extrude, curve.align_x = char, height, 0.0012, 'CENTER'
    holder = bpy.data.objects.new('charm', curve)
    bpy.context.scene.collection.objects.link(holder)
    bpy.context.view_layer.update()
    shown = holder.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = shown.to_mesh()
    top = max(v.co.y for v in mesh.vertices)
    points = [(v.co.x, d0 + top - v.co.y, v.co.z) for v in mesh.vertices]
    faces = [tuple(p.vertices) for p in mesh.polygons]
    shown.to_mesh_clear()
    bpy.data.objects.remove(holder)
    bpy.data.curves.remove(curve)
    for side in (1, -1):
        pair.add([pair.place(side, a, d, o) for a, d, o in points], faces, look)


def made(kind, m):
    """One earring of a kind, by its measures."""
    pair, metal = Pair(), m.get('metal', 'gold')
    wire = m.get('wire', 0.0009)
    hook = lambda length: pair.tube([(0.0, -0.001, 0.0), (0.0, length, 0.0)], 0.0005, metal)
    match kind:
        case 'hoop':
            pair.tube(ring(m['r']), wire, metal, closed=True)
        case 'tear':
            pair.tube(ring(0.0022), 0.0005, metal, closed=True)
            pair.tube(tear(m['length'], m['width'], 0.0042), wire, metal, closed=True)
        case 'drop':
            hook(0.005)
            n = 14
            profile = [(0.005 + m['length'] * (1 - math.cos(t)) / 2, max(1e-4, m['width'] * math.sin(t) * math.sin(t / 2))) for t in (math.pi * i / n for i in range(1, n))]
            pair.lathe((0.0, 0.0, 0.0), profile, m['look'])
        case 'pearl':
            hook(m['wire_long'])
            for k in range(int(m.get('count', 1))):
                pair.ball((0.0, m['wire_long'] + m['r'] * (1 + 2.1 * k), 0.0), m['r'], m['look'])
        case 'beads':
            r, n = m['r'], int(m['count'])
            hook(0.004 + n * 2.3 * r)
            for k in range(n):
                look = m['look'] if k % 2 == 0 or 'spacer' not in m else m['spacer']
                pair.ball((0.0, 0.004 + r + 2.3 * r * k, 0.0), r * (1.0 if k % 2 == 0 else 0.7), look)
        case 'stud':
            pair.ball((0.0, 0.0, m['r'] * 0.6), m['r'], m['look'], rows=int(m.get('facets', 10)), sides=int(m.get('facets', 10)) + 6)
        case 'chandelier':
            r = m['r']
            pair.tube(ring(r), wire, metal, closed=True)
            n, beads = int(m['strands']), int(m['count'])
            for s in range(n):
                t = math.pi * (0.5 + s) / n - math.pi / 2
                start = (r * math.sin(t), r + r * math.cos(t), 0.0)
                pair.tube([start, (start[0], start[1] + beads * 0.0042, 0.0)], 0.0003, metal)
                for k in range(beads):
                    pair.ball((start[0], start[1] + 0.002 + 0.0042 * k, 0.0), 0.0016 if k < beads - 1 else 0.0022, m['look'], rows=6, sides=10)
        case 'ringpearl':
            pair.tube(tear(m['length'], m['width'], 0.0), wire, metal, closed=True)
            pair.ball((0.0, m['length'] * 0.66, 0.0), m['r'], m['look'])
        case 'letter':
            pair.tube(ring(0.0022), 0.0005, metal, closed=True)
            letter(pair, m['char'], m['height'], metal, 0.0040)
        case 'cluster':
            cluster(pair, m, metal)
        case 'clusters':
            clusters(pair, m, metal)
        case 'dropchain':
            dropchain(pair, m, metal)
        case 'fringehoop':
            fringehoop(pair, m, metal)
        case 'cascade':
            cascade(pair, m, metal)
        case 'bigcluster':
            bigcluster(pair, m, metal)
        case 'cleardrop':
            cleardrop(pair, m, metal)
        case 'tassel':
            tassel(pair, m, metal)
        case 'glyphhoop':
            glyphhoop(pair, m, metal)
        case 'glyphdrop':
            glyphdrop(pair, m, metal)
        case 'glyphchain':
            glyphchain(pair, m, metal)
        case 'bigpear':
            # A large cut pear, its point up, hung from a small round stone on the lobe.
            top, w, h = m['top'], m['width'], m['length']
            pair.tube([(0.0, top / 2, 0.0), (0.0, top / 2 + 0.003, 0.0)], 0.0005, metal)
            for side in (1, -1):
                gem.faceted(pair.framed(side, 0.0, 0.0, 0.0012), 'round', top, top, top * 0.6, m['look'], pair.add)
                gem.bezel(pair.framed(side, 0.0, 0.0, 0.0006), 'round', top, top, 0.0004, metal, pair.add)
                gem.faceted(pair.framed(side, 0.0, top / 2 + 0.003 + h / 2, 0.0), 'pear', w, h, w * 0.26, m['look'], pair.add, both=True)
                gem.bezel(pair.framed(side, 0.0, top / 2 + 0.003 + h / 2, 0.0), 'pear', w, h, 0.0004, metal, pair.add, n=32)
    return pair
def cluster(pair, m, metal):
    """A cluster drop (the runway study of 1 December 2026, its first look): a cut rectangular
    stone on the lobe, and under it, on a short link, a large pear (point up) ringed with small
    stones round its outline, pears and ovals, the lowest pointing down; each in a metal rim."""
    top_w, top_h = m['top'], m['top'] * 1.25
    w, h = m['width'], m['length']
    centre = top_h / 2 + 0.003 + h / 2 + m['ring']
    pair.tube([(0.0, top_h / 2, 0.0), (0.0, top_h / 2 + 0.003 + m['ring'] * 0.4, 0.0)], 0.0005, metal)
    for side in (1, -1):
        put = lambda a, d, o=0.0: pair.framed(side, a, d, o)
        gem.cabochon(put(0.0, 0.0, 0.0004), 'emerald', top_w, top_h, top_w * 0.32, m['look'], pair.add)
        gem.bezel(put(0.0, 0.0), 'emerald', top_w, top_h, 0.00045, metal, pair.add, n=32)
        gem.cabochon(put(0.0, centre, 0.0004), 'pear', w, h, w * 0.3, m['look'], pair.add)
        gem.bezel(put(0.0, centre), 'pear', w, h, 0.00045, metal, pair.add, n=32)
        # The ring of small stones, evenly round the big pear's outline, just outside it.
        count = int(m['count'])
        rim = gem.outline('pear', w + 2 * m['ring'], h + 2 * m['ring'], 240)
        for k in range(count):
            x, y = rim[int(240 * (k + 0.5) / count) % 240]
            low = y > h * 0.25
            shape = 'pear-down' if low else ('oval' if k % 2 else 'pear')
            s = m['small'] * (1.15 if low else 1.0)
            gem.cabochon(put(x, centre + y, 0.0003), shape, s * 0.78, s, s * 0.3, m['look'], pair.add)
            gem.bezel(put(x, centre + y), shape, s * 0.78, s, 0.00035, metal, pair.add, n=16)


def clusters(pair, m, metal):
    """The sketch sheet's beaded chandelier (its first look, left of the sheet): rows of small
    beaded clusters hung from the lobe in a kite, one cluster at the top, widening to `wide`
    across the middle and back to one at the point. A cluster is a bead ringed with smaller
    beads, which is what reads as beadwork at the size an earring is seen."""
    wide = int(m.get('wide', 3))
    widths = list(range(1, wide + 1)) + list(range(wide - 1, 0, -1))
    r = m['cluster']
    small = r * m.get('petal', 0.52)
    petals = int(m.get('petals', 7))
    step_d = m.get('row_gap', 2.1 * (r + small))
    step_a = m.get('gap', 2.1 * (r + small))
    first = m.get('top', 0.005) + r + small
    pair.tube(ring(0.0022), 0.0005, metal, closed=True)
    pair.tube([(0.0, 0.0040, 0.0), (0.0, first, 0.0)], 0.0004, metal)
    for row, count in enumerate(widths):
        d = first + row * step_d
        for i in range(count):
            a = (i - (count - 1) / 2) * step_a
            pair.ball((a, d, small * 0.3), r, m['look'], rows=8, sides=14)
            for k in range(petals):
                t = 2 * math.pi * k / petals
                out = r + small * 0.75
                pair.ball((a + out * math.cos(t), d + out * math.sin(t), 0.0), small, m['look'], rows=6, sides=10)


def dropchain(pair, m, metal):
    """The sketch sheet's elongated drop chain earring (its second look): a stone on the lobe,
    a short bar under it, and from the bar a fall of bead chains, the middle one longest, each
    fanning a little outward and ending in a larger bead."""
    fall = int(m.get('fall', 5))
    r = m.get('bead_r', 0.0013)
    long, spread = m['long'], m['spread']
    taper, fan = m.get('taper', 0.35), m.get('fan', 1.15)
    top = m.get('top', 0.0035)
    pair.ball((0.0, 0.0, top * 0.5), top, m['look'], rows=8, sides=14)
    bar = top + 0.0025
    pair.tube([(-spread / 2, bar, 0.0), (spread / 2, bar, 0.0)], 0.0004, metal)
    for i in range(fall):
        a = (i - (fall - 1) / 2) * (spread / max(1, fall - 1))
        away = abs(2 * i / (fall - 1) - 1) if fall > 1 else 0.0
        length = long * (1 - taper * away)
        end = a * fan
        pair.tube([(a, bar, 0.0), (end, bar + length, 0.0)], 0.0003, metal)
        beads = max(1, int(length / (2.6 * r)))
        for k in range(beads):
            s = (k + 0.5) / beads
            pair.ball((a + (end - a) * s, bar + length * s, 0.0),
                      r * (1.0 if k < beads - 1 else 1.7), m['look'], rows=6, sides=10)


def fringehoop(pair, m, metal):
    """The hoop chandelier of the runway photograph (2 December 2026): a hoop set all round with
    small stones, a second hoop inside it, and from the lower rim a fringe of bead strands, the
    middle one longest, each ending in a cut pear. The whole of it hangs from a small cluster at
    the lobe, which is what carries the weight in the photograph.

    `r` the hoop, `inner` the hoop within it, `stones` how many round the rim and `stone` each;
    `fall` how many strands, `long` the longest, `spread` how far round the rim they hang from,
    `bead_r` their beads and `drop` the pear at each end."""
    r, wire = m['r'], m.get('wire', 0.0009)
    inner = m.get('inner', r * 0.62)
    stone = m.get('stone', 0.0016)
    look = m['look']
    # The cluster on the lobe, and the link down to the hoop's top.
    pair.ball((0.0, 0.0, stone * 0.6), stone * 1.5, look, rows=8, sides=12)
    pair.tube([(0.0, stone * 1.2, 0.0), (0.0, stone * 1.2 + 0.0035, 0.0)], wire * 0.6, metal)
    top = stone * 1.2 + 0.0035
    pair.tube(ring(r, top), wire, metal, closed=True)
    pair.tube(ring(inner, top + r - inner), wire * 0.8, metal, closed=True)
    for k in range(int(m.get('stones', 22))):
        t = 2 * math.pi * (k + 0.5) / int(m.get('stones', 22))
        pair.ball((r * math.sin(t), top + r - r * math.cos(t), 0.0), stone, look, rows=6, sides=10)
    # The fringe. It hangs from the rim itself, so where a strand starts is where it ends up
    # across the ear: the spread is read round the hoop, not across a bar.
    fall = int(m.get('fall', 7))
    bead_r, long = m.get('bead_r', 0.0012), m['long']
    drop = m.get('drop', 0.0045)
    spread = math.pi * m.get('spread', 0.62)
    for i in range(fall):
        a = (i / (fall - 1) - 0.5) * spread if fall > 1 else 0.0
        start = (r * math.sin(a), top + r - r * math.cos(a + math.pi), 0.0)
        away = abs(2 * i / (fall - 1) - 1) if fall > 1 else 0.0
        length = long * (1 - m.get('taper', 0.45) * away)
        end = (start[0] * 1.08, start[1] + length, 0.0)
        pair.tube([start, end], wire * 0.4, metal)
        beads = max(1, int(length / (2.4 * bead_r)))
        for j in range(beads):
            s = (j + 0.5) / beads
            pair.ball((start[0] + (end[0] - start[0]) * s, start[1] + length * s, 0.0),
                      bead_r, look, rows=6, sides=10)
        for side in (1, -1):
            put = pair.framed(side, end[0], end[1] + drop / 2, 0.0)
            gem.faceted(put, 'pear', drop * 0.66, drop, drop * 0.3, look, pair.add, both=True)
            gem.bezel(put, 'pear', drop * 0.66, drop, 0.0004, metal, pair.add, n=16)


def turned(pair, side, a0, d0, o0, angle):
    """A stone's frame (gem.py: x across, y down, z out) turned `angle` in the pair's own plane,
    its middle at (a0, d0, o0). A marquise set round the rim of a frame, or a pear in a cluster,
    has a direction: laid by an upright frame they all point down, and a ring of stones all
    pointing down is a ring of stones nobody set. The turn is what makes it a setting."""
    c, s = math.cos(angle), math.sin(angle)
    return lambda x, y, z: pair.place(side, a0 + x * c - y * s, d0 + x * s + y * c, o0 + z)


def outward(a, d):
    """The angle that turns a stone's own down axis onto the way out from (0, 0) to (a, d), so
    a pear set in a cluster points away from the middle, as every one in the sheets does."""
    return math.atan2(-a, d) if (a or d) else 0.0


def motif(pair, m, metal, size, d, seed=0, shape='cushion'):
    """The small stone-set motif on the lobe that every chandelier in these sheets hangs from.
    It is not an ornament: a 50 mm cascade of crystal has to be carried by something, and what
    carries it in the photographs is a pavé cushion the size of a fingernail, rimmed in metal."""
    for side in (1, -1):
        put = pair.framed(side, 0.0, d, 0.0)
        gem.pave_dome(put, shape, size, size * 1.05, size * 0.30, m.get('top_look', 'pave'),
                      pair.add, seed=seed)
        gem.bezel(put, shape, size, size * 1.05, size * 0.055, metal, pair.add, n=28)


def strand(pair, metal, start, end, bead_r, look, grade=1.0, wire=0.00028, gap=2.55):
    """One falling strand of beads on its wire, from `start` to `end` (both (a, d, o)), each
    bead up to `grade` times the one at the top by the time it reaches the foot: a strand of
    one size reads as a cord, and a graduated one reads as it falls.

    `gap` is how far apart the beads sit, in bead widths, and it is why the first cascade read
    as a grey curtain. Measured, its stones were lit exactly as bright as the rest of the kit's
    (mean 108 against pearl's 138); what was wrong was that a thousand beads of a millimetre
    each shade their own edges, and massed close they average to the grey of a stone wall. The
    sheets' cascade is airy - bigger beads, fewer strands, daylight between them."""
    pair.tube([start, end], wire, metal)
    run = math.dist(start, end)
    mean = bead_r * (1 + grade) / 2
    count = max(1, int(run / (gap * mean)))
    for k in range(count):
        s = (k + 0.5) / count
        r = bead_r * (1 + (grade - 1) * s)
        pair.ball(tuple(start[i] + (end[i] - start[i]) * s for i in range(3)), r, look,
                  rows=6, sides=10)
    return count


def tip(pair, m, metal, at, drop, look, shape='pear'):
    """The cut stone at the end of a strand, in its rim, hung point up from the strand's last
    bead. Every strand of every cascade in these sheets ends in one; a strand that stops at a
    bead reads as unfinished."""
    for side in (1, -1):
        put = pair.framed(side, at[0], at[1] + drop / 2, at[2])
        gem.faceted(put, shape, drop * m.get('drop_wide', 0.62), drop, drop * 0.30, look,
                    pair.add, both=True)
        gem.bezel(put, shape, drop * m.get('drop_wide', 0.62), drop, 0.00042, metal,
                  pair.add, n=20)


def cascade(pair, m, metal):
    """The great crystal chandelier of the spring 2018 details (sheet 00072, and smaller on
    00005 and 00057): a pavé motif on the lobe, under it an open frame set all round with
    stones in rims - a round and a marquise about - three graduated stones down its middle, and
    from the frame's lower rim a long cascade of graduated bead strands, the middle ones
    longest, fanning outward, every one ending in a cut pear.

    `top` the motif, `r` the frame and `inner` the ring within it, `rim` how many stones round
    it and `stone` each, `core` how many down its middle; `fall` how many strands, `long` the
    longest, `spread` how far round the lower rim they hang from, `taper` how much the outer
    ones shorten, `fan` how far they swing out, `bead_r` their beads, `grade` how much those
    grow as they fall, and `drop` the pear at each end."""
    look, wire = m['look'], m.get('wire', 0.0008)
    top, r = m.get('top', 0.0055), m['r']
    motif(pair, m, metal, top, 0.0, seed=3, shape=m.get('top_shape', 'cushion'))
    hang = top * 0.56 + m.get('gap', 0.0022)
    pair.tube([(0.0, top * 0.52, 0.0), (0.0, hang + wire, 0.0)], wire * 0.7, metal)
    middle = hang + r
    inner = m.get('inner', r * 0.56)
    pair.tube(ring(r, hang), wire, metal, closed=True)
    pair.tube(ring(inner, hang + r - inner), wire * 0.72, metal, closed=True)
    # The frame, set all round: a round stone and a marquise about, each in its rim, each
    # turned to the rim it sits on.
    count, stone = int(m.get('rim', 20)), m.get('stone', 0.0022)
    for k in range(count):
        t = 2 * math.pi * k / count
        a, d = r * math.sin(t), middle - r * math.cos(t)
        shape = 'round' if k % 2 == 0 else 'marquise'
        w = stone if k % 2 == 0 else stone * 0.66
        h = stone if k % 2 == 0 else stone * 1.55
        for side in (1, -1):
            put = turned(pair, side, a, d, stone * 0.22, outward(a, d - middle))
            gem.faceted(put, shape, w, h, w * 0.5, look, pair.add)
            gem.bezel(turned(pair, side, a, d, stone * 0.05, outward(a, d - middle)),
                      shape, w, h, 0.0004, metal, pair.add, n=18)
    # Down the middle of the frame, three graduated stones, the largest lowest.
    core = int(m.get('core', 3))
    for k in range(core):
        s = (k + 0.5) / core
        d = middle + (s - 0.5) * 2 * inner * 0.82
        size = stone * (0.9 + 0.7 * s)
        for side in (1, -1):
            put = pair.framed(side, 0.0, d, stone * 0.28)
            gem.faceted(put, 'round', size, size, size * 0.5, look, pair.add)
            gem.bezel(pair.framed(side, 0.0, d, stone * 0.1), 'round', size, size, 0.00042,
                      metal, pair.add, n=18)
    # The cascade. A strand starts where it hangs from the rim, so where it starts is where it
    # ends up across the ear: the spread is read round the frame, not across a bar.
    fall, long = int(m.get('fall', 9)), m['long']
    bead_r, drop = m.get('bead_r', 0.0013), m.get('drop', 0.0050)
    spread = math.pi * m.get('spread', 0.74)
    for i in range(fall):
        t = (i / (fall - 1) - 0.5) * spread if fall > 1 else 0.0
        start = (r * math.sin(t), middle + r * math.cos(t), 0.0)
        away = abs(2 * i / (fall - 1) - 1) if fall > 1 else 0.0
        length = long * (1 - m.get('taper', 0.42) * away)
        end = (start[0] * m.get('fan', 1.16), start[1] + length, 0.0)
        strand(pair, metal, start, end, bead_r, look, grade=m.get('grade', 1.7),
               gap=m.get('bead_gap', 2.55))
        tip(pair, m, metal, end, drop, look)


def bigcluster(pair, m, metal):
    """The pear cluster of the spring 2018 details (sheet 00005, and with its hoop on 00057): a
    pavé motif on the lobe, under it a large cut pear point up in its rim, and set all round
    that pear's own outline a close ring of smaller stones - pears at the sides pointing out,
    ovals between them, the lowest ones pointing down - each in its rim. Where the sheet shows
    one, a stone-set hoop hangs under the cluster.

    `top` the motif, `width` and `length` the great pear, `small` the ring's stones, `count`
    how many, `ring` how far outside the pear they sit; `hoop` the ring under it, `hoop_stones`
    how many round that and `hoop_stone` each."""
    look = m['look']
    top, w, h = m.get('top', 0.0055), m['width'], m['length']
    small, gap = m.get('small', 0.0030), m.get('gap', 0.0026)
    motif(pair, m, metal, top, 0.0, seed=5, shape=m.get('top_shape', 'cushion'))
    pair.tube([(0.0, top * 0.52, 0.0), (0.0, top * 0.52 + gap, 0.0)], 0.0005, metal)
    middle = top * 0.52 + gap + h / 2
    out = m.get('ring', 0.0022)
    rim = gem.outline('pear', w + 2 * out, h + 2 * out, 240)
    count = int(m.get('count', 14))
    for side in (1, -1):
        put = pair.framed(side, 0.0, middle, 0.0009)
        gem.faceted(put, 'pear', w, h, w * 0.42, look, pair.add, both=True)
        gem.bezel(pair.framed(side, 0.0, middle, 0.0), 'pear', w, h, 0.00055, metal,
                  pair.add, n=40)
        for k in range(count):
            x, y = rim[int(240 * (k + 0.5) / count) % 240]
            low = y > h * 0.18
            shape = 'pear-down' if low else ('oval' if k % 2 else 'pear')
            size = small * (1.22 if low else 1.0)
            sw, sh = size * 0.78, size
            angle = outward(x, y)
            gem.cabochon(turned(pair, side, x, middle + y, 0.0004, angle), shape, sw, sh,
                         sw * 0.34, look, pair.add)
            gem.bezel(turned(pair, side, x, middle + y, 0.0, angle), shape, sw, sh, 0.00038,
                      metal, pair.add, n=16)
    if m.get('hoop'):
        hr = m['hoop']
        over = middle + h / 2 + out + m.get('hoop_gap', 0.0012)
        pair.tube(ring(hr, over), m.get('hoop_wire', 0.0007), metal, closed=True)
        many = int(m.get('hoop_stones', 16))
        for k in range(many):
            t = 2 * math.pi * (k + 0.5) / many
            pair.ball((hr * math.sin(t), over + hr - hr * math.cos(t), 0.0),
                      m.get('hoop_stone', 0.0013), m.get('hoop_look', look), rows=6, sides=10)


def cleardrop(pair, m, metal):
    """The clear glass drop of the spring 2018 details (sheets 00022, 00101 and 00165): a pearl
    button on the lobe inside a metal rim, a small stone-set cap under it, and hung from the cap
    a large smooth drop of clear glass, shaped as a drop of water is - a narrow neck, a full
    foot. Nothing is cut and nothing is faceted; what reads as the jewel is the button, the cap
    and the way the light goes through the glass.

    `top` the button across, `button` how deep it stands, `cap` the stone-set cap, `width` and
    `length` the drop. The kit's first-generation `drop` is this shape on a plain hook - what
    makes this pair is what the shape hangs from."""
    look = m['look']
    size = m.get('top', 0.0105)
    deep = m.get('button', size * 0.30)
    cap = m.get('cap', 0.0040)
    # The button faces out of the ear, as a disc set on the lobe does. A lathe turns about the
    # way down, so a button made that way is a ball squashed from above and from the front you
    # see its edge, which is what the first sheet of these showed - a small ball inside a ring.
    # A domed stone is already a disc facing the viewer, so the button is one.
    for side in (1, -1):
        put = pair.framed(side, 0.0, 0.0, 0.0)
        gem.cabochon(put, 'round', size, size, deep, m.get('top_look', 'pearl'), pair.add)
        gem.bezel(put, 'round', size, size, size * 0.045, metal, pair.add, n=32)
        gem.pave_dome(pair.framed(side, 0.0, deep + cap / 2, 0.0), 'round', cap, cap * 0.92,
                      cap * 0.34, m.get('cap_look', 'pave'), pair.add, seed=9)
        gem.bezel(pair.framed(side, 0.0, deep + cap / 2, 0.0), 'round', cap, cap * 0.92,
                  0.00038, metal, pair.add, n=20)
    neck = deep + cap * 0.92
    w, long, n = m['width'], m['length'], 22
    drop = [(neck + long * (1 - math.cos(t)) / 2, max(1e-4, w * math.sin(t) * math.sin(t / 2)))
            for t in (math.pi * i / n for i in range(1, n))]
    pair.lathe((0.0, 0.0, 0.0), drop, look, 26)


def tassel(pair, m, metal):
    """The bead tassel of the spring 2018 details (sheet 00165): a stone on the lobe, a small
    stone-set cap under it, and from the cap a brush of short bead strands. The strands hang
    round a circle and not along a row, because a tassel is round: a row of them reads as a comb
    seen face on and as nothing at all seen from the side, which is half the pictures.

    `top` the motif, `cap` the cap the strands gather in, `fall` how many strands, `long` the
    longest, `vary` how much they differ, `fan` how far they swing out, `bead_r` their beads."""
    look = m['look']
    top, cap = m.get('top', 0.0050), m.get('cap', 0.0042)
    motif(pair, m, metal, top, 0.0, seed=7, shape=m.get('top_shape', 'round'))
    hang = top * 0.52 + m.get('gap', 0.0016)
    pair.tube([(0.0, top * 0.48, 0.0), (0.0, hang + cap * 0.3, 0.0)], 0.0004, metal)
    for side in (1, -1):
        put = pair.framed(side, 0.0, hang + cap / 2, 0.0)
        gem.pave_dome(put, 'round', cap, cap * 0.86, cap * 0.40, m.get('cap_look', 'pave'),
                      pair.add, seed=13)
        gem.bezel(put, 'round', cap, cap * 0.86, 0.0004, metal, pair.add, n=20)
    foot = hang + cap * 0.86
    fall, long = int(m.get('fall', 16)), m['long']
    bead_r, vary = m.get('bead_r', 0.0011), m.get('vary', 0.18)
    # How far round the cap the strands start and how far they swing out by the foot. A tassel
    # gathered too tight is one thick rope and not a tassel at all: the first one came out
    # 7 mm across with eighteen strands inside it, which read as a single bead chain.
    fan, hold = m.get('fan', 2.2), cap * m.get('round', 0.72)
    for i in range(fall):
        t = 2 * math.pi * i / fall
        a0, o0 = hold * math.sin(t), hold * math.cos(t)
        length = long * (1 - vary * (0.5 + 0.5 * math.cos(3 * t)))
        start = (a0, foot, o0)
        end = (a0 * fan, foot + length, o0 * fan)
        strand(pair, metal, start, end, bead_r, look, grade=m.get('grade', 1.15),
               gap=m.get('bead_gap', 2.55))
        if m.get('drop'):
            tip(pair, m, metal, end, m['drop'], look, m.get('drop_shape', 'briolette'))


def glyphlaid(pts, char_tall, top, roll):
    """A character's own points - `x` across, `y` up, `z` out of its face - as the pair's (`a`
    across, `d` down, `o` out), standing with its top `top` down from the pierce and rolled
    `roll` about the fall. A roll of nothing leaves the character facing out of the ear, a
    quarter turn leaves it edge on; the turn is a turn and not a reflection, so no character
    comes out back to front."""
    c, s = math.cos(roll), math.sin(roll)
    return [(p[0] * c - (p[2] if len(p) > 2 else 0.0) * s,
             top + char_tall / 2 - p[1],
             p[0] * s + (p[2] if len(p) > 2 else 0.0) * c) for p in pts]


def glyphhoop(pair, m, metal):
    """A hoop that is a character of the kit's own font rather than a circle: its outline swept
    as wire, the top of the character itself through the lobe. The 0 of the Phi-Pill font is a
    pill - thick at the sides, fine at the top and foot - so the hoop comes out a tall oval,
    which is the shape of the hoop in the photograph and not the shape of a ring.

    `char` the character, `tall` how tall it hangs, `rail` the wire; `rails` sweeps the eye as
    well, so the letter reads as open work, and `stones` sets that many stones round its edge
    (`stone` each). `turn` rolls the whole of it, for a hoop seen a little edge on."""
    char, tall = str(m.get('char', '0')), m.get('tall', 0.034)
    rail, steps = m.get('rail', 0.0011), int(m.get('steps', 64))
    loops, wide, high = glyph.sized(char, tall, steps)
    if not loops:
        return
    roll = math.radians(m.get('turn', 0.0))
    for pts, hole in loops:
        if hole and not m.get('rails'):
            continue
        pair.tube(glyphlaid(pts, high, 0.0, roll), rail * (0.72 if hole else 1.0),
                  m['look'], closed=True)
    count = int(m.get('stones', 0))
    if count:
        stone, edge = m.get('stone', 0.0014), loops[0][0]
        for k in range(count):
            p = edge[int(len(edge) * (k + 0.5) / count) % len(edge)]
            a, d, o = glyphlaid([p], high, 0.0, roll)[0]
            pair.ball((a, d, o), stone, m.get('stone_look', 'crystal'), rows=6, sides=10)


def glyphdrop(pair, m, metal):
    """A character of the kit's own font drawn in wire and hung from the lobe on a small ring:
    the shapes the font has that no hoop can be - an S, an &, an 8 - as the whole of the drop.
    `char`, `tall` and `rail` as `glyphhoop` above, `top` the ring at the lobe, `drop` the gap
    under it."""
    char, tall = str(m.get('char', 'S')), m.get('tall', 0.030)
    rail, steps = m.get('rail', 0.0011), int(m.get('steps', 64))
    loops, wide, high = glyph.sized(char, tall, steps)
    if not loops:
        return
    top = m.get('top', 0.0024)
    pair.tube(ring(top), rail * 0.55, metal, closed=True)
    d0 = top * 2 - rail * 1.2 + m.get('drop', 0.0)
    roll = math.radians(m.get('turn', 0.0))
    for pts, hole in loops:
        if hole and not m.get('rails'):
            continue
        pair.tube(glyphlaid(pts, high, d0, roll), rail * (0.72 if hole else 1.0),
                  m['look'], closed=True)


def glyphchain(pair, m, metal):
    """A chain of characters falling from the lobe, each threaded through the one above it:
    `links` the characters, read letter for letter and repeated down the fall, `count` how many,
    `tall` how tall each stands and `bite` how far into the one above it each reaches. The
    topmost link hangs on the ring through the lobe.

    A link is wire swept along the character's outline (`rail`) or the character cut from sheet
    (`plate` its thickness), as the necklaces of the same generation. Every other link is rolled
    a quarter turn (`turn`), which is what lets one pass through the next."""
    chars = str(m.get('links', '0'))
    count, tall = int(m.get('count', 4)), m.get('tall', 0.012)
    bite, rail = m.get('bite', 0.26), m.get('rail', 0.0009)
    depth, steps = m.get('plate', 0.0), int(m.get('steps', 48))
    turn = math.radians(m.get('turn', 90.0))
    top = m.get('top', 0.0024)
    pair.tube(ring(top), rail * 0.6, metal, closed=True)
    d = top * 1.1
    for k in range(count):
        char = chars[k % len(chars)]
        # Each link a little smaller than the one above it where `taper` says so: a chain that
        # graduates, as the sets' earrings do (the necklace is big, the wrist is small, and the
        # earring goes from one to the other down its own fall). Nothing where it is unsaid, so
        # every pair already built stays exactly as it is.
        here = tall * (1 - m.get('taper', 0.0) * k / max(1, count - 1))
        loops, wide, high = glyph.sized(char, here, steps)
        if not loops:
            continue
        roll = (k % 2) * turn
        look = m['look'] if k % 2 == 0 or 'other' not in m else m['other']
        if depth > 0:
            points, faces, _, _ = glyph.solid(char, tall, depth)
            laid = glyphlaid(points, high, d, roll)
            for side in (1, -1):
                pair.add([pair.place(side, *p) for p in laid], faces, look, False)
        else:
            for pts, hole in loops:
                if hole and not m.get('rails'):
                    continue
                pair.tube(glyphlaid(pts, high, d, roll), rail * (0.8 if hole else 1.0),
                          look, closed=True)
        d += high * (1 - bite)


def looks():
    """The jewels' materials, made once, by look."""
    out = {}
    for name, (colour, metal, rough, solid) in LOOK.items():
        found = bpy.data.materials.get('jewel-%s' % name) or bpy.data.materials.new('jewel-%s' % name)
        found.diffuse_color, found.metallic, found.roughness = (*colour, solid), metal, rough
        if solid < 1.0:
            found.blend_method = 'BLEND'
        out[name] = found
    return out


def build(scene):
    """Every earring of the table, in the scene, each a part of the `jewel` folder (file
    `earring-<name>`), its points weighted to the lobe it hangs from: the parts make.py takes."""
    material = looks()
    parts = []
    for name, kind, m in generations():
        pair = made(kind, m)
        used = sorted(set(pair.look))
        mesh = bpy.data.meshes.new('earring_%s' % name.replace('-', '_'))
        mesh.from_pydata([tuple(v) for v in pair.verts], [], pair.faces)
        for look in used:
            mesh.materials.append(material[look])
        mesh.polygons.foreach_set('material_index', [used.index(look) for look in pair.look])
        # A letter and a cut stone are flat-faced; the rest are round.
        mesh.polygons.foreach_set('use_smooth', [s and kind != 'letter' and m.get('facets', 10) > 8 for s in pair.smooth])
        mesh.validate()
        # The right ear's half is the left's mirrored, its faces wound the other way: every
        # piece is closed, so each is turned to face out.
        held = bmesh.new()
        held.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(held, faces=held.faces)
        held.to_mesh(mesh)
        held.free()
        mesh.update()
        thing = bpy.data.objects.new(mesh.name, mesh)
        scene.collection.objects.link(thing)
        for side, bone in BONE.items():
            group = thing.vertex_groups.new(name=bone)
            group.add([v.index for v in mesh.vertices if v.co.x * side > 0], 1.0, 'REPLACE')
        thing['folder'], thing['earring'] = 'jewel', name
        parts.append({'folder': 'jewel', 'file': 'earring-%s' % name, 'key': thing.name, 'level': '0', 'object': thing.name})
    print('earrings: %d built' % len(parts))
    return parts
