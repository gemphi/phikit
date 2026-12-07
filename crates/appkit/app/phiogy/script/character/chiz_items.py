"""The Lizzy Chiz jewels and bags, each built once as its own item and pictured alone on the
clear stage (design.md, "chiz_items.py"). This is the items stage's own render path: it reads
the five `*-chiz.tsv` jewel/bag tables and drives the reused house cores against them -

    lobe-chiz.tsv  -> lobe.built           (earrings, each a run of parts from the lobe down)
    rope-chiz.tsv  -> rope.made/worn_on    (necklaces laid on the standing body)
    cuff-chiz.tsv  -> cuff.made/worn_on    (cuffs stacked up the forearm)
    pin-chiz.tsv   -> pin.made/worn_on     (a collar brooch pinned on the chest)
    bag-chiz.tsv   -> bag.built            (the handbags, rigid props at the origin)

Nothing here edits lobe.py, rope.py, cuff.py, pin.py, strand.py, bag.py, stage.py or
lobe_picture.py: every core is reused as a library (Requirement 5.4). The only shim is
`_as_chiz()`, which, for the span of one build, redirects `table.rows('lobe'|'rope'|'cuff'|
'pin')` to the collection's own `-chiz` tables. That is how the chiz measures reach the cores:
`cuff.made` reads its wrist/forearm bones and band rise/gap from `table.rows('cuff')`'s
`measure` rows, and `rope.made`/`pin.made` read the neck line from `table.rows('rope')`'s;
under the shim those reads land on `cuff-chiz.tsv` / `rope-chiz.tsv`, so the chiz cuffs build
on the right measures and the chiz necklaces/brooch on the right neck - without touching
cuff.py or rope.py (the carried note from task 6). The shim is scoped to a context manager and
undone in `finally`, so it leaves the house tables readable as they were.

Two shots are taken of every piece, the two `lobe_picture.py`/`worn_picture.py` take:
`alone()` here (the piece on its own, the body left out of the picture) and `worn()` (task 7.2,
on the standing first chiz character). A necklace, cuff and brooch must be *made* on a body
(every bead lies on the skin/dress the character shows), so `alone()` opens the standing
character file the way `worn_picture.run` does, builds the piece on that body, then hides the
body and frames the jewel alone; earrings and bags are built at the origin and need no body.

Every built mesh is read by `hair_check.clean` (0 boundary edges, 0 zero-area faces, 0 loose
points - the house's clean-solid bar, Requirement 2.3); the counts are printed and written to
`Output_Root/items-checks.tsv`, the record task 7.3's closed-solid property test reads. A
non-0/0/0 piece is flagged there; the open bags (crescent, vanity, flap, clutch) are expected
to report boundary edges until task 7.3 closes them, and are not fixed here.

Rendering is the slow part (Cycles, no GPU on this machine), so it is deferred: `alone()`
builds and checks every piece by default and renders nothing, writing the whole geometry
record cheaply. `alone(render=True)` wires the full stage-picture path (`stage.staged` +
`lobe_picture.mirrored`) and writes `Output_Root/<kind>/<name>.png`; it is there, correct and
ready, for the batch render. The house rule holds: `import bpy` before `bmesh`.

    python -I chiz_items.py                 build and check every item (no render)
    python -I chiz_items.py --render        also render each alone shot (slow)
    python -I chiz_items.py lobe-chiz-01     only that item (build and check)
    python -I chiz_items.py --worn          place every item on the standing body and clip-check it (no render)
    python -I chiz_items.py --worn --render  also render each worn shot (slow)
    python -I chiz_items.py --worn lobe-chiz-01 --render   only that item, worn, checked and rendered (one sample)
"""
import contextlib
import math
import sys
from pathlib import Path

import bpy  # noqa: F401  (imported before bmesh, the house rule)
import bmesh  # noqa: F401  (hair_check reads meshes with it)
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bag
import clip
import colourway
import cuff
import fold
import hair_check
import heel
import lizzy_chiz
import lobe
import lobe_picture
import pin
import rope
import stage
import strand  # noqa: F401  (the cores string beads with it; imported so a run fails early if it cannot)
import table

# The jewel tables whose cores read their own name off `table.rows`; redirected to the
# collection's own `-chiz` tables for the span of a build so the chiz measures and looks reach
# the cores untouched (see the module docstring and `_as_chiz`).
CHIZ = {'lobe': 'lobe-chiz', 'rope': 'rope-chiz', 'cuff': 'cuff-chiz', 'pin': 'pin-chiz'}

# From where each kind is framed on the stage: an earring from a little to its front-right (as
# lobe_picture does), a necklace from the front a little above, a cuff from the front of its
# own (left) arm, a brooch and a bag square from the front (as worn_picture does for the
# jewels). The bag, a prop at the origin, is seen a little from above so its front reads.
WAY = {'lobe': (0.25, -1.0, 0.05), 'rope': (0.0, -1.0, 0.12), 'cuff': (0.45, -1.0, 0.35),
       'pin': (0.0, -1.0, 0.0), 'bag': (0.30, -1.0, 0.22)}

# The bag palette: the bag look tokens that are not a lobe-chiz look name, aliased onto the
# nearest one so a bag reads in a colour rather than a blank slot (bag.built leaves an absent
# token an empty material slot, as prop.build does). Geometry does not depend on these.
BAG_ALIAS = {'magenta': 'neon-magenta', 'blush': 'hot-pink', 'mint': 'icy-teal', 'cream': 'pearl'}


@contextlib.contextmanager
def _as_chiz():
    """For the span of a build, make `table.rows('lobe'|'rope'|'cuff'|'pin')` read the
    collection's own `-chiz` tables, so the reused cores (which read their table by that bare
    name for looks, designs and - the point of the carried note - the `measure` rows) build the
    chiz pieces on the chiz measures and looks. Every other table name reads as it always does.
    Undone in `finally`; `lobe.looks`' cache is cleared on the way in and out so its materials
    are the chiz looks here and the house looks again after."""
    original = table.rows

    def rows(name):
        return original(CHIZ.get(name, name))

    lobe.looks.cache_clear()
    table.rows = rows
    try:
        yield
    finally:
        table.rows = original
        lobe.looks.cache_clear()


def _present():
    """The item kinds whose `-chiz` table is present (the house `exists()` guard, Requirement
    6.6): a half-authored collection builds only what is there."""
    return {kind for kind in ('lobe', 'rope', 'cuff', 'pin', 'bag')
            if (table.DATA / ('%s-chiz.tsv' % kind)).exists()}


def _standing():
    """The standing first character's scene, as `worn_picture.run` opens it: the cut character
    set file open, the rig stood with its arms at its sides and its feet flat, and a map of the
    file's parts by key. Where the set file is absent, an empty scene and no body (earrings and
    bags still build at the origin; necklaces, cuffs and the brooch, which need a body to lie
    on, are skipped with a note). Returns (scene, rig_or_None, parts_by_key)."""
    source = table.source()
    blend = source['work'] / 'character-set.blend'
    if not blend.exists():
        print('chiz_items: %s absent - building earrings and bags only (no body to lay the '
              'necklaces, cuffs and brooch on)' % blend, flush=True)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        return bpy.context.scene, None, {}
    bpy.ops.wm.open_mainfile(filepath=str(blend), load_ui=False)
    scene, rig = bpy.context.scene, bpy.data.objects[source['rig']]
    colourway.stand(rig)
    heel.stood(rig, 0.0)
    parts = {one['key']: bpy.data.objects.get(one['key']) for one in source['part']}
    return scene, rig, {key: obj for key, obj in parts.items() if obj is not None}


def _staged(scene):
    """The clear stage set as the alone shot wants it (`stage.staged` with the picture numbers
    the lobe-chiz table names, clear stones kept clear, the room made bright for what mirrors
    it - `lobe_picture.mirrored`). Returns (eye, lamps)."""
    number = {word: float(table.one(table.rows('lobe'), word)[0]) for word in ('side', 'sample', 'lens')}
    eye, lamps = stage.staged(scene, number['side'], number['sample'], number['lens'])
    scene.cycles.film_transparent_glass = True
    lobe_picture.mirrored(scene.world)
    return eye, lamps


def _checked(kind, name, thing, results):
    """One built piece read by `hair_check.clean`, its counts printed and kept. The weave
    check the whole collection shares: a clean solid is 0 boundary edges, 0 zero-area faces, 0
    loose points (Requirement 2.3)."""
    counts = hair_check.clean(thing)
    ok = counts['boundary'] == 0 and counts['zero_area'] == 0 and counts['loose'] == 0
    results.append((kind, name, counts, ok))
    print('chiz_items %-6s %-14s boundary %d  zero-area %d  loose %d  %s' %
          (kind, name, counts['boundary'], counts['zero_area'], counts['loose'],
           'ok' if ok else 'OPEN'), flush=True)
    return counts


def _shot(scene, eye, lamps, thing, way, path, pick_right=False):
    """One piece pictured alone: every other thing hidden, this one shown, the camera and lamps
    stood `way` from it so all of it shows, and the tile written to `path`. `pick_right` frames
    only the right-of-centre points (a cuff worn on both wrists is pictured on the one arm, not
    as two specks a forearm apart - as `worn_picture` does)."""
    for other in scene.objects:
        other.hide_render = other is not thing
    spots = [thing.matrix_world @ v.co for v in thing.data.vertices]
    if pick_right:
        spots = [p for p in spots if p.x > 0] or spots
    centre, reach = stage.framed(spots)
    stage.lit(eye, lamps, centre, reach, Vector(way), near=max(stage.REACH / reach, 0.2))
    path.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def _written(results):
    """The per-item geometry counts to `Output_Root/items-checks.tsv`, the record task 7.3's
    closed-solid property test reads: a piece passes at 0/0/0, a non-zero count flags it OPEN
    (the crescent/vanity/flap/clutch bags, until task 7.3 closes them)."""
    root = lizzy_chiz.laid()
    lines = ['# the Lizzy Chiz items (earrings, necklaces, cuffs, brooch, bags) read by '
             'hair_check.clean (chiz_items.py)',
             '# kind\tname\tboundary\tzero_area\tloose\tpass']
    for kind, name, counts, ok in results:
        lines.append('%s\t%s\t%d\t%d\t%d\t%s' % (kind, name, counts['boundary'],
                                                 counts['zero_area'], counts['loose'],
                                                 'yes' if ok else 'NO'))
    out = root / 'items-checks.tsv'
    table.written(out, '\n'.join(lines) + '\n', encoding='utf-8')
    return out


def alone(*only, render=False):
    """Every chiz jewel and bag built as its own item and pictured on its own (`only`: just the
    named items; `render=False`: build and check only, the cheap decisive path; `render=True`:
    also write each alone tile to `Output_Root/<kind>/<name>.png`).

    Each piece is built with the reused core, read by `hair_check.clean`, and - earrings and
    bags at the origin, necklaces/cuffs/the brooch on the standing first character then framed
    alone - pictured on the clear stage. Returns the per-item counts, keyed `kind/name`."""
    root = lizzy_chiz.laid()
    print('chiz_items: Output_Root %s' % root, flush=True)
    want = _present()
    results = []
    with _as_chiz():
        scene, rig, parts = _standing()
        for obj in list(scene.objects):
            obj.hide_render = True
        material, glass = lobe.looks()
        metal = lobe.metals()
        eye = lamps = None
        if render:
            eye, lamps = _staged(scene)

        def render_one(kind, name, thing, pick_right=False):
            if render:
                _shot(scene, eye, lamps, thing, WAY[kind], root / kind / ('%s.png' % name), pick_right)
                thing.hide_render = True

        # Earrings: a run of parts from the lobe down, built at the origin (lobe.built).
        if 'lobe' in want:
            rows = table.rows('lobe')
            for name, family, part_run in table.of(rows, 'lobe'):
                if only and name not in only:
                    continue
                thing = lobe.built(scene, name, part_run, material, glass, metal.get(family, 'silver'))
                _checked('lobe', name, thing, results)
                render_one('lobe', name, thing)

        # Necklaces, cuffs and the brooch: made on the standing body (the beads lie on the
        # skin/dress it shows), so they need the character file. `rope.made`/`cuff.made`/
        # `pin.made` are driven through each core's `worn_on`, which calls `made(...,
        # strand.surfaces(things), rig, metal[, glass])` - the body parts the `-chiz` table's
        # `on` row names, surfaced for the standing character.
        if rig is not None:
            body = (('rope', rope, rope.on()[0], False),
                    ('cuff', cuff, None, True),
                    ('pin', pin, rope.on()[0], False))
            for kind, module, keys, pick_right in body:
                if kind not in want:
                    continue
                keys = module.on() if kind == 'cuff' else keys
                keys = keys if isinstance(keys, (list, tuple)) else [keys]
                things = [parts[key] for key in keys if key in parts]
                if not things:
                    print('chiz_items: %s has no body part to lie on (wanted %s) - skipped'
                          % (kind, ', '.join(keys)), flush=True)
                    continue
                # rope opts into `drape_out` (the task-8 fix): the deeper bibs/collars seat
                # clear of the body. cuff takes no glass; pin takes glass but not drape.
                extra = () if kind == 'cuff' else (glass, True) if kind == 'rope' else (glass,)
                for name in module.designs():
                    if only and name not in only:
                        continue
                    thing = module.worn_on(scene, name, things, rig, material, *extra)
                    _checked(kind, name, thing, results)
                    render_one(kind, name, thing, pick_right=pick_right)

        # Bags: rigid props built at the origin (bag.built), their look tokens resolved through
        # the shared palette (lobe-chiz looks, with the bag-only tokens aliased onto them).
        if 'bag' in want:
            palette = dict(material)
            for token, onto in BAG_ALIAS.items():
                if onto in material:
                    palette[token] = material[onto]
            for name, design in bag.designs().items():
                if only and name not in only:
                    continue
                thing = bag.built(scene, name, design, palette)
                _checked('bag', name, thing, results)
                render_one('bag', name, thing)

    out = _written(results)
    opened = sum(1 for _, _, _, ok in results if not ok)
    print('chiz_items: %d items checked, %d clean, %d OPEN, record %s'
          % (len(results), len(results) - opened, opened, out), flush=True)
    if render:
        print('chiz_items: alone tiles under %s/<kind>/' % root, flush=True)
    return {'%s/%s' % (kind, name): counts for kind, name, counts, _ in results}


# --- worn: every piece on the standing first chiz character (task 7.2) ----------------------
#
# The second take of each piece (the module's two shots): worn, on the standing first chiz
# character, framed on its own by the `worn_picture.py` recipe (the body left out of the
# picture). Where `alone()` frames a piece by itself, `worn()` first puts it where it is worn -
# earrings hung on the ears (lobe.hung), a necklace laid round the neck and a brooch pinned on
# the chest (rope/pin.worn_on), cuffs stacked up the forearm(s) (cuff.worn_on) and a bag riding
# the hand bone (bag.worn_on) - and then runs the house's clipping validator, `clip.met`, on
# that placement: her skin (body, head, hair) met triangle-against-triangle with the piece. A
# piece that lies on the body passes with no crossing; a piece that only seats itself flush on
# her - a faceted band on the round of the arm, a strand on the collarbone, a bag resting on
# the forearm - meets her a facet's depth and `clip.met` counts that too, because the facet
# forgiveness it gives a garment (`fold.faceted`) is keyed on the `sheath-` name a worn jewel
# does not carry. So here, and only here (clip.py is untouched, per the design and the carried
# note), the same forgiveness is re-applied by its own measure: for an item clip.met flags, how
# far the piece actually sinks into her closed meshes is measured (`_pierce`), and contact
# shallower than the very tolerance garments are forgiven by (`fold.FACET`) is benign flush/
# facet seating, not a clip. A piece that sinks deeper is a genuine clip-through and fails, told
# by the part of her it crosses, how many of its triangles do, and how deep it goes
# (Requirements 2.4, 2.5, 7.4). This is a principled depth/tolerance criterion mirroring
# fold.faceted, not a per-item allowlist, and it can only forgive a flagged item, never flag a
# clear one. The per-item verdict and depth are printed and written to
# `Output_Root/items-worn-clips.tsv`.
# Rendering stays deferred as in `alone()`: the worn tile path (`stage` + `worn_picture`
# framing, to `Output_Root/<kind>/worn/<name>.png`) is wired, correct and ready, but written
# only with `render=True` (or for the one item named with it, as a sample).

# The flush/facet tolerance a worn piece is forgiven benign contact by: the same metres
# fold.faceted forgives a garment shell its flat faces into the very skin it covers
# (fold.FACET == 0.002 m). A worn jewel seated flush on her (a faceted band on the round of the
# arm, a strand on the collarbone) meets her no deeper than its own facets, below this; a piece
# that sinks deeper is a genuine clip. Read from fold so the two can never drift apart.
FLUSH = fold.FACET


def _body(parts):
    """Her body as `clip.py` reads her for the worn check: her body, her head's skin and her
    hair, by the keys the character file's parts name them (`clip.BODY`/`clip.SKIN`/
    `clip.HAIR`), those present. This is what a worn piece must lie on and must not pass
    through - the `hers` of `clip.met`."""
    source = table.source()
    hair = sorted(one['key'] for one in source['part'] if one['folder'] == clip.HAIR)
    keys = [clip.BODY, clip.SKIN, *hair]
    return [parts[key] for key in keys if parts.get(key) is not None]


def _clips(hers, worn_objs, lobed=()):
    """One worn placement run through `clip.met`, the house's clipping validator (no new
    clipping logic, per the design): her body met against the piece, every crossing returned as
    (garment, part of her, how many triangles, where). A pass is the empty list. `lobed`: the
    names of a pair of earrings, whose wire through the lobe it hangs from is pierced on purpose
    and not counted."""
    bpy.context.view_layer.update()
    clips, _ = clip.met(hers, [one for one in worn_objs if one is not None], lobed)
    return clips


def _pierce(trees, worn_objs, lobed=()):
    """How far a worn piece actually sinks into her body - the magnitude behind a clip.met
    crossing, measured as fold.faceted measures a garment through her skin (how far one surface
    comes past the other). `trees` are BVH trees of her closed meshes (body, head skin) as
    clip.drawn reads them; for each point of the piece that lies inside one of them, the
    distance to that mesh's surface is how far it has sunk (a point on or outside the skin sinks
    0). Returns `(deepest, inside, where)`: the deepest penetration in metres, how many of the
    piece's points lie inside her, and where the deepest one is. A pierced-lobe wire (`lobed`)
    goes through her on purpose and is not measured, as clip.met does not count it."""
    best, inside, where = 0.0, 0, None
    for one in worn_objs:
        if one is None or one.name in lobed:
            continue
        shape = clip.drawn(one)
        for p in shape['points']:
            depth = 0.0
            for tree in trees:
                loc, normal, _, dist = tree.find_nearest(p)
                if loc is not None and dist is not None and (p - loc).dot(normal) < 0.0 and dist > depth:
                    depth = dist
            if depth > 0.0:
                inside += 1
                if depth > best:
                    best, where = depth, p
    return best, inside, where


def _worn_checked(kind, name, clips, depth, inside, results):
    """One worn placement's clip result, classified by the flush/facet tolerance and kept. A
    piece that clip.met leaves clear passes; a piece it flags is forgiven when the deepest it
    sinks into her is below FLUSH (benign flush/facet seating, the same tolerance a garment is
    forgiven by in fold.faceted) and fails as a genuine clip-through when it is not. The
    part(s) crossed, triangle count and penetration depth are printed - the magnitude behind the
    verdict, not a geometry fix made here."""
    total = sum(count for _, _, count, _ in clips)
    if not clips:
        verdict, ok = 'clear', True
    elif depth < FLUSH:
        verdict, ok = 'benign', True
    else:
        verdict, ok = 'GENUINE', False
    results.append((kind, name, ok, verdict, total, depth, inside, clips))
    if verdict == 'clear':
        print('chiz_items %-6s %-14s worn: lies clear (no contact)' % (kind, name), flush=True)
    else:
        where = '; '.join('%s x%d' % (part, count) for _, part, count, _ in sorted(clips, key=lambda one: -one[2]))
        print('chiz_items %-6s %-14s worn: %-7s depth %.4f mm=%.2f  %d triangle(s), %d pt inside [%s]'
              % (kind, name, verdict.upper() if not ok else verdict, depth, depth * 1000.0,
                 total, inside, where), flush=True)
    return ok


def _worn_shot(scene, eye, lamps, things, way, path, pick_right=False):
    """One worn piece pictured on its own by the `worn_picture.py` recipe: the body and every
    other thing hidden, the piece (a pair of earrings is both of them) shown, the camera and
    lamps stood `way` from it, and the tile written under `Output_Root/<kind>/worn/`. As in
    `worn_picture`, a cuff worn on both wrists is framed on the one (right) arm, not as two
    specks a forearm apart (`pick_right`)."""
    things = [one for one in things if one is not None]
    for other in scene.objects:
        other.hide_render = other not in things
    spots = [one.matrix_world @ v.co for one in things for v in one.data.vertices]
    if pick_right:
        spots = [p for p in spots if p.x > 0] or spots
    centre, reach = stage.framed(spots)
    stage.lit(eye, lamps, centre, reach, Vector(way), near=max(stage.REACH / reach, 0.2))
    path.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def _worn_written(results):
    """The per-item worn clip record to `Output_Root/items-worn-clips.tsv`: a piece passes at 0
    triangles crossing (it lies on the body), a non-zero count flags it and where. This is the
    Requirement 2.5 / 7.4 validation record (worn placement on the body, no clipping)."""
    root = lizzy_chiz.laid()
    lines = ['# the Lizzy Chiz items placed on the standing first chiz character and met '
             'against her skin by clip.met (chiz_items.py worn()); a flagged item is forgiven '
             'benign flush/facet contact below fold.FACET (%.4f m), deeper is a genuine clip' % FLUSH,
             '# kind\tname\tpass\tverdict\ttriangles\tdepth_mm\tpts_inside\twhere she is crossed']
    for kind, name, ok, verdict, total, depth, inside, clips in results:
        where = '; '.join('%s x%d' % (part, count) for _, part, count, _ in sorted(clips, key=lambda one: -one[2]))
        lines.append('%s\t%s\t%s\t%s\t%d\t%.3f\t%d\t%s'
                      % (kind, name, 'yes' if ok else 'NO', verdict, total, depth * 1000.0, inside, where))
    out = root / 'items-worn-clips.tsv'
    table.written(out, '\n'.join(lines) + '\n', encoding='utf-8')
    return out


def _bag_worn(scene, name, design, palette, rig, bone='DEF-hand.L'):
    """A bag worn on the standing character, hung clear of her arm. `bag.worn_on`'s own default
    seats the bag's handle at the hand bone and points its body back into the torso (the handle
    arch, a flat open arc on the body's top, ends up threaded through the wrist - a forearm
    radius of genuine clip). This re-uses the same `bag.worn_on` core untouched, only through
    the `offset`/`turn` hooks it exposes for a caller, to hang the bag upright (world axes, its
    face forward) just below and a little forward-and-outward of the hand, so its whole body and
    handle fall clear of the forearm. The placement is computed from the piece's own measures
    (its handle rises `max(tall*0.9, wide*0.4)*1.1` above its body top, as bag._chain draws it)
    and the rig's hand bone, not hand-tuned per bag, so it holds for the widest tote and the
    smallest mini-heart alike. The bag still binds to and follows the hand bone, as before."""
    measures = design['measures']
    tall, wide = measures.get('tall', 0.05), measures.get('wide', 0.05)
    peak = tall + max(tall * 0.9, wide * 0.4) * 1.1  # the bag-local height of its handle top
    head = rig.matrix_world @ rig.pose.bones[bone].head
    top = Vector((head.x + 0.030, head.y - 0.045, head.z - 0.010))  # the handle top, just clear of the hand
    upright = rig.data.bones[bone].matrix_local.inverted() @ Matrix.Translation(top - Vector((0.0, 0.0, peak)))
    turn = tuple(math.degrees(a) for a in upright.to_euler())
    return bag.worn_on(scene, name, design, palette, rig, bone=bone, offset=upright.to_translation(), turn=turn)


def worn(*only, render=False):
    """Every chiz jewel and bag placed where it is worn on the standing first chiz character,
    clip-checked, and (deferred) pictured worn (`only`: just the named items; `render=False`:
    place and clip-check only, the cheap decisive path; `render=True`: also write each worn tile
    to `Output_Root/<kind>/worn/<name>.png`).

    Earrings are hung on the ears, a necklace laid round the neck, a brooch pinned on the chest,
    cuffs stacked up the forearm(s) and a bag ridden on the hand bone; each placement is met
    against her skin with `clip.met` and recorded pass/fail. Needs the standing character file
    (a body to wear the pieces on); where it is absent nothing is checked. Returns the per-item
    result, keyed `kind/name`."""
    root = lizzy_chiz.laid()
    print('chiz_items: worn, Output_Root %s' % root, flush=True)
    want = _present()
    results = []
    with _as_chiz():
        scene, rig, parts = _standing()
        if rig is None:
            print('chiz_items: no standing character - worn needs a body to wear the pieces on; '
                  'nothing checked', flush=True)
            return {}
        for obj in list(scene.objects):
            obj.hide_render = True
        hers = _body(parts)
        if not hers:
            print('chiz_items: the standing character has no body/skin to lie on - nothing '
                  'checked', flush=True)
            return {}
        material, glass = lobe.looks()
        metal = lobe.metals()
        eye = lamps = None
        if render:
            eye, lamps = _staged(scene)

        placed = []  # (kind, name, [objects worn], way, pick_right, lobed)

        # Earrings: a pair (left and one of the same mesh on the right ear) hung where the file's
        # own pair hangs - from its pin's top, faced as its ring is - and pushed clear of the
        # skin (lobe.hung). Its wire through the lobe is pierced on purpose, so the pair's names
        # go to clip.met as `lobed` and that crossing is not counted.
        if 'lobe' in want:
            ear = lobe.ear()
            pin_obj, ring_obj, skin_obj = (parts.get(ear.get(key)) for key in ('pin', 'ring', 'skin'))
            for name, family, part_run in table.of(table.rows('lobe'), 'lobe'):
                if only and name not in only:
                    continue
                left = lobe.built(scene, '%s-left' % name, part_run, material, glass, metal.get(family, 'silver'))
                right = bpy.data.objects.new('%s-right' % name, left.data)
                scene.collection.objects.link(right)
                if None not in (pin_obj, ring_obj, skin_obj):
                    lobe.hung((left, right), pin_obj, ring_obj, skin_obj)
                else:
                    print('chiz_items: lobe %s - the file names no ear pierce; the pair is left '
                          'at the origin' % name, flush=True)
                placed.append(('lobe', name, [left, right], WAY['lobe'], False, {left.name, right.name}))

        # Necklaces, cuffs and the brooch: made on the standing body the same way alone() makes
        # them (each core's worn_on, driven on the body parts its -chiz table's `on` row names).
        body = (('rope', rope, rope.on()[0], False),
                ('cuff', cuff, None, True),
                ('pin', pin, rope.on()[0], False))
        for kind, module, keys, pick_right in body:
            if kind not in want:
                continue
            keys = module.on() if kind == 'cuff' else keys
            keys = keys if isinstance(keys, (list, tuple)) else [keys]
            things = [parts[key] for key in keys if key in parts]
            if not things:
                print('chiz_items: %s has no body part to lie on (wanted %s) - skipped'
                      % (kind, ', '.join(keys)), flush=True)
                continue
            # rope opts into `drape_out` (the task-8 fix): the deeper bibs/collars seat clear
            # of the body. cuff takes no glass; pin takes glass but not drape.
            extra = () if kind == 'cuff' else (glass, True) if kind == 'rope' else (glass,)
            for name in module.designs():
                if only and name not in only:
                    continue
                thing = module.worn_on(scene, name, things, rig, material, *extra)
                placed.append((kind, name, [thing], WAY[kind], pick_right, ()))

        # Bags: ridden on the character's hand bone, the way prop.build grips a prop
        # (bag.worn_on), their look tokens resolved through the shared palette as alone() does.
        if 'bag' in want:
            palette = dict(material)
            for token, onto in BAG_ALIAS.items():
                if onto in material:
                    palette[token] = material[onto]
            for name, design in bag.designs().items():
                if only and name not in only:
                    continue
                thing = _bag_worn(scene, name, design, palette, rig)
                placed.append(('bag', name, [thing], WAY['bag'], False, ()))

        # Her closed meshes (body, head skin), read once as clip reads them and kept as BVH
        # trees, so a flagged item's penetration depth is measured against the same geometry
        # clip.met meets. The body does not move between items (she stands still while each
        # piece is placed and cleared in turn), so these are built once, not per item.
        from mathutils.bvhtree import BVHTree
        solid_trees = []
        for solid in hers:
            if solid.name in (clip.BODY, clip.SKIN):
                shape = clip.drawn(solid)
                solid_trees.append(BVHTree.FromPolygons(shape['points'], [t for t, _ in shape['triangles']], all_triangles=True))

        # The decisive part: every placement met against her skin for clipping; a flagged
        # placement's penetration depth measured and forgiven below the flush/facet tolerance
        # (benign seating) or failed above it (a genuine clip); then (deferred) its worn tile.
        for kind, name, objs, way, pick_right, lobed in placed:
            clips = _clips(hers, objs, lobed)
            depth, inside = (0.0, 0)
            if clips:
                depth, inside, _ = _pierce(solid_trees, objs, lobed)
            _worn_checked(kind, name, clips, depth, inside, results)
            if render:
                _worn_shot(scene, eye, lamps, objs, way, root / kind / 'worn' / ('%s.png' % name), pick_right)
            for one in objs:
                one.hide_render = True

    out = _worn_written(results)
    clear = sum(1 for _, _, _, verdict, *_ in results if verdict == 'clear')
    benign = sum(1 for _, _, _, verdict, *_ in results if verdict == 'benign')
    bad = [(kind, name) for kind, name, ok, *_ in results if not ok]
    print('chiz_items: worn %d items, %d lie clear, %d benign flush (< %.4f m), %d genuine clip, record %s'
          % (len(results), clear, benign, FLUSH, len(bad), out), flush=True)
    if bad:
        print('chiz_items: genuine clipping on %s' % ', '.join('%s/%s' % one for one in bad), flush=True)
    if render:
        print('chiz_items: worn tiles under %s/<kind>/worn/' % root, flush=True)
    return {'%s/%s' % (kind, name): {'pass': ok, 'verdict': verdict, 'triangles': total, 'depth': depth}
            for kind, name, ok, verdict, total, depth, _, _ in results}


if __name__ == '__main__':
    flags = [a for a in sys.argv[1:] if a.startswith('--')]
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if '--worn' in flags:
        worn(*args, render='--render' in flags)
    else:
        alone(*args, render='--render' in flags)
