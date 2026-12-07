"""The house's own shapes as outlines a jewel can be cut from: a letter of a Phi font, or a
mark drawn as an svg (Phiogy's p, Phiegg's egg and its bird, the bar icon) - which files, the
table says (`data/character/phi.tsv`). An outline is its closed runs of points, set so its
top is at 0, it is 1 tall and its middle is at x 0: x across, z up, as lobe_shape.py's are."""
import re
import sys
from pathlib import Path

from fontTools.pens.basePen import BasePen
from fontTools.svgLib.path import parse_path
from fontTools.ttLib import TTFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import table

STEP = 10  # the straight pieces a curve is walked in


class Walked(BasePen):
    """A pen that keeps what is drawn as closed runs of points, its curves walked."""

    def __init__(self, glyphs=None):
        super().__init__(glyphs)
        self.runs = []

    def _moveTo(self, at):
        self.runs.append([at])

    def _lineTo(self, at):
        self.runs[-1].append(at)

    def _curveToOne(self, one, two, at):
        (ax, ay), (bx, by), (cx, cy), (dx, dy) = self.runs[-1][-1], one, two, at
        for k in range(1, STEP + 1):
            t = k / STEP
            u = 1 - t
            self.runs[-1].append((u ** 3 * ax + 3 * u * u * t * bx + 3 * u * t * t * cx + t ** 3 * dx, u ** 3 * ay + 3 * u * u * t * by + 3 * u * t * t * cy + t ** 3 * dy))


def sources():
    """The table's fonts and marks: kind and name to its file."""
    return {(kind, name): table.HERE.parents[4] / file for kind, name, file in table.of(table.rows('phi'), 'source')}


def drawn(kind, name, what=''):
    """The runs of a letter (`what`) of a font, or of a mark, as its file draws them, y up."""
    file = sources()[(kind, name)]
    match kind:
        case 'font':
            font = TTFont(file)
            pen = Walked(font.getGlyphSet())
            font.getGlyphSet()[font.getBestCmap()[ord(what)]].draw(pen)
            return pen.runs
        case 'mark':
            pen = Walked()
            for path in re.findall(r'<path[^>]*?\sd="([^"]+)"', file.read_text(encoding='utf-8')):
                parse_path(path, pen)
            return [[(x, -y) for x, y in run] for run in pen.runs]
    raise ValueError('phi_outline: no source of kind %s' % kind)


def outline(kind, name, what=''):
    """A letter's or a mark's closed runs of (x, z) points: top at 0, 1 tall, middle at x 0;
    and how wide that makes it."""
    runs = [[p for k, p in enumerate(run) if k == 0 or abs(p[0] - run[k - 1][0]) + abs(p[1] - run[k - 1][1]) > 1e-6] for run in drawn(kind, name, what)]
    runs = [run[:-1] if abs(run[0][0] - run[-1][0]) + abs(run[0][1] - run[-1][1]) < 1e-6 else run for run in runs]
    runs = [run for run in runs if len(run) > 2]
    xs, ys = [p[0] for run in runs for p in run], [p[1] for run in runs for p in run]
    tall, middle, top = max(ys) - min(ys), (max(xs) + min(xs)) / 2, max(ys)
    return [[((x - middle) / tall, (y - top) / tall) for x, y in run] for run in runs], (max(xs) - min(xs)) / tall


def run():
    """Every mark and every letter the table names, read off and written as
    `data/character/phi-outline.tsv`, which the jewels are cut from (lobe_shape.py reads it:
    the fonts' reader is not asked of the run that builds a character)."""
    rows = table.rows('phi')
    wanted = [('mark', name, '') for kind, name, _ in table.of(rows, 'source') if kind == 'mark']
    wanted += [('font', name, letter) for name, letters in table.of(rows, 'letter') for letter in letters]
    lines = ['# The house\'s shapes as outlines, written by script/character/phi_outline.py from the files',
             '# data/character/phi.tsv names - never by hand. shape: its name; how wide it is, 1 tall.',
             '# run: the shape; a closed run of its `x,z` points (top at 0, 1 tall, middle at x 0).']
    for kind, name, what in wanted:
        runs, wide = outline(kind, name, what)
        key = '-'.join(part for part in (name, what) if part)
        lines.append('shape\t%s\t%.4f' % (key, wide))
        lines += ['run\t%s\t%s' % (key, ' '.join('%.4f,%.4f' % p for p in found)) for found in runs]
        print('phi_outline: %s, %d runs, %.2f wide' % (key, len(runs), wide))
    (table.DATA / 'phi-outline.tsv').write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    run()
