"""The flowing patterns (data/character/flow-art.tsv; the client, 6 December 2026, on the
banquette sheet: "the drawing with the rubber band needs to be replicated and the green stuff
need to be 16 smoother and different patterns"). The quilt and the damask are the banquette's
own (banquette_art.py, only imported); here:

    ribbon.png         the looping ribbon, one unbroken band, shaded from its middle to its edges
    ribbon-repeat.png  the ribbon as a pattern, row on dropped row, edge to edge
    cloth.png          the banquette's quilt with its damask, kept beside them
    hill-<name>.png    sixteen hills, each its own way of swelling, crests melting into the sky
    sheet.png          all of them, for approval

Into the banquette's `flow/` folder (place.tsv: prop).

    python -I flow_art.py
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import banquette_art
import place
import table

TABLE = 'flow-art'
STEPS = 48   # points between two of the loop's
LAYERS = 40  # bands, widest to narrowest, a band is shaded with


def spline(points):
    """A Catmull-Rom curve through every point in turn (its ends held): one smooth line."""
    held = [points[0]] + points + [points[-1]]
    out = []
    for k in range(1, len(held) - 2):
        p0, p1, p2, p3 = held[k - 1:k + 3]
        for s in range(STEPS):
            t = s / STEPS
            out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
                             for a, b, c, d in zip(p0, p1, p2, p3)))
    out.append(points[-1])
    return out


def smooth(t):
    return t * t * (3 - 2 * t)


def mixed(a, b, share):
    return tuple(int(round(x + (y - x) * share)) for x, y in zip(a, b))


def ribbon(told, big):
    """The ribbon: the loop's curve, cut into lengths drawn in turn, each shaded from its edges
    in to its middle by bands narrowing one over another."""
    from PIL import Image, ImageDraw
    face, edge = (banquette_art.hexed(c) for c in table.one(told, 'band'))
    path = [(float(x) * big, float(y) * big, float(w) * big / 2) for x, y, w in table.of(told, 'loop')]
    line = spline(path)
    cuts = [0] + [int(c) * STEPS for c in table.one(told, 'cut')] + [len(line) - 1]
    out = Image.new('RGBA', (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(out)
    for start, stop in zip(cuts, cuts[1:]):
        length = line[start:stop + 1]
        middle = [(x, y) for x, y, _ in length]
        for layer in range(LAYERS + 1):
            share = 1 - layer / LAYERS
            rims = []
            for sign in (1, -1):
                unit = banquette_art.beside(middle, sign)
                rims.append([(x + (ux - x) * w * share, y + (uy - y) * w * share) for (x, y, w), (ux, uy) in zip(length, unit)])
            draw.polygon(rims[0] + rims[1][::-1], fill=mixed(edge, face, smooth(math.sin(math.pi / 2 * (1 - share)))))
    return out


def repeated(told, single, side):
    """The ribbon as a pattern: so many across, each other row dropped by a share of a cell, the
    copies over the tile's edges drawn too, so the tile repeats whole."""
    from PIL import Image
    count, size, drop, ground = table.one(told, 'repeat')
    count, size, drop = int(count), float(size), float(drop)
    cell = side / count
    small = single.resize((int(cell * size),) * 2, Image.LANCZOS)
    out = Image.new('RGBA', (side, side), banquette_art.hexed(ground))
    for column in range(-1, count + 1):
        for row in range(-1, count + 2):
            x = column * cell + (cell - small.width) / 2
            y = (row - drop * (column % 2)) * cell + (cell - small.height) / 2
            layer = Image.new('RGBA', (side, side), (0, 0, 0, 0))
            layer.paste(small, (int(x), int(y)), small)
            out.alpha_composite(layer)
    return out


def ridge(way, x, count, start):
    """How a ridge swells across, between -1 and 1: each way a family of smooth curves."""
    import numpy
    turn = 2 * math.pi * (count * x + start)
    match way:
        case 'roll':
            return 0.65 * numpy.sin(turn) + 0.35 * numpy.sin(1.9 * turn + 1.1)
        case 'swell':
            return 2 * ((numpy.sin(turn) + 1) / 2) ** 1.6 - 1
        case 'dune':
            return (numpy.sin(turn) + 0.38 * numpy.sin(2 * turn + 0.6)) / 1.25
        case 'wave':
            return numpy.sin(turn + 0.7 * numpy.sin(turn))
        case 'step':
            level = 2.5 * (numpy.sin(turn) + 1)
            whole = numpy.floor(level)
            return (whole + smooth(level - whole)) / 2.5 - 1
        case 'knot':
            return 2 * ((1 - numpy.cos(turn)) / 2) ** 2 - 1
        case 'ripple':
            return 0.6 * numpy.sin(turn) + 0.4 * numpy.sin(1.6 * turn + 1.0)
        case 'plain':
            return 0.8 * numpy.sin(turn)
        case _:
            raise ValueError('flow_art: no way of swelling called %r' % way)


def hills(told, row, side):
    """One of the sixteen: the sky from its top to its low colour, then each ridge from the
    farthest, coloured between the far and near colours, the far ones taking the sky's haze, each
    crest melting into what lies behind it."""
    import numpy
    from PIL import Image
    _, way, top, low, far, near, ridges, swell, count, turn = row
    ridges, swell, count, turn = int(ridges), float(swell), float(count), float(turn)
    light, soft, haze = (float(table.one(told, word)[0]) for word in ('light', 'soft', 'haze'))
    wide, high = side * 2, side
    y = numpy.linspace(0.0, 1.0, high)[:, None, None]
    x = numpy.linspace(0.0, 1.0, wide)
    top, low, far, near = (numpy.array(banquette_art.hexed(c)[:3], float) for c in (top, low, far, near))
    picture = top + (low - top) * smooth(numpy.clip(y / 0.6, 0, 1)) * numpy.ones((1, wide, 1))
    for k in range(ridges):
        depth = k / max(1, ridges - 1)
        middle = 0.40 + 0.46 * depth
        height = swell * (0.7 + 0.6 * depth)
        crest_line = middle - height * ridge(way, x, count * (1 + 0.15 * k), turn + 0.37 * k)
        reach = numpy.exp(-numpy.linspace(-3, 3, wide // 8 * 2 + 1) ** 2)
        slope = numpy.convolve(numpy.pad(numpy.gradient(crest_line) * wide, wide // 8, mode='wrap'), reach / reach.sum(), 'valid')
        lit = (1.0 + light * numpy.tanh(-slope / (height * count * 4 + 1e-6)))[None, :, None]
        colour = far + (near - far) * depth
        colour = colour + (low - colour) * haze * (1 - depth) ** 1.5
        below = numpy.clip((y[..., 0] - crest_line[None, :]) / max(1e-6, 1.0 - middle + height), 0, 1)[..., None]
        shade = (colour * (1 - 0.35 * smooth(below)) + low * 0.08 * (1 - below)) * lit
        cover = smooth(numpy.clip((y[..., 0] - crest_line[None, :]) / soft + 0.5, 0, 1))[..., None]
        picture = picture * (1 - cover) + shade * cover
    return Image.fromarray(picture.clip(0, 255).astype('uint8'), 'RGB').convert('RGBA')


def run():
    from PIL import Image
    told, banquette = table.rows(TABLE), table.rows(banquette_art.TABLE)
    side, fine = int(table.one(told, 'size')[0]), int(table.one(told, 'fine')[0])
    folder = place.of('prop', 'banquette', 'flow')
    folder.mkdir(parents=True, exist_ok=True)
    made = {'ribbon': ribbon(told, side * fine).resize((side, side), Image.LANCZOS)}
    made['ribbon-repeat'] = repeated(told, made['ribbon'], side)
    ground, _ = table.one(banquette, 'cloth')
    single = Image.new('RGBA', (side, side), banquette_art.hexed(ground))
    single.alpha_composite(made['ribbon'])
    made['ribbon'] = single
    cloth = banquette_art.quilt(banquette, side, fine).resize((side, side), Image.LANCZOS)
    cloth.alpha_composite(banquette_art.damask(banquette, side, fine).resize((side, side), Image.LANCZOS))
    made['cloth'] = cloth
    for row in table.of(told, 'hill'):
        made['hill-%s' % row[0]] = hills(told, row, side // 2)
    for name, picture in made.items():
        picture.convert('RGB').save(folder / ('%s.png' % name))
    tile = side // 4
    first = [made[n] for n in ('cloth', 'ribbon', 'ribbon-repeat')]
    hill = [p for n, p in made.items() if n.startswith('hill-')]
    sheet = Image.new('RGBA', (tile * 8, tile * 2 + tile * 4), (246, 244, 240, 255))
    for k, picture in enumerate(first):
        sheet.alpha_composite(picture.resize((tile * 2, tile * 2), Image.LANCZOS), (tile // 2 + tile * 2 * k + tile // 2 * k, 0))
    for k, picture in enumerate(hill):
        sheet.alpha_composite(picture.resize((tile * 2, tile), Image.LANCZOS), (tile * 2 * (k % 4), tile * 2 + tile * (k // 4)))
    sheet.convert('RGB').save(folder / 'sheet.png')
    print('flow_art: %d pictures in %s' % (len(made) + 1, folder), flush=True)


if __name__ == '__main__':
    run()
