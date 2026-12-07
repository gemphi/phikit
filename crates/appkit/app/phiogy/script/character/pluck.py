"""The middle of a designer's own city plucked out for the singer's stage
(data/character/pluck.tsv): the collections its middle building is in are taken from the
designer's file as they are, what stands away from the middle is left, and the rest is kept
in a file of its own, with a picture of it. The designer's file is only read.

    python -I pluck.py"""
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import table

BASE = 'BSDF_PRINCIPLED'  # the node a look's own colour is read from, for the plain view
PICTURE = 'TEX_IMAGE'     # the node a look's picture is in


def rows():
    return table.rows('pluck')


def box(things):
    """The corners of the room things take up in the world: its low and its high."""
    points = [obj.matrix_world @ Vector(corner) for obj in things for corner in obj.bound_box]
    return [Vector(pick(p[i] for p in points) for i in range(3)) for pick in (min, max)]


def taken(path, names):
    """A file's collections brought in as they are: every mesh of theirs."""
    with bpy.data.libraries.load(str(path), link=False) as (theirs, mine):
        mine.collections = [name for name in theirs.collections if name in names]
    for one in mine.collections:
        bpy.context.scene.collection.children.link(one)
    bpy.context.view_layer.update()
    return [obj for one in mine.collections for obj in one.all_objects if obj.type == 'MESH']


def coloured(things):
    """Each look's own colour shown in the plain view too (a designer's look is drawn by
    nodes; the plain view reads one colour), and each picture of a look that is not on this
    machine let go of (a view by pictures shows a missing one in magenta; without it, the
    look's own colour). What was read: look to its colour and how many pictures it lost."""
    out = {}
    for look in {slot.material for obj in things for slot in obj.material_slots if slot.material}:
        lost = 0
        for node in (look.node_tree.nodes if look.node_tree else []):
            if node.type == BASE:
                look.diffuse_color = node.inputs['Base Color'].default_value[:]
            if node.type == PICTURE and node.image is not None and not node.image.packed_file and not Path(bpy.path.abspath(node.image.filepath)).is_file():
                node.image, lost = None, lost + 1
        out[look.name] = (tuple(round(c, 3) for c in look.diffuse_color[:3]), lost)
    return out


def pictured(things, path, way, size):
    """A picture of the plucked things, whole."""
    scene = bpy.context.scene
    low, high = box(things)
    eye = bpy.data.objects.new('pluck-eye', bpy.data.cameras.new('pluck-eye'))
    scene.collection.objects.link(eye)
    wide = max(high - low) * 1.2
    eye.data.type, eye.data.ortho_scale, eye.data.clip_end = 'ORTHO', wide, wide * 20
    eye.location = (low + high) / 2 + Vector(way).normalized() * wide * 5
    eye.rotation_euler = ((low + high) / 2 - eye.location).to_track_quat('-Z', 'Y').to_euler()
    scene.camera = eye
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light, scene.display.shading.color_type, scene.display.shading.show_cavity = 'STUDIO', 'MATERIAL', True
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(eye)


def run():
    table_rows = rows()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    things = taken(table.one(table_rows, 'from')[0], [cells[0] for cells in table.of(table_rows, 'take')])
    x, y, reach = (float(cell) for cell in table.one(table_rows, 'within'))
    middle = lambda obj: sum(box([obj]), Vector()) / 2
    kept = [obj for obj in things if (middle(obj).to_2d() - Vector((x, y))).length <= reach]
    where, name = table.one(table_rows, 'to')
    path = table.source()['work'] / where
    path.parent.mkdir(parents=True, exist_ok=True)
    home = bpy.data.collections.new(name)
    for obj in kept:
        for one in list(obj.users_collection):
            one.objects.unlink(obj)
        home.objects.link(obj)
        if obj.parent is not None and obj.parent not in kept:
            was = obj.matrix_world.copy()
            obj.parent = None
            obj.matrix_world = was
    bpy.context.scene.collection.children.link(home)
    bpy.context.view_layer.update()
    looks = coloured(kept)
    low, high = box(kept)
    print('pluck: %d of %d things kept, %d faces; x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f' % (len(kept), len(things), sum(len(obj.data.polygons) for obj in kept), low.x, high.x, low.y, high.y, low.z, high.z))
    for obj in kept:
        own_low, own_high = box([obj])
        print('pluck:   %-28s %6d faces  z %.1f..%.1f  across %.1f  %s' % (obj.name, len(obj.data.polygons), own_low.z, own_high.z, max((own_high - own_low).to_2d()), [slot.material.name for slot in obj.material_slots if slot.material]))
    for look, (colour, lost) in sorted(looks.items()):
        print('pluck:   look %-40s %s, %d pictures not on this machine' % (look, colour, lost))
    bpy.data.libraries.write(str(path), {home}, fake_user=True)
    *way, across, down = (float(cell) for cell in table.one(table_rows, 'view'))
    pictured(kept, path.with_suffix('.png'), way, (int(across), int(down)))
    print('pluck: kept in %s' % path)


if __name__ == '__main__':
    run()
