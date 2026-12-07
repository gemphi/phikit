"""The Acro Show's guide (acro.py tells the show): a page of the show - its trailer, its
sixteen seasons, every episode's picture with who is in its scene (the player, the phigal
who plays her, the look of the collection she is cut from), its music, its place and a line
or two of trivia - the show's story as the workspace's own story files are written, and a
sheet of all 64 pictures.

    python -I guide.py

All of it goes to the work folder's `singer/show`: `index.html` (with `font`, `city`),
`acro-show.json`, `sheet/episodes.jpg`."""
import html
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import acro
import episode
import plate
import table

from PIL import Image


def faces():
    """The phigal faces by key: each one's name."""
    return {key: name for key, name, *_ in table.of(table.rows('phigal'), 'character')}


def told(show):
    """The show as the page needs it: every season with its city, its colours, its host and
    star and its four episodes, each with its scene, music, place and trivia; every player."""
    rows, face = acro.rows(), faces()
    word = dict(table.of(rows, 'word'))
    fact = {}
    for part, line in table.of(rows, 'fact'):
        fact.setdefault(part, []).append(line)
    tone = lambda city: plate.toned(show['city'][city]['picture'], *(float(cell) for cell in table.one(rows, 'tone')))
    played = lambda one: face[one['person']] if one['person'] else word['lion']
    look = lambda one: one['look']['name'] if one['look'] else ''
    card = lambda one: {'key': one['key'], 'name': one['name'], 'kind': one['kind'], 'played': played(one), 'look': look(one), 'colour': one['look']['main'] if one['look'] else None, 'line': one['line']}
    star = next(one for one in show['player'].values() if one['kind'] == acro.STAR)
    seasons = []
    for season in show['season']:
        city, colour = show['city'][season['city']], tone(season['city'])
        host, celeb = show['player'][season['host']], show['player'][season['celeb']]
        fill = {'host': host['name'], 'hostlook': look(host), 'hostface': played(host), 'celeb': celeb['name'], 'celeblook': look(celeb), 'celebface': played(celeb), 'starface': played(star),
                'city': city['name'], 'land': city['land'], 'glow': colour['glow']}
        episodes = []
        for one in (one for one in show['episode'] if one['season'] == season['n']):
            part = show['part'][one['part'] - 1]
            zone = city['zone'][part['zone']]
            kind = 'pet' if part['key'] == 'couch' and celeb['person'] is None else part['key']
            episodes.append({**one, 'part': part['name'], 'scene': [card(who) for who in acro.scene(one, season, part, show['player'])], 'place': '%s, %s, %s' % (city['name'], zone['name'], zone['place'][part['place']]['name']),
                             'fact': [line.format(**fill) for line in fact.get(kind, []) + fact['all']], 'picture': 'episode/%s.jpg' % one['code']})
        seasons.append({'n': season['n'], 'title': season['title'], 'said': season['said'], 'city': city['name'], 'land': city['land'], 'about': city['said'], 'picture': 'city/%s.webp' % season['city'], 'tone': colour,
                        'host': card(host), 'celeb': card(celeb), 'episode': episodes})
    return {'title': show['title'], 'kind': show['kind'], 'said': show['said'], 'count': word['count'].format(seasons=len(seasons), episodes=len(show['episode']), minutes=show['minutes']), 'word': word,
            'season': seasons, 'player': [card(one) for one in show['player'].values()]}


def story(show):
    """The show's story as the workspace's story files are written (scripts/media): its
    world, its people, its seasons' arcs and every episode as title and what happens."""
    home = show['city'][show['season'][0]['city']]
    return {'id': 'sr_%s' % show['key'].replace('-', ''), 'kind': 'series', 'title': show['title'].title(), 'genre': show['kind'], 'runtime': show['minutes'], 'synopsis': show['said'],
            'world': {'place': '%s: %s' % (home['name'], home['said']), 'people': [{'name': one['name'], 'role': one['kind'], 'line': one['line']} for one in show['player'].values()]},
            'seasons': [{'title': season['title'], 'city': show['city'][season['city']]['name'], 'arc': season['said'], 'episodes': [[one['title'], one['said']] for one in show['episode'] if one['season'] == season['n']]} for season in show['season']]}


PAGE = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
@font-face { font-family: "phi text"; src: url("font/__TEXT__") format("woff2"); font-weight: 300; }
@font-face { font-family: "phi title"; src: url("font/__LOGO__") format("opentype"); font-weight: 300; }
:root { --glow: #b875ff; --floor: #725399; --night: #100c16; --ink: #f4f1f8; }
* { box-sizing: border-box; }
html { background: var(--night); transition: background .5s; }
body { margin: 0; font: 300 17px/1.5 "phi text", system-ui, sans-serif; color: var(--ink); background: linear-gradient(to right, color-mix(in srgb, var(--floor) 26%, var(--night)), var(--night) 64%); min-height: 100vh; transition: background .5s; }
main { max-width: 1240px; margin: 0 auto; padding: 40px 24px 96px; }
h1, h2, h3, p { margin: 0; font-weight: 300; }
.soft { color: color-mix(in srgb, var(--ink) 66%, transparent); }
.head { display: grid; grid-template-columns: minmax(0, 5fr) minmax(0, 7fr); gap: 40px; align-items: center; }
.head h1 { font: 300 clamp(48px, 8vw, 104px)/1 "phi title", "phi text", sans-serif; color: var(--glow); text-wrap: balance; }
.head .said { margin-top: 20px; max-width: 52ch; }
.head .count { margin-top: 12px; }
video { width: 100%; aspect-ratio: 16 / 9; border-radius: 18px; background: #000; display: block; }
.rail { display: grid; grid-template-columns: repeat(8, minmax(0, 1fr)); gap: 8px; margin: 56px 0 28px; }
.rail button { font: inherit; color: inherit; text-align: left; padding: 10px 12px; border-radius: 14px; border: 1px solid color-mix(in srgb, var(--ink) 14%, transparent); background: color-mix(in srgb, var(--ink) 5%, transparent); cursor: pointer; display: grid; gap: 2px; min-width: 0; }
.rail button b { font-weight: 300; font-size: 13px; color: var(--chip); }
.rail button span { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.rail button[aria-pressed="true"] { border-color: var(--chip); background: color-mix(in srgb, var(--chip) 20%, transparent); }
.rail button:focus-visible, .cast button:focus-visible { outline: 2px solid var(--glow); outline-offset: 2px; }
.season { display: grid; grid-template-columns: minmax(0, 7fr) minmax(0, 5fr); gap: 32px; align-items: center; margin-bottom: 28px; }
.season h2 { font: 300 clamp(34px, 5vw, 60px)/1.05 "phi title", "phi text", sans-serif; color: var(--glow); }
.season .where { margin: 8px 0 14px; }
.season img { width: 100%; max-height: 260px; object-fit: contain; }
.pair { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 18px; }
.who { display: inline-flex; align-items: center; gap: 10px; padding: 7px 14px 7px 9px; border-radius: 999px; background: color-mix(in srgb, var(--ink) 8%, transparent); }
.who i { width: 14px; height: 14px; border-radius: 50%; background: var(--dot, var(--glow)); flex: none; }
.who small { font-size: 13px; }
.grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 24px; }
.card { border-radius: 20px; overflow: hidden; background: color-mix(in srgb, var(--ink) 6%, transparent); display: grid; align-content: start; }
.card img { width: 100%; aspect-ratio: 16 / 9; object-fit: cover; display: block; }
.card .body { padding: 18px 20px 20px; display: grid; gap: 10px; }
.card .code { font-size: 13px; color: var(--glow); }
.card h3 { font-size: 26px; line-height: 1.15; }
.xray { display: grid; grid-template-columns: max-content minmax(0, 1fr); gap: 8px 16px; padding-top: 12px; border-top: 1px solid color-mix(in srgb, var(--ink) 12%, transparent); font-size: 15px; }
.xray dt { color: var(--glow); font-size: 13px; padding-top: 3px; }
.xray dd { margin: 0; display: grid; gap: 6px; }
.xray .who { background: none; padding: 0; }
.cast { margin-top: 72px; }
.cast h2 { font: 300 40px/1.1 "phi title", "phi text", sans-serif; color: var(--glow); margin-bottom: 20px; }
.people { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 12px; }
.person { padding: 14px 16px; border-radius: 16px; background: color-mix(in srgb, var(--ink) 6%, transparent); display: grid; gap: 4px; }
.person .who { background: none; padding: 0; font-size: 19px; }
.person small { font-size: 13px; }
.note { margin-top: 56px; font-size: 14px; max-width: 80ch; }
@media (max-width: 860px) { .head, .season, .grid { grid-template-columns: minmax(0, 1fr); } .rail { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
@media (prefers-reduced-motion: reduce) { html, body { transition: none; } }
</style>
</head>
<body>
<main>
  <section class="head">
    <div>
      <h1>__TITLE__</h1>
      <p class="count soft" id="count"></p>
      <p class="said" id="said"></p>
    </div>
    <video controls preload="metadata" poster="episode/s01e4.jpg" src="trailer.mp4" aria-label="trailer"></video>
  </section>
  <nav class="rail" id="rail" aria-label="seasons"></nav>
  <section id="season"></section>
  <section class="cast"><h2 id="cast-title"></h2><div class="people" id="people"></div></section>
  <p class="note soft" id="note"></p>
</main>
<script>
const show = __DATA__;
const word = show.word;
const made = (tag, cls, text) => { const one = document.createElement(tag); if (cls) one.className = cls; if (text !== undefined) one.textContent = text; return one; };
const who = (one, small) => { const chip = made('span', 'who'); const dot = made('i'); if (one.colour) dot.style.setProperty('--dot', one.colour); chip.append(dot, made('span', '', one.name)); if (small) chip.append(made('small', 'soft', word.played + ' ' + one.played)); return chip; };
function season(n) {
  const one = show.season[n - 1], root = document.documentElement, box = document.getElementById('season');
  for (const key of ['glow', 'floor', 'night']) root.style.setProperty('--' + key, one.tone[key]);
  for (const button of document.querySelectorAll('#rail button')) button.setAttribute('aria-pressed', button.dataset.n == n);
  box.replaceChildren();
  const top = made('div', 'season'), text = made('div');
  text.append(made('p', 'soft', word.season + ' ' + one.n + ', ' + word.album), made('h2', '', one.title), made('p', 'where soft', one.city + ' - ' + one.land + '. ' + one.about), made('p', '', one.said));
  const pair = made('div', 'pair');
  for (const kind of ['host', 'celeb']) { const chip = who(one[kind], true); chip.prepend(made('small', 'soft', word[kind])); pair.append(chip); }
  text.append(pair);
  const picture = made('img'); picture.src = one.picture; picture.alt = one.city; picture.loading = 'lazy';
  top.append(text, picture);
  const grid = made('div', 'grid');
  for (const part of one.episode) {
    const card = made('article', 'card'), image = made('img'), body = made('div', 'body'), xray = made('dl', 'xray');
    image.src = part.picture; image.alt = part.title; image.loading = 'lazy';
    body.append(made('p', 'code', part.code + ' - ' + part.part), made('h3', '', part.title), made('p', 'soft', part.said));
    const scene = made('dd'); for (const player of part.scene) scene.append(who(player, true));
    const facts = made('dd'); for (const line of part.fact) facts.append(made('span', 'soft', line));
    xray.append(made('dt', '', word.scene), scene, made('dt', '', word.music), made('dd', '', part.song + ' - ' + one.title), made('dt', '', word.place), made('dd', '', part.place), made('dt', '', word.trivia), facts);
    body.append(xray); card.append(image, body); grid.append(card);
  }
  box.append(top, grid);
}
document.getElementById('count').textContent = show.kind + '. ' + show.count + '.';
document.getElementById('said').textContent = show.said;
document.getElementById('cast-title').textContent = word.cast;
document.getElementById('note').textContent = word.note;
const rail = document.getElementById('rail');
for (const one of show.season) { const button = made('button'); button.type = 'button'; button.dataset.n = one.n; button.style.setProperty('--chip', one.tone.glow); button.append(made('b', '', word.season + ' ' + one.n), made('span', '', one.city)); button.addEventListener('click', () => season(one.n)); rail.append(button); }
const people = document.getElementById('people');
for (const one of show.player) { const card = made('div', 'person'); card.append(who(one), made('small', 'soft', word[one.kind] + ', ' + word.played + ' ' + one.played + (one.look ? ' - ' + one.look : '')), made('span', 'soft', one.line)); people.append(card); }
season(1);
</script>
</body>
</html>
'''


def sheet(show, out, across=8, wide=480):
    """Every episode's picture on one sheet, a season a half row."""
    tall = wide * 9 // 16
    whole = Image.new('RGB', (across * wide, -(-len(show['episode']) // across) * tall))
    for index, one in enumerate(show['episode']):
        path = episode.folder() / 'episode' / ('%s.jpg' % one['code'])
        if path.exists():
            whole.paste(Image.open(path).resize((wide, tall), Image.LANCZOS), ((index % across) * wide, (index // across) * tall))
    out.parent.mkdir(parents=True, exist_ok=True)
    whole.save(out, quality=88)
    return out


def run():
    show = acro.read()
    out = episode.folder()
    title = next(path for kind, name, path in table.of(table.rows('phi'), 'source') if (kind, name) == ('font', 'pill'))
    fonts = {'__TEXT__': acro.WORKSPACE / table.one(acro.rows(), 'face')[0], '__LOGO__': acro.WORKSPACE / title}
    (out / 'font').mkdir(parents=True, exist_ok=True)
    (out / 'city').mkdir(parents=True, exist_ok=True)
    page = PAGE.replace('__TITLE__', html.escape(show['title'])).replace('__DATA__', json.dumps(told(show), ensure_ascii=False).replace('</', '<\\/'))
    for mark, path in fonts.items():
        shutil.copyfile(path, out / 'font' / path.name)
        page = page.replace(mark, path.name)
    for season in show['season']:
        shutil.copyfile(show['city'][season['city']]['picture'], out / 'city' / ('%s.webp' % season['city']))
    (out / 'index.html').write_text(page, encoding='utf-8')
    (out / 'acro-show.json').write_text(json.dumps(story(show), ensure_ascii=False, indent=1), encoding='utf-8')
    print('guide: %s' % (out / 'index.html'))
    print('guide: %s' % sheet(show, out / 'sheet' / 'episodes.jpg'))


if __name__ == '__main__':
    run()
