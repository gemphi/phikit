"""The Acro worlds (data/character/pal-world.tsv; the client's pictures of 4-5 Dec - soft
layered hills in green, violet, blue and pink under a two-colour sky, the look only): 32
grounds for the show to stand on. Each is a mesh whose height is the sum of its table's parts
(rolling swells, mountain ranges, crater rings, flat-topped hills, dunes, a valley, pointed
peaks, and ridges or valleys run along a Phi letter's outline), flattened to a stage at its
middle, with water where it has a level. It is coloured point by point as the pictures are: in
shade or in the sun by how it faces the light, and given over to the sky's colour the further
off it lies, so its ranges stand behind one another in layers.

Each world is pictured twice into the work folder's pal/world/<key>: from its stage (beauty.png)
and from above (map.png); and a sheet of each (beauty.jpg, map.jpg) of all of them.

    python -I pal_world.py [key ...]     every world, or those named
    import pal_world; pal_world.ground(scene, key)   a world under a scene of another's

The designer's and the other sessions' files are only read."""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector, kdtree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pal
import table

TAU = 2 * math.pi
STEP = 2.0  # metres: how closely a letter's outline is sampled


def told():
    """The table: the shared rows (sun, view, map, grid) and each world with its parts."""
    rows = table.rows('pal-world')
    sun = [float(cell) for cell in table.one(rows, 'sun')]
    plan = {'sun': Vector(sun[:3]).normalized(), 'contrast': sun[3],
            'view': [float(cell) for cell in table.one(rows, 'view')],
            'map': [float(cell) for cell in table.one(rows, 'map')],
            'grid': [float(cell) for cell in table.one(rows, 'grid')]}
    worlds = {}
    for key, title, season, top, foot, shade, sun, haze, flat in table.of(rows, 'world'):
        worlds[key] = {'key': key, 'title': title, 'season': season, 'sky': (top, foot), 'ground': (shade, sun),
                       'haze': float(haze), 'flat': float(flat), 'part': [], 'water': None, 'tint': []}
    for kind in ('swell', 'range', 'ring', 'mesa', 'ripple', 'valley', 'peak', 'course'):
        for key, *cells in table.of(rows, kind):
            worlds[key]['part'].append((kind, [cell if kind == 'course' and k == 0 else float(cell) for k, cell in enumerate(cells)]))
    for key, level, colour, *disc in table.of(rows, 'water'):
        worlds[key]['water'] = (float(level), colour, tuple(float(cell) for cell in disc) or None)
    for key, low, high, colour in table.of(rows, 'tint'):
        worlds[key]['tint'].append((float(low), float(high), colour))
    plan['world'] = worlds
    return plan


def runs(shape):
    """A Phi letter's closed runs (pal-glyph.tsv): its outline and its counters, each x,z points."""
    found = [[tuple(float(n) for n in pair.split(',')) for pair in points.split()] for key, points in table.of(table.rows('pal-glyph'), 'run') if key == shape]
    if not found:
        raise SystemExit('pal_world: no letter %s in pal-glyph.tsv' % shape)
    return found


def letter(shape, x, y, size, turn):
    """A Phi letter's outline laid flat on the ground (pal-glyph.tsv): its middle at x y, so
    tall, turned so far - a tree of points along it, STEP apart."""
    runs_ = runs(shape)
    every = [p for run in runs_ for p in run]
    mx, mz = (min(p[0] for p in every) + max(p[0] for p in every)) / 2, (min(p[1] for p in every) + max(p[1] for p in every)) / 2
    tall = max(p[1] for p in every) - min(p[1] for p in every)
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))

    def laid(p):
        u, v = (p[0] - mx) / tall * size, (p[1] - mz) / tall * size
        return Vector((x + u * c - v * s, y + u * s + v * c, 0.0))
    found = []
    for run in runs_:
        ring = [laid(p) for p in run]
        for a, b in zip(ring, ring[1:] + ring[:1]):
            many = max(1, int((b - a).length / STEP))
            found += [a.lerp(b, k / many) for k in range(many)]
    tree = kdtree.KDTree(len(found))
    for k, p in enumerate(found):
        tree.insert(p, k)
    tree.balance()
    return tree


def jitter(i, j, salt):
    """A steady random share for a cell of a pattern (the same every run)."""
    n = math.sin(i * 127.1 + j * 311.7 + salt * 74.7) * 43758.5453
    return n - math.floor(n)


def stage_of(world):
    """How high the world's stage stands: on the ground, or over its water."""
    return max(0.0, world['water'][0] + 0.5) if world['water'] else 0.0


def shaped(world, back):
    """The world's height at a point (x along the stage's front, y away from it): its parts
    summed, flattened to the stage at its middle and along the way to the eye behind it (so far
    back), so no hill stands between the eye and the show."""
    trees = {k: letter(cells[0], *cells[1:4], cells[6] if len(cells) > 6 else 0.0) for k, (kind, cells) in enumerate(world['part']) if kind == 'course'}
    stage = stage_of(world)

    def height(x, y):
        z = 0.0
        for k, (kind, m) in enumerate(world['part']):
            match kind:
                case 'swell':
                    a, lx, ly, ph = m
                    z += a * (0.5 + 0.5 * math.sin(TAU * x / lx + ph) * math.cos(TAU * y / ly + 0.7 * ph))
                case 'range':
                    off, high, deep, wave = m
                    z += high * math.exp(-((y - off) / deep) ** 2) * (1 - wave * 0.5 + wave * 0.5 * math.sin(x / deep * 2.1 + off))
                case 'ring':
                    cx, cy, radius, wide, high = m
                    z += high * math.exp(-((math.hypot(x - cx, y - cy) - radius) / wide) ** 2)
                case 'mesa':
                    cx, cy, radius, high, steep = m
                    z += high / (1 + (math.hypot(x - cx, y - cy) / radius) ** steep)
                case 'ripple':
                    a, length, way = m
                    t = math.radians(way)
                    z += a * (0.5 + 0.5 * math.sin(TAU * (x * math.cos(t) + y * math.sin(t)) / length)) ** 1.5
                case 'valley':
                    high, floor = m
                    z += high * min(max((abs(x) - floor / 2) / 300.0, 0.0), 1.0) ** 1.3
                case 'peak':
                    high, apart, sharp = m
                    i, j = math.floor(x / apart), math.floor(y / apart)
                    best = 0.0
                    for di in (-1, 0, 1):
                        for dj in (-1, 0, 1):
                            ci, cj = i + di, j + dj
                            px, py = (ci + jitter(ci, cj, 1)) * apart, (cj + jitter(ci, cj, 2)) * apart
                            reach = 1 - math.hypot(x - px, y - py) / (apart * 0.7)
                            if reach > 0:
                                best = max(best, (0.5 + 0.5 * jitter(ci, cj, 3)) * reach ** sharp)
                    z += high * best
                case 'course':
                    _, _, _, _, high, wide, *_ = m
                    z += high * math.exp(-(trees[k].find((x, y, 0.0))[2] / wide) ** 2)
        apart = math.hypot(x, max(y, 0.0, -back - y))  # from the line between the stage and the eye
        lift = min(max((apart - world['flat']) / world['flat'], 0.0), 1.0)
        lift = lift * lift * (3 - 2 * lift)
        return stage + (z - stage) * lift
    return height


def linear(hexcolour):
    from PIL import ImageColor
    return tuple(((c / 255) / 12.92 if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4) for c in ImageColor.getrgb(hexcolour))


def mixed(a, b, share):
    return tuple(p + (q - p) * share for p, q in zip(a, b))


def meshed(scene, name, points, across, colours, disc=None):
    """A grid of points (rows of `across`) made a mesh, each point coloured; with a disc (x y
    radius), only what lies inside it."""
    faces = [(r * across + c, r * across + c + 1, (r + 1) * across + c + 1, (r + 1) * across + c)
             for r in range(len(points) // across - 1) for c in range(across - 1)]
    if disc:
        faces = [face for face in faces if all(math.hypot(points[k].x - disc[0], points[k].y - disc[1]) < disc[2] for k in face)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    paint = mesh.color_attributes.new('colour', 'FLOAT_COLOR', 'POINT')
    paint.data.foreach_set('color', [v for colour in colours for v in (*colour, 1.0)])
    mesh.color_attributes.active_color = paint
    thing = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(thing)
    return thing


def coloured(world, plan, points, heights_at, eye):
    """Each point's colour: in shade or in the sun by how it faces the light (its neighbours give
    its slope), its own tint between heights, and given over to the sky's foot colour the
    further it lies from the eye (none: a map, seen from nowhere)."""
    shade, sun = (linear(c) for c in world['ground'])
    tints = [(low, high, linear(c)) for low, high, c in world['tint']]
    foot = linear(world['sky'][1])
    out = []
    for p, (dx, dy) in zip(points, heights_at):
        normal = Vector((-dx, -dy, 1.0)).normalized()
        lit = min(max(0.5 + plan['contrast'] * (normal.dot(plan['sun']) - plan['sun'].z), 0.0), 1.0)  # level ground half lit; slopes to and from the sun the light and the dark of it
        colour = mixed(shade, sun, lit)
        for low, high, tint in tints:
            if low <= p.z <= high:
                colour = mixed(tint, sun, lit * 0.25)
        if eye is not None:
            colour = mixed(colour, foot, 1 - 0.5 ** ((p - eye).length / world['haze']))
        out.append(colour)
    return out


def sloped(grid, across):
    """Each point's slope (rise over run across and along) from its neighbours in the grid."""
    down = len(grid) // across
    out = []
    for r in range(down):
        for c in range(across):
            a, b = grid[r * across + max(c - 1, 0)], grid[r * across + min(c + 1, across - 1)]
            d, e = grid[max(r - 1, 0) * across + c], grid[min(r + 1, down - 1) * across + c]
            out.append(((b.z - a.z) / max(b.x - a.x, 1e-6), (e.z - d.z) / max(e.y - d.y, 1e-6)))
    return out


def ground(scene, key, plan=None, eye=None):
    """The world's ground (and its water) made in a scene: the view's fan of points, finer near
    the stage. Returns what was made."""
    plan = plan or told()
    world = plan['world'][key]
    height = shaped(world, plan['view'][0])
    across, along, near, far, reach = plan['grid']
    across, along = int(across), int(along)
    back = plan['view'][0]
    eye = eye if eye is not None else Vector((0.0, -back, plan['view'][1]))
    spread = math.tan(math.atan(18.0 / plan['view'][4])) * 2 * far  # the eye's half-width of view at a metre (a 36 mm frame), widened so much
    points = []
    for r in range(along):
        v = (r / (along - 1)) ** 1.7
        y = -back - 30 + reach * v
        wide = near + (y + back) * spread  # as wide as the eye sees there, and more
        points += [Vector((x, y, height(x, y))) for x in ((c / (across - 1) - 0.5) * wide for c in range(across))]
    made = [meshed(scene, 'world-%s' % key, points, across, coloured(world, plan, points, sloped(points, across), eye))]
    if world['water']:
        level, colour, disc = world['water']
        flat = [Vector((p.x, p.y, level)) for p in points]
        made.append(meshed(scene, 'world-%s-water' % key, flat, across, [mixed(linear(colour), linear(world['sky'][1]), 1 - 0.5 ** ((p - eye).length / world['haze'])) for p in flat], disc))
    return made


def mapped(scene, key, plan):
    """The world seen from above: a square of it round the stage, in its own colours, no air."""
    world = plan['world'][key]
    height = shaped(world, plan['view'][0])
    reach, across, _ = plan['map']
    across = int(across)
    middle = Vector((0.0, reach * 0.6, 0.0))
    points = [Vector((middle.x + (c / (across - 1) - 0.5) * 2 * reach, middle.y + (r / (across - 1) - 0.5) * 2 * reach, 0.0)) for r in range(across) for c in range(across)]
    for p in points:
        p.z = height(p.x, p.y)
    made = [meshed(scene, 'map-%s' % key, points, across, coloured(world, plan, points, sloped(points, across), None))]
    if world['water']:
        level, colour, disc = world['water']
        made.append(meshed(scene, 'map-%s-water' % key, [Vector((p.x, p.y, level)) for p in points], across, [linear(colour)] * len(points), disc))
    return made, middle


def lit(scene):
    """Drawn as coloured: no light of the renderer's own, the points' colours as they are."""
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light = 'FLAT'
    scene.display.shading.color_type = 'VERTEX'
    scene.view_settings.view_transform = 'Standard'
    scene.render.film_transparent = True


def run(*only):
    import pal_rear
    from PIL import Image, ImageDraw
    plan = told()
    scene = bpy.context.scene
    for thing in list(scene.objects):
        bpy.data.objects.remove(thing)
    lit(scene)
    back, high, look, look_high, lens, w, h = plan['view']
    eye_data = bpy.data.cameras.new('world-eye')
    eye = bpy.data.objects.new('world-eye', eye_data)
    scene.collection.objects.link(eye)
    scene.camera = eye
    out = pal.folder() / 'world'
    done = []
    for key, world in plan['world'].items():
        if only and key not in only:
            continue
        folder = out / key
        folder.mkdir(parents=True, exist_ok=True)
        made = ground(scene, key, plan)
        eye_data.type, eye_data.lens, eye_data.clip_end = 'PERSP', lens, 10000.0
        eye.location = (0.0, -back, high)
        eye.rotation_euler = (Vector((0.0, look, look_high)) - eye.location).to_track_quat('-Z', 'Y').to_euler()
        scene.render.resolution_x, scene.render.resolution_y = int(w), int(h)
        scene.render.filepath = str(folder / 'beauty.png')
        bpy.ops.render.render(write_still=True)
        pal_rear.skied(folder / 'beauty.png', world['sky'])
        for thing in made:
            bpy.data.objects.remove(thing)
        made, middle = mapped(scene, key, plan)
        side = int(plan['map'][2])
        eye_data.type, eye_data.ortho_scale = 'ORTHO', plan['map'][0] * 2
        eye.location, eye.rotation_euler = (middle.x, middle.y, 2000.0), (0.0, 0.0, 0.0)
        scene.render.resolution_x = scene.render.resolution_y = side
        scene.render.filepath = str(folder / 'map.png')
        bpy.ops.render.render(write_still=True)
        for thing in made:
            bpy.data.objects.remove(thing)
        shot = Image.open(folder / 'map.png').convert('RGB')
        pen = ImageDraw.Draw(shot)
        sx, sy = side / 2 - middle.x / (2 * plan['map'][0]) * side, side / 2 + middle.y / (2 * plan['map'][0]) * side  # the stage, where the show stands
        pen.ellipse((sx - 9, sy - 9, sx + 9, sy + 9), outline=(255, 255, 255), width=3)
        pen.text((16, 14), world['title'], fill=(255, 255, 255))
        shot.save(folder / 'map.png')
        done.append(world)
        print('world: %s - %s' % (key, world['title']), flush=True)
    for kind, size in (('beauty', (400, 225)), ('map', (300, 300))):
        tw, th = size
        page = Image.new('RGB', (tw * 4, (th + 28) * ((len(done) + 3) // 4)), (236, 232, 226))
        pen = ImageDraw.Draw(page)
        for k, world in enumerate(done):
            x, y = (k % 4) * tw, (k // 4) * (th + 28)
            page.paste(Image.open(out / world['key'] / ('%s.png' % kind)).convert('RGB').resize(size), (x, y))
            pen.text((x + 6, y + th + 7), '%d %s' % (k + 1, world['title']), fill=(50, 50, 60))
        page.save(out / ('%s.jpg' % kind), quality=90)
    print('world: sheets %s' % out, flush=True)


if __name__ == '__main__':
    run(*sys.argv[1:])
