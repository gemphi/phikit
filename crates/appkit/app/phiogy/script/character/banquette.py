"""The round banquette set (data/character/banquette.tsv; the client, 5 December 2026: the opening
of the Lizzy Show on a round white couch; 6 December: the couch softened and rounded like the
Phi font, worn in the flower building's own surface, its trees completed with the designer's).
Built from its table alone, in a fresh empty file: the seat turned round its middle, every
corner of its section rounded so its top rolls on into its foot as one surface, its front in
round panels with dips between; the drum planter that is its back, seamed; the designer's trees
and plants growing in it (read from the city's own pieces, never changed). The couch itself is the collection
BANQUETTE; the curtain, wall, floor and the plant by the wall are BANQUETTE-ROOM, so a scene
standing it in a building of its own takes the couch alone. Kept as the prop folder's
`banquette/banquette.blend` (place.tsv), with a picture of it, `banquette/banquette.png`.

    python -I banquette.py
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import place
import table

ROUND = 384          # steps round a turned part (enough for its panels' round swells)
SOFT = 12            # steps round a rounded corner of a section
COLLECTION = 'BANQUETTE'
ROOM = 'BANQUETTE-ROOM'


def points(cells):
    """A section's points (how far out : how high [: how round its corner])."""
    return [tuple(float(v) for v in cell.split(':')) for cell in cells]


def numbers(cells):
    return [float(v) for v in cells]


def softened(section):
    """A section with each corner that asks for it rounded off by its radius (the third
    figure of a point): a quarter round where two sides meet square, as the Phi font's pill
    ends are drawn; the points, each how far out and how high."""
    made = []
    for k, point in enumerate(section):
        r, z, radius = (point + (0.0,))[:3]
        if radius <= 0.0:
            made.append((r, z))
            continue
        (r0, z0), (r1, z1) = section[k - 1][:2], section[(k + 1) % len(section)][:2]
        a, b = (r0 - r, z0 - z), (r1 - r, z1 - z)
        la, lb = math.hypot(*a), math.hypot(*b)
        a, b = (a[0] / la, a[1] / la), (b[0] / lb, b[1] / lb)
        turn = math.acos(max(-1.0, min(1.0, a[0] * b[0] + a[1] * b[1])))
        reach = min(radius / math.tan(turn / 2), la / 2, lb / 2)
        radius = reach * math.tan(turn / 2)
        middle = (a[0] + b[0], a[1] + b[1])
        lm = math.hypot(*middle)
        far = radius / math.sin(turn / 2)
        centre = (r + middle[0] / lm * far, z + middle[1] / lm * far)
        start = (r + a[0] * reach - centre[0], z + a[1] * reach - centre[1])
        stop = (r + b[0] * reach - centre[0], z + b[1] * reach - centre[1])
        first, last = math.atan2(start[1], start[0]), math.atan2(stop[1], stop[0])
        sweep = (last - first + math.pi) % (2 * math.pi) - math.pi
        made += [(centre[0] + radius * math.cos(first + sweep * s / SOFT), centre[1] + radius * math.sin(first + sweep * s / SOFT)) for s in range(SOFT + 1)]
    return made


def turned(section, panel=None):
    """A section turned all round the middle (closed, last point to first): points and faces,
    the faces column by column round. `panel` (how many, how deep a dip, from what reach): its
    points out past that reach worked in round panels side by side - each panel's face a round
    swell, a dip where two meet - swelling in from that reach to the front."""
    verts, faces = [], []
    far = max(r for r, _ in section)
    for k in range(ROUND):
        angle = 2 * math.pi * k / ROUND
        sink = 0.0
        if panel:
            across = ((angle * panel[0] / (2 * math.pi)) % 1.0) * 2 - 1
            sink = panel[1] * (1 - math.sqrt(max(0.0, 1 - across * across)))
        for r, z in section:
            if panel and r > panel[2]:
                r -= sink * min(1.0, (r - panel[2]) / (far - panel[2]))
            verts.append((r * math.sin(angle), -r * math.cos(angle), z))
    n = len(section)
    for k in range(ROUND):
        for j in range(n):
            a, b = k * n + j, k * n + (j + 1) % n
            c, d = ((k + 1) % ROUND) * n + (j + 1) % n, ((k + 1) % ROUND) * n + j
            faces.append((a, b, c, d))
    return verts, faces


def seamed(section, count, share):
    """Which faces of a turned section lie on one of `count` upright seams (1) or between (0)."""
    every = ROUND / count
    return [int((k % every) < max(1.0, share * every)) for k in range(ROUND) for _ in section]


def curtain(radius, start, stop, high, pale, dark):
    """A curtain of upright stripes on an arc behind: points, faces and each face's stripe."""
    verts, faces, which = [], [], []
    angle, k = math.radians(start), 0
    while angle < math.radians(stop):
        step = (pale if k % 2 == 0 else dark) / radius
        a, b = angle, min(angle + step, math.radians(stop))
        base = len(verts)
        for t in (a, b):
            verts += [(radius * math.sin(t), -radius * math.cos(t), 0.0), (radius * math.sin(t), -radius * math.cos(t), high)]
        faces.append((base, base + 2, base + 3, base + 1))
        which.append(k % 2)
        angle, k = b, k + 1
    return verts, faces, which


def material(name, colour):
    import bpy
    made = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    rgb = tuple(int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
    made.diffuse_color = rgb + (1.0,)
    made.use_nodes = True
    made.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = rgb + (1.0,)
    return made


def borrowed(told, colour):
    """The parts the table dresses in a designer's own surface (`surface`: the file, from the
    work folder; its material; the parts), that material brought in whole in their place."""
    import bpy
    for file, name, *parts in table.of(told, 'surface'):
        with bpy.data.libraries.load(str(table.source()['work'] / file), link=False) as (src, dst):
            dst.materials = [name]
        for part in parts:
            colour[part] = dst.materials[0]


def thing(collection, name, verts, faces, looks, which=None, smooth=True):
    """A part of the set as a thing, its faces' looks."""
    import bpy
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    for look in looks:
        mesh.materials.append(look)
    if which:
        mesh.polygons.foreach_set('material_index', which)
    mesh.polygons.foreach_set('use_smooth', [smooth] * len(faces))
    mesh.update()
    made = bpy.data.objects.new(name, mesh)
    collection.objects.link(made)
    return made


def grown(collections, told):
    """The designer's trees and plants (`grow`: which collection of ours; the piece's file,
    from the work folder; its collection there; how many, set evenly round a ring of a radius
    about a middle x y, standing at a height; how tall each stands; turned), each an instance
    of the piece, scaled to its height."""
    import bpy
    from mathutils import Vector
    for k, (into, file, name, count, radius, x, y, z, tall, turn) in enumerate(table.of(told, 'grow')):
        count, radius, x, y, z, tall, turn = int(count), *numbers((radius, x, y, z, tall, turn))
        with bpy.data.libraries.load(str(table.source()['work'] / file), link=True) as (src, dst):
            dst.collections = [name]
        piece = dst.collections[0]
        high = max((o.matrix_world @ Vector(c)).z for o in piece.all_objects if o.type == 'MESH' for c in o.bound_box)
        for n in range(count):
            angle = 2 * math.pi * n / count
            made = bpy.data.objects.new('banquette-grow-%d-%d' % (k, n), None)
            made.instance_type, made.instance_collection = 'COLLECTION', piece
            made.location = (x + radius * math.sin(angle), y - radius * math.cos(angle), z)
            made.rotation_euler.z = math.radians(turn) + angle
            made.scale = (tall / high,) * 3
            collections[into].objects.link(made)


def build():
    """Every part of the set from the table, in a fresh file. The table."""
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    told = table.rows('banquette')
    colour = {part: material(part, hex_) for part, hex_ in table.of(told, 'colour')}
    borrowed(told, colour)
    collections = {}
    for name in (COLLECTION, ROOM):
        collections[name] = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(collections[name])
    couch, room = collections[COLLECTION], collections[ROOM]
    count, deep, start = numbers(table.one(told, 'panel'))
    thing(couch, 'banquette-seat', *turned(softened(points(table.one(told, 'seat'))), (int(count), deep, start)), [colour['seat']])
    drum = softened(points(table.one(told, 'planter')))
    count, share = numbers(table.one(told, 'seam'))
    thing(couch, 'banquette-planter', *turned(drum), [colour['planter'], colour['seam']], seamed(drum, int(count), share))
    top = max(z for _, z in drum)
    inner = min(r for r, z in drum if r > 0 and z >= top - 0.01)
    floor_z = min(z for r, z in drum if r == 0.0 and z > drum[0][1])
    thing(couch, 'banquette-soil', *turned([(0.0, floor_z + 0.01), (inner, floor_z + 0.01), (inner, floor_z + 0.02), (0.0, floor_z + 0.02)]), [colour['soil']], smooth=False)
    grown(collections, told)
    verts, faces, which = curtain(*numbers(table.one(told, 'backdrop')))
    thing(room, 'banquette-curtain', verts, faces, [colour['stripe'], colour['stripe-dark']], which, smooth=False)
    radius, start, stop, tall = numbers(table.one(told, 'wall'))
    verts, faces, _ = curtain(radius, start, stop, tall, radius, radius)
    thing(room, 'banquette-wall', verts, faces, [colour['wall']], smooth=False)
    wide = float(table.one(told, 'floor')[0])
    thing(room, 'banquette-floor', *turned([(0.0, -0.002), (wide, -0.002), (wide, 0.0), (0.0, 0.0)]), [colour['floor']], smooth=False)
    return told


def pictured(told, out):
    """A picture of the set from the table's eye (Blender's workbench, its parts' own colours)."""
    import bpy
    from mathutils import Vector
    scene = bpy.context.scene
    camera = bpy.data.objects.new('banquette-eye', bpy.data.cameras.new('banquette-eye'))
    scene.collection.objects.link(camera)
    eye, look = Vector(numbers(table.one(told, 'eye'))), Vector(numbers(table.one(told, 'look')))
    camera.location = eye
    camera.rotation_euler = (look - eye).to_track_quat('-Z', 'Y').to_euler()
    camera.data.lens = float(table.one(told, 'lens')[0])
    scene.camera = camera
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.color_type = 'MATERIAL'
    scene.display.shading.light = 'STUDIO'
    scene.display.shading.show_shadows = True
    scene.display.shading.show_cavity = True
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)


def run():
    import bpy
    told = build()
    folder = place.of('prop', 'banquette')
    folder.mkdir(parents=True, exist_ok=True)
    pictured(told, folder / 'banquette.png')
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / 'banquette.blend'))
    print('banquette: %s and its picture' % (folder / 'banquette.blend'), flush=True)


if __name__ == '__main__':
    run()
