"""The hat the sketches wear, built of a spun profile: a domed crown, a dark band, a wide
brim with a little droop. One mesh of two looks, leaned back a touch (the lean is negative:
positive would tip the front down over the eyes), carried by the head
bone (a point with no weight follows it)."""
import math

import bpy

STEP = 48
# The profile, centre outward: radius and height over the brim plane.
RING = [(0.042, 0.108), (0.072, 0.096), (0.088, 0.076), (0.0955, 0.048), (0.0965, 0.032),
        (0.097, 0.020), (0.099, 0.000), (0.112, -0.004), (0.128, -0.009), (0.140, -0.015),
        (0.150, -0.022), (0.153, -0.017)]
TOP = (0.0, 0.0, 0.112)
SEAT = (0.0, 0.012, 1.684)
LEAN = -6.0
# The band: the crown's faces between these heights.
BAND = (0.018, 0.044)


def build(scene):
    """The hat, in the scene; its object."""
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
    cloth = bpy.data.materials.new('Hat cloth')
    cloth.diffuse_color = (0.92, 0.9, 0.86, 1.0)
    band = bpy.data.materials.new('Hat band')
    band.diffuse_color = (0.07, 0.08, 0.11, 1.0)
    mesh.materials.append(cloth)
    mesh.materials.append(band)
    for polygon in mesh.polygons:
        mid = sum(verts[v][2] for v in polygon.vertices) / len(polygon.vertices)
        polygon.material_index = 1 if BAND[0] <= mid <= BAND[1] else 0
    mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))
    mesh.update()
    thing = bpy.data.objects.new('hat', mesh)
    thing.rotation_euler = (math.radians(LEAN), 0.0, 0.0)
    thing.location = SEAT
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
