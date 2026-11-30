"""Base faces of Phigal: a grid. The face's outline (its width at seven heights, its length,
its chin's length) is a measured mix of four faces fitted to their sketches (`basecorner.tsv`
names the corners) - the grid's own two indices, u and v. Its other eight facets - eyes, brows,
nose, chin width, cheeks, mouth, skin, make-up look (`facet.tsv`) - each take one of eight
donors (the original and S A B C D E F), picked by a different combination of u and v per
facet, so the grid differs in more than its shape.

`bases()` writes the first 16 (4 by 4) to `data/character/base.tsv`, named `ls-base-NN`.
`phigal()` writes 32 (8 by 4, the same four corners more finely mixed along one side) to
`data/character/phigal.tsv`, named `phigal-NN` (`make` reads both)."""
import facet
import table

SHAPE = ('face.long', 'chin.long') + tuple('width.%d' % n for n in range(1, 8))


def steps(n):
    """n evenly spaced fractions from 0 to 1."""
    return tuple(i / (n - 1) for i in range(n))


def grid(n_u, n_v, prefix, title, out, note):
    rows = table.rows('variant')
    fitted = table.rows('fit') if (table.DATA / 'fit.tsv').exists() else []
    corner = [row for row in table.of(table.rows('basecorner'), 'corner')]
    rest = {c: (1.0 if c.startswith(('width', 'face.long')) else 0.0) for c in SHAPE}
    donor = facet.options()

    def shape(key):
        if key == 'rest':
            return dict(rest)
        own = {c: float(v) for who, c, v in table.of(rows, 'set') if who == key and c in SHAPE}
        own.update({c: float(v) for who, c, v in table.of(fitted, 'set') if who == key and c in SHAPE})
        return {**rest, **own}

    a, b, c, d = (shape(k) for _, k in corner)
    lines = ['# Written by script/character %s: do not edit.' % note, '#',
             '# character\tkey\tname\thair\tafter', '# set\tcharacter\tcontrol\tvalue',
             '# colour\tcharacter\tlook\tcolour']
    n = 0
    for v_idx, v in enumerate(steps(n_v)):
        for u_idx, u in enumerate(steps(n_u)):
            n += 1
            key = '%s-%02d' % (prefix, n)
            weight = ((1 - u) * (1 - v), u * (1 - v), (1 - u) * v, u * v)
            corners = (a, b, c, d)
            mix = {s: sum(w * corners[i][s] for i, w in enumerate(weight)) for s in SHAPE}
            share = ', '.join('%s %d%%' % (nm, round(100 * w)) for (nm, _), w in zip(corner, weight) if w > 0.01)
            layers = {f: facet.donor_of(f, u_idx, v_idx) for f in facet.SPREAD}
            layer_words = ', '.join('%s %s' % (f, layers[f]) for f in facet.SPREAD)
            lines.append('character\t%s\t%s %02d\tstrand\tShape: %s; %s' % (key, title, n, share, layer_words))
            lines += ['set\t%s\t%s\t%.3f' % (key, s, x) for s, x in mix.items()]
            set_rows, colour_rows = {}, {}
            for f, d_ in layers.items():
                set_rows.update(donor[d_]['set'].get(f, {}))
                colour_rows.update(donor[d_]['colour'].get(f, {}))
            lines += ['set\t%s\t%s\t%.3f' % (key, s, float(x)) for s, x in set_rows.items()]
            lines += ['colour\t%s\t%s\t%s' % (key, look, x) for look, x in colour_rows.items()]
    (table.DATA / ('%s.tsv' % out)).write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
    print('%s: %d written to %s.tsv' % (out, n, out))


def bases():
    grid(4, 4, 'ls-base', 'Phigal base', 'base', 'bases (4 by 4)')


def phigal():
    grid(8, 4, 'phigal', 'Phigal face', 'phigal', 'phigal (8 by 4, 32 faces)')
