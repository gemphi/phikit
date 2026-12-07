"""Our figure held against the client's pictures (data/character/mark.tsv): for each pose
marked there, its move is struck, our joints are seen from where the picture was taken
(turned about her to where they fit the marks best), laid over the marks by size and place
alone, and what is out is said in figures - each joint's distance from its mark (hundredths
of her height), each limb's turn in the picture, and the rows of the move that would bring
them together (arms: the ways to point them; hips and feet: how far to move them).

    python -I mark.py [pose ...] [--mend rounds]

A sheet for each pose goes to the work folder's `singer/mark/<pose>.jpg`: the picture under
its grid, the marks (yellow) and our joints (blue) with what is out between them (red).
`--mend`: the move is brought toward the marks so many rounds (arms pointed as the picture
has them, hips, feet and knees moved by what they are out) and the best round's rows are
kept beside the sheet (`<pose>.tsv`), to be put in the move's own table once looked at."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import place as shelf  # by another name: a pose's joints' places are called `place` all through
import table

from PIL import Image, ImageDraw

JOINT = {'head': ('DEF-spine.006', 0.5), 'neck': ('DEF-spine.004', 0.0), 'shoulder': ('DEF-upper_arm', 0.0), 'elbow': ('DEF-forearm', 0.0), 'wrist': ('DEF-hand', 0.0),
         'hip': ('DEF-thigh', 0.0), 'knee': ('DEF-shin', 0.0), 'ankle': ('DEF-foot', 0.0), 'knuckle': ('DEF-f_middle.01', 0.0)}  # a joint: the bone it is on, and how far along it
LIMB = (('upper_arm_fk', 'shoulder', 'elbow'), ('forearm_fk', 'elbow', 'wrist'), ('thigh', 'hip', 'knee'), ('shin', 'knee', 'ankle'))
HELD = ('mikefoot', 'miketip')  # the ends of what a hand holds: marked and measured, but no part of how the figure is laid over the picture
BONE = [('head', 'nose'), ('wrist.L', 'knuckle.L'), ('wrist.R', 'knuckle.R'), ('mikefoot.L', 'miketip.L'), ('mikefoot.R', 'miketip.R'), ('head', 'neck'), ('neck', 'shoulder.L'), ('neck', 'shoulder.R'), ('hip.L', 'hip.R'), ('shoulder.L', 'hip.L'), ('shoulder.R', 'hip.R')] + [('%s.%s' % (a, s), '%s.%s' % (b, s)) for _, a, b in LIMB for s in 'LR']
STEEP = 0.24  # how steeply a picture must look down (the sine of it) for a foot's distance to be read from it
SWEEP = range(-60, 61, 5)  # degrees: how far the view is turned about her to find where the marks fit


def told():
    """The table: the pictures' folder, and for each pose its picture and crop, its move, its
    view and its marks."""
    rows = table.rows('mark')
    out = {}
    for name, file, *crop in table.of(rows, 'picture'):
        out[name] = {'file': Path(table.one(rows, 'folder')[0]) / file, 'crop': tuple(float(c) for c in crop), 'mark': {}}
    for name, where, move, foot, way, stands in table.of(rows, 'of'):
        out[name].update(table=where, move=move, shod=foot == 'shod', way=way, ground=stands == 'ground')
    for name, *way in table.of(rows, 'view'):
        out[name]['view'] = tuple(float(c) for c in way)
    for name, joint, across, down in table.of(rows, 'mark'):
        out[name]['mark'][joint] = (float(across) / 100, float(down) / 100)
    for name, how in table.of(rows, 'by'):
        out[name]['by'] = how
    return out


def joints(rig):
    """Where our joints are, as she stands in the move."""
    from mathutils import Vector
    out = {}
    for name, (bone, along) in JOINT.items():
        for key, full in ([(name, bone)] if name in ('head', 'neck') else [('%s.%s' % (name, side), '%s.%s' % (bone, side)) for side in 'LR']):
            found = rig.pose.bones[full]
            out[key] = rig.matrix_world @ (found.head + (found.tail - found.head) * along)
    out.update(gripped(rig))
    # The tip of her nose: of her face's own bones, the one that stands farthest before her
    # at rest - what tells which way her face looks.
    nose = min((bone for bone in rig.data.bones if 'nose' in bone.name and bone.name.startswith('DEF')), key=lambda bone: bone.head_local.y, default=None)
    if nose is not None:
        out['nose'] = rig.matrix_world @ rig.pose.bones[nose.name].head
    return out


def gripped(rig):
    """Where the ends of what her hands hold are, as she stands: each prop of her look set in
    a grip (her microphones), its foot and its tip, by the side of the hand it is in."""
    import prop
    from mathutils import Euler, Matrix, Vector
    out = {}
    for design in prop.designs().values():
        if design.get('how') != 'grip':
            continue
        measure, side = design['measure'], design['bone'][-1]
        stood = rig.matrix_world @ rig.pose.bones[design['bone']].matrix @ Matrix.Translation(Vector(measure[:3])) @ Euler(tuple(math.radians(a) for a in measure[3:6])).to_matrix().to_4x4()
        long = max(point.z for _, points, _ in design['part'] for point in points)
        foot, tip = ('%s.%s' % (end, side) for end in HELD)
        out[foot], out[tip] = stood @ Vector((0.0, 0.0, 0.0)), stood @ Vector((0.0, 0.0, long))
    return out


def seen(way, turn=0.0):
    """The picture's own right, down and toward-us, seen from a way turned about her."""
    from mathutils import Matrix, Vector
    toward = (Matrix.Rotation(math.radians(turn), 3, 'Z') @ Vector(way)).normalized()
    right = Vector((0.0, 0.0, 1.0)).cross(toward).normalized()
    return right, -toward.cross(right).normalized(), toward


def laid(ours, marks, axes, ground=False):
    """Our joints laid over the marks (pixels) by size and place alone, as near them as
    they will go: the size (pixels a metre), each joint's place in the picture, and how far
    out they are in all (pixels)."""
    right, down, _ = axes
    flat = {key: (ours[key].dot(right), ours[key].dot(down)) for key in marks if key in ours}
    body = [key for key in flat if not key.startswith(HELD)]  # her own joints alone say how she is laid; what she holds is placed with her
    mean = lambda points: (sum(p[0] for p in points) / len(points), sum(p[1] for p in points) / len(points))
    a, b = mean([flat[k] for k in body]), mean([marks[k] for k in body])
    size = sum((flat[k][0] - a[0]) * (marks[k][0] - b[0]) + (flat[k][1] - a[1]) * (marks[k][1] - b[1]) for k in body) / sum((flat[k][0] - a[0]) ** 2 + (flat[k][1] - a[1]) ** 2 for k in body)
    place = {key: (b[0] + (p[0] - a[0]) * size, b[1] + (p[1] - a[1]) * size) for key, p in flat.items()}
    return size, place, math.sqrt(sum((place[k][0] - marks[k][0]) ** 2 + (place[k][1] - marks[k][1]) ** 2 for k in body) / len(body)), (a, b)


def gridded(image):
    """A picture under a grid of tenths."""
    draw = ImageDraw.Draw(image)
    for k in range(1, 10):
        draw.line((image.width * k / 10, 0, image.width * k / 10, image.height), fill=(255, 255, 255), width=1)
        draw.line((0, image.height * k / 10, image.width, image.height * k / 10), fill=(255, 255, 255), width=1)
        draw.text((image.width * k / 10 + 3, 3), '%d' % (k * 10), fill=(255, 255, 255))
        draw.text((3, image.height * k / 10 + 3), '%d' % (k * 10), fill=(255, 255, 255))
    return draw


def pictured(one):
    """A pose's picture, cut to its figure and a thousand pixels tall, and its marks there."""
    whole = Image.open(one['file']).convert('RGB')
    left, top, right_, bottom = one['crop']
    image = whole.crop((int(left * whole.width), int(top * whole.height), int(right_ * whole.width), int(bottom * whole.height)))
    image = image.resize((int(image.width * 1000 / image.height), 1000), Image.LANCZOS)
    return image, {key: (x * image.width, y * image.height) for key, (x, y) in one['mark'].items()}


def held(rig, move, one, marks, turn_of):
    """A move struck and held against a pose's marks, seen from where they fit best: the
    view's own ways, our joints, their size and places in the picture, and how far out."""
    import act
    act.struck(rig, move, turn_of if one['shod'] else 0.0)
    ours = joints(rig)
    best = min(SWEEP, key=lambda turn: laid(ours, marks, seen(one['view'], turn), one['ground'])[2])
    axes = seen(one['view'], best)
    return (best, axes, ours, *laid(ours, marks, axes, one['ground']))


def row(rows, key, blank):
    """The row of a move that begins with a key (a control, a side; none: its one row), made
    if it is not there yet."""
    found = next((cells for cells in rows if key is None or cells[0] == key), None)
    if found is None:
        found = ([] if key is None else [key]) + list(blank)
        rows.append(found)
    return found


def added(cells, first, shift, share):
    """A row's three measures, from a place in it, moved by a share of a shift."""
    for k in range(3):
        cells[first + k] = '%.3f' % (float(cells[first + k]) + shift[k] * share)


def mended(move, axes, ours, size, place, marks, ground, by='place'):
    """A move brought toward a pose's marks, in place: its arms and trunk as the picture has
    them, then its legs the way the pose's `by` row says - `place`: hips, feet and knees
    moved by what they are out; `angle`: each leg's parts turned to the picture's angles and
    her trunk turned about its own length. `ground`: her feet stand on the ground."""
    armed(move, axes, ours, size, place, marks)
    handed(move, axes, ours, size, marks)
    match by:
        case 'angle':
            legged(move, axes, ours, marks, ground)
            rolled(move, axes, ours, marks)
        case _:
            placed(move, axes, size, place, marks, ground)


def armed(move, axes, ours, size, place, marks):
    """A move's arms pointed as the picture has them (as deep into it as they were), and its
    trunk turned in the picture's plane to lie as the picture has it."""
    right, down, toward = axes
    for control, near, far in LIMB[:2]:
        for side in 'LR':
            a, b = '%s.%s' % (near, side), '%s.%s' % (far, side)
            wants = ((marks[b][0] - marks[a][0]) / size, (marks[b][1] - marks[a][1]) / size)
            has = ours[b] - ours[a]
            deep = math.sqrt(max(has.length ** 2 - wants[0] ** 2 - wants[1] ** 2, 0.0)) * (1 if has.dot(toward) >= 0 else -1)
            way = (right * wants[0] + down * wants[1] + toward * deep).normalized()
            row(move['aim'], '%s.%s' % (control, side), ('0', '0', '-1'))[1:4] = ['%.2f' % c for c in way]
    # Her trunk, from the middle of her hips to the foot of her neck, turned in the picture's
    # plane to lie as the picture has it (about the way toward us, against the clock for a
    # turn with it there: the picture's down is the other way up).
    from mathutils import Euler, Matrix
    trunk = lambda points: math.atan2(points['neck'][1] - (points['hip.L'][1] + points['hip.R'][1]) / 2, points['neck'][0] - (points['hip.L'][0] + points['hip.R'][0]) / 2)
    turn = (trunk(marks) - trunk(place) + math.pi) % (2 * math.pi) - math.pi
    lean = row(move['lean'], None, ('0',) * 6)
    turned = (Matrix.Rotation(-0.8 * turn, 3, toward) @ Euler(tuple(math.radians(float(c)) for c in lean[3:6]), 'XYZ').to_matrix()).to_euler('XYZ')
    lean[3:6] = ['%.1f' % math.degrees(c) for c in turned]


def framed(first, second):
    """A frame on two ways: the first kept as it is, the second only as far as it leans from
    the first."""
    from mathutils import Matrix
    across = first.cross(second).normalized()
    return Matrix((first, across, first.cross(across))).transposed()


def handed(move, axes, ours, size, marks, share=0.8):
    """A move's hands turned as the picture has them: each from its wrist to its knuckles at
    the picture's angle (`swung`), and a hand that holds something (a microphone: its foot
    and tip marked) turned so that lies as the picture has it too - as long as it is, and as
    deep into the picture as it was. The hand's own control turned, a share of the way a
    round; a hand with no marks is left as it is."""
    from mathutils import Euler, Quaternion
    right, down, toward = axes
    for side in 'LR':
        wrist, knuckle, foot, tip = ('%s.%s' % (joint, side) for joint in ('wrist', 'knuckle', *HELD))
        if not (wrist in marks and knuckle in marks):
            continue
        has = (ours[knuckle] - ours[wrist]).normalized()
        wants = swung(ours[knuckle] - ours[wrist], wrist, knuckle, marks, axes).normalized()
        turn = has.rotation_difference(wants)
        if foot in marks and tip in marks and foot in ours:
            mine = ours[tip] - ours[foot]
            across, fall = (marks[tip][0] - marks[foot][0]) / size, (marks[tip][1] - marks[foot][1]) / size
            deep = math.sqrt(max(mine.length ** 2 - across ** 2 - fall ** 2, 0.0)) * (1 if mine.dot(toward) >= 0 else -1)
            held = (right * across + down * fall + toward * deep).normalized()
            # What she holds is long and plain to read; her hand is short: the held thing first.
            turn = (framed(held, wants) @ framed(mine.normalized(), has).transposed()).to_quaternion()
        cells = row(move['turn'], 'hand_fk.%s' % side, ('0', '0', '0'))
        turned = (Quaternion().slerp(turn, share).to_matrix() @ Euler(tuple(math.radians(float(c)) for c in cells[1:4]), 'XYZ').to_matrix()).to_euler('XYZ')
        cells[1:4] = ['%.1f' % math.degrees(c) for c in turned]


def placed(move, axes, size, place, marks, ground):
    """A move's hips and feet moved in the picture's own plane by what they are out of their
    marks, its knees' poles by what the knees are out."""
    from mathutils import Vector
    right, down, _ = axes
    out = lambda a, b: (right * ((marks[a][0] + marks[b][0]) / 2 - (place[a][0] + place[b][0]) / 2) + down * ((marks[a][1] + marks[b][1]) / 2 - (place[a][1] + place[b][1]) / 2)) / size
    # A picture tells her shape, not where she is: what would move her feet together is no
    # part of what is out, and is taken from her hips' move too. Where she stands on the
    # ground her feet stay on it.
    hips, feet = out('hip.L', 'hip.R'), {side: out('ankle.%s' % side, 'ankle.%s' % side) for side in 'LR'}
    both = (feet['L'] + feet['R']) / 2
    added(row(move['lean'], None, ('0',) * 6), 0, hips - both, 0.7)
    for side in 'LR':
        shift = feet[side] - both
        added(row(move['step'], side, ('0',) * 6), 1, Vector((shift.x, shift.y, 0.0)) if ground else shift, 0.7)
        added(row(move['knee'], side, ('0',) * 3), 1, out('knee.%s' % side, 'knee.%s' % side) - both, 1.5)


def swung(has, near, far, marks, axes):
    """A part of ours turned in the picture's plane to lie at the picture's angle: as long
    there as it was, and as deep into the picture (a picture tells a part's angle better than
    its length: a mark a little off along a limb changes the one hardly, the other much)."""
    right, down, toward = axes
    across, fall = marks[far][0] - marks[near][0], marks[far][1] - marks[near][1]
    flat = math.hypot(has.dot(right), has.dot(down)) / max(math.hypot(across, fall), 1e-9)
    return (right * across + down * fall) * flat + toward * has.dot(toward)


def legged(move, axes, ours, marks, ground):
    """A move's legs brought to the picture's angles: each thigh and shin turned (`swung`)
    from her own hip down, her foot moved to where that puts her ankle and her knee's pole by
    what it moves her knee. What would move both feet alike moves her hips the other way
    instead; where she stands on the ground her feet stay on it."""
    from mathutils import Vector
    shift = {}
    for side in 'LR':
        hip, knee, ankle = ('%s.%s' % (joint, side) for joint in ('hip', 'knee', 'ankle'))
        thigh, shin = swung(ours[knee] - ours[hip], hip, knee, marks, axes), swung(ours[ankle] - ours[knee], knee, ankle, marks, axes)
        shift[side] = (ours[hip] + thigh - ours[knee], ours[hip] + thigh + shin - ours[ankle])
    both = (shift['L'][1] + shift['R'][1]) / 2
    added(row(move['lean'], None, ('0',) * 6), 0, -both, 0.7)
    for side in 'LR':
        foot = shift[side][1] - both
        added(row(move['step'], side, ('0',) * 6), 1, Vector((foot.x, foot.y, 0.0)) if ground else foot, 0.7)
        added(row(move['knee'], side, ('0',) * 3), 1, shift[side][0], 1.5)  # its pole: by what moves her knee,
        added(row(move['knee'], side, ('0',) * 3), 1, -both, 0.7)           # and along with her hips


def rolled(move, axes, ours, marks, share=0.6, most=25.0):
    """Her trunk turned about its own length until the lines across it (mark.tsv's `roll`
    row: her shoulders, her hips) lie in the picture as the picture has them: the least turn
    that brings them as near as any does, a share of it a round and never more than `most`
    degrees."""
    from mathutils import Euler, Matrix
    right, down, _ = axes
    length = (ours['neck'] - (ours['hip.L'] + ours['hip.R']) / 2).normalized()
    wants, line = angled(marks), {part: ours[far] - ours[near] for part, (near, far) in parts().items() if part in table.one(table.rows('mark'), 'roll')}

    def off(turn):
        lies = [Matrix.Rotation(math.radians(turn), 3, length) @ one for one in line.values()]
        return sum(abs((math.degrees(math.atan2(one.dot(right), one.dot(down))) - wants[part][0] + 180) % 360 - 180) for part, one in zip(line, lies)) / len(line)
    least = min(off(turn) for turn in range(-180, 180))
    turn = min((turn for turn in range(-180, 180) if off(turn) <= least + 3), key=abs)
    turn = max(-most, min(most, turn * share))
    lean = row(move['lean'], None, ('0',) * 6)
    turned = (Matrix.Rotation(math.radians(turn), 3, length) @ Euler(tuple(math.radians(float(c)) for c in lean[3:6]), 'XYZ').to_matrix()).to_euler('XYZ')
    lean[3:6] = ['%.1f' % math.degrees(c) for c in turned]


def floored(shift, right, down):
    """A shift in the picture as a move along the ground: where the picture looks down
    steeply enough to tell how far off a foot stands (STEEP), the move along the ground that
    is that shift in the picture; where it does not, the shift's part across the picture."""
    from mathutils import Vector
    across, deep = shift.dot(right), shift.dot(down)
    turn = right.x * down.y - right.y * down.x
    if abs(turn) < STEEP:
        return right * across
    return Vector(((across * down.y - deep * right.y) / turn, (deep * right.x - across * down.x) / turn, 0.0))


def parts():
    """The body parts whose angles are read: name to the joints it runs between."""
    return {name: (near, far) for name, near, far in table.of(table.rows('mark'), 'part')}


def at(points, joint):
    """A joint's place among points; a joint named without its side is the middle of the two."""
    if joint in points:
        return points[joint]
    left, right = points['%s.L' % joint], points['%s.R' % joint]
    return tuple((a + b) / 2 for a, b in zip(left, right))


def angled(points):
    """Each body part's angle in a picture (degrees from hanging straight down, toward the
    picture's right) and its length there (pixels)."""
    out = {}
    there = lambda joint: joint in points or '%s.L' % joint in points
    for name, (near, far) in parts().items():
        if not (there(near) and there(far)):
            continue
        a, b = at(points, near), at(points, far)
        out[name] = (math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])), math.dist(a, b))
    return out


def headed(move, axes, ours, size, marks, share=0.8):
    """Her head turned as the picture has it: its line from the foot of her neck at the
    picture's angle (`swung`), and - where the tip of her nose is marked - her face looking
    the way the picture has it, as far out of the picture toward us as the nose's own reach
    leaves over (a nose that can be marked is on our side of her head). Her head's own
    control turned, a share of the way a round."""
    from mathutils import Euler, Quaternion
    right, down, toward = axes
    if not ('head' in marks and 'neck' in marks):  # a pose marked without them keeps her head as it is
        return
    has = (ours['head'] - ours['neck']).normalized()
    wants = swung(ours['head'] - ours['neck'], 'neck', 'head', marks, axes).normalized()
    turn = has.rotation_difference(wants)
    if 'nose' in marks and 'nose' in ours:
        mine = ours['nose'] - ours['head']
        across, fall = (marks['nose'][0] - marks['head'][0]) / size, (marks['nose'][1] - marks['head'][1]) / size
        looks = (right * across + down * fall + toward * math.sqrt(max(mine.length ** 2 - across ** 2 - fall ** 2, 0.0))).normalized()
        turn = (framed(looks, wants) @ framed(mine.normalized(), has).transposed()).to_quaternion()
    cells = row(move['turn'], 'head', ('0', '0', '0'))
    turned = (Quaternion().slerp(turn, share).to_matrix() @ Euler(tuple(math.radians(float(c)) for c in cells[1:4]), 'XYZ').to_matrix()).to_euler('XYZ')
    cells[1:4] = ['%.1f' % math.degrees(c) for c in turned]


def askew(marks, place):
    """How far each body part's angle in ours is from the picture's (degrees, the short way
    round)."""
    wants, has = angled(marks), angled(place)
    return {part: (wants[part][0] - has[part][0] + 180) % 360 - 180 for part in wants if part in has}


def told_angles(name, marks, place, made):
    """What each body part's angle is in the picture and in ours, and how far off, said and
    kept beside the pose's sheet (part, picture, ours, off: degrees; the part's length in the
    picture against ours, hundredths)."""
    wants, has, off = angled(marks), angled(place), askew(marks, place)
    print('mark:   angles (picture, ours, off): %s' % '; '.join('%s %+.0f %+.0f %+.0f' % (part, wants[part][0], has[part][0], off[part]) for part in off), flush=True)
    lines = [chr(9).join((part, '%.1f' % wants[part][0], '%.1f' % has[part][0], '%.1f' % off[part], '%.0f' % (100 * wants[part][1] / max(has[part][1], 1e-6)))) for part in off]
    made.with_name('%s-angle.tsv' % name).write_text(chr(10).join(lines) + chr(10), encoding='utf-8')


def boned(draw, points, colour, wide=3, dot=5):
    """A figure's joints drawn, and the lines between them where both ends are there."""
    for a, b in BONE:
        if a in points and b in points:
            draw.line((*points[a], *points[b]), fill=colour, width=wide)
    for x, y in points.values():
        draw.ellipse((x - dot, y - dot, x + dot, y + dot), fill=colour)


def sheet(name, image, marks, place):
    """A pose's sheet: its picture under the grid, the marks, our joints, what is out."""
    draw = gridded(image)
    boned(draw, marks, (255, 230, 0))
    boned(draw, place, (60, 170, 255))
    for key in marks:
        draw.line((*marks[key], *place[key]), fill=(255, 40, 40), width=2)
    out = shelf.of('pose') / ('%s.jpg' % name)
    out.parent.mkdir(parents=True, exist_ok=True)
    image.save(out, quality=90)
    return out


def beside(name, one, ready, move, image, marks, turn_of):
    """Our figure, dressed, pictured from where a pose's picture was taken and at its size,
    and set beside it under the same grid: the pose's second sheet."""
    import bpy
    import colourway
    import heel
    import singer
    from mathutils import Matrix
    scene, eye, rig = ready['scene'], ready['eye'], ready['rig']
    best, (right, down, toward), ours, size, place, out, (a, b) = held(rig, move, one, marks, turn_of)
    tone = singer.tones()[one['way']]
    fresh = [singer.worn_in(made, slot, look, tone[look]) for made, slot, look in ready['parts']]
    singer.miked(ready['parts'], move)
    middle = right * (a[0] + (image.width / 2 - b[0]) / size) + down * (a[1] + (image.height / 2 - b[1]) / size)
    eye.data.type, eye.data.ortho_scale = 'ORTHO', max(image.size) / size
    eye.matrix_world = Matrix.Translation(middle + toward * 20) @ Matrix((right, -down, toward)).transposed().to_4x4()
    scene.render.resolution_x, scene.render.resolution_y = image.size
    scene.render.film_transparent = True
    scene.render.image_settings.file_format, scene.render.image_settings.color_mode = 'PNG', 'RGBA'
    raw = shelf.of('pose') / ('%s-ours.png' % name)
    scene.render.filepath = str(raw)
    colourway.rendered()
    for made in fresh:
        bpy.data.materials.remove(made)
    mine = Image.alpha_composite(Image.new('RGBA', image.size, (236, 236, 236, 255)), Image.open(raw)).convert('RGB')
    both = Image.new('RGB', (image.width * 2 + 12, image.height), (0, 0, 0))
    # The picture's marks on the picture, our own joints on ours: each on the middles of the
    # joints of what it shows, so the two can be read off the same squares.
    for index, (half, points, colour) in enumerate(((image.copy(), marks, (255, 230, 0)), (mine, place, (60, 170, 255)))):
        boned(gridded(half), points, colour, 2, 4)
        both.paste(half, (index * (image.width + 12), 0))
    both.save(raw.with_name('%s-beside.jpg' % name), quality=90)


def measured(name, one, ready, tall, turn_of, rounds):
    """A pose measured, and mended as many rounds as asked: how far out it was and is, its
    worst joints, its sheet, and the mended move's rows kept beside the sheet."""
    import act
    import copy
    rig = ready['rig']
    image, marks = pictured(one)
    move = copy.deepcopy(act.moves(one['table'])[one['move']])
    percent = lambda out, size: 100 * out / (size * tall)
    best, axes, ours, size, place, out, _ = held(rig, move, one, marks, turn_of)
    # The round kept is the best by what the pose is mended by: its joints' places, or its
    # parts' angles (the mean of what they are off).
    by = one.get('by', 'place')
    judged = {'place': lambda out, size, place: percent(out, size), 'angle': lambda out, size, place: sum(abs(off) for off in askew(marks, place).values()) / len(askew(marks, place))}[by]
    first, kept = percent(out, size), (judged(out, size, place), copy.deepcopy(move), best, size, place, percent(out, size))
    for round_ in range(rounds):
        mended(move, axes, ours, size, place, marks, one['ground'], by)
        headed(move, axes, ours, size, marks)
        best, axes, ours, size, place, out, _ = held(rig, move, one, marks, turn_of)
        print('mark:   %s round %d: %.2f by %s (places out %.1f)' % (name, round_ + 1, judged(out, size, place), by, percent(out, size)), flush=True)
        if judged(out, size, place) < kept[0]:
            kept = (judged(out, size, place), copy.deepcopy(move), best, size, place, percent(out, size))
    _, move, best, size, place, now = kept
    worst = sorted(marks, key=lambda k: -math.hypot(place[k][0] - marks[k][0], place[k][1] - marks[k][1]))[:4]
    print('mark: %-9s (%s %s) seen turned %+d: out by %.1f hundredths of her height, was %.1f; worst %s' % (name, one['table'], one['move'], best, now, first, ', '.join('%s %.1f' % (k, percent(math.hypot(place[k][0] - marks[k][0], place[k][1] - marks[k][1]), size)) for k in worst)))
    beside(name, one, ready, move, image, marks, turn_of)
    made = sheet(name, image, marks, place)
    told_angles(name, marks, place, made)
    lines = ['\t'.join([kind, one['move'], *cells]) for kind in act.KIND for cells in move[kind]]
    made.with_suffix('.tsv').write_text('\n'.join(lines) + '\n', encoding='utf-8')


def run(names, rounds):
    import bpy
    import heel
    import singer
    ready = singer.readied()
    rig = ready['rig']
    turn = heel.TURN[ready['shoe']]
    rig.data.pose_position = 'REST'
    bpy.context.view_layer.update()
    rest = joints(rig)
    tall = rest['head'].z - min(rest['ankle.L'].z, rest['ankle.R'].z)
    for name, one in told().items():
        if not names or name in names:
            measured(name, one, ready, tall, turn, rounds)


if __name__ == '__main__':
    words = sys.argv[1:]
    run([word for word in words if not word.startswith('--') and not word.isdigit()], int(words[words.index('--mend') + 1]) if '--mend' in words else 0)
