"""Acro Lady's signature heel, the highest heel of all time (she believes, and the figures
agree): a pump built on her own feet as they stand turned - a heel cup, low sides, a pointed
box closed over her toes, a thin sole following her foot, and a stiletto pin from the heel
seat to the ground. Her feet are turned 52 degrees about their balls (heel.py's own control;
the steepest designer turn of heel-fit.tsv is 47.14, and the house allows 60), so her heel
stands higher off the ground than any shoe of the study. A shoe a foot, each riding its own
foot bone as the fitted heels do, taking the wearer's colour whole (heel.coloured reads the
`tint` mark), the skin it closes over left undrawn (`under-lady-heel`). Built fresh on her in
whatever file is open; nothing is read from a designer's file and nothing is written to one."""
import math

import bpy
from mathutils import Vector

import heel
import sheath

NAME = 'lady-heel'
TURN = 52.0    # degrees her feet are turned: past every design of heel-fit.tsv
SPARE = 0.004  # metres off her skin the wall lies
SOLE = 0.0045  # the sole's thickness under her foot
CUP = 0.065    # the heel cup's height over the sole at her heel's back (clamped under the ankle)
PLATE = 0.010  # the bare sole plate along the waist (the instep stays open, as a pump's)
VAMP = 0.042   # the most the vamp stands over the sole: it closes over the toes, never the instep
BOX = 0.52     # the toe box's width as a share of the foot's there (a pointed box)
SQUARE = 0.62  # the sections' squareness (1 an ellipse, lower flatter under the sole)
ALONG = 26     # sections along the foot
ROUND = 20     # points round a section
PIN = 11       # rings down the pin
SIDES = {'L': 1, 'R': -1}


def eased(share):
    return share * share * (3 - 2 * share)


def stations(points, side, joint):
    """The shoe's stations on a posed foot, heel back to toe tip: (y, middle x, half width,
    bottom, top) each; and the foot's ground. The top is read off how high the underside
    stands there: the cup wraps the raised heel column, only the sole plate follows the
    arch - the instep stays bare, as a pump leaves it - and the vamp closes over the flat
    of the ball and the toes."""
    foot = [p for p in points if p.x * side > 0 and p.z < joint.z + 0.02]
    back, tip = max(p.y for p in foot), min(p.y for p in foot)
    long, ground = back - tip, min(p.z for p in foot)
    raw = []
    for k in range(ALONG):
        share = k / (ALONG - 1)
        y = back + SPARE - share * (long + 3 * SPARE)
        near = [p for p in foot if abs(p.y - y) < long / ALONG * 1.6] or foot
        left, right = min(p.x for p in near), max(p.x for p in near)
        middle, half = (left + right) / 2, (right - left) / 2 + SPARE
        if share < 0.08:
            half *= 0.72 + 0.28 * math.sin(math.pi * min(share / 0.16, 0.5))
        half *= 1.0 - (1.0 - BOX) * eased(max(0.0, (share - 0.80) / 0.20))
        raw.append((y, middle, half, min(p.z for p in near) - SOLE, max(p.z for p in near)))
    seat = max(bottom for _, _, _, bottom, _ in raw)
    out = []
    for y, middle, half, bottom, high in raw:
        drop = (bottom - ground) / max(seat - ground, 1e-6)
        closed = min(max(high - bottom + SPARE, PLATE), VAMP)
        top = bottom + PLATE
        top += (CUP - PLATE) * eased(min(max((drop - 0.60) / 0.40, 0.0), 1.0))
        top += (closed - PLATE) * eased(min(max((0.15 - drop) / 0.15, 0.0), 1.0))
        out.append((y, middle, half, bottom, min(top, joint.z - 0.012)))
    return out, ground


def walled(told):
    """The wall of the shoe over its stations: points and faces, the ends capped."""
    at, faces = [], []
    for y, middle, half, bottom, top in told:
        for j in range(ROUND):
            turn = 2 * math.pi * j / ROUND
            across = math.copysign(abs(math.cos(turn)) ** SQUARE, math.cos(turn))
            up = math.copysign(abs(math.sin(turn)) ** SQUARE, math.sin(turn))
            at.append(Vector((middle + across * half, y, (bottom + top) / 2 + up * (top - bottom) / 2)))
    for k in range(ALONG - 1):
        for j in range(ROUND):
            a, b = k * ROUND + j, k * ROUND + (j + 1) % ROUND
            faces.append((a, b, b + ROUND, a + ROUND))
    faces += [tuple(range(ROUND))[::-1], tuple((ALONG - 1) * ROUND + j for j in range(ROUND))]
    return at, faces


def pinned(at, faces, told, ground):
    """The stiletto pin added to the shoe, in place: from the heel seat down to the ground,
    drawn in as it falls, a small flare at its foot, capped under. The pin's height."""
    y, middle, _, bottom, _ = told[2]
    seat = Vector((middle, y, bottom + 0.002))
    drop = seat.z - ground
    base = len(at)
    for k in range(PIN):
        share = k / (PIN - 1)
        r = 0.011 - (0.011 - 0.0055) * eased(min(share / 0.85, 1.0))
        if share > 0.92:
            r = 0.0055 + (0.0070 - 0.0055) * (share - 0.92) / 0.08
        z = seat.z - drop * share
        at.extend(Vector((seat.x + r * math.cos(2 * math.pi * j / ROUND), seat.y + r * math.sin(2 * math.pi * j / ROUND), z)) for j in range(ROUND))
    for k in range(PIN - 1):
        for j in range(ROUND):
            a, b = base + k * ROUND + j, base + k * ROUND + (j + 1) % ROUND
            faces.append((a, b, b + ROUND, a + ROUND))
    faces.append(tuple(base + (PIN - 1) * ROUND + j for j in range(ROUND))[::-1])
    return drop


def thing(scene, rig, name, side, at, faces):
    """The shoe as a thing in the scene, riding its foot's bone where it stands."""
    import bmesh
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(p) for p in at], [], faces)
    held = bmesh.new()
    held.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(held, faces=held.faces)
    held.to_mesh(mesh)
    held.free()
    mesh.materials.append(None)
    mesh.polygons.foreach_set('use_smooth', [True] * len(faces))
    mesh.update()
    made = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(made)
    smooth = made.modifiers.new('round', 'SUBSURF')
    smooth.levels = smooth.render_levels = 1
    made['tint'], made['folder'], made['heel'] = [0], 'clothing', NAME
    bpy.context.view_layer.update()
    was = made.matrix_world.copy()
    made.parent, made.parent_type, made.parent_bone = rig, 'BONE', 'DEF-foot.%s' % side
    bpy.context.view_layer.update()
    made.matrix_world = was
    return made


def covered(body, told, side, joint):
    """The body's points this side's shoe closes over, as she stands in it: under the wall's
    top at their own station, over its sole."""
    at = sheath.shown(body)[0]
    out = []
    for v in body.data.vertices:
        p = at[v.index]
        if p.x * side <= 0 or p.z > joint.z:
            continue
        y_, _, _, bottom, top = min(told, key=lambda station: abs(station[0] - p.y))
        if abs(p.y - y_) < 0.03 and bottom - 0.002 < p.z < top - 0.0035:
            out.append(v.index)
    return out


def build(scene, rig, body):
    """Both shoes on her feet as they stand turned her own way, the skin under them left
    undrawn, her turn registered with the heels (heel.TURN). The parts to colour:
    (thing, None, 'heel') each, as singer.py colours a worn shoe."""
    heel.masked(body)
    heel.TURN[NAME] = TURN
    heel.stood(rig, TURN)
    points = sheath.shown(body)[0]
    steepest = max(fit['turn'] for fit in heel.fits().values())
    parts, under, drops = [], [], []
    for side, sign in SIDES.items():
        joint = heel.ankle(rig, side)
        told, ground = stations(points, sign, joint)
        at, faces = walled(told)
        drops.append(pinned(at, faces, told, ground))
        made = thing(scene, rig, heel.keys(NAME)[sign < 0], side, at, faces)
        parts.append((made, None, 'heel'))
        under += covered(body, told, sign, joint)
    body.vertex_groups.new(name='under-%s' % NAME).add(sorted(set(under)), 1.0, 'REPLACE')
    heel.under(body, NAME)
    print('lady-heel: feet turned %.1f deg (the study\'s steepest %.1f); her pin stands %.3f m, %.3f m - the highest heel of the house' % (TURN, steepest, *drops), flush=True)
    return parts
