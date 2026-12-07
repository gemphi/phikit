"""The designer's shoes that are weighted to the character's own rig, worn by our character.
They are items (data/character/item.tsv; item.py keeps each in a file of its own, the rig at
rest where ours stands): here each is brought from its own file and bound to our rig - the
same bones - so it turns with her feet as the designer weighted it. Nothing is fitted.

A bound shoe is worn like a fitted one (heel.py): two objects, left and right, under
heel.keys' names; the feet turned as far as stands it level (heel.TURN); the skin it closes
over marked on the body (`under-<name>`). It reaches under the ground by its sole (DEPTH)."""
import bmesh
import bpy
from mathutils import Matrix

import heel
import item
import table

DEPTH = {}  # a shoe's name to how far under the feet's own ground its sole reaches (metres), once built


def names():
    """The bound shoes anyone wears: the names of heel.tsv's `worn` rows that are no `heel` row."""
    fitted = {design['name'] for design in heel.designs()}
    return sorted({name for shoes in heel.worn().values() for name in shoes} - fitted)


def measures():
    """heel.tsv's `stance` rows (how a bound shoe is stood) and its `round` rows (a piece under
    so many points is rounded so many levels before it is joined - the first row it comes
    under; a finer one is left as modelled)."""
    rows = table.rows('heel')
    return {what: float(by) for what, by in table.of(rows, 'stance')}, sorted((int(limit), int(levels)) for limit, levels in table.of(rows, 'round'))


def _baked(obj, rounds):
    """A piece made what its own modifiers make of it, all but its binding to a rig, and laid
    in the world: its mesh is then in the rig's own space (ours stands at the origin)."""
    levels = next((levels for limit, levels in rounds if len(obj.data.vertices) < limit), 0)
    for mod in obj.modifiers:
        smooth = mod.type in ('SUBSURF', 'MULTIRES')
        mod.show_viewport = mod.type != 'ARMATURE' and (mod.show_render if not smooth else levels > 0)
        if mod.type == 'SUBSURF' and mod.show_viewport:
            mod.levels = min(levels, mod.render_levels)
    deps = bpy.context.evaluated_depsgraph_get()
    deps.update()
    shown = obj.evaluated_get(deps)
    mesh = bpy.data.meshes.new_from_object(shown)
    world = shown.matrix_world.copy()
    mesh.transform(world)
    if world.determinant() < 0:
        mesh.flip_normals()
    while mesh.color_attributes:  # a picture shows a painted piece in its paint, not in the wearer's colour
        mesh.color_attributes.remove(mesh.color_attributes[0])
    obj.modifiers.clear()
    obj.data = mesh
    for slot in obj.material_slots:  # a material hung on the piece itself would outlive the wearer's colour
        slot.link = 'DATA'
    obj.parent = None
    obj.matrix_parent_inverse = Matrix.Identity(4)
    obj.matrix_world = Matrix.Identity(4)
    return obj


def _joined(name, scene):
    """A shoe's shown pieces, brought from its own file, each made and all joined into one."""
    before = set(bpy.data.objects)
    with bpy.data.libraries.load(str(item.path(name)), link=False) as (there, here):
        here.collections = [one for one in there.collections if one == name]
    pieces = [obj for obj in item.shown(here.collections[0]) if obj.name.strip() not in heel.without().get(name, ())]
    for obj in pieces:
        scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    (stance, rounds), made = measures(), []
    for obj in pieces:
        try:
            made.append(_baked(obj, rounds))
        except (RuntimeError, ValueError) as said:  # a piece the designer left unmakeable (no size one way)
            print('bound %s: %s left out: %s' % (name, obj.name, str(said).splitlines()[0][:80]))
    for obj in [obj for obj in bpy.data.objects if obj not in before and obj not in made]:
        bpy.data.objects.remove(obj)
    bpy.ops.object.select_all(action='DESELECT')
    for obj in made:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = made[0]
    if len(made) > 1:
        bpy.ops.object.join()
    whole = bpy.context.view_layer.objects.active
    held = bmesh.new()
    held.from_mesh(whole.data)
    bmesh.ops.recalc_face_normals(held, faces=held.faces)
    held.to_mesh(whole.data)
    held.free()
    whole.data.update()
    return whole, len(made)


def _sided(whole, key, side):
    """One foot's shoe of a joined pair: the points on its side of the middle (+x: left)."""
    one = whole.copy()
    one.data = whole.data.copy()
    one.name = key
    bpy.context.scene.collection.objects.link(one)
    held = bmesh.new()
    held.from_mesh(one.data)
    bmesh.ops.delete(held, geom=[v for v in held.verts if v.co.x * side < 0], context='VERTS')
    held.to_mesh(one.data)
    held.free()
    one.data.update()
    return one


def _follows(shoe, side):
    """The share of a shoe's weight that is on its own side's bones (a mirrored copy that kept
    the other foot's weights would follow the wrong foot)."""
    own, other = ('.L', '.R') if side > 0 else ('.R', '.L')
    name = {group.index: group.name for group in shoe.vertex_groups}
    mine = theirs = 0.0
    for v in shoe.data.vertices:
        for held in v.groups:
            mine += held.weight if name[held.group].endswith(own) else 0.0
            theirs += held.weight if name[held.group].endswith(other) else 0.0
    return mine / max(mine + theirs, 1e-9)


def _level(rig, left, stance):
    """Our feet turned as far as stands a bound shoe level - its heel's underside as low as
    its sole under the ball - and left so. How far (degrees), and how far under the feet's
    own ground the shoe then reaches."""
    def read(turn):
        heel.stood(rig, turn)
        at = heel.points(left)
        toe, back = min(p.y for p in at), max(p.y for p in at)
        rear = min(p.z for p in at if p.y > back - heel.HEEL * (back - toe))
        return rear - min(p.z for p in at if p.y < toe + stance['front'] * (back - toe)), min(p.z for p in at)
    turn = 0.0
    if read(0.0)[0] < -stance['level']:
        least, most = 0.0, stance['most']
        for _ in range(9):
            turn = (least + most) / 2
            least, most = (turn, most) if read(turn)[0] < 0 else (least, turn)
    return turn, max(-read(turn)[1], 0.0)


def build(scene, rig, body, only=None):
    """Every bound shoe that is worn (or the ones named), in the scene, on both feet, each a
    part of the `clothing` folder like a fitted heel. The feet are left flat again."""
    parts, (stance, _) = [], measures()
    heel.masked(body)
    for name in (only if only is not None else names()):
        heel.under(body, None)
        whole, pieces = _joined(name, scene)
        whole.modifiers.new('rig', 'ARMATURE').object = rig
        heel._owned(whole, None)
        pair = [_sided(whole, key, side) for key, side in zip(heel.keys(name), (1, -1))]
        bpy.data.objects.remove(whole)
        heel.TURN[name], DEPTH[name] = _level(rig, pair[0], stance)
        covered, through = ([], 0) if name in heel.bare() else heel._covered(body, *pair)  # a sandal hides no skin
        body.vertex_groups.new(name='under-%s' % name).add(covered, 1.0, 'REPLACE')
        print('bound %-11s %d pieces, %d points a shoe; follows its own foot %.0f%% left, %.0f%% right; feet turned %4.1f deg, sole %.1f mm under; %d skin points covered, %d through' % (
            name, pieces, len(pair[0].data.vertices), 100 * _follows(pair[0], 1), 100 * _follows(pair[1], -1), heel.TURN[name], 1000 * DEPTH[name], len(covered), through))
        for obj in pair:
            obj['folder'], obj['heel'] = 'clothing', name
            obj.hide_viewport = True  # not made again each time the feet turn for another shoe
            parts.append({'folder': 'clothing', 'file': 'heel-%s' % name, 'key': obj.name, 'level': '0', 'object': obj.name})
    heel.under(body, None)
    heel.stood(rig, 0.0)
    return parts
