"""Acro City's things, each in a file of its own (data/character/lady-city.tsv): the
buildings, the yachts, the fountains, the statues, the bridges, the domes, the lands, the
flying car and the greens of the designer's floating-island file, taken out piece by piece
- the designer's file is only read - and kept under acro-lady/city/bc-11, one .blend a
piece with its own index, so a scene can take any of them alone, as the house keeps items.

    py -3.13 -I script/character/lady.py city [name ...]   all the pieces, or the names asked
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lady
import table

TABLE = 'lady-city'
INSIDE = ('building', 'dome', 'shop', 'land', 'car', 'cart')  # hollow kinds, pictured from within too
SIDE = 900  # pixels a piece picture


def rows():
    return table.rows(TABLE)


def pictured(piece, kind, out_dir, name):
    """The piece pictured on its own: from without and, a hollow kind, from within - so
    what is inside each building is seen without opening a file."""
    import bpy
    import picture
    from mathutils import Vector
    scene = bpy.context.scene
    eye = picture.camera(scene)
    eye.data.clip_end = 100000
    scene.render.resolution_x = scene.render.resolution_y = SIDE
    low, high = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for thing in piece.all_objects:
        if thing.type != 'MESH':
            continue
        for corner in thing.bound_box:
            p = thing.matrix_world @ Vector(corner)
            low, high = Vector(map(min, low, p)), Vector(map(max, high, p))
    if high.x < low.x:
        return
    centre, span = (low + high) / 2, max(high - low)
    eye.data.type, eye.data.ortho_scale = 'ORTHO', span * 1.25
    eye.location = centre + Vector((0.72, -0.62, 0.35)).normalized() * (span * 3 + 10)
    eye.rotation_euler = (centre - eye.location).to_track_quat('-Z', 'Y').to_euler()
    scene.render.filepath = str(out_dir / ('%s.png' % name))
    bpy.ops.render.render(write_still=True)
    if kind not in INSIDE:
        return
    eye.data.type, eye.data.lens, eye.data.clip_start = 'PERSP', 16, 0.01
    eye.location = centre
    aim = centre + Vector((0.0, 1.0, -0.12)) * span
    eye.rotation_euler = (aim - eye.location).to_track_quat('-Z', 'Y').to_euler()
    scene.render.filepath = str(out_dir / ('%s-inside.png' % name))
    bpy.ops.render.render(write_still=True)


def rooted(piece):
    """A piece brought to its own feet: every root of it moved together so the middle of
    its footprint stands at the origin, its sole on the ground - a piece kept where it
    stood in the city would come in with that offset wherever it is planted (the yacht
    hung in the sky over the first runway)."""
    import bpy
    from mathutils import Vector
    low, high = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for thing in piece.all_objects:
        if thing.type != 'MESH':
            continue
        for corner in thing.bound_box:
            p = thing.matrix_world @ Vector(corner)
            low, high = Vector(map(min, low, p)), Vector(map(max, high, p))
    if high.x < low.x:
        return
    shift = Vector(((low.x + high.x) / 2, (low.y + high.y) / 2, low.z))
    inside = set(piece.all_objects)
    for thing in piece.all_objects:
        if thing.parent in inside:
            continue
        thing.matrix_world = thing.matrix_world.copy()
        thing.matrix_world.translation -= shift
    bpy.context.view_layer.update()


def indexed(out_dir, fresh):
    """The index kept whole: a run over some names updates their lines and keeps every
    other piece's - a partial run must never shrink the index."""
    path = out_dir / 'index.tsv'
    head = ["# Taken out piece by piece by script/character/lady_city.py; the designers' files are only read.",
            'file\tkind\tthings\tMB\tcollection']
    known = {}
    if path.exists():
        for line in path.read_text(encoding='utf-8').splitlines():
            if line and not line.startswith(('#', 'file\t')):
                known[line.split('\t', 1)[0]] = line
    for line in fresh:
        known[line.split('\t', 1)[0]] = line
    path.write_text('\n'.join(head + [known[key] for key in sorted(known)]) + '\n', encoding='utf-8')
    return path


def kept(piece, kind, out_dir, name, held_in):
    """One piece stood on its feet, saved to its own file, pictured, its index line made."""
    import bpy
    rooted(piece)
    out = out_dir / ('%s.blend' % name)
    bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True)
    pictured(piece, kind, out_dir, name)
    size = out.stat().st_size / 1e6
    print('lady-city: %-26s %4d things %8.1f MB  (%s)' % (out.name, len(piece.all_objects), size, held_in), flush=True)
    return '%s\t%s\t%d\t%.1f\t%s' % (out.name, kind, len(piece.all_objects), size, held_in)


def plained(piece):
    """The guest kept in plain mesh: every mesh snapshot as it stands evaluated - the
    statue's own pose baked in - rigs, widgets and empties left out; a statue is stone,
    not a puppet. Everything is shown first: a mesh hidden in its own file never enters
    the depsgraph and would bake empty (the cow came out as only its teeth)."""
    import bpy
    for thing in list(piece.all_objects):
        thing.hide_viewport = thing.hide_render = False
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    for thing in list(piece.all_objects):
        if thing.type != 'MESH':
            continue
        baked = bpy.data.meshes.new_from_object(thing.evaluated_get(graph), preserve_all_data_layers=True, depsgraph=graph)
        world = thing.matrix_world.copy()
        thing.modifiers.clear()
        thing.data = baked
        thing.parent = None
        thing.matrix_world = world
    for thing in list(piece.all_objects):
        if thing.type != 'MESH':
            for holder in thing.users_collection:
                holder.objects.unlink(thing)
            bpy.data.objects.remove(thing)
    bpy.context.view_layer.update()


def guested(names, out_dir):
    """A guest: a whole file of its own (the sculptors' statues) brought in as one piece -
    every collection of it under one roof named for the piece, baked to plain mesh, stood
    on its feet and kept beside the city's own."""
    import bpy
    import place
    lines = []
    for kind, name, *parts in table.of(rows(), 'guest'):
        if names and name not in names:
            continue
        source = place.of(*parts)
        if not source.exists():
            print('lady-city: the guest file is not there (%s: %s)' % (name, source), flush=True)
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        # Collections AND objects: a sculptor's body often lives straight in the scene's
        # master collection (the cow's did), which loading collections alone never brings.
        with bpy.data.libraries.load(str(source), link=False) as (theirs, mine):
            mine.collections = list(theirs.collections)
            mine.objects = list(theirs.objects)
        piece = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(piece)
        children = {child.name for parent in bpy.data.collections if parent is not piece for child in parent.children}
        for one in list(bpy.data.collections):
            if one is not piece and one.name not in children:
                piece.children.link(one)
        for thing in bpy.data.objects:
            if not thing.users_collection:
                piece.objects.link(thing)
        plained(piece)
        lines.append(kept(piece, kind, out_dir, name, 'guest:%s' % source.name))
    return lines


def run(names=()):
    import bpy
    import place
    lady.ready()
    source = Path(table.one(rows(), 'file')[0])
    out_dir = place.of('city', table.one(rows(), 'under')[0])
    out_dir.mkdir(parents=True, exist_ok=True)
    fresh = []
    for kind, name, collection in table.of(rows(), 'piece'):
        if names and name not in names:
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        with bpy.data.libraries.load(str(source), link=False) as (theirs, mine):
            found = collection in set(theirs.collections)
            mine.collections = [collection] if found else []
        if not found:
            print('lady-city: %s is not in the file (%s)' % (collection, name), flush=True)
            continue
        piece = bpy.data.collections[collection]
        bpy.context.scene.collection.children.link(piece)
        fresh.append(kept(piece, kind, out_dir, name, collection))
    fresh += guested(names, out_dir)
    print('lady-city: %d pieces; %s' % (len(fresh), indexed(out_dir, fresh)))


def mapped(zones, pieces, spots, wide=980, tall=660):
    """The city's map as a drawing: the island, its zones where their rows put them, each
    sized by what stands in it, its pieces as dots and its event locations named."""
    import math
    out = ['<svg viewBox="0 0 %d %d" xmlns="http://www.w3.org/2000/svg" font-family="inherit">' % (wide, tall),
           '<ellipse cx="%d" cy="%d" rx="%d" ry="%d" fill="color-mix(in srgb, var(--ink) 4%%, transparent)" stroke="var(--line)"/>' % (wide // 2, tall // 2, wide // 2 - 20, tall // 2 - 20)]
    for zone in zones.values():
        mine = [one for one in pieces if one['zone'] == zone['key']]
        x, y = zone['x'] * wide, zone['y'] * tall
        r = 46 + 7 * math.sqrt(len(mine))
        out.append('<circle cx="%.0f" cy="%.0f" r="%.0f" fill="%s33" stroke="%s"/>' % (x, y, r, zone['tint'], zone['tint']))
        out.append('<text x="%.0f" y="%.0f" text-anchor="middle" font-size="22" fill="var(--ink)">%s</text>' % (x, y - 8, zone['name']))
        out.append('<text x="%.0f" y="%.0f" text-anchor="middle" font-size="11" fill="var(--soft)">%s - %d pieces</text>' % (x, y + 10, zone['function'], len(mine)))
        for index, one in enumerate(mine):
            a = 2 * math.pi * index / max(len(mine), 1)
            ring = r * (0.45 + 0.25 * ((index % 3) / 2))
            out.append('<circle cx="%.0f" cy="%.0f" r="3" fill="%s"><title>%s (%d things)</title></circle>' % (x + ring * math.cos(a), y + 18 + ring * 0.55 * math.sin(a), zone['tint'], one['name'], one['things']))
        for index, spot in enumerate(spots.get(zone['key'], [])):
            sx, sy = x + (index - (len(spots.get(zone['key'], [])) - 1) / 2) * 72, y + r + 16
            out.append('<rect x="%.0f" y="%.0f" width="8" height="8" transform="rotate(45 %.0f %.0f)" fill="%s"/>' % (sx - 4, sy - 4, sx, sy, zone['tint']))
            out.append('<text x="%.0f" y="%.0f" text-anchor="middle" font-size="10" fill="var(--soft)">%s</text>' % (sx, sy + 16, spot['name']))
    out.append('</svg>')
    return '\n'.join(out)


def document():
    """The extended telling of the city: its zones named with their functions, the map
    drawn from them, every piece counted and shown - outside and, a hollow kind, inside -
    and the event locations with the series' episodes each at its own (lady.tsv's where
    rows). One page in the series' theme: acro-lady/city/<city>/index.html."""
    import html as H
    import place
    lady.ready()
    told = rows()
    under = table.one(told, 'under')[0]
    _, city_name = table.one(told, 'city')
    zones = {cells[0]: {'key': cells[0], 'name': cells[1], 'x': float(cells[2]), 'y': float(cells[3]), 'tint': cells[4], 'function': cells[5], 'said': cells[6]} for cells in table.of(told, 'zone')}
    home = dict(table.of(told, 'home'))
    spots = {}
    for zone, key, name, said in table.of(told, 'spot'):
        spots.setdefault(zone, []).append({'key': key, 'name': name, 'said': said})
    out_dir = place.of('city', under)
    taken = [line.split('\t') for line in (out_dir / 'index.tsv').read_text(encoding='utf-8').splitlines() if line and not line.startswith(('#', 'file\t'))]
    pieces = [{'file': f, 'kind': k, 'things': int(t), 'mb': float(mb), 'collection': c, 'zone': home.get(k, 'ground'), 'name': f[:-6]} for f, k, t, mb, c in taken]
    lrows = lady.rows()
    title_by = {(int(s), int(e)): title for s, e, title, _ in table.of(lrows, 'episode')}
    held = {}
    for s, e, zone, spot_key in table.of(lrows, 'where'):
        held.setdefault((zone, spot_key), []).append('s%02de%d %s' % (int(s), int(e), title_by[(int(s), int(e))]))
    theme = {cells[0]: cells for cells in table.of(lrows, 'theme')}
    light, dark = theme['light'], theme['dark']
    page = ['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">',
            '<title>%s</title><style>' % H.escape(city_name),
            ':root { --ground: %s; --ink: %s; --soft: color-mix(in srgb, var(--ink) 62%%, transparent); --line: color-mix(in srgb, var(--ink) 12%%, transparent); }' % (light[3], light[4]),
            '@media (prefers-color-scheme: dark) { :root { --ground: %s; --ink: %s; } }' % (dark[3], dark[4]),
            'body { margin: 0; font: 300 17px/1.5 system-ui, sans-serif; color: var(--ink); background: var(--ground); } main { max-width: 1240px; margin: 0 auto; padding: 48px 24px 96px; }',
            'h1, h2, h3, p { margin: 0; font-weight: 300; } h1 { font-size: clamp(42px, 7vw, 88px); } h2 { font-size: 34px; margin-top: 56px; } .soft { color: var(--soft); }',
            '.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 14px; margin-top: 16px; }',
            '.card { border: 1px solid var(--line); border-radius: 14px; overflow: hidden; } .card img { width: 100%; aspect-ratio: 1; object-fit: cover; display: block; background: color-mix(in srgb, var(--ink) 5%, transparent); }',
            '.card .body { padding: 10px 12px; font-size: 14px; } .spots { margin: 14px 0 0; padding: 0; list-style: none; } .spots li { margin-top: 8px; }',
            'svg { width: 100%; height: auto; margin-top: 24px; }</style></head><body><main>',
            '<h1>%s</h1>' % H.escape(city_name),
            '<p class="soft">%d zones, %d pieces, %d things, %.0f MB - every piece its own file, every event its location</p>' % (len(zones), len(pieces), sum(p['things'] for p in pieces), sum(p['mb'] for p in pieces)),
            mapped(zones, pieces, spots)]
    for zone in zones.values():
        mine = [p for p in pieces if p['zone'] == zone['key']]
        page.append('<section><h2>%s <span class="soft">- %s</span></h2><p class="soft">%s</p>' % (H.escape(zone['name']), H.escape(zone['function']), H.escape(zone['said'])))
        page.append('<ul class="spots">')
        for spot in spots.get(zone['key'], []):
            events = held.get((zone['key'], spot['key']), [])
            page.append('<li><b style="font-weight:300">%s</b> <span class="soft">- %s%s</span></li>' % (H.escape(spot['name']), H.escape(spot['said']), H.escape(' Held here: ' + '; '.join(events) + '.') if events else ''))
        page.append('</ul><div class="grid">')
        for one in sorted(mine, key=lambda p: p['name']):
            inside = '<img src="%s-inside.png" alt="inside" loading="lazy">' % one['name'] if (out_dir / ('%s-inside.png' % one['name'])).exists() else ''
            page.append('<div class="card"><img src="%s.png" alt="%s" loading="lazy">%s<div class="body">%s<br><span class="soft">%s - %d things - %.1f MB</span></div></div>'
                        % (one['name'], H.escape(one['name']), inside, H.escape(one['name']), H.escape(one['kind']), one['things'], one['mb']))
        page.append('</div></section>')
    page.append('</main></body></html>')
    out = out_dir / 'index.html'
    out.write_text('\n'.join(page), encoding='utf-8')
    print('lady-city: %s' % out)
