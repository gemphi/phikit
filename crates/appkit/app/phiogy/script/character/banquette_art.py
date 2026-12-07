"""The banquette's art, drawn first (data/character/banquette-art.tsv; the client, 6 December
2026: "add these patterns, draw them first, all of them"), every line from the table:

    quilt.png    the diamond grid, double-stitched, a tufted button at its crossings
    damask.png   the scroll, mirrored about its middle, double-stitched, on nothing
    cloth.png    the two together: the couch's quilting
    ribbon.png   the looping ribbon, a flat band with darker edges
    hills.png    the soft hills for the walls, ridge behind ridge under a sky
    sheet.png    all of them side by side, for approval

Each tile repeats edge to edge. Drawn finer than it is kept and brought down, so its lines are
soft. Into the prop folder's `banquette/art/` (place.tsv).

    python -I banquette_art.py
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import place
import table

TABLE = 'banquette-art'
STEPS = 96  # points along a curve


def hexed(colour, alpha=255):
    return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5)) + (alpha,)


def cubic(cells, wide, high=None):
    """A cubic's points across a tile `wide` by `high` pixels (its cells: start, two pulls, end)."""
    high = high or wide
    p = [(float(cells[i]) * wide, float(cells[i + 1]) * high) for i in range(0, 8, 2)]
    out = []
    for k in range(STEPS + 1):
        t = k / STEPS
        a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3
        out.append((a * p[0][0] + b * p[1][0] + c * p[2][0] + d * p[3][0], a * p[0][1] + b * p[1][1] + c * p[2][1] + d * p[3][1]))
    return out


def curled(x, y, radius, turns, way, wide, high):
    """A volute: a spiral in from its outer radius, so many turns, the given way round (round
    on the tile: its radius in the tile's height)."""
    return [(x * wide + radius * high * (1 - 0.85 * t) * math.cos(way * 2 * math.pi * turns * t),
             (y + radius * (1 - 0.85 * t) * math.sin(way * 2 * math.pi * turns * t)) * high) for t in (k / STEPS for k in range(STEPS + 1))]


def lobed(x, y, length, angle, broad, wide, high):
    """An acanthus leaf: from its base out along a way (degrees, 0 to the right, the clock's
    way), swelling and pointed, its outline and its middle rib - lines of points."""
    turn = math.radians(angle)
    along, across = (math.cos(turn), math.sin(turn)), (-math.sin(turn), math.cos(turn))
    rib, left, right = [], [], []
    for k in range(STEPS + 1):
        t = k / STEPS
        bx, by = x * wide + along[0] * length * high * t, y * high + along[1] * length * high * t
        half = broad * high * math.sin(math.pi * t) ** 0.8 * (1 - 0.35 * t)
        rib.append((bx, by))
        left.append((bx + across[0] * half, by + across[1] * half))
        right.append((bx - across[0] * half, by - across[1] * half))
    return [left + right[::-1], rib[: int(STEPS * 0.8)]]


def beside(points, far):
    """A line of points moved sideways by `far` pixels (along each point's normal)."""
    out = []
    for k, (x, y) in enumerate(points):
        (x0, y0), (x1, y1) = points[max(0, k - 1)], points[min(len(points) - 1, k + 1)]
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy) or 1.0
        out.append((x - dy / length * far, y + dx / length * far))
    return out


def stitched(draw, points, wide, gap, colour):
    """A double stitch along a line: two lines, `gap` apart."""
    for side in (-0.5, 0.5):
        draw.line(beside(points, side * gap), fill=colour, width=wide, joint='curve')


def quilt(told, side, fine):
    """The diamond grid: lines at a slant both ways, double-stitched, a button at every so many
    crossings."""
    from PIL import Image, ImageDraw
    ground, thread = (hexed(c) for c in table.one(told, 'cloth'))
    wide, gap = (int(v) * fine for v in table.one(told, 'stitch'))
    count = int(table.one(told, 'diamond')[0])
    every, button, shade = int(table.one(told, 'tuft')[0]), int(table.one(told, 'tuft')[1]) * fine, hexed(table.one(told, 'tuft')[2])
    big = side * fine
    out = Image.new('RGBA', (big, big), ground)
    draw = ImageDraw.Draw(out)
    step = big / count
    for k in range(-count, 2 * count + 1):
        stitched(draw, [(k * step, 0), (k * step + big, big)], wide, gap, thread)
        stitched(draw, [(k * step, 0), (k * step - big, big)], wide, gap, thread)
    # Within each diamond a smaller one, a single stitch (the mattress's diamond in a diamond).
    inner = float(table.one(told, 'inner')[0]) * step / 2
    for k in range(-2 * count, 2 * count + 1):
        for m in range(-2 * count, 2 * count + 1):
            x, y = (k + m + 1) * step / 2, (k - m) * step / 2
            if -step <= x <= big + step and -step <= y <= big + step:
                draw.line([(x - inner, y), (x, y - inner), (x + inner, y), (x, y + inner), (x - inner, y)], fill=thread, width=wide, joint='curve')
    # The crossings of the two slants: every `every`th each way, a button (and its copies over
    # the tile's edges, so the tile repeats whole).
    for k in range(-2 * count, 2 * count + 1, every):
        for m in range(-2 * count, 2 * count + 1, every):
            x, y = (k + m) * step / 2, (k - m) * step / 2
            if -button <= x <= big + button and -button <= y <= big + button:
                draw.ellipse((x - button, y - button, x + button, y + button), fill=shade, outline=thread, width=wide)
    return out


def damask(told, side, fine):
    """The scroll, its curves and volutes drawn on the right and mirrored, double-stitched."""
    from PIL import Image, ImageDraw, ImageOps
    _, thread = (hexed(c) for c in table.one(told, 'cloth'))
    wide, gap = (int(v) * fine for v in table.one(told, 'stitch'))
    big = side * fine
    half = Image.new('RGBA', (big // 2, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(half)
    for _, *cells in table.of(told, 'damask'):
        stitched(draw, cubic(cells, big // 2, big), wide, gap, thread)
    for x, y, radius, turns, way in table.of(told, 'curl'):
        stitched(draw, curled(float(x), float(y), float(radius), float(turns), int(way), big // 2, big), wide, gap, thread)
    for x, y, length, angle, broad in table.of(told, 'lobe'):
        for line in lobed(float(x), float(y), float(length), float(angle), float(broad), big // 2, big):
            stitched(draw, line, wide, gap, thread)
    out = Image.new('RGBA', (big, big), (0, 0, 0, 0))
    out.paste(half, (big // 2, 0), half)
    left = ImageOps.mirror(half)
    out.paste(left, (0, 0), left)
    return out


def ribbon(told, side, fine):
    """The looping ribbon: each curve a band as wide as its row says, filled, its edges darker."""
    from PIL import Image, ImageDraw
    big = side * fine
    face, edge = (hexed(c) for c in table.one(told, 'band'))
    out = Image.new('RGBA', (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(out)
    for *cells, start, stop in table.of(told, 'ribbon'):
        line = cubic(cells, big)
        half = [(float(start) + (float(stop) - float(start)) * k / (len(line) - 1)) * big / 2 for k in range(len(line))]
        rims = [[beside(line, sign * 1.0)[k] for k in range(len(line))] for sign in (1, -1)]
        rims = [[(x + (rims[0][k][0] - line[k][0]) * half[k] * sign, y + (rims[0][k][1] - line[k][1]) * half[k] * sign)
                 for k, (x, y) in enumerate(line)] for sign in (1, -1)]
        draw.polygon(rims[0] + rims[1][::-1], fill=face)
        draw.line(line, fill=tuple(min(255, int(c * 1.25)) for c in face[:3]) + (255,), width=max(1, int(min(half) * 0.6)), joint='curve')
        for rim in rims:
            draw.line(rim, fill=edge, width=3 * fine, joint='curve')
    return out


def hills(told, side, fine):
    """The hills: a sky from its top colour to its low one, then each ridge from behind, its
    crest line a soft swell, coloured from its crest down to its foot."""
    import numpy
    from PIL import Image
    wide, high = side * 2, side
    y = numpy.linspace(0.0, 1.0, high)[:, None]
    x = numpy.linspace(0.0, 1.0, wide)[None, :]
    top, low = (numpy.array(hexed(c)[:3], float) for c in table.one(told, 'sky'))
    picture = top + (low - top) * y[..., None] * numpy.ones((1, wide, 1))
    light = float(table.one(told, 'light')[0])
    for crest_colour, foot_colour, middle, swell, count, start in table.of(told, 'hill'):
        middle, swell, count, start = (float(v) for v in (middle, swell, count, start))
        ridge = middle - swell * (0.65 * numpy.sin(2 * math.pi * (count * x + start)) + 0.35 * numpy.sin(2 * math.pi * (count * 1.9 * x + start * 1.7)))
        slope = numpy.gradient(ridge[0]) * wide  # rise across: a side facing the light (up to the left) is lit
        lit = (1.0 + light * numpy.clip(slope / (swell * count * 6 + 1e-6), -1.0, 1.0))[None, :, None]
        edge = numpy.clip((y - ridge) * high / 3.0, 0.0, 1.0)[..., None]  # a soft crest, three pixels wide
        share = numpy.clip((y - ridge) / max(1e-6, 1.0 - middle + swell), 0.0, 1.0)[..., None]
        crest, foot = (numpy.array(hexed(c)[:3], float) for c in (crest_colour, foot_colour))
        shade = (crest + (foot - crest) * share) * lit
        picture = picture * (1 - edge) + shade * edge
    return Image.fromarray(picture.clip(0, 255).astype('uint8'), 'RGB').convert('RGBA')


def run():
    from PIL import Image
    told = table.rows(TABLE)
    side, fine = int(table.one(told, 'size')[0]), int(table.one(told, 'fine')[0])
    folder = place.of('prop', 'banquette', 'art')
    folder.mkdir(parents=True, exist_ok=True)
    made = {}
    for name, draw in (('quilt', quilt), ('damask', damask), ('ribbon', ribbon)):
        made[name] = draw(told, side, fine).resize((side, side), Image.LANCZOS)
    cloth = made['quilt'].copy()
    cloth.alpha_composite(made['damask'])
    made['cloth'] = cloth
    made['hills'] = hills(told, side, fine)
    for name, picture in made.items():
        picture.save(folder / ('%s.png' % name))
    order = ('quilt', 'damask', 'cloth', 'ribbon', 'hills')
    tile = side // 2
    sheet = Image.new('RGBA', (tile * 4 + tile * 2, tile), (246, 244, 240, 255))
    x = 0
    for name in order:
        picture = made[name]
        fit = picture.resize((tile * picture.width // picture.height, tile), Image.LANCZOS)
        sheet.alpha_composite(fit, (x, 0))
        x += fit.width
    sheet.save(folder / 'sheet.png')
    print('banquette_art: %s' % ', '.join(str(folder / ('%s.png' % name)) for name in order + ('sheet',)), flush=True)


if __name__ == '__main__':
    run()
