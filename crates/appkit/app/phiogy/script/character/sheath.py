"""Garments that are a shell of the character's own skin (data/character/singer.tsv: `sheath`,
`open`, `pad`, `layer`, `notch`, `net`): a jacket, shorts, gloves, tights. Each is the skin's own faces over a
part of the body, set off it by the garment's thickness, cut clean along its ends and its
opening, and edged back down onto the skin, with the skin's own weights - so it bends exactly
as she does, in any pose, and nothing has to be fitted. A layer is a second skin over part of
a sheath (a lapel, a waistband, a cuff), cut out of it the same way. The skin a sheath covers
is left undrawn (one mask on the body, `sheath-under`) - but under a net (fishnet tights: the
sheath's own edges as threads), where the skin shows through."""
import bmesh
import bpy
from mathutils import Vector

import table

UNDER = 'sheath-under'  # the body's modifier that leaves skin under the sheaths undrawn
FRONT = -0.15           # a face looks forward where its normal's y is under this
SPARE = 0.04            # metres: how far past a sheath's ends its faces are taken before they are cut there
THICK = 'thick'         # a point's own distance off what lies under it, kept on the mesh
X, Z = Vector((1.0, 0.0, 0.0)), Vector((0.0, 0.0, 1.0))


LOOK = 'singer'  # the table the look is read from (singer.py's `wearing` names another)


def rows():
    return table.rows(LOOK)


def designs():
    """The table's sheaths: name to its thickness, its reach and its bones' rule; with its
    opening, its pads and its layers."""
    table_rows = rows()
    end = lambda cell: None if cell == '-' else float(cell)
    out = {name: {'thick': float(thick), 'low': end(low), 'high': end(high), 'rule': rule, 'bones': tuple(bones), 'open': None, 'pad': [], 'layer': [], 'notch': {}, 'net': None, 'aslant': False, 'taut': False, 'keep': False}
           for name, thick, low, high, rule, *bones in table.of(table_rows, 'sheath')}
    for name, start, stop, narrow, wide in table.of(table_rows, 'open'):
        out[name]['open'] = (float(start), float(stop), float(narrow), float(wide))
    for name, more, x, z, reach in table.of(table_rows, 'pad'):
        out[name]['pad'].append((float(more), float(x), float(z), float(reach)))
    for name, thread, *how in table.of(table_rows, 'net'):
        out[name]['net'], out[name]['aslant'] = float(thread), 'aslant' in how
    for name, in table.of(table_rows, 'taut'):
        out[name]['taut'] = True
    for name, in table.of(table_rows, 'keep'):
        out[name]['keep'] = True
    for layer, name, over, where, by in table.of(table_rows, 'layer'):
        out[name]['layer'].append((layer, float(over), where, float(by)))
    for layer, name, high, deep, half in table.of(table_rows, 'notch'):
        out[name]['notch'].setdefault(layer, []).append((float(high), float(deep), float(half)))
    return out


def shown(body):
    """The body as she now stands, as it is made but for its rounding and what hides parts of
    it: its points, their normals, its faces."""
    kept = [(mod, mod.show_viewport) for mod in body.modifiers if mod.type in ('SUBSURF', 'MASK')]
    for mod, _ in kept:
        mod.show_viewport = False
    bpy.context.view_layer.update()
    seen = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = seen.to_mesh()
    turn = seen.matrix_world.to_3x3()
    out = ([seen.matrix_world @ v.co for v in mesh.vertices], [(turn @ v.normal).normalized() for v in mesh.vertices], [tuple(face.vertices) for face in mesh.polygons])
    seen.to_mesh_clear()
    for mod, on in kept:
        mod.show_viewport = on
    bpy.context.view_layer.update()
    return out


def rested(rig, body):
    """The body at rest (`shown`, her rig held at rest the while)."""
    was, rig.data.pose_position = rig.data.pose_position, 'REST'
    out = shown(body)
    rig.data.pose_position = was
    bpy.context.view_layer.update()
    return out


def gap(design, z):
    """Half the width of a sheath's opening at a height (under its start: none)."""
    if design['open'] is None:
        return -1.0
    start, stop, narrow, wide = design['open']
    return -1.0 if z < start else narrow + (wide - narrow) * (z - start) / (stop - start)


def thickness(design, p):
    """How far off the skin a sheath lies at a place: its own thickness, and its pads'."""
    thick = design['thick']
    for more, x, z, reach in design['pad']:
        near = max(1.0 - (((abs(p.x) - x) ** 2 + (p.z - z) ** 2) ** 0.5) / reach, 0.0)
        thick += more * near * near * (3 - 2 * near)
    return thick


def cut(held, spot, way, keep=None, front=False):
    """A mesh cut along a plane (`front`: only where it looks forward); `keep`: the side kept
    (1: the way the plane looks, -1: the other), the rest taken away."""
    faces = [face for face in held.faces if not front or face.normal.y < FRONT]
    geom = list({v for face in faces for v in face.verts}) + list({e for face in faces for e in face.edges}) + faces
    bmesh.ops.bisect_plane(held, geom=geom, plane_co=spot, plane_no=way, clear_inner=keep == 1, clear_outer=keep == -1)
    held.normal_update()


def slants(design, by=0.0):
    """The two planes of a sheath's V opening (its edges, or lines `by` outside them): each a
    spot on it and the way it looks, outward from the opening."""
    start, stop, narrow, wide = design['open']
    out = []
    for side in (1, -1):
        along = Vector((side * (wide - narrow), 0.0, stop - start)).normalized()
        out.append((Vector((side * (narrow + by), 0.0, start)), Vector((side * along.z, 0.0, -side * along.x))))
    return out


def lies(design, face, where, by):
    """Whether a face of a sheath lies under a layer."""
    middle = face.calc_center_median()
    match where:
        case 'edge':
            return face.normal.y < FRONT and middle.z > design['open'][0] and 0 <= abs(middle.x) - gap(design, middle.z) < by
        case 'under':
            return middle.z < by
        case 'beyond':
            return abs(middle.x) > by


def notched(held, design, high, keep, slope):
    """A V notch cut into a layer's outer edge either side of the opening (a lapel's): its
    point at a height, `keep` out from the opening's edge, widening outward by `slope`."""
    for side in (1, -1):
        point = Vector((side * (gap(design, high) + keep), 0.0, high))
        ways = [Vector((-side * slope, 0.0, up)).normalized() for up in (1.0, -1.0)]
        for way in ways:
            cut(held, point, way, front=True)
        gone = [face for face in held.faces if all((face.calc_center_median() - point).dot(way) < 0 for way in ways)]
        bmesh.ops.delete(held, geom=gone, context='FACES')
    held.normal_update()


def edged(held, thick, down):
    """A shell's open edges brought down onto what lies under it (a rim, so nothing shows
    under it): from each point of an edge, a face `down(point)` of its own distance inward."""
    foot = {}
    for edge in [edge for edge in held.edges if edge.is_boundary]:
        a, b = edge.verts
        for v in (a, b):
            if v not in foot:
                foot[v] = held.verts.new(v.co - v.normal * down(v[thick]), v)
        held.faces.new((a, b, foot[b], foot[a]))
    held.normal_update()


MERGE = 0.0012  # metres: net points nearer than this are one point


def taut(mesh):
    """A sheath drawn taut over what it holds, either side of her apart: only its outermost
    points kept, and stretched between them (a slipper closed smooth over the toes, not a
    glove round each). The points kept keep their weights."""
    held = bmesh.new()
    held.from_mesh(mesh)
    for side in (1, -1):
        mine = [v for v in held.verts if v.co.x * side > 0]
        bmesh.ops.delete(held, geom=list({face for v in mine for face in v.link_faces}), context='FACES_ONLY')
        found = bmesh.ops.convex_hull(held, input=mine)
        bmesh.ops.delete(held, geom=[one for one in found['geom_interior'] + found['geom_unused'] if isinstance(one, bmesh.types.BMVert)], context='VERTS')
    bmesh.ops.recalc_face_normals(held, faces=held.faces)
    held.to_mesh(mesh)
    held.free()


def aslant(mesh):
    """A sheath's faces turned a half turn of the weave: every edge between two faces becomes
    a face of its own, from its ends to the two faces' middles, so the edges - a net's
    threads - run aslant across the skin's own rows, as a fishnet's diamonds do. A middle
    takes the weights of its face's corners, evenly."""
    held = bmesh.new()
    held.from_mesh(mesh)
    weights = held.verts.layers.deform.verify()
    made = bmesh.new()
    kept = made.verts.layers.deform.verify()
    own = {}
    for v in held.verts:
        own[v] = made.verts.new(v.co)
        for group, share in v[weights].items():
            own[v][kept][group] = share
    middle = {}
    for face in held.faces:
        middle[face] = made.verts.new(face.calc_center_median())
        for v in face.verts:
            for group, share in v[weights].items():
                middle[face][kept][group] = middle[face][kept].get(group, 0.0) + share / len(face.verts)
    for edge in held.edges:
        ends, faces = edge.verts, edge.link_faces
        match len(faces):
            case 2:
                made.faces.new((own[ends[0]], middle[faces[0]], own[ends[1]], middle[faces[1]]))
            case 1:
                made.faces.new((own[ends[0]], middle[faces[0]], own[ends[1]]))
    # Points that all but coincide (a cut's own edge) are made one: Blender's wire maker draws
    # a thread out to nowhere from the sliver between them.
    bmesh.ops.remove_doubles(made, verts=made.verts, dist=MERGE)
    made.normal_update()
    made.to_mesh(mesh)
    held.free()
    made.free()


def shell(scene, rig, body, name, design, skin):
    """A sheath as a thing in the scene: the skin's faces in its reach and on its bones, set
    off the skin, cut clean at its ends, at its opening and where its layers end, the skin's
    weights on it, bound to her rig and rounded as her body is. Not yet edged."""
    at, out, faces = skin
    names = {group.index: group.name for group in body.vertex_groups}
    weight = [{names[w.group]: w.weight for w in v.groups if w.weight > 0} for v in body.data.vertices]
    low = -1e9 if design['low'] is None else design['low'] - SPARE
    high = 1e9 if design['high'] is None else design['high'] + SPARE

    def within(i):
        share = sum(w for bone, w in weight[i].items() if bone.startswith(design['bones'])) / max(sum(weight[i].values()), 1e-9) if design['bones'] else 0.0
        return {'any': True, 'with': share >= 0.5, 'without': share < 0.5}[design['rule']] and low <= at[i].z <= high
    inside = [within(i) for i in range(len(at))]
    taken = [face for face in faces if all(inside[i] for i in face)]
    used = sorted({i for face in taken for i in face})
    new = {old: k for k, old in enumerate(used)}
    mesh = bpy.data.meshes.new('sheath-%s' % name)
    mesh.from_pydata([tuple(at[i] + out[i] * thickness(design, at[i])) for i in used], [], [tuple(new[i] for i in face) for face in taken])
    mesh.materials.append(None)
    thing = bpy.data.objects.new('sheath-%s' % name, mesh)
    scene.collection.objects.link(thing)
    groups = {}
    for k, i in enumerate(used):
        for bone, share in weight[i].items():
            if bone not in groups:
                groups[bone] = thing.vertex_groups.new(name=bone)
            groups[bone].add([k], share, 'REPLACE')
    held = bmesh.new()
    held.from_mesh(mesh)
    thick = held.verts.layers.float.new(THICK)
    for v, i in zip(held.verts, used):
        v[thick] = thickness(design, at[i])
    held.normal_update()
    if design['low'] is not None:
        cut(held, Z * design['low'], Z, keep=1)
    if design['high'] is not None:
        cut(held, Z * design['high'], Z, keep=-1)
    for _, _, where, by in design['layer']:
        match where:
            case 'edge':
                for spot, way in slants(design, by):
                    cut(held, spot, way, front=True)
            case 'under':
                cut(held, Z * by, Z)
            case 'beyond':
                cut(held, X * by, X)
                cut(held, X * -by, X)
    if design['open'] is not None:
        for spot, way in slants(design):
            cut(held, spot, way, front=True)
        cut(held, Z * design['open'][0], Z, front=True)
        gone = [face for face in held.faces if face.normal.y < FRONT and face.calc_center_median().z > design['open'][0] and abs(face.calc_center_median().x) < gap(design, face.calc_center_median().z)]
        bmesh.ops.delete(held, geom=gone, context='FACES')
    held.normal_update()
    held.to_mesh(mesh)
    held.free()
    if design['net'] is not None:
        thread = thing.modifiers.new('net', 'WIREFRAME')
        thread.thickness, thread.use_replace, thread.use_boundary, thread.use_even_offset = design['net'], True, True, False
    thing.modifiers.new('rig', 'ARMATURE').object = rig
    smooth = next((mod for mod in body.modifiers if mod.type == 'SUBSURF'), None)
    if smooth is not None and design['net'] is None:
        mine = thing.modifiers.new('round', 'SUBSURF')
        mine.levels, mine.render_levels = smooth.levels, smooth.render_levels
    for face in mesh.polygons:
        face.use_smooth = True
    return thing, {i for i in used}, taken


def layer(scene, base, name, design, over, where, by):
    """A layer as a thing of its own: the sheath's faces it lies over, copied, set `over`
    further off, and edged down onto the sheath."""
    thing = base.copy()
    thing.data = base.data.copy()
    thing.name = thing.data.name = 'sheath-%s' % name
    scene.collection.objects.link(thing)
    held = bmesh.new()
    held.from_mesh(thing.data)
    held.normal_update()
    thick = held.verts.layers.float[THICK]
    bmesh.ops.delete(held, geom=[face for face in held.faces if not lies(design, face, where, by)], context='FACES')
    held.normal_update()
    for high, deep, half in design['notch'].get(name, []):
        notched(held, design, high, by - deep, half / deep)
    for v in held.verts:
        v.co += v.normal * over
        v[thick] = over
    edged(held, thick, lambda own: own)
    held.to_mesh(thing.data)
    held.free()
    return thing


def finished(thing):
    """A sheath's own edges brought down onto the skin (after its layers are cut from it)."""
    held = bmesh.new()
    held.from_mesh(thing.data)
    held.normal_update()
    edged(held, held.verts.layers.float[THICK], lambda own: own)
    held.to_mesh(thing.data)
    held.free()


def build(scene, rig, body):
    """Every sheath of the table and its layers, in the scene, and the skin under them left
    undrawn. Name to the thing."""
    skin, out, hidden = rested(rig, body), {}, set()
    round_point = [[] for _ in skin[0]]
    for index, face in enumerate(skin[2]):
        for i in face:
            round_point[i].append(index)
    for name, design in designs().items():
        thing, used, taken = shell(scene, rig, body, name, design, skin)
        for layer_name, over, where, by in design['layer']:
            out[layer_name] = layer(scene, thing, layer_name, design, over, where, by)
        finished(thing)
        if design['taut']:
            taut(thing.data)
        if design['aslant']:
            aslant(thing.data)
        out[name] = thing
        # The skin a sheath lies over is left undrawn, face by face: a face every corner of
        # which is on the sheath's bones, between its ends and clear of its opening - so no
        # face that reaches past an end or into the opening goes with it.
        low, high = (design['low'] if design['low'] is not None else -1e9), (design['high'] if design['high'] is not None else 1e9)
        under = [design['net'] is None and not design['keep'] and i in used and low <= skin[0][i].z <= high and not (skin[1][i].y < FRONT and abs(skin[0][i].x) < gap(design, skin[0][i].z) + 0.012) for i in range(len(skin[0]))]
        kept = {index for index, face in enumerate(skin[2]) if all(under[i] for i in face)}
        hidden |= {i for i in used if under[i] and all(index in kept for index in round_point[i])}
        print('sheath %-7s %5d faces, %.1f mm off the skin%s' % (name, len(thing.data.polygons), 1000 * design['thick'], ''.join('; %s %d faces' % (one[0], len(out[one[0]].data.polygons)) for one in design['layer'])))
    if UNDER not in body.modifiers:
        mask = body.modifiers.new(UNDER, 'MASK')
        mask.mode, mask.invert_vertex_group = 'VERTEX_GROUP', True
        body.modifiers.move(len(body.modifiers) - 1, 0)
    body.vertex_groups.new(name=UNDER).add(sorted(hidden), 1.0, 'REPLACE')
    body.modifiers[UNDER].vertex_group = UNDER
    return out
