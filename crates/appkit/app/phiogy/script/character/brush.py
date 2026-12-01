"""Make-up painted as a character artist paints it in Blender's Texture Paint: soft brushes on an
image laid on the skin's UV map, a look at a time - smoky shadow blended up and out from the lash
line, a winged liner, a smudge under the lower lashes, lips filled to the modeller's border with
a deeper liner, blush on the apples, contour under the cheekbones, highlight on the high points.
Every stroke is placed by measure from the face's own features (the lid edge where the skin
meets the eyeball, the lips' seam loop, the cheekbone bones), never by hand, and the result is a
real texture per character (`data/character/brush.tsv` the brushes, `look` rows the colours).

The painting happens on the finished (subdivided) skin, so the strokes are smooth, and the
picture is the skin's base colour with every layer laid over it in order, as layers are in a
paint program."""
import heapq
import math

import bpy
import numpy as np

import table
import usd

SIZE = 2048


def setting(who=None):
    """The brushes (`brush.tsv`): per layer its numbers, with a character's own as measured
    off its drawing (`paint.tsv`, written by `look`) laid over them."""
    out = {}
    for layer, name, value in table.of(table.rows('brush'), 'brush'):
        out.setdefault(layer, {})[name] = float(value)
    if who and (table.DATA / 'paint.tsv').exists():
        for char, layer, name, value in table.of(table.rows('paint'), 'paint'):
            if char == who:
                out.setdefault(layer, {})[name] = float(value)
    out['liner']['thick'] = max(out['liner']['thick'], 0.4)
    return out


def measured_colour(who):
    """A character's colours as measured off its drawing (`paint.tsv` colour rows)."""
    if not (table.DATA / 'paint.tsv').exists():
        return {}
    return {look: c for char, look, c in table.of(table.rows('paint'), 'colour') if char == who}


def ramp(a, b, v):
    """smooth over an array: 0 at a, 1 at b, a soft S between."""
    t = np.clip((np.asarray(v, float) - a) / (b - a), 0.0, 1.0) if b != a else (np.asarray(v) >= b).astype(float)
    return t * t * (3 - 2 * t)


def smooth(a, b, v):
    """0 at a, 1 at b, a soft S between (Hermite), either way round."""
    if a == b:
        return float(v >= b)
    t = min(1.0, max(0.0, (v - a) / (b - a)))
    return t * t * (3 - 2 * t)


def finished(skin):
    """The skin as rendered: points, triangles, their UVs, and which triangles are the lips."""
    graph = bpy.context.evaluated_depsgraph_get()
    shown = skin.evaluated_get(graph)
    mesh = shown.to_mesh()
    mesh.calc_loop_triangles()
    world = shown.matrix_world
    point = np.array([tuple(world @ v.co) for v in mesh.vertices])
    tri = np.array([t.vertices[:] for t in mesh.loop_triangles])
    uv_layer = mesh.uv_layers.active.data
    uv = np.array([[tuple(uv_layer[l].uv) for l in t.loops] for t in mesh.loop_triangles])
    names = [s.material.name if s.material else '' for s in skin.material_slots]
    lip = np.array([names[t.material_index] == 'Make-up lip' if t.material_index < len(names) else False for t in mesh.loop_triangles])
    edges = {}
    for t in tri:
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            edges[(min(a, b), max(a, b))] = 1
    shown.to_mesh_clear()
    return point, tri, uv, lip, list(edges)


def walk(point, edges, seeds, limit):
    """How far along the skin every point is from the nearest seed (mm), up to `limit`."""
    near = [[] for _ in range(len(point))]
    for a, b in edges:
        d = float(np.linalg.norm(point[a] - point[b])) * 1000
        near[a].append((b, d))
        near[b].append((a, d))
    far = np.full(len(point), math.inf)
    queue = [(0.0, s) for s in seeds]
    for s in seeds:
        far[s] = 0.0
    heapq.heapify(queue)
    while queue:
        d, v = heapq.heappop(queue)
        if d > far[v] or d > limit:
            continue
        for w, step in near[v]:
            if d + step < far[w]:
                far[w] = d + step
                heapq.heappush(queue, (far[w], w))
    return far


def eye_frame(name):
    """An eyeball's centre and radius, as rendered."""
    graph = bpy.context.evaluated_depsgraph_get()
    ball = bpy.data.objects[name].evaluated_get(graph)
    made = ball.to_mesh()
    pts = np.array([tuple(ball.matrix_world @ v.co) for v in made.vertices])
    ball.to_mesh_clear()
    low, high = pts.min(axis=0), pts.max(axis=0)
    return (low + high) / 2, (high[0] - low[0]) / 2, pts


def lid_edge(point, ball):
    """The skin's points on the lid edge: within 1.2 mm of the eyeball, in front of its middle."""
    centre, radius, _ = ball
    d = np.linalg.norm(point - centre, axis=1)
    front = point[:, 1] < centre[1] - 0.25 * radius
    return np.where(front & (np.abs(d - radius) < 0.0016))[0]


def layers(skin, rig, base_mark, who=None):
    """Every brush's strength (0 to 1) at every point of the finished skin."""
    b = setting(who)
    point, tri, uv, lip, edges = finished(skin)
    strength = {}
    eyes = {side: eye_frame(name) for side, name in (('l', 'eye_l'), ('r', 'eye_r'))}
    shadow = np.zeros(len(point))
    liner = np.zeros(len(point))
    under = np.zeros(len(point))
    for side, ball in eyes.items():
        centre, radius, _ = ball
        seeds = lid_edge(point, ball)
        far = walk(point, edges, seeds, 40)
        out_mm = (np.abs(point[:, 0]) - abs(centre[0])) * 1000
        up_mm = (point[:, 2] - centre[2]) * 1000
        mine = (np.sign(point[:, 0]) == np.sign(centre[0])) & (point[:, 1] < centre[1])
        s = b['shadow']
        upper = ramp(-1.0, 2.0, up_mm + s['lift'] * out_mm)
        reach = s['reach'] + s['wing'] * ramp(0.0, 12.0, out_mm)
        t_ = np.clip((far - s['hold'] * reach) / ((1 - s['hold']) * reach), 0.0, 1.0)
        fade = 1 - t_ * t_ * (3 - 2 * t_)
        shadow = np.maximum(shadow, mine * upper * fade * s['strength'])
        l_ = b['liner']
        wing_tip = ramp(l_['wing.start'], l_['wing.start'] + l_['wing.long'], out_mm)
        width_ = l_['thick'] * (1 + 2 * wing_tip)
        t_ = np.clip((far - width_) / l_['soft'], 0.0, 1.0)
        line = 1 - t_ * t_ * (3 - 2 * t_)
        liner = np.maximum(liner, mine * upper * line * l_['strength'])
        u_ = b['under']
        smudge = 1 - ramp(0.0, u_['reach'], far)
        under = np.maximum(under, mine * (1 - upper) * smudge * u_['strength'])
    strength['shadow'], strength['liner'], strength['under'] = shadow, liner, under
    # Blush on the apples, contour under the cheekbones, highlight on the high points: soft
    # round brushes placed by the cheek bones.
    for name in ('blush', 'contour', 'highlight'):
        k = b[name]
        layer_ = np.zeros(len(point))
        for sign in (1, -1):
            at = np.array([sign * k['x'] / 1000, k['y'] / 1000, k['z'] / 1000])
            d = np.linalg.norm((point - at) * np.array([1.0, 0.6, k.get('tall', 1.0)]), axis=1) * 1000
            layer_ = np.maximum(layer_, (1 - ramp(k['hold'] * k['reach'], k['reach'], d)) * k['strength'])
        strength[name] = layer_
    return point, tri, uv, lip, strength


def paint(skin, person, rig, base_mark, path):
    """Paint one character's make-up into an image on the skin's UV map and save it."""
    colour = {**person['colour'], **measured_colour(person['key'])}
    look = setting(person['key'])
    base = np.array(skin.material_slots[0].material.diffuse_color[:3])
    point, tri, uv, lip, strength = layers(skin, rig, base_mark, person['key'])
    per_point = np.tile(base, (len(point), 1))
    order = (('contour', 'contour'), ('blush', 'blush'), ('highlight', 'highlight'), ('shadow', 'shadow'),
             ('under', 'shadow'), ('liner', 'liner'))
    for layer_, look_name in order:
        hexed = colour.get(look_name)
        if not hexed:
            continue
        c = np.array(usd.hexed(hexed))
        a = strength[layer_][:, None]
        per_point = per_point * (1 - a) + c * a
    lip_colour = np.array(usd.hexed(colour['lip'])) if 'lip' in colour else None
    image = np.zeros((SIZE, SIZE, 4), dtype=np.float32)
    image[..., :3] = base
    image[..., 3] = 1.0
    for t, corners, on_lip in zip(tri, uv, lip):
        if not (on_lip and lip_colour is not None):
            raster(image, corners * SIZE, per_point[t])
    # Blended, as a soft brush leaves it; the lipstick then goes on crisp to its border.
    image[..., :3] = blurred(image[..., :3], int(SIZE / 512))
    if lip_colour is not None:
        for t, corners, on_lip in zip(tri, uv, lip):
            if on_lip:
                raster(image, corners * SIZE, np.tile(lip_colour, (3, 1)))
    # The colours are linear; a painted picture keeps them as seen (sRGB), as a PNG does.
    rgb = image[..., :3]
    image[..., :3] = np.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * np.power(np.clip(rgb, 0, None), 1 / 2.4) - 0.055)
    img = bpy.data.images.new('makeup-%s' % person['key'], SIZE, SIZE, alpha=False, float_buffer=False)
    img.pixels.foreach_set(image.ravel())
    img.filepath_raw = str(path)
    img.file_format = 'PNG'
    img.save()
    return img


def blurred(rgb, r):
    """A soft blend: three box blurs of half-width r each way (close to a Gaussian). Stays in
    float32 throughout (colours in 0..1, summed over at most a few thousand pixels: float64
    buys no real precision here, only twice the memory of a 2048x2048 image - the one time
    `make` ran out of memory on this machine, it was this allocation)."""
    out = np.ascontiguousarray(rgb, dtype=np.float32)
    for axis in (0, 1):
        for _ in range(3):
            pad = [(0, 0)] * 3
            pad[axis] = (r + 1, r)
            c = np.cumsum(np.pad(out, pad, mode='edge'), axis=axis, dtype=np.float32)
            hi = np.take(c, np.arange(2 * r + 1, c.shape[axis]), axis=axis)
            lo = np.take(c, np.arange(0, c.shape[axis] - 2 * r - 1), axis=axis)
            out = (hi - lo) / np.float32(2 * r + 1)
    return out


def raster(image, corner, colour):
    """Fill one triangle of the UV picture, its colour running between its corners."""
    x0, y0 = np.floor(corner.min(axis=0)).astype(int)
    x1, y1 = np.ceil(corner.max(axis=0)).astype(int)
    x0, y0 = max(x0, 0), max(y0, 0)
    x1, y1 = min(x1, image.shape[1] - 1), min(y1, image.shape[0] - 1)
    if x1 < x0 or y1 < y0:
        return
    xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
    (ax, ay), (bx, by), (cx, cy) = corner
    den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
    if abs(den) < 1e-12:
        return
    w0 = ((by - cy) * (xs - cx) + (cx - bx) * (ys - cy)) / den
    w1 = ((cy - ay) * (xs - cx) + (ax - cx) * (ys - cy)) / den
    w2 = 1 - w0 - w1
    inside = (w0 >= -0.01) & (w1 >= -0.01) & (w2 >= -0.01)
    if not inside.any():
        return
    rgb = w0[..., None] * colour[0] + w1[..., None] * colour[1] + w2[..., None] * colour[2]
    block = image[y0:y1 + 1, x0:x1 + 1, :3]
    block[inside] = rgb[inside]


def plain_elsewhere(skin):
    """Every other part shows its own colour in the texture view (a part with no image, or one
    whose image is in the designer's texture folder not on this machine, shows magenta there):
    each material gets a small image of its own colour as its active image, made again each
    time so a character's own colours (iris, lip) are the ones shown."""
    for m in bpy.data.materials:
        if m.users == 0 or any(s.material is m for s in skin.material_slots if s.material.name != 'Make-up lip'):
            continue
        m.use_nodes = True
        nodes = m.node_tree.nodes
        c = np.array(m.diffuse_color[:3], dtype=np.float32)
        c = np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.clip(c, 0, None), 1 / 2.4) - 0.055)
        name = 'solid-%s' % m.name
        img = bpy.data.images.get(name) or bpy.data.images.new(name, 4, 4, alpha=False)
        img.pixels.foreach_set(np.tile(np.append(c, 1.0), 16).astype(np.float32))
        tex = nodes.get('SOLID') or nodes.new('ShaderNodeTexImage')
        tex.name, tex.image = 'SOLID', img
        for n in nodes:
            n.select = False
        tex.select = True
        nodes.active = tex


def wear(skin, image):
    """Show the painted make-up: the skin's materials take the image on their colour. The same
    material (shared, not copied) also skins the body - its own UV lies entirely past u=1 (a
    tile of its own, never the face's), so whatever sampling found there regardless, `EXTEND`
    (not the node's own default, `REPEAT`) clamps it to this image's own rightmost edge: a clean
    stretch of plain skin tone the whole way down, not the face's own u=1..4 islands - among
    them a few, by some modelling mistake, read as `Make-up lip` and painted solid with it -
    wrapped back in by `REPEAT` onto skin nowhere near a lip."""
    plain_elsewhere(skin)
    for slot in skin.material_slots:
        m = slot.material
        if m is None or m.name == 'Make-up lip':
            continue
        m.use_nodes = True
        nodes = m.node_tree.nodes
        tex = nodes.get('MAKEUP') or nodes.new('ShaderNodeTexImage')
        tex.name = 'MAKEUP'
        tex.image = image
        tex.extension = 'EXTEND'
        for n in nodes:
            n.select = False
        tex.select = True
        nodes.active = tex
        shader = next((n for n in nodes if n.bl_idname == 'ShaderNodeBsdfPrincipled'), None)
        if shader:
            m.node_tree.links.new(tex.outputs['Color'], shader.inputs['Base Color'])
