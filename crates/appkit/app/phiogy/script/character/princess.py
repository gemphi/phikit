"""The Princess of Naimia, a stand-alone character (data/character/princess.tsv; the client, 4
December 2026: "add this face, a stand-alone Princess of Naimia"). Her face is rows as every
phigal's is; this shapes it without touching what the other characters share: the work
folder's character-set.blend is opened fresh and never saved, her face is shaped onto the
file's face parts and her hair as make.py shapes a character's (morph.shaped, morph.keyed), she
is pictured as make.py pictures a face (picture.take: her colours, her painted make-up, from
the front and from her right), and she is kept as a file of her own.

    python -I princess.py

Pictures: the work folder's `picture/princess-of-naimia-front.png` and `-side.png`; her file:
`princess/princess-of-naimia.blend`."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import table

KEY = 'princess-of-naimia'
TABLE = 'princess'


def person():
    """Her, as make.read gives a character: her rows read beside the 32 phigal faces'."""
    import make
    whole = table.rows
    table.rows = lambda name: whole(name) + (whole(TABLE) if name == 'phigal' else [])
    try:
        people, _, _, _ = make.read()
    finally:
        table.rows = whole
    return next(one for one in people if one['key'] == KEY)


def run():
    import bpy
    import face
    import make
    import morph
    import picture
    source = table.source()
    bpy.ops.wm.open_mainfile(filepath=str(source['work'] / 'character-set.blend'), load_ui=False)
    rig = bpy.data.objects[source['rig']]
    rig.data.pose_position = 'REST'
    bpy.context.view_layer.update()
    her = person()
    thing = {one['key']: bpy.data.objects[one['key']] for one in source['part'] if one['key'] in bpy.data.objects}
    own = [one for one in source['part'] if one['file'] == 'face' and one['key'] in thing]
    hair = [one for one in source['part'] if one['folder'] == 'hair' and one['file'] == her['hair'] and one['key'] in thing]
    # Her face, shaped from the original's landmarks by her own controls, kept as a shape key
    # on each face part and on her hair (so the hair widens with her face).
    base = face.landmark(rig, face.of_face(rig, source['face']))
    moved, _ = morph.shaped(base, her['set'])
    far = max(morph.keyed(thing[one['key']], KEY, moved, her['set']) for one in own + hair)
    cleared = morph.clear_of_eyes(thing['skin'], [thing['eye_l'], thing['eye_r']], KEY)
    print('princess: %d controls, her furthest point moved %.1f mm; %d lid points kept clear of the eyes' % (len(her['set']), far * 1000, cleared), flush=True)
    make.worn(her, thing)
    # Her portrait shows her face and hair alone: none of the file's clothing at her neck.
    shown = picture.shown
    picture.shown = lambda person, found: {key for key in shown(person, found) if not any(one['key'] == key and one['folder'] == 'clothing' for one in found['part'])}
    # Her portrait's exposure (her table's `light` row): the shared light reads her pale skin as grey.
    for key, exposure in table.of(table.rows(TABLE), 'light'):
        if key == KEY:
            bpy.context.scene.view_settings.view_transform = 'Standard'
            bpy.context.scene.view_settings.exposure = float(exposure)
    try:
        picture.take(her, source, thing, None)
    finally:
        picture.shown = shown
    print('princess: pictured in %s' % (source['work'] / 'picture' / ('%s-front.png' % KEY)), flush=True)
    kept = source['work'] / 'princess' / ('%s.blend' % KEY)
    kept.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(kept), compress=True, copy=True)
    print('princess: kept as %s' % kept, flush=True)


if __name__ == '__main__':
    run()
