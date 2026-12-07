"""The prince and his princess: Haug Fella and his partner (the singer session's partner.py,
called as it is - phigal-14 in her crystal top - with Haug brought in from his own file,
pal/cast/haug.blend, in his embrace and his own colours). Only where the pictures go is
this file's own: the work folder's pal/prince, so the singer session's pictures stay theirs.
With `coat` she wears the phipal ladies' look over her own (pal_lady.py), as she stands,
before he is brought in; those pictures go to pal/prince-coat.

    python -I pal_prince.py [coat]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pal
import partner


def embraced(her_rig, her_body):
    """His arm round her, by measure: he comes in as he stands in his own file, his arm at the
    angles of his stance, wherever she stands - so his hand went through her (4 Dec); laid on
    her shoulder by the wrist alone, his fingers then ran on through her neck. Now his right
    hand lies round the back of her waist (`embrace-hand`: at which of her bones, how far
    behind it and over it, how far off her skin), pushed out until it clears her skin, his
    fingers along her back away from him, his elbow bent behind and below; his arm turned to
    reach it (two bones and the hand). His stance's action is let go first, so his other bones
    keep the stance."""
    import math
    import bpy
    import sheath
    import pal_rig
    import table
    from mathutils import Vector, kdtree
    bone, *cells = table.one(pal.rows(), 'embrace-hand')
    behind, up, clear, pole_behind, pole_down = (float(cell) for cell in cells)
    his = next(thing for thing in bpy.context.scene.objects if thing.type == 'ARMATURE' and thing is not her_rig and 'DEF-forearm.R' in thing.pose.bones)
    if his.animation_data:
        his.animation_data.action = None
    bpy.context.view_layer.update()
    world = his.matrix_world
    shoulder = world @ his.pose.bones['DEF-upper_arm.R'].head
    elbow_was, hand_was = world @ his.pose.bones['DEF-forearm.R'].head, world @ his.pose.bones['DEF-hand.R'].head
    upper, fore = (elbow_was - shoulder).length, (hand_was - elbow_was).length
    turn = her_rig.matrix_world.to_3x3()
    ahead = (turn @ Vector((0.0, -1.0, 0.0))).normalized()
    across = (turn @ Vector((1.0, 0.0, 0.0))).normalized()
    middle = her_rig.matrix_world @ her_rig.pose.bones[bone].head
    if across.dot(middle - shoulder) < 0:
        across = -across  # along her back, away from him
    point, normal, _ = sheath.shown(her_body)
    tree = kdtree.KDTree(len(point))
    for index, at in enumerate(point):
        tree.insert(at, index)
    tree.balance()
    hand = middle - ahead * behind + Vector((0.0, 0.0, up))
    for _ in range(6):
        skin, index, far = tree.find(hand)
        if far >= clear:
            break
        hand = skin + normal[index].normalized() * clear
    reach = min((hand - shoulder).length, (upper + fore) * 0.999)
    way = (hand - shoulder).normalized()
    hand = shoulder + way * reach
    pole = -ahead * pole_behind - Vector((0.0, 0.0, pole_down))
    bend = (pole - way * pole.dot(way)).normalized()
    along = (upper * upper - fore * fore + reach * reach) / (2 * reach)
    elbow = shoulder + way * along + bend * math.sqrt(max(upper * upper - along * along, 0.0))
    into = world.to_3x3().inverted()
    pal_rig.aimed(his, {'DEF-upper_arm.R': into @ (elbow - shoulder), 'DEF-forearm.R': into @ (hand - elbow), 'DEF-hand.R': into @ across})
    bpy.context.view_layer.update()
    landed = world @ his.pose.bones['DEF-hand.R'].head
    tip = world @ his.pose.bones['DEF-hand.R'].tail
    print('pal_prince: his hand round the back of her waist at (%.3f %.3f %.3f), %.0f mm off her skin, its end %.0f mm off (it was at (%.3f %.3f %.3f), %.0f mm)' % (
        *landed, 1000 * tree.find(landed)[2], 1000 * tree.find(tip)[2], *hand_was, 1000 * tree.find(hand_was)[2]), flush=True)


def placed():
    """partner.py's own steps, his arm then laid round her by measure (embraced())."""
    held = {}
    made, beside = partner.dressed, partner.beside

    def dressed():
        held['ready'] = made()
        return held['ready']

    def beside_her(scene, ground):
        done = beside(scene, ground)
        embraced(held['ready']['rig'], held['ready']['thing']['body'])
        return done
    partner.dressed, partner.beside = dressed, beside_her


def viewed():
    """The pose from five ways (the client, 4 Dec: "this pose needs a total of 5 perspectives"):
    partner.py's own shots, its front picture in place of its one, as `prince-shot` rows of
    pal.tsv say - and, once taken, the five on one sheet (`views.jpg`)."""
    import table
    theirs = partner.rows
    mine = table.of(pal.rows(), 'prince-shot')
    kept = {cells[0] for cells in table.of(pal.rows(), 'prince-keep')}

    def rows():
        return [row for row in theirs() if row[0] != 'shot' or row[1] in kept] + [['shot', *cells] for cells in mine]
    partner.rows = rows
    return [cells[0] for cells in mine]


def sheeted(names):
    """The views side by side, each named under it, on the ground's colour."""
    from PIL import Image, ImageDraw
    tiles = [Image.open(partner.folder() / ('%s.jpg' % name)).convert('RGB') for name in names]
    scale = 0.5
    tiles = [tile.resize((int(tile.width * scale), int(tile.height * scale))) for tile in tiles]
    page = Image.new('RGB', (sum(tile.width for tile in tiles), tiles[0].height + 40), tiles[0].getpixel((5, 5)))
    pen = ImageDraw.Draw(page)
    x = 0
    for name, tile in zip(names, tiles):
        page.paste(tile, (x, 0))
        pen.text((x + 12, tile.height + 12), name, fill=(60, 60, 66))
        x += tile.width
    out = partner.folder() / 'views.jpg'
    page.save(out, quality=90)
    print('pal_prince: %s' % out, flush=True)


def coated():
    """partner.py's own steps, with her coat made on her once she is posed (just before he
    is brought in beside her)."""
    import pal_lady
    import sheath
    held = {}
    made, beside = partner.dressed, partner.beside

    def dressed():
        held['ready'] = made()
        return held['ready']

    def coated_beside(scene, ground):
        done = beside(scene, ground)  # he comes in and she takes his arm first: the coat is made on her as she then stands (made before, its sleeve cut through her moved arm, 4 Dec)
        ready = held['ready']
        body = ready['thing']['body']
        pal_lady.dressed(scene, ready['rig'], body, sheath.shown(body))
        return done
    partner.dressed, partner.beside = dressed, coated_beside


if __name__ == '__main__':
    match sys.argv[1:]:
        case []:
            partner.folder = lambda: pal.folder() / 'prince'
            placed()
        case ['coat']:
            partner.folder = lambda: pal.folder() / 'prince-coat'
            placed()
            coated()
        case _:
            raise SystemExit(__doc__)
    names = viewed()
    partner.run()
    sheeted(names)
