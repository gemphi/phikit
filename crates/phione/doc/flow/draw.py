"""Draw every screen of the Phione flow from screen.tsv, in the look of look.tsv.

    python draw.py            writes <screen>.svg beside this file

The words and the look are data; this only lays them out, top to bottom, in a
window, a phone, a page with its address, or a letter.
"""

import re
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent


def rows(name):
    """The rows of a table beside this file: tab-separated, # starts a note."""
    for line in (HERE / name).read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            yield line.split("\t")


LOOK = {row[0]: row[1] for row in rows("look.tsv")}
W, H, PAD = int(LOOK["wide"]), int(LOOK["tall"]), int(LOOK["pad"])
SIZE = {key[5:]: int(value) for key, value in LOOK.items() if key.startswith("size.")}
MARK_SVG = (HERE / LOOK["mark"]).read_text(encoding="utf-8")
MARK = (re.search(r'viewBox="([^"]+)"', MARK_SVG).group(1), re.search(r' d="([^"]+)"', MARK_SVG).group(1))
BAND = (f'<defs><linearGradient id="band" x1="0" x2="1" y1="0" y2="0"><stop offset="0" stop-color="{LOOK["band.from"]}"/>'
        f'<stop offset="0.32" stop-color="{LOOK["band.mid"]}"/><stop offset="0.64" stop-color="{LOOK["band.to"]}"/></linearGradient></defs>')


def wrap(words, size, room):
    """Words broken into lines that fit `room` pixels at `size` (a Light face runs about half its size a letter)."""
    most = max(8, int(room / (size * 0.52)))
    out, line = [], ""
    for word in words.split():
        match line:
            case "":
                line = word
            case _ if len(line) + 1 + len(word) <= most:
                line += " " + word
            case _:
                out.append(line)
                line = word
    return out + ([line] if line else [])


class Sheet:
    """One screen being drawn: the shapes so far and how far down the column is."""

    def __init__(self):
        self.shapes, self.y = [], PAD

    def put(self, shape):
        self.shapes.append(shape)

    def words(self, text, size, ink, x=PAD, room=W - 2 * PAD, gap=6):
        for line in wrap(text, size, room):
            self.y += size + 4
            self.put(f'<text x="{x}" y="{self.y}" font-size="{size}" fill="{LOOK[ink]}">{escape(line)}</text>')
        self.y += gap

    def box(self, x, y, wide, tall, fill, edge="edge", round_=10):
        self.put(f'<rect x="{x}" y="{y}" width="{wide}" height="{tall}" rx="{round_}" fill="{LOOK[fill]}" stroke="{LOOK[edge]}"/>')

    def label(self, text):
        self.words(text, SIZE["small"], "soft", gap=2)

    def field(self, label, value, chip=None, secret=False, tall=44):
        self.label(label)
        self.box(PAD, self.y, W - 2 * PAD, tall, "field")
        hint = value.startswith("~")
        shown = value[1:] if hint else value
        ink = "soft" if hint else "ink"
        size = SIZE["text"] + (4 if secret else 0)
        lines = wrap(shown, SIZE["text"], W - 2 * PAD - 90) if tall > 44 else [shown]
        for at, line in enumerate(lines):
            base = self.y + 27 + at * (SIZE["text"] + 6)
            self.put(f'<text x="{PAD + 14}" y="{base}" font-size="{size}" fill="{LOOK[ink]}">{escape(line)}</text>')
        match chip:
            case None:
                pass
            case word:
                self.box(W - PAD - 70, self.y + 8, 60, 28, "bar", "bar", 14)
                self.put(f'<text x="{W - PAD - 40}" y="{self.y + 27}" font-size="{SIZE["small"]}" fill="{LOOK["blue"]}" text-anchor="middle">{word}</text>')
        self.y += tall + 14

    def button(self, text, primary):
        fill, ink, edge = ("blue", "on.blue", "blue") if primary else ("face", "blue", "edge")
        self.box(PAD, self.y, W - 2 * PAD, 46, fill, edge, 23)
        self.put(f'<text x="{W / 2}" y="{self.y + 29}" font-size="{SIZE["text"] + 1}" fill="{LOOK[ink]}" text-anchor="middle">{escape(text)}</text>')
        self.y += 58

    def code(self, digits):
        cell, gap = 40, 8
        left = (W - (len(digits) * cell + (len(digits) - 1) * gap)) / 2
        for at, digit in enumerate(digits):
            x = left + at * (cell + gap)
            self.box(x, self.y, cell, 52, "field", "blue", 8)
            self.put(f'<text x="{x + cell / 2}" y="{self.y + 36}" font-size="{SIZE["code"]}" fill="{LOOK["ink"]}" text-anchor="middle">{digit}</text>')
        self.y += 68

    def band(self, name):
        """A letter's head: the app's blues side to side, its mark and its name."""
        tall = 56
        self.put(f'<rect x="{PAD}" y="{self.y}" width="{W - 2 * PAD}" height="{tall}" rx="12" fill="url(#band)"/>')
        self.put(f'<svg x="{PAD + 14}" y="{self.y + 12}" width="32" height="32" viewBox="{MARK[0]}"><path fill-rule="evenodd" d="{MARK[1]}" fill="{LOOK["band.ink"]}"/></svg>')
        self.put(f'<text x="{PAD + 54}" y="{self.y + 35}" font-size="{SIZE["head"]}" fill="{LOOK["band.ink"]}">{escape(name or LOOK["mark.name"])}</text>')
        self.y += tall + 16

    def well(self, digits):
        """A letter's code: large, in threes, in its well."""
        shown = " ".join(digits[at:at + 3] for at in range(0, len(digits), 3))
        self.box(PAD, self.y, W - 2 * PAD, 64, "well", "well", 12)
        self.put(f'<text x="{W / 2}" y="{self.y + 43}" font-size="{SIZE["code"] + 6}" fill="{LOOK["ink"]}" text-anchor="middle">{escape(shown)}</text>')
        self.y += 78

    def row(self, text, action):
        self.box(PAD, self.y, W - 2 * PAD, 48, "face")
        for at, line in enumerate(wrap(text, SIZE["text"], W - 2 * PAD - 110)[:2]):
            self.put(f'<text x="{PAD + 14}" y="{self.y + 22 + at * 16}" font-size="{SIZE["text"] - 1}" fill="{LOOK["ink"]}">{escape(line)}</text>')
        self.box(W - PAD - 86, self.y + 10, 76, 28, "bar", "bar", 14)
        self.put(f'<text x="{W - PAD - 48}" y="{self.y + 29}" font-size="{SIZE["small"]}" fill="{LOOK["blue"]}" text-anchor="middle">{escape(action)}</text>')
        self.y += 58

    def tabs(self, names):
        x = PAD
        for at, name in enumerate(names.split("|")):
            wide = len(name) * SIZE["small"] * 0.55 + 24
            fill, ink = ("blue", "on.blue") if at == 0 else ("bar", "soft")
            self.box(x, self.y, wide, 28, fill, fill, 14)
            self.put(f'<text x="{x + wide / 2}" y="{self.y + 19}" font-size="{SIZE["small"]}" fill="{LOOK[ink]}" text-anchor="middle">{escape(name)}</text>')
            x += wide + 6
        self.y += 42

    def letter_line(self, label, value):
        self.put(f'<text x="{PAD}" y="{self.y + 16}" font-size="{SIZE["small"]}" fill="{LOOK["soft"]}">{escape(label)}</text>')
        for line in wrap(value, SIZE["text"] - 1, W - 2 * PAD - 70):
            self.y += SIZE["text"] + 4
            self.put(f'<text x="{PAD + 64}" y="{self.y}" font-size="{SIZE["text"] - 1}" fill="{LOOK["ink"]}">{escape(line)}</text>')
        self.y += 8

    def line(self):
        self.y += 4
        self.put(f'<line x1="{PAD}" y1="{self.y}" x2="{W - PAD}" y2="{self.y}" stroke="{LOOK["edge"]}"/>')
        self.y += 14

    def take(self, kind, text, more):
        """One row of screen.tsv drawn."""
        match kind:
            case "head":
                self.y += 6
                self.words(text, SIZE["head"], "ink", gap=10)
            case "text":
                self.words(text, SIZE["text"], "ink", gap=10)
            case "note":
                self.words(text, SIZE["small"], "soft", gap=10)
            case "good" | "bad":
                self.words(text, SIZE["small"] + 1, kind, gap=10)
            case "link":
                self.words(text, SIZE["text"], "blue", gap=10)
            case "field":
                self.field(text, more)
            case "paste":
                self.field(text, more, chip="Paste")
            case "secret":
                self.field(text, more, secret=True)
            case "area":
                self.field(text, more, tall=88)
            case "code":
                self.code(text)
            case "band":
                self.band(text)
            case "well":
                self.well(text)
            case "button" | "plain":
                self.button(text, kind == "button")
            case "row":
                self.row(text, more)
            case "tabs":
                self.tabs(text)
            case "from" | "to" | "subject":
                self.letter_line(text, more)
            case "line":
                self.line()
            case other:
                raise SystemExit(f"screen.tsv: no kind {other!r}")


def chrome(device, bar):
    """The window, phone, page or letter around a screen; and how far down its words start."""
    top = 44
    shapes = [f'<rect x="0.5" y="0.5" width="{W - 1}" height="{{tall}}" rx="18" fill="{LOOK["face"]}" stroke="{LOOK["edge"]}"/>']
    match device:
        case "window":
            shapes.append(f'<path d="M0.5 18.5a18 18 0 0 1 18-18h{W - 37}a18 18 0 0 1 18 18v{top - 18}h-{W - 1}z" fill="{LOOK["bar"]}"/>')
            shapes += [f'<circle cx="{22 + i * 16}" cy="22" r="5" fill="{LOOK["edge"]}"/>' for i in range(3)]
            shapes.append(f'<text x="{W / 2}" y="27" font-size="{SIZE["small"]}" fill="{LOOK["soft"]}" text-anchor="middle">{escape(bar)}</text>')
        case "page":
            shapes.append(f'<path d="M0.5 18.5a18 18 0 0 1 18-18h{W - 37}a18 18 0 0 1 18 18v{top - 18}h-{W - 1}z" fill="{LOOK["bar"]}"/>')
            shapes.append(f'<rect x="{PAD}" y="10" width="{W - 2 * PAD}" height="24" rx="12" fill="{LOOK["face"]}"/>')
            shapes.append(f'<text x="{PAD + 12}" y="26" font-size="{SIZE["small"] - 1}" fill="{LOOK["soft"]}">{escape(bar)}</text>')
        case "phone":
            shapes.append(f'<rect x="{W / 2 - 40}" y="12" width="80" height="20" rx="10" fill="{LOOK["ink"]}"/>')
            shapes.append(f'<text x="{PAD}" y="27" font-size="{SIZE["small"]}" fill="{LOOK["soft"]}">9:41</text>')
        case "mail":
            shapes.append(f'<path d="M0.5 18.5a18 18 0 0 1 18-18h{W - 37}a18 18 0 0 1 18 18v{top - 18}h-{W - 1}z" fill="{LOOK["bar"]}"/>')
            shapes.append(f'<text x="{PAD}" y="27" font-size="{SIZE["small"]}" fill="{LOOK["soft"]}">{escape(bar)}</text>')
        case other:
            raise SystemExit(f"screen.tsv: no frame {other!r}")
    return shapes, top + 8


def draw():
    order, screens = [], {}
    for row in rows("screen.tsv"):
        name, kind, text, more = (row + ["", ""])[:4]
        if name not in screens:
            order.append(name)
            screens[name] = []
        screens[name].append((kind, text, more))
    for name in order:
        (kind, device, bar), *rest = screens[name]
        assert kind == "frame", f"{name}: the first row is its frame"
        shapes, top = chrome(device, bar)
        sheet = Sheet()
        sheet.y = top
        for row in rest:
            sheet.take(*row)
        tall = max(H, sheet.y + PAD)
        body = "\n".join([s.replace("{tall}", str(tall - 1)) for s in shapes] + sheet.shapes)
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{tall}" viewBox="0 0 {W} {tall}" '
               f'font-family="{escape(LOOK["font"])}" font-weight="300">\n'
               f'{BAND}\n<rect width="{W}" height="{tall}" fill="{LOOK["ground"]}"/>\n{body}\n</svg>\n')
        (HERE / f"{name}.svg").write_text(svg, encoding="utf-8", newline="\n")
    print(f"{len(order)} screens drawn in {HERE}")


if __name__ == "__main__":
    draw()
