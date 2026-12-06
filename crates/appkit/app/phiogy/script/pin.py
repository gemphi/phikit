"""Phiogy's button for a phone's caption: the web's pin holding the bars.

Reads `data/pin.tsv`, the outer shape of appkit's pin
(`asset/icon/pin-open.svg`, its first path, drawn as that file draws it)
and Phiogy's bars (`asset/icon/phiogy-bar.svg`), and writes
`asset/icon/phiogy-pin.svg`: the pin's outline in its own 24 box, with
the bars filled in its middle, as high as the table says. Nothing is
drawn by eye: a new pin or new bars are a new run.

    python script/pin.py
"""

import io
import os
import re

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KIT = os.path.join(HERE, '..', '..', 'asset', 'icon', 'pin-open.svg')
BARS = os.path.join(HERE, 'asset', 'icon', 'phiogy-bar.svg')
OUT = os.path.join(HERE, 'asset', 'icon', 'phiogy-pin.svg')
TABLE = os.path.join(HERE, 'data', 'pin.tsv')


def table():
    rows = (line.rstrip('\n').split('\t') for line in io.open(TABLE, encoding='utf-8'))
    return {row[0]: float(row[1]) for row in rows if row and row[0] and not row[0].startswith('#')}


def numbers(path):
    """Every number of a path, as (x, y) pairs where they pair up."""
    return [float(n) for n in re.findall(r'-?\d+(?:\.\d+)?', path)]


def extent(path):
    """The box of a path's end points and corners: the bars are made of
    straight lines and quarter arcs that turn at those points."""
    commands = re.findall(r'([MLAZ])([^MLAZ]*)', path)
    xs, ys = [], []
    for command, body in commands:
        n = numbers(body)
        if command in 'ML':
            xs.append(n[0]); ys.append(n[1])
        if command == 'A':
            xs.append(n[5]); ys.append(n[6])
    return min(xs), min(ys), max(xs), max(ys)


def main():
    size = table()
    pin = io.open(KIT, encoding='utf-8').read()
    head = re.search(r'<svg ([^>]*)>', pin).group(1)
    stroke = ' '.join(re.findall(r'(stroke(?:-\w+)?="[^"]*")', head))
    outer = re.search(r'<path d="([^"]+)"', pin).group(1)
    bars = re.findall(r' d="([^"]+)"', io.open(BARS, encoding='utf-8').read())
    boxes = [extent(path) for path in bars]
    left, top = min(box[0] for box in boxes), min(box[1] for box in boxes)
    right, foot = max(box[2] for box in boxes), max(box[3] for box in boxes)
    scale = size['high'] / (foot - top)
    # In the middle of the pin's 24 box.
    x = 12 - (left + right) / 2 * scale
    y = 12 - (top + foot) / 2 * scale
    fmt = lambda n: ('%.4f' % n).rstrip('0').rstrip('.')
    text = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" role="img" aria-label="phiogy-pin">\n'
        '  <path d="%s" %s/>\n'
        '  <g transform="translate(%s %s) scale(%s)" fill="currentColor">\n%s  </g>\n'
        '</svg>\n'
    ) % (outer, stroke, fmt(x), fmt(y), fmt(scale), ''.join('    <path d="%s"/>\n' % path for path in bars))
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(text)
    print(OUT)


main()
