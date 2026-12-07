"""A garment's pile (a look table's `pile` rows): its surface raised in soft, uneven tufts, as fur
stands off its skin (the client's fur coats, 5 December 2026: smooth, the coat read as knitwear).
Blender's own Displace, by a cloud noise, along the garment's faces after the rig bends it, so
the tufts move with the coat; what keeps it out of her comes after (settle.py).

    pile  name  deep  grain
        the garment `name` raised by up to `deep` (metres) about its own surface, in tufts about
        `grain` (metres) across.
"""
import bpy

import table

ROW = 'pile'
NAME = 'pile'     # the modifier's name
TEXTURE = 'pile-%s'  # the noise's name, by garment


def raised(garment, look):
    """Every garment of a look with a `pile` row given its tufts, in place in `garment` (a name
    to the thing). How many."""
    count = 0
    for name, deep, grain in table.of(table.rows(look), ROW):
        if name not in garment:
            continue
        noise = bpy.data.textures.get(TEXTURE % name) or bpy.data.textures.new(TEXTURE % name, 'CLOUDS')
        noise.noise_scale, noise.noise_depth = float(grain), 2
        mod = garment[name].modifiers.new(NAME, 'DISPLACE')
        mod.texture, mod.strength, mod.mid_level, mod.texture_coords = noise, float(deep), 0.5, 'LOCAL'
        count += 1
        print('pile: %s in tufts up to %.0f mm' % (name, 1000 * float(deep)), flush=True)
    return count
