"""How she meets the banquette (data/character/banquette.tsv): every point of her skin and of
what she wears, as she stands in a move, against the set's own shapes worked out from its
table - the seat's rounded section and the planter's, turned round the couch's middle, and the
floor - mesh by mesh: the points sunk into each (how many, how deep the deepest, where), and the
nearest gap over the seat (she floats if it is wide). Nothing is drawn; a check the scene
prints beside each picture."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import banquette
import table

SINK = 0.005   # metres: deeper than this into a surface is sunk


def shapes():
    """The seat's section and the planter's, rounded as the couch is built."""
    told = table.rows('banquette')
    return [banquette.softened(banquette.points(table.one(told, part))) for part in ('seat', 'planter')]


def top(section, reach):
    """How high a turned section's top is at each reach (numpy): the highest of its edges over
    that reach, else nothing (0)."""
    import numpy
    high = numpy.zeros_like(reach)
    for (r0, z0), (r1, z1) in zip(section, section[1:] + section[:1]):
        if r0 == r1:
            continue
        inside = (reach >= min(r0, r1)) & (reach <= max(r0, r1))
        high = numpy.where(inside, numpy.maximum(high, z0 + (z1 - z0) * (reach - r0) / (r1 - r0)), high)
    return high


def wall(section, height):
    """How far out a turned section reaches at each height (numpy): its widest edge there."""
    import numpy
    far = numpy.zeros_like(height)
    for (r0, z0), (r1, z1) in zip(section, section[1:] + section[:1]):
        if z0 == z1:
            continue
        inside = (height >= min(z0, z1)) & (height <= max(z0, z1))
        far = numpy.where(inside, numpy.maximum(far, r0 + (r1 - r0) * (height - z0) / (z1 - z0)), far)
    return far


def met(scene, rig, middle):
    """Her points against the set whose middle stands at `middle` (world x y, its floor's
    height z): a line saying what sank where, and the nearest gap over the seat."""
    import bpy
    import numpy
    seat, drum = shapes()
    reach = numpy.array([r for r, _ in seat])
    graph = bpy.context.evaluated_depsgraph_get()
    said, gap = [], 9.0
    for made in scene.objects:
        if made.type != 'MESH' or made.hide_render or rig not in (made.parent, made.find_armature()):
            continue
        mesh = made.evaluated_get(graph).to_mesh()
        at = numpy.empty(len(mesh.vertices) * 3)
        mesh.vertices.foreach_get('co', at)
        made.evaluated_get(graph).to_mesh_clear()
        world = numpy.array(made.matrix_world)
        at = at.reshape(-1, 3) @ world[:3, :3].T + world[:3, 3] - numpy.array(middle)
        r = numpy.hypot(at[:, 0], at[:, 1])
        over = top(seat, r)
        on = (r >= reach.min()) & (r <= reach.max())
        into = {'floor': -at[:, 2], 'seat': numpy.where(on, over - at[:, 2], 0.0),
                'planter': numpy.maximum(0.0, numpy.where(at[:, 2] > drum[0][1], wall(drum, at[:, 2]) - r, 0.0))}
        for what, deep in into.items():
            k = int(deep.argmax()) if len(deep) else 0
            if len(deep) and deep[k] > SINK:
                said.append('%s in the %s %d pts, %.3f deep at r%.2f z%.2f' % (made.name, what, int((deep > SINK).sum()), deep[k], r[k], at[k, 2]))
        clear = (at[:, 2] - over)[on & (at[:, 2] - over > -SINK)]
        gap = min(gap, float(clear.min()) if len(clear) else 9.0)
    return '%s; nearest gap over the seat %.3f' % ('; '.join(said) or 'nothing sunk', gap)


def palmed(rig, move, rows, couch, way):
    """Her hands laid on the seat (`palm` rows of the move: the side; how far from the couch's
    middle; how far along the seat from where she is, degrees, toward her left; how high over
    the cushion's top there; which way the elbow bends, in her space): each arm brought there
    (reach.py), written into the move. `couch`: the couch's own place in the world; `way`: where
    round it she is. How far short each hand stays."""
    import math
    import numpy
    import reach
    from mathutils import Vector
    seat, _ = shapes()
    short = []
    for side, out, along, over, *pole in rows:
        out, turn = float(out), math.radians(way + float(along))
        high = float(top(seat, numpy.array([out]))[0]) + float(over)
        mark = couch @ Vector((out * math.sin(turn), -out * math.cos(turn), high))
        aims, gap = reach.reached(rig, reach.ARM['her'], side, mark, [float(v) for v in pole])
        reach.aimed(move, reach.ARM['her'], side, aims)
        short.append('%s %.0f mm' % (side, gap * 1000))
    return short
