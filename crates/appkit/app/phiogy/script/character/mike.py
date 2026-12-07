"""Sixteen microphones (data/character/mike.tsv): four silhouettes in four finishes, each turned
about its upright as the singer's own is (prop.py), rings and crystals set on it - made
without the character, in an empty scene, each a thing of its own with real surfaces.

    python -I mike.py

The sixteen are set out on steps and pictured in the plain view (`singer/sheet/mike-sixteen.jpg`
in the work folder), and the scene is kept as a file of its own with its camera and lights
(`singer/mike/mike-sixteen.blend`) for Phiber to render:

    phiber.exe -b mike-sixteen.blend -f 1 --samples 64 -o <out> -F PNG"""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import partner
import prop
import shade
import place
import table
import usd
import venue


def rows():
    return table.rows('mike')


def shapes():
    """The silhouettes: name to its parts - (part, look, outline)."""
    out = {}
    for name, part, look, *outline in table.of(rows(), 'shape'):
        out.setdefault(name, []).append((part, look, [tuple(float(cell) for cell in point.split(':')) for point in outline]))
    return out


def surface(name, colour, metal, rough):
    """A look with a real surface: its colour, how like metal, how rough - for the plain view
    and, on a principled surface, for a renderer that reads surfaces."""
    made = bpy.data.materials.new(name)
    made.diffuse_color, made.metallic, made.roughness = (*usd.hexed(colour), 1.0), float(metal), float(rough)
    made.use_nodes = True
    made.node_tree.nodes.clear()
    lit, out = made.node_tree.nodes.new('ShaderNodeBsdfPrincipled'), made.node_tree.nodes.new('ShaderNodeOutputMaterial')
    made.node_tree.links.new(lit.outputs['BSDF'], out.inputs['Surface'])
    lit.inputs['Base Color'].default_value = (*usd.hexed(colour), 1.0)
    lit.inputs['Metallic'].default_value, lit.inputs['Roughness'].default_value = float(metal), float(rough)
    return made


def finishes():
    """The finishes: name to each look's surface."""
    out = {}
    for name, look, colour, metal, rough in table.of(rows(), 'finish'):
        out.setdefault(name, {})[look] = surface('mike-%s-%s' % (name, look), colour, metal, rough)
    return out


def out_at(outline, high):
    """How far out a part's outline stands at a height (between its points)."""
    for (a, low), (b, top) in zip(outline, outline[1:]):
        if low <= high <= top and top > low:
            return a + (b - a) * (high - low) / (top - low)
    return max(out for out, _ in outline)


def gems(parts, finish):
    """A finish's crystals on a microphone's parts: rows of them round each part the finish
    sets them on, between two shares of its height. Their points and faces."""
    at, faces = [], []
    for name, look, low, high, up, round_, wide in table.of(rows(), 'gem'):
        if name != finish:
            continue
        for _, mine, outline in parts:
            if mine != look:
                continue
            foot, top = min(z for _, z in outline), max(z for _, z in outline)
            first, last = foot + (top - foot) * float(low), foot + (top - foot) * float(high)
            for row in range(max(1, round((last - first) / float(up)) + 1)):
                z = first + row * float(up) if last > first else first
                out = out_at(outline, z)
                count = max(6, round(2 * math.pi * out / float(round_)))
                for k in range(count):
                    turn = 2 * math.pi * (k + 0.5 * (row % 2)) / count
                    way = Vector((math.cos(turn), math.sin(turn), 0.0))
                    points, own = partner.crystal(way * out + Vector((0.0, 0.0, z)), way, float(wide))
                    faces += [tuple(len(at) + i for i in face) for face in own]
                    at += points
    return at, faces


def built(scene, name, shape, finish, looks):
    """One microphone in the scene, standing on its foot at the middle: a thing of its parts,
    a slot a look, and its crystals a thing of their own. Its things."""
    at, faces, slot, worn = [], [], [], []
    for _, look, outline in shape:
        points, own = prop.turned(outline, 1.0)
        if look not in worn:
            worn.append(look)
        slot += [worn.index(look)] * len(own)
        faces += [tuple(len(at) + i for i in face) for face in own]
        at += points
    mesh = bpy.data.meshes.new('mike-%s' % name)
    mesh.from_pydata([tuple(p) for p in at], [], faces)
    for look in worn:
        mesh.materials.append(looks[look])
    mesh.polygons.foreach_set('material_index', slot)
    mesh.polygons.foreach_set('use_smooth', [True] * len(faces))
    mesh.update()
    body = bpy.data.objects.new('mike-%s' % name, mesh)
    scene.collection.objects.link(body)
    # Rounded between the outline's points and the steps round it, and kept so: a renderer
    # that reads the file finds the rounded mesh itself.
    body.modifiers.new('round', 'SUBSURF').levels = 2
    bpy.context.view_layer.update()
    rounded = bpy.data.meshes.new_from_object(body.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    body.modifiers.clear()
    body.data = rounded
    made = [body]
    at, faces = gems(shape, finish)
    if faces:
        mesh = bpy.data.meshes.new('mike-%s-gem' % name)
        mesh.from_pydata([tuple(p) for p in at], [], faces)
        mesh.materials.append(looks['gem'])
        mesh.update()
        crystals = bpy.data.objects.new('mike-%s-gem' % name, mesh)
        scene.collection.objects.link(crystals)
        crystals.parent = body
        made.append(crystals)
    return made


def step(scene, name, wide, deep, tall, middle, look):
    """A step of the display: a block, its top at `middle`."""
    half = Vector((wide / 2, deep / 2, tall))
    corners = [middle + Vector((sx * half.x, sy * half.y, -sz * half.z)) for sz in (1, 0) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(c) for c in corners], [], [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)])
    mesh.materials.append(look)
    made = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(made)
    return made


def run():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    told, shape, finish = rows(), shapes(), finishes()
    a_row, apart, back, up, ground = table.one(told, 'sheet')
    a_row, apart, back, up = int(a_row), float(apart), float(back), float(up)
    mikes = table.of(told, 'mike')
    floor = surface('mike-step', ground, 0.0, 0.35)
    for index, (name, silhouette, coat) in enumerate(mikes):
        row, place = divmod(index, a_row)
        foot = Vector((place * apart, row * back, row * up))
        for made in built(scene, name, shape[silhouette], coat, finish[coat])[:1]:
            made.location = foot
        print('mike: %s - %s in %s' % (name, silhouette, coat), flush=True)
    rows_ = (len(mikes) + a_row - 1) // a_row
    for row in range(rows_):
        step(scene, 'mike-step-%d' % row, a_row * apart + 0.5, back, row * up + 0.30, Vector(((a_row - 1) * apart / 2, row * back, row * up)), floor)
    step(scene, 'mike-wall', a_row * apart + 0.5, 0.02, rows_ * up + 0.9, Vector(((a_row - 1) * apart / 2, rows_ * back - back / 2 + 0.01, rows_ * up + 0.6)), floor)
    *eye_cells, across, down = table.one(told, 'eye')
    way, centre, wide, lens = tuple(float(c) for c in eye_cells[:3]), tuple(float(c) for c in eye_cells[3:6]), float(eye_cells[6]), float(eye_cells[7])
    eye = bpy.data.objects.new('mike-eye', bpy.data.cameras.new('mike-eye'))
    scene.collection.objects.link(eye)
    scene.camera = eye
    venue.aimed(eye, way, centre, wide, lens)
    eye.data.clip_start, eye.data.clip_end = 0.01, 50
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = int(across), int(down), 100
    shade.lit(scene)
    kept = place.of('prop', 'mike', 'mike-sixteen.blend')
    kept.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(kept))
    print('mike: kept in %s' % kept, flush=True)
    scene.render.engine = 'BLENDER_WORKBENCH'
    shading = scene.display.shading
    shading.light, shading.color_type, shading.show_cavity, shading.show_specular_highlight = 'STUDIO', 'MATERIAL', True, True
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.filepath = str(place.of('sheet', 'mike-sixteen.jpg'))
    bpy.ops.render.render(write_still=True)
    print('mike: %s' % scene.render.filepath, flush=True)


if __name__ == '__main__':
    run()
