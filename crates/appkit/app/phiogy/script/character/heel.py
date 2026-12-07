"""The heels of the boot-and-heel study (`data/character/heel.tsv`), worn as their designer
fitted them. The study file keeps each shoe beside a posed reference foot, the foot turned
about its ball by the rig's own heel control (`foot_heel_ik`), a different turn a shoe;
heel_measure.py reads that turn and where the shoe sits against the foot (heel-fit.tsv). Here
our character's feet are turned the same, by the same control, and each shoe is put in the same
place against them: made larger by as much as our foot, flat, is larger than the reference
foot, flat (one ratio for every shoe: a foot has one size), its middle on the foot's middle,
its sole as far under the foot's sole. A shoe that rises past the ankle is widened with its
height, to stand as clear of our leg as its designer had it of the reference leg (ours is the
thicker). A shoe is modelled for one foot and mirrored for the other; which, the study
tells, by the foot its sole's outline lies closer to (all of these: the left). A shoe stands
still; it is the foot that is posed into it. The skin a shoe closes over is not drawn while it is worn (the study's
foot stands beside its shoes, never in them, and a relaxed foot is wider than a pointed toe
box: the little toe stood a centimetre outside every one)."""
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import table
import usd

SIDES = ('L', 'R')
OPENING = 0.03  # metres: how far under a shoe's highest point its opening is measured (its edge is seldom level)
COVER = 0.08    # metres: how far out from the skin a shoe's wall is looked for (each leg asks its own shoe only)
THROUGH = 0.02  # metres: how far in from the skin a shoe's wall is looked for
UNDER = 'heel-under'  # the body's modifier that leaves covered skin undrawn
GROUND = 0.004  # metres: how far over a foot's lowest point it still stands on the ground
HEEL = 0.25     # the share of a foot's length, from its back, that is its heel
RISEN = 0.04    # metres: a heel's underside under this over the ground is a low shoe's: the shoe is not raised for it
ON = 0.0008     # metres: how far over the skin a sandal's strap lies
TURN = {}       # a shoe's name to how far our feet are turned in it (degrees), once it is built


def files():
    """The designer's files: `shoe` (polished), `study` and `queen` (each with a posed foot)."""
    return {which: Path(path) for which, path in table.of(table.rows('heel'), 'file')}


def studies():
    """The files with a posed foot to measure against: the file to its rig and its foot."""
    return {file: (rig, foot) for file, rig, foot in table.of(table.rows('heel'), 'study')}


def designs():
    """The table's shoes: name; the file its shape is taken from and its collections there;
    the file it is measured in, its collection there and its frame; the materials of it
    that take the wearer's colour (none named: all of it); and the height it is cut down to
    (`cut`, in its own file; none: whole)."""
    rows = table.rows('heel')
    tint = {name: set(materials) for name, *materials in table.of(rows, 'tint')}
    cut = {name: float(height) for name, height in table.of(rows, 'cut')}
    return [{'name': name, 'cut': cut.get(name), 'file': file, 'collection': [one.strip() for one in collections.split('|')], 'measured': measured, 'against': against.strip(), 'frame': int(frame), 'tint': tint.get(name)}
            for name, file, collections, measured, against, frame in table.of(rows, 'heel')]


def bare():
    """The shoes that leave the foot bare between their straps: no skin is left undrawn under them."""
    return {name for name, in table.of(table.rows('heel'), 'bare')}


def without():
    """The pieces each shoe is worn and pictured without: its collection to their names."""
    out = {}
    for collection, piece in table.of(table.rows('heel'), 'without'):
        out.setdefault(collection.strip(), set()).add(piece.strip())
    return out


def worn():
    """Who wears which: a character's key to the shoes it wears, turn about."""
    return {who: shoes for who, *shoes in table.of(table.rows('heel'), 'worn')}


def fits():
    """What heel_measure.py read off the designer's files, a shoe: the foot's turn in it
    (degrees); that foot's marks in the shoe's own file, as posed (`marks`: its toe, the
    break of its ball, its back, its lowest point, its heel's underside, its width, its
    ankle's height); the foot it is modelled for (`made`: L or R); and, where it rises past
    the ankle, its `shaft` - at shares of the way from the ankle to its edge, how much wider
    and deeper it is than the leg in it there, and where the leg stands in it."""
    rows = table.rows('heel-fit')
    names = ('turn', 'toe', 'brk', 'back', 'low', 'heel', 'wide', 'ankle')
    shaft = {}
    for name, *level in table.of(rows, 'shaft'):
        shaft.setdefault(name, []).append(tuple(map(float, level)))
    return {name: {**dict(zip(names, map(float, row))), 'made': made, 'shaft': sorted(shaft.get(name, ()))} for name, made, *row in table.of(rows, 'fit')}


def keys(name):
    """A heel's two object names, left and right (built once, shared by every wearer)."""
    safe = name.replace('-', '_')
    return 'heel_%s_left' % safe, 'heel_%s_right' % safe


def points(obj):
    """An object's points as it is shown (its modifiers and its pose applied), in the world."""
    shown = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = shown.to_mesh()
    out = [shown.matrix_world @ v.co for v in mesh.vertices]
    shown.to_mesh_clear()
    return out


def footprint(found, ankle):
    """A left foot's measures, from the points of what it is part of: every point on its side
    below the ankle (a little over it, for the instep). The same reading on the reference foot
    and on ours, so the two compare."""
    low = [p for p in found if p.x > 0 and p.z < ankle.z + 0.02]
    toe, heel = min(p.y for p in low), max(p.y for p in low if p.z < ankle.z)
    left, right = min(p.x for p in low), max(p.x for p in low)
    return {'long': heel - toe, 'wide': right - left, 'x': (left + right) / 2, 'y': (toe + heel) / 2, 'sole': min(p.z for p in low)}


def marks(found, ankle):
    """A posed left foot's marks, from the points of what it is part of (every point on its
    side below the ankle): `toe`, its front; `back`, its back; `low`, its lowest point - the
    ground; `brk`, the break of its ball - how far back it still stands on the ground; `heel`,
    its heel's underside; `wide`, its width; `ankle`, its ankle's height. The same reading on
    the designer's foot and on ours, so a shoe can be carried from the one to the other."""
    foot = [p for p in found if p.x > 0 and p.z < ankle.z]
    toe, back, low = min(p.y for p in foot), max(p.y for p in foot), min(p.z for p in foot)
    return {'toe': toe, 'back': back, 'low': low, 'brk': max(p.y for p in foot if p.z < low + GROUND),
            'heel': min(p.z for p in foot if p.y > back - HEEL * (back - toe)), 'wide': max(p.x for p in foot) - min(p.x for p in foot), 'ankle': ankle.z}


def box(found):
    """The middle (x, y) and the foot (lowest z) of a shoe's points."""
    xs, ys = [p.x for p in found], [p.y for p in found]
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, min(p.z for p in found)


def cut(at, edges, height):
    """Where a shown mesh crosses a height: the points of its section there."""
    out = []
    for a, b in edges:
        low, high = at[a], at[b]
        if (low.z - height) * (high.z - height) < 0:
            out.append(low.lerp(high, (height - low.z) / (high.z - low.z)))
    return out


def spread(found):
    """A section's width, depth and middle (x, y)."""
    xs, ys = [p.x for p in found], [p.y for p in found]
    return max(xs) - min(xs), max(ys) - min(ys), (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2


def ankle(rig, side='L'):
    """Where the ankle is, as posed."""
    bpy.context.view_layer.update()
    return rig.matrix_world @ rig.pose.bones['DEF-foot.%s' % side].head


def stood(rig, turn):
    """The feet turned about their balls by `turn` degrees, as a heel holds them - the rig's own
    heel control, one degree a degree, the toes left flat - and the body lifted and carried
    forward by as much as the ankles rose, so the legs stay as straight as they stood. The
    rig's torso is limited to its rest height (flat feet can go no higher); a heel is what
    takes it higher, so that one limit is let go here, in memory only. What the body rose."""
    bones = rig.pose.bones
    rig.data.pose_position = 'POSE'
    bones['torso'].location = (0.0, 0.0, 0.0)
    for side in SIDES:
        bones['foot_heel_ik.%s' % side].rotation_euler = (0.0, 0.0, 0.0)
    flat = ankle(rig).copy()
    for side in SIDES:
        bones['foot_heel_ik.%s' % side].rotation_euler = (math.radians(turn), 0.0, 0.0)
    moved = ankle(rig) - flat
    for limit in bones['torso'].constraints:
        if limit.type == 'LIMIT_LOCATION':
            limit.use_max_z = False
    bones['torso'].location = (0.0, moved.y, moved.z)
    bpy.context.view_layer.update()
    return moved.z


def _turned(rig, body, fit):
    """Our feet turned for a shoe, and left so: as far as the designer's foot is turned in it
    - or, a low shoe (which is not raised to meet our heel), as far as brings our heel's
    underside to the height the designer's has in it. How far (degrees)."""
    turn = fit['turn']
    if fit['heel'] - fit['low'] <= RISEN:
        least, most = 0.0, fit['turn']
        for _ in range(8):
            turn = (least + most) / 2
            stood(rig, turn)
            mark = marks(points(body), ankle(rig))
            least, most = (turn, most) if mark['heel'] - mark['low'] < fit['heel'] - fit['low'] else (least, turn)
    stood(rig, turn)
    return turn


def _cut(obj, height):
    """A piece cut down to a height (the world's): what of it stands over that is taken off -
    a solid piece closed again where it was cut, a single wall (a boot's body) left with an
    open edge there, as the designer leaves a boot's own top. False: none of it is left."""
    held, world = bmesh.new(), obj.matrix_world
    held.from_mesh(obj.data)
    solid, stands = not any(edge.is_boundary for edge in held.edges), [(world @ v.co).z for v in held.verts]
    if max(stands) > height > min(stands):
        cut = bmesh.ops.bisect_plane(held, geom=held.verts[:] + held.edges[:] + held.faces[:], plane_co=world.inverted() @ Vector((0.0, 0.0, height)),
                                     plane_no=(world.to_3x3().transposed() @ Vector((0.0, 0.0, 1.0))).normalized(), clear_outer=True)
        if solid:
            bmesh.ops.holes_fill(held, edges=[one for one in cut['geom_cut'] if isinstance(one, bmesh.types.BMEdge)])
        held.to_mesh(obj.data)
        obj.data.update()
    held.free()
    return min(stands) < height


def _joined(file, collections, cut=None):
    """A shoe's many detail meshes, appended from its file and joined into one - cut down to a
    height first, where it is given one. The files' collection names carry odd spaces
    (`'Heel 14 (Frame 16) '`); matched stripped, since a table drops them."""
    before = set(bpy.data.collections)
    with bpy.data.libraries.load(str(files()[file]), link=False) as (src, dst):
        dst.collections = [n for n in src.collections if n.strip() in collections]
    taken = [c for c in bpy.data.collections if c not in before]
    meshes = [obj for col in taken for obj in list(col.objects) if obj.type == 'MESH' and not obj.hide_render and obj.name.strip() not in without().get(col.name.strip(), ())]
    for obj in {obj for col in taken for obj in col.objects}:
        obj.parent = None
        obj.animation_data_clear()  # a piece keyed in its own file would be put back where it was keyed, each picture
        bpy.context.scene.collection.objects.link(obj)
    # A piece laid along a curve (stitching: an array of one stitch, bent round the boot) is
    # made what its modifiers make of it - joined, only the first piece's modifiers are kept.
    for obj in meshes:
        shaping = [mod for mod in obj.modifiers if mod.type != 'SUBSURF']
        if shaping:
            smooth = [(mod, mod.show_viewport) for mod in obj.modifiers if mod.type == 'SUBSURF']
            for mod, _ in smooth:
                mod.show_viewport = False
            for mod in shaping:
                mod.show_viewport = mod.show_render
            deps = bpy.context.evaluated_depsgraph_get()
            deps.update()
            obj.data = bpy.data.meshes.new_from_object(obj.evaluated_get(deps))
            for mod in shaping:
                obj.modifiers.remove(mod)
            for mod, shown in smooth:
                mod.show_viewport = shown
    meshes = [obj for obj in meshes if cut is None or _cut(obj, cut)]
    for obj in {obj for col in taken for obj in col.objects if obj.type != 'MESH' or obj not in meshes}:
        bpy.data.objects.remove(obj)
    bpy.ops.object.select_all(action='DESELECT')
    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.join()
    whole = bpy.context.view_layer.objects.active
    for col in taken:
        bpy.data.collections.remove(col)
    # The detail meshes do not all face the same way once joined: every face turned out, once.
    held = bmesh.new()
    held.from_mesh(whole.data)
    bmesh.ops.recalc_face_normals(held, faces=held.faces)
    held.to_mesh(whole.data)
    held.free()
    whole.data.update()
    return whole


def _moved(whole, change):
    """A shoe's own points, each moved in the world by `change(point)`."""
    out, back = whole.matrix_world.copy(), whole.matrix_world.inverted()
    for v in whole.data.vertices:
        v.co = back @ change(out @ v.co)
    whole.data.update()
    bpy.context.view_layer.update()


def _fitted(whole, mark, fit, limb, joint):
    """A shoe carried from the designer's foot to ours, place for place (`fit`: the designer's
    foot's marks in the shoe's own file; `mark`: ours, as posed). Along the foot the ball's
    break goes to our break, what is in front of it stretched as our toes are longer and what
    is behind it as our hindfoot is; the ground goes to our ground, and from the break back
    the shoe is raised as our heel's underside stands higher; across, it is widened as our
    foot is wider and put round the middle of the limb where it enters (the study's foot
    stands beside its shoe, not in it). Then a shaft is made as clear of our leg as the
    designer's is of theirs. `limb`: the body as shown (points, edges). What the shaft was
    widened by at its edge, across and deep (1, 1: a low shoe)."""
    front = (mark['brk'] - mark['toe']) / (fit['brk'] - fit['toe'])
    hind = (mark['back'] - mark['brk']) / (fit['back'] - fit['brk'])
    rise = (mark['heel'] - mark['low']) / (fit['heel'] - fit['low']) if fit['heel'] - fit['low'] > RISEN else 1.0
    wide = mark['wide'] / fit['wide']
    middle = box(points(whole))[0]

    def carried(p):
        back = min(max((p.y - fit['brk']) / (fit['back'] - fit['brk']), 0.0), 1.0)  # 0 at the break, 1 at the heel's back
        return type(p)((middle + (p.x - middle) * wide, mark['brk'] + (p.y - fit['brk']) * (front if p.y < fit['brk'] else hind),
                        mark['low'] + (p.z - fit['low']) + (min(p.z, fit['ankle']) - fit['low']) * back * (rise - 1)))
    _moved(whole, carried)
    at, _, _, edges = _shown(whole)
    edge = max(p.z for p in at) - OPENING
    enter = min(edge, joint.z)
    whole.location.x += spread([p for p in cut(*limb, enter) if p.x > 0])[2] - spread(cut(at, edges, enter))[2]
    bpy.context.view_layer.update()
    if not fit['shaft'] or edge <= joint.z:
        return front, hind, rise, wide, 1.0, 1.0
    # A shaft: at each share of the way from the ankle to its edge the study measured, made as
    # clear of our leg there as the study has it of the reference leg, round the leg's own
    # middle - and between those heights, between them; nothing changed at the ankle.
    at, _, _, edges = _shown(whole)
    level = []  # share, wider, deeper, moved across, moved along, the section's own middle
    for share, open_w, open_d, open_y in fit['shaft']:
        height = joint.z + share * (edge - joint.z)
        section, leg = cut(at, edges, height), [p for p in cut(*limb, height) if p.x > 0]
        if len(section) > 2 and len(leg) > 2:
            (width, depth, x, y), (leg_wide, leg_deep, leg_x, leg_y) = spread(section), spread(leg)
            level.append((share, open_w * leg_wide / width, open_d * leg_deep / depth, leg_x - x, leg_y + open_y * hind - y, x, y))
    if not level:
        return front, hind, rise, wide, 1.0, 1.0
    level.insert(0, (0.0, 1.0, 1.0, 0.0, 0.0, level[0][5], level[0][6]))

    def flared(p):
        t = (p.z - joint.z) / (edge - joint.z)
        if t <= 0:
            return p
        over = next((k for k in range(1, len(level)) if level[k][0] >= t), len(level) - 1)
        a, b = level[over - 1], level[over]
        s = min((t - a[0]) / max(b[0] - a[0], 1e-9), 1.0)
        _, wider, deeper, to_x, to_y, x, y = (a[n] + (b[n] - a[n]) * s for n in range(7))
        p.x += to_x + (p.x - x) * (wider - 1)
        p.y += to_y + (p.y - y) * (deeper - 1)
        return p
    _moved(whole, flared)
    return front, hind, rise, wide, level[-1][1], level[-1][2]


def _drawn(obj):
    """An object as a picture has it (its modifiers as they render, rounded as finely), in
    the world: its points, their normals, its faces."""
    kept = [(mod, mod.show_viewport, getattr(mod, 'levels', None)) for mod in obj.modifiers]
    for mod, _, _ in kept:
        mod.show_viewport = mod.show_render
        if mod.type == 'SUBSURF':
            mod.levels = mod.render_levels
    bpy.context.view_layer.update()
    out = _shown(obj)[:3]
    for mod, shown, levels in kept:
        mod.show_viewport = shown
        if mod.type == 'SUBSURF':
            mod.levels = levels
    return out


def _surfaced(whole, body):
    """A sandal's straps and sole kept out of the flesh: every point of it that stands in our
    foot, or nearer its skin than ON, is brought out to ON over the skin there - as the skin
    is drawn."""
    at, _, faces = _drawn(body)
    skin = BVHTree.FromPolygons(at, faces)
    count = 0

    def out(p):
        nonlocal count
        near, face, _, far = skin.find_nearest(p, THROUGH)
        if near is None or (p - near).dot(face) >= ON:
            return p
        count += 1
        return near + face * ON
    _moved(whole, out)
    return count


def _mirrored(whole, name):
    """The same shoe for the other foot: its mesh copied, mirrored in x."""
    other = whole.copy()
    other.data = whole.data.copy()
    other.name = name
    bpy.context.scene.collection.objects.link(other)
    other.scale.x *= -1
    other.location.x *= -1
    return other


def _shown(obj):
    """An object as it is shown, in the world: its points, their normals, its faces, its edges."""
    shown = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = shown.to_mesh()
    turn = shown.matrix_world.to_3x3().inverted().transposed()
    out = ([shown.matrix_world @ v.co for v in mesh.vertices], [(turn @ v.normal).normalized() for v in mesh.vertices],
           [tuple(face.vertices) for face in mesh.polygons], [tuple(edge.vertices) for edge in mesh.edges])
    shown.to_mesh_clear()
    return out


def _covered(body, left, right):
    """The body's own points that a pair of shoes closes over, as posed: a point with a shoe's
    wall just outside it, or just inside it (skin standing through the wall) - and only where
    every point beside it is the same, so the skin kept ends a ring inside the shoe's edge and
    no gap shows at the opening. Each leg is asked of its own shoe. Also how many points still
    stand through a wall at an edge, kept."""
    smooth = [(m, m.show_viewport) for m in body.modifiers if m.type == 'SUBSURF']
    for modifier, _ in smooth:
        modifier.show_viewport = False
    bpy.context.view_layer.update()
    at, normal, _, edges = _shown(body)
    for modifier, was in smooth:
        modifier.show_viewport = was
    inside, through, low = set(), set(), set()
    for shoe, side in ((left, 1), (right, -1)):
        found, _, faces, _ = _shown(shoe)
        tree, top = BVHTree.FromPolygons(found, faces), max(p.z for p in found)
        for i, (p, n) in enumerate(zip(at, normal)):
            if p.x * side <= 0 or p.z > top:
                continue
            low |= {i} if p.z < top - OPENING else set()
            over = tree.ray_cast(p + n * 0.0002, n, COVER)[0] is not None
            under = tree.ray_cast(p - n * 0.0002, -n, THROUGH)[0] is not None
            if over or under:
                inside.add(i)
            if under and not over:
                through.add(i)
    beside = {}
    for a, b in edges:
        beside.setdefault(a, []).append(b)
        beside.setdefault(b, []).append(a)
    # Skin standing outside a wall is never drawn - the wall is what shows there - nor, well
    # under the shoe's opening, the skin right beside it (rounded, it stands out there too).
    covered = {i for i in inside if all(j in inside for j in beside.get(i, ()))} | through | {j for i in through for j in beside.get(i, ()) if j in low}
    return sorted(covered), len(through)


def under(body, name):
    """The skin a heel closes over, left undrawn while it is worn (`name` none: all drawn)."""
    mask = body.modifiers[UNDER]
    mask.vertex_group = 'under-%s' % name if name else ''
    mask.show_viewport = mask.show_render = bool(name)
    bpy.context.view_layer.update()


def masked(body):
    """The body's mask that leaves the skin under a worn shoe undrawn: made once, first of its
    modifiers, nothing hidden yet."""
    if UNDER not in body.modifiers:
        mask = body.modifiers.new(UNDER, 'MASK')
        mask.mode, mask.invert_vertex_group = 'VERTEX_GROUP', True
        body.modifiers.move(len(body.modifiers) - 1, 0)
    under(body, None)


def build(scene, rig, body):
    """Every heel of the table, in the scene, on both feet, each a part of the `clothing`
    folder (file `heel-<name>`, beside the file's own `shoe`): each fitted with the feet turned
    as that heel turns them, and the skin it closes over marked on the body (a group a heel,
    read by one mask, first of the body's modifiers). The feet are left flat again."""
    parts, fit = [], fits()
    masked(body)
    for design in designs():
        name = design['name']
        under(body, None)
        TURN[name] = _turned(rig, body, fit[name])
        at, _, _, edges = _shown(body)
        left = _joined(design['file'], design['collection'], design['cut'])
        _owned(left, design['tint'])
        if fit[name]['made'] == 'R':  # modelled for the right foot: its mirror is the left shoe
            left.scale.x = -left.scale.x
            bpy.context.view_layer.update()
        grown = _fitted(left, marks(at, ankle(rig)), fit[name], (at, edges), ankle(rig))
        lifted = _surfaced(left, body) if name in bare() else 0
        left_key, right_key = keys(name)
        left.name = left_key
        right = _mirrored(left, right_key)
        for obj in (left, right):
            obj['folder'], obj['heel'] = 'clothing', name
            parts.append({'folder': 'clothing', 'file': 'heel-%s' % name, 'key': obj.name, 'level': '0', 'object': obj.name})
        covered, through = ([], 0) if name in bare() else _covered(body, left, right)
        body.vertex_groups.new(name='under-%s' % name).add(covered, 1.0, 'REPLACE')
        print('heel %-9s feet turned %4.1f deg; toe box %.3f, hind %.3f, heel raised %.3f, width %.3f of the original; shaft %.3f across %.3f deep at its edge; %d skin points covered, %d through; %d points brought out of the flesh' % (
            name, TURN[name], *grown, len(covered), through, lifted))
    under(body, None)
    stood(rig, 0.0)
    return parts


def _owned(whole, tint):
    """A joined shoe's materials set for wearing: the ones that take the wearer's colour
    (`tint`; none named: all of them) left empty and remembered, the rest each a plain
    material of its own colour as its file shades it."""
    if not len(whole.data.materials):
        whole.data.materials.append(None)
    taken = []
    for index, material in enumerate(whole.data.materials):
        if material is None or tint is None or material.name in tint:
            whole.data.materials[index] = None
            taken.append(index)
            continue
        shade = next((node for node in material.node_tree.nodes if node.type == 'BSDF_PRINCIPLED'), None) if material.node_tree else None
        own = bpy.data.materials.new('heel-own-%s' % material.name)
        own.diffuse_color = tuple(shade.inputs['Base Color'].default_value) if shade else material.diffuse_color
        own.roughness = shade.inputs['Roughness'].default_value if shade else material.roughness
        whole.data.materials[index] = own
    whole['tint'] = taken


def coloured(obj, hexcolour, roughness=0.35):
    """A shoe a character wears, in its dress's own colour where it takes one: a fresh
    material each render (Workbench's `VERTEX` view keeps showing a material's first-ever
    colour after that)."""
    fresh = bpy.data.materials.new('heel-worn')
    fresh.diffuse_color = (*usd.hexed(hexcolour), 1.0)
    fresh.roughness = roughness
    for index in obj['tint']:
        obj.data.materials[index] = fresh
    return fresh


def plain(obj, fresh):
    """A shoe with the wearer's colour taken off it again."""
    for index in obj['tint']:
        obj.data.materials[index] = None
    bpy.data.materials.remove(fresh)
