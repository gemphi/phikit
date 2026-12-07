"""The troupe (data/character/troupe.tsv): several girls - each a person of the character file
with her own face and skin, in her own towel and shoe - pictured one after another in the same
tableau (tableau.py), and each cast as a statue in every pour of the table: the same scene taken
again with all of her in one material, without the looks a statue goes bare of. The client, 6
December 2026: "put the girls on this ... 8 girls with different faces and colors ... the towels
... apply different shoes ... the statues with breasts and like the golden one".

    python -I troupe.py girl        one girl: her picture, and one of her as each statue
    python troupe.py sheet          the pictures taken so far, a row a girl, on one sheet

Pictures go where tableau.py puts its own (the work folder's `singer/scene`): `<tableau>-<girl>.jpg`
and `<tableau>-<girl>-<pour>.jpg`; the sheet is `singer/sheet/troupe.jpg`. One girl a run: the
character file is opened fresh and never saved."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import place
import table


def told():
    """The table: the look and the tableau; each girl's person, towel and shoe; the pours; what
    a statue goes bare of; a picture's width on the sheet."""
    rows = table.rows('troupe')
    return {'look': table.one(rows, 'look')[0], 'tableau': table.one(rows, 'tableau')[0],
            'girl': {name: (who, way, shoe) for name, who, way, shoe in table.of(rows, 'girl')},
            'pour': [(name, colour, float(metal), float(rough)) for name, colour, metal, rough in table.of(rows, 'pour')],
            'bare': set(table.one(rows, 'bare')), 'sheet': int(table.one(rows, 'sheet')[0])}


def named(girl, known):
    """A girl's own tableau's name."""
    return '%s-%s' % (known['tableau'], girl)


def hers(girl, known):
    """tableau.py, from now on, knowing a tableau of the girl's own: the troupe's tableau told
    again under her name, in her towel, wearing the troupe's look. Its name."""
    import tableau
    base, name, way = known['tableau'], named(girl, known), known['girl'][girl][1]
    change = {'tableau': lambda cells: [*cells[:3], way, *cells[4:]], 'wears': lambda cells: [*cells[:2], known['look'], *cells[3:]]}
    whole = tableau.rows()
    own = [change.get(cells[0], list)([cells[0], name, *cells[2:]]) for cells in whole if cells[1:2] == [base] and cells[0] != 'after']
    tableau.rows = lambda: whole + own
    return name


def person(girl, known):
    """table.py, from now on, reading the troupe's look as the girl wears it: her person and
    her shoe where the look names its own, and nothing of the garments her colourway leaves
    out - a towel of another length need not be built to be left out of the picture, and
    building all of them at once is more than the machine holds beside other work (the runs
    of 6 December 2026 died of it)."""
    who, way, shoe = known['girl'][girl]
    kept, whole = table.rows, table.rows(known['look'])
    first = table.of(whole, 'colour')[0][0]
    tone = {look: colour for each in (first, way) for name, look, colour in table.of(whole, 'colour') if name == each}
    out = {garment for garment, look in table.of(whole, 'look') if tone.get(look) == '-'}
    swap = {'who': who, 'shoe': shoe}
    mine = [[cells[0], swap[cells[0]], *cells[2:]] if cells[0] in swap else cells for cells in whole if cells[0] == 'colour' or cells[1] not in out]
    print('troupe: %s is %s in %s and %s; not built: %s' % (girl, who, way, shoe, ', '.join(sorted(out)) or 'nothing'), flush=True)
    table.rows = lambda name: mine if name == known['look'] else kept(name)


def hair_bound(things):
    """A thing mirrored only after it is bent with her (the file's loose hair strands: one half
    is drawn, the other mirrored) has its mirror put first, so both halves bend with her head
    - mirrored after, the second half stays where her head was at rest, and floats beside it
    in any move that takes her head off her middle. How many were changed."""
    count = 0
    for thing in things:
        kinds = [each.type for each in thing.modifiers]
        if 'MIRROR' in kinds and 'ARMATURE' in kinds and kinds.index('MIRROR') > kinds.index('ARMATURE'):
            thing.modifiers.move(kinds.index('MIRROR'), 0)
            count += 1
    return count


def cast(known):
    """episode.py, from now on, taking each picture again for every pour: all of her that is
    drawn given the pour's one material - but the looks a statue goes bare of, which are left
    out - the scene taken as it stands, and she is given back her own. A statue's picture is
    kept beside the first, named after it and its pour."""
    import comfy
    import episode
    import singer
    import usd
    ready, taken, held = singer.readied, episode.taken, {}

    def readied():
        held.update(ready())
        held['hers'] = [thing for thing in held['scene'].objects if not thing.hide_render]   # before any stage is built: only she is drawn
        print('troupe: %d of her things mirrored before they bend, not after' % hair_bound(held['hers']), flush=True)
        return held

    def again(stage, show, season, tone, raw):
        taken(stage, show, season, tone, raw)
        bare = {made for made, _, look in held['parts'] if look in known['bare']}
        drawn = [thing for thing in held['hers'] if not thing.hide_render]
        for name, colour, metal, rough in known['pour']:
            pour = comfy.toned('troupe-%s' % name, usd.hexed(colour), (metal, rough))
            was = {thing: [slot.material for slot in thing.material_slots] for thing in drawn}
            for thing in drawn:
                thing.hide_render = thing in bare
                for slot in thing.material_slots:
                    slot.material = pour
            statue = raw.with_name('%s-%s.png' % (raw.stem, name))
            taken(stage, show, season, tone, statue)
            out = place.of('scene') / ('%s-%s.jpg' % (raw.stem, name))
            episode.laid(statue).save(out, quality=92)
            print('troupe: %s' % out, flush=True)
            for thing, looks in was.items():
                thing.hide_render = False
                for slot, look in zip(thing.material_slots, looks):
                    slot.material = look
    singer.readied, episode.taken = readied, again


def run(girl):
    import tableau
    known = told()
    person(girl, known)
    cast(known)
    tableau.run([hers(girl, known)])


def sheet():
    """Every picture taken of the troupe: a row a girl - as she is, then as each statue."""
    from PIL import Image
    known = told()
    wide = known['sheet']
    lines = []
    for girl in known['girl']:
        found = [place.of('scene') / ('%s%s.jpg' % (named(girl, known), tail)) for tail in ['', *('-%s' % name for name, *_ in known['pour'])]]
        if all(path.is_file() for path in found):
            lines.append([Image.open(path).convert('RGB') for path in found])
    if not lines:
        sys.exit('troupe: no girl pictured yet')
    fit = lambda one: one.resize((wide, int(one.height * wide / one.width)), Image.LANCZOS)
    scaled = [[fit(one) for one in line] for line in lines]
    high = scaled[0][0].height
    whole = Image.new('RGB', (wide * len(scaled[0]), high * len(scaled)))
    for k, line in enumerate(scaled):
        for j, one in enumerate(line):
            whole.paste(one, (j * wide, k * high))
    out = place.of('sheet', 'troupe.jpg')
    whole.save(out, quality=90)
    print('troupe: %d girls on %s' % (len(scaled), out))


if __name__ == '__main__':
    sheet() if sys.argv[1:] == ['sheet'] else run(sys.argv[1])
