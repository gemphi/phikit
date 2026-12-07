"""Every item of the designer's files in a file of its own, under its kind
(`data/character/item.tsv` names them; the shoes of heel.tsv's `heel` rows are items too):

    <work>/item/<kind>/<name>.blend   the item alone, as the designer made it, in a scene
                                      named after it; with the character's rig where it is
                                      weighted to it (the rig at rest at the origin, where
                                      our character's stands, and bound where it was not).
    <work>/item/<kind>/<name>.png     its picture.
    <work>/item/item-list.tsv         all of them: kind, name, file, where it is from, what
                                      is in it.

A designer's file is never opened (the rigged one stops Blender when it is): what is wanted
is brought out of it into an empty file and written loose, item by item, into the machine's
temporary folder. Each item is then finished in a process of its own - put into a scene of
its own name, saved, pictured - so one that cannot be pictured does not lose the rest.
  python -I item.py [name ...]        all of them, or the ones named (a name, or the first
                                      word of several: `lobe` is every earring of ours)."""
import subprocess
import sys
import tempfile
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import heel
import table

OBJECT = 'object:'  # a source that is an object, not a collection
RIG = 'rig'         # the collection the rig is linked into a scene by
MADE = 'made'       # the `file` of an item our own tables make (item_made.py)
EYE = 'ITEM_PICTURE'
PICTURED = ('MESH', 'CURVE')  # what a picture shows of an item
FAR = 20.0          # metres: how far from an item its picture is taken
HEAD = '# Written by script/character item: do not edit.\n# kind\tname\tfile\tfrom\tsources\tpieces\tshown\tpoints\tbound to the rig\twide\tdeep\ttall\tpicture\n'


def kind(name):
    """An item's kind: what the table makes of its name's first word."""
    return dict(table.of(table.rows('item'), 'kind'))[name.split('-')[0]]


def items():
    """Every item: its name, its file, what it is there."""
    import item_made  # it makes its jewels on the character: brought in only where they are asked for
    own = [{'name': name, 'file': file, 'source': [one.strip() for one in sources.split('|')]} for name, file, sources in table.of(table.rows('item'), 'item')]
    shoes = [{'name': design['name'], 'file': design['file'], 'source': list(design['collection'])} for design in heel.designs()]
    return own + shoes + [{'name': name, 'file': MADE, 'source': ['%s.tsv' % word]} for name, word in item_made.names().items()]


def folder():
    return table.source()['work'] / table.one(table.rows('item'), 'out')[0]


def path(name):
    return folder() / kind(name) / ('%s.blend' % name)


def loose(name):
    """Where an item is written before it is finished: collections only, no scene (Blender
    stops when a scene made here is written out of this session)."""
    return Path(tempfile.gettempdir()) / 'phiogy-item' / ('%s.blend' % name)


def brought(file, wanted):
    """What the items of one file are made of, brought into an empty file: its collections
    and its objects, by name, and its rig (None where the file has none)."""
    rig_name = dict(table.of(table.rows('item'), 'rig')).get(file)
    cols = {source for item in wanted for source in item['source'] if not source.startswith(OBJECT)}
    objs = {source[len(OBJECT):] for item in wanted for source in item['source'] if source.startswith(OBJECT)} | ({rig_name} if rig_name else set())
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(str(heel.files()[file]), link=False) as (there, here):
        here.collections = [name for name in there.collections if name.strip() in cols]
        here.objects = [name for name in there.objects if name.strip() in objs]
    found = ({col.name.strip(): col for col in here.collections}, {obj.name.strip(): obj for obj in here.objects})
    missing = (cols - set(found[0])) | (objs - set(found[1]))
    if missing:
        raise SystemExit('item: %s has no %s' % (file, ', '.join(sorted(missing))))
    return (*found, found[1].get(rig_name))


def rested(rig):
    """A file's rig at rest where our character's stands - the origin, no action, no pose -
    and every mesh weighted to its bones but bound to no rig bound to it. How many were."""
    rig.location = (0.0, 0.0, 0.0)
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.location, bone.scale = (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)
        bone.rotation_quaternion, bone.rotation_euler = (1.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0)
    bones, bound = set(rig.data.bones.keys()), 0
    for obj in bpy.data.objects:
        binds = [mod for mod in obj.modifiers if mod.type == 'ARMATURE'] if obj.type == 'MESH' else []
        if binds and not any(mod.object for mod in binds) and any(group.name in bones for group in obj.vertex_groups):
            binds[0].object = rig
            bound += 1
    return bound


def uses(holder, rig):
    """Whether anything of an item follows the rig."""
    return rig is not None and any(obj is rig or obj.parent is rig or any(mod.type == 'ARMATURE' and mod.object is rig for mod in obj.modifiers) for obj in holder.all_objects)


def kept(item, cols, objs, rig, stand):
    """One item written loose: a collection named after it, holding what the table names
    (shown, even where the designer's file hides it), and the rig's where it follows it."""
    name = item['name']
    holder = bpy.data.collections.new(name)
    was = []
    for source in item['source']:
        thing = objs[source[len(OBJECT):]] if source.startswith(OBJECT) else cols[source]
        (holder.objects if source.startswith(OBJECT) else holder.children).link(thing)
        was.append((thing, thing.hide_render, thing.hide_viewport))
        thing.hide_render = thing.hide_viewport = False
    follows = uses(holder, rig)
    out = loose(name)
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.data.libraries.write(str(out), {holder, stand} if follows and rig.name not in holder.all_objects else {holder}, fake_user=True, compress=True)
    bpy.data.collections.remove(holder)
    for thing, render, viewport in was:
        thing.hide_render, thing.hide_viewport = render, viewport
    return follows


def shown(col, kinds=('MESH',)):
    """The things of a collection that a picture shows (meshes; `kinds`: others too): what is
    not hidden, and has a size every way (a piece scaled to nothing one way is none)."""
    found = [obj for obj in col.objects if obj.type in kinds and not obj.hide_render and abs(obj.matrix_world.determinant()) > 1e-12]
    for child in col.children:
        if not child.hide_render:
            found += shown(child, kinds)
    return found


def pictured(scene, things, out):
    """An item's picture: from the table's view, the whole of it in the frame. Its size."""
    rows = table.rows('item')
    way = Vector(float(cell) for cell in table.one(rows, 'view')).normalized()
    side, room, fine = int(table.one(rows, 'side')[0]), float(table.one(rows, 'room')[0]), float(table.one(rows, 'fine')[0])
    for obj in things:
        for mod in obj.modifiers:
            if obj.type == 'MESH' and mod.type in ('SUBSURF', 'MULTIRES'):
                mod.render_levels = max(level for level in range(mod.render_levels + 1) if level == 0 or len(obj.data.vertices) * 4 ** level <= fine)
    deps = bpy.context.evaluated_depsgraph_get()
    corners = [obj.matrix_world @ Vector(corner) for obj in things for corner in obj.evaluated_get(deps).bound_box]
    low, high = (Vector(min(c[i] for c in corners) for i in range(3)), Vector(max(c[i] for c in corners) for i in range(3)))
    eye = bpy.data.objects.new(EYE, bpy.data.cameras.new(EYE))
    scene.collection.objects.link(eye)
    centre = (low + high) / 2
    eye.location = centre + way * FAR
    eye.rotation_euler = (-way).to_track_quat('-Z', 'Y').to_euler()
    eye.data.type, eye.data.clip_end = 'ORTHO', 4 * FAR
    eye.data.ortho_scale = (high - low).length * (1 + 2 * room)
    scene.camera = eye
    scene.render.engine = 'BLENDER_WORKBENCH'
    shading = scene.display.shading
    shading.light, shading.color_type, shading.show_cavity = 'STUDIO', 'MATERIAL', True
    scene.render.film_transparent = True
    scene.render.resolution_x = scene.render.resolution_y = side
    scene.render.resolution_percentage = 100
    scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    return high - low


def finish(name):
    """One item's own file: what was written loose put into a scene of its name, saved, and
    pictured. Prints its row of the list."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(str(loose(name)), link=False) as (there, here):
        here.collections = [one for one in there.collections if one in (name, RIG)]
    scene = bpy.context.scene
    scene.name = name
    # A piece scaled to nothing one way (the fourth sneaker has one, cut by seven others)
    # stops Blender as soon as it is made: it is kept, hidden.
    for obj in bpy.data.objects:
        if obj.type == 'MESH' and abs(obj.matrix_basis.determinant()) < 1e-12:
            obj.hide_render = obj.hide_viewport = True
            print('NOTE\t%s\t%s has no size one way: kept, hidden' % (name, obj.name), flush=True)
    for col in here.collections:
        scene.collection.children.link(col)
    out = path(name)
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0  # no `.blend1` beside an item made again
    bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True)
    bpy.context.view_layer.update()
    holder = bpy.data.collections[name]
    pieces, things = [obj for obj in holder.all_objects if obj.type in PICTURED], shown(holder, PICTURED)
    points = sum(len(obj.data.vertices) for obj in pieces if obj.type == 'MESH')
    print('ITEM\t%s\t%d\t%d\t%d\t%s' % (name, len(pieces), len(things), points, 'yes' if any(obj.find_armature() for obj in pieces) else 'no'), flush=True)
    if things:
        size = pictured(scene, things, out.with_suffix('.png'))
        print('SIZE\t%s\t%.3f\t%.3f\t%.3f' % (name, *size), flush=True)


def run(*only):
    wanted = [item for item in items() if not only or item['name'] in only or item['name'].split('-')[0] in only]  # a name, or a first word (`lobe`: every earring)
    for file in sorted({item['file'] for item in wanted}):
        mine = [item for item in wanted if item['file'] == file]
        if file == MADE:
            import item_made
            item_made.kept(mine)
            continue
        cols, objs, rig = brought(file, mine)
        stand = bpy.data.collections.new(RIG)
        if rig is not None:
            stand.objects.link(rig)
            print('item: %s: %d pieces bound to the rig that were weighted to it and bound to nothing' % (file, rested(rig)))
        for item in mine:
            kept(item, cols, objs, rig, stand)
            print('item: %s brought out' % item['name'], flush=True)
    facts = {}
    for item in wanted:
        done = subprocess.run([sys.executable, '-I', __file__, 'finish', item['name']], capture_output=True, text=True)
        for line in done.stdout.splitlines():
            if line.startswith('NOTE\t'):
                print('item: %s' % line.split('\t')[2])
            if line.startswith(('ITEM\t', 'SIZE\t')):
                facts.setdefault(line.split('\t')[1], {})[line.split('\t')[0]] = line.split('\t')[2:]
        print('item: %-26s %s' % (item['name'], 'finished' if done.returncode == 0 else 'NOT finished (exit %s): %s' % (done.returncode, (done.stderr.strip().splitlines() or ['?'])[-1][:160])), flush=True)
    listed(facts)


def listed(facts):
    """The list of every item kept so far: what this run finished, and the rows of the list
    as it stood for the rest."""
    out = folder() / 'item-list.tsv'
    old = {row[1]: row for row in (line.split('\t') for line in out.read_text(encoding='utf-8').splitlines() if line and not line.startswith('#'))} if out.exists() else {}
    lines = []
    for item in sorted(items(), key=lambda item: (kind(item['name']), item['name'])):
        name = item['name']
        if name in facts and 'ITEM' in facts[name]:
            size = facts[name].get('SIZE', ['', '', ''])
            picture = '%s.png' % name if 'SIZE' in facts[name] else ''
            lines.append('\t'.join([kind(name), name, '%s/%s.blend' % (kind(name), name), 'made here' if item['file'] == MADE else heel.files()[item['file']].name, '|'.join(item['source']), *facts[name]['ITEM'], *size, picture]))
        elif name in old:
            lines.append('\t'.join(old[name]))
    table.written(out, HEAD + '\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
    print('item: %d listed in %s' % (len(lines), out))


if __name__ == '__main__':
    if sys.argv[1:2] == ['finish']:
        finish(sys.argv[2])
    else:
        run(*sys.argv[1:])
