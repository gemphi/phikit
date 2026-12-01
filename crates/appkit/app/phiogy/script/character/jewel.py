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
import hairdo
import table
NECK = 128
WRIST = 96
# Each generation of the jewellery: the table it is read from, and the prefix its parts take.
# A generation is added, never replaced (the user, 1 December 2026): the same piece can then
# stand in two generations at once and be pictured side by side, so whether the newer one is
# better is a thing you can see rather than a thing you are told. The first generation takes no
# prefix, so everything already built keeps the name it had.
GENERATIONS = (('jewel', ''), ('jewel-v2', 'v2-'))
# The spine from the chest to the head, low to high: a choker lies against the neck's bones, a
# long sautoir against the chest's, so a piece's height decides which one it hangs from.
SPINE = ('DEF-spine.002', 'DEF-spine.003', 'DEF-spine.004', 'DEF-spine.005')
# The bone a piece worn on a limb lies round, its `at` along it (0 its head, 1 its tail; below
# 0 runs on up the limb), and the mesh whose weights it takes.
LIMB = {'bracelet': 'DEF-forearm.L.001', 'anklet': 'DEF-shin.L.001'}
def here(which):
    """Whether a generation's table is there to be read."""
    return (table.DATA / ('%s.tsv' % which)).exists()
def designs(which='jewel'):
    """One table's pieces: name, kind (`necklace`, `bracelet` or `anklet`), style, measures."""
    out = []
    for name, kind, style, made in table.of(table.rows(which), 'jewel'):
        values = dict(one.split('=') for one in made.split())
        out.append((name, kind, style, {k: (float(v) if v[:1].isdigit() or v[:1] in '.-' else v) for k, v in values.items()}))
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
    takes its neighbours'."""
    n = len(radii)
    for i in range(n):
        if radii[i] is None:
            near = [radii[(i + d) % n] for d in range(-4, 5) if radii[(i + d) % n] is not None]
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
                case _:
                    raise ValueError(style)
            if m.get('clasp'):
                clasp(piece, these, ways, m)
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
