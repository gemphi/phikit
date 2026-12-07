"""The trailer's faces made ready (data/character/trailer.tsv's `face` rows): each is one of
the Bold worlds' own display faces, kept by the workspace packed for the web; here it is
unpacked beside the show, where the trailer's lettering reads it.

    python typeface.py

Run by the plain python (the one with the font tools), not `-I`."""
import sys
from pathlib import Path

from fontTools.ttLib import TTFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import place
import table

WORKSPACE = table.HERE.parents[4]


def run():
    out = place.of('show', 'font')
    out.mkdir(parents=True, exist_ok=True)
    for kind, path in table.of(table.rows('trailer'), 'face'):
        font = TTFont(WORKSPACE / path)
        font.flavor = None
        made = out / ('%s.%s' % (Path(path).stem, 'otf' if 'CFF ' in font else 'ttf'))
        font.save(made)
        print("typeface: %s -> %s" % (kind, made))


if __name__ == '__main__':
    run()
