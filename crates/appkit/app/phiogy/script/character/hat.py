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
