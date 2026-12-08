"""Acro Lady, the spirit of love (data/character/lady.tsv): the lead of the ACRO LADY drama
and her sixteen looks, one a reference still of the work folder's acro-lady/reference. Her
face is the LS base's mesh reshaped through the rig (lady.tsv's rows, written as variant.tsv
writes a character) and baked into a set file of her own; her looks are tables written as
singer.tsv is (lady-<look>.tsv), worn through the vogue machinery (shells, wraps, frills,
props, safeguards); her signature heel (lady_heel.py) is on her feet in every look. Everything
of hers is filed under the work folder's acro-lady, a folder a kind (lady.tsv's place rows).

    py -3.13 -I script/character/lady.py face        bake her face: acro-lady/source/acro-lady-set.blend
    py -3.13 -I script/character/lady.py sheet       her face sheet to approve: acro-lady/sheet/face.png
    py -3.13 -I script/character/lady.py look NAME.. dress and picture looks (sailor, cowboy, ...)
    py -3.13 -I script/character/lady.py looks       every look of the table, in order
    py -3.13 -I script/character/lady.py heel        her signature heel as an item of its own:
                                                     its file and its colourways, turn about
    py -3.13 -I script/character/lady.py collection  the sixteen looks on one sheet
    py -3.13 -I script/character/lady.py colours [NAME ...]  each look in the house's eight
                                                     colours (lady_colour.py), a card a look
    py -3.13 -I script/character/lady.py check [NAME ...]  clipping caught by measure in every
                                                     move a look is worn in (lady_check.py):
                                                     fails if anything goes through anything
    py -3.13 -I script/character/lady.py pictures    every picture of hers looked through for a
                                                     thing drawn pink, its own picture not loaded
    py -3.13 -I script/character/lady.py episodes [s01e1 ...]  the series' episode pictures
                                                     (lady_episode.py), all 28 or the codes asked
    py -3.13 -I script/character/lady.py show        the 28 episodes on one sheet, a season a row
    py -3.13 -I script/character/lady.py guide       the series' guide page (lady_guide.py),
                                                     pure light in light mode, the dark kept
    py -3.13 -I script/character/lady.py city [NAME ...]  Acro City's things taken out piece by
                                                     piece into files of their own (lady_city.py)
    py -3.13 -I script/character/lady.py index       acro-lady/index.tsv rewritten

The shared files (character-set.blend, the other characters' tables) are only read."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import table

WHO = 'acro-lady'
SET = 'acro-lady-set.blend'
_rows = table.rows


def rows():
    return _rows('lady')


def ready():
    """Her rows told to the shared readers, her filing told to place.py - in this run only;
    no shared file changes. variant.tsv answers with her character rows among its own, so
    make.read knows her; place.of answers her own place rows (acro-lady/<kind>) first."""
    if table.rows is _rows:
        def with_hers(name):
            out = _rows(name)
            if name == 'variant':
                out = out + [row for row in _rows('lady') if row[0] in ('character', 'set', 'colour')]
            return out
        table.rows = with_hers
    import place
    if not getattr(place.of, 'lady', False):
        kept = place.of
        mine = {name: where for name, where, *_ in table.of(_rows('lady'), 'place')}

        def of(kind, *more):
            if kind not in mine:
                return kept(kind, *more)
            return table.source()['work'].joinpath(mine[kind], *more)
        of.lady = True
        place.of = of
    import act
    if not getattr(act.moves, 'lady', False):
        told = act.moves

        def moves(name='act'):
            # The posing system's poses are composed, not rows of their own: the
            # table's name answers with them, so a scene row strikes them like any.
            if name == 'lady-posing':
                import lady_posing
                return lady_posing.moves()
            return told(name)
        moves.lady = True
        act.moves = moves


def person():
    """Her, as make.read tells a character."""
    import make
    people, _, _, _ = make.read()
    return next(one for one in people if one['key'] == WHO)


def opened():
    """Her own set file opened fresh: the source and the rig."""
    import bpy
    import place
    source = table.source()
    bpy.ops.wm.open_mainfile(filepath=str(place.of('source', SET)), load_ui=False)
    return source, bpy.data.objects[source['rig']]


def parts_of(source):
    import bpy
    return {one['key']: bpy.data.objects[one['key']] for one in source['part']}


def worn_parts(source, thing):
    return {one['key']: thing[one['key']] for one in source['part'] if one['file'] == 'face' or one['folder'] == 'hair'}


def face_():
    """Her face baked: the shared character set opened (read only), her controls moved
    through the rig's bones, the result keyed as `acro-lady` on her face and hair, and the
    whole saved as her own set file."""
    ready()
    import bpy
    import face
    import morph
    import place
    source = table.source()
    bpy.ops.wm.open_mainfile(filepath=str(source['work'] / 'character-set.blend'), load_ui=False)
    rig = bpy.data.objects[source['rig']]
    rig.data.pose_position = 'REST'
    mine = person()
    thing = parts_of(source)
    for one in source['part']:
        thing[one['key']]['folder'] = one['folder']
    worn = [one for one in source['part'] if one['file'] == 'face' or one['folder'] == 'hair']
    for one in worn:
        keys = thing[one['key']].data.shape_keys
        found = keys.key_blocks.get(WHO) if keys else None
        if found:
            thing[one['key']].shape_key_remove(found)
    morph.lip_border(thing['skin'])
    morph.lash_frame(thing['lash'])
    base = face.landmark(rig, face.of_face(rig, source['face']))
    moved, _ = morph.shaped(base, mine['set'])
    far = max(morph.keyed(thing[one['key']], WHO, moved, mine['set']) for one in worn)
    cleared = morph.clear_of_eyes(thing['skin'], [thing['eye_l'], thing['eye_r']], WHO)
    out = place.of('source', SET)
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True, copy=True)
    print('lady: her face keyed on %d parts, the furthest point moved %.1f mm, %d lid points kept clear of her eyes; %s' % (len(worn), far * 1000, cleared, out))


def sheet():
    """Her face sheet to approve: her head whole, front and three quarters, named, on the
    series' pure light ground - acro-lady/sheet/face.png."""
    ready()
    import bpy
    import make
    import picture
    import place
    from mathutils import Vector
    from PIL import Image, ImageDraw, ImageFont
    source, _ = opened()
    scene = bpy.context.scene
    mine = person()
    thing = parts_of(source)
    make.worn(mine, worn_parts(source, thing))
    eye = picture.camera(scene)
    show = picture.shown(mine, source)
    for item in scene.objects:
        item.hide_render = item.type != 'MESH' or item.name not in show
    centre, eye.data.ortho_scale = picture.framed(show)
    picture.worn_colour(mine, source)
    picture.made_up(scene, mine, source, thing['skin'])
    folder = place.of('picture')
    folder.mkdir(parents=True, exist_ok=True)
    for name, way in picture.VIEW:
        eye.location = centre + Vector(way).normalized() * 10
        eye.rotation_euler = (centre - eye.location).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = str(folder / ('%s-%s.png' % (WHO, name)))
        bpy.ops.render.render(write_still=True)
    gap, foot, side = 16, 64, picture.SIDE
    ground = tuple(int(cell) for cell in table.one(rows(), 'ground'))
    page = Image.new('RGB', (2 * side + 3 * gap, side + foot + 2 * gap), ground)
    pen = ImageDraw.Draw(page)
    for column, (name, _) in enumerate(picture.VIEW):
        one = Image.open(folder / ('%s-%s.png' % (WHO, name))).convert('RGBA')
        page.paste(one, (gap + column * (side + gap), gap), one)
    try:
        fount = ImageFont.truetype('segoeui.ttf', 30)
    except OSError:
        fount = ImageFont.load_default()
    pen.text((gap + 8, side + gap + 14), '%s - %s' % (mine['name'], mine['after']), font=fount, fill=(29, 29, 27))
    out = place.of('sheet', 'face.png')
    out.parent.mkdir(parents=True, exist_ok=True)
    page.save(out)
    print('lady: %s' % out)


def combed(source, rig, mine):
    """Her hair worn whole in any move: the file's side hanks carry a MIRROR modifier after
    their ARMATURE, and the renderer then draws the mirrored half where the rig rests - a
    hank stood floating over her head in a seated move (perch). The mirror is moved first,
    so both halves bend with her head. How many pieces were set right."""
    import bpy
    out = 0
    for one in source['part']:
        if one['folder'] != 'hair' or one['file'] != mine['hair']:
            continue
        thing = bpy.data.objects[one['key']]
        mirror = next((m for m in thing.modifiers if m.type == 'MIRROR'), None)
        if mirror is None or thing.modifiers.find(mirror.name) == 0:
            continue
        bpy.context.view_layer.objects.active = thing
        while thing.modifiers.find(mirror.name) > 0:
            bpy.ops.object.modifier_move_up(modifier=mirror.name)
        out += 1
    return out


def readied():
    """singer.readied, hers: her own set file opened, her face and make-up worn, her look
    built on her, her signature heel on her feet, everything else left out of the picture."""
    import bpy
    import colourway
    import lady_heel
    import lady_sewn
    import make
    import package
    import picture
    import singer
    source, rig = opened()
    scene = bpy.context.scene
    people, _, _, _ = make.read()
    mine = next(one for one in people if one['key'] == table.one(singer.rows(), 'who')[0])
    thing = parts_of(source)
    print('lady: %d hair pieces mirrored before they bend, so both halves ride her head' % combed(source, rig, mine), flush=True)
    colourway.symmetrized(thing['body'])
    colourway.clearanced(thing['body'])
    eye = package.full_camera(scene)
    scene.camera = eye
    make.worn(mine, worn_parts(source, thing))
    picture.worn_colour(mine, source)
    picture.made_up(scene, mine, source, thing['skin'])
    lady_sewn.worn()
    parts, _ = singer.dressed(scene, rig, thing)
    parts += lady_heel.build(scene, rig, thing['body'])
    show = picture.shown(mine, source) - set(table.one(singer.rows(), 'instead'))
    hers = {made.name for made, _, _ in parts}
    for obj in scene.objects:
        obj.hide_render = obj.type != 'MESH' or obj.name not in show | hers
    return {'scene': scene, 'rig': rig, 'thing': thing, 'people': people, 'person': mine, 'source': source, 'eye': eye, 'parts': parts, 'shoe': lady_heel.NAME}


def look(names):
    """Looks dressed and pictured through the vogue machinery (safeguards, shells cut to
    shape, arms cleared, seats), in her own colourways, filed under acro-lady/look."""
    ready()
    import singer
    import vogue
    vogue.TABLE = 'lady'
    singer.readied = readied
    for name in names:
        vogue.run(name if name.startswith('lady-') else 'lady-%s' % name)


def wardrobe():
    """Her looks, a row each: a look's first `worn` row - its table, its colourway, the
    table its moves are in, the moves - the one it is pictured by on the sheets (a look may
    have a second row: a measured move of her own beside its standing picture)."""
    first = {}
    for name, way, where, *moves in table.of(rows(), 'worn'):
        first.setdefault(name, (name, way, where, moves))
    return list(first.values())


def looks():
    look([name for name, *_ in wardrobe()])


def heel_():
    """Her signature heel as an item of its own: built on her, kept as
    acro-lady/item/lady-heel/lady-heel.blend (the pair alone), and pictured in its sixteen
    colourways, turn about through the looks' own heel colours."""
    ready()
    import bpy
    import heel
    import lady_heel
    import make
    import picture
    import place
    from mathutils import Vector
    source, rig = opened()
    scene = bpy.context.scene
    mine = person()
    thing = parts_of(source)
    make.worn(mine, worn_parts(source, thing))
    parts = lady_heel.build(scene, rig, thing['body'])
    shoes = [made for made, _, _ in parts]
    out = place.of('item', 'lady-heel')
    out.mkdir(parents=True, exist_ok=True)
    loose = []
    for obj in shoes:
        twin = obj.copy()
        twin.data = obj.data.copy()
        twin.parent = None
        twin.matrix_world = obj.matrix_world.copy()
        loose.append(twin)
    kept = out / 'lady-heel.blend'
    bpy.data.libraries.write(str(kept), set(loose), fake_user=True)
    print('lady: %s' % kept)
    eye = picture.camera(scene)
    scene.display.shading.color_type = 'TEXTURE'
    for obj in scene.objects:
        obj.hide_render = obj.type != 'MESH' or obj not in shoes
    found = [p for obj in shoes for p in heel.points(obj)]
    low = Vector((min(p.x for p in found), min(p.y for p in found), min(p.z for p in found)))
    high = Vector((max(p.x for p in found), max(p.y for p in found), max(p.z for p in found)))
    centre = (low + high) / 2
    eye.data.ortho_scale = max(high - low) * 1.3
    eye.location = centre + Vector((0.72, -0.62, 0.30)).normalized() * 10
    eye.rotation_euler = (centre - eye.location).to_track_quat('-Z', 'Y').to_euler()
    for name, way, *_ in wardrobe():
        colour = next(cells[2] for cells in table.of(_rows(name), 'colour') if cells[0] == way and cells[1] == 'heel')
        fresh = [heel.coloured(obj, colour) for obj in shoes]
        scene.render.filepath = str(out / ('%s.png' % way))
        bpy.ops.render.render(write_still=True)
        for obj, material in zip(shoes, fresh):
            heel.plain(obj, material)
        print('lady: lady-heel in %s' % way, flush=True)


def collection():
    """The sixteen looks on one sheet for approval, four by four, named, on the series' pure
    light ground: acro-lady/sheet/collection.png."""
    ready()
    import place
    from PIL import Image, ImageDraw, ImageFont
    work = place.of('look')
    high = int(table.one(rows(), 'sheet')[0])
    ground = tuple(int(cell) for cell in table.one(rows(), 'ground'))
    told = []
    for name, way, _, moves in wardrobe():
        found = sorted((work / way).glob('%s-*.png' % moves[0]))
        told.append((way, Image.open(found[0]).convert('RGBA') if found else None))
    across, gap, foot = 4, 14, 46
    down = -(-len(told) // across)
    wide = max((one.width * high // one.height for _, one in told if one), default=high)
    page = Image.new('RGB', (across * (wide + gap) + gap, down * (high + foot + gap) + gap), ground)
    pen = ImageDraw.Draw(page)
    try:
        fount = ImageFont.truetype('segoeui.ttf', 28)
    except OSError:
        fount = ImageFont.load_default()
    for index, (way, one) in enumerate(told):
        left, top = gap + (index % across) * (wide + gap), gap + (index // across) * (high + foot + gap)
        if one:
            scaled = one.resize((one.width * high // one.height, high), Image.LANCZOS)
            page.paste(scaled.convert('RGB'), (left + (wide - scaled.width) // 2, top), scaled)
        pen.text((left + 6, top + high + 8), way, font=fount, fill=(29, 29, 27))
    out = place.of('sheet', 'collection.png')
    out.parent.mkdir(parents=True, exist_ok=True)
    page.save(out)
    print('lady: %d looks on %s' % (sum(1 for _, one in told if one), out))


def index():
    """acro-lady/index.tsv rewritten: a row a folder, its kind, how many files, how large,
    the newest, and what is kept there - as singer/index.tsv keeps the singer's."""
    ready()
    import datetime
    root = table.source()['work'] / WHO
    kind = {where.split('/', 1)[1]: (name, ' '.join(what)) for name, where, *what in table.of(rows(), 'place')}
    lines = ['# Where the Acro Lady work is kept: one root, %s, a folder a kind, then by id.' % root.as_posix(),
             '# The kinds and their folders are named in lady.tsv (script/character/lady.py).',
             'folder\tkind\tfiles\tMB\tnewest\twhat']
    for folder in sorted(one for one in root.rglob('*') if one.is_dir()):
        files = [one for one in folder.rglob('*') if one.is_file()]
        told = folder.relative_to(root).as_posix()
        name, what = kind.get(told.split('/', 1)[0], ('-', '-'))
        newest = max((one.stat().st_mtime for one in files), default=None)
        when = datetime.datetime.fromtimestamp(newest).strftime('%Y-%m-%d %H:%M') if newest else '-'
        lines.append('%s\t%s\t%d\t%.0f\t%s\t%s' % (told, name, len(files), sum(one.stat().st_size for one in files) / 1e6, when, what if '/' not in told else ''))
    out = root / 'index.tsv'
    out.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('lady: %s' % out)


if __name__ == '__main__':
    words = sys.argv[1:]
    step = words[0] if words else ''
    match step:
        case 'face':
            face_()
        case 'sheet':
            sheet()
        case 'look':
            look(words[1:])
        case 'looks':
            looks()
        case 'heel':
            heel_()
        case 'collection':
            collection()
        case 'episodes':
            import lady_episode
            lady_episode.run(words[1:])
        case 'show':
            import lady_episode
            lady_episode.sheet()
        case 'guide':
            import lady_guide
            lady_guide.run()
        case 'city':
            import lady_city
            lady_city.run(words[1:])
        case 'runway':
            import lady_episode
            lady_episode.runway()
        case 'atlas':
            import lady_city
            lady_city.document()
        case 'display':
            import lady_display
            lady_display.display()
        case 'statue':
            import lady_display
            lady_display.statue()
        case 'first':
            import lady_display
            lady_display.first()
        case 'posing':
            import lady_posing
            lady_posing.run(words[1:])
        case 'colours':
            import lady_colour
            lady_colour.run(words[1:])
        case 'check':
            import lady_check
            sys.exit(1 if lady_check.run(words[1:]) else 0)
        case 'pictures':
            import lady_check
            sys.exit(1 if lady_check.pictures() else 0)
        case 'index':
            index()
        case _:
            print(__doc__)
            sys.exit(2)
