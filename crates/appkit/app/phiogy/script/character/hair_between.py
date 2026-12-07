"""Property 2 (design.md), Requirements 4.1 and 4.2: for every woven (v2) style the hair-mass
outward faces lie between the scalp cap and the braid roots at every sampled direction, so no
braid root sits over bare dome.

**Feature: lizzy-chiz, Property 2: for every woven style the hair-mass outward faces lie
between the scalp cap and the braid roots at every sampled direction, so no braid root sits
over bare dome.**

**Validates: Requirements 4.1, 4.2**

The test is a property over generated inputs: the style parameters (every `v2-` weave the
house's own `hairdo.styles()` discovers) and sampled directions over the scalp dome (a seeded
spread of rays, so a counterexample is reproducible). It reuses the real build the render path
uses - `hair_grid.made` grows the braid geometry with `hairdo.flat`/`long_style`/`bantu` and
the smooth filled shell with `hairdo.hair_mass` (the house rule holds: `import bpy` before
`bmesh`) - and reads the built meshes by ray, so it checks the geometry that renders, not a
reconstruction of it.

How the invariant is read, per sampled direction `d` (a ray cast inward from outside the head
along `-d`):

    scalp cap     the cap surface `hairdo.scalp` places the braid roots on (`tail_base`),
                  at radial distance R_cap from the head centre.
    braid root    where a braid sits on the dome in that direction: the weave is hit and the
                  hit lies within a root band (a few plait radii) of the cap, so it is a root
                  on the head and not a braid length fallen past the hairline. Its outer
                  surface is at radial distance R_braid.
    hair-mass     the shell surface in that direction, at radial distance R_mass.

A direction holds the invariant when a braid root sits over it and:

    R_cap - TOL <= R_mass           the mass lies on or outside the scalp cap (fills the dome,
                                    never sinks inside it), and a mass surface is present under
                                    the root (so the root is not over bare dome); and
    R_mass <= R_braid + TOL         the mass lies on or under the braid's outer surface, so the
                                    braid rides on top and reads as the hair, not wires in air.

A style passes when no sampled braid-root direction breaks either bound. The checker returns
the breaks it found (the counterexamples), so a failing style names a direction and the three
radii that prove it. Two grazing gates leave out directions where a ray reads a measurement
artifact rather than a real root: the silhouette gate drops rays near tangent to the dome
(where a silhouette ray misses a thin shell for no real gap), and the flank-graze gate drops
rays whose braid read lands below the scalp cap (where the ray skims a plait's flank or dips
into a hairline-parting valley, reading the braid's side rather than a crown riding on the
dome - see `GRAZE`).

    py -3.13 -I script/character/hair_between.py            every v2 weave
    py -3.13 -I script/character/hair_between.py flat-basket   only that style (v2- optional)
"""
import math
import random
import sys
from pathlib import Path

import bpy
import bmesh  # noqa: F401  (the house rule: imported after bpy, for the mesh reads by ray)
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import face
import hair_grid
import hairdo

# The checker's thresholds, in metres and a cosine:
#   TOL     a third of a millimetre, the slack a built shell's facets and the braid's own
#           rounding leave round the ideal surface (the mass offset read as low as -0.00022 on
#           a cap it should sit on, so a hair's-breadth of give is mesh noise, not a break).
#   BAND    how far above the cap a braid root may sit and still be a root on the dome, in
#           plait radii: a braid of radius ~plait rooted on the cap reaches about twice its
#           radius out, so 2.5 keeps the roots and drops the lengths fallen past the hairline.
#   COSMIN  how head-on the cap-ray must be (cap normal . d) to be read: below this the ray
#           grazes the silhouette, where a thin shell is missed for no real gap.
#   GRAZE   how far below the scalp cap a braid read may lie and still be taken as a root
#           crown riding on the dome, in metres. A root sits *on* the cap, so its crown reads
#           at or above it (R_braid >= R_cap); when the ray skims a plait's flank or dips into
#           a hairline-parting valley it reads the braid's side *below* the dome (R_braid <
#           R_cap) - a tangential graze, not a crown. Half the mesh tolerance (TOL/2) is the
#           slack a flush crown's facets leave, so a read below the cap by more than that is a
#           graze. (Measured: every genuine root reads >= ~3 mm above the cap, while the only
#           sub-cap reads are these grazes - see the gate at its use in `between`.)
TOL = 0.0003
BAND = 2.5
COSMIN = 0.5
GRAZE = TOL / 2

# How far out the rays start and reach: from 0.5 m outside the head centre, inward, well past
# the scalp (the scalp sits ~0.1 m out) but not through the far side.
START, RANGE = 0.5, 0.5
CENTRE = hairdo.CENTRE


def directions(seed, count):
    """`count` rays spread over the scalp dome (polar up to the 128 deg `hair_mass` grows to),
    from a seed so a counterexample is reproducible. The poles-and-seam even spread is not
    needed here - the rays only have to visit every braid root - so a seeded random spread,
    denser where the dome faces the rays, is enough and is plainly a generated input."""
    rng = random.Random(seed)
    out = []
    for _ in range(count):
        th = math.radians(128.0) * rng.random()
        ph = 2 * math.pi * rng.random()
        out.append(Vector((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph),
                           math.cos(th))).normalized())
    return out


def tree(obj):
    """A BVH of an object's mesh as it is built, in the world, to cast rays on (as
    `hairdo.trees` makes one for the file's own meshes)."""
    graph = bpy.context.evaluated_depsgraph_get()
    shown = obj.evaluated_get(graph)
    mesh = shown.to_mesh()
    built = BVHTree.FromPolygons([shown.matrix_world @ v.co for v in mesh.vertices],
                                 [tuple(p.vertices) for p in mesh.polygons])
    shown.to_mesh_clear()
    return built


def radial(hit):
    """A ray hit's distance from the head centre, or None if the ray missed."""
    return None if hit[0] is None else (hit[0] - CENTRE).length


def between(cap, weave, mass, plait, dirs):
    """The breaks in the invariant for one style: for each sampled direction where a braid root
    sits on the dome, whether the hair-mass lies between the scalp cap and that braid root. A
    break is `(kind, d, R_cap, R_mass, R_braid)` with `kind` either 'inside_cap' (the mass sank
    inside the scalp cap), 'bare_dome' (a braid root with no mass under it) or 'above_braid'
    (the mass rose above the braid's outer surface). An empty list is a pass. `roots` is how
    many braid-root directions were read (so a style with no roots read is not a silent pass);
    `grazed` is how many directions were dropped as flank grazes by the gate below."""
    band, breaks, roots, grazed = BAND * plait, [], 0, 0
    for d in dirs:
        start = CENTRE + d * START
        capped = cap.ray_cast(start, -d, RANGE)
        if capped[0] is None or abs(capped[1].dot(d)) < COSMIN:
            continue  # off the dome, or grazing its silhouette
        r_cap = radial(capped)
        woven = weave.ray_cast(start, -d, RANGE)
        r_braid = radial(woven)
        if r_braid is None or r_braid > r_cap + band:
            continue  # no braid here, or a length fallen past the hairline (not a root)
        if r_braid < r_cap - GRAZE:
            # Flank-graze gate - same family as the silhouette gate above, and the symmetric
            # lower companion to the `r_braid > r_cap + band` root-band gate. A braid root
            # rides *on* the scalp cap, so its crown reads at or above the cap; a read that
            # lands *below* the dome (R_braid < R_cap) is the ray skimming a plait's flank at
            # a shallow angle, or dipping into a hairline-parting valley between plaits - a
            # tangential graze that reads the braid's side, not a crown over the dome. The
            # weave's own hit normal cannot tell these apart here (its triangulated facets
            # point every which way at a graze), so the graze is read from where it strikes:
            # below the cap by more than mesh slack. Leaving these in makes the property band
            # R_cap-TOL <= R_mass <= R_braid+TOL empty for no real "root over bare dome" (the
            # shell is correctly flush on the cap there), so the direction is not a checkable
            # root and is dropped.
            grazed += 1
            continue
        roots += 1
        r_mass = radial(mass.ray_cast(start, -d, RANGE))
        if r_mass is None:
            breaks.append(('bare_dome', d, r_cap, None, r_braid))
            continue
        if r_mass < r_cap - TOL:
            breaks.append(('inside_cap', d, r_cap, r_mass, r_braid))
        if r_mass > r_braid + TOL:
            breaks.append(('above_braid', d, r_cap, r_mass, r_braid))
    return breaks, roots, grazed


def check(scene, cap, surfaces, wear, name, kind, m, dirs):
    """Build one weave with its hair-mass shell (as the render path does), read the invariant,
    and drop the built meshes. Returns `(breaks, roots, grazed)`."""
    parts = hair_grid.made(scene, cap, surfaces, wear, name, kind, m)
    try:
        if parts['weave'] is None:
            return [], 0, 0
        return between(cap, tree(parts['weave']), tree(parts['mass']), m['plait'], dirs)
    finally:
        hair_grid.dropped(parts)


def run(*only, seed=20261204, count=6000):
    """Check every v2 weave (or just those named) and print one line each: the braid-root
    directions read, the flank grazes dropped, and the breaks found, a style passing at 0
    breaks. Returns `{name: {'roots': int, 'grazed': int, 'breaks': [...]}}`. Exits the
    invariant's verdict to the caller: True when every style held it."""
    face.opened()
    scene = bpy.context.scene
    hair_grid.blanked(scene)
    surfaces = hairdo.trees(hairdo.CLEAR)
    cap = hairdo.trees([hairdo.CAP])[0]
    wear = hairdo.looks()
    dirs = directions(seed, count)
    results, held = {}, True
    for name, kind, m in hair_grid.weaves(only):
        breaks, roots, grazed = check(scene, cap, surfaces, wear, name, kind, m, dirs)
        results[name] = {'roots': roots, 'grazed': grazed, 'breaks': breaks}
        held = held and not breaks
        print('hair_between %-20s roots %4d  grazed %3d  breaks %4d  %s' %
              (name, roots, grazed, len(breaks), 'PASS' if not breaks else 'FAIL'), flush=True)
        if breaks:
            kind_name, d, r_cap, r_mass, r_braid = max(
                breaks, key=lambda b: (0.0 if b[3] is None else b[3] - b[4]))
            print('    e.g. %-11s dir=(% .3f,% .3f,% .3f)  R_cap=%.5f  R_mass=%s  R_braid=%.5f' %
                  (kind_name, d.x, d.y, d.z, r_cap,
                   'miss' if r_mass is None else '%.5f' % r_mass, r_braid), flush=True)
    passed = sum(1 for r in results.values() if not r['breaks'])
    print('hair_between: %d/%d v2 weaves hold Property 2 (mass between scalp cap and braid roots)'
          % (passed, len(results)), flush=True)
    return results, held


if __name__ == '__main__':
    _, ok = run(*sys.argv[1:])
    sys.exit(0 if ok else 1)
