"""Clothes made to measure on the character herself (data/character/tailor.tsv).

The designer's own pieces (attire.py) are carried over from a mannequin; where one of them was
left undone - a coat with its tiers on the front only, its back one plain sack dipping under
them - or where a look needs a piece nobody modelled, the piece is made here instead, on her
own body at rest:
  ring    cloth round her trunk between two heights. At each height her outline is read off
          her skin (arms left out, hollows bridged as cloth bridges them); the cloth lies a
          given way off it, or hangs from the widest she is above it. It may flare, swell,
          fold in pleats or ruffles, open down the front, dip at the neck or the back, and
          be cut away from her shoulders along a straight armhole. Every hem is level and both sides are alike, because
          each is made from the same numbers.
  arm     cloth round an arm between two places along it: a sleeve, or a tier of one.
A form is some rings, a sleeve some arms, a piece some forms and one sleeve. Each point takes
the weights of the skin it lies over (what hangs clear takes part of what it hangs from), so
a piece bends as she does."""
import math

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

import table

Z = Vector((0.0, 0.0, 1.0))
FAR = 1.0     # metres: from how far outside her an outline is looked for
LIMB = 0.25   # metres: from how far outside an arm its skin is looked for
PER = {'pleat': 2, 'ruffle': 4, '-': 0}  # columns of cloth a fold takes


def rows():
    return table.rows('tailor')


def said(cells, usual=()):
    """Cells that each say `word:value:value` as word to values; `usual` under them."""
    return {word: rest for word, *rest in (cell.split(':') for cell in (*usual, *cells))}


def number(word):
    return float(table.one(rows(), word)[0])


def pieces():
    """The table's pieces: name to its forms and its sleeve (none: None)."""
    return {name: {'form': [cell for cell in cells if not cell.startswith('sleeve:')],
                   'sleeve': next((cell.split(':')[1] for cell in cells if cell.startswith('sleeve:')), None)}
            for name, *cells in table.of(rows(), 'make')}


def parts(word):
    """The rows of a kind (`ring`, `arm`): what they belong to, to what each says."""
    usual, out = table.one(rows(), 'usual'), {}
    for name, *cells in table.of(rows(), word):
        out.setdefault(name, []).append(said(cells, usual))
    return out


def hull(spots):
    """The outline drawn tight round some spots of a plane, as a band round them lies."""
    spots = sorted(set(spots))

    def half(run):
        out = []
        for p in run:
            while len(out) >= 2 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]) <= 0:
                out.pop()
            out.append(p)
        return out
    return half(spots)[:-1] + half(reversed(spots))[:-1]


def reach(outline, dx, dy):
    """How far from the middle an outline lies, a way (none that way: None)."""
    best = None
    for (ax, ay), (bx, by) in zip(outline, outline[1:] + outline[:1]):
        ex, ey = bx - ax, by - ay
        den = dx * ey - dy * ex
        if abs(den) < 1e-12:
            continue
        far, along = (ax * ey - ay * ex) / den, (ax * dy - ay * dx) / den
        if far > 0 and -1e-9 <= along <= 1 + 1e-9:
            best = max(best or 0.0, far)
    return best


def shape(kind, x):
    """How deep a dip is, `x` of its half-width from its middle (1: its full depth)."""
    x = abs(x)
    if x >= 1:
        return 0.0
    return {'vee': 1 - x, 'scoop': math.sqrt(1 - x * x), 'square': 1.0}[kind]


class Body:
    """Her body at rest: her trunk's outline at any height, her arms' skin, the weights of
    the skin nearest a place."""

    def __init__(self, rig, body, skin, more):
        at, faces = skin
        self.rig, self.at = rig, at
        names = {group.index: group.name for group in body.vertex_groups}
        self.weight = [{names[w.group]: w.weight for w in v.groups if w.weight > 0 and names[w.group].startswith('DEF-')} for v in body.data.vertices]
        limb = tuple(table.one(rows(), 'limb'))
        self.arm = [sum(w for bone, w in held.items() if bone.startswith(limb)) >= 0.5 * max(sum(held.values()), 1e-9) for held in self.weight]
        extra_at, extra_faces = more
        base = len(at)
        self.trunk = BVHTree.FromPolygons(list(at) + list(extra_at), [face for face in faces if not any(self.arm[i] for i in face)] + [tuple(base + i for i in face) for face in extra_faces])
        self.whole = BVHTree.FromPolygons(at, faces)
        self.near = {}
        for arm in (False, True, None):  # her trunk's skin, an arm's, all of it
            mine = [i for i in range(len(at)) if arm in (None, self.arm[i]) and self.weight[i]]
            tree = KDTree(len(mine))
            for i in mine:
                tree.insert(at[i], i)
            tree.balance()
            self.near[arm] = tree
        self.spoke, self.step = int(number('spoke')), number('step')
        self.row, self.column, self.lift = number('row'), int(number('column')), number('lift')
        self.even, self._round_middle = int(number('level')), {}
        self._round, self._middle = {}, {}

    def _between(self, key):
        """Midway between her front and her back at a height's step, on her middle line
        (nothing of her there - between her legs, over her head: None)."""
        if key not in self._middle:
            z = key * self.step
            front = self.trunk.ray_cast(Vector((0.0, -FAR, z)), Vector((0.0, 1.0, 0.0)), 2 * FAR)[0]
            back = self.trunk.ray_cast(Vector((0.0, FAR, z)), Vector((0.0, -1.0, 0.0)), 2 * FAR)[0]
            self._middle[key] = (front.y + back.y) / 2 if front is not None and back is not None else None
        return self._middle[key]

    def middle(self, z):
        """Her middle at a height, front to back: what her outline is read round and cloth is
        laid round. Her neck stands behind her bust and her hips, so it is her middle at that
        height (evened out over the heights about it), not one line through all of her; where
        there is nothing of her on her middle line, the nearest height's that has. Between two
        of the heights it is read at it runs straight from the one to the other: taken whole
        from the nearer, a cloth's rows step forward and back and show as bands."""
        k = z / self.step
        key, part = math.floor(k), k - math.floor(k)
        return self._middle_at(key) * (1 - part) + self._middle_at(key + 1) * part

    def _middle_at(self, key):
        if key not in self._round_middle:
            near = []
            for k in range(key - self.even, key + self.even + 1):
                step = 0
                while self._between(k + step) is None and self._between(k - step) is None and step < 200:
                    step += 1
                found = self._between(k + step)
                near.append(found if found is not None else self._between(k - step) or 0.0)
            self._round_middle[key] = sum(near) / len(near)
        return self._round_middle[key]

    def round(self, key):
        """Her outline at a height (`key` steps up): how far from her middle it lies along
        each spoke (nothing of her there: None)."""
        if key not in self._round:
            z, spots = key * self.step, []
            y = self.middle(z)
            for k in range(self.spoke):
                a = 2 * math.pi * k / self.spoke
                way = Vector((math.sin(a), -math.cos(a), 0.0))
                hit = self.trunk.ray_cast(Vector((0.0, y, z)) + way * FAR, -way, FAR)[0]
                if hit is not None:
                    spots.append((round(hit.x, 5), round(hit.y - y, 5)))
            line = hull(spots) if len(spots) >= 3 else None
            far = [reach(line, math.sin(2 * math.pi * k / self.spoke), -math.cos(2 * math.pi * k / self.spoke)) for k in range(self.spoke)] if line else None
            self._round[key] = far if far and all(one is not None for one in far) else None
        return self._round[key]

    def _at(self, key, a):
        """Her outline at a height's step, a way round."""
        low = key
        while self.round(low) is None and low > key - 40:  # over her head, under her feet: the nearest there is
            low -= 1
        far = self.round(low) or [0.05] * self.spoke
        k = (a % (2 * math.pi)) / (2 * math.pi) * self.spoke
        i, part = int(k) % self.spoke, k - int(k)
        return far[i] * (1 - part) + far[(i + 1) % self.spoke] * part

    def far(self, a, z):
        """How far from her middle her outline lies, a way round at a height."""
        k = z / self.step
        key, part = math.floor(k), k - math.floor(k)
        return self._at(key, a) * (1 - part) + self._at(key + 1, a) * part

    def over(self, a, z):
        """Her outline as cloth lies over it: the widest she is within the table's `lift` of a
        height, so a cloth's rows, which are farther apart than her shoulders and the foot of
        her neck are steep, never cut under her skin between them."""
        return max(self.far(a, z + self.lift * k) for k in (-1, 0, 1))

    def held(self, spot, arm):
        """The weights of the skin nearest a place (`arm`: of an arm's skin; false: of her
        trunk's; none: of whichever is nearest)."""
        return self.weight[self.near[arm].find(spot)[1]]


def mixed(a, b, share):
    """Two points' weights, `share` of the second."""
    out = {bone: weight * (1 - share) for bone, weight in a.items()}
    for bone, weight in b.items():
        out[bone] = out.get(bone, 0.0) + weight * share
    return out


def evened(weights, edges, times):
    """Points' weights evened out along the cloth they are of, so no seam shows where two
    bones' skin meets."""
    beside = [[] for _ in weights]
    for a, b in edges:
        beside[a].append(b)
        beside[b].append(a)
    for _ in range(times):
        fresh = []
        for i, mine in enumerate(weights):
            out = dict(mine)
            for j in beside[i]:
                for bone, weight in weights[j].items():
                    out[bone] = out.get(bone, 0.0) + weight
            fresh.append({bone: weight / (1 + len(beside[i])) for bone, weight in out.items()})
        weights = fresh
    return weights


def grid(count, across, closed):
    """The faces of `count` rows of cloth, `across` points a row."""
    wide = across if closed else across - 1
    return [(j * across + i, j * across + (i + 1) % across, (j + 1) * across + (i + 1) % across, (j + 1) * across + i) for j in range(count - 1) for i in range(wide)]


def ring(body, part):
    """Cloth round her trunk: its points, its faces, its points' weights."""
    top, bottom = (float(cell) for cell in part['z'])
    off = [float(cell) for cell in part['off']]
    bow, swell = float(part['bow'][0]), float(part['swell'][0])
    kind, folds, deep = part['fold'][0], int(part['fold'][1]), float(part['fold'][2])
    gap = [float(cell) for cell in part['gap']] if 'gap' in part else None
    turn = math.radians(float(part['at'][0])) if 'at' in part else 0.0
    dips = [(part[word][0], float(part[word][1]), math.radians(float(part[word][2])), middle)
            for word, middles in (('neck', (0.0,)), ('back', (math.pi,))) if word in part for middle in middles]
    shoulder = [float(cell) for cell in part['shoulder']] if 'shoulder' in part else None
    hang, sway_far, sway = 'hang' in part, number('sway'), float(part['sway'][0])
    columns = folds * PER[kind] or body.column
    across = columns if gap is None else columns + 1
    count = max(2, round((top - bottom) / body.row)) + 1
    start = float(part['from'][0]) if 'from' in part else top
    points, weights, widest = [], [], [0.0] * across
    for j in range(count):
        t = j / (count - 1)
        open_by = 0.0 if gap is None else gap[0] + (gap[1] - gap[0]) * t
        for i in range(across):
            u = i / columns
            a = turn + math.pi + 2 * math.pi * u
            if gap is not None:
                front = max(body.far(turn, top + (bottom - top) * t) + off[0], 0.05)
                half = math.asin(min(open_by / front, 0.95))
                a = turn + half + u * (2 * math.pi - 2 * half)
            edge = top - sum(depth * shape(how, ((a - middle + math.pi) % (2 * math.pi) - math.pi) / wide) for how, depth, wide, middle in dips)
            z = edge + (bottom - edge) * t
            skin = body.over(a, z) if j or hang else body.far(a, z)  # its top edge lies on her
            if hang and j == 0:  # it hangs from the widest she is between where it hangs from and its own top
                height = start
                while height > edge:
                    widest[i] = max(widest[i], body.over(a, height))
                    height -= body.step
            widest[i] = max(widest[i], skin)
            far = (widest[i] if hang else skin) + off[0] + (off[1] - off[0]) * t ** bow + swell * math.sin(math.pi * t)
            if folds:
                wave = (1.0 if i % 2 == 0 else -1.0) if kind == 'pleat' else math.cos(math.pi * i / 2)
                far += deep * (0.3 + 0.7 * t) * wave / 2
            y = body.middle(z)
            points.append(Vector((math.sin(a) * far, y - math.cos(a) * far, z)))
            mine = body.held(Vector((math.sin(a) * skin, y - math.cos(a) * skin, z)), False)
            share = sway * min(max(far - skin, 0.0) / sway_far, 1.0) if j else 0.0
            weights.append(mixed(mine, weights[i], share) if share else mine)
    faces = grid(count, across, gap is None)
    return (points, faces, weights) if shoulder is None else armhole(points, faces, weights, shoulder)


def armhole(points, faces, weights, line):
    """Cloth cut away from her shoulders, both sides alike: outside the straight line from
    (x, z) by her neck down to (x, z) under her arm, as seen from before her. A point the
    cut makes takes the weights of the cloth's own point nearest it."""
    high_x, high_z, low_x, low_z = line
    held = bmesh.new()
    for p in points:
        held.verts.new(p)
    held.verts.ensure_lookup_table()
    for face in faces:
        held.faces.new([held.verts[i] for i in face])
    for side in (1.0, -1.0):
        along = Vector((side * (high_x - low_x), 0.0, high_z - low_z))
        bmesh.ops.bisect_plane(held, geom=held.verts[:] + held.edges[:] + held.faces[:], plane_co=Vector((side * low_x, 0.0, low_z)),
                               plane_no=Vector((side * along.z, 0.0, -side * along.x)).normalized(), clear_outer=True)
    near = KDTree(len(points))
    for index, p in enumerate(points):
        near.insert(p, index)
    near.balance()
    held.verts.index_update()
    out = ([v.co.copy() for v in held.verts], [tuple(v.index for v in face.verts) for face in held.faces], [weights[near.find(v.co)[1]] for v in held.verts])
    held.free()
    return out


def arm(body, part, side):
    """Cloth round an arm, from a share of its length to another (0 her shoulder's joint, 1
    her wrist): its points, its faces, its points' weights."""
    bones = body.rig.data.bones
    joint, elbow, wrist = (bones['DEF-%s.%s' % (name, side)].head_local for name in ('upper_arm', 'forearm', 'hand'))
    upper, fore = (elbow - joint).length, (wrist - elbow).length
    first, last = (float(cell) * (upper + fore) for cell in part['s'])
    off = [float(cell) for cell in part['off']]
    bow, swell = float(part['bow'][0]), float(part['swell'][0])
    kind, folds, deep = part['fold'][0], int(part['fold'][1]), float(part['fold'][2])
    hang, sway_far, sway = 'hang' in part, number('sway'), float(part['sway'][0])
    least, most = (float(cell) for cell in table.one(rows(), 'girth'))
    along = (wrist - joint).normalized()
    up = (Z - along * Z.dot(along)).normalized()
    fore_way = along.cross(up)
    across = folds * PER[kind] or body.column // 2
    count = max(2, round((last - first) / body.row)) + 1
    points, weights, widest, hung = [], [], [0.0] * across, [None] * across
    for j in range(count):
        t = j / (count - 1)
        s = first + (last - first) * t
        spot = joint + (elbow - joint).normalized() * s if s <= upper else elbow + (wrist - elbow).normalized() * (s - upper)
        for i in range(across):
            phi = 2 * math.pi * i / across
            way = up * math.cos(phi) + fore_way * math.sin(phi)
            hit = body.whole.ray_cast(spot + way * LIMB, -way, LIMB)[0]
            skin = min(max((hit - spot).length if hit is not None else least, least), most)
            if s >= 0:  # inside her shoulder a sleeve only tucks under the body's own cloth
                widest[i] = max(widest[i], skin)
            far = (max(widest[i], skin) if hang else skin) + off[0] + (off[1] - off[0]) * t ** bow + swell * math.sin(math.pi * t)
            if folds:
                wave = (1.0 if i % 2 == 0 else -1.0) if kind == 'pleat' else math.cos(math.pi * i / 2)
                far += deep * (0.3 + 0.7 * t) * wave / 2
            points.append(spot + way * far)
            mine = body.held(spot + way * skin, s >= 0)  # inside her shoulder it goes with her trunk
            share = sway * min(max(far - skin, 0.0) / sway_far, 1.0) if hung[i] is not None else 0.0
            weights.append(mixed(mine, hung[i], share) if share else mine)
            if s >= 0 and hung[i] is None:  # what stands clear hangs from the arm at the joint
                hung[i] = mine
    return points, grid(count, across, True), weights


def made(scene, body, name, design, rings, arms, even):
    """A piece as a thing in the scene: its forms' rings and its sleeve's arms, one mesh,
    weighted and bound to her rig, rounded."""
    cut = [ring(body, part) for form in design['form'] for part in rings[form]]
    cut += [arm(body, part, side) for side in ('L', 'R') for part in (arms[design['sleeve']] if design['sleeve'] else ())]
    points, faces, weights = [], [], []
    for at, quads, held in cut:
        faces += [tuple(len(points) + i for i in quad) for quad in quads]
        points += at
        weights += held
    mesh = bpy.data.meshes.new('attire-%s' % name)
    mesh.from_pydata([tuple(p) for p in points], [], faces)
    held = bmesh.new()
    held.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(held, faces=held.faces[:])
    held.to_mesh(mesh)
    held.free()
    mesh.materials.append(None)
    for face in mesh.polygons:
        face.use_smooth = True
    weights = evened(weights, [tuple(edge.vertices) for edge in mesh.edges], even)
    thing = bpy.data.objects.new('attire-%s' % name, mesh)
    scene.collection.objects.link(thing)
    groups = {bone: thing.vertex_groups.new(name=bone) for bone in sorted({bone for mine in weights for bone in mine})}
    for index, mine in enumerate(weights):
        whole = sum(mine.values())
        for bone, weight in mine.items():
            groups[bone].add([index], weight / whole, 'REPLACE')
    thing.modifiers.new('rig', 'ARMATURE').object = body.rig
    smooth = thing.modifiers.new('round', 'SUBSURF')
    smooth.levels = smooth.render_levels = int(number('round'))
    thing['folder'], thing['attire'] = 'clothing', name
    return thing


def build(scene, measured, wanted):
    """The pieces wanted, in the scene, on her (`measured`: her Body). Name to the thing."""
    table_pieces, rings, arms = pieces(), parts('ring'), parts('arm')
    out = {}
    for name in wanted:
        out[name] = made(scene, measured, name, table_pieces[name], rings, arms, int(number('even')))
        print('tailor %-22s %5d points; %s%s' % (name, len(out[name].data.vertices), ' + '.join(table_pieces[name]['form']), ', sleeve %s' % table_pieces[name]['sleeve'] if table_pieces[name]['sleeve'] else ''))
    return out
