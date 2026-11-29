"""Each sketch laid over its character's render (`data/character/sketch.tsv`): the render,
the sketch over it, and the sketch alone, side by side. The render is whole (hair, hat,
jewels) and in the character's colours, the camera turns to the sketch's own angle, and the
sketch is turned, sized and moved so the two points read off it lie on the model's own. In
the work folder's `overlay`."""
import math

import bpy
from mathutils import Vector
from PIL import Image

import face
import make
import morph
import picture
import table

SIDE = 1000
WAY = {'front': (0, -1, 0), 'side': (-1, 0, 0)}
MARK = {'front': ('eye.R:head', 'eye.L:head'), 'side': ('nose:head', 'chin:head')}


def turned(view, yaw):
    """The way the camera stands from the face: the view's, swung by the sketch's yaw."""
    base = Vector(WAY[view])
    theta = math.radians(yaw)
    return Vector((base.x * math.cos(theta) - base.y * math.sin(theta), base.x * math.sin(theta) + base.y * math.cos(theta), 0.0))


def seen(point, quat):
    """Where a point of the model falls in the picture, through that camera."""
    offset = point - Vector(picture.CENTRE)
    scale = SIDE / picture.WIDE
    return complex(SIDE / 2 + offset.dot(quat @ Vector((1, 0, 0))) * scale, SIDE / 2 - offset.dot(quat @ Vector((0, 1, 0))) * scale)


def fitted(sketch, a, b, to_a, to_b):
    """A sketch turned, sized and moved so its points a and b fall on to_a and to_b."""
    turn = (to_b - to_a) / (b - a)
    back = 1 / turn
    move = to_a - turn * a
    p, q = back.real, back.imag
    matrix = (p, -q, -(p * move.real - q * move.imag), q, p, -(q * move.real + p * move.imag))
    return sketch.transform((SIDE, SIDE), Image.AFFINE, matrix, resample=Image.BICUBIC, fillcolor=(255, 255, 255))


def overlay():
    source = table.source()
    bpy.ops.wm.open_mainfile(filepath=str(source['work'] / 'character-set.blend'), load_ui=False)
    rig = bpy.data.objects[source['rig']]
    people, _, _, _ = make.read()
    base = face.landmark(rig, face.of_face(rig, source['face']))
    thing = {one['key']: bpy.data.objects[one['key']] for one in source['part']}
    own = {one['key']: thing[one['key']] for one in source['part'] if one['file'] == 'face'}
    scene = bpy.context.scene
    eye = picture.camera(scene)
    scene.render.resolution_x = scene.render.resolution_y = SIDE
    folder = source['work'] / 'overlay'
    folder.mkdir(parents=True, exist_ok=True)
    for key, view, yaw, where, name, left, top, right, bottom, ax, ay, bx, by in table.of(table.rows('sketch'), 'sketch'):
        person = next(one for one in people if one['key'] == key)
        _, mark = morph.shaped(base, person['set'])
        make.worn(person, own)
        show = picture.shown(person, source)
        for item in scene.objects:
            item.hide_render = item.type != 'MESH' or item.name not in show
        kept = picture.worn_colour(person, source)
        way = turned(view, float(yaw))
        eye.location = Vector(picture.CENTRE) + way.normalized() * 10
        quat = (Vector(picture.CENTRE) - eye.location).to_track_quat('-Z', 'Y')
        eye.rotation_euler = quat.to_euler()
        scene.render.filepath = str(folder / ('%s-%s-render.png' % (key, view)))
        bpy.ops.render.render(write_still=True)
        for material, colour in kept:
            material.diffuse_color = colour
        render = Image.open(scene.render.filepath).convert('RGB')
        whole = Image.open(table.place(where) / name).convert('RGB')
        box = (int(float(left) * whole.width), int(float(top) * whole.height), int(float(right) * whole.width), int(float(bottom) * whole.height))
        piece = whole.crop(box)
        piece = piece.resize((1000, round(piece.height * 1000 / piece.width)), Image.LANCZOS)
        a, b = (seen(mark[m], quat) for m in MARK[view])
        sketch = fitted(piece, complex(float(ax), float(ay)), complex(float(bx), float(by)), a, b)
        page = Image.new('RGB', (3 * SIDE + 40, SIDE), (18, 18, 20))
        page.paste(render, (0, 0))
        page.paste(Image.blend(render, sketch, 0.55), (SIDE + 20, 0))
        page.paste(sketch, (2 * SIDE + 40, 0))
        out = folder / ('%s-%s.png' % (key, view))
        page.save(out)
        print('overlay: %s; %s' % (out, outline(own['skin'], mark)))


def outline(skin, mark):
    """How wide the face's outline is at the eyes and at the mouth, in distances between the
    pupils."""
    shown = skin.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = shown.to_mesh()
    point = [shown.matrix_world @ v.co for v in mesh.vertices]
    shown.to_mesh_clear()
    apart = abs(mark['eye.L:head'].x - mark['eye.R:head'].x)
    mouth = (mark['lip.T.L:head'].z + mark['lip.B.L:head'].z) / 2
    wide = lambda z: 2 * max(abs(p.x) for p in point if abs(p.z - z) < 0.003 and p.y < -0.035) / apart
    return 'outline at the eyes %.2f, at the mouth %.2f pupil distances' % (wide(mark['eye.L:head'].z), wide(mouth))
