"""The looks and moves of the client's fashion pictures (data/character/vogue.tsv), each look
pictured in the moves its `worn` row names: the look's table worn as wear.py wears any
(shells, wraps, slicing, her arms cleared, everything kept out of her body), its garments
then cut to their outlines (cutout.py, the table's `shape` rows), and in a move she sits in a
plain block stood under her (the move's `seat` row).

    python -I vogue.py look            one look, in every move of its `worn` rows
    python vogue.py sheet              the pictures taken so far, on one sheet

Pictures land where singer.py puts them: the work folder's `singer/<colourway>/<move>-<view>.png`;
the sheet is `singer/sheet/vogue.jpg`. One look a run: the character file is opened fresh."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import place
import table

TABLE = 'vogue'
SEAT = 'vogue-seat'   # the block she sits on
ALL = '*'            # a worn row's colourway that means every colourway of its look
LOW = ('DEF-thigh', 'DEF-pelvis', 'DEF-spine')  # the bones (the starts of their names) her seat bends with


def rows():
    return table.rows(TABLE)


def worn(look=None):
    """The table's `worn` rows: (look, colourway, the table its moves are in, the moves)."""
    return [(name, way, where, moves) for name, way, where, *moves in table.of(rows(), 'worn') if look in (None, name)]


def ways(look, way):
    """A worn row's colourways: the one it names, or (`*`) every colourway of its look."""
    return [way] if way != ALL else list(dict.fromkeys(name for name, *_ in table.of(table.rows(look), 'colour')))


def seats(where):
    """A move table's seats: move to its block's width, depth, how far its front stands
    before her hips, and its colour."""
    return {move: (float(wide), float(deep), float(out), colour) for move, wide, deep, out, colour in table.of(table.rows(where), 'seat')}


def cut_to_outline(look):
    """sheath.build, from now on, cutting what it has built to the look's outlines. What to
    call to undo it."""
    import cutout
    import sheath
    built = sheath.build

    def build(scene, rig, body):
        garment = built(scene, rig, body)
        cutout.shaped(garment, look)
        return garment
    sheath.build = build
    return lambda: setattr(sheath, 'build', built)


def touches(where):
    """A move table's arms that rest on her: move to their sides."""
    return {move: set(sides) for move, *sides in table.of(table.rows(where), 'touch')}


def arms_own(look, touch, on):
    """clear.cleared, from now on, leaving out what she wears on her arms themselves (the
    look table's `sleeve` row: a band or a bangle round an arm is no reason to swing that arm
    away from it), and leaving an arm the move has resting on her (`touch`: move to sides;
    `on['move']`: the move she is in) where the move has it - swung clear, her hand would be
    off her mouth or her knee. What to call to undo it."""
    import bpy
    import clear
    kept = clear.cleared
    own = {'%s-%s' % (kind, name) for cells in table.of(table.rows(look), 'sleeve') for name in cells for kind in ('sheath', 'prop', 'wrap')}

    def cleared(rig, body, worn):
        rests = touch.get(on.get('move'), set())
        was = {bone.name: bone.matrix_basis.copy() for bone in rig.pose.bones if bone.name[-1:] in rests and bone.name[-2:-1] == '.'}
        rest = [made for made in worn if made.name not in own]
        went = kept(rig, body, rest)
        if any(went.values()):  # what her arms still cross, said so it can be mended in the tables
            import clip
            print('vogue: her arms were swung clear of: %s' % ', '.join(sorted({'%s (%s)' % (getattr(garment, 'name', garment), part) for garment, part, *_ in clip.met([body], rest)[0]})), flush=True)
        for name, basis in was.items():
            rig.pose.bones[name].matrix_basis = basis
        bpy.context.view_layer.update()
        return {side: 0.0 if side in rests else far for side, far in went.items()}
    clear.cleared = cleared
    return lambda: setattr(clear, 'cleared', kept)


def block(scene):
    """The seat: a block a metre each way about its own middle, drawn only in a move she
    sits in."""
    import bpy
    if SEAT in bpy.data.objects:
        return bpy.data.objects[SEAT]
    corners = [(x, y, z) for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    mesh = bpy.data.meshes.new(SEAT)
    mesh.from_pydata(corners, [], faces)
    mesh.materials.append(bpy.data.materials.new(SEAT))
    made = bpy.data.objects.new(SEAT, mesh)
    scene.collection.objects.link(made)
    return made


def perched(rig, body):
    """Where she sits as she now is: the middle of her hips; the underside of her seat (the
    lowest of her skin that bends with her hips and thighs, at her hips or behind them); and
    the ground her feet are on."""
    import bpy
    import sheath
    bpy.context.view_layer.update()
    at = sheath.shown(body)[0]
    hip = sum((rig.matrix_world @ rig.pose.bones['DEF-thigh.%s' % side].head for side in 'LR'), start=rig.matrix_world.translation * 0) / 2
    low = {group.index for group in body.vertex_groups if group.name.startswith(LOW)}
    under = [at[v.index].z for v in body.data.vertices if at[v.index].y >= hip.y - 0.02 and abs(at[v.index].z - hip.z) < 0.2 and any(w.group in low and w.weight > 0.5 for w in v.groups)]
    return hip, min(under), min(p.z for p in at)


def sat(scene, rig, body, seat):
    """The block stood under her as she now sits (`perched`): its top where the underside of
    her seat is, its front edge so far before her hips, its foot on the ground her feet are
    on. Without a seat for the move: the block left out of the picture."""
    import usd
    made = block(scene)
    made.hide_render = seat is None
    if seat is None:
        return
    wide, deep, out, colour = seat
    hip, top, ground = perched(rig, body)
    made.scale = (wide, deep, top - ground)
    made.location = (hip.x, hip.y - out + deep / 2, (top + ground) / 2)
    made.data.materials[0].diffuse_color = (*usd.hexed(colour), 1.0)
    print('vogue: she sits %.3f over the ground, the block %.2f wide, its front %.2f before her hips' % (top - ground, wide, out), flush=True)


def run(look):
    import act
    import guard
    import singer
    import wear
    for name, way, where, moves in worn(look):
        issues = guard.stopped(name, where, moves)
        if issues:
            sys.exit('vogue: %s is not pictured, the safeguards stop it:\n  %s' % (name, '\n  '.join(issues)))
        seat, on = seats(where), {}
        undone, unheld, uncut, unarmed = wear.dressed(name), wear.held_none(where, moves), cut_to_outline(name), arms_own(name, touches(where), on)
        ready, struck = singer.readied, act.struck

        def readied():
            on.update(ready())
            return on

        def seated(rig, move, turn, staged=False):
            on['move'] = next((key for key, known in act.moves(where).items() if known == move), None)
            frame = struck(rig, move, turn, staged)
            if 'rig' in on and rig == on['rig']:
                sat(on['scene'], rig, on['thing']['body'], seat.get(on['move']))
            return frame
        singer.readied, act.struck = readied, seated
        try:
            singer.run(moves, ways(name, way), [], False, where)
        finally:
            singer.readied, act.struck = ready, struck
            unarmed()
            uncut()
            unheld()
            undone()


def sheet():
    """Every picture taken of the table's looks, a row a look and move, its views side by
    side, on one sheet."""
    from PIL import Image
    work = place.of('look')
    high = int(table.one(rows(), 'sheet')[0])
    lines = []
    for name, way, where, moves in worn():
        for one, move in ((one, move) for one in ways(name, way) for move in moves):
            found = sorted((work / one).glob('%s-*.png' % move))
            if found:
                lines.append([Image.open(path).convert('RGBA') for path in found])
    if not lines:
        sys.exit('vogue: no picture taken yet')
    ground = tuple(int(cell) for cell in table.one(rows(), 'ground'))
    scaled = [[one.resize((int(one.width * high / one.height), high), Image.LANCZOS) for one in line] for line in lines]
    wide = max(sum(one.width for one in line) for line in scaled)
    whole = Image.new('RGBA', (wide, high * len(scaled)), (*ground, 255))
    for k, line in enumerate(scaled):
        x = 0
        for one in line:
            whole.alpha_composite(one, (x, k * high))
            x += one.width
    out = place.of('sheet', 'vogue.jpg')
    whole.convert('RGB').save(out, quality=90)
    print('vogue: %d rows on %s' % (len(scaled), out))


if __name__ == '__main__':
    sheet() if sys.argv[1:] == ['sheet'] else run(sys.argv[1])
