"""An arm brought to a mark (the slow dance's hands on each other, the routine's hands on the
couch): its upper arm and forearm turned so the wrist reaches the mark, the elbow bending the
way it is told - two bones, worked out exactly - written into the move as its aims."""

# Each one's arm: the bones that carry the upper arm and the forearm (his rig has no controls:
# his own bones, the twist halves after them), and the ones a move aims.
ARM = {'her': (('upper_arm_fk.%s',), ('forearm_fk.%s',)),
       'him': (('DEF-upper_arm.%s', 'DEF-upper_arm.%s.001'), ('DEF-forearm.%s', 'DEF-forearm.%s.001'))}


def reached(rig, arm, side, mark, pole):
    """An arm's two aims (upper arm, forearm), in the rig's own space, that bring its wrist to a
    mark (world), its elbow bending toward the pole (the rig's space); how far short it stays."""
    import math as m
    from mathutils import Vector
    bones = rig.pose.bones
    upper, fore = ([bones[name % side] for name in names] for names in arm)
    into = rig.matrix_world.to_3x3().inverted()
    shoulder, goal = rig.matrix_world @ upper[0].head, Vector(mark)
    size = rig.matrix_world.to_scale().x  # a bone's length is in its rig's own measure
    one, two = sum(b.length for b in upper) * size, sum(b.length for b in fore) * size
    span = goal - shoulder
    far = min(span.length, (one + two) * 0.999)
    way = span.normalized()
    bend = (rig.matrix_world.to_3x3() @ Vector(pole)).normalized()
    bend = (bend - way * bend.dot(way)).normalized()
    along = (one * one - two * two + far * far) / (2 * far)
    elbow = shoulder + way * along + bend * m.sqrt(max(0.0, one * one - along * along))
    wrist = shoulder + way * far
    return [(into @ (elbow - shoulder)).normalized(), (into @ (wrist - elbow)).normalized()], span.length - far


def aimed(move, arm, side, aims):
    """A move with an arm's two aims set in it (in place)."""
    names = (arm[0][0] % side, arm[1][0] % side)
    move['aim'] = [cells for cells in move['aim'] if cells[0] not in names]
    move['aim'] += [[name, *('%.4f' % v for v in aim)] for name, aim in zip(names, aims)]
