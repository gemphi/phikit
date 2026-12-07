"""A sheath sliced (the look table's `fringe` and `slit` rows): a shell of her skin made by
sheath.py cut, before its beads are laid, into what the client's pictures of 4 December 2026
have - "we do have the shapes, it's a matter of slicing" - a hem hanging in strands of uneven
length (a beaded fringe), and a slit up a skirt. Faces are cut where they stand at rest; the
beads (stud.py) then land only on what is left, so they hang as strands too.

    fringe  sheath  from  wide  gap  shortest  longest
        below the height `from` the sheath hangs in strands, each `wide` round her (metres
        along her outline) with `gap` between, each ending between `shortest` and `longest`
        below `from` (a strand's own length, the same each time it is made).
    slit    sheath  across  top  half
        a slit up the sheath from its hem to the height `top`, its middle `across` from hers
        (+ her left), as wide as `half` either side at the hem and closing to nothing at the top.
    band    sheath  across  half
        the sheath kept only along two bands, `across` either side of her middle (metres) and
        `half` wide either way: a top's shoulder straps.
    vee     sheath  start  stop  narrow  wide
        a V cut down the sheath's front, straight-edged: from `start` up to `stop` (heights),
        its half-width `narrow` at the foot and `wide` at the top.
    trim    sheath  height
        the sheath cut level at a height, straight-edged.
    bare    sheath  from
        the sheath's back cut away above the height `from` (a halter's bare back, its low drape
        kept under it).
"""
import math

import bmesh

import table


def rows(look):
    return table.rows(look)


def length(strand, shortest, longest):
    """A strand's own length: between the two, the same each time, uneven from one to the next."""
    share = (math.sin(strand * 12.9898) * 43758.5453) % 1.0
    return shortest + (longest - shortest) * share


def cut(thing, keep):
    """The faces of a thing kept where `keep` says (at a face's middle, in the world at
    rest); the others cut away, and the points left on no face with them. How many went."""
    mesh = bmesh.new()
    mesh.from_mesh(thing.data)
    world = thing.matrix_world
    gone = [face for face in mesh.faces if not keep(world @ face.calc_center_median())]
    bmesh.ops.delete(mesh, geom=gone, context='FACES')
    loose = [v for v in mesh.verts if not v.link_faces]
    bmesh.ops.delete(mesh, geom=loose, context='VERTS')
    mesh.to_mesh(thing.data)
    mesh.free()
    thing.data.polygons.foreach_set('use_smooth', [True] * len(thing.data.polygons))
    thing.data.update()
    return len(gone)


def fine(thing, low, high, edge, passes=4):
    """A thing's faces between two heights split until none of their edges is longer than `edge`
    (each new point weighted between its two ends, so it bends as they do): a strand is cut
    out of faces narrower than itself, not out of the shell's own coarse ones. How many points
    it has now."""
    world = thing.matrix_world
    mesh = bmesh.new()
    mesh.from_mesh(thing.data)
    for _ in range(passes):
        long = [e for e in mesh.edges if any(low <= (world @ v.co).z <= high for v in e.verts) and e.calc_length() > edge]
        if not long:
            break
        bmesh.ops.subdivide_edges(mesh, edges=long, cuts=1, use_grid_fill=True)
    mesh.to_mesh(thing.data)
    mesh.free()
    thing.data.update()
    return len(thing.data.vertices)


def split(thing, planes):
    """A thing's faces split along planes (a point on each and the way it faces, in the world),
    nothing taken away: a cut then made at the faces' middles runs straight along them. The
    faces keep their shape (made fine instead, the shell's light came out in squares)."""
    from mathutils import Vector
    mesh = bmesh.new()
    mesh.from_mesh(thing.data)
    inverse = thing.matrix_world.inverted()
    for at, way in planes:
        geom = list(mesh.verts) + list(mesh.edges) + list(mesh.faces)
        bmesh.ops.bisect_plane(mesh, geom=geom, plane_co=inverse @ Vector(at), plane_no=(inverse.to_3x3() @ Vector(way)).normalized())
    mesh.to_mesh(thing.data)
    mesh.free()
    thing.data.update()


def fringed(thing, start, wide, gap, shortest, longest):
    """Below a height, a thing in strands round her: each face kept if it lies on a strand
    (not in a gap between two) and above that strand's own end."""
    fine(thing, -1e9, start + 0.01, gap)
    world = thing.matrix_world
    point = [world @ v.co for v in thing.data.vertices]
    middle = sum((p for p in point), point[0].copy() * 0) / max(len(point), 1)
    reach = sum(math.hypot(p.x - middle.x, p.y - middle.y) for p in point) / max(len(point), 1)
    pitch = wide + gap

    def keep(at):
        if at.z >= start:
            return True
        round_ = (math.atan2(at.y - middle.y, at.x - middle.x) + math.pi) * reach
        strand, into = divmod(round_, pitch)
        return into < wide and at.z >= start - length(int(strand), shortest, longest)
    return cut(thing, keep)


def slit(thing, across, top, half):
    """A slit up a thing from its hem to a height, before her: as wide as `half` either side
    of its middle at the hem, closing to nothing at `top`; its faces split along its two sides
    first, so its edges run straight (cut at the faces' middles alone, they stepped ring by
    ring)."""
    low = min((thing.matrix_world @ v.co).z for v in thing.data.vertices)
    split(thing, [((across + side * half, 0.0, low), (top - low, 0.0, side * half)) for side in (1, -1)])

    def keep(at):
        if at.z >= top or at.y > 0:  # only before her
            return True
        share = (top - at.z) / max(top - low, 1e-6)
        return abs(at.x - across) > half * share
    return cut(thing, keep)


def bare(thing, start):
    """A thing's back cut away above a height: what lies behind her (her back is +y)."""
    return cut(thing, lambda at: at.z < start or at.y < 0)


def banded(thing, across, half):
    """A thing kept only along two bands, `across` either side of her middle and `half` wide
    either way (a top's shoulder straps, running up her front, over her shoulder and down her
    back), its faces first split along the bands' edges so they run straight."""
    split(thing, [((side * (across + way * half), 0.0, 0.0), (1.0, 0.0, 0.0)) for side in (1, -1) for way in (1, -1)])
    return cut(thing, lambda at: abs(abs(at.x) - across) < half)


def veed(thing, start, stop, narrow, wide):
    """A V cut down a thing's front from `stop` to `start` (its half-width `wide` at the top,
    `narrow` at the foot), its faces split along the V's two sides and its foot first so its
    edges run straight: a sheath's own `open` cuts its coarse faces, and its edges came out
    torn."""
    rise, spread = stop - start, wide - narrow
    split(thing, [((side * narrow, 0.0, start), (side * rise, 0.0, -spread)) for side in (1, -1)] + [((0.0, 0.0, start), (0.0, 0.0, 1.0))])
    half = lambda z: narrow + spread * (z - start) / rise
    return cut(thing, lambda at: at.y > 0 or at.z < start or abs(at.x) > half(at.z))


def sashed(thing, start, stop, half):
    """A band of a thing kept across her, as seen before her from `start` to `stop` (x, z) and
    `half` either side, its faces split along its two edges first so they run straight: a sash
    from her shoulder to her hip (behind her it runs back up the same line, as a sash does)."""
    from mathutils import Vector
    way = Vector((stop[0] - start[0], 0.0, stop[1] - start[1])).normalized()
    across = Vector((-way.z, 0.0, way.x))
    split(thing, [((start[0] + side * half * across.x, 0.0, start[1] + side * half * across.z), tuple(across)) for side in (1, -1)])
    return cut(thing, lambda at: abs((at.x - start[0]) * across.x + (at.z - start[1]) * across.z) < half)


def trimmed(thing, height, way=1):
    """A thing cut level at a height, its faces split there first: whatever reached beyond it
    is gone - above it (`way` 1: the torn edge a sheath's bones' rule leaves under her arms;
    a `trim` row) or below it (`way` -1: a shell's torn foot; a `hem` row)."""
    split(thing, [((0.0, 0.0, height), (0.0, 0.0, 1.0))])
    return cut(thing, lambda at: (at.z - height) * way < 0)


def sliced(garment, look):
    """Every `slit` and `fringe` row of a look table done on the sheaths it names (a name to
    the thing, as sheath.build gives them), the slits first."""
    told = rows(look)
    for name, across, top, half in table.of(told, 'slit'):
        if name in garment:
            print('fringe: %s slit, %d faces cut' % (name, slit(garment[name], float(across), float(top), float(half))), flush=True)
    for name, across, half in table.of(told, 'band'):
        if name in garment:
            print('fringe: %s in two bands %s either side, %d faces cut' % (name, across, banded(garment[name], float(across), float(half))), flush=True)
    for name, start, stop, narrow, wide in table.of(told, 'vee'):
        if name in garment:
            print('fringe: %s cut in a V, %d faces cut' % (name, veed(garment[name], float(start), float(stop), float(narrow), float(wide))), flush=True)
    for name, high in table.of(told, 'trim'):
        if name in garment:
            print('fringe: %s trimmed level at %s, %d faces cut' % (name, high, trimmed(garment[name], float(high))), flush=True)
    for name, x0, z0, x1, z1, half in table.of(told, 'sash'):
        if name in garment:
            print('fringe: %s cut to a sash, %d faces cut' % (name, sashed(garment[name], (float(x0), float(z0)), (float(x1), float(z1)), float(half))), flush=True)
    for name, low in table.of(told, 'hem'):
        if name in garment:
            print('fringe: %s hemmed level at %s, %d faces cut' % (name, low, trimmed(garment[name], float(low), -1)), flush=True)
    for name, start in table.of(told, 'bare'):
        if name in garment:
            print('fringe: %s bare-backed above %s, %d faces cut' % (name, start, bare(garment[name], float(start))), flush=True)
    for name, start, wide, gap, shortest, longest in table.of(told, 'fringe'):
        if name in garment:
            went = fringed(garment[name], float(start), float(wide), float(gap), float(shortest), float(longest))
            print('fringe: %s in strands below %s, %d faces cut' % (name, start, went), flush=True)
