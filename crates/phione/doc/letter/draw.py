"""Write every letter in data/letter/word.tsv as it will look, for an app, into a folder, to look at.

    python draw.py [app] [out] [name=value ...]

app is a row set of data/letter/brand.tsv (phiogy); out a folder (this one); name=value overrides a brand value, as
mark=phiogy-mark.png font=Phifing-Light.woff2 to look at it before the mark and the face are on the CDN. The frame is
data/letter/letter.html, its middle a part of data/letter/part.tsv, its words data/letter/word.tsv. Phione fills the
same files the same way when it sends a letter (planned; it sends the words alone today).
"""

import re
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data" / "letter"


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


def draw(app="phiogy", out=None, given=()):
    out = Path(out) if out else Path(__file__).resolve().parent
    brand = {key: value for who, key, value in rows("brand.tsv") if who == app}
    brand.update(dict(pair.split("=", 1) for pair in given))
    part = {name: html for name, html in rows("part.tsv")}
    word = {}
    for letter, field, words in rows("word.tsv"):
        word.setdefault(letter, {})[field] = words
    own = {"app": app.capitalize(), "name": "Noor", "email": "noor.hale@example.com", "code": "482913",
           "link": "https://phiogy.com/#/verify?t=example", "minutes": "10", "hours": "24"}
    frame = (DATA / "letter.html").read_text(encoding="utf-8")
    for letter, words in word.items():
        values = {**brand, **own, **{key: fill(value, {**brand, **own}) for key, value in words.items()}}
        values["block"] = fill(part[words["part"]], values)
        page = fill(frame, values)
        left = sorted(set(re.findall(r"\{[a-z0-9.]+\}", page)))
        assert not left, f"{letter}: nothing fills {left}"
        (out / f"{letter}.html").write_text(page, encoding="utf-8", newline="\n")
    print(f"{len(word)} letters written in {out}")


if __name__ == "__main__":
    args = sys.argv[1:]
    given = [a for a in args if "=" in a]
    plain = [a for a in args if "=" not in a]
    draw(*(plain[:2]), given=given)
