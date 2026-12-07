"""Each heeled shoe of the study pictured on its own, from six sides (`data/character/heel.tsv`:
`picture`, `view`): the designer's shoe in the designer's own material, on a clear ground, lit
the same from every side (stage.py). Into the work folder's `heel`, a folder a shoe; the study
is only read. `heel_picture.py heel-007` pictures only that one."""
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import heel
import stage
import table


def number(rows, word):
    return float(table.one(rows, word)[0])


def shown(layer):
    for child in layer.children:
        child.exclude = False
        shown(child)


def pieces(source):
    """A shoe's meshes: its collection's, less what it is pictured without; or the one object."""
    col = next((c for c in bpy.data.collections if c.name.strip() == source.strip()), None)
    if col is None:
        return [bpy.data.objects[source]]
    left_out = heel.without().get(source.strip(), ())
    return [obj for obj in col.objects if obj.type == 'MESH' and obj.name.strip() not in left_out]


def run(*only):
    rows = table.rows('heel')
    try:
        bpy.ops.wm.open_mainfile(filepath=str(heel.files()['study']), load_ui=False)
    except RuntimeError as said:  # the study opens with two stray shape keys reported, and is whole
        print('heel_picture: %s' % str(said).splitlines()[0])
    scene = bpy.context.scene
    shown(bpy.context.view_layer.layer_collection)
    for col in bpy.data.collections:
        col.hide_render = False
    eye, lamps = stage.staged(scene, number(rows, 'side'), number(rows, 'sample'), number(rows, 'lens'))
    # The designer's own material, from the shoe file (the study's shoes carry none).
    wanted = table.one(rows, 'material')[0]
    with bpy.data.libraries.load(str(heel.files()['shoe']), link=False) as (src, dst):
        dst.materials = [name for name in src.materials if name == wanted]
    leather = dst.materials[0]
    ours = {eye, *lamps}
    views = [(name, Vector((float(x), float(y), float(z)))) for name, x, y, z in table.of(rows, 'view')]
    folder_root = table.source()['work'] / 'heel'
    for name, source in table.of(rows, 'picture'):
        if only and name not in only:
            continue
        mine = pieces(source)
        for obj in bpy.data.objects:
            obj.hide_render = obj not in ours and obj not in mine
        for obj in mine:
            obj.data.materials.clear()
            obj.data.materials.append(leather)
        centre, reach = stage.framed([p for obj in mine for p in heel.points(obj)])
        folder = folder_root / name
        folder.mkdir(parents=True, exist_ok=True)
        for view, way in views:
            stage.lit(eye, lamps, centre, reach, way)
            scene.render.filepath = str(folder / ('%s-%s.png' % (name, view)))
            bpy.ops.render.render(write_still=True)
        print('heel_picture: %s (%s), %d pieces' % (folder, source.strip(), len(mine)))


if __name__ == '__main__':
    run(*sys.argv[1:])
