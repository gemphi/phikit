"""The ACRO LADY series' episode pictures (lady.tsv: dress, scene, at, face, tone, stage):
every episode on the series' own pure light stage - Acro Lady at the middle in the episode's
look, the scene's friends beside her, each a second of her (player.py) wearing her own
phigal face and her own two tones of the same look, everyone shod in the signature heel, as
the Acro Show dresses its hosts from the singer's cut. A scene of `all` stands the sixteen
friends in a bow behind her. Pictures go to acro-lady/show/episode/<code>.jpg (s01e1 ...);
`sheet` lays all 28 on acro-lady/show/sheet.jpg, a season a row."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lady
import table

PALE = ('stud', 'bead', 'tuft', 'dot', 'pom', 'spark', 'blossom')  # the looks that stay pale on anyone
PALE_TONE = '#f2ece0'
STAND = 1.6   # metres round a cast's places the picture keeps across
TALL = 2.10   # how high the frame reaches over the floor (her, heeled, hatted)
CYCLE = ('sash', 'poise', 'apose', 'call')  # the moves a bow of friends strikes, in turn


def code(season, episode):
    return 's%02de%d' % (season, episode)


def told():
    """The series as the pictures need it: every episode's look, cast, places, faces, tones
    and stage."""
    rows = lady.rows()
    out = {'dress': {(int(s), int(e)): look for s, e, look in table.of(rows, 'dress')},
           'scene': {(int(s), int(e)): [n for n in names if n != '-'] for s, e, *names in table.of(rows, 'scene')},
           'face': dict(table.of(rows, 'face')),
           'tone': {name: (main, deep) for name, main, deep in table.of(rows, 'tone')},
           'at': {slot: (float(x), float(y), float(turn), move) for slot, x, y, turn, move in table.of(rows, 'at')},
           'friend': [key for key, _, kind, *_ in table.of(rows, 'player') if kind == 'friend'],
           'episode': {(int(s), int(e)): title for s, e, title, _ in table.of(rows, 'episode')}}
    way = table.of(rows, 'stage')
    stage = {cells[0]: cells[1:] for cells in way}
    out['way'] = tuple(float(c) for c in stage['way'])
    out['room'] = float(stage['room'][0])
    out['size'] = tuple(int(c) for c in stage['size'])
    out['ground'] = stage['ground'][0]
    return out


def players(names, friend):
    """An episode's cast names, `all` opened into the sixteen friends."""
    out = []
    for name in names:
        out += friend if name == 'all' else [name]
    return list(dict.fromkeys(out))


def bowed(count):
    """The places of a bow of friends behind her: (x, y, turn) each."""
    out = []
    for k in range(count):
        a = -1.35 + 2.7 * (k / max(count - 1, 1))
        out.append((2.7 * math.sin(a), 0.55 + 1.5 * math.cos(a), -math.degrees(a) * 0.5))
    return out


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


def framed(spots, size, room):
    """Where the picture centres and how wide it is, from where the cast stands."""
    xs, ys = [x for x, y, _ in spots], [y for x, y, _ in spots]
    middle = ((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, TALL / 2)
    wide = max(max(xs) - min(xs) + STAND, TALL * size[0] / size[1]) * (1 + room)
    return middle, wide


def laid(raw, size, ground):
    """A rendered cast laid on the series' pure light ground."""
    from PIL import Image
    page = Image.new('RGB', size, tuple(int(ground[k:k + 2], 16) for k in (1, 3, 5)))
    one = Image.open(raw).convert('RGBA')
    page.paste(one, (0, 0), one)
    return page


def run(codes=()):
    """Every episode's picture (or the codes asked): grouped by the look each wears, the
    look built once and everyone cast from it."""
    import bpy
    import act
    import colourway
    import heel
    import lady_heel
    import place
    import player
    import singer
    import wear
    from mathutils import Vector
    lady.ready()
    singer.readied = lady.readied
    data = told()
    wanted = [key for key in sorted(data['dress']) if not codes or code(*key) in codes]
    groups = {}
    for key in wanted:
        groups.setdefault(data['dress'][key], []).append(key)
    out_dir = place.of('show', 'episode')
    (out_dir / 'raw').mkdir(parents=True, exist_ok=True)
    known_moves = None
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
            faces = [people[data['face'][name]] for name in cast_names]
            keys = player.faces(source, [mine] + faces, instead)
            most = max((len(players(data['scene'].get(key, []), data['friend'])) for key in keys_of), default=0)
            pool = [player.second(scene, rig, keys, parts) for _ in range(most)]
            her = player.own(rig, keys, parts)
            known_moves = known_moves or act.moves('vogue')
            turn = heel.TURN[lady_heel.NAME]
            for key in keys_of:
                names = players(data['scene'].get(key, []), data['friend'])
                player.cast(her, mine, source, instead, own_way, set())
                act.struck(her['rig'], known_moves[data['at']['star'][3]], turn)
                player.put(her, (0.0, 0.0), 0.0)
                spots = [(0.0, 0.0, 0.0)]
                bow = bowed(len([n for n in names if n != 'madame'])) if len(names) > 3 else None
                ring = 0
                for index, name in enumerate(names):
                    one = pool[index]
                    if name == 'madame':
                        x, y, spin, move = data['at']['rival']
                    elif bow:
                        x, y, spin = bow[ring]
                        move = CYCLE[ring % len(CYCLE)]
                        ring += 1
                    else:
                        x, y, spin, move = data['at'][str(index + 1)]
                    main, deep = data['tone'][name]
                    player.cast(one, people[data['face'][name]], source, instead, toned(look_rows, next(iter(way)), main, deep), set())
                    act.struck(one['rig'], known_moves[move], turn)
                    player.put(one, (x, y), spin)
                    spots.append((x, y, spin))
                for one in pool[len(names):]:
                    player.off(one)
                middle, wide = framed(spots, data['size'], data['room'])
                scene.render.resolution_x, scene.render.resolution_y = data['size']
                eye.data.ortho_scale = wide
                eye.location = Vector(middle) + Vector(data['way']).normalized() * 12
                eye.rotation_euler = (Vector(middle) - eye.location).to_track_quat('-Z', 'Y').to_euler()
                raw = out_dir / 'raw' / ('%s.png' % code(*key))
                scene.render.filepath = str(raw)
                colourway.rendered()
                out = out_dir / ('%s.jpg' % code(*key))
                laid(raw, data['size'], data['ground']).save(out, quality=92)
                print('lady: %s (%s, %d of the cast) %s' % (code(*key), look, len(names), out), flush=True)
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
