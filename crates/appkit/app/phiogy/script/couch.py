"""The scroll couches, from the user's drawing of a couch's frame, built
as the jets are: straight lines and circles only.

    python script/couch.py            (from crates/appkit/app/phiogy)

Reads `data/once/couch.tsv`: the back's measures, its lattices, the
arms as chains of circles, the post's, the leg's and the seat's parts,
and the couches. Writes each back (one a number of seats and a
lattice), each arm and each band of the lounge chairs as an outline
into `data/once/` (`scroll-*.svg`, `couch-*.svg`),
their names into `source.tsv`, and the couches' rows at the foot of
`thing.tsv`; no other row is touched."""
from fractions import Fraction

from chain import box, g, keep, lines, number, outline, write

HEAD = '# The scroll couches, from data/once/couch.tsv by script/couch.py.'


def read():
    """The table's measures, lattices, arms, parts and couches."""
    table = {'measure': {}, 'open': {}, 'line': {}, 'part': [], 'couch': []}
    for line in lines('couch.tsv'):
        if not line.strip() or line.startswith('#'):
            continue
        cell = line.split('\t')
        match cell[0]:
            case 'measure':
                table['measure'][cell[1]] = [float(Fraction(v)) for v in cell[2].split()]
            case 'open':
                table['open'].setdefault(cell[1], []).append([float(v) for v in cell[2].split()])
            # An outline's circles, and its counter's.
            case 'line' | 'hole':
                value = [float(Fraction(v)) for v in cell[3].split()]
                circle = {'round': lambda x, y, r: ((x, y), r), 'hollow': lambda x, y, r: ((x, y), -r)}[cell[2]](*value)
                table['line'].setdefault(cell[1], {'line': [], 'hole': []})[cell[0]].append(circle)
            case 'part':
                table['part'].append(cell[1:])
            case 'couch' if cell[1] != 'name':
                table['couch'].append(cell[1:])
    return table


def hole(x0, y0, x1, y1, r):
    """A rounded box taken against the clock, a hole in the ring it is in."""
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    n = number
    return ('M%s %s' % (n(x1 - r), n(y0)) + 'L%s %s' % (n(x0 + r), n(y0)) + 'A%s %s 0 0 0 %s %s' % (n(r), n(r), n(x0), n(y0 + r))
            + 'L%s %s' % (n(x0), n(y1 - r)) + 'A%s %s 0 0 0 %s %s' % (n(r), n(r), n(x0 + r), n(y1))
            + 'L%s %s' % (n(x1 - r), n(y1)) + 'A%s %s 0 0 0 %s %s' % (n(r), n(r), n(x1), n(y1 - r))
            + 'L%s %s' % (n(x1), n(y0 + r)) + 'A%s %s 0 0 0 %s %s' % (n(r), n(r), n(x1 - r), n(y0)) + 'Z')


def ring(m, seats, a):
    """The back's outline, `a` across from its middle to each end: its
    lobes' corners, and round each neck the lobes' edges dipping in, at
    the top and at the foot. At its ends it meets the arms, its corners
    there as round as its edges only (`end`), so it stands against each
    arm's inner face the whole of its height."""
    top, foot, c, end = -m['top'][0], -m['foot'][0], m['corner'][0], meets(m)
    mid, neck, dip, sag = (top + foot) / 2, m['neck'][0], m['dip'][0], m['sag'][0]
    necks = [-a + k * 2 * a / seats for k in range(1, seats)]
    chain = [((-a + end, top + end), end)]
    for x in necks:
        chain += [((x - dip, top + c), c), ((x, mid - neck - sag), -sag), ((x + dip, top + c), c)]
    chain += [((a - end, top + end), end), ((a - end, foot - end), end)]
    for x in reversed(necks):
        chain += [((x + dip, foot - c), c), ((x, mid + neck + sag), -sag), ((x - dip, foot - c), c)]
    chain.append(((-a + end, foot - end), end))
    return chain


def reach(m, seats):
    """How far the couch reaches from its middle to the line its arms
    stand at (the back runs to their inner faces)."""
    return seats * m['seat'][0] / 2 + m['end'][0]


def meets(m):
    """How round a corner is where two parts meet: as round as the back's
    and the arms' edges, and a hair more, so the corner set in by them
    stays a corner."""
    return m['edge'][0] * m['depth'][0] + 0.001


def openings(m, pattern, seats, a):
    """Each lobe's openings, as boxes: the largest at the couch's end,
    smaller towards a neck; a lobe between two necks has its largest in
    its middle, a lobe between two ends its largest at both."""
    high = m['top'][0] - m['foot'][0] - 2 * m['inset'][0]
    mid = -(m['top'][0] + m['foot'][0]) / 2
    gap, spare = m['gap'][0], m['spare'][0]
    wide = 2 * a / seats
    out = []
    for j in range(seats):
        left, right = j == 0, j == seats - 1
        clear = lambda end: m['clear'][0] if end else m['clear'][1]
        start = -a + j * wide + clear(left)
        room = wide - clear(left) - clear(right)

        def order(k):
            first = pattern[:k]
            match (left, right):
                case (True, True):
                    return first + first[::-1]
                case (True, False):
                    return first
                case (False, True):
                    return first[::-1]
                case _:
                    return first[1:][::-1] + first[:1] + first[1:]

        natural = lambda seq: sum(w * high for w, _, _ in seq) + gap * (len(seq) - 1)
        seq = next((order(k) for k in range(len(pattern), 0, -1) if natural(order(k)) <= room * spare), [])
        if not seq:
            continue
        size = natural(seq)
        scale, extra = min(1.0, room / size), max(0.0, room - size) / (len(seq) + 1)
        x = start + extra
        for w, h, r in seq:
            x1 = x + w * high * scale
            y0, y1 = mid - h * high / 2, mid + h * high / 2
            out.append((x, y0, x1, y1, r * min(x1 - x, y1 - y0) / 2))
            x = x1 + gap * scale + extra
    return out


def inset(chain, by):
    """A chain of circles set in by a width: what is drawn of an outline
    whose solid grows back out by its rounded edge, so its faces are where
    the chain was. A round corner is that much less round, a hollow that
    much more."""
    out = [((x, y), r - by) for (x, y), r in chain]
    for ((x, y), r), (_, was) in zip(out, chain):
        assert was <= 0 or r > 0, 'a corner less round than %s cannot be set in by it, at %s %s' % (by, x, y)
    return out


def main():
    table = read()
    m, sources, rows, made = table['measure'], [], [], set()
    depth, back, edge = m['depth'][0], m['back'][0], m['edge'][0]
    top, foot = m['top'][0], m['foot'][0]
    # How large each corner's foot is: the ball of its thing.
    feet = {part[0]: float(part[3].split()[0]) / 2 for part in table['part'] if part[1] == 'foot'}
    # How round the back's and the arms' edges are; the outlines of both
    # are drawn set in by it, so their faces are where the table says.
    bevel = edge * depth
    # The arms and the bands, one outline each, its counter cut out of
    # it; where each stands is a couch's or a chair's.
    arm = {}
    for kind, chain in table['line'].items():
        drawn = inset(chain['line'], bevel) if kind.startswith('arm-') else chain['line']
        path, point = outline(drawn)
        path += outline(chain['hole'], True)[0] if chain['hole'] else ''
        name = 'couch-' + kind
        write(name, path, point, 'The %s of the couches: lines and circles, from data/once/couch.tsv by script/couch.py.' % kind)
        sources.append(name)
        # The arm's faces: the box of the chain the table gives.
        arm[kind] = (chain['line'], box(outline(chain['line'])[1]))
    # The post, the leg and a bench of each length.
    seats_of = sorted({int(c[1]) for c in table['couch']})
    # The base reaches back to the back's rear, under it; the cushions
    # back to its front, against the plinth it stands on. Across, it runs
    # under the arms to their outer faces, the posts at its corners.
    rear, face = back - depth / 2, back + depth / 2
    (base_front, seat_front), sill = m['ahead'], m['sill'][0]
    bottom = max(y for (_, y), _ in arm['arm-tall'][0])
    under = -min(x - r for (x, y), r in arm['arm-tall'][0] if y == bottom)
    # Each arm's inner face, in from the line it stands at: the back and
    # the plinth under it run from one arm's inner face to the other's,
    # meeting them and going into neither.
    inner = max(x + r for (x, y), r in arm['arm-tall'][0] if r > 0)
    for part in table['part']:
        for n in (seats_of if part[0] == 'bench' else [0]):
            cell = [part[0] + ('-%d' % n if n else '')] + part[1:]
            out = reach(m, max(n, 1))
            fill = {'{wide}': g(2 * (out + under)), '{first}': g(-(n - 1) * m['seat'][0] / 2), '{repeat}': '-' if n == 1 else '%d %s 0 0' % (n, g(m['seat'][0])),
                    '{deep}': g(base_front - rear), '{middle}': g((base_front + rear) / 2), '{seat}': g(seat_front - face), '{within}': g((seat_front + face) / 2),
                    '{long}': number(2 * (out - inner)), '{high}': g(foot - sill), '{depth}': g(depth), '{lift}': g((foot + sill) / 2), '{back}': g(back), '{edge}': number(meets(m) / min(depth, foot - sill))}
            text = '\t'.join(cell)
            for key, value in fill.items():
                text = text.replace(key, value)
            rows.append(text)
    for name, seats, kind, lattice, frame, cushion, trim in table['couch']:
        seats = int(seats)
        a = reach(m, seats)
        inner = max(x + r for (x, y), r in arm['arm-' + kind][0] if r > 0)
        chain = ring(m, seats, a - inner)
        back_name = 'scroll-back-%d-%s' % (seats, lattice)
        # The back, its faces where the table says (from post to post, from
        # the plinth up): drawn set in by its rounded edge, which the solid
        # grows back by. Its openings are drawn as they are: the edge grows
        # into them too, so the bars between them are that much wider
        # (two openings are nearer than two edges' rounding).
        if back_name not in made:
            path, point = outline(inset(chain, bevel))
            path += ''.join(hole(*o) for o in openings(m, table['open'][lattice], seats, a - inner))
            write(back_name, path, point, 'The back of a scroll couch of %d seats, its lattice %s: lines and circles, from data/once/couch.tsv by script/couch.py.' % (seats, lattice))
            sources.append(back_name)
            made.add(back_name)
        high = top - foot
        rows.append('\t'.join([name, 'back', 'outline', '0 %s %s' % (g(high), g(depth)), '0 %s %s' % (g((top + foot) / 2), g(back)), '-', number(bevel / (high - 2 * bevel)), frame, back_name, '-']))
        # Each arm: the horn seen from the front, swept from the back's rear
        # to the base's front, standing on the base, the right one turned to
        # face the other way. Its eye lies on each end of its tip: a round
        # ring as large as the tip, centred on it, so its rim is the tip's
        # outline and meets the arm's leaning sides where they leave it.
        chain_of, (x0, y0, x1, y1) = arm['arm-' + kind]
        (tx, ty), tr = chain_of[0]
        tall, across, deep = y1 - y0, (x0 + x1) / 2, base_front - rear
        (hollow, proud) = m['ring']
        for side, turn in ((-1, '-'), (1, '0 180 0')):
            rows.append('\t'.join([name, 'arm', 'outline', '0 %s %s' % (g(tall), g(deep)), '%s %s %s' % (g(side * (a - across)), g(-(y0 + y1) / 2), g((base_front + rear) / 2)), turn, number(bevel / (tall - 2 * bevel)), frame, 'couch-arm-' + kind, '-']))
            for z in (base_front + proud / 2, rear - proud / 2):
                rows.append('\t'.join([name, 'ring', 'bloom', '%s %s %s' % (number(2 * tr), number(2 * tr), number(proud)), '%s %s %s' % (number(side * (a - tx)), number(-ty), number(z)), '-', '0.3', trim, '0 0 %s' % number(hollow), '-']))
        # A foot at each corner: flush with the base's end and its back or
        # its front, the post's behind, the leg's in front.
        swap = 'frame=%s trim=%s' % (frame, trim)
        for part, z in (('couch-post', rear), ('couch-leg', base_front)):
            r = feet[part]
            x, z = a + under - r, z + r if z < 0 else z - r
            rows.append('\t'.join([name, part[6:], 'thing', '1', '%s 0 %s' % (number(-x), number(z)), '-', '-', swap, part, '2 %s 0 0' % number(2 * x)]))
        rows.append('\t'.join([name, 'body', 'thing', '1', '0 0 0', '-', '-', 'frame=%s cushion=%s' % (frame, cushion), 'bench-%d' % seats, '-']))
    # thing.tsv: the old rows of these things go; the new at the foot.
    named = {row.split('\t')[0] for row in rows}
    text = [line for line in lines('thing.tsv') if line != HEAD and line.split('\t')[0] not in named]
    while text and not text[-1].strip():
        text.pop()
    keep('thing.tsv', '\n'.join(text + [HEAD] + rows) + '\n')
    head = "# The couches' backs, arms and bands, from data/once/couch.tsv by script/couch.py."
    # Every outline this script wrote before goes, and is written again.
    ours = lambda name: name in sources or name.startswith(('couch-', 'scroll-'))
    kept = [line for line in lines('source.tsv') if line != head and not ours(line.split('\t')[0])]
    while kept and not kept[-1].strip():
        kept.pop()
    keep('source.tsv', '\n'.join(kept + [head] + ['%s\t%s.svg' % (s, s) for s in sources]) + '\n')
    print('%d couches, %d outlines, %d rows' % (len(table['couch']), len(sources), len(rows)))


main()
