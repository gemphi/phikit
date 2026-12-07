"""The cuffs and bracelets of `data/character/cuff.tsv`: each a stack of bands up the forearm
from the wrist, a band a ring of beads (strand.py's kinds), a smooth bangle, or a plate in
one of the house's shapes standing on the arm's front. A band follows the arm's own girth
where it sits (the rig says where the wrist is and which way the forearm runs). Made for the
character as it stands, so after the rig is posed."""
import math
import sys
from pathlib import Path

from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lobe
import strand
import table
from lobe_shape import Made, cut, tube

REACH = 0.15  # metres: from how far off the arm's middle its skin is looked for
STEP = 72     # the pieces a band's round of the arm is walked in
SIDE = {'left': ('L',), 'right': ('R',), 'both': ('L', 'R')}


def designs():
    """The table's cuffs: name to its collection, the wrists it is worn on, and its bands
    from the wrist up."""
    return {name: {'family': family, 'side': SIDE[side], 'band': bands.split()} for name, family, side, bands in table.of(table.rows('cuff'), 'cuff')}


def round_of(trees, middle, axis, slack):
    """The arm's girth at a point of its middle line: a closed path on its skin (`slack`
    off it)."""
    aside = axis.orthogonal().normalized()
    other = axis.cross(aside)
    path = []
    for k in range(STEP):
        way = aside * math.cos(2 * math.pi * k / STEP) + other * math.sin(2 * math.pi * k / STEP)
        far = strand.met(trees, middle + way * REACH, -way, REACH)
        path.append(middle + way * (REACH - far + slack if far is not None else slack))
    return path


def band(out, trees, wrist, axis, up, word):
    """One band at so far up the forearm; how high it stands along the arm."""
    kind, look, *rest = word.split(':')
    off = lambda p, middle: (p - middle - axis * (p - middle).dot(axis)).normalized()
    match kind:
        case 'bangle':
            radius = float(rest[0])
            middle = wrist + axis * (up + radius)
            tube(out, round_of(trees, middle, axis, radius), radius, look, sides=10)
            return 2 * radius
        case 'charm':  # a house shape (rest[1]), so tall (rest[0]), on a thin band, to the front
            tall = float(rest[0])
            middle = wrist + axis * (up + tall / 2)
            path = round_of(trees, middle, axis, 0.0)
            tube(out, [p + off(p, middle) * tall * 0.05 for p in path], tall * 0.05, out.metal, sides=8)
            at = min(path, key=lambda p: off(p, middle).y)
            part = Made(out.metal)
            cut(part, Vector((0.0, -tall * 0.14, tall / 2)), rest[1], tall, look)
            strand.placed(out, part, at, off(at, middle), axis.cross(off(at, middle)))
            return tall
    high = strand.bead(out.metal, word)[2]
    middle = wrist + axis * (up + high / 2)
    strand.strung(out, round_of(trees, middle, axis, 0.0), lambda p: off(p, middle), [word])
    return high


def made(design, trees, rig, metal):
    """A cuff made for the character as it stands, on each wrist it is worn on."""
    measure = dict(table.of(table.rows('cuff'), 'measure'))
    out = Made(metal)
    for side in design['side']:
        wrist = rig.matrix_world @ rig.pose.bones['%s.%s' % (measure['hand'], side)].head
        axis = (rig.matrix_world @ rig.pose.bones['%s.%s' % (measure['forearm'], side)].head - wrist).normalized()
        up = float(measure['rise'])
        for word in design['band']:
            up += band(out, trees, wrist, axis, up, word) + float(measure['between'])
    return out


def worn_on(scene, name, things, rig, material):
    """A cuff on the character as it stands: the thing in the scene (made anew)."""
    design = designs()[name]
    return strand.meshed(scene, name, made(design, strand.surfaces(things), rig, lobe.metals().get(design['family'], 'silver')), material)


def worn():
    """The cuff each character wears (data/character/match.tsv)."""
    return {row[0]: next(name for name in row[1:] if name.startswith('cuff-')) for row in table.of(table.rows('match'), 'match') if any(name.startswith('cuff-') for name in row[1:])}


def on():
    """The parts of a character a cuff lies on."""
    return table.one(table.rows('cuff'), 'on')
