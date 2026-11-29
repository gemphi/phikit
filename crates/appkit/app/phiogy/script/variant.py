"""Once City's couches and their variants as Phiora's records.

    python script/variant.py            (from crates/appkit/app/phiogy)

Reads `data/once/variant.tsv` (each family's roles, the couches, the
eight variants of each family) and measures each couch from its file in
`asset/once` (how wide, deep and high it is, and its seat's height,
every transform and reference taken). Writes the records into the
Phiegg data Phiora seeds from, `puikit/app/phiegg/src/data/couch.json`:
a couch a row of `couches`, its eight variants the rows of its
`variants`, which Phiora's manifest (`tree.json`) makes records of kinds
`couch` and `couchVariant`. Nothing else is touched."""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
TABLE = HERE / 'data' / 'once' / 'variant.tsv'
ONCE = HERE / 'asset' / 'once'
OUT = HERE.parents[4] / 'puikit' / 'app' / 'phiegg' / 'src' / 'data' / 'couch.json'
IDENTITY = [[1.0 if i == j else 0.0 for j in range(4)] for i in range(4)]


def read():
    """The table's roles, couches and variants."""
    table = {'role': {}, 'couch': [], 'variant': {}, 'roles': []}
    for line in TABLE.read_text(encoding='utf-8').splitlines():
        if not line.strip() or line.startswith('#'):
            continue
        cell = line.split('\t')
        match cell[0]:
            case 'role' if cell[1] != 'family':
                table['role'].setdefault(cell[1], {})[cell[2]] = cell[3].split()
            case 'couch' if cell[1] != 'thing':
                table['couch'].append({'thing': cell[1], 'family': cell[2], 'seats': int(cell[3]), 'name': cell[4]})
            case 'variant' if cell[1] == 'family':
                table['roles'] = cell[4:]
            case 'variant':
                wear = {role: worn for role, worn in zip(table['roles'], cell[4:]) if worn != '-'}
                table['variant'].setdefault(cell[1], []).append({'number': int(cell[2]), 'name': cell[3], **wear})
    return table


def numbers(text):
    return [float(v) for v in re.findall(r'-?\d+(?:\.\d+)?(?:e-?\d+)?', text)]


def times(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def boxes(path, matrix=IDENTITY, out=None):
    """Every mesh's box in the file's world: its name and its eight
    corners, under each transform and in each file referred to."""
    out = [] if out is None else out
    stack, pending, refs, current, mesh = [], None, [], matrix, None
    for raw in Path(path).read_text(encoding='utf-8').splitlines():
        line = raw.strip()
        found = re.match(r'(def|over) (\w+) "([^"]+)"', line)
        if found:
            pending, refs = (found.group(2), found.group(3)), []
        if 'references = @' in line:
            refs.append(re.search(r'@([^@]+)@', line).group(1))
        if line.startswith('{'):
            kind, name = pending or ('block', '')
            stack.append((kind, current, mesh, refs if pending else []))
            mesh = {'name': name, 'extent': None} if kind == 'Mesh' else mesh
            pending, refs = None, []
        elif line.startswith('}') and stack:
            kind, before, outer, own = stack.pop()
            if kind == 'Mesh' and mesh and mesh['extent']:
                (x0, y0, z0), (x1, y1, z1) = mesh['extent']
                corner = [[x, y, z, 1.0] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
                out.append((mesh['name'], [[sum(c[k] * current[k][j] for k in range(4)) for j in range(3)] for c in corner]))
            for ref in own:
                boxes(Path(path).parent / ref, current, out)
            current, mesh = before, outer
        elif 'xformOp:transform' in line and 'matrix4d' in line:
            v = numbers(line.split('=', 1)[1])
            current = times([v[0:4], v[4:8], v[8:12], v[12:16]], current)
        elif mesh is not None and line.startswith('float3[] extent'):
            v = numbers(line.split('=', 1)[1])
            mesh['extent'] = (v[0:3], v[3:6])
    return out


def measure(thing, family):
    """How wide, deep and high a couch is, and how high its seat, in
    centimetres (a seat is the highest top of a part that is sat on: the
    seat, or a piece's top or ring)."""
    found = boxes(ONCE / ('%s.usda' % thing))
    point = [p for _, corner in found for p in corner]
    reach = lambda axis: max(p[axis] for p in point) - min(p[axis] for p in point)
    sat = ('seat', 'top', 'ring') if family == 'piece' else ('seat',)
    seat = [max(p[1] for p in corner) for name, corner in found if name.split('_')[0] in sat]
    size = {'width': reach(0), 'depth': reach(2), 'height': reach(1)}
    if seat:
        size['seatHeight'] = max(seat)
    return {name: round(value * 100) for name, value in size.items()}


def record(couch, table):
    """A couch as a record: its attributes, and its variants."""
    key = 'once_' + couch['thing'].replace('-', '_')
    variants = [{'id': '%s_%d' % (key, v['number']), **v} for v in table['variant'][couch['family']]]
    return {
        'id': key,
        'name': couch['name'],
        'thing': couch['thing'],
        'family': couch['family'],
        'seats': couch['seats'],
        'model': 'once/%s.usda' % couch['thing'],
        'worldId': 'w_once',
        **measure(couch['thing'], couch['family']),
        'parts': table['role'][couch['family']],
        'variants': variants,
    }


def main():
    table = read()
    couches = [record(couch, table) for couch in table['couch']]
    about = ("Once City's couches, a record each (kind couch), and the eight variants of each (kind couchVariant, "
             'its couch named by couchId): what each role of its parts is made of, a material of the kit and its colour. '
             'Sizes in centimetres. Written by phikit crates/appkit/app/phiogy/script/variant.py from its data/once/variant.tsv; '
             'Phiora seeds its records from here, as tree.json says.')
    OUT.write_text(json.dumps({'about': about, 'couches': couches}, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print('%d couches, %d variants: %s' % (len(couches), sum(len(c['variants']) for c in couches), OUT))


main()
