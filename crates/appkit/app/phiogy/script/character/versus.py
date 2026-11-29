"""Every generated character beside its original: for each character that has a drawing
(`data/character/sketch.tsv`), the drawing as the client drew it, the generated face at the
drawing's own angle, the two laid half and half, and the finished look; for a character no
drawing was measured for, the finished look alone, said so. One sheet each in the work folder's
`versus`, and one of them all. Read from what `overlay` and `make` left; nothing is rendered.

    py -3.13 -I script/character versus
"""
from PIL import Image, ImageDraw, ImageFont

import make
import table

SIDE, GAP, FOOT = 520, 12, 46


def font(size):
    try:
        return ImageFont.truetype('segoeui.ttf', size)
    except OSError:
        return ImageFont.load_default()


def opened(path):
    """A picture of the work folder at the sheet's size, or a blank where there is none yet."""
    return Image.open(path).convert('RGB').resize((SIDE, SIDE), Image.LANCZOS) if path.exists() else Image.new('RGB', (SIDE, SIDE), (40, 40, 44))


def row(person, sketch, work):
    """One character's strip: its panels, each named under."""
    panels = []
    if sketch:
        key, view = sketch[:2]
        render = opened(work / 'overlay' / ('%s-%s-render.png' % (key, view)))
        placed = opened(work / 'overlay' / ('%s-%s-sketch.png' % (key, view)))
        panels += [(placed, 'Original drawing, same size and place'),
                   (render, 'Generated, at the drawing\'s angle'),
                   (Image.blend(render, placed, 0.5), 'Both, half and half')]
    else:
        panels.append((Image.new('RGB', (SIDE, SIDE), (40, 40, 44)), 'No drawing measured - made from words'))
    panels += [(opened(work / 'picture' / ('%s-front.png' % person['key'])), 'Generated, finished look, front'),
               (opened(work / 'picture' / ('%s-side.png' % person['key'])), 'Generated, three quarters')]
    head = 56
    strip = Image.new('RGB', (5 * (SIDE + GAP) + GAP, head + SIDE + FOOT), (18, 18, 20))
    draw = ImageDraw.Draw(strip)
    draw.text((GAP, 10), '%s  -  %s' % (person['name'], person['after']), font=font(30), fill=(240, 240, 240))
    for i, (picture_, words) in enumerate(panels):
        left = GAP + i * (SIDE + GAP)
        strip.paste(picture_, (left, head))
        draw.text((left + 4, head + SIDE + 8), words, font=font(20), fill=(200, 200, 200))
    return strip


def versus():
    source = table.source()
    work = source['work']
    people, _, _, _ = make.read()
    sketches = {one[0]: one for one in table.of(table.rows('sketch'), 'sketch')}
    folder = work / 'versus'
    folder.mkdir(parents=True, exist_ok=True)
    strips = []
    for person in (p for p in people if not p['key'].startswith('ls-base-')):
        strip = row(person, sketches.get(person['key']), work)
        strip.save(folder / ('%s.png' % person['key']))
        strips.append(strip)
        print('versus: %s' % (folder / ('%s.png' % person['key'])))
    page = Image.new('RGB', (strips[0].width, sum(s.height for s in strips)), (18, 18, 20))
    top = 0
    for strip in strips:
        page.paste(strip, (0, top))
        top += strip.height
    page.save(folder / 'versus.png')
    print('versus: %s' % (folder / 'versus.png'))
