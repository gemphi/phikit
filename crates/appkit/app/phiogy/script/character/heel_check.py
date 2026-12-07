"""The clipping test for the shoes of `data/character/heel.tsv`: every shoe on our character,
as it is pictured, is held to the same shoe on the designer's own foot in the designer's own
file - so the test needs no judgement of its own, only "no worse than the original". For
each it reads, on both:
  sunk     how much of the shoe stands inside the skin (a strap gone into the foot), and how deep;
  through  how much of the skin under the shoe shows outside a wall of it that should cover
           it (of all the skin under it, on both feet alike - ours with what the shoe closes
           over left undrawn, which cannot show);
  seat     how far the heel hangs over its seat (under 0: pressed into it);
  ball     how far the ball of the foot hangs over the sole (under 0: pressed into it);
  toe      how far the toes reach past the front of the shoe (under 0: they stop short of it).
Ours counts the skin as it is drawn (what a shoe closes over is left undrawn; that cannot
clip). A shoe fails where ours is worse than the designer's by more than the table allows.
  python -I heel_check.py [name ...]     prints a row a shoe; exits 1 if any fails."""
import sys
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import heel
import table

SKIN = 0.0005   # metres: how far inside the skin a point of a shoe must be to count as sunk
NEAR = 0.03     # metres: how far from a shoe's point the skin is looked for
BACK = 0.25     # the share of a foot's length, from its heel, that is its heel
FRONT = 0.40    # the share of it, from its toes, that is its ball and toes
DOWN = Vector((0.0, 0.0, -1.0))


def clipped(shoe, skin, whole, ankle):
    """What the test reads of one shoe on one left foot. `shoe`: its points, normals, faces;
    `skin`: the skin as it is drawn; `whole`: all of it, drawn or not (where a point is - in
    the flesh or out of it - is asked of the whole; whether that shows, of what is drawn)."""
    (at, _, faces), (flesh, out, tris), (all_at, _, all_tris) = shoe, skin, whole
    wall, shown, body = BVHTree.FromPolygons(at, faces), BVHTree.FromPolygons(flesh, tris), BVHTree.FromPolygons(all_at, all_tris)
    reach = max(p.z for p in all_at) - 0.01  # a limb that ends (the designer's does, at the calf) says nothing above its end
    asked, sunk, deep = 0, 0, 0.0
    for p in at:
        if p.z > reach:
            continue
        asked += 1
        near, normal, _, far = body.find_nearest(p, NEAR)
        if near is not None and (p - near).dot(normal) < -SKIN and shown.find_nearest(p, far + SKIN)[0] is not None:
            sunk, deep = sunk + 1, max(deep, far)
    top = max(p.z for p in at)
    under = [k for k, p in enumerate(flesh) if p.x > 0 and p.z < top]
    through = sum(1 for k in under if wall.ray_cast(flesh[k] - out[k] * 0.0002, -out[k], heel.THROUGH)[0] is not None
                  and wall.ray_cast(flesh[k] + out[k] * 0.0002, out[k], heel.COVER)[0] is None)
    foot = [p for p in all_at if p.x > 0 and p.z < ankle.z]
    toe, back = min(p.y for p in foot), max(p.y for p in foot)

    def over(part):
        """How far the lowest point of a part of the foot hangs over the shoe under it."""
        low = min(part, key=lambda p: p.z)
        far = wall.ray_cast(low + Vector((0, 0, 0.02)), DOWN, 0.2)[3]
        return 1000 * (far - 0.02) if far is not None else float('nan')
    below = sum(1 for p in all_at if p.x > 0 and p.z < top)  # of all the skin under the shoe, drawn or not: the same count on both feet
    return {'sunk': 100.0 * sunk / max(asked, 1), 'deep': 1000 * deep, 'through': 100.0 * through / max(below, 1),
            'seat': over([p for p in foot if p.y > back - BACK * (back - toe)]), 'ball': over([p for p in foot if p.y < toe + FRONT * (back - toe)]),
            'toe': 1000 * (min(p.y for p in at) - toe)}


def reference(only):
    """Every shoe on the designer's own foot, in the designer's own file. In the study the
    foot stands beside its shoe, not in it: the shoe is brought across onto it as heel.py
    brings it onto ours (round the limb where it enters)."""
    found = {}
    for file, (rig_name, foot_name) in heel.studies().items():
        try:
            bpy.ops.wm.open_mainfile(filepath=str(heel.files()[file]), load_ui=False)
        except RuntimeError:
            pass
        rig, foot = bpy.data.objects[rig_name], bpy.data.objects[foot_name]
        for design in heel.designs():
            if design['measured'] != file or (only and design['name'] not in only):
                continue
            bpy.context.scene.frame_set(design['frame'])
            bpy.context.view_layer.update()
            ankle = rig.matrix_world @ rig.pose.bones['DEF-foot.L'].head
            flesh, out, tris, edges = heel._shown(foot)
            at, face, faces = [], [], []
            for name in ([design['against']] if file != design['file'] else design['collection']):
                for obj in next(c for c in bpy.data.collections if c.name.strip() == name).objects:
                    if obj.type == 'MESH' and obj.name.strip() not in heel.without().get(name, ()):
                        points, normals, polys, _ = heel._shown(obj)
                        faces += [tuple(i + len(at) for i in poly) for poly in polys]
                        at, face = at + points, face + normals
            if design['cut']:  # a shoe that is cut down is held to the designer's cut down the same
                faces = [poly for poly in faces if all(at[i].z <= design['cut'] for i in poly)]
                kept = sorted({i for poly in faces for i in poly})
                new = {old: k for k, old in enumerate(kept)}
                at, face, faces = [at[i] for i in kept], [face[i] for i in kept], [tuple(new[i] for i in poly) for poly in faces]
            enter = min(max(p.z for p in at) - heel.OPENING, ankle.z)
            section = [p for p in at if abs(p.z - enter) < 0.01]
            limb = [p for p in flesh if p.x > 0 and abs(p.z - enter) < 0.01]
            across = Vector(((min(p.x for p in limb) + max(p.x for p in limb)) / 2 - (min(p.x for p in section) + max(p.x for p in section)) / 2, 0.0, 0.0))
            found[design['name']] = clipped(([p + across for p in at], face, faces), (flesh, out, tris), (flesh, out, tris), ankle)
    return found


def ours(only):
    """Every shoe on our character's left foot, as it is pictured."""
    import colourway
    source = table.source()
    bpy.ops.wm.open_mainfile(filepath=str(source['work'] / 'character-set.blend'), load_ui=False)
    rig, body = bpy.data.objects[source['rig']], bpy.data.objects['body']
    colourway.symmetrized(body)
    colourway.clearanced(body)
    colourway.stand(rig)
    kept = heel.designs
    heel.designs = lambda: [design for design in kept() if not only or design['name'] in only]
    heel.build(bpy.context.scene, rig, body)
    found = {}
    for design in heel.designs():
        name = design['name']
        heel.stood(rig, heel.TURN[name])
        heel.under(body, None)
        whole = heel._drawn(body)
        heel.under(body, name)
        found[name] = clipped(heel._drawn(bpy.data.objects[heel.keys(name)[0]]), heel._drawn(body), whole, heel.ankle(rig))
    return found


def run(*only):
    allowed = {what: float(by) for what, by in table.of(table.rows('heel'), 'allow')}
    theirs, mine, failed = reference(only), ours(only), []
    print('%-9s %s' % ('shoe', '   '.join('%-22s' % ('%s  theirs > ours' % what) for what in allowed)))
    for name in mine:
        worse = [what for what in allowed if mine[name][what] > theirs[name][what] + allowed[what]]
        failed += [name] if worse else []
        print('%-9s %s   %s' % (name, '   '.join('%-22s' % ('%7.1f > %-7.1f%s' % (theirs[name][what], mine[name][what], ' FAIL' if what in worse else '')) for what in allowed), 'FAIL' if worse else 'ok'))
    print('heel_check: %d of %d shoes fail%s' % (len(failed), len(mine), ': ' + ' '.join(failed) if failed else ''))
    return failed


if __name__ == '__main__':
    sys.exit(1 if run(*sys.argv[1:]) else 0)
