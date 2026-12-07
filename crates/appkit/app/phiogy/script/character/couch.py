"""The stage's couches (data/character/couch.tsv). Phiogy's salon couches are brought in from
their USD files and fine-tuned as they stand - their bases raised on longer legs, their
velvet buttoned in real dips, their seat cushions swelled to sit on - and one couch more is
built here of cushions: a pleated skirt, a deep seat, rolled arms, loose cushions set on their
corners. In memory only: the salon's own files are not rewritten."""
import math
import re

import bmesh
import bpy
from mathutils import Matrix, Vector, kdtree

import prop
import table
import usd

UP = Vector((0.0, 0.0, 1.0))
FACING = 0.5      # a face looks a way where its normal lies this far along it
BEAD = 0.011      # a trim bead's radius
BEADS = 0.034     # how far apart a trim's beads are
ACROSS = 20       # how many faces across a cushion is made of


def rows():
    return table.rows('couch')


def stem(name):
    """A part's name without its number."""
    return re.sub(r'[\d._-]+$', '', name)


def eased(share):
    """A share of the way, eased at both ends."""
    share = min(max(share, 0.0), 1.0)
    return share * share * (3 - 2 * share)


def arched(share):
    """A share of the way, as a quarter circle rises: steep at first, level at the end."""
    share = min(max(share, 0.0), 1.0)
    return (1 - (1 - share) ** 2) ** 0.5


def brought(path):
    """A thing brought in from its USD file: its root, and every thing of it."""
    before = set(bpy.data.objects)
    bpy.ops.wm.usd_import(filepath=str(path))
    new = [obj for obj in bpy.data.objects if obj not in before]
    bpy.context.view_layer.update()
    return next(obj for obj in new if obj.parent is None), new


def parts(things):
    """A brought thing's meshes by part, each with a mesh of its own."""
    out = {}
    for obj in things:
        if obj.type == 'MESH':
            obj.data = obj.data.copy()
            out.setdefault(stem(obj.name), []).append(obj)
    return out


def worked(obj, work):
    """A thing's mesh worked on where it stands in the world: `work(held, flip)`, `flip` -1
    where the thing is mirrored (its faces' normals then look inward)."""
    held = bmesh.new()
    held.from_mesh(obj.data)
    held.transform(obj.matrix_world)
    held.normal_update()
    work(held, -1.0 if obj.matrix_world.determinant() < 0 else 1.0)
    held.transform(obj.matrix_world.inverted())
    held.normal_update()
    held.to_mesh(obj.data)
    held.free()


def gridded(held, looks, step, axes):
    """The faces that look a way, cut into a grid along axes."""
    for axis in axes:
        way = Vector([float(i == axis) for i in range(3)])
        reach = [v.co[axis] for face in held.faces if looks(face) for v in face.verts]
        low, high = min(reach), max(reach)
        for k in range(1, int((high - low) / step)):
            faces = [face for face in held.faces if looks(face)]
            geom = list({v for face in faces for v in face.verts}) + list({e for face in faces for e in face.edges}) + faces
            bmesh.ops.bisect_plane(held, geom=geom, plane_co=way * (low + k * step), plane_no=way)
        held.normal_update()


def faced(held, looks):
    """The points of the faces that look a way, apart from their rim (the points other faces
    share): the points; and how far a place is from the rim."""
    inner = {v for face in held.faces if looks(face) for v in face.verts}
    rim = [v for v in inner if any(not looks(face) for face in v.link_faces)]
    edge = kdtree.KDTree(len(rim))
    for index, v in enumerate(rim):
        edge.insert(v.co, index)
    edge.balance()
    return inner - set(rim), lambda place: edge.find(place)[2]


def off(place, a, b):
    """How far a place is from the line between two others."""
    along = b - a
    return (place - a - along * min(max((place - a).dot(along) / max(along.length_squared, 1e-12), 0.0), 1.0)).length


def raised(found, leg, tall, by):
    """A couch's base stood higher: its legs made longer, all they carry lifted as much."""
    for name, things in found.items():
        for obj in things:
            if name == leg:
                worked(obj, lambda held, flip: [setattr(v.co, 'z', v.co.z * (tall + by) / tall) for v in held.verts])
            else:
                worked(obj, lambda held, flip: bmesh.ops.translate(held, verts=held.verts, vec=UP * by))


def dipped(obj, spots, swell, wide, margin, step):
    """A velvet's front buttoned in dips: its face divided fine and swelled out, but at its
    buttons (`spots`), along the lines between them, and at its edge."""
    near = kdtree.KDTree(len(spots))
    for index, spot in enumerate(spots):
        near.insert(spot, index)
    near.balance()

    def work(held, flip):
        looks = lambda face: flip * face.normal.y < -FACING
        gridded(held, looks, step, (0, 2))
        faces = [face for face in held.faces if looks(face)]
        way = sum((face.normal * face.calc_area() for face in faces), Vector()).normalized() * flip
        inner, edge = faced(held, looks)
        for v in inner:
            flat = lambda spot: spot + way * (v.co - spot).dot(way)
            first, *others = [flat(spot) for spot, _, _ in near.find_n(v.co, 3)]
            crease = min(off(v.co, first, other) for other in others)
            v.co += way * swell * eased(edge(v.co) / margin) * eased((v.co - first).length / wide) * (0.5 + 0.5 * eased(crease / (0.4 * wide)))
    worked(obj, work)


def crowned(obj, rise, deep, wide, step):
    """A seat cushion swelled to sit on: its top divided fine and risen as an arch from its
    edge, with a dip at its middle."""
    def work(held, flip):
        looks = lambda face: flip * face.normal.z > FACING
        gridded(held, looks, step, (0, 1))
        inner, edge = faced(held, looks)
        low, high = [Vector(pick(v.co[i] for v in inner) for i in range(3)) for pick in (min, max)]
        middle, reach = (low + high) / 2, 0.45 * min(high.x - low.x, high.y - low.y)
        for v in inner:
            v.co.z += rise * arched(edge(v.co) / reach) - deep * math.exp(-((v.co - middle).to_2d().length / wide) ** 2)
    worked(obj, work)


def tuned(things):
    """A salon couch fine-tuned as the table says: raised, dipped, crowned."""
    table_rows, found = rows(), parts(things)
    for leg, tall, by in table.of(table_rows, 'raise'):
        raised(found, leg, float(tall), float(by))
    for part, button, swell, wide, margin, step in table.of(table_rows, 'dip'):
        spots = [obj.matrix_world @ (sum((Vector(corner) for corner in obj.bound_box), Vector()) / 8) for obj in found.get(button, [])]
        for obj in found.get(part, []) if len(spots) >= 3 else []:
            dipped(obj, spots, float(swell), float(wide), float(margin), float(step))
    for part, rise, deep, wide, step in table.of(table_rows, 'crown'):
        for obj in found.get(part, []):
            crowned(obj, float(rise), float(deep), float(wide), float(step))
    for obj in things:
        if obj.type == 'MESH':
            for face in obj.data.polygons:
                face.use_smooth = True


def placed(spin, lean, turn, at):
    """Where a part of the built couch goes: turned about its own upright, leant back, turned
    about the couch's upright, set at its place."""
    about = lambda degrees, axis: Matrix.Rotation(math.radians(degrees), 4, axis)
    return Matrix.Translation(at) @ about(turn, 'Z') @ about(lean, 'X') @ about(spin, 'Z')


def thing(scene, name, points, faces, slots, looks, soft=True):
    """A part of the built couch as a thing in the scene: its points, its faces, each face's
    look among its looks; `soft`: shown rounded (a cushion), or with its folds sharp."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(p) for p in points], [], faces)
    for look in looks:
        mesh.materials.append(look)
    for face, slot in zip(mesh.polygons, slots):
        face.material_index, face.use_smooth = slot, soft
    made = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(made)
    return made


def pillow(size, dips, deep):
    """A cushion lying flat, its middle at the origin: plump, sewn shut round its edge, with
    dips across and deep in its top. Its points, its faces, and its edge's points in turn."""
    wide, long, thick = size
    across, down = dips
    spots = [Vector(((2 * i + 1) / across - 1, (2 * j + 1) / down - 1)) for i in range(across) for j in range(down)]
    reach = 0.5 / max(across, down)
    n, points, top, under = ACROSS, [], {}, {}
    for i in range(n + 1):
        for j in range(n + 1):
            u, v = 2 * i / n - 1, 2 * j / n - 1
            swell = thick / 2 * ((1 - u ** 4) * (1 - v ** 4)) ** 0.5
            dip = sum(math.exp(-((Vector((u, v)) - spot).length / reach) ** 2) for spot in spots) * deep * min(swell / (thick / 2), 1.0)
            top[i, j] = len(points)
            points.append(Vector((wide / 2 * u, long / 2 * v, swell - dip)))
            if abs(u) < 1 and abs(v) < 1:
                under[i, j] = len(points)
                points.append(Vector((wide / 2 * u, long / 2 * v, -swell)))
    below = lambda i, j: under.get((i, j), top[i, j])
    faces = [(top[i, j], top[i + 1, j], top[i + 1, j + 1], top[i, j + 1]) for i in range(n) for j in range(n)]
    faces += [(below(i, j + 1), below(i + 1, j + 1), below(i + 1, j), below(i, j)) for i in range(n) for j in range(n)]
    rim = [top[i, 0] for i in range(n)] + [top[n, j] for j in range(n)] + [top[i, n] for i in range(n, 0, -1)] + [top[0, j] for j in range(n, 0, -1)]
    return points, faces, [points[index] for index in rim]


def beaded(line):
    """A trim of beads along a closed line: its points and its faces."""
    held = bmesh.new()
    total = sum((b - a).length for a, b in zip(line, line[1:] + line[:1]))
    gone, want = 0.0, 0.0
    for a, b in zip(line, line[1:] + line[:1]):
        while want <= gone + (b - a).length:
            bmesh.ops.create_icosphere(held, subdivisions=1, radius=BEAD, matrix=Matrix.Translation(a + (b - a) * ((want - gone) / max((b - a).length, 1e-9))))
            want += total / max(round(total / BEADS), 1)
        gone += (b - a).length
    out = [v.co.copy() for v in held.verts], [tuple(v.index for v in face.verts) for face in held.faces]
    held.free()
    return out


def rolled(long, thick):
    """A roll lying along y, its middle at the origin, a button's dip in each end: its points,
    its faces, and which faces are its ends."""
    half, turn = long / 2, 0.3 * thick
    outline = [(0.0, -half + 0.4 * turn), (0.25 * thick, -half + 0.4 * turn), (0.3 * thick, -half), (0.75 * thick, -half), (thick, -half + turn),
               (thick, half - turn), (0.75 * thick, half), (0.3 * thick, half), (0.25 * thick, half - 0.4 * turn), (0.0, half - 0.4 * turn)]
    points, faces = prop.turned(outline, 1.0)
    rings = len(outline) - 1
    ends = [ring in (0, 1, rings - 2, rings - 1) for ring in range(rings) for _ in range(len(faces) // rings)]
    return [Vector((p.x, p.z, p.y)) for p in points], [tuple(reversed(face)) for face in faces], ends


def skirted(wide, deep, tall, apart, fold):
    """A pleated skirt round a base, from the floor up, closed on top: its points, its faces."""
    corners = [Vector((-wide / 2, -deep / 2)), Vector((wide / 2, -deep / 2)), Vector((wide / 2, deep / 2)), Vector((-wide / 2, deep / 2))]
    line = []
    for a, b in zip(corners, corners[1:] + corners[:1]):
        count = 2 * max(round((b - a).length / apart), 1)
        out = Vector(((b - a).y, -(b - a).x)).normalized()
        line += [a + (b - a) * (k / count) + out * (fold if k % 2 else 0.0) for k in range(count)]
    n = len(line)
    points = [Vector((p.x, p.y, 0.0)) for p in line] + [Vector((p.x, p.y, tall)) for p in line]
    return points, [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)] + [tuple(range(n, 2 * n))]


def built(scene, name):
    """The couch built here, by its rows: its root, and every thing of it."""
    table_rows = rows()
    number = lambda cells: [float(cell) for cell in cells]
    look = {}
    for word, colour in table.of(table_rows, 'look'):
        look[word] = bpy.data.materials.new('couch-%s' % word)
        look[word].diffuse_color = (*usd.hexed(colour), 1.0)
    root = bpy.data.objects.new(name, None)
    scene.collection.objects.link(root)
    made = []
    for couch, wears, *cells in table.of(table_rows, 'skirt'):
        if couch == name:
            wide, deep, tall, apart, fold = number(cells)
            points, faces = skirted(wide, deep, tall, apart, fold)
            made.append(thing(scene, '%s-skirt' % name, points, faces, [0] * len(faces), [look[wears]], soft=False))
    for couch, part, wears, trim, *cells in table.of(table_rows, 'pillow'):
        if couch == name:
            wide, deep, thick, across, down, dip, x, y, z, spin, lean, turn = number(cells)
            points, faces, rim = pillow((wide, deep, thick), (int(across), int(down)), dip)
            slots, looks = [0] * len(faces), [look[wears]]
            if trim != '-':
                beads, more = beaded(rim)
                faces += [tuple(index + len(points) for index in face) for face in more]
                points, slots, looks = points + beads, slots + [1] * len(more), looks + [look[trim]]
            lies = placed(spin, lean, turn, Vector((x, y, z)))
            made.append(thing(scene, '%s-%s' % (name, part), [lies @ p for p in points], faces, slots, looks))
    for couch, part, wears, end, *cells in table.of(table_rows, 'roll'):
        if couch == name:
            long, thick, x, y, z, turn = number(cells)
            points, faces, ends = rolled(long, thick)
            lies = placed(0.0, 0.0, turn, Vector((x, y, z)))
            made.append(thing(scene, '%s-%s' % (name, part), [lies @ p for p in points], faces, [int(one) for one in ends], [look[wears], look[end]]))
    for one in made:
        one.parent = root
    bpy.context.view_layer.update()
    return root, [root, *made]


def shone(things, dress=None):
    """A salon couch's own looks lifted for the stage (couch.tsv's `salon` rows): its velvet
    (a look more red than anything else) and its gilt (a look more yellow) each given the
    row's colour and shine; in memory only. `dress`: a couch of the suite's own colours
    instead - word to colour."""
    told = {word: (usd.hexed((dress or {}).get(word, colour)), float(metal), float(rough)) for word, colour, metal, rough in table.of(rows(), 'salon')}
    for look in {slot.material for obj in things if obj.type == 'MESH' for slot in obj.material_slots if slot.material}:
        red, green, blue = look.diffuse_color[:3]
        word = 'velvet' if red > 2 * green and red > 2 * blue else 'gilt' if red > 1.4 * blue and green > 1.2 * blue else None
        if word in told:
            fresh = look.copy()
            fresh.diffuse_color, fresh.metallic, fresh.roughness = (*told[word][0], 1.0), told[word][1], told[word][2]
            for obj in things:
                for slot in (obj.material_slots if obj.type == 'MESH' else []):
                    if slot.material is look:
                        slot.material = fresh


def made(scene, name):
    """A couch of the stage by its name: the one built here, or a salon couch brought in and
    fine-tuned. Its root, and every thing of it."""
    table_rows = rows()
    if any(cells[0] == name for word in ('skirt', 'pillow', 'roll') for cells in table.of(table_rows, word)):
        return built(scene, name)
    # A couch of the suite (`suite` rows) is a salon couch's form in its own velvet and gilt.
    suite = {cells[0]: (cells[1], {'velvet': cells[2], 'gilt': cells[3]}) for cells in table.of(table_rows, 'suite')}
    form, dress = suite.get(name, (name, None))
    root, things = brought(table.HERE / table.one(table_rows, 'asset')[0] / ('%s.usda' % form))
    tuned(things)
    shone(things, dress)
    return root, things
