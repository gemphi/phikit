"""The eight layers of customisation (`data/character/facet.tsv`): a base face's eyes, brows,
nose, chin, cheeks, mouth, skin and make-up look, each taken whole from one of eight donors -
the original and the seven faces already measured off the sketches (S A B C D E F) - so every
option is a face already judged, not a number invented loose. `base.py` picks a donor per facet
per base by a different combination of the shape grid's own two indices, so two bases rarely
share more than a layer or two even where their shape is close."""
import table

DONOR = ('rest', 's', 'a', 'b', 'c', 'd', 'e', 'f')
KEY = {'rest': 'ls-face-01', 's': 'ls-face-01-s', 'a': 'ls-face-01-a', 'b': 'ls-face-01-b',
       'c': 'ls-face-01-c', 'd': 'ls-face-01-d', 'e': 'ls-face-01-e', 'f': 'ls-face-01-f'}
# facet: (multiplier on the shape grid's u index, on its v index, an offset), mod 8 - a
# different combination for every facet, so the donor picked for one layer does not track the
# donor picked for another.
SPREAD = {'skin': (1, 3, 0), 'eye': (3, 1, 1), 'mouth': (1, 5, 2), 'chin': (5, 1, 3),
          'cheek': (1, 7, 4), 'brow': (7, 3, 5), 'nose': (3, 5, 6), 'look': (5, 7, 7)}


def donor_of(facet, u_idx, v_idx):
    """The donor a base at grid position (u_idx, v_idx) takes for one facet."""
    a, b, c = SPREAD[facet]
    return DONOR[(a * u_idx + b * v_idx + c) % len(DONOR)]


def options():
    """Every donor's own figures and colours, grouped by facet: `{donor: {'set': {facet:
    {control: value}}, 'colour': {facet: {look: colour}}}}`."""
    rows = table.rows('variant')
    mapped = table.rows('facet')
    # The lip's bow and the lash's own stretch and curl (morph.bowed, morph.lashed) are read
    # straight off a character's values, never through a bone in control.tsv, so they are not
    # among the rows below; named here so they still count as controls, not colours.
    controls = {key for key, *_ in table.of(table.rows('control'), 'control')} | {
        'lip.bow.peak', 'lip.bow.dip', 'lip.bow.at', 'lash.long', 'lash.curl'}
    control_facet, colour_facet = {}, {}
    for row in mapped:
        if row[0] in SPREAD and len(row) == 2:
            (control_facet if row[1] in controls else colour_facet)[row[1]] = row[0]
    tone = {donor: colour for donor, colour in table.of(mapped, 'tone')}
    out = {donor: {'set': {}, 'colour': {}} for donor in DONOR}
    for who, control, value in table.of(rows, 'set'):
        facet = control_facet.get(control)
        donor = next((d for d, name in KEY.items() if name == who), None)
        if facet and donor:
            out[donor]['set'].setdefault(facet, {})[control] = value
    for who, look, colour in table.of(rows, 'colour'):
        facet = colour_facet.get(look)
        donor = next((d for d, name in KEY.items() if name == who), None)
        if facet and donor:
            out[donor]['colour'].setdefault(facet, {})[look] = colour
    for donor, colour in tone.items():
        out[donor]['colour'].setdefault('skin', {})
        out[donor]['colour']['skin']['skin'] = colour
        out[donor]['colour']['skin']['nose'] = colour
    return out
