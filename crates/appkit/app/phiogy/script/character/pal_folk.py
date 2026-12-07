"""The Acro Show riding lady's folk costume (data/character/pal-folk.tsv): every piece cut from
her own skin as she stands - by the bones it is made of, the heights it keeps between, its width
and its length along a limb - on smooth lines through her skin's faces (pal_wear.sliced), stood
off her by its ease and, on a limb, its puff; and a straw hat set on her head by measure. Her
rest places are read in her own rig's frame, so she may stand anywhere, turned. Nothing is
saved into her file.

    import pal_folk; pal_folk.dressed(scene, rig, body)"""
import math
from fnmatch import fnmatchcase

import bpy
import bmesh
from mathutils import Vector

import pal
import pal_wear
import table

Z = Vector((0.0, 0.0, 1.0))


def rows():
    return table.rows('pal-folk')


def pieces():
    """The pieces, in the table's order: name to what it is told by."""
    told = rows()
    out = {}
    for name, colour, ease, thick, rough in table.of(told, 'piece'):
        out[name] = {'colour': colour, 'ease': float(ease), 'thick': float(thick), 'rough': float(rough), 'part': [], 'above': None,
                     'below': None, 'along': None, 'across': None, 'puff': None}
    for name, *patterns in table.of(told, 'part'):
        out[name]['part'] = patterns
    for word in ('above', 'below'):
        for name, bone, end, off in table.of(told, word):
            out[name][word] = (bone, end, float(off))
    for name, limb, start, end in table.of(told, 'along'):
        out[name]['along'] = (limb, float(start), float(end))
    for name, inner, outer in table.of(told, 'across'):
        out[name]['across'] = (float(inner), float(outer))
    for name, limb, swell, end in table.of(told, 'puff'):
        out[name]['puff'] = (limb, float(swell), float(end))
    return out


def rest_of(rig, bone, end):
    """A bone's head or tail at rest, in her own frame."""
    held = rig.data.bones[bone]
    return (held.head_local if end == 'head' else held.tail_local).copy()


def limb_of(rig, name, side):
    near, far = next((a, b) for limb, a, b in table.of(rows(), 'limb') if limb == name)
    return rest_of(rig, near.replace('?', side), 'head'), rest_of(rig, far.replace('?', side), 'head')


def share_on(rig, limb, r):
    """How far along a limb a place lies (0 its near end, 1 its far), and the limb's length."""
    near, far = limb_of(rig, limb, 'L' if r.x > 0 else 'R')
    way = far - near
    return (r - near).dot(way) / way.length_squared, way.length


def past(rig, piece, r, weight):
    """How far past the piece's edge a place lies (below 0 inside): its bones (as a share, made
    a length by pal_wear.gauged), and in metres its heights, width and length along a limb."""
    metric = []
    if piece['above']:
        bone, end, off = piece['above']
        metric.append(rest_of(rig, bone, end).z + off - r.z)
    if piece['below']:
        bone, end, off = piece['below']
        metric.append(r.z - (rest_of(rig, bone, end).z + off))
    if piece['across']:
        inner, outer = piece['across']
        metric.append(max(abs(r.x) - outer, inner - abs(r.x)))
    if piece['along']:
        limb, start, end = piece['along']
        share, length = share_on(rig, limb, r)
        if share > 0 or start > 0:
            metric.append(max((start - share) * length if start > 0 else -1.0, (share - end) * length))
    return 0.5 - weight, (max(metric) if metric else None)


def cut(scene, rig, body, shown, name, piece):
    """One piece cut from her skin as she stands and stood off it."""
    point, _, faces = shown
    into = rig.matrix_world.inverted() @ body.matrix_world
    rest = [into @ v.co for v in body.data.vertices]
    names = [group.name for group in body.vertex_groups]
    held = bmesh.new()
    at_rest = held.verts.layers.float_vector.new('rest')
    verts = []
    for index, p in enumerate(point):
        v = held.verts.new(p)
        v[at_rest] = rest[index]
        verts.append(v)
    for face in faces:
        try:
            held.faces.new([verts[index] for index in face])
        except ValueError:
            continue
    weight, metric = {}, {}
    for index, v in enumerate(verts):
        mine = sum(g.weight for g in body.data.vertices[index].groups if any(fnmatchcase(names[g.group], pattern) for pattern in piece['part']))
        weight[v], metric[v] = past(rig, piece, rest[index], mine)
    value = pal_wear.gauged(held, weight)
    for v in verts:
        if metric[v] is not None:
            value[v] = max(value[v], metric[v])
    pal_wear.sliced(held, value, 0.0)
    bmesh.ops.delete(held, geom=[face for face in held.faces if sum(value[v] for v in face.verts) >= 0], context='FACES')
    bmesh.ops.delete(held, geom=[v for v in held.verts if not v.link_faces], context='VERTS')
    held.normal_update()
    for v, way in [(v, v.normal.copy()) for v in held.verts]:
        off = piece['ease']
        if piece['puff']:
            limb, swell, end = piece['puff']
            share, _ = share_on(rig, limb, v[at_rest])
            reach = piece['along'][2] if piece['along'] else 1.0
            if share > 0:
                s = min(share / reach, 1.0)
                off += end * s + (swell - end) * math.sin(math.pi * s) * (1 - 0.5 * s)
        v.co += way * off
    mesh = bpy.data.meshes.new('folk-%s' % name)
    held.to_mesh(mesh)
    held.free()
    mesh.materials.append(pal_wear.toned('folk-%s' % name, piece['colour'], piece['rough']))
    for poly in mesh.polygons:
        poly.use_smooth = True
    thing = bpy.data.objects.new('folk-%s' % name, mesh)
    scene.collection.objects.link(thing)
    solid = thing.modifiers.new('thick', 'SOLIDIFY')
    solid.thickness, solid.offset, solid.thickness_clamp = piece['thick'], -1.0, pal.number('clamp')
    smooth = thing.modifiers.new('round', 'SUBSURF')
    smooth.levels = smooth.render_levels = 1
    return thing


def hat(scene, rig, heads):
    """The straw hat on her head: a crown over the top of her head and hair, a band round it,
    a flat brim, tilted as her head is."""
    brim, crown, tall, down, straw, band_colour, band = (float(cell) if not cell.startswith('#') else cell for cell in table.one(rows(), 'hat'))
    head = rig.pose.bones['DEF-spine.006']
    turn = (rig.matrix_world.to_3x3() @ head.matrix.to_3x3()).normalized()
    up = (turn @ Vector((0.0, 1.0, 0.0))).normalized()
    middle = rig.matrix_world @ head.head
    graph = bpy.context.evaluated_depsgraph_get()
    top = 0.2
    for thing in heads:  # the top of her head and hair as she now stands
        mesh = thing.evaluated_get(graph).to_mesh()
        top = max([top] + [(thing.matrix_world @ v.co - middle).dot(up) for v in mesh.vertices])
        thing.to_mesh_clear()
    seat = middle + up * (top - down)
    held = bmesh.new()
    pal_wear.ball(held, Vector((0.0, 0.0, 0.0)), (brim, brim, 0.006), 0, 32, 4)
    pal_wear.ball(held, Vector((0.0, 0.0, tall * 0.5)), (crown, crown * 0.92, tall * 0.5), 0, 28, 10)
    pal_wear.ball(held, Vector((0.0, 0.0, band * 0.5)), (crown * 1.02, crown * 0.94, band * 0.5), 1, 28, 4)
    made = pal_wear.placed(scene, 'folk-hat', held, [pal_wear.toned('folk-straw', straw, 0.8), pal_wear.toned('folk-hat-band', band_colour, 0.5)])
    place = Z.rotation_difference(up).to_matrix().to_4x4()
    place.translation = seat
    made.matrix_world = place
    return made


def dressed(scene, rig, body, heads):
    """Her whole costume, made on her as she now stands: the things."""
    import sheath
    shown = sheath.shown(body)
    made = [cut(scene, rig, body, shown, name, piece) for name, piece in pieces().items()]
    made.append(hat(scene, rig, heads))
    print('pal_folk: %s' % ', '.join(thing.name for thing in made), flush=True)
    return made
