"""The hair styles built in code (`data/character/hairdo.tsv`), beside the file's own `strand`
and `tail`. Each stands on a copy of the file's scalp cap (`tail_base`, the hair pulled back),
which keeps the cap's weights, so it follows a character's brows and forehead as the file's
hair does. What is built over the cap is placed by rays cast onto it, and kept clear of the
skin, the body and the clothes as it falls. A braid is three strands plaited over and under
(each strand a tube on a figure-eight, a third of a turn apart), as the braided bands the user
sent on 30 November 2026 are, so its relief is real, not painted. A braid's three strands wear
`braid1`..`braid6`, a third of a turn of the palette apart, so six colours run through a head
of braids as they run through the rainbow band; a character with no `braid` colours wears its
hair colour on all six (make.py). Everything here is in Blender's world (z up, the front -y)."""
import math

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import table

CENTRE = Vector((0.0, -0.03, 1.635))
CAP = 'tail_base'
CLEAR = ('skin', 'body', 'jacket', 'dress_top')
HAIR = 'Hair-Pony-tail.900'
BRAIDS = 6
STEP = 0.003
# A plait, in shares of its radius: how far a strand swings side to side, how far it rides
# over and under, the strand's own radius, how long one plait is, and how finely it is made.
SPAN, DEPTH, THREAD, PERIOD, ALONG, AROUND = 0.62, 0.36, 0.28, 3.6, 10, 5


# The hair's generations: the first table, and the second (the sixteen woven styles). A
# generation is added, never replaced, so the old styles stand beside the new ones and can be
# compared with them. The second's names take a `v2-` prefix.
GENERATIONS = (('hairdo', ''), ('hairdo-v2', 'v2-'), ('hairdo-v3', 'v3-'))


def styles():
    """Every generation's styles: name, kind and measures. A measure is a number where it can
    be (the first generation's are all numbers) and a word where it cannot (`pattern`, `style`)."""
    out = []
    for which, prefix in GENERATIONS:
        if not (table.DATA / ('%s.tsv' % which)).exists():
            continue
        for name, kind, made in table.of(table.rows(which), 'hairdo'):
            values = {}
            if made.strip() != '-':
                for one in made.split():
                    k, v = one.split('=')
                    try:
                        values[k] = float(v)
                    except ValueError:
                        values[k] = v
            out.append((prefix + name, kind, values))
    return out


def trees(names):
    """Each object's surface as it is shown now, in the world, to cast rays on and keep clear of."""
    graph = bpy.context.evaluated_depsgraph_get()
    out = []
    for name in names:
        found = bpy.data.objects.get(name)
        if found is None:
            continue
        shown = found.evaluated_get(graph)
        mesh = shown.to_mesh()
        out.append(BVHTree.FromPolygons([shown.matrix_world @ v.co for v in mesh.vertices], [tuple(p.vertices) for p in mesh.polygons]))
        shown.to_mesh_clear()
    return out


def scalp(cap, d, lift=0.0):
    """Where a line in from outside, along -d to the head's centre, first meets the cap, lifted
    off it by `lift`, and the way the cap faces there; None off the hair."""
    d = d.normalized()
    hit, normal, _, _ = cap.ray_cast(CENTRE + d * 0.4, -d, 0.4)
    if hit is None:
        return None
    normal = normal if normal.dot(d) > 0 else -normal
    return hit + normal * lift, normal


def outward(p):
    """Away from the body's middle at that height (the head's centre above it)."""
    return p - Vector((0.0, -0.03, min(p.z, CENTRE.z)))


def clear(surfaces, p, gap):
    """A point moved out to `gap` from each surface it is inside of, or nearer than that."""
    for surface in surfaces:
        at, normal, _, _ = surface.find_nearest(p, 0.05)
        if at is None:
            continue
        normal = normal if normal.dot(outward(at)) > 0 else -normal
        if (p - at).dot(normal) < gap:
            p = at + normal * gap
    return p


def hang(start, heading, surfaces, gap, floor, length):
    """A braid let fall from `start`: along `heading` first, back past the face, then down, kept
    `gap` off every surface; it ends at `floor(point)`, its length, or where it comes to rest."""
    path, p, d, went = [start.copy()], start.copy(), heading.normalized(), 0.0
    for _ in range(int(length / STEP) * 3):
        if went >= length or p.z <= floor(p):
            break
        past = p.y > -0.02 or abs(p.x) > 0.1
        pull = Vector((0.0, 0.0, -1.0)) if past else Vector((0.0, 1.0, -0.25)).normalized()
        d = (d + pull * 0.16).normalized()
        q = clear(surfaces, p + d * STEP, gap)
        if (q - p).length < STEP * 0.25:
            break
        d, went, p = (q - p).normalized(), went + (q - p).length, q
        path.append(p.copy())
    return path


def even(path, spacing):
    """A path at even steps along it."""
    out, carry = [path[0].copy()], 0.0
    for a, b in zip(path, path[1:]):
        length, at = (b - a).length, spacing - carry
        while at <= length:
            out.append(a.lerp(b, at / length))
            at += spacing
        carry = length - (at - spacing)
    if (path[-1] - out[-1]).length > spacing * 0.3:
        out.append(path[-1].copy())
    return out


def smooth(path, times=3):
    """A path with its kinks eased, its ends kept."""
    for _ in range(times):
        if len(path) < 3:
            break
        path = [path[0]] + [(path[i - 1] + path[i] * 2 + path[i + 1]) / 4 for i in range(1, len(path) - 1)] + [path[-1]]
    return path


def thin(s, taper):
    """How full a braid is a share `s` along it: thinner at its start and end, by `taper`."""
    start, end = taper
    if start and s < start:
        return 0.55 + 0.45 * s / start
    if end and s > 1 - end:
        return 0.55 + 0.45 * (1 - s) / end
    return 1.0


def tube(centre, radius, around=AROUND):
    """A tube round a line of points, each its own radius, closed at both ends, `around` sides
    round it (the first generation's five unless a cleaner weave asks for more)."""
    n, verts, faces, last = len(centre), [], [], None
    for i in range(n):
        t = (centre[min(i + 1, n - 1)] - centre[max(i - 1, 0)]).normalized()
        u = t.orthogonal() if last is None else last - t * last.dot(t)
        u = (u if u.length > 1e-9 else t.orthogonal()).normalized()
        v, last = t.cross(u), u
        verts.extend(centre[i] + (u * math.cos(a) + v * math.sin(a)) * radius[i] for a in (2 * math.pi * j / around for j in range(around)))
    for i in range(n - 1):
        for j in range(around):
            a, b = i * around + j, i * around + (j + 1) % around
            faces.append((a, b, b + around, a + around))
    verts.extend([centre[0], centre[-1]])
    first, end = len(verts) - 2, len(verts) - 1
    faces.extend((first, (j + 1) % around, j) for j in range(around))
    faces.extend((end, (n - 1) * around + j, (n - 1) * around + (j + 1) % around) for j in range(around))
    return verts, faces


def plait(path, radius, face, start=0, taper=(0.0, 0.1)):
    """Three strands plaited along a path, the plait's face turned to `face(point)`: the tubes,
    each with the braid colour it wears."""
    path = even(smooth(path), radius * PERIOD / ALONG)
    n = len(path)
    if n < 4:
        return []
    tangent = [(path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized() for i in range(n)]
    depth, last = [], None
    for p, t in zip(path, tangent):
        b = face(p)
        b = b - t * b.dot(t)
        b = b if b.length > 1e-9 else (last if last is not None else t.orthogonal())
        b = b.normalized() if last is None else (b.normalized() + last * 2.0)
        b = (b - t * b.dot(t)).normalized()
        depth.append(b)
        last = b
    side = [t.cross(b) for t, b in zip(tangent, depth)]
    full = [thin(i / (n - 1), taper) for i in range(n)]
    out = []
    for k in range(3):
        phase = 2 * math.pi * k / 3
        turn = [2 * math.pi * i / ALONG + phase for i in range(n)]
        centre = [path[i] + side[i] * (SPAN * radius * full[i] * math.sin(turn[i])) + depth[i] * (DEPTH * radius * full[i] * math.sin(2 * turn[i])) for i in range(n)]
        out.append((tube(centre, [THREAD * radius * f for f in full]), 1 + (start + 2 * k) % BRAIDS))
    return out


# Seven ways through space, none along an axis, and where each wave starts: waves along them
# cross into round curls packed every which way, as hair grows, not in rows.
WAYS = [Vector(w).normalized() for w in ((0.91, 0.32, 0.27), (-0.18, 0.88, 0.44), (0.35, -0.41, 0.84), (-0.77, -0.25, 0.59),
                                         (0.12, 0.69, -0.71), (0.58, -0.79, -0.19), (-0.48, 0.11, -0.87))]
PHASE = (0.3, 1.9, 4.1, 2.6, 5.2, 0.9, 3.7)


def lump(p, freq):
    """A curl's rise at a point, about 0 to 1, the same every time: round curls, smooth all
    over (no crease or plateau for the light to catch), finer ones on them."""
    def curls(f, turn):
        return sum(math.sin(f * p.dot(w) + a + turn) for w, a in zip(WAYS, PHASE)) / len(WAYS)
    return 0.5 + 0.9 * curls(freq, 0.0) + 0.35 * curls(freq * 2.1, 1.7)


def reach(grid):
    """How many steps each cell of a grid round the head is from the nearest cell off the hair
    (the first row's neighbour above is the crown, never off it)."""
    from collections import deque
    rows, cols = len(grid), len(grid[0])
    far = [[None if hit is not None else 0 for hit in row] for row in grid]
    queue = deque((i, j) for i in range(rows) for j in range(cols) if far[i][j] == 0)
    queue.extend((rows, j) for j in range(cols) if far[rows - 1][j] is None)
    while queue:
        i, j = queue.popleft()
        step = 0 if i == rows else far[i][j]
        for a, b in ((i - 1, j), (i + 1, j), (i, (j - 1) % cols), (i, (j + 1) % cols)):
            if 0 <= a < rows and far[a][b] is None:
                far[a][b] = step + 1
                queue.append((a, b))
    return [[rows if f is None else f for f in row] for row in far]


def shell(cap, thick, curl, freq, rows=150, cols=360, top=128.0):
    """Curls grown out of the cap: a shell over the hair, `thick` at its fullest (fuller on top
    and behind, so it rounds out), easing to nothing over 4 cm to the hairline, its coils
    `curl` high."""
    grid = [[scalp(cap, Vector((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th))))
             for ph in (2 * math.pi * j / cols for j in range(cols))] for th in (math.radians(top) * i / rows for i in range(1, rows + 1))]
    far = reach(grid)
    cell = 0.1 * math.radians(top) / rows
    def grown(hit, steps):
        p, n = hit
        w = min(1.0, steps * cell / 0.04)
        w = w * w * (3 - 2 * w)
        return p + n * w * (thick * (0.6 + 0.55 * max(n.z, 0.0) + 0.25 * max(n.y, 0.0)) + curl * lump(p, freq))
    pole = scalp(cap, Vector((0.0, 0.0, 1.0)))
    verts, faces, at = [grown(pole, rows)], [], {}
    for i, row in enumerate(grid):
        for j, hit in enumerate(row):
            if hit is not None:
                at[i, j] = len(verts)
                verts.append(grown(hit, far[i][j]))
    for j in range(cols):
        if (0, j) in at and (0, (j + 1) % cols) in at:
            faces.append((0, at[0, j], at[0, (j + 1) % cols]))
    for i in range(rows - 1):
        for j in range(cols):
            corner = [(i, j), (i + 1, j), (i + 1, (j + 1) % cols), (i, (j + 1) % cols)]
            if all(c in at for c in corner):
                faces.append(tuple(at[c] for c in corner))
    return verts, faces


def ball(centre, radius, curl, freq, rows=36, cols=72):
    """A round puff of curls."""
    verts, faces = [centre + Vector((0.0, 0.0, radius))], []
    for i in range(1, rows):
        th = math.pi * i / rows
        for j in range(cols):
            d = Vector((math.sin(th) * math.cos(2 * math.pi * j / cols), math.sin(th) * math.sin(2 * math.pi * j / cols), math.cos(th)))
            verts.append(centre + d * (radius + curl * lump(centre + d * radius, freq)))
    verts.append(centre - Vector((0.0, 0.0, radius)))
    ring = lambda i, j: 1 + (i - 1) * cols + j % cols
    faces.extend((0, ring(1, j), ring(1, j + 1)) for j in range(cols))
    for i in range(1, rows - 1):
        faces.extend((ring(i, j), ring(i + 1, j), ring(i + 1, j + 1), ring(i, j + 1)) for j in range(cols))
    faces.extend((len(verts) - 1, ring(rows - 1, j + 1), ring(rows - 1, j)) for j in range(cols))
    return verts, faces


def head_out(p):
    """Away from the head's centre: the way a braid lying on the head shows its face."""
    return p - CENTRE


def braids(cap, surfaces, m):
    """Box braids: one from each of many roots spread evenly over the cap, swept back and let
    fall, the higher ones lying over the lower."""
    plait_r, spacing, length = m['plait'], m['spacing'], m['length']
    count = int(4 * math.pi * 0.105 ** 2 / spacing ** 2)
    golden, root = math.pi * (3 - math.sqrt(5)), []
    for i in range(count):
        z = 1 - 2 * (i + 0.5) / count
        r = math.sqrt(1 - z * z)
        hit = scalp(cap, Vector((r * math.cos(i * golden), r * math.sin(i * golden), z)), plait_r)
        if hit is not None:
            root.append(hit)
    low, high = min(p.z for p, _ in root), max(p.z for p, _ in root)
    floor = lambda p: m['back'] if p.y > 0.035 else m['side']
    out = []
    for i, (p, n) in enumerate(root):
        sweep = Vector((0.0, 1.0, -0.5))
        along = sweep - n * sweep.dot(n)
        heading = along.normalized() if along.length > 1e-6 else Vector((0.0, 0.0, -1.0))
        gap = plait_r * (1.0 + 0.9 * (p.z - low) / max(high - low, 1e-6))
        out.extend(plait(hang(p, heading, [cap] + surfaces, gap, floor, length), plait_r, head_out, start=i))
    return out


def rows(cap, surfaces, m):
    """Cornrows: braids lying on the head from the hairline to the nape, side by side, each
    let fall a little past the nape."""
    plait_r, count, out = m['plait'], int(m['count']), []
    for i in range(count):
        x = math.tan(math.radians(-58 + 116 * i / (count - 1)))
        hits = [scalp(cap, Vector((x, math.sin(b), math.cos(b))), plait_r * 0.92) for b in (math.radians(-85 + 245 * s / 260) for s in range(261))]
        runs, run = [], []
        for hit in hits + [None]:
            if hit is None:
                runs, run = (runs + [run]) if run else runs, []
            else:
                run.append(hit[0])
        path = max(runs, key=len) if runs else []
        if len(path) < 6:
            continue
        fall = hang(path[-1], path[-1] - path[-2], [cap] + surfaces, plait_r, lambda p: m['tail'], 0.2)
        out.extend(plait(path + fall[1:], plait_r, head_out, start=i, taper=(0.12, 0.06)))
    return out


def crown(cap, m):
    """A crown braid: one thick plait laid round the head behind the hairline, higher at the
    front than at the back, its ends meeting behind."""
    plait_r, path = m['plait'], []
    for j in range(241):
        a = math.pi + 2 * math.pi * j / 240
        e = math.radians(m['front'] - (m['front'] - m['back']) * (1 - math.cos(a)) / 2)
        hit = scalp(cap, Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))), plait_r * 0.9)
        if hit is not None:
            path.append(hit[0])
    return plait(path, plait_r, head_out, taper=(0.04, 0.04))


def coil(cap, m):
    """A braid wound round and round where it is gathered: a knot standing up off the crown
    (`rise` large) or a bun lying flat against the head (`rise` small, wound inward)."""
    plait_r = m['plait']
    p, n = scalp(cap, Vector((0.0, m['back'], m['up'])), plait_r)
    u = n.orthogonal().normalized()
    v = n.cross(u)
    turns, outer, inner, rise = m['turns'], m['radius'], m['inner'], m['rise']
    path = []
    for i in range(int(turns * 90) + 1):
        s = i / (turns * 90)
        a, r = 2 * math.pi * turns * s, outer + (inner - outer) * s
        flat = p + (u * math.cos(a) + v * math.sin(a)) * r
        # The first turn rests on the head where it curves away under it; the rest climb on it.
        floor, _, _, _ = cap.ray_cast(flat + n * 0.1, -n, 0.2)
        base = floor if floor is not None else p - n * plait_r
        path.append(base + n * (plait_r * 0.85 + rise * s))
    stand = rise > 2 * plait_r
    face = (lambda q: (q - p) - n * (q - p).dot(n)) if stand else (lambda q: n)
    return plait(path, plait_r, face, taper=(0.08, 0.12))


def puffs(cap, m):
    """Two puffs of curls, high on either side."""
    out = []
    for side in (-1.0, 1.0):
        p, n = scalp(cap, Vector((side * m['spread'], 0.15, 1.0)))
        out.append((ball(p + n * m['radius'] * 0.45, m['radius'], m['curl'], m['freq']), 0))
    return out


# --- The second generation: sixteen woven styles, flat and long (hairdo-v2.tsv) ---
# The first generation's plaits are coarse: five sides round a strand, ten steps to a turn of
# it, and paths left as the rays found them. At the size a head is seen that reads as dirty -
# faceted wire and wandering parts. These are made the other way: eight sides round a flat
# braid, six round a long one, a tighter turn, paths smoothed and parts laid evenly, ends
# tapered, and no stray hairs. The old styles keep their own `plait` untouched.
CSPAN, CDEPTH, CTHREAD, CPERIOD, CALONG, CAROUND = 0.55, 0.30, 0.32, 3.4, 8, 6
FLAT_AROUND = 8


def cthin(s, taper, feed=0.0):
    """How full a woven strand is a share `s` along it: `feed` grows it in from the root, as a
    knotless braid is made, and `taper` thins its start and end."""
    start, end = taper
    full = 1.0
    if feed and s < feed:
        full *= 0.55 + 0.45 * s / feed
    if start and s < start:
        full *= 0.55 + 0.45 * s / start
    if end and s > 1 - end:
        full *= 0.55 + 0.45 * (1 - s) / end
    return full


def clean_plait(path, radius, face, start=0, taper=(0.0, 0.1), strands=3, twist=False,
                feed=0.0, wave=0.0, around=CAROUND):
    """A woven strand along `path`, made cleanly: a tight, round plait of `strands` (three
    over and under, or two twisted), its face turned to `face(point)`, `feed` growing it in
    from the root and `taper` thinning its ends. `wave` lays a loose ripple along it, for the
    softer twists. Every strand wears the hair's own look: the six braid looks are the first
    generation's palette, and a natural weave has no rainbow running through it."""
    path = even(smooth(path, 3), radius * CPERIOD / CALONG)
    n = len(path)
    if n < 4:
        return []
    tangent = [(path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized() for i in range(n)]
    depth, last = [], None
    for p, t in zip(path, tangent):
        b = face(p)
        b = b - t * b.dot(t)
        b = b if b.length > 1e-9 else (last if last is not None else t.orthogonal())
        b = b.normalized() if last is None else (b.normalized() + last * 2.0)
        b = (b - t * b.dot(t)).normalized()
        depth.append(b)
        last = b
    side = [t.cross(b) for t, b in zip(tangent, depth)]
    full = [cthin(i / (n - 1), taper, feed) for i in range(n)]
    out = []
    for k in range(strands):
        if twist:
            phase = math.pi * k
            centre = [path[i] + (side[i] * math.cos(2 * math.pi * i / CALONG + phase)
                                 + depth[i] * math.sin(2 * math.pi * i / CALONG + phase))
                      * 0.55 * radius * full[i] for i in range(n)]
        else:
            phase = 2 * math.pi * k / strands
            turn = [2 * math.pi * i / CALONG + phase for i in range(n)]
            centre = [path[i] + side[i] * (CSPAN * radius * full[i] * math.sin(turn[i]))
                      + depth[i] * (CDEPTH * radius * full[i] * math.sin(2 * turn[i]))
                      for i in range(n)]
        if wave:
            centre = [centre[i] + side[i] * (wave * radius * math.sin(2 * math.pi * i / (CALONG * 1.5)))
                      for i in range(n)]
        out.append((tube(centre, [CTHREAD * radius * f for f in full], around), 0))
    return out


def loc(path, radius, look=0, ripple=0.05, wrap=False):
    """A loc along `path`: one round strand with a little life in its surface (`ripple`), a
    tapered tip, and - for a faux loc - a fine strand wound round the outside of it."""
    path = even(smooth(path, 3), radius * 0.9)
    n = len(path)
    if n < 4:
        return []
    full = [cthin(i / (n - 1), (0.04, 0.28)) for i in range(n)]
    core = [radius * (1 + ripple * math.sin(i * 1.7)) * full[i] for i in range(n)]
    out = [(tube(path, core, CAROUND), look)]
    out.append((ball(path[-1], max(core[-1] * 0.9, radius * 0.15), 0.0, 1.0, rows=10, cols=16), look))
    if wrap:
        tangent = [(path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized() for i in range(n)]
        last = None
        side, depth = [], []
        for t in tangent:
            b = t.orthogonal() if last is None else last - t * last.dot(t)
            b = (b if b.length > 1e-9 else t.orthogonal()).normalized()
            depth.append(b)
            side.append(t.cross(b))
            last = b
        helix = [path[i] + (side[i] * math.cos(2 * math.pi * i / 3.0)
                            + depth[i] * math.sin(2 * math.pi * i / 3.0)) * radius * 0.82 * full[i]
                 for i in range(n)]
        out.append((tube(helix, [radius * 0.16 * f for f in full], CAROUND), look))
    return out


def cap_line(cap, side, bend, pattern, lift, steps=100):
    """A line over the cap from the front hairline to the nape, `side` across it, bent by
    `pattern`: straight, curved, zigzag, diagonal or herringbone. The longest run of it that
    lies on the hair."""
    hits = []
    for i in range(steps + 1):
        s = i / steps
        b = math.radians(-85 + 245 * s)
        if pattern == 'curved':
            off = bend * math.sin(math.pi * s)
        elif pattern == 'zigzag':
            off = bend * (2 * abs(2 * ((s * 4) % 1) - 1) - 1)
        elif pattern == 'diagonal':
            off = bend * (s - 0.5)
        elif pattern == 'herringbone':
            off = -side * 0.75 * s
        else:
            off = 0.0
        hit = scalp(cap, Vector((side + off, math.sin(b), math.cos(b))), lift)
        hits.append(hit[0] if hit is not None else None)
    runs, run = [], []
    for hit in hits + [None]:
        if hit is None:
            if run:
                runs.append(run)
            run = []
        else:
            run.append(hit)
    return max(runs, key=len) if runs else []


def ring_path(cap, polar, lift, steps=240):
    """A circle round the head at one height, the longest run of it that lies on the hair."""
    hits = []
    for j in range(steps + 1):
        a = 2 * math.pi * j / steps
        hit = scalp(cap, Vector((math.sin(polar) * math.cos(a), math.sin(polar) * math.sin(a),
                                 math.cos(polar))), lift)
        hits.append(hit[0] if hit is not None else None)
    runs, run = [], []
    for hit in hits + [None]:
        if hit is None:
            if run:
                runs.append(run)
            run = []
        else:
            run.append(hit)
    return max(runs, key=len) if runs else []


def flat_rows(cap, surfaces, m, pattern='straight'):
    """Flat cornrows from the hairline to the nape, side by side, each with a short tail or
    none. The parts are laid evenly, so the rows read as rows and not as a tangle."""
    plait_r, count = m['plait'], int(m.get('count', 8))
    out = []
    for i in range(count):
        side = math.tan(math.radians(-58 + 116 * i / max(1, count - 1)))
        path = cap_line(cap, side, m.get('bend', 0.10), pattern, plait_r * 0.9)
        if len(path) < 6:
            continue
        fall = hang(path[-1], path[-1] - path[-2], [cap] + surfaces, plait_r,
                    lambda p: m.get('tail', 1.45), m.get('fall', 0.05))
        out.extend(clean_plait(path + fall[1:], plait_r, head_out,
                               taper=(0.12, 0.08), around=FLAT_AROUND))
    return out


def clean_crown(cap, m):
    """One flat braid round the head behind the hairline, its ends meeting behind."""
    plait_r, path = m['plait'], []
    for j in range(241):
        a = math.pi + 2 * math.pi * j / 240
        e = math.radians(m.get('front', 48) - (m.get('front', 48) - m.get('back', 0)) * (1 - math.cos(a)) / 2)
        hit = scalp(cap, Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))), plait_r * 0.9)
        if hit is not None:
            path.append(hit[0])
    return clean_plait(path, plait_r, head_out, taper=(0.04, 0.04), around=FLAT_AROUND)


def flat_fulani(cap, surfaces, m):
    """Fulani rows: a strong middle braid from the forehead to the nape, side rows sweeping
    in to it, and a fine braid round the hairline."""
    out = flat_rows(cap, surfaces, dict(m, count=3, plait=m['plait'] * 1.15), 'straight')
    out += flat_rows(cap, surfaces, dict(m, count=int(m.get('count', 7)) - 3,
                                         bend=m.get('bend', 0.16)), 'curved')
    out += clean_crown(cap, dict(m, plait=m['plait'] * 0.72, front=m.get('front', 40),
                                 back=m.get('back', 6)))
    return out


def flat_basket(cap, surfaces, m):
    """A basket weave: flat braids laid both ways over the head, the crosswise ones riding
    over the lengthwise ones, so the weave is real and not drawn on the cap."""
    plait_r = m['plait']
    out = flat_rows(cap, surfaces, m, 'straight')
    for band in range(int(m.get('bands', 3))):
        polar = math.radians(m.get('first', 46) + band * m.get('step', 24))
        path = ring_path(cap, polar, plait_r * 1.5)
        if len(path) > 6:
            out.extend(clean_plait(path, plait_r, head_out, taper=(0.06, 0.06),
                                   around=FLAT_AROUND))
    return out


def flat_spiral(cap, surfaces, m):
    """A spiral: braids starting at the crown and winding down and out, evenly spaced, the
    part between them a spiral too."""
    plait_r, arms = m['plait'], int(m.get('count', 10))
    out = []
    for k in range(arms):
        path = []
        for i in range(101):
            s = i / 100
            a = 2 * math.pi * k / arms + m.get('twist', 1.1) * s
            polar = math.radians(12 + 158 * s)
            hit = scalp(cap, Vector((math.sin(polar) * math.cos(a), math.sin(polar) * math.sin(a),
                                     math.cos(polar))), plait_r * 0.9)
            if hit is not None:
                path.append(hit[0])
        if len(path) > 6:
            out.extend(clean_plait(path, plait_r, head_out, taper=(0.10, 0.10),
                                   around=FLAT_AROUND))
    return out


def coil_at(cap, p, n, plait_r, outer, inner, turns, rise):
    """A small braid coiled where it is gathered: a Bantu knot, standing `rise` off the head."""
    u = n.orthogonal().normalized()
    v = n.cross(u)
    path = []
    for i in range(int(turns * 60) + 1):
        s = i / (turns * 60)
        a, r = 2 * math.pi * turns * s, outer + (inner - outer) * s
        flat = p + (u * math.cos(a) + v * math.sin(a)) * r
        floor, _, _, _ = cap.ray_cast(flat + n * 0.1, -n, 0.2)
        base = floor if floor is not None else p - n * plait_r
        path.append(base + n * (plait_r * 0.85 + rise * s))
    return clean_plait(path, plait_r, lambda q: n, taper=(0.08, 0.12), around=FLAT_AROUND)


def bantu(cap, surfaces, m):
    """Bantu knots: rows of small coiled knots over the head, each on its own part."""
    plait_r, out = m['plait'], []
    rings = int(m.get('rings', 2))
    for ring in range(rings):
        count = int(m.get('count', 6)) + ring * 4
        for k in range(count):
            a = 2 * math.pi * k / count + ring * 0.3
            polar = math.radians(32 + ring * 28)
            hit = scalp(cap, Vector((math.sin(polar) * math.cos(a), math.sin(polar) * math.sin(a),
                                     math.cos(polar))), plait_r)
            if hit is not None:
                out.extend(coil_at(cap, hit[0], hit[1], plait_r, m.get('outer', 0.018),
                                   m.get('inner', 0.004), m.get('turns', 2.5),
                                   m.get('rise', 0.020)))
    return out


def roots_for(cap, spacing, region, lift):
    """Even roots over the cap, as many as `spacing` allows, in the region a style asks for."""
    count = int(4 * math.pi * 0.105 ** 2 / spacing ** 2)
    golden, root = math.pi * (3 - math.sqrt(5)), []
    for i in range(count):
        z = 1 - 2 * (i + 0.5) / count
        r = math.sqrt(1 - z * z)
        d = Vector((r * math.cos(i * golden), r * math.sin(i * golden), z))
        if region == 'crown' and z < 0.25:
            continue
        if region == 'back' and d.y < 0.10:
            continue
        if region == 'edges' and z > 0.5:
            continue
        hit = scalp(cap, d, lift)
        if hit is not None:
            root.append(hit)
    return root


def long_style(cap, surfaces, m):
    """Long woven hair: box braids, knotless braids, Senegalese and passion twists, locs,
    faux locs, Fulani braids and goddess braids. Each root is placed evenly, swept back and
    let fall, and every length is finished rather than cut off."""
    style = m.get('style', 'box')
    plait_r, spacing, length = m['plait'], m.get('spacing', 0.034), m['length']
    if style == 'fulani':
        out = flat_fulani(cap, surfaces, m)
        out += long_style(cap, surfaces, dict(m, style='box', region='back',
                                              spacing=m.get('back_spacing', 0.034),
                                              length=m.get('back_length', length),
                                              side=m.get('side', 1.46), back=1.28))
        return out
    root = roots_for(cap, spacing, m.get('region', 'all'), plait_r)
    if not root:
        return []
    low, high = min(p.z for p, _ in root), max(p.z for p, _ in root)
    floor = lambda p: m.get('back', 1.30) if p.y > 0.035 else m.get('side', 1.47)
    out = []
    for i, (p, n) in enumerate(root):
        sweep = Vector((0.0, 1.0, -0.5))
        along = sweep - n * sweep.dot(n)
        heading = along.normalized() if along.length > 1e-6 else Vector((0.0, 0.0, -1.0))
        gap = plait_r * (1.0 + 0.9 * (p.z - low) / max(high - low, 1e-6))
        path = hang(p, heading, [cap] + surfaces, gap, floor, length)
        if style == 'knotless':
            out.extend(clean_plait(path, plait_r, head_out, feed=m.get('feed', 0.20),
                                   taper=(0.0, 0.18)))
        elif style == 'senegalese':
            out.extend(clean_plait(path, plait_r, head_out, strands=2, twist=True,
                                   taper=(0.10, 0.16)))
        elif style == 'passion':
            out.extend(clean_plait(path, plait_r, head_out, strands=2, twist=True,
                                   wave=0.5, taper=(0.08, 0.20)))
            out.append((ball(path[-1], plait_r * 1.15, plait_r * 0.25, 240, rows=12, cols=20), 0))
        elif style == 'locs':
            out.extend(loc(path, plait_r * 1.1, ripple=0.05))
        elif style == 'faux':
            out.extend(loc(path, plait_r * 1.2, ripple=0.03, wrap=True))
        elif style == 'goddess':
            out.extend(clean_plait(path, plait_r, head_out, wave=0.35, taper=(0.06, 0.22)))
            out.append((ball(path[-1], plait_r * 1.25, plait_r * 0.35, 220, rows=12, cols=20), 0))
        else:
            out.extend(clean_plait(path, plait_r, head_out, taper=(0.08, 0.14)))
    return out


def flat(cap, surfaces, m):
    """One of the flat weaves, by its `pattern`."""
    pattern = m.get('pattern', 'straight')
    if pattern == 'fulani':
        return flat_fulani(cap, surfaces, m)
    if pattern == 'basket':
        return flat_basket(cap, surfaces, m)
    if pattern == 'spiral':
        return flat_spiral(cap, surfaces, m)
    return flat_rows(cap, surfaces, m, pattern)


# --- The third generation: the loose, "Western" styles (hairdo-v3.tsv) ---
# The first two generations are woven (plaits, twists, locs, knots). These are the loose
# styles the collection also asks for: a smooth shell grown out of the cap (crops and bobs),
# hair gathered and let fall (buns, knots, ponytails, pigtails, curtains) and round curl
# (afro, curly-out), beside a bald scalp. Nothing new is invented here: the smooth shell is
# `shell()` with no curl (as `hair_mass` grows), the falls are `hang()`/`even()`/`smooth()`/
# `tube` (as the braids fall), the winding is `tube` on a spiral (as `coil`/`coil_at` wind),
# and the curl is `ball()`/`lump()` (as the puffs are). The v3 `build()` branch lays a smooth
# `hair_mass` shell under every one of these but the bald scalp, so the style reads as hair on
# a head. The names take a `v3-` prefix (GENERATIONS), so they stand beside the old ones.


def _waved(path, amp):
    """A path with a loose ripple laid along it, side to side, for the softer falls; `amp` is
    the ripple's reach in metres (0 leaves the path straight)."""
    n = len(path)
    if amp <= 0.0 or n < 4:
        return path
    tangent = [(path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized() for i in range(n)]
    side, last = [], None
    for t in tangent:
        b = t.orthogonal() if last is None else last - t * last.dot(t)
        b = (b if b.length > 1e-9 else t.orthogonal()).normalized()
        side.append(b)
        last = b
    return [path[i] + side[i] * (amp * math.sin(2 * math.pi * i / 9.0)) for i in range(n)]


def _fall_locks(cap, surfaces, roots, length, bundle, wave, heading=None):
    """A bundle of round locks let fall from each root (point, normal), each hung down past the
    face and let drop `length`, rippled by `wave`, made as a smooth round strand (`loc`, which
    is `tube`/`even`/`smooth` with a tapered tip). Reuses `hang` for the fall. `heading` is the
    way the fall first sets off (default down-and-back); a ponytail passes a stronger backward
    sweep so its tail hangs behind the head and never drapes over the face."""
    out, r = [], max(bundle, 0.004)
    head = (heading if heading is not None else Vector((0.0, 0.5, -1.0))).normalized()
    for p, n in roots:
        floor = p.z - length
        path = hang(p, head, [cap] + list(surfaces), r,
                    lambda q, floor=floor: floor, length)
        out.extend(loc(_waved(path, wave * 0.035), r, ripple=0.03))
    return out


def _coil_tube(cap, p, n, radius, turns, knot, bundle):
    """Hair wound where it is gathered into a knot: a smooth tube wound on a spiral, lying flat
    against the head (`knot` bun) or standing up off the crown (`knot` top). Reuses `tube` on a
    spiral path, as `coil`/`coil_at` wind a braid, but round and smooth for a loose knot."""
    u = n.orthogonal().normalized()
    v = n.cross(u)
    # A top-knot sits as a squat rounded bun on the crown, not a tall thin spire: it rises only
    # about its own radius and keeps its coil fat (shrinks little), so the fat tube below winds
    # into a compact knot instead of an antenna (the mesh-grid read, 8 December 2026).
    rise = radius * (0.85 if knot == 'top' else 0.25)
    shrink = 0.45 if knot == 'top' else 0.7
    steps = int(max(1.0, turns) * 72) + 1
    path = []
    for i in range(steps):
        s = i / (steps - 1)
        a, r = 2 * math.pi * turns * s, radius * (1.0 - shrink * s)
        flat = p + (u * math.cos(a) + v * math.sin(a)) * r
        floor, _, _, _ = cap.ray_cast(flat + n * 0.1, -n, 0.3)
        base = floor if (floor is not None and knot != 'top') else p
        path.append(base + n * (bundle * 0.9 + rise * s))
    path = even(smooth(path, 3), bundle * 0.9)
    n2 = len(path)
    if n2 < 4:
        return []
    full = [cthin(i / (n2 - 1), (0.06, 0.12)) for i in range(n2)]
    return [(tube(path, [bundle * f for f in full], CAROUND), 0)]


def sealed(dome):
    """A v3-only helper: take the open dome `shell()` grows (a cap of faces over the upper head,
    its hairline rim a free boundary and, where the cap's rays miss, a few stray points left on
    their own) and return it closed - every boundary loop filled so no edge is left with one
    face, and every loose point dropped. Only `loose_shell` calls this; the shared `shell()` is
    untouched (it is still the open shell the first-generation `puff` wears). Reuses `bmesh` the
    way `gathered`/`parting` do, on raw points and faces, so it needs no scene object.

        boundary  the hairline rim (and any ray-miss hole) is filled with a face, closing it
        loose     a point on no face is deleted, so none is left stray

    Returns `(verts, faces)` in `shell()`'s own form, for `gathered` to wear."""
    verts, faces = dome
    held = bmesh.new()
    made = [held.verts.new(tuple(v)) for v in verts]
    held.verts.ensure_lookup_table()
    for f in faces:
        try:
            held.faces.new([made[i] for i in f])
        except ValueError:
            pass  # a face repeating a point or already made - skip it, as validate() would
    held.verts.ensure_lookup_table()
    stray = [v for v in held.verts if not v.link_faces]
    if stray:
        bmesh.ops.delete(held, geom=stray, context='VERTS')
    held.edges.ensure_lookup_table()
    rim = [e for e in held.edges if e.is_boundary]
    if rim:
        bmesh.ops.holes_fill(held, edges=rim, sides=0)
    bmesh.ops.recalc_face_normals(held, faces=held.faces)
    held.verts.ensure_lookup_table()
    at = {v: i for i, v in enumerate(held.verts)}
    out_verts = [v.co.copy() for v in held.verts]
    out_faces = [tuple(at[v] for v in f.verts) for f in held.faces]
    held.free()
    return out_verts, out_faces


def loose_shell(cap, m):
    """One smooth shell grown out of the cap for the loose crops and bobs (crop, side-part,
    bob with and without bangs, lob, pixie): the cap pushed out `thick` at its fullest over a
    polar reach of `coverage` degrees, smooth (no curl, as `hair_mass` grows), then - where it
    is long enough - let fall past the hairline by `length` as a ring of round locks (`loc`
    over `hang`), parted none/middle/side (a gap kept clear at the parting) and dropped a
    `fringe` bang at the front. For a bald scalp this is never called (the build branch emits
    only the bare cap). Returns the chunks `gathered` wears, each in the hair's own look."""
    thick = m.get('thick', 0.014)
    coverage = m.get('coverage', 130.0)
    length = m.get('length', 0.0)
    part = m.get('part', 'none')
    fringe = m.get('fringe', 0.0)
    # A fuller, rounder shell so a crop or bob reads as a head of hair, not a thin swim cap
    # clinging to the skull (the mesh-grid read, 7 December 2026): the cap is pushed out a good
    # 2.5-3 cm at its fullest, floored so a small `thick` still stands off the head.
    shell_thick = max(thick * 1.8, 0.026)
    out = [(sealed(shell(cap, shell_thick, 0.0, 1.0, top=coverage)), 0)]
    bundle = max(thick, 0.011)
    front = -math.pi / 2.0
    part_at = {'middle': front, 'side': front + math.radians(35.0)}.get(part)
    polar0 = math.radians(min(coverage, 150.0))
    if length > 0.03:
        # two overlapping rings of locks whose length tapers toward the face, so the fall reads
        # as a soft face-framing curtain (longest at the back and sides, shortest at the cheeks)
        # rather than a stiff rectangular slab beside the jaw.
        for drop_deg, frac in ((0.0, 1.0), (11.0, 0.82)):
            polar = polar0 - math.radians(drop_deg)
            for k in range(44):
                a = -math.pi + 2 * math.pi * k / 44
                if part_at is not None and abs(((a - part_at + math.pi) % (2 * math.pi)) - math.pi) < math.radians(12.0):
                    continue
                hit = scalp(cap, Vector((math.sin(polar) * math.cos(a), math.sin(polar) * math.sin(a), math.cos(polar))), bundle)
                if hit is None:
                    continue
                front_ness = max(0.0, -math.sin(a))
                llen = length * frac * (1.0 - 0.5 * front_ness)
                if llen > 0.03:
                    out.extend(_fall_locks(cap, [], [hit], llen, bundle, 0.0))
    if fringe > 0.03:
        roots = []
        for k in range(13):
            a = front + math.radians(-36.0 + 6.0 * k)
            hit = scalp(cap, Vector((math.sin(polar0) * math.cos(a), math.sin(polar0) * math.sin(a), math.cos(polar0))), bundle)
            if hit is not None:
                roots.append(hit)
        out.extend(_fall_locks(cap, [], roots, fringe, bundle * 0.85, 0.0))
    return out


def loose_strands(cap, surfaces, m):
    """Gathered hair let fall: buns and top-knots wound where they gather, high/low ponytails
    and pigtails falling from a gather point, and straight/wavy curtains hung from the whole
    scalp. `fall` is `gather` (tied at a point) or `curtain` (hung all round); `up`/`back` give
    the way to the gather point from the head's middle (as `coil`'s do), `spread` sets paired
    gathers to the side, `tails` how many (0 for a curtain), `knot` winds a `bun` (flat) or
    `top` (standing) or lets it fall (`none`), `radius`/`turns` size a wound knot, `length` is
    a fall's drop, `bundle` a lock's radius and `wave` a loose ripple along it. Reuses
    `hang`/`even`/`smooth`/`tube` for the falls and the winding. Returns the chunks `gathered`
    wears, each in the hair's own look."""
    fall = m.get('fall', 'gather')
    length = m.get('length', 0.40)
    wave = m.get('wave', 0.0)
    if fall == 'curtain':
        # a full curtain of long hair: four dense rings of fatter strands hung from the scalp,
        # so they pack into a continuous sheet falling over the shoulders (not thin spaghetti
        # wires). A clear parting is kept at the face, so the curtain frames it and falls to the
        # sides and back instead of covering the brow or looping back over it (the loop artefact
        # in the mesh-grid read, 8 December 2026); the smooth hair-mass shell covers the crown.
        bundle = max(m.get('bundle', 0.004) * 2.2, 0.009)
        front_a = -math.pi / 2.0
        roots = []
        for polar_deg in (80.0, 102.0, 124.0, 146.0):
            polar = math.radians(polar_deg)
            for k in range(40):
                a = -math.pi + 2 * math.pi * k / 40
                if abs(((a - front_a + math.pi) % (2 * math.pi)) - math.pi) < math.radians(26.0):
                    continue
                hit = scalp(cap, Vector((math.sin(polar) * math.cos(a), math.sin(polar) * math.sin(a), math.cos(polar))), bundle)
                if hit is not None:
                    roots.append(hit)
        return _fall_locks(cap, surfaces, roots, length, bundle, wave)
    knot = m.get('knot', 'none')
    up, back = m.get('up', 0.8), m.get('back', 0.5)
    spread = m.get('spread', 0.0)
    radius, turns = m.get('radius', 0.04), m.get('turns', 2.0)
    bundle = m.get('bundle', radius * 0.42 if knot in ('bun', 'top') else 0.02)
    tails = int(m.get('tails', 1))
    sides = [0.0] if tails <= 1 else [-1.0, 1.0]
    out = []
    for sgn in sides:
        d = Vector((sgn * spread, back, up))
        if d.length < 1e-6:
            d = Vector((0.0, back, up + 0.1))
        hit = scalp(cap, d, max(bundle, 0.004))
        if hit is None:
            continue
        p, n = hit
        if knot in ('bun', 'top'):
            out.extend(_coil_tube(cap, p, n, radius, turns, knot, max(bundle, 0.004)))
        else:
            u = n.orthogonal().normalized()
            v = n.cross(u)
            r0 = max(bundle, 0.004)
            sweep = Vector((0.0, 1.2, -1.0))
            # a sleek ponytail/pigtail: one tapered tail of the bundle's full thickness swept
            # back and down behind the head, with a tight ring of finer locks round it for body,
            # so it reads as a single smooth sweep - not a clump of fat fingers (the probe, 8
            # December 2026: the tail already hangs behind the face; the fault was the clump).
            out.extend(_fall_locks(cap, surfaces, [(p, n)], length, r0, wave, heading=sweep))
            ring = [(p + (u * math.cos(2 * math.pi * k / 5) + v * math.sin(2 * math.pi * k / 5)) * r0 * 0.6, n)
                    for k in range(5)]
            out.extend(_fall_locks(cap, surfaces, ring, length * 0.95, r0 * 0.4, wave, heading=sweep))
    return out


def curl_volume(cap, m):
    """Round curl grown over the head (afro, curly-out): a halo of curl puffs laid over the
    upper scalp, each a `ball()` of curls (its surface raised by `lump()`), lifted `lift` off
    the scalp and pushed out `thick`, its coils `curl` high and `freq` close, the cloud
    reaching `radius`. Reuses `ball`/`lump`, as the first generation's puffs do. Returns the
    chunks `gathered` wears, each in the hair's own look."""
    thick = m.get('thick', 0.05)
    curl, freq = m.get('curl', 0.011), m.get('freq', 150.0)
    radius, lift = m.get('radius', 0.13), m.get('lift', 0.02)
    puff_r = max(radius * 0.5, 0.02)
    dirs = [Vector((0.0, 0.0, 1.0))]
    for count, polar_deg in ((8, 52.0), (10, 92.0)):
        polar = math.radians(polar_deg)
        for k in range(count):
            a = 2 * math.pi * k / count
            dirs.append(Vector((math.sin(polar) * math.cos(a), math.sin(polar) * math.sin(a), math.cos(polar))))
    out = []
    for d in dirs:
        hit = scalp(cap, d)
        if hit is None:
            continue
        p, n = hit
        out.append((ball(p + n * (lift + thick), puff_r, curl, freq, rows=20, cols=40), 0))
    return out


def gathered(name, chunks, looks, scene):
    """The chunks as one object: its points, its faces, each face the look it wears, every
    face turned out (an open shell, which has no inside to say, away from the head)."""
    verts, faces, wear = [], [], []
    for (v, f), look in chunks:
        base = len(verts)
        verts.extend(v)
        faces.extend(tuple(base + x for x in face) for face in f)
        wear.extend([look] * len(f))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    for look in looks:
        mesh.materials.append(look)
    mesh.polygons.foreach_set('material_index', wear)
    mesh.polygons.foreach_set('use_smooth', [True] * len(faces))
    mesh.validate()
    held = bmesh.new()
    held.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(held, faces=held.faces)
    held.faces.ensure_lookup_table()
    edge = [f for f in held.faces if any(e.is_boundary for e in f.edges)]
    if edge and sum(f.normal.dot(f.calc_center_median() - CENTRE) for f in edge) < 0:
        bmesh.ops.reverse_faces(held, faces=list(held.faces))
    held.to_mesh(mesh)
    held.free()
    mesh.update()
    thing = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(thing)
    return thing


def looks():
    """The hair's own look and the six braid looks, made once."""
    cap = bpy.data.objects[CAP]
    hair = bpy.data.materials.get(HAIR) or bpy.data.materials.new(HAIR)
    hair.diffuse_color = tuple(cap.material_slots[0].material.diffuse_color) if cap.material_slots else (0.02, 0.015, 0.012, 1.0)
    out = [hair]
    for k in range(1, BRAIDS + 1):
        braid = bpy.data.materials.get('braid%d' % k) or bpy.data.materials.new('braid%d' % k)
        braid.diffuse_color = hair.diffuse_color
        out.append(braid)
    return out


def ease(a, b, v):
    """0 at `a`, 1 at `b`, smoothly between (either way round)."""
    t = min(1.0, max(0.0, (v - a) / (b - a)))
    return t * t * (3 - 2 * t)


def under_strand(scene, base):
    """The scalp under the file's `strand` style: its two framing locks part in the middle and
    swing apart by a character's `hair.r.swing`/`hair.l.swing`, and with nothing under them the
    forehead showed through the parting as a bare triangle (the user, 1 December 2026). A copy
    of the cap goes under them, drawn in 1.5 mm so the locks lie over it and it shows only where
    they part. At the front hairline its edge is drawn further in (1.6 cm), under the forehead's
    skin, everywhere but the middle 1.2 cm, where it closes the parting down to the forehead;
    so its own edge never shows below the locks' to either side."""
    copy = base.copy()
    copy.data = base.data.copy()
    copy.name = 'strand_cap'
    scene.collection.objects.link(copy)
    world = copy.matrix_world
    back = world.to_3x3().inverted()
    # The cap's rest points are as the file shows it (face.settled: its own key made rest).
    for vertex in copy.data.vertices:
        p = world @ vertex.co
        front = ease(-0.04, -0.08, p.y) * ease(1.740, 1.718, p.z) * ease(0.006, 0.016, abs(p.x))
        vertex.co += back @ (-(p - CENTRE).normalized() * (0.0015 + 0.0135 * front))
    copy.data.update()
    copy['folder'], copy['hairdo'] = 'hair', 'strand'
    return {'folder': 'hair', 'file': 'strand', 'key': copy.name, 'level': '0', 'object': copy.name}


def parting(scene, hair):
    """Where the `strand` style's two framing locks part at the front, the forehead showed up
    between them as a triangle of skin (the user, 1 December 2026): the cap stops 6 mm above
    the locks' lower edges. A thin sheet of hair laid 0.6 mm over the forehead closes it. A
    sheet cut straight across (z 1.688, 4.4 cm wide) showed as a flat band below the locks'
    rounded tips, so its lower edge is a widow's peak: lowest in the middle, where the locks
    part, and climbing 12 mm over 1 cm each side, under the locks."""
    skin = trees(['skin'])[0]
    cols, rows, low, high, half, rise = 24, 14, 1.689, 1.714, 0.010, 0.012
    verts, faces = [], []
    for i in range(rows + 1):
        for j in range(cols + 1):
            x = -half + 2 * half * j / cols
            edge = low + rise * (abs(x) / half) ** 1.5
            z = edge + (high - edge) * i / rows
            hit, normal, _, _ = skin.ray_cast(Vector((x, -0.3, z)), Vector((0.0, 1.0, 0.0)), 0.4)
            normal = normal if normal.y < 0 else -normal
            # The lower edge lies on the skin, so it is a line on the forehead, not a step.
            verts.append(hit + normal * (0.0006 * ease(0.0, 0.25, i / rows)))
    for i in range(rows):
        for j in range(cols):
            a = i * (cols + 1) + j
            faces.append((a, a + 1, a + cols + 2, a + cols + 1))
    mesh = bpy.data.meshes.new('strand_fill')
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    mesh.materials.append(hair)
    mesh.polygons.foreach_set('use_smooth', [True] * len(faces))
    mesh.validate()
    held = bmesh.new()
    held.from_mesh(mesh)
    held.faces.ensure_lookup_table()
    if held.faces[0].normal.y > 0:
        bmesh.ops.reverse_faces(held, faces=list(held.faces))
    held.to_mesh(mesh)
    held.free()
    mesh.update()
    thing = bpy.data.objects.new('strand_fill', mesh)
    scene.collection.objects.link(thing)
    thing['folder'], thing['hairdo'] = 'hair', 'strand'
    return {'folder': 'hair', 'file': 'strand', 'key': thing.name, 'level': '0', 'object': thing.name}


def build(scene):
    """Every style of the table, in the scene: the parts make.py takes them as, one a cap and,
    for all but `cap`, one of what is built over it; and, under the file's `strand`, a cap and
    the sheet that closes its parting."""
    base = bpy.data.objects[CAP]
    surfaces, cap = trees(CLEAR), trees([CAP])[0]
    wear = looks()
    parts = [under_strand(scene, base), parting(scene, wear[0])]
    for name, kind, m in styles():
        key = name.replace('-', '_')
        made = {'cap': lambda: [], 'puff': lambda: [(shell(cap, m['thick'], m['curl'], m['freq']), 0)], 'balls': lambda: puffs(cap, m),
                'coil': lambda: coil(cap, m), 'braids': lambda: braids(cap, surfaces, m), 'rows': lambda: rows(cap, surfaces, m),
                'crown': lambda: crown(cap, m), 'flat': lambda: flat(cap, surfaces, m),
                'long': lambda: long_style(cap, surfaces, m), 'knots': lambda: bantu(cap, surfaces, m),
                # The third generation's loose styles: a smooth `hair_mass` shell under every
                # one but the bald scalp, plus the style's own geometry (smooth shell, gathered
                # fall or round curl). The v1/v2 branches above are untouched.
                'shell': lambda: [(hair_mass(cap, m.get('thick', 0.012)), 0)] + loose_shell(cap, m),
                'loose': lambda: [(hair_mass(cap, 0.010), 0)] + loose_strands(cap, surfaces, m),
                'curl': lambda: [(hair_mass(cap, m.get('thick', 0.05) * 0.35), 0)] + curl_volume(cap, m),
                'bald': lambda: []}[kind]()
        copy = base.copy()
        copy.data = base.data.copy()
        copy.name = '%s_cap' % key
        scene.collection.objects.link(copy)
        things = [copy] + ([gathered('%s_hair' % key, made, wear, scene)] if made else [])
        for thing in things:
            thing['folder'], thing['hairdo'] = 'hair', name
            parts.append({'folder': 'hair', 'file': name, 'key': thing.name, 'level': '0', 'object': thing.name})
        print('hairdo %-12s %-6s %7d points %7d faces' % (name, kind, sum(len(t.data.vertices) for t in things), sum(len(t.data.polygons) for t in things)))
    return parts


def braid_over(under, d):
    """The braid's outer radius over direction `d` from the head centre, or None if no braid
    sits over it. Cast radially - the way the Property-2 checker reads the braids, so the two
    agree on where a braid is - but multi-sampled over a small cone (the centre ray and four
    a touch to each side), because a thin flat row the centre ray would graze straight past is
    caught by a neighbour ray; the lowest hit across the cone is taken, so the shell is held
    under the nearest braid surface. The ray starts well outside the head and the first (outer)
    hit is read, exactly as the checker reads it."""
    u = d.orthogonal().normalized()
    v = d.cross(u).normalized()
    best = None
    eps = 0.012
    for sx, sy in ((0.0, 0.0), (eps, 0.0), (-eps, 0.0), (0.0, eps), (0.0, -eps)):
        dd = (d + u * sx + v * sy).normalized()
        found = under.ray_cast(CENTRE + dd * 0.5, -dd, 0.5)[0]
        if found is not None:
            r = (found - CENTRE).length
            if best is None or r < best:
                best = r
    return best


def braid_ceiling(dirs, under, grip=9):
    """For each cell direction of the shell grid, the braid's outer radius over it (by
    `braid_over`, radial and cone-sampled so a thin row is caught and read as the checker reads
    it), then a min-filter over a `grip`-cell window (wrapping round in the azimuth, clamped in
    the polar) so a cell in the gap between two cornrows borrows the lower of its neighbours'
    roots and the facets round a root never interpolate up through it. Returns `(raw, ceil)`:
    `raw[i][j]` is the braid radius right over the cell (None where the radial ray sees no
    braid - a gap, or a length fallen off the dome), used to decide where the shell may reach
    past the cap edge to cover a root; `ceil[i][j]` is that field min-filtered, the ceiling the
    shell is held under. Both are None where no braid sits over the cell (or, for `ceil`, any
    neighbour), so the shell there keeps its full reach."""
    R, C = len(dirs), len(dirs[0])
    raw = [[braid_over(under, dirs[i][j]) for j in range(C)] for i in range(R)]
    mid = [[None] * C for _ in range(R)]
    for i in range(R):
        line = raw[i]
        for j in range(C):
            lo = None
            for b in range(j - grip, j + grip + 1):
                t = line[b % C]
                if t is not None and (lo is None or t < lo):
                    lo = t
            mid[i][j] = lo
    ceil = [[None] * C for _ in range(R)]
    for j in range(C):
        for i in range(R):
            lo = None
            for a in range(max(0, i - grip), min(R, i + grip + 1)):
                t = mid[a][j]
                if t is not None and (lo is None or t < lo):
                    lo = t
            ceil[i][j] = lo
    return raw, ceil


def hair_mass(cap, thick, rows=150, cols=360, top=128.0, under=None, clear=0.0004):
    """A filled hair-colour shell grown out of the cap to lie under a weave, so the braids
    read as hair on a head and not as wires in air (the client, the weave-hair fix). It is
    grown the way `shell` grows curls - the cap pushed out `thick` at its fullest, fuller on
    top and behind so it rounds out - but smooth: no curl, no `lump`, so its outward faces
    sit cleanly between the scalp cap and the braid roots. Its edge dies at the hairline with
    a firm fade (`reach` counts each cell's steps from off the hair, `ease` draws the push in
    to nothing over the last 4 cm), so the mass never shows below the braids' roots.

    Where the braids hug the head (the flat cornrows), a uniform reach stands proud of the
    thin, head-hugging roots; so when `under` (a BVH of the weave's braids) is given, the
    shell is held under a ceiling read from the braids by `braid_ceiling`: each point is
    pulled radially in to its cell's braid root, kept `clear` below it and never inside the
    scalp cap, so it fills flush between the rows without rising above them. A cell with no
    braid over it or its neighbours (the dome under a long style's fallen braids) keeps its
    full reach. The geometry is returned as (verts, faces); worn in the hair's own look
    (look 0 of `looks()`), as `shell` is in `build`.

    The scalp cap (`tail_base`) ends in a ragged, cell-quantised edge, and a braid root is
    often laid a hair past it; so where the cap's own grid stops short of a root, a radial ray
    would slip through the gap and read bare dome under the root. To close that, the grid is
    grown up to `DILATE` cells past the cap edge, but only into cells a braid actually sits
    over (by `raw`), so the shell reaches flush under every root without ever skirting out over
    the bare forehead; and the faces are closed with a triangle wherever three of a quad's four
    corners are present, so the ragged edge stays watertight."""
    DILATE = 4
    LIFT = 0.00015  # a hair's lift off the cap, so a flat facet between two cap-resting cells
    #                 cannot chord a third of a millimetre inside the curved cap (`inside_cap`)
    dirs = [[Vector((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)))
             for ph in (2 * math.pi * j / cols for j in range(cols))]
            for th in (math.radians(top) * i / rows for i in range(1, rows + 1))]
    grid = [[scalp(cap, dirs[i][j]) for j in range(cols)] for i in range(rows)]
    far = reach(grid)
    cell = 0.1 * math.radians(top) / rows
    raw, ceil = braid_ceiling(dirs, under) if under is not None else (None, None)

    def grown(p, n, steps, top_r):
        """One shell point, placed radially out from the head centre along the cell's own
        direction - so the whole shell is star-shaped about the centre and every direction the
        checker samples is met by exactly one shell facet (no radial ray slips through a fold,
        which was the `bare_dome` miss, and a flat facet between neighbours no longer dips a
        third of a millimetre inside the cap, which was the `inside_cap` break). The radius is
        the cap pushed out `thick` at its fullest (fuller on top and behind), faded to nothing
        at the hairline (`ease` over the last 4 cm by each cell's `steps` from off the hair).
        Where a braid sits over the cell (`top_r`), the radius is held `clear` under the braid's
        own radius, but never pulled inside the scalp cap, so the shell fills flush between the
        rows without rising above them."""
        d = p - CENTRE
        cap_r = d.length
        if cap_r < 1e-9:
            return p
        d = d / cap_r
        w = ease(0.0, 0.04, steps * cell)
        r = cap_r + max(LIFT, w * (thick * (0.6 + 0.55 * max(n.z, 0.0) + 0.25 * max(n.y, 0.0))))
        if top_r is not None:
            # hold the shell under the braid root (so the braid rides on top), but never let it
            # sink inside the scalp cap (so no `inside_cap` break).
            r = min(r, max(cap_r, top_r - clear))
        return CENTRE + d * r

    # Every cell that gets a shell point: its cap point, outward normal, fade steps and ceiling.
    # The real cap hits first, then (only where a braid sits over them) a few cells grown past
    # the cap edge, their cap radius carried out from the nearest real cell.
    spot = {}
    for i in range(rows):
        for j in range(cols):
            hit = grid[i][j]
            if hit is not None:
                spot[i, j] = (hit[0], hit[1], far[i][j], None if ceil is None else ceil[i][j])
    if raw is not None:
        from collections import deque
        fill = [[None] * cols for _ in range(rows)]
        dist = [[0] * cols for _ in range(rows)]
        queue = deque()
        for i in range(rows):
            for j in range(cols):
                if grid[i][j] is not None:
                    fill[i][j] = (grid[i][j][0] - CENTRE).length
                    queue.append((i, j))
        while queue:
            i, j = queue.popleft()
            if dist[i][j] >= DILATE:
                continue
            for a, b in ((i - 1, j), (i + 1, j), (i, (j - 1) % cols), (i, (j + 1) % cols)):
                if 0 <= a < rows and fill[a][b] is None:
                    fill[a][b] = fill[i][j]
                    dist[a][b] = dist[i][j] + 1
                    queue.append((a, b))
        for i in range(rows):
            for j in range(cols):
                if (i, j) in spot or grid[i][j] is not None:
                    continue
                if raw[i][j] is None or fill[i][j] is None or dist[i][j] > DILATE:
                    continue  # no root over this cell, or too far past the cap edge
                d = dirs[i][j].normalized()
                spot[i, j] = (CENTRE + d * fill[i][j], d, 0, ceil[i][j])

    pole = scalp(cap, Vector((0.0, 0.0, 1.0)))
    if raw is None:
        pole_top = None
    else:
        # cap the crown point under the lowest braid read near it (the first row's ceiling and
        # a ray straight up), so the fan faces round the pole never interpolate up through a
        # thin crown braid the straight-up ray alone would graze past.
        seen = [ceil[0][j] for j in range(cols) if ceil[0][j] is not None]
        direct = braid_over(under, Vector((0.0, 0.0, 1.0)))
        if direct is not None:
            seen.append(direct)
        pole_top = min(seen) if seen else None
    POLE = 'pole'
    # Lay the faces out as cell keys first, so only the cells a face actually uses get a vertex
    # (a cell cut off at the ragged edge is dropped, never left as a loose point).
    keyed = []
    for j in range(cols):
        if (0, j) in spot and (0, (j + 1) % cols) in spot:
            keyed.append((POLE, (0, j), (0, (j + 1) % cols)))
    for i in range(rows - 1):
        for j in range(cols):
            corner = [(i, j), (i + 1, j), (i + 1, (j + 1) % cols), (i, (j + 1) % cols)]
            here = [c for c in corner if c in spot]
            if len(here) == 4:
                keyed.append(tuple(corner))
            elif len(here) == 3:
                keyed.append(tuple(here))  # close the ragged edge watertight
    used = set()
    for key in keyed:
        used.update(key)
    verts, at = [], {}
    if POLE in used:
        at[POLE] = len(verts)
        verts.append(grown(pole[0], pole[1], rows, pole_top))
    for key, (p, n, steps, top_r) in spot.items():
        if key in used:
            at[key] = len(verts)
            verts.append(grown(p, n, steps, top_r))
    faces = [tuple(at[k] for k in key) for key in keyed]
    return verts, faces
