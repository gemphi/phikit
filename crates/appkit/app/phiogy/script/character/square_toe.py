"""The square-toe generation (data/character/square-toe.tsv): heel.tsv's own shoes with their
rounded fronts cut square, made as new `heel` rows beside the first generation. Nothing of the
original shoe files is written, and heel-fit.tsv (which heel_measure.py owns) is only read.

    python -I square_toe.py boots     the two square-toe shoes alone, three sides each
    python -I square_toe.py look      drape-v2 and wrapset-v2 on the character
"""
import shutil
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import colourway
import heel
import stage
import table

OUT = Path(r'C:\Users\phiac\Workspace\gemphi\_temp\kiro-assets\fashion\square-toe')
ONLY = None
ORDER = []


def wanted():
    return {name: float(share) for name, share in table.of(table.rows('square-toe'), 'square')}


def squared(whole, share):
    """The shoe's rounded front cut off square: the toe beyond `share` of its length is
    removed and the section closed flat. The rest of the shoe is untouched."""
    points = heel.points(whole)
    ys = [p.y for p in points]
    front, back = min(ys), max(ys)
    cut = front + share * (back - front)
    world = whole.matrix_world
    local = world.inverted()
    held = bmesh.new()
    held.from_mesh(whole.data)
    result = bmesh.ops.bisect_plane(held, geom=held.verts[:] + held.edges[:] + held.faces[:],
                                    plane_co=local @ Vector((0.0, cut, 0.0)),
                                    plane_no=(world.to_3x3().transposed() @ Vector((0.0, 1.0, 0.0))).normalized(),
                                    clear_inner=True, clear_outer=False)
    edges = [one for one in result['geom_cut'] if isinstance(one, bmesh.types.BMEdge)]
    bmesh.ops.holes_fill(held, edges=edges)
    bmesh.ops.recalc_face_normals(held, faces=held.faces)
    held.to_mesh(whole.data)
    whole.data.update()
    held.free()
    return cut, len(edges)


def install():
    """heel.build with the square-toe designs made as it loads them: their fit is the original
    shoe's (heel-fit.tsv is only read), and the cut is the only difference."""
    known = wanted()
    original_designs, original_joined, original_fits = heel.designs, heel._joined, heel.fits
    counter = {'index': 0}

    def designs():
        found = original_designs()
        if ONLY is not None:
            found = [design for design in found if design['name'] in ONLY]
        ORDER[:] = [design['name'] for design in found]
        counter['index'] = 0
        return found

    def joined(file, collections, cut=None):
        index = counter['index']
        counter['index'] += 1
        whole = original_joined(file, collections, cut)
        name = ORDER[index] if index < len(ORDER) else None
        if name in known:
            at, edges = squared(whole, known[name])
            print('square-toe: %s cut at y %.4f, %d cut edges closed' % (name, at, edges), flush=True)
        return whole

    def fits():
        found = original_fits()
        for name in known:
            base = name.replace('-square', '')
            if base in found and name not in found:
                found[name] = dict(found[base])
        return found

    heel.designs, heel._joined, heel.fits = designs, joined, fits


def only(*names):
    global ONLY
    ONLY = set(names) if names else None


def boots():
    """The square-toe shoes built on the character, then pictured alone from three sides."""
    install()
    only('ankle-13-square', 'heel-13-square')
    source = table.source()
    bpy.ops.wm.open_mainfile(filepath=str(source['work'] / 'character-set.blend'), load_ui=False)
    scene = bpy.context.scene
    rig = bpy.data.objects[source['rig']]
    colourway.stand(rig)
    heel.stood(rig, 0.0)
    body = bpy.data.objects['body']
    heel.build(scene, rig, body)
    eye, lamps = stage.staged(scene, 1200, 128, 85)
    out = OUT
    out.mkdir(parents=True, exist_ok=True)
    made = []
    for name in ('ankle-13-square', 'heel-13-square'):
        things = [bpy.data.objects[key] for key in heel.keys(name)]
        for thing in scene.objects:
            thing.hide_render = thing not in things and thing not in lamps and thing is not eye
        for thing in things:
            heel.coloured(thing, '#202024')
        points = [p for thing in things for p in heel.points(thing)]
        centre, reach = stage.framed(points)
        for view, way in (('front', Vector((0.0, -1.0, 0.12))), ('outer', Vector((1.0, 0.0, 0.18))), ('quarter', Vector((0.72, -0.62, 0.32)))):
            stage.lit(eye, lamps, centre, reach, way, near=stage.REACH / reach)
            scene.render.filepath = str(out / ('%s-%s.png' % (name, view)))
            bpy.ops.render.render(write_still=True)
            print('square-toe: %s %s' % (name, view), flush=True)
        made.append(name)
    # A copy of the generation's table beside the pictures.
    shutil.copy2(Path(__file__).resolve().parents[2] / 'data' / 'character' / 'square-toe.tsv', out / 'square-toe.tsv')
    print('square-toe: %s' % out, flush=True)


def look():
    """The new look tables on the character (drape-v2, wrapset-v2), copied to kiro-assets."""
    import place
    import vogue
    import wear
    install()
    wear.run('drape-v2', ['wand-8', 'wand-5', 'wand-6', 'wand-7'], 'pose/wand', ['gold-square'])
    vogue.TABLE = 'vogue-v2'
    vogue.run('wrapset-v2')
    work = place.of('look')
    for way in ('gold-square', 'wrap-lilac-square', 'wrap-gold-square', 'wrap-green-square',
                'wrap-green-rose-square', 'wrap-blue-rose-square', 'wrap-green-gown-square',
                'wrap-blue-gown-square', 'wrap-lilac-gown-square'):
        source = work / way
        if source.exists():
            target = OUT / ('look-' + way)
            target.mkdir(parents=True, exist_ok=True)
            for picture in source.glob('*.png'):
                shutil.copy2(picture, target / picture.name)
            print('square-toe: %s -> %s' % (way, target), flush=True)
    print('square-toe: looks rendered and copied', flush=True)


if __name__ == '__main__':
    match sys.argv[1:]:
        case ['boots']:
            boots()
        case ['look']:
            look()
        case _:
            raise SystemExit(__doc__)