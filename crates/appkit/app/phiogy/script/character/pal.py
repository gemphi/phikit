"""The phipal (data/character/pal.tsv): the designer's mannequin bodies and heads kept as items,
and Bata Bing made of them - his body, one of the heads seated on it, eyes, glasses.

    python -I pal.py item [name ...]   every body, head and nose of the designer's file in a
                                       file of its own under its kind, its picture beside it
    python -I pal.py build             him with each head in turn: a file and pictures of each,
                                       and the two sheets (the heads close up; the whole figure)

Nothing is fitted by eye. A head is seated by its neck's rim and his body's (the same 28
points round): moved rim onto rim, its neck drawn out to his from the chin down. His eyes go
where the head's own sockets are, as large as fill them without standing out through his
face. His glasses are sized by the distance between his eyes, pushed back until they first
meet his face, their temples ended on his ears. The designer's files are only read."""
import math
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import table
import usd

X, Y, Z = Vector((1.0, 0.0, 0.0)), Vector((0.0, 1.0, 0.0)), Vector((0.0, 0.0, 1.0))
FAR = 1.0      # metres: from how far off a head its surface is looked for
SCAN = 0.001   # metres between the places a socket's edge is looked for
HEAD = '# Written by script/character pal: do not edit.\n# kind\tname\tfile\tfrom\tobjects\tpoints\twide\tdeep\ttall\n'


def rows():
    """The table's rows - read patiently: the table is written by swapping a new copy into its
    place, and a read that lands in that instant is refused by Windows (the horse shot and
    the chin sheet were lost so, 4 Dec); a moment later it reads."""
    import time
    for attempt in range(40):
        try:
            return table.rows('pal')
        except PermissionError:
            if attempt == 39:
                raise
            time.sleep(0.25)


def number(word, at=0):
    return float(table.one(rows(), word)[at])


def folder():
    return table.source()['work'] / table.one(rows(), 'out')[0]


def kind(name):
    return dict(table.of(rows(), 'kind'))[name.split('-')[0]]


def items():
    """The table's items: name to its file and the objects it is there."""
    files = {key: table.place(where) / name for key, where, name in table.of(rows(), 'file')}
    return {name: {'file': files[file], 'object': [one.strip() for one in objects.split('|')]} for name, file, objects in table.of(rows(), 'item')}


def path(name):
    return folder() / 'item' / kind(name) / ('%s.blend' % name)


def fetched(file, names):
    """Objects of a file brought into this one, in the order named."""
    with bpy.data.libraries.load(str(file), link=False) as (there, here):
        missing = [name for name in names if name not in there.objects]
        if missing:
            raise SystemExit('pal: %s has no %s' % (file, ', '.join(missing)))
        here.objects = list(names)
    return list(here.objects)


def shaded(scene):
    """A scene pictured as the items are: Workbench, each thing in its material's colour."""
    scene.render.engine = 'BLENDER_WORKBENCH'
    shading = scene.display.shading
    shading.light, shading.color_type, shading.show_cavity = 'STUDIO', 'MATERIAL', True
    scene.render.film_transparent = True
    scene.render.resolution_percentage = 100


def eyed(scene):
    eye = bpy.data.objects.new('pal-eye', bpy.data.cameras.new('pal-eye'))
    scene.collection.objects.link(eye)
    eye.data.type, eye.data.clip_end = 'ORTHO', 100.0
    scene.camera = eye
    return eye


def taken(scene, eye, centre, way, wide, size, out):
    """One picture: of what lies round `centre`, `wide` across, from a way."""
    way = Vector(way).normalized()
    eye.data.ortho_scale = wide * max(1.0, size[0] / size[1])
    eye.location = Vector(centre) + way * 20
    eye.rotation_euler = (-way).to_track_quat('-Z', 'Y').to_euler()
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)


def box(things):
    """The corners of what some things take up, as they are shown."""
    deps = bpy.context.evaluated_depsgraph_get()
    corners = [obj.matrix_world @ Vector(corner) for obj in things for corner in obj.evaluated_get(deps).bound_box]
    return Vector(min(c[i] for c in corners) for i in range(3)), Vector(max(c[i] for c in corners) for i in range(3))


def kept(*only):
    """Every item (or the ones named) in a file of its own, pictured; and the list of them."""
    lines = []
    for name, item in items().items():
        if only and name not in only:
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        scene.name = name
        things = fetched(item['file'], item['object'])
        for obj in things:
            scene.collection.objects.link(obj)
        bpy.context.view_layer.update()
        out = path(name)
        out.parent.mkdir(parents=True, exist_ok=True)
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True)
        low, high = box(things)
        shaded(scene)
        taken(scene, eyed(scene), (low + high) / 2, (0.72, -0.62, 0.32), (high - low).length * 1.2, (640, 640), out.with_suffix('.png'))
        size = high - low
        lines.append('\t'.join([kind(name), name, '%s/%s.blend' % (kind(name), name), item['file'].name, '|'.join(item['object']), str(sum(len(obj.data.vertices) for obj in things)), '%.3f' % size.x, '%.3f' % size.y, '%.3f' % size.z]))
        print('pal: %-16s %s, %.3f tall' % (name, ' + '.join(item['object']), size.z), flush=True)
    if not only:
        text = HEAD + '\n'.join(sorted(lines)) + '\n'
        table.written(folder() / 'item' / 'item-list.tsv', text, encoding='utf-8', newline='\n')


def stood(scene, name):
    """An item's things in the scene, where the character stands: the designer's place for
    it along the row dropped, its turn and size made its mesh's own."""
    things = fetched(path(name), items()[name]['object'])
    for obj in things:
        scene.collection.objects.link(obj)
        obj.data = obj.data.copy()
        obj.location.x = obj.location.y = 0.0
        obj.data.transform(obj.matrix_basis)
        obj.matrix_basis = Matrix.Identity(4)
        obj.data.update()
    return things


def rims(mesh):
    """A mesh's open edges, each as its points in order round it."""
    held = bmesh.new()
    held.from_mesh(mesh)
    seen, out = set(), []
    for edge in held.edges:
        if not edge.is_boundary or edge in seen:
            continue
        run, cur, v = [edge.verts[0].index], edge, edge.verts[1]
        seen.add(edge)
        while v.index != run[0]:
            run.append(v.index)
            cur = next(e for e in v.link_edges if e.is_boundary and e not in seen)
            seen.add(cur)
            v = cur.other_vert(v)
        out.append(run)
    held.free()
    return out


def middle(mesh, run):
    return sum((mesh.vertices[i].co for i in run), Vector()) / len(run)


def across(mesh, run):
    return max(mesh.vertices[i].co.x for i in run) - min(mesh.vertices[i].co.x for i in run)


def angle(p, about):
    return math.atan2(p.y - about.y, p.x - about.x)


def seated(head, body, move=None):
    """A head seated on a body: moved so its neck's rim lies about the body's (or by a move
    given: another head's, so the two stand as the designer's file has them, one in the
    other), then each point of its rim set on the body's point the same way round, and its
    neck below the chin drawn out with them. The move, and how far the rim's points went at
    the most."""
    neck = max(rims(body.data), key=lambda run: across(body.data, run))
    mine = max(rims(head.data), key=lambda run: across(head.data, run))
    if len(neck) != len(mine):
        raise SystemExit('pal: the rims do not match: %d points and %d' % (len(mine), len(neck)))
    to, was = middle(body.data, neck), middle(head.data, mine)
    move = to - was if move is None else Vector(move)
    for v in head.data.vertices:
        v.co += move
    at = was + move  # where its rim's middle now is: each rim is gone round about its own
    theirs = sorted(neck, key=lambda i: angle(body.data.vertices[i].co, to))
    ours = sorted(mine, key=lambda i: angle(head.data.vertices[i].co, at))
    turn = [(angle(head.data.vertices[i].co, at), body.data.vertices[j].co - head.data.vertices[i].co) for i, j in zip(ours, theirs)]
    front = min(head.data.vertices[i].co.y for i in mine)
    low = min(head.data.vertices[i].co.z for i in mine)
    chin = min(v.co.z for v in head.data.vertices if v.co.y < front - number('chin'))

    def drawn(p):
        a = angle(p, at)
        k = next((n for n, (b, _) in enumerate(turn) if b > a), 0)
        (a0, d0), (a1, d1) = turn[k - 1], turn[k]
        span = (a1 - a0) % (2 * math.pi) or 1.0
        part = ((a - a0) % (2 * math.pi)) / span
        return d0.lerp(d1, min(max(part, 0.0), 1.0))
    for v in head.data.vertices:
        if v.co.z < chin:
            share = min((chin - v.co.z) / (chin - low), 1.0)
            v.co += drawn(v.co) * share * share * (3 - 2 * share)
    for i, j in zip(ours, theirs):
        head.data.vertices[i].co = body.data.vertices[j].co
    head.data.update()
    return move, max(by.length for _, by in turn), chin


def welded(body, head):
    """His head and body made one skin: the head's mesh taken into the body's, the points
    of the two rims that lie on each other made one, so no seam shows round his neck."""
    held = bmesh.new()
    held.from_mesh(body.data)
    held.from_mesh(head.data)
    bmesh.ops.remove_doubles(held, verts=[v for v in held.verts if v.is_boundary], dist=1e-5)
    whole = bpy.data.meshes.new('figure')
    held.to_mesh(whole)
    held.free()
    whole.materials.append(body.material_slots[0].material)
    for face_ in whole.polygons:
        face_.use_smooth, face_.material_index = True, 0
    body.data = whole
    bpy.data.objects.remove(head)
    return body


def tree(things):
    at, faces = [], []
    for obj in things:
        faces += [tuple(len(at) + i for i in face.vertices) for face in obj.data.polygons]
        at += [v.co.copy() for v in obj.data.vertices]
    return BVHTree.FromPolygons(at, faces)


def front(face, x, z):
    """How far forward his face lies at a place across and up (nothing there: None)."""
    hit = face.ray_cast(Vector((x, -FAR, z)), Y, 2 * FAR)[0]
    return hit.y if hit is not None else None


def sockets(head):
    """A head's eye sockets: where each one's own axis is (the small open rim at its back),
    his left's first."""
    small = sorted(rims(head.data), key=lambda run: across(head.data, run))[:2]
    return sorted((middle(head.data, run) for run in small), key=lambda p: -p.x)


def opening(face, axis):
    """A socket's opening on his face: its edges across and up, and how far forward its lids
    lie. A socket is a deep bowl with a hole through its floor; going out from its axis the
    bowl's wall comes forward fast, and where that stops, well forward of the floor, the
    face begins."""
    slope, forward, edges = number('lid'), number('lid', 1), []
    for way in (X, -X, Z, -Z):
        depth = [front(face, axis.x + way.x * SCAN * k, axis.z + way.z * SCAN * k) for k in range(60)]
        floor = next(d for d in depth if d is not None and d < depth[0] - forward)  # past the hole
        k = next(n for n in range(len(depth) - 1) if depth[n] is not None and depth[n + 1] is not None and depth[n] < floor - forward and depth[n] - depth[n + 1] < slope * SCAN)
        edges.append((SCAN * k, depth[k]))
    return edges[0][0] + edges[1][0], edges[2][0] + edges[3][0], sum(d for _, d in edges) / 4, (edges[0][0] - edges[1][0]) / 2, (edges[2][0] - edges[3][0]) / 2


def eyes(scene, face, head, mats):
    """His eyes: the LS character's own eye, one in each socket, as large as fills it
    without standing out through his face. The things, and what was measured."""
    file, name = table.one(rows(), 'eye')
    source = fetched(table.source()['work'] / file, [name])[0]
    mesh = source.data.copy()
    bpy.data.objects.remove(source)
    low, high = Vector(min(v.co[i] for v in mesh.vertices) for i in range(3)), Vector(max(v.co[i] for v in mesh.vertices) for i in range(3))
    centre, radius = (low + high) / 2, max(high - low) / 2
    # Her eye looks where its rig turns it; his looks straight ahead: turned so the middle
    # of its iris and pupil (every part of it but the first, its white) faces forward.
    dark = [face_.center - centre for face_ in mesh.polygons if face_.material_index > 0]
    gaze = sum(dark, Vector()).normalized()
    ahead = gaze.rotation_difference(-Y).to_matrix().to_4x4()
    recess, out, said = number('recess'), [], []
    for side, axis in zip(('L', 'R'), sockets(head)):
        wide, tall, lids, dx, dz = opening(face, axis)
        spot = Vector((axis.x + dx, 0.0, axis.z + dz))
        r = number('ball') * wide / 2
        while True:  # none of it may stand out through his face round the socket
            ball = Vector((spot.x, lids + recess + r, spot.z))
            through = False
            for a in range(24):
                for b in (0.5, 0.75, 0.97):
                    px, pz = spot.x + math.cos(a * math.pi / 12) * r * b, spot.z + math.sin(a * math.pi / 12) * r * b
                    skin = front(face, px, pz)
                    through = through or (skin is not None and skin > ball.y - math.sqrt(r * r - (r * b) ** 2) + 0.0005 and (abs(px - spot.x) > wide / 2 or abs(pz - spot.z) > tall / 2))
            if not through or r < tall / 2:
                break
            r *= number('shrink')
        made = bpy.data.objects.new('eye-%s' % side, mesh.copy())
        made.data.transform(Matrix.Translation(ball) @ Matrix.Scale(r / radius, 4) @ ahead @ Matrix.Translation(-centre))
        for slot, mat in enumerate(mats):  # slot by slot: clearing a mesh's materials would make every face its first's
            made.data.materials[slot] = mat
        scene.collection.objects.link(made)
        out.append(made)
        said.append((side, axis, wide, tall, lids, r))
    return out, said


def rounded(wide, tall, corner, nose, side, count=6):
    """A rounded square's outline, its points round it (x across, z up, about its middle);
    the lower corner on the nose's side (`side`: 1 where the nose lies toward -x) is rounded
    by `nose` instead, so the frame arches over the nose."""
    out = []
    for quarter, (sx, sz) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        r = nose if sz < 0 and sx == -side else corner
        for k in range(count + 1):
            a = (quarter + k / count) * math.pi / 2
            out.append(((wide / 2 - r) * sx + r * math.cos(a), (tall / 2 - r) * sz + r * math.sin(a)))
    return out


def bar(held, a, b, wide, thick, up=Z):
    """A bar from one place to another, `wide` up and down, `thick` across."""
    along = (b - a).normalized()
    side = along.cross(up).normalized()
    over = side.cross(along).normalized()
    ends = [[held.verts.new(end + over * sv * wide / 2 + side * sh * thick / 2) for sv, sh in ((1, 1), (1, -1), (-1, -1), (-1, 1))] for end in (a, b)]
    for k in range(4):
        held.faces.new((ends[0][k], ends[0][(k + 1) % 4], ends[1][(k + 1) % 4], ends[1][k]))
    held.faces.new(ends[0][::-1])
    held.faces.new(ends[1])


def glasses(scene, face, head, said, mats):
    """His glasses, made by measure on this head (pal.tsv): the frame's front, its lenses,
    its temples. The thing, and what was measured."""
    left, right = (Vector((axis.x, 0.0, axis.z)) for _, axis, *_ in said)
    apart = left.x - right.x
    bridge, rim, deep = number('bridge') * apart, number('rim') * apart, number('deep') * apart
    wide = apart - bridge
    tall = wide * number('tall')
    corner = tall * number('corner')
    clear, level = number('clear'), (left.z + right.z) / 2
    nose = tall * number('nose')
    lines = {side: (rounded(wide + 2 * rim, tall + 2 * rim, corner + rim, nose + rim, side), rounded(wide, tall, corner, nose, side)) for side in (1, -1)}
    # Pushed back until its back first meets his face: the foremost of his face behind it.
    behind = [(at.x + x, level + z) for side, at in ((1, left), (-1, right)) for line in lines[side] for x, z in line] + [(x * bridge / 8, level + tall * 0.2) for x in range(-4, 5)]
    met = [depth for depth in (front(face, x, z) for x, z in behind) if depth is not None]
    back = min(met) - clear
    held = bmesh.new()
    lens = []
    for which, side in ((1, left), (-1, right)):
        outer, inner = lines[which]
        ring = [[held.verts.new((side.x + x, y, level + z)) for x, z in line] for y in (back - deep, back) for line in (outer, inner)]
        count = len(outer)
        for k in range(count):
            n = (k + 1) % count
            for a, b in ((0, 1), (3, 2), (2, 0), (1, 3)):  # its front, its back, its outside, its inside
                held.faces.new((ring[a][k], ring[a][n], ring[b][n], ring[b][k]))
        lens.append(held.faces.new([held.verts.new((side.x + x, back - deep / 2, level + z)) for x, z in inner]))
    held.faces.ensure_lookup_table()
    top = level + tall * 0.22
    bar(held, Vector((right.x + wide / 2 + rim * 0.2, back - deep / 2, top)), Vector((left.x - wide / 2 - rim * 0.2, back - deep / 2, top)), rim, deep, Z)
    # Its temples: from the frame's outer edge back along his head to his ear.
    arm_wide, arm_thick = number('arm') * apart, number('arm', 1) * apart
    near, most = number('ear'), number('ear', 1)
    points = [v.co for v in head.data.vertices]
    widest = max(points, key=lambda p: p.x)
    part = [p for p in points if p.x > widest.x - near]
    has_ear = max(p.z for p in part) - min(p.z for p in part) < most
    start_z = level + tall / 2 * number('hinge')
    tip_z = max(p.z for p in part) + arm_wide / 2 if has_ear else start_z
    over = start_z
    if has_ear:  # the side of his skull, read just over his ear: the first height its outer part no longer reaches
        over = max(p.z for p in part)
        while (head_side(face, 1, widest.y, over) or 0.0) > widest.x - near:
            over += 0.002
    measured = []
    for sign in (1, -1):
        hinge = Vector((sign * (left.x + wide / 2 + rim - arm_thick / 2), back, start_z))
        skull = head_side(face, sign, widest.y, over)
        clearest = skull
        for k in range(1, 8):  # no part of the way there may pass through his head
            y = hinge.y + (widest.y - hinge.y) * k / 10
            there = head_side(face, sign, y, start_z + (tip_z - start_z) * k / 10)
            reach = (there - abs(hinge.x)) * 10 / k + abs(hinge.x) if there is not None else None
            clearest = max(clearest, reach) if reach is not None else clearest
        tip = Vector((sign * (clearest + clear + arm_thick / 2), widest.y, tip_z))
        bar(held, hinge, tip, arm_wide, arm_thick, Z)
        hook = number('hook') * apart
        bar(held, tip, tip + Vector((0.0, hook * 0.45, -hook * 0.9)), arm_wide * 0.85, arm_thick, Vector((0.0, 1.0, 0.3)))
        measured.append((hinge, tip))
    bmesh.ops.recalc_face_normals(held, faces=held.faces[:])
    mesh = bpy.data.meshes.new('glasses')
    for face_ in lens:
        face_.material_index = 1
    held.to_mesh(mesh)
    held.free()
    for mat in mats:
        mesh.materials.append(mat)
    thing = bpy.data.objects.new('glasses', mesh)
    scene.collection.objects.link(thing)
    soft = thing.modifiers.new('bevel', 'BEVEL')
    soft.width, soft.segments, soft.limit_method = number('bevel'), 2, 'ANGLE'
    return thing, {'apart': apart, 'lens': (wide, tall), 'rim': rim, 'back': back, 'ear': has_ear, 'temple': [(tip - hinge).length for hinge, tip in measured]}


def head_side(face, sign, y, z):
    """How far from his middle the side of his head lies, at a place along and up."""
    hit = face.ray_cast(Vector((sign * FAR, y, z)), X * -sign, FAR)[0]
    return abs(hit.x) if hit is not None else None


def toned(name, colour, alpha=1.0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*usd.hexed(colour), alpha)
    return mat


def made(head_name, body_name=None):
    """Him with one head, in a scene of his own: his body (another of the designer's men's
    bodies where one is named: a phipal of the cast), the head seated on it and made one
    skin with it, his eyes, his glasses. Everything of him, and what was measured."""
    key = table.one(rows(), 'who')[0]
    body_name = body_name or table.one(rows(), 'body')[0]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = '%s-%s' % (key, head_name)
    body = stood(scene, body_name)[0]
    head, *more = stood(scene, head_name)
    skin = body.material_slots[0].material
    for obj in [head, *more]:
        obj.data.materials.clear()
        obj.data.materials.append(skin)
    move, drawn, chin = seated(head, body)
    for obj in more:  # what is set on a head (its own nose) goes with it
        obj.data.transform(Matrix.Translation(move))
    smooth = head.modifiers.new('round', 'SUBSURF')
    smooth.levels = smooth.render_levels = int(number('round'))
    for face_ in head.data.polygons:
        face_.use_smooth = True
    face = tree([head, *more])
    point = [v.co.copy() for obj in (head, *more) for v in obj.data.vertices]
    eye_mats = [toned('eye-%s' % word, table.one(rows(), word)[0]) for word in ('white', 'iris', 'pupil')]
    balls, said = eyes(scene, face, head, eye_mats)
    lens = table.one(rows(), 'lens')
    worn, fact = glasses(scene, face, head, said, [toned('frame', table.one(rows(), 'frame')[0]), toned('lens', lens[0], float(lens[1]))])
    bpy.context.view_layer.update()
    low, high = box([body, head])
    head_low, head_high = box([head])
    body = welded(body, head)
    bpy.data.orphans_purge(do_recursive=True)  # what came along with her eye (its rig's own things) is not his
    bpy.context.view_layer.update()
    return {'scene': scene, 'body': body, 'eye': balls, 'glasses': worn, 'said': said, 'fact': fact, 'move': move, 'drawn': drawn, 'chin': chin,
            'box': (low, high), 'head': (head_low, head_high), 'face': face, 'point': point, 'more': more}


def build():
    """Him with each head in turn: a file and pictures of each; then the two sheets."""
    from PIL import Image, ImageDraw
    key, name = table.one(rows(), 'who')
    body_name, heads = table.one(rows(), 'body')[0], table.one(rows(), 'head')
    views = [(view, (float(x), float(y), float(z))) for view, x, y, z in table.of(rows(), 'view')]
    close, whole = table.one(rows(), 'close'), table.one(rows(), 'whole')
    out = folder()
    tiles, figures = {}, {}
    for head_name in heads:
        his = made(head_name)
        scene, body, said, fact, move, drawn, chin = (his[word] for word in ('scene', 'body', 'said', 'fact', 'move', 'drawn', 'chin'))
        (low, high), (head_low, head_high) = his['box'], his['head']
        print('pal: %s on %s: head moved (%.3f %.3f %.3f), its rim drawn out %.1f mm at the most, neck from z %.3f; he stands %.3f tall' % (head_name, body_name, *move, 1000 * drawn, chin, high.z), flush=True)
        for side, axis, wide, tall, lids, r in said:
            print('pal:   eye %s at x %.4f z %.4f, socket %.1f x %.1f mm, lids at y %.4f, ball radius %.1f mm' % (side, axis.x, axis.z, 1000 * wide, 1000 * tall, lids, 1000 * r), flush=True)
        print('pal:   glasses: eyes %.1f mm apart, lens %.1f x %.1f mm, rim %.1f mm, back of the frame at y %.4f, %s, temples %.0f and %.0f mm' % (
            1000 * fact['apart'], 1000 * fact['lens'][0], 1000 * fact['lens'][1], 1000 * fact['rim'], fact['back'], 'ears' if fact['ear'] else 'no ears: temples ended at the skull\'s widest', *(1000 * t for t in fact['temple'])), flush=True)
        saved = out / 'figure' / ('%s-%s.blend' % (key, head_name))
        saved.parent.mkdir(parents=True, exist_ok=True)
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=str(saved), compress=True)
        shaded(scene)
        eye = eyed(scene)
        centre = Vector((0.0, (head_low.y + head_high.y) / 2, (max(head_low.z, chin - 0.03) + head_high.z) / 2))
        for view, way in views:
            shot = out / 'picture' / ('%s-%s-%s.png' % (key, head_name, view))
            shot.parent.mkdir(parents=True, exist_ok=True)
            taken(scene, eye, centre, way, (head_high.z - chin + 0.03) * float(close[0]), (int(close[1]), int(close[2])), shot)
            tiles[(head_name, view)] = shot
        shot = out / 'picture' / ('%s-%s-whole.png' % (key, head_name))
        taken(scene, eye, (low + high) / 2, views[0][1], (high.z - low.z) * float(whole[0]), (int(whole[1]), int(whole[2])), shot)
        figures[head_name] = shot
    ground, ink, label = (244, 243, 240), (40, 40, 40), 30
    side = (int(close[1]), int(close[2]))
    sheet = Image.new('RGB', (side[0] * len(views), (side[1] + label) * len(heads)), ground)
    pen = ImageDraw.Draw(sheet)
    for row, head_name in enumerate(heads):
        for col, (view, _) in enumerate(views):
            tile = Image.open(tiles[(head_name, view)]).convert('RGBA')
            sheet.paste(tile, (col * side[0], row * (side[1] + label) + label), tile)
            pen.text((col * side[0] + 10, row * (side[1] + label) + 8), '%s - %s - %s' % (name, head_name, view), fill=ink)
    figure_side = (int(whole[1]), int(whole[2]))
    figure = Image.new('RGB', (figure_side[0] * len(heads), figure_side[1] + label), ground)
    pen = ImageDraw.Draw(figure)
    for col, head_name in enumerate(heads):
        tile = Image.open(figures[head_name]).convert('RGBA')
        figure.paste(tile, (col * figure_side[0], label), tile)
        pen.text((col * figure_side[0] + 10, 8), '%s - %s on %s' % (name, head_name, body_name), fill=ink)
    (out / 'sheet').mkdir(parents=True, exist_ok=True)
    sheet.save(out / 'sheet' / ('%s-head.png' % key))
    figure.save(out / 'sheet' / ('%s-figure.png' % key))
    print('pal: sheets in %s' % (out / 'sheet'))


if __name__ == '__main__':
    match sys.argv[1:2]:
        case ['item']:
            kept(*sys.argv[2:])
        case ['build']:
            build()
        case _:
            raise SystemExit(__doc__)
