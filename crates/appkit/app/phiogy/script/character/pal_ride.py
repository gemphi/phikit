"""A phipal on the horse (data/character/pal.tsv's `horse` rows): the designer's horse
(Casey's posed horse, its own rig and its own few frames of going) brought in from its file
as it is - only what its rig moves, nothing else of the file - and a phipal set in the
saddle by measure on the horse at each frame: his seat on the dip of its back, his knees
outside its barrel, his feet down its sides, a saddle cloth laid on its back in the colour
of his coat. The trailer's shot is a row of those frames.

    python -I pal_ride.py <key> [frame ...]   him on the horse at each frame (none named:
                                               every frame of the horse's going); pictures and
                                               a strip in the work folder's pal/ride

The designer's file is only read."""
import math
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pal
import pal_rig
import pal_show
import pal_wear
import phipal
import table
import usd

Z = Vector((0.0, 0.0, 1.0))


def rows():
    return pal.rows()


def brought(scene):
    """The horse brought in: its rig and every thing its rig moves or holds; the rig."""
    where, name, rig_name = table.one(rows(), 'horse')
    path = table.place(where) / name
    with bpy.data.libraries.load(str(path), link=False) as (there, here):
        here.objects = list(there.objects)
    rig = next(thing for thing in here.objects if thing is not None and thing.name == rig_name)
    keep = {rig}
    for thing in here.objects:
        if thing is None:
            continue
        moved = any(getattr(held, 'object', None) is rig for held in thing.modifiers) if hasattr(thing, 'modifiers') else False
        if moved or thing.parent is rig:
            keep.add(thing)
    for thing in here.objects:
        if thing is not None and thing not in keep:
            bpy.data.objects.remove(thing)
    held = bpy.data.collections.new('horse')
    scene.collection.children.link(held)
    for thing in keep:
        held.objects.link(thing)
        thing.hide_render = thing.hide_viewport = thing.type != 'MESH' and thing is not rig
        thing.show_in_front = False  # the file draws its body and mane over everything: his legs on its flanks vanished behind it (4 Dec)
    rig.hide_render = True
    bpy.data.orphans_purge(do_recursive=True)
    toned(keep)
    return rig, [thing for thing in keep if thing.type == 'MESH']


def toned(things):
    """The horse's looks as the plain picture shows them: each look's colour from its own
    row (`horse-tone`), else its own base colour, else the table's mocha."""
    told = dict(table.of(rows(), 'horse-tone'))
    for thing in things:
        for slot in getattr(thing, 'material_slots', []):
            look = slot.material
            if look is None:
                continue
            bare = look.name.split('.')[0]
            colour = told.get(bare)
            if colour is None and look.node_tree is not None:
                shader = next((node for node in look.node_tree.nodes if node.type == 'BSDF_PRINCIPLED'), None)
                if shader is not None and not shader.inputs['Base Color'].is_linked:
                    look.diffuse_color = tuple(shader.inputs['Base Color'].default_value)
                    continue
            look.diffuse_color = (*usd.hexed(colour or told['-']), 1.0)


def surface(meshes):
    """The horse as it stands at this frame: its points and a tree to look for places on."""
    graph = bpy.context.evaluated_depsgraph_get()
    point, faces = [], []
    for thing in meshes:
        whole = thing.evaluated_get(graph).to_mesh()
        start = len(point)
        point += [thing.matrix_world @ v.co for v in whole.vertices]
        faces += [tuple(start + i for i in face.vertices) for face in whole.polygons]
        thing.to_mesh_clear()
    return point, BVHTree.FromPolygons(point, faces)


def back(point, tree):
    """The saddle's place on the horse at this frame: the dip of its back between its
    withers and its croup (along its length, -y its head), and how wide its barrel is at a
    height under it."""
    ys = [p.y for p in point]
    head, tail = min(ys), max(ys)
    length = tail - head
    lo, hi = (float(cell) for cell in table.one(rows(), 'saddle-between'))
    line = []
    for k in range(41):
        y = head + length * (lo + (hi - lo) * k / 40)
        hit = tree.ray_cast(Vector((0.0, y, 10.0)), -Z, 20.0)[0]
        if hit is not None:
            line.append(hit)
    seat = min(line, key=lambda p: p.z)

    def wide(z):
        near = [abs(p.x) for p in point if abs(p.y - seat.y) < 0.12 and abs(p.z - z) < 0.03]
        return max(near) if near else 0.25
    return seat, wide


def rooted(scene, things):
    """All of him under one empty, so he moves as one."""
    root = bpy.data.objects.new('pal-root', None)
    scene.collection.objects.link(root)
    for thing in things:
        if thing.parent is None and thing is not root:
            was = thing.matrix_world.copy()
            thing.parent = root
            thing.matrix_world = was
    return root


def seated(his, root, seat, wide):
    """Him set in the saddle: his fork on the horse's back, a saddle's height over it; his
    thighs out round its barrel to his knees, his shins down its sides; his arms as the
    `ride` stance has them."""
    rig = his['rig']
    fork, middle = his['bind']['his'][1][0], his['bind']['his'][1][2]
    lift, forward, out, down, knee_drop, shin = (float(cell) for cell in table.one(rows(), 'seat'))
    root.location = Vector((seat.x, seat.y - middle, seat.z + lift - fork))
    bpy.context.view_layer.update()
    pal_rig.struck(rig, 'ride')
    aims = {}
    for side, sign in (('L', 1.0), ('R', -1.0)):
        hip = rig.matrix_world @ rig.pose.bones['DEF-thigh.%s' % side].head
        knee_z = hip.z - knee_drop
        knee = Vector((sign * (wide(knee_z) + out), hip.y - forward, knee_z))
        foot_z = knee.z - shin
        foot = Vector((sign * (wide(foot_z) + out * 0.6), knee.y + down, foot_z))
        aims['DEF-thigh.%s' % side] = knee - hip
        aims['DEF-shin.%s' % side] = foot - knee
    pal_rig.aimed(rig, aims)
    for side in 'LR':
        thigh, shin = rig.pose.bones['DEF-thigh.%s' % side], rig.pose.bones['DEF-shin.%s' % side]
        print('ride: %s leg - hip (%.2f %.2f %.2f), knee aimed %s, knee at (%.2f %.2f %.2f), foot at (%.2f %.2f %.2f)' % (
            side, *(rig.matrix_world @ thigh.head), tuple(round(c, 2) for c in aims['DEF-thigh.%s' % side].normalized()),
            *(rig.matrix_world @ shin.head), *(rig.matrix_world @ shin.tail)), flush=True)


def cloth(scene, tree, seat, colour):
    """A saddle cloth on the horse's back: a sheet laid on it, from above, round the seat, no
    further down its sides than it reaches (`cloth`'s last cell): a ray past its back found its
    legs or the ground below and drew the cloth's edge down to them in long strips (4 Dec)."""
    across, before, after, stand, reach = (float(cell) for cell in table.one(rows(), 'cloth'))

    def at(u, v):
        x, y = -across + 2 * across * u, seat.y - before + (before + after) * v
        hit = tree.ray_cast(Vector((x, y, seat.z + 2.0)), -Z, 4.0)[0]
        if hit is not None and hit.z > seat.z - reach:
            return hit + Z * stand
        return Vector((x, y, seat.z - min(abs(x), reach)))
    held = bmesh.new()
    pal_wear.sheet(held, at, 24, 16)
    made = pal_wear.placed(scene, 'saddle-cloth', held, [pal_wear.toned('saddle-cloth', colour, 0.7)])
    solid = made.modifiers.new('thick', 'SOLIDIFY')
    solid.thickness = 0.012
    return made


def ride(key, *frames):
    """Him on the horse at each frame; the pictures and the strip."""
    from PIL import Image
    man = phipal.man_of(key)
    his = phipal.dressed(man)
    his['rig'].animation_data.action = None  # posed here by measure, not by a kept stance
    scene = his['scene']
    mine = list(scene.objects)
    horse_rig, horse = brought(scene)
    action = horse_rig.animation_data.action if horse_rig.animation_data else None
    known = range(int(action.frame_range[0]), int(action.frame_range[1]) + 1) if action else [scene.frame_current]
    root = rooted(scene, mine)
    coat = next((cells[2] for cells in pal_wear.of('piece', man['look']) if cells[0] in ('coat', 'jacket')), '#7a1420')
    pal_show.seen(scene)
    eye = pal.eyed(scene)
    way = tuple(float(cell) for cell in table.one(rows(), 'ride-view'))
    size = tuple(int(cell) for cell in table.one(rows(), 'ride-size'))
    out = pal.folder() / 'ride'
    out.mkdir(parents=True, exist_ok=True)
    shots = []
    for frame in [int(f) for f in frames] or list(known):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        point, tree = surface(horse)
        seat, wide = back(point, tree)
        seated(his, root, seat, wide)
        saddle = cloth(scene, tree, seat, coat)
        bpy.context.view_layer.update()
        low, high = pal.box([thing for thing in scene.objects if thing.type == 'MESH' and not thing.hide_render])
        tall = max(high.z - low.z, (high.y - low.y) * size[1] / size[0]) * 1.08
        shots.append(pal_show.shot(scene, eye, (low + high) / 2, way, tall, size, out / ('%s-%02d.png' % (key, frame))))
        print('ride: %s frame %d - seat at (%.3f %.3f %.3f), barrel %.0f mm each side under it' % (key, frame, seat.x, seat.y, seat.z, 1000 * wide(seat.z - 0.3)), flush=True)
        bpy.data.objects.remove(saddle)
    tiles = [Image.open(one) for one in shots]
    strip = Image.new('RGB', (sum(tile.width for tile in tiles), tiles[0].height))
    x = 0
    for tile in tiles:
        strip.paste(tile, (x, 0))
        x += tile.width
    strip.save(pal.folder() / 'sheet' / ('%s-ride.png' % key))
    print('ride: strip %s' % (pal.folder() / 'sheet' / ('%s-ride.png' % key)), flush=True)


if __name__ == '__main__':
    match sys.argv[1:]:
        case [key, *frames]:
            ride(key, *frames)
        case _:
            raise SystemExit(__doc__)
