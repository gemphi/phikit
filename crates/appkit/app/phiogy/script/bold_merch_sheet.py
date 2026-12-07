"""Drick's sheets cut for the Bold Foxes and Bold Pups merchandise page.

    py -3.13 -I script/bold_merch_sheet.py      (from crates/appkit/app/phiogy)

For every variant of `data/character/bold-merch.tsv`, reads its sheet from the `reference`
place (the PNG as downloaded from the Drive, never changed) and writes two pictures to the
`web` place: `<sheet>-card.webp`, the whole drawing, and `<sheet>-cell.webp`, its collar and
chest. The sheets are trait layers, clear around the drawing, and stay so; nothing in them is
changed. Every sheet is cut at one scale, so the looks keep their true sizes against each other.
`script/bold_merch_page.py` then puts them in the page.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'character'))
import table  # noqa: E402

WORK = 1024        # the size a sheet is studied at (its sheets are 2048 square)
MARGIN = 0.02      # room above the drawing, a share of the sheet
CARD = 960         # the card picture's width
CELL = 320         # the cell picture's width
CELL_SPAN = 0.55   # the cell's share of the sheet's width, centred on the collar


def bold():
    return table.rows('bold-merch')


def place(kind):
    folder = {k: where for k, where, *_ in table.of(bold(), 'place')}[kind]
    return table.source()['work'] / folder


def sheets():
    return [row[5] for row in table.of(bold(), 'variant')]


def studied_sheet(path):
    """The sheet at study size (its own transparency kept) and the first row the drawing reaches."""
    picture = Image.open(path).convert('RGBA').resize((WORK, WORK), Image.LANCZOS)
    rows = np.where((np.asarray(picture)[:, :, 3] > 8).any(axis=1))[0]
    return picture, int(rows[0])


def main():
    reference, web = place('reference'), place('web')
    missing = [s for s in sheets() if not (reference / f'{s}.png').exists()]
    if missing:
        sys.exit('missing in %s: %s' % (reference, ', '.join(missing)))
    web.mkdir(parents=True, exist_ok=True)
    studied = {s: studied_sheet(reference / f'{s}.png') for s in sheets()}
    top = max(0, min(t for _, t in studied.values()) - int(MARGIN * WORK))
    for name, (picture, _) in studied.items():
        band = picture.crop((0, top, WORK, WORK))
        card = band.resize((CARD, round(band.height * CARD / WORK)), Image.LANCZOS)
        card.save(web / f'{name}-card.webp', quality=84, method=6)
        span = int(CELL_SPAN * WORK)
        left = (WORK - span) // 2
        cell = picture.crop((left, top, left + span, WORK))
        cell = cell.resize((CELL, round(cell.height * CELL / span)), Image.LANCZOS)
        cell.save(web / f'{name}-cell.webp', quality=84, method=6)
    print('ok', len(studied), 'sheets, drawing from row', top, 'of', WORK, '->', web)


if __name__ == '__main__':
    main()
