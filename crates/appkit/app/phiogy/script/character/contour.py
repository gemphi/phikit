"""The face's outline as the drawings draw it: where the skin turns away from the viewer.
From a given view, an edge of the finished (subdivided) skin is on the outline when one face
beside it looks toward the viewer and the other away; it is drawn when nothing of the skin
stands in front of it. This is the jaw's line against the neck as well as the cheek against
the background - the line a pencil puts down - not only the silhouette."""
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def visible(obj, view, front=-0.03):
    """The visible outline of a mesh seen looking along `view` (model space): segments, each two
    ends of (point, weights by bone without `DEF-`), every point in front of the neck
    (`y < front`, the face looks toward -y)."""
    graph = bpy.context.evaluated_depsgraph_get()
    shown = obj.evaluated_get(graph)
    mesh = shown.to_mesh()
    world = shown.matrix_world
    point = [world @ v.co for v in mesh.vertices]
    turn = world.to_3x3().inverted_safe().transposed()
    facing = [(turn @ face.normal).normalized().dot(view) for face in mesh.polygons]
    group = {g.index: g.name.removeprefix('DEF-') for g in obj.vertex_groups if g.name.startswith('DEF-')}
    held = [{group[g.group]: g.weight for g in v.groups if g.group in group and g.weight > 1e-4} for v in mesh.vertices]
    tree = BVHTree.FromPolygons(point, [list(face.vertices) for face in mesh.polygons])
    beside = {}
    for face in mesh.polygons:
        for key in face.edge_keys:
            beside.setdefault(key, []).append(face.index)
    out = []
    for (a, b), faces in beside.items():
        if len(faces) != 2 or facing[faces[0]] * facing[faces[1]] >= 0:
            continue
        middle = (point[a] + point[b]) / 2
        if middle.y >= front:
            continue
        hit = tree.ray_cast(middle - view * 1.0, view, 2.0)
        if hit[0] is not None and hit[3] < 1.0 - 0.0015:
            continue
        out.append(((point[a].copy(), held[a]), (point[b].copy(), held[b])))
    shown.to_mesh_clear()
    return out


def mix(one, two, t):
    """A point between two ends, its weights mixed as its place is."""
    (pa, ha), (pb, hb) = one, two
    return pa + (pb - pa) * t, {bone: ha.get(bone, 0.0) * (1 - t) + hb.get(bone, 0.0) * t for bone in {*ha, *hb}}


def across(segments, z):
    """Where the outline crosses a height: points, each (point, weights)."""
    out = []
    for one, two in segments:
        za, zb = one[0].z, two[0].z
        if (za - z) * (zb - z) <= 0 and za != zb:
            out.append(mix(one, two, (z - za) / (zb - za)))
    return out


def jaw(segments, heights, start):
    """The face's outline down each side, followed from `start` (a height where only the cheek
    is on the outline) to the other heights, at each the crossing nearest across to the one
    before: so the line kept is the jaw's, not the neck's behind it. Returns, per side, a list
    of (height, point, weights) in the order of `heights`."""
    out = {}
    for side in (1, -1):
        picked = {}
        here = [p for p in across(segments, start) if p[0].x * side > 0]
        if not here:
            out[side] = []
            continue
        first = max(here, key=lambda p: abs(p[0].x))
        picked[start] = first
        for run in (sorted([h for h in heights if h < start], reverse=True), sorted([h for h in heights if h > start])):
            last = first
            for z in run:
                near = [p for p in across(segments, z) if p[0].x * side > 0]
                if not near:
                    break
                last = min(near, key=lambda p: abs(abs(p[0].x) - abs(last[0].x)))
                picked[z] = last
        out[side] = [(z, *picked[z]) for z in heights if z in picked]
    return out
