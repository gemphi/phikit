"""The main Acro Wars trailer's hero shot (data/character/pal.tsv's `rear` rows): a phipal on
the rearing horse on a mountain slope, his cloak in the wind, an arm raised onward - the look of
the client's reference painting (its pose, light and composition only). The horse's file has no
rearing pose, so it is driven here: its legs by their FK bones (`rear-bone`), its body pitched
up about its hind hooves, which stay planted on the slope; the rider sits as pal_ride seats him,
rises with the horse, and leans into the rise with his arm raised (`rear-aim`). A grey-white
horse (`rear-tone`) on the ground of a storm-swept mountain pass (`rear-world`, a world of
pal_world.py's; with none, a rocky slope under a plain sky). What he wears that falls inside the horse lies on it instead (his
coat's skirts over its flanks). The rise in frames, its last frame the hero picture, and an
animated picture of it.

    python -I pal_rear.py <key>          the shot, in the work folder's pal/rear/<key>
    python -I pal_rear.py <key> hero     its hero picture alone (the full rear), to judge it quickly
    python -I pal_rear.py horse [hero]   the horse alone, rising: a dry run of the pose

The designer's files are only read."""
import math
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pal
import pal_ride
import pal_rig
import pal_show
import pal_trailer
import pal_wear
import table


STANDING = {}  # a horse's rig name to its leg, neck and tail bones as it first stood, before any rear


def told():
    rows = pal.rows()
    pitch, rise, hold = (float(cell) for cell in table.one(rows, 'rear'))
    view = table.one(rows, 'rear-view')
    size = table.one(rows, 'rear-size')
    ground = table.one(rows, 'rear-ground')
    sky = table.one(rows, 'rear-sky')
    return {'pitch': pitch, 'rise': int(rise), 'hold': int(hold),
            'ways': [(bone, float(degrees)) for bone, degrees in table.of(rows, 'rear-way')],
            'aims': [(bone, Vector((float(x), float(y), float(z))).normalized()) for bone, x, y, z in table.of(rows, 'rear-aim')],
            'coat': table.one(rows, 'rear-coat')[0], 'tack': table.one(rows, 'rear-tack'),
            'lay': table.one(rows, 'rear-lay'), 'rein': (float(table.one(rows, 'rear-rein')[0]), int(table.one(rows, 'rear-rein')[1])), 'head': table.one(rows, 'rear-head'), 'upright': float(table.one(rows, 'rear-upright')[0]),
            'way': Vector(tuple(float(cell) for cell in view[:3])), 'lens': float(view[3]), 'room': float(view[4]),
            'size': (int(size[0]), int(size[1])), 'fps': int(size[2]),
            'ground': ground[0], 'slope': float(ground[1]), 'sky': (sky[0], sky[1]),
            'world': next((cells[0] for cells in table.of(rows, 'rear-world')), None),
            'follow': [(prefix, float(share)) for prefix, share in table.of(rows, 'rear-follow')],
            'saddle': float(table.one(rows, 'rear-saddle')[0]), 'stirrup': (table.one(rows, 'rear-stirrup')[0], float(table.one(rows, 'rear-stirrup')[1]))}


def tacked(scene, horse, rig, root, rider_rig, plan):
    """The horse's tack (pal_tack.py, the other session's: saddle, cloth, bridle, reins) on it as
    it stands, the reins in his left hand, what the shot leaves off (`rear-tack`) taken away."""
    import pal_tack
    colour, *off = plan['tack']
    hand = rider_rig.matrix_world @ rider_rig.pose.bones['DEF-hand.L'].head
    made = pal_tack.built(scene, horse, rig, root, cloth_colour=colour, hands={'L': hand, 'R': hand + Vector((-0.03, 0.0, 0.0))})
    for thing in made['all']:
        if any(part in thing.name for part in off if part != '-'):
            bpy.data.objects.remove(thing)
    bone, *parts = plan['head']
    for thing in [one for one in scene.objects if one.name.startswith(tuple(parts))]:  # the bridle rides the head
        was = thing.matrix_world.copy()
        thing.parent, thing.parent_type, thing.parent_bone = rig, 'BONE', bone
        bpy.context.view_layer.update()
        thing.matrix_world = was
    off, *lying = plan['lay']
    body = max(horse, key=lambda thing: len(thing.data.vertices))
    for thing in [one for one in scene.objects if one.type == 'MESH' and any(part in one.name for part in lying)]:
        lay = thing.modifiers.new('rear-lay', 'SHRINKWRAP')  # laid on the horse's skin as it moves under them
        lay.target, lay.wrap_method, lay.wrap_mode, lay.offset = body, 'NEAREST_SURFACEPOINT', 'ABOVE_SURFACE', float(off)
        thing.modifiers.move(len(thing.modifiers) - 1, 0)
    return made


def hooves(horse):
    """Where the horse's hind hooves stand: the lowest points of its hooves (its `HOOVES` look)
    in its hind half, their middle. (Its lowest points of all were its tail's tip once it rose:
    the hooves stood off the ground, 5 Dec.)"""
    graph = bpy.context.evaluated_depsgraph_get()
    hoof = []
    for thing in horse:
        slots = [slot.material.name.split('.')[0] if slot.material else '' for slot in thing.material_slots]
        whole = thing.evaluated_get(graph).to_mesh()
        for face in whole.polygons:
            if face.material_index < len(slots) and slots[face.material_index] == 'HOOVES':
                hoof += [thing.matrix_world @ whole.vertices[i].co for i in face.vertices]
        thing.to_mesh_clear()
    middle = sum(p.y for p in hoof) / len(hoof)
    hind = [p for p in hoof if p.y > middle] or hoof
    low = min(p.z for p in hind)
    feet = [p for p in hind if p.z < low + 0.03]
    return Vector((0.0, sum(p.y for p in feet) / len(feet), low))


def reared(rig, root, horse, plan, amount, planted):
    """The horse risen by a share (0 standing, 1 full rear): its body pitched up, then each leg
    bone, nearest the body first, turned from the way it points standing toward the way the
    painting has it (`rear-way`) by that share; then moved so its hind hooves stand where they
    stood."""
    for switch, *_ in table.of(pal.rows(), 'gallop-leg'):
        rig.pose.bones[switch]['IK_FK'] = 1.0
    standing = STANDING.setdefault(rig.name, {bone: rig.pose.bones[bone].matrix_basis.copy() for bone, _ in plan['ways']})
    for bone, _ in plan['ways']:  # back to the horse as it stands (its file's own pose: the bare rest held its tail out straight)
        rig.pose.bones[bone].matrix_basis = standing[bone]
    root.rotation_euler = (-math.radians(plan['pitch'] * amount), 0.0, 0.0)  # nose up: the horse faces -y
    bpy.context.view_layer.update()
    into = rig.matrix_world.to_3x3().inverted()
    for bone, degrees in sorted(plan['ways'], key=lambda row: len(rig.pose.bones[row[0]].parent_recursive)):
        held = rig.pose.bones[bone]
        now = (rig.matrix_world.to_3x3() @ held.matrix.to_3x3().col[1]).normalized()
        turn = math.radians(degrees)
        way = Vector((now.x, -math.sin(turn), -math.cos(turn))).normalized()  # in the picture: its own lean out kept
        reach = next((min(1.0, amount / share) for prefix, share in plan['follow'] if bone.startswith(prefix)), amount)
        pal_rig.aimed(rig, {bone: into @ now.lerp(way, reach)})
    root.location += planted - hooves(horse)
    bpy.context.view_layer.update()


def leaned(rig, plan, amount):
    """The rider's body and raised arm turned toward their ways in the rise (world ways), by
    the share risen - so he leans into it and points onward however the horse is pitched."""
    import pal_rig
    into = rig.matrix_world.to_3x3().inverted()
    aims = {}
    for bone, way in plan['aims']:
        now = (rig.matrix_world.to_3x3() @ (rig.pose.bones[bone].tail - rig.pose.bones[bone].head)).normalized()
        aims[bone] = into @ now.lerp(way, amount).normalized()
    pal_rig.aimed(rig, aims)


def slope(scene, planted, plan):
    """The rocky slope: a broad plane through the hind hooves, rising behind him and falling
    away before him, as the pass in the reference falls away under the horse's raised forelegs
    (rising before him, it stood between the low eye and the horse)."""
    rise = math.tan(math.radians(plan['slope']))
    held = bmesh.new()
    pal_wear.sheet(held, lambda u, v: Vector((-6.0 + 12.0 * u, planted.y - 6.0 + 12.0 * v, planted.z + rise * (12.0 * v - 6.0))), 2, 2)
    return pal_wear.placed(scene, 'rear-slope', held, [pal_wear.toned('rear-slope', plan['ground'], 0.95)])


def pictured(scene, eye, centre, wide, plan, out, plate=None):
    """A frame over its world (the plate, drawn once from the same eye) or, with none, over a
    gradient between the sky's two colours, top to foot."""
    import venue
    from PIL import Image
    venue.aimed(eye, plan['way'], centre, wide, plan['lens'])
    scene.render.resolution_x, scene.render.resolution_y = plan['size']
    scene.render.film_transparent = True
    scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    if plate is None:
        return skied(out, plan['sky'])
    picture = Image.open(plate).convert('RGBA')
    picture.alpha_composite(Image.open(out).convert('RGBA'))
    picture.convert('RGB').save(out)
    return out


def draped(pieces, horse):
    """What he wears lies on the horse where it would fall inside it (his coat's skirts over its
    flanks): each piece, as the bones carry it, has what lies inside the horse's body brought out
    onto its skin, a hair off it; what lies outside stays as it is."""
    body = max(horse, key=lambda thing: len(thing.data.vertices))
    off = pal.number('rear-drape')
    for thing in pieces:
        lay = thing.modifiers.new('rear-drape', 'SHRINKWRAP')
        lay.target, lay.wrap_method, lay.wrap_mode, lay.offset = body, 'NEAREST_SURFACEPOINT', 'OUTSIDE', off
        rig_at = next((k for k, one in enumerate(thing.modifiers) if one.type == 'ARMATURE'), -1)
        thing.modifiers.move(len(thing.modifiers) - 1, rig_at + 1)


def skied(out, colours):
    """A picture rendered clear behind, laid on a sky between two colours, top to foot."""
    from PIL import Image, ImageColor
    top, foot = (ImageColor.getrgb(colour) for colour in colours)  # as written: the picture's own colours (made linear for lighting, the sky came out dark, 4 Dec)
    shot = Image.open(out).convert('RGBA')
    w, h = shot.size
    sky = Image.new('RGBA', (w, h))
    for row in range(h):
        share = row / max(h - 1, 1)
        colour = tuple(int(a + (b - a) * share) for a, b in zip(top, foot))
        sky.paste((*colour, 255), (0, row, w, row + 1))
    sky.alpha_composite(shot)
    sky.convert('RGB').save(out)
    return out


def acro_lady(look):
    """The Acro Lady (the other session's lady.py and wear.py, called): dressed in a look of hers
    (`lady-cowboy`, ...), her signature heel on, struck in the riding move of pal-show-move.tsv
    with her feet turned for that heel (else her ankles break on the flat)."""
    import act
    import heel
    import lady
    import singer
    import wear
    lady.ready()
    singer.readied = lady.readied
    wear.dressed(look)
    ready = singer.readied()
    act.struck(ready['rig'], act.moves('pal-show-move')['ride'], heel.TURN.get(ready.get('shoe'), 0.0))
    return ready


def staged(key, plan):
    """The rider (a phipal's key, an Acro Lady look `lady-...`, or `horse`: none) on the horse in
    its coat and tack, in a scene of their own, standing: everything a picture of them needs,
    made once."""
    scene = bpy.context.scene
    his, man, ready, rig = None, None, None, None
    if key.startswith('lady-'):
        ready = acro_lady(key)
        scene, rig = ready['scene'], ready['rig']
    elif key != 'horse':
        import phipal
        man = phipal.man_of(key)
        his = phipal.dressed(man)
        his['rig'].animation_data.action = None
        scene, rig = his['scene'], his['rig']
    mine = list(scene.objects)
    if rig is None:
        for thing in mine:
            bpy.data.objects.remove(thing)
        mine = []
    horse_rig, horse = pal_ride.brought(scene)
    horse_rig.animation_data.action = None
    import pal_horse
    pal_horse.coated(horse, plan['coat'])
    root = pal_trailer.gallop(scene, horse_rig, horse)
    bpy.context.view_layer.update()
    planted = hooves(horse)
    if rig is not None:
        rider = pal_ride.rooted(scene, mine)
        point, tree = pal_ride.surface(horse)
        seat, wide = pal_ride.back(point, tree)
        if his is not None:
            pal_ride.seated(his, rider, seat, wide)
            his['ride-pose'] = {bone: rig.pose.bones[bone].matrix_basis.copy() for bone, _ in plan['aims']}
            worn = [thing for thing in mine if thing.type == 'MESH' and thing.name.startswith((man['look'] + '-', 'cloak'))]
        else:  # her fork on the saddle, as the show's ride sets her (pal_show_ride.py)
            bpy.context.view_layer.update()
            fork = sum((rig.matrix_world @ rig.pose.bones['DEF-thigh.%s' % side].head for side in 'LR'), Vector()) / 2
            rider.location += seat + Vector((0.0, 0.0, pal.number('show-seat'))) - fork
            worn = [made for made, _, _ in ready['parts'] if made.type == 'MESH']
            bpy.context.view_layer.update()  # (her place taken before this update set her back where she stood, 6 Dec)
        tacked(scene, horse, horse_rig, root, rig, plan)
        pivot = None
        if his is None:  # in the saddle, and turned about it against the rise, so she sits up as it rears
            deep = saddled(scene)
            fork = sum((rig.matrix_world @ rig.pose.bones['DEF-thigh.%s' % side].head for side in 'LR'), Vector()) / 2
            rider.location += deep + Vector((0.0, 0.0, plan['saddle'])) - fork  # (set on the back before the saddle was made, her fork sat 17 cm before its seat, on the withers, 7 Dec)
            bpy.context.view_layer.update()
            pivot = bpy.data.objects.new('rear-pivot', None)
            scene.collection.objects.link(pivot)
            pivot.location = deep
            pivot.parent = root
            pivot.matrix_parent_inverse = root.matrix_world.inverted()
        was = rider.matrix_world.copy()
        rider.parent = pivot or root
        bpy.context.view_layer.update()
        rider.matrix_world = was
        bpy.context.view_layer.update()
        stirrup = hung(scene, root)
        draped(worn, horse)
    if not plan['world']:
        slope(scene, planted, plan)
    pal_show.seen(scene)
    return {'scene': scene, 'his': his, 'rig': horse_rig, 'horse': horse, 'root': root, 'planted': planted, 'eye': pal.eyed(scene),
            'pivot': bpy.data.objects.get('rear-pivot') if rig is not None and his is None else None, 'rider': rig,
            'stirrup': stirrup if rig is not None else None}


def saddled(scene):
    """The saddle's seat at its deepest (the tack's `tack-seat`, as made): along its middle, the
    top of its surface where that top is lowest."""
    graph = bpy.context.evaluated_depsgraph_get()
    seat = bpy.data.objects['tack-seat']
    seen = seat.evaluated_get(graph)
    mesh = seen.to_mesh()
    middle = [seen.matrix_world @ v.co for v in mesh.vertices]
    seen.to_mesh_clear()
    middle = [p for p in middle if abs(p.x) < 0.02] or middle
    top = {}
    for p in middle:  # the top of the surface along its length (the solid seat has a top and a foot)
        key = round(p.y, 2)
        if key not in top or p.z > top[key].z:
            top[key] = p
    return min(top.values(), key=lambda p: p.z)


def hung(scene, root):
    """The stirrups as the tack made them, taken off to hang again in each pose: where each
    leather hangs from on the saddle (held in the horse's frame, so it goes with it), and their
    looks. (Made on the horse's frame, on a rear they stood out in the air beside her feet, 7 Dec.)"""
    graph = bpy.context.evaluated_depsgraph_get()
    into = root.matrix_world.inverted()
    hangs = {}
    for side in 'LR':
        leather = bpy.data.objects.get('tack-stirrup-leather-%s' % side)
        iron = bpy.data.objects.get('tack-stirrup-%s' % side)
        if leather is None or iron is None:
            continue
        seen = leather.evaluated_get(graph)
        mesh = seen.to_mesh()
        top = max((seen.matrix_world @ v.co for v in mesh.vertices), key=lambda p: p.z)
        seen.to_mesh_clear()
        hangs[side] = {'from': into @ top, 'leather': leather.active_material, 'brass': iron.active_material}
        for thing in (leather, iron):
            bpy.data.objects.remove(thing)
    return hangs


def stirruped(stage, plan):
    """Each stirrup as it hangs now: its leather from the saddle to an iron under the ball of
    the rider's foot on that side - made again for each pose."""
    import pal_tack
    scene, rider, root = stage['scene'], stage['rider'], stage['root']
    for thing in [one for one in scene.objects if one.name.startswith('rear-stirrup')]:
        bpy.data.objects.remove(thing)
    _, _, _, width, iron_w, iron_h, bar = (float(cell) for cell in pal_tack.told('stirrup'))
    bone, below = plan['stirrup']
    feet = [rider.matrix_world @ rider.pose.bones['%s.%s' % (bone, side)].head for side in 'LR']
    for side, hang in stage['stirrup'].items():
        top = root.matrix_world @ hang['from']
        ball = min(feet, key=lambda p: (p.x - top.x) ** 2)  # the foot on its side
        tread = ball - Vector((0.0, 0.0, below))
        crown = tread + Vector((0.0, 0.0, iron_h))
        held = bmesh.new()
        pal_tack.ribbon(held, [top, top.lerp(crown, 0.5), crown], width, 0.005)
        pal_tack.placed(scene, 'rear-stirrup-leather-%s' % side, held, [hang['leather']])
        down = (tread - top).normalized()
        along = Vector((0.0, 1.0, 0.0))
        along = (along - down * along.dot(down)).normalized()
        loop = [crown + along * (iron_w / 2) * a + down * iron_h * b for a, b in ((-1, 0), (-1, 1), (1, 1), (1, 0), (-1, 0))]
        held = bmesh.new()
        pal_tack.tube(held, loop, bar, 0, 8)
        pal_tack.placed(scene, 'rear-stirrup-%s' % side, held, [hang['brass']])


def posed(stage, plan, share):
    """The horse risen by a share (0 standing, 1 its full rear), the rider leaning into it."""
    reared(stage['rig'], stage['root'], stage['horse'], plan, share, stage['planted'])
    if stage['pivot'] is not None:
        stage['pivot'].rotation_euler = (math.radians(plan['pitch'] * share * plan['upright']), 0.0, 0.0)
    if stage['his'] is not None:
        rested(stage['his'], plan)
        leaned(stage['his']['rig'], plan, share)
    bpy.context.view_layer.update()
    if stage['rider'] is not None:
        reined(stage, plan)
        if stage['stirrup']:
            stirruped(stage, plan)


def reined(stage, plan):
    """The reins as they hang now: from each bit ring (the tack's, pal_tack.py) to the rider's
    left hand, sagging between - made again for each pose, so they keep to the hand."""
    import pal_tack
    scene, rider = stage['scene'], stage['rider']
    for thing in [one for one in scene.objects if one.name.startswith('rear-rein')]:
        bpy.data.objects.remove(thing)
    sag, many = plan['rein']
    _, _, _, _, _, wide, thick = (float(cell) for cell in pal_tack.told('bridle'))
    hand = rider.matrix_world @ rider.pose.bones['DEF-hand.L'].head
    leather = next((look for look in bpy.data.materials if look.name.split('.')[0] == 'leather'), None)
    graph = bpy.context.evaluated_depsgraph_get()
    for side, sign in (('L', 1.0), ('R', -1.0)):
        ring = bpy.data.objects.get('tack-bit-ring-%s' % side)
        if ring is None:
            continue
        seen = ring.evaluated_get(graph)
        mesh = seen.to_mesh()
        start = sum((seen.matrix_world @ v.co for v in mesh.vertices), Vector()) / len(mesh.vertices)
        seen.to_mesh_clear()
        end = hand + Vector((sign * 0.015, 0.0, 0.0))
        apart = (end - start).length
        path = [start.lerp(end, k / (many - 1)) - Vector((0.0, 0.0, sag * apart * 4 * (k / (many - 1)) * (1 - k / (many - 1)))) for k in range(many)]
        held = bmesh.new()
        pal_tack.ribbon(held, path, wide, thick)
        pal_tack.placed(scene, 'rear-rein-%s' % side, held, [leather] if leather else [])


def framed(stage, plan):
    """The picture's middle and how wide it is: round them as they stand now."""
    shown = [thing for thing in stage['scene'].objects if thing.type == 'MESH' and not thing.hide_render and not thing.name.startswith('rear-slope')]
    low, high = pal.box(shown)
    return (low + high) / 2, max(high.z - low.z, high.y - low.y) * plan['room']


def backed(stage, plan, world, centre, wide, out):
    """The world behind them, drawn from the eye (aimed at them as `plan` has it), with their
    shadow round the hooves: the plate a picture is laid on."""
    import pal_throne
    import venue
    scene, eye = stage['scene'], stage['eye']
    venue.aimed(eye, plan['way'], centre, wide, plan['lens'])
    scene.render.resolution_x, scene.render.resolution_y = plan['size']
    plate = pal_throne.plated(scene, eye, world, stage['planted'], out)
    side, ahead, behind = (float(cell) for cell in table.one(pal.rows(), 'rear-shadow'))
    pal_throne.shadowed(scene, eye, plate, stage['planted'] - Vector((side, ahead, 0.0)), stage['planted'] + Vector((side, behind, 0.0)))  # round his hooves: his whole box's footprint lay far before them
    return plate


def run(key, hero_only=False):
    from PIL import Image
    plan = told()
    stage = staged(key, plan)
    out = pal.folder() / 'rear' / key
    out.mkdir(parents=True, exist_ok=True)
    posed(stage, plan, 1.0)
    centre, wide = framed(stage, plan)
    plate = backed(stage, plan, plan['world'], centre, wide, out / 'plate.png') if plan['world'] else None  # drawn once: the eye stands still through the rise
    frames = []
    count = plan['rise'] + plan['hold']
    for index in (range(count - 1, count) if hero_only else range(count)):
        share = min(index / max(plan['rise'] - 1, 1), 1.0)
        posed(stage, plan, share * share * (3 - 2 * share))
        frames.append(pictured(stage['scene'], stage['eye'], centre, wide, plan, out / ('rise-%03d.png' % index), plate))
        if index % 12 == 0:
            print('rear: frame %d of %d' % (index + 1, count), flush=True)
    hero = out / 'hero.png'
    Image.open(frames[-1]).save(hero)
    print('rear: hero %s' % hero, flush=True)
    if hero_only:
        return
    pictures = [Image.open(one).convert('RGB') for one in frames]
    moving = out / ('%s-rear.webp' % key)
    pictures[0].save(moving, save_all=True, append_images=pictures[1:], duration=int(1000 / plan['fps']), loop=0, quality=85)
    print('rear: rise %s' % moving, flush=True)


def rested(his, plan):
    """His body back to the ride's own pose before the lean is laid on for the next frame, so
    each frame leans from the same start."""
    for bone, _ in plan['aims']:
        held = his['rig'].pose.bones[bone]
        held.matrix_basis = his['ride-pose'][bone]
    bpy.context.view_layer.update()


if __name__ == '__main__':
    match sys.argv[1:]:
        case [key]:
            run(key)
        case [key, 'hero']:
            run(key, True)
        case _:
            raise SystemExit(__doc__)
