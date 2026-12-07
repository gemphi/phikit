"""One form of an LS fashion house line's pump (a line whose `build` row is `pump`): the
designer's own pump, its pieces' points moved, nothing cut off and nothing added. Pure
arithmetic, like ls_shoe_shape.py (the boot's), and offering the same calls to ls_shoe.py and
ls_shoe_book.py: form, shaped, folded, painted, part_list, top_line, steps.

A pump stands on a forefoot platform and a heel block, with the foot bed rising between them:
    the front (to the ball) - what is under the platform's top is drawn to the form's platform,
      what is over it moves with it;
    the back (from where the heel stack starts) - what is under the seat is drawn to the form's
      heel, what is over it moves with it, and the back moves along the last so the foot bed,
      ball to seat, keeps its length (a lower heel lays the foot out longer);
    the arch between - the two given way into each other.
Then a slim heel's block is drawn in to a post, and the toe drawn out. Every number is a row
of the tables: the line's `pump` rows say where the zones are."""
import math

import ls_shoe_shape as shape
import table

UPPER, SOLE, DETAIL = shape.UPPER, shape.SOLE, shape.DETAIL
COUNTER, PLATFORM, BLOCK, STRAP = 'counter', 'platform', 'block', 'strap'
PART = {UPPER: 'body', COUNTER: 'counter', SOLE: 'sole', PLATFORM: 'platform', BLOCK: 'heel', DETAIL: 'detail', STRAP: 'strap'}
FORMS = ('block', 'slim')  # a pump's heel is its own block: it has no rows of faces to stack


def form(rows, key):
    """Everything the tables say of one pump's form, in the keys the boot's form has (those a
    pump has not are empty), and its platform."""
    one = lambda word: (shape.cells(rows, word, key) or [None])[0]
    toe, heel = one('toe'), one('heel')
    if heel[2] not in FORMS:
        raise SystemExit('%s: a pump\'s heel is %s, not %s' % (key, ' or '.join(FORMS), heel[2]))
    return {
        'key': key, 'rise': {}, 'scallop': 1.0, 'tilt': 0.0, 'girth': [], 'band': [], 'trim': None, 'cap': None,
        'extend': float(toe[1]) if toe else 0.0, 'narrow': float(toe[2]) if toe else 0.0,
        'platform': float(one('platform')[1]),
        'heel': {'height': float(heel[1]), 'form': heel[2], 'wide': float(heel[3]), 'deep': float(heel[4]), 'back': float(heel[5]),
                 'colour': heel[6], 'stripe': None, 'post': shape.numbers(rows, 'post')[heel[2]][0]},
        'paint': {part: colour for _, part, colour in shape.cells(rows, 'paint', key)},
        'pitch': shape.numbers(rows, 'pitch'), 'how': shape.numbers(rows, 'shape'), 'pump': shape.numbers(rows, 'pump'),
    }


def designed(pieces, pump, ball):
    """The designer's platform at the ball (its top) and seat (where, how high)."""
    window = pump['window'][0]
    platform = max(q[2] for q in pieces[PLATFORM][0] if abs(q[1] - ball) < window)
    back, high = shape.seat(pieces[SOLE][0], window * 3)
    return platform, back, high


def drawn(z, under, to):
    """A height drawn so `under` goes to `to`: what is under it scales, what is over it moves."""
    return z * to / under if z <= under else z + (to - under)


def bed_at(y, ball, platform, back, high):
    """The designer's foot bed's height along the last: rising straight from the platform's top
    at the ball to the seat, level behind the seat."""
    share = min(max((y - ball) / (back - ball), 0.0), 1.0)
    return platform + share * (high - platform)


def shaped(pieces, form, height=None):
    """A form of the line's pump: each piece's new points, each face's part, the foot bed's turn
    from the designer's (degrees). `height`: the heel's height to set, where it is not the
    table's (ls_shoe.py sets it so the finished surface stands at the table's).

    The forefoot platform is drawn to the form's top (what is under it scales, what is over it
    moves with it). Behind the ball the shoe turns about the ball on the platform's top, so the
    seat comes to the heel's height and the upper, its counter and strap keep their shape. The
    heel stack - the block, and the sole from the arch back - is laid between the ground and the
    turned bed, each point keeping its share of the way up, so the heel's foot stays on the
    ground however far the bed comes down."""
    pt, pump = form['pitch'], form['pump']
    ball = pt['ball'][0]
    platform, back, high = designed(pieces, pump, ball)
    heel = form['heel']['height'] if height is None else height
    top = form['platform']
    angle = shape.angle_for(ball, back, high - platform, heel - top)
    ease = pt['ease']

    def turning(y, z):
        """A point (over the platform's new top) turned about the ball, eased in across it."""
        a = angle * shape.smooth(ball - ease[0], ball + ease[1], y)
        dy, dz = y - ball, z - top
        return ball + dy * math.cos(a) - dz * math.sin(a), top + dy * math.sin(a) + dz * math.cos(a)

    now = {}
    for name, (points, _, _) in pieces.items():
        p = []
        for x, y, z in points:
            stack = name == BLOCK or (name == SOLE and y > pump['arch'][0])
            if not stack:
                p.append([x, *turning(y, drawn(z, platform, top))])
                continue
            bed = bed_at(y, ball, platform, back, high)
            share = min(z / bed, 1.0) if bed > 0 else 1.0
            by, bz = turning(y, bed - platform + top)
            over = turning(y, bed - platform + top + max(z - bed, 0.0))
            p.append([x, y + (by - y) * share + (over[0] - by), bz * share + (over[1] - bz)])
        now[name] = p
    tip = min(q[1] for piece in pieces.values() for q in piece[0])
    middle = shape.mean(q[0] for q in pieces[UPPER][0] if q[1] < tip + form['how']['tip'][0])
    for name, p in now.items():
        shape.toe(p, pieces[name][0], form, pt['toe'][0], tip, middle)
    posted(now[BLOCK], pieces[BLOCK][0], form)
    return ({name: [tuple(q) for q in p] for name, p in now.items()},
            {name: [PART[name]] * len(pieces[name][2]) for name in pieces}, math.degrees(angle))


def posted(p, original, form):
    """The heel block drawn in toward its foot: a slim heel keeps to a post until near its top
    (its `post` power); its top, where it meets the sole, stays whole."""
    h = form['heel']
    if h['wide'] >= 1 and h['deep'] >= 1 and not h['back']:
        return
    top = max(o[2] for o in original)
    foot = [q for q, o in zip(p, original) if o[2] < top * form['how']['block'][1]]
    cx, cy = shape.mean(q[0] for q in foot), shape.mean(q[1] for q in foot) + h['back']
    for q, o in zip(p, original):
        reach = min(max(o[2] / top, 0.0), 1.0) ** h['post']
        q[0] = cx + (q[0] - cx) * (h['wide'] + (1 - h['wide']) * reach)
        q[1] = cy + (q[1] - cy) * (h['deep'] + (1 - h['deep']) * reach)


def normal(points, face):
    n = [0.0, 0.0, 0.0]
    for a, b in zip(face, face[1:] + face[:1]):
        (ax, ay, az), (bx, by, bz) = points[a], points[b]
        n[0] += (ay - by) * (az + bz)
        n[1] += (az - bz) * (ax + bx)
        n[2] += (ax - bx) * (ay + by)
    return n


def folded(pieces, new, turn):
    """The faces a form turns over (its way round against the designer's): a pump has no rings
    to read a column down, so a fold is a face facing back. `turn` (a cosine) as the boot's."""
    out = []
    for name, (points, _, faces) in pieces.items():
        for n, face in enumerate(faces):
            a, b = normal(points, face), normal(new[name], face)
            la, lb = math.sqrt(sum(c * c for c in a)), math.sqrt(sum(c * c for c in b))
            if la and lb and sum(x * y for x, y in zip(a, b)) / (la * lb) < turn:
                out.append((name, n))
    return out


def painted(rows, key):
    """Each part's colour for one pump: the body row's upper and sole, the heel row's heel, and
    a paint row for any other part (else the upper's, or the sole's under the foot)."""
    f = form(rows, key)
    upper, sole = next(rest for k, *rest in table.of(rows, 'body') if k == key)
    paint = f['paint']
    return {'body': upper, 'sole': sole, 'heel': f['heel']['colour'], 'counter': paint.get('counter', upper),
            'strap': paint.get('strap', upper), 'detail': paint.get('detail', paint.get('counter', upper)),
            'platform': paint.get('platform', sole)}


def part_list(rows, key):
    """The pump's parts for its workbook: name, its piece, what it is made of (a make row's key),
    its colour."""
    colour = painted(rows, key)
    h = form(rows, key)['heel']
    return [('upper (vamp)', UPPER, 'upper', colour['body']), ('heel counter', COUNTER, 'upper', colour['counter']),
            ('instep strap', STRAP, 'upper', colour['strap']), ('side detail', DETAIL, 'upper', colour['detail']),
            ('sole', SOLE, 'sole', colour['sole']), ('platform', PLATFORM, 'platform', colour['platform']),
            ('heel (%s)' % h['form'], BLOCK, h['form'], colour['heel'])]


def top_line(pieces):
    """The pump's top line, its upper's open edge over the foot: the upper's rim points higher
    than the middle of its rim."""
    points, edges, faces = pieces[UPPER]
    rim = shape.rim_of(edges, faces)
    low, high = min(points[i][2] for i in rim), max(points[i][2] for i in rim)
    return [i for i in rim if points[i][2] > (low + high) / 2]


def platforms(pieces, new, form):
    """The platform's top at the ball, the designer's and the made pump's."""
    window, ball = form['pump']['window'][0], form['pitch']['ball'][0]
    top = lambda points: max(q[2] for q in points if abs(q[1] - ball) < window)
    return top(pieces[PLATFORM][0]), top(new[PLATFORM])


def steps(form):
    """The recipe's 3D steps a pump has (the step rows' keys)."""
    return {'always': True, 'platform': True, 'toe': bool(form['extend'])}


def dropped(pieces, form):
    """A pump is not cut."""
    return []


def cut(pieces, form):
    return pieces
