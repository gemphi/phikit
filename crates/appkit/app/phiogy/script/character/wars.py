"""Acro Wars (data/character/wars.tsv): the story as its table tells it, and its trailer's
cards. A card's words are lettered in light - each letter the outline of the house's own
face's letter (the table names the faces; phi_outline.py's pen walks them), drawn as a glowing line,
as Bata Bing's glass face is drawn - over a picture of him made dark (pal_show.py's).

    python wars.py told     the story printed: what it is, who is in it, its campaigns
    python wars.py card     every card of the trailer pictured, and the sheet of them

No Blender is asked for: the cards are made of pictures already taken. Run without `-I`:
the font reader (fontTools) is in the person's own site folder."""
import sys
from pathlib import Path

import numpy
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phi_outline
import table


def rows():
    return table.rows('wars')


def folder():
    """Where the phipal's pictures are, and the cards go (pal.tsv's `out`)."""
    return table.source()['work'] / table.one(table.rows('pal'), 'out')[0]


def tinted(colour):
    return tuple(int(colour[k:k + 2], 16) for k in (1, 3, 5))


class Face:
    """One of the house's faces, read once: a letter's outline and how far it moves on."""

    def __init__(self, file):
        self.font = TTFont(table.HERE.parents[4] / file)
        self.glyphs, self.map = self.font.getGlyphSet(), self.font.getBestCmap()
        self.tall = self.font['OS/2'].sCapHeight or self.font['head'].unitsPerEm * 0.7
        self.kept = {}

    def letter(self, char):
        """A letter's runs of points (a capital 1 tall, y up) and its advance."""
        if char not in self.kept:
            name = self.map.get(ord(char))
            if name is None:
                raise SystemExit('wars: the face has no letter %r' % char)
            pen = phi_outline.Walked(self.glyphs)
            self.glyphs[name].draw(pen)
            self.kept[char] = ([[(x / self.tall, y / self.tall) for x, y in run] for run in pen.runs], self.glyphs[name].width / self.tall)
        return self.kept[char]

    def line(self, words):
        """A line of words as runs of points, its left at 0, and how wide it is."""
        runs, at = [], 0.0
        for char in words:
            mine, on = self.letter(char)
            runs += [[(x + at, y) for x, y in run] for run in mine]
            at += on
        return runs, at


def lit(size, runs, colour, thick, glow):
    """Runs of points drawn as lines of light on black: the lines, and their glow."""
    page = Image.new('RGB', size, (0, 0, 0))
    pen = ImageDraw.Draw(page)
    for run in runs:
        pen.line([*run, run[0]], fill=tinted(colour), width=max(2, int(round(thick))), joint='curve')
    own = numpy.asarray(page, float) / 255
    halo = numpy.zeros_like(own)
    for reach, strong in zip(glow[0:6:2], glow[1:6:2]):
        halo += numpy.asarray(page.filter(ImageFilter.GaussianBlur(reach * size[0])), float) / 255 * strong
    core = own.max(axis=2, keepdims=True)
    return own + (1 - own) * core * glow[6], numpy.clip(halo, 0, 1), core


def card(index, kind, tall, picture, across, words, faces, look):
    """One card: its picture made dark on the night's ground, its words in light over it."""
    size, night, dark = look['size'], look['night'], look['dark']
    page = Image.new('RGB', size, tinted(night))
    free = (size[0] * 0.04, size[0] * 0.96)  # where the words may stand: beside the picture, never on it
    if picture != '-':
        under = Image.open(folder() / picture).convert('RGB')
        under = under.resize((int(under.width * size[1] / under.height), size[1]), Image.LANCZOS)
        left = int(size[0] * float(across) - under.width / 2)
        # Only what is pictured is laid on the card: the picture's own ground (its corner's colour) is left out.
        apart = numpy.abs(numpy.asarray(under, int) - numpy.asarray(under.getpixel((0, 0)), int)).max(axis=2)
        shown = Image.fromarray((numpy.clip(apart / 10.0, 0, 1) * 255).astype('uint8'), 'L')
        page.paste(Image.blend(under, Image.new('RGB', under.size, tinted(night)), dark), (left, 0), shown)
        box = shown.getbbox() or (0, 0, under.width, under.height)
        free = (free[0], left + box[0] - size[0] * 0.02) if float(across) > 0.5 else (left + box[2] + size[0] * 0.02, free[1])
    face, colour = (faces['title'], look['title']) if kind == 'title' else (faces['word'], look['word'])
    lines = words.split('|')
    high = float(tall) * size[1]
    gap = high * 0.45
    top = (size[1] - (len(lines) * high + (len(lines) - 1) * gap)) / 2
    middle = (free[0] + free[1]) / 2
    runs = []
    for row, line in enumerate(lines):
        scale = high * (0.55 if kind == 'name' and row else 1.0)  # under a name, what he is, smaller
        mine, wide = (faces['title'] if kind == 'name' and not row else face).line(line)
        fit = min(1.0, (free[1] - free[0]) / (wide * scale))
        left, foot = middle - wide * scale * fit / 2, top + row * (high + gap) + high
        runs += [[(left + x * scale * fit, foot - y * scale * fit) for x, y in run] for run in mine]
    own, halo, core = lit(size, runs, colour if kind != 'name' else look['title'], high * look['thick'], look['glow'])
    under = numpy.asarray(page, float) / 255
    over = 1 - (1 - under) * (1 - halo)
    over = numpy.where(core > 0.02, numpy.maximum(over, own), over)
    out = folder() / 'wars' / ('card-%02d.png' % index)
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray((numpy.clip(over, 0, 1) * 255).astype('uint8'), 'RGB').save(out)
    return out


def cards():
    """Every card of the trailer, and the sheet of them, four across."""
    table_rows = rows()
    title, word, thick, title_colour, word_colour = table.one(table_rows, 'face')
    wide, down = table.one(table_rows, 'size')
    night, dark = table.one(table_rows, 'night')
    look = {'size': (int(wide), int(down)), 'night': night, 'dark': float(dark), 'thick': float(thick), 'title': title_colour, 'word': word_colour,
            'glow': [float(cell) for cell in table.one(table_rows, 'glow')]}
    faces = {'title': Face(title), 'word': Face(word)}
    made = [card(index + 1, kind, tall, picture, across, words, faces, look) for index, (kind, tall, picture, across, words) in enumerate(table.of(table_rows, 'card'))]
    columns, small = 3, (look['size'][0] // 2, look['size'][1] // 2)
    sheet = Image.new('RGB', (small[0] * columns, small[1] * ((len(made) + columns - 1) // columns)), tinted(night))
    for index, path in enumerate(made):
        sheet.paste(Image.open(path).resize(small, Image.LANCZOS), ((index % columns) * small[0], (index // columns) * small[1]))
    out = folder() / 'sheet' / 'acro-wars-trailer.png'
    sheet.save(out)
    print('wars: %d cards in %s; sheet %s' % (len(made), made[0].parent, out))


def told():
    """The story printed."""
    table_rows = rows()
    key, title, kind, minutes = table.one(table_rows, 'show')
    print('%s - %s, %s minutes a part' % (title, kind, minutes))
    print(table.one(table_rows, 'said')[0])
    for (line,) in table.of(table_rows, 'rule'):
        print('  rule: %s' % line)
    for who, name, what, played, line in table.of(table_rows, 'player'):
        print('  %-9s %-18s %-6s %-10s %s' % (who, name, what, played, line))
    parts = table.of(table_rows, 'part')
    for number, city, name, crossing, line in table.of(table_rows, 'front'):
        print('  %2s %-10s %-18s (%s) %s' % (number, city, name, crossing, line))
    print('  %d campaigns of %d parts: %d parts in all' % (len(table.of(table_rows, 'front')), len(parts), len(table.of(table_rows, 'front')) * len(parts)))


if __name__ == '__main__':
    match sys.argv[1:2]:
        case ['told']:
            told()
        case ['card']:
            cards()
        case _:
            raise SystemExit(__doc__)
