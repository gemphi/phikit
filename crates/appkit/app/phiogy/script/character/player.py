"""A player of the Acro Show on the stage: a second of the dressed singer (double.py), made
whole once, and then worn by whoever an episode casts there - a phigal's own face (its
shape), its own hair, its own colours and make-up - in the singer's look in the player's own
colours. Epikos made everyone in her show out of her collection; so is everyone here made
out of her."""
import math

import bpy
from mathutils import Matrix

import double
import heel
import make
import picture
import singer
import table
import usd

PAINT = 'MAKEUP'  # brush.py's node: the picture a skin's look is painted with
SOLID = 'SOLID'   # brush.py's node: the picture of its own colour every other look shows


def faces(source, people, instead):
    """Every part of the character file that some phigal shows (her face, either hair)."""
    keys = set()
    for person in people:
        keys |= picture.shown(person, source) - instead
    return sorted(key for key in keys if key in bpy.data.objects)


def second(scene, rig, keys, parts):
    """A second of the singer as she stands dressed, every face part with her: her rig, the
    file's parts by key, her dressed parts, what of her is loose of the rest (and where it
    was made), and the looks each thing was made with, a slot each."""
    first = [rig, *(bpy.data.objects[key] for key in keys), *dict.fromkeys(made for made, _, _ in parts)]
    twin = double.doubled(scene, double.kin(first))
    seconds = set(twin.values())
    return {'rig': twin[rig], 'thing': {key: twin[bpy.data.objects[key]] for key in keys}, 'part': [(twin[made], slot, look) for made, slot, look in parts],
            'loose': [(made, made.matrix_world.copy()) for made in seconds if made.parent not in seconds], 'all': list(seconds),
            'look': {made.name: [slot.material.name if slot.material else None for slot in made.material_slots] for made in seconds if made.type == 'MESH'}, 'fresh': []}


def own(rig, keys, parts):
    """The dressed singer herself told as a second is, so she can be cast, set and left out
    like one."""
    first = double.kin([rig, *(bpy.data.objects[key] for key in keys), *dict.fromkeys(made for made, _, _ in parts)])
    whole = set(first)
    return {'rig': rig, 'thing': {key: bpy.data.objects[key] for key in keys}, 'part': list(parts),
            'loose': [(made, made.matrix_world.copy()) for made in whole if made.parent not in whole], 'all': list(whole),
            'look': {made.name: [slot.material.name if slot.material else None for slot in made.material_slots] for made in whole if made.type == 'MESH'}, 'fresh': []}


def solid(colour):
    """A small picture all of one colour, for a look to show in the texture view."""
    name = 'player-solid-%s' % colour
    found = bpy.data.images.get(name)
    if found is None:
        found = bpy.data.images.new(name, 4, 4, alpha=False)
        found.pixels.foreach_set([*(int(colour[k:k + 2], 16) / 255 for k in (1, 3, 5)), 1.0] * 16)
    return found


def off(one):
    """A second left out of the picture."""
    for made in one['all']:
        made.hide_render = True


def put(one, at, turn):
    """A second set at its place on the stage, turned from facing the house. Her rig and
    what is bound to it move as one."""
    shift = Matrix.Translation((*at, 0.0)) @ Matrix.Rotation(math.radians(turn), 4, 'Z')
    for made, home in one['loose']:
        made.matrix_world = shift @ home


def faced(one, person, source, instead, paint=None):
    """A second wearing a phigal: her face's shape and her hair's, her own parts shown, her
    own colours and her make-up on fresh looks (the first's are shared with the singer).
    `paint`: another picture of her make-up than her own (a doll's porcelain)."""
    face = {part['key'] for part in source['part'] if part['file'] == 'face' or part['folder'] == 'hair'}
    make.worn(person, {key: thing for key, thing in one['thing'].items() if key in face})
    show = picture.shown(person, source) - instead
    paint = bpy.data.images.load(str(paint or source['work'] / 'makeup' / ('%s.png' % person['key'])), check_existing=True)
    made = {}
    for key, thing in one['thing'].items():
        thing.hide_render = key not in show
        for index, name in enumerate(one['look'].get(thing.name, [])):
            first = bpy.data.materials.get(name) if name else None
            if first is None:
                continue
            own = person['colour'].get(table.look_name(name, source['look']))
            painted = first.node_tree is not None and PAINT in first.node_tree.nodes
            if name not in made and (own or painted):
                made[name] = first.copy()
                if own:
                    made[name].diffuse_color = (*usd.hexed(own), 1.0)
                    # brush.py gives every look but the skin's a small picture of its colour to
                    # show in the texture view: the first character's colour. Hers is put there.
                    if SOLID in made[name].node_tree.nodes:
                        made[name].node_tree.nodes[SOLID].image = solid(own)
                if painted:
                    made[name].node_tree.nodes[PAINT].image = paint
            thing.material_slots[index].material = made.get(name, first)  # the slot itself: some looks hang on the thing, not its mesh
    return list(made.values())


def cast(one, person, source, instead, colour, bare, paint=None):
    """A second cast as a player: the phigal who plays her worn, and the singer's look on her
    in the player's own colours (look to colour), what the player goes without left off."""
    for fresh in one['fresh']:
        bpy.data.materials.remove(fresh)
    off(one)
    one['fresh'] = faced(one, person, source, instead, paint)
    for worn, slot, look in one['part']:
        one['fresh'].append(singer.worn_in(worn, slot, look, colour[look]))
        # A garment's own colour says whether it is worn (singer.toned); a shoe always is.
        worn.hide_render = (worn.hide_render and slot is not None) or look in bare
