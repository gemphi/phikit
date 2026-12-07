"""The Acro Show as its tables tell it (data/character/acro.tsv, episode.tsv): the show, its
players, its sixteen seasons - each in one of the sixteen Bold Cities, whose names, lands and
pictures are read where the workspace keeps them - and its 64 episodes, four a season. Only
told here: episode.py pictures them, trailer.py cuts the trailer, guide.py writes the guide."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import table

WORKSPACE = table.HERE.parents[4]
SLOT = ('twin', 'host', 'celeb')  # the players who stand on the stage as a second of the singer
STAR = 'star'


def rows():
    return table.rows('acro')


def slug(name):
    """A city's name as its folder is named."""
    return name.lower().replace(' ', '-')


def cities():
    """The sixteen cities by folder name: its number, name, land, what is said of it, its
    picture (the site's own), its large picture (the designer's render, whole, where this
    machine has it; else the site's), and its districts by key (each with its places by key)."""
    where, pictures, view = table.one(rows(), 'city')
    home, renders, front = table.one(rows(), 'large')
    told = json.loads((WORKSPACE / where).read_text(encoding='utf-8'))

    def large(one):
        folder = Path(one.get('source', told['source']).replace('{DL}', home).replace('{folder}', one['folder'])) / renders
        return next(iter(sorted(folder.glob(front))), None) if folder.is_dir() else None
    zone = {one['key']: {**one, 'place': {place['key']: place for place in one['places']}} for one in told['zones']}
    return {slug(one['name']): {'n': one['n'], 'name': one['name'], 'land': one['land'], 'said': one['desc'], 'picture': WORKSPACE / pictures / slug(one['name']) / view,
                                'large': large(one) or WORKSPACE / pictures / slug(one['name']) / view, 'zone': zone} for one in told['cities']}


def looks():
    """The looks of the collection (role.tsv): key to its name, the face that wears it and its
    two tones."""
    told = table.rows('role')
    tone = {}
    for key, _, main, deep, *_ in table.of(told, 'dress'):
        tone.setdefault(key, (main, deep))
    return {key: {'name': name, 'person': person, 'main': tone[key][0], 'deep': tone[key][1]} for key, name, _, person, _ in table.of(told, 'role')}


def players():
    """The show's players by key: its name, what it is, the face that plays it (none: the
    lion), the look of the collection it is cut from (none: the singer's own), its own
    colourway of the singer's look where the table names one, and a line on it."""
    told, known = rows(), looks()
    way = dict(table.of(told, 'way'))
    out = {}
    for key, name, kind, who, line in table.of(told, 'player'):
        look = known.get(who)
        out[key] = {'key': key, 'name': name, 'kind': kind, 'person': look['person'] if look else (None if who == '-' else who), 'look': {'key': who, **look} if look else None, 'way': way.get(key), 'line': line}
    return out


def seasons():
    """The seasons in order: number, city (folder name), title, the colour of Epikos's
    jacket, its host, its star guest, what happens."""
    return [{'n': int(n), 'city': city, 'title': title, 'way': way, 'host': host, 'celeb': celeb, 'said': said} for n, city, title, way, host, celeb, said in table.of(rows(), 'season')]


def parts():
    """The four parts of a season in order: number, key, name, district, place, what it is,
    and who is on the stage with Epikos (kind of player to where, turned, how she holds
    herself)."""
    told = rows()
    on = {}
    for part, kind, x, y, turn, how, what in table.of(told, 'on'):
        on.setdefault(part, {})[kind] = {'at': (float(x), float(y)), 'turn': float(turn), 'how': how, 'what': what}
    return [{'n': int(n), 'key': key, 'name': name, 'zone': zone, 'place': place, 'said': said, 'on': on.get(key, {})} for n, key, name, zone, place, said in table.of(told, 'part')]


def episodes():
    """The 64 episodes in order: its number in the show, its season and part, its code
    (s01e1), its title, its song, the move Epikos strikes in its picture, its shot, what
    happens."""
    told = [(int(season), int(part), *rest) for season, part, *rest in table.of(table.rows('episode'), 'episode')]
    return [{'n': index + 1, 'season': season, 'part': part, 'code': 's%02de%d' % (season, part), 'title': title, 'song': song, 'move': move, 'shot': shot, 'said': said} for index, (season, part, title, song, move, shot, said) in enumerate(sorted(told))]


def shots():
    """The stage's shots: name to where from, the middle shown, how wide, its lens."""
    return {name: (tuple(float(cell) for cell in cells[:3]), tuple(float(cell) for cell in cells[3:6]), float(cells[6]), float(cells[7])) for name, *cells in table.of(rows(), 'shot')}


def scene(episode, season, part, known):
    """Who is in an episode's picture: Epikos, whoever the part puts on the stage beside her
    (the season's own host and star), and the lion, who is always there."""
    star = next(one for one in known.values() if one['kind'] == STAR)
    pet = [one for one in known.values() if one['kind'] == 'pet']
    cast = {'twin': next(one for one in known.values() if one['kind'] == 'twin'), 'host': known[season['host']], 'celeb': known[season['celeb']]}
    beside = [cast[kind] for kind in SLOT if kind in part['on']]
    return [star, *[one for one in beside if one not in pet], *pet]


def read():
    """The whole show: its title and what is said of it, its cities, players, seasons, parts,
    episodes and shots."""
    told = rows()
    key, title, kind, minutes = table.one(told, 'show')
    return {'key': key, 'title': title, 'kind': kind, 'minutes': int(minutes), 'said': table.one(told, 'said')[0], 'city': cities(), 'player': players(), 'season': seasons(), 'part': parts(), 'episode': episodes(), 'shot': shots(),
            'size': tuple(int(cell) for cell in table.one(told, 'size'))}


if __name__ == '__main__':
    show = read()
    print('%s: %d seasons, %d episodes, %d players, %d cities' % (show['title'], len(show['season']), len(show['episode']), len(show['player']), len(show['city'])))
    for season in show['season']:
        city = show['city'][season['city']]
        print('  %2d %-16s %-14s (%s) host %s (%s), star %s' % (season['n'], season['title'], city['name'], city['land'], show['player'][season['host']]['name'], show['player'][season['host']]['person'], show['player'][season['celeb']]['name']))
        assert city['picture'].is_file(), city['picture']
