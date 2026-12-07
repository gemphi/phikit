"""The Lizzy Chiz handbags (`data/character/bag-chiz.tsv`): each a rigid prop made at rest -
a body, an optional fold-over flap, a strap or handle, a surface motif and a clasp - built
once at the origin and set, like one of prop.py's props, riding a hand bone for the worn shot.
Geometry only: nothing here makes a material; the shared palette passed in as `looks` resolves
each body/flap/chain/motif/clasp/trim look token to a material slot at build time, exactly as
prop.build hangs its parts' looks on material slots.

Three entry points, the way rope.py/pin.py/prop.py read, make and wear their own tables:

    designs()                     the table parsed, name -> design dict (one per bag)
    built(scene, name, d, looks)  one bag made at the origin (geometry), its object
    worn_on(scene, name, d, looks, rig)  that bag riding the character's hand bone

The body silhouette chooses its house helper, reusing the cores without duplicating any
primitive:

    vanity              prop.turned      a round pearl case turned on its upright
    heart / mini-heart  lobe_shape.cut   a plate cut to a heart run, given its body depth
    crescent            lobe_shape.crescent  a horned crescent body
    flap/tote/clutch/scalloped-square  pal_tack.box  a box body (scalloped rim, see measures)

the fold is a `flap` row quilted with pal_tack.tube ribs; the strap/handle a `chain` row
(pal_tack.tube woven/plain, or a strand.bead ball strand); the surface motif a `motif` row
(a flower of lobe_shape.ball petals, a lobe_shape.crescent/cut charm, or a pal_tack.ribbon
wave); the clasp a `clasp` row (a prop.turned knob, two lobe_shape.ball kiss-lock balls, or a
low disc stud).

The heart run the house's phi-outline shape set does not carry is supplied here as a run and
realised through lobe_shape.cut's own plate construction (the same hook-patch way wear.dressed
lends sheath.build its shapes), so no table or module file is touched.

    python -I bag.py              print the designs parsed (no bpy needed for the parse)
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import table


# --- the table, parsed (no bpy: a pure read of bag-chiz.tsv) ---------------------------------

def _kv(cell):
    """One measures cell, `key=value` space-separated, as a dict: numbers as floats, the rest
    (a look token) left as text."""
    out = {}
    for token in cell.split():
        if '=' not in token:
            continue
        key, value = token.split('=', 1)
        try:
            out[key] = float(value)
        except ValueError:
            out[key] = value
    return out


def designs():
    """The table's bags: name to its design - the body (shape, look, trim, measures) and the
    optional flap, chains, motifs and clasp rows that carry its name."""
    rows = table.rows('bag-chiz')
    out = {}
    for name, shape, look, trim, measures in table.of(rows, 'bag'):
        out[name] = {'name': name, 'shape': shape, 'look': look, 'trim': trim,
                     'measures': _kv(measures), 'flap': None, 'chain': [], 'motif': [], 'clasp': None}
    for row in table.of(rows, 'flap'):
        name, drop, quilt = row[0], row[1], row[2]
        out[name]['flap'] = {'drop': float(drop), 'quilt': int(float(quilt)),
                             'look': row[3] if len(row) > 3 and row[3] else None}
    for row in table.of(rows, 'chain'):
        name, kind, radius = row[0], row[1], row[2]
        out[name]['chain'].append({'kind': kind, 'radius': float(radius),
                                   'look': row[3] if len(row) > 3 and row[3] else None})
    for row in table.of(rows, 'motif'):
        name, kind, measures = row[0], row[1], row[2]
        kv = _kv(measures)
        out[name]['motif'].append({'kind': kind, 'count': int(kv.get('count', 1)),
                                   'size': float(kv.get('size', 0.01)), 'look': kv.get('look')})
    for row in table.of(rows, 'clasp'):
        name, kind = row[0], row[1]
        out[name]['clasp'] = {'kind': kind, 'look': row[2] if len(row) > 2 and row[2] else None}
    return out


# --- the heart run the phi-outline shape set does not carry ----------------------------------

def _heart_run(steps=72):
    """A heart's closed outline as a house-shape run: (x, z) points, its top at 0, 1 tall, its
    middle at x 0, its point down (the classic 16 sin^3 / 13 cos - ... curve, normalised)."""
    points = []
    for k in range(steps):
        t = 2 * math.pi * k / steps
        x = 16 * math.sin(t) ** 3
        z = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        points.append((x, z))
    high = max(z for _, z in points)
    tall = high - min(z for _, z in points)
    return tuple((x / tall, (z - high) / tall) for x, z in points)


def _ensure_heart():
    """Lend lobe_shape.cut a heart run under the keys `heart`/`mini-heart`, by wrapping its
    house() shape reader (idempotent; every other key still read from phi-outline.tsv). The
    same runtime hook-patch way wear.dressed lends sheath.build its garment shapes."""
    import lobe_shape
    if getattr(lobe_shape, '_bag_heart_installed', False):
        return
    original, run = lobe_shape.house, _heart_run()

    def house(key):
        if key in ('heart', 'mini-heart'):
            return (run,)
        return original(key)

    lobe_shape.house = house
    lobe_shape._bag_heart_installed = True


# --- gathering geometry from the three house data models into one mesh -----------------------

def _acc():
    return {'verts': [], 'faces': [], 'look': [], 'flat': []}


def _take_made(acc, made):
    """A lobe_shape Made (its own look token and flat flag per face) folded into the bag."""
    base = len(acc['verts'])
    acc['verts'].extend(made.verts)
    for face, look, flat in zip(made.faces, made.look, made.flat):
        acc['faces'].append(tuple(base + i for i in face))
        acc['look'].append(look)
        acc['flat'].append(flat)


def _take_raw(acc, points, faces, look, flat=False):
    """A plain (points, faces) part - prop.turned's - folded in under one look token."""
    base = len(acc['verts'])
    acc['verts'].extend(points)
    for face in faces:
        acc['faces'].append(tuple(base + i for i in face))
        acc['look'].append(look)
        acc['flat'].append(flat)


def _take_bmesh(acc, look, flat, build):
    """A pal_tack primitive, built into a throwaway bmesh by `build(held)`, folded in under one
    look token (so box/tube/ribbon/star are reused untouched)."""
    import bmesh
    from mathutils import Vector
    held = bmesh.new()
    build(held)
    held.verts.index_update()
    base = len(acc['verts'])
    acc['verts'].extend(Vector(vert.co) for vert in held.verts)
    for face in held.faces:
        acc['faces'].append(tuple(base + vert.index for vert in face.verts))
        acc['look'].append(look)
        acc['flat'].append(flat)
    held.free()


def _finish(scene, name, acc, looks):
    """The gathered geometry as one object in the scene; its look tokens become its material
    slots, each resolved through the shared palette `looks` (an absent token leaves an empty
    slot, as prop.build leaves one). The object carries its tokens in order on `['look']`."""
    import bpy
    tokens = sorted(set(acc['look']))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in acc['verts']], [], acc['faces'])
    for token in tokens:
        mesh.materials.append((looks or {}).get(token))
    mesh.polygons.foreach_set('material_index', [tokens.index(look) for look in acc['look']])
    mesh.polygons.foreach_set('use_smooth', [not flat for flat in acc['flat']])
    mesh.update()
    thing = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(thing)
    thing['look'] = tokens
    return thing


# --- a turned part, watertight (prop.turned's lathe sealed at its poles) ----------------------

def _turned_solid(outline, deep, eps=1e-6):
    """A part turned about its upright (z), like prop.turned, but a watertight solid. prop.turned
    lathes the outline into bands of faces but leaves the two end rings open, and where an
    outline end sits on the axis (radius ~ 0) it makes ROUND coincident points with zero-length
    pole-seam edges that read as boundary (the open edges bag-chiz-02/-03/-05's turned body and
    twist clasp report). Here an on-axis outline end is one apex vertex joined to its neighbour
    ring by a triangle fan (no coincident pole seam), and an end ring that stands off the axis
    is capped by a fan to its centre - so both ends are sealed. Returns (points, faces)."""
    from mathutils import Vector
    import prop
    ROUND = prop.ROUND
    points, rings = [], []
    for out, up in outline:
        if abs(out) < eps:
            rings.append([len(points)])
            points.append(Vector((0.0, 0.0, up)))
        else:
            base = len(points)
            for k in range(ROUND):
                a = k * 2 * math.pi / ROUND
                points.append(Vector((out * math.cos(a), out * deep * math.sin(a), up)))
            rings.append([base + k for k in range(ROUND)])
    faces = []
    for lower, upper in zip(rings, rings[1:]):
        if len(lower) == 1 and len(upper) == 1:
            continue
        if len(lower) == 1:
            apex = lower[0]
            faces += [(apex, upper[k], upper[(k + 1) % ROUND]) for k in range(ROUND)]
        elif len(upper) == 1:
            apex = upper[0]
            faces += [(lower[(k + 1) % ROUND], lower[k], apex) for k in range(ROUND)]
        else:
            faces += [(lower[k], lower[(k + 1) % ROUND], upper[(k + 1) % ROUND], upper[k]) for k in range(ROUND)]
    for ring, out in ((rings[0], True), (rings[-1], False)):
        if len(ring) == ROUND:
            mid, centre = Vector((0.0, 0.0, 0.0)), len(points)
            for i in ring:
                mid = mid + points[i]
            points.append(mid / ROUND)
            order = (lambda k: (centre, ring[(k + 1) % ROUND], ring[k])) if out else (lambda k: (centre, ring[k], ring[(k + 1) % ROUND]))
            faces += [order(k) for k in range(ROUND)]
    return points, faces


# --- the body silhouettes --------------------------------------------------------------------

def _body(acc, shape, wide, tall, deep, measures, body, trim):
    from mathutils import Vector
    import pal_tack
    import lobe_shape
    from lobe_shape import Made
    if shape == 'vanity':
        # A round case turned on its upright: a rounded profile of radius `wide`, height `tall`,
        # its depth-to-width `deep`. Sealed at its poles (_turned_solid) so the case is a
        # watertight solid, not prop.turned's open-ended lathe.
        steps = 24
        outline = [(wide * math.sin(math.pi * k / steps), -tall / 2 * math.cos(math.pi * k / steps)) for k in range(steps + 1)]
        points, faces = _turned_solid(outline, deep)
        _take_raw(acc, points, faces, body)
    elif shape in ('heart', 'mini-heart'):
        _ensure_heart()
        made = Made(trim)
        before = len(made.verts)
        lobe_shape.cut(made, Vector((0.0, 0.0, tall)), 'heart', 2 * tall, body)
        half = max((2 * tall) * 0.035, lobe_shape.WIRE * 2)  # cut's own thin plate depth
        grow = deep / half
        for vert in made.verts[before:]:
            vert.y *= grow  # the heart run, given the body's depth
        _take_made(acc, made)
    elif shape == 'crescent':
        made = Made(trim)
        lobe_shape.crescent(made, Vector((0.0, 0.0, tall)), wide, 0, max(wide * 0.04, 0.002), body, body)
        _take_made(acc, made)
    else:  # flap / tote / clutch / scalloped-square: a box body
        _take_bmesh(acc, body, False, lambda held: pal_tack.box(held, Vector((0.0, 0.0, 0.0)), (wide, deep, tall), 0))
        scallop = int(measures.get('scallop', 0))
        if scallop:
            # A scalloped rim: round beads along the body's top front edge.
            made, radius = Made(trim), wide / scallop
            for k in range(scallop):
                x = -wide + 2 * wide * (k + 0.5) / scallop
                lobe_shape.ball(made, Vector((x, -deep, tall)), radius, trim, squash=(1.0, 1.0, 0.6), rows=8, cols=12)
            _take_made(acc, made)


# --- the fold-over flap and its quilting -----------------------------------------------------

def _clipped(origin, way, xlo, xhi, zlo, zhi):
    """How far a line (origin + t*way, in x and z) runs inside a rectangle: (tmin, tmax), or
    None where it misses it."""
    low, high = -1e9, 1e9
    for lo, hi, start, step in ((xlo, xhi, origin[0], way[0]), (zlo, zhi, origin[1], way[1])):
        if abs(step) < 1e-12:
            if start < lo or start > hi:
                return None
            continue
        a, b = (lo - start) / step, (hi - start) / step
        low, high = max(low, min(a, b)), min(high, max(a, b))
    return (low, high) if low < high else None


def _flap(acc, flap, wide, tall, deep, body, trim):
    from mathutils import Vector
    import pal_tack
    drop, quilt = flap['drop'], flap['quilt']
    look = flap['look'] or body
    thick = min(deep * 0.25, 0.004)
    front = -(deep + thick)  # just in front of the body's front face
    _take_bmesh(acc, look, False,
                lambda held: pal_tack.box(held, Vector((0.0, front + thick / 2, tall - drop / 2)), (wide, thick / 2, drop / 2), 0))
    if quilt:
        rib, reach = min(thick * 0.5, 0.0012), wide + drop / 2
        xlo, xhi, zlo, zhi = -wide, wide, tall - drop, tall
        for angle in (45.0, 135.0):  # two families of parallel diagonals make the diamonds
            way = (math.cos(math.radians(angle)), math.sin(math.radians(angle)))
            perp = (-way[1], way[0])
            for k in range(quilt):
                off = (-1 + 2 * (k + 0.5) / quilt) * reach
                origin = (perp[0] * off, (tall - drop / 2) + perp[1] * off)
                span = _clipped(origin, way, xlo, xhi, zlo, zhi)
                if not span or span[1] - span[0] < 1e-4:
                    continue
                a = Vector((origin[0] + way[0] * span[0], front, origin[1] + way[1] * span[0]))
                b = Vector((origin[0] + way[0] * span[1], front, origin[1] + way[1] * span[1]))
                _take_bmesh(acc, trim, False, lambda held, a=a, b=b: pal_tack.tube(held, [a, b], rib, 0, 6))


# --- the strap or handle ---------------------------------------------------------------------

def _chain(acc, chain, wide, tall, trim):
    from mathutils import Vector
    import pal_tack
    import strand
    from lobe_shape import Made
    rise = max(tall * 0.9, wide * 0.4)
    path = [Vector((-wide * 0.8, 0.0, tall)), Vector((-wide * 0.4, 0.0, tall + rise)),
            Vector((0.0, 0.0, tall + rise * 1.1)), Vector((wide * 0.4, 0.0, tall + rise)),
            Vector((wide * 0.8, 0.0, tall))]
    for one in chain:
        look, radius = one['look'] or trim, one['radius']
        if one['kind'] in ('woven', 'plain'):
            _take_bmesh(acc, look, False, lambda held: pal_tack.tube(held, path, radius, 0, 8))
            if one['kind'] == 'woven':  # a second run alongside reads as a woven chain
                beside = [p + Vector((0.0, radius * 1.6, 0.0)) for p in path]
                _take_bmesh(acc, look, False, lambda held: pal_tack.tube(held, beside, radius, 0, 8))
        elif one['kind'] == 'ball':
            made = Made(look)
            strand.strung(made, path, lambda point: Vector((0.0, 0.0, 1.0)), ['ball:%s:%g' % (look, radius)], closed=False)
            _take_made(acc, made)


# --- the surface motif -----------------------------------------------------------------------

def _wave(held, path, size):
    """A wavy ribbon laid on the body (bag-chiz-08's clutch motif): pal_tack.ribbon reused
    untouched, then its two open end rings capped so the wave is a closed solid strip rather
    than an open-ended strap (the 8 boundary edges each ribbon reports). Both caps are the
    ribbon's own width x thickness rectangle, so neither is a zero-area face."""
    import pal_tack
    rings = pal_tack.ribbon(held, path, size * 0.6, size * 0.2, 0)
    held.faces.new(tuple(reversed(rings[0]))).material_index = 0
    held.faces.new(tuple(rings[-1])).material_index = 0
    return rings


def _motif(acc, motif, wide, deep, body, trim):
    from mathutils import Vector
    import pal_tack
    import lobe_shape
    from lobe_shape import Made
    for one in motif:
        kind, count, size = one['kind'], one['count'], one['size']
        look = one['look'] or body
        front = -(deep + size * 0.3)
        xs = [(-1 + 2 * (k + 0.5) / count) * wide * 0.6 for k in range(count)] if count > 1 else [0.0]
        for x in xs:
            if kind == 'floral':
                made = Made(trim)
                lobe_shape.ball(made, Vector((x, front, 0.0)), size * 0.45, look, rows=8, cols=12)
                for j in range(5):
                    a = 2 * math.pi * j / 5
                    lobe_shape.ball(made, Vector((x + math.cos(a) * size * 0.7, front, math.sin(a) * size * 0.7)), size * 0.4, look, rows=8, cols=12)
                _take_made(acc, made)
            elif kind == 'crescent':
                made = Made(trim)
                lobe_shape.crescent(made, Vector((x, front, size)), size, 0, size * 0.2, look, look)
                _take_made(acc, made)
            elif kind == 'heart':
                _ensure_heart()
                made = Made(trim)
                before = len(made.verts)
                lobe_shape.cut(made, Vector((x, front, size)), 'heart', 2 * size, look)
                half = max((2 * size) * 0.035, lobe_shape.WIRE * 2)
                grow = (size * 0.3) / half
                for vert in made.verts[before:]:
                    vert.y = front + (vert.y - front) * grow
                _take_made(acc, made)
            elif kind == 'wave':
                path = [Vector((-wide * 0.7 + 1.4 * wide * t / 20, front, size * math.sin(2 * math.pi * 1.5 * t / 20))) for t in range(21)]
                _take_bmesh(acc, look, False, lambda held, path=path: _wave(held, path, size))


# --- the clasp at the top seam ---------------------------------------------------------------

def _clasp(acc, clasp, wide, tall, trim):
    from mathutils import Vector
    import lobe_shape
    from lobe_shape import Made
    kind, look = clasp['kind'], clasp['look'] or trim
    seam = Vector((0.0, 0.0, tall))
    if kind == 'twist':
        radius, steps = min(wide, tall) * 0.14, 10
        outline = [(radius * math.sin(math.pi * k / steps), -radius * math.cos(math.pi * k / steps)) for k in range(steps + 1)]
        points, faces = _turned_solid(outline, 0.9)  # a sealed knob, not prop.turned's open lathe
        _take_raw(acc, [p + seam + Vector((0.0, 0.0, radius)) for p in points], faces, look)
    elif kind == 'kiss':
        made, radius = Made(look), min(wide, tall) * 0.08
        lobe_shape.ball(made, seam + Vector((-radius, 0.0, 0.0)), radius, look, rows=10, cols=14)
        lobe_shape.ball(made, seam + Vector((radius, 0.0, 0.0)), radius, look, rows=10, cols=14)
        _take_made(acc, made)
    elif kind == 'magnet':
        made, radius = Made(look), min(wide, tall) * 0.10
        lobe_shape.ball(made, seam, radius, look, squash=(1.0, 1.0, 0.35), rows=8, cols=14)
        _take_made(acc, made)


# --- one bag, at the origin ------------------------------------------------------------------

def built(scene, name, design, looks=None):
    """One bag of the table, made at the origin as a rigid prop (geometry only). `design` one
    of designs()'s dicts; `looks` the shared palette (look token -> material), an absent token
    left an empty slot. Returns the bag object; its material slots are its look tokens, in the
    order of `object['look']`."""
    acc = _acc()
    measures = design['measures']
    wide = measures.get('wide', 0.05)
    tall = measures.get('tall', 0.05)
    deep = measures.get('deep', 0.02)
    body, trim = design['look'], design['trim']
    _body(acc, design['shape'], wide, tall, deep, measures, body, trim)
    if design['flap']:
        _flap(acc, design['flap'], wide, tall, deep, body, trim)
    if design['chain']:
        _chain(acc, design['chain'], wide, tall, trim)
    if design['motif']:
        _motif(acc, design['motif'], wide, deep, body, trim)
    if design['clasp']:
        _clasp(acc, design['clasp'], wide, tall, trim)
    return _finish(scene, name, acc, looks)


# --- the bag worn, riding a hand bone --------------------------------------------------------

def worn_on(scene, name, design, looks, rig, bone='DEF-hand.L', offset=None, turn=(0.0, 0.0, 0.0)):
    """The bag made and set riding the character's hand bone, the way prop.build grips a prop:
    the bag's rest geometry is placed in the bone's rest frame and bound to it by a vertex
    group and an armature modifier, so it follows the posed hand. `offset` where it hangs from
    the bone (its handle top to the bone by default); `turn` degrees about x, y, z. Returns the
    bag object."""
    from mathutils import Euler, Matrix, Vector
    thing = built(scene, name, design, looks)
    measures = design['measures']
    tall = measures.get('tall', 0.05)
    rise = max(tall * 0.9, measures.get('wide', 0.05) * 0.4)
    offset = Vector(offset) if offset is not None else Vector((0.0, 0.0, -(tall + rise)))  # handle top to the bone
    rest = rig.data.bones[bone].matrix_local
    place = rest @ Matrix.Translation(offset) @ Euler(tuple(math.radians(a) for a in turn)).to_matrix().to_4x4()
    for vert in thing.data.vertices:
        vert.co = place @ vert.co
    thing.data.update()
    thing.vertex_groups.new(name=bone).add(list(range(len(thing.data.vertices))), 1.0, 'REPLACE')
    thing.modifiers.new('rig', 'ARMATURE').object = rig
    return thing


if __name__ == '__main__':
    found = designs()
    print('bag: %d designs' % len(found))
    for name, design in found.items():
        print('  %-14s %-16s look=%-8s trim=%-6s flap=%s chain=%s motif=%s clasp=%s' % (
            name, design['shape'], design['look'], design['trim'],
            bool(design['flap']), [c['kind'] for c in design['chain']],
            [m['kind'] for m in design['motif']], design['clasp']['kind'] if design['clasp'] else None))
