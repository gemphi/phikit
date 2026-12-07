"""His skin (data/character/pal.tsv): a phigal skin tone on all of him, and his own paint on
his face - a short stubble beard and moustache, his brows, his lips - laid on the measures
of the head he wears (pal_face.py). The paint is in the skin's own faces: they are halved
until one is the size of a stubble dot, and each takes one of a few looks; a beard is dots
on a shadow, thinning out at its edge."""
import math
import random

import bpy

import pal
import pal_face
import table
import usd

LOOK = ('skin', 'shade', 'stubble', 'lip', 'brow')
HALVED = None  # how often his skin's faces are halved, where a run asks other than the table's (the cast's small pictures)


def mixed(a, b, share):
    return tuple(x + (y - x) * share for x, y in zip(a, b))


def tones():
    """The skins he can be given: the tones the phigal faces wear (phigal.tsv's `skin`
    colours), each once, lightest first as they are told there."""
    return list(dict.fromkeys(colour for _, look, colour in table.of(table.rows('phigal'), 'colour') if look == 'skin'))


def looks(skin=None):
    """His skin's looks, in LOOK's order: the tone (the one given, else the table's), the
    beard's shadow, a dot of stubble, his lips, his brows."""
    rows = pal.rows()
    tone = usd.hexed(skin or table.one(rows, 'skin')[0])
    dot = usd.hexed(table.one(rows, 'stubble')[0])
    lip, how = table.one(rows, 'lip-colour')
    colour = {'skin': tone, 'shade': mixed(tone, dot, pal.number('shade')), 'stubble': dot, 'lip': mixed(tone, usd.hexed(lip), float(how)), 'brow': usd.hexed(table.one(rows, 'brow-colour')[0])}
    out = []
    for word in LOOK:
        look = bpy.data.materials.get('pal-%s' % word) or bpy.data.materials.new('pal-%s' % word)  # given another skin, the same looks change colour
        look.diffuse_color, look.roughness = (*colour[word], 1.0), 0.6
        out.append(look)
    return out


def fine(body):
    """His skin's faces halved, as often as the table says: its rounding made its own."""
    level = int(pal.number('level')) if HALVED is None else HALVED
    for held in body.modifiers:
        if held.type == 'SUBSURF':
            held.levels, held.show_viewport = level, True  # the designer shows a rounding only in a render
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    graph.update()
    mesh = bpy.data.meshes.new_from_object(body.evaluated_get(graph))
    for held in list(body.modifiers):
        if held.type == 'SUBSURF':
            body.modifiers.remove(held)
    body.data = mesh
    for face in mesh.polygons:
        face.use_smooth = True
    return mesh


def toned(body, skin=None):
    """All of him in the skin's tone alone: a head with no face to paint. His skin's faces
    are halved all the same, so what is cut from it for him to wear is cut as fine."""
    fine(body)
    tone = looks(skin)[0]
    body.data.materials.clear()
    body.data.materials.append(tone)
    return tone


def painted(body, mark, dots=None, skin=None):
    """His skin painted: every face of it one of the looks. How many faces took each.
    `dots`: how many of a beard's faces are stubble (none given: the table's; 0: no beard is
    painted - he wears one of hair, pal_beard.py)."""
    mesh = fine(body)
    mesh.materials.clear()
    for look in looks(skin):
        mesh.materials.append(look)
    dots, thin = pal.number('stubble', 1) if dots is None else dots, pal.number('stubble', 2)
    level, mouth, base, half, axis = mark['level'], mark['mouth'], mark['base'], mark['half'], mark['axis']
    over, under = (level - mouth) * pal.number('lip'), (level - mouth) * pal.number('lip', 1)
    fore = mark['fore']  # the foremost of his face: how far round a place is, is told from there to his ear
    reach = pal.number('reach')
    corner = half * pal.number('moustache')
    lip_round = math.atan2(corner, axis - fore) / (math.pi / 2)
    upper, chin = pal_face.beard(mark, lip_round)
    throat = chin - pal.number('throat')
    band, past = pal.number('brow-band'), pal.number('brow-band', 1)
    chance = random.Random(int(pal.number('seed')))
    count = dict.fromkeys(LOOK, 0)
    for face in mesh.polygons:
        p = face.center
        word = 'skin'
        if p.z > throat and p.y < axis:
            round_ = math.atan2(abs(p.x), axis - p.y) / (math.pi / 2)
            lens = 1.0 - (p.x / half) ** 2 if half and abs(p.x) < half else -1.0
            edge = upper(round_)
            if lens > 0 and mouth - under * lens < p.z < mouth + over * lens and face.normal.y < 0:
                word = 'lip'
            elif dots > 0 and round_ <= reach and p.z < edge:
                thick = min(1.0, (edge - p.z) / thin, (p.z - throat) / thin, (reach - round_) * (axis - fore) / thin)
                roll = chance.random()
                word = 'stubble' if roll < dots * thick else ('shade' if roll < thick else 'skin')
            else:
                for eye in mark['eye'].values():
                    wide, tall = eye['wide'] * (1 + 2 * past), eye['tall'] * band
                    u = (p.x - eye['at'].x) / (wide / 2)
                    line = mark['brow'] - tall * 0.5 * u * u  # a brow bows down toward its ends
                    if abs(u) < 1 and abs(p.z - line) < tall / 2 * (1 - 0.5 * u * u) and face.normal.y < -0.3:
                        word = 'brow'
        face.material_index = LOOK.index(word)
        count[word] += 1
    mesh.update()
    return count


def lidded(scene, his):
    """His eyelids: over each eye an upper and a lower lid of his skin, close on the ball,
    open by the table's angles before it (above and below straight ahead), and a dark line
    of lashes along the upper lid's edge. A bare ball in a socket stares; a lidded eye looks."""
    import bmesh
    from mathutils import Vector
    up, low, proud = (float(cell) for cell in table.one(pal.rows(), 'eyelid'))
    skin = his['body'].data.materials[0]
    lash = next(look for look in his['body'].data.materials if look.name.startswith('pal-brow'))
    made = []
    for ball in his['eye']:
        corners = [ball.matrix_world @ Vector(corner) for corner in ball.bound_box]
        centre = sum(corners, Vector()) / 8
        r = (max(c.x for c in corners) - min(c.x for c in corners)) / 2 * (1 + proud)

        def on(across, about, r=r, centre=centre):
            """A place on the lid's ball: `across` from his left to his right of the eye,
            `about` the angle up from straight ahead."""
            return centre + Vector((r * math.cos(across), -r * math.sin(across) * math.cos(about), r * math.sin(across) * math.sin(about)))
        held = bmesh.new()
        edge = []
        for start, end in ((math.radians(up), math.radians(125)), (math.radians(-125), math.radians(-low))):
            rows = [[held.verts.new(on(math.radians(12 + 156 * a / 24), start + (end - start) * b / 10)) for a in range(25)] for b in range(11)]
            for b in range(10):
                for a in range(24):
                    held.faces.new((rows[b][a], rows[b][a + 1], rows[b + 1][a + 1], rows[b + 1][a]))
            edge = edge or [v.co.copy() for v in rows[0]]
        bmesh.ops.recalc_face_normals(held, faces=held.faces[:])
        mesh = bpy.data.meshes.new('lid-%s' % ball.name)
        held.to_mesh(mesh)
        held.free()
        mesh.materials.append(skin)
        for face in mesh.polygons:
            face.use_smooth = True
        lid = bpy.data.objects.new(mesh.name, mesh)
        scene.collection.objects.link(lid)
        line = bpy.data.curves.new('lash-%s' % ball.name, 'CURVE')
        line.dimensions, line.bevel_depth = '3D', r * 0.035
        run = line.splines.new('POLY')
        run.points.add(len(edge) - 1)
        for spot, at in zip(run.points, edge):
            spot.co = (*at, 1.0)
        line.materials.append(lash)
        lashes = bpy.data.objects.new(line.name, line)
        scene.collection.objects.link(lashes)
        made += [lid, lashes]
    return made
