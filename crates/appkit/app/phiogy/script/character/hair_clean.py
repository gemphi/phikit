"""Property 1 (design.md), Requirements 4.4 and 4.6: every second-generation (v2) weave,
built with its hair-mass shell the way the render path builds it, is a clean mesh - it reads
as hair on a head and not as wires in air (the client's clean-weave criterion).

**Feature: lizzy-chiz, Property 1: for every v2 weave built with its hair-mass shell,
`hair_check.clean` reports 0 boundary edges, 0 zero-area faces, 0 loose points.**

**Validates: Requirements 4.4, 4.6**

The test is a property over generated inputs: the style parameters - every `v2-` weave the
house's own `hairdo.styles()` discovers, kept to the v2 generation by `hair_grid.weaves`. It
reuses the real build the render path uses - `hair_grid.made` grows the braid geometry with
`hairdo.flat`/`long_style`/`bantu` and the smooth filled shell with `hairdo.hair_mass` (the
house rule holds: `import bpy` before `bmesh`) - so it checks the geometry that renders, not a
reconstruction of it. Each built weave is read by `hair_check.clean`, the same reader
`hair_grid.py` writes to the `hair/checks.tsv` review sheet, which counts:

    boundary edges   an edge with only one face - a hole in the shell
    zero-area faces  a face below EPS area - a pinched face
    loose points     a vertex with no edge on it - a stray point

The invariant is simply 0/0/0: a style holds Property 1 when its built weave has no boundary
edges, no zero-area faces and no loose points. The checker returns the per-style counts, so a
failing style names itself and the three counts that prove it. A style with no weave geometry
(an empty build) is a vacuous 0/0/0, as `hair_grid.run` treats it.

    py -3.13 -I script/character/hair_clean.py              every v2 weave
    py -3.13 -I script/character/hair_clean.py flat-basket   only that style (v2- optional)
"""
import sys
from pathlib import Path

import bpy
import bmesh  # noqa: F401  (the house rule: imported after bpy, for the mesh reads hair_check does)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import face
import hair_check
import hair_grid
import hairdo

ZERO = {'boundary': 0, 'zero_area': 0, 'loose': 0}


def passes(counts) -> bool:
    """A style is clean when every geometry count is zero (0/0/0)."""
    return counts['boundary'] == 0 and counts['zero_area'] == 0 and counts['loose'] == 0


def check(scene, cap, surfaces, wear, name, kind, m) -> dict:
    """Build one weave with its hair-mass shell (as the render path does), read its geometry by
    `hair_check.clean`, and drop the built meshes. Returns the three counts; an empty build
    (no weave geometry) is a vacuous 0/0/0, as `hair_grid.run` treats it."""
    parts = hair_grid.made(scene, cap, surfaces, wear, name, kind, m)
    try:
        if parts['weave'] is None:
            return dict(ZERO)
        return hair_check.clean(parts['weave'])
    finally:
        hair_grid.dropped(parts)


def run(*only):
    """Check every v2 weave (or just those named) and print one line each: the boundary,
    zero-area and loose counts, a style passing at 0/0/0. Returns `(results, held)` where
    `results` is `{name: counts}` and `held` is True when every style was clean."""
    face.opened()
    scene = bpy.context.scene
    hair_grid.blanked(scene)
    surfaces = hairdo.trees(hairdo.CLEAR)
    cap = hairdo.trees([hairdo.CAP])[0]
    wear = hairdo.looks()
    results, held = {}, True
    for name, kind, m in hair_grid.weaves(only):
        counts = check(scene, cap, surfaces, wear, name, kind, m)
        results[name] = counts
        ok = passes(counts)
        held = held and ok
        print('hair_clean %-20s %-6s boundary %d  zero-area %d  loose %d  %s' %
              (name, kind, counts['boundary'], counts['zero_area'], counts['loose'],
               'PASS' if ok else 'FAIL'), flush=True)
    passed = sum(1 for counts in results.values() if passes(counts))
    print('hair_clean: %d/%d v2 weaves hold Property 1 (clean mesh, 0/0/0)'
          % (passed, len(results)), flush=True)
    return results, held


if __name__ == '__main__':
    _, ok = run(*sys.argv[1:])
    sys.exit(0 if ok else 1)
