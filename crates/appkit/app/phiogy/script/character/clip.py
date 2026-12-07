"""Clipping caught: in every move of a look, wherever her body passes through what she wears
(the client, 4 December 2026: "create a validator that always catches clipping ... we can't
launch if the clothing doesn't follow the bodies"). Each move is struck as singer.py strikes
it; then her skin as it is drawn (the body, without the skin a sheath leaves undrawn; her head;
her hair) is met triangle against triangle with everything she wears (wear.py's shells and
wraps, prop.py's props but the microphone her fist closes on). Any crossing is a clip, told by
the part of her that crosses (the bone it bends with) and the garment it crosses. A garment's
own edge, laid down onto her skin on purpose (sheath.py), is not counted; nor is an earring's
wire where it goes through the lobe it hangs from (PIERCE of its top); nor anything she wears
where her own skin goes through itself (a knee bent deep; an elbow bent deep inside its own
sleeve), which it cannot do better than - but never her arm through what is not on her arm: a
forearm pushed through a bodice into her side, a hand through a skirt into her hip, is a clip
whatever her skin does behind it (the client, 6 December 2026: "the hands are still sinking"); nor a shell's flat faces a millimetre or two into the very skin it
covers (fold.py). A shell coming through a garment wrapped over it is a clip too (outer.py).

    python -I clip.py look [move ...] [--pose table] [--way colourway ...]

Each move is pictured as singer.py pictures it, the clipped faces of what she wears in the
opposite hue of each garment's own colour:
the check folder (place.tsv: `singer/check/<look>-<move>-<view>.png`), and every clip in
`singer/check/<look>-<pose table>.tsv`. It ends with how many moves clip, and fails (exit 1) if any does."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

WORN = ('sheath-', 'wrap-', 'pearl-', 'tiara-', 'prop-')  # what she wears, by the start of its name
HELD = ('prop-mike',)                 # what her hand closes on, on purpose
HAIR = 'hair'                         # the source's folder of her hair
CLASH = (0.05, 1.0, 0.25, 1.0)        # a clipped face on what has no hue of its own (black, white, grey)
EDGE = 2                              # rings of a garment's faces from its own edge not counted
SKIN = 'skin'                         # her head's skin, which her ear lobes are of
BODY = 'body'                         # her body, as drawn
PIERCE = 0.006                        # metres of an earring's wire from its top that go through her lobe
ARM = ('upper_arm', 'forearm', 'hand', 'f_', 'thumb', 'palm')  # her arm, by its bones
LOBE = 'lobe'                       # how a prop hung from her ear lobes is set (prop.py's `set` rows)


def drawn(thing):
    """A thing as it is now drawn, but for its rounding (as sheath.shown reads her): its
    points, its triangles (three points' numbers and the face each is of), the evaluated mesh's
    points' groups."""
    import bpy
    # Its rounding turned off the while - and only then her scene made again, which is slow (a
    # look of beads took the best part of an hour of checks when every thing remade it twice).
    kept = [(mod, mod.show_viewport) for mod in thing.modifiers if mod.type == 'SUBSURF' and mod.show_viewport]
    for mod, _ in kept:
        mod.show_viewport = False
    if kept:
        bpy.context.view_layer.update()
    seen = thing.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = seen.to_mesh()
    mesh.calc_loop_triangles()
    points = [seen.matrix_world @ v.co for v in mesh.vertices]
    triangles = [(tuple(t.vertices), t.polygon_index) for t in mesh.loop_triangles]
    groups = [[(g.group, g.weight) for g in v.groups] for v in mesh.vertices]
    edges = [tuple(e.vertices) for e in mesh.edges]
    faces = [tuple(p.vertices) for p in mesh.polygons]
    seen.to_mesh_clear()
    for mod, on in kept:
        mod.show_viewport = on
    if kept:
        bpy.context.view_layer.update()
    return {'points': points, 'triangles': triangles, 'groups': groups, 'edges': edges, 'faces': faces}


def edged(shape):
    """The faces of a garment within EDGE rings of its own open edge."""
    count = {}
    for a, b in shape['edges']:
        key = (min(a, b), max(a, b))
        count[key] = 0
    for face in shape['faces']:
        for k in range(len(face)):
            a, b = face[k], face[(k + 1) % len(face)]
            count[(min(a, b), max(a, b))] = count.get((min(a, b), max(a, b)), 0) + 1
    near = {v for (a, b), n in count.items() if n == 1 for v in (a, b)}
    out = set()
    for _ in range(EDGE):
        ring = {index for index, face in enumerate(shape['faces']) if near.intersection(face)}
        out |= ring
        near |= {v for index in ring for v in shape['faces'][index]}
    return out


def tree(shape):
    from mathutils.bvhtree import BVHTree
    return BVHTree.FromPolygons(shape['points'], [t for t, _ in shape['triangles']], all_triangles=True)


def region(thing, shape, triangle):
    """The part of her a triangle of her is: the bone its points bend with most (her head,
    her hair, where the thing is no body)."""
    if thing.name != 'body':
        return thing.name
    names = {group.index: group.name for group in thing.vertex_groups}
    weight = {}
    for v in shape['triangles'][triangle][0]:
        for group, w in shape['groups'][v]:
            if names.get(group, '').startswith('DEF-'):
                weight[names[group]] = weight.get(names[group], 0.0) + w
    return max(weight, key=weight.get)[4:] if weight else 'body'


def tops(garment, shape):
    """Where a pair of earrings is hung from her lobes: the highest point of each (at rest,
    either side of her middle), as it is now drawn."""
    rest = garment.data.vertices
    out = []
    for side in (1, -1):
        mine = [v.index for v in rest if v.co.x * side > 0]
        if mine:
            out.append(shape['points'][max(mine, key=lambda index: rest[index].co.z)])
    return out


def pierced(garment, shape, triangle, hung):
    """A triangle of an earring where it goes through the lobe it hangs from (`hung`: the
    tops of it), on purpose."""
    from mathutils import Vector
    middle = sum((shape['points'][v] for v in shape['triangles'][triangle][0]), Vector()) / 3
    return any((middle - top).length < PIERCE for top in hung)


def unmasked():
    """Her body whole, as settle.py's stand-in has it (the skin under what she wears drawn
    too), shape and tree, or nothing where there is no stand-in."""
    import bpy
    import settle
    stand = bpy.data.objects.get(settle.STAND_IN)
    if stand is None:
        return {}
    shape = drawn(stand)
    return {'body': (shape, tree(shape))}


def met(hers, worn, lobed=()):
    """Every clip as she now stands: (garment, part of her, how many of the garment's
    triangles, their middle), and the garment's faces each clips at. `lobed`: the names of
    what hangs from her ear lobes, whose wire through her lobe is not counted."""
    import fold
    from mathutils import Vector
    out, faces = [], {}
    shaped = {thing.name: drawn(thing) for thing in hers}
    trees = {name: tree(shape) for name, shape in shaped.items()}
    whole = {}
    for garment in worn:
        shape = drawn(garment)
        shell = garment.name.startswith('sheath-')
        skip = edged(shape) if shell else set()
        hung = tops(garment, shape) if garment.name in lobed else []
        own = tree(shape)
        for thing in hers:
            found = {}
            pairs = own.overlap(trees[thing.name])
            if pairs and thing.name == BODY and not whole:
                whole.update(unmasked())
            bent = fold.folded(shaped[thing.name], trees[thing.name], {b for _, b in pairs}, whole.get('body') if thing.name == BODY else None) if pairs else set()
            cloth_names, skin_names = ({g.index: g.name for g in one.vertex_groups} for one in (garment, thing))
            on_arm = any(name.startswith(tuple('DEF-' + bone for bone in ARM)) for name in cloth_names.values())
            for mine, theirs in pairs:
                face = shape['triangles'][mine][1]
                if face in skip or (hung and thing.name == SKIN and pierced(garment, shape, mine, hung)):
                    continue
                part = region(thing, shaped[thing.name], theirs)
                if theirs in bent and (on_arm or not part.startswith(ARM)):
                    continue
                if shell and fold.faceted(shape, mine, cloth_names, shaped[thing.name], theirs, skin_names):
                    continue
                found.setdefault(part, set()).add(mine)
                faces.setdefault(garment.name, set()).add(face)
            for part, triangles in found.items():
                middle = sum((sum((shape['points'][v] for v in shape['triangles'][t][0]), Vector()) / 3 for t in triangles), Vector()) / len(triangles)
                out.append((garment.name, part, len(triangles), middle))
    return out, faces


def marked(garment):
    """The colour a garment's clipped faces are drawn in: its own colour's opposite hue, at
    full strength, so a clip stands out on any garment (red on a red dress was never seen);
    on a garment with no hue of its own, CLASH."""
    import bpy
    import colorsys
    own = next((slot.material.diffuse_color for slot in garment.material_slots if slot.material), (0.5, 0.5, 0.5, 1.0))
    hue, strength, _ = colorsys.rgb_to_hsv(*own[:3])
    colour = CLASH if strength < 0.2 else (*colorsys.hsv_to_rgb((hue + 0.5) % 1.0, 1.0, 1.0), 1.0)
    name = 'clip-%s' % garment.name
    made = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    made.diffuse_color = colour
    return made


def painted(worn, faces, kept):
    """The clipped faces of what she wears drawn in the colour that stands out on each
    (`marked`); the rest as they were (`kept`: each garment's faces' own slots, read the first
    time)."""
    for garment in worn:
        mesh = garment.data
        if garment.name not in kept:
            slots = [0] * len(mesh.polygons)
            mesh.polygons.foreach_get('material_index', slots)
            kept[garment.name] = slots
            mesh.materials.append(marked(garment))
        slot = len(mesh.materials) - 1
        mesh.polygons.foreach_set('material_index', [slot if index in faces.get(garment.name, ()) else own for index, own in enumerate(kept[garment.name])])
        mesh.update()


def run(look, moves, pose, ways):
    import bpy
    import act
    import colourway
    import outer
    import singer
    import table
    import wear
    undone, unheld = wear.dressed(look), wear.held_none(pose, moves)
    import place
    folder = place.of('check')
    folder.mkdir(parents=True, exist_ok=True)
    known = act.moves(pose)
    lobed = {'prop-' + cells[0] for cells in table.of(table.rows(look), 'set') if len(cells) > 2 and cells[2] == LOBE}
    rows, kept, now = ['# clip\tlook\tmove\tgarment\tpart of her\ttriangles\tx\ty\tz'], {}, {}
    struck, render = act.struck, colourway.rendered

    def checked(rig, move, turn, staged=False):
        frame = struck(rig, move, turn, staged)
        if rig.name != table.source()['rig']:
            return frame
        bpy.context.view_layer.update()
        name = next((key for key, one in known.items() if one == move), '?')
        source = table.source()
        hair = {one['key'] for one in source['part'] if one['folder'] == HAIR}
        hers = [thing for thing in bpy.data.objects if thing.type == 'MESH' and not thing.hide_render and (thing.name in ('body', 'skin') or thing.name in hair)]
        worn = [thing for thing in bpy.data.objects if thing.type == 'MESH' and not thing.hide_render and thing.name.startswith(WORN) and not thing.name.startswith(HELD)]
        clips, faces = met(hers, worn, lobed)
        outer.added(clips, faces, worn)
        painted(worn, faces, kept)
        now['move'] = name
        for garment, part, count, at in sorted(clips, key=lambda one: -one[2]):
            rows.append('\t'.join(['clip', look, name, garment, part, str(count), '%.3f' % at.x, '%.3f' % at.y, '%.3f' % at.z]))
            print('clip: %s %s: %s through the %s, %d triangles, at (%.3f, %.3f, %.3f)' % (look, name, part, garment, count, at.x, at.y, at.z), flush=True)
        if not clips:
            print('clip: %s %s: nothing clips' % (look, name), flush=True)
        return frame

    def pictured():
        path = Path(bpy.context.scene.render.filepath)
        bpy.context.scene.render.filepath = str(folder / ('%s-%s' % (look, path.name)))
        render()

    act.struck, colourway.rendered = checked, pictured
    try:
        singer.run(moves, ways, [], False, pose)
    finally:
        act.struck, colourway.rendered = struck, render
        unheld()
        undone()
    (folder / ('%s-%s.tsv' % (look, Path(pose).name))).write_text('\n'.join(rows) + '\n', encoding='utf-8')
    bad = sorted({row.split('\t')[2] for row in rows[1:]})
    print('clip: %s: %d of %d moves clip%s; %s' % (look, len(bad), len(moves or known), (' (%s)' % ', '.join(bad)) if bad else '', folder / ('%s-%s.tsv' % (look, Path(pose).name))), flush=True)
    return len(bad)


if __name__ == '__main__':
    words = sys.argv[1:]
    flag = lambda name: [w for k, w in enumerate(words) if k and words[k - 1] == name]
    plain = [w for k, w in enumerate(words) if not w.startswith('--') and not (k and words[k - 1].startswith('--'))]
    sys.exit(1 if run(plain[0], plain[1:], (flag('--pose') or ['act'])[0], flag('--way')) else 0)
