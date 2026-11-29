"""A part as it is written: its mesh as Blender makes it (every modifier, the rig at rest),
one mesh for each of its looks, with the weights that bind it to the rig. USD's space:
y up, the front towards +z, metres."""
import bpy

import table


def up(v):
    """Blender's point (z up, the front -y) as USD's (y up, the front +z)."""
    return (v[0], v[2], -v[1])


def level(part, wanted):
    """Set how finely a part is made: `file` leaves its Subdivision modifier as it is."""
    for m in part.modifiers:
        if m.type == 'SUBSURF' and wanted != 'file':
            m.levels, m.show_viewport = int(wanted), int(wanted) > 0


def made(part, known, deform, head):
    """A part's meshes, by look: each its points, normals, faces and, for each point, up to four
    (bone, weight). `known` the looks' names by material, `deform` the rig's bones that shape
    a mesh, `head` the bone a point with no weight follows."""
    graph = bpy.context.evaluated_depsgraph_get()
    shown = part.evaluated_get(graph)
    mesh = shown.to_mesh()
    world = shown.matrix_world
    turn = world.to_3x3().inverted_safe().transposed()
    group = {g.index: g.name for g in part.vertex_groups if g.name in deform}
    look = [table.look_name(slot.material.name, known) if slot.material else 'look' for slot in part.material_slots] or ['look']
    colour = {table.look_name(slot.material.name, known): tuple(slot.material.diffuse_color[:3]) for slot in part.material_slots if slot.material}
    out = {}
    for polygon in mesh.polygons:
        name = look[min(polygon.material_index, len(look) - 1)]
        one = out.setdefault(name, {'point': [], 'normal': [], 'weight': [], 'count': [], 'index': [], 'at': {}, 'colour': colour.get(name, (0.7, 0.7, 0.7))})
        one['count'].append(len(polygon.vertices))
        for v in polygon.vertices:
            if v not in one['at']:
                vertex = mesh.vertices[v]
                one['at'][v] = len(one['point'])
                one['point'].append(up(world @ vertex.co))
                one['normal'].append(up((turn @ vertex.normal).normalized()))
                held = sorted(((group[g.group], g.weight) for g in vertex.groups if g.group in group and g.weight > 1e-4), key=lambda b: -b[1])[:4]
                total = sum(w for _, w in held)
                one['weight'].append([(b, w / total) for b, w in held] if total else [(head, 1.0)])
            one['index'].append(one['at'][v])
    shown.to_mesh_clear()
    for one in out.values():
        del one['at']
    return out


def triangles(meshes):
    """How many triangles meshes come to."""
    return sum(n - 2 for one in meshes.values() for n in one['count'])


# The lips are the faces inside the modeller's seam loop; the rest of the make-up is laid
# as a smooth gradient by makeup.py.


def lips(skin):
    """The faces of the lips, edge to edge: the modeller marked the vermilion's border as
    the seam loop at the mouth - the only seams the file has - so the lips are the faces a
    flood from the mouth's middle reaches without crossing a seam. Nothing is drawn by hand,
    and under the Subdivision modifier the border renders as the loop's own smooth curve."""
    mesh = skin.data
    lip = {g.index for g in skin.vertex_groups if g.name.startswith('DEF-lip')}
    pull = {v.index: sum(g.weight for g in v.groups if g.group in lip) for v in mesh.vertices}
    seed = max(mesh.polygons, key=lambda f: sum(pull[v] for v in f.vertices) / len(f.vertices))
    wall = {tuple(sorted(e.vertices)) for e in mesh.edges if e.use_seam}
    touch = {}
    for face in mesh.polygons:
        for key in face.edge_keys:
            touch.setdefault(tuple(sorted(key)), []).append(face.index)
    found, stack = {seed.index}, [seed.index]
    while stack:
        at = stack.pop()
        for key in mesh.polygons[at].edge_keys:
            key = tuple(sorted(key))
            if key in wall:
                continue
            for other in touch[key]:
                if other not in found:
                    found.add(other)
                    stack.append(other)
    return found


def zones(skin):
    """Mark the lips on the skin as a material of their own, by the file's own seam loop."""
    if 'Make-up lip' in skin.data.materials:
        return
    worn = bpy.data.materials.get('Make-up lip') or bpy.data.materials.new('Make-up lip')
    worn.diffuse_color = tuple(skin.material_slots[0].material.diffuse_color) if skin.material_slots else (0.8, 0.5, 0.5, 1.0)
    skin.data.materials.append(worn)
    slot = len(skin.material_slots) - 1
    found = lips(skin)
    for index in found:
        skin.data.polygons[index].material_index = slot
    print('lips: %d faces, edge to edge along the seam loop' % len(found))