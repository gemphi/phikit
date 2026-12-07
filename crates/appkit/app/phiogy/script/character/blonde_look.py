"""The beads collection's missing look (collection.tsv: "the blonde over her sunglasses"):
phigal-21-blonde (phigal-v2.tsv) in beads-v2.tsv, with a pair of sunglasses made on her own
eyes and hung on her head bone. Nothing of phigal-21 or the first beads look is changed.

    python -I blonde_look.py

Pictures land in the work folder's singer/look/silver-blonde and are copied to
_temp/kiro-assets/fashion/blonde-sunglasses."""
import math
import shutil
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import place
import singer
import table
import wear
from pal_tack import on_bone, ribbon, tube

OUT = Path(r'C:\Users\phiac\Workspace\gemphi\_temp\kiro-assets\fashion\blonde-sunglasses')


def rim(centre, rx, rz, y, power=0.65, steps=40):
    """A rounded-square rim in the XZ plane at y."""
    path = []
    for k in range(steps + 1):
        angle = math.tau * k / steps
        c, s = math.cos(angle), math.sin(angle)
        x = centre[0] + rx * math.copysign(abs(c) ** power, c)
        z = centre[2] + rz * math.copysign(abs(s) ** power, s)
        path.append(Vector((x, y - 0.002 * math.cos(angle), z)))
    return path


def disc(centre, rx, rz, y, power=0.65, steps=40):
    held = bmesh.new()
    middle = held.verts.new(Vector((centre[0], y, centre[2])))
    ring = [held.verts.new(p) for p in rim(centre, rx, rz, y, power, steps)[:-1]]
    for k in range(steps):
        held.faces.new((middle, ring[k], ring[(k + 1) % steps]))
    return held


def material(name, colour, rough=0.3):
    made = bpy.data.materials.new(name)
    made.diffuse_color = (*colour, 1.0)
    made.roughness = rough
    return made


def sunglasses(out):
    """Two dark lenses in thin frames, made on her eyes as she stands, riding her head bone."""
    scene, rig = out['scene'], out['rig']
    eyes = []
    for key in ('eye_l', 'eye_r'):
        thing = out['thing'].get(key)
        if thing is not None:
            points = [thing.matrix_world @ v.co for v in thing.data.vertices]
            eyes.append(sum(points, Vector()) / len(points))
    if len(eyes) < 2:
        head = rig.pose.bones['DEF-spine.006']
        middle = rig.matrix_world @ head.head
        eyes = [middle + Vector((-0.032, -0.070, 0.030)), middle + Vector((0.032, -0.070, 0.030))]
    middle = (eyes[0] + eyes[1]) / 2
    front = min(p.y for p in eyes) - 0.024
    rx, rz = 0.027, 0.019
    frame_look = material('blonde-frame', (0.02, 0.02, 0.025))
    lens_look = material('blonde-lens', (0.035, 0.035, 0.045))
    made = []
    for side, eye in zip(('L', 'R'), eyes):
        centre = Vector((eye.x, front, eye.z))
        held = bmesh.new()
        tube(held, rim(centre, rx, rz, front), 0.0023, 0, 8)
        frame = bpy.data.objects.new('sunglasses-frame-%s' % side, bpy.data.meshes.new('sunglasses-frame-%s' % side))
        held.to_mesh(frame.data)
        held.free()
        frame.data.materials.append(frame_look)
        scene.collection.objects.link(frame)
        made.append((frame, 0, 'frame'))
        held = disc(centre, rx * 0.88, rz * 0.88, front - 0.0015)
        lens = bpy.data.objects.new('sunglasses-lens-%s' % side, bpy.data.meshes.new('sunglasses-lens-%s' % side))
        held.to_mesh(lens.data)
        held.free()
        lens.data.materials.append(lens_look)
        scene.collection.objects.link(lens)
        made.append((lens, 0, 'lens'))
        temple = [Vector((centre.x + (rx if side == 'L' else -rx), front, centre.z + 0.004)),
                  Vector((centre.x + (rx + 0.008 if side == 'L' else -rx - 0.008), front + 0.045, centre.z + 0.006)),
                  Vector((centre.x + (rx + 0.012 if side == 'L' else -rx - 0.012), front + 0.110, centre.z + 0.002))]
        held = bmesh.new()
        tube(held, temple, 0.0020, 0, 8)
        arm = bpy.data.objects.new('sunglasses-arm-%s' % side, bpy.data.meshes.new('sunglasses-arm-%s' % side))
        held.to_mesh(arm.data)
        held.free()
        arm.data.materials.append(frame_look)
        scene.collection.objects.link(arm)
        made.append((arm, 0, 'frame'))
    bridge = [Vector((eyes[0].x, front, middle.z + 0.004)), Vector((middle.x, front - 0.004, middle.z + 0.006)), Vector((eyes[1].x, front, middle.z + 0.004))]
    held = bmesh.new()
    tube(held, bridge, 0.0020, 0, 8)
    made_bridge = bpy.data.objects.new('sunglasses-bridge', bpy.data.meshes.new('sunglasses-bridge'))
    held.to_mesh(made_bridge.data)
    held.free()
    made_bridge.data.materials.append(frame_look)
    scene.collection.objects.link(made_bridge)
    made.append((made_bridge, 0, 'frame'))
    for thing, _, _ in made:
        on_bone(thing, rig, 'DEF-spine.006')
    out['parts'] += made
    print('blonde: sunglasses on, eyes at %s' % ', '.join('%.3f' % p.z for p in eyes), flush=True)


def run():
    import singer
    import square_toe
    square_toe.install()
    jobs = [('showgirl', 'pose/showgirl'), ('cover', 'pose/cover')]
    undone = wear.dressed('beads-v2')
    ready = singer.readied
    try:
        for move, pose in jobs:
            unheld = wear.held_none(pose, [move])
            def readied(ready=ready):
                out = ready()
                sunglasses(out)
                return out
            singer.readied = readied
            try:
                singer.run([move], ['silver-blonde'], [], False, pose)
            finally:
                singer.readied = ready
                unheld()
    finally:
        undone()
    work = place.of('look') / 'silver-blonde'
    OUT.mkdir(parents=True, exist_ok=True)
    for picture in work.glob('*.png'):
        shutil.copy2(picture, OUT / picture.name)
    # A head crop of each front view: the blonde hair and the sunglasses, close.
    from PIL import Image
    for picture in OUT.glob('*-front.png'):
        image = Image.open(picture)
        crop = image.crop((0, 0, image.width, int(image.height * 0.40)))
        crop.save(OUT / (picture.stem + '-head.png'))
    print('blonde: %s' % OUT, flush=True)


if __name__ == '__main__':
    run()