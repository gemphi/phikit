"""The Acro Show's trailer (data/character/trailer.tsv), cut on the beat of its own stand-in
sound (beat.py): cards lettered over a season's night, the stage live - Epikos passing from
move to move, the camera from shot to shot, everyone beside her in a canon after her - and
the finished pictures of episodes flashing by.

    python -I trailer.py [--cut]

`--cut`: the live pieces already pictured are cut together again (new lettering, new sound),
nothing pictured anew. The film goes to the work folder's `singer/show/trailer.mp4`; its
frames and what was pictured are kept under `singer/show/trailer`. The character file is
opened fresh and never saved."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import acro
import beat
import episode
import plate
import table

from PIL import Image, ImageDraw, ImageFilter, ImageFont


def rows():
    return table.rows('trailer')


def told():
    """The trailer as its table tells it: its film, its lettering, its cuts in order (each
    with the playing frame it begins on and how many it lasts)."""
    table_rows = rows()
    across, down, plays, pictured = (int(cell) for cell in table.one(table_rows, 'film'))
    tempo = int(table.one(table_rows, 'beat')[0])
    face = {kind: next(iter(sorted((episode.folder() / 'font').glob('%s.[ot]tf' % Path(path).stem))), None) for kind, path in table.of(table_rows, 'face')}
    assert all(face.values()), 'a face of the trailer is not made ready: run `python typeface.py`'
    cuts, first = [], 0
    for kind, beats, *cells in table.of(table_rows, 'cut'):
        count = round(int(beats) * 60 / tempo * plays)
        cuts.append({'kind': kind, 'beats': int(beats), 'cell': cells, 'first': first, 'count': count})
        first += count
    return {'size': (across, down), 'plays': plays, 'hold': plays // pictured, 'face': face, 'tall': dict(zip(('line', 'title', 'small'), (float(cell) for cell in table.one(table_rows, 'tall')))), 'cut': cuts, 'count': first}


def folder():
    return episode.folder() / 'trailer'


def eased(share):
    """A share of the way, slow to leave and slow to arrive."""
    return share * share * (3 - 2 * share)


def mixed(first, second, share):
    return tuple(a + (b - a) * share for a, b in zip(first, second))


def live(stage, show, film, index, cut):
    """A live piece pictured: the stage dressed for its episode, Epikos passing through its
    moves and everyone beside her through theirs, the camera from its first shot to its last.
    A picture for every held frame, as taken."""
    import act
    import venue
    code, moves, begin, end, _ = cut['cell']
    one = next(one for one in show['episode'] if one['code'] == code)
    season, part = show['season'][one['season'] - 1], show['part'][one['part'] - 1]
    tone = episode.dressed(stage, show, season, part)
    rigs = [stage['rig']] + [second['rig'] for kind, second in stage['second'].items() if kind in part['on'] and not all(thing.hide_render for thing in second['all'])]
    held = []
    for move in moves.split():
        episode.struck(stage, part, move)
        held.append([act.held(rig) for rig in rigs])
    count = cut['count'] // film['hold']
    for k in range(count):
        share = k / (count - 1)
        along = share * (len(held) - 1)
        leg = min(int(along), len(held) - 2)
        for rig, first, second in zip(rigs, held[leg], held[leg + 1]):
            act.between(rig, first, second, eased(along - leg))
        shot = [mixed(a, b, eased(share)) if isinstance(a, tuple) else a + (b - a) * eased(share) for a, b in zip(show['shot'][begin], show['shot'][end])]
        venue.aimed(stage['eye'], *shot)
        episode.taken(stage, show, season, tone, folder() / 'raw' / ('%02d-%03d.png' % (index, k)))
    print('trailer: cut %d live, %s, %d pictures' % (index, code, count), flush=True)


def lettered(image, film, lines, top, strength=1.0):
    """Lines of letters set in the middle of a picture, each (words, which height), from a
    height down (a share of the picture's), over their own soft shadow."""
    wide, tall = image.size
    layer = Image.new('RGBA', image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    y = top * tall
    for words, kind in lines:
        font = ImageFont.truetype(str(film['face'][kind]), int(film['tall'][kind] * tall))
        left, up, right, down = draw.textbbox((0, 0), words, font=font)
        draw.text(((wide - (right - left)) / 2 - left, y - up), words, font=font, fill=(255, 255, 255, int(255 * strength)))
        y += (down - up) * 1.55
    shadow = Image.new('RGBA', image.size, (0, 0, 0, 0))
    shadow.putalpha(layer.getchannel('A').filter(ImageFilter.GaussianBlur(wide * 0.012)))
    return Image.alpha_composite(Image.alpha_composite(image.convert('RGBA'), shadow), layer).convert('RGB')


def pushed(image, share, by):
    """A picture pushed in on, a share of the way to `by` closer."""
    wide, tall = image.size
    grow = 1 + by * share
    crop = (wide / grow, tall / grow)
    box = ((wide - crop[0]) / 2, (tall - crop[1]) / 2, (wide + crop[0]) / 2, (tall + crop[1]) / 2)
    return image.resize((wide, tall), Image.BICUBIC, box=box)


def night(show, film, season):
    """A season's night with its city afloat in the middle, for a card."""
    told_ = acro.rows()
    wide, tall = film['size']
    stars, beams, strength, *_, soft = (float(cell) for cell in table.one(told_, 'sky'))
    picture = show['city'][show['season'][season - 1]['city']]['large']
    tone = plate.toned(picture, *(float(cell) for cell in table.one(told_, 'tone')))
    return plate.night(film['size'], tone, picture, ((wide / 2, tall * 0.42), wide * 1.05), tall * 0.80, (wide / 2, tall * 0.84), int(stars), int(beams), strength, soft, season)


def named(image, film, show, code):
    """The players in an episode's scene named in a corner of the picture: who, and the
    phigal who plays each."""
    one = next(one for one in show['episode'] if one['code'] == code)
    cast = acro.scene(one, show['season'][one['season'] - 1], show['part'][one['part'] - 1], show['player'])
    wide, tall = image.size
    big, small = ImageFont.truetype(str(film['face']['small']), int(film['tall']['small'] * tall)), ImageFont.truetype(str(film['face']['small']), int(film['tall']['small'] * tall * 0.62))
    row, pad = film['tall']['small'] * tall * 1.9, wide * 0.022
    layer = Image.new('RGBA', image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    high = row * len(cast) + pad * 2.6
    box = (pad, tall - pad - high, pad + wide * 0.27, tall - pad)
    draw.rounded_rectangle(box, radius=pad * 0.6, fill=(8, 6, 14, 150))
    draw.text((box[0] + pad * 0.7, box[1] + pad * 0.45), 'in this scene', font=small, fill=(255, 255, 255, 170))
    for k, who in enumerate(cast):
        y = box[1] + pad * 1.6 + row * k
        draw.text((box[0] + pad * 0.7, y), who['name'], font=big, fill=(255, 255, 255, 255))
        draw.text((box[0] + pad * 0.7, y + film['tall']['small'] * tall * 1.02), ('phigal face %s' % who['person'][-2:]) if who['person'] else 'the lion', font=small, fill=(255, 255, 255, 150))
    return Image.alpha_composite(image.convert('RGBA'), layer).convert('RGB')


def frames(show, film):
    """Every playing frame of the trailer, in order."""
    wide, tall = film['size']
    for index, cut in enumerate(film['cut']):
        kind, cell, count = cut['kind'], cut['cell'], cut['count']
        match kind:
            case 'card':
                behind = night(show, film, int(cell[2]))
                for k in range(count):
                    yield lettered(pushed(behind, k / count, 0.07), film, [(cell[0], 'line'), (cell[1], 'small')], 0.60, min(1.0, k / 5))
            case 'title':
                behind = night(show, film, int(cell[0]))
                for k in range(count):
                    yield lettered(pushed(behind, k / count, 0.05), film, [(show['title'], 'title'), (cell[1], 'small')], 0.34, min(1.0, k / 4))
            case 'flash':
                codes = cell[0].split()
                each = count / len(codes)
                for k in range(count):
                    which = min(int(k / each), len(codes) - 1)
                    image = Image.open(episode.folder() / 'episode' / ('%s.jpg' % codes[which])).convert('RGB').resize(film['size'], Image.LANCZOS)
                    yield pushed(image, (k - which * each) / each, 0.10)
            case 'live':
                for k in range(count):
                    image = episode.laid(folder() / 'raw' / ('%02d-%03d.png' % (index, k // film['hold'])))
                    yield named(image, film, show, cell[0]) if cell[4] == 'names' and k > count * 0.2 else image


def filmed(film, sound):
    """The frames and the sound put together as a film (Blender's own film cutter)."""
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = film['size']
    scene.render.resolution_percentage, scene.render.fps = 100, film['plays']
    scene.frame_start, scene.frame_end = 1, film['count']
    settings = scene.render.image_settings
    if hasattr(settings, 'media_type'):
        settings.media_type = 'VIDEO'
    settings.file_format = 'FFMPEG'
    scene.render.ffmpeg.format, scene.render.ffmpeg.codec = 'MPEG4', 'H264'
    scene.render.ffmpeg.constant_rate_factor, scene.render.ffmpeg.audio_codec = 'HIGH', 'AAC'
    scene.render.ffmpeg.audio_bitrate = 192
    editor = scene.sequence_editor_create()
    strips = editor.strips if hasattr(editor, 'strips') else editor.sequences
    names = ['%05d.jpg' % (k + 1) for k in range(film['count'])]
    strip = strips.new_image(name='film', filepath=str(folder() / 'frame' / names[0]), channel=1, frame_start=1)
    for name in names[1:]:
        strip.elements.append(name)
    strips.new_sound(name='sound', filepath=str(sound), channel=2, frame_start=1)
    out = episode.folder() / 'trailer.mp4'
    scene.render.filepath = str(out)
    bpy.ops.render.render(animation=True)
    return out


def run(cut_only):
    show, film = acro.read(), told()
    if not cut_only:
        stage = episode.staged()
        stage['scene'].render.resolution_x, stage['scene'].render.resolution_y = film['size']
        for index, cut in enumerate(film['cut']):
            if cut['kind'] == 'live':
                live(stage, show, film, index, cut)
    (folder() / 'frame').mkdir(parents=True, exist_ok=True)
    for k, image in enumerate(frames(show, film)):
        image.save(folder() / 'frame' / ('%05d.jpg' % (k + 1)), quality=90)
    print('trailer: %d frames' % film['count'], flush=True)
    sound = beat.made(rows(), [(cut['kind'], cut['beats']) for cut in film['cut']], folder() / 'sound.wav')
    print('trailer: %s' % filmed(film, sound))


if __name__ == '__main__':
    run('--cut' in sys.argv[1:])
