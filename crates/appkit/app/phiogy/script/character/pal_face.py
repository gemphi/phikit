"""His face told by measure (data/character/pal.tsv), for whatever draws on it: where his
eyes, nose, mouth, chin, jaw and ears are on a head of the designer's, read off the head
itself, and the lines of his look laid over them - his glasses, his moustache, his beard.
Nothing here makes a thing: pal_glass.py draws these lines in light on the glass face,
pal_skin.py paints the same places on a skin."""
import math

from mathutils import Vector

import pal
import table

SLAB = 0.004  # metres: how thick a slice of a head is taken to read its width at a height


def number(word, at=0):
    return pal.number(word, at)


def middle_line(face, top, foot):
    """The middle of his face from a height down to another: (height, how far forward)."""
    count = int((top - foot) / pal.SCAN)
    return [(top - k * pal.SCAN, pal.front(face, 0.0, top - k * pal.SCAN)) for k in range(count + 1)]


def parted(face, x, z):
    """How much deeper his face lies at a place than just over and just under it: his lips'
    parting is a slit or a groove, deeper than the lips each side of it."""
    reach = number('part')
    here, over, under = (pal.front(face, x, z + by) for by in (0.0, reach, -reach))
    if over is None or under is None:
        return 0.0
    return pal.FAR if here is None else here - (over + under) / 2


def marks(his):
    """What is measured on a head he wears (pal.made): the level of his eyes and each eye's
    place and size; his mouth's parting and its half width; where his nose's base lies, its
    tip and half width where the head has a nose; his chin; his ears; the side of his head
    by height."""
    face, point, chin = his['face'], his['point'], his['chin']
    eye = {side: {'at': Vector((axis.x, 0.0, axis.z)), 'wide': wide, 'tall': tall, 'lid': lids, 'ball': r} for side, axis, wide, tall, lids, r in his['said']}
    level = (eye['L']['at'].z + eye['R']['at'].z) / 2
    line = middle_line(face, level, chin)
    # His mouth: the deepest parting of the middle line, between two shares of the way down
    # from his eyes to his chin.
    high, low = level - (level - chin) * number('mouth'), level - (level - chin) * number('mouth', 1)
    mouth = max((z for z, _ in line if low <= z <= high), key=lambda z: parted(face, 0.0, z))
    deep = number('part', 1)
    half = 0.0
    while parted(face, half + pal.SCAN, mouth) > deep and half < eye['L']['at'].x * 2:
        half += pal.SCAN
    # His nose: its base a share of the way from his mouth up to his eyes; its tip the
    # foremost of the middle line over that; a nose only where the tip stands out before
    # the base.
    base = mouth + (level - mouth) * number('base')
    tip = min(((z, y) for z, y in line if z >= base and y is not None), key=lambda one: one[1])
    at_base = pal.front(face, 0.0, base)
    nosed = tip[1] < at_base - number('proud')
    wing, flank = (tip[0] + base) / 2, 0.0
    if nosed:  # its half width: where his face falls away fastest, going out from the middle
        depth = [pal.front(face, k * pal.SCAN, wing) for k in range(int(eye['L']['at'].x / pal.SCAN))]
        flank = max(range(1, len(depth)), key=lambda k: (depth[k] or 0.0) - (depth[k - 1] or 0.0)) * pal.SCAN
    # His ears: the widest part of his head, where that part is no taller than an ear.
    widest = max(point, key=lambda p: p.x)
    part = [p for p in point if p.x > widest.x - number('ear')]
    eared = max(p.z for p in part) - min(p.z for p in part) < number('ear', 1)
    brow = min(((z, y) for z, y in middle_line(face, level + eye['L']['tall'] * 2, level) if y is not None), key=lambda one: one[1])[0]
    return {'eye': eye, 'level': level, 'mouth': mouth, 'half': half, 'base': base, 'tip': tip, 'nosed': nosed, 'wing': wing, 'flank': flank, 'chin': chin,
            'eared': eared, 'ear': (min(p.z for p in part), max(p.z for p in part)), 'axis': widest.y, 'brow': brow, 'apart': eye['L']['at'].x - eye['R']['at'].x,
            'fore': min(y for _, y in line if y is not None)}


def side(point, z):
    """How far from his middle the side of a head lies at a height, seen from the front."""
    return max((p.x for p in point if abs(p.z - z) < SLAB), default=0.0)


def arc(a, b, rise, count=16):
    """A curve from one place to another (x across, z up), bowed up by `rise` in its middle."""
    return [(a[0] + (b[0] - a[0]) * k / count, a[1] + (b[1] - a[1]) * k / count + rise * (1 - (2 * k / count - 1) ** 2)) for k in range(count + 1)]


def ring(at, wide, tall, count=32):
    return [(at[0] + wide / 2 * math.cos(2 * math.pi * k / count), at[1] + tall / 2 * math.sin(2 * math.pi * k / count)) for k in range(count)]


def frame(mark):
    """His glasses as a line each side - the middle of the rim round each lens - and the
    bridge between: pal.py's own measures of them, so drawn and worn glasses are one pair."""
    apart = mark['apart']
    rim = number('rim') * apart
    wide = apart - number('bridge') * apart
    tall = wide * number('tall')
    out = {}
    for which, word in ((1, 'L'), (-1, 'R')):
        at = mark['eye'][word]['at']
        out['glasses-%s' % word] = [(at.x + x, mark['level'] + z) for x, z in pal.rounded(wide + rim, tall + rim, tall * number('corner') + rim / 2, tall * number('nose') + rim / 2, which)]
    top = mark['level'] + tall * 0.22
    out['bridge'] = [(mark['eye']['R']['at'].x + wide / 2 + rim / 2, top), (mark['eye']['L']['at'].x - wide / 2 - rim / 2, top)]
    return out, (wide + 2 * rim, tall + 2 * rim)


def beard(mark, lip, cheek=None, sideburn=None):
    """Where a beard grows, by how far round his head a place is (0 at the middle of his
    face, 1 at his ear; `lip`: how far round his moustache ends): its upper edge - his
    nose's base over his lip, then from beside his moustache up to before his ear - and its
    lower, his chin. `cheek` and `sideburn`: a style's own (pal_beard.py), else the table's."""
    cheek = number('cheek') if cheek is None else cheek
    up = number('sideburn') if sideburn is None else sideburn
    burn = mark['ear'][0] + (mark['ear'][1] - mark['ear'][0]) * up if mark['eared'] else mark['level'] - (mark['level'] - mark['mouth']) * number('sideburn', 1)

    def upper(round_):
        if round_ <= lip:
            return mark['base']
        share = min((round_ - lip) / max(1.0 - lip, 1e-6), 1.0)
        corner = mark['mouth'] + (mark['base'] - mark['mouth']) * number('corner-high')  # beside his moustache the beard begins nearly as high
        return corner + (burn - corner) * share ** cheek
    return upper, mark['chin']


def lines(mark, point):
    """His face as lines to draw (x across, z up; closed ones go round): each eye and its
    iris, his glasses, his nose where he has one, his mouth, his moustache and the outline
    of his beard. `point`: the head they are drawn on - a beard keeps inside its sides."""
    out = {}
    for word, eye in mark['eye'].items():
        at = (eye['at'].x, eye['at'].z)
        out['eye-%s' % word] = arc((at[0] - eye['wide'] / 2, at[1]), (at[0] + eye['wide'] / 2, at[1]), eye['tall'] / 2) + arc((at[0] + eye['wide'] / 2, at[1]), (at[0] - eye['wide'] / 2, at[1]), -eye['tall'] / 2)[1:-1]
        out['iris-%s' % word] = ring(at, eye['tall'] * number('iris-wide'), eye['tall'] * number('iris-wide'))
    worn, _ = frame(mark)
    out.update(worn)
    if mark['nosed']:
        out['nose'] = arc((-mark['flank'], mark['wing']), (mark['flank'], mark['wing']), mark['base'] - mark['wing'])
    half, mouth, base = mark['half'], mark['mouth'], mark['base']
    out['mouth'] = arc((-half, mouth), (half, mouth), -(base - mouth) * number('smile'))
    over = half * number('moustache')
    out['moustache'] = arc((-over, mouth - (base - mouth) * 0.2), (over, mouth - (base - mouth) * 0.2), (base - mouth) * 1.1)
    # His beard's outline: down each side of his face inside its edge, round under his chin.
    top = mark['ear'][0] + (mark['ear'][1] - mark['ear'][0]) * number('sideburn') if mark['eared'] else mark['level'] - (mark['level'] - mouth) * number('sideburn', 1)
    foot = mark['chin'] + (mouth - mark['chin']) * number('under')
    inset, count = number('inset'), 24
    left = []
    for k in range(count + 1):
        z = top - (top - foot) * k / count
        ease = math.sqrt(max(0.0, 1.0 - (k / count) ** number('jaw')))  # a full, round jaw: the sides come in late
        left.append((min(side(point, z), side(point, top)) * inset * max(ease, 0.0), z))
    out['beard'] = left + [(-x, z) for x, z in reversed(left)]
    out['cheek-L'] = arc((left[0][0], top), (over, mouth), -(top - mouth) * number('hollow'))
    out['cheek-R'] = [(-x, z) for x, z in out['cheek-L']]
    return out


CLOSED = ('eye-', 'iris-', 'glasses-')  # the lines that go round


def closed(name):
    return name.startswith(CLOSED)


def colour(name):
    """The colour a line is drawn in: its own `neon` row, else the row of its kind."""
    known = {word: value for word, value in table.of(pal.rows(), 'neon')}
    return known.get(name, known.get(name.split('-')[0], known['line']))
