"""The phipals (data/character/phipal.tsv): the cast of 32 men, each one of the designer's
bodies and heads in a skin, a beard, a look and a stance of pal.tsv's, chosen by his row.

    python -I phipal.py cast [key ...]   each phipal (or the ones named) made, kept and
                                         pictured; then the sheet of all that are pictured
    python -I phipal.py told             the cast printed

One man is made at a time, in a scene of his own; a man who cannot be made is said so and
the rest go on."""
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import table

WORD = ('key', 'name', 'company', 'body', 'head', 'skin', 'beard', 'glasses', 'look', 'stance', 'hair', 'said')


def rows():
    return table.rows('phipal')


def cast():
    """The army: as many as the phigals."""
    return [dict(zip(WORD, cells)) for cells in table.of(rows(), 'phipal')]


def everyone():
    """The army and the men who are not of it (`guest` rows): every phipal that can be made."""
    return cast() + [dict(zip(WORD, cells)) for cells in table.of(rows(), 'guest')]


def folder():
    return table.source()['work'] / table.one(table.rows('pal'), 'out')[0] / 'cast'


def stances(rig, own, key):
    """Every stance of the table kept in his file as an action of his rig, named by the
    man and the stance (`<key>-<stance>`: one key a bone, at frame 1, kept though nothing uses
    it; his key in the name, so several men brought into one scene keep theirs), so a scene can set him
    in any of them by choosing the action; and his own stance struck and chosen."""
    import bpy
    import pal
    import pal_rig
    rig.animation_data_create()
    for name, _ in table.of(pal.rows(), 'pose'):
        rig.animation_data.action = None
        pal_rig.struck(rig, name)
        for bone in rig.pose.bones:
            bone.keyframe_insert('rotation_quaternion', frame=1)
            bone.keyframe_insert('location', frame=1)
        action = rig.animation_data.action
        action.name, action.use_fake_user = '%s-%s' % (key, name), True
    rig.animation_data.action = bpy.data.actions['%s-%s' % (key, own)]
    pal_rig.struck(rig, own)


def man_of(key):
    """A phipal's row by his key."""
    return next(man for man in everyone() if man['key'] == key)


def dressed(man):
    """A phipal made in a scene of his own, in his skin, beard, hair, look and stance (every
    stance kept as an action): everything of him."""
    import pal_show
    import pal_skin
    import pal_wear
    tone = pal_skin.tones()[int(man['skin']) - 1]
    pal_skin.HALVED = int(table.one(rows(), 'halved')[0])
    his = pal_show.assembled(man['head'], man['beard'], tone, man['body'], man['hair'])
    his['scene'].name = man['key']
    if his.get('glasses') is not None and man['glasses'] != 'yes':
        his['glasses'].hide_render = True
    pal_wear.dressed(his, man['look'])
    pal_wear.shown(his, man['look'])
    stances(his['rig'], man['stance'], man['key'])
    surfaced()
    return his


def surfaced():
    """Every look of the scene's surface made to agree with its plain-view colour (its
    principled surface's colour, roughness and metal set from its viewport ones), so he shows
    in his colours whatever pictures him - the plain view, a render, another scene's."""
    import bpy
    for look in bpy.data.materials:
        if look.node_tree is None:
            look.use_nodes = True  # a look made for the plain view alone gets a surface of its own
        tree = look.node_tree
        shader = next((node for node in tree.nodes if node.type == 'BSDF_PRINCIPLED'), None) if tree else None
        if shader is None or shader.inputs['Base Color'].is_linked:
            continue
        shader.inputs['Base Color'].default_value = tuple(look.diffuse_color)
        shader.inputs['Roughness'].default_value = look.roughness
        shader.inputs['Metallic'].default_value = look.metallic
        if look.diffuse_color[3] < 1.0:
            shader.inputs['Alpha'].default_value = look.diffuse_color[3]


def made(man, out):
    """One phipal made and pictured: his picture."""
    import bpy
    import pal
    import pal_show
    import pal_wear
    his = dressed(man)
    scene = his['scene']
    held = bpy.data.collections.new(man['key'])  # all of him in one collection by his key, so another file can bring him in by name
    scene.collection.children.link(held)
    for thing in list(scene.collection.objects):
        held.objects.link(thing)
        scene.collection.objects.unlink(thing)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(out / ('%s.blend' % man['key'])), compress=True)
    pal_show.seen(scene)
    for thing in [one for one in scene.objects if one.type == 'MESH']:  # as he stands for the picture: a piece's thickness can throw a point out in his pose only
        pal_wear.held_in(thing)
    eye = scene.camera or pal.eyed(scene)
    low, high = pal.box([thing for thing in scene.objects if thing.type == 'MESH' and not thing.hide_render])  # by what has a body: a line's own box can be a guess
    ways = {view: (float(x), float(y), float(z)) for view, x, y, z in table.of(pal.rows(), 'view')}
    size = tuple(int(cell) for cell in table.one(rows(), 'size'))
    tall = max(high.z - low.z, (high.x - low.x) * size[1] / size[0]) * float(table.one(pal.rows(), 'whole')[0])  # a picture's own measure is its longer side
    return pal_show.shot(scene, eye, (low + high) / 2, ways[table.one(rows(), 'view')[0]], tall, size, out / ('%s.png' % man['key']))


def sheet(out):
    """Every pictured phipal on one sheet, in the cast's order, his name and look under him."""
    from PIL import Image, ImageDraw
    import pal_show
    ground, ink = (pal_show.tinted(table.one(table.rows('pal'), word)[0]) for word in ('ground', 'ink'))
    size = tuple(int(cell) for cell in table.one(rows(), 'size'))
    across = int(table.one(rows(), 'across')[0])
    shown = [man for man in cast() if (out / ('%s.png' % man['key'])).exists()]
    if not shown:
        return
    foot = 44
    page = Image.new('RGB', (across * size[0], ((len(shown) + across - 1) // across) * (size[1] + foot)), ground)
    pen = ImageDraw.Draw(page)
    for index, man in enumerate(shown):
        left, top = (index % across) * size[0], (index // across) * (size[1] + foot)
        page.paste(Image.open(out / ('%s.png' % man['key'])), (left, top))
        pen.text((left + 8, top + size[1] + 4), man['name'], fill=ink)
        pen.text((left + 8, top + size[1] + 22), '%s - %s hair, %s, %s' % (man['company'], man['hair'], man['beard'], man['stance']), fill=ink)
    where = out.parent / 'sheet' / 'phipal-cast.png'
    page.save(where)
    print('phipal: %d of %d on %s' % (len(shown), len(cast()), where), flush=True)


def run(*only):
    out = folder()
    out.mkdir(parents=True, exist_ok=True)
    for man in everyone():
        if only and man['key'] not in only:
            continue
        try:
            made(man, out)
            print('phipal: %-14s %s - %s on %s, skin %s, %s beard, %s, %s' % (man['key'], man['name'], man['head'], man['body'], man['skin'], man['beard'], man['look'], man['stance']), flush=True)
        except Exception:
            print('phipal: %s could not be made:\n%s' % (man['key'], traceback.format_exc()[-900:]), flush=True)
    sheet(out)


if __name__ == '__main__':
    match sys.argv[1:2]:
        case ['cast']:
            run(*sys.argv[2:])
        case ['told']:
            for man in cast():
                print('%-9s %-14s %-20s %s' % (man['company'], man['key'], man['name'], man['said']))
        case _:
            raise SystemExit(__doc__)
