"""The singer of the Once City stage (data/character/singer.tsv): the character dressed in the
look of the client's pictures of 3 December 2026 - studded cropped jacket, fedora, gloves,
hoops, gold shorts and tights, heels, a microphone - and pictured in each of her moves
(data/character/act.tsv), in each of her jacket's colours.

    python -I singer.py [move ...] [--way colourway ...] [--view name ...] [--stage] [--pose table]

`--pose`: the moves are read from another table written as act.tsv is (drawn.tsv: the poses
of the client's drawings).

Pictures go to the work folder's `singer/<colourway>/<move>-<view>.png`; with `--stage` she is
pictured on her stage (venue.py) instead, as `singer/<colourway>/stage-<move>-<view>.png`. The character file is
opened fresh and never saved."""
import functools
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import act
import colourway
import double
import heel
import make
import package
import picture
import prop
import sheath
import stud
import place
import table
import usd
import venue

SHOD = 'singer-under-shoe'  # on her body: the skin under her shoes, up to their tops
LOOK = 'singer'             # the table her look is read from
NONE = '-'                  # a colourway's colour for a part it goes without


def wearing(name):
    """Another look than the singer's own: a table written as singer.tsv is, by its name."""
    global LOOK
    LOOK = sheath.LOOK = prop.LOOK = name


def rows():
    return table.rows(LOOK)


def tones():
    """The colourways: name to each look's colour - a later one's own, over the first one's."""
    out, first = {}, None
    for way, look, colour in table.of(rows(), 'colour'):
        first = first or way
        out.setdefault(way, dict(out[first]) if way != first else {})[look] = colour
    return out


def toned(thing, slot, colour):
    """A thing's part in a colour: a fresh material (Workbench keeps a changed one's first
    colour). `-` for a part a colourway goes without: the thing is left out of the picture."""
    thing.hide_render = colour == NONE
    fresh = bpy.data.materials.new('singer-worn')
    fresh.diffuse_color = (*usd.hexed(colour if colour != NONE else '#000000'), 1.0)
    thing.data.materials[slot] = fresh
    return fresh


@functools.lru_cache(maxsize=None)
def shines(name):
    """A look table's shine: look to how like metal it is and how rough (of 1), for the
    plain view's highlights."""
    return {look: (float(metal), float(rough)) for look, metal, rough in table.of(table.rows(name), 'shine')}


def worn_in(made, slot, look, colour):
    """A dressed part in a colourway's colour (a garment's slot, or a shoe whole), with its
    look's shine. The fresh material."""
    fresh = toned(made, slot, colour) if slot is not None else heel.coloured(made, colour)
    fresh.metallic, fresh.roughness = shines(LOOK).get(look, (fresh.metallic, fresh.roughness))
    return fresh


def miked(parts, move):
    """Of her two microphones, the one in the hand a move grips with is shown (her left,
    where it grips with neither)."""
    hands = {side for side, _ in move['grip']} or {'L'}
    for made in {made for made, _, _ in parts if made.name.startswith('prop-mike')}:
        made.hide_render = ('R' if 'right' in made.name else 'L') not in hands


def shod(body, shoe):
    """The skin her shoes close over, left undrawn: heel.py's own marking of it, kept only up
    to each shoe's top as she stands in it. (For an ankle boot it marks one leg whole, far
    over the boot; under her net tights that leg would not be drawn.)"""
    at = sheath.shown(body)[0]
    top = [max(p.z for p in heel.points(bpy.data.objects[key])) for key in heel.keys(shoe)]
    theirs = body.vertex_groups['under-%s' % shoe].index
    marked = [v.index for v in body.data.vertices if any(w.group == theirs and w.weight > 0 for w in v.groups)]
    under = [i for i in marked if at[i].z < top[at[i].x < 0]]
    body.vertex_groups.new(name=SHOD).add(under, 1.0, 'REPLACE')
    mask = body.modifiers[heel.UNDER]
    mask.vertex_group, mask.show_viewport, mask.show_render = SHOD, True, True
    bpy.context.view_layer.update()
    print('singer: %d skin points under her shoes, of %d marked (tops at %.3f, %.3f)' % (len(under), len(marked), *top))


def dressed(scene, rig, thing):
    """Her look built on her as she stands at rest: every sheath and layer, their studs, her
    props, her shoe. What was made: (thing, material slot, look) for each part to colour;
    and the shoe's name."""
    table_rows = rows()
    garment = sheath.build(scene, rig, thing['body'])
    look = dict(table.of(table_rows, 'look'))
    parts = [(made, 0, look[name]) for name, made in garment.items()]
    head, pin = sheath.rested(rig, thing['skin'])[0], sheath.rested(rig, thing['earring_pin'])[0]
    held = prop.build(scene, rig, head, pin)
    for name, made in held.items():
        parts += [(made, slot, part) for slot, part in enumerate(made['look'])]
    on = {**garment, **{name: made for name, made in held.items()}}
    for index, (where, apart, wide, kind, ways, *own) in enumerate(table.of(table_rows, 'stud')):  # `own`: a look of its own for these studs
        made, count = stud.build(scene, rig, 'stud-%s-%d' % (where, index), on[where], float(apart), float(wide), kind, ways)
        parts.append((made, 0, own[0] if own else 'stud'))
        print('singer: %d %ss on the %s' % (count, kind, where))
    if not table.of(table_rows, 'shoe'):  # a look worn without a shoe of heel.tsv
        return parts, None
    shoe, shoe_look = table.one(table_rows, 'shoe')
    kept = heel.designs
    heel.designs = lambda: [design for design in kept() if design['name'] == shoe]
    heel.build(scene, rig, thing['body'])
    heel.designs = kept
    # A fitted shoe is set down where her foot stands in it; for her moves it must go where
    # the foot goes: each is hung on its own foot's bone, as it sits with her feet turned.
    heel.stood(rig, heel.TURN[shoe])
    for key, side in zip(heel.keys(shoe), heel.SIDES):
        worn = bpy.data.objects[key]
        was = worn.matrix_world.copy()
        worn.parent, worn.parent_type, worn.parent_bone = rig, 'BONE', 'DEF-foot.%s' % side
        bpy.context.view_layer.update()
        worn.matrix_world = was
        parts.append((worn, None, shoe_look))
    bpy.context.view_layer.update()
    shod(thing['body'], shoe)
    return parts, shoe


def joined(scene, rig, hers, parts, tone):
    """The stage's cast (venue.tsv): for each, a second of the singer as she stands dressed,
    in her own colourway, set at her place. Name to her rig and the move she strikes for each
    of the singer's."""
    out = {}
    for name, one in venue.cast().items():
        second = double.doubled(scene, double.kin([rig, *hers]))
        for made, slot, look in parts:
            colour = tone[one['way']][look]
            toned(second[made], slot, colour) if slot is not None else heel.coloured(second[made], colour)
        # Her rig and what is bound to it move as one: a bound thing left behind would be
        # bent from where its rig no longer is.
        shift = Matrix.Translation((*one['at'], 0.0)) @ Matrix.Rotation(math.radians(one['turn']), 4, 'Z')
        seconds = set(second.values())
        for made in seconds:
            if made.parent not in seconds:
                made.matrix_world = shift @ made.matrix_world
        out[name] = (second[rig], one['move'])
        print('singer: %s is a second of her, %d things' % (name, len(second)), flush=True)
    return out


def readied():
    """The character file opened fresh and the singer made ready in it: her face, colours and
    make-up worn, her look built on her, everything else of the file left out of the picture.
    What the rest needs: the scene, her rig, the file's parts, the people, the source, the
    camera, her dressed parts and her shoe."""
    source = table.source()
    bpy.ops.wm.open_mainfile(filepath=str(source['work'] / 'character-set.blend'), load_ui=False)
    scene, rig = bpy.context.scene, bpy.data.objects[source['rig']]
    people, _, _, _ = make.read()
    table_rows = rows()
    person = next(p for p in people if p['key'] == table.one(table_rows, 'who')[0])
    thing = {one['key']: bpy.data.objects[one['key']] for one in source['part']}
    colourway.symmetrized(thing['body'])
    colourway.clearanced(thing['body'])
    eye = package.full_camera(scene)  # before her make-up: made the first time, it sets the picture's shading
    scene.camera = eye
    make.worn(person, {one['key']: thing[one['key']] for one in source['part'] if one['file'] == 'face' or one['folder'] == 'hair'})
    picture.worn_colour(person, source)
    picture.made_up(scene, person, source, thing['skin'])
    parts, shoe = dressed(scene, rig, thing)
    show = picture.shown(person, source) - set(table.one(table_rows, 'instead'))
    mine = {made.name for made, _, _ in parts}
    for obj in scene.objects:
        obj.hide_render = obj.type != 'MESH' or obj.name not in show | mine
    return {'scene': scene, 'rig': rig, 'thing': thing, 'people': people, 'person': person, 'source': source, 'eye': eye, 'parts': parts, 'shoe': shoe}


def grounded(scene, rig, shoe):
    """The height her shoes' soles stand at, as she stands in them (without a shoe: her own
    soles)."""
    heel.stood(rig, heel.TURN.get(shoe, 0.0))
    bpy.context.view_layer.update()
    if shoe is None:
        return min(p.z for p in sheath.shown(bpy.data.objects['body'])[0])
    return min((worn.matrix_world @ v.co).z for worn in (bpy.data.objects[key] for key in heel.keys(shoe)) for v in worn.data.vertices)


def run(moves, ways, views, staged=False, pose='act'):
    ready = readied()
    scene, rig, source, eye, parts, shoe = (ready[key] for key in ('scene', 'rig', 'source', 'eye', 'parts', 'shoe'))
    known, tone = act.moves(pose), tones()
    out = place.of('look')
    cast = {}
    if staged:
        cast = joined(scene, rig, [obj for obj in scene.objects if not obj.hide_render], parts, tone)
        venue.build(scene, grounded(scene, rig, shoe))
        scene.render.film_transparent = False
    for way in ways or list(tone)[:1]:
        fresh = [worn_in(made, slot, look, tone[way][look]) for made, slot, look in parts if slot is not None]
        shod = [(made, worn_in(made, slot, look, tone[way][look])) for made, slot, look in parts if slot is None]
        for move in moves or list(known):
            for other, own in cast.values():
                act.struck(other, known[own.get(move, own[None])], heel.TURN[shoe])
            frame = act.struck(rig, known[move], heel.TURN[shoe], staged)
            miked(parts, known[move])
            taken = [(view, way_to, frame['centre'], frame['wide'], size, None) for view, (way_to, size) in act.views().items()] if not staged else [(view, *shot) for view, shot in venue.views().items()]
            for view, way_to, centre, wide, size, lens in taken:
                if views and view not in views:
                    continue
                scene.render.resolution_x, scene.render.resolution_y = size
                if lens is None:
                    eye.data.ortho_scale = wide
                    eye.location = Vector(centre) + Vector(way_to).normalized() * 10
                    eye.rotation_euler = (Vector(centre) - eye.location).to_track_quat('-Z', 'Y').to_euler()
                else:
                    venue.aimed(eye, way_to, centre, wide, lens)
                path = out / way / ('%s%s-%s.png' % ('stage-' if staged else '', move, view))
                path.parent.mkdir(parents=True, exist_ok=True)
                scene.render.filepath = str(path)
                colourway.rendered()
            print('singer: %s in %s' % (move, way), flush=True)
        for material in fresh:
            bpy.data.materials.remove(material)
        for made, material in shod:
            heel.plain(made, material)


def chosen(words, flag):
    """The words after a flag on the command line, up to the next flag."""
    if flag not in words:
        return []
    rest = words[words.index(flag) + 1:]
    return rest[:next((k for k, word in enumerate(rest) if word.startswith('--')), len(rest))]


if __name__ == '__main__':
    words = sys.argv[1:]
    run([word for word in words[:next((k for k, word in enumerate(words) if word.startswith('--')), len(words))]], chosen(words, '--way'), chosen(words, '--view'), '--stage' in words, (chosen(words, '--pose') or ['act'])[0])
