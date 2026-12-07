"""The jewels our own tables make (item.tsv's `made` rows: lobe.tsv's earrings, rope.tsv's
necklaces, cuff.tsv's cuffs, crown.tsv's tiaras, pin.tsv's brooches), each written loose as
an item for item.py to finish into a file of its own. An earring is made on its own, hanging
from the origin; the rest are made for the character as it stands in its own file's clothing,
feet flat - a necklace lies on that body, a cuff round that wrist."""
import bpy

import colourway
import crown
import cuff
import heel
import item
import lobe
import pin
import rope
import table

WORN = {'rope': rope, 'cuff': cuff, 'crown': crown, 'pin': pin}  # the tables whose things are made on the character


def names():
    """Every jewel of the `made` tables: its name to its table."""
    found = {}
    for (word,) in table.of(table.rows('item'), 'made'):
        for name in ([row[0] for row in table.of(table.rows('lobe'), 'lobe')] if word == 'lobe' else WORN[word].designs()):
            found[name] = word
    return found


def kept(wanted):
    """Each jewel wanted, made and written loose: a collection of its name holding it."""
    source = table.source()
    bpy.ops.wm.open_mainfile(filepath=str(source['work'] / 'character-set.blend'), load_ui=False)
    scene, rig = bpy.context.scene, bpy.data.objects[source['rig']]
    colourway.stand(rig)
    heel.stood(rig, 0.0)
    thing = {one['key']: bpy.data.objects[one['key']] for one in source['part']}
    (material, glass), metal, known = lobe.looks(), lobe.metals(), names()
    parts = {name: (parts, metal.get(family, 'silver')) for name, family, parts in table.of(table.rows('lobe'), 'lobe')}
    on = {'rope': rope.on()[0], 'cuff': cuff.on(), 'crown': crown.on(), 'pin': rope.on()[0]}
    for one in wanted:
        name, word = one['name'], known[one['name']]
        if word == 'lobe':
            made = lobe.built(scene, name, parts[name][0], material, glass, parts[name][1])
        else:
            made = WORN[word].worn_on(scene, name, [thing[key] for key in on[word]], rig, material, *(() if word == 'cuff' else (glass,)))
        holder = bpy.data.collections.new(name)
        scene.collection.objects.unlink(made)
        holder.objects.link(made)
        out = item.loose(name)
        out.parent.mkdir(parents=True, exist_ok=True)
        bpy.data.libraries.write(str(out), {holder}, fake_user=True, compress=True)
        bpy.data.collections.remove(holder)
        print('item: %s made' % name, flush=True)
