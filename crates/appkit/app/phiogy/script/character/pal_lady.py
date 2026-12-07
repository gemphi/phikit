"""The phipal's ladies' look (data/character/pal-lady.tsv): a long open coat in a pink
camouflage print over her own top, made on her as she stands.

Its top is cut from her own skin - her chest, back, shoulders and arms down to the wrist,
open down her front - and stood off it: close on her body, full in the sleeves, gathered at
the wrist. Its tails are tiers, each hung round her hips below the last and lapping over it,
flaring as they fall, each finished with a band that catches the light at its wavy hem; open
in front, shorter before her and longer behind. Every place is read off her own body and rig
as she is posed, so the coat fits any phigal in any stance; nothing is saved into her file."""
import math

import bpy
import bmesh
from mathutils import Vector

import pal
import pal_wear
import table

Z = Vector((0.0, 0.0, 1.0))
TOP = ('DEF-spine.001', 'DEF-spine.002', 'DEF-spine.003', 'DEF-breast', 'DEF-shoulder', 'DEF-upper_arm', 'DEF-forearm')
ARM = ('DEF-upper_arm', 'DEF-forearm')
LEG = ('DEF-hand', 'DEF-f_', 'DEF-thumb', 'DEF-palm', 'DEF-forearm', 'DEF-upper_arm')  # what is never her hips


def rows():
    return table.rows('pal-lady')


def told(word):
    return [float(cell) if cell[:1] not in '#' else cell for cell in table.one(rows(), word)]


def looks():
    """The coat's looks: its three pinks, then the hem band - each with a principled surface
    of the same colour, for renderers that do not read the plain view's."""
    *pinks, _ = told('print')
    colour, metal, _ = told('band')
    out = [pal.toned('lady-print-%d' % k, pink) for k, pink in enumerate(pinks)] + [pal.toned('lady-band', colour)]
    out[-1].metallic, out[-1].roughness = metal, 0.25
    for look in out:
        look.use_nodes = True
        shader = next(node for node in look.node_tree.nodes if node.type == 'BSDF_PRINCIPLED')
        shader.inputs['Base Color'].default_value = tuple(look.diffuse_color)
        shader.inputs['Metallic'].default_value = look.metallic
        shader.inputs['Roughness'].default_value = look.roughness
    return out


def wave(p):
    """The print's swell at a place of the cloth: soft round patches a patch's size across, the
    camouflage of the sketch; its pinks change where it crosses the `print-cut` levels."""
    size = told('print')[3]
    return (math.sin(p[0] / size * 1.3 + 0.7) + math.sin(p[1] / size * 1.7 + 1.9) + math.sin(p[2] / size * 1.1 + 0.3)
            + 0.6 * math.sin((p[0] + p[2]) / size * 2.3))


def printed(held):
    """The print laid on the cloth: its faces cut along the lines where the swell crosses each
    level (pal_wear.sliced), so a patch's edge is a smooth curve through the faces, not a
    staircase along them (the client, 4 Dec: "where we slice a dress we must cut it
    smoothly"); each face then takes its pink (0 darkest), the hem bands (look 3) kept."""
    at_rest = held.verts.layers.float_vector['rest']
    value = {v: wave(v[at_rest]) for v in held.verts}
    levels = told('print-cut')
    for level in levels:
        pal_wear.sliced(held, value, level)
    for face in held.faces:
        if face.material_index != 3:
            swell = sum(value[v] for v in face.verts) / len(face.verts)
            face.material_index = sum(1 for level in levels if swell >= level)


def dominant(body, index):
    held = [(body.vertex_groups[g.group].name, g.weight) for g in body.data.vertices[index].groups if g.weight > 0]
    return max(held, key=lambda one: one[1])[0] if held else ''


def bone_at(rig, name, posed=True):
    """A bone's head: where it stands now (in the world), or at rest in her own frame (her
    rig's: set and turned in a scene, she keeps her own before and beside)."""
    if posed:
        return rig.matrix_world @ rig.pose.bones[name].head
    return rig.data.bones[name].head_local.copy()


def coat(scene, rig, body, shown):
    """The coat's top: her skin from the waist up and down her arms to the wrist, open in
    front, stood off her as she stands - cut on smooth lines through her skin's faces (as
    pal_wear cuts a uniform: cut along the faces its edges were ragged, 4 Dec), and its faces
    made finer, so the print's patches are round, not stepped."""
    point, normal, faces = shown
    into = rig.matrix_world.inverted() @ body.matrix_world  # her own frame: in the world she is set and turned beside him (4 Dec: the opening was cut through her raised arm)
    rest = [into @ v.co for v in body.data.vertices]
    if len(rest) != len(point):
        raise SystemExit('pal_lady: her skin as posed has %d points, at rest %d' % (len(point), len(rest)))
    waist = bone_at(rig, 'DEF-spine.001', posed=False).z
    middle = bone_at(rig, 'DEF-spine.001', posed=False).y
    ease, (puff, cuff), opening = told('ease')[0], told('sleeve'), told('open')[0]
    arm = {side: (bone_at(rig, 'DEF-upper_arm.%s' % side, posed=False), bone_at(rig, 'DEF-hand.%s' % side, posed=False)) for side in 'LR'}
    names = [group.name for group in body.vertex_groups]
    held = bmesh.new()
    at_rest = held.verts.layers.float_vector.new('rest')
    verts = []
    for index, p in enumerate(point):
        v = held.verts.new(p)
        v[at_rest] = rest[index]
        verts.append(v)
    for face in faces:
        try:
            held.faces.new([verts[index] for index in face])
        except ValueError:
            continue
    covered = {v: 0.5 - sum(g.weight for g in body.data.vertices[index].groups if names[g.group].startswith(TOP)) for index, v in enumerate(verts)}
    past = pal_wear.gauged(held, covered)  # how far past the top's edge a point lies: off her chest, back, shoulders and arms
    for v in verts:
        r = v[at_rest]
        past[v] = max(past[v], waist - r.z, (opening - abs(r.x)) if r.y < middle else -1.0)  # under her waist; in the open front
    pal_wear.sliced(held, past, 0.0)
    bmesh.ops.delete(held, geom=[face for face in held.faces if sum(past[v] for v in face.verts) >= 0], context='FACES')
    bmesh.ops.delete(held, geom=[v for v in held.verts if not v.link_faces], context='VERTS')
    held.normal_update()
    for v, way in [(v, v.normal.copy()) for v in held.verts]:
        r = v[at_rest]
        start, end = arm['L' if r.x > 0 else 'R']
        s = min(max((r - start).dot(end - start) / (end - start).length_squared, 0.0), 1.0)  # along her arm: 0 at her shoulder and on her body
        v.co += way * (cuff + (puff - cuff) * math.sin(math.pi * s) + (ease - cuff) * (1 - s))
    count = len(held.verts)
    bmesh.ops.subdivide_edges(held, edges=held.edges[:], cuts=int(told('grid')[2]), use_grid_fill=True)
    return held, count


def tiers(rig, body, shown, held):
    """The tails: tiers hung round her hips one below the next, lapping, flaring, banded at
    their wavy hems, open in front, shorter before her than behind."""
    point, _, _ = shown
    count, lap, flare, kick, waves, depth = told('tier')
    front_hem, back_hem, hem_open = told('hem')
    band_share = told('band')[2]
    count, waves = int(count), int(waves)
    left, right = bone_at(rig, 'DEF-thigh.L'), bone_at(rig, 'DEF-thigh.R')
    across = Vector((left.x - right.x, left.y - right.y, 0.0)).normalized()  # toward her left
    front = across.cross(Z).normalized()                                          # before her
    hip_z = (left.z + right.z) / 2
    near = [p for index, p in enumerate(point) if abs(p.z - hip_z) < 0.02 and not dominant(body, index).startswith(LEG)]
    centre = Vector(((left.x + right.x) / 2, (left.y + right.y) / 2, 0.0))
    us = [(p - centre).dot(across) for p in near]
    vs = [(p - centre).dot(front) for p in near]
    centre += front * ((max(vs) + min(vs)) / 2) + across * ((max(us) + min(us)) / 2)
    ease = told('ease')[0]
    half_u, half_v = (max(us) - min(us)) / 2 + ease, (max(vs) - min(vs)) / 2 + ease
    top = bone_at(rig, 'DEF-spine.001').z
    ankle = min(bone_at(rig, 'DEF-foot.L').z, bone_at(rig, 'DEF-foot.R').z)
    opening = math.asin(min(told('open')[0] / half_u, 0.9))

    def length(turn):
        share = front_hem + (back_hem - front_hem) * (1 - math.cos(turn)) / 2
        return (top - ankle) * share

    around, down = (int(cell) for cell in told('grid')[:2])
    at_rest = held.verts.layers.float_vector['rest']
    for k in range(count):
        f0, f1 = k / count, min(1.0, (k + 1 + lap) / count)
        grid = []
        for j in range(down + 1):
            t = j / down
            f = f0 + (f1 - f0) * t
            wide = math.radians(math.degrees(opening) + (hem_open - math.degrees(opening)) * f)
            ring = []
            for i in range(around + 1):
                turn = wide + (2 * math.pi - 2 * wide) * i / around
                grow = 1 + flare * f
                u = (half_u * grow + kick * t) * math.sin(turn)
                v = (half_v * grow + kick * t) * math.cos(turn)
                z = top - length(turn) * f + depth * math.sin(waves * turn) * t * t
                made = held.verts.new(centre + across * u + front * v + Z * z)
                made[at_rest] = Vector(((made.co - centre).dot(across), (made.co - centre).dot(front), made.co.z))  # where the print reads its place
                ring.append(made)
            grid.append(ring)
        for j in range(down):
            band = (j + 0.5) / down > 1 - band_share
            for i in range(around):
                held.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i])).material_index = 3 if band else 0
    return count


def dressed(scene, rig, body, shown):
    """The coat made on her as she stands: the thing."""
    held, points = coat(scene, rig, body, shown)
    count = tiers(rig, body, shown, held)
    printed(held)
    mesh = bpy.data.meshes.new('lady-coat')
    held.normal_update()
    held.to_mesh(mesh)
    held.free()
    for look in looks():
        mesh.materials.append(look)
    thing = bpy.data.objects.new('lady-coat', mesh)
    scene.collection.objects.link(thing)
    solid = thing.modifiers.new('thick', 'SOLIDIFY')
    solid.thickness, solid.offset, solid.thickness_clamp = told('thick')[0], 0.0, 1.0
    smooth = thing.modifiers.new('round', 'SUBSURF')
    smooth.levels = smooth.render_levels = 1
    for poly in mesh.polygons:
        poly.use_smooth = True
    print('pal_lady: coat top from %d points of her skin, %d tiers' % (points, count), flush=True)
    return thing
