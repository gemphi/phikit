"""Every look of hers in the house's eight colours (data/character/lady-colour.tsv, and each
look table's `tint` row).

A look table tells one colourway: its own, the still's. The house has eight named colours
(the CW colour sheet: Phantom Gold, Piggy Bank, Sunrise, Tornado Ice, Phantom Red, Phantom
Sunset, Phantom Black, Grape), and a dress is shown in each. A look says which of its parts
take the colour:

    tint  part  [part ...]
        the parts that take a colourway's colour, the look's leading part first. That part
        is worn in the colour itself; each other part as much lighter or darker than it as
        it is in the look's own colourway (a deeper skirt stays the deeper, a black sash
        nearly black). What is not named keeps its own colour: jewellery, studs, a helmet.

So a colourway is never written out part by part: singer.tones is answered with the look's
own colourways and, after them, one for each house colour, named `<its first>-<colour>`.

    py -3.13 -I script/character/lady.py colours [look ...]
        each look's first move, from the front, in the eight colours
        (acro-lady/look/<look>-<colour>/), carded on acro-lady/sheet/colour-<look>.png, and
        every look's eight on acro-lady/sheet/colours.png."""
import colorsys
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lady
import table

TABLE = 'lady-colour'
VIEW = 'front'            # the one view a colourway is pictured from
DARK, LIGHT = 0.06, 0.94  # the lightness (of 1) a shaded part is kept between
WITHOUT = '-'             # a colourway's colour for a part it goes without (singer.NONE)
HIGH, SMALL = 520, 300    # pixels high: a figure on a look's card, on the sheet of all
INK = (29, 29, 27)


def house():
    """The house's colours: (key, name, colour) each."""
    return [tuple(cells) for cells in table.of(table.rows(TABLE), 'colour')]


def shade(to, part, main):
    """A colour for a part: `to`, as much lighter or darker as the part is than the look's
    leading part in the look's own colourway."""
    lit = lambda text: colorsys.rgb_to_hls(*(int(text[i:i + 2], 16) / 255 for i in (1, 3, 5)))
    hue, light, full = lit(to)
    red, green, blue = colorsys.hls_to_rgb(hue, min(max(light + lit(part)[1] - lit(main)[1], DARK), LIGHT), full)
    return '#%02x%02x%02x' % (round(red * 255), round(green * 255), round(blue * 255))


def tinted(look):
    """The parts of a look that take a colourway's colour, its leading part first."""
    return [part for parts in table.of(table.rows(look), 'tint') for part in parts]


def first(look):
    """A look table's own colourway: the first it tells."""
    return table.of(table.rows(look), 'colour')[0][0]


def keys(look):
    """The house colourways of a look: (its name, the colour's name) each."""
    return [('%s-%s' % (first(look), key), name) for key, name, _ in house()]


def toned(tones, look):
    """singer.tones, answered with the house's colourways after the look's own."""
    def out():
        told = tones()
        own = told[next(iter(told))]
        parts = [part for part in tinted(look()) if own.get(part, WITHOUT) != WITHOUT]
        for key, _, colour in house() if parts else ():
            told['%s-%s' % (next(iter(told)), key)] = {**own, **{part: shade(colour, own[part], own[parts[0]]) for part in parts}}
        return told
    return out


def once(struck):
    """act.struck, struck once a move: a colourway after the first finds her as she stands
    (nothing but her colours changes between them), so her pose, her arms' clearing and her
    seat are not worked out again for each of the eight."""
    done = {}

    def out(rig, move, turn, staged=False):
        key = (rig.name, id(move), turn, staged)
        if key not in done:
            done[key] = struck(rig, move, turn, staged)
        return done[key]
    return out


def pictured_once(pictured, look):
    """singer.run, for a look's house colourways from the one view, each move struck once."""
    def out(moves, ways, views, staged=False, pose='act'):
        import act
        kept = act.struck
        act.struck = once(kept)
        try:
            return pictured(moves, [key for key, _ in keys(look)], [VIEW], staged, pose)
        finally:
            act.struck = kept
    return out


def figures(look, move):
    """A look's pictures in the house's colours: (the colour's name, the picture) each there is."""
    import place
    from PIL import Image
    found = [(name, place.of('look', way) / ('%s-%s.png' % (move, VIEW))) for way, name in keys(look)]
    return [(name, Image.open(path).convert('RGBA')) for name, path in found if path.exists()]


def span(told):
    """The part of the picture, across, that any of a look's figures fills: left, right."""
    boxes = [one.getbbox() for _, one in told]
    return min(box[0] for box in boxes), max(box[2] for box in boxes)


def carded(title, told, high, ground, across=None):
    """Figures side by side at one height, each cut to the part of the picture any of them
    fills (or to `across` pixels of the picture about that part's middle: a sheet of many
    looks keeps one width down its columns), its name under it, the title over them all."""
    from PIL import Image, ImageDraw, ImageFont
    left, right = span(told)
    left, right = ((left + right - across) // 2, (left + right + across) // 2) if across else (left, right)
    cut = [one.crop((left, 0, right, one.height)) for _, one in told]
    wide = (right - left) * high // cut[0].height
    gap, head, foot = 14, 54, 44
    page = Image.new('RGB', (len(cut) * (wide + gap) + gap, head + high + foot + gap), ground)
    pen = ImageDraw.Draw(page)
    try:
        large = ImageFont.truetype('segoeui.ttf', 30)
        # The names never touch: the largest size at which the longest keeps within its own figure's width.
        small = next(font for size in range(22, 7, -1) for font in [ImageFont.truetype('segoeui.ttf', size)] if size == 8 or max(pen.textlength(name, font=font) for name, _ in told) <= wide - 12)
    except OSError:
        large = small = ImageFont.load_default()
    pen.text((gap + 6, 10), title, font=large, fill=INK)
    for index, ((name, _), one) in enumerate(zip(told, cut)):
        scaled = one.resize((wide, high), Image.LANCZOS)
        page.paste(scaled.convert('RGB'), (gap + index * (wide + gap), head), scaled)
        pen.text((gap + index * (wide + gap) + 6, head + high + 8), name, font=small, fill=INK)
    return page


def sheet():
    """Every look's eight colours on one sheet, a row a look: acro-lady/sheet/colours.png."""
    import place
    from PIL import Image
    ground = tuple(int(cell) for cell in table.one(lady.rows(), 'ground'))
    looks = [(way, told) for name, way, _, moves in lady.wardrobe() for told in [figures(name, moves[0])] if told]
    if not looks:
        return
    across = max(right - left for left, right in (span(told) for _, told in looks))
    lines = [carded(way, told, SMALL, ground, across) for way, told in looks]
    page = Image.new('RGB', (max(line.width for line in lines), sum(line.height for line in lines)), ground)
    top = 0
    for line in lines:
        page.paste(line, (0, top))
        top += line.height
    out = place.of('sheet', 'colours.png')
    page.save(out)
    print('lady-colour: %d looks on %s' % (len(lines), out))


def run(names=()):
    """Each look dressed once through the vogue machinery and pictured, in its first move
    from the front, in every house colour; its card; then the sheet of all."""
    import place
    import singer
    import vogue
    lady.ready()
    singer.readied = lady.readied
    vogue.TABLE = 'lady'
    ground = tuple(int(cell) for cell in table.one(lady.rows(), 'ground'))
    worn, tones, pictured = vogue.worn, singer.tones, singer.run
    singer.tones = toned(tones, lambda: singer.LOOK)
    try:
        for name, way, where, moves in lady.wardrobe():
            if names and way not in names:
                continue
            if not tinted(name):
                print('lady-colour: %s has no `tint` row, and is not pictured in the house colours' % name, flush=True)
                continue
            vogue.worn = lambda asked=None, row=(name, way, where, moves[:1]): [row]
            singer.run = pictured_once(pictured, name)
            vogue.run(name)
            told = figures(name, moves[0])
            out = place.of('sheet', 'colour-%s.png' % way)
            out.parent.mkdir(parents=True, exist_ok=True)
            carded(way, told, HIGH, ground).save(out)
            print('lady-colour: %s in %d colours on %s' % (way, len(told), out), flush=True)
    finally:
        vogue.worn, singer.tones, singer.run = worn, tones, pictured
    sheet()
