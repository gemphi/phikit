"""Pictures to choose a face by: each character's head from the front and from three quarters,
whole as the sketches have it (its hair, its hat where it wears one, its jewels and clothes),
soft-lit as the pencil is, and one sheet of them all, named. In the work folder."""
import bpy
from mathutils import Vector

import makeup
import table
import usd

VIEW = (('front', (0, -1, 0)), ('side', (-0.75, -0.66, 0)))
CENTRE, WIDE, SIDE = (0, -0.03, 1.595), 0.31, 560


def seen(c):
    """A linear colour as it is seen (sRGB)."""
    return c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def camera(scene):
    """The scene's picture camera, made once; the solid view's look, its creases left soft."""
    found = bpy.data.objects.get('PICTURE')
    scene.display.shading.color_type = 'VERTEX'
    if found is None:
        found = bpy.data.objects.new('PICTURE', bpy.data.cameras.new('PICTURE'))
        scene.collection.objects.link(found)
        found.data.type, found.data.clip_end, found.data.ortho_scale = 'ORTHO', 100, WIDE
        scene.camera = found
        scene.render.engine = 'BLENDER_WORKBENCH'
        shading = scene.display.shading
        shading.light, shading.color_type, shading.show_cavity = 'STUDIO', 'VERTEX', False
        scene.render.image_settings.file_format = 'PNG'
        scene.render.resolution_x = scene.render.resolution_y = SIDE
        scene.render.resolution_percentage = 100
    return found


def shown(person, source):
    """What a character's picture shows: every part, in its own hair, the hat only on a
    hat-wearer."""
    hair = {one['key']: one['file'] for one in source['part'] if one['folder'] == 'hair'}
    out = {one['key'] for one in source['part'] if hair.get(one['key'], person['hair']) == person['hair']}
    # Its own earrings, built in code, for the file's pair where it has them; nobody else's.
    ears = 'earring-%s' % person['earring'] if person.get('earring') else 'earring'
    out -= {one['key'] for one in source['part'] if one['folder'] == 'jewel' and not one['file'].startswith('jewel-') and one['file'] != ears}
    # Its own necklaces, bracelets and anklets, built in code; the file's necklace not under one of those.
    out -= {one['key'] for one in source['part'] if one['file'].startswith('jewel-') and one['file'][6:] not in person.get('jewels', [])}
    if person.get('necklace'):
        out.discard('necklace')
    # Its own heel, built in code, in place of the file's own shoe where it wears one.
    if person.get('heel'):
        mine = 'heel-%s' % person['heel']
        out.discard('shoe')
        out -= {one['key'] for one in source['part'] if one['file'].startswith('heel-') and one['file'] != mine}
    # Its own brows and lashes, built in code, for the file's where it has them; nobody else's.
    for kind in ('brow', 'lash'):
        mine = '%s-%s' % (kind, person[kind]) if person.get(kind) else None
        out -= {one['key'] for one in source['part'] if one['file'].startswith(kind + '-') and one['file'] != mine}
        if mine:
            out.discard(kind)
    # Its own hat of the second generation, built in code; nobody else's.
    mine = 'hat-v2-%s' % person['hat2'] if person.get('hat2') else None
    out -= {one['key'] for one in source['part']
            if one['file'].startswith('hat-v2-') and one['file'] != mine}
    match person.get('hat'):
        case True:
            out.add('hat')
            if person.get('embroidery'):
                out.add('embroidery-%s' % person['key'])
        case _:
            out.discard('hat')
    return out


def worn_colour(person, source):
    """Every material a character colours (its `colour` rows, by look), set; what to put back."""
    kept = []
    for look, colour in person['colour'].items():
        for material in bpy.data.materials:
            if table.look_name(material.name, source['look']) == look:
                kept.append((material, tuple(material.diffuse_color)))
                material.diffuse_color = (*usd.hexed(colour), 1.0)
    return kept


def made_up(scene, person, source, skin):
    """The character's make-up, painted as a texture (brush.py) and worn: painted once and
    kept in the work folder's `makeup`, read back after that. The picture then shows the
    painted skin (Blender's texture view); every other part keeps its own colour."""
    import brush
    folder = source['work'] / 'makeup'
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / ('%s.png' % person['key'])
    image = brush.paint(skin, person, None, None, path) if not path.exists() else bpy.data.images.load(str(path), check_existing=True)
    brush.wear(skin, image)
    scene.display.shading.color_type = 'TEXTURE'


def framed(show):
    """Where the picture centres and how wide it is: the head as the file has it, made taller,
    its foot where it was, where a style built in code (hairdo.py: a top-knot, an afro, puffs)
    stands higher than the frame. The file's own hair is framed as it always was."""
    graph = bpy.context.evaluated_depsgraph_get()
    top = CENTRE[2] + WIDE / 2
    for name in show:
        found = bpy.data.objects.get(name)
        if found is not None and (found.get('hairdo') or name == 'hat'):
            top = max([top] + [(found.matrix_world @ Vector(c)).z + 0.012 for c in found.evaluated_get(graph).bound_box])
    foot = CENTRE[2] - WIDE / 2
    return Vector((CENTRE[0], CENTRE[1], (top + foot) / 2)), top - foot


def take(person, source, thing, iris):
    """Picture one character's head, whole, in its own colours."""
    scene = bpy.context.scene
    eye = camera(scene)
    show = shown(person, source)
    for item in scene.objects:
        item.hide_render = item.type != 'MESH' or item.name not in show
    centre, eye.data.ortho_scale = framed(show)
    kept = worn_colour(person, source)
    made_up(scene, person, source, thing['skin'])
    folder = source['work'] / 'picture'
    folder.mkdir(parents=True, exist_ok=True)
    for name, way in VIEW:
        eye.location = centre + Vector(way).normalized() * 10
        eye.rotation_euler = (centre - eye.location).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = str(folder / ('%s-%s.png' % (person['key'], name)))
        bpy.ops.render.render(write_still=True)
    for material, colour in kept:
        material.diffuse_color = colour


def grid_sheet(people, work, name, columns=4):
    """The base faces on one sheet to approve: a 4 by 4 grid, each its front with its three
    quarters small in the corner, its name under."""
    from PIL import Image, ImageDraw, ImageFont
    if not people:
        return
    gap, foot = 10, 44
    rows = (len(people) + columns - 1) // columns
    page = Image.new('RGB', (columns * (SIDE + gap) + gap, rows * (SIDE + foot + gap) + gap), (18, 18, 20))
    draw = ImageDraw.Draw(page)
    try:
        face = ImageFont.truetype('segoeui.ttf', 26)
    except OSError:
        face = ImageFont.load_default()
    for i, person in enumerate(people):
        left, top = gap + (i % columns) * (SIDE + gap), gap + (i // columns) * (SIDE + foot + gap)
        page.paste(Image.open(work / 'picture' / ('%s-front.png' % person['key'])).convert('RGB'), (left, top))
        small = Image.open(work / 'picture' / ('%s-side.png' % person['key'])).convert('RGB').resize((SIDE // 3, SIDE // 3))
        page.paste(small, (left + SIDE - SIDE // 3, top))
        draw.text((left + 6, top + SIDE + 6), person['name'], font=face, fill=(235, 235, 235))
    out = work / 'picture' / name
    page.save(out)
    print('pictures: %s' % out)


def sheet(people, work):
    """One picture of every character: a column each, front over three quarters, its name under."""
    from PIL import Image, ImageDraw, ImageFont
    gap, foot = 12, 54
    page = Image.new('RGB', (len(people) * (SIDE + gap) + gap, 2 * (SIDE + gap) + gap + foot), (18, 18, 20))
    draw = ImageDraw.Draw(page)
    try:
        face = ImageFont.truetype('segoeui.ttf', 30)
    except OSError:
        face = ImageFont.load_default()
    for column, person in enumerate(people):
        left = gap + column * (SIDE + gap)
        for row, (name, _) in enumerate(VIEW):
            page.paste(Image.open(work / 'picture' / ('%s-%s.png' % (person['key'], name))).convert('RGB'), (left, gap + row * (SIDE + gap)))
        draw.text((left + 8, 2 * (SIDE + gap) + gap), person['name'], font=face, fill=(235, 235, 235))
    out = work / 'picture' / 'faces.png'
    page.save(out)
    print('pictures: %s' % out)
