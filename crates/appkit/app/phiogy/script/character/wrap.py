"""Garments wrapped round her rather than lying on her skin (a look table's `wrap` and `wave`
rows): a skirt, a frill, a straight bodice. A sheath (sheath.py) is her own skin set off, so
over her legs it makes shorts; cloth hangs across from one leg to the other. A wrap follows,
at each height between its ends, the outline round all of her there (her skin's hull, which
closes across between her legs), set off it and flaring out below a height. Each of its points
bends with the skin nearest it, so it moves as she does in any pose (the client, 4 December
2026: clothing follows the body like skin) - but never with her arms or shoulders: it is
wrapped round her body, and a dress's top bent by the skin of her armpit was dragged into her
chest as her arms came down (clip.py). Fringes and slits are cut in it as in a sheath
(fringe.py), and studs land on it as on any garment (stud.py).

    wrap  name  off  low  high  [flare  slope]
        between the heights `low` and `high` (metres, at rest), `off` out from her outline;
        below the height `flare`, further out by `slope` for each metre below it.
    wave  name  deep  count
        the wrap's edge-on outline waved round her: `count` waves, `deep` in and out (a frill).
    sheer  name  thread
        the wrap worn sheer: its own fine edges as threads `thread` thick (metres), her skin
        showing through between them (a chiffon dress over what she wears under it).
    hang  name
        the wrap hangs: never drawn in under the widest of her it has passed (a skirt falls
        straight from her hips; a bodice, without it, follows her in to her waist).
"""
import math

import bpy
from mathutils import Vector, kdtree

import clear
import sheath
import table

ROUND = 192   # the steps round a wrap: some 5 mm apart on her hips, fine enough to cut strands
STEP = 0.006  # metres between two rings of a wrap
BAND = 0.004  # metres past a wrap's ends that her skin is read for its middle
NEAR = 8      # the skin points a wrap's point takes its bending from (more where all are arm)
FREE = tuple('DEF-' + part for part in clear.ARM + ('shoulder',))  # bones a wrap never bends with
EASE = 2      # the rings either side a ring's outline is eased with
LOOSE = 0.12  # metres off her skin past which cloth hangs from her hips alone
CLOSE = 0.02  # metres off her skin within which it bends with her skin alone (pearls, a cuff)
HIPS = 'DEF-spine'  # the bone cloth standing off her hangs from


def hull(points):
    """The outline round points in the plane (x, y): its corners in turn."""
    ordered = sorted(set(points))
    if len(ordered) < 3:
        return ordered
    turn = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    low, high = [], []
    for p in ordered:
        while len(low) > 1 and turn(low[-2], low[-1], p) <= 0:
            low.pop()
        low.append(p)
    for p in reversed(ordered):
        while len(high) > 1 and turn(high[-2], high[-1], p) <= 0:
            high.pop()
        high.append(p)
    return low[:-1] + high[:-1]


def reach(outline, middle, angle):
    """How far from `middle` a ray at `angle` meets an outline round it."""
    dx, dy = math.cos(angle), math.sin(angle)
    far = 0.0
    for (ax, ay), (bx, by) in zip(outline, outline[1:] + outline[:1]):
        ex, ey = bx - ax, by - ay
        cross = dx * ey - dy * ex
        if abs(cross) < 1e-12:
            continue
        wx, wy = ax - middle[0], ay - middle[1]
        t, s = (wx * ey - wy * ex) / cross, (wx * dy - wy * dx) / cross
        if t > 0 and -1e-9 <= s <= 1 + 1e-9:
            far = max(far, t)
    return far


def designs(look):
    """A look's wraps: name to its reach, its flare and its waves."""
    rows = table.rows(look)
    out = {}
    for name, off, low, high, *flare in table.of(rows, 'wrap'):
        out[name] = {'off': float(off), 'low': float(low), 'high': float(high), 'flare': float(flare[0]) if flare else -1e9, 'slope': float(flare[1]) if flare else 0.0, 'wave': (0.0, 0), 'hang': False, 'sheer': None}
    for name, deep, count in table.of(rows, 'wave'):
        out[name]['wave'] = (float(deep), int(count))
    for name, in table.of(rows, 'hang'):
        out[name]['hang'] = True
    for name, thread in table.of(rows, 'sheer'):
        out[name]['sheer'] = float(thread)
    return out


def sliced(skin, faces, low, high):
    """Her skin cut level at a height: where its edges cross it, (x, y) each. A function of
    the height, over the edges that reach between `low` and `high`."""
    edges = {tuple(sorted((face[k], face[(k + 1) % len(face)]))) for face in faces for k in range(len(face))}
    near = [(skin[a], skin[b]) if skin[a].z <= skin[b].z else (skin[b], skin[a]) for a, b in edges]
    near = [(a, b) for a, b in near if b.z >= low and a.z <= high and b.z > a.z]

    def at(z):
        return [(a.x + (b.x - a.x) * (z - a.z) / (b.z - a.z), a.y + (b.y - a.y) * (z - a.z) / (b.z - a.z)) for a, b in near if a.z <= z < b.z]
    return at


def shaped(design, skin, faces):
    """A wrap's points at rest, ring above ring from its foot, and its faces."""
    rings = max(int(round((design['high'] - design['low']) / STEP)), 1)
    heights = [design['low'] + (design['high'] - design['low']) * k / rings for k in range(rings + 1)]
    within = [p for p in skin if design['low'] - BAND <= p.z <= design['high'] + BAND]
    middle = (0.0, sum(p.y for p in within) / max(len(within), 1))
    cut = sliced(skin, faces, design['low'], design['high'])
    deep, count = design['wave']
    angles = [2 * math.pi * k / ROUND for k in range(ROUND)]
    held, outline = [], []
    for z in heights:
        # Her outline at this height: the hull round where her skin crosses it (the last
        # ring's, where nothing of her does).
        outline = hull([(round(x, 5), round(y, 5)) for x, y in cut(z)]) or outline
        held.append([reach(outline, middle, angle) for angle in angles])
    # Cloth that hangs (`hang`): from her top down, never drawn in again under the widest of her it has
    # passed (it falls straight from her hips, not in round her thighs); then eased up and
    # down so one ring's outline does not stand out from the next as a band.
    for r in range(rings - 1, -1, -1) if design['hang'] else ():
        held[r] = [max(a, b) for a, b in zip(held[r], held[r + 1])]
    eased = [[sum(held[j][k] for j in range(max(r - EASE, 0), min(r + EASE, rings) + 1)) / (min(r + EASE, rings) - max(r - EASE, 0) + 1) for k in range(ROUND)] for r in range(rings + 1)]
    points = []
    for z, ring in zip(heights, eased):
        out = design['off'] + design['slope'] * max(design['flare'] - z, 0.0)
        for angle, far in zip(angles, ring):
            far += out + deep * math.sin(count * angle)
            points.append(Vector((middle[0] + far * math.cos(angle), middle[1] + far * math.sin(angle), z)))
    faces = [(r * ROUND + k, r * ROUND + (k + 1) % ROUND, (r + 1) * ROUND + (k + 1) % ROUND, (r + 1) * ROUND + k) for r in range(rings) for k in range(ROUND)]
    return points, faces


def sided(share):
    """A point's weights cleared of a crossed pair (a bone and its other side both in
    `share`): the weaker of the two dropped, the stronger left as it was. Her two legs
    stand apart, so a point blended between them collapses toward the gap between -
    not a place on her at all - whenever a pose parts them far (a kick, a crossed
    stride): the frill tore open on her left, the gown gashed down its front, over the
    kicked and the crossed leg alike (6 Dec). A point still near both legs at rest (the
    skirt's own front and back seams) keeps the leg it leans toward; it never averages
    the two."""
    for name, weight in sorted(share.items(), key=lambda held: -held[1]):
        if name not in share:
            continue  # the weaker of an earlier pair, already dropped
        base, dot, side = name.rpartition('.')
        other = base + dot + ('R' if side == 'L' else 'L')
        if side in ('L', 'R') and other in share and share[other] <= weight:
            del share[other]


def bound(thing, rig, body, skin, points, free=FREE, waist=None):
    """A wrap's points bending with the skin nearest each (its bones' weights, shared by how
    near; never the bones `free` starts), and the wrap on her rig (unless it is already). Cloth
    standing off her hangs more from her hips the further off it stands, from them alone LOOSE
    off: a gown's hem bent with the shins and feet nearest it, and buckled as she walked. Its
    own waist (`waist`: the wrap's low and high, at rest) rides her hips too, eased out toward
    its hem: a close-fitting skirt's top is sewn to her no looser than that, so a crossed or a
    kicked leg - swung far from where it was weighed at rest - never carries her waistband
    with it; only her hem still follows the leg nearest it, as her skin does (a flamenco
    skirt's waved frill tore on her crossed leg, its white under-layer with it, 6 Dec)."""
    tree = kdtree.KDTree(len(skin))
    for index, p in enumerate(skin):
        tree.insert(p, index)
    tree.balance()
    names = {group.index: group.name for group in body.vertex_groups if group.name in rig.data.bones and rig.data.bones[group.name].use_deform and not group.name.startswith(free)}
    groups = {}
    for index, p in enumerate(points):
        share, many = {}, NEAR
        off = tree.find(p)[2]
        while not share and many <= len(skin):
            for _, near, far in tree.find_n(p, many):
                for one in body.data.vertices[near].groups:
                    if one.group in names and one.weight > 0:
                        share[names[one.group]] = share.get(names[one.group], 0.0) + one.weight / max(far, 1e-4)
            many *= 4
        sided(share)
        whole = sum(share.values()) or 1.0
        hang = min(max(off - CLOSE, 0.0) / (LOOSE - CLOSE), 1.0) if HIPS in names.values() else 0.0
        if waist is not None and HIPS in names.values():
            low, high = waist
            rise = min(max((p.z - low) / max(high - low, 1e-6), 0.0), 1.0)
            hang = max(hang, 1.0 - (1.0 - rise) ** 3)
        share = {name: (1.0 - hang) * weight / whole for name, weight in share.items()}
        share[HIPS] = share.get(HIPS, 0.0) + hang
        for name, weight in share.items():
            if weight > 0:
                groups.setdefault(name, []).append((index, weight))
    for name, held in groups.items():
        group = thing.vertex_groups.new(name=name)
        for index, weight in held:
            group.add([index], weight, 'REPLACE')
    if not any(mod.type == 'ARMATURE' for mod in thing.modifiers):
        thing.modifiers.new('rig', 'ARMATURE').object = rig


def build(scene, rig, body, look):
    """Every wrap of a look in the scene, bound to her rig. Name to the thing."""
    skin, _, skin_faces = sheath.rested(rig, body)
    out = {}
    for name, design in designs(look).items():
        points, faces = shaped(design, skin, skin_faces)
        mesh = bpy.data.meshes.new('wrap-%s' % name)
        mesh.from_pydata([tuple(p) for p in points], [], faces)
        mesh.materials.append(None)
        mesh.polygons.foreach_set('use_smooth', [True] * len(faces))
        mesh.update()
        thing = bpy.data.objects.new('wrap-%s' % name, mesh)
        scene.collection.objects.link(thing)
        bound(thing, rig, body, skin, points, waist=(design['low'], design['high']))
        if design['sheer']:
            thread = thing.modifiers.new('sheer', 'WIREFRAME')
            thread.thickness, thread.use_replace, thread.use_boundary, thread.use_even_offset = design['sheer'], True, True, False
        out[name] = thing
        print('wrap %-8s %5d faces, %.1f mm off her outline from %.3f to %.3f' % (name, len(faces), 1000 * design['off'], design['low'], design['high']), flush=True)
    return out
