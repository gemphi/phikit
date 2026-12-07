"""His rig (data/character/pal.tsv). The designer's mannequin file has his body bare of any
rig; the designer's rigged men's file has the same kind of body with a rig and weights. That
rig is carried onto him by measure: both bodies stand in the same pose, the same places are
measured on each (the ground, the fork of the legs, the arms' height, the crown; a foot, a
leg, an arm, the head's place), and every joint of the designer's rig, and every point of
the designer's weighted body, is moved from where it lies between those places on the one
to where it lies between them on the other. His skin then takes its weights from the nearest
of the carried body's. The designer's files are only read."""
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import pal
import table

Z = Vector((0.0, 0.0, 1.0))
NEAR = 0.01    # metres: how thick a slice of a body is taken to read its middle
BONE = 'DEF-'  # the bones that move a skin begin so, in the designer's rig


def sliced(point, axis, at, few=8):
    """The points of a body in a slice across an axis at a place: as thin a slice as holds
    a few of them."""
    thick = NEAR
    while True:
        found = [p for p in point if abs(p[axis] - at) < thick]
        if len(found) >= few:
            return found
        thick *= 2


def measures(point, skin):
    """A standing body's own places: for each of four heights (the ground, the fork of its
    legs, its arms, its crown) the height, how far from its middle its measure lies there
    (a foot's middle, a leg's, its fingertips, again its fingertips), and how far forward."""
    ground, crown = min(p.z for p in point), max(p.z for p in point)
    span = max(p.x for p in point)
    share = pal.number('arm-at')
    arm = sliced(point, 0, span * share)
    arm_z, arm_y = (min(p.z for p in arm) + max(p.z for p in arm)) / 2, (min(p.y for p in arm) + max(p.y for p in arm)) / 2
    trunk = sliced(point, 2, (ground + arm_z) / 2)
    middle = sum(p.y for p in trunk) / len(trunk)
    fork = skin.ray_cast(Vector((0.0, middle, ground - 0.1)), Z, crown)[0].z
    foot = [p for p in point if p.x > 0 and p.z < ground + 3 * NEAR]
    leg = [p for p in point if p.x > 0 and fork - 6 * NEAR < p.z < fork - 2 * NEAR]
    head = [p for p in point if p.z > crown - 5 * NEAR]

    def mid(some, axis):
        return (min(p[axis] for p in some) + max(p[axis] for p in some)) / 2
    return [(ground, mid(foot, 0), mid(foot, 1)), (fork, mid(leg, 0), mid(leg, 1)), (arm_z, span, arm_y), (crown, span, mid(head, 1))]


def carrier(theirs, his):
    """The move from one body's places to another's: a point keeps its share of the way
    between two heights, its distance from the middle grows as the measure there does, and
    it goes forward as the measure there does."""
    def at(z):
        k = next((n for n in range(1, len(theirs) - 1) if z < theirs[n][0]), len(theirs) - 1)
        return k, (z - theirs[k - 1][0]) / (theirs[k][0] - theirs[k - 1][0])

    def carried(p):
        k, share = at(p.z)
        (z0, x0, y0), (z1, x1, y1) = his[k - 1], his[k]
        (_, a0, b0), (_, a1, b1) = theirs[k - 1], theirs[k]
        held = min(max(share, 0.0), 1.0)  # past the ground or the crown the last measure holds
        wide = (x0 / a0) + (x1 / a1 - x0 / a0) * held
        forward = (y0 - b0) + ((y1 - b1) - (y0 - b0)) * held
        return Vector((p.x * wide, p.y + forward, z0 + (z1 - z0) * share))
    return carried


def tree(point, mesh):
    return BVHTree.FromPolygons(point, [tuple(face.vertices) for face in mesh.polygons])


def parent_of(bone, known):
    """The bone of ours a designer's bone hangs from: the nearest above it that moves the
    skin, or that such a bone is named after."""
    above = bone.parent
    while above is not None:
        for name in (above.name, BONE + above.name.split('-', 1)[-1]):
            if name in known and name != bone.name:
                return name
        above = above.parent
    return None


def bound(scene, body):
    """His rig made and his skin bound to it. The rig, and what was measured."""
    files = {key: table.place(where) / name for key, where, name in table.of(pal.rows(), 'file')}
    file, name = table.one(pal.rows(), 'rig')
    model = pal.fetched(files[file], [name])[0]
    scene.collection.objects.link(model)
    theirs = next(held.object for held in model.modifiers if held.type == 'ARMATURE')
    bpy.context.view_layer.update()
    # The designer's body as it rests (its mesh's own points), and his.
    rest = [model.matrix_world @ v.co for v in model.data.vertices]
    mine = [body.matrix_world @ v.co for v in body.data.vertices]
    a, b = measures(rest, tree(rest, model.data)), measures(mine, tree(mine, body.data))
    carried = carrier(a, b)
    moved = [carried(p) for p in rest]
    near = tree(moved, model.data)
    # His skin's weights: each point's, those of the nearest face of the carried body, its
    # corners counting the more the nearer they lie.
    group = [one.name for one in model.vertex_groups]
    weight = [{group[held.group]: held.weight for held in v.groups if held.weight > 0} for v in model.data.vertices]
    for word in group:
        body.vertex_groups.new(name=word)
    far = 0.0
    for index, p in enumerate(mine):
        _, _, face, away = near.find_nearest(p)
        far = max(far, away)
        total = {}
        for corner in model.data.polygons[face].vertices:
            pull = 1.0 / ((moved[corner] - p).length + 1e-6)
            for word, value in weight[corner].items():
                total[word] = total.get(word, 0.0) + value * pull
        whole = sum(total.values()) or 1.0
        for word, value in total.items():
            body.vertex_groups[word].add([index], value / whole, 'REPLACE')
    # His rig: the designer's skin-moving bones, each joint carried.
    bones = {bone.name: bone for bone in theirs.data.bones if bone.name in group}
    data = bpy.data.armatures.new('pal-rig')
    rig = bpy.data.objects.new('pal-rig', data)
    scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    to_world = theirs.matrix_world
    for word, bone in bones.items():
        made = data.edit_bones.new(word)
        made.head, made.tail = carried(to_world @ bone.head_local), carried(to_world @ bone.tail_local)
        made.align_roll(to_world.to_3x3() @ bone.matrix_local.to_3x3().col[2])
    above = {word: parent_of(bone, bones) for word, bone in bones.items()}
    for word, over in above.items():
        if over is not None:
            data.edit_bones[word].parent = data.edit_bones[over]
    bpy.ops.object.mode_set(mode='OBJECT')
    hold = body.modifiers.new('rig', 'ARMATURE')
    hold.object = rig
    bpy.data.objects.remove(model)
    bpy.data.orphans_purge(do_recursive=True)
    bpy.context.view_layer.update()
    return rig, {'theirs': a, 'his': b, 'far': far, 'bone': len(above), 'loose': [word for word, over in above.items() if over is None]}


def held(rig, things, bone):
    """Things that go with one bone of his, whole (what he wears on his head; a boot): hung
    on the bone where they stand on him at rest, whatever pose he is in."""
    from mathutils import Matrix
    seat = rig.matrix_world @ rig.data.bones[bone].matrix_local @ Matrix.Translation((0.0, rig.data.bones[bone].length, 0.0))  # a thing hangs from a bone's far end
    for thing in things:
        was = thing.matrix_world.copy()
        thing.parent, thing.parent_type, thing.parent_bone = rig, 'BONE', bone
        thing.matrix_parent_inverse = seat.inverted()
        thing.matrix_basis = was


def struck(rig, pose):
    """A pose struck (the table's `aim` rows of that name): each bone named is turned the
    shortest way to point where its row says (+x his left, -y before him, +z up), the bones
    nearer his middle first; every other bone rests."""
    for bone in rig.pose.bones:
        bone.rotation_mode = 'QUATERNION'
        bone.rotation_quaternion, bone.location = (1.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()
    aimed(rig, {bone: Vector((float(x), float(y), float(z))) for name, bone, x, y, z in table.of(pal.rows(), 'aim') if name == pose})


def aimed(rig, aims):
    """Bones turned the shortest way to point along given ways (world: +x his left as he
    stands, -y before him, +z up), the bones nearer his middle first; the rest as they are."""
    aims = {bone: Vector(way).normalized() for bone, way in aims.items()}
    missing = [bone for bone in aims if bone not in rig.pose.bones]
    if missing:
        raise SystemExit('pal: no bone %s' % ', '.join(missing))
    for bone in sorted(aims, key=lambda word: len(rig.pose.bones[word].parent_recursive)):
        held_ = rig.pose.bones[bone]
        now = held_.matrix.to_3x3()
        turn = now.col[1].rotation_difference(aims[bone]).to_matrix()
        fresh = (turn @ now).to_4x4()
        fresh.translation = held_.matrix.translation
        held_.matrix = fresh
        bpy.context.view_layer.update()
