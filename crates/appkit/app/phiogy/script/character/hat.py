"""The hat the sketches wear: the clear PVC hat of the runway studies (30 November 2026), a
crown that sits close on the head over the hair, a narrow black band, and a short brim with
a little droop. The crown is not a fixed circle: it is fitted to the head and the file's hair
as they stand, measured round at every height from the seat up, a few millimetres clear of
the furthest of them, so it is as wide as the head is and no wider (the first hat was a 10 cm
circle with a 16 cm brim, standing 6 cm over the scalp). Where it sits, how deep, how wide its
brim and band are, are the runway study's, measured. One mesh of two looks, leaned back a
touch (the lean is negative: positive would tip the front down over the eyes), carried by the
head bone."""
import math

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import table

STEP = 64
# Where the crown's seat stands (its middle, Blender's world) and how far it leans, as the
# runway study's profile has it (30 November 2026; its eye to chin read as this head's
# 10.5 cm, so a pixel is about a millimetre): tipped back 8 degrees, the brim's front at the
# top of the brows, its back below the top of the ear.
SEAT = (0.0, -0.025, 1.668)
LEAN = -8.0
# What the crown must clear: the head and the file's own hair (the ponytail hangs below it).
UNDER = ('skin', 'tail_base', 'strand_front', 'strand_1', 'strand_2', 'strand_3', 'strand_4')
CLEAR, HEADROOM = 0.004, 0.030
# The brim: how far out past the crown (the study's, 5.5 cm), how far its edge droops; the
# band: its heights up the crown (the study's is a broad black ribbon).
BRIM, DROOP = 0.055, 0.008
BAND = (0.003, 0.027)
# Transparency for the clear PVC look (0.0 = fully transparent, 1.0 = opaque)
HAT_ALPHA = 0.35
BAND_ALPHA = 0.9
# The crown as fitted: its radius at each step round, and its rings, (share of that radius,
# height over the seat), from the seat up.
FIT = {}


def frame():
    """The hat's own space in the world: its seat, leaned."""
    return Matrix.Translation(SEAT) @ Matrix.Rotation(math.radians(LEAN), 4, 'X')


def surfaces():
    """The head and the hair as they are shown now, in the world."""
    graph = bpy.context.evaluated_depsgraph_get()
    out = []
    for name in UNDER:
        found = bpy.data.objects.get(name)
        if found is None:
            continue
        shown = found.evaluated_get(graph)
        mesh = shown.to_mesh()
        out.append(BVHTree.FromPolygons([shown.matrix_world @ v.co for v in mesh.vertices], [tuple(p.vertices) for p in mesh.polygons]))
        shown.to_mesh_clear()
    return out


def reach(under, place, a, h):
    """How far out from the hat's middle the head or hair reaches, a way round and a height
    up; None where nothing is there."""
    turn = place.to_3x3()
    way = turn @ Vector((math.cos(a), math.sin(a), 0.0))
    start = place @ Vector((0.25 * math.cos(a), 0.25 * math.sin(a), h))
    best = None
    for one in under:
        hit, _, _, far = one.ray_cast(start, -way, 0.25)
        if hit is not None:
            best = 0.25 - far if best is None else max(best, 0.25 - far)
    return best


def fitted():
    """The crown's radius every step round, and its rings: straight sides over the seat, a
    rounded top over the head's highest point."""
    under, place = surfaces(), frame()
    heights = [0.004 * k for k in range(31)]
    seen = [[reach(under, place, 2 * math.pi * j / STEP, h) for h in heights] for j in range(STEP)]
    top = max(h for row in seen for h, r in zip(heights, row) if r is not None)
    radius = [max(r for r in row if r is not None) + CLEAR for row in seen]
    radius = [sum(radius[(j + k) % STEP] for k in range(-3, 4)) / 7 for j in range(STEP)]
    high = top + HEADROOM
    rings = [(1.0, 0.0), (1.0, BAND[0]), (0.997, BAND[1]), (0.975, 0.66 * high)]
    rings += [(0.42 + 0.555 * math.cos(t), 0.66 * high + 0.34 * high * math.sin(t)) for t in (math.radians(d) for d in (20, 40, 60, 78))]
    FIT.update(radius=radius, rings=rings, high=high)
    return radius, rings, high


def build(scene, head_height=None):
    """The hat, in the scene, fitted to the head and the file's hair: its object. Semi-
    transparent (clear PVC rain hat style) so the hair shows through. `head_height`, where
    given, is where the head's top is (z): the seat moves with it."""
    radius, rings, high = fitted()
    crown = [[(radius[j] * share, h) for j in range(STEP)] for share, h in rings]
    brim = [[(radius[j] + BRIM * k / 3, -DROOP * (k / 3) ** 2) for j in range(STEP)] for k in (1, 2, 3)]
    # The top ring first, down the crown to the seat, then out along the brim.
    rows = list(reversed(crown)) + brim
    verts = [(0.0, 0.0, high)]
    for row in rows:
        for j, (r, h) in enumerate(row):
            a = 2 * math.pi * j / STEP
            verts.append((r * math.cos(a), r * math.sin(a), h))
    faces = [(0, 1 + (j + 1) % STEP, 1 + j) for j in range(STEP)]
    for ring in range(len(rows) - 1):
        base = 1 + ring * STEP
        for j in range(STEP):
            after = (j + 1) % STEP
            faces.append((base + j, base + after, base + STEP + after, base + STEP + j))
    mesh = bpy.data.meshes.new('hat')
    mesh.from_pydata(verts, [], faces)
    mesh.validate()
    # Clear PVC material - semi-transparent so hair shows through
    cloth = bpy.data.materials.new('Hat cloth')
    cloth.diffuse_color = (0.94, 0.92, 0.90, HAT_ALPHA)
    cloth.blend_method = 'BLEND'
    # Dark band - more opaque
    band = bpy.data.materials.new('Hat band')
    band.diffuse_color = (0.02, 0.02, 0.025, BAND_ALPHA)
    band.blend_method = 'BLEND'
    mesh.materials.append(cloth)
    mesh.materials.append(band)
    for polygon in mesh.polygons:
        mid = sum(verts[v][2] for v in polygon.vertices) / len(polygon.vertices)
        radial = max(math.hypot(verts[v][0], verts[v][1]) for v in polygon.vertices)
        on_crown = radial <= max(radius) * 1.001
        polygon.material_index = 1 if on_crown and BAND[0] - 1e-6 <= mid <= BAND[1] + 1e-6 else 0
    mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))
    mesh.update()
    thing = bpy.data.objects.new('hat', mesh)
    thing.rotation_euler = (math.radians(LEAN), 0.0, 0.0)
    seat = list(SEAT)
    if head_height is not None:
        seat[2] = head_height - 0.043
    thing.location = tuple(seat)
    scene.collection.objects.link(thing)
    return thing


def band_radius(height, a=0.0):
    """How far out the crown is a way round (`a`) and a height up the band, as it was fitted."""
    rings, radius = FIT['rings'], FIT['radius']
    r = radius[round(a / (2 * math.pi) * STEP) % STEP]
    for (s0, h0), (s1, h1) in zip(rings, rings[1:]):
        if h0 <= height <= h1:
            return r * (s0 + (s1 - s0) * (height - h0) / max(h1 - h0, 1e-9))
    return r * rings[-1][0]


# --- The second generation: the hats of the runway studies, read from a table ---------------
# The one hat above is the clear PVC hat, built as the first study had it, and it stays exactly
# as it was. These are its generation of company: the wide brim, the boater, the bucket, the
# cloche and the beaded skull cap, each in its own cloth, read from `data/character/hat-v2.tsv`.
# A generation is added, never replaced (the user, 1 December 2026).
V2 = 'hat-v2'
# A cloth: its colour, and how much of it you see through (1.0 opaque).
LOOKS = {
    'clear': ((0.94, 0.92, 0.90), 0.35), 'smoke': ((0.62, 0.62, 0.66), 0.42),
    'straw': ((0.84, 0.71, 0.44), 1.0), 'straw-dark': ((0.62, 0.48, 0.26), 1.0),
    'cream': ((0.93, 0.90, 0.83), 1.0), 'white': ((0.96, 0.96, 0.95), 1.0),
    'black': ((0.05, 0.05, 0.06), 1.0), 'charcoal': ((0.20, 0.20, 0.22), 1.0),
    'grey': ((0.55, 0.55, 0.58), 1.0), 'navy': ((0.09, 0.13, 0.28), 1.0),
    'red': ((0.58, 0.06, 0.07), 1.0), 'scarlet': ((0.74, 0.12, 0.10), 1.0),
    'purple': ((0.28, 0.20, 0.52), 1.0), 'lilac': ((0.64, 0.56, 0.80), 1.0),
    'pink': ((0.88, 0.45, 0.62), 1.0), 'blush': ((0.92, 0.76, 0.76), 1.0),
    'camel': ((0.72, 0.56, 0.36), 1.0), 'olive': ((0.36, 0.38, 0.22), 1.0),
    'emerald': ((0.07, 0.34, 0.24), 1.0), 'gold': ((0.76, 0.58, 0.22), 1.0),
    'silver': ((0.78, 0.79, 0.82), 1.0), 'jet-bead': ((0.08, 0.08, 0.10), 1.0),
}


# What each kind is before a hat's own measures change it: how tall its crown stands (a share
# of the headroom over the hair, see `crown_of`), how closely its sides follow the head on the
# way up (`hug`), how far they draw in by the top (`taper`), how much of the top is rounded
# over (`round`), and how wide the brim is and how far its edge falls.
KINDS = {
    'brim': dict(crown=0.90, hug=0.00, taper=0.96, round=0.55, brim=0.055, droop=0.008),
    'wide': dict(crown=0.85, hug=0.00, taper=0.96, round=0.50, brim=0.098, droop=0.018),
    'boater': dict(crown=0.70, hug=0.00, taper=1.00, round=0.00, brim=0.052, droop=0.000),
    'bucket': dict(crown=0.80, hug=0.40, taper=0.92, round=0.85, brim=0.034, droop=0.022),
    'cloche': dict(crown=1.15, hug=0.70, taper=0.92, round=1.00, brim=0.018, droop=0.014),
    'cap': dict(crown=0.45, hug=1.00, taper=0.96, round=1.00, brim=0.000, droop=0.000),
}


def crown_of(m, high):
    """How tall a hat's crown stands over the seat. Whatever the hat goes over - the head and
    the whole of the hair - reaches `high` less the headroom the fit leaves, and a crown that
    closes below that has hair standing through it. So `crown` is a share of that headroom and
    not of the whole height: 1.0 stands as tall as the first generation's hat, a skull cap's
    0.45 draws down close over the hair, a cloche's 1.30 stands proud of it."""
    return (high - HEADROOM) + HEADROOM * m['crown']


def shell():
    """What the hat goes over, measured step by step round and height by height up: how far out
    the head or the hair reaches at each height, a few millimetres clear of it, and how high
    the whole of it stands over the seat.

    `fitted` above keeps only the furthest of these at each step, one radius a step round, and
    the first hat is built on that and left exactly as it is. But one radius a step is the
    widest the hair ever gets, so a crown built on it can only be a cylinder of that width: it
    cannot draw in anywhere below the hair's top without cutting into the hair at some height.
    A crown that is to follow the head - a skull cap, a cloche - needs the radius at its own
    height, which is what this gives.

    Where a height has nothing at all under it (over the top of the hair, or in the gap under a
    strand that stands out), the last radius found below it is held, so that a crown narrows
    over the top of the hair rather than falling in to nothing. Smoothed round by the widest of
    seven neighbours, so that a ray slipping between two strands cannot pinch the crown in."""
    under, place = surfaces(), frame()
    heights = [0.004 * k for k in range(31)]
    seen = [[reach(under, place, 2 * math.pi * j / STEP, h) for h in heights] for j in range(STEP)]
    top = max(h for row in seen for h, r in zip(heights, row) if r is not None)
    held = []
    for row in seen:
        kept, mine = 0.0, []
        for r in row:
            kept = r + CLEAR if r is not None else kept
            mine.append(kept)
        held.append(mine)
    wide = [[max(held[(j + k) % STEP][i] for k in range(-3, 4)) for i in range(len(heights))]
            for j in range(STEP)]

    most = [max(row) for row in wide]

    def out(j, h, hug=0.0):
        """How far out a crown runs at a step round and any height. `hug` 0 holds it at the
        widest the head or the hair ever gets, which is a straight-sided crown; 1 follows the
        head at that height, which draws the crown down over it as a skull cap does."""
        k = min(max(h / 0.004, 0.0), len(heights) - 1.000001)
        i = int(k)
        near = wide[j][i] + (wide[j][i + 1] - wide[j][i]) * (k - i)
        return most[j] * (1.0 - hug) + near * hug
    return out, top


def designs():
    """The table's hats: name, kind, and its measures (its kind's, where it names none)."""
    out = []
    for name, kind, made in table.of(table.rows(V2), 'hat'):
        values = {} if made.strip() == '-' else dict(one.split('=') for one in made.split())
        m = dict(KINDS[kind])
        m.update({k: (float(v) if v[:1].isdigit() or v[:1] in '.-' else v) for k, v in values.items()})
        out.append((name, kind, m))
    return out


def worn():
    """Who wears which of these: a character's key to the hat's name."""
    return dict(table.of(table.rows(V2), 'worn'))


def profile(m, high):
    """A crown's courses, (share of the shell's radius at that height, height over the seat),
    from the seat up: its band, then its sides as far up as the hair reaches, then its top
    drawn in over the headroom above that.

    The share is of the shell at that height, so how closely the sides follow the head on the
    way up is not set here but by `hug`, which `one_v2` asks the shell for. What is set here is
    the top: `crown` how far over the hair it stands, `taper` how far the sides have drawn in
    by then, and `round` whether it is flat (0, a boater's) or domed right over (1, a
    cloche's). Nothing below the hair's top is shaped, because a crown that draws in there cuts
    into the hair; drawing closer to the head there is `hug`'s business, not a share's."""
    crown, taper, over = crown_of(m, high), m.get('taper', 0.97), m.get('round', 0.55)
    low, band = m.get('band_low', 0.003), m.get('band_high', 0.027)
    hair = high - HEADROOM
    rings = [(1.0, 0.0), (1.0, low), (0.997, band)]
    # Six courses up the sides, so a crown that follows the head has something to follow with.
    rings += [(1.0, band + (hair - band) * k / 6) for k in range(1, 7)]
    shoulder = hair + (crown - hair) * (1.0 - over)
    if shoulder > hair + 1e-6:
        for i in range(1, 4):
            s = i / 3
            rings.append((1.0 + (taper - 1.0) * s, hair + (shoulder - hair) * s))
    if over > 0:
        for d in (18, 36, 54, 72):
            t = math.radians(d)
            rings.append((taper * math.cos(t), shoulder + (crown - shoulder) * math.sin(t)))
    return rings


def brimmed(m, out, hug):
    """A brim's courses, (how far out, how far down): `brim` past the crown at the seat, its
    edge falling `droop` (negative turns it up, as a bucket's front does), in three steps."""
    brim, droop = m.get('brim', 0.0), m.get('droop', 0.0)
    if brim <= 0:
        return []
    return [[(out(j, 0.0, hug) + brim * k / 3, -droop * (k / 3) ** 2) for j in range(STEP)]
            for k in (1, 2, 3)]


def cloth_of(look, band_look):
    """A hat's two materials, its cloth and its band, named for the cloth and not for the hat,
    so that hats of the same cloth share one and a look comes out named for what it is (`hat
    cloth straw`, not `hat v2 boater straw cloth`)."""
    out = []
    for part, which in (('cloth', look), ('band', band_look)):
        colour, alpha = LOOKS[which]
        named = 'hat %s %s' % (part, which)
        found = bpy.data.materials.get(named) or bpy.data.materials.new(named)
        found.diffuse_color = (*colour, alpha)
        if alpha < 1.0:
            found.blend_method = 'BLEND'
        out.append(found)
    return out


def one_v2(scene, name, kind, m, out, high):
    """One hat of the table, in the scene, over the shell already measured off the head."""
    rings = profile(m, high)
    hug = m.get('hug', 0.0)
    crown = [[(out(j, h, hug) * share, h) for j in range(STEP)] for share, h in rings]
    rows = list(reversed(crown)) + brimmed(m, out, hug)
    # The apex closes the top: a fan over a dome, a flat disc over a boater's flat crown. It
    # stands at the crown's full height, which the last course stops short of on a dome (that
    # course is the one at 72 degrees round) - taking the course's height instead would cut
    # the dome off flat at 95% of its height.
    verts = [(0.0, 0.0, max(crown_of(m, high), rings[-1][1]))]
    for row in rows:
        for j, (r, h) in enumerate(row):
            a = 2 * math.pi * j / STEP
            verts.append((r * math.cos(a), r * math.sin(a), h))
    low, band = m.get('band_low', 0.003), m.get('band_high', 0.027)
    faces, which = [(0, 1 + (j + 1) % STEP, 1 + j) for j in range(STEP)], [0] * STEP
    for ring in range(len(rows) - 1):
        base = 1 + ring * STEP
        # The band is the one course of the crown between the two band heights. Which course a
        # face is on is what says so, not how high it is: a brim lies at the seat too, and on a
        # crown that follows the head the brim can start inside the crown's widest point.
        on_band = ring < len(crown) - 1 and all(low - 1e-6 <= rows[r][0][1] <= band + 1e-6
                                                for r in (ring, ring + 1))
        for j in range(STEP):
            after = (j + 1) % STEP
            faces.append((base + j, base + after, base + STEP + after, base + STEP + j))
            which.append(1 if on_band else 0)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.validate()
    for material in cloth_of(m.get('look', 'cream'), m.get('band_look', 'black')):
        mesh.materials.append(material)
    mesh.polygons.foreach_set('material_index', which)
    mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))
    mesh.update()
    thing = bpy.data.objects.new(name, mesh)
    thing.rotation_euler = (math.radians(m.get('lean', LEAN)), 0.0, 0.0)
    seat = list(SEAT)
    seat[2] += m.get('sit', 0.0)
    thing.location = tuple(seat)
    scene.collection.objects.link(thing)
    return thing


def build_v2(scene):
    """Every hat of the table, in the scene, each over the same head the first one is fitted
    to: the parts make.py takes, of the `clothing` folder (file `hat-v2-<name>`)."""
    out, top = shell()
    high = top + HEADROOM
    parts = []
    for name, kind, m in designs():
        key = 'hat_v2_%s' % name.replace('-', '_')
        thing = one_v2(scene, key, kind, m, out, high)
        thing['folder'], thing['hat'] = 'clothing', name
        parts.append({'folder': 'clothing', 'file': 'hat-v2-%s' % name, 'key': thing.name, 'level': '0', 'object': thing.name})
        print('hat v2-%-22s %-7s %6d points %6d faces' % (name, kind, len(thing.data.vertices), len(thing.data.polygons)))
    return parts


def embroidery(scene, name, count, colour, hat):
    """The band's embroidery as a sketch draws it: one scallop repeated round the band, `count`
    of them, each a half disc hanging from the band's top edge, standing 0.6 mm off the band,
    in `colour`. Carried as the hat is (same place, same lean)."""
    top, bottom = BAND[1], BAND[0]
    radius = (top - bottom) * 0.42
    verts, faces = [], []
    for i in range(count):
        a = 2 * math.pi * (i + 0.5) / count
        centre_h = top - (top - bottom) * 0.12
        out = band_radius(centre_h, a) + 0.0006
        n = (math.cos(a), math.sin(a), 0.0)
        t = (-math.sin(a), math.cos(a), 0.0)
        c = (out * n[0], out * n[1], centre_h)
        start = len(verts)
        verts.append(c)
        steps = 10
        for k in range(steps + 1):
            th = math.pi * k / steps
            along, down = radius * math.cos(th), radius * math.sin(th)
            h = centre_h - down
            r_here = band_radius(h, a) + 0.0006
            verts.append((r_here * n[0] + along * t[0], r_here * n[1] + along * t[1], h))
        faces.extend((start, start + 1 + k, start + 2 + k) for k in range(steps))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.validate()
    stitch = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    stitch.diffuse_color = (*colour, 1.0)
    mesh.materials.append(stitch)
    mesh.update()
    thing = bpy.data.objects.new(name, mesh)
    # Placed as the hat is, from its own place and lean (its world matrix is not worked out
    # until the scene is next updated).
    thing.location = hat.location.copy()
    thing.rotation_euler = hat.rotation_euler.copy()
    scene.collection.objects.link(thing)
    return thing
