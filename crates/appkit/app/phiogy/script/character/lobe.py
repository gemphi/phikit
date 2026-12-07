"""The earrings of this table's own (`data/character/lobe.tsv`): each a run of parts from the
lobe down - a bow, pearls, smooth drops, cut stones in rims, a stone ringed with smaller ones,
a ball set all over, a flower, a tassel of beads, a hollow drop, a hoop, a star, a crescent
hung with drops, a bunch of stones, open work - hung one from the next by a link, of the
shapes of lobe_shape.py, in the earring's own frame: x across, z up, its face to -y, the
pierce at the origin (rope.py and cuff.py hang the same parts on necklaces and cuffs, in
the same looks). And their wearing: a pair hung on a character's ears where the
character file's own pair hangs - from its pin's top, faced as its ring is - and pushed clear
of that character's skin. lobe_picture.py pictures each on its own."""
import functools
import math
import sys
from pathlib import Path

import bpy
import numpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import heel
import table
from lobe_shape import WIRE, Made, ball, bow, bunch, crescent, cut, drop, hoop, lace, link, loop, outline, spaced, star, stone, traced

OFF = 0.0003  # metres: the air left between the skin and an earring pushed clear of it
REACH = 0.05  # metres: how far in front of an earring's point the skin is looked for
TURN = math.radians(7.5)  # the step an earring is turned outward by, looking for where it lies clear
SIDE = (('left', 1), ('right', -1))  # an ear, and the sign of its x


def part(made, top, glass, kind, look, *rest):
    """One part hung with its top at `top`; where it ends (z)."""
    size = [float(v) for v in rest if v[:1].isdigit() or v[:1] == '.']
    other = next((v for v in rest if not (v[:1].isdigit() or v[:1] == '.')), look)
    match kind:
        case 'bow':
            return bow(made, top, size[0], look)
        case 'ball':
            ball(made, top - Vector((0, 0, size[0])), size[0], look)
            return top.z - 2 * size[0]
        case 'tear':
            drop(made, top, size[0], size[1], look)
            return top.z - size[0]
        case 'round':
            stone(made, top - Vector((0, 0, size[0])), 'round', 2 * size[0], 2 * size[0], look)
            return top.z - 2 * size[0]
        case 'square':
            stone(made, top - Vector((0, 0, size[0] / 2)), 'square', size[0], size[0], look)
            return top.z - size[0]
        case 'pear':
            stone(made, top - Vector((0, 0, size[0] / 2)), 'pear', size[1], size[0], look)
            return top.z - size[0]
        case 'line':
            for k in range(int(size[0])):
                stone(made, top - Vector((0, 0, size[1] * (1 + 2.25 * k))), 'round', 2 * size[1], 2 * size[1], look)
            return top.z - size[1] * 2.25 * int(size[0])
        case 'ring' | 'frame':
            long, wide, count, small = size[0], size[1], int(size[2]), size[3]
            # A pear's point sits just under the link (no small stone sits on it); an oblong
            # has small stones all round it.
            shape, above = ('pear', 0.6 * small) if kind == 'ring' else ('square', 2.3 * small)
            centre = top - Vector((0, 0, long / 2 + above))
            stone(made, centre, shape, wide, long, look)
            for x, z in spaced(outline(shape, wide + 2.5 * small, long + 2.5 * small, 240), count):
                stone(made, centre + Vector((x, 0, z)), 'round', 2 * small, 2 * small, other)
            return centre.z - long / 2 - 2.3 * small
        case 'pave':
            ball(made, top - Vector((0, 0, size[0])), size[0], look, rows=8, cols=14, flat=True)
            return top.z - 2 * size[0]
        case 'flower':
            radius, count, petal = size[0], int(size[1]), size[2]
            centre = top - Vector((0, 0, radius + petal))
            for k in range(count):
                a = 2 * math.pi * k / count + math.pi / 2
                out = Vector((math.cos(a), 0, math.sin(a))) * (radius * 0.9 + petal / 2)
                stone(made, centre + out, 'pear', petal * 0.62, petal, other, turn=a + math.pi / 2)
            if glass[look]:
                stone(made, centre, 'round', 2 * radius, 2 * radius, look)
            else:
                ball(made, centre, radius, look)
            return centre.z - radius - petal
        case 'tassel':
            count, long, radius = int(size[0]), size[1], size[2]
            wide = count * 2.5 * radius
            ball(made, top - Vector((0, 0, radius)), 1.0, made.metal, squash=(wide / 2 + radius, radius * 1.1, radius), rows=8, cols=20)
            for k in range(count):
                x = wide * ((k + 0.5) / count - 0.5)
                reach = long * (0.70 + 0.30 * math.cos(math.pi * ((k + 0.5) / count - 0.5)))
                for n in range(int(reach / (2.1 * radius))):
                    ball(made, top + Vector((x, 0, -2 * radius - radius * (1 + 2.1 * n))), radius, look, rows=7, cols=10)
            return top.z - 2 * radius - long
        case 'halo':
            radius, count, small = size[0], int(size[1]), size[2]
            centre = top - Vector((0, 0, radius + 2.2 * small))
            if glass[look]:
                stone(made, centre, 'round', 2 * radius, 2 * radius, look)
            else:
                ball(made, centre, radius, look)
            for k in range(count):
                a = 2 * math.pi * (k + 0.5) / count
                stone(made, centre + Vector(((radius + 1.15 * small) * math.cos(a), 0, (radius + 1.15 * small) * math.sin(a))), 'round', 2 * small, 2 * small, other)
            return centre.z - radius - 2.2 * small
        case 'disc':
            ball(made, top - Vector((0, 0, size[0])), size[0], look, squash=(1.0, 0.35, 1.0))
            return top.z - 2 * size[0]
        case 'plate':
            drop(made, top, size[0], size[1], look, deep=0.22)
            return top.z - size[0]
        case 'loop':
            loop(made, top, size[0], size[1], size[2], look)
            if other != look:  # a flat drop of another look hung inside it
                drop(made, top - Vector((0, 0, size[0] * 0.40)), size[0] * 0.50, size[1] * 0.50, other, deep=0.25)
            return top.z - size[0] - size[2]
        case 'hoop':
            radius, wire, count, small = size[0], size[1], int(size[2]), size[3]
            centre = top - Vector((0, 0, radius + wire))
            hoop(made, centre, radius, wire, look)
            for k in range(count):
                a = 2 * math.pi * (k + 0.5) / count
                ball(made, centre + Vector((radius * math.cos(a), 0, radius * math.sin(a))), small, other, rows=10, cols=16)
            return centre.z - radius - max(wire, small)
        case 'star':
            star(made, top - Vector((0, 0, size[0])), size[0], int(size[1]), look)
            return top.z - size[0] * 1.45 + WIRE  # the next hangs from the notch between its two lowest points
        case 'crescent':
            return crescent(made, top, size[0], int(size[1]), size[2], look, other)
        case 'bunch':
            return bunch(made, top, int(size[0]), size[1], look)
        case 'lace':
            lace(made, top, size[0], size[1], int(size[2]), look)
            return top.z - size[0]
        case 'cut' | 'wire':  # a house shape (`other`), so tall, turned so many degrees
            (cut if kind == 'cut' else traced)(made, top, other, size[0], look, math.radians(size[1]) if len(size) > 1 else 0.0)
            return top.z - size[0]
    raise ValueError('lobe: no part of kind %s' % kind)


@functools.lru_cache(maxsize=None)
def looks(prefix='lobe'):
    """The table's looks as materials: name to material; and name to whether it is glass."""
    out, glass = {}, {}
    for name, red, green, blue, metal, rough, through, show in table.of(table.rows('lobe'), 'look'):
        found = bpy.data.materials.new('%s-%s' % (prefix, name))
        found.use_nodes = True
        shade = found.node_tree.nodes['Principled BSDF']
        shade.inputs['Base Color'].default_value = (float(red), float(green), float(blue), 1.0)
        shade.inputs['Metallic'].default_value, shade.inputs['Roughness'].default_value = float(metal), float(rough)
        shade.inputs['Transmission Weight'].default_value = float(through)
        shade.inputs['IOR'].default_value = 1.6
        found.diffuse_color = (float(red), float(green), float(blue), float(show))  # a character's picture has no glass
        found.metallic, found.roughness = float(metal), float(rough)
        found.use_backface_culling = through == '1'  # a clear stone's far side is not drawn over its near one
        out[name], glass[name] = found, through == '1'
    return out, glass


def metals():
    """The metal each collection's links, rims and caps are of (silver where none is named)."""
    return dict(table.of(table.rows('lobe'), 'metal'))


def built(scene, name, parts, material, glass, metal='silver'):
    """One earring of the table, in the scene."""
    made, top = Made(metal), Vector((0.0, 0.0, 0.0))
    for index, word in enumerate(parts.split()):
        if index:
            top.z = link(made, top)
        top.z = part(made, top, glass, *word.split(':'))
    used = sorted(set(made.look))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in made.verts], [], made.faces)
    for look in used:
        mesh.materials.append(material[look])
    mesh.polygons.foreach_set('material_index', [used.index(look) for look in made.look])
    mesh.polygons.foreach_set('use_smooth', [not flat for flat in made.flat])
    mesh.update()
    thing = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(thing)
    return thing


def worn():
    """The earrings each character wears, turn about through its colourways
    (data/character/match.tsv): its key to their names."""
    return {row[0]: [name for name in row[1:] if name.startswith('lobe-')] for row in table.of(table.rows('match'), 'match')}


def ear():
    """The character file's parts the table names: the pin and the ring of its own pair, and
    the skin the ears are of."""
    return dict(table.of(table.rows('lobe'), 'ear'))


def own(source):
    """The keys of the file's own pair, which gives way to the one a character wears."""
    file = next(one['file'] for one in source['part'] if one['key'] == ear()['pin'])
    return {one['key'] for one in source['part'] if one['file'] == file}


def build(scene):
    """Every earring some character wears, a left and a right of each (one mesh): its name to
    the pair."""
    rows = table.rows('lobe')
    (material, glass), metal = looks('lobe-worn'), metals()
    parts = {name: (parts, metal.get(family, 'silver')) for name, family, parts in table.of(rows, 'lobe')}
    out = {}
    for name in sorted({name for names in worn().values() for name in names}):
        left = built(scene, '%s-left' % name, parts[name][0], material, glass, parts[name][1])
        right = bpy.data.objects.new('%s-right' % name, left.data)
        scene.collection.objects.link(right)
        out[name] = (left, right)
    return out


def pierced(pin, ring, sign):
    """Where an ear is pierced, and which way an earring faces there, as the file's own pair
    says and as the rig stands now: its pin's top; its ring's flat way, level, to the front."""
    top = max((p for p in heel.points(pin) if p.x * sign > 0), key=lambda p: p.z)
    found = numpy.array([tuple(p) for p in heel.points(ring) if p.x * sign > 0])
    flat = numpy.linalg.svd(found - found.mean(axis=0))[2][2]
    facing = Vector((flat[0], flat[1], 0.0)).normalized()
    return top, facing if facing.y < 0 else -facing


def skinned(skin):
    """A character's skin as it stands now, to ask where it is."""
    deps = bpy.context.evaluated_depsgraph_get()
    deps.update()
    found = skin.evaluated_get(deps)
    mesh, world = found.to_mesh(), found.matrix_world
    out = BVHTree.FromPolygons([tuple(world @ v.co) for v in mesh.vertices], [tuple(p.vertices) for p in mesh.polygons])
    found.to_mesh_clear()
    return out


def cleared(tree, top, spots, facing):
    """How far an earring faced one way stands inside the skin (metres; none: 0)."""
    spin = Matrix.Rotation(math.atan2(facing.x, -facing.y), 4, 'Z')
    push = 0.0
    for spot in spots:
        far = tree.ray_cast(top + spin @ spot + facing * REACH, -facing, REACH)[3]
        push = max(push, REACH - far + OFF if far is not None else 0.0)
    return push, spin


def hung(pair, pin, ring, skin):
    """A pair hung on the ears as the rig stands now, each from its pierce and faced as the
    file's own; where this character's face is wide and the skin would be entered, turned
    outward - as far as lies clear, or to where least of it enters - and moved that way just
    clear, so it lies along the jaw and does not stand off it. How far each was turned
    (degrees) and moved (metres)."""
    tree, done = skinned(skin), []
    for thing, (_, sign) in zip(pair, SIDE):
        top, facing = pierced(pin, ring, sign)
        spots = [v.co for v in thing.data.vertices]
        aside = math.atan2(abs(facing.x), -facing.y)  # the file's own turn from straight ahead
        tried = []
        for step in range(int((math.pi / 2 - aside) / TURN) + 1):
            way = Vector((sign * math.sin(aside + step * TURN), -math.cos(aside + step * TURN), 0.0))
            push, spin = cleared(tree, top, spots, way)
            tried.append((push, step, way, spin))
            if not push:
                break
        push, step, way, spin = min(tried, key=lambda one: one[:2])
        thing.matrix_world = Matrix.Translation(top + way * push) @ spin
        done.append((math.degrees(step * TURN), push))
    return done
