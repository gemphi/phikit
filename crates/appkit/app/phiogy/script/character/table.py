"""The tables of `data/character` and the places they name."""
import os
import re
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent.parent
DATA = HERE / 'data' / 'character'
ASSET = HERE / 'asset' / 'character'


def rows(name):
    """A table's rows, each its cells; notes and empty lines left out."""
    text = (DATA / ('%s.tsv' % name)).read_text(encoding='utf-8')
    return [line.split('\t') for line in text.splitlines() if line.strip() and not line.startswith('#')]


def written(path, text, **kw):
    """path.write_text, tried patiently: writing hundreds of small files fast, on this machine,
    now and then hits a transient `OSError: Invalid argument` that waiting always clears - the
    same character's files more than once, so likely another process (the puikit/phigal app's
    own sync, reading this same asset folder) holding a brief lock, not a fault in what is
    written. Worth a couple of minutes' patience rather than losing a 56-character rebuild."""
    for attempt in range(20):
        try:
            return path.write_text(text, **kw)
        except OSError:
            if attempt == 19:
                raise
            time.sleep(min(0.3 * (attempt + 1), 3.0))


def of(table, word):
    """The rows of a table that begin with a word, that word dropped."""
    return [row[1:] for row in table if row[0] == word]


def one(table, word):
    """The one row beginning with a word."""
    return of(table, word)[0]


def place(where):
    """A folder of the person's the tables name, as data/place.tsv's `where` does;
    `reference` is the workspace's ext/phigal, where every original the characters come from is
    kept (reference/README.md)."""
    home = Path(os.environ.get('USERPROFILE') or Path.home())
    known = {'home': home, 'download': home / 'Downloads', 'document': home / 'Documents', 'desktop': home / 'Desktop', 'asset': HERE / 'asset',
             'reference': HERE.parents[4] / 'ext' / 'phigal'}
    return known[where]


def source():
    """What data/character/source.tsv says: the file, the work folder, the rig, the parts and the looks."""
    table = rows('source')
    blend, work = one(table, 'blend'), one(table, 'work')
    part = [{'folder': f, 'file': file, 'key': k, 'level': level, 'object': name.strip()} for f, file, k, level, name in of(table, 'part')]
    return {
        'blend': place(blend[0]) / blend[1], 'work': place(work[0]) / work[1],
        'rig': one(table, 'rig')[0], 'face': one(table, 'face')[0], 'head': one(table, 'head')[0],
        'part': part, 'look': {material: look for material, look in of(table, 'look')},
    }


def look_name(material, known):
    """A material's look: the one the table gives, else its own name, its number and marks dropped."""
    if material in known:
        return known[material]
    bare = re.sub(r'\.\d+$', '', material)
    if bare in known:
        return known[bare]
    return re.sub(r'[^a-z0-9]+', '_', bare.lower()).strip('_') or 'look'


def prim(name):
    """A name as USD takes it: letters, digits and `_`, not beginning with a digit."""
    word = re.sub(r'[^A-Za-z0-9_]', '_', name)
    return ('_' + word) if word[:1].isdigit() else word
