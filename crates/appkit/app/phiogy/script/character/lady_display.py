"""The ACRO LADY shop windows and the gold lovers (data/character/lady-display.tsv): the
beauty shop's own buildings - taken out piece by piece by lady_city.py, standing on their
feet wherever they are planted - dressed as a display: Acro Lady at the window in the
display's look, window mannequins beside her as seconds of her (player.py), each in her own
colourway of the same cut, wee display tables turned on a lathe for the hand bags, and the
gold statue of the two who are in love, each a phigal of the house poured whole in the
brand's gold on a plinth. No stage is built: the displays stand at the building itself,
the city afloat in its night behind.

    py -3.13 -I script/character/lady.py display    the shop windows: acro-lady/show/display-<shot>.jpg
    py -3.13 -I script/character/lady.py statue     the gold lovers: acro-lady/show/statue-<shot>.jpg"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lady
import table

TABLE = 'lady-display'
GOLD = '#c9a24a'        # the brand's gold the lovers are poured in
PLINTH = '#8a6a32'      # the plinth under them
TABLE_TONE = '#f2ede4'  # the wee display tables' ivory


def rows():
    return table.rows(TABLE)


def told():
    """The displays as the table tells them: the look the windows wear, the pieces planted,
    the mannequins, the wee tables, the lovers and the shots."""
    told_ = rows()
    return {'look': table.one(told_, 'look')[0],
            'plant': [(name, collection, (float(x), float(y), float(z)), float(turn)) for name, collection, x, y, z, turn in table.of(told_, 'plant')],
            'mannequin': [(way, float(x), float(y), float(turn), move) for way, x, y, turn, move in table.of(told_, 'mannequin')],
            'table': [(float(x), float(y), float(radius), float(height)) for x, y, radius, height in table.of(told_, 'table')],
            'statue': [(who, who2, float(x), float(turn), move, move2) for who, who2, x, turn, move, move2 in table.of(told_, 'statue')],
            'shot': {name: (tuple(float(c) for c in cells[:3]), tuple(float(c) for c in cells[3:6]), float(cells[6]), float(cells[7])) for name, *cells in table.of(told_, 'shot')}}


def planted(scene, ground, pieces):
    """The city's own pieces stood round the window, from their files."""
    import place
    import venue
    from mathutils import Vector
    for name, collection, at, spin in pieces:
        found = place.of('city', 'bc-11', '%s.blend' % name)
        if not found.exists():
            print('lady-display: %s is not taken out yet (%s)' % (name, found), flush=True)
            continue
        venue.planted(scene, found, collection, Vector(at) + Vector((0.0, 0.0, ground)), spin)


def tabled(scene, ground, x, y, radius, height):
    """A wee display table turned on a lathe: a slim stem opening to its top, for what the
    window holds out - a hand bag, a heel, a pair of glasses."""
    import bpy
    import prop
    import usd
    outline = [(0.04, 0.0), (0.05, height * 0.85), (radius, height * 0.9), (radius, height), (0.0, height)]
    points, faces = prop.turned(outline, 1.0)
    mesh = bpy.data.meshes.new('display-table')
    mesh.from_pydata([tuple(p) for p in points], [], faces)
    look = bpy.data.materials.new('display-table')
    look.diffuse_color = (*usd.hexed(TABLE_TONE), 1.0)
    mesh.materials.append(look)
    mesh.polygons.foreach_set('use_smooth', [True] * len(faces))
    mesh.update()
    thing = bpy.data.objects.new('display-table', mesh)
    scene.collection.objects.link(thing)
    thing.location = (x, y, ground)
    return thing


def taken(stage, tone, name):
    """One shot of the display, laid in the city's night, to acro-lady/show/<name>.jpg."""
    import acro
    import episode
    import place
    out_dir = place.of('show')
    (out_dir / 'raw').mkdir(parents=True, exist_ok=True)
    raw = out_dir / 'raw' / ('%s.png' % name)
    episode.taken(stage, {'city': acro.cities()}, {'city': 'acro-city', 'n': 1}, tone, raw)
    out = out_dir / ('%s.jpg' % name)
    episode.laid(raw).save(out, quality=92)
    print('lady-display: %s' % out, flush=True)
    return out


def readied(data):
    """What both the windows and the lovers start from: her set file readied through the
    wear chain in the display's look, the light set, the pieces planted, the city's tone."""
    import acro
    import episode
    import lady_episode
    import lady_heel
    import plate
    import singer
    ready = singer.readied()
    scene, rig = ready['scene'], ready['rig']
    ground = singer.grounded(scene, rig, lady_heel.NAME)
    # The real stage, as the episodes stand on it - the venue whole with its light and
    # its toned discs - never a bare room: a scene sealed inside a hull reads fake.
    disc = lady_episode.built(scene, rig, ready['eye'], ground)
    tone = plate.toned(acro.cities()['acro-city']['large'], *(float(cell) for cell in table.one(acro.rows(), 'tone')))
    episode.floored(disc, tone)
    planted(scene, ground, data['plant'])
    scene.render.resolution_x, scene.render.resolution_y = lady_episode.told()['size']
    return ready, ground, tone


def first():
    """The first scene of the drama: the lady in the blue-black (lady-saloon.tsv) inside
    the extracted building, the venue's own couches set round her - the parlor of the
    saloon still. Shots to acro-lady/show/first-<shot>.jpg."""
    import act
    import heel
    import lady_heel
    import player
    import singer
    import venue
    import wear
    from mathutils import Vector
    lady.ready()
    singer.readied = lady.readied
    told_ = rows()
    look = table.one(told_, 'firstlook')[0]
    plants = [(name, collection, (float(x), float(y), float(z)), float(turn)) for name, collection, x, y, z, turn in table.of(told_, 'firstplant')]
    couches = [(asset, float(x), float(y), float(turn)) for asset, x, y, turn in table.of(told_, 'firstcouch')]
    hx, hy, hturn, htable, hmove = table.one(told_, 'firsther')
    shots = {name: (tuple(float(c) for c in cells[:3]), tuple(float(c) for c in cells[3:6]), float(cells[6]), float(cells[7])) for name, *cells in table.of(told_, 'firstshot')}
    undone = wear.dressed(look)
    try:
        data = dict(told(), plant=plants)
        ready, ground, tone = readied(data)
        scene, rig, source, eye, parts = (ready[k] for k in ('scene', 'rig', 'source', 'eye', 'parts'))
        mine = ready['person']
        instead = set(table.one(singer.rows(), 'instead'))
        for index, (asset, x, y, turn_) in enumerate(couches):
            venue.seated(scene, 'first-couch-%d' % index, asset, Vector((x, y, ground)), turn_)
        tones = singer.tones()
        her = player.own(rig, player.faces(source, [mine], instead), parts)
        player.cast(her, mine, source, instead, tones[next(iter(tones))], set())
        act.struck(her['rig'], act.moves(htable)[hmove], heel.TURN[lady_heel.NAME])
        player.put(her, (float(hx), float(hy)), float(hturn))
        stage = {'scene': scene, 'eye': eye, 'ground': ground}
        for name, (way_to, centre, wide, lens) in shots.items():
            venue.aimed(eye, way_to, centre, wide, lens)
            taken(stage, tone, name)
    finally:
        undone()


def display():
    """The shop windows dressed: her at the window, the mannequins in their colourways of
    the look, the wee tables set out, every display shot taken."""
    import act
    import heel
    import lady_heel
    import player
    import singer
    import venue
    import wear
    lady.ready()
    singer.readied = lady.readied
    data = told()
    undone = wear.dressed(data['look'])
    try:
        ready, ground, tone = readied(data)
        scene, rig, source, eye, parts = (ready[k] for k in ('scene', 'rig', 'source', 'eye', 'parts'))
        mine = ready['person']
        instead = set(table.one(singer.rows(), 'instead'))
        for x, y, radius, height in data['table']:
            tabled(scene, ground, x, y, radius, height)
        tones = singer.tones()
        first = next(iter(tones))
        keys = player.faces(source, [mine], instead)
        pool = [player.second(scene, rig, keys, parts) for _ in data['mannequin']]
        her = player.own(rig, keys, parts)
        known = act.moves('vogue')
        turn = heel.TURN[lady_heel.NAME]
        player.cast(her, mine, source, instead, tones[first], set())
        act.struck(her['rig'], known['poise'], turn)
        player.put(her, (0.0, 0.0), 0.0)
        for (way, x, y, spin, move), one in zip(data['mannequin'], pool):
            player.cast(one, mine, source, instead, tones[way], set())
            act.struck(one['rig'], known[move], turn)
            player.put(one, (x, y), spin)
        stage = {'scene': scene, 'eye': eye, 'ground': ground}
        for name, (way_to, centre, wide, lens) in data['shot'].items():
            if name.startswith('statue-'):
                continue
            venue.aimed(eye, way_to, centre, wide, lens)
            taken(stage, tone, name)
    finally:
        undone()


def gilded(source, key):
    """A phigal's make-up poured gold (the ballet doll's porcelain, in the brand's gold):
    a statue has one surface, not a painted face. The picture's path."""
    import place
    import plate
    from PIL import Image
    out = place.of('look', 'lovers') / ('%s.png' % key)
    out.parent.mkdir(parents=True, exist_ok=True)
    own = Image.open(source['work'] / 'makeup' / ('%s.png' % key)).convert('RGBA')
    made = Image.new('RGBA', own.size, (*(int(c * 255) for c in plate.triple(GOLD)), 255))
    made.putalpha(own.getchannel('A'))
    made.save(out)
    return out


def statue():
    """The gold lovers: two phigals of the house, poured whole in the brand's gold, facing
    one another on their plinth - she is left out of these pictures."""
    import act
    import heel
    import lady_heel
    import player
    import singer
    import venue
    import wear
    from mathutils import Vector
    lady.ready()
    singer.readied = lady.readied
    data = told()
    undone = wear.dressed(data['look'])
    try:
        ready, ground, tone = readied(data)
        scene, rig, source, eye, parts = (ready[k] for k in ('scene', 'rig', 'source', 'eye', 'parts'))
        mine, people = ready['person'], {person['key']: person for person in ready['people']}
        instead = set(table.one(singer.rows(), 'instead'))
        tones = singer.tones()
        first = next(iter(tones))
        golden = {look: GOLD for look in tones[first]}
        whos = sorted({who for row in data['statue'] for who in row[:2]})
        keys = player.faces(source, [mine] + [people[who] for who in whos], instead)
        her = player.own(rig, keys, parts)
        player.off(her)
        known = act.moves('vogue')
        turn = heel.TURN[lady_heel.NAME]
        venue.disc(scene, 'statue-plinth', 2.6, 0.22, Vector((0.0, 0.0, ground)), PLINTH)
        for x, y, radius, height in data['table']:
            tabled(scene, ground, x, y, radius, height)
        for who, who2, x, spin, move, move2 in data['statue']:
            for key, at, way, own_move in ((who, (-x, 0.0), spin, move), (who2, (x, 0.0), -spin, move2)):
                one = player.second(scene, rig, keys, parts)
                person = dict(people[key])
                person['colour'] = {look: GOLD for look in person['colour']}
                player.cast(one, person, source, instead, golden, set(), gilded(source, key))
                act.struck(one['rig'], known[own_move], turn)
                player.put(one, at, way)
        stage = {'scene': scene, 'eye': eye, 'ground': ground}
        for name, (way_to, centre, wide, lens) in data['shot'].items():
            if not name.startswith('statue-'):
                continue
            venue.aimed(eye, way_to, centre, wide, lens)
            taken(stage, tone, name)
    finally:
        undone()
