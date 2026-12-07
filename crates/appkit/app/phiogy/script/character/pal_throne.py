"""The lady on the throne (data/character/pal.tsv's `throne-` rows; the client's reference of 4
Dec, the Thorne attire sheet - the look only): a phigal seated, her right leg crossed over her
left and her forearms along its arms (pal-show-move.tsv's `throne`), on a carved throne built to
her own measure as she sits - its seat under her, its back behind her, its arms at her sides.

Her wardrobe in sixteen turns: sixteen of the look roles (role.tsv's `look-` rows), each dressed
as its own pictures are - its outfit, the heel fitted to her, its earrings, necklace, cuff and
crown (colourway.py dresses them; runway.py's step binds what is loose to her and strikes the
pose; here the pose is the throne's and the throne is set under her before each picture). One
picture each, into the work folder's pal/throne, and a sheet of the sixteen.

    python -I pal_throne.py test [world ...]   her (partner.py's phigal) on the throne, in worlds
    python -I pal_throne.py [look ...]  the wardrobe, the first sixteen look roles or those named

The designer's and the other sessions' files are only read."""
import math
import os
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pal
import pal_shoe
import pal_tuck
import pal_wear
import table

Z = Vector((0.0, 0.0, 1.0))
HELD = {}  # the figure colourway hands over, and the throne made for it


def told():
    rows = pal.rows()
    wood, cushion, gold = table.one(rows, 'throne-look')
    seat = [float(cell) for cell in table.one(rows, 'throne-seat')]
    back = [float(cell) for cell in table.one(rows, 'throne-back')]
    arm = [float(cell) for cell in table.one(rows, 'throne-arm')]
    view = [float(cell) for cell in table.one(rows, 'throne-view')]
    return {'wood': wood, 'cushion': cushion, 'gold': gold, 'seat': seat, 'back': back, 'arm': arm,
            'room': float(table.one(rows, 'throne-room')[0]), 'count': int(table.one(rows, 'throne-count')[0]),
            'way': Vector(view[:3]).normalized(), 'lens': view[3], 'size': (int(view[4]), int(view[5])), 'around': view[6],
            'world': {look: world for look, world in table.of(rows, 'throne-world')}, 'near': tuple(table.one(rows, 'throne-near'))}


def shadowed(scene, eye, plate, low, high):
    """A soft shadow on the plate's ground under her and the throne: their footprint seen by the
    eye, darkened and blurred, so they stand on the world and not over it."""
    from bpy_extras.object_utils import world_to_camera_view
    from PIL import Image, ImageChops, ImageDraw, ImageFilter
    picture = Image.open(plate).convert('RGB')
    w, h = picture.size
    corners = [world_to_camera_view(scene, eye, Vector((x, y, low.z))) for x in (low.x, high.x) for y in (low.y, high.y)]
    xs, ys = [c.x * w for c in corners], [(1 - c.y) * h for c in corners]
    shade = Image.new('L', (w, h), 255)
    ImageDraw.Draw(shade).ellipse((min(xs), min(ys), max(xs), max(ys)), fill=120)
    shade = shade.filter(ImageFilter.GaussianBlur(w / 40))
    ImageChops.multiply(picture, Image.merge('RGB', (shade, shade, shade))).save(plate)


def pictured(scene, world, plan, out, render):
    """Her and the throne in a world (pal_world.py): the world drawn first as the plate behind,
    from an eye before her as the drawing has it (`throne-view`), then she and the throne drawn
    by `render` (into scene.render.filepath, clear behind) and laid over it."""
    from PIL import Image
    shown = [thing for thing in scene.objects if thing.type == 'MESH' and not thing.hide_render]
    low, high = pal.box(shown)
    centre = (low + high) / 2
    eye = bpy.data.objects.get('throne-eye') or bpy.data.objects.new('throne-eye', bpy.data.cameras.new('throne-eye'))
    if eye.name not in scene.collection.objects:
        scene.collection.objects.link(eye)
    eye.data.type, eye.data.lens, eye.data.clip_end = 'PERSP', plan['lens'], 10000.0
    eye.data.sensor_fit, eye.data.sensor_height = 'VERTICAL', 24.0
    far = (high.z - low.z) * plan['around'] / 2 / math.tan(math.atan(12.0 / plan['lens']))
    eye.location = centre + plan['way'] * far
    eye.rotation_euler = (centre - eye.location).to_track_quat('-Z', 'Y').to_euler()
    kept = {'camera': scene.camera, 'size': (scene.render.resolution_x, scene.render.resolution_y), 'film': scene.render.film_transparent,
            'path': scene.render.filepath}
    scene.camera = eye
    scene.render.resolution_x, scene.render.resolution_y = plan['size']
    scene.render.film_transparent = True
    plate = plated(scene, eye, world, Vector((centre.x, centre.y, low.z)), out.with_name(out.stem + '-plate.png'))
    shadowed(scene, eye, plate, low, high)
    scene.render.filepath = str(out)
    render()
    picture = Image.open(plate).convert('RGBA')
    picture.alpha_composite(Image.open(out).convert('RGBA'))
    picture.convert('RGB').save(out)
    plate.unlink()
    scene.camera = kept['camera']
    scene.render.resolution_x, scene.render.resolution_y = kept['size']
    scene.render.film_transparent, scene.render.filepath = kept['film'], kept['path']
    return out


def plated(scene, eye, world, stage, plate):
    """A world (pal_world.py) drawn alone from the scene's eye, its stage at `stage`, onto its
    sky: the plate a picture is laid over. The scene is left as it was."""
    import pal_rear
    import pal_world
    kept = {'engine': scene.render.engine, 'view': scene.view_settings.view_transform, 'light': scene.display.shading.light,
            'colour': scene.display.shading.color_type, 'path': scene.render.filepath, 'film': scene.render.film_transparent}
    worlds = pal_world.told()
    sunk = pal_world.stage_of(worlds['world'][world])
    made = pal_world.ground(scene, world, worlds, eye.location - stage + Vector((0.0, 0.0, sunk)))
    for thing in made:
        thing.location = stage - Vector((0.0, 0.0, sunk))
    hidden = {thing: thing.hide_render for thing in scene.objects}
    for thing in scene.objects:
        thing.hide_render = thing not in made
    pal_world.lit(scene)
    scene.render.film_transparent = True
    scene.render.filepath = str(plate)
    bpy.ops.render.render(write_still=True)
    pal_rear.skied(plate, worlds['world'][world]['sky'])
    for thing, was in hidden.items():
        thing.hide_render = was
    for thing in made:
        bpy.data.objects.remove(thing)
    scene.render.engine, scene.view_settings.view_transform = kept['engine'], kept['view']
    scene.display.shading.light, scene.display.shading.color_type = kept['light'], kept['colour']
    scene.render.filepath, scene.render.film_transparent = kept['path'], kept['film']
    return plate


def box(held, frame, centre, half, index):
    """A block in the throne's own frame (x across, y behind her, z up)."""
    corners = [held.verts.new(frame @ Vector((centre[0] + sx * half[0], centre[1] + sy * half[1], centre[2] + sz * half[2])))
               for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    for a, b, c, d in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        held.faces.new((corners[a], corners[b], corners[c], corners[d])).material_index = index


def measured(rig, body):
    """Where her throne goes, as she now sits: a frame at the floor under her hips (x across her,
    y behind her, z up), the seat's height, how far behind her hips her back is, how wide her
    hips are, and the floor."""
    graph = bpy.context.evaluated_depsgraph_get()
    mesh = body.evaluated_get(graph).to_mesh()
    point = [body.matrix_world @ v.co for v in mesh.vertices]
    body.to_mesh_clear()
    hips = rig.matrix_world @ rig.pose.bones['DEF-spine'].head
    turn = rig.matrix_world.to_3x3().normalized()
    across, behind = (turn @ Vector((1.0, 0.0, 0.0))).normalized(), (turn @ Vector((0.0, 1.0, 0.0))).normalized()
    behind.z = across.z = 0.0
    behind.normalize()
    across.normalize()
    local = [((p - hips).dot(across), (p - hips).dot(behind), p.z) for p in point]
    under = [z for x, y, z in local if abs(x) < 0.14 and abs(y) < 0.12 and z < hips.z]
    floor = min(z for _, _, z in local)
    seat = min(under) if under else hips.z - 0.12
    back = max((y for x, y, z in local if abs(x) < 0.15 and hips.z < z < hips.z + 0.45), default=0.12)
    wide = max((abs(x) for x, y, z in local if abs(z - hips.z) < 0.12 and abs(y) < 0.2), default=0.18)
    frame = Matrix((across.to_4d(), behind.to_4d(), Z.to_4d(), (0, 0, 0, 1))).transposed()
    frame.translation = Vector((hips.x, hips.y, floor))
    # Where her forearms lie, in the throne's frame: each arm of it is made under its forearm.
    inside = frame.inverted()
    arms = {}
    for side in ('L', 'R'):
        elbow, wrist = (inside @ (rig.matrix_world @ rig.pose.bones[bone % side].head) for bone in ('DEF-forearm.%s', 'DEF-hand.%s'))
        arms[side] = (elbow, wrist)
    return frame, seat - floor, back, wide, arms


def throne(scene, rig, body, plan):
    """The carved throne made under her: a cushioned seat, four legs, a tall back crowned with
    finials, two arms with round heads before them - all in her own measure."""
    frame, high, back, wide, arms = measured(rig, body)
    deep, thick, front = plan['seat']
    tall, crest, finial = plan['back']
    arm_high, arm_wide, post = plan['arm']
    half = wide + arm_wide * 1.5
    held = bmesh.new()
    rear = back + thick
    centre_y = (rear - front) / 2
    box(held, frame, (0.0, centre_y, high - thick / 2), (half, (rear + front) / 2, thick / 2), 1)
    box(held, frame, (0.0, centre_y, high - thick * 1.5), (half + 0.02, (rear + front) / 2 + 0.02, thick / 2), 0)
    for sx in (-1, 1):
        for y in (-front + post, rear - post):
            box(held, frame, (sx * (half - post), y, (high - thick * 2) / 2), (post, post, (high - thick * 2) / 2), 0)
        # Its arm under her forearm on this side (her left is +x): its top a forearm's half
        # thickness under the lower of her elbow and wrist, its front under her hand.
        elbow, wrist = arms['L' if sx > 0 else 'R']
        out = max((abs(elbow.x) + abs(wrist.x)) / 2, wide + arm_wide / 2)  # under her forearm, clear of her hips
        top = min(elbow.z, wrist.z) - arm_high
        reach = min(wrist.y, -front) - 0.04
        box(held, frame, (sx * out, (rear + reach) / 2, top - 0.025), (arm_wide / 2 + 0.01, (rear - reach) / 2, 0.025), 0)
        box(held, frame, (sx * out, reach + post, (top - 0.05 + high - thick) / 2), (post * 0.8, post * 0.8, (top - 0.05 - high + thick) / 2), 0)
        pal_wear.ball(held, frame @ Vector((sx * out, reach - 0.02, top + 0.02)), (0.05, 0.05, 0.055), 2)
        pal_wear.ball(held, frame @ Vector((sx * (half - finial), rear + thick / 2, high + tall + finial * 1.2)), (finial, finial, finial * 1.4), 2)  # on the back's top corners (they floated above them, 4 Dec)
    box(held, frame, (0.0, rear + thick / 2, high + tall / 2), (half, thick / 2, tall / 2), 0)
    box(held, frame, (0.0, rear + thick / 2 - 0.01, high + tall * 0.45), (half * 0.78, 0.012, tall * 0.4), 1)
    box(held, frame, (0.0, rear + thick / 2, high + tall + crest / 2), (half * 0.7, thick / 2 + 0.01, crest / 2), 0)
    pal_wear.ball(held, frame @ Vector((0.0, rear + thick / 2, high + tall + crest + finial * 1.3)), (finial * 1.4, finial, finial * 1.6), 2)  # sitting on the crest
    looks = [pal_wear.toned('throne-wood', plan['wood'], 0.55), pal_wear.toned('throne-cushion', plan['cushion'], 0.8), pal_wear.toned('throne-gold', plan['gold'], 0.3)]
    return pal_wear.placed(scene, 'throne', held, looks)


def seat(figure, world, plan):
    """What she sits on: her look's chair (pal_chair.py's options, 5 Dec) in its world's colours,
    else the carved throne."""
    import pal_chair
    chairs = pal_chair.told()
    if world and figure['who'] in chairs['option']:
        return pal_chair.chair(figure['scene'], figure['who'], world, measured(figure['rig'], figure['body']), chairs)
    return throne(figure['scene'], figure['rig'], figure['body'], plan)


def framed(scene, eye, plan):
    """The picture taken round her and the throne together, from the way the eye already looks."""
    shown = [thing for thing in scene.objects if thing.type == 'MESH' and not thing.hide_render]
    low, high = pal.box(shown)
    centre = (low + high) / 2
    way = (eye.matrix_world.to_3x3() @ Vector((0.0, 0.0, 1.0))).normalized()
    eye.location = centre + way * 10
    across = scene.render.resolution_x / scene.render.resolution_y
    eye.data.ortho_scale = max(high.z - low.z, (high - low).length * 0.7) * plan['room'] * max(1.0, across)


def shod(figure):
    """Her shoes as she now sits (runway's step has put pieces riding her foot bones in their
    place): what she wears on her legs ended inside them (pal_tuck), and what the client's shoe
    has that the designer's lacks made on them (pal_strap). Returns what was made."""
    import pal_strap
    scene = figure['scene']
    names = tuple(one.name for one in figure['shoe'])
    shoe = [thing for thing in scene.objects if thing.type == 'MESH' and not thing.hide_render and thing.name.startswith(names)]
    worn = [thing for thing in scene.objects if thing.type == 'MESH' and not thing.hide_render and thing not in shoe and thing != figure['body']]
    tuck = {name: many for name, many in pal_tuck.tucked(figure['rig'], shoe, worn).items() if many}
    kind = pal_shoe.worn().get(figure['who'])
    made, said = pal_strap.worn(scene, figure['rig'], figure['body'], shoe, kind) if kind else ([], [])
    print('throne: %s in %s - %d shoe pieces; tucked %s; %s' % (figure['who'], kind, len(shoe), tuck, ', '.join(said) or 'nothing to add'), flush=True)
    return made, shoe


def closer(scene, shoes, plan, out, render):
    """Her shoes near: the eye from the picture's own way, close enough that they fill it."""
    import pal_rear
    low, high = pal.box(shoes)
    centre = (low + high) / 2
    eye = bpy.data.objects['throne-eye'] if 'throne-eye' in bpy.data.objects else None
    if eye is None:
        return
    kept = (scene.camera, scene.render.resolution_x, scene.render.resolution_y, scene.render.film_transparent, scene.render.filepath, eye.location.copy(), eye.rotation_euler.copy())
    size = max(high.z - low.z, (high - low).length * 0.8) * 1.3
    eye.location = centre + plan['way'] * size / 2 / math.tan(math.atan(12.0 / plan['lens']))
    eye.rotation_euler = (centre - eye.location).to_track_quat('-Z', 'Y').to_euler()
    scene.camera = eye
    scene.render.resolution_x = scene.render.resolution_y = plan['size'][0]
    scene.render.film_transparent = True
    scene.render.filepath = str(out)
    render()
    pal_rear.skied(out, plan['near'])
    scene.camera, scene.render.resolution_x, scene.render.resolution_y, scene.render.film_transparent, scene.render.filepath, eye.location, eye.rotation_euler = kept


def run(*looks):
    """The wardrobe: colourway dresses each look; runway's step strikes the throne's pose; the
    throne is made under her and the picture is taken into pal/throne."""
    import act
    import colourway
    import role
    import runway
    plan = told()
    out = pal.folder() / 'throne'
    out.mkdir(parents=True, exist_ok=True)
    if not looks:
        looks = [cells[0] for cells in table.of(table.rows('role'), 'role') if cells[0].startswith('look-')][:plan['count']]
    runway.poses = lambda: {'throne': act.moves('pal-show-move')['throne']}
    import strand
    if not hasattr(strand, 'meshed'):  # strand.py was rewritten on 4 Dec as another module: the necklaces, cuffs, crowns and brooches that lay their beads with it cannot be made until it is mended
        import crown
        import cuff
        import pin
        import rope
        for kind in (rope, cuff, crown, pin):
            kind.worn = lambda: {}
        print('throne: strand.py has no bead-laying (meshed, surfaces): necklaces, cuffs, crowns and brooches left off this run', flush=True)
    shown = colourway.rendered

    def rendered():
        figure = HELD['figure']
        if 'throne' in HELD:
            bpy.data.objects.remove(HELD.pop('throne'))
        world = plan['world'].get(figure['who'])
        HELD['throne'] = seat(figure, world, plan)
        made, shoe = shod(figure)
        if world:  # in its own world, as the client asked (5 Dec: sixteen different pictures)
            pictured(figure['scene'], world, plan, out / ('%s.png' % figure['who']), shown)
        else:
            framed(figure['scene'], figure['eye'], plan)
            figure['scene'].render.filepath = str(out / ('%s.png' % figure['who']))
            shown()
        if shoe:  # her shoes near, to judge them by
            closer(figure['scene'], shoe + made, plan, out / ('%s-shoe.png' % figure['who']), shown)
        for thing in made:
            bpy.data.objects.remove(thing)
        print('throne: %s in %s' % (figure['who'], world), flush=True)
    colourway.rendered = rendered
    struck = runway.taken

    def taken(figure):
        HELD['figure'] = figure
        struck(figure)
        if 'throne' in HELD:
            bpy.data.objects.remove(HELD.pop('throne'))
    os.environ.setdefault('COLOURWAY_LIMIT', '1')
    colourway.COLOURWAY[:] = colourway.COLOURWAY[:1]
    pal_shoe.put_on()  # each look in the client's shoe pal-shoe.tsv gives it
    colourway.run(*looks, taken=taken)
    sheet(out, looks)


def sheet(out, looks):
    """The wardrobe on one sheet, four across."""
    from PIL import Image, ImageDraw
    wear = pal_shoe.worn()
    tiles = [('%s - %s' % (name, wear[name]) if name in wear else name, Image.open(out / ('%s.png' % name)).convert('RGB')) for name in looks if (out / ('%s.png' % name)).exists()]
    if not tiles:
        return
    w, h = tiles[0][1].size
    w, h = w // 2, h // 2
    page = Image.new('RGB', (w * 4, (h + 36) * ((len(tiles) + 3) // 4)), (236, 232, 226))
    pen = ImageDraw.Draw(page)
    for k, (name, tile) in enumerate(tiles):
        x, y = (k % 4) * w, (k // 4) * (h + 36)
        page.paste(tile.resize((w, h)), (x, y))
        pen.text((x + 10, y + h + 10), name, fill=(60, 60, 66))
    page.save(out / 'wardrobe.jpg', quality=90)
    print('throne: sheet %s' % (out / 'wardrobe.jpg'), flush=True)


def test(*worlds):
    """Her (partner.py's phigal, as the singer session dresses her) seated on the throne: a
    picture in each world named (none: the first look's), to try the pose and the throne quickly."""
    import act
    import heel
    import partner
    plan = told()
    ready = partner.dressed()
    scene, rig = ready['scene'], ready['rig']
    act.struck(rig, act.moves('pal-show-move')['throne'], heel.TURN.get(ready.get('shoe'), 0.0))
    shoe = [bpy.data.objects[key] for key in heel.keys(ready['shoe']) if key in bpy.data.objects]
    worn = [thing for thing in scene.objects if thing.type == 'MESH' and not thing.hide_render and thing not in shoe and thing != ready['thing']['body']]
    print('throne: tucked %s' % {name: many for name, many in pal_tuck.tucked(rig, shoe, worn).items() if many}, flush=True)
    throne(scene, rig, ready['thing']['body'], plan)
    import pal_show
    pal_show.seen(scene)
    out = pal.folder() / 'throne'
    out.mkdir(parents=True, exist_ok=True)
    for world in worlds or [next(iter(plan['world'].values()))]:
        pictured(scene, world, plan, out / ('test-%s.png' % world), lambda: bpy.ops.render.render(write_still=True))
        print('throne: test %s' % (out / ('test-%s.png' % world)), flush=True)


if __name__ == '__main__':
    match sys.argv[1:]:
        case ['test', *worlds]:
            test(*worlds)
        case looks:
            run(*looks)
