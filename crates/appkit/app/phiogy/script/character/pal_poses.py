"""The sixteen show poses (data/character/pal-pose.tsv): a phigal (partner.py's, as the singer
session dresses her) struck in each - a move of pal-show-move.tsv, or the singer's own where one
already is the pose (act.tsv) - on the Acro Show set (pal_set.py), seen from the pose's own way;
a picture each into the work folder's pal/pose and a sheet of the sixteen.

    python -I pal_poses.py [name ...]    every pose, or those named

The designer's and the other sessions' files are only read."""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pal
import pal_tuck
import table


def poses():
    return [(number, name, where, move, Vector((float(x), float(y), float(z))), after, tuple(math.radians(float(a)) for a in (tx, ty, tz))) for number, name, where, move, x, y, z, tx, ty, tz, after in table.of(table.rows('pal-pose'), 'pose')]


def run(*only):
    import act
    import heel
    import partner
    import pal_rear
    import pal_set
    import pal_show
    from PIL import Image, ImageDraw
    ready = partner.dressed()
    scene, rig = ready['scene'], ready['rig']
    her = [thing for thing in scene.objects if thing.type == 'MESH' and not thing.hide_render]
    shoe = [bpy.data.objects[key] for key in heel.keys(ready['shoe']) if key in bpy.data.objects]
    worn = [thing for thing in her if thing not in shoe and thing != ready['thing']['body']]
    ground = pal.box(her)[0].z  # where her feet stand as she is brought in
    import pal_ride
    whole = pal_ride.rooted(scene, list(scene.objects))  # all of her under one parent, turned and set down as one: her clothes are bound to her body, and turned alone with her rig they tore (4 Dec)
    whole.rotation_mode = 'XYZ'
    pal_set.built(scene)
    pal_show.seen(scene)
    eye = pal.eyed(scene)
    told = pal_set.rows()
    view = table.one(told, 'view')
    plan = {'lens': float(view[3]), 'size': (900, 1200), 'sky': tuple(table.one(told, 'sky'))}
    out = pal.folder() / 'pose'
    out.mkdir(parents=True, exist_ok=True)
    moves = {}
    shots = []
    for number, name, where, move, way, after, turn in poses():
        if only and name not in only:
            continue
        whole.location = (0.0, 0.0, 0.0)
        if where not in moves:
            moves[where] = act.moves(where)
        act.struck(rig, moves[where][move], heel.TURN.get(ready.get('shoe'), 0.0))
        tuck = {name: many for name, many in pal_tuck.tucked(rig, shoe, worn).items() if many}  # her trousers end inside her shoes, as this pose stands
        # Seen from behind, she is turned about and seen from before, so the set stays behind
        # her (an eye behind her looked through the sofa, 4 Dec).
        turned = way.y > 0
        whole.rotation_euler = (turn[0], turn[1], turn[2] + (math.pi if turned else 0.0))
        if turned:
            way = Vector((-way.x, -way.y, way.z))
        bpy.context.view_layer.update()
        # Set down on the ground by her lowest point: a pose turned about her root (lying,
        # upside down) sank into the ground or hung in the air.
        low, _ = pal.box([thing for thing in her if not thing.hide_render])
        whole.location.z += ground - low.z
        bpy.context.view_layer.update()
        low, high = pal.box([thing for thing in her if not thing.hide_render])
        plan['way'] = way
        across, down = plan['size']
        wide = max(high.z - low.z, max(high.x - low.x, high.y - low.y) * down / across) * 1.2  # the lens fits the picture's longer side (its height here): all of her, head to foot
        shot = pal_rear.pictured(scene, eye, (low + high) / 2, wide, plan, out / ('%s-%s.png' % (number.zfill(2), name)))
        shots.append((number, name, shot))
        print('pose: %s %s (after %s); tucked %s' % (number, name, after, tuck), flush=True)
    if not shots:
        return
    w, h = plan['size'][0] // 3, plan['size'][1] // 3
    page = Image.new('RGB', (w * 4, (h + 30) * ((len(shots) + 3) // 4)), (236, 232, 226))
    pen = ImageDraw.Draw(page)
    for k, (number, name, shot) in enumerate(shots):
        x, y = (k % 4) * w, (k // 4) * (h + 30)
        page.paste(Image.open(shot).convert('RGB').resize((w, h)), (x, y))
        pen.text((x + 8, y + h + 8), '%s %s' % (number, name), fill=(60, 60, 66))
    page.save(out / 'poses.jpg', quality=90)
    print('pose: sheet %s' % (out / 'poses.jpg'), flush=True)


if __name__ == '__main__':
    run(*sys.argv[1:])
