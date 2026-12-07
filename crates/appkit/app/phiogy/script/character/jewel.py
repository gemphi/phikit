"""Necklaces, bracelets and anklets built in code (`data/character/jewel.tsv`), from the runway
study the user sent on 1 December 2026 (eight looks: a choker of large balls set all over with
crystals; a crystal and pearl choker with a chunky crystal cuff; strands of blue stones at the
neck and wrists; a cluster collar and crystal cuffs set with blue-grey stones; a crystal collar
with a pendant; a choker of faceted crystal beads with a wide crystal cuff and a black band at
the forearm; a chunky chain set with crystals and cuffs of rows of blue and clear stones; a
collar with a crystal pendant and a wide cuff). A necklace is strung round the neck, a
bracelet round each wrist, an anklet round each ankle, each as beads, stones, chain links or a
solid band placed along a loop that lies on whatever is outermost there (skin, body, jacket or
dress), so it sits on the neck or on the collar of what is worn, never in it.
A necklace's loop is tilted, lower at the front (`front` z) than at the back (`back` z), as one
hangs; a bracelet's lies round the forearm's bone near the wrist (`at`, along it), an anklet's
round the shin's near the ankle. All are found by rays in from outside toward the neck's or
the limb's middle, their radii evened so a fold of cloth does not kink the string. Each point
takes the bone weights of the skin under it (brow.weighted: the head's skin for a necklace,
the body's for a bracelet or anklet), so it moves with the neck, the wrist or the ankle. A
bracelet or anklet is made for the left side and mirrored. Everything is in Blender's world
(z up, the front -y)."""
import math
import bpy
import bmesh
from mathutils import Vector
import brow
import earring
import gem
import glyph
import hairdo
import table
NECK = 128
WRIST = 96
# Each generation of the jewellery: the table it is read from, and the prefix its parts take.
# A generation is added, never replaced (the user, 1 December 2026): the same piece can then
# stand in two generations at once and be pictured side by side, so whether the newer one is
# better is a thing you can see rather than a thing you are told. The first generation takes no
# prefix, so everything already built keeps the name it had.
GENERATIONS = (('jewel', ''), ('jewel-v2', 'v2-'), ('jewel-v3', 'v3-'), ('jewel-v4', 'v4-'),
               ('jewel-v5', 'v5-'), ('jewel-v6', 'v6-'), ('jewel-v7', 'v7-'), ('jewel-v8', 'v8-'))
# The spine from the chest to the head, low to high: a choker lies against the neck's bones, a
# long sautoir against the chest's, so a piece's height decides which one it hangs from.
SPINE = ('DEF-spine.002', 'DEF-spine.003', 'DEF-spine.004', 'DEF-spine.005')
# The bone a piece worn on a limb lies round, its `at` along it (0 its head, 1 its tail; below
# 0 runs on up the limb), and the mesh whose weights it takes.
LIMB = {'bracelet': 'DEF-forearm.L.001', 'anklet': 'DEF-shin.L.001'}
def here(which):
    """Whether a generation's table is there to be read."""
    return (table.DATA / ('%s.tsv' % which)).exists()
# What a piece says is read letter for letter, never as a number. `charms=0123456789` is ten
# glyphs to cut; read as a number it came out 123456789.0, the leading nought lost and a full
# stop hung on the chain. (Found 1 December 2026, making a jewel for every character of the
# kit's own font; it had been so since the lettered pieces were first built, and it moves two
# pieces of the third generation: numeral-charm-collar and numeral-charm-bracelet.) `links` and
# `char`, the sixth generation's, are the same thing again: a chain of noughts is `links=0`.
SAID = ('word', 'charms', 'links', 'char')


def designs(which='jewel'):
    """One table's pieces: name, kind (`necklace`, `bracelet` or `anklet`), style, measures."""
    out = []
    for name, kind, style, made in table.of(table.rows(which), 'jewel'):
        values = dict(one.split('=') for one in made.split())
        out.append((name, kind, style,
                    {k: (v if k in SAID else (float(v) if v[:1].isdigit() or v[:1] in '.-' else v))
                     for k, v in values.items()}))
    return out
def generations():
    """Every generation's pieces, its prefix on each name, so the name is the part's own."""
    out = []
    for which, prefix in GENERATIONS:
        if here(which):
            out.extend((prefix + name, kind, style, m) for name, kind, style, m in designs(which))
    return out
def worn():
    """Who wears which, over every generation: a character's key to the pieces it wears."""
    out = {}
    for which, prefix in GENERATIONS:
        if not here(which):
            continue
        for key, name in table.of(table.rows(which), 'worn'):
            out.setdefault(key, []).append(prefix + name)
    return out
def outermost(surfaces, start, way, reach):
    """The first of the surfaces a ray meets, and how far along."""
    best = None
    for surface in surfaces:
        hit, _, _, dist = surface.ray_cast(start, way, reach)
        if hit is not None and (best is None or dist < best[1]):
            best = (hit, dist)
    return best
def evened(radii, times=4):
    """A loop's radii, each the mean of itself and its neighbours, `times` over; a missing one
    takes its neighbours'. Where a dozen rays in a row find nothing - the V of a low neckline
    leaves exactly that - the search widens until it does, rather than dividing by nothing."""
    n = len(radii)
    for i in range(n):
        if radii[i] is None:
            near = [radii[(i + d) % n] for d in range(-4, 5) if radii[(i + d) % n] is not None]
            for span in range(5, n // 2 + 1):
                if near:
                    break
                near = [radii[(i + d) % n] for d in range(-span, span + 1) if radii[(i + d) % n] is not None]
            if not near:
                raise ValueError('a loop that met nothing at all: nothing to hang a piece on')
            radii[i] = sum(near) / len(near)
    for _ in range(times):
        radii = [(radii[i - 1] + 2 * radii[i] + radii[(i + 1) % n]) / 4 for i in range(n)]
    return radii
def without_arms(radii, times=1.6):
    """A loop's radii with the far ones dropped (None). Down at the chest, where a sautoir
    hangs, a ray out to the side meets the arm long before it leaves the body, and that one
    reading would swing the whole string out around it; anything more than `times` the middle
    reading is not the torso. Only a piece that names its own `reach` is read this way: round
    the neck the front and the side differ by more than this already, with no arm in sight."""
    seen = sorted(r for r in radii if r is not None)
    if not seen:
        return radii
    middle = seen[len(seen) // 2]
    return [None if r is not None and r > middle * times else r for r in radii]
def neck_loop(surfaces, rig, m):
    """A necklace's loop round the neck or, hanging lower, round the chest, front to front:
    points and, at each, the way out. `reach` is how far out the rays start, so a long piece
    looks only as far as the torso."""
    spine = [rig.data.bones[name] for name in SPINE]
    world = rig.matrix_world
    ends = [(world @ b.head_local, world @ b.tail_local) for b in spine]
    def axis(z):
        for h, t in ends:
            if h.z <= z <= t.z:
                return h + (t - h) * ((z - h.z) / (t.z - h.z))
        # Above the top or below the foot of the spine taken here: hold to the nearer end.
        return ends[-1][1] if z > ends[-1][1].z else ends[0][0]
    reach = m.get('reach', 0.25)
    centres, radii, ways = [], [], []
    for k in range(NECK):
        a = 2 * math.pi * k / NECK
        z = m['back'] + (m['front'] - m['back']) * (1 + math.cos(a)) / 2
        c = axis(z)
        c = Vector((0.0, c.y, z))
        d = Vector((math.sin(a), -math.cos(a), 0.0))
        found = outermost(surfaces, c + d * reach, -d, reach)
        centres.append(c)
        ways.append(d)
        radii.append(reach - found[1] if found else None)
    radii = evened(without_arms(radii) if 'reach' in m else radii)
    return [c + d * (r + m.get('gap', 0.0015)) for c, d, r in zip(centres, ways, radii)], ways
def limb_loop(surfaces, rig, m, kind):
    """A bracelet's or anklet's loop round the left limb: points, the way out at each, and the
    way along the limb. It starts at the front (-y)."""
    bone = rig.data.bones[LIMB[kind]]
    world = rig.matrix_world
    h, t = world @ bone.head_local, world @ bone.tail_local
    along = (t - h).normalized()
    c = h + (t - h) * m['at']
    # Across a limb that lies level (an arm held out) up is a fine reference; across one that
    # stands (a shin), take the side instead. Either way the loop's start faces the front.
    u = along.cross(Vector((0.0, 0.0, 1.0)) if abs(along.z) < 0.7 else Vector((1.0, 0.0, 0.0))).normalized()
    v = along.cross(u).normalized()
    radii, ways = [], []
    for k in range(WRIST):
        a = 2 * math.pi * k / WRIST
        d = u * math.cos(a) + v * math.sin(a)
        found = outermost(surfaces, c + d * 0.12, -d, 0.12)
        ways.append(d)
        radii.append(0.12 - found[1] if found else None)
    radii = evened(radii)
    return [c + d * (r + m.get('gap', 0.002)) for d, r in zip(ways, radii)], ways, along
def spaced(loop, sizes, gap):
    """Where along a closed loop beads of the given radii (a radius for where along it, 0..1)
    sit, each touching the next but for `gap`: their centres and their places (0..1). The
    first is at the loop's start (the front, for a necklace); the last gap is shared out."""
    n = len(loop)
    lengths = [0.0]
    for i in range(n):
        lengths.append(lengths[-1] + (loop[(i + 1) % n] - loop[i]).length)
    total = lengths[-1]
    def at(s):
        s = s % total
        i = max(0, min(n - 1, next(k for k in range(n + 1) if lengths[k + 1] >= s) if s < total else n - 1))
        f = (s - lengths[i]) / max(1e-9, lengths[i + 1] - lengths[i])
        return loop[i].lerp(loop[(i + 1) % n], f)
    places, s = [], 0.0
    while True:
        r = sizes(s / total)
        nxt = s + r + gap + sizes(min(1.0, (s + 2 * r + gap) / total))
        places.append(s)
        if nxt + sizes(0.0) > total:
            break
        s = nxt
    # Share out what is left so the last bead meets the first as the others meet.
    spare = (total - places[-1]) - sizes(places[-1] / total) - sizes(0.0) - gap
    places = [p + spare * k / len(places) for k, p in enumerate(places)]
    return [at(p) for p in places], [p / total for p in places]
class Piece:
    """One piece being made: its points, faces, each face's look and smoothness, and each
    point's anchor (where its stone sits, to weight it by)."""
    def __init__(self):
        self.verts, self.faces, self.look, self.smooth, self.anchor = [], [], [], [], []
        self.here = Vector()
    def add(self, verts, faces, look, smooth=True, anchors=None):
        base = len(self.verts)
        self.verts.extend(verts)
        self.faces.extend(tuple(base + v for v in f) for f in faces)
        self.look.extend([look] * len(faces))
        self.smooth.extend([smooth] * len(faces))
        self.anchor.extend(anchors if anchors is not None else [self.here] * len(verts))
def frame(centre, out, along):
    """A stone's frame (gem.py: x across, y down, z out) at `centre`, facing `out`, its across
    along the string."""
    x = along.normalized()
    z = (out - x * out.dot(x)).normalized()
    y = z.cross(x)
    return lambda a, b, c: centre + x * a + y * b + z * c
def tangent(points, i):
    return points[(i + 1) % len(points)] - points[i - 1]
def bead(piece, c, r, look, m, seed):
    """One round bead: set all over with crystals (`pave`), cut in facets (`facet`, how finely),
    or smooth."""
    if look == 'pave':
        gem.pave(c, r, look, piece.add, seed=seed, level=int(m.get('level', 3)))
    elif m.get('facet'):
        gem.pave(c, r, look, piece.add, seed=seed, level=int(m['facet']))
    else:
        gem.ball(c, r, look, piece.add)
def strung(piece, loop, ways, m, kind, size, seed=0):
    """Beads and stones along a loop, each `size(place)` round, by the piece's style."""
    centres, places = spaced(loop, size, m.get('space', 0.0006))
    step = len(loop)
    for k, (c, t) in enumerate(zip(centres, places)):
        i = int(t * step) % step
        out, along = ways[i], tangent(loop, i)
        r = size(t)
        piece.here = c.copy()
        look = m['look'] if k % 2 == 0 or 'other' not in m else m['other']
        match kind:
            case 'bead':
                bead(piece, c, r, look, m, seed + k)
            case 'stone':
                shape = m.get('shape', 'round') if k % 2 == 0 or 'other_shape' not in m else m['other_shape']
                put = frame(c, out, along)
                (gem.faceted if look in ('crystal', 'pave') else gem.cabochon)(put, shape, 2 * r, 2 * r * m.get('tall', 1.0), r * 0.7, look, piece.add)
                gem.bezel(frame(c - out * r * 0.15, out, along), shape, 2 * r, 2 * r * m.get('tall', 1.0), r * 0.12, m.get('metal', 'silver'), piece.add)
    # The string they are on, where it shows between them.
    if m.get('wire', 0.0) > 0:
        piece.here = loop[0].copy()
        gem.world_tube([p - w * 0.0005 for p, w in zip(loop, ways)], m['wire'], m.get('metal', 'silver'), piece.add, closed=True, sides=6)
    return centres, places
def chained(piece, loop, ways, m, seed=0):
    """A chain of oval links along a loop, `link` long and `wide` across (their wire's middle),
    of wire `wire` round, each turned a quarter to the last as links hang. With `other`, every
    `every`-th link carries a bead or a stone of that look (`r` round) set on it."""
    a, b, rw = m['link'] / 2, m['wide'] / 2, m['wire']
    # Each link runs through the next: their middles are a link's inside length apart.
    centres, places = spaced(loop, lambda t: a - rw, 0.0)
    lift = b * 0.7 + rw
    step, every = len(loop), int(m.get('every', 0))
    metal = m.get('metal', 'silver')
    for k, (c, t) in enumerate(zip(centres, places)):
        i = int(t * step) % step
        out, along = ways[i], tangent(loop, i)
        put = frame(c + out * lift, out, along)
        piece.here = c.copy()
        sides = [2 * math.pi * j / 16 for j in range(16)]
        if k % 2 == 0:
            path = [(a * math.cos(s), b * math.sin(s), 0.0) for s in sides]
        else:
            path = [(a * math.cos(s), 0.0, b * math.sin(s)) for s in sides]
        gem.tube(put, path, rw, metal, piece.add, closed=True, sides=8)
        if every and 'other' in m and k % every == 0:
            r = m['r']
            look = m['other']
            if look in ('crystal', 'sapphire', 'slate') and m.get('shape'):
                stone = frame(c + out * (lift + rw), out, along)
                gem.faceted(stone, m['shape'], 2 * r, 2 * r * m.get('tall', 1.0), r * 0.7, look, piece.add)
                gem.bezel(stone, m['shape'], 2 * r, 2 * r * m.get('tall', 1.0), r * 0.12, metal, piece.add)
            else:
                bead(piece, c + out * (lift + r * 0.6), r, look, m, seed + k)
def banded(piece, loop, ways, along, m):
    """A solid band round a loop: `width` along the limb, `thick` out from what it lies on,
    rounded at its edges (a bangle, or the elastic band at a glove's top)."""
    w, th, sides = m['width'], m['thick'], 12
    verts, anchors, n = [], [], len(loop)
    for p, d in zip(loop, ways):
        # The way along the limb, square to the way out here.
        x = (along - d * along.dot(d)).normalized()
        for s in range(sides):
            angle = 2 * math.pi * s / sides
            verts.append(p + x * (w / 2 * math.cos(angle)) + d * (th / 2 * math.sin(angle) + th / 2))
            anchors.append(p.copy())
    faces = [(i * sides + s, i * sides + (s + 1) % sides, ((i + 1) % n) * sides + (s + 1) % sides, ((i + 1) % n) * sides + s)
             for i in range(n) for s in range(sides)]
    piece.add(verts, faces, m['look'], True, anchors)
def upright(centre, out, along):
    """A frame at a point on a loop for something that stands upright and faces out: `a` along
    the string, `b` up, `c` out. `frame` above turns a stone to the string instead, which is
    right for a stone and wrong for a letter, which has a top.

    Up is taken from the string, not from the world: round a neck the two agree, but round a
    wrist the string's own run is vertical, so world up says nothing and a letter laid by it
    comes out lying on its side. `out` crossed into the run is up along the string's own
    surface - the way a nameplate bracelet's letters stand - and, being a right-handed frame
    wherever the loop runs, it also keeps the word from reading back to front."""
    x = along.normalized()
    z = (out - x * out.dot(x)).normalized()
    y = z.cross(x)
    return lambda a, b, c: centre + x * a + y * b + z * c
def reading(loop, ways, i):
    """Which way round the loop a word should run, +1 or -1. `upright` above is right-handed
    wherever the loop runs, which is what keeps a word from reading back to front, and that
    leaves only the run's direction free - so the run is what decides which way the letters'
    tops point. The loop round an ankle winds the opposite way to the one round a neck, so a
    word laid the same way round both comes out upright on one and upside down on the other."""
    x = tangent(loop, i).normalized()
    z = (ways[i] - x * ways[i].dot(x)).normalized()
    up = z.cross(x)
    if abs(up.z) > 0.3:
        return 1 if up.z > 0 else -1
    # Level: round a wrist, where up along the string lies along the arm and world up says
    # nothing. Let the tops point away from the body's middle, so both wrists read alike.
    side = 1.0 if loop[i].x >= 0 else -1.0
    return 1 if up.x * side > 0 else -1
def along_loop(loop):
    """A closed loop's length, and where a distance along it from its start falls."""
    n = len(loop)
    lengths = [0.0]
    for i in range(n):
        lengths.append(lengths[-1] + (loop[(i + 1) % n] - loop[i]).length)
    total = lengths[-1]
    def at(s):
        s = s % total
        i = max(0, min(n - 1, next((k for k in range(n) if lengths[k + 1] >= s), n - 1)))
        f = (s - lengths[i]) / max(1e-9, lengths[i + 1] - lengths[i])
        return loop[i].lerp(loop[(i + 1) % n], f), i
    return total, at
def wired(piece, loop, ways, m):
    """The string itself, where a piece asks for one: letters and charms hang on a chain, and
    nothing else in those styles would draw it."""
    if m.get('wire', 0.0) > 0:
        piece.here = loop[0].copy()
        gem.world_tube([p - w * 0.0005 for p, w in zip(loop, ways)], m['wire'],
                       m.get('metal', 'silver'), piece.add, closed=True, sides=6)
def string_out(m):
    """How far the string itself stands out of the line its points lie on: a bead or a stone
    its radius, the largest bead of a graduated string, a plain wire its own. A letter laid
    along such a string has to clear it, or the string swallows the letter."""
    return m.get('r', m.get('large', m.get('wire', 0.0)))
def lettered(piece, loop, ways, m, which='word'):
    """A word of the kit's own Phi-Pill font laid along the string, standing upright and facing
    out: `word` the letters, `height` the font's size, `track` the gap between them. Each
    letter is weighted where it stands, so it rides the neck.

    The letters sit on the outside of the string, not on its line: a word riding a choker of
    3.6 mm pearls has to stand clear of the pearls. `stand` says how far out the letters'
    middle goes, the string's own thickness and half the letter's depth where unsaid.

    `turn` is where round the string the word sits, a fraction of the way round from the
    string's own start, which is the front. The word runs along the string, so where it sits
    decides which way it reads: at the front of a neck the string runs across the body and the
    word reads across it, but at the front of a wrist the string runs straight down, and a word
    there reads downwards with every letter on its side. A nameplate bracelet is worn a quarter
    turn further round, on top of the wrist, where the string runs front to back - so `turn`
    0.75 lays the word along the arm, to be read looking down at it."""
    word = str(m[which])
    height, track = m.get('height', 0.014), m.get('track', 0.0014)
    depth, look = m.get('depth', 0.0014), m.get(which + '_look', m['look'])
    stand = m.get('stand', string_out(m) + depth / 2)
    widths = [glyph.width(c, height) for c in word]
    total, at = along_loop(loop)
    turn = total * m.get('turn', 0.0)
    way = reading(loop, ways, at(turn)[1])
    run = sum(widths) + track * (len(word) - 1)
    s = -run / 2
    for c, w in zip(word, widths):
        points, faces, _, _ = glyph.shaped(c, height, depth)
        centre, i = at(turn + way * (s + w / 2))
        if points:
            put = upright(centre, ways[i], tangent(loop, i) * way)
            piece.here = centre.copy()
            piece.add([put(p[0], p[1], p[2] + stand) for p in points], faces, look, False)
        s += w + track
def charmed(piece, loop, ways, m, surfaces=None):
    """Letters of the Phi-Pill font hung from the string as charms, each on its own link, the
    word repeated round it: `charms` the letters, `height` the font's size, `every` how far
    apart they hang, `span` how far round the string they run (all the way where unsaid) and
    `turn` where that run is centred, as `lettered` above.

    A charm hangs off the outside of the string and comes to rest against whatever is under it,
    the link stretching to reach: a charm on the top of a wrist cannot hang straight down,
    because the arm is in the way, and one on a long sautoir would hang into the jacket."""
    word = str(m['charms'])
    height, depth = m.get('height', 0.011), m.get('depth', 0.0012)
    look, metal = m.get('charms_look', m['look']), m.get('metal', 'silver')
    gap, every = m.get('gap', 0.0015), m.get('every', 0.016)
    total, at = along_loop(loop)
    turn = total * m.get('turn', 0.0)
    span = total * min(1.0, m.get('span', 1.0))
    count = max(1, int(span / every))
    down, thick, ring_r = Vector((0.0, 0.0, -1.0)), string_out(m), height * 0.16
    for k in range(count):
        c = word[k % len(word)]
        points, faces, _, tall = glyph.shaped(c, height, depth)
        if not points:
            continue
        hang, i = at(turn + (k - count / 2 + 0.5) * every)
        out, along = ways[i], tangent(loop, i) * reading(loop, ways, i)
        top = hang + out * thick
        centre = top + down * (ring_r * 2.0 + tall / 2)
        if surfaces is not None:
            centre = laid(surfaces, centre, out, gap + depth / 2)
        piece.here = hang.copy()
        gem.world_tube([top + down * (ring_r * 0.2), centre - down * (tall / 2 + ring_r * 0.2)],
                       height * 0.035, metal, piece.add, sides=6)
        put = upright(centre, out, along)
        piece.here = centre.copy()
        piece.add([put(*p) for p in points], faces, look, False)
def ribbon(put, path, wide, thick, look, add):
    """A flat strip swept along a path drawn in a plane: `wide` across the strip, in the plane,
    and `thick` out of it, so the strip's broad face is the face you see - a strip cut from
    sheet and bent in its own plane, which is what a hand-made piece is. `path` its (across,
    down) points, closed."""
    n = len(path)
    verts, faces = [], []
    for i in range(n):
        ahead, behind = path[(i + 1) % n], path[i - 1]
        way = Vector((ahead[0] - behind[0], ahead[1] - behind[1], 0.0))
        way = way.normalized() if way.length > 1e-9 else Vector((1.0, 0.0, 0.0))
        side = Vector((-way.y, way.x, 0.0))
        for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            verts.append(put(path[i][0] + side.x * s * wide / 2,
                             path[i][1] + side.y * s * wide / 2,
                             t * thick / 2))
    for i in range(n):
        j = (i + 1) % n
        for k in range(4):
            faces.append((i * 4 + k, i * 4 + (k + 1) % 4, j * 4 + (k + 1) % 4, j * 4 + k))
    add(verts, faces, look, False)


def eight(piece, loop, ways, m):
    """The figure of eight of the maker's own piece, the copper one in the photograph (2 December
    2026): two loops of unequal size, the smaller above the crossing and the larger below, drawn
    as one strip of flat metal and hung at the front of the string.

    `small_loop` and `big_loop` are the two loops' radii, `band` the strip's width and `thick`
    its metal. The strip is bent in its own plane, so what you see is its full width at every
    point, as in the photograph; a round wire would read as a wire bent twice and nothing else."""
    small, big = m.get('small_loop', 0.008), m.get('big_loop', 0.013)
    wide, thick = m.get('band', 0.0026), m.get('thick', 0.0011)
    steps = int(m.get('steps', 48))
    top, out, along = loop[0], ways[0], tangent(loop, 0)
    ring_r = m.get('ring', 0.0022)
    # The crossing sits a link and the small loop below the string, so the whole of it hangs
    # clear: the small loop is what the link holds.
    hang = top + Vector((0.0, 0.0, -(ring_r * 2 + 2 * small)))
    put = upright(hang, out, along)
    piece.here = hang.copy()
    gem.world_tube([top + out * string_out(m), put(0.0, 2 * small - ring_r * 0.5, 0.0)],
                   m.get('wire', 0.0006), m.get('metal', 'copper'), piece.add, sides=6)
    path = []
    for k in range(steps):
        t = 2 * math.pi * k / steps
        path.append((small * math.sin(t), small * (1 - math.cos(t))))
    for k in range(steps):
        t = 2 * math.pi * k / steps
        path.append((-big * math.sin(t), -big * (1 - math.cos(t))))
    ribbon(put, path, wide, thick, m['look'], piece.add)


def rolled(put, roll, stand):
    """A frame for a character laid as a link of a chain: its own points - `x` across, `y` up,
    `z` out of its face - in the frame of a point on the string (`upright` above: `a` along the
    run, `b` up, `c` out), rolled `roll` about the run.

    `stand` leaves the character standing, its own up along the string's up, so a chain of them
    reads as a word; without it the character is turned a quarter in its own plane, so its
    height runs along the chain, which is how a link lies and how an S-link chain is made.
    Either way the turn is a turn and not a reflection, so no character comes out back to
    front - which `lettered` above had to be careful of for the same reason."""
    c, s = math.cos(roll), math.sin(roll)
    if stand:
        return lambda x, y, z: put(x, y * c - z * s, y * s + z * c)
    return lambda x, y, z: put(-y, x * c - z * s, x * s + z * c)
def linked(piece, loop, ways, m):
    """A chain whose links are the characters of the kit's own font, each threaded through the
    one before it: `links` the characters, read letter for letter and repeated round the
    string, `tall` how tall a link stands and `bite` how far into its neighbour it reaches.

    The font draws the chain, which is the whole of this generation (the user, 2 December 2026):
    an 0 makes a round link, an S the hook of an S-link chain, an 8 a double one, an & a link no
    chain has ever had - and a character with no eye to thread cannot be a link at all, which is
    a rule read off the font rather than one laid on it. The fourth generation hung a letter off
    a chain the font had no part in; here there is no chain but the letters.

    A link is either wire swept along the character's outline (`wire` its radius), so the chain
    is the character drawn in metal and the next link goes through the whole of it, or the
    character cut from sheet (`plate` its thickness), so the link is the letter itself and the
    next one goes through its eye. `rails` sweeps the eyes as well, for open work.

    Every other link is rolled a quarter turn (`turn`, degrees), as the links of a chain hang;
    with `spin` the roll goes on the same way and the chain winds as it runs. A link stands
    `lift` off the string's own line, because a link rolled square to the body would otherwise
    have half of itself inside the neck.

    How many links there are is what the string's length allows: the pattern is laid round a
    whole number of times and the characters are sized to fill it, so the chain always closes
    and `tall` comes out within a few per cent of what was asked."""
    chars = str(m.get('links', '0'))
    tall, bite = m.get('tall', 0.015), m.get('bite', 0.26)
    stand, spin = m.get('stand', 0.0) >= 1, m.get('spin', 0.0) >= 1
    turn = math.radians(m.get('turn', 90.0))
    steps, sides = int(m.get('steps', 48)), int(m.get('sides', 6))
    depth, wire = m.get('plate', 0.0), m.get('wire', 0.0009)
    total, at = along_loop(loop)
    run = lambda char, high: glyph.sized(char, high, 8)[1 if stand else 2]
    cycle = sum(run(char, tall) for char in chars)
    if cycle < 1e-9:
        return
    times = max(1, round(total / (cycle * (1 - bite))))
    tall = tall * total / (cycle * (1 - bite) * times)
    place = 0.0
    for k in range(times * len(chars)):
        char = chars[k % len(chars)]
        loops, wide, high = glyph.sized(char, tall, steps)
        mine = wide if stand else high
        if loops:
            centre, i = at(place)
            out = ways[i]
            along = tangent(loop, i) * reading(loop, ways, i)
            across = high if stand else wide
            lift = m.get('lift', across * 0.38)
            put = rolled(upright(centre + out * lift, out, along),
                         roll_at(k, turn, spin), stand)
            look = m['look'] if k % 2 == 0 or 'other' not in m else m['other']
            piece.here = centre.copy()
            if depth > 0:
                points, faces, _, _ = glyph.solid(char, tall, depth)
                piece.add([put(*p) for p in points], faces, look, False)
            else:
                for pts, hole in loops:
                    if hole and not m.get('rails'):
                        continue
                    gem.tube(put, [(x, y, 0.0) for x, y in pts], wire * (0.8 if hole else 1.0),
                             look, piece.add, closed=True, sides=sides)
        ahead = chars[(k + 1) % len(chars)]
        place += (mine + run(ahead, tall)) / 2 * (1 - bite)
def roll_at(k, turn, spin):
    """How far round the run a link is rolled: every other one a quarter turn, as links hang,
    or - with `spin` - one more turn than the last, so the chain winds as it goes."""
    return k * turn if spin else (k % 2) * turn
def railed(piece, loop, ways, m, surfaces=None):
    """One character of the kit's own font drawn in wire and hung at the front of the string:
    every loop of its outline swept, the eye as well as the edge, so what hangs is the letter in
    open work rather than the letter as a plate. `char` the character, `tall` how tall it
    stands, `rail` its wire, `drop` how far below the string its top hangs, `wire` the string's
    own. The eye is swept in a finer wire than the edge, as an open-work piece is made.

    What hangs comes to rest on whatever is under it (`laid` above), as a charm does. The
    string lies on the neck, and the chest below it stands further forward than the neck does:
    a pendant hung straight down off the string's own line goes into the body, which is what
    the first picture of this showed - a 42 mm letter with only its top arc above the skin.

    Or a whole word (`word`, with `track` the gap between its letters): the same open work,
    letter beside letter, all standing on one line. `glyph.sized` centres a character on its
    own box, so a lower-case letter is shorter than a cap and would float if it were left
    there; each is set on the word's baseline instead, which is what makes a word a word."""
    word = str(m.get('word', ''))
    tall, rail = m.get('tall', 0.034), m.get('rail', 0.0011)
    steps, sides = int(m.get('steps', 64)), int(m.get('sides', 6))
    if word:
        track = m.get('track', tall * 0.10)
        letters = [(c,) + glyph.sized(c, tall, steps) for c in word]
        wide = sum(one[2] for one in letters) + track * (len(letters) - 1)
        loops, high = [], tall
    else:
        char = str(m.get('char', '0'))
        loops, wide, high = glyph.sized(char, tall, steps)
        letters = None
    if not loops and not letters:
        return
    ring_r = m.get('ring', 0.0022)
    top, out, along = loop[0], ways[0], tangent(loop, 0)
    hang = top + Vector((0.0, 0.0, -(ring_r * 2 + high / 2 + m.get('drop', 0.0))))
    if surfaces is not None:
        # A pendant does not lie against a chest that swells under it: it stands off the
        # furthest of what is behind it, taken at its top, its middle and its foot, the way one
        # hangs on a cord. Laying its middle alone leaves its foot inside the body, which is
        # what the second picture of this showed - an arch, with the bottom of the nought gone.
        stand = 0.0
        for dz in (high / 2, 0.0, -high / 2):
            at = hang + Vector((0.0, 0.0, dz))
            far = laid(surfaces, at, out, m.get('gap', 0.0015) + rail)
            stand = max(stand, (far - at).dot(out))
        hang = hang + out * stand
    put = upright(hang, out, along)
    piece.here = hang.copy()
    gem.world_tube([top + out * string_out(m), put(0.0, high / 2 + ring_r * 0.3, 0.0)],
                   m.get('hang', 0.0006), m.get('metal', 'silver'), piece.add, sides=6)
    if letters is None:
        for pts, hole in loops:
            gem.tube(put, [(x, y, 0.0) for x, y in pts], rail * (0.72 if hole else 1.0),
                     m.get('rail_look', m['look']), piece.add, closed=True, sides=sides)
        return
    x = -wide / 2
    for char, mine, w, h in letters:
        up = (h - tall) / 2
        for pts, hole in mine:
            gem.tube(put, [(px + x + w / 2, py + up, 0.0) for px, py in pts],
                     rail * (0.72 if hole else 1.0), m.get('rail_look', m['look']),
                     piece.add, closed=True, sides=sides)
        x += w + track
def clasp(piece, loop, ways, m):
    """The toggle clasp the sketch draws at a necklace's front: a ring lying against the string
    with a bar through it, both of wire, `clasp` across."""
    w = m['clasp']
    metal = m.get('metal', 'silver')
    at, out, along = loop[0], ways[0], tangent(loop, 0)
    put = frame(at + out * (w * 0.35), out, along)
    piece.here = at.copy()
    ring = [(w / 2 * math.cos(2 * math.pi * k / 16), w / 2 * math.sin(2 * math.pi * k / 16), 0.0) for k in range(16)]
    gem.tube(put, ring, w * 0.11, metal, piece.add, closed=True, sides=8)
    # The bar, laid along the string through the ring, a little proud of it.
    gem.tube(put, [(-w * 0.72, 0.0, w * 0.16), (w * 0.72, 0.0, w * 0.16)], w * 0.1, metal, piece.add, sides=8)
def laid(surfaces, p, out, gap, reach=0.30):
    """A point brought out onto whatever is outermost under it, standing `gap` proud of it. A
    chain hanging down the chest follows a surface that curves away, so every point of it has
    to be found, not guessed from where it started."""
    start = p + out * reach
    found = outermost(surfaces, start, -out, reach)
    return start - out * (found[1] - gap) if found else p
def cascade(piece, at, out, m, surfaces, seed=0):
    """Chains of unequal length falling from a point, as the brooch's tiered cascade and the
    long drop earrings do: `fall` chains, the longest `cascade`, each hung with small beads
    (`bead_r`, `bead_look`) and spread `spread` across. Each lies on the garment under it."""
    metal, down = m.get('metal', 'silver'), Vector((0.0, 0.0, -1.0))
    count, longest, spread = int(m.get('fall', 5)), m['cascade'], m.get('spread', 0.012)
    r, gap = m.get('bead_r', 0.0012), m.get('gap', 0.002)
    across = out.cross(down).normalized()
    # Where they all hang from: a small cap, so a cascade worn on its own is pinned to
    # something rather than starting out of nothing.
    piece.here = at.copy()
    gem.ball(laid(surfaces, at, out, gap) + out * r, r * 1.6, metal, piece.add, rows=8, sides=12)
    for k in range(count):
        s = (k + 0.5) / count
        # Longest in the middle, shorter to either side, as a cascade is cut.
        length = longest * (0.45 + 0.55 * math.sin(math.pi * s))
        head = at + across * ((s - 0.5) * spread)
        steps = max(2, int(length / 0.004))
        path = [laid(surfaces, head + down * (length * i / steps), out, gap) for i in range(steps + 1)]
        piece.here = path[0].copy()
        gem.world_tube(path, m.get('wire', 0.0004), metal, piece.add, sides=6)
        # Beads strung down the chain, the last one at its tip, close-set as the sketch has them.
        beads = max(1, int(length / (r * 2.8)))
        for b in range(beads):
            where = path[min(steps, round(steps * (b + 1) / beads))]
            piece.here = where.copy()
            bead(piece, where + out * r * 0.5, r, m.get('bead_look', m['look']), m, seed + k * 20 + b)
def camellia(piece, at, out, m, surfaces):
    """The structured camellia brooch of the sketch: rings of petals round a tight middle, the
    outer ring widest and lying flattest, each ring turned half a petal from the last so they
    overlap as the flower's do. A petal is a shallow pear-shaped dome lying with its point in
    toward the middle, so the flower reads as a rosette and not as a heap."""
    rings, petals = int(m.get('rings', 4)), int(m.get('petals', 6))
    wide, metal = m['flower'], m.get('metal', 'silver')
    look = m.get('flower_look', m['look'])
    across = out.cross(Vector((0.0, 0.0, -1.0))).normalized()
    up = across.cross(out).normalized()
    for ring in range(rings):
        s = ring / max(1, rings - 1)
        # The outer ring (s = 0) is the widest and the flattest; the middle is tight and stands
        # proud. More petals stand in the outer rings, where there is room for them.
        count = max(3, round(petals * (1.0 - 0.35 * s)))
        r = wide / 2 * (1.0 - 0.72 * s) * 0.72
        pw = wide * (0.40 - 0.17 * s)
        stand = wide * (0.03 + 0.17 * s)
        for k in range(count):
            a = 2 * math.pi * (k + 0.5 * ring) / count
            radial = across * math.cos(a) + up * math.sin(a)
            centre = at + radial * r + out * stand
            # The petal cups a little toward the middle: its face tips out and inward.
            face = (out * (1.6 + s) + radial * (0.9 - 0.7 * s)).normalized()
            # `frame`'s across is the third argument, so the tangent here puts the pear's own
            # long axis along the radius: the petal points out of the flower, not round it.
            tangent_here = radial.cross(out).normalized()
            piece.here = centre.copy()
            gem.cabochon(frame(centre, face, tangent_here), 'pear-down', pw, pw * 1.3, pw * 0.16, look, piece.add)
    piece.here = at.copy()
    gem.ball(at + out * (wide * 0.21), wide * 0.075, m.get('heart_look', metal), piece.add)
    if m.get('cascade'):
        # Tucked under the petals, so the chains come out of the flower and not below it.
        cascade(piece, at - Vector((0.0, 0.0, wide * 0.34)), out, m, surfaces, seed=11)
def pendant(piece, loop, ways, m):
    """What hangs at a necklace's front: a cluster brooch set all over with crystals (its look
    `pendant_look`, its outline `pendant_shape`) and, under it, a cut stone (`drop_look`,
    `drop_shape`: a pear, its point up, unless named)."""
    top, out = loop[0], ways[0]
    down = Vector((0.0, 0.0, -1.0))
    put = lambda dy, dz=0.0: (lambda a, b, c: top + Vector((a, 0.0, 0.0)) + down * (dy + b) + out * (dz + c))
    w, h = m['pendant'], m['pendant'] * 1.1
    shape, metal = m.get('pendant_shape', 'cushion'), m.get('metal', 'silver')
    piece.here = top + down * (h / 2 + 0.004)
    gem.pave_dome(put(h / 2 + 0.004, 0.002), shape, w, h, w * 0.22, m.get('pendant_look', 'pave'), piece.add, seed=7)
    gem.bezel(put(h / 2 + 0.004, 0.0015), shape, w, h, 0.0006, metal, piece.add, n=32)
    pw, ph = m['drop'] * 0.72, m['drop']
    drop = m.get('drop_shape', 'pear')
    piece.here = top + down * (h + 0.006 + ph / 2)
    gem.world_tube([top + down * (h + 0.004) + out * 0.002, top + down * (h + 0.007) + out * 0.002], 0.0005, metal, piece.add)
    gem.faceted(put(h + 0.007 + ph / 2, 0.002), drop, pw, ph, pw * 0.5, m.get('drop_look', 'crystal'), piece.add, both=True)
    gem.bezel(put(h + 0.007 + ph / 2, 0.002), drop, pw, ph, 0.0005, metal, piece.add, n=32)
def fringe(piece, centres, loop, ways, places, m):
    """Small drops hanging from every other stone of a collar, longest at the front."""
    step = len(loop)
    for k, (c, t) in enumerate(zip(centres, places)):
        front = (1 + math.cos(2 * math.pi * t)) / 2
        if k % 2 or front < 0.35:
            continue
        out = ways[int(t * step) % step]
        length = m['fringe'] * (0.4 + 0.6 * front)
        tip = c + Vector((0.0, 0.0, -length)) + out * 0.001
        piece.here = c.copy()
        gem.world_tube([c, tip], 0.0004, m.get('metal', 'silver'), piece.add)
        piece.here = tip.copy()
        gem.ball(tip + Vector((0.0, 0.0, -m['fringe_r'])), m['fringe_r'], m.get('fringe_look', 'pearl'), piece.add, rows=8, sides=12)
def mirrored(loop, ways, along):
    """A left limb's loop as the right's."""
    flip = lambda p: Vector((-p.x, p.y, p.z))
    return [flip(p) for p in loop], [flip(w) for w in ways], flip(along)
def brooch_at(surfaces, rig, m):
    """Where a brooch is pinned and the way it faces: at the height `at` and `side` from the
    middle, lying on whatever is outermost there (the jacket, the dress or the skin), standing
    `gap` proud of it. The front is -y, so the ray starts out in front and looks back."""
    reach = m.get('reach', 0.30)
    out = Vector((0.0, -1.0, 0.0))
    start = Vector((m.get('side', 0.0), 0.0, m['at'])) + out * reach
    found = outermost(surfaces, start, -out, reach)
    at = start - out * (found[1] if found else reach - 0.06)
    return at + out * m.get('gap', 0.002), out
def made(style, kind, m, surfaces, rig, seed):
    """One piece by its style: a necklace round the neck or the chest (in `layers` strands, each
    `layer_drop` lower at the front than the last), a bracelet round both wrists, an anklet
    round both ankles (in `rows` side by side, `row_gap` apart), a brooch pinned at a point."""
    piece = Piece()
    if kind == 'brooch':
        at, out = brooch_at(surfaces, rig, m)
        piece.here = at.copy()
        if style == 'camellia':
            camellia(piece, at, out, m, surfaces)
        elif style == 'cascade':
            cascade(piece, at, out, m, surfaces, seed)
        else:
            raise ValueError(style)
        return piece
    if kind == 'necklace':
        loops = []
        for layer in range(int(m.get('layers', 1))):
            drop = layer * m.get('layer_drop', 0.0)
            loop, ways = neck_loop(surfaces, rig, dict(m, front=m['front'] - drop, back=m['back'] - drop * 0.3))
            loops.append((loop, ways, None))
    else:
        loop, ways, along = limb_loop(surfaces, rig, m, kind)
        loops = [(loop, ways, along), mirrored(loop, ways, along)]
    for n, (loop, ways, along) in enumerate(loops):
        rows = int(m.get('rows', 1))
        for row in range(rows):
            # Rows of a cuff stand side by side along the limb; a necklace has one a strand.
            if rows > 1:
                shift = (row - (rows - 1) / 2) * m['row_gap']
                arm = along if along is not None else (loop[1] - loop[0]).cross(ways[0]).normalized()
                these = [p + arm * shift for p in loop]
            else:
                these = loop
            s = seed + row * 100 + n * 1000
            match style:
                case 'graduated':
                    size = lambda t: m['small'] + (m['large'] - m['small']) * ((1 + math.cos(2 * math.pi * t)) / 2) ** 1.5
                    strung(piece, these, ways, m, 'bead', size, s)
                case 'beads':
                    strung(piece, these, ways, m, 'bead', lambda t: m['r'], s)
                case 'stones':
                    centres, places = strung(piece, these, ways, m, 'stone', lambda t: m['r'], s)
                    if m.get('fringe'):
                        fringe(piece, centres, these, ways, places, m)
                case 'chain':
                    chained(piece, these, ways, m, s)
                case 'band':
                    banded(piece, these, ways, along, m)
                case 'word':
                    wired(piece, these, ways, m)
                    lettered(piece, these, ways, m)
                case 'charms':
                    wired(piece, these, ways, m)
                    charmed(piece, these, ways, m, surfaces)
                case 'eight':
                    wired(piece, these, ways, m)
                    eight(piece, these, ways, m)
                case 'glyphchain':
                    linked(piece, these, ways, m)
                case 'glyphrail':
                    wired(piece, these, ways, m)
                    railed(piece, these, ways, m, surfaces)
                case _:
                    raise ValueError(style)
            if m.get('clasp'):
                clasp(piece, these, ways, m)
            # A word or a row of charms can ride any string, not only its own.
            if m.get('word') and style != 'word':
                lettered(piece, these, ways, m)
            if m.get('charms') and style != 'charms':
                charmed(piece, these, ways, m, surfaces)
        if kind == 'necklace' and m.get('pendant') and n == len(loops) - 1:
            pendant(piece, loop, ways, m)
    return piece
def looks():
    """The jewels' materials (earring.py's, shared)."""
    return earring.looks()
def build(scene, rig):
    """Every piece of the table, in the scene: the parts make.py takes, each of the `jewel`
    folder (file `jewel-<name>`)."""
    material = looks()
    surfaces = hairdo.trees(hairdo.CLEAR)
    parts = []
    for k, (name, kind, style, m) in enumerate(generations()):
        piece = made(style, kind, m, surfaces, rig, 3000 + 37 * k)
        used = sorted(set(piece.look))
        mesh = bpy.data.meshes.new('jewel_%s' % name.replace('-', '_'))
        mesh.from_pydata([tuple(v) for v in piece.verts], [], piece.faces)
        for look in used:
            mesh.materials.append(material[look])
        mesh.polygons.foreach_set('material_index', [used.index(look) for look in piece.look])
        mesh.polygons.foreach_set('use_smooth', piece.smooth)
        mesh.validate()
        held = bmesh.new()
        held.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(held, faces=held.faces)
        held.to_mesh(mesh)
        held.free()
        mesh.update()
        thing = bpy.data.objects.new(mesh.name, mesh)
        scene.collection.objects.link(thing)
        # The head's skin ends at the neck's foot; a wrist, an ankle or a chest is the body's.
        # A choker is the skin's; a sautoir hanging down the chest is the body's.
        head_skin = kind == 'necklace' and min(m.get('front', 9.0), m.get('back', 9.0)) > 1.44
        brow.weighted(thing, piece.anchor, bpy.data.objects['skin' if head_skin else 'body'])
        thing['folder'], thing['jewel'] = 'jewel', name
        parts.append({'folder': 'jewel', 'file': 'jewel-%s' % name, 'key': thing.name, 'level': '0', 'object': thing.name})
        print('jewel %-26s %-8s %7d points %7d faces' % (name, kind, len(piece.verts), len(piece.faces)))
    return parts
