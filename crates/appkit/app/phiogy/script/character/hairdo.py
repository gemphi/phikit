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


def styles():
    """The table's styles: name, kind and measures."""
    out = []
    for name, kind, made in table.of(table.rows('hairdo'), 'hairdo'):
        out.append((name, kind, {} if made.strip() == '-' else {k: float(v) for k, v in (one.split('=') for one in made.split())}))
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


def tube(centre, radius):
    """A tube round a line of points, each its own radius, closed at both ends."""
    n, verts, faces, last = len(centre), [], [], None
    for i in range(n):
        t = (centre[min(i + 1, n - 1)] - centre[max(i - 1, 0)]).normalized()
        u = t.orthogonal() if last is None else last - t * last.dot(t)
        u = (u if u.length > 1e-9 else t.orthogonal()).normalized()
        v, last = t.cross(u), u
        verts.extend(centre[i] + (u * math.cos(a) + v * math.sin(a)) * radius[i] for a in (2 * math.pi * j / AROUND for j in range(AROUND)))
    for i in range(n - 1):
        for j in range(AROUND):
            a, b = i * AROUND + j, i * AROUND + (j + 1) % AROUND
            faces.append((a, b, b + AROUND, a + AROUND))
    verts.extend([centre[0], centre[-1]])
    first, end = len(verts) - 2, len(verts) - 1
    faces.extend((first, (j + 1) % AROUND, j) for j in range(AROUND))
    faces.extend((end, (n - 1) * AROUND + j, (n - 1) * AROUND + (j + 1) % AROUND) for j in range(AROUND))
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
                'crown': lambda: crown(cap, m)}[kind]()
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
