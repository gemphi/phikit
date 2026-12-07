"""The client's shoes (data/character/pal-shoe.tsv; pictures of 4 Dec - the look only): each
kind worn as the designer's shoe that stands nearest it, and the looks that wear each.
colourway.py dresses a look in the shoe heel.py's `worn` rows give it; put_on() gives the
looks named here their client's shoe instead, for this run only - heel.tsv, the other
session's, is only read."""
import table


def kinds():
    """The client's shoe to the designer's shoe that stands for it, its pictures and what it
    still lacks of the drawing."""
    return {kind: {'item': item, 'picture': picture.split('|'), 'lacks': '' if lacks == '-' else lacks}
            for kind, item, picture, lacks in table.of(table.rows('pal-shoe'), 'kind')}


def worn():
    """A look to the client's shoe it wears."""
    return {look: kind for look, kind in table.of(table.rows('pal-shoe'), 'wear')}


def put_on():
    """heel.worn() as it is, with the looks named here in their client's shoe."""
    import heel  # (needs Blender's own modules: read here, so the tables above read without them)
    known, own, wear = kinds(), heel.worn, worn()
    mine = {look: [known[kind]['item']] for look, kind in wear.items()}

    def worn_now():
        return {**own(), **mine}
    heel.worn = worn_now
    return mine
