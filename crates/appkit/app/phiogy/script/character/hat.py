"""The hat the sketches wear, built of a spun profile: a domed crown, a dark band, a wide
brim with a little droop. Semi-transparent (clear PVC/rain hat style) so hair shows through.
One mesh of two looks, leaned back a touch (the lean is negative: positive would tip the
front down over the eyes), carried by the head bone and fitted to follow head shape changes."""
import math

import bpy

STEP = 48
# The profile, centre outward: radius and height over the brim plane.
# Adjusted to fit closer to the head shape
RING = [(0.044, 0.105), (0.074, 0.094), (0.090, 0.074), (0.098, 0.046), (0.100, 0.030),
        (0.101, 0.018), (0.103, 0.000), (0.118, -0.005), (0.135, -0.012), (0.148, -0.018),
        (0.158, -0.025), (0.162, -0.020)]
TOP = (0.0, 0.0, 0.108)
# Base position - will be adjusted per character based on head height
SEAT_BASE = (0.0, 0.010, 1.680)
LEAN = -5.0
# The band: the crown's faces between these heights.
BAND = (0.016, 0.042)
# Transparency for the clear PVC look (0.0 = fully transparent, 1.0 = opaque)
HAT_ALPHA = 0.35
BAND_ALPHA = 0.85


def build(scene, head_height=None):
    """The hat, in the scene; its object. Semi-transparent (clear PVC rain hat style)
    so hair shows through. head_height adjusts position for different face shapes."""
    verts = [TOP]
    for radius, height in RING:
        for step in range(STEP):
            angle = 2 * math.pi * step / STEP
            verts.append((radius * math.cos(angle), radius * math.sin(angle), height))
    faces = [(0, 1 + (step + 1) % STEP, 1 + step) for step in range(STEP)]
    for ring in range(len(RING) - 1):
        base = 1 + ring * STEP
        for step in range(STEP):
            after = (step + 1) % STEP
            faces.append((base + step, base + after, base + STEP + after, base + STEP + step))
    mesh = bpy.data.meshes.new('hat')
    mesh.from_pydata(verts, [], faces)
    mesh.validate()
    # Clear PVC material - semi-transparent so hair shows through
    cloth = bpy.data.materials.new('Hat cloth')
    cloth.diffuse_color = (0.94, 0.92, 0.90, HAT_ALPHA)
    cloth.blend_method = 'BLEND'
    # Dark band - more opaque
    band = bpy.data.materials.new('Hat band')
    band.diffuse_color = (0.07, 0.08, 0.11, BAND_ALPHA)
    band.blend_method = 'BLEND'
    mesh.materials.append(cloth)
    mesh.materials.append(band)
    for polygon in mesh.polygons:
        mid = sum(verts[v][2] for v in polygon.vertices) / len(polygon.vertices)
        polygon.material_index = 1 if BAND[0] <= mid <= BAND[1] else 0
    mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))
    mesh.update()
    thing = bpy.data.objects.new('hat', mesh)
    thing.rotation_euler = (math.radians(LEAN), 0.0, 0.0)
    # Adjust seat height if head_height provided (for different face shapes)
    seat = list(SEAT_BASE)
    if head_height is not None:
        seat[2] = head_height + 0.086
    thing.location = tuple(seat)
    scene.collection.objects.link(thing)
    return thing


def band_radius(height):
    """How far out the crown is at a height of the band, as the profile has it."""
    rows = sorted((h, r) for r, h in RING[3:7])
    for (h0, r0), (h1, r1) in zip(rows, rows[1:]):
        if h0 <= height <= h1:
            return r0 + (r1 - r0) * (height - h0) / (h1 - h0)
    return rows[-1][1] if height > rows[-1][0] else rows[0][1]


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
        out = band_radius(centre_h) + 0.0006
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
            r_here = band_radius(h) + 0.0006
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
