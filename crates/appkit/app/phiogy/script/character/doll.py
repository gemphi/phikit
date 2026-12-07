"""The ballet dolls (data/character/doll.tsv, ballet.tsv): porcelain ballerinas after the
client's picture - each a phigal face, in a strapless bodice and a tutu, ballet shoes tied
with crossed ribbons (pointe.py), yellow hair in a bun under a bow - standing in a ballet
position, set together where the Acro Show's stage stands. The look
is built once on the character (singer.py, from doll.tsv) and every doll is a second of her
(player.py) with her own face, her own colours and her own make-up drawn pale.

    python -I doll.py

Pictures go to the work folder's `singer/doll`: one of each doll, and the shots of all of
them; as taken, in `singer/doll/raw`. The character file is opened fresh and never saved."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import acro
import episode
import plate
import place
import table

from PIL import Image


def rows():
    return table.rows('doll')


def folder():
    return place.of('look', 'doll')


def porcelain(source, key):
    """A phigal's make-up drawn pale as porcelain (doll.tsv's `porcelain` row), kept beside
    the dolls' pictures: the picture's path."""
    tone, share = table.one(rows(), 'porcelain')
    out = folder() / 'makeup' / ('%s.png' % key)
    out.parent.mkdir(parents=True, exist_ok=True)
    own = Image.open(source['work'] / 'makeup' / ('%s.png' % key)).convert('RGBA')
    pale = Image.new('RGBA', own.size, (*(int(c * 255) for c in plate.triple(tone)), 255))
    made = Image.blend(own, pale, float(share))
    made.putalpha(own.getchannel('A'))
    made.save(out)
    return out


def floored(scene, ground, tone):
    """The round floor the dolls sit on, with its lit ring, in the city's colours."""
    import venue
    from mathutils import Vector
    wide, thick, ring, inner = (float(cell) for cell in table.one(rows(), 'floor'))
    foot = Vector((0.0, 0.0, ground))
    return [venue.disc(scene, 'doll-floor', wide, thick, foot, tone['floor']), venue.disc(scene, 'doll-ring', ring, thick, foot + Vector((0.0, 0.0, 0.001)), tone['glow']),
            venue.disc(scene, 'doll-inner', inner, thick, foot + Vector((0.0, 0.0, 0.002)), tone['floor'])]


def run():
    import bpy
    import act
    import player
    import pointe
    import singer
    import venue
    from mathutils import Matrix, Vector
    singer.wearing('doll')
    told = rows()
    ready = singer.readied()
    ready['parts'] += pointe.build(ready['scene'], ready['rig'], ready['thing']['body'], 'doll')
    scene, rig, source, eye = ready['scene'], ready['rig'], ready['source'], ready['eye']
    person = {one['key']: one for one in ready['people']}
    instead = set(table.one(told, 'instead'))
    keys = player.faces(source, [one for one in ready['people'] if one['key'].startswith('phigal-')], instead)
    dolls = table.of(told, 'doll')
    figure = [player.second(scene, rig, keys, ready['parts']) for _ in dolls[1:]]
    figure.insert(0, player.own(rig, keys, ready['parts']))
    ground = singer.grounded(scene, rig, ready['shoe'])
    city = table.one(told, 'city')[0]
    large = acro.cities()[city]['large']
    tone = plate.toned(large, *(float(cell) for cell in table.one(acro.rows(), 'tone')))
    floored(scene, ground, tone)
    episode.lit(scene)
    glaze, shadow = table.one(told, 'glaze')
    shading = scene.display.shading
    shading.light, shading.studio_light = 'MATCAP', glaze
    shading.show_shadows, shading.shadow_intensity = float(shadow) > 0, float(shadow)
    scene.render.resolution_x, scene.render.resolution_y = (int(cell) for cell in table.one(told, 'size'))
    way, move = singer.tones(), act.moves('ballet')
    seated = {}
    for one, (name, face, colourway, x, y, turn, hold) in zip(figure, dolls):
        colour = way[colourway]
        own = dict(person[face])
        own['colour'] = {**own['colour'], **{look: colour['hair'] for look in own['colour'] if look == 'hair' or look.startswith('braid')}, 'brow': colour['brow']}
        player.cast(one, own, source, instead, colour, set(), porcelain(source, face))
        for worn, slot, look in one['part']:
            worn.display.show_shadows = not worn.name.startswith('prop-')  # an open thing turned on a lathe throws a broken shadow in the plain view
        player.put(one, (float(x), float(y)), float(turn))
        act.struck(one['rig'], move[hold], 0.0)
        seated[name] = (Vector((float(x), float(y), ground)), Matrix.Rotation(math.radians(float(turn)), 3, 'Z'))
        print('doll: %s is %s in %s' % (name, face, colourway), flush=True)
    stage, show, season = {'scene': scene, 'eye': eye, 'ground': ground}, {'city': acro.cities()}, {'city': city, 'n': 1}
    shots = [(name, tuple(float(c) for c in cells[:3]), tuple(float(c) for c in cells[3:6]), float(cells[6]), float(cells[7])) for name, *cells in table.of(told, 'shot')]
    for word, tail in (('each', ''), ('close', '-shoe')):
        near = [float(cell) for cell in table.one(told, word)]
        shots += [(name + tail, tuple(turn @ Vector(near[:3])), tuple(at + turn @ Vector(near[3:6])), near[6], near[7]) for name, (at, turn) in seated.items()]
    for name, from_, centre, wide, lens in shots:
        venue.aimed(eye, from_, centre, wide, lens)
        raw = folder() / 'raw' / ('%s.png' % name)
        episode.taken(stage, show, season, tone, raw)
        out = folder() / ('%s.jpg' % name)
        episode.laid(raw).save(out, quality=92)
        print('doll: %s' % out, flush=True)


if __name__ == '__main__':
    run()
