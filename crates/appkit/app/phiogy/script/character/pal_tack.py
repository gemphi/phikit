"""The horse's tack (data/character/tack.tsv): the saddle, cloth, girth, stirrups, bridle,
reins and leg boots that fashion-spec.tsv's `rider` and `horse-tack` call missing. Built by
measure on Casey's horse as it stands - the dip of its back, the barrel under it, its head
and its legs - so it fits the standing, galloping and reared horse. The saddle and bridle
ride the horse's root; the leg boots ride the leg bones, so they follow the gallop or rear.

    import pal_tack
    made = pal_tack.built(scene, horse, rig, root, cloth='#7a1420', hands={...})

The designer's file is only read."""
import math

import bpy
import bmesh
from mathutils import Vector

import pal_ride
import pal_wear
import table

Z = Vector((0.0, 0.0, 1.0))


def rows():
    return table.rows('tack')


def told(word):
    return table.one(rows(), word)


def colour(word):
    return told(word)[0]


def number(word, at=0):
    return float(told(word)[at])


def tube(held, path, radius, index=0, sides=10, cap=True):
    """A round tube along a path, closed at its ends where it is open."""
    rings = []
    for k, point in enumerate(path):
        before = path[max(k - 1, 0)]
        after = path[min(k + 1, len(path) - 1)]
        ahead = (after - before).normalized()
        side = ahead.orthogonal().normalized()
        other = ahead.cross(side).normalized()
        ring = [held.verts.new(point + (side * math.cos(math.tau * j / sides) + other * math.sin(math.tau * j / sides)) * radius) for j in range(sides)]
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for j in range(sides):
            held.faces.new((a[j], a[(j + 1) % sides], b[(j + 1) % sides], b[j])).material_index = index
    if cap and len(rings) > 1:
        held.faces.new(tuple(reversed(rings[0]))).material_index = index
        held.faces.new(tuple(rings[-1])).material_index = index
    return rings


def ribbon(held, path, width, thick, index=0):
    """A flat strap along a path: width across, thickness through."""
    rings = []
    for k, point in enumerate(path):
        ahead = (path[min(k + 1, len(path) - 1)] - path[max(k - 1, 0)]).normalized()
        across = ahead.cross(Z)
        if across.length < 0.01:
            across = ahead.cross(Vector((1.0, 0.0, 0.0)))
        across.normalize()
        through = ahead.cross(across).normalized()
        rings.append([held.verts.new(point + across * a * width / 2 + through * b * thick / 2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    for a, b in zip(rings, rings[1:]):
        for j in range(4):
            held.faces.new((a[j], a[(j + 1) % 4], b[(j + 1) % 4], b[j])).material_index = index
    return rings


def box(held, centre, size, index=0):
    """A box centred at a place (its half widths)."""
    x, y, z = size
    corners = [held.verts.new(Vector(centre) + Vector((a * x, b * y, c * z))) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]
    for face in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        held.faces.new(tuple(corners[k] for k in face)).material_index = index
    return corners


def ellipse(centre, rx, rz, y, steps=48, start=0.0, end=math.tau):
    return [Vector((centre[0] + rx * math.cos(start + (end - start) * k / steps), y, centre[2] + rz * math.sin(start + (end - start) * k / steps))) for k in range(steps + 1)]


def placed(scene, name, held, looks):
    return pal_wear.placed(scene, name, held, looks)


def toned(name, colour, rough=0.45):
    return pal_wear.toned('tack-%s' % name, colour, rough)


def parented(thing, root):
    """Hung on the horse's root as it stands, so it goes with the horse."""
    if root is None:
        return thing
    world = thing.matrix_world.copy()
    thing.parent = root
    thing.matrix_world = world
    return thing


def on_bone(thing, rig, bone):
    """Hung on a leg bone as it stands, so it follows that leg through the gait."""
    world = thing.matrix_world.copy()
    thing.parent = rig
    thing.parent_type = 'BONE'
    thing.parent_bone = bone
    thing.matrix_world = world
    return thing


def down(tree, x, y, top=5.0):
    hit = tree.ray_cast(Vector((x, y, top)), -Z, top + 2.0)[0]
    return hit


def star(held, centre, outer, inner, points, index=0):
    """A star laid flat on a cloth, its points up."""
    verts = []
    for k in range(points * 2):
        angle = math.pi / 2 + k * math.pi / points
        radius = outer if k % 2 == 0 else inner
        verts.append(held.verts.new(Vector(centre) + Vector((radius * math.cos(angle), radius * math.sin(angle), 0.0))))
    held.faces.new(tuple(verts)).material_index = index
    return verts


def cloth(scene, seat, tree, colour, trim, half_x, y0, y1, name, looks):
    """A saddle cloth laid on the horse's back: a contrast edge under a smaller cloth."""
    def at(u, v, half, start, end, stand):
        x, y = -half + 2 * half * u, start + (end - start) * v
        hit = down(tree, x, y, seat.z + 2.0)
        z = hit.z if hit is not None and hit.z > seat.z - 0.65 else seat.z - min(abs(x), 0.30)
        return Vector((x, y, z + stand))
    held = bmesh.new()
    pal_wear.sheet(held, lambda u, v: at(u, v, half_x, y0, y1, 0.006), 20, 16, 0)
    outer = placed(scene, name + '-edge', held, [looks['trim']])
    solid = outer.modifiers.new('thick', 'SOLIDIFY')
    solid.thickness = 0.004
    held = bmesh.new()
    pal_wear.sheet(held, lambda u, v: at(u, v, half_x - 0.030, y0 + 0.030, y1 - 0.030, 0.010), 20, 16, 0)
    inner = placed(scene, name, held, [looks['cloth']])
    solid = inner.modifiers.new('thick', 'SOLIDIFY')
    solid.thickness = 0.005
    return [outer, inner]


def saddle(scene, seat, tree, colour, trim, name, looks):
    """A deep seat over the dip of the back, flaps down the barrel, knee rolls, a girth and
    stirrup leathers with irons."""
    half, before, after, lift, rise, thick = (float(cell) for cell in told('saddle'))
    skirt_in, skirt_out, skirt_drop, skirt_before, skirt_after = (float(cell) for cell in told('skirt'))
    roll_r, roll_x, roll_y = (float(cell) for cell in told('roll'))
    made = []
    # The seat: a curved patch, high at the pommel and cantle, the middle deep.
    held = bmesh.new()
    across, along = 16, 20
    grid = []
    for j in range(along + 1):
        v = -1 + 2 * j / along
        row = []
        for i in range(across + 1):
            u = -1 + 2 * i / across
            x = u * half * (1 - 0.10 * abs(v))
            y = seat.y + (before * -v if v < 0 else after * v)
            z = seat.z + lift + rise * v * v + 0.045 * u * u
            row.append(held.verts.new((x, y, z)))
        grid.append(row)
    for j in range(along):
        for i in range(across):
            held.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i])).material_index = 0
    seat_made = placed(scene, name + '-seat', held, [looks['leather']])
    solid = seat_made.modifiers.new('thick', 'SOLIDIFY')
    solid.thickness = thick
    made.append(seat_made)
    # A knee roll each side of the pommel, along the horse.
    for side, sign in (('L', 1.0), ('R', -1.0)):
        path = [Vector((sign * roll_x, seat.y - roll_y + dy, seat.z + lift + 0.050 + 0.015 * (dy / 0.05) ** 2)) for dy in (-0.05, 0.0, 0.05)]
        held = bmesh.new()
        tube(held, path, roll_r, 0, 14)
        made.append(placed(scene, '%s-knee-%s' % (name, side), held, [looks['leather']]))
    # The flaps: from under the seat, down the barrel on the horse's own surface.
    for side, sign in (('L', 1.0), ('R', -1.0)):
        def at(u, v, sign=sign):
            x = sign * (skirt_in + (skirt_out - skirt_in) * u)
            y = seat.y - skirt_before + (skirt_before + skirt_after) * v
            hit = down(tree, x, y, seat.z + 2.0)
            top = seat.z + lift - skirt_drop * u * 0.35
            surface = hit.z + 0.012 if hit is not None and hit.z > seat.z - 0.75 else seat.z - skirt_drop
            z = top * (1 - u) + surface * u
            return Vector((x, y, z))
        held = bmesh.new()
        pal_wear.sheet(held, at, 8, 16, 0)
        flap = placed(scene, '%s-flap-%s' % (name, side), held, [looks['leather']])
        solid = flap.modifiers.new('thick', 'SOLIDIFY')
        solid.thickness = 0.009
        made.append(flap)
        # Saddle stitching along the flap's outer edge and its bottom.
        edge = [at(1.0, k / 16) + Vector((0, 0, 0.003)) for k in range(17)]
        edge += [at(k / 8, 1.0, ) + Vector((0, 0, 0.003)) for k in range(1, 9)]
        made.append(stitched(scene, '%s-flap-%s-stitch' % (name, side), edge, looks['stitch']))
    # The girth round the barrel under the saddle.
    rx, rz, middle, radius = (float(cell) for cell in told('girth'))
    path = ellipse((0.0, 0.0, middle), rx, rz, seat.y + 0.08, 32, math.pi, math.tau)
    held = bmesh.new()
    tube(held, path, radius, 0, 12)
    made.append(placed(scene, name + '-girth', held, [looks['leather']]))
    for side, sign in (('L', 1.0), ('R', -1.0)):
        path = [Vector((sign * 0.22, seat.y + 0.08, seat.z + lift)), Vector((sign * 0.29, seat.y + 0.08, 1.22))]
        held = bmesh.new()
        ribbon(held, path, 0.035, 0.006)
        made.append(placed(scene, '%s-girth-strap-%s' % (name, side), held, [looks['leather']]))
        held = bmesh.new()
        box(held, path[-1], (0.008, 0.022, 0.018))
        made.append(placed(scene, '%s-girth-buckle-%s' % (name, side), held, [looks['brass']]))
    # Stirrup leathers and irons.
    out, start, length, width, iron_w, iron_h, bar = (float(cell) for cell in told('stirrup'))
    for side, sign in (('L', 1.0), ('R', -1.0)):
        top = Vector((sign * out, seat.y, seat.z + lift + start))
        low = top + Vector((sign * 0.05, 0.0, -length))
        held = bmesh.new()
        ribbon(held, [top, low], width, 0.005)
        made.append(placed(scene, '%s-stirrup-leather-%s' % (name, side), held, [looks['leather']]))
        iron = [Vector((low.x, low.y + y, low.z + z)) for y, z in ((-iron_w / 2, -iron_h / 2), (iron_w / 2, -iron_h / 2), (iron_w / 2, iron_h / 2), (-iron_w / 2, iron_h / 2), (-iron_w / 2, -iron_h / 2))]
        held = bmesh.new()
        tube(held, iron, bar, 0, 8)
        made.append(placed(scene, '%s-stirrup-%s' % (name, side), held, [looks['brass']]))
    return made


def stitched(scene, name, path, look, dash=0.006, gap=0.009):
    """Saddle-stitch along a path: short light dashes in the leather's edge."""
    held = bmesh.new()
    run = 0.0
    for a, b in zip(path, path[1:]):
        length = (b - a).length
        if length < 1e-6:
            continue
        way = (b - a) / length
        at = 0.0
        while at < length:
            end = min(at + dash, length)
            tube(held, [a + way * at, a + way * end], 0.0014, 0, 6)
            at += dash + gap
        run += length
    return placed(scene, name, held, [look])


def bridle(scene, rig, tree, name, looks, hands=None, seat=None, show=False):
    """The bridle: crownpiece, browband, cheekpieces, noseband, bit and reins."""
    rx, rz, brow, radius, bit_half, rein_w, rein_t = (float(cell) for cell in told('bridle'))
    head = rig.matrix_world @ rig.pose.bones['DEF-head'].head
    chin = rig.matrix_world @ rig.pose.bones['DEF-head'].tail
    poll = head + Vector((0.0, 0.075, 0.080))
    nose = chin + Vector((0.0, -0.020, 0.000))
    mouth = chin + Vector((0.0, -0.015, -0.070))
    made = []
    # The crownpiece round the poll behind the ears.
    path = ellipse((poll.x, 0.0, poll.z), 0.105, 0.060, poll.y, 32)
    held = bmesh.new()
    tube(held, path, radius, 0, 8)
    made.append(placed(scene, name + '-crown', held, [looks['leather']]))
    # The browband over the forehead, bowed forward at its middle.
    path = [Vector((-brow + 2 * brow * k / 16, head.y - 0.015 - 0.025 * math.sin(math.pi * k / 16), head.z + 0.030)) for k in range(17)]
    held = bmesh.new()
    tube(held, path, radius, 0, 8)
    made.append(placed(scene, name + '-browband', held, [looks['leather']]))
    made.append(stitched(scene, name + '-browband-stitch', [p + Vector((0, -0.002, 0.002)) for p in path], looks['stitch']))
    # Cheekpieces from the crown to the bit.
    for side, sign in (('L', 1.0), ('R', -1.0)):
        path = [Vector((sign * 0.095, poll.y, poll.z)), Vector((sign * 0.105, head.y - 0.03, head.z - 0.02)), Vector((sign * bit_half, mouth.y, mouth.z))]
        held = bmesh.new()
        tube(held, path, radius, 0, 8)
        made.append(placed(scene, '%s-cheek-%s' % (name, side), held, [looks['leather']]))
        made.append(stitched(scene, '%s-cheek-%s-stitch' % (name, side), [p + Vector((0, -0.002, 0.002)) for p in path], looks['stitch']))
    # The noseband round the nose, and a second thinner one below.
    path = ellipse((nose.x, 0.0, nose.z), rx, rz, nose.y, 40)
    held = bmesh.new()
    tube(held, path, radius * 1.25, 0, 10)
    made.append(placed(scene, name + '-noseband', held, [looks['leather']]))
    made.append(stitched(scene, name + '-noseband-stitch', [p + Vector((0, -0.003, 0.0)) for p in path], looks['stitch']))
    path = ellipse((nose.x, 0.0, nose.z - 0.055), rx * 0.92, rz * 0.75, nose.y, 40)
    held = bmesh.new()
    tube(held, path, radius * 0.8, 0, 8)
    made.append(placed(scene, name + '-nosepiece', held, [looks['leather']]))
    # The bit across the mouth, a ring each side.
    held = bmesh.new()
    tube(held, [Vector((-bit_half, mouth.y, mouth.z)), Vector((bit_half, mouth.y, mouth.z))], 0.006, 0, 8)
    made.append(placed(scene, name + '-bit', held, [looks['brass']]))
    for side, sign in (('L', 1.0), ('R', -1.0)):
        ring = ellipse((sign * bit_half, 0.0, mouth.z), 0.018, 0.018, mouth.y, 20)
        held = bmesh.new()
        tube(held, ring, 0.004, 0, 8)
        made.append(placed(scene, '%s-bit-ring-%s' % (name, side), held, [looks['brass']]))
    # The reins: from the bit rings to the rider's hands, or looped to the saddle.
    for side, sign in (('L', 1.0), ('R', -1.0)):
        start = Vector((sign * bit_half, mouth.y, mouth.z))
        if hands and side in hands:
            end = hands[side].copy()
            middle = (start + end) / 2 + Vector((0, 0, -0.10))
            path = [start, middle, end]
        else:
            near = Vector((sign * 0.18, seat.y - 0.26, seat.z + 0.06)) if seat is not None else start + Vector((0, 0.4, 0.2))
            path = [start, (start + near) / 2 + Vector((0, 0, -0.08)), near, near + Vector((0, 0.05, -0.18))]
        held = bmesh.new()
        ribbon(held, path, rein_w, rein_t)
        made.append(placed(scene, '%s-rein-%s' % (name, side), held, [looks['leather']]))
    if show:
        petal = [cell for cell in told('show-petal')]
        for k, at in enumerate((Vector((0.0, head.y - 0.04, head.z + 0.03)), Vector((rx * 0.7, nose.y, nose.z + rz * 0.4)), Vector((-rx * 0.7, nose.y, nose.z + rz * 0.4)))):
            made += flower(scene, name + '-bridle-flower-%d' % k, at, 0.018, petal, k)
    return made


def flower(scene, name, at, size, colours, index=0):
    """A small five-petalled flower facing up, for the show tack."""
    held = bmesh.new()
    for k in range(5):
        angle = math.tau * k / 5
        pal_wear.ball(held, Vector(at) + Vector((size * 0.8 * math.cos(angle), size * 0.8 * math.sin(angle), 0.0)), (size * 0.65, size * 0.65, size * 0.35), 0, 10, 6)
    pal_wear.ball(held, Vector(at) + Vector((0, 0, size * 0.25)), (size * 0.35,) * 3, 1, 10, 6)
    looks = [toned(name + '-petal', colours[index % len(colours)], 0.6), toned(name + '-heart', '#c8d84a', 0.6)]
    return [placed(scene, name, held, looks)]


def leg_boots(scene, rig, name, looks, hind_radius, front_radius, cuff_extra):
    """Four boots on the lower legs, each riding its leg bone."""
    made = []
    for side in ('L', 'R'):
        for kind, top_name, bottom_name, radius in (
                ('front', 'DEF-forearm.%s' % side, 'DEF-f_toe.%s' % side, front_radius),
                ('hind', 'DEF-hind_foot.%s' % side, 'DEF-r_toe.%s' % side, hind_radius)):
            top_bone, bottom_bone = rig.pose.bones[top_name], rig.pose.bones[bottom_name]
            top = rig.matrix_world @ top_bone.head
            bottom = rig.matrix_world @ bottom_bone.head
            way = (bottom - top).normalized()
            foot = bottom + way * 0.03
            held = bmesh.new()
            tube(held, [top, bottom + way * 0.02], radius, 0, 18)
            boot = placed(scene, '%s-%s-boot-%s' % (name, kind, side), held, [looks['leather']])
            made.append(on_bone(boot, rig, top_name))
            held = bmesh.new()
            tube(held, [top - way * 0.015, top + way * 0.035], radius + cuff_extra, 0, 18)
            cuff = placed(scene, '%s-%s-boot-%s-cuff' % (name, kind, side), held, [looks['leather']])
            made.append(on_bone(cuff, rig, top_name))
            outward = Vector((1.0 if top.x > 0 else -1.0, 0.0, 0.0))
            for k, along in enumerate((0.25, 0.65)):
                at = top.lerp(bottom, along) + outward * radius * 1.05
                held = bmesh.new()
                box(held, at, (0.008, 0.020, 0.016))
                buckle = placed(scene, '%s-%s-boot-%s-buckle-%d' % (name, kind, side, k), held, [looks['brass']])
                made.append(on_bone(buckle, rig, top_name))
            made.append(on_bone(stitched(scene, '%s-%s-boot-%s-stitch' % (name, kind, side), [top + outward * (radius + 0.001), top.lerp(bottom, 0.9) + outward * (radius + 0.001)], looks['stitch']), rig, top_name))
    return made


def show_ribbons(scene, horse, rig, name, looks):
    """Ribbons braided into the mane and tail, in the show's three colours."""
    point, tree = pal_ride.surface(horse)
    ys = [p.y for p in point]
    head, tail = min(ys), max(ys)
    length = tail - head
    ribbons = told('show-ribbon')
    made = []
    for k, colour in enumerate(ribbons):
        path = []
        for j in range(28):
            y = head + length * (0.07 + 0.30 * j / 27)
            hit = down(tree, 0.0, y, 3.0)
            z = (hit.z if hit is not None else 1.45) + 0.015 + 0.010 * math.sin(j * 1.7 + k)
            path.append(Vector((0.025 * math.sin(j * 0.9 + k * 2.1), y, z)))
        held = bmesh.new()
        tube(held, path, 0.007, 0, 8)
        made.append(placed(scene, '%s-mane-ribbon-%d' % (name, k), held, [toned(name + '-ribbon-%d' % k, colour, 0.55)]))
        path = []
        for j in range(22):
            y = tail - length * (0.02 + 0.24 * j / 21)
            hit = down(tree, 0.0, y, 3.0)
            z = (hit.z if hit is not None else 1.20) - 0.03 + 0.012 * math.sin(j * 1.3 + k)
            path.append(Vector((0.035 * math.sin(j * 0.7 + k * 2.0), y, z)))
        held = bmesh.new()
        tube(held, path, 0.007, 0, 8)
        made.append(placed(scene, '%s-tail-ribbon-%d' % (name, k), held, [toned(name + '-ribbon-%d' % k, colour, 0.55)]))
    return made


def basket(scene, seat, tree, name, looks):
    """The flower basket on the saddle's near side: a woven bowl with flowers in it."""
    wide, deep, tall = (float(cell) for cell in told('show-basket'))
    at = Vector((0.27, seat.y + 0.20, seat.z + 0.14))
    held = bmesh.new()
    pal_wear.ball(held, at, (wide, deep, tall), 0, 24, 12)
    made = [placed(scene, name + '-basket', held, [toned(name + '-basket', '#b08a5a', 0.8)])]
    held = bmesh.new()
    tube(held, ellipse(at + Vector((0, 0, tall * 0.65)), wide * 0.95, deep * 0.95, at.y, 32), 0.006, 0, 8)
    made.append(placed(scene, name + '-basket-rim', held, [toned(name + '-basket-rim', '#8a6a32', 0.7)]))
    petals = told('show-petal')
    for k in range(5):
        made += flower(scene, '%s-basket-flower-%d' % (name, k), at + Vector((wide * 0.6 * math.cos(math.tau * k / 5), deep * 0.6 * math.sin(math.tau * k / 5), tall)), 0.022, petals, k)
    return made


def built(scene, horse, rig, root=None, cloth_colour=None, leather=None, style='wars', hands=None, trim=None):
    """The whole tack on the horse as it stands. `root` the horse's empty (the saddle and
    bridle follow it), `hands` the rider's hands (the reins go to them), `style` wars or show."""
    show = style == 'show'
    cloth_colour = cloth_colour or (colour('show-cloth') if show else colour('cloth'))
    leather = leather or (colour('show-leather') if show else colour('leather'))
    trim = trim or colour('trim')
    looks = {'leather': toned('leather', leather, 0.38), 'stitch': toned('stitch', colour('stitch'), 0.6),
             'brass': toned('brass', colour('brass'), 0.28), 'cloth': toned('cloth', cloth_colour, 0.65),
             'trim': toned('trim', trim, 0.40)}
    point, tree = pal_ride.surface(horse)
    seat, _ = pal_ride.back(point, tree)
    half, before, after, lift, rise, thick = (float(cell) for cell in told('saddle'))
    cloth_half, cloth_after, _ = (float(cell) for cell in told('cloth-size'))
    y0, y1 = seat.y - before - 0.06, seat.y + cloth_after
    made = cloth(scene, seat, tree, cloth_colour, trim, cloth_half, y0, y1, 'tack-cloth', looks)
    # Star panels on the cloth's rear corners (the client's drawing of the horse tack).
    outer, inner, points = number('star', 0), number('star', 1), int(number('star', 2))
    for side, sign in (('L', 1.0), ('R', -1.0)):
        x = sign * (cloth_half - 0.085)
        y = y1 - 0.10
        hit = down(tree, x, y, seat.z + 2.0)
        z = (hit.z if hit is not None else seat.z - 0.15) + 0.018
        held = bmesh.new()
        star(held, Vector((x, y, z)), outer, inner, points)
        panel = placed(scene, 'tack-star-%s' % side, held, [looks['trim']])
        solid = panel.modifiers.new('thick', 'SOLIDIFY')
        solid.thickness = 0.002
        made.append(panel)
    made += saddle(scene, seat, tree, cloth_colour, trim, 'tack', looks)
    made += bridle(scene, rig, tree, 'tack', looks, hands, seat, show)
    if show:
        made += show_ribbons(scene, horse, rig, 'tack-show', looks)
        made += basket(scene, seat, tree, 'tack-show', looks)
    for thing in made:
        parented(thing, root)
    front, hind, cuff = (float(cell) for cell in told('boot'))
    made += leg_boots(scene, rig, 'tack', looks, hind, front, cuff)
    return {'all': made, 'seat': seat, 'cloth': cloth_colour}