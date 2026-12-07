"""Studs set on a garment (data/character/singer.tsv: `stud`): rows of small pyramids, domes or flowers
over it - a grid seen from before her, as the sketch's rows are, or from all round - each standing
on the garment's surface and weighted as the point of it nearest, so it rides the garment in any
pose. A garment's studs are one thing in the scene."""
import math

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

UP = Vector((0.0, 0.0, 1.0))
# The ways a garment is looked onto to lay its rows: `front` from before her, looking back;
# `round` from before, behind and either side.
WAY = {'front': [Vector((0.0, 1.0, 0.0))], 'round': [Vector((0.0, 1.0, 0.0)), Vector((0.0, -1.0, 0.0)), Vector((1.0, 0.0, 0.0)), Vector((-1.0, 0.0, 0.0))]}
FAR = 2.0                        # metres: where the looking starts from
STEEP = 0.45                     # a stud is not set where the surface turns further from the looking than this
SIDES = 4                        # a pyramid's sides, and a dome's rings round


def shape(kind, wide):
    """A stud standing on the origin, up +z: its points and its faces."""
    half = wide / 2
    match kind:
        case 'pyramid':
            points = [Vector((half * math.cos(math.pi / 4 + k * math.pi / 2), half * math.sin(math.pi / 4 + k * math.pi / 2), 0.0)) for k in range(SIDES)] + [Vector((0.0, 0.0, wide * 0.55))]
            return points, [(k, (k + 1) % SIDES, SIDES) for k in range(SIDES)]
        case 'dome':
            ring = 8
            low = [Vector((half * math.cos(k * 2 * math.pi / ring), half * math.sin(k * 2 * math.pi / ring), 0.0)) for k in range(ring)]
            mid = [Vector((0.7 * p.x, 0.7 * p.y, half * 0.7)) for p in low]
            points = low + mid + [Vector((0.0, 0.0, half))]
            faces = [(k, (k + 1) % ring, ring + (k + 1) % ring, ring + k) for k in range(ring)] + [(ring + k, ring + (k + 1) % ring, 2 * ring) for k in range(ring)]
            return points, faces
        case 'flower':
            # Five flat petals round a small middle, each a low dome: the flower `wide` across.
            points, faces = [], []
            for k in range(6):
                round_, sides = shape('dome', wide * (0.42 if k else 0.30))
                at = Vector((0.30 * wide * math.cos(k * 2 * math.pi / 5), 0.30 * wide * math.sin(k * 2 * math.pi / 5), 0.0)) if k else Vector()
                base = len(points)
                points += [Vector((q.x, q.y, q.z * (0.35 if k else 0.70))) + at for q in round_]
                faces += [tuple(base + i for i in face) for face in sides]
            return points, faces


def spots(thing, apart, ways):
    """Where a garment's studs stand, at rest: for each way it is looked onto (level, a unit),
    a grid `apart` each way across the looking; each spot with the surface's normal there and
    the garment's point nearest. A spot counts for the way its surface faces most."""
    mesh = thing.data
    at = [v.co.copy() for v in mesh.vertices]
    tree = BVHTree.FromPolygons(at, [tuple(face.vertices) for face in mesh.polygons])
    steep = STEEP if len(ways) == 1 else math.cos(math.pi / len(ways)) + 0.02
    found = []
    for way in ways:
        across = UP.cross(way)
        us, zs = [p.dot(across) for p in at], [p.z for p in at]
        reach = max(abs(u) for u in us)
        for row in range(int((max(zs) - min(zs)) / apart) + 1):
            for column in range(-int(reach / apart) - 1, int(reach / apart) + 2):
                start = across * (column * apart) + UP * (min(zs) + (row + 0.5) * apart) - way * FAR
                spot, normal, index, _ = tree.ray_cast(start, way, 2 * FAR)
                if spot is not None and -normal.dot(way) > steep:
                    face = mesh.polygons[index]
                    found.append((spot, normal, min(face.vertices, key=lambda i: (at[i] - spot).length)))
    return found


def ridge(thing, apart, start):
    """Where a row of studs stands down each sleeve: along the top of each arm as it lies
    straight out at rest - its outer side when it hangs - a spot every `apart` from `start`
    out from her middle to the sleeve's end."""
    mesh = thing.data
    at = [v.co.copy() for v in mesh.vertices]
    tree = BVHTree.FromPolygons(at, [tuple(face.vertices) for face in mesh.polygons])
    reach = max(abs(p.x) for p in at)
    found = []
    for side in (1, -1):
        for step in range(int((reach - start) / apart)):
            x = side * (start + (step + 0.5) * apart)
            near = [p for p in at if abs(p.x - x) < apart]
            if not near:
                continue
            spot, normal, index, _ = tree.ray_cast(Vector((x, sum(p.y for p in near) / len(near), FAR)), -UP, 2 * FAR)
            if spot is not None:
                found.append((spot, normal, min(mesh.polygons[index].vertices, key=lambda i: (at[i] - spot).length)))
    return found


def build(scene, rig, name, thing, apart, wide, kind, ways):
    """A garment's studs as one thing in the scene, bound to her rig."""
    points, faces = shape(kind, wide)
    names = {group.index: group.name for group in thing.vertex_groups}
    at, polys, held = [], [], []
    how, _, start = ways.partition(':')
    for spot, normal, near in (ridge(thing, apart, float(start)) if how == 'ridge' else spots(thing, apart, WAY[ways])):
        turn = normal.to_track_quat('Z', 'Y')
        base = len(at)
        at += [spot + turn @ p for p in points]
        polys += [tuple(base + i for i in face) for face in faces]
        weights = [(names[w.group], w.weight) for w in thing.data.vertices[near].groups if w.weight > 0]
        held += [weights] * len(points)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(p) for p in at], [], polys)
    mesh.materials.append(None)
    mesh.update()
    made = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(made)
    groups = {}
    for index, weights in enumerate(held):
        for bone, weight in weights:
            if bone not in groups:
                groups[bone] = made.vertex_groups.new(name=bone)
            groups[bone].add([index], weight, 'REPLACE')
    made.modifiers.new('rig', 'ARMATURE').object = rig
    return made, len(at) // len(points)
