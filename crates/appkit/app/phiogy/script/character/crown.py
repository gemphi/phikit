"""The tiaras of `data/character/crown.tsv`: a band of beads over the top of the head from
above one ear to above the other, and peaks standing on it (parts as lobe.py makes them,
stood on their heads). The band lies on whatever the head shows there - hair or skin - in a
plane through the head's middle, leant forward as the table says. Made for the character as
it stands."""
import math
import sys
from pathlib import Path

from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lobe
import strand
import table
from lobe_shape import Made

REACH = 0.3  # metres: from how far off the head's middle its top is looked for
STEP = 96    # the pieces the band is walked in


def designs():
    """The table's tiaras: name to its collection, its band's beads, and its peaks (how many,
    over what share of the band, their parts - `|` between ones taken turn about)."""
    rows = table.rows('crown')
    return {name: {'family': family, 'band': next(pattern.split() for which, pattern in table.of(rows, 'band') if which == name),
                   'peak': [(int(count), float(share), [one.strip() for one in parts.split('|')]) for which, count, share, parts in table.of(rows, 'peak') if which == name]}
            for name, family in table.of(rows, 'crown')}


def made(design, trees, rig, metal, glass):
    """A tiara made for the character as it stands."""
    measure = dict(table.of(table.rows('crown'), 'measure'))
    bone = rig.pose.bones[measure['head']]
    middle = rig.matrix_world @ bone.head.lerp(bone.tail, float(measure['middle']))
    lean, foot = math.radians(float(measure['lean'])), math.radians(float(measure['foot']))
    up, face = Vector((0, -math.sin(lean), math.cos(lean))), Vector((0, -math.cos(lean), -math.sin(lean)))
    off = lambda a: Vector((math.cos(a), 0, 0)) + up * math.sin(a)
    path = []
    for k in range(STEP + 1):
        a = foot + (math.pi - 2 * foot) * k / STEP
        far = strand.met(trees, middle + off(a) * REACH, -off(a), REACH)
        path.append(middle + off(a) * (REACH - far if far is not None else 0.0))
    out = Made(metal)
    strand.strung(out, path, lambda p: (p - middle).normalized(), design['band'], closed=False)
    along = strand.measured(path, False)
    high = max(strand.bead(metal, word)[2] for word in design['band'])
    for count, share, parts in design['peak']:
        for k in range(count):
            at, _ = strand.spot(path, along, along[-1] * (0.5 + share * ((k + 0.5) / count - 0.5)))
            stand = ((at - middle).normalized() * 0.5 + Vector((0, 0, 1))).normalized()
            part, top = Made(metal), Vector((0.0, 0.0, 0.0))
            for word in parts[k % len(parts)].split():
                top.z = lobe.part(part, top, glass, *word.split(':'))
            strand.placed(out, part, at + (at - middle).normalized() * high * 0.5 + stand * high * 0.4, face, face.cross(stand))
    return out


def worn():
    """The tiara each character wears (data/character/match.tsv), where it wears one."""
    return {row[0]: name for row in table.of(table.rows('match'), 'match') for name in row[1:] if name.startswith('crown-')}


def on():
    """The parts of a character a tiara lies on, where the character shows them."""
    return table.one(table.rows('crown'), 'on')


def worn_on(scene, name, things, rig, material, glass):
    """A tiara on the character as it stands: the thing in the scene (made anew)."""
    design = designs()[name]
    return strand.meshed(scene, name, made(design, strand.surfaces(things), rig, lobe.metals().get(design['family'], 'silver'), glass), material)
