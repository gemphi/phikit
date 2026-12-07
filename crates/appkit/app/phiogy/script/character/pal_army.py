"""The sixteen groups of the Acro Wars army (data/character/pal-army.tsv) in their dress: each
group a look of pal.tsv's, made as one of its looks (`wear`: the habit, the French rider, the
soldier) in the group's colours (`paint`, `colour`, `lace`), with its own headgear, boots and
epaulettes - the rows are made here from the army's table and added to pal.tsv's for this run
only, so the group's colours are written once, in the army's table.

    python -I pal_army.py [group ...]   one man of each group (its commander), or of those
                                        named, made and pictured into the work folder's
                                        pal/army; and a sheet of them

A man's own file in pal/cast is not touched: his group's picture is his own file in pal/army."""
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pal
import table


def told():
    rows = table.rows('pal-army')
    each = {kind: {key: cells for key, *cells in table.of(rows, kind)} for kind in ('colour', 'ornament', 'member', 'wear', 'rank', 'line')}
    groups = [{'number': int(number), 'key': key, 'name': name, 'look': look, 'mounted': cells[4] == 'yes'}
              for number, key, name, _, look, *cells in table.of(rows, 'group')]
    return {'rows': rows, 'group': groups, **each, 'paint': table.of(rows, 'paint'), 'lace': dict(table.of(rows, 'lace')),
            'shoulder': table.one(rows, 'shoulder')}


def looks(plan):
    """pal.tsv's rows for every group's look: made as its base, its pieces in its colours, its
    headgear, its boots, its epaulettes (where its ornaments have them), less what it drops."""
    out = []
    for group in plan['group']:
        key = group['key']
        coat, facing, lace, waistcoat, breeches = plan['colour'][key]
        colour = {'coat': coat, 'facing': facing, 'lace': plan['lace'].get(lace, lace), 'waistcoat': waistcoat, 'breeches': breeches}
        base, boots, drops, kind, *measures = plan['wear'][key]
        out.append(['like', key, base])
        out += [['tint', key, piece, colour[which]] for look, piece, which in plan['paint'] if look == base]
        gone = [one for one in drops.split('|') if one and one != '-']
        epaulette = 'epaulette' in plan['ornament'][key][0].split('|')
        out.append(['drop', key, *gone, 'boot'])
        out.append(['built', key, kind, *measures])
        if epaulette:
            out.append(['epaulette', key, *plan['shoulder'], colour['lace']])
        boot = next(row for row in table.of(pal.rows_read(), 'boot') if row[0] == boots)
        out.append(['boot', key, *boot[1:]])
    return out


def worn(plan):
    """pal.tsv read with the groups' looks added (this run only)."""
    if not hasattr(pal, 'rows_read'):
        pal.rows_read = pal.rows
    extra = looks(plan)
    pal.rows = lambda: pal.rows_read() + extra


def run(*only):
    import phipal
    plan = told()
    worn(plan)
    out = phipal.folder().parent / 'army'
    out.mkdir(parents=True, exist_ok=True)
    made = []
    for group in plan['group']:
        if only and group['key'] not in only:
            continue
        man = dict(phipal.man_of(plan['member'][group['key']][0]))
        man['look'], man['key'] = group['key'], group['key']
        man['name'] = '%s - %s' % (group['name'], plan['rank'][group['key']][0])
        try:
            phipal.made(man, out)
            made.append(group)
            print('army: %-20s %s, worn by %s' % (group['key'], group['name'], plan['member'][group['key']][0]), flush=True)
        except Exception:
            print('army: %s could not be made:\n%s' % (group['key'], traceback.format_exc()[-1200:]), flush=True)
    sheet(out, plan)


def sheet(out, plan):
    """The groups that are pictured, on one sheet in their order: name, look, tag line."""
    from PIL import Image, ImageDraw
    shown = [group for group in plan['group'] if (out / ('%s.png' % group['key'])).exists()]
    if not shown:
        return
    first = Image.open(out / ('%s.png' % shown[0]['key']))
    w, h = first.size
    across, foot = 4, 48
    page = Image.new('RGB', (across * w, ((len(shown) + across - 1) // across) * (h + foot)), (236, 232, 226))
    pen = ImageDraw.Draw(page)
    for index, group in enumerate(shown):
        x, y = (index % across) * w, (index // across) * (h + foot)
        page.paste(Image.open(out / ('%s.png' % group['key'])).convert('RGB').resize((w, h)), (x, y))
        pen.text((x + 8, y + h + 6), '%d %s (%s)' % (group['number'], group['name'], group['look']), fill=(40, 40, 48))
        pen.text((x + 8, y + h + 24), plan['line'][group['key']][0], fill=(80, 80, 90))
    page.save(out / 'army.jpg', quality=90)
    print('army: sheet %s' % (out / 'army.jpg'), flush=True)


if __name__ == '__main__':
    run(*sys.argv[1:])
