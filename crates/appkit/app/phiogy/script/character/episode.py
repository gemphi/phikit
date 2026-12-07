"""The Acro Show's pictures, one an episode (acro.py tells the show): the singer's stage
(venue.py) dressed for the episode's season - its floor and glow in the colours of the
season's city, read from the city's own picture (plate.py) - Epikos in the season's jacket
striking the episode's move, and beside her whoever the episode's part puts on the stage: her
twin, the season's host, its star, each a phigal of the collection (player.py). The stage is
pictured clear; the season's city, afloat in its night, is laid behind it.

    python -I episode.py [code ...] [--finish]

`code`: an episode (s01e1) or a season (s01); none: all 64. `--finish`: the pictures already
taken are finished again, nothing pictured anew. Pictures go to the work folder's
`singer/show/episode/<code>.jpg`; as taken, with what the camera saw, in `singer/show/raw`.
The character file is opened fresh and never saved."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import acro
import plate
import place
import table

from PIL import Image, ImageEnhance


def folder():
    return place.of('show')


def lit(scene):
    """The stage's light in the plain view (acro.tsv's `light` row): shadows, dents shaded,
    the picture smoothed."""
    shadow, ridge, valley, smooth = table.one(acro.rows(), 'light')
    shading = scene.display.shading
    shading.show_shadows, shading.shadow_intensity = True, float(shadow)
    shading.show_cavity, shading.cavity_type = True, 'BOTH'
    shading.cavity_ridge_factor, shading.cavity_valley_factor = float(ridge), float(valley)
    scene.display.render_aa = smooth
    scene.render.film_transparent = True
    scene.render.image_settings.file_format, scene.render.image_settings.color_mode = 'PNG', 'RGBA'


def discs(scene):
    """The stage's floor and its rings, and of each whether it glows (a ring in the floor's
    own colour is floor)."""
    import bpy
    floor = bpy.data.objects['venue-floor']
    plain = tuple(floor.data.materials[0].diffuse_color)
    rings = [obj for obj in scene.objects if obj.name.startswith('venue-ring-')]
    return [(floor, False)] + [(ring, tuple(ring.data.materials[0].diffuse_color) != plain) for ring in rings]


def floored(discs_, tone):
    """The floor and rings in a season's colours: fresh looks (the plain view keeps a changed
    look's first colour)."""
    import singer
    return [singer.toned(disc, 0, tone['glow'] if glows else tone['floor']) for disc, glows in discs_]


def spot(city, picture):
    """Where the stage stands in a city's picture (acro.tsv's `spot` rows): the point of the
    picture set behind the stage (shares across and down), where that point is from the
    middle of the floor, and how wide the whole picture is there."""
    told = table.of(acro.rows(), 'spot')
    across, down, *rest = next((cells for name, *cells in told if name == city), None) or next(cells for name, *cells in told if name == '-')
    centre = plate.middle(picture)
    return (centre[0] if across == 'centre' else float(across), centre[1] if down == 'centre' else float(down)), tuple(float(cell) for cell in rest[:3]), float(rest[3])


def seen(scene, eye, ground, city, picture):
    """What the camera sees of what is laid behind the stage, in the picture's pixels: the
    middle of the city's picture and how wide it is drawn (as a board standing at the city's
    spot would be seen), the horizon's height, and the foot of the beams behind the stage."""
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    (share_x, share_y), (x, y, z), wide = spot(city, picture)
    across, down = scene.render.resolution_x, scene.render.resolution_y
    pixel = lambda point: (lambda at: (at.x * across, (1 - at.y) * down))(world_to_camera_view(scene, eye, point))
    turn = eye.matrix_world.to_3x3()
    point = Vector((x, y, ground + z))
    ahead = turn @ Vector((0.0, 0.0, -1.0))
    level = Vector((ahead.x, ahead.y, 0.0)).normalized()
    at, edge = pixel(point), pixel(point + turn @ Vector((wide / 2, 0.0, 0.0)))
    drawn = 2 * abs(edge[0] - at[0])
    shape = Image.open(picture).size
    return {'far': [[at[0] + (0.5 - share_x) * drawn, at[1] + (0.5 - share_y) * drawn * shape[1] / shape[0]], drawn], 'horizon': pixel(eye.matrix_world.translation + level * 1e6)[1], 'foot': list(pixel(Vector((0.0, 4.5, ground))))}


def colours(one, first):
    """A player's own colours of the singer's look: her own colourway where she has one,
    else the first colourway with what acro.tsv's `worn` rows name in her look's tones."""
    return {**first, **{part: one['look'][which] for part, which in table.of(acro.rows(), 'worn')}}


def laid(raw):
    """A picture of the stage as it was taken, finished: the season's night laid behind it
    (as the camera saw it: the file beside the picture says), bright things glowing."""
    stars, beams, strength, glow, spread, from_, dark, soft = (float(cell) for cell in table.one(acro.rows(), 'sky'))
    saw = json.loads(raw.with_suffix('.json').read_text(encoding='utf-8'))
    taken = Image.open(raw)
    behind = plate.night(taken.size, saw['tone'], saw['picture'], (saw['far'][0], saw['far'][1]), saw['horizon'], saw['foot'], int(stars * saw.get('stars', 1)), 0 if saw.get('room') else int(beams), strength, soft, saw['season'])
    return ImageEnhance.Brightness(plate.finished(taken, behind, glow, spread, from_, dark)).enhance(saw.get('lift', 1.0))


def finish(code):
    """An episode's picture finished from what was taken, and kept."""
    out = folder() / 'episode' / ('%s.jpg' % code)
    out.parent.mkdir(parents=True, exist_ok=True)
    laid(folder() / 'raw' / ('%s.png' % code)).save(out, quality=92)
    return out


def taken(stage, show, season, tone, raw):
    """The stage pictured as it stands, clear of any ground, with what the camera saw of
    what is laid behind it written beside the picture."""
    import bpy
    import colourway
    scene = stage['scene']
    bpy.context.view_layer.update()
    raw.parent.mkdir(parents=True, exist_ok=True)
    picture = show['city'][season['city']]['large']
    saw = {**seen(scene, stage['eye'], stage['ground'], season['city'], picture), 'tone': tone, 'picture': str(picture), 'season': season['n']}
    if season['city'] in stage.get('room', {}):  # the city itself is seen through the room's glass: no picture, no beams
        lift, more = next((float(cells[-2]), float(cells[-1])) for city, *cells in table.of(acro.rows(), 'within') if city == season['city'])
        saw.update(far=[saw['far'][0], 0.0], room=True, lift=lift, stars=more)
    scene.render.filepath = str(raw)
    colourway.rendered()
    raw.with_suffix('.json').write_text(json.dumps(saw), encoding='utf-8')


def staged():
    """The stage made ready for the show: the singer dressed, a second of her for each
    player who stands beside her, the venue built, the light set. What every picture and
    every film of the show starts from."""
    import bpy
    import act
    import player
    import singer
    import venue
    ready = singer.readied()
    scene, rig, source, people = ready['scene'], ready['rig'], ready['source'], ready['people']
    instead = set(table.one(singer.rows(), 'instead'))
    keys = player.faces(source, [person for person in people if person['key'].startswith('phigal-')], instead)
    second = {}
    for kind in acro.SLOT:
        second[kind] = player.second(scene, rig, keys, ready['parts'])
        player.off(second[kind])
        print('episode: a second of her for the %s, %d things' % (kind, len(second[kind]['all'])), flush=True)
    ground = singer.grounded(scene, rig, ready['shoe'])
    venue.build(scene, ground)
    lit(scene)
    near = {city: bpy.data.objects[root] for city, root in table.of(acro.rows(), 'near') if root in bpy.data.objects}
    room = {}
    for city, path, name, x, y, z, turn, *_ in table.of(acro.rows(), 'within'):
        from mathutils import Vector
        room[city] = venue.planted(scene, ready['source']['work'] / path, name, Vector((float(x), float(y), ground + float(z))), float(turn))
        print('episode: the room of %s, %d things' % (city, len(room[city])), flush=True)
    aside = [root for root in (bpy.data.objects.get('venue-%s' % name) for _, name, *_ in table.of(venue.rows(), 'city')) if root is not None and root not in near.values()]
    for thing in (thing for root in aside for thing in root.children_recursive):
        thing.hide_render = True
    return {**ready, 'instead': instead, 'second': second, 'ground': ground, 'disc': discs(scene), 'near': near, 'room': room, 'move': act.moves(), 'rest': act.moves('acro'), 'tone': singer.tones(), 'worn': [],
            'person': {person['key']: person for person in people}, 'bare': {kind: set(what) for kind, *what in table.of(acro.rows(), 'bare')}}


def dressed(stage, show, season, part):
    """The stage dressed for a season and a part of it: its colours from the season's city,
    the city's own building by it where it has one, Epikos in the season's jacket, and each
    second cast and set at her place, or left out. The colours read from the city."""
    import bpy
    import heel
    import player
    import singer
    told = acro.rows()
    for fresh in stage['worn']:
        bpy.data.materials.remove(fresh)
    tone = plate.toned(show['city'][season['city']]['large'], *(float(cell) for cell in table.one(told, 'tone')))
    stage['worn'] = floored(stage['disc'], tone)
    for city, things in stage['room'].items():
        for thing in things:
            thing.hide_render = city != season['city']
    for disc, _ in stage['disc']:
        disc.hide_render = season['city'] in stage['room']
    for city, root in stage['near'].items():
        for thing in root.children_recursive:
            thing.hide_render = city != season['city']
    first = next(iter(stage['tone'].values()))
    for made, slot, look in stage['parts']:
        stage['worn'].append(singer.worn_in(made, slot, look, stage['tone'][season['way']][look]))
    cast = {'twin': next(one for one in show['player'].values() if one['kind'] == 'twin'), 'host': show['player'][season['host']], 'celeb': show['player'][season['celeb']]}
    for kind, one in stage['second'].items():
        who, on = cast[kind], part['on'].get(kind)
        if on is None or who['person'] is None:
            player.off(one)
            continue
        colour = stage['tone'][who['way']] if who['way'] else colours(who, first)
        player.cast(one, stage['person'][who['person']], stage['source'], stage['instead'], colour, stage['bare'].get(kind, set()))
        player.put(one, on['at'], on['turn'])
    return tone


def struck(stage, part, move):
    """Everyone on the stage striking: Epikos her move, each second her own after it (a
    canon down the list of moves) or at rest as her place says."""
    import act
    import heel
    import singer
    order, turn = list(stage['move']), heel.TURN[stage['shoe']]
    for kind, one in stage['second'].items():
        on = part['on'].get(kind)
        if on is None or one['rig'].hide_render and all(thing.hide_render for thing in one['all']):
            continue
        own = stage['rest'][on['what']] if on['how'] == 'rest' else stage['move'][order[(order.index(move) + int(on['what'])) % len(order)]]
        act.struck(one['rig'], own, turn)
        singer.miked(one['part'], own)
    act.struck(stage['rig'], stage['move'][move], turn, True)
    singer.miked(stage['parts'], stage['move'][move])


def run(codes):
    import venue
    show = acro.read()
    wanted = [one for one in show['episode'] if not codes or any(one['code'].startswith(code) for code in codes)]
    stage = staged()
    scene, eye = stage['scene'], stage['eye']
    inside = {(city, name): (tuple(float(c) for c in cells[:3]), tuple(float(c) for c in cells[3:6]), float(cells[6]), float(cells[7])) for city, name, *cells in table.of(acro.rows(), 'inside')}
    scene.render.resolution_x, scene.render.resolution_y = show['size']
    for one in wanted:
        season, part = show['season'][one['season'] - 1], show['part'][one['part'] - 1]
        tone = dressed(stage, show, season, part)
        struck(stage, part, one['move'])
        way, centre, wide, lens = inside.get((season['city'], one['shot']), show['shot'][one['shot']])
        venue.aimed(eye, way, centre, wide, lens)
        taken(stage, show, season, tone, folder() / 'raw' / ('%s.png' % one['code']))
        print('episode: %s %s -> %s' % (one['code'], one['title'], finish(one['code'])), flush=True)


if __name__ == '__main__':
    words = sys.argv[1:]
    codes = [word for word in words if not word.startswith('--')]
    if '--finish' in words:
        for one in acro.episodes():
            if (not codes or any(one['code'].startswith(code) for code in codes)) and (folder() / 'raw' / ('%s.png' % one['code'])).exists():
                print('episode: %s' % finish(one['code']))
    else:
        run(codes)
