"""Each outfit in the eight runway poses of the client's pose study (data/character/runway.tsv).

    python -I runway.py [look ...] [pose ...]   no look named: every look of attire.tsv;
                                                no pose named: every pose of the table

A look is dressed exactly as its standing pictures are (colourway.py does it, and hands each
dressed figure here in place of taking those); then she strikes each pose (act.py strikes it)
and is pictured, into the work folder's `runway/<look>/<look>-<pose>.png`. What she wears
must go with her: her clothes are bound to her rig already; a shoe set down on her standing
foot is bound to her leg for the poses (a copy - the one the standing pictures use is left as
it is), and a loose thing - a necklace, a cuff, an earring - rides the bone nearest it. All
of it is put back after, so the next figure is dressed from the same start."""
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import act
import attire
import colourway
import heel
import table


ONLY = set()  # the poses named on the command line; none: every pose


def rows():
    return table.rows('runway')


def poses():
    """The table's poses, in its order: name to its rows, by what they do."""
    out = {}
    for row in rows():
        if row[0] in act.KIND:
            out.setdefault(row[1], {kind: [] for kind in act.KIND})[row[0]].append(row[2:])
    return out


def stood(thing):
    """A thing's points as she now stands, as it is made but for its rounding and what hides
    parts of it."""
    kept = [(mod, mod.show_viewport) for mod in thing.modifiers if mod.type in ('SUBSURF', 'MASK')]
    for mod, _ in kept:
        mod.show_viewport = False
    bpy.context.view_layer.update()
    shown = thing.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = shown.to_mesh()
    out = [shown.matrix_world @ v.co for v in mesh.vertices]
    shown.to_mesh_clear()
    for mod, on in kept:
        mod.show_viewport = on
    bpy.context.view_layer.update()
    return out


def followed(scene, rig, body, skin, thing, times):
    """A copy of a thing set down on her as she stands, bound to her rig: each point takes
    the weights of the skin nearest it, and its place at rest is the one her bones bring to
    where it now is. `skin`: her body's points as she stands, and a tree of them."""
    at, near = skin
    names = {group.index: group.name for group in body.vertex_groups}
    twin = thing.copy()
    twin.data = thing.data.copy()
    twin.name = '%s-posed' % thing.name
    scene.collection.objects.link(twin)
    goal = [thing.matrix_world @ v.co for v in twin.data.vertices]
    held = [{names[w.group]: w.weight for w in body.data.vertices[near.find(p)[1]].groups if w.weight > 0 and names[w.group].startswith('DEF-')} for p in goal]
    turn = {bone.name: rig.matrix_world @ bone.matrix @ rig.data.bones[bone.name].matrix_local.inverted() @ rig.matrix_world.inverted() for bone in rig.pose.bones if bone.name.startswith('DEF-')}
    zero = Matrix.Diagonal((0.0, 0.0, 0.0, 0.0))
    back = []
    for mine in held:
        whole = sum(mine.values())
        back.append(sum((turn[bone] * (weight / whole) for bone, weight in mine.items()), zero).inverted())
    twin.parent = None
    twin.matrix_world = Matrix.Identity(4)
    for v, p, undo in zip(twin.data.vertices, goal, back):
        v.co = undo @ p
    twin.vertex_groups.clear()
    groups = {bone: twin.vertex_groups.new(name=bone) for bone in sorted({bone for mine in held for bone in mine})}
    for index, mine in enumerate(held):
        whole = sum(mine.values())
        for bone, weight in mine.items():
            groups[bone].add([index], weight / whole, 'REPLACE')
    bound = twin.modifiers.new('rig', 'ARMATURE')
    bound.object = rig
    twin.modifiers.move(len(twin.modifiers) - 1, 0)
    for _ in range(times):  # brought back onto where it was set down
        for v, p, now, undo in zip(twin.data.vertices, goal, stood(twin), back):
            v.co += undo.to_3x3() @ (p - now)
        twin.data.update()
    return twin


def nearest(rig, bones, spot):
    """The bone, of those whose names begin so, nearest a place as she stands."""
    def far(bone):
        head, tail = rig.matrix_world @ bone.head, rig.matrix_world @ bone.tail
        along = min(max((spot - head).dot(tail - head) / max((tail - head).length_squared, 1e-12), 0.0), 1.0)
        return (spot - (head + (tail - head) * along)).length
    return min((bone for bone in rig.pose.bones if bone.name.startswith(bones)), key=far).name


def hung(rig, thing, bone):
    """A thing hung on a bone where it now is."""
    world = thing.matrix_world.copy()
    thing.parent, thing.parent_type, thing.parent_bone = rig, 'BONE', bone
    bpy.context.view_layer.update()
    thing.matrix_world = world


def ridden(scene, rig, thing, bones):
    """A loose thing made to ride the bone nearest it as she stands. One whose parts lie by
    different bones (a cuff on each wrist, made as one thing) is pictured as copies of its
    parts instead, each riding its own bone, and is itself left out. What to put back: the
    thing as it was, and the copies made."""
    was = (thing, thing.parent, thing.parent_type, thing.parent_bone, thing.matrix_world.copy(), thing.hide_render)
    shown = thing.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = bpy.data.meshes.new_from_object(shown)
    mesh.transform(thing.matrix_world)
    part = list(range(len(mesh.vertices)))  # each point's part: the least point joined to it

    def first(i):
        while part[i] != i:
            part[i] = part[part[i]]
            i = part[i]
        return i
    for edge in mesh.edges:
        a, b = first(edge.vertices[0]), first(edge.vertices[1])
        part[max(a, b)] = min(a, b)
    members = {}
    for index in range(len(mesh.vertices)):
        members.setdefault(first(index), []).append(index)
    zero = Vector((0.0, 0.0, 0.0))
    rides = {}
    for mine in members.values():
        middle = sum((mesh.vertices[i].co for i in mine), zero) / len(mine)
        rides.setdefault(nearest(rig, bones, middle), set()).update(mine)
    if len(rides) < 2 or not mesh.vertices:
        bpy.data.meshes.remove(mesh)
        middle = sum((thing.matrix_world @ Vector(corner) for corner in thing.bound_box), zero) / 8
        hung(rig, thing, nearest(rig, bones, middle))
        return was, []
    mesh.materials.clear()
    for slot in thing.material_slots:
        mesh.materials.append(slot.material)
    twins = []
    for bone, mine in rides.items():
        some = mesh.copy()
        held = bmesh.new()
        held.from_mesh(some)
        bmesh.ops.delete(held, geom=[v for v in held.verts if v.index not in mine], context='VERTS')
        held.to_mesh(some)
        held.free()
        twin = bpy.data.objects.new('%s-%s' % (thing.name, bone), some)
        scene.collection.objects.link(twin)
        hung(rig, twin, bone)
        twins.append(twin)
    bpy.data.meshes.remove(mesh)
    thing.hide_render = True
    return was, twins


def halved(scene):
    """What is pictured as one half mirrored after her rig has posed it (her side strands of
    hair) is mirrored about where she stood at rest, so its second half is left behind when
    she turns. For the poses its mirror goes before her rig; what to put back."""
    out = []
    for thing in scene.objects:
        if thing.type != 'MESH' or thing.hide_render:
            continue
        kinds = [mod.type for mod in thing.modifiers]
        if 'MIRROR' in kinds and 'ARMATURE' in kinds and kinds.index('MIRROR') > kinds.index('ARMATURE'):
            out.append((thing, kinds.index('MIRROR'), kinds.index('ARMATURE')))
            thing.modifiers.move(kinds.index('MIRROR'), kinds.index('ARMATURE'))
    return out


def taken(figure):
    """A dressed figure struck in each pose and pictured (colourway.run hands it here)."""
    scene, rig, eye, body, who = figure['scene'], figure['rig'], figure['eye'], figure['body'], figure['who']
    table_rows = rows()
    x, y, z, across, down = (float(cell) for cell in table.one(table_rows, 'view'))
    room, bones = float(table.one(table_rows, 'room')[0]), tuple(table.one(table_rows, 'bone'))
    kept = (eye.data.ortho_scale, scene.render.resolution_x, scene.render.resolution_y, eye.location.copy(), eye.rotation_euler.copy())
    at = stood(body)
    near = KDTree(len(at))
    for index, p in enumerate(at):
        near.insert(p, index)
    near.balance()
    twins = []
    for shoe in figure['shoe']:
        if any(mod.type == 'ARMATURE' for mod in shoe.modifiers):
            continue
        twins.append((shoe, followed(scene, rig, body, (at, near), shoe, int(table.one(table_rows, 'near')[0]))))
        shoe.hide_render = True
    # Whatever of her is pictured and not bound to her rig - a necklace, a cuff, an earring -
    # rides the bone nearest it.
    loose = [thing for thing in scene.objects if thing.type == 'MESH' and not thing.hide_render and thing.parent_type != 'BONE'
             and not any(mod.type == 'ARMATURE' for mod in thing.modifiers) and all(thing is not twin for _, twin in twins)]
    rides = [ridden(scene, rig, thing, bones) for thing in loose]
    mirrors = halved(scene)
    out = figure['work'] / 'runway' / who
    out.mkdir(parents=True, exist_ok=True)
    scene.render.resolution_x, scene.render.resolution_y = int(across), int(down)
    struck = {name: pose for name, pose in poses().items() if not ONLY or name in ONLY}
    for name, pose in struck.items():
        frame = act.struck(rig, pose, figure['turn'], True)
        eye.data.ortho_scale = frame['wide'] * room
        centre = Vector(frame['centre'])
        eye.location = centre + Vector((x, y, z)).normalized() * 10
        eye.rotation_euler = (centre - eye.location).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = str(out / ('%s-%s.png' % (who, name)))
        colourway.rendered()
    print('runway: %s in %s' % (who, ', '.join(struck)), flush=True)
    # Back as she stood, and everything as it was handed over.
    act.rested(rig)
    colourway.stand(rig, figure['arm'])
    heel.stood(rig, figure['turn'])
    bpy.context.view_layer.update()
    for (thing, parent, kind, bone, world, hidden), copies in rides:
        thing.parent, thing.parent_type, thing.parent_bone, thing.hide_render = parent, kind, bone, hidden
        bpy.context.view_layer.update()
        thing.matrix_world = world
        for twin in copies:
            mesh = twin.data
            bpy.data.objects.remove(twin)
            bpy.data.meshes.remove(mesh)
    for thing, was, now in mirrors:
        thing.modifiers.move(now, was)
    for shoe, twin in twins:
        shoe.hide_render = False
        mesh = twin.data
        bpy.data.objects.remove(twin)
        bpy.data.meshes.remove(mesh)
    eye.data.ortho_scale, scene.render.resolution_x, scene.render.resolution_y = kept[:3]
    eye.location, eye.rotation_euler = kept[3], kept[4]


if __name__ == '__main__':
    ONLY.update(name for name in sys.argv[1:] if name in poses())
    colourway.run(*([name for name in sys.argv[1:] if name not in ONLY] or sorted(attire.looks())), taken=taken)
