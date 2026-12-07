"""The brooches of `data/character/pin.tsv`: parts as lobe.py makes them, pinned at a place
on the chest (so far from the middle, so far under the neck's foot) and lying down whatever
the character shows there, as a necklace's pendant does (rope.py reads the body's front).
Made for the character as it stands."""
import sys
from pathlib import Path

from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lobe
import rope
import strand
import table
from lobe_shape import Made


def designs():
    """The table's brooches: name to its collection and where each of its pieces is pinned
    (across, down, parts)."""
    rows = table.rows('pin')
    return {name: {'family': family, 'piece': [(float(across), float(down), parts) for which, across, down, parts in table.of(rows, 'piece') if which == name]}
            for name, family in table.of(rows, 'pin')}


def made(design, trees, rig, metal, glass):
    """A brooch made for the character as it stands."""
    measure = dict(table.of(table.rows('rope'), 'measure'))
    foot = rig.matrix_world @ rig.pose.bones[measure['neck']].head
    low = max(down for _, down, _ in design['piece'])
    front = rope.Front(trees, foot.z + float(measure['above']), foot.z - low - float(measure['below']), foot.y)
    out = Made(metal)
    for across, down, parts in design['piece']:
        rope.hung(out, front, glass, Vector((across, 0.0, foot.z - down)), parts)
    return out


def worn():
    """The brooch each character wears (data/character/match.tsv), where it wears one."""
    return {row[0]: name for row in table.of(table.rows('match'), 'match') for name in row[1:] if name.startswith('pin-')}


def worn_on(scene, name, things, rig, material, glass):
    """A brooch on the character as it stands: the thing in the scene (made anew)."""
    design = designs()[name]
    return strand.meshed(scene, name, made(design, strand.surfaces(things), rig, lobe.metals().get(design['family'], 'silver'), glass), material)
