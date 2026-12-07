"""A garment in bands of colour (a look table's `stripe` rows): its faces parted into level
bands, each band a thing of its own, so each takes a look of its own (the rainbow bandage dress
of the client's runway pictures, 5 December 2026). A band's edge may dip to a V before her and
behind her (a chevron).

    stripe  name  wide  dip  count  start
        the garment `name` in bands `wide` (metres) from the height `start` up (at rest; one
        start for garments whose bands run on from each other: a top and a skirt); each band's
        edge `dip` lower at her middle for each metre out to her side; `count` bands, then
        round again.
        Band k is the thing `<name>-<k>`, looked as `look <name>-<k> <look>` says.

The bands are the garment cut apart where it lies, bending as it bent; the garment itself is
taken away (moved aside out of her scene's things: kept in the file's data, never drawn).
"""
import math

import bmesh
import bpy

import table

ROW = 'stripe'


def designs(look):
    """A look's striped garments: name to band width, dip and count."""
    return {name: (float(wide), float(dip), int(count), float(start)) for name, wide, dip, count, start in table.of(table.rows(look), ROW)}


def band(at, start, wide, dip, count):
    """Which band a place on a garment is in (an edge lower before her middle than at her
    sides: a V)."""
    return int(math.floor((at.z - start - dip * abs(at.x)) / wide)) % count


def parted(thing, wide, dip, count, start):
    """A garment parted into its bands: a thing for each band that has faces."""
    world = thing.matrix_world
    mesh = thing.data
    which = [band(world @ face.center, start, wide, dip, count) for face in mesh.polygons]
    out = []
    for k in range(count):
        if k not in which:
            continue
        made = thing.copy()
        made.data = mesh.copy()
        made.name = made.data.name = '%s-%d' % (thing.name, k)
        for scene in thing.users_scene:
            scene.collection.objects.link(made)
        cut = bmesh.new()
        cut.from_mesh(made.data)
        cut.faces.ensure_lookup_table()
        bmesh.ops.delete(cut, geom=[face for face in cut.faces if which[face.index] != k], context='FACES')
        cut.to_mesh(made.data)
        cut.free()
        out.append((k, made))
    return out


def split(garment, look):
    """Every striped garment of a look parted into its bands, in place in `garment` (a name to
    the thing, as sheath.build gives them): the garment out, its bands in."""
    for name, (wide, dip, count, start) in designs(look).items():
        if name not in garment:
            continue
        whole = garment.pop(name)
        for k, made in parted(whole, wide, dip, count, start):
            garment['%s-%d' % (name, k)] = made
        for scene in list(whole.users_scene):
            scene.collection.objects.unlink(whole)
        whole.hide_render = True  # never drawn nor met (clip.py reads every thing not hidden)
        print('stripe: %s in %d bands %.0f mm wide' % (name, count, 1000 * wide), flush=True)
    return garment
