"""A round glass room taken out of the designer's own city for the stage to stand in
(data/character/room.tsv): the room whole - its glass, its frames, its floor - with the
designer's own figures left behind, and what of the rest of the city is large enough to be
seen through the glass. The room is set with the middle of its floor at the middle of the
world and the city behind where a stage's back is (+y), given the looks the table names (the
city came without any), and kept as a Blender file for the stage and a USD for Phiogy, with a
picture taken from within. The city's file is only read.

    python -I room.py [look] [--table name]

`--table`: another room, read from a table of its own written as room.tsv is (room-lava: an
open terrace of the Lava City, which has no glass round it - its `level` row gives the
room's middle its height, its `behind` row names what of the designer's is left there)."""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pluck
import table
import usd


TABLE = 'room'  # the table the room is read from (`--table` names another, written the same way)


def rows():
    return table.rows(TABLE)


def reach(thing):
    """A thing's corners in the world: its own mesh's, or, where it is a copy of a collection
    set down (the designer's cities are built of such), those of every mesh of the collection
    as it stands there."""
    if thing.type == 'MESH':
        return [thing.matrix_world @ Vector(corner) for corner in thing.bound_box]
    whole = thing.instance_collection if thing.instance_type == 'COLLECTION' else None
    if whole is None:
        return []
    stood = thing.matrix_world @ Matrix.Translation(-whole.instance_offset)
    return [stood @ (inner.matrix_world @ Vector(corner)) for inner in whole.all_objects if inner.type == 'MESH' for corner in inner.bound_box]


def box(thing):
    points = reach(thing)
    return Vector(min(p[i] for p in points) for i in range(3)), Vector(max(p[i] for p in points) for i in range(3))


def meshes(things):
    """Every mesh of things: their own, and those of the collections they are copies of."""
    return [inner for thing in things for inner in ([thing] if thing.type == 'MESH' else thing.instance_collection.all_objects) if inner.type == 'MESH']


def middled(told, x, y):
    """A room's middle and what it is found by: a glass room's is its glass's - of the things
    the `glass` look names, the one nearest the room's place - on the level of the glass's
    foot; an open place's (the table's `level` row: no glass stands round a terrace) is its
    place itself, at the height the row gives its floor."""
    level = table.of(told, 'level')
    if level:
        return Vector((x, y, float(level[0][0]))), 'the open place'
    panes = next(tuple(starts) for name, _, _, *starts in table.of(told, 'look') if name == 'glass')
    glass = min((thing for thing in bpy.context.view_layer.objects if thing.type == 'MESH' and thing.name.startswith(panes)), key=lambda thing: ((lambda a, b: (a + b) / 2)(*box(thing)).to_2d() - Vector((x, y))).length)
    low, high = box(glass)
    return Vector(((low.x + high.x) / 2, (low.y + high.y) / 2, low.z)), glass.name


def behind(told):
    """What the table says stays in the city whatever its size (its `behind` row: the names
    of the designer's collections - a figure posed at the place, with all it wears - and of
    single things)."""
    names = [name for cells in table.of(told, 'behind') for name in cells]
    return {thing for name in names for thing in (bpy.data.collections[name].all_objects if name in bpy.data.collections else [bpy.data.objects[name]])}


def taken(scene, middle, whole, near, small, far, most, apart=()):
    """What is taken: everything the picture shows whose middle is within `whole` of the
    room's middle - but nothing under `small` across within `near` of it (the designer's
    figures), and nothing of `apart` - and everything of the rest of the city at least `far`
    across. What is taken; how many things were left in the room."""
    kept, left = [], 0
    for thing in bpy.context.view_layer.objects:
        if thing.hide_render or not reach(thing):
            continue
        a, b = box(thing)
        off, across = (((a + b) / 2) - middle).to_2d().length, (b - a).length
        figure = thing in apart or (off < near and across < small)
        left += figure
        if across > most:  # what stands round the whole city (its sky): its picture is not on this machine
            print('room: left out, %.0f m across: %s' % (across, thing.name), flush=True)
            continue
        if not figure and (off < whole or across >= far):
            kept.append(thing)
    return kept, left


def fined(told, kept, middle, whole):
    """What is taken rounded no finer than the table's `fine` row says: the levels of
    rounding kept within `whole` of the room's middle, and beyond it (a designer rounds
    every thing two or three times over for a render - twelve million faces round the Lava
    City's terrace, more than this machine holds beside a dressed figure); the meshes of a
    collection take the levels of its nearest copy. Without the row everything stays as fine
    as it came. The faces a render then works out, each mesh counted once."""
    level = {}
    for near, far in table.of(told, 'fine'):
        for thing in kept:
            a, b = box(thing)
            most = int(near) if (((a + b) / 2) - middle).to_2d().length < whole else int(far)
            for mesh, _, _ in spread([thing]):
                level[mesh] = max(level.get(mesh, 0), most)
    for mesh, most in level.items():
        for rounding in (mod for mod in mesh.modifiers if mod.type == 'SUBSURF'):
            rounding.levels, rounding.render_levels = min(rounding.levels, most), min(rounding.render_levels, most)
    return sum(len(mesh.data.polygons) * 4 ** sum(mod.render_levels for mod in mesh.modifiers if mod.type == 'SUBSURF' and mod.show_render) for mesh in {mesh for mesh, _, _ in spread(kept)})


def spread(things, base=None, anchors=None):
    """Every mesh of things that the designer shows, with where it stands in the world and
    whether it is one of the things itself: a thing's own; and, through copies of
    collections - copies within copies too - each mesh of a collection as it stands in a
    copy. `anchors`: a list the copies' own anchors are added to."""
    for thing in things:
        where = thing.matrix_world if base is None else base @ thing.matrix_world
        if thing.type == 'MESH':
            yield thing, where, base is None
        elif thing.instance_type == 'COLLECTION' and thing.instance_collection is not None:
            if anchors is not None:
                anchors.append(thing)
            shown = [inner for inner in thing.instance_collection.all_objects if not inner.hide_render]
            yield from spread(shown, where @ Matrix.Translation(-thing.instance_collection.instance_offset), anchors)


def cast(told, kept):
    """Where the table asks it (`kept cast`), what is taken kept cast as it stands: each
    mesh's own workings - its rounding, its thickness, its mirrors, the bends a curve or a
    lattice elsewhere in the city gives it - worked out once, here in the city's own file
    with everything still where the designer set it, and kept as a plain mesh with no
    working left; and each copy of a collection made real - every mesh the copy shows a thing
    of its own where the copy has it, sharing the cast mesh. (Kept with their workings, the
    Lava City's things are worked out anew by every scene that brings the room in, 2 GB a
    time and twice over in a render. And a city built as the Lava City is - a wedge of a
    building that is itself part of the scene, and copies of the wedge round it - loses its
    copies when the wedge's things are taken out of their collection into the room's.)
    Called before anything is hidden. What is kept: the things themselves and the copies
    made real; the copies' anchors stay behind."""
    if ['cast'] not in table.of(told, 'kept'):
        return kept
    anchors = []
    drawn = list(spread(kept, None, anchors))
    shown = {mesh for mesh, _, _ in drawn}
    for thing in bpy.context.scene.objects:  # only what is cast is worked out - with the copies' anchors: a collection that stands in no scene itself is worked out through its copy
        thing.hide_viewport = thing not in shown and thing not in anchors
    graph = bpy.context.evaluated_depsgraph_get()
    plain, missed = {}, []
    for mesh in (mesh for mesh in shown if mesh.modifiers):
        seen = mesh.evaluated_get(graph)
        if seen == mesh:  # not worked out (it stands nowhere the scene reaches): left with its workings
            missed.append(mesh.name)
            continue
        plain[mesh] = bpy.data.meshes.new_from_object(seen, depsgraph=graph)
    for mesh, data in plain.items():
        mesh.modifiers.clear()
        mesh.data = data
    print('room: cast to %d faces; not worked out and left with their workings: %s' % (sum(len(data.polygons) for data in plain.values()), ', '.join(sorted(missed)) or 'none'), flush=True)
    out = []
    for mesh, where, own in drawn:
        real = mesh if own else mesh.copy()
        if not own:
            bpy.context.scene.collection.objects.link(real)
            real.parent = None
            real.matrix_world = where
        out.append(real)
    print('room: %d meshes cast as they stand, %d things with the copies of collections made real' % (len(plain), len(out)), flush=True)
    return out


def stood(things):
    """Every mesh of things with where it stands in the world: a thing's own, and each mesh
    of a collection a thing is a copy of, as it stands in that copy."""
    for thing in things:
        if thing.type == 'MESH':
            yield thing, thing.matrix_world
        elif thing.instance_type == 'COLLECTION' and thing.instance_collection is not None:
            base = thing.matrix_world @ Matrix.Translation(-thing.instance_collection.instance_offset)
            for inner in thing.instance_collection.all_objects:
                if inner.type == 'MESH':
                    yield inner, base @ inner.matrix_world


def floored(spot, kept):
    """The height of the room's floor at a spot: the highest of the taken things met under a
    figure's head there (a floor may be a copy of a collection: those are read too). Read
    from the meshes as they stand, without the whole city being worked out."""
    start, down, best = Vector((spot.x, spot.y, spot.z + 4.0)), Vector((0.0, 0.0, -1.0)), None
    for mesh, where in stood(kept):
        corners = [where @ Vector(corner) for corner in mesh.bound_box]
        if not (min(c.x for c in corners) <= spot.x <= max(c.x for c in corners) and min(c.y for c in corners) <= spot.y <= max(c.y for c in corners)):
            continue
        tree = BVHTree.FromPolygons([where @ v.co for v in mesh.data.vertices], [tuple(face.vertices) for face in mesh.data.polygons])
        hit = tree.ray_cast(start, down)[0]
        if hit is not None and (best is None or hit.z > best[0]):
            best = (hit.z, mesh.name)
    print('room: the floor at the stage is %s' % (best,), flush=True)
    return spot.z if best is None else best[0]


def looked(kept):
    """The looks the table names, worn by the things that came without any: by the start of
    a thing's name, else `rest`. How many things wear each, and how many looks of the
    designer were kept."""
    told = [(name, colour, float(solid), tuple(starts)) for name, colour, solid, *starts in table.of(rows(), 'look')]
    made, count = {}, {}
    for name, colour, solid, _ in told:
        made[name] = bpy.data.materials.new('room-%s' % name)
        made[name].diffuse_color = (*usd.hexed(colour), solid)
        made[name].blend_method = 'BLEND' if solid < 1 else made[name].blend_method
    rest = next(name for name, _, _, starts in told if not starts)
    bare = [thing for thing in kept if thing.type == 'MESH' and not any(slot.material for slot in thing.material_slots)]
    for thing in bare:
        name = next((name for name, _, _, starts in told if starts and thing.name.startswith(starts)), rest)
        thing.data.materials.clear()
        thing.data.materials.append(made[name])
        count[name] = count.get(name, 0) + 1
    # A thing that came with looks of the designer keeps them, shown in their own colours.
    count["designer"] = len(pluck.coloured([thing for thing in meshes(kept) if thing not in bare]))
    # Where the table asks it (`plain` row), a look of the designer's whose colour is worked
    # out by nodes shows the mean of the colours its workings mix (palette.py), not the
    # colour left over from the designer's viewport.
    if table.of(rows(), 'plain'):
        import palette
        count['worked out'] = palette.shown({slot.material for thing in meshes(kept) if thing not in bare for slot in thing.material_slots if slot.material})
    # The designer's glass is glass in a full render; in the plain view it would stand solid.
    # It keeps its colour and is seen through as far as the table's `glass` look says.
    # (An open place's table names no glass look.)
    for starts, solid in ((starts, solid) for name, _, solid, starts in told if name == 'glass'):
        for look in {slot.material for thing in meshes(kept) if thing.name.startswith(starts) for slot in thing.material_slots if slot.material}:
            look.diffuse_color, look.blend_method = (*look.diffuse_color[:3], solid), 'BLEND'
    return count


def banded(things, key, gap=0.35):
    """Things in bands of one height: sorted by `key`, parted wherever two that follow each
    other are more than `gap` apart (a pillar's cage is rings of points, a ring a height)."""
    bands, last = [], None
    for thing in sorted(things, key=key):
        if last is None or key(thing) - last > gap:
            bands.append([])
        bands[-1].append(thing)
        last = key(thing)
    return bands


def caged(points, edges, upright, reach, low, high, step, busy):
    """A pillar's own middle line, read off its cage: of the groups of points that stand
    between a rib thing's ribs (`stood_between`) within a tier (`low` to `high`), the one
    standing nearest an upright; its rings, and the rings of the ribs its end rings are
    joined to. The middle of each, from the foot up - or nothing, where no pillar stands
    within `reach` of the upright."""
    groups, _ = stood_between(points, edges, step, busy)
    tier = [group for group in groups if len(group) >= 8 and low - 0.5 <= min(points[i].z for i in group) and max(points[i].z for i in group) <= high + 0.5]
    off = lambda group: (sum((points[i] for i in group), Vector()) / len(group) - upright).to_2d().length
    group = min(tier, key=off, default=None)
    if group is None or off(group) > reach:
        return []
    inside = set(group)
    joined = {}
    for a, b in edges:
        joined.setdefault(a, set()).add(b)
        joined.setdefault(b, set()).add(a)
    rings = banded(group, lambda i: points[i].z)
    foot = {j for i in rings[0] for j in joined[i]} - inside
    head = {j for i in rings[-1] for j in joined[i]} - inside
    middle = lambda ring: Vector(((min(points[i].x for i in ring) + max(points[i].x for i in ring)) / 2, (min(points[i].y for i in ring) + max(points[i].y for i in ring)) / 2, sum(points[i].z for i in ring) / len(ring)))
    return [middle(ring) for ring in ([foot] if foot else []) + rings + ([head] if head else [])]


def spot(line, high):
    """Where a pillar's middle line is at a height (upright beyond its ends)."""
    for a, b in zip(line, line[1:]):
        if a.z <= high <= b.z and b.z > a.z:
            return a.lerp(b, (high - a.z) / (b.z - a.z))
    end = line[0] if high < line[0].z else line[-1]
    return Vector((end.x, end.y, high))


def level(line, high):
    """A height on a leaning pillar as the height it would be at were the pillar upright:
    as far up between its ends as the way along its middle line to that height is of the
    whole line (beyond its ends, the height itself)."""
    if not line[0].z < high < line[-1].z:
        return high
    whole = sum((b - a).length for a, b in zip(line, line[1:]))
    gone = sum((b - a).length for a, b in zip(line, line[1:]) if b.z <= high) + next(((spot(line, high) - a).length for a, b in zip(line, line[1:]) if a.z < high < b.z), 0.0)
    return line[0].z + (line[-1].z - line[0].z) * gone / whole


def opened(held, where, near, place, facing, upper_span, lower_span):
    """An opening made through a pillar inside its own skin (the table's `open` row): between
    the ring of its points at the opening's top and the ring under it (each a span of
    heights), the faces before and behind that lie over the pillar's middle line are taken
    out - split across first where they run all the way out to the pillar's edges, so only
    the halves at the middle go - and the two rims joined through the pillar: its two
    branches and the opening are one surface with the rest. `near`: whether a point is the
    pillar's; `place`: its distance across the pillar from its middle line; `facing`: the way
    the pillar's front looks. Each rim's points of the upper ring and of the lower."""
    import bmesh
    tall = lambda v: (where @ v.co).z
    upper = lambda v: near(v) and upper_span[0] <= tall(v) <= upper_span[1]
    lower = lambda v: near(v) and lower_span[0] <= tall(v) <= lower_span[1]
    widest = {ring: max(abs(place(v)) for v in held.verts if ring(v)) for ring in (upper, lower)}
    slack = 0.15 * min(widest.values())
    turn = where.to_3x3()
    between = lambda face: (all(upper(v) or lower(v) for v in face.verts) and any(upper(v) for v in face.verts) and any(lower(v) for v in face.verts)
                            and abs((turn @ face.normal).normalized().dot(facing)) > 0.5)
    middle = lambda face: min(place(v) for v in face.verts) < slack and max(place(v) for v in face.verts) > -slack
    edged = lambda face: any(abs(place(v)) > 0.7 * widest[ring] for ring in (upper, lower) for v in face.verts if ring(v))
    level_ = {edge for face in held.faces if between(face) and middle(face) and edged(face) for edge in face.edges if all(upper(v) for v in edge.verts) or all(lower(v) for v in edge.verts)}
    if level_:
        bmesh.ops.subdivide_edges(held, edges=list(level_), cuts=1)
        held.normal_update()
    gone = [face for face in held.faces if between(face) and middle(face)]
    bmesh.ops.delete(held, geom=gone, context='FACES')
    rim = [edge for edge in held.edges if edge.is_boundary and all(upper(v) or lower(v) for v in edge.verts)]
    # The rims: what of the open edges is joined together - one before, one behind.
    loops, seen = [], set()
    for first in rim:
        if first in seen:
            continue
        loop, todo = set(), [first]
        seen.add(first)
        while todo:
            edge = todo.pop()
            loop |= set(edge.verts)
            for other in rim:
                if other not in seen and set(other.verts) & set(edge.verts):
                    seen.add(other)
                    todo.append(other)
        loops.append(([v for v in loop if upper(v)], [v for v in loop if lower(v)]))
    print('room: opened between %.2f and %.2f: %d faces taken out (%d edges split first), %d rim edges in %d rims' % (sum(lower_span) / 2, sum(upper_span) / 2, len(gone), len(level_), len(rim), len(loops)), flush=True)
    if len(loops) != 2:
        return None
    bmesh.ops.bridge_loops(held, edges=rim)
    return loops


def shaped(name, things):
    """A kept room's reshapings, done as it is brought in (the table's `profile` rows, for the
    room of that name): a pillar of the city given the outline the client drew, the building
    left whole - nothing is added and nothing stands apart. The pillar's own middle line is
    read off its cage (`caged`: it may lean, as the dome does); where an `open` row asks it
    the pillar is first opened inside its own skin (`opened`); then its own points, ring by
    ring from its foot to its top, are moved along the rib (across the pillar) until each
    ring stands as wide as the drawn outline is at its height - on a leaning pillar, the
    height it would have were the pillar upright (`level`), the outline as tall as the tier
    - and the opening's rims as wide as the opening is drawn, its foot let down to a tip.
    How thick the pillar is, and everything round it, stays as the designer made it; where
    a mirror makes the thing whole, its twins take the same shape of themselves. How many
    points were moved."""
    import bmesh
    moved = 0
    told = rows()
    cuts = {start: tuple(float(cell) for cell in cells) for which, start, *cells in table.of(told, 'open') if which == name}
    ribbed = {start: (float(step), int(busy)) for which, start, step, busy in table.of(told, 'rib') if which == name}
    for which, start, *cells in table.of(told, 'profile'):
        if which != name:
            continue
        x, y, reach, low, high = (float(cell) for cell in cells[:5])
        drawn = sorted(tuple(float(part) for part in cell.split(':')) for cell in cells[5:])

        def wide_at(up):
            """The drawn outline's half-width at a height over the pillar's foot."""
            if up <= drawn[0][0]:
                return drawn[0][1]
            for (a, wide), (b, more) in zip(drawn, drawn[1:]):
                if up <= b:
                    return wide + (more - wide) * (up - a) / (b - a)
            return drawn[-1][1]
        for thing in (thing for thing in things if thing.type == 'MESH' and thing.name.startswith(start)):
            told_ribs = next((given for begins, given in ribbed.items() if thing.name.startswith(begins)), None)
            if told_ribs is None:
                continue
            where = thing.matrix_world.copy()
            back = where.inverted()
            heart = where.translation
            upright = Vector((x, y, 0.0))
            line = caged([where @ v.co for v in thing.data.vertices], [tuple(edge.vertices) for edge in thing.data.edges], upright, reach, low, high, *told_ribs)
            if len(line) < 2:
                print('room: no pillar of %s stands at %.1f %.1f between %.1f and %.1f' % (thing.name, x, y, low, high), flush=True)
                continue
            out = Vector((x - heart.x, y - heart.y, 0.0)).normalized()   # out from the dome's middle, through the pillar
            along = Vector((0.0, 0.0, 1.0)).cross(out).normalized()       # along the rib, across the pillar
            off = lambda v: (where @ v.co) - spot(line, (where @ v.co).z)
            place = lambda v: off(v).dot(along)
            near = lambda v: low - 0.5 <= (where @ v.co).z <= high + 0.5 and abs(place(v)) < reach and abs(off(v).dot(out)) < reach
            tall = lambda v: (where @ v.co).z
            station = lambda ring: (level(line, sum(tall(v) for v in ring) / len(ring)) - low) * drawn[-1][0] / (high - low)
            held = bmesh.new()
            held.from_mesh(thing.data)
            ringed = lambda: banded((v for v in held.verts if near(v)), tall)
            cut = next((given for begins, given in cuts.items() if thing.name.startswith(begins)), None)
            rims, climb = None, Vector((0.0, 0.0, 1.0))
            if cut:
                rings = ringed()
                top = min(range(1, len(rings)), key=lambda k: abs(station(rings[k]) - cut[0]))
                spans = [(min(tall(v) for v in ring) - 0.02, max(tall(v) for v in ring) + 0.02) for ring in (rings[top], rings[top - 1])]
                climb = (spot(line, sum(spans[0]) / 2) - spot(line, sum(spans[1]) / 2)).normalized()   # the way the pillar runs there
                rims = opened(held, where, near, place, along.cross(climb).normalized(), *spans)
            for ring in ringed():
                widest = max(abs(place(v)) for v in ring)
                if widest < 0.05:
                    continue
                wide = wide_at(station(ring))
                for v in ring:
                    across = place(v)
                    v.co = back @ ((where @ v.co) + along * (across * wide / widest - across))
                    moved += 1
            # The opening's rims as wide as it is drawn at its top and at its foot, and its
            # foot's middle let down along the pillar to a tip - after the rings stand as wide
            # as the outline.
            for rim in rims or ():
                for ring, want, drop in zip(rim, cut[1:3], (0.0, cut[3])):
                    reach_ = max(abs(place(v)) for v in ring)
                    inner = 1.0 - min(abs(place(v)) for v in ring) / reach_
                    for v in ring:
                        share = place(v) / reach_
                        v.co = back @ ((where @ v.co) + along * (share * want - place(v)) - climb * (drop * (1.0 - abs(share)) / inner if inner else 0.0))
            held.to_mesh(thing.data)
            held.free()
            thing.data.update()
            print('room: the pillar of %s at %.1f %.1f, from %.1f to %.1f, leaning %.0f deg, reshaped' % (thing.name, x, y, line[0].z, line[-1].z, math.degrees((line[-1] - line[0]).angle(Vector((0.0, 0.0, 1.0))))), flush=True)
    return moved


def eased(points, rounds=2):
    """A closed outline with its corners cut, so it runs as a drawn line does - but for the
    corners marked square, which stay. `points`: (place, square)."""
    for _ in range(rounds):
        out = []
        for before, (spot, square), after in zip(points[-1:] + points[:-1], points, points[1:] + points[:1]):
            out += [(spot, True)] if square else [(spot * 0.75 + before[0] * 0.25, False), (spot * 0.75 + after[0] * 0.25, False)]
        points = out
    return [spot for spot, _ in points]


def outlined(cells, size=1.0, reach=(None, None)):
    """An outline's two halves from its right half's points as the table gives them, in order
    round it (`height:half-width`; `!` after a point keeps its corner square, `>` says it
    runs out as far as the unit's arm on that side does): each point mirrored across the
    upright, closed, at a size. `reach`: how far the arms run out, right and left."""
    half = [(float(cell.rstrip('!>').split(':')[0]), float(cell.rstrip('!>').split(':')[1]), '!' in cell, '>' in cell) for cell in cells]
    right = [(Vector(((reach[0] if out and reach[0] else wide * size), 0.0, high * size)), square) for high, wide, square, out in half]
    left = [(Vector((-(reach[1] if out and reach[1] else wide * size), 0.0, high * size)), square) for high, wide, square, out in reversed(half) if wide > 0]
    return eased(right + left)


def stood_between(points, edges, step, busy):
    """The groups of a rib thing's points that stand between its ribs: a rib is a height most
    of its points lie at (`busy` or more within a `step` of height); what is joined together
    of the rest is a pillar. The groups, and the ribs' heights."""
    low = min(p.z for p in points)
    level = lambda p: round((p.z - low) / step)
    count = {}
    for p in points:
        count[level(p)] = count.get(level(p), 0) + 1
    ribs = sorted(low + k * step for k, n in count.items() if n >= busy)
    thin = {i for i, p in enumerate(points) if count[level(p)] < busy}
    joined = {i: [] for i in thin}
    for a, b in edges:
        if a in thin and b in thin:
            joined[a].append(b)
            joined[b].append(a)
    seen, groups = set(), []
    for first in thin:
        if first in seen:
            continue
        group, todo = [], [first]
        seen.add(first)
        while todo:
            i = todo.pop()
            group.append(i)
            for j in joined[i]:
                if j not in seen:
                    seen.add(j)
                    todo.append(j)
        groups.append(group)
    return groups, ribs


def raised(name, things):
    """The pillars of a rib thing of the city made anew after the client's drawing, as a kept
    room is brought in (the table's `unit` and `hole` rows, for the room of that name). Every
    pillar the thing has between its ribs is found (`stood_between`), with its twins where a
    mirror makes the thing whole; its faces are taken out; and one unit drawn from the rows
    stands in its place - set on the rib under it and run up to the rib over it, leaning as
    the old one leant, turned to face out from the dome's middle, as large as its tier is
    tall - its square-ended arms run out along the rib, and where two units stand nearer than
    their arms are long the arms end where the two meet, so they stand as one. What was made,
    and beside the room's file a table of where each stands (`pillar-alignment.tsv`)."""
    import bmesh
    import math
    from mathutils import Matrix
    made, lines = [], []
    for which, start, *cells in table.of(rows(), 'unit'):
        if which != name:
            continue
        tall, more, bevel, step, busy, least, sink = (float(cell) for cell in cells[:7])
        outline = cells[7:]
        arm = max(float(cell.rstrip('!>').split(':')[1]) for cell in outline)
        hole = next((given[2:] for given in table.of(rows(), 'hole') if given[:2] == [which, start]), None)
        for thing in (thing for thing in things if thing.type == 'MESH' and thing.name.startswith(start)):
            where = thing.matrix_world.copy()
            points = [where @ v.co for v in thing.data.vertices]
            groups, ribs = stood_between(points, [tuple(edge.vertices) for edge in thing.data.edges], step, int(busy))
            groups = [group for group in groups if max(points[i].z for i in group) - min(points[i].z for i in group) >= least]
            heart = where.translation.copy()
            twins = [Matrix.Identity(4)]
            for mirror in (mod for mod in thing.modifiers if mod.type == 'MIRROR'):
                about = mirror.mirror_object.matrix_world if mirror.mirror_object else where
                for axis in (k for k in range(3) if mirror.use_axis[k]):
                    flip = about @ Matrix.Diagonal([-1.0 if k == axis else 1.0 for k in range(3)] + [1.0]) @ about.inverted()
                    twins += [flip @ known for known in twins]
            # Each pillar: where its middle line meets the rib under it and the rib over it.
            stands, gone = [], set()
            for group in groups:
                mine = sorted((points[i] for i in group), key=lambda p: p.z)
                share = max(3, len(mine) // 5)
                foot_, head_ = sum(mine[:share], Vector()) / share, sum(mine[-share:], Vector()) / share
                way = (head_ - foot_).normalized()
                under = max((z for z in ribs if z <= mine[0].z), default=mine[0].z)
                over = min((z for z in ribs if z >= mine[-1].z), default=mine[-1].z)
                foot, head = foot_ + way * ((under - foot_.z) / way.z), foot_ + way * ((over - foot_.z) / way.z)
                out = Vector((head.x - heart.x, head.y - heart.y, 0.0)).normalized()
                gone |= set(group)
                for twin in twins:
                    a, b = twin @ foot, twin @ head
                    if not any((a - known[0]).length < 1.0 for known in stands):
                        stands.append((a, b, (b - a).length / tall, [twin @ p for p in mine]))
            held = bmesh.new()
            held.from_mesh(thing.data)
            bmesh.ops.delete(held, geom=[face for face in held.faces if any(v.index in gone for v in face.verts)], context='FACES')
            held.to_mesh(thing.data)
            held.free()
            look = next((slot.material for slot in thing.material_slots if slot.material), None)
            # Round each rib the units stand in a ring: a unit's arms end where it meets the next.
            turn_of = lambda spot: math.atan2(spot.x - heart.x, -(spot.y - heart.y))
            reach = {}
            for index, (foot, head, size, _) in enumerate(stands):
                ring = sorted((k for k, other in enumerate(stands) if abs(other[1].z - head.z) < 1.0), key=lambda k: turn_of(stands[k][1]))
                place = ring.index(index)
                for side, k in ((0, ring[(place + 1) % len(ring)]), (1, ring[place - 1])):
                    apart = (Vector((stands[k][1].x - head.x, stands[k][1].y - head.y, 0.0))).length
                    both = arm * size + arm * stands[k][2]
                    reach[index, side] = apart * size / (size + stands[k][2]) if 0 < apart < both else None
            for index, (foot, head, size, old) in enumerate(stands):
                up = (head - foot).normalized()
                out = Vector((head.x - heart.x, head.y - heart.y, 0.0)).normalized()
                along = Vector((0.0, 0.0, 1.0)).cross(out).normalized()   # along the rib, to the unit's right as seen from outside
                along = (along - up * along.dot(up)).normalized()
                face = up.cross(along).normalized()
                deep = max(p.dot(face) for p in old) - min(p.dot(face) for p in old)  # how thick the old one was, square to its own face
                frame = Matrix((along, -face, up)).transposed().to_4x4()
                frame.translation = foot - up * sink * size
                held = bmesh.new()
                edges = []
                for loop in [outlined(outline, size, (reach[index, 0], reach[index, 1]))] + ([outlined(hole, size)] if hole else []):
                    spots = [held.verts.new(spot) for spot in loop]
                    edges += [held.edges.new((a, b)) for a, b in zip(spots, spots[1:] + spots[:1])]
                bmesh.ops.triangle_fill(held, use_beauty=True, use_dissolve=True, edges=edges)
                mesh = bpy.data.meshes.new('room-pillar-%d' % index)
                held.to_mesh(mesh)
                held.free()
                mesh.materials.append(look)
                pillar = bpy.data.objects.new('room-pillar-%d' % index, mesh)
                bpy.context.scene.collection.objects.link(pillar)
                pillar.matrix_world = frame
                solid = pillar.modifiers.new('thick', 'SOLIDIFY')
                solid.thickness, solid.offset = deep + more * size, 0.0
                edge = pillar.modifiers.new('round', 'BEVEL')
                edge.width, edge.segments, edge.limit_method = bevel * size, 4, 'ANGLE'
                made.append(pillar)
                lines.append((head.z, turn_of(head), ['%.2f' % head.z, '%.1f' % math.degrees(turn_of(head)), '%.2f' % math.hypot(head.x - heart.x, head.y - heart.y), '%.3f' % foot.x, '%.3f' % foot.y, '%.3f' % foot.z, '%.3f' % head.x, '%.3f' % head.y, '%.3f' % head.z,
                              '%.2f' % math.degrees(math.acos(min(1.0, up.z))), '%.3f' % size, '%.2f' % (deep + more * size), '%.3f' % (reach[index, 0] or arm * size), '%.3f' % (reach[index, 1] or arm * size), 'meets' if reach[index, 0] else 'rib', 'meets' if reach[index, 1] else 'rib', '%.2f' % (sink * size)]))
            print('room: %d pillars of %s made anew in %d rings (ribs at %s)' % (len(stands), thing.name, len({round(stand[1].z) for stand in stands}), ' '.join('%.1f' % z for z in ribs)), flush=True)
    if lines:
        head = ['rib over (z)', 'round the dome (deg)', 'from its middle (m)', 'foot x', 'foot y', 'foot z', 'top x', 'top y', 'top z', 'lean (deg)', 'size (of the drawn one)', 'thick (m)', 'arm right (m)', 'arm left (m)', 'right end', 'left end', 'sunk in the rib (m)']
        text = chr(10).join(['# ' + chr(9).join(head)] + [chr(9).join(cells) for _, _, cells in sorted(lines, key=lambda line: (line[0], line[1]))]) + chr(10)
        (table.source()['work'] / table.one(rows(), 'to')[0]).with_name('pillar-alignment.tsv').write_text(text, encoding='utf-8')
    return made


def looked_at():
    """The kept room brought into an empty scene, reshaped as the table says, and pictured
    from within as it was when it was taken: a look at a reshaping without the stage."""
    told = rows()
    work = table.source()['work']
    blend, _, name = table.one(told, 'to')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(str(work / blend), link=False) as (theirs, mine):
        mine.collections = [one for one in theirs.collections if one == name]
    bpy.context.scene.collection.children.link(mine.collections[0])
    bpy.context.view_layer.update()
    print('room: %d points moved by the reshapings' % shaped(name, list(mine.collections[0].all_objects)), flush=True)
    raised(name, list(mine.collections[0].all_objects))
    bpy.context.scene.world = bpy.data.worlds.new('room')
    bpy.context.scene.world.color = (0.012, 0.008, 0.03)
    pictured(bpy.context.scene, (work / blend).with_name((work / blend).stem + '-look.png'), 0.0)
    # And from where the table's `view` rows say, with the things they name left out (the
    # room's own glass and frames, to see the city's ribs whole).
    scene = bpy.context.scene
    for word, x, y, z, to_x, to_y, to_z, lens, *out in table.of(told, 'view'):
        for thing in scene.objects:
            thing.hide_render = thing.hide_render or thing.name.startswith(tuple(out))
        eye = bpy.data.objects.new('room-view', bpy.data.cameras.new('room-view'))
        scene.collection.objects.link(eye)
        eye.data.lens, eye.data.clip_start, eye.data.clip_end = float(lens), 0.1, 3000
        eye.location = Vector((float(x), float(y), float(z)))
        eye.rotation_euler = (Vector((float(to_x), float(to_y), float(to_z))) - eye.location).to_track_quat('-Z', 'Y').to_euler()
        scene.camera = eye
        scene.render.filepath = str((work / blend).with_name('%s-%s.png' % ((work / blend).stem, word)))
        bpy.ops.render.render(write_still=True)
        print('room: %s' % scene.render.filepath, flush=True)


def pictured(scene, path, tall):
    """A picture from within the room: from before where the stage stands, toward the city."""
    eye = bpy.data.objects.new('room-eye', bpy.data.cameras.new('room-eye'))
    scene.collection.objects.link(eye)
    eye.data.lens, eye.data.clip_start, eye.data.clip_end = 16, 0.05, 2000
    eye.location = Vector((0.3, -2.6, tall + 1.6))
    eye.rotation_euler = (Vector((0.3, 8.0, tall + 2.4)) - eye.location).to_track_quat('-Z', 'Y').to_euler()
    scene.camera = eye
    scene.render.engine = 'BLENDER_WORKBENCH'
    shading = scene.display.shading
    shading.light, shading.color_type, shading.show_cavity = 'STUDIO', 'MATERIAL', True
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(eye)


def run():
    told = rows()
    work = table.source()['work']
    try:
        bpy.ops.wm.open_mainfile(filepath=str(work / table.one(told, 'from')[0]), load_ui=False)
    except RuntimeError as complaint:  # a designer's file may open with complaints (a shape key Blender mends as it reads): it is open all the same
        print('room: opened with complaints: %s' % str(complaint).strip().splitlines()[0], flush=True)
    scene = bpy.context.scene
    x, y, whole, near, small = (float(cell) for cell in table.one(told, 'room'))
    middle, found = middled(told, x, y)
    far, most = (float(cell) for cell in table.one(told, 'far'))
    kept, left = taken(scene, middle, whole, near, small, far, most, behind(told))
    print('room: %d faces to work out in a render, rounded as the table says' % fined(told, kept, middle, whole), flush=True)
    kept = cast(told, kept)
    mine = set(kept)
    for thing in list(scene.objects):  # only what is taken is ever worked out or pictured
        if thing not in mine:
            thing.hide_render = thing.hide_viewport = True
    for thing in kept:  # each stands on its own, where it stood
        was = thing.matrix_world.copy()
        thing.parent = None
        thing.matrix_world = was
    # Where the stage stands in the room - so far from its middle, toward the city - to the
    # middle of the world, on the room's floor there, the city's middle behind (+y).
    city = Vector((*(float(cell) for cell in table.one(told, 'faces')), 0.0)) - Vector((middle.x, middle.y, 0.0))
    spot = middle + city.normalized() * float(table.one(told, 'stand')[0])
    floor = floored(spot, kept)
    print('room: %s, %d things taken, the stage stands at %.1f %.1f on a floor at %.2f' % (found, len(kept), spot.x, spot.y, floor), flush=True)
    turn = math.atan2(city.x, city.y)
    set_down = Matrix.Rotation(turn, 4, 'Z') @ Matrix.Translation(-Vector((spot.x, spot.y, floor)))
    for thing in kept:
        thing.matrix_world = set_down @ thing.matrix_world
    count = looked(kept)
    blend, scene_usd, name = table.one(told, 'to')
    home = bpy.data.collections.new(name)
    for thing in kept:
        for one in list(thing.users_collection):
            one.objects.unlink(thing)
        home.objects.link(thing)
    scene.collection.children.link(home)
    print('room: %s at %.1f %.1f, floor %.2f; %d things taken (%d faces), %d of the designer\'s own left in the room; looks %s' % (found, middle.x, middle.y, floor, len(kept), sum(len(thing.data.polygons) for thing in meshes(kept)), left, count), flush=True)
    (work / blend).parent.mkdir(parents=True, exist_ok=True)
    bpy.data.libraries.write(str(work / blend), {home}, fake_user=True)
    pictured(scene, (work / blend).with_suffix('.png'), 0.0)
    for thing in scene.objects:
        thing.select_set(thing in mine)
    bpy.ops.wm.usd_export(filepath=str(work / scene_usd), selected_objects_only=True)
    print('room: kept in %s and %s' % (work / blend, work / scene_usd), flush=True)


if __name__ == '__main__':
    TABLE = next((word for flag, word in zip(sys.argv[1:], sys.argv[2:]) if flag == '--table'), TABLE)
    looked_at() if 'look' in sys.argv[1:] else run()
