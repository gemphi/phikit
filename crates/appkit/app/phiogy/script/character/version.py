"""Every round kept, never written over: `round` runs the whole way once (fit, make, overlay,
the mannequin way) and `snapshot` files what it made as the next version in the work folder's
`run/vNNN` - the pictures, the overlays, the comparisons, the fit's table and the scores - then
draws a progress sheet for each sketch: one row per version, the current way over the sketch and
the mannequin way over the sketch, each row named with its version and its misses."""
import shutil

from PIL import Image, ImageDraw, ImageFont

import table

THUMB = 420


def runs(work):
    """The versions kept so far, oldest first."""
    folder = work / 'run'
    folder.mkdir(parents=True, exist_ok=True)
    return sorted(p for p in folder.iterdir() if p.is_dir() and p.name.startswith('v') and p.name[1:].isdigit())


def scores(folder):
    """A version's misses by character: the fit's error rows and the mannequin's outline miss."""
    out = {}
    fit_ = folder / 'fit.tsv'
    if fit_.exists():
        for line in fit_.read_text(encoding='utf-8').splitlines():
            cell = line.split('\t')
            if cell[0] == 'error' and len(cell) >= 4:
                out.setdefault(cell[1], {})['landmarks'] = cell[3]
                if len(cell) >= 6:
                    out[cell[1]]['jaw'] = cell[5]
                if len(cell) >= 8:
                    out[cell[1]]['lips'] = cell[7]
                if len(cell) >= 10:
                    out[cell[1]]['hair'] = cell[9]
                if len(cell) >= 12:
                    out[cell[1]]['lids'] = cell[11]
    mq = folder / 'compare' / 'score.tsv'
    if mq.exists():
        for line in mq.read_text(encoding='utf-8').splitlines():
            cell = line.split('\t')
            if len(cell) >= 3:
                out.setdefault(cell[0], {})['mannequin'] = cell[2]
    return out


def snapshot(note=''):
    """File the work folder's current results as the next version, and draw the progress."""
    work = table.source()['work']
    kept = runs(work)
    folder = work / 'run' / ('v%03d' % (int(kept[-1].name[1:]) + 1 if kept else 1))
    folder.mkdir(parents=True)
    for name in ('overlay', 'compare', 'picture'):
        if (work / name).exists():
            shutil.copytree(work / name, folder / name, ignore=shutil.ignore_patterns('*.blend', '*.blend1', '*-mask.png'))
    for table_ in ('fit', 'variant', 'landmark', 'control', 'mannequin', 'paint', 'brush'):
        source = table.DATA / ('%s.tsv' % table_)
        if source.exists():
            shutil.copy2(source, folder / source.name)
    (folder / 'note.txt').write_text(note + '\n', encoding='utf-8')
    print('snapshot: %s' % folder)
    progress(work)
    return folder


def progress(work):
    """One sheet per sketch: a row per version, the current way over the sketch and the
    mannequin way over the sketch, labelled with the version's misses."""
    kept = runs(work)
    keys = sorted({p.name.split('-front')[0] for v in kept for p in (v / 'overlay').glob('ls-face-*-front.png')})
    try:
        face = ImageFont.truetype('segoeui.ttf', 22)
    except OSError:
        face = ImageFont.load_default()
    doc = table.HERE / 'doc' / 'character'
    for key in keys:
        rows = [v for v in kept if (v / 'overlay' / ('%s-front.png' % key)).exists()]
        page = Image.new('RGB', (2 * THUMB + 3 * 10 + 300, len(rows) * (THUMB + 10) + 10), (18, 18, 20))
        draw = ImageDraw.Draw(page)
        for i, v in enumerate(rows):
            top = 10 + i * (THUMB + 10)
            a = Image.open(v / 'overlay' / ('%s-front.png' % key)).convert('RGB')
            side = a.height
            page.paste(a.crop((side + 20, 0, 2 * side + 20, side)).resize((THUMB, THUMB), Image.LANCZOS), (10, top))
            b_path = v / 'compare' / ('%s.png' % key)
            if b_path.exists():
                b = Image.open(b_path).convert('RGB')
                page.paste(b.crop((side + 20, side + 20, 2 * side + 20, 2 * side + 20)).resize((THUMB, THUMB), Image.LANCZOS), (20 + THUMB, top))
            score = scores(v).get(key, {})
            text = [v.name, 'A over the sketch | B over the sketch'] + ['%s %s' % kv for kv in score.items()]
            note = (v / 'note.txt').read_text(encoding='utf-8').strip() if (v / 'note.txt').exists() else ''
            if note:
                text.append(note[:60])
            for j, line in enumerate(text):
                draw.text((30 + 2 * THUMB, top + 8 + j * 28), line, font=face, fill=(235, 235, 235))
        out = work / 'run' / ('progress-%s.png' % key)
        page.save(out)
        shutil.copy2(out, doc / out.name)
        print('progress: %s (%d versions)' % (out, len(rows)))


def round_(note=''):
    """The whole way once, then filed as the next version."""
    import fit
    import make
    import mannequin
    import overlay
    fit.fit()
    import look
    look.look()
    make.make()
    overlay.overlay()
    mannequin.mannequin()
    return snapshot(note)
