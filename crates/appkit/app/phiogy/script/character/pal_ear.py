"""His ears (data/character/pal.tsv's `ear-of` row): the phigal's own. Hers are found on her
body as it rests - the part of her head that stands out sideways past her skull - and set on
him where his own ears are found the same way, sized by the two skulls' widths there; his
own are hidden under them. A head with no ears gets none. Her file is only read."""
import bpy
import bmesh
from mathutils import Matrix, Vector

import pal
import table

X = Vector((1.0, 0.0, 0.0))


def found(point, faces, crown):
    """An ear on a head, told from its points (x his or her left): the faces that are the
    ear and its root, the middle of its root on the skull, how tall it is, and how far from
    the middle of the head the skull lies there. Nothing where the head has no ear."""
    near, most, inset, grow = pal.number('ear'), pal.number('ear', 1), pal.number('ear-root'), pal.number('ear-root', 1)
    head = [index for index, p in enumerate(point) if p.z > crown - pal.number('ear-head')]
    widest = max((point[index] for index in head), key=lambda p: p.x)
    part = [point[index] for index in head if point[index].x > widest.x - near]
    low, high = min(p.z for p in part) - grow, max(p.z for p in part) + grow
    if high - low - 2 * grow > most:
        return None
    back, fore = max(p.y for p in part) + grow, min(p.y for p in part) - grow
    over = [point[index].x for index in head if high < point[index].z < high + 2 * grow and fore < point[index].y < back]
    side = max(over) if over else widest.x - near
    inside = {index for index in head if low < point[index].z < high and fore < point[index].y < back and point[index].x > side - inset}
    mine = [face for face in faces if all(index in inside for index in face)]
    proud = {index for index in inside if point[index].x > side + inset}
    return {'face': mine, 'root': Vector((side, (back + fore) / 2, (low + high) / 2)), 'tall': high - low, 'side': side, 'proud': proud}


def worn(scene, his):
    """Her ears on him: the things (none where his head has no ears), and what was measured."""
    file, name = table.one(pal.rows(), 'ear-of')
    body = his['body']
    mine = found(his['fine'], [tuple(face.vertices) for face in body.data.polygons], max(p.z for p in his['fine']))
    if mine is None:
        return [], None
    model = pal.fetched(table.source()['work'] / file, [name])[0]
    scene.collection.objects.link(model)
    bpy.context.view_layer.update()
    whole = model.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    point = [model.matrix_world @ v.co for v in whole.vertices]
    hers = found(point, [tuple(face.vertices) for face in whole.polygons], max(p.z for p in point))
    size = mine['side'] / hers['side']
    held = bmesh.new()
    made = {}
    for face in hers['face']:
        for index in face:
            if index not in made:
                made[index] = held.verts.new(mine['root'] + (point[index] - hers['root']) * size)
        held.faces.new([made[index] for index in face])
    model.to_mesh_clear()
    bpy.data.objects.remove(model)
    bpy.data.orphans_purge(do_recursive=True)
    bmesh.ops.recalc_face_normals(held, faces=held.faces[:])
    mesh = bpy.data.meshes.new('ear-L')
    held.to_mesh(mesh)
    held.free()
    mesh.materials.append(body.data.materials[0])
    for face in mesh.polygons:
        face.use_smooth = True
    left = bpy.data.objects.new('ear-L', mesh)
    right = bpy.data.objects.new('ear-R', mesh.copy())
    right.data.transform(Matrix.Scale(-1.0, 4, X))
    right.data.flip_normals()
    for thing in (left, right):
        scene.collection.objects.link(thing)
    # His own ears are not shown under hers: what of them stands out past his skull, each side.
    hidden = body.vertex_groups.new(name='pal-eared')
    crown, inset = max(q.z for q in his['fine']), pal.number('ear-root')
    own = mine['proud'] | {index for index, p in enumerate(his['fine']) if p.x < 0 and abs(p.z - mine['root'].z) < mine['tall'] / 2 and abs(p.y - mine['root'].y) < 0.05 and -p.x > mine['side'] + inset and p.z > crown - pal.number('ear-head')}
    hidden.add(sorted(own), 1.0, 'REPLACE')
    mask = body.modifiers.new('eared', 'MASK')
    mask.vertex_group, mask.invert_vertex_group = hidden.name, True
    return [left, right], {'his': mine['tall'], 'hers': hers['tall'], 'size': size, 'side': (mine['side'], hers['side'])}
