"""The horse trailer (data/character/pal.tsv's `trailer` rows): a phipal galloping by on
Casey's horse, the eye running beside them. The horse's file holds one standing pose, so its
gallop is driven here, leg by leg, from the table; the two go forward along the horse's way at a gallop's speed
over a ground with posts that pass, so the going reads; he is set in the saddle by measure
at every frame, as pal_ride.py sets him. First four moments of the stride as stills (the
ride's check), then the run: frames, an animated picture and, where the build can write one, a film.

    python -I pal_trailer.py <key>          pictures in the work folder's pal/trailer/<key>
    python -I pal_trailer.py <key> still    only the four stills of the stride

The designer's file is only read."""
import math
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pal
import pal_ride
import pal_show
import pal_wear
import phipal
import table


def told():
    rows = pal.rows()
    fps, seconds, stride, speed, wide, high = (float(cell) for cell in table.one(rows, 'trailer'))
    way = tuple(float(cell) for cell in table.one(rows, 'trailer-view'))
    ground, post, apart, thick, tall = table.one(rows, 'trailer-ground')
    return {'fps': int(fps), 'count': int(fps * seconds), 'stride': stride, 'speed': speed, 'size': (int(wide), int(high)), 'way': way,
            'ground': ground, 'post': post, 'apart': float(apart), 'thick': float(thick), 'tall': float(tall)}


def gaited():
    """The gallop as the table tells it: each leg (its FK switch bone) - its share of the
    stride after the first leg's strike, how much of the stride its hoof is down, how soon
    once lifted it comes forward (below 1 sooner); each bone -
    its leg, whether it swings or folds, how far (degrees, below 0 forward); the body's rock,
    the neck's nod (degrees) and the body's rise (metres)."""
    rows = pal.rows()
    legs = {switch: (float(after), float(down), float(early)) for switch, after, down, early in table.of(rows, 'gallop-leg')}
    bones = [(bone, switch, kind, float(far)) for bone, switch, kind, far in table.of(rows, 'gallop-bone')]
    rock, nod, rise = (float(cell) for cell in table.one(rows, 'gallop-body'))
    return legs, bones, (rock, nod, rise)


def galloped(rig, root, gait, share, gone):
    """The horse at a share of its stride (0 to 1, round), `gone` metres along its way. Its own
    file holds one standing pose (4 Dec: its four frames differ only in the head), so its legs
    are driven here, by FK: each sweeps back while its hoof is down and swings forward folded
    while it is lifted."""
    legs, bones, (rock, nod, rise) = gait
    for switch in legs:
        rig.pose.bones[switch]['IK_FK'] = 1.0
    for bone, switch, kind, far in bones:
        after, down, early = legs[switch]
        p = (share - after) % 1.0
        lifted = (p - down) / (1 - down)
        match kind:
            case 'swing':
                angle = -far * math.cos(math.pi * p / down) if p < down else far * math.cos(math.pi * lifted ** early)  # a lifted leg comes forward early, so it is tucked under, not stretched behind, as it folds
            case 'fold':
                angle = far * math.sin(math.pi * lifted) if p >= down else 0.0
            case _:
                raise SystemExit('pal_trailer: a gallop bone swings or folds, not %s' % kind)
        rig.pose.bones[bone].rotation_quaternion = Quaternion((1.0, 0.0, 0.0), math.radians(angle))
    turn = 2 * math.pi * share
    rig.pose.bones['torso'].rotation_quaternion = Quaternion((1.0, 0.0, 0.0), math.radians(rock * math.sin(turn)))
    rig.pose.bones['neck'].rotation_quaternion = Quaternion((1.0, 0.0, 0.0), math.radians(nod * math.sin(turn + math.pi / 2)))
    root.location = Vector((0.0, -gone, rise * (0.5 + 0.5 * math.sin(turn - math.pi / 2))))


def gallop(scene, rig, horse):
    """One thing the horse goes forward by: an empty its rig and loose meshes hang from."""
    root = bpy.data.objects.new('gallop', None)
    scene.collection.objects.link(root)
    for thing in [rig, *horse]:
        if thing.parent is None:
            was = thing.matrix_world.copy()
            thing.parent = root
            thing.matrix_world = was
    return root


def ground(scene, foot, length, plan):
    """The ground under the run and a row of posts beyond it, so the going reads."""
    held = bmesh.new()
    pal_wear.sheet(held, lambda u, v: Vector((-4.0 + 8.0 * u, 3.0 - (length + 6.0) * v, foot)), 2, 2)
    made = [pal_wear.placed(scene, 'trailer-ground', held, [pal_wear.toned('trailer-ground', plan['ground'], 0.9)])]
    posts = bmesh.new()
    half = plan['thick'] / 2
    for k in range(int((length + 6.0) / plan['apart']) + 1):
        y = 3.0 - k * plan['apart']
        lo, hi = Vector((-2.2 - half, y - half, foot)), Vector((-2.2 + half, y + half, foot + plan['tall']))
        corners = [posts.verts.new((x, yy, z)) for x in (lo.x, hi.x) for yy in (lo.y, hi.y) for z in (lo.z, hi.z)]
        for a, b, c, d in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
            posts.faces.new((corners[a], corners[b], corners[c], corners[d]))
    made.append(pal_wear.placed(scene, 'trailer-post', posts, [pal_wear.toned('trailer-post', plan['post'], 0.6)]))
    return made


def film(frames, out, fps, size):
    """The frames as a film, where this build of Blender can write one: its path, or nothing."""
    try:
        cut = bpy.data.scenes.new('trailer-cut')
        cut.sequence_editor_create()
        held = cut.sequence_editor.strips if hasattr(cut.sequence_editor, 'strips') else cut.sequence_editor.sequences  # an empty list of strips is still the list (4 Dec)
        strip = held.new_image(name='run', filepath=str(frames[0]), channel=1, frame_start=1)
        for one in frames[1:]:
            strip.elements.append(one.name)
        cut.frame_start, cut.frame_end = 1, len(frames)
        cut.render.fps = fps
        cut.render.resolution_x, cut.render.resolution_y, cut.render.resolution_percentage = size[0], size[1], 100
        cut.render.image_settings.file_format = 'FFMPEG'
        cut.render.ffmpeg.format, cut.render.ffmpeg.codec = 'MPEG4', 'H264'
        cut.render.filepath = str(out)
        bpy.ops.render.render(animation=True, scene=cut.name)
        return out
    except Exception as failed:  # a build without a film writer: the frames and the animated picture stand
        print('trailer: no film (%s)' % failed, flush=True)
        return None


def run(key, only_stills=False):
    from PIL import Image
    plan = told()
    man = phipal.man_of(key)
    his = phipal.dressed(man)
    his['rig'].animation_data.action = None  # posed here by measure, not by a kept stance
    scene = his['scene']
    mine = list(scene.objects)
    horse_rig, horse = pal_ride.brought(scene)
    rider = pal_ride.rooted(scene, mine)
    coat = next((cells[2] for cells in pal_wear.of('piece', man['look']) if cells[0] in ('coat', 'jacket')), '#7a1420')
    out = pal.folder() / 'trailer' / key
    out.mkdir(parents=True, exist_ok=True)
    pal_show.seen(scene)
    eye = pal.eyed(scene)

    def seat_him():
        point, tree = pal_ride.surface(horse)
        seat, wide = pal_ride.back(point, tree)
        pal_ride.seated(his, rider, seat, wide)
        return pal_ride.cloth(scene, tree, seat, coat), seat

    root = gallop(scene, horse_rig, horse)
    horse_rig.animation_data.action = None  # its own frames are one standing pose: the gallop is driven here
    gait = gaited()
    galloped(horse_rig, root, gait, 0.0, 0.0)
    bpy.context.view_layer.update()
    low, high = pal.box(horse)
    run_length = plan['speed'] * plan['count'] / plan['fps']
    ground(scene, low.z, run_length, plan)
    middle = (low + high) / 2
    across = (high.y - low.y) * 1.45
    stills = []  # four moments of the stride, him on it: the ride's check
    for quarter in range(4):
        galloped(horse_rig, root, gait, quarter / 4, 0.0)
        bpy.context.view_layer.update()
        saddle, seat = seat_him()
        bpy.context.view_layer.update()
        stills.append(pal_show.shot(scene, eye, middle, plan['way'], across, plan['size'], out / ('stride-%d.png' % quarter)))
        print('trailer: stride %d of 4 - seat at (%.3f %.3f %.3f)' % (quarter + 1, seat.x, seat.y, seat.z), flush=True)
        bpy.data.objects.remove(saddle)
    if only_stills:
        return
    shots = []
    for index in range(plan['count']):
        gone = plan['speed'] * index / plan['fps']
        galloped(horse_rig, root, gait, (index / plan['stride']) % 1.0, gone)
        bpy.context.view_layer.update()
        saddle, seat = seat_him()
        shots.append(pal_show.shot(scene, eye, middle - Vector((0.0, gone, 0.0)), plan['way'], across, plan['size'], out / ('run-%03d.png' % index)))
        bpy.data.objects.remove(saddle)
        if index % 12 == 0:
            print('trailer: frame %d of %d, %.1f m gone' % (index + 1, plan['count'], gone), flush=True)
    pictures = [Image.open(one).convert('RGB') for one in shots]
    moving = out / ('%s-trailer.webp' % key)
    pictures[0].save(moving, save_all=True, append_images=pictures[1:], duration=int(1000 / plan['fps']), loop=0, quality=85)
    poses_strip = Image.new('RGB', (sum(Image.open(one).width for one in stills) // 2, Image.open(stills[0]).height // 2))
    x = 0
    for one in stills:
        tile = Image.open(one)
        tile = tile.resize((tile.width // 2, tile.height // 2))
        poses_strip.paste(tile, (x, 0))
        x += tile.width
    poses_strip.save(pal.folder() / 'sheet' / ('%s-ride.png' % key))
    print('trailer: poses %s' % (pal.folder() / 'sheet' / ('%s-ride.png' % key)), flush=True)
    print('trailer: run %s' % moving, flush=True)
    made_film = film(shots, out / ('%s-trailer.mp4' % key), plan['fps'], plan['size'])
    if made_film:
        print('trailer: film %s' % made_film, flush=True)


if __name__ == '__main__':
    match sys.argv[1:]:
        case [key]:
            run(key)
        case [key, 'still']:
            run(key, only_stills=True)
        case _:
            raise SystemExit(__doc__)
