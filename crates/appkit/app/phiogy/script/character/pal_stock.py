"""The stock workbook (data/character/pal-stock.tsv): where we are with every character, look
and asset - the 64 men of the army on its first sheet with their role, line, batch and status,
then the guests, the batches (counted by formula), the looks and their pieces, beards and
hair, bodies and heads, this session's scenes, and the Acro Show's phigals, outfits, items and
jewels as their own tables tell them. Read from the tables and the work folder each time it is
made, so it is never out of step with them; the Evaluation and Notes columns are the
client's. No Blender: plain Python.

    python -I pal_stock.py        writes the work folder's pal/sheet/phipal-stock.xlsx"""
import datetime
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

sys.path.insert(0, str(Path(__file__).resolve().parent))
import table

FONT = 'Arial'
HEAD_FILL = PatternFill('solid', fgColor='1F2937')
EDIT_FILL = PatternFill('solid', fgColor='FFF2A8')  # the client's cells: Evaluation and Notes


def told():
    rows = table.rows('pal-stock')
    sheets = [(key, title) for key, title in table.of(rows, 'sheet')]
    columns = {key: cells for key, *cells in table.of(rows, 'columns')}
    widths = {key: [float(cell) for cell in cells] for key, *cells in table.of(rows, 'widths')}
    return {'rows': rows, 'sheets': sheets, 'columns': columns, 'widths': widths,
            'since': datetime.datetime.strptime(table.one(rows, 'smooth-since')[0], '%Y-%m-%d %H:%M'),
            'line': {name: what for name, what in table.of(rows, 'line')},
            'status': {word: what for word, what in table.of(rows, 'status')},
            'evaluation': [cells[0] for cells in table.of(rows, 'evaluation')],
            'colourway': table.of(rows, 'colourway')}


def work():
    pal = table.rows('pal')
    return table.source()['work'] / table.one(pal, 'out')[0]


def colourway(look, plan):
    """Which colourway a look is, by its name's ending."""
    return next(word for ending, word in plan['colourway'] if ending == '-' or look.endswith(ending))


def built(folder, key, plan):
    """Whether a man is built, when, how his pieces were cut, his picture and his status."""
    blend, picture = folder / 'cast' / ('%s.blend' % key), folder / 'cast' / ('%s.png' % key)
    if not blend.exists():
        return 'No', '', '', '', 'Not built'
    when = datetime.datetime.fromtimestamp(blend.stat().st_mtime)
    smooth = when >= plan['since']
    return ('Yes', when.strftime('%Y-%m-%d %H:%M'), 'Smooth' if smooth else 'Stepped (old)',
            str(picture.relative_to(folder.parent)) if picture.exists() else '', 'Ready to evaluate' if smooth else 'Needs rebuild')


def men(word, plan, folder):
    """The cast's rows of a kind (`phipal` or `guest`) as sheet rows, with batches by rank."""
    cast = table.of(table.rows('phipal'), word)
    ranks = []
    for cells in table.of(table.rows('phipal'), 'phipal'):
        if cells[2] not in ranks:
            ranks.append(cells[2])
    out = []
    for number, (key, name, rank, body, head, skin, beard, glasses, look, stance, hair, about) in enumerate(cast, 1):
        line = 'Acro Wars'
        batch = ranks.index(rank) + 1 if rank in ranks else ''
        out.append([number, key, name, rank, line, batch, look, colourway(look, plan), body, head, int(skin), beard, glasses, hair, stance, about, *built(folder, key, plan), '', ''])
    return out


def looks():
    """Every look of the pal table: what it is made as, its own pieces, tints, headgear and boot."""
    pal = table.rows('pal')
    like = dict(table.of(pal, 'like'))
    title = {cells[0]: cells[1] for cells in table.of(pal, 'look')}
    names = []
    for word in ('look', 'like', 'piece', 'built', 'boot', 'tint'):
        for cells in table.of(pal, word):
            if cells[0] not in names:
                names.append(cells[0])
    out = []
    for name in names:
        pieces = ', '.join(cells[1] for cells in table.of(pal, 'piece') if cells[0] == name)
        tints = ', '.join('%s %s' % (cells[1], cells[2]) for cells in table.of(pal, 'tint') if cells[0] == name)
        gear = ', '.join(cells[1] for cells in table.of(pal, 'built') if cells[0] == name)
        boot = next((cells for cells in table.of(pal, 'boot') if cells[0] == name), None)
        out.append([name, 'Acro Wars', like.get(name, ''), title.get(name, ''), None, pieces, tints, gear,
                    boot[1] if boot else '', (boot[7] if len(boot) > 7 else 'whole') if boot else '', 'To evaluate', '', ''])
    return out


def pieces():
    pal = table.rows('pal')
    trims = {(cells[0], cells[1]): cells[2:] for cells in table.of(pal, 'trim')}
    vees = {(cells[0], cells[1]): ' '.join(cells[2:]) for cells in table.of(pal, 'vee')}
    out = []
    for look, piece, thick, colour, rough in table.of(pal, 'piece'):
        trim = trims.get((look, piece), ['', ''])
        out.append([look, piece, float(thick), colour, float(rough), trim[0], float(trim[1]) if trim[1] else '', vees.get((look, piece), '')])
    return out


def beards():
    pal = table.rows('pal')
    out = [['beard', cells[0], 'style: ' + ' '.join(cells[1:])] for cells in table.of(pal, 'style')]
    out += [['beard (letter)', cells[0], 'the letter %s of %s' % (cells[2], cells[1])] for cells in table.of(pal, 'fella')]
    out += [['beard (pair)', cells[0], 'two %s mirrored, as a %s' % (cells[2], cells[1])] for cells in table.of(pal, 'pair')]
    out += [['hair', cells[0], 'cut: ' + ' '.join(cells[1:])] for cells in table.of(pal, 'hairdo')]
    return [[kind, name, made, None, 'Acro Wars', 'To evaluate', '', ''] for kind, name, made in out]


def bodies():
    return [[name.split('-')[0], name, file, thing, None, 'Acro Wars'] for name, file, thing in table.of(table.rows('pal'), 'item')]


def scenes(plan, folder):
    out = []
    for name, line, what, picture in table.of(plan['rows'], 'scene'):
        path = folder / picture
        when = datetime.datetime.fromtimestamp(path.stat().st_mtime).strftime('%Y-%m-%d %H:%M') if path.exists() else ''
        out.append([name, line, what, str(Path(folder.name) / picture), when, 'Ready to evaluate' if path.exists() else 'Not built', '', ''])
    return out


def phigals():
    roles = table.of(table.rows('role'), 'role')
    out = []
    for number, (key, name, hair, after) in enumerate(table.of(table.rows('phigal'), 'character'), 1):
        mine = [cells for cells in roles if len(cells) > 3 and cells[3] == key]
        out.append([number, key, name, 'Acro Show', hair, after, ', '.join(cells[1] for cells in mine), ', '.join(cells[0] for cells in mine if cells[0].startswith('look-')), '', ''])
    return out


def outfits():
    roles = {cells[0]: cells for cells in table.of(table.rows('role'), 'role')}
    out = []
    for look, *parts in table.of(table.rows('attire'), 'look'):
        role = roles.get(look, ['', '', '', ''])
        out.append([look, 'Acro Show', role[1], role[3] if len(role) > 3 else '', ', '.join(parts), '', ''])
    return out


def specs():
    """The fashion specs (fashion-spec.tsv), one row a look, for the client to approve."""
    return [[*cells, '', ''] for cells in table.of(table.rows('fashion-spec'), 'spec')]


def categories():
    return [[*cells, '', ''] for cells in table.of(table.rows('fashion-spec'), 'category')]


def requests(plan):
    """The client's asks and where each stands (pal-stock.tsv's `request` rows)."""
    return [[*cells, '', ''] for cells in table.of(plan['rows'], 'request')]


def shoes():
    """The client's shoes (pal-shoe.tsv): the designer's shoe each is worn as, and who wears it."""
    import pal_shoe
    wear = pal_shoe.worn()
    return [[kind, one['item'], ', '.join(one['picture']), one['lacks'], ', '.join(look for look, worn in wear.items() if worn == kind), '', '']
            for kind, one in pal_shoe.kinds().items()]


def army():
    """The sixteen groups of the army (pal-army.tsv): one row a group, every attribute."""
    rows = table.rows('pal-army')
    each = {kind: {key: cells for key, *cells in table.of(rows, kind)} for kind in ('colour', 'dress', 'ornament', 'rank', 'horse', 'ground', 'line', 'member')}
    sold = merch()
    out = []
    for number, key, *cells in table.of(rows, 'group'):
        horse = each['horse'].get(key, ['', '', ''])
        out.append([int(number), key, *cells[:2], cells[2], int(cells[3]), int(cells[4]), *cells[5:], *each['colour'][key], *each['dress'][key],
                    ', '.join(each['ornament'][key][0].split('|')), *each['rank'][key], *horse, each['ground'][key][0], *each['line'][key],
                    *each['member'][key], sum(1 for item in sold if item[1] == key), '', ''])
    return out


def merch():
    """Every merchandise item: each kind (pal-merch.tsv) of every group that suits it."""
    rows, sold = table.rows('pal-army'), table.rows('pal-merch')
    each = {kind: {key: cells for key, *cells in table.of(rows, kind)} for kind in ('colour', 'ornament', 'ground', 'line')}
    out = []
    for number, key, name, *cells in table.of(rows, 'group'):
        mounted = cells[5] == 'yes'  # after, look, first, last, arm, mounted
        for code, kind, what, size, made, finish, edition, tier, price, age, pack, wave, who in table.of(sold, 'kind'):
            if who == 'mounted' and not mounted or who == 'foot' and mounted:
                continue
            coat, facing, lace = each['colour'][key][:3]
            tag, hero = each['line'][key]
            out.append(['AW-%02d-%s' % (int(number), code.upper()), key, name, code, '%s - %s' % (name, kind), what, size, made, finish,
                        int(edition) if edition.isdigit() else edition, tier, float(price), age, pack, int(wave), coat, facing, lace,
                        ', '.join(each['ornament'][key][0].split('|')), each['ground'][key][0], tag, 'yes' if code == hero else '', 'Proposed', '', ''])
    return out


def ornaments():
    """The ornaments of 1600-1815 dress (pal-merch.tsv) and the groups that wear each."""
    groups = {key: name for _, key, name, *_ in table.of(table.rows('pal-army'), 'group')}
    worn = {key: cells[0].split('|') for key, *cells in table.of(table.rows('pal-army'), 'ornament')}
    return [[key, *cells[:-1], float(cells[-1]), ', '.join(groups[g] for g, some in worn.items() if key in some), '', '']
            for key, *cells in table.of(table.rows('pal-merch'), 'ornament')]


def tiers():
    sold = table.rows('pal-merch')
    items = merch()
    return [[tier, band, what, ', '.join(kind for _, kind, *rest in table.of(sold, 'kind') if rest[5] == tier), sum(1 for item in items if item[10] == tier), '', '']
            for tier, band, what in table.of(sold, 'tier')]


def swatched(sheet, headers, count, names):
    """The colour columns filled with their own colours."""
    for name in names:
        column = headers.index(name) + 1
        for r in range(2, count + 2):
            cell = sheet.cell(row=r, column=column)
            value = str(cell.value or '')
            if value.startswith('#') and len(value) == 7:
                dark = sum(int(value[k:k + 2], 16) for k in (1, 3, 5)) < 384
                cell.fill = PatternFill('solid', fgColor=value[1:].upper())
                cell.font = Font(name=FONT, color='FFFFFF' if dark else '000000')


def items():
    path = table.source()['work'] / 'item' / 'item-list.tsv'
    lines = [line.split('\t') for line in path.read_text(encoding='utf-8').splitlines() if line.strip() and not line.startswith('#')]
    out = []
    for cells in lines:
        cells += [''] * (13 - len(cells))
        kind, name, file, origin, _sources, _pieces, _shown, points, bound, wide, deep, tall, picture = cells[:13]
        number = lambda cell: float(cell) if cell.replace('.', '', 1).isdigit() else cell
        out.append([kind, name, 'Acro Show', file, origin, number(points), bound, number(wide), number(deep), number(tall), picture, '', ''])
    return out


def jewels():
    return [[name, 'Acro Show', state, made, what, rest if rest != '-' else '', ''] for name, state, made, what, rest in table.of(table.rows('show'), 'picture')]


def laid(sheet, headers, widths, rows, edit=()):
    """A table on a sheet: bold headers on a dark band, the rows, widths, frozen header, a filter;
    the client's columns shaded."""
    for column, header in enumerate(headers, 1):
        cell = sheet.cell(row=1, column=column, value=header)
        cell.font, cell.fill = Font(name=FONT, bold=True, color='FFFFFF'), HEAD_FILL
        cell.alignment = Alignment(vertical='center', wrap_text=True)
        sheet.column_dimensions[get_column_letter(column)].width = widths[column - 1] if column <= len(widths) else 12
    for r, row in enumerate(rows, 2):
        for column, value in enumerate(row, 1):
            cell = sheet.cell(row=r, column=column, value=value)
            cell.font = Font(name=FONT)
            cell.alignment = Alignment(vertical='top', wrap_text=isinstance(value, str) and len(value) > 40)
            if headers[column - 1] in edit:
                cell.fill = EDIT_FILL
    sheet.freeze_panes = 'C2' if len(headers) > 6 else 'A2'
    sheet.auto_filter.ref = 'A1:%s%d' % (get_column_letter(len(headers)), max(len(rows) + 1, 2))
    sheet.row_dimensions[1].height = 30


def chosen(sheet, headers, count, plan):
    """The Evaluation column's choices, as a drop-down."""
    if 'Evaluation' not in headers or count == 0:
        return
    letter = get_column_letter(headers.index('Evaluation') + 1)
    pick = DataValidation(type='list', formula1='"%s"' % ','.join(plan['evaluation']), allow_blank=True)
    sheet.add_data_validation(pick)
    pick.add('%s2:%s%d' % (letter, letter, count + 1))
    sheet['%s1' % letter].comment = Comment('Yours to fill in: %s.' % ', '.join(plan['evaluation']), 'pal_stock')


def counted(sheet, headers, rows, of_columns):
    """`Worn by` as a formula: how many characters and guests wear it (by the named columns)."""
    column = headers.index('Worn by') + 1
    key = get_column_letter(headers.index('Name') + 1 if 'Name' in headers and sheet.title != 'Looks' else 1)
    for r in range(2, len(rows) + 2):
        parts = ['COUNTIF(%s!$%s:$%s,$%s%d)' % (tab, letter, letter, key, r) for tab, letter in of_columns]
        sheet.cell(row=r, column=column, value='=' + '+'.join(parts)).font = Font(name=FONT)


def run():
    plan = told()
    folder = work()
    book = Workbook()
    book.remove(book.active)
    made = {'characters': men('phipal', plan, folder), 'guests': men('guest', plan, folder), 'looks': looks(), 'pieces': pieces(),
            'beards': beards(), 'bodies': bodies(), 'scenes': scenes(plan, folder), 'phigals': phigals(), 'outfits': outfits(),
            'items': items(), 'jewels': jewels(), 'specs': specs(), 'categories': categories(), 'requests': requests(plan), 'shoes': shoes(), 'army': army(), 'merch': merch(), 'ornaments': ornaments(), 'tiers': tiers()}
    tabs = dict(plan['sheets'])
    cast, guest = "'%s'" % tabs['characters'], "'%s'" % tabs['guests']
    for key, title in plan['sheets']:
        sheet = book.create_sheet(title)
        headers = plan['columns'].get(key, [])
        match key:
            case 'batches':
                ranks = []
                for row in made['characters']:
                    if (row[5], row[3]) not in ranks:
                        ranks.append((row[5], row[3]))
                laid(sheet, headers, plan['widths'][key], [list(one) for one in ranks])
                for r in range(2, len(ranks) + 2):
                    forms = ['=COUNTIF(%s!$F:$F,$A%d)' % (cast, r), '=COUNTIFS(%s!$F:$F,$A%d,%s!$Q:$Q,"Yes")' % (cast, r, cast),
                             '=COUNTIFS(%s!$F:$F,$A%d,%s!$U:$U,"Ready to evaluate")' % (cast, r, cast)]
                    forms += ['=COUNTIFS(%s!$F:$F,$A%d,%s!$V:$V,"%s")' % (cast, r, cast, word) for word in plan['evaluation']]
                    forms.append('=IF(C%d=0,0,F%d/C%d)' % (r, r, r))
                    for column, form in enumerate(forms, 3):
                        sheet.cell(row=r, column=column, value=form).font = Font(name=FONT)
                    sheet.cell(row=r, column=9).number_format = '0%'
                total = len(ranks) + 2
                sheet.cell(row=total, column=1, value='All').font = Font(name=FONT, bold=True)
                for column in range(3, 9):
                    letter = get_column_letter(column)
                    sheet.cell(row=total, column=column, value='=SUM(%s2:%s%d)' % (letter, letter, total - 1)).font = Font(name=FONT, bold=True)
                sheet.cell(row=total, column=9, value='=IF(C%d=0,0,F%d/C%d)' % (total, total, total)).number_format = '0%'
                sheet.cell(row=total, column=9).font = Font(name=FONT, bold=True)
            case 'key':
                lines = [('Lines', '')] + list(plan['line'].items()) + [('', ''), ('Status', '')] + list(plan['status'].items())
                lines += [('', ''), ('Evaluation', 'Yours to fill in (shaded yellow), with a reason in Notes: ' + ', '.join(plan['evaluation']) + '.'),
                          ('Batches', 'Evaluate a batch (a rank of eight men) at a time; the Batches sheet counts each by formula from the Characters sheet.'),
                          ('Made', 'Written by script/character/pal_stock.py from the tables on %s; made again, it reads them afresh.' % datetime.datetime.now().strftime('%Y-%m-%d %H:%M'))]
                for r, (word, what) in enumerate(lines, 1):
                    sheet.cell(row=r, column=1, value=word).font = Font(name=FONT, bold=bool(word) and not what)
                    sheet.cell(row=r, column=2, value=what).font = Font(name=FONT)
                sheet.column_dimensions['A'].width, sheet.column_dimensions['B'].width = 20, 110
            case _:
                rows = made[key]
                laid(sheet, headers, plan['widths'][key], rows, edit=('Evaluation', 'Notes'))
                chosen(sheet, headers, len(rows), plan)
                match key:
                    case 'looks':
                        counted(sheet, headers, rows, [(cast, 'G'), (guest, 'G')])
                    case 'beards':
                        for r in range(2, len(rows) + 2):
                            sheet.cell(row=r, column=4, value='=COUNTIF(%s!$L:$L,$B%d)+COUNTIF(%s!$N:$N,$B%d)+COUNTIF(%s!$L:$L,$B%d)+COUNTIF(%s!$N:$N,$B%d)' % (cast, r, cast, r, guest, r, guest, r)).font = Font(name=FONT)
                    case 'bodies':
                        for r in range(2, len(rows) + 2):
                            sheet.cell(row=r, column=5, value='=COUNTIF(%s!$I:$I,$B%d)+COUNTIF(%s!$J:$J,$B%d)+COUNTIF(%s!$I:$I,$B%d)+COUNTIF(%s!$J:$J,$B%d)' % (cast, r, cast, r, guest, r, guest, r)).font = Font(name=FONT)
                    case 'army' | 'merch':
                        swatched(sheet, headers, len(rows), [name for name in ('Coat', 'Facings', 'Waistcoat', 'Breeches', 'Saddle cloth') if name in headers])
                        for r in range(2, len(rows) + 2) if 'Price (US$)' in headers else ():
                            sheet.cell(row=r, column=headers.index('Price (US$)') + 1).number_format = '#,##0.00'
                    case 'ornaments':
                        for r in range(2, len(rows) + 2):
                            sheet.cell(row=r, column=headers.index('Price (US$)') + 1).number_format = '#,##0.00'
                    case _:
                        pass
    out = folder / table.one(plan['rows'], 'out')[0]
    book.save(out)
    print('pal_stock: %s - %d characters, %d guests, %d looks, %d pieces, %d beards and cuts, %d items' % (
        out, len(made['characters']), len(made['guests']), len(made['looks']), len(made['pieces']), len(made['beards']), len(made['items'])), flush=True)


if __name__ == '__main__':
    run()
