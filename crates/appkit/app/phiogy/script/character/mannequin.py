"""The other way to the same faces: the mannequin's plain head (`data/character/mannequin.tsv`)
with every feature put on it where the sketch has it, from the abstract to the detail, all by
measure. First the head's outline is fitted to the drawn jaw line; then eyes, brows, nose and
lips are made as forms of their own, each drawn point cast back onto the head from the
drawing's angle (the pose the current way's fit found). Each sketch is then shown with both
ways beside it on one grid (the work folder's `compare`)."""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from PIL import Image

import contour
import fit
import morph
import overlay
import picture
import table
import usd

EYE = 1.6315


def setting():
    rows = table.rows('mannequin')
    one = {row[0]: row[1:] for row in rows}
    return {
        'blend': table.place(one['blend'][0]) / one['blend'][1], 'body': one['body'][0],
        'align': [float(v) for v in one['align']], 'skin': one['skin'][0],
        'nose': [float(v) for v in one['nose']], 'lip': [float(v) for v in one['lip']],
        'brow': one['brow'][0], 'lash': one['lash'][0], 'white': one['white'][0], 'pupil': one['pupil'][0],
    }


def ease(a, b, v):
    t = min(1.0, max(0.0, (v - a) / (b - a)))
    return t * t * (3 - 2 * t)


def material(name, colour):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color = (*usd.hexed(colour), 1.0) if isinstance(colour, str) else (*colour, 1.0)
    return m


def aligned(body, crown, chin, front):
    """Set the mannequin's head into the current faces' frame: its crown and chin at those
    heights, its face's front that far forward, its middle on x = 0. The chin is the lowest
    point of the face's middle within 4 cm of its front (the neck is further back)."""
    mesh = body.data
    middle = [v.co for v in mesh.vertices if abs(v.co.x) < 0.004]
    top = max(v.co.z for v in mesh.vertices)
    face = [p for p in middle if p.z > top - 0.3]
    most = min(p.y for p in face if p.z > top - 0.2)
    low = min((p for p in face if p.y < most + 0.04), key=lambda p: p.z)
    s = (crown - chin) / (top - low.z)
    move = Matrix.Translation((0.0, front - most * s, chin - low.z * s)) @ Matrix.Scale(s, 4)
    mesh.transform(move)
    mesh.update()
    print('mannequin: head set by %.3f, crown %.3f, chin %.3f' % (s, crown, chin))


def shaped(p, values):
    """A point of the mannequin's head with the outline's fit on it: the face's length about
    the eyes' height, its width height by height (the same profile as the current way)."""
    h = ease(1.47, 1.50, p.z)
    if not h:
        return p
    z = p.z + h * (p.z - EYE) * (values.get('face.long', 1.0) - 1.0)
    x = p.x * (1.0 + h * (morph.width(z, values) - 1.0))
    return Vector((x, p.y, z))


def head_fit(body, who, pose, rows):
    """Fit the mannequin head's outline to the drawn jaw line and chin: its length and its
    width at the profile's seven heights."""
    turn = fit.rotation(*pose[:3])
    view = turn.inverted() @ Vector((0.0, 1.0, 0.0))
    # The egg head's far side turns its outline further back than a face's: read it all.
    segments = contour.visible(body, view, front=0.03)
    heights = [round(1.516 + 0.004 * n, 3) for n in range(22)]
    found = contour.jaw(segments, heights, 1.572)
    run = {'l': [co for _, co, _ in found.get(1, [])], 'r': [co for _, co, _ in found.get(-1, [])]}
    drawn = {side: sorted((float(y), float(x)) for char, s, y, x in table.of(rows, 'line') if char == who and s == side) for side in ('l', 'r')}
    chin_at = next((float(x), float(y)) for char, key, x, y in table.of(rows, 'at') if char == who and key == 'chin')
    mesh = body.data
    chin = min((v.co for v in mesh.vertices if abs(v.co.x) < 0.004 and v.co.z > 1.45 and v.co.y < -0.06), key=lambda p: p.z)
    keys = ['face.long'] + ['width.%d' % n for n in range(1, 8)]

    def miss(q):
        values = dict(zip(keys, q))
        out = []
        for side, points in run.items():
            line = drawn[side]
            for co in points:
                r = turn @ shaped(co, values)
                u, v = pose[3] * r.x + pose[4], -pose[3] * r.z + pose[5]
                if line and line[0][0] <= v <= line[-1][0]:
                    out.append(u - float(np.interp(v, [a for a, _ in line], [b for _, b in line])))
        r = turn @ shaped(chin, values)
        out.append(2.0 * ((-pose[3] * r.z + pose[5]) - chin_at[1]))
        out.extend(2.0 * (np.array(q) - 1.0))
        return np.array(out)

    start = [1.0] * len(keys)
    before = np.abs(miss(start)[:-len(keys)]).mean()
    best, _ = fit.solve(miss, start, [0.8] + [0.7] * 7, [1.25] + [1.45] * 7, rounds=60)
    values = dict(zip(keys, best))
    after = np.abs(miss(best)[:-len(keys)]).mean()
    with open(table.source()['work'] / 'compare' / 'score.tsv', 'a', encoding='utf-8') as f:
        f.write('%s\t%.1f\t%.1f\n' % (who, before, after))
    print('mannequin %s: outline %d+%d points, miss %.1f -> %.1f; %s' % (who, len(run['l']), len(run['r']), before, after,
                                                                       ', '.join('%s %.2f' % kv for kv in values.items())))
    for v in mesh.vertices:
        v.co = shaped(v.co, values)
    mesh.update()


class Caster:
    """Cast a point of the drawing back onto the head, from the drawing's angle."""

    def __init__(self, body, pose):
        graph = bpy.context.evaluated_depsgraph_get()
        shown = body.evaluated_get(graph)
        made = shown.to_mesh()
        self.tree = BVHTree.FromPolygons([shown.matrix_world @ v.co for v in made.vertices], [list(f.vertices) for f in made.polygons])
        shown.to_mesh_clear()
        self.pose = pose
        self.back = fit.rotation(*pose[:3]).inverted()
        self.mm = pose[3] / 1000.0  # crop units in a millimetre

    def __call__(self, u, v, off=0.0):
        """The head's point under (u, v), pushed `off` mm out along the head's own normal."""
        scale, sx, sy = self.pose[3:6]
        x, z = (u - sx) / scale, (sy - v) / scale
        origin = self.back @ Vector((x, -1.0, z))
        way = self.back @ Vector((0.0, 1.0, 0.0))
        hit = self.tree.ray_cast(origin, way, 3.0)
        if hit[0] is None:
            return None
        return hit[0] + hit[1].normalized() * off / 1000.0, hit[1].normalized()


def solid(name, verts, faces, colour, smooth=True, levels=0):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(p) for p in verts], [], faces)
    mesh.validate()
    mesh.materials.append(material(name, colour))
    mesh.polygons.foreach_set('use_smooth', [smooth] * len(mesh.polygons))
    mesh.update()
    thing = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(thing)
    if levels:
        m = thing.modifiers.new('Subdivision', 'SUBSURF')
        m.levels = m.render_levels = levels
    return thing


def grid(cast, rows_uv, bulge):
    """A sheet over the head: rows of drawn points, each cast back and pushed out by `bulge`
    (mm, per row and column). Returns vertices and quads, or None where a ray missed."""
    verts, at = [], {}
    for i, row in enumerate(rows_uv):
        for j, (u, v) in enumerate(row):
            hit = cast(u, v, bulge[i][j])
            if hit is None:
                return None
            at[i, j] = len(verts)
            verts.append(hit[0])
    faces = [(at[i, j], at[i, j + 1], at[i + 1, j + 1], at[i + 1, j]) for i in range(len(rows_uv) - 1) for j in range(len(rows_uv[0]) - 1)]
    return verts, faces


def curve_of(rows, who, name):
    return sorted((float(x), float(y)) for char, n, x, y in table.of(rows, 'curve') if char == who and n == name)


def through(a, b, c):
    """The parabola y(x) through three points."""
    xs, ys = np.array([a[0], b[0], c[0]]), np.array([a[1], b[1], c[1]])
    k = np.polyfit(xs, ys, 2)
    return lambda x: float(np.polyval(k, x))


def lips(cast, rows, who, person, setting_):
    upper, line, lower = (curve_of(rows, who, n) for n in ('upper', 'line', 'lower'))
    xl, xr = upper[0][0], upper[-1][0]
    at = lambda c, x, fall: float(np.interp(x, [a for a, _ in c], [b for _, b in c])) if c and c[0][0] <= x <= c[-1][0] else fall(x)
    k_ = 25
    xs = [xl + (xr - xl) * t / (k_ - 1) for t in range(k_)]
    uu = [at(upper, x, lambda x: 0.0) for x in xs]
    ll = [at(line, x, lambda x, i=i: uu[i]) for i, x in enumerate(xs)]
    bb = [at(lower, x, lambda x, i=i: ll[i]) for i, x in enumerate(xs)]
    full_u, full_l = setting_['lip']
    edge = [math.sin(math.pi * t / (k_ - 1)) ** 0.6 for t in range(k_)]
    rows_u = [[(x, uu[j] + (ll[j] - uu[j]) * r) for j, x in enumerate(xs)] for r in (0.0, 0.33, 0.66, 1.0)]
    rows_l = [[(x, ll[j] + (bb[j] - ll[j]) * r) for j, x in enumerate(xs)] for r in (0.0, 0.25, 0.5, 0.75, 1.0)]
    mm = cast.mm
    bulge_u = [[full_u * (ll[j] - uu[j]) / mm * edge[j] * math.sin(math.pi / 2 * min(1.0, r / 0.7)) * (1 - 0.3 * max(0.0, (r - 0.7) / 0.3))
                for j in range(k_)] for r in (0.0, 0.33, 0.66, 1.0)]
    bulge_l = [[full_l * (bb[j] - ll[j]) / mm * edge[j] * math.sin(math.pi / 2 * min(1.0, (1 - r) / 0.65)) * (1 - 0.3 * max(0.0, (0.35 - r) / 0.35))
                for j in range(k_)] for r in (0.0, 0.25, 0.5, 0.75, 1.0)]
    colour = person['colour'].get('lip', '#b06a66')
    for name, rows_, bulge in (('B-lip-upper', rows_u, bulge_u), ('B-lip-lower', rows_l, bulge_l)):
        made = grid(cast, rows_, [[b + 0.15 for b in row] for row in bulge])
        if made:
            solid(name, made[0], made[1], colour, levels=1)


def eyes(cast, seen, person, setting_):
    mm = cast.mm
    iris = person['colour'].get('iris', '#2fb250')
    for side in ('', '.r'):
        get = lambda key: seen.get(key + side)
        p_in, p_out, p_top, p_low, pupil = get('eye.in'), get('eye.out'), get('eye.top'), get('eye.low'), get('pupil')
        if None in (p_in, p_out, p_top, p_low, pupil):
            continue
        up = through(p_in, p_top, p_out)
        down = through(p_in, p_low, p_out)
        n = 17
        xs = [p_in[0] + (p_out[0] - p_in[0]) * t / (n - 1) for t in range(n)]
        ring = [(x, up(x)) for x in xs] + [(x, down(x)) for x in reversed(xs[1:-1])]
        centre = cast(pupil[0], (up(pupil[0]) + down(pupil[0])) / 2, 0.25)
        rim = [cast(u, v, 0.25) for u, v in ring]
        if centre is None or None in rim:
            continue
        verts = [centre[0]] + [r[0] for r in rim]
        faces = [(0, i + 1, (i + 1) % len(rim) + 1) for i in range(len(rim))]
        solid('B-eye-white' + side, verts, faces, setting_['white'])
        width_ = abs(p_out[0] - p_in[0])
        r_iris = 0.24 * width_
        for name, radius, off, colour in (('B-iris', r_iris, 0.45, iris), ('B-pupil', 0.42 * r_iris, 0.55, setting_['pupil'])):
            circle = []
            for a in range(24):
                u = pupil[0] + radius * math.cos(2 * math.pi * a / 24)
                v = pupil[1] + radius * math.sin(2 * math.pi * a / 24)
                u = min(max(u, min(p_in[0], p_out[0])), max(p_in[0], p_out[0]))
                v = min(max(v, up(u) + 0.3), down(u) - 0.3)
                circle.append(cast(u, v, off))
            middle = cast(pupil[0], pupil[1], off)
            if middle is None or None in circle:
                continue
            solid(name + side, [middle[0]] + [c[0] for c in circle], [(0, i + 1, (i + 1) % 24 + 1) for i in range(24)], colour)
        # The upper lid's line: thin at the inner corner, fuller toward the outer, a small wing.
        outward = 1.0 if p_out[0] > p_in[0] else -1.0
        line_ = [(x, up(x)) for x in xs] + [(p_out[0] + outward * 0.06 * width_, p_out[1] - 0.05 * width_)]
        thick = [(0.5 + 1.0 * t / (len(line_) - 1)) * mm for t in range(len(line_))]
        made = grid(cast, [[(u, v - t) for (u, v), t in zip(line_, thick)], [(u, v + 0.15 * mm) for u, v in line_]],
                    [[0.7] * len(line_), [0.7] * len(line_)])
        if made:
            solid('B-lash' + side, made[0], made[1], setting_['lash'])


def brows(cast, seen, setting_):
    mm = cast.mm
    for side in ('', '.r'):
        p_in, p_mid, p_out = (seen.get(k + side) for k in ('brow.in', 'brow.mid', 'brow.out'))
        if None in (p_in, p_mid, p_out):
            continue
        y = through(p_in, p_mid, p_out)
        n = 15
        xs = [p_in[0] + (p_out[0] - p_in[0]) * t / (n - 1) for t in range(n)]
        thick = [(3.2 - 2.0 * t / (n - 1)) * mm for t in range(n)]
        made = grid(cast, [[(x, y(x) - t / 2) for x, t in zip(xs, thick)], [(x, y(x) + t / 2) for x, t in zip(xs, thick)]],
                    [[0.5] * n, [0.5] * n])
        if made:
            solid('B-brow' + side, made[0], made[1], setting_['brow'])


def nose(cast, seen, rows, who, setting_):
    tip_out, wing_out, base_out, bridge_out = setting_['nose']
    tip, wing_l, wing_r = seen.get('nose.tip'), seen.get('nose.wing'), seen.get('nose.wing.r')
    eye_in, eye_in_r = seen.get('eye.in'), seen.get('eye.in.r')
    dip = curve_of(rows, who, 'upper')
    if None in (tip, wing_l, wing_r, eye_in, eye_in_r) or not dip:
        return
    mouth_top = min(y for _, y in dip[len(dip) // 3: 2 * len(dip) // 3])
    bridge = ((eye_in[0] + eye_in_r[0]) / 2, (eye_in[1] + eye_in_r[1]) / 2 - 0.1 * abs(eye_in[0] - eye_in_r[0]))
    base = (tip[0], tip[1] + 0.35 * (mouth_top - tip[1]))
    half = abs(wing_l[0] - wing_r[0]) / 2
    places = {
        'B': (bridge, bridge_out), 'T': (tip, tip_out), 'WL': (wing_l, wing_out), 'WR': (wing_r, wing_out), 'S': (base, base_out),
        'BL': ((bridge[0] + 0.30 * half * (1 if wing_l[0] > wing_r[0] else -1), bridge[1]), 0.0),
        'BR': ((bridge[0] - 0.30 * half * (1 if wing_l[0] > wing_r[0] else -1), bridge[1]), 0.0),
        'CL': ((wing_l[0] + 0.20 * half * (1 if wing_l[0] > wing_r[0] else -1), wing_l[1]), 0.0),
        'CR': ((wing_r[0] - 0.20 * half * (1 if wing_l[0] > wing_r[0] else -1), wing_r[1]), 0.0),
    }
    at, verts = {}, []
    for key, ((u, v), off) in places.items():
        hit = cast(u, v, off)
        if hit is None:
            return
        at[key] = len(verts)
        verts.append(hit[0])
    f = lambda *k: tuple(at[x] for x in k)
    faces = [f('B', 'WR', 'T'), f('B', 'T', 'WL'), f('T', 'WR', 'S'), f('T', 'S', 'WL'),
             f('BR', 'WR', 'B'), f('BL', 'B', 'WL'), f('BR', 'CR', 'WR'), f('BL', 'WL', 'CL'),
             f('CR', 'S', 'WR'), f('CL', 'WL', 'S')]
    solid('B-nose', verts, faces, setting_['skin'], levels=2)


def mannequin():
    import make
    s = setting()
    rows = table.rows('landmark')
    fitted = table.rows('fit')
    poses = {row[0]: [float(v) for v in row[1:]] for row in table.of(fitted, 'pose')}
    people, _, _, _ = make.read()
    work = table.source()['work']
    out = work / 'compare'
    out.mkdir(parents=True, exist_ok=True)
    (out / 'score.tsv').unlink(missing_ok=True)
    for key, view, yaw, where, name, left, top, right, bottom, ax, ay, bx, by in table.of(table.rows('sketch'), 'sketch'):
        pose = poses.get(key)
        if view != 'front' or pose is None:
            continue
        person = next(one for one in people if one['key'] == key)
        bpy.ops.wm.open_mainfile(filepath=str(s['blend']), load_ui=False)
        scene = bpy.context.scene
        body = bpy.data.objects[s['body']]
        for m in list(body.modifiers):
            body.modifiers.remove(m)
        for o in scene.objects:
            o.hide_render = o is not body
        body.data.materials.clear()
        body.data.materials.append(material('B-skin', s['skin']))
        for f in body.data.polygons:
            f.material_index = 0
        aligned(body, *s['align'])
        bpy.context.view_layer.update()
        head_fit(body, key, pose, rows)
        bpy.context.view_layer.update()
        cast = Caster(body, pose)
        seen = {k: (float(x), float(y)) for char, k, x, y in table.of(rows, 'at') if char == key}
        eyes(cast, seen, person, s)
        brows(cast, seen, s)
        nose(cast, seen, rows, key, s)
        lips(cast, rows, key, person, s)
        # The same camera as the current way's overlay, so the two stand on one grid.
        eye = picture.camera(scene)
        scene.render.resolution_x = scene.render.resolution_y = overlay.SIDE
        scene.display.shading.color_type = 'MATERIAL'
        centre = Vector(picture.CENTRE)
        turn = fit.rotation(*pose[:3])
        back = turn.inverted()
        front = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))
        eye.matrix_world = Matrix.Translation(centre + back @ Vector((0, -10, 0))) @ (back @ front).to_4x4()
        b_path = out / ('%s-B-render.png' % key)
        scene.render.filepath = str(b_path)
        bpy.ops.render.render(write_still=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(out / ('%s-B.blend' % key)), compress=True)
        # The sheet: the current way (A), the mannequin way (B), the sketch; each over it.
        side = overlay.SIDE
        a_render = Image.open(work / 'overlay' / ('%s-front-render.png' % key)).convert('RGB')
        b_render = Image.open(b_path).convert('RGB')
        whole = Image.open(table.place(where) / name).convert('RGB')
        box = (int(float(left) * whole.width), int(float(top) * whole.height), int(float(right) * whole.width), int(float(bottom) * whole.height))
        piece = whole.crop(box)
        piece = piece.resize((1000, round(piece.height * 1000 / piece.width)), Image.LANCZOS)
        scale, sx, sy = pose[3:6]
        hc = turn @ centre
        k = side / picture.WIDE
        a = k / scale
        bx_, by_ = side / 2 - k * (sx / scale + hc.x), side / 2 + k * (-sy / scale + hc.z)
        sketch = piece.transform((side, side), Image.AFFINE, (1 / a, 0, -bx_ / a, 0, 1 / a, -by_ / a), resample=Image.BICUBIC, fillcolor=(255, 255, 255))
        page = Image.new('RGB', (3 * side + 40, 2 * side + 20), (18, 18, 20))
        page.paste(overlay.ruled(a_render), (0, 0))
        page.paste(overlay.ruled(b_render), (side + 20, 0))
        page.paste(overlay.ruled(sketch), (2 * side + 40, 0))
        page.paste(overlay.ruled(Image.blend(a_render, sketch, 0.55)), (0, side + 20))
        page.paste(overlay.ruled(Image.blend(b_render, sketch, 0.55)), (side + 20, side + 20))
        page.paste(overlay.ruled(Image.blend(a_render, b_render, 0.5)), (2 * side + 40, side + 20))
        page.save(out / ('%s.png' % key))
        print('compare: %s' % (out / ('%s.png' % key)))
