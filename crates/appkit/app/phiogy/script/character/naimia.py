"""The Princess of Naimia, whole (data/character/naimia.tsv): her face is princess.tsv's rows
and her file princess.py's (the work folder's princess/princess-of-naimia.blend) - both only
read. This dresses her whole figure in looks written as singer.tsv is (naimia-<look>.tsv)
through the vogue machinery, as Acro Lady is dressed (lady.py: shells, wraps, waists sewn and
tiers hung by lady_sewn.py, safeguards), and files her pictures under the work folder's
princess, a folder a kind (naimia.tsv's place rows).

    py -3.13 -I script/character/naimia.py look NAME ...   dress and picture looks (gown, ...)
    py -3.13 -I script/character/naimia.py sheet           her looks' first pictures on one sheet

The shared files (character-set.blend, her own file, the other characters' tables) are only read."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import table

KEY = 'princess-of-naimia'
TABLE = 'naimia'
FACE = 'princess'   # the table her face's rows are in
_rows = table.rows


def rows():
    return _rows(TABLE)


def ready():
    """Her rows told to the shared readers, her filing told to place.py - in this run only;
    no shared file changes. phigal.tsv answers with her face rows among its own (as
    princess.py tells them), so make.read knows her; place.of answers her own place rows."""
    import lady
    lady.ready()  # the composed poses (lady-posing) answer by name; her own places come first, below
    if not getattr(table.rows, 'naimia', False):
        kept_rows = table.rows

        def with_hers(name):
            return kept_rows(name) + (_rows(FACE) if name == 'phigal' else [])
        with_hers.naimia = True
        table.rows = with_hers
    import place
    if not getattr(place.of, 'naimia', False):
        kept = place.of
        mine = {name: where for name, where, *_ in table.of(rows(), 'place')}

        def of(kind, *more):
            if kind not in mine:
                return kept(kind, *more)
            return table.source()['work'].joinpath(mine[kind], *more)
        of.naimia = True
        place.of = of


def readied():
    """singer.readied, hers: her own file opened, her face and make-up worn, her look built
    on her (its waists sewn: lady_sewn), her look's shoe on her feet (or the house's pump), everything else left out
    of the picture."""
    import bpy
    import colourway
    import lady
    import lady_sewn
    import make
    import package
    import picture
    import singer
    source = table.source()
    bpy.ops.wm.open_mainfile(filepath=str(source['work'] / 'princess' / ('%s.blend' % KEY)), load_ui=False)
    scene, rig = bpy.context.scene, bpy.data.objects[source['rig']]
    rig.data.pose_position = 'POSE'
    people, _, _, _ = make.read()
    mine = next(one for one in people if one['key'] == table.one(singer.rows(), 'who')[0])
    thing = lady.parts_of(source)
    print('naimia: %d hair pieces mirrored before they bend, so both halves ride her head' % lady.combed(source, rig, mine), flush=True)
    colourway.symmetrized(thing['body'])
    colourway.clearanced(thing['body'])
    eye = package.full_camera(scene)
    scene.camera = eye
    make.worn(mine, lady.worn_parts(source, thing))
    picture.worn_colour(mine, source)
    picture.made_up(scene, mine, source, thing['skin'])
    lady_sewn.worn()
    parts, shoe = singer.dressed(scene, rig, thing)
    if shoe is None:  # a look without a shoe of its own: the house's pump (lady_heel.py), in the look's heel colour
        import lady_heel
        parts += lady_heel.build(scene, rig, thing['body'])
        shoe = lady_heel.NAME
    show = picture.shown(mine, source) - set(table.one(singer.rows(), 'instead'))
    hers = {made.name for made, _, _ in parts}
    for obj in scene.objects:
        obj.hide_render = obj.type != 'MESH' or obj.name not in show | hers
    return {'scene': scene, 'rig': rig, 'thing': thing, 'people': people, 'person': mine, 'source': source, 'eye': eye, 'parts': parts, 'shoe': shoe}


def look(names):
    """Looks dressed and pictured through the vogue machinery, filed under princess/look."""
    ready()
    import singer
    import vogue
    vogue.TABLE = TABLE
    singer.readied = readied
    for name in names:
        vogue.run(name if name.startswith('naimia-') else 'naimia-%s' % name)


def sheet():
    """Her looks' first pictures (front, side, three quarters) on one sheet: princess/sheet/look.png."""
    ready()
    import place
    from PIL import Image
    high = int(table.one(rows(), 'sheet')[0])
    ground = tuple(int(cell) for cell in table.one(rows(), 'ground'))
    found = [Image.open(path).convert('RGBA') for _, way, _, move, *_ in table.of(rows(), 'worn') for path in sorted((place.of('look') / way).glob('%s-*.png' % move))]
    if not found:
        sys.exit('naimia: no look is pictured yet')
    cut = [one.crop((one.getbbox()[0], 0, one.getbbox()[2], one.height)) for one in found]
    cut = [one.resize((one.width * high // one.height, high), Image.LANCZOS) for one in cut]
    gap = 30
    page = Image.new('RGB', (sum(one.width for one in cut) + gap * (len(cut) + 1), high + 2 * gap), ground)
    left = gap
    for one in cut:
        page.paste(one.convert('RGB'), (left, gap), one)
        left += one.width + gap
    out = place.of('sheet', 'look.png')
    out.parent.mkdir(parents=True, exist_ok=True)
    page.save(out)
    print('naimia: %d pictures on %s' % (len(cut), out))


if __name__ == '__main__':
    words = sys.argv[1:]
    match words[0] if words else '':
        case 'look':
            look(words[1:])
        case 'sheet':
            sheet()
        case _:
            sys.exit(__doc__)
