"""Bring each face onto its sketch by measure (`data/character/landmark.tsv`): first the head's
pose - how far it is turned, tilted and leaned in the drawing, and its size and place there -
from the landmarks alone; then the face's controls, so the model's landmarks fall where the
drawing has them. Writes `data/character/fit.tsv`: each sketch's pose and the controls found,
which `make` lays over the character's own rows and `overlay` turns the camera by."""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

import contour
import face
import make
import morph
import table


def rotation(yaw, pitch, roll):
    """The head's turn as a matrix: about the up axis, then nodding, then leaning in the
    picture (about the axis the camera looks along)."""
    return Matrix.Rotation(math.radians(roll), 3, 'Y') @ Matrix.Rotation(math.radians(pitch), 3, 'X') @ Matrix.Rotation(math.radians(yaw), 3, 'Z')


def bone_of(name, point):
    """A landmark's bone and end, its right twin where the key ends `.r`."""
    bone, end = point.split(':')
    if name.endswith('.r'):
        bone = bone.replace('.L', '.R')
    return bone + ':' + end


def project(mark, keys, point, pose, seen=None, moved=None, values=None):
    """The landmarks of the model as the drawing would show them: turned, then flat (x, and
    height downward), then sized and moved. A landmark read off a visible mesh is that mesh's
    own points there, each moved by its own weights as the rig moves it."""
    yaw, pitch, roll, scale, x, y = pose
    turn = rotation(yaw, pitch, roll)
    out = []
    for key in keys:
        base = key.removesuffix('.r')
        on = (seen or {}).get(base)
        if on is not None:
            side = on['.r' if key.endswith('.r') else '.l']
            p = sum((shaped_point(co, held, moved, values) for co, held in side), Vector()) / len(side)
        else:
            p = mark[bone_of(key, point[base])]
        p = turn @ p
        out.append((scale * p.x + x, -scale * p.z + y))
    return np.array(out)


def shaped_point(co, held, moved, values):
    """A point of the skin as a character's face puts it: carried by its bones, its outline
    widened, its lip bowed."""
    return morph.bowed(co, morph.widened(carried(co, held, moved or {}), held, values or {}), values or {})


def lip_curves(skin):
    """The model's lip borders at rest, off the modeller's seam loop round the lips: the upper
    border's points and the lower's, each (point, weights)."""
    group = {g.index: g.name.removeprefix('DEF-') for g in skin.vertex_groups if g.name.startswith('DEF-')}
    world = skin.matrix_world
    loop = {v for e in skin.data.edges if e.use_seam for v in e.vertices}
    ring = [(world @ skin.data.vertices[v].co, {group[g.group]: g.weight for g in skin.data.vertices[v].groups if g.group in group and g.weight > 1e-4}) for v in loop]
    line = morph.lip_border(skin)['line']
    return {'upper': [one for one in ring if one[0].z > line + 0.0005], 'lower': [one for one in ring if one[0].z < line - 0.0005]}


def hair_edge(obj, heights):
    """The inner edge of the front strands at rest (the edge nearest the face), at each height on
    each side: the finished strand mesh's point nearest the middle there, in front of the ears;
    each (point, weights)."""
    graph = bpy.context.evaluated_depsgraph_get()
    shown = obj.evaluated_get(graph)
    made = shown.to_mesh()
    group = {g.index: g.name.removeprefix('DEF-') for g in obj.vertex_groups if g.name.startswith('DEF-')}
    every = [(shown.matrix_world @ v.co, {group[g.group]: g.weight for g in v.groups if g.group in group and g.weight > 1e-4}) for v in made.vertices]
    shown.to_mesh_clear()
    out = {'l': [], 'r': []}
    for z in heights:
        for side, sign in (('l', 1), ('r', -1)):
            band = [one for one in every if abs(one[0].z - z) < 0.002 and one[0].x * sign > 0.03 and one[0].y < 0.0]
            if band:
                out[side].append(min(band, key=lambda one: abs(one[0].x)))
    return out


def lid_curves(skin):
    """The model's lid curves at rest, as seen from the front: across each eye, a 1 mm band at a
    time, the skin's edge where it meets the eyeball above the eye's middle (the upper lid) and
    below it (the lower), on the finished surface, the eyeball measured from its own mesh. (The
    skin's open edges lie at the back of the sockets, not at the lids.) Per side ('l' the model's
    left), each (point, weights)."""
    graph = bpy.context.evaluated_depsgraph_get()
    shown = skin.evaluated_get(graph)
    made = shown.to_mesh()
    group = {g.index: g.name.removeprefix('DEF-') for g in skin.vertex_groups if g.name.startswith('DEF-')}
    every = [(shown.matrix_world @ v.co, {group[g.group]: g.weight for g in v.groups if g.group in group and g.weight > 1e-4}) for v in made.vertices]
    shown.to_mesh_clear()
    out = {}
    for side, ball_name in (('l', 'eye_l'), ('r', 'eye_r')):
        ball = bpy.data.objects[ball_name].evaluated_get(graph)
        ball_mesh = ball.to_mesh()
        pts = [ball.matrix_world @ v.co for v in ball_mesh.vertices]
        ball.to_mesh_clear()
        low = Vector([min(p[i] for p in pts) for i in range(3)])
        high = Vector([max(p[i] for p in pts) for i in range(3)])
        c, r = (low + high) / 2, (high.x - low.x) / 2
        near = [one for one in every if abs(one[0].x - c.x) < r * 1.1 and abs(one[0].z - c.z) < r and one[0].y < c.y]
        curves = {'upper': [], 'lower': []}
        steps = int(2 * r * 1.0 / 0.001)
        for k in range(steps + 1):
            x = c.x - r * 1.0 + k * 0.001
            band = [one for one in near if abs(one[0].x - x) < 0.0006]
            over = []
            for co, held in band:
                dx, dz = co.x - c.x, co.z - c.z
                inside = r * r - dx * dx - dz * dz
                if inside <= 0 or co.y < c.y - math.sqrt(inside) + 0.0003:
                    over.append((co, held))
            above = [one for one in over if one[0].z > c.z]
            below = [one for one in over if one[0].z < c.z]
            if above and below:
                curves['upper'].append(min(above, key=lambda one: one[0].z))
                curves['lower'].append(max(below, key=lambda one: one[0].z))
        # Every fourth: the curve's shape, without outweighing every other measure.
        out[side] = {n: run[::4] for n, run in curves.items()}
    return out


def mouth_line(segments, skin):
    """The model's mouth line: the visible fold where the lips meet, from the outline's edges
    between the corners, within 3 mm of the corners' height."""
    lip = morph.lip_border(skin)
    out = []
    for one, two in segments:
        for co, held in (one, two):
            if abs(co.x) < lip['corner'] - 0.002 and abs(co.z - lip['line']) < 0.003:
                out.append((co, held))
    return out


def carried(co, held, moved):
    """A point of a mesh where the moved bones carry it, by its weights (unmoved bones keep it)."""
    total = sum(held.values())
    if not total:
        return co.copy()
    at = Vector()
    for bone, weight in held.items():
        at += (moved[bone] @ co if bone in moved else co) * (weight / total)
    return at


def seen_on(rig, base, point, mesh):
    """For each landmark that names a visible mesh: that mesh's points within 2.5 mm across
    of the landmark's bone, on each side, with their weights - the brow is drawn where the
    brow mesh is, not where its bones lie, and the upper lid's line is the lash line. A mesh
    kept as one half and mirrored lends its points to the other side mirrored."""
    rig.data.pose_position = 'REST'
    out = {}
    for key, named in mesh.items():
        name, _, mode = named.partition(':')
        anchor = base[point[key]]
        thing = bpy.data.objects[name]
        group = {g.index: g.name.removeprefix('DEF-') for g in thing.vertex_groups if g.name.startswith('DEF-')}
        every = [(thing.matrix_world @ v.co, {group[g.group]: g.weight for g in v.groups if g.group in group and g.weight > 1e-4}) for v in thing.data.vertices]
        left = [(co, held) for co, held in every if co.x > 0 and abs(co.x - anchor.x) < 0.0025]
        right = [(co, held) for co, held in every if co.x < 0 and abs(co.x + anchor.x) < 0.0025]
        if mode.startswith('rim'):
            # The lid's edge as seen from the front, on the finished (subdivided) surface: the
            # first skin above the pupil (or below it) that stands in front of the eyeball,
            # the eyeball measured from its own mesh.
            bpy.context.view_layer.update()
            graph = bpy.context.evaluated_depsgraph_get()
            shown = thing.evaluated_get(graph)
            made = shown.to_mesh()
            every = [(shown.matrix_world @ v.co, {group[g.group]: g.weight for g in v.groups if g.group in group and g.weight > 1e-4}) for v in made.vertices]
            shown.to_mesh_clear()
            ball = bpy.data.objects['eye_l'].evaluated_get(graph)
            seen_ball = ball.to_mesh()
            pts = [ball.matrix_world @ v.co for v in seen_ball.vertices]
            ball.to_mesh_clear()
            low = Vector([min(p[i] for p in pts) for i in range(3)])
            high = Vector([max(p[i] for p in pts) for i in range(3)])
            c_left, r = (low + high) / 2, (high.x - low.x) / 2
            left = [(co, held) for co, held in every if co.x > 0 and abs(co.x - anchor.x) < 0.0015]
            right = [(co, held) for co, held in every if co.x < 0 and abs(co.x + anchor.x) < 0.0015]
            def rim(side, mirror):
                c = Vector((-c_left.x, c_left.y, c_left.z)) if mirror else c_left
                above = mode == 'rim-top'
                over = []
                for co, held in side:
                    dz, dx = co.z - c.z, co.x - c.x
                    if (dz > 0) != above or co.y > c.y:
                        continue
                    inside = r * r - dx * dx - dz * dz
                    if inside <= 0 or co.y < c.y - math.sqrt(inside) + 0.0003:
                        over.append((co, held))
                if not over:
                    return over
                edge = (min if above else max)(co.z for co, _ in over)
                return [one for one in over if abs(one[0].z - edge) < 0.0004]
            left, right = rim(left, False), rim(right, True)
        if mode.startswith('seam'):
            # The lip's border as the modeller drew it: the seam loop round the lips (the
            # mesh's only seams), on the cage, each point carried by its own weights.
            loop = {v for e in thing.data.edges if e.use_seam for v in e.vertices}
            ring = [(thing.matrix_world @ thing.data.vertices[v].co, {group[g.group]: g.weight for g in thing.data.vertices[v].groups if g.group in group and g.weight > 1e-4}) for v in loop]
            middle = sum((co.z for co, _ in ring), 0.0) / len(ring)
            centre = [one for one in ring if abs(one[0].x) < 0.002]
            top = [one for one in ring if one[0].z > middle]
            bottom = [one for one in ring if one[0].z < middle]
            match mode:
                case 'seam-peak':
                    pick = lambda side: [max(side, key=lambda one: one[0].z)] if side else side
                    left, right = pick([o for o in top if o[0].x > 0.002]), pick([o for o in top if o[0].x < -0.002])
                case 'seam-dip':
                    left = right = [max((o for o in centre if o[0].z > middle), key=lambda one: one[0].z)]
                case 'seam-bottom':
                    left = right = [min((o for o in centre if o[0].z < middle), key=lambda one: one[0].z)]
                case 'seam-corner':
                    left, right = [max(ring, key=lambda one: one[0].x)], [min(ring, key=lambda one: one[0].x)]
        if mode == 'edge':
            # The face's outline seen from the front at the anchor's height: the skin's widest
            # point there, on the finished surface.
            bpy.context.view_layer.update()
            graph = bpy.context.evaluated_depsgraph_get()
            shown = thing.evaluated_get(graph)
            made = shown.to_mesh()
            band = [(shown.matrix_world @ v.co, {group[g.group]: g.weight for g in v.groups if g.group in group and g.weight > 1e-4}) for v in made.vertices]
            shown.to_mesh_clear()
            # The silhouette seen from the front: every point at that height, the ears left out
            # by their own weights (the drawings show the face's edge, not the ear).
            ear = lambda held: sum(w for b, w in held.items() if b.startswith('ear'))
            band = [one for one in band if abs(one[0].z - anchor.z) < 0.0012 and one[0].y < 0.02 and ear(one[1]) < 0.3]
            left = [one for one in band if one[0].x > 0]
            right = [one for one in band if one[0].x < 0]
            if left:
                far = max(co.x for co, _ in left)
                left = [one for one in left if one[0].x > far - 0.0004]
            if right:
                far = min(co.x for co, _ in right)
                right = [one for one in right if one[0].x < far + 0.0004]
        if mode == 'side':
            # The outermost points of the mesh on each side: a nose's wings as seen from the front.
            left = [(co, held) for co, held in every if co.x > 0]
            right = [(co, held) for co, held in every if co.x < 0]
            if left:
                far = max(co.x for co, _ in left)
                left = [one for one in left if one[0].x > far - 0.0005]
            if right:
                far = min(co.x for co, _ in right)
                right = [one for one in right if one[0].x < far + 0.0005]
        if mode == 'low':
            # The lid's edge is the lash's root, its lowest row there, not the curl above it.
            root = lambda side: [one for one in side if one[0].z <= min(co.z for co, _ in side) + 0.0006] if side else side
            left, right = root(left), root(right)
        if not right:
            swap = lambda bone: bone.replace('.L', '.R')
            right = [(Vector((-co.x, co.y, co.z)), {swap(b): w for b, w in held.items()}) for co, held in left]
        if left:
            out[key] = {'.l': left, '.r': right}
            centre = sum((co for co, _ in left), Vector()) / len(left)
            shift = centre - anchor
            print('%s is read off the %s mesh (%d points): %.1f mm deep, %.1f up from its bone' % (key, name, len(left), shift.y * 1000, shift.z * 1000))
    return out

def axes(key):
    """What a landmark measures: a brow and a lid edge only their height over the eye (their
    place across is where the eye's corner or pupil is, not their own), the face's outline
    only its width; every other landmark both."""
    base = key.removesuffix('.r')
    if base.startswith('brow.') or base in ('eye.top', 'eye.low'):
        return (0.0, 1.0)
    if base.startswith('edge.'):
        return (1.0, 0.0)
    return (1.0, 1.0)


def solve(residual, start, low, high, rounds=60):
    """Least squares by damped Gauss-Newton (Levenberg-Marquardt), numbers kept in bounds."""
    p = np.array(start, float)
    damp = 1e-2
    now = residual(p)
    for _ in range(rounds):
        step = np.maximum(1e-4, np.abs(p) * 1e-4)
        jac = np.stack([(residual(np.clip(p + step * np.eye(len(p))[i], low, high)) - now) / step[i] for i in range(len(p))], axis=1)
        normal = jac.T @ jac
        grad = jac.T @ now
        while True:
            move = -np.linalg.solve(normal + damp * np.diag(np.diag(normal) + 1e-9), grad)
            trial = np.clip(p + move, low, high)
            then = residual(trial)
            if then @ then < now @ now:
                p, now, damp = trial, then, max(damp / 3, 1e-7)
                break
            damp *= 4
            if damp > 1e8:
                return p, now
        if np.abs(move).max() < 1e-6:
            break
    return p, now


def fit():
    source, rig = face.opened()
    people, _, _, _ = make.read()
    rows = table.rows('landmark')
    point = {row[0]: row[1] for row in table.of(rows, 'point')}
    on = {row[0]: row[2] for row in table.of(rows, 'point') if len(row) > 2}
    # A control's bounds, and where it rests (1 for a factor, 0 for a move, else as written).
    free = [(row[0], float(row[1]), float(row[2])) for row in table.of(rows, 'free')]
    resting = {row[0]: float(row[3]) if len(row) > 3 else (1.0 if float(row[1]) > 0 else 0.0) for row in table.of(rows, 'free')}
    skin = bpy.data.objects['skin']
    morph.lip_border(skin)
    lips = lip_curves(skin)
    lids = lid_curves(skin)
    print('lids: %s' % ', '.join('%s %d upper %d lower' % (s_, len(c['upper']), len(c['lower'])) for s_, c in lids.items()))
    base = face.landmark(rig, face.of_face(rig, source['face']))
    offset = seen_on(rig, base, point, on)
    lines = ['# Written by script/character fit from landmark.tsv: each sketch\'s pose and the',
             '# controls that bring the model\'s landmarks onto the drawing. Do not edit; edit the',
             '# landmarks or the bounds and fit again.', '#', '# pose\tcharacter\tyaw\tpitch\troll\tscale\tx\ty',
             '# set\tcharacter\tcontrol\tvalue', '# error\tcharacter\tbefore\tafter (thousandths of the crop, the mean miss)']
    for who in sorted({row[0] for row in table.of(rows, 'at')}):
        person = next(one for one in people if one['key'] == who)
        seen = {key: (float(x), float(y)) for char, key, x, y in table.of(rows, 'at') if char == who and key.removesuffix('.r') in point}
        keys = list(seen)
        target = np.array([seen[k] for k in keys])
        mask = np.array([axes(k) for k in keys])
        apart = abs(seen['pupil'][0] - seen['pupil.r'][0])
        own = dict(person['set'])
        start = [0.0, 0.0, 0.0, apart / 0.0714, 500.0, 500.0]
        lowp = [-35, -25, -20, 500, -100000, -100000]
        highp = [35, 25, 20, 50000, 100000, 100000]

        drawn = {side: sorted((float(y), float(x)) for char, s, y, x in table.of(rows, 'line') if char == who and s == side) for side in ('l', 'r')}
        outline = {'l': [], 'r': []}
        # The lips' three curves as drawn (`curve` rows: upper border, mouth line, lower
        # border; x then y), and the model's own: its borders off the seam loop, its mouth line
        # off the fold seen between the lips (found once the drawing's angle is known).
        curve = {name: sorted((float(x), float(y)) for char, n, x, y in table.of(rows, 'curve') if char == who and n == name) for name in ('upper', 'line', 'lower')}
        model_curve = {'upper': lips['upper'], 'lower': lips['lower'], 'line': []}

        # The front strands' inner edge against the drawn hair line, where the sketch draws one
        # and the character wears the strands.
        hair_drawn = {side: sorted((float(y), float(x)) for char, s_, y, x in table.of(rows, 'hair') if char == who and s_ == side) for side in ('l', 'r')}
        hair_model = hair_edge(bpy.data.objects['strand_front'], [round(1.478 + 0.006 * n, 3) for n in range(21)]) \
            if person['hair'] == 'strand' and any(hair_drawn.values()) else {'l': [], 'r': []}

        hair_on = [0.0]

        def hair_miss(p, values, moved):
            turn = rotation(*p[:3])
            out = []
            for side, run in hair_model.items():
                line = hair_drawn[side]
                for co, held in run:
                    q = turn @ morph.widened(carried(co, held, moved), held, values)
                    u, v = p[3] * q.x + p[4], -p[3] * q.z + p[5]
                    if not line or not (line[0][0] <= v <= line[-1][0]):
                        out.append(0.0)
                        continue
                    out.append(u - float(np.interp(v, [a for a, _ in line], [b for _, b in line])))
            return np.array(out)

        # The lids as drawn (`eyelid` rows: side, upper or lower, x then y), against the skin's
        # own opening round each eye.
        lid_drawn = {(s_, n): sorted((float(x), float(y)) for char, s_2, n2, x, y in table.of(rows, 'eyelid') if char == who and s_2 == s_ and n2 == n)
                     for s_ in ('l', 'r') for n in ('upper', 'lower')}

        def lid_miss(p, values, moved):
            turn = rotation(*p[:3])
            out = []
            for side, curves in lids.items():
                for n, run in curves.items():
                    drawn_ = lid_drawn.get((side, n), [])
                    for co, held in run:
                        q = turn @ shaped_point(co, held, moved, values)
                        u, v = p[3] * q.x + p[4], -p[3] * q.z + p[5]
                        if not drawn_ or not (drawn_[0][0] <= u <= drawn_[-1][0]):
                            out.append(0.0)
                            continue
                        out.append(1.0 * (v - float(np.interp(u, [a for a, _ in drawn_], [b for _, b in drawn_]))))
            return np.array(out)

        def curve_miss(p, values, moved):
            """Each lip curve of the model against the drawn one: each model point's miss in
            height, the drawn curve read where the model's point falls across."""
            turn = rotation(*p[:3])
            out = []
            for name, run in model_curve.items():
                drawn_ = curve[name]
                for co, held in run:
                    q = turn @ shaped_point(co, held, moved, values)
                    u, v = p[3] * q.x + p[4], -p[3] * q.z + p[5]
                    if not drawn_ or not (drawn_[0][0] <= u <= drawn_[-1][0]):
                        out.append(0.0)
                        continue
                    out.append(2.0 * (v - float(np.interp(u, [a for a, _ in drawn_], [b for _, b in drawn_]))))
            return np.array(out)

        def outline_miss(p, values, moved):
            """The model's jaw line against the drawn one, height by height: each point's miss
            across, the drawn line read where the model's point falls."""
            turn = rotation(*p[:3])
            out = []
            for side, run in outline.items():
                line = drawn[side]
                for co, held in run:
                    q = turn @ morph.widened(carried(co, held, moved), held, values)
                    u, v = p[3] * q.x + p[4], -p[3] * q.z + p[5]
                    if not line or not (line[0][0] <= v <= line[-1][0]):
                        out.append(0.0)
                        continue
                    x = float(np.interp(v, [a for a, _ in line], [b for _, b in line]))
                    out.append(u - x)
            return np.array(out)

        def pose_miss(p, values=own):
            moved, mark = morph.shaped(base, values)
            near = ((project(mark, keys, point, p, offset, moved, values) - target) * mask).ravel()
            # The hair is fitted last and alone: it never moves the head or the face.
            return np.concatenate([near, outline_miss(p, values, moved), curve_miss(p, values, moved), lid_miss(p, values, moved), hair_miss(p, values, moved) * hair_on[0]])

        p0 = start[:]
        moved0, mark0 = morph.shaped(base, own)
        anchor = project(mark0, keys, point, [0, 0, 0, 1, 0, 0], offset, moved0)
        p0[3] = apart / abs(anchor[keys.index('pupil')][0] - anchor[keys.index('pupil.r')][0])
        p0[4], p0[5] = (target - anchor * p0[3]).mean(axis=0)
        pose, miss = solve(lambda p: pose_miss(p), p0, lowp, highp)
        # The jaw line seen from the drawing's angle: the skin's visible outline, followed
        # down each side from the cheek, at every 4 mm of height.
        view = rotation(*pose[:3]).inverted() @ Vector((0.0, 1.0, 0.0))
        segments = contour.visible(bpy.data.objects['skin'], view)
        heights = [round(1.516 + 0.004 * n, 3) for n in range(22)]
        found = contour.jaw(segments, heights, 1.572)
        outline['l'] = [(co, held) for _, co, held in found.get(1, [])]
        outline['r'] = [(co, held) for _, co, held in found.get(-1, [])]
        model_curve['line'] = mouth_line(segments, skin)
        print('outline %s: %d edges seen, %d points down the left, %d down the right; lips: %d upper, %d mouth line, %d lower'
              % (who, len(segments), len(outline['l']), len(outline['r']), len(model_curve['upper']), len(model_curve['line']), len(model_curve['lower'])))
        n_near, n_jaw = len(keys) * 2, len(outline['l']) + len(outline['r'])
        n_lip = sum(len(run) for run in model_curve.values())
        n_lid = sum(len(run) for curves in lids.values() for run in curves.values())

        def parts(m):
            """A miss split into its kinds: landmarks, jaw line, lip curves, lid curves, hair edge."""
            cut = [n_near, n_near + n_jaw, n_near + n_jaw + n_lip, n_near + n_jaw + n_lip + n_lid]
            land = np.sqrt((m[:cut[0]].reshape(-1, 2) ** 2).sum(axis=1)).mean()
            mean = lambda a, k=1.0: float(np.abs(a).mean()) / k if len(a) else 0.0
            return land, mean(m[cut[0]:cut[1]]), mean(m[cut[1]:cut[2]], 2.0), mean(m[cut[2]:cut[3]]), mean(m[cut[3]:])

        hair_on[0] = 1.0  # measured from the start, fitted only at the end
        miss = pose_miss(pose)
        hair_on[0] = 0.0
        before, line_before, lip_before, lid_before, hair_before = parts(miss)
        name = [c for c, _, _ in free]
        cstart = [own.get(c, resting[c]) for c, _, _ in free]
        lowc = [a for _, a, _ in free]
        highc = [b for _, _, b in free]
        spread = np.array([b - a for _, a, b in free])
        rest = np.array([resting[c] for c, _, _ in free])
        # A control carried over from an older fit.tsv (make.read() seeds `own` from it) can sit
        # outside a bound since tightened; solve() only clips points it moves to, never its own
        # starting point, so it would otherwise never come back in. Hold it to its bound here.
        cstart = [min(max(v, a), b) for v, (_, a, b) in zip(cstart, free)]

        def whole_miss(q):
            values = {**own, **dict(zip(name, q[6:]))}
            hold = 6.0 * (q[6:] - rest) / spread
            return np.concatenate([pose_miss(q[:6], values), hold])

        # Widths first: the head's pose and the face's widths, every other control held where
        # it is; then everything, from there.
        width = {'face.long'} | {c for c, _, _ in free if c.startswith('width.')}
        held_low = [a if c in width else s for (c, a, _), s in zip(free, cstart)]
        held_high = [b if c in width else s for (c, _, b), s in zip(free, cstart)]
        first, _ = solve(whole_miss, list(pose) + cstart, lowp + held_low, highp + held_high, rounds=60)
        both, _ = solve(whole_miss, list(first), lowp + lowc, highp + highc, rounds=80)
        # Then the hair alone: the head's pose and every face control held where they are.
        hair_on[0] = 1.0
        if any(hair_model.values()):
            is_hair = [c.startswith('hair.') for c in name]
            low_h = list(both[:6]) + [a if h else v for (_, a, _), h, v in zip(free, is_hair, both[6:])]
            high_h = list(both[:6]) + [b if h else v for (_, _, b), h, v in zip(free, is_hair, both[6:])]
            both, _ = solve(whole_miss, list(both), low_h, high_h, rounds=40)
        values = {**own, **dict(zip(name, both[6:]))}
        whole = pose_miss(both[:6], values)
        after_miss = whole[:n_near].reshape(-1, 2)
        after, line_after, lip_after, lid_after, hair_after = parts(whole)
        yaw, pitch, roll, scale, x, y = both[:6]
        lines.append('pose\t%s\t%.2f\t%.2f\t%.2f\t%.2f\t%.2f\t%.2f' % (who, yaw, pitch, roll, scale, x, y))
        for c, v in zip(name, both[6:]):
            lines.append('set\t%s\t%s\t%.3f' % (who, c, v))
        lines.append('error\t%s\t%.1f\t%.1f\t%.1f\t%.1f\t%.1f\t%.1f\t%.1f\t%.1f\t%.1f\t%.1f' % (who, before, after, line_before, line_after, lip_before, lip_after, hair_before, hair_after, lid_before, lid_after))
        worst = sorted(zip(keys, np.sqrt((after_miss ** 2).sum(axis=1))), key=lambda k: -k[1])[:4]
        print('fit %s: turned %.1f, nodding %.1f, leaning %.1f; mean miss %.1f -> %.1f, jaw line %.1f -> %.1f, lip curves %.1f -> %.1f, lid curves %.1f -> %.1f, hair %.1f -> %.1f (of a crop 1000 wide); worst %s'
              % (who, yaw, pitch, roll, before, after, line_before, line_after, lip_before, lip_after, lid_before, lid_after, hair_before, hair_after, ', '.join('%s %.0f' % w for w in worst)))
        print('    ' + ', '.join('%s %.2f' % (c, v) for c, v in zip(name, both[6:])))
    (table.DATA / 'fit.tsv').write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
