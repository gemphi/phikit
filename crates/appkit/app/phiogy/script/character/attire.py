"""The clothes of the designer's look files, worn by our character (data/character/attire.tsv).

The designer's pieces are low cages on a mannequin with its own rig. The mannequin is not our
character, but both rigs name the bones the clothes are weighted to alike, so a piece is
brought across in three steps, all at rest:
  carried   every point goes with the limb bones it is weighted to, from where each lies in
            the mannequin to where it lies in ours (its length too) - and, for its weight on
            the trunk, by the trunk itself: by the heights both bodies have and their skins'
            outlines (torso.py), since the two rigs split the spine at different places;
  set       the mannequin's own skin is carried the same way, and each fitted point of the
            piece is moved as its nearest spot of that skin must move to lie on ours; what
            hangs free of the body moves as what it hangs from, so pleats, tiers and hems stay
            as the designer drew them;
  eased     nothing is left inside our skin, or closer to it than the table's ease.
It keeps its weights and is bound to our rig, so it poses with her. A piece may be cut first
(the table's `above`, `below`, `within`): the looks the designer left undone are made of the
done ones. A piece the designer left broken, or nobody modelled, is made to measure on her
instead (tailor.py); a look wears either kind alike."""
import bpy
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

import table
import tailor
import torso
import usd

AXES = (Vector((1.0, 0.0, 0.0)), Vector((0.0, 1.0, 0.0)), Vector((0.0, 0.0, 1.0)))
NEAR = 0.5  # metres: how far a skin is looked for from a point
UNDER = 'attire-under'  # the body's modifier that leaves skin under a look undrawn
LAYER = 0.05  # metres: how far from a point of an outer piece the pieces under it are looked for
SHARE = 0.6   # how much of a cage point's raising the points beside it take


def rows():
    return table.rows('attire')


def pieces():
    """The table's pieces: name to its file, its object there, and how it is cut."""
    return {name: {'file': file, 'object': thing, 'cut': [tuple(how.split(':')) for how in cut]} for name, file, thing, *cut in table.of(rows(), 'piece')}


def looks():
    """The looks: name to its pieces, undermost first."""
    return {name: worn for name, *worn in table.of(rows(), 'look')}


def outer():
    """The pieces worn over others."""
    return set(table.one(rows(), 'over'))


def instead():
    """The character file's own parts a look is worn in place of."""
    return set(table.one(rows(), 'instead'))


def number(word):
    return float(table.one(rows(), word)[0])


def _brought(file, wanted):
    """A file's rig, its body and the objects wanted, appended (once a file, a run)."""
    path = dict(table.of(rows(), 'file'))[file]
    rig, body = dict((which, (a, b)) for which, a, b in table.of(rows(), 'mannequin'))[file]
    names = {rig, body} | set(wanted)
    with bpy.data.libraries.load(path, link=False) as (there, here):
        here.objects = [name for name in there.objects if name in names]
    by = {}
    for obj in here.objects:  # a name already in this file comes in numbered: told by what it was asked as
        asked = next(name for name in names if obj.name == name or (obj.name.startswith(name) and obj.name[len(name):].lstrip('.').isdigit()))
        by[asked] = obj
    return by[rig], by[body], {name: by[name] for name in wanted}


def square(head, tail):
    """The way of the world a bone lies least along: what its frame is squared from."""
    y = (tail - head).normalized()
    return min(AXES, key=lambda axis: abs(y.dot(axis)))


def frame(head, tail, ref):
    """A bone's own frame from where it lies alone (not its roll, which two rigs need not
    share): y along it, x and z square to it from `ref` - the same for a bone in both rigs,
    so the two frames of it are turned alike."""
    y = (tail - head).normalized()
    x = y.cross(ref).normalized()
    z = x.cross(y).normalized()
    out = Matrix((x, y, z)).transposed().to_4x4()
    out.translation = head
    return out


def crossing(theirs, ours):
    """For every bone both rigs have: what takes a point from where it lies by that bone in
    the mannequin to where it lies by it in ours, the bone's length with it."""
    out = {}
    for bone in theirs.data.bones:
        mine = ours.data.bones.get(bone.name)
        if mine is None:
            continue
        stretch, ref = Matrix.Diagonal((1.0, mine.length / bone.length, 1.0, 1.0)), square(bone.head_local, bone.tail_local)
        out[bone.name] = frame(mine.head_local, mine.tail_local, ref) @ stretch @ frame(bone.head_local, bone.tail_local, ref).inverted()
    return out


def weighed(obj, mesh, known, still=None):
    """Each point's weights on the bones both rigs have, summing to one (a point on none:
    none). `still` (a height, the starts of bones' names): a point under that height does not
    go with those bones, where it has others to go with - a coat's skirt hangs from the body,
    whatever the arms do."""
    name = {group.index: group.name for group in obj.vertex_groups}
    out = []
    for v in mesh.vertices:
        held = [(name[w.group], w.weight) for w in v.groups if w.weight > 0 and name.get(w.group) in known]
        if still and v.co.z < still[0]:
            held = [(bone, weight) for bone, weight in held if not bone.startswith(still[1])] or held
        whole = sum(weight for _, weight in held)
        out.append([(bone, weight / whole) for bone, weight in held] if whole > 0 else [])
    return out


def carried(points, weights, cross, trunk, edges, even):
    """Points gone from the mannequin to ours (a point on no bone stays): by each limb bone
    they are weighted to, and - for their weight on the trunk's bones (`trunk`: the starts of
    those bones' names, the mannequin's form, ours) - by the trunk itself (torso.py). How far
    each goes is then evened out along the piece `even` times, so no fold of it is broken
    where two ways of going meet."""
    names, theirs, ours = trunk
    out = []
    for p, held in zip(points, weights):
        at, whole = Vector((0.0, 0.0, 0.0)), 0.0
        for bone, weight in held:
            if bone.startswith(names):
                whole += weight
            else:
                at += weight * (cross[bone] @ p)
        out.append((at + whole * torso.through(theirs, ours, p) if whole else at) if held else p.copy())
    move = [b - a for a, b in zip(points, out)]
    beside = [[] for _ in points]
    for a, b in edges:
        beside[a].append(b)
        beside[b].append(a)
    for _ in range(even):
        move = [(move[i] + sum((move[j] for j in beside[i]), Vector((0.0, 0.0, 0.0)))) / (1 + len(beside[i])) for i in range(len(points))]
    return [p + by for p, by in zip(points, move)]


def _cage(obj, cut):
    """A piece's own cage, in its file's rest space: what its modifiers make of it but for its
    rounding and its binding (a half is mirrored whole), then cut as the table says."""
    bpy.context.scene.collection.objects.link(obj)
    for mod in obj.modifiers:
        mod.show_viewport = mod.type not in ('ARMATURE', 'SUBSURF', 'MULTIRES')
    deps = bpy.context.evaluated_depsgraph_get()
    deps.update()
    shown = obj.evaluated_get(deps)
    mesh = bpy.data.meshes.new_from_object(shown)
    mesh.transform(shown.matrix_world)
    bpy.context.scene.collection.objects.unlink(obj)
    held = bmesh.new()
    held.from_mesh(mesh)
    axis = {'x': Vector((1, 0, 0)), 'y': Vector((0, 1, 0)), 'z': Vector((0, 0, 1))}
    for how, along, at in cut:
        way, at = axis[along], float(at)
        planes = {'above': [(way * at, way, True)], 'below': [(way * at, way, False)],
                  'within': [(way * at, way, False), (way * -at, way, True)]}[how]
        for spot, normal, keep_over in planes:
            geom = held.verts[:] + held.edges[:] + held.faces[:]
            bmesh.ops.bisect_plane(held, geom=geom, plane_co=spot, plane_no=normal, clear_inner=keep_over, clear_outer=not keep_over)
    held.to_mesh(mesh)
    held.free()
    mesh.update()
    return mesh


def _skin(rig, things):
    """Our skin at rest, as it is made (its own shape on, its rig at rest), one surface: the
    tree of it."""
    was, rig.data.pose_position = rig.data.pose_position, 'REST'
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    at, faces = [], []
    for thing in things:
        shown = thing.evaluated_get(deps)
        mesh = shown.to_mesh()
        base = len(at)
        at += [shown.matrix_world @ v.co for v in mesh.vertices]
        faces += [tuple(base + i for i in face.vertices) for face in mesh.polygons]
        shown.to_mesh_clear()
    rig.data.pose_position = was
    bpy.context.view_layer.update()
    return BVHTree.FromPolygons(at, faces)


def _set(points, edges, theirs, ours, ease, settle, fit, hang):
    """A carried piece set on our skin. `theirs`: the mannequin's skin, carried; `ours`: our
    own. Only what is fitted - a point within `fit` of the mannequin's skin - moves as its
    nearest spot of that skin must to lie on ours (evened out along the piece). What hangs
    free of the body moves as what it hangs from does: the move spreads from the fitted
    points along the piece, each free point taking the mean of the points beside it, so a
    pleat, a tier, a hem keep the shape the designer gave them. A loose part with nothing
    fitted (a ruffle sewn to a sleeve) moves whole, as the nearest fitted point does. Then
    nothing fitted is left nearer our skin than `ease`."""
    count, zero = len(points), Vector((0.0, 0.0, 0.0))
    beside = [[] for _ in points]
    for a, b in edges:
        beside[a].append(b)
        beside[b].append(a)
    move, fitted = [None] * count, set()
    for i, p in enumerate(points):
        spot, _, _, far = theirs.find_nearest(p, NEAR)
        if spot is not None and far <= fit:
            onto = ours.find_nearest(spot, NEAR)[0]
            if onto is not None:
                move[i] = onto - spot
                fitted.add(i)
    for _ in range(settle):  # evened out among the fitted
        move = [(move[i] + sum((move[j] for j in beside[i] if j in fitted), zero)) / (1 + sum(1 for j in beside[i] if j in fitted)) if i in fitted else None for i in range(count)]
    # Spread outward from the fitted, ring by ring, then let every free point settle to the
    # mean of the points beside it.
    edge = set(fitted)
    while edge:
        ring = {j for i in edge for j in beside[i] if move[j] is None}
        for j in ring:
            known = [move[k] for k in beside[j] if move[k] is not None]
            move[j] = sum(known, zero) / len(known)
        edge = ring
    free = [i for i in range(count) if i not in fitted and move[i] is not None and beside[i]]
    for _ in range(hang):
        for i in free:
            move[i] = sum((move[j] for j in beside[i]), zero) / len(beside[i])
    loose = [i for i in range(count) if move[i] is None]
    if loose:  # parts with nothing fitted: each whole, as the nearest fitted point moves
        known = KDTree(len(fitted) or 1)
        for i in fitted:
            known.insert(points[i], i)
        known.balance()
        seen = set()
        for i in loose:
            if i in seen:
                continue
            part, stack = [i], [i]
            seen.add(i)
            while stack:
                for j in beside[stack.pop()]:
                    if j not in seen:
                        seen.add(j)
                        part.append(j)
                        stack.append(j)
            middle = sum((points[j] for j in part), zero) / len(part)
            by = move[known.find(middle)[1]] if fitted else zero
            for j in part:
                move[j] = by
    out, lifted = [], 0
    for i, (p, by) in enumerate(zip(points, move)):
        at = p + by
        if i in fitted:
            spot, normal, _, _ = ours.find_nearest(at, NEAR)
            if spot is not None and (at - spot).dot(normal) < ease:
                at, lifted = spot + normal * ease, lifted + 1
        out.append(at)
    return out, lifted, len(fitted)


def build(scene, rig, things, only=None):
    """Every piece some look wears (or the ones named), in the scene, on our character: bound
    to her rig, rounded as the designer rounds it. Name to the thing."""
    table_pieces, wanted = pieces(), sorted(only if only is not None else {name for worn in looks().values() for name in worn})
    first, *rest = [things[key] for key in table.one(rows(), 'skin')]
    ours = _skin(rig, [first, *rest])
    form = torso.Form(ours, rig, number('reach'))
    print('attire: our character %s' % torso.said(form))
    ease, settle, level = number('ease'), int(number('settle')), int(number('round'))
    under_arm, *arm = table.one(rows(), 'still')
    still = (float(under_arm), tuple(arm))
    # The pieces made to measure on her (tailor.py) first: her body's own skin and weights
    # are theirs; then they are worn as the designer's are.
    sewn = [name for name in wanted if name in tailor.pieces()]
    at, _, faces, _ = _rested(rig, first)
    more_at, more_faces = [], []
    for thing in rest:
        points, _, polys, _ = _rested(rig, thing)
        more_faces += [tuple(len(more_at) + i for i in poly) for poly in polys]
        more_at += points
    measured = tailor.Body(rig, first, (at, faces), (more_at, more_faces))
    out = tailor.build(scene, measured, sewn)
    wanted = [name for name in wanted if name not in out]
    outer, beneath = set(table.one(rows(), 'over')), set(table.one(rows(), 'beneath'))
    hang_even, *hung = table.one(rows(), 'hung')
    # The pieces worn under others first; then the tops and shorts among them are one surface
    # the outer pieces are raised clear of.
    for late, file in [(late, file) for late in (False, True) for file in sorted({table_pieces[name]['file'] for name in wanted})]:
        mine = [name for name in wanted if table_pieces[name]['file'] == file and (name in outer) == late]
        if not mine:
            continue
        under = _layer(rig, [out[name] for name in sorted(out) if name in beneath]) if late else None
        their_rig, their_body, objects = _brought(file, {table_pieces[name]['object'] for name in mine})
        cross = crossing(their_rig, rig)
        flesh = their_body.data
        flesh_was, flesh_faces = [their_body.matrix_world @ v.co for v in flesh.vertices], [tuple(face.vertices) for face in flesh.polygons]
        trunk = (tuple(table.one(rows(), 'trunk')), torso.Form(BVHTree.FromPolygons(flesh_was, flesh_faces), their_rig, number('reach')), form)
        print('attire %s: the mannequin %s' % (file, torso.said(trunk[1])))
        flesh_at = carried(flesh_was, weighed(their_body, flesh, cross), cross, trunk, [tuple(edge.vertices) for edge in flesh.edges], 0)
        theirs = BVHTree.FromPolygons(flesh_at, flesh_faces)
        for name in mine:
            source = objects[table_pieces[name]['object']]
            cage = _cage(source, table_pieces[name]['cut'])
            weights = weighed(source, cage, cross, still)
            edges = [tuple(edge.vertices) for edge in cage.edges]
            at = carried([v.co.copy() for v in cage.vertices], weights, cross, trunk, edges, int(number('even')))
            at, lifted, fitted = _set(at, edges, theirs, ours, ease, settle, number('fit'), int(number('hang')))
            if name in beneath or name in hung:
                # A fitted piece goes with the skin it lies on - her skin's own weights, not the
                # mannequin's, whose thigh and hip part from hers when she steps and tear a hem.
                # So does a skirt that hangs from her hips (`hung`), by her trunk's and her legs'
                # skin nearest it: by the mannequin's weights a stepping leg comes through it.
                held = tailor.evened([measured.held(p, False if name in hung else None) for p in at], edges, int(hang_even if name in hung else number('skinned')))
                weights = [[(bone, weight / sum(mine.values())) for bone, weight in mine.items()] for mine in held]
            for v, p in zip(cage.vertices, at):
                v.co = p
            while cage.color_attributes:  # a picture shows a painted piece in its paint, not in the look's colour
                cage.color_attributes.remove(cage.color_attributes[0])
            cage.materials.clear()
            cage.materials.append(None)
            for face in cage.polygons:
                face.material_index, face.use_smooth = 0, True
            cage.update()
            thing = bpy.data.objects.new('attire-%s' % name, cage)
            scene.collection.objects.link(thing)
            # The cage came with the designer's own groups and weights (a mesh keeps them): left on
            # it, a group made here under a name it has is given another name, which no bone
            # answers to, and the piece goes on bending by the mannequin's weights.
            thing.vertex_groups.clear()
            groups = {bone: thing.vertex_groups.new(name=bone) for bone in sorted({bone for held in weights for bone, _ in held})}
            for index, held in enumerate(weights):
                for bone, weight in held:
                    groups[bone].add([index], weight, 'REPLACE')
            thing.modifiers.new('rig', 'ARMATURE').object = rig
            smooth = thing.modifiers.new('round', 'SUBSURF')
            smooth.levels = smooth.render_levels = level
            thing['folder'], thing['attire'] = 'clothing', name
            out[name] = thing
            raised = _cleared(rig, thing, ours, under, ease, int(number('clear')))
            print('attire %-12s %5d points, %d fitted to our skin and the rest hung from them, %d set off it, %d raised to clear it rounded; from %s of %s' % (name, len(at), fitted, lifted, raised, table_pieces[name]['object'], file))
        for obj in [their_rig, their_body, *objects.values()]:
            bpy.data.objects.remove(obj)
    return out


def _cleared(rig, thing, ours, under, ease, times):
    """A piece's cage raised until, rounded, it clears what lies under it - our skin, and
    (`under`: a tree of them, for a piece worn over others) the tops and shorts beneath it:
    each point of the rounded piece that lies in one of them, or nearer it than `ease`, raises
    the cage point nearest it by as much, outward - and the cage points beside that one by
    part of it, so an edge of the piece stays one line and no single point stands up from it.
    How many cage points were raised."""
    cage, raised = thing.data, set()
    beside = [[] for _ in cage.vertices]
    for edge in cage.edges:
        a, b = edge.vertices
        beside[a].append(b)
        beside[b].append(a)
    for _ in range(times):
        was, rig.data.pose_position = rig.data.pose_position, 'REST'
        bpy.context.view_layer.update()
        shown = thing.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mesh = shown.to_mesh()
        fine = [shown.matrix_world @ v.co for v in mesh.vertices]
        shown.to_mesh_clear()
        rig.data.pose_position = was
        near = KDTree(len(cage.vertices))
        for v in cage.vertices:
            near.insert(v.co, v.index)
        near.balance()
        push = {}
        for p in fine:
            short, way = 0.0, None
            spot, normal, _, _ = ours.find_nearest(p, NEAR)
            if spot is not None and ease - (p - spot).dot(normal) > short:
                short, way = ease - (p - spot).dot(normal), normal
            if under is not None:
                spot, normal, _, far = under.find_nearest(p, LAYER)
                if spot is not None:
                    skin = ours.find_nearest(spot, NEAR)[0]
                    out = normal if skin is None or normal.dot(spot - skin) >= 0 else -normal  # cloth faces either way: out is away from the skin
                    if ease - (p - spot).dot(out) > short:
                        short, way = ease - (p - spot).dot(out), out
            if way is not None:
                index = near.find(p)[1]
                if short > push.get(index, (0.0, None))[0]:
                    push[index] = (short, way)
        if not push:
            break
        for _ in range(2):  # shared with the points beside, falling off
            spread = dict(push)
            for index, (short, way) in push.items():
                for other in beside[index]:
                    if short * SHARE > spread.get(other, (0.0, None))[0]:
                        spread[other] = (short * SHARE, way)
            push = spread
        for index, (short, way) in push.items():
            cage.vertices[index].co += way * short * 1.25
        cage.update()
        raised |= set(push)
    bpy.context.view_layer.update()
    return len(raised)


def _layer(rig, things):
    """The pieces worn under others, rounded, at rest, as one surface (none: None)."""
    at, faces = [], []
    for thing in things:
        thing.modifiers['round'].show_viewport = True
        points, _, polys, _ = _rested_round(rig, thing)
        faces += [tuple(len(at) + i for i in poly) for poly in polys]
        at += points
    return BVHTree.FromPolygons(at, faces) if at else None


def _rested_round(rig, thing):
    """A piece at rest as it is rounded: its points, their normals, its faces, its edges."""
    was, rig.data.pose_position = rig.data.pose_position, 'REST'
    bpy.context.view_layer.update()
    shown = thing.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = shown.to_mesh()
    out = ([shown.matrix_world @ v.co for v in mesh.vertices], [v.normal.copy() for v in mesh.vertices],
           [tuple(face.vertices) for face in mesh.polygons], [tuple(edge.vertices) for edge in mesh.edges])
    shown.to_mesh_clear()
    rig.data.pose_position = was
    bpy.context.view_layer.update()
    return out


def _rested(rig, thing):
    """A thing at rest, as it is made but for its rounding and what hides parts of it: its
    points, their normals, its faces, its edges."""
    kept = [(mod, mod.show_viewport) for mod in thing.modifiers if mod.type in ('SUBSURF', 'MASK')]
    for mod, _ in kept:
        mod.show_viewport = False
    was, rig.data.pose_position = rig.data.pose_position, 'REST'
    bpy.context.view_layer.update()
    shown = thing.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = shown.to_mesh()
    out = ([shown.matrix_world @ v.co for v in mesh.vertices], [(shown.matrix_world.to_3x3() @ v.normal).normalized() for v in mesh.vertices],
           [tuple(face.vertices) for face in mesh.polygons], [tuple(edge.vertices) for edge in mesh.edges])
    shown.to_mesh_clear()
    for mod, on in kept:
        mod.show_viewport = on
    rig.data.pose_position = was
    bpy.context.view_layer.update()
    return out


def masked(rig, body, made):
    """The skin each look covers, marked on the body (a group a look, `under-<look>`, read by
    one mask): a point with cloth close outside it, or standing through cloth, where every
    point round it for the table's `ring` is so too."""
    if UNDER not in body.modifiers:
        mask = body.modifiers.new(UNDER, 'MASK')
        mask.mode, mask.invert_vertex_group = 'VERTEX_GROUP', True
        body.modifiers.move(len(body.modifiers) - 1, 0)
    under(body, None)
    cover, ring = number('cover'), int(number('ring'))
    at, normal, _, edges = _rested(rig, body)
    beside = [[] for _ in at]
    for a, b in edges:
        beside[a].append(b)
        beside[b].append(a)
    walls = {}
    for name, thing in made.items():
        thing.modifiers['round'].show_viewport = True
        points, _, faces, _ = _rested(rig, thing)
        walls[name] = BVHTree.FromPolygons(points, faces)
    for look, worn in looks().items():
        if any(name not in walls for name in worn):
            continue
        covered = {i for i, (p, n) in enumerate(zip(at, normal)) if any(
            walls[name].ray_cast(p + n * 0.0002, n, cover)[0] is not None or walls[name].ray_cast(p - n * 0.0002, -n, cover / 2)[0] is not None for name in worn)}
        for _ in range(ring):
            covered = {i for i in covered if all(j in covered for j in beside[i])}
        body.vertex_groups.new(name='under-%s' % look).add(sorted(covered), 1.0, 'REPLACE')
        print('attire %-18s %s; %d skin points under it' % (look, ' + '.join(worn), len(covered)))


def under(body, look):
    """The skin a look covers, left undrawn while it is worn (`look` none: all drawn)."""
    mask = body.modifiers[UNDER]
    mask.vertex_group = 'under-%s' % look if look else ''
    mask.show_viewport = mask.show_render = bool(look)


def coloured(thing, hexcolour, roughness=0.6):
    """A piece in a look's colour: a fresh material each picture (see heel.coloured)."""
    fresh = bpy.data.materials.new('attire-worn')
    fresh.diffuse_color = (*usd.hexed(hexcolour), 1.0)
    fresh.roughness = roughness
    thing.data.materials[0] = fresh
    return fresh


def plain(thing, fresh):
    """A piece with a look's colour taken off it again."""
    thing.data.materials[0] = None
    bpy.data.materials.remove(fresh)
