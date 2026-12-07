"""One form of an LS fashion house line's boot (data/character/ls-fashion.tsv, what the house's
lines share, and ls-fashion-<line>.tsv, each line's boot and forms): the designer's own points
moved to the drawn shape, nothing cut off and nothing added. Pure arithmetic on the pieces'
points, so it runs inside Blender (ls_shoe.py) and outside it alike.

    rows(line)             the rows one line is made from: the house's and the line's own
    chosen(words)          the lines and shoes a script's words name (no words: every line)
    shaped(pieces, form)   new points a piece, each face's part (body, band, trim, cap, ...), the
                           foot's turn (degrees)
    folded(pieces, new, turn)   where a form folds the upper back on itself beyond the
                           designer's own seams (none is the only answer a made shoe may have)

`pieces`: {'upper' | 'sole' | 'detail': (points, edges, faces)}, points as (x, y, z) in metres,
the toe toward -y, the ground at z 0. `form`: what form(rows, key) reads for one shoe; every
number the moving takes is a row of the tables."""
import math

import table

UPPER, SOLE, DETAIL = 'upper', 'sole', 'detail'
HOUSE = 'ls-fashion'


def lines():
    """The house's lines, in order."""
    return table.one(table.rows(HOUSE), 'range')


def rows(line):
    """The rows one line is made from: the house's, then the line's own."""
    return table.rows(HOUSE) + table.rows('%s-%s' % (HOUSE, line))


def measure_table(line):
    """The table ls_shoe.py writes a line's measures to."""
    return '%s-%s-measure' % (HOUSE, line)


def sheet_file(line):
    """The file name of a line's sheet (ls_shoe_picture.py draws it, the line's workbook shows it)."""
    return 'ls-%s-sheet.png' % line


def line_book_file(line):
    """The file name of a line's workbook (ls_shoe_book.py)."""
    return 'ls-%s.xlsx' % line


def on_last(pieces, rows):
    """The pieces set along the house last: moved toe to heel so the sole's tip is at the last's
    (the designers placed their shoes a little apart along it)."""
    shift = numbers(rows, 'last')['tip'][0] - min(q[1] for q in pieces[SOLE][0])
    return {piece: ([(x, y + shift, z) for x, y, z in points], edges, faces) for piece, (points, edges, faces) in pieces.items()}


def chosen(words):
    """The lines a script's words name and the shoes among them: `<line> [shoe ...]`, or no
    words for every line and all its shoes."""
    known = lines()
    if not words:
        return known, []
    if words[0] not in known:
        raise SystemExit('not a line of the house: %s (the lines: %s)' % (words[0], ', '.join(known)))
    return [words[0]], list(words[1:])


def cells(rows, word, key):
    return [row for row in table.of(rows, word) if row[0] == key]


def numbers(rows, word):
    """A table's rows of one word as {name: [numbers]}."""
    return {name: [float(cell) for cell in rest] for name, *rest in table.of(rows, word)}


def form(rows, key):
    """Everything the tables say of one shoe's form, and how the line's boot is moved."""
    one = lambda word: (cells(rows, word, key) or [None])[0]
    pairs = lambda row: [tuple(float(part) for part in cell.split(':')) for cell in row[1:]] if row else []
    top, toe, cap, heel = one('top'), one('toe'), one('cap'), one('heel')
    ring = {name: int(n[0]) for name, n in numbers(rows, 'ring').items()}
    return {
        'key': key,
        'rise': {int(r): z for r, z in pairs(one('rise'))},
        'scallop': float(top[1]) if top else 1.0, 'tilt': float(top[2]) if top else 0.0,
        'girth': pairs(one('girth')),
        'band': [{'first': int(a), 'last': int(b), 'wide': float(w), 'raise': float(r), 'tilt': float(t), 'colour': c} for _, a, b, w, r, t, c in cells(rows, 'band', key)],
        'trim': (one('trim') or [None, None])[1],
        'extend': float(toe[1]) if toe else 0.0, 'narrow': float(toe[2]) if toe else 0.0,
        'cap': {'reach': float(cap[1]), 'colour': cap[2]} if cap else None,
        'heel': {'height': float(heel[1]), 'form': heel[2], 'wide': float(heel[3]), 'deep': float(heel[4]), 'back': float(heel[5]), 'colour': heel[6],
                 'stripe': None if heel[7] == '-' else heel[7], 'post': numbers(rows, 'post')[heel[2]][0]},
        'pitch': numbers(rows, 'pitch'), 'ring': ring, 'how': numbers(rows, 'shape'),
        'cut': int(one('cut')[1]) if one('cut') else None,
    }


def smooth(low, high, value):
    t = min(max((value - low) / (high - low), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def between(knots, value):
    """A piecewise straight line through (at, gives) knots, level past its ends."""
    if not knots:
        return 1.0
    if value <= knots[0][0]:
        return knots[0][1]
    for (a, fa), (b, fb) in zip(knots, knots[1:]):
        if value <= b:
            return fa + (fb - fa) * (value - a) / (b - a)
    return knots[-1][1]


def mean(values):
    values = list(values)
    return sum(values) / len(values)


def rim_of(edges, faces):
    """The points on a piece's open edges."""
    sides = {}
    for face in faces:
        for i in range(len(face)):
            edge = tuple(sorted((face[i], face[(i + 1) % len(face)])))
            sides[edge] = sides.get(edge, 0) + 1
    return {i for edge, count in sides.items() if count == 1 for i in edge}


def near_of(count, edges):
    near = {i: set() for i in range(count)}
    for a, b in edges:
        near[a].add(b)
        near[b].add(a)
    return near


def rings(points, edges, faces):
    """The upper's rings from its top down (lists of point indices) and each point's column."""
    near = near_of(len(points), edges)
    middle = mean(p[2] for p in points)
    ring = [i for i in rim_of(edges, faces) if points[i][2] > middle]
    column = {i: n for n, i in enumerate(ring)}
    out, seen = [], set(ring)
    while ring:
        out.append(ring)
        below = []
        for i in ring:
            for j in near[i] - seen:
                column[j] = column[i]
                below.append(j)
                seen.add(j)
        ring = below
    return out, column


def rings_from_rim(points, edges, faces):
    """The sole unit's rings from its rim down (it is a cup)."""
    near = near_of(len(points), edges)
    ring = sorted(rim_of(edges, faces))
    out, seen = [], set(ring)
    while ring:
        out.append(ring)
        ring = sorted({j for i in ring for j in near[i]} - seen)
        seen |= set(ring)
    return out


def spread(fixed, means, last):
    """Every shaft ring's height from the set ones: a ring between two set rings keeps its share
    of the way between them."""
    known = sorted(fixed)
    out = {}
    for r in range(last + 1):
        if r in fixed:
            out[r] = fixed[r]
            continue
        above = max(k for k in known if k < r)
        under = min(k for k in known if k > r)
        share = (means[r] - means[under]) / (means[above] - means[under])
        out[r] = fixed[under] + share * (fixed[above] - fixed[under])
    return out


def heights(rise, means, bands, last):
    """Each shaft ring's new middle height: set rings where the table sets them, the rest
    keeping their share between; a band grows its width up from where its lowest ring goes, so
    it never reaches down into the ring under it."""
    fixed = {last: means[last], 0: means[0]}
    fixed.update(rise)
    first_pass = spread(fixed, means, last)
    for band in bands:
        low, count = band['last'], band['last'] - band['first']
        for r in range(band['first'], band['last'] + 1):
            fixed[r] = first_pass[low] + band['wide'] * ((low - r) / count if count else 0)
    return spread(fixed, means, last)


def shaft(points, ring_list, column, shape):
    """The upper's rings moved to their new heights, its top line shaped, its bands tilted, its
    shaft widened by height and its bands raised off it; each column kept in order."""
    last, top_band, how = shape['ring']['shaft'], shape['ring']['top'], shape['how']
    p = [list(q) for q in points]
    means = [mean(points[i][2] for i in ring) for ring in ring_list]
    centre = [(mean(points[i][0] for i in ring), mean(points[i][1] for i in ring)) for ring in ring_list]
    new = heights(shape['rise'], means, shape['band'], last)
    band_of = {r: band for band in shape['band'] for r in range(band['first'], band['last'] + 1)}
    for r in range(last + 1):
        # a ring the designer laid on the one over it (a doubled rim) keeps its whole wave
        squeezed = r and means[r - 1] != means[r]
        slope = min(max((new[r - 1] - new[r]) / (means[r - 1] - means[r]), how['squeeze'][0]), 1.0) if squeezed else 1.0
        wave = shape['scallop'] if r <= top_band else (1.0 if r in band_of else slope)
        for i in ring_list[r]:
            p[i][2] = new[r] + (points[i][2] - means[r]) * wave
    lean = lambda degrees, i, r, share: math.tan(math.radians(degrees)) * (points[i][1] - centre[r][1]) * share
    for r, share in enumerate(how['tilt']):
        for i in ring_list[r]:
            p[i][2] += lean(shape['tilt'], i, r, share)
    for band in shape['band']:
        if band['tilt']:
            for r in range(max(band['first'] - 1, 0), min(band['last'] + 2, last + 1)):
                share = 1.0 if band['first'] <= r <= band['last'] else 0.5
                for i in ring_list[r]:
                    p[i][2] += lean(band['tilt'], i, r, share)
    ordered(p, points, ring_list, column, last, how['gap'][0])
    resampled(p, points, ring_list, column, means, new, last)
    for r in range(last + 1):
        cx, cy = centre[r]
        band = band_of.get(r)
        edge = band and band['last'] > band['first'] + 1 and r in (band['first'], band['last'])
        push = band['raise'] * (0.5 if edge else 1.0) if band else 0.0
        for i in ring_list[r]:
            wide = between(shape['girth'], p[i][2])
            dx, dy = p[i][0] - cx, p[i][1] - cy
            far = math.hypot(dx, dy) or 1.0
            p[i][0] = cx + dx * wide + dx / far * push
            p[i][1] = cy + dy * wide + dy / far * push
    return p


def resampled(p, points, ring_list, column, means, new, last):
    """Each ring takes the shaft's own cross-section at the height it moves to (column by
    column, between the designer's rings there), so a shortened shaft has the ankle's section
    and not the knee's; above the designer's top it keeps the top's."""
    by = [{column[i]: i for i in ring} for ring in ring_list[:last + 1]]
    for r in range(last + 1):
        h = min(max(new[r], means[last]), means[0])
        above = max((k for k in range(last + 1) if means[k] >= h), default=0)
        under = min(above + 1, last)
        share = 0.0 if under == above else (h - means[under]) / (means[above] - means[under])
        for c, i in by[r].items():
            a, b = points[by[above][c]], points[by[under][c]]
            p[i][0] = b[0] + share * (a[0] - b[0])
            p[i][1] = b[1] + share * (a[1] - b[1])


def ordered(p, points, ring_list, column, last, gap):
    """Every column rising ring over ring from the foot's top ring (which stays) up, never
    folding back: each point at least `gap` over the one under it, or as close as the designer
    had it where that was closer (a doubled rim, a tight seam)."""
    by_column = {column[i]: i for i in ring_list[last + 1]}
    for r in range(last, -1, -1):
        for i in ring_list[r]:
            under = by_column[column[i]]
            least = min(gap, max(points[i][2] - points[under][2], 0.0))
            if p[i][2] < p[under][2] + least:
                p[i][2] = p[under][2] + least
            by_column[column[i]] = i


def turned(point, ball, angle):
    """A point turned about the ball of the foot (an axis across the shoe on the ground)."""
    x, y, z = point
    dy, dz = y - ball, z
    c, s = math.cos(angle), math.sin(angle)
    return [x, ball + dy * c - dz * s, dy * s + dz * c]


def seat(sole, window):
    """The back of the heel's top: where heel meets upper, and how high (the highest sole point
    near the back)."""
    back = max(q[1] for q in sole)
    top = max((q for q in sole if q[1] > back - window), key=lambda q: q[2])
    return top[1], top[2]


def angle_for(ball, back, high, height):
    """The turn about the ball that sets the heel's top at a new height."""
    dy, dz = back - ball, high
    return math.asin(min(height / math.hypot(dy, dz), 1.0)) - math.atan2(dz, dy)


def toe(p, original, shape, start, tip, middle):
    """The toe drawn out and narrowed, more toward its tip."""
    if not shape['extend'] and not shape['narrow']:
        return
    narrow_curve, extend_curve = shape['how']['toe']
    for q, o in zip(p, original):
        u = min(max((start - o[1]) / (start - tip), 0.0), 1.0)
        if u:
            q[0] = middle + (q[0] - middle) * (1 - shape['narrow'] * u ** narrow_curve)
            q[1] -= shape['extend'] * u ** extend_curve


def heel(pieces_now, shape, ball, back, high, ankle, height):
    """The foot turned about the ball for the heel's height: behind the ball it turns, up the
    instep it gives way to the shaft, which stands straight, lifted and moved as the ankle is;
    the sole unit's heel block stays on the ground and stretches to the turned seat."""
    pt = shape['pitch']
    angle = angle_for(ball, back, high, height)
    lifted = turned([0.0, ankle[0], ankle[1]], ball, angle)
    move = (lifted[1] - ankle[0], lifted[2] - ankle[1])
    for name, (p, o) in pieces_now.items():
        for q, was in zip(p, o):
            turn = smooth(ball - pt['ease'][0], ball + pt['ease'][1], was[1])
            stand = smooth(pt['instep'][0], pt['instep'][1], was[2]) if name == UPPER else 0.0
            r = turned(q, ball, angle * turn)
            new_y = (1 - stand) * r[1] + stand * (q[1] + move[0])
            new_z = (1 - stand) * r[2] + stand * (q[2] + move[1])
            if name == SOLE:
                pin = smooth(pt['pin'][0], pt['pin'][1], was[1])
                ground = min(max(was[2] / high, 0.0), 1.0)
                new_z = (1 - pin) * new_z + pin * ground * new_z
            q[1], q[2] = new_y, new_z
    return angle


def heel_form(p, original, shape, high):
    """The heel block drawn in toward its foot: a block narrows a little, a slim heel keeps to a
    post until near its top (its `post` power)."""
    h = shape['heel']
    pin = shape['pitch']['pin']
    block_share, foot_share = shape['how']['block']
    block = [(q, o) for q, o in zip(p, original) if o[1] > pin[1] and o[2] < high * block_share]
    if not block or (h['wide'] >= 1 and h['deep'] >= 1 and not h['back']):
        return
    foot = [q for q, o in block if o[2] < high * foot_share]
    cx, cy = mean(q[0] for q in foot), mean(q[1] for q in foot) + h['back']
    for q, o in zip(p, original):
        weight = smooth(pin[0], pin[1], o[1])
        if not weight:
            continue
        g = min(max(o[2] / high, 0.0), 1.0)
        reach = g ** h['post']
        wide = 1 - weight * (1 - (h['wide'] + (1 - h['wide']) * reach))
        deep = 1 - weight * (1 - (h['deep'] + (1 - h['deep']) * reach))
        q[0] = cx + (q[0] - cx) * wide
        q[1] = cy + (q[1] - cy) * deep if g < 1 else q[1]


def capped(points, faces, ring_list, line, foot_ring):
    """The toe cap's faces and the upper's points with the foot cut by the cap's line, so the
    cap's edge is the line itself rather than a step from face to face.

    A foot face straddles the line when it has corners on both sides of it. Of two such corners
    (an edge's ends or a quad's diagonal), the one nearer the line slides along the pair onto
    it. It never passes the pair's middle, so it stays inside the face and no face closes up.
    A point on the open rim slides only along the rim, so it stays where the sole meets it.
    A point on the line stays there, so each pass leaves fewer points off it. The passes go on
    until no face straddles. The cap is then the foot's faces wholly ahead of the line."""
    foot = {i for ring in ring_list[foot_ring:] for i in ring}
    foot_faces = [face for face in faces if all(i in foot for i in face)]
    used = {}
    for face in faces:
        for a, b in zip(face, face[1:] + face[:1]):
            used[frozenset((a, b))] = used.get(frozenset((a, b)), 0) + 1
    rim = {}
    for edge, count in used.items():
        if count == 1:
            a, b = edge
            rim.setdefault(a, set()).add(b)
            rim.setdefault(b, set()).add(a)
    shared = {}
    for face in foot_faces:
        for i in face:
            shared.setdefault(i, set()).update(j for j in face if j != i)
    # a point on the open rim (where the upper meets the sole) slides only along the rim
    shared = {i: (js & rim[i] if i in rim else js) for i, js in shared.items()}
    moved = [tuple(q) for q in points]
    ahead = lambda i: moved[i][1] - line
    straddling = lambda: [face for face in foot_faces
                          if min(ahead(i) for i in face) < 0 < max(ahead(i) for i in face)]
    for _ in range(len(foot)):
        if not straddling():
            break
        was = list(moved)
        for i in shared:
            off = was[i][1] - line
            best = min(((off / (was[i][1] - was[j][1]), j) for j in shared[i]
                        if off * (was[j][1] - line) < 0), default=None)
            # a pair's two ends share it as t and 1 - t: the end under a half moves, and at
            # an exact half only the lower-numbered end does
            if best and (best[0] < 0.5 or (best[0] == 0.5 and i < best[1])):
                t, j = best
                x, _, z = (p + t * (q - p) for p, q in zip(was[i], was[j]))
                moved[i] = (x, line, z)
    if straddling():
        raise RuntimeError('the cap line still straddles the faces %s' % straddling()[:6])
    cap = [all(i in foot and ahead(i) <= 0 for i in face) for face in faces]
    return cap, moved


def parts(pieces, ring_list, shape, line, cap_faces):
    """Each face's part: the upper's body, band, trim and cap; the sole, heel and stripe; the
    detail (in the cap's colour where the toe is capped)."""
    ring_of = {i: r for r, ring in enumerate(ring_list) for i in ring}
    band_of = {r: n for n, band in enumerate(shape['band']) for r in range(band['first'], band['last'] + 1)}
    trimmed = set(range(shape['ring']['trim'] + 1))
    out = {}
    named = []
    for face, is_cap in zip(pieces[UPPER][2], cap_faces):
        rs = {ring_of[i] for i in face}
        if is_cap:
            named.append('cap')
        elif rs <= set(band_of) and len({band_of[r] for r in rs}) == 1:
            named.append('band:' + shape['band'][band_of[min(rs)]]['colour'])
        elif shape['trim'] and rs <= trimmed:
            named.append('trim')
        else:
            named.append('body')
    out[UPPER] = named
    points, edges, faces = pieces[SOLE]
    sole_ring = {i: r for r, ring in enumerate(rings_from_rim(points, edges, faces)) for i in ring}
    pin, tread = shape['pitch']['pin'], shape['ring']['tread']
    named = []
    for face in faces:
        low = max(sole_ring[i] for i in face)
        if mean(points[i][1] for i in face) > pin[1] and low >= tread:
            named.append('stripe' if shape['heel']['stripe'] and (low - tread) % 2 == 0 else 'heel')
        else:
            named.append('sole')
    out[SOLE] = named
    points, _, faces = pieces[DETAIL]
    whole = line is not None and mean(q[1] for q in points) < line
    out[DETAIL] = ['cap' if whole else 'detail' for _ in faces]
    return out


def shaped(pieces, shape, height=None):
    """A form of the line's boot: each piece's new points, each face's part, the foot's turn (degrees).
    `height`: the heel's height to turn for, where it is not the table's (ls_shoe.py sets it so
    the finished surface stands at the table's)."""
    upper, edges, faces = pieces[UPPER]
    ring_list, column = rings(upper, edges, faces)
    last, how, pt = shape['ring']['shaft'], shape['how'], shape['pitch']
    sole = pieces[SOLE][0]
    tip = min(q[1] for piece in pieces.values() for q in piece[0])
    length = max(q[1] for q in sole) - tip
    back, high = seat(sole, how['seat'][0])
    middle = mean(q[0] for q in upper if q[1] < tip + how['tip'][0])
    cap_faces, line = [False] * len(faces), None
    if shape['cap']:
        line = tip + shape['cap']['reach'] * length
        cap_faces, upper = capped(upper, faces, ring_list, line, last + 1)
        pieces = dict(pieces, **{UPPER: (upper, edges, faces)})
    ankle = (mean(upper[i][1] for i in ring_list[last]), mean(upper[i][2] for i in ring_list[last]))
    now = {UPPER: shaft(upper, ring_list, column, shape)}
    for name in (SOLE, DETAIL):
        now[name] = [list(q) for q in pieces[name][0]]
    for name, p in now.items():
        toe(p, pieces[name][0], shape, pt['toe'][0], tip, middle)
    angle = heel({name: (p, pieces[name][0]) for name, p in now.items()}, shape, pt['ball'][0], back, high, ankle,
                 shape['heel']['height'] if height is None else height)
    heel_form(now[SOLE], pieces[SOLE][0], shape, high)
    return {name: [tuple(q) for q in p] for name, p in now.items()}, parts(pieces, ring_list, shape, line, cap_faces), math.degrees(angle)


def reversals(points, ring_list, column, turn):
    """Where the upper doubles back on itself: (ring, column) where, going down a column ring by
    ring, the way turns back further than `turn` (a cosine), or two rings meet."""
    by = [{column[i]: i for i in ring} for ring in ring_list]
    out = set()
    for c in by[0]:
        line = [points[by[r][c]] for r in range(len(ring_list))]
        for r in range(1, len(line) - 1):
            a = [line[r][k] - line[r - 1][k] for k in range(3)]
            b = [line[r + 1][k] - line[r][k] for k in range(3)]
            la, lb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(x * x for x in b))
            if la * lb == 0 or sum(x * y for x, y in zip(a, b)) / (la * lb) < turn:
                out.add((r, c))
    return out


def folded(pieces, new, turn):
    """The places a form folds the upper back on itself on a ring the designer's boot does not
    fold (its seams and doubled rim are folded in by design, round the ring: a form may open
    them, or move them a hair column by column, never add one)."""
    points, edges, faces = pieces[UPPER]
    ring_list, column = rings(points, edges, faces)
    seams = {r for r, _ in reversals(points, ring_list, column, turn)}
    return sorted((r, c) for r, c in reversals(new[UPPER], ring_list, column, turn) if r not in seams)


def painted(rows, key):
    """Each part's colour for one boot."""
    f = form(rows, key)
    upper, sole = next(rest for k, *rest in table.of(rows, 'body') if k == key)
    h = f['heel']
    out = {'body': upper, 'detail': upper, 'sole': sole, 'heel': h['colour'], 'stripe': h['stripe'] or h['colour'],
           'trim': f['trim'] or upper, 'cap': f['cap']['colour'] if f['cap'] else upper}
    for band in f['band']:
        out['band:' + band['colour']] = band['colour']
    return out


def part_list(rows, key):
    """The boot's parts for its workbook: name, its piece, what it is made of (a make row's key),
    its colour."""
    f = form(rows, key)
    upper, sole = next(rest for k, *rest in table.of(rows, 'body') if k == key)
    metal = {name for name, hexa, g, m, c, what in table.of(rows, 'colour') if m == '1'}
    h = f['heel']
    out = [('upper', UPPER, 'clear' if upper == 'clear' else 'upper', upper),
           ('side detail', DETAIL, 'upper', f['cap']['colour'] if f['cap'] else upper),
           ('sole', SOLE, 'sole', sole),
           ('heel (%s)' % h['form'], SOLE, h['form'], h['colour'])]
    if h['stripe']:
        out.append(('heel stacking', SOLE, 'stacked', h['stripe']))
    if f['trim']:
        out.append(('top trim (scalloped)', UPPER, 'trim', f['trim']))
    for band in f['band']:
        out.append(('band, rings %d-%d' % (band['first'], band['last']), UPPER, 'metal' if band['colour'] in metal else 'band', band['colour']))
    if f['cap']:
        out.append(('toe cap', UPPER, 'cap', f['cap']['colour']))
    return out


def top_line(pieces):
    """The boot's top line: its upper's top ring."""
    return rings(*pieces[UPPER])[0][0]


def platforms(pieces, new, form):
    """A boot stands on no platform."""
    return None, None


def steps(form):
    """The recipe's 3D steps a boot has (the step rows' keys)."""
    return {'rise': bool(form['rise']), 'top': True, 'girth': bool(form['girth']), 'band': bool(form['band']),
            'trim': bool(form['trim']), 'toe': bool(form['extend']), 'cap': bool(form['cap']), 'heel': True, 'always': True}


def builder(rows):
    """The module that shapes this line's shoes: ls_shoe_shape (a boot) or ls_pump_shape (a pump),
    as the line's build row says."""
    import importlib
    kind = table.one(rows, 'build')[0]
    return importlib.import_module({'boot': 'ls_shoe_shape', 'pump': 'ls_pump_shape'}[kind])


def dropped(pieces, form):
    """The upper's points a cut form leaves off: every ring over the one it is cut at (the
    client, 8 December 2026: the low shoes and flats are cut from the house's boots)."""
    if form.get('cut') is None:
        return []
    ring_list, _ = rings(*pieces[UPPER])
    return sorted(i for ring in ring_list[:form['cut']] for i in ring)


def cut(pieces, form):
    """The pieces with a cut form's dropped points, and the edges and faces on them, left off;
    the points kept in their order (as Blender keeps them when it deletes)."""
    gone = set(dropped(pieces, form))
    if not gone:
        return pieces
    points, edges, faces = pieces[UPPER]
    keep = [i for i in range(len(points)) if i not in gone]
    index = {old: new for new, old in enumerate(keep)}
    upper = ([points[i] for i in keep], [tuple(index[i] for i in e) for e in edges if not gone & set(e)],
             [tuple(index[i] for i in f) for f in faces if not gone & set(f)])
    return dict(pieces, **{UPPER: upper})
