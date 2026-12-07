"""The Lizzy Show's corner shop (data/character/lizzy-shop.tsv; the client, 6 December 2026:
"assume you're in this building ... this lady owns this corner shop, she greets the audience,
and she will have statues around with her fashion"). The designer's flower building brought in
whole from the city's own piece (only read), the banquette (banquette.py) standing in its
ground floor, her statues (lizzy_statue.py) round the room and the designer's art (the
deer) each on a plinth rounded like the couch and worn in the building's own surface, lights
under the ceiling; then she, in the dance
dress, in each move of the routine (pose/sofa-dance: `order` and `rest`) - the whole shop moved
and turned under her so the couch meets her where the routine says, as sofa_scene did with the
couch alone. First the shop as the audience sees it, her greeting them; then each move close.

    python -I lizzy_shop.py [move ...]      pictures into the scene folder's lizzy-shop/
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import banquette
import lizzy_seat
import place
import table

TABLE, ROUTINE = 'lizzy-shop', 'pose/sofa-dance'
LOOK, WAY = 'lizzy-dance', 'noir'


def linked(file, name):
    """A collection of a file (from the work folder, or a path of its own), linked in."""
    import bpy
    path = file if Path(file).is_absolute() else table.source()['work'] / file
    with bpy.data.libraries.load(str(path), link=True) as (src, dst):
        dst.collections = [name]
    return dst.collections[0]


def placed(root, made, x, y, z, turn):
    """A thing set in the shop: under its root, where and how far turned (degrees)."""
    made.parent = root
    made.location, made.rotation_euler = (x, y, z), (0.0, 0.0, math.radians(turn))
    return made


def instance(scene, root, collection, name, x, y, z, turn, own=False):
    """A collection stood in the shop as an instance at a spot. A designer's collection may
    carry an offset of its own (the flower building's: 2.7 m and 1.2 m off), which would move it
    off the spot: it is taken back, unless the offset is the shop's own (`own`)."""
    import bpy
    from mathutils import Matrix, Vector
    made = bpy.data.objects.new(name, None)
    made.instance_type, made.instance_collection = 'COLLECTION', collection
    scene.collection.objects.link(made)
    back = Vector((0.0, 0.0, 0.0)) if own else Matrix.Rotation(math.radians(turn), 3, 'Z') @ Vector(collection.instance_offset)
    return placed(root, made, x + back.x, y + back.y, z + back.z, turn)


def plinth(scene, root, told, surface, name, x, y):
    """A plinth rounded like the couch, worn in the building's surface, at a spot. Its top."""
    import bpy
    section = banquette.softened(banquette.points(table.one(told, 'plinth')))
    mesh = bpy.data.meshes.new('plinth-%s' % name)
    verts, faces = banquette.turned(section)
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(surface)
    mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))
    made = bpy.data.objects.new(mesh.name, mesh)
    scene.collection.objects.link(made)
    placed(root, made, x, y, 0.0, 0.0)
    return max(z for _, z in section)


def statues(scene, root, told, surface):
    """Each statue of hers that is cast on its plinth round the room, facing its middle."""
    for look, _, _, way, out in table.of(told, 'statue'):
        file = place.of('prop', 'statue', '%s.blend' % look)
        if not file.exists():
            print('shop: no statue of %s cast yet (lizzy_statue.py)' % look, flush=True)
            continue
        way, out = float(way), float(out)
        x, y = out * math.sin(math.radians(way)), -out * math.cos(math.radians(way))
        top = plinth(scene, root, told, surface, look, x, y)
        instance(scene, root, linked(str(file), 'STATUE-%s' % look), 'statue-%s' % look, x, y, top, way + 180)


def art(scene, root, told, surface):
    """The designer's own pieces of art (`art`: the file, from the work folder; the things of it
    to bring, by name; where x y; turned), each linked in and stood, its foot's middle on the
    spot, on a plinth."""
    import bpy
    from mathutils import Vector
    for k, (file, names, x, y, turn) in enumerate(table.of(told, 'art')):
        with bpy.data.libraries.load(str(table.source()['work'] / file), link=True) as (src, dst):
            dst.objects = names.split(',')
        piece = bpy.data.collections.new('ART-%d' % k)
        for one in dst.objects:
            piece.objects.link(one)
        corners = [one.matrix_world @ Vector(c) for one in dst.objects for c in one.bound_box]
        low = min(c.z for c in corners)
        middle = sum(corners, Vector()) / len(corners)
        piece.instance_offset = (middle.x, middle.y, low)
        x, y = float(x), float(y)
        top = plinth(scene, root, told, surface, 'art-%d' % k, x, y)
        instance(scene, root, piece, 'art-%d' % k, x, y, top, float(turn), own=True)


def lights(scene, root, told):
    import bpy
    for k, (x, y, z, power, size, colour) in enumerate(table.of(told, 'light')):
        light = bpy.data.lights.new('shop-light-%d' % k, 'AREA')
        light.energy, light.size = float(power), float(size)
        light.color = tuple(int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
        made = bpy.data.objects.new(light.name, light)
        scene.collection.objects.link(made)
        placed(root, made, float(x), float(y), float(z), 0.0)


def real(scene, told, root):
    """The shop pictured with real surfaces and its own lights (`render`: the engine, its
    samples; `sky`: the light the room is filled with, its colour and strength): her looks,
    plain-view colours made for the flat view, given real surfaces in place as shade.py gives
    them (the character file is never saved); the designer's own surfaces left as they are."""
    import bpy
    import shade
    engine, samples = table.one(told, 'render')
    scene.render.engine = engine
    scene.eevee.taa_render_samples = int(samples)
    colour, strength = table.one(told, 'sky')
    world = bpy.data.worlds.new('shop-sky')
    world.use_nodes = True
    ground = world.node_tree.nodes['Background']
    ground.inputs['Color'].default_value = tuple(int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)) + (1.0,)
    ground.inputs['Strength'].default_value = float(strength)
    scene.world = world
    shop = set(root.children_recursive) | {root}
    hers = {slot.material for thing in scene.objects if thing.type == 'MESH' and not thing.hide_render and thing not in shop for slot in thing.material_slots if slot.material}
    for look in hers:
        shade.resurfaced(look)
    print('shop: %s at %s samples, %d of her looks given real surfaces' % (engine, samples, len(hers)), flush=True)


def seen(scene, spot, aim):
    """What the eye sees first, straight ahead, and how far off: the name and the distance."""
    import bpy
    graph = bpy.context.evaluated_depsgraph_get()
    hit, at, _, _, thing, _ = scene.ray_cast(graph, spot, (aim - spot).normalized())
    return (thing.name, (at - spot).length) if hit else ('nothing', 0.0)


def staged(scene, told):
    """The shop under one root: the building, the couch, the statues, the lights. The root and
    where the couch stands in it (x, y, turn)."""
    import bpy
    root = bpy.data.objects.new('shop', None)
    scene.collection.objects.link(root)
    instance(scene, root, linked(*table.one(told, 'building')), 'shop-building', 0.0, 0.0, 0.0, 0.0)
    couch = [float(v) for v in table.one(told, 'couch')]
    instance(scene, root, linked(str(place.of('prop', 'banquette', 'banquette.blend')), banquette.COLLECTION), 'shop-couch', couch[0], couch[1], 0.0, couch[2])
    file, name = table.one(told, 'surface')
    with bpy.data.libraries.load(str(table.source()['work'] / file), link=False) as (src, dst):
        dst.materials = [name]
    statues(scene, root, told, dst.materials[0])
    art(scene, root, told, dst.materials[0])
    lights(scene, root, told)
    return root, couch


def joint(rig, name):
    """A joint of hers (a bone's head); named without its side, the middle of the two."""
    from mathutils import Vector
    names = [name] if name in rig.pose.bones else [name + '.L', name + '.R']
    return sum((rig.matrix_world @ rig.pose.bones[n].head for n in names), Vector()) / len(names)


def met(root, couch, at, out, way, ground):
    """The shop moved and turned under her so the couch's middle stands `out` behind her joint
    and the couch is turned so she is `way` round it, its floor at her soles' height."""
    from mathutils import Matrix, Vector
    turn = -math.radians(way) - math.radians(couch[2])
    middle = Vector((at.x, at.y + out, 0.0))
    root.rotation_euler = (0.0, 0.0, turn)
    root.location = middle - Matrix.Rotation(turn, 3, 'Z') @ Vector((couch[0], couch[1], 0.0))
    root.location.z = ground
    import bpy
    bpy.context.view_layer.update()


def run(only):
    import act
    import colourway
    import heel
    import singer
    import wear
    from mathutils import Matrix, Vector
    told, routine = table.rows(TABLE), table.rows(ROUTINE)
    order = sorted((int(k), where, move) for k, where, move in table.of(routine, 'order'))
    rests = {move: (name, float(out), float(way)) for move, name, out, _, way in table.of(routine, 'rest')}
    undone = wear.dressed(LOOK)
    unheld = [wear.held_none(where, [move]) for _, where, move in order]
    ready = singer.readied()
    scene, rig, eye, parts, shoe = (ready[k] for k in ('scene', 'rig', 'eye', 'parts', 'shoe'))
    tone = singer.tones()
    for made, slot, look in parts:
        singer.worn_in(made, slot, look, tone[WAY][look])
    root, couch = staged(scene, told)
    real(scene, told, root)
    ground = singer.grounded(scene, rig, shoe)
    scene.render.film_transparent = False
    scene.render.resolution_x, scene.render.resolution_y = 1600, 1000
    out_dir = place.of('scene', 'lizzy-shop')
    out_dir.mkdir(parents=True, exist_ok=True)
    wide = [float(v) for v in table.one(told, 'wide')]
    shot = [float(v) for v in table.one(told, 'shot')]
    eye.data.type, eye.data.clip_end = 'PERSP', 200
    for k, where, name in order:
        if only and name not in only:
            continue
        move = act.moves(where)[name]
        act.struck(rig, move, heel.TURN[shoe])
        singer.miked(parts, move)
        bone, out, way = rests[name]
        at = joint(rig, bone)
        met(root, couch, at, out, way, ground)
        seated = root.matrix_world @ Matrix.Translation((couch[0], couch[1], 0.0)) @ Matrix.Rotation(math.radians(couch[2]), 4, 'Z')
        palms = [cells for move_name, *cells in table.of(routine, 'palm') if move_name == name]
        if palms:
            print('palm: %s - short by %s' % (name, ', '.join(lizzy_seat.palmed(rig, move, palms, seated, way))), flush=True)
            act.struck(rig, move, heel.TURN[shoe])
            singer.miked(parts, move)
        middle = seated.translation
        print('seat: %s - %s' % (name, lizzy_seat.met(scene, rig, middle)), flush=True)
        views = [('close', at + Vector(shot[:3]) - Vector((0.0, 0.0, at.z)), Vector((at.x + 0.3, at.y, shot[3])), shot[4])]
        if k == order[0][0]:
            views.insert(0, ('wide', root.matrix_world @ Vector(wide[:3]), root.matrix_world @ Vector(wide[3:6]), wide[6]))
        for view, spot, aim, lens in views:
            eye.location, eye.data.lens = spot, lens
            eye.rotation_euler = (aim - spot).to_track_quat('-Z', 'Y').to_euler()
            print('shop: %s %s - the eye sees %s first, %.2f m off' % (name, view, *seen(scene, spot, aim)), flush=True)
            scene.render.filepath = str(out_dir / ('%d-%s-%s.png' % (k, name, view)))
            colourway.rendered()
            print('shop: %d %s %s - %s' % (k, name, view, scene.render.filepath), flush=True)
    for undo in unheld:
        undo()
    undone()


if __name__ == '__main__':
    run(sys.argv[1:])
