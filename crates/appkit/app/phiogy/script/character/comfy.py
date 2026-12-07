"""The comfy couches (data/character/comfy.tsv), drawn on the house's own font: every part is a
letter or a figure of a Phi face. The client, 6 December 2026: "the shapes of the couches must
be influenced by our shapes in the fonts and emphasis ... sides like an r facing outwards ...
the arms go over it while the character [is] sitting ... 8 is basically the bottom base
cushions ... 6 is like sitting [on] the ground facing the sides outwards". So: a side is the
face's r stood at each end, its curl outward; the base cushions are the face's 8 lying down, a
seat in each of its loops (an odd seat is its o); a back cushion is its o standing; a floor
seat is its 6 lying on the ground, its bowl outward; the 6 seat is two of its 6 standing,
one at each side, face outward, the bowl carried across between them as the base; the frame is its pill and the feet
its dot. Every loop is filled with a cushion that swells in layers (the cards' layers). Each
colourway is drawn on the face it names: the light face, the bold face.

    python comfy.py outline     the signs read off the font files into comfy-outline.tsv
                                (plain python with fontTools, as phi_outline.py reads them)
    python -I comfy.py          the couches made, kept and pictured
    comfy.under_her(...)        for a scene: a kept piece stood under a sitter (tableau.py)

Kept as a scene file in the work folder's prop place (`comfy/comfy.blend`, a collection a
piece and colourway), pictured in the plain view as `comfy.jpg` among the sheets."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import table

OUTLINE = 'comfy-outline'  # the table the signs' outlines are kept in


def told():
    """The table: each row kind's cells, numbers where they are numbers."""
    rows = table.rows('comfy')
    number = lambda cells: [float(cell) for cell in cells]
    one = lambda word: number(table.one(rows, word))
    return {'frame': one('frame'), 'cushion': one('cushion'), 'back': one('back'), 'side': one('side'), 'floor': one('floor'), 'foot': one('foot'),
            'round': one('round')[0], 'effect': one('effect'), 'gilt': one('gilt'), 'cloth': one('cloth'), 'sign': table.one(rows, 'sign'), 'close': one('close')[0], 'piece': one('piece'), 'strip': one('strip')[0],
            'couch': [(name, int(seats), back == 'back', arms) for name, seats, back, arms in table.of(rows, 'couch')],
            'pouf': [name for name, in table.of(rows, 'pouf')], 'chair': [name for name, in table.of(rows, 'chair')], 'six': one('six'), 'day': one('day'), 'bed': [(name, int(seats)) for name, seats in table.of(rows, 'bed')], 'near': one('near'), 'loop': one('loop'), 'sit': one('sit'), 'size': one('size'), 'join': one('join'), 'phone': one('phone'),
            'view': [(name, float(turn), float(x), float(y), float(z)) for name, turn, x, y, z in table.of(rows, 'view')],
            'way': {name: cells for name, *cells in table.of(rows, 'way')}, 'picture': table.one(rows, 'picture')}


def outlined():
    """Every sign of the table read off every face a colourway names, written to the outline
    table: `run  face-sign  x,z x,z ...`, 1 tall, top at 0, middle at x 0 (phi_outline.outline)."""
    import phi_outline
    told_ = told()
    lines = ['# The signs of the comfy couches as outlines, written by script/character/comfy.py (`outline`)', '# from the font files phi.tsv names - never by hand. run: face-sign; a closed run of its x,z points.']
    for face in sorted({cells[0] for cells in told_['way'].values()}):
        for sign in told_['sign']:
            runs, _ = phi_outline.outline('font', face, sign)
            lines += ['run\t%s-%s\t%s' % (face, sign, ' '.join('%.4f,%.4f' % p for p in run)) for run in runs]
    text = '\n'.join(lines) + '\n'
    (table.DATA / ('%s.tsv' % OUTLINE)).write_text(text, encoding='utf-8')
    print('comfy: %d runs written to %s.tsv' % (len(lines) - 2, OUTLINE))


def letter(face, sign):
    """A sign of a face: its closed runs of (x, z) points, the largest first."""
    name = '%s-%s' % (face, sign)
    runs = [[tuple(float(part) for part in point.split(',')) for point in cells[0].split(' ')] for shape, *cells in table.of(table.rows(OUTLINE), 'run') if shape == name]
    reach = lambda run: (max(p[0] for p in run) - min(p[0] for p in run)) * (max(p[1] for p in run) - min(p[1] for p in run))
    return sorted(runs, key=reach, reverse=True)


def box(run):
    """A run's least and greatest x and z, and its middle."""
    xs, zs = [p[0] for p in run], [p[1] for p in run]
    return min(xs), max(xs), min(zs), max(zs), ((min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2)


def squared(wide, deep, share, steps=8):
    """A square drawn out: a rectangle about its own middle, its corners rounded by a share of
    its lesser half-side (the frame's own rounding): a closed run."""
    half, radius = (wide / 2, deep / 2), min(wide, deep) / 2 * share
    out = []
    for corner, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for k in range(steps + 1):
            angle = math.pi / 2 * (corner + k / steps)
            out.append((sx * (half[0] - radius) + radius * math.cos(angle), sy * (half[1] - radius) + radius * math.sin(angle)))
    return out


def rayed(run, middle, count):
    """A closed run met by rays from a middle, `count` of them round it: how far out each meets it."""
    out = []
    for k in range(count):
        angle = 2 * math.pi * k / count
        way = (math.cos(angle), math.sin(angle))
        far = 0.0
        for (ax, az), (bx, bz) in zip(run, run[1:] + run[:1]):
            ex, ez = bx - ax, bz - az
            cross = way[0] * ez - way[1] * ex
            if abs(cross) > 1e-12:
                along = ((ax - middle[0]) * ez - (az - middle[1]) * ex) / cross
                share = ((ax - middle[0]) * way[1] - (az - middle[1]) * way[0]) / cross
                if along > 0 and 0.0 <= share <= 1.0:
                    far = max(far, along)
        out.append((way[0] * far, way[1] * far))
    return out


def toned(name, colour, shine):
    """A look of one colour, with its shine (how like metal, how rough)."""
    import bpy
    look = bpy.data.materials.new(name)
    look.diffuse_color = (*colour, 1.0)
    look.metallic, look.roughness = shine
    return look


def cushion(name, loop, long, side, swell, effect, edge, middle, shine):
    """A cushion filling a loop of a sign (a closed run, in the sign's own measure, `long` to
    1), lying on the ground of its own space about the loop's middle: a wall round the loop as
    high as `side`, then layer on layer stepping in toward its middle, each a flat step and a
    rise, each turned a little and a shade further from the edge's colour to the middle's."""
    import bpy
    layers, twist, count, least = int(effect[0]), effect[1], int(effect[2]), effect[3]
    out = rayed(loop, box(loop)[4], count)

    def shaped(k, z):
        share, spin = 1.0 - (1.0 - least) * k / layers, math.radians(k * twist)
        return [((x * math.cos(spin) - y * math.sin(spin)) * share * long, (x * math.sin(spin) + y * math.cos(spin)) * share * long, z) for x, y in out]
    height = lambda k: side + swell * math.sin(math.pi / 2 * k / layers)
    rings, slots = [shaped(0, 0.0)], []
    for k in range(layers + 1):
        rings.append(shaped(k, height(k)))
        slots.append(k)                      # the wall, or the rise, up to this layer
        if k < layers:
            rings.append(shaped(k + 1, height(k)))
            slots.append(k)                  # this layer's flat step
    points = [p for ring in rings for p in ring]
    faces, slot = [tuple(reversed(range(count)))], [0]
    for r in range(len(rings) - 1):
        faces += [(r * count + k, r * count + (k + 1) % count, (r + 1) * count + (k + 1) % count, (r + 1) * count + k) for k in range(count)]
        slot += [slots[r]] * count
    faces.append(tuple((len(rings) - 1) * count + k for k in range(count)))
    slot.append(layers)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    for k in range(layers + 1):
        mesh.materials.append(toned('%s-%02d' % (name, k), tuple(a + (b - a) * k / layers for a, b in zip(edge, middle)), shine))
    mesh.polygons.foreach_set('material_index', slot)
    mesh.update()
    return bpy.data.objects.new(name, mesh)


def cut(name, runs, long, thick, look, rounded):
    """A sign cut out of a slab: its runs (its loops left open) as a flat shape about the
    sign's own middle, `long` to the sign's 1, `thick` through, its edges rounded. It lies in
    its own x-y plane, the sign's top toward +y, about z 0."""
    import bpy
    low, high = min(p[1] for run in runs for p in run), max(p[1] for run in runs for p in run)
    data = bpy.data.curves.new(name, 'CURVE')
    data.dimensions, data.fill_mode = '2D', 'BOTH'
    for run in runs:
        spline = data.splines.new('POLY')
        spline.points.add(len(run) - 1)
        for point, (x, z) in zip(spline.points, run):
            point.co = (x * long, (z - (low + high) / 2) * long, 0.0, 1.0)
        spline.use_cyclic_u = True
    data.extrude, data.bevel_depth, data.bevel_resolution = max(thick / 2 - rounded, 0.001), rounded, 3
    data.materials.append(look)
    return bpy.data.objects.new(name, data)


def pill(name, size, look, share):
    """The face's pill: a block about its own middle, its edges rounded by a share of its least
    half-width (1: its ends wholly round; less, so that what lies on it fits it)."""
    import bpy
    mesh = bpy.data.meshes.new(name)
    half = [s / 2 for s in size]
    corners = [(x * half[0], y * half[1], z * half[2]) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    mesh.from_pydata(corners, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    mesh.materials.append(look)
    mesh.polygons.foreach_set('use_smooth', [True] * 6)
    made = bpy.data.objects.new(name, mesh)
    bevel = made.modifiers.new('round', 'BEVEL')
    bevel.width, bevel.segments = min(half) * min(share, 0.98), 8
    return made


def set_in(group, made, at, turn=(0.0, 0.0, 0.0)):
    """A made thing put in a piece's collection at a place, turned (degrees about x, y, z)."""
    from mathutils import Euler, Vector
    group.objects.link(made)
    made.location, made.rotation_euler = Vector(at), Euler(tuple(math.radians(a) for a in turn))
    return made


def lying(group, name, runs, long, at, quarter, base, rim, pad, told_, tone):
    """A sign lying down as a seat: the sign itself cut out of a slab `rim` thick (its body is
    the cushion's roll) and, in each of its loops, a layered cushion `pad` high at its wall;
    the sign's top turned `quarter` quarter-turns about the upright from +y; its foot at the
    height `base`, its middle at `at` (x, y). Where each loop's middle came to lie."""
    edge, middle, look, cloth = tone
    spin = math.radians(90 * quarter)
    body, *loops = runs
    mid = box(body)[4]
    set_in(group, cut('%s-roll' % name, runs, long, rim, look, told_['round'] * 2), (at[0], at[1], base + rim / 2), (0, 0, 90 * quarter))
    spots = []
    for k, loop in enumerate(loops):
        # The loop's cushion grown about the loop's middle until it all but fills its half of
        # the sign (the table's shares of the sign's width and of its height): a seat, not a button.
        wide, tall = box(body)[1] - box(body)[0], box(body)[3] - box(body)[2]
        cx, cz = box(loop)[4]
        fill = min(told_['cushion'][3] * wide / (box(loop)[1] - box(loop)[0]), told_['cushion'][4] * tall / (box(loop)[3] - box(loop)[2]))
        loop = [(cx + (x - cx) * fill, cz + (z - cz) * fill) for x, z in loop]
        lx, ly = (cx - mid[0]) * long, (cz - mid[1]) * long
        spot = (at[0] + lx * math.cos(spin) - ly * math.sin(spin), at[1] + lx * math.sin(spin) + ly * math.cos(spin))
        set_in(group, cushion('%s-pad-%d' % (name, k), loop, long, pad, told_['cushion'][1], told_['effect'], edge, middle, cloth), (*spot, base), (0, 0, 90 * quarter))
        spots.append(spot)
    return spots


def tones(name, way, told_):
    """A piece's face and looks in a colourway: the face; then edge colour, middle colour, frame look, cloth shine; and the gilt look."""
    import usd
    face, _, *colours = told_['way'][way]
    edge, middle, wood, gold = (usd.hexed(colour) for colour in colours)
    cloth = tuple(told_['cloth'])
    return face, (edge, middle, toned('%s-%s-frame' % (name, way), wood, cloth), cloth), toned('%s-%s-gilt' % (name, way), gold, tuple(told_['gilt']))


def footed(group, name, face, told_, gilt, spots):
    """A piece's feet: the face's dot (the lesser run of its i), as tall as a foot, at each spot."""
    tall, thick = told_['foot']
    dot = min(letter(face, 'i'), key=lambda run: box(run)[3] - box(run)[2])
    for k, (x, y) in enumerate(spots):
        set_in(group, cut('%s-foot-%d' % (name, k), [dot], tall / (box(dot)[3] - box(dot)[2]), thick, gilt, told_['round']), (x, y, tall / 2), (90, 0, 0))


def couch(name, seats, backed, arms, way, told_):
    """A piece of so many seats in a colourway, as a collection, its middle at the origin, its
    front toward -y: its base cushions the face's 8 lying along it, a seat a loop (an odd seat
    its o); with a back, an o standing a seat against the back's pill; a side an r stood at
    an end, its curl outward (`arms`: both, left, none); the frame's pill; dots for feet. How
    wide it is."""
    import bpy
    low, tall = told_['frame'][0], told_['foot'][0]
    rim, pad = told_['cushion'][0], told_['cushion'][0] * told_['cushion'][2]
    behind, lean = told_['back']
    face, tone, gilt = tones(name, way, told_)
    long = float(told_['way'][way][1])                      # the 8 as long as two seats
    eight, ring, side = letter(face, '8'), letter(face, 'o'), letter(face, 'r')
    group = bpy.data.collections.new('%s-%s' % (name, way))
    deep = (box(eight[0])[1] - box(eight[0])[0]) * long     # the 8 lying: its width is the seat's depth
    single = deep / (box(ring[0])[1] - box(ring[0])[0])     # an o as deep as that, lying the same way
    units = [(eight, long)] * (seats // 2) + [(ring, single)] * (seats % 2)
    across = sum(size for _, size in units)
    at, spots = -across / 2, []
    for k, (runs, size) in enumerate(units):
        spot = (at + size / 2, -behind / 2 if backed else 0.0)
        if runs is eight:   # the 8 itself is the seats' roll, and a cushion swells out of each of its loops: two seats that read 8
            lying(group, '%s-%s-seat-%d' % (name, way, k), runs, size, spot, 1, low, rim * 0.6, rim * 0.6, told_, tone)
        else:               # an odd seat: the o's own body the cushion, layered from its outside in
            set_in(group, cushion('%s-%s-seat-%d' % (name, way, k), runs[0], size, rim, told_['cushion'][1], told_['effect'], tone[0], tone[1], tone[3]), (*spot, low), (0, 0, 90))
        at += size
    spots = [(-across / 2 + (k + 0.5) * across / seats, 0.0) for k in range(seats)]   # a back cushion a seat, evenly
    whole = deep + (behind if backed else 0.0)
    top = low + rim
    if backed:
        high = across / seats / (box(ring[0])[1] - box(ring[0])[0])   # an o as wide as a seat, standing
        for k, (x, _) in enumerate(sorted(spots)):
            body, loop = ring[0], ring[1]
            set_in(group, cushion('%s-%s-rest-%d' % (name, way, k), body, high, rim * 0.7, told_['cushion'][1], told_['effect'], tone[0], tone[1], tone[3]),
                   (x, whole / 2 - behind, top + high / 2 - 0.04), (90 - lean, 0, 0))
        set_in(group, pill('%s-back' % name, (across, behind, top + high * 0.85 - tall), tone[2], told_['frame'][1]), (0, whole / 2 - behind / 2, (top + high * 0.85 + tall) / 2))
    reach = top + told_['side'][0] - tall                    # a side: the r, as tall as that over the feet
    # The r's curl cut short, its form kept (the client: "just make that rest side shorter but
    # in that r form ... cut almost 2/3 of it"): beyond its stem, every point is drawn in
    # toward the stem to the share the table keeps.
    left, right = box(side[0])[0], box(side[0])[1]
    edge = left + (right - left) * told_['side'][1]          # where the r's stem ends and its curl begins
    side = [[(x if x <= edge else edge + (x - edge) * told_['side'][3], z) for x, z in run] for run in side]
    span = box(side[0])[1] - left
    side = [[(x - left - span / 2, z) for x, z in run] for run in side]   # about its own middle again
    wide = span * reach
    stem = (edge - left) * reach
    for sign, wanted in ((1, arms in ('both', 'right')), (-1, arms in ('both', 'left'))):
        if wanted:
            runs = [[(sign * x, z) for x, z in run] for run in side]
            set_in(group, cut('%s-side' % name, runs, reach, whole, tone[2], min(told_['side'][2], stem * 0.45)), (sign * (across / 2 + wide / 2 - stem * 0.2), 0, tall + reach / 2), (90, 0, 0))
    set_in(group, pill('%s-frame' % name, (across, whole, low - tall), tone[2], told_['frame'][1]), (0, 0, (low + tall) / 2))
    footed(group, name, face, told_, gilt, [(sx * (across / 2 - 0.07), sy * (whole / 2 - 0.08)) for sx in (-1, 1) for sy in (-1, 1)])
    return group, across + 2 * wide


def pouf(name, way, told_):
    """A pair of floor seats in a colourway, as a collection: the face's 6 lying on the ground
    either side of the middle, its bowl outward and its tail curling in, a layered cushion in
    its loop. How wide the pair is."""
    import bpy
    long, rim, gap = told_['floor']
    face, tone, _ = tones(name, way, told_)
    six = letter(face, '6')
    group = bpy.data.collections.new('%s-%s' % (name, way))
    for sign in (-1, 1):
        runs = [[(x, z) for x, z in run] for run in six]
        lying(group, '%s-%s-%s' % (name, way, 'left' if sign < 0 else 'right'), runs, long, (sign * (gap + long) / 2, 0.0), sign, 0.0, rim, rim * told_['cushion'][2], told_, tone)
    return group, 2 * long + gap


def met(run, at, k=1):
    """Where a closed run crosses a height (k 1) or a place across (k 0): the other measure of
    each crossing, least first."""
    return sorted(a[1 - k] + (b[1 - k] - a[1 - k]) * (at - a[k]) / (b[k] - a[k]) for a, b in zip(run, run[1:] + run[:1]) if (a[k] - at) * (b[k] - at) < 0)


def below(run, high, over=False):
    """A closed run's part at or under a height (`over`: at or over it): the run cut level
    there, closed along the cut."""
    kept = lambda p: (p[1] >= high) if over else (p[1] <= high)
    out = []
    for a, b in zip(run, run[1:] + run[:1]):
        if kept(a):
            out.append(a)
        if kept(a) != kept(b):
            out.append((a[0] + (b[0] - a[0]) * (high - a[1]) / (b[1] - a[1]), high))
    return out


def sides(group, name, six, tall, panel, wide, look, rounded, foot=0.0):
    """A face's 6 stood at each side of a piece `wide` between them, each in its side's own
    plane, face outward, stem at the back and arm forward, `panel` thick, on the height
    `foot`; its strokes keep the face's own weight (the rounding is taken out of them)."""
    for sign in (-1, 1):
        set_in(group, cut('%s-side' % name, [[(-x, z) for x, z in run] for run in six], tall, panel, look, rounded), (sign * (wide + panel) / 2, 0, foot + tall / 2), (90, 0, 90)).data.offset = -rounded


def across(group, name, part, tall, wide, x, look, rounded, foot=0.0):
    """A part of the 6's body (a closed run of it, as the face draws it) carried across a
    piece: `wide` from side to side about `x`, standing where it stands in the 6."""
    set_in(group, cut(name, [[(-px, pz) for px, pz in part]], tall, wide, look, rounded), (x, 0, foot + ((box(part)[2] + box(part)[3]) / 2 + 1.0) * tall), (90, 0, 90)).data.offset = -rounded


def spaced(run, least):
    """A closed run without the points that lie nearer than `least` to the one kept before them
    (a font's outline doubles its nodes where two curves meet: rounded, such a step shows)."""
    out = [run[0]]
    for p in run[1:]:
        if math.dist(p, out[-1]) >= least and math.dist(p, run[0]) >= least:
            out.append(p)
    return out


def sixth(face, told_):
    """A face's 6 as the things of the 6 are cut from it: its runs (body, then loop) without
    the font's doubled nodes; and, under its loop's middle, the heights of its foot, of its
    bowl's top (the foot of its gap) and of the top of its gap (its arm's underside)."""
    six = [spaced(run, told_['near'][1]) for run in letter(face, '6')]
    foot, seat, gap, _ = met(six[0], box(six[1])[4][0], 0)
    return six, foot, seat, gap


def chair(name, scale, join, way, told_):
    """A seat that is two of the face's 6 stood upright and joined, at a size (the client, 6
    December 2026: "make 6 seat upright and that [is] a chair already because the base you
    extend the sides and join with another 6 and the arm of 6 will be parallel to hands ...
    the base of 6 is also the cushion ... join them with square x 1.5 x 2 x 3 ... the back
    must only touch 6 on the sides before 6 curves, clean, natural, as if it's a real 6 ...
    six must face outside ... the back must be lowered such that it aligns with the top of
    the gap of 6, align gaps, and raise the base"). A 6 stands at each side in its side's own
    plane, its face outward, its stem rising at the back and its arm running forward beside
    the sitter's arm; its strokes keep the face's own weight (the rounding is taken out of
    them, not added). The base is the 6's own bowl carried across from one 6 to the other,
    so nothing of it shows past the 6; it stands as high as the foot of the 6's gap, less the
    table's drop ("another option: lower the base such that it is slightly below the current
    level"), and on it lie the seat cushions. The back stands between the two stems,
    inside their outline, and stops level with the top of the 6's gap (its arm's underside):
    the opening over the seat is the 6's own gap. Cushions of a phone's proportions lie
    along the back, and a cushion fills each 6's loop. A seat is as wide as the 6 is deep
    before the back, and the piece is `join` seats, each a part of its own - its base, its
    seat cushion with its own dip, its back, its back cushions - with rounded edges, so the
    joins show softly along the whole surface ("we need the dips on each seat cushion, not a
    single one ... soft bounds such that the surface is like there were joins to make the
    couch bigger from 1 to 5 ... or 6"). How wide it is."""
    import bpy
    tall, panel, pad = (cell * scale for cell in told_['six'])
    wall, sunk, puff, soft = told_['loop']
    thick, low, share, drop = told_['sit']
    face, tone, _ = tones(name, way, told_)
    edge, middle, look, cloth = tone
    six, foot, seat, gap = sixth(face, told_)
    counter = letter(face, 'o')[1]
    body, loop = six[0], six[1]
    left, right = box(body)[0], box(body)[1]
    rear = -met(body, gap - told_['near'][0])[0] * tall               # how far back the stem's outer side still is where the gap ends
    ahead = -(box(loop)[1] + right) / 2 * tall                     # the middle of the bowl's front stroke: the seat cushion's front
    seats, square = int(join), (right - left) * tall - panel       # a seat: as wide as the 6 is deep before the back
    wide = square * seats
    top, back = (seat - drop + 1.0) * tall, (gap + 1.0) * tall
    group = bpy.data.collections.new('%s-%s-%d-%d' % (name, way, round(scale * 100), seats))
    swell, rounded = told_['cushion'][1] * scale * puff, min(told_['side'][2], (box(loop)[2] - foot) * tall * soft)
    eased = lambda run: [told_['effect'][0], told_['effect'][1] * min((box(run)[3] - box(run)[2]) / (box(run)[1] - box(run)[0]), 1.0), *told_['effect'][2:]]  # a long cushion's layers turn less, and stay in it
    mx, mz = box(loop)[4]
    sides(group, name, six, tall, panel, wide, look, rounded)
    for sign in (-1, 1):
        at = sign * (wide + panel) / 2
        set_in(group, cushion('%s-loop' % name, [(-sign * x, z) for x, z in loop], tall, pad * wall, swell, eased(loop), edge, middle, cloth),
               (at + sign * (panel / 2 - pad * wall * sunk), -mx * tall, (mz + 1.0) * tall), (90, 0, sign * 90))
    bowl = below(body, seat - drop)
    lain = squared(square, rear - panel - ahead, told_['frame'][1])
    cx, cz = box(counter)[4]
    own = (box(counter)[1] - box(counter)[0]) / (box(counter)[3] - box(counter)[2])
    ratio = told_['phone'][1] / told_['phone'][0]                  # a phone lying on its side: so long to its height
    phone = [((x - cx) * ratio / own, z - cz) for x, z in counter]
    rise = (back - top) * share
    each = max(int(square / (rise * ratio)), 1)                    # the back cushions of one seat
    for k in range(seats):                                         # a seat a part, each with rounded edges of its own: the joins show softly
        x = (k - (seats - 1) / 2) * square
        across(group, '%s-base-%d' % (name, k), bowl, tall, square, x, look, rounded)
        set_in(group, cushion('%s-seat-%d' % (name, k), lain, 1.0, pad * thick, swell, eased(lain), edge, middle, cloth), (x, (rear - panel + ahead) / 2, top - pad * thick * low))
        set_in(group, pill('%s-back-%d' % (name, k), (square, panel, back - top + rounded), look, told_['frame'][1]), (x, rear - panel / 2, (back + top - rounded) / 2))
        for j in range(each):
            set_in(group, cushion('%s-phone-%d-%d' % (name, k, j), phone, rise / (box(counter)[3] - box(counter)[2]), pad * wall, swell, eased(phone), edge, middle, cloth),
                   (x + (j - (each - 1) / 2) * square / each, rear - panel, (back + top) / 2), (90 - told_['back'][1], 0, 0))
    return group, wide + 2 * panel


def carried(six, base, long):
    """A face's 6 with its base carried on from it, as one outline in the sign's own measure,
    about x 0: the 6 turned away (its bowl and its arm toward -x, its stem's straight side
    toward +x), and from that side the height `base` and the 6's foot run straight on for
    `long`. Its runs: the one body, and the 6's loop."""
    body, loop = six[0], six[1]
    left, cx = box(body)[0], box(loop)[4][0]
    foot = met(body, cx, 0)[0]
    corner = lambda p: p[0] < cx and p[1] < base                   # the stem's lower corner: what gives way to the base
    first = next(k for k in range(len(body)) if corner(body[k - 1]) and not corner(body[k]))
    kept = [p for p in body[first:] + body[:first] if not corner(p)]
    path = kept if kept[0][1] < (foot + base) / 2 else kept[::-1]   # from the foot round the bowl and the arm to the stem's side
    middle = (long - (box(body)[1] - left)) / 2
    turned = lambda x: left - x - middle
    return [[(turned(x), z) for x, z in [(cx, foot)] + path] + [(long - middle, base), (long - middle, foot)], [(turned(x), z) for x, z in loop]]


def daybed(name, scale, seats, way, told_):
    """A daybed to lie along, at a size (the client, 6 December 2026, of a marble lady on her
    chaise: "put the girls on this"): the face's 6 stands at its head, facing the front and
    turned away - its arm curling outward as a chaise's scroll does - and its base is carried
    on from its stem's side as the bed, cut with it as one piece (`carried`). On the bed lie
    `seats` cushions, each as long as the bed is deep; against the stem's straight side stand
    two pillows as high as that side runs straight; a cushion fills the 6's loop, before and
    behind. How long it is."""
    import bpy
    tall, panel, pad = (cell * scale for cell in told_['six'])
    depth, mattress = (cell * scale for cell in told_['day'])
    wall, sunk, puff, soft = told_['loop']
    face, tone, _ = tones(name, way, told_)
    edge, middle, look, cloth = tone
    six, foot, _, _ = sixth(face, told_)
    body, loop = six[0], six[1]
    side = [z for x, z in body if abs(x - box(body)[0]) < told_['near'][0]]   # the stem's outer side, where it runs straight
    base, straight = min(side), max(side)
    long = depth * int(seats)
    runs = carried(six, base, long / tall)
    group = bpy.data.collections.new('%s-%s-%d-%d' % (name, way, round(scale * 100), int(seats)))
    swell, rounded = told_['cushion'][1] * scale * puff, min(told_['side'][2], (box(loop)[2] - foot) * tall * soft)
    eased = lambda run: [told_['effect'][0], told_['effect'][1] * min((box(run)[3] - box(run)[2]) / (box(run)[1] - box(run)[0]), 1.0), *told_['effect'][2:]]
    set_in(group, cut('%s-bed' % name, runs, tall, depth, look, rounded), (0, 0, tall / 2), (90, 0, 0)).data.offset = -rounded
    mx, mz = box(runs[1])[4]
    for way_, spin in ((-1, 0), (1, 180)):                         # before, and behind (seen from behind: mirrored)
        set_in(group, cushion('%s-loop' % name, [(-way_ * x, z) for x, z in runs[1]], tall, pad * wall, swell, eased(runs[1]), edge, middle, cloth),
               (mx * tall, way_ * (depth / 2 - pad * wall * sunk), (mz + 1.0) * tall), (90, 0, spin))
    head, low, top = (box(runs[0])[1] - long / tall) * tall, (base + 1.0) * tall, (straight + 1.0) * tall   # the stem's side; the bed's top; where the stem begins to curve
    lain = squared(depth, depth, told_['frame'][1])
    for k in range(int(seats)):
        set_in(group, cushion('%s-seat-%d' % (name, k), lain, 1.0, mattress, swell, eased(lain), edge, middle, cloth), (head + (k + 0.5) * depth, 0, low))
    pillow = squared(top - low - mattress, depth / 2, told_['frame'][1])
    for k in (-1, 1):
        set_in(group, cushion('%s-pillow' % name, pillow, 1.0, pad * wall, swell, eased(pillow), edge, middle, cloth), (head, k * depth / 4, (top + low + mattress) / 2), (0, 90, 0))
    return group, (box(runs[0])[1] - box(runs[0])[0]) * tall


def under_her(scene, piece, hip, under, out, aside, ground, sink):
    """A kept piece (a collection of the kept file, comfy.blend) brought into a scene and stood
    under a sitter, made to her measure: its foot on the ground, and the whole piece sized so
    that its seat cushions' tops stand `sink` over the underside of her seat (`under`: she
    sinks so far into them) - a seat too low would leave her in the air over it; its front
    `out` before her hips - the foremost of the whole piece, not of its cushions: a 6's bowl
    stands out before its seat, and her shins must hang before it, not in it - and its
    middle `aside` of her hips (+: toward her left). Everything of it, and the size it was
    given (1: as it was kept)."""
    import bpy
    import place
    from mathutils import Vector
    with bpy.data.libraries.load(str(place.of('prop', 'comfy', 'comfy.blend')), link=False) as (theirs, mine):
        mine.collections = [one for one in theirs.collections if one == piece]
    if not mine.collections:
        sys.exit('comfy: no piece %s in the kept file' % piece)
    things = list(mine.collections[0].all_objects)
    for thing in things:
        scene.collection.objects.link(thing)
    pivot = next(thing for thing in things if thing.parent is None)
    pivot.location = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()
    corners = lambda those: [thing.matrix_world @ Vector(corner) for thing in those for corner in thing.bound_box]
    seats = corners(thing for thing in things if '-seat' in thing.name or '-pad' in thing.name)
    front = min(p.y for p in corners(thing for thing in things if thing.type in ('MESH', 'CURVE')))
    size = (under - ground + sink) / max(p.z for p in seats)
    pivot.scale = (size, size, size)
    pivot.location = (hip.x + aside * size, hip.y - out - front * size, ground)
    return things, size


def studio(scene, ground):
    """A scene made ready for the plain view on a ground of one colour: its eye, a camera
    that sees without perspective, yet to be aimed."""
    import bpy
    import usd
    eye = bpy.data.objects.new('comfy-eye', bpy.data.cameras.new('comfy-eye'))
    scene.collection.objects.link(eye)
    eye.data.type = 'ORTHO'
    scene.camera = eye
    scene.render.resolution_percentage = 100
    scene.render.engine = 'BLENDER_WORKBENCH'
    shading = scene.display.shading
    shading.light, shading.color_type, shading.show_cavity, shading.show_specular_highlight, shading.show_shadows = 'STUDIO', 'MATERIAL', True, True, False
    scene.world = bpy.data.worlds.new('comfy-ground')
    scene.world.color = usd.hexed(ground)
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = 'JPEG'
    return eye


def alone(scene, eye, rows, folder, piece):
    """Each piece (a collection of the scene, hung on its pivot) pictured alone and large,
    turned to a quarter where it stands, fitted whole: a picture a piece in the prop place's
    `folder`, named after the piece. The pictures, in turn. `piece`: the pixels across and
    down, the turn (degrees), how high it is taken from, how much of the frame it fills."""
    import bpy
    import place
    from mathutils import Vector
    from PIL import Image
    wide_px, high_px, turn, lift, margin = piece[:5]
    scene.render.resolution_x, scene.render.resolution_y = int(wide_px), int(high_px)
    look = Vector((0.0, -1.0, lift)).normalized()
    cells = []
    for group in rows:
        for other in rows:
            for thing in other.objects:
                thing.hide_render = other is not group
                if thing.name.startswith('comfy-pivot'):
                    thing.rotation_euler = (0.0, 0.0, math.radians(turn))
        bpy.context.view_layer.update()
        corners = [thing.matrix_world @ Vector(corner) for thing in group.objects if thing.type in ('MESH', 'CURVE') for corner in thing.bound_box]
        least, most = (Vector(tuple(pick(c[k] for c in corners) for k in range(3))) for pick in (min, max))
        spread, slope = most - least, math.atan(lift)
        upright = spread.z * math.cos(slope) + spread.y * math.sin(slope)      # how tall the piece stands in the picture
        eye.data.ortho_scale = max(spread.length * margin, upright * wide_px / high_px * 1.12)   # wide enough, and tall enough
        eye.location = (least + most) / 2 + look * 40
        eye.rotation_euler = ((least + most) / 2 - eye.location).to_track_quat('-Z', 'Y').to_euler()
        path = place.of('prop', folder, '%s.jpg' % group.name)
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        cells.append(Image.open(path).convert('RGB'))
    return cells


def boarded(cells, columns, out):
    """Pictures of one size set on one sheet at half their size, so many a row, and kept."""
    from PIL import Image
    columns = int(columns)
    cell = (cells[0].width // 2, cells[0].height // 2)
    board = Image.new('RGB', (cell[0] * columns, cell[1] * ((len(cells) + columns - 1) // columns)), (236, 235, 232))
    for k, one in enumerate(cells):
        board.paste(one.resize(cell), ((k % columns) * cell[0], (k // columns) * cell[1]))
    board.save(out, quality=90)


def pictured(scene, span, told_):
    """The scene pictured in the plain view from where the table says, all of it in the frame."""
    import bpy
    import place
    from mathutils import Vector
    across, down, x, y, z, _, _, ground = told_['picture']
    low, high = span
    centre = (low + high) / 2
    eye = studio(scene, ground)
    way = Vector((float(x), float(y), float(z))).normalized()
    eye.data.ortho_scale = (high - low).length
    eye.location = centre + way * 30
    eye.rotation_euler = (centre - eye.location).to_track_quat('-Z', 'Y').to_euler()
    scene.render.resolution_x, scene.render.resolution_y = int(across), int(down)
    scene.render.filepath = str(place.of('sheet', 'comfy.jpg'))
    bpy.ops.render.render(write_still=True)
    whole = scene.render.filepath
    # And a close view: the line-up's left share, the camera as near as that.
    share = told_['close']
    eye.data.ortho_scale = (high - low).length * share
    eye.location = Vector((low.x + (high.x - low.x) * share / 2, centre.y, centre.z)) + way * 30
    scene.render.filepath = str(place.of('sheet', 'comfy-close.jpg'))
    bpy.ops.render.render(write_still=True)
    # And every piece from each of the table's views, a colourway's row at a time (a row
    # behind would be hidden): strips, one over the other on one sheet.
    from PIL import Image
    strips = []
    rows = [child for child in scene.collection.children]
    ways = list(told_['way'])
    for name, turn, vx, vy, vz in told_['view']:
        for line, way_ in enumerate(ways):
            mine = [group for group in rows if ('-%s' % way_) in group.name]
            for group in rows:
                for thing in group.objects:
                    thing.hide_render = group not in mine
            for group in rows:
                for thing in group.objects:
                    if thing.name.startswith('comfy-pivot'):
                        thing.rotation_euler = (0.0, 0.0, math.radians(turn))
            ys = [thing.location.y for group in mine for thing in group.objects if thing.name.startswith('comfy-pivot')]
            middle = Vector(((low.x + high.x) / 2, (min(ys) + max(ys)) / 2, 0.55))
            look = Vector((vx, vy, vz)).normalized()
            eye.data.ortho_scale = (high.x - low.x) * 1.04
            eye.location = middle + look * 40
            eye.rotation_euler = (middle - eye.location).to_track_quat('-Z', 'Y').to_euler()
            scene.render.resolution_x, scene.render.resolution_y = int(across), int(float(across) * told_['strip'])
            path = place.of('sheet', 'comfy-%s-%s.jpg' % (name, way_))
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            strips.append(Image.open(path).convert('RGB'))
    boarded(alone(scene, eye, rows, 'comfy', told_['piece']), told_['piece'][5], place.of('sheet', 'comfy-pieces.jpg'))
    for group in rows:
        for thing in group.objects:
            thing.hide_render = False
            if thing.name.startswith('comfy-pivot'):
                thing.rotation_euler = (0.0, 0.0, 0.0)
    sheet = Image.new('RGB', (strips[0].width, sum(strip.height for strip in strips)))
    at = 0
    for strip in strips:
        sheet.paste(strip, (0, at))
        at += strip.height
    sheet.save(place.of('sheet', 'comfy-views.jpg'), quality=90)
    return whole


def run():
    import bpy
    import place
    from mathutils import Vector
    told_ = told()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    gap, row = float(told_['picture'][5]), float(told_['picture'][6])
    low, high = Vector((1e9, 1e9, 0.0)), Vector((-1e9, -1e9, 1.3))
    for line, way in enumerate(told_['way']):
        made = [couch(name, seats, backed, arms, way, told_) for name, seats, backed, arms in told_['couch']] + [pouf(name, way, told_) for name in told_['pouf']] + [chair(name, scale, join, way, told_) for name in told_['chair'] for scale in told_['size'] for join in told_['join']] + [daybed(name, scale, seats, way, told_) for name, seats in told_['bed'] for scale in told_['size']]
        at = 0.0
        for group, wide in made:
            scene.collection.children.link(group)
            # Each piece hangs on a pivot at its own middle, so a view can turn every piece where
            # it stands (a row seen from a quarter would run aslant out of its picture).
            pivot = bpy.data.objects.new('comfy-pivot-%s' % group.name, None)
            group.objects.link(pivot)
            pivot.location = Vector((at + wide / 2, line * row, 0.0))
            for thing in group.objects:
                if thing is not pivot:
                    thing.parent = pivot
            low, high = Vector((min(low.x, at), min(low.y, line * row - 0.7), 0.0)), Vector((max(high.x, at + wide), max(high.y, line * row + 0.7), 1.3))
            at += wide + gap
        print('comfy: %d pieces in %s, drawn on the %s face' % (len(made), way, told_['way'][way][0]), flush=True)
    kept = place.of('prop', 'comfy', 'comfy.blend')
    kept.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(kept))
    print('comfy: kept in %s; pictured as %s' % (kept, pictured(scene, (low, high), told_)), flush=True)


if __name__ == '__main__':
    outlined() if sys.argv[1:] == ['outline'] else run()
