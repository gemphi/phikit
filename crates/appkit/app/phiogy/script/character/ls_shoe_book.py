"""The LS fashion house's workbooks (data/character/ls-fashion.tsv and each line's
ls-fashion-<line>.tsv; ls-fashion-<line>-measure.tsv written by ls_shoe.py, pictures by
ls_shoe_picture.py): one a shoe and one of the whole line. <out> is the line's out row.

    <work>/<out>/<key>/<file>.xlsx     Shoe, Parts, Colours, Measures, Sizes, Recipe
    <work>/<out>/ls-<line>.xlsx        the line side by side, and the sheet's picture
    <work>/<out>/index.tsv             every file of the line

Plain Python (openpyxl), no Blender.  python -I -u ls_shoe_book.py [line]"""
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.drawing.image import Image as Picture
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ls_shoe_shape as shape
import table

FONT = 'Arial'
INPUT = Font(name=FONT, color='0000FF')          # a number typed in, from the tables
LINK = Font(name=FONT, color='008000')           # taken from another sheet
PLAIN, BOLD = Font(name=FONT), Font(name=FONT, bold=True)
HEAD = PatternFill('solid', fgColor='1B2452')
HEAD_FONT = Font(name=FONT, bold=True, color='F0ECF4')
WRAP = Alignment(wrap_text=True, vertical='top')
PICTURE_ROWS = 22  # rows a picture takes on the Shoe sheet


def measures(line):
    """A line's measures, as ls_shoe.py wrote them: {shoe: {measure: text}}."""
    name = shape.measure_table(line)
    head = next(text for text in (table.DATA / ('%s.tsv' % name)).read_text(encoding='utf-8').splitlines() if text.startswith('# measure\t'))
    names = head[2:].split('\t')[2:]
    return {row[1]: dict(zip(names, row[2:])) for row in table.rows(name) if row[0] == 'measure'}


def boot(r):
    """What the line's boot is called, and the item it is."""
    return table.one(r, 'boot')[0], table.one(r, 'source')[0]


def number(m, key):
    """A measure as a number, or None where the shoe has none (`-`: a shaft too short for it)."""
    return None if m[key] == '-' else float(m[key])


def out(r, *more):
    return table.source()['work'].joinpath(table.one(r, 'out')[0], *more)


def shoes(r):
    return [{'key': k, 'file': f, 'kind': kind, 'name': n, 'what': w, 'who': who.split('|'), 'after': a.split('|')}
            for k, f, kind, n, w, who, a in table.of(r, 'shoe')]


def colours(r):
    return {name: (hexa, g, m, c, what) for name, hexa, g, m, c, what in table.of(r, 'colour')}


def headed(ws, names, widths):
    ws.append(names)
    for n, cell in enumerate(ws[ws.max_row], 1):
        cell.font, cell.fill = HEAD_FONT, HEAD
        ws.column_dimensions[get_column_letter(n)].width = widths[n - 1]
    ws.freeze_panes = 'A%d' % (ws.max_row + 1)


def styled(ws, font=PLAIN, start=2):
    for line in ws.iter_rows(min_row=start):
        for cell in line:
            if cell.font is None or cell.font.name != FONT or cell.font == Font():
                cell.font = font
            cell.alignment = WRAP


def swatch(cell, hexa):
    cell.fill = PatternFill('solid', fgColor=hexa.lstrip('#').upper())


def painted(r, key):
    form = shape.builder(r).form(r, key)
    upper, sole = next(rest for k, *rest in table.of(r, 'body') if k == key)
    return form, upper, sole


def part_list(r, shoe):
    """The shoe's parts: name, the designer's piece it is on, what it is made of, its colour."""
    make = dict(table.of(r, 'make'))
    pieces = dict(table.of(r, 'piece'))
    return [(name, pieces[piece], make[made], colour) for name, piece, made, colour in shape.builder(r).part_list(r, shoe['key'])]


def words(r, shoe, m):
    """The names a recipe's steps are written with, for one shoe."""
    form, upper, sole = painted(r, shoe['key'])
    h = form['heel']
    make = dict(table.of(r, 'make'))
    tilt = form['tilt']
    girth = ', '.join('%.2f of its width at %.2f m' % (wide, at) for at, wide in form['girth'])
    bands = '; '.join('rings %d-%d, %.0f mm wide, %.0f mm proud%s, in %s' % (b['first'], b['last'], b['wide'] * 1000, b['raise'] * 1000,
                      (', tilted %g degrees' % b['tilt']) if b['tilt'] else '', b['colour']) for b in form['band'])
    return {
        'boot': boot(r)[0], 'source': 'item %s' % boot(r)[1], 'source_top': '%.3f' % float(m['source_top']), 'top': '%.3f' % float(m['top']),
        'pieces': ', '.join('its %s' % piece for piece, name in table.of(r, 'piece')),
        'source_heel': '%.3f' % float(m['source_heel']), 'platform': m['platform'], 'source_platform': m['source_platform'], 'scallop': '%d%%' % round(form['scallop'] * 100),
        'tilt': 'level' if not tilt else '%g degrees, %s up' % (abs(tilt), 'back' if tilt > 0 else 'front'), 'girth': girth, 'bands': bands, 'trim': form['trim'] or '',
        'extend': '%.3f' % form['extend'], 'narrow': '%d%%' % round((1 - form['narrow']) * 100),
        'heel': '%.3f' % h['height'], 'form': h['form'] + (', stacked %s on %s' % (h['stripe'], h['colour']) if h['stripe'] else ', ' + h['colour']),
        'cap': form['cap']['colour'] if form['cap'] else '', 'reach': '%d%%' % round(form['cap']['reach'] * 100) if form['cap'] else '',
        'upper': upper, 'sole': sole, 'size': table.one(r, 'model')[0], 'toe_shape': 'pointed' if form['extend'] else 'round',
        'top_girth': '%.3f' % float(m['top_girth']), 'upper_make': make['clear' if upper == 'clear' else 'upper'],
        'cap_cut': (', the toe cap in %s' % make['cap']) if form['cap'] else '',
        'band_close': (', with %d bands set over them' % len(form['band'])) if form['band'] else '',
        'sole_make': make['sole'], 'heel_make': make[h['form']],
    }


def steps(r, shoe, m):
    """The recipe: the 3D making from the line's boot, then the workshop's."""
    build = shape.builder(r)
    have = build.steps(build.form(r, shoe['key']))
    said = words(r, shoe, m)
    made = [('3D, from ' + boot(r)[0], text.format(**said)) for key, text in table.of(r, 'step') if have.get(key)]
    return made + [('workshop', text[0].format(**said)) for text in table.of(r, 'craft')]


MEASURE_ROWS = (('heel', 'heel height, at the back where heel meets upper'), ('top', 'shaft height, its top line\'s middle'),
                ('top_high', 'shaft top, highest point'), ('top_low', 'shaft top, lowest point'),
                ('top_front', 'shaft top at the front'), ('top_back', 'shaft top at the back'),
                ('top_girth', 'girth 1 cm under the top'), ('calf_girth', 'widest girth of the shaft (from 0.20 m)'), ('calf_at', 'height of the widest girth'),
                ('ankle_girth', 'narrowest girth of the shaft (to 0.20 m)'), ('ankle_at', 'height of the narrowest girth'),
                ('ball_girth', 'girth round the ball of the foot'), ('length', 'length, toe to heel'), ('sole_length', 'sole length'),
                ('width', 'width at the widest'), ('ground', 'lowest point of the finished surface (0: standing on the ground)'),
                ('pitch', 'foot turned from the designer\'s (degrees)'))


def book(r, shoe, m, picture):
    wb = Workbook()
    house, line = table.one(r, 'house')[0], table.one(r, 'line')[1]
    ws = wb.active
    ws.title = 'Shoe'
    ws.column_dimensions['A'].width, ws.column_dimensions['B'].width = 22, 70
    for k, v in (('House', house), ('Line', line), ('Shoe', shoe['name']), ('Key', shoe['key']), ('What it is', shoe['what']),
                 ('Who wears it', ', '.join(shoe['who'])), ('Kind', shoe['kind']), ('Made after', 'the client\'s pictures ' + ', '.join(shoe['after'])),
                 ('Made from', '%s (%s), the designer\'s points moved; nothing cut or added' % (boot(r)[0], m['source'])),
                 ('3D file', m['file']), ('Picture', str(picture))):
        ws.append([k, v])
    for line_cells in ws.iter_rows():
        line_cells[0].font, line_cells[1].font = BOLD, PLAIN
        line_cells[1].alignment = WRAP
    if picture.exists():
        pic = Picture(str(picture))
        pic.width, pic.height = 720, int(720 * pic.height / pic.width)
        ws.add_image(pic, 'A%d' % (ws.max_row + 2))

    ws = wb.create_sheet('Parts')
    headed(ws, ['Part', 'Designer\'s piece', 'Made of', 'Colour', 'Swatch'], [24, 22, 44, 12, 10])
    known = colours(r)
    for name, piece, made_of, colour in part_list(r, shoe):
        ws.append([name, piece, made_of, colour, ''])
        swatch(ws.cell(ws.max_row, 5), known[colour][0])
    styled(ws)

    ws = wb.create_sheet('Colours')
    headed(ws, ['Colour', 'Hex', 'Gloss (0-1)', 'Metal', 'Clear (0-1)', 'What it is', 'Swatch'], [12, 10, 12, 8, 12, 50, 10])
    used = sorted({colour for *_, colour in part_list(r, shoe)})
    for name in used:
        hexa, g, metal, c, what = known[name]
        ws.append([name, hexa, float(g), int(metal), float(c), what, ''])
        swatch(ws.cell(ws.max_row, 7), hexa)
    styled(ws)

    ws = wb.create_sheet('Measures')
    headed(ws, ['Measure', 'What it is', 'Metres', 'Centimetres'], [16, 48, 12, 14])
    for key, what in MEASURE_ROWS:
        if number(m, key) is None:
            ws.append([key, what + ' - the shaft is too short to have it', '-', '-'])
            continue
        ws.append([key, what, number(m, key)])
        row = ws.max_row
        ws.cell(row, 3).font, ws.cell(row, 3).number_format = INPUT, '0.000'
        if key == 'pitch':
            ws.cell(row, 3).number_format = '0.0'
            ws.cell(row, 4, '-')
        else:
            ws.cell(row, 4, '=C%d*100' % row).number_format = '0.0'
    ws.cell(2, 3).comment = Comment('Measured by ls_shoe.py on the finished (subdivided) surface; data/character/%s.tsv' % shape.measure_table(table.one(r, 'line')[0]), 'ls_shoe')
    styled(ws)

    sized(wb, r, shoe, m)

    ws = wb.create_sheet('Recipe')
    headed(ws, ['Step', 'Where', 'What is done'], [6, 18, 100])
    for n, (where, text) in enumerate(steps(r, shoe, m), 1):
        ws.append([n, where, text])
    styled(ws)

    path = out(r, shoe['key'], '%s.xlsx' % shoe['file'])
    wb.calculation.fullCalcOnLoad = True
    wb.save(path)
    return path


def sized(wb, r, shoe, m):
    """The size run for each wearer: every size graded from the model's measures by the grade
    rules (inputs at the top, in blue)."""
    ws = wb.create_sheet('Sizes')
    ws.column_dimensions['A'].width = 26
    for col in 'BCDEFG':
        ws.column_dimensions[col].width = 16
    ws.append(['Inputs (blue: from the tables; change to re-grade)'])
    ws['A1'].font = BOLD
    grade = dict((k, float(v)) for k, v in table.of(r, 'grade'))
    inputs = [('length grade a size (m)', grade['length']), ('girth grade a size (m)', grade['girth']), ('shaft grade a size (m)', grade['shaft']),
              ('model length (m)', float(m['length'])), ('model top girth (m)', float(m['top_girth'])), ('model calf girth (m)', number(m, 'calf_girth') if number(m, 'calf_girth') is not None else '-'),
              ('model ankle girth (m)', float(m['ankle_girth'])), ('model ball girth (m)', float(m['ball_girth'])), ('model shaft height (m)', float(m['top'])),
              ('heel height (m)', float(m['heel']))]
    for name, value in inputs:
        ws.append([name, value])
        ws.cell(ws.max_row, 2).font, ws.cell(ws.max_row, 2).number_format = INPUT, '0.0000'
    ws.cell(2, 2).comment = Comment('Paris point: 2/3 cm a size (data/character/%s.tsv grade rows)' % shape.HOUSE, 'ls_shoe')
    cell = {name: '$B$%d' % (n + 2) for n, (name, _) in enumerate(inputs)}
    ws.append([])
    model = table.one(r, 'model')[0]
    for who, first, last in table.of(r, 'size'):
        if who not in shoe['who']:
            continue
        ws.append(['%s, EU %s to %s (graded from EU %s)' % (who, first, last, model)])
        ws.cell(ws.max_row, 1).font = BOLD
        ws.append(['EU size', 'Model size', 'Length (cm)', 'Ball girth (cm)', 'Ankle girth (cm)', 'Calf girth (cm)', 'Shaft (cm)'])
        for c in ws[ws.max_row]:
            c.font, c.fill = HEAD_FONT, HEAD
        for size in range(int(first), int(last) + 1):
            ws.append([size, int(model)])
            n = ws.max_row
            step = '(A%d-B%d)' % (n, n)
            ws.cell(n, 3, '=(%s+%s*%s)*100' % (cell['model length (m)'], step, cell['length grade a size (m)']))
            ws.cell(n, 4, '=(%s+%s*%s)*100' % (cell['model ball girth (m)'], step, cell['girth grade a size (m)']))
            ws.cell(n, 5, '=(%s+%s*%s)*100' % (cell['model ankle girth (m)'], step, cell['girth grade a size (m)']))
            ws.cell(n, 6, '=(%s+%s*%s)*100' % (cell['model calf girth (m)'], step, cell['girth grade a size (m)']) if number(m, 'calf_girth') is not None else '-')
            ws.cell(n, 7, '=(%s+%s*%s)*100' % (cell['model shaft height (m)'], step, cell['shaft grade a size (m)']))
            for col in range(3, 8):
                ws.cell(n, col).number_format = '0.0'
            for col in range(1, 8):
                ws.cell(n, col).font = PLAIN
        ws.append([])
    ws.append(['Note: the 3D shoe is one last, EU %s; every size of both runs is graded from it (the armies\' run graded up).' % model])


def line_book(r, found, books):
    wb = Workbook()
    ws = wb.active
    ws.title = 'Line'
    house, line = table.one(r, 'house')[0], table.one(r, 'line')
    ws.append(['%s - %s: %s' % (house, line[1], line[2])])
    ws['A1'].font = Font(name=FONT, bold=True, size=14)
    ws.append([])
    names = ['Key', 'Shoe', 'Kind', 'Who', 'Made after', 'Upper', 'Sole', 'Heel form', 'Heel (cm)', 'Shaft (cm)', 'Calf girth (cm)', 'Ankle girth (cm)',
             'Length (cm)', 'Pitch (deg)', 'Toe', 'Bands', 'Cap', '3D file', 'Workbook']
    ws.append(names)
    for n, c in enumerate(ws[3], 1):
        c.font, c.fill = HEAD_FONT, HEAD
        ws.column_dimensions[get_column_letter(n)].width = (10, 24, 15, 14, 12, 10, 10, 10, 10, 10, 13, 13, 11, 10, 9, 7, 8, 60, 60)[n - 1]
    ws.freeze_panes = 'A4'
    for shoe in shoes(r):
        m = found[shoe['key']]
        form, upper, sole = painted(r, shoe['key'])
        ws.append([shoe['key'], shoe['name'], shoe['kind'], ', '.join(shoe['who']), ', '.join(shoe['after']), upper, sole, form['heel']['form'],
                   float(m['heel']) * 100, float(m['top']) * 100, '-' if number(m, 'calf_girth') is None else number(m, 'calf_girth') * 100, float(m['ankle_girth']) * 100, float(m['length']) * 100,
                   float(m['pitch']), 'pointed' if form['extend'] else 'round', len(form['band']), form['cap']['colour'] if form['cap'] else '-',
                   m['file'], str(books[shoe['key']])])
        n = ws.max_row
        for col in range(1, len(names) + 1):
            ws.cell(n, col).font = PLAIN
        for col in range(9, 15):
            ws.cell(n, col).number_format = '0.0'
            ws.cell(n, col).font = INPUT
    last = ws.max_row
    ws.append(['', 'range'] + [''] * 6 + ['=MAX(I4:I%d)-MIN(I4:I%d)' % (last, last), '=MAX(J4:J%d)-MIN(J4:J%d)' % (last, last)])
    for col in (9, 10):
        ws.cell(ws.max_row, col).number_format = '0.0'
        ws.cell(ws.max_row, col).font = PLAIN
    ws.cell(ws.max_row, 2).font = BOLD
    ws.cell(4, 9).comment = Comment('Measured by ls_shoe.py (data/character/%s.tsv); each shoe\'s own workbook has the full set' % shape.measure_table(line[0]), 'ls_shoe')
    ws = wb.create_sheet('Colours')
    headed(ws, ['Colour', 'Hex', 'Gloss (0-1)', 'Metal', 'Clear (0-1)', 'What it is', 'Swatch'], [12, 10, 12, 8, 12, 50, 10])
    for name, (hexa, g, metal, c, what) in colours(r).items():
        ws.append([name, hexa, float(g), int(metal), float(c), what, ''])
        swatch(ws.cell(ws.max_row, 7), hexa)
    styled(ws)
    sheet = out(r, shape.sheet_file(line[0]))
    if sheet.exists():
        ws = wb.create_sheet('Sheet')
        pic = Picture(str(sheet))
        pic.width, pic.height = 1400, int(1400 * pic.height / pic.width)
        ws.add_image(pic, 'A1')
    path = out(r, shape.line_book_file(line[0]))
    wb.calculation.fullCalcOnLoad = True
    wb.save(path)
    return path


def run(*words):
    every, only = shape.chosen(words)
    for line in every:
        r = shape.rows(line)
        found = measures(line)
        books = {}
        for shoe in shoes(r):
            if shoe['key'] not in found:
                raise SystemExit('%s %s: not made yet (ls_shoe.py %s %s)' % (line, shoe['key'], line, shoe['key']))
            books[shoe['key']] = book(r, shoe, found[shoe['key']], out(r, shoe['key'], '%s.png' % shoe['file']))
            print('BOOK\t%s\t%s' % (line, books[shoe['key']]), flush=True)
        print('LINE\t%s\t%s' % (line, line_book(r, found, books)), flush=True)
        print('INDEX\t%s\t%s' % (line, indexed(r, found, books)), flush=True)


def indexed(r, found, books):
    """The line's folder's index: each shoe's files, made whole before the file is opened."""
    head = ('# Written by script/character/ls_shoe_book.py: do not edit. The LS fashion house\'s line %s.\n'
            '# key\tname\t3D file\tpicture\tworkbook\n' % table.one(r, 'line')[1])
    lines = ['%s\t%s\t%s\t%s\t%s\n' % (shoe['key'], shoe['name'], found[shoe['key']]['file'], out(r, shoe['key'], '%s.png' % shoe['file']), books[shoe['key']])
             for shoe in shoes(r)]
    key = table.one(r, 'line')[0]
    lines.append('line\t%s\t-\t%s\t%s\n' % (table.one(r, 'line')[1], out(r, shape.sheet_file(key)), out(r, shape.line_book_file(key))))
    path = out(r, 'index.tsv')
    table.written(path, head + ''.join(lines), encoding='utf-8')
    return path


if __name__ == '__main__':
    run(*sys.argv[1:])
