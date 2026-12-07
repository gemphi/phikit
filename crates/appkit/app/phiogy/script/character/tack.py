"""The horse tack of data/character/tack.tsv, pictured on its own and with the rider:

    py -3.13 -I tack.py            the horse alone and Bata Bing mounted, three sides each

Pictures land in the work folder's pal/tack, ready to copy to _temp/kiro-assets."""
import shutil
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pal
import pal_ride
import pal_show
import pal_tack
import pal_trailer
import pal_wear
import phipal
import table

Z = Vector((0.0, 0.0, 1.0))


def ground(scene, foot):
    held = bmesh.new()
    pal_wear.sheet(held, lambda u, v: Vector((-4.0 + 8.0 * u, -4.0 + 8.0 * v, foot)), 2, 2)
    return pal_wear.placed(scene, 'tack-ground', held, [pal_wear.toned('tack-ground', '#7d7a70', 0.95)])


def framed(scene, eye, things, tag, out):
    low, high = pal.box(things)
    size = tuple(int(cell) for cell in pal_tack.told('size'))
    wide = max(high.z - low.z, (high.y - low.y) * size[1] / size[0], (high.x - low.x) * size[1] / size[0]) * 1.12
    centre = (low + high) / 2
    shots = []
    for index, view in enumerate(table.of(pal_tack.rows(), 'view')):
        way = Vector(tuple(float(cell) for cell in view))
        shots.append(pal_show.shot(scene, eye, centre, way, wide, size, out / ('%s-%d.png' % (tag, index))))
        print('tack: %s view %d' % (tag, index + 1), flush=True)
    return shots


def run():
    scene = bpy.context.scene
    horse_rig, horse = pal_ride.brought(scene)
    horse_rig.animation_data.action = None
    root = pal_trailer.gallop(scene, horse_rig, horse)
    out = pal.folder() / 'tack'
    out.mkdir(parents=True, exist_ok=True)
    pal_show.seen(scene)
    eye = pal.eyed(scene)
    foot = min(pal.box(horse)[0].z, 0.0) - 0.004
    ground(scene, foot)
    mine = pal_tack.built(scene, horse, horse_rig, root, style='wars')
    framed(scene, eye, [thing for thing in scene.objects if thing.type == 'MESH' and not thing.hide_render and thing.name != 'tack-ground'], 'horse', out)

    man = phipal.man_of('bata-bing')
    his = phipal.dressed(man)
    his['rig'].animation_data.action = None
    scene = his['scene']
    mine = list(scene.objects)
    horse_rig, horse = pal_ride.brought(scene)
    horse_rig.animation_data.action = None
    root = pal_trailer.gallop(scene, horse_rig, horse)
    rider = pal_ride.rooted(scene, mine)
    pal_tack.parented(rider, root)
    point, tree = pal_ride.surface(horse)
    seat, wide = pal_ride.back(point, tree)
    pal_ride.seated(his, rider, seat, wide)
    bpy.context.view_layer.update()
    hands = {side: his['rig'].matrix_world @ his['rig'].pose.bones['DEF-hand.%s' % side].head for side in ('L', 'R')}
    coat = next((cells[2] for cells in pal_wear.of('piece', man['look']) if cells[0] in ('coat', 'jacket')), pal_tack.colour('cloth'))
    pal_tack.built(scene, horse, horse_rig, root, cloth_colour=coat, style='wars', hands=hands)
    pal_show.seen(scene)
    eye = pal.eyed(scene)
    foot = min(pal.box(horse)[0].z, 0.0) - 0.004
    ground(scene, foot)
    framed(scene, eye, [thing for thing in scene.objects if thing.type == 'MESH' and not thing.hide_render and thing.name != 'tack-ground'], 'rider', out)
    target = Path(r'C:\Users\phiac\Workspace\gemphi\_temp\kiro-assets\scenes\horse-tack')
    target.mkdir(parents=True, exist_ok=True)
    for picture in out.glob('*.png'):
        shutil.copy2(picture, target / picture.name)
    print('tack: %s -> %s' % (out, target), flush=True)


if __name__ == '__main__':
    run()