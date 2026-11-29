"""The 16 base faces of Phigal: a 4 by 4 grid. The face's outline (its width at seven heights,
its length, its chin's length) is a measured mix of four faces fitted to their sketches
(`base.tsv` names the corners) - the grid's own two indices, u and v. Its other eight facets -
eyes, brows, nose, chin width, cheeks, mouth, skin, make-up look (`facet.tsv`) - each take one
of eight donors (the original and S A B C D E F), picked by a different combination of u and v
per facet, so the 16 differ in more than their shape. Writes `data/character/base.tsv`
(`make` reads it)."""
import facet
import table

SHAPE = ('face.long', 'chin.long') + tuple('width.%d' % n for n in range(1, 8))
STEP = (0.0, 1 / 3, 2 / 3, 1.0)


def bases():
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
    lines = ['# Written by script/character bases: the 16 base faces, a 4 by 4 grid - the',
             '# shape mixed between four fitted faces (basecorner.tsv), the other facets each',
             '# one of eight donors (facet.tsv). Do not edit.', '#',
             '# character\tkey\tname\thair\tafter', '# set\tcharacter\tcontrol\tvalue',
             '# colour\tcharacter\tlook\tcolour']
    n = 0
    for v_idx, v in enumerate(STEP):
        for u_idx, u in enumerate(STEP):
            n += 1
            key = 'ls-base-%02d' % n
            weight = ((1 - u) * (1 - v), u * (1 - v), (1 - u) * v, u * v)
            corners = (a, b, c, d)
            mix = {s: sum(w * corners[i][s] for i, w in enumerate(weight)) for s in SHAPE}
            share = ', '.join('%s %d%%' % (nm, round(100 * w)) for (nm, _), w in zip(corner, weight) if w > 0.01)
            layers = {f: facet.donor_of(f, u_idx, v_idx) for f in facet.SPREAD}
            layer_words = ', '.join('%s %s' % (f, layers[f]) for f in facet.SPREAD)
            lines.append('character\t%s\tPhigal base %02d\tstrand\tShape: %s; %s' % (key, n, share, layer_words))
            lines += ['set\t%s\t%s\t%.3f' % (key, s, x) for s, x in mix.items()]
            set_rows, colour_rows = {}, {}
            for f, d_ in layers.items():
                set_rows.update(donor[d_]['set'].get(f, {}))
                colour_rows.update(donor[d_]['colour'].get(f, {}))
            lines += ['set\t%s\t%s\t%.3f' % (key, s, float(x)) for s, x in set_rows.items()]
            lines += ['colour\t%s\t%s\t%s' % (key, look, x) for look, x in colour_rows.items()]
    (table.DATA / 'base.tsv').write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
    print('bases: 16 written to base.tsv')
