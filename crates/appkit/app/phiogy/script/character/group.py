"""A group of cast figures (data/character/group.tsv), as the client's gilt clock has its two
ladies (6 December 2026: "the statues ... like the golden one, this is very important, the one
with ladies"; reference/statue-gilt-clock.jpg): one sits, one leans over her from behind.

A figure is cast once: a girl of the troupe (troupe.tsv: her person, towel and shoe) dressed,
struck in the figure's move - the rig's own limits armed again after the strike (pose_guard.py)
- and everything drawn of her, less what a statue goes bare of, taken as it stands into still
meshes, kept in a file of its own with what was measured of her beside it. A group is then set
up from its cast figures without the character file: each stood at its place, the seated one's
seat (a piece of comfy.py) stood under her, the figures poured in each of the troupe's pours and
pictured from the table's views. Arranging a group costs no dressing.

    python -I group.py cast figure     one figure cast and kept (the prop place's group/<figure>.blend, .tsv)
    python -I group.py name            a group set up, poured and pictured (the sheet group-<name>.jpg)

One figure a run: the character file is opened fresh and never saved."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import place
import table
import troupe


def told():
    """The table: each figure's girl, move table and move; each group's seated figure, seat,
    how far the seat stands to her left and how far she sinks in it; where each figure of a
    group stands; the views; the picture's pixels and how much of it the group fills."""
    rows = table.rows('group')
    return {'figure': {name: (girl, where, move) for name, girl, where, move in table.of(rows, 'figure')},
            'group': {name: (seated, piece, float(aside), float(sink)) for name, seated, piece, aside, sink in table.of(rows, 'group')},
            'stand': {name: [(figure, float(x), float(y), float(turn)) for group, figure, x, y, turn in table.of(rows, 'stand') if group == name] for name, *_ in table.of(rows, 'group')},
            'view': [(name, float(x), float(y), float(z)) for name, x, y, z in table.of(rows, 'view')], 'picture': [float(cell) for cell in table.one(rows, 'picture')]}


def kept(figure):
    """Where a cast figure is kept: its file, and what was measured of it beside the file."""
    return place.of('prop', 'group', '%s.blend' % figure), place.of('prop', 'group', '%s.tsv' % figure)


def still(scene, name):
    """Everything drawn in a scene taken as it stands into still meshes, where it stands, in
    one collection: no rig, no looks. The collection."""
    import bpy
    graph = bpy.context.evaluated_depsgraph_get()
    group = bpy.data.collections.new(name)
    for thing in scene.objects:
        if thing.type == 'MESH' and not thing.hide_render:
            mesh = bpy.data.meshes.new_from_object(thing.evaluated_get(graph), preserve_all_data_layers=False, depsgraph=graph)
            mesh.transform(thing.matrix_world)
            mesh.materials.clear()
            group.objects.link(bpy.data.objects.new('%s-%s' % (name, thing.name), mesh))
    return group


def cast(figure):
    """A figure cast: its girl dressed as the troupe dresses her, struck in its move, the rig's
    limits armed again, the looks a statue goes bare of left out; everything drawn of her kept
    as still meshes in the figure's file, and beside it her hips' middle, the underside of her
    seat and the ground her soles stand on (a seat is stood under her by them)."""
    import bpy
    import act
    import guard
    import heel
    import pose_guard
    import singer
    import vogue
    import wear
    mine, known = told(), troupe.told()
    girl, where, move = mine['figure'][figure]
    look, way = known['look'], known['girl'][girl][1]
    troupe.person(girl, known)
    issues = guard.stopped(look, where, [move])
    if issues:
        sys.exit('group: %s is not cast, the safeguards stop it:%s  %s' % (figure, chr(10), (chr(10) + '  ').join(issues)))
    wear.dressed(look), wear.held_none(where, [move]), vogue.cut_to_outline(look), vogue.arms_own(look, vogue.touches(where), {'move': move})
    ready = singer.readied()
    scene, rig = ready['scene'], ready['rig']
    print('group: %d of her things mirrored before they bend, not after' % troupe.hair_bound([thing for thing in scene.objects if not thing.hide_render]), flush=True)
    ground = singer.grounded(scene, rig, ready['shoe'])
    tone = singer.tones()[way]
    for made, slot, worn in ready['parts']:
        singer.worn_in(made, slot, worn, tone[worn])
        made.hide_render = made.hide_render or worn in known['bare']
    struck = act.moves(where)[move]
    act.struck(rig, struck, heel.TURN[ready['shoe']])
    singer.miked(ready['parts'], struck)
    print('group: %d of the rig\'s own limits armed again after the strike' % pose_guard.armed(rig), flush=True)
    bpy.context.view_layer.update()
    hip, under, _ = vogue.perched(rig, ready['thing']['body'])
    made = still(scene, 'figure-%s' % figure)
    file, measure = kept(figure)
    file.parent.mkdir(parents=True, exist_ok=True)
    text = chr(10).join(chr(9).join([word, *('%.4f' % cell for cell in cells)]) for word, cells in (('hip', tuple(hip)), ('under', (under,)), ('ground', (ground,)))) + chr(10)
    bpy.data.libraries.write(str(file), {made}, fake_user=True)
    measure.write_text(text, encoding='utf-8')
    print('group: %s cast - %s as %s in %s, %d parts; %s' % (figure, girl, move, way, len(made.objects), file), flush=True)


def brought(scene, figure, at, turn):
    """A cast figure brought into a scene from its file and stood at a place (x, y), turned
    about the upright (degrees), its soles' ground on the scene's: its things, and its
    measures as they are there - her hips' middle and the underside of her seat."""
    import bpy
    from mathutils import Euler, Vector
    file, measure = kept(figure)
    read = {word: [float(cell) for cell in cells] for word, *cells in (line.split(chr(9)) for line in measure.read_text(encoding='utf-8').splitlines())}
    with bpy.data.libraries.load(str(file), link=False) as (theirs, own):
        own.collections = list(theirs.collections)
    root = bpy.data.objects.new('group-%s' % figure, None)
    scene.collection.objects.link(root)
    things = list(own.collections[0].all_objects)
    for thing in things:
        scene.collection.objects.link(thing)
        thing.parent = root
    spin = Euler((0.0, 0.0, math.radians(turn)))
    root.rotation_euler, root.location = spin, Vector((at[0], at[1], -read['ground'][0]))
    return things, root.location + spin.to_matrix() @ Vector(read['hip']), read['under'][0] - read['ground'][0]


def run(name):
    """A group set up from its cast figures, its seat stood under the seated one, and pictured
    in each pour from each view: a row a pour on the group's sheet."""
    import bpy
    import comfy
    import usd
    import vogue
    from mathutils import Vector
    from PIL import Image
    mine, known = told(), troupe.told()
    seated, piece, aside, sink = mine['group'][name]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    figures, seat = [], None
    for figure, x, y, turn in mine['stand'][name]:
        things, hip, under = brought(scene, figure, (x, y), turn)
        figures += things
        if figure == seated:
            _, where, move = mine['figure'][figure]
            base, size = comfy.under_her(scene, piece, hip, under, vogue.seats(where)[move][2], aside, 0.0, sink)
            seat = base
            print('group: %s sits on %s, made %.3f of its kept size' % (figure, piece, size), flush=True)
    bpy.context.view_layer.update()
    across, down, fill = mine['picture']
    eye = comfy.studio(scene, comfy.told()['picture'][7])
    scene.render.resolution_x, scene.render.resolution_y = int(across), int(down)
    corners = [thing.matrix_world @ Vector(corner) for thing in figures + [thing for thing in seat or [] if thing.type in ('MESH', 'CURVE')] for corner in thing.bound_box]
    least, most = (Vector(tuple(pick(c[k] for c in corners) for k in range(3))) for pick in (min, max))
    middle = (least + most) / 2
    eye.data.ortho_scale = max((most - least).length * across / down, most.z - least.z) * fill
    lines = []
    for pour, colour, metal, rough in known['pour']:
        cast_in = comfy.toned('group-%s' % pour, usd.hexed(colour), (metal, rough))
        for thing in figures:
            thing.data.materials.clear()
            thing.data.materials.append(cast_in)
        line = []
        for view, x, y, z in mine['view']:
            eye.location = middle + Vector((x, y, z)).normalized() * 30
            eye.rotation_euler = (middle - eye.location).to_track_quat('-Z', 'Y').to_euler()
            path = place.of('prop', 'group', '%s-%s-%s.jpg' % (name, pour, view))
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            line.append(Image.open(path).convert('RGB'))
        lines.append(line)
    sheet = Image.new('RGB', (int(across) * len(lines[0]), int(down) * len(lines)))
    for k, line in enumerate(lines):
        for j, one in enumerate(line):
            sheet.paste(one, (j * int(across), k * int(down)))
    out = place.of('sheet', 'group-%s.jpg' % name)
    sheet.save(out, quality=90)
    print('group: %s pictured on %s' % (name, out), flush=True)


if __name__ == '__main__':
    cast(sys.argv[2]) if sys.argv[1] == 'cast' else run(sys.argv[1])
