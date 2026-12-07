"""The phipal pictured, the second round on (data/character/pal.tsv): him with each head -
the four faced ones in his skin and paint (pal_skin.py), and the plain one with the glass
face (pal_glass.py) - close up from each view, on a dark ground so his lights shine.

    python -I pal_show.py face [head ...]   each head (none named: all five) kept as a file
                                            and pictured; then the sheet of them
    python -I pal_show.py figure head [pose ...]   him whole with that head in each pose
    python -I pal_show.py look head [look ...]     him with that head in each look, each pose

A light is pictured twice: once with everything, once alone against black, and the second
laid over the first as glow."""
import sys
from pathlib import Path

import bpy
import numpy
from mathutils import Vector
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pal
import pal_beard
import pal_ear
import pal_face
import pal_glass
import pal_hair
import pal_rig
import pal_skin
import pal_wear
import table
import usd

GLASS = 'head-glass'  # the fifth head's name: the plain head with the glass face


def heads():
    return [*table.one(pal.rows(), 'head'), GLASS]


def assembled(head_name, beard=None, skin=None, body=None, hair=None):
    """Him with a head, as the second round has him: rigged, in his skin, his beard grown
    (`beard`: a style of the table; none given: the one its `wears` row names), what he wears
    on his head hung on it. Everything of him, what was measured."""
    beard = beard or table.one(pal.rows(), 'wears')[0]
    his = pal_glass.made() if head_name == GLASS else pal.made(head_name, body)
    his['rig'], his['bind'] = pal_rig.bound(his['scene'], his['body'])  # bound before his skin's faces are halved: the halves take their weights from the wholes
    match head_name:
        case 'head-glass':
            pal_skin.toned(his['body'], skin)
            his['paint'] = {}
            on_head = [his['glass'], *his['light']]
        case _:
            his['mark'] = pal_face.marks(his)
            his['paint'] = pal_skin.painted(his['body'], his['mark'], pal_beard.dots(beard), skin)
            for loose in his['more']:  # what is set on a head (its own nose) is his skin too
                loose.data.materials.clear()
                loose.data.materials.append(his['body'].data.materials[0])
            his['beard'], his['paint']['beard'] = pal_beard.grown(his['scene'], his['body'], his['mark'], beard)
            his['cut'] = hair or table.one(pal.rows(), 'hair-of')[0]
            his['hair'], his['paint']['hair'] = pal_hair.grown(his['scene'], his['body'], his['mark'], his['cut'])
            his['lid'] = pal_skin.lidded(his['scene'], his)
            pal_wear.ready(his)
            his['ear'], his['eared'] = pal_ear.worn(his['scene'], his)
            on_head = [*his['eye'], his['glasses'], *his['more'], *his['lid'], *his['ear']]
    pal_rig.held(his['rig'], on_head, table.one(pal.rows(), 'carry')[0])
    return his


def tinted(colour):
    return tuple(int(round(c ** (1 / 2.2) * 255)) for c in usd.hexed(colour))


def seen(scene):
    """The scene pictured as the second round is: each thing in its look's own colour,
    unsoftened, with the lamp's shine on what is smooth."""
    pal.shaded(scene)
    scene.view_settings.view_transform = 'Standard'
    scene.display.render_aa = table.one(pal.rows(), 'smooth')[0]  # every edge smoothed: a clean outline
    scene.display.shading.show_specular_highlight = True


def shining(scene, out):
    """The scene's lights alone, against black, from where its camera stands: the picture."""
    shading = scene.display.shading
    lit = {slot.material for thing in scene.objects if thing.get(pal_glass.NEON) for slot in thing.material_slots}
    kept = [(look, tuple(look.diffuse_color)) for look in bpy.data.materials if look not in lit]
    for look, _ in kept:
        look.diffuse_color = (0.0, 0.0, 0.0, 1.0)
    was = shading.light, shading.show_cavity
    shading.light, shading.show_cavity = 'FLAT', False
    scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    shading.light, shading.show_cavity = was
    for look, colour in kept:
        look.diffuse_color = colour
    return Image.open(out).convert('RGBA')


def shot(scene, eye, centre, way, wide, size, out):
    """One picture on the ground's colour, its lights shining over it."""
    rows = pal.rows()
    pal.taken(scene, eye, centre, way, wide, size, out)
    page = Image.new('RGBA', size, (*tinted(table.one(rows, 'ground')[0]), 255))
    page.alpha_composite(Image.open(out).convert('RGBA'))
    if any(thing.get(pal_glass.NEON) for thing in scene.objects):
        alone = shining(scene, out.with_name(out.stem + '-light.png'))
        line = Image.new('RGB', size, (0, 0, 0))
        line.paste(alone.convert('RGB'), mask=alone.getchannel('A'))
        glow = [float(cell) for cell in table.one(rows, 'glow')]
        total = numpy.zeros((size[1], size[0], 3))
        for reach, strong in zip(glow[0::2], glow[1::2]):
            total += numpy.asarray(line.filter(ImageFilter.GaussianBlur(reach * size[0])), float) / 255 * strong
        own = numpy.asarray(line, float) / 255
        core = own.max(axis=2, keepdims=True)
        own = own + (1 - own) * core * pal.number('hot')
        under = numpy.asarray(page.convert('RGB'), float) / 255
        over = 1 - (1 - under) * (1 - numpy.clip(total, 0, 1))  # the halos, as light is added
        over = numpy.where(core > 0.02, numpy.maximum(over, own), over)
        page = Image.fromarray((numpy.clip(over, 0, 1) * 255).astype('uint8'), 'RGB').convert('RGBA')
    page.convert('RGB').save(out)
    return out


def face(*only):
    """Each head kept and pictured close up; then the sheet of all that are pictured."""
    rows = pal.rows()
    key, name = table.one(rows, 'who')
    views = [(view, (float(x), float(y), float(z))) for view, x, y, z in table.of(rows, 'view')]
    close = table.one(rows, 'close')
    size = (int(close[1]), int(close[2]))
    out = pal.folder()
    (out / 'face').mkdir(parents=True, exist_ok=True)
    for head_name in heads():
        if only and head_name not in only:
            continue
        his = assembled(head_name)
        scene = his['scene']
        saved = out / 'figure' / ('%s-%s-skin.blend' % (key, head_name))
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=str(saved), compress=True)
        seen(scene)
        eye = pal.eyed(scene)
        head_low, head_high = his['head']
        chin = his['chin']
        centre = Vector((0.0, (head_low.y + head_high.y) / 2, (max(head_low.z, chin - 0.03) + head_high.z) / 2))
        for view, way in views:
            shot(scene, eye, centre, way, (head_high.z - chin + 0.03) * float(close[0]), size, out / 'face' / ('%s-%s-%s.png' % (key, head_name, view)))
        mark = his['mark']
        print('pal: %s: eyes at z %.4f, mouth at z %.4f and %.1f mm wide, nose %s, chin z %.4f, %s; paint %s' % (
            head_name, mark['level'], mark['mouth'], 2000 * mark['half'], 'tip at z %.4f, %.1f mm wide' % (mark['tip'][0], 2000 * mark['flank']) if mark['nosed'] else 'none',
            mark['chin'], 'ears z %.3f to %.3f' % mark['ear'] if mark['eared'] else 'no ears', his['paint'] or '-'), flush=True)
    label = 30
    ground, ink = tinted(table.one(rows, 'ground')[0]), tinted(table.one(rows, 'ink')[0])
    shown = [head_name for head_name in heads() if all((out / 'face' / ('%s-%s-%s.png' % (key, head_name, view))).exists() for view, _ in views)]
    sheet = Image.new('RGB', (size[0] * len(views), (size[1] + label) * len(shown)), ground)
    pen = ImageDraw.Draw(sheet)
    for row, head_name in enumerate(shown):
        for col, (view, _) in enumerate(views):
            sheet.paste(Image.open(out / 'face' / ('%s-%s-%s.png' % (key, head_name, view))), (col * size[0], row * (size[1] + label) + label))
            pen.text((col * size[0] + 10, row * (size[1] + label) + 8), '%s - %s - %s' % (name, head_name, view), fill=ink)
    (out / 'sheet').mkdir(parents=True, exist_ok=True)
    sheet.save(out / 'sheet' / ('%s-face.png' % key))
    print('pal: sheet %s' % (out / 'sheet' / ('%s-face.png' % key)))


def whole(his, pose, name):
    """Him pictured whole in a pose, from each of the figure's views: the pictures."""
    rows = pal.rows()
    key = table.one(rows, 'who')[0]
    ways = {view: (float(x), float(y), float(z)) for view, x, y, z in table.of(rows, 'view')}
    frame = table.one(rows, 'whole')
    scene = his['scene']
    pal_rig.struck(his['rig'], pose)
    seen(scene)
    eye = scene.camera or pal.eyed(scene)
    low, high = pal.box([thing for thing in scene.objects if thing.type in ('MESH', 'CURVE') and not thing.hide_render])
    out = pal.folder() / 'whole'
    out.mkdir(parents=True, exist_ok=True)
    return [shot(scene, eye, (low + high) / 2, ways[view], max(high.z - low.z, high.x - low.x) * float(frame[0]), (int(frame[1]), int(frame[2])), out / ('%s-%s-%s-%s.png' % (key, name, pose, view)))
            for view in table.one(rows, 'figure')]


def joined(tiles, out, labels):
    """Pictures side by side on the ground's colour, a line of words over each."""
    rows = pal.rows()
    ground, ink = tinted(table.one(rows, 'ground')[0]), tinted(table.one(rows, 'ink')[0])
    first = Image.open(tiles[0][0])
    label = 30
    sheet = Image.new('RGB', (first.width * len(tiles[0]), (first.height + label) * len(tiles)), ground)
    pen = ImageDraw.Draw(sheet)
    for row, line in enumerate(tiles):
        for col, tile in enumerate(line):
            sheet.paste(Image.open(tile), (col * first.width, row * (first.height + label) + label))
        pen.text((10, row * (first.height + label) + 8), labels[row], fill=ink)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    print('pal: sheet %s' % out)


def figure(head_name, *poses):
    """Him whole with one head, in each pose named (none: every pose): his rig tried."""
    rows = pal.rows()
    key, name = table.one(rows, 'who')
    his = assembled(head_name)
    fact = his['bind']
    print('pal: rig of %d bones; his skin lies at most %.1f mm from the carried body; hanging from nothing: %s' % (fact['bone'], 1000 * fact['far'], ', '.join(fact['loose'])), flush=True)
    for word, (z, x, y) in zip(('ground', 'fork', 'arms', 'crown'), fact['his']):
        theirs = fact['theirs'][('ground', 'fork', 'arms', 'crown').index(word)]
        print('pal:   %-6s his z %.3f out %.3f forward %.3f; the designer\'s z %.3f out %.3f forward %.3f' % (word, z, x, y, *theirs), flush=True)
    known = [pose for pose, _ in table.of(rows, 'pose')]
    tiles = [whole(his, pose, head_name) for pose in (poses or known)]
    joined(tiles, pal.folder() / 'sheet' / ('%s-%s-pose.png' % (key, head_name)), ['%s - %s - %s' % (name, head_name, pose) for pose in (poses or known)])


def beards(head_name, only=None):
    """Him with one head in every beard of hair the table has, close up from the front and
    three quarters: the sheet to choose a beard by."""
    rows = pal.rows()
    key, name = table.one(rows, 'who')
    ways = {view: (float(x), float(y), float(z)) for view, x, y, z in table.of(rows, 'view')}
    close = table.one(rows, 'close')
    size = (int(close[1]), int(close[2]))
    chosen = {'fella': list(pal_beard.fellas()), 'moustache': [name for name, pair in pal_beard.pairs().items() if pair['kind'] == 'moustache'],
              'chin': [name for name, pair in pal_beard.pairs().items() if pair['kind'] == 'chin']}.get(only, pal_beard.names())
    his = assembled(head_name, chosen[0])  # a beard of hair: no stubble painted under it
    scene, mark = his['scene'], his['mark']
    if his['beard'] is not None:
        his['beard'].hide_render = True
    seen(scene)
    eye = pal.eyed(scene)
    head_low, head_high = his['head']
    centre = Vector((0.0, (head_low.y + head_high.y) / 2, (max(head_low.z, his['chin'] - 0.03) + head_high.z) / 2))
    out = pal.folder() / 'beard'
    out.mkdir(parents=True, exist_ok=True)
    tiles, labels = [], []
    for style in chosen:
        made, count = pal_beard.grown(scene, his['body'], mark, style)
        if made is None:
            continue
        tiles.append([shot(scene, eye, centre, ways[view], (head_high.z - his['chin'] + 0.03) * float(close[0]), size, out / ('%s-%s-%s-%s.png' % (key, head_name, style, view))) for view in ('front', 'quarter', 'side')])
        labels.append('%s - %s - beard: %s (%d points)' % (name, head_name, style, count))
        made.hide_render = True
    joined(tiles, pal.folder() / 'sheet' / ('%s-%s-%s.png' % (key, head_name, only or 'beard')), labels)


def skins(head_name):
    """Him with one head in every skin he can be given (the phigal tones), close up from the
    front: the sheet to choose his skin by. His skin is a choice, as a phigal's is."""
    rows = pal.rows()
    key, name = table.one(rows, 'who')
    ways = {view: (float(x), float(y), float(z)) for view, x, y, z in table.of(rows, 'view')}
    close = table.one(rows, 'close')
    size = (int(close[1]), int(close[2]))
    his = assembled(head_name)
    scene = his['scene']
    if his.get('eared'):
        print('pal: ears: his own %.0f mm tall, hers %.0f mm; hers made %.2f the size (skull there %.0f mm from his middle, %.0f from hers)' % (
            1000 * his['eared']['his'], 1000 * his['eared']['hers'], his['eared']['size'], 1000 * his['eared']['side'][0], 1000 * his['eared']['side'][1]), flush=True)
    seen(scene)
    eye = pal.eyed(scene)
    head_low, head_high = his['head']
    centre = Vector((0.0, (head_low.y + head_high.y) / 2, (max(head_low.z, his['chin'] - 0.03) + head_high.z) / 2))
    out = pal.folder() / 'skin'
    out.mkdir(parents=True, exist_ok=True)
    tiles, labels = [], []
    known = pal_skin.tones()
    for index, tone in enumerate(known):
        pal_skin.looks(tone)
        tiles.append([shot(scene, eye, centre, ways[view], (head_high.z - his['chin'] + 0.03) * float(close[0]), size, out / ('%s-%s-skin-%d-%s.png' % (key, head_name, index + 1, view))) for view in ('front', 'quarter')])
        labels.append('%s - %s - skin %d of %d: %s' % (name, head_name, index + 1, len(known), tone))
    joined([[tile for pair in tiles[k:k + 2] for tile in pair] for k in range(0, len(tiles), 2)], pal.folder() / 'sheet' / ('%s-%s-skin.png' % (key, head_name)), ['%s   |   %s' % tuple((labels[k:k + 2] + [''])[:2]) for k in range(0, len(labels), 2)])


def hairs(head_name):
    """Him with one head in every cut the table has, from the front, three quarters and the
    side: the sheet to choose his hair by."""
    rows = pal.rows()
    key, name = table.one(rows, 'who')
    ways = {view: (float(x), float(y), float(z)) for view, x, y, z in table.of(rows, 'view')}
    close = table.one(rows, 'close')
    size = (int(close[1]), int(close[2]))
    his = assembled(head_name)
    scene = his['scene']
    if his.get('hair') is not None:
        his['hair'].hide_render = True
    seen(scene)
    eye = pal.eyed(scene)
    head_low, head_high = his['head']
    centre = Vector((0.0, (head_low.y + head_high.y) / 2, (max(head_low.z, his['chin'] - 0.03) + head_high.z) / 2 - 0.05))
    out = pal.folder() / 'hair'
    out.mkdir(parents=True, exist_ok=True)
    tiles, labels = [], []
    for cut in pal_hair.cuts():
        made, count = pal_hair.grown(scene, his['body'], his['mark'], cut)
        if made is None:
            continue
        tiles.append([shot(scene, eye, centre, ways[view], (head_high.z - his['chin'] + 0.03) * float(close[0]) * 1.5, size, out / ('%s-%s-%s-%s.png' % (key, head_name, cut, view))) for view in ('front', 'quarter', 'side')])
        labels.append('%s - %s - hair: %s' % (name, head_name, cut))
        made.hide_render = True
    joined(tiles, pal.folder() / 'sheet' / ('%s-%s-hair.png' % (key, head_name)), labels)


def look(head_name, *only):
    """Him with one head in each of his looks (or the ones named), in each pose the look is
    shown in: kept as a file, pictured, and the sheet of them."""
    rows = pal.rows()
    key, name = table.one(rows, 'who')
    his = assembled(head_name)
    tiles, labels = [], []
    for word, said, *poses in table.of(rows, 'look'):
        if only and word not in only:
            continue
        _, fact = pal_wear.dressed(his, word)
        pal_wear.shown(his, word)
        boot = fact.pop('boot', None)
        print('pal: %s - %s: points of his skin under each piece: %s' % (head_name, word, ', '.join('%s %d' % one for one in fact.items())), flush=True)
        if boot:
            print('pal:   boot: his foot %.0f x %.0f mm, its sole %.0f x %.0f mm; made %.2f as wide; its leg drawn to %.2f, its top at z %.3f (his knee %.3f)' % (
                1000 * boot['foot'][0], 1000 * boot['foot'][1], 1000 * boot['boot'][0], 1000 * boot['boot'][1], boot['wide'], boot['draw'], boot['top'], boot['knee']), flush=True)
            print('pal:   boot leg: his calf %.0f x %.0f mm, its leg %.0f x %.0f mm; moved %.0f mm onto his calf and made %.2f as wide' % (
                1000 * boot['calf'][0], 1000 * boot['calf'][1], 1000 * boot['shaft'][0], 1000 * boot['shaft'][1], 1000 * boot['shift'], boot['grow']), flush=True)
        for pose in poses:
            tiles.append(whole(his, pose, '%s-%s' % (head_name, word)))
            labels.append('%s - %s - %s - %s' % (name, head_name, said, pose))
    pal_rig.struck(his['rig'], table.of(rows, 'pose')[0][0])
    saved = pal.folder() / 'figure' / ('%s-%s-look.blend' % (key, head_name))
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(saved), compress=True)
    joined(tiles, pal.folder() / 'sheet' / ('%s-%s-look.png' % (key, head_name)), labels)


if __name__ == '__main__':
    match sys.argv[1:2]:
        case ['face']:
            face(*sys.argv[2:])
        case ['look']:
            look(*sys.argv[2:])
        case ['beard']:
            beards(*sys.argv[2:])
        case ['hair']:
            hairs(*sys.argv[2:])
        case ['skin']:
            skins(*sys.argv[2:])
        case ['figure']:
            figure(*sys.argv[2:])
        case _:
            raise SystemExit(__doc__)
