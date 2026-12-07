"""His glass face (data/character/pal.tsv): the designer's plain head set on him where the
faced heads stand - in the designer's file the one stands inside the other - a pane of dark
glass over the part of it that looks ahead, and his face drawn on the glass in lines of
light: his eyes, his glasses, his nose, his mouth, his moustache, the outline of his beard
(pal_face.py's lines, measured on a faced head). The designer's files are only read."""
import math

import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import pal
import pal_face
import table

NEON = 'neon'  # on a thing: it is a light, and shines in a picture (pal_show.py)


def surface(thing, level):
    """A thing's rounded surface to look for places on: rounded `level` times over."""
    smooth = thing.modifiers.new('look', 'SUBSURF')
    smooth.levels = level
    whole = thing.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    found = BVHTree.FromPolygons([v.co.copy() for v in whole.vertices], [tuple(face.vertices) for face in whole.polygons])
    thing.to_mesh_clear()
    thing.modifiers.remove(smooth)
    return found


def ahead(head, chin, within):
    """What of a head looks ahead: the box (across, up) of its faces above the chin that
    face the front within so many degrees."""
    most = math.cos(math.radians(within))
    seen = [head.data.vertices[i].co for face in head.data.polygons if -face.normal.y > most and face.center.z > chin for i in face.vertices]
    return (min(p.x for p in seen), max(p.x for p in seen)), (min(p.z for p in seen), max(p.z for p in seen))


def pane(scene, skin, across, up):
    """The glass: an oval sheet lying on the head's front, a little before it."""
    _, stand, colour, solid, rough, _ = table.one(pal.rows(), 'pane')
    at = ((across[0] + across[1]) / 2, (up[0] + up[1]) / 2)
    wide, tall = across[1] - across[0], up[1] - up[0]
    held = bmesh.new()
    spokes, bands = 72, 14
    known = [pal.front(skin, at[0], at[1])]

    def laid(x, z):
        """A place of the sheet: on the head there, or as far forward as the last was."""
        known[0] = pal.front(skin, x, z) or known[0]
        return held.verts.new((x, known[0] - float(stand), z))
    middle = laid(*at)
    rings = []
    for band in range(1, bands + 1):
        rings.append([laid(at[0] + wide / 2 * band / bands * math.cos(2 * math.pi * k / spokes), at[1] + tall / 2 * band / bands * math.sin(2 * math.pi * k / spokes)) for k in range(spokes)])
    for k in range(spokes):
        held.faces.new((middle, rings[0][k], rings[0][(k + 1) % spokes]))
        for band in range(bands - 1):
            held.faces.new((rings[band][k], rings[band + 1][k], rings[band + 1][(k + 1) % spokes], rings[band][(k + 1) % spokes]))
    bmesh.ops.recalc_face_normals(held, faces=held.faces[:])
    mesh = bpy.data.meshes.new('glass-face')
    held.to_mesh(mesh)
    held.free()
    for face in mesh.polygons:
        face.use_smooth = True
    look = pal.toned('glass-face', colour, float(solid))
    look.roughness, look.metallic = float(rough), 0.0
    mesh.materials.append(look)
    made = bpy.data.objects.new('glass-face', mesh)
    scene.collection.objects.link(made)
    return made, pal_face.ring(at, wide, tall, 96)


def lights(scene, grounds, lines):
    """His face's lines as tubes of light lying on the first of the grounds a place of them
    meets (the glass, then the head round it): one thing a colour. A place that falls past
    the side of his head stays as far forward as the last on it."""
    thick, lift = (float(cell) for cell in table.one(pal.rows(), 'tube'))
    wanted = table.one(pal.rows(), 'draw')
    by_colour = {}
    for name, line in lines.items():
        if name.split('-')[0] in wanted:
            by_colour.setdefault(pal_face.colour(name), []).append((name, line))
    out = []
    for colour, mine in by_colour.items():
        curve = bpy.data.curves.new('light-%s' % colour.lstrip('#'), 'CURVE')
        curve.dimensions, curve.bevel_depth, curve.bevel_resolution, curve.use_fill_caps = '3D', thick / 2, 3, True
        for name, line in mine:
            depth = [next((d for d in (pal.front(ground, x, z) for ground in grounds) if d is not None), None) for x, z in line]
            known = next((d for d in depth if d is not None), None)
            if known is None:
                continue
            spline = curve.splines.new('POLY')
            spline.points.add(len(line) - 1)
            for point, (x, z), d in zip(spline.points, line, depth):
                known = d if d is not None else known
                point.co = (x, known - lift, z, 1.0)
            spline.use_cyclic_u = pal_face.closed(name) or name == 'rim'
        look = pal.toned(curve.name, colour)
        look.roughness = 1.0
        curve.materials.append(look)
        made = bpy.data.objects.new(curve.name, curve)
        made[NEON] = True
        scene.collection.objects.link(made)
        out.append(made)
    return out


def made():
    """Him with the glass face, in a scene of his own: his body, the plain head on it, the
    pane, the lights. Everything of him, and what was measured."""
    plain, like = table.one(pal.rows(), 'glass')
    faced = pal.made(like)  # the face he is given: where it stands on him, and its measures
    mark, move = pal_face.marks(faced), faced['move'].copy()
    key, body_name = table.one(pal.rows(), 'who')[0], table.one(pal.rows(), 'body')[0]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = '%s-head-glass' % key
    body = pal.stood(scene, body_name)[0]
    head = pal.stood(scene, plain)[0]
    head.data.materials.clear()
    head.data.materials.append(body.material_slots[0].material)
    _, drawn, chin = pal.seated(head, body, move)
    smooth = head.modifiers.new('round', 'SUBSURF')
    smooth.levels = smooth.render_levels = int(pal.number('round'))
    for face in head.data.polygons:
        face.use_smooth = True
    bpy.context.view_layer.update()
    skin = surface(head, 3)
    point = [v.co.copy() for v in head.data.vertices]
    _, up = ahead(head, max(chin, mark['chin']), float(table.one(pal.rows(), 'pane')[0]))
    reach = pal_face.side(point, mark['level']) * float(table.one(pal.rows(), 'pane')[5])  # as wide as his face is at his eyes, less its edge
    across = (-reach, reach)
    glass, rim = pane(scene, skin, across, up)
    lines = pal_face.lines(mark, point)
    lines['rim'] = rim
    glow = lights(scene, [surface(glass, 0), skin], lines)
    low, high = pal.box([body, head])
    head_low, head_high = pal.box([head])
    body = pal.welded(body, head)
    bpy.context.view_layer.update()
    return {'scene': scene, 'body': body, 'glass': glass, 'light': glow, 'mark': mark, 'move': move, 'drawn': drawn, 'chin': chin, 'pane': (across, up),
            'box': (low, high), 'head': (head_low, head_high), 'point': point, 'eye': [], 'glasses': None}
