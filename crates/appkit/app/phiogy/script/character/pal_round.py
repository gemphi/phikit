"""The Acro Show's competition (data/character/pal-round.tsv): each show - a season of acro.tsv,
in its own land - has its scenes, a lady of the wardrobe in her look on a chair; two scenes
meet in each match, the viewers' votes choose one, she goes on to the next round until one is
left; the prize is shared out by how far each scene went.

A show's scenes: each look of the wardrobe (pal-chair.tsv's options, in their order) on as many
chairs as the table says, the chairs turning on from look to look and show to show, so no show
seats a look on the same chair twice and the shows differ. Drawn so each of a look's scenes stands
in a part of the draw of its own (four chairs: four quarters) - her scenes meet each other only
in the last rounds, and every first-round match is two different looks.

    python -I pal_round.py [season ...]   each show's draw, its matches as voted so far (the work
                                          folder's pal/round/<land>/vote.tsv), its prizes -
                                          bracket.tsv and bracket.png there

The pictures of the scenes are made by the wardrobe (pal_throne.py), one a scene."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import table


def told():
    rows = table.rows('pal-round')
    many, looks, chairs, show_turn, chair_turn = (int(cell) for cell in table.one(rows, 'scene'))
    amount, currency = table.one(rows, 'prize')
    return {'many': many, 'looks': looks, 'chairs': chairs, 'turn': (show_turn, chair_turn),
            'round': [(name, int(count)) for name, count in table.of(rows, 'round')],
            'prize': (float(amount), currency), 'share': {name: float(cell) for name, cell in table.of(rows, 'share')},
            'vote': table.one(rows, 'vote')[0]}


def shows():
    """The seasons: number, land, title."""
    return [{'number': int(number), 'land': land, 'title': title} for number, land, title, *_ in table.of(table.rows('acro'), 'season')]


def scenes(show, plan, chairs):
    """A show's scenes in seed order (seed 1 first): each a look, a chair's shape, the land."""
    looks = list(chairs['option'])[:plan['looks']]
    shapes = list(chairs['shape'])
    show_turn, chair_turn = plan['turn']
    found = [{'look': look, 'shape': shapes[(i + j * chair_turn + (show['number'] - 1) * show_turn) % len(shapes)], 'land': show['land']}
             for j in range(plan['chairs']) for i, look in enumerate(looks)]
    if len(found) != plan['many']:
        raise SystemExit('pal_round: %d looks on %d chairs make %d scenes, not %d' % (len(looks), plan['chairs'], len(found), plan['many']))
    for seed, scene in enumerate(found, 1):
        scene['seed'] = seed
    return found


def drawn(plan):
    """The draw: the scenes (by number) in the order they stand - the j-th chair of each look in
    the j-th part of the draw, the looks shuffled within it (a step coprime with their count),
    and differently in each part."""
    looks = plan['looks']
    step = next(k for k in (7, 5, 3, 1) if k < looks and all(looks % d for d in range(2, k + 1) if k % d == 0))
    return [j * looks + (k * step + j * 3) % looks + 1 for j in range(plan['chairs']) for k in range(looks)]


def voted(path):
    """The votes so far: (round, match) to each scene's votes."""
    if not path.exists():
        return {}
    found = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        cells = line.split('\t')
        if len(cells) == 4 and not line.startswith('#'):
            found.setdefault((cells[0], int(cells[1])), {})[int(cells[2])] = float(cells[3])
    return found


def played(plan, votes):
    """Each round's matches (seed against seed) and who went on - none where a match is not yet
    voted; and how far each seed went (the round it lost in, or `winner`)."""
    standing = drawn(plan)
    rounds, went = [], {}
    for name, count in plan['round']:
        matches, on = [], []
        for k in range(count // 2):
            a, b = standing[2 * k], standing[2 * k + 1]
            tally = votes.get((name, k + 1), {})
            winner = None
            if a and b and tally:
                winner = max((a, b), key=lambda seed: (tally.get(seed, 0.0), -seed))  # a tie: the lower number
                went[a if winner == b else b] = name
            matches.append((k + 1, a, b, winner, tally.get(a, 0.0), tally.get(b, 0.0)))
            on.append(winner)
        rounds.append((name, matches))
        standing = on
    if standing and standing[0]:
        went[standing[0]] = 'winner'
    return rounds, went


def prized(plan, went):
    """Each seed's earnings by how far it went."""
    amount, _ = plan['prize']
    return {seed: amount * plan['share'].get(stage, 0.0) for seed, stage in went.items()}


def written(folder, show, plan, cast, rounds, went):
    """The draw as a table and as a picture."""
    from PIL import Image, ImageDraw
    by = {scene['seed']: scene for scene in cast}
    pay = prized(plan, went)
    _, currency = plan['prize']
    name = lambda seed: '%d %s / %s' % (seed, by[seed]['look'].replace('look-', ''), by[seed]['shape']) if seed else '-'
    lines = ['# %s - %s: round, match, seed, seed, winner (- not yet voted), votes, votes' % (show['land'], show['title'])]
    lines += ['%s\t%d\t%s\t%s\t%s\t%g\t%g' % (round_, k, name(a), name(b), name(w), va, vb) for round_, matches in rounds for k, a, b, w, va, vb in matches]
    lines += ['# earnings (%s)' % currency] + ['%s\t%s\t%.0f' % (name(seed), went[seed], money) for seed, money in sorted(pay.items(), key=lambda item: -item[1])]
    text = '\n'.join(lines) + '\n'
    (folder / 'bracket.tsv').write_text(text, encoding='utf-8')
    row, column, top = 20, 250, 60
    page = Image.new('RGB', (column * (len(rounds) + 1) + 40, top + row * plan['many'] + 40), (244, 240, 234))
    pen = ImageDraw.Draw(page)
    pen.text((20, 16), 'Acro Show %d - %s (%s): %d scenes, %s %s to share' % (show['number'], show['title'], show['land'], plan['many'], '{:,.0f}'.format(plan['prize'][0]), currency), fill=(40, 40, 48))
    for c, (round_, matches) in enumerate(rounds):
        span = row * plan['many'] // (2 * len(matches))
        pen.text((20 + c * column, top - 18), round_, fill=(110, 90, 60))
        for k, a, b, w, _, _ in matches:
            for j, seed in enumerate((a, b)):
                y = top + (2 * (k - 1) + j) * span + span // 2 - 6
                pen.text((20 + c * column, y), name(seed), fill=(30, 30, 40) if seed and seed == w else (120, 120, 130))
            y1, y2 = top + (2 * (k - 1)) * span + span // 2, top + (2 * (k - 1) + 1) * span + span // 2
            x = 20 + c * column + column - 24
            pen.line((x, y1, x, y2), fill=(190, 180, 170))
            pen.line((x, (y1 + y2) // 2, x + 18, (y1 + y2) // 2), fill=(190, 180, 170))
    last = rounds[-1][1][0][3]
    pen.text((20 + len(rounds) * column, top + row * plan['many'] // 2 - 6), name(last) if last else 'winner', fill=(30, 30, 40))
    page.save(folder / 'bracket.png')
    return pay


def run(*only):
    import pal
    import pal_chair
    plan, chairs = told(), pal_chair.told()
    for show in shows():
        if only and str(show['number']) not in only and show['land'] not in only:
            continue
        folder = pal.folder() / 'round' / show['land']
        folder.mkdir(parents=True, exist_ok=True)
        cast = scenes(show, plan, chairs)
        rounds, went = played(plan, voted(folder / plan['vote']))
        pay = written(folder, show, plan, cast, rounds, went)
        ahead = next(((round_, k) for round_, matches in rounds for k, a, b, w, _, _ in matches if a and b and not w), None)
        print('round: show %2d %-11s %d scenes; %s; paid %.0f %s' % (show['number'], show['land'], len(cast),
              'next %s match %d' % ahead if ahead else 'played out', sum(pay.values()), plan['prize'][1]), flush=True)


if __name__ == '__main__':
    run(*sys.argv[1:])
