"""A whole picture staged after one of the client's (data/character/tableau.tsv): the one in
action in her move, the audience in their seats, the lion where the picture has it, the
picture taken from where the client's was - every place read off the client's picture under a
grid and written in the tableau's own stage table (written as venue.tsv is). It stands in the
city's own room (acro.tsv's `within`), moved so the set has the room the picture gives it.

    python -I tableau.py [name ...] [--keep]

`--keep`: the staged scene is kept, in place of its plain picture, as a file of its own with real surfaces and lights
(`singer/tableau/<name>.blend`, shade.py) for Phiber to render.

Pictures go to the work folder's `singer/tableau/<name>.jpg` (as taken: `raw/<name>.png`), and
beside each the client's picture and ours, one over the other, as `<name>-beside.jpg`. The
character file is opened fresh and never saved; one tableau a run."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import acro
import place
import table

from PIL import Image


def rows():
    return table.rows('tableau')


def folder():
    return place.of('scene')


def roomed(scene, name, city, ground):
    """The city's room set round the tableau's stage, moved as its `room` row says (so far
    from where the show's own stage stands in it)."""
    import venue
    from mathutils import Vector
    dx, dy, dz, more = (float(cell) for cell in next(cells for which, *cells in table.of(rows(), 'room') if which == name))
    work = table.source()['work']
    return {where: venue.planted(scene, work / path, collection, Vector((float(x) + dx, float(y) + dy, ground + float(z) + dz)), float(turn) + more)
            for where, path, collection, x, y, z, turn, *_ in table.of(acro.rows(), 'within') if where == city}


def posed(name):
    """The designer's figures of a tableau held as its `hold` rows say: a control of a
    figure's own rig moved (metres) and turned (degrees about x, y, z) in the rig's own
    space, from where the designer left it - the lion laid down, the boy sat. A figure that
    is held is taken off its file's own action first, which would put it back as it was."""
    import bpy
    from mathutils import Euler, Matrix, Vector
    count, freed = 0, set()
    for which, figure, control, dx, dy, dz, rx, ry, rz in table.of(rows(), 'hold'):
        if which != name:
            continue
        rig = next(thing for thing in bpy.data.objects['venue-%s' % figure].children_recursive if thing.type == 'ARMATURE' and control in thing.pose.bones)
        if rig.name not in freed:
            if rig.animation_data is not None:  # its action only: the rig's own drivers are animation data too, and stay
                rig.animation_data.action = None
            bpy.context.view_layer.update()
            freed.add(rig.name)
        bone = rig.pose.bones[control]
        was = bone.matrix.copy()
        foot = was.translation.copy()
        spin = Euler(tuple(math.radians(float(a)) for a in (rx, ry, rz)), 'XYZ').to_matrix().to_4x4()
        bone.matrix = Matrix.Translation(foot + Vector((float(dx), float(dy), float(dz)))) @ spin @ Matrix.Translation(-foot) @ was
        bpy.context.view_layer.update()
        count += 1
    return count


def beside(name, ours):
    """The client's picture over ours, at one width: the two to be read against each other."""
    file = next(cells[0] for which, *cells in table.of(rows(), 'after') if which == name)
    theirs = Image.open(Path(table.one(table.rows('mark'), 'folder')[0]) / file).convert('RGB')
    mine = Image.open(ours).convert('RGB')
    theirs = theirs.resize((mine.width, int(theirs.height * mine.width / theirs.width)), Image.LANCZOS)
    both = Image.new('RGB', (mine.width, theirs.height + mine.height + 8), (0, 0, 0))
    both.paste(theirs, (0, 0))
    both.paste(mine, (0, theirs.height + 8))
    out = ours.with_name('%s-beside.jpg' % name)
    both.save(out, quality=90)
    return out


def run(names, keep=False):
    import act
    import episode
    import heel
    import plate
    import singer
    import venue
    told = rows()
    name, move, way, stage, city = next(cells for cells in table.of(told, 'tableau') if not names or cells[0] in names)
    # A tableau that wears another look than the singer's own (its `wears` row: the look's
    # table, and the table its move is in) is dressed as vogue.py dresses a look: the look's
    # safeguards first, then wear.py's dressing, the look's outlines cut, an arm that rests
    # on her left where the move has it.
    look, where = next((cells for which, *cells in table.of(told, 'wears') if which == name), (None, 'act'))
    on = {'move': move}
    if look:
        import guard
        import vogue
        import wear
        issues = guard.stopped(look, where, [move])
        if issues:
            sys.exit('tableau: %s is not staged, the safeguards stop it:%s  %s' % (name, chr(10), (chr(10) + '  ').join(issues)))
        wear.dressed(look), wear.held_none(where, [move]), vogue.cut_to_outline(look), vogue.arms_own(look, vogue.touches(where), on)
    ready = singer.readied()
    scene, rig, eye = ready['scene'], ready['rig'], ready['eye']
    ground = singer.grounded(scene, rig, ready['shoe'])
    venue.TABLE = stage
    set_ = venue.build(scene, ground)
    episode.lit(scene)
    room = roomed(scene, name, city, ground)
    tone = singer.tones()[way]
    for made, slot, look in ready['parts']:
        singer.worn_in(made, slot, look, tone[look])
    known = act.moves(where)[move]
    act.struck(rig, known, heel.TURN[ready['shoe']], True)
    singer.miked(ready['parts'], known)
    # A tableau she sits in on one of the comfy pieces (its `couch` row: the piece, how far its
    # middle stands to her left, how far she sinks into its cushions): the piece is stood
    # under her where she sits and sized to her seat's height (comfy.under_her), its seat's
    # front as far before her hips as her move's own seat row has it (vogue.py's measure).
    for piece, aside, sink in ((cells[0], float(cells[1]), float(cells[2])) for which, *cells in table.of(told, 'couch') if which == name):
        import comfy
        import vogue
        hip, under, _ = vogue.perched(rig, ready['thing']['body'])
        things, size = comfy.under_her(scene, piece, hip, under, vogue.seats(where)[move][2], aside, ground, sink)
        set_ += things
        print('tableau: she sits %.3f over the ground on %s, made %.3f of its kept size; her hips at %.3f %.3f' % (under - ground, piece, size, hip.x, hip.y), flush=True)
    print('tableau: %s - %s in %s; %d holds of the designer\'s figures' % (name, move, way, posed(name)), flush=True)
    way_to, centre, wide, lens = next((tuple(float(c) for c in cells[:3]), tuple(float(c) for c in cells[3:6]), float(cells[6]), float(cells[7])) for which, *cells in table.of(told, 'eye') if which == name)
    venue.aimed(eye, way_to, (centre[0], centre[1], centre[2] + ground), wide, lens)
    scene.render.resolution_x, scene.render.resolution_y = (int(cell) for cell in table.one(told, 'size'))
    if keep:
        # Kept for Phiber in place of the plain picture (the two together are more than one
        # run of Blender holds): she is baked as she stands; the designer's figures and room
        # go in as they are, the stage's couches and floor with real surfaces.
        import bpy
        import shade
        figures = {thing for figure, *_ in table.of(venue.rows(), 'figure') for thing in bpy.data.objects['venue-%s' % figure].children_recursive}
        whole = [thing for thing in set_ if thing.type not in ('LIGHT', 'CAMERA')] + [thing for things in room.values() for thing in things]
        sky = next((cells for which, *cells in table.of(told, 'night') if which == name), None)
        clear = tuple(start for which, *starts in table.of(told, 'clear') if which == name for start in starts)
        out = [thing for thing in whole if clear and thing.name.startswith(clear)]
        print('tableau: left out of the kept scene: %s' % ', '.join(sorted(thing.name for thing in out)), flush=True)
        shade.kept(scene, folder() / ('%s.blend' % name), whole, [thing for thing in set_ if thing.type == 'MESH' and thing not in figures], sky, out, figures)
        return
    large = acro.cities()[city]['large']
    night = plate.toned(large, *(float(cell) for cell in table.one(acro.rows(), 'tone')))
    raw = folder() / 'raw' / ('%s.png' % name)
    episode.taken({'scene': scene, 'eye': eye, 'ground': ground, 'room': room}, {'city': acro.cities()}, {'city': city, 'n': 1}, night, raw)
    out = folder() / ('%s.jpg' % name)
    episode.laid(raw).save(out, quality=92)
    print('tableau: %s; %s' % (out, beside(name, out) if any(which == name for which, *_ in table.of(told, 'after')) else 'no client picture to set it beside'), flush=True)


if __name__ == '__main__':
    run([word for word in sys.argv[1:] if not word.startswith('--')], '--keep' in sys.argv[1:])
