"""The letters his beards are cut in (data/character/pal.tsv's `fella` rows): each read off the
Phiegg font (phi.tsv's `pill`: Phi-Pill Open) as its outline and written to
data/character/pal-glyph.tsv, which pal_beard.py reads (Blender's own python has no font
reader).

    python pal_glyph.py        (the plain python, not -I: it needs fontTools)

An outline is its closed runs of points: top at 0, 1 tall, middle at x 0 (phi_outline.py)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phi_outline
import table

HEAD = '# Written by script/character/pal_glyph.py from the Phiegg font: do not edit.\n# shape: its key; how wide it is, 1 tall. run: the shape; a closed run of its x,z points.\n'


def run():
    rows = table.rows('pal')
    lines = []
    for font, letter in dict.fromkeys((font, letter) for _, font, letter, *_ in table.of(rows, 'fella')):
        runs, wide = phi_outline.outline('font', font, letter)
        key = '%s-%s' % (font, letter)
        lines.append('shape\t%s\t%.4f' % (key, wide))
        lines += ['run\t%s\t%s' % (key, ' '.join('%.4f,%.4f' % point for point in one)) for one in runs]
    out = table.DATA / 'pal-glyph.tsv'
    side = out.with_suffix('.tsv.new')
    side.write_text(HEAD + '\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
    os.replace(side, out)
    print('pal_glyph: %d shapes in %s' % (sum(1 for line in lines if line.startswith('shape')), out))


if __name__ == '__main__':
    run()
