"""The merchandise book (data/character/merch-book.tsv): every item of every Acro line in one
workbook - Acro Wars, Acro Show, Acro Shop, the Bold Foxes and Pups, the singer collections -
one sheet a line, each row an item with direct links to its picture, its Blender file, its
scene or world and its page, and to the table row it comes from. A front sheet counts each
line. Read only: links are written to files that are there; a missing one is marked.

    python -I merch_book.py        writes <workspace>/acro-merchandise.xlsx"""
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.hyperlink import Hyperlink

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pal_stock
import table

FONT = 'Arial'
HEAD_FILL = PatternFill('solid', fgColor='1F2937')
BOOK = table.rows('merch-book')
WORK = table.source()['work']
WORKSPACE = table.HERE.parents[4]


def told(word):
    return table.one(BOOK, word)


def work(*parts):
    return WORK.joinpath(*parts)


def first(folder, pattern='*.png'):
    """A folder's first picture by name; when it holds none, the pattern it was looked for by
    (no such file, so the sheet marks it missing rather than linking an empty folder)."""
    found = sorted(folder.glob(pattern)) if folder.is_dir() else []
    return found[0] if found else folder / pattern


def tsv(name):
    return table.DATA / name


class Row:
    """An item: its cells, then its links - picture, blend, scene, page (a Path, or None for none)."""

    def __init__(self, code, item, line, kind, who, tier, price, status, source, source_path, picture=None, blend=None, scene=None, page=None):
        self.cells = [code, item, line, kind, who, tier, price, status, source]
        self.source = source_path
        self.links = [picture, blend, scene, page]


def status(given, picture):
    words = dict(table.of(BOOK, 'status'))
    return given or (words['rendered'] if picture is not None and picture.is_file() else words['unrendered'])


def wars(name):
    army_dir, rear, world = (work(*p.split('/')) for p in told('army'))
    grounds = {key: cells[0] for key, *cells in table.of(table.rows('pal-army'), 'ground')}
    out = []
    for code, key, group, kind, item, _what, _size, _made, _finish, _ed, tier, price, *rest in pal_stock.merch():
        hero = sorted((rear / key).glob('*/hero.png'))
        out.append(Row(code, item, name, kind, group, tier, price, rest[-3], 'pal-merch.tsv kind %s x pal-army.tsv group %s' % (kind, key), tsv('pal-merch.tsv'),
                       army_dir / ('%s.png' % key), army_dir / ('%s.blend' % key), hero[0] if hero else world / grounds[key] / 'beauty.png'))
    for key, orn, *cells in pal_stock.ornaments():
        out.append(Row('AW-O-%s' % key.upper(), 'Ornament jewellery - %s (%s)' % (orn, cells[6].replace('|', ', ')), name, 'ornament', cells[9], cells[7], cells[8],
                       dict(table.of(BOOK, 'status'))['proposed'], 'pal-merch.tsv ornament %s' % key, tsv('pal-merch.tsv')))
    return out


def items_listed():
    """The work folder's item list: name -> (kind, file, picture) as paths."""
    listed, folder = told('item')
    out = {}
    for line in work(listed).read_text(encoding='utf-8').splitlines():
        cells = line.split('\t')
        if line.startswith('#') or len(cells) < 13:
            continue
        file = work(folder, *cells[2].split('/'))
        out[cells[1]] = (cells[0], file, file.parent / cells[12] if cells[12] else None)
    return out


def show(name):
    throne, chair, rounds = (work(*p.split('/')) for p in told('throne'))
    world = work(*told('army')[2].split('/'))
    page = work(*dict(table.of(BOOK, 'page'))['show'].split('/'))
    out = []
    for look, shape, *_ in table.of(table.rows('pal-chair'), 'option'):
        picture = throne / ('%s.png' % look)
        out.append(Row('AS-L-%s' % look[5:].upper(), 'Wardrobe look %s on the %s chair (shoe: %s-shoe.png)' % (look, shape, look), name, 'look', look, '', '',
                       status('', picture), 'pal-chair.tsv option %s' % look, tsv('pal-chair.tsv'), picture, None, chair / ('%s.png' % look), page))
    for number, land, title, _colour, *who in table.of(table.rows('acro'), 'season'):
        picture = rounds / land / 'bracket.png'
        out.append(Row('AS-S-%02d' % int(number), 'Season %s - %s: the 64-scene competition in %s' % (number, title, land), name, 'season', ', '.join(who[:2]), '', '',
                       status('', picture), 'acro.tsv season %s; pal-round.tsv' % number, tsv('pal-round.tsv'), picture, None, world / land / 'beauty.png', page))
    runway = work(told('runway')[0])
    for look, *parts in table.of(table.rows('attire'), 'look'):
        picture = first(runway / look)
        out.append(Row('AS-O-%s' % look[5:].upper(), 'Phigal outfit %s: %s' % (look, ', '.join(parts)), name, 'outfit', look, '', '',
                       status('', picture), 'attire.tsv look %s' % look, tsv('attire.tsv'), picture, None, None, page))
    listed = items_listed()
    for kind, shoe, pictures, lacks in table.of(table.rows('pal-shoe'), 'kind'):
        _k, file, picture = listed.get(shoe, ('', work('item', 'heel', '%s.blend' % shoe), None))
        out.append(Row('AS-C-%s' % kind.upper(), 'Client shoe %s, made as %s%s' % (kind, shoe, '' if lacks == '-' else ' (still lacks: %s)' % lacks), name, 'shoe', shoe, '', '',
                       status('', picture), 'pal-shoe.tsv kind %s' % kind, tsv('pal-shoe.tsv'), picture, file, None, page))
    sold = told('item-kind')
    for item, (kind, file, picture) in listed.items():
        if kind in sold:
            out.append(Row('AS-I-%s' % item.upper(), '%s %s' % (kind.replace('-', ' ').capitalize(), item), name, kind, item, '', '',
                           status('', picture), 'item-list.tsv %s' % item, work(told('item')[0]), picture, file, None, page))
    return out


def shop(name):
    pages = dict(table.of(BOOK, 'page'))
    page, city_page = work(*pages['shop'].split('/')), work(*told('shop-page')[0].split('/'))
    looks_dir = work(*told('lady-look')[0].split('/'))
    heel_dir, heel_file = told('lady-heel')
    heel_dir = work(*heel_dir.split('/'))
    skip = told('lady-skip')
    looks = sorted(p.stem[5:] for p in table.DATA.glob('lady-*.tsv') if p.stem[5:] not in skip)
    out = []
    for look in looks:
        picture = first(looks_dir / look)
        out.append(Row('SH-L-%s' % look.upper(), 'ACRO LADY look - %s' % look, name, 'look', 'Acro Lady', '', '', status('', picture),
                       'lady-%s.tsv' % look, tsv('lady-%s.tsv' % look), picture, None, None, page))
    for look in looks:
        picture = heel_dir / ('%s.png' % look)
        if picture.exists():
            out.append(Row('SH-H-%s' % look.upper(), 'ACRO LADY heel in the %s colourway' % look, name, 'heel', 'Acro Lady', '', '', status('', picture),
                           'lady.tsv brand acro-lady; lady-%s.tsv' % look, tsv('lady.tsv'), picture, heel_dir / heel_file, None, page))
    shown = {key: [work(*p.split('/')) for p in paths] for key, *paths in table.of(BOOK, 'display')}
    display = table.rows('lady-display')
    worn = table.one(display, 'look')[0]
    for key, *_ in table.of(display, 'mannequin'):
        front, window = shown['mannequin']
        out.append(Row('SH-D-%s' % key.upper(), 'Window mannequin %s in %s' % (key, worn), name, 'display', worn, '', '', status('', front),
                       'lady-display.tsv mannequin %s' % key, tsv('lady-display.tsv'), front, None, window, city_page))
    for one, two, *_ in table.of(display, 'statue'):
        front, lovers = shown['statue']
        out.append(Row('SH-D-LOVERS', 'Gold lovers statue (%s and %s)' % (one, two), name, 'statue', '%s, %s' % (one, two), '', '', status('', front),
                       'lady-display.tsv statue', tsv('lady-display.tsv'), front, None, first(lovers), city_page))
    city = table.rows('lady-city')
    under = work(*told('shop-city')[0].split('/'), table.one(city, 'under')[0])
    goods = told('shop-kind')
    for kind, piece, collection in table.of(city, 'piece'):
        if kind in goods:
            picture = under / ('%s.png' % piece)
            out.append(Row('SH-G-%s' % piece.upper(), '%s (%s)' % (collection, kind), name, kind, 'shop floor', '', '', status('', picture),
                           'lady-city.tsv piece %s' % piece, tsv('lady-city.tsv'), picture, under / ('%s.blend' % piece), None, city_page))
    scene, singer_look = (work(*p.split('/')) for p in told('lizzy'))
    worn_in = {look: way for _c, look, way in table.of(table.rows('collection'), 'look')}
    for look, *_ in table.of(table.rows('lizzy-shop'), 'statue'):
        picture = first(singer_look / worn_in.get(look, look))
        out.append(Row('SH-Z-%s' % look.upper(), "Lizzy's corner-shop statue in %s" % look, name, 'statue', 'Lizzy', '', '', status('', picture),
                       'lizzy-shop.tsv statue %s' % look, tsv('lizzy-shop.tsv'), picture, None, scene, page))
    return out


def bold(name):
    rows = table.rows('bold-merch')
    world = work(*told('army')[2].split('/'))
    doc = table.HERE / dict(table.of(BOOK, 'doc'))['bold']
    lines = {key: (title, code) for key, title, code, *_ in table.of(rows, 'line')}
    variants = table.of(rows, 'variant')
    crafts, companions, gear = table.of(rows, 'craft'), table.of(rows, 'companion'), table.of(rows, 'gear')
    proposed = dict(table.of(BOOK, 'status'))['proposed']
    out = []

    def add(code, item, kind, who, tier, price, source, scene=None):
        out.append(Row(code, item, name, kind, who, tier, float(price), proposed, source, tsv('bold-merch.tsv'), None, None, scene, doc))

    for kind, kname, _what, _size, _m, _f, _e, tier, price, _age, _pack, _wave, made, *_ in table.of(rows, 'kind'):
        match made:
            case 'variant':
                for line, number, key, vname, *cells in variants:
                    add('%s-%s-%s' % (lines[line][1], number, kind.upper()), '%s %s - %s' % (lines[line][0], vname, kname), kind, vname, tier, price,
                        'bold-merch.tsv kind %s x variant %s %s' % (kind, line, key), world / cells[8] / 'beauty.png')
            case 'craft':
                for line, key, cname, _w, _crew, _len, _pieces, build, _hero in crafts:
                    add('%s-C-%s-%s' % (lines[line][1], key.upper(), kind.upper()), '%s %s - %s' % (lines[line][0], cname, kname), kind, cname, tier,
                        build if kind == 'build' else price, 'bold-merch.tsv kind %s x craft %s' % (kind, key))
            case 'companion':
                for line, key, cname, *_ in companions:
                    add('%s-K-%s-%s' % (lines[line][1], key.upper(), kind.upper()), '%s %s - %s' % (lines[line][0], cname, kname), kind, cname, tier, price,
                        'bold-merch.tsv kind %s x companion %s' % (kind, key))
            case 'gear':
                for key, gname, *_ in gear:
                    add('B-G-%s-%s' % (key.upper(), kind.upper()), '%s - %s' % (gname, kname), kind, gname, tier, price, 'bold-merch.tsv kind %s x gear %s' % (kind, key))
            case _:
                for line, (title, code) in lines.items():
                    add('%s-%s' % (code, kind.upper()), '%s - %s' % (title, kname), kind, title, tier, price, 'bold-merch.tsv kind %s x line %s' % (kind, line))
    return out


def collections(name):
    singer_look = work(*told('lizzy')[1].split('/'))
    page = work(*dict(table.of(BOOK, 'page'))['collection'].split('/'))
    rows = table.rows('collection')
    titles = dict(table.of(rows, 'collection'))
    out = []
    for key, look, way in table.of(rows, 'look'):
        picture = first(singer_look / way)
        out.append(Row('CO-%s-%s' % (key.upper(), look.upper()), '%s - %s in %s' % (titles[key], look, way), name, 'look', look, '', '', status('', picture),
                       'collection.tsv look %s %s' % (key, look), tsv('%s.tsv' % look) if tsv('%s.tsv' % look).exists() else tsv('collection.tsv'), picture, None, None, page))
    return out


MAKERS = {'wars': wars, 'show': show, 'shop': shop, 'bold': bold, 'collection': collections}


def linked(cell, path, missing, none):
    """A link cell: the file's name, clickable, when it is there; else marked missing; `-` for none."""
    if path is None:
        cell.value = none
        return None
    if path.exists():
        cell.value = path.name or str(path)
        cell.hyperlink = path.as_uri()
        cell.font = Font(name=FONT, color='0563C1', underline='single')
        return True
    try:
        shown = path.relative_to(WORK).as_posix()
    except ValueError:
        shown = path.as_posix()
    cell.value = '%s %s' % (missing, shown)
    cell.font = Font(name=FONT, color='C00000')
    return False


def header(sheet, names, widths):
    for column, (title, width) in enumerate(zip(names, widths), 1):
        cell = sheet.cell(row=1, column=column, value=title)
        cell.font, cell.fill = Font(name=FONT, bold=True, color='FFFFFF'), HEAD_FILL
        cell.alignment = Alignment(vertical='center', wrap_text=True)
        sheet.column_dimensions[get_column_letter(column)].width = width
    sheet.freeze_panes = 'C2'


def laid(sheet, rows):
    columns = table.of(BOOK, 'column')
    names, widths = [c[0] for c in columns], [float(c[1]) for c in columns]
    header(sheet, names, widths)
    missing, none = told('missing')[0], told('none')[0]
    at = {n: names.index(n) + 1 for n in names}
    for r, row in enumerate(rows, 2):
        sheet.cell(row=r, column=1, value=r - 1)
        for c, value in enumerate(row.cells, 2):
            cell = sheet.cell(row=r, column=c, value=value if value != '' else None)
            cell.font = Font(name=FONT)
        sheet.cell(row=r, column=at['Price (US$)']).number_format = '#,##0.00'
        source = sheet.cell(row=r, column=at['Source table row'])
        if row.source.exists():
            source.hyperlink, source.font = row.source.as_uri(), Font(name=FONT, color='0563C1', underline='single')
        scene = row.links[2]
        found = [linked(sheet.cell(row=r, column=at[h]), p, missing, none)
                 for h, p in zip(('Picture', 'Blender file', 'Scene / world', 'Page'), (row.links[0], row.links[1], scene, row.links[3]))]
        asked = [f for f in found if f is not None]
        sheet.cell(row=r, column=at['Links found'], value='%d/%d' % (sum(asked), len(asked))).font = Font(name=FONT)
    sheet.auto_filter.ref = 'A1:%s%d' % (get_column_letter(len(names)), len(rows) + 1)
    return {h: get_column_letter(at[h]) for h in ('Picture', 'Blender file', 'Code', 'Page')}, missing


def go_to(cell, title):
    cell.hyperlink = Hyperlink(ref=cell.coordinate, location="'%s'!A1" % title)
    cell.font = Font(name=FONT, color='0563C1', underline='single')


def run():
    book = Workbook()
    front = book.active
    front.title = 'Summary'
    cells = told('summary')
    header(front, cells[0::2], [float(w) for w in cells[1::2]])
    front.freeze_panes = 'A2'
    r = 1
    for r, (key, title, what, sources) in enumerate(table.of(BOOK, 'line'), 2):
        rows = MAKERS[key](title)
        sheet = book.create_sheet(title)
        col, missing = laid(sheet, rows)
        last = len(rows) + 1
        ref = lambda c: "'%s'!%s2:%s%d" % (title, col[c], col[c], last)
        go_to(front.cell(row=r, column=1, value=title), title)
        front.cell(row=r, column=2, value=what)
        front.cell(row=r, column=3, value='=COUNTA(%s)' % ref('Code'))
        front.cell(row=r, column=4, value='=COUNTIF(%s,"*.*")-COUNTIF(%s,"%s*")' % (ref('Picture'), ref('Picture'), missing))
        front.cell(row=r, column=5, value='=COUNTIF(%s,"*.blend")' % ref('Blender file'))
        front.cell(row=r, column=6, value="=COUNTIF('%s'!%s2:%s%d,\"%s*\")" % (title, col['Picture'], col['Page'], last, missing))
        front.cell(row=r, column=7, value=', '.join(sources.split('|')))
        for c in range(2, 8):
            front.cell(row=r, column=c).font = Font(name=FONT)
            front.cell(row=r, column=c).alignment = Alignment(wrap_text=c in (2, 7), vertical='top')
        print('%-22s %d items' % (title, len(rows)))
    total = r + 1
    front.cell(row=total, column=1, value='All lines').font = Font(name=FONT, bold=True)
    for c in range(3, 7):
        letter = get_column_letter(c)
        front.cell(row=total, column=c, value='=SUM(%s2:%s%d)' % (letter, letter, r)).font = Font(name=FONT, bold=True)
    note = front.cell(row=total + 2, column=1, value='Click a line to open its sheet. Every link opens the file on this machine (file:///). '
                      '"missing:" marks a file looked for and not on disk. Made by script/character/merch_book.py from data/character/merch-book.tsv.')
    note.font = Font(name=FONT, italic=True)
    key = book.create_sheet('Key')
    header(key, ['Term', 'Meaning'], [16, 110])
    for k, (term, meaning) in enumerate(table.of(BOOK, 'key'), 2):
        key.cell(row=k, column=1, value=term).font = Font(name=FONT, bold=True)
        key.cell(row=k, column=2, value=meaning).font = Font(name=FONT)
    book.calculation.fullCalcOnLoad = True  # the counts are formulas: Excel works them out on opening
    out = WORKSPACE / told('out')[0]
    book.save(out)
    print(out)


if __name__ == '__main__':
    run()
