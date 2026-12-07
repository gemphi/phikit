"""A pose set by hand in Phiogy, brought to the rig. Phiogy's viewer keeps a pose as a table
of its own (data/character/pose/<name>.tsv; src/part/viewer/row.rs, data/joint.tsv): its
picture, where it was taken from, the joints a person dragged over it and which of them they
set nearer the eye or farther, written as mark.tsv writes a pose; and its move, written as
act.tsv writes one, at rest. mark.py does the measuring, as for the poses marked by eye: it
strikes the move, lays our joints over the person's marks, says what is out, and with
`--mend` brings the move to the marks; the mended rows are then put in the pose's own table
in the place of the move it had, where singer.py strikes it from.

A flat picture does not say whether a limb points toward the eye or away, and mark.py keeps
the way the move has (and can lose it where a limb lies flat for a round). So each limb whose
joint a person set nearer or farther is pointed that way in the move (`deepened`): before
the measuring, an arm's way, a knee's pole and a foot's place by at least what
data/joint.tsv's `seed` rows say; and after the mending, an arm that came out pointing the
other way is mirrored in the picture's own plane, which leaves it where the picture has it.
The move is then measured once more as it stands in the table.

    python -I pose.py name [name ...] [--mend rounds] [--wearing look]
    python -I singer.py name --pose pose/name

`--wearing`: the look worn for the sheets (a table written as singer.tsv is, such as
`jacket`); without it, the singer's own.

The sheets go where mark.py puts them: the work folder's `singer/mark/<name>.jpg` (the marks
and our joints over the picture) and `<name>-beside.jpg` (the picture | ours). A pose kept
again in Phiogy keeps the mended move; its marks, view and depths are the new ones."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mark
import place
import table

TABLE = 'pose/%s'  # what a pose's own table is called
SMILE = 'smile'  # the face's rows: a control moved (metres) and turned (degrees) in her space
TOLD = '../joint'  # Phiogy's table of the pose pen, beside the characters' tables
HOLD = 'hold'    # what a move's hand holds: `none` hides the microphone


def shown_mic():
    """The microphone of her left hand as she stands (prop.py builds two, `prop-mike`, and
    `prop-mike-right`; each is skinned to its hand, so it is read off the deformed mesh): the
    middle of its `grille` part's faces, the middle of its foot ring, and her fist. None
    while she holds none."""
    import bpy
    from mathutils import Vector
    mic = bpy.data.objects.get('prop-mike')
    if mic is None:
        return None
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    seen = mic.evaluated_get(dg)
    mesh = seen.to_mesh()
    point = [(mic.matrix_world @ v.co).copy() for v in mesh.vertices]
    slot = list(mic['look']).index('grille')
    inside = {i for poly in mesh.polygons if poly.material_index == slot for i in poly.vertices}
    foot = {i for poly in mesh.polygons if poly.material_index != slot for i in poly.vertices}
    seen.to_mesh_clear()
    middle = lambda ids: sum((point[i] for i in ids), Vector()) / max(len(ids), 1)
    low = min(i for i in foot)
    rig = bpy.data.objects[table.source()['rig']]
    hand = rig.pose.bones['hand_fk.L']
    fist = rig.matrix_world @ ((hand.head + hand.tail) / 2)
    return mic, middle(inside), middle(range(low, low + prop_round())), fist


def prop_round():
    """How many points a ring of a turned prop has (prop.py's ROUND)."""
    import prop
    return prop.ROUND


def smiled(where, move):
    """act.struck wrapped so a move's own rows in its table (`where`, as a picture's `of`
    row names it) are struck after the move: `smile` rows (the face's controls moved and
    turned in her space, which act.py's moves never touch - the user, 3 December 2026:
    "bring this smile"). They stay across mends: no act rows. How deep the mic sits in her
    hand is the look's own `set mike` row (jacket.tsv), since it is skinned to the hand."""
    import act
    told = table.rows(where)
    rows = [cells[2:] for cells in told if cells and cells[0] == SMILE and cells[1] == move]
    whole = act.struck

    def struck(rig, move, turn, staged=False):
        mouthed()
        frame = whole(rig, move, turn, staged)
        for control, *cells in rows:
            number = [float(cell) for cell in cells]
            move_by, turn_by = number[:3], number[3:6]
            act.placed(rig, control, tuple(move_by), act.spun(turn_by) if turn_by else None)
        return frame
    return whole, struck


def mouthed():
    """The inside of her mouth coloured as the worn look's `mouth` rows say (material, colour):
    the character file gives gum, tongue and teeth one flat grey-white, which a picture drawn
    with colours and no shadow shows as an all-white mouth. Its colour as a picture shows it
    and as a render's surface takes it."""
    import bpy
    import singer
    for material, colour in table.of(table.rows(singer.LOOK), 'mouth'):
        found = bpy.data.materials.get(material)
        if found is None:
            continue
        linear = tuple((int(colour[k:k + 2], 16) / 255) ** 2.2 for k in (1, 3, 5))
        found.diffuse_color = (*linear, 1.0)
        base = found.node_tree and next((n for n in found.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if base:
            base.inputs['Base Color'].default_value = (*linear, 1.0)


def as_mark(name, read):
    """Something read as mark.py reads: it reads the one table, `mark`, so while `read` runs
    the reader hands it the pose's own table under that name - with mark.tsv's own `part`
    rows after it (the body parts whose angles are read: definitions every pose shares,
    which a pose's table does not repeat; only those whose joints the pose has marked) -
    and every other table as it is."""
    whole = table.rows

    def swapped(asked):
        if asked != 'mark':
            return whole(asked)
        own = whole(TABLE % name)
        marked = {cells[2] for cells in own if cells and cells[0] == 'mark' and cells[1] == name}
        # A joint named without its side is the middle of the two.
        known = lambda joint: joint in marked or {'%s.L' % joint, '%s.R' % joint} <= marked
        shared = whole('mark')
        # Its `roll` row too (the lines across her that tell her trunk's turn about its
        # length, read when a pose is mended by angle), unless the pose's own says otherwise.
        rolled = [cells for cells in shared if cells and cells[0] == 'roll' and not any(own_cells[:1] == ['roll'] for own_cells in own)]
        return own + rolled + [cells for cells in shared if cells and cells[0] == 'part' and all(known(joint) for joint in cells[2:4])]
    table.rows = swapped
    try:
        return read()
    finally:
        table.rows = whole


def pointed(way, along, sign, least):
    """A way moved along the way to the eye until it points toward it (sign 1) or from it
    (-1) by at least so much; left as it is where it already does."""
    deep = way.dot(along)
    return way + along * (sign * max(abs(deep), least) - deep) if deep * sign < least else way


def mirrored(way, along, sign):
    """A way that points from the eye where it is to point toward it, or the other way about,
    mirrored in the picture's plane: seen from the eye it lies as it did."""
    deep = way.dot(along)
    return way - along * (2 * deep) if deep * sign < 0 else way


def deepened(name, one, axes, mended_already):
    """The pose's table with its move pointed as the person set its joints nearer or farther,
    seen along `axes` (the picture's right, down and the way to the eye): where the table is,
    what it is to hold, and how many rows of the move were set. Before the mending a limb is
    pointed by at least its seed, and a row it has none of is made; after it, an arm is only
    mirrored where it points the other way."""
    from mathutils import Vector
    at, move = table.DATA / (one['table'] + '.tsv'), one['move']
    line = at.read_text(encoding='utf-8').splitlines()
    rows = [cells.split('\t') for cells in line]
    asked = [cells.split('\t') for cells in (table.DATA / ((TABLE % name) + '.tsv')).read_text(encoding='utf-8').splitlines()]
    told = table.rows(TOLD)
    near = table.of(told, 'depth')[0][0]
    seed = {kind: float(least) for kind, least in table.of(told, 'seed')}
    _, marks = mark.pictured(one)
    right, down, toward = axes
    level = Vector((toward.x, toward.y, 0.0)).normalized()
    count = 0
    for _, joint, word in (cells for cells in table.of(asked, 'deep') if cells[0] == name):
        base, side = joint.split('.')
        sign = 1 if word == near else -1
        control, upper, lower = next(limb for limb in mark.LIMB if limb[2] == base)
        match control:
            case 'upper_arm_fk' | 'forearm_fk':
                # An arm's way: to begin with, as the picture has it across and down.
                a, b = marks['%s.%s' % (upper, side)], marks['%s.%s' % (lower, side)]
                blank = (right * (b[0] - a[0]) + down * (b[1] - a[1])).normalized()
                kind, key, form, along = 'aim', '%s.%s' % (control, side), '%.2f', toward
            case 'thigh':
                kind, key, form, along, blank = 'knee', side, '%.3f', toward, Vector((0.0, 0.0, 0.0))
            case _:
                # A foot on the ground is moved along the ground.
                kind, key, form, along, blank = 'step', side, '%.3f', level if one['ground'] else toward, Vector((0.0, 0.0, 0.0))
        k = next((k for k, cells in enumerate(rows) if cells[:3] == [kind, move, key]), None)
        cells = rows[k] if k is not None else [kind, move, key] + [form % c for c in blank] + ['0'] * (3 if kind == 'step' else 0)
        was = Vector(tuple(float(c) for c in cells[3:6]))
        now = mirrored(was, along, sign) if mended_already and kind == 'aim' else pointed(was, along, sign, seed[kind])
        now = now.normalized() if kind == 'aim' else now
        fresh = cells[:3] + [form % c for c in now] + cells[6:]
        if k is None:
            rows.append(fresh)
            line.append('\t'.join(fresh))
        else:
            rows[k], line[k] = fresh, '\t'.join(fresh)
        count += k is None or fresh != cells
    return at, '\n'.join(line) + '\n', count


def mended(name, one):
    """The move's table (as the picture's `of` row names it) with the move mark.py mended
    from this picture (kept beside its sheet) in the place of the move it had: where the
    table is, and what it is to hold. Several pictures of one move each mend it in turn."""
    import act
    fresh = (place.of('pose', '%s.tsv' % name)).read_text(encoding='utf-8')
    at = table.DATA / (one['table'] + '.tsv')
    stays = [line for line in at.read_text(encoding='utf-8').splitlines() if line.split('\t')[:2] not in ([kind, one['move']] for kind in act.KIND)]
    return at, '\n'.join(stays) + '\n' + fresh


def kept(name, found, said):
    """A table written where something was set in it, and said."""
    at, text, *count = found
    if not count or count[0]:
        table.written(at, text, encoding='utf-8')
        print('pose: %s: %s' % (name, said % tuple(count)))
    return not count or count[0]


def told_where(name, one, ready, tall, turn_of):
    """Where every joint is, asked once more as the table stands and written beside the
    sheets (`<name>-joint.tsv`): ours and the mark, in pixels of the sheet, and her size
    there - what agree.py lays over the picture and asks about."""
    import act
    import bpy
    _, marks = mark.pictured(one)
    _, axes, _, size, ours, _, (a, b) = mark.held(ready['rig'], act.moves(one['table'])[one['move']], one, marks, turn_of)
    line = ['size	%.4f' % (size * tall / 100)]
    line += ['joint	%s	%.1f	%.1f	%.1f	%.1f' % (key, ours[key][0], ours[key][1], marks[key][0], marks[key][1]) for key in sorted(marks)]
    # The places that are no joint, as she stands: her mouth, and what she holds.
    right, down, _ = axes
    rig = ready['rig']
    pictured = lambda p: (b[0] + (p.dot(right) - a[0]) * size, b[1] + (p.dot(down) - a[1]) * size)
    spot = {'mouth': rig.matrix_world @ rig.pose.bones['lip.T'].head}
    held = shown_mic()
    if held:
        _, grille, _, fist = held
        spot.update(grille=grille, fist=fist)
    line += ['spot	%s	%.1f	%.1f' % (key, *pictured(p)) for key, p in sorted(spot.items())]
    (place.of('pose', '%s-joint.tsv' % name)).write_text('\n'.join(line) + '\n', encoding='utf-8')


def swept(name):
    """How far the view may be turned about her to find where a pose's marks fit (its table's
    `sweep` row: from, to, step, degrees), or None for mark.py's own. A flat drawing of a
    figure facing us is narrower than she is, and the widest sweep would turn her away to
    make her as narrow; held near facing us, her arms are mended as they show from the front."""
    for cells in table.rows(TABLE % name):
        if cells[:2] == ['sweep', name]:
            low, high, step = (int(cell) for cell in cells[2:5])
            return range(low, high + 1, step)
    return None


def settled(measure):
    """mark.py's measuring of a pose, and after its mending: the mended move put in the pose's
    table, its arms mirrored where they point against what the person set (seen from where
    the marks fit best), the move measured once more as the table now has it, and where every
    joint now is written for agree.py."""
    def twice(name, one, ready, tall, turn_of, rounds):
        whole = mark.SWEEP
        mark.SWEEP = swept(name) or whole
        try:
            once(name, one, ready, tall, turn_of, rounds)
        finally:
            mark.SWEEP = whole

    def once(name, one, ready, tall, turn_of, rounds):
        import act
        measure(name, one, ready, tall, turn_of, rounds)
        if rounds:
            kept(name, mended(name, one), 'its mended move is in its table')
            _, marks = mark.pictured(one)
            _, axes, *_ = mark.held(ready['rig'], act.moves(one['table'])[one['move']], one, marks, turn_of)
            if kept(name, deepened(name, one, axes, True), '%d of its arms mirrored to point as its depths say'):
                measure(name, one, ready, tall, turn_of, 0)
        told_where(name, one, ready, tall, turn_of)
    return twice


def partial(marked):
    """mark.py's laying, mending and sheet for a picture that shows only part of her (a
    crop of her hands, of her head): every joint is laid where ours lands as well as the
    marked ones, a joint not marked counts as agreeing (where ours has it) so the mending
    leaves its part as it is, and only bones whose two ends are marked are drawn. What it
    replaces, to be put back."""
    laid, mend, bone = mark.laid, mark.mended, mark.BONE

    def laid_all(ours, marks, axes, ground=False):
        size, place, out, (a, b) = laid(ours, marks, axes, ground)
        right, down, _ = axes
        full = {key: (b[0] + (p.dot(right) - a[0]) * size, b[1] + (p.dot(down) - a[1]) * size) for key, p in ours.items()}
        return size, {**full, **place}, out, (a, b)

    def mend_marked(move, axes, ours, size, place, marks, ground, by='place'):
        return mend(move, axes, ours, size, place, {**place, **marks}, ground, by)
    mark.laid, mark.mended = laid_all, mend_marked
    mark.BONE = [(a, b) for a, b in bone if a in marked and b in marked]
    return laid, mend, bone


def held_none(where, move):
    """singer.miked wrapped so a move whose table says `hold <move> none` holds no
    microphone (the showgirl's cigarette holder, the cover's folded arms): what it replaces."""
    import singer
    shown = singer.miked
    none = any(cells[:3] == [HOLD, move, 'none'] for cells in table.rows(where))

    def miked(parts, one_move):
        shown(parts, one_move)
        for made in {made for made, _, _ in parts if made.name.startswith('prop-mike')}:
            made.hide_render = made.hide_render or none
    singer.miked = miked
    return shown


def run(names, rounds, look=None):
    import bpy  # noqa: F401 - mathutils comes with it
    import act
    import singer
    import wear
    undone = wear.dressed(look) if look else (lambda: None)
    for name in names:
        one = as_mark(name, mark.told)[name]
        kept(name, deepened(name, one, mark.seen(one['view']), False), '%d rows of its move pointed as its depths say')
        whole, mark.measured = mark.measured, settled(mark.measured)
        acted, act.struck = act.struck, smiled(one['table'], one['move'])[1]
        shown = held_none(one['table'], one['move'])
        laid, mend, bone = partial(set(one['mark']))
        try:
            as_mark(name, lambda: mark.run([name], rounds))
        finally:
            mark.measured, act.struck, singer.miked = whole, acted, shown
            mark.laid, mark.mended, mark.BONE = laid, mend, bone
    undone()


if __name__ == '__main__':
    words = sys.argv[1:]
    given = lambda flag: words[words.index(flag) + 1] if flag in words else None
    first = next((k for k, word in enumerate(words) if word.startswith('--')), len(words))
    run(words[:first], int(given('--mend') or 0), given('--wearing'))
