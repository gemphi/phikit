"""Ours laid OVER the reference, at the same size - the user (3 December 2026): "overlaying
is the method ever and with same same size ... ask where is what and not twist the
character, match up or overlay and only look where they don't agree."

For a pose mark.py or pose.py has measured (the work folder's `singer/mark/` holds the
reference cut to the figure and ours rendered at the same pixels from the same side), this
lays ours over the reference at half strength and draws, in red, ONLY what does not agree:
each joint that is out by more than AGREE hundredths of her height, an arrow from ours to
the mark, named; so too each `spot` of the pose's table (the mouth, the mic's grille, the
fist - places that are no joint, read off the picture by hand) against where ours has it
(pose.py dumps them beside the joints); the rest is left alone. The questions are printed the same way: only the
joints that are out, each as `where is <joint>? picture: here, ours: there`.

    python -I agree.py name [name ...]

The sheet goes beside the others: `singer/mark/<name>-agree.jpg`. The joints come from
`<name>-joint.tsv`, which pose.py leaves after measuring; without it the overlay is drawn
alone, with nothing to disagree about, and says so."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import table

from PIL import Image, ImageDraw

AGREE = 2.0  # hundredths of her height: nearer than this, a joint agrees
OVER = 0.55  # how strongly ours lies over the reference


def folder():
    import place
    return place.of('pose')


def joints(name):
    """Where each joint is, as pose.py measured last: ours and the mark, in pixels of the
    sheet; her size there (pixels a hundredth of her height); and ours' spots (the mouth,
    the grille, the fist). None where not measured."""
    at = folder() / ('%s-joint.tsv' % name)
    if not at.exists():
        return None
    rows = [line.split('\t') for line in at.read_text(encoding='utf-8').splitlines() if line.strip() and not line.startswith('#')]
    size = float(table.one(rows, 'size')[0])
    spot = {cells[0]: tuple(float(c) for c in cells[1:3]) for cells in table.of(rows, 'spot')}
    return size, {cells[0]: tuple(float(c) for c in cells[1:5]) for cells in table.of(rows, 'joint')}, spot


def spots(name, wide, high):
    """The pose table's own spots: where the picture has the mouth, the grille, the fist
    (hundredths of the picture, set by hand), in pixels of a sheet so large."""
    at = table.DATA / ('pose/%s.tsv' % name)
    if not at.exists():
        return {}
    rows = [line.split('\t') for line in at.read_text(encoding='utf-8').splitlines() if line.strip() and not line.startswith('#')]
    return {cells[2]: (float(cells[3]) / 100 * wide, float(cells[4]) / 100 * high) for cells in rows if cells[0] == 'spot' and cells[1] == name and len(cells) >= 5}


def overlaid(name):
    """The overlay written: how many joints disagree, or None where ours is not rendered."""
    ref = folder() / ('%s.jpg' % name)
    ours = folder() / ('%s-ours.png' % name)
    if not ref.exists() or not ours.exists():
        print('agree: %s is not measured yet (pose.py or mark.py first)' % name)
        return None
    # The clean cut is made again from the pose's own table (the one
    # Phiogy wrote, pose.py's), or from mark.tsv for a pose marked by eye.
    import mark
    whole = table.rows
    table.rows = lambda asked: whole('pose/%s' % name if asked == 'mark' and (table.DATA / ('pose/%s.tsv' % name)).exists() else asked)
    try:
        under, marks = mark.pictured(mark.told()[name])
    finally:
        table.rows = whole
    over = Image.open(ours).convert('RGBA')
    if over.size != under.size:
        over = over.resize(under.size, Image.LANCZOS)
    faded = over.copy()
    faded.putalpha(over.getchannel('A').point(lambda a: int(a * OVER)))
    sheet = Image.alpha_composite(under.convert('RGBA'), faded).convert('RGB')
    draw = ImageDraw.Draw(sheet)
    measured = joints(name)
    out = []
    if measured:
        size, at, ours_spot = measured
        told_spot = spots(name, *under.size)
        asked = sorted(at.items()) + sorted((key, (*ours_spot[key], *told_spot[key])) for key in ours_spot.keys() & told_spot.keys())
        for joint, (ox, oy, mx, my) in asked:
            far = ((ox - mx) ** 2 + (oy - my) ** 2) ** 0.5 / size
            if far <= AGREE:
                continue
            out.append((far, joint))
            draw.line((ox, oy, mx, my), fill=(255, 40, 40), width=3)
            draw.ellipse((mx - 5, my - 5, mx + 5, my + 5), outline=(255, 40, 40), width=3)
            draw.text((min(ox, mx) + 6, min(oy, my) - 14), joint, fill=(255, 40, 40))
            print('agree: %s: where is %s? picture: %.0f,%.0f; ours: %.0f,%.0f - out by %.1f' % (name, joint, mx, my, ox, oy, far))
    else:
        draw.text((8, 8), 'not measured: the overlay alone', fill=(255, 40, 40))
        print('agree: %s: no joints measured yet, the overlay alone' % name)
    kept = folder() / ('%s-agree.jpg' % name)
    sheet.save(kept, quality=92)
    said = ', '.join('%s %.1f' % (joint, far) for far, joint in sorted(out, reverse=True)) or 'every joint agrees'
    print('agree: %s: %s (past %.1f hundredths); %s' % (name, said, AGREE, kept))
    return len(out)


if __name__ == '__main__':
    for name in sys.argv[1:]:
        overlaid(name)
