"""His hair (data/character/pal.tsv's `hairdo` rows): he is not always bald. A cut is made as
his beard is (pal_beard.py): cut from the skin of his own scalp - everything over a hairline
laid on the head's own measures (over his brow before him, over his ears at his sides, down
to his nape behind) - and stood off his skull by its thickness, thin at its edge and thick
on top, in strands. A cut may stand higher before him (a quiff), lean to one side of a
parting, be cut close at the sides (a fade), keep only a strip down the middle, curl, and
fall: long hair hangs in locks from under the hairline at his sides and back, in waves. So every cut fits
whichever head he wears."""
import math
import random

import bpy
import bmesh
from mathutils import Vector, kdtree

import pal
import table

SOFT = 0.006  # metres: how far in from its edge his hair comes to its full thickness
WORD = ('front', 'nape', 'edge', 'top', 'quiff', 'sweep', 'fall', 'wave', 'curl', 'fade', 'strip')


def cuts():
    """The table's cuts: name to what it is told by (a measure a row leaves out is none)."""
    return {name: {word: float(cells[k]) if k < len(cells) else 0.0 for k, word in enumerate(WORD)} for name, *cells in table.of(pal.rows(), 'hairdo')}


def hairline(mark, crown, cut):
    """Where a cut's hair begins, by how far round his head a place is (0 before him, half a
    turn behind): a height."""
    front = mark['brow'] + (crown - mark['brow']) * cut['front']
    side = mark['ear'][1] + 0.004 if mark['eared'] else mark['level']
    back = (mark['ear'][0] if mark['eared'] else mark['mouth']) - cut['nape']

    def eased(a, b, share):
        share = min(max(share, 0.0), 1.0)
        return a + (b - a) * share * share * (3 - 2 * share)

    def at(round_):
        if round_ < 0.55:
            return front
        if round_ < 1.0:
            return eased(front, side, (round_ - 0.55) / 0.45)
        return eased(side, back, (round_ - 1.0) / 0.5)
    return at


def curled(p, cut):
    """A curl's bump at a place of his scalp (0 to 1): round knots a curl apart."""
    size = pal.number('curl-size')
    return (0.5 + 0.5 * math.sin(p.x / size * 2.1) * math.sin(p.y / size * 1.7 + 0.6) * math.sin(p.z / size * 1.9 + 1.1)) if cut['curl'] else 0.0


def looks(colour):
    """Hair's two looks: its colour, and a little lighter where a strand catches the light."""
    hair = colour or table.one(pal.rows(), 'hair')[0]
    tone = pal.number('strand', 2)
    out = []
    for index, shade in enumerate((0.0, tone)):
        look = pal.toned('hair-%d' % index, hair)
        look.diffuse_color = (*(c + (1 - c) * shade for c in look.diffuse_color[:3]), 1.0)
        look.roughness = 0.9
        out.append(look)
    return out


def stranded(held, normal_of, thick, along, apart, deep):
    """Hair laid in strands: each point stood off by its thickness, less where a strand's
    hollow runs (a wave across the strands, `along` a place's distance across them), and a
    face in the lighter look where it lies on a strand's crest - so the hair reads as one
    body in waves, never as dots with gaps between."""
    crest = {}
    for v in held.verts:
        wave = 0.5 + 0.5 * math.cos(2 * math.pi * along(v.co) / apart)
        v.co += normal_of[v] * thick[v] * (1 - deep + deep * wave)
        crest[v] = wave
    for face in held.faces:
        face.material_index = int(sum(crest[v] for v in face.verts) / len(face.verts) > 0.62)


def locked(held, body, mark, cut, name, line, axis, head=None):
    """Long hair: locks hanging from under the hairline round his sides and back (`lock`
    rows), each a tube of its own that falls under its weight, lies on his skin where it
    meets it (his neck, his shoulders) and slides off it, waves and curls as the cut says and
    narrows to its tip - so long hair hangs as hair, never as one sheet (the sheet hung in
    flat slabs, 4 Dec). `head`: the bone group it moves with (its index among his skin's
    groups)."""
    found = [cells for cut_name, *cells in table.of(pal.rows(), 'lock') if cut_name == name]
    if not found:
        raise SystemExit('pal_hair: the cut %s falls but has no lock row' % name)
    count, broad, depth, narrow, spring, twist = (float(cell) for cell in found[0])
    rise, gap, _shell, along, around = (float(cell) for cell in table.one(pal.rows(), 'lock-lie'))
    along, around = int(along), int(around)
    weight = held.verts.layers.deform.verify()
    skin = body.data.vertices
    tree = kdtree.KDTree(len(skin))
    for index, v in enumerate(skin):
        tree.insert(v.co, index)
    tree.balance()
    start, waves = math.radians(pal.number('fall-from')), pal.number('fall-wave')
    bottom = line(1.0) - cut['fall']
    down = Vector((0.0, 0.0, -1.0))
    dice = random.Random(name)

    def outward(p):
        flat = Vector((p.x, p.y - axis, 0.0))
        return flat.normalized() if flat.length > 1e-6 else Vector((0.0, 1.0, 0.0))

    def scalp(turn, z):
        way = Vector((math.sin(turn), -math.cos(turn), 0.0))
        ring = [v.co for v in skin if abs(v.co.z - z) < 0.006]
        reach = [(p - Vector((0.0, axis, p.z))).dot(way) for p in ring if outward(p).dot(way) > 0.97]
        return (max(reach), way) if reach else (None, way)

    for k in range(int(count)):
        turn = start + (2 * math.pi - 2 * start) * (k + 0.5 + 0.3 * (dice.random() - 0.5)) / count
        round_ = min(turn, 2 * math.pi - turn) / (math.pi / 2)
        top = line(round_) + rise
        reach, way = scalp(turn, top)
        if reach is None:
            continue
        half = broad * (2 * math.pi - 2 * start) / count * reach / 2
        length = (top - bottom) * (1.15 + 0.1 * dice.random())

        def size(t):
            wide = half * (1 - narrow * t ** 1.5) * (0.35 if t >= 1 else 1)
            return wide, wide * depth
        p = Vector((0.0, axis, top)) + way * (reach + size(0)[1] + gap)
        path = [p]
        step = length / along
        for index in range(along):
            q = p + (down + outward(p) * 0.25).normalized() * step
            keep = size((index + 1) / along)[1] + gap
            for _ in range(3):
                near, at, _far = tree.find(q)
                clear = (q - near).dot(skin[at].normal)
                if clear < keep:
                    q = q + skin[at].normal * (keep - clear)
            p = p + (q - p).normalized() * step
            path.append(p)
        rings = []
        phase = turn * 3
        for index, c in enumerate(path):
            t = index / along
            ahead = (path[min(index + 1, along)] - path[max(index - 1, 0)]).normalized()
            side = ahead.cross(outward(c)).normalized()
            out = side.cross(ahead).normalized()
            spun = 2 * math.pi * t * length / twist + k if twist > 0 else 0.0
            c = c + side * cut['wave'] * reach * t * math.sin(2 * math.pi * waves * t + phase) + out * spring * t * t
            c = c + (side * math.cos(spun) + out * math.sin(spun)) * cut['curl'] * min(1.0, t * 4)
            wide, deep = size(t)
            ring = [held.verts.new(c + side * math.cos(2 * math.pi * j / around) * wide + out * math.sin(2 * math.pi * j / around) * deep) for j in range(around)]
            rings.append(ring)
        ends = [held.verts.new(sum((v.co for v in rings[0]), Vector()) / around), held.verts.new(path[-1] + (path[-1] - path[-2]).normalized() * size(1)[0] * 0.5)]
        if head is not None:
            for v in [v for ring in rings for v in ring] + ends:
                v[weight][head] = 1.0
        for index in range(along):
            for j in range(around):
                n = (j + 1) % around
                face = held.faces.new((rings[index][j], rings[index][n], rings[index + 1][n], rings[index + 1][j]))
                face.material_index = int(math.sin(2 * math.pi * (j + 0.5) / around) > 0.5)
        for j in range(around):
            n = (j + 1) % around
            held.faces.new((ends[0], rings[0][n], rings[0][j]))
            held.faces.new((rings[-1][j], rings[-1][n], ends[1]))


def grown(scene, body, mark, name, colour=None):
    """A cut's hair grown on him: the thing, and how many points of his scalp it covers
    (`bald`, or a head with no face measured: nothing)."""
    cut = cuts().get(name)
    if cut is None or max(cut['edge'], cut['top']) <= 0:
        return None, 0
    crown = max(v.co.z for v in body.data.vertices)
    line = hairline(mark, crown, cut)
    axis = mark['axis']
    made = body.copy()
    made.data = body.data.copy()
    made.name = made.data.name = 'hair'
    scene.collection.objects.link(made)
    held = bmesh.new()
    held.from_mesh(made.data)
    held.normal_update()
    thick = {}
    for v in held.verts:
        p = v.co
        if p.z < mark['chin']:
            continue
        round_ = math.atan2(abs(p.x), axis - p.y) / (math.pi / 2)
        foot = line(round_)
        if p.z <= foot or (cut['strip'] and abs(p.x) > cut['strip']):
            continue
        up = min((p.z - foot) / max(crown - foot, 1e-6), 1.0)
        before = max(0.0, math.cos(round_ * math.pi / 2))  # 1 before him, 0 from his sides back
        side = min(1.0, abs(p.x) / max(abs(p.x) + 0.04 * (1 - up), 1e-6)) if cut['fade'] else 0.0
        lean = 1 + cut['sweep'] * (p.x / (abs(p.x) + 0.02)) * up  # more of it on his left of the parting
        body_ = cut['edge'] + (cut['top'] - cut['edge']) * up ** 0.7 + cut['quiff'] * before * up
        body_ *= (1 - cut['fade'] * side * (1 - up))  # a fade: close at the sides, full on top
        thick[v] = (body_ * lean + cut['curl'] * curled(p, cut)) * min(1.0, (p.z - foot) / SOFT + 0.2)
    bmesh.ops.delete(held, geom=[face for face in held.faces if not all(v in thick for v in face.verts)], context='FACES')
    held.normal_update()
    normal_of = {v: v.normal.copy() for v in held.verts}
    apart, deep = pal.number('strand'), pal.number('strand', 1)
    stranded(held, normal_of, thick, lambda co: co.x + 0.35 * cut['sweep'] * (co.y - axis), apart, deep)
    count = len(held.verts)
    cap = made.vertex_groups.new(name='hair-cap')
    weight = held.verts.layers.deform.verify()
    for v in held.verts:
        v[weight][cap.index] = 1.0
    if cut['fall'] > 0:
        group = made.vertex_groups.get(table.one(pal.rows(), 'carry')[0])
        locked(held, body, mark, cut, name, line, axis, group.index if group else None)
    held.to_mesh(made.data)
    held.free()
    made.data.materials.clear()
    for look in looks(colour):
        made.data.materials.append(look)
    for other in [one for one in made.modifiers if one.type != 'ARMATURE']:
        made.modifiers.remove(other)
    solid = made.modifiers.new('thick', 'SOLIDIFY')
    solid.thickness, solid.offset = max(cut['edge'], 0.003), -1.0
    solid.vertex_group = cap.name  # the cap only: the locks are whole tubes, a full shell inside them would poke through
    solid.thickness_vertex_group = pal.number('lock-lie', 2)
    return made, count
