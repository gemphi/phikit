"""The necklaces of `data/character/rope.tsv`: each one or more strands of beads round the
neck, hanging so far down the front, and what hangs from the longest (a pendant, a row of
stones, a fringe - parts as lobe.py makes them). A strand lies ON the character, every point
of it: round the back and sides of the neck it is cast onto whatever stands outermost there
(the neck's own line, the rig says where); down the front it hangs in a U on whatever the
character shows - skin, dress, jacket - and where the body draws back under the bust it
hangs free. Each bead then sits on that surface the way the surface faces. Made for the
character as it stands, so after the rig is posed."""
import math
import sys
from pathlib import Path

from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lobe
import strand
import table
from lobe_shape import Made, link

GRID = 0.004     # metres: how finely the front of the body is read for where a strand hangs free
HALF = 0.14      # metres: how far each side of the middle it is read
STEP = 96        # the pieces a strand's U down the front is walked in
BACK = 64        # the pieces of its round of the neck
REACH = 0.25     # metres: from how far off the neck's line the surface round it is looked for
OFF = 0.0004     # metres: the air between the body and what lies on it
FREE = 0.0008    # metres: how far in front of the body a strand must hang to be hanging free
EASE = 24        # the goes in which a strand's line is eased (its corners rounded) and laid on the surface again
LIFT = 0.03      # metres: from how far off the surface an eased point is laid on it again
AHEAD = Vector((0.0, -1.0, 0.0))  # which way the character faces


class Front:
    """The front of a body as a necklace meets it: for a place across (x) and up (z), how
    far forward (y) the frontmost of its surfaces stands and how it faces there - and never
    further back than it stood anywhere above, since what hangs past the bust hangs free."""

    def __init__(self, trees, top, low, back):
        self.trees, self.top, self.back, self.known = trees, top, back, {}
        self.cols, self.rows = int(2 * HALF / GRID) + 1, int((top - low) / GRID) + 1
        self.above = []  # for each place, the furthest forward the body stood anywhere above it
        for col in range(self.cols):
            column, least = [], back
            for row in range(self.rows):
                column.append(least)
                got = strand.hit(trees, Vector((-HALF + col * GRID, -1.0, top - row * GRID)), -AHEAD, 1.0 + back)
                least = min(least, got[0] - 1.0) if got else least
            self.above.append(column)

    def faced(self, x, z):
        """Where a strand is at a place: how far forward, how the surface under it faces
        (ahead, where it hangs free), and whether it hangs free."""
        key = (round(x, 4), round(z, 4))
        if key not in self.known:
            col = min(max(round((x + HALF) / GRID), 0), self.cols - 1)
            above = self.above[col][min(max(round((self.top - z) / GRID), 0), self.rows - 1)]
            got = strand.hit(self.trees, Vector((x, -1.0, z)), -AHEAD, 1.0 + self.back)
            free = got is None or above < got[0] - 1.0 - FREE
            self.known[key] = (above, AHEAD.copy(), True) if free else (got[0] - 1.0, got[1], False)
        return self.known[key]

    def at(self, x, z):
        return self.faced(x, z)[0]

    def clear(self, x, z):
        """The frontmost line at a place: how far forward (y) the body stood anywhere above it -
        where a strand hangs free, off her front. Used to lift a point off an undercut the body
        draws back from (`laid`, drape_out)."""
        col = min(max(round((x + HALF) / GRID), 0), self.cols - 1)
        return self.above[col][min(max(round((self.top - z) / GRID), 0), self.rows - 1)]


def designs():
    """The table's necklaces: name to its collection, its strands (how far down the front,
    its pattern of beads) and what hangs from the longest (how many, over what share of its
    front, their parts - `|` between the ones taken turn about)."""
    rows = table.rows('rope')
    return {name: {'family': family,
                   'strand': [(float(drop), pattern.split()) for which, drop, pattern in table.of(rows, 'strand') if which == name],
                   'hang': [(int(count), float(share), [one.strip() for one in parts.split('|')]) for which, count, share, parts in table.of(rows, 'hang') if which == name]}
            for name, family in table.of(rows, 'rope')}


def laid(trees, front, foot, tip, drop, lift, spread, drape_out=False):
    """A strand's line, on the character: its points, and how the surface faces under each.
    From beside the neck on one side it hangs in a U down the front to the other (the first
    STEP + 1 points); from there it goes round the back of the neck, cast onto whatever
    stands outermost round the neck's own line at the height it lies at. Then it is eased -
    its corners rounded - and laid on the surface again, a few goes."""
    line = (tip - foot).normalized()
    middle = foot + line * (lift / line.z)  # the neck's line at the height the strand lies at behind

    def round_the_neck(turn):
        way = Vector((math.sin(turn), -math.cos(turn), 0.0))
        got = strand.hit(trees, middle + way * REACH, -way, REACH)
        return (middle + way * (REACH - got[0]), got[1]) if got else (middle + way * 0.05, way)

    wide = round_the_neck(spread)[0].x
    path, facing, free = [], [], []
    for k in range(STEP + 1):
        t = -math.pi / 2 + math.pi * k / STEP
        x, z = wide * math.sin(t), middle.z - (middle.z - foot.z + drop) * math.cos(t)
        y, face, hangs = front.faced(x, z)
        path.append(Vector((x, y, z)))
        facing.append(face)
        free.append(hangs)
    for k in range(1, BACK):
        at, face = round_the_neck(spread + (math.tau - 2 * spread) * k / BACK)
        path.append(at)
        facing.append(face)
        free.append(False)
    count = len(path)
    for _ in range(EASE):
        eased = [(path[k - 1] + 2 * path[k] + path[(k + 1) % count]) / 4 for k in range(count)]
        for k in range(count):
            if free[k]:
                continue  # what hangs free keeps its place
            got = strand.hit(trees, eased[k] + facing[k] * LIFT, -facing[k], 2 * LIFT)
            path[k], facing[k] = (eased[k] + facing[k] * (LIFT - got[0]), got[1]) if got else (path[k], facing[k])
    # Down the front, the surface under a point may face back into the body - a collar or
    # under-cut the strand plunges across as it drops from the neck to where it hangs free (the
    # deep front of a bib or a long rope). Its bead, set back-on-that-surface, then faces into
    # her and its body sinks in. A front point may only lie on a surface that faces out; where
    # the laid surface faces back (facing . AHEAD < 0) the strand cannot drape on it, so the
    # bead is faced straight ahead instead, off her front, as it is where it hangs free. This
    # touches only such inward-faced front points; a point already faced out keeps its place
    # and facing exactly (the round of the neck, which faces back on purpose, is never a front
    # point and is left alone). Off by default (`drape_out`): a caller that needs the deeper
    # bibs/collars to seat clear of the body - the lizzy-chiz items stage - opts in, so the
    # show's own necklaces are laid exactly as before.
    if drape_out:
        for k in range(STEP + 1):
            if not free[k] and facing[k].dot(AHEAD) < 0.0:
                p = path[k]
                path[k] = Vector((p.x, min(p.y, front.clear(p.x, p.z)), p.z))
                facing[k] = AHEAD.copy()
    return [p + face * OFF for p, face in zip(path, facing)], facing


def hung(made, front, glass, at, parts):
    """Parts, as an earring's, hung from a point of a strand and lying down the body under it."""
    part, top = Made(made.metal), Vector((0.0, 0.0, 0.0))
    for word in parts.split():
        top.z = link(part, top)
        top.z = lobe.part(part, top, glass, *word.split(':'))
    back = max(v.y for v in part.verts)
    base = len(made.verts)
    made.verts.extend(Vector((at.x + v.x, front.at(at.x + v.x, at.z + v.z) - (back - v.y) - OFF, at.z + v.z)) for v in part.verts)
    made.faces.extend(tuple(base + i for i in face) for face in part.faces)
    made.look.extend(part.look)
    made.flat.extend(part.flat)


def made(design, trees, rig, metal, glass, drape_out=False):
    """A necklace made for the character as it stands: every strand strung, the longest hung.
    `drape_out` (off by default) is passed to `laid` so a caller can ask the deeper bibs and
    collars to seat clear of the body; left off, the necklace is laid exactly as before."""
    measure = dict(table.of(table.rows('rope'), 'measure'))
    bone = rig.pose.bones[measure['neck']]
    foot, tip = rig.matrix_world @ bone.head, rig.matrix_world @ bone.tail
    lift, spread = float(measure['lift']), math.radians(float(measure['spread']))
    front = Front(trees, foot.z + float(measure['above']), foot.z - max(drop for drop, _ in design['strand']) - float(measure['below']), foot.y)
    out, lowest = Made(metal), None
    for drop, pattern in sorted(design['strand'], key=lambda one: one[0]):
        path, facing = laid(trees, front, foot, tip, drop, lift, spread, drape_out)
        strand.strung(out, path, None, pattern, facing=facing)
        lowest = (path, pattern)
    high = max(strand.bead(metal, word)[2] for word in lowest[1])
    for count, share, parts in design['hang']:
        for k in range(count):
            at = lowest[0][round(STEP * (0.5 + share / 2 * ((2 * k + 1) / count - 1)))]  # a place on the U
            hung(out, front, glass, Vector((at.x, 0.0, at.z - high * 0.6)), parts[k % len(parts)])
    return out


def worn_on(scene, name, things, rig, material, glass, drape_out=False):
    """A necklace on the character as it stands: the thing in the scene (made anew). `drape_out`
    (off by default) asks the deeper bibs/collars to seat clear of the body; left off, the
    necklace is made exactly as before."""
    design = designs()[name]
    metal = lobe.metals().get(design['family'], 'silver')
    return strand.meshed(scene, name, made(design, strand.surfaces(things), rig, metal, glass, drape_out), material)


def worn():
    """The necklace each character wears (data/character/match.tsv)."""
    rows = table.of(table.rows('match'), 'match')
    return {row[0]: name for row in rows for name in row[1:] if name.startswith('rope-')}


def on():
    """The parts of a character a necklace lies on; and the file's own necklace, which gives
    way to it."""
    rows = table.rows('rope')
    return table.one(rows, 'on'), set(table.one(rows, 'own'))
