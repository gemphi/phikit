"""Each sketch laid over its character's render (`data/character/sketch.tsv`): the render,
the sketch over it, and the sketch alone, side by side. The render is whole (hair, hat,
jewels) and in the character's colours, the camera turns to the sketch's own angle, and the
sketch is turned, sized and moved so the two points read off it lie on the model's own. In
the work folder's `overlay`."""
import math

import bpy
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw

import face
import fit
import make
import makeup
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
    found = table.DATA / 'fit.tsv'
    posed = {row[0]: [float(v) for v in row[1:]] for row in table.of(table.rows('fit'), 'pose')} if found.exists() else {}
    for key, view, yaw, where, name, left, top, right, bottom, ax, ay, bx, by in table.of(table.rows('sketch'), 'sketch'):
        person = next(one for one in people if one['key'] == key)
        _, mark = morph.shaped(base, person['set'])
        make.worn(person, own)
        show = picture.shown(person, source)
        for item in scene.objects:
            item.hide_render = item.type != 'MESH' or item.name not in show
        kept = picture.worn_colour(person, source)
        makeup.paint([item for item in scene.objects if not item.hide_render], thing['skin'], person)
        centre = Vector(picture.CENTRE)
        pose = posed.get(key) if view == 'front' else None
        if pose:
            # The camera turned the other way round the face, so the face is seen as the
            # drawing has it; the sketch is then placed by the fit itself.
            turn = fit.rotation(*pose[:3])
            back = turn.inverted()
            front = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))
            eye.matrix_world = Matrix.Translation(centre + back @ Vector((0, -10, 0))) @ (back @ front).to_4x4()
        else:
            way = turned(view, float(yaw))
            eye.location = centre + way.normalized() * 10
            quat = (centre - eye.location).to_track_quat('-Z', 'Y')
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
        if pose:
            scale, sx, sy = pose[3:6]
            hc = turn @ centre
            k = SIDE / picture.WIDE
            a = k / scale
            bx_, by_ = SIDE / 2 - k * (sx / scale + hc.x), SIDE / 2 + k * (-sy / scale + hc.z)
            sketch = piece.transform((SIDE, SIDE), Image.AFFINE, (1 / a, 0, -bx_ / a, 0, 1 / a, -by_ / a), resample=Image.BICUBIC, fillcolor=(255, 255, 255))
        else:
            a_, b_ = (seen(mark[m], quat) for m in MARK[view])
            sketch = fitted(piece, complex(float(ax), float(ay)), complex(float(bx), float(by)), a_, b_)
        page = Image.new('RGB', (3 * SIDE + 40, SIDE), (18, 18, 20))
        page.paste(ruled(render), (0, 0))
        page.paste(ruled(Image.blend(render, sketch, 0.55)), (SIDE + 20, 0))
        page.paste(ruled(sketch), (2 * SIDE + 40, 0))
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


def ruled(picture_):
    """The same grid on every panel, so a feature lands in the same square on the model, the
    blend and the drawing: a line every 5 mm of the face (the view's own scale), stronger every
    25 mm, both through the view's centre."""
    out = picture_.copy()
    draw = ImageDraw.Draw(out)
    step = SIDE / picture.WIDE * 0.005
    for n in range(-int(SIDE / step / 2) - 1, int(SIDE / step / 2) + 2):
        at = SIDE / 2 + n * step
        colour = (255, 40, 120) if n % 5 == 0 else (120, 170, 255)
        width = 2 if n % 5 == 0 else 1
        draw.line([(at, 0), (at, SIDE)], fill=colour, width=width)
        draw.line([(0, at), (SIDE, at)], fill=colour, width=width)
    return out