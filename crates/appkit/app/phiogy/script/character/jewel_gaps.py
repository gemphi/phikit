"""The jewels that filled show.tsv's open rows, pictured alone and with the character:

    python -I jewel_gaps.py

The lone pictures come from worn_picture.py; this script adds the character wearing each.
Outputs are copied to _temp/kiro-assets/fashion/show-jewels."""
import shutil
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import colourway
import cuff
import heel
import lobe
import lobe_picture
import make
import picture
import rope
import stage
import table

OUT = Path(r'C:\Users\phiac\Workspace\gemphi\_temp\kiro-assets\fashion\show-jewels')


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    work = table.source()['work']
    for kind, name in (('rope', 'rope-26'), ('cuff', 'cuff-19'), ('cuff', 'cuff-20')):
        source = work / kind / ('%s.png' % name)
        if source.exists():
            shutil.copy2(source, OUT / ('%s-alone.png' % name))
    source = table.source()
    bpy.ops.wm.open_mainfile(filepath=str(source['work'] / 'character-set.blend'), load_ui=False)
    scene = bpy.context.scene
    rig = bpy.data.objects[source['rig']]
    colourway.stand(rig)
    heel.stood(rig, 0.0)
    thing = {one['key']: bpy.data.objects[one['key']] for one in source['part']}
    people, _, _, _ = make.read()
    person = next(one for one in people if one['key'] == 'phigal-21')
    make.worn(person, {one['key']: thing[one['key']] for one in source['part'] if one['file'] == 'face' or one['folder'] == 'hair'})
    picture.worn_colour(person, source)
    picture.made_up(scene, person, source, thing['skin'])
    show = picture.shown(person, source)
    for thing_obj in scene.objects:
        thing_obj.hide_render = thing_obj.type != 'MESH' or thing_obj.name not in show
    eye, lamps = stage.staged(scene, 1000, 16, 85)
    # With the character: the plain Workbench view (fast, as the character line-ups are);
    # the lone jewels keep their Cycles pictures from worn_picture.py.
    import pal_show
    pal_show.seen(scene)
    material, glass = lobe.looks()
    body_points = [thing[key].matrix_world @ v.co for key in ('body', 'skin') if key in thing for v in thing[key].data.vertices]
    centre, reach = stage.framed(body_points)
    made = []
    for kind, name, module, keys in (('rope', 'rope-26', rope, rope.on()[0]), ('cuff', 'cuff-19', cuff, cuff.on()), ('cuff', 'cuff-20', cuff, cuff.on())):
        for old in made:
            old.hide_render = True
        worn = module.worn_on(scene, name, [thing[key] for key in keys], rig, material, *(() if kind == 'cuff' else (glass,)))
        made.append(worn)
        stage.lit(eye, lamps, centre, reach, Vector((0.0, -1.0, 0.15)), near=stage.REACH / reach)
        scene.render.filepath = str(OUT / ('%s-worn.png' % name))
        bpy.ops.render.render(write_still=True)
        spots = [worn.matrix_world @ v.co for v in worn.data.vertices]
        near, close = stage.framed(spots)
        stage.lit(eye, lamps, near, close, Vector((0.35, -1.0, 0.25)), near=stage.REACH / close)
        scene.render.filepath = str(OUT / ('%s-close.png' % name))
        bpy.ops.render.render(write_still=True)
        print('jewel: %s with the character' % name, flush=True)
    print('jewel: %s' % OUT, flush=True)


if __name__ == '__main__':
    run()