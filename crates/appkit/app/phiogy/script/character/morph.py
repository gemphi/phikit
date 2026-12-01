"""One face made of another: `data/character/control.tsv`'s controls move the bones of the face,
and each mesh follows by its own weights, as it would if the rig were posed. The result is
kept on the mesh as a shape key named after the character, beside the original."""
import fnmatch
import math
import re

from mathutils import Matrix, Vector

import face
import table

ALONG = {'wide': 0, 'deep': 1, 'high': 2}


def side(name):
    """A bone's side: 1 the left, -1 the right, 0 the middle."""
    found = re.search(r'\.([LR])(\.|$)', name)
    return {'L': 1, 'R': -1}[found.group(1)] if found else 0


def about(mark, name, s):
    """The landmark a control works about, for a bone of that side: the left's as written, the right's its twin, the middle's on the middle."""
    if name in ('middle', '-'):
        return Vector((0.0, 0.0, 0.0))
    p = face.point(mark, name)
    if not s:
        return p.copy()  # a bone of no side (a hair chain) works about the landmark as it is
    return Vector((p.x * s, p.y, p.z))


def change(does, along, value, centre, s):
    """What one control does to a bone of a side, as a matrix."""
    there, back = Matrix.Translation(centre), Matrix.Translation(-centre)
    match does:
        case 'scale':
            factor = [1.0, 1.0, 1.0]
            for word in along.split():
                factor[ALONG[word]] = value
            return there @ Matrix.Diagonal((*factor, 1.0)) @ back
        case 'turn' if along == 'down':
            return there @ Matrix.Rotation(math.radians(value), 4, 'X') @ back
        case 'turn':
            return there @ Matrix.Rotation(-math.radians(value) * s, 4, 'Y') @ back
        case 'swing':
            # In the face's plane, the same way for any side: a hair chain swung about its root.
            return there @ Matrix.Rotation(math.radians(value), 4, 'Y') @ back
        case 'move':
            way = {'apart': Vector((s, 0, 0)), 'up': Vector((0, 0, 1)), 'out': Vector((0, -1, 0))}[along]
            return Matrix.Translation(way * value / 1000)
    raise ValueError(does)


def shaped(base, value):
    """A face's bones moved: each bone's matrix, and its landmarks where they now stand.
    `base` the original's landmarks, `value` the character's figure for each control it sets."""
    mark, moved = dict(base), {}
    bone = sorted({name.split(':')[0] for name in base})
    for key, does, along, centre, pattern in table.of(table.rows('control'), 'control'):
        if key not in value:
            continue
        for name in bone:
            if not any(fnmatch.fnmatchcase(name, p) for p in pattern.split()):
                continue
            s = side(name)
            m = change(does, along, value[key], about(mark, centre, s), s)
            moved[name] = m @ moved.get(name, Matrix.Identity(4))
            for end in (':head', ':tail'):
                mark[name + end] = m @ mark[name + end]
    return moved, mark


# The face's width, height by height (`profile` rows of control.tsv): each a control and the
# height it sets the width at; between them the factor runs straight, beyond the first and the
# last it eases back to 1 within 30 mm. Only the outline moves: a point's share of the factor
# is its weight on bones that are no feature's (the rigger's own split of the face).
FEATURE = ('lid', 'eye', 'lip', 'nose', 'brow', 'teeth', 'tongue', 'ear')
_profile = []


def profile_rows():
    """The profile's controls and heights, lowest first; read once."""
    if not _profile:
        _profile.extend(sorted(((float(z), key) for key, z in table.of(table.rows('control'), 'profile'))))
    return _profile


def width(z, values):
    """The width factor at a height."""
    rows = profile_rows()
    if not rows or not any(key in values for _, key in rows):
        return 1.0
    at = [(h, values.get(key, 1.0)) for h, key in rows]
    if z <= at[0][0]:
        return 1.0 + (at[0][1] - 1.0) * max(0.0, 1.0 - (at[0][0] - z) / 0.03)
    if z >= at[-1][0]:
        return 1.0 + (at[-1][1] - 1.0) * max(0.0, 1.0 - (z - at[-1][0]) / 0.03)
    for (h0, f0), (h1, f1) in zip(at, at[1:]):
        if h0 <= z <= h1:
            return f0 + (f1 - f0) * (z - h0) / (h1 - h0)
    return 1.0


def outline_share(held):
    """How much of a point is outline, not feature, by its weights (a dict or pairs)."""
    pairs = held.items() if isinstance(held, dict) else held
    pairs = list(pairs)
    total = sum(w for _, w in pairs)
    if not total:
        return 1.0
    return max(0.0, 1.0 - sum(w for b, w in pairs if b.startswith(FEATURE)) / total)


def widened(point, held, values):
    """A point (in the world) with the face's width profile put on it."""
    share = outline_share(held)
    if not share:
        return point
    f = width(point.z, values)
    out = point.copy()
    out.x *= 1.0 + (f - 1.0) * share
    return out


# The upper lip's bow (Cupid's bow): the rig has a bone only at the lip's middle and halfway
# to the corner, so the M of two peaks and a dip between is made on the skin itself, along
# the modeller's lip border (the seam loop): `lip.bow.peak` raises the border at the two peaks
# (mm), `lip.bow.dip` lowers it at the middle (mm), `lip.bow.at` is how far out the peaks are
# (mm). A point moves by how near it is to the border, nothing below the mouth line.
_lip = {}


def lip_border(skin):
    """The upper lip's border at rest, by distance from the middle ((|x|, z) pairs, sorted), and
    the mouth line's height (the corners'), from the seam loop round the lips; read once."""
    if 'upper' not in _lip:
        world = skin.matrix_world
        loop = {v for e in skin.data.edges if e.use_seam for v in e.vertices}
        ring = [world @ skin.data.vertices[v].co for v in loop]
        corner = sum(p.z for p in sorted(ring, key=lambda p: -abs(p.x))[:2]) / 2
        upper = sorted((abs(p.x), p.z) for p in ring if p.z > corner + 0.0005)
        _lip.update(upper=upper, line=corner, corner=max(abs(p.x) for p in ring))
    return _lip


def bowed(rest, point, values):
    """A point with the lip's bow put on it, judged by where it stood at rest."""
    peak, dip = values.get('lip.bow.peak', 0.0), values.get('lip.bow.dip', 0.0)
    if (not peak and not dip) or 'upper' not in _lip or abs(rest.x) > _lip['corner'] + 0.002:
        return point
    upper, line = _lip['upper'], _lip['line']
    xs = [x for x, _ in upper]
    border = upper[0][1] if abs(rest.x) <= xs[0] else upper[-1][1] if abs(rest.x) >= xs[-1] else next(
        z0 + (z1 - z0) * (abs(rest.x) - x0) / (x1 - x0) for (x0, z0), (x1, z1) in zip(upper, upper[1:]) if x0 <= abs(rest.x) <= x1)
    if rest.z <= line:
        return point
    ease = lambda a, b, v: 0.0 if v <= a else 1.0 if v >= b else ((v - a) / (b - a)) ** 2 * (3 - 2 * (v - a) / (b - a))
    near = ease(line, border, rest.z) if rest.z <= border else 1.0 - ease(border, border + 0.004, rest.z)
    if not near:
        return point
    at = values.get('lip.bow.at', 8.5) / 1000
    bell = lambda d, w: math.exp(-(d / w) ** 2)
    out = point.copy()
    out.z += near * (peak * bell(abs(rest.x) - at, 0.0035) - dip * bell(rest.x, 0.003)) / 1000
    return out


def lengthened(point, factor, scalp=1.70):
    """A hanging hair point pulled nearer the scalp or let out further, by a factor of how far
    it already hangs: the side strands and the tail have no bone of their own to scale (unlike
    the front framing piece's hair.r.long/hair.l.long), so a hairstyle's own length never
    reached them before - only how far down from the scalp a point sits changes, never its
    side-to-side spread, so a long style stays as wide as a short one, just longer. Only what
    hangs below the scalp line moves: the crown stands above it, and a short style once pulled
    the crown down into the head, so the scalp showed bare through the top (1 December 2026)."""
    if factor == 1.0 or point.z >= scalp:
        return point
    out = point.copy()
    out.z = scalp - (scalp - point.z) * factor
    return out


def waved(point, amplitude, frequency):
    """A hair point (in the world) rippled side to side, a real wave along its strand - not a
    texture painted over flat hair: `amplitude` how far it swings (mm), `frequency` how many
    ripples down its length (per metre); eased out near the scalp so the wave grows out of the
    hair rather than kinking it at the root."""
    if not amplitude:
        return point
    grow = max(0.0, min(1.0, (1.56 - point.z) / 0.12))
    out = point.copy()
    out.x += grow * amplitude * math.sin(point.z * frequency) / 1000
    return out


# The lashes share the lid's own bones (there is no bone of their own to scale without also
# scaling the eye's opening), so `lash.long`/`lash.curl` are put on them directly, the lip's
# bow and the hair's wave: `lash_frame` reads how far they already reach at rest, once.
_lash = {}


def lash_frame(lash):
    """The lashes' own reach at rest (in the world): the lid's own edge (nearest, `root`) and
    the lash tips' furthest point out (`front`), so a point's own place between them says how
    much of a stretch or a curl to give it."""
    if 'front' not in _lash:
        world = lash.matrix_world
        ys = [(world @ v.co).y for v in lash.data.vertices]
        _lash.update(root=max(ys), front=min(ys))
    return _lash


def lashed(point, length, curl):
    """A lash point pulled further from the lid (`length`, mm) and curled up (`curl`, degrees),
    by how far it already reaches out past the lid - nothing moves at the root."""
    if (not length and not curl) or 'front' not in _lash or _lash['root'] <= _lash['front']:
        return point
    stick = max(0.0, min(1.0, (_lash['root'] - point.y) / (_lash['root'] - _lash['front'])))
    out = point.copy()
    out.y -= stick * length / 1000
    out.z += stick * math.sin(math.radians(curl)) * 0.006
    return out


def clear_of_eyes(skin, eyes, name, margin=0.0008):
    """Lids slide over the eyeball; they never pass into it. After a character's face is
    keyed, every point of its skin shape that has gone inside an eyeball (the iris bulges in
    front of the ball) is pushed back out to `margin` off the eye's surface, along that
    surface's normal. Returns how many points moved."""
    from mathutils.bvhtree import BVHTree
    key = skin.data.shape_keys.key_blocks.get(name) if skin.data.shape_keys else None
    if key is None:
        return 0
    world, back = skin.matrix_world, skin.matrix_world.inverted()
    moved = 0
    for eye in eyes:
        block = eye.data.shape_keys.key_blocks.get(name) if eye.data.shape_keys else None
        points = [eye.matrix_world @ (block.data[v.index].co if block else v.co) for v in eye.data.vertices]
        tree = BVHTree.FromPolygons(points, [list(f.vertices) for f in eye.data.polygons])
        low = Vector([min(p[i] for p in points) for i in range(3)])
        high = Vector([max(p[i] for p in points) for i in range(3)])
        centre, reach = (low + high) / 2, (high - low).length / 2 + 0.004
        for index, point in enumerate(key.data):
            at = world @ point.co
            if (at - centre).length > reach:
                continue
            hit, normal, _, _ = tree.find_nearest(at)
            if hit is None:
                continue
            if normal.dot(hit - centre) < 0:
                normal = -normal
            depth = (at - hit).dot(normal)
            if depth < margin:
                point.co = back @ (hit + normal * margin)
                moved += 1
    return moved


def keyed(part, name, moved, values=None):
    """Keep a part's shape under those bones as a shape key of that name; say how far its furthest point went.
    A hair part also takes its own hairstyle's wave (`waved`): the bulk of the hair (every
    piece but the front framing strand) hangs on no bone at all, so it would otherwise never
    move - it keeps its own vertex as the start instead of being skipped."""
    if part.data.shape_keys is None:
        part.shape_key_add(name='Basis', from_mix=False)
    key = part.shape_key_add(name=name, from_mix=False)
    group = {g.index: g.name.removeprefix('DEF-') for g in part.vertex_groups if g.name.startswith('DEF-')}
    is_hair = part.get('folder') == 'hair'
    # A style built in code (hairdo.py) is made to its own length and curl, so the file's
    # length and wave are not put on it again; its weightless points widen with the face as
    # an outline does, so what lies on the cap stays on it.
    built = bool(part.get('hairdo'))
    # The bones moved in the world; a part's points are in its own space.
    world = part.matrix_world
    moved = {bone: world.inverted() @ m @ world for bone, m in moved.items()}
    furthest = 0.0
    for vertex in part.data.vertices:
        held = [(group[g.group], g.weight) for g in vertex.groups if g.group in group and g.weight > 0]
        total = sum(w for _, w in held)
        if not total and not is_hair:
            continue
        at = vertex.co.copy()
        if total:
            at = Vector((0.0, 0.0, 0.0))
            for b, w in held:
                at += (moved[b] @ vertex.co if b in moved else vertex.co) * (w / total)
        if values:
            at = widened(world @ at, held, values) if total or built else world @ at
            if part.name == 'skin':
                at = bowed(world @ vertex.co, at, values)
            if is_hair and not built and part.name != 'strand_front':
                # Every hair part is weighted to some bone - strand_front to its own
                # hairstrand chain (hair.r.long/hair.l.long already scale it there), the rest
                # rigidly to the head or brow bones, which no control ever moves, so only the
                # front piece's own length ever reached before. Only the rest needs this.
                at = lengthened(at, values.get('hair.side.long', 1.0))
            if is_hair and not built:
                at = waved(at, values.get('hair.wave', 0.0), values.get('hair.wave.freq', 16.0))
            if part.name == 'lash':
                at = lashed(at, values.get('lash.long', 0.0), values.get('lash.curl', 0.0))
            at = world.inverted() @ at
        if (at - vertex.co).length < 1e-9:
            continue
        furthest = max(furthest, (at - vertex.co).length)
        key.data[vertex.index].co = at
    return furthest
