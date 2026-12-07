"""What he wears (data/character/pal.tsv): his looks, made on him. A piece of cloth or steel
is cut out of his own skin - the part of it the table names, by the bones that move it and
how far along them - and stood off him by its thickness, so it fits by its making and moves
as he does. What is not cut from him is built by measure on him and hung on a bone: a
two-cornered hat, a cloak, a ruff, buttons, epaulettes. His boots are the designer's (shoe
14), set on his feet by the feet's own measure. The designer's files are only read."""
import math
from fnmatch import fnmatchcase

import bpy
import bmesh
from mathutils import Matrix, Vector, kdtree
from mathutils.bvhtree import BVHTree

import pal
import pal_face
import pal_rig
import pal_tuck
import table
import usd

X, Y, Z = Vector((1.0, 0.0, 0.0)), Vector((0.0, 1.0, 0.0)), Vector((0.0, 0.0, 1.0))


NAMED = ('piece', 'cut', 'level', 'band', 'built', 'trim', 'panel', 'vee', 'stripe')  # the kinds of row that begin with the name of what they tell


def of(word, look):
    """The table's rows of a kind for one look. A look made as another (`like`) has that
    look's rows - less what it drops, a piece or a built thing in its own colour where it
    has a `tint` - and its own rows, which stand in place of the other's for the same thing."""
    rows = pal.rows()
    mine = [row[1:] for row in table.of(rows, word) if row[0] == look]
    base = dict(table.of(rows, 'like')).get(look)
    if base is None:
        return mine
    gone = {thing for name, *things in table.of(rows, 'drop') if name == look for thing in things}
    tint = {thing: colour for name, thing, colour in table.of(rows, 'tint') if name == look}
    own = {row[0] for row in mine} if word in NAMED else ({word} if mine else set())
    out = []
    for row in of(word, base):
        name = row[0] if word in NAMED else word
        if name in gone or name in own:
            continue
        if word in ('piece', 'built', 'boot') and name in tint:
            at = next(index for index, cell in enumerate(row) if cell.startswith('#'))
            row = [*row[:at], tint[name], *row[at + 1:]]
        out.append(row)
    return out + mine


def toned(name, colour, rough):
    made = pal.toned(name, colour)
    made.roughness = float(rough)
    return made


def parts(body):
    """Every point of his skin as his rig holds it: the bones that move it, and by how much."""
    names = [one.name for one in body.vertex_groups]
    return [tuple((names[held.group], held.weight) for held in v.groups if held.weight > 0) for v in body.data.vertices]


def chosen(his, rules, level, panel=None, vee=None, stripe=None):
    """Where a piece's edge lies on his skin: for each point, how far it lies past the
    piece's edge - (by his rig, by which way he faces, by measure: each nothing where the
    piece is not told by it; below 0 inside). Its `cut` rows name bones and how far along
    each (0 its near end, 1 its far; a piece that begins at a bone's near end or ends at its
    far end takes the joint there too): a point is the piece's where those bones, together,
    move it more than all others do - so a piece ends in a clean ring across a limb and along
    the smooth line where one bone gives way to the next. Its `level` row, where it has one,
    is its hem: no lower than a height before him and another behind him (so a coat has
    tails), no higher than a third - heights told from the fork of his legs (0) to his arms
    (1), so they are his own. A `panel` is only the front of him, between so far and so far
    each side of his middle (a lapel lies off his middle). A `vee` is a jacket's opening
    before him, narrowing from so wide at one height to nothing at another: the piece open
    there (reach 0), only there (reach below 0: the shirt it shows), or a band so far
    outside its edges (reach above 0: a lapel) (4 Dec: the evening jacket was closed to
    the neck, jacket and trousers one dark onesie). A `stripe` is a band down the outer side
    of each leg, so wide (a dinner suit's satin stripe). All of them are smooth over his
    skin, so cut() can end the piece on the line itself, between his skin's points (4 Dec:
    edges cut along the faces came out ragged)."""
    bone, point = his['bone'], his['fine']
    fork, arms, middle = his['bind']['his'][1][0], his['bind']['his'][2][0], his['bind']['his'][1][2]
    ramp = pal.number('edge-ramp')
    known, out = {}, []
    for index, held in enumerate(his['part']):
        p, mine = point[index], 0.0
        for name, weight in held:
            if name not in known:
                known[name] = [(start, end) for pattern, start, end in rules if fnmatchcase(name, pattern)]
            if not known[name]:
                continue
            head, along = bone[name]
            share = (p - head).dot(along) / along.length_squared
            inside = max(min(((share - start) * along.length if start > 0 else 1.0), ((end - share) * along.length if end < 1 else 1.0)) for start, end in known[name])
            mine += weight * min(max(0.5 + inside / ramp, 0.0), 1.0)
        facing, past = None, []
        if panel is not None:
            inner, outer = panel if len(panel) > 1 else (0.0, panel[0])
            facing = his['facing'][index]
            past.append(max(abs(p.x) - outer, inner - abs(p.x)))
        if level is not None:
            before, behind, top = level
            back = 0.5 + 0.5 * (p.y - middle) / (math.hypot(p.x, p.y - middle) or 1.0)  # 0 before him, 1 behind
            back = back * back * (3 - 2 * back)
            foot = fork + (before + (behind - before) * back) * (arms - fork)
            past.append(max(foot - p.z, p.z - (fork + top * (arms - fork))))
        if vee is not None:
            past.append(opened(p, vee, fork, arms, middle))
        if stripe is not None:
            past.append(striped(p, held, known, bone, stripe))
        out.append((0.5 - mine, facing, max(past) if past else None))
    return out


def opened(p, vee, fork, arms, middle):
    """How far past a piece's edge a point lies by its `vee` (chosen()): the V's half width,
    its top and foot (shares from the fork of his legs to his arms) and its reach; a lapel may
    widen to another reach at the top and rise there to a peak (how far its outer corner
    stands above the V's top, metres): a peak lapel."""
    wide, top, foot, reach, *peak = vee
    reach_top, rise = peak if peak else (reach, 0.0)
    top, foot = fork + top * (arms - fork), fork + foot * (arms - fork)
    half = wide * min(max((p.z - foot) / (top - foot), 0.0), 1.0)
    ahead = middle - p.y  # above 0 before him
    within = min(half - abs(p.x), ahead, p.z - foot)  # how far inside the V
    match reach:
        case 0.0:
            return within
        case _ if reach < 0:
            return -within
        case _:
            up = min(max((p.z - foot) / (top - foot), 0.0), 1.0)
            band = reach + (reach_top - reach) * up
            crown = top + rise * min(max((abs(p.x) - half) / max(band, 1e-6), 0.0), 1.0)  # its top edge rises outward to the peak
            return max(half - abs(p.x), abs(p.x) - half - band, -ahead, foot - p.z, p.z - crown)


def striped(p, held, known, bone, half):
    """How far past a leg's side stripe a point lies: round the leg from its outer line (the
    way away from his middle), along the skin, less the stripe's half width."""
    leg = [(weight, name) for name, weight in held if known.get(name)]
    if not leg:
        return 1.0
    _, name = max(leg)
    head, along = bone[name]
    off = (p - head) - along * ((p - head).dot(along) / along.length_squared)
    out = Vector((math.copysign(1.0, p.x), 0.0, 0.0))
    out = out - along * (out.dot(along) / along.length_squared)
    if off.length < 1e-6 or out.length < 1e-6:
        return 1.0
    return off.length * off.angle(out) - half


def gauged(held, value):
    """A value over a mesh's points that is not a length (a bone's share, which way he faces)
    made about one: each point's value over how fast it changes along the edges there - so
    its zero stays where it was and it reads in metres near it."""
    out = {}
    for v in held.verts:
        steep = max((abs(value[v] - value[e.other_vert(v)]) / max(e.calc_length(), 1e-9) for e in v.link_edges), default=0.0)
        out[v] = value[v] / steep if steep > 1e-9 else math.copysign(1.0, value[v])
    return out


def sliced(held, value, level):
    """A mesh's faces cut along the line where a value over its points crosses a level: a
    point set on every edge it crosses, and every face it crosses split between them - so
    what is cut there ends on the line, not along the faces' edges. Where the line passes
    within a share of an edge of a point (`edge-snap`) it passes through that point: a sliver
    face there threw the collar's thickness metres out (4 Dec)."""
    snap = pal.number('edge-snap')
    for edge in held.edges:
        a, b = edge.verts
        low, high = value[a] - level, value[b] - level
        if low * high < 0:
            share = low / (low - high)
            if share < snap:
                value[a] = level
            elif share > 1 - snap:
                value[b] = level
    for edge in list(held.edges):
        a, b = edge.verts
        low, high = value[a] - level, value[b] - level
        if low * high < 0:
            _, made = bmesh.utils.edge_split(edge, a, low / (low - high))
            value[made] = level
    for face in list(held.faces):
        ring = [loop.vert for loop in face.loops]
        on = [k for k, v in enumerate(ring) if value[v] == level]
        if len(on) == 2 and (on[1] - on[0]) % len(ring) not in (1, len(ring) - 1):
            bmesh.utils.face_split(face, ring[on[0]], ring[on[1]])


def cut(scene, body, take, thick, look, name, trim=None):
    """A piece cut from his skin and stood off it, ending on its edge's own line (chosen()),
    its edges bound (`trim` rows): a band of piping so wide inside its outline all round, and
    the cloth's own cut edge in the same colour - a clean line, as a tailor binds an edge."""
    made = body.copy()
    made.data = body.data.copy()
    made.name = made.data.name = name
    scene.collection.objects.link(made)
    held = bmesh.new()
    held.from_mesh(made.data)
    first = {v: take[v.index] for v in held.verts}  # read by his skin's own numbering, before cutting renumbers it
    fields = [gauged(held, {v: first[v][0] for v in held.verts})]
    if any(facing is not None for _, facing, _ in take):
        fields.append(gauged(held, {v: first[v][1] for v in held.verts}))
    value = {v: max([field[v] for field in fields] + ([first[v][2]] if first[v][2] is not None else [])) for v in held.verts}
    sliced(held, value, 0.0)
    bmesh.ops.delete(held, geom=[face for face in held.faces if sum(value[v] for v in face.verts) >= 0], context='FACES')
    bmesh.ops.delete(held, geom=[v for v in held.verts if not v.link_faces], context='VERTS')
    if trim is not None:
        wide = float(trim[1])
        edge = [(e.verts[0].co, e.verts[1].co) for e in held.edges if e.is_boundary]
        step = wide / 4
        tree = kdtree.KDTree(sum(int((b - a).length / step) + 1 for a, b in edge) or 1)
        for a, b in edge:
            many = int((b - a).length / step) + 1
            for k in range(many):
                tree.insert(a.lerp(b, k / many), 0)
        tree.balance()
        far = {v: tree.find(v.co)[2] if edge else 1.0 for v in held.verts}
        sliced(held, far, wide)
        for face in held.faces:
            face.material_index = int(all(far[v] <= wide for v in face.verts))
    bmesh.ops.dissolve_degenerate(held, dist=pal.number('edge-snap', 1), edges=held.edges[:])
    held.normal_update()
    for v, normal in [(v, v.normal.copy()) for v in held.verts]:
        v.co += normal * thick
    held.to_mesh(made.data)
    held.free()
    made.data.materials.clear()
    made.data.materials.append(look)
    if trim is not None:
        made.data.materials.append(trim[0])
    for other in [one for one in made.modifiers if one.type != 'ARMATURE']:
        made.modifiers.remove(other)
    solid = made.modifiers.new('thick', 'SOLIDIFY')
    solid.thickness, solid.offset = thick, -1.0
    solid.use_even_offset, solid.use_quality_normals = True, True  # one thickness all over, its edge square
    solid.thickness_clamp = pal.number('clamp')  # even thickness at a hem's sharp corner can throw a point metres out (Haug's jacket, 4 Dec: 32 m spikes)
    if trim is not None:
        solid.material_offset_rim = 1
    held_in(made)
    return made


def held_in(made):
    """A piece whose even thickness throws a point far out of its own shape (a tiny fan of
    faces at a seam, or a sliver a boot's tuck cuts, can - and only in some poses: the Household
    Horse's tasset reached 10 m before him once he stood, 5 Dec) is thickened plainly instead,
    each point straight along its own normal. Measured as it now stands: the piece thickened
    against the piece unthickened, a point farther than a few thicknesses from it is thrown out.
    A piece with no even thickness is let be."""
    from mathutils.kdtree import KDTree
    solid = next((one for one in made.modifiers if one.type == 'SOLIDIFY'), None)
    if solid is None or not solid.use_even_offset:
        return
    reach = abs(solid.thickness) * 4 + pal.number('spike')

    def shape():
        graph = bpy.context.evaluated_depsgraph_get()
        seen = made.evaluated_get(graph)
        mesh = seen.to_mesh()
        found = [v.co.copy() for v in mesh.vertices]
        seen.to_mesh_clear()
        return found
    bpy.context.view_layer.update()
    thick = shape()
    solid.show_viewport = False
    bpy.context.view_layer.update()
    plain = shape()
    solid.show_viewport = True
    bpy.context.view_layer.update()
    if not plain:
        return
    tree = KDTree(len(plain))
    for k, point in enumerate(plain):
        tree.insert(point, k)
    tree.balance()
    if any(tree.find(point)[2] > reach for point in thick):
        solid.use_even_offset = False
        print('pal_wear: %s thickened plainly (its even thickness threw a point out)' % made.name, flush=True)


def banded(made, axis, apart, wide, colour, rough):
    """A piece made of plates: a dark line across it every so far along an axis of him as he
    rests (`z` up his trunk and legs, `x` out along his arms), where one plate laps the next."""
    made.data.materials.append(toned('%s-lap' % made.name, colour, rough))
    lap, which = len(made.data.materials) - 1, 'xyz'.index(axis)
    for face in made.data.polygons:
        if face.material_index == 0 and abs(face.center[which]) % float(apart) < float(wide):
            face.material_index = lap


def placed(scene, name, held, looks):
    """A built thing: its mesh made of what was drawn, its looks, shaded soft."""
    bmesh.ops.recalc_face_normals(held, faces=held.faces[:])
    mesh = bpy.data.meshes.new(name)
    held.to_mesh(mesh)
    held.free()
    for look in looks:
        mesh.materials.append(look)
    for face in mesh.polygons:
        face.use_smooth = True
    made = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(made)
    return made


def sheet(held, at, across, down, index=0):
    """A sheet drawn through places: at(u, v) for `across` by `down` steps."""
    grid = [[held.verts.new(at(u / across, v / down)) for u in range(across + 1)] for v in range(down + 1)]
    for v in range(down):
        for u in range(across):
            held.faces.new((grid[v][u], grid[v][u + 1], grid[v + 1][u + 1], grid[v + 1][u])).material_index = index
    return grid


def ball(held, at, size, index=0, around=14, up=8):
    """A rounded lump at a place: `size` its half widths across, along, up."""
    sheet(held, lambda u, v: Vector(at) + Vector((size[0] * math.sin(math.pi * v) * math.cos(2 * math.pi * u), size[1] * math.sin(math.pi * v) * math.sin(2 * math.pi * u), size[2] * math.cos(math.pi * v))), around, up, index)


def joint(rig, bone, end='head'):
    held = rig.data.bones[bone]
    return (held.head_local if end == 'head' else held.tail_local).copy()


def hat(scene, his, row):
    """A two-cornered hat, worn across: a crown close on his skull, a flap before it and a
    flap behind that meet in a point over each shoulder. Sized by his head where its band
    sits: over his brow, round the skull there."""
    skin, point, mark = his['skin'], his['point'], his['mark']
    long_, tall, over, lean, droop, ease, colour, edge = row
    band = mark['brow'] + mark['eye']['L']['tall'] * float(over)
    half = pal_face.side(point, band) + float(ease)
    fore = pal.front(skin, 0.0, band)
    aft = skin.ray_cast(Vector((0.0, pal.FAR, band)), -Y, 2 * pal.FAR)[0].y
    middle, deep = (fore + aft) / 2, (aft - fore) / 2 + float(ease)
    top = max(p.z for p in point) + float(ease)
    reach, high = half * float(long_), (top - band) * float(tall)
    held = bmesh.new()
    sheet(held, lambda u, v: Vector((half * math.cos(2 * math.pi * u) * math.cos(v * math.pi / 2), middle + deep * math.sin(2 * math.pi * u) * math.cos(v * math.pi / 2), band + (top - band) * math.sin(v * math.pi / 2))), 48, 10)
    rims = []
    for way, rise in ((-1.0, 1.0), (1.0, 1.12)):  # the flap before him; the one behind, a little the taller
        def flap(u, v, way=way, rise=rise):
            across = 2 * u - 1
            bow = math.sqrt(max(0.0, 1 - across * across))
            up = high * rise * (1 - abs(across) ** 1.7) * v
            return Vector((across * reach, middle + way * ((deep + 0.004) * bow - float(lean) * up), band - float(droop) * across * across * high + up))
        rims.append([v.co.copy() for v in sheet(held, flap, 48, 8)[-1]])
    look = toned('hat', colour, 0.7)
    made = placed(scene, 'hat', held, [look])
    solid = made.modifiers.new('thick', 'SOLIDIFY')
    solid.thickness = 0.004
    trim = bpy.data.curves.new('hat-edge', 'CURVE')
    trim.dimensions, trim.bevel_depth = '3D', 0.004
    for rim in rims:
        line = trim.splines.new('POLY')
        line.points.add(len(rim) - 1)
        for spot, v in zip(line.points, rim):
            spot.co = (*v, 1.0)
    trim.materials.append(toned('hat-edge', edge, 0.3))
    braid = bpy.data.objects.new('hat-edge', trim)
    scene.collection.objects.link(braid)
    return [made, braid], 'DEF-spine.006'


def cloak(scene, his, row):
    """A cloak from his shoulders, flying: a sheet that leaves the back of his neck and
    shoulders, falls, and is carried back and up on the wind, rippling the more the farther
    from him."""
    rig = his['rig']
    long_, flare, wind_x, wind_y, rise, waves, ripple, colour, lining = row
    left, right = joint(rig, 'DEF-upper_arm.L'), joint(rig, 'DEF-upper_arm.R')
    neck = joint(rig, 'DEF-spine.004')
    wide = (left.x - right.x) / 2 * 0.86
    behind = his['skin'].ray_cast(Vector((0.0, pal.FAR, left.z)), -Y, 2 * pal.FAR)[0].y
    deep = behind - neck.y + 0.012
    length = (neck.z - his['box'][0].z) * float(long_)

    def at(u, v):
        turn = math.radians(8 + 164 * u)  # from his left shoulder round his back to his right
        out = Vector((math.cos(turn), math.sin(turn), 0.0))
        start = Vector((wide * out.x, neck.y + deep * out.y, left.z + 0.035 - 0.02 * abs(out.x)))
        flow = Vector((out.x * float(flare) + float(wind_x) * v, out.y * float(flare) + float(wind_y) * v, -(1 - float(rise) * v)))
        return start + flow * (v * length) + out * (float(ripple) * v * math.sin(2 * math.pi * float(waves) * u + 2.4 * v))
    held = bmesh.new()
    sheet(held, at, 72, 30)
    made = placed(scene, 'cloak', held, [toned('cloak', colour, 0.75)])
    solid = made.modifiers.new('thick', 'SOLIDIFY')
    solid.thickness = 0.006
    return [made], 'DEF-spine.003'


def ruff(scene, his, row):
    """A ruff round his neck: a ring of pleats."""
    rig = his['rig']
    reach, pleats, tall, colour = row
    neck = joint(rig, 'DEF-spine.004', 'tail')
    near = min((Vector((p.x, p.y, 0.0)) - Vector((neck.x, neck.y, 0.0))).length for p in his['fine'] if abs(p.z - neck.z) < 0.004) if any(abs(p.z - neck.z) < 0.004 for p in his['fine']) else 0.05
    count = int(float(pleats))

    def at(u, v):
        turn = 2 * math.pi * u
        out = near * 0.9 + float(reach) * v
        return Vector((neck.x + out * math.cos(turn), neck.y + out * 1.12 * math.sin(turn), neck.z - 0.012 + float(tall) / 2 * v * math.sin(count * turn)))
    held = bmesh.new()
    sheet(held, at, count * 8, 3)
    made = placed(scene, 'ruff', held, [toned('ruff', colour, 0.9)])
    solid = made.modifiers.new('thick', 'SOLIDIFY')
    solid.thickness = 0.003
    return [made], 'DEF-spine.004'


def studs(scene, his, look):
    """His buttons and epaulettes: small lumps set on him - a button on the front of his
    coat at each place its row tells (rows down, so far each side of his middle); an
    epaulette on each shoulder. Each hangs on the bone under it."""
    rig, out = his['rig'], []
    fork, arms = his['bind']['his'][1][0], his['bind']['his'][2][0]
    for rows_, apart, size, proud, low, colour in of('button', look):
        top, foot = joint(rig, 'DEF-spine.003', 'tail').z - 0.03, fork + float(low) * (arms - fork)
        held = bmesh.new()
        for k in range(int(rows_)):
            z = top - (top - foot) * k / (int(rows_) - 1) if int(rows_) > 1 else foot  # one row: at its own height
            for way in ((0,) if float(apart) == 0 else (-1, 1)):  # none apart: one button on his middle
                x = way * float(apart)
                ball(held, (x, pal.front(his['skin'], x, z) - float(proud), z), (float(size),) * 3)
        out.append((placed(scene, 'button', held, [toned('button', colour, 0.25)]), 'DEF-spine.002'))
    for count, size, apart, high, left, proud, colour in of('badge', look):  # his rank: a dark bar on his left breast, his stars in a row on it
        count, size, apart, left, proud = int(count), float(size), float(apart), float(left), float(proud)
        z = fork + float(high) * (arms - fork)
        xs = [left + (k - (count - 1) / 2) * apart for k in range(count)]
        chest = [c for c in (pal.front(his['skin'], x, z) for x in xs) if c is not None]
        if not chest:
            continue  # a narrow man has no chest so far out: the badge is left off, not hung in the air
        y = min(chest) - proud
        held = bmesh.new()
        ball(held, (left, y + size * 0.2, z), ((count * apart + size) / 2 + size * 0.4, size * 0.5, size * 1.6), 0, 24, 10)
        for x in xs:
            ball(held, (x, y - size * 0.45, z), (size * 0.8, size * 0.5, size * 0.8), 1)
        out.append((placed(scene, 'badge', held, [toned('badge-bar', '#1c1712', 0.5), toned('badge', colour, 0.2)]), 'DEF-spine.003'))
    for wide, deep, tall, colour in of('epaulette', look):
        for side in ('L', 'R'):
            at = joint(rig, 'DEF-upper_arm.%s' % side)
            crest = his['skin'].ray_cast(Vector((at.x * 0.92, at.y, at.z + 0.5)), -Z, 1.0)[0]
            held = bmesh.new()
            ball(held, (crest.x, crest.y, crest.z + float(tall) * 0.6), (float(wide), float(deep), float(tall)))
            out.append((placed(scene, 'epaulette-%s' % side, held, [toned('epaulette', colour, 0.3)]), 'DEF-shoulder.%s' % side))
    return out


def seams(heights):
    """A boot's own markings - the seams the designer drew round it, each a ring of piping, so
    far more of its points at that height than just above and below it: their heights, from
    the ground up (the table's `seam` row: the slice read, how much fuller than its
    surroundings a marking is, how far round it to look, and where to start and stop)."""
    slice_, fuller, around, low, under_top = (float(cell) for cell in table.one(pal.rows(), 'seam'))
    crown = max(heights)
    steps = [low + k * slice_ for k in range(int((crown - under_top - low) / slice_) + 1)]
    count = [sum(1 for z in heights if abs(z - at) < slice_ / 2) for at in steps]
    near = int(around / slice_)
    found = []
    for k, at in enumerate(steps):
        side = sorted(count[max(0, k - near):k] + count[k + 1:k + 1 + near])
        if side and count[k] >= fuller * side[len(side) // 2] and count[k] == max(count[max(0, k - 2):k + 3]):
            if not found or at - found[-1] > around:
                found.append(at)
    return found


def marked(heights, word):
    """Where a boot is cut on its markings (`seam-N`: the Nth up from the ground): just over
    that marking, so its piping stays on as the boot's new top edge."""
    found = seams(heights)
    nth = int(word.split('-')[1])
    if nth > len(found):
        raise SystemExit('pal: the boot has %d markings, no %s (%s)' % (len(found), word, ', '.join('%.3f' % z for z in found)))
    keep = float(table.one(pal.rows(), 'seam-keep')[0])
    print('pal: boot markings at %s; cut on the %s, at %.3f' % (', '.join('%.3f' % z for z in found), word, found[nth - 1] + keep), flush=True)
    return found[nth - 1] + keep


def boots(scene, his, row):
    """The designer's boot on each foot. Set by the foot's own measure: its middle on the
    foot's middle, heel on heel, sole on the ground; made as wide as his foot and the
    leather; its leg drawn so its top comes to his knee - or, where the row gives a height to
    cut it at (metres, as the designer's boot stands), cut there and kept as it is: the high
    boot cut midway to the ankle boot's top is the fourth of shoe 14 (heel, ankle, mid, high).
    His leg inside it is hidden."""
    item, wall, top_at, inside, colour, rough, *more = row
    rig, body = his['rig'], his['body']
    kept = table.source()['work'] / item
    with bpy.data.libraries.load(str(kept), link=False) as (there, here):
        here.objects = list(there.objects)
    held = bmesh.new()
    for thing in here.objects:
        if thing.type == 'MESH':
            scene.collection.objects.link(thing)
            bpy.context.view_layer.update()
            whole = thing.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
            whole.transform(thing.matrix_world)
            held.from_mesh(whole)
            thing.to_mesh_clear()
        bpy.data.objects.remove(thing)
    if more:  # cut at a height, or on one of the boot's own markings: what stands over it goes, its rim left open as the boot's own top
        held.verts.ensure_lookup_table()
        at = marked([v.co.z for v in held.verts], more[0]) if more[0].startswith('seam') else float(more[0])
        bmesh.ops.bisect_plane(held, geom=held.verts[:] + held.edges[:] + held.faces[:], plane_co=(0.0, 0.0, at), plane_no=(0.0, 0.0, 1.0), clear_outer=True)
    boot = [v.co.copy() for v in held.verts]
    ankle, knee = joint(rig, 'DEF-foot.L').z, joint(rig, 'DEF-shin.L').z
    foot = [p for held_, p in zip(his['part'], his['fine']) if p.x > 0 and max(held_, key=lambda one: one[1])[0] in ('DEF-foot.L', 'DEF-toe.L')]
    sole = [p for p in boot if p.z < ankle]

    def span(some, axis):
        return min(p[axis] for p in some), max(p[axis] for p in some)
    (fx0, fx1), (bx0, bx1) = span(foot, 0), span(sole, 0)
    wide = (fx1 - fx0 + 2 * float(wall)) / (bx1 - bx0)
    back = span(foot, 1)[1] + float(wall) - span(sole, 1)[1]
    crown = max(p.z for p in boot)
    draw = (knee * float(top_at) - ankle) / (crown - ankle) if float(top_at) > 0 else 1.0  # no height to reach: the boot as it is
    ground = his['box'][0].z - min(p.z for p in boot)
    for v in held.verts:
        v.co = Vector(((v.co.x - (bx0 + bx1) / 2) * wide + (fx0 + fx1) / 2, v.co.y + back, (v.co.z if v.co.z < ankle else ankle + (v.co.z - ankle) * draw) + ground))
    # Its leg set round his own: its middle on his calf's middle, and made as wide as his
    # calf, what he wears on it and the leather need - both from the ankle up, eased in.
    top_z = max(v.co.z for v in held.verts)
    calf = [p for held_, p in zip(his['part'], his['fine']) if p.x > 0 and ankle + 0.05 < p.z < top_z and any(name.startswith(('DEF-shin', 'DEF-thigh')) for name, _ in held_)]
    shaft = [v.co for v in held.verts if v.co.z > ankle + 0.05]
    (lx0, lx1), (ly0, ly1), (sx0, sx1), (sy0, sy1) = span(calf, 0), span(calf, 1), span(shaft, 0), span(shaft, 1)
    shift = Vector(((lx0 + lx1 - sx0 - sx1) / 2, (ly0 + ly1 - sy0 - sy1) / 2, 0.0))
    room = float(wall) + float(inside)
    grow = max(1.0, (lx1 - lx0 + 2 * room) / (sx1 - sx0), (ly1 - ly0 + 2 * room) / (sy1 - sy0))
    axis = Vector(((lx0 + lx1) / 2, (ly0 + ly1) / 2, 0.0))
    for v in held.verts:
        ease = min(max((v.co.z - ankle) / 0.08, 0.0), 1.0)
        ease = ease * ease * (3 - 2 * ease)
        moved = v.co + shift * ease
        v.co = Vector((axis.x + (moved.x - axis.x) * (1 + (grow - 1) * ease), axis.y + (moved.y - axis.y) * (1 + (grow - 1) * ease), moved.z))
    look = toned('boot', colour, rough)
    left = placed(scene, 'boot-L', held, [look])
    right = bpy.data.objects.new('boot-R', left.data.copy())
    right.data.transform(Matrix.Scale(-1.0, 4, X))
    right.data.flip_normals()
    scene.collection.objects.link(right)
    # His leg inside a boot is not shown: from the boot's top down, less a hand's breadth.
    top = ankle + (crown - ankle) * draw + ground - 0.03
    hidden = body.vertex_groups.new(name='pal-shod')
    hidden.add([index for index, (held_, p) in enumerate(zip(his['part'], his['fine'])) if p.z < top and max(held_, key=lambda one: one[1])[0].startswith(('DEF-foot', 'DEF-toe', 'DEF-shin', 'DEF-thigh'))], 1.0, 'REPLACE')
    mask = body.modifiers.new('shod', 'MASK')
    mask.vertex_group, mask.invert_vertex_group = hidden.name, True
    fact = {'foot': (fx1 - fx0, span(foot, 1)[1] - span(foot, 1)[0]), 'boot': (bx1 - bx0, span(sole, 1)[1] - span(sole, 1)[0]), 'wide': wide, 'draw': draw, 'top': top + 0.03, 'knee': knee,
            'calf': (lx1 - lx0, ly1 - ly0), 'shaft': (sx1 - sx0, sy1 - sy0), 'grow': grow, 'shift': shift.length}
    return [(left, 'DEF-shin.L.001'), (right, 'DEF-shin.R.001')], fact


def skirt(scene, his, row):
    """A coat's skirt: one piece round both his legs, hung from his hips. Its top is his own
    outline at a height over the fork of his legs, where he is still one round - found by
    looking in at him from all round - and it falls from there to its hem, widening. A coat
    cut from his skin would wrap each leg; cloth does not. It takes the colour of the look's
    `coat` (or `jacket`)."""
    top_at, hem_at, flare, thick = (float(cell) for cell in row[:4])
    fork, arms, middle = his['bind']['his'][1][0], his['bind']['his'][2][0], his['bind']['his'][1][2]
    top, hem = fork + top_at * (arms - fork), fork + hem_at * (arms - fork)
    around, heights = 96, [top + (fork - top) * k / 6 for k in range(6)]
    reach = []
    for k in range(around):  # as far out as his widest between its top and the fork: it hangs clear of his hips
        way = Vector((math.cos(2 * math.pi * k / around), math.sin(2 * math.pi * k / around), 0.0))
        hits = [his['skin'].ray_cast(Vector((0.0, middle, height)) + way * pal.FAR, -way, pal.FAR)[0] for height in heights]
        far = [(hit - Vector((0.0, middle, hit.z))).length for hit in hits if hit is not None] or [0.1]
        reach.append((far[0] + thick, max(far) + thick))  # at its top, close on his waist; below, clear of his hips
    reach = [tuple(sum(reach[(k + by) % around][which] for by in range(-3, 4)) / 7 for which in (0, 1)) for k in range(around)]  # cloth rounds a corner

    def at(u, v):
        waist, hip = reach[int(round(u * around)) % around]
        ease = min(v / 0.3, 1.0)
        out = waist + (hip - waist) * ease * ease * (3 - 2 * ease)
        return Vector((0.0, middle, top + (hem - top) * v)) + Vector((math.cos(2 * math.pi * u), math.sin(2 * math.pi * u), 0.0)) * out * (1 + flare * v)
    held = bmesh.new()
    sheet(held, at, around, 14)
    colour = next(cells[2] for cells in of('piece', his['look']) if cells[0] in ('coat', 'jacket'))
    made = placed(scene, 'skirt', held, [toned('skirt', colour, 0.75)])
    solid = made.modifiers.new('thick', 'SOLIDIFY')
    solid.thickness = 0.004
    return [made], 'DEF-spine'


def band(his, over, ease):
    """Where a hat sits on his head: the height of its band (over his brow by a share of his
    eye's height), and the band's round there - its half width, its middle and half depth
    front to back - eased out by the hat's own ease and by how thick his hair stands; and
    the top of his skull."""
    import pal_hair
    skin, point, mark = his['skin'], his['point'], his['mark']
    cut = pal_hair.cuts().get(his.get('cut') or '', {})
    ease += cut.get('top', 0.0) + cut.get('quiff', 0.0) + cut.get('curl', 0.0)
    z = mark['brow'] + mark['eye']['L']['tall'] * over
    half = pal_face.side(point, z) + ease
    fore = pal.front(skin, 0.0, z)
    aft = skin.ray_cast(Vector((0.0, pal.FAR, z)), -Y, 2 * pal.FAR)[0].y
    return z, half, (fore + aft) / 2, (aft - fore) / 2 + ease, max(p.z for p in point) + ease


def tipped(middle, deep, z, tilt):
    """A hat's tip forward: how a place of it moves when the hat is tipped `tilt` degrees
    about the front of its band."""
    pivot = Vector((0.0, middle - deep, z))
    turn = Matrix.Rotation(math.radians(tilt), 3, 'X')
    return lambda p: pivot + turn @ (Vector(p) - pivot)


def turned(held, half, deep, middle, z, profile, index=0, around=48, tilt=0.0, aside=0.0):
    """A hat's crown turned round his head: rings through its profile (each a share of the
    band's round, at a height over the band; a share of nothing closes it), tipped forward and
    moved `aside` to his left."""
    tip = tipped(middle, deep, z, tilt)
    rings = []
    for share, up in profile:
        rings.append([held.verts.new(tip((aside + half * share * math.sin(2 * math.pi * k / around), middle - deep * share * math.cos(2 * math.pi * k / around), z + up))) for k in range(1 if share == 0 else around)])
    for one, two in zip(rings, rings[1:]):
        match (len(one), len(two)):
            case (1, _):
                for k in range(around):
                    held.faces.new((one[0], two[k], two[(k + 1) % around])).material_index = index
            case (_, 1):
                for k in range(around):
                    held.faces.new((one[k], one[(k + 1) % around], two[0])).material_index = index
            case _:
                for k in range(around):
                    held.faces.new((one[k], one[(k + 1) % around], two[(k + 1) % around], two[k])).material_index = index


def peak(held, half, deep, middle, z, out, spread, droop, index=0, tilt=0.0):
    """A hat's peak: a half ring before him, `spread` degrees each side of his middle,
    standing out `out` metres and dropping `droop` at its edge."""
    tip = tipped(middle, deep, z, tilt)

    def at(u, v):
        a = math.radians(-spread + 2 * spread * u)
        return tip(((half + out * v) * math.sin(a), middle - (deep + out * v) * math.cos(a), z - droop * v * v))
    sheet(held, at, 24, 4, index)


def headgear(scene, his, made, name, looks):
    """A hat made of what was drawn, thickened, hung on his head."""
    thing = placed(scene, name, made, looks)
    solid = thing.modifiers.new('thick', 'SOLIDIFY')
    solid.thickness = 0.003
    return [thing], table.one(pal.rows(), 'carry')[0]


def domed(half, deep, middle, z, rise):
    """A dome's profile: rings rounding from the band up to its crown."""
    return [(math.cos(t * math.pi / 16), math.sin(t * math.pi / 16) * rise) for t in range(8)] + [(0.0, rise)]


def helmet(scene, his, row):
    """A steel helmet: a dome over his skull and a wide flat brim round it."""
    over, ease, dome, brim, colour = row
    z, half, middle, deep, top = band(his, float(over), float(ease))
    held = bmesh.new()
    turned(held, half, deep, middle, z, domed(half, deep, middle, z, (top - z) * float(dome)))
    turned(held, half, deep, middle, z, [(1.0 + float(brim) / half, -0.004), (1.0, 0.0)])
    return headgear(scene, his, held, 'helmet', [toned('helmet', colour, 0.35)])


def shako(scene, his, row):
    """A tall cylinder hat with a peak before him, a band of trim at its foot and a plume
    standing on its front; tipped forward a little (a kepi is a low one, tipped more)."""
    over, ease, tall, flare, out, tilt, colour, trim, plume = row
    z, half, middle, deep, top = band(his, float(over), float(ease))
    held = bmesh.new()
    tall, flare, tilt = float(tall), float(flare), float(tilt)
    turned(held, half, deep, middle, z, [(1.0, 0.0), (1.0 + flare, tall), (0.0, tall)], 0, tilt=tilt)
    turned(held, half * 1.01, deep * 1.01, middle, z, [(1.0, 0.0), (1.0 + flare * 0.15, tall * 0.15)], 1, tilt=tilt)
    peak(held, half, deep, middle, z, float(out), 70, 0.012, 1, tilt)
    looks = [toned('shako', colour, 0.5), toned('shako-trim', trim, 0.3)]
    if plume != '-':
        ball(held, tipped(middle, deep, z, tilt)((0.0, middle - deep * (1 + flare) * 0.75, z + tall + 0.045)), (0.013, 0.013, 0.045), 2)
        looks.append(toned('shako-plume', plume, 0.8))
    return headgear(scene, his, held, 'shako', looks)


def beret(scene, his, row):
    """A beret: a soft disc lying on his head, pulled to one side."""
    over, ease, aside, colour = row
    z, half, middle, deep, top = band(his, float(over), float(ease))
    held = bmesh.new()
    rise = top - z
    turned(held, half, deep, middle, z, [(1.0, 0.0), (1.22, rise * 0.55), (1.15, rise * 0.85), (0.6, rise * 1.05), (0.0, rise * 1.08)], aside=float(aside), tilt=-4)
    return headgear(scene, his, held, 'beret', [toned('beret', colour, 0.85)])


def busby(scene, his, row):
    """A tall fur hat, rounded at its top."""
    over, ease, tall, colour = row
    z, half, middle, deep, top = band(his, float(over), float(ease))
    held = bmesh.new()
    tall = float(tall)
    turned(held, half, deep, middle, z, [(1.0, 0.0), (1.10, tall * 0.5), (1.04, tall * 0.85), (0.7, tall * 0.98), (0.0, tall)])
    return headgear(scene, his, held, 'busby', [toned('busby', colour, 0.95)])


def crested(scene, his, row):
    """A crested helmet: a dome, a small peak before him and a crest from his brow over his
    head to his nape."""
    over, ease, dome, crest, colour, trim = row
    z, half, middle, deep, top = band(his, float(over), float(ease))
    held = bmesh.new()
    rise = (top - z) * float(dome)
    turned(held, half, deep, middle, z, domed(half, deep, middle, z, rise))
    peak(held, half, deep, middle, z, 0.03, 60, 0.006, 0)

    def fin(u, v):
        a = math.pi * (0.08 + 0.84 * u)  # from before him, over the top, to behind
        return Vector((0.0, middle - deep * 1.02 * math.cos(a), z + rise * math.sin(a) + float(crest) * v * math.sin(math.pi * u)))
    sheet(held, fin, 30, 3, 1)
    return headgear(scene, his, held, 'crested', [toned('crested', colour, 0.3), toned('crested-crest', trim, 0.6)])


BUILT = {'hat': hat, 'cloak': cloak, 'ruff': ruff, 'skirt': skirt, 'helmet': helmet, 'shako': shako, 'beret': beret, 'busby': busby, 'crested': crested}


def ready(his):
    """What dressing him needs of his skin as it rests, read once: its points, the bone that
    moves each, and its surface to look for places on."""
    body = his['body']
    his['fine'] = [v.co.copy() for v in body.data.vertices]
    his['part'] = parts(body)
    his['facing'] = [normal.vector.y for normal in body.data.vertex_normals]  # below 0: before him
    his['bone'] = {one.name: (one.head_local.copy(), one.tail_local - one.head_local) for one in his['rig'].data.bones}
    his['skin'] = BVHTree.FromPolygons(his['fine'], [tuple(face.vertices) for face in body.data.polygons])
    his['worn'] = {}


def dressed(his, look):
    """A look put on him: every piece of it, and what was measured. Made once a look."""
    if 'worn' not in his:
        ready(his)
    if look in his['worn']:
        return his['worn'][look]
    scene, body, rig = his['scene'], his['body'], his['rig']
    his['look'] = look
    things, fact = [], {}
    rules = {}
    for piece, pattern, start, end in of('cut', look):
        rules.setdefault(piece, []).append((pattern, float(start), float(end)))
    hems = {piece: tuple(float(cell) for cell in cells) for piece, *cells in of('level', look)}
    bands = {piece: cells for piece, *cells in of('band', look)}
    panels = {piece: tuple(float(cell) for cell in cells) for piece, *cells in of('panel', look)}
    vees = {piece: tuple(float(cell) for cell in cells) for piece, *cells in of('vee', look)}
    stripes = {piece: float(cells[0]) for piece, *cells in of('stripe', look)}
    trims = {piece: (toned('%s-%s-trim' % (look, piece), colour, 0.35), rings) for piece, colour, rings in of('trim', look)}
    for piece, thick, colour, rough in of('piece', look):
        take = chosen(his, rules[piece], hems.get(piece), panels.get(piece), vees.get(piece), stripes.get(piece))
        made = cut(scene, body, take, float(thick), toned('%s-%s' % (look, piece), colour, rough), '%s-%s' % (look, piece), trims.get(piece))
        if piece in bands:
            banded(made, *bands[piece], rough)
        things.append(made)
        fact[piece] = sum(1 for cells in take if max(cell for cell in cells if cell is not None) < 0)
    hung = list(studs(scene, his, look))
    for kind, *row in of('built', look):
        made, bone = BUILT[kind](scene, his, row)
        hung += [(thing, bone) for thing in made]
    for row in of('boot', look):
        made, fact['boot'] = boots(scene, his, row)
        hung += made
    for thing, bone in hung:
        pal_rig.held(rig, [thing], bone)
        things.append(thing)
    boot = [thing for thing in things if thing.name.startswith('boot-')]
    if boot:  # what he wears on his legs ends inside his boots, never out through them (pal_tuck)
        fact['tuck'] = pal_tuck.tucked(rig, boot, [thing for thing in things if thing not in boot])
        for thing in things:  # the tuck's cut can leave a sliver its thickness throws out
            if fact['tuck'].get(thing.name):
                held_in(thing)
    his['worn'][look] = (things, fact)
    return things, fact


def shown(his, look):
    """Only one look of his shown (None: none - him bare)."""
    for name, (things, _) in his['worn'].items():
        for thing in things:
            thing.hide_render = name != look
    for held in his['body'].modifiers:
        if held.type == 'MASK':
            held.show_render = held.show_viewport = look is not None and any(thing.name.startswith('boot') for thing in his['worn'].get(look, ([], {}))[0])
