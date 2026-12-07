"""The weave-hair fix, shown and checked (design.md, "hair_grid.py + hair_check.py"): the whole
hair library - every second-generation weave (`hairdo-v2.tsv`) and every third-generation
loose style (`hairdo-v3.tsv`: crops, bobs, buns, knots, ponytails, pigtails, curtains, afro,
curly-out and the bald scalp) - built on a blank grey head with a `hair_mass` shell grown
under it, so the style reads as hair on a head and not as wires in air (the client, 4 December
2026). Each style is read by `hair_check.clean` (0 boundary edges, 0 zero-area faces, 0 loose
points), its counts written to the review sheet `hair/checks.tsv`, pictured alone to
`hair/<style>.png`, and the tiles composed into `hair/grid.png` the way the house sets a
collection on one sheet (`collection_sheet.py`).

The fix is non-destructive: the `hair_mass` shell is grown and worn here, AT RENDER TIME only,
so `hairdo-v2.tsv` and the `make.py` output stay byte-for-byte as they are (Requirement 4.7,
the additive discipline). Nothing here edits an existing table or builder; the weaves are
built by the house's own `hairdo.flat` / `hairdo.long_style` / `hairdo.bantu`, the shell by the
`hairdo.hair_mass` added beside them, and both worn in the hair's own look (`hairdo.looks`).

The v3 loose styles are built here the way `hairdo.build` builds them - the style geometry
(`hairdo.loose_shell` / `loose_strands` / `curl_volume`) plus the `hair_mass` shell under it,
the bald scalp left bare - so the grid shows and checks the v3 library beside the v2 weaves
without any edit to `hairdo-v3.tsv` or the `make.py` output (Requirement 4.7, the additive
discipline).

The house rule holds: `import bpy` before `bmesh`. Everything is in Blender's world (z up, the
front -y). Every output lands under Output_Root (never committed):
`C:\\Users\\phiac\\Workspace\\gemphi\\_temp\\kiro-assets\\lizzy-chiz\\hair`.

    python -I hair_grid.py                      build, check and render the whole library
    python -I hair_grid.py long-box-braids      only that style (the `v2-`/`v3-` prefix optional)
    python -I hair_grid.py v3-afro              a v3 style by its prefixed name
"""
import sys
from pathlib import Path

import bpy
import bmesh  # noqa: F401  (imported after bpy, the house rule, for the mesh reads hair_check does)
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import face
import hair_check
import hairdo
import lizzy_chiz
import stage

try:
    from PIL import Image, ImageDraw
except ImportError:  # the grid sheet needs PIL (as vogue.sheet, collection_sheet do); the
    Image = ImageDraw = None  # build and checks do not, so a missing PIL only skips the sheet

# The `hair_mass` shell's reach out of the scalp cap, in metres: thin enough to lie under the
# braid roots (so no braid sits over bare dome) and full enough to round the head out. Worn
# only here, at render time; the braids themselves are untouched.
MASS_THICK = 0.004

# The blank head's neutral grey (diffuse), so the dark hair reads on it like the Snapchat grid.
GREY = (0.52, 0.52, 0.52, 1.0)

# One tile's picture: side pixels square, rays a pixel, the lens. Kept modest - the review is
# the clean read of a style on a head, not a hero render.
SIDE, SAMPLE, LENS = 640, 64, 85.0

# The grid sheet: pixels a tile and tiles across (four a row; the v2 weaves fill the first
# rows, the v3 loose styles the rest), on the house's dark ground so dark hair still reads.
CELL, ACROSS = 300, 4
GROUND, INK = (52, 56, 64), (226, 226, 222)

ZERO = {'boundary': 0, 'zero_area': 0, 'loose': 0}

# The parts of the blank head kept showing: the face skin only (greyed), so the weave and its
# hair-mass are the hair on a bare head. Everything else of the file (the body, the clothes,
# the file's own hair, the jewels) is hidden from the picture.
SHOW = ('skin',)


def weaves(only=()):
    """Every second-generation weave - name, kind and measures - discovered by the house's own
    `hairdo.styles()` and kept to the `v2-` generation by its prefix. `only` keeps just the
    named styles (the `v2-` prefix optional)."""
    want = {name if name.startswith('v2-') else 'v2-' + name for name in only}
    return [(name, kind, m) for name, kind, m in hairdo.styles()
            if name.startswith('v2-') and (not want or name in want)]


def loose(only=()):
    """Every third-generation loose style - name, kind and measures - discovered by the house's
    own `hairdo.styles()` and kept to the `v3-` generation by its prefix: the smooth-shell crops
    and bobs (`shell`), the gathered buns, knots, ponytails, pigtails and curtains (`loose`),
    the round afro/curly-out curl (`curl`) and the bald scalp (`bald`). `only` keeps just the
    named styles (the `v3-` prefix optional)."""
    want = {name if name.startswith('v3-') else 'v3-' + name for name in only}
    return [(name, kind, m) for name, kind, m in hairdo.styles()
            if name.startswith('v3-') and (not want or name in want)]


def library(only=()):
    """The whole hair library as one list: the v2 weaves then the v3 loose styles, each filtered
    to `only` if named (a bare or prefixed name matches its own generation, so a `v2-` name is
    found among the weaves and a `v3-` name among the loose styles)."""
    return weaves(only) + loose(only)


def blanked(scene):
    """The blank grey head: every mesh of the file hidden from the picture but `skin`, which is
    greyed. The hidden meshes still serve the weave builders as surfaces to cast rays on and
    keep the braids clear of (`hairdo.trees` reads a mesh whatever its render visibility), so a
    hidden body still holds the braids off it."""
    for thing in bpy.data.objects:
        if thing.type == 'MESH':
            thing.hide_render = thing.name not in SHOW
    skin = bpy.data.objects.get('skin')
    if skin is not None:
        for slot in skin.material_slots:
            if slot.material is not None:
                slot.material.diffuse_color = GREY
    return skin


# The third generation's mass thickness by kind, read from the measures the way the v3
# `build()` branch reads it (`hairdo.build`), so the shell grown here matches the one the style
# ships with: the shell crops push `thick` (default 12 mm), the gathered falls a flat 10 mm,
# the curl clouds a thin 35% of their own `thick`. A bald scalp has no shell (it is not here).
V3_MASS = {'shell': lambda m: m.get('thick', 0.012),
           'loose': lambda m: 0.010,
           'curl': lambda m: m.get('thick', 0.05) * 0.35}


def made(scene, cap, surfaces, wear, name, kind, m):
    """One style built on the head with its hair-mass shell, the way `hairdo.build` makes a
    style but with the shell added here at render time. Returns `{'weave': obj, 'mass': obj}`:
    the style geometry (the house's own builders, gathered into one object as `build` gathers
    it) and the smooth filled shell under it (`hairdo.hair_mass`, worn in the hair's own look,
    look 0). The weave is the mesh `hair_check.clean` reads for the style; the mass is the fill
    that makes it read as hair on a head.

    The v2 weaves use the `flat`/`long`/`knots` braid builders with the shell held under the
    braid roots by the braids' own surface (`under`). The v3 loose styles use the
    `shell`/`loose`/`curl`/`bald` builders with the shell grown to its full reach (no braid
    ceiling), exactly as the v3 `build()` branch grows it; the bald scalp builds neither weave
    nor shell, so the bare grey head stands alone (both parts None, read as a clean 0/0/0)."""
    key = name.replace('-', '_')
    if kind in ('shell', 'loose', 'curl', 'bald'):
        chunks = {'shell': lambda: hairdo.loose_shell(cap, m),
                  'loose': lambda: hairdo.loose_strands(cap, surfaces, m),
                  'curl': lambda: hairdo.curl_volume(cap, m),
                  'bald': lambda: []}[kind]()
        weave = hairdo.gathered('%s_weave' % key, chunks, wear, scene) if chunks else None
        mass = (hairdo.gathered('%s_mass' % key,
                                [(hairdo.hair_mass(cap, V3_MASS[kind](m)), 0)], wear, scene)
                if kind in V3_MASS else None)
        return {'weave': weave, 'mass': mass}
    chunks = {'flat': lambda: hairdo.flat(cap, surfaces, m),
              'long': lambda: hairdo.long_style(cap, surfaces, m),
              'knots': lambda: hairdo.bantu(cap, surfaces, m)}[kind]()
    weave = hairdo.gathered('%s_weave' % key, chunks, wear, scene) if chunks else None
    # The braids' own surface, so the shell is capped under their roots (never proud of a
    # head-hugging cornrow); None where there is no weave, so the shell grows to its full reach.
    under = hairdo.trees(['%s_weave' % key])[0] if weave is not None else None
    mass = hairdo.gathered('%s_mass' % key,
                           [(hairdo.hair_mass(cap, MASS_THICK, under=under), 0)], wear, scene)
    return {'weave': weave, 'mass': mass}


def dropped(parts):
    """A style's built objects taken out of the scene and their meshes freed, so sixteen styles
    build one after another without the scene (or memory) filling up."""
    for thing in parts.values():
        if thing is None:
            continue
        mesh = thing.data
        bpy.data.objects.remove(thing, do_unlink=True)
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)


def shot(scene, eye, lamps, parts, path):
    """One style pictured on the blank head: the camera and lamps stood so the whole head and
    its hair show, framed from the front, and the tile written to `path`."""
    found = [thing.matrix_world @ v.co for thing in parts.values() if thing is not None
             for v in thing.data.vertices]
    found.append(Vector((0.0, -0.11, 1.74)))  # the brow, so the face is always in the frame
    centre, reach = stage.framed(found)
    stage.lit(eye, lamps, centre, reach, Vector((0.12, -1.0, 0.10)), near=max(stage.REACH / reach, 0.2))
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def written(folder, results):
    """The per-style geometry counts to `hair/checks.tsv`, the review sheet the house flags a
    style by: a style passes at 0/0/0, and a non-zero count marks it failing until its builder
    is corrected (Requirement 4.6)."""
    folder.mkdir(parents=True, exist_ok=True)
    lines = ['# the hair library (v2 weaves + v3 loose styles) on a blank head, read by '
             'hair_check.clean (hair_grid.py)',
             '# style\tboundary\tzero_area\tloose\tpass']
    for name, counts in results:
        ok = counts['boundary'] == 0 and counts['zero_area'] == 0 and counts['loose'] == 0
        lines.append('%s\t%d\t%d\t%d\t%s' % (name, counts['boundary'], counts['zero_area'],
                                             counts['loose'], 'yes' if ok else 'NO'))
    (folder / 'checks.tsv').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return folder / 'checks.tsv'


def sheet(folder, names):
    """The library tiles composed into `hair/grid.png`, four a row on the house's dark ground,
    the way `collection_sheet.py` sets a collection on one sheet. Composes from whatever tiles
    are already rendered under `folder` (a missing tile leaves its labelled cell blank); it
    renders nothing itself. Skipped, with a note, where PIL is not present."""
    if Image is None:
        print('hair_grid: PIL not present - grid.png skipped', flush=True)
        return None
    grid = Image.new('RGB', (ACROSS * CELL, -(-len(names) // ACROSS) * CELL), GROUND)
    pen = ImageDraw.Draw(grid)
    for index, name in enumerate(names):
        at = ((index % ACROSS) * CELL, (index // ACROSS) * CELL)
        found = folder / ('%s.png' % name)
        if found.exists():
            tile = Image.open(found).convert('RGBA').resize((CELL, CELL), Image.LANCZOS)
            grid.paste(tile, at, tile)
        pen.text((at[0] + 8, at[1] + 6), name, fill=INK)
    grid.save(folder / 'grid.png')
    return folder / 'grid.png'


def run(*only, render=True):
    """Build every style of the hair library - the v2 weaves and the v3 loose styles (or just
    those named) - on a blank grey head with its hair-mass shell, read each by
    `hair_check.clean`, write `hair/checks.tsv`, picture each tile and compose the full-library
    `hair/grid.png`. The checks sheet is written before the pictures, so a long run is resumable
    and the geometry record survives a render that is stopped. Returns the per-style counts.
    With `render=False`, builds and checks only (no pictures) - the cheap path that writes the
    whole geometry record (v2 + v3) without the hours of Cycles tile renders."""
    folder = lizzy_chiz.laid() / 'hair'
    face.opened()
    scene = bpy.context.scene
    blanked(scene)
    surfaces = hairdo.trees(hairdo.CLEAR)
    cap = hairdo.trees([hairdo.CAP])[0]
    wear = hairdo.looks()
    eye = lamps = None
    if render:
        eye, lamps = stage.staged(scene, SIDE, SAMPLE, LENS)
    results = []
    styles = library(only)
    for name, kind, m in styles:
        parts = made(scene, cap, surfaces, wear, name, kind, m)
        counts = hair_check.clean(parts['weave']) if parts['weave'] is not None else dict(ZERO)
        results.append((name, counts))
        print('hair_grid %-18s %-6s boundary %d  zero-area %d  loose %d' %
              (name, kind, counts['boundary'], counts['zero_area'], counts['loose']), flush=True)
        if render:
            shot(scene, eye, lamps, parts, folder / ('%s.png' % name))
        dropped(parts)
    where = written(folder, results)
    print('hair_grid: %d styles, %s' % (len(results), where), flush=True)
    if render:
        made_sheet = sheet(folder, [name for name, _ in results])
        if made_sheet is not None:
            print('hair_grid: %s' % made_sheet, flush=True)
    return {name: counts for name, counts in results}


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if a != '--no-render']
    run(*args, render='--no-render' not in sys.argv[1:])
