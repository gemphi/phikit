"""Bring each face onto its sketch by measure (`data/character/landmark.tsv`): first the head's
pose - how far it is turned, tilted and leaned in the drawing, and its size and place there -
from the landmarks alone; then the face's controls, so the model's landmarks fall where the
drawing has them. Writes `data/character/fit.tsv`: each sketch's pose and the controls found,
which `make` lays over the character's own rows and `overlay` turns the camera by."""
import math

import bpy
import numpy as np
from mathutils import Matrix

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


def project(mark, keys, point, pose):
    """The landmarks of the model as the drawing would show them: turned, then flat (x, and
    height downward), then sized and moved."""
    yaw, pitch, roll, scale, x, y = pose
    turn = rotation(yaw, pitch, roll)
    out = []
    for key in keys:
        p = turn @ mark[bone_of(key, point[key.removesuffix('.r')])]
        out.append((scale * p.x + x, -scale * p.z + y))
    return np.array(out)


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
    point = dict(table.of(rows, 'point'))
    free = [(c, float(a), float(b)) for c, a, b in table.of(rows, 'free')]
    base = face.landmark(rig, face.of_face(rig, source['face']))
    lines = ['# Written by script/character fit from landmark.tsv: each sketch\'s pose and the',
             '# controls that bring the model\'s landmarks onto the drawing. Do not edit; edit the',
             '# landmarks or the bounds and fit again.', '#', '# pose\tcharacter\tyaw\tpitch\troll\tscale\tx\ty',
             '# set\tcharacter\tcontrol\tvalue', '# error\tcharacter\tbefore\tafter (thousandths of the crop, the mean miss)']
    for who in sorted({row[0] for row in table.of(rows, 'at')}):
        person = next(one for one in people if one['key'] == who)
        seen = {key: (float(x), float(y)) for char, key, x, y in table.of(rows, 'at') if char == who and key.removesuffix('.r') in point}
        keys = list(seen)
        target = np.array([seen[k] for k in keys])
        apart = abs(seen['pupil'][0] - seen['pupil.r'][0])
        own = dict(person['set'])
        start = [0.0, 0.0, 0.0, apart / 0.0714, 500.0, 500.0]
        lowp = [-35, -25, -20, 500, -100000, -100000]
        highp = [35, 25, 20, 50000, 100000, 100000]

        def pose_miss(p, values=own):
            _, mark = morph.shaped(base, values)
            return (project(mark, keys, point, p) - target).ravel()

        p0 = start[:]
        _, mark0 = morph.shaped(base, own)
        anchor = project(mark0, keys, point, [0, 0, 0, 1, 0, 0])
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
