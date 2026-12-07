"""Every character of `data/character/variant.tsv`, made of the original's mesh and written as
USD into `asset/character`: the files every character shares (body, hair, jewel, clothing), a
head for each, the character itself (its skeleton and what it is made of) and, beside it, the
table of what defines it. The faces are also kept as shape keys in the work folder's
`character-set.blend`, and pictured there to choose by."""
import gc

import bpy

import brow
import earring
import face
import glove
import hairdo
import hat
import jewel
import lash
import morph
import part
import picture
import table
import usd


KIRO = ('kiro', 'kiro-v2', 'kiro-v3', 'kiro-v4', 'kiro-v5', 'kiro-v6', 'kiro-v7', 'kiro-v8',
       'kiro-v9', 'kiro-v10', 'kiro-v11', 'kiro-v12', 'kiro-v13', 'kiro-v14', 'kiro-v15', 'kiro-v16',
       'kiro-v17', 'kiro-v18', 'kiro-v19', 'kiro-v20', 'kiro-v21', 'kiro-v22', 'kiro-v23', 'kiro-v24')


def read():
    """The characters, each one's figures and colours, what all wear, the words, and the
    pose they share (the hair put as the drawings have it)."""
    rows = table.rows('variant')
    if (table.DATA / 'base.tsv').exists():
        rows = rows + table.rows('base')  # the 16 base faces (script/character bases)
    if (table.DATA / 'phigal.tsv').exists():
        rows = rows + table.rows('phigal')  # the 32 phigal faces (script/character phigal)
    if (table.DATA / 'phigal-v2.tsv').exists():
        rows = rows + table.rows('phigal-v2')  # the second generation: phigal-21 blonde
    for name in KIRO:
        if (table.DATA / ('%s.tsv' % name)).exists():
            rows = rows + table.rows(name)  # the 64 kiro faces, 8 a file (doc/kiro-characters.md)
    people = [dict(zip(('key', 'name', 'hair', 'after'), row)) for row in table.of(rows, 'character')]
    pairs, brows, lashes = earring.worn(), brow.worn('brow'), brow.worn('lash')
    pieces, kinds = jewel.worn(), {name: kind for name, kind, _, _ in jewel.generations()}
    hats, gloves = hat.worn(), glove.worn()
    for person in people:
        person['set'] = {control: float(value) for who, control, value in table.of(rows, 'set') if who == person['key']}
        person['colour'] = {look: colour for who, look, colour in table.of(rows, 'colour') if who == person['key']}
        # A braid's strands wear the hair's colour where the character names no braid colour.
        for k in range(1, hairdo.BRAIDS + 1):
            if 'hair' in person['colour']:
                person['colour'].setdefault('braid%d' % k, person['colour']['hair'])
        # Its own hat: one of the second generation built in code (hat-v2.tsv) where it
        # wears one, the file's clear hat where the character table names it, never both.
        person['hat2'] = hats.get(person['key'])
        person['hat'] = not person['hat2'] and any(row[0] == person['key'] for row in table.of(rows, 'hat'))
        person['earring'] = pairs.get(person['key'])
        # Its glove, built in code (data/character/glove.tsv), where it wears one.
        person['glove'] = gloves.get(person['key'])
        # Its brows and lashes, built in code, where brow.tsv and lash.tsv name them; the
        # brows wear the hair's colour unless the character names a `brow` colour.
        person['brow'], person['lash'] = brows.get(person['key']), lashes.get(person['key'])
        # Its necklaces, bracelets and anklets, built in code (jewel.tsv); one who wears a necklace of
        # those does not wear the file's own.
        person['jewels'] = pieces.get(person['key'], [])
        person['necklace'] = any(kinds[name] == 'necklace' for name in person['jewels'])
        if 'hair' in person['colour']:
            person['colour'].setdefault('brow', person['colour']['hair'])
        person['embroidery'] = [row[1:] for row in table.of(rows, 'embroidery') if row[0] == person['key']]
    pose = {control: float(value) for control, value in table.of(rows, 'pose')}
    found = (table.DATA / 'fit.tsv')
    if found.exists():
        fitted = table.rows('fit')
        for person in people:
            person['set'].update({c: float(v) for who, c, v in table.of(fitted, 'set') if who == person['key']})
    # Every table repeats what all wear; it is worn once.
    wear = list(dict.fromkeys(tuple(row) for row in table.of(rows, 'wear')))
    return people, wear, dict(table.of(rows, 'word')), pose


def dressed(person, wear):
    """What a character wears: what all wear, its own earrings for the file's where it has them."""
    mine = ('jewel', 'earring-%s' % person['earring'])
    out = [mine if person['earring'] and (folder, file) == ('jewel', 'earring') else (folder, file) for folder, file in wear]
    if person.get('necklace'):
        out = [one for one in out if one != ('clothing', 'necklace')]
    out += [('jewel', 'jewel-%s' % name) for name in person.get('jewels', [])]
    out += [('clothing', 'hat-v2-%s' % person['hat2'])] if person.get('hat2') else []
    return out + ([('clothing', 'glove-%s' % person['glove'])] if person.get('glove') else [])


def faced(person, own, built):
    """A character's own face parts: the file's, its brows and lashes swapped for the ones built
    in code it wears (brow.py, lash.py), where it wears them."""
    mine = list(own)
    for kind in ('brow', 'lash'):
        if person.get(kind):
            mine = [one for one in mine if one['key'] != kind] + [one for one in built if one['file'] == '%s-%s' % (kind, person[kind])]
    return mine


def meshes(parts, thing, known, deform, head, tint=None):
    """The meshes of parts as a file takes them: a part of one look under its key, of several under key and look."""
    out = {}
    for one in parts:
        made = part.made(thing[one['key']], known, deform, head)
        for look, mesh in made.items():
            mesh['look'] = look
            if tint and look in tint:
                mesh['colour'] = usd.hexed(tint[look])
            out[one['key'] if len(made) == 1 else '%s_%s' % (one['key'], look)] = mesh
    return out


def worn(person, thing):
    """Wear a character's face: its shape key on, the others off."""
    for item in thing.values():
        keys = item.data.shape_keys
        for block in (keys.key_blocks[1:] if keys else []):
            block.value = 1.0 if block.name in (person['key'], 'pose') else 0.0
    bpy.context.view_layer.update()


def facts(person, word, source, figure, count, joints, wear, height):
    """A character's own table: what defines it, a word and its value on each line."""
    measure = {key: (words, unit) for kind, key, words, unit, *_ in table.rows('measure')}
    lines = [(word['name'], person['name']), (word['after'], person['after']), (word['from'], source['blend'].name),
             (word['height'], '%.0f %s' % (height * 100, word['unit.height'])), (word['hair'], person['hair']), (word['iris'], person['iris']),
             (word['wear'], ', '.join(wear)), (word['rig'], '%d %s' % (joints, word['joint'])), (word['part'], '%d, %d %s' % (*count, word['triangle']))]
    lines.append((word['hat'], word['hat.yes'] if person['hat'] else word['hat.no']))
    for key, value in sorted(person['set'].items()):
        lines.append((key, '%g' % value))
    for key, value in figure.items():
        words, unit = measure[key]
        lines.append((words, '%.2f' % value if unit == '-' else '%.1f %s' % (value, unit)))
    return ''.join('%s\t%s\n' % line for line in lines)


def make(*only):
    """Every character; or, `only` named, the characters whose keys begin with one of them
    (`make kiro-v5-01 kiro-v6`), the files all share written as for all."""
    import shutil
    source, rig = face.opened()
    shutil.rmtree(source['work'] / 'makeup', ignore_errors=True)  # painted again on the new faces
    people, wear, word, pose = read()
    # The sheets show everyone (the others' pictures are those of the last run).
    everyone = people
    if only:
        people = [p for p in people if p['key'].startswith(only)]
    rig.data.pose_position = 'REST'
    deform = {b.name for b in rig.data.bones if b.use_deform}
    thing = {one['key']: bpy.data.objects[one['key']] for one in source['part']}
    for one in source['part']:
        part.level(thing[one['key']], one['level'])
    part.zones(thing['skin'])
    morph.lip_border(thing['skin'])
    morph.lash_frame(thing['lash'])
    thing['hat'] = hat.build(bpy.context.scene)
    source['part'].append({'folder': 'clothing', 'file': 'hat', 'key': 'hat', 'level': '0', 'object': 'hat'})
    # The hats built in code beside the clear one (data/character/hat-v2.tsv), shared files.
    for one in hat.build_v2(bpy.context.scene):
        source['part'].append(one)
        thing[one['key']] = bpy.data.objects[one['key']]
    # The hair styles built in code (data/character/hairdo.tsv), each its cap and what is on it.
    for one in hairdo.build(bpy.context.scene):
        source['part'].append(one)
        thing[one['key']] = bpy.data.objects[one['key']]
    # The earrings built in code (data/character/earring.tsv), one a character.
    for one in earring.build(bpy.context.scene):
        source['part'].append(one)
        thing[one['key']] = bpy.data.objects[one['key']]
    pair = [one for one in source['part'] if thing[one['key']].get('earring')]
    # The brows and lashes built in code (data/character/brow.tsv, lash.tsv), 16 of each.
    built = brow.build(bpy.context.scene) + lash.build(bpy.context.scene, rig)
    # The necklaces, bracelets and anklets built in code, every generation of them
    # (data/character/jewel.tsv and jewel-v2, jewel-v3), shared files.
    # The clear gloves built in code (data/character/glove.tsv), shared files.
    for one in glove.build(bpy.context.scene, rig):
        source['part'].append(one)
        thing[one['key']] = bpy.data.objects[one['key']]
    for one in jewel.build(bpy.context.scene, rig):
        source['part'].append(one)
        thing[one['key']] = bpy.data.objects[one['key']]
    for one in built:
        source['part'].append(one)
        thing[one['key']] = bpy.data.objects[one['key']]
    # Each character's embroidery, where its sketch draws one (`embroidery` rows).
    for person in people:
        for where, count, colour in person['embroidery']:
            key = 'embroidery-%s' % person['key']
            thing[key] = hat.embroidery(bpy.context.scene, key, int(count), usd.hexed(colour), thing['hat'])
    own = [one for one in source['part'] if one['file'] == 'face']
    base = face.landmark(rig, face.of_face(rig, source['face']))
    posed, _ = morph.shaped(base, pose)
    for one in source['part']:
        if one['folder'] == 'hair' and pose:
            morph.keyed(thing[one['key']], 'pose', posed)
            thing[one['key']].data.shape_keys.key_blocks['pose'].value = 1.0
    # The hair is each character's own: its front strands follow the chain swings the fit found,
    # and it widens with the face, so it is keyed per character and written per character.
    hair = [one for one in source['part'] if one['folder'] == 'hair']
    for person in people:
        person['moved'], person['mark'] = morph.shaped(base, person['set'])
        # A style built in code is keyed only on those who wear it (it is many points).
        worn_hair = [one for one in hair if not thing[one['key']].get('hairdo') or one['file'] == person['hair']]
        # Its earring is keyed on it too, so it hangs from the ear wherever the face puts it.
        worn_hair += [one for one in pair if one['file'] == 'earring-%s' % person['earring']]
        far = max(morph.keyed(thing[one['key']], person['key'], person['moved'], person['set']) for one in faced(person, own, built) + worn_hair)
        cleared = morph.clear_of_eyes(thing['skin'], [thing['eye_l'], thing['eye_r']], person['key'])
        print('%-14s %2d controls, its furthest point moved %.1f mm; %d lid points kept clear of the eyes' % (person['key'], len(person['set']), far * 1000, cleared))
    bpy.ops.wm.save_as_mainfile(filepath=str(source['work'] / 'character-set.blend'), compress=True, copy=True)

    joint, _, _ = usd.skeleton(rig, deform, {})
    shared, size = {}, {}
    for one in source['part']:
        if one['file'] != 'face' and one['folder'] != 'hair' and one not in built:
            shared.setdefault((one['folder'], one['file']), []).append(one)
    for (folder, file), parts in shared.items():
        made = meshes(parts, thing, source['look'], deform, source['head'])
        size[(folder, file)] = (len(made), part.triangles(made), min(p[1] for m in made.values() for p in m['point']))
        bytes_ = usd.parts(table.ASSET / folder / ('%s.usda' % file), table.prim(file), made, joint)
        print('%-22s %2d meshes %6d triangles %5.2f MB' % ('%s/%s' % (folder, file), size[(folder, file)][0], size[(folder, file)][1], bytes_ / 1e6))

    iris = next((m for m in bpy.data.materials if table.look_name(m.name, source['look']) == 'iris'), None)
    for person in people:
        worn(person, {one['key']: thing[one['key']] for one in own + built + hair + pair})
        wearing = dressed(person, wear)
        made = meshes(faced(person, own, built), thing, source['look'], deform, source['head'], person['colour'])
        bytes_ = usd.parts(table.ASSET / 'head' / ('%s.usda' % person['key']), 'head', made, joint)
        styled = meshes([one for one in hair if one['file'] == person['hair']], thing, source['look'], deform, source['head'], person['colour'])
        usd.parts(table.ASSET / 'hair' / ('%s.usda' % person['key']), 'hair', styled, joint)
        size[('hair', person['hair'])] = (len(styled), part.triangles(styled), 0.0)
        joint, bind, rest = usd.skeleton(rig, deform, {**posed, **person['moved']})
        if person['embroidery']:
            stitched = meshes([{'key': 'embroidery-%s' % person['key']}], thing, source['look'], deform, source['head'])
            usd.parts(table.ASSET / 'clothing' / ('embroidery-%s.usda' % person['key']), 'embroidery', stitched, joint)
        refer = [('head', 'head/%s.usda' % person['key']), ('hair', 'hair/%s.usda' % person['key'])]
        refer += [('embroidery', 'clothing/embroidery-%s.usda' % person['key'])] if person['embroidery'] else [] + ([('hat', 'clothing/hat.usda')] if person['hat'] else []) + [(file, '%s/%s.usda' % (folder, file)) for folder, file in wearing]
        usd.character(table.ASSET / ('%s.usda' % person['key']), table.prim(person['key']), joint, bind, rest, refer)
        took = [(len(made), part.triangles(made))] + [size[key][:2] for key in [('hair', person['hair'])] + [tuple(w) for w in wearing]]
        count = (sum(n for n, _ in took), sum(t for _, t in took))
        height = max(p[1] for m in made.values() for p in m['point']) - min(size[tuple(w)][2] for w in wearing)
        person['iris'] = person['colour'].get('iris') or '#%02x%02x%02x' % tuple(round(255 * picture.seen(c)) for c in iris.diffuse_color[:3])
        text = facts(person, word, source, face.figures(person['mark']), count, len(joint), [file for _, file in wearing], height)
        table.written(table.ASSET / ('%s.tsv' % person['key']), text, encoding='utf-8', newline='\n')
        print('%-14s head %2d meshes %.2f MB; whole %d meshes, %d triangles, %d joints' % (person['key'], len(made), bytes_ / 1e6, *count, len(joint)))
        picture.take(person, source, thing, iris)
        found = bpy.data.images.get('makeup-%s' % person['key'])
        if found:
            bpy.data.images.remove(found)  # already saved to the makeup folder by brush.paint;
                                            # 56 of these left loaded is several GB of pixels
        gc.collect()  # fragments the heap otherwise, until even a small array has nowhere
                       # contiguous left to go (seen on this machine)
    picture.sheet([p for p in everyone if not p['key'].startswith(('ls-base-', 'phigal-', 'kiro-'))], source['work'])
    picture.grid_sheet([p for p in everyone if p['key'].startswith('ls-base-')], source['work'], 'bases.png')
    picture.grid_sheet([p for p in everyone if p['key'].startswith('phigal-')], source['work'], 'phigal.png', columns=8)
    picture.grid_sheet([p for p in everyone if p['key'].startswith('kiro-') and not p['key'].startswith('kiro-v')], source['work'], 'kiro.png', columns=4)
    for name in KIRO[1:]:
        picture.grid_sheet([p for p in everyone if p['key'].startswith(name + '-')], source['work'], '%s.png' % name, columns=4)
    picture.grid_sheet([p for p in everyone if p['key'].startswith('kiro-')], source['work'], 'kiro-all.png', columns=8)
