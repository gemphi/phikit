"""What the designer's shoe lacks of the client's drawing (data/character/pal-shoe.tsv; the
client's pictures of 4 Dec, kept in pal/reference/set-2 - the look only), made on the shoe as
she wears it, for one picture: built from the shoe and her foot as they stand, and taken away
after. Nothing is written into the designer's file.

- strap: a band over her instep from one side of the shoe's opening to the other (Mary Jane,
  strap pump), laid over her own skin; a buckle on its outer end, jewelled or plain.
- band: a twisted rope ringing the shaft of a boot, tilted (the scalloped boot's textured bands).
- segment: the boot's heel post reshaped into stacked discs (its segmented heel) - the shoe's
  own points moved, nothing added.
- cap: the toe in a second colour (the western boot's two-tone toe).
- zip: a metal line up the outer side of the shaft (the leather ankle boot).

Each foot is measured by its own bones: along it from the ankle to the ball of the foot, up it
toward the knee, and across it."""
import math

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import pal_tuck
import pal_wear
import table

SLAB = 0.004   # metres: how thick a slice of the shoe is taken to find its edge or its wall
ROUND = 48     # points round a rope's ring or along a strap
TUBE = 8       # points round a rope or a strap's section
REACH = 0.08   # metres: how far out from the instep's middle a strap's surface is looked for (no further: the other leg)


def told(kind):
    """The parts a client's shoe takes, by name: their measures (empty: none)."""
    rows = table.rows('pal-shoe')
    out = {}
    for part in ('strap', 'buckle', 'band', 'segment', 'cap', 'zip'):
        found = [cells for name, *cells in table.of(rows, part) if name == kind]
        if found:
            out[part] = found
    return out


def foot(rig, side):
    """A foot's frame as it stands: its ankle, the way along it, up it and across it."""
    def at(bone):
        return rig.matrix_world @ rig.pose.bones[bone].head
    ankle = at('DEF-foot.%s' % side)
    along = (at('DEF-toe.%s' % side) - ankle).normalized()
    shin = at('DEF-shin.%s' % side) - ankle
    up = (shin - along * shin.dot(along)).normalized()
    return {'side': side, 'ankle': ankle, 'along': along, 'up': up, 'across': along.cross(up), 'shin': shin.normalized(), 'tall': shin.length}


def shod(rig, shoes):
    """Each foot's shoe as it stands: its frame, the pieces of the shoe on it (a shoe is worn as
    a piece a bone; a piece is on the foot its middle is nearer), all their points, and the
    other foot's ankle."""
    feet = {side: foot(rig, side) for side in pal_tuck.SIDES}
    out = {side: (ft, [], [], feet['R' if side == 'L' else 'L']['ankle']) for side, ft in feet.items()}
    for shoe in shoes:
        points = pal_tuck.points(shoe, False)
        if not points:
            continue
        middle = sum(points, Vector()) / len(points)
        side = min(feet, key=lambda one: (feet[one]['ankle'] - middle).length)
        out[side][1].append(shoe)
        out[side][2].extend(points)
    return [one for one in out.values() if one[1]]


def surface(things):
    """What a strap is laid over, as it stands: her skin (its mask under the shoe set aside) and
    the shoe itself - a strap goes over whichever is outermost."""
    trees = []
    for thing in things:
        points = pal_tuck.points(thing, True)
        if points:
            trees.append(BVHTree.FromPolygons(points, [tuple(face.vertices) for face in thing.data.polygons]))
    return trees


def tube(held, path, radius, index, closed, twist=None):
    """A tube along a path: round, or (twist: strands and turns a metre) twisted as a rope."""
    rings, run = [], 0.0
    for k, p in enumerate(path):
        ahead = (path[(k + 1) % len(path)] - path[k - 1]) if closed or 0 < k < len(path) - 1 else (path[min(k + 1, len(path) - 1)] - path[max(k - 1, 0)])
        ahead.normalize()
        side = ahead.orthogonal().normalized()
        other = ahead.cross(side)
        run += (p - path[k - 1]).length if k else 0.0
        ring = []
        for j in range(TUBE):
            a = math.tau * j / TUBE
            r = radius * (1 + 0.28 * math.sin(twist[0] * a + math.tau * twist[1] * run)) if twist else radius
            ring.append(held.verts.new(p + (side * math.cos(a) + other * math.sin(a)) * r))
        rings.append(ring)
    pairs = list(zip(rings, rings[1:] + rings[:1])) if closed else list(zip(rings, rings[1:]))
    for a, b in pairs:
        for j in range(TUBE):
            held.faces.new((a[j], a[(j + 1) % TUBE], b[(j + 1) % TUBE], b[j])).material_index = index


def strap(held, ft, points, cells, trees, other):
    """The strap over her instep: from the shoe's edge on one side, over her skin, to the other;
    the end away from her other foot is the outer, where the buckle goes. Returns that end and
    the way out of it."""
    share, wide, thick, off = (float(cell) for cell in cells)
    t = [(p - ft['ankle']).dot(ft['along']) for p in points]
    at = min(t) + (max(t) - min(t)) * share
    slice_ = [p for p, one in zip(points, t) if abs(one - at) < SLAB]
    if not slice_:
        return None
    lift = [(p - ft['ankle']).dot(ft['up']) for p in slice_]
    middle = (min(lift) + max(lift)) / 2
    sides = {}  # each end where the shoe is widest on that side, over its middle height (an open pump's edge, a closed shoe's side)
    for p, h in zip(slice_, lift):
        if h < middle:
            continue
        x = (p - ft['ankle']).dot(ft['across'])
        key = x > 0
        if key not in sides or abs(x) > abs((sides[key] - ft['ankle']).dot(ft['across'])):
            sides[key] = p
    if len(sides) < 2:
        return None
    a, b = sides[False], sides[True]
    if (a - other).length > (b - other).length:
        a, b = b, a  # b: the outer end
    centre = (a + b) / 2 - ft['up'] * 0.015
    out = (b - centre).normalized()
    up = (ft['up'] - out * ft['up'].dot(out)).normalized()
    start = (a - centre).normalized()
    path = []
    for k in range(ROUND + 1):
        angle = math.pi * k / ROUND
        way = (start * math.cos(angle) + up * math.sin(angle)).normalized() if k < ROUND else out
        if 0 < k < ROUND and trees:
            # From outside in: the first surface met is the outermost, skin or shoe.
            hits = [tree.ray_cast(centre + way * REACH, -way, REACH)[0] for tree in trees]
            hits = [hit for hit in hits if hit is not None]
            reach = max((hit - centre).length for hit in hits) + off + thick / 2 if hits else (b - centre).length
        else:
            reach = (a - centre).length if k == 0 else (b - centre).length
        path.append(centre + way * max(reach, (a - centre).length * 0.6))
    rows = []
    for p in path:
        normal = (p - centre).normalized()
        rows.append([held.verts.new(p + ft['along'] * w * wide / 2 + normal * d * thick / 2) for w, d in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    for r0, r1 in zip(rows, rows[1:]):
        for j in range(4):
            held.faces.new((r0[j], r0[(j + 1) % 4], r1[(j + 1) % 4], r1[j])).material_index = 0
    return b, out


def buckle(held, end, out, ft, cells):
    """A buckle on the strap's outer end: a frame (and a jewel at its middle)."""
    half_w, half_h, bar, jewel = (float(cell) for cell in cells[:4])
    middle = end + out * (bar + 0.001) + ft['up'] * half_h * 0.6
    across, up = ft['along'], (ft['up'] - out * ft['up'].dot(out)).normalized()
    corners = [middle + across * x * half_w + up * y * half_h for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    tube(held, corners + [corners[0]], bar, 1, False)
    if jewel > 0:
        pal_wear.ball(held, middle + out * jewel * 0.5, (jewel, jewel, jewel), 2)


def band(held, ft, points, cells):
    """A rope ringing the shaft at a height, tilted front down."""
    share, tilt, radius, strands, turns = (float(cell) for cell in cells)
    t_up = [(p - ft['ankle']).dot(ft['shin']) for p in points]
    top = max(t_up)
    level = ft['ankle'] + ft['shin'] * top * share
    normal = (ft['shin'] * math.cos(math.radians(tilt)) - ft['along'] * math.sin(math.radians(tilt))).normalized()
    ring = [p for p in points if abs((p - level).dot(normal)) < SLAB]
    if len(ring) < 8:
        return
    centre = sum(ring, Vector()) / len(ring)
    first = (ft['along'] - normal * ft['along'].dot(normal)).normalized()
    second = normal.cross(first)
    reach = [0.0] * ROUND
    for p in ring:
        off = p - centre - normal * (p - centre).dot(normal)
        k = int((math.atan2(off.dot(second), off.dot(first)) % math.tau) / math.tau * ROUND) % ROUND
        reach[k] = max(reach[k], off.length)
    known = [k for k in range(ROUND) if reach[k] > 0]
    for k in range(ROUND):  # a gap in the slice takes its nearest neighbour's reach
        if reach[k] == 0:
            reach[k] = reach[min(known, key=lambda one: min(abs(one - k), ROUND - abs(one - k)))]
    smooth = [(reach[k - 1] + 2 * reach[k] + reach[(k + 1) % ROUND]) / 4 for k in range(ROUND)]
    path = [centre + (first * math.cos(math.tau * k / ROUND) + second * math.sin(math.tau * k / ROUND)) * (smooth[k] + radius * 0.6) for k in range(ROUND)]
    tube(held, path, radius, 0, True, (strands, turns))


def segmented(pieces, ft, cells):
    """The heel post reshaped into stacked discs: its points pulled in toward its own middle in
    grooves, so many up its height (the shoe's own points moved; nothing added)."""
    many, deep, widest = int(cells[0]), float(cells[1]), float(cells[2])  # widest: a share of the shoe's widest at its back
    verts = [(v, piece.matrix_world @ v.co, piece) for piece in pieces for v in piece.data.vertices]
    verts = [((piece.name, v), p) for v, p, piece in verts]
    back = {piece.name: piece.matrix_world.inverted() for piece in pieces}
    t = {v: (p - ft['ankle']).dot(ft['along']) for v, p in verts}
    tmin, tmax = min(t.values()), max(t.values())
    rear = [(v, p) for v, p in verts if t[v] < tmin + (tmax - tmin) * 0.32]
    height = {v: (p - ft['ankle']).dot(ft['up']) for v, p in rear}
    low = min(height.values())
    widest *= max((p - ft['ankle']).dot(ft['across']) for _, p in rear) - min((p - ft['ankle']).dot(ft['across']) for _, p in rear)
    post, top = [], low
    for step in range(60):  # up from its tip, while the shoe there is no wider than a heel
        h0, h1 = low + step * 0.004, low + (step + 1) * 0.004
        some = [(v, p) for v, p in rear if h0 <= height[v] < h1]
        if not some:
            continue
        spread = max((p - ft['ankle']).dot(ft['across']) for _, p in some) - min((p - ft['ankle']).dot(ft['across']) for _, p in some)
        if spread > widest:
            break
        post += some
        top = h1
    if not post or top - low < 0.02:
        return 0
    for (name, v), p in post:
        h = height[(name, v)]
        near = [q for u, q in post if abs(height[u] - h) < 0.004]
        middle = sum(near, Vector()) / len(near)
        middle += ft['up'] * (h - (middle - ft['ankle']).dot(ft['up']))
        groove = 0.5 - 0.5 * math.cos(math.tau * many * (h - low) / (top - low))
        v.co = back[name] @ (middle + (p - middle) * (1 - deep * groove))
    for piece in pieces:
        piece.data.update()
    return len(post)


def shell(held, points, faces, keep, off, index):
    """A thin shell over the shoe's own faces that `keep` holds (a second colour on it)."""
    made = {}
    for face in faces:
        corner = [points[k] for k in face]
        if not keep(corner):
            continue
        normal = (corner[1] - corner[0]).cross(corner[2] - corner[0]).normalized()
        ring = []
        for k in face:
            if k not in made:
                made[k] = held.verts.new(points[k] + normal * off)
            ring.append(made[k])
        if len(set(ring)) == len(ring):
            held.faces.new(ring).material_index = index


def cap(held, ft, piece, own, cells, whole):
    """The toe in a second colour: a shell over a piece's faces in the front of the whole shoe,
    above its sole."""
    share, _, off = float(cells[0]), cells[1], float(cells[2])
    if not own:
        return
    points = own
    t = [(p - ft['ankle']).dot(ft['along']) for p in whole]
    start = max(t) - (max(t) - min(t)) * share
    low = min((p - ft['ankle']).dot(ft['up']) for p in whole)
    shoe = piece
    shell(held, points, [tuple(face.vertices) for face in shoe.data.polygons],
          lambda corner: all((p - ft['ankle']).dot(ft['along']) > start for p in corner) and min((p - ft['ankle']).dot(ft['up']) for p in corner) > low + 0.006, off, 0)


def zip_(held, ft, points, other, cells):
    """A metal line up the outer side of the shaft, from the heel's top to the shaft's top."""
    wide, _, off = float(cells[0]), cells[1], float(cells[2])
    outer = ft['across'] if (ft['ankle'] + ft['across'] - other).length > (ft['ankle'] - ft['across'] - other).length else -ft['across']
    t_up = [(p - ft['ankle']).dot(ft['shin']) for p in points]
    top = max(t_up)
    path = []
    for k in range(24):
        h = top * (0.05 + 0.9 * k / 23)
        some = [p for p, one in zip(points, t_up) if abs(one - h) < SLAB]
        if some:
            p = max(some, key=lambda q: (q - ft['ankle']).dot(outer))
            path.append(p + outer * off)
    if len(path) > 2:
        tube(held, path, wide / 2, 0, False)


def worn(scene, rig, body, shoes, kind):
    """The parts of the client's shoe `kind` made on the shoes she now wears. Returns what was
    made (to take away after the picture) and what was done, said in words."""
    parts = told(kind)
    if not parts:
        return [], []
    made, said = [], []
    for ft, pieces, points, other in shod(rig, shoes):
        held = bmesh.new()
        looks = [pieces[0].active_material]
        if 'strap' in parts:
            end = strap(held, ft, points, parts['strap'][0], surface([body] + pieces), other)
            said.append('strap %s' % ('laid' if end else 'not found'))
            if end and 'buckle' in parts:
                cells = parts['buckle'][0]
                looks += [pal_wear.toned('pal-strap-metal', cells[4], 0.25), pal_wear.toned('pal-strap-jewel', cells[5] if cells[5] != '-' else cells[4], 0.05)]
                buckle(held, *end, ft, cells)
        for cells in parts.get('band', []):
            band(held, ft, points, cells)
        if 'band' in parts:
            said.append('%d bands' % len(parts['band']))
        if 'segment' in parts:
            said.append('heel %d points stacked' % segmented(pieces, ft, parts['segment'][0]))
        if 'cap' in parts:
            looks = [pal_wear.toned('pal-strap-cap', parts['cap'][0][1], 0.6)]
            for piece in pieces:
                cap(held, ft, piece, pal_tuck.points(piece, True), parts['cap'][0], points)
            said.append('toe cap')
        if 'zip' in parts:
            looks = [pal_wear.toned('pal-strap-zip', parts['zip'][0][1], 0.2)] if 'strap' not in parts else looks
            zip_(held, ft, points, other, parts['zip'][0])
            said.append('zip')
        if held.faces:
            made.append(pal_wear.placed(scene, 'pal-strap-%s' % ft['side'], held, looks))
        else:
            held.free()
    return made, said
