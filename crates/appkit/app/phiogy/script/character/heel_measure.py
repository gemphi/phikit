"""heel-fit.tsv, read off the designer's files with a posed foot (`data/character/heel.tsv`
names them): for each shoe, at its own frame, how far the reference foot is turned in it,
where the shoe's middle and sole sit against it, that foot's own size flat, the foot the shoe
is modelled for, and - a shoe that rises past the ankle - how clear its shaft stands of the
leg at shares of the way up. Run after a file changes; the files are only read."""
import math
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import heel
import table

STEP = 0.01   # metres: a row of an outline
LAST = 0.06   # metres: how much of a shoe, from its sole up, is taken for its last
SHARE = (0.25, 0.5, 0.75, 1.0)  # the shares of the way from ankle to edge a shaft is measured at
LOOSE = (1.15, 1.15, 0.0)       # a shaft where the reference leg is nowhere beside it: a little clear, round the leg

HEAD = """# Written by script/character heel_measure: do not edit.
#
# fit: name; the foot it is modelled for (L or R); the turn of the reference foot in it
# (degrees); and that foot's marks as posed, in the shoe's own file (metres): its toe (y), the
# break of its ball (y), its back (y), its lowest point (z), its heel's underside (z), its
# width, its ankle's height (z).
# shaft: a shoe that rises past the ankle; the share of the way from the ankle to its edge;
# there, its width over the leg's, its depth over the leg's, its middle past the leg's (y).
# Where the reference leg ends below a height, the highest height it reaches stands in.
"""


def pitch(head, tail):
    """How steeply a foot bone runs down from ankle to ball, degrees."""
    return math.degrees(math.atan2(head.z - tail.z, head.y - tail.y))


def row(*cells):
    return '\t'.join(cells)


def outline(found):
    """A shape seen from above, a row a centimetre of its length: its two edges across,
    measured from its own middle line."""
    rows = {}
    for p in found:
        rows.setdefault(round(p.y / STEP), []).append(p.x)
    edges = {k: (min(v), max(v)) for k, v in rows.items() if len(v) > 6}
    middle = sum((a + b) / 2 for a, b in edges.values()) / len(edges)
    return {k: (a - middle, b - middle) for k, (a, b) in edges.items()}


def made(foot, shoe):
    """The foot a shoe is modelled for: the reference foot is a left foot, and the shoe's
    lower part (its last, not its shaft) is laid over it from above as it is and mirrored;
    the way its edges lie closer is the foot it is for. (Where its side pieces sit does not
    tell: two of these carry them all on the inner side, and worn the other way round the
    toes stand out of them.)"""
    low = min(p.z for p in shoe)
    f, s = outline(foot), outline([p for p in shoe if p.z < low + LAST])
    rows = sorted(set(f) & set(s))
    as_is = sum(abs(s[k][0] - f[k][0]) + abs(s[k][1] - f[k][1]) for k in rows)
    mirrored = sum(abs(-s[k][1] - f[k][0]) + abs(-s[k][0] - f[k][1]) for k in rows)
    return 'L' if as_is <= mirrored else 'R'


def shaft(shoe, shoe_edges, limb, limb_edges, ankle, edge):
    """A shaft's clearance of the reference leg at each share of the way up; where the leg
    is not beside it, the nearest height it is."""
    found = {}
    for share in SHARE:
        height = ankle.z + share * (edge - ankle.z)
        section, leg = heel.cut(shoe, shoe_edges, height), [p for p in heel.cut(limb, limb_edges, height) if p.x > 0]
        if len(section) > 2 and len(leg) > 2:
            (width, depth, _, middle), (leg_wide, leg_deep, _, leg_middle) = heel.spread(section), heel.spread(leg)
            found[share] = (width / leg_wide, depth / leg_deep, middle - leg_middle)
    return [(share, *(found[min(found, key=lambda known: abs(known - share))] if found else LOOSE)) for share in SHARE]


def measured(file, rig_name, foot_name, designs):
    """The fit and shaft rows of the shoes measured in one file."""
    try:
        bpy.ops.wm.open_mainfile(filepath=str(heel.files()[file]), load_ui=False)
    except RuntimeError as said:  # the study opens with two stray shape keys reported, and is whole
        print('heel_measure: %s' % str(said).splitlines()[0])
    rig, foot = bpy.data.objects[rig_name], bpy.data.objects[foot_name]
    bone = rig.data.bones['DEF-foot.L']
    rest = pitch(bone.head_local, bone.tail_local)
    lines = []
    for design in designs:
        bpy.context.scene.frame_set(design['frame'])
        bpy.context.view_layer.update()
        posed = rig.pose.bones['DEF-foot.L']
        ankle = rig.matrix_world @ posed.head
        turn = pitch(ankle, rig.matrix_world @ posed.tail) - rest
        limb, _, _, limb_edges = heel._shown(foot)
        mark = heel.marks(limb, ankle)
        col = next(c for c in bpy.data.collections if c.name.strip() == design['against'])
        shoe, shoe_edges = [], []
        for obj in col.objects:
            if obj.type == 'MESH':
                at, _, _, edges = heel._shown(obj)
                shoe_edges += [(a + len(shoe), b + len(shoe)) for a, b in edges]
                shoe += at
        edge = (design['cut'] or max(p.z for p in shoe)) - heel.OPENING  # a shoe cut down ends where it is cut
        lines.append(row('fit', design['name'], made([p for p in limb if p.x > 0 and p.z < ankle.z], shoe), '%.2f' % turn, *('%.4f' % mark[what] for what in ('toe', 'brk', 'back', 'low', 'heel', 'wide', 'ankle'))))
        print(lines[-1])
        if edge > ankle.z:
            lines += [row('shaft', design['name'], '%.2f' % share, '%.3f' % wide, '%.3f' % deep, '%.4f' % past) for share, wide, deep, past in shaft(shoe, shoe_edges, limb, limb_edges, ankle, edge)]
            print('   shaft to %.3f, the reference leg to %.3f: %s' % (edge, max(p.z for p in limb), '  '.join(line.split('\t', 2)[2].replace('\t', ' ') for line in lines[-len(SHARE):])))
    return lines


def run():
    lines = []
    for file, (rig_name, foot_name) in heel.studies().items():
        lines += measured(file, rig_name, foot_name, [design for design in heel.designs() if design['measured'] == file])
    table.written(table.DATA / 'heel-fit.tsv', HEAD + '\n'.join(lines) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    run()
