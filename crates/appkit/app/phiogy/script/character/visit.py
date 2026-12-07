"""A tableau staged on a visit (data/character/visit.tsv): in a room of another city than the
show's own hall, taken out of that city's file by room.py from a table of its own. The
staging is tableau.py's, unchanged: here the show is only told, for this run, of the visited
city's room (as acro.tsv's `within` rows tell of the Acro City hall - the show's own table is
not written, so its episodes go on as they were), and a safeguard that does not hold for the
look worn is answered from the table, by name and with its reason; every other still stops
the run.

    python -I visit.py name [--keep]    the tableau staged in its city's room (tableau.py)
    python -I visit.py name --theirs    the designer's own figure at that place, through the
                                        designer's own camera, in the plain view
    python visit.py name --beside       theirs and ours under one grid, on a sheet
    python visit.py sheet               every picture of the visits, a sheet a city

Pictures go where tableau.py puts them (the scene's folder); `--theirs` to
`<name>-theirs.png` there, `--beside` to the sheets' folder as `<name>-beside-grid.jpg`, the
sheets as `<city>.jpg` there."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import place
import table


def rows():
    return table.rows('visit')


def city_of(name):
    """The city a tableau stands in (tableau.tsv)."""
    import tableau
    return next(cells[4] for cells in table.of(tableau.rows(), 'tableau') if cells[0] == name)


def room_of(city):
    """A visited city's room: the table it is written in, how much its plain picture is
    lightened, how many times the open stage's stars its night has."""
    return next(cells for which, *cells in table.of(rows(), 'room') if which == city)


def told_of():
    """The show told of the visited cities' rooms, from now on: a `within` row for each, as
    acro.tsv writes them, made of the room's own table (its file and collection: the room
    stands with its middle where the figure stands). What to call to undo it."""
    import acro
    told = acro.rows
    more = []
    for city, where, lift, stars in table.of(rows(), 'room'):
        blend, _, collection = table.one(table.rows(where), 'to')
        more.append(['within', city, blend, collection, '0', '0', '0', '0', lift, stars])
    acro.rows = lambda: told() + more
    return lambda: setattr(acro, 'rows', told)


def answered():
    """guard.stopped, from now on, leaving out the issues the table answers (`answer` rows: a
    look, a safeguard, a garment, why it does not hold) and saying so. What to call to undo it."""
    import guard
    asked = guard.stopped
    known = {(look, rule, what): ' '.join(why) for look, rule, what, *why in table.of(rows(), 'answer')}

    def stopped(look, where, moves):
        left = []
        for issue in asked(look, where, moves):
            rule, what = issue.split(' - ')[0].split(': ', 1)
            if (look, rule, what) in known:
                print('visit: the safeguard %s on %s of %s is answered: %s' % (rule, what, look, known[look, rule, what]), flush=True)
            else:
                left.append(issue)
        return left
    guard.stopped = stopped
    return lambda: setattr(guard, 'stopped', asked)


def run(name, keep):
    import tableau
    undone = [told_of(), answered()]
    try:
        tableau.run([name], keep)
    finally:
        for undo in undone:
            undo()


def theirs(name):
    """The designer's own figure where a tableau stands, as the designer's own camera sees it
    (the table's `theirs` row), in the plain view: the city's file opened and only read, what
    room.py takes for the room shown as finely as the room is kept, with the figure the room
    leaves behind (but what of it the designer has hidden). The picture's path."""
    import bpy
    import pluck
    import room
    camera, size, _ = next(cells for which, *cells in table.of(rows(), 'theirs') if which == name)
    room.TABLE = room_of(city_of(name))[0]
    told = room.rows()
    try:
        bpy.ops.wm.open_mainfile(filepath=str(table.source()['work'] / table.one(told, 'from')[0]), load_ui=False)
    except RuntimeError as complaint:  # a designer's file may open with complaints (a shape key mended): it is open all the same
        print('visit: opened with complaints: %s' % str(complaint).strip().splitlines()[0], flush=True)
    scene = bpy.context.scene
    x, y, whole, near, small = (float(cell) for cell in table.one(told, 'room'))
    middle, _ = room.middled(told, x, y)
    far, most = (float(cell) for cell in table.one(told, 'far'))
    apart = room.behind(told)
    kept, _ = room.taken(scene, middle, whole, near, small, far, most, apart)
    figure = {thing for thing in apart if thing.visible_get() and not thing.hide_render}
    fine = room.fined(told, kept, middle, whole)
    kept = room.cast(told, kept)  # as the room is kept: worked out once, the copies of collections made real
    shown = set(kept) | figure
    for thing in scene.objects:  # only what is shown is pictured
        thing.hide_render = thing.hide_viewport = thing not in shown
    print('visit: %d faces of the city to work out, %d things of it, %d of the figure' % (fine, len(kept), len(figure)), flush=True)
    worn = [thing for thing in shown if thing.type == 'MESH']
    pluck.coloured(worn)
    if table.of(told, 'plain'):  # the city in the colours the kept room shows it in
        import palette
        palette.shown({slot.material for thing in kept for slot in thing.material_slots if slot.material})
    scene.camera = bpy.data.objects[camera]
    scene.render.engine = 'BLENDER_WORKBENCH'
    shading = scene.display.shading
    shading.light, shading.color_type, shading.show_cavity = 'STUDIO', 'MATERIAL', True
    scene.render.resolution_x = scene.render.resolution_y = int(size)
    scene.render.resolution_percentage, scene.render.film_transparent = 100, True
    scene.render.image_settings.file_format, scene.render.image_settings.color_mode = 'PNG', 'RGBA'
    out = place.of('scene', '%s-theirs.png' % name)
    scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    eye = scene.camera
    print('visit: %s through %s (at %.2f %.2f %.2f over the middle, lens %.0f)' % (out, camera, *(eye.matrix_world.translation - middle), eye.data.lens), flush=True)
    return out


def gridded(picture, lines, colour):
    """A picture with a grid drawn over it: so many squares across and down, numbered."""
    from PIL import ImageDraw
    out = picture.convert('RGB')
    pen = ImageDraw.Draw(out)
    for k in range(1, lines):
        at = round(out.width * k / lines), round(out.height * k / lines)
        pen.line([(at[0], 0), (at[0], out.height)], fill=colour, width=1)
        pen.line([(0, at[1]), (out.width, at[1])], fill=colour, width=1)
        pen.text((at[0] + 3, 3), str(k), fill=colour)
        pen.text((3, at[1] + 3), str(k), fill=colour)
    return out


def beside(name):
    """Theirs and ours under one grid (the table's `grid` row): the designer's figure through
    the designer's camera, and beside it each of our pictures of the tableau that is there
    (plain, then Phiber's), cut to what that same camera shows - ours are taken from where it
    stands, looking the way it looks, through a shorter lens, so the middle of ours is the
    same view. The sheet's path."""
    import tableau
    from PIL import Image
    lines, colour, side = table.one(rows(), 'grid')
    told = tableau.rows()
    lens = next(float(cells[7]) for which, *cells in table.of(told, 'eye') if which == name)
    wide, tall = (int(cell) for cell in table.one(told, 'size'))
    their = Image.open(place.of('scene', '%s-theirs.png' % name))
    night = Image.new('RGBA', their.size, (10, 4, 6, 255))
    night.alpha_composite(their.convert('RGBA'))
    cells = [gridded(night.resize((int(side), int(side)), Image.LANCZOS), int(lines), colour)]
    # What the designer's camera shows is the middle of ours: a square as many pixels across
    # as its lens is longer than ours (both on a film 36 mm wide; theirs is square).
    theirs_lens = float(next(cells_[2] for which, *cells_ in table.of(rows(), 'theirs') if which == name))
    for ours in (place.of('scene', '%s.jpg' % name), *sorted(place.of('scene').glob('phiber-%s-*.png' % name))):
        if not ours.is_file():
            continue
        picture = Image.open(ours).convert('RGB')
        across = picture.width * lens / theirs_lens
        box = ((picture.width - across) / 2, (picture.height - across) / 2, (picture.width + across) / 2, (picture.height + across) / 2)
        cells.append(gridded(picture.crop(tuple(round(edge) for edge in box)).resize((int(side), int(side)), Image.LANCZOS), int(lines), colour))
    sheet = Image.new('RGB', (int(side) * len(cells) + 8 * (len(cells) - 1), int(side)), (0, 0, 0))
    for k, cell in enumerate(cells):
        sheet.paste(cell, (k * (int(side) + 8), 0))
    out = place.of('sheet', '%s-beside-grid.jpg' % name)
    sheet.save(out, quality=90)
    print('visit: %d pictures under one grid on %s' % (len(cells), out))
    return out


def sheet():
    """Every picture taken of the tableaux staged on a visit - a row a tableau: its plain
    picture, then Phiber's - on one sheet for each visited city (the table's `sheet` row: a
    picture's height). The sheets' paths."""
    import tableau
    from PIL import Image
    high = int(table.one(rows(), 'sheet')[0])
    out = []
    for city in dict.fromkeys(city for city, *_ in table.of(rows(), 'room')):
        lines = []
        for name in (cells[0] for cells in table.of(tableau.rows(), 'tableau') if cells[4] == city):
            found = [path for path in (place.of('scene', '%s.jpg' % name), *sorted(place.of('scene').glob('phiber-%s-*.png' % name))) if path.is_file()]
            lines += [[Image.open(path).convert('RGB') for path in found]] if found else []
        if not lines:
            continue
        scaled = [[one.resize((round(one.width * high / one.height), high), Image.LANCZOS) for one in line] for line in lines]
        whole = Image.new('RGB', (max(sum(one.width for one in line) + 8 * (len(line) - 1) for line in scaled), (high + 8) * len(scaled) - 8), (0, 0, 0))
        for k, line in enumerate(scaled):
            across = 0
            for one in line:
                whole.paste(one, (across, k * (high + 8)))
                across += one.width + 8
        out.append(place.of('sheet', '%s.jpg' % city))
        whole.save(out[-1], quality=90)
        print('visit: %d tableaux of %s on %s' % (len(scaled), city, out[-1]))
    return out


if __name__ == '__main__':
    words = sys.argv[1:]
    if words == ['sheet']:
        sys.exit(sheet() and None)
    name = next(word for word in words if not word.startswith('--'))
    match [word for word in words if word.startswith('--')]:
        case ['--theirs']:
            theirs(name)
        case ['--beside']:
            beside(name)
        case flags:
            run(name, '--keep' in flags)
