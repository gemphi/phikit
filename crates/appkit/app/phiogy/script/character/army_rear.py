"""The rearing-horse hero across the mounted army (data/character/army-hero.tsv): each mounted
group's four men on the rearing horse, in his group's own look, his horse's colour and the
group's saddle cloth. The first hero is untouched; these are a new generation.

    python -I army_rear.py commanders       one of each mounted group (their pal/army blends)
    python -I army_rear.py group <key>      one group's four
    python -I army_rear.py all              all 44 mounted men

Pictures land in _temp/kiro-assets/scenes/army-rear, with a sheet a group, an army sheet and
an index. Existing pictures are skipped, so a run resumes."""
import shutil
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pal
import pal_army
import pal_horse
import pal_rear
import pal_ride
import pal_show
import pal_tack
import pal_trailer
import phipal
import table
import usd

ROOT = Path(r'C:\Users\phiac\Workspace\gemphi\_temp\kiro-assets\scenes')
FORCE = False


def told():
    rows = table.rows('army-hero')
    plan = pal_army.told()
    pal_army.worn(plan)
    # The army's looks read with pal.tsv: hold the base rows and the extra looks directly, so
    # a long run's pal.rows can never come back with only the extra rows (pal_ear needs
    # pal.tsv's own ear-head row).
    extra = pal_army.looks(plan)
    base = table.rows('pal')
    pal.rows = lambda: base + extra
    horses = {key: cells for key, *cells in table.of(table.rows('pal-army'), 'horse')}
    return {'plan': plan, 'rows': rows, 'horses': horses,
            'out': next((cells[0] for cells in table.of(rows, 'out')), 'army-rear'),
            'across': int(next((cells[0] for cells in table.of(rows, 'sheet')), 2)),
            'rear': pal_rear.told(), 'horse_plan': pal_horse.told()}


def coloured(scene, cloth, trim):
    """The tack's cloth and trim in the group's colours (pal_tack names its looks)."""
    for look in bpy.data.materials:
        name = look.name.split('.')[0]
        if name == 'tack-cloth':
            look.diffuse_color = (*usd.hexed(cloth), 1.0)
        elif name == 'tack-trim':
            look.diffuse_color = (*usd.hexed(trim), 1.0)


def horse_colours(world, group):
    tone, cloth, trim = world['horses'][group['key']]
    return tone, cloth, world['plan']['lace'].get(trim, trim)


def sanitised(scene):
    """No cloth left as an exploded modifier stack: a solidify (or a shrinkwrap) on a group
    look's cut piece can throw a point metres out, which both spoils the picture and drags the
    camera's frame wide. Such a piece keeps its armature and its own mesh, loses the rest."""
    deps = bpy.context.evaluated_depsgraph_get()
    for thing in scene.objects:
        if thing.type != 'MESH' or thing.hide_render:
            continue
        corners = [thing.matrix_world @ Vector(corner) for corner in thing.evaluated_get(deps).bound_box]
        if max(max(c[i] for c in corners) - min(c[i] for c in corners) for i in range(3)) <= 5.0:
            continue
        for modifier in list(thing.modifiers):
            if modifier.type != 'ARMATURE':
                thing.modifiers.remove(modifier)
        print('army-rear: %s had an exploded modifier stack; kept its own mesh' % thing.name, flush=True)


def placed(world, group, index):
    tone_name, cloth, trim = horse_colours(world, group)
    rear = dict(world['rear'])
    pal_horse.coated(world['horse'], tone_name, world['horse_plan'])
    coloured(world['scene'], cloth, trim)
    pal_rear.posed(world['stage'], rear, 1.0)
    bpy.context.view_layer.update()
    sanitised(world['scene'])
    bpy.context.view_layer.update()
    centre, wide = pal_rear.framed(world['stage'], rear)
    out = pal.folder() / 'scenes' / world['out'] / group['key'] / world['key']
    out.mkdir(parents=True, exist_ok=True)
    plate = pal_rear.backed(world['stage'], rear, rear['world'], centre, wide, out / 'plate.png') if rear['world'] else None
    hero = pal_rear.pictured(world['scene'], world['stage']['eye'], centre, wide, rear, out / 'hero.png', plate)
    destination = ROOT / world['out'] / group['key'] / ('%s.png' % world['key'])
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(hero, destination)
    print('army-rear: %-18s %-18s %s' % (group['key'], world['key'], world['plan']['rank'][group['key']][index]), flush=True)
    return destination


def from_blend(key, group, index, world):
    """A commander already made in pal/army's group look: his blend opened and ridden, so the
    army's heroes do not rebuild the group's clothes a man at a time."""
    destination = ROOT / world['out'] / group['key'] / ('%s.png' % key)
    if destination.exists() and not FORCE:
        print('army-rear: %s already made' % key, flush=True)
        return destination
    from mathutils.bvhtree import BVHTree
    import pal_rig
    source = pal.folder() / 'army' / ('%s.blend' % group['key'])
    rear = dict(world['rear'])
    stage = pal_rear.staged('horse', rear)
    scene = stage['scene']
    with bpy.data.libraries.load(str(source), link=False) as (there, here):
        here.collections = [group['key']]
    held = here.collections[0]
    scene.collection.children.link(held)
    rider_things = list(held.objects)
    rig = next(thing for thing in rider_things if thing.type == 'ARMATURE')
    if rig.animation_data:
        rig.animation_data.action = None
    body = next(thing for thing in rider_things if thing.type == 'MESH' and thing.find_armature() == rig and thing.vertex_groups)
    points = [body.matrix_world @ v.co for v in body.data.vertices]
    faces = [tuple(face.vertices) for face in body.data.polygons]
    his = {'scene': scene, 'rig': rig, 'bind': {'his': pal_rig.measures(points, BVHTree.FromPolygons(points, faces))}}
    horse_rig, horse = stage['rig'], stage['horse']
    root = stage['root']
    rider = pal_ride.rooted(scene, rider_things)
    pal_tack.parented(rider, root)
    point, tree = pal_ride.surface(horse)
    seat, wide = pal_ride.back(point, tree)
    pal_ride.seated(his, rider, seat, wide)
    his['ride-pose'] = {bone: rig.pose.bones[bone].matrix_basis.copy() for bone, _ in rear['aims']}
    bpy.context.view_layer.update()
    hands = {side: rig.matrix_world @ rig.pose.bones['DEF-hand.%s' % side].head for side in ('L', 'R')}
    hands = {'L': hands['L'], 'R': hands['L']}
    tone_name, cloth, trim = horse_colours(world, group)
    pal_tack.built(scene, horse, horse_rig, root, cloth_colour=cloth, trim=trim, style='wars', hands=hands)
    # The trailer's own tack rows leave the leg boots out of its shot (rear-tack).
    for thing in list(scene.objects):
        if thing.name.startswith('tack-') and '-boot-' in thing.name:
            bpy.data.objects.remove(thing)
    pal_rear.draped([thing for thing in rider_things if thing.type == 'MESH' and thing.name.startswith((group['key'] + '-', 'cloak')) and ('-coat' in thing.name or 'cloak' in thing.name)], horse)
    pal_rear.posed(stage, rear, 1.0)
    pal_rear.rested(his, rear)
    pal_rear.leaned(rig, rear, 1.0)
    bpy.context.view_layer.update()
    world = {**world, 'scene': scene, 'horse': horse, 'stage': stage, 'key': key}
    return placed(world, group, index)


def hero(key, group, index, world):
    """One man on the rearing horse: his group's look, his horse's colour, his cloth. The
    group's look is given to phipal.man_of for this run only; the cast's own rows are read."""
    destination = ROOT / world['out'] / group['key'] / ('%s.png' % key)
    if destination.exists() and not FORCE:
        print('army-rear: %s already made' % key, flush=True)
        return destination
    rear = dict(world['rear'])
    original = phipal.man_of

    def of_group(asked):
        man = dict(original(asked))
        if asked == key:
            man['look'] = group['key']
            man['name'] = '%s - %s' % (group['name'], world['plan']['rank'][group['key']][index])
        return man

    phipal.man_of = of_group
    try:
        stage = pal_rear.staged(key, rear)
    finally:
        phipal.man_of = original
    # Only the coat's skirts lie on the horse: the glove's shrinkwrap on a group look's
    # detailed mesh sent its evaluated bounds hundreds of metres out (6 Dec).
    for thing in stage['scene'].objects:
        if thing.type == 'MESH' and 'rear-drape' in thing.modifiers and '-coat' not in thing.name and 'cloak' not in thing.name:
            thing.modifiers.remove(thing.modifiers['rear-drape'])
    world = {**world, 'scene': stage['scene'], 'horse': stage['horse'], 'stage': stage, 'key': key}
    return placed(world, group, index)


def sheet(world, groups, only_commanders=False):
    from PIL import Image, ImageDraw
    out = ROOT / world['out']
    for group in groups:
        members = world['plan']['member'][group['key']][:1 if only_commanders else 4]
        tiles = []
        for index, key in enumerate(members):
            picture = out / group['key'] / ('%s.png' % key)
            if picture.exists():
                tiles.append((key, world['plan']['rank'][group['key']][index], Image.open(picture).convert('RGB')))
        if not tiles:
            continue
        across = min(world['across'], len(tiles))
        rows = (len(tiles) + across - 1) // across
        w, h = 540, 675
        page = Image.new('RGB', (across * w, rows * (h + 44)), (236, 232, 226))
        pen = ImageDraw.Draw(page)
        for index, (key, rank, image) in enumerate(tiles):
            x, y = (index % across) * w, (index // across) * (h + 44)
            page.paste(image.resize((w, h)), (x, y))
            pen.text((x + 8, y + h + 5), key, fill=(40, 40, 48))
            pen.text((x + 8, y + h + 23), rank, fill=(80, 80, 90))
        page.save(out / group['key'] / 'sheet.jpg', quality=90)
        print('army-rear: sheet %s' % group['key'], flush=True)
    tiles = []
    for group in groups:
        key = world['plan']['member'][group['key']][0]
        picture = out / group['key'] / ('%s.png' % key)
        if picture.exists():
            tiles.append((group, key, Image.open(picture).convert('RGB')))
    if tiles:
        across = 4
        w, h = 540, 675
        rows = (len(tiles) + across - 1) // across
        page = Image.new('RGB', (across * w, rows * (h + 44)), (236, 232, 226))
        pen = ImageDraw.Draw(page)
        for index, (group, key, image) in enumerate(tiles):
            x, y = (index % across) * w, (index // across) * (h + 44)
            page.paste(image.resize((w, h)), (x, y))
            pen.text((x + 8, y + h + 5), '%d %s' % (group['number'], group['name']), fill=(40, 40, 48))
            pen.text((x + 8, y + h + 23), key, fill=(80, 80, 90))
        page.save(out / 'army.jpg', quality=90)
        work = pal.folder() / 'scenes' / world['out']
        work.mkdir(parents=True, exist_ok=True)
        shutil.copy2(out / 'army.jpg', work / 'army.jpg')
        print('army-rear: army sheet %s' % (out / 'army.jpg'), flush=True)


def index(world):
    out = ROOT / world['out']
    out.mkdir(parents=True, exist_ok=True)
    with (out / 'index.tsv').open('w', encoding='utf-8', newline='\n') as held:
        held.write('group\tmember\trank\tfile\n')
        for group in world['plan']['group']:
            if group['key'] not in world['horses']:
                continue
            for index, key in enumerate(world['plan']['member'][group['key']]):
                picture = out / group['key'] / ('%s.png' % key)
                if picture.exists():
                    held.write('\t'.join((group['key'], key, world['plan']['rank'][group['key']][index], str(picture.relative_to(out)))) + '\n')
    print('army-rear: %s' % (out / 'index.tsv'), flush=True)
    work = pal.folder() / 'scenes' / world['out']
    work.mkdir(parents=True, exist_ok=True)
    shutil.copy2(out / 'index.tsv', work / 'index.tsv')


def member(group_key, key):
    world = told()
    group = next(group for group in world['plan']['group'] if group['key'] == group_key)
    index = world['plan']['member'][group_key].index(key)
    if index == 0 and (pal.folder() / 'army' / ('%s.blend' % group_key)).exists():
        from_blend(key, group, index, world)
    else:
        hero(key, group, index, world)


def finish():
    world = told()
    groups = [group for group in world['plan']['group'] if group['key'] in world['horses']]
    sheet(world, groups)
    index(world)


def run(which, key=None):
    world = told()
    groups = [group for group in world['plan']['group'] if group['key'] in world['horses'] and (which != 'group' or group['key'] == key)]
    for group in groups:
        members = world['plan']['member'][group['key']][:1 if which == 'commanders' else 4]
        blend = pal.folder() / 'army' / ('%s.blend' % group['key'])
        for member_index, member in enumerate(members):
            if member_index == 0 and blend.exists():
                from_blend(member, group, member_index, world)
            else:
                hero(member, group, member_index, world)
    sheet(world, groups, which == 'commanders')
    index(world)


if __name__ == '__main__':
    args = sys.argv[1:]
    FORCE = '--force' in args
    args = [arg for arg in args if arg != '--force']
    match args:
        case ['commanders']:
            run('commanders')
        case ['all']:
            run('all')
        case ['group', key]:
            run('group', key)
        case ['member', group_key, key]:
            member(group_key, key)
        case ['sheet']:
            finish()
        case _:
            raise SystemExit(__doc__)