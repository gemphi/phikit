"""Beads strung along a path that lies on a body - what a necklace (rope.py) and a cuff
(cuff.py) are both made of: the surfaces a path is laid on, a bead of each kind in its own
frame (face to -y, z up, its back on the surface at y 0, its length along x), a part set on
the path facing off the surface, and the stringing itself, the beads spread to fill the path."""
import bisect
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lobe_shape import Made, ball, stone

FIT = 1.03  # the room a bead takes along its strand, in its own length


def surfaces(things):
    """Each thing as it stands now and as a picture will have it (rounded as finely as the
    picture rounds it - what lies on a coarser reading of it sinks into the finer), to ask
    where it is."""
    kept = [(mod, mod.show_viewport, getattr(mod, 'levels', None)) for thing in things for mod in thing.modifiers]
    for mod, _, levels in kept:
        mod.show_viewport = mod.show_render
        if mod.type == 'SUBSURF':
            mod.levels = mod.render_levels
    deps = bpy.context.evaluated_depsgraph_get()
    deps.update()
    out = []
    for thing in things:
        found = thing.evaluated_get(deps)
        mesh, world = found.to_mesh(), found.matrix_world
        out.append(BVHTree.FromPolygons([tuple(world @ v.co) for v in mesh.vertices], [tuple(p.vertices) for p in mesh.polygons]))
        found.to_mesh_clear()
    for mod, shown, levels in kept:
        mod.show_viewport = shown
        if mod.type == 'SUBSURF':
            mod.levels = levels
    return out


def hit(trees, start, way, reach):
    """The first of the surfaces a ray meets: how far along it, and how the surface faces
    there (toward where the ray came from). None: it meets none."""
    best = None
    for tree in trees:
        _, face, _, far = tree.ray_cast(start, way, reach)
        if far is not None and (best is None or far < best[0]):
            best = (far, -face if face.dot(way) > 0 else face)
    return best


def met(trees, start, way, reach):
    """How far along a ray the first of the surfaces is met (None: none is)."""
    got = hit(trees, start, way, reach)
    return got[0] if got else None


def placed(made, part, at, out, along):
    """A part made in its own frame set at a point: its face turned `out`, off the surface,
    its length `along` the path."""
    back = -out.normalized()
    across = (along - back * along.dot(back)).normalized()
    rise = across.cross(back)
    base = len(made.verts)
    made.verts.extend(at + across * v.x + back * v.y + rise * v.z for v in part.verts)
    made.faces.extend(tuple(base + i for i in face) for face in part.faces)
    made.look.extend(part.look)
    made.flat.extend(part.flat)


def bead(metal, word):
    """One bead of a pattern, `kind:look:measures`: the part, how long it is along the strand,
    how high it stands across it. Kinds: ball (a pearl or bead: radius), pave (a ball set all
    over: radius), pill (a rounded bar lying along the strand: length, radius), stone (a cut
    round stone in a rim, facing out: radius), bloom (a flower of beads, its petals of another
    look: radius, look), gap (nothing: length)."""
    kind, look, *rest = word.split(':')
    size = [float(v) for v in rest if v[:1].isdigit() or v[:1] == '.']
    other = next((v for v in rest if not (v[:1].isdigit() or v[:1] == '.')), look)
    part = Made(metal)
    match kind:
        case 'gap':
            return None, float(look), 0.0
        case 'ball' | 'pave':
            ball(part, Vector((0, -size[0], 0)), size[0], look, rows=8 if kind == 'pave' else 10, cols=14 if kind == 'pave' else 16, flat=kind == 'pave')
            return part, 2 * size[0], 2 * size[0]
        case 'pill':
            long, radius = size
            ball(part, Vector((0, -radius, 0)), radius, look, rows=10, cols=16)
            for v in part.verts:
                v.x += (long / 2 - radius) * (1 if v.x >= 0 else -1)
            return part, long, 2 * radius
        case 'stone':
            stone(part, Vector((0, -0.6 * size[0], 0)), 'round', 2 * size[0], 2 * size[0], look)
            return part, 2.1 * size[0], 2.1 * size[0]
        case 'bloom':
            radius = size[0]
            ball(part, Vector((0, -radius, 0)), radius, look, rows=8, cols=12)
            for k in range(6):
                ball(part, Vector((1.75 * radius * math.cos(k * math.pi / 3), -0.8 * radius, 1.75 * radius * math.sin(k * math.pi / 3))), 0.8 * radius, other, rows=8, cols=12)
            return part, 5.1 * radius, 5.1 * radius
    raise ValueError('strand: no bead of kind %s' % kind)


def measured(path, closed):
    """How far along a path each of its points is, and its whole length."""
    along = [0.0]
    for k in range(1, len(path) + (1 if closed else 0)):
        along.append(along[-1] + (path[k % len(path)] - path[k - 1]).length)
    return along


def piece(along, far):
    """Which piece of a path a place so far along it is in, and how far through that piece."""
    k = min(max(bisect.bisect_right(along, far) - 1, 0), len(along) - 2)
    return k, (far - along[k]) / max(along[k + 1] - along[k], 1e-9)


def spot(path, along, far):
    """The point so far along a path, and which way the path runs there."""
    k, share = piece(along, far)
    a, b = path[k], path[(k + 1) % len(path)]
    return a.lerp(b, share), (b - a).normalized()


def strung(made, path, outward, pattern, closed=True, facing=None):
    """A pattern's beads, turn about, along a path lying on a surface, as many as fit, spread
    to fill the whole of it. Which way is off the surface at a place: `facing`, how the
    surface faces under each point of the path, or else `outward(point)`."""
    along = measured(path, closed)
    beads = [bead(made.metal, word) for word in pattern]
    chosen, used = [], 0.0
    while used + beads[len(chosen) % len(beads)][1] * FIT <= along[-1]:
        chosen.append(beads[len(chosen) % len(beads)])
        used += chosen[-1][1] * FIT
    slack, far = (along[-1] - used) / max(len(chosen), 1), 0.0
    for part, long, _ in chosen:
        if part:
            at, way = spot(path, along, far + (long * FIT + slack) / 2)
            k, share = piece(along, far + (long * FIT + slack) / 2)
            off = facing[k].lerp(facing[(k + 1) % len(path)], share).normalized() if facing else outward(at)
            placed(made, part, at, off, way)
        far += long * FIT + slack


def meshed(scene, name, made, material):
    """What was made, as a thing in the scene (its mesh made anew where the thing is there)."""
    used = sorted(set(made.look))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in made.verts], [], made.faces)
    for look in used:
        mesh.materials.append(material[look])
    mesh.polygons.foreach_set('material_index', [used.index(look) for look in made.look])
    mesh.polygons.foreach_set('use_smooth', [not flat for flat in made.flat])
    mesh.update()
    thing = bpy.data.objects.get(name)
    if thing is None:
        thing = bpy.data.objects.new(name, mesh)
        scene.collection.objects.link(thing)
    else:
        old, thing.data = thing.data, mesh
        bpy.data.meshes.remove(old)
    return thing
