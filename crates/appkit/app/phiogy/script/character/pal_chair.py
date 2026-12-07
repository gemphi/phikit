"""The chairs of the Acro Show (data/character/pal-chair.tsv): sixteen shapes - eight quilted,
eight folded as paper is and cut to a Phi letter - and sixteen options, a look of the wardrobe
on its own shape, its cloth in its world's colours. Each made to her measure
as she sits (pal_throne.measured), or to the table's stand-in measure for its own picture: a
back cut to its shape's outline, its counters open (a Phi O's back has its window), its face
quilted (tufted between buttons, scrolled with cord as the mattress cover is) or folded (pleats,
the Miura zigzag, a crane's kite facets, a fan's radial pleats), piped round; a seat the same, rolled arms under her forearms on turned posts, cut
stones on its crest and its arms, and a base - turned legs, a block, or a gallery's plinth.

    python -I pal_chair.py [look ...]   each option's chair alone in its world, into the work
                                        folder's pal/chair, and a sheet of them

The designer's and the other sessions' files are only read."""
import math
import sys
from pathlib import Path

import bpy
import bmesh
import numpy
from mathutils import Matrix, Vector, geometry

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pal
import pal_strap
import pal_wear
import table


def told():
    rows = table.rows('pal-chair')

    def number(kind):
        return [float(cell) for cell in table.one(rows, kind)]
    shape = {}
    for name, outline, a, b, c, face, base, tall, thick, crest, crest_size, arm, arm_size in table.of(rows, 'shape'):
        shape[name] = {'outline': outline, 'measure': (a, b, c), 'face': face, 'base': base, 'tall': float(tall), 'thick': float(thick),
                       'crest': (crest, float(crest_size)), 'arm': (arm, float(arm_size)), 'scroll': []}
    for name, *cells in table.of(rows, 'scroll'):
        shape[name]['scroll'].append(tuple(float(cell) for cell in cells))
    option = {look: dict(zip(('shape', 'cord', 'button', 'frame', 'metal', 'stone'), cells)) for look, *cells in table.of(rows, 'option')}
    stand = number('stand')
    elbow, wrist = Vector(stand[3:6]), Vector(stand[6:9])
    mirror = Vector((-1.0, 1.0, 1.0))
    cloth = table.one(rows, 'cloth')
    return {'shape': shape, 'option': option, 'cut': {name: [float(cell) for cell in cells] for name, *cells in table.of(rows, 'cut')},
            'fold': {name: [float(cell) for cell in cells] for name, *cells in table.of(rows, 'fold')}, 'pleat': number('pleat'),
            'quilt': number('quilt'), 'cloth': (float(cloth[0]), float(cloth[1]), int(cloth[2])), 'pale': (float(table.one(rows, 'cloth')[3]), table.one(rows, 'cloth')[4]),
            'strata': [float(cell) for cell in table.one(rows, 'cloth')[5:7]], 'cord': number('cord'), 'arm': number('arm'),
            'seat': number('seat'), 'plinth': number('plinth'), 'leg': number('leg'),
            'stand': (stand[0], stand[1], stand[2], {'L': (elbow, wrist), 'R': (elbow * mirror, wrist * mirror)})}


# ---- outlines: closed, anticlockwise, u across -1..1, v up 0..1

def oval(n, cu=0.0, cv=0.5, ru=1.0, rv=0.5, many=96):
    """A superellipse: 2 an ellipse, higher squarer."""
    def power(x):
        return math.copysign(abs(x) ** (2.0 / n), x)
    return [(cu + ru * power(math.cos(math.tau * k / many)), cv + rv * power(math.sin(math.tau * k / many))) for k in range(many)]


def drop(full, sharp, many=96):
    """A pear's outline, its point up."""
    raw = [(math.sin(t) * math.sin(t / 2) ** sharp * full, (math.cos(t) + 1) / 2) for t in (math.tau * k / many for k in range(many))]
    wide = max(abs(u) for u, _ in raw)
    return [(u / wide, v) for u, v in raw]


def topped(top, many=64):
    """A flat foot, straight sides, and a top line along `top(u)`."""
    run = [(-1.0, 0.0), (1.0, 0.0)]
    run += [(1 - 2 * k / many, top(1 - 2 * k / many)) for k in range(many + 1)]
    return run


def outline(kind, a, b, c):
    """A back's runs (its outline, and its counters where a letter has them)."""
    if kind == 'letter':
        import pal_world
        runs = pal_world.runs(a)
        every = [q for run in runs for q in run]
        mx = (min(q[0] for q in every) + max(q[0] for q in every)) / 2
        wide = (max(q[0] for q in every) - min(q[0] for q in every)) / 2
        low, tall = min(q[1] for q in every), max(q[1] for q in every) - min(q[1] for q in every)
        return [[((x - mx) / wide, (z - low) / tall) for x, z in run] for run in runs]
    return [shaped(kind, float(a), float(b), float(c))]


def shaped(kind, a, b, c):
    match kind:
        case 'hill':
            peaks = [(-1 + (2 * k + 1) / a, 1.0 if k == int(a) // 2 else 0.8) for k in range(int(a))]
            return topped(lambda u: c + (1 - c) * (b + (1 - b) * max(h * math.exp(-((u - at) * a * 0.55) ** 2) for at, h in peaks)))
        case 'wing':
            return [(u * (1 + b * math.exp(-((v - c) / 0.16) ** 2)) / (1 + b * 0.25), v) for u, v in oval(a)]  # the wings reach out past the seat
        case 'cushion' | 'halo':
            return oval(a)
        case 'pear':
            return drop(a, b)
        case 'fan':
            arc = [(math.cos(f) * r, c + (1 - c) * math.sin(f) * r) for f in (math.pi * k / 96 for k in range(97))
                   for r in [1 - b * (1 - abs(math.sin(a * f)))]]
            return [(-1.0, 0.0), (1.0, 0.0)] + arc
        case 'scroll':
            return topped(lambda u: 1 - b * (1 - u * u) - a * (1 - math.exp(-((abs(u) - 0.75) / (c * 0.5)) ** 2)))
        case 'mesa':
            levels = [c + (1 - c) * k / (a - 1) for k in range(int(a))]
            right = [(1.0, 0.0)]
            for k, v in enumerate(levels):
                right += [(1 - b * k, v), (1 - b * (k + 1), v)] if k < len(levels) - 1 else [(1 - b * k, v)]
            return [(-1.0, 0.0)] + right + [(-u, v) for u, v in reversed(right[1:])]
    raise SystemExit('pal_chair: no outline %s' % kind)


def softened(points, times=2):
    """Its corners rounded (no sudden edges): cut each corner a quarter of the way in, twice."""
    for _ in range(times):
        points = [p for a, b in zip(points, points[1:] + points[:1]) for p in (a.lerp(b, 0.25), a.lerp(b, 0.75))]
    return points


def spaced(points, many):
    """The outline drawn through `many` points evenly along it, anticlockwise."""
    area = sum(a.x * b.y - b.x * a.y for a, b in zip(points, points[1:] + points[:1]))
    if area < 0:
        points = points[::-1]
    run = [0.0]
    for a, b in zip(points, points[1:] + points[:1]):
        run.append(run[-1] + (b - a).length)
    out, k = [], 0
    for j in range(many):
        at = run[-1] * j / many
        while run[k + 1] < at:
            k += 1
        a, b = points[k], points[(k + 1) % len(points)]
        out.append(a.lerp(b, (at - run[k]) / max(run[k + 1] - run[k], 1e-9)))
    return out


# ---- the face

def tri(x):
    """A fold's rise: 0 at each crease, 1 midway between."""
    return 1 - abs(2 * (x - math.floor(x)) - 1)


def risen(plan, face, swell, tall):
    """How far a face stands out at a point of its plane, before it settles at its outline:
    quilted - pressed in at each button of a diamond lattice, swelling `swell` between them;
    folded - as its fold's pattern."""
    if face == 'quilt':
        step, ratio = plan['quilt'][0], plan['quilt'][1]
        rise = step * ratio

        def quilted(p):
            j = round(p.y / rise)
            near = min((Vector(((round(p.x / step - (k % 2) / 2) + (k % 2) / 2) * step, k * rise)) - p).length for k in (j - 1, j, j + 1))
            x = min(1.0, near / (0.5 * step))
            return swell * x * x * (3 - 2 * x)
        return quilted
    across, up, depth, last = plan['fold'][face]
    match face:
        case 'pleat':
            return lambda p: depth * tri(p.x / across + 0.5)
        case 'miura':
            return lambda p: depth * tri(p.x / across + last * tri(p.y / up) + 0.5)
        case 'kite':
            return lambda p: depth * min(tri(p.x / across + 0.5), tri(p.y / up))
        case 'radial':
            middle = Vector((0.0, last * tall))
            return lambda p: depth * tri(math.atan2(p.y - middle.y, p.x) * across / math.tau) * min(1.0, (p - middle).length / 0.08)
    raise SystemExit('pal_chair: no face %s' % face)


def measuring(runs):
    """Two measures of an outline's runs: how far a point lies from them, whether it is inside."""
    segment = [(a, b) for run in runs for a, b in zip(run, run[1:] + run[:1])]
    start = numpy.array([[a.x, a.y] for a, _ in segment])
    along = numpy.array([[b.x - a.x, b.y - a.y] for a, b in segment])
    length = (along ** 2).sum(1).clip(1e-12)

    def apart(points):
        points = numpy.asarray(points, float).reshape(-1, 2)
        off = points[:, None, :] - start[None]
        t = ((off * along[None]).sum(2) / length).clip(0, 1)
        return numpy.sqrt(((off - t[..., None] * along[None]) ** 2).sum(2)).min(1)

    def inside(p):
        crossed = False
        for a, b in segment:
            if (a.y > p.y) != (b.y > p.y) and p.x < a.x + (p.y - a.y) * (b.x - a.x) / (b.y - a.y):
                crossed = not crossed
        return crossed
    return apart, inside


def panel(held, plan, runs, place, rise, thick, band, buttoned):
    """A face cut to an outline (its runs, metres, in its own plane; a counter is left open):
    drawn through points evenly spread inside it, standing out as `rise` says, settling flat at
    its outline; its back `thick` behind, its edge walled and piped; buttoned where quilted.
    `place(p, off)` is where a point of the plane stands, `off` out from it; `band(p)` the
    cloth's colour step there. Returns where a point stands on the face, and whether a point is
    inside it."""
    spacing, margin = plan['cloth'][0], plan['cloth'][1]
    apart, inside = measuring(runs)
    edge = [q for run in runs for q in run]
    low = Vector((min(q.x for q in edge), min(q.y for q in edge)))
    high = Vector((max(q.x for q in edge), max(q.y for q in edge)))
    grid = [Vector((low.x + (i + (j % 2) / 2) * spacing, low.y + j * spacing * 0.866)) for j in range(int((high.y - low.y) / (spacing * 0.866)) + 1)
            for i in range(int((high.x - low.x) / spacing) + 1)]
    grid = [q for q in grid if inside(q)]
    grid = [q for q, d in zip(grid, apart([(q.x, q.y) for q in grid])) if d > spacing * 0.5]
    starts, at = [], 0
    for run in runs:
        starts.append(at)
        at += len(run)
    points, _, triangles, origin, _, _ = geometry.delaunay_2d_cdt(edge + grid, [], [list(range(s, s + len(run))) for s, run in zip(starts, runs)], 3, 1e-7)
    where = {one: k for k, ones in enumerate(origin) for one in ones}
    settle = numpy.clip(apart([(q.x, q.y) for q in points]) / margin, 0, 1)
    settle = settle * settle * (3 - 2 * settle)
    front = [held.verts.new(place(q, rise(q) * s)) for q, s in zip(points, settle)]
    rear = [held.verts.new(place(q, -thick)) for q in points]
    for corner in triangles:
        if len(set(corner)) < 3:
            continue
        index = band(sum((points[k] for k in corner), Vector((0.0, 0.0))) / len(corner))
        held.faces.new([front[k] for k in corner]).material_index = index
        held.faces.new([rear[k] for k in reversed(corner)]).material_index = index
    cord, _ = plan['cord']
    for s, run in zip(starts, runs):
        for i in range(len(run)):
            a, b = where.get(s + i), where.get(s + (i + 1) % len(run))
            if a is not None and b is not None and a != b:
                held.faces.new((front[a], rear[a], rear[b], front[b])).material_index = band(run[i])
        pal_strap.tube(held, [place(q, 0.0) for q in run], cord, plan['index']['cord'], True)
    if buttoned:
        step, ratio, _, radius, keep = plan['quilt']
        for j in range(math.floor(low.y / (step * ratio)), math.ceil(high.y / (step * ratio)) + 1):
            for i in range(math.floor(low.x / step) - 1, math.ceil(high.x / step) + 2):
                q = Vector(((i + (j % 2) / 2) * step, j * step * ratio))
                if inside(q) and apart([(q.x, q.y)])[0] > keep:
                    held_at = place(q, rise(q) + radius * 0.3)
                    pal_wear.ball(held, held_at, (radius,) * 3, plan['index']['button'], 10, 6)

    def on(q):
        s = min(1.0, apart([(q.x, q.y)])[0] / margin)
        return place(q, rise(q) * s * s * (3 - 2 * s))
    return on, lambda q: inside(q) and apart([(q.x, q.y)])[0] > margin * 0.4


def traced(points, spacing):
    """An outline's corners rounded and its points spread evenly, `spacing` apart."""
    soft = softened([Vector(q) for q in points])
    length = sum((b - a).length for a, b in zip(soft, soft[1:] + soft[:1]))
    return spaced(soft, max(48, int(length / spacing)))


def scrolled(held, plan, rows, on, inside, half, tall):
    """The cord scrolls on a back: each a coil springing from a stem, mirrored where off the middle."""
    _, radius = plan['cord']
    for u, v, size, turns, wind, stem, way in rows:
        for mirror in ((1, -1) if abs(u) > 1e-6 else (1,)):
            middle = Vector((u * half * mirror, v * tall))
            spin = wind * mirror
            end = math.tau * turns
            coil = [middle + Vector((math.cos(spin * t), math.sin(spin * t))) * size * (1 - 0.8 * t / end) for t in (end * k / 48 for k in range(49))]
            heading = math.radians(way if mirror > 0 else 180 - way)
            bend = spin * 0.8
            path = [coil[0] + sum((Vector((math.cos(heading + bend * j / 20), math.sin(heading + bend * j / 20))) * stem / 20 for j in range(k)), Vector((0.0, 0.0))) for k in range(21)]
            line = [q for q in path[::-1] + coil[1:] if inside(q)]
            if len(line) > 2:
                pal_strap.tube(held, [on(q) for q in line], radius, plan['index']['cord'], False)


# ---- the stones, the turned parts

def stone(held, plan, cut, size, origin, across, up, out):
    """A cut stone, its table facing `out`: a cushion or a pear, crown and pavilion faceted, held
    in prongs."""
    shape, table_, crown, deep, prongs = plan['cut'][cut]
    girdle = oval(shape, 0, 0, 0.5, 0.5, 16) if cut == 'cushion' else [(u * 0.5, (v - 0.5) * 1.3) for u, v in drop(1.0, shape, 16)]

    def at(a, b, c):
        return origin + (across * a + up * b + out * c) * size
    mid = [((a + c) / 2, (b + d) / 2) for (a, b), (c, d) in zip(girdle, girdle[1:] + girdle[:1])]
    g = [held.verts.new(at(a, b, 0)) for a, b in girdle]
    k = [held.verts.new(at(a * 0.82, b * 0.82, crown * 0.55)) for a, b in mid]
    t = [held.verts.new(at(a * table_, b * table_, crown)) for a, b in girdle]
    p = [held.verts.new(at(a * 0.55, b * 0.55, -deep * 0.55)) for a, b in mid]
    culet = held.verts.new(at(0, 0, -deep))
    n = len(g)
    for i in range(n):
        j = (i + 1) % n
        for face in ((g[i], g[j], k[i]), (g[j], k[j], k[i]), (t[i], k[i], t[j]), (k[i], k[j], t[j]), (g[i], p[i], g[j]), (g[j], p[i], p[j]), (p[i], culet, p[j])):
            held.faces.new(face).material_index = plan['index']['stone']
    held.faces.new(t).material_index = plan['index']['stone']
    for i in range(0, n, max(1, n // int(prongs))):
        a, b = girdle[i]
        pal_wear.ball(held, at(a * 1.04, b * 1.04, crown * 0.25), (size * 0.05,) * 3, plan['index']['metal'], 8, 5)


def wall(held, edge, levels):
    """A wall round an outline: `levels` (place of a point at a level, material) one over another,
    capped at its foot and top."""
    rings = [[held.verts.new(place(p)) for p in edge] for place, _ in levels]
    n = len(edge)
    for (ring, (_, index)), upper in zip(zip(rings, levels), rings[1:]):
        for i in range(n):
            held.faces.new((ring[i], ring[(i + 1) % n], upper[(i + 1) % n], upper[i])).material_index = index
    held.faces.new(rings[0][::-1]).material_index = levels[0][1]
    held.faces.new(rings[-1]).material_index = levels[-1][1]


def turned(held, frame, foot, profile, index):
    """A turned post: round, its radius along its height (z, r) from a point on the floor."""
    edge = [Vector((math.cos(math.tau * k / 16), math.sin(math.tau * k / 16))) for k in range(16)]
    wall(held, edge, [((lambda p, z=z, r=r: frame @ Vector((foot.x + p.x * r, foot.y + p.y * r, z))), index) for z, r in profile])


# ---- the chair

def coloured(look, plan, world):
    """The chair's looks: its cloth's steps through its world's layers - the ground in shade at
    its foot, in the sun, the sky's foot at its top - each paled towards the cream; then cord,
    buttons, stones, metal, frame."""
    import pal_world
    option = plan['option'][look]
    near = pal_world.told()['world'][world]
    pale, cream = plan['pale']

    def rgb(hexed):
        return Vector(tuple(int(hexed[k:k + 2], 16) for k in (1, 3, 5)))
    stops = [rgb(near['ground'][0]), rgb(near['ground'][1]), rgb(near['sky'][1])]
    steps = plan['cloth'][2]

    def step(k):
        at = k / (steps - 1) * (len(stops) - 1)
        low = min(int(at), len(stops) - 2)
        return stops[low].lerp(stops[low + 1], at - low).lerp(rgb(cream), pale)
    looks = [pal_wear.toned('chair-%s-%02d' % (look, k), '#%02x%02x%02x' % tuple(round(c) for c in step(k)), 0.75) for k in range(steps)]
    looks += [pal_wear.toned('chair-%s-cord' % look, option['cord'], 0.4), pal_wear.toned('chair-%s-button' % look, option['button'], 0.5),
              pal_wear.toned('chair-%s-stone' % look, option['stone'], 0.05), pal_wear.toned('chair-%s-metal' % look, option['metal'], 0.25),
              pal_wear.toned('chair-%s-frame' % look, option['frame'], 0.35)]
    looks[-2].metallic = 0.9
    plan['index'] = {name: steps + k for k, name in enumerate(('cord', 'button', 'stone', 'metal', 'frame'))}
    return looks


def chair(scene, look, world, measure, plan=None, shape=None):
    """A look's chair made to a measure: (frame at the floor under her hips - x across her, y
    behind her, z up -, seat height, how far behind her hips her back is, her hips' half width,
    each forearm's elbow and wrist in that frame). `shape`: another of the shapes than the
    option's own (a scene of the competition, pal_round.py)."""
    plan = plan or told()
    frame, high, back, wide, arms = measure
    shape = plan['shape'][shape or plan['option'][look]['shape']]
    looks = coloured(look, plan, world)
    steps = plan['cloth'][2]
    held = bmesh.new()
    before, behind, cushion, swell, square = plan['seat']
    roll, post = plan['arm'][0] / 2, plan['arm'][1]
    outs = {side: max((abs(e.x) + abs(w.x)) / 2, wide + roll + 0.01) for side, (e, w) in arms.items()}
    half = max(outs.values()) + roll
    rear = back + 0.02
    tall, thick = shape['tall'], shape['thick']
    base = high - cushion
    # the seat: round on a plinth, else as square as the table says
    depth = (rear + thick + behind + before) / 2
    middle_y = (rear + thick + behind - before) / 2
    round_ = shape['base'] in ('plinth', 'fold')
    quilted = shape['face'] == 'quilt'
    spacing = plan['cloth'][0]
    seat_edge = traced(oval(2 if round_ else square, 0, 0, max(half, depth) if round_ else half, max(half, depth) if round_ else depth, 64), spacing)
    seat_place = lambda p, off: frame @ Vector((p.x, middle_y + p.y, high + off))
    panel(held, plan, [seat_edge], seat_place, risen(plan, shape['face'], swell, depth), cushion,
          lambda p: min(steps - 1, int((0.5 - p.y / (2 * depth)) * steps * 0.6 + steps * 0.4)), quilted)
    # the back: its runs in metres, tilted back a little, its foot sunk in the seat
    runs = [traced([(u * half, v * tall) for u, v in run], spacing) for run in outline(shape['outline'], *shape['measure'])]
    lean = math.tan(math.radians(8))
    back_place = lambda p, off: frame @ Vector((p.x, rear + thick / 2 + p.y * lean - off, base + p.y))
    high_, across_ = plan['strata']
    strata = lambda p: min(steps - 1, max(0, int((p.y / tall + high_ * math.sin(math.pi * across_ * p.x / half + 0.7)) * steps)))  # the steps roll as hills' strata
    on, inside = panel(held, plan, runs, back_place, risen(plan, shape['face'], plan['quilt'][2], tall), thick, strata, quilted)
    if shape['outline'] == 'halo':  # its metal ring, standing proud round the back
        ring = float(shape['measure'][1])
        middle = sum(runs[0], Vector((0.0, 0.0))) / len(runs[0])
        pal_strap.tube(held, [back_place(p + (p - middle).normalized() * ring * 0.4, ring * 0.3) for p in runs[0]], ring, plan['index']['metal'], True)
    scrolled(held, plan, shape['scroll'], on, inside, half, tall)
    across, up, out = (frame.to_3x3() @ Vector(v) for v in ((1, 0, 0), (0, lean, 1), (0, -1, 0)))
    up.normalize()
    cut, size = shape['crest']
    if cut != '-':
        top = max((p.y for p in runs[0] if abs(p.x) < half * 0.1), default=None)
        if top is not None:
            stone(held, plan, cut, size, back_place(Vector((0.0, top + size * 0.55)), 0.0), across, up, out)
    # the arms: a roll under each forearm, on a turned post at its front
    for side, (elbow, wrist) in arms.items():
        sx = 1 if side == 'L' else -1
        x = sx * outs[side]
        z = min(elbow.z, wrist.z) - 0.035 - roll
        front = min(wrist.y, -before) - 0.04
        pal_strap.tube(held, [frame @ Vector((x, rear + (front - rear) * k / 12, z)) for k in range(13)], roll, steps - 2, False)
        for y in (rear, front):
            pal_wear.ball(held, frame @ Vector((x, y, z)), (roll,) * 3, steps - 2)
        turned(held, frame, Vector((x, front + roll * 1.5)), [(base, post * 1.2), (base + 0.03, post), ((base + z) / 2, post * 0.8), (z - roll, post * 1.1)], plan['index']['frame'])
        arm_cut, arm_size = shape['arm']
        if arm_cut != '-':
            stone(held, plan, arm_cut, arm_size, frame @ Vector((x, front - roll * 1.02, z)), across, Vector(frame.to_3x3() @ Vector((0, 0, 1))), out)
    # the base
    foot, waist, ball, top = plan['leg']
    if shape['base'] == 'legs':
        for sx in (-1, 1):
            for y in (middle_y - depth + 0.05, middle_y + depth - 0.05):
                turned(held, frame, Vector((sx * (half - 0.05), y)), [(0, foot), (base * 0.3, waist), (base * 0.55, ball), (base * 0.75, waist), (base, top)], plan['index']['frame'])
    else:
        lift, wider, band, drum = plan['plinth']
        pleats, deep = plan['pleat']
        ring = seat_edge if not round_ else [p * drum for p in seat_edge]
        if shape['base'] == 'fold':  # its drum pleated as paper is
            ring = [p * (1 - deep * tri(math.atan2(p.y, p.x) * pleats / math.tau)) for p in ring]
        levels = [((lambda p, z=0.0: frame @ Vector((p.x * wider, middle_y + p.y * wider, z))), plan['index']['frame']),
                  ((lambda p, z=lift: frame @ Vector((p.x * wider, middle_y + p.y * wider, z))), plan['index']['metal'] if round_ else plan['index']['frame']),
                  ((lambda p, z=lift: frame @ Vector((p.x, middle_y + p.y, z))), plan['index']['metal'] if round_ else 0),
                  ((lambda p, z=lift + band: frame @ Vector((p.x, middle_y + p.y, z))), 0)]
        levels += [((lambda p, z=lift + band + (base - lift - band) * k / steps: frame @ Vector((p.x, middle_y + p.y, z))), min(k, steps - 1)) for k in range(1, steps + 1)]
        wall(held, ring, levels)
    made = pal_wear.placed(scene, 'chair', held, looks)
    for polygon in made.data.polygons:
        polygon.use_smooth = polygon.material_index != plan['index']['stone']
    return made


def standing(plan):
    """The table's stand-in measure, at the world's middle."""
    high, back, wide, arms = plan['stand']
    return Matrix.Identity(4), high, back, wide, arms


def run(*looks):
    """Each option's chair alone in its world, and a sheet of them."""
    import pal_show
    import pal_throne
    plan = told()
    throne_plan = pal_throne.told()
    out = pal.folder() / 'chair'
    out.mkdir(parents=True, exist_ok=True)
    done = []
    for look in looks or list(plan['option']):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        pal_show.seen(scene)
        world = throne_plan['world'][look]
        chair(scene, look, world, standing(plan), plan)
        pal_throne.pictured(scene, world, throne_plan, out / ('%s.png' % look), lambda: bpy.ops.render.render(write_still=True))
        done.append(look)
        print('chair: %s - %s in %s' % (look, plan['option'][look]['shape'], world), flush=True)
    sheet(out, plan, [look for look in plan['option'] if (out / ('%s.png' % look)).exists()])


def sheet(out, plan, looks):
    from PIL import Image, ImageDraw
    if not looks:
        return
    w, h = (size // 2 for size in Image.open(out / ('%s.png' % looks[0])).size)
    page = Image.new('RGB', (w * 4, (h + 30) * ((len(looks) + 3) // 4)), (236, 232, 226))
    pen = ImageDraw.Draw(page)
    for k, look in enumerate(looks):
        x, y = (k % 4) * w, (k // 4) * (h + 30)
        page.paste(Image.open(out / ('%s.png' % look)).convert('RGB').resize((w, h)), (x, y))
        pen.text((x + 10, y + h + 8), '%s - %s' % (look, plan['option'][look]['shape']), fill=(60, 60, 66))
    page.save(out / 'chairs.jpg', quality=90)
    print('chair: sheet %s' % (out / 'chairs.jpg'), flush=True)


if __name__ == '__main__':
    run(*sys.argv[1:])
