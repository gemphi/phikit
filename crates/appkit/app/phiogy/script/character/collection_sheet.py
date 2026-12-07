"""All the jewels on one sheet, a collection of four beside the next: the earrings
(lobe.tsv), the necklaces (rope.tsv), the cuffs (cuff.tsv), the tiaras and brooches, from the pictures
lobe_picture.py and worn_picture.py took, into the work folder as `collection-sheet.png`."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import table

CELL, ACROSS = 270, 8  # pixels a jewel; jewels a row (two collections)
GROUND, INK = (52, 56, 64), (226, 226, 222)  # a dark ground, so clear stones and pearls read on it; its writing


def run():
    work = table.source()['work']
    jewels = [(name, family, work / 'lobe') for name, family, _ in table.of(table.rows('lobe'), 'lobe')]
    jewels += [(name, family, work / 'rope') for name, family in table.of(table.rows('rope'), 'rope')]
    jewels += [(row[0], row[1], work / 'cuff') for row in table.of(table.rows('cuff'), 'cuff')]
    jewels += [(name, family, work / kind) for kind in ('crown', 'pin') for name, family in table.of(table.rows(kind), kind)]
    sheet = Image.new('RGB', (ACROSS * CELL, -(-len(jewels) // ACROSS) * CELL), GROUND)
    pen = ImageDraw.Draw(sheet)
    for index, (name, family, folder) in enumerate(jewels):
        at = ((index % ACROSS) * CELL, (index // ACROSS) * CELL)
        found = folder / ('%s.png' % name)
        if found.exists():
            picture = Image.open(found).convert('RGBA').resize((CELL, CELL), Image.LANCZOS)
            sheet.paste(picture, at, picture)
        pen.text((at[0] + 8, at[1] + 6), '%s%s' % (name, '  ' + family if index % 4 == 0 else ''), fill=INK)
    sheet.save(work / 'collection-sheet.png')
    print('collection_sheet: %d jewels, %s' % (len(jewels), work / 'collection-sheet.png'))


if __name__ == '__main__':
    run()
