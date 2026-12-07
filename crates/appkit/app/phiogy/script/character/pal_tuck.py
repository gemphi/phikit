"""What is worn on a leg goes into the shoe, never out through it (the client, 4 Dec: "ensure
the shoes are not getting pushed out by the pants"). Each leg's shoe is measured along the leg
- from the ankle towards the knee, in short steps (pal-shoe.tsv's `tuck` row), how far round
the leg its wall stands at each step and where its top is. Whatever else is worn on that leg
(trousers, breeches, stockings: points that ride the leg's own bones) and stands inside that
wall, or out past it by less than the row's reach, from a little under the shoe's top down, is
not drawn: the leg piece ends inside the shoe, as breeches end inside a riding boot. Measured
as the figure stands now; made again for every shoe it changes into. A mask, nothing cut: the
piece is whole again with another shoe or none."""
import bmesh
import bpy
from mathutils import Vector

import table

GROUP = 'pal-tucked'   # a piece's points that go into the shoe
MASK = 'pal-tucked'    # the piece's mask that leaves them undrawn
LEG = ('DEF-thigh', 'DEF-shin', 'DEF-foot', 'DEF-toe')  # the bones a leg piece rides
SIDES = ('L', 'R')
EDGE = 0.002  # metres: the cut's own points, a hair either side of it, stay drawn
ORIGINAL = {}  # a piece's name to its mesh as it was made, before any shoe cut it


def told():
    below, reach, step = (float(cell) for cell in table.one(table.rows('pal-shoe'), 'tuck'))
    return below, reach, step


def points(thing, armature_only):
    """A thing's points where they stand in the picture (world): its modifiers as the render has
    them (a bound shoe's bones move it in the render only - read as the viewport has it, it
    stood at rest, 5 Dec). Armature only: as the bones carry its own points, one for one (None
    where that is not its own count of points)."""
    kept = [(one, one.show_viewport) for one in thing.modifiers]
    for one in thing.modifiers:
        one.show_viewport = one.show_render and (one.type == 'ARMATURE' or not armature_only)
    hidden = (thing.hide_viewport, thing.hide_get())  # a thing hidden from the viewport is not moved by its bones when read (a bound shoe stood at rest, 5 Dec)
    thing.hide_viewport = False
    thing.hide_set(False)
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    seen = thing.evaluated_get(graph)
    mesh = seen.to_mesh()
    at = seen.matrix_world.copy()
    found = [at @ v.co for v in mesh.vertices]
    seen.to_mesh_clear()
    for one, was in kept:
        one.show_viewport = was
    thing.hide_viewport = hidden[0]
    thing.hide_set(hidden[1])
    if armature_only and len(found) != len(thing.data.vertices):
        return None
    return found


def legs(rig):
    """Each leg as it stands: its ankle and the way up it to the knee."""
    def at(bone):
        return rig.matrix_world @ rig.pose.bones[bone].head
    return {side: (at('DEF-foot.%s' % side), (at('DEF-shin.%s' % side) - at('DEF-foot.%s' % side)).normalized()) for side in SIDES}


def along(leg, p):
    """A point by its leg: how far up from the ankle, and where round the leg (a vector across it)."""
    ankle, up = leg
    off = p - ankle
    t = off.dot(up)
    return t, off - up * t


def measured(leg_of, shoes, step):
    """Each leg's shoe: its top (how far up the leg) and, step by step up the leg, the middle of
    its wall and how far out from that middle the wall stands."""
    found = {side: [] for side in leg_of}
    for shoe in shoes:  # a shoe is on the foot its middle is nearest: a foot crossed before the other leg lies nearer that leg's line than its own
        some = points(shoe, False)
        if not some:
            continue
        middle = sum(some, Vector()) / len(some)
        side = min(leg_of, key=lambda one: (leg_of[one][0] - middle).length)
        found[side] += [along(leg_of[side], p) for p in some]
    column = {}
    for side, some in found.items():
        if not some:
            continue
        steps = {}
        for t, across in some:
            steps.setdefault(int(t // step), []).append(across)
        ring = {}
        for key, many in steps.items():
            middle = sum(many, Vector()) / len(many)
            ring[key] = (middle, max((one - middle).length for one in many))
        column[side] = (max(t for t, _ in some), ring)
    return column


def riding(thing):
    """A piece's points that ride a leg's bones (the bone that carries each most), each to its
    leg's side; None: the piece rides no bone of its own."""
    names = {group.index: group.name for group in thing.vertex_groups}
    if not names:
        return None
    ride = {}
    for v in thing.data.vertices:
        held = [one for one in v.groups if one.group in names and one.weight > 0]
        name = names[max(held, key=lambda one: one.weight).group] if held else ''
        if name.startswith(LEG):
            ride[v.index] = next((side for side in SIDES if '.%s' % side in name), None)
    return ride


def bone_at(rig, side, p):
    """The leg bone of a side whose length passes nearest a point (as posed)."""
    def apart(bone):
        a, b = rig.matrix_world @ bone.head, rig.matrix_world @ bone.tail
        share = min(max((p - a).dot(b - a) / max((b - a).length_squared, 1e-12), 0.0), 1.0)
        return (a.lerp(b, share) - p).length
    return min((bone for bone in rig.pose.bones if bone.name.startswith(LEG) and ('.%s' % side) in bone.name), key=apart)


def rested(rig, thing, side, at, up):
    """The shoe's level (a point and the way up the leg, as posed) where the piece rests: as the
    bone that carries the leg there moves it, undone."""
    bone = bone_at(rig, side, at)
    moved = rig.matrix_world @ bone.matrix @ bone.bone.matrix_local.inverted() @ rig.matrix_world.inverted()
    back = thing.matrix_world.inverted() @ moved.inverted()
    return back @ at, (back.to_3x3() @ up).normalized()


def cut_at(rig, thing, leg_of, column, below, found, ride):
    """The piece cut through where each leg's shoe ends (a little under its top), so what goes
    into the shoe leaves a clean edge there and not a whole long face of the piece's."""
    held = bmesh.new()
    held.from_mesh(ORIGINAL[thing.name])
    held.verts.ensure_lookup_table()
    on = set()
    for side, (top, _) in column.items():
        ankle, up = leg_of[side]
        near = {index for index, on in ride.items() if on == side}
        faces = [face for face in held.faces if any(v.index in near for v in face.verts)]
        if not faces:
            continue
        at, way = rested(rig, thing, side, ankle + up * (top - below), up)
        edges = {edge for face in faces for edge in face.edges}
        verts = {v for face in faces for v in face.verts}
        made = bmesh.ops.bisect_plane(held, geom=list(verts) + list(edges) + faces, plane_co=at, plane_no=way, dist=1e-5)
        on.update(v for v in made['geom_cut'] if isinstance(v, bmesh.types.BMVert))
    held.verts.index_update()
    edge = {v.index for v in on}
    held.to_mesh(thing.data)
    held.free()
    thing.data.update()
    return edge


def tucked(rig, shoes, pieces):
    """Every piece's points that stand in a shoe made undrawn (and those of a piece no longer in
    one drawn again). Returns each piece's name and how many points went in."""
    below, reach, step = told()
    leg_of = legs(rig)
    column = measured(leg_of, shoes, step) if shoes else {}
    count = {}
    for thing in pieces:
        ride = riding(thing)
        if ride is None:
            continue
        if thing.name not in ORIGINAL:
            ORIGINAL[thing.name] = thing.data.copy()
        else:
            held = bmesh.new()  # the piece as it was made, before any shoe of this run cut it
            held.from_mesh(ORIGINAL[thing.name])
            held.to_mesh(thing.data)
            held.free()
        group = thing.vertex_groups.get(GROUP) or thing.vertex_groups.new(name=GROUP)
        mask = thing.modifiers.get(MASK)
        found = points(thing, True) if column and ride else None  # (None where its points are not its own: then nothing is tucked)
        inside = []
        edge = set()
        if found:
            edge = cut_at(rig, thing, leg_of, column, below, found, ride)
            ride = riding(thing)
            found = points(thing, True)
        group.remove(range(len(thing.data.vertices)))
        for index, side in (ride.items() if found else ()):
            p = found[index]
            if side not in column:
                continue
            top, ring = column[side]
            t, across = along(leg_of[side], p)
            key = int(t // step)
            if index in edge or t > top - below - EDGE or key < min(ring):
                continue
            middle, wide = ring[key] if key in ring else ring[min(ring, key=lambda one: abs(one - key))]
            if (across - middle).length < wide + reach:
                inside.append(index)
        if inside:
            group.add(inside, 1.0, 'REPLACE')
            if mask is None:
                mask = thing.modifiers.new(MASK, 'MASK')
                mask.vertex_group, mask.invert_vertex_group = GROUP, True
                rig_at = next((k for k, one in enumerate(thing.modifiers) if one.type == 'ARMATURE'), -1)
                thing.modifiers.move(len(thing.modifiers) - 1, rig_at + 1)  # straight after the bones move it: a smoothing after it would carry the mask a ring past the cut
        if mask is not None:
            mask.show_render = mask.show_viewport = bool(inside)
        count[thing.name] = len(inside)
    return count
