"""The Acro Show ride (data/character/pal.tsv's `show-` rows; the client's reference of 4 Dec:
a girl in folk costume on a rearing palomino whose tack is dressed in flowers - the look only).
A phigal (the singer session's partner.py brings her in, as she is dressed there) struck in the
riding move of pal-show-move.tsv (act.struck, as her own moves are struck), set on the saddle
of the palomino; the horse dressed with flowers along its mane and a garland round its neck and
a coloured saddle cloth, then reared as the Acro Wars trailer rears it (pal_rear); on a green
ground. The rise in frames, its last the key picture, and an animated picture of it.

    python -I pal_show_ride.py          pictures in the work folder's pal/show/ride

The designer's and the other sessions' files are only read."""
import math
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pal
import pal_rear
import pal_ride
import pal_show
import pal_trailer
import pal_wear
import table

Z = Vector((0.0, 0.0, 1.0))


def told():
    """The trailer's rear, with the show's own horse colours, ground, eye and flowers."""
    rows = pal.rows()
    plan = pal_rear.told()
    view = table.one(rows, 'show-view')
    flower = table.one(rows, 'show-flower')
    plan.update({'coat': table.one(rows, 'show-coat')[0], 'sky': tuple(table.one(rows, 'show-sky')),
                 'way': Vector(tuple(float(cell) for cell in view[:3])), 'lens': float(view[3]), 'room': float(view[4]),
                 'cloth': table.one(rows, 'show-cloth')[0], 'seat': float(table.one(rows, 'show-seat')[0]),
                 'petal': flower[:4], 'leaf': flower[4], 'size': plan['size'], 'bloom': float(flower[5]), 'apart': float(flower[6]), 'neck': float(flower[7])})
    return plan


def bloom(held, at, out, size, index):
    """A flower: five petals round a heart, facing out from the horse."""
    side = out.cross(Z).normalized() if abs(out.dot(Z)) < 0.9 else Vector((1.0, 0.0, 0.0))
    up = side.cross(out).normalized()
    for k in range(5):
        turn = 2 * math.pi * k / 5
        pal_wear.ball(held, at + (side * math.cos(turn) + up * math.sin(turn)) * size, (size * 0.75,) * 3, index)
    pal_wear.ball(held, at + out * size * 0.3, (size * 0.5,) * 3, 4)


def flowers(scene, horse, plan):
    """Flowers along the ridge of its mane and a garland round the foot of its neck, in turn
    of the petals' colours; a heart of yellow-green."""
    point, _ = pal_ride.surface(horse)
    ys = [p.y for p in point]
    head, tail = min(ys), max(ys)
    held = bmesh.new()
    count = 0
    y = head + (tail - head) * 0.08
    while y < head + (tail - head) * 0.34:  # the neck's ridge, from behind the ears to the withers
        ridge = [p for p in point if abs(p.y - y) < 0.02 and abs(p.x) < 0.05]
        if ridge:
            top = max(ridge, key=lambda p: p.z)
            bloom(held, top + Z * plan['bloom'] * 0.6, Z, plan['bloom'], count % 4)
            count += 1
        y += plan['apart']
    ring_y = head + (tail - head) * 0.30
    ring = [p for p in point if abs(p.y - ring_y) < 0.015]
    crest = max((p.z for p in ring), default=0.0)
    ring = [p for p in ring if p.z > crest - plan['neck']]  # the neck alone: the forelegs at rest pass there too, and flowers on them hung in the air once it reared
    if ring:
        middle = sum(ring, Vector()) / len(ring)
        for k in range(14):
            turn = 2 * math.pi * k / 14
            way = Vector((math.sin(turn), 0.0, math.cos(turn)))
            far = max(ring, key=lambda p: (p - middle).normalized().dot(way))
            if far.z < middle.z - 0.05 and abs(far.x) < 0.05:
                continue  # not under its chest
            out = (far - middle)
            out.y = 0.0
            bloom(held, far + out.normalized() * plan['bloom'] * 0.5, out.normalized(), plan['bloom'], count % 4)
            count += 1
    looks = [pal_wear.toned('show-petal-%d' % k, colour, 0.6) for k, colour in enumerate(plan['petal'])] + [pal_wear.toned('show-heart', plan['leaf'], 0.6)]
    print('show: %d flowers on the horse' % count, flush=True)
    return pal_wear.placed(scene, 'show-flowers', held, looks)


def folk(scene, ready):
    """Her own look put away (`show-hide`: the things of it, and the masks that leave her skin
    undrawn under it) and the folk costume made on her as she now sits (pal_folk)."""
    import pal_folk
    gone = [cells[0] for cells in table.of(pal.rows(), 'show-hide')]
    for thing in scene.objects:
        if any(thing.name.startswith(start) for start in gone):
            thing.hide_render = True
    body = ready['thing']['body']
    for mod in body.modifiers:
        if mod.type == 'MASK':
            mod.show_render = mod.show_viewport = False
    heads = [thing for key, thing in ready['thing'].items() if hasattr(thing, 'type') and thing.type == 'MESH' and not thing.hide_render
             and key.startswith(tuple(cells[0] for cells in table.of(pal.rows(), 'show-head')))]
    pal_folk.dressed(scene, ready['rig'], body, heads)


def run():
    import act
    import heel
    import partner
    from PIL import Image
    plan = told()
    ready = partner.dressed()
    scene, rig = ready['scene'], ready['rig']
    act.struck(rig, act.moves('pal-show-move')['ride'], heel.TURN.get(ready.get('shoe'), 0.0))
    folk(scene, ready)
    mine = list(scene.objects)  # her and everything she now wears (taken before the costume, it was left where she stood, 4 Dec)
    horse_rig, horse = pal_ride.brought(scene)
    horse_rig.animation_data.action = None
    import pal_horse
    pal_horse.coated(horse, plan['coat'])  # (the coat table's palomino; its own tone rows were the horse's colours before it, 6 Dec)
    root = pal_trailer.gallop(scene, horse_rig, horse)
    bpy.context.view_layer.update()
    planted = pal_rear.hooves(horse)
    point, tree = pal_ride.surface(horse)
    seat, _ = pal_ride.back(point, tree)
    rider = pal_ride.rooted(scene, mine)
    bpy.context.view_layer.update()
    fork = (rig.matrix_world @ rig.pose.bones['DEF-thigh.L'].head + rig.matrix_world @ rig.pose.bones['DEF-thigh.R'].head) / 2
    rider.location += seat + Z * plan['seat'] - fork
    bpy.context.view_layer.update()
    dressed = [pal_ride.cloth(scene, tree, seat, plan['cloth']), flowers(scene, horse, plan)]
    for thing in [rider, *dressed]:
        was = thing.matrix_world.copy()
        thing.parent = root
        thing.matrix_world = was
    pal_show.seen(scene)
    eye = pal.eyed(scene)
    out = pal.folder() / 'show' / 'ride'
    out.mkdir(parents=True, exist_ok=True)
    pal_rear.reared(horse_rig, root, horse, plan, 1.0, planted)
    shown = [thing for thing in scene.objects if thing.type == 'MESH' and not thing.hide_render]
    low, high = pal.box(shown)
    centre, wide = (low + high) / 2, max(high.z - low.z, high.y - low.y) * plan['room']
    frames = []
    count = plan['rise'] + plan['hold']
    for index in range(count):
        share = min(index / max(plan['rise'] - 1, 1), 1.0)
        share = share * share * (3 - 2 * share)
        pal_rear.reared(horse_rig, root, horse, plan, share, planted)
        frames.append(pal_rear.pictured(scene, eye, centre, wide, plan, out / ('rise-%03d.png' % index)))
        if index % 12 == 0:
            print('show: frame %d of %d, risen %.0f%%' % (index + 1, count, 100 * share), flush=True)
    key = out / 'key.png'
    Image.open(frames[-1]).save(key)
    pictures = [Image.open(one).convert('RGB') for one in frames]
    moving = out / 'ride.webp'
    pictures[0].save(moving, save_all=True, append_images=pictures[1:], duration=int(1000 / plan['fps']), loop=0, quality=85)
    print('show: key %s' % key, flush=True)
    print('show: rise %s' % moving, flush=True)


if __name__ == '__main__':
    match sys.argv[1:]:
        case []:
            run()
        case _:
            raise SystemExit(__doc__)
