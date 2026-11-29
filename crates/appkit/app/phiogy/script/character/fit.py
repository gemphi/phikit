"""Bring each face onto its sketch by measure (`data/character/landmark.tsv`): first the head's
pose - how far it is turned, tilted and leaned in the drawing, and its size and place there -
from the landmarks alone; then the face's controls, so the model's landmarks fall where the
drawing has them. Writes `data/character/fit.tsv`: each sketch's pose and the controls found,
which `make` lays over the character's own rows and `overlay` turns the camera by."""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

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


def project(mark, keys, point, pose, seen=None, moved=None):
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
            p = sum((carried(co, held, moved or {}) for co, held in side), Vector()) / len(side)
        else:
            p = mark[bone_of(key, point[base])]
        p = turn @ p
        out.append((scale * p.x + x, -scale * p.z + y))
    return np.array(out)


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
    free = [(c, float(a), float(b)) for c, a, b in table.of(rows, 'free')]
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

        def pose_miss(p, values=own):
            moved, mark = morph.shaped(base, values)
            return ((project(mark, keys, point, p, offset, moved) - target) * mask).ravel()

        p0 = start[:]
        moved0, mark0 = morph.shaped(base, own)
        anchor = project(mark0, keys, point, [0, 0, 0, 1, 0, 0], offset, moved0)
        p0[3] = apart / abs(anchor[keys.index('pupil')][0] - anchor[keys.index('pupil.r')][0])
        p0[4], p0[5] = (target - anchor * p0[3]).mean(axis=0)
        pose, miss = solve(lambda p: pose_miss(p), p0, lowp, highp)
        before = np.sqrt((miss.reshape(-1, 2) ** 2).sum(axis=1)).mean()
        name = [c for c, _, _ in free]
        cstart = [own.get(c, 1.0 if bound_low > 0 else 0.0) for c, bound_low, _ in free]
        lowc = [a for _, a, _ in free]
        highc = [b for _, _, b in free]
        spread = np.array([b - a for _, a, b in free])
        rest = np.array([1.0 if a > 0 else 0.0 for _, a, _ in free])

        def whole_miss(q):
            values = {**own, **dict(zip(name, q[6:]))}
            hold = 6.0 * (q[6:] - rest) / spread
            return np.concatenate([pose_miss(q[:6], values), hold])

        both, _ = solve(whole_miss, list(pose) + cstart, lowp + lowc, highp + highc, rounds=80)
        values = {**own, **dict(zip(name, both[6:]))}
        after_miss = pose_miss(both[:6], values).reshape(-1, 2)
        after = np.sqrt((after_miss ** 2).sum(axis=1)).mean()
        yaw, pitch, roll, scale, x, y = both[:6]
        lines.append('pose\t%s\t%.2f\t%.2f\t%.2f\t%.2f\t%.2f\t%.2f' % (who, yaw, pitch, roll, scale, x, y))
        for c, v in zip(name, both[6:]):
            lines.append('set\t%s\t%s\t%.3f' % (who, c, v))
        lines.append('error\t%s\t%.1f\t%.1f' % (who, before, after))
        worst = sorted(zip(keys, np.sqrt((after_miss ** 2).sum(axis=1))), key=lambda k: -k[1])[:4]
        print('fit %s: turned %.1f, nodding %.1f, leaning %.1f; mean miss %.1f -> %.1f (of a crop 1000 wide); worst %s'
              % (who, yaw, pitch, roll, before, after, ', '.join('%s %.0f' % w for w in worst)))
        print('    ' + ', '.join('%s %.2f' % (c, v) for c, v in zip(name, both[6:])))
    (table.DATA / 'fit.tsv').write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
