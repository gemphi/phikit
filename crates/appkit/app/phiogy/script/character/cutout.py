"""A garment cut to an outline (a look table's `shape` rows): a shell of her skin (sheath.py)
or a wrap (wrap.py) kept only inside an outline drawn on her as she stands at rest, seen from
before her - a kerchief top hung from her neck, a sash from a shoulder to the other hip, a
cup, a yoke. fringe.py slices a shell along lines it knows (a V, a level trim, straps, a
slit); this keeps whatever lies inside any outline, by the same means: the garment's faces
are first split along the outline's sides (fringe.split), so its edges run straight, and the
faces outside it are then cut away (fringe.cut).

    shape  garment  side  across:high  across:high  ...
        the garment is kept only inside the outline: its corners in turn, each how far from
        her middle (+ her left) and how high (metres, at rest). `side`: `front` (what lies
        before her is cut to the outline, her back left as it is), `back` (the other way
        round), `both` (the outline goes through her: before and behind alike). Several rows
        for one garment and side: it is kept inside any of their outlines (two crossed
        straps are two outlines).

    scallop  garment  side  across:high  across:high  ...  deep  wide
        the garment's hem on a side of her cut in scallops along the line through the places
        (a level hem: the same height twice; a slanting one: its two ends; a curved one: more
        places), each scallop `wide` across and `deep` high; whatever lies under them is cut away.
    gather  garment  across:high  count  deep  reach
        the garment's cloth gathered to a place (where it is tied): `count` folds fanning out
        from it, `deep` high, fading out `reach` from it.

A shell cut this way is given `keep` in its table, so her skin stays drawn where the shell no
longer is."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fringe
import table

SIDE = {'front': lambda at: at.y < 0, 'back': lambda at: at.y >= 0, 'both': lambda at: True}  # her back is +y


def within(outline, across, high):
    """Whether a place lies inside an outline (corners in turn, across and high)."""
    inside = False
    for (ax, az), (bx, bz) in zip(outline, outline[1:] + outline[:1]):
        if (az > high) != (bz > high) and across < ax + (bx - ax) * (high - az) / (bz - az):
            inside = not inside
    return inside


def cut(thing, side, outlines):
    """A thing kept only inside outlines on a side of her (inside any of them), split along
    their sides first. How many faces went."""
    fringe.split(thing, [((ax, 0.0, az), (bz - az, 0.0, ax - bx)) for outline in outlines for (ax, az), (bx, bz) in zip(outline, outline[1:] + outline[:1])])
    meant = SIDE[side]
    return fringe.cut(thing, lambda at: not meant(at) or any(within(outline, at.x, at.z) for outline in outlines))


def refined(thing, near, edge, passes=7):
    """A thing's faces made fine where `near` says (at a face's middle, in the world at
    rest): their edges longer than `edge` halved and the faces cut to triangles, pass after
    pass - each new point bends as the two it lies between do. fringe.fine makes a whole
    band of heights fine; a slanting hem crosses every height, so here only what lies along
    the hem is. How many faces the thing has now."""
    import bmesh
    held = bmesh.new()
    held.from_mesh(thing.data)
    world = thing.matrix_world
    close = lambda face: near(world @ face.calc_center_median())
    for _ in range(passes):
        long = list({side for face in held.faces if close(face) for side in face.edges if side.calc_length() > edge})
        if not long:
            break
        bmesh.ops.subdivide_edges(held, edges=long, cuts=1)
        bmesh.ops.triangulate(held, faces=[face for face in held.faces if len(face.verts) > 4 or close(face)])
    count = len(held.faces)
    held.to_mesh(thing.data)
    held.free()
    thing.data.update()
    return count


def scalloped(thing, side, places, deep, wide):
    """A thing's hem cut in scallops along a line through places (across and high, in turn
    from her right to her left; beyond its ends the line runs on as its last stretch does),
    on a side of her: its faces made fine along the line first (`refined`: a fifth of a
    scallop's depth, or the cut comes out ragged), then cut away under the scallops' edge - at
    the line where a scallop hangs lowest, `deep` over it where two scallops meet. How many
    faces went."""
    places = sorted(places)

    def line(x):
        (ax, az), (bx, bz) = next(((a, b) for a, b in zip(places, places[1:]) if x <= b[0]), (places[-2], places[-1]))
        return az + (bz - az) * (x - ax) / (bx - ax)
    meant = SIDE[side]
    edge = lambda at: line(at.x) + deep * (1 - abs(math.sin(math.pi * at.x / wide)))
    refined(thing, lambda at: meant(at) and line(at.x) - 0.004 < at.z < line(at.x) + deep + 0.006, deep / 5)
    return fringe.cut(thing, lambda at: not meant(at) or at.z > edge(at))


def gathered(thing, knot, count, deep, reach):
    """A thing's cloth gathered to a place (across and high: where it is tied): folds fanning
    out from the place, `count` of them round it, each standing `deep` out of the cloth and
    back in at the most, fading to nothing `reach` from the place. Its points are moved out
    from her and in; nothing is cut. How many points moved."""
    from mathutils import Vector
    world = thing.matrix_world
    back = world.inverted()
    moved = 0
    for v in thing.data.vertices:
        at = world @ v.co
        dx, dz = at.x - knot[0], at.z - knot[1]
        far = math.hypot(dx, dz)
        if 0.02 < far < reach:
            v.co = back @ (at + Vector((at.x, at.y, 0.0)).normalized() * deep * (1 - far / reach) * math.sin(count * math.atan2(dz, dx)))
            moved += 1
    thing.data.update()
    return moved


def shaped(garment, look):
    """Every `shape` row of a look table done on the garments it names (name to the thing, as
    sheath.build gives them): a garment's rows for one side together."""
    told = {}
    for name, side, *corners in table.of(table.rows(look), 'shape'):
        told.setdefault((name, side), []).append([tuple(float(part) for part in corner.split(':')) for corner in corners])
    for (name, side), outlines in told.items():
        if name in garment:
            print('cutout: %s cut to %d outline(s) (%s), %d faces cut' % (name, len(outlines), side, cut(garment[name], side, outlines)), flush=True)
    for name, side, *places, deep, wide in table.of(table.rows(look), 'scallop'):
        if name in garment:
            line = [tuple(float(part) for part in place.split(':')) for place in places]
            print('cutout: %s scalloped along its hem (%s), %d faces cut' % (name, side, scalloped(garment[name], side, line, float(deep), float(wide))), flush=True)
    for name, knot, count, deep, reach in table.of(table.rows(look), 'gather'):
        if name in garment:
            place = tuple(float(part) for part in knot.split(':'))
            print('cutout: %s gathered to %s, %d points moved' % (name, knot, gathered(garment[name], place, int(count), float(deep), float(reach))), flush=True)
