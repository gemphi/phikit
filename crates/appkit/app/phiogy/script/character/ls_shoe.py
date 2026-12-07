"""The LS fashion house's shoe lines (data/character/ls-fashion.tsv and ls-fashion-<line>.tsv):
each form of a line's boot made as a file of its own under its kind in the work folder's item
tree, and measured.

    <work>/item/<kind>/<file>.blend      the shoe: the designer's three pieces with their points
                                         moved (ls_shoe_shape.py), in the house's colours
    data/character/ls-fashion-<line>-measure.tsv   what each measures (heel, shaft, girths, length)

The designer's boot is only read: its pieces are brought into an empty file, never saved.
  python -I -u ls_shoe.py [line [shoe ...]]   every line, one line, or the shoes of it named."""
import math
import sys
from pathlib import Path

import bpy
import bmesh  # after bpy: the bpy module puts it on the path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import item
import ls_shoe_shape as shape
import table

def shoes(table_rows):
    return [{'key': key, 'file': file, 'kind': kind, 'name': name, 'what': what, 'who': who.split('|'), 'after': after.split('|')}
            for key, file, kind, name, what, who, after in table.of(table_rows, 'shoe')]


def colours(table_rows):
    return {name: {'hex': hexa, 'gloss': float(g), 'metal': float(m), 'clear': float(c), 'what': what}
            for name, hexa, g, m, c, what in table.of(table_rows, 'colour')}


def path(shoe):
    return item.folder() / shoe['kind'] / ('%s.blend' % shoe['file'])


def linear(hexa):
    """A hex colour as Blender's linear numbers."""
    def one(c):
        c = int(c, 16) / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return [one(hexa[i:i + 2]) for i in (1, 3, 5)]


def material(name, colour, shine):
    """A house colour as a material: its node whole (metal is metal), its Workbench colour with
    a metal's shine at `shine` (whole metal reflects the dark studio there)."""
    mat = bpy.data.materials.new(name)
    rgb = linear(colour['hex'])
    alpha = 1.0 - colour['clear']
    mat.diffuse_color = (*rgb, alpha)
    mat.roughness, mat.metallic = 1.0 - colour['gloss'], colour['metal'] * shine
    node = mat.node_tree.nodes.get('Principled BSDF')
    node.inputs['Base Color'].default_value = (*rgb, 1.0)
    node.inputs['Roughness'].default_value = 1.0 - colour['gloss']
    node.inputs['Metallic'].default_value = colour['metal']
    node.inputs['Alpha'].default_value = alpha
    if colour['clear']:
        mat.surface_render_method = 'BLENDED'
    return mat


def brought(table_rows):
    """The line's boot's three pieces brought into an empty file: {piece: object}."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    names = dict(table.of(table_rows, 'piece'))
    source = item.path(table.one(table_rows, 'source')[0])
    with bpy.data.libraries.load(str(source), link=False) as (there, here):
        here.objects = [name for name in there.objects if name in names.values()]
    objects = {piece: bpy.data.objects[name] for piece, name in names.items()}
    for obj in objects.values():
        # the designer's placing of a piece (a side detail set off by its object) put into its
        # points, so every piece's points are where they stand
        obj.data.transform(obj.matrix_world)
        obj.matrix_world.identity()
    return objects, source


def finished_surface(objects):
    """Each piece's finished (subdivided) points, where they stand."""
    deps = bpy.context.evaluated_depsgraph_get()
    out = {}
    for piece, obj in objects.items():
        mesh = obj.evaluated_get(deps).to_mesh()
        out[piece] = [tuple(obj.matrix_world @ v.co) for v in mesh.vertices]
        obj.evaluated_get(deps).to_mesh_clear()
    return out


def placed(objects, new):
    for piece, obj in objects.items():
        obj.data.vertices.foreach_set('co', [c for q in new[piece] for c in q])
        obj.data.update()


def creases(obj):
    """The designer's edge creases (0 where there are none)."""
    crease = obj.data.attributes.get('crease_edge')
    return [crease.data[i].value if crease else 0.0 for i in range(len(obj.data.edges))]


def seamed(obj, parts, seam, designer):
    """The edges between a seamed part's faces and another part's creased as the table says, so
    the finished surface keeps that edge on its line (smoothing would draw it off into teeth).
    Every other edge keeps the designer's crease."""
    sides = {}
    for face, part in zip(obj.data.polygons, parts):
        for key in face.edge_keys:
            sides.setdefault(key, set()).add(part)
    sharp = {key: max(seam.get(part, [0.0])[0] for part in both) for key, both in sides.items() if len(both) > 1}
    crease = obj.data.attributes.get('crease_edge') or obj.data.attributes.new('crease_edge', 'FLOAT', 'EDGE')
    crease.data.foreach_set('value', [max(was, sharp.get(tuple(sorted(e.vertices)), 0.0))
                                      for was, e in zip(designer, obj.data.edges)])
    obj.data.update()


def fitted(objects, pieces, form, check, seam, build):
    """The form's points, turned so the finished heel stands at the table's height and set so
    the finished sole stands on the ground (the subdivided surface sits inside the points it is
    made from, so both are read from it, not from the points). Stops if it cannot."""
    want, height = form['heel']['height'], form['heel']['height']
    designer = creases(objects[shape.UPPER])
    for _ in range(int(check['tries'][0])):
        new, parts, angle = build.shaped(pieces, form, height)
        seamed(objects[shape.UPPER], parts[shape.UPPER], seam, designer)
        placed(objects, new)
        low = min(p[2] for points in finished_surface(objects).values() for p in points)
        new = {piece: [(x, y, z - low) for x, y, z in points] for piece, points in new.items()}
        placed(objects, new)
        finished = finished_surface(objects)
        miss = want - shape.seat(finished['sole'], form['how']['seat'][0])[1]
        if abs(miss) <= check['heel'][0]:
            break
        height += miss
    else:
        raise RuntimeError('%s: its heel stands %.4f m from the table\'s %.3f m after %d turns' % (form['key'], -miss, want, int(check['tries'][0])))
    under = min(p[2] for points in finished.values() for p in points)
    if under < -check['ground'][0]:
        raise RuntimeError('%s: its finished surface reaches %.4f m under the ground' % (form['key'], -under))
    folds = build.folded(pieces, new, check['fold'][0])
    if folds:
        raise RuntimeError('%s: it folds back on itself at %s' % (form['key'], folds[:8]))
    return new, parts, angle, finished


def read(objects):
    """Each piece's points, edges and faces as its mesh has them."""
    return {piece: ([tuple(v.co) for v in obj.data.vertices], [tuple(e.vertices) for e in obj.data.edges],
                    [tuple(f.vertices) for f in obj.data.polygons]) for piece, obj in objects.items()}


def cut_off(objects, pieces, form, gone, build):
    """A cut form's upper: the dropped points deleted from its mesh (its UVs kept), which must
    then be the pieces the shaping cuts; the cut pieces."""
    mesh = objects[shape.UPPER].data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[i] for i in gone], context='VERTS')
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    want = build.cut(pieces, form)[shape.UPPER][2]
    have = [tuple(f.vertices) for f in mesh.polygons]
    if have != list(want):
        raise RuntimeError('%s: the cut mesh is not the cut the shaping reads (%d faces, %d wanted)' % (form['key'], len(have), len(want)))
    return build.cut(pieces, form)


def made(table_rows, shoe):
    """One shoe made, checked and saved. Its measures."""
    objects, source = brought(table_rows)
    build = shape.builder(table_rows)
    form = build.form(table_rows, shoe['key'])
    pieces = shape.on_last(read(objects), table_rows)
    gone = build.dropped(pieces, form)
    if gone:
        pieces = cut_off(objects, pieces, form, gone, build)
    new, parts, angle, finished = fitted(objects, pieces, form, shape.numbers(table_rows, 'check'),
                                         shape.numbers(table_rows, 'seam'), build)
    paint, known = build.painted(table_rows, shoe['key']), colours(table_rows)
    shine = shape.numbers(table_rows, 'shine')['metal'][0]
    holder = bpy.data.collections.new(shoe['file'])
    scene = bpy.context.scene
    scene.name = shoe['file']
    scene.collection.children.link(holder)
    made_mats = {}
    for piece, obj in objects.items():
        holder.objects.link(obj)
        obj.data.materials.clear()
        index = {}
        for part in sorted(set(parts[piece])):
            key = '%s-%s' % (shoe['file'], part.replace(':', '-'))
            if key not in made_mats:
                made_mats[key] = material(key, known[paint[part]], shine)
            index[part] = len(obj.data.materials)
            obj.data.materials.append(made_mats[key])
        obj.data.polygons.foreach_set('material_index', [index[part] for part in parts[piece]])
        obj.name = '%s %s' % (shoe['file'], piece)
    out = path(shoe)
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True)
    return measured(finished, pieces, new, form, angle, out, source, shape.numbers(table_rows, 'gauge'), build)


def hull(points):
    """The convex hull of flat points, in order (monotone chain)."""
    points = sorted(set(points))
    if len(points) < 3:
        return points
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    low, high = [], []
    for p in points:
        while len(low) >= 2 and cross(low[-2], low[-1], p) <= 0:
            low.pop()
        low.append(p)
    for p in reversed(points):
        while len(high) >= 2 and cross(high[-2], high[-1], p) <= 0:
            high.pop()
        high.append(p)
    return low[:-1] + high[:-1]


def round_length(points):
    ring = hull(points)
    return sum(math.dist(a, b) for a, b in zip(ring, ring[1:] + ring[:1])) if len(ring) > 2 else 0.0


def girth(points, height, slab):
    """The length round a slice of the shoe `slab` thick each way, at a height."""
    return round_length([(p[0], p[1]) for p in points if abs(p[2] - height) < slab])


def measured(finished, pieces, new, form, angle, out, source, gauge, build):
    """What a made shoe measures, from its finished (subdivided) surface; a girth the shaft is
    too short to have is None."""
    upper, sole = finished['upper'], finished['sole']
    every = [p for points in finished.values() for p in points]
    slab = gauge['slab'][0]
    line = build.top_line(pieces)
    top_ring = [new['upper'][i] for i in line]
    source_platform, platform = build.platforms(pieces, new, form)
    lowest = min(p[2] for p in top_ring)
    step, split = gauge['step'][0], gauge['split'][0]
    count = int((lowest - gauge['under'][0] - gauge['low'][0]) / step) + 1
    girths = [(h, girth(upper, h, slab)) for h in (gauge['low'][0] + n * step for n in range(max(count, 0)))]
    calf = max((g for g in girths if g[0] >= split), key=lambda g: g[1], default=(None, None))
    ankle = min((g for g in girths if g[0] <= split), key=lambda g: g[1], default=(None, None))
    ball = form['pitch']['ball'][0]
    tip = min(p[1] for p in every)
    return {
        'top': shape.mean(p[2] for p in top_ring), 'top_high': max(p[2] for p in top_ring), 'top_low': lowest,
        'top_front': min(top_ring, key=lambda p: p[1])[2], 'top_back': max(top_ring, key=lambda p: p[1])[2],
        'top_girth': girth(upper, lowest - gauge['under'][0], slab), 'calf_girth': calf[1], 'calf_at': calf[0],
        'ankle_girth': ankle[1], 'ankle_at': ankle[0],
        'ball_girth': round_length([(p[0], p[2]) for p in upper + sole if abs(p[1] - ball) < slab]),
        'heel': shape.seat(sole, form['how']['seat'][0])[1], 'pitch': angle, 'length': max(p[1] for p in every) - tip,
        'sole_length': max(q[1] for q in sole) - min(q[1] for q in sole), 'width': max(p[0] for p in every) - min(p[0] for p in every),
        'ground': round(min(p[2] for p in every), 4) + 0.0,
        'source_top': shape.mean(pieces['upper'][0][i][2] for i in line),
        'source_heel': shape.seat(pieces['sole'][0], form['how']['seat'][0])[1], 'platform': platform, 'source_platform': source_platform,
        'points': sum(len(points) for points in pieces.values()), 'file': str(out), 'source': str(source),
    }


ORDER = ('top', 'top_high', 'top_low', 'top_front', 'top_back', 'top_girth', 'calf_girth', 'calf_at', 'ankle_girth', 'ankle_at',
         'ball_girth', 'heel', 'pitch', 'length', 'sole_length', 'width', 'ground', 'source_top', 'source_heel', 'platform', 'source_platform', 'points', 'file', 'source')


def written(line, found):
    """A line's measures table, its text made whole before the file is opened; the shoes not
    made this time keep the rows they had."""
    name = shape.measure_table(line)
    head = ('# Written by script/character/ls_shoe.py: do not edit. What each shoe of the LS fashion house\'s\n'
            '# line %s measures, from its finished surface (metres; pitch in degrees; source_top: the\n'
            '# designer\'s boot\'s top; points: the designer\'s, all kept).\n'
            '# measure\tshoe\t' % line + '\t'.join(ORDER) + '\n')
    old = {}
    file = table.DATA / ('%s.tsv' % name)
    if file.exists():
        old = {row[1]: row for row in table.rows(name) if row[0] == 'measure'}
    for key, m in found.items():
        old[key] = ['measure', key] + ['-' if m[k] is None else ('%.4f' % m[k]) if isinstance(m[k], float) else str(m[k]) for k in ORDER]
    text = head + ''.join('\t'.join(row) + '\n' for row in old.values())
    table.written(file, text, encoding='utf-8')


def run(*words):
    every, only = shape.chosen(words)
    for line in every:
        table_rows = shape.rows(line)
        found = {}
        for shoe in shoes(table_rows):
            if only and shoe['key'] not in only:
                continue
            found[shoe['key']] = made(table_rows, shoe)
            m = found[shoe['key']]
            print('SHOE\t%s\t%s\t%s\theel %.4f\ttop %.3f\tground %.4f\tpitch %.1f' % (line, shoe['key'], m['file'], m['heel'], m['top'], m['ground'], m['pitch']), flush=True)
        written(line, found)


if __name__ == '__main__':
    run(*sys.argv[1:])
