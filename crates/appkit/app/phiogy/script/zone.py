"""A city's zones (data/zone.tsv, data/zone/<city>.tsv): a designer's city is a Blender file
made of named collections. This opens the file (never saved), lists every collection as a
row a person names as a zone - what it is in, how many things it holds, the middle of them
and how far across they are - and the spots the designer left in it: each camera and each
rig, with the collection it is in. Listed again, the names a person gave and the rows the
script does not write (the spots a person picked) stay.

    python -I zone.py city.blend [name]

The table is called after the file, or `name`."""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
TOLD = HERE / 'data' / 'zone.tsv'
OWN = ('city', 'zone')  # the rows a city's table has from the script, besides the spots'


def rows(path):
    """A table's rows, each its cells; notes and empty lines left out. None where it is not."""
    text = path.read_text(encoding='utf-8') if path.exists() else ''
    return [line.split('\t') for line in text.splitlines() if line.strip() and not line.startswith('#')]


def of(table, word):
    return [row[1:] for row in table if row[0] == word]


def named(file):
    """A city's name: its file's, in small letters, what is no letter or digit a dash."""
    return '-'.join(part for part in re.split(r'[^a-z0-9]+', Path(file).stem.lower()) if part)


def measured(things):
    """The middle of some things and how far across they are, as they stand in the city."""
    from mathutils import Vector
    corner = [thing.matrix_world @ Vector(point) for thing in things for point in thing.bound_box]
    if not corner:
        return (0.0, 0.0, 0.0), 0.0
    low, high = (Vector([pick(p[i] for p in corner) for i in range(3)]) for pick in (min, max))
    return tuple((low + high) / 2), max(high - low)


def listed(file, spot):
    """A city's file opened and listed: a row a collection, in the order Blender shows them,
    each after what it is in; then a row a spot (`spot`: a kind of thing to the row it is)."""
    import bpy
    try:
        bpy.ops.wm.open_mainfile(filepath=str(file), load_ui=False)
    except RuntimeError as said:
        # What Blender mends in an older file as it opens it (a shape key with nothing to
        # hang on) it says as an error; the file is open all the same.
        if Path(bpy.data.filepath) != Path(file):
            raise
        print('zone: opened, Blender said: %s' % str(said).strip().splitlines()[0])
    bpy.context.view_layer.update()
    out, home = [], {}

    def walk(group, inside):
        middle, across = measured(group.objects)
        out.append(['zone', group.name, inside, str(len(group.objects)), *('%.2f' % c for c in middle), '%.2f' % across])
        for thing in group.objects:
            home.setdefault(thing.name, group.name)
        for child in group.children:
            walk(child, group.name)

    for scene in bpy.data.scenes:
        for child in scene.collection.children:
            walk(child, '')
    seen = {row[1] for row in out}
    for group in bpy.data.collections:  # those no scene shows: the buildings a city instances
        if group.name not in seen:
            walk(group, '')
            seen.update(row[1] for row in out)
    for thing in bpy.data.objects:
        if thing.type in spot:
            place = ['%.2f' % c for c in thing.matrix_world.translation]
            lens = ['%.0f' % thing.data.lens] if thing.type == 'CAMERA' else []
            out.append([spot[thing.type], home.get(thing.name, ''), thing.name, *place, *lens])
    return out


def run(file, name):
    told = rows(TOLD)
    at = HERE / of(told, 'folder')[0][0] / ('%s.tsv' % name)
    was = rows(at)
    spot = {kind: word for kind, word in of(told, 'spot')}
    given = {cells[0]: cells[7] for cells in of(was, 'zone') if len(cells) > 7}
    found = listed(file, spot)
    fresh = [row + [given.get(row[1], row[1])] if row[0] == 'zone' else row for row in found]
    stays = [row for row in was if row[0] not in OWN and row[0] not in spot.values()]
    note = ['# ' + '\t'.join(cells) for cells in of(told, 'note')]
    text = '\n'.join(note + ['\t'.join(row) for row in [['city', name, Path(file).as_posix()]] + fresh + stays]) + '\n'
    at.parent.mkdir(parents=True, exist_ok=True)
    at.write_text(text, encoding='utf-8')
    count = lambda word: sum(1 for row in fresh if row[0] == word)
    print('zone: %s: %d collections, %s; %d rows of a person kept; %s' % (name, count('zone'), ', '.join('%d %s' % (count(word), word) for word in spot.values()), len(stays), at))


if __name__ == '__main__':
    words = sys.argv[1:]
    run(Path(words[0]), words[1] if len(words) > 1 else named(words[0]))
