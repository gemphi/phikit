"""Make-up as a runway artist lays it (`data/character/makeup.tsv`): colour held per face
corner on every mesh, so the skin can carry a smooth smoky gradient round the eyes while the
lips keep their crisp border on the modeller's seam loop. Every amount is measured from the
eye opening the model already has - distance along the skin - so nothing is drawn by hand."""
import heapq
import math

import bpy

import table
import usd

NAME = 'look'
_measured = {}


def setting():
    """The make-up table as numbers, the liner's colour as a linear colour."""
    row = dict(table.rows('makeup'))
    out = {key: float(value) for key, value in row.items() if not value.startswith('#')}
    out['liner.colour'] = usd.hexed(row['liner.colour'])
    return out


def smooth(low, high, value):
    """0 below low, 1 above high, a smooth S between (Hermite)."""
    if high == low:
        return float(value >= high)
    t = min(1.0, max(0.0, (value - low) / (high - low)))
    return t * t * (3 - 2 * t)


def measured(skin):
    """For every point of the skin: how far it is along the skin from the nearer eye's
    opening (mm), and where it stands from that eye's centre (out and up, mm). Read once."""
    if skin.name in _measured:
        return _measured[skin.name]
    mesh = skin.data
    count = {}
    for face in mesh.polygons:
        for key in face.edge_keys:
            key = tuple(sorted(key))
            count[key] = count.get(key, 0) + 1
    rim = {}
    for (a, b), n in count.items():
        if n != 1:
            continue
        middle = (mesh.vertices[a].co + mesh.vertices[b].co) / 2
        if abs(middle.x) > 0.02 and abs(middle.z - 1.638) < 0.02:
            side = 1 if middle.x > 0 else -1
            rim.setdefault(side, set()).update((a, b))
    centre = {side: sum((mesh.vertices[v].co for v in points), mesh.vertices[next(iter(points))].co * 0) / len(points) for side, points in rim.items()}
    near = {}
    for e in mesh.edges:
        a, b = e.vertices
        length = (mesh.vertices[a].co - mesh.vertices[b].co).length * 1000
        near.setdefault(a, []).append((b, length))
        near.setdefault(b, []).append((a, length))
    far = [math.inf] * len(mesh.vertices)
    queue = []
    for points in rim.values():
        for v in points:
            far[v] = 0.0
            queue.append((0.0, v))
    heapq.heapify(queue)
    while queue:
        d, v = heapq.heappop(queue)
        if d > far[v] or d > 40:
            continue
        for w, length in near.get(v, ()):
            if d + length < far[w]:
                far[w] = d + length
                heapq.heappush(queue, (far[w], w))
    out = []
    for v in mesh.vertices:
        side = 1 if v.co.x > 0 else -1
        c = centre.get(side)
        out.append((far[v.index], (abs(v.co.x) - abs(c.x)) * 1000 if c else 0.0, (v.co.z - c.z) * 1000 if c else 0.0))
    _measured[skin.name] = out
    return out


def lid(skin, base, shadow, made):
    """The skin's colour at every point: its own, under the smoky shadow and the liner."""
    point = measured(skin)
    out = []
    for far, out_mm, up_mm in point:
        upper = smooth(-1.5, 2.5, up_mm + made['lift'] * out_mm)
        reach = made['reach'] + made['wing'] * smooth(0.0, 14.0, out_mm)
        top = upper * (1 - smooth(made['hold'] * reach, reach, far))
        bottom = (1 - upper) * (1 - smooth(0.0, made['under'], far)) * made['under.strength'] / made['strength']
        cover = made['strength'] * max(top, bottom)
        line = upper * (1 - smooth(made['liner'], made['liner.fade'], far)) * made['liner.strength']
        colour = [b * (1 - cover) + s * cover for b, s in zip(base, shadow)]
        out.append([c * (1 - line) + l * line for c, l in zip(colour, made['liner.colour'])])
    return out


def flat(thing):
    """A colour on every face corner of a mesh: its face's material's own."""
    mesh = thing.data
    found = mesh.color_attributes.get(NAME) or mesh.color_attributes.new(NAME, 'FLOAT_COLOR', 'CORNER')
    colour = [tuple(slot.material.diffuse_color[:3]) if slot.material else (0.7, 0.7, 0.7) for slot in thing.material_slots] or [(0.7, 0.7, 0.7)]
    values = []
    for face in mesh.polygons:
        c = colour[min(face.material_index, len(colour) - 1)]
        values.extend((*c, 1.0) * face.loop_total)
    found.data.foreach_set('color', values)
    mesh.color_attributes.active_color = found
    return found


def paint(objects, skin, person):
    """Every shown mesh in its materials' colours; the skin made up: the smoky lids in the
    character's shadow colour (`colour <key> shadow`), the lips edge to edge on their faces.
    The worn colours must be set on the materials first."""
    made = setting()
    for thing in objects:
        if thing.type == 'MESH' and thing.data.polygons:
            flat(thing)
    if not made.get('paint'):
        lip = [slot.material for slot in skin.material_slots if slot.material and slot.material.name == 'Make-up lip']
        bare = tuple(skin.material_slots[0].material.diffuse_color[:3])
        flat_skin = skin.data.color_attributes[NAME]
        flat_skin.data.foreach_set('color', [*(bare + (1.0,))] * len(skin.data.loops))
        return
    shade = person['colour'].get('shadow')
    if not shade or not made.get('paint'):
        return
    mesh = skin.data
    base = tuple(skin.material_slots[0].material.diffuse_color[:3])
    lip = {index for index, slot in enumerate(skin.material_slots) if slot.material and table.look_name(slot.material.name, {}) in ('make_up_lip',)}
    colour = lid(skin, base, usd.hexed(shade), made)
    found = mesh.color_attributes[NAME]
    values = []
    for face in mesh.polygons:
        if face.material_index in lip:
            c = tuple(skin.material_slots[face.material_index].material.diffuse_color[:3])
            values.extend((*c, 1.0) * face.loop_total)
            continue
        for loop in range(face.loop_start, face.loop_start + face.loop_total):
            values.extend((*colour[mesh.loops[loop].vertex_index], 1.0))
    found.data.foreach_set('color', values)
