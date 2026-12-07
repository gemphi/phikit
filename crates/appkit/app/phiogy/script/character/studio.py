"""The studio a finished piece is pictured in (data/character/studio.tsv): the stage's camera and
lamps (stage.py), a room the piece's paint and metal reflect, and a sweep - a floor curving up
into a wall - turned behind the piece for each view, so it stands on a soft ground with no edge.

    studio.pictured(views, heading, folder, key)   the scene's piece from each view, as .jpg
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import finish
import stage
import table
import usd

TABLE = 'studio'
COVE = 12  # points round the sweep's cove


def roomed(scene, told):
    """The room: dark below the horizon, mid at it, light above, eased between."""
    import bpy
    below, level, above, bright = table.one(told, 'room')
    world = bpy.data.worlds.new('studio-room')
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    where, split = nodes.new('ShaderNodeTexCoord'), nodes.new('ShaderNodeSeparateXYZ')
    shift, ramp = nodes.new('ShaderNodeMapRange'), nodes.new('ShaderNodeValToRGB')
    shift.inputs['From Min'].default_value = -1.0
    ramp.color_ramp.interpolation = 'EASE'
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.42, 0.75
    ramp.color_ramp.elements[0].color = (*usd.hexed(below), 1.0)
    ramp.color_ramp.elements[1].color = (*usd.hexed(above), 1.0)
    ramp.color_ramp.elements.new(0.5).color = (*usd.hexed(level), 1.0)
    links.new(where.outputs['Generated'], split.inputs['Vector'])
    links.new(split.outputs['Z'], shift.inputs['Value'])
    links.new(shift.outputs['Result'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], nodes['Background'].inputs['Color'])
    nodes['Background'].inputs['Strength'].default_value = float(bright)
    scene.world = world


def ground(told, reach):
    """The sweep's own surface: its finish's colours, deep near the camera and light far off,
    shown evenly lit - the lamps' light measured on a white surface and only where it falls short
    (a shadow) does the ground darken, so the wall and the floor read as one soft ground."""
    import bpy
    look, *_ = table.one(told, 'sweep')
    deep, light = finish.told()[look][1:3]
    full = float(table.one(told, 'shadow')[0])
    material = bpy.data.materials.new('studio-ground')
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.remove(nodes['Principled BSDF'])
    white, measured, grey = nodes.new('ShaderNodeBsdfDiffuse'), nodes.new('ShaderNodeShaderToRGB'), nodes.new('ShaderNodeRGBToBW')
    lit = nodes.new('ShaderNodeMapRange')
    lit.inputs['From Max'].default_value = full
    depth, far, ramp = nodes.new('ShaderNodeCameraData'), nodes.new('ShaderNodeMapRange'), nodes.new('ShaderNodeValToRGB')
    far.inputs['From Min'].default_value, far.inputs['From Max'].default_value = reach * 1.5, reach * 6.0
    ramp.color_ramp.interpolation = 'EASE'
    ramp.color_ramp.elements[0].color = (*usd.hexed(deep), 1.0)
    ramp.color_ramp.elements[1].color = (*usd.hexed(light), 1.0)
    shaded, glow = nodes.new('ShaderNodeMix'), nodes.new('ShaderNodeEmission')
    shaded.data_type, shaded.blend_type = 'RGBA', 'MULTIPLY'
    shaded.inputs['Factor'].default_value = 1.0
    links.new(white.outputs['BSDF'], measured.inputs['Shader'])
    links.new(measured.outputs['Color'], grey.inputs['Color'])
    links.new(grey.outputs['Val'], lit.inputs['Value'])
    links.new(depth.outputs['View Z Depth'], far.inputs['Value'])
    links.new(far.outputs['Result'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], shaded.inputs['A'])
    links.new(lit.outputs['Result'], shaded.inputs['B'])
    links.new(shaded.outputs['Result'], glow.inputs['Color'])
    links.new(glow.outputs['Emission'], nodes['Material Output'].inputs['Surface'])
    return material


def swept(scene, told, reach, floor):
    """The sweep: a floor from in front of the piece to behind it, curving up in a cove into a
    wall - along +y, so it is turned to stand behind the piece from each camera."""
    import bpy
    _, far, high, cove = table.one(told, 'sweep')
    far, high, cove = float(far) * reach, float(high) * reach, float(cove) * reach
    profile = [(-far, 0.0), (far * 0.25, 0.0)]
    profile += [(far * 0.25 + cove * math.sin(math.pi / 2 * k / COVE), cove * (1 - math.cos(math.pi / 2 * k / COVE))) for k in range(1, COVE + 1)]
    profile += [(far * 0.25 + cove, high)]
    points = [(x, y, z + floor) for x in (-far, far) for y, z in profile]
    n = len(profile)
    faces = [(k, k + 1, n + k + 1, n + k) for k in range(n - 1)]
    mesh = bpy.data.meshes.new('studio-sweep')
    mesh.from_pydata(points, [], faces)
    mesh.shade_smooth()
    mesh.materials.append(ground(told, reach))
    sweep = bpy.data.objects.new('studio-sweep', mesh)
    scene.collection.objects.link(sweep)
    rounder = sweep.modifiers.new('round', 'SUBSURF')
    rounder.levels = rounder.render_levels = 2
    return sweep


def bounds():
    """The piece's middle, how far it reaches, and its lowest point - from what it shows."""
    import bpy
    from mathutils import Vector
    found = []
    depsgraph = bpy.context.evaluated_depsgraph_get()
    for thing in bpy.context.scene.objects:
        if thing.type in ('MESH', 'CURVE') and not thing.hide_render and not thing.name.startswith('studio-'):
            solid = thing.evaluated_get(depsgraph)
            match thing.type:
                case 'CURVE':  # an evaluated curve's box is a unit default: its own skin is measured
                    skin = solid.to_mesh()
                    found += [solid.matrix_world @ v.co for v in skin.vertices]
                    solid.to_mesh_clear()
                case _:
                    found += [solid.matrix_world @ Vector(c) for c in solid.bound_box]
    centre, reach = stage.framed(found)
    return centre, reach, min(p.z for p in found)


def engined(scene, told):
    """The renderer: EEVEE with its samples (or the stage's Cycles), the frame not clear."""
    engine, sample = table.one(told, 'engine')
    match engine:
        case 'eevee':
            scene.render.engine = 'BLENDER_EEVEE'
            scene.eevee.taa_render_samples = int(sample)
            for name, value in (('use_raytracing', True), ('use_shadows', True), ('use_fast_gi', True)):
                if hasattr(scene.eevee, name):
                    setattr(scene.eevee, name, value)
        case 'cycles':
            scene.cycles.samples = int(sample)
        case _:
            raise ValueError('studio: no engine %r' % engine)
    scene.render.film_transparent = False
    scene.render.image_settings.file_format, scene.render.image_settings.color_mode = 'JPEG', 'RGB'
    scene.render.image_settings.quality = 92


def pictured(views, heading, folder, key):
    """The scene's piece from each view (name, x forward, y, z, lens), the piece's nose turned
    `heading` degrees from +x; a .jpg each, in `folder`, named `<key>-<view>`."""
    import bpy
    from mathutils import Matrix, Vector
    told = table.rows(TABLE)
    wide, high = (int(v) for v in table.one(told, 'size'))
    scene = bpy.context.scene
    centre, reach, floor = bounds()
    eye, lamps = stage.staged(scene, wide, 16, 50)
    eye.data.sensor_fit = 'VERTICAL'  # the stage frames by the camera's angle: here the shorter, so all of a piece shows
    engined(scene, told)
    roomed(scene, told)
    scene.render.resolution_x, scene.render.resolution_y = wide, high
    sweep = swept(scene, told, reach, floor)
    (share, size), frame = (float(v) for v in table.one(told, 'lamp-share')), float(table.one(told, 'frame')[0])
    turn = Matrix.Rotation(math.radians(heading), 3, 'Z')
    made = []
    for view, x, y, z, lens in views:
        eye.data.lens = float(lens)
        way = turn @ Vector((float(x), float(y), float(z)))
        stage.lit(eye, lamps, centre, reach * frame, way, stage.REACH / reach)
        for lamp in lamps:
            lamp.data.energy *= share
            lamp.data.size *= size
        sweep.location = (centre.x, centre.y, 0.0)
        sweep.rotation_euler = (0.0, 0.0, math.atan2(way.x, -way.y) if (way.x or way.y) else 0.0)
        out = folder / ('%s-%s.jpg' % (key, view))
        scene.render.filepath = str(out)
        bpy.ops.render.render(write_still=True)
        made.append(out)
    return made


def sheet(pictures, out, across=2):
    """Pictures in a grid, for approval."""
    from PIL import Image
    shown = [Image.open(p) for p in pictures]
    w, h = shown[0].width // 2, shown[0].height // 2
    rows = math.ceil(len(shown) / across)
    grid = Image.new('RGB', (w * across, h * rows), (244, 243, 240))
    for k, picture in enumerate(shown):
        grid.paste(picture.resize((w, h), Image.LANCZOS), (w * (k % across), h * (k // across)))
    grid.save(out, quality=92)
