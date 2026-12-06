"""The ACRO LADY series' guide (lady.tsv tells the series): one page of the drama - the
lady and her brand, the four seasons with their twists, every episode's card with its cast
and the look it wears, and the house of sixteen friends with their posts - in the series'
own theme: PURE LIGHT in light mode, the dark kept for those who ask for it
(prefers-color-scheme). The story also goes out as the workspace's story files are written.

    py -3.13 -I script/character/lady.py guide

All of it goes to acro-lady/show: index.html (with font/), acro-lady.json."""
import html
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lady
import lady_episode
import table

WORKSPACE = table.HERE.parents[4]


def told():
    """The series as the page needs it."""
    rows = lady.rows()
    data = lady_episode.told()
    key, title, kind, minutes = table.one(rows, 'show')
    _, brand_title, brand_line = table.one(rows, 'brand')
    player = {cells[0]: {'key': cells[0], 'name': cells[1], 'kind': cells[2], 'look': cells[3], 'line': cells[4]} for cells in table.of(rows, 'player')}
    for name, post, line in table.of(rows, 'post'):
        player[name].update(post=post, duty=line)
    theme = {cells[0]: {'standing': cells[1], 'pure': cells[2], 'ground': cells[3], 'ink': cells[4]} for cells in table.of(rows, 'theme')}
    seasons = []
    for n, season_title, count, twist, said in table.of(rows, 'season'):
        n = int(n)
        episodes = []
        for (s, e), title_ in sorted(data['episode'].items()):
            if s != n:
                continue
            what = next(said_ for s2, e2, _, said_ in table.of(rows, 'episode') if (int(s2), int(e2)) == (s, e))
            cast = lady_episode.players(data['scene'].get((s, e), []), data['friend'])
            episodes.append({'code': lady_episode.code(s, e), 'title': title_, 'said': what, 'look': data['dress'][(s, e)],
                             'cast': [player[name]['name'] for name in cast], 'picture': 'episode/%s.jpg' % lady_episode.code(s, e)})
        seasons.append({'n': n, 'title': season_title, 'count': int(count), 'twist': twist, 'said': said, 'episode': episodes})
    return {'key': key, 'title': title, 'kind': kind, 'minutes': int(minutes), 'said': table.one(rows, 'said')[0],
            'brand': {'title': brand_title, 'line': brand_line}, 'theme': theme, 'player': list(player.values()), 'season': seasons}


PAGE = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
@font-face { font-family: "phi text"; src: url("font/__TEXT__") format("woff2"); font-weight: 300; }
@font-face { font-family: "phi title"; src: url("font/__LOGO__") format("opentype"); font-weight: 300; }
:root { --ground: __LIGHT_GROUND__; --ink: __LIGHT_INK__; --soft: color-mix(in srgb, var(--ink) 62%, transparent); --line: color-mix(in srgb, var(--ink) 12%, transparent); }
@media (prefers-color-scheme: dark) { :root { --ground: __DARK_GROUND__; --ink: __DARK_INK__; } }
* { box-sizing: border-box; }
html { background: var(--ground); }
body { margin: 0; font: 300 17px/1.5 "phi text", system-ui, sans-serif; color: var(--ink); background: var(--ground); min-height: 100vh; }
main { max-width: 1240px; margin: 0 auto; padding: 48px 24px 96px; }
h1, h2, h3, p { margin: 0; font-weight: 300; }
h1 { font: 300 clamp(48px, 8vw, 104px)/1 "phi title", "phi text", sans-serif; }
.said { margin-top: 20px; max-width: 62ch; }
.soft { color: var(--soft); }
.brand { margin-top: 14px; font-size: 15px; }
.season { margin-top: 64px; }
.season h2 { font: 300 clamp(32px, 5vw, 56px)/1.05 "phi title", "phi text", sans-serif; }
.season .twist { margin: 10px 0 20px; max-width: 70ch; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 20px; }
.card { border: 1px solid var(--line); border-radius: 18px; overflow: hidden; display: grid; align-content: start; background: color-mix(in srgb, var(--ink) 3%, transparent); }
.card img { width: 100%; aspect-ratio: 16 / 9; object-fit: cover; display: block; }
.card .body { padding: 14px 16px 16px; display: grid; gap: 6px; }
.card .code { font-size: 13px; color: var(--soft); }
.card h3 { font-size: 22px; line-height: 1.15; }
.card small { font-size: 13px; color: var(--soft); }
.cast { margin-top: 72px; }
.cast h2 { font: 300 40px/1.1 "phi title", "phi text", sans-serif; margin-bottom: 20px; }
.people { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 12px; }
.person { padding: 14px 16px; border: 1px solid var(--line); border-radius: 16px; display: grid; gap: 4px; }
.person b { font-weight: 300; font-size: 19px; }
.person small { font-size: 13px; color: var(--soft); }
</style>
</head>
<body>
<main>
  <h1>__TITLE__</h1>
  <p class="soft brand">__KIND__ - __COUNT__</p>
  <p class="said">__SAID__</p>
  <p class="brand soft">__BRAND__</p>
  __ROOMS__
  __SEASONS__
  <section class="cast"><h2>the house</h2><div class="people">__PEOPLE__</div></section>
</main>
</body>
</html>
'''


def rooms_html(rows):
    """The drama's rooms: a card a scene of the work so far, and the pages of their own
    (lady.tsv's room and link rows)."""
    cards = []
    for picture, name, line in table.of(rows, 'room'):
        cards.append('<article class="card"><img src="%s" alt="%s" loading="lazy" style="aspect-ratio:auto"><div class="body"><h3>%s</h3><p class="soft">%s</p></div></article>'
                     % (picture, html.escape(name), html.escape(name), html.escape(line)))
    for where, name, line in table.of(rows, 'link'):
        cards.append('<article class="card"><div class="body"><h3><a href="%s" style="color:inherit">%s</a></h3><p class="soft">%s</p></div></article>'
                     % (where, html.escape(name), html.escape(line)))
    return '<section class="season"><h2>the rooms</h2><div class="grid" style="margin-top:20px">%s</div></section>' % ''.join(cards)


def season_html(one):
    cards = []
    for ep in one['episode']:
        cast = ', '.join(ep['cast']) if ep['cast'] else 'her alone'
        cards.append('<article class="card"><img src="%s" alt="%s" loading="lazy"><div class="body"><p class="code">%s - wears the %s</p><h3>%s</h3><p class="soft">%s</p><small>with %s</small></div></article>'
                     % (ep['picture'], html.escape(ep['title']), ep['code'], html.escape(ep['look']), html.escape(ep['title']), html.escape(ep['said']), html.escape(cast)))
    return ('<section class="season"><p class="soft">season %d - %d episodes</p><h2>%s</h2><p class="twist">%s <span class="soft">The twist: %s</span></p><div class="grid">%s</div></section>'
            % (one['n'], one['count'], html.escape(one['title']), html.escape(one['said']), html.escape(one['twist']), ''.join(cards)))


def story(show):
    """The series as the workspace's story files are written."""
    return {'id': 'sr_%s' % show['key'].replace('-', ''), 'kind': 'series', 'title': show['title'].title(), 'genre': show['kind'], 'runtime': show['minutes'], 'synopsis': show['said'],
            'brand': show['brand'], 'theme': show['theme'],
            'people': [{'name': one['name'], 'role': one['kind'], 'post': one.get('post'), 'line': one['line']} for one in show['player']],
            'seasons': [{'title': one['title'], 'twist': one['twist'], 'arc': one['said'], 'episodes': [[ep['title'], ep['said']] for ep in one['episode']]} for one in show['season']]}


def run():
    import place
    lady.ready()
    show = told()
    out = place.of('show')
    (out / 'font').mkdir(parents=True, exist_ok=True)
    face = WORKSPACE / table.one(table.rows('acro'), 'face')[0]
    logo = WORKSPACE / next(path for kind, name, path in table.of(table.rows('phi'), 'source') if (kind, name) == ('font', 'pill'))
    for path in (face, logo):
        shutil.copyfile(path, out / 'font' / path.name)
    light, dark = show['theme']['light'], show['theme']['dark']
    page = (PAGE.replace('__TITLE__', html.escape(show['title'])).replace('__KIND__', html.escape(show['kind']))
            .replace('__COUNT__', '%d seasons, %d episodes, %d minutes each' % (len(show['season']), sum(len(s['episode']) for s in show['season']), show['minutes']))
            .replace('__SAID__', html.escape(show['said'])).replace('__BRAND__', html.escape('%s. %s' % (show['brand']['title'], show['brand']['line'])))
            .replace('__LIGHT_GROUND__', light['ground']).replace('__LIGHT_INK__', light['ink'])
            .replace('__DARK_GROUND__', dark['ground']).replace('__DARK_INK__', dark['ink'])
            .replace('__TEXT__', face.name).replace('__LOGO__', logo.name)
            .replace('__ROOMS__', rooms_html(lady.rows()))
            .replace('__SEASONS__', ''.join(season_html(one) for one in show['season']))
            .replace('__PEOPLE__', ''.join('<div class="person"><b>%s</b><small>%s</small><span class="soft">%s</span></div>'
                                           % (html.escape(one['name']), html.escape(one.get('post', one['kind'])), html.escape(one['line'])) for one in show['player'])))
    (out / 'index.html').write_text(page, encoding='utf-8')
    (out / 'acro-lady.json').write_text(json.dumps(story(show), ensure_ascii=False, indent=1), encoding='utf-8')
    print('lady: %s' % (out / 'index.html'))
