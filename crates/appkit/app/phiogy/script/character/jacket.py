"""The eight jackets (the user, 3 December 2026: "make 8 jackets and reproduce this one on
the left bit by bit"): the reference jacket's look (data/character/jacket.tsv, the singer's
rows with the jacket's bits brought to the picture by overlay) worn in every one of the
table's colourways, pictured in the reproduced stand from its front, and laid out on one
sheet.

    python -I jacket.py [way ...] [--pose table] [--move name]

Pictures land where singer.py puts them (`singer/<way>/<move>-front.png`); the sheet is
`singer/sheet/jacket-eight.jpg`."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import table

LOOK = 'jacket'
POSE = 'pose/stage-4-stand-lotus-city'
MOVE = 'stage-4-stand-lotus-city'


def sheet(ways, move):
    """The eight fronts side by side, two rows of four, each named."""
    from PIL import Image, ImageDraw
    import place
    out = place.of('look')
    cell = [(way, Image.open(out / way / ('%s-front.png' % move)).convert('RGB')) for way in ways if (out / way / ('%s-front.png' % move)).exists()]
    if not cell:
        return print('jacket: nothing pictured')
    wide = 460
    high = int(wide * cell[0][1].height / cell[0][1].width)
    across = (len(cell) + 1) // 2
    board = Image.new('RGB', (across * wide, 2 * (high + 24)), (24, 24, 27))
    draw = ImageDraw.Draw(board)
    for k, (way, one) in enumerate(cell):
        x, y = (k % across) * wide, (k // across) * (high + 24)
        board.paste(one.resize((wide, high), Image.LANCZOS), (x, y))
        draw.text((x + 8, y + high + 4), way, fill=(235, 235, 240))
    kept = place.of('sheet', 'jacket-eight.jpg')
    kept.parent.mkdir(parents=True, exist_ok=True)
    board.save(kept, quality=90)
    print('jacket: %d of %d on %s' % (len(cell), len(ways), kept))


def run(ways, pose, move):
    import act
    import pose as posed
    import singer
    singer.wearing(LOOK)
    ways = ways or list(singer.tones())
    # Her smile is the pose table's own rows, struck as pose.py strikes them.
    acted, act.struck = act.struck, posed.smiled(pose, move)[1]
    try:
        singer.run([move], ways, ['front'], False, pose)
    finally:
        act.struck = acted
    sheet(ways, move)


if __name__ == '__main__':
    words = sys.argv[1:]
    given = lambda flag, fall: words[words.index(flag) + 1] if flag in words else fall
    first = next((k for k, word in enumerate(words) if word.startswith('--')), len(words))
    run(words[:first], given('--pose', POSE), given('--move', MOVE))
