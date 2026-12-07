"""A place to picture one thing on its own: Cycles on the card where there is one, a clear
ground, a camera, and three lamps that stand with the camera, so a thing is lit the same from
every side it is pictured from. heel_picture.py and lobe.py picture on it."""
import math

import bpy
from mathutils import Vector

# The lamps: where each stands from the camera's own place (right, up, toward the thing, each a
# share of how far the camera stands), what it gives (watts) and how wide it is (metres).
LAMP = (('key', (-0.55, 0.60, 0.15), 50.0, 0.9), ('fill', (0.70, 0.10, 0.10), 14.0, 1.2), ('rim', (0.25, 0.75, 1.75), 80.0, 0.7))
ROOM = 0.25  # how bright the room all round is
REACH = 0.16  # metres: how far the thing the lamps are given for reaches from its middle (a shoe)
CARD = 'OPTIX'  # this build's CUDA kernel does not load on this machine's card; its OptiX one does


def staged(scene, side, sample, lens):
    """The scene set for a picture `side` pixels square, `sample` rays a pixel: its camera
    and its lamps."""
    scene.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = CARD
    prefs.get_devices()
    for device in prefs.devices:
        device.use = device.type == CARD
    scene.cycles.device = 'GPU' if any(d.use for d in prefs.devices) else 'CPU'
    scene.cycles.samples, scene.cycles.use_denoising = int(sample), True
    scene.render.film_transparent = True
    scene.render.resolution_x = scene.render.resolution_y = int(side)
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format, scene.render.image_settings.color_mode = 'PNG', 'RGBA'
    world = bpy.data.worlds.new('stage')
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs['Color'].default_value = (1.0, 1.0, 1.0, 1.0)
    world.node_tree.nodes['Background'].inputs['Strength'].default_value = ROOM
    scene.world = world
    eye = bpy.data.objects.new('stage-eye', bpy.data.cameras.new('stage-eye'))
    scene.collection.objects.link(eye)
    eye.data.lens = lens
    scene.camera = eye
    lamps = []
    for name, _, _, _ in LAMP:
        lamp = bpy.data.objects.new('stage-%s' % name, bpy.data.lights.new('stage-%s' % name, 'AREA'))
        scene.collection.objects.link(lamp)
        lamps.append(lamp)
    return eye, lamps


def framed(found):
    """A thing's middle and how far it reaches from it, from its points."""
    low = Vector((min(p.x for p in found), min(p.y for p in found), min(p.z for p in found)))
    high = Vector((max(p.x for p in found), max(p.y for p in found), max(p.z for p in found)))
    return (low + high) / 2, (high - low).length / 2


def lit(eye, lamps, centre, reach, way, near=1.0):
    """The camera stood `way` from a thing so all of it shows, and the lamps with it. `near`:
    the lamps as given suit a camera standing as far as it does from a shoe; a smaller thing,
    pictured from nearer, takes them nearer and smaller with it (`near`: how many times), and
    as much dimmer as keeps the same light on it."""
    far = reach / math.sin(eye.data.angle / 2) * 1.06
    eye.location = centre + way.normalized() * far
    eye.rotation_euler = (centre - eye.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.view_layer.update()
    turn = eye.matrix_world.to_3x3()
    for lamp, (_, (right, up, toward), watt, wide) in zip(lamps, LAMP):
        lamp.data.energy, lamp.data.size = watt / near ** 2, wide / near
        lamp.location = eye.location + turn @ Vector((right, up, -toward)) * far
        lamp.rotation_euler = (centre - lamp.location).to_track_quat('-Z', 'Y').to_euler()
    return far
