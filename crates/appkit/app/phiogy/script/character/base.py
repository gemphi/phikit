"""The 16 base faces of Phigal: the face's shape only (its outline's width at seven heights, its
length, its chin), each grounded in the drawings - the four corners of a 4 by 4 grid are the
original and three faces fitted to their sketches (`base.tsv` names them), and the twelve
between are measured mixes of them, in thirds. Features stay the original's and bare (no
make-up, no hat), so the bases are judged on their shape; eyes, mouths, chins, cheeks and the
rest are layers of their own later. Writes `data/character/base.tsv` (`make` reads it)."""
import table

SHAPE = ('face.long', 'chin.long') + tuple('width.%d' % n for n in range(1, 8))
STEP = (0.0, 1 / 3, 2 / 3, 1.0)


def bases():
    rows = table.rows('variant')
    fitted = table.rows('fit') if (table.DATA / 'fit.tsv').exists() else []
    corner = [row for row in table.of(table.rows('basecorner'), 'corner')]
    rest = {c: (1.0 if c.startswith(('width', 'face.long')) else 0.0) for c in SHAPE}

    def shape(key):
        if key == 'rest':
            return dict(rest)
        own = {c: float(v) for who, c, v in table.of(rows, 'set') if who == key and c in SHAPE}
        own.update({c: float(v) for who, c, v in table.of(fitted, 'set') if who == key and c in SHAPE})
        return {**rest, **own}

    a, b, c, d = (shape(k) for _, k in corner)
    lines = ['# Written by script/character bases: the 16 base faces, shape only, a 4 by 4 grid',
             '# between four faces fitted to the drawings (basecorner.tsv). Do not edit.', '#',
             '# character\tkey\tname\thair\tafter', '# set\tcharacter\tcontrol\tvalue']
    n = 0
    for v in STEP:
        for u in STEP:
            n += 1
            key = 'ls-base-%02d' % n
            mix = {s: (1 - u) * (1 - v) * a[s] + u * (1 - v) * b[s] + (1 - u) * v * c[s] + u * v * d[s] for s in SHAPE}
            names = [nm for (nm, _), w in zip(corner, ((1 - u) * (1 - v), u * (1 - v), (1 - u) * v, u * v)) if w > 0.01]
            share = ', '.join('%s %d%%' % (nm, round(100 * w)) for (nm, _), w in zip(corner, ((1 - u) * (1 - v), u * (1 - v), (1 - u) * v, u * v)) if w > 0.01)
            lines.append('character\t%s\tPhigal base %02d\tstrand\tShape: %s' % (key, n, share))
            lines += ['set\t%s\t%s\t%.3f' % (key, s, x) for s, x in mix.items()]
    (table.DATA / 'base.tsv').write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
    print('bases: 16 written to base.tsv')
