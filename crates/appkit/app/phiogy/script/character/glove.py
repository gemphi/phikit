"""The clear gloves of the accessories sketch sheet (1 December 2026): the elbow-length clear
PVC glove with a beaded trim, and the wrist glove with an ornate cuff embellishment.

What a glove is here: a closed shell of clear plastic round the arm, measured off the arm
itself at rings up it so it follows it, from a station above the elbow (or at the wrist, for
the short one) down over the wrist; its top edge trimmed with rows of beads, and its back set
with an ornate plate, wrapped round the arm so it curves with it instead of floating off it.

It has no fingers. The sheet draws the hand through the plastic; the kit has nothing to put on
a hand with, and a tube stopping at the knuckles reads as a mitten, so the glove ends over the
wrist and the hand is left bare. That is the one thing on the sheet this does not give.

Everything here is in Blender's world (z up, the front -y). A glove is made for the left arm
and mirrored to the right, as the jewellery is.
"""
import math

import bpy
import bmesh
from mathutils import Vector

import brow
import gem
import hairdo
import jewel
import table

V1 = 'glove'
# The left arm, shoulder to wrist: the bones a glove is measured along, in order. A station is
# a fraction of the way along them, 0 the shoulder, 1 the wrist; over 1 runs on over the hand.
ARM = ('DEF-upper_arm.L', 'DEF-upper_arm.L.001', 'DEF-forearm.L', 'DEF-forearm.L.001')
ROUND = 48
STEP = 0.008
REACH = 0.12
# The plastics: colour (linear) and how solid (1.0 opaque), as hat.py's cloths are.
LOOKS = {'clear': ((0.94, 0.92, 0.90), 0.30), 'smoke': ((0.62, 0.62, 0.66), 0.38),
         'blush': ((0.93, 0.78, 0.80), 0.34), 'jet': ((0.07, 0.07, 0.08), 0.55),
         'milk': ((0.95, 0.95, 0.94), 0.55)}


def designs():
    """The table's gloves: name, kind, and its measures and looks."""
    out = []
    for name, kind, made in table.of(table.rows(V1), 'glove'):
        values = dict(one.split('=') for one in made.split())
        out.append((name, kind, {k: (float(v) if v[:1].isdigit() or v[:1] in '.-' else v) for k, v in values.items()}))
    return out


def worn():
    """Who wears which: a character's key to the glove it wears."""
    return dict(table.of(table.rows(V1), 'worn'))


def along(rig):
    """The left arm's line from the shoulder to the wrist: the bones' ends in the world, and
    how far along the arm each of them lies."""
    world = rig.matrix_world
    bones = [rig.data.bones[name] for name in ARM]
    points = [world @ bones[0].head_local] + [world @ b.tail_local for b in bones]
    lengths = [0.0]
    for a, b in zip(points, points[1:]):
        lengths.append(lengths[-1] + (b - a).length)
    return points, lengths


def station(points, lengths, s):
    """Where a station is in the world, and the way along the arm there. Past the wrist (s over
    1) it runs on along the last stretch, so a glove can reach over the hand."""
    want = s * lengths[-1]
    i = next((k for k in range(len(points) - 1) if lengths[k + 1] >= want), len(points) - 2)
    i = max(0, min(len(points) - 2, i))
    step = points[i + 1] - points[i]
    f = (want - lengths[i]) / max(1e-9, step.length)
    return points[i] + step * f, step.normalized()


def across(way):
    """The two ways across the arm at a station. The first faces the front, so an angle round
    the arm is read as the jewellery reads it: 0 at the front, 0.75 of the way round on top."""
    u = way.cross(Vector((0.0, 0.0, 1.0)) if abs(way.z) < 0.7 else Vector((1.0, 0.0, 0.0))).normalized()
    return u, way.cross(u).normalized()


def rings(surfaces, rig, m):
    """The glove's rings: at each station up the arm, where it stands, the way along, the two
    ways across, and the arm's radius at each of ROUND angles, held `gap` off the skin."""
    points, lengths = along(rig)
    top, foot = m.get('top', 0.40), m.get('foot', 1.02)
    steps = max(2, int(abs(foot - top) * lengths[-1] / STEP) + 1)
    gap = m.get('gap', 0.0016)
    out = []
    for j in range(steps):
        centre, way = station(points, lengths, top + (foot - top) * j / (steps - 1))
        u, v = across(way)
        radii = []
        for k in range(ROUND):
            a = 2 * math.pi * k / ROUND
            d = u * math.cos(a) + v * math.sin(a)
            found = jewel.outermost(surfaces, centre + d * REACH, -d, REACH)
            radii.append(REACH - found[1] if found else None)
        out.append((centre, way, u, v, [r + gap for r in jewel.evened(radii)]))
    return out


def radius(ring, a):
    """The glove's radius at an angle round one of its rings, between the two measured either
    side of it."""
    radii = ring[4]
    t = a / (2 * math.pi) * len(radii)
    i, f = int(t) % len(radii), t - math.floor(t)
    return radii[i] * (1 - f) + radii[(i + 1) % len(radii)] * f


def facing(ring, a):
    """The way out of the glove at an angle round one of its rings."""
    return ring[2] * math.cos(a) + ring[3] * math.sin(a)


def wrapped(ring, a0):
    """A place on the glove's outside, for gem.py to set a stone on: `x` along the arm, `y`
    round it (an arc length, so a plate keeps its shape), `z` out from the plastic."""
    centre, way, u, v, radii = ring
    r = radius(ring, a0)

    def point(x, y, z=0.0):
        a = a0 + y / max(1e-4, r)
        return centre + way * x + facing(ring, a) * (radius(ring, a) + z)
    return point


def sleeve(piece, laid, m):
    """The glove itself: a closed shell, its outside the rings measured off the arm and its
    inside `thick` within, so the plastic has an edge where it ends."""
    thick = m.get('thick', 0.0010)
    n, steps = ROUND, len(laid)
    verts, faces = [], []
    for centre, way, u, v, radii in laid:
        verts.extend(centre + (u * math.cos(2 * math.pi * k / n) + v * math.sin(2 * math.pi * k / n)) * radii[k] for k in range(n))
    for centre, way, u, v, radii in laid:
        verts.extend(centre + (u * math.cos(2 * math.pi * k / n) + v * math.sin(2 * math.pi * k / n)) * max(0.0006, radii[k] - thick) for k in range(n))
    inner = steps * n
    for j in range(steps - 1):
        for k in range(n):
            a, b = j * n + k, j * n + (k + 1) % n
            c, d = (j + 1) * n + (k + 1) % n, (j + 1) * n + k
            faces.append((a, b, c, d))
            faces.append((inner + d, inner + c, inner + b, inner + a))
    # Both ends left square: the plastic's own edge, which is what you see of a clear glove.
    for j, way in ((0, -1), (steps - 1, 1)):
        for k in range(n):
            a, b = j * n + k, j * n + (k + 1) % n
            quad = (a, b, inner + b, inner + a)
            faces.append(quad if way > 0 else quad[::-1])
    piece.add(verts, faces, 'pvc:%s' % m.get('look', 'clear'), True, verts)


def laid_on(piece):
    """A way of adding to a piece that anchors every point where it stands, for gem.py to use:
    a rib runs the length of the arm, and a piece weighted wholly to its middle tears off the
    sleeve as soon as the arm bends."""
    return lambda verts, faces, look, smooth=True: piece.add(verts, faces, look, smooth, verts)


def lattice(piece, laid, m):
    """The diamond quilting the sheet draws on the plastic: thin ribs running round the arm in
    two families, each the other's mirror, crossing in diamonds. They are also what tells a
    clear glove from a white tube, in a picture or on a body: a rib catches the light along its
    whole length, and the plastic between them reads as a surface rather than a silhouette.

    `twist` is how many turns a rib makes over the glove. Left out, it is worked out from the
    glove itself, so that a rib lies at 45 degrees and the diamonds come out square: the arm's
    length over its girth, which is a different number for a gauntlet and for a wrist glove."""
    ribs = max(3, int(m.get('ribs', 10)))
    rib = m.get('rib_r', 0.0007)
    look = 'pvc:%s' % m.get('look', 'clear')
    length = sum((laid[j + 1][0] - laid[j][0]).length for j in range(len(laid) - 1))
    girth = 2 * math.pi * sum(sum(one[4]) / len(one[4]) for one in laid) / len(laid)
    turns = m.get('twist') or length / max(1e-4, girth)
    add = laid_on(piece)
    for way in (1, -1):
        for k in range(ribs):
            points = []
            for j, ring in enumerate(laid):
                a = 2 * math.pi * (k / ribs + way * turns * j / max(1, len(laid) - 1))
                points.append(ring[0] + facing(ring, a) * (radius(ring, a) + rib * 0.55))
            piece.here = points[len(points) // 2]
            gem.world_tube(points, rib, look, add, sides=6)


def rolled(piece, ring, m):
    """A rolled edge where the plastic ends, as a glove's own edge rolls: without it the shell
    ends in a square cut, which is the one place a built glove gives itself away."""
    r = m.get('rim', 0.0012)
    look = 'pvc:%s' % m.get('look', 'clear')
    piece.here = ring[0]
    gem.world_tube([ring[0] + facing(ring, 2 * math.pi * k / ROUND) * (radius(ring, 2 * math.pi * k / ROUND) - r * 0.25)
                    for k in range(ROUND)], r, look, laid_on(piece), closed=True, sides=8)


def trim(piece, laid, m, seed):
    """Rows of beads round the glove's top edge, each bead sitting on the plastic's outside."""
    rows = int(m.get('rows', 3))
    r, look = m.get('bead_r', 0.0030), m.get('bead_look', 'pearl')
    space = m.get('space', 0.0005)
    for row in range(rows):
        j = min(len(laid) - 1, int(round(row * (2 * r + space) / STEP)))
        ring = laid[j]
        mid = sum(ring[4]) / len(ring[4])
        count = max(8, int(2 * math.pi * (mid + r) / (2 * r + space)))
        for k in range(count):
            a = 2 * math.pi * k / count
            piece.here = ring[0] + facing(ring, a) * (radius(ring, a) + r * 0.92)
            jewel.bead(piece, piece.here, r, look, m, seed + 13 * row + k)


def medallion(piece, laid, m, seed):
    """The sheet's ornate cuff: a plate on the back of the wrist, wrapped round the arm, a cut
    stone at its middle in a metal rim, a ring of small stones round that, and a scallop of
    beads round its edge. `pattern` oval is the sheet's first embellishment, rosette its
    second: pear stones standing out of the middle like petals."""
    metal = m.get('metal', 'silver')
    look = m.get('stone_look', 'pave')
    # The ring nearest the station asked for, so the plate sits on plastic that is there.
    top, foot = m.get('top', 0.40), m.get('foot', 1.02)
    far = (m.get('at', 0.93) - top) / max(1e-6, foot - top)
    here = min(len(laid) - 1, max(0, int(round(far * (len(laid) - 1)))))
    ring = laid[here]
    a0 = 2 * math.pi * m.get('turn', 0.75)
    put = wrapped(ring, a0)
    wide = m.get('plate', 0.034)
    tall = wide * m.get('across', 0.72)
    # The plate stands a little clear of the plastic: set at the radius it was measured at, it
    # is the same surface as the plastic and shows as a smudge through it.
    lay = 0.0005
    on_plate = lambda a, b, c: put(a, b, c + lay)
    piece.here = put(0.0, 0.0, lay)
    # The plate is set all over with small stones where the table asks for it, which is how the
    # sheet draws the embellishment and what tells it from the plastic it lies on: a smooth
    # metal plate on a clear glove reads as one pale grey shape and loses the ornament.
    if m.get('plate_pave', 1.0):
        gem.pave_dome(on_plate, 'oval', wide, tall, wide * 0.10, m.get('plate_look', metal), piece.add, seed=seed)
    else:
        gem.cabochon(on_plate, 'oval', wide, tall, wide * 0.10, m.get('plate_look', metal), piece.add)
    # A metal wire round the glove at each end of the plate: the cuff's own band. Each is taken
    # from the ring that is really at that station; one ring shifted along the arm stands off a
    # limb that tapers, and reads as a hoop floating round the sleeve.
    span = max(1, int(round(wide / 2 / STEP)) + 1)
    for j in (max(0, here - span), min(len(laid) - 1, here + span)):
        band = laid[j]
        piece.here = band[0]
        gem.world_tube([band[0] + facing(band, 2 * math.pi * k / ROUND) * (radius(band, 2 * math.pi * k / ROUND) + 0.0005)
                        for k in range(ROUND)], m.get('wire', 0.0008), metal, piece.add, closed=True)
    stone = m.get('stone', wide * 0.34)
    lift = lay + wide * 0.10
    piece.here = put(0.0, 0.0, lift)
    if m.get('pattern', 'oval') == 'rosette':
        gem.cabochon(lambda x, y, z: put(x, y, z + lift), 'round', stone, stone, stone * 0.5, look, piece.add)
        gem.bezel(lambda x, y, z: put(x, y, z + lift), 'round', stone, stone, 0.0005, metal, piece.add, n=32)
        petals = int(m.get('count', 8))
        small = m.get('small', wide * 0.13)
        for k in range(petals):
            turn = 2 * math.pi * k / petals
            x, y = stone * 0.92 * math.cos(turn), stone * 0.92 * math.sin(turn)
            piece.here = put(x, y, lift)
            on = lambda a, b, c, x=x, y=y: put(x + a, y + b, c + lift * 0.8)
            gem.cabochon(on, 'pear', small * 0.7, small, small * 0.4, look, piece.add)
            gem.bezel(on, 'pear', small * 0.7, small, 0.0004, metal, piece.add, n=16)
    else:
        gem.cabochon(lambda x, y, z: put(x, y, z + lift), 'oval', stone, stone * 1.35, stone * 0.5, look, piece.add)
        gem.bezel(lambda x, y, z: put(x, y, z + lift), 'oval', stone, stone * 1.35, 0.0005, metal, piece.add, n=32)
        count = int(m.get('count', 12))
        small = m.get('small', wide * 0.11)
        rim = gem.outline('oval', stone * 1.7, stone * 2.1, 180)
        for k in range(count):
            x, y = rim[int(180 * (k + 0.5) / count) % 180]
            shape = 'oval' if k % 2 else 'round'
            piece.here = put(x, y, lift * 0.8)
            on = lambda a, b, c, x=x, y=y: put(x + a, y + b, c + lift * 0.8)
            gem.cabochon(on, shape, small * 0.8, small, small * 0.4, look, piece.add)
            gem.bezel(on, shape, small * 0.8, small, 0.0004, metal, piece.add, n=16)
    # The scallop round the plate's edge, as the sheet draws it.
    edge = gem.outline('oval', wide, tall, 240)
    beads = int(m.get('scallops', 20))
    for k in range(beads):
        x, y = edge[int(240 * (k + 0.5) / beads) % 240]
        piece.here = put(x, y, 0.0008)
        gem.ball(piece.here, m.get('scallop_r', 0.0013), metal, piece.add)


def mirrored(piece):
    """The right glove: the left one turned over at the middle, its faces wound back so they
    still face out."""
    verts, faces = piece.verts[:], piece.faces[:]
    look, smooth, anchor = piece.look[:], piece.smooth[:], piece.anchor[:]
    base = len(verts)
    piece.verts.extend(Vector((-v[0], v[1], v[2])) for v in verts)
    piece.faces.extend(tuple(base + i for i in reversed(f)) for f in faces)
    piece.look.extend(look)
    piece.smooth.extend(smooth)
    piece.anchor.extend(Vector((-a[0], a[1], a[2])) for a in anchor)


def made(kind, m, surfaces, rig, seed):
    """One glove of the table: the plastic, its beaded trim where it has one, and its ornate
    cuff where it has one, on both arms."""
    piece = jewel.Piece()
    laid = rings(surfaces, rig, m)
    sleeve(piece, laid, m)
    if m.get('ribs'):
        lattice(piece, laid, m)
    if m.get('rim'):
        rolled(piece, laid[0], m)
        rolled(piece, laid[-1], m)
    if m.get('rows'):
        trim(piece, laid, m, seed)
    if m.get('plate'):
        medallion(piece, laid, m, seed)
    mirrored(piece)
    return piece


def materials():
    """The materials a glove wears: the jewels' (earring.py's, shared) and the plastics, named
    for the plastic and not for the glove, so gloves of one plastic share one."""
    out = dict(jewel.looks())
    for name, (colour, alpha) in LOOKS.items():
        named = 'glove pvc %s' % name
        found = bpy.data.materials.get(named) or bpy.data.materials.new(named)
        found.diffuse_color, found.metallic, found.roughness = (*colour, alpha), 0.0, 0.08
        if alpha < 1.0:
            found.blend_method = 'BLEND'
        out['pvc:%s' % name] = found
    return out


def build(scene, rig):
    """Every glove of the table, in the scene, each a part of the `clothing` folder (file
    `glove-<name>`): the parts make.py takes."""
    material = materials()
    surfaces = hairdo.trees(hairdo.CLEAR)
    parts = []
    for k, (name, kind, m) in enumerate(designs()):
        piece = made(kind, m, surfaces, rig, 7000 + 41 * k)
        used = sorted(set(piece.look))
        mesh = bpy.data.meshes.new('glove_%s' % name.replace('-', '_'))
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
        brow.weighted(thing, piece.anchor, bpy.data.objects['body'])
        thing['folder'], thing['glove'] = 'clothing', name
        parts.append({'folder': 'clothing', 'file': 'glove-%s' % name, 'key': thing.name,
                      'level': '0', 'object': thing.name})
        print('glove %-26s %-8s %7d points %7d faces' % (name, kind, len(piece.verts), len(piece.faces)))
    return parts
