"""Copy the path's rows into data/screen.tsv and data/screen-record.tsv.

The rows are not written here by hand: one rows file is read by both
kits (the web's and this one). Until puikit holds it
(app/phiogy/public/data/screen.tsv and screen-record.tsv), the agreed
copy is the board the user approves screens on,
_review/plain-blue/index.html, whose two plain-text blocks (`screens`
and `records`) are those rows. This copies them unchanged, under a head
that says what they are, and adds the one record the board's renderer
writes by hand instead: what a flow's list of steps is headed with
(kind `flow`).

More screens approved apart from the board join it: a folder that
holds `rows.tsv` and `records.tsv` in the same columns (the character
builder's, _review/phigal-builder), named after the board. Its
`join.tsv`, where it has one, is records for lists the board already
has: each stands before the record of its kind its `before` names. A
row of a screen and row name the board already has takes the place of
the board's (all of that row, where its first part stood), and so does
a record of a kind and name it already has (the notifications',
_review/phiogy-notices); the rest go after the board's.

Usage: python script/screen.py <the board's index.html, or the folder
       that holds screen.tsv and screen-record.tsv> [<a folder of more
       screens> ...]
"""
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent.parent / "data"

SCREEN_HEAD = """# Every screen of the path, as data (appkit pui/path.rs draws them, all of
# them, with one renderer that knows parts and never screens). COPIED by
# script/screen.py from the one rows file both kits read: never edited
# here by hand. One line is one part:
#   screen   the screen it belongs to. `<screen>@<mode>` is that screen's
#            version for a layout mode; `row:<kind>` is the row a list
#            draws once for each record of that kind.
#   row      the row it sits in, in order of first appearance; a row
#            whose name begins `foot` sits at the foot, one whose name
#            begins `card` is a card of its own. Parts that share a row
#            name are one region.
#   place    start | middle | end (a row's three places)
#   part     back, title, logo, step (names a flow: a kind whose records
#            are its steps, in order; it reads which step of how many),
#            heading, text, note, say, field, button, quiet, small,
#            picture, photo, media, reel, shot (a picture file), qr,
#            name, radio (one of a list's records to pick), space,
#            list:<kind>, or nav:<kind>; and what a collection brings:
#            stage (where a character stands), tile (a record's
#            picture), swatch (a colour), tag (a small label),
#            tabs:<kind> (a kind's records as tabs, one open) and
#            grid:<kind> (a kind's records under one bar; `grid:@<kind>`
#            shows the kind the open tab of <kind> names). A row whose
#            name begins `side` stays beside the collection: over it in
#            a hand, the thin third at a desk.
#   value    its words (unused for a list). A field valued `@<kind>`
#            follows what is picked of that kind's radios: it shows the
#            picked record's note. `@<kind>.<field>` is that field of
#            the kind's picked record ({@<kind>.<field>} inside other
#            words), and `icon:<name>` an icon in place of words.
#   go       where a press goes: a screen, `back`, `mode:<mobile|
#            spatial|desktop>` or `surface:<gradient|filled>`; `like`
#            keeps what is worn and `undo` takes the last pick back
# The records are data/screen-record.tsv.
"""

RECORD_HEAD = """# The records the path's lists and flows show (data/screen.tsv), COPIED by
# script/screen.py with the screens: a record's kind, its name, a note,
# where a press on it goes, and after those any more of its fields as
# `key=value`. A flow is a kind whose records are its steps, in order
# (`join`); the kind `flow` names each flow, by what its list of steps
# is headed with. Rooms are the app's own where it has them
# (part/way.rs): the ones here stand in until it does.
"""

# What the board's renderer writes by hand over a flow's steps.
FLOW = "flow\tJoin phiogy\t-\tjoin\n"


def block(page: str, name: str) -> str:
    found = re.search(r'<script type="text/plain" id="%s">\n(.*?)</script>' % name, page, re.S)
    if not found:
        raise SystemExit(f"the board has no block `{name}`")
    return found.group(1)


def rows(source: pathlib.Path) -> tuple[str, str]:
    if source.is_dir():
        return (source / "screen.tsv").read_text(encoding="utf-8"), (source / "screen-record.tsv").read_text(encoding="utf-8")
    page = source.read_text(encoding="utf-8")
    return block(page, "screens"), block(page, "records")


def joined(record: str, more: str) -> str:
    """The records with each of `more` standing before the record of its
    kind that its `before` names; at the end where that is not there."""
    out = record.splitlines()
    for line in more.splitlines():
        cell = line.split("\t")
        before = next((part[len("before="):] for part in cell[4:] if part.startswith("before=")), None)
        kept = "\t".join(part for part in cell if not part.startswith("before="))
        at = next((index for index, known in enumerate(out) if known.split("\t")[:2] == [cell[0], before]), len(out))
        out.insert(at, kept)
    return "".join(line + "\n" for line in out)


def merged(known: str, more: str, width: int) -> str:
    """The known lines with the more lines: those of `more` whose first
    `width` cells a known line has take the known lines' place, all
    together where the first stood; the rest go after the known."""
    key = lambda line: tuple(line.split("\t")[:width])
    out, added = known.splitlines(), more.splitlines()
    replaced = {key(line) for line in added} & {key(line) for line in out}
    result, done = [], set()
    for line in out:
        if key(line) not in replaced:
            result.append(line)
        elif key(line) not in done:
            result.extend(one for one in added if key(one) == key(line))
            done.add(key(line))
    result.extend(one for one in added if key(one) not in replaced)
    return "".join(line + "\n" for line in result)


def main() -> None:
    screen, record = rows(pathlib.Path(sys.argv[1]))
    bare = lambda text: "".join(line + "\n" for line in text.splitlines() if line.strip() and not line.startswith("#"))
    screen, record = bare(screen), bare(record)
    # More approved screens join the board's, each folder in turn.
    for folder in map(pathlib.Path, sys.argv[2:]):
        read = lambda name: bare((folder / name).read_text(encoding="utf-8")) if (folder / name).exists() else ""
        record = joined(record, read("join.tsv"))
        screen, record = merged(screen, read("rows.tsv"), 2), merged(record, read("records.tsv"), 2)
    screen, record = SCREEN_HEAD + screen, RECORD_HEAD + record
    if "\nflow\t" not in record:
        record += FLOW
    # Both are whole before either file is opened.
    (HERE / "screen.tsv").write_text(screen, encoding="utf-8", newline="\n")
    (HERE / "screen-record.tsv").write_text(record, encoding="utf-8", newline="\n")
    print(len(screen.splitlines()), "lines of screens,", len(record.splitlines()), "of records")


main()
