"""The ACRO LADY series' episode pictures (lady.tsv: dress, scene, at, face, tone, city,
stage): every episode an actual scene on the singer's own stage (venue.py: the round floor,
the glowing rings, the couches, the lion), lit and finished as the Acro Show's episodes are
(episode.py: the floor toned from the season's city, the city afloat in its night laid
behind) - Acro Lady at the middle in the episode's look, the scene's friends beside her,
each a second of her (player.py) wearing her own phigal face and her own two tones of the
same look, everyone shod in the signature heel. A scene of `all` stands the sixteen friends
in a bow behind her. Pictures go to acro-lady/show/episode/<code>.jpg (s01e1 ...), as taken
to show/episode/raw; `sheet` lays all 28 on acro-lady/show/sheet.jpg, a season a row."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lady
import table

PALE = ('stud', 'bead', 'tuft', 'dot', 'pom', 'spark', 'blossom')  # the looks that stay pale on anyone
PALE_TONE = '#f2ece0'


def code(season, episode):
    return 's%02de%d' % (season, episode)


def told():
    """The series as the pictures need it: every episode's look, cast, places, faces, tones,
    its season's city and the stage."""
    rows = lady.rows()
    out = {'dress': {(int(s), int(e)): look for s, e, look in table.of(rows, 'dress')},
           'scene': {(int(s), int(e)): [n for n in names if n != '-'] for s, e, *names in table.of(rows, 'scene')},
           'face': dict(table.of(rows, 'face')),
           'tone': {name: (main, deep) for name, main, deep in table.of(rows, 'tone')},
           'at': {slot: (float(x), float(y), float(turn), move) for slot, x, y, turn, move in table.of(rows, 'at')},
           'bow': table.one(rows, 'bow'),
           'friend': [key for key, _, kind, *_ in table.of(rows, 'player') if kind == 'friend'],
           'city': {int(s): where for s, where in table.of(rows, 'city')},
           'episode': {(int(s), int(e)): title for s, e, title, _ in table.of(rows, 'episode')}}
    stage = {cells[0]: cells[1:] for cells in table.of(rows, 'stage')}
    out['size'] = tuple(int(c) for c in stage['size'])
    out['ground'] = stage['ground'][0]
    out['shot'] = stage.get('shot', ['wide'])
    return out


def players(names, friend):
    """An episode's cast names, `all` opened into the sixteen friends."""
    out = []
    for name in names:
        out += friend if name == 'all' else [name]
    return list(dict.fromkeys(out))


def bowed(count):
    """The places of a bow of friends behind her, clear of the couches: (x, y, turn) each."""
    out = []
    for k in range(count):
        a = -1.35 + 2.7 * (k / max(count - 1, 1))
        out.append((2.8 * math.sin(a), 0.45 + 0.9 * math.cos(a), -math.degrees(a) * 0.5))
    return out


def held(look):
    """The moves an episode's cast holds, by number: the moves the episode's look is worn in
    (lady.tsv's `worn` row - each measured clean on that look by lady.py check), the first,
    the second, and round again. A slot's `1` or `2` to the move itself."""
    import act
    where, moves = next((where, moves) for name, _, where, moves in lady.wardrobe() if name == 'lady-%s' % look)
    known = act.moves(where)
    return lambda number: known[moves[(int(number) - 1) % len(moves)]]


def toned(look_rows, way, main, deep):
    """A friend's colours of the episode's look: every colour row of the look's own way,
    the garments in her main, the heel in her deep, the pale looks pale, what the look goes
    without (`-`) still gone."""
    out = {}
    for w, key, colour in table.of(look_rows, 'colour'):
        if w != way:
            continue
        out[key] = colour if colour == '-' else PALE_TONE if key in PALE else deep if key == 'heel' else main
    return out


def built(scene, rig, eye, ground):
    """The stage built and lit round her as the Acro Show's is: the venue whole, its kept
    city rooms put aside (her scenes play on the open stage), the stage light set. The
    floor's discs, to tone a season."""
    import bpy
    import episode
    import venue
    venue.build(scene, ground)
    episode.lit(scene)
    for root in (bpy.data.objects.get('venue-%s' % name) for _, name, *_ in table.of(venue.rows(), 'city')):
        for thing in (root.children_recursive if root is not None else ()):
            thing.hide_render = True
    return episode.discs(scene)


def run(codes=()):
    """Every episode's scene (or the codes asked): grouped by the look each wears, the look
    built once on her, the stage built once a group, and everyone cast from her."""
    import bpy
    import acro
    import act
    import colourway
    import episode
    import heel
    import lady_heel
    import place
    import plate
    import player
    import singer
    import venue
    import wear
    lady.ready()
    singer.readied = lady.readied
    data = told()
    wanted = [key for key in sorted(data['dress']) if not codes or code(*key) in codes]
    groups = {}
    for key in wanted:
        groups.setdefault(data['dress'][key], []).append(key)
    out_dir = place.of('show', 'episode')
    (out_dir / 'raw').mkdir(parents=True, exist_ok=True)
    cities = acro.cities()
    shot = {name: (tuple(float(c) for c in cells[:3]), tuple(float(c) for c in cells[3:6]), float(cells[6]), float(cells[7])) for name, *cells in table.of(acro.rows(), 'shot')}
    tones = [float(cell) for cell in table.one(acro.rows(), 'tone')]
    for look, keys_of in groups.items():
        table_name = 'lady-%s' % look
        undone = wear.dressed(table_name)
        try:
            ready = singer.readied()
            scene, rig, source, eye, parts = (ready[k] for k in ('scene', 'rig', 'source', 'eye', 'parts'))
            mine, people = ready['person'], {p['key']: p for p in ready['people']}
            instead = set(table.one(singer.rows(), 'instead'))
            look_rows = table.rows(table_name)
            way = singer.tones()
            own_way = way[next(iter(way))]
            cast_names = sorted({name for key in keys_of for name in players(data['scene'].get(key, []), data['friend'])})
            keys = player.faces(source, [mine] + [people[data['face'][name]] for name in cast_names], instead)
            most = max((len(players(data['scene'].get(key, []), data['friend'])) for key in keys_of), default=0)
            pool = [player.second(scene, rig, keys, parts) for _ in range(most)]
            her = player.own(rig, keys, parts)
            ground = singer.grounded(scene, rig, lady_heel.NAME)
            disc = built(scene, rig, eye, ground)
            move_of = held(look)
            turn = heel.TURN[lady_heel.NAME]
            scene.render.resolution_x, scene.render.resolution_y = data['size']
            worn_floor = []
            for key in keys_of:
                names = players(data['scene'].get(key, []), data['friend'])
                city = data['city'][key[0]]
                tone = plate.toned(cities[city]['large'], *tones)
                for fresh in worn_floor:
                    bpy.data.materials.remove(fresh)
                worn_floor = episode.floored(disc, tone)
                player.cast(her, mine, source, instead, own_way, set())
                act.struck(her['rig'], move_of(data['at']['star'][3]), turn)
                player.put(her, (0.0, 0.0), 0.0)
                bow = bowed(len([n for n in names if n != 'madame'])) if len(names) > 3 else None
                ring = 0
                for index, name in enumerate(names):
                    one = pool[index]
                    if name == 'madame':
                        x, y, spin, move = data['at']['rival']
                    elif bow:
                        x, y, spin = bow[ring]
                        move = data['bow'][ring % len(data['bow'])]
                        ring += 1
                    else:
                        x, y, spin, move = data['at'][str(index + 1)]
                    main, deep = data['tone'][name]
                    player.cast(one, people[data['face'][name]], source, instead, toned(look_rows, next(iter(way)), main, deep), set())
                    act.struck(one['rig'], move_of(move), turn)
                    player.put(one, (x, y), spin)
                for one in pool[len(names):]:
                    player.off(one)
                for view in data['shot']:
                    tail = '' if view == data['shot'][0] else '-%s' % view
                    venue.aimed(eye, *shot[view])
                    raw = out_dir / 'raw' / ('%s%s.png' % (code(*key), tail))
                    episode.taken({'scene': scene, 'eye': eye, 'ground': ground}, {'city': cities}, {'city': city, 'n': key[0]}, tone, raw)
                    episode.laid(raw).save(out_dir / ('%s%s.jpg' % (code(*key), tail)), quality=92)
                print('lady: %s (%s, %d of the cast, %s) %s' % (code(*key), look, len(names), city, ', '.join(data['shot'])), flush=True)
        finally:
            undone()


def runway():
    """The fashion show at the city's own corner (lady.tsv's runway rows): Acro Lady and
    all sixteen friends in the show's look on the singer's stage, the city's own pieces -
    taken out by lady_city.py - standing round them, the city afloat in its night behind.
    Three shots to acro-lady/show/runway-<shot>.jpg."""
    import bpy
    import acro
    import act
    import episode
    import heel
    import lady_heel
    import place
    import plate
    import player
    import singer
    import venue
    import wear
    from mathutils import Vector
    lady.ready()
    singer.readied = lady.readied
    data = told()
    rows = lady.rows()
    look = table.one(rows, 'runwaylook')[0]
    pieces = [(name, collection, (float(x), float(y), float(z)), float(spin)) for name, collection, x, y, z, spin in table.of(rows, 'runway')]
    undone = wear.dressed('lady-%s' % look)
    try:
        ready = singer.readied()
        scene, rig, source, eye, parts = (ready[k] for k in ('scene', 'rig', 'source', 'eye', 'parts'))
        mine, people = ready['person'], {p['key']: p for p in ready['people']}
        instead = set(table.one(singer.rows(), 'instead'))
        look_rows = table.rows('lady-%s' % look)
        way = singer.tones()
        own_way = way[next(iter(way))]
        keys = player.faces(source, [mine] + [people[data['face'][name]] for name in data['friend']], instead)
        pool = [player.second(scene, rig, keys, parts) for _ in data['friend']]
        her = player.own(rig, keys, parts)
        ground = singer.grounded(scene, rig, lady_heel.NAME)
        disc = built(scene, rig, eye, ground)
        for name, collection, at, spin in pieces:
            found = place.of('city', 'bc-11', '%s.blend' % name)
            if not found.exists():
                print('lady: runway piece %s is not taken out yet (%s)' % (name, found), flush=True)
                continue
            venue.planted(scene, found, collection, Vector(at) + Vector((0.0, 0.0, ground)), spin)
        city = data['city'][1]
        cities = acro.cities()
        tone = plate.toned(cities[city]['large'], *(float(cell) for cell in table.one(acro.rows(), 'tone')))
        episode.floored(disc, tone)
        move_of = held(look)
        turn = heel.TURN[lady_heel.NAME]
        player.cast(her, mine, source, instead, own_way, set())
        act.struck(her['rig'], move_of(data['at']['star'][3]), turn)
        player.put(her, (0.0, 0.0), 0.0)
        bow = bowed(len(data['friend']))
        for index, name in enumerate(data['friend']):
            one = pool[index]
            x, y, spin = bow[index]
            main, deep = data['tone'][name]
            player.cast(one, people[data['face'][name]], source, instead, toned(look_rows, next(iter(way)), main, deep), set())
            act.struck(one['rig'], move_of(data['bow'][index % len(data['bow'])]), turn)
            player.put(one, (x, y), spin)
        scene.render.resolution_x, scene.render.resolution_y = data['size']
        shot = {name: (tuple(float(c) for c in cells[:3]), tuple(float(c) for c in cells[3:6]), float(cells[6]), float(cells[7])) for name, *cells in table.of(acro.rows(), 'shot')}
        out_dir = place.of('show')
        (out_dir / 'raw').mkdir(parents=True, exist_ok=True)
        for view in ('wide', 'high', 'left'):
            venue.aimed(eye, *shot[view])
            raw = out_dir / 'raw' / ('runway-%s.png' % view)
            episode.taken({'scene': scene, 'eye': eye, 'ground': ground}, {'city': cities}, {'city': city, 'n': 1}, tone, raw)
            episode.laid(raw).save(out_dir / ('runway-%s.jpg' % view), quality=92)
            print('lady: runway %s -> %s' % (view, out_dir / ('runway-%s.jpg' % view)), flush=True)
    finally:
        undone()


def sheet():
    """All 28 on one page, a season a row, the code under each, on the pure light ground."""
    from PIL import Image, ImageDraw, ImageFont
    import place
    lady.ready()
    data = told()
    wide, foot, gap = 480, 40, 12
    tall = wide * data['size'][1] // data['size'][0]
    across = max(sum(1 for s, _ in data['dress'] if s == season) for season in {s for s, _ in data['dress']})
    seasons = sorted({s for s, _ in data['dress']})
    ground = tuple(int(data['ground'][k:k + 2], 16) for k in (1, 3, 5))
    page = Image.new('RGB', (across * (wide + gap) + gap, len(seasons) * (tall + foot + gap) + gap), ground)
    pen = ImageDraw.Draw(page)
    try:
        fount = ImageFont.truetype('segoeui.ttf', 24)
    except OSError:
        fount = ImageFont.load_default()
    folder = place.of('show', 'episode')
    for season in seasons:
        for key in sorted(k for k in data['dress'] if k[0] == season):
            left = gap + (key[1] - 1) * (wide + gap)
            top = gap + (season - 1) * (tall + foot + gap)
            found = folder / ('%s.jpg' % code(*key))
            if found.exists():
                page.paste(Image.open(found).resize((wide, tall), Image.LANCZOS), (left, top))
            pen.text((left + 4, top + tall + 6), '%s  %s' % (code(*key), data['episode'][key]), font=fount, fill=(29, 29, 27))
    out = place.of('show', 'sheet.jpg')
    page.save(out, quality=90)
    print('lady: %d episodes on %s' % (len(data['dress']), out))
