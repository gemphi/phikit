"""A dress made as one piece of its parts (a look table's `sewn`, `hung` and `laid` rows): a skirt
sewn to the bodice it hangs from, a tier hung from the skirt over it - and every two wraps of
a look checked for crossing each other.

A bodice is a sheath (sheath.py): her own skin, set off by its thickness. A skirt is a wrap
(wrap.py): the outline round all of her at each height, set off by its own measure, waved if
it is waved. Where the two meet they never agreed, and the skirt's top stood out round her
waist as a shelf with the bodice sunk inside it - measured at rest, 7 December 2026: 3 to 8 mm
round the gold gown, 5 to 22 mm round the Seville skirt (the outline spans the hollows either
side of her back), 17 to 24 mm round the ember skirt (waved right up to its top). A belt lying
over the join was cut through by it (the recruit's webbing).

Sewn, the wrap's top lies on her as the sheath does - her skin as it is, hollows and all, as
far off it as cloth over a shell is kept in any pose (settle.OVER), or just over the sheath
where that is thicker - and comes away to its own outline, flare and waves over a depth below
its top, as a skirt's gathers open out under its waist seam.

A tier under a skirt (a frill, a flounce, an under-frill) is a wrap of its own: made round
her knees, where she is narrow, it began far inside the skirt's hem, and two tiers waved to
different counts crossed - the scarlet dress's white under-frill came through its red frill in
slivers (the client, 7 December 2026: the bottom of the dress scruffy, top and bottom to align).
Hung, a tier lies just inside what it hangs from wherever the two overlap, leaves it at its hem,
and only from there flares by its own slope, its waves growing from nothing at the hem to
their depth at its foot; and it bends as that hem does, with the hem's own weights.

    sewn  wrap  sheath  deep  [bridged]
        the wrap's top on the sheath; its own shape again `deep` metres below its top.
        `bridged`: a seam round both her legs (a frill at a romper's hem) runs straight
        across the gap between them, as cloth does - taken onto her skin point by point it
        dipped into the gap, a notch at its front (the floral frill, 7 December 2026).
    hung  wrap  onto
        the wrap hung inside the wrap `onto` (rows in the order they hang: a tier before the
        tier hung from it).
    laid  wrap  onto  lift
        the wrap laid over the wrap `onto` (an over-skirt, a veil): just outside it at its
        top, `lift` metres off it at its foot, its shape the other's all the way - made on
        its own, to its own waves, it crossed the skirt under it (the lily's petals by 34 mm,
        the ember's haze showing only in patches).

lady.readied calls `worn` before she is dressed: wrap.build from then on sews and hangs what
it builds, and says which wraps cross (`cross:` lines; none when a look is clean).
"""
import math

from mathutils import Vector
from mathutils.bvhtree import BVHTree

import settle
import sheath
import table
import wrap

EASE = 0.001  # metres a sewn wrap lies off the sheath it is sewn to
FAR = 1.0     # metres out from her middle that her skin is looked for from
TUCK = 0.004  # metres a hung wrap lies inside what it hangs from
CLEAR = 0.002  # metres two wraps keep apart, or they are said to cross
NEAR = 8       # tries at moving a wrap's point out until nothing of her is nearer than cloth lies

whole = None  # wrap.build as it was, once `worn`


def ringed(thing):
    """A wrap's points, ring above ring from its foot (as wrap.shaped lays them)."""
    points = thing.data.vertices
    return [[points[ring * wrap.ROUND + k] for k in range(wrap.ROUND)] for ring in range(len(points) // wrap.ROUND)]


def middle_of(thing):
    """The middle line a wrap as built is made round: its first point lies straight out from it."""
    return Vector((0.0, thing.data.vertices[0].co.y))


def out_of(point, middle):
    return math.hypot(point.x - middle.x, point.y - middle.y)


def at_height(rings, k, z):
    """Where a wrap's k-th line stands at a height (its nearest ring's, past its ends)."""
    low, step = rings[0][0].co.z, rings[1][0].co.z - rings[0][0].co.z
    at = min(max((z - low) / step, 0.0), len(rings) - 1.0)
    under = min(int(at), len(rings) - 2)
    return rings[under][k].co.lerp(rings[under + 1][k].co, at - under)


def outline(places):
    """The line drawn tight round places (across, along): its corners in turn."""
    places = sorted(set(places))
    turn = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    halves = []
    for run in (places, places[::-1]):
        half = []
        for place in run:
            while len(half) >= 2 and turn(half[-2], half[-1], place) <= 0.0:
                half.pop()
            half.append(place)
        halves.append(half[:-1])
    return halves[0] + halves[1]


def reach(corners, middle, way):
    """How far out from the middle, along a way, an outline lies."""
    far = 0.0
    for a, b in zip(corners, corners[1:] + corners[:1]):
        ax, ay, ex, ey = a[0] - middle.x, a[1] - middle.y, b[0] - a[0], b[1] - a[1]
        det = ex * way.y - ey * way.x
        if abs(det) < 1e-12:
            continue
        out, along = (ex * ay - ey * ax) / det, (way.x * ay - way.y * ax) / det
        far = max(far, out) if 0.0 <= along <= 1.0 else far
    return far


def taken_in(thing, middle, skin, off, deep, bridged=False):
    """A wrap's top brought in onto her skin, `off` out from it, easing back to its own shape
    `deep` under its top: each point moved along its own line from the wrap's middle, never
    outward. `bridged`: ring by ring, no further in than the line drawn tight round the ring's
    places on her - straight across a gap between her legs. The most a point moved, metres."""
    top = max(v.co.z for v in thing.data.vertices)
    most = 0.0
    for ring in ringed(thing) if bridged else [thing.data.vertices]:
        found = []
        for v in ring:
            share = (v.co.z - (top - deep)) / deep
            own = out_of(v.co, middle)
            if share <= 0.0 or own < 1e-6:
                continue
            way = Vector((v.co.x - middle.x, v.co.y - middle.y)) / own
            _, _, _, far = skin.ray_cast(Vector((middle.x + way.x * FAR, middle.y + way.y * FAR, v.co.z)), Vector((-way.x, -way.y, 0.0)), FAR)
            found.append((v, share, own, way, None if far is None else FAR - far + off))
        on_her = [(middle.x + way.x * to, middle.y + way.y * to) for _, _, _, way, to in found if to is not None]
        corners = outline(on_her) if bridged and len(on_her) >= 3 else []
        for v, share, own, way, to in found:
            to = max(to or 0.0, reach(corners, middle, way)) if corners else to
            if to is None:
                continue
            ease = share * share * (3.0 - 2.0 * share)
            to = own + ease * (min(to, own) - own)
            most = max(most, own - to)
            v.co.x, v.co.y = middle.x + way.x * to, middle.y + way.y * to
    thing.data.update()
    return most


def kept_off(thing, middle, skin, off):
    """A wrap kept off her as she rests: each point of it nearer her skin than `off`, or
    inside her (a deep wave's trough at her hips), brought out along its own line to `off`
    from her. How many points were brought out, and the furthest, metres."""
    count, most = 0, 0.0
    for v in thing.data.vertices:
        own = out_of(v.co, middle)
        if own < 1e-6:
            continue
        way = Vector((v.co.x - middle.x, v.co.y - middle.y)) / own
        _, _, _, far = skin.ray_cast(Vector((middle.x + way.x * FAR, middle.y + way.y * FAR, v.co.z)), Vector((-way.x, -way.y, 0.0)), FAR)
        to = own if far is None else max(own, FAR - far + off)
        # `off` along its own line is not `off` from her where her skin runs nearly along that
        # line (under her seat, between her legs): there it lay within a brief's 4 mm of her and
        # the brief came through it (lady.py check: the lily's petals, 14 triangles). So it is
        # moved out until nothing of her is nearer than `off`.
        for _ in range(NEAR):
            _, _, _, gap = skin.find_nearest(Vector((middle.x + way.x * to, middle.y + way.y * to, v.co.z)))
            if gap is None or gap >= off:
                break
            to += off - gap + EASE
        if to <= own:
            continue
        count, most = count + 1, max(most, to - own)
        v.co.x, v.co.y = middle.x + way.x * to, middle.y + way.y * to
    thing.data.update()
    return count, most


def hung(thing, onto, middle, design):
    """A wrap hung inside another: TUCK inside it wherever the two overlap, and from its hem
    down flaring by its own slope, its waves growing from nothing at the hem to their depth at
    its foot; bound as the hem is, line for line. How far under the hem it reaches, metres."""
    rings, over = ringed(thing), ringed(onto)
    hem, foot = over[0][0].co.z, rings[0][0].co.z
    deep, count = design['wave']
    for ring in rings:
        z = ring[0].co.z
        drop = max(hem - z, 0.0)
        for k, v in enumerate(ring):
            angle = 2 * math.pi * k / wrap.ROUND
            far = out_of(at_height(over, k, z), middle) - TUCK + design['slope'] * drop + deep * math.sin(count * angle) * drop / max(hem - foot, 1e-6)
            v.co.x, v.co.y = middle.x + far * math.cos(angle), middle.y + far * math.sin(angle)
    thing.data.update()
    bound_as(thing, onto)
    return hem - foot


def laid(thing, onto, middle, lift):
    """A wrap laid over another: TUCK outside it at its top, `lift` off it at its foot, the
    other's shape between; bound as the other is at each height."""
    rings, over = ringed(thing), ringed(onto)
    foot, top = rings[0][0].co.z, rings[-1][0].co.z
    for ring in rings:
        z = ring[0].co.z
        for k, v in enumerate(ring):
            angle = 2 * math.pi * k / wrap.ROUND
            far = out_of(at_height(over, k, z), middle) + TUCK + (lift - TUCK) * (top - z) / max(top - foot, 1e-6)
            v.co.x, v.co.y = middle.x + far * math.cos(angle), middle.y + far * math.sin(angle)
    thing.data.update()
    bound_as(thing, onto)


def bound_as(thing, onto):
    """A wrap bound as another is, line for line: each of its rings with the weights of the
    other's ring nearest its height (the other's hem, under it)."""
    rings, over = ringed(thing), ringed(onto)
    low, step = over[0][0].co.z, over[1][0].co.z - over[0][0].co.z
    names = {group.index: group.name for group in onto.vertex_groups}
    thing.vertex_groups.clear()
    held = {}
    for ring in rings:
        like = over[min(max(int(round((ring[0].co.z - low) / step)), 0), len(over) - 1)]
        for k, v in enumerate(ring):
            for one in like[k].groups:
                held.setdefault((names[one.group], round(one.weight, 4)), []).append(v.index)
    for (name, weight), indices in held.items():
        (thing.vertex_groups.get(name) or thing.vertex_groups.new(name=name)).add(indices, weight, 'REPLACE')


def crossed(a, b, middle):
    """Where two wraps overlap in height: how many places of one stand outside the other, how
    many inside, and how near the two come (metres; negative: through each other)."""
    rings, other = ringed(a), ringed(b)
    low, high = other[0][0].co.z, other[-1][0].co.z
    apart = [out_of(v.co, middle) - out_of(at_height(other, k, v.co.z), middle) for ring in rings if low <= ring[0].co.z <= high for k, v in enumerate(ring)]
    outside, inside = sum(d > 0 for d in apart), sum(d < 0 for d in apart)
    return outside, inside, (min(abs(d) for d in apart) if not (outside and inside) else -min(max(apart), -min(apart))) if apart else None


def build(scene, rig, body, look):
    """wrap.build, then each wrap the look's table says is sewn taken in onto its sheath and
    each it says is hung set inside what it hangs from; and what crosses said."""
    out = whole(scene, rig, body, look)
    if not out:
        return out
    rows = table.rows(look)
    middle = {name: middle_of(thing) for name, thing in out.items()}
    points, _, faces = sheath.rested(rig, body)
    skin = BVHTree.FromPolygons([tuple(p) for p in points], [tuple(face) for face in faces])
    thick = {name: design['thick'] for name, design in sheath.designs().items()}
    moved = set()
    for name, onto, deep, *how in table.of(rows, 'sewn'):
        off = max(thick[onto] + EASE, settle.OVER)
        most = taken_in(out[name], middle[name], skin, off, float(deep), 'bridged' in how)
        moved.add(name)
        print('sewn: %s onto %s, %.1f mm off her skin at its top, own shape %.0f mm under it; taken in %.1f mm at the most' % (name, onto, 1000 * off, 1000 * float(deep), 1000 * most), flush=True)
    # No wrap nearer her than cloth over her is kept in any pose (settle.OVER): what the
    # keepers would push out pose by pose, roughly, lies clear of her from the start.
    for name, thing in out.items():
        count, most = kept_off(thing, middle[name], skin, settle.OVER)
        if count:
            moved.add(name)
            print('clear: %s brought out of her at %d places, %.1f mm at the most' % (name, count, 1000 * most), flush=True)
    # What was reshaped bends with the skin nearest where it now lies (it was bound where
    # it was made: a top taken in 9 cm bent with her hips alone, and her bodice came through).
    for name in sorted(moved):
        out[name].vertex_groups.clear()
        wrap.bound(out[name], rig, body, points, [v.co.copy() for v in out[name].data.vertices])
    designs = wrap.designs(look)
    for name, onto in table.of(rows, 'hung'):
        middle[name] = middle[onto]
        shows = hung(out[name], out[onto], middle[name], designs[name])
        print('hung: %s inside %s, %.0f mm of it under the hem' % (name, onto, 1000 * shows), flush=True)
    for name, onto, lift in table.of(rows, 'laid'):
        middle[name] = middle[onto]
        laid(out[name], out[onto], middle[name], float(lift))
        print('laid: %s over %s, %.0f mm off it at its foot' % (name, onto, 1000 * float(lift)), flush=True)
    names = sorted(out)
    for a in names:
        for b in names:
            if a >= b:
                continue
            outside, inside, near = crossed(out[a], out[b], middle[a])
            if near is not None and near < CLEAR:
                print('cross: %s and %s, %d places outside, %d inside, %.1f mm through each other' % (a, b, outside, inside, -1000 * near), flush=True)
    return out


def worn():
    """wrap.build sews from now on (once: she may be dressed many times in one run)."""
    global whole
    if whole is None:
        whole, wrap.build = wrap.build, build
