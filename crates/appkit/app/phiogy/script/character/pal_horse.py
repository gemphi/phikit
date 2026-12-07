"""The horses of Acro Wars (data/character/pal-horse.tsv): the designer's horse in a coat of the
table's - its body, the net between its dapples, its mane and tail, its stockings deepening down
each leg to the hoof, its muzzle, its hooves. Each face of its skin takes its colour by the bone
that carries it (a leg's lower bones the stocking's, the nose and lips the muzzle's, the haunch
and shoulder the shade's), in steps between them, so the colours run into one another. (Dapples
laid face by face came out as square patches - its faces are large - so the shade goes by bone.)
Only the horse brought into this scene is coloured: the designer's file is only read.

And the horse scenes (`scene` rows): a rider on the horse in each season's land, each horse in
its own coat and cloth, standing or rearing, seen from its own side - made with the trailer's
own staging (pal_rear.py), the rider and horse built once.

    python -I pal_horse.py [number ...]   the scenes, or those named, into the work folder's
                                          pal/horse, and a sheet of them, four across"""
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pal_wear
import table
import usd

SIDE = ('.L', '.R')


def told():
    rows = table.rows('pal-horse')
    coat = {name: dict(zip(('body', 'shade', 'sock', 'mane', 'stocking', 'muzzle', 'hoof'), (body, shade, sock, mane, stocking, muzzle, hoof)))
            for name, body, shade, sock, mane, stocking, muzzle, hoof in table.of(rows, 'coat')}
    scene = [dict(zip(('number', 'world', 'rider', 'coat', 'cloth', 'rise', 'way'), (int(number), world, rider, coat_, cloth, float(rise), Vector((float(x), float(y), float(z))))))
             for number, world, rider, coat_, cloth, rise, x, y, z in table.of(rows, 'scene')]
    return {'scene': scene, 'coat': coat, 'stocking': {bone: float(share) for bone, share in table.of(rows, 'stocking')},
            'muzzle': [(bone, float(share)) for bone, share in table.of(rows, 'muzzle')],
            'shade': [(bone, float(share)) for bone, share in table.of(rows, 'shade')], 'sock': {bone for bone, in table.of(rows, 'sock')}, 'steps': int(table.one(rows, 'ramp')[0])}


def sideless(name):
    """A bone's name without its side: `DEF-forearm.L.001` is `DEF-forearm.001`."""
    for side in SIDE:
        name = name.replace(side, '')
    return name


def shares(body, plan):
    """Each point of the skin: how far it takes the stocking's colour, the muzzle's, the shade's
    and the sock's - each bone's share weighed by how much of the point that bone carries, so
    the colours run across the bones' seams. (By the one bone carrying it most, the muzzle came
    out in square patches where the nose's, lips' and head's skins meet, 7 Dec.)"""
    names = {group.index: sideless(group.name) for group in body.vertex_groups}

    def of(bone):
        return (plan['stocking'].get(bone, 0.0), next((share for prefix, share in plan['muzzle'] if bone.startswith(prefix)), 0.0),
                next((share for prefix, share in plan['shade'] if bone.startswith(prefix)), 0.0), 1.0 if bone in plan['sock'] else 0.0)
    known = {bone: of(bone) for bone in set(names.values())}
    found = []
    for v in body.data.vertices:
        held = [(names[one.group], one.weight) for one in v.groups if one.weight > 0 and one.group in names and names[one.group].startswith('DEF-')]
        whole = sum(weight for _, weight in held)
        found.append(tuple(sum(known[bone][k] * weight for bone, weight in held) / whole for k in range(4)) if whole else (0.0, 0.0, 0.0, 0.0))
    return found


def mixed(a, b, share):
    first, second = (Vector(tuple(int(hexed[k:k + 2], 16) for k in (1, 3, 5))) for hexed in (a, b))
    return '#%02x%02x%02x' % tuple(round(c) for c in first.lerp(second, share))


def coated(horse, name, plan=None):
    """The horse (its meshes, as brought into the scene) in a coat of the table's."""
    plan = plan or told()
    coat = plan['coat'][name]
    body = max(horse, key=lambda thing: len(thing.data.vertices))
    slots = [slot.material.name.split('.')[0] if slot.material else '' for slot in body.material_slots]
    if 'Skin' not in slots:
        raise SystemExit('pal_horse: the horse has no Skin look to colour')
    steps = plan['steps']
    looks = {}

    def look(key, colour, rough):
        made = bpy.data.materials.get('coat-' + key) or pal_wear.toned('coat-' + key, colour, rough)
        made.diffuse_color = (*usd.hexed(colour), 1.0)
        if made.name not in [slot.material.name for slot in body.material_slots if slot.material]:
            body.data.materials.append(made)
        looks[key] = [slot.material for slot in body.material_slots].index(made)
    for k in range(steps):
        look('stocking-%02d' % k, mixed(coat['body'], coat['stocking'], k / (steps - 1)), 0.55)
        look('muzzle-%02d' % k, mixed(coat['body'], coat['muzzle'], k / (steps - 1)), 0.5)
        look('shade-%02d' % k, mixed(coat['body'], coat['shade'] if coat['shade'] != '-' else coat['body'], k / (steps - 1)), 0.6)
    look('sock', coat['sock'] if coat['sock'] != '-' else coat['stocking'], 0.55)
    for thing in horse:
        for slot in thing.material_slots:
            match slot.material.name.split('.')[0] if slot.material else '':
                case 'Hair_Front':
                    slot.material.diffuse_color = (*usd.hexed(coat['mane']), 1.0)
                case 'HOOVES':
                    slot.material.diffuse_color = (*usd.hexed(coat['hoof']), 1.0)
    skin = slots.index('Skin')
    point = shares(body, plan)
    for face in body.data.polygons:
        if face.material_index != skin and not [slot.material.name for slot in body.material_slots][face.material_index].startswith('coat-'):
            continue
        share = {kind: sum(point[i][k] for i in face.vertices) / len(face.vertices) for k, kind in enumerate(('stocking', 'muzzle', 'shade'))}
        if coat['sock'] != '-' and sum(point[i][3] for i in face.vertices) / len(face.vertices) > 0.5:
            face.material_index = looks['sock']  # its white socks over the hooves
            continue
        kind = max(share, key=share.get)
        face.material_index = looks['%s-%02d' % (kind, round(share[kind] * (steps - 1)))]  # (all nothing: the body itself, step 0)
    body.data.update()
    return body


def clothed(scene, colour):
    """The tack's cloth (pal_tack.py's `cloth` look) in a colour."""
    for look in bpy.data.materials:
        if look.name.split('.')[0] == 'cloth':
            look.diffuse_color = (*usd.hexed(colour), 1.0)


def run(*numbers):
    import pal
    import pal_rear
    plan = told()
    rear = pal_rear.told()
    out = pal.folder() / 'horse'
    out.mkdir(parents=True, exist_ok=True)
    chosen = [one for one in plan['scene'] if not numbers or str(one['number']) in numbers]
    for rider in dict.fromkeys(one['rider'] for one in chosen):
        stage = pal_rear.staged(rider, rear)
        for one in [one for one in chosen if one['rider'] == rider]:
            coated(stage['horse'], one['coat'], plan)
            clothed(stage['scene'], one['cloth'])
            way = dict(rear, way=one['way'].normalized())
            pal_rear.posed(stage, way, one['rise'])
            centre, wide = pal_rear.framed(stage, way)
            name = out / ('scene-%02d.png' % one['number'])
            plate = pal_rear.backed(stage, way, one['world'], centre, wide, name.with_name(name.stem + '-plate.png'))
            pal_rear.pictured(stage['scene'], stage['eye'], centre, wide, way, name, plate)
            plate.unlink()
            print('horse: scene %d - %s on a %s horse in %s' % (one['number'], rider, one['coat'], one['world']), flush=True)
    sheet(out, plan)


def sheet(out, plan):
    """The scenes on one sheet, four across: number, world, coat."""
    from PIL import Image, ImageDraw
    shown = [one for one in plan['scene'] if (out / ('scene-%02d.png' % one['number'])).exists()]
    if not shown:
        return
    w, h = (size // 2 for size in Image.open(out / ('scene-%02d.png' % shown[0]['number'])).size)
    page = Image.new('RGB', (w * 4, (h + 30) * ((len(shown) + 3) // 4)), (236, 232, 226))
    pen = ImageDraw.Draw(page)
    for k, one in enumerate(shown):
        x, y = (k % 4) * w, (k // 4) * (h + 30)
        page.paste(Image.open(out / ('scene-%02d.png' % one['number'])).convert('RGB').resize((w, h)), (x, y))
        pen.text((x + 10, y + h + 8), '%d  %s - %s, %s horse' % (one['number'], one['world'], one['rider'], one['coat']), fill=(60, 60, 66))
    page.save(out / 'horses.jpg', quality=90)
    print('horse: sheet %s' % (out / 'horses.jpg'), flush=True)


if __name__ == '__main__':
    run(*sys.argv[1:])
