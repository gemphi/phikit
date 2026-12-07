"""The suite of sixteen couches (data/character/couch.tsv's `suite` rows, built by couch.py:
four of the salon's forms, each in four dresses), set out together without the character, in
an empty scene, their looks given real surfaces.

    python -I suite.py

They are pictured in the plain view (`singer/sheet/couch-sixteen.jpg` in the work folder) and
the scene is kept as a file of its own with its camera and lights
(`singer/couch/couch-sixteen.blend`) for Phiber to render:

    phiber.exe -b couch-sixteen.blend -f 1 --samples 64 -o <out> -F PNG"""
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import couch
import mike
import shade
import place
import table
import venue


def rows():
    return table.rows('couch')


def run():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    told = rows()
    a_row, across, back, up, ground = table.one(told, 'sheet')
    a_row, across, back, up = int(a_row), float(across), float(back), float(up)
    names = [cells[0] for cells in table.of(told, 'suite')]
    for index, name in enumerate(names):
        row, place = divmod(index, a_row)
        root, things = couch.made(scene, name)
        venue.set_down(root, name, Vector((place * across, row * back, row * up)), 0.0)
        print('suite: %s, %d things' % (name, len(things)), flush=True)
    for look in bpy.data.materials:
        shade.resurfaced(look)
    floor = mike.surface('suite-floor', ground, 0.0, 0.5)
    rows_ = (len(names) + a_row - 1) // a_row
    for row in range(rows_):
        mike.step(scene, 'suite-step-%d' % row, a_row * across + 3.0, back, row * up + 0.5, Vector(((a_row - 1) * across / 2, row * back, row * up)), floor)
    *eye_cells, wide_px, tall_px = table.one(told, 'eye')
    way, centre, wide, lens = tuple(float(c) for c in eye_cells[:3]), tuple(float(c) for c in eye_cells[3:6]), float(eye_cells[6]), float(eye_cells[7])
    eye = bpy.data.objects.new('suite-eye', bpy.data.cameras.new('suite-eye'))
    scene.collection.objects.link(eye)
    scene.camera = eye
    venue.aimed(eye, way, centre, wide, lens)
    eye.data.clip_start, eye.data.clip_end = 0.1, 300
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = int(wide_px), int(tall_px), 100
    shade.lit(scene)
    kept = place.of('prop', 'couch', 'couch-sixteen.blend')
    kept.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(kept))
    print('suite: kept in %s' % kept, flush=True)
    scene.render.engine = 'BLENDER_WORKBENCH'
    shading = scene.display.shading
    shading.light, shading.color_type, shading.show_cavity, shading.show_specular_highlight = 'STUDIO', 'MATERIAL', True, True
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.filepath = str(place.of('sheet', 'couch-sixteen.jpg'))
    bpy.ops.render.render(write_still=True)
    print('suite: %s' % scene.render.filepath, flush=True)


if __name__ == '__main__':
    run()
