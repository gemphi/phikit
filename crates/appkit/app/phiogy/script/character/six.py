"""The things of the 6 (data/character/six.tsv): beside the 6 seats of comfy.py, what a shop or
a show needs with them, every one drawn on the face's own 6 as the seats are. The client, 6
December 2026: "you can create tables like this 6 and wine glass and the mannequin stands all
by 6 letter and all the displays one on top of the other and put heels and all on 45 degrees".

    table     a 6 at each side as the seat has them, and the 6's ARM carried across from one
              to the other: that is the top; the bowls are its feet
    glass     the 6 turned on its head and turned about its upright: its arm is the foot, its
              gap the stem, its bowl - open where its loop's sides begin to curve - the cup
    stand     the 6 lying on the ground: the mannequin stands in its bowl, on the loop's cushion
    display   small tables one on top of the other, a shoe of the item place on every level,
              turned as the table's `turn` says

    python -I six.py      all of them made in every colourway of comfy.tsv, kept and pictured

Kept as a scene file in the work folder's prop place (`six/six.blend`, a collection a thing
and colourway, hung on a pivot as comfy.py's pieces are), each pictured alone beside it, all
of them on `six.jpg` among the sheets."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comfy
import table


def told():
    """The table: each kind's rows (name, then its measures), the shoes of each display, the turn."""
    rows = table.rows('six')
    measured = lambda kind: [(name, *(float(cell) for cell in cells)) for name, *cells in table.of(rows, kind)]
    return {'table': measured('table'), 'glass': measured('glass'), 'stand': measured('stand'), 'display': measured('display'),
            'shoe': {name: cells for name, *cells in table.of(rows, 'shoe')}, 'turn': float(table.one(rows, 'turn')[0]), 'sheet': int(table.one(rows, 'sheet')[0])}


def rounded(six, foot, tall, panel, known):
    """How far a thing's edges are rounded: the seat's share of the 6's stroke, and never more
    than its sides are thick enough for."""
    return min(known['side'][2], (comfy.box(six[1])[2] - foot) * tall * known['loop'][3], panel * known['frame'][1])


def tabled(group, name, way, tall, wide, panel, known, foot=0.0):
    """A table on the height `foot`: the face's 6 at each side, `wide` between them, and its
    arm - everything of it over the top of its gap - carried across them both: the top."""
    face, tone, _ = comfy.tones(name, way, known)
    six, low, _, gap = comfy.sixth(face, known)
    soft = rounded(six, low, tall, panel, known)
    comfy.sides(group, name, six, tall, panel, wide, tone[2], soft, foot)
    comfy.across(group, '%s-top' % name, comfy.below(six[0], gap, True), tall, wide + 2 * panel, 0.0, tone[2], soft, foot)


def goblet(group, name, way, high, known):
    """A glass `high`: the face's 6 turned on its head and turned about its upright. From the
    foot up: its arm as the foot (as thick as the arm, as wide as the cup), its gap as the
    stem (as thick as the arm), and its bowl as the cup - the bowl's outer side up to where
    its loop's sides begin to curve, then the loop's own side down inside."""
    import bpy
    import prop
    face, tone, _ = comfy.tones(name, way, known)
    six, foot, seat, gap = comfy.sixth(face, known)
    body, loop = six[0], six[1]
    cx, cz = comfy.box(loop)[4]
    rim = max(z for x, z in loop if comfy.box(loop)[1] - x < known['near'][0])   # where the loop's side ends its straight
    arm, stem, thin = -gap, gap - seat, -gap / 2
    pin = thin * known['near'][1]                                # at its upright the turned outline ends on a pin's width, not on a point (a point shades as a star)
    wall = lambda run, turn: sorted(((x - cx, z) for x, z in run if x >= cx and z <= rim), key=lambda p: turn * math.atan2(p[1] - cz, p[0]))
    outer = [p for p in wall(body, 1) if p[0] >= thin]
    cup = outer + [(outer[-1][0], rim), (comfy.box(loop)[1] - cx, rim)] + wall(loop, -1) + [(pin, comfy.box(loop)[2])]
    outline = [(pin, 0.0), (comfy.box(body)[1] - cx, 0.0), (comfy.box(body)[1] - cx, arm / 2), (thin, arm), (thin, arm + stem)]
    outline += [(out, arm + stem + up - foot) for out, up in cup]
    scale = high / (arm + stem + rim - foot)
    outline = comfy.spaced(outline, known['near'][1])               # no place twice: a ring of no height shades black
    points, faces = prop.turned([(out * scale, up * scale) for out, up in outline], 1.0)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(p) for p in points], [], faces)
    mesh.materials.append(comfy.toned('%s-%s-glass' % (name, way), tone[1], tuple(known['cloth'])))
    mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))
    comfy.set_in(group, bpy.data.objects.new(name, mesh), (0.0, 0.0, 0.0)).modifiers.new('edge', 'EDGE_SPLIT')   # its rim and its foot's edge stay edges


def podium(group, name, way, long, rim, known):
    """A stand a mannequin stands on: the face's 6 lying on the ground, `long`, `rim` thick,
    its loop filled with a cushion (comfy.lying): she stands in its bowl."""
    face, tone, _ = comfy.tones(name, way, known)
    comfy.lying(group, name, comfy.letter(face, '6'), long, (0.0, 0.0), 0, 0.0, rim, rim * known['cushion'][2], known, tone)


def shod(group, item, at, turn):
    """An item of the item place (kind/name: its own file there) brought in as it is, its looks
    showing their own colours in the plain view (pluck.coloured), and stood with the middle
    of its sole at a place, turned about the upright (degrees)."""
    import bpy
    import pluck
    from mathutils import Euler, Vector
    with bpy.data.libraries.load(str(table.source()['work'] / 'item' / ('%s.blend' % item)), link=False) as (theirs, mine):
        mine.objects = list(theirs.objects)
    things = [thing for thing in mine.objects if thing is not None]
    root = bpy.data.objects.new('six-item-%s' % item.replace('/', '-'), None)
    for thing in [root, *things]:
        group.objects.link(thing)
    for thing in things:
        if thing.parent is None:
            thing.parent = root
    pluck.coloured([thing for thing in things if thing.type == 'MESH'])
    bpy.context.view_layer.update()
    corners = [thing.matrix_world @ Vector(corner) for thing in things if thing.type == 'MESH' for corner in thing.bound_box]
    least, most = (Vector(tuple(pick(c[k] for c in corners) for k in range(3))) for pick in (min, max))
    spin = Euler((0.0, 0.0, math.radians(turn)))
    root.rotation_euler = spin
    root.location = Vector(at) - spin.to_matrix() @ Vector(((least.x + most.x) / 2, (least.y + most.y) / 2, least.z))


def stacked(group, name, way, tall, wide, panel, count, shoes, turn, known):
    """Displays one on top of the other: `count` tables, each standing on the top of the one
    under it, and a shoe on every level - on the ground under the first, on each top, on the
    last top - at the middle of the top's depth, turned."""
    face, _, _ = comfy.tones(name, way, known)
    six, _, _, gap = comfy.sixth(face, known)
    top = comfy.box(comfy.below(six[0], gap, True))
    for k in range(int(count)):
        tabled(group, '%s-%d' % (name, k), way, tall, wide, panel, known, k * tall)
    for k, item in enumerate(shoes[:int(count) + 1]):
        shod(group, item, (0.0, -(top[0] + top[1]) / 2 * tall, k * tall), turn)


def made(way, mine, known):
    """Every thing of the table in a colourway: a collection each, named after the thing and the colourway."""
    import bpy
    out = []
    builds = [('table', lambda group, name, cells: tabled(group, name, way, *cells, known)), ('glass', lambda group, name, cells: goblet(group, name, way, *cells, known)),
              ('stand', lambda group, name, cells: podium(group, name, way, *cells, known)), ('display', lambda group, name, cells: stacked(group, name, way, *cells, mine['shoe'][name], mine['turn'], known))]
    for kind, build in builds:
        for name, *cells in mine[kind]:
            group = bpy.data.collections.new('%s-%s' % (name, way))
            build(group, name, cells)
            out.append(group)
    return out


def run():
    import bpy
    import place
    mine, known = told(), comfy.told()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    groups = [group for way in known['way'] for group in made(way, mine, known)]
    for group in groups:
        scene.collection.children.link(group)
        pivot = bpy.data.objects.new('comfy-pivot-%s' % group.name, None)   # hung as comfy.py's pieces are: a view turns it where it stands
        group.objects.link(pivot)
        for thing in group.objects:
            if thing is not pivot and thing.parent is None:
                thing.parent = pivot
    kept = place.of('prop', 'six', 'six.blend')
    kept.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(kept))
    eye = comfy.studio(scene, known['picture'][7])
    out = place.of('sheet', 'six.jpg')
    comfy.boarded(comfy.alone(scene, eye, groups, 'six', known['piece']), mine['sheet'], out)
    print('six: %d things kept in %s; pictured on %s' % (len(groups), kept, out), flush=True)


if __name__ == '__main__':
    run()
