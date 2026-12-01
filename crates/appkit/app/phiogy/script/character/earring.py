"""The earrings built in code (`data/character/earring.tsv`), beside the file's own pair: hoops,
open teardrops and solid drops, pearls, bead strands, studs, chandeliers, a hoop round a
pearl, and letter charms cut from the kit's own Phi-Pill font. They are the earrings of the
runway studies (30 November 2026: large hoops, drop earrings, beaded dangles). Each pair hangs
from the pierce in the lobe, where the file's pair hangs, turned a little toward the front so
a front picture shows its face, and each side is weighted wholly to its ear's lobe bone, so it
moves with the ear as a face moves it. Everything here is in Blender's world (z up, the front
-y); a pair is made for the left ear and mirrored."""
import math

import bpy
import bmesh
from mathutils import Vector

import table

# The pierce in the left lobe, where the file's pair hangs (its pin's top), and the bone the
# lobe follows on each side.
PIERCE = Vector((0.0772, -0.0350, 1.5895))
BONE = {1: 'DEF-ear.L.004', -1: 'DEF-ear.R.004'}
TURN = math.radians(35.0)
SIDES = 10
FONT = table.HERE.parents[1] / 'asset' / 'font' / 'PhiPillOpen-Light.otf'
# The looks: colour (linear), how metal, how rough, how solid.
LOOK = {'gold': ((0.80, 0.474, 0.081), 1.0, 0.28, 1.0), 'silver': ((0.86, 0.86, 0.88), 1.0, 0.22, 1.0),
        'rose': ((0.80, 0.42, 0.33), 1.0, 0.28, 1.0), 'black': ((0.02, 0.02, 0.024), 0.7, 0.3, 1.0),
        'pearl': ((0.86, 0.82, 0.74), 0.0, 0.25, 1.0), 'blush': ((0.926, 0.644, 0.845), 0.0, 0.4, 1.0),
        'pink': ((1.0, 0.09, 0.40), 0.0, 0.3, 1.0), 'turquoise': ((0.05, 0.58, 0.53), 0.0, 0.3, 1.0),
        'red': ((0.58, 0.02, 0.04), 0.0, 0.3, 1.0), 'crystal': ((0.85, 0.92, 1.0), 0.0, 0.05, 0.55),
        'jet': ((0.01, 0.01, 0.012), 0.0, 0.15, 1.0), 'amber': ((0.74, 0.30, 0.03), 0.0, 0.2, 0.8)}


def designs():
    """The table's earrings: name, kind, and its measures and looks."""
    out = []
    for name, kind, made in table.of(table.rows('earring'), 'earring'):
        values = dict(one.split('=') for one in made.split())
        out.append((name, kind, {k: (float(v) if v[:1].isdigit() or v[:1] == '.' else v) for k, v in values.items()}))
    return out


def worn():
    """Who wears which: a character's key to the earring it wears."""
    return dict(table.of(table.rows('earring'), 'worn'))


class Pair:
    """One earring being made, in its own plane: `a` across, `d` down from the pierce, `o` out
    from the head; each point a look."""

    def __init__(self):
        self.verts, self.faces, self.look = [], [], []

    def place(self, side, a, d, o):
        across = Vector((side * math.sin(TURN), math.cos(TURN), 0.0))
        out = Vector((side * math.cos(TURN), -math.sin(TURN), 0.0))
        pierce = Vector((side * PIERCE.x, PIERCE.y, PIERCE.z))
        return pierce + across * a + Vector((0.0, 0.0, -d)) + out * o

    def add(self, verts, faces, look):
        base = len(self.verts)
        self.verts.extend(verts)
        self.faces.extend(tuple(base + v for v in f) for f in faces)
        self.look.extend([look] * len(faces))

    def tube(self, path, radius, look, closed=False):
        """A wire along a path of (a, d, o) points, on both ears."""
        for side in (1, -1):
            points = [self.place(side, *p) for p in path]
            n, verts, faces, last = len(points), [], [], None
            for i in range(n):
                ahead, behind = points[(i + 1) % n if closed else min(i + 1, n - 1)], points[(i - 1) % n if closed else max(i - 1, 0)]
                t = (ahead - behind).normalized()
                u = t.orthogonal() if last is None else last - t * last.dot(t)
                u = (u if u.length > 1e-9 else t.orthogonal()).normalized()
                v, last = t.cross(u), u
                verts.extend(points[i] + (u * math.cos(c) + v * math.sin(c)) * radius for c in (2 * math.pi * k / SIDES for k in range(SIDES)))
            for i in range(n if closed else n - 1):
                j = (i + 1) % n
                faces.extend((i * SIDES + k, i * SIDES + (k + 1) % SIDES, j * SIDES + (k + 1) % SIDES, j * SIDES + k) for k in range(SIDES))
            if not closed:
                verts.extend([points[0], points[-1]])
                first, end = len(verts) - 2, len(verts) - 1
                faces.extend((first, (k + 1) % SIDES, k) for k in range(SIDES))
                faces.extend((end, (n - 1) * SIDES + k, (n - 1) * SIDES + (k + 1) % SIDES) for k in range(SIDES))
            self.add(verts, faces, look)

    def lathe(self, top, profile, look, sides=16):
        """A solid turned round the line down from `top` (a, d, o): `profile` its (down, radius)
        pairs, from its top to its foot."""
        for side in (1, -1):
            verts, faces = [], []
            for d, r in profile:
                for k in range(sides):
                    c = 2 * math.pi * k / sides
                    verts.append(self.place(side, top[0] + r * math.cos(c), top[1] + d, top[2] + r * math.sin(c)))
            rows = len(profile)
            for i in range(rows - 1):
                faces.extend((i * sides + k, (i + 1) * sides + k, (i + 1) * sides + (k + 1) % sides, i * sides + (k + 1) % sides) for k in range(sides))
            verts.extend([self.place(side, top[0], top[1] + profile[0][0], top[2]), self.place(side, top[0], top[1] + profile[-1][0], top[2])])
            first, end = len(verts) - 2, len(verts) - 1
            faces.extend((first, (k + 1) % sides, k) for k in range(sides))
            faces.extend((end, (rows - 1) * sides + k, (rows - 1) * sides + (k + 1) % sides) for k in range(sides))
            self.add(verts, faces, look)

    def ball(self, centre, radius, look, rows=10, sides=16):
        """A bead or a pearl, its middle at `centre` (a, d, o)."""
        profile = [(-radius * math.cos(math.pi * i / rows), radius * math.sin(math.pi * i / rows)) for i in range(1, rows)]
        self.lathe(centre, profile, look, sides)


def ring(r, d0=0.0, steps=48):
    """A hoop's path: a circle hanging from the pierce, `r` round, its top `d0` down."""
    return [(r * math.sin(2 * math.pi * k / steps), d0 + r - r * math.cos(2 * math.pi * k / steps), 0.0) for k in range(steps)]


def tear(length, width, d0=0.0, steps=48):
    """A teardrop's outline, its point at the top `d0` down, its round foot `length` below."""
    return [(width * math.sin(t) * math.sin(t / 2), d0 + length * (1 - math.cos(t)) / 2, 0.0) for t in (2 * math.pi * k / steps for k in range(steps))]


def letter(pair, char, height, look, d0):
    """A charm: a letter of the Phi-Pill font, cut out and given depth, hanging `d0` down."""
    curve = bpy.data.curves.new('charm', 'FONT')
    curve.font = bpy.data.fonts.load(str(FONT), check_existing=True)
    curve.body, curve.size, curve.extrude, curve.align_x = char, height, 0.0012, 'CENTER'
    holder = bpy.data.objects.new('charm', curve)
    bpy.context.scene.collection.objects.link(holder)
    bpy.context.view_layer.update()
    shown = holder.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = shown.to_mesh()
    top = max(v.co.y for v in mesh.vertices)
    points = [(v.co.x, d0 + top - v.co.y, v.co.z) for v in mesh.vertices]
    faces = [tuple(p.vertices) for p in mesh.polygons]
    shown.to_mesh_clear()
    bpy.data.objects.remove(holder)
    bpy.data.curves.remove(curve)
    for side in (1, -1):
        pair.add([pair.place(side, a, d, o) for a, d, o in points], faces, look)


def made(kind, m):
    """One earring of a kind, by its measures."""
    pair, metal = Pair(), m.get('metal', 'gold')
    wire = m.get('wire', 0.0009)
    hook = lambda length: pair.tube([(0.0, -0.001, 0.0), (0.0, length, 0.0)], 0.0005, metal)
    match kind:
        case 'hoop':
            pair.tube(ring(m['r']), wire, metal, closed=True)
        case 'tear':
            pair.tube(ring(0.0022), 0.0005, metal, closed=True)
            pair.tube(tear(m['length'], m['width'], 0.0042), wire, metal, closed=True)
        case 'drop':
            hook(0.005)
            n = 14
            profile = [(0.005 + m['length'] * (1 - math.cos(t)) / 2, max(1e-4, m['width'] * math.sin(t) * math.sin(t / 2))) for t in (math.pi * i / n for i in range(1, n))]
            pair.lathe((0.0, 0.0, 0.0), profile, m['look'])
        case 'pearl':
            hook(m['wire_long'])
            for k in range(int(m.get('count', 1))):
                pair.ball((0.0, m['wire_long'] + m['r'] * (1 + 2.1 * k), 0.0), m['r'], m['look'])
        case 'beads':
            r, n = m['r'], int(m['count'])
            hook(0.004 + n * 2.3 * r)
            for k in range(n):
                look = m['look'] if k % 2 == 0 or 'spacer' not in m else m['spacer']
                pair.ball((0.0, 0.004 + r + 2.3 * r * k, 0.0), r * (1.0 if k % 2 == 0 else 0.7), look)
        case 'stud':
            pair.ball((0.0, 0.0, m['r'] * 0.6), m['r'], m['look'], rows=int(m.get('facets', 10)), sides=int(m.get('facets', 10)) + 6)
        case 'chandelier':
            r = m['r']
            pair.tube(ring(r), wire, metal, closed=True)
            n, beads = int(m['strands']), int(m['count'])
            for s in range(n):
                t = math.pi * (0.5 + s) / n - math.pi / 2
                start = (r * math.sin(t), r + r * math.cos(t), 0.0)
                pair.tube([start, (start[0], start[1] + beads * 0.0042, 0.0)], 0.0003, metal)
                for k in range(beads):
                    pair.ball((start[0], start[1] + 0.002 + 0.0042 * k, 0.0), 0.0016 if k < beads - 1 else 0.0022, m['look'], rows=6, sides=10)
        case 'ringpearl':
            pair.tube(tear(m['length'], m['width'], 0.0), wire, metal, closed=True)
            pair.ball((0.0, m['length'] * 0.66, 0.0), m['r'], m['look'])
        case 'letter':
            pair.tube(ring(0.0022), 0.0005, metal, closed=True)
            letter(pair, m['char'], m['height'], metal, 0.0040)
    return pair


def looks():
    """The jewels' materials, made once, by look."""
    out = {}
    for name, (colour, metal, rough, solid) in LOOK.items():
        found = bpy.data.materials.get('jewel-%s' % name) or bpy.data.materials.new('jewel-%s' % name)
        found.diffuse_color, found.metallic, found.roughness = (*colour, solid), metal, rough
        if solid < 1.0:
            found.blend_method = 'BLEND'
        out[name] = found
    return out


def build(scene):
    """Every earring of the table, in the scene, each a part of the `jewel` folder (file
    `earring-<name>`), its points weighted to the lobe it hangs from: the parts make.py takes."""
    material = looks()
    parts = []
    for name, kind, m in designs():
        pair = made(kind, m)
        used = sorted(set(pair.look))
        mesh = bpy.data.meshes.new('earring_%s' % name.replace('-', '_'))
        mesh.from_pydata([tuple(v) for v in pair.verts], [], pair.faces)
        for look in used:
            mesh.materials.append(material[look])
        mesh.polygons.foreach_set('material_index', [used.index(look) for look in pair.look])
        # A letter and a cut stone are flat-faced; the rest are round.
        mesh.polygons.foreach_set('use_smooth', [kind != 'letter' and m.get('facets', 10) > 8] * len(pair.faces))
        mesh.validate()
        # The right ear's half is the left's mirrored, its faces wound the other way: every
        # piece is closed, so each is turned to face out.
        held = bmesh.new()
        held.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(held, faces=held.faces)
        held.to_mesh(mesh)
        held.free()
        mesh.update()
        thing = bpy.data.objects.new(mesh.name, mesh)
        scene.collection.objects.link(thing)
        for side, bone in BONE.items():
            group = thing.vertex_groups.new(name=bone)
            group.add([v.index for v in mesh.vertices if v.co.x * side > 0], 1.0, 'REPLACE')
        thing['folder'], thing['earring'] = 'jewel', name
        parts.append({'folder': 'jewel', 'file': 'earring-%s' % name, 'key': thing.name, 'level': '0', 'object': thing.name})
    print('earrings: %d built' % len(parts))
    return parts
