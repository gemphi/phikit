"""Pictures of the LS fashion house's shoes (data/character/ls-fashion.tsv and each line's
ls-fashion-<line>.tsv), each made by ls_shoe.py: from the side and three-quarter, in Workbench,
on the house's ground. <out> is the line's out row (ls-fashion/<line>).

    <work>/<out>/<key>/<file>-<view>.png         the shoe alone on a clear ground, framed to it
    <work>/<out>/<key>/<file>.png                both views on the house's ground, captioned
    <work>/<out>/<key>/<file>-<view>-line.png    the same view at the line's common scale
    <work>/item/<kind>/<file>.png                the item's picture (three-quarter, clear ground)
    <work>/<out>/ls-<line>-sheet.png             the line, side and three-quarter, one scale

  python -I -u ls_shoe_picture.py [line [shoe ...]]   render (every line, one, or the shoes of
  it named), then each whole line's sheet."""
import shutil
import sys
from pathlib import Path

import bpy
from mathutils import Vector
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ls_shoe
import table

EYE = 'ls-shoe-eye'
LINE = 'line'  # the common-scale render's name


def settings(rows):
    side, room, metres = table.one(rows, 'picture')
    return {'side': int(side), 'room': float(room), 'metres': float(metres),
            'view': [(name, Vector((float(x), float(y), float(z))).normalized()) for name, x, y, z in table.of(rows, 'view')],
            'ground': table.one(rows, 'ground'), 'font': table.HERE.parents[1] / table.one(rows, 'font')[0],
            'house': table.one(rows, 'house')[0], 'line': table.one(rows, 'line')[1],
            'far': float(table.one(rows, 'camera')[0]),
            'key': tuple(float(c) for c in table.one(rows, 'key')[:4]), 'differs': int(table.one(rows, 'key')[4])}


def folder(rows, *more):
    return table.source()['work'].joinpath(table.one(rows, 'out')[0], *more)


def staged(scene, side, far):
    scene.render.engine = 'BLENDER_WORKBENCH'
    shading = scene.display.shading
    shading.light, shading.color_type = 'STUDIO', 'MATERIAL'
    shading.show_cavity, shading.show_specular_highlight = True, True
    scene.render.film_transparent = True
    scene.render.resolution_x = scene.render.resolution_y = side
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format, scene.render.image_settings.color_mode = 'PNG', 'RGBA'
    eye = bpy.data.objects.new(EYE, bpy.data.cameras.new(EYE))
    scene.collection.objects.link(eye)
    eye.data.type, eye.data.clip_end = 'ORTHO', 4 * far
    scene.camera = eye
    return eye


def corners(scene):
    """The shoe's points, where they stand."""
    return [obj.matrix_world @ v.co for obj in scene.objects if obj.type == 'MESH' for v in obj.data.vertices]


def shot(scene, eye, way, centre, scale, out, s):
    """One picture; a see-through material (Workbench draws it solid) shown see-through: the
    picture is taken again with it in a key colour, and where the two differ, the clear
    material's own share of the ground shows through."""
    eye.location = centre + way * s['far']
    eye.rotation_euler = (-way).to_track_quat('-Z', 'Y').to_euler()
    eye.data.ortho_scale = scale
    scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    clear = [mat for mat in bpy.data.materials if mat.diffuse_color[3] < 1]
    if not clear:
        return
    was = [tuple(mat.diffuse_color) for mat in clear]
    for mat in clear:
        mat.diffuse_color = s['key']
    keyed = out.with_name(out.stem + '-key.png')
    scene.render.filepath = str(keyed)
    bpy.ops.render.render(write_still=True)
    for mat, colour in zip(clear, was):
        mat.diffuse_color = colour
    plain, key = Image.open(out).convert('RGBA'), Image.open(keyed).convert('RGBA')
    through = min(colour[3] for colour in was)
    pixels = plain.load()
    keys = key.load()
    for y in range(plain.height):
        for x in range(plain.width):
            a, b = pixels[x, y], keys[x, y]
            if a[3] and sum(abs(a[i] - b[i]) for i in range(3)) > s['differs']:
                pixels[x, y] = (a[0], a[1], a[2], int(a[3] * through))
    plain.save(out)
    keyed.unlink()


def framed(points, way, room):
    """The middle of a shoe and the camera's width that holds all of it, seen from a way."""
    right = way.cross(Vector((0, 0, 1))).normalized()
    up = right.cross(way).normalized()
    across = [p.dot(right) for p in points]
    tall = [p.dot(up) for p in points]
    middle = Vector([(min(p[i] for p in points) + max(p[i] for p in points)) / 2 for i in range(3)])
    return middle, max(max(across) - min(across), max(tall) - min(tall)) * (1 + 2 * room)


def rendered(rows, shoe, s):
    """One shoe's renders: each view framed to it, and at the line's common scale."""
    bpy.ops.wm.open_mainfile(filepath=str(ls_shoe.path(shoe)), load_ui=False)
    scene = bpy.context.scene
    eye = staged(scene, s['side'], s['far'])
    points = corners(scene)
    out = folder(rows, shoe['key'])
    out.mkdir(parents=True, exist_ok=True)
    foot = Vector([(min(p[i] for p in points) + max(p[i] for p in points)) / 2 for i in range(3)])
    for view, way in s['view']:
        middle, scale = framed(points, way, s['room'])
        shot(scene, eye, way, middle, scale, out / ('%s-%s.png' % (shoe['file'], view)), s)
        common = Vector((foot.x, foot.y, s['metres'] / 2))
        shot(scene, eye, way, common, s['metres'], out / ('%s-%s-%s.png' % (shoe['file'], view, LINE)), s)
    shutil.copyfile(out / ('%s-%s.png' % (shoe['file'], s['view'][-1][0])), ls_shoe.path(shoe).with_suffix('.png'))


def ground(size, s):
    """The house's ground: its first colour in the middle, its second at the edges, with no
    place where it changes."""
    inner, outer = [tuple(int(h[i:i + 2], 16) for i in (1, 3, 5)) for h in s['ground']]
    w, h = size
    small = Image.new('RGB', (64, 64))
    for y in range(64):
        for x in range(64):
            d = min((((x - 31.5) / 32) ** 2 + ((y - 31.5) / 32) ** 2) ** 0.5 / 1.42, 1.0)
            t = d * d * (3 - 2 * d)
            small.putpixel((x, y), tuple(int(a + (b - a) * t) for a, b in zip(inner, outer)))
    return small.resize((w, h), Image.BICUBIC).convert('RGBA')


def caption(img, s, words, y, size):
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(str(s['font']), size)
    width = draw.textlength(words, font=font)
    draw.text(((img.width - width) / 2, y), words, font=font, fill=(240, 236, 244, 255))


def composed(rows, shoe, s):
    """A shoe's picture: its two views side by side on the ground, captioned."""
    out = folder(rows, shoe['key'])
    views = [Image.open(out / ('%s-%s.png' % (shoe['file'], view))).convert('RGBA') for view, _ in s['view']]
    side = s['side']
    img = ground((side * len(views), side + side // 6), s)
    for n, view in enumerate(views):
        img.alpha_composite(view, (n * side, side // 12))
    caption(img, s, ('%s  -  %s' % (s['house'], shoe['name'])).lower(), side // 40, side // 22)
    caption(img, s, shoe['what'].lower(), side + side // 14, side // 34)
    img.convert('RGB').save(out / ('%s.png' % shoe['file']))


def sheet(rows, s):
    """The line at one scale: side views over three-quarter views."""
    every = ls_shoe.shoes(rows)
    cell = s['side'] // 2
    img = ground((cell * len(every), cell * len(s['view']) + cell // 3), s)
    for n, shoe in enumerate(every):
        for m, (view, _) in enumerate(s['view']):
            one = Image.open(folder(rows, shoe['key'], '%s-%s-%s.png' % (shoe['file'], view, LINE))).convert('RGBA').resize((cell, cell), Image.LANCZOS)
            img.alpha_composite(one, (n * cell, cell // 6 + m * cell))
        label = Image.new('RGBA', (cell, cell // 8), (0, 0, 0, 0))
        caption(label, s, shoe['name'].lower().split(' ', 1)[-1], 0, cell // 14)
        img.alpha_composite(label, (n * cell, cell // 6 + len(s['view']) * cell))
    caption(img, s, ('%s  -  %s' % (s['house'], s['line'])).lower(), cell // 30, cell // 9)
    out = folder(rows, ls_shoe.shape.sheet_file(table.one(rows, 'line')[0]))
    img.convert('RGB').save(out)
    return out


def run(*words):
    every, only = ls_shoe.shape.chosen(words)
    for line in every:
        rows = ls_shoe.shape.rows(line)
        s = settings(rows)
        for shoe in ls_shoe.shoes(rows):
            if only and shoe['key'] not in only:
                continue
            rendered(rows, shoe, s)
            composed(rows, shoe, s)
            print('PICTURE\t%s\t%s\t%s' % (line, shoe['key'], folder(rows, shoe['key'], '%s.png' % shoe['file'])), flush=True)
        if all(ls_shoe.path(shoe).exists() and folder(rows, shoe['key'], '%s-%s-%s.png' % (shoe['file'], s['view'][0][0], LINE)).exists() for shoe in ls_shoe.shoes(rows)):
            print('SHEET\t%s\t%s' % (line, sheet(rows, s)), flush=True)


if __name__ == '__main__':
    run(*sys.argv[1:])
