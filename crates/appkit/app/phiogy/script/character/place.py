"""Where each kind of the singer work is kept (data/character/place.tsv): one root under the
work folder, ordered by kind and then by id. A script asks for its kind's folder here and
names none itself.

    place.of('look')            the folder of a kind
    place.of('look', 'pink')    a folder or file under it, by id"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import table


def of(kind, *more):
    """A kind's folder under the work folder, and what is named under it."""
    folder = {name: where for name, where, *_ in table.of(table.rows('place'), 'place')}[kind]
    return table.source()['work'].joinpath(folder, *more)
