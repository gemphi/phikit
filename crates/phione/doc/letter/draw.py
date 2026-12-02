"""Write every letter in data/letter/word.tsv as it will look, in a theme, into a folder, to look at.

    python draw.py [app] [theme|all] [out] [name=value ...]

app is a row set of data/letter/brand.tsv (phiogy); theme one of data/letter/theme.tsv (the app's own when left out),
or all, one folder each; out a folder (this one); name=value overrides a value, as mark=phiogy-mark.png
font=Phifing-Light.woff2 to look before the mark and the face are on the CDN. The frame is data/letter/letter.html, its
middle a part of part.tsv, its words word.tsv, its four layers shades of the theme's colour by shade.tsv. Phione fills
the same files the same way when it sends a letter (planned; it sends the words alone today).
"""

import re
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data" / "letter"
OWN = {"name": "Noor", "email": "noor.hale@example.com", "code": "482913", "link": "https://phiogy.com/#/verify?t=example",
       "minutes": "10", "hours": "24", "by": "Kai M", "handle": "noor.hale", "days": "4", "host": "smtpout.secureserver.net", "from": "hello@phiogy.com"}


def rows(name):
    """The rows of a table: tab-separated, # starts a note."""
    for line in (DATA / name).read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            yield line.split("\t")


def fill(text, values):
    """Every {name} the values know, filled; a value may hold names of its own, so three rounds."""
    for _ in range(3):
        text = re.sub(r"\{([a-z0-9.]+)\}", lambda m: values.get(m.group(1), m.group(0)), text)
    return text


def rgb(hex_):
    return [int(hex_[i:i + 2], 16) for i in (1, 3, 5)]


def mix(colour, toward, share):
    """`share` percent of the colour, the rest toward the other, as CSS color-mix in srgb."""
    a, b = rgb(colour), rgb(toward)
    return "#" + "".join(f"{round(x * share / 100 + y * (100 - share) / 100):02x}" for x, y in zip(a, b))


def lightness(hex_):
    r, g, b = (c / 255 for c in rgb(hex_))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def shades(colour):
    """A theme's colour as the letter's layers and inks (shade.tsv): softened to the base, the frame from it, and each
    layer inside the one round it with an overlay of white light, worked out as plain colours."""
    table = list(rows("shade.tsv"))
    pick = lambda kind: {row[1]: row[2:] for row in table if row[0] == kind}
    toward, frame, light, ink = pick("toward"), pick("frame"), pick("light"), pick("ink")
    (soft_to, (soft_share,)), = pick("base").items()
    base = mix(colour, toward[soft_to][0], int(soft_share))
    out = {f"one.{end}": mix(base, toward["black"][0], int(share[0])) for end, share in frame.items()}
    fade = int(light["fade"][0]) / 100
    under = out["one.fill"]
    for layer in ("two", "three", "four"):
        glow = int(light[layer][0])
        out[f"{layer}.from"] = mix(under, toward["white"][0], 100 - glow)
        out[f"{layer}.to"] = mix(under, toward["white"][0], round(100 - glow * fade))
        out[f"{layer}.fill"] = mix(under, toward["white"][0], round(100 - glow * (1 + fade) / 2))
        under = out[f"{layer}.fill"]
    out.update({name: mix(base, toward[to][0], int(share)) for name, (to, share) in ink.items()})
    out["one.ink"] = out["ink"] if lightness(out["one.fill"]) > float(pick("turn")["light.at"][0]) else "#ffffff"
    return out


def draw(app="phiogy", theme=None, out=None, given=()):
    out = Path(out) if out else Path(__file__).resolve().parent
    brand = {key: value for who, key, value in rows("brand.tsv") if who == app}
    brand.update(dict(pair.split("=", 1) for pair in given))
    themes = {tid: colour for tid, _, colour in rows("theme.tsv")}
    chosen = list(themes) if theme == "all" else [theme or brand["theme"]]
    part = {row[0]: (row[1] if len(row) > 1 else "") for row in rows("part.tsv")}
    word = {}
    for letter, field, words in rows("word.tsv"):
        word.setdefault(letter, {})[field] = words
    frame = (DATA / "letter.html").read_text(encoding="utf-8")
    for tid in chosen:
        place = out / tid if len(chosen) > 1 else out
        place.mkdir(parents=True, exist_ok=True)
        base = {**brand, **shades(themes[tid]), **OWN, "app": app.capitalize()}
        if base["one.ink"] != "#ffffff" and "mark.dark" in base:
            base["mark"] = base["mark.dark"]
        for letter, words in word.items():
            values = {**base, **{key: fill(value, base) for key, value in words.items()}}
            values["block"] = fill(part[words["part"]], values)
            page = fill(frame, values)
            left = sorted(set(re.findall(r"\{[a-z0-9.]+\}", page)))
            assert not left, f"{tid}/{letter}: nothing fills {left}"
            (place / f"{letter}.html").write_text(page, encoding="utf-8", newline="\n")
    print(f"{len(word)} letters in {len(chosen)} theme(s) written in {out}")


if __name__ == "__main__":
    args = sys.argv[1:]
    given = [a for a in args if "=" in a]
    plain = [a for a in args if "=" not in a]
    draw(*(plain[:3]), given=given)
