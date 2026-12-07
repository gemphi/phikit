"""A strand of pearls round her neck (a look table's `pearl_strand` rows): pearls lying on her skin,
higher at her nape and falling lower before her, each bead bending with the skin under it as
a wrap does (wrap.bound: never with her arms or shoulders), so it moves as she does in any pose.

    pearl_strand  name  high  drop  bead  gap
        round her neck at the height `high` at her nape (metres, at rest), `drop` lower at her
        front; beads `bead` across (radius) and `gap` apart.
    pearl_swag  name  count  deep  span  [pendant]
        the strand's front, `span` degrees either side of her middle, hung in `count` festoons
        each `deep` (metres) at its lowest; and a teardrop pearl of radius `pendant` under the
        lowest of each (a court necklace of swags and drops).

The strand is a garment as a wrap is: `look <name> <look>` gives it its look, clip.py checks
it, settle.py keeps it out of her. (Named so beside strand.py, the jewellery's own helpers.)
"""
import math

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import sheath
import table
import wrap

ROUND = 96      # the directions round her neck the strand is laid along
OFF = 0.004     # metres between a bead and her skin: over a shell's 3 mm (a halter's straps)
BAND = 0.008    # metres above and below a height her skin is read for her neck's middle
REACH = 0.18    # metres out from her neck's middle past which a ray has met her arm, not her
SPHERE = (10, 6)  # a bead's segments round and up
ROW = 'pearl_strand'  # a look table's rows of it
SWAG = 'pearl_swag'   # a look table's rows of a strand's festoons
TEAR = 1.5            # a teardrop pearl's length to its width
NAME = 'pearl-%s'    # the thing it makes, by its name


def designs(look):
    """A look's strands: name to its heights, its bead and its gap, its festoons."""
    rows = table.rows(look)
    out = {name: {'high': float(high), 'drop': float(drop), 'bead': float(bead), 'gap': float(gap), 'swag': (0, 0.0, 0.0, 0.0)}
           for name, high, drop, bead, gap in table.of(rows, ROW)}
    for name, count, deep, span, *pendant in table.of(rows, SWAG):
        out[name]['swag'] = (int(count), float(deep), math.radians(float(span)), float(pendant[0]) if pendant else 0.0)
    return out


def hung(design, angle):
    """How far below its line a strand hangs at an angle round her (0 before her): its festoons'
    dip, and whether it is a festoon's lowest there."""
    count, deep, span, _ = design['swag']
    off = (angle + math.pi) % (2 * math.pi) - math.pi
    if not count or abs(off) > span:
        return 0.0
    return deep * abs(math.sin(count * math.pi * (off + span) / (2 * span)))


def on_her(design, skin, faces):
    """Where a bead of a strand lies at rest, by the angle round her it is at (0 before her)
    and how much lower than the strand's own line, and how big: on her skin round her neck,
    off it by its own size; None where her skin is not met near her neck (a long rope's sides,
    laid at her arms' height as she stands at rest, hung in the air when her arms came down)."""
    tree = BVHTree.FromPolygons(skin, faces)
    near = [p for p in skin if abs(p.z - design['high']) < BAND and abs(p.x) < 0.1]
    middle = Vector((0.0, sum(p.y for p in near) / max(len(near), 1), 0.0))

    def at(angle, lower, size):
        way = Vector((math.sin(angle), -math.cos(angle), 0.0))  # she faces -y
        front = max(math.cos(angle), 0.0)  # at her nape's height all down her sides and back
        z = design['high'] - design['drop'] * front * front - hung(design, angle) - lower
        start = Vector((middle.x, middle.y, z))
        hit = tree.ray_cast(start, way)
        return None if hit[0] is None or (hit[0] - start).length > REACH else hit[0] + way * (size + OFF)
    return at


def spaced(path, step, closed=True):
    """Points along a path `step` apart (beads strung on it), from its first."""
    out, walked, last = [], 0.0, None
    for point in path + (path[:1] if closed else []):
        walked += (point - last).length if last is not None else step
        if walked >= step:
            out.append(point)
            walked = 0.0
        last = point
    return out


def laid(design, at):
    """Where a strand's beads lie at rest: their middles, round her neck, `gap` apart."""
    path = [p for p in (at(2 * math.pi * k / ROUND, 0.0, design['bead']) for k in range(ROUND)) if p is not None]
    return spaced(path, 2 * design['bead'] + design['gap'])


def pendants(design, at):
    """Where a strand's teardrops hang at rest: under the lowest of each festoon."""
    count, _, span, pendant = design['swag']
    if not (count and pendant):
        return []
    lows = (-span + 2 * span * (k + 0.5) / count for k in range(count))
    return [p for p in (at(angle, design['bead'] + TEAR * pendant, pendant) for angle in lows) if p is not None]


def build(scene, rig, body, look):
    """Every strand of a look in the scene, bound to her rig. Name to the thing."""
    made_of, out = designs(look), {}
    if not made_of:
        return out
    skin, _, skin_faces = sheath.rested(rig, body)
    for name, design in made_of.items():
        mesh = bpy.data.meshes.new(NAME % name)
        beads = bmesh.new()
        at = on_her(design, skin, skin_faces)
        for spot in laid(design, at):
            made = bmesh.ops.create_uvsphere(beads, u_segments=SPHERE[0], v_segments=SPHERE[1], radius=design['bead'])
            bmesh.ops.translate(beads, vec=spot, verts=made['verts'])
        for spot in pendants(design, at):
            made = bmesh.ops.create_uvsphere(beads, u_segments=SPHERE[0], v_segments=SPHERE[1], radius=design['swag'][3])
            bmesh.ops.scale(beads, vec=(1.0, 1.0, TEAR), verts=made['verts'])
            bmesh.ops.translate(beads, vec=spot, verts=made['verts'])
        for face in beads.faces:
            face.smooth = True
        beads.to_mesh(mesh)
        count = len(beads.verts) // max(SPHERE[0] * (SPHERE[1] - 1) + 2, 1)
        beads.free()
        mesh.materials.append(None)
        thing = bpy.data.objects.new(NAME % name, mesh)
        scene.collection.objects.link(thing)
        wrap.bound(thing, rig, body, skin, [v.co.copy() for v in mesh.vertices])
        out[name] = thing
        print('pearl strand %-8s %3d beads of %.1f mm round her neck at %.3f, %.3f lower before her' % (name, count, 2000 * design['bead'], design['high'], design['drop']), flush=True)
    return out
