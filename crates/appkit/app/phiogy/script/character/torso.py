"""A body's trunk read off its own skin, and the way from one body's trunk to another's.

Two rigs split a trunk into spine bones wherever their makers chose (one of ours is 1.8 times
the mannequin's, the next 0.7), so cloth on the trunk cannot go bone by bone from one body to
the other: a waist would stretch and a hip squash. It goes by the body instead:
  up and down   by the heights both bodies have - crotch, widest hip, narrowest waist, fullest
                bust, shoulder joint, foot of the neck - evenly between each pair;
  round about   by the skin's own outline at that height: a point as far outside our skin as it
                stood outside the mannequin's, the same way round from the body's middle. Cloth
                that stands off the body keeps its distance, so what it is shaped like - a
                pleat, a flare, a tier - is kept.
Both bodies are read at rest, arms out."""
import math

from mathutils import Vector

STEP = 0.005  # metres: how finely heights are looked through
FAR = 2.0     # metres: where a ray toward a body starts from
ARM = 0.12    # metres: how far under the shoulder joints the arms' own flesh ends


class Form:
    """A body at rest: its skin's tree, and its rig for the two heights a rig knows."""

    def __init__(self, tree, rig, reach):
        self.tree, self.reach = tree, reach
        bones = rig.data.bones
        self.shoulder, self.neck = bones['DEF-upper_arm.L'].head_local.z, bones['DEF-spine.004'].head_local.z
        self.leg = bones['DEF-thigh.L'].length + bones['DEF-thigh.L.001'].length + bones['DEF-shin.L'].length + bones['DEF-shin.L.001'].length
        self.head = sum(bones[name].length for name in ('DEF-spine.004', 'DEF-spine.005', 'DEF-spine.006'))
        under = [hit.z for hit in (self._cast(Vector((0.0, y / 100, 0.2)), Vector((0, 0, 1))) for y in range(-25, 20)) if hit is not None and hit.z > 0.4]
        self.crotch = min(under)
        self._middle = {}
        heights = [self.crotch + STEP * k for k in range(1, int((self.shoulder - ARM - self.crotch) / STEP))]
        wide = {z: hit.x for z, hit in ((z, self._cast(Vector((FAR, self.middle(z), z)), Vector((-1, 0, 0)))) for z in heights) if hit is not None}
        self.waist = min((z for z in wide if z > self.crotch + 0.08), key=lambda z: wide[z])
        self.hip = max((z for z in wide if z < self.waist), key=lambda z: wide[z])
        chest = [self.waist + STEP * k for k in range(1, int((self.shoulder - self.waist) / STEP))]
        front = {z: [hit.y for hit in (self._cast(Vector((x, -FAR, z)), Vector((0, 1, 0))) for x in (0.05, 0.08, 0.11)) if hit is not None] for z in chest}  # a skin may have a gap a ray goes through
        self.bust = min((z for z in chest if front[z]), key=lambda z: min(front[z]))
        self.marks = [self.crotch, self.hip, self.waist, self.bust, self.shoulder, self.neck]
        if self.marks != sorted(self.marks):
            raise ValueError('torso: a body whose heights do not rise in order: %s' % ['%.3f' % z for z in self.marks])

    def _cast(self, start, way):
        return self.tree.ray_cast(start, way, 2 * FAR)[0]

    def middle(self, z):
        """The trunk's middle at a height, front to back (under the crotch: the crotch's)."""
        z = round(max(z, self.crotch + STEP) / STEP) * STEP
        if z not in self._middle:
            front, back = self._cast(Vector((0.0, -FAR, z)), Vector((0, 1, 0))), self._cast(Vector((0.0, FAR, z)), Vector((0, -1, 0)))
            self._middle[z] = (front.y + back.y) / 2 if front is not None and back is not None else (self._middle[max(self._middle)] if self._middle else 0.0)
        return self._middle[z]

    def out(self, z, way):
        """How far the skin is from the trunk's middle at a height, a way round (none within reach: None)."""
        return self.tree.ray_cast(Vector((0.0, self.middle(z), z)), way, self.reach)[3]


def risen(theirs, ours, z):
    """A height of the mannequin as a height of ours: evenly between the heights both have;
    under the crotch as the legs' lengths are to each other, over the neck's foot as the necks'."""
    a, b = theirs.marks, ours.marks
    if z <= a[0]:
        return b[0] - (a[0] - z) * ours.leg / theirs.leg
    if z >= a[-1]:
        return b[-1] + (z - a[-1]) * ours.head / theirs.head
    k = max(i for i in range(len(a) - 1) if a[i] <= z)
    return b[k] + (z - a[k]) * (b[k + 1] - b[k]) / (a[k + 1] - a[k])


def through(theirs, ours, p):
    """A point by the mannequin's trunk as a point by ours."""
    z = risen(theirs, ours, p.z)
    here, there = theirs.middle(p.z), ours.middle(z)
    off = Vector((p.x, p.y - here, 0.0))
    far = off.length
    if far < 1e-6:
        return Vector((0.0, there, z))
    way = off / far
    was, now = theirs.out(p.z, way), ours.out(z, way)
    if was is not None and now is not None:
        far = now + (far - was) if far >= was else far * now / was
    return Vector((way.x * far, there + way.y * far, z))


def said(form):
    return 'crotch %.3f, hip %.3f, waist %.3f, bust %.3f, shoulder %.3f, neck %.3f' % tuple(form.marks)
