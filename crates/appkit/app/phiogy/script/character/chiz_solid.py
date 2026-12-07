"""Property 3 (design.md), Requirement 2.3: every Lizzy Chiz jewel and bag, built the way the
items stage builds it, is a closed solid - a clean mesh that reads as a made piece and not as
an open shell or a sheet with pinched slivers (the house's clean-solid bar, the same one the
hair library holds to). The hair styles are checked by `hair_clean.py` / `hair_v3_clean.py`;
this is the same clean-mesh property over the collection's items.

**Feature: lizzy-chiz, Property 3: for every built earring, necklace, cuff, pin and bag,
`hair_check.clean` reports 0 boundary edges (closed) and 0 zero-area faces / 0 loose points.**

**Validates: Requirement 2.3**

The test is a property over generated inputs: the collection's item designs - every earring
of `lobe-chiz.tsv`, necklace of `rope-chiz.tsv`, cuff of `cuff-chiz.tsv`, brooch of
`pin-chiz.tsv` and bag of `bag-chiz.tsv` the house's own readers discover. It reuses the real
build the items stage uses - `chiz_items.alone()`, which assembles each design and drives the
reused house cores (`lobe.built`, `rope`/`cuff`/`pin` through their `worn_on`, `bag.built`) on
the standing first chiz character exactly as the render path does, then reads each built mesh
with `hair_check.clean` - so it checks the geometry that renders, not a reconstruction of it.
No render is started here (`alone()` builds and checks only; no Cycles, no PNG). The checker
counts, per piece:

    boundary edges   an edge with only one face - an open shell (not a closed solid)
    zero-area faces  a face below EPS area - a pinched sliver
    loose points     a vertex with no edge on it - a stray point

The invariant is simply 0/0/0: a piece holds Property 3 when its built mesh has no boundary
edges (it is closed), no zero-area faces and no loose points. The checker returns the per-piece
counts, so a failing piece names itself and the three counts that prove it.

    python -I script/character/chiz_solid.py                 every item
    python -I script/character/chiz_solid.py bag-chiz-03      only that item
"""
import sys
from pathlib import Path

import bpy  # noqa: F401  (imported before bmesh, the house rule)
import bmesh  # noqa: F401  (hair_check reads meshes with it)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chiz_items


def passes(counts) -> bool:
    """A piece is a closed solid when every geometry count is zero (0/0/0): it is closed (no
    boundary edges), has no zero-area face and no loose point."""
    return counts['boundary'] == 0 and counts['zero_area'] == 0 and counts['loose'] == 0


def run(*only):
    """Build and check every collection item (or just those named) through the items stage's
    own `chiz_items.alone()` path (no render), and print one line each: the boundary, zero-area
    and loose counts, a piece passing at 0/0/0. Returns `(results, held)` where `results` is
    `{kind/name: counts}` and `held` is True when every item is a closed solid."""
    results = chiz_items.alone(*only)
    held = True
    for key in sorted(results):
        counts = results[key]
        ok = passes(counts)
        held = held and ok
        kind, name = key.split('/', 1)
        print('chiz_solid %-6s %-14s boundary %d  zero-area %d  loose %d  %s' %
              (kind, name, counts['boundary'], counts['zero_area'], counts['loose'],
               'PASS' if ok else 'FAIL'), flush=True)
    passed = sum(1 for counts in results.values() if passes(counts))
    print('chiz_solid: %d/%d collection items hold Property 3 (closed solid, 0/0/0)'
          % (passed, len(results)), flush=True)
    return results, held


if __name__ == '__main__':
    _, ok = run(*sys.argv[1:])
    sys.exit(0 if ok else 1)
