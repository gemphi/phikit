"""The Acro Show set (data/character/pal-set.tsv; the client's pictures of 4 Dec - the stage
renders with red velvet tufted armchairs and sofas on carved gold frames, and the soft green
hills of the last picture - the look only): green rolling hills under a blue-violet sky, and on
them the furniture, every piece built from the table's measures: armchairs, a sofa and a chaise
in tufted velvet (buttoned backs, rolled arms, gold crest, scrolls and legs), a bed (a tufted
headboard, a deep mattress, pillows), cushions, and a beauty table (a mirror ringed with bulbs,
a stool). Each piece stands where its `place` row puts it.

    python -I pal_set.py            the set on its own: a picture into the work folder's pal/set
    import pal_set; pal_set.built(scene)   the set in a scene of another's"""
import math
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pal
import pal_wear
import table


def rows():
    return table.rows('pal-set')


def looks():
    """The set's looks by name: colour and roughness (`look` rows)."""
    return {name: pal_wear.toned('set-%s' % name, colour, float(rough)) for name, colour, rough in table.of(rows(), 'look')}


def box(held, frame, centre, half, index):
    corners = [held.verts.new(frame @ Vector((centre[0] + sx * half[0], centre[1] + sy * half[1], centre[2] + sz * half[2])))
               for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    for a, b, c, d in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        held.faces.new((corners[a], corners[b], corners[c], corners[d])).material_index = index


def puff(held, frame, centre, half, index, edge=None):
    """A padded form, turned with its piece: a rounded box (a superellipsoid: `round` 1 a ball,
    smaller ever squarer) - a ball made a back, a seat and a mattress look like lollipops."""
    c, h = Vector(centre), Vector(half)
    power = edge if edge is not None else float(table.one(rows(), 'round')[0])

    def signed(a):
        return math.copysign(abs(a) ** power, a)

    def at(u, v):
        a, b = 2 * math.pi * u, math.pi * v
        return frame @ (c + Vector((h.x * signed(math.sin(b)) * signed(math.cos(a)), h.y * signed(math.sin(b)) * signed(math.sin(a)), h.z * signed(math.cos(b)))))
    pal_wear.sheet(held, at, 32, 16, index)


def tufted(held, frame, left, right, low, high, y, rows_, cols, button, index):
    """Buttons pressed into a padded face, in a diamond: the tufting."""
    for r in range(rows_):
        for c in range(cols + (r % 2)):
            x = left + (right - left) * ((c + (0.0 if r % 2 else 0.5)) / max(cols, 1))
            z = low + (high - low) * (r + 0.5) / rows_
            pal_wear.ball(held, frame @ Vector((x, y, z)), Vector((button, button * 0.6, button)), index, 8, 6)


def seat(held, frame, wide, deep, m, kind):
    """An armchair, a sofa (wider) or a chaise (a long seat, its back at one end): tufted velvet
    on a carved gold frame. `m`: the table's seat measures."""
    high, cushion, back_high, back_deep, arm, leg, button = m
    v, g, b = 0, 1, 2  # velvet, gold, button
    box(held, frame, (0, 0, high - cushion - 0.06), (wide, deep, 0.06), v)
    box(held, frame, (0, -deep - 0.005, high - cushion - 0.12), (wide + 0.01, 0.015, 0.02), g)  # the carved front rail
    cushions = 1 if kind == 'chaise' else max(1, round(wide / 0.32))
    for k in range(cushions):
        x = -wide + (2 * wide) * (k + 0.5) / cushions
        puff(held, frame, (x, -0.02, high - cushion / 2), (wide / cushions * 0.98, deep * 0.95, cushion * 0.6), v)
    span = (-wide, wide) if kind != 'chaise' else (wide * 0.2, wide)
    middle, half = (span[0] + span[1]) / 2, (span[1] - span[0]) / 2
    puff(held, frame, (middle, deep - back_deep / 2 + 0.03, high + back_high / 2 + 0.02), (half * 1.04, back_deep * 0.6, back_high / 2 + 0.08), g)  # the carved gold frame round the back
    puff(held, frame, (middle, deep - back_deep / 2, high + back_high / 2), (half * 0.94, back_deep, back_high / 2 + 0.02), v)
    tufted(held, frame, middle - half * 0.8, middle + half * 0.8, high + 0.06, high + back_high - 0.04, deep - back_deep * 1.4, 3, max(2, round(half / 0.12)), button, b)
    box(held, frame, (middle, deep - back_deep / 2, high + back_high + 0.06), (half * 0.9, 0.025, 0.025), g)  # the crest rail
    puff(held, frame, (middle, deep - back_deep / 2, high + back_high + 0.12), (0.09, 0.03, 0.07), g)  # the crest's carving
    for sx in (-1, 1):
        x = sx * (wide + arm * 0.6)
        if kind != 'chaise' or sx > 0:
            puff(held, frame, (x, 0.0, high + arm * 0.9), (arm * 0.7, deep * 0.95, arm), v)  # a rolled arm
            puff(held, frame, (x, -deep - 0.01, high + arm * 0.7), (arm * 0.5, 0.03, arm * 0.9), g)  # its scroll
        for y in (-deep * 0.85, deep * 0.85):
            puff(held, frame, (sx * wide * 0.92, y, leg / 2), (0.035, 0.035, leg / 2 + 0.02), g)  # a cabriole leg


def bed(held, frame, m):
    wide, long, high, head, pillow = m
    box(held, frame, (0, 0, high / 2 + 0.04), (wide, long, high / 2 - 0.04), 0)  # the velvet base
    box(held, frame, (0, 0, high - 0.01), (wide + 0.015, long + 0.015, 0.02), 1)  # its gold rail
    for sx in (-1, 1):
        for sy in (-1, 1):
            puff(held, frame, (sx * wide * 0.95, sy * long * 0.95, 0.05), (0.04, 0.04, 0.06), 1, 1.0)  # its feet
    puff(held, frame, (0, 0, high + 0.1), (wide * 0.98, long * 0.98, 0.11), 3)  # the mattress, its cover
    puff(held, frame, (0, long + 0.04, high + head / 2), (wide * 1.02, 0.07, head / 2 + 0.05), 0)  # the tufted headboard
    tufted(held, frame, -wide * 0.8, wide * 0.8, high + 0.12, high + head - 0.04, long - 0.03, 3, 6, 0.014, 2)
    for k in (-1, 1):
        puff(held, frame, (k * wide * 0.45, long - 0.22, high + 0.25), (wide * 0.42, 0.14, pillow), 3)  # pillows


def cushion(held, frame, at, size, index):
    puff(held, frame, at, (size, size, size * 0.4), index)
    pal_wear.ball(held, frame @ Vector((at[0], at[1], at[2] + size * 0.38)), Vector((0.012, 0.012, 0.008)), 2, 8, 6)


def beauty(held, frame, m):
    """The beauty table: a top on gold legs, a mirror ringed with bulbs, a stool before it."""
    wide, deep, high, mirror, bulb = m
    box(held, frame, (0, 0, high), (wide, deep, 0.025), 1)
    for sx in (-1, 1):
        for sy in (-1, 1):
            puff(held, frame, (sx * wide * 0.9, sy * deep * 0.8, high / 2), (0.025, 0.025, high / 2), 1)
    top, low = high + 0.06 + mirror * 2, high + 0.06
    box(held, frame, (0, deep - 0.03, (top + low) / 2), (mirror * 1.3 + 0.05, 0.02, (top - low) / 2 + 0.05), 1)
    box(held, frame, (0, deep - 0.055, (top + low) / 2), (mirror * 1.3, 0.008, (top - low) / 2), 4)  # the glass
    count = 0
    for k in range(9):
        x = -mirror * 1.3 + 2.6 * mirror * k / 8
        for z in (top + 0.035, low - 0.035):
            pal_wear.ball(held, frame @ Vector((x, deep - 0.06, z)), Vector((bulb, bulb, bulb)), 5, 10, 6)
            count += 1
    for k in range(1, 6):
        z = low + (top - low) * k / 6
        for x in (-mirror * 1.3 - 0.035, mirror * 1.3 + 0.035):
            pal_wear.ball(held, frame @ Vector((x, deep - 0.06, z)), Vector((bulb, bulb, bulb)), 5, 10, 6)
    puff(held, frame, (0, -deep - 0.35, 0.47), (0.2, 0.2, 0.06), 0)  # the stool's seat
    for a in range(4):
        turn = math.pi / 4 + a * math.pi / 2
        puff(held, frame, (0.14 * math.cos(turn), -deep - 0.35 + 0.14 * math.sin(turn), 0.22), (0.02, 0.02, 0.22), 1)


def hills(scene, m, look):
    """Green rolling hills: a ground rising in soft round swells away from a flat stage."""
    size, flat, steps = m[0], m[1], int(m[2])
    waves = [(float(a), float(fx), float(fy), float(ph)) for a, fx, fy, ph in table.of(rows(), 'swell')]
    held = bmesh.new()

    def at(u, v):
        x, y = (u - 0.5) * size, (v - 0.3) * size
        far = math.hypot(x, y)
        lift = min(max((far - flat) / flat, 0.0), 1.0) ** 2
        z = sum(a * math.sin(fx * x + ph) * math.cos(fy * y + ph * 0.7) for a, fx, fy, ph in waves) + sum(a for a, *_ in waves)
        return Vector((x, y, z * lift))
    pal_wear.sheet(held, at, steps, steps)
    dark, light, bands, *sun = table.one(rows(), 'grass')
    bands, sun = int(bands), Vector(tuple(float(cell) for cell in sun)).normalized()
    held.normal_update()
    for face in held.faces:  # shaded in bands by how it faces the sun: dark in the folds, bright on the crests, as the picture is
        lit = 0.5 + 0.5 * face.normal.dot(sun)
        face.material_index = min(bands - 1, max(0, int(lit * lit * bands)))
    from PIL import ImageColor
    low, high = ImageColor.getrgb(dark), ImageColor.getrgb(light)
    shades = [pal_wear.toned('set-grass-%d' % k, '#%02x%02x%02x' % tuple(int(a + (b - a) * k / (bands - 1)) for a, b in zip(low, high)), 0.95) for k in range(bands)]
    return pal_wear.placed(scene, 'set-hills', held, shades)


def built(scene):
    """The whole set in a scene: the things."""
    told = rows()
    shown = looks()
    seat_m = [float(cell) for cell in table.one(told, 'seat')]
    bed_m = [float(cell) for cell in table.one(told, 'bed')]
    beauty_m = [float(cell) for cell in table.one(told, 'beauty')]
    made = [hills(scene, [float(cell) for cell in table.one(told, 'hills')], shown['grass'])]
    for name, kind, x, y, turn, *more in table.of(told, 'place'):
        frame = Matrix.Translation((float(x), float(y), 0.0)) @ Matrix.Rotation(math.radians(float(turn)), 4, 'Z')
        held = bmesh.new()
        match kind:
            case 'armchair' | 'sofa' | 'chaise':
                seat(held, frame, float(more[0]), float(more[1]), seat_m, kind)
                order = ['velvet', 'gold', 'button']
            case 'bed':
                bed(held, frame, bed_m)
                order = ['velvet', 'gold', 'button', 'linen']
            case 'cushion':
                cushion(held, frame, (0.0, 0.0, float(more[1])), float(more[0]), 0)
                order = [more[2], 'gold', 'button']
            case 'beauty':
                beauty(held, frame, beauty_m)
                order = ['velvet', 'gold', 'button', 'linen', 'glass', 'bulb']
            case _:
                raise SystemExit('pal_set: no piece of the kind %s' % kind)
        made.append(pal_wear.placed(scene, 'set-%s' % name, held, [shown[word] for word in order]))
    print('pal_set: %d pieces' % len(made), flush=True)
    return made


def run():
    """The set on its own, from before the stage, over its sky."""
    import pal_rear
    import pal_show
    scene = bpy.context.scene
    for thing in list(scene.objects):
        bpy.data.objects.remove(thing)
    built(scene)
    pal_show.seen(scene)
    eye = pal.eyed(scene)
    told = rows()
    view = table.one(told, 'view')
    plan = {'way': Vector(tuple(float(cell) for cell in view[:3])), 'lens': float(view[3]), 'size': (int(view[5]), int(view[6])),
            'sky': tuple(table.one(told, 'sky'))}
    out = pal.folder() / 'set'
    out.mkdir(parents=True, exist_ok=True)
    pal_rear.pictured(scene, eye, Vector((0.0, 0.6, 0.6)), float(view[4]), plan, out / 'set.png')
    print('pal_set: %s' % (out / 'set.png'), flush=True)


if __name__ == '__main__':
    run()
