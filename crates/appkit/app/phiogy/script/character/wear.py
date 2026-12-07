"""A look worn and pictured: the singer's character dressed in a look table (beads.tsv,
wand.tsv, any written as singer.tsv is) - her neck closed where the file's necklace would hide
it (seam.py), her shells (sheath.py) and wraps (wrap.py: a skirt that hangs across from leg to
leg; pearl_strand.py: pearls round her neck; tiara.py: a tiara on her head) cut to shape as soon as they are made, before their beads or studs are laid (fringe.py:
strands, slits, straps, a bare back) - and pictured in moves of a table written as act.tsv is (act, a pose's own table), from every side
singer.py pictures, in the colourways asked.

    python -I wear.py look [move ...] [--pose table] [--way colourway ...]

Pictures land where singer.py puts them: the work folder's `singer/<way>/<move>-<view>.png`."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

KEPT = ('prop-', 'stud-')  # what keeps its shape (prop.py) and the studs laid on it (stud.py)
WRIST = 'DEF-hand'   # the bones a prop worn at her wrist rides


def dressed(look):
    """The character dressed in a look from now on: its table worn (singer.wearing) and its
    shells cut to shape as sheath.py makes them (fringe.py). What to call to undo the cutting."""
    import fringe
    import sheath
    import singer
    import pearl_strand
    import pile
    import stripe
    import tiara
    import wrap
    singer.wearing(look)
    whole = sheath.build

    def build(scene, rig, body):
        import bpy
        import seam
        moved, far = seam.closed(body, bpy.data.objects['skin'])
        print('seam: her neck closed, %d points of the body brought onto her skin, the furthest %.1f mm' % (moved, far * 1000), flush=True)
        garment = whole(scene, rig, body)
        garment.update(wrap.build(scene, rig, body, look))
        garment.update(pearl_strand.build(scene, rig, body, look))
        garment.update(tiara.build(scene, rig, body, look))
        fringe.sliced(garment, look)
        pile.raised(garment, look)
        return stripe.split(garment, look)
    sheath.build = build
    ready = singer.readied

    def readied():
        # Once she is dressed and only what is hers is drawn: everything she wears kept out
        # of her in any pose (settle.py: what rides her head, of her head), but the microphone her
        # fist closes on and her shoes (the skin they cover is left undrawn).
        import settle
        out = ready()
        hair = {one['key'] for one in out['source']['part'] if one['folder'] == 'hair'}
        head = [thing for thing in out['scene'].objects if thing.type == 'MESH' and not thing.hide_render and (thing.name == 'skin' or thing.name in hair)]
        worn = [made for made, slot, _ in out['parts'] if slot is not None and not made.name.startswith('prop-mike')]
        on_skin(worn, out['rig'], out['thing']['body'])
        count = settle.kept_out(worn, out['thing']['body'], head, out['rig'])
        print('settle: %d things she wears kept out of her (what rides her head out of her head\'s skin only), %d keepers' % (len(worn), count), flush=True)
        on.update(rig=out['rig'], body=out['thing']['body'], worn=worn)
        return out
    singer.readied = readied

    # Each move struck with her arms clear of what she wears (clear.py).
    import act
    import clear
    on, struck = {}, act.struck

    def cleared(rig, move, turn, staged=False):
        frame = struck(rig, move, turn, staged)
        if on and rig == on['rig']:
            import bpy
            bpy.context.view_layer.update()
            went = clear.cleared(rig, on['body'], on['worn'])
            if any(went.values()):
                print('clear: her arms swung out of what she wears, left %.0f, right %.0f degrees' % (went['L'], went['R']), flush=True)
        return frame
    act.struck = cleared

    def undone():
        sheath.build, singer.readied, act.struck = whole, ready, struck
    return undone


def on_skin(worn, rig, body):
    """What she wears at her wrists (a cuff, bangles, their studs: props riding a hand bone, as
    prop.py sets them in a hand's grip) bound instead to the skin nearest each of its points, arm bones and
    all, as a garment is (wrap.bound): riding her hand alone, it swung through her forearm as
    her wrist bent (clip.py)."""
    import settle
    import sheath
    import wrap
    # Once each (a thing of several looks, stacked bangles, is in `worn` once for each look).
    at_wrist = list({thing.name: thing for thing in worn if thing.name.startswith(KEPT) and (settle.ridden(thing) or '').startswith(WRIST)}.values())
    if not at_wrist:
        return
    skin, _, _ = sheath.rested(rig, body)
    for thing in at_wrist:
        thing.vertex_groups.clear()
        wrap.bound(thing, rig, body, skin, [v.co.copy() for v in thing.data.vertices], free=())
        print('wear: %s bound to the skin of her wrist' % thing.name, flush=True)


def held_none(pose, moves):
    """singer.miked wrapped so that a move its table says holds nothing (`hold <move> none`,
    as pose.py reads it) shows no microphone. What to call to undo it."""
    import act
    import pose as posed
    import table
    import singer
    shown = singer.miked
    every = act.moves(pose)
    empty = [every[name] for name in moves if any(cells[:3] == [posed.HOLD, name, 'none'] for cells in table.rows(pose))]

    def miked(parts, move):
        shown(parts, move)
        for made in {made for made, _, _ in parts if made.name.startswith('prop-mike')}:
            made.hide_render = made.hide_render or move in empty

    singer.miked = miked
    return lambda: setattr(singer, 'miked', shown)


def run(look, moves, pose, ways):
    import singer
    undone, unheld = dressed(look), held_none(pose, moves)
    try:
        singer.run(moves, ways, [], False, pose)
    finally:
        unheld()
        undone()


if __name__ == '__main__':
    words = sys.argv[1:]
    flag = lambda name: [w for k, w in enumerate(words) if k and words[k - 1] == name]
    plain = [w for k, w in enumerate(words) if not w.startswith('--') and not (k and words[k - 1].startswith('--'))]
    run(plain[0], plain[1:], (flag('--pose') or ['act'])[0], flag('--way'))
