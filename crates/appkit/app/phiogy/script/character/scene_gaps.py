"""The missing scenes of fashion-spec.tsv, filled as new generations beside the ones already
rendered (nothing of pal_rear.py's or pal_show_ride.py's is overwritten):

    python -I scene_gaps.py wars    the marshal on the rearing grey horse, in full tack
    python -I scene_gaps.py show    the folk lady on the rearing palomino, in flowered tack
    python -I scene_gaps.py all     both

Pictures are written under the work folder's pal/scenes and copied to
_temp/kiro-assets/scenes."""
import shutil
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import heel
import pal
import pal_folk
import pal_rear
import pal_ride
import pal_show
import pal_show_ride
import pal_tack
import pal_trailer
import pal_wear
import pal_throne
import phipal
import table
import venue

OUT = Path(r'C:\Users\phiac\Workspace\gemphi\_temp\kiro-assets\scenes')
Z = Vector((0.0, 0.0, 1.0))


def ground(scene, foot, colour, name='scene-ground'):
    held = bmesh.new()
    pal_wear.sheet(held, lambda u, v: Vector((-6.0 + 12.0 * u, -6.0 + 12.0 * v, foot)), 2, 2)
    return pal_wear.placed(scene, name, held, [pal_wear.toned(name, colour, 0.95)])


def copied(source, folder, names):
    """The new generation in _temp/kiro-assets, beside the old render kept for comparison."""
    target = OUT / folder
    target.mkdir(parents=True, exist_ok=True)
    for name, new_name in names:
        path = Path(source) / name
        if path.exists():
            shutil.copy2(path, target / new_name)
    return target


def wars():
    plan = pal_rear.told()
    man = phipal.man_of('bata-bing')
    his = phipal.dressed(man)
    his['rig'].animation_data.action = None
    scene = his['scene']
    mine = list(scene.objects)
    horse_rig, horse = pal_ride.brought(scene)
    horse_rig.animation_data.action = None
    pal_rear.toned(horse, plan)
    root = pal_trailer.gallop(scene, horse_rig, horse)
    bpy.context.view_layer.update()
    planted = pal_rear.hooves(horse)
    rider = pal_ride.rooted(scene, mine)
    pal_tack.parented(rider, root)
    point, tree = pal_ride.surface(horse)
    seat, wide = pal_ride.back(point, tree)
    pal_ride.seated(his, rider, seat, wide)
    his['ride-pose'] = {bone: his['rig'].pose.bones[bone].matrix_basis.copy() for bone, _ in plan['aims']}
    coat = next((cells[2] for cells in pal_wear.of('piece', man['look']) if cells[0] in ('coat', 'jacket')), pal_tack.colour('cloth'))
    bpy.context.view_layer.update()
    hands = {side: his['rig'].matrix_world @ his['rig'].pose.bones['DEF-hand.%s' % side].head for side in ('L', 'R')}
    hands = {'L': hands['L'], 'R': hands['L']}  # the marshal takes both reins in his left hand
    pal_tack.built(scene, horse, horse_rig, root, cloth_colour=coat, style='wars', hands=hands)
    pal_rear.draped([thing for thing in mine if thing.type == 'MESH' and thing.name.startswith((man['look'] + '-', 'cloak'))], horse)
    pal_show.seen(scene)
    eye = pal.eyed(scene)
    out = pal.folder() / 'scenes' / 'acro-wars-trailer'
    out.mkdir(parents=True, exist_ok=True)
    pal_rear.reared(horse_rig, root, horse, plan, 1.0, planted)
    pal_rear.rested(his, plan)
    pal_rear.leaned(his['rig'], plan, 1.0)
    bpy.context.view_layer.update()
    shown = [thing for thing in scene.objects if thing.type == 'MESH' and not thing.hide_render and not thing.name.startswith(('rear-slope', 'scene-ground'))]
    low, high = pal.box(shown)
    centre, wide = (low + high) / 2, max(high.z - low.z, high.y - low.y) * plan['room']
    plate = None
    if plan['world']:
        venue.aimed(eye, plan['way'], centre, wide, plan['lens'])
        scene.render.resolution_x, scene.render.resolution_y = plan['size']
        plate = pal_throne.plated(scene, eye, plan['world'], planted, out / 'plate.png')
        side, ahead, behind = (float(cell) for cell in table.one(pal.rows(), 'rear-shadow'))
        pal_throne.shadowed(scene, eye, plate, planted - Vector((side, ahead, 0.0)), planted + Vector((side, behind, 0.0)))
    else:
        ground(scene, planted.z - 0.005, plan['ground'])
    hero = out / 'hero-tack.png'
    pal_rear.pictured(scene, eye, centre, wide, plan, hero, plate)
    print('scene: Acro Wars trailer in tack, %s' % hero, flush=True)
    old = pal.folder() / 'rear' / 'bata-bing' / 'hero.png'
    target = copied(out, 'acro-wars-trailer', [('hero-tack.png', 'hero-tack.png')])
    if old.exists():
        shutil.copy2(old, target / 'hero-previous.png')
    print('scene: %s' % target, flush=True)


def show():
    import act
    import partner
    plan = pal_show_ride.told()
    ready = partner.dressed()
    scene, rig = ready['scene'], ready['rig']
    act.struck(rig, act.moves('pal-show-move')['ride'], heel.TURN.get(ready.get('shoe'), 0.0))
    pal_show_ride.folk(scene, ready)
    mine = list(scene.objects)
    horse_rig, horse = pal_ride.brought(scene)
    horse_rig.animation_data.action = None
    pal_rear.toned(horse, plan)
    root = pal_trailer.gallop(scene, horse_rig, horse)
    bpy.context.view_layer.update()
    planted = pal_rear.hooves(horse)
    point, tree = pal_ride.surface(horse)
    seat, _ = pal_ride.back(point, tree)
    rider = pal_ride.rooted(scene, mine)
    pal_tack.parented(rider, root)
    bpy.context.view_layer.update()
    fork = (rig.matrix_world @ rig.pose.bones['DEF-thigh.L'].head + rig.matrix_world @ rig.pose.bones['DEF-thigh.R'].head) / 2
    rider.location += seat + Z * plan['seat'] - fork
    bpy.context.view_layer.update()
    hands = {side: rig.matrix_world @ rig.pose.bones['DEF-hand.%s' % side].head for side in ('L', 'R')}
    pal_tack.built(scene, horse, horse_rig, root, cloth_colour=plan['cloth'], style='show', hands=hands)
    flowers = pal_show_ride.flowers(scene, horse, plan)
    pal_tack.parented(flowers, root)
    ground(scene, planted.z - 0.005, '#4a7038', 'show-ground')
    pal_show.seen(scene)
    eye = pal.eyed(scene)
    out = pal.folder() / 'scenes' / 'acro-show-ride'
    out.mkdir(parents=True, exist_ok=True)
    pal_rear.reared(horse_rig, root, horse, plan, 1.0, planted)
    bpy.context.view_layer.update()
    shown = [thing for thing in scene.objects if thing.type == 'MESH' and not thing.hide_render and thing.name not in ('show-ground',)]
    low, high = pal.box(shown)
    centre, wide = (low + high) / 2, max(high.z - low.z, high.y - low.y) * plan['room']
    key = out / 'key-tack.png'
    pal_rear.pictured(scene, eye, centre, wide, plan, key)
    print('scene: Acro Show ride in flowered tack, %s' % key, flush=True)
    target = copied(out, 'acro-show-ride', [('key-tack.png', 'key-tack.png')])
    old = pal.folder() / 'show' / 'ride' / 'key.png'
    if old.exists():
        shutil.copy2(old, target / 'key-previous.png')
    print('scene: %s' % target, flush=True)


def lady_coat():
    """The ladies' pink camouflage coat, its smooth print rendered at last (fashion-spec.tsv:
    `ladies-coat`), beside the first prince-coat pictures."""
    import pal_prince
    import partner
    out = pal.folder() / 'prince-coat-v2'
    partner.folder = lambda: out
    pal_prince.placed()
    pal_prince.coated()
    names = pal_prince.viewed()
    partner.run()
    pal_prince.sheeted(names)
    target = OUT / 'ladies-coat'
    target.mkdir(parents=True, exist_ok=True)
    for picture in out.glob('*.jpg'):
        shutil.copy2(picture, target / picture.name)
    old = pal.folder() / 'prince-coat'
    if old.exists():
        for picture in old.glob('*.jpg'):
            shutil.copy2(picture, target / ('previous-' + picture.name))
    print('scene: ladies coat -> %s' % target, flush=True)


if __name__ == '__main__':
    match sys.argv[1:]:
        case ['wars']:
            wars()
        case ['show']:
            show()
        case ['lady-coat']:
            lady_coat()
        case ['all']:
            wars()
            show()
            lady_coat()
        case _:
            raise SystemExit(__doc__)