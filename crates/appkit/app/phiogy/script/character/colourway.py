"""Each phigal character, in 16 clothing colourways of its own, standing in a natural pose (arms
resting at its sides) - not the rig's own rest pose (a T-pose, kept for `package.py`'s own baking,
untouched here). One folder a character, in the work folder's own `colourway`; each picture
copied beside it into the work folder's `picture` too.

Reads the work folder's character-set.blend; writes only into the work folder (never the
repository, these are heavy)."""
import math
import shutil
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import attire
import bound
import crown
import cuff
import heel
import lobe
import make
import package
import picture
import pin
import role
import rope
import table
import usd

# name, dress hex, jacket hex - a lighter dress tone over a darker jacket of the same hue, spaced
# round the colour wheel; `sage` is the shared default every character already wears.
COLOURWAY = [
    ('sage', '#7fd9a0', '#1e6a3c'),
    ('rose', '#e8a0ab', '#7a2430'),
    ('amber', '#e8b35a', '#8a5412'),
    ('gold', '#e0c468', '#8a6f1a'),
    ('lime', '#b8d95a', '#5a7a1a'),
    ('teal', '#6ec9c2', '#1f6b64'),
    ('sky', '#7fc4e8', '#215c82'),
    ('azure', '#6a92e0', '#1f3c8a'),
    ('indigo', '#8a7fe0', '#38258a'),
    ('violet', '#b07fe0', '#5a258a'),
    ('plum', '#c97fc2', '#6b2564'),
    ('magenta', '#e07fa8', '#8a2554'),
    ('crimson', '#d9666a', '#7a1f22'),
    ('coral', '#e89166', '#8a4418'),
    ('sand', '#d9c0a0', '#8a7152'),
    ('slate', '#8a99a8', '#3f4a56'),
]

STAND_DEGREE = 80.0
ARM_CLEARANCE = 0.0025  # metres, found by rendering at STAND_DEGREE: how far to pull the arm's
                         # own skin toward its centre line so the jacket's sleeve still clears it
                         # there, even once both arms already match
NECK_CLEARANCE = 0.006   # metres, found by rendering: how far back to tuck the jacket's own
                         # collar-stand band so it sits behind the neck's own surface there, not
                         # overlapping it - every character wears the same jacket mesh, so this is
                         # independent of STAND_DEGREE and of any one character's own shape key


def stand(rig, degree=STAND_DEGREE):
    """Arms down at its sides - found by trying angles on `upper_arm_fk.L`/`.R` (the rig's own
    FK control bones) and checking the render each time, not read off a reference: the rig keeps
    no standing pose of its own to read, so this is `colourway`'s own."""
    rig.data.pose_position = 'POSE'
    for name in ('upper_arm_fk.L', 'upper_arm_fk.R'):
        bone = rig.pose.bones[name]
        bone.rotation_mode = 'XYZ'
        bone.rotation_euler = Euler((math.radians(degree), 0.0, 0.0), 'XYZ')


def _arm_sides(body):
    """The body's own arm-weighted vertices, each side on its own (`DEF-upper_arm`/`DEF-forearm`,
    weight > 0.3), with every vertex's position alongside - read once, used by the fixes below."""
    mesh = body.data
    vgroups = body.vertex_groups

    def index_of(name):
        found = vgroups.get(name)
        return found.index if found else None

    arm_l = {index_of(n) for n in ('DEF-upper_arm.L', 'DEF-upper_arm.L.001', 'DEF-forearm.L') if index_of(n) is not None}
    arm_r = {index_of(n) for n in ('DEF-upper_arm.R', 'DEF-upper_arm.R.001', 'DEF-forearm.R') if index_of(n) is not None}

    def is_arm(vertex, groups):
        return any(g.group in groups and g.weight > 0.3 for g in vertex.groups)

    point = np.array([v.co for v in mesh.vertices])
    side_l = [i for i, v in enumerate(mesh.vertices) if point[i][0] > 0.2 and is_arm(v, arm_l)]
    side_r = [i for i, v in enumerate(mesh.vertices) if point[i][0] < -0.2 and is_arm(v, arm_r)]
    return mesh, point, side_l, side_r


def symmetrized(body, threshold=0.004):
    """The body's own arm flesh, made even: found by measuring, not by eye, up to 2cm off between
    each inner-elbow vertex and its mirror on the other arm - shared by all 32 characters (`body`
    keeps no shape key of its own), so it is what the jacket's sleeve was really catching on, not
    the jacket, the rig, or its weights (each found already even, when those were checked). Each
    mismatched pair is pulled to its own mirrored mean, on the one shared mesh, once."""
    mesh, point, side_l, side_r = _arm_sides(body)
    point_r = point[side_r]

    fixed = 0
    for i in side_l:
        p = point[i]
        mirrored = np.array([-p[0], p[1], p[2]])
        gap = np.linalg.norm(point_r - mirrored, axis=1)
        j = int(np.argmin(gap))
        if gap[j] > threshold:
            partner = side_r[j]
            q = point[partner]
            mid = (p + np.array([-q[0], q[1], q[2]])) / 2
            mesh.vertices[i].co = Vector(mid)
            mesh.vertices[partner].co = Vector((-mid[0], mid[1], mid[2]))
            fixed += 1
    mesh.update()
    return fixed


def clearanced(body, margin=ARM_CLEARANCE, bins=24):
    """Even arms can still sit close enough to the jacket's own thin margin there to push past
    it at `STAND_DEGREE`'s full bend - so pull each arm vertex a little toward its own slice's
    centre (the mean of the other vertices at that height, on the same arm), shrinking the limb's
    skin by `margin` without reshaping it. Call after `symmetrized`, so both arms stay even."""
    mesh, point, side_l, side_r = _arm_sides(body)
    for side in (side_l, side_r):
        if not side:
            continue
        side_point = point[side]
        z = side_point[:, 2]
        lo, hi = z.min(), z.max()
        edges = np.linspace(lo, hi, bins + 1)
        bin_id = np.clip(np.digitize(z, edges) - 1, 0, bins - 1)
        for b in range(bins):
            members = [side[k] for k in range(len(side)) if bin_id[k] == b]
            if len(members) < 2:
                continue
            centre = point[members].mean(axis=0)
            for i in members:
                offset = centre[:2] - point[i][:2]
                length = np.linalg.norm(offset)
                if length < 1e-9:
                    continue
                moved = point[i][:2] + offset / length * min(margin, length)
                mesh.vertices[i].co = Vector((moved[0], moved[1], point[i][2]))
    mesh.update()


def tucked(jacket, margin=NECK_CLEARANCE):
    """The jacket's own collar-stand band, pulled back behind the neck: found by measuring where
    its vertices sit (`-0.12 < x < 0.12`, the base of the collar's own two front points, `1.40 <
    z < 1.50`) against the body's own neck surface there - the two overlap, front to back, so
    without this the band's lowest fold shows through as a stray little patch above the collar,
    not a hole, just this one strip sitting too far forward of the neck it should wrap behind."""
    mesh = jacket.data
    moved = 0
    for v in mesh.vertices:
        if 1.40 < v.co.z < 1.50 and abs(v.co.x) < 0.12:
            v.co.y -= margin
            moved += 1
    mesh.update()
    return moved


def dressed(source, colourway, who=None):
    """colourway's own dress and jacket, worn as a fresh material of its own, not the shared
    one's own `diffuse_color` changed in place: Workbench (why, on this machine, unclear) keeps
    showing a material's first-ever render after that, deaf to any later change to it - a new
    material, slotted in, it always sees. What to put back: each slot's own original."""
    name, dress_hex, jacket_hex, *bloom = colourway
    by_look = {'dress': dress_hex, 'dress_top': dress_hex, 'jacket': jacket_hex}
    cloth = role.cloth(who, name, dress_hex, *bloom) if bloom else None  # a role's flowered dress
    kept = []
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        for index, slot in enumerate(obj.material_slots):
            original = slot.material
            if original is None:
                continue
            hexed = by_look.get(table.look_name(original.name, source['look']))
            if not hexed:
                continue
            fresh = bpy.data.materials.new('%s.%s' % (original.name, name))
            fresh.diffuse_color = (*usd.hexed(hexed), 1.0)
            if cloth and hexed == dress_hex:
                role.clothed(fresh, cloth)
            slot.material = fresh
            kept.append((obj, index, original, fresh))
    return kept


def aside(body, centre, way):
    """How far across a view the middle of the body as it stands lies from where the view
    looks: what to move the view by, to hold the whole figure in its middle."""
    across = Vector((0.0, 0.0, 1.0)).cross(way).normalized()
    shown = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    spans = [(shown.matrix_world @ Vector(corner) - centre).dot(across) for corner in shown.bound_box]
    return across * (min(spans) + max(spans)) / 2


def rendered():
    """One frame, saved to `scene.render.filepath` - retried a few times, a couple of seconds
    apart, since this machine's own shadow-copy service has been seen to stall a write mid-batch
    (Windows event log: Volsnap, "shadow copy storage could not grow in time") with nothing wrong
    in the scene itself; a moment later, the same write always succeeds."""
    for attempt in range(5):
        try:
            bpy.ops.render.render(write_still=True)
            return
        except RuntimeError:
            if attempt == 4:
                raise
            time.sleep(3)


def undressed(kept):
    """A character back in colourway's own materials, each one freed."""
    for obj, index, original, fresh in kept:
        obj.material_slots[index].material = original
        bpy.data.materials.remove(fresh)


def run(*only, taken=None):
    """`only`: one or more keys (e.g. `phigal-01`) to render just those, given on the command
    line; none does all 32. `taken`: what pictures each dressed figure in place of the
    standing views (runway.py: its poses) - handed the figure as it stands dressed."""
    source = table.source()
    bpy.ops.wm.open_mainfile(filepath=str(source['work'] / 'character-set.blend'), load_ui=False)
    rig = bpy.data.objects[source['rig']]
    people, _, _, _ = make.read()
    # Who is pictured: each character as itself, then each role (role.tsv) one of them plays -
    # the character, the name it is pictured under, what it goes without, its colourways.
    cast = [(p, p['key'], set(), COLOURWAY) for p in people if p['key'].startswith('phigal-')] + role.cast(people)
    cast = [one for one in cast if not only or one[1] in only]
    thing = {one['key']: bpy.data.objects[one['key']] for one in source['part']}
    own = [one for one in source['part'] if one['file'] == 'face']
    hair = [one for one in source['part'] if one['folder'] == 'hair']

    fixed = symmetrized(thing['body'])
    clearanced(thing['body'])
    print('colourway: evened %d body vertices and pulled the arms in %.1f mm for sleeve clearance' % (fixed, ARM_CLEARANCE * 1000))
    tucked(thing['jacket'])
    print('colourway: tucked the collar-stand band %.1f mm behind the neck' % (NECK_CLEARANCE * 1000))
    stand(rig)
    # The heels of the boot-and-heel study (data/character/heel.tsv), in place of the file's
    # own flat shoe: each fitted to the feet as that heel turns them, so after the rig is posed.
    turn, wearing = heel.TURN, heel.worn()  # how far each shoe turns our feet, once it is built
    shoes = heel.build(bpy.context.scene, rig, thing['body'])
    # And the designer's shoes that are weighted to the rig itself (bound.py): bound, not fitted.
    pictured = {name for one in cast for name in wearing.get(one[1], wearing.get(one[0]['key'], []))}
    shoes += bound.build(bpy.context.scene, rig, thing['body'], [name for name in bound.names() if name in pictured])
    for one in shoes:
        thing[one['key']] = bpy.data.objects[one['key']]
    scene = bpy.context.scene
    # The clothes of the designer's look files (attire.tsv), for the roles that wear an outfit
    # of them in place of the file's own dress and jacket: carried onto her, bound to her rig.
    outfits = {key: worn for key, worn in attire.looks().items() if any(one[1] == key for one in cast)}
    clothes = attire.build(scene, rig, thing, sorted({name for worn in outfits.values() for name in worn}))
    attire.masked(rig, thing['body'], clothes)
    # The earrings of data/character/lobe.tsv, in place of the file's own: each character's,
    # turn about through its colourways.
    pairs, paired, ear, own_pair = lobe.build(scene), lobe.worn(), lobe.ear(), lobe.own(source)
    # Its necklace (rope.tsv) and its cuff (cuff.tsv), made for it as it stands, in the same looks.
    (worn_look, glass), roped, cuffed, (rope_on, own_rope), cuff_on = lobe.looks('lobe-worn'), rope.worn(), cuff.worn(), rope.on(), cuff.on()
    crowned, pinned, crown_on = crown.worn(), pin.worn(), crown.on()
    eye = package.full_camera(scene)
    scene.camera = eye
    scene.render.resolution_x, scene.render.resolution_y = package.FULL_SIDE

    folder_root = source['work'] / 'colourway'  # never the repository, like the rest of the work folder
    picture_folder = source['work'] / 'picture'
    picture_folder.mkdir(parents=True, exist_ok=True)

    for person, who, without, ways in cast:
        make.worn(person, {one['key']: thing[one['key']] for one in own + hair})
        kept_person = picture.worn_colour(person, source)
        picture.made_up(scene, person, source, thing['skin'])
        # What a character's picture shows, and, in place of the file's own shoe, the heel it
        # wears (heel.tsv): colourway's own, kept here and out of the tables the others share.
        # Its shoes (heel.tsv), turn about through its colourways: a role's own, or else those
        # of the character who plays it.
        shod = wearing.get(who, wearing.get(person['key'], []))
        person['heel'] = shod[0] if shod else None
        show = picture.shown(person, source) - ({'shoe'} if shod else set())
        mine = [pairs[name] for name in paired.get(who, ())]
        show = (show - own_pair if mine else show) | {one.name for pair in mine for one in pair}
        show -= (own_rope if who in roped else set()) | without
        outfit = [clothes[name] for name in outfits.get(who, ())]
        show = (show - attire.instead() if outfit else show) | {one.name for one in outfit}
        attire.under(thing['body'], who if outfit else None)
        stand(rig, attire.number('arm') if outfit else STAND_DEGREE)  # an outfit's arms hang clear of its hems
        for item in scene.objects:
            item.hide_render = item.type != 'MESH' or item.name not in show
        # Its feet turned as its first shoe holds them: what it wears above is made for it so.
        heel.stood(rig, turn.get(person['heel'], 0.0))
        stands = Vector(rig.pose.bones['torso'].location)
        heel.under(thing['body'], person['heel'])
        # Its earrings hung where its ears now are (the heel has moved them), clear of its skin.
        moved = [lobe.hung(pair, thing[ear['pin']], thing[ear['ring']], thing[ear['skin']])[0] for pair in mine]
        # Where no jacket is worn its collar no longer hides where head and body meet: closed.
        worn_too = role.joined(rig, thing['skin'], thing['body']) if 'jacket' not in show else role.whole(thing['skin'], thing['body'])
        worn_too += [rope.worn_on(scene, roped[who], [thing[key] for key in rope_on if key in show] + outfit, rig, worn_look, glass)] if who in roped else []
        worn_too += [cuff.worn_on(scene, cuffed[who], [thing[key] for key in cuff_on if key in show] + outfit, rig, worn_look)] if who in cuffed else []
        worn_too += [crown.worn_on(scene, crowned[who], [thing[key] for key in crown_on if key in show], rig, worn_look, glass)] if who in crowned else []
        worn_too += [pin.worn_on(scene, pinned[who], [thing[key] for key in rope_on if key in show], rig, worn_look, glass)] if who in pinned else []
        for one in worn_too:
            one.hide_render = False
        home = {one: one.location.copy() for one in worn_too + [one for pair in mine for one in pair]}
        folder = folder_root / who
        folder.mkdir(parents=True, exist_ok=True)
        for index, colourway in enumerate(ways):
            name, dress_hex, jacket_hex = colourway[:3]
            for turn_about, pair in enumerate(mine):
                for one in pair:
                    one.hide_render = turn_about != index % len(mine)
            kept_dress = dressed(source, colourway, who)
            # The shoe of this colourway: its feet turned as it holds them, and its body as
            # much taller - what it wears above goes up with it, and the picture takes half
            # of that, so the taller figure keeps its room above and below (a bound shoe's
            # sole reaches under the feet's ground: half of that the other way).
            wears = shod[index % len(shod)] if shod else None
            centre = Vector(package.FULL_CENTRE) + Vector((0.0, 0.0, (heel.stood(rig, turn.get(wears, 0.0)) - bound.DEPTH.get(wears, 0.0)) / 2))
            heel.under(thing['body'], wears)
            for one, at in home.items():
                one.location = at + Vector(rig.pose.bones['torso'].location) - stands
            for one in shoes:
                thing[one['key']].hide_render = one['file'] != 'heel-%s' % wears
            # In this colourway's own dress colour (there is no photographed leather to carry
            # over, so its colour is its dress's, like the dress itself).
            heel_mats = [(thing[key], heel.coloured(thing[key], dress_hex)) for key in (heel.keys(wears) if wears else ())]
            over = attire.outer()  # what is worn over the rest takes the look's deeper tone, so its layers read apart
            outfit_mats = [(one, attire.coloured(one, jacket_hex if one['attire'] in over else dress_hex)) for one in outfit]
            if taken is not None:
                taken({'scene': scene, 'rig': rig, 'eye': eye, 'body': thing['body'], 'who': who, 'work': source['work'],
                       'shoe': [thing[key] for key in (heel.keys(wears) if wears else ())], 'turn': turn.get(wears, 0.0),
                       'loose': worn_too + [one for pair in mine for one in pair if not one.hide_render],
                       'arm': attire.number('arm') if outfit else STAND_DEGREE})
            for view_name, way in (picture.VIEW if taken is None else ()):
                # An outfit's arms hang out from the body: from the side one hand reaches far
                # ahead of it, so its picture is taken about the middle of the figure across,
                # not about the body's own middle line.
                seen = centre + (aside(thing['body'], centre, Vector(way)) if outfit else Vector((0.0, 0.0, 0.0)))
                eye.location = seen + Vector(way).normalized() * 10
                eye.rotation_euler = (seen - eye.location).to_track_quat('-Z', 'Y').to_euler()
                out_name = '%s-%s-%s.png' % (who, name, view_name)
                scene.render.filepath = str(folder / out_name)
                rendered()
                shutil.copy2(folder / out_name, picture_folder / out_name)
            undressed(kept_dress)
            for obj, mat in heel_mats:
                heel.plain(obj, mat)
            for obj, mat in outfit_mats:
                attire.plain(obj, mat)
        for material, colour in kept_person:
            material.diffuse_color = colour
        print('colourway: %s%s%s%s' % (folder, ''.join(', %s' % one for one in shod), ''.join(', %s' % one.name for one in worn_too), ''.join(', %s turned %.1f deg, moved %.1f mm' % (name, turn, 1000 * far) for name, (turn, far) in zip(paired.get(who, ()), moved))))


if __name__ == '__main__':
    import os
    n = os.environ.get('COLOURWAY_LIMIT')
    if n:
        COLOURWAY[:] = COLOURWAY[: int(n)]
    run(*sys.argv[1:])
