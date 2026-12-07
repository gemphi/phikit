"""The Bold Foxes and Bold Pups merchandise page, built from its data and its write-up.

    py -3.13 -I script/bold_merch_page.py      (from crates/appkit/app/phiogy)

Reads `data/character/bold-merch.tsv` (the catalogue), the tiers of
`data/character/pal-merch.tsv`, `doc/bold-merch.md` (the write-up: its text, and in its
appendix each sheet's Drive id and what is drawn on it) and the house face
`asset/font/PhiPillOpen-Light.otf`. Fills `script/bold_merch_page.html` and writes
`doc/bold-merch.html`, one file with everything inside it. Run it again after the tsv or
the write-up changes; the published page is that file.
"""
import base64
import html
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)
TSV = os.path.join(APP, 'data', 'character', 'bold-merch.tsv')
PAL = os.path.join(APP, 'data', 'character', 'pal-merch.tsv')
DOC = os.path.join(APP, 'doc', 'bold-merch.md')
FONT = os.path.join(APP, '..', '..', 'asset', 'font', 'PhiPillOpen-Light.otf')
TEMPLATE = os.path.join(HERE, 'bold_merch_page.html')
OUT = os.path.join(APP, 'doc', 'bold-merch.html')

# the column names of each row kind, in the order the tsv's header describes them
COLUMN = {
    'line': 'key name code who count traits story tag',
    'kind': 'key name what size made finish edition tier price age pack wave of maker',
    'licence': 'key what way who rate floor term kinds',
    'wave': 'n when season world shelf kinds hero held',
    'variant': 'line nn key name role sheet fur suit trim light head gear world craft comp rarity tag',
    'craft': 'line key name what crew cm pieces price hero',
    'companion': 'line key name what sort cm with plush lit',
    'gear': 'key name what where made forms tier price',
    'flag': 'sheet note',
}
# the write-up's section 3 parts the page draws as figures instead of as text
DRAWN_INSTEAD = ('**16 of everything**', '- 16 variants', '**Tiers**', '- entry:')


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def catalogue():
    data = {k: [] for k in COLUMN}
    for line in read(TSV).splitlines():
        if not line or line.startswith('#'):
            continue
        cell = line.split('\t')
        name = COLUMN[cell[0]].split()
        assert len(cell) - 1 == len(name), (cell[0], len(cell))
        data[cell[0]].append(dict(zip(name, cell[1:])))
    data['tier'] = [dict(zip(['key', 'band', 'for'], l.split('\t')[1:4]))
                    for l in read(PAL).splitlines() if l.startswith('tier\t')]
    assert len(data['tier']) == 5
    return data


def sheet_from_appendix(data, text):
    """Each variant's Drive file id and what is drawn, from the write-up's appendix."""
    found = {}
    pattern = r'^\| (B[FP])-(\d\d) [^|]+\| \[[^\]]+\]\(https://drive\.google\.com/file/d/([^/]+)/view\) \| ([^|]+) \|'
    for m in re.finditer(pattern, text, re.M):
        found[(m.group(1), m.group(2))] = (m.group(3), m.group(4).strip())
    for v in data['variant']:
        v['id'], v['drawn'] = found[('BF' if v['line'] == 'fox' else 'BP', v['nn'])]
    data['sku'] = re.search(r'About (\d+) SKUs', text).group(1)
    sheets = {v['sheet'] for v in data['variant']}
    assert all(f['sheet'] in sheets for f in data['flag'])


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', lambda m: f'<a href="{html.escape(m.group(2))}">{m.group(1)}</a>', s)
    s = re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', s)
    s = re.sub(r'\*([^*]+)\*', r'<em>\1</em>', s)
    return re.sub(r'`([^`]+)`', r'<code>\1</code>', s)


def table(rows):
    head, body = rows[0], rows[2:]
    return ('<div class="scroll"><table class="stack"><thead><tr>' + ''.join(f'<th>{inline(h)}</th>' for h in head)
            + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join(f'<td>{inline(c)}</td>' for c in r) + '</tr>' for r in body)
            + '</tbody></table></div>')


def block(text):
    """Markdown paragraphs, '- ' lists and pipe tables as HTML."""
    out, lines, i = [], text.strip().split('\n'), 0
    while i < len(lines):
        start = i
        match lines[i][:2]:
            case '':
                i += 1
            case '| ':
                while i < len(lines) and lines[i].startswith('|'):
                    i += 1
                out.append(table([[c.strip() for c in l.strip('|').split('|')] for l in lines[start:i]]))
            case '- ':
                while i < len(lines) and lines[i].startswith('- '):
                    i += 1
                out.append('<ul>' + ''.join(f'<li>{inline(l[2:])}</li>' for l in lines[start:i]) + '</ul>')
            case _:
                out.append(f'<p>{inline(lines[i])}</p>')
                i += 1
    return '\n'.join(out)


def section(text, number):
    m = re.search(r'^## ' + re.escape(number) + r'[^\n]*\n(.*?)(?=^## |\Z)', text, re.M | re.S)
    return m.group(1)


def part(text):
    drive, sheets = section(text, '1.').split('**What the sheets are.**')
    sheets = '**What the sheets are.**' + sheets.replace("The appendix lists each variant's sheet and what is drawn on it.", '')
    ours = [c for c in section(text, '3.').strip().split('\n\n') if not c.startswith(DRAWN_INSTEAD)]
    by = {c.split('**')[1].rstrip('.'): c for c in ours if c.startswith('**')}
    return {
        '__TWO__': block(by['Two lines, one story']),
        '__LICENCE__': block(by['Licence or own']),
        '__RHYTHM__': block('\n\n'.join(c for c in ours if c.startswith(('**Release', '- **Q', 'Each season')))),
        '__SIZE__': block(by['Size'] + '\n\n' + by['Rules kept']),
        '__DRIVE__': block(drive),
        '__SHEETS__': block(sheets),
        '__STARWARS__': block(section(text, '2.')),
    }


def face():
    with open(FONT, 'rb') as f:
        b64 = base64.b64encode(f.read()).decode('ascii')
    return f'@font-face{{font-family:"Phi-Pill Open";src:url(data:font/otf;base64,{b64}) format("opentype");font-weight:300}}'


def main():
    data, text = catalogue(), read(DOC)
    sheet_from_appendix(data, text)
    fill = part(text)
    fill['__FONT__'] = face()
    fill['__DATA__'] = json.dumps(data, ensure_ascii=False).replace('</', '<\\/')
    page = read(TEMPLATE)
    for key, value in fill.items():
        assert page.count(key) == 1, key
        page = page.replace(key, value)
    assert '—' not in page, 'em dash'
    with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
        f.write(page)
    print('ok', os.path.relpath(OUT, APP), len(page))


if __name__ == '__main__':
    main()
