"""Clipping caught on Acro Lady, by measure and in every move a look is worn in - not by eye.

clip.py is the house's validator (the client, 4 December 2026: "create a validator that
always catches clipping"): her skin met triangle against triangle with everything she wears,
and (outer.py) a shell coming through a garment wrapped over it. It runs a look as singer.py
does; her looks are pictured through the vogue machinery (vogue.py: outlines cut, seats, her
arms kept clear), so here the same check is made inside that machinery, on the very garments
her pictures show - and one more is added to it: a shell through another shell (a top
through the trousers it is tucked into, a belt through the tee under it), which neither of
the two looks for.

    py -3.13 -I script/character/lady.py check [look ...]
        every look (or the looks named) in each of its `worn` moves: each clip said
        (`clip:` lines), the clipped faces pictured in the colour that stands out on each
        garment (acro-lady/clip/<look>-<move>-<view>.png), every clip in
        acro-lady/clip/<look>-<move table>.tsv. It ends with the looks that clip, and
        fails (exit 1) if any does.

The shared files (clip.py, outer.py, vogue.py, singer.py) are only called."""
import itertools
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lady
import table

SHELL = 'sheath-'   # what lies on her skin (clip.py's shells)
HEAD = 'DEF-spine.006'  # the bone a thing worn on her head is set on (a look's `set` rows)


def shelled(clips, faces, worn):
    """Every shell through another shell, as she now stands, added to what clip.met gave:
    (shell, the shell it crosses, how many of its triangles, their middle). A shell's own
    edge, laid down onto her on purpose, is not counted on either (clip.edged)."""
    import clip
    from mathutils import Vector
    shells = [thing for thing in worn if thing.name.startswith(SHELL)]
    shapes = {thing.name: clip.drawn(thing) for thing in shells}
    trees = {name: clip.tree(shape) for name, shape in shapes.items()}
    edges = {name: clip.edged(shape) for name, shape in shapes.items()}
    for one, other in itertools.combinations(shells, 2):
        mine, theirs = shapes[one.name], shapes[other.name]
        crossed = {a for a, b in trees[one.name].overlap(trees[other.name]) if mine['triangles'][a][1] not in edges[one.name] and theirs['triangles'][b][1] not in edges[other.name]}
        if not crossed:
            continue
        faces.setdefault(one.name, set()).update(mine['triangles'][a][1] for a in crossed)
        middle = sum((sum((mine['points'][v] for v in mine['triangles'][a][0]), Vector()) / 3 for a in crossed), Vector()) / len(crossed)
        clips.append((one.name, other.name, len(crossed), middle))


def checking(pictured, folder, found):
    """singer.run, each move checked as it is struck and pictured into the check folder
    (as clip.run does it, inside what vogue.run has set up). `found`: look to the moves
    that clip, filled as it goes."""
    def out(moves, ways, views, staged=False, pose='act'):
        import act
        import bpy
        import clip
        import colourway
        import outer
        import singer
        look, known = singer.LOOK, act.moves(pose)
        lobed = {'prop-' + cells[0] for cells in table.of(table.rows(look), 'set') if len(cells) > 2 and cells[2] == clip.LOBE}
        headwear = {'prop-' + cells[0] for cells in table.of(table.rows(look), 'set') if len(cells) > 1 and cells[1] == HEAD}
        rows, kept = ['# clip\tlook\tmove\tgarment\twhat goes through it\ttriangles\tx\ty\tz'], {}
        struck, render = act.struck, colourway.rendered

        def checked(rig, move, turn, staged=False):
            frame = struck(rig, move, turn, staged)
            source = table.source()
            if rig.name != source['rig']:
                return frame
            bpy.context.view_layer.update()
            name = next((key for key, one in known.items() if one == move), '?')
            hair = {one['key'] for one in source['part'] if one['folder'] == clip.HAIR}
            hers = [thing for thing in bpy.data.objects if thing.type == 'MESH' and not thing.hide_render and (thing.name in (clip.BODY, clip.SKIN) or thing.name in hair)]
            worn = [thing for thing in bpy.data.objects if thing.type == 'MESH' and not thing.hide_render and thing.name.startswith(clip.WORN) and not thing.name.startswith(clip.HELD)]
            clips, faces = clip.met(hers, worn, lobed)
            # What is set on her head (a hat, a comb, a plume) sits IN her hair and on her
            # head's skin: that meeting is how it is worn, said but not counted - her body
            # through a hat still is.
            in_hair = [one for one in clips if one[0] in headwear and (one[1] in hair or one[1] == clip.SKIN)]
            clips = [one for one in clips if one not in in_hair]
            for garment in {one[0] for one in in_hair} - {one[0] for one in clips}:
                faces.pop(garment, None)
            for garment in sorted({one[0] for one in in_hair}):
                print('worn: %s %s: the %s sits in her hair (%d triangles meet it), as it is worn' % (look, name, garment, sum(one[2] for one in in_hair if one[0] == garment)), flush=True)
            outer.added(clips, faces, worn)
            shelled(clips, faces, worn)
            clip.painted(worn, faces, kept)
            for garment, part, count, at in sorted(clips, key=lambda one: -one[2]):
                rows.append('\t'.join(['clip', look, name, garment, part, str(count), '%.3f' % at.x, '%.3f' % at.y, '%.3f' % at.z]))
                print('clip: %s %s: %s through the %s, %d triangles, at (%.3f, %.3f, %.3f)' % (look, name, part, garment, count, at.x, at.y, at.z), flush=True)
            if clips:
                found.setdefault(look, set()).add(name)
            else:
                print('clip: %s %s: nothing clips' % (look, name), flush=True)
            return frame

        def filed():
            path = Path(bpy.context.scene.render.filepath)
            bpy.context.scene.render.filepath = str(folder / ('%s-%s' % (look, path.name)))
            render()
        act.struck, colourway.rendered = checked, filed
        try:
            return pictured(moves, ways, views, staged, pose)
        finally:
            act.struck, colourway.rendered = struck, render
            (folder / ('%s-%s.tsv' % (look, Path(pose).name))).write_text('\n'.join(rows) + '\n', encoding='utf-8')
    return out


def run(names=()):
    """Every look of hers (or those named) checked in its worn moves. How many looks clip."""
    import place
    import singer
    import vogue
    lady.ready()
    singer.readied = lady.readied
    vogue.TABLE = 'lady'
    folder = place.of('check')
    folder.mkdir(parents=True, exist_ok=True)
    pictured, found = singer.run, {}
    singer.run = checking(pictured, folder, found)
    try:
        for name, way, *_ in lady.wardrobe():
            if names and way not in names:
                continue
            vogue.run(name)
            print('lady-check: %s: %s' % (way, 'clips in %s' % ', '.join(sorted(found[name])) if name in found else 'nothing clips in any of its moves'), flush=True)
    finally:
        singer.run = pictured
    print('lady-check: %d look(s) clip%s; pictures and tables in %s' % (len(found), (': %s' % ', '.join(sorted(found))) if found else '', folder), flush=True)
    return len(found)


def unpainted(path, green, apart):
    """The share (of 1) of a picture drawn in the pink a thing is given when its own picture
    could not be loaded (the renderer's pure magenta, lit): red and blue within `apart` of each
    other, green under `green` of them - no colour of the house's is so (Tornado Ice's green
    is 0.47 of its blue)."""
    import numpy
    from PIL import Image
    seen = numpy.asarray(Image.open(path).convert('RGBA'), dtype=float) / 255.0
    red, grn, blue, there = (seen[..., k] for k in range(4))
    top = numpy.maximum(red, blue)
    pink = (there > 0.5) & (top > 0.3) & (numpy.abs(red - blue) < apart * top) & (grn < green * top)
    return float(pink.sum()) / max(float((there > 0.5).sum()), 1.0)


def pictures():
    """Every picture of hers looked through for a thing drawn without its own picture (her
    skin pink from head to foot: the graphics card had no room for it, once, 8 December 2026,
    and eight cards were filed so). How many pictures are so - each is said."""
    import place
    green, apart, most = (float(cell) for cell in table.one(lady.rows(), 'unpainted'))
    lady.ready()
    found = [path for kind, pattern in (('look', '*/*.png'), ('sheet', '*.png'), ('show', 'episode/*.jpg')) for path in sorted(place.of(kind).glob(pattern))]
    bad = [(path, share) for path in found for share in [unpainted(path, green, apart)] if share > most]
    for path, share in bad:
        print('picture: %s: %.0f%% of it is drawn without its own picture (pink)' % (path, 100 * share), flush=True)
    print('lady-check: %d of %d pictures drawn without a picture of their own' % (len(bad), len(found)), flush=True)
    return len(bad)


if __name__ == '__main__':
    sys.exit(1 if run(sys.argv[1:]) else 0)
