"""The eyebrows built in code (`data/character/brow.tsv`), beside the file's own pair: sixteen
shapes, each made of single hairs laid on the skin (the user, 1 December 2026: eyebrows and
eyelashes "varied into 16 variants"). A brow is an outline (where it starts, how high and
where it arches, how thick it is at its head, its body and its tail) filled with short hairs
that grow the way brow hairs do: up at the head, a herringbone through the body (the lower
hairs up and along, the upper ones down and along) and along the line at the tail. Each hair
is a thin ribbon on the skin, its root a little off it and its tip a little further.

The brow is drawn on a cylinder round the head's upright axis (`AXIS`, `RADIUS`), `s` the
way round it (mm from the middle of the face) and `z` up, and every point is laid on the
skin by a ray in from that cylinder, so a brow wraps round the brow bone as the file's does.
Each point takes the skin's bone weights where it lies, so the face's controls (brow.high,
brow.tilt, brow.peak, brow.thin ...) move it with the skin under it.
Everything is in Blender's world (z up, the front -y); a brow is made for the left side
(x > 0) and mirrored."""
import contextlib
import math
import random
import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import hairdo
import table
AXIS = Vector((0.0, -0.02, 0.0))
RADIUS = 0.088
LOOK = 'brow'
def designs(name):
    """A table's styles (`brow.tsv`, `lash.tsv`): name and its measures."""
    out = []
    for style, made in table.of(table.rows(name), name):
        out.append((style, {k: float(v) for k, v in (one.split('=') for one in made.split())}))
    return out
def worn(name):
    """Who wears which style of a table: a character's key to the style."""
    return dict(table.of(table.rows(name), 'worn'))
def onto(skin, s, z, lift):
    """Where a point of the cylinder (s, z, in metres) lies on the skin, `lift` off it, and
    the skin's outward normal there."""
    turn = s / RADIUS
    out = Vector((math.sin(turn), -math.cos(turn), 0.0))
    start = Vector((AXIS.x, AXIS.y, z)) + out * 0.3
    hit, normal, _, _ = skin.ray_cast(start, -out, 0.4)
    if hit is None:
        return None, None
    normal = normal if normal.dot(out) > 0 else -normal
    return hit + normal * lift, normal
def ribbon(points, normals, width, verts, faces):
    """A hair: a ribbon along `points`, `width` at its root and to a point at its tip, flat on
    the skin (its width across the hair, in the skin's plane)."""
    base, n = len(verts), len(points)
    for i, (p, normal) in enumerate(zip(points, normals)):
        ahead = points[min(i + 1, n - 1)] - points[max(i - 1, 0)]
        side = normal.cross(ahead).normalized() * (width * (1.0 - 0.85 * i / (n - 1)) / 2)
        verts.extend([p - side, p + side])
    faces.extend((base + 2 * i, base + 2 * i + 1, base + 2 * i + 3, base + 2 * i + 2) for i in range(n - 1))
def bump(u, peak, sharp):
    """How far up its arch the brow's line is at `u` (0 its head, 1 its tail): 0 at both ends
    and 1 at the peak, round (`sharp` 0) or a straight rise and fall to a point (1)."""
    if u <= peak:
        soft, hard = math.sin(math.pi / 2 * u / peak), u / peak
    else:
        soft, hard = math.cos(math.pi / 2 * (u - peak) / (1 - peak)), (1 - u) / (1 - peak)
    return soft * (1 - sharp) + hard * sharp
def thick(u, m):
    """The brow's height (mm) at `u`: its head's, rising to its body's at the peak, down to its tail's."""
    p = m['peak']
    if u <= p:
        return m['head'] + (m['body'] - m['head']) * math.sin(math.pi / 2 * u / p)
    return m['body'] + (m['tail'] - m['body']) * hairdo.ease(p, 1.0, u)
def made(skin, m, seed):
    """One brow, the left one: its points and faces, by its measures (mm and degrees)."""
    rand = random.Random(seed)
    mm = 0.001
    s0, z0, length = (9.0 + m.get('in', 0.0)) * mm, (1661.5 + m.get('lift', 0.0)) * mm, m['length'] * mm
    rise, arch = m['rise'] * mm, m['arch'] * mm
    def centre(u):
        return s0 + length * u, z0 + rise * u + arch * bump(u, m['peak'], m['sharp'])
    def slope(u):
        a, b = centre(max(0.0, u - 0.01)), centre(min(1.0, u + 0.01))
        return math.atan2(b[1] - a[1], b[0] - a[0])
    # Hairs fall evenly over the brow's area: a place along it is taken as often as the
    # brow is thick there; the edges thin out (`feather`).
    area = [thick(k / 200, m) for k in range(201)]
    whole = sum(area)
    verts, faces = [], []
    made_hairs, tries = 0, 0
    count = int(m['count'])
    while made_hairs < count and tries < count * 20:
        tries += 1
        pick = rand.random() * whole
        k = 0
        while k < 200 and pick > area[k]:
            pick -= area[k]
            k += 1
        u = min(1.0, (k + rand.random()) / 200)
        v = rand.uniform(-1.0 - m['feather'], 1.0 + m['feather'])
        if abs(v) > 1.0 and rand.random() > 0.35:
            continue
        # The head's front edge is soft: hairs thin out over its first few millimetres.
        if u < 0.06 and rand.random() > u / 0.06 * 0.8 + 0.2:
            continue
        cs, cz = centre(u)
        t = thick(u, m) * mm
        # The lower edge runs straighter than the upper: more of the height is above the line.
        cz += v * t / 2 + 0.1 * t
        line = slope(u)
        # Which way the hair grows, from the line along the brow: up at the head, then the
        # herringbone, then along the tail; a brushed-up (laminated) brow points up throughout.
        if m.get('brushed', 0.0) > 0:
            grow = math.radians(m['up']) * (1.0 - 0.45 * hairdo.ease(0.6, 1.0, u))
        elif u < 0.18:
            grow = math.radians(m['up']) * (1.0 - u / 0.18) + math.radians(30 if v < 0 else -12) * (u / 0.18)
        else:
            grow = math.radians(30 if v < 0 else -12) * (1.0 - hairdo.ease(0.6, 1.0, u)) + math.radians(4) * hairdo.ease(0.6, 1.0, u)
        grow += math.radians(rand.gauss(0.0, m['spread']))
        hair = m['hair'] * mm * (1.0 - 0.35 * hairdo.ease(0.5, 1.0, u)) * rand.uniform(0.75, 1.15)
        points, normals = [], []
        s, z = cs, cz
        for i in range(5):
            # A hair bends back toward the line along the brow as it grows.
            heading = line + grow * (1.0 - 0.35 * i / 4)
            p, normal = onto(skin, s, z, (0.25 + 0.3 * i / 4) * mm)
            if p is None:
                break
            points.append(p)
            normals.append(normal)
            s += math.cos(heading) * hair / 4
            z += math.sin(heading) * hair / 4
        if len(points) < 5:
            continue
        ribbon(points, normals, m['width'] * mm, verts, faces)
        made_hairs += 1
    return verts, faces
def mirrored(verts, faces):
    """Both sides: the left's points and, mirrored, the right's, its faces wound back."""
    n = len(verts)
    return verts + [Vector((-v.x, v.y, v.z)) for v in verts], faces + [tuple(n + i for i in reversed(f)) for f in faces]
def weighted(thing, anchors, skin):
    """Every point of `thing` takes the skin's bone weights where its anchor (in the world)
    lies: the nearest face of the skin's cage, its corners' weights blended by how near each
    is. A character's face moves its skin by those weights, so what lies on the skin stays on
    it; hairs weighted as the file's brow (a solid that stands well proud of the skin) sank
    under the skin on a face whose brows were moved (kiro-01: brow.high -6)."""
    world = skin.matrix_world
    points = [world @ v.co for v in skin.data.vertices]
    cage = BVHTree.FromPolygons(points, [tuple(p.vertices) for p in skin.data.polygons])
    names = {g.index: g.name for g in skin.vertex_groups}
    held = [{names[g.group]: g.weight for g in v.groups if names[g.group].startswith('DEF-') and g.weight > 1e-4} for v in skin.data.vertices]
    groups = {}
    for vertex, anchor in zip(thing.data.vertices, anchors):
        _, _, face, _ = cage.find_nearest(anchor)
        corners = skin.data.polygons[face].vertices
        near = [1.0 / ((points[c] - anchor).length + 1e-5) for c in corners]
        mix = {}
        for c, w in zip(corners, near):
            for name, weight in held[c].items():
                mix[name] = mix.get(name, 0.0) + weight * w / sum(near)
        for name, weight in mix.items():
            if name not in groups:
                groups[name] = thing.vertex_groups.new(name=name)
            groups[name].add([vertex.index], weight, 'REPLACE')
def material(name, like):
    """A material of its own look, its colour at first the one it stands in for (`like`)."""
    found = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    if like is not None:
        found.diffuse_color = tuple(like.diffuse_color)
    # Matte: a hair this fine shows the light's highlight along its whole length, and on dark
    # skin that reads as a grey brow rather than a dark one.
    found.roughness, found.metallic = 1.0, 0.0
    return found
def object_of(scene, name, verts, faces, look, anchors, folder, kind, style):
    """The made points and faces as an object of the scene: smooth, its look, weighted as the
    skin is where each point's anchor lies, a part make.py takes."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    mesh.materials.append(look)
    mesh.polygons.foreach_set('use_smooth', [True] * len(faces))
    mesh.validate()
    mesh.update()
    thing = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(thing)
    weighted(thing, anchors, bpy.data.objects['skin'])
    thing[kind] = style
    return {'folder': folder, 'file': '%s-%s' % (kind, style), 'key': thing.name, 'level': '0', 'object': thing.name}
@contextlib.contextmanager
def fine(skin):
    """The skin as a picture shows it, at its Subdivision's render level (its viewport level is
    coarser, and what is laid on that one sinks into the finer surface the picture shows)."""
    kept = [(m, m.levels) for m in skin.modifiers if m.type == 'SUBSURF']
    for m, _ in kept:
        m.levels = m.render_levels
    bpy.context.view_layer.update()
    try:
        yield
    finally:
        for m, levels in kept:
            m.levels = levels
        bpy.context.view_layer.update()
def build(scene):
    """Every brow of the table, in the scene: the parts make.py takes, each a pair of brows of
    the `head` folder (file `brow-<name>`), its look `brow` (the hair's colour unless a
    character names its own)."""
    with fine(bpy.data.objects['skin']):
        skin = hairdo.trees(['skin'])[0]
    file_brow = bpy.data.objects['brow']
    look = material(LOOK, file_brow.material_slots[0].material if file_brow.material_slots else None)
    parts = []
    for k, (name, m) in enumerate(designs('brow')):
        verts, faces = mirrored(*made(skin, m, 1000 + k))
        parts.append(object_of(scene, 'brow_%s' % name.replace('-', '_'), verts, faces, look, verts, 'head', 'brow', name))
        print('brow %-14s %6d points %6d faces' % (name, len(verts), len(faces)))
    return parts
