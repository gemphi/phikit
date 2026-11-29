"""Each sketch laid over its character's render (`data/character/sketch.tsv`): the render,
the sketch over it, and the sketch alone, side by side. The render is whole (hair, hat,
jewels) and in the character's colours, the camera turns to the sketch's own angle, and the
sketch is turned, sized and moved so the two points read off it lie on the model's own. In
the work folder's `overlay`."""
import math

import bpy
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw

import contour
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
        make.worn(person, {o.name: o for o in scene.objects if o.type == 'MESH'})
        show = picture.shown(person, source)
        for item in scene.objects:
            item.hide_render = item.type != 'MESH' or item.name not in show
        kept = picture.worn_colour(person, source)
        picture.made_up(scene, person, source, thing['skin'])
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
        sketch.save(folder / ('%s-%s-sketch.png' % (key, view)))  # the drawing alone, placed (versus.py)
        mask = outlines(scene, own, source, str(folder / ('%s-%s-mask.png' % (key, view))))
        lines_ = []
        if pose:
            # The model's own visible jaw line (green) and the drawn one (yellow), both placed
            # by the fit: each model point where the camera sees it, each drawn point where the
            # sketch is put.
            k_ = SIDE / picture.WIDE
            seen_at = lambda q: (SIDE / 2 + k_ * ((turn @ q).x - hc.x), SIDE / 2 - k_ * ((turn @ q).z - hc.z))
            view_dir = turn.inverted() @ Vector((0.0, 1.0, 0.0))
            for one, two in contour.visible(thing['skin'], view_dir):
                lines_.append(((0, 200, 60), [seen_at(one[0]), seen_at(two[0])]))
            for side in ('l', 'r'):
                run = sorted((float(y), float(x)) for char, s, y, x in table.of(table.rows('landmark'), 'line') if char == key and s == side)
                lines_.append(((255, 200, 0), [(a * x + bx_, a * y + by_) for y, x in run]))
            for side in ('l', 'r'):
                run = sorted((float(y), float(x)) for char, s, y, x in table.of(table.rows('landmark'), 'hair') if char == key and s == side)
                lines_.append(((255, 200, 0), [(a * x + bx_, a * y + by_) for y, x in run]))
            for side in ('l', 'r'):
                for lid_ in ('upper', 'lower'):
                    run = sorted((float(x), float(y)) for char, s, n, x, y in table.of(table.rows('landmark'), 'eyelid') if char == key and s == side and n == lid_)
                    lines_.append(((255, 200, 0), [(a * x + bx_, a * y + by_) for x, y in run]))
            for name_ in ('upper', 'line', 'lower'):
                run = sorted((float(x), float(y)) for char, n, x, y in table.of(table.rows('landmark'), 'curve') if char == key and n == name_)
                lines_.append(((255, 200, 0), [(a * x + bx_, a * y + by_) for x, y in run]))
        page = Image.new('RGB', (3 * SIDE + 40, SIDE), (18, 18, 20))
        page.paste(ruled(render), (0, 0))
        page.paste(drawn(traced(ruled(Image.blend(render, sketch, 0.55)), mask), lines_), (SIDE + 20, 0))
        page.paste(drawn(traced(ruled(sketch), mask), lines_), (2 * SIDE + 40, 0))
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

def outlines(scene, own, source, path):
    """The model's own lines, from where the camera stands: its face's outline, its lips'
    border and its eyes' openings, as a flat picture of three colours (skin green, lips red,
    eyes blue) on black, read back as which of them each pixel is."""
    import numpy as np
    shading = scene.display.shading
    before = (shading.light, shading.color_type, shading.show_cavity)
    world = scene.world or bpy.data.worlds.new('MASK')
    scene.world = world
    back = tuple(world.color)
    world.color = (0, 0, 0)
    show = {'skin', 'nose', 'eye_l', 'eye_r'}
    hidden = {item.name: item.hide_render for item in scene.objects}
    for item in scene.objects:
        item.hide_render = item.name not in show
    kept = {}
    for name in show:
        for slot in bpy.data.objects[name].material_slots:
            m = slot.material
            if m and m.name not in kept:
                kept[m.name] = tuple(m.diffuse_color)
                look = table.look_name(m.name, source['look'])
                m.diffuse_color = (1, 0, 0, 1) if m.name == 'Make-up lip' else (0, 0, 1, 1) if look in ('eye_white', 'iris', 'pupil') else (0, 1, 0, 1)
    shading.light, shading.color_type, shading.show_cavity = 'FLAT', 'MATERIAL', False
    target = scene.render.filepath
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    scene.render.filepath = target
    shading.light, shading.color_type, shading.show_cavity = before
    world.color = back
    for name, colour in kept.items():
        bpy.data.materials[name].diffuse_color = colour
    for item in scene.objects:
        item.hide_render = hidden.get(item.name, item.hide_render)
    pixel = np.asarray(Image.open(path).convert('RGB'), dtype=float)
    kind = np.argmax(pixel, axis=2) + 1
    kind[pixel.sum(axis=2) < 90] = 0
    return kind


def traced(picture_, kind):
    """A picture with the model's lines on it: where its lips meet anything red, where its eyes
    meet the skin cyan, each 2 px wide. The face's outline is drawn apart (`drawn`): the jaw's
    line is not where the head meets the background."""
    import numpy as np
    out = np.asarray(picture_.convert('RGB')).copy()
    line = {}
    for dy, dx in ((0, 1), (1, 0), (1, 1), (0, 2), (2, 0)):
        a, b = kind[:kind.shape[0] - dy, :kind.shape[1] - dx], kind[dy:, dx:]
        cut = a != b
        for one in (1, 3):  # lips (red channel wins), eyes (blue)
            mark = cut & ((a == one) | (b == one))
            line.setdefault(one, np.zeros_like(kind, bool))[:kind.shape[0] - dy, :kind.shape[1] - dx] |= mark
        face = cut & (((a == 0) & (b == 2)) | ((a == 2) & (b == 0)))
        line.setdefault(2, np.zeros_like(kind, bool))[:kind.shape[0] - dy, :kind.shape[1] - dx] |= face
    out[line[3]] = (0, 210, 255)
    out[line[1]] = (255, 0, 40)
    return Image.fromarray(out)


def drawn(picture_, lines_):
    """A picture with polylines on it: each (colour, points), 2 px wide."""
    out = picture_.copy()
    draw = ImageDraw.Draw(out)
    for colour, points in lines_:
        if len(points) > 1:
            draw.line(points, fill=colour, width=2)
    return out