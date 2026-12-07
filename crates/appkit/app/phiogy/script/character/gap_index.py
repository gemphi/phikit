"""Indices for the gap-filling renders in _temp/kiro-assets (scenes and fashion), written
from the files that are actually there.

    python -I gap_index.py
"""
from pathlib import Path

ROOT = Path(r'C:\Users\phiac\Workspace\gemphi\_temp\kiro-assets')


def write(path, header, rows):
    with path.open('w', encoding='utf-8', newline='\n') as held:
        held.write('\t'.join(header) + '\n')
        for row in rows:
            held.write('\t'.join(row) + '\n')
    print('index: %s (%d rows)' % (path, len(rows)))


def scenes():
    rows = []
    kinds = {'wand': ('wand', 'wand'), 'beads': ('beads', 'silver'), 'drape': ('drape', 'gold'), 'sheer': ('sheer', 'scarlet')}
    for collection, (look, way) in kinds.items():
        folder = ROOT / 'scenes' / collection
        for picture in sorted(folder.glob('*.png')):
            if picture.stem.endswith('-sheet'):
                rows.append((collection, look, way, 'sheet', 'sheet', picture.name))
                continue
            move, _, view = picture.stem.rpartition('-')
            rows.append((collection, look, way, move, view, picture.name))
    for collection in ('acro-wars-trailer', 'acro-show-ride', 'ladies-coat'):
        folder = ROOT / 'scenes' / collection
        for pattern in ('*.png', '*.jpg'):
            for picture in sorted(folder.glob(pattern)):
                rows.append((collection, 'scene', '-', picture.stem, '-', picture.name))
    for picture in sorted((ROOT / 'scenes' / 'horse-tack').glob('*.png')):
        rows.append(('horse-tack', 'tack', 'wars', picture.stem, '-', picture.name))
    army = ROOT / 'scenes' / 'army-rear'
    if (army / 'index.tsv').exists():
        import csv
        with (army / 'index.tsv').open(encoding='utf-8', newline='') as held:
            for row in csv.DictReader(held, delimiter='\t'):
                rows.append(('army-rear', row['group'], row['member'], row['rank'], '-', row['file']))
        for picture in sorted(army.rglob('*.jpg')):
            rows.append(('army-rear', picture.parent.name, picture.stem, 'sheet', '-', str(picture.relative_to(army))))
    write(ROOT / 'scenes' / 'index.tsv', ('collection', 'look', 'colourway', 'move', 'view', 'file'), rows)


def fashion():
    rows = []
    for group in ('square-toe', 'blonde-sunglasses', 'show-jewels'):
        folder = ROOT / 'fashion' / group
        for picture in sorted(folder.rglob('*.png')):
            rows.append((group, picture.parent.name, picture.stem, str(picture.relative_to(ROOT / 'fashion'))))
    for picture in sorted((ROOT / 'scenes' / 'horse-tack').glob('*.png')):
        rows.append(('horse-tack', 'horse-tack', picture.stem, str(picture.relative_to(ROOT / 'scenes'))))
    write(ROOT / 'fashion' / 'index.tsv', ('item', 'look', 'picture', 'file'), rows)


if __name__ == '__main__':
    scenes()
    fashion()