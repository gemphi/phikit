"""Each drawing's make-up measured, so the brushes paint what the drawing has, not a guess:
from the upper lid's edge up toward the brow, the drawing's darkness against its own cheek
skin, across the eye. Written to `data/character/paint.tsv` (the brushes read it per character):
the shadow's strength, its reach at the inner and outer corner (the wing), the liner's
thickness, and the shadow's colour, all in millimetres by the fitted head's scale."""
import numpy as np
from PIL import Image

import table


def crop(where, name, left, top, right, bottom):
    """A sketch's face as the landmarks read it: cropped, 1000 wide, as floats 0 to 1."""
    whole = Image.open(table.place(where) / name).convert('RGB')
    box = (int(float(left) * whole.width), int(float(top) * whole.height), int(float(right) * whole.width), int(float(bottom) * whole.height))
    piece = whole.crop(box)
    piece = piece.resize((1000, round(piece.height * 1000 / piece.width)), Image.LANCZOS)
    return np.asarray(piece, dtype=np.float32) / 255.0


def lum(rgb):
    return rgb[..., 0] * 0.2126 + rgb[..., 1] * 0.7152 + rgb[..., 2] * 0.0722


def patch(pic, x, y, r=4):
    y0, x0 = int(round(y)), int(round(x))
    return pic[max(y0 - r, 0):y0 + r + 1, max(x0 - r, 0):x0 + r + 1].reshape(-1, 3).mean(axis=0)


def eye(pic, at, upper, brows, side):
    """One eye's shadow, measured: strength, reach (inner, outer) and liner thickness in crop
    units, and its colour."""
    suffix = '.r' if side == 'r' else ''
    pupil, low, wing = at['pupil' + suffix], at['eye.low' + suffix], at['nose.wing' + suffix]
    skin = lum(patch(pic, pupil[0], (low[1] + wing[1]) / 2, 6)[None, :])[0]
    xs_lid, ys_lid = [p[0] for p in upper], [p[1] for p in upper]
    brow_x, brow_y = zip(*sorted(brows))
    inner, outer = at['eye.in' + suffix][0], at['eye.out' + suffix][0]
    reach_at, strength, liner, dark = [], [], [], []
    for t in np.linspace(0.15, 0.9, 12):
        x = inner + (outer - inner) * t
        lid_y = float(np.interp(x, xs_lid, ys_lid))
        top_y = float(np.interp(x, brow_x, brow_y))
        if top_y >= lid_y - 3:
            continue
        ys = np.arange(lid_y, top_y, -0.5)
        column = np.array([lum(patch(pic, x, y, 1)[None, :])[0] for y in ys])
        d = np.clip((skin - column) / max(skin, 1e-3), 0.0, 1.0)
        # The liner: the near-black band at the lash line - darker than a third of the skin's
        # lightness, and darker than the shadow above it.
        floor_ = min(0.33 * skin, float(np.percentile(column, 10)) + 0.04)
        black = np.where(column < floor_)[0]
        line = (black[np.argmax(np.diff(np.append(black, 10 ** 6)) > 2)] + 1) * 0.5 if len(black) and black[0] < 4 else 0.0
        start = int(line / 0.5) + 2
        body = d[start:]
        if len(body) < 4:
            continue
        s = float(np.median(body[: max(4, len(body) // 3)]))
        half = np.where(body < 0.5 * s)[0]
        reach = (start + (half[0] if len(half) else len(body))) * 0.5
        reach_at.append((t, reach))
        strength.append(s)
        liner.append(line)
        dark.extend(patch(pic, x, y, 1) for y, v in zip(ys[start:], body) if v > 0.6 * s)
    if not reach_at:
        return None
    ts, rs = zip(*reach_at)
    inner_reach = float(np.mean([r for t, r in reach_at if t < 0.45] or rs))
    outer_reach = float(np.mean([r for t, r in reach_at if t > 0.6] or rs))
    colour = np.mean(dark, axis=0) if dark else np.array([0.4, 0.4, 0.4])
    return float(np.median(strength)), inner_reach, outer_reach, float(np.median(liner)), colour


def look():
    rows = table.rows('landmark')
    poses = {row[0]: [float(v) for v in row[1:]] for row in table.of(table.rows('fit'), 'pose')}
    lines = ['# Written by script/character look from the sketches: each drawing\'s make-up measured',
             '# (mm by the fitted head\'s scale). Do not edit; trace the lids or brows again and run it.', '#',
             '# paint\tcharacter\tlayer\tsetting\tvalue', '# colour\tcharacter\tlook\tcolour']
    for key, view, yaw, where, name, left, top, right, bottom, *_ in table.of(table.rows('sketch'), 'sketch'):
        if view != 'front' or key not in poses:
            continue
        pic = crop(where, name, left, top, right, bottom)
        at = {k: (float(x), float(y)) for char, k, x, y in table.of(rows, 'at') if char == key}
        per_mm = poses[key][3] / 1000.0
        found = []
        for side in ('l', 'r'):
            upper = sorted((float(x), float(y)) for char, s, n, x, y in table.of(rows, 'eyelid') if char == key and s == side and n == 'upper')
            suffix = '.r' if side == 'r' else ''
            brows = [at[k + suffix] for k in ('brow.in', 'brow.mid', 'brow.out') if k + suffix in at]
            if upper and len(brows) == 3:
                one = eye(pic, at, upper, brows, side)
                if one:
                    found.append(one)
        if not found:
            continue
        s = float(np.mean([f[0] for f in found]))
        inner = float(np.mean([f[1] for f in found])) / per_mm
        outer = float(np.mean([f[2] for f in found])) / per_mm
        line = float(np.mean([f[3] for f in found])) / per_mm
        c = np.mean([f[4] for f in found], axis=0)
        lines += ['paint\t%s\tshadow\tstrength\t%.2f' % (key, min(0.95, max(0.2, s * 1.15))),
                  'paint\t%s\tshadow\treach\t%.1f' % (key, max(2.0, inner)),
                  'paint\t%s\tshadow\twing\t%.1f' % (key, max(0.0, outer - inner)),
                  'paint\t%s\tliner\tthick\t%.2f' % (key, max(0.2, line)),
                  'colour\t%s\tshadow\t#%02x%02x%02x' % (key, *[int(round(255 * v)) for v in c])]
        print('look %s: shadow %.2f strong, reach %.1f mm inner, %.1f mm outer; liner %.2f mm; colour #%02x%02x%02x'
              % (key, s, inner, outer, line, *[int(round(255 * v)) for v in c]))
    (table.DATA / 'paint.tsv').write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
