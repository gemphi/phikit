"""Characters of the library, from the person's Blender file.

    py -3.13 -I script/character <step>      (from crates/appkit/app/phiogy)

Steps, in order (each reads `data/character/*.tsv`):

    cut      the character alone, rigged, as a small Blender file in the work folder
    bone     the rig's face bones and where they stand (to write the tables from)
    study    the face measured: `data/character/measure.tsv` filled in for the original
    make     every character of `variant.tsv`: its face shaped from the original's
             mesh, written as USD into `asset/character`, with pictures to choose by
    fit      each sketch's pose and the face controls found from its landmarks (fit.tsv)
    mannequin  the other way: the mannequin's plain head with the features put on it by
             measure, shown beside the current way for each sketch (work folder's compare)
    snapshot   file the work folder's results as the next version (run/vNNN) and draw progress
    round      fit, make, overlay and the mannequin way once, then a snapshot; a note may follow
    look       each drawing's make-up measured into paint.tsv (shadow strength, reach, liner, colour)
    bases      the 16 base faces (shape only) mixed between four fitted faces, into base.tsv
    phigal     32 more base faces (8 by 4), the same four corners, into phigal.tsv
    package    each phigal face as a stand-alone character: its own .blend, USD, facts and a
               full-body picture, one folder each, under asset/character/package
    overlay  each sketch of `sketch.tsv` laid over its character's render, to see where they differ
    versus   every generated character beside its original drawing (after overlay and make)

The person's own file is only read.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

STEP = {
    'cut': ('cut', 'cut'),
    'bone': ('face', 'bones'),
    'study': ('face', 'study'),
    'make': ('make', 'make'),
    'overlay': ('overlay', 'overlay'),
    'fit': ('fit', 'fit'),
    'look': ('look', 'look'),
    'bases': ('base', 'bases'),
    'phigal': ('base', 'phigal'),
    'package': ('package', 'package'),
    'mannequin': ('mannequin', 'mannequin'),
    'versus': ('versus', 'versus'),
    'snapshot': ('version', 'snapshot'),
    'round': ('version', 'round_'),
}


def main():
    step = sys.argv[1] if len(sys.argv) > 1 else ''
    if step not in STEP:
        print(__doc__)
        sys.exit(2)
    module, function = STEP[step]
    getattr(__import__(module), function)(*sys.argv[2:])


main()
