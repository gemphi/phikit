"""His beard (data/character/pal.tsv's `style` rows): hair with a shape and a thickness, not
dots. A beard is cut from the skin of his own face - the part of it a style names, laid on
the head's own measures (pal_face.py): how far past his mouth's corners the moustache
reaches, how far round to his ear the beard grows, how its upper edge runs over his cheek,
how far up his ear and under his chin it goes - and stood off his face by its thickness,
thin at its edge and thick at his chin. So every style fits whichever head he wears, and
its edge is a clean line. A style with no thickness is stubble, and is painted
(pal_skin.py)."""
import math
import random

import bpy
import bmesh

import pal
import pal_face
import pal_hair
import table

SOFT = 0.004  # metres: how far in from its edge a beard comes to its full thickness
WORD = ('moustache', 'reach', 'cheek', 'sideburn', 'throat', 'edge', 'chin', 'dots')


def styles():
    """The table's beards: name to what it is told by."""
    return {name: dict(zip(WORD, (float(cell) for cell in cells))) for name, *cells in table.of(pal.rows(), 'style')}


def fellas():
    """The beards cut in a letter of the Phiegg font (the `fella` rows): name to the letter's
    shape (key, font, letter), how far it is turned (degrees), how much wider than the
    letter it is drawn, and how thick it is."""
    return {name: {'shape': '%s-%s' % (font, letter), 'turn': float(turn), 'stretch': float(stretch), 'thick': float(thick)} for name, font, letter, turn, stretch, thick in table.of(pal.rows(), 'fella')}


def dots(name):
    """How many of a beard's faces are painted stubble (none for a beard of hair or a letter)."""
    return styles()[name]['dots'] if name in styles() else 0.0


def glyphs():
    """The letters' outlines (data/character/pal-glyph.tsv): key to its runs of (x, z)."""
    out = {}
    for key, points in table.of(table.rows('pal-glyph'), 'run'):
        out.setdefault(key, []).append([tuple(float(cell) for cell in point.split(',')) for point in points.split()])
    return out


def inside(runs, x, z):
    """Whether a place lies in a letter (even and odd: a hole in a letter is no part of it)."""
    hit = False
    for run in runs:
        for (ax, az), (bx, bz) in zip(run, run[1:] + run[:1]):
            if (az > z) != (bz > z) and x < ax + (z - az) * (bx - ax) / (bz - az):
                hit = not hit
    return hit


def reached(runs, x, z, reach):
    """Whether a place lies within reach of a letter's outline: the letter drawn bolder."""
    for run in runs:
        for (ax, az), (bx, bz) in zip(run, run[1:] + run[:1]):
            dx, dz = bx - ax, bz - az
            share = min(max(((x - ax) * dx + (z - az) * dz) / ((dx * dx + dz * dz) or 1e-12), 0.0), 1.0)
            if (x - ax - share * dx) ** 2 + (z - az - share * dz) ** 2 < reach * reach:
                return True
    return False


def counter(runs):
    """A letter's hole (its counter, where it has one: the outlines inside the largest), as its
    middle and half width and half height in the letter's own units; else nothing."""
    boxes = [(min(x for x, _ in run), max(x for x, _ in run), min(z for _, z in run), max(z for _, z in run)) for run in runs]
    outer = max(boxes, key=lambda box: (box[1] - box[0]) * (box[3] - box[2]))
    inner = [box for box in boxes if box is not outer and outer[0] <= box[0] and box[1] <= outer[1] and outer[2] <= box[2] and box[3] <= outer[3]]
    if not inner:
        return None
    left, right, low, high = min(b[0] for b in inner), max(b[1] for b in inner), min(b[2] for b in inner), max(b[3] for b in inner)
    return (left + right) / 2, (low + high) / 2, (right - left) / 2, (high - low) / 2


def lettered(mark, fella):
    """How thick a letter's beard is at a place of his face: the letter laid flat on the
    front of his face so it frames his mouth; a place grows hair where the letter is (seen
    from before him), never on his lips. A letter with a hole (the O of the ring) is fitted to
    his mouth (`fella-fit`): its hole stretched round his lips with a small gap all round, its
    top kept under his nose - so the ring circles his mouth, from under his nose to under his
    lower lip (the client, 4 Dec). Any other letter runs from his nose's base to under his
    chin."""
    runs = glyphs()[fella['shape']]
    level, mouth, half, axis = mark['level'], mark['mouth'], mark['half'], mark['axis']
    over, under = (level - mouth) * pal.number('lip'), (level - mouth) * pal.number('lip', 1)
    turned = abs(fella['turn']) > 90  # a letter upside down: its foot at his nose
    gap, nose_gap = (float(cell) for cell in table.one(pal.rows(), 'fella-fit'))
    hole = counter(runs)
    if hole is not None and not turned:
        middle_x, middle_z, hole_half, hole_high = hole
        lips = mouth + (over - under) / 2
        wide, high = (half + gap) / hole_half, ((over + under) / 2 + gap) / hole_high  # metres a letter unit, across and up
        top, foot = mark['base'] - nose_gap, mark['chin'] - pal.number('fella-box', 1)
        bold = pal.number('fella-bold') / min(wide, high)

        def placed(p):
            return middle_x + p.x / wide, middle_z + (p.z - lips) / high
    else:
        top, foot = mark['base'] + pal.number('fella-box'), mark['chin'] - pal.number('fella-box', 1)
        tall = top - foot
        bold = pal.number('fella-bold') / tall

        def placed(p):
            x, z = p.x / (tall * fella['stretch']), (p.z - top) / tall
            return (-x, -1.0 - z) if turned else (x, z)

    def at(p, ahead):
        if not ahead or p.y >= axis or not foot < p.z < top:
            return 0.0
        lens = 1.0 - (p.x / half) ** 2 if half and abs(p.x) < half else -1.0
        if lens > 0 and mouth - under * lens < p.z < mouth + over * lens:
            return 0.0  # his lips
        x, z = placed(p)
        return fella['thick'] if inside(runs, x, z) or reached(runs, x, z, bold) else 0.0  # the font's light strokes drawn out (`fella-bold`): as drawn, a beard read as a wire (4 Dec)
    return at


def depth(mark, style):
    """How thick a style's beard is at a place of his face (0: none grows there): told from
    where the place is, and which way his skin faces there."""
    level, mouth, base, half, axis, fore, chin = mark['level'], mark['mouth'], mark['base'], mark['half'], mark['axis'], mark['fore'], mark['chin']
    over, under = (level - mouth) * pal.number('lip'), (level - mouth) * pal.number('lip', 1)
    quarter = (axis - fore) * math.pi / 2  # the way round from the middle of his face to his ear, in metres
    lip = math.atan2(half * (style['moustache'] or pal.number('moustache')), axis - fore) / (math.pi / 2)
    upper, _ = pal_face.beard(mark, lip, style['cheek'], style['sideburn'])
    throat = chin - style['throat']

    def at(p, ahead):
        if p.z <= throat or p.y >= axis:
            return 0.0
        round_ = math.atan2(abs(p.x), axis - p.y) / (math.pi / 2)
        lens = 1.0 - (p.x / half) ** 2 if half and abs(p.x) < half else -1.0
        if lens > 0 and mouth - under * lens < p.z < mouth + over * lens and ahead:
            return 0.0  # his lips
        if round_ <= lip and p.z > mouth:  # over his lip: his moustache, or nothing
            if not style['moustache'] or p.z >= mark['base']:
                return 0.0
            in_ = min(mark['base'] - p.z, (lip - round_) * quarter)
        else:
            edge = upper(round_) if round_ > lip else mouth
            if round_ > style['reach'] or p.z >= edge:
                return 0.0
            in_ = min(edge - p.z, p.z - throat, (style['reach'] - round_) * quarter)
        down = min(max((mouth - p.z) / (mouth - chin), 0.0), 1.0)
        return (style['edge'] + (style['chin'] - style['edge']) * down) * min(1.0, in_ / SOFT + 0.15)
    return at


def pairs():
    """The beards made of a shape and its mirror meeting in his middle (the `pair` rows): a
    moustache (two of the Phiegg birds meeting beak to beak, or a letter and its mirror) or a
    chin beard (two p's mirrored into one). Name to what it is told by."""
    word = ('kind', 'shape', 'face', 'gap', 'tall', 'tilt', 'lift', 'thick')
    return {name: {key: (cell if key in ('kind', 'shape', 'face') else float(cell)) for key, cell in zip(word, cells)} for name, *cells in table.of(pal.rows(), 'pair')}


def names():
    """Every beard of the table: the shaped ones, the lettered, the paired."""
    return [*styles(), *fellas(), *pairs()]


def shapes():
    """Every outline a beard can be cut in: the Phiegg font's letters (pal-glyph.tsv) and
    the house's marks and letters (phi-outline.tsv, phi_outline.py's): name to its runs."""
    out = glyphs()
    for key, points in table.of(table.rows('phi-outline'), 'run'):
        out.setdefault(key, []).append([tuple(float(cell) for cell in point.split(',')) for point in points.split()])
    return out


def paired(mark, pair):
    """How thick a paired beard is at a place of his face: the shape laid flat on the front
    of his face twice, mirrored about his middle, the two halves a gap apart - over his lip
    for a moustache (its middle between his mouth and his nose's base), under it for a chin
    beard (its top under his lower lip) - each half `tall` high, tilted, lifted; never on
    his lips."""
    runs = shapes()[pair['shape']]
    xs = [x for run in runs for x, _ in run]
    wide = max(xs) - min(xs)
    level, mouth, base, half, axis = mark['level'], mark['mouth'], mark['base'], mark['half'], mark['axis']
    over, under = (level - mouth) * pal.number('lip'), (level - mouth) * pal.number('lip', 1)
    tall = pair['tall']
    match pair['kind']:
        case 'moustache':
            middle = (mouth + over + base) / 2 + pair['lift']
        case _:
            middle = mouth - under - tall / 2 + pair['lift']
    centre = pair['gap'] / 2 + wide * tall / 2  # each half's middle, out from his own middle
    turn = math.radians(pair['tilt'])
    cos, sin = math.cos(turn), math.sin(turn)
    flip = -1.0 if pair['face'] == 'in' else 1.0  # `in`: the shape's right faces his middle

    def at(p, ahead):
        if not ahead or p.y >= axis:
            return 0.0
        lens = 1.0 - (p.x / half) ** 2 if half and abs(p.x) < half else -1.0
        if lens > 0 and mouth - under * lens < p.z < mouth + over * lens:
            return 0.0  # his lips
        u, v = (abs(p.x) - centre) / tall, (p.z - middle) / tall
        u, v = u * cos + v * sin, -u * sin + v * cos  # each half tilted, its outer end up for more than nothing
        return pair['thick'] if inside(runs, u * flip, v - 0.5) else 0.0
    return at


def grown(scene, body, mark, name):
    """A beard grown on him - a style of the table, a letter (`fella`) or a pair: the thing,
    and how many points of his skin it covers (a style with no thickness: nothing)."""
    shaped = name in fellas() or name in pairs()
    match (name in fellas(), name in pairs()):
        case (True, _):
            fella = fellas()[name]
            at, edge = lettered(mark, fella), fella['thick']
        case (_, True):
            pair = pairs()[name]
            at, edge = paired(mark, pair), pair['thick']
        case _:
            style = styles()[name]
            if max(style['edge'], style['chin']) <= 0:
                return None, 0
            at, edge = depth(mark, style), style['edge']
    made = body.copy()
    made.data = body.data.copy()
    made.name = made.data.name = 'beard'
    scene.collection.objects.link(made)
    held = bmesh.new()
    held.from_mesh(made.data)
    held.normal_update()
    thick = {v: at(v.co, v.normal.y < 0) for v in held.verts if v.co.z > mark['chin'] - 0.05}
    match shaped:
        case True:  # a shape's edge is a clean line: a corner outside it is drawn in to where its edge crosses
            keep = {face for face in held.faces if any(thick.get(v, 0.0) > 0 for v in face.verts)}
            bmesh.ops.delete(held, geom=[face for face in held.faces if face not in keep], context='FACES')
            edge_at = {}
            for v in held.verts:
                if thick.get(v, 0.0) > 0:
                    continue
                ahead = v.normal.y < 0
                cross = []
                for near in (e.other_vert(v) for e in v.link_edges):
                    if thick.get(near, 0.0) <= 0:
                        continue
                    lo, hi = near.co.copy(), v.co.copy()  # lo inside the shape, hi outside
                    for _ in range(10):
                        mid = (lo + hi) / 2
                        lo, hi = (mid, hi) if at(mid, ahead) > 0 else (lo, mid)
                    cross.append(lo)
                if cross:
                    edge_at[v] = sum(cross, cross[0] * 0) / len(cross)
            for v, there in edge_at.items():
                v.co, thick[v] = there, edge
            bmesh.ops.delete(held, geom=[v for v in held.verts if thick.get(v, 0.0) <= 0], context='VERTS')
        case False:
            bmesh.ops.delete(held, geom=[face for face in held.faces if not all(thick.get(v, 0.0) > 0 for v in face.verts)], context='FACES')
    held.normal_update()
    # Hair lies in strands, as his head's does (pal_hair.stranded): one body in waves, never
    # dots with gaps between. A beard's strands run down his face, so they lie side by side
    # across it.
    normal_of = {v: v.normal.copy() for v in held.verts}
    quarter = (mark['axis'] - mark['fore']) * math.pi / 2
    pal_hair.stranded(held, normal_of, thick, lambda co: math.atan2(co.x, mark['axis'] - co.y) / (math.pi / 2) * quarter, pal.number('strand'), pal.number('strand', 1))
    count = len(held.verts)
    held.to_mesh(made.data)
    held.free()
    made.data.materials.clear()
    for look in pal_hair.looks(None):
        made.data.materials.append(look)
    for other in [one for one in made.modifiers if one.type != 'ARMATURE']:
        made.modifiers.remove(other)
    solid = made.modifiers.new('thick', 'SOLIDIFY')
    solid.thickness, solid.offset = edge or 0.002, -1.0
    return made, count
