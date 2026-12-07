"""The first eight of the 32 uniforms (data/character/uniform-v1.tsv): the painting's blue
jacket, gold collar and cuffs, red cloak, buff breeches and black boots, each with its own
headgear, coat shade and ornaments. One uniform a process (Blender's mesh cache is per run).

    python -I uniform.py <key>      one uniform, into the work folder's pal/uniform
    python -I uniform.py sheet      the eight on a sheet and an index

Pictures are copied to _temp/kiro-assets/uniforms/uniform-v1."""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pal
import pal_army
import phipal
import table

OUT = Path(r'C:\Users\phiac\Workspace\gemphi\_temp\kiro-assets\uniforms\uniform-v1')
TABLE = 'uniform-v1'


def told():
    rows = table.rows(TABLE)
    plan = {kind: {key: cells for key, *cells in table.of(rows, kind)} for kind in ('colour', 'wear', 'ornament')}
    plan['uniform'] = [dict(zip(('key', 'name', 'member'), cells)) for cells in table.of(rows, 'uniform')]
    return rows, plan


def worn(plan):
    """pal.tsv read with the eight uniforms' looks added (this run only)."""
    base = pal_army.told()
    return {'group': [{'key': one['key']} for one in plan['uniform']],
            'colour': plan['colour'], 'wear': plan['wear'], 'ornament': plan['ornament'],
            'paint': base['paint'], 'lace': base['lace'], 'shoulder': base['shoulder']}


def made(key):
    rows, plan = told()
    one = next(item for item in plan['uniform'] if item['key'] == key)
    pal_army.worn(worn(plan))
    man = dict(phipal.man_of(one['member']))
    man['look'], man['key'], man['name'] = key, key, one['name']
    out = pal.folder() / 'uniform'
    out.mkdir(parents=True, exist_ok=True)
    phipal.made(man, out)
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copy2(out / ('%s.png' % key), OUT / ('%s.png' % key))
    print('uniform: %s %s (%s)' % (key, one['name'], one['member']), flush=True)


def sheet():
    from PIL import Image, ImageDraw
    rows, plan = told()
    OUT.mkdir(parents=True, exist_ok=True)
    shown = [one for one in plan['uniform'] if (OUT / ('%s.png' % one['key'])).exists()]
    if not shown:
        raise SystemExit('uniform: no pictures yet')
    first = Image.open(OUT / ('%s.png' % shown[0]['key'])).convert('RGB')
    w, h = first.size
    across = 4
    page = Image.new('RGB', (across * w, ((len(shown) + across - 1) // across) * (h + 44)), (236, 232, 226))
    pen = ImageDraw.Draw(page)
    for index, one in enumerate(shown):
        x, y = (index % across) * w, (index // across) * (h + 44)
        page.paste(Image.open(OUT / ('%s.png' % one['key'])).convert('RGB'), (x, y))
        pen.text((x + 8, y + h + 5), '%s - %s' % (one['key'], one['name']), fill=(40, 40, 48))
        pen.text((x + 8, y + h + 23), plan['wear'][one['key']][3], fill=(80, 80, 90))
    page.save(OUT / 'sheet.jpg', quality=90)
    work = pal.folder() / 'uniform'
    work.mkdir(parents=True, exist_ok=True)
    shutil.copy2(OUT / 'sheet.jpg', work / ('%s.jpg' % TABLE))
    with (OUT / 'index.tsv').open('w', encoding='utf-8', newline='\n') as held:
        held.write('uniform\tname\tmember\theadgear\tfile\n')
        for one in shown:
            held.write('\t'.join((one['key'], one['name'], one['member'], plan['wear'][one['key']][3], '%s.png' % one['key'])) + '\n')
    print('uniform: sheet %s' % (OUT / 'sheet.jpg'), flush=True)


if __name__ == '__main__':
    match sys.argv[1:]:
        case [key]:
            sheet() if key == 'sheet' else made(key)
        case _:
            raise SystemExit(__doc__)