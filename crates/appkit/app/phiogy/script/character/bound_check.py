"""The clipping test (heel_check.py) for the shoes that are bound to the rig (bound.py): each on
our character, as it is pictured, held to the same shoe on the designer's own character - her
body is an item too (`body-01`), on the same rig, and the shoe is bound to it and stood the
same way. A shoe fails where ours is worse than the designer's by more than heel.tsv allows.
  python -I bound_check.py [name ...]     prints a row a shoe; exits 1 if any fails."""
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bound
import heel
import heel_check
import item
import table

BODY = 'body-01'  # the item that is the designer's own character's body


def read(scene, rig, body, names):
    """What the test reads of each shoe on one character."""
    bound.build(scene, rig, body, names)
    found = {}
    for name in names:
        left = bpy.data.objects[heel.keys(name)[0]]
        left.hide_viewport = False
        heel.stood(rig, heel.TURN[name])
        heel.under(body, None)
        whole = heel._drawn(body)
        heel.under(body, name)
        found[name] = heel_check.clipped(heel._drawn(left), heel._drawn(body), whole, heel.ankle(rig))
        left.hide_viewport = True
    return found


def reference(names):
    """Every shoe on the designer's own character."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(str(item.path(BODY)), link=False) as (there, here):
        here.collections = [one for one in there.collections if one in (BODY, item.RIG)]
    scene = bpy.context.scene
    for col in here.collections:
        scene.collection.children.link(col)
    rig = bpy.data.collections[item.RIG].objects[0]
    body = next(obj for obj in bpy.data.collections[BODY].all_objects if obj.type == 'MESH')
    return read(scene, rig, body, names)


def ours(names):
    """Every shoe on our character, as it is pictured."""
    import colourway
    source = table.source()
    bpy.ops.wm.open_mainfile(filepath=str(source['work'] / 'character-set.blend'), load_ui=False)
    rig, body = bpy.data.objects[source['rig']], bpy.data.objects['body']
    colourway.symmetrized(body)
    colourway.clearanced(body)
    colourway.stand(rig)
    return read(bpy.context.scene, rig, body, names)


def run(*only):
    names = list(only) or bound.names()
    allowed = {what: float(by) for what, by in table.of(table.rows('heel'), 'allow')}
    theirs, mine, failed = reference(names), ours(names), []
    print('%-11s %s' % ('shoe', '   '.join('%-22s' % ('%s  theirs > ours' % what) for what in allowed)))
    for name in names:
        worse = [what for what in allowed if mine[name][what] > theirs[name][what] + allowed[what]]
        failed += [name] if worse else []
        print('%-11s %s   %s' % (name, '   '.join('%-22s' % ('%7.1f > %-7.1f%s' % (theirs[name][what], mine[name][what], ' FAIL' if what in worse else '')) for what in allowed), 'FAIL' if worse else 'ok'))
    print('bound_check: %d of %d shoes fail%s' % (len(failed), len(names), ': ' + ' '.join(failed) if failed else ''))
    return failed


if __name__ == '__main__':
    sys.exit(1 if run(*sys.argv[1:]) else 0)
