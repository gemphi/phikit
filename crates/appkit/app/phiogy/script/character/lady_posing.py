"""The posing system (data/character/lady-posing.tsv): a pose is a few variables over the
joins - her weight, her head, a named shape an arm or a leg holds. Shapes are taken by
name from the measured moves (lady-pose.tsv) and mirrored to either side, so every number
is measured once and composed many times. The composed poses answer act.moves as any move
table does (lady.ready wires 'lady-posing' to here), so a scene row strikes them by name.

    py -3.13 -I script/character/lady.py posing [name ...]   the poses' cards and sheet"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lady
import table

TABLE = 'lady-posing'
SOURCE = 'lady-pose'  # the measured moves the shapes are taken from (the pose session's)
SIDE = 980            # pixels a pose card


def rows():
    return table.rows(TABLE)


def mirrored(kind, cells):
    """A measured row carried to the other side: her space is mirrored across x (+x her
    left), so ways flip their x, turns flip their y and z."""
    cells = [float(cell) for cell in cells]
    match kind:
        case 'aim' | 'knee':
            return [-cells[0], cells[1], cells[2]]
        case 'turn':
            return [cells[0], -cells[1], -cells[2]]
        case 'step':
            return [-cells[0], cells[1], cells[2], cells[3], -cells[4], -cells[5]]
    return cells


def measured():
    """The measured moves' rows by (move, kind, who): the shapes' source."""
    out = {}
    for kind in ('aim', 'turn', 'step', 'knee'):
        for move, who, *cells in table.of(table.rows(SOURCE), kind):
            out[(move, kind, who)] = [float(cell) for cell in cells]
    return out


def armed(source, move, side, to):
    """An arm shape worn on side `to`: the measured arm's aims and its hand's turn,
    mirrored when it was measured on the other side."""
    flip = side != to
    out = {'aim': [], 'turn': []}
    for bone in ('upper_arm_fk', 'forearm_fk'):
        cells = source.get((move, 'aim', '%s.%s' % (bone, side)))
        if cells is None:
            raise KeyError('%s has no %s.%s' % (move, bone, side))
        out['aim'].append(['%s.%s' % (bone, to)] + (mirrored('aim', cells) if flip else cells))
    hand = source.get((move, 'turn', 'hand_fk.%s' % side))
    if hand is not None:
        out['turn'].append(['hand_fk.%s' % to] + (mirrored('turn', hand) if flip else hand))
    return out


def legged(source, move, side, to):
    """A leg shape stood on side `to`: the measured step and knee, mirrored as the arm is."""
    flip = side != to
    step = source.get((move, 'step', side))
    knee = source.get((move, 'knee', side))
    if step is None:
        raise KeyError('%s has no step %s' % (move, side))
    out = {'step': [[to] + (mirrored('step', step) if flip else step)], 'knee': []}
    if knee is not None:
        out['knee'].append([to] + (mirrored('knee', knee) if flip else knee))
    return out


def moves():
    """Every composed pose, shaped as act.moves shapes a table's: name to its rows by
    what they do - so act.struck strikes a composed pose as it strikes a measured one."""
    told = rows()
    source = measured()
    arm = {name: (move, side) for name, move, side in table.of(told, 'arm')}
    leg = {name: (move, side) for name, move, side in table.of(told, 'leg')}
    shift, roll, dip = (float(cell) for cell in table.one(told, 'weight'))
    out = {}
    for name, _, weight, rx, ry, rz, arm_l, arm_r, leg_l, leg_r, grip, _ in table.of(told, 'pose'):
        w = float(weight)
        move = {'lean': [[shift * w, 0.0, dip, -2.0, -roll * w, 0.0]],
                'turn': [['head', float(rx), float(ry), float(rz)]],
                'aim': [], 'step': [], 'knee': [], 'grip': [], 'face': []}
        for shape, to in ((arm_l, 'L'), (arm_r, 'R')):
            told_arm = armed(source, *arm[shape], to)
            move['aim'] += told_arm['aim']
            move['turn'] += told_arm['turn']
        for shape, to in ((leg_l, 'L'), (leg_r, 'R')):
            told_leg = legged(source, *leg[shape], to)
            move['step'] += told_leg['step']
            move['knee'] += told_leg['knee']
        if grip != '-':
            side, share = grip.split(':')
            move['grip'].append([side, share])
        out[name] = move
    return out


def sheet(cards, ground, ink):
    """The composed poses on one page, named, on the series' pure light ground."""
    import place
    from PIL import Image, ImageDraw, ImageFont
    gap, foot = 14, 46
    high = max(one.height for _, one in cards)
    wide = max(one.width for _, one in cards)
    across = 4
    down = -(-len(cards) // across)
    page = Image.new('RGB', (across * (wide + gap) + gap, down * (high + foot + gap) + gap), ground)
    pen = ImageDraw.Draw(page)
    try:
        fount = ImageFont.truetype('segoeui.ttf', 28)
    except OSError:
        fount = ImageFont.load_default()
    for index, (name, one) in enumerate(cards):
        left, top = gap + (index % across) * (wide + gap), gap + (index // across) * (high + foot + gap)
        page.paste(one.convert('RGB'), (left + (wide - one.width) // 2, top), one)
        pen.text((left + 6, top + high + 8), name, font=fount, fill=ink)
    out = place.of('posing', 'posing.png')
    page.save(out)
    print('lady-posing: %d poses on %s' % (len(cards), out))


def run(names=()):
    """Each composed pose struck on her in its card's look and pictured on the pure light
    ground, one card a pose and all of them on one sheet: acro-lady/posing."""
    import act
    import heel
    import lady_heel
    import place
    import player
    import singer
    import venue
    import wear
    from PIL import Image
    lady.ready()
    singer.readied = lady.readied
    import bpy
    out_dir = place.of('posing')
    out_dir.mkdir(parents=True, exist_ok=True)
    known = moves()
    ground = tuple(int(cell) for cell in table.one(lady.rows(), 'ground'))
    cards = []
    for name, look, *_ in table.of(rows(), 'pose'):
        if names and name not in names:
            continue
        undone = wear.dressed(look if look.startswith('lady-') else 'lady-%s' % look)
        try:
            ready = lady.readied()
            scene, rig, eye = ready['scene'], ready['rig'], ready['eye']
            source, parts, mine = ready['source'], ready['parts'], ready['person']
            singer.grounded(scene, rig, lady_heel.NAME)
            instead = set(table.one(singer.rows(), 'instead'))
            tones = singer.tones()
            her = player.own(rig, player.faces(source, [mine], instead), parts)
            player.cast(her, mine, source, instead, tones[next(iter(tones))], set())
            stage = act.struck(rig, known[name], heel.TURN[lady_heel.NAME])
            scene.render.film_transparent = True
            scene.render.resolution_x = scene.render.resolution_y = SIDE
            venue.aimed(eye, (0.25, -1.0, 0.1), stage['centre'], stage['wide'], 50)
            out = out_dir / ('%s.png' % name)
            scene.render.filepath = str(out)
            bpy.ops.render.render(write_still=True)
            print('lady-posing: %s in %s' % (name, look), flush=True)
        finally:
            undone()
        cards.append((name, Image.open(out_dir / ('%s.png' % name)).convert('RGBA')))
    if cards:
        sheet(cards, ground, (29, 29, 27))
