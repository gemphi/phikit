"""The safeguards (data/character/guard.tsv): every look table and move table it names read
before anything is pictured, and each fault that was once met in a picture caught in the
tables instead - a short skirt with nothing under it, a hem under a shoe's top, two shells
lying in each other, a cut shell without its skin, an arm band the arm would be swung clear
of, a garment without a colour, a hat over a ponytail, hips lowered in a move she stands in.
No Blender: it reads tables only.

    python guard.py            the grid of every table checked, and every issue in words
    guard.stopped(look, where, moves)   for a runner: the issues of one look and its moves

The grid is also written to the work folder's `singer/sheet/guard.tsv`."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import place
import table

NONE = '-'


def told():
    """The table: heights, shoe tops, rules (figure, words), arm bones, held props, low moves,
    and what to check."""
    rows = table.rows('guard')
    figure = lambda cell: None if cell == NONE else float(cell)
    return {'height': {name: float(high) for name, high in table.of(rows, 'height')},
            'top': {shoe: float(high) for shoe, high in table.of(rows, 'top')},
            'rule': {key: (figure(cell), ' '.join(words)) for key, cell, *words in table.of(rows, 'rule')},
            'arm': tuple(table.one(rows, 'arm')), 'held': set(table.one(rows, 'held')),
            'low': {(where, move) for where, move in table.of(rows, 'low')},
            'check': table.of(rows, 'check')}


def reach(low, high, outlines):
    """A garment's heights: its own, drawn in to the outlines it is cut to (all of them together)."""
    low, high = (float(low) if low != NONE else 0.0), (float(high) if high != NONE else 9.0)
    tall = [float(corner.split(':')[1]) for outline in outlines for corner in outline]
    return (max(low, min(tall)), min(high, max(tall))) if tall else (low, high)


def read(look):
    """A look table as the safeguards need it: its shells and wraps (how far off, their
    heights, a shell's bones' rule), layers, slits, kept and cut names, sleeves, looks,
    colours, props, shoe, what it is worn instead of."""
    rows = table.rows(look)
    cut = {}
    for name, _, *corners in table.of(rows, 'shape'):
        cut.setdefault(name, []).append(corners)
    shell = {name: {'off': float(off), 'reach': reach(low, high, cut.get(name, [])), 'rule': rule} for name, off, low, high, *rule in table.of(rows, 'sheath')}
    wrap = {name: {'off': float(off), 'reach': reach(low, high, cut.get(name, []))} for name, off, low, high, *_ in table.of(rows, 'wrap')}
    first = next((way for way, *_ in table.of(rows, 'colour')), None)
    return {'shell': shell, 'wrap': wrap, 'cut': set(cut),
            'layer': {name: (base, float(over)) for name, base, over, *_ in table.of(rows, 'layer')},
            'slit': [(name, float(top)) for name, _, top, _ in table.of(rows, 'slit')],
            'keep': {name for cells in table.of(rows, 'keep') for name in cells}, 'net': {name for name, *_ in table.of(rows, 'net')},
            'sleeve': {name for cells in table.of(rows, 'sleeve') for name in cells},
            'look': dict(table.of(rows, 'look')), 'colour': {name for way, name, _ in table.of(rows, 'colour') if way == first},
            'part': {part for _, part, *_ in table.of(rows, 'turn')} | {part for _, part, *_ in table.of(rows, 'ring')},
            'set': [(prop, how) for prop, _, how, *_ in table.of(rows, 'set')], 'stud': {cells[5] if len(cells) > 5 else 'stud' for cells in table.of(rows, 'stud')},
            'shoe': (table.of(rows, 'shoe') or [[None, None]])[0], 'instead': set(table.one(rows, 'instead'))}


def brief(one, rule, known):
    """Short or slit skirts with nothing over her crotch under them."""
    crotch = known['height']['crotch']
    covered = any(shell['reach'][0] <= crotch <= shell['reach'][1] and name not in one['net'] for name, shell in one['shell'].items())
    open_ = {name for name, top in one['slit'] if top > crotch}
    return [name for name, wrap in one['wrap'].items() if not covered and wrap['reach'][1] > crotch and (wrap['reach'][0] > rule or name in open_)]


def hem(one, rule, known):
    """Wraps whose foot is under her shoe's top."""
    top = known['top'].get(one['shoe'][0])
    return [name for name, wrap in one['wrap'].items() if top is not None and wrap['reach'][0] < top + rule]


def stack(one, rule, known):
    """Pairs of shells (a layer counted on its shell), or of wraps, that share heights and lie
    closer than the rule - but a shell on her arms alone against one that leaves her arms out."""
    armed = lambda shell: shell['rule'][:1] == ['with']
    shells = {name: (shell['off'], shell['reach'], armed(shell)) for name, shell in one['shell'].items()}
    for name, (base, over) in one['layer'].items():
        shells[name] = (one['shell'][base]['off'] + over, one['shell'][base]['reach'], armed(one['shell'][base]))
    wraps = {name: (wrap['off'], wrap['reach'], False) for name, wrap in one['wrap'].items()}
    out = []
    for group in (shells, wraps):
        names = sorted(group)
        for k, a in enumerate(names):
            for b in names[k + 1:]:
                (off, (low, high), arm), (other, (foot, head), limb) = group[a], group[b]
                base = [one['layer'].get(name, (name,))[0] for name in (a, b)]  # a layer and its shell, or two layers of one shell, lie apart by their places
                own = group is shells and base[0] == base[1]
                if not own and arm == limb and min(high, head) - max(low, foot) > 0.02 and abs(off - other) < rule:
                    out.append('%s and %s' % (a, b))
    return out


def keep(one, rule, known):
    """Shells cut to an outline whose skin is not kept drawn."""
    return sorted(name for name in one['cut'] if name in one['shell'] and name not in one['keep'])


def sleeve(one, rule, known):
    """Shells worn on her arms alone, and props worn round a wrist, not named as sleeves."""
    arms = [name for name, shell in one['shell'].items() if shell['rule'][:1] == ['with'] and all(bone.startswith(known['arm']) for bone in shell['rule'][1:])]
    wrists = [prop for prop, how in one['set'] if how == 'grip' and prop not in known['held']]
    return sorted(name for name in arms + wrists if name not in one['sleeve'])


def look(one, rule, known):
    """Garments without a look; looks without a colour in the first colourway."""
    bare = [name for name in list(one['shell']) + list(one['wrap']) + list(one['layer']) if name not in one['look']]
    needs = set(one['look'].values()) | one['part'] | one['stud'] | ({one['shoe'][1]} if one['shoe'][1] else set())
    return sorted(bare) + sorted('colour of %s' % name for name in needs - one['colour'])


def tail(one, rule, known):
    """Hats worn over her ponytail."""
    return sorted(prop for prop, how in one['set'] if how == 'crown' and 'tail' not in one['instead'])


LOOK = {'brief': brief, 'hem': hem, 'stack': stack, 'keep': keep, 'sleeve': sleeve, 'look': look, 'tail': tail}


def hips(where, rule, known):
    """A move table's moves she stands in with her hips lowered beyond the rule."""
    rows = table.rows(where)
    seated = {move for move, *_ in table.of(rows, 'seat')}
    return sorted('%s (%s)' % (move, cells[2]) for move, *cells in table.of(rows, 'lean')
                  if move not in seated and (where, move) not in known['low'] and float(cells[2]) < rule)


MOVE = {'hips': hips}


def checked(kind, name, known=None):
    """A table's issues: safeguard to what fails it."""
    known = known or told()
    match kind:
        case 'look':
            one = read(name)
            return {key: check(one, known['rule'][key][0], known) for key, check in LOOK.items()}
        case 'move':
            return {key: check(name, known['rule'][key][0], known) for key, check in MOVE.items()}


def stopped(look_, where, moves):
    """For a runner: the issues of one look and of the moves it is pictured in, in words -
    none: go."""
    known = told()
    found = [(key, what) for key, issues in checked('look', look_, known).items() for what in issues]
    found += [(key, what) for key, issues in checked('move', where, known).items() for what in issues if what.split(' ')[0] in moves]
    return ['%s: %s - %s' % (key, what, known['rule'][key][1]) for key, what in found]


def run():
    known = told()
    keys = list(LOOK) + list(MOVE)
    lines, issues = [['table', *keys]], []
    for kind, name in known['check']:
        found = checked(kind, name, known)
        lines.append([name] + [NONE if key not in found else 'ok' if not found[key] else str(len(found[key])) for key in keys])
        issues += ['%s\t%s\t%s\t%s' % (name, key, what, known['rule'][key][1]) for key, what in ((key, what) for key, some in found.items() for what in some)]
    wide = [max(len(line[k]) for line in lines) for k in range(len(lines[0]))]
    for line in lines:
        print('  '.join(cell.ljust(wide[k]) for k, cell in enumerate(line)))
    print()
    for issue in issues:
        print(issue.replace('\t', ' | '))
    text = '\n'.join('\t'.join(line) for line in lines) + '\n\n' + '\n'.join(issues) + '\n'
    out = place.of('sheet', 'guard.tsv')
    out.write_text(text, encoding='utf-8')
    print('\nguard: %d tables, %d issues; %s' % (len(lines) - 1, len(issues), out))


if __name__ == '__main__':
    run()
