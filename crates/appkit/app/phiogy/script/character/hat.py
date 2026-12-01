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
