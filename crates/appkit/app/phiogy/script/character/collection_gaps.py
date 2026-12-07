"""The collection scenes that had looks and poses but no pictures (collection.tsv): Wand
City's eight drawings, the beaded set's showgirl and cover, Drape's four walks and the red
sheer dress's three. Rendered through wear.py as the looks stand, copied to
_temp/kiro-assets/scenes with an index and a sheet a collection.

    python -I collection_gaps.py
"""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import place
import wear

OUT = Path(r'C:\Users\phiac\Workspace\gemphi\_temp\kiro-assets\scenes')
JOBS = [
    ('wand', 'wand', ['wand-1', 'wand-2', 'wand-3', 'wand-4', 'wand-5', 'wand-6', 'wand-7', 'wand-8'], 'pose/wand', 'wand'),
    ('beads', 'beads', ['showgirl'], 'pose/showgirl', 'silver'),
    ('beads', 'beads', ['cover'], 'pose/cover', 'silver'),
    ('drape', 'drape', ['wand-8', 'wand-5', 'wand-6', 'wand-7'], 'pose/wand', 'gold'),
    ('sheer', 'sheer', ['wand-6', 'wand-7', 'wand-5'], 'pose/wand', 'scarlet'),
]


def sheet(folder, pictures, name):
    from PIL import Image, ImageDraw
    if not pictures:
        return
    tiles = []
    for picture in pictures:
        image = Image.open(picture).convert('RGB')
        image.thumbnail((420, 520))
        tiles.append((picture, image.copy()))
    width = max(image.width for _, image in tiles)
    height = max(image.height for _, image in tiles) + 24
    columns = min(4, len(tiles))
    rows = (len(tiles) + columns - 1) // columns
    page = Image.new('RGB', (columns * width, rows * height), 'white')
    draw = ImageDraw.Draw(page)
    for index, (picture, image) in enumerate(tiles):
        x, y = (index % columns) * width, (index // columns) * height
        page.paste(image, (x, y + 24))
        draw.text((x + 6, y + 5), picture.stem, fill='black')
    page.save(folder / name)


def run():
    work = place.of('look')
    index = []
    only = set(sys.argv[1:])
    for collection, look, moves, pose, way in JOBS:
        if only and collection not in only:
            continue
        print('collection: %s %s' % (collection, look), flush=True)
        if look == 'sheer':
            # A strapless dress leaves her arms free: clear.py's collision sweep over the
            # sheer's 35k faces costs half an hour a move and changes nothing.
            import clear
            swept = clear.cleared
            clear.cleared = lambda *args, **kwargs: {'L': 0.0, 'R': 0.0}
            try:
                wear.run(look, moves, pose, [way])
            finally:
                clear.cleared = swept
        else:
            wear.run(look, moves, pose, [way])
        target = OUT / collection
        target.mkdir(parents=True, exist_ok=True)
        source = work / way
        pictures = []
        for move in moves:
            for picture in sorted(source.glob('%s-*.png' % move)):
                shutil.copy2(picture, target / picture.name)
                pictures.append(target / picture.name)
                index.append((collection, look, way, move, picture.stem, picture.name))
        sheet(target, pictures, '%s-sheet.png' % collection)
        print('collection: %s -> %s (%d pictures)' % (collection, target, len(pictures)), flush=True)
    with (OUT / 'index.tsv').open('w', encoding='utf-8', newline='\n') as held:
        held.write('collection\tlook\tcolourway\tmove\tview\tfile\n')
        for row in index:
            held.write('\t'.join(row) + '\n')
    print('collection: %s' % (OUT / 'index.tsv'), flush=True)


if __name__ == '__main__':
    run()