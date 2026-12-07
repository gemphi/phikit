"""Every necklace (rope.py), cuff (cuff.py), tiara (crown.py) and brooch (pin.py) pictured on its own, on the stage of stage.py,
as it lies on the first character standing - the character itself left out of the picture -
into the work folder's `rope`, `cuff`, `crown` and `pin`.
  python -I worn_picture.py [name ...]   only those; none: all"""
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import colourway
import crown
import cuff
import heel
import lobe
import lobe_picture
import pin
import rope
import stage
import table

# From where each kind is pictured: a necklace from the front, a little above; a cuff from the
# front of its own arm.
WAY = {'rope': (0.0, -1.0, 0.12), 'cuff': (0.45, -1.0, 0.35), 'crown': (0.0, -1.0, 0.30), 'pin': (0.0, -1.0, 0.0)}


def run(*only):
    source = table.source()
    bpy.ops.wm.open_mainfile(filepath=str(source['work'] / 'character-set.blend'), load_ui=False)
    scene = bpy.context.scene
    rig = bpy.data.objects[source['rig']]
    colourway.stand(rig)
    heel.stood(rig, 0.0)
    thing = {one['key']: bpy.data.objects[one['key']] for one in source['part']}
    number = {word: float(table.one(table.rows('lobe'), word)[0]) for word in ('side', 'sample', 'lens')}
    for item in scene.objects:
        item.hide_render = True
    eye, lamps = stage.staged(scene, number['side'], number['sample'], number['lens'])
    scene.cycles.film_transparent_glass = True
    lobe_picture.mirrored(scene.world)
    material, glass = lobe.looks()
    for kind, module, keys in (('rope', rope, rope.on()[0]), ('cuff', cuff, cuff.on()), ('crown', crown, crown.on()), ('pin', pin, rope.on()[0])):
        folder = source['work'] / kind
        folder.mkdir(parents=True, exist_ok=True)
        for name in module.designs():
            if only and name not in only:
                continue
            made = module.worn_on(scene, name, [thing[key] for key in keys], rig, material, *(() if kind == 'cuff' else (glass,)))
            spots = [made.matrix_world @ v.co for v in made.data.vertices]
            # A cuff worn on both wrists is pictured on the left one: the pair, a forearm apart, would be two specks.
            centre, reach = stage.framed([p for p in spots if p.x > 0] if kind == 'cuff' else spots)
            stage.lit(eye, lamps, centre, reach, Vector(WAY[kind]), near=stage.REACH / reach)
            scene.render.filepath = str(folder / ('%s.png' % name))
            bpy.ops.render.render(write_still=True)
            made.hide_render = True
            print('worn_picture: %s, %.0f mm across' % (name, 2000 * reach))


if __name__ == '__main__':
    run(*sys.argv[1:])
