"""Property 1 (design.md), Requirements 4.4 and 4.6: every third-generation (v3) loose style,
built with its hair-mass shell the way the render path builds it, is a clean mesh - it reads
as hair on a head and not as wires in air (the client's clean-weave criterion). The v2 weaves
are checked by its sibling `hair_clean.py`; this is the same property over the v3 generation.

**Feature: lizzy-chiz, Property 1: for every v3 loose style built with its hair-mass shell,
`hair_check.clean` reports 0/0/0.**

**Validates: Requirements 4.4, 4.6**

The test is a property over generated inputs: the style parameters - every `v3-` style the
house's own `hairdo.styles()` discovers, kept to the v3 generation by `hair_grid.loose()`: the
smooth-shell crops and bobs (`shell`), the gathered buns, knots, ponytails, pigtails and
curtains (`loose`), the round afro/curly-out curl (`curl`) and the bald scalp (`bald`). It
reuses the real build the render path uses - `hair_grid.made` grows the style geometry with
`hairdo.loose_shell`/`loose_strands`/`curl_volume` and the smooth filled shell with
`hairdo.hair_mass` (the house rule holds: `import bpy` before `bmesh`) - so it checks the
geometry that renders, not a reconstruction of it. Each built style is read by
`hair_check.clean`, the same reader `hair_grid.py` writes to the `hair/checks.tsv` review
sheet, which counts:

    boundary edges   an edge with only one face - a hole in the shell
    zero-area faces  a face below EPS area - a pinched face
    loose points     a vertex with no edge on it - a stray point

The invariant is simply 0/0/0: a style holds Property 1 when its built style has no boundary
edges, no zero-area faces and no loose points. The checker returns the per-style counts, so a
failing style names itself and the three counts that prove it. The bald scalp builds no style
mesh (an empty build), so it is a vacuous 0/0/0, as `hair_grid.run` treats it. No render is
started here - the styles are built and checked only (no Cycles, no PNG).

    python -I script/character/hair_v3_clean.py            every v3 style
    python -I script/character/hair_v3_clean.py bob         only that style (v3- optional)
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
    """Build one v3 style with its hair-mass shell (as the render path does), read its geometry
    by `hair_check.clean`, and drop the built meshes. Returns the three counts; the bald scalp
    (no style mesh) is a vacuous 0/0/0, as `hair_grid.run` treats it."""
    parts = hair_grid.made(scene, cap, surfaces, wear, name, kind, m)
    try:
        if parts['weave'] is None:
            return dict(ZERO)
        return hair_check.clean(parts['weave'])
    finally:
        hair_grid.dropped(parts)


def run(*only):
    """Check every v3 style (or just those named) and print one line each: the boundary,
    zero-area and loose counts, a style passing at 0/0/0. Returns `(results, held)` where
    `results` is `{name: counts}` and `held` is True when every style was clean."""
    face.opened()
    scene = bpy.context.scene
    hair_grid.blanked(scene)
    surfaces = hairdo.trees(hairdo.CLEAR)
    cap = hairdo.trees([hairdo.CAP])[0]
    wear = hairdo.looks()
    results, held = {}, True
    for name, kind, m in hair_grid.loose(only):
        counts = check(scene, cap, surfaces, wear, name, kind, m)
        results[name] = counts
        ok = passes(counts)
        held = held and ok
        print('hair_v3_clean %-18s %-6s boundary %d  zero-area %d  loose %d  %s' %
              (name, kind, counts['boundary'], counts['zero_area'], counts['loose'],
               'PASS' if ok else 'FAIL'), flush=True)
    passed = sum(1 for counts in results.values() if passes(counts))
    print('hair_v3_clean: %d/%d v3 styles hold Property 1 (clean mesh, 0/0/0)'
          % (passed, len(results)), flush=True)
    return results, held


if __name__ == '__main__':
    _, ok = run(*sys.argv[1:])
    sys.exit(0 if ok else 1)
