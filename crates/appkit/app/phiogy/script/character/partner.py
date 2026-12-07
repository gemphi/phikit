"""Haug Fella's partner (data/character/partner.tsv, pair.tsv): a phigal in a strappy top
thick with crystals, a crystal necklace, fair wavy hair - the look of the client's stills of
3 December 2026, no likeness - standing with her arm up round a man's shoulders. The look is
written as the singer's is and built by the same code (singer.py, sheath.py, stud.py); what
is hers alone is made here: the top's straps (a sheath of which only a band either side is
kept) and the necklace (crystals set on her own skin round the foot of her neck). Haug is
the pal session's: where his file is, he is brought in beside her as he stands in it.

    python -I partner.py

Pictures go to the work folder's `singer/partner/<shot>.jpg` (as taken: `raw/<shot>.png`).
The character file is opened fresh and never saved."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import place
import table

from PIL import Image

LOOK = 'partner'  # the table her look is read from
ROUND = 4         # corners round a crystal's girdle


def rows():
    return table.rows(LOOK)


def folder():
    return place.of('look', LOOK)


def strapped(build):
    """The sheaths' builder, with each sheath a `band` row names cut down to that band either
    side of her middle (a strap a shoulder). A sheath is made as she stands at rest, about her
    middle, so the band is read off its faces as they lie."""
    import bmesh
    import sheath

    def made(scene, rig, body):
        out = build(scene, rig, body)
        for name, near, far in table.of(rows(), 'band'):
            held = bmesh.new()
            held.from_mesh(out[name].data)
            for edge in (float(near), float(far), -float(near), -float(far)):  # cut clean along the band's edges first
                sheath.cut(held, sheath.X * edge, sheath.X)
            gone = [face for face in held.faces if not float(near) <= abs(face.calc_center_median().x) <= float(far)]
            bmesh.ops.delete(held, geom=gone, context='FACES')
            print('partner: %s kept as a band, %d faces of %d' % (name, len(held.faces), len(held.faces) + len(gone)), flush=True)
            held.to_mesh(out[name].data)
            held.free()
        return out
    return made


def crystal(spot, out, wide):
    """A crystal on her skin: a girdle of corners round a spot, a point out from it and one in.
    Its points and faces."""
    from mathutils import Vector
    across = out.cross(Vector((0.0, 0.0, 1.0))).normalized()
    up = across.cross(out).normalized()
    girdle = [spot + (across * math.cos(turn) + up * math.sin(turn)) * wide / 2 for turn in (2 * math.pi * k / ROUND for k in range(ROUND))]
    faces = [face for k in range(ROUND) for face in ((k, (k + 1) % ROUND, ROUND), ((k + 1) % ROUND, k, ROUND + 1))]
    return [*girdle, spot + out * wide * 0.45, spot - out * wide * 0.2], faces


def rims(skin, foot, reach):
    """A skin's open rim by her neck's foot: the points of its edges that only one face has,
    within reach of the foot."""
    points, _, faces = skin
    count = {}
    for face in faces:
        for a, b in zip(face, face[1:] + face[:1]):
            count[(min(a, b), max(a, b))] = count.get((min(a, b), max(a, b)), 0) + 1
    return [points[i] for i in {i for edge, shared in count.items() if shared == 1 for i in edge} if (points[i] - foot).length < reach]


def choker(skins, foot, wide):
    """The band round the foot of her neck (the table's `choker` row), over where her head's
    skin and her body's meet - the character file hides that seam under its own necklace,
    which this look is worn in place of: as wide round as the wider rim there, from under the
    lower to over the higher, a crystal on it at every step. Its points, its faces, and which
    faces are crystals."""
    from mathutils import Vector
    reach, off, past, steps = (float(cell) for cell in table.one(rows(), 'choker'))
    rim = [p for skin in skins for p in rims(skin, foot, reach)]
    turn_of = lambda p: math.atan2(p.x - foot.x, -(p.y - foot.y))
    apart = lambda a, b: abs((a - b + math.pi) % (2 * math.pi) - math.pi)
    at, faces, gems, ring = [], [], set(), []
    for k in range(int(steps)):
        turn = 2 * math.pi * k / steps
        near = [p for p in rim if apart(turn_of(p), turn) < 1.5 * math.pi / steps] or [min(rim, key=lambda p: apart(turn_of(p), turn))]
        way = Vector((math.sin(turn), -math.cos(turn), 0.0))
        out = max(math.hypot(p.x - foot.x, p.y - foot.y) for p in near) + off
        ring.append((Vector((foot.x, foot.y, 0.0)) + way * out, way, min(p.z for p in near) - past, max(p.z for p in near) + past))
    for where, way, low, high in ring:
        at += [where + Vector((0.0, 0.0, low)), where + Vector((0.0, 0.0, high))]
    count = len(ring)
    faces += [(2 * k, 2 * ((k + 1) % count), 2 * ((k + 1) % count) + 1, 2 * k + 1) for k in range(count)]
    for where, way, low, high in ring:
        points, own = crystal(where + Vector((0.0, 0.0, (low + high) / 2)), way, wide)
        gems |= set(range(len(faces), len(faces) + len(own)))
        faces += [tuple(len(at) + i for i in face) for face in own]
        at += points
    print('partner: choker over a seam of %d rim points, %.3f to %.3f high' % (len(rim), min(p.z for p in rim), max(p.z for p in rim)), flush=True)
    return at, faces, gems


def necklace(scene, rig, thing):
    """Her necklace (the table's `necklace` row): crystals strung round the foot of her neck,
    higher behind her and dropping to its lowest before her, each where a line out from her
    neck's middle meets her own skin - so it lies on her whatever her neck's size. One thing,
    riding the bone the row names. The part to colour: (thing, slot, look)."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    import pointe
    import sheath
    neck, rides, *measure = table.one(rows(), 'necklace')
    high, drop, off, wide, count = (float(cell) for cell in measure)
    rested = [sheath.rested(rig, thing[key]) for key in ('body', 'skin')]
    skins = [BVHTree.FromPolygons(points, [tuple(face) for face in faces]) for points, _, faces in rested]
    foot = rig.matrix_world @ rig.data.bones[neck].head_local
    at, faces, gems = choker(rested, foot, wide)
    missed = 0
    for k in range(int(count)):
        turn = 2 * math.pi * k / count                    # 0 before her (-y), round by her left
        way = Vector((math.sin(turn), -math.cos(turn), 0.0))
        start = Vector((foot.x, foot.y, foot.z + high - drop * ((1 + math.cos(turn)) / 2) ** 2))
        met = [hit for hit in (skin.ray_cast(start, way, 0.3)[0] for skin in skins) if hit is not None]
        if not met:
            missed += 1
            continue
        spot = max(met, key=lambda hit: (hit - start).length)  # her skin is the outermost met: within, her eyes and teeth lie
        points, own = crystal(spot + way * off, way, wide)
        gems |= set(range(len(faces), len(faces) + len(own)))
        faces += [tuple(len(at) + i for i in face) for face in own]
        at += points
    print('partner: necklace of %d crystals round a neck whose foot is at %.3f; %d of its strand found no skin' % (len(gems) // (2 * ROUND), foot.z, missed), flush=True)
    made = pointe.thing(scene, rig, 'partner-necklace', at, faces, ('band', 'crystal'), [1 if index in gems else 0 for index in range(len(faces))], [[(rides, 1.0)]] * len(at))
    for face in made.data.polygons:
        face.use_smooth = face.material_index == 0
    return [(made, 0, 'band'), (made, 1, 'crystal')]


def dressed():
    """The character file opened and her look built on her, straps and necklace with it."""
    import sheath
    import singer
    singer.wearing(LOOK)
    whole, sheath.build = sheath.build, strapped(sheath.build)
    try:
        ready = singer.readied()
    finally:
        sheath.build = whole
    ready['parts'] += necklace(ready['scene'], ready['rig'], ready['thing'])
    return ready


def cast(ready):
    """Her as a player in her own colours: her face, her hair made fair, her look coloured."""
    import player
    import singer
    told, source = rows(), ready['source']
    instead = set(table.one(told, 'instead'))
    one = player.own(ready['rig'], player.faces(source, [ready['person']], instead), ready['parts'])
    colour = next(iter(singer.tones().values()))
    own = dict(ready['person'])
    own['colour'] = {**own['colour'], **{look: colour['hair'] for look in own['colour'] if look == 'hair' or look.startswith('braid')}, 'brow': colour['brow']}
    player.cast(one, own, source, instead, colour, set())
    return one


def beside(scene, ground):
    """Whoever the table says stands with her, brought in as he stands in his own file - where
    that file is. Their names."""
    import venue
    out = []
    for name, file, collection, x, y, turn in table.of(rows(), 'beside'):
        path = table.source()['work'] / file
        if not path.exists():
            print('partner: %s is not there yet (%s): she is pictured alone' % (name, path), flush=True)
            continue
        venue.figured(scene, path, name, collection, (float(x), float(y), ground), float(turn), ())
        out.append(name)
    return out


def run():
    import act
    import colourway
    import heel
    import plate
    import player
    import singer
    import venue
    ready = dressed()
    scene, eye = ready['scene'], ready['eye']
    told = rows()
    one = cast(ready)
    ground = singer.grounded(scene, ready['rig'], ready['shoe'])
    move, x, y, turn = table.one(told, 'stands')
    player.put(one, (float(x), float(y)), float(turn))
    act.struck(one['rig'], act.moves('pair')[move], heel.TURN[ready['shoe']])
    with_her = beside(scene, ground)
    scene.render.resolution_x, scene.render.resolution_y = (int(cell) for cell in table.one(told, 'size'))
    scene.render.film_transparent = True
    scene.render.image_settings.file_format, scene.render.image_settings.color_mode = 'PNG', 'RGBA'
    tone = tuple(int(c * 255) for c in plate.triple(table.one(told, 'ground')[0]))
    for name, *cells in table.of(told, 'shot'):
        way, centre, wide, lens = tuple(float(c) for c in cells[:3]), tuple(float(c) for c in cells[3:6]), float(cells[6]), float(cells[7])
        venue.aimed(eye, way, (centre[0], centre[1], centre[2] + ground), wide, lens)
        raw = folder() / 'raw' / ('%s.png' % name)
        raw.parent.mkdir(parents=True, exist_ok=True)
        scene.render.filepath = str(raw)
        colourway.rendered()
        taken = Image.open(raw).convert('RGBA')
        out = folder() / ('%s.jpg' % name)
        Image.alpha_composite(Image.new('RGBA', taken.size, (*tone, 255)), taken).convert('RGB').save(out, quality=92)
        print('partner: %s%s' % (out, ' (with %s)' % ', '.join(with_her) if with_her else ''), flush=True)


if __name__ == '__main__':
    run()
