"""The eyelashes built in code (`data/character/lash.tsv`), beside the file's own: sixteen
sets, each made of single lashes (the user, 1 December 2026: eyebrows and eyelashes "varied
into 16 variants"). A set says how many lashes grow along the upper lid, how long they are
at its inner corner, where they are longest and how long at the outer corner; how far they
curl up, how far the outer ones lean out (`flare`), how thick a lash is at its root, whether
they cling together in clumps, how unruly they are, and how many grow under the eye.

The lids' edges are the rig's own: the upper lid's bones (`DEF-lid.T.L`, inner to outer) and
the lower lid's (`DEF-lid.B.L`), a curve through their ends. A lash grows from its root out
of the eye, away from the eyeball's middle, and curls up (an upper lash) or down (a lower)
along its length, a three-sided tube tapering to a point. Each lash takes, whole, the bone
weights of the skin where its root is, so it moves with its lid (lid.top, lid.low, eye.tilt
...). The file's lash length and curl (lash.long, lash.curl) are its own lash's; a set here
is made to its own. Everything is in Blender's world (z up, the front -y); a set is made for
the left eye and mirrored."""
import math
import random
import bpy
from mathutils import Quaternion, Vector
import brow
import hairdo
SIDES = 3
STEPS = 6
LINE = 24
FORWARD = Vector((0.0, -1.0, 0.0))
OUTWARD = Vector((1.0, 0.0, 0.0))
def edges(skin, eye, columns=48, top=1.665, foot=1.605, step=0.0002):
    """The lids' edges as a front picture shows them, inner corner to outer: for each column
    across the eye, where a ray from the front first meets the eyeball rather than the skin
    (the upper lid's edge, the skin just above) and where it last does (the lower's, the skin
    just below). The rig's lid bones lie behind the lid's front edge, and lashes grown from
    them were buried in the lid."""
    def skin_first(x, z):
        start, way = Vector((x, -0.3, z)), Vector((0.0, 1.0, 0.0))
        s, _, _, ds = skin.ray_cast(start, way, 0.5)
        e, _, _, de = eye.ray_cast(start, way, 0.5)
        return s, (e is None or (s is not None and ds < de))
    upper, lower = [], []
    for k in range(columns + 1):
        x = 0.010 + 0.055 * k / columns
        z, last, top_at, low_at = top, None, None, None
        while z > foot:
            hit, covered = skin_first(x, z)
            if not covered and top_at is None:
                top_at = last
            if covered and top_at is not None and low_at is None:
                low_at = hit
                break
            last = hit if covered else last
            z -= step
        if top_at is not None and low_at is not None:
            upper.append(top_at)
            lower.append(low_at)
    return upper, lower
def along(points, t):
    """A point of a Catmull-Rom curve through `points` at `t` (0 its first, 1 its last), and
    the way it runs there."""
    n = len(points) - 1
    x = min(max(t, 0.0), 1.0) * n
    i = min(int(x), n - 1)
    f = x - i
    p0, p1, p2, p3 = points[max(i - 1, 0)], points[i], points[i + 1], points[min(i + 2, n)]
    at = 0.5 * ((2 * p1) + (-p0 + p2) * f + (2 * p0 - 5 * p1 + 4 * p2 - p3) * f * f + (-p0 + 3 * p1 - 3 * p2 + p3) * f ** 3)
    way = 0.5 * ((-p0 + p2) + 2 * (2 * p0 - 5 * p1 + 4 * p2 - p3) * f + 3 * (-p0 + 3 * p1 - 3 * p2 + p3) * f * f)
    return at, way.normalized()
def length_at(t, m):
    """How long a lash is (as a share of the set's `length`) at `t` along the lid: `inner` at
    the inner corner, 1 at `peak`, `outer` at the outer corner."""
    p = m['peak']
    if t <= p:
        return m['inner'] + (1.0 - m['inner']) * math.sin(math.pi / 2 * t / p) if p > 0 else 1.0
    return 1.0 + (m['outer'] - 1.0) * (1.0 - math.cos(math.pi / 2 * (t - p) / (1 - p))) if p < 1 else 1.0
def tube(path, radius, verts, faces):
    """A lash: a three-sided tube along `path`, `radius` at its root, closed at the root and
    pointed at its tip."""
    base, n = len(verts), len(path)
    for i, p in enumerate(path):
        ahead = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized()
        u = ahead.orthogonal().normalized()
        v = ahead.cross(u)
        r = radius * (1.0 - 0.92 * i / (n - 1))
        verts.extend(p + (u * math.cos(c) + v * math.sin(c)) * r for c in (2 * math.pi * k / SIDES for k in range(SIDES)))
    for i in range(n - 1):
        faces.extend((base + i * SIDES + k, base + i * SIDES + (k + 1) % SIDES, base + (i + 1) * SIDES + (k + 1) % SIDES, base + (i + 1) * SIDES + k) for k in range(SIDES))
    faces.append(tuple(base + k for k in reversed(range(SIDES))))
def row(lid, eye, count, length, m, rand, up, roots, verts, faces):
    """One lid's lashes: `count` of them along `lid`, `length` long (mm) at their longest,
    curling up (`up` 1) or down (-1). Each lash's root is kept in `roots`, a root for each of
    its points, to weight it by."""
    mm = 0.001
    clump = int(m.get('clump', 0))
    tips = []
    for k in range(count):
        t = 0.03 + 0.95 * (k + rand.uniform(0.2, 0.8)) / count
        root, way = along(lid, t)
        # Out of the eye and forward (a lash grows off the lid's front edge, never back over
        # the eye's corner), a hair's breadth off the lid, the outer lashes leaning out.
        out = ((root - eye).normalized() + FORWARD).normalized()
        root = root + out * 0.0002
        lean = m['flare'] * (t - m.get('centre', 0.4))
        out = (out + OUTWARD * (lean + math.tan(math.radians(rand.gauss(0.0, m.get('cross', 0.0)))))).normalized()
        side = out.cross(Vector((0.0, 0.0, 1.0))).normalized()
        if side.x < 0:
            side = -side
        long = length * mm * (length_at(t, m) if up > 0 else 1.0 - 0.5 * abs(t - 0.6)) * (1.0 + rand.uniform(-m['jitter'], m['jitter']))
        curl = math.radians(m['curl'] * (1.0 + rand.uniform(-0.25, 0.25))) * up
        path, p = [root], root.copy()
        for i in range(1, STEPS + 1):
            # The curl is the lash turning about the lid's line, more toward its tip: `curl`
            # degrees, all told, by its tip.
            d = Quaternion(side, -curl * ((i - 0.5) / STEPS) ** 1.5) @ out
            p = p + d * long / STEPS
            path.append(p.copy())
        tips.append((k, path))
    # Lashes that cling together: each clump's tips pulled toward its middle lash's tip.
    if clump > 1:
        for start in range(0, len(tips), clump):
            group = tips[start:start + clump]
            middle = group[len(group) // 2][1][-1]
            for _, path in group:
                for i in range(1, len(path)):
                    path[i] = path[i] + (middle - path[-1]) * m.get('pull', 0.5) * (i / (len(path) - 1)) ** 2
    for _, path in tips:
        before = len(verts)
        tube(path, m['thick'] * mm * rand.uniform(0.8, 1.15), verts, faces)
        roots.extend([path[0]] * (len(verts) - before))
    # The lash line: where the roots crowd together they read, from any distance, as one dark
    # line along the lid; a tube along it, thickest in the middle and to a point at each corner.
    if up > 0 and m.get('line', 0.0) > 0:
        for k in range(LINE):
            t0, t1 = 0.02 + 0.97 * k / LINE, 0.02 + 0.97 * (k + 1) / LINE
            a, b = along(lid, t0)[0], along(lid, t1)[0]
            a = a + ((a - eye).normalized() + FORWARD).normalized() * 0.0002
            b = b + ((b - eye).normalized() + FORWARD).normalized() * 0.0002
            r = lambda t: m['line'] * mm / 2 * max(0.15, math.sin(math.pi * min(1.0, t * 1.15)))
            before = len(verts)
            # One short tube a span, so each part takes the weights where it lies.
            ring_a, ring_b = len(verts), len(verts) + SIDES
            tube([a, b], 1.0, verts, faces)
            for i in range(SIDES):
                verts[ring_a + i] = a + (verts[ring_a + i] - a).normalized() * r(t0)
                verts[ring_b + i] = b + (verts[ring_b + i] - b).normalized() * r(t1)
            roots.extend([a] * SIDES + [b] * SIDES)
            faces.append(tuple(ring_b + i for i in range(SIDES)))
def made(lids, eye, m, seed):
    """One eye's set, the left: its points, faces and each point's root."""
    rand = random.Random(seed)
    upper, lower = lids
    verts, faces, roots = [], [], []
    row(upper, eye, int(m['count']), m['length'], m, rand, 1, roots, verts, faces)
    if m.get('lower', 0) > 0:
        row(lower, eye, int(m['lower']), m['low_length'], {**m, 'flare': m['flare'] * 0.5, 'clump': 0}, rand, -1, roots, verts, faces)
    return verts, faces, roots
def build(scene, rig):
    """Every set of the table, in the scene: the parts make.py takes, each a pair of eyes'
    lashes of the `head` folder (file `lash-<name>`), in the file's own lash look."""
    skin = bpy.data.objects['skin']
    eye = rig.matrix_world @ rig.data.bones['DEF-eye.L'].head_local
    with brow.fine(skin):
        lids = edges(*hairdo.trees(['skin', 'eye_l']))
    file_lash = bpy.data.objects['lash']
    look = file_lash.material_slots[0].material
    parts = []
    for k, (name, m) in enumerate(brow.designs('lash')):
        verts, faces, roots = made(lids, eye, m, 2000 + k)
        n = len(verts)
        verts = verts + [Vector((-v.x, v.y, v.z)) for v in verts]
        faces = faces + [tuple(n + i for i in reversed(f)) for f in faces]
        roots = roots + [Vector((-r.x, r.y, r.z)) for r in roots]
        mesh = bpy.data.meshes.new('lash_%s' % name.replace('-', '_'))
        mesh.from_pydata([tuple(v) for v in verts], [], faces)
        mesh.materials.append(look)
        mesh.polygons.foreach_set('use_smooth', [True] * len(faces))
        mesh.validate()
        mesh.update()
        thing = bpy.data.objects.new(mesh.name, mesh)
        scene.collection.objects.link(thing)
        brow.weighted(thing, roots, skin)
        thing['lash'] = name
        parts.append({'folder': 'head', 'file': 'lash-%s' % name, 'key': thing.name, 'level': '0', 'object': thing.name})
        print('lash %-14s %6d points %6d faces' % (name, len(verts), len(faces)))
    return parts
