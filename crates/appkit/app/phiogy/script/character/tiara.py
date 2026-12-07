"""A tiara on her head (a look table's `tiara` rows): a band of stones laid over the front of
her hair, standing in arches, a teardrop pearl hanging in each arch (the court portraits of
the client's pictures, 5 December 2026). It is laid on her hair and skin as they are at rest
and rides her head as her hat does (settle.py keeps it out of her head's skin alone).

    tiara  name  under  span  arches  rise  bead  [pendant]
        its band `under` (metres) below the top of her head, `span` degrees either side of her
        middle; `arches` arches standing `rise` above the band; stones `bead` across (radius);
        a teardrop of radius `pendant` hanging in each arch.

It makes two things, the stones (`look <name> ...`) and the drops (`look <name>-drop ...`).
"""
import math

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import pearl_strand
import table

ROW = 'tiara'          # a look table's rows of it
NAME = 'tiara-%s'      # the things it makes, by name
SKIN = 'skin'          # her head's skin, whose bone it rides
HAIR = 'hair'          # the source's folder of her hair
ROUND = 64             # the steps along its band and each arch
OFF = 0.002            # metres between a stone and her hair
CAP = 0.08             # metres below the top of her head read for its middle
SPHERE = (8, 5)        # a stone's segments round and up


def designs(look):
    """A look's tiaras: name to its measures."""
    return {name: {'under': float(under), 'span': math.radians(float(span)), 'arches': int(arches), 'rise': float(rise), 'bead': float(bead), 'pendant': float(rest[0]) if rest else 0.0}
            for name, under, span, arches, rise, bead, *rest in table.of(table.rows(look), ROW)}


def head(rig):
    """Her head as it is at rest (her skin and the hair she shows): its points and faces."""
    source = table.source()
    hair = {one['key'] for one in source['part'] if one['folder'] == HAIR}
    things = [thing for thing in bpy.data.objects if thing.type == 'MESH' and not thing.hide_render and (thing.name == SKIN or thing.name in hair)]
    was, rig.data.pose_position = rig.data.pose_position, 'REST'
    bpy.context.view_layer.update()
    points, faces = [], []
    for thing in things:
        seen = thing.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mesh = seen.to_mesh()
        base = len(points)
        points += [seen.matrix_world @ v.co for v in mesh.vertices]
        faces += [tuple(base + i for i in p.vertices) for p in mesh.polygons]
        seen.to_mesh_clear()
    rig.data.pose_position = was
    bpy.context.view_layer.update()
    return points, faces


def on_head(points, faces):
    """Where a stone lies on her at rest, by the angle round her head (0 before her), how high
    and how big: on the outside of her hair, off it by its size."""
    tree = BVHTree.FromPolygons(points, faces)
    top = max(p.z for p in points)
    cap = [p for p in points if p.z > top - CAP]
    middle = Vector((0.0, sum(p.y for p in cap) / len(cap), 0.0))

    def at(angle, high, size):
        way = Vector((math.sin(angle), -math.cos(angle), 0.0))  # she faces -y
        start = Vector((middle.x, middle.y, high)) + way * 0.3
        hit = tree.ray_cast(start, -way)
        return None if hit[0] is None else hit[0] + way * (size + OFF)
    return at, top


def laid(design, at, top):
    """Where its stones lie (the band, then the arches) and its drops hang."""
    band = top - design['under']
    span, count, step = design['span'], design['arches'], 2 * design['bead']
    line = [at(-span + 2 * span * k / ROUND, band, design['bead']) for k in range(ROUND + 1)]
    stones = pearl_strand.spaced([p for p in line if p is not None], step, closed=False)
    drops = []
    for arch in range(count):
        left, right = -span + 2 * span * arch / count, -span + 2 * span * (arch + 1) / count
        curve = [at(left + (right - left) * k / ROUND, band + design['rise'] * math.sin(math.pi * k / ROUND), design['bead']) for k in range(ROUND + 1)]
        stones += pearl_strand.spaced([p for p in curve if p is not None], step, closed=False)
        if design['pendant']:
            drop = at((left + right) / 2, band + design['rise'] * 0.45, design['pendant'])
            drops += [drop] if drop is not None else []
    return stones, drops


def thing(scene, name, spots, radius, tall, bone):
    """Stones (or drops, `tall` times as long as wide) at spots, one thing riding a bone."""
    mesh = bpy.data.meshes.new(name)
    made = bmesh.new()
    for spot in spots:
        one = bmesh.ops.create_uvsphere(made, u_segments=SPHERE[0], v_segments=SPHERE[1], radius=radius)
        bmesh.ops.scale(made, vec=(1.0, 1.0, tall), verts=one['verts'])
        bmesh.ops.translate(made, vec=spot, verts=one['verts'])
    for face in made.faces:
        face.smooth = True
    made.to_mesh(mesh)
    made.free()
    mesh.materials.append(None)
    out = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(out)
    out.vertex_groups.new(name=bone).add(list(range(len(mesh.vertices))), 1.0, 'REPLACE')
    return out


def build(scene, rig, body, look):
    """Every tiara of a look in the scene, riding her head's bone. Name to the thing."""
    import settle
    made_of, out = designs(look), {}
    if not made_of:
        return out
    points, faces = head(rig)
    at, top = on_head(points, faces)
    bone = settle.ridden(bpy.data.objects[SKIN])
    for name, design in made_of.items():
        stones, drops = laid(design, at, top)
        out[name] = thing(scene, NAME % name, stones, design['bead'], 1.0, bone)
        if drops:
            out[name + '-drop'] = thing(scene, NAME % (name + '-drop'), drops, design['pendant'], pearl_strand.TEAR, bone)
        for made in out.values():
            if not any(mod.type == 'ARMATURE' for mod in made.modifiers):
                made.modifiers.new('rig', 'ARMATURE').object = rig
        print('tiara %-8s %3d stones in %d arches, %d drops, riding %s' % (name, len(stones), design['arches'], len(drops), bone), flush=True)
    return out
