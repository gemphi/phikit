"""`python script/character/cast.py` (from crates/appkit/app/phiogy; no Blender): write
kiro-v5..v8.tsv, 32 characters, each from named traits (face shape, eyes, brows, nose,
lips) turned into the face controls the other kiro files set by hand, a small variation of its
own on top (seeded by its name, so the same every run), its skin and make-up, and one of the
hair styles. The make-up is worked out from the skin and the lips as the hand-made files have it."""
import hashlib
import random
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent.parent / 'data' / 'character'

BASE = {'face.long': 1.0, 'jaw.width': 0.94, 'chin.width': 0.96, 'chin.long': 0.0, 'cheek.width': 0.98, 'cheek.full': 5,
        'ear.close': -3, 'eye.size': 0.95, 'lid.top': 6, 'lid.low': -4, 'eye.tilt': -4, 'eye.apart': 0.6,
        'brow.high': -6, 'brow.thin': 0.6, 'brow.tilt': -2, 'nose.width': 0.9, 'nose.long': 0.97, 'nose.tip': 0.88,
        'mouth.width': 0.95, 'lip.full': 1.15, 'lip.bow': -0.4, 'mouth.corner': 0.4, 'lip.bow.peak': 1.0,
        'lip.bow.dip': 0.5, 'lip.bow.at': 8.5, 'lip.top.full': 1.0, 'lip.bottom.full': 1.2}
TRAIT = {
    # face shape
    'oval': {'face.long': 1.03, 'jaw.width': 0.92, 'chin.width': 0.94, 'chin.long': -1},
    'round': {'face.long': 0.95, 'jaw.width': 0.96, 'chin.width': 0.98, 'chin.long': 1.5, 'cheek.full': 6.5},
    'heart': {'face.long': 0.99, 'jaw.width': 0.86, 'chin.width': 0.88, 'chin.long': 2.0, 'cheek.width': 1.01},
    'square': {'face.long': 1.0, 'jaw.width': 1.02, 'chin.width': 1.03, 'chin.long': -1, 'chin.out': 1.2},
    'long': {'face.long': 1.07, 'jaw.width': 0.91, 'chin.width': 0.93, 'chin.long': -2.5},
    'diamond': {'cheek.width': 1.04, 'cheek.full': 7, 'jaw.width': 0.88, 'chin.width': 0.9, 'chin.long': 1.0},
    # eyes
    'almond': {'eye.size': 0.92, 'lid.top': 7, 'lid.low': -5, 'eye.tilt': -5},
    'round-eyed': {'eye.size': 1.0, 'eye.open': 1.1, 'lid.top': 4, 'lid.low': -3, 'eye.tilt': -2},
    'monolid': {'eye.size': 0.86, 'lid.top': 13, 'lid.low': -11, 'eye.tilt': -2, 'eye.high': 0.8},
    'hooded': {'eye.size': 0.9, 'lid.top': 10, 'lid.low': -6, 'eye.tilt': -3},
    'upturned': {'eye.size': 0.94, 'eye.tilt': -7, 'lid.top': 6, 'lid.low': -5},
    'wide-set': {'eye.apart': 1.4},
    'close-set': {'eye.apart': 0.15},
    # brows
    'straight': {'brow.tilt': -5, 'brow.thin': 0.5, 'brow.high': -5},
    'arched': {'brow.tilt': 2, 'brow.thin': 0.68, 'brow.high': -8},
    'bold': {'brow.thin': 0.8, 'brow.tilt': 0, 'brow.high': -7},
    'soft': {'brow.thin': 0.54, 'brow.tilt': -3},
    # nose
    'button': {'nose.width': 0.78, 'nose.long': 0.85, 'nose.tip': 0.72},
    'straight-nose': {'nose.width': 0.86, 'nose.long': 0.98, 'nose.tip': 0.84},
    'broad': {'nose.width': 1.06, 'nose.long': 0.96, 'nose.tip': 1.04},
    'aquiline': {'nose.width': 0.9, 'nose.long': 1.04, 'nose.out': 2.5, 'nose.tip': 0.92},
    'roman': {'nose.width': 0.92, 'nose.long': 1.05, 'nose.out': 3.0, 'nose.tip': 0.94},
    # lips
    'full': {'lip.full': 1.4, 'lip.top.full': 1.08, 'lip.bottom.full': 1.45, 'lip.bow': -0.2, 'lip.bow.at': 10},
    'thin': {'lip.full': 0.98, 'lip.top.full': 0.92, 'lip.bottom.full': 1.05, 'lip.bow': -0.6},
    'bow': {'lip.bow.peak': 1.4, 'lip.bow.dip': 0.9, 'lip.bow.at': 7.0},
    'wide-mouth': {'mouth.width': 1.04, 'mouth.corner': 0.6},
    'petite': {'mouth.width': 0.86, 'lip.full': 1.05},
}
PALETTE = {
    'rainbow': ['#4a6fd0', '#ef6fa0', '#b6e046', '#f2873a', '#6a4cb0', '#f0f0ec'],
    'purple': ['#7a1fa0', '#8e2bb5', '#6c1a90', '#9a35c0', '#7a1fa0', '#8428aa'],
    'sunset': ['#e84393', '#fd79a8', '#fdcb6e', '#f0a050', '#e84393', '#fdcb6e'],
    'ocean': ['#0984e3', '#00cec9', '#74b9ff', '#0984e3', '#00cec9', '#dff9fb'],
    'blonde': ['#d8b56a', '#c9a050', '#e6cc8a', '#d8b56a', '#c9a050', '#e6cc8a'],
    'burgundy': ['#6d1a2a', '#8a2436', '#4a1018', '#6d1a2a', '#8a2436', '#4a1018'],
    'copper': ['#141010', '#141010', '#8a4a28', '#141010', '#a85a30', '#141010'],
}
# name, who, skin, iris, lip, hair colour, style, traits, braid palette, hat, what the hair is
CAST = [
    ('Imani', 'Tanzanian', '#5e3a28', '#1a1210', '#5a2a2a', '#0c0a08', 'box-braids', 'oval almond arched broad full', None, False, 'long black box braids'),
    ('Ayo', 'Yoruba Nigerian', '#6e4430', '#1e1410', '#6a3030', '#0c0a08', 'box-braids', 'heart upturned bold broad full', 'purple', False, 'purple box braids, as the purple band'),
    ('Sade', 'Nigerian-British', '#7a4a32', '#221610', '#7a3a38', '#0c0a08', 'box-braids', 'round round-eyed soft broad wide-mouth', 'rainbow', False, 'rainbow box braids, as the braided band'),
    ('Nala', 'Rwandan', '#4c2d20', '#141010', '#4a2222', '#0c0a08', 'box-braids', 'long almond straight straight-nose full', 'blonde', False, 'honey-blonde box braids'),
    ('Mariam', 'Sudanese', '#5a3424', '#181210', '#5a2828', '#0c0a08', 'box-braids', 'diamond hooded arched aquiline full', 'burgundy', False, 'burgundy box braids'),
    ('Jada', 'African American', '#8a5a3c', '#2a1a12', '#7a4040', '#0e0a08', 'cornrows', 'oval wide-set soft broad full', None, False, 'straight-back cornrows'),
    ('Rosa', 'Afro-Dominican', '#9a6a48', '#3a2818', '#8a4a48', '#3a2418', 'cornrows', 'heart round-eyed arched straight-nose bow', None, False, 'brown cornrows'),
    ('Wanjiru', 'Kikuyu Kenyan', '#5c3626', '#161010', '#5a2a28', '#0c0a08', 'cornrows', 'square almond bold broad full', 'sunset', False, 'cornrows in sunset colours'),
    ('Tiana', 'Afro-Brazilian', '#8c5a3a', '#2a1a10', '#7a3e3a', '#0e0a08', 'cornrows', 'round upturned soft broad wide-mouth', 'ocean', False, 'cornrows in ocean blues'),
    ('Elif', 'Turkish', '#e0bc98', '#3a2818', '#a05858', '#3a2a20', 'crown-braid', 'oval almond arched aquiline bow', None, False, 'dark brown crown braid'),
    ('Anya', 'Ukrainian', '#f4e2d4', '#5a7898', '#c48888', '#d8c088', 'crown-braid', 'heart round-eyed soft button petite', None, False, 'blonde crown braid'),
    ('Maren', 'Norwegian', '#f6e6dc', '#4a6a78', '#c08080', '#b86a40', 'crown-braid', 'long wide-set straight straight-nose thin', None, False, 'strawberry-blonde crown braid'),
    ('Mai', 'Thai', '#e8c4a0', '#2e2018', '#b87070', '#141010', 'braided-bun', 'round monolid straight button petite', None, False, 'braided bun at the back'),
    ('Gulnara', 'Kazakh', '#ecd0b4', '#2e2018', '#b87878', '#1a1210', 'braided-bun', 'diamond monolid straight straight-nose bow', None, False, 'braided bun, dark'),
    ('Esperanza', 'Quechua Peruvian', '#b8865e', '#241810', '#8a4848', '#121010', 'braided-bun', 'square almond bold aquiline full', None, False, 'black braided bun'),
    ('Kiri', 'Maori', '#a87856', '#2a1a12', '#8a4a44', '#1e1410', 'top-knot', 'square almond bold broad full', None, False, 'braided top-knot'),
    ('Ji-woo', 'Korean', '#f0d8c4', '#2a1e18', '#c87070', '#141010', 'top-knot', 'heart monolid straight button petite', None, False, 'high braided top-knot'),
    ('Amani', 'Eritrean', '#7a4c34', '#1a1210', '#6a3434', '#0c0a08', 'top-knot', 'long almond arched straight-nose full', 'copper', False, 'top-knot braided with copper'),
    ('Zola', 'Congolese', '#4a2a1c', '#121010', '#4a2020', '#0a0808', 'afro', 'round wide-set bold broad full', None, False, 'full round afro'),
    ('Marisol', 'Afro-Cuban', '#9a6444', '#2a1a10', '#8a4444', '#2a1a12', 'afro', 'oval round-eyed arched straight-nose wide-mouth', None, False, 'dark brown afro'),
    ('Ines', 'Afro-French', '#b07a52', '#3a2a18', '#9a5250', '#6a2e1c', 'afro', 'heart upturned soft button bow', None, False, 'auburn afro'),
    ('Folake', 'Igbo Nigerian', '#6a4030', '#1a1210', '#5a2a2a', '#0c0a08', 'puffs', 'round round-eyed soft broad full', None, False, 'two afro puffs'),
    ('Aaliyah', 'African American', '#9a6848', '#2a1a10', '#8a4a44', '#2a1a12', 'puffs', 'heart almond arched straight-nose bow', None, False, 'two brown puffs'),
    ('Lulu', 'Afro-Colombian', '#a06e4c', '#2a1a10', '#8a4848', '#0e0a08', 'puffs', 'diamond upturned bold broad wide-mouth', None, False, 'two high puffs'),
    ('Kemi', 'Jamaican', '#7e4e34', '#1e1410', '#6a3434', '#0c0a08', 'curly-crop', 'square almond straight broad full', None, False, 'close curly crop'),
    ('Leila', 'Iranian', '#dcb898', '#2a1a12', '#a05858', '#2a1a14', 'curly-crop', 'oval hooded bold roman bow', None, False, 'short dark curls'),
    ('Rania', 'Lebanese', '#e2c2a2', '#4a3020', '#a86060', '#5a3220', 'curly-crop', 'heart round-eyed arched aquiline full', None, False, 'chestnut curly crop'),
    ('Ayaka', 'Japanese', '#f4dcc8', '#2a1e18', '#c07878', '#141010', 'slick', 'oval monolid soft button petite', None, True, 'slicked back, under the clear hat'),
    ('Sofia', 'Greek', '#e4c4a4', '#3a2818', '#a86060', '#2a1e18', 'slick', 'long almond arched roman full', None, False, 'slicked back, dark'),
    ('Malia', 'Samoan', '#b07c58', '#2a1a12', '#8a4a48', '#121010', 'slick', 'round almond bold broad wide-mouth', None, True, 'slicked back, under the clear hat'),
    ('Catalina', 'Chilean', '#e6c6a6', '#4a3020', '#b06868', '#3a2418', 'strand', 'heart round-eyed soft straight-nose bow', None, True, 'long loose waves'),
    ('Meera', 'Tamil', '#a06c4a', '#1e140e', '#8a4444', '#0e0a08', 'tail', 'oval almond arched straight-nose full', None, False, 'long sleek ponytail'),
]
HAIR_SET = {'strand': {'hair.r.swing': 3, 'hair.l.swing': -3, 'hair.r.long': 1.15, 'hair.l.long': 1.15, 'hair.side.long': 1.2, 'hair.wave': 6, 'hair.wave.freq': 13},
            'tail': {'hair.r.swing': -10, 'hair.l.swing': -10, 'hair.r.long': 1.2, 'hair.l.long': 1.2, 'hair.side.long': 1.25, 'hair.wave': 0, 'hair.wave.freq': 14}}


def rgb(h):
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def hexed(c):
    return '#%02x%02x%02x' % tuple(max(0, min(255, round(v))) for v in c)


def mix(a, b, t):
    return [x + (y - x) * t for x, y in zip(a, b)]


def makeup(skin, lip):
    s, l = rgb(skin), rgb(lip)
    lum = sum(s) / 3
    grey = [lum * 0.72] * 3
    return {'skin': skin, 'nose': skin, 'lip': lip,
            'shadow': hexed(mix([v * 0.72 for v in s], grey, 0.45)),
            'liner': hexed(mix([10, 8, 8], [v * 0.2 for v in s], 0.5)),
            'blush': hexed(mix(s, l, 0.45)),
            'contour': hexed([s[0] * 0.8, s[1] * 0.76, s[2] * 0.74]),
            'highlight': hexed(mix(s, [255, 240, 224], 0.3)),
            'pearl': hexed(mix(l, [240, 192, 208], 0.55))}


def face(name, traits):
    value = dict(BASE)
    for t in traits.split():
        value.update(TRAIT[t])
    rng = random.Random(int(hashlib.md5(name.encode()).hexdigest()[:8], 16))
    for key in list(value):
        v = value[key]
        spread = 0.015 if abs(v) <= 1.6 and isinstance(v, float) and key not in ('lip.bow', 'mouth.corner') else 0.6
        value[key] = round(v + rng.uniform(-spread, spread), 3)
    return value


def write(part, cast):
    lines = ['# Kiro characters %d-%d of 64, written by script/character/cast.py from named traits: each its face' % (8 * part - 7 + 32, 8 * part + 32),
             '# shape, eyes, brows, nose and lips turned into the face controls, a small variation of its',
             '# own on top, its skin and make-up, and its hair (one of hairdo.tsv\'s, or the file\'s own).', '#',
             '# character\tkey\tname\thair\tafter']
    keys = ['kiro-v%d-%02d' % (part + 4, i + 1) for i in range(len(cast))]
    for key, (name, who, skin, iris, lip, hair, style, traits, palette, hat, said) in zip(keys, cast):
        lines.append('character\t%s\t%s\t%s\t%s: %s; %s' % (key, name, style, who, traits.replace(' ', ', '), said))
    lines += ['#', '# hat\tcharacter'] + ['hat\t%s' % k for k, c in zip(keys, cast) if c[9]]
    for key, (name, who, skin, iris, lip, hair, style, traits, palette, hat, said) in zip(keys, cast):
        lines += ['#', '# --- %s: %s - %s, %s ---' % (key.upper(), name, who, traits)]
        value = face(name, traits)
        value.update(HAIR_SET.get(style, {}))
        lines += ['set\t%s\t%s\t%g' % (key, k, v) for k, v in value.items()]
    lines += ['#', '# Colours: skin and make-up from the skin and the lips, the eyes, the hair, and the braids']
    for key, (name, who, skin, iris, lip, hair, style, traits, palette, hat, said) in zip(keys, cast):
        colour = makeup(skin, lip)
        colour.update(iris=iris, hair=hair)
        lines += ['#', '# %s: %s' % (key.upper(), name)] + ['colour\t%s\t%s\t%s' % (key, look, c) for look, c in colour.items()]
        if palette:
            lines += ['colour\t%s\tbraid%d\t%s' % (key, k + 1, c) for k, c in enumerate(PALETTE[palette])]
    (OUT / ('kiro-v%d.tsv' % (part + 4))).write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
    return keys


def main():
    """The four tables, 8 characters each."""
    for part in range(1, 5):
        print(part + 4, write(part, CAST[8 * (part - 1):8 * part]))


if __name__ == '__main__':
    main()
