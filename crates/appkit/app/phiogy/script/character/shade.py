"""A staged scene kept as a file Phiber can render (data/character/shade.tsv). The character
scripts picture everything in Blender's plain view: a look there is one flat colour, a face's
make-up a picture shown in the texture view, and nothing is ever written to disk - so there
is no file for Phiber to open, and no surface for its rays to read. Here what a picture shows
is baked as it stands (every modifier worked out: rig, masks, rounding), each look is given a
real surface from its plain-view colour and shine (or its make-up picture), lights are set,
and the whole is written as a scene of its own with the picture's camera.

    phiber.exe -b <file> -f 1 --samples <n> -o <out> -F PNG

The scene it is taken from is left as it was."""
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import table
import usd

PAINT = 'MAKEUP'  # brush.py's node: the picture a skin's look is painted with


def rows():
    return table.rows('shade')


def resurfaced(made):
    """A look given a real surface, in place: its plain-view colour, how like metal and how
    rough it is there - or, a painted skin, its picture - on a principled surface."""
    colour, metal, rough = tuple(made.diffuse_color), made.metallic, made.roughness
    made.use_nodes = True
    tree = made.node_tree
    picture = tree.nodes[PAINT].image if PAINT in tree.nodes else None
    tree.nodes.clear()
    surface, out = tree.nodes.new('ShaderNodeBsdfPrincipled'), tree.nodes.new('ShaderNodeOutputMaterial')
    tree.links.new(surface.outputs['BSDF'], out.inputs['Surface'])
    surface.inputs['Base Color'].default_value = colour
    surface.inputs['Metallic'].default_value, surface.inputs['Roughness'].default_value = metal, rough
    if picture is not None:
        painted = tree.nodes.new('ShaderNodeTexImage')
        painted.image = picture
        tree.links.new(painted.outputs['Color'], surface.inputs['Base Color'])
    return made


def surfaced(look):
    """A copy of a look with a real surface (`resurfaced`); the look the plain view uses is
    left alone."""
    return resurfaced(look.copy())


def baked(thing, graph, done):
    """A thing as it stands in the picture - posed, masked, rounded - as a plain mesh with
    no modifier left. `done`: each look's surfaced copy, made once - or nothing, for a thing
    whose looks are real surfaces already (a designer's own figure) and are kept."""
    seen = thing.evaluated_get(graph)
    mesh = bpy.data.meshes.new_from_object(seen, depsgraph=graph)
    made = bpy.data.objects.new('shade-%s' % thing.name, mesh)
    made.matrix_world = seen.matrix_world.copy()
    for index, slot in enumerate(thing.material_slots):  # the slot's own: some looks hang on the thing, not its mesh
        look = slot.material
        if done is not None and look is not None and look.name not in done:
            done[look.name] = surfaced(look)
        if index < len(mesh.materials):
            mesh.materials[index] = look if done is None or look is None else done[look.name]
    return made


def lit(scene, sky=None):
    """The table's lights in a scene: suns (where each shines from, its strength, its colour)
    and the sky's own light - the table's, or another sky's colour and strength."""
    for name, x, y, z, strength, colour in table.of(rows(), 'sun'):
        sun = bpy.data.objects.new('shade-%s' % name, bpy.data.lights.new('shade-%s' % name, 'SUN'))
        sun.data.energy, sun.data.color = float(strength), usd.hexed(colour)
        sun.rotation_euler = Vector((float(x), float(y), float(z))).to_track_quat('Z', 'Y').to_euler()
        scene.collection.objects.link(sun)
    colour, strength = sky or table.one(rows(), 'sky')
    world = bpy.data.worlds.new('shade-sky')
    world.use_nodes = True
    ground = world.node_tree.nodes['Background']
    ground.inputs['Color'].default_value, ground.inputs['Strength'].default_value = (*usd.hexed(colour), 1.0), float(strength)
    scene.world = world


def lost(look):
    """The pictures a look's surface reads that are not on this machine: neither packed in
    the file nor found where it says they are."""
    if not look.use_nodes or look.node_tree is None:
        return []
    return [node.image for node in look.node_tree.nodes
            if node.type == 'TEX_IMAGE' and node.image is not None and node.image.source == 'FILE' and node.image.packed_file is None
            and not Path(bpy.path.abspath(node.image.filepath, library=node.image.library)).exists()]


def worked(look):
    """Whether a look's surface colour is worked out rather than given: its principled
    surface's colour is fed by other nodes, and not straight from a picture that is there.
    (A designer's figure may come with such workings whose pictures are no longer in its
    file - picture nodes without a picture - or that Phiber does not work out: it stands
    white or grey, where its plain-view colour is the colour the designer gave it.)"""
    if not look.use_nodes or look.node_tree is None:
        return False
    for node in look.node_tree.nodes:
        if node.type == 'BSDF_PRINCIPLED' and node.inputs['Base Color'].links:
            fed = node.inputs['Base Color'].links[0].from_node
            if not (fed.type == 'TEX_IMAGE' and fed.image is not None and fed.image not in lost(look)):
                return True
    return False


def kept(scene, path, whole=(), plain=(), sky=None, out=(), figures=()):
    """What a scene's picture shows, kept as a scene file of its own for Phiber: every thing
    shown, baked as it stands with its looks surfaced - but `whole`: things put in as they
    are, with whatever they are made of and hang on (a designer's room and its copies of
    collections, a designer's figure and its rig), of which `plain` have their looks given
    real surfaces in place (the stage's own couches and floor, whose colours are plain-view
    ones) - as has any look of theirs whose pictures are not on this machine (it would stand
    grey) and any look of `figures` whose colour is worked out (`worked`); and `out`: things
    left out of it altogether. The path, and how many things were baked."""
    graph = bpy.context.evaluated_depsgraph_get()
    own = bpy.data.scenes.new('shade')
    out = set(out)
    for thing in out:  # the file is written whole and Phiber reads every thing of it: left out of renders by its own mark
        thing.hide_render = True
    whole, done = set(whole) - out, {}
    for thing in whole:
        own.collection.objects.link(thing)
    flat = {slot.material for thing in plain for slot in thing.material_slots if slot.material}
    for look in {slot.material for thing in whole for slot in thing.material_slots if slot.material} - flat:
        gone = lost(look)
        if gone:
            print('shade: %s reads pictures not on this machine (%s): its plain-view colour is its surface' % (look.name, ', '.join(image.name for image in gone)), flush=True)
            flat.add(look)
    # A figure's looks whose colour is worked out stand in their plain-view colours.
    told = {slot.material for thing in figures for slot in thing.material_slots if slot.material and worked(slot.material)} - flat
    print('shade: %d looks of the figures take their plain-view colour: %s' % (len(told), ', '.join(sorted(look.name for look in told))), flush=True)
    flat |= told
    for look in flat:
        resurfaced(look)
    print('shade: %d things put in whole, %d left out' % (len(whole), len(out)), flush=True)
    shown = [thing for thing in scene.objects if thing.type == 'MESH' and not thing.hide_render and thing not in whole and thing not in out]
    for thing in shown:
        own.collection.objects.link(baked(thing, graph, done))
    print('shade: %d things baked, %d looks surfaced' % (len(shown), len(done)), flush=True)
    eye = scene.camera.copy()
    eye.data = scene.camera.data.copy()
    own.collection.objects.link(eye)
    own.camera = eye
    own.render.resolution_x, own.render.resolution_y, own.render.resolution_percentage = scene.render.resolution_x, scene.render.resolution_y, 100
    lit(own, sky)
    print('shade: camera and lights set; writing', flush=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    # The whole of what is open, written beside as a copy (the open file itself is never
    # saved): the kept scene is its scene `shade`. (Writing the one scene alone, with a room
    # in it, ended Blender without a word.)
    # Phiber renders the scene a file was saved in (its current scene), whatever scene it is
    # asked for: the kept scene is the window's while the copy is written, with its own sky,
    # lights and camera; then the window has its scene back.
    window = bpy.context.window_manager.windows[0]
    was = window.scene
    window.scene = own
    bpy.ops.wm.save_as_mainfile(filepath=str(path), copy=True, compress=False)
    window.scene = was
    print('shade: kept in %s, current scene %s' % (path, own.name), flush=True)
    return path, len(shown)
